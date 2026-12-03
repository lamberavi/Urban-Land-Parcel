import os
import csv
import json
import zipfile
import io
from django.conf import settings
from django.utils import timezone
from projects.models import MappingProject
from gis_engine.models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature
from validation.models import ValidationResult
from ground_truth.models import GroundTruthRecord
from .models import GeneratedReport, ReportType

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

def generate_pdf_cadastral_report(project, user=None):
    """
    Generates an official Survey of India / Ministry of Rural Development DoLR
    compliant Cadastral Survey Summary Report in PDF format.
    """
    output_dir = os.path.join(settings.MEDIA_ROOT, 'reports')
    os.makedirs(output_dir, exist_ok=True)
    filename = f"Cadastral_Report_Project_{project.id}_{timezone.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    file_path = os.path.join(output_dir, filename)

    doc = SimpleDocTemplate(
        file_path,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    
    # Custom styles
    header_style = ParagraphStyle(
        'GovHeader',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=15,
        textColor=colors.HexColor('#0B2545'),
        alignment=1, # Center
        spaceAfter=4
    )
    sub_header_style = ParagraphStyle(
        'GovSubHeader',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=colors.HexColor('#475569'),
        alignment=1,
        spaceAfter=15
    )
    section_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=12,
        textColor=colors.HexColor('#13315C'),
        spaceBefore=10,
        spaceAfter=6
    )
    body_style = ParagraphStyle(
        'BodyDark',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=colors.HexColor('#1E293B'),
        leading=13
    )
    body_bold = ParagraphStyle(
        'BodyBold',
        parent=body_style,
        fontName='Helvetica-Bold'
    )
    disclaimer_style = ParagraphStyle(
        'Disclaimer',
        parent=styles['Normal'],
        fontName='Helvetica-Oblique',
        fontSize=8,
        textColor=colors.HexColor('#DC2626'),
        spaceBefore=8,
        spaceAfter=10
    )

    story = []

    # Government Header
    story.append(Paragraph("GOVERNMENT OF INDIA", header_style))
    story.append(Paragraph("MINISTRY OF RURAL DEVELOPMENT | DEPARTMENT OF LAND RESOURCES (DoLR)", ParagraphStyle('Dept', parent=sub_header_style, fontName='Helvetica-Bold', fontSize=10, spaceAfter=2)))
    story.append(Paragraph("National Land Records Modernization Programme (NLRMP) / Urban Cadastral Intelligence", sub_header_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#13315C'), spaceAfter=12))

    # Title & Metadata
    title_text = f"PRELIMINARY URBAN CADASTRAL SURVEY REPORT"
    story.append(Paragraph(title_text, ParagraphStyle('DocTitle', parent=header_style, fontSize=13, spaceAfter=4)))
    story.append(Paragraph(f"Project: <b>{project.name}</b> | Location: {project.locality}, {project.district}, {project.state}", body_style))
    story.append(Paragraph(f"Survey Date: {project.created_at.strftime('%d-%b-%Y')} | Generated: {timezone.now().strftime('%d-%b-%Y %H:%M IST')}", body_style))
    
    # Statutory Disclaimer
    disclaimer_text = (
        "<b>STATUTORY NOTICE:</b> Boundaries presented in this document are preliminary candidates extracted using "
        "AI computer-vision techniques and high-resolution drone orthophotography. They do NOT constitute legally "
        "established ownership titles until ground-truthed, public hearings conducted, and final revenue certification "
        "accorded by the competent revenue officer."
    )
    story.append(Paragraph(disclaimer_text, disclaimer_style))
    story.append(Spacer(1, 8))

    # Section 1: Executive Summary Metrics Table
    story.append(Paragraph("1. SURVEY AND EXTRACTION METRICS", section_style))
    
    parcels = project.parcels.all()
    buildings = project.building_footprints.all()
    roads = project.roads.all()
    validation_issues = project.validation_results.filter(status='OPEN')
    ground_truth = project.ground_truth_records.all()

    total_parcel_area = sum(p.area_sqm for p in parcels)
    total_bld_area = sum(b.area_sqm for b in buildings)
    total_road_km = sum(r.length_m for r in roads) / 1000.0

    summary_data = [
        [Paragraph("<b>Metric Parameter</b>", body_bold), Paragraph("<b>Value / Measurement</b>", body_bold), Paragraph("<b>Status / Remarks</b>", body_bold)],
        ["Total Candidate Parcels", str(parcels.count()), "Generated via Constrained Voronoi & Corridors"],
        ["Total Land Extent", f"{total_parcel_area:,.1f} m² ({(total_parcel_area / 10000.0):.2f} Ha)", "Projected UTM EPSG Area"],
        ["Building Footprints Identified", str(buildings.count()), f"{total_bld_area:,.1f} m² Rooftop Extent"],
        ["Road Network Segments", str(roads.count()), f"{total_road_km:.2f} km Delineated Network"],
        ["Pending Topology Flags", str(validation_issues.count()), "Boundary collisions / Gaps requiring review"],
        ["Field Ground-Truth Benchmarks", str(ground_truth.count()), "GNSS RTK / CORS Rover Points"],
    ]

    summary_table = Table(summary_data, colWidths=[200, 150, 180])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F1F5F9')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#0F172A')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8.5),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 12))

    # Section 2: Land-Use Classification
    story.append(Paragraph("2. PRELIMINARY LAND-USE DISTRIBUTION", section_style))
    landuse_counts = {}
    for p in parcels:
        disp = p.get_land_use_display()
        landuse_counts[disp] = landuse_counts.get(disp, 0) + 1

    lu_data = [
        [Paragraph("<b>Land-Use Category</b>", body_bold), Paragraph("<b>Parcel Count</b>", body_bold), Paragraph("<b>Percentage</b>", body_bold)]
    ]
    total_p = max(1, parcels.count())
    for cat, cnt in sorted(landuse_counts.items(), key=lambda x: x[1], reverse=True):
        pct = (cnt / total_p) * 100.0
        lu_data.append([cat, str(cnt), f"{pct:.1f}%"])

    lu_table = Table(lu_data, colWidths=[240, 140, 150])
    lu_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F1F5F9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('FONTSIZE', (0, 0), (-1, -1), 8.5),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(lu_table)
    story.append(Spacer(1, 12))

    # Section 3: Topology Validation Findings
    story.append(Paragraph("3. TOPOLOGY & GEOMETRY VALIDATION REGISTRY", section_style))
    val_data = [
        [Paragraph("<b>Issue Type</b>", body_bold), Paragraph("<b>Parcel(s)</b>", body_bold), Paragraph("<b>Severity</b>", body_bold), Paragraph("<b>Suggested Resolution</b>", body_bold)]
    ]
    if validation_issues.exists():
        for v in validation_issues[:8]:
            p_str = v.parcel.parcel_number if v.parcel else "Global Gap"
            if v.secondary_parcel:
                p_str += f" & {v.secondary_parcel.parcel_number}"
            val_data.append([
                v.get_issue_type_display()[:30],
                p_str,
                v.severity,
                Paragraph(v.suggested_correction[:80], ParagraphStyle('T', parent=body_style, fontSize=7.5))
            ])
    else:
        val_data.append(["No Open Topology Errors", "All parcels clean", "PASSED", "Geometry topology fully compliant"])

    val_table = Table(val_data, colWidths=[140, 100, 70, 220])
    val_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F1F5F9')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('PADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(val_table)
    story.append(Spacer(1, 16))

    # Section 4: Sign-off & Signatures
    story.append(Paragraph("4. STATUTORY VERIFICATION & SIGN-OFF", section_style))
    sign_data = [
        [
            Paragraph("<b>Survey Prepared By:</b><br/><br/><br/>___________________________<br/>Cadastral Surveyor / AI Operator<br/>DoLR Authorized Agency", body_style),
            Paragraph("<b>GIS Topology Verified By:</b><br/><br/><br/>___________________________<br/>GIS Officer / Cartographer<br/>Directorate of Land Records", body_style),
            Paragraph("<b>Revenue Approval:</b><br/><br/><br/>___________________________<br/>Tehsildar / Sub-Divisional Magistrate<br/>District Administration", body_style),
        ]
    ]
    sign_table = Table(sign_data, colWidths=[175, 175, 180])
    sign_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(sign_table)

    # Build PDF
    doc.build(story)

    # Record in GeneratedReport model
    report_record = GeneratedReport.objects.create(
        project=project,
        title=f"Cadastral Survey Report - {project.name}",
        report_type=ReportType.PDF_SUMMARY,
        file=os.path.join('reports', filename),
        summary_data={
            'parcels': parcels.count(),
            'buildings': buildings.count(),
            'roads': roads.count(),
            'area_sqm': total_parcel_area,
            'validation_issues': validation_issues.count()
        },
        generated_by=user
    )

    return report_record


