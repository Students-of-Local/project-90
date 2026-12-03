#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 699

FIRSTS = [
    'Mira', 'Jonas', 'Priya', 'Ellis', 'Willa', 'Samir', 'Noor', 'Caleb', 'Hana', 'Theo',
    'Lila', 'Owen', 'Ruth', 'Idris', 'Pavel', 'Greta', 'Nico', 'Sable', 'Yara', 'Hugo',
]
LASTS = [
    'Ostrowe', 'Hale', 'Nandakumar', 'Cho', 'Marlow', 'Haddad', 'Pell', 'Voss', 'Ivers', 'Brant',
    'Okonkwo', 'Keene', 'Dalmar', 'Quill', 'Soren', 'Adeyemi', 'Harlow', 'Phelan', 'Petrova', 'Walsh',
]
SITES = [
    'Cedar Hollow Early Childhood Center',
    'North Wharf Preschool',
    'Larkspur Early Learning School',
    'Milehouse Preschool',
    'Red Clover Early Childhood Center',
    'Stonebridge Preschool',
    'Little Harbor Early Education',
    'West Orchard Preschool',
    'Pinegate Early Childhood Center',
    'Kettle Ridge Preschool',
]
DISTRICTS = [
    'Rook School District',
    'Fenn School District',
    'Calder School District',
    'Ossian School District',
    'Bram School District',
    'Hester School District',
    'Quarry School District',
    'Silt School District',
    'Wend School District',
    'Plover School District',
]
TEACHERS = [
    'Helen Crowe',
    'Oscar Lind',
    'Nadia Feldman',
    'Chris Adelman',
    'Paula Greer',
    'Vincent Shaw',
    'Leah Ortega',
    'Martin Boyle',
    'Sylvia Kemp',
    'Andre Duarte',
]
ROOMS = [
    'Seedlings', 'Sprouts', 'Acorns', 'Willow', 'Maple',
    'Fern', 'Pebble', 'Harbor', 'Meadow', 'Birch',
]
MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]
IEP_STATUS = [
    'current', 'overdue', 'missing', 'current', 'overdue',
    'missing', 'overdue', 'current', 'missing', 'overdue',
]
CONSENT_STATUS = [
    'on_file', 'expired', 'missing', 'on_file', 'expired',
    'on_file', 'missing', 'expired', 'expired', 'on_file',
]
SERVICE_STATUS = [
    'complete', 'incomplete', 'incomplete', 'complete', 'incomplete',
    'complete', 'incomplete', 'complete', 'incomplete', 'complete',
]
IEP_CUES = {
    'current': ['IEP current', 'review on schedule'],
    'overdue': ['IEP overdue', 'review past due'],
    'missing': ['no IEP on file', 'IEP missing'],
}
CONSENT_CUES = {
    'on_file': ['consent on file', 'consent signed'],
    'missing': ['consent missing', 'no consent'],
    'expired': ['consent expired', 'consent lapsed'],
}
SERVICE_CUES = {
    'complete': ['service log complete', 'all sessions logged'],
    'incomplete': ['service log incomplete', 'sessions missing'],
}
ID_PREFIX = [
    'PS-', 'EC', 'PSEC-', 'S-', 'EARLY', 'CF-', 'SE', 'PK-', 'STU-', 'ID-',
]


def draw(seed, n, salt):
    base = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()
    mixed = hashlib.sha256((base + '-' + salt).encode()).hexdigest()
    return int(mixed[:16], 16)


def phrase_for(values, cues, i, value):
    prior = 0
    j = 0
    while j < i:
        if values[j % 10] == value:
            prior += 1
        j += 1
    return cues[value][prior % 2]


