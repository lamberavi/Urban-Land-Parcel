from shapely.geometry import shape, mapping, Point, Polygon
from shapely.ops import transform
from .coordinate_conversion import project_geometry_to_utm

def calculate_iou(geom_a, geom_b):
    """
    Calculates Intersection over Union (IoU) between two geometries.
    Returns float between 0.0 and 1.0.
    """
    if geom_a is None or geom_b is None:
        return 0.0
    s_a = shape(geom_a) if isinstance(geom_a, dict) else geom_a
    s_b = shape(geom_b) if isinstance(geom_b, dict) else geom_b

    if not s_a.is_valid:
        s_a = s_a.buffer(0)
    if not s_b.is_valid:
        s_b = s_b.buffer(0)

    intersection_area = s_a.intersection(s_b).area
    union_area = s_a.union(s_b).area
    if union_area <= 0:
        return 0.0
    return float(intersection_area / union_area)

def calculate_boundary_displacement(geom_pred, geom_gt, center_lat=25.3176, center_lon=82.9739):
    """
    Calculates the boundary displacement (in metres) between an AI predicted geometry
    and a ground-truth survey feature (Point or Polygon).
    For a Ground-Truth Point: computes Euclidean distance in meters to the nearest parcel boundary edge.
    For a Ground-Truth Polygon: computes Hausdorff distance in meters.
    """
    s_pred = shape(geom_pred) if isinstance(geom_pred, dict) else geom_pred
    s_gt = shape(geom_gt) if isinstance(geom_gt, dict) else geom_gt

    # Project to metric UTM
    utm_pred = project_geometry_to_utm(s_pred, center_lat, center_lon)
    utm_gt = project_geometry_to_utm(s_gt, center_lat, center_lon)

    if utm_gt.geom_type == 'Point':
        # Distance from point to polygon boundary
        dist = utm_pred.boundary.distance(utm_gt)
        return round(float(dist), 3)
    else:
        # Hausdorff distance between boundary perimeters
        hausdorff = utm_pred.boundary.hausdorff_distance(utm_gt.boundary)
        return round(float(hausdorff), 3)

