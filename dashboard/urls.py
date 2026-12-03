from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard_home, name='dashboard'),
    path('demo-data/load/', views.load_demo_dataset_view, name='load_demo_dataset'),
    path('activity/', views.activity_logs_view, name='activity_logs'),
]

