from django.contrib.auth.models import AbstractUser
from django.db import models

class UserRole(models.TextChoices):
    ADMIN = 'ADMIN', 'System Administrator'
    SURVEYOR = 'SURVEYOR', 'Field Cadastral Surveyor'
    GIS_OFFICER = 'GIS_OFFICER', 'GIS Verification Officer'

class User(AbstractUser):
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.SURVEYOR,
        help_text="Role determining platform permissions."
    )
    organization = models.CharField(
        max_length=255,
        default="Department of Land Resources (DoLR)",
        blank=True
    )
    designation = models.CharField(max_length=150, blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    badge_number = models.CharField(max_length=50, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_admin_role(self):
        return self.role == UserRole.ADMIN or self.is_superuser

    @property
    def is_surveyor_role(self):
        return self.role == UserRole.SURVEYOR or self.is_admin_role

    @property
    def is_gis_officer_role(self):
        return self.role == UserRole.GIS_OFFICER or self.is_admin_role

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    bio = models.TextField(blank=True)
    preferred_crs = models.CharField(max_length=50, default="EPSG:4326")
    notify_on_validation_error = models.BooleanField(default=True)
    notify_on_processing_complete = models.BooleanField(default=True)

    def __str__(self):
        return f"Profile of {self.user.username}"


class ActivityLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='activity_logs')
    action = models.CharField(max_length=100)
    details = models.TextField(blank=True)
    project_id = models.IntegerField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        user_str = self.user.username if self.user else "System"
        return f"[{self.created_at.strftime('%Y-%m-%d %H:%M')}] {user_str}: {self.action}"

