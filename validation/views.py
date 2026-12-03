from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from .models import ValidationResult, ValidationIssueType, IssueSeverity, ValidationStatus
from .geometry_validation import run_project_topology_validation
from projects.models import MappingProject
from accounts.models import ActivityLog

@login_required
def validation_index_view(request):
    project = MappingProject.objects.first()
    if project:
        return redirect('validation_dashboard', project_id=project.id)
    return redirect('project_list')

@login_required
def validation_dashboard_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    severity_filter = request.GET.get('severity')
    status_filter = request.GET.get('status', 'OPEN')

    issues = project.validation_results.all()
    if severity_filter:
        issues = issues.filter(severity=severity_filter)
    if status_filter != 'ALL':
        issues = issues.filter(status=status_filter)

    # Statistics
    critical_count = project.validation_results.filter(severity=IssueSeverity.CRITICAL, status=ValidationStatus.OPEN).count()
    warning_count = project.validation_results.filter(severity=IssueSeverity.WARNING, status=ValidationStatus.OPEN).count()
    resolved_count = project.validation_results.filter(status=ValidationStatus.RESOLVED).count()

    return render(request, 'validation/dashboard.html', {
        'project': project,
        'issues': issues,
        'critical_count': critical_count,
        'warning_count': warning_count,
        'resolved_count': resolved_count,
        'severity_filter': severity_filter,
        'status_filter': status_filter,
        'severities': IssueSeverity.choices,
        'statuses': ValidationStatus.choices,
    })

@login_required
def run_validation_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    if request.method == 'POST':
        count = run_project_topology_validation(project.id)
        ActivityLog.objects.create(
            user=request.user,
            action="TOPOLOGY_VALIDATION_EXECUTED",
            details=f"Ran topology validation on project '{project.name}'. Flagged {count} issues.",
            project_id=project.id
        )
        messages.info(request, f"Topology validation executed. Identified {count} geometry issues.")
        return redirect('validation_dashboard', project_id=project.id)
    return redirect('validation_dashboard', project_id=project.id)

@login_required
def resolve_issue_view(request, issue_id):
    issue = get_object_or_404(ValidationResult, id=issue_id)
    project_id = issue.project_id

    if request.method == 'POST':
        action = request.POST.get('action', 'RESOLVE')
        notes = request.POST.get('resolution_notes', '')

        if action == 'RESOLVE':
            issue.status = ValidationStatus.RESOLVED
        elif action == 'IGNORE':
            issue.status = ValidationStatus.IGNORED
        
        issue.resolved_by = request.user
        issue.resolution_notes = notes
        issue.resolved_at = timezone.now()
        issue.save()

        ActivityLog.objects.create(
            user=request.user,
            action=f"VALIDATION_ISSUE_{action}D",
            details=f"Issue #{issue.id} ({issue.get_issue_type_display()}) marked as {issue.get_status_display()}.",
            project_id=project_id
        )

        messages.success(request, f"Validation issue #{issue.id} marked as {issue.get_status_display()}.")
        return redirect('validation_dashboard', project_id=project_id)

    return redirect('validation_dashboard', project_id=project_id)
