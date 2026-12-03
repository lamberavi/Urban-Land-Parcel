from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, Profile, ActivityLog

class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'organization', 'designation', 'is_staff')
    list_filter = ('role', 'is_staff', 'is_superuser', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        ('Cadastral & Role Information', {
            'fields': ('role', 'organization', 'designation', 'phone_number', 'badge_number')
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Cadastral & Role Information', {
            'fields': ('role', 'organization', 'designation', 'phone_number', 'badge_number')
        }),
    )

admin.site.register(User, CustomUserAdmin)
admin.site.register(Profile)

@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'action', 'project_id', 'ip_address')
    list_filter = ('action', 'created_at')
    search_fields = ('action', 'details', 'user__username')

