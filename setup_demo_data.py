import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import User, UserRole
from dashboard.services import load_demo_dataset

def seed():
    """
    Idempotent Seeder for UrbanCadastral AI Demo Users & Cadastral Dataset.
    Safely creates or updates the 3 primary roles with exact required passwords:
    - Admin: admin / Admin@Pass123 (ADMIN)
    - Surveyor: surveyor / Surv@Pass123 (SURVEYOR)
    - GIS Officer: gisofficer / Gis@Pass123 (GIS_OFFICER)
    """
    print("--- Initializing Demo Accounts & Roles ---")

    # 1. System Administrator
    admin, created = User.objects.get_or_create(
        username='admin',
        defaults={
            'email': 'admin@dolr.gov.in',
            'first_name': 'Senior Director',
            'last_name': 'Land Records',
            'organization': 'Ministry of Rural Development, DoLR',
            'designation': 'Director General of Cadastral Surveys',
            'badge_number': 'DoLR-HQ-001'
        }
    )
    admin.set_password('Admin@Pass123')
    admin.role = UserRole.ADMIN
    admin.is_staff = True
    admin.is_superuser = True
    admin.is_active = True
    admin.email = 'admin@dolr.gov.in'
    admin.save()
    print(f"[{'CREATED' if created else 'UPDATED'}] Admin: admin / Admin@Pass123 (Role: ADMIN)")

    # 2. Field Cadastral Surveyor
    surveyor, created = User.objects.get_or_create(
        username='surveyor',
        defaults={
            'email': 'surveyor@dolr.gov.in',
            'first_name': 'Ramesh',
            'last_name': 'Kumar',
            'organization': 'Survey of India (Field Division)',
            'designation': 'Chief Cadastral Surveyor',
            'badge_number': 'SoI-FIELD-772'
        }
    )
    surveyor.set_password('Surv@Pass123')
    surveyor.role = UserRole.SURVEYOR
    surveyor.is_staff = False
    surveyor.is_superuser = False
    surveyor.is_active = True
    surveyor.email = 'surveyor@dolr.gov.in'
    surveyor.save()
    print(f"[{'CREATED' if created else 'UPDATED'}] Field Surveyor: surveyor / Surv@Pass123 (Role: SURVEYOR)")

    # 3. GIS Verification Officer
    gis_officer, created = User.objects.get_or_create(
        username='gisofficer',
        defaults={
            'email': 'gisofficer@dolr.gov.in',
            'first_name': 'Priya',
            'last_name': 'Verma',
            'organization': 'DoLR Geospatial Verification Unit',
            'designation': 'Senior GIS Cartographer',
            'badge_number': 'DoLR-GIS-204'
        }
    )
    gis_officer.set_password('Gis@Pass123')
    gis_officer.role = UserRole.GIS_OFFICER
    gis_officer.is_staff = False
    gis_officer.is_superuser = False
    gis_officer.is_active = True
    gis_officer.email = 'gisofficer@dolr.gov.in'
    gis_officer.save()
    print(f"[{'CREATED' if created else 'UPDATED'}] GIS Officer: gisofficer / Gis@Pass123 (Role: GIS_OFFICER)")

    # 4. Load Official Cadastral Demonstration Dataset
    project, msg = load_demo_dataset(admin)
    if project:
        # Link assigned surveyor and GIS officer to demo project
        project.assigned_surveyor = surveyor
        project.assigned_gis_officer = gis_officer
        project.save()
        print(f"Cadastral Demonstration Project: {project.name} (Parcels: {project.parcel_count})")
        print(f"Assigned Surveyor: {surveyor.username}, Assigned GIS Officer: {gis_officer.username}")
    print(msg)
    print("--- Seeding Completed Successfully ---")

if __name__ == '__main__':
    seed()
