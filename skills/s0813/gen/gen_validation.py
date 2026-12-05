'''Blind validation cases for interpreting orthoptic clinical or diagnostic test results.

Rows are deterministic for a seed. Choices come from sha256 of seed-n.
'''

import argparse
import decimal
import hashlib
import json
import string
import sys

NL = chr(10)
SAMPLE_NO = 813

CUES = {
    'npc_break_cm': (
        'near point of convergence',
        'NPC break',
        'convergence near point',
    ),
    'distance_deviation_pd': (
        'cover test at distance',
        'distance deviation',
        'prism cover test at 6 m',
    ),
    'near_deviation_pd': (
        'cover test at near',
        'near deviation',
        'prism cover test at 33 cm',
    ),
    'stereoacuity_arcsec': (
        'stereoacuity',
        'Titmus stereo',
        'TNO stereo',
    ),
    'va_worse_eye_logmar': (
        'visual acuity worse eye',
        'worse-eye logMAR',
        'VA (worse eye)',
    ),
    'accommodation_amplitude_d': (
        'amplitude of accommodation',
        'push-up amplitude',
        'accommodative amplitude',
    ),
}

DEVIATIONS = set([
    'distance_deviation_pd',
    'near_deviation_pd',
])


def decs(vals):
    out = []
    for v in vals:
        out.append(decimal.Decimal(str(v)))
    return out


POOLS = {
    'npc_break_cm': decs([1, 2, 3, 4, 5, 7, 8, 9, 10, 12, 14, 15, 18, 20, 22, 25, 30]),
    'distance_deviation_pd': decs([-20, -12, -8, -6, -4, -3, -2, -1, 0, 1, 2, 4, 6, 8, 10, 14, 18, 25]),
    'near_deviation_pd': decs([-25, -18, -14, -10, -8, -6, -4, -2, 0, 2, 4, 6, 8, 10, 12, 16, 20]),
    'stereoacuity_arcsec': decs([40, 50, 60, 80, 100, 140, 200, 400, 800, 3000]),
    'va_worse_eye_logmar': decs(['-0.1', '0', '0.05', '0.1', '0.2', '0.3', '0.4', '0.6', '0.8', '1', '1.2', '1.3']),
    'accommodation_amplitude_d': decs(['0.5', '1.5', '2.5', '3.25', '4.5', '6', '8.5', '10', '12.75', '14', '16.5', '18']),
}

PROFILES = [
    ['npc_break_cm'],
    ['distance_deviation_pd', 'stereoacuity_arcsec'],
    ['accommodation_amplitude_d', 'npc_break_cm', 'near_deviation_pd'],
    ['npc_break_cm', 'distance_deviation_pd', 'stereoacuity_arcsec', 'va_worse_eye_logmar'],
    ['distance_deviation_pd', 'near_deviation_pd', 'stereoacuity_arcsec', 'va_worse_eye_logmar', 'npc_break_cm'],
    ['npc_break_cm', 'distance_deviation_pd', 'near_deviation_pd', 'stereoacuity_arcsec', 'va_worse_eye_logmar', 'accommodation_amplitude_d'],
    ['va_worse_eye_logmar', 'accommodation_amplitude_d'],
    ['near_deviation_pd', 'distance_deviation_pd', 'stereoacuity_arcsec'],
    ['stereoacuity_arcsec'],
    ['near_deviation_pd', 'npc_break_cm', 'va_worse_eye_logmar', 'accommodation_amplitude_d'],
]

