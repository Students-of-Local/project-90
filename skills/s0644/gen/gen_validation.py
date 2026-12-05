import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE = 644

LONG = {
    'attendance_log': 'attendance log',
    'grade_sheet': 'grade sheet',
    'enrollment_form': 'enrollment form',
    'advising_note': 'advising note',
}

CUES = {
    'attendance_log': ('attendance log', 'attendance'),
    'grade_sheet': ('grade sheet', 'grades'),
    'enrollment_form': ('enrollment form', 'enrollment'),
    'advising_note': ('advising note', 'advising'),
}

COURSES = (
    'GEOG 214', 'GPHY 163', 'GEOL 331', 'GEOG 428', 'GPHY 257', 'GEOL 146',
    'GEOG 372', 'GPHY 419', 'GEOL 284', 'GEOG 135', 'GPHY 346', 'GEOL 462',
)
TERMS = (
    'Autumn 2024', 'Winter 2026', 'Spring 2027', 'Fall 2023', 'Summer 2026',
    'Spring 2025', 'Winter 2025', 'Fall 2026', 'Summer 2024', 'Autumn 2027',
    'Spring 2023', 'Winter 2028',
)
FIRSTS = (
    'Paul', 'June', 'Seth', 'Iris', 'Hugo', 'Cora', 'Miles', 'Joel',
    'Nora', 'Ruth', 'Owen', 'Clara', 'Felix', 'Willa', 'Adam', 'Leah',
    'Ivan', 'Elena', 'Marco', 'Nina', 'Theo', 'Vera', 'Colin', 'Rosa',
    'Edith', 'Simon', 'Nils', 'Tessa', 'Bruno', 'Adele',
)
LASTS = (
    'Pell', 'Adler', 'Marsh', 'Voss', 'Trent', 'Blake', 'Serra', 'Quinn',
    'Harper', 'Dalton', 'Okada', 'Brennan', 'Vogel', 'Shah', 'Moreau', 'Ibarra',
    'Ellison', 'Frost', 'Navarro', 'Phelps', 'Berg', 'Costa', 'Dunlap', 'Holm',
    'Farrell', 'Gupta', 'Jensen', 'Keller', 'Santos', 'Cho',
)
MIDS = ('Lee', 'Jo', 'Ray', 'Ned', 'Ana', 'Ian', 'Eve', 'Max')
INSTRUCTORS = (
    'Helen Park', 'Jonas Keene', 'Sofia Marquez', 'Alan Whitfield',
    'Henry Osei', 'Lena Kowalski', 'Omar Haddad', 'Grace Lind',
)
ROOMS = (
    'North Hall B', 'Map Room', 'Lab C', 'Seminar E',
    'Annex F', 'Studio G', 'Field Lab', 'Hall H',
)
WEIGHTS = (40, 50, 60, 80, 100, 120, 150, 200, 240, 250, 300)

