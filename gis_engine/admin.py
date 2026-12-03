from django.contrib import admin
from .models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature

@admin.register(Parcel)
class ParcelAdmin(admin.ModelAdmin):
    list_display = ('parcel_number', 'project', 'land_use', 'area_sqm', 'confidence_score', 'verification_status', 'is_preliminary_candidate')
    list_filter = ('land_use', 'verification_status', 'is_preliminary_candidate', 'project')
    search_fields = ('parcel_number', 'project__name')

@admin.register(BuildingFootprint)
class BuildingFootprintAdmin(admin.ModelAdmin):
    list_display = ('building_id', 'project', 'parcel', 'area_sqm', 'confidence_score', 'building_type')
    list_filter = ('building_type', 'project')
    search_fields = ('building_id', 'parcel__parcel_number')

@admin.register(RoadFeature)
class RoadFeatureAdmin(admin.ModelAdmin):
    list_display = ('name', 'project', 'road_type', 'length_m', 'estimated_width_m')
    list_filter = ('road_type', 'project')

@admin.register(LandUseFeature)
class LandUseFeatureAdmin(admin.ModelAdmin):
    list_display = ('category', 'project', 'area_sqm', 'confidence_score')
    list_filter = ('category', 'project')

