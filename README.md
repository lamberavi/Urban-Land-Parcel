# UrbanCadastral AI
### AI-Based Automated Urban Parcel Mapping and Cadastral Feature Extraction System Using Drone Imagery

**Ministry of Rural Development | Department of Land Resources (DoLR), Government of India**  
*National Land Records Modernization Programme (NLRMP)*

---

## 1. Project Introduction & Problem Statement

Urban cadastral mapping in India is traditionally executed through manual on-screen photogrammetric interpretation of high-resolution drone imagery combined with labor-intensive, time-consuming field ground-truthing. This conventional paradigm creates significant administrative bottlenecks, human bias in boundary digitisation, high municipal expenditure, and extended turnarounds in updating municipal revenue records.

**UrbanCadastral AI** is a full-stack, enterprise-grade GeoAI web application engineered for the Department of Land Resources (DoLR). The platform automates the extraction of urban cadastral features—including building footprints, road networks, and land-use classifications—from high-resolution drone orthophotos (ORI), Digital Surface Models (DSM), and Digital Terrain Models (DTM). It synthesizes preliminary candidate parcel polygons via constrained Voronoi and corridor tessellation, validates spatial topology against cadastral standards, correlates GNSS RTK survey benchmarks, and produces Survey of India (SoI) compliant cadastral reports and GIS packages.

> **Statutory Notice:** AI-generated parcel boundaries are preliminary candidates. Never present inferred boundaries as legally established ownership boundaries. The platform enforces an audit-logged field verification workflow requiring human review and official revenue officer sign-off.

---

## 2. Key Objectives & Capabilities

1. **Automated Building Footprint Extraction:** Identifies individual built structures, delineates rooftop polygons, computes approximate built-up area in metric units, and stores confidence scores.
2. **Road & Pathway Corridor Delineation:** Extracts arterial roads, colony streets, and narrow pedestrian pathways to establish non-overlapping public right-of-way barriers.
3. **Deep Land-Use Classification:** Categorizes urban land into Residential, Commercial, Industrial, Vegetation/Forest, Open Land, Water Body, Transportation, and Institutional zones using spectral and texture indices.
4. **Preliminary Parcel Boundary Generation:** Generates candidate urban parcel polygons using building curtilage centroids, road corridors, and geometric Voronoi tessellation bounded by project survey envelopes.
5. **Projected UTM Metric Calculation:** Calculates all parcel and building areas strictly in projected metric coordinate systems (UTM Zones 43N–45N / EPSG:32644) rather than raw spherical degree approximations.
6. **Automated Topology Validation Engine:** Detects overlapping parcel boundaries, unintended gaps/slivers (excluding legitimate public roads), bow-tie self-intersections, and duplicate geometries.
7. **Ground-Truth & GNSS Displacement Analysis:** Imports field DGPS/GNSS RTK coordinates and calculates Euclidean boundary offset and polygon IoU overlap.
8. **Statutory Cadastral Reporting:** Generates downloadable official survey reports (PDF via ReportLab), ESRI Shapefile archives (ZIP), OGC GeoJSON feature collections, and CSV parcel registers.

---

## 3. Technology Stack

- **Backend:** Python 3.11+, Django 5.x / 6.x, Django REST Framework
- **Databases:** PostgreSQL 16 + PostGIS 3.4 (Production / Docker); SQLite 3 with Shapely/GeoPandas spatial engine (Standalone Local Dev)
- **Geospatial Processing:** Rasterio, GDAL / GEOS, GeoPandas, Shapely 2.x, PyProj 3.x
- **Computer Vision & AI:** PyTorch (U-Net, YOLO segmentation head), OpenCV, NumPy, SciPy
- **Frontend:** HTML5, CSS3, JavaScript (ES6+), Bootstrap 5.3, Bootstrap Icons, Leaflet.js 1.9.4, Leaflet.Draw, Chart.js 4.4
- **Report Generation:** ReportLab
- **Containerization:** Docker, Docker Compose, Gunicorn

---

## 4. Project Architecture & Folder Structure

