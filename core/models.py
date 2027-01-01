from datetime import date
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Student(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='student')
    phone = models.CharField(max_length=15)
    guardian_name = models.CharField(max_length=100)
    guardian_phone = models.CharField(max_length=15)
    address = models.TextField(blank=True)
    photo = models.ImageField(upload_to='students/', blank=True, null=True)
    admission_date = models.DateField(default=date.today)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['user__first_name', 'user__username']

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    @property
    def full_name(self):
        return self.user.get_full_name() or self.user.username


class Teacher(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='teacher')
    phone = models.CharField(max_length=15)
    address = models.TextField(blank=True)
    photo = models.ImageField(upload_to='teachers/', blank=True, null=True)
    qualification = models.CharField(max_length=150)
    subject = models.CharField(max_length=100)
    joining_date = models.DateField(default=date.today)
    monthly_salary = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['user__first_name', 'user__username']

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    @property
    def full_name(self):
        return self.user.get_full_name() or self.user.username


class Course(models.Model):
    name = models.CharField(max_length=100)
    fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    duration = models.CharField(max_length=50, help_text='e.g. 1 year, 6 months')
    description = models.TextField(blank=True)
    min_attendance_percent = models.PositiveIntegerField(
        default=75,
        validators=[MinValueValidator(1), MaxValueValidator(99)],
        help_text='Minimum attendance percentage required (1 to 99)',
    )

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Batch(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='batches')
    teacher = models.ForeignKey(
        Teacher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='batches',
    )
    name = models.CharField(max_length=100)
    timing = models.CharField(max_length=100, help_text='e.g. 7:00 - 9:00 AM')
    start_date = models.DateField(default=date.today)

    class Meta:
        ordering = ['course__name', 'name']
        verbose_name_plural = 'Batches'

    def __str__(self):
        return f'{self.course.name} - {self.name}'


class Enrollment(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='enrollments')
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name='enrollments')
    joined_on = models.DateField(default=date.today)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['student', 'batch'], name='unique_student_batch'),
        ]
        ordering = ['-joined_on', 'student__user__first_name']

    def __str__(self):
        return f'{self.student} -> {self.batch}'


class Attendance(models.Model):
    STATUS_PRESENT = 'P'
    STATUS_ABSENT = 'A'
    STATUS_LATE = 'L'
    STATUS_CHOICES = [
        (STATUS_PRESENT, 'Present'),
        (STATUS_ABSENT, 'Absent'),
        (STATUS_LATE, 'Late (Half Day)'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendances')
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name='attendances')
    date = models.DateField(default=date.today)
    status = models.CharField(max_length=1, choices=STATUS_CHOICES, default=STATUS_PRESENT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['student', 'batch', 'date'], name='unique_student_batch_date'),
        ]
        ordering = ['-date', 'student__user__first_name']

    def __str__(self):
        return f'{self.student} | {self.batch} | {self.date} ({self.status})'


class TeacherAttendance(models.Model):
    STATUS_PRESENT = 'P'
    STATUS_ABSENT = 'A'
    STATUS_LATE = 'L'
    STATUS_CHOICES = [
        (STATUS_PRESENT, 'Present'),
        (STATUS_ABSENT, 'Absent'),
        (STATUS_LATE, 'Late (Half Day)'),
    ]

    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='attendances')
    date = models.DateField(default=date.today)
    status = models.CharField(max_length=1, choices=STATUS_CHOICES, default=STATUS_PRESENT)
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['teacher', 'date'], name='unique_teacher_date'),
        ]
        ordering = ['-date', 'teacher__user__first_name']

    def __str__(self):
        return f'{self.teacher} | {self.date} ({self.status})'


class FeePayment(models.Model):
    MODE_CASH = 'Cash'
    MODE_UPI = 'UPI'
    MODE_CHEQUE = 'Cheque'
    MODE_BANK = 'Bank Transfer'
    MODE_CHOICES = [
        (MODE_CASH, 'Cash'),
        (MODE_UPI, 'UPI'),
        (MODE_CHEQUE, 'Cheque'),
        (MODE_BANK, 'Bank Transfer'),
    ]

    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    paid_on = models.DateField(default=date.today)
    mode = models.CharField(max_length=20, choices=MODE_CHOICES, default=MODE_CASH)

    class Meta:
        ordering = ['-paid_on', '-id']

    def __str__(self):
        return f'Receipt #{self.id:04d} - {self.enrollment.student} (Rs {self.amount})'


class SalaryPayment(models.Model):
    MODE_BANK = 'Bank Transfer'
    MODE_CASH = 'Cash'
    MODE_UPI = 'UPI'
    MODE_CHEQUE = 'Cheque'
    MODE_CHOICES = [
        (MODE_BANK, 'Bank Transfer'),
        (MODE_CASH, 'Cash'),
        (MODE_UPI, 'UPI'),
        (MODE_CHEQUE, 'Cheque'),
    ]

    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='salary_payments')
    for_month = models.DateField(help_text='First day of the salary month')
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    paid_on = models.DateField(default=date.today)
    mode = models.CharField(max_length=20, choices=MODE_CHOICES, default=MODE_BANK)

    class Meta:
        ordering = ['-for_month', '-paid_on', '-id']

    def __str__(self):
        return f'Slip #{self.id:04d} - {self.teacher} ({self.for_month:%b %Y})'


class Notice(models.Model):
    title = models.CharField(max_length=200)
    message = models.TextField()
    batch = models.ForeignKey(
        Batch,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='notices',
    )
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='notices')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        target = self.batch.name if self.batch else 'All'
        return f'{self.title} ({target})'


class Resource(models.Model):
    KIND_EBOOK = 'EBOOK'
    KIND_PAPER = 'PAPER'
    KIND_CHOICES = [
        (KIND_EBOOK, 'E-Book'),
        (KIND_PAPER, 'Practice Paper'),
    ]

    title = models.CharField(max_length=200)
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default=KIND_EBOOK)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='resources')
    file = models.FileField(upload_to='resources/')
    answer_key = models.FileField(upload_to='resources/answer_keys/', blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f'{self.title} ({self.get_kind_display()})'


class Exam(models.Model):
    TYPE_UNIT = 'Unit Test'
    TYPE_MID = 'Mid Term'
    TYPE_FINAL = 'Final Exam'
    TYPE_WEEKLY = 'Weekly Test'
    TYPE_CHOICES = [
        (TYPE_UNIT, 'Unit Test'),
        (TYPE_MID, 'Mid Term'),
        (TYPE_FINAL, 'Final Exam'),
        (TYPE_WEEKLY, 'Weekly Test'),
    ]

    name = models.CharField(max_length=150)
    exam_type = models.CharField(max_length=50, choices=TYPE_CHOICES, default=TYPE_UNIT)
    subject = models.CharField(max_length=100)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='exams')
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name='exams')
    date = models.DateField(default=date.today)
    total_marks = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    passing_marks = models.PositiveIntegerField(validators=[MinValueValidator(0)])
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ['-date', 'name']

    def __str__(self):
        return f'{self.name} | {self.subject} ({self.batch})'


class Result(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='results')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='results')
    marks_obtained = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    is_absent = models.BooleanField(default=False)
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['exam', 'student'], name='unique_exam_student'),
        ]
        ordering = ['student__user__first_name']

    def __str__(self):
        if self.is_absent:
            return f'{self.student} - {self.exam}: AB'
        return f'{self.student} - {self.exam}: {self.marks_obtained}'
