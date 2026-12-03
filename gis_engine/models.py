from django.db import models
from projects.models import MappingProject
import json

class LandUseType(models.TextChoices):
    RESIDENTIAL = 'RESIDENTIAL', 'Residential'
    COMMERCIAL = 'COMMERCIAL', 'Commercial'
    INDUSTRIAL = 'INDUSTRIAL', 'Industrial'
    VEGETATION = 'VEGETATION', 'Vegetation / Forest'
    OPEN_LAND = 'OPEN_LAND', 'Open Land / Vacant'
    WATER_BODY = 'WATER_BODY', 'Water Body'
    TRANSPORTATION = 'TRANSPORTATION', 'Road / Transport Corridor'
    INSTITUTIONAL = 'INSTITUTIONAL', 'Institutional / Government'
    OTHER = 'OTHER', 'Other / Unclassified'

class VerificationStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending Field Verification'
    UNDER_REVIEW = 'UNDER_REVIEW', 'Under Review'
    VERIFIED = 'VERIFIED', 'Verified by GIS Officer'
    REQUIRES_CORRECTION = 'REQUIRES_CORRECTION', 'Requires Boundary Correction'
    REJECTED = 'REJECTED', 'Rejected'

class Parcel(models.Model):
    project = models.ForeignKey(MappingProject, on_delete=models.CASCADE, related_name='parcels')
    parcel_number = models.CharField(max_length=60, db_index=True)
    geometry_geojson = models.JSONField(help_text="Polygon or MultiPolygon GeoJSON geometry in EPSG:4326")
    geometry_wkt = models.TextField(blank=True, help_text="Well-Known Text representation")
    area_sqm = models.FloatField(default=0.0, help_text="Projected area in square metres (UTM)")
    perimeter_m = models.FloatField(default=0.0, help_text="Projected perimeter in metres")
    land_use = models.CharField(max_length=30, choices=LandUseType.choices, default=LandUseType.RESIDENTIAL)
    confidence_score = models.FloatField(default=0.85, help_text="AI extraction confidence score (0.0 to 1.0)")
    is_preliminary_candidate = models.BooleanField(
        default=True,
        help_text="Preliminary AI boundary candidate. Inferred boundaries do NOT constitute legally established ownership."
    )
    verification_status = models.CharField(
        max_length=30,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING
    )
    surveyor_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['parcel_number']
        unique_together = ('project', 'parcel_number')

    def __str__(self):
        return f"Parcel {self.parcel_number} ({self.area_sqm:.1f} m²) - {self.get_land_use_display()}"

    @property
    def building_count(self):
        return self.buildings.count()

    @property
    def has_validation_errors(self):
        return self.validation_results.filter(status='OPEN').exists()

    @property
    def validation_error_count(self):
        return self.validation_results.filter(status='OPEN').count()

    def get_geojson_feature(self):
        return {
            "type": "Feature",
            "id": self.id,
            "properties": {
                "id": self.id,
                "parcel_number": self.parcel_number,
                "project_id": self.project_id,
                "area_sqm": round(self.area_sqm, 2),
                "perimeter_m": round(self.perimeter_m, 2),
                "land_use": self.land_use,
                "land_use_display": self.get_land_use_display(),
                "confidence_score": round(self.confidence_score, 2),
                "is_preliminary": self.is_preliminary_candidate,
                "verification_status": self.verification_status,
                "verification_status_display": self.get_verification_status_display(),
                "building_count": self.building_count,
                "has_errors": self.has_validation_errors,
            },
            "geometry": self.geometry_geojson
        }


class BuildingFootprint(models.Model):
    project = models.ForeignKey(MappingProject, on_delete=models.CASCADE, related_name='building_footprints')
    parcel = models.ForeignKey(Parcel, on_delete=models.SET_NULL, null=True, blank=True, related_name='buildings')
    building_id = models.CharField(max_length=50)
    geometry_geojson = models.JSONField()
    geometry_wkt = models.TextField(blank=True)
    area_sqm = models.FloatField(default=0.0)
    estimated_height_m = models.FloatField(null=True, blank=True)
    building_type = models.CharField(max_length=50, default='Pucca / Permanent')
    confidence_score = models.FloatField(default=0.88)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['building_id']

    def __str__(self):
        return f"Building {self.building_id} ({self.area_sqm:.1f} m²)"

    def get_geojson_feature(self):
        return {
            "type": "Feature",
            "id": self.id,
            "properties": {
                "id": self.id,
                "building_id": self.building_id,
                "area_sqm": round(self.area_sqm, 2),
                "building_type": self.building_type,
                "confidence_score": round(self.confidence_score, 2),
                "parcel_id": self.parcel_id,
                "parcel_number": self.parcel.parcel_number if self.parcel else None,
            },
            "geometry": self.geometry_geojson
        }


class RoadType(models.TextChoices):
    MAIN_ROAD = 'MAIN_ROAD', 'Main / Arterial Road'
    INTERNAL_ROAD = 'INTERNAL_ROAD', 'Internal Colony Road'
    NARROW_STREET = 'NARROW_STREET', 'Narrow Street'
    FOOTPATH = 'FOOTPATH', 'Footpath / Pathway'
    ACCESS_CORRIDOR = 'ACCESS_CORRIDOR', 'Access Corridor'

class RoadFeature(models.Model):
    project = models.ForeignKey(MappingProject, on_delete=models.CASCADE, related_name='roads')
    name = models.CharField(max_length=150, blank=True)
    road_type = models.CharField(max_length=30, choices=RoadType.choices, default=RoadType.INTERNAL_ROAD)
    geometry_geojson = models.JSONField(help_text="LineString or Polygon GeoJSON geometry")
    geometry_wkt = models.TextField(blank=True)
    length_m = models.FloatField(default=0.0)
    estimated_width_m = models.FloatField(default=6.0)
    surface_type = models.CharField(max_length=50, default="Bitumen / Concrete")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.get_road_type_display()} ({self.length_m:.1f} m)"

    def get_geojson_feature(self):
        return {
            "type": "Feature",
            "id": self.id,
            "properties": {
                "id": self.id,
                "name": self.name or self.get_road_type_display(),
                "road_type": self.road_type,
                "road_type_display": self.get_road_type_display(),
                "length_m": round(self.length_m, 2),
                "width_m": self.estimated_width_m,
                "surface_type": self.surface_type,
            },
            "geometry": self.geometry_geojson
        }


class LandUseFeature(models.Model):
    project = models.ForeignKey(MappingProject, on_delete=models.CASCADE, related_name='land_uses')
    category = models.CharField(max_length=30, choices=LandUseType.choices)
    geometry_geojson = models.JSONField()
    geometry_wkt = models.TextField(blank=True)
    area_sqm = models.FloatField(default=0.0)
    confidence_score = models.FloatField(default=0.82)
    color_hex = models.CharField(max_length=20, default="#00B4D8")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.get_category_display()} ({self.area_sqm:.1f} m²)"

    def get_geojson_feature(self):
        return {
            "type": "Feature",
            "id": self.id,
            "properties": {
                "id": self.id,
                "category": self.category,
                "category_display": self.get_category_display(),
                "area_sqm": round(self.area_sqm, 2),
                "confidence_score": round(self.confidence_score, 2),
                "color_hex": self.color_hex,
            },
            "geometry": self.geometry_geojson
        }