def numbers_for(seed, i):
    k = i % 10

    def r(salt, span):
        return draw(seed, i, salt) % span

    if k == 0:
        interval = 320 + r('interval', 80)
        days = 15 + r('days', 80)
        required = 24 + r('required', 20)
        logged = required
        need = 12 + r('need', 6)
        present = need - 1
        age = 4
    elif k == 1:
        interval = 365
        days = 1000 + r('days', 400)
        required = 30 + r('required', 20)
        logged = r('logged', 10)
        need = 15 + r('need', 5)
        present = r('present', need)
        age = 5
    elif k == 2:
        interval = 365
        days = 0
        required = 16 + r('required', 10)
        logged = 0
        need = 14 + r('need', 6)
        present = 0
        age = 3
    elif k == 3:
        interval = 180 + r('interval', 40)
        days = interval
        required = 10 + r('required', 15)
        logged = required + 3 + r('extra', 5)
        need = 9 + r('need', 5)
        present = need
        age = 4
    elif k == 4:
        interval = 200 + r('interval', 50)
        days = interval + 1
        required = 18 + r('required', 12)
        logged = 1 + r('logged', 5)
        need = 8 + r('need', 4)
        present = need + 2 + r('over', 3)
        age = 5
    elif k == 5:
        interval = 1000 + r('interval', 500)
        days = 20 + r('days', 30)
        required = 36
        logged = 36
        need = 13 + r('need', 5)
        present = need - 1
        age = 3
    elif k == 6:
        interval = 365
        days = 0
        required = 28 + r('required', 10)
        logged = r('logged', 8)
        need = 11 + r('need', 5)
        present = 2 + r('present', 4)
        age = 4
    elif k == 7:
        interval = 365
        days = 40 + r('days', 50)
        required = 8 + r('required', 10)
        logged = required
        need = 10 + r('need', 5)
        present = need
        age = 6
    elif k == 8:
        interval = 90
        days = 10 + r('days', 20)
        required = 6 + r('required', 6)
        logged = required + 4
        need = 16 + r('need', 4)
        present = 4
        age = 3
    else:
        interval = 120
        days = 200 + r('days', 40)
        required = 40 + r('required', 10)
        logged = required
        need = 18
        present = 18
        age = 5
    return {
        'age': age,
        'days': days,
        'interval': interval,
        'logged': logged,
        'required': required,
        'present': present,
        'need': need,
    }


def t0(v):
    text = '''{site}
{district}
State file-review jacket for preschool student records
The teacher maintains this jacket so the student records stay accurate as required by laws, including Part B of the Individuals with Disabilities Education Act.
Record date {date}. Class {room}. Case manager {teacher}.
A monitor from the state education agency reads the jacket, the consent card, the service tally, and the field inventory, then hands the file back to the classroom.
Speech-language notes and occupational therapy notes stay clipped as one tally.
The folder tab lists the student as {name} with district identifier {sid}.
Age in whole years at the record date is {age}.
The jacket is stamped {iep}.
Days from the last IEP review to the record date: {days}.
Required review interval in days: {interval}.
The consent card reads {consent}.
The service tally reads {svc}.
Service sessions with a log entry: {logged}.
Service sessions the IEP requires: {required}.
Required record fields filled in: {present}.
Record fields the legal list requires: {need}.
{teacher} signs the jacket and returns it to the cabinet in {room}.'''
    return text.format(**v)


def t1(v):
    text = '''District policy checklist
{site} keeps this checklist inside the preschool student records for {district}.
District policies require the teacher to maintain complete student records, and {teacher} updates this copy for the {room} class.
Record date {date}. The checklist is the working page in front of the provider notes.
Speech-language and occupational therapy stay on one combined tally, and that tally is what the teacher updates between policy checks.
Service tally reads {svc}.
Sessions with a log entry: {logged}.
Sessions the IEP requires: {required}.
Required record fields filled in: {present}.
Record fields the policy list requires: {need}.
The student on this checklist is {name}, district identifier {sid}, age in whole years at the record date {age}.
Consent card reads {consent}.
IEP jacket reads {iep}.
Days from the last IEP review to the record date: {days}.
Required review interval in days: {interval}.
When a new provider note arrives, {teacher} updates the tally before the folder goes back to the cabinet.'''
    return text.format(**v)


def t2(v):
    text = '''Office memo
To {teacher}, preschool records, {site}, {district}.
Memo date {date}. Class {room}.
Administrative regulations require the teacher to maintain accurate and complete student records. This memo is the cover kept on the cumulative file while that duty is carried out.
It is a records memo, and it is not a progress report.
Required record fields filled in: {present}. Record fields the regulation list requires: {need}.
The consent entry reads {consent}.
Please file provider notes behind this memo. The classroom keeps the working copy, and the records room keeps the second copy.
Student {name}, district identifier {sid}, is age {age} in whole years at the record date.
The combined speech-language and occupational therapy log reads {svc}. Sessions with a log entry: {logged}. Sessions the IEP requires: {required}.
The IEP cover reads {iep}. Days from the last IEP review to the record date: {days}. Required review interval in days: {interval}.
Leave the set in the {room} cabinet when the memo is filed.'''
    return text.format(**v)


