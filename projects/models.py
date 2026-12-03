from django.db import models
from django.conf import settings

class ProjectStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    IN_PROGRESS = 'IN_PROGRESS', 'Survey In Progress'
    PROCESSING = 'PROCESSING', 'AI Processing'
    VALIDATION_PENDING = 'VALIDATION_PENDING', 'Validation Pending'
    IN_REVIEW = 'IN_REVIEW', 'Under GIS Review'
    VERIFIED = 'VERIFIED', 'Field Verified'
    COMPLETED = 'COMPLETED', 'Completed & Approved'

class MappingProject(models.Model):
    name = models.CharField(max_length=200, unique=True, help_text="e.g. Varanasi Urban Ward 12 Cadastral Survey")
    state = models.CharField(max_length=100, default="Uttar Pradesh")
    district = models.CharField(max_length=100, default="Varanasi")
    city = models.CharField(max_length=100, default="Varanasi")
    locality = models.CharField(max_length=150, help_text="Ward / Locality / Sector name")
    survey_description = models.TextField(blank=True)
    target_area_hectares = models.FloatField(default=10.0, help_text="Approximate survey area in hectares")
    
    # Geographic location
    center_latitude = models.FloatField(default=25.3176, help_text="Center Latitude in WGS84")
    center_longitude = models.FloatField(default=82.9739, help_text="Center Longitude in WGS84")
    crs_code = models.CharField(max_length=50, default="EPSG:4326", help_text="Primary Coordinate Reference System")
    boundary_geojson = models.JSONField(blank=True, null=True, help_text="Project area bounding polygon in GeoJSON format")

    status = models.CharField(
        max_length=30,
        choices=ProjectStatus.choices,
        default=ProjectStatus.DRAFT
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_projects'
    )
    assigned_surveyor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_survey_projects'
    )
    assigned_gis_officer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_gis_projects'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.district}, {self.state})"

    @property
    def parcel_count(self):
        return self.parcels.count()

    @property
    def building_count(self):
        return self.building_footprints.count()

    @property
    def road_count(self):
        return self.roads.count()

    @property
    def dataset_count(self):
        return self.datasets.count()

    @property
    def validation_error_count(self):
        return self.parcels.filter(validation_results__status='OPEN').count()