FORCE_VAL = {
    0: {'npc_break_cm': decimal.Decimal(30)},
    1: {'distance_deviation_pd': decimal.Decimal(8)},
    3: {
        'va_worse_eye_logmar': decimal.Decimal('0.05'),
        'distance_deviation_pd': decimal.Decimal(-3),
    },
    5: {
        'stereoacuity_arcsec': decimal.Decimal(40),
        'near_deviation_pd': decimal.Decimal(0),
        'accommodation_amplitude_d': decimal.Decimal('12.75'),
    },
    6: {'va_worse_eye_logmar': decimal.Decimal('-0.1')},
    8: {'stereoacuity_arcsec': decimal.Decimal(3000)},
    9: {
        'accommodation_amplitude_d': decimal.Decimal('0.5'),
        'npc_break_cm': decimal.Decimal(1),
        'near_deviation_pd': decimal.Decimal(-18),
    },
}

FORCE_AGE = {0: 4, 7: 90}

AGE_POOL = []
_age_n = 5
while _age_n <= 89:
    if _age_n != 8 and _age_n != 30 and _age_n != 40:
        AGE_POOL.append(_age_n)
    _age_n += 1

CLINICS = [
    'North Wharf Eye Clinic',
    'Cedar Lane Orthoptic Service',
    'Harbor Gate Vision Service',
    'Westbridge Hospital Eye Unit',
    'Maple Court Binocular Vision Lab',
    'Brigid Green Outpatient Eyes',
    'Quarry Hill Vision Center',
    'Elm Crossing Eye Department',
    'Lakeside Diagnostic Eye Lab',
    'Red Barn Community Eye Clinic',
]

CITIES = [
    'North Wharf',
    'Cedar Lane',
    'Harbor Gate',
    'Westbridge',
    'Maple Court',
    'Brigid Green',
    'Quarry Hill',
    'Elm Crossing',
    'Lakeside',
    'Red Barn',
]

EXAMINERS = [
    'A. Pell',
    'M. Cho',
    'R. Hale',
    'S. Ibarra',
    'L. Nwosu',
    'K. Brennan',
    'D. Voss',
    'P. Adler',
    'N. Shah',
    'C. Moreau',
]

MONTHS = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
]

STYLES = ['or', 'ward', 'cln', 'bx', 'hv', 'nb', 'ey', 'pd', 'sr', 'ln']

PED_HIST = [
    'A parent noticed one eye closing during picture books. There has been no injury and no earlier surgery.',
    'The family came after a failed vision screen. Glasses are not worn at home.',
    'The child loses the place on a page and rubs the eyes by late afternoon.',
    'Photos from family events show an eye drifting outward when the child is tired.',
    'Close work brings a frontal ache. Onset was gradual over recent months.',
]

ADULT_HIST = [
    'Close work brings a brow ache after an hour. Onset was gradual, with no recent illness.',
    'Words slide together late in the day. Morning travel is comfortable.',
    'A prior muscle procedure was done many years ago. This visit is a fresh measurement only.',
    'Double vision appears when the person is tired and clears after rest. No trauma is reported.',
    'Reading glasses are used through the day. The complaint is blur at close range that a blink does not clear.',
]

OBS = [
    'Fixation stayed central and steady.',
    'Instructions were understood on the first explanation.',
    'No head turn was adopted during testing.',
    'A chin rest was used for the distance target.',
    'The brow rested on the rule at the close station.',
    'A single pass was accepted.',
]

GLASSES = [
    'No glasses are owned, so every station was done unaided and undilated.',
    'Habitual correction was worn at every station, and the eyes were undilated.',
]

FILLERS = [2, 3, 9, 11, 13, 15, 17, 19, 21, 23, 27, 29]


class Bag(object):
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def digest(self):
        seed = self.seed
        n = self.n
        raw = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n += 1
        return raw

    def randint(self, lo, hi):
        span = hi - lo + 1
        val = int.from_bytes(self.digest()[:8], 'big')
        return lo + (val % span)

    def pick(self, seq):
        return seq[self.randint(0, len(seq) - 1)]

    def shuffle(self, seq):
        items = list(seq)
        i = len(items) - 1
        while i > 0:
            j = self.randint(0, i)
            items[i], items[j] = items[j], items[i]
            i -= 1
        return items


