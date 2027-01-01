from datetime import date
from django.contrib import messages
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from core.calculations import (
    evaluate_student_course_results,
    get_student_batch_attendance,
    get_student_total_fee_summary,
    get_teacher_month_attendance,
    get_teacher_month_salary,
)
from core.decorators import admin_required
from core.forms import (
    BatchForm,
    CourseForm,
    EnrollmentForm,
    StudentCreateForm,
    StudentEditForm,
    TeacherCreateForm,
    TeacherEditForm,
    split_full_name,
)
from core.models import Batch, Course, Enrollment, Student, Teacher


# --- Courses ---

@admin_required
def course_list(request):
    if request.method == 'POST':
        form = CourseForm(request.POST)
        if form.is_valid():
            course = form.save()
            messages.success(request, f'Course "{course.name}" created.')
            return redirect('admin_courses')
    else:
        form = CourseForm()

    courses = Course.objects.annotate(batch_count=Count('batches'))
    return render(request, 'core/admin/courses.html', {
        'active_menu': 'courses',
        'courses': courses,
        'form': form,
    })


@admin_required
def course_edit(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if request.method == 'POST':
        if 'save_course' in request.POST:
            form = CourseForm(request.POST, instance=course)
            batch_form = BatchForm(initial={'course': course})
            if form.is_valid():
                form.save()
                messages.success(request, f'Course "{course.name}" updated.')
                return redirect('admin_course_edit', pk=course.pk)
        elif 'add_batch' in request.POST:
            form = CourseForm(instance=course)
            batch_form = BatchForm(request.POST)
            if batch_form.is_valid():
                batch = batch_form.save(commit=False)
                batch.course = course
                batch.save()
                messages.success(request, f'Batch "{batch.name}" added to {course.name}.')
                return redirect('admin_course_edit', pk=course.pk)
        else:
            form = CourseForm(instance=course)
            batch_form = BatchForm(initial={'course': course})
    else:
        form = CourseForm(instance=course)
        batch_form = BatchForm(initial={'course': course})

    batches = course.batches.select_related('teacher__user').annotate(student_count=Count('enrollments'))
    return render(request, 'core/admin/course_edit.html', {
        'active_menu': 'courses',
        'course': course,
        'form': form,
        'batch_form': batch_form,
        'batches': batches,
    })


@admin_required
def course_delete(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if request.method == 'POST':
        name = course.name
        course.delete()
        messages.success(request, f'Course "{name}" deleted.')
    return redirect('admin_courses')


# --- Batches ---

@admin_required
def batch_list(request):
    batches = Batch.objects.select_related('course', 'teacher__user').annotate(student_count=Count('enrollments'))
    return render(request, 'core/admin/batches.html', {
        'active_menu': 'batches',
        'batches': batches,
    })


@admin_required
def batch_create(request):
    if request.method == 'POST':
        form = BatchForm(request.POST)
        if form.is_valid():
            batch = form.save()
            messages.success(request, f'Batch "{batch}" created.')
            return redirect('admin_batches')
    else:
        form = BatchForm()
    return render(request, 'core/admin/batch_form.html', {
        'active_menu': 'batches',
        'form': form,
        'title': 'Add Batch',
    })


@admin_required
def batch_edit(request, pk):
    batch = get_object_or_404(Batch, pk=pk)
    if request.method == 'POST':
        form = BatchForm(request.POST, instance=batch)
        if form.is_valid():
            form.save()
            messages.success(request, f'Batch "{batch}" updated.')
            return redirect('admin_batches')
    else:
        form = BatchForm(instance=batch)
    return render(request, 'core/admin/batch_form.html', {
        'active_menu': 'batches',
        'form': form,
        'batch': batch,
        'title': f'Edit Batch: {batch.name}',
    })


@admin_required
def batch_delete(request, pk):
    batch = get_object_or_404(Batch, pk=pk)
    if request.method == 'POST':
        label = str(batch)
        batch.delete()
        messages.success(request, f'Batch "{label}" deleted.')
    return redirect('admin_batches')


# --- Teachers ---

@admin_required
def teacher_list(request):
    q = request.GET.get('q', '').strip()
    teachers_qs = Teacher.objects.select_related('user').annotate(batch_count=Count('batches'))
    if q:
        teachers_qs = teachers_qs.filter(
            Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(user__username__icontains=q)
            | Q(subject__icontains=q)
        )
    return render(request, 'core/admin/teachers.html', {
        'active_menu': 'teachers',
        'teachers': teachers_qs,
        'q': q,
    })


@admin_required
def teacher_create(request):
    if request.method == 'POST':
        form = TeacherCreateForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                first_name, last_name = split_full_name(form.cleaned_data['full_name'])
                user = User.objects.create_user(
                    username=form.cleaned_data['username'],
                    password=form.cleaned_data['password'],
                    first_name=first_name,
                    last_name=last_name,
                )
                teacher = Teacher.objects.create(
                    user=user,
                    phone=form.cleaned_data['phone'],
                    address=form.cleaned_data['address'],
                    photo=form.cleaned_data.get('photo'),
                    qualification=form.cleaned_data['qualification'],
                    subject=form.cleaned_data['subject'],
                    joining_date=form.cleaned_data['joining_date'],
                    monthly_salary=form.cleaned_data['monthly_salary'],
                )
            messages.success(request, f'Teacher "{teacher.full_name}" and login account created.')
            return redirect('admin_teachers')
    else:
        form = TeacherCreateForm()
    return render(request, 'core/admin/teacher_form.html', {
        'active_menu': 'teachers',
        'form': form,
        'is_edit': False,
    })


@admin_required
def teacher_edit(request, pk):
    teacher = get_object_or_404(Teacher.objects.select_related('user'), pk=pk)
    if request.method == 'POST':
        form = TeacherEditForm(request.POST, request.FILES, instance=teacher)
        if form.is_valid():
            with transaction.atomic():
                teacher = form.save()
                first_name, last_name = split_full_name(form.cleaned_data['full_name'])
                user = teacher.user
                user.first_name = first_name
                user.last_name = last_name
                user.is_active = teacher.is_active
                new_pwd = form.cleaned_data.get('new_password')
                if new_pwd:
                    user.set_password(new_pwd)
                user.save()
            messages.success(request, f'Teacher "{teacher.full_name}" updated.')
            return redirect('admin_teacher_profile', pk=teacher.pk)
    else:
        form = TeacherEditForm(instance=teacher)
    return render(request, 'core/admin/teacher_form.html', {
        'active_menu': 'teachers',
        'form': form,
        'teacher': teacher,
        'is_edit': True,
    })


@admin_required
def teacher_profile(request, pk):
    teacher = get_object_or_404(Teacher.objects.select_related('user'), pk=pk)
    batches = teacher.batches.select_related('course').annotate(student_count=Count('enrollments'))
    today = date.today()
    month_attendance = get_teacher_month_attendance(teacher, today.year, today.month)
    month_salary = get_teacher_month_salary(teacher, today)
    return render(request, 'core/admin/teacher_profile.html', {
        'active_menu': 'teachers',
        'teacher': teacher,
        'batches': batches,
        'month_attendance': month_attendance,
        'month_salary': month_salary,
        'today': today,
    })


# --- Students ---

@admin_required
def student_list(request):
    q = request.GET.get('q', '').strip()
    batch_id = request.GET.get('batch', '').strip()

    students_qs = Student.objects.select_related('user').prefetch_related('enrollments__batch__course')
    if q:
        students_qs = students_qs.filter(
            Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(user__username__icontains=q)
            | Q(phone__icontains=q)
        )
    if batch_id.isdigit():
        students_qs = students_qs.filter(enrollments__batch_id=int(batch_id)).distinct()

    paginator = Paginator(students_qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    batches = Batch.objects.select_related('course').all()

    return render(request, 'core/admin/students.html', {
        'active_menu': 'students',
        'page_obj': page_obj,
        'batches': batches,
        'q': q,
        'selected_batch': batch_id,
    })


@admin_required
def student_create(request):
    if request.method == 'POST':
        form = StudentCreateForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                first_name, last_name = split_full_name(form.cleaned_data['full_name'])
                user = User.objects.create_user(
                    username=form.cleaned_data['username'],
                    password=form.cleaned_data['password'],
                    first_name=first_name,
                    last_name=last_name,
                )
                student = Student.objects.create(
                    user=user,
                    phone=form.cleaned_data['phone'],
                    guardian_name=form.cleaned_data['guardian_name'],
                    guardian_phone=form.cleaned_data['guardian_phone'],
                    address=form.cleaned_data['address'],
                    photo=form.cleaned_data.get('photo'),
                    admission_date=form.cleaned_data['admission_date'],
                )
                Enrollment.objects.create(
                    student=student,
                    batch=form.cleaned_data['batch'],
                    joined_on=form.cleaned_data['admission_date'],
                )
            messages.success(request, f'Student "{student.full_name}" created and enrolled in {form.cleaned_data["batch"]}.')
            return redirect('admin_students')
    else:
        form = StudentCreateForm()
    return render(request, 'core/admin/student_form.html', {
        'active_menu': 'students',
        'form': form,
        'is_edit': False,
    })


@admin_required
def student_edit(request, pk):
    student = get_object_or_404(Student.objects.select_related('user'), pk=pk)
    if request.method == 'POST':
        form = StudentEditForm(request.POST, request.FILES, instance=student)
        if form.is_valid():
            with transaction.atomic():
                student = form.save()
                first_name, last_name = split_full_name(form.cleaned_data['full_name'])
                user = student.user
                user.first_name = first_name
                user.last_name = last_name
                user.is_active = student.is_active
                new_pwd = form.cleaned_data.get('new_password')
                if new_pwd:
                    user.set_password(new_pwd)
                user.save()
            messages.success(request, f'Student "{student.full_name}" updated.')
            return redirect('admin_student_profile', pk=student.pk)
    else:
        form = StudentEditForm(instance=student)
    return render(request, 'core/admin/student_form.html', {
        'active_menu': 'students',
        'form': form,
        'student': student,
        'is_edit': True,
    })


@admin_required
def student_profile(request, pk):
    student = get_object_or_404(Student.objects.select_related('user'), pk=pk)
    enrollments = student.enrollments.select_related('batch__course', 'batch__teacher__user').prefetch_related('payments')
    fee_summary = get_student_total_fee_summary(student)
    enrollment_rows = []
    for item in fee_summary['items']:
        enr = item['enrollment']
        ev = evaluate_student_course_results(student, enr.batch.course, published_only=True)
        enrollment_rows.append({
            'enrollment': enr,
            'fee': item,
            'attendance': get_student_batch_attendance(student, enr.batch),
            'has_results': ev is not None,
        })
    return render(request, 'core/admin/student_profile.html', {
        'active_menu': 'students',
        'student': student,
        'enrollments': enrollments,
        'enrollment_rows': enrollment_rows,
        'fee_summary': fee_summary,
    })


@admin_required
def student_delete(request, pk):
    student = get_object_or_404(Student.objects.select_related('user'), pk=pk)
    if request.method == 'POST':
        name = student.full_name
        student.user.delete()
        messages.success(request, f'Student "{name}" deleted.')
    return redirect('admin_students')


# --- Enrollment ---

@admin_required
def enrollment_list(request):
    if request.method == 'POST':
        form = EnrollmentForm(request.POST)
        if form.is_valid():
            enr = form.save()
            messages.success(request, f'{enr.student.full_name} enrolled in {enr.batch}.')
            return redirect('admin_enrollments')
    else:
        initial = {}
        student_id = request.GET.get('student')
        if student_id and student_id.isdigit():
            initial['student'] = int(student_id)
        form = EnrollmentForm(initial=initial)

    enrollments = Enrollment.objects.select_related('student__user', 'batch__course', 'batch__teacher__user')
    return render(request, 'core/admin/enrollments.html', {
        'active_menu': 'enrollments',
        'form': form,
        'enrollments': enrollments,
    })


@admin_required
def enrollment_delete(request, pk):
    enr = get_object_or_404(Enrollment, pk=pk)
    if request.method == 'POST':
        label = str(enr)
        enr.delete()
        messages.success(request, f'Enrollment "{label}" removed.')
    return redirect('admin_enrollments')
