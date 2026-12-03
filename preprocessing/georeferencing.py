import math
import pyproj
from pyproj import Transformer

def get_utm_epsg_for_coordinates(lat, lon):
    """
    Returns the appropriate UTM EPSG code for India / global coordinates.
    India generally spans UTM Zones 42N to 46N (EPSG:32642 to EPSG:32646).
    """
    zone_number = int((lon + 180) / 6) + 1
    if lat >= 0:
        return 32600 + zone_number
    else:
        return 32700 + zone_number

def get_transformer(from_crs="EPSG:4326", to_crs="EPSG:3857"):
    """
    Returns a pyproj Transformer instance.
    """
    try:
        return Transformer.from_crs(from_crs, to_crs, always_xy=True)
    except Exception:
        return Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)

def pixel_to_geo(col, row, transform):
    """
    Converts pixel (column, row) to geographic coordinate (x, y)
    using an affine transform tuple or Affine object.
    transform: (a, b, c, d, e, f) where
    x = c + col * a + row * b
    y = f + col * d + row * e
    """
    if hasattr(transform, 'c'):
        x = transform.c + col * transform.a + row * transform.b
        y = transform.f + col * transform.d + row * transform.e
    else:
        a, b, c, d, e, f = transform[:6]
        x = c + col * a + row * b
        y = f + col * d + row * e
    return x, y

def geo_to_pixel(x, y, inv_transform):
    """
    Converts geographic coordinate (x, y) to pixel (column, row).
    """
    if hasattr(inv_transform, 'c'):
        col = inv_transform.c + x * inv_transform.a + y * inv_transform.b
        row = inv_transform.f + x * inv_transform.d + y * inv_transform.e
    else:
        a, b, c, d, e, f = inv_transform[:6]
        col = c + x * a + y * b
        row = f + x * d + y * e
    return int(round(col)), int(round(row))

