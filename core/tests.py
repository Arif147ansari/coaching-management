import shutil
import tempfile
from datetime import date, timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from core.calculations import (
    compute_attendance_stats,
    evaluate_student_course_results,
    get_division,
    get_enrollment_fee_summary,
    get_grade_info,
    get_teacher_salary_history,
)
from core.models import Attendance, Batch, Course, Enrollment, Exam, FeePayment, Notice, Resource, Result, SalaryPayment, Student, Teacher


class Phase1AuthAndRoleTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser('admin1', 'admin@test.com', 'pass1234', first_name='Arif')
        self.teacher_user = User.objects.create_user('teacher1', password='pass1234', first_name='Mr. Sharma')
        self.teacher = Teacher.objects.create(
            user=self.teacher_user,
            phone='9800000001',
            qualification='M.Sc., B.Ed.',
            subject='Maths',
            monthly_salary=Decimal('25000.00'),
        )
        self.student_user = User.objects.create_user('rohit', password='pass1234', first_name='Rohit Sharma')
        self.student = Student.objects.create(
            user=self.student_user,
            phone='9800000002',
            guardian_name='Mr. Sharma',
            guardian_phone='9700000002',
        )

    def test_login_page_renders(self):
        resp = self.client.get(reverse('login'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Student')
        self.assertContains(resp, 'Teacher')
        self.assertContains(resp, 'Admin')

    def test_wrong_tab_shows_clear_error_and_blocks_login(self):
        resp = self.client.post(reverse('login'), {
            'role_tab': 'student',
            'username': 'teacher1',
            'password': 'pass1234',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'This is a Teacher account, choose Teacher tab.')
        self.assertFalse(resp.wsgi_request.user.is_authenticated)

    def test_correct_tab_redirects_to_respective_panel(self):
        resp = self.client.post(reverse('login'), {
            'role_tab': 'admin',
            'username': 'admin1',
            'password': 'pass1234',
        })
        self.assertRedirects(resp, reverse('admin_dashboard'))

    def test_student_cannot_open_admin_or_teacher_dashboard(self):
        self.client.force_login(self.student_user)
        resp_admin = self.client.get(reverse('admin_dashboard'))
        self.assertRedirects(resp_admin, reverse('student_dashboard'))
        resp_teacher = self.client.get(reverse('teacher_dashboard'))
        self.assertRedirects(resp_teacher, reverse('student_dashboard'))

    def test_inactive_student_cannot_login(self):
        self.student.is_active = False
        self.student.save()
        resp = self.client.post(reverse('login'), {
            'role_tab': 'student',
            'username': 'rohit',
            'password': 'pass1234',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'inactive')
        self.assertFalse(resp.wsgi_request.user.is_authenticated)


class Phase2CoreDataTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser('admin1', 'admin@test.com', 'pass1234', first_name='Arif')
        self.client.force_login(self.admin_user)
        self.course = Course.objects.create(name='Class 10', fee=Decimal('12000.00'), duration='1 year', min_attendance_percent=75)
        self.teacher_user = User.objects.create_user('sharma', password='pass1234', first_name='Mr. Sharma')
        self.teacher = Teacher.objects.create(
            user=self.teacher_user,
            phone='9800000001',
            qualification='M.Sc.',
            subject='Maths',
            monthly_salary=Decimal('25000.00'),
        )
        self.batch = Batch.objects.create(course=self.course, teacher=self.teacher, name='Morning', timing='7:00 - 9:00 AM')

    def test_add_student_creates_user_profile_and_enrollment(self):
        resp = self.client.post(reverse('admin_student_add'), {
            'full_name': 'Aman Verma',
            'phone': '9600000001',
            'guardian_name': 'Mr. Verma',
            'guardian_phone': '9600000002',
            'address': 'Delhi',
            'admission_date': date.today().isoformat(),
            'batch': self.batch.pk,
            'username': 'aman',
            'password': 'secret123',
        })
        self.assertRedirects(resp, reverse('admin_students'))
        student = Student.objects.get(user__username='aman')
        self.assertEqual(student.full_name, 'Aman Verma')
        self.assertTrue(Enrollment.objects.filter(student=student, batch=self.batch).exists())

    def test_duplicate_enrollment_is_blocked(self):
        s_user = User.objects.create_user('pooja', password='pass1234', first_name='Pooja Singh')
        student = Student.objects.create(user=s_user, phone='9500000001', guardian_name='G', guardian_phone='9500000002')
        Enrollment.objects.create(student=student, batch=self.batch)
        resp = self.client.post(reverse('admin_enrollments'), {
            'student': student.pk,
            'batch': self.batch.pk,
            'joined_on': date.today().isoformat(),
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'already enrolled')
        self.assertEqual(Enrollment.objects.filter(student=student, batch=self.batch).count(), 1)

    def test_deleting_teacher_keeps_batch(self):
        self.teacher.delete()
        self.batch.refresh_from_db()
        self.assertIsNone(self.batch.teacher)

    def test_non_admin_cannot_access_admin_students(self):
        s_user = User.objects.create_user('s1', password='pass1234', first_name='Student One')
        Student.objects.create(user=s_user, phone='9000000001', guardian_name='G', guardian_phone='9000000002')
        self.client.force_login(s_user)
        resp = self.client.get(reverse('admin_students'))
        self.assertRedirects(resp, reverse('student_dashboard'))


class Phase3DailyWorkTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser('admin1', 'a@t.com', 'pass1234', first_name='Arif')
        self.course = Course.objects.create(name='Class 10', fee=Decimal('12000.00'), duration='1 year', min_attendance_percent=75)
        self.t1_user = User.objects.create_user('t1', password='pass1234', first_name='Mr. Sharma')
        self.t1 = Teacher.objects.create(
            user=self.t1_user,
            phone='9800000001',
            qualification='M.Sc.',
            subject='Maths',
            joining_date=date(2026, 10, 1),
            monthly_salary=Decimal('25000.00'),
        )
        self.t2_user = User.objects.create_user('t2', password='pass1234', first_name='Ms. Gupta')
        self.t2 = Teacher.objects.create(
            user=self.t2_user,
            phone='9800000002',
            qualification='M.A.',
            subject='English',
            joining_date=date(2026, 12, 1),
            monthly_salary=Decimal('20000.00'),
        )
        self.batch1 = Batch.objects.create(course=self.course, teacher=self.t1, name='Morning', timing='7-9 AM')
        self.batch2 = Batch.objects.create(course=self.course, teacher=self.t2, name='Evening', timing='5-7 PM')
        self.s1_user = User.objects.create_user('rohit', password='pass1234', first_name='Rohit')
        self.s1 = Student.objects.create(user=self.s1_user, phone='9100000001', guardian_name='G1', guardian_phone='9100000002')
        self.s2_user = User.objects.create_user('sneha', password='pass1234', first_name='Sneha')
        self.s2 = Student.objects.create(user=self.s2_user, phone='9200000001', guardian_name='G2', guardian_phone='9200000002')
        self.enr1 = Enrollment.objects.create(student=self.s1, batch=self.batch1)
        self.enr2 = Enrollment.objects.create(student=self.s2, batch=self.batch2)

    def test_attendance_worked_example_from_pdf(self):
        # 50 classes: 28 Present, 4 Late, 18 Absent => points=30, 60%, criteria=75% => 30 days needed
        start = date(2026, 1, 1)
        records = []
        idx = 0
        for _ in range(28):
            records.append(Attendance(student=self.s1, batch=self.batch1, date=start + timedelta(days=idx), status='P'))
            idx += 1
        for _ in range(4):
            records.append(Attendance(student=self.s1, batch=self.batch1, date=start + timedelta(days=idx), status='L'))
            idx += 1
        for _ in range(18):
            records.append(Attendance(student=self.s1, batch=self.batch1, date=start + timedelta(days=idx), status='A'))
            idx += 1
        stats = compute_attendance_stats(records, criteria=75)
        self.assertEqual(stats['points'], 30.0)
        self.assertEqual(stats['percentage'], 60.0)
        self.assertTrue(stats['below_criteria'])
        self.assertEqual(stats['days_needed'], 30)

    def test_zero_classes_shows_no_classes_held_yet(self):
        stats = compute_attendance_stats([], criteria=75)
        self.assertIsNone(stats['percentage'])
        self.assertEqual(stats['percentage_display'], 'No classes held yet')

    def test_fee_installments_and_receipt_isolation(self):
        p1 = FeePayment.objects.create(enrollment=self.enr1, amount=Decimal('5000.00'), mode='Cash')
        FeePayment.objects.create(enrollment=self.enr1, amount=Decimal('3000.00'), mode='UPI')
        summary = get_enrollment_fee_summary(self.enr1)
        self.assertEqual(summary['paid'], Decimal('8000.00'))
        self.assertEqual(summary['due'], Decimal('4000.00'))
        self.assertEqual(summary['status'], 'Partial')

        # Student 2 cannot view Student 1's receipt
        self.client.force_login(self.s2_user)
        resp = self.client.get(reverse('student_fee_receipt', args=[p1.pk]))
        self.assertEqual(resp.status_code, 404)

    def test_teacher_salary_due_counted_from_joining_month(self):
        # Joined Oct 2026, checked as of Dec 2026 => 3 months * 25000 = 75000
        # Paid 15000 in Dec 2026 => total_due = 60000
        SalaryPayment.objects.create(teacher=self.t1, for_month=date(2026, 12, 1), amount=Decimal('15000.00'))
        history = get_teacher_salary_history(self.t1, as_of_date=date(2026, 12, 16))
        self.assertEqual(len(history['months']), 3)
        self.assertEqual(history['total_paid'], Decimal('15000.00'))
        self.assertEqual(history['total_due'], Decimal('60000.00'))

    def test_teacher_cannot_view_another_teachers_batch_students(self):
        self.client.force_login(self.t1_user)
        resp = self.client.get(reverse('teacher_batch_students', args=[self.batch2.pk]))
        self.assertEqual(resp.status_code, 404)


class Phase4StudyMaterialTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._temp_media = tempfile.mkdtemp()
        cls._override = override_settings(MEDIA_ROOT=cls._temp_media)
        cls._override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._override.disable()
        shutil.rmtree(cls._temp_media, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.admin_user = User.objects.create_superuser('admin1', 'a@t.com', 'pass1234', first_name='Arif')
        self.c1 = Course.objects.create(name='Class 10', fee=Decimal('12000.00'), duration='1 year')
        self.c2 = Course.objects.create(name='JEE', fee=Decimal('30000.00'), duration='1 year')
        self.b1 = Batch.objects.create(course=self.c1, name='Morning', timing='7-9 AM')
        self.s_user = User.objects.create_user('rohit', password='pass1234', first_name='Rohit')
        self.student = Student.objects.create(user=self.s_user, phone='9100000001', guardian_name='G', guardian_phone='9100000002')
        Enrollment.objects.create(student=self.student, batch=self.b1)

    def test_admin_upload_rejects_non_pdf_and_accepts_pdf(self):
        self.client.force_login(self.admin_user)
        bad_file = SimpleUploadedFile('notes.txt', b'hello', content_type='text/plain')
        resp_bad = self.client.post(reverse('admin_materials'), {
            'kind': Resource.KIND_EBOOK,
            'title': 'Bad File',
            'course': self.c1.pk,
            'file': bad_file,
        })
        self.assertEqual(resp_bad.status_code, 200)
        self.assertContains(resp_bad, 'Only PDF files')

        pdf = SimpleUploadedFile('algebra.pdf', b'%PDF-1.4 sample', content_type='application/pdf')
        resp_ok = self.client.post(reverse('admin_materials'), {
            'kind': Resource.KIND_EBOOK,
            'title': 'Algebra Notes',
            'course': self.c1.pk,
            'file': pdf,
        })
        self.assertRedirects(resp_ok, reverse('admin_materials'))
        self.assertTrue(Resource.objects.filter(title='Algebra Notes').exists())

    def test_student_only_sees_and_opens_enrolled_course_materials(self):
        r_c1 = Resource.objects.create(
            title='Class 10 Set 1',
            kind=Resource.KIND_PAPER,
            course=self.c1,
            file=SimpleUploadedFile('c1.pdf', b'%PDF-1.4 c1', content_type='application/pdf'),
            answer_key=SimpleUploadedFile('c1_key.pdf', b'%PDF-1.4 key', content_type='application/pdf'),
        )
        r_c2 = Resource.objects.create(
            title='JEE Secret Paper',
            kind=Resource.KIND_PAPER,
            course=self.c2,
            file=SimpleUploadedFile('c2.pdf', b'%PDF-1.4 c2', content_type='application/pdf'),
        )

        self.client.force_login(self.s_user)
        resp_list = self.client.get(reverse('student_practice_papers'))
        self.assertContains(resp_list, 'Class 10 Set 1')
        self.assertNotContains(resp_list, 'JEE Secret Paper')

        resp_open_c1 = self.client.get(reverse('student_material_file', args=[r_c1.pk]))
        self.assertEqual(resp_open_c1.status_code, 200)
        resp_open_c1.close()

        resp_open_c2 = self.client.get(reverse('student_material_file', args=[r_c2.pk]))
        self.assertEqual(resp_open_c2.status_code, 404)


class Phase5ExamAndPdfTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser('admin1', 'a@t.com', 'pass1234', first_name='Arif')
        self.course = Course.objects.create(name='Class 10', fee=Decimal('12000.00'), duration='1 year')
        self.batch = Batch.objects.create(course=self.course, name='Morning', timing='7-9 AM')
        self.s1_user = User.objects.create_user('rohit', password='pass1234', first_name='Rohit Sharma')
        self.s1 = Student.objects.create(user=self.s1_user, phone='9100000001', guardian_name='G1', guardian_phone='9100000002')
        self.s2_user = User.objects.create_user('sneha', password='pass1234', first_name='Sneha Rao')
        self.s2 = Student.objects.create(user=self.s2_user, phone='9200000001', guardian_name='G2', guardian_phone='9200000002')
        self.enr1 = Enrollment.objects.create(student=self.s1, batch=self.batch)
        self.enr2 = Enrollment.objects.create(student=self.s2, batch=self.batch)
        self.teacher_user = User.objects.create_user('sharma', password='pass1234', first_name='Mr. Sharma')
        self.teacher = Teacher.objects.create(
            user=self.teacher_user,
            phone='9800000001',
            qualification='M.Sc.',
            subject='Maths',
            monthly_salary=Decimal('25000.00'),
        )

    def test_grade_and_division_scales(self):
        self.assertEqual(get_grade_info(92)[0], 'A+')
        self.assertEqual(get_grade_info(78)[0], 'B+')
        self.assertEqual(get_grade_info(35)[0], 'F')
        self.assertEqual(get_division(79.6), 'Distinction')
        self.assertEqual(get_division(65), 'First Division')
        self.assertEqual(get_division(39), 'Fail')

    def test_unpublished_hidden_absent_excluded_and_rank_computed(self):
        e1 = Exam.objects.create(
            name='Unit Test 1', subject='Maths', course=self.course, batch=self.batch,
            total_marks=100, passing_marks=35, is_published=False,
        )
        e2 = Exam.objects.create(
            name='Unit Test 1', subject='Science', course=self.course, batch=self.batch,
            total_marks=100, passing_marks=35, is_published=True,
        )
        Result.objects.create(exam=e1, student=self.s1, marks_obtained=Decimal('78'))
        Result.objects.create(exam=e2, student=self.s1, marks_obtained=Decimal('91'))
        Result.objects.create(exam=e1, student=self.s2, is_absent=True)
        Result.objects.create(exam=e2, student=self.s2, marks_obtained=Decimal('95'))

        # Student 1 only sees published Science exam right now
        self.client.force_login(self.s1_user)
        resp = self.client.get(reverse('student_results'))
        self.assertContains(resp, 'Science')
        self.assertNotContains(resp, 'Maths')

        # Publish Maths too
        e1.is_published = True
        e1.save()

        ev1 = evaluate_student_course_results(self.s1, self.course, published_only=True)
        ev2 = evaluate_student_course_results(self.s2, self.course, published_only=True)
        self.assertEqual(ev1['total_max'], Decimal('200'))
        self.assertEqual(ev1['total_obtained'], Decimal('169'))
        self.assertEqual(ev1['result_label'], 'PASS')
        self.assertEqual(ev1['rank'], 2)  # s2 has 95/100=95% (absent exam excluded from total)
        self.assertEqual(ev2['total_max'], Decimal('100'))
        self.assertEqual(ev2['result_label'], 'FAIL')  # Absent in Maths -> FAIL overall
        self.assertEqual(ev2['rank'], 1)

    def test_pdf_endpoints_return_valid_pdf_bytes(self):
        e1 = Exam.objects.create(
            name='Unit Test 1', subject='Maths', course=self.course, batch=self.batch,
            total_marks=100, passing_marks=35, is_published=True,
        )
        Result.objects.create(exam=e1, student=self.s1, marks_obtained=Decimal('85'))
        fp = FeePayment.objects.create(enrollment=self.enr1, amount=Decimal('4000.00'), mode='UPI')
        sp = SalaryPayment.objects.create(teacher=self.teacher, for_month=date(2026, 12, 1), amount=Decimal('5000.00'), mode='Bank Transfer')

        self.client.force_login(self.s1_user)
        rc_resp = self.client.get(reverse('student_report_card_pdf', args=[self.course.pk]))
        self.assertEqual(rc_resp.status_code, 200)
        self.assertEqual(rc_resp['Content-Type'], 'application/pdf')
        rc_bytes = b''.join(rc_resp.streaming_content)
        self.assertTrue(rc_bytes.startswith(b'%PDF'))

        rec_resp = self.client.get(reverse('student_fee_receipt_pdf', args=[fp.pk]))
        self.assertEqual(rec_resp.status_code, 200)
        self.assertTrue(b''.join(rec_resp.streaming_content).startswith(b'%PDF'))

        self.client.force_login(self.admin_user)
        slip_resp = self.client.get(reverse('admin_salary_slip_pdf', args=[sp.pk]))
        self.assertEqual(slip_resp.status_code, 200)
        self.assertTrue(b''.join(slip_resp.streaming_content).startswith(b'%PDF'))


class Phase6DashboardNoticesReportsTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser('admin1', 'a@t.com', 'pass1234', first_name='Arif')
        self.course = Course.objects.create(name='Class 10', fee=Decimal('12000.00'), duration='1 year', min_attendance_percent=75)
        self.t1_user = User.objects.create_user('t1', password='pass1234', first_name='Mr. Sharma')
        self.t1 = Teacher.objects.create(
            user=self.t1_user, phone='9800000001', qualification='M.Sc.',
            subject='Maths', joining_date=date(2026, 11, 1), monthly_salary=Decimal('25000.00'),
        )
        self.t2_user = User.objects.create_user('t2', password='pass1234', first_name='Ms. Gupta')
        self.t2 = Teacher.objects.create(
            user=self.t2_user, phone='9800000002', qualification='M.A.',
            subject='English', joining_date=date(2026, 12, 1), monthly_salary=Decimal('20000.00'),
        )
        self.b1 = Batch.objects.create(course=self.course, teacher=self.t1, name='Morning', timing='7-9 AM')
        self.b2 = Batch.objects.create(course=self.course, teacher=self.t2, name='Evening', timing='5-7 PM')
        self.s1_user = User.objects.create_user('rohit', password='pass1234', first_name='Rohit')
        self.s1 = Student.objects.create(user=self.s1_user, phone='9100000001', guardian_name='G', guardian_phone='9100000002')
        Enrollment.objects.create(student=self.s1, batch=self.b1)

    def test_student_dashboard_shows_attendance_warning_and_notices(self):
        # 2 Absent, 2 Present => 50% < 75% => days_needed = 2
        for i in range(4):
            Attendance.objects.create(
                student=self.s1, batch=self.b1,
                date=date.today() - timedelta(days=i + 1),
                status='P' if i < 2 else 'A',
            )
        Notice.objects.create(title='For Everyone', message='All hands', batch=None, created_by=self.admin_user)
        Notice.objects.create(title='Morning Only', message='Bring book', batch=self.b1, created_by=self.t1_user)
        Notice.objects.create(title='Evening Secret', message='Evening notice', batch=self.b2, created_by=self.t2_user)

        self.client.force_login(self.s1_user)
        resp = self.client.get(reverse('student_dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Attendance warning')
        self.assertContains(resp, '2')
        self.assertContains(resp, 'For Everyone')
        self.assertContains(resp, 'Morning Only')
        self.assertNotContains(resp, 'Evening Secret')

    def test_teacher_cannot_post_notice_to_other_batch(self):
        self.client.force_login(self.t1_user)
        resp = self.client.post(reverse('teacher_notices'), {
            'title': 'Hack Notice',
            'message': 'Should fail',
            'batch': self.b2.pk,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Notice.objects.filter(title='Hack Notice').exists())

    def test_admin_dashboard_and_reports_render(self):
        self.client.force_login(self.admin_user)
        resp_dash = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(resp_dash.status_code, 200)
        self.assertContains(resp_dash, 'Monthly Fee Collection')
        resp_rep = self.client.get(reverse('admin_reports'))
        self.assertEqual(resp_rep.status_code, 200)
        self.assertContains(resp_rep, 'Due Fees')