def edge_ok(ch):
    if ch == '':
        return True
    if ch == '_':
        return False
    return not ch.isalnum()


def find_whole(text, phrase, start):
    pos = start
    while True:
        j = text.find(phrase, pos)
        if j < 0:
            return -1
        end = j + len(phrase)
        before = text[j - 1] if j else ''
        after = text[end] if end < len(text) else ''
        if edge_ok(before) and edge_ok(after):
            return j
        pos = j + 1


def count_whole(text, phrase):
    count = 0
    pos = 0
    while True:
        j = find_whole(text, phrase, pos)
        if j < 0:
            return count
        count += 1
        pos = j + len(phrase)


def has_whole(text, phrase):
    return find_whole(text, phrase, 0) >= 0


def has_number_token(text, rendered):
    start = 0
    while True:
        j = text.find(rendered, start)
        if j < 0:
            return False
        end = j + len(rendered)
        prev = text[j - 1] if j else ''
        nxt = text[end] if end < len(text) else ''
        prev_ok = True
        if prev.isdigit() or prev == '.':
            prev_ok = False
        if rendered[:1].isdigit() and prev in '+-':
            prev_ok = False
        next_ok = not nxt.isdigit()
        if nxt == '.' and end + 1 < len(text) and text[end + 1].isdigit():
            next_ok = False
        if prev_ok and next_ok:
            return True
        start = j + 1


def fold_key(s):
    out = []
    prev = False
    for ch in s.lower():
        if ch.isspace():
            if not prev:
                out.append(' ')
                prev = True
        else:
            out.append(ch)
            prev = False
    return ''.join(out).strip()


def wording_key(s):
    chars = []
    i = 0
    n = len(s)
    low = s.lower()
    while i < n:
        if low[i].isdigit():
            while i < n and low[i].isdigit():
                i += 1
            chars.append('0')
        elif low[i].isspace():
            while i < n and low[i].isspace():
                i += 1
            chars.append(' ')
        else:
            chars.append(low[i])
            i += 1
    return ''.join(chars).strip()


def id_ok(s):
    if not s.startswith('v-'):
        return False
    rest = s[2:]
    if len(rest) < 1 or len(rest) > 40:
        return False
    i = 0
    while i < len(rest):
        ch = rest[i]
        if not (ch.isalnum() or ch == '-'):
            return False
        i += 1
    return True


def number_pair(d, plus):
    if not isinstance(d, decimal.Decimal):
        d = decimal.Decimal(str(d))
    if d == d.to_integral_value():
        loaded = int(d)
        dumped = json.dumps(loaded)
    else:
        text = format(d, 'f')
        if '.' in text:
            text = text.rstrip('0').rstrip('.')
        loaded = json.loads(text)
        dumped = json.dumps(loaded)
        if dumped != text:
            loaded = json.loads(dumped)
            dumped = json.dumps(loaded)
    shown = dumped
    if plus and loaded > 0:
        shown = '+' + dumped
    return shown, loaded


def unit_for(test, cue, kind):
    if test == 'npc_break_cm':
        if kind % 2 == 0:
            return 'cm'
        return 'centimetres'
    if test in DEVIATIONS:
        if kind % 2 == 0:
            return 'PD'
        return 'prism dioptres'
    if test == 'stereoacuity_arcsec':
        if kind % 2 == 0:
            return 'seconds of arc'
        return 'arcsec'
    if test == 'va_worse_eye_logmar':
        if 'logMAR' in cue:
            return ''
        return 'logMAR'
    if kind % 2 == 0:
        return 'dioptres'
    return 'D'


def choose_values(bag, order, forced, age):
    banned = set([decimal.Decimal(age)])
    chosen = {}
    for t in order:
        pool = POOLS[t]
        v = None
        if t in forced and forced[t] not in banned:
            v = forced[t]
        else:
            tries = 0
            limit = len(pool)
            while tries < limit:
                cand = bag.pick(pool)
                tries += 1
                if cand not in banned:
                    v = cand
                    break
            if v is None:
                k = 0
                while k < len(pool):
                    if pool[k] not in banned:
                        v = pool[k]
                        break
                    k += 1
            if v is None:
                v = pool[0]
        chosen[t] = v
        banned.add(v)
    return chosen


