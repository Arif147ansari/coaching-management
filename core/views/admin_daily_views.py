from datetime import date, datetime
from decimal import Decimal
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from core.calculations import (
    get_enrollment_fee_summary,
    get_teacher_month_attendance,
    get_teacher_month_salary,
    get_teacher_salary_history,
    month_start,
)
from core.decorators import admin_required
from core.forms import FeePaymentForm, SalaryPaymentForm
from core.models import (
    Attendance,
    Batch,
    Enrollment,
    FeePayment,
    SalaryPayment,
    Teacher,
    TeacherAttendance,
)


def _parse_date(date_str, fallback=None):
    if fallback is None:
        fallback = date.today()
    if not date_str:
        return fallback
    try:
        return datetime.strptime(date_str, '%Y-%m-%d').date()
    except ValueError:
        return fallback


def _parse_month(month_str):
    today = date.today()
    if not month_str:
        return date(today.year, today.month, 1)
    try:
        year_s, mon_s = month_str.split('-')
        return date(int(year_s), int(mon_s), 1)
    except (ValueError, TypeError):
        return date(today.year, today.month, 1)


# --- Student Attendance (Admin: all batches) ---

@admin_required
def student_attendance_view(request):
    batches = Batch.objects.select_related('course', 'teacher__user').all()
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

    return render(request, 'core/admin/student_attendance.html', {
        'active_menu': 'attendance',
        'batches': batches,
        'selected_batch': selected_batch,
        'selected_date': selected_date,
        'rows': rows,
    })


# --- Teacher Attendance (Admin) ---

@admin_required
def teacher_attendance_view(request):
    selected_date = _parse_date(request.POST.get('date') or request.GET.get('date'))
    teachers = Teacher.objects.filter(is_active=True).select_related('user')

    if request.method == 'POST':
        with transaction.atomic():
            for teacher in teachers:
                status = request.POST.get(f'status_{teacher.pk}', 'P')
                if status not in ('P', 'A', 'L'):
                    status = 'P'
                remarks = request.POST.get(f'remarks_{teacher.pk}', '').strip()
                TeacherAttendance.objects.update_or_create(
                    teacher=teacher,
                    date=selected_date,
                    defaults={'status': status, 'remarks': remarks},
                )
        messages.success(request, f'Teacher attendance saved for {selected_date:%d %b %Y}.')
        return redirect(f'{request.path}?date={selected_date.isoformat()}')

    existing = {
        a.teacher_id: a
        for a in TeacherAttendance.objects.filter(date=selected_date)
    }
    rows = []
    for teacher in teachers:
        rec = existing.get(teacher.pk)
        month_stats = get_teacher_month_attendance(teacher, selected_date.year, selected_date.month)
        rows.append({
            'teacher': teacher,
            'status': rec.status if rec else 'P',
            'remarks': rec.remarks if rec else '',
            'month_stats': month_stats,
        })

    return render(request, 'core/admin/teacher_attendance.html', {
        'active_menu': 'teacher_attendance',
        'selected_date': selected_date,
        'rows': rows,
    })


# --- Fees & Receipts ---

@admin_required
def fees_view(request):
    tab = request.GET.get('tab', 'due')
    enrollments = Enrollment.objects.select_related('student__user', 'batch__course').prefetch_related('payments')
    fee_rows = []
    for enr in enrollments:
        summary = get_enrollment_fee_summary(enr)
        summary['last_payment'] = enr.payments.order_by('-paid_on', '-id').first()
        fee_rows.append(summary)

    payments = FeePayment.objects.select_related('enrollment__student__user', 'enrollment__batch__course')
    return render(request, 'core/admin/fees.html', {
        'active_menu': 'fees',
        'tab': tab,
        'fee_rows': fee_rows,
        'payments': payments,
    })


@admin_required
def fee_payment_add(request):
    initial = {}
    enrollment_id = request.GET.get('enrollment')
    if enrollment_id and enrollment_id.isdigit():
        enr = Enrollment.objects.filter(pk=int(enrollment_id)).first()
        if enr:
            initial['enrollment'] = enr
            summary = get_enrollment_fee_summary(enr)
            if summary['due'] > 0:
                initial['amount'] = summary['due']

    if request.method == 'POST':
        form = FeePaymentForm(request.POST)
        if form.is_valid():
            payment = form.save()
            messages.success(request, f'Fee payment of Rs {payment.amount} recorded (Receipt #{payment.id:04d}).')
            return redirect('admin_fee_receipt', pk=payment.pk)
    else:
        form = FeePaymentForm(initial=initial)

    return render(request, 'core/admin/fee_payment_form.html', {
        'active_menu': 'fees',
        'form': form,
    })


@admin_required
def fee_receipt_view(request, pk):
    payment = get_object_or_404(
        FeePayment.objects.select_related('enrollment__student__user', 'enrollment__batch__course'),
        pk=pk,
    )
    summary = get_enrollment_fee_summary(payment.enrollment)
    return render(request, 'core/admin/fee_receipt.html', {
        'active_menu': 'fees',
        'payment': payment,
        'summary': summary,
    })


# --- Teacher Salary & Slips ---

@admin_required
def salary_view(request):
    target_month = _parse_month(request.GET.get('month'))
    teachers = Teacher.objects.filter(is_active=True).select_related('user')

    rows = []
    total_salary = Decimal('0.00')
    total_paid = Decimal('0.00')
    total_due = Decimal('0.00')

    for teacher in teachers:
        if month_start(teacher.joining_date) > target_month:
            continue
        info = get_teacher_month_salary(teacher, target_month)
        history = get_teacher_salary_history(teacher)
        info['overall_due'] = history['total_due']
        total_salary += info['salary']
        total_paid += info['paid']
        total_due += info['due']
        rows.append(info)

    return render(request, 'core/admin/salary.html', {
        'active_menu': 'salary',
        'target_month': target_month,
        'month_value': target_month.strftime('%Y-%m'),
        'rows': rows,
        'total_salary': total_salary,
        'total_paid': total_paid,
        'total_due': total_due,
    })


@admin_required
def salary_pay_view(request):
    initial = {}
    teacher_id = request.GET.get('teacher')
    month_str = request.GET.get('month')
    if month_str:
        initial['month_str'] = month_str
    if teacher_id and teacher_id.isdigit():
        teacher = Teacher.objects.filter(pk=int(teacher_id)).first()
        if teacher:
            initial['teacher'] = teacher
            target_m = _parse_month(month_str)
            info = get_teacher_month_salary(teacher, target_m)
            if info['due'] > 0:
                initial['amount'] = info['due']

    if request.method == 'POST':
        form = SalaryPaymentForm(request.POST)
        if form.is_valid():
            payment = form.save()
            messages.success(request, f'Salary payment of Rs {payment.amount} saved (Slip #{payment.id:04d}).')
            return redirect('admin_salary_slip', pk=payment.pk)
    else:
        form = SalaryPaymentForm(initial=initial)

    return render(request, 'core/admin/salary_pay_form.html', {
        'active_menu': 'salary',
        'form': form,
    })


@admin_required
def salary_slip_view(request, pk):
    payment = get_object_or_404(SalaryPayment.objects.select_related('teacher__user'), pk=pk)
    month_info = get_teacher_month_salary(payment.teacher, payment.for_month)
    return render(request, 'core/admin/salary_slip.html', {
        'active_menu': 'salary',
        'payment': payment,
        'month_info': month_info,
    })
