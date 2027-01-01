from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from core.calculations import (
    evaluate_student_course_results,
    get_enrollment_fee_summary,
    get_grade_info,
    get_teacher_month_salary,
)
from core.decorators import admin_required, student_required
from core.forms import ExamForm
from core.models import Course, Exam, FeePayment, Result, SalaryPayment, Student
from core.pdf import build_fee_receipt_pdf, build_report_card_pdf, build_salary_slip_pdf


# --- Admin: Exams & Marks ---

@admin_required
def admin_exams_view(request):
    if request.method == 'POST':
        form = ExamForm(request.POST)
        if form.is_valid():
            exam = form.save()
            messages.success(request, f'Exam "{exam.name} - {exam.subject}" created. Enter marks below.')
            return redirect('admin_exam_marks', pk=exam.pk)
    else:
        form = ExamForm()

    exams = Exam.objects.select_related('course', 'batch').order_by('-date', '-id')
    return render(request, 'core/admin/exams.html', {
        'active_menu': 'exams',
        'form': form,
        'exams': exams,
    })


@admin_required
def admin_exam_marks_view(request, pk):
    exam = get_object_or_404(Exam.objects.select_related('course', 'batch'), pk=pk)
    enrollments = exam.batch.enrollments.select_related('student__user').filter(student__is_active=True)

    if request.method == 'POST':
        errors = []
        parsed_entries = []
        for enr in enrollments:
            sid = enr.student_id
            is_absent = request.POST.get(f'absent_{sid}') == 'on'
            raw_marks = request.POST.get(f'marks_{sid}', '').strip()
            remarks = request.POST.get(f'remarks_{sid}', '').strip()

            marks_val = None
            if not is_absent and raw_marks != '':
                try:
                    marks_val = Decimal(raw_marks)
                    if marks_val < 0 or marks_val > Decimal(exam.total_marks):
                        errors.append(f'{enr.student.full_name}: marks must be between 0 and {exam.total_marks}.')
                except InvalidOperation:
                    errors.append(f'{enr.student.full_name}: invalid marks "{raw_marks}".')
            parsed_entries.append((enr.student, is_absent, marks_val, remarks))

        if errors:
            for err in errors:
                messages.error(request, err)
        else:
            with transaction.atomic():
                for student, is_absent, marks_val, remarks in parsed_entries:
                    if not is_absent and marks_val is None and remarks == '':
                        Result.objects.filter(exam=exam, student=student).delete()
                    else:
                        Result.objects.update_or_create(
                            exam=exam,
                            student=student,
                            defaults={
                                'is_absent': is_absent,
                                'marks_obtained': None if is_absent else marks_val,
                                'remarks': remarks,
                            },
                        )
                if 'publish_toggle' in request.POST:
                    exam.is_published = request.POST.get('is_published') == 'on'
                    exam.save(update_fields=['is_published'])
            messages.success(request, 'Marks saved successfully.')
            return redirect('admin_exam_marks', pk=exam.pk)

    existing = {r.student_id: r for r in exam.results.all()}
    rows = []
    for enr in enrollments:
        res = existing.get(enr.student_id)
        grade = ''
        if res:
            if res.is_absent:
                grade = 'AB'
            elif res.marks_obtained is not None and exam.total_marks > 0:
                pct = (float(res.marks_obtained) / float(exam.total_marks)) * 100
                grade, _, _ = get_grade_info(pct)
        rows.append({
            'student': enr.student,
            'result': res,
            'grade': grade,
        })

    return render(request, 'core/admin/exam_marks.html', {
        'active_menu': 'exams',
        'exam': exam,
        'rows': rows,
    })


@admin_required
def admin_exam_toggle_publish_view(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    if request.method == 'POST':
        exam.is_published = not exam.is_published
        exam.save(update_fields=['is_published'])
        state = 'published' if exam.is_published else 'unpublished (Draft)'
        messages.success(request, f'Exam "{exam.name}" is now {state}.')
    next_url = request.POST.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('admin_exams')


@admin_required
def admin_exam_delete_view(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    if request.method == 'POST':
        label = f'{exam.name} ({exam.subject})'
        exam.delete()
        messages.success(request, f'Exam "{label}" deleted.')
    return redirect('admin_exams')


# --- Report Card PDF (Admin & Student) ---

@admin_required
def admin_report_card_pdf_view(request, student_pk, course_pk):
    student = get_object_or_404(Student.objects.select_related('user'), pk=student_pk)
    course = get_object_or_404(Course, pk=course_pk)
    evaluation = evaluate_student_course_results(student, course, published_only=True)
    if not evaluation:
        raise Http404('No published exam results found for this student in this course.')
    pdf_buf = build_report_card_pdf(student, evaluation)
    filename = f'report_card_{student.user.username}_{course.pk}.pdf'
    return FileResponse(pdf_buf, as_attachment=True, filename=filename, content_type='application/pdf')


# --- PDF Fee Receipt & Salary Slip ---

@admin_required
def admin_fee_receipt_pdf_view(request, pk):
    payment = get_object_or_404(
        FeePayment.objects.select_related('enrollment__student__user', 'enrollment__batch__course'),
        pk=pk,
    )
    summary = get_enrollment_fee_summary(payment.enrollment)
    pdf_buf = build_fee_receipt_pdf(payment, summary)
    return FileResponse(pdf_buf, as_attachment=True, filename=f'fee_receipt_{payment.id:04d}.pdf', content_type='application/pdf')


@admin_required
def admin_salary_slip_pdf_view(request, pk):
    payment = get_object_or_404(SalaryPayment.objects.select_related('teacher__user'), pk=pk)
    month_info = get_teacher_month_salary(payment.teacher, payment.for_month)
    pdf_buf = build_salary_slip_pdf(payment, month_info)
    return FileResponse(pdf_buf, as_attachment=True, filename=f'salary_slip_{payment.id:04d}.pdf', content_type='application/pdf')


# --- Student Portal: Results & Report Card ---

@student_required
def student_results_view(request):
    student = request.user.student
    course_ids = list(student.enrollments.values_list('batch__course_id', flat=True).distinct())
    courses = Course.objects.filter(pk__in=course_ids)
    evaluations = []
    for course in courses:
        ev = evaluate_student_course_results(student, course, published_only=True)
        if ev:
            evaluations.append(ev)
    return render(request, 'core/student/results.html', {
        'active_menu': 'results',
        'evaluations': evaluations,
    })


@student_required
def student_report_card_pdf_view(request, course_pk):
    student = request.user.student
    course = get_object_or_404(Course, pk=course_pk)
    evaluation = evaluate_student_course_results(student, course, published_only=True)
    if not evaluation:
        raise Http404('No published exam results available for this course.')
    pdf_buf = build_report_card_pdf(student, evaluation)
    filename = f'report_card_{student.user.username}_{course.pk}.pdf'
    return FileResponse(pdf_buf, as_attachment=True, filename=filename, content_type='application/pdf')


@student_required
def student_fee_receipt_pdf_view(request, pk):
    student = request.user.student
    payment = get_object_or_404(
        FeePayment.objects.select_related('enrollment__student__user', 'enrollment__batch__course'),
        pk=pk,
        enrollment__student=student,
    )
    summary = get_enrollment_fee_summary(payment.enrollment)
    pdf_buf = build_fee_receipt_pdf(payment, summary)
    return FileResponse(pdf_buf, as_attachment=True, filename=f'fee_receipt_{payment.id:04d}.pdf', content_type='application/pdf')
