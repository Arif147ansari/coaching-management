from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.shortcuts import get_object_or_404, render, redirect
from core.calculations import (
    get_enrollment_fee_summary,
    get_student_batch_attendance,
    get_student_total_fee_summary,
)
from core.decorators import student_required
from core.models import FeePayment


@student_required
def student_courses_view(request):
    student = request.user.student
    enrollments = student.enrollments.select_related('batch__course', 'batch__teacher__user').prefetch_related('payments')
    cards = []
    for enr in enrollments:
        cards.append({
            'enrollment': enr,
            'fee': get_enrollment_fee_summary(enr),
            'attendance': get_student_batch_attendance(student, enr.batch),
        })
    return render(request, 'core/student/courses.html', {
        'active_menu': 'courses',
        'cards': cards,
    })


@student_required
def student_attendance_view(request):
    student = request.user.student
    enrollments = student.enrollments.select_related('batch__course')
    course_blocks = []
    for enr in enrollments:
        stats = get_student_batch_attendance(student, enr.batch)
        records = student.attendances.filter(batch=enr.batch).order_by('-date')[:30]
        course_blocks.append({
            'enrollment': enr,
            'stats': stats,
            'records': records,
        })
    return render(request, 'core/student/attendance.html', {
        'active_menu': 'attendance',
        'course_blocks': course_blocks,
    })


@student_required
def student_fees_view(request):
    student = request.user.student
    fee_summary = get_student_total_fee_summary(student)
    payments = (
        FeePayment.objects.filter(enrollment__student=student)
        .select_related('enrollment__batch__course')
        .order_by('-paid_on', '-id')
    )
    return render(request, 'core/student/fees.html', {
        'active_menu': 'fees',
        'fee_summary': fee_summary,
        'payments': payments,
    })


@student_required
def student_fee_receipt_view(request, pk):
    student = request.user.student
    payment = get_object_or_404(
        FeePayment.objects.select_related('enrollment__student__user', 'enrollment__batch__course'),
        pk=pk,
        enrollment__student=student,
    )
    summary = get_enrollment_fee_summary(payment.enrollment)
    return render(request, 'core/admin/fee_receipt.html', {
        'active_menu': 'fees',
        'payment': payment,
        'summary': summary,
        'is_student_view': True,
    })


@student_required
def student_profile_view(request):
    student = request.user.student
    if request.method == 'POST':
        pwd_form = PasswordChangeForm(request.user, request.POST)
        if pwd_form.is_valid():
            user = pwd_form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Password updated successfully.')
            return redirect('student_profile')
    else:
        pwd_form = PasswordChangeForm(request.user)
    for field in pwd_form.fields.values():
        field.widget.attrs.setdefault('class', 'form-control')

    return render(request, 'core/student/profile.html', {
        'active_menu': 'profile',
        'student': student,
        'pwd_form': pwd_form,
    })
