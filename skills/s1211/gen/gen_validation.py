#!/usr/bin/env python3

import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 1211

TYPES = [
    'Postcard',
    'Trifold Brochure',
    'Bifold Mailer',
    'Reply Card',
    'Self-Mailer',
    'Newsletter',
    'Catalog',
    'Buckslip',
    'Statement',
    'Coupon Sheet',
    'Rack Card',
    'Door Hanger',
    'Booklet',
    'Flyer',
    'Outer Envelope',
    'Window Envelope',
    'Letter Pack',
    'Magalog',
    'Insert Card',
    'Seal Mailer',
]

SIZES = [
    '4 x 6 in',
    '5 x 7 in',
    '6 x 9 in',
    '6 x 11 in',
    '9 x 12 in',
    '11 x 17 in',
    '7 x 5 in',
    '10 x 13 in',
    '12 x 9 in',
    '8.5 x 11 in',
    '8.5 x 14 in',
    '5.5 x 8.5 in',
    '4.25 x 6 in',
    '3.5 x 5 in',
    '3.67 x 8.5 in',
    '6 x 4.5 in',
]

DECOY_TYPES = [
    'Proof Slip',
    'File Sample',
    'House Copy',
    'Color Target',
    'Plant Tag',
    'Art Hold Sheet',
]

DECOY_SIZES = [
    '2 x 3 in',
    '1 x 4 in',
    '2.5 x 2.5 in',
    '3 x 3 in',
]

CUSTOMERS = [
    'Northline Credit Union',
    'Harbor and Pine Clinic',
    'Red Cedar Library',
    'Lakeshore Transit',
    'Field and Rowan Supply',
    'Cinder Street Bakery',
    'Marlow Civic Band',
    'Eastwell Water District',
    'Bright Hollow Nursery',
    'Kestrel Desk Cooperative',
    'Orchard Municipal Court',
    'Pebble Hill Museum',
]

CAMPAIGNS = [
    'Spring member drive',
    'Quarterly notice run',
    'Enrollment window kit',
    'Donor renewal',
    'Service interruption notice',
    'Route change notice',
    'Annual meeting packet',
    'Policy renewal set',
    'Pool hours notice',
    'Rate change notice',
    'Boiler inspection notice',
    'Shelf restock notice',
]

PLANTS = ['Hall C', 'Plant 2', 'Annex D', 'Floor 3', 'Wing B']

CSRS = [
    'Ellen Ward',
    'Marcus Hale',
    'Priya Nand',
    'Owen Blake',
    'Celia Moss',
    'Jonah Peck',
    'Ruth Adler',
    'Hugo Lane',
    'Nina Crowe',
    'Paul Estes',
]

PAPERS = [
    '70 lb matte text',
    '80 lb gloss cover',
    '60 lb offset',
    '100 lb silk cover',
    '24 lb white wove',
    '67 lb vellum bristol',
]

INKS = [
    'black only',
    'black plus one spot',
    'full color',
    'two spot colors',
]

CLASSES = [
    'USPS Marketing Mail',
    'First-Class Mail',
    'Nonprofit Marketing Mail',
    'Presort First-Class',
]

PREFIXES = ['PO', 'WO', 'JOB', 'ML', 'PR', 'JT', 'SO', 'PM']

MONTHS = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December',
]

STREETS = [
    '400 Market Street',
    '18 Cedar Avenue',
    '250 River Road',
    '9 Orchard Lane',
    '120 Depot Street',
    '77 Mill Road',
    '15 Harbor Avenue',
    '640 Field Street',
]

CITIES = [
    'Millford',
    'Harrow',
    'Cedar Bend',
    'North Pool',
    'Eastwick',
    'Red Hollow',
    'Glassford',
    'Pine Landing',
]

