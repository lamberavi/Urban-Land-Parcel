from django import forms
from .models import MappingProject, ProjectStatus
from accounts.models import User, UserRole

class ProjectForm(forms.ModelForm):
    class Meta:
        model = MappingProject
        fields = [
            'name', 'state', 'district', 'city', 'locality',
            'survey_description', 'target_area_hectares',
            'center_latitude', 'center_longitude', 'crs_code',
            'status', 'assigned_surveyor', 'assigned_gis_officer'
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Varanasi Ward 12 Urban Cadastral Survey'}),
            'state': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Uttar Pradesh'}),
            'district': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Varanasi'}),
            'city': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Varanasi'}),
            'locality': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ward / Sector Name'}),
            'survey_description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'target_area_hectares': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.1'}),
            'center_latitude': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.000001'}),
            'center_longitude': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.000001'}),
            'crs_code': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'EPSG:4326'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'assigned_surveyor': forms.Select(attrs={'class': 'form-select'}),
            'assigned_gis_officer': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_surveyor'].queryset = User.objects.filter(role__in=[UserRole.SURVEYOR, UserRole.ADMIN])
        self.fields['assigned_gis_officer'].queryset = User.objects.filter(role__in=[UserRole.GIS_OFFICER, UserRole.ADMIN])

