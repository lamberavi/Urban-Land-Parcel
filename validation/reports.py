import logging
from django.db.models import Count, Sum
from .models import ValidationResult, IssueSeverity, ValidationStatus

logger = logging.getLogger(__name__)

def generate_validation_summary(project_id):
    """
    Generates structured topological and geometric validation metrics for a project.
    """
    results = ValidationResult.objects.filter(project_id=project_id)
    total_issues = results.count()
    open_issues = results.filter(status=ValidationStatus.OPEN).count()
    resolved_issues = results.filter(status=ValidationStatus.RESOLVED).count()

    critical_count = results.filter(severity=IssueSeverity.CRITICAL, status=ValidationStatus.OPEN).count()
    warning_count = results.filter(severity=IssueSeverity.WARNING, status=ValidationStatus.OPEN).count()
    info_count = results.filter(severity=IssueSeverity.INFO, status=ValidationStatus.OPEN).count()

    by_type = list(results.values('issue_type').annotate(count=Count('id')).order_by('-count'))
    total_overlap_area = results.filter(issue_type='OVERLAP').aggregate(total=Sum('error_area_sqm'))['total'] or 0.0

    return {
        'total_issues': total_issues,
        'open_issues': open_issues,
        'resolved_issues': resolved_issues,
        'critical_count': critical_count,
        'warning_count': warning_count,
        'info_count': info_count,
        'issues_by_type': by_type,
        'total_overlap_area_sqm': round(total_overlap_area, 2),
        'clean_cadastre': open_issues == 0,
    }

