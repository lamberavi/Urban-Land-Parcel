from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .api_views import (
    RegisterAPIView, LoginAPIView, LogoutAPIView, ProfileAPIView,
    ProjectViewSet, DatasetViewSet,
    StartProcessingAPIView, JobStatusAPIView, JobHistoryAPIView,
    AIBuildingsAPIView, AIRoadsAPIView, AILandUseAPIView, AIParcelsAPIView,
    ParcelListAPIView, BuildingListAPIView, RoadListAPIView, LandUseListAPIView,
    RunValidationAPIView, ValidationResultsAPIView,
    GroundTruthListAPIView, VerifyParcelAPIView,
    ReportsAPIView, ExportAPIView
)

router = DefaultRouter()
router.register(r'projects', ProjectViewSet, basename='api_projects')
router.register(r'datasets', DatasetViewSet, basename='api_datasets')

urlpatterns = [
    # Auth
    path('auth/register/', RegisterAPIView.as_view(), name='api_register'),
    path('auth/login/', LoginAPIView.as_view(), name='api_login'),
    path('auth/logout/', LogoutAPIView.as_view(), name='api_logout'),
    path('auth/profile/', ProfileAPIView.as_view(), name='api_profile'),

    # Viewsets (Projects & Datasets)
    path('', include(router.urls)),

    # Processing
    path('processing/start/', StartProcessingAPIView.as_view(), name='api_proc_start'),
    path('processing/<int:pk>/status/', JobStatusAPIView.as_view(), name='api_proc_status'),
    path('processing/history/', JobHistoryAPIView.as_view(), name='api_proc_history'),

    # AI Feature Extraction
    path('ai/buildings/', AIBuildingsAPIView.as_view(), name='api_ai_buildings'),
    path('ai/roads/', AIRoadsAPIView.as_view(), name='api_ai_roads'),
    path('ai/landuse/', AILandUseAPIView.as_view(), name='api_ai_landuse'),
    path('ai/parcels/', AIParcelsAPIView.as_view(), name='api_ai_parcels'),

    # GIS Layers
    path('gis/parcels/', ParcelListAPIView.as_view(), name='api_gis_parcels'),
    path('gis/buildings/', BuildingListAPIView.as_view(), name='api_gis_buildings'),
    path('gis/roads/', RoadListAPIView.as_view(), name='api_gis_roads'),
    path('gis/landuse/', LandUseListAPIView.as_view(), name='api_gis_landuse'),

    # Validation
    path('validation/run/', RunValidationAPIView.as_view(), name='api_val_run'),
    path('validation/results/', ValidationResultsAPIView.as_view(), name='api_val_results'),
    path('validation/results/<int:pk>/', ValidationResultsAPIView.as_view(), name='api_val_result_detail'),

    # Ground Truth
    path('ground-truth/', GroundTruthListAPIView.as_view(), name='api_gt_list'),
    path('ground-truth/verify/', VerifyParcelAPIView.as_view(), name='api_gt_verify'),

    # Reports
    path('reports/', ReportsAPIView.as_view(), name='api_reports_list'),
    path('reports/export/', ExportAPIView.as_view(), name='api_reports_export'),
]
