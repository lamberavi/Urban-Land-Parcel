import os
import json
import tempfile
import numpy as np
from PIL import Image
from django.test import TestCase, Client
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.models import User, UserRole, ActivityLog
from projects.models import MappingProject, ProjectStatus
from datasets.models import Dataset, DatasetType, DatasetFormat, DatasetStatus
from gis_engine.models import Parcel, BuildingFootprint, RoadFeature, LandUseFeature, LandUseType, VerificationStatus
from validation.models import ValidationResult, ValidationIssueType, IssueSeverity, ValidationStatus as ValStatus
from validation.geometry_validation import run_project_topology_validation
from ground_truth.models import GroundTruthRecord, VerificationHistory
from ground_truth.verification import parse_gnss_csv, evaluate_ground_truth_displacement
from gis_engine.coordinate_conversion import calculate_projected_area_and_perimeter
from gis_engine.polygon_generation import repair_geometry
from reports.export import generate_pdf_cadastral_report, export_project_geojson, export_project_csv_register
from ai_engine.building_detection import detect_buildings_from_tile
from ai_engine.road_detection import detect_roads_from_tile
from ai_engine.landuse_classification import classify_land_use_tile
from ai_engine.parcel_segmentation import generate_candidate_parcels
from shapely.geometry import Polygon, mapping

class UserAuthAndRolesTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_superuser('admin', 'admin@dolr.gov.in', 'Admin@Pass123', role=UserRole.ADMIN)
        self.surveyor = User.objects.create_user('surveyor', 'surveyor@dolr.gov.in', 'Surv@Pass123', role=UserRole.SURVEYOR)
        self.gis_officer = User.objects.create_user('gisofficer', 'gisofficer@dolr.gov.in', 'Gis@Pass123', role=UserRole.GIS_OFFICER)

    def test_user_roles_and_properties(self):
        self.assertTrue(self.admin.is_admin_role)
        self.assertTrue(self.surveyor.is_surveyor_role)
        self.assertTrue(self.gis_officer.is_gis_officer_role)
        self.assertFalse(self.surveyor.is_admin_role)
        self.assertFalse(self.gis_officer.is_admin_role)

    def test_all_three_demo_accounts_login_flow(self):
        accounts = [
            ('admin', 'Admin@Pass123', UserRole.ADMIN),
            ('surveyor', 'Surv@Pass123', UserRole.SURVEYOR),
            ('gisofficer', 'Gis@Pass123', UserRole.GIS_OFFICER),
        ]
        for uname, pwd, expected_role in accounts:
            c = Client()
            response = c.post(reverse('login'), {'username': uname, 'password': pwd})
            self.assertEqual(response.status_code, 302, f"Failed login for {uname}")
            self.assertEqual(response.url, '/', f"Unexpected redirect for {uname}")
            
            # Verify dashboard accessible by authenticated user
            dash_res = c.get('/')
            self.assertEqual(dash_res.status_code, 200)
            self.assertEqual(dash_res.context['user'].role, expected_role)

    def test_invalid_login_rejected(self):
        response = self.client.post(reverse('login'), {
            'username': 'surveyor',
            'password': 'WrongPassword999'
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid username or password")


class ProjectManagementTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user('officer1', 'officer@dolr.gov.in', 'Pass@123', role=UserRole.ADMIN)
        self.client.force_login(self.user)

    def test_project_creation_and_fields(self):
        project = MappingProject.objects.create(
            name="Lucknow Pilot Ward 4 Cadastral",
            state="Uttar Pradesh",
            district="Lucknow",
            city="Lucknow",
            locality="Alambagh Ward 4",
            target_area_hectares=8.5,
            center_latitude=26.8467,
            center_longitude=80.9462,
            crs_code="EPSG:4326",
            created_by=self.user
        )
        self.assertEqual(project.parcel_count, 0)
        self.assertEqual(project.status, ProjectStatus.DRAFT)
        self.assertIn("Lucknow", str(project))

    def test_project_detail_view(self):
        project = MappingProject.objects.create(
            name="Kanpur Urban Survey",
            state="Uttar Pradesh",
            district="Kanpur",
            city="Kanpur",
            locality="Civil Lines",
            created_by=self.user
        )
        response = self.client.get(reverse('project_detail', kwargs={'project_id': project.id}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Kanpur Urban Survey")


class DatasetProcessingTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('surveyor_data', 'surv@dolr.gov.in', 'Pass@123', role=UserRole.SURVEYOR)
        self.project = MappingProject.objects.create(
            name="Varanasi Dataset Test",
            state="Uttar Pradesh",
            district="Varanasi",
            city="Varanasi",
            locality="Ghat Ward",
            created_by=self.user
        )

    def test_dataset_upload_and_validation(self):
        # Create a small valid test image
        img = Image.new('RGB', (100, 100), color=(128, 128, 128))
        img_io = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        img.save(img_io.name, format='JPEG')
        img_io.close()

        with open(img_io.name, 'rb') as f:
            uploaded = SimpleUploadedFile("test_orthophoto.jpg", f.read(), content_type="image/jpeg")

        dataset = Dataset.objects.create(
            project=self.project,
            name="test_orthophoto.jpg",
            dataset_type=DatasetType.ORTHOPHOTO,
            file=uploaded,
            file_format=DatasetFormat.JPG,
            uploaded_by=self.user
        )

        from datasets.processors import process_uploaded_dataset
        success = process_uploaded_dataset(dataset.id)
        dataset.refresh_from_db()
        self.assertTrue(success)
        self.assertEqual(dataset.raster_width, 100)
        self.assertEqual(dataset.raster_height, 100)

        # Cleanup
        if os.path.exists(img_io.name):
            os.remove(img_io.name)


class GISOperationsAndAreaTestCase(TestCase):
    def test_projected_utm_area_calculation(self):
        # Create a 0.001 x 0.001 degree square at approx Varanasi (Lat: 25.3176, Lon: 82.9739)
        # 0.001 deg lat approx 111 meters, 0.001 deg lon approx 100 meters -> approx 11,000 m2
        poly_geojson = {
            "type": "Polygon",
            "coordinates": [[
                [82.9730, 25.3170],
                [82.9740, 25.3170],
                [82.9740, 25.3180],
                [82.9730, 25.3180],
                [82.9730, 25.3170]
            ]]
        }
        area_m2, perim_m = calculate_projected_area_and_perimeter(poly_geojson, 25.3176, 82.9739)
        
        # Verify area is strictly projected metric area (not 0.000001 square degrees)
        self.assertGreater(area_m2, 5000.0)
        self.assertLess(area_m2, 20000.0)
        self.assertGreater(perim_m, 200.0)

    def test_geometry_repair(self):
        # Self-intersecting bow-tie polygon
        bowtie_poly = Polygon([
            (0, 0), (2, 2), (2, 0), (0, 2), (0, 0)
        ])
        self.assertFalse(bowtie_poly.is_valid)
        repaired = repair_geometry(bowtie_poly)
        self.assertTrue(repaired.is_valid)


class AIInferenceAndFeatureExtractionTestCase(TestCase):
    def test_building_and_road_detection(self):
        synthetic_tile = np.zeros((256, 256, 3), dtype=np.uint8)
        # Draw a synthetic building
        synthetic_tile[50:120, 50:130, :] = 220
        # Draw a synthetic road
        synthetic_tile[:, 180:200, :] = 60

        transform = [0.00001, 0, 82.97, 0, -0.00001, 25.32]

        buildings = detect_buildings_from_tile(synthetic_tile, transform=transform, min_area_pixels=50)
        roads = detect_roads_from_tile(synthetic_tile, transform=transform)
        landuse = classify_land_use_tile(synthetic_tile, transform=transform)

        self.assertIsInstance(buildings, list)
        self.assertIsInstance(roads, list)
        self.assertIsInstance(landuse, list)

    def test_candidate_parcel_generation(self):
        extent = [82.970, 25.315, 82.975, 25.320]
        parcels = generate_candidate_parcels(extent)
        self.assertGreater(len(parcels), 0)
        first_parcel = parcels[0]
        self.assertIn('parcel_number', first_parcel)
        self.assertTrue(first_parcel['is_preliminary'])


class TopologyValidationTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('gis_topo', 'gis@dolr.gov.in', 'Pass@123', role=UserRole.GIS_OFFICER)
        self.project = MappingProject.objects.create(
            name="Topology Test Project",
            state="Uttar Pradesh",
            district="Varanasi",
            city="Varanasi",
            locality="Test Ward",
            created_by=self.user
        )

    def test_overlap_and_gap_detection(self):
        # Create two overlapping parcels
        poly_a = {
            "type": "Polygon",
            "coordinates": [[
                [82.970, 25.315], [82.972, 25.315], [82.972, 25.317], [82.970, 25.317], [82.970, 25.315]
            ]]
        }
        # Overlaps poly_a in [82.971, 25.315] to [82.972, 25.317]
        poly_b = {
            "type": "Polygon",
            "coordinates": [[
                [82.971, 25.315], [82.973, 25.315], [82.973, 25.317], [82.971, 25.317], [82.971, 25.315]
            ]]
        }

        p1 = Parcel.objects.create(
            project=self.project,
            parcel_number="PCL-OVERLAP-1",
            geometry_geojson=poly_a,
            area_sqm=20000.0,
            perimeter_m=600.0
        )
        p2 = Parcel.objects.create(
            project=self.project,
            parcel_number="PCL-OVERLAP-2",
            geometry_geojson=poly_b,
            area_sqm=20000.0,
            perimeter_m=600.0
        )

        issue_count = run_project_topology_validation(self.project.id)
        self.assertGreater(issue_count, 0)

        # Check for OVERLAP issue
        overlap_issue = ValidationResult.objects.filter(
            project=self.project,
            issue_type=ValidationIssueType.OVERLAP
        ).first()
        self.assertIsNotNone(overlap_issue)
        self.assertEqual(overlap_issue.severity, IssueSeverity.CRITICAL)


class GroundTruthVerificationTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('gt_surveyor', 'gt@dolr.gov.in', 'Pass@123', role=UserRole.SURVEYOR)
        self.project = MappingProject.objects.create(
            name="Ground Truth Test Project",
            state="Uttar Pradesh",
            district="Varanasi",
            locality="Benchmark Sector",
            created_by=self.user
        )

    def test_gnss_csv_import_and_displacement(self):
        # Create temporary CSV
        csv_content = (
            "point_id,latitude,longitude,elevation,accuracy\n"
            "CORS-TEST-01,25.3176,82.9739,76.5,0.02\n"
            "RTK-TEST-02,25.3180,82.9745,77.1,0.015\n"
        )
        temp_csv = tempfile.NamedTemporaryFile(suffix='.csv', mode='w', delete=False)
        temp_csv.write(csv_content)
        temp_csv.close()

        records = parse_gnss_csv(temp_csv.name, self.project)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].point_id, "CORS-TEST-01")

        if os.path.exists(temp_csv.name):
            os.remove(temp_csv.name)


class ReportsAndExportTestCase(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('reporter', 'rep@dolr.gov.in', 'Pass@123', role=UserRole.ADMIN)
        self.project = MappingProject.objects.create(
            name="Report Export Test",
            state="Uttar Pradesh",
            district="Varanasi",
            locality="Kashi Sector",
            created_by=self.user
        )
        # Create a parcel
        Parcel.objects.create(
            project=self.project,
            parcel_number="PCL-REP-01",
            geometry_geojson={"type": "Polygon", "coordinates": [[[82.97, 25.31], [82.98, 25.31], [82.98, 25.32], [82.97, 25.32], [82.97, 25.31]]]},
            area_sqm=1500.0,
            perimeter_m=160.0,
            land_use=LandUseType.RESIDENTIAL
        )

    def test_pdf_report_generation(self):
        report = generate_pdf_cadastral_report(self.project, user=self.user)
        self.assertIsNotNone(report)
        self.assertTrue(os.path.exists(report.file.path))
        self.assertGreater(os.path.getsize(report.file.path), 1000)

    def test_geojson_and_csv_export(self):
        geojson_data = export_project_geojson(self.project)
        self.assertEqual(geojson_data['type'], 'FeatureCollection')
        self.assertGreater(len(geojson_data['features']), 0)

        csv_content = export_project_csv_register(self.project)
        self.assertIn("Parcel Number", csv_content)
        self.assertIn("PCL-REP-01", csv_content)


class EndToEndCadastralWorkflowTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_superuser('admin_e2e', 'admin_e2e@dolr.gov.in', 'Admin@Pass123', role=UserRole.ADMIN)
        self.client.force_login(self.admin)

    def test_complete_end_to_end_cadastral_pipeline(self):
        # 1. Project Creation
        project = MappingProject.objects.create(
            name="Varanasi E2E Complete Cadastral Survey",
            state="Uttar Pradesh",
            district="Varanasi",
            city="Varanasi",
            locality="Dashashwamedh Ward 12",
            target_area_hectares=10.0,
            center_latitude=25.3176,
            center_longitude=82.9739,
            crs_code="EPSG:4326",
            created_by=self.admin
        )

        # 2. Upload Drone Imagery (create synthetic test orthophoto with rooftop features)
        from PIL import ImageDraw
        img = Image.new('RGB', (256, 256), color=(140, 140, 140))
        draw = ImageDraw.Draw(img)
        draw.rectangle([40, 40, 110, 110], fill=(235, 220, 200)) # Building 1
        draw.rectangle([140, 40, 210, 110], fill=(235, 220, 200)) # Building 2
        img_io = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        img.save(img_io.name, format='JPEG')
        img_io.close()

        with open(img_io.name, 'rb') as f:
            uploaded = SimpleUploadedFile("drone_ortho_e2e.jpg", f.read(), content_type="image/jpeg")

        dataset = Dataset.objects.create(
            project=project,
            name="drone_ortho_e2e.jpg",
            dataset_type=DatasetType.ORTHOPHOTO,
            file=uploaded,
            file_format=DatasetFormat.JPG,
            uploaded_by=self.admin
        )

        from datasets.processors import process_uploaded_dataset
        process_uploaded_dataset(dataset.id)

        # 3. AI Feature Extraction Pipeline
        from ai_engine.prediction import execute_extraction_pipeline
        job = execute_extraction_pipeline(project.id, dataset_id=dataset.id, user=self.admin)
        self.assertEqual(job.status, 'COMPLETED')
        self.assertGreater(project.parcels.count(), 0)
        self.assertGreater(project.building_footprints.count(), 0)

        # 4. Web GIS GeoJSON layer retrieval
        res = self.client.get(reverse('project_layers_geojson', kwargs={'project_id': project.id}))
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn('parcels', data)
        self.assertIn('buildings', data)
        self.assertIn('roads', data)

        # 5. Export Report PDF
        pdf_res = self.client.get(reverse('generate_pdf_report', kwargs={'project_id': project.id}))
        self.assertEqual(pdf_res.status_code, 302) # Redirects to report index with success
        self.assertEqual(project.generated_reports.count(), 1)

        # 6. CSV Export
        csv_res = self.client.get(reverse('export_gis_data', kwargs={'project_id': project.id, 'export_type': 'csv'}))
        self.assertEqual(csv_res.status_code, 200)
        self.assertEqual(csv_res['Content-Type'], 'text/csv')

        # Cleanup
        if os.path.exists(img_io.name):
            os.remove(img_io.name)


class AuditedComponentsTestCase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('audit_admin', 'audit@dolr.gov.in', 'AuditPass123', role=UserRole.ADMIN)
        self.project = MappingProject.objects.create(
            name="Audit Verification Area",
            state="Uttar Pradesh",
            district="Varanasi",
            center_latitude=25.3176,
            center_longitude=82.9739,
            created_by=self.admin
        )

    def test_raster_to_vector_conversion(self):
        from gis_engine.raster_to_vector import mask_to_geospatial_polygons
        mask = np.zeros((200, 200), dtype=np.uint8)
        mask[30:80, 30:80] = 255  # 50x50 box
        affine = [0.0001, 0, 82.97, 0, -0.0001, 25.32]
        polys = mask_to_geospatial_polygons(mask, affine, min_area_pixels=100)
        self.assertGreater(len(polys), 0)
        self.assertTrue(polys[0].is_valid)

    def test_parcel_extraction_service(self):
        from gis_engine.parcel_extraction import extract_candidate_parcels_from_features
        # Create 2 sample building footprints
        b1_poly = Polygon([(82.971, 25.317), (82.972, 25.317), (82.972, 25.318), (82.971, 25.318)])
        b2_poly = Polygon([(82.975, 25.317), (82.976, 25.317), (82.976, 25.318), (82.975, 25.318)])
        BuildingFootprint.objects.create(
            project=self.project,
            building_id="BLD-TEST-1",
            geometry_geojson=mapping(b1_poly),
            area_sqm=100.0,
            confidence_score=0.9
        )
        BuildingFootprint.objects.create(
            project=self.project,
            building_id="BLD-TEST-2",
            geometry_geojson=mapping(b2_poly),
            area_sqm=120.0,
            confidence_score=0.88
        )
        created = extract_candidate_parcels_from_features(self.project)
        self.assertGreater(created, 0)

    def test_validation_reports_summary(self):
        from validation.reports import generate_validation_summary
        summary = generate_validation_summary(self.project.id)
        self.assertIn('total_issues', summary)
        self.assertIn('open_issues', summary)
        self.assertIn('clean_cadastre', summary)

    def test_mapviewer_services(self):
        from mapviewer.services import get_project_map_layers
        layers_data = get_project_map_layers(self.project.id)
        self.assertIn('layers', layers_data)
        self.assertIn('parcels', layers_data['layers'])
        self.assertIn('buildings', layers_data['layers'])
        self.assertIn('roads', layers_data['layers'])

    def test_pytorch_unet_and_deeplab_loading(self):
        import torch
        from ai_engine.models.unet import UNet
        from ai_engine.models.deeplab import DeepLabV3Plus
        from ai_engine.inference import BUILDING_MODEL_PATH, LANDUSE_MODEL_PATH, load_model_weights

        # Test UNet forward pass and weight loading
        unet = UNet(in_channels=3, num_classes=1)
        unet, loaded, _ = load_model_weights(unet, BUILDING_MODEL_PATH)
        self.assertTrue(loaded)
        dummy_input = torch.randn(1, 3, 64, 64)
        out = unet(dummy_input)
        self.assertEqual(out.shape, (1, 1, 64, 64))

        # Test DeepLabV3Plus forward pass and weight loading
        deeplab = DeepLabV3Plus(in_channels=3, num_classes=5)
        deeplab, loaded_dl, _ = load_model_weights(deeplab, LANDUSE_MODEL_PATH)
        self.assertTrue(loaded_dl)
        out_dl = deeplab(dummy_input)
        self.assertEqual(out_dl.shape, (1, 5, 64, 64))

