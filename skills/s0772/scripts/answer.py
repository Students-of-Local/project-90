from datetime import date, timedelta


def _d(s):
    return date.fromisoformat(str(s).strip())


def answer(facts):
    on_file = {str(x).strip().lower() for x in facts['profile_meds']}
    allergies = {str(x).strip().lower() for x in facts['allergies']}
    as_of = _d(facts['as_of_date'])
    meds = []
    active = 0
    for m in facts['medications']:
        due = _d(m['fill_date']) + timedelta(days=int(m['days_supply']))
        listed = str(m['drug']).strip().lower() in on_file
        if m['event'] == 'discontinued':
            action = 'remove' if listed else 'skip'
            status = 'inactive'
        else:
            action = 'update' if listed else 'add'
            status = 'lapsed' if (as_of - due).days > 30 else 'active'
        if status == 'active':
            active += 1
        flag = 'review' if str(m['ingredient']).strip().lower() in allergies else 'none'
        meds.append({
            'drug': m['drug'],
            'strength': m['strength'],
            'action': action,
            'status': status,
            'refill_due': due.isoformat(),
            'allergy_flag': flag,
        })
    return {
        'patient_name': facts['patient_name'],
        'date_of_birth': _d(facts['date_of_birth']).isoformat(),
        'profile_action': 'establish' if facts['profile_on_file'] == 'no' else 'maintain',
        'allergies': list(facts['allergies']),
        'medications': meds,
        'active_count': active,
    }