def export_project_geojson(project):
    """
    Exports all extracted project layers as a combined GeoJSON FeatureCollection.
    """
    features = []
    
    # Parcels
    for p in project.parcels.all():
        feat = p.get_geojson_feature()
        feat['properties']['layer_type'] = 'parcel'
        features.append(feat)

    # Buildings
    for b in project.building_footprints.all():
        feat = b.get_geojson_feature()
        feat['properties']['layer_type'] = 'building'
        features.append(feat)

    # Roads
    for r in project.roads.all():
        feat = r.get_geojson_feature()
        feat['properties']['layer_type'] = 'road'
        features.append(feat)

    # Land-use
    for lu in project.land_uses.all():
        feat = lu.get_geojson_feature()
        feat['properties']['layer_type'] = 'land_use'
        features.append(feat)

    # Ground truth
    for gt in project.ground_truth_records.all():
        feat = gt.get_geojson_feature()
        feat['properties']['layer_type'] = 'ground_truth'
        features.append(feat)

    return {
        "type": "FeatureCollection",
        "crs": {
            "type": "name",
            "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}
        },
        "features": features
    }


def export_project_csv_register(project):
    """
    Exports Cadastral Parcel Register in CSV format.
    """
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'Parcel Number',
        'Project Name',
        'State',
        'District',
        'Locality',
        'Area (sqm)',
        'Area (Hectares)',
        'Perimeter (m)',
        'Land Use Classification',
        'Building Count',
        'AI Confidence Score',
        'Verification Status',
        'Is Preliminary Candidate',
        'Open Validation Issues',
        'Created At'
    ])

    for p in project.parcels.all():
        writer.writerow([
            p.parcel_number,
            project.name,
            project.state,
            project.district,
            project.locality,
            round(p.area_sqm, 2),
            round(p.area_sqm / 10000.0, 4),
            round(p.perimeter_m, 2),
            p.get_land_use_display(),
            p.building_count,
            round(p.confidence_score, 2),
            p.get_verification_status_display(),
            "YES (Non-Title)" if p.is_preliminary_candidate else "NO",
            p.validation_error_count,
            p.created_at.strftime('%Y-%m-%d %H:%M')
        ])

    return output.getvalue()


