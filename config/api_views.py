from rest_framework import status, permissions, viewsets
from rest_framework.views import APIView
from rest_framework.response import Response
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import get_object_or_404
from django.utils import timezone

from accounts.models import User, ActivityLog
from projects.models import MappingProject
from projects.serializers import ProjectSerializer
from datasets.models import Dataset, ProcessingJob, JobStatus, JobType
from datasets.serializers import DatasetSerializer, ProcessingJobSerializer
from datasets.processors import process_uploaded_dataset
from gis_engine.models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature
from gis_engine.serializers import (
    ParcelSerializer, BuildingFootprintSerializer, RoadFeatureSerializer, LandUseFeatureSerializer
)
from validation.models import ValidationResult
from validation.serializers import ValidationResultSerializer
from validation.geometry_validation import run_project_topology_validation
from ground_truth.models import GroundTruthRecord, VerificationHistory
from ground_truth.serializers import GroundTruthRecordSerializer
from ground_truth.verification import evaluate_ground_truth_displacement
from ai_engine.prediction import execute_extraction_pipeline
from reports.models import GeneratedReport
from reports.export import export_project_geojson, export_project_csv_register

# --- AUTH API ---

class RegisterAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        email = request.data.get('email', '')
        role = request.data.get('role', 'SURVEYOR')

        if not username or not password:
            return Response({'error': 'Username and password required.'}, status=status.HTTP_400_BAD_REQUEST)

        if User.objects.filter(username=username).exists():
            return Response({'error': 'Username already exists.'}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.create_user(username=username, email=email, password=password, role=role)
        return Response({
            'message': 'User registered successfully.',
            'user': {'id': user.id, 'username': user.username, 'role': user.role}
        }, status=status.HTTP_201_CREATED)


class LoginAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return Response({
                'message': 'Login successful.',
                'user': {'id': user.id, 'username': user.username, 'role': user.role, 'email': user.email}
            })
        return Response({'error': 'Invalid credentials.'}, status=status.HTTP_401_UNAUTHORIZED)


class LogoutAPIView(APIView):
    def post(self, request):
        logout(request)
        return Response({'message': 'Logged out successfully.'})


class ProfileAPIView(APIView):
    def get(self, request):
        user = request.user
        return Response({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': user.role,
            'role_display': user.get_role_display(),
            'organization': user.organization,
            'designation': user.designation,
            'phone_number': user.phone_number,
        })


# --- PROJECTS API ---

class ProjectViewSet(viewsets.ModelViewSet):
    queryset = MappingProject.objects.all()
    serializer_class = ProjectSerializer

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


# --- DATASETS API ---

class DatasetViewSet(viewsets.ModelViewSet):
    queryset = Dataset.objects.all()
    serializer_class = DatasetSerializer

    def perform_create(self, serializer):
        dataset = serializer.save(uploaded_by=self.request.user)
        process_uploaded_dataset(dataset.id)


# --- PROCESSING API ---

class StartProcessingAPIView(APIView):
    def post(self, request):
        project_id = request.data.get('project_id')
        dataset_id = request.data.get('dataset_id')
        if not project_id:
            return Response({'error': 'project_id is required.'}, status=status.HTTP_400_BAD_REQUEST)

        project = get_object_or_404(MappingProject, id=project_id)
        job = ProcessingJob.objects.create(
            project=project,
            dataset_id=dataset_id,
            job_type=JobType.FULL_PIPELINE,
            status=JobStatus.RUNNING,
            progress_percent=5,
            started_at=timezone.now(),
            triggered_by=request.user,
            log_output="Pipeline started via REST API.\n"
        )
        try:
            execute_extraction_pipeline(project.id, dataset_id=dataset_id, job_id=job.id, user=request.user)
            return Response({
                'message': 'Extraction pipeline completed.',
                'job_id': job.id,
                'status': job.status,
                'summary': job.result_summary
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e), 'job_id': job.id}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class JobStatusAPIView(APIView):
    def get(self, request, pk):
        job = get_object_or_404(ProcessingJob, id=pk)
        return Response(ProcessingJobSerializer(job).data)


class JobHistoryAPIView(APIView):
    def get(self, request):
        project_id = request.GET.get('project_id')
        jobs = ProcessingJob.objects.all()
        if project_id:
            jobs = jobs.filter(project_id=project_id)
        return Response(ProcessingJobSerializer(jobs[:25], many=True).data)


# --- AI FEATURES API ---

class AIBuildingsAPIView(APIView):
    def post(self, request):
        project_id = request.data.get('project_id')
        if not project_id:
            return Response({'error': 'project_id required.'}, status=400)
        project = get_object_or_404(MappingProject, id=project_id)
        count = project.building_footprints.count()
        return Response({'message': 'Building footprint detection queried.', 'count': count})

class AIRoadsAPIView(APIView):
    def post(self, request):
        project_id = request.data.get('project_id')
        if not project_id:
            return Response({'error': 'project_id required.'}, status=400)
        project = get_object_or_404(MappingProject, id=project_id)
        return Response({'message': 'Road detection queried.', 'count': project.roads.count()})

class AILandUseAPIView(APIView):
    def post(self, request):
        project_id = request.data.get('project_id')
        if not project_id:
            return Response({'error': 'project_id required.'}, status=400)
        project = get_object_or_404(MappingProject, id=project_id)
        return Response({'message': 'Land use classification queried.', 'count': project.land_uses.count()})

class AIParcelsAPIView(APIView):
    def post(self, request):
        project_id = request.data.get('project_id')
        if not project_id:
            return Response({'error': 'project_id required.'}, status=400)
        project = get_object_or_404(MappingProject, id=project_id)
        return Response({'message': 'Candidate parcel boundary extraction queried.', 'count': project.parcels.count()})


# --- GIS LAYERS API ---

class ParcelListAPIView(APIView):
    def get(self, request):
        project_id = request.GET.get('project_id')
        parcels = Parcel.objects.all()
        if project_id:
            parcels = parcels.filter(project_id=project_id)
        return Response(ParcelSerializer(parcels[:100], many=True).data)

class BuildingListAPIView(APIView):
    def get(self, request):
        project_id = request.GET.get('project_id')
        blds = BuildingFootprint.objects.all()
        if project_id:
            blds = blds.filter(project_id=project_id)
        return Response(BuildingFootprintSerializer(blds[:100], many=True).data)

class RoadListAPIView(APIView):
    def get(self, request):
        project_id = request.GET.get('project_id')
        roads = RoadFeature.objects.all()
        if project_id:
            roads = roads.filter(project_id=project_id)
        return Response(RoadFeatureSerializer(roads[:100], many=True).data)

class LandUseListAPIView(APIView):
    def get(self, request):
        project_id = request.GET.get('project_id')
        lus = LandUseFeature.objects.all()
        if project_id:
            lus = lus.filter(project_id=project_id)
        return Response(LandUseFeatureSerializer(lus[:100], many=True).data)


# --- VALIDATION API ---

class RunValidationAPIView(APIView):
    def post(self, request):
        project_id = request.data.get('project_id')
        if not project_id:
            return Response({'error': 'project_id required.'}, status=400)
        count = run_project_topology_validation(project_id)
        return Response({'message': 'Topology validation completed.', 'flagged_issues': count})

class ValidationResultsAPIView(APIView):
    def get(self, request):
        project_id = request.GET.get('project_id')
        results = ValidationResult.objects.all()
        if project_id:
            results = results.filter(project_id=project_id)
        return Response(ValidationResultSerializer(results[:100], many=True).data)

    def patch(self, request, pk):
        val = get_object_or_404(ValidationResult, id=pk)
        new_status = request.data.get('status')
        if new_status:
            val.status = new_status
            val.resolution_notes = request.data.get('resolution_notes', '')
            val.resolved_by = request.user
            val.resolved_at = timezone.now()
            val.save()
        return Response(ValidationResultSerializer(val).data)


# --- GROUND TRUTH API ---

class GroundTruthListAPIView(APIView):
    def get(self, request):
        project_id = request.GET.get('project_id')
        records = GroundTruthRecord.objects.all()
        if project_id:
            records = records.filter(project_id=project_id)
        return Response(GroundTruthRecordSerializer(records[:100], many=True).data)

class VerifyParcelAPIView(APIView):
    def post(self, request):
        parcel_id = request.data.get('parcel_id')
        new_status = request.data.get('status')
        comments = request.data.get('comments', '')

        if not parcel_id or not new_status:
            return Response({'error': 'parcel_id and status required.'}, status=400)

        parcel = get_object_or_404(Parcel, id=parcel_id)
        prev_status = parcel.verification_status
        parcel.verification_status = new_status
        parcel.surveyor_notes = comments
        parcel.save()

        VerificationHistory.objects.create(
            parcel=parcel,
            verified_by=request.user,
            previous_status=prev_status,
            new_status=new_status,
            original_geometry_geojson=parcel.geometry_geojson,
            reviewer_comments=comments
        )
        return Response({'message': 'Parcel verification recorded.', 'status': new_status})


# --- REPORTS API ---

class ReportsAPIView(APIView):
    def get(self, request):
        project_id = request.GET.get('project_id')
        reports = GeneratedReport.objects.all()
        if project_id:
            reports = reports.filter(project_id=project_id)
        return Response([
            {
                'id': r.id,
                'title': r.title,
                'type': r.report_type,
                'url': r.file.url if r.file else None,
                'created_at': r.created_at
            } for r in reports
        ])

class ExportAPIView(APIView):
    def get(self, request):
        project_id = request.GET.get('project_id')
        fmt = request.GET.get('format', 'geojson').lower()
        if not project_id:
            return Response({'error': 'project_id required.'}, status=400)
        project = get_object_or_404(MappingProject, id=project_id)

        if fmt == 'geojson':
            data = export_project_geojson(project)
            return Response(data)
        elif fmt == 'csv':
            csv_text = export_project_csv_register(project)
            return Response({'csv': csv_text})
        return Response({'error': 'Unsupported format.'}, status=400)

