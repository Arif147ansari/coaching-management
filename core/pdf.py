import io
import os
from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _coaching_meta():
    return {
        'name': getattr(settings, 'COACHING_NAME', 'Coaching Institute'),
        'address': getattr(settings, 'COACHING_ADDRESS', ''),
        'phone': getattr(settings, 'COACHING_PHONE', ''),
        'email': getattr(settings, 'COACHING_EMAIL', ''),
        'session': getattr(settings, 'COACHING_SESSION', '2026 - 27'),
    }


def build_report_card_pdf(student, evaluation):
    """Generate Report Card PDF matching Screen S7 from the project specification."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    meta = _coaching_meta()

    title_style = ParagraphStyle('HeaderTitle', parent=styles['Title'], fontSize=18, textColor=colors.HexColor('#0f172a'), spaceAfter=2)
    sub_style = ParagraphStyle('SubInfo', parent=styles['Normal'], fontSize=9, alignment=1, textColor=colors.HexColor('#64748b'))
    rc_style = ParagraphStyle('RCTitle', parent=styles['Heading2'], fontSize=14, alignment=1, textColor=colors.HexColor('#4f46e5'), spaceBefore=8, spaceAfter=10)
    normal = ParagraphStyle('Body', parent=styles['Normal'], fontSize=10, leading=14)
    small_muted = ParagraphStyle('SmallMuted', parent=styles['Normal'], fontSize=8.5, textColor=colors.HexColor('#475569'))

    elements = [
        Paragraph(meta['name'].upper(), title_style),
        Paragraph(f"{meta['address']}  |  {meta['phone']}  |  {meta['email']}", sub_style),
        Paragraph('REPORT CARD', rc_style),
    ]

    # Photo or placeholder box + Student info
    photo_cell = Paragraph('Photo', sub_style)
    if student.photo and os.path.exists(student.photo.path):
        try:
            photo_cell = Image(student.photo.path, width=24 * mm, height=28 * mm)
        except Exception:
            photo_cell = Paragraph('Photo', sub_style)

    info_lines = [
        ['Name:', student.full_name],
        ['Course:', evaluation['course'].name],
        ['Batch:', evaluation['batch'].name],
        ['Student ID:', f'{student.pk:04d}'],
        ['Session:', meta['session']],
    ]
    info_table = Table(info_lines, colWidths=[28 * mm, 95 * mm])
    info_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica'),
        ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#64748b')),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
    ]))

    top_grid = Table([[photo_cell, info_table]], colWidths=[32 * mm, 130 * mm])
    top_grid.setStyle(TableStyle([
        ('BOX', (0, 0), (0, 0), 0.75, colors.HexColor('#cbd5e1')),
        ('BACKGROUND', (0, 0), (0, 0), colors.HexColor('#f8fafc')),
        ('ALIGN', (0, 0), (0, 0), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (1, 0), (1, 0), 10),
    ]))
    elements.append(top_grid)
    elements.append(Spacer(1, 8 * mm))

    # Marks table
    table_data = [['Subject', 'Exam', 'Max', 'Obtained', '%', 'Grade']]
    for row in evaluation['rows']:
        table_data.append([
            row['exam'].subject,
            row['exam'].name,
            str(row['exam'].total_marks),
            row['marks_display'],
            row['percent_display'],
            row['grade'],
        ])
    table_data.append([
        'TOTAL',
        '',
        f"{evaluation['total_max']:g}",
        f"{evaluation['total_obtained']:g}",
        f"{evaluation['overall_percent']:g}%",
        evaluation['overall_grade'],
    ])

    marks_table = Table(table_data, colWidths=[36 * mm, 48 * mm, 20 * mm, 24 * mm, 22 * mm, 20 * mm])
    marks_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9.5),
        ('ALIGN', (2, 0), (-1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#e2e8f0')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#f8fafc')]),
        ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#eef2ff')),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(marks_table)
    elements.append(Spacer(1, 6 * mm))

    # Result summary box
    rank_text = f"{evaluation['rank']} of {evaluation['batch_size']}" if evaluation['rank'] else 'N/A'
    att_text = evaluation['attendance']['percentage_display']
    bg_hex = '#ecfdf5' if evaluation['passed'] else '#fef2f2'
    border_hex = '#10b981' if evaluation['passed'] else '#ef4444'
    result_color = '#047857' if evaluation['passed'] else '#b91c1c'

    summary_data = [
        [
            Paragraph(f"<font color='{result_color}'><b>Result: {evaluation['result_label']}</b></font>", normal),
            Paragraph(f"<b>Division: {evaluation['division']}</b>", normal),
            Paragraph(f"<b>Rank in batch: {rank_text}</b>", normal),
        ],
        [
            Paragraph(f"Attendance: {att_text}", normal),
            '',
            '',
        ],
    ]
    summary_box = Table(summary_data, colWidths=[56 * mm, 58 * mm, 56 * mm])
    summary_box.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor(bg_hex)),
        ('BOX', (0, 0), (-1, -1), 1, colors.HexColor(border_hex)),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(summary_box)
    elements.append(Spacer(1, 8 * mm))

    remarks_list = [f"{r['exam'].subject}: {r['remarks']}" for r in evaluation['rows'] if r.get('remarks')]
    remarks_str = '; '.join(remarks_list) if remarks_list else 'Keep working hard.'
    elements.append(Paragraph(f"<b>Remarks:</b> {remarks_str}", normal))
    elements.append(Spacer(1, 5 * mm))
    elements.append(Paragraph('<b>Grade scale:</b>', small_muted))
    elements.append(Paragraph('A+ 90-100  |  A 80-89  |  B+ 70-79  |  B 60-69  |  C 50-59  |  D 40-49  |  F below 40', small_muted))
    elements.append(Spacer(1, 20 * mm))

    sig_table = Table([['______________________', '______________________'], ['Class Teacher', 'Principal / Admin']], colWidths=[85 * mm, 85 * mm])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TEXTCOLOR', (0, 1), (-1, 1), colors.HexColor('#64748b')),
    ]))
    elements.append(sig_table)

    doc.build(elements)
    buffer.seek(0)
    return buffer


def build_fee_receipt_pdf(payment, summary):
    """Generate Fee Receipt PDF matching Screen A11 (left)."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=22 * mm, leftMargin=22 * mm, topMargin=20 * mm)
    styles = getSampleStyleSheet()
    meta = _coaching_meta()

    title_style = ParagraphStyle('RTitle', parent=styles['Title'], fontSize=16, textColor=colors.HexColor('#0f172a'), spaceAfter=2)
    sub_style = ParagraphStyle('RSub', parent=styles['Normal'], fontSize=9, alignment=1, textColor=colors.HexColor('#64748b'))
    elements = [
        Paragraph(meta['name'].upper(), title_style),
        Paragraph(f"{meta['address']}  |  {meta['phone']}", sub_style),
        Spacer(1, 6 * mm),
    ]

    head_tbl = Table(
        [[
            Paragraph('<font color="#2563eb" size="13"><b>FEE RECEIPT</b></font>', styles['Normal']),
            Paragraph(f"<b>No: {payment.id:04d}</b><br/>Date: {payment.paid_on:%d-%m-%Y}", ParagraphStyle('Right', parent=styles['Normal'], alignment=2, fontSize=9.5)),
        ]],
        colWidths=[90 * mm, 70 * mm],
    )
    elements.append(head_tbl)
    elements.append(Spacer(1, 5 * mm))

    info = Table([
        ['Student:', payment.enrollment.student.full_name],
        ['Course:', f'{payment.enrollment.batch.course.name} - {payment.enrollment.batch.name}'],
        ['Mode:', payment.mode],
    ], colWidths=[32 * mm, 128 * mm])
    info.setStyle(TableStyle([
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(info)
    elements.append(Spacer(1, 5 * mm))

    money = Table([
        ['Paid now', f'Rs {payment.amount:,.2f}'],
        ['Total fee', f"Rs {summary['total_fee']:,.2f}"],
        ['Paid so far', f"Rs {summary['paid']:,.2f}"],
        ['Balance due', f"Rs {summary['due']:,.2f}"],
    ], colWidths=[95 * mm, 65 * mm])
    money.setStyle(TableStyle([
        ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor('#cbd5e1')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('FONTNAME', (1, 0), (1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#dc2626' if summary['due'] > 0 else '#16a34a')),
        ('LINEABOVE', (0, -1), (-1, -1), 0.75, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    elements.append(money)
    elements.append(Spacer(1, 18 * mm))
    elements.append(Paragraph('______________________<br/>Signature', styles['Normal']))

    doc.build(elements)
    buffer.seek(0)
    return buffer


def build_salary_slip_pdf(payment, month_info):
    """Generate Salary Slip PDF matching Screen A11 (right)."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=22 * mm, leftMargin=22 * mm, topMargin=20 * mm)
    styles = getSampleStyleSheet()
    meta = _coaching_meta()

    title_style = ParagraphStyle('STitle', parent=styles['Title'], fontSize=16, textColor=colors.HexColor('#0f172a'), spaceAfter=2)
    sub_style = ParagraphStyle('SSub', parent=styles['Normal'], fontSize=9, alignment=1, textColor=colors.HexColor('#64748b'))
    elements = [
        Paragraph(meta['name'].upper(), title_style),
        Paragraph(f"{meta['address']}  |  {meta['phone']}", sub_style),
        Spacer(1, 6 * mm),
    ]

    head_tbl = Table(
        [[
            Paragraph('<font color="#4f46e5" size="13"><b>SALARY SLIP</b></font>', styles['Normal']),
            Paragraph(f"<b>No: {payment.id:04d}</b><br/>Date: {payment.paid_on:%d-%m-%Y}", ParagraphStyle('Right', parent=styles['Normal'], alignment=2, fontSize=9.5)),
        ]],
        colWidths=[90 * mm, 70 * mm],
    )
    elements.append(head_tbl)
    elements.append(Spacer(1, 5 * mm))

    info = Table([
        ['Teacher:', payment.teacher.full_name],
        ['Month:', payment.for_month.strftime('%B %Y')],
        ['Mode:', payment.mode],
    ], colWidths=[32 * mm, 128 * mm])
    info.setStyle(TableStyle([
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(info)
    elements.append(Spacer(1, 5 * mm))

    money = Table([
        ['Paid now', f'Rs {payment.amount:,.2f}'],
        ['Monthly salary', f"Rs {month_info['salary']:,.2f}"],
        ['Paid so far', f"Rs {month_info['paid']:,.2f}"],
        ['Balance due', f"Rs {month_info['due']:,.2f}"],
    ], colWidths=[95 * mm, 65 * mm])
    money.setStyle(TableStyle([
        ('BOX', (0, 0), (-1, -1), 0.75, colors.HexColor('#cbd5e1')),
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8fafc')),
        ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('FONTNAME', (1, 0), (1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('TEXTCOLOR', (0, -1), (-1, -1), colors.HexColor('#dc2626' if month_info['due'] > 0 else '#16a34a')),
        ('LINEABOVE', (0, -1), (-1, -1), 0.75, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LEFTPADDING', (0, 0), (-1, -1), 10),
        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
    ]))
    elements.append(money)
    elements.append(Spacer(1, 18 * mm))
    elements.append(Paragraph('______________________<br/>Signature', styles['Normal']))

    doc.build(elements)
    buffer.seek(0)
    return buffer
