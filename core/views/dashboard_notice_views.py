import json
from datetime import date
from decimal import Decimal
from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from core.calculations import (
    compute_attendance_stats,
    evaluate_student_course_results,
    get_enrollment_fee_summary,
    get_grade_info,
    get_student_batch_attendance,
    get_student_overall_attendance,
    get_student_total_fee_summary,
    get_teacher_month_attendance,
    get_teacher_salary_history,
)
from core.decorators import admin_required, student_required, teacher_required
from core.forms import NoticeForm
from core.models import (
    Attendance,
    Batch,
    Course,
    Enrollment,
    FeePayment,
    Notice,
    Result,
    SalaryPayment,
    Student,
    Teacher,
)


def _recent_months(n=6, ref=None):
    if ref is None:
        ref = date.today()
    months = []
    y, m = ref.year, ref.month
    for _ in range(n):
        months.append(date(y, m, 1))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    months.reverse()
    return months


# --- Dashboards ---

@admin_required
def admin_dashboard(request):
    today = date.today()
    student_count = Student.objects.filter(is_active=True).count()
    teacher_count = Teacher.objects.filter(is_active=True).count()

    today_records = Attendance.objects.filter(date=today)
    today_att = compute_attendance_stats(today_records, criteria=75)

    fee_this_month = (
        FeePayment.objects.filter(paid_on__year=today.year, paid_on__month=today.month)
        .aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )

    total_fee_due = Decimal('0.00')
    for enr in Enrollment.objects.select_related('batch__course').prefetch_related('payments'):
        total_fee_due += get_enrollment_fee_summary(enr)['due']

    total_salary_due = Decimal('0.00')
    for t in Teacher.objects.filter(is_active=True).prefetch_related('salary_payments'):
        total_salary_due += get_teacher_salary_history(t, as_of_date=today)['total_due']

    chart_months = _recent_months(6, today)
    chart_labels = [m.strftime('%b %Y') for m in chart_months]
    chart_values = []
    for m in chart_months:
        amt = (
            FeePayment.objects.filter(paid_on__year=m.year, paid_on__month=m.month)
            .aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        chart_values.append(float(amt))

    latest_notices = Notice.objects.select_related('batch').all()[:5]

    return render(request, 'core/admin/dashboard.html', {
        'active_menu': 'dashboard',
        'today': today,
        'student_count': student_count,
        'teacher_count': teacher_count,
        'today_att': today_att,
        'fee_this_month': fee_this_month,
        'total_fee_due': total_fee_due,
        'total_salary_due': total_salary_due,
        'chart_labels_json': json.dumps(chart_labels),
        'chart_values_json': json.dumps(chart_values),
        'latest_notices': latest_notices,
    })


@teacher_required
def teacher_dashboard(request):
    today = date.today()
    teacher = request.user.teacher
    batches = list(
        teacher.batches.select_related('course').annotate(
            student_count=Count('enrollments', filter=Q(enrollments__student__is_active=True))
        )
    )
    distinct_students = (
        Student.objects.filter(enrollments__batch__in=batches, is_active=True).distinct().count()
    )
    month_att = get_teacher_month_attendance(teacher, today.year, today.month)
    notices = (
        Notice.objects.filter(Q(batch__isnull=True) | Q(batch__in=batches))
        .select_related('batch')[:5]
    )

    return render(request, 'core/teacher/dashboard.html', {
        'active_menu': 'dashboard',
        'today': today,
        'teacher': teacher,
        'batches': batches,
        'batch_count': len(batches),
        'student_count': distinct_students,
        'month_att': month_att,
        'notices': notices,
    })


@student_required
def student_dashboard(request):
    student = request.user.student
    enrollments = list(student.enrollments.select_related('batch__course'))
    overall_att = get_student_overall_attendance(student)
    fee_summary = get_student_total_fee_summary(student)

    warnings = []
    for enr in enrollments:
        stats = get_student_batch_attendance(student, enr.batch)
        if stats['below_criteria']:
            warnings.append({
                'course_name': enr.batch.course.name,
                'batch_name': enr.batch.name,
                'percentage_display': stats['percentage_display'],
                'criteria': stats['criteria'],
                'days_needed': stats['days_needed'],
            })

    latest_result_display = 'No results yet'
    latest_res = (
        Result.objects.filter(student=student, exam__is_published=True, is_absent=False, marks_obtained__isnull=False)
        .select_related('exam')
        .order_by('-exam__date', '-id')
        .first()
    )
    if latest_res and latest_res.exam.total_marks > 0:
        pct = round((float(latest_res.marks_obtained) / float(latest_res.exam.total_marks)) * 100, 1)
        grade, _, _ = get_grade_info(pct)
        latest_result_display = f'{grade} ({pct:g}%)'

    batch_ids = [e.batch_id for e in enrollments]
    notices = (
        Notice.objects.filter(Q(batch__isnull=True) | Q(batch_id__in=batch_ids))
        .select_related('batch')[:5]
    )

    return render(request, 'core/student/dashboard.html', {
        'active_menu': 'dashboard',
        'student': student,
        'overall_att': overall_att,
        'fee_due': fee_summary['total_due'],
        'course_count': len({e.batch.course_id for e in enrollments}),
        'latest_result_display': latest_result_display,
        'warnings': warnings,
        'notices': notices,
    })


# --- Notices (Admin, Teacher, Student) ---

@admin_required
def admin_notices_view(request):
    if request.method == 'POST':
        form = NoticeForm(request.POST)
        if form.is_valid():
            notice = form.save(commit=False)
            notice.created_by = request.user
            notice.save()
            messages.success(request, f'Notice "{notice.title}" posted.')
            return redirect('admin_notices')
    else:
        form = NoticeForm()

    notices = Notice.objects.select_related('batch__course', 'created_by').all()
    return render(request, 'core/admin/notices.html', {
        'active_menu': 'notices',
        'form': form,
        'notices': notices,
    })


@admin_required
def admin_notice_delete_view(request, pk):
    notice = get_object_or_404(Notice, pk=pk)
    if request.method == 'POST':
        notice.delete()
        messages.success(request, 'Notice deleted.')
    return redirect('admin_notices')


@teacher_required
def teacher_notices_view(request):
    teacher = request.user.teacher
    own_batches = teacher.batches.all()
    if request.method == 'POST':
        form = NoticeForm(request.POST, teacher=teacher)
        if form.is_valid():
            notice = form.save(commit=False)
            notice.created_by = request.user
            notice.save()
            messages.success(request, f'Notice "{notice.title}" posted to {notice.batch}.')
            return redirect('teacher_notices')
    else:
        form = NoticeForm(teacher=teacher)

    notices = Notice.objects.filter(Q(batch__isnull=True) | Q(batch__in=own_batches)).select_related('batch', 'created_by')
    return render(request, 'core/teacher/notices.html', {
        'active_menu': 'notices',
        'form': form,
        'notices': notices,
        'has_batches': own_batches.exists(),
    })


@student_required
def student_notices_view(request):
    student = request.user.student
    batch_ids = student.enrollments.values_list('batch_id', flat=True)
    notices = Notice.objects.filter(Q(batch__isnull=True) | Q(batch_id__in=batch_ids)).select_related('batch__course', 'created_by')
    return render(request, 'core/student/notices.html', {
        'active_menu': 'notices',
        'notices': notices,
    })


# --- Admin Reports ---

@admin_required
def admin_reports_view(request):
    today = date.today()
    due_fees = []
    below_attendance = []

    enrollments = Enrollment.objects.select_related('student__user', 'batch__course').prefetch_related('payments')
    for enr in enrollments:
        if not enr.student.is_active:
            continue
        fee_info = get_enrollment_fee_summary(enr)
        if fee_info['due'] > 0:
            due_fees.append(fee_info)

        att_info = get_student_batch_attendance(enr.student, enr.batch)
        if att_info['below_criteria']:
            below_attendance.append({
                'enrollment': enr,
                'stats': att_info,
            })

    salary_due_list = []
    for t in Teacher.objects.filter(is_active=True).select_related('user').prefetch_related('salary_payments'):
        hist = get_teacher_salary_history(t, as_of_date=today)
        if hist['total_due'] > 0:
            salary_due_list.append({
                'teacher': t,
                'total_due': hist['total_due'],
                'total_paid': hist['total_paid'],
            })

    monthly_summary = []
    for m in reversed(_recent_months(6, today)):
        fee_col = (
            FeePayment.objects.filter(paid_on__year=m.year, paid_on__month=m.month)
            .aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        sal_paid = (
            SalaryPayment.objects.filter(paid_on__year=m.year, paid_on__month=m.month)
            .aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        monthly_summary.append({
            'month': m,
            'fee_collected': fee_col,
            'salary_paid': sal_paid,
        })

    return render(request, 'core/admin/reports.html', {
        'active_menu': 'reports',
        'due_fees': due_fees,
        'below_attendance': below_attendance,
        'salary_due_list': salary_due_list,
        'monthly_summary': monthly_summary,
    })
