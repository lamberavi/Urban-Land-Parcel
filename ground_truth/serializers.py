from rest_framework import serializers
from .models import GroundTruthRecord, VerificationHistory

class GroundTruthRecordSerializer(serializers.ModelSerializer):
    source_type_display = serializers.CharField(source='get_source_type_display', read_only=True)
    verification_status_display = serializers.CharField(source='get_verification_status_display', read_only=True)

    class Meta:
        model = GroundTruthRecord
        fields = '__all__'

class VerificationHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = VerificationHistory
        fields = '__all__'

