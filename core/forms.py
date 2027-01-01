from datetime import date
from django import forms
from django.contrib.auth.models import User
from core.calculations import get_enrollment_fee_summary, month_start
from .models import Batch, Course, Enrollment, Exam, FeePayment, Notice, Resource, SalaryPayment, Student, Teacher


def split_full_name(full_name):
    parts = full_name.strip().split(None, 1)
    first_name = parts[0] if parts else ''
    last_name = parts[1] if len(parts) > 1 else ''
    return first_name, last_name


class BootstrapFormMixin:
    def _apply_bootstrap(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault('class', 'form-check-input')
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault('class', 'form-select')
            else:
                widget.attrs.setdefault('class', 'form-control')


class CourseForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ['name', 'fee', 'duration', 'min_attendance_percent', 'description']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Optional course details'}),
            'duration': forms.TextInput(attrs={'placeholder': 'e.g. 1 year'}),
        }
        labels = {
            'fee': 'Fee (fixed, Rs)',
            'min_attendance_percent': 'Min attendance %',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()


class BatchForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Batch
        fields = ['course', 'teacher', 'name', 'timing', 'start_date']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'timing': forms.TextInput(attrs={'placeholder': 'e.g. 7:00 - 9:00 AM'}),
            'name': forms.TextInput(attrs={'placeholder': 'e.g. Morning'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['teacher'].queryset = Teacher.objects.filter(is_active=True)
        self.fields['teacher'].required = False
        self._apply_bootstrap()


class StudentCreateForm(BootstrapFormMixin, forms.Form):
    full_name = forms.CharField(max_length=150, label='Full name')
    phone = forms.CharField(max_length=15, label='Phone')
    guardian_name = forms.CharField(max_length=100, label='Guardian name')
    guardian_phone = forms.CharField(max_length=15, label='Guardian phone')
    address = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 2}), label='Address')
    photo = forms.ImageField(required=False, label='Photo')
    admission_date = forms.DateField(initial=date.today, widget=forms.DateInput(attrs={'type': 'date'}))
    batch = forms.ModelChoiceField(queryset=Batch.objects.select_related('course').all(), label='Course / Batch')
    username = forms.CharField(max_length=150, label='Username')
    password = forms.CharField(widget=forms.PasswordInput(), min_length=4, label='Password')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('This username is already taken. Choose another.')
        return username


class StudentEditForm(BootstrapFormMixin, forms.ModelForm):
    full_name = forms.CharField(max_length=150, label='Full name')
    new_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={'placeholder': 'Leave blank to keep existing password'}),
        min_length=4,
        label='Reset password (optional)',
    )

    class Meta:
        model = Student
        fields = ['phone', 'guardian_name', 'guardian_phone', 'address', 'photo', 'admission_date', 'is_active']
        widgets = {
            'address': forms.Textarea(attrs={'rows': 2}),
            'admission_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields['full_name'].initial = self.instance.full_name
        self._apply_bootstrap()


class TeacherCreateForm(BootstrapFormMixin, forms.Form):
    full_name = forms.CharField(max_length=150, label='Full name')
    phone = forms.CharField(max_length=15, label='Phone')
    qualification = forms.CharField(max_length=150, label='Qualification', widget=forms.TextInput(attrs={'placeholder': 'e.g. M.Sc., B.Ed.'}))
    subject = forms.CharField(max_length=100, label='Subject')
    joining_date = forms.DateField(initial=date.today, widget=forms.DateInput(attrs={'type': 'date'}))
    monthly_salary = forms.DecimalField(max_digits=10, decimal_places=2, min_value=0, label='Monthly salary (Rs)')
    address = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 2}), label='Address')
    photo = forms.ImageField(required=False, label='Photo')
    username = forms.CharField(max_length=150, label='Username')
    password = forms.CharField(widget=forms.PasswordInput(), min_length=4, label='Password')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('This username is already taken. Choose another.')
        return username


