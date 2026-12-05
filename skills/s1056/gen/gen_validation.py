import argparse
import hashlib
import json


def seed_bytes(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def take(self, mod):
        mixed = hashlib.sha256(seed_bytes(self.seed, self.n) + self.k.to_bytes(4, 'big')).digest()
        self.k += 1
        return int.from_bytes(mixed[:8], 'big') % mod

    def pick(self, seq):
        return seq[self.take(len(seq))]

    def letters(self):
        alpha = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
        return self.pick(alpha) + self.pick(alpha)


BANDS = {
    'small': (2000, 90000),
    'big': (200000, 900000),
    'low': (99999, 99999),
    'high': (100000, 100000),
    'equip': (25000, 25000),
}

TITLES = {
    'invoice': ['VENDOR INVOICE', 'TAX INVOICE'],
    'credit_memo': ['CREDIT MEMO', 'CREDIT NOTE'],
    'expense_report': ['EXPENSE REPORT', 'EXPENSE CLAIM'],
}
DEPT_CUES = {
    'sales': ['Sales'],
    'operations': ['Operations', 'Ops'],
    'administration': ['Administration', 'Admin'],
    'warehouse': ['Warehouse', 'Whse'],
}
NLABEL = {
    'invoice': 'Invoice No.',
    'credit_memo': 'Credit Memo No.',
    'expense_report': 'Report No.',
}
PRE = {
    'invoice': ['APV-', 'TINV-', 'BILLX-'],
    'credit_memo': ['KRED-', 'CNX-', 'RCR-'],
    'expense_report': ['CLM-', 'RPTX-', 'EXR-'],
}
FIRMS = [
    'Bramble Wholesale', 'Quarry Goods Ltd', 'Helio Trading', 'Marrow and Finch',
    'Cinder Peak Mills', 'Veldt Provisions', 'Sable Row Partners', 'Nimbus Cartage',
    'Yarrow Bindery', 'Plover Metals', 'Ilex Cabinet Works', 'Thornfield Mills',
]
PEOPLE = [
    'Jonas Pell', 'Mara Ellison', 'Helen Cho', 'Noor Voss', 'Ruth Keller', 'Owen Blake',
    'Lila Ferris', 'Samir Adeyemi', 'Patrick Holm', 'Edith Navarro', 'Caleb Quinn', 'Willa Trent',
]
DESCS = {
    'office_supplies': [
        'Black toner cartridges', 'Box of pens', 'Letter file folders',
        'Reams of copy paper', 'Box of staples',
    ],
    'postage_shipping': [
        'Metered postage', 'Overnight courier drop', 'Inbound freight on pallets',
        'Small parcel to the annex',
    ],
    'utilities': [
        'March electricity', 'Quarter water and sewer', 'Branch internet service', 'Kiln natural gas',
    ],
    'rent': ['Suite rent', 'Scissor lift rental', 'Storage lease'],
    'repairs': ['Dock door repair', 'Lift maintenance', 'Press servicing'],
    'travel_meals': [
        'Coach airfare', 'Night hotel room', 'Downtown taxi', 'Crew meals', 'Logged mileage',
    ],
    'software': ['Payroll software seats', 'Planner subscription'],
    'professional_fees': ['Outside legal counsel', 'Statutory audit', 'Plant consulting days'],
    'equipment': ['Staff laptop', 'Floor desktop computer', 'Spare monitor', 'Front desk'],
    'other': ['Shop miscellaneous charge', 'Counter sundry fee'],
}
VLABELS = [
    {'invoice': 'Vendor', 'credit_memo': 'Payee', 'expense_report': 'Employee'},
    {'invoice': 'From', 'credit_memo': 'Vendor', 'expense_report': 'Employee'},
    {'invoice': 'Vendor', 'credit_memo': 'From', 'expense_report': 'Payee'},
    {'invoice': 'From', 'credit_memo': 'Payee', 'expense_report': 'Employee'},
    {'invoice': 'Vendor', 'credit_memo': 'Payee', 'expense_report': 'Payee'},
    {'invoice': 'From', 'credit_memo': 'Vendor', 'expense_report': 'Employee'},
    {'invoice': 'Vendor', 'credit_memo': 'From', 'expense_report': 'Employee'},
    {'invoice': 'From', 'credit_memo': 'Payee', 'expense_report': 'Payee'},
    {'invoice': 'Vendor', 'credit_memo': 'Vendor', 'expense_report': 'Employee'},
    {'invoice': 'From', 'credit_memo': 'From', 'expense_report': 'Employee'},
]
SPECS = [
    [('invoice', 'sales', [('office_supplies', 'small'), ('postage_shipping', 'small')])],
    [('credit_memo', 'warehouse', [('equipment', 'big'), ('repairs', 'low')])],
    [('expense_report', 'operations', [('travel_meals', 'small'), ('travel_meals', 'small'), ('software', 'big')])],
    [
        ('invoice', 'administration', [('utilities', 'small'), ('rent', 'high')]),
        ('credit_memo', 'warehouse', [('equipment', 'equip')]),
    ],
    [
        ('expense_report', 'sales', [('professional_fees', 'big'), ('other', 'small')]),
        ('invoice', 'operations', [('postage_shipping', 'small'), ('repairs', 'small')]),
    ],
    [
        ('invoice', 'administration', [
            ('office_supplies', 'small'), ('utilities', 'small'), ('rent', 'small'),
            ('software', 'small'), ('other', 'small'),
        ]),
        ('credit_memo', 'sales', [('professional_fees', 'small')]),
        ('expense_report', 'warehouse', [('travel_meals', 'small')]),
    ],
    [('invoice', 'operations', [
        ('equipment', 'big'), ('repairs', 'small'), ('postage_shipping', 'small'),
        ('office_supplies', 'small'), ('utilities', 'small'),
    ])],
    [
        ('credit_memo', 'administration', [('rent', 'small'), ('repairs', 'small')]),
        ('expense_report', 'sales', [('travel_meals', 'high'), ('software', 'small')]),
    ],
    [
        ('invoice', 'warehouse', [('equipment', 'equip'), ('other', 'small')]),
        ('expense_report', 'operations', [('professional_fees', 'small'), ('travel_meals', 'small')]),
        ('credit_memo', 'administration', [('office_supplies', 'small')]),
    ],
    [('expense_report', 'sales', [
        ('travel_meals', 'small'), ('travel_meals', 'low'),
        ('professional_fees', 'big'), ('software', 'small'),
    ])],
]
STYLES = [
    {
        'banner': 'Westford accounts room, letterhead packet',
        'stamp': 'Mailroom checked',
        'cover': 'Code the sheets in this packet according to company procedures.',
        'sheet': 'SHEET', 'dept': 'Department: {dept}',
        'bill': 'Description    Qty    Each    Extension', 'exp': 'Particulars    Claimed',
        'order': ['sheet', 'title', 'who', 'number', 'vendor', 'dept', 'meta', 'items', 'footer'],
        'sep': '----------', 'cover_first': True, 'semi': False,
    },
    {
        'banner': 'Redcliff return folio',
        'stamp': 'Night drop box',
        'cover': 'Coding clerk: apply company procedures to every document below.',
        'sheet': 'FORM', 'dept': 'Dept: {dept}',
        'bill': 'Goods    Count    Rate    Extended', 'exp': 'Outing detail    Claimed figure',
        'order': ['sheet', 'dept', 'title', 'who', 'vendor', 'number', 'meta', 'items', 'footer'],
        'sep': '**********', 'cover_first': False, 'semi': False,
    },
    {
        'banner': 'Harrow staff jacket',
        'stamp': 'Front counter received',
        'cover': 'Please code these documents according to company procedures before month end.',
        'sheet': 'BLOCK', 'dept': 'Department on the form: {dept}',
        'bill': 'What    How many    Price    Line figure', 'exp': 'Out of pocket detail    Claimed figure',
        'order': ['sheet', 'vendor', 'title', 'who', 'dept', 'number', 'meta', 'items', 'footer'],
        'sep': '~~~~~~~~~~', 'cover_first': True, 'semi': False,
    },
    {
        'banner': 'Merton paired batch',
        'stamp': 'Window slot received',
        'cover': 'Batch for coding. Follow company procedures on each document.',
        'sheet': 'PAIR', 'dept': 'Spending Dept: {dept}',
        'bill': 'Item text    Count    Rate    Line figure', 'exp': 'Staff detail    Claimed figure',
        'order': ['sheet', 'number', 'title', 'who', 'dept', 'vendor', 'items', 'meta', 'footer'],
        'sep': '##########', 'cover_first': False, 'semi': False,
    },
    {
        'banner': 'Solano queue message',
        'stamp': 'Side door received',
        'cover': 'Mail drop. Code each document according to company procedures.',
        'sheet': 'SLIP', 'dept': 'Department charged: {dept}',
        'bill': 'Detail    Count    Price    Line figure', 'exp': 'Errand detail    Claimed figure',
        'order': ['sheet', 'meta', 'dept', 'vendor', 'title', 'who', 'number', 'items', 'footer'],
        'sep': '++++++++++', 'cover_first': True, 'semi': False,
    },
    {
        'banner': 'Keene three-page clip',
        'stamp': 'Morning pile',
        'cover': 'Coding room set. Company procedures apply to every document here.',
        'sheet': 'PAGE', 'dept': 'Dept name: {dept}',
        'bill': 'Work described    Count    Rate    Line figure', 'exp': 'Outing detail    Claimed figure',
        'order': ['sheet', 'title', 'who', 'dept', 'number', 'vendor', 'items', 'footer', 'meta'],
        'sep': '..........', 'cover_first': False, 'semi': False,
    },
    {
        'banner': 'Bristow semicolon register',
        'stamp': 'Back room pile',
        'cover': 'Enter codes for these documents under company procedures.',
        'sheet': 'ROW', 'dept': 'Department label: {dept}',
        'bill': 'Detail ; count ; rate ; line figure', 'exp': 'Detail ; claimed figure',
        'order': ['sheet', 'dept', 'title', 'who', 'number', 'vendor', 'meta', 'items', 'footer'],
        'sep': '__________', 'cover_first': True, 'semi': True,
    },
    {
        'banner': 'Alden voucher carbon',
        'stamp': 'Cage slot received',
        'cover': 'Carbon set. Code each document according to company procedures.',
        'sheet': 'STUB', 'dept': 'Dept for the set: {dept}',
        'bill': 'Stub detail    Count    Rate    Line figure', 'exp': 'Stub detail    Claimed figure',
        'order': ['sheet', 'vendor', 'number', 'title', 'who', 'dept', 'items', 'footer', 'meta'],
        'sep': '-=-=-=-=-=', 'cover_first': False, 'semi': False,
    },
    {
        'banner': 'Pewter meeting exhibit',
        'stamp': 'Tabled at the meeting',
        'cover': 'Minutes attachment. Code the quoted documents according to company procedures.',
        'sheet': 'EXHIBIT', 'dept': 'Department noted: {dept}',
        'bill': 'Quoted detail    Count    Rate    Line figure', 'exp': 'Quoted detail    Claimed figure',
        'order': ['sheet', 'title', 'who', 'number', 'vendor', 'dept', 'items', 'meta', 'footer'],
        'sep': '>>>>>>>>>>', 'cover_first': True, 'semi': False,
    },
    {
        'banner': 'Lark binder leaf',
        'stamp': 'Filed in the binder',
        'cover': 'Binder section. Code every document according to company procedures.',
        'sheet': 'LEAF', 'dept': 'Dept on the tab: {dept}',
        'bill': 'Leaf detail    Count    Rate    Line figure', 'exp': 'Leaf detail    Claimed figure',
        'order': ['sheet', 'dept', 'number', 'vendor', 'title', 'who', 'meta', 'items', 'footer'],
        'sep': '<<<<<<<<<<', 'cover_first': False, 'semi': False,
    },
]


def money(cents, commas, dollar, parens):
    whole = format(cents // 100, ',') if commas else str(cents // 100)
    body = whole + '.' + '%02d' % (cents % 100)
    if dollar:
        body = '$' + body
    if parens:
        body = '(' + body + ')'
    return body


def fact_amount(cents):
    if cents % 100 == 0:
        return cents // 100
    text = str(cents // 100) + '.' + '%02d' % (cents % 100)
    return json.loads(text)


def pick_cents(bag, band, used):
    lo, hi = band
    span = hi - lo + 1
    if span == 1:
        cents = lo
        if cents in used:
            raise SystemExit('cents')
        used.add(cents)
        return cents
    for _ in range(100):
        cents = lo + bag.take(span)
        if cents in used or cents == 202600:
            continue
        used.add(cents)
        return cents
    cents = lo
    while cents in used or cents == 202600:
        cents += 1
        if cents > hi:
            raise SystemExit('cents')
    used.add(cents)
    return cents


def split_line(bag, cents, used, dtype):
    if dtype == 'expense_report':
        return 1, cents
    options = [1]
    for q in (2, 3, 4):
        if cents % q == 0:
            unit = cents // q
            if unit >= 1000 and unit not in used and unit != 202600:
                options.append(q)
    qty = options[bag.take(len(options))]
    return qty, cents // qty


def take_name(bag, pool, used):
    start = bag.take(len(pool))
    for offset in range(len(pool)):
        name = pool[(start + offset) % len(pool)]
        if name not in used:
            used.add(name)
            return name
    raise SystemExit('names')


def take_made(make, used):
    for _ in range(80):
        num = make()
        if num not in used:
            used.add(num)
            return num
    num = make()
    while num in used:
        num += 'R'
    used.add(num)
    return num


def take_num(bag, prefixes, used):
    def make():
        return bag.pick(prefixes) + str(30000 + bag.take(60000))
    return take_made(make, used)


def take_tagged(bag, prefix, base, span, used):
    def make():
        return prefix + str(base + bag.take(span))
    return take_made(make, used)


def build(seed, n):
    bag = Bag(seed, n)
    mark = bag.letters()
    used_cents = {137, 202600}
    used_names = set()
    used_nums = set()
    docs = []
    for di, (dtype, dept, linespec) in enumerate(SPECS[n % 10]):
        pool = PEOPLE if dtype == 'expense_report' else FIRMS
        lines = []
        for cat, band in linespec:
            lines.append({
                'cat': cat,
                'desc': bag.pick(DESCS[cat]),
                'total': pick_cents(bag, BANDS[band], used_cents),
            })
        docs.append({
            'dtype': dtype,
            'dept_key': dept,
            'dept': DEPT_CUES[dept][(n + di) % len(DEPT_CUES[dept])],
            'title': TITLES[dtype][(n + di) % 2],
            'vendor': take_name(bag, pool, used_names),
            'number': take_num(bag, PRE[dtype], used_nums),
            'nlabel': NLABEL[dtype],
            'vlabel': VLABELS[n % 10][dtype],
            'po': take_tagged(bag, 'PO-', 900000, 80000, used_nums) if dtype == 'invoice' else None,
            'ref': take_tagged(bag, 'APV-', 30000, 60000, used_nums) if dtype == 'credit_memo' else None,
            'lines': lines,
        })
    for doc in docs:
        for ln in doc['lines']:
            qty, unit = split_line(bag, ln['total'], used_cents, doc['dtype'])
            ln['qty'] = qty
            ln['unit'] = unit
    return docs, mark


def render_doc(style, doc, index, commas, dollar):
    gap = ' ; ' if style['semi'] else '    '
    meta_lines = ['Date: March 2026']
    if doc['po']:
        meta_lines.append('Buyer order ' + doc['po'])
    if doc['ref']:
        meta_lines.append('Against invoice ' + doc['ref'])
    if doc['dtype'] == 'invoice':
        meta_lines.append('Terms: Net thirty days')
    elif doc['dtype'] == 'expense_report':
        meta_lines.append('Receipts are in the envelope')
    else:
        meta_lines.append('Applies to the open item only')
    head = style['exp'] if doc['dtype'] == 'expense_report' else style['bill']
    item_lines = []
    for ln in doc['lines']:
        total = money(ln['total'], commas, dollar, doc['dtype'] == 'credit_memo')
        if doc['dtype'] == 'expense_report':
            item_lines.append(ln['desc'] + gap + total)
        else:
            unit = money(ln['unit'], commas, dollar, False)
            item_lines.append(gap.join([ln['desc'], str(ln['qty']), unit, total]))
    total_cents = 0
    for ln in doc['lines']:
        total_cents += ln['total']
    if doc['dtype'] == 'invoice':
        footer_lines = [
            'Subtotal ' + money(total_cents, commas, dollar, False),
            'Tax ' + money(137, commas, dollar, False),
            'Total ' + money(total_cents + 137, commas, dollar, False),
        ]
    elif doc['dtype'] == 'credit_memo':
        footer_lines = ['Total credit ' + money(total_cents, commas, dollar, True)]
    else:
        footer_lines = ['Total claimed ' + money(total_cents, commas, dollar, False)]
    blocks = {
        'sheet': style['sheet'] + ' ' + 'ABC'[index],
        'title': doc['title'],
        'who': doc['vendor'],
        'number': doc['nlabel'] + ' ' + doc['number'],
        'vendor': doc['vlabel'] + ': ' + doc['vendor'],
        'dept': style['dept'].format(dept=doc['dept']),
        'meta': '\n'.join(meta_lines),
        'items': '\n' + head + '\n' + '\n'.join(item_lines),
        'footer': '\n' + '\n'.join(footer_lines),
    }
    return '\n'.join(blocks[key] for key in style['order'])


def render_packet(style, docs, mark, commas, dollar):
    body = ('\n' + style['sep'] + '\n').join(
        render_doc(style, doc, i, commas, dollar) for i, doc in enumerate(docs)
    )
    head = [style['banner'] + ', packet mark ' + mark, style['stamp']]
    if style['cover_first']:
        parts = head + [style['cover'], body]
    else:
        parts = head + [body, style['cover']]
    return '\n\n'.join(parts)


def make_row(seed, n):
    docs, mark = build(seed, n)
    style = STYLES[n % 10]
    text = render_packet(style, docs, mark, n % 2 == 0, n % 3 != 1)
    documents = []
    for doc in docs:
        documents.append({
            'doc_number': doc['number'],
            'vendor': doc['vendor'],
            'doc_type': doc['dtype'],
            'department': doc['dept_key'],
            'lines': [
                {'category': ln['cat'], 'amount': fact_amount(ln['total'])}
                for ln in doc['lines']
            ],
        })
    return {
        'id': 'v-t1056-%02d' % n,
        'sample_no': 1056,
        'input': text,
        'facts': {'documents': documents},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    for n in range(args.per_task):
        print(json.dumps(make_row(args.seed, n)))


if __name__ == '__main__':
    main()