MARKS = [
    'amber',
    'birch',
    'cedar',
    'drift',
    'elm',
    'flint',
    'grove',
    'hazel',
    'ivory',
    'juniper',
    'kelp',
    'linen',
    'maple',
    'north',
    'otter',
    'pebble',
    'quartz',
    'ridge',
    'spruce',
    'timber',
]

SINGLE = [name for name in TYPES if ' ' not in name]
MULTI = [name for name in TYPES if ' ' in name]

PLAN = [
    {'decoy': True, 'same': False, 'single': True, 'hyphen': False, 'kinds': ['dec']},
    {'decoy': False, 'same': False, 'single': False, 'hyphen': False, 'kinds': ['int', 'any', 'any']},
    {'decoy': True, 'same': False, 'single': False, 'hyphen': False, 'kinds': ['any', 'any']},
    {'decoy': False, 'same': True, 'single': False, 'hyphen': False, 'kinds': ['dec', 'int']},
    {'decoy': True, 'same': False, 'single': False, 'hyphen': False, 'kinds': ['any', 'int', 'dec']},
    {'decoy': False, 'same': False, 'single': False, 'hyphen': False, 'kinds': ['dec', 'int', 'any', 'any']},
    {'decoy': True, 'same': False, 'single': False, 'hyphen': False, 'kinds': ['any', 'any']},
    {'decoy': False, 'same': False, 'single': False, 'hyphen': True, 'kinds': ['int', 'dec', 'any']},
    {'decoy': True, 'same': False, 'single': False, 'hyphen': False, 'kinds': ['dec', 'any']},
    {'decoy': False, 'same': False, 'single': False, 'hyphen': False, 'kinds': ['any', 'any', 'int']},
]


class Bag:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def num(self):
        n = self.n
        seed = self.seed
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        return int.from_bytes(digest, 'big')

    def pick(self, seq):
        return seq[self.num() % len(seq)]

    def pop(self, seq):
        return seq.pop(self.num() % len(seq))


def with_commas(value):
    text = str(value)
    parts = []
    while text:
        parts.append(text[-3:])
        text = text[:-3]
    parts.reverse()
    return ','.join(parts)


def take_size(bag, sizes, kind):
    if kind == 'dec':
        pool = [size for size in sizes if '.' in size]
    elif kind == 'int':
        pool = [size for size in sizes if '.' not in size]
    else:
        return bag.pop(sizes)
    choice = bag.pop(pool)
    sizes.remove(choice)
    return choice


def choose_items(bag, plan):
    kinds = plan['kinds']
    sizes = list(SIZES)
    if plan['same']:
        item_type = bag.pop(list(MULTI))
        return [(item_type, take_size(bag, sizes, kind)) for kind in kinds]
    types = list(SINGLE if plan['single'] else TYPES)
    pairs = []
    for slot, kind in enumerate(kinds):
        if plan['hyphen'] and slot == 0:
            item_type = 'Self-Mailer'
            types = [name for name in types if name != item_type]
        else:
            item_type = bag.pop(types)
        pairs.append((item_type, take_size(bag, sizes, kind)))
    return pairs


def date_pair(bag):
    month = bag.pick(MONTHS)
    year = 2026 + bag.num() % 2
    press = 1 + bag.num() % 18
    mail = press + 1 + bag.num() % (27 - press)
    press_date = str(press) + ' ' + month + ' ' + str(year)
    mail_date = str(mail) + ' ' + month + ' ' + str(year)
    return press_date, mail_date


def one_date(bag):
    month = bag.pick(MONTHS)
    year = 2026 + bag.num() % 2
    day = 1 + bag.num() % 27
    return str(day) + ' ' + month + ' ' + str(year)


def money(bag):
    dollars = 300 + bag.num() % 9000
    cents = bag.num() % 100
    return '$' + with_commas(dollars) + '.' + str(cents).zfill(2)


def enrich(bag, pairs):
    items = []
    for item_type, item_size in pairs:
        press_date, mail_date = date_pair(bag)
        qty = 250 + bag.num() % 19750
        items.append({
            'item_type': item_type,
            'item_size': item_size,
            'qty': with_commas(qty),
            'mail_class': bag.pick(CLASSES),
            'press_date': press_date,
            'mail_date': mail_date,
        })
    return items