```
urban_parcel_mapping/
├── manage.py
├── requirements.txt
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── setup_demo_data.py
├── README.md
│
├── config/                  # Django project root configuration
│   ├── settings.py          # Unified settings (Auto GDAL discovery, PostGIS/SQLite)
│   ├── urls.py              # Root routing
│   ├── api_urls.py          # REST API router
│   ├── api_views.py         # REST API view implementations
│   ├── wsgi.py
│   └── asgi.py
│
├── accounts/                # Role-Based Authentication & Auditing
│   ├── models.py            # Custom User (ADMIN, SURVEYOR, GIS_OFFICER), ActivityLog
│   ├── views.py             # Login, Register, Profile, User Management
│   └── forms.py
│
├── dashboard/               # Executive Analytics Dashboard
│   ├── views.py             # Dashboard views & activity logs
│   ├── services.py          # Dynamic metrics aggregation & Demo loader
│   └── context_processors.py# National / Departmental branding
│
├── projects/                # Cadastral Survey Project Management
│   ├── models.py            # MappingProject model
│   ├── views.py             # Project CRUD & detail views
│   ├── forms.py
│   └── serializers.py
│
├── datasets/                # Drone Imagery & Survey Upload Engine
│   ├── models.py            # Dataset & ProcessingJob models
│   ├── processors.py        # Metadata parser (CRS, extents, resolution, bands)
│   └── forms.py             # Drag-and-drop file upload validator
│
├── preprocessing/           # Raster Preprocessing Pipeline
│   ├── georeferencing.py    # Pixel-to-Geo affine coordinate transforms
│   ├── image_cleaning.py    # Contrast enhancement (CLAHE), NoData masking
│   ├── image_tiling.py      # 512x512 tile slicing with affine preservation
│   └── raster_processing.py # Rasterio & PIL thumbnail generation
│
├── ai_engine/               # GeoAI Deep Learning Feature Extraction
│   ├── models/unet.py       # PyTorch U-Net architecture
│   ├── building_detection.py# Feature 1: Building footprint extractor
│   ├── road_detection.py    # Feature 2: Road & pathway detector
│   ├── landuse_classification.py # Feature 3: Land-use classifier
│   ├── parcel_segmentation.py# Feature 4: Voronoi candidate parcel generator
│   ├── inference.py         # Weights loader & GPU/CPU device detection
│   └── prediction.py        # End-to-end pipeline orchestrator
│
├── gis_engine/              # Vector Geospatial Operations
│   ├── models.py            # Parcel, BuildingFootprint, RoadFeature, LandUseFeature
│   ├── coordinate_conversion.py # UTM metric projection & area calculation
│   ├── polygon_generation.py# Douglas-Peucker simplification, make_valid repair
│   └── spatial_operations.py# Boundary displacement & IoU calculation
│
├── validation/              # Automated Topology Validation Engine
│   ├── models.py            # ValidationResult (Critical, Warning, Info)
│   └── geometry_validation.py # Overlap detection, gap detection, duplicate check
│
├── mapviewer/               # Interactive Web GIS Map (Leaflet.js)
│   ├── views.py             # Map view, dynamic GeoJSON layer endpoints
│   └── urls.py
│
├── ground_truth/            # GNSS & Cadastral Ground-Truth Verification
│   ├── models.py            # GroundTruthRecord, VerificationHistory
│   └── verification.py      # DGPS CSV parser & displacement calculation
│
├── reports/                 # Cadastral Reports & GIS Export Engine
│   ├── export.py            # ReportLab PDF generator, GeoJSON & CSV exporter
│   └── views.py
│
├── templates/               # Responsive HTML5 Django Templates
│   ├── base.html            # Top bar, sidebar, and master layout
│   ├── accounts/
│   ├── dashboard/
│   ├── projects/
│   ├── datasets/
│   ├── ai_engine/
│   ├── gis_engine/
│   ├── mapviewer/
│   ├── validation/
│   ├── ground_truth/
│   └── reports/
│
├── static/                  # Stylesheets, Scripts, and Assets
│   ├── css/style.css
│   └── js/main.js
│
├── media/                   # Uploaded & Generated Media Storage
└── tests/                   # Automated Unit & Integration Test Suite
```

---

## 5. Installation & Setup Instructions

