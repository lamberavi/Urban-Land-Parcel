from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from .models import MappingProject, ProjectStatus
from .forms import ProjectForm
from accounts.models import ActivityLog

@login_required
def project_list_view(request):
    query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()

    projects = MappingProject.objects.all()
    if query:
        projects = projects.filter(name__icontains=query) | projects.filter(locality__icontains=query) | projects.filter(district__icontains=query)
    if status_filter:
        projects = projects.filter(status=status_filter)

    paginator = Paginator(projects, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'projects/list.html', {
        'page_obj': page_obj,
        'query': query,
        'status_filter': status_filter,
        'statuses': ProjectStatus.choices,
    })

@login_required
def project_create_view(request):
    if request.method == 'POST':
        form = ProjectForm(request.POST)
        if form.is_valid():
            project = form.save(commit=False)
            project.created_by = request.user
            project.save()

            ActivityLog.objects.create(
                user=request.user,
                action="PROJECT_CREATED",
                details=f"Created cadastral mapping project '{project.name}' in {project.district}, {project.state}.",
                project_id=project.id,
                ip_address=request.META.get('REMOTE_ADDR')
            )
            messages.success(request, f"Project '{project.name}' created successfully.")
            return redirect('project_detail', project_id=project.id)
    else:
        form = ProjectForm()

    return render(request, 'projects/create.html', {'form': form})

@login_required
def project_detail_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    datasets = project.datasets.all()
    parcels = project.parcels.all()[:15]
    buildings = project.building_footprints.all()[:10]
    validation_issues = project.validation_results.filter(status='OPEN')[:10]
    recent_jobs = project.processing_jobs.all()[:5]

    return render(request, 'projects/detail.html', {
        'project': project,
        'datasets': datasets,
        'parcels': parcels,
        'buildings': buildings,
        'validation_issues': validation_issues,
        'recent_jobs': recent_jobs,
    })

@login_required
def project_edit_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    if request.method == 'POST':
        form = ProjectForm(request.POST, instance=project)
        if form.is_valid():
            form.save()
            ActivityLog.objects.create(
                user=request.user,
                action="PROJECT_UPDATED",
                details=f"Updated details for project '{project.name}'.",
                project_id=project.id
            )
            messages.success(request, f"Project '{project.name}' updated successfully.")
            return redirect('project_detail', project_id=project.id)
    else:
        form = ProjectForm(instance=project)

    return render(request, 'projects/edit.html', {'form': form, 'project': project})

@login_required
def project_delete_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    if not request.user.is_admin_role:
        messages.error(request, "Only Administrators can delete projects.")
        return redirect('project_detail', project_id=project.id)

    if request.method == 'POST':
        p_name = project.name
        project.delete()
        ActivityLog.objects.create(
            user=request.user,
            action="PROJECT_DELETED",
            details=f"Deleted project '{p_name}'.",
            ip_address=request.META.get('REMOTE_ADDR')
        )
        messages.success(request, f"Project '{p_name}' has been deleted.")
        return redirect('project_list')

    return render(request, 'projects/delete.html', {'project': project})
