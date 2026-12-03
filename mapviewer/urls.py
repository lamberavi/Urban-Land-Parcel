from django.urls import path
from . import views

urlpatterns = [
    path('', views.map_index_view, name='map_index'),
    path('project/<int:project_id>/', views.map_view, name='map_view'),
    path('project/<int:project_id>/layers/', views.project_layers_geojson, name='project_layers_geojson'),
]

