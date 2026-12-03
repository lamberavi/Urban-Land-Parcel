from django.conf import settings

def app_branding(request):
    return {
        'APP_NAME': getattr(settings, 'APP_NAME', 'UrbanCadastral AI'),
        'APP_SUBTITLE': getattr(settings, 'APP_SUBTITLE', 'AI-Powered Urban Land Intelligence Platform'),
        'APP_ORGANIZATION': getattr(settings, 'APP_ORGANIZATION', 'Ministry of Rural Development'),
        'APP_DEPARTMENT': getattr(settings, 'APP_DEPARTMENT', 'Department of Land Resources (DoLR), Government of India'),
        'USER_ROLE': getattr(request.user, 'role', '') if request.user.is_authenticated else '',
    }

