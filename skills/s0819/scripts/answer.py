from __future__ import annotations

import calendar
from datetime import date

INTERVALS = {
    'adult_prophy': 6,
    'perio_maintenance': 3,
    'high_caries_risk': 4,
    'annual_exam': 12,
}


def _parse(s):
    y, m, d = str(s).strip().split('-')
    return date(int(y), int(m), int(d))


def _add_months(d, n):
    total = d.year * 12 + (d.month - 1) + n
    y, m0 = divmod(total, 12)
    m = m0 + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return date(y, m, day)


def answer(facts):
    report = _parse(facts['report_date'])
    out = []
    for p in facts['patients']:
        months = INTERVALS[p['recall_type']]
        due = _add_months(_parse(p['last_visit_date']), months)
        booked = p['appointment'] == 'booked'
        delta = (report - due).days
        reminders = int(p['reminders_sent'])
        if booked:
            status = 'scheduled'
            days_over = 0
            action = 'no_action'
        elif delta > 365:
            status = 'inactive'
            days_over = delta
            action = 'move_to_inactive'
        elif delta > 0:
            status = 'overdue'
            days_over = delta
            if reminders <= 0:
                action = 'send_reminder'
            elif reminders == 1:
                action = 'phone_call'
            else:
                action = 'send_final_letter'
        elif delta >= -30:
            status = 'due_soon'
            days_over = 0
            action = 'send_reminder'
        else:
            status = 'not_due'
            days_over = 0
            action = 'no_action'
        out.append({
            'patient_name': p['patient_name'],
            'interval_months': months,
            'due_date': due.isoformat(),
            'days_overdue': days_over,
            'status': status,
            'action': action,
        })
    return {'patients': out}
