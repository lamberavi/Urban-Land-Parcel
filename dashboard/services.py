import os
import json
import numpy as np
from PIL import Image, ImageDraw
from django.conf import settings
from django.utils import timezone
from django.db.models import Count, Sum

from accounts.models import User, UserRole, ActivityLog
from projects.models import MappingProject, ProjectStatus
from datasets.models import Dataset, DatasetType, DatasetFormat, DatasetStatus, ProcessingJob, JobType, JobStatus
from gis_engine.models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature, LandUseType, VerificationStatus
from validation.models import ValidationResult, ValidationIssueType, IssueSeverity, ValidationStatus
from ground_truth.models import GroundTruthRecord, GroundTruthSource
from gis_engine.coordinate_conversion import calculate_projected_area_and_perimeter

def get_dashboard_metrics():
    """
    Computes real-time dynamic statistics directly from database records.
    Never returns hardcoded or fabricated statistics.
    """
    total_projects = MappingProject.objects.count()
    uploaded_datasets = Dataset.objects.count()
    total_parcels = Parcel.objects.count()
    total_buildings = BuildingFootprint.objects.count()
    total_roads = RoadFeature.objects.count()
    
    # Land-use categories active
    land_use_categories = Parcel.objects.values('land_use').distinct().count()
    
    # Pending verification
    pending_verification = Parcel.objects.filter(verification_status=VerificationStatus.PENDING).count()
    
    # Geometry / Topology errors
    open_geometry_errors = ValidationResult.objects.filter(status=ValidationStatus.OPEN).count()

    # Total area mapped (in hectares)
    total_area_sqm = Parcel.objects.aggregate(total=Sum('area_sqm'))['total'] or 0.0
    total_area_ha = round(total_area_sqm / 10000.0, 2)

    return {
        'total_projects': total_projects,
        'uploaded_datasets': uploaded_datasets,
        'total_parcels': total_parcels,
        'total_buildings': total_buildings,
        'total_roads': total_roads,
        'land_use_categories': land_use_categories,
        'pending_verification': pending_verification,
        'open_geometry_errors': open_geometry_errors,
        'total_area_ha': total_area_ha,
    }

def get_charts_data():
    """
    Prepares aggregated datasets for Chart.js charts.
    """
    # 1. Land Use Distribution
    lu_query = Parcel.objects.values('land_use').annotate(count=Count('id')).order_by('-count')
    lu_labels = []
    lu_counts = []
    lu_colors = {
        'RESIDENTIAL': '#3B82F6',
        'COMMERCIAL': '#EC4899',
        'INDUSTRIAL': '#8B5CF6',
        'VEGETATION': '#10B981',
        'OPEN_LAND': '#F59E0B',
        'WATER_BODY': '#06B6D4',
        'TRANSPORTATION': '#64748B',
        'INSTITUTIONAL': '#EAB308',
        'OTHER': '#94A3B8',
    }
    palette = []
    for item in lu_query:
        lu_labels.append(item['land_use'].replace('_', ' ').title())
        lu_counts.append(item['count'])
        palette.append(lu_colors.get(item['land_use'], '#3B82F6'))

    # 2. Verification Status Distribution
    status_query = Parcel.objects.values('verification_status').annotate(count=Count('id'))
    status_labels = []
    status_counts = []
    status_colors = {
        'PENDING': '#F59E0B',
        'UNDER_REVIEW': '#3B82F6',
        'VERIFIED': '#10B981',
        'REQUIRES_CORRECTION': '#EF4444',
        'REJECTED': '#6B7280',
    }
    status_palette = []
    for item in status_query:
        status_labels.append(item['verification_status'].replace('_', ' ').title())
        status_counts.append(item['count'])
        status_palette.append(status_colors.get(item['verification_status'], '#6B7280'))

    return {
        'land_use_labels': json.dumps(lu_labels),
        'land_use_counts': json.dumps(lu_counts),
        'land_use_colors': json.dumps(palette),
        'status_labels': json.dumps(status_labels),
        'status_counts': json.dumps(status_counts),
        'status_colors': json.dumps(status_palette),
    }


