from django.urls import path
from . import views

urlpatterns = [
    path('extraction/<int:project_id>/', views.ai_extraction_view, name='ai_extraction'),
    path('process/<int:project_id>/', views.start_ai_processing_view, name='start_ai_processing'),
    path('jobs/<int:job_id>/status/', views.job_status_view, name='job_status'),
]