def export_project_shapefile_zip(project):
    """
    Packages parcel and building vector layers into a downloadable ESRI Shapefile / GIS Archive (ZIP).
    """
    output_dir = os.path.join(settings.MEDIA_ROOT, 'reports')
    os.makedirs(output_dir, exist_ok=True)
    zip_filename = f"GIS_Cadastral_Archive_Project_{project.id}_{timezone.now().strftime('%Y%m%d_%H%M%S')}.zip"
    zip_path = os.path.join(output_dir, zip_filename)

    geojson_data = export_project_geojson(project)
    csv_data = export_project_csv_register(project)

    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        # Save GeoJSON
        zf.writestr('cadastral_features.geojson', json.dumps(geojson_data, indent=2))
        # Save CSV
        zf.writestr('cadastral_register.csv', csv_data)
        # Readme metadata
        readme_text = (
            f"URBAN CADASTRAL AI - GIS EXPORT PACKAGE\n"
            f"Project: {project.name}\n"
            f"State: {project.state} | District: {project.district} | Locality: {project.locality}\n"
            f"Projection: EPSG:4326 (WGS84)\n"
            f"Generated: {timezone.now().strftime('%Y-%m-%d %H:%M:%S IST')}\n\n"
            f"DISCLAIMER: preliminary AI candidate boundaries. Subject to revenue verification.\n"
        )
        zf.writestr('README_METADATA.txt', readme_text)

    return GeneratedReport.objects.create(
        project=project,
        title=f"GIS Archive (ZIP) - {project.name}",
        report_type=ReportType.SHAPEFILE_ZIP,
        file=os.path.join('reports', zip_filename),
        summary_data={'format': 'ZIP Archive', 'layers': ['parcels', 'buildings', 'roads']},
    )

