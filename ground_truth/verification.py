import csv
import logging
from shapely.geometry import Point, Polygon, shape, mapping
from django.utils import timezone
from .models import GroundTruthRecord, VerificationHistory, GroundTruthSource
from gis_engine.models import Parcel, VerificationStatus
from projects.models import MappingProject
from gis_engine.spatial_operations import calculate_boundary_displacement, calculate_iou

logger = logging.getLogger(__name__)

def parse_gnss_csv(csv_path, project, surveyor_name="Field Surveyor"):
    """
    Parses GNSS / CORS Rover CSV dataset.
    Recognizes headers: point_id / id / name, latitude / lat / y, longitude / lon / lng / x, elevation / elev / z, accuracy.
    Creates GroundTruthRecord instances.
    """
    records_created = []
    with open(csv_path, 'r', encoding='utf-8', errors='ignore') as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader):
            # Normalize keys
            row_lower = {k.lower().strip(): v.strip() for k, v in row.items() if k}
            
            p_id = row_lower.get('point_id') or row_lower.get('id') or row_lower.get('name') or f"GNSS-{idx+1:03d}"
            lat_str = row_lower.get('latitude') or row_lower.get('lat') or row_lower.get('y')
            lon_str = row_lower.get('longitude') or row_lower.get('lon') or row_lower.get('lng') or row_lower.get('x')
            elev_str = row_lower.get('elevation') or row_lower.get('elev') or row_lower.get('z') or '0'
            acc_str = row_lower.get('accuracy') or row_lower.get('horizontal_accuracy') or '0.03'

            if not lat_str or not lon_str:
                continue

            try:
                lat = float(lat_str)
                lon = float(lon_str)
                elev = float(elev_str)
                acc = float(acc_str)
            except ValueError:
                continue

            pt = Point(lon, lat)
            rec = GroundTruthRecord.objects.create(
                project=project,
                point_id=p_id,
                source_type=GroundTruthSource.GNSS_ROVER,
                geometry_geojson=mapping(pt),
                latitude=lat,
                longitude=lon,
                elevation_m=elev,
                horizontal_accuracy_m=acc,
                surveyor_name=surveyor_name,
                survey_date=timezone.now().date(),
                verification_status=VerificationStatus.PENDING
            )
            records_created.append(rec)

    return records_created

def evaluate_ground_truth_displacement(project_id):
    """
    Performs boundary displacement and accuracy analysis.
    Compares verified GNSS benchmark points and field polygons against preliminary AI parcel candidate lines.
    """
    project = MappingProject.objects.get(id=project_id)
    gt_records = list(GroundTruthRecord.objects.filter(project=project))
    parcels = list(Parcel.objects.filter(project=project))

    if not gt_records or not parcels:
        return 0

    evaluated_count = 0
    for gt in gt_records:
        gt_geom = shape(gt.geometry_geojson)
        
        # Find closest parcel
        closest_parcel = None
        min_dist = float('inf')

        for p in parcels:
            p_geom = shape(p.geometry_geojson)
            dist = calculate_boundary_displacement(
                p_geom, gt_geom, project.center_latitude, project.center_longitude
            )
            if dist < min_dist:
                min_dist = dist
                closest_parcel = p

        gt.parcel = closest_parcel
        gt.displacement_m = min_dist

        # If GT is a polygon, also calculate IoU
        if gt_geom.geom_type in ['Polygon', 'MultiPolygon'] and closest_parcel:
            p_geom = shape(closest_parcel.geometry_geojson)
            gt.iou_overlap = calculate_iou(p_geom, gt_geom)

        # Status determination: < 0.15m is considered verified urban cadastral match
        if min_dist <= 0.15:
            gt.verification_status = VerificationStatus.VERIFIED
        elif min_dist <= 0.50:
            gt.verification_status = VerificationStatus.REQUIRES_CORRECTION
        else:
            gt.verification_status = VerificationStatus.REQUIRES_CORRECTION

        gt.save()
        evaluated_count += 1

    return evaluated_count

