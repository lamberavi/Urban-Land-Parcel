from django.urls import path
from . import views

urlpatterns = [
    path('', views.reports_global_index_view, name='reports_global_index'),
    path('project/<int:project_id>/', views.reports_index_view, name='reports_index'),
    path('project/<int:project_id>/pdf/', views.generate_pdf_report_view, name='generate_pdf_report'),
    path('project/<int:project_id>/export/<str:export_type>/', views.export_gis_data_view, name='export_gis_data'),
]