PROFILES = (
    {
        'required': ('attendance_log', 'grade_sheet', 'enrollment_form', 'advising_note'),
        'files': (
            ('attendance_log', 'grade_sheet', 'enrollment_form'),
            ('attendance_log', 'grade_sheet', 'advising_note'),
            ('attendance_log', 'grade_sheet', 'enrollment_form', 'advising_note'),
        ),
        'att': ('full', 'partial', 'high'),
        'score': ('high', 'mid', 'low'),
        'shared': True,
    },
    {
        'required': ('grade_sheet', 'enrollment_form', 'attendance_log'),
        'files': (
            ('attendance_log',),
            ('grade_sheet', 'enrollment_form', 'advising_note'),
        ),
        'att': ('zero', 'partial'),
        'score': ('mid', 'zero'),
        'shared': True,
    },
    {
        'required': ('advising_note', 'attendance_log', 'grade_sheet'),
        'files': (
            ('enrollment_form',),
            ('attendance_log', 'grade_sheet'),
            ('advising_note',),
            ('grade_sheet', 'advising_note', 'attendance_log'),
        ),
        'att': ('one', 'full', 'partial', 'high'),
        'score': ('low', 'full', 'half', 'mid'),
        'shared': False,
    },
    {
        'required': ('attendance_log', 'grade_sheet', 'advising_note', 'enrollment_form'),
        'files': (
            ('attendance_log', 'grade_sheet', 'enrollment_form', 'advising_note'),
        ),
        'att': ('full',),
        'score': ('full',),
        'shared': True,
    },
    {
        'required': ('advising_note', 'enrollment_form', 'grade_sheet', 'attendance_log'),
        'files': (
            (),
            ('grade_sheet',),
            ('enrollment_form', 'advising_note'),
        ),
        'att': ('partial', 'high', 'one'),
        'score': ('mid', 'half', 'high'),
        'shared': True,
    },
    {
        'required': ('attendance_log', 'advising_note', 'grade_sheet'),
        'files': (
            ('grade_sheet', 'attendance_log', 'advising_note'),
            ('attendance_log',),
        ),
        'att': ('high', 'partial'),
        'score': ('half', 'low'),
        'shared': False,
    },
    {
        'required': ('enrollment_form', 'attendance_log', 'grade_sheet', 'advising_note'),
        'files': (
            ('attendance_log', 'grade_sheet'),
            ('enrollment_form', 'advising_note'),
            ('grade_sheet', 'enrollment_form', 'attendance_log'),
            ('advising_note', 'attendance_log', 'grade_sheet', 'enrollment_form'),
        ),
        'att': ('partial', 'zero', 'full', 'one'),
        'score': ('mid', 'low', 'full', 'half'),
        'shared': False,
    },
    {
        'required': ('attendance_log', 'enrollment_form', 'grade_sheet', 'advising_note'),
        'files': (
            ('enrollment_form',),
        ),
        'att': ('zero',),
        'score': ('zero',),
        'shared': True,
    },
    {
        'required': ('grade_sheet', 'advising_note', 'enrollment_form', 'attendance_log'),
        'files': (
            ('advising_note', 'enrollment_form', 'attendance_log', 'grade_sheet'),
            ('attendance_log', 'grade_sheet', 'enrollment_form', 'advising_note'),
        ),
        'att': ('full', 'full'),
        'score': ('full', 'full'),
        'shared': True,
    },
    {
        'required': ('enrollment_form', 'advising_note', 'attendance_log', 'grade_sheet'),
        'files': (
            ('attendance_log', 'grade_sheet'),
            ('advising_note', 'enrollment_form'),
            ('attendance_log', 'grade_sheet', 'enrollment_form', 'advising_note'),
        ),
        'att': ('one', 'high', 'partial'),
        'score': ('high', 'mid', 'half'),
        'shared': False,
    },
)


def dig(seed, n, salt):
    base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return hashlib.sha256(base + str(salt).encode()).digest()


def num(seed, n, salt, lo, hi):
    span = hi - lo + 1
    return lo + int.from_bytes(dig(seed, n, salt)[:4], 'big') % span


def pick(seed, n, salt, seq):
    return seq[num(seed, n, salt, 0, len(seq) - 1)]


def token_for(seed, n):
    alpha = 'abcdefghijklmnop'
    raw = dig(seed, n, 'token')
    chars = ['pkt']
    for bite in raw[:8]:
        chars.append(alpha[bite % 16])
    return ''.join(chars)


def clashes(name, used):
    for other in used:
        if name == other or name.startswith(other + ' ') or other.startswith(name + ' '):
            return True
    return False


def make_name(seed, n, i, used):
    for t in range(60):
        first = pick(seed, n, 'first-%d-%d' % (i, t), FIRSTS)
        last = pick(seed, n, 'last-%d-%d' % (i, t), LASTS)
        if t == 0:
            name = first + ' ' + last
        else:
            name = first + ' ' + MIDS[t % len(MIDS)] + ' ' + last
        if not clashes(name, used):
            used.add(name)
            return name
    name = 'Case Person ' + MIDS[i % len(MIDS)]
    used.add(name)
    return name


