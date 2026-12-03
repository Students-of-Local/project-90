import argparse
import hashlib
import json
import sys


TYPES = [
    'postcard',
    'letter',
    'flyer',
    'catalog',
    'envelope',
    'booklet',
    'label',
    'brochure',
]

SIZES = {
    'postcard': ['4 x 6 in', '5 x 7 in', '6 x 9 in'],
    'letter': ['8.5 x 11 in', '8.5 x 14 in', '5.5 x 8.5 in'],
    'flyer': ['8 x 9 in', '7 x 10 in', '11 x 17 in'],
    'catalog': ['8 x 12 in', '9 x 12 in', '10 x 13 in'],
    'envelope': ['9 x 14 in', '10 x 15 in', '4.125 x 9.5 in'],
    'booklet': ['6 x 8 in', '5 x 8 in', '7 x 14 in'],
    'label': ['1 x 2.625 in', '2 x 4 in', '3 x 4 in'],
    'brochure': ['6 x 11 in', '8 x 10 in', '9 x 16 in'],
}

PLAN = [
    (['postcard', 'envelope'], ['letter']),
    (['letter', 'flyer'], ['catalog']),
    (['catalog', 'booklet'], ['envelope', 'label']),
    (['label', 'brochure', 'postcard'], ['flyer']),
    (['envelope', 'letter'], ['booklet']),
    (['flyer'], ['postcard', 'catalog']),
    (['postcard', 'postcard', 'booklet', 'label'], ['envelope']),
    (['catalog', 'brochure'], ['letter']),
    (['envelope', 'letter', 'flyer'], ['brochure']),
    (['booklet', 'label', 'brochure'], ['postcard', 'catalog']),
]

CLIENTS = [
    'Harbor Lane Credit Union',
    'Pine Street Clinic',
    'Westford Library Friends',
    'Oak Barrel Supply',
    'Meadow Grant HOA',
    'Cedar Point Marina',
    'Northline Transit',
    'Bright Parcel Co',
    'Summit County Fair Board',
    'Elm and Rye Bakery',
    'Quarry Hill Dental',
    'Red Canoe Outfitters',
    'Silver Maple Utilities',
    'Downey Park Conservancy',
    'Iron Lantern Hotel',
]

REPS = [
    'Nadia Cole',
    'Evan Brooks',
    'Priya Shah',
    'Marcus Hale',
    'Helen Cho',
    'Owen Drake',
    'Ruth Patel',
    'Carl Nguyen',
    'Ivy Benson',
    'Joel Marquez',
]

STOCKS = [
    '100 lb cover',
    '80 lb gloss text',
    '70 lb offset',
    '24 lb white wove',
    '65 lb cover',
    '110 lb index',
]

INKS = [
    'black only',
    'black plus one PMS',
    'full color',
    'reflex blue',
    'black and red',
]

MONTHS = [
    'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
    'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
]

MARKS = [
    'alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot',
    'golf', 'hotel', 'india', 'juliet', 'kilo', 'lima',
    'mike', 'november', 'oscar', 'papa', 'quebec', 'romeo',
    'sierra', 'tango', 'uniform', 'victor', 'whiskey', 'xray',
    'yankee', 'zulu',
]

DESKS = [
    'North desk',
    'South desk',
    'East desk',
    'West desk',
    'Front counter',
    'Night shift bench',
    'Morning shift bench',
    'Inserting aisle',
    'Dock window',
    'Tray room',
]

PHRASE = 'scheduled for printing and mailing'


def sizes_are_disjoint():
    pool = [size for group in SIZES.values() for size in group]
    for left_at, left in enumerate(pool):
        for right in pool[left_at + 1:]:
            if left == right or left in right or right in left:
                return False
    return True


if not sizes_are_disjoint():
    sys.stderr.write('size pool is not disjoint\n')
    raise SystemExit(1)


def digest_int(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest, 'big')


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def u(self):
        value = digest_int(self.seed, self.n)
        self.n += 1
        return value


def with_commas(value):
    return f'{value:,}'


def shift(name, rot):
    return TYPES[(TYPES.index(name) + rot) % len(TYPES)]


def make_date(draw):
    month = MONTHS[draw.u() % 12]
    day = 1 + (draw.u() % 28)
    return f'{day:02d} {month} 2026'


