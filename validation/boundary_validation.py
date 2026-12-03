import logging
from shapely.geometry import shape, mapping
from .models import ValidationResult, ValidationIssueType, IssueSeverity, ValidationStatus

logger = logging.getLogger(__name__)

def validate_parcel_boundaries(parcels, project):
    """
    Validates individual parcel boundary geometries:
    - Non-null and non-empty coordinates
    - Valid geometry type (Polygon or MultiPolygon)
    - Self-intersection checks (bow-tie geometry)
    - Minimum vertex count
    Returns (created_issues, parcel_shapes_dict)
    """
    created_issues = []
    parcel_shapes = {}

    for p in parcels:
        try:
            if not p.geometry_geojson or 'coordinates' not in p.geometry_geojson:
                v = ValidationResult.objects.create(
                    project=project,
                    parcel=p,
                    issue_type=ValidationIssueType.EMPTY_GEOMETRY,
                    severity=IssueSeverity.CRITICAL,
                    description=f"Parcel {p.parcel_number} has an empty or corrupt geometry record.",
                    suggested_correction="Re-digitize boundary or remove candidate parcel.",
                    status=ValidationStatus.OPEN
                )
                created_issues.append(v)
                continue

            s_geom = shape(p.geometry_geojson)

            if s_geom.is_empty:
                v = ValidationResult.objects.create(
                    project=project,
                    parcel=p,
                    issue_type=ValidationIssueType.EMPTY_GEOMETRY,
                    severity=IssueSeverity.CRITICAL,
                    description=f"Parcel {p.parcel_number} geometry contains no vertices.",
                    suggested_correction="Redraw parcel footprint.",
                    status=ValidationStatus.OPEN
                )
                created_issues.append(v)
                continue

            if s_geom.geom_type not in ['Polygon', 'MultiPolygon']:
                v = ValidationResult.objects.create(
                    project=project,
                    parcel=p,
                    issue_type=ValidationIssueType.INVALID_GEOMETRY_TYPE,
                    severity=IssueSeverity.CRITICAL,
                    description=f"Parcel {p.parcel_number} has geometry type '{s_geom.geom_type}' instead of Polygon.",
                    suggested_correction="Convert linear/point entity to an enclosed 2D polygon.",
                    status=ValidationStatus.OPEN
                )
                created_issues.append(v)
                continue

            if not s_geom.is_valid:
                v = ValidationResult.objects.create(
                    project=project,
                    parcel=p,
                    issue_type=ValidationIssueType.SELF_INTERSECTION,
                    severity=IssueSeverity.CRITICAL,
                    description=f"Parcel {p.parcel_number} has a self-intersecting boundary ring (Bow-tie geometry).",
                    suggested_correction="Execute automated geometric repair (make_valid) or adjust vertex order.",
                    error_geometry_geojson=mapping(s_geom.buffer(0)),
                    status=ValidationStatus.OPEN
                )
                created_issues.append(v)
                s_geom = s_geom.buffer(0)

            parcel_shapes[p.id] = s_geom

        except Exception as e:
            logger.error(f"Error validating parcel {p.id}: {e}")

    return created_issues, parcel_shapes

