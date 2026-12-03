from django.urls import path
from . import views

urlpatterns = [
    path('', views.validation_index_view, name='validation_index'),
    path('project/<int:project_id>/', views.validation_dashboard_view, name='validation_dashboard'),
    path('project/<int:project_id>/run/', views.run_validation_view, name='run_validation'),
    path('issue/<int:issue_id>/resolve/', views.resolve_issue_view, name='resolve_issue'),
]