def make_instructor(seed, n, used):
    for t in range(20):
        name = pick(seed, n, 'inst-%d' % t, INSTRUCTORS)
        if not clashes(name, used):
            used.add(name)
            return name
    return 'Pat Instructor'


def attended(seed, n, i, held, mode):
    if mode == 'zero':
        return 0
    if mode == 'full':
        return held
    if mode == 'one':
        return 1
    if mode == 'high':
        return held - 1
    return num(seed, n, 'att-%d' % i, 1, held - 1)


def points_tenths(seed, n, i, weight, mode):
    cap = weight * 10
    if mode == 'zero':
        return 0
    if mode == 'full':
        return cap
    if mode == 'half':
        return cap // 2
    if mode == 'high':
        return cap - 5
    if mode == 'low':
        return 5
    steps = cap // 5 - 1
    k = num(seed, n, 'pt-%d' % i, 1, steps)
    return 5 * k


def from_tenths(tenths):
    if tenths % 10 == 0:
        return tenths // 10
    return tenths / 10


def show_tenths(tenths):
    whole, frac = divmod(tenths, 10)
    if frac == 0:
        return str(whole)
    return str(whole) + '.' + str(frac)


def show(value):
    if isinstance(value, int):
        return str(value)
    return show_tenths(int(round(value * 10)))


def papers(phrases, empty):
    if not phrases:
        return empty
    if len(phrases) == 1:
        return phrases[0]
    return ', '.join(phrases[:-1]) + ' and ' + phrases[-1]


def req_lines(phrases, marker):
    return NL.join(marker + phrase for phrase in phrases)


def calendar_sentence(shared):
    if shared:
        return 'Every enrollee is on the same meeting calendar.'
    return 'Late adds and the lab subsection keep a separate meeting calendar for each enrollee.'


def r0(p):
    rows = []
    for s in p['students']:
        rows.append(
            s['name'] + '    book shows ' + s['held'] + ' meetings    present marks ' + s['att']
            + '    raw score ' + s['pts'] + '    ceiling ' + s['wt']
            + '    jacket holds ' + papers(s['phrases'], 'nothing filed')
        )
    parts = [
        'LAKESHORE COLLEGE',
        'Registrar packet for the geography faculty file',
        'Control ' + p['token'],
        'Instructor ' + p['instructor'],
        'Room ' + p['room'],
        '',
        'Term on the cover stamp: ' + p['term'],
        'Catalog course: ' + p['course'],
        '',
        'Bring the meeting book and the scorebook current, then file every other catalog paper still loose.',
        calendar_sentence(p['shared']),
        'Catalog papers this offering must keep:',
        req_lines(p['req'], '  * '),
        '',
        'Section roll',
        NL.join(rows),
        'The instructor signature line is still blank.',
    ]
    return NL.join(parts)


def r1(p):
    blocks = []
    for s in p['students']:
        blocks.append(NL.join([
            'Jacket for ' + s['name'],
            'Papers clipped are ' + papers(s['phrases'], 'cabinet empty') + '.',
            'Scorebook tally ' + s['pts'] + '.',
            'Cap on that tally ' + s['wt'] + '.',
            'Calendar lists ' + s['held'] + ' meetings.',
            'Check marks total ' + s['att'] + '.',
        ]))
    parts = [
        'MEMORANDUM',
        'Geography records desk, Ridgeview Campus',
        'Control ' + p['token'],
        'To the instructor of record, ' + p['instructor'],
        'Room ' + p['room'],
        '',
        'Update the roll counts, enter the scorebook, and chase any catalog paper still missing from a jacket.',
        'The term label on the folder tab is ' + p['term'] + '.',
        'The catalog course on the tab is ' + p['course'] + '.',
        calendar_sentence(p['shared']),
        'Catalog papers required before certification:',
        req_lines(p['req'], '  - '),
        '',
        (NL + NL).join(blocks),
        'A sticky slip says the lab key moved and does not change the roll.',
    ]
    return NL.join(parts)