def t3(v):
    text = '''Weekly service cover
{site}, {district}. Week ending {date}.
{teacher} maintains this cover so the preschool student records stay accurate as required by laws.
Class {room}. The cover is clipped to the cumulative folder until the week ends, then it is filed behind the face sheet.
District identifier {sid} sits on the line above the student name {name}.
Age in whole years at the record date: {age}.
The combined speech-language and occupational therapy log reads {svc}.
Sessions with a log entry: {logged}. Sessions the IEP requires: {required}.
The review clock on the cover reads {iep}.
Days from the last IEP review to the record date: {days}.
Required review interval in days: {interval}.
Consent strip reads {consent}.
Required record fields filled in: {present}. Record fields the legal list requires: {need}.
The clipboard copy moves into the cabinet at the end of the week.'''
    return text.format(**v)


def t4(v):
    text = '''Transfer note
{site}, {district}, record date {date}.
{teacher} maintains complete student records under district policies while the child moves into the {room} class.
The receiving teacher gets the consent card, the combined service log, and the field inventory in one envelope. Test scores are not in the envelope.
Required record fields filled in: {present}. Record fields the policy list requires: {need}.
Consent card reads {consent}.
Service log mark reads {svc}.
Sessions with a log entry: {logged}. Sessions the IEP requires: {required}.
Student name {name}. District identifier {sid}. Age in whole years at the record date: {age}.
IEP mark reads {iep}.
Days from the last IEP review to the record date: {days}.
Required review interval in days: {interval}.
Speech-language and occupational therapy share the session counts on this note.'''
    return text.format(**v)


def t5(v):
    text = '''Team minutes, file portion
{site} hosted the preschool team for {district} on {date}.
Chair {teacher}. Class {room}.
The minutes state how the teacher will maintain accurate student records and complete student records under the administrative regulations.
The team did not change placement. The team opened the cumulative file and read the student records into the minutes.
Field inventory: required record fields filled in {present}, and record fields the regulation list requires {need}.
The consent card was read as {consent}.
The folder names {name}, district identifier {sid}, age in whole years at the record date {age}.
The service log was read as {svc}.
Sessions with a log entry: {logged}. Sessions the IEP requires: {required}.
Speech-language and occupational therapy use that single pair of session figures.
The IEP jacket was read as {iep}.
Days from the last IEP review to the record date: {days}.
Required review interval in days: {interval}.
The file returns to the {room} cabinet when the meeting ends.'''
    return text.format(**v)


def t6(v):
    text = '''Records room return
{site} returned a folder to {teacher} for the {room} class on {date}.
{district} sent the folder back with the classroom copy of the student records.
The laws that govern preschool files require the teacher to maintain accurate student records. The clerk compared the folder with the legal list and returned this slip with the file.
IEP clock: days from the last IEP review to the record date are {days}, the required review interval in days is {interval}, and the jacket reads {iep}.
Consent line reads {consent}.
Service line reads {svc}. Sessions with a log entry: {logged}. Sessions the IEP requires: {required}.
Speech-language and occupational therapy are combined on that service line.
Field line: required record fields filled in {present}, record fields the legal list requires {need}.
The tab names the student {name}, district identifier {sid}, age in whole years at the record date {age}.
Send the folder back to the records room after the classroom update. This slip stays in the file.'''
    return text.format(**v)


def t7(v):
    text = '''Quarterly records certification
{teacher} certifies the {room} folder at {site} on {date} for {district}.
District policies say the teacher maintains complete student records for each preschool child, including a child who remains on the preschool caseload.
This certification is the page the teacher maintains for that duty, and it stays in the cumulative file for the quarter.
Certified student {name}, district identifier {sid}, age in whole years at the record date {age}.
Certified IEP line reads {iep}. Days from the last IEP review to the record date: {days}. Required review interval in days: {interval}.
Certified consent line reads {consent}.
Certified service line reads {svc}. Sessions with a log entry: {logged}. Sessions the IEP requires: {required}.
Speech-language and occupational therapy are covered together by those session figures.
Required record fields filled in: {present}. Record fields the policy list requires: {need}.
The cumulative file remains the student records after this page is entered.'''
    return text.format(**v)