def build_items(bag, tests, forced, age, kind, cue_i):
    order = bag.shuffle(tests)
    chosen = choose_values(bag, order, forced, age)
    items = []
    for t in order:
        if t not in cue_i:
            cue_i[t] = bag.randint(0, len(CUES[t]) - 1)
        cue = CUES[t][cue_i[t] % len(CUES[t])]
        cue_i[t] += 1
        plus = t in DEVIATIONS and chosen[t] > 0
        shown, loaded = number_pair(chosen[t], plus)
        extra = ''
        if t in DEVIATIONS:
            if chosen[t] < 0:
                extra = 'exo'
            elif chosen[t] > 0:
                extra = 'eso'
        items.append({
            'test': t,
            'loaded': loaded,
            'val': shown,
            'cue': cue,
            'unit': unit_for(t, cue, kind),
            'extra': extra,
        })
    return items


def join_bits(parts):
    out = []
    for p in parts:
        if p:
            out.append(p)
    return ' '.join(out)


def item_text(it):
    return join_bits([it['val'], it['unit'], it['extra']])


def render_body(kind, items):
    rows = []
    if kind == 0:
        for it in items:
            rows.append(it['cue'])
            rows.append('    ' + item_text(it))
        return NL.join(rows)
    if kind == 1:
        for it in items:
            rows.append('[' + it['cue'] + '] ' + item_text(it))
        return NL.join(rows)
    if kind == 2:
        leads = [
            'The first station recorded',
            'The next station recorded',
            'The following station recorded',
            'The next line recorded',
            'The next figure recorded',
            'The final station recorded',
        ]
        i = 0
        for it in items:
            rows.append(leads[i] + ' ' + it['cue'] + ' as ' + item_text(it) + '.')
            i += 1
        return ' '.join(rows)
    if kind == 3:
        rows.append('field | figure | unit note')
        for it in items:
            rows.append(it['cue'] + ' | ' + it['val'] + ' | ' + join_bits([it['unit'], it['extra']]))
        return NL.join(rows)
    if kind == 4:
        for it in items:
            rows.append(it['cue'] + ' ..... ' + item_text(it))
        return NL.join(rows)
    if kind == 5:
        letters = 'ABCDEF'
        i = 0
        for it in items:
            rows.append('(' + letters[i] + ') ' + it['cue'] + ' = ' + item_text(it))
            i += 1
        return NL.join(rows)
    if kind == 6:
        for it in items:
            rows.append('On this pass, ' + it['cue'] + ' came out as ' + item_text(it) + '.')
        return NL.join(rows)
    if kind == 7:
        for it in items:
            rows.append('Heading ' + it['cue'] + ': figure ' + item_text(it) + '.')
        return NL.join(rows)
    if kind == 8:
        for it in items:
            rows.append('Entered ' + it['cue'] + ' -> ' + item_text(it))
        return NL.join(rows)
    for it in items:
        rows.append('They read ' + it['cue'] + ' at ' + item_text(it) + '.')
    return NL.join(rows)


def staff_note(k):
    if k == 1:
        return 'Only one station was staffed. Blank lines on the paper card were left blank here.'
    if k == 6:
        return 'Every station on the battery was staffed, and the order below is the order of testing.'
    return 'Stations that were not staffed are absent from this copy.'