def r2(p):
    rows = []
    for s in p['students']:
        rows.append(
            s['name'] + ' | ceiling ' + s['wt'] + ' | raw score ' + s['pts']
            + ' | present marks ' + s['att'] + ' | book shows ' + s['held']
            + ' meetings | jacket holds ' + papers(s['phrases'], 'no papers clipped')
        )
    parts = [
        'SCOREBOOK EXPORT',
        'Harbor State College geography',
        'Control ' + p['token'],
        'Instructor ' + p['instructor'] + ', room ' + p['room'],
        '',
        'Reconciliation for the faculty file: meeting counts, scorebook totals, and the other catalog papers.',
        calendar_sentence(p['shared']),
        'Term printed in the export header: ' + p['term'],
        'Catalog course printed in the export header: ' + p['course'],
        'Catalog papers named for this export:',
        papers(p['req'], 'none'),
        '',
        'Name | ceiling | raw score | present marks | meetings | jacket',
        NL.join(rows),
        'Export ended before the comment column. The coffee stain is on the margin only.',
    ]
    return NL.join(parts)


def r3(p):
    blocks = []
    for s in p['students']:
        blocks.append(
            s['name'] + ' has present marks ' + s['att'] + ' on a calendar that lists '
            + s['held'] + ' meetings, with raw score ' + s['pts'] + ' under ceiling '
            + s['wt'] + ', and the jacket holds ' + papers(s['phrases'], 'nothing filed') + '.'
        )
    parts = [
        'MINUTES APPENDIX',
        'Geography faculty meeting at Cedar County College',
        'Control ' + p['token'],
        'Instructor ' + p['instructor'],
        'Room ' + p['room'],
        '',
        'The faculty asked the instructor to finish the roll, post the scorebook, and complete the other catalog papers.',
        calendar_sentence(p['shared']),
        'Term entered in the minutes: ' + p['term'] + '.',
        'Catalog course entered in the minutes: ' + p['course'] + '.',
        'Catalog papers named in the motion:',
        req_lines(p['req'], '  - '),
        '',
        NL.join(blocks),
        'The motion carried. The secretary left the faculty meeting roll off this page.',
    ]
    return NL.join(parts)


def r4(p):
    blocks = []
    for s in p['students']:
        blocks.append(NL.join([
            'Folder ' + s['name'],
            'Clipped papers: ' + papers(s['phrases'], 'jacket not started'),
            'Raw score ' + s['pts'] + ' with ceiling ' + s['wt'],
            'Present marks ' + s['att'] + ' and the book shows ' + s['held'] + ' meetings',
        ]))
    parts = [
        'ADVISING CABINET INVENTORY',
        'Prepared before certification week',
        'Control ' + p['token'],
        'Campus office, Westbrook College',
        'Instructor ' + p['instructor'],
        'Room ' + p['room'],
        '',
        'Cabinet check before certification covers the roll, the scorebook, and the other catalog papers.',
        calendar_sentence(p['shared']),
        (NL + NL).join(blocks),
        '',
        'Catalog papers the cabinet is supposed to hold for this offering:',
        req_lines(p['req'], '  * '),
        'Term on the drawer label: ' + p['term'],
        'Catalog course on the drawer label: ' + p['course'],
        'One folder still had a rubber band and no signature.',
    ]
    return NL.join(parts)


