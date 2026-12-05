import argparse
import hashlib
import json
import sys

SAMPLE = 1485

KINDS = [
    'operating_rule',
    'qualification_guideline',
    'training_program',
    'testing_program',
]

KIND_CUES = {
    'operating_rule': ['operating rule', 'operating procedure'],
    'qualification_guideline': ['qualification guideline', 'qualification standard'],
    'training_program': ['training program', 'training curriculum'],
    'testing_program': ['testing program', 'proficiency test'],
}

YES = ['included', 'present', 'stated']
NO = ['absent', 'omitted']

NAMES = {
    'operating_rule': [
        'Cedar Valley Dispatch Manual',
        'Northline Yard Movement Book',
        'Harbor Belt Switching Instructions',
        'Mesa Line Crew Manual',
        'Oak Ferry Terminal Book',
    ],
    'qualification_guideline': [
        'Summit Haul Engineer Criteria',
        'Red Mesa Driver Hiring Notes',
        'Lakeshore Conductor Eligibility Sheet',
        'Canyon Gate Crew Criteria',
        'Pine Hollow Road Notes',
    ],
    'training_program': [
        'Ironwood New Hire Course',
        'Bluepine Recertification Course',
        'Westfork Apprentice Course',
        'Little River Dock Course',
    ],
    'testing_program': [
        'Granite Pass Brake Exam',
        'Elm Street Signal Exam',
        'Copper Ridge Knowledge Exam',
        'Fairview Switch Exam',
    ],
}

CLAUSES = [
    ('Brake gear checked on the yearly cycle.', 'Brake gear is checked once each year.'),
    ('Engineers finish recertification study before a solo trip.', 'Engineers finish recertification study before returning to duty.'),
    ('New hires ride with a mentor before solo work.', 'New hires complete mentor rides before solo work.'),
    ('Signal indications reviewed with a supervisor.', 'Signal indications are reviewed on a supervisor ride.'),
    ('Air-brake walkaround recorded in the duty log.', 'Air-brake walkaround is written in the duty log.'),
    ('Yard limits observed at restricted speed.', 'Yard limits are kept at restricted speed.'),
    ('Radio calls use the assigned channel.', 'Radio calls stay on the assigned channel.'),
    ('Hours behind the controls logged each tour.', 'Hours behind the controls are logged each tour.'),
    ('Coupler pins examined before a shove move.', 'Coupler pins are looked over before a shove move.'),
    ('Handbrakes applied on standing equipment.', 'Handbrakes are set on standing equipment.'),
    ('Medical cards renewed before expiration.', 'Medical cards are renewed before the printed date.'),
    ('Vision checks completed before duty.', 'Vision checks are completed at the clinic.'),
    ('Roadway worker protection briefed before the shift.', 'Roadway worker protection is briefed at shift start.'),
    ('Hazmat papers checked before departure.', 'Hazmat papers are checked at the dock.'),
    ('Speed limiters sealed against tampering.', 'Speed limiters remain sealed on the power unit.'),
    ('Fatigue reports filed after an extra board call.', 'Fatigue reports are filed with the crew office.'),
]

ROUTES = [
    'North Spur',
    'Harbor Lead',
    'Mesa Local',
    'Oak Branch',
    'Pine Turn',
    'Fairview Extra',
    'Little River Job',
    'Canyon Shift',
    'West Dock',
    'Summit Main',
]

OFFICES = [
    'Cedar Division Safety Office',
    'Northline Compliance Desk',
    'Harbor Belt Review Desk',
    'Summit Haul File Room',
    'Red Mesa Crew Office',
    'Lakeshore Records Desk',
    'Ironwood Course Desk',
    'Bluepine Class Desk',
    'Granite Pass Exam Desk',
    'Elm Street Review Desk',
]

MARKS = [
    'wool',
    'flint',
    'cinder',
    'marrow',
    'thistle',
    'pewter',
    'linden',
    'cobalt',
    'yarrow',
    'jasper',
]

COUNT_CYCLE = [2, 1, 3, 2, 4, 1, 3, 2, 3, 2]
MODES = ['absent', 'short', 'slower', 'faster', 'zero', 'nodoc', 'meet']

HEADERS = [
    'MEMORANDUM',
    'FIELD WORKSHEET',
    'HEARING EXHIBIT',
    'NIGHT DESK LOG',
    'REGIONAL FILE COPY',
    'MAILROOM TRANSMITTAL',
    'BINDER PULL SHEET',
    'PHOTOCOPY JOB',
    'ARCHIVE REQUEST',
    'JOINT FOLDER',
]

