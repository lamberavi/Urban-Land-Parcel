from django.contrib import admin
from .models import Dataset, ProcessingJob

@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = ('name', 'project', 'dataset_type', 'file_format', 'status', 'created_at')
    list_filter = ('dataset_type', 'file_format', 'status')
    search_fields = ('name', 'project__name')

@admin.register(ProcessingJob)
class ProcessingJobAdmin(admin.ModelAdmin):
    list_display = ('id', 'project', 'job_type', 'status', 'progress_percent', 'started_at', 'completed_at')
    list_filter = ('job_type', 'status')
    search_fields = ('project__name', 'log_output')

