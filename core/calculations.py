import math
from datetime import date
from decimal import Decimal
from django.db.models import Sum


def month_start(d):
    return date(d.year, d.month, 1)


def iter_months(start_date, end_date):
    """Yield first-of-month dates from start_date's month to end_date's month inclusive."""
    cur = month_start(start_date)
    end = month_start(end_date)
    while cur <= end:
        yield cur
        if cur.month == 12:
            cur = date(cur.year + 1, 1, 1)
        else:
            cur = date(cur.year, cur.month + 1, 1)


# --- 8.1 Student Fees ---

def get_enrollment_fee_summary(enrollment):
    """Calculate total fee, paid, due and status on demand for one enrollment."""
    total_fee = enrollment.batch.course.fee
    paid = enrollment.payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    due = max(Decimal('0.00'), total_fee - paid)
    if due <= Decimal('0.00'):
        status = 'Paid'
    elif paid > Decimal('0.00'):
        status = 'Partial'
    else:
        status = 'Due'
    return {
        'enrollment': enrollment,
        'total_fee': total_fee,
        'paid': paid,
        'due': due,
        'status': status,
    }


def get_student_total_fee_summary(student):
    enrollments = student.enrollments.select_related('batch__course').prefetch_related('payments')
    items = [get_enrollment_fee_summary(e) for e in enrollments]
    total_fee = sum((i['total_fee'] for i in items), Decimal('0.00'))
    total_paid = sum((i['paid'] for i in items), Decimal('0.00'))
    total_due = sum((i['due'] for i in items), Decimal('0.00'))
    return {
        'items': items,
        'total_fee': total_fee,
        'total_paid': total_paid,
        'total_due': total_due,
    }


# --- 8.2 Teacher Salary ---

def get_teacher_month_salary(teacher, target_month):
    """Calculate salary, paid, due and status for a teacher in a specific month."""
    m_start = month_start(target_month)
    salary = teacher.monthly_salary
    paid = (
        teacher.salary_payments.filter(for_month__year=m_start.year, for_month__month=m_start.month)
        .aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )
    due = max(Decimal('0.00'), salary - paid)
    if due <= Decimal('0.00'):
        status = 'Paid'
    elif paid > Decimal('0.00'):
        status = 'Partial'
    else:
        status = 'Due'
    last_payment = (
        teacher.salary_payments.filter(for_month__year=m_start.year, for_month__month=m_start.month)
        .order_by('-paid_on', '-id')
        .first()
    )
    return {
        'teacher': teacher,
        'month': m_start,
        'salary': salary,
        'paid': paid,
        'due': due,
        'status': status,
        'last_payment': last_payment,
    }


def get_teacher_salary_history(teacher, as_of_date=None):
    """Calculate month-by-month salary status from joining month to as_of_date's month."""
    if as_of_date is None:
        as_of_date = date.today()
    start_m = month_start(teacher.joining_date)
    end_m = month_start(as_of_date)
    if start_m > end_m:
        return {'months': [], 'total_due': Decimal('0.00'), 'total_paid': Decimal('0.00')}

    payments = (
        teacher.salary_payments.values('for_month__year', 'for_month__month')
        .annotate(total=Sum('amount'))
    )
    paid_map = {
        (p['for_month__year'], p['for_month__month']): (p['total'] or Decimal('0.00'))
        for p in payments
    }

    months = []
    total_due = Decimal('0.00')
    total_paid = Decimal('0.00')
    for m in reversed(list(iter_months(start_m, end_m))):
        salary = teacher.monthly_salary
        paid = paid_map.get((m.year, m.month), Decimal('0.00'))
        due = max(Decimal('0.00'), salary - paid)
        if due <= Decimal('0.00'):
            status = 'Paid'
        elif paid > Decimal('0.00'):
            status = 'Partial'
        else:
            status = 'Due'
        total_due += due
        total_paid += paid
        months.append({
            'month': m,
            'salary': salary,
            'paid': paid,
            'due': due,
            'status': status,
        })

    return {
        'months': months,
        'total_due': total_due,
        'total_paid': total_paid,
    }


