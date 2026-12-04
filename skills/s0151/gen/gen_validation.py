import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 151

STORES = [
    ('Northwind Outfitters', 'NW'),
    ('Cedar Post Goods', 'CD'),
    ('Lark Street Mercantile', 'LS'),
    ('Bright Kiln Studio', 'BK'),
    ('Mesa Route Supply', 'MR'),
    ('Copper Lantern Co', 'CL'),
    ('Sable Creek Trading', 'SB'),
    ('Kindling Post Goods', 'KN'),
    ('Westferry Market Co', 'WM'),
    ('Hollow Oak Supply', 'HO'),
    ('Pebble Shore Goods', 'PS'),
    ('Red Lantern Mercantile', 'RL'),
]

PERIODS = [
    'January 2026',
    'February 2024',
    'April 2025',
    'May 2023',
    'June 2026',
    'August 2024',
    'September 2025',
    'October 2022',
    'November 2025',
    'December 2024',
    'Q1 2026',
    'Q3 2024',
]

RATES = [3.25, 3.5, 2.5, 1.5, 3, 4.5, 2.25, 3.75, 1.25, 4]
ORDER_COUNTS = [6, 7, 5, 8, 6, 9, 10, 5, 4, 7]
EXP_COUNTS = [5, 6, 6, 7, 5, 6, 5, 8, 6, 7]
CENT_PRICES = [6.25, 7.25, 14.75, 19.25, 36.75, 75.25, 9.5, 18.5, 48.5, 96.5]
CENT_AMOUNTS = [6.25, 12.5, 18.75, 48.25, 35.5, 88.5, 210.5, 428.5, 14.75, 63.5]
MARKS = [
    'amber', 'birch', 'cobalt', 'drift', 'elm',
    'flint', 'grove', 'hazel', 'iris', 'juniper',
]

PRICES = [
    6.25, 7.5, 8.0, 9.5, 12.0, 14.75, 15.0, 18.5, 19.25, 24.0,
    27.5, 32.0, 36.75, 42.0, 48.5, 55.0, 64.0, 75.25, 89.0, 96.5,
    110.0, 128.0, 145.5, 199.0, 240.0, 325.0, 480.0, 1250.0,
]

AMOUNTS = [
    4.5, 6.25, 8.0, 12.5, 15.0, 18.75, 22.0, 29.0, 35.5, 42.0,
    48.25, 63.5, 75.0, 88.5, 96.0, 120.0, 145.25, 180.0, 210.5, 264.0,
    310.0, 428.5, 560.0, 875.0,
]

STATUSES = ['shipped', 'refunded', 'cancelled']
CATS = ['cost_of_goods', 'shipping', 'advertising', 'software', 'other']

STATUS_CUES = {
    'shipped': ['shipped', 'delivered', 'fulfilled'],
    'refunded': ['refunded', 'returned', 'refund issued'],
    'cancelled': ['cancelled', 'canceled', 'voided'],
}

CAT_CUES = {
    'cost_of_goods': ['cost of goods', 'COGS', 'wholesale', 'inventory purchase'],
    'shipping': ['shipping', 'postage', 'freight'],
    'advertising': ['advertising', 'ads', 'promotion'],
    'software': ['software', 'subscription', 'platform fee'],
    'other': ['other', 'supplies', 'office'],
}

COGS_MEMOS = [
    'Ceramic mug restock', 'Cotton tee reorder', 'Candle tin lot', 'Notebook case lot',
    'Wool blanket lot', 'Enamel mug lot', 'Glass jar lot', 'Linen apron lot',
    'Stoneware bowl lot', 'Maple board lot', 'Beeswax bar lot', 'Cast trivet lot',
    'Denim tote lot', 'Soy candle case', 'Oak tray lot', 'Copper scoop lot',
    'Linen napkin lot', 'Steel bottle lot', 'Clay vase lot', 'Paper journal lot',
    'Alloy spoon lot', 'Canvas bin lot', 'Cork trivet lot', 'Tin pitcher lot',
]