def frame(kind, m, body):
    clinic = m['clinic']
    city = m['city']
    examiner = m['examiner']
    session = m['month'] + ' ' + m['year']
    history = m['history']
    pid = m['pid']
    age = m['age']
    room = m['room']
    pages = m['pages']
    glasses = m['glasses']
    obs = m['obs']
    staff = m['staff']
    if kind == 0:
        parts = [
            clinic,
            'Clinical examination record',
            'Town: ' + city,
            'Examiner: ' + examiner,
            'Session: ' + session,
            'Room ' + room + '. Scanned pages ' + pages + '.',
            '',
            'Reason recorded at the desk',
            history,
            '',
            'Identity block',
            'Record code ' + pid,
            'Age ' + age,
            '',
            'How the lane was run',
            glasses,
            obs,
            'Lights were lowered and a single letter target was used. Figures were copied in the order the stations were finished.',
            staff,
            'Jacket filed under the orthoptic service, not the general clinic.',
            'The block below is the clinical test results. No impression is written on this page.',
            '',
            body,
            '',
            'A motility sketch stays on paper in the same jacket. Held for interpretation by the orthoptic service.',
        ]
    elif kind == 1:
        parts = [
            clinic,
            'Diagnostic instrument printout',
            'Site ' + city,
            'Operator ' + examiner,
            'Run month ' + session,
            'Bench ' + room + '. Strip pages ' + pages + '.',
            '',
            'Subject token ' + pid,
            'Stated age ' + age,
            '',
            'Referral note',
            history,
            '',
            glasses,
            obs,
            'The printout keeps one pass. Repeats that the operator discarded are not on this strip.',
            staff,
            'Instrument QC passed before the run.',
            'These are the diagnostic test results in acquisition order.',
            '',
            body,
            '',
            'End of strip. The strip is sent for interpretation. The lab did not classify the figures.',
        ]
    elif kind == 2:
        parts = [
            'Referral packet',
            clinic + ' to the orthoptic service in ' + city,
            'From ' + examiner,
            'Written ' + session,
            'Side room ' + room + '. Packet pages ' + pages + '.',
            '',
            'I am sending the clinic record ' + pid + ', aged ' + age + '.',
            history,
            glasses,
            obs,
            'I did not put a binocular label on this copy. The figures are the raw clinical test results, in the order taken.',
            staff,
            'The referring office kept no second copy of the figures.',
            '',
            body,
            '',
            'Please add your interpretation on the consult line of the chart, not on this copy.',
        ]
    elif kind == 3:
        parts = [
            clinic,
            'Procedure planning sheet',
            'Hospital site ' + city,
            'Measurer ' + examiner,
            'Sheet date ' + session,
            'Room ' + room + '. Sheet pages ' + pages + '.',
            '',
            'File ' + pid,
            'Age column ' + age,
            '',
            'Presenting account',
            history,
            glasses,
            obs,
            staff,
            'The planning conference has not reviewed this sheet.',
            'Diagnostic test results were retaken for planning. The assessment line is still blank.',
            '',
            body,
            '',
            'Planning uses these figures only after interpretation. None is recorded yet.',
        ]
    elif kind == 4:
        parts = [
            clinic,
            'Community clinic card',
            'Town ' + city,
            'Card ' + pid,
            'Examiner ' + examiner,
            'Month ' + session,
            'Desk ' + room + '. Card pages ' + pages + '.',
            '',
            'Age',
            age,
            '',
            history,
            glasses,
            obs,
            'The card was copied by hand from the lane worksheet. ' + staff,
            'Clinical test results follow in the order the stations were run.',
            '',
            body,
            '',
            'The card is the source for interpretation at the visit. The assessment box is empty.',
        ]
    elif kind == 5:
        parts = [
            clinic,
            'Full station list',
            'City ' + city,
            'Technician ' + examiner,
            'List month ' + session,
            'Accession ' + pid,
            'Subject age ' + age,
            'Door ' + room + '. List pages ' + pages + '.',
            '',
            history,
            glasses,
            obs,
            'Order follows the lab manual, which is not the outpatient form order.',
            staff,
            'Manual version is the current bench copy.',
            'Diagnostic test results:',
            '',
            body,
            '',
            'Interpretation is a later step. This extract stops at the raw figures.',
        ]
    elif kind == 6:
        parts = [
            'Fax transmittal',
            clinic,
            city,
            'From ' + examiner,
            'Session ' + session,
            'Fax room ' + room + '. Pages ' + pages + '.',
            '',
            'Re: clinic chart, clinical test results, second reading',
            'Record ' + pid,
            'Chart age ' + age,
            '',
            history,
            glasses,
            obs,
            staff,
            'The transmitting office did not attach an impression.',
            'The fax went out from the front desk with no cover note beyond this page.',
            '',
            body,
            '',
            'Second reader: interpretation belongs in your reply, not in this fax.',
        ]
    elif kind == 7:
        parts = [
            'Transcription of a diagnostic card',
            clinic + ', ' + city,
            'Examiner initials filed as ' + examiner,
            'Header ' + pid,
            'Transcribed ' + session,
            'Copy room ' + room + '. Pages ' + pages + '.',
            '',
            'Age on the card',
            age,
            '',
            'Margin note: ' + history,
            glasses,
            obs,
            staff,
            'Handwriting that could not be read was omitted rather than guessed.',
            'Smudged marks were left off. Diagnostic test results below follow the card order.',
            '',
            body,
            '',
            'The transcription stops at the figures so interpretation can be done fresh.',
        ]
    elif kind == 8:
        parts = [
            clinic,
            'Same-day progress sheet',
            'Provider ' + examiner,
            'Place ' + city,
            'Session ' + session,
            'Lane ' + room + '. Note pages ' + pages + '.',
            '',
            'Reason for the sheet',
            history,
            glasses,
            obs,
            staff,
            'The sheet was signed in the lane before the person left.',
            'Clinical test results were entered in the sequence performed. The assessment is blank.',
            '',
            body,
            '',
            'Sticker ' + pid,
            'Sticker age ' + age,
            'This progress sheet records figures for interpretation and leaves the assessment blank.',
        ]
    else:
        parts = [
            'Case report form',
            'Desk copy, ' + clinic,
            'City ' + city,
            'Form type: diagnostic test results',
            'Window ' + session,
            'Clerk ' + examiner,
            'Booth ' + room + '. Form pages ' + pages + '.',
            '',
            'Subject code ' + pid,
            'Age',
            age,
            '',
            'Narrative',
            history,
            glasses,
            obs,
            staff,
            'The form is a desk copy and not an enrollment record.',
            'Section B is the instrument capture. Do not treat a blank section as a measured figure.',
            '',
            body,
            '',
            'The section for interpretation is empty on purpose.',
        ]
    return NL.join(parts).strip()


