# Blind validation cases for in-house inventory transfers, family s1074.
# Every choice is derived from hashlib.sha256 of the seed and the row index.
import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 1074
TASK = 'Monitor in-house inventory movement and complete inventory transfer forms for bookkeeping purposes.'

STATUSES = ['completed', 'pending', 'cancelled']
CUES = {
    'completed': ['completed', 'moved', 'posted'],
    'pending': ['pending', 'awaiting', 'queued'],
    'cancelled': ['cancelled', 'voided', 'reversed'],
}
ALL_CUES = [
    'completed', 'moved', 'posted',
    'pending', 'awaiting', 'queued',
    'cancelled', 'voided', 'reversed',
]
UNIT_WORDS = ['each', 'box', 'roll', 'pair', 'case', 'pack', 'set', 'can', 'bag', 'drum']
FACT_KEYS = [
    'transfer_reference', 'transfer_date', 'source_location',
    'destination_location', 'movement_status', 'lines',
]
LINE_KEYS = ['item_name', 'item_code', 'quantity', 'unit', 'unit_value']
LINE_COUNTS = [1, 3, 2, 2, 4, 1, 3, 2, 4, 2]
WITH_DOLLAR = [True, False, True, True, True, False, False, True, False, True]

FILE_WORDS = [
    'amber', 'birch', 'cobalt', 'dune', 'ember', 'flint', 'grove', 'hazel',
    'ivory', 'jasper', 'kelp', 'linen', 'moss', 'needle', 'oak', 'pebble',
    'quartz', 'reed', 'spruce', 'thyme', 'umber', 'violet', 'willow', 'yarrow',
    'zephyr', 'ash', 'brook', 'cliff', 'daisy', 'elm',
]
ORGS = [
    'Larkspur Facilities Office',
    'Brighton Internal Stores',
    'Hearthside Procurement Desk',
    'Red Oak Campus Stores',
    'Milltown Civic Supply',
    'Glassford Agency Stores',
    'Pintail Works Supply',
    'Sable Creek Offices',
    'Wren Hall Facilities',
    'Copper Lantern Procurement',
]
TITLES = [
    'Night bin walk sheet',
    'Bookkeeping packet for an internal stock shift',
    'Inter-location voucher from the live floor log',
    'Stores control register for the evening recap',
    'Memo to the ledger desk from the inventory watch',
    'Two-part slip for the inventory transfer file',
    'Campus supply cage log for the books',
    'Receiving cage handoff for the books',
    'Weekly internal relocation sheet',
    'Stockroom control ticket',
]
PURPOSES = [
    'The night clerk monitored this in-house inventory movement in order to finish the bookkeeping copy.',
    'On the floor, staff monitored the shift so the desk could write the bookkeeping copy.',
    'Staff monitored the floor log before writing the bookkeeping copy of this internal shift.',
    'From this floor record, the clerk monitored the bins and wrote the bookkeeping copy.',
    'While monitoring the floor, the stores desk will write this bookkeeping copy.',
    'Using the floor log, the desk monitored the shift and wrote the bookkeeping copy.',
    'Staff monitored the cage log and will write the bookkeeping copy from it.',
    'Use the floor handoff that was monitored when writing the bookkeeping copy.',
    'Records for the books show the shift that staff monitored, and the desk will write the copy.',
    'While monitoring the floor, write the bookkeeping copy of this internal shift.',
]
INHOUSE = [
    'The shift stayed inside the building.',
    'No carrier was booked. The goods stayed on site.',
    'Both bins sit under the same roof.',
    'The recap covers only internal bins.',
    'The watch covered only stock that stayed in the building.',
    'The slip covers one internal shift and no off-site freight.',
    'The cage log never includes off-site freight.',
    'The handoff is internal. No dock carrier took the goods.',
    'Relocation here means a bin change inside the facility.',
    'The stockroom ticket is not a sales invoice.',
]
NOTES = [
    'Walk the bins before the ledger desk files the sheet.',
    'Match the packet to the bins before filing.',
    'Read the bins on the floor, then carry the voucher to the ledger desk.',
    'The evening recap is the source for the ledger desk.',
    'The inventory watch wrote this memo for the ledger desk.',
    'The floor desk keeps the slip with the transfer file.',
    'The cage clerk logged the shift for the ledger desk.',
    'The cage lead signs the form only after the floor watch.',
    'The weekly sheet is the source the ledger desk files.',
    'The stockroom wrote the ticket for the ledger desk.',
]
CLOSINGS = [
    'Hand the form to the ledger desk after the floor walk.',
    'File the packet with internal stores after the ledger desk accepts it.',
    'Keep the voucher with the floor log in the cabinet.',
    'Send the register to the ledger desk in the morning.',
    'The ledger desk records from this memo alone.',
    'Staple the slip into the transfer file.',
    'Leave the log with the bookkeeping cabinet.',
    'The cage lead signs the form only after the floor watch.',
    'Weekly sheets go to the ledger desk on Friday.',
    'Place the ticket in the bookkeeping tray.',
]
CAPTIONS = [
    'Transfer lines in walk order',
    'Lines as walked, first to last',
    'Floor count, kept in walk order',
    'Register lines in the order noted',
    'Memo schedule in walk order',
    'Slip lines in the order pulled',
    'Cage lines in walk order',
    'Handoff lines in the order given',
    'Relocation lines in sheet order',
    'Ticket lines in the order listed',
]
DATE_LEAD = [
    'Walk date', 'Ledger date', 'Dated', 'Sheet date', 'Memo date',
    'Slip date', 'Log date', 'Handoff date', 'Sheet day', 'Ticket day',
]
REF_LEAD = [
    'Control no.', 'Voucher', 'Slip', 'Register', 'Memo no.',
    'Slip no.', 'Log no.', 'Handoff no.', 'Sheet no.', 'Ticket no.',
]
CUE_LEAD = [
    'Clerk mark', 'Floor flag', 'Ledger word', 'Board shows', 'Watch result',
    'Form flag', 'Books mark', 'Shift mark', 'Control word', 'Ticket mark',
]
ORDERS = [
    ['date', 'ref', 'source', 'dest', 'cue', 'caption', 'lines'],
    ['ref', 'dest', 'source', 'cue', 'caption', 'lines', 'date'],
    ['date', 'cue', 'caption', 'lines', 'route', 'ref'],
    ['caption', 'lines', 'dest', 'source', 'ref', 'date', 'cue'],
    ['cue', 'source', 'dest', 'caption', 'lines', 'ref', 'date'],
    ['route', 'ref', 'caption', 'lines', 'cue', 'date'],
    ['route', 'date', 'caption', 'lines', 'cue', 'ref'],
    ['ref', 'date', 'cue', 'dest', 'source', 'caption', 'lines'],
    ['caption', 'lines', 'cue', 'date', 'ref', 'source', 'dest'],
    ['cue', 'caption', 'lines', 'route', 'date', 'ref'],
]
REF_PREFIX = ['TR', 'MV', 'XF', 'IB', 'ST', 'WH', 'BK', 'LN', 'RG', 'HC']
CODE_PREFIX = ['SKU', 'ITM', 'PN', 'CAT', 'BIN', 'STK', 'INV', 'GD']
SOURCES = [
    'Harbor Store', 'Maple Store', 'Quarry Store', 'Linden Store', 'Kiln Room',
    'Cedar Room', 'Pilot Room', 'Brick Room', 'Atlas Store', 'Fennel Room',
]
DESTS = [
    'North Cage', 'South Cage', 'Dock Bay', 'Tool Crib', 'Print Hub', 'Mail Cage',
    'Paint Loft', 'Cold Locker', 'Yard Shed', 'Mezzanine', 'Spruce Room',
    'Navy Room', 'Glass Aisle', 'Wool Corner',
]
CATALOG = [
    ('Copy Paper Ream', 'each'),
    ('Toner Cartridge', 'each'),
    ('Manila Folders', 'box'),
    ('Binding Combs', 'box'),
    ('Label Rolls', 'roll'),
    ('Safety Gloves', 'pair'),
    ('Trash Liners', 'case'),
    ('Desk Lamps', 'each'),
    ('Battery Packs', 'pack'),
    ('Shelf Brackets', 'set'),
    ('Mailing Tubes', 'each'),
    ('Ink Pads', 'each'),
    ('File Guides', 'pack'),
    ('Packing Tape', 'roll'),
    ('Chair Mats', 'each'),
    ('Marker Sets', 'set'),
    ('Clipboards', 'each'),
    ('Wipe Canisters', 'can'),
    ('Envelope Cartons', 'case'),
    ('Bulletin Cork', 'each'),
    ('Hanging Files', 'box'),
    ('Staple Refills', 'box'),
    ('Ledger Binders', 'each'),
    ('Cable Ties', 'pack'),
]


