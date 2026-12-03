from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import HttpResponse, Http404
from projects.models import MappingProject
from .models import GeneratedReport, ReportType
from .export import (
    generate_pdf_cadastral_report,
    export_project_geojson,
    export_project_csv_register,
    export_project_shapefile_zip
)
import json

@login_required
def reports_global_index_view(request):
    project = MappingProject.objects.first()
    if project:
        return redirect('reports_index', project_id=project.id)
    return redirect('project_list')

@login_required
def reports_index_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    reports = project.generated_reports.all()

    return render(request, 'reports/index.html', {
        'project': project,
        'reports': reports,
        'report_types': ReportType.choices,
    })

@login_required
def generate_pdf_report_view(request, project_id):
    project = get_object_or_404(MappingProject, id=project_id)
    try:
        report = generate_pdf_cadastral_report(project, user=request.user)
        messages.success(request, f"Official Cadastral Survey PDF Report successfully generated: '{report.title}'.")
        return redirect('reports_index', project_id=project.id)
    except Exception as e:
        messages.error(request, f"Failed to generate PDF report: {str(e)}")
        return redirect('reports_index', project_id=project.id)

@login_required
def export_gis_data_view(request, project_id, export_type):
    project = get_object_or_404(MappingProject, id=project_id)
    
    if export_type == 'geojson':
        data = export_project_geojson(project)
        response = HttpResponse(json.dumps(data, indent=2), content_type='application/geo+json')
        response['Content-Disposition'] = f'attachment; filename="cadastral_project_{project.id}.geojson"'
        return response

    elif export_type == 'csv':
        csv_content = export_project_csv_register(project)
        response = HttpResponse(csv_content, content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="cadastral_register_project_{project.id}.csv"'
        return response

    elif export_type == 'zip':
        report = export_project_shapefile_zip(project)
        if report.file:
            return redirect(report.file.url)
        messages.success(request, "GIS Archive generated.")
        return redirect('reports_index', project_id=project.id)

    raise Http404("Unsupported export format.")
