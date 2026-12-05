import argparse
import hashlib
import json

SAMPLE_NO = 772

FIRST = ['Avery', 'Blake', 'Cameron', 'Dakota', 'Ellis', 'Finley', 'Gray', 'Harper', 'Indigo', 'Jordan', 'Kai', 'Logan']
LAST = ['Mercer', 'Quill', 'Rowe', 'Sable', 'Tate', 'Underwood', 'Vale', 'Wren', 'Yarrow', 'Zane', 'Ash', 'Birch']

MEDS = [
    'Lisinopril 10 mg tablet',
    'Metformin 500 mg tablet',
    'Atorvastatin 20 mg tablet',
    'Amoxicillin 500 mg capsule',
    'Albuterol 90 mcg inhaler',
    'Omeprazole 20 mg capsule',
    'Losartan 50 mg tablet',
    'Gabapentin 300 mg capsule',
    'Sertraline 50 mg tablet',
    'Levothyroxine 75 mcg tablet',
    'Amlodipine 5 mg tablet',
    'Hydrochlorothiazide 25 mg tablet',
    'Montelukast 10 mg tablet',
    'Pantoprazole 40 mg tablet',
    'Escitalopram 10 mg tablet',
    'Rosuvastatin 10 mg tablet',
    'Metoprolol succinate 25 mg tablet',
    'Furosemide 20 mg tablet',
    'Prednisone 10 mg tablet',
    'Cetirizine 10 mg tablet',
    'Fluticasone propionate 50 mcg nasal spray',
    'Insulin glargine 100 units/mL injection',
    'Warfarin 5 mg tablet',
    'Clopidogrel 75 mg tablet'
]

STATUS_CUES = {
    'new_patient': ['new patient', 'first visit', 'create new profile'],
    'existing_patient': ['existing patient', 'established patient', 'update profile']
}

ON_CUES = {
    'yes': ['on current profile', 'already listed'],
    'no': ['missing from profile', 'not yet listed']
}

ACT_CUES = {
    'new_rx': ['new Rx', 'new prescription', 'refill filled'],
    'stop': ['discontinued', 'D/C', 'stopped by prescriber'],
    'no_change': ['no change', 'no activity']
}

def digest(seed, *parts):
    raw = seed + '|' + '|'.join(str(p) for p in parts)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()

def choose(seed, parts, seq):
    return seq[int(digest(seed, *parts)[:8], 16) % len(seq)]

