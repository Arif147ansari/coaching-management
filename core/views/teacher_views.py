import calendar
from datetime import date, datetime
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from core.calculations import get_teacher_month_attendance, get_teacher_salary_history
from core.decorators import teacher_required
from core.models import Attendance, Batch, TeacherAttendance


def _parse_date(date_str):
    if not date_str:
        return date.today()
    try:
        return datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return date.today()


def _parse_month(month_str):
    today = date.today()
    if not month_str:
        return date(today.year, today.month, 1)
    try:
        year_s, mon_s = month_str.split('-')
        return date(int(year_s), int(mon_s), 1)
    except (ValueError, TypeError):
        return date(today.year, today.month, 1)


@teacher_required
def teacher_profile_view(request):
    teacher = request.user.teacher
    if request.method == 'POST':
        pwd_form = PasswordChangeForm(request.user, request.POST)
        if pwd_form.is_valid():
            user = pwd_form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Password updated successfully.')
            return redirect('teacher_profile')
    else:
        pwd_form = PasswordChangeForm(request.user)
    for field in pwd_form.fields.values():
        field.widget.attrs.setdefault('class', 'form-control')

    return render(request, 'core/teacher/profile.html', {
        'active_menu': 'profile',
        'teacher': teacher,
        'pwd_form': pwd_form,
    })


@teacher_required
def teacher_batches_view(request):
    teacher = request.user.teacher
    batches = teacher.batches.select_related('course').annotate(student_count=Count('enrollments'))
    return render(request, 'core/teacher/batches.html', {
        'active_menu': 'batches',
        'batches': batches,
    })


@teacher_required
def teacher_batch_students_view(request, pk):
    teacher = request.user.teacher
    batch = get_object_or_404(Batch.objects.select_related('course'), pk=pk, teacher=teacher)
    enrollments = batch.enrollments.select_related('student__user').filter(student__is_active=True)
    return render(request, 'core/teacher/batch_students.html', {
        'active_menu': 'batches',
        'batch': batch,
        'enrollments': enrollments,
    })


@teacher_required
def teacher_mark_attendance_view(request):
    teacher = request.user.teacher
    batches = teacher.batches.select_related('course').all()
    batch_id = request.POST.get('batch_id') or request.GET.get('batch')
    selected_date = _parse_date(request.POST.get('date') or request.GET.get('date'))

    selected_batch = None
    if batch_id and str(batch_id).isdigit():
        selected_batch = batches.filter(pk=int(batch_id)).first()
    if selected_batch is None:
        selected_batch = batches.first()

    if request.method == 'POST' and selected_batch:
        enrollments = selected_batch.enrollments.select_related('student__user').filter(student__is_active=True)
        with transaction.atomic():
            for enr in enrollments:
                status = request.POST.get(f'status_{enr.student_id}', 'P')
                if status not in ('P', 'A', 'L'):
                    status = 'P'
                Attendance.objects.update_or_create(
                    student=enr.student,
                    batch=selected_batch,
                    date=selected_date,
                    defaults={'status': status},
                )
        messages.success(request, f'Attendance saved for {selected_batch} on {selected_date:%d %b %Y}.')
        return redirect(f'{request.path}?batch={selected_batch.pk}&date={selected_date.isoformat()}')

    rows = []
    if selected_batch:
        enrollments = selected_batch.enrollments.select_related('student__user').filter(student__is_active=True)
        existing = {
            a.student_id: a.status
            for a in Attendance.objects.filter(batch=selected_batch, date=selected_date)
        }
        for enr in enrollments:
            rows.append({
                'student': enr.student,
                'status': existing.get(enr.student_id, 'P'),
            })

    return render(request, 'core/teacher/attendance.html', {
        'active_menu': 'attendance',
        'batches': batches,
        'selected_batch': selected_batch,
        'selected_date': selected_date,
        'rows': rows,
    })


@teacher_required
def teacher_my_attendance_view(request):
    teacher = request.user.teacher
    target_month = _parse_month(request.GET.get('month'))
    stats = get_teacher_month_attendance(teacher, target_month.year, target_month.month)

    records = {
        a.date.day: a
        for a in TeacherAttendance.objects.filter(
            teacher=teacher,
            date__year=target_month.year,
            date__month=target_month.month,
        )
    }
    _, num_days = calendar.monthrange(target_month.year, target_month.month)
    days = []
    for day_num in range(1, num_days + 1):
        rec = records.get(day_num)
        days.append({
            'day': day_num,
            'status': rec.status if rec else None,
            'remarks': rec.remarks if rec else '',
        })

    return render(request, 'core/teacher/my_attendance.html', {
        'active_menu': 'my_attendance',
        'target_month': target_month,
        'month_value': target_month.strftime('%Y-%m'),
        'stats': stats,
        'days': days,
    })


@teacher_required
def teacher_my_salary_view(request):
    teacher = request.user.teacher
    salary_data = get_teacher_salary_history(teacher)
    return render(request, 'core/teacher/my_salary.html', {
        'active_menu': 'my_salary',
        'teacher': teacher,
        'salary_data': salary_data,
    })