PURPOSES = [
    'An inspector would examine the enclosed pages for compliance with regulations and with safety standards.',
    'The inspection file is for an examiner to examine the company pages against regulations and safety standards.',
    'Use these pages to examine the company document for compliance with the copied regulations and safety standards.',
    'The night desk saved these pages so an inspector can examine compliance with regulations and safety standards.',
    'Hearing staff copied these pages for an inspector to examine compliance with regulations and safety standards.',
    'The mailroom passed along these pages for an inspector to examine compliance with regulations and safety standards.',
    'The binder was pulled so an inspector can examine the company pages for compliance with regulations and safety standards.',
    'This photocopy set is what an inspector examines for compliance with regulations and safety standards.',
    'Archive staff sent these pages for an inspector to examine compliance with regulations and safety standards.',
    'The joint folder holds the pages an inspector examines for compliance with regulations and safety standards.',
]

NOTES = [
    'Sticky note from the night clerk: pages were copied from the bound book, not retyped.',
    'The second page was upside down in the folder and was turned before copying.',
    'A coffee stain covers the margin. The wording under it was still readable.',
    'The file tab was torn. The title was read from the first page.',
    'An exhibit sticker sits on the old tab. The title line was left clear.',
    'The mailroom marked the back. No wording was covered.',
    'The binder ring punched the left margin. No words were lost.',
    'The photocopy is light on the last line. The clerk rechecked each word.',
    'Two copies were in the folder. This is the one with clerk initials on the jacket.',
    'The schedule sheet was clipped behind the company pages. Both are copied here.',
]

CLOSINGS = [
    'End of memorandum. The inspection file keeps this copy.',
    'End of worksheet. The desk keeps this copy with the jacket.',
    'End of exhibit. Hearing staff keep this copy with the jacket.',
    'End of log entry. The night desk keeps this copy.',
    'End of regional copy. The file room keeps the jacket with it.',
    'End of transmittal. The mailroom copy stays with the jacket.',
    'End of binder pull. The shelf copy stays with the jacket.',
    'End of photocopy job. The clerk keeps this copy with the jacket.',
    'End of archive request. The archive copy stays with the jacket.',
    'End of joint folder. Both sources stay with the jacket.',
]

BANNERS = [
    'SCHEDULE BLOCK',
    'ROW EXTRACT',
    'EXCERPT PAIR',
    'CITED ROW',
    'FILE ROW',
    'SHEET ROW',
    'PAGE ROW',
    'CARD ROW',
    'SLIP ROW',
    'ENTRY ROW',
]

ID_LABEL = [
    'Safety schedule row identifier',
    'Regulation sheet row tag',
    'Control excerpt row tag',
    'Code card row tag',
    'Compliance sheet row tag',
    'Statute page row tag',
    'Safety card row tag',
    'Regulation slip row tag',
    'Control slip row tag',
    'Code page row tag',
]

SCHED_LABEL = [
    'Safety schedule wording',
    'Regulation wording',
    'Control excerpt wording',
    'Code card wording',
    'Compliance sheet wording',
    'Statute page wording',
    'Safety card wording',
    'Regulation slip wording',
    'Control slip wording',
    'Code page wording',
]

CO_LABEL = [
    'Company page wording',
    'Manual page wording',
    'Book page wording',
    'House page wording',
    'Firm page wording',
    'Shop page wording',
    'Crew book wording',
    'Local page wording',
    'Line book wording',
    'Yard book wording',
]

VERBS = [
    'lists',
    'shows',
    'reads',
    'carries',
    'holds',
    'lists',
    'shows',
    'reads',
    'carries',
    'holds',
]

SCHED_H_PRE = [
    'Safety schedule hour column',
    'Regulation sheet hour cell',
    'Control excerpt hour figure',
    'Code card hour entry',
    'Compliance sheet hour cell',
    'Statute page hour column',
    'Safety card hour entry',
    'Regulation slip hour cell',
    'Control slip hour column',
    'Code page hour entry',
]

SCHED_M_PRE = [
    'Safety schedule month column',
    'Regulation sheet month cell',
    'Control excerpt month figure',
    'Code card month entry',
    'Compliance sheet month cell',
    'Statute page month column',
    'Safety card month entry',
    'Regulation slip month cell',
    'Control slip month column',
    'Code page month entry',
]

CO_H_PRE = [
    'Company hour column',
    'Manual hour cell',
    'Book hour figure',
    'House hour entry',
    'Firm hour cell',
    'Shop hour column',
    'Crew book hour entry',
    'Local hour cell',
    'Line book hour column',
    'Yard book hour entry',
]

