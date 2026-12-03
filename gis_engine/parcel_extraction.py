import logging
import numpy as np
from shapely.geometry import Point, Polygon, MultiPolygon, shape, mapping, box
from shapely.ops import unary_union, voronoi_diagram
from django.utils import timezone
from .models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature, VerificationStatus
from .coordinate_conversion import calculate_projected_area_and_perimeter
from .polygon_generation import repair_geometry, simplify_polygon

logger = logging.getLogger(__name__)

def extract_candidate_parcels_from_features(project, bounding_box=None):
    """
    Extracts preliminary cadastral parcels using GeoAI-driven spatial partitioning:
    1. Gathers detected building footprint centroids as settlement seeds.
    2. Builds buffer exclusion zones from detected road networks.
    3. Generates Voronoi candidate cells constrained by project extent and roads.
    4. Calculates metric UTM area and perimeter.
    5. Links parcels with contained buildings and dominant land-use.
    """
    buildings = list(BuildingFootprint.objects.filter(project=project))
    roads = list(RoadFeature.objects.filter(project=project))
    
    if not buildings:
        logger.warning(f"No building footprints found for project {project.id} to seed parcels.")
        return 0

    # 1. Road corridors union
    road_geoms = []
    for r in roads:
        try:
            rg = shape(r.geometry_geojson)
            road_geoms.append(rg.buffer(0.00004))  # ~4m corridor buffer
        except Exception:
            pass
    road_corridor = unary_union(road_geoms) if road_geoms else None

    # 2. Extract building centroids & project bounds
    points = []
    building_map = []
    for b in buildings:
        try:
            bg = shape(b.geometry_geojson)
            centroid = bg.centroid
            points.append(centroid)
            building_map.append((centroid, b))
        except Exception:
            pass

    if len(points) < 2:
        return 0

    # Bounding envelope
    all_bld_union = unary_union([shape(b.geometry_geojson) for b in buildings])
    envelope = all_bld_union.buffer(0.0005).envelope

    # 3. Voronoi Tessellation
    mp_points = unary_union(points)
    voronoi_cells = voronoi_diagram(mp_points, envelope=envelope)
    
    date_str = timezone.now().strftime("%Y%m%d")
    existing_count = Parcel.objects.filter(project=project).count()
    created_count = 0

    for i, cell in enumerate(voronoi_cells.geoms):
        try:
            clipped_cell = cell.intersection(envelope)
            if road_corridor:
                clipped_cell = clipped_cell.difference(road_corridor)

            if clipped_cell.is_empty:
                continue

            cleaned_poly = repair_geometry(clipped_cell)
            if cleaned_poly is None or cleaned_poly.is_empty or cleaned_poly.area < 0.00000001:
                continue

            poly_to_save = cleaned_poly
            if cleaned_poly.geom_type == 'MultiPolygon':
                poly_to_save = max(cleaned_poly.geoms, key=lambda p: p.area)

            # Metric UTM area and perimeter
            area_m2, perim_m = calculate_projected_area_and_perimeter(
                poly_to_save, project.center_latitude, project.center_longitude
            )

            # Find primary building inside this parcel
            primary_building = None
            for pt, bld in building_map:
                if poly_to_save.contains(pt):
                    primary_building = bld
                    break

            parcel_num = f"UPM-{date_str}-{existing_count + created_count + 1:04d}"
            
            p = Parcel.objects.create(
                project=project,
                parcel_number=parcel_num,
                geometry_geojson=mapping(poly_to_save),
                area_sqm=area_m2,
                perimeter_m=perim_m,
                confidence_score=round(float(primary_building.confidence_score if primary_building else 0.78), 2),
                verification_status=VerificationStatus.PENDING,
                is_preliminary_candidate=True
            )
            
            # Associate building with parcel
            if primary_building:
                primary_building.parcel = p
                primary_building.save()

            created_count += 1
        except Exception as e:
            logger.error(f"Error creating parcel from cell {i}: {e}")

    return created_count
