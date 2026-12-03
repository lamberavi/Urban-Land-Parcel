import logging
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from gis_engine.coordinate_conversion import calculate_projected_area_and_perimeter
from gis_engine.models import RoadFeature
from .models import ValidationResult, ValidationIssueType, IssueSeverity, ValidationStatus

logger = logging.getLogger(__name__)

def detect_unintended_gaps(parcel_shapes, project):
    """
    Detects unassigned gaps or slivers between adjoining parcels,
    excluding genuine public road network corridors.
    """
    created_issues = []
    if len(parcel_shapes) < 4:
        return created_issues

    try:
        # 1. Build road corridors to exclude from gaps
        road_geoms = []
        roads = RoadFeature.objects.filter(project=project)
        for r in roads:
            try:
                rg = shape(r.geometry_geojson)
                road_geoms.append(rg.buffer(0.00005))
            except Exception:
                pass
        road_union = unary_union(road_geoms) if road_geoms else None

        # 2. Check interior spaces of the parcel collection
        all_parcels_union = unary_union(list(parcel_shapes.values()))
        convex_envelope = all_parcels_union.convex_hull
        
        # Candidate gaps = Envelope minus parcels minus roads
        candidate_gaps = convex_envelope.difference(all_parcels_union)
        if road_union:
            candidate_gaps = candidate_gaps.difference(road_union)

        if not candidate_gaps.is_empty:
            gap_components = candidate_gaps.geoms if candidate_gaps.geom_type == 'MultiPolygon' else [candidate_gaps]
            for g_poly in gap_components:
                # Filter out outer boundary excess or sub-millimeter noise
                if g_poly.area > 0.000000005 and g_poly.area < (convex_envelope.area * 0.15):
                    gap_area_m2, _ = calculate_projected_area_and_perimeter(
                        g_poly, project.center_latitude, project.center_longitude
                    )
                    if 2.0 <= gap_area_m2 <= 150.0:  # Suspicious unassigned plot gap
                        v = ValidationResult.objects.create(
                            project=project,
                            parcel=None,
                            issue_type=ValidationIssueType.UNINTENDED_GAP,
                            severity=IssueSeverity.WARNING,
                            description=f"Unassigned gap / sliver detected ({gap_area_m2:.1f} m²) between adjoining parcels. Verify if road or plot boundary omission.",
                            suggested_correction="Inspect in Field GIS: assign to adjacent parcel or designate as public pathway.",
                            error_geometry_geojson=mapping(g_poly),
                            error_area_sqm=gap_area_m2,
                            status=ValidationStatus.OPEN
                        )
                        created_issues.append(v)
    except Exception as e:
        logger.error(f"Error during gap detection for project {project.id}: {e}")

    return created_issues