def r5(p):
    blocks = []
    for s in p['students']:
        blocks.append(NL.join([
            'Slip for ' + s['name'],
            'Return reason: jacket and scorebook do not match the catalog list.',
            'Book shows ' + s['held'] + ' meetings and present marks ' + s['att'],
            'Raw score ' + s['pts'] + ' and ceiling ' + s['wt'],
            'Papers already clipped: ' + papers(s['phrases'], 'cabinet empty'),
        ]))
    parts = [
        'DEFICIENCY SLIPS',
        'Geography chair review, Maple Hill College',
        'Control ' + p['token'],
        'Instructor ' + p['instructor'],
        'Room ' + p['room'],
        '',
        'These slips send the jacket back until the roll, the scorebook, and the other catalog papers are in order.',
        calendar_sentence(p['shared']),
        'Catalog papers cited on every slip:',
        papers(p['req'], 'none'),
        '',
        (NL + NL).join(blocks),
        'Term cited on the cover slip: ' + p['term'],
        'Catalog course cited on the cover slip: ' + p['course'],
    ]
    return NL.join(parts)


def r6(p):
    rows = []
    for s in p['students']:
        rows.append(
            s['name'] + ' || meetings ' + s['held'] + ' || marks ' + s['att']
            + ' || score ' + s['pts'] + ' || ceiling ' + s['wt']
            + ' || clipped ' + papers(s['phrases'], 'nothing filed')
        )
    parts = [
        'SCANNED ROLL BOOK',
        'Map room, Northfield Institute',
        'Control ' + p['token'],
        'Instructor ' + p['instructor'],
        'Room ' + p['room'],
        '',
        'Transcribed so the roll, the scorebook, and the other catalog papers can be maintained from one page.',
        calendar_sentence(p['shared']),
        'A coffee stain covers the left margin. Figures below were read from the right side.',
        'Term written on the flyleaf: ' + p['term'],
        'Catalog course written on the flyleaf: ' + p['course'],
        'Catalog papers listed on the flyleaf:',
        req_lines(p['req'], '  * '),
        '',
        NL.join(rows),
        'Page edge is torn. No further rows were on the sheet.',
    ]
    return NL.join(parts)


def r7(p):
    blocks = []
    for s in p['students']:
        blocks.append(NL.join([
            'Person: ' + s['name'],
            'The jacket holds ' + papers(s['phrases'], 'no papers clipped') + '.',
            'Scorebook tally reads ' + s['pts'] + ' against ceiling ' + s['wt'] + '.',
            'Present marks read ' + s['att'] + ' while the book shows ' + s['held'] + ' meetings.',
        ]))
    parts = [
        'CONFERENCE SHEET',
        'Postsecondary geography section',
        'Bayview College',
        'Control ' + p['token'],
        'Instructor ' + p['instructor'],
        'Room ' + p['room'],
        '',
        'Conference prep lists the roll, the scorebook, and the other catalog papers for each person on this sheet.',
        calendar_sentence(p['shared']),
        (NL + NL).join(blocks),
        'Catalog papers required for the section:',
        req_lines(p['req'], '  - '),
        'Term on the sheet header: ' + p['term'],
        'Catalog course on the sheet header: ' + p['course'],
        'The advisor has not signed the bottom of the sheet.',
    ]
    return NL.join(parts)


def r8(p):
    rows = []
    for s in p['students']:
        rows.append(
            'Evidence row ' + s['name'] + ' : raw score ' + s['pts']
            + ' , ceiling ' + s['wt'] + ' , book shows ' + s['held']
            + ' meetings , present marks ' + s['att']
            + ' , jacket holds ' + papers(s['phrases'], 'nothing filed')
        )
    parts = [
        'ACCREDITATION EVIDENCE TAB',
        'Program review in geography, Redstone College',
        'Control ' + p['token'],
        'Instructor ' + p['instructor'],
        'Room ' + p['room'],
        '',
        'Program review evidence of the roll, the scorebook, and the other catalog papers.',
        calendar_sentence(p['shared']),
        'Visiting team asked for the catalog course and the term beside the rows.',
        'Catalog course: ' + p['course'],
        'Term: ' + p['term'],
        'Catalog papers the team asked to see:',
        req_lines(p['req'], '  * '),
        '',
        NL.join(rows),
        'Tab ends. The team copy has no highlighting.',
    ]
    return NL.join(parts)


