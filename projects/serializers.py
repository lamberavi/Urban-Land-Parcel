from rest_framework import serializers
from .models import MappingProject

class ProjectSerializer(serializers.ModelSerializer):
    parcel_count = serializers.IntegerField(read_only=True)
    building_count = serializers.IntegerField(read_only=True)
    road_count = serializers.IntegerField(read_only=True)
    dataset_count = serializers.IntegerField(read_only=True)
    validation_error_count = serializers.IntegerField(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = MappingProject
        fields = '__all__'
        read_only_fields = ('created_by', 'created_at', 'updated_at')

