from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import redirect, render
from core.decorators import (
    admin_required,
    get_user_role,
    redirect_to_role_dashboard,
    student_required,
    teacher_required,
)


def home_view(request):
    if request.user.is_authenticated:
        role = get_user_role(request.user)
        if role:
            return redirect_to_role_dashboard(role)
    return redirect('login')


def login_view(request):
    if request.user.is_authenticated:
        role = get_user_role(request.user)
        if role:
            return redirect_to_role_dashboard(role)

    selected_tab = request.POST.get('role_tab', 'student')
    if selected_tab not in ('student', 'teacher', 'admin'):
        selected_tab = 'student'

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)

        if user is None:
            messages.error(request, 'Invalid username or password.')
        else:
            db_role = get_user_role(user)
            if db_role is None:
                messages.error(request, 'Account is inactive or has no role assigned.')
            elif db_role != selected_tab:
                role_label = db_role.capitalize()
                messages.error(request, f'This is a {role_label} account, choose {role_label} tab.')
            else:
                login(request, user)
                return redirect_to_role_dashboard(db_role)

    return render(request, 'core/login.html', {'selected_tab': selected_tab})


def logout_view(request):
    logout(request)
    return redirect('login')


@admin_required
def admin_dashboard(request):
    return render(request, 'core/admin/dashboard.html', {'active_menu': 'dashboard'})


@teacher_required
def teacher_dashboard(request):
    return render(request, 'core/teacher/dashboard.html', {'active_menu': 'dashboard'})


@student_required
def student_dashboard(request):
    return render(request, 'core/student/dashboard.html', {'active_menu': 'dashboard'})
