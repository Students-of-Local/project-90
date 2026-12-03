import argparse
import hashlib
import json
import sys

# Blind validation rows for repro shop job orders.

NL = chr(10)
SAMPLE_NO = 1212

WORK_TYPES = [
    'printing',
    'copying',
    'collating',
    'binding',
    'laminating',
    'mailing_prep',
    'other',
]

CUE_WORDS = {
    'printing': ['print', 'printing'],
    'copying': ['copy', 'copies', 'copying'],
    'collating': ['collate', 'collating'],
    'binding': ['bind', 'binding'],
    'laminating': ['laminate', 'laminating'],
    'mailing_prep': ['mailing', 'insert', 'fold'],
    'other': ['other'],
}

CUE_VARIANTS = {
    'printing': [
        'printing the lobby handouts',
        'printing the staff directory',
    ],
    'copying': [
        'copying the membership roster',
        'copying the training manual',
    ],
    'collating': [
        'collating the board sections',
        'collating the workshop handouts',
    ],
    'binding': [
        'binding the quarterly reports',
        'binding the field manuals',
    ],
    'laminating': [
        'laminating the trail maps',
        'laminating the desk charts',
    ],
    'mailing_prep': [
        'mailing the donor notices',
        'mailing the renewal letters',
    ],
    'other': [
        'other shop task for the welcome kits',
        'other shop task for the badge reels',
    ],
}

UNITS = [
    'sheets',
    'pages',
    'sets',
    'booklets',
    'cards',
    'posters',
    'leaflets',
    'labels',
    'brochures',
    'pads',
]

PRIMARY = [
    'Bond paper 20lb',
    'Card stock 65lb',
    'Cover stock 80lb',
    'Vellum 24lb',
    'Index stock 90lb',
    'Clear report covers',
    'Tab dividers 5cut',
    'Catalog sleeves',
    'Window mailers No10',
    'Vinyl pockets',
    'Acetate overlays',
    'Kraft wrappers',
]

SECONDARY = [
    'Spiral coils 9mm',
    'Pouches 5mil',
    'Film roll 25in',
    'Chipboard backs',
    'Rubber bands',
    'Toner cartridge black',
    'Staple wire',
    'Glue sticks',
    'Shrink wrap rolls',
    'Cotton gloves',
    'Corrugated cartons',
    'Metal clips',
    'Waxed cord',
]

NAME_DIGITS = {5, 9, 10, 20, 24, 25, 65, 80, 90}

REQUESTERS = [
    'Mina Cho',
    'Evan Brooks',
    'Priya Shah',
    'Owen Blake',
    'Lila Grant',
    'Noah Peck',
    'Sara Kim',
    'Joel Hart',
    'Ada Ruiz',
    'Ben Cole',
]

OFFICES = [
    'City Clerk',
    'Parks Desk',
    'Records Room',
    'Facilities Desk',
    'Finance Window',
    'Library Desk',
    'Harbor League',
    'Clinic Admin',
    'Works Yard',
    'School Board',
]

PLACES = [
    'west shelf',
    'lobby bins',
    'front ledge',
    'cage B',
    'south wall',
    'suite door',
    'cabinet C',
    'bay rail',
    'clerk cage',
    'hall table',
]

CLOSINGS = [
    'Leave the finished stack on the west shelf.',
    'Ring the clerk desk when the run is done.',
    'File this ticket beside the finished stack.',
    'Hold the stack for pickup at the lobby.',
    'Mark the clock time on the back when done.',
    'Send a runner when the stack is ready.',
    'Keep the ticket with the finished stack.',
    'Do not start until the stock is on the bench.',
    'The supervisor will initial the ticket at the end.',
    'Park the stack on cabinet C for pickup.',
]

PREFIXES = [
    'JO', 'WO', 'TK', 'RJ', 'CC', 'BD', 'MS', 'GN', 'SC', 'PK', 'HX', 'LM',
]

BANDS = [
    (1, 1),
    (2, 18),
    (40, 180),
    (200, 750),
    (800, 999),
    (1000, 2400),
    (2401, 8600),
    (10000, 18000),
    (12, 36),
    (3200, 6400),
]