### Prerequisites
- Python 3.11+
- Git

### 1. Clone & Set Up Virtual Environment
```bash
cd Django_project
python -m venv venv

# Windows (PowerShell):
.\venv\Scripts\Activate.ps1

# Linux / macOS:
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Environment Variables
Create a `.env` file based on `.env.example`:
```bash
copy .env.example .env
```

### 4. Database Migrations
```bash
python manage.py migrate
```

### 5. Seed Users & Demonstration Dataset
Run the automatic seeder to create default administrative accounts and load the Varanasi Ward 12 demonstration survey:
```bash
python setup_demo_data.py
```

### 6. Run the Development Server
```bash
python manage.py runserver
```
Access the application at `http://127.0.0.1:8000/`.

---

## 6. Default User Credentials

| Role | Username | Password | Privileges |
| :--- | :--- | :--- | :--- |
| **System Administrator** | `admin` | `Admin@Pass123` | Full access, user management, project control, demo loader |
| **Field Surveyor** | `surveyor` | `Surveyor@123` | Upload drone imagery, import GNSS benchmarks, start extraction |
| **GIS Officer** | `gisofficer` | `GisOfficer@123` | Inspect topology, edit parcel boundaries, verify cadastral title |

---

## 7. Running via Docker & Docker Compose (PostGIS)

For production deployment with a live PostgreSQL 16 + PostGIS 3.4 container:
```bash
# Build and run containers
docker-compose up --build -d

# Check service logs
docker-compose logs -f web
```
The application will be live at `http://localhost:8000/`.

---

## 8. REST API Reference

The platform provides a comprehensive RESTful API for integration with State Land Records systems:

### Authentication
- `POST /api/auth/register/` - Register cadastral user
- `POST /api/auth/login/` - Authenticate session
- `POST /api/auth/logout/` - Terminate session
- `GET /api/auth/profile/` - Active user profile

### Projects & Datasets
- `GET /api/projects/` & `POST /api/projects/` - List / Create projects
- `GET /api/projects/{id}/` - Project details
- `POST /api/datasets/` - Upload dataset with multipart form
- `GET /api/datasets/{id}/` - Dataset metadata

### Processing & AI
- `POST /api/processing/start/` - Trigger AI extraction pipeline
- `GET /api/processing/{id}/status/` - Real-time job progress
- `POST /api/ai/buildings/` - Query building footprints
- `POST /api/ai/parcels/` - Query candidate parcel boundaries

### GIS & Validation
- `GET /api/gis/parcels/?project_id={id}` - List parcel records
- `POST /api/validation/run/` - Run topology validation
- `GET /api/validation/results/?project_id={id}` - List topology errors
- `POST /api/ground-truth/verify/` - Record officer verification determination

### Reports
- `GET /api/reports/?project_id={id}` - List generated documents
- `GET /api/reports/export/?project_id={id}&format=geojson` - Export GeoJSON

---

## 9. Automated Testing

Run the full automated test suite:
```bash
python manage.py test tests
```
The test suite validates:
- User authentication and role permissions (Admin, Surveyor, GIS Officer)
- Project creation and jurisdiction attributes
- Dataset upload, file rejection for invalid formats, and metadata extraction
- Metric area calculation in projected UTM (verifying absence of raw degree calculations)
- Shapely polygon repair (`make_valid`, `buffer(0)`)
- AI Building, Road, and Land-Use extraction
- Candidate parcel boundary segmentation
- Automated topology validation (overlap, duplicate, and gap detection)
- GNSS coordinate parsing and displacement analysis
- PDF cadastral report generation via ReportLab
- Full end-to-end extraction pipeline workflow

---

## 10. AI Model Weights Configuration

Pretrained PyTorch model weights (`.pth`) can be placed in `ai_engine/models/weights/`:
- `building_unet_v1.pth`
- `road_unet_v1.pth`
- `landuse_deeplab_v1.pth`

When custom weights are not provided, the platform transparently falls back to an adaptive, high-contrast computer-vision segmentation engine (CLAHE + Bilateral Filtering + Directional Morphological Kernels + Spectral Indices) to ensure full functionality without simulation or fake data.