SHIP_MEMOS = [
    'Carrier pickup charge', 'Label roll refill', 'Zone surcharge', 'Pallet move to dock',
    'Carton dim weight', 'Rural drop add-on', 'Saturday handoff', 'Box truck to bay',
    'Sack reroute', 'Night sort charge', 'Oversize piece charge', 'Hold at counter',
    'Reverse leg scan', 'Dock door charge', 'Trailer spot charge', 'Bag consolidation',
    'Manifest correction', 'Address fix charge', 'Second attempt charge', 'Lobby handoff',
    'Gate pass charge', 'Weekend window charge', 'Stair carry charge', 'Curb handoff',
]

AD_MEMOS = [
    'Search campaign', 'Newsletter boost', 'Banner placement', 'Catalog insert',
    'Street fair booth', 'Pin listing', 'Weekend circular', 'Postcard drop',
    'Radio spot', 'Window cling print', 'Sponsor banner', 'Coupon card print',
    'Local guide listing', 'Fall lookbook', 'Sample kit mailer', 'Poster run',
    'Town page listing', 'Morning show spot', 'Plaza booth rental', 'Flyer bundle',
    'Bus bench print', 'County fair booth', 'Neighborhood card', 'Harvest mailer',
]

SOFT_MEMOS = [
    'Theme license', 'Helpdesk seat', 'Storefront app plan', 'Image host plan',
    'Tax tool seat', 'Email tool seat', 'Chat seat', 'Gallery add-on',
    'Report export seat', 'Barcode seat', 'Theme add-on seat', 'Backup seat',
    'Domain renewal', 'SSL seat', 'Analytics seat', 'Page builder seat',
    'Staff login seat', 'Invoice tool seat', 'Review tool seat', 'File host seat',
    'Calendar seat', 'Survey seat', 'Label maker seat', 'Note tool seat',
]

OTHER_MEMOS = [
    'Kraft mailers', 'Tissue wrap rolls', 'Shelf labels', 'Packing tape rolls',
    'Bubble mailers', 'Display hooks', 'Thank-you cards', 'Marker set',
    'Tape gun', 'Tissue paper case', 'Hang tags', 'Size stickers',
    'Ribbon spool', 'Counter tray', 'Paper bags', 'Twine cone',
    'Stamp pad', 'Shelf talkers', 'Bin labels', 'Wristband roll',
    'Glue stick', 'Pencil cup', 'Mailer boxes', 'Corner protectors',
]

MEMO_POOLS = {
    'cost_of_goods': COGS_MEMOS,
    'shipping': SHIP_MEMOS,
    'advertising': AD_MEMOS,
    'software': SOFT_MEMOS,
    'other': OTHER_MEMOS,
}

ORDER_TITLE = [
    'Sales export',
    'Orders logged',
    'Sheet grid',
    'Delivery log',
    'Pack slips',
    'Counter tape',
    'Settlement lines',
    'Folder order list',
    'Tickmark orders',
    'Section A orders',
]

ORDER_COLS = [
    'Order | Units | Each | Outcome',
    'Order - Outcome - Units - Each',
    'Each :: Units :: Order :: Outcome',
    'Order / Outcome / Each / Units',
    '',
    'Units | Each | Outcome | Order',
    'Order ~ Each ~ Outcome ~ Units',
    '',
    'Outcome | Units | Order | Each',
    'Units; Order; Outcome; Each',
]

EXP_TITLE = [
    'Expense register',
    'Bills logged',
    'Bill grid',
    'Purchasing scratch',
    'Vendor bills',
    'Paid-outs',
    'Outflow lines',
    'Folder outlay list',
    'Tickmark bills',
    'Section B expenses',
]

EXP_COLS = [
    'Memo | Amount | Class',
    'Class - Memo - Amount',
    'Class :: Amount :: Memo',
    'Amount / Memo / Class',
    '',
    'Amount | Class | Memo',
    'Memo ~ Amount ~ Class',
    '',
    'Memo // Amount // Class',
    'Amount; Memo; Class',
]

FEE_LINE = [
    'Merchant schedule: card processing @@ of gross card sales. The register does not list that charge.',
    'Processor note: @@ on the card volume. Leave it off the bill list.',
    'The fee cell shows @@ and applies to card gross. It is not one of the bills.',
    'Card processor posts @@. Not written on the scratch list.',
    'Acquirer pricing sheet shows @@.',
    'Terminal profile card rate @@ sits outside paid-outs.',
    'Rate card line: processing @@ on sales volume. Outflows above exclude it.',
    'The acquirer keeps @@. Do not add a second line for it under outlays.',
    'Engagement memo: processor percentage is @@ of card receipts. Excluded from disbursements on purpose.',
    'Quoted rate @@ of processed volume. Section B is silent on that rate.',
]

