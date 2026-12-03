from django.db import models
from django.conf import settings
from projects.models import MappingProject
from gis_engine.models import Parcel, VerificationStatus

class GroundTruthSource(models.TextChoices):
    GNSS_ROVER = 'GNSS_ROVER', 'DGPS / GNSS RTK Rover'
    CORS = 'CORS', 'SoI CORS Network Coordinate'
    ETS = 'ETS', 'Electronic Total Station (ETS)'
    FIELD_VERIFICATION = 'FIELD_VERIFICATION', 'Field Cadastral Ground Check'
    REVENUE_MAP = 'REVENUE_MAP', 'Legacy Revenue Map Reference'

class GroundTruthRecord(models.Model):
    project = models.ForeignKey(MappingProject, on_delete=models.CASCADE, related_name='ground_truth_records')
    parcel = models.ForeignKey(Parcel, on_delete=models.SET_NULL, null=True, blank=True, related_name='ground_truth_points')
    point_id = models.CharField(max_length=60, help_text="e.g. CORS-UP-001 or BM-12")
    source_type = models.CharField(max_length=30, choices=GroundTruthSource.choices, default=GroundTruthSource.GNSS_ROVER)
    geometry_geojson = models.JSONField(help_text="Point or Polygon GeoJSON")
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    elevation_m = models.FloatField(null=True, blank=True)
    horizontal_accuracy_m = models.FloatField(default=0.03, help_text="Accuracy in metres (e.g. 0.02m for RTK)")
    surveyor_name = models.CharField(max_length=150, blank=True)
    survey_date = models.DateField(null=True, blank=True)
    
    # Boundary displacement analysis
    displacement_m = models.FloatField(default=0.0, help_text="Measured offset between AI boundary edge and ground truth")
    iou_overlap = models.FloatField(null=True, blank=True, help_text="Intersection over Union with verified boundary (0.0 - 1.0)")
    verification_status = models.CharField(max_length=30, choices=VerificationStatus.choices, default=VerificationStatus.PENDING)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['point_id']

    def __str__(self):
        return f"{self.point_id} ({self.get_source_type_display()}) - {self.project.name}"

    def get_geojson_feature(self):
        return {
            "type": "Feature",
            "id": self.id,
            "properties": {
                "id": self.id,
                "point_id": self.point_id,
                "project_id": self.project_id,
                "parcel_id": self.parcel_id,
                "source_type": self.source_type,
                "source_type_display": self.get_source_type_display(),
                "accuracy_m": self.horizontal_accuracy_m,
                "displacement_m": round(self.displacement_m, 3),
                "iou_overlap": round(self.iou_overlap, 3) if self.iou_overlap is not None else None,
                "status": self.verification_status,
                "status_display": self.get_verification_status_display(),
                "surveyor_name": self.surveyor_name,
            },
            "geometry": self.geometry_geojson
        }


class VerificationHistory(models.Model):
    parcel = models.ForeignKey(Parcel, on_delete=models.CASCADE, related_name='verification_audit_trail')
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='verifications_performed'
    )
    previous_status = models.CharField(max_length=30)
    new_status = models.CharField(max_length=30)
    original_geometry_geojson = models.JSONField(blank=True, null=True)
    corrected_geometry_geojson = models.JSONField(blank=True, null=True)
    reviewer_comments = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        verifier = self.verified_by.username if self.verified_by else "System"
        return f"Audit: Parcel {self.parcel.parcel_number} changed to {self.new_status} by {verifier}"

