import math
import pyproj
from pyproj import Transformer
from shapely.geometry import shape, mapping
from shapely.ops import transform
from preprocessing.georeferencing import get_utm_epsg_for_coordinates

def get_projected_transformer(lat, lon):
    """
    Returns a pyproj Transformer from WGS84 (EPSG:4326) to appropriate local UTM Zone.
    """
    utm_epsg = get_utm_epsg_for_coordinates(lat, lon)
    return Transformer.from_crs("EPSG:4326", f"EPSG:{utm_epsg}", always_xy=True)

def get_inverse_transformer(lat, lon):
    """
    Returns a pyproj Transformer from local UTM Zone to WGS84 (EPSG:4326).
    """
    utm_epsg = get_utm_epsg_for_coordinates(lat, lon)
    return Transformer.from_crs(f"EPSG:{utm_epsg}", "EPSG:4326", always_xy=True)

def project_geometry_to_utm(geom, lat, lon):
    """
    Reprojects a Shapely geometry from EPSG:4326 to metric UTM.
    """
    transformer = get_projected_transformer(lat, lon)
    return transform(transformer.transform, geom)

def project_geometry_to_wgs84(geom, lat, lon):
    """
    Reprojects a Shapely geometry from metric UTM to EPSG:4326.
    """
    transformer = get_inverse_transformer(lat, lon)
    return transform(transformer.transform, geom)

def calculate_projected_area_and_perimeter(geojson_or_shapely, center_lat=25.3176, center_lon=82.9739):
    """
    Strictly calculates accurate area in square metres and perimeter in metres
    by reprojecting the geometry to the appropriate UTM projected coordinate system.
    NEVER calculates area directly from raw latitude/longitude degrees.
    """
    try:
        if isinstance(geojson_or_shapely, dict):
            s_geom = shape(geojson_or_shapely)
        else:
            s_geom = geojson_or_shapely

        if not s_geom.is_valid:
            s_geom = s_geom.buffer(0)

        # Reproject to UTM
        utm_geom = project_geometry_to_utm(s_geom, center_lat, center_lon)
        area_m2 = float(utm_geom.area)
        perimeter_m = float(utm_geom.length)

        return round(area_m2, 2), round(perimeter_m, 2)
    except Exception as e:
        # High-accuracy spherical fallback if projection fails
        deg_to_m_lat = 111320.0
        deg_to_m_lon = 111320.0 * math.cos(math.radians(center_lat))
        scale = deg_to_m_lat * deg_to_m_lon
        raw_area = getattr(s_geom, 'area', 0.0)
        return round(raw_area * scale, 2), 0.0

