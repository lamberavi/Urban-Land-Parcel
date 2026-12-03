import os
from django.db import models
from django.conf import settings
from projects.models import MappingProject

class DatasetType(models.TextChoices):
    DRONE_RAW = 'DRONE_RAW', 'Raw Drone Imagery'
    ORTHOPHOTO = 'ORTHOPHOTO', 'Orthorectified Imagery (ORI)'
    DSM = 'DSM', 'Digital Surface Model (DSM)'
    DTM = 'DTM', 'Digital Terrain Model (DTM)'
    EXISTING_GIS = 'EXISTING_GIS', 'Existing Cadastral GIS Layer'
    GROUND_TRUTH = 'GROUND_TRUTH', 'Ground-Truth Verification Dataset'
    GNSS_CORS = 'GNSS_CORS', 'GNSS / CORS Survey Data'

class DatasetFormat(models.TextChoices):
    GEOTIFF = 'GEOTIFF', 'GeoTIFF / TIFF'
    JPG = 'JPG', 'JPEG / JPG'
    PNG = 'PNG', 'PNG'
    GEOJSON = 'GEOJSON', 'GeoJSON'
    SHAPEFILE_ZIP = 'SHAPEFILE_ZIP', 'Shapefile Archive (ZIP)'
    GEOPACKAGE = 'GEOPACKAGE', 'GeoPackage (GPKG)'
    CSV = 'CSV', 'CSV Coordinates'
    OTHER = 'OTHER', 'Other Format'

class DatasetStatus(models.TextChoices):
    UPLOADED = 'UPLOADED', 'Uploaded'
    PREPROCESSED = 'PREPROCESSED', 'Preprocessed'
    PROCESSED = 'PROCESSED', 'Feature Extraction Complete'
    ERROR = 'ERROR', 'Error In Processing'

def dataset_upload_path(instance, filename):
    folder = 'datasets'
    if instance.dataset_type == DatasetType.ORTHOPHOTO:
        folder = 'orthophotos'
    elif instance.dataset_type == DatasetType.DSM:
        folder = 'dsm'
    elif instance.dataset_type == DatasetType.DTM:
        folder = 'dtm'
    elif instance.dataset_type in [DatasetType.GROUND_TRUTH, DatasetType.GNSS_CORS]:
        folder = 'ground_truth'
    else:
        folder = 'drone_images'
    return os.path.join(folder, f"project_{instance.project_id}", filename)

class Dataset(models.Model):
    project = models.ForeignKey(MappingProject, on_delete=models.CASCADE, related_name='datasets')
    name = models.CharField(max_length=255)
    dataset_type = models.CharField(max_length=30, choices=DatasetType.choices, default=DatasetType.ORTHOPHOTO)
    file = models.FileField(upload_to=dataset_upload_path)
    file_format = models.CharField(max_length=20, choices=DatasetFormat.choices, default=DatasetFormat.GEOTIFF)
    file_size_bytes = models.BigIntegerField(default=0)
    
    # Geospatial Metadata
    crs = models.CharField(max_length=100, blank=True, default="EPSG:4326")
    raster_width = models.IntegerField(null=True, blank=True)
    raster_height = models.IntegerField(null=True, blank=True)
    resolution_x = models.FloatField(null=True, blank=True)
    resolution_y = models.FloatField(null=True, blank=True)
    num_bands = models.IntegerField(null=True, blank=True)
    nodata_value = models.FloatField(null=True, blank=True)
    
    # Extents in WGS84
    extent_min_x = models.FloatField(null=True, blank=True)
    extent_min_y = models.FloatField(null=True, blank=True)
    extent_max_x = models.FloatField(null=True, blank=True)
    extent_max_y = models.FloatField(null=True, blank=True)

    metadata_json = models.JSONField(default=dict, blank=True)
    preview_image = models.ImageField(upload_to='previews/', null=True, blank=True)
    tile_directory = models.CharField(max_length=500, blank=True)
    
    status = models.CharField(max_length=20, choices=DatasetStatus.choices, default=DatasetStatus.UPLOADED)
    error_message = models.TextField(blank=True)

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='uploaded_datasets'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} [{self.get_dataset_type_display()}] - {self.project.name}"

    @property
    def file_size_display(self):
        bytes_val = self.file_size_bytes
        if bytes_val < 1024:
            return f"{bytes_val} B"
        elif bytes_val < 1024 * 1024:
            return f"{bytes_val / 1024:.1f} KB"
        elif bytes_val < 1024 * 1024 * 1024:
            return f"{bytes_val / (1024 * 1024):.1f} MB"
        else:
            return f"{bytes_val / (1024 * 1024 * 1024):.2f} GB"

    @property
    def bounding_box(self):
        if self.extent_min_x is not None:
            return [self.extent_min_y, self.extent_min_x, self.extent_max_y, self.extent_max_x]
        return None


class JobType(models.TextChoices):
    PREPROCESSING = 'PREPROCESSING', 'Raster Tiling & Preprocessing'
    BUILDING_DETECTION = 'BUILDING_DETECTION', 'Building Footprint Extraction'
    ROAD_DETECTION = 'ROAD_DETECTION', 'Road & Corridor Extraction'
    LANDUSE_CLASSIFICATION = 'LANDUSE_CLASSIFICATION', 'Land-Use Classification'
    PARCEL_EXTRACTION = 'PARCEL_EXTRACTION', 'Candidate Parcel Boundary Extraction'
    TOPOLOGY_VALIDATION = 'TOPOLOGY_VALIDATION', 'Topology & Geometry Validation'
    FULL_PIPELINE = 'FULL_PIPELINE', 'End-to-End Extraction Pipeline'

class JobStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    RUNNING = 'RUNNING', 'Running'
    COMPLETED = 'COMPLETED', 'Completed'
    FAILED = 'FAILED', 'Failed'

class ProcessingJob(models.Model):
    project = models.ForeignKey(MappingProject, on_delete=models.CASCADE, related_name='processing_jobs')
    dataset = models.ForeignKey(Dataset, on_delete=models.SET_NULL, null=True, blank=True, related_name='jobs')
    job_type = models.CharField(max_length=30, choices=JobType.choices)
    status = models.CharField(max_length=20, choices=JobStatus.choices, default=JobStatus.PENDING)
    progress_percent = models.IntegerField(default=0)
    log_output = models.TextField(blank=True)
    error_details = models.TextField(blank=True)
    result_summary = models.JSONField(default=dict, blank=True)
    
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='triggered_jobs'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_job_type_display()} on {self.project.name} ({self.get_status_display()})"

