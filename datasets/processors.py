import os
import zipfile
import json
from django.conf import settings
from .models import Dataset, DatasetType, DatasetFormat, DatasetStatus
from preprocessing.raster_processing import extract_raster_metadata, generate_preview_thumbnail
from preprocessing.image_tiling import create_raster_tiles

def process_uploaded_dataset(dataset_id):
    """
    Validates uploaded file, extracts geospatial metadata (CRS, dimensions, bounds, bands),
    generates preview thumbnail, and initializes preprocessing if requested.
    """
    dataset = Dataset.objects.get(id=dataset_id)
    file_path = dataset.file.path

    if not os.path.exists(file_path):
        dataset.status = DatasetStatus.ERROR
        dataset.error_message = "Uploaded file could not be found on server storage."
        dataset.save()
        return False

    dataset.file_size_bytes = os.path.getsize(file_path)

    # Validate archive if Shapefile ZIP
    if dataset.file_format == DatasetFormat.SHAPEFILE_ZIP or file_path.lower().endswith('.zip'):
        try:
            with zipfile.ZipFile(file_path, 'r') as zf:
                names = [n.lower() for n in zf.namelist()]
                has_shp = any(n.endswith('.shp') for n in names)
                has_shx = any(n.endswith('.shx') for n in names)
                has_dbf = any(n.endswith('.dbf') for n in names)
                if not (has_shp and has_shx and has_dbf):
                    dataset.status = DatasetStatus.ERROR
                    dataset.error_message = "Invalid Shapefile Archive: ZIP must contain .shp, .shx, and .dbf files."
                    dataset.save()
                    return False
                dataset.file_format = DatasetFormat.SHAPEFILE_ZIP
                dataset.status = DatasetStatus.UPLOADED
                dataset.save()
                return True
        except Exception as e:
            dataset.status = DatasetStatus.ERROR
            dataset.error_message = f"Corrupt ZIP archive: {str(e)}"
            dataset.save()
            return False

    # Extract Raster Metadata for GeoTIFF / Images
    if dataset.file_format in [DatasetFormat.GEOTIFF, DatasetFormat.JPG, DatasetFormat.PNG] or file_path.lower().endswith(('.tif', '.tiff', '.jpg', '.jpeg', '.png')):
        meta = extract_raster_metadata(file_path)
        dataset.crs = meta.get('crs', 'EPSG:4326')
        dataset.raster_width = meta.get('width')
        dataset.raster_height = meta.get('height')
        dataset.resolution_x = meta.get('resolution_x')
        dataset.resolution_y = meta.get('resolution_y')
        dataset.num_bands = meta.get('num_bands')
        dataset.nodata_value = meta.get('nodata')
        dataset.extent_min_x = meta.get('extent_min_x')
        dataset.extent_min_y = meta.get('extent_min_y')
        dataset.extent_max_x = meta.get('extent_max_x')
        dataset.extent_max_y = meta.get('extent_max_y')
        dataset.metadata_json = meta

        # Generate thumbnail preview
        preview_filename = f"prev_{dataset.id}_{os.path.basename(file_path)}.jpg"
        preview_rel_path = os.path.join('previews', preview_filename)
        preview_abs_path = os.path.join(settings.MEDIA_ROOT, preview_rel_path)
        
        thumb_res = generate_preview_thumbnail(file_path, preview_abs_path)
        if thumb_res:
            dataset.preview_image = preview_rel_path

        dataset.status = DatasetStatus.UPLOADED
        dataset.save()
        return True

    dataset.status = DatasetStatus.UPLOADED
    dataset.save()
    return True

def trigger_dataset_preprocessing(dataset_id):
    """
    Creates 512x512 tiles for deep learning and stores tiles directory path.
    """
    dataset = Dataset.objects.get(id=dataset_id)
    file_path = dataset.file.path
    
    tile_rel_dir = os.path.join('processed', f"tiles_dataset_{dataset.id}")
    tile_abs_dir = os.path.join(settings.MEDIA_ROOT, tile_rel_dir)
    
    tiles = create_raster_tiles(file_path, tile_abs_dir, tile_size=512, overlap=64)
    if tiles:
        dataset.tile_directory = tile_rel_dir
        dataset.status = DatasetStatus.PREPROCESSED
        dataset.save()
        return True
    return False