COUNTS = [2, 1, 4, 3, 2, 2, 1, 3, 4, 2]


class Pick:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def digest(self):
        seed = self.seed
        n = self.n
        raw = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n += 1
        return raw

    def uint(self, mod):
        return int.from_bytes(self.digest(), 'big') % mod

    def shuffle(self, seq):
        items = list(seq)
        i = len(items) - 1
        while i > 0:
            j = self.uint(i + 1)
            items[i], items[j] = items[j], items[i]
            i -= 1
        return items


def fail(msg):
    sys.stderr.write(str(msg) + NL)
    raise SystemExit(1)


def fmt_num(n):
    if n < 0:
        return '-' + str(-n)
    return str(n)


def has_term(text, term):
    if not term:
        return False
    start = 0
    n = len(text)
    m = len(term)
    while True:
        i = text.find(term, start)
        if i < 0:
            return False
        left = text[i - 1] if i > 0 else ''
        right = text[i + m] if i + m < n else ''
        if (not left.isalnum()) and (not right.isalnum()):
            return True
        start = i + 1


def take_num(start, used):
    n = start
    while n <= 0 or n in used or n in NAME_DIGITS:
        n += 1
    used.add(n)
    return n


def cycle_fill(pick, pool, n):
    out = []
    while len(out) < n:
        out.extend(pick.shuffle(pool))
    return out[:n]


def assign_types(pick, n):
    out = []
    while len(out) < n:
        out.extend(pick.shuffle(WORK_TYPES))
    out = out[:n]
    if n >= 2 and len(set(out)) < 2:
        for candidate in WORK_TYPES:
            if candidate != out[0]:
                out[1] = candidate
                break
    return out


def choose_quantity(pick, index, used):
    lo, hi = BANDS[index % len(BANDS)]
    if lo == hi:
        raw = lo
    else:
        raw = lo + pick.uint(hi - lo + 1)
    return take_num(raw, used)


