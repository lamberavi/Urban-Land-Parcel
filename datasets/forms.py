import os
from django import forms
from .models import Dataset, DatasetType, DatasetFormat
from projects.models import MappingProject

ALLOWED_EXTENSIONS = ['.tif', '.tiff', '.jpg', '.jpeg', '.png', '.geojson', '.json', '.zip', '.gpkg', '.csv']

class DatasetUploadForm(forms.ModelForm):
    class Meta:
        model = Dataset
        fields = ['project', 'name', 'dataset_type', 'file']
        widgets = {
            'project': forms.Select(attrs={'class': 'form-select'}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Ward_12_Drone_Orthomosaic_5cm.tif'}),
            'dataset_type': forms.Select(attrs={'class': 'form-select'}),
            'file': forms.FileInput(attrs={'class': 'form-control', 'id': 'datasetFileInput'}),
        }

    def clean_file(self):
        uploaded_file = self.cleaned_data.get('file')
        if uploaded_file:
            ext = os.path.splitext(uploaded_file.name)[1].lower()
            if ext not in ALLOWED_EXTENSIONS:
                raise forms.ValidationError(
                    f"Unsupported file format '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
                )
            # Max 250 MB
            if uploaded_file.size > 262144000:
                raise forms.ValidationError("File size exceeds 250 MB limit.")
        return uploaded_file

    def save(self, commit=True):
        instance = super().save(commit=False)
        filename = instance.file.name
        ext = os.path.splitext(filename)[1].lower()
        if ext in ['.tif', '.tiff']:
            instance.file_format = DatasetFormat.GEOTIFF
        elif ext in ['.jpg', '.jpeg']:
            instance.file_format = DatasetFormat.JPG
        elif ext == '.png':
            instance.file_format = DatasetFormat.PNG
        elif ext in ['.geojson', '.json']:
            instance.file_format = DatasetFormat.GEOJSON
        elif ext == '.zip':
            instance.file_format = DatasetFormat.SHAPEFILE_ZIP
        elif ext == '.gpkg':
            instance.file_format = DatasetFormat.GEOPACKAGE
        elif ext == '.csv':
            instance.file_format = DatasetFormat.CSV
        else:
            instance.file_format = DatasetFormat.OTHER

        if commit:
            instance.save()
        return instance
