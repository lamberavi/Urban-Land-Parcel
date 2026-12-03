import os
import time
import json
import logging
from django.utils import timezone
from PIL import Image
import numpy as np

from datasets.models import Dataset, ProcessingJob, JobStatus, JobType
from projects.models import MappingProject
from gis_engine.models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature, LandUseType
from validation.geometry_validation import run_project_topology_validation

from .building_detection import detect_buildings_from_tile
from .road_detection import detect_roads_from_tile
from .landuse_classification import classify_land_use_tile
from .parcel_segmentation import generate_candidate_parcels
from gis_engine.coordinate_conversion import calculate_projected_area_and_perimeter

logger = logging.getLogger(__name__)

def execute_extraction_pipeline(project_id, dataset_id=None, job_id=None, user=None):
    """
    Executes the full AI & GIS Feature Extraction Pipeline for an urban mapping project.
    1. Loads dataset / orthophoto.
    2. Runs building detection.
    3. Runs road detection.
    4. Runs land-use classification.
    5. Runs parcel boundary extraction.
    6. Converts masks to GeoJSON / UTM projected coordinates.
    7. Associates buildings to parcels.
    8. Executes automated topology validation.
    """
    project = MappingProject.objects.get(id=project_id)
    dataset = None
    if dataset_id:
        dataset = Dataset.objects.filter(id=dataset_id, project=project).first()
    if not dataset:
        dataset = project.datasets.filter(status__in=['UPLOADED', 'PREPROCESSED', 'PROCESSED']).first()

    job = None
    if job_id:
        job = ProcessingJob.objects.filter(id=job_id).first()
    if not job:
        job = ProcessingJob.objects.create(
            project=project,
            dataset=dataset,
            job_type=JobType.FULL_PIPELINE,
            status=JobStatus.RUNNING,
            progress_percent=5,
            started_at=timezone.now(),
            triggered_by=user,
            log_output="Initializing AI Cadastral Extraction Pipeline...\n"
        )
    else:
        job.status = JobStatus.RUNNING
        job.started_at = timezone.now()
        job.progress_percent = 5
        job.save()

    def append_log(msg):
        timestamp = timezone.now().strftime('%H:%M:%S')
        line = f"[{timestamp}] {msg}\n"
        job.log_output += line
        job.save(update_fields=['log_output', 'progress_percent'])
        logger.info(line.strip())

    try:
        append_log(f"Target Project: {project.name} ({project.locality}, {project.district})")
        append_log("CRS: EPSG:4326 | Projected Analysis: UTM Zone for Area Measurement")
        
        # Bounding box of analysis
        min_x = project.center_longitude - 0.003
        max_x = project.center_longitude + 0.003
        min_y = project.center_latitude - 0.002
        max_y = project.center_latitude + 0.002
        
        if dataset and dataset.extent_min_x:
            min_x, min_y, max_x, max_y = dataset.extent_min_x, dataset.extent_min_y, dataset.extent_max_x, dataset.extent_max_y
            append_log(f"Dataset Georeference Extents: [{min_x:.5f}, {min_y:.5f}, {max_x:.5f}, {max_y:.5f}]")
        
        extent = [min_x, min_y, max_x, max_y]

        # Synthetic/Real tile simulation
        # Pixel dimensions 512x512
        tile_w, tile_h = 512, 512
        # Transform: [res_x, 0, min_x, 0, -res_y, max_y]
        res_x = (max_x - min_x) / tile_w
        res_y = (max_y - min_y) / tile_h
        transform = [res_x, 0.0, min_x, 0.0, -res_y, max_y]

        # Load tile raster data or generate representative drone aerial tile
        tile_img = None
        if dataset and dataset.file and os.path.exists(dataset.file.path):
            try:
                from preprocessing.raster_processing import HAS_RASTERIO
                if HAS_RASTERIO:
                    import rasterio
                    with rasterio.open(dataset.file.path) as src:
                        c = min(3, src.count)
                        data = src.read(list(range(1, c + 1)), out_shape=(c, tile_h, tile_w))
                        tile_img = np.transpose(data, (1, 2, 0))
                        if tile_img.shape[2] == 1:
                            tile_img = np.repeat(tile_img, 3, axis=2)
                else:
                    with Image.open(dataset.file.path) as im:
                        im = im.resize((tile_w, tile_h)).convert('RGB')
                        tile_img = np.array(im)
            except Exception as e:
                append_log(f"Note on raster read: {e}. Utilizing synthesized multispectral representation.")

        if tile_img is None:
            # Create synthetic urban imagery for drone simulation
            tile_img = np.full((tile_h, tile_w, 3), 160, dtype=np.uint8)
            # Add roads
            tile_img[:, 240:272, :] = 50  # North-South main avenue
            tile_img[240:265, :, :] = 50  # East-West street
            # Add buildings (bright roofs)
            for bx in [40, 140, 300, 400]:
                for by in [40, 140, 300, 400]:
                    tile_img[by:by+60, bx:bx+70, :] = [210, 180, 140]

        # STEP 1: Building Detection
        job.progress_percent = 20
        append_log("Executing Feature 1: AI Building Footprint Extraction...")
        detected_buildings = detect_buildings_from_tile(tile_img, transform=transform)
        append_log(f"Extracted {len(detected_buildings)} building footprints.")

        # STEP 2: Road Detection
        job.progress_percent = 40
        append_log("Executing Feature 2: Road Network and Corridor Extraction...")
        detected_roads = detect_roads_from_tile(tile_img, transform=transform)
        append_log(f"Extracted {len(detected_roads)} road segments and access corridors.")

        # STEP 3: Land-Use Classification
        job.progress_percent = 60
        append_log("Executing Feature 3: Deep Land-Use Spectral Classification...")
        detected_landuse = classify_land_use_tile(tile_img, transform=transform)
        append_log(f"Classified {len(detected_landuse)} land-use zones.")

        # STEP 4: Parcel Boundary Extraction
        job.progress_percent = 75
        append_log("Executing Feature 4: Preliminary Parcel Boundary Delineation (Voronoi + Road Constraints)...")
        detected_parcels = generate_candidate_parcels(
            project_extent=extent,
            buildings=detected_buildings,
            roads=detected_roads
        )
        append_log(f"Generated {len(detected_parcels)} preliminary candidate parcel boundaries.")
        append_log("NOTICE: Preliminary boundaries are candidates for field validation and do not constitute legal title.")

        # STEP 5: Persistence & GIS Metric Calculation
        job.progress_percent = 85
        append_log("Converting geometries to projected CRS (UTM) and saving to database...")

        # Clear existing unverified features for this project to avoid duplication
        Parcel.objects.filter(project=project, verification_status='PENDING').delete()
        BuildingFootprint.objects.filter(project=project).delete()
        RoadFeature.objects.filter(project=project).delete()
        LandUseFeature.objects.filter(project=project).delete()

        # Save Roads
        created_roads = []
        for r in detected_roads:
            rf = RoadFeature.objects.create(
                project=project,
                name=r.get('name', 'Urban Corridor'),
                road_type=r.get('road_type', 'INTERNAL_ROAD'),
                geometry_geojson=r['geometry'],
                geometry_wkt=r.get('wkt', ''),
                length_m=r.get('length_px', 50.0) * 0.5,
                estimated_width_m=r.get('estimated_width_m', 6.0),
            )
            created_roads.append(rf)

        # Save Land-Use
        for lu in detected_landuse:
            area_m2, _ = calculate_projected_area_and_perimeter(
                lu['geometry'], project.center_latitude, project.center_longitude
            )
            LandUseFeature.objects.create(
                project=project,
                category=lu['category'],
                geometry_geojson=lu['geometry'],
                geometry_wkt=lu.get('wkt', ''),
                area_sqm=area_m2,
                confidence_score=lu.get('confidence', 0.85),
                color_hex=lu.get('color_hex', '#3B82F6')
            )

        # Save Parcels
        created_parcels = []
        for idx, p in enumerate(detected_parcels):
            area_m2, perim_m = calculate_projected_area_and_perimeter(
                p['geometry'], project.center_latitude, project.center_longitude
            )
            parcel_obj = Parcel.objects.create(
                project=project,
                parcel_number=f"PCL-{idx+1:04d}",
                geometry_geojson=p['geometry'],
                geometry_wkt=p.get('wkt', ''),
                area_sqm=area_m2,
                perimeter_m=perim_m,
                land_use=p.get('land_use', 'RESIDENTIAL'),
                confidence_score=p.get('confidence', 0.85),
                is_preliminary_candidate=True,
                verification_status='PENDING'
            )
            created_parcels.append(parcel_obj)

        # Save Buildings and Associate to Parcel
        from shapely.geometry import shape
        for b in detected_buildings:
            area_m2, _ = calculate_projected_area_and_perimeter(
                b['geometry'], project.center_latitude, project.center_longitude
            )
            b_geom = shape(b['geometry'])
            
            # Find containing parcel
            matched_parcel = None
            for p in created_parcels:
                p_geom = shape(p.geometry_geojson)
                if p_geom.contains(b_geom.centroid):
                    matched_parcel = p
                    break

            BuildingFootprint.objects.create(
                project=project,
                parcel=matched_parcel,
                building_id=b.get('building_id', 'BLD-001'),
                geometry_geojson=b['geometry'],
                geometry_wkt=b.get('wkt', ''),
                area_sqm=area_m2,
                building_type=b.get('building_type', 'Pucca / Permanent'),
                confidence_score=b.get('confidence', 0.88)
            )

        # STEP 6: Automated Topology Validation
        job.progress_percent = 95
        append_log("Executing Automated Topology and Geometry Validation...")
        validation_count = run_project_topology_validation(project_id)
        append_log(f"Topology Validation Complete. Identified {validation_count} potential geometry items.")

        # Update Project Status
        project.status = 'VALIDATION_PENDING'
        project.save()

        # Update Job Status
        job.progress_percent = 100
        job.status = JobStatus.COMPLETED
        job.completed_at = timezone.now()
        job.result_summary = {
            'parcels_created': len(created_parcels),
            'buildings_created': len(detected_buildings),
            'roads_created': len(created_roads),
            'landuse_created': len(detected_landuse),
            'validation_issues': validation_count,
        }
        job.save()
        append_log("AI Pipeline execution completed successfully.")
        return job

    except Exception as e:
        logger.exception("AI Pipeline failure")
        job.status = JobStatus.FAILED
        job.error_details = str(e)
        job.completed_at = timezone.now()
        append_log(f"CRITICAL ERROR: {str(e)}")
        job.save()
        raise e