# --- 8.3 Attendance, Criteria and Days Needed ---

def compute_attendance_stats(records, criteria=75):
    """
    Present = 1 day, Late = 0.5 day, Absent = 0.
    If below criteria, days_needed = ceil((c * total - points) / (1 - c)).
    """
    present = 0
    absent = 0
    late = 0
    for r in records:
        if r.status == 'P':
            present += 1
        elif r.status == 'L':
            late += 1
        elif r.status == 'A':
            absent += 1

    total = present + absent + late
    points = present + (0.5 * late)

    if total == 0:
        return {
            'present': 0,
            'absent': 0,
            'late': 0,
            'total': 0,
            'points': 0.0,
            'percentage': None,
            'percentage_display': 'No classes held yet',
            'criteria': criteria,
            'below_criteria': False,
            'days_needed': 0,
        }

    percentage = round((points / total) * 100, 1)
    c = criteria / 100.0
    below = percentage < criteria
    days_needed = 0
    if below and c < 1.0:
        raw = (c * total - points) / (1.0 - c)
        days_needed = max(0, math.ceil(raw - 1e-9))

    return {
        'present': present,
        'absent': absent,
        'late': late,
        'total': total,
        'points': points,
        'percentage': percentage,
        'percentage_display': f'{percentage:g}%',
        'criteria': criteria,
        'below_criteria': below,
        'days_needed': days_needed,
    }


def get_student_batch_attendance(student, batch):
    records = student.attendances.filter(batch=batch)
    return compute_attendance_stats(records, criteria=batch.course.min_attendance_percent)


def get_student_overall_attendance(student):
    records = student.attendances.all()
    return compute_attendance_stats(records, criteria=75)


def get_teacher_month_attendance(teacher, year, month):
    records = teacher.attendances.filter(date__year=year, date__month=month)
    return compute_attendance_stats(records, criteria=75)


# --- 8.4 Results, Grades, Division and Batch Rank ---

GRADE_SCALE = [
    (90, 'A+', 10, 'Outstanding'),
    (80, 'A', 9, 'Excellent'),
    (70, 'B+', 8, 'Very Good'),
    (60, 'B', 7, 'Good'),
    (50, 'C', 6, 'Average'),
    (40, 'D', 5, 'Satisfactory'),
    (0, 'F', 0, 'Fail'),
]

DIVISION_SCALE = [
    (75, 'Distinction'),
    (60, 'First Division'),
    (50, 'Second Division'),
    (40, 'Pass'),
    (0, 'Fail'),
]


def get_grade_info(percentage):
    """Return (grade, points, remark) from the central GRADE_SCALE."""
    if percentage is None:
        return ('-', 0, 'N/A')
    pct = float(percentage)
    for min_pct, grade, points, remark in GRADE_SCALE:
        if pct >= min_pct:
            return (grade, points, remark)
    return ('F', 0, 'Fail')


def get_division(percentage):
    """Return division label for an overall percentage."""
    if percentage is None:
        return 'N/A'
    pct = float(percentage)
    for min_pct, division in DIVISION_SCALE:
        if pct >= min_pct:
            return division
    return 'Fail'


