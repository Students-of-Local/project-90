from __future__ import annotations

from decimal import Decimal, InvalidOperation
from fractions import Fraction


def _score(text):
    try:
        v = Decimal(str(text).strip())
    except InvalidOperation:
        return None
    if not v.is_finite():
        return None
    return v


def _letter(pct):
    if pct >= 90:
        return 'A'
    if pct >= 80:
        return 'B'
    if pct >= 70:
        return 'C'
    if pct >= 60:
        return 'D'
    return 'F'


def answer(facts):
    possible = Decimal(0)
    for a in facts['assessments']:
        possible += Decimal(str(a['max_points']))
    limit = int(facts['unexcused_limit'])
    out = []
    incomplete = 0
    for s in facts['students']:
        codes = [c for c in str(s['attendance']).upper() if c in 'PLAE']
        attended = codes.count('P') + codes.count('L')
        absent = codes.count('A')
        excused = codes.count('E')
        if absent > limit:
            flag = 'at_risk'
        elif absent == limit:
            flag = 'warning'
        else:
            flag = 'ok'
        earned = Decimal(0)
        missing = False
        for raw in s['scores']:
            v = _score(raw)
            if v is None:
                missing = True
            else:
                earned += v
        if possible > 0:
            pct = Fraction(earned) * 100 / Fraction(possible)
        else:
            pct = Fraction(0)
        form_missing = s['form_status'] == 'outstanding'
        if missing and form_missing:
            status = 'missing_both'
        elif missing:
            status = 'missing_score'
        elif form_missing:
            status = 'missing_form'
        else:
            status = 'complete'
        if status != 'complete':
            incomplete += 1
        out.append({
            'student_id': s['student_id'],
            'attended': attended,
            'absent': absent,
            'excused': excused,
            'attendance_flag': flag,
            'points_earned': float(earned),
            'letter': _letter(pct),
            'record_status': status,
        })
    return {'students': out, 'incomplete_records': incomplete}
