from django.conf import settings
from core.decorators import get_user_role


def coaching_context(request):
    role = get_user_role(request.user) if hasattr(request, 'user') else None
    display_name = ''
    if hasattr(request, 'user') and request.user.is_authenticated:
        display_name = request.user.get_full_name() or request.user.username
    return {
        'COACHING_NAME': getattr(settings, 'COACHING_NAME', 'Coaching Institute'),
        'COACHING_SHORT': getattr(settings, 'COACHING_SHORT', 'CM'),
        'COACHING_ADDRESS': getattr(settings, 'COACHING_ADDRESS', ''),
        'COACHING_PHONE': getattr(settings, 'COACHING_PHONE', ''),
        'COACHING_EMAIL': getattr(settings, 'COACHING_EMAIL', ''),
        'COACHING_SESSION': getattr(settings, 'COACHING_SESSION', '2026 - 27'),
        'user_role': role,
        'user_display_name': display_name,
    }
