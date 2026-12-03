from django.contrib import admin
from .models import ValidationResult

@admin.register(ValidationResult)
class ValidationResultAdmin(admin.ModelAdmin):
    list_display = ('id', 'project', 'parcel', 'issue_type', 'severity', 'error_area_sqm', 'status')
    list_filter = ('severity', 'issue_type', 'status', 'project')
    search_fields = ('description', 'parcel__parcel_number')