def pick_filler(bag, banned):
    tries = 0
    while tries < 24:
        v = bag.pick(FILLERS)
        tries += 1
        if decimal.Decimal(v) not in banned:
            return v
    k = 0
    while k < len(FILLERS):
        if decimal.Decimal(FILLERS[k]) not in banned:
            return FILLERS[k]
        k += 1
    return 41


def make_pid(bag, style, banned, serial):
    letters = string.ascii_uppercase
    tries = 0
    while tries < 50:
        if style == 'ward':
            num = bag.randint(1000, 9999)
            letter = letters[bag.randint(0, 25)]
            pid = 'Ward-' + str(num) + '-' + letter
            groups = [decimal.Decimal(num)]
        elif style == 'cln':
            aa = bag.randint(10, 99)
            bb = bag.randint(1000, 9999)
            pid = 'CLN-' + str(aa) + '-' + str(bb)
            groups = [decimal.Decimal(aa), decimal.Decimal(bb)]
        else:
            num = bag.randint(10000, 99999)
            prefix = {
                'or': 'OR',
                'bx': 'BX',
                'hv': 'HV',
                'nb': 'NB',
                'ey': 'EY',
                'pd': 'PD',
                'sr': 'SR',
                'ln': 'LN',
            }[style]
            pid = prefix + '-' + str(num)
            groups = [decimal.Decimal(num)]
        ok = True
        g = 0
        while g < len(groups):
            if groups[g] in banned:
                ok = False
            g += 1
        if ok:
            return pid
        tries += 1
    return 'OR-' + str(70000 + serial)


