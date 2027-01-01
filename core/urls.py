from django.urls import path
from core.views import (
    admin_core_views,
    admin_daily_views,
    auth_views,
    dashboard_notice_views,
    exam_views,
    material_views,
    student_views,
    teacher_views,
)

urlpatterns = [
    # Auth
    path('', auth_views.home_view, name='home'),
    path('login/', auth_views.login_view, name='login'),
    path('logout/', auth_views.logout_view, name='logout'),

    # Admin Panel - Dashboard
    path('admin-panel/dashboard/', dashboard_notice_views.admin_dashboard, name='admin_dashboard'),

    # Admin Panel - Students
    path('admin-panel/students/', admin_core_views.student_list, name='admin_students'),
    path('admin-panel/students/add/', admin_core_views.student_create, name='admin_student_add'),
    path('admin-panel/students/<int:pk>/', admin_core_views.student_profile, name='admin_student_profile'),
    path('admin-panel/students/<int:pk>/edit/', admin_core_views.student_edit, name='admin_student_edit'),
    path('admin-panel/students/<int:pk>/delete/', admin_core_views.student_delete, name='admin_student_delete'),

    # Admin Panel - Teachers
    path('admin-panel/teachers/', admin_core_views.teacher_list, name='admin_teachers'),
    path('admin-panel/teachers/add/', admin_core_views.teacher_create, name='admin_teacher_add'),
    path('admin-panel/teachers/<int:pk>/', admin_core_views.teacher_profile, name='admin_teacher_profile'),
    path('admin-panel/teachers/<int:pk>/edit/', admin_core_views.teacher_edit, name='admin_teacher_edit'),

    # Admin Panel - Courses & Batches
    path('admin-panel/courses/', admin_core_views.course_list, name='admin_courses'),
    path('admin-panel/courses/<int:pk>/edit/', admin_core_views.course_edit, name='admin_course_edit'),
    path('admin-panel/courses/<int:pk>/delete/', admin_core_views.course_delete, name='admin_course_delete'),

    path('admin-panel/batches/', admin_core_views.batch_list, name='admin_batches'),
    path('admin-panel/batches/add/', admin_core_views.batch_create, name='admin_batch_add'),
    path('admin-panel/batches/<int:pk>/edit/', admin_core_views.batch_edit, name='admin_batch_edit'),
    path('admin-panel/batches/<int:pk>/delete/', admin_core_views.batch_delete, name='admin_batch_delete'),

    # Admin Panel - Enrollment
    path('admin-panel/enrollments/', admin_core_views.enrollment_list, name='admin_enrollments'),
    path('admin-panel/enrollments/<int:pk>/delete/', admin_core_views.enrollment_delete, name='admin_enrollment_delete'),

    # Admin Panel - Attendance, Fees & Salary
    path('admin-panel/attendance/', admin_daily_views.student_attendance_view, name='admin_student_attendance'),
    path('admin-panel/teacher-attendance/', admin_daily_views.teacher_attendance_view, name='admin_teacher_attendance'),
    path('admin-panel/fees/', admin_daily_views.fees_view, name='admin_fees'),
    path('admin-panel/fees/add/', admin_daily_views.fee_payment_add, name='admin_fee_add'),
    path('admin-panel/fees/receipt/<int:pk>/', admin_daily_views.fee_receipt_view, name='admin_fee_receipt'),
    path('admin-panel/fees/receipt/<int:pk>/pdf/', exam_views.admin_fee_receipt_pdf_view, name='admin_fee_receipt_pdf'),
    path('admin-panel/salary/', admin_daily_views.salary_view, name='admin_salary'),
    path('admin-panel/salary/pay/', admin_daily_views.salary_pay_view, name='admin_salary_pay'),
    path('admin-panel/salary/slip/<int:pk>/', admin_daily_views.salary_slip_view, name='admin_salary_slip'),
    path('admin-panel/salary/slip/<int:pk>/pdf/', exam_views.admin_salary_slip_pdf_view, name='admin_salary_slip_pdf'),
    path('admin-panel/exams/', exam_views.admin_exams_view, name='admin_exams'),
    path('admin-panel/exams/<int:pk>/marks/', exam_views.admin_exam_marks_view, name='admin_exam_marks'),
    path('admin-panel/exams/<int:pk>/toggle-publish/', exam_views.admin_exam_toggle_publish_view, name='admin_exam_toggle_publish'),
    path('admin-panel/exams/<int:pk>/delete/', exam_views.admin_exam_delete_view, name='admin_exam_delete'),
    path('admin-panel/students/<int:student_pk>/report-card/<int:course_pk>/pdf/', exam_views.admin_report_card_pdf_view, name='admin_report_card_pdf'),
    path('admin-panel/materials/', material_views.admin_materials_view, name='admin_materials'),
    path('admin-panel/materials/<int:pk>/delete/', material_views.admin_material_delete_view, name='admin_material_delete'),
    path('admin-panel/notices/', dashboard_notice_views.admin_notices_view, name='admin_notices'),
    path('admin-panel/notices/<int:pk>/delete/', dashboard_notice_views.admin_notice_delete_view, name='admin_notice_delete'),
    path('admin-panel/reports/', dashboard_notice_views.admin_reports_view, name='admin_reports'),

    # Teacher Panel
    path('teacher/dashboard/', dashboard_notice_views.teacher_dashboard, name='teacher_dashboard'),
    path('teacher/profile/', teacher_views.teacher_profile_view, name='teacher_profile'),
    path('teacher/batches/', teacher_views.teacher_batches_view, name='teacher_batches'),
    path('teacher/batches/<int:pk>/students/', teacher_views.teacher_batch_students_view, name='teacher_batch_students'),
    path('teacher/attendance/', teacher_views.teacher_mark_attendance_view, name='teacher_attendance'),
    path('teacher/my-attendance/', teacher_views.teacher_my_attendance_view, name='teacher_my_attendance'),
    path('teacher/my-salary/', teacher_views.teacher_my_salary_view, name='teacher_my_salary'),
    path('teacher/notices/', dashboard_notice_views.teacher_notices_view, name='teacher_notices'),

    # Student Portal
    path('student/dashboard/', dashboard_notice_views.student_dashboard, name='student_dashboard'),
    path('student/courses/', student_views.student_courses_view, name='student_courses'),
    path('student/attendance/', student_views.student_attendance_view, name='student_attendance'),
    path('student/fees/', student_views.student_fees_view, name='student_fees'),
    path('student/fees/receipt/<int:pk>/', student_views.student_fee_receipt_view, name='student_fee_receipt'),
    path('student/fees/receipt/<int:pk>/pdf/', exam_views.student_fee_receipt_pdf_view, name='student_fee_receipt_pdf'),
    path('student/results/', exam_views.student_results_view, name='student_results'),
    path('student/results/<int:course_pk>/report-card/pdf/', exam_views.student_report_card_pdf_view, name='student_report_card_pdf'),
    path('student/ebooks/', material_views.student_ebooks_view, name='student_ebooks'),
    path('student/practice-papers/', material_views.student_practice_papers_view, name='student_practice_papers'),
    path('student/notices/', dashboard_notice_views.student_notices_view, name='student_notices'),
    path('student/materials/<int:pk>/read/', material_views.student_material_read_view, name='student_material_read'),
    path('student/materials/<int:pk>/file/', material_views.student_material_file_view, name='student_material_file'),
    path('student/profile/', student_views.student_profile_view, name='student_profile'),
]
