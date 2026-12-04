'''Blind validation packets for protocol scheduling.'''
import argparse
import datetime
import hashlib
import json
import sys


SAMPLE_NO = 55
LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
SITES = [
    'Cedar Annex Clinic',
    'Harbor Research Unit',
    'North Plaza CRC',
    'Lakeside Study Center',
    'Maple Ward Office',
    'Quarry Hill Clinic',
    'Redwood Unit',
    'Westbrook Coordinating Desk',
    'Orchard Study Suite',
    'Pine Street Research Floor',
]
PROTOCOLS = [
    'CEDAR-LIVER',
    'HARBOR-CARDIO',
    'MAPLE-IMMUNO',
    'ORCHARD-METAB',
    'QUARRY-PULM',
    'REDBUD-RENAL',
    'SILVER-NEURO',
    'WEST-ENDO',
    'NORTH-DERM',
    'LAKESIDE-GI',
]
PLANS = [
    ['clinic_visit', 'procedure', 'inpatient_stay'],
    ['procedure', 'clinic_visit', 'inpatient_stay'],
    ['inpatient_stay', 'clinic_visit', 'procedure'],
    ['clinic_visit', 'procedure', 'clinic_visit', 'inpatient_stay'],
    ['clinic_visit', 'procedure', 'inpatient_stay', 'procedure'],
    ['procedure', 'inpatient_stay', 'clinic_visit'],
    ['clinic_visit', 'inpatient_stay', 'procedure', 'clinic_visit'],
    ['inpatient_stay', 'procedure', 'clinic_visit'],
    ['clinic_visit', 'clinic_visit', 'procedure', 'inpatient_stay'],
    ['procedure', 'clinic_visit', 'inpatient_stay', 'clinic_visit'],
]
POOLS = {
    'clinic_visit': [
        'Early Follow-up',
        'End of Study Review',
        'Vitals Recheck',
        'Questionnaire Session',
        'Interim Exam',
        'Symptom Review',
        'Labs and Exam',
        'Physical Assessment',
        'Medication Review',
        'Final Closeout',
    ],
    'procedure': [
        'Liver Biopsy',
        'Cardiac MRI',
        'Skin Punch',
        'Lumbar Puncture',
        'Endoscopy',
        'Bone Marrow Collection',
        'Tumor Imaging',
        'Renal Ultrasound',
        'Pulmonary Function Test',
        'Glucose Clamp',
    ],
    'inpatient_stay': [
        'Observation Stay',
        'Telemetry Hold',
        'Washout Housing',
        'Overnight Monitoring',
        'Recovery Bed',
        'Dosing Residence',
        'Serial Draw Housing',
        'Controlled Setting',
    ],
}
CUES = {
    'clinic_visit': ('clinic visit', 'outpatient visit'),
    'procedure': ('procedure',),
    'inpatient_stay': ('inpatient stay', 'admission'),
}
ORDERS = [
    ('cal', 'sched', 'face'),
    ('sched', 'cal', 'face'),
    ('face', 'sched', 'cal'),
    ('sched', 'face', 'cal'),
    ('cal', 'face', 'sched'),
    ('face', 'cal', 'sched'),
    ('sched', 'face', 'cal'),
    ('cal', 'face', 'sched'),
    ('face', 'cal', 'sched'),
    ('sched', 'cal', 'face'),
]
CAL_HEADERS = [
    'Site closure list, printed in calendar order:',
    'Dates the site cannot schedule anything, in the order kept on the calendar:',
    'Facilities closure dates, top to bottom as listed:',
    'Do not book these dates, and keep the printed order:',
    'Blocked dates from the site calendar, in listed order:',
    'The room calendar is closed on these dates, in order:',
    'Facilities memo, closure dates in the order given:',
    'Dark dates on the bed board, listed in order:',
    'Closure dates attached by facilities, in calendar order:',
    'Dates closed to scheduling, copied in listed order:',
]
SCHED_HEADERS = [
    'Schedule of assessments, in protocol order:',
    'Assessments to book, in the order listed in the protocol:',
    'Protocol rows follow in listed order.',
    'Apply the following assessments in order.',
    'Assessment list, kept in protocol order:',
    'Rows on this ticket, top to bottom, follow the protocol order.',
    'Visit rows in protocol order:',
    'Board rows in protocol order:',
    'Schedule rows in the order the protocol lists them:',
    'Plan these rows in protocol order:',
]
NOTES = [
    'Book each assessment below in listed order. If the target day is closed, slide within the allowance and stay off the closure list. Hold a bed only when the row lists overnight nights.',
    'These rows are the whole demand from the schedule of assessments. Slide off a blocked target only as far as the allowance permits.',
    'Transcribed assessments follow. Keep every booking inside its allowance and off the closure dates.',
    'Apply the rows in order. A closure date removes that calendar day even when it is the target study day.',
    'Read each row as a register line. The allowance is the only room to move, and closure dates stay empty.',
    'Work the rows from top to bottom. Do not place a visit or an overnight night on a closure date.',
    'Book the rows in protocol order. Count the target from the baseline date, then move only inside the allowance.',
    'Post the rows onto the board. A stay holds the overnight nights printed on that row, starting on the booked date.',
    'Copy the rows into the booking log in the same order. Skip closure dates. Stay inside the printed allowance.',
    'Plan the rows in the order written. The allowance surrounds the target study day, and closure dates are not available.',
]
OUTROS = [
    'File the completed bookings with the subject chart. The reminder card already carries the fasting line. No escort is on file.',
    'Reply when the bookings are on the calendar.\nScheduling desk',
    'End of fax. Retain the confirmation slip in the regulatory cart.',
    'This section is the scheduling authority for the subject named above.',
    'Return the tab to the binder after the bookings are written in.',
    'The ticket stays open until every row has a booked date.',
    'Send the booking log to the monitor after the calendar is set.',
    'Housekeeping will not staff a closure date. Confirm the bed only inside the allowance.',
    'Post a copy on the coordinating board when the bookings are done.',
    'Leave the booked dates on the desk for a signature.',
]


