import json
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from projects.models import MappingProject
from gis_engine.models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature
from validation.models import ValidationResult
from ground_truth.models import GroundTruthRecord
from datasets.models import Dataset, DatasetType

@login_required
def map_index_view(request):
    projects = MappingProject.objects.all()
    first_project = projects.first()
    if first_project:
        return redirect('map_view', project_id=first_project.id)
    return render(request, 'mapviewer/index.html', {'projects': projects})

@login_required
def map_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    all_projects = MappingProject.objects.all()
    orthophoto = project.datasets.filter(dataset_type=DatasetType.ORTHOPHOTO).first()
    
    # Summary counters
    total_parcels = project.parcels.count()
    total_buildings = project.building_footprints.count()
    total_roads = project.roads.count()
    total_validation_errors = project.validation_results.filter(status='OPEN').count()
    total_ground_truth = project.ground_truth_records.count()

    context = {
        'project': project,
        'all_projects': all_projects,
        'orthophoto': orthophoto,
        'total_parcels': total_parcels,
        'total_buildings': total_buildings,
        'total_roads': total_roads,
        'total_validation_errors': total_validation_errors,
        'total_ground_truth': total_ground_truth,
        'center_lat': project.center_latitude,
        'center_lon': project.center_longitude,
    }
    return render(request, 'mapviewer/map.html', context)

@login_required
def project_layers_geojson(request, project_id):
    """
    Returns structured GeoJSON for all layers of a project:
    parcels, buildings, roads, land_use, validation_errors, and ground_truth.
    """
    project = get_object_or_404(MappingProject, id=project_id)
    
    # 1. Parcels
    parcel_features = []
    for p in project.parcels.all():
        parcel_features.append(p.get_geojson_feature())

    # 2. Buildings
    bld_features = []
    for b in project.building_footprints.all():
        bld_features.append(b.get_geojson_feature())

    # 3. Roads
    road_features = []
    for r in project.roads.all():
        road_features.append(r.get_geojson_feature())

    # 4. Land Use
    lu_features = []
    for lu in project.land_uses.all():
        lu_features.append(lu.get_geojson_feature())

    # 5. Validation Errors
    val_features = []
    for v in project.validation_results.filter(status='OPEN'):
        if v.error_geometry_geojson:
            val_features.append(v.get_geojson_feature())

    # 6. Ground Truth
    gt_features = []
    for gt in project.ground_truth_records.all():
        gt_features.append(gt.get_geojson_feature())

    # Orthophoto overlay metadata if available
    orthophoto = project.datasets.filter(dataset_type=DatasetType.ORTHOPHOTO).first()
    ortho_meta = None
    if orthophoto and orthophoto.file and orthophoto.bounding_box:
        ortho_meta = {
            'url': orthophoto.file.url,
            'bounds': [
                [orthophoto.extent_min_y, orthophoto.extent_min_x],
                [orthophoto.extent_max_y, orthophoto.extent_max_x]
            ]
        }

    return JsonResponse({
        'type': 'FeatureCollectionGroup',
        'project': {
            'id': project.id,
            'name': project.name,
            'locality': project.locality,
            'district': project.district,
            'center': [project.center_latitude, project.center_longitude],
        },
        'orthophoto_overlay': ortho_meta,
        'parcels': {'type': 'FeatureCollection', 'features': parcel_features},
        'buildings': {'type': 'FeatureCollection', 'features': bld_features},
        'roads': {'type': 'FeatureCollection', 'features': road_features},
        'land_use': {'type': 'FeatureCollection', 'features': lu_features},
        'validation_errors': {'type': 'FeatureCollection', 'features': val_features},
        'ground_truth': {'type': 'FeatureCollection', 'features': gt_features},
    })