def make_ctx(bag, index, pairs, plan):
    items = enrich(bag, pairs)
    decoy = None
    if plan['decoy']:
        decoy = {
            'item_type': bag.pop(list(DECOY_TYPES)),
            'item_size': bag.pop(list(DECOY_SIZES)),
        }
    prefix = bag.pick(PREFIXES)
    serial = 30000 + index * 700 + bag.num() % 700
    return {
        'order_id': prefix + '-' + str(serial),
        'customer': bag.pick(CUSTOMERS),
        'account': 'AC' + str(600000 + bag.num() % 300000),
        'campaign': bag.pick(CAMPAIGNS),
        'plant': bag.pick(PLANTS),
        'csr': bag.pick(CSRS),
        'paper': bag.pick(PAPERS),
        'ink': bag.pick(INKS),
        'address': bag.pick(STREETS) + ', ' + bag.pick(CITIES),
        'ext': str(100 + bag.num() % 900),
        'started': one_date(bag),
        'postage': money(bag),
        'items': items,
        'decoy': decoy,
    }


def finish(parts):
    return NL.join(parts) + NL


def pipe_row(parts):
    return ' | '.join(parts)


def semi_row(parts):
    return '; '.join(parts)


def t0(c):
    parts = [
        'JOB JACKET',
        'House: ' + c['plant'],
        'Address: ' + c['address'],
        'Customer: ' + c['customer'],
        'Account: ' + c['account'],
        'Campaign: ' + c['campaign'],
        'Planner: ' + c['csr'],
        'Extension: ' + c['ext'],
        'Production order ' + c['order_id'],
        'This production order was cut on ' + c['started'] + '.',
        'Confirm the type and the size of each released piece before plates are made.',
        'Released pieces are scheduled for printing and mailing.',
        'Jog the pieces before they go in the feeder.',
    ]
    for it in c['items']:
        parts += [
            'RELEASED PIECE',
            'Name: ' + it['item_type'],
            'Trim: ' + it['item_size'],
            'Copies: ' + it['qty'],
            'Mail class: ' + it['mail_class'],
            'Press date: ' + it['press_date'],
            'Mail date: ' + it['mail_date'],
        ]
    decoy = c['decoy']
    parts += [
        'HELD PIECE',
        'Name: ' + decoy['item_type'],
        'Trim: ' + decoy['item_size'],
        'Art hold. This piece is not scheduled for printing or mailing.',
        'Stock: ' + c['paper'],
        'Ink: ' + c['ink'],
        'Postage: ' + c['postage'],
        'Hand the jacket to the mail clerk when the press sheet is signed.',
        'Jacket complete.',
    ]
    return finish(parts)


def t1(c):
    parts = [
        'PRINT SHOP DOCKET',
        'Plant: ' + c['plant'],
        'Site: ' + c['address'],
        'Lead: ' + c['csr'],
        'Ext: ' + c['ext'],
        'For: ' + c['customer'],
        'Account: ' + c['account'],
        'Job name: ' + c['campaign'],
        'This docket is production order ' + c['order_id'] + '.',
        'Started ' + c['started'] + '.',
        'Every row on this docket is scheduled for printing and mailing.',
        'The mail machine operator checks type and size before the feeder is set.',
        'Set the tabber after the inkjet.',
        'Row | Trim | Piece | Copies | Class | Press | Mail',
    ]
    for n, it in enumerate(c['items'], 1):
        parts.append(pipe_row([
            str(n),
            it['item_size'],
            it['item_type'],
            it['qty'],
            it['mail_class'],
            it['press_date'],
            it['mail_date'],
        ]))
    parts += [
        'Stock: ' + c['paper'],
        'Ink: ' + c['ink'],
        'Postage: ' + c['postage'],
        'Tray and tag after printing, then release the trays to mailing.',
        'Docket complete.',
    ]
    return finish(parts)


