from django.contrib import admin
from .models import GroundTruthRecord, VerificationHistory

@admin.register(GroundTruthRecord)
class GroundTruthRecordAdmin(admin.ModelAdmin):
    list_display = ('point_id', 'project', 'source_type', 'horizontal_accuracy_m', 'displacement_m', 'verification_status')
    list_filter = ('source_type', 'verification_status', 'project')
    search_fields = ('point_id', 'surveyor_name')

@admin.register(VerificationHistory)
class VerificationHistoryAdmin(admin.ModelAdmin):
    list_display = ('parcel', 'verified_by', 'previous_status', 'new_status', 'created_at')
    list_filter = ('new_status', 'created_at')