def seed_bytes(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag(object):
    def __init__(self, seed, n):
        block = seed_bytes(seed, n)
        parts = [block]
        rnd = 0
        while len(parts) < 8:
            rnd = rnd + 1
            block = hashlib.sha256(block + rnd.to_bytes(2, 'big')).digest()
            parts.append(block)
        self.data = b''.join(parts)
        self.p = 0

    def intval(self, lo, hi):
        span = hi - lo + 1
        value = self.data[self.p] % span
        self.p = self.p + 1
        return lo + value

    def pick(self, options):
        return options[self.intval(0, len(options) - 1)]


def article(cue):
    if cue[:1] in 'aeiou':
        return 'an'
    return 'a'


def routing(n):
    chars = 'abcdefghij'
    if n == 0:
        token = 'a'
    else:
        digits = []
        value = n
        while value:
            digits.append(chars[value % 10])
            value = value // 10
        digits.reverse()
        token = ''.join(digits)
    return 'Routing slip k' + token + '.'


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_iso(value):
    if not isinstance(value, str) or len(value) != 10:
        return False
    if value[4] != '-' or value[7] != '-':
        return False
    try:
        datetime.datetime.strptime(value, '%Y-%m-%d')
    except ValueError:
        return False
    return True


def has_phrase(text, phrase):
    start = 0
    plen = len(phrase)
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        end = i + plen
        left_ok = i == 0 or not text[i - 1].isalnum()
        right_ok = end == len(text) or not text[end].isalnum()
        if left_ok and right_ok:
            return True
        start = i + 1


def has_number(text, num):
    token = str(num)
    start = 0
    tlen = len(token)
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        end = i + tlen
        left_digit = i > 0 and text[i - 1].isdigit()
        right_digit = end < len(text) and text[end].isdigit()
        hyphen = i > 0 and text[i - 1] == '-'
        if not left_digit and not right_digit and not hyphen:
            return True
        start = i + 1


def find_token(text, token, pos):
    start = pos
    while True:
        i = text.find(token, start)
        if i < 0:
            return -1
        end = i + len(token)
        left_ok = i == 0 or not text[i - 1].isalnum()
        right_ok = end == len(text) or not text[end].isalnum()
        if left_ok and right_ok:
            return i
        start = i + 1


def occupy(visit):
    if visit['nights'] > 0:
        return visit['nights']
    return 1


def span_days(target, offset, occ):
    days = []
    k = 0
    while k < occ:
        days.append(target + datetime.timedelta(days=offset + k))
        k = k + 1
    return days


def slots_ok(baseline, visits, closed_days):
    banned = set(closed_days)
    for visit in visits:
        target = baseline + datetime.timedelta(days=visit['day'])
        occ = occupy(visit)
        offset = -visit['window_before']
        good = False
        while offset <= visit['window_after']:
            clear = True
            for day in span_days(target, offset, occ):
                if day in banned:
                    clear = False
                    break
            if clear:
                good = True
                break
            offset = offset + 1
        if not good:
            return False
    return True


def pick_baseline(bag, n):
    if n % 10 == 1:
        year = 2026 + bag.intval(0, 2)
        return datetime.date(year, 12, bag.intval(18, 28))
    if n % 10 == 7:
        year = 2026 + bag.intval(0, 2)
        return datetime.date(year, 2, bag.intval(1, 27))
    year = 2026 + bag.intval(0, 2)
    month = bag.intval(1, 12)
    if month == 12:
        nxt = datetime.date(year + 1, 1, 1)
    else:
        nxt = datetime.date(year, month + 1, 1)
    dim = (nxt - datetime.timedelta(days=1)).day
    return datetime.date(year, month, bag.intval(1, dim))


def windows_for(bag, n, index, typ):
    if n % 10 == 7:
        return (0, 0)
    if n % 10 == 4 and index == 0:
        return (14, 1)
    if n % 10 == 0 and typ == 'procedure':
        return (0, 0)
    if n % 10 == 5 and typ == 'inpatient_stay':
        return (1, 0)
    wb = bag.intval(0, 5)
    wa = bag.intval(0, 5)
    if wb == 0 and wa == 0:
        wa = 1
    return (wb, wa)


def nights_for(bag, n, typ):
    if typ != 'inpatient_stay':
        return 0
    if n % 10 == 5:
        return 1
    if n % 10 == 8:
        return bag.intval(5, 8)
    return bag.intval(1, 4)


def cue_for(bag, typ):
    if typ == 'clinic_visit':
        return bag.pick(['clinic visit', 'outpatient visit'])
    if typ == 'inpatient_stay':
        return bag.pick(['inpatient stay', 'admission'])
    return 'procedure'


def build_visits(bag, n):
    plan = PLANS[n % 10]
    if n % 10 == 2:
        day = 0
    elif n % 10 == 8:
        day = bag.intval(100, 160)
    elif n % 10 == 1:
        day = bag.intval(3, 8)
    else:
        day = bag.intval(1, 14)
    days = []
    i = 0
    while i < len(plan):
        if i == 0:
            days.append(day)
        else:
            if n % 10 == 6:
                day = day + bag.intval(4, 8)
            else:
                day = day + bag.intval(7, 24)
            days.append(day)
        i = i + 1
    visits = []
    cues = []
    used = set()
    i = 0
    while i < len(plan):
        typ = plan[i]
        study_day = days[i]
        options = []
        for name in POOLS[typ]:
            if name not in used:
                options.append(name)
        name = bag.pick(options)
        if typ == 'clinic_visit' and study_day == 28 and 'Week 4 Clinic Visit' not in used:
            name = 'Week 4 Clinic Visit'
        elif typ == 'clinic_visit' and study_day == 7 and 'Day 7 Safety Check' not in used:
            name = 'Day 7 Safety Check'
        if name in used:
            name = bag.pick(options)
        used.add(name)
        wb, wa = windows_for(bag, n, i, typ)
        nights = nights_for(bag, n, typ)
        cue = cue_for(bag, typ)
        visits.append({
            'name': name,
            'visit_type': typ,
            'day': study_day,
            'window_before': wb,
            'window_after': wa,
            'nights': nights,
        })
        cues.append(cue)
        i = i + 1
    return visits, cues


def build_closed(bag, n, baseline, visits):
    protected = set()
    forced = None
    for visit in visits:
        target = baseline + datetime.timedelta(days=visit['day'])
        occ = occupy(visit)
        offset = -visit['window_before']
        while offset <= visit['window_after']:
            for day in span_days(target, offset, occ):
                protected.add(day)
            offset = offset + 1
        if forced is None:
            offset = -visit['window_before']
            while offset <= visit['window_after']:
                if offset != 0 and target not in span_days(target, offset, occ):
                    forced = target
                    break
                offset = offset + 1
    roll = bag.intval(0, 2)
    if n % 10 == 6:
        want = 6
    elif n % 10 == 3:
        want = 5
    elif n % 10 == 9:
        want = 2
    else:
        want = 2 + roll
    outside = []
    seen = set()

    def consider(day):
        if day in protected or day == baseline or day in seen:
            return
        outside.append(day)
        seen.add(day)

    for visit in visits:
        target = baseline + datetime.timedelta(days=visit['day'])
        occ = occupy(visit)
        consider(target - datetime.timedelta(days=visit['window_before'] + 1))
        consider(target + datetime.timedelta(days=visit['window_after'] + occ))
    max_day = 0
    for visit in visits:
        span = visit['day'] + visit['window_after'] + occupy(visit)
        if span > max_day:
            max_day = span
    cursor = baseline - datetime.timedelta(days=80)
    limit = baseline + datetime.timedelta(days=max_day + 80)
    while cursor <= limit and len(outside) < want:
        consider(cursor)
        cursor = cursor + datetime.timedelta(days=1)
    if len(outside) < 2:
        raise SystemExit('closed dates')
    chosen = []
    for day in outside:
        chosen.append(day)
    if forced is not None:
        trial = []
        for day in chosen:
            trial.append(day)
        trial.append(forced)
        if slots_ok(baseline, visits, trial):
            chosen.append(forced)
    chosen.sort()
    out = []
    for day in chosen:
        out.append(day.isoformat())
    return out


def fill_visit(style, i, name, cue, day, wb, wa, nights):
    art = article(cue)
    if style == 0:
        return 'Row %d: %s. Schedule this as %s %s. Target study day %d. It may fall %d days before the target day and %d days after the target day. Overnight nights %d.' % (i, name, art, cue, day, wb, wa, nights)
    if style == 1:
        return 'On study day %d, book %s. The protocol type wording is %s. Count %d overnight nights. Earliest offset %d days before the target day. Latest offset %d days after the target day.' % (day, name, cue, nights, wb, wa)
    if style == 2:
        return '%s. The assessment is %s %s. Nights booked: %d. Allowance after the target day is %d days after the target day. Allowance before the target day is %d days before the target day. Anchor on study day %d.' % (name, art, cue, nights, wa, wb, day)
    if style == 3:
        return 'Assessment %d is named %s and is marked %s %s, with %d overnight nights, aimed at study day %d, with %d days before the target day and %d days after the target day.' % (i, name, art, cue, nights, day, wb, wa)
    if style == 4:
        return 'Next the protocol lists %s, and the coordinator should schedule that %s for study day %d. The window opens %d days before the target day and closes %d days after the target day. Plan %d overnight nights.' % (name, cue, day, wb, wa, nights)
    if style == 5:
        return 'Stop %d (%s) is %s %s with %d overnight nights. Target study day %d. Move it no more than %d days after the target day and no more than %d days before the target day.' % (i, name, art, cue, nights, day, wa, wb)
    if style == 6:
        return 'Book %d overnight nights for %s. Call the row %s %s. Days after the target day allowed: %d. Days before the target day allowed: %d. The study day to aim for is %d.' % (nights, name, art, cue, wa, wb, day)
    if style == 7:
        return '%s falls at study day %d as %s %s. Window before %d and window after %d, counted as days before the target day and days after the target day. Overnight nights equal %d.' % (name, day, art, cue, wb, wa, nights)
    if style == 8:
        return 'Panel %s: schedule the %s on study day %d, allowing %d days before the target day, allowing %d days after the target day, and holding %d overnight nights.' % (name, cue, day, wb, wa, nights)
    return 'For %s, overnight nights are %d. Schedule it under the label %s. The target study day is %d, the early side is %d days before the target day, and the late side is %d days after the target day.' % (name, nights, cue, day, wb, wa)


def intro_for(style, site, proto, n):
    slip = routing(n)
    if style == 0:
        return site + '\nCoordinator work order\n\nProtocol ' + proto + '\n\n' + slip + '\n\nUse this packet to schedule the subject for the appointments, procedures, and inpatient stays required by the study protocol. The enrollment line, the site closure list, and the schedule of assessments are the source papers. Book inside each printed window and skip every closure date. An overnight row occupies its printed overnight nights starting on the booked date.'
    if style == 1:
        return 'From: scheduling desk\nTo: coordinator pool\nSubject: place ' + proto + ' visits on the calendar at ' + site + '\n\nHello,\n\n' + slip + '\nPlease schedule this subject for the appointments, the procedures, and the inpatient stays the study protocol still requires. Do not add assessments that the schedule does not list. Closure dates are blocked for the whole site. Overnight nights, when a row lists them, start on the date you book.'
    if style == 2:
        return 'FAX COVER\nTo the clinic desk at ' + site + '\nRe: protocol ' + proto + ' scheduling packet\n\n' + slip + '\nTransmit the pages below so the team can schedule the subject. The packet covers the required appointments, procedures, and inpatient stays. The site cannot open rooms on the closure dates. Count overnight nights only on a row that lists them.'
    if style == 3:
        return 'Protocol ' + proto + '\nSection 6. Schedule of assessments, subject-level application\nSite ' + site + '\n\n' + slip + '\nThe coordinator applies this section to one subject and will schedule the appointments, the procedures, and the inpatient stays exactly as this section and the site calendar require. Windows are counted from the target study day. Closure dates admit no bookings.'
    if style == 4:
        return 'SUBJECT BINDER TAB\nProtocol ' + proto + '\nSite ' + site + '\n\n' + slip + '\nPull this tab when you schedule the subject. It holds the enrollment face, the closure dates, and the appointments, procedures, and inpatient stays the study protocol requires. Stay inside the window. The closure list overrides a target day that lands on it. Booked overnight nights run forward from the chosen date.'
    if style == 5:
        return 'SCHEDULING TICKET\nProtocol ' + proto + '\nDesk: ' + site + '\n\n' + slip + '\nAction: schedule the subject for the protocol appointments, procedures, and inpatient stays. Use the target study day and the days allowed before and after it. Refuse any slot that sits on a closure date. If the row lists overnight nights, hold the bed for that count.'
    if style == 6:
        return 'Monitor note\nSite ' + site + '\nProtocol ' + proto + '\n\n' + slip + '\nPlease schedule the subject before the next monitoring visit. The study protocol requires the appointments, the procedures, and the inpatient stays in this note. Cite the baseline date as Day 0 when you count study days. Honor the closure list from facilities. Overnight nights are part of the stay, not a separate assessment.'
    if style == 7:
        return 'BED BOARD AND OUTPATIENT BOOK\nSite ' + site + '\nProtocol ' + proto + '\n\n' + slip + '\nSchedule the inpatient stays, the appointments, and the procedures that belong on this book. Closure dates are dark on the board. The allowance tells you how far from the target study day you may move. Hold overnight nights only for a row that lists them.'
    if style == 8:
        return 'FACILITIES CALENDAR PACKET\nAttached enrollment for protocol ' + proto + '\nSite ' + site + '\n\n' + slip + '\nFacilities sent the closure dates. Registration sent the baseline date. The protocol schedule says which appointments, procedures, and inpatient stays to schedule. Put the subject on an open date inside each allowance. Overnight nights, if listed, must be free on the board as well.'
    return 'PI desk planning note\n' + site + '\nProtocol ' + proto + '\n\n' + slip + '\nI need the coordinator to schedule this subject for the study. The study protocol spells out the appointments, the procedures, and the inpatient stays. Use the baseline date below as Day 0, then count to each target study day. Stay inside the before and after allowances, and do not use a closure date. Hold overnight nights only for the stay that lists them.'


def face_text(style, sid, base, site):
    if style == 0:
        return 'Enrollment line from ' + site + '.\nSubject identifier ' + sid + ' is active on this protocol.\nThe baseline date (Day 0) is ' + base + '.'
    if style == 1:
        return 'Registration extract from ' + site + '.\nThe enrolled subject is ' + sid + '.\nBaseline date, Day 0: ' + base + '.'
    if style == 2:
        return 'Open the chart for ' + sid + ' at ' + site + ' before booking.\nThe Day 0 baseline date on the enrollment form is ' + base + '.'
    if style == 3:
        return 'Subject ' + sid + ' completed enrollment at ' + site + '.\nThe recorded baseline date is ' + base + ', and that date is Day 0.'
    if style == 4:
        return 'Binder label ' + sid + '.\nSite of enrollment: ' + site + '.\nUse ' + base + ' as the baseline date when counting Day 0.'
    if style == 5:
        return 'Ticket subject ' + sid + '.\nEnrolled at ' + site + '.\nThe baseline date ' + base + ' anchors Day 0.'
    if style == 6:
        return 'Monitoring packet for subject ' + sid + '.\n' + site + ' enrolled this subject.\nThe baseline date is ' + base + ' (Day 0).'
    if style == 7:
        return 'Bed board header lists subject ' + sid + ' at ' + site + '.\nCount study days from the baseline date ' + base + ', called Day 0.'
    if style == 8:
        return 'The attached enrollment card names subject ' + sid + ' at ' + site + ', and the baseline date is ' + base + '.'
    return 'The planning note names subject ' + sid + ' at ' + site + '.\nThe baseline date written on the consent checklist is ' + base + '.'


def render(style, sid, base, closed, visits, cues, site, proto, n):
    blocks = []
    i = 0
    while i < len(visits):
        visit = visits[i]
        block = fill_visit(
            style,
            i + 1,
            visit['name'],
            cues[i],
            visit['day'],
            visit['window_before'],
            visit['window_after'],
            visit['nights'],
        )
        blocks.append(block)
        i = i + 1
    face = face_text(style, sid, base, site)
    cal = CAL_HEADERS[style] + '\n' + '\n'.join(closed)
    sched = SCHED_HEADERS[style] + '\n' + NOTES[style] + '\n' + '\n'.join(blocks)
    parts = {'face': face, 'cal': cal, 'sched': sched}
    chunks = [intro_for(style, site, proto, n).strip()]
    for key in ORDERS[style]:
        chunks.append(parts[key].strip())
    chunks.append(OUTROS[style].strip())
    return '\n\n'.join(chunks) + '\n'


def valid_id(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isdigit() or ch.isalpha() or ch == '-'):
            return False
    return True


def check_row(row, cues):
    if set(row.keys()) != set(['id', 'sample_no', 'input', 'facts']):
        raise SystemExit('row keys')
    if row['sample_no'] != SAMPLE_NO or not valid_id(row['id']):
        raise SystemExit('id')
    text = row['input']
    if not isinstance(text, str) or text.strip() == '':
        raise SystemExit('input')
    facts = row['facts']
    allowed = ['subject_id', 'baseline_date', 'closed_dates', 'visits']
    if set(facts.keys()) != set(allowed):
        raise SystemExit('facts keys')
    sid = facts['subject_id']
    base = facts['baseline_date']
    closed = facts['closed_dates']
    visits = facts['visits']
    if not isinstance(sid, str) or sid.strip() == '' or not has_phrase(text, sid):
        raise SystemExit('subject')
    if not is_iso(base) or not has_phrase(text, base):
        raise SystemExit('baseline')
    if not isinstance(closed, list) or len(closed) < 2:
        raise SystemExit('closed')
    if closed != sorted(closed) or len(set(closed)) != len(closed):
        raise SystemExit('closed order')
    pos = 0
    for item in closed:
        if not is_iso(item):
            raise SystemExit('closed item')
        found = find_token(text, item, pos)
        if found < 0:
            raise SystemExit('closed text')
        pos = found + len(item)
    if not isinstance(visits, list) or len(visits) < 1 or len(cues) != len(visits):
        raise SystemExit('visits')
    types = set()
    pos = 0
    visit_keys = ['name', 'visit_type', 'day', 'window_before', 'window_after', 'nights']
    i = 0
    while i < len(visits):
        visit = visits[i]
        if set(visit.keys()) != set(visit_keys):
            raise SystemExit('visit keys')
        name = visit['name']
        typ = visit['visit_type']
        if not isinstance(name, str) or name.strip() == '':
            raise SystemExit('name')
        if typ not in CUES or cues[i] not in CUES[typ]:
            raise SystemExit('cue')
        if not is_int(visit['day']) or not is_int(visit['window_before']) or not is_int(visit['window_after']) or not is_int(visit['nights']):
            raise SystemExit('ints')
        if visit['window_before'] < 0 or visit['window_after'] < 0 or visit['day'] < 0:
            raise SystemExit('range')
        if typ == 'inpatient_stay':
            if visit['nights'] < 1:
                raise SystemExit('nights')
        elif visit['nights'] != 0:
            raise SystemExit('nights')
        found = find_token(text, name, pos)
        if found < 0:
            raise SystemExit('name text')
        pos = found + len(name)
        if not has_phrase(text, cues[i]):
            raise SystemExit('cue text')
        for num in (visit['day'], visit['window_before'], visit['window_after'], visit['nights']):
            if not has_number(text, num):
                raise SystemExit('number')
        types.add(typ)
        i = i + 1
    if types != set(['clinic_visit', 'procedure', 'inpatient_stay']):
        raise SystemExit('types')


def build_row(seed, n):
    bag = Bag(seed, n)
    style = n % 10
    letter = LETTERS[bag.intval(0, len(LETTERS) - 1)]
    sid = '%s-%d' % (letter, 1000 + n * 97 + bag.intval(0, 96))
    site = bag.pick(SITES)
    proto = bag.pick(PROTOCOLS)
    baseline = pick_baseline(bag, n)
    visits, cues = build_visits(bag, n)
    closed = build_closed(bag, n, baseline, visits)
    base = baseline.isoformat()
    text = render(style, sid, base, closed, visits, cues, site, proto, n)
    facts = {
        'subject_id': sid,
        'baseline_date': base,
        'closed_dates': closed,
        'visits': visits,
    }
    row = {
        'id': 'v-15612-%02d' % n,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }
    check_row(row, cues)
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        raise SystemExit(2)
    rows = []
    i = 0
    while i < args.per_task:
        rows.append(build_row(args.seed, i))
        i = i + 1
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + '\n')


if __name__ == '__main__':
    main()