def t2(c):
    parts = [
        'PLANNING DESK NOTE',
        'To: mail machine operator at ' + c['plant'],
        'From: ' + c['csr'] + ', ext ' + c['ext'],
        'Site: ' + c['address'],
        'Customer: ' + c['customer'],
        'Account: ' + c['account'],
        'Campaign: ' + c['campaign'],
        'Production order ' + c['order_id'],
        'This production order was written on ' + c['started'] + '.',
        'Live blocks are scheduled for printing and mailing.',
        'The clerk reads the type and the size while building the mail file.',
        'Keep one piece from the first tray with the note.',
    ]
    for n, it in enumerate(c['items'], 1):
        parts += [
            'LIVE BLOCK ' + str(n),
            'Schedule: printing and mailing',
            'Name: ' + it['item_type'],
            'Trim: ' + it['item_size'],
            'Copies: ' + it['qty'],
            'Class: ' + it['mail_class'],
            'Press: ' + it['press_date'],
            'Drop: ' + it['mail_date'],
        ]
    decoy = c['decoy']
    parts += [
        'HELD BLOCK',
        'Schedule: not printing and not mailing',
        'Name: ' + decoy['item_type'],
        'Trim: ' + decoy['item_size'],
        'Planner file sample. This piece is not scheduled for printing or mailing.',
        'Paper: ' + c['paper'],
        'Ink: ' + c['ink'],
        'Postage: ' + c['postage'],
        'Note complete.',
    ]
    return finish(parts)


def t3(c):
    labels = ['A', 'B', 'C', 'D', 'E', 'F']
    parts = [
        'PRODUCTION ORDER FORM',
        'Number: ' + c['order_id'],
        'Bill to: ' + c['customer'],
        'Account: ' + c['account'],
        'Plant: ' + c['plant'],
        'Address: ' + c['address'],
        'Entered by: ' + c['csr'],
        'Extension: ' + c['ext'],
        'Campaign: ' + c['campaign'],
        'Form date: ' + c['started'],
        'This production order lists the versions scheduled for printing and mailing.',
        'Match the type and the size on each line before imposing.',
        'Do not gang the two trims on one form.',
    ]
    for n, it in enumerate(c['items']):
        parts.append(
            'Line '
            + labels[n]
            + ' | mail '
            + it['mail_date']
            + ' | press '
            + it['press_date']
            + ' | qty '
            + it['qty']
            + ' | '
            + it['mail_class']
            + ' | size '
            + it['item_size']
            + ' | piece '
            + it['item_type']
        )
    parts += [
        'Stock: ' + c['paper'],
        'Color: ' + c['ink'],
        'Postage: ' + c['postage'],
        'Mail the versions as separate drops.',
        'Form complete.',
    ]
    return finish(parts)


def t4(c):
    parts = [
        'PRODUCTION CONTROL RECORD',
        'Floor: ' + c['plant'],
        'Address: ' + c['address'],
        'Customer: ' + c['customer'],
        'Account: ' + c['account'],
        'Campaign: ' + c['campaign'],
        'Clerk: ' + c['csr'],
        'Extension: ' + c['ext'],
        'Document title: production order',
        'Control number: ' + c['order_id'],
        'Entered: ' + c['started'],
        'A kept record is scheduled for printing and mailing.',
        'Transfer the type and the size onto the mail log.',
        'Log the meter reading at the end of the run.',
    ]
    for n, it in enumerate(c['items'], 1):
        parts += [
            'RECORD ' + str(n),
            'Print flag: YES',
            'Mail flag: YES',
            'Piece: ' + it['item_type'],
            'Trim: ' + it['item_size'],
            'Quantity: ' + it['qty'],
            'Class: ' + it['mail_class'],
            'Press: ' + it['press_date'],
            'Drop: ' + it['mail_date'],
        ]
    decoy = c['decoy']
    parts += [
        'RECORD NOT KEPT',
        'Print flag: NO',
        'Mail flag: YES',
        'Piece: ' + decoy['item_type'],
        'Trim: ' + decoy['item_size'],
        'Leftover stock for carrier pickup. This record is not scheduled for printing or mailing.',
        'Paper: ' + c['paper'],
        'Ink: ' + c['ink'],
        'Postage: ' + c['postage'],
        'Control copy complete.',
    ]
    return finish(parts)


