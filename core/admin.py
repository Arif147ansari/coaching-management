from django.contrib import admin
from .models import (
    Attendance,
    Batch,
    Course,
    Enrollment,
    Exam,
    FeePayment,
    Notice,
    Resource,
    Result,
    SalaryPayment,
    Student,
    Teacher,
    TeacherAttendance,
)


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'phone', 'guardian_name', 'admission_date', 'is_active')
    list_filter = ('is_active', 'admission_date')
    search_fields = ('user__first_name', 'user__last_name', 'user__username', 'phone')


@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'subject', 'phone', 'monthly_salary', 'joining_date', 'is_active')
    list_filter = ('is_active', 'subject')
    search_fields = ('user__first_name', 'user__last_name', 'user__username', 'subject')


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('name', 'fee', 'duration', 'min_attendance_percent')


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ('name', 'course', 'teacher', 'timing', 'start_date')
    list_filter = ('course', 'teacher')


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ('student', 'batch', 'joined_on')
    list_filter = ('batch',)


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('student', 'batch', 'date', 'status')
    list_filter = ('batch', 'date', 'status')


@admin.register(TeacherAttendance)
class TeacherAttendanceAdmin(admin.ModelAdmin):
    list_display = ('teacher', 'date', 'status', 'remarks')
    list_filter = ('date', 'status')


@admin.register(FeePayment)
class FeePaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'enrollment', 'amount', 'paid_on', 'mode')
    list_filter = ('mode', 'paid_on')


@admin.register(SalaryPayment)
class SalaryPaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'teacher', 'for_month', 'amount', 'paid_on', 'mode')
    list_filter = ('for_month', 'mode')


@admin.register(Notice)
class NoticeAdmin(admin.ModelAdmin):
    list_display = ('title', 'batch', 'created_by', 'created_at')
    list_filter = ('batch', 'created_at')


@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'kind', 'course', 'uploaded_at')
    list_filter = ('kind', 'course')


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ('name', 'exam_type', 'subject', 'batch', 'date', 'total_marks', 'passing_marks', 'is_published')
    list_filter = ('course', 'batch', 'is_published')


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ('exam', 'student', 'marks_obtained', 'is_absent')
    list_filter = ('exam', 'is_absent')