def t8(v):
    text = '''Census register, one expanded row
{district} posted the preschool census at {site} on {date}.
Administrative regulations direct {teacher} to maintain accurate student records when a register row is posted.
Only the {room} row is copied here. Rows for other classes stay on the paper register in the office.
The office keeps the full paper register. This extract is the row the teacher maintains in the classroom folder.
Consent cell: {consent}.
Service cell: {svc}.
Sessions with a log entry: {logged}.
Sessions the IEP requires: {required}.
Speech-language and occupational therapy share the two session cells.
Required record fields filled in: {present}.
Record fields the regulation list requires: {need}.
Student cell: {name}.
Identifier cell: {sid}.
Age in whole years at the record date: {age}.
IEP cell: {iep}.
Days from the last IEP review to the record date: {days}.
Required review interval in days: {interval}.
{teacher} initials the row after checking it against the cumulative folder.'''
    return text.format(**v)


def t9(v):
    text = '''Three-tab compliance packet
{site}, {district}, class {room}, record date {date}, teacher {teacher}.
Maintain accurate and complete student records as required by laws, district policies, or administrative regulations.
The three tabs are one packet. Read them together before the packet goes into the cumulative folder.
Tab A covers the laws.
Student {name}, district identifier {sid}, age in whole years at the record date {age}.
IEP statement reads {iep}.
Days from the last IEP review to the record date: {days}.
Required review interval in days: {interval}.
Tab B covers the district policies.
Consent statement reads {consent}.
Service statement reads {svc}.
Sessions with a log entry: {logged}.
Sessions the IEP requires: {required}.
Speech-language and occupational therapy share the session figures on this tab.
Tab C covers the administrative regulations.
Required record fields filled in: {present}.
Record fields the regulation list requires: {need}.
{teacher} updates the tab that changed and leaves the packet in the folder.'''
    return text.format(**v)


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]


def build(seed, i):
    k = i % 10
    nums = numbers_for(seed, i)
    iep_status = IEP_STATUS[k]
    consent_status = CONSENT_STATUS[k]
    service_status = SERVICE_STATUS[k]
    name = FIRSTS[i % len(FIRSTS)] + ' ' + LASTS[(i + draw(seed, i, 'ln')) % len(LASTS)]
    sid_n = 10000 + (draw(seed, i, 'sid') % 90000)
    sid = ID_PREFIX[k] + f'{sid_n:05d}'
    month = MONTHS[draw(seed, i, 'month') % len(MONTHS)]
    date = month + ' 2026'
    view = {
        'site': SITES[draw(seed, i, 'site') % len(SITES)],
        'district': DISTRICTS[draw(seed, i, 'dist') % len(DISTRICTS)],
        'teacher': TEACHERS[draw(seed, i, 'teacher') % len(TEACHERS)],
        'room': ROOMS[draw(seed, i, 'room') % len(ROOMS)],
        'date': date,
        'name': name,
        'sid': sid,
        'age': str(nums['age']),
        'iep': phrase_for(IEP_STATUS, IEP_CUES, i, iep_status),
        'days': str(nums['days']),
        'interval': str(nums['interval']),
        'consent': phrase_for(CONSENT_STATUS, CONSENT_CUES, i, consent_status),
        'svc': phrase_for(SERVICE_STATUS, SERVICE_CUES, i, service_status),
        'logged': str(nums['logged']),
        'required': str(nums['required']),
        'present': str(nums['present']),
        'need': str(nums['need']),
    }
    facts = {
        'student': {
            'student_name': name,
            'student_id': sid,
            'age_years': nums['age'],
        },
        'iep': {
            'iep_status': iep_status,
            'days_since_iep_review': nums['days'],
            'review_interval_days': nums['interval'],
        },
        'consent': {
            'consent_status': consent_status,
        },
        'services': {
            'service_log_status': service_status,
            'sessions_logged': nums['logged'],
            'sessions_required': nums['required'],
        },
        'record_fields': {
            'fields_present': nums['present'],
            'fields_required': nums['need'],
        },
    }
    text = TEMPLATES[k](view)
    return facts, text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = parser.parse_args()
    for n in range(args.per_task):
        facts, text = build(args.seed, n)
        row = {
            'id': 'v-s0699-' + f'{n:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        }
        sys.stdout.write(json.dumps(row) + chr(10))


if __name__ == '__main__':
    main()
