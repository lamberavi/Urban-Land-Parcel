import json
from django.shortcuts import get_object_or_404
from projects.models import MappingProject
from gis_engine.models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature
from validation.models import ValidationResult
from ground_truth.models import GroundTruthRecord
from datasets.models import Dataset, DatasetType

def get_project_map_layers(project_id):
    """
    Assembles structured GeoJSON layers, bounding bounds, and orthophoto overlays
    for the interactive Leaflet Web GIS map.
    """
    project = get_object_or_404(MappingProject, id=project_id)
    
    # 1. Parcels
    parcel_features = [p.get_geojson_feature() for p in project.parcels.all()]

    # 2. Buildings
    bld_features = [b.get_geojson_feature() for b in project.building_footprints.all()]

    # 3. Roads
    road_features = [r.get_geojson_feature() for r in project.roads.all()]

    # 4. Land Use
    lu_features = [lu.get_geojson_feature() for lu in project.land_uses.all()]

    # 5. Topology Validation Issues
    val_features = [v.get_geojson_feature() for v in project.validation_results.filter(status='OPEN')]

    # 6. Ground-Truth Benchmarks
    gt_features = [gt.get_geojson_feature() for gt in project.ground_truth_records.all()]

    # Drone Orthophoto layer if exists
    orthophoto = project.datasets.filter(dataset_type=DatasetType.ORTHOPHOTO).first()
    orthophoto_info = None
    if orthophoto and orthophoto.file:
        orthophoto_info = {
            'id': orthophoto.id,
            'name': orthophoto.name,
            'file_url': orthophoto.file.url,
            'bounds': orthophoto.metadata_json.get('bounds') if orthophoto.metadata_json else None
        }

    return {
        'project': {
            'id': project.id,
            'name': project.name,
            'center_lat': project.center_latitude,
            'center_lon': project.center_longitude,
        },
        'orthophoto': orthophoto_info,
        'layers': {
            'parcels': {
                'type': 'FeatureCollection',
                'features': parcel_features
            },
            'buildings': {
                'type': 'FeatureCollection',
                'features': bld_features
            },
            'roads': {
                'type': 'FeatureCollection',
                'features': road_features
            },
            'land_use': {
                'type': 'FeatureCollection',
                'features': lu_features
            },
            'validation_errors': {
                'type': 'FeatureCollection',
                'features': val_features
            },
            'ground_truth': {
                'type': 'FeatureCollection',
                'features': gt_features
            }
        }
    }
