from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from core.decorators import admin_required, student_required
from core.forms import ResourceForm
from core.models import Course, Resource


@admin_required
def admin_materials_view(request):
    if request.method == 'POST':
        form = ResourceForm(request.POST, request.FILES)
        if form.is_valid():
            resource = form.save()
            messages.success(request, f'Uploaded "{resource.title}" ({resource.get_kind_display()}).')
            return redirect('admin_materials')
    else:
        form = ResourceForm()

    materials = Resource.objects.select_related('course').all()
    return render(request, 'core/admin/materials.html', {
        'active_menu': 'materials',
        'form': form,
        'materials': materials,
    })


@admin_required
def admin_material_delete_view(request, pk):
    resource = get_object_or_404(Resource, pk=pk)
    if request.method == 'POST':
        title = resource.title
        if resource.file:
            resource.file.delete(save=False)
        if resource.answer_key:
            resource.answer_key.delete(save=False)
        resource.delete()
        messages.success(request, f'Deleted "{title}".')
    return redirect('admin_materials')


def _student_materials_list(request, kind):
    student = request.user.student
    enrolled_course_ids = list(
        student.enrollments.values_list('batch__course_id', flat=True).distinct()
    )
    enrolled_courses = Course.objects.filter(pk__in=enrolled_course_ids)

    resources = Resource.objects.filter(kind=kind, course_id__in=enrolled_course_ids).select_related('course')

    course_id = request.GET.get('course', '').strip()
    q = request.GET.get('q', '').strip()
    if course_id.isdigit() and int(course_id) in enrolled_course_ids:
        resources = resources.filter(course_id=int(course_id))
    if q:
        resources = resources.filter(title__icontains=q)

    is_paper = kind == Resource.KIND_PAPER
    return render(request, 'core/student/materials.html', {
        'active_menu': 'practice_papers' if is_paper else 'ebooks',
        'page_title': 'Practice Papers' if is_paper else 'E-Books',
        'kind': kind,
        'is_paper': is_paper,
        'resources': resources,
        'enrolled_courses': enrolled_courses,
        'selected_course': course_id,
        'q': q,
    })


@student_required
def student_ebooks_view(request):
    return _student_materials_list(request, Resource.KIND_EBOOK)


@student_required
def student_practice_papers_view(request):
    return _student_materials_list(request, Resource.KIND_PAPER)


def _get_student_enrolled_resource(student, pk):
    enrolled_course_ids = student.enrollments.values_list('batch__course_id', flat=True).distinct()
    return get_object_or_404(Resource.objects.select_related('course'), pk=pk, course_id__in=enrolled_course_ids)


@student_required
def student_material_read_view(request, pk):
    resource = _get_student_enrolled_resource(request.user.student, pk)
    target = request.GET.get('target', 'main')
    if target == 'answer' and not resource.answer_key:
        raise Http404('Answer key not available.')
    is_paper = resource.kind == Resource.KIND_PAPER
    return render(request, 'core/student/material_read.html', {
        'active_menu': 'practice_papers' if is_paper else 'ebooks',
        'resource': resource,
        'target': target,
    })


@student_required
def student_material_file_view(request, pk):
    resource = _get_student_enrolled_resource(request.user.student, pk)
    target = request.GET.get('target', 'main')
    download = request.GET.get('download') == '1'

    file_field = resource.answer_key if target == 'answer' else resource.file
    if not file_field:
        raise Http404('Requested file not found.')

    return FileResponse(
        file_field.open('rb'),
        as_attachment=download,
        filename=file_field.name.split('/')[-1],
        content_type='application/pdf',
    )