CO_M_PRE = [
    'Company month column',
    'Manual month cell',
    'Book month figure',
    'House month entry',
    'Firm month cell',
    'Shop month column',
    'Crew book month entry',
    'Local month cell',
    'Line book month column',
    'Yard book month entry',
]

TAILS = [
    'beside this row for crew work on the assigned run.',
    'for the crew on this run after the page was copied.',
    'on the copied page for the crew working this run.',
    'in the margin of the copied page for this crew.',
    'along the row for the crew that works this run.',
    'with the row for crew work copied onto this page.',
    'under the row label for the crew on this run.',
    'next to the row for crew work on this run today.',
    'inside the row block for the crew on this run.',
    'within the row block for crew work on this run.',
]

ELEM_PRE = [
    'Element on the worksheet is ',
    'Element in the crosswalk is ',
    'Element in the margin note is ',
    'Element on the file tick is ',
    'Element in the review grid is ',
    'Element on the jacket tick is ',
    'Element in the pencil note is ',
    'Element on the comparison sheet is ',
    'Element in the exhibit note is ',
    'Element on the desk copy is ',
]

JACKET_PRE = [
    'Jacket mark on the file reads ',
    'Review jacket class is ',
    'Exhibit index class is ',
    'Night log class is ',
    'Regional index class is ',
    'Transmittal class is ',
    'Binder index class is ',
    'Photocopy index class is ',
    'Archive index class is ',
    'Folder index class is ',
]

ORDERS = [
    ['sched_text', 'sched_h', 'sched_m', 'co_text', 'co_h', 'co_m', 'elem', 'id'],
    ['id', 'elem', 'co_text', 'co_h', 'co_m', 'sched_text', 'sched_h', 'sched_m'],
    ['co_text', 'sched_text', 'co_h', 'sched_h', 'co_m', 'sched_m', 'elem', 'id'],
    ['sched_m', 'sched_h', 'sched_text', 'id', 'co_m', 'co_h', 'co_text', 'elem'],
    ['id', 'sched_text', 'co_text', 'elem', 'sched_h', 'co_h', 'sched_m', 'co_m'],
    ['co_m', 'co_h', 'co_text', 'elem', 'id', 'sched_m', 'sched_h', 'sched_text'],
    ['sched_text', 'co_text', 'id', 'elem', 'sched_m', 'co_m', 'sched_h', 'co_h'],
    ['elem', 'id', 'co_h', 'sched_h', 'co_m', 'sched_m', 'co_text', 'sched_text'],
    ['id', 'co_text', 'sched_text', 'co_m', 'sched_m', 'elem', 'co_h', 'sched_h'],
    ['sched_h', 'co_h', 'sched_m', 'co_m', 'id', 'elem', 'sched_text', 'co_text'],
]

FIELDS = ['id', 'sched_text', 'sched_h', 'sched_m', 'co_text', 'co_h', 'co_m', 'elem']

SUBJECTS = {
    'operating_rule': 'Subject is carrier operating rules for crew use on the run.',
    'qualification_guideline': 'Subject is employee qualification guidelines for hiring onto the run.',
    'training_program': 'Subject is a carrier training program for workers learning the run.',
    'testing_program': 'Subject is a carrier testing program for workers checked on the run.',
}


def draw(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], 'big')


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def nxt(self):
        n = self.n
        self.n += 1
        return draw(self.seed, n)


def fail(msg):
    sys.stderr.write(msg + '\n')
    raise SystemExit(1)


def bounded(text, phrase, ignore_case=False):
    if not isinstance(phrase, str) or not phrase.strip():
        return False
    hay = text.casefold() if ignore_case else text
    needle = phrase.casefold() if ignore_case else phrase
    start = 0
    while True:
        at = hay.find(needle, start)
        if at < 0:
            return False
        before = hay[at - 1] if at else ''
        after_at = at + len(needle)
        after = hay[after_at] if after_at < len(hay) else ''
        if (before == '' or not before.isalnum()) and (after == '' or not after.isalnum()):
            return True
        start = at + 1