def get_student_batch_rank(student, batch, published_only=True):
    """Rank student inside batch by overall percentage across exams of that batch."""
    exams_qs = batch.exams.all()
    if published_only:
        exams_qs = exams_qs.filter(is_published=True)
    exams = list(exams_qs)
    if not exams:
        return None, 0

    enrollments = list(batch.enrollments.select_related('student'))
    student_scores = []
    for enr in enrollments:
        results = list(
            enr.student.results.filter(
                exam__in=exams,
                is_absent=False,
                marks_obtained__isnull=False,
            ).select_related('exam')
        )
        tot_max = sum((r.exam.total_marks for r in results), 0)
        tot_obt = sum((float(r.marks_obtained) for r in results), 0.0)
        if tot_max > 0:
            pct = (tot_obt / float(tot_max)) * 100.0
            student_scores.append((enr.student_id, pct))

    if not student_scores:
        return None, len(enrollments)

    student_scores.sort(key=lambda x: x[1], reverse=True)
    rank = None
    prev_pct = None
    current_rank = 0
    for idx, (sid, pct) in enumerate(student_scores, start=1):
        if prev_pct is None or abs(pct - prev_pct) > 1e-6:
            current_rank = idx
            prev_pct = pct
        if sid == student.id:
            rank = current_rank
            break

    return rank, len(enrollments)


def evaluate_student_course_results(student, course, published_only=True):
    """
    Evaluate all exams of one course for a student.
    Absent exams show AB and are excluded from totals; Pass only if marks >= passing_marks in every exam.
    """
    enrollments = list(
        student.enrollments.filter(batch__course=course).select_related('batch')
    )
    if not enrollments:
        return None

    enrolled_batch_ids = [e.batch_id for e in enrollments]
    primary_batch = enrollments[0].batch

    exams_qs = course.exams.filter(batch_id__in=enrolled_batch_ids).order_by('date', 'id')
    if published_only:
        exams_qs = exams_qs.filter(is_published=True)
    exams = list(exams_qs)
    if not exams:
        return None

    results_by_exam = {
        r.exam_id: r
        for r in student.results.filter(exam__in=exams).select_related('exam')
    }

    rows = []
    total_max = Decimal('0')
    total_obtained = Decimal('0')
    all_passed = True
    has_any_result = False

    for exam in exams:
        res = results_by_exam.get(exam.id)
        if not res:
            continue
        has_any_result = True
        if res.is_absent or res.marks_obtained is None:
            all_passed = False
            rows.append({
                'exam': exam,
                'result': res,
                'is_absent': True,
                'marks_display': 'AB',
                'percent': None,
                'percent_display': 'AB',
                'grade': 'AB',
                'passed': False,
                'status_label': 'Absent',
                'remarks': res.remarks,
            })
        else:
            obtained = res.marks_obtained
            pct = round((float(obtained) / float(exam.total_marks)) * 100, 1) if exam.total_marks > 0 else 0.0
            grade, _, _ = get_grade_info(pct)
            passed = obtained >= Decimal(exam.passing_marks)
            if not passed:
                all_passed = False
            total_max += Decimal(exam.total_marks)
            total_obtained += obtained
            rows.append({
                'exam': exam,
                'result': res,
                'is_absent': False,
                'marks_display': f'{obtained:g}',
                'percent': pct,
                'percent_display': f'{pct:g}%',
                'grade': grade,
                'passed': passed,
                'status_label': 'Pass' if passed else 'Fail',
                'remarks': res.remarks,
            })

    if not has_any_result:
        return None

    if total_max > 0:
        overall_pct = round((float(total_obtained) / float(total_max)) * 100, 1)
        overall_grade, _, _ = get_grade_info(overall_pct)
        division = get_division(overall_pct) if all_passed else 'Fail'
    else:
        overall_pct = 0.0
        overall_grade = 'F'
        division = 'Fail'

    rank, batch_size = get_student_batch_rank(student, primary_batch, published_only=published_only)
    att_stats = get_student_batch_attendance(student, primary_batch)

    return {
        'course': course,
        'batch': primary_batch,
        'rows': rows,
        'total_max': total_max,
        'total_obtained': total_obtained,
        'overall_percent': overall_pct,
        'overall_grade': overall_grade,
        'passed': all_passed,
        'result_label': 'PASS' if all_passed else 'FAIL',
        'division': division,
        'rank': rank,
        'batch_size': batch_size,
        'attendance': att_stats,
    }
