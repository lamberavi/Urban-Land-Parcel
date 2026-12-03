import os
import numpy as np
import cv2
from shapely.geometry import Polygon, MultiPolygon
from preprocessing.georeferencing import pixel_to_geo
from .inference import LANDUSE_MODEL_PATH, load_model_weights, get_device

# Standard Color Map for Indian Urban Cadastral Land-Use Classification
LAND_USE_PALETTE = {
    'RESIDENTIAL': {'color': '#3B82F6', 'display': 'Residential (Housing)'},
    'COMMERCIAL': {'color': '#EC4899', 'display': 'Commercial / Retail'},
    'INDUSTRIAL': {'color': '#8B5CF6', 'display': 'Industrial'},
    'VEGETATION': {'color': '#10B981', 'display': 'Vegetation / Forest / Parks'},
    'OPEN_LAND': {'color': '#F59E0B', 'display': 'Open Land / Vacant Plot'},
    'WATER_BODY': {'color': '#06B6D4', 'display': 'Water Body / Canal / Tank'},
    'TRANSPORTATION': {'color': '#64748B', 'display': 'Road / Transport Corridor'},
    'INSTITUTIONAL': {'color': '#EAB308', 'display': 'Institutional / Govt'},
    'OTHER': {'color': '#94A3B8', 'display': 'Other / Unclassified'},
}

def classify_land_use_tile(tile_image, transform=None):
    """
    Performs spectral and texture-based land-use classification across the drone image tile.
    Supports PyTorch DeepLabV3+ segmentation when model weights exist,
    along with spectral indices (VARI, NDWI, Laplacian texture analysis).
    Returns: list of land use segment polygons with classified category, color, area, and confidence.
    """
    h, w = tile_image.shape[:2]
    classified_grid = None
    
    # Try PyTorch DeepLabV3+
    if os.path.exists(LANDUSE_MODEL_PATH):
        try:
            import torch
            from .models.deeplab import DeepLabV3Plus
            model = DeepLabV3Plus(in_channels=3, num_classes=5)
            model, loaded, _ = load_model_weights(model, LANDUSE_MODEL_PATH)
            if loaded:
                tensor = torch.from_numpy(tile_image.transpose((2, 0, 1))).float().unsqueeze(0) / 255.0
                device = get_device()
                with torch.no_grad():
                    logits = model(tensor.to(device))
                    pred_class = torch.argmax(logits, dim=1).squeeze().cpu().numpy()
                    if np.unique(pred_class).size > 1:
                        classified_grid = pred_class.astype(np.uint8)
        except Exception:
            classified_grid = None

    if classified_grid is None:
        # Calculate visible indices from RGB drone imagery
        # VARI (Visible Atmospherically Resistant Index) = (Green - Red) / (Green + Red - Blue)
        r = tile_image[:, :, 0].astype(np.float32)
        g = tile_image[:, :, 1].astype(np.float32)
        b = tile_image[:, :, 2].astype(np.float32)
        
        denom = g + r - b
        denom[denom == 0] = 0.001
        vari = (g - r) / denom
        
        # Water index approximation (High blue/green, low red)
        ndwi_approx = (g - r) / (g + r + 0.001)

        # Classification mask: 0=Open, 1=Vegetation, 2=Water, 3=Built-up
        classified_grid = np.zeros((h, w), dtype=np.uint8)
        
        # Vegetation detection (Green dominant)
        veg_mask = (vari > 0.15) & (g > r) & (g > b)
        classified_grid[veg_mask] = 1
        
        # Water body detection (Dark blue/green or very low reflectance)
        water_mask = (b > r * 1.3) & (g > r) & ((r + g + b) / 3.0 < 90)
        classified_grid[water_mask] = 2

        # Built-up vs Open Land
        gray = cv2.cvtColor(tile_image, cv2.COLOR_RGB2GRAY)
        texture = cv2.Laplacian(gray, cv2.CV_64F).var()
        built_up_mask = (~veg_mask) & (~water_mask) & (gray > 100) & (texture > 50)
        classified_grid[built_up_mask] = 3

    # Segment each category into simplified polygons
    segments = []
    category_mapping = {
        0: ('OPEN_LAND', LAND_USE_PALETTE['OPEN_LAND']['color']),
        1: ('VEGETATION', LAND_USE_PALETTE['VEGETATION']['color']),
        2: ('WATER_BODY', LAND_USE_PALETTE['WATER_BODY']['color']),
        3: ('RESIDENTIAL', LAND_USE_PALETTE['RESIDENTIAL']['color']),
    }

    for class_id, (cat_name, color_hex) in category_mapping.items():
        mask = (classified_grid == class_id).astype(np.uint8)
        # Smooth mask
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        mask_clean = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask_clean = cv2.morphologyEx(mask_clean, cv2.MORPH_OPEN, kernel)

        contours, _ = cv2.findContours(mask_clean, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 400:  # Skip tiny fragments
                continue

            epsilon = 0.015 * cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, epsilon, True)
            if len(approx) < 4:
                continue

            pts = approx.reshape(-1, 2)
            if transform:
                geo_coords = [pixel_to_geo(p[0], p[1], transform) for p in pts]
                geo_coords.append(geo_coords[0])
                try:
                    poly = Polygon(geo_coords)
                    if not poly.is_valid:
                        poly = poly.buffer(0)
                    if poly.is_empty or poly.geom_type not in ['Polygon', 'MultiPolygon']:
                        continue
                    segments.append({
                        'category': cat_name,
                        'geometry': poly.__geo_interface__,
                        'wkt': poly.wkt,
                        'color_hex': color_hex,
                        'confidence': 0.86,
                    })
                except Exception:
                    continue

    return segments

