from django.db import models
from django.conf import settings
from gis_engine.models import Parcel
from projects.models import MappingProject

class ValidationIssueType(models.TextChoices):
    OVERLAP = 'OVERLAP', 'Overlapping Parcel Polygons'
    UNINTENDED_GAP = 'UNINTENDED_GAP', 'Unintended Parcel Gap / Sliver'
    SELF_INTERSECTION = 'SELF_INTERSECTION', 'Self-Intersecting Boundary Polygon'
    INVALID_RINGS = 'INVALID_RINGS', 'Invalid Polygon Interior/Exterior Ring'
    DUPLICATE_GEOMETRY = 'DUPLICATE_GEOMETRY', 'Duplicate Parcel Polygon'
    EMPTY_GEOMETRY = 'EMPTY_GEOMETRY', 'Empty or Null Geometry'
    INVALID_GEOMETRY_TYPE = 'INVALID_GEOMETRY_TYPE', 'Unexpected Geometry Type'
    CADASTRAL_MISMATCH = 'CADASTRAL_MISMATCH', 'Mismatch with Existing Cadastral Layer'
    GROUND_TRUTH_DISPLACEMENT = 'GROUND_TRUTH_DISPLACEMENT', 'Excessive Ground-Truth Offset'

class IssueSeverity(models.TextChoices):
    CRITICAL = 'CRITICAL', 'Critical Error (Prevents Legal Adoption)'
    WARNING = 'WARNING', 'Warning (Requires Surveyor Verification)'
    INFO = 'INFO', 'Informational / Note'

class ValidationStatus(models.TextChoices):
    OPEN = 'OPEN', 'Open Issue'
    RESOLVED = 'RESOLVED', 'Resolved / Corrected'
    IGNORED = 'IGNORED', 'Permitted Exception / Road/Public Space'

class ValidationResult(models.Model):
    project = models.ForeignKey(MappingProject, on_delete=models.CASCADE, related_name='validation_results')
    parcel = models.ForeignKey(Parcel, on_delete=models.CASCADE, related_name='validation_results', null=True, blank=True)
    secondary_parcel = models.ForeignKey(
        Parcel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='secondary_validation_results',
        help_text="Second parcel involved in case of overlap or adjacency issue"
    )
    issue_type = models.CharField(max_length=40, choices=ValidationIssueType.choices)
    severity = models.CharField(max_length=20, choices=IssueSeverity.choices, default=IssueSeverity.WARNING)
    description = models.TextField()
    suggested_correction = models.TextField(blank=True)
    error_geometry_geojson = models.JSONField(
        null=True,
        blank=True,
        help_text="GeoJSON of the overlapping sliver, intersection, or discrepancy point"
    )
    error_area_sqm = models.FloatField(default=0.0)
    status = models.CharField(max_length=20, choices=ValidationStatus.choices, default=ValidationStatus.OPEN)
    
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_validations'
    )
    resolution_notes = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-severity', '-created_at']

    def __str__(self):
        p_num = self.parcel.parcel_number if self.parcel else "Global"
        return f"[{self.get_severity_display()}] {self.get_issue_type_display()} on {p_num}"

    def get_geojson_feature(self):
        return {
            "type": "Feature",
            "id": self.id,
            "properties": {
                "id": self.id,
                "project_id": self.project_id,
                "parcel_id": self.parcel_id,
                "parcel_number": self.parcel.parcel_number if self.parcel else "N/A",
                "issue_type": self.issue_type,
                "issue_type_display": self.get_issue_type_display(),
                "severity": self.severity,
                "severity_display": self.get_severity_display(),
                "description": self.description,
                "suggested_correction": self.suggested_correction,
                "error_area_sqm": round(self.error_area_sqm, 2),
                "status": self.status,
            },
            "geometry": self.error_geometry_geojson
        }

