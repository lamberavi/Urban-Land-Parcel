from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .services import get_dashboard_metrics, get_charts_data, load_demo_dataset
from projects.models import MappingProject
from datasets.models import Dataset, ProcessingJob
from accounts.models import ActivityLog

@login_required
def dashboard_home(request):
    metrics = get_dashboard_metrics()
    charts = get_charts_data()
    recent_projects = MappingProject.objects.all()[:5]
    recent_datasets = Dataset.objects.all()[:5]
    recent_jobs = ProcessingJob.objects.all()[:6]
    recent_activities = ActivityLog.objects.all()[:8]

    context = {
        'metrics': metrics,
        'charts': charts,
        'recent_projects': recent_projects,
        'recent_datasets': recent_datasets,
        'recent_jobs': recent_jobs,
        'recent_activities': recent_activities,
    }
    return render(request, 'dashboard/index.html', context)

@login_required
def load_demo_dataset_view(request):
    if not request.user.is_admin_role:
        messages.error(request, "Only Administrators can load the demonstration dataset.")
        return redirect('dashboard')

    if request.method == 'POST':
        project, msg = load_demo_dataset(request.user)
        messages.success(request, msg)
        return redirect('project_detail', project_id=project.id)

    return redirect('dashboard')

@login_required
def activity_logs_view(request):
    logs = ActivityLog.objects.all().order_by('-created_at')[:100]
    return render(request, 'dashboard/activity.html', {'logs': logs})