PURPOSES = [
    'Staff note: calculate revenue, sales, and expenses using the spreadsheet.',
    'Please calculate revenue, sales, and expenses using the financial accounting file before the board pack.',
    'The close checklist says to calculate revenue, sales, and expenses using the workbook.',
    'Please calculate revenue, sales, and expenses using the ledger for the store close.',
    'Before the financial accounting close, calculate revenue, sales, and expenses using the source lines.',
    'Please calculate revenue, sales, and expenses using the spreadsheet and the registers on this tape.',
    'Please calculate revenue, sales, and expenses using the spreadsheet on this settlement.',
    'Month-end ask: calculate revenue, sales, and expenses using the accounting workbook.',
    'Controller note: calculate revenue, sales, and expenses using the financial accounting system for this packet.',
    'Staff accountant task: calculate revenue, sales, and expenses using the spreadsheet.',
]

SECTION_ORDER = ['oef', 'foe', 'efo', 'ofe', 'oef', 'eof', 'feo', 'eof', 'oef', 'ofe']


def fail(msg):
    raise SystemExit(msg)


def digits(number):
    rendered = json.dumps(number)
    if 'e' in rendered or 'E' in rendered or ' ' in rendered:
        fail('unstable number')
    return rendered


def money(number):
    rendered = digits(number)
    if rendered.startswith('-'):
        return rendered
    return '$' + rendered


def fee_text(rate, style):
    rendered = digits(rate)
    if style == 0:
        return rendered + '%'
    return rendered + ' percent'


def edge_ok(ch, number):
    if ch == '':
        return True
    if ch.isalnum() or ch == '_':
        return False
    if number and ch == '.':
        return False
    return True


def boundary_ok(text, phrase):
    if phrase == '':
        return False
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before = text[i - 1] if i > 0 else ''
        end = i + len(phrase)
        after = text[end] if end < len(text) else ''
        if edge_ok(before, False) and edge_ok(after, False):
            return True
        start = i + 1


def number_ok(text, number):
    token = digits(number)
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        before = text[i - 1] if i > 0 else ''
        end = i + len(token)
        after = text[end] if end < len(text) else ''
        if edge_ok(before, True) and edge_ok(after, True):
            if before == '-' and not token.startswith('-'):
                start = i + 1
                continue
            return True
        start = i + 1