def render(template, patient, dob, status_cue, meds):
    if template == 0:
        lines = ['PATIENT PROFILE WORKSHEET', 'Name: ' + patient, 'DOB: ' + dob, 'Status: ' + status_cue, '', 'Medication reconciliation', 'Drug | Profile | Today']
        for m in meds:
            lines.append('{} | {} | {}'.format(m['name'], m['on_cue'], m['act_cue']))
    elif template == 1:
        lines = ['MEDICATION RECONCILIATION FORM', 'Patient: ' + patient, 'Date of birth: ' + dob, status_cue, '', 'Today activity | Drug (strength/form) | Profile status']
        for m in meds:
            lines.append('{} | {} | {}'.format(m['act_cue'], m['name'], m['on_cue']))
    elif template == 2:
        lines = ['PHARMACY INTAKE PACKET', 'Worksheet header', patient, dob, status_cue, '', 'Current medication list review (order as listed)', 'Profile | Drug | Activity']
        for m in meds:
            lines.append('{} | {} | {}'.format(m['on_cue'], m['name'], m['act_cue']))
    elif template == 3:
        lines = ['PROFILE MAINTENANCE SHEET', patient + '  ' + dob, status_cue, '', 'Rows below are in worksheet order.', 'Activity | Profile | Medication']
        for m in meds:
            lines.append('{} | {} | {}'.format(m['act_cue'], m['on_cue'], m['name']))
    elif template == 4:
        lines = ['PATIENT MEDICATION WORKSHEET', 'Header: ' + patient + ' / ' + dob, status_cue, '', 'Medication | Today activity | On profile']
        for m in meds:
            lines.append('{} | {} | {}'.format(m['name'], m['act_cue'], m['on_cue']))
    elif template == 5:
        lines = ['RECONCILIATION WORKSHEET', 'Name ' + patient, 'DOB ' + dob, status_cue, '', 'Line | Drug | Profile | Activity']
        for k, m in enumerate(meds):
            lines.append('{}. {} | {} | {}'.format(k + 1, m['name'], m['on_cue'], m['act_cue']))
    elif template == 6:
        lines = ['PHARMACY PROFILE UPDATE', 'Patient header: ' + patient + '; DOB ' + dob, status_cue, '', 'Medication list (worksheet order)', 'On profile | Activity | Drug']
        for m in meds:
            lines.append('{} | {} | {}'.format(m['on_cue'], m['act_cue'], m['name']))
    elif template == 7:
        lines = ['INTAKE WORKSHEET', patient, 'Date of birth ' + dob, status_cue, '', 'Drug | On profile | Today']
        for m in meds:
            lines.append('{} | {} | {}'.format(m['name'], m['on_cue'], m['act_cue']))
    elif template == 8:
        lines = ['MEDICATION LIST RECONCILIATION', 'Patient: ' + patient, 'DOB: ' + dob, status_cue, '', 'Activity | Drug | Profile']
        for m in meds:
            lines.append('{} | {} | {}'.format(m['act_cue'], m['name'], m['on_cue']))
    else:
        lines = ['PATIENT PROFILE / MEDS', patient + ' | ' + dob, status_cue, '', 'Profile | Drug | Activity']
        for m in meds:
            lines.append('{} | {} | {}'.format(m['on_cue'], m['name'], m['act_cue']))
    return '\n'.join(lines)

def make_row(seed, i, n):
    off = int(digest(seed, 'nameoff')[:8], 16)
    first = FIRST[(off + i) % len(FIRST)]
    last = LAST[(off * 3 + i * 5) % len(LAST)]
    patient = first + ' ' + last
    y = 1945 + int(digest(seed, 'dob', i)[:8], 16) % 55
    m = 1 + int(digest(seed, 'dobm', i)[8:12], 16) % 12
    d = 1 + int(digest(seed, 'dobd', i)[12:16], 16) % 28
    dob = '{:04d}-{:02d}-{:02d}'.format(y, m, d)
    status_off = int(digest(seed, 'statusoff')[:8], 16)
    status = ['new_patient', 'existing_patient'][(i + status_off) % 2]
    count = 2 + int(digest(seed, 'count', i)[:8], 16) % 7
    all_idx = list(range(len(MEDS)))
    all_idx.sort(key=lambda j: digest(seed, 'med', i, j))
    med_indices = all_idx[:count]
    meds = []
    act_off = int(digest(seed, 'actoff')[:8], 16)
    for k, mi in enumerate(med_indices):
        name = MEDS[mi]
        if status == 'new_patient':
            on = 'no'
        else:
            on = 'yes' if (i + k) % 3 != 0 else 'no'
        act = ['new_rx', 'stop', 'no_change'][(i * 3 + k + act_off) % 3]
        on_cue = choose(seed, ('on', i, k), ON_CUES[on])
        act_cue = choose(seed, ('act', i, k), ACT_CUES[act])
        meds.append({'name': name, 'on_profile': on, 'activity': act, 'on_cue': on_cue, 'act_cue': act_cue})
    status_cue = choose(seed, ('status', i), STATUS_CUES[status])
    text = render(i % 10, patient, dob, status_cue, meds)
    facts = {'patient_name': patient, 'date_of_birth': dob, 'profile_status': status, 'medications': []}
    for m in meds:
        facts['medications'].append({'name': m['name'], 'on_profile': m['on_profile'], 'activity': m['activity']})
    rid = 'v-' + digest(seed, 'id', i)[:12] + '-' + '{:02d}'.format(i)
    return {'id': rid, 'sample_no': SAMPLE_NO, 'input': text, 'facts': facts}

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    for i in range(args.per_task):
        print(json.dumps(make_row(args.seed, i, args.per_task), ensure_ascii=False))