def fact_banned(age, items):
    banned = set([decimal.Decimal(age)])
    for it in items:
        banned.add(decimal.Decimal(it['val']))
    return banned


def check_items_in_text(text, items):
    pos = 0
    k = 0
    while k < len(items):
        cue = items[k]['cue']
        j = find_whole(text, cue, pos)
        if j < 0:
            raise RuntimeError('missing cue')
        if k + 1 < len(items):
            j2 = find_whole(text, items[k + 1]['cue'], j + len(cue))
            if j2 < 0:
                raise RuntimeError('missing next cue')
            nxt = j2
        else:
            nxt = len(text)
        region = text[j:nxt]
        if not has_number_token(region, items[k]['val']):
            raise RuntimeError('missing value')
        if items[k]['loaded'] < 0 and items[k]['val'][:1] != '-':
            raise RuntimeError('missing minus')
        if items[k]['extra'] == 'eso' and items[k]['val'][:1] != '+':
            raise RuntimeError('missing plus')
        pos = j + len(cue)
        k += 1
    chosen = []
    for it in items:
        chosen.append(it['cue'])
    for group in CUES.values():
        for phrase in group:
            c = count_whole(text, phrase)
            if phrase in chosen:
                if c != 1:
                    raise RuntimeError('cue count')
            elif c != 0:
                raise RuntimeError('extra cue')


def check_row(row, items):
    if list(row.keys()) != ['id', 'sample_no', 'input', 'facts']:
        raise RuntimeError('row keys')
    if 'expected' in row:
        raise RuntimeError('expected')
    if not id_ok(row['id']):
        raise RuntimeError('id')
    if row['sample_no'] != SAMPLE_NO:
        raise RuntimeError('sample')
    facts = row['facts']
    if list(facts.keys()) != ['patient_id', 'age_years', 'tests']:
        raise RuntimeError('fact keys')
    pid = facts['patient_id']
    if not isinstance(pid, str) or pid.strip() == '':
        raise RuntimeError('pid')
    age = facts['age_years']
    if not isinstance(age, int) or age < 4 or age > 90:
        raise RuntimeError('age')
    tests = facts['tests']
    if not isinstance(tests, list) or len(tests) < 1 or len(tests) > 6:
        raise RuntimeError('tests')
    seen = set()
    if len(tests) != len(items):
        raise RuntimeError('len')
    i = 0
    while i < len(tests):
        item = tests[i]
        if list(item.keys()) != ['test', 'value']:
            raise RuntimeError('item keys')
        if item['test'] not in CUES:
            raise RuntimeError('enum')
        if item['test'] in seen:
            raise RuntimeError('dup test')
        seen.add(item['test'])
        if item['test'] != items[i]['test']:
            raise RuntimeError('order')
        if item['value'] != items[i]['loaded']:
            raise RuntimeError('loaded')
        i += 1
    text = row['input']
    if not isinstance(text, str) or len(text) < 400:
        raise RuntimeError('short')
    if not has_whole(text, pid):
        raise RuntimeError('pid missing')
    if not has_number_token(text, str(age)):
        raise RuntimeError('age missing')
    for key in CUES:
        if key in text:
            raise RuntimeError('raw enum')
    check_items_in_text(text, items)