def wording_key(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isdigit():
            while i < n and text[i].isdigit():
                i += 1
            out.append('0')
        elif ch.isspace():
            while i < n and text[i].isspace():
                i += 1
            out.append(' ')
        else:
            out.append(ch)
            i += 1
    return ''.join(out).strip()


def fold_case_space(text):
    return ' '.join(text.lower().split())


def valid_id(ident):
    if not ident.startswith('v-'):
        return False
    rest = ident[2:]
    if len(rest) < 1 or len(rest) > 40:
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def make_id(i):
    if i < 100:
        suffix = f'{i:02d}'
    else:
        suffix = str(i)
    ident = 'v-s151-' + suffix
    if not valid_id(ident):
        fail('bad id')
    return ident


def mark_for(i):
    if i < len(MARKS):
        return MARKS[i]
    return MARKS[i % len(MARKS)] + ' plus ' + MARKS[(i // 3) % len(MARKS)]


def all_cues():
    found = []
    for cues in STATUS_CUES.values():
        found.extend(cues)
    for cues in CAT_CUES.values():
        found.extend(cues)
    return found


def static_bits():
    bits = []
    bits.extend(ORDER_TITLE)
    bits.extend(ORDER_COLS)
    bits.extend(EXP_TITLE)
    bits.extend(EXP_COLS)
    bits.extend(FEE_LINE)
    bits.extend(PURPOSES)
    bits.extend([
        'SALES EXPORT AND CASH REGISTER',
        'From: ledger@shop.example',
        'To: owner@shop.example',
        'Subject: close for',
        'WORKBOOK SHEET DUMP',
        'DOCK LOG AND PURCHASING SCRATCH',
        'Seller on the manifest:',
        'Run stamp:',
        'MERCHANT PACKET',
        'Period covered:',
        'COUNTER TAPE AND PAID-OUTS',
        'Tape date group:',
        'CHANNEL SETTLEMENT ATTACHMENT',
        'Statement month:',
        'Shop:',
        'YEAR FOLDER PRINTOUT',
        'Folder tab:',
        'PENCIL COPY FOR THE ENGAGEMENT',
        'Client:',
        'Engagement label:',
        'BOARD PACK SOURCE SCHEDULE',
        'Entity header:',
        'Schedule name:',
        'Workpaper code',
        'plus',
    ])
    return bits


def validate_static():
    groups = [
        ORDER_TITLE, ORDER_COLS, EXP_TITLE, EXP_COLS, FEE_LINE, PURPOSES,
        SECTION_ORDER, RATES, ORDER_COUNTS, EXP_COUNTS, MARKS, CENT_PRICES, CENT_AMOUNTS,
    ]
    length = len(groups[0])
    if length != 10:
        fail('layout length')
    for group in groups[1:]:
        if len(group) != length:
            fail('layout length')
    if len(set(MARKS)) != len(MARKS):
        fail('mark unique')
    if len(STORES) < 10 or len(PERIODS) < 10:
        fail('name pool')
    if len(STORES) != len(PERIODS):
        fail('name pool')
    for count in ORDER_COUNTS:
        if count < 4 or count > 12:
            fail('order count range')
    for count in EXP_COUNTS:
        if count < 5 or count > 10:
            fail('expense count range')
    for order in SECTION_ORDER:
        if sorted(order) != ['e', 'f', 'o']:
            fail('section order')
    for line in FEE_LINE:
        if line.count('@@') != 1:
            fail('fee placeholder')
    seen_prefix = set()
    seen_store = set()
    for store, prefix in STORES:
        if store in seen_store or prefix in seen_prefix:
            fail('store unique')
        seen_store.add(store)
        seen_prefix.add(prefix)
        if store != store.strip() or store == '':
            fail('store spacing')
        if len(prefix) != 2:
            fail('prefix length')
        for ch in prefix:
            if ch < 'A' or ch > 'Z':
                fail('prefix letters')
        for ch in store:
            if ch.isdigit():
                fail('store digit')
    if len(set(PERIODS)) != len(PERIODS):
        fail('period unique')
    for period in PERIODS:
        if period != period.strip() or period == '':
            fail('period spacing')
        for store, _prefix in STORES:
            if store in period or period in store:
                fail('store period overlap')
    memos = []
    for cat in CATS:
        pool = MEMO_POOLS[cat]
        if len(pool) < 20:
            fail('memo pool short')
        if len(set(pool)) != len(pool):
            fail('memo unique')
        memos.extend(pool)
    if len(set(memos)) != len(memos):
        fail('memo unique')
    cues = all_cues()
    for memo in memos:
        if memo != memo.strip() or memo == '':
            fail('memo spacing')
        for ch in memo:
            if ch.isdigit():
                fail('memo digit')
        for cue in cues:
            if cue in memo:
                fail('memo cue')
    for left in memos:
        for right in memos:
            if left != right and boundary_ok(right, left):
                fail('memo overlap')
    for bit in static_bits():
        for ch in bit:
            if ch.isdigit():
                fail('static digit')
        for cue in cues:
            if boundary_ok(bit, cue):
                fail('static cue')
    for purpose in PURPOSES:
        for word in ('calculate', 'revenue', 'sales', 'expenses', 'using'):
            if not boundary_ok(purpose, word):
                fail('purpose coverage')
    blob = NL.join(PURPOSES)
    if not boundary_ok(blob, 'spreadsheet'):
        fail('missing spreadsheet')
    if not boundary_ok(blob, 'financial') or not boundary_ok(blob, 'accounting'):
        fail('missing accounting')
    for mark in MARKS:
        for ch in mark:
            if ch.isdigit() or ch == ' ':
                fail('mark shape')
        for cue in cues:
            if boundary_ok(mark, cue):
                fail('mark cue')
    for number in list(RATES) + list(PRICES) + list(AMOUNTS) + list(CENT_PRICES) + list(CENT_AMOUNTS):
        digits(number)
    for number in (1250.0, 1432.25, -18.75, -35.5, 480):
        digits(number)
    for store, _prefix in STORES:
        for cue in cues:
            if boundary_ok(store, cue):
                fail('store cue')
    for period in PERIODS:
        for cue in cues:
            if boundary_ok(period, cue):
                fail('period cue')


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        payload = f'{self.seed}-{self.n}'.encode()
        digest = hashlib.sha256(payload).digest()
        self.n += 1
        return int.from_bytes(digest, 'big')


def take_k(bag, pool, k):
    items = list(pool)
    if k > len(items):
        fail('pool shorter than requested rows')
    chosen = []
    for _ in range(k):
        idx = bag.take() % len(items)
        chosen.append(items.pop(idx))
    return chosen


def order_line(kind, order):
    i = order['order_id']
    q = digits(order['quantity'])
    p = money(order['unit_price'])
    c = order['cue']
    if kind == 0:
        return i + ' | ' + q + ' | ' + p + ' | ' + c
    if kind == 1:
        return i + ' - ' + c + ' - ' + q + ' - ' + p
    if kind == 2:
        return p + ' :: ' + q + ' :: ' + i + ' :: ' + c
    if kind == 3:
        return i + ' / ' + c + ' / ' + p + ' / ' + q
    if kind == 4:
        return 'Slip ' + i + NL + 'Outcome ' + c + NL + 'Units ' + q + NL + 'Each ' + p
    if kind == 5:
        return q + ' | ' + p + ' | ' + c + ' | ' + i
    if kind == 6:
        return i + ' ~ ' + p + ' ~ ' + c + ' ~ ' + q
    if kind == 7:
        return p + ' for ' + i + ' (' + q + ' units, ' + c + ')'
    if kind == 8:
        return c + ' | ' + q + ' | ' + i + ' | ' + p
    return q + '; ' + i + '; ' + c + '; ' + p


def expense_line(kind, expense):
    d = expense['description']
    a = money(expense['amount'])
    c = expense['cue']
    if kind == 0:
        return d + ' | ' + a + ' | ' + c
    if kind == 1:
        return c + ' - ' + d + ' - ' + a
    if kind == 2:
        return c + ' :: ' + a + ' :: ' + d
    if kind == 3:
        return a + ' / ' + d + ' / ' + c
    if kind == 4:
        return 'Bill memo ' + d + NL + 'Class ' + c + NL + 'Amount ' + a
    if kind == 5:
        return a + ' | ' + c + ' | ' + d
    if kind == 6:
        return d + ' ~ ' + a + ' ~ ' + c
    if kind == 7:
        return a + ' for ' + d + ' [' + c + ']'
    if kind == 8:
        return d + ' // ' + a + ' // ' + c
    return a + '; ' + d + '; ' + c


def block(title, columns, lines):
    out = [title]
    if columns != '':
        out.append(columns)
    out.extend(lines)
    return out


def prefix_lines(kind, store, period):
    if kind == 0:
        return ['SALES EXPORT AND CASH REGISTER', store, period]
    if kind == 1:
        return [
            'From: ledger@shop.example',
            'To: owner@shop.example',
            'Subject: close for ' + store,
            '',
            period,
        ]
    if kind == 2:
        return ['WORKBOOK SHEET DUMP', period, store]
    if kind == 3:
        return [
            'DOCK LOG AND PURCHASING SCRATCH',
            'Seller on the manifest: ' + store,
            'Run stamp: ' + period,
        ]
    if kind == 4:
        return ['MERCHANT PACKET', store, 'Period covered: ' + period]
    if kind == 5:
        return ['COUNTER TAPE AND PAID-OUTS', store, 'Tape date group: ' + period]
    if kind == 6:
        return [
            'CHANNEL SETTLEMENT ATTACHMENT',
            'Statement month: ' + period,
            'Shop: ' + store,
        ]
    if kind == 7:
        return ['YEAR FOLDER PRINTOUT', store, 'Folder tab: ' + period]
    if kind == 8:
        return [
            'PENCIL COPY FOR THE ENGAGEMENT',
            'Client: ' + store,
            'Engagement label: ' + period,
        ]
    return [
        'BOARD PACK SOURCE SCHEDULE',
        'Entity header: ' + store,
        'Schedule name: ' + period,
    ]


def render(kind, store, period, fee, purpose, orders, expenses, mark):
    orders_block = block(ORDER_TITLE[kind], ORDER_COLS[kind], [order_line(kind, o) for o in orders])
    expenses_block = block(EXP_TITLE[kind], EXP_COLS[kind], [expense_line(kind, e) for e in expenses])
    fee_line = FEE_LINE[kind].replace('@@', fee)
    sections = {
        'o': orders_block,
        'e': expenses_block,
        'f': [fee_line],
    }
    parts = list(prefix_lines(kind, store, period))
    parts.append(purpose)
    parts.append('')
    for key in SECTION_ORDER[kind]:
        parts.extend(sections[key])
        parts.append('')
    parts.append('Workpaper code ' + mark)
    return NL.join(parts)


def paint_edges(slot, orders, expenses):
    orders[-1]['unit_price'] = CENT_PRICES[slot]
    expenses[0]['amount'] = CENT_AMOUNTS[slot]
    if slot == 4:
        placed = False
        for order in orders[:-1]:
            if order['status'] == 'refunded':
                order['unit_price'] = 1250.0
                placed = True
                break
        if not placed:
            orders[0]['unit_price'] = 1250.0
    if slot == 5:
        expenses[1]['amount'] = 1432.25
    if slot == 6:
        for order in orders:
            if order['status'] == 'cancelled':
                order['quantity'] = 480
                break
    if slot == 2:
        expenses[-1]['amount'] = -18.75
    if slot == 7:
        expenses[-1]['amount'] = -35.5


def public_orders(orders):
    out = []
    for order in orders:
        out.append({
            'order_id': order['order_id'],
            'quantity': order['quantity'],
            'unit_price': order['unit_price'],
            'status': order['status'],
        })
    return out


def public_expenses(expenses):
    out = []
    for expense in expenses:
        out.append({
            'description': expense['description'],
            'amount': expense['amount'],
            'category': expense['category'],
        })
    return out


def is_number(value):
    return type(value) in (int, float)


def validate_row(row, fee):
    if set(row.keys()) != {'id', 'sample_no', 'input', 'facts'}:
        fail('row keys')
    if not valid_id(row['id']):
        fail('bad id')
    if type(row['sample_no']) is not int or row['sample_no'] != SAMPLE_NO:
        fail('sample_no')
    text = row['input']
    if type(text) is not str or text.strip() == '':
        fail('input')
    facts = row['facts']
    if type(facts) is not dict:
        fail('facts type')
    if tuple(facts.keys()) != (
        'store_name', 'period', 'processing_fee_rate_percent', 'orders', 'expenses',
    ):
        fail('fact keys')
    store = facts['store_name']
    period = facts['period']
    rate = facts['processing_fee_rate_percent']
    orders = facts['orders']
    expenses = facts['expenses']
    if type(store) is not str or store.strip() == '' or not boundary_ok(text, store):
        fail('store')
    if type(period) is not str or period.strip() == '' or not boundary_ok(text, period):
        fail('period')
    if not is_number(rate) or rate <= 0 or not number_ok(text, rate):
        fail('rate')
    if fee not in text:
        fail('fee form')
    if type(orders) is not list or len(orders) < 4 or len(orders) > 12:
        fail('order count')
    if type(expenses) is not list or len(expenses) < 4 or len(expenses) > 10:
        fail('expense count')
    seen_status = set()
    seen_ids = set()
    for order in orders:
        if tuple(order.keys()) != ('order_id', 'quantity', 'unit_price', 'status'):
            fail('order keys')
        oid = order['order_id']
        qty = order['quantity']
        price = order['unit_price']
        status = order['status']
        if type(oid) is not str or oid.strip() == '' or not boundary_ok(text, oid):
            fail('order id')
        if type(qty) is not int or qty <= 0 or not number_ok(text, qty):
            fail('qty')
        if not is_number(price) or not number_ok(text, price):
            fail('price')
        if status not in STATUSES:
            fail('status')
        if oid in seen_ids:
            fail('dup order')
        seen_ids.add(oid)
        seen_status.add(status)
    if seen_status != set(STATUSES):
        fail('status coverage')
    seen_cat = set()
    seen_desc = set()
    for expense in expenses:
        if tuple(expense.keys()) != ('description', 'amount', 'category'):
            fail('expense keys')
        desc = expense['description']
        amount = expense['amount']
        cat = expense['category']
        if type(desc) is not str or desc.strip() == '' or not boundary_ok(text, desc):
            fail('memo')
        if not is_number(amount) or not number_ok(text, amount):
            fail('amount')
        if cat not in CATS:
            fail('category')
        if desc in seen_desc:
            fail('dup memo')
        seen_desc.add(desc)
        seen_cat.add(cat)
    if seen_cat != set(CATS):
        fail('category coverage')


def build_rows(seed, n):
    validate_static()
    if n > len(STORES):
        fail('per-task exceeds name pools')
    bag = Bag(seed)
    stores = take_k(bag, STORES, n)
    periods = take_k(bag, PERIODS, n)
    pools = {}
    for cat in CATS:
        pools[cat] = list(MEMO_POOLS[cat])
    seen_status = {}
    seen_cat = {}
    for status in STATUSES:
        seen_status[status] = set()
    for cat in CATS:
        seen_cat[cat] = set()
    rows = []
    for i in range(n):
        slot = i % 10
        store, prefix = stores[i]
        period = periods[i]
        rate = RATES[slot]
        style = 0 if i % 2 == 0 else 1
        start = 10000 + bag.take() % 80000
        orders = []
        for j in range(ORDER_COUNTS[slot]):
            status = STATUSES[(j + i) % 3]
            cue = STATUS_CUES[status][i % len(STATUS_CUES[status])]
            order = {
                'order_id': prefix + '-' + str(start + j),
                'quantity': 1 + bag.take() % 24,
                'unit_price': PRICES[bag.take() % len(PRICES)],
                'status': status,
                'cue': cue,
            }
            orders.append(order)
            seen_status[status].add(cue)
        expenses = []
        for j in range(EXP_COUNTS[slot]):
            cat = CATS[(j + i) % 5]
            cue = CAT_CUES[cat][i % len(CAT_CUES[cat])]
            choices = pools[cat]
            if len(choices) == 0:
                fail('memo pool exhausted')
            desc = choices.pop(bag.take() % len(choices))
            expense = {
                'description': desc,
                'amount': AMOUNTS[bag.take() % len(AMOUNTS)],
                'category': cat,
                'cue': cue,
            }
            expenses.append(expense)
            seen_cat[cat].add(cue)
        paint_edges(slot, orders, expenses)
        fee = fee_text(rate, style)
        text = render(slot, store, period, fee, PURPOSES[slot], orders, expenses, mark_for(i))
        facts = {
            'store_name': store,
            'period': period,
            'processing_fee_rate_percent': rate,
            'orders': public_orders(orders),
            'expenses': public_expenses(expenses),
        }
        row = {
            'id': make_id(i),
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': facts,
        }
        validate_row(row, fee)
        rows.append(row)
    if n >= 4:
        for status in STATUSES:
            if seen_status[status] != set(STATUS_CUES[status]):
                fail('status cues')
        for cat in CATS:
            if seen_cat[cat] != set(CAT_CUES[cat]):
                fail('category cues')
    folded = []
    wordings = []
    ids = []
    for row in rows:
        folded.append(fold_case_space(row['input']))
        wordings.append(wording_key(row['input']))
        ids.append(row['id'])
    if len(set(folded)) != len(folded):
        fail('duplicate input')
    if len(set(wordings)) != len(wordings):
        fail('wording collapse')
    if len(set(ids)) != len(ids):
        fail('duplicate id')
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args(argv)
    if args.per_task < 1:
        fail('per-task must be a positive integer')
    rows = build_rows(args.seed, args.per_task)
    chunks = []
    for row in rows:
        chunks.append(json.dumps(row, allow_nan=False))
    sys.stdout.write(NL.join(chunks) + NL)


if __name__ == '__main__':
    main(sys.argv[1:])
