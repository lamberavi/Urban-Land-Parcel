from django.urls import path
from . import views

urlpatterns = [
    path('parcels/<int:project_id>/', views.parcel_list_view, name='parcel_list'),
    path('parcels/<int:parcel_id>/detail/', views.parcel_detail_view, name='parcel_detail'),
    path('parcels/<int:parcel_id>/update-boundary/', views.update_parcel_boundary_view, name='update_parcel_boundary'),
]