def choose_materials(pick, index, quantity, used):
    count = COUNTS[index % len(COUNTS)]
    primaries = pick.shuffle(PRIMARY)
    secondaries = pick.shuffle(SECONDARY)
    names = [primaries[0]]
    for name in secondaries:
        if len(names) >= count:
            break
        names.append(name)
    mats = []
    j = 0
    while j < len(names):
        name = names[j]
        if j == 0:
            raw = quantity + 1 + pick.uint((quantity // 25) + 3)
        elif index % 10 == 4 and j == 1:
            raw = 1
        else:
            raw = 1 + pick.uint(7)
        amount = take_num(raw, used)
        mats.append({'name': name, 'amount': amount})
        j += 1
    return mats


def choose_originals(pick, used):
    raw = 3 + pick.uint(28)
    return take_num(raw, used)


def choose_order(pick, used_nums, used_orders):
    tries = 0
    while tries < 25:
        tries += 1
        prefix = PREFIXES[pick.uint(len(PREFIXES))]
        raw = 1000 + pick.uint(9000)
        if raw in used_nums or raw in NAME_DIGITS:
            continue
        order = prefix + '-' + str(raw)
        if order in used_orders:
            continue
        used_orders.add(order)
        used_nums.add(raw)
        return order
    raw = 1000
    while True:
        if raw not in used_nums and raw not in NAME_DIGITS:
            order = 'ZX-' + str(raw)
            if order not in used_orders:
                used_orders.add(order)
                used_nums.add(raw)
                return order
        raw += 1


def stock_lines(materials, pattern):
    lines = []
    for m in materials:
        lines.append(pattern.format(amount=fmt_num(m['amount']), name=m['name']))
    return lines


def render_jacket(c):
    lines = [
        'NORTH ANNEX SHOP',
        'JOB JACKET',
        '',
        'Ticket {order_number}'.format(**c),
        'Opened by: {requester}'.format(**c),
        'For office: {office}'.format(**c),
        'Due day: Friday',
        'Deliver to: {place}'.format(**c),
        'Event: spring meeting',
        'Source originals counted: {originals}'.format(originals=fmt_num(c['originals'])),
        '',
        'Instruction line from the clerk: {cue_phrase}.'.format(**c),
        '',
        'Finished run on this jacket: {qty} {unit}.'.format(
            qty=fmt_num(c['quantity']), unit=c['unit']
        ),
        '',
        'Materials to pull',
    ]
    lines.extend(stock_lines(c['materials'], 'Draw {amount} - {name}'))
    lines.append('')
    lines.append(c['closing'])
    return NL.join(lines)


def render_counter(c):
    lines = [
        'HARBOR WINDOW',
        'COUNTER SLIP',
        '',
        'Taken for: {office}'.format(**c),
        'Window side: west',
        'Priority: same day',
        'Clerk on duty: {requester}'.format(**c),
        'Event: lobby exhibit',
        'Originals received: {originals}'.format(originals=fmt_num(c['originals'])),
        '',
        'Supplies counted out before the run:',
    ]
    lines.extend(stock_lines(c['materials'], '{name} issued {amount}'))
    lines.append('')
    lines.append('Window staff wrote: {cue_phrase}.'.format(**c))
    lines.append(
        'Hand back {qty} {unit} with this slip.'.format(
            qty=fmt_num(c['quantity']), unit=c['unit']
        )
    )
    lines.append('')
    lines.append('Slip id at the foot: {order_number}'.format(**c))
    lines.append('Leave it at: {place}'.format(**c))
    lines.append(c['closing'])
    return NL.join(lines)


def render_traveler(c):
    lines = [
        'WEST LINE',
        'SHOP TRAVELER',
        '',
        'Shift: second',
        'Asked by: {requester}'.format(**c),
        'Customer office: {office}'.format(**c),
        'Drop point: {place}'.format(**c),
        'Event: friday briefing',
        'Originals on the clipboard: {originals}'.format(originals=fmt_num(c['originals'])),
        '',
        'Operation note',
        'Line lead wrote: {cue_phrase}.'.format(**c),
        '',
        'Count block',
        'To produce    {qty}'.format(qty=fmt_num(c['quantity'])),
        'Unit          {unit}'.format(**c),
        'Traveler      {order_number}'.format(**c),
        '',
        'Issue log',
    ]
    lines.extend(stock_lines(c['materials'], '{name}    {amount}'))
    lines.append('')
    lines.append(c['closing'])
    return NL.join(lines)


def render_bench(c):
    lines = [
        'BENCH TICKET {order_number}'.format(**c),
        '',
        'Station: east bench',
        'Title: board run',
        'Date: Wednesday',
        'Requested by: {requester}'.format(**c),
        'Office: {office}'.format(**c),
        'Event: east wing move',
        'Incoming originals: {originals}'.format(originals=fmt_num(c['originals'])),
        '',
        'The bench ticket says to handle this by {cue_phrase}.'.format(**c),
        '',
        'The ticket calls for {qty} {unit} on this run.'.format(
            qty=fmt_num(c['quantity']), unit=c['unit']
        ),
        '',
    ]
    lines.extend(stock_lines(
        c['materials'],
        'Staged part: {name} with {amount} on the cart.',
    ))
    lines.append('')
    lines.append('Deliver the stack to {place}.'.format(**c))
    lines.append(c['closing'])
    return NL.join(lines)


def render_form(c):
    lines = [
        'COUNTER MEMO',
        '',
        'Reference {order_number}'.format(**c),
        'Dept: {office}'.format(**c),
        'Needed by Friday',
        'Contact: {requester}'.format(**c),
        'Drop: {place}'.format(**c),
        'Event: civic week',
        '',
        'Output requested is {qty} {unit}.'.format(
            qty=fmt_num(c['quantity']), unit=c['unit']
        ),
        'Originals logged: {originals}'.format(originals=fmt_num(c['originals'])),
        '',
        'Desk entry: {cue_phrase}.'.format(**c),
        '',
        'Draw list, count then stock name',
    ]
    lines.extend(stock_lines(c['materials'], '{amount} | {name}'))
    lines.append('')
    lines.append(c['closing'])
    return NL.join(lines)


def render_cage(c):
    lines = [
        'SUPPLY CAGE',
        'WORK ORDER {order_number}'.format(**c),
        '',
        'Account tag: blue',
        'Origin: {office}'.format(**c),
        'Drop: {place}'.format(**c),
        'Writer: {requester}'.format(**c),
        'Event: banner day',
        '',
        'Volume written here: {qty} {unit}.'.format(
            qty=fmt_num(c['quantity']), unit=c['unit']
        ),
        'Originals at intake: {originals}'.format(originals=fmt_num(c['originals'])),
        '',
        'Direction on the ticket: {cue_phrase}.'.format(**c),
        '',
        'Supply issue',
    ]
    lines.extend(stock_lines(c['materials'], 'Stock {name} - count {amount}'))
    lines.append('')
    lines.append(c['closing'])
    return NL.join(lines)


def render_general(c):
    lines = [
        'GENERAL SHOP TICKET',
        '',
        'Area: overflow bench',
        'Clock time: morning',
        'Asked by: {requester}'.format(**c),
        'Office: {office}'.format(**c),
        'Event: archive week',
        '',
        'Identifier {order_number}'.format(**c),
        'Originals from the office: {originals}'.format(originals=fmt_num(c['originals'])),
        '',
        'Jacket wording: {cue_phrase}.'.format(**c),
        '',
        'Make {qty} {unit} and leave them on the bench.'.format(
            qty=fmt_num(c['quantity']), unit=c['unit']
        ),
        '',
        'Required stock',
    ]
    lines.extend(stock_lines(c['materials'], '{name} / {amount}'))
    lines.append('')
    lines.append('Move the finished stack to {place}.'.format(**c))
    lines.append(c['closing'])
    return NL.join(lines)


def render_schedule(c):
    lines = [
        'DAILY SHOP SCHEDULE',
        'Date: Wednesday',
        'Coordinator: {requester}'.format(**c),
        'Office column: {office}'.format(**c),
        'Deliver: {place}'.format(**c),
        'Event: rally day',
        '',
        'Schedule row',
        'Ticket {order_number} | To produce {qty} | Unit {unit}'.format(
            order_number=c['order_number'],
            qty=fmt_num(c['quantity']),
            unit=c['unit'],
        ),
        'Originals tied to the row: {originals}'.format(originals=fmt_num(c['originals'])),
        '',
        'Row note: {cue_phrase}.'.format(**c),
        '',
        'Requisition tied to that row',
    ]
    lines.extend(stock_lines(c['materials'], '{name} .... {amount}'))
    lines.append('')
    lines.append(c['closing'])
    return NL.join(lines)


def render_memo(c):
    lines = [
        'JOB ORDER',
        '',
        'From: {office}'.format(**c),
        'To: shop lead',
        'Writer: {requester}'.format(**c),
        'Re: routine run',
        'Event: open house',
        'Originals named in the request: {originals}'.format(originals=fmt_num(c['originals'])),
        '',
        'Work to do: {cue_phrase}.'.format(**c),
        '',
        'Return {qty} {unit} to the clerk cage.'.format(
            qty=fmt_num(c['quantity']), unit=c['unit']
        ),
        '',
        'Order number {order_number}'.format(**c),
        '',
        'Have these on the cart',
    ]
    lines.extend(stock_lines(c['materials'], '- {name} ({amount})'))
    lines.append('')
    lines.append('Drop point after the run: {place}.'.format(**c))
    lines.append(c['closing'])
    return NL.join(lines)


def render_bundle(c):
    lines = [
        'ORDER BUNDLE',
        '',
        'Slip A, identification',
        'Originating office: {office}'.format(**c),
        'Priority: routine',
        'Contact name: {requester}'.format(**c),
        'Order number {order_number}'.format(**c),
        'Event: front desk week',
        'Originals listed on slip A: {originals}'.format(originals=fmt_num(c['originals'])),
        '',
        'Slip B, what to do',
        'Direction: {cue_phrase}.'.format(**c),
        'Finish count on the slip: {qty}'.format(qty=fmt_num(c['quantity'])),
        'Counted as: {unit}'.format(**c),
        '',
        'Slip C, stock',
    ]
    lines.extend(stock_lines(c['materials'], 'Pull {name}, amount {amount}.'))
    lines.append('Deliver the stack to {place}.'.format(**c))
    lines.append('')
    lines.append(c['closing'])
    return NL.join(lines)


RENDERERS = [
    render_jacket,
    render_counter,
    render_traveler,
    render_bench,
    render_form,
    render_cage,
    render_general,
    render_schedule,
    render_memo,
    render_bundle,
]


def assert_no_cues(label, text):
    low = text.lower()
    for words in CUE_WORDS.values():
        for word in words:
            if has_term(low, word):
                fail(label + ' has cue ' + word)


def assert_phrases():
    for work, phrases in CUE_VARIANTS.items():
        if len(phrases) < 2:
            fail('need two phrasings')
        for phrase in phrases:
            low = phrase.lower()
            own = False
            for word in CUE_WORDS[work]:
                if has_term(low, word):
                    own = True
            if not own:
                fail('phrase missing cue')
            for other, words in CUE_WORDS.items():
                if other == work:
                    continue
                for word in words:
                    if has_term(low, word):
                        fail('foreign cue in phrase')
            for unit in UNITS:
                if has_term(low, unit):
                    fail('unit in phrase')


def self_check():
    assert_phrases()
    pools = [
        ('units', UNITS),
        ('primary', PRIMARY),
        ('secondary', SECONDARY),
        ('requesters', REQUESTERS),
        ('offices', OFFICES),
        ('places', PLACES),
        ('closings', CLOSINGS),
        ('prefixes', PREFIXES),
    ]
    for label, pool in pools:
        for item in pool:
            assert_no_cues(label, item)
    dummy = {
        'order_number': 'HZ-1000',
        'quantity': 111,
        'unit': 'sheets',
        'materials': [{'name': 'Bond paper 20lb', 'amount': 222}],
        'cue_phrase': 'doing the named job',
        'requester': 'Mina Cho',
        'office': 'City Clerk',
        'place': 'west shelf',
        'closing': 'Leave the finished stack on the west shelf.',
        'originals': 7,
    }
    assert_no_cues('dummy phrase', dummy['cue_phrase'])
    idx = 0
    while idx < len(RENDERERS):
        text = RENDERERS[idx](dummy)
        assert_no_cues('template ' + str(idx), text)
        if dummy['cue_phrase'] not in text:
            fail('template missing phrase')
        if not has_term(text, dummy['order_number']):
            fail('template missing order')
        if not has_term(text, dummy['unit']):
            fail('template missing unit')
        if not has_term(text, fmt_num(dummy['quantity'])):
            fail('template missing quantity')
        if not has_term(text, fmt_num(dummy['originals'])):
            fail('template missing originals')
        for m in dummy['materials']:
            if not has_term(text, m['name']):
                fail('template missing name')
            if not has_term(text, fmt_num(m['amount'])):
                fail('template missing amount')
        idx += 1


def normalized_wording(text):
    out = []
    digit = False
    pending_space = False
    for ch in text:
        if ch.isdigit():
            pending_space = False
            if not digit:
                out.append('0')
                digit = True
            continue
        digit = False
        if ch.isspace():
            pending_space = True
            continue
        if pending_space and out:
            out.append(' ')
        pending_space = False
        out.append(ch)
    return ''.join(out).strip()


def folded(text):
    return ' '.join(text.lower().split())


def valid_id(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def valid_facts(facts):
    if not isinstance(facts, dict):
        return False
    if list(facts.keys()) != [
        'order_number', 'work_type', 'quantity', 'unit', 'materials'
    ]:
        return False
    if not isinstance(facts['order_number'], str) or facts['order_number'].strip() == '':
        return False
    if facts['work_type'] not in WORK_TYPES:
        return False
    if not is_int(facts['quantity']):
        return False
    if not isinstance(facts['unit'], str) or facts['unit'].strip() == '':
        return False
    mats = facts['materials']
    if not isinstance(mats, list) or len(mats) < 1:
        return False
    for m in mats:
        if not isinstance(m, dict):
            return False
        if list(m.keys()) != ['name', 'amount']:
            return False
        if not isinstance(m['name'], str) or m['name'].strip() == '':
            return False
        if not is_int(m['amount']):
            return False
    return True


def validate_rows(rows, n):
    if n < 0:
        fail('bad count')
    if len(rows) != n:
        fail('row count')
    seen_ids = set()
    seen_fold = set()
    groups = {}
    kinds = set()
    for row in rows:
        if list(row.keys()) != ['id', 'sample_no', 'input', 'facts']:
            fail('row keys')
        if not valid_id(row['id']) or row['id'] in seen_ids:
            fail('id')
        seen_ids.add(row['id'])
        if row['sample_no'] != SAMPLE_NO or isinstance(row['sample_no'], bool):
            fail('sample_no')
        if not isinstance(row['input'], str) or row['input'].strip() == '':
            fail('input')
        facts = row['facts']
        if not valid_facts(facts):
            fail('facts')
        text = row['input']
        if not has_term(text, facts['order_number']):
            fail('order not stated')
        if not has_term(text, facts['unit']):
            fail('unit not stated')
        if not has_term(text, fmt_num(facts['quantity'])):
            fail('quantity not stated')
        for m in facts['materials']:
            if not has_term(text, m['name']):
                fail('material not stated')
            if not has_term(text, fmt_num(m['amount'])):
                fail('amount not stated')
        low = text.lower()
        work = facts['work_type']
        own = False
        for word in CUE_WORDS[work]:
            if has_term(low, word):
                own = True
        if not own:
            fail('cue missing')
        for other, words in CUE_WORDS.items():
            if other == work:
                continue
            for word in words:
                if has_term(low, word):
                    fail('foreign cue')
        key = folded(text)
        if key in seen_fold:
            fail('duplicate input')
        seen_fold.add(key)
        word_key = normalized_wording(text)
        groups[word_key] = groups.get(word_key, 0) + 1
        kinds.add(work)
    if len(rows) >= 2:
        most = 0
        for count in groups.values():
            if count > most:
                most = count
        if most * 2 > len(rows):
            fail('wording variety')
        if len(kinds) < 2:
            fail('enum variety')


def build_rows(seed, n):
    if n < 0:
        fail('bad count')
    self_check()
    pick = Pick(seed)
    types = assign_types(pick, n)
    template_ids = cycle_fill(pick, list(range(len(RENDERERS))), n)
    closings = cycle_fill(pick, CLOSINGS, n)
    requesters = cycle_fill(pick, REQUESTERS, n)
    offices = cycle_fill(pick, OFFICES, n)
    places = cycle_fill(pick, PLACES, n)
    units = cycle_fill(pick, UNITS, n)
    used_orders = set()
    rows = []
    i = 0
    while i < n:
        used_nums = set()
        quantity = choose_quantity(pick, i, used_nums)
        materials = choose_materials(pick, i, quantity, used_nums)
        originals = choose_originals(pick, used_nums)
        order_number = choose_order(pick, used_nums, used_orders)
        work = types[i]
        phrase = CUE_VARIANTS[work][pick.uint(len(CUE_VARIANTS[work]))]
        ctx = {
            'order_number': order_number,
            'quantity': quantity,
            'unit': units[i],
            'materials': materials,
            'cue_phrase': phrase,
            'requester': requesters[i],
            'office': offices[i],
            'place': places[i],
            'closing': closings[i],
            'originals': originals,
        }
        text = RENDERERS[template_ids[i]](ctx)
        row = {
            'id': 'v-t1212-{index}'.format(index=str(i).zfill(2)),
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': {
                'order_number': order_number,
                'work_type': work,
                'quantity': quantity,
                'unit': units[i],
                'materials': materials,
            },
        }
        rows.append(row)
        i += 1
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', dest='per_task', type=int, required=True)
    args = parser.parse_args()
    rows = build_rows(args.seed, args.per_task)
    validate_rows(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row) + NL)


if __name__ == '__main__':
    main()