def mark_for(index):
    if index < len(MARKS):
        return MARKS[index]
    return MARKS[index % len(MARKS)] + ' ' + MARKS[(index // len(MARKS)) % len(MARKS)]


def day_name(index):
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    if index < len(days):
        return days[index]
    return 'Overflow'


def make_item(draw, kind, used):
    pool = [size for size in SIZES[kind] if size not in used]
    size = pool[draw.u() % len(pool)]
    used.append(size)
    return {
        'item_type': kind,
        'size': size,
        'qty': with_commas(250 + (draw.u() % 17751)),
        'stock': STOCKS[draw.u() % len(STOCKS)],
        'ink': INKS[draw.u() % len(INKS)],
    }


def build_context(draw, index, rot):
    qual_types, dist_types = PLAN[index % len(PLAN)]
    used = []
    qual = [make_item(draw, shift(name, rot), used) for name in qual_types]
    dist = [make_item(draw, shift(name, rot), used) for name in dist_types]
    return {
        'job': f'WO-{10000 + (draw.u() % 90000)}',
        'account': f'AC-{1000 + (draw.u() % 9000)}',
        'permit': str(100 + (draw.u() % 900)),
        'opened': make_date(draw),
        'drop': make_date(draw),
        'client': CLIENTS[draw.u() % len(CLIENTS)],
        'rep': REPS[draw.u() % len(REPS)],
        'mark': mark_for(index),
        'desk': DESKS[index % len(DESKS)],
        'qual': qual,
        'dist': dist,
    }


def facts_of(ctx):
    return {
        'items': [
            {'item_type': item['item_type'], 'size': item['size']}
            for item in ctx['qual']
        ],
    }


def finish(lines):
    return '\n'.join(lines) + '\n'


def render_jacket(c):
    lines = [
        'KILN ROOM PRESS',
        f"Production order {c['job']}",
        f"Batch mark {c['mark']}",
        f"Desk {c['desk']}",
        f"Opened {c['opened']} by {c['rep']}",
        f"Account {c['account']}",
        f"Customer {c['client']}",
        f"Mail drop {c['drop']}",
        f"Postage is First-Class presort. Indicia permit {c['permit']}.",
        '',
        'Jacket lines',
    ]
    number = 1
    qual_at = 0
    dist_at = 0
    while qual_at < len(c['qual']) or dist_at < len(c['dist']):
        if qual_at < len(c['qual']):
            item = c['qual'][qual_at]
            lines.append(
                f"Line {number}. Piece {item['item_type']}. Trim {item['size']}. "
                f"Quantity {item['qty']}. Stock {item['stock']}. Ink {item['ink']}. "
                f"Status: {PHRASE}."
            )
            qual_at += 1
            number += 1
        if dist_at < len(c['dist']):
            item = c['dist'][dist_at]
            lines.append(
                f"Line {number}. Piece {item['item_type']}. Trim {item['size']}. "
                f"Quantity {item['qty']}. Stock {item['stock']}. Ink {item['ink']}. "
                f"Status: print only for counter use."
            )
            dist_at += 1
            number += 1
    lines.extend([
        '',
        'Shop note: keep the address area clear for the inkjet. Put tray tags on after staging. Leave this jacket with the skid until the driver signs the load sheet.',
    ])
    return finish(lines)


def render_board(c):
    lines = [
        'SABLE MAILWORKS',
        'DAILY RUN BOARD',
        f"Production order {c['job']}",
        f"Batch mark {c['mark']}",
        f"Desk {c['desk']}",
        f"Board date {c['opened']}",
        f"Supervisor {c['rep']}",
        f"Customer on the board: {c['client']}",
        f"Account {c['account']}",
        f"Mail drop {c['drop']}",
        f"Indicia permit {c['permit']}",
        '',
    ]
    hour = 6
    for item in c['dist']:
        lines.append(
            f"Hold for the sales shelf. Slot {hour:02d}:00. Count {item['qty']}. "
            f"Paper {item['stock']}. Ink {item['ink']}. Form {item['item_type']}. "
            f"Cut {item['size']}."
        )
        hour += 1
    for item in c['qual']:
        lines.append(
            f"{PHRASE}. Slot {hour:02d}:00. Count {item['qty']}. "
            f"Paper {item['stock']}. Ink {item['ink']}. Form {item['item_type']}. "
            f"Cut {item['size']}."
        )
        hour += 1
    lines.extend([
        '',
        'Load the trays before the noon driver. Keep this board at the bench until the drop is scanned out.',
    ])
    return finish(lines)


def render_memo(c):
    lines = [
        'FLOOR LEAD MEMO',
        f"From: {c['rep']}",
        'To: Production floor and the mailroom',
        f"Date: {c['opened']}",
        f"Production order {c['job']}",
        f"Batch mark {c['mark']}",
        f"Desk {c['desk']}",
        f"Re: work for {c['client']}",
        f"Account {c['account']}. Mail drop {c['drop']}. Permit {c['permit']}.",
        '',
        'Please read this production order and stage only the pieces that go out.',
        '',
    ]
    for index, item in enumerate(c['qual'], start=1):
        lines.append(
            f"Request {index}: form {item['item_type']}, count {item['qty']}, "
            f"stock {item['stock']}, ink {item['ink']}, {PHRASE}, trim {item['size']}."
        )
    for index, item in enumerate(c['dist'], start=1):
        lines.append(
            f"Side request {index}: form {item['item_type']}, count {item['qty']}, "
            f"stock {item['stock']}, ink {item['ink']}, cancelled before platemaking, trim {item['size']}."
        )
    lines.extend([
        '',
        'The driver picks up trays at the dock. Do not stage side requests on the outbound skid.',
    ])
    return finish(lines)


def render_table(c):
    lines = [
        'DOCK STREET GRAPHICS',
        f"Production order {c['job']}",
        f"Batch mark {c['mark']}",
        f"Desk {c['desk']}",
        f"Opened {c['opened']}",
        f"CSR {c['rep']}",
        f"Customer {c['client']}",
        f"Account {c['account']}",
        f"Mail drop {c['drop']}",
        f"Indicia permit {c['permit']}",
        '',
        'Shop floor table',
        'Seq | Finished size | Form | Count | Paper | Ink | Routing',
    ]
    number = 1
    qual_at = 0
    dist_at = 0
    while qual_at < len(c['qual']) or dist_at < len(c['dist']):
        if qual_at < len(c['qual']):
            item = c['qual'][qual_at]
            lines.append(
                f"{number} | {item['size']} | {item['item_type']} | {item['qty']} | "
                f"{item['stock']} | {item['ink']} | {PHRASE}"
            )
            qual_at += 1
            number += 1
        if dist_at < len(c['dist']):
            item = c['dist'][dist_at]
            lines.append(
                f"{number} | {item['size']} | {item['item_type']} | {item['qty']} | "
                f"{item['stock']} | {item['ink']} | office copies kept at the sales desk"
            )
            dist_at += 1
            number += 1
    lines.extend([
        '',
        'Read the routing cell before pulling stock. Pallet tags stay with the customer skid.',
    ])
    return finish(lines)


def render_sections(c):
    lines = [
        'HEARTHSIDE PRINT SHOP',
        f"Production order {c['job']}",
        f"Batch mark {c['mark']}",
        f"Desk {c['desk']}",
        f"Prepared {c['opened']}",
        f"Buyer: {c['client']}",
        f"Planner: {c['rep']}",
        f"Account {c['account']}",
        f"Mail drop {c['drop']}",
        f"Indicia permit {c['permit']}",
        '',
        'Part A. Pieces on this production order',
    ]
    for index, item in enumerate(c['qual'], start=1):
        lines.append(
            f"Part A, entry {index}: {item['item_type']} / {item['qty']} / {item['stock']} / "
            f"{item['ink']} / {item['size']} / {PHRASE}"
        )
    lines.extend(['', 'Part B. Other pieces on the same account'])
    for index, item in enumerate(c['dist'], start=1):
        lines.append(
            f"Part B, entry {index}: {item['item_type']} / {item['qty']} / {item['stock']} / "
            f"{item['ink']} / {item['size']} / plant file copy only"
        )
    lines.extend([
        '',
        'Part B stays in the plant file. Part A is the only set that is trayed for the drop.',
    ])
    return finish(lines)


def render_invoice(c):
    lines = [
        'MARLOW PRODUCTION FLOOR',
        'Internal production invoice',
        f"Production order {c['job']}",
        f"Batch mark {c['mark']}",
        f"Desk {c['desk']}",
        f"Bill-to account {c['account']}",
        f"Ship-to mail center: {c['client']}",
        f"Entered {c['opened']} by {c['rep']}",
        f"Mail drop {c['drop']}",
        f"Indicia permit {c['permit']}",
        '',
        'Lines kept in the plant',
    ]
    for index, item in enumerate(c['dist'], start=1):
        lines.append(
            f"Plant line {index}: ink {item['ink']} // paper {item['stock']} // "
            f"count {item['qty']} // trim {item['size']} // form {item['item_type']} // "
            f"path: customer pickup at the counter"
        )
    lines.extend(['', 'Lines on the mail drop'])
    for index, item in enumerate(c['qual'], start=1):
        lines.append(
            f"Drop line {index}: ink {item['ink']} // paper {item['stock']} // "
            f"count {item['qty']} // trim {item['size']} // form {item['item_type']} // "
            f"path: {PHRASE}"
        )
    lines.extend([
        '',
        'This copy stays with the mail clerk. Pickup lines are not trayed.',
    ])
    return finish(lines)


def render_export(c):
    quote = chr(34)
    lines = [
        'MIS EXPORT',
        f"Production order {c['job']}",
        f"Batch mark {c['mark']}",
        f"Desk {c['desk']}",
        f"Customer {c['client']}",
        f"Opened {c['opened']} by {c['rep']}",
        f"Account {c['account']}",
        f"Mail drop {c['drop']}",
        f"Indicia permit {c['permit']}",
        '',
        'CODEBOOK',
        'Column form is the kind of piece.',
        'Column trim_size is the finished size copied from the order.',
        'Column schedule is the routing for that line.',
        'Read each data line on its own. Do not reorder the rows.',
        '',
        'line,form,trim_size,qty,paper,ink,schedule',
    ]
    number = 1
    qual_at = 0
    dist_at = 0
    while qual_at < len(c['qual']) or dist_at < len(c['dist']):
        if qual_at < len(c['qual']):
            item = c['qual'][qual_at]
            lines.append(
                f"{number},{quote}{item['item_type']}{quote},{quote}{item['size']}{quote},"
                f"{quote}{item['qty']}{quote},{quote}{item['stock']}{quote},"
                f"{quote}{item['ink']}{quote},{quote}{PHRASE}{quote}"
            )
            qual_at += 1
            number += 1
        if dist_at < len(c['dist']):
            item = c['dist'][dist_at]
            lines.append(
                f"{number},{quote}{item['item_type']}{quote},{quote}{item['size']}{quote},"
                f"{quote}{item['qty']}{quote},{quote}{item['stock']}{quote},"
                f"{quote}{item['ink']}{quote},{quote}cancelled before platemaking{quote}"
            )
            dist_at += 1
            number += 1
    lines.extend([
        '',
        'File the export with the job jacket.',
    ])
    return finish(lines)


def render_ticket(c):
    lines = [
        'NORTH WHARF BINDERY',
        'INSERTING TICKET',
        f"Production order {c['job']}",
        f"Batch mark {c['mark']}",
        '',
        'Mailing set',
    ]
    for index, item in enumerate(c['qual'], start=1):
        lines.append(
            f"Mailing set position {index}: kind {item['item_type']}; quantity {item['qty']}; "
            f"paper {item['stock']}; ink {item['ink']}; this insert is {PHRASE}; "
            f"finished {item['size']}."
        )
    lines.extend(['', 'Lobby pieces on the same ticket'])
    for index, item in enumerate(c['dist'], start=1):
        lines.append(
            f"Lobby piece {index}: kind {item['item_type']}; quantity {item['qty']}; "
            f"paper {item['stock']}; ink {item['ink']}; display piece for the lobby; "
            f"finished {item['size']}."
        )
    lines.extend([
        '',
        f"Customer {c['client']}",
        f"Desk {c['desk']}",
        f"Clerk {c['rep']}",
        f"Opened {c['opened']}",
        f"Mail drop {c['drop']}",
        f"Account {c['account']}",
        f"Indicia permit {c['permit']}",
        'Tab the mailing set, then sleeve it. This ticket rides with the pallet.',
    ])
    return finish(lines)


def render_phone(c):
    lines = [
        'PHONE ORDER TRANSCRIPTION',
        f"Production order {c['job']}",
        f"Batch mark {c['mark']}",
        f"Desk {c['desk']}",
        f"Taken by {c['rep']} on {c['opened']}",
        f"Caller account: {c['account']}",
        f"Customer: {c['client']}",
        f"Mail drop {c['drop']}",
        f"Indicia permit {c['permit']}",
        '',
        'The caller did not give a clean list. Floor copy follows the call.',
        '',
    ]
    for item in c['qual'][:1]:
        lines.append(
            f"Asked for {item['size']} on form {item['item_type']}, {item['qty']} copies, "
            f"{item['stock']}, {item['ink']}. Caller confirmed it is {PHRASE}."
        )
    for item in c['dist']:
        lines.append(
            f"Also mentioned {item['size']} on form {item['item_type']}, {item['qty']} copies, "
            f"{item['stock']}, {item['ink']}. That one is a file copy for the account manager."
        )
    for item in c['qual'][1:]:
        lines.append(
            f"Asked for {item['size']} on form {item['item_type']}, {item['qty']} copies, "
            f"{item['stock']}, {item['ink']}. Caller confirmed it is {PHRASE}."
        )
    lines.extend([
        '',
        'Read the call back to the mailroom before plating.',
    ])
    return finish(lines)


def render_calendar(c):
    lines = [
        'RED OAK PRODUCTION',
        'WEEKLY MAILING CALENDAR',
        f"Production order {c['job']}",
        f"Batch mark {c['mark']}",
        f"Desk {c['desk']}",
        f"Week of {c['opened']}",
        f"Coordinator {c['rep']}",
        f"Account {c['account']}",
        f"Customer {c['client']}",
        f"Reference drop {c['drop']}",
        f"Indicia permit {c['permit']}",
        '',
    ]
    day_at = 0
    for item in c['dist']:
        lines.append(
            f"{day_name(day_at)}: product {item['item_type']}, paper {item['stock']}, "
            f"ink {item['ink']}, quantity {item['qty']}, trim size {item['size']}, "
            f"scrap the plate, job stopped."
        )
        day_at += 1
    for item in c['qual']:
        lines.append(
            f"{day_name(day_at)}: product {item['item_type']}, paper {item['stock']}, "
            f"ink {item['ink']}, quantity {item['qty']}, trim size {item['size']}, "
            f"calendar entry is {PHRASE}."
        )
        day_at += 1
    lines.extend([
        '',
        'Stage each day on its own skid. Do not combine a stopped job with a live drop.',
    ])
    return finish(lines)


RENDERS = [
    render_jacket,
    render_board,
    render_memo,
    render_table,
    render_sections,
    render_invoice,
    render_export,
    render_ticket,
    render_phone,
    render_calendar,
]


def whole_word(text, cue):
    start = 0
    while True:
        at = text.find(cue, start)
        if at < 0:
            return False
        before_ok = at == 0 or not text[at - 1].isalnum()
        end = at + len(cue)
        after_ok = end == len(text) or not text[end].isalnum()
        if before_ok and after_ok:
            return True
        start = at + 1


def fold_ws(text):
    return ' '.join(text.lower().split())


def digit_fold(text):
    chars = []
    in_digits = False
    in_space = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                chars.append('0')
            in_digits = True
            in_space = False
        elif ch.isspace():
            in_digits = False
            if not in_space:
                chars.append(' ')
            in_space = True
        else:
            in_digits = False
            in_space = False
            chars.append(ch)
    return ''.join(chars).strip()


def id_ok(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def fail(message):
    sys.stderr.write(message + '\n')
    raise SystemExit(1)


def check_rows(rows):
    seen_ids = set()
    seen_inputs = set()
    wording = {}
    used_types = set()
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            fail('row keys')
        if row['sample_no'] != 1211:
            fail('sample')
        if not id_ok(row['id']) or row['id'] in seen_ids:
            fail('id')
        seen_ids.add(row['id'])
        folded = fold_ws(row['input'])
        if folded in seen_inputs:
            fail('input')
        seen_inputs.add(folded)
        key = digit_fold(row['input'])
        wording[key] = wording.get(key, 0) + 1
        facts = row['facts']
        if set(facts) != {'items'} or not isinstance(facts['items'], list):
            fail('facts')
        if facts['items'] == []:
            fail('empty items')
        if row['input'].count(PHRASE) != len(facts['items']):
            fail('phrase')
        for item in facts['items']:
            if set(item) != {'item_type', 'size'}:
                fail('item keys')
            kind = item['item_type']
            size = item['size']
            if kind not in TYPES or not isinstance(size, str) or size.strip() == '':
                fail('item values')
            if not whole_word(row['input'], kind) or size not in row['input']:
                fail('unstated')
            used_types.add(kind)
    count = len(rows)
    if count >= 2:
        for shares in wording.values():
            if shares * 2 > count:
                fail('wording')
        if len(used_types) < 2:
            fail('enums')


def build_rows(seed, count):
    draw = Draw(seed)
    rot = draw.u() % len(TYPES)
    rows = []
    for index in range(count):
        ctx = build_context(draw, index, rot)
        text = RENDERS[index % len(RENDERS)](ctx)
        rows.append({
            'id': f'v-1211-{index:02d}',
            'sample_no': 1211,
            'input': text,
            'facts': facts_of(ctx),
        })
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    rows = build_rows(args.seed, args.per_task)
    check_rows(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
