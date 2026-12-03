import os
import sys
from pathlib import Path

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# Quick-start development settings - unsuitable for production
# See https://docs.djangoproject.com/en/5.0/howto/deployment/checklist/

SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY', 
    'urban-cadastral-ai-dolr-gov-in-secure-key-2026-prod-alpha-99'
)

DEBUG = os.environ.get('DEBUG', 'True').lower() in ('true', '1', 't', 'yes')

ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', '*').split(',')

# Dynamic GDAL/GEOS library detection for Windows environments
if sys.platform == 'win32':
    site_pkgs = os.path.join(sys.prefix, 'Lib', 'site-packages')
    for lib_folder in ['rasterio.libs', 'pyogrio.libs']:
        cand_dir = os.path.join(site_pkgs, lib_folder)
        if os.path.isdir(cand_dir):
            if hasattr(os, 'add_dll_directory'):
                try:
                    os.add_dll_directory(cand_dir)
                except Exception:
                    pass
            for f in os.listdir(cand_dir):
                if f.startswith('gdal') and f.endswith('.dll') and 'GDAL_LIBRARY_PATH' not in locals():
                    GDAL_LIBRARY_PATH = os.path.join(cand_dir, f)
                elif f.startswith('geos_c') and f.endswith('.dll') and 'GEOS_LIBRARY_PATH' not in locals():
                    GEOS_LIBRARY_PATH = os.path.join(cand_dir, f)

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third party
    'rest_framework',

    # Core UrbanCadastral AI Apps
    'accounts.apps.AccountsConfig',
    'dashboard.apps.DashboardConfig',
    'projects.apps.ProjectsConfig',
    'datasets.apps.DatasetsConfig',
    'preprocessing.apps.PreprocessingConfig',
    'ai_engine.apps.AiEngineConfig',
    'gis_engine.apps.GisEngineConfig',
    'validation.apps.ValidationConfig',
    'mapviewer.apps.MapviewerConfig',
    'ground_truth.apps.GroundTruthConfig',
    'reports.apps.ReportsConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'dashboard.context_processors.app_branding',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# Database Configuration
# Supports both PostgreSQL/PostGIS (for Docker/Production) and SQLite (for quick local setup/testing)
DB_ENGINE = os.environ.get('DB_ENGINE', 'sqlite')

if DB_ENGINE == 'postgis' or DB_ENGINE == 'postgresql':
    DATABASES = {
        'default': {
            'ENGINE': 'django.contrib.gis.db.backends.postgis' if DB_ENGINE == 'postgis' else 'django.db.backends.postgresql',
            'NAME': os.environ.get('DB_NAME', 'urbancadastral_db'),
            'USER': os.environ.get('DB_USER', 'postgres'),
            'PASSWORD': os.environ.get('DB_PASSWORD', 'postgres'),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '5432'),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# Custom User Model
AUTH_USER_MODEL = 'accounts.User'

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 8},
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization
LANGUAGE_CODE = 'en-in'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Media files (Drone imagery, Orthophotos, DSM/DTM, Reports)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# File Upload Limits (Support up to 250 MB GeoTIFF / imagery archives)
FILE_UPLOAD_MAX_MEMORY_SIZE = 262144000  # 250 MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 262144000
DATA_UPLOAD_MAX_NUMBER_FIELDS = 10000

# Authentication Redirects
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'

# REST Framework Configuration
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
        'rest_framework.authentication.BasicAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
}

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# UrbanCadastral AI Platform Information
APP_NAME = "UrbanCadastral AI"
APP_SUBTITLE = "AI-Powered Urban Land Intelligence Platform"
APP_ORGANIZATION = "Ministry of Rural Development"
APP_DEPARTMENT = "Department of Land Resources (DoLR), Government of India"

