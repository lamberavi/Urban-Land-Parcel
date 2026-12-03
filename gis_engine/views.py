import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import JsonResponse
from .models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature, LandUseType, VerificationStatus
from projects.models import MappingProject
from ground_truth.models import VerificationHistory
from .coordinate_conversion import calculate_projected_area_and_perimeter
from accounts.models import ActivityLog

@login_required
def parcel_list_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    query = request.GET.get('q', '').strip()
    land_use_filter = request.GET.get('land_use', '').strip()
    status_filter = request.GET.get('status', '').strip()

    parcels = project.parcels.all()
    if query:
        parcels = parcels.filter(parcel_number__icontains=query)
    if land_use_filter:
        parcels = parcels.filter(land_use=land_use_filter)
    if status_filter:
        parcels = parcels.filter(verification_status=status_filter)

    paginator = Paginator(parcels, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'gis_engine/parcel_list.html', {
        'project': project,
        'page_obj': page_obj,
        'query': query,
        'land_use_filter': land_use_filter,
        'status_filter': status_filter,
        'land_uses': LandUseType.choices,
        'statuses': VerificationStatus.choices,
    })

@login_required
def parcel_detail_view(request, parcel_id):
    parcel = get_object_or_404(Parcel, id=parcel_id)
    buildings = parcel.buildings.all()
    validation_issues = parcel.validation_results.all()
    ground_truth_points = parcel.ground_truth_points.all()
    audit_trail = parcel.verification_audit_trail.all()

    return render(request, 'gis_engine/parcel_detail.html', {
        'parcel': parcel,
        'project': parcel.project,
        'buildings': buildings,
        'validation_issues': validation_issues,
        'ground_truth_points': ground_truth_points,
        'audit_trail': audit_trail,
        'statuses': VerificationStatus.choices,
    })

@login_required
def update_parcel_boundary_view(request, parcel_id):
    parcel = get_object_or_404(Parcel, id=parcel_id)
    
    # Check permissions
    if not (request.user.is_gis_officer_role or request.user.is_admin_role or request.user.is_surveyor_role):
        return JsonResponse({'success': False, 'error': 'Permission denied.'}, status=403)

    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            new_geojson = data.get('geometry')
            notes = data.get('notes', 'Boundary adjusted via interactive Web GIS.')

            if not new_geojson or 'coordinates' not in new_geojson:
                return JsonResponse({'success': False, 'error': 'Invalid GeoJSON geometry.'}, status=400)

            # Store original for audit trail
            orig_geom = parcel.geometry_geojson
            orig_status = parcel.verification_status

            # Calculate updated UTM area and perimeter
            area_m2, perim_m = calculate_projected_area_and_perimeter(
                new_geojson, parcel.project.center_latitude, parcel.project.center_longitude
            )

            parcel.geometry_geojson = new_geojson
            parcel.area_sqm = area_m2
            parcel.perimeter_m = perim_m
            parcel.verification_status = VerificationStatus.UNDER_REVIEW
            parcel.save()

            # Record audit trail
            VerificationHistory.objects.create(
                parcel=parcel,
                verified_by=request.user,
                previous_status=orig_status,
                new_status=VerificationStatus.UNDER_REVIEW,
                original_geometry_geojson=orig_geom,
                corrected_geometry_geojson=new_geojson,
                reviewer_comments=notes
            )

            ActivityLog.objects.create(
                user=request.user,
                action="PARCEL_BOUNDARY_EDITED",
                details=f"Modified geometry for Parcel {parcel.parcel_number}. New Area: {area_m2:.1f} m².",
                project_id=parcel.project_id
            )

            return JsonResponse({
                'success': True,
                'parcel_number': parcel.parcel_number,
                'area_sqm': area_m2,
                'perimeter_m': perim_m,
                'status': parcel.get_verification_status_display()
            })
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=500)

    return JsonResponse({'success': False, 'error': 'Invalid request method.'}, status=405)
