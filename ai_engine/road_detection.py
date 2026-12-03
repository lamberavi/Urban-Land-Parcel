import os
import cv2
import numpy as np
from shapely.geometry import LineString, Polygon, MultiLineString
from .inference import ROAD_MODEL_PATH, load_model_weights, get_device
from preprocessing.georeferencing import pixel_to_geo

def detect_roads_from_tile(tile_image, transform=None):
    """
    Detects roads, pathways, and corridors from drone imagery tiles.
    Uses deep learning if road model weights exist, or adaptive line & morphological corridor extraction.
    Returns: list of dicts with GeoJSON geometry, road type, length, width, and confidence.
    """
    h, w = tile_image.shape[:2]
    binary_mask = None
    confidence_base = 0.84

    # Check for Deep Learning Weights
    if os.path.exists(ROAD_MODEL_PATH):
        try:
            import torch
            from .models.unet import UNet
            model = UNet(in_channels=3, num_classes=1)
            model, loaded, _ = load_model_weights(model, ROAD_MODEL_PATH)
            if loaded:
                tensor = torch.from_numpy(tile_image.transpose((2, 0, 1))).float().unsqueeze(0) / 255.0
                device = get_device()
                with torch.no_grad():
                    pred = model(tensor.to(device))
                    probs = torch.sigmoid(pred).squeeze().cpu().numpy()
                    binary_mask = (probs > 0.45).astype(np.uint8)
        except Exception:
            binary_mask = None

    if binary_mask is None or np.sum(binary_mask) < 20:
        # Computer Vision Road Extraction
        # Asphalt/concrete roads have low color saturation, uniform intensity, and linear continuity
        gray = cv2.cvtColor(tile_image, cv2.COLOR_RGB2GRAY) if len(tile_image.shape) == 3 else tile_image
        edges = cv2.Canny(gray, 40, 120, apertureSize=3)
        
        # Connect linear road segments with directional morphological kernel
        kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 3))
        kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 15))
        roads_h = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel_h)
        roads_v = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel_v)
        binary_mask = cv2.bitwise_or(roads_h, roads_v)

    # Skeletonization / Line Segment Detection
    lines = cv2.HoughLinesP(binary_mask, 1, np.pi / 180, threshold=40, minLineLength=40, maxLineGap=20)
    detected_roads = []

    if lines is not None:
        for idx, line in enumerate(lines[:15]):  # Process top prominent road segments
            l = line.reshape(-1)
            if len(l) < 4:
                continue
            x1, y1, x2, y2 = int(l[0]), int(l[1]), int(l[2]), int(l[3])
            length_px = float(np.sqrt((x2 - x1)**2 + (y2 - y1)**2))
            if length_px < 30:
                continue

            # Classify road type based on length and spatial prominence
            if length_px > 250:
                road_type = 'MAIN_ROAD'
                estimated_width = 8.0
            elif length_px > 120:
                road_type = 'INTERNAL_ROAD'
                estimated_width = 5.0
            elif length_px > 60:
                road_type = 'NARROW_STREET'
                estimated_width = 3.5
            else:
                road_type = 'PATHWAY'
                estimated_width = 2.0

            if transform:
                geo_p1 = pixel_to_geo(x1, y1, transform)
                geo_p2 = pixel_to_geo(x2, y2, transform)
                line_geom = LineString([geo_p1, geo_p2])
                
                detected_roads.append({
                    'name': f"{road_type.replace('_', ' ').title()} #{idx+1}",
                    'road_type': road_type,
                    'geometry': line_geom.__geo_interface__,
                    'wkt': line_geom.wkt,
                    'length_px': float(length_px),
                    'estimated_width_m': estimated_width,
                    'confidence': confidence_base,
                })
            else:
                detected_roads.append({
                    'road_type': road_type,
                    'pixel_coords': [[x1, y1], [x2, y2]],
                    'length_px': float(length_px),
                    'estimated_width_m': estimated_width,
                    'confidence': confidence_base,
                })

    return detected_roads