def fail(msg):
    raise RuntimeError(msg)


def sha_index(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def join(parts):
    return NL.join(parts)


class Draw:
    def __init__(self, seed, idx):
        self.seed = seed
        self.idx = idx
        self.k = 0

    def num(self, mod):
        n = f'{self.idx}-{self.k}'
        digest = sha_index(self.seed, n)
        self.k += 1
        if mod <= 0:
            fail('mod')
        return int.from_bytes(digest[:4], 'big') % mod


def drawer_name(idx):
    words = FILE_WORDS
    n = len(words)
    a = words[idx % n]
    b = words[(idx // n) % n]
    c = words[(idx // (n * n)) % n]
    if idx < n:
        return a
    if idx < n * n:
        return a + ' ' + b
    return a + ' ' + b + ' ' + c


def status_and_cue(idx):
    status = STATUSES[idx % 3]
    cue = CUES[status][(idx // 3) % 3]
    return status, cue


def cents_to_number(cents):
    dollars, rem = divmod(cents, 100)
    if rem == 25:
        return dollars + 0.25
    if rem == 50:
        return dollars + 0.5
    if rem == 75:
        return dollars + 0.75
    fail('rem')


def format_money(cents, with_dollar):
    dollars, rem = divmod(cents, 100)
    if rem == 25:
        body = f'{dollars}.25'
    elif rem == 50:
        body = f'{dollars}.50'
    elif rem == 75:
        body = f'{dollars}.75'
    else:
        fail('bad cents')
    if with_dollar:
        return '$' + body
    return body


def bump_cents(cents, idx):
    rem = cents % 100
    dollars = cents // 100
    if idx % 10 == 7:
        order = [25, 50, 75]
        return order[(order.index(rem) + 1) % 3]
    dollars += 1
    if idx % 10 == 4:
        if dollars > 3999:
            dollars = 2200
    else:
        if dollars > 899:
            dollars = 500
    return dollars * 100 + rem


def place_unique(value, used, bump):
    seen = 0
    while value in used:
        value = bump(value)
        seen += 1
        if seen > 40:
            fail('unique')
    used.add(value)
    return value


def term_count(text, term):
    found = 0
    start = 0
    n = len(term)
    if n == 0:
        return 0
    while True:
        i = text.find(term, start)
        if i < 0:
            return found
        before_ok = i == 0 or not (text[i - 1].isalnum() or text[i - 1] == '_')
        end = i + n
        after_ok = end == len(text) or not (text[end].isalnum() or text[end] == '_')
        if before_ok and after_ok:
            found += 1
        start = i + 1


def standalone_count(text, token):
    found = 0
    start = 0
    n = len(token)
    while True:
        i = text.find(token, start)
        if i < 0:
            return found
        before = text[i - 1] if i else ' '
        after = text[i + n] if i + n < len(text) else ' '
        if (not before.isdigit()) and (not after.isdigit()):
            found += 1
        start = i + 1


def render_lines(style, lines, qty_s, money_s):
    rows = []
    blocks = []
    if style == 0:
        rows.append('Item | Code | Count | UOM | Book cost')
        for ln, q, m in zip(lines, qty_s, money_s):
            name = ln['item_name']
            code = ln['item_code']
            unit = ln['unit']
            rows.append(f'{name} | {code} | {q} | {unit} | {m}')
        return join(rows)
    if style == 1:
        rows.append('Code / Item / UOM / Book cost / Count')
        for ln, q, m in zip(lines, qty_s, money_s):
            name = ln['item_name']
            code = ln['item_code']
            unit = ln['unit']
            rows.append(f'{code} / {name} / {unit} / {m} / {q}')
        return join(rows)
    if style == 2:
        for ln, q, m in zip(lines, qty_s, money_s):
            name = ln['item_name']
            code = ln['item_code']
            unit = ln['unit']
            blocks.append(join([
                f'Goods: {name}',
                f'Stock code: {code}',
                f'UOM: {unit}',
                f'Count: {q}',
                f'Book cost: {m}',
            ]))
        return (NL + NL).join(blocks)
    if style == 3:
        rows.append('Description ^ SKU ^ Pieces ^ Measure ^ Dollars')
        for ln, q, m in zip(lines, qty_s, money_s):
            name = ln['item_name']
            code = ln['item_code']
            unit = ln['unit']
            rows.append(f'{name} ^ {code} ^ {q} ^ {unit} ^ {m}')
        return join(rows)
    if style == 4:
        rows.append('Name ; Code ; Pieces ; Measure ; Dollars')
        for ln, q, m in zip(lines, qty_s, money_s):
            name = ln['item_name']
            code = ln['item_code']
            unit = ln['unit']
            rows.append(f'{name} ; {code} ; {q} ; {unit} ; {m}')
        return join(rows)
    if style == 5:
        for ln, q, m in zip(lines, qty_s, money_s):
            name = ln['item_name']
            code = ln['item_code']
            unit = ln['unit']
            blocks.append(join([
                f'Book cost {m}',
                f'Pieces {q}',
                f'Measure {unit}',
                f'Description {name}',
                f'SKU {code}',
            ]))
        return (NL + NL).join(blocks)
    if style == 6:
        rows.append('Pieces, Measure, Description, SKU, Dollars')
        for ln, q, m in zip(lines, qty_s, money_s):
            name = ln['item_name']
            code = ln['item_code']
            unit = ln['unit']
            rows.append(f'{q}, {unit}, {name}, {code}, {m}')
        return join(rows)
    if style == 7:
        for ln, q, m in zip(lines, qty_s, money_s):
            name = ln['item_name']
            code = ln['item_code']
            unit = ln['unit']
            blocks.append(join([
                f'Dollars {m}',
                f'Measure {unit}',
                f'Pieces {q}',
                f'SKU {code}',
                f'Description {name}',
            ]))
        return (NL + NL).join(blocks)
    if style == 8:
        rows.append('Dollars :: Pieces :: Measure :: Description :: SKU')
        for ln, q, m in zip(lines, qty_s, money_s):
            name = ln['item_name']
            code = ln['item_code']
            unit = ln['unit']
            rows.append(f'{m} :: {q} :: {unit} :: {name} :: {code}')
        return join(rows)
    if style == 9:
        rows.append('Measure // Description // SKU // Dollars // Pieces')
        for ln, q, m in zip(lines, qty_s, money_s):
            name = ln['item_name']
            code = ln['item_code']
            unit = ln['unit']
            rows.append(f'{unit} // {name} // {code} // {m} // {q}')
        return join(rows)
    fail('style')


def location_pieces(style, source, dest):
    pieces = {}
    if style == 2:
        pieces['route'] = f'Route watched was {source} to {dest}.'
    elif style == 5:
        pieces['route'] = f'Receiving {dest} ends the walk that began at {source}.'
    elif style == 6:
        pieces['route'] = f'Left {source} for internal delivery into {dest}.'
    elif style == 9:
        pieces['route'] = f'Arriving at {dest} after leaving {source}.'
    elif style == 0 or style == 1:
        pieces['source'] = f'Pulled at {source}'
        pieces['dest'] = f'Put away at {dest}'
    elif style == 3:
        pieces['source'] = f'Origin spot {source}.'
        pieces['dest'] = f'Receiving spot {dest}.'
    elif style == 4:
        pieces['source'] = f'Origin {source}.'
        pieces['dest'] = f'Receiving {dest}.'
    elif style == 7:
        pieces['source'] = f'Source bin {source}.'
        pieces['dest'] = f'Destination bin {dest}.'
    elif style == 8:
        pieces['source'] = f'From bin {source}.'
        pieces['dest'] = f'Arriving bin {dest}.'
    else:
        fail('location style')
    return pieces


def build(seed, idx):
    style = idx % 10
    status, cue = status_and_cue(idx)
    draw = Draw(seed, idx)
    year = 2024 + draw.num(3)
    month = 2 + draw.num(8)
    day = 2 + draw.num(27)
    date = f'{year:04d}-{month:02d}-{day:02d}'
    ref_n = 10000 + draw.num(90000)
    ref = f'{REF_PREFIX[style]}-{ref_n:05d}'
    source = SOURCES[draw.num(len(SOURCES))]
    dest = DESTS[draw.num(len(DESTS))]
    k = LINE_COUNTS[style]
    used_items = set()
    used_codes = set()
    used_qty = set()
    used_cents = set()
    lines = []
    qty_s = []
    money_s = []
    for j in range(k):
        item_i = draw.num(len(CATALOG))
        if item_i in used_items:
            item_i = (item_i + 1) % len(CATALOG)
            while item_i in used_items:
                item_i = (item_i + 1) % len(CATALOG)
        used_items.add(item_i)
        name, unit = CATALOG[item_i]
        pref = CODE_PREFIX[draw.num(len(CODE_PREFIX))]
        code_n = 5000 + draw.num(4000)
        while code_n in used_codes:
            code_n += 1
            if code_n > 8999:
                code_n = 5000
        used_codes.add(code_n)
        code = f'{pref}-{code_n}'
        raw_q = draw.num(700)
        if style == 5 and j == 0:
            qty = 1
            if qty in used_qty:
                fail('pinned qty')
            used_qty.add(qty)
        elif style == 3:
            qty = place_unique(1200 + raw_q, used_qty, lambda value: 1200 + ((value - 1200 + 1) % 700))
        else:
            qty = place_unique(101 + (raw_q % 399), used_qty, lambda value: 101 + ((value - 101 + 1) % 399))
        raw_d = draw.num(1800)
        raw_r = draw.num(3)
        rem = (25, 50, 75)[raw_r]
        if style == 7:
            cents = rem
        elif style == 4:
            cents = (2200 + raw_d) * 100 + rem
        else:
            cents = (500 + (raw_d % 400)) * 100 + rem
        cents = place_unique(cents, used_cents, lambda value: bump_cents(value, idx))
        lines.append({
            'item_name': name,
            'item_code': code,
            'quantity': qty,
            'unit': unit,
            'unit_value': cents_to_number(cents),
        })
        qty_s.append(str(qty))
        money_s.append(format_money(cents, WITH_DOLLAR[style]))
    pieces = location_pieces(style, source, dest)
    pieces['date'] = f'{DATE_LEAD[style]} {date}'
    pieces['ref'] = f'{REF_LEAD[style]} {ref}'
    pieces['cue'] = f'{CUE_LEAD[style]} {cue}.'
    pieces['caption'] = CAPTIONS[style]
    pieces['lines'] = render_lines(style, lines, qty_s, money_s)
    ordered = []
    for key in ORDERS[style]:
        ordered.append(pieces[key])
    drawer = drawer_name(idx)
    head = [
        ORGS[style],
        f'Bookkeeping drawer {drawer}.',
        TITLES[style],
        '',
        TASK,
        PURPOSES[style],
        INHOUSE[style],
        NOTES[style],
        '',
    ]
    text = join(head + ordered + ['', CLOSINGS[style]])
    facts = {
        'transfer_reference': ref,
        'transfer_date': date,
        'source_location': source,
        'destination_location': dest,
        'movement_status': status,
        'lines': lines,
    }
    return {
        'id': f'v-t{SAMPLE_NO}-{idx:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def check_pools():
    for source in SOURCES:
        for dest in DESTS:
            if source == dest or source in dest or dest in source:
                fail('pool overlap')
    names = []
    for name, unit in CATALOG:
        names.append(name)
        if unit not in UNIT_WORDS:
            fail('unit pool')
    for i, left in enumerate(names):
        for j, right in enumerate(names):
            if i != j and left in right:
                fail('name pool')


def wording_key(text):
    chars = []
    in_digits = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                chars.append('0')
                in_digits = True
        else:
            in_digits = False
            chars.append(ch)
    return join([''.join(chars)]).split() and ' '.join(''.join(chars).split())


def check_id(row_id):
    if not row_id.startswith('v-'):
        return False
    rest = row_id[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def check_row(row, idx):
    if list(row.keys()) != ['id', 'sample_no', 'input', 'facts']:
        fail('row keys')
    if 'expected' in row:
        fail('expected')
    if not check_id(row['id']):
        fail('id')
    if type(row['sample_no']) is not int or row['sample_no'] != SAMPLE_NO:
        fail('sample')
    text = row['input']
    if type(text) is not str or text.strip() == '':
        fail('input')
    if TASK not in text:
        fail('task')
    facts = row['facts']
    if set(facts.keys()) != set(FACT_KEYS):
        fail('fact keys')
    status, cue = status_and_cue(idx)
    if facts['movement_status'] != status:
        fail('status')
    if facts['movement_status'] not in STATUSES:
        fail('enum')
    for key in ('transfer_reference', 'transfer_date', 'source_location', 'destination_location'):
        value = facts[key]
        if type(value) is not str or value.strip() == '':
            fail('blank')
        if term_count(text, value) < 1:
            fail(key)
    date = facts['transfer_date']
    if len(date) != 10 or date[4] != '-' or date[7] != '-':
        fail('date form')
    if text.count(facts['transfer_reference']) < 1:
        fail('ref count')
    lines = facts['lines']
    if type(lines) is not list or len(lines) != LINE_COUNTS[idx % 10]:
        fail('line count')
    pos = 0
    for ln in lines:
        if set(ln.keys()) != set(LINE_KEYS):
            fail('line keys')
        for key in ('item_name', 'item_code', 'unit'):
            if type(ln[key]) is not str or ln[key].strip() == '':
                fail('line blank')
            if term_count(text, ln[key]) < 1:
                fail(key)
        if type(ln['quantity']) is not int or ln['quantity'] <= 0:
            fail('qty type')
        if standalone_count(text, str(ln['quantity'])) < 1:
            fail('qty text')
        if type(ln['unit_value']) is not float or not (ln['unit_value'] > 0):
            fail('value type')
        if json.dumps(ln['unit_value']) not in text:
            fail('value text')
        name_at = text.find(ln['item_name'], pos)
        code_at = text.find(ln['item_code'], pos)
        if name_at < 0 or code_at < 0:
            fail('order')
        pos = max(name_at + len(ln['item_name']), code_at + len(ln['item_code']))
    for unit in UNIT_WORDS:
        expected = 0
        for ln in lines:
            if ln['unit'] == unit:
                expected += 1
        if term_count(text, unit) != expected:
            fail('unit ' + unit)
    for cue_word in ALL_CUES:
        expected = 1 if cue_word == cue else 0
        if term_count(text, cue_word) != expected:
            fail('cue ' + cue_word)
    if facts['source_location'] == facts['destination_location']:
        fail('same bin')


def check_set(rows):
    ids = set()
    folded = set()
    groups = {}
    statuses = set()
    for row in rows:
        if row['id'] in ids:
            fail('dup id')
        ids.add(row['id'])
        fold = ' '.join(row['input'].lower().split())
        if fold in folded:
            fail('dup input')
        folded.add(fold)
        key = wording_key(row['input'])
        groups[key] = groups.get(key, 0) + 1
        statuses.add(row['facts']['movement_status'])
    if len(rows) >= 2:
        for count in groups.values():
            if count * 2 > len(rows):
                fail('variety')
        if len(statuses) < 2:
            fail('status variety')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    if args.per_task < 0:
        raise SystemExit(2)
    check_pools()
    rows = []
    for idx in range(args.per_task):
        row = build(args.seed, idx)
        check_row(row, idx)
        rows.append(row)
    check_set(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
