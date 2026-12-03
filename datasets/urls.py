from django.urls import path
from . import views

urlpatterns = [
    path('', views.dataset_list_view, name='dataset_list'),
    path('upload/', views.dataset_upload_view, name='dataset_upload'),
    path('<int:dataset_id>/', views.dataset_detail_view, name='dataset_detail'),
    path('<int:dataset_id>/preprocess/', views.dataset_preprocess_view, name='dataset_preprocess'),
    path('<int:dataset_id>/delete/', views.dataset_delete_view, name='dataset_delete'),
]