class TeacherEditForm(BootstrapFormMixin, forms.ModelForm):
    full_name = forms.CharField(max_length=150, label='Full name')
    new_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={'placeholder': 'Leave blank to keep existing password'}),
        min_length=4,
        label='Reset password (optional)',
    )

    class Meta:
        model = Teacher
        fields = ['phone', 'qualification', 'subject', 'joining_date', 'monthly_salary', 'address', 'photo', 'is_active']
        widgets = {
            'address': forms.Textarea(attrs={'rows': 2}),
            'joining_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields['full_name'].initial = self.instance.full_name
        self._apply_bootstrap()


class EnrollmentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ['student', 'batch', 'joined_on']
        widgets = {
            'joined_on': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['student'].queryset = Student.objects.filter(is_active=True).select_related('user')
        self.fields['batch'].queryset = Batch.objects.select_related('course').all()
        self._apply_bootstrap()

    def clean(self):
        cleaned = super().clean()
        student = cleaned.get('student')
        batch = cleaned.get('batch')
        if student and batch and Enrollment.objects.filter(student=student, batch=batch).exists():
            raise forms.ValidationError(f'{student.full_name} is already enrolled in {batch}.')
        return cleaned


class FeePaymentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = FeePayment
        fields = ['enrollment', 'amount', 'paid_on', 'mode']
        widgets = {
            'paid_on': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['enrollment'].queryset = Enrollment.objects.select_related('student__user', 'batch__course')
        self._apply_bootstrap()

    def clean(self):
        cleaned = super().clean()
        enrollment = cleaned.get('enrollment')
        amount = cleaned.get('amount')
        if enrollment and amount:
            summary = get_enrollment_fee_summary(enrollment)
            if summary['due'] <= 0:
                raise forms.ValidationError('This enrollment fee is already fully paid.')
            if amount > summary['due']:
                raise forms.ValidationError(f'Payment exceeds balance due (Rs {summary["due"]:.2f}).')
        return cleaned


class SalaryPaymentForm(BootstrapFormMixin, forms.ModelForm):
    month_str = forms.CharField(
        label='For Month',
        widget=forms.TextInput(attrs={'type': 'month'}),
    )

    class Meta:
        model = SalaryPayment
        fields = ['teacher', 'amount', 'paid_on', 'mode']
        widgets = {
            'paid_on': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['teacher'].queryset = Teacher.objects.filter(is_active=True).select_related('user')
        if not self.initial.get('month_str'):
            self.initial['month_str'] = date.today().strftime('%Y-%m')
        self._apply_bootstrap()

    def clean_month_str(self):
        val = self.cleaned_data['month_str'].strip()
        try:
            year_s, month_s = val.split('-')
            return date(int(year_s), int(month_s), 1)
        except (ValueError, TypeError):
            raise forms.ValidationError('Select a valid month (YYYY-MM).')

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.for_month = month_start(self.cleaned_data['month_str'])
        if commit:
            instance.save()
        return instance


def _validate_pdf_file(uploaded_file):
    if uploaded_file and not uploaded_file.name.lower().endswith('.pdf'):
        raise forms.ValidationError('Only PDF files (.pdf) are allowed.')
    return uploaded_file


class ResourceForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Resource
        fields = ['kind', 'title', 'course', 'file', 'answer_key']
        widgets = {
            'kind': forms.RadioSelect(),
            'title': forms.TextInput(attrs={'placeholder': 'e.g. Maths Practice Set 1'}),
        }
        labels = {
            'kind': 'Type',
            'file': 'PDF file',
            'answer_key': 'Answer key (optional)',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()
        self.fields['kind'].widget.attrs.pop('class', None)

    def clean_file(self):
        return _validate_pdf_file(self.cleaned_data.get('file'))

    def clean_answer_key(self):
        return _validate_pdf_file(self.cleaned_data.get('answer_key'))


class ExamForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Exam
        fields = ['name', 'exam_type', 'subject', 'batch', 'date', 'total_marks', 'passing_marks']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'name': forms.TextInput(attrs={'placeholder': 'e.g. Unit Test 1'}),
            'subject': forms.TextInput(attrs={'placeholder': 'e.g. Maths'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['batch'].queryset = Batch.objects.select_related('course').all()
        self._apply_bootstrap()

    def clean(self):
        cleaned = super().clean()
        total = cleaned.get('total_marks')
        passing = cleaned.get('passing_marks')
        if total is not None and passing is not None and passing > total:
            raise forms.ValidationError('Passing marks cannot exceed total marks.')
        return cleaned

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.course = instance.batch.course
        if commit:
            instance.save()
        return instance


class NoticeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Notice
        fields = ['title', 'message', 'batch']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'e.g. Holiday tomorrow'}),
            'message': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Write announcement details...'}),
        }
        labels = {
            'batch': 'Send to',
        }

    def __init__(self, *args, teacher=None, **kwargs):
        super().__init__(*args, **kwargs)
        if teacher is not None:
            self.fields['batch'].queryset = teacher.batches.select_related('course').all()
            self.fields['batch'].empty_label = None
            self.fields['batch'].required = True
        else:
            self.fields['batch'].queryset = Batch.objects.select_related('course').all()
            self.fields['batch'].empty_label = 'For: All students'
            self.fields['batch'].required = False
        self._apply_bootstrap()
