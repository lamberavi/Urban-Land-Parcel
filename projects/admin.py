from django.contrib import admin
from .models import MappingProject

@admin.register(MappingProject)
class MappingProjectAdmin(admin.ModelAdmin):
    list_display = ('name', 'state', 'district', 'locality', 'target_area_hectares', 'status', 'created_by', 'created_at')
    list_filter = ('status', 'state', 'district')
    search_fields = ('name', 'locality', 'district', 'state')

