from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _r1(x):
    return x.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)


def answer(facts):
    mw = _d(facts['midterm_weight'])
    fw = _d(facts['final_weight'])
    lw = _d(facts['lab_weight'])
    cuts = [
        ('A', _d(facts['a_cut'])),
        ('B', _d(facts['b_cut'])),
        ('C', _d(facts['c_cut'])),
        ('D', _d(facts['d_cut'])),
    ]
    limit = facts['max_absences']
    out = []
    enrolled = 0
    flagged = 0
    for s in facts['students']:
        marks = s['attendance_marks'].strip()
        n = len(marks)
        ab = marks.count('A')
        if n:
            pct = _r1(Decimal(n - ab) * 100 / Decimal(n))
        else:
            pct = Decimal('0.0')
        status = s['status']
        if status == 'withdrawn':
            score = Decimal('0.0')
            letter = 'W'
            record = 'withdrawal_form'
        elif status == 'incomplete':
            score = Decimal('0.0')
            letter = 'I'
            record = 'incomplete_form'
        else:
            enrolled += 1
            raw = (_d(s['midterm']) * mw + _d(s['final_exam']) * fw + _d(s['lab_average']) * lw) / Decimal(100)
            score = _r1(raw)
            letter = 'F'
            for L, c in cuts:
                if score >= c:
                    letter = L
                    break
            record = 'absence_report' if ab > limit else 'none'
        if record != 'none':
            flagged += 1
        out.append({
            'student_id': s['student_id'],
            'name': s['name'],
            'absences': ab,
            'attendance_pct': float(pct),
            'weighted_score': float(score),
            'letter_grade': letter,
            'required_record': record,
        })
    return {
        'course_code': facts['course_code'],
        'students': out,
        'enrolled_count': enrolled,
        'flagged_count': flagged,
    }
