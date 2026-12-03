import logging
from shapely.geometry import shape, mapping
from gis_engine.coordinate_conversion import calculate_projected_area_and_perimeter
from .models import ValidationResult, ValidationIssueType, IssueSeverity, ValidationStatus

logger = logging.getLogger(__name__)

def detect_overlaps_and_duplicates(valid_parcels, parcel_shapes, project):
    """
    Detects pairwise 2D polygonal intersections and duplicates between candidate cadastral parcels.
    Computes exact overlap area in metric square meters using projected UTM coordinates.
    """
    created_issues = []
    num_parcels = len(valid_parcels)

    for i in range(num_parcels):
        p1 = valid_parcels[i]
        s1 = parcel_shapes.get(p1.id)
        if not s1:
            continue

        for j in range(i + 1, num_parcels):
            p2 = valid_parcels[j]
            s2 = parcel_shapes.get(p2.id)
            if not s2:
                continue

            # Fast bounding box / envelope pre-filter
            if not s1.envelope.intersects(s2.envelope):
                continue

            if s1.intersects(s2):
                intersection = s1.intersection(s2)
                
                # Check for 2D area overlap (ignore 1D edge touches / 0D shared corners)
                if intersection.area > 0.0000000001:
                    area_m2, _ = calculate_projected_area_and_perimeter(
                        intersection, project.center_latitude, project.center_longitude
                    )

                    overlap_ratio = intersection.area / max(1e-12, min(s1.area, s2.area))
                    if s1.equals(s2) or overlap_ratio >= 0.98:
                        v = ValidationResult.objects.create(
                            project=project,
                            parcel=p1,
                            secondary_parcel=p2,
                            issue_type=ValidationIssueType.DUPLICATE_GEOMETRY,
                            severity=IssueSeverity.CRITICAL,
                            description=f"Parcel {p1.parcel_number} is a duplicate of Parcel {p2.parcel_number} ({overlap_ratio*100:.1f}% area match).",
                            suggested_correction="Delete one of the duplicate candidate parcels.",
                            error_geometry_geojson=mapping(intersection),
                            error_area_sqm=area_m2,
                            status=ValidationStatus.OPEN
                        )
                        created_issues.append(v)
                    else:
                        v = ValidationResult.objects.create(
                            project=project,
                            parcel=p1,
                            secondary_parcel=p2,
                            issue_type=ValidationIssueType.OVERLAP,
                            severity=IssueSeverity.CRITICAL if area_m2 > 10.0 else IssueSeverity.WARNING,
                            description=f"Cadastral boundary collision between Parcel {p1.parcel_number} and {p2.parcel_number}. Overlap area: {area_m2:.2f} m².",
                            suggested_correction="Clip overlapping sliver from the lower-confidence candidate boundary.",
                            error_geometry_geojson=mapping(intersection),
                            error_area_sqm=area_m2,
                            status=ValidationStatus.OPEN
                        )
                        created_issues.append(v)

    return created_issues

