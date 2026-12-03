from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('dashboard.urls')),
    path('accounts/', include('accounts.urls')),
    path('projects/', include('projects.urls')),
    path('datasets/', include('datasets.urls')),
    path('ai/', include('ai_engine.urls')),
    path('gis/', include('gis_engine.urls')),
    path('map/', include('mapviewer.urls')),
    path('validation/', include('validation.urls')),
    path('ground-truth/', include('ground_truth.urls')),
    path('reports/', include('reports.urls')),
    
    # REST API endpoints
    path('api/', include('config.api_urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

