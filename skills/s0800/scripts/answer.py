# Answer key for s0800: neurodiagnostic report submission record.
from datetime import date, timedelta
from fractions import Fraction

UPPER = ('distal_latency', 'f_wave_latency')
REPORTABLE = ('seizure', 'epileptiform_activity', 'slowing')
OFFSET = {'stat': 0, 'expedited': 1, 'routine': 3}


def _grade(parameter, value, limit):
    v = Fraction(str(value))
    lim = Fraction(str(limit))
    if parameter in UPPER:
        gap = v - lim
    else:
        gap = lim - v
    if gap <= 0:
        return 'normal'
    if lim <= 0:
        return 'severe'
    ratio = gap / lim
    if ratio <= Fraction(1, 5):
        return 'mild'
    if ratio <= Fraction(1, 2):
        return 'moderate'
    return 'severe'


def answer(facts):
    measurements = []
    for m in facts['measurements']:
        measurements.append({'site': m['site'], 'grade': _grade(m['parameter'], m['value'], m['limit'])})
    events = []
    for e in facts['events']:
        events.append({'clock_time': e['clock_time'], 'reportable': 'yes' if e['category'] in REPORTABLE else 'no'})
    abnormal = sum(1 for m in measurements if m['grade'] != 'normal')
    reportable = sum(1 for e in events if e['reportable'] == 'yes')
    artifacts = sum(1 for e in facts['events'] if e['category'] == 'artifact')
    seizure = any(e['category'] == 'seizure' for e in facts['events'])
    if seizure:
        overall = 'critical'
    elif abnormal > 0 or reportable > 0:
        overall = 'abnormal'
    else:
        overall = 'normal'
    if overall == 'critical':
        priority = 'stat'
    elif overall == 'abnormal' or facts['order_urgency'] == 'urgent':
        priority = 'expedited'
    else:
        priority = 'routine'
    if overall == 'critical':
        via = 'phone_and_ehr'
    else:
        via = facts['preferred_delivery']
    due = date.fromisoformat(facts['study_date']) + timedelta(days=OFFSET[priority])
    return {
        'accession_no': facts['accession_no'],
        'patient_id': facts['patient_id'],
        'ordering_physician': facts['ordering_physician'],
        'reading_physician': facts['reading_physician'],
        'send_to': 'reading_physician' if facts['study_type'] == 'EEG' else 'ordering_physician',
        'measurements': measurements,
        'events': events,
        'abnormal_count': abnormal,
        'reportable_event_count': reportable,
        'study_quality': 'limited' if artifacts >= 3 else 'adequate',
        'overall_impression': overall,
        'priority': priority,
        'submit_via': via,
        'report_due': due.isoformat(),
    }
