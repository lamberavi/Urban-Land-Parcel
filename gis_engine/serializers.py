from rest_framework import serializers
from .models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature

class ParcelSerializer(serializers.ModelSerializer):
    building_count = serializers.IntegerField(read_only=True)
    has_validation_errors = serializers.BooleanField(read_only=True)
    land_use_display = serializers.CharField(source='get_land_use_display', read_only=True)
    verification_status_display = serializers.CharField(source='get_verification_status_display', read_only=True)

    class Meta:
        model = Parcel
        fields = '__all__'

class BuildingFootprintSerializer(serializers.ModelSerializer):
    class Meta:
        model = BuildingFootprint
        fields = '__all__'

class RoadFeatureSerializer(serializers.ModelSerializer):
    road_type_display = serializers.CharField(source='get_road_type_display', read_only=True)

    class Meta:
        model = RoadFeature
        fields = '__all__'

class LandUseFeatureSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source='get_category_display', read_only=True)

    class Meta:
        model = LandUseFeature
        fields = '__all__'

