from django.urls import path
from . import views

urlpatterns = [
    path('', views.ground_truth_index_view, name='ground_truth_index'),
    path('project/<int:project_id>/', views.ground_truth_dashboard_view, name='ground_truth_dashboard'),
    path('project/<int:project_id>/upload/', views.upload_ground_truth_view, name='upload_ground_truth'),
    path('verify/<int:parcel_id>/', views.verify_parcel_view, name='verify_parcel'),
]
