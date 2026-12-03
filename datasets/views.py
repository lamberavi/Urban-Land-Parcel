from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from .models import Dataset, DatasetType, DatasetFormat, DatasetStatus
from .forms import DatasetUploadForm
from .processors import process_uploaded_dataset, trigger_dataset_preprocessing
from projects.models import MappingProject
from accounts.models import ActivityLog

@login_required
def dataset_list_view(request):
    project_id = request.GET.get('project')
    type_filter = request.GET.get('type')
    
    datasets = Dataset.objects.all()
    if project_id:
        datasets = datasets.filter(project_id=project_id)
    if type_filter:
        datasets = datasets.filter(dataset_type=type_filter)

    paginator = Paginator(datasets, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    projects = MappingProject.objects.all()

    return render(request, 'datasets/list.html', {
        'page_obj': page_obj,
        'projects': projects,
        'types': DatasetType.choices,
        'selected_project': project_id,
        'selected_type': type_filter,
    })

@login_required
def dataset_upload_view(request):
    project_id = request.GET.get('project')
    initial_data = {}
    if project_id:
        initial_data['project'] = project_id

    if request.method == 'POST':
        form = DatasetUploadForm(request.POST, request.FILES)
        if form.is_valid():
            dataset = form.save(commit=False)
            dataset.uploaded_by = request.user
            dataset.save()

            # Process metadata
            success = process_uploaded_dataset(dataset.id)

            ActivityLog.objects.create(
                user=request.user,
                action="DATASET_UPLOADED",
                details=f"Uploaded dataset '{dataset.name}' ({dataset.get_dataset_type_display()}) for project {dataset.project.name}.",
                project_id=dataset.project.id,
                ip_address=request.META.get('REMOTE_ADDR')
            )

            if success:
                messages.success(request, f"Dataset '{dataset.name}' uploaded and metadata parsed successfully.")
            else:
                messages.warning(request, f"Dataset uploaded, but metadata extraction encountered an issue: {dataset.error_message}")

            return redirect('dataset_detail', dataset_id=dataset.id)
    else:
        form = DatasetUploadForm(initial=initial_data)

    return render(request, 'datasets/upload.html', {'form': form})

@login_required
def dataset_detail_view(request, dataset_id):
    dataset = get_object_or_404(Dataset, id=dataset_id)
    return render(request, 'datasets/detail.html', {'dataset': dataset})

@login_required
def dataset_preprocess_view(request, dataset_id):
    dataset = get_object_or_404(Dataset, id=dataset_id)
    if request.method == 'POST':
        success = trigger_dataset_preprocessing(dataset.id)
        if success:
            messages.success(request, f"Preprocessing and 512x512 tile generation complete for '{dataset.name}'.")
        else:
            messages.error(request, "Tiling failed. Please check raster format and CRS.")
        return redirect('dataset_detail', dataset_id=dataset.id)
    return redirect('dataset_detail', dataset_id=dataset.id)

@login_required
def dataset_delete_view(request, dataset_id):
    dataset = get_object_or_404(Dataset, id=dataset_id)
    if not request.user.is_admin_role and dataset.uploaded_by != request.user:
        messages.error(request, "Permission denied to delete this dataset.")
        return redirect('dataset_list')

    if request.method == 'POST':
        project_id = dataset.project_id
        d_name = dataset.name
        # Delete file
        if dataset.file:
            try:
                dataset.file.delete(save=False)
            except Exception:
                pass
        dataset.delete()
        messages.success(request, f"Dataset '{d_name}' deleted.")
        return redirect('dataset_list')

    return render(request, 'datasets/delete.html', {'dataset': dataset})
