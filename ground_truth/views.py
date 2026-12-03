import os
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import GroundTruthRecord, VerificationHistory, GroundTruthSource
from .verification import parse_gnss_csv, evaluate_ground_truth_displacement
from projects.models import MappingProject
from gis_engine.models import Parcel, VerificationStatus
from accounts.models import ActivityLog

@login_required
def ground_truth_index_view(request):
    project = MappingProject.objects.first()
    if project:
        return redirect('ground_truth_dashboard', project_id=project.id)
    return redirect('project_list')

@login_required
def ground_truth_dashboard_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    records = project.ground_truth_records.all()
    recent_verifications = VerificationHistory.objects.filter(parcel__project=project)[:10]

    verified_count = records.filter(verification_status=VerificationStatus.VERIFIED).count()
    pending_count = records.filter(verification_status=VerificationStatus.PENDING).count()
    correction_count = records.filter(verification_status=VerificationStatus.REQUIRES_CORRECTION).count()

    return render(request, 'ground_truth/dashboard.html', {
        'project': project,
        'records': records,
        'recent_verifications': recent_verifications,
        'verified_count': verified_count,
        'pending_count': pending_count,
        'correction_count': correction_count,
        'statuses': VerificationStatus.choices,
    })

@login_required
def upload_ground_truth_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    if request.method == 'POST':
        csv_file = request.FILES.get('csv_file')
        surveyor_name = request.POST.get('surveyor_name', request.user.get_full_name() or request.user.username)

        if not csv_file:
            messages.error(request, "Please select a GNSS / RTK coordinate CSV file.")
            return redirect('ground_truth_dashboard', project_id=project.id)

        # Save temporarily
        temp_dir = os.path.join(settings.MEDIA_ROOT, 'temp')
        os.makedirs(temp_dir, exist_ok=True)
        temp_path = os.path.join(temp_dir, csv_file.name)
        with open(temp_path, 'wb+') as dest:
            for chunk in csv_file.chunks():
                dest.write(chunk)

        try:
            created = parse_gnss_csv(temp_path, project, surveyor_name=surveyor_name)
            # Evaluate displacement
            eval_count = evaluate_ground_truth_displacement(project.id)

            ActivityLog.objects.create(
                user=request.user,
                action="GNSS_GROUND_TRUTH_IMPORTED",
                details=f"Imported {len(created)} GNSS ground truth coordinates for '{project.name}'.",
                project_id=project.id
            )
            messages.success(request, f"Successfully imported {len(created)} GNSS survey benchmarks. Analyzed displacement against {eval_count} boundaries.")
        except Exception as e:
            messages.error(request, f"Error processing GNSS CSV: {str(e)}")
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

        return redirect('ground_truth_dashboard', project_id=project.id)

    return render(request, 'ground_truth/upload.html', {'project': project})

@login_required
def verify_parcel_view(request, parcel_id):
    parcel = get_object_or_404(Parcel, id=parcel_id)
    project_id = parcel.project_id

    # Check officer permissions
    if not (request.user.is_gis_officer_role or request.user.is_admin_role):
        messages.error(request, "Cadastral boundary verification requires GIS Officer or Administrator credentials.")
        return redirect('parcel_detail', parcel_id=parcel.id)

    if request.method == 'POST':
        new_status = request.POST.get('verification_status')
        comments = request.POST.get('reviewer_comments', '')

        if new_status in VerificationStatus.values:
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

            ActivityLog.objects.create(
                user=request.user,
                action="PARCEL_VERIFIED",
                details=f"Parcel {parcel.parcel_number} status updated to {parcel.get_verification_status_display()}.",
                project_id=project_id
            )

            messages.success(request, f"Parcel {parcel.parcel_number} verified: Status updated to {parcel.get_verification_status_display()}.")
        return redirect('parcel_detail', parcel_id=parcel.id)

    return redirect('parcel_detail', parcel_id=parcel.id)