def t5(c):
    parts = [
        'MAIL CLERK MEMO',
        'To: mail clerks and mail machine operators',
        'From: ' + c['csr'] + ' at ' + c['plant'],
        'Address: ' + c['address'],
        'Customer: ' + c['customer'],
        'Account: ' + c['account'],
        'Campaign: ' + c['campaign'],
        'Extension: ' + c['ext'],
        'Production order: ' + c['order_id'],
        'Memo date: ' + c['started'],
        'Every grid line is scheduled for printing and mailing.',
        'The mail clerk reads the type and the size from the grid.',
        'Band the pieces and tray them by ZIP.',
        'Piece; Trim; Copies; Class; Press day; Mail day',
    ]
    for it in c['items']:
        parts.append(semi_row([
            it['item_type'],
            it['item_size'],
            it['qty'],
            it['mail_class'],
            it['press_date'],
            it['mail_date'],
        ]))
    parts += [
        'Paper quote: ' + c['paper'],
        'Ink quote: ' + c['ink'],
        'Postage quote: ' + c['postage'],
        'One pallet, stretch wrap, address panel facing out.',
        'Memo complete.',
    ]
    return finish(parts)


def t6(c):
    parts = [
        'TRAVELER TICKET',
        'Production order ' + c['order_id'],
        'Customer: ' + c['customer'],
        'Account: ' + c['account'],
        'Campaign: ' + c['campaign'],
        'Site: ' + c['plant'],
        'Address: ' + c['address'],
        'Planner: ' + c['csr'],
        'Ext: ' + c['ext'],
        'Ticket date: ' + c['started'],
        'Stops on this traveler: prepress, printing, then mailing.',
        'Numbered lines are scheduled for printing and mailing.',
        'Write the type and the size on the tray tag.',
        'Face the address panel outward in the tray.',
    ]
    for n, it in enumerate(c['items'], 1):
        parts.append(
            'Stop '
            + str(n)
            + ' | '
            + semi_row([
                it['item_size'],
                it['item_type'],
                it['qty'],
                it['mail_class'],
                it['press_date'],
                it['mail_date'],
            ])
        )
    decoy = c['decoy']
    parts += [
        'PLANT RECORD',
        'Trim: ' + decoy['item_size'],
        'Name: ' + decoy['item_type'],
        'Plant record only. This line is not scheduled for printing or mailing.',
        'Substrate: ' + c['paper'],
        'Color: ' + c['ink'],
        'Postage: ' + c['postage'],
        'After printing, the numbered lines go straight to mailing.',
        'Traveler complete.',
    ]
    return finish(parts)


def t7(c):
    parts = [
        'INSERTER SETUP SHEET',
        'Linked production order ' + c['order_id'],
        'Location: ' + c['plant'],
        'Address: ' + c['address'],
        'Customer: ' + c['customer'],
        'Account: ' + c['account'],
        'Campaign: ' + c['campaign'],
        'Setup clerk: ' + c['csr'],
        'Ext: ' + c['ext'],
        'Setup date: ' + c['started'],
        'Each slot is scheduled for printing and mailing.',
        'The inserter setup uses the type and the size on the slot.',
        'Prove the first slot before the other slots.',
    ]
    for n, it in enumerate(c['items'], 1):
        parts += [
            'SLOT ' + str(n),
            'Class: ' + it['mail_class'],
            'Mail date: ' + it['mail_date'],
            'Press date: ' + it['press_date'],
            'Count: ' + it['qty'],
            'Format: ' + it['item_size'],
            'Description: ' + it['item_type'],
        ]
    parts += [
        'Load stock: ' + c['paper'],
        'Color: ' + c['ink'],
        'Postage pool: ' + c['postage'],
        'Setup complete.',
    ]
    return finish(parts)