def r9(p):
    blocks = []
    for s in p['students']:
        blocks.append(
            'Lab line for ' + s['name'] + ': jacket holds ' + papers(s['phrases'], 'jacket not started')
            + '; ceiling ' + s['wt'] + '; raw score ' + s['pts']
            + '; present marks ' + s['att'] + '; book shows ' + s['held'] + ' meetings.'
        )
    parts = [
        'CROSS LISTED LAB REGISTER',
        'Iron Range College, geography',
        'Control ' + p['token'],
        'Instructor ' + p['instructor'],
        'Room ' + p['room'],
        '',
        'Lab register used to maintain the roll, the scorebook, and the other catalog papers for a cross listed section.',
        calendar_sentence(p['shared']),
        'Catalog papers posted on the lab door:',
        req_lines(p['req'], '  - '),
        '',
        NL.join(blocks),
        'Term posted on the lab door: ' + p['term'],
        'Catalog course posted on the lab door: ' + p['course'],
        'The door copy is smudged and the office copy is the one above.',
    ]
    return NL.join(parts)


RENDERERS = (r0, r1, r2, r3, r4, r5, r6, r7, r8, r9)


def build_row(seed, n):
    profile = PROFILES[n % len(PROFILES)]
    used = set()
    instructor = make_instructor(seed, n, used)
    count = len(profile['files'])
    if profile['shared']:
        held_values = [num(seed, n, 'held', 16, 34)] * count
    else:
        held_values = [num(seed, n, 'held-%d' % i, 16, 34) for i in range(count)]
    students = []
    pack_students = []
    for i in range(count):
        recs = list(profile['files'][i])
        name = make_name(seed, n, i, used)
        held = held_values[i]
        att = attended(seed, n, i, held, profile['att'][i])
        weight = pick(seed, n, 'w-%d' % i, WEIGHTS)
        tenths = points_tenths(seed, n, i, weight, profile['score'][i])
        students.append({
            'name': name,
            'sessions_held': held,
            'sessions_attended': att,
            'grade_points': from_tenths(tenths),
            'grade_weight': weight,
            'records_on_file': recs,
        })
        pack_students.append({
            'name': name,
            'held': show(held),
            'att': show(att),
            'pts': show_tenths(tenths),
            'wt': show(weight),
            'phrases': [LONG[r] for r in recs],
        })
    required = list(profile['required'])
    facts = {
        'course_code': pick(seed, n, 'course', COURSES),
        'term': pick(seed, n, 'term', TERMS),
        'students': students,
        'required_records': required,
    }
    pack = {
        'course': facts['course_code'],
        'term': facts['term'],
        'req': [LONG[r] for r in required],
        'students': pack_students,
        'instructor': instructor,
        'room': pick(seed, n, 'room', ROOMS),
        'token': token_for(seed, n),
        'shared': profile['shared'],
    }
    text = RENDERERS[n % len(RENDERERS)](pack)
    return {
        'id': 'v-t644-%02d' % n,
        'sample_no': SAMPLE,
        'input': text,
        'facts': facts,
    }


def word_char(ch):
    return ch.isalnum()


def contains_phrase(text, phrase):
    if not phrase or not phrase.strip():
        return False
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        left = i == 0 or not word_char(text[i - 1])
        end = i + len(phrase)
        right = end == len(text) or not word_char(text[end])
        if left and right:
            return True
        start = i + 1


