#!/usr/bin/env python3
'''Answer key for s0882: decide and price a license/permit issuance.'''
from datetime import date, timedelta

FEES = {
    'fishing_license_annual': (25, 60),
    'fishing_license_3day': (10, 20),
    'hunting_license': (30, 150),
    'trapping_permit': (40, 200),
    'game_transport_permit': (10, 10),
}
MIN_AGE = {'hunting_license': 12, 'trapping_permit': 14}


def answer(facts):
    doc = facts['document_requested']
    age = int(facts['age'])
    res = facts['residency']
    d = date.fromisoformat(facts['date_received'])
    decision = 'issue'
    if facts['record_status'] == 'revoked':
        decision = 'deny_revoked'
    elif doc.startswith('fishing'):
        if age < 16:
            decision = 'no_license_needed'
    elif doc in MIN_AGE:
        if age < MIN_AGE[doc]:
            decision = 'deny_under_age'
        elif age <= 39 and facts['safety_certificate'] == 'no':
            decision = 'deny_no_safety_certificate'
    fee = 0
    valid = []
    if decision == 'issue':
        fee = FEES[doc][0 if res == 'resident' else 1]
        if doc == 'fishing_license_annual' and res == 'resident' and age >= 65:
            fee = 10
        if doc == 'fishing_license_3day':
            end = d + timedelta(days=2)
        elif doc == 'game_transport_permit':
            end = d + timedelta(days=30)
        else:
            end = date(d.year, 12, 31)
        valid = [end.isoformat()]
    return {
        'holder_name': facts['applicant_name'],
        'date_received': facts['date_received'],
        'form_number': facts['next_form_number'],
        'document': doc,
        'decision': decision,
        'fee_usd': fee,
        'valid_through': valid,
    }
