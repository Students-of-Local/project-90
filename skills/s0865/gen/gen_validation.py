import argparse
import hashlib
import json
import sys

FACILITIES = [
    'Northgate Comparative Medicine Facility',
    'Cedar Hollow Animal Research Center',
    'Maple Ridge Veterinary Study Unit',
    'Harborview Laboratory Animal Facility',
    'Pinecrest Biomedical Animal Center',
    'Stonebridge Comparative Care Unit',
    'Willow Creek Animal Research Facility',
    'Fairhaven Veterinary Laboratory',
    'Brookfield Animal Study Center',
    'Lakeshore Comparative Medicine Unit',
    'Redwood Animal Care Facility',
    'Meadow Park Research Animal Center',
    'Silverline Veterinary Study Facility',
    'Foxglove Laboratory Animal Unit',
    'Clearwater Comparative Research Center',
    'Ashford Animal Care Laboratory',
    'Greenfield Veterinary Research Unit',
    'Hillcrest Animal Study Facility',
    'Riverbend Comparative Care Center',
    'Summit Laboratory Animal Facility'
]

DATES = [
    '2024-01-05', '2024-01-19', '2024-02-02', '2024-02-16', '2024-03-01',
    '2024-03-15', '2024-04-03', '2024-04-18', '2024-05-06', '2024-05-20',
    '2024-06-07', '2024-06-21', '2024-07-04', '2024-07-19', '2024-08-02',
    '2024-08-16', '2024-09-06', '2024-09-20', '2024-10-04', '2024-10-18'
]

ANIMALS = [12, 48, 7, 120, 1200, 36, 5, 88, 240, 19, 64, 9, 310, 27, 150, 3, 72, 45, 18, 96]
RECORDED = [0, 1, 12, 36, 48, 120, 7, 240, 5, 88, 19, 64, 9, 310, 27, 150, 3, 72, 45, 18]
MISSING = [0, 1, 2, 7, 12, 3, 0, 5, 9, 4, 6, 8, 1, 11, 2, 13, 0, 4, 7, 3]

RECORD_PATTERN = ['care_report', 'research_update', 'clerical_total', 'care_report', 'research_update', 'clerical_total', 'care_report', 'research_update', 'clerical_total', 'care_report']

def fmt(n):
    return f'{n:,}'

def cue_for(rt, d):
    if rt == 'care_report':
        return ['care report', 'daily report'][d[0] % 2]
    if rt == 'research_update':
        return ['research record', 'study record'][d[1] % 2]
    return ['clerical', 'total'][d[2] % 2]

def template(n, f, c):
    fac = f['facility']
    dt = f['sign_off_date']
    a = fmt(f['animal_count'])
    r = fmt(f['entries_recorded'])
    m = fmt(f['entries_missing'])
    if n == 0:
        return f'''MEMORANDUM
To: Animal Care Committee
From: {fac} husbandry desk
Date signed off: {dt}
Subject: {c} for the week

The {fac} log lists {a} animals housed. The shift recorder entered {r} care entries; {m} expected care entries were not recorded. Please file this {c} with the facility binder.'''
    if n == 1:
        return f'''{fac} — {c} worksheet
Signed off: {dt}

| Section | Count |
|---|---|
| Animals housed | {a} |
| Care entries recorded | {r} |
| Expected entries not recorded | {m} |

Prepared by the {fac} records desk.'''
    if n == 2:
        return f'''From: records desk
Subject: {c} filing

{fac} signed off the attached log on {dt}. The log covers {a} animals. It shows {r} recorded care entries and {m} expected entries not recorded. Return the signed {c} to the main office.'''
    if n == 3:
        return f'''REGISTER EXTRACT
Facility: {fac}
Sign-off: {dt}
Line 14: {c} — animals housed {a}; entries recorded {r}; entries not recorded {m}.
Clerk initials: AB'''
    if n == 4:
        return f'''{fac} closed its {c} on {dt}. The animal room census was {a}. Care staff logged {r} entries, and {m} expected entries remained unrecorded. The supervisor filed the paperwork.'''
    if n == 5:
        return f'''FORM AC-7
Facility name: {fac}
Date signed off: {dt}
Type of filing: {c}
Animals in housing: {a}
Care entries recorded: {r}
Expected care entries not recorded: {m}
The attending caretaker completed this form after the morning rounds.'''
    if n == 6:
        return f'''PACKET COVER SHEET
{fac}
Sign-off date {dt}
Enclosure: {c}
Census: {a} animals housed
Entries recorded: {r}
Expected entries not recorded: {m}
Routing: file with compliance.'''
    if n == 7:
        return f'''{fac} DAILY LOG
Date signed off: {dt}
Filing: {c}

06:00 census {a} animals
07:30 recorded entries {r}
08:00 expected entries not recorded {m}

Initials: JD'''
    if n == 8:
        return f'''Export from {fac} records system
Generated for sign-off {dt}
Report class: {c}
Field A animals_housed = {a}
Field B entries_recorded = {r}
Field C entries_missing = {m}
The export was attached to the weekly packet.'''
    return f'''Handover note — {fac}
Signed off {dt}
The {c} packet is ready. Census sheet says {a} animals. The care log has {r} entries recorded and {m} expected entries not recorded. Please pass to the next shift.'''

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, default=10)
    args = p.parse_args()
    for n in range(args.per_task):
        d = hashlib.sha256(f'{args.seed}-{n}'.encode()).digest()
        fac = FACILITIES[(n + d[0]) % len(FACILITIES)]
        dt = DATES[(n + d[3]) % len(DATES)]
        a = ANIMALS[(n + d[4]) % len(ANIMALS)]
        r = RECORDED[(n + d[5]) % len(RECORDED)]
        m = MISSING[(n + d[6]) % len(MISSING)]
        rt = RECORD_PATTERN[n % len(RECORD_PATTERN)]
        cue = cue_for(rt, d)
        facts = {'facility': fac, 'record_type': rt, 'animal_count': a, 'entries_recorded': r, 'entries_missing': m, 'sign_off_date': dt}
        inp = template(n, facts, cue)
        row = {'id': f'v-865-{n:02d}', 'sample_no': 865, 'input': inp, 'facts': facts}
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + '\n')

if __name__ == '__main__':
    main()
