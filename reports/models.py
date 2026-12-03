import os
from django.db import models
from django.conf import settings
from projects.models import MappingProject

class ReportType(models.TextChoices):
    PDF_SUMMARY = 'PDF_SUMMARY', 'Comprehensive Cadastral Survey Report (PDF)'
    GEOJSON_PACKAGE = 'GEOJSON_PACKAGE', 'GIS Feature Package (GeoJSON)'
    SHAPEFILE_ZIP = 'SHAPEFILE_ZIP', 'ESRI Shapefile Archive (ZIP)'
    GEOPACKAGE = 'GEOPACKAGE', 'OGC GeoPackage (GPKG)'
    CSV_EXPORT = 'CSV_EXPORT', 'Cadastral Parcel Register (CSV)'

class GeneratedReport(models.Model):
    project = models.ForeignKey(MappingProject, on_delete=models.CASCADE, related_name='generated_reports')
    title = models.CharField(max_length=255)
    report_type = models.CharField(max_length=30, choices=ReportType.choices, default=ReportType.PDF_SUMMARY)
    file = models.FileField(upload_to='reports/')
    summary_data = models.JSONField(default=dict, blank=True)
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='reports_generated'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.get_report_type_display()})"

    @property
    def filename(self):
        return os.path.basename(self.file.name) if self.file else ""

