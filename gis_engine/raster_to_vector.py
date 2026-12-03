import numpy as np
import cv2
from shapely.geometry import Polygon, MultiPolygon, shape, mapping
from shapely.ops import unary_union
from .polygon_generation import repair_geometry, simplify_polygon

def mask_to_geospatial_polygons(binary_mask, affine_transform, min_area_pixels=25, simplify_tolerance=0.000005):
    """
    Vectorizes a 2D binary raster mask into georeferenced Shapely Polygons.
    
    Parameters:
    - binary_mask: 2D numpy array (uint8) where >0 represents features
    - affine_transform: affine.Affine or 6-element sequence [x_res, 0, x_min, 0, y_res, y_max]
    - min_area_pixels: minimum pixel size to filter out noise
    - simplify_tolerance: Douglas-Peucker simplification tolerance in geographic degrees
    
    Returns:
    - list of valid Shapely Polygons with geographic coordinates (EPSG:4326)
    """
    if binary_mask is None or np.sum(binary_mask) == 0:
        return []

    # Ensure uint8 binary format
    mask_u8 = (binary_mask > 0).astype(np.uint8) * 255

    # Find external and internal contours
    contours, hierarchy = cv2.findContours(mask_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    polygons = []
    
    # Helper to convert pixel (x, y) to geographic (lon, lat)
    def px_to_geo(px, py):
        if hasattr(affine_transform, 'a') and hasattr(affine_transform, 'e'):
            # rasterio / affine.Affine object
            lon, lat = affine_transform * (px, py)
        elif isinstance(affine_transform, (list, tuple)) and len(affine_transform) >= 6:
            # [a, b, c, d, e, f] -> lon = a*px + b*py + c, lat = d*px + e*py + f
            a, b, c, d, e, f = affine_transform[:6]
            lon = a * px + b * py + c
            lat = d * px + e * py + f
        else:
            lon, lat = float(px), float(py)
        return lon, lat

    for cnt in contours:
        if cv2.contourArea(cnt) < min_area_pixels:
            continue
        
        pts = cnt.reshape(-1, 2)
        if len(pts) < 3:
            continue

        geo_coords = [px_to_geo(pt[0], pt[1]) for pt in pts]
        # Close the ring if not closed
        if geo_coords[0] != geo_coords[-1]:
            geo_coords.append(geo_coords[0])

        try:
            poly = Polygon(geo_coords)
            if not poly.is_valid:
                poly = repair_geometry(poly)
            
            if poly and not poly.is_empty and poly.area > 0:
                if simplify_tolerance > 0:
                    poly = simplify_polygon(poly, simplify_tolerance)
                polygons.append(poly)
        except Exception:
            continue

    return polygons