def t8(c):
    parts = [
        'COMMERCIAL WORK ORDER',
        'House order: ' + c['order_id'],
        'Sold to: ' + c['customer'],
        'Account: ' + c['account'],
        'Campaign: ' + c['campaign'],
        'Fulfillment: ' + c['plant'],
        'Address: ' + c['address'],
        'Coordinator: ' + c['csr'],
        'Ext: ' + c['ext'],
        'Order date: ' + c['started'],
        'This production order keeps live items scheduled for printing and mailing.',
        'Invoice the type and the size from each live item.',
        'Hold the invoice until the mail receipt is back.',
    ]
    for n, it in enumerate(c['items'], 1):
        if n % 2 == 1:
            parts.append(
                'Item '
                + str(n)
                + ': print and mail '
                + it['qty']
                + ' of '
                + it['item_type']
                + ' at '
                + it['item_size']
                + ', class '
                + it['mail_class']
                + ', press '
                + it['press_date']
                + ', drop '
                + it['mail_date']
                + '.'
            )
        else:
            parts.append(
                'Item '
                + str(n)
                + ': drop '
                + it['mail_date']
                + ', class '
                + it['mail_class']
                + ', size '
                + it['item_size']
                + ', piece '
                + it['item_type']
                + ', copies '
                + it['qty']
                + ', press '
                + it['press_date']
                + '.'
            )
    decoy = c['decoy']
    parts += [
        'Withdrawn: ' + decoy['item_type'] + ', ' + decoy['item_size'] + '. Quote cancelled. This piece is not scheduled for printing or mailing.',
        'Board: ' + c['paper'],
        'Ink: ' + c['ink'],
        'Postage: ' + c['postage'],
        'The mail clerk reads this work order before the drop.',
        'Work order complete.',
    ]
    return finish(parts)


def t9(c):
    parts = [
        'BINDERY AND MAIL HANDOFF',
        'Production order ' + c['order_id'],
        'Customer: ' + c['customer'] + ' / ' + c['account'],
        'Campaign: ' + c['campaign'],
        'Floor: ' + c['plant'],
        'Address: ' + c['address'],
        'Lead: ' + c['csr'],
        'Ext: ' + c['ext'],
        'Handoff date: ' + c['started'],
        'RELEASE bundles are scheduled for printing and mailing.',
        'The handoff shows the type and the size of each released bundle.',
        'Stage RELEASE bundles at the mailing line.',
    ]
    for n, it in enumerate(c['items'], 1):
        parts += [
            'Bundle ' + str(n) + ' status RELEASE copies ' + it['qty'] + ' class ' + it['mail_class'],
            'size ' + it['item_size'],
            'name ' + it['item_type'],
            'press ' + it['press_date'] + ' mail ' + it['mail_date'],
        ]
    parts += [
        'Wrap spec: ' + c['paper'],
        'Print color: ' + c['ink'],
        'Postage: ' + c['postage'],
        'Move RELEASE bundles from the press to the mailing line.',
        'Handoff complete.',
    ]
    return finish(parts)


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]


