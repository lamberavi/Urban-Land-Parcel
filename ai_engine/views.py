import os
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from projects.models import MappingProject
from datasets.models import Dataset, ProcessingJob, JobType, JobStatus
from .prediction import execute_extraction_pipeline
from .inference import (
    BUILDING_MODEL_PATH, ROAD_MODEL_PATH, LANDUSE_MODEL_PATH, get_device
)
from accounts.models import ActivityLog

@login_required
def ai_extraction_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    datasets = project.datasets.all()
    recent_jobs = project.processing_jobs.all()[:5]

    # Model status inspection
    model_status = {
        'device': str(get_device()),
        'building_model_exists': os.path.exists(BUILDING_MODEL_PATH),
        'road_model_exists': os.path.exists(ROAD_MODEL_PATH),
        'landuse_model_exists': os.path.exists(LANDUSE_MODEL_PATH),
        'building_path': BUILDING_MODEL_PATH,
        'road_path': ROAD_MODEL_PATH,
        'landuse_path': LANDUSE_MODEL_PATH,
    }

    return render(request, 'ai_engine/extraction.html', {
        'project': project,
        'datasets': datasets,
        'recent_jobs': recent_jobs,
        'model_status': model_status,
    })

@login_required
def start_ai_processing_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    if request.method == 'POST':
        dataset_id = request.POST.get('dataset_id')
        job_type = request.POST.get('job_type', 'FULL_PIPELINE')

        job = ProcessingJob.objects.create(
            project=project,
            dataset_id=dataset_id if dataset_id else None,
            job_type=job_type,
            status=JobStatus.PENDING,
            progress_percent=5,
            triggered_by=request.user,
            log_output="Initiating pipeline job..."
        )

        try:
            # Execute pipeline
            execute_extraction_pipeline(project.id, dataset_id=dataset_id, job_id=job.id, user=request.user)
            
            ActivityLog.objects.create(
                user=request.user,
                action="AI_EXTRACTION_COMPLETED",
                details=f"Completed AI Cadastral Extraction for '{project.name}'.",
                project_id=project.id,
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.success(request, f"AI Cadastral Feature Extraction completed for '{project.name}'. Preliminary parcels and footprints generated.")
            return redirect('map_view', project_id=project.id)
        except Exception as e:
            messages.error(request, f"Feature extraction encountered an error: {str(e)}")
            return redirect('ai_extraction', project_id=project.id)

    return redirect('ai_extraction', project_id=project.id)

@login_required
def job_status_view(request, job_id):
    job = get_object_or_404(ProcessingJob, id=job_id)
    return JsonResponse({
        'id': job.id,
        'status': job.status,
        'status_display': job.get_status_display(),
        'progress': job.progress_percent,
        'logs': job.log_output,
        'error': job.error_details,
        'results': job.result_summary,
        'started_at': job.started_at.strftime('%H:%M:%S') if job.started_at else None,
        'completed_at': job.completed_at.strftime('%H:%M:%S') if job.completed_at else None,
    })
