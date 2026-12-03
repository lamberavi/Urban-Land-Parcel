import os
import numpy as np
from PIL import Image
import pyproj
from pyproj import Transformer

try:
    import rasterio
    from rasterio.transform import from_bounds
    from rasterio.warp import transform_bounds
    HAS_RASTERIO = True
except ImportError:
    HAS_RASTERIO = False

def extract_raster_metadata(file_path):
    """
    Extracts comprehensive metadata from GeoTIFF or standard image files.
    Returns: dict with crs, width, height, resolution_x, resolution_y,
    num_bands, nodata, bounds [min_x, min_y, max_x, max_y] in WGS84, etc.
    """
    metadata = {
        'crs': 'EPSG:4326',
        'width': 0,
        'height': 0,
        'resolution_x': 0.1,
        'resolution_y': 0.1,
        'num_bands': 3,
        'nodata': None,
        'extent_min_x': 82.97,
        'extent_min_y': 25.31,
        'extent_max_x': 82.98,
        'extent_max_y': 25.32,
        'driver': 'Unknown',
        'is_georeferenced': False,
    }

    if HAS_RASTERIO:
        try:
            with rasterio.open(file_path) as src:
                metadata['width'] = src.width
                metadata['height'] = src.height
                metadata['num_bands'] = src.count
                metadata['nodata'] = src.nodata
                metadata['driver'] = src.driver

                res_x, res_y = src.res
                metadata['resolution_x'] = abs(float(res_x))
                metadata['resolution_y'] = abs(float(res_y))

                crs_str = src.crs.to_string() if src.crs else "EPSG:4326"
                metadata['crs'] = crs_str
                metadata['is_georeferenced'] = bool(src.crs)

                # Transform bounds to WGS84 (EPSG:4326)
                b = src.bounds
                if src.crs and src.crs.to_string() != 'EPSG:4326':
                    try:
                        wgs_bounds = transform_bounds(src.crs, 'EPSG:4326', b.left, b.bottom, b.right, b.top)
                        metadata['extent_min_x'] = float(wgs_bounds[0])
                        metadata['extent_min_y'] = float(wgs_bounds[1])
                        metadata['extent_max_x'] = float(wgs_bounds[2])
                        metadata['extent_max_y'] = float(wgs_bounds[3])
                    except Exception:
                        metadata['extent_min_x'] = float(b.left)
                        metadata['extent_min_y'] = float(b.bottom)
                        metadata['extent_max_x'] = float(b.right)
                        metadata['extent_max_y'] = float(b.top)
                else:
                    metadata['extent_min_x'] = float(b.left)
                    metadata['extent_min_y'] = float(b.bottom)
                    metadata['extent_max_x'] = float(b.right)
                    metadata['extent_max_y'] = float(b.top)
                return metadata
        except Exception as e:
            metadata['error'] = str(e)

    # Fallback using PIL for standard image formats or if rasterio fails
    try:
        with Image.open(file_path) as img:
            metadata['width'], metadata['height'] = img.size
            bands = len(img.getbands())
            metadata['num_bands'] = bands
            metadata['driver'] = img.format or 'Image'
    except Exception:
        pass

    return metadata

def generate_preview_thumbnail(file_path, output_path, max_dim=800):
    """
    Generates a high-quality RGB thumbnail image from GeoTIFF or standard image.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    if HAS_RASTERIO:
        try:
            with rasterio.open(file_path) as src:
                # Read 3 bands for RGB (or duplicate 1 band for greyscale)
                count = min(3, src.count)
                if count >= 3:
                    # Sample overview or read full
                    img_data = src.read([1, 2, 3])
                    # Reorder to (H, W, 3)
                    rgb = np.transpose(img_data, (1, 2, 0))
                else:
                    band1 = src.read(1)
                    rgb = np.dstack([band1, band1, band1])

                from .image_cleaning import clean_raster_array
                rgb_clean = clean_raster_array(rgb, nodata_val=src.nodata)
                
                pil_img = Image.fromarray(rgb_clean)
                pil_img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                pil_img.save(output_path, "JPEG", quality=85)
                return output_path
        except Exception:
            pass

    # Fallback to PIL
    try:
        with Image.open(file_path) as img:
            rgb_img = img.convert('RGB')
            rgb_img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            rgb_img.save(output_path, "JPEG", quality=85)
            return output_path
    except Exception:
        return None