def number_in(text, value):
    token = str(value)
    start = 0
    while True:
        at = text.find(token, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ''
        after_at = at + len(token)
        after = text[after_at] if after_at < len(text) else ''
        before_ok = before == '' or (not before.isdigit() and before != '.')
        after_ok = after == '' or (not after.isdigit() and after not in '.,')
        if before_ok and after_ok:
            return True
        start = at + 1


def choose_hours(mode, a, b):
    ladder = (4, 8, 16, 20, 32, 40)
    if mode == 'zero':
        return 0, 0
    if mode == 'absent':
        return (8, 16, 20, 32, 40)[a % 5], 0
    if mode == 'short':
        floor = (8, 16, 20, 32, 40)[a % 5]
        below = [h for h in ladder if h < floor]
        return floor, below[b % len(below)]
    if mode == 'faster':
        floor = (4, 8, 16, 20)[a % 4]
        above = [h for h in ladder if h > floor]
        return floor, above[b % len(above)]
    hour = ladder[a % len(ladder)]
    return hour, hour


def choose_months(mode, a, b):
    months = (6, 12, 18, 24, 36)
    if mode in ('absent', 'nodoc'):
        return months[a % 5], 0
    if mode == 'slower':
        req = (6, 12, 18)[a % 3]
        longer = [m for m in months if m > req]
        return req, longer[b % len(longer)]
    if mode == 'faster':
        req = (18, 24, 36)[a % 3]
        shorter = [m for m in months if m < req]
        return req, shorter[b % len(shorter)]
    month = months[a % 5]
    return month, month


def pick_name(bag, kind, used):
    options = NAMES[kind]
    start = bag.nxt() % len(options)
    for step in range(len(options)):
        name = options[(start + step) % len(options)]
        if name not in used:
            used.add(name)
            return name
    return options[start]


def req_id(index, j):
    return 'R-' + str(71 + (index % 5) + j * 5)


def block_lines(layout, req):
    verb = VERBS[layout]
    tail = TAILS[layout]
    parts = {
        'id': [ID_LABEL[layout] + ' ' + req['id'] + '.'],
        'sched_text': [SCHED_LABEL[layout], req['regulation_text']],
        'co_text': [CO_LABEL[layout], req['carrier_text']],
        'sched_h': [
            SCHED_H_PRE[layout] + ' ' + verb + ' ' + str(req['minimum_required']) + ' hours ' + tail
        ],
        'sched_m': [
            SCHED_M_PRE[layout] + ' ' + verb + ' ' + str(req['frequency_required']) + ' months as the repeat cycle ' + tail
        ],
        'co_h': [
            CO_H_PRE[layout] + ' ' + verb + ' ' + str(req['carrier_value']) + ' hours ' + tail
        ],
        'co_m': [
            CO_M_PRE[layout] + ' ' + verb + ' ' + str(req['frequency_carrier']) + ' months as the repeat cycle ' + tail
        ],
        'elem': [ELEM_PRE[layout] + req['element_cue'] + '.'],
    }
    lines = [BANNERS[layout]]
    for key in ORDERS[layout]:
        lines.extend(parts[key])
    return lines


def render(layout, mark, office, route, name, kind_cue, kind, reqs):
    header = [
        HEADERS[layout],
        'Packet mark ' + mark,
        'Office named on the jacket: ' + office,
        PURPOSES[layout],
        SUBJECTS[kind],
        NOTES[layout],
    ]
    title = [
        'Document title on the jacket',
        name,
        JACKET_PRE[layout] + kind_cue + '.',
        'Route named on the jacket: ' + route,
    ]
    body = []
    for req in reqs:
        body.extend(block_lines(layout, req))
    closing = [CLOSINGS[layout], 'Sign-off: ______']
    if layout % 2 == 0:
        parts = header + title + body + closing
    else:
        parts = header + body + title + closing
    return '\n'.join(parts)


def template_of(text):
    replaced = []
    i = 0
    while i < len(text):
        if text[i].isdigit():
            while i < len(text) and text[i].isdigit():
                i += 1
            replaced.append('0')
        else:
            replaced.append(text[i])
            i += 1
    raw = ''.join(replaced)
    folded = []
    i = 0
    while i < len(raw):
        if raw[i].isspace():
            while i < len(raw) and raw[i].isspace():
                i += 1
            folded.append(' ')
        else:
            folded.append(raw[i])
            i += 1
    return ''.join(folded)


def check(rows):
    seen_ids = set()
    seen_inputs = set()
    templates = {}
    kinds = set()
    elements = set()
    for order in ORDERS:
        if sorted(order) != sorted(FIELDS):
            fail('order')
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            fail('row keys')
        if row['sample_no'] != SAMPLE or type(row['sample_no']) is not int:
            fail('sample_no')
        ident = row['id']
        body = ident[2:] if ident.startswith('v-') else ''
        if not ident.startswith('v-') or not 1 <= len(body) <= 40 or not all(c.isalnum() or c == '-' for c in body):
            fail('id')
        if ident in seen_ids:
            fail('dup id')
        seen_ids.add(ident)
        folded = ' '.join(row['input'].split()).casefold()
        if folded in seen_inputs:
            fail('dup input')
        seen_inputs.add(folded)
        key = template_of(row['input'])
        templates[key] = templates.get(key, 0) + 1
        facts = row['facts']
        if set(facts) != {'carrier_item', 'requirements'}:
            fail('facts keys')
        item = facts['carrier_item']
        if set(item) != {'name', 'kind'} or item['kind'] not in KIND_CUES or not item['name'].strip():
            fail('carrier item')
        kinds.add(item['kind'])
        if not bounded(row['input'], item['name']):
            fail('name')
        if not any(bounded(row['input'], cue, True) for cue in KIND_CUES[item['kind']]):
            fail('kind cue')
        if not isinstance(facts['requirements'], list) or not facts['requirements']:
            fail('requirements')
        for req in facts['requirements']:
            if set(req) != {
                'id',
                'regulation_text',
                'carrier_text',
                'element_present',
                'minimum_required',
                'carrier_value',
                'frequency_required',
                'frequency_carrier',
            }:
                fail('req keys')
            if req['element_present'] not in ('yes', 'no'):
                fail('element')
            elements.add(req['element_present'])
            for key in ('id', 'regulation_text', 'carrier_text'):
                if not isinstance(req[key], str) or not req[key].strip() or not bounded(row['input'], req[key]):
                    fail('string')
            for key in ('minimum_required', 'carrier_value', 'frequency_required', 'frequency_carrier'):
                if type(req[key]) is not int or not number_in(row['input'], req[key]):
                    fail('number')
            cues = YES if req['element_present'] == 'yes' else NO
            if not any(bounded(row['input'], cue, True) for cue in cues):
                fail('element cue')
    if len(rows) >= 2:
        if len(kinds) < 2 or len(elements) < 2:
            fail('enum variety')
        if max(templates.values()) > len(rows) // 2:
            fail('template variety')


def generate(seed, n):
    bag = Bag(seed)
    rot = bag.nxt() % 10
    used = set()
    yes_i = 0
    no_i = 0
    kind_k = {kind: 0 for kind in KINDS}
    rows = []
    for i in range(n):
        kind = KINDS[(i + rot) % 4]
        n_req = COUNT_CYCLE[(i + rot) % 10]
        k = kind_k[kind]
        kind_k[kind] = k + 1
        kind_cue = KIND_CUES[kind][k % 2]
        name = pick_name(bag, kind, used)
        route = ROUTES[(i + rot) % len(ROUTES)]
        office = OFFICES[(i + rot) % len(OFFICES)]
        if n > len(MARKS):
            mark = MARKS[i % len(MARKS)] + ' ' + MARKS[(i // len(MARKS)) % len(MARKS)]
        else:
            mark = MARKS[i]
        layout = i % 10
        start = bag.nxt() % len(CLAUSES)
        views = []
        requirements = []
        for j in range(n_req):
            mode = MODES[(i + j) % len(MODES)]
            ha, hb = bag.nxt(), bag.nxt()
            ma, mb = bag.nxt(), bag.nxt()
            minimum_required, carrier_value = choose_hours(mode, ha, hb)
            frequency_required, frequency_carrier = choose_months(mode, ma, mb)
            element = 'no' if mode == 'absent' else 'yes'
            if element == 'yes':
                element_cue = YES[yes_i % len(YES)]
                yes_i += 1
            else:
                element_cue = NO[no_i % len(NO)]
                no_i += 1
            regulation_text, carrier_text = CLAUSES[(start + j) % len(CLAUSES)]
            if element == 'no':
                carrier_text = 'NONE'
            ident = req_id(i, j)
            requirements.append({
                'id': ident,
                'regulation_text': regulation_text,
                'carrier_text': carrier_text,
                'element_present': element,
                'minimum_required': minimum_required,
                'carrier_value': carrier_value,
                'frequency_required': frequency_required,
                'frequency_carrier': frequency_carrier,
            })
            views.append({
                'id': ident,
                'regulation_text': regulation_text,
                'carrier_text': carrier_text,
                'element_cue': element_cue,
                'minimum_required': minimum_required,
                'carrier_value': carrier_value,
                'frequency_required': frequency_required,
                'frequency_carrier': frequency_carrier,
            })
        text = render(layout, mark, office, route, name, kind_cue, kind, views)
        rows.append({
            'id': 'v-t1485-' + '%02d' % i,
            'sample_no': SAMPLE,
            'input': text,
            'facts': {
                'carrier_item': {'name': name, 'kind': kind},
                'requirements': requirements,
            },
        })
    check(rows)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int, dest='per_task')
    args = parser.parse_args(argv)
    for row in generate(args.seed, args.per_task):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
