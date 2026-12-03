from shapely.geometry import shape, mapping, Polygon, MultiPolygon
from shapely.validation import make_valid
from shapely.ops import unary_union

def repair_geometry(shapely_geom):
    """
    Repairs self-intersecting, non-closed, or invalid geometries.
    """
    if shapely_geom is None or shapely_geom.is_empty:
        return None
    
    if shapely_geom.is_valid:
        return shapely_geom

    try:
        # Use shapely make_valid
        fixed = make_valid(shapely_geom)
        if fixed.is_valid and not fixed.is_empty:
            return fixed
    except Exception:
        pass

    try:
        # Buffer 0 trick
        fixed = shapely_geom.buffer(0)
        if fixed.is_valid and not fixed.is_empty:
            return fixed
    except Exception:
        pass

    return shapely_geom

def simplify_polygon(shapely_geom, tolerance=0.00001):
    """
    Applies Douglas-Peucker polygon simplification while preserving topology.
    """
    if shapely_geom is None:
        return None
    simplified = shapely_geom.simplify(tolerance, preserve_topology=True)
    return repair_geometry(simplified)