def build_row(seed, index):
    plan = PLAN[index % len(PLAN)]
    bag = Bag(seed, 2000 + index * 200)
    pairs = choose_items(bag, plan)
    ctx = make_ctx(bag, index, pairs, plan)
    text = TEMPLATES[index % len(TEMPLATES)](ctx)
    if index >= len(TEMPLATES):
        mark_a = MARKS[index % len(MARKS)]
        mark_b = MARKS[(index // len(MARKS)) % len(MARKS)]
        text = text + 'Internal file mark ' + mark_a + ' ' + mark_b + '.' + NL
    n = 9000 + index
    token = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:8]
    facts = {
        'order_id': ctx['order_id'],
        'items': [
            {'item_type': item['item_type'], 'item_size': item['item_size']}
            for item in ctx['items']
        ],
    }
    return {
        'id': 'v-' + token + '-' + str(index).zfill(2),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def fail(msg):
    sys.stderr.write(msg + NL)
    sys.exit(1)


def fold(text):
    return ' '.join(text.lower().split())


def squash(text):
    chars = []
    i = 0
    length = len(text)
    while i < length:
        ch = text[i]
        if ch.isdigit():
            while i < length and text[i].isdigit():
                i += 1
            chars.append('0')
            continue
        if ch.isspace():
            while i < length and text[i].isspace():
                i += 1
            chars.append(' ')
            continue
        chars.append(ch)
        i += 1
    return ''.join(chars).strip()


def bounded_count(text, fact):
    count = 0
    start = 0
    while True:
        found = text.find(fact, start)
        if found < 0:
            return count
        before_ok = found == 0 or not text[found - 1].isalnum()
        end = found + len(fact)
        after_ok = end == len(text) or not text[end].isalnum()
        if before_ok and after_ok:
            count += 1
        start = found + 1


def require_fact(text, fact, times):
    if type(fact) is not str or fact == '' or fact.strip() != fact:
        fail('blank fact')
    if bounded_count(text, fact) < times:
        fail('missing fact ' + fact)


def check_id(row_id):
    if not row_id.startswith('v-'):
        fail('id prefix')
    rest = row_id[2:]
    if len(rest) < 1 or len(rest) > 40:
        fail('id length')
    allowed = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-'
    for ch in rest:
        if ch not in allowed:
            fail('id chars')


def check_facts(text, facts):
    if type(facts) is not dict or set(facts) != {'order_id', 'items'}:
        fail('facts keys')
    require_fact(text, facts['order_id'], 1)
    items = facts['items']
    if type(items) is not list or len(items) < 1:
        fail('items')
    type_times = {}
    size_times = {}
    for item in items:
        if type(item) is not dict or set(item) != {'item_type', 'item_size'}:
            fail('item keys')
        item_type = item['item_type']
        item_size = item['item_size']
        if type(item_type) is not str or type(item_size) is not str:
            fail('item type')
        type_times[item_type] = type_times.get(item_type, 0) + 1
        size_times[item_size] = size_times.get(item_size, 0) + 1
    for fact, times in type_times.items():
        require_fact(text, fact, times)
    for fact, times in size_times.items():
        require_fact(text, fact, times)


def check_rows(rows):
    if not rows:
        return
    seen_fold = {}
    seen_id = set()
    seen_squash = {}
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            fail('row keys')
        if 'expected' in row:
            fail('expected')
        row_id = row['id']
        if type(row_id) is not str or row_id in seen_id:
            fail('id')
        seen_id.add(row_id)
        check_id(row_id)
        if type(row['sample_no']) is not int or row['sample_no'] != SAMPLE_NO:
            fail('sample')
        text = row['input']
        if type(text) is not str or text.strip() == '':
            fail('input')
        folded = fold(text)
        if folded in seen_fold:
            fail('dup input')
        seen_fold[folded] = row_id
        squashed = squash(text)
        seen_squash[squashed] = seen_squash.get(squashed, 0) + 1
        check_facts(text, row['facts'])
        low = text.lower()
        for word in ('production order', 'printing', 'mailing', 'type', 'size', 'scheduled'):
            if word not in low:
                fail('coverage')
    limit = len(rows) // 2
    if limit < 1:
        limit = 1
    for count in seen_squash.values():
        if count > limit:
            fail('wording')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        fail('count')
    rows = []
    for index in range(args.per_task):
        rows.append(build_row(args.seed, index))
    check_rows(rows)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
