from rest_framework import serializers
from .models import Dataset, ProcessingJob

class DatasetSerializer(serializers.ModelSerializer):
    file_size_display = serializers.CharField(read_only=True)
    dataset_type_display = serializers.CharField(source='get_dataset_type_display', read_only=True)
    bounding_box = serializers.ListField(read_only=True)

    class Meta:
        model = Dataset
        fields = '__all__'
        read_only_fields = ('uploaded_by', 'created_at', 'updated_at', 'file_size_bytes')

class ProcessingJobSerializer(serializers.ModelSerializer):
    job_type_display = serializers.CharField(source='get_job_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = ProcessingJob
        fields = '__all__'

