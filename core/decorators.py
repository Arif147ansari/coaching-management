from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def get_user_role(user):
    """Read the user's real role strictly from the database."""
    if not user or not user.is_authenticated:
        return None
    if user.is_superuser:
        return 'admin'
    if hasattr(user, 'teacher') and user.teacher.is_active:
        return 'teacher'
    if hasattr(user, 'student') and user.student.is_active:
        return 'student'
    return None


def redirect_to_role_dashboard(role):
    if role == 'admin':
        return redirect('admin_dashboard')
    if role == 'teacher':
        return redirect('teacher_dashboard')
    if role == 'student':
        return redirect('student_dashboard')
    return redirect('login')


def role_required(*allowed_roles):
    """Restrict view access to specified database roles."""
    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            role = get_user_role(request.user)
            if role not in allowed_roles:
                messages.error(request, 'Access denied: you do not have permission to view that page.')
                return redirect_to_role_dashboard(role)
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator


admin_required = role_required('admin')
teacher_required = role_required('teacher')
student_required = role_required('student')
