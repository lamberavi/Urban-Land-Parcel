import logging
from gis_engine.models import Parcel
from projects.models import MappingProject
from .models import ValidationResult, ValidationStatus
from .boundary_validation import validate_parcel_boundaries
from .overlap_detection import detect_overlaps_and_duplicates
from .gap_detection import detect_unintended_gaps

logger = logging.getLogger(__name__)

def run_project_topology_validation(project_id):
    """
    Comprehensive Automated Geometry & Topology Validation Engine for Urban Cadastral Parcels.
    Coordinates boundary checks, pairwise overlap detection, and public gap analysis.
    """
    project = MappingProject.objects.get(id=project_id)
    parcels = list(Parcel.objects.filter(project=project))
    
    if len(parcels) == 0:
        return 0

    # Clear previous un-reviewed OPEN validation results to avoid stale duplicate errors
    ValidationResult.objects.filter(project=project, status=ValidationStatus.OPEN).delete()

    created_issues = []

    # 1. Boundary integrity and self-intersection validation
    boundary_issues, parcel_shapes = validate_parcel_boundaries(parcels, project)
    created_issues.extend(boundary_issues)

    # 2. Pairwise Overlap and Duplicate Detection
    valid_parcels = [p for p in parcels if p.id in parcel_shapes]
    overlap_issues = detect_overlaps_and_duplicates(valid_parcels, parcel_shapes, project)
    created_issues.extend(overlap_issues)

    # 3. Gap / Sliver Detection (Excluding Legitimate Roads)
    gap_issues = detect_unintended_gaps(parcel_shapes, project)
    created_issues.extend(gap_issues)

    return len(created_issues)