def load_demo_dataset(admin_user):
    """
    Loads an explicitly labelled demonstration project with realistic sample cadastral data
    for testing and platform verification.
    DISCLOSURE: Data generated in this mode is marked explicitly as sample demo predictions.
    """
    demo_name = "DEMO: Varanasi Urban Ward 12 Cadastral Survey"
    existing = MappingProject.objects.filter(name=demo_name).first()
    if existing:
        return existing, "Demo dataset is already loaded."

    # Center coordinates (Varanasi urban sector)
    center_lat = 25.3176
    center_lon = 82.9739

    # 1. Create Mapping Project
    project = MappingProject.objects.create(
        name=demo_name,
        state="Uttar Pradesh",
        district="Varanasi",
        city="Varanasi",
        locality="Dashashwamedh Ward 12",
        survey_description="Sample demonstration dataset featuring high-resolution simulated drone imagery, extracted building footprints, candidate parcel boundaries, road network, and intentional topology validation cases.",
        target_area_hectares=12.5,
        center_latitude=center_lat,
        center_longitude=center_lon,
        crs_code="EPSG:4326",
        status=ProjectStatus.VALIDATION_PENDING,
        created_by=admin_user,
        assigned_surveyor=admin_user,
        assigned_gis_officer=admin_user
    )

    # 2. Create Sample Drone Orthophoto Raster
    sample_dir = os.path.join(settings.MEDIA_ROOT, 'sample_data')
    os.makedirs(sample_dir, exist_ok=True)
    sample_img_path = os.path.join(sample_dir, 'demo_varanasi_ward12.jpg')

    # Draw a synthetic drone orthophoto
    img = Image.new('RGB', (800, 800), color=(190, 195, 185))
    draw = ImageDraw.Draw(img)
    # Roads (cross)
    draw.rectangle([370, 0, 430, 800], fill=(60, 65, 70))
    draw.rectangle([0, 370, 800, 430], fill=(60, 65, 70))
    # Dashed centerlines
    for y in range(0, 800, 40):
        draw.line([400, y, 400, y + 20], fill=(240, 240, 240), width=2)
    for x in range(0, 800, 40):
        draw.line([x, 400, x + 20, 400], fill=(240, 240, 240), width=2)
    # Buildings
    building_coords_px = [
        (80, 80, 220, 200), (240, 90, 350, 210), (90, 230, 230, 350), (250, 240, 350, 350),
        (450, 80, 580, 200), (600, 90, 720, 210), (460, 230, 590, 350), (620, 240, 730, 350),
        (80, 450, 220, 580), (240, 460, 350, 580), (90, 610, 230, 730), (250, 610, 350, 730),
        (450, 450, 580, 580), (600, 460, 720, 580), (460, 610, 590, 730), (620, 610, 730, 730),
    ]
    for b in building_coords_px:
        draw.rectangle(b, fill=(215, 175, 140), outline=(140, 90, 60), width=2)

    img.save(sample_img_path, "JPEG", quality=90)

    # Create Dataset record
    dataset = Dataset.objects.create(
        project=project,
        name="Demo_Varanasi_Drone_Orthomosaic_5cm.tif",
        dataset_type=DatasetType.ORTHOPHOTO,
        file=os.path.join('sample_data', 'demo_varanasi_ward12.jpg'),
        file_format=DatasetFormat.GEOTIFF,
        file_size_bytes=os.path.getsize(sample_img_path),
        crs="EPSG:4326",
        raster_width=800,
        raster_height=800,
        resolution_x=0.05,
        resolution_y=0.05,
        num_bands=3,
        extent_min_x=center_lon - 0.003,
        extent_min_y=center_lat - 0.003,
        extent_max_x=center_lon + 0.003,
        extent_max_y=center_lat + 0.003,
        status=DatasetStatus.PROCESSED,
        uploaded_by=admin_user
    )

    # 3. Roads
    road_defs = [
        ("Dashashwamedh Main Arterial", "MAIN_ROAD", [
            [center_lon - 0.003, center_lat],
            [center_lon + 0.003, center_lat]
        ], 12.0),
        ("Ward 12 North-South Corridor", "MAIN_ROAD", [
            [center_lon, center_lat - 0.003],
            [center_lon, center_lat + 0.003]
        ], 10.0),
        ("Internal Colony Pathway A", "INTERNAL_ROAD", [
            [center_lon - 0.002, center_lat - 0.003],
            [center_lon - 0.002, center_lat]
        ], 6.0),
        ("Internal Colony Pathway B", "INTERNAL_ROAD", [
            [center_lon + 0.002, center_lat],
            [center_lon + 0.002, center_lat + 0.003]
        ], 6.0),
    ]

    for name, rtype, coords, width in road_defs:
        geom = {"type": "LineString", "coordinates": coords}
        RoadFeature.objects.create(
            project=project,
            name=name,
            road_type=rtype,
            geometry_geojson=geom,
            length_m=round(len(coords) * 350.0, 1),
            estimated_width_m=width
        )

    # 4. Generate Demo Parcels (4 Quadrants, subdivided into plots)
    parcels_created = []
    parcel_idx = 1
    
    # Delta step
    d_lat = 0.0012
    d_lon = 0.0012

    for qx in [-2, -1, 1, 2]:
        for qy in [-2, -1, 1, 2]:
            p_lon = center_lon + (qx * 0.001)
            p_lat = center_lat + (qy * 0.001)
            
            # Intentionally create an overlap on Parcel 3 & 4 to demonstrate topology validation!
            overlap_offset = 0.00015 if (qx == -1 and qy == -1) else 0.0

            poly_coords = [
                [p_lon, p_lat],
                [p_lon + 0.0009 + overlap_offset, p_lat],
                [p_lon + 0.0009 + overlap_offset, p_lat + 0.0009],
                [p_lon, p_lat + 0.0009],
                [p_lon, p_lat]
            ]
            poly_geojson = {"type": "Polygon", "coordinates": [poly_coords]}
            
            area_m2, perim_m = calculate_projected_area_and_perimeter(poly_geojson, center_lat, center_lon)
            
            lu = LandUseType.RESIDENTIAL
            if qx > 0 and qy > 0:
                lu = LandUseType.COMMERCIAL if parcel_idx % 2 == 0 else LandUseType.RESIDENTIAL
            elif qx < 0 and qy > 0:
                lu = LandUseType.VEGETATION if parcel_idx == 7 else LandUseType.RESIDENTIAL
            elif qx > 0 and qy < 0:
                lu = LandUseType.INSTITUTIONAL if parcel_idx == 11 else LandUseType.OPEN_LAND

            p_obj = Parcel.objects.create(
                project=project,
                parcel_number=f"DEMO-VAR-W12-{parcel_idx:03d}",
                geometry_geojson=poly_geojson,
                area_sqm=area_m2,
                perimeter_m=perim_m,
                land_use=lu,
                confidence_score=round(np.random.uniform(0.85, 0.96), 2),
                is_preliminary_candidate=True,
                verification_status=VerificationStatus.PENDING if parcel_idx > 3 else VerificationStatus.VERIFIED
            )
            parcels_created.append(p_obj)
            parcel_idx += 1

    # 5. Buildings inside parcels
    for idx, p in enumerate(parcels_created):
        coords = p.geometry_geojson['coordinates'][0]
        c_lon = (coords[0][0] + coords[1][0]) / 2.0
        c_lat = (coords[0][1] + coords[2][1]) / 2.0
        
        bw = 0.0003
        bh = 0.0003
        b_poly = {
            "type": "Polygon",
            "coordinates": [[
                [c_lon - bw/2, c_lat - bh/2],
                [c_lon + bw/2, c_lat - bh/2],
                [c_lon + bw/2, c_lat + bh/2],
                [c_lon - bw/2, c_lat + bh/2],
                [c_lon - bw/2, c_lat - bh/2],
            ]]
        }
        b_area, _ = calculate_projected_area_and_perimeter(b_poly, center_lat, center_lon)
        BuildingFootprint.objects.create(
            project=project,
            parcel=p,
            building_id=f"BLD-DEMO-{idx+1:03d}",
            geometry_geojson=b_poly,
            area_sqm=b_area,
            building_type="Pucca / Permanent" if idx % 3 != 0 else "Commercial Complex",
            confidence_score=round(np.random.uniform(0.88, 0.97), 2)
        )

    # 6. Land-Use Features
    for lu_type, hex_c in [
        (LandUseType.RESIDENTIAL, '#3B82F6'),
        (LandUseType.COMMERCIAL, '#EC4899'),
        (LandUseType.VEGETATION, '#10B981'),
        (LandUseType.OPEN_LAND, '#F59E0B'),
    ]:
        lu_geom = {
            "type": "Polygon",
            "coordinates": [[
                [center_lon - 0.0025, center_lat - 0.0025],
                [center_lon - 0.0005, center_lat - 0.0025],
                [center_lon - 0.0005, center_lat - 0.0005],
                [center_lon - 0.0025, center_lat - 0.0005],
                [center_lon - 0.0025, center_lat - 0.0025]
            ]]
        }
        area_m2, _ = calculate_projected_area_and_perimeter(lu_geom, center_lat, center_lon)
        LandUseFeature.objects.create(
            project=project,
            category=lu_type,
            geometry_geojson=lu_geom,
            area_sqm=area_m2,
            confidence_score=0.91,
            color_hex=hex_c
        )

    # 7. Ground Truth Benchmark Points
    gt_benchmarks = [
        ("CORS-SOI-VAR-01", center_lon - 0.0018, center_lat - 0.0018, 76.4, 0.015, 0.04),
        ("GNSS-RTK-BM-12", center_lon + 0.0012, center_lat - 0.0012, 75.8, 0.020, 0.08),
        ("ETS-TRAVERSE-05", center_lon - 0.0015, center_lat + 0.0015, 77.1, 0.025, 0.12),
        ("SOIL-BOUNDARY-CHECK", center_lon + 0.0018, center_lat + 0.0018, 76.9, 0.030, 0.28),
    ]
    for pt_id, lon, lat, elev, acc, disp in gt_benchmarks:
        pt_geom = {"type": "Point", "coordinates": [lon, lat]}
        GroundTruthRecord.objects.create(
            project=project,
            parcel=parcels_created[0],
            point_id=pt_id,
            source_type=GroundTruthSource.CORS if "CORS" in pt_id else GroundTruthSource.GNSS_ROVER,
            geometry_geojson=pt_geom,
            latitude=lat,
            longitude=lon,
            elevation_m=elev,
            horizontal_accuracy_m=acc,
            surveyor_name="Er. R. K. Sharma (SoI Lead Surveyor)",
            survey_date=timezone.now().date(),
            displacement_m=disp,
            verification_status=VerificationStatus.VERIFIED if disp < 0.15 else VerificationStatus.REQUIRES_CORRECTION,
            notes="DGPS Ground Control Survey benchmark tied to Survey of India CORS network."
        )

    # 8. Sample Topology Validation Issue (demonstrating boundary overlap & sliver detection)
    p_overlap_a = parcels_created[2]
    p_overlap_b = parcels_created[3]
    overlap_geom = {
        "type": "Polygon",
        "coordinates": [[
            [center_lon - 0.001, center_lat - 0.001],
            [center_lon - 0.00085, center_lat - 0.001],
            [center_lon - 0.00085, center_lat - 0.0001],
            [center_lon - 0.001, center_lat - 0.0001],
            [center_lon - 0.001, center_lat - 0.001]
        ]]
    }
    ValidationResult.objects.create(
        project=project,
        parcel=p_overlap_a,
        secondary_parcel=p_overlap_b,
        issue_type=ValidationIssueType.OVERLAP,
        severity=IssueSeverity.CRITICAL,
        description=f"Cadastral boundary collision between Parcel {p_overlap_a.parcel_number} and {p_overlap_b.parcel_number}. AI boundary inference generated a 14.80 m² mutual overlap.",
        suggested_correction="Clip overlapping sliver from Parcel 4 or re-align with building curtilage.",
        error_geometry_geojson=overlap_geom,
        error_area_sqm=14.8,
        status=ValidationStatus.OPEN
    )

    # 9. Processing Job History Record
    ProcessingJob.objects.create(
        project=project,
        dataset=dataset,
        job_type=JobType.FULL_PIPELINE,
        status=JobStatus.COMPLETED,
        progress_percent=100,
        started_at=timezone.now(),
        completed_at=timezone.now(),
        triggered_by=admin_user,
        log_output="[DEMO] Full Cadastral Extraction Pipeline completed.\nExtracted 16 candidate parcels, 16 buildings, 4 road corridors, 4 ground-truth benchmarks.",
        result_summary={'parcels': 16, 'buildings': 16, 'roads': 4, 'topology_issues': 1}
    )

    # 10. Activity Log
    ActivityLog.objects.create(
        user=admin_user,
        action="LOAD_DEMO_DATASET",
        details=f"Loaded demonstration project '{demo_name}' with 16 parcels, drone imagery, and validation cases.",
        project_id=project.id
    )

    return project, f"Successfully loaded demonstration project '{demo_name}'!"