def contains_number(text, value):
    token = show(value)
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        if i > 0 and (text[i - 1].isdigit() or text[i - 1] == '-'):
            start = i + 1
            continue
        end = i + len(token)
        if end < len(text) and text[end].isdigit():
            start = i + 1
            continue
        if '.' not in token and end < len(text) and text[end] == '.':
            if end + 1 < len(text) and text[end + 1].isdigit():
                start = i + 1
                continue
        return True


def check_row(text, facts):
    if not contains_phrase(text, facts['course_code']):
        return 'course'
    if not contains_phrase(text, facts['term']):
        return 'term'
    if not facts['students']:
        return 'no students'
    for rec in facts['required_records']:
        if rec not in LONG or not contains_phrase(text, LONG[rec]):
            return 'required'
    for student in facts['students']:
        if set(student) != {'name', 'sessions_held', 'sessions_attended', 'grade_points', 'grade_weight', 'records_on_file'}:
            return 'student keys'
        if not contains_phrase(text, student['name']):
            return 'name'
        held = student['sessions_held']
        att = student['sessions_attended']
        pts = student['grade_points']
        weight = student['grade_weight']
        if not isinstance(held, int) or not isinstance(att, int) or isinstance(held, bool) or isinstance(att, bool):
            return 'int type'
        if isinstance(pts, bool) or isinstance(weight, bool):
            return 'num type'
        if not isinstance(weight, int) or not isinstance(pts, (int, float)):
            return 'num type'
        if held < 1 or att < 0 or att > held:
            return 'attendance range'
        if weight <= 0 or pts < 0 or pts > weight:
            return 'score range'
        for key in ('sessions_held', 'sessions_attended', 'grade_points', 'grade_weight'):
            if not contains_number(text, student[key]):
                return key
        for rec in student['records_on_file']:
            if rec not in LONG or not contains_phrase(text, LONG[rec]):
                return 'on file'
    return ''


def cues_ok(text, facts):
    allowed = set(facts['required_records'])
    for student in facts['students']:
        allowed.update(student['records_on_file'])
    low = text.lower()
    for value, cues in CUES.items():
        if value in allowed:
            continue
        for cue in cues:
            if contains_phrase(low, cue):
                return False
    return True


def wording_of(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append('0')
        elif text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(' ')
        else:
            out.append(text[i])
            i += 1
    return ''.join(out)


def validate(rows):
    seen_ids = set()
    seen_inputs = set()
    seen_words = {}
    on_file = set()
    required = set()
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            return 'keys'
        body = row['id'][2:] if row['id'].startswith('v-') else ''
        if not body or len(body) > 40 or any(not (ch.isalnum() or ch == '-') for ch in body):
            return 'id'
        if row['id'] in seen_ids or row['sample_no'] != SAMPLE:
            return 'id or sample'
        seen_ids.add(row['id'])
        text = row['input']
        folded = ' '.join(text.split()).lower()
        if folded in seen_inputs:
            return 'dup input'
        seen_inputs.add(folded)
        word = wording_of(text)
        seen_words[word] = seen_words.get(word, 0) + 1
        facts = row['facts']
        if set(facts) != {'course_code', 'term', 'students', 'required_records'}:
            return 'fact keys'
        problem = check_row(text, facts)
        if problem:
            return problem
        if not cues_ok(text, facts):
            return 'cue'
        low = text.lower()
        if 'out of' in low or 'divided by' in low or 'numerator' in low or 'denominator' in low:
            return 'formula'
        if 'sessions held' in low or 'grade book' in low or 'required records checklist' in low:
            return 'practice layout'
        required.update(facts['required_records'])
        for student in facts['students']:
            on_file.update(student['records_on_file'])
    if len(rows) >= 2:
        if len(on_file) < 2 or len(required) < 2:
            return 'enum variety'
        if max(seen_words.values()) > len(rows) // 2:
            return 'wording'
    return ''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    rows = [build_row(args.seed, n) for n in range(args.per_task)]
    problem = validate(rows)
    if problem:
        sys.stderr.write(problem + NL)
        sys.exit(1)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
