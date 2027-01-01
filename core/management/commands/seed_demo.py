from datetime import date, timedelta
from decimal import Decimal
import io
from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from reportlab.pdfgen import canvas
from core.models import (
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


def _make_sample_pdf(title_text, body_text):
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.setFont('Helvetica-Bold', 18)
    c.drawString(72, 760, title_text)
    c.setFont('Helvetica', 12)
    c.drawString(72, 730, body_text)
    c.save()
    buf.seek(0)
    return buf.read()


class Command(BaseCommand):
    help = 'Seed demo data matching the Coaching Management System specification (30 students, 8 teachers, 3 courses).'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Clear existing demo data (keeps superusers) before seeding.')

    @transaction.atomic
    def handle(self, *args, **options):
        if options['reset']:
            Result.objects.all().delete()
            Exam.objects.all().delete()
            Resource.objects.all().delete()
            Notice.objects.all().delete()
            SalaryPayment.objects.all().delete()
            FeePayment.objects.all().delete()
            TeacherAttendance.objects.all().delete()
            Attendance.objects.all().delete()
            Enrollment.objects.all().delete()
            Batch.objects.all().delete()
            Course.objects.all().delete()
            Student.objects.all().delete()
            Teacher.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()
            self.stdout.write('Cleared non-superuser data.')

        if Course.objects.exists() and not options['reset']:
            self.stdout.write(self.style.WARNING('Courses already exist. Use --reset to re-seed fresh demo data.'))
            return

        today = date.today()

        # 1. Admin fallback if none exists
        if not User.objects.filter(is_superuser=True).exists():
            User.objects.create_superuser('admin', 'admin@example.com', 'admin1234', first_name='Arif')

        # 2. 3 Courses
        c10 = Course.objects.create(name='Class 10', fee=Decimal('12000.00'), duration='1 year', min_attendance_percent=75)
        cj = Course.objects.create(name='JEE Foundation', fee=Decimal('30000.00'), duration='1 year', min_attendance_percent=75)
        ce = Course.objects.create(name='Spoken English', fee=Decimal('5000.00'), duration='6 months', min_attendance_percent=75)

        # 3. 8 Teachers
        teacher_specs = [
            ('sharma', 'Mr. Sharma', 'Maths', 'M.Sc., B.Ed.', '9811100001', '25000.00', date(today.year, max(1, today.month - 2), 1)),
            ('gupta', 'Ms. Gupta', 'English', 'M.A., B.Ed.', '9811100002', '22000.00', date(today.year, max(1, today.month - 2), 1)),
            ('khan', 'Mr. Khan', 'Science', 'M.Sc. Chemistry', '9811100003', '25000.00', date(today.year, max(1, today.month - 1), 1)),
            ('rao', 'Ms. Rao', 'Physics', 'M.Sc. Physics', '9811100004', '20000.00', date(today.year, max(1, today.month - 2), 1)),
            ('patel', 'Mr. Patel', 'Maths', 'B.Tech', '9811100005', '24000.00', date(today.year, max(1, today.month - 1), 1)),
            ('verma', 'Ms. Verma', 'Biology', 'M.Sc.', '9811100006', '21000.00', date(today.year, today.month, 1)),
            ('joshi', 'Mr. Joshi', 'Chemistry', 'M.Sc.', '9811100007', '23000.00', date(today.year, today.month, 1)),
            ('nair', 'Ms. Nair', 'Communication', 'M.A. English', '9811100008', '19000.00', date(today.year, today.month, 1)),
        ]
        teachers = []
        for uname, fname, subj, qual, phone, sal, jdate in teacher_specs:
            first, last = fname.split(' ', 1)
            u = User.objects.create_user(uname, password='pass1234', first_name=first, last_name=last)
            t = Teacher.objects.create(
                user=u, phone=phone, qualification=qual, subject=subj,
                joining_date=jdate, monthly_salary=Decimal(sal), address='Knowledge Park',
            )
            teachers.append(t)

        # 4. 6 Batches
        b_c10_m = Batch.objects.create(course=c10, teacher=teachers[0], name='Morning', timing='7:00 - 9:00 AM')
        b_c10_e = Batch.objects.create(course=c10, teacher=teachers[0], name='Evening', timing='5:00 - 7:00 PM')
        b_jee_w = Batch.objects.create(course=cj, teacher=teachers[3], name='Weekend', timing='Sat 10:00 - 1:00 PM')
        b_jee_m = Batch.objects.create(course=cj, teacher=teachers[2], name='Morning', timing='8:00 - 10:30 AM')
        b_eng_e = Batch.objects.create(course=ce, teacher=teachers[1], name='Evening', timing='6:00 - 7:00 PM')
        b_eng_a = Batch.objects.create(course=ce, teacher=teachers[7], name='Afternoon', timing='3:00 - 4:00 PM')
        batches = [b_c10_m, b_c10_e, b_jee_w, b_jee_m, b_eng_e, b_eng_a]

        # 5. 30 Students + Enrollments + FeePayments
        named_students = [
            ('rohit', 'Rohit Sharma', 'Mr. Sharma', b_c10_m, Decimal('8000')),
            ('sneha', 'Sneha Rao', 'Mrs. Rao', b_jee_w, Decimal('30000')),
            ('aman', 'Aman Verma', 'Mr. Verma', b_c10_m, Decimal('2000')),
            ('pooja', 'Pooja Singh', 'Mr. Singh', b_eng_e, Decimal('5000')),
        ]
        extra_names = [
            'Aarav Mehta', 'Ananya Gupta', 'Kabir Nair', 'Diya Kapoor', 'Rohan Das',
            'Isha Patel', 'Vikram Joshi', 'Neha Kulkarni', 'Arjun Reddy', 'Meera Iyer',
            'Siddharth Jain', 'Priya Malhotra', 'Karan Bansal', 'Riya Tiwari', 'Aditya Roy',
            'Tanya Saxena', 'Nikhil Chauhan', 'Kavya Menon', 'Harsh Agarwal', 'Shreya Bose',
            'Varun Khanna', 'Simran Kaur', 'Pranav Mishra', 'Aditi Deshmukh', 'Yash Sharma',
            'Nandini Bhatt',
        ]
        students = []
        enrollments = []

        for idx, (uname, fname, gname, batch, paid_amt) in enumerate(named_students, start=1):
            first, last = fname.split(' ', 1)
            u = User.objects.create_user(uname, password='pass1234', first_name=first, last_name=last)
            s = Student.objects.create(
                user=u, phone=f'98000000{idx:02d}', guardian_name=gname,
                guardian_phone=f'97000000{idx:02d}', address='New Delhi',
                admission_date=today - timedelta(days=90),
            )
            enr = Enrollment.objects.create(student=s, batch=batch, joined_on=today - timedelta(days=90))
            students.append(s)
            enrollments.append(enr)
            if paid_amt > 0:
                FeePayment.objects.create(enrollment=enr, amount=paid_amt // 2, paid_on=today - timedelta(days=60), mode='Cash')
                FeePayment.objects.create(enrollment=enr, amount=paid_amt - (paid_amt // 2), paid_on=today - timedelta(days=15), mode='UPI')

        # Rohit also enrolled in Spoken English (Screen S2!)
        enr_rohit_eng = Enrollment.objects.create(student=students[0], batch=b_eng_e, joined_on=today - timedelta(days=60))
        FeePayment.objects.create(enrollment=enr_rohit_eng, amount=Decimal('5000'), paid_on=today - timedelta(days=45), mode='UPI')

        for offset, fname in enumerate(extra_names, start=5):
            first, last = fname.split(' ', 1)
            u = User.objects.create_user(f'student{offset}', password='pass1234', first_name=first, last_name=last)
            batch = batches[offset % len(batches)]
            s = Student.objects.create(
                user=u, phone=f'98000000{offset:02d}', guardian_name=f'Mr. {last}',
                guardian_phone=f'97000000{offset:02d}', address='New Delhi',
                admission_date=today - timedelta(days=75),
            )
            enr = Enrollment.objects.create(student=s, batch=batch, joined_on=today - timedelta(days=75))
            students.append(s)
            enrollments.append(enr)
            course_fee = batch.course.fee
            if offset % 3 == 0:
                FeePayment.objects.create(enrollment=enr, amount=course_fee, paid_on=today - timedelta(days=35), mode='UPI')
            elif offset % 3 == 1:
                FeePayment.objects.create(enrollment=enr, amount=course_fee / 2, paid_on=today - timedelta(days=5), mode='Cash')

        # 6. Teacher Attendance & Salary Payments across months
        for i in range(1, 22):
            d = today - timedelta(days=i)
            for idx, t in enumerate(teachers):
                st = 'P' if (i + idx) % 9 != 0 else ('L' if (i + idx) % 2 == 0 else 'A')
                TeacherAttendance.objects.create(teacher=t, date=d, status=st)

        cur_month = date(today.year, today.month, 1)
        prev_month = date(today.year - 1, 12, 1) if today.month == 1 else date(today.year, today.month - 1, 1)
        SalaryPayment.objects.create(teacher=teachers[0], for_month=prev_month, amount=teachers[0].monthly_salary, paid_on=prev_month + timedelta(days=28), mode='Bank Transfer')
        SalaryPayment.objects.create(teacher=teachers[0], for_month=cur_month, amount=Decimal('15000.00'), paid_on=today - timedelta(days=3), mode='Bank Transfer')
        SalaryPayment.objects.create(teacher=teachers[1], for_month=cur_month, amount=teachers[1].monthly_salary, paid_on=today - timedelta(days=2), mode='Bank Transfer')
        SalaryPayment.objects.create(teacher=teachers[3], for_month=cur_month, amount=teachers[3].monthly_salary, paid_on=today - timedelta(days=2), mode='UPI')

        # 7. Student Attendance (give Rohit 60% in Class 10 Morning -> 30 days needed!)
        for idx in range(50):
            d = today - timedelta(days=idx + 1)
            if idx < 28:
                rohit_st = 'P'
            elif idx < 32:
                rohit_st = 'L'
            else:
                rohit_st = 'A'
            Attendance.objects.create(student=students[0], batch=b_c10_m, date=d, status=rohit_st)

        for idx in range(20):
            d = today - timedelta(days=idx + 1)
            Attendance.objects.create(student=students[0], batch=b_eng_e, date=d, status='P' if idx < 19 else 'A')
            for enr in enrollments[1:12]:
                st = 'P' if (idx + enr.student_id) % 5 != 0 else 'A'
                Attendance.objects.get_or_create(student=enr.student, batch=enr.batch, date=d, defaults={'status': st})

        # 8. Exams & Results (Published + Draft)
        ex_maths = Exam.objects.create(name='Unit Test 1', exam_type='Unit Test', subject='Maths', course=c10, batch=b_c10_m, date=today - timedelta(days=10), total_marks=100, passing_marks=35, is_published=True)
        ex_sci = Exam.objects.create(name='Unit Test 1', exam_type='Unit Test', subject='Science', course=c10, batch=b_c10_m, date=today - timedelta(days=8), total_marks=100, passing_marks=35, is_published=True)
        ex_eng = Exam.objects.create(name='Mid Term', exam_type='Mid Term', subject='Speaking', course=ce, batch=b_eng_e, date=today - timedelta(days=5), total_marks=50, passing_marks=18, is_published=True)
        Exam.objects.create(name='Unit Test 2', exam_type='Unit Test', subject='Maths', course=c10, batch=b_c10_m, date=today - timedelta(days=1), total_marks=100, passing_marks=35, is_published=False)

        Result.objects.create(exam=ex_maths, student=students[0], marks_obtained=Decimal('78'), remarks='Good progress')
        Result.objects.create(exam=ex_sci, student=students[0], marks_obtained=Decimal('91'), remarks='Excellent')
        Result.objects.create(exam=ex_eng, student=students[0], marks_obtained=Decimal('44'))
        Result.objects.create(exam=ex_maths, student=students[2], is_absent=True)
        Result.objects.create(exam=ex_sci, student=students[2], marks_obtained=Decimal('84'))

        # 9. Study Material PDFs
        r1 = Resource(title='Algebra Notes', kind=Resource.KIND_EBOOK, course=c10)
        r1.file.save('algebra_notes.pdf', ContentFile(_make_sample_pdf('Algebra Notes', 'Class 10 Study Material')), save=True)
        r2 = Resource(title='Maths Practice Set 1', kind=Resource.KIND_PAPER, course=c10)
        r2.file.save('maths_set_1.pdf', ContentFile(_make_sample_pdf('Maths Practice Set 1', 'Sample questions for Class 10')), save=False)
        r2.answer_key.save('maths_set_1_key.pdf', ContentFile(_make_sample_pdf('Maths Set 1 - Answer Key', '1. A  2. C  3. B')), save=True)
        r3 = Resource(title='Physics Numericals', kind=Resource.KIND_EBOOK, course=cj)
        r3.file.save('physics_numericals.pdf', ContentFile(_make_sample_pdf('Physics Numericals', 'JEE Foundation E-Book')), save=True)

        # 10. Notices
        admin_u = User.objects.filter(is_superuser=True).first()
        Notice.objects.create(title='Holiday tomorrow', message='Institute will remain closed tomorrow on account of public holiday.', batch=None, created_by=admin_u)
        Notice.objects.create(title='Unit Test on Monday', message='Please revise chapters 1 to 4 for Monday unit test.', batch=b_c10_m, created_by=teachers[0].user)
        Notice.objects.create(title='Fee reminder', message='Students with pending fee installments are requested to clear dues this week.', batch=None, created_by=admin_u)

        self.stdout.write(self.style.SUCCESS(
            f'Seeded demo data: {Student.objects.count()} students, {Teacher.objects.count()} teachers, '
            f'{Course.objects.count()} courses, {Batch.objects.count()} batches, {Exam.objects.count()} exams.'
        ))