def build_rows(seed, n):
    if n < 1:
        return []
    bag = Bag(seed)
    shift_p = bag.randint(0, len(PROFILES) - 1)
    shift_t = bag.randint(0, 9)
    site_order = bag.shuffle(list(range(10)))
    ex_order = bag.shuffle(list(range(10)))
    style_order = bag.shuffle(list(range(10)))
    assigned = []
    pidxs = []
    i = 0
    while i < n:
        pidx = (i + shift_p) % len(PROFILES)
        assigned.append(list(PROFILES[pidx]))
        pidxs.append(pidx)
        i += 1
    seen = set()
    for tests in assigned:
        for t in tests:
            seen.add(t)
    if len(seen) < 2:
        if len(assigned[0]) < 6 and 'stereoacuity_arcsec' not in assigned[0]:
            assigned[0].append('stereoacuity_arcsec')
        elif len(assigned[0]) < 6 and 'npc_break_cm' not in assigned[0]:
            assigned[0].append('npc_break_cm')
    rows = []
    cue_i = {}
    i = 0
    while i < n:
        pidx = pidxs[i]
        kind = (i + shift_t) % 10
        if pidx in FORCE_AGE:
            age = FORCE_AGE[pidx]
        else:
            age = bag.pick(AGE_POOL)
        if pidx in FORCE_VAL:
            forced = FORCE_VAL[pidx]
        else:
            forced = {}
        items = build_items(bag, assigned[i], forced, age, kind, cue_i)
        banned = fact_banned(age, items)
        room = pick_filler(bag, banned)
        banned.add(decimal.Decimal(room))
        pages = pick_filler(bag, banned)
        banned.add(decimal.Decimal(pages))
        pid = make_pid(bag, STYLES[style_order[i % 10]], banned, i)
        if age < 18:
            history = bag.pick(PED_HIST)
        else:
            history = bag.pick(ADULT_HIST)
        site = site_order[i % 10]
        m = {
            'clinic': CLINICS[site],
            'city': CITIES[site],
            'examiner': EXAMINERS[ex_order[i % 10]],
            'month': bag.pick(MONTHS),
            'year': '2026',
            'history': history,
            'pid': pid,
            'age': str(age),
            'room': str(room),
            'pages': str(pages),
            'glasses': bag.pick(GLASSES),
            'obs': bag.pick(OBS),
            'staff': staff_note(len(items)),
        }
        body = render_body(kind, items)
        text = frame(kind, m, body)
        facts = {
            'patient_id': pid,
            'age_years': age,
            'tests': [],
        }
        for it in items:
            facts['tests'].append({'test': it['test'], 'value': it['loaded']})
        row = {
            'id': 'v-813-' + f'{i:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        }
        check_row(row, items)
        rows.append(row)
        i += 1
    seen_ids = set()
    seen_fold = set()
    wording = {}
    enums = set()
    clin = 0
    diag = 0
    ages = set()
    for row in rows:
        if row['id'] in seen_ids:
            raise RuntimeError('dup id')
        seen_ids.add(row['id'])
        fk = fold_key(row['input'])
        if fk in seen_fold:
            raise RuntimeError('dup input')
        seen_fold.add(fk)
        wk = wording_key(row['input'])
        wording[wk] = wording.get(wk, 0) + 1
        for item in row['facts']['tests']:
            enums.add(item['test'])
        ages.add(row['facts']['age_years'])
        if 'clinical test results' in row['input']:
            clin += 1
        if 'diagnostic test results' in row['input']:
            diag += 1
    if len(enums) < 2:
        raise RuntimeError('enums')
    if n >= 2:
        for wk in wording:
            if wording[wk] > n // 2:
                raise RuntimeError('wording')
    if n >= 10:
        if clin < 1 or diag < 1:
            raise RuntimeError('coverage')
        if 4 not in ages or 90 not in ages:
            raise RuntimeError('ages')
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args()
    rows = build_rows(args.seed, args.per_task)
    chunks = []
    for row in rows:
        chunks.append(json.dumps(row, allow_nan=False))
    text = NL.join(chunks)
    if text:
        text = text + NL
    sys.stdout.write(text)


if __name__ == '__main__':
    main()
