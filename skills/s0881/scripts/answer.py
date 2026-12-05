"""Answer key for s0881: build the shift report from facts."""
from __future__ import annotations

SECTION = {
    'patrol': 'daily_activity',
    'visitor_sign_in': 'daily_activity',
    'equipment_check': 'daily_activity',
    'equipment_damage': 'irregularity',
    'property_damage': 'irregularity',
    'theft': 'irregularity',
    'unauthorized_person': 'irregularity',
    'unusual_occurrence': 'irregularity',
}


def answer(facts):
    entries = []
    activities = 0
    irregularities = 0
    for e in facts['entries']:
        section = SECTION[e['event_type']]
        if section == 'daily_activity':
            activities += 1
        else:
            irregularities += 1
        entries.append({
            'time': e['time'],
            'location': e['location'],
            'event_type': e['event_type'],
            'section': section,
        })
    return {
        'officer': facts['officer'],
        'site': facts['site'],
        'shift_date': facts['shift_date'],
        'entries': entries,
        'activity_count': activities,
        'irregularity_count': irregularities,
        'incident_report_required': 'yes' if irregularities > 0 else 'no',
    }
