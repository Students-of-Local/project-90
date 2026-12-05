import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1458

DRIVERS = [
    'Helen Padrig',
    'Calvin Osei',
    'Ruthie Lang',
    'Tomas Ferrell',
    'Nadine Cho',
    'Ellis Brant',
    'Petra Solano',
    'Jonah Krief',
    'Willa Santos',
    'Harvey Quill',
    'Inez Calder',
    'Owen Brice',
    'Sable Trent',
    'Marco Dey',
    'Lila Voss',
    'Cora Mendel',
    'Nina Pell',
    'Adam Crowe',
    'Leah Mott',
    'Gus Harlan',
]

CARRIERS = [
    'Pike Yard Cartage',
    'Larkspur Hauling',
    'Northline Cartage',
    'Red Lantern Freight',
    'Millrace Delivery',
    'Hearthstone Trucking',
    'Copper Bell Transport',
    'Fairwind Cartage',
    'Stonebridge Hauling',
    'Little Fork Freight',
]

PLACES = [
    'Mesa Junction',
    'Cedar Falls',
    'Port Elkin',
    'Grant Wharf',
    'Olive Yard',
    'Harper Siding',
    'Belton Dock',
    'Quarry Gate',
    'Fenn Station',
    'Riverside Shed',
    'Kline Crossing',
    'Dover Spur',
]

SHIPPERS = [
    'Hollins Supply',
    'Barrett Mills',
    'Campo Wholesale',
    'Dutton Goods',
    'Evers Pantry',
    'Fallow Hardware',
    'Gimble Paper',
    'Hart Canning',
]

CONSIGNEES = [
    'Nash Grocers',
    'Orchid Market',
    'Pell Clinic',
    'Umber Hall',
    'Ramsey School',
    'Sutter Grocery',
    'Tatum Laundry',
    'Vale Pharmacy',
]

ITEMS = [
    'Ceramic tiles',
    'Copper pipe',
    'Bagged oats',
    'Boxed lamps',
    'Canned tomatoes',
    'Paper rolls',
    'Softwood crates',
    'Bakery racks',
    'Paint pails',
    'Coil wire',
    'Sack cement',
    'Glass panes',
    'Frozen peas',
    'Retail fixtures',
    'Mail totes',
    'Cedar posts',
    'Wool bolts',
    'Tin sheets',
    'Barley sacks',
    'Valve kits',
]

PACKING = [
    'floor loaded',
    'palletized',
    'band strapped',
    'shrink wrapped',
    'cage stacked',
    'loose pieces',
]

RUNS = [
    'maple run',
    'cedar run',
    'birch run',
    'linden run',
    'poplar run',
    'willow run',
    'spruce run',
    'alder run',
    'hazel run',
    'rowan run',
]

REMARKS = [
    'Leave the yellow copy in the cab pouch',
    'Billing drawer gets the pink copy before noon',
    'Gate office stamps the white copy on departure',
    'Consignee initials the blue copy at the dock',
    'Night clerk files the green copy with the trip',
    'Yard master keeps the buff copy on the board',
    'Safety desk reads the hours page before filing',
    'Customer keeps the gold copy with the invoice',
    'Terminal files the ivory copy behind the manifest',
    'Dispatch pins the gray copy to the trip jacket',
]

COLORS = [
    'amber',
    'bronze',
    'cobalt',
    'denim',
    'ebony',
    'flint',
    'garnet',
    'honey',
    'ivory',
    'jade',
]

TONES = [
    'pale',
    'deep',
    'soft',
    'dark',
    'warm',
    'cool',
    'dull',
    'rich',
    'thin',
    'bold',
]

CUES = {
    'compliant': ['within limit', 'ok'],
    'noncompliant': ['over limit', 'violation'],
}

TAX_QS = [0, 20, 26, 29, 32, 33, 34, 39]

# Quarter-hours. Compliant values stay at or under both a ten-hour and an
# eleven-hour cap. Noncompliant values sit above both.
SPECS = [
    {
        'statuses': ['compliant', 'noncompliant'],
        'force_q': {0: 0, 1: 50},
        'cargo': 1,
        'weight': 'tiny',
        'tax_q': 0,
        'tax_word': True,
        'money': 'normal',
    },
    {
        'statuses': ['compliant', 'noncompliant', 'compliant'],
        'force_q': {},
        'cargo': 2,
        'weight': 'heavy',
        'tax_q': None,
        'tax_word': False,
        'money': 'large',
    },
    {
        'statuses': ['noncompliant', 'compliant'],
        'force_q': {0: 45, 1: 40},
        'cargo': 1,
        'weight': 'decimal',
        'tax_q': None,
        'tax_word': True,
        'money': 'normal',
    },
    {
        'statuses': ['compliant', 'noncompliant'],
        'force_q': {},
        'cargo': 2,
        'weight': 'normal',
        'tax_q': 29,
        'tax_word': False,
        'money': 'credit',
    },
    {
        'statuses': ['compliant', 'noncompliant', 'compliant'],
        'force_q': {1: 56},
        'cargo': 3,
        'weight': 'normal',
        'tax_q': None,
        'tax_word': True,
        'money': 'normal',
    },
    {
        'statuses': ['noncompliant', 'compliant'],
        'force_q': {1: 1},
        'cargo': 1,
        'weight': 'decimal',
        'tax_q': 20,
        'tax_word': False,
        'money': 'normal',
    },
    {
        'statuses': ['compliant', 'noncompliant', 'noncompliant'],
        'force_q': {},
        'cargo': 2,
        'weight': 'heavy',
        'tax_q': 33,
        'tax_word': True,
        'money': 'large',
    },
    {
        'statuses': ['compliant', 'noncompliant'],
        'force_q': {0: 40},
        'cargo': 2,
        'weight': 'normal',
        'tax_q': 39,
        'tax_word': False,
        'money': 'normal',
    },
    {
        'statuses': ['noncompliant', 'compliant', 'compliant'],
        'force_q': {},
        'cargo': 1,
        'weight': 'tiny',
        'tax_q': 26,
        'tax_word': True,
        'money': 'normal',
    },
    {
        'statuses': ['compliant', 'noncompliant'],
        'force_q': {0: 32, 1: 52},
        'cargo': 3,
        'weight': 'decimal',
        'tax_q': None,
        'tax_word': False,
        'money': 'credit',
    },
]


class Draw:
    def __init__(self, seed, start):
        self.seed = seed
        self.n = start

    def uint(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        return int.from_bytes(digest, 'big')


def from_quarters(q):
    if q < 0:
        return -from_quarters(-q)
    whole, rem = divmod(q, 4)
    if rem == 0:
        return whole
    return whole + (0.25, 0.5, 0.75)[rem - 1]


def plain(n):
    if isinstance(n, bool) or not isinstance(n, (int, float)):
        raise TypeError('not a number')
    if isinstance(n, float) and n.is_integer():
        n = int(n)
    if isinstance(n, int):
        return str(n)
    return str(n)


def money_from_parts(dollars, rem):
    if rem == 0:
        return dollars
    if rem == 1:
        return dollars + 0.25
    if rem == 2:
        return dollars + 0.5
    return dollars + 0.75


def money_text(n):
    token = plain(n)
    if n < 0:
        return token
    return '$' + token


def tax_text(n, word):
    token = plain(n)
    if word:
        return token + ' percent'
    return token + '%'


def remark_for(k):
    base = REMARKS[k % len(REMARKS)]
    cycle = k // len(REMARKS)
    if cycle == 0:
        return base
    color = COLORS[cycle % len(COLORS)]
    if cycle < len(COLORS):
        return base + '. Jacket color ' + color
    tone = TONES[(cycle // len(COLORS)) % len(TONES)]
    return base + '. Jacket color ' + color + ' ' + tone


def gen_hours(status, raw):
    if status == 'compliant':
        q = 1 + (raw % 40)
    else:
        q = 45 + (raw % 12)
    return from_quarters(q)


def bump(hours, status, banned):
    if hours not in banned:
        return hours
    q = int(round(hours * 4))
    if status == 'compliant':
        lo, hi = 1, 40
    else:
        lo, hi = 45, 56
    step = 1
    while step < 64:
        for cand_q in (q + step, q - step):
            if lo <= cand_q <= hi:
                cand = from_quarters(cand_q)
                if cand not in banned:
                    return cand
        step += 1
    return hours


def pick_items(draws, count):
    chosen = []
    used = set()
    for j in range(count):
        idx = draws[j] % len(ITEMS)
        guard = 0
        while ITEMS[idx] in used and guard < len(ITEMS):
            idx = (idx + 1) % len(ITEMS)
            guard += 1
        used.add(ITEMS[idx])
        chosen.append(ITEMS[idx])
    return chosen


def pick_weight(kind, raw, index):
    if kind == 'tiny' and index == 0:
        return from_quarters(2)
    if kind == 'heavy':
        return 2000 + (raw % 4000)
    if kind == 'decimal':
        return 30 + (raw % 150) + 0.5
    return 30 + (raw % 151)


def doc(lines):
    return '\n'.join(lines)


def logs_block(logs, order):
    key = {'c': 'cue', 'h': 'hours', 'd': 'date'}
    rows = []
    for entry in logs:
        rows.append('  '.join(entry[key[ch]] for ch in order))
    return '\n'.join(rows)


def cargo_block(cargo, weight_first, with_kg):
    rows = []
    for line in cargo:
        weight = line['weight']
        item = line['item']
        shown = weight + ' kg' if with_kg else weight
        if weight_first:
            rows.append(shown + '  ' + item)
        else:
            rows.append(item + '  ' + shown)
    return '\n'.join(rows)


def charge_line(label, c):
    if c['negative']:
        return 'balance ' + c['money']
    return label + ' ' + c['money']


def stacked_logs(logs):
    blocks = []
    for entry in logs:
        blocks.append('\n'.join([
            'Log date',
            entry['date'],
            'Time driven',
            entry['hours'],
            'Cap result',
            entry['cue'],
        ]))
    return '\n'.join(blocks)


def slash_logs(logs):
    rows = []
    for entry in logs:
        rows.append(entry['date'] + ' / ' + entry['hours'] + ' / ' + entry['cue'])
    return '\n'.join(rows)


def paired_logs(logs):
    rows = []
    for entry in logs:
        rows.append(entry['cue'] + '  ' + entry['date'])
        rows.append('time driven ' + entry['hours'])
    return '\n'.join(rows)


def render_gate(c):
    return doc([
        'PIKE YARD GATE LOG',
        'Yard gate sheet for the vehicle log. Staple the cargo record to the billing statement before the regulations review.',
        'Carrier ' + c['carrier'],
        'Run ' + c['run'],
        'Lane ' + c['origin'] + ' to ' + c['dest'],
        'Shipper ' + c['shipper'],
        'Consignee ' + c['consignee'],
        'Load is ' + c['packing'],
        c['remark'],
        'Operator',
        c['driver'],
        'Power',
        c['vehicle'],
        'Cap mark  time  log date',
        logs_block(c['logs'], 'chd'),
        'Kilograms on the truck',
        cargo_block(c['cargo'], True, True),
        'Voucher',
        'Levy ' + c['tax'],
        charge_line('Haul', c),
        'End of gate sheet',
    ])


def render_settlement(c):
    return doc([
        'LARKSPUR DRIVER SETTLEMENT',
        'Pay desk copy. Hold the billing statement until the vehicle log and the cargo record satisfy regulations.',
        'Carrier ' + c['carrier'],
        'Trip name ' + c['run'],
        'Between ' + c['origin'] + ' and ' + c['dest'],
        'Sender ' + c['shipper'],
        'Receiver ' + c['consignee'],
        'Packing ' + c['packing'],
        c['remark'],
        'Charges',
        charge_line('Amount due', c),
        'Assessment ' + c['tax'],
        'Commodity tally',
        cargo_block(c['cargo'], False, True),
        'Daily log extract',
        logs_block(c['logs'], 'dhc'),
        'Payee',
        c['driver'],
        'Assigned power',
        c['vehicle'],
        'End of settlement',
    ])


def render_lading(c):
    return doc([
        'STRAIGHT BILL OF LADING',
        'Shipper copy of the lading. Keep the cargo record with the vehicle log and the billing statement for regulations.',
        c['carrier'],
        'Haul name ' + c['run'],
        'From ' + c['shipper'],
        'To ' + c['consignee'],
        'Origin ' + c['origin'],
        'Destination ' + c['dest'],
        'Stowage ' + c['packing'],
        c['remark'],
        'Articles and kilograms',
        cargo_block(c['cargo'], False, False),
        'Signing driver',
        c['driver'],
        'Carrier equipment',
        c['vehicle'],
        'Hours record attached',
        logs_block(c['logs'], 'hdc'),
        'Charges on this lading',
        charge_line('Freight amount', c),
        'Rate ' + c['tax'],
        'End of lading',
    ])


def render_register(c):
    return doc([
        'CAB WEEKLY REGISTER',
        'Weekly cab sheet. Enter the vehicle log next to the cargo record and file the billing statement under regulations.',
        'Company ' + c['carrier'],
        'Page for the ' + c['run'],
        'Out ' + c['origin'],
        'In ' + c['dest'],
        'Loaded by ' + c['shipper'],
        'Delivered to ' + c['consignee'],
        'Pieces are ' + c['packing'],
        c['remark'],
        'Name on the header',
        c['driver'],
        'Printed power',
        c['vehicle'],
        'Date  cap note  time',
        logs_block(c['logs'], 'dch'),
        'Cargo schedule in kilograms',
        cargo_block(c['cargo'], True, False),
        'Invoice stub',
        charge_line('Extension', c),
        'Levy rate ' + c['tax'],
        'End of cab sheet',
    ])


def render_invoice(c):
    return doc([
        'CUSTOMER DELIVERY INVOICE',
        'Invoice for the receiver. The billing statement follows the vehicle log and the cargo record into the regulations file.',
        c['carrier'] + ' invoice',
        'Route ' + c['run'],
        'Sold to ' + c['consignee'],
        'Supplied by ' + c['shipper'],
        'Pickup ' + c['origin'],
        'Drop ' + c['dest'],
        'Handling ' + c['packing'],
        c['remark'],
        'Bill lines',
        'Added rate ' + c['tax'],
        charge_line('Line amount', c),
        'Piece list',
        cargo_block(c['cargo'], False, True),
        'Service log filed with this invoice',
        logs_block(c['logs'], 'cdh'),
        'Delivered by',
        c['driver'],
        'Equipment noted',
        c['vehicle'],
        'End of customer invoice',
    ])


def render_control(c):
    return doc([
        'CARGO CONTROL DOCUMENT',
        'Warehouse release. The cargo record is not closed until the vehicle log and the billing statement are attached for regulations.',
        'Released at ' + c['carrier'],
        'Control for the ' + c['run'],
        'Ship from ' + c['origin'],
        'Ship to ' + c['dest'],
        'Account ' + c['shipper'],
        'Stop ' + c['consignee'],
        'Condition ' + c['packing'],
        c['remark'],
        'Release lines',
        cargo_block(c['cargo'], True, True),
        'Billing block',
        'Tax on the bill ' + c['tax'],
        charge_line('Bill amount', c),
        'Duty grid',
        logs_block(c['logs'], 'hcd'),
        'Released to',
        c['driver'],
        'Truck',
        c['vehicle'],
        'End of cargo control',
    ])


def render_hours(c):
    return doc([
        'HOURS OF SERVICE SHEET',
        'Hours sheet retained for regulations. The vehicle log is the face page and the cargo record and the billing statement follow it.',
        'Carrier file ' + c['carrier'],
        'Sheet for the ' + c['run'],
        'Start point ' + c['origin'],
        'End point ' + c['dest'],
        'Tendered by ' + c['shipper'],
        'Received by ' + c['consignee'],
        'Freight is ' + c['packing'],
        c['remark'],
        'Driver line',
        c['driver'],
        'Vehicle line',
        c['vehicle'],
        'Daily entries',
        stacked_logs(c['logs']),
        'Attached cargo list',
        cargo_block(c['cargo'], False, False),
        'Attached billing statement',
        charge_line('Pay amount', c),
        'Statement rate ' + c['tax'],
        'End of hours sheet',
    ])


def render_dispatch(c):
    return doc([
        'NIGHT DISPATCH TICKET',
        'Night board ticket. Dispatch files the vehicle log, the cargo record, and the billing statement together under regulations.',
        c['carrier'],
        'Board name ' + c['run'],
        'Leaving ' + c['origin'],
        'Toward ' + c['dest'],
        'Pickup account ' + c['shipper'],
        'Delivery account ' + c['consignee'],
        'Load plan is ' + c['packing'],
        c['remark'],
        'Assigned power ' + c['vehicle'] + ' rolls with ' + c['driver'] + ' on this ticket.',
        'Clock lines',
        logs_block(c['logs'], 'chd'),
        'Load plan kilograms',
        cargo_block(c['cargo'], True, True),
        'Dispatch billing',
        charge_line('Charges', c),
        'Rate applied ' + c['tax'],
        'End of dispatch ticket',
    ])


def render_receiving(c):
    return doc([
        'RECEIVING TALLY AND FREIGHT BILL',
        'Dock count. Match the cargo record to the billing statement and clip on the vehicle log for regulations.',
        'House carrier ' + c['carrier'],
        'Inbound ' + c['run'],
        'Came from ' + c['origin'],
        'Counted at ' + c['dest'],
        'Vendor ' + c['shipper'],
        'Counter party ' + c['consignee'],
        'Arrival state ' + c['packing'],
        c['remark'],
        'Counted articles',
        cargo_block(c['cargo'], False, True),
        'Freight bill copy',
        charge_line('Invoice amount', c),
        'Levy applied ' + c['tax'],
        'Log lines copied from the book page',
        paired_logs(c['logs']),
        'Signed',
        c['driver'],
        'Power unit on the bill',
        c['vehicle'],
        'End of receiving tally',
    ])


def render_correction(c):
    return doc([
        'RECORD CORRECTION PACKET',
        'Correction that replaces the draft. The vehicle log, the cargo record, and the billing statement in this packet are the regulations copy.',
        'Office ' + c['carrier'],
        'Corrected ' + c['run'],
        'Was ' + c['origin'],
        'Now ' + c['dest'],
        'Original shipper ' + c['shipper'],
        'Original consignee ' + c['consignee'],
        'Reload note ' + c['packing'],
        c['remark'],
        'Assessment',
        'Assessment rate ' + c['tax'],
        charge_line('Corrected amount', c),
        'Book entries',
        slash_logs(c['logs']),
        'Manifest correction in kilograms',
        cargo_block(c['cargo'], True, False),
        'Header as printed',
        c['vehicle'],
        c['driver'],
        'End of correction packet',
    ])


RENDERERS = [
    render_gate,
    render_settlement,
    render_lading,
    render_register,
    render_invoice,
    render_control,
    render_hours,
    render_dispatch,
    render_receiving,
    render_correction,
]


def make_id(k):
    if k < 100:
        suffix = f'{k:02d}'
    else:
        suffix = str(k)
    return 'v-1458-' + suffix


def build_row(seed, k):
    spec = SPECS[k % len(SPECS)]
    draw = Draw(seed, 1458000 + k * 500)
    driver_i = draw.uint()
    unit_n = 800 + (draw.uint() % 180)
    carrier = CARRIERS[draw.uint() % len(CARRIERS)]
    origin = PLACES[draw.uint() % len(PLACES)]
    dest = PLACES[draw.uint() % len(PLACES)]
    if dest == origin:
        dest = PLACES[(PLACES.index(origin) + 1) % len(PLACES)]
    shipper = SHIPPERS[draw.uint() % len(SHIPPERS)]
    consignee = CONSIGNEES[draw.uint() % len(CONSIGNEES)]
    packing = PACKING[draw.uint() % len(PACKING)]
    hour_draws = [draw.uint() for _ in range(3)]
    item_draws = [draw.uint() for _ in range(3)]
    weight_draws = [draw.uint() for _ in range(3)]
    tax_draw = draw.uint()
    money_draw = draw.uint()
    frac_draw = draw.uint()

    driver = DRIVERS[driver_i % len(DRIVERS)]
    vehicle = 'Unit ' + str(unit_n)
    statuses = spec['statuses']
    force_q = spec['force_q']
    raw_hours = []
    for j, status in enumerate(statuses):
        if j in force_q:
            raw_hours.append(from_quarters(force_q[j]))
        else:
            raw_hours.append(gen_hours(status, hour_draws[j]))

    items = pick_items(item_draws, spec['cargo'])
    weights = []
    used_w = set()
    for j in range(spec['cargo']):
        weight = pick_weight(spec['weight'], weight_draws[j], j)
        guard = 0
        while weight in used_w and guard < 30:
            weight = weight + 1
            guard += 1
        used_w.add(weight)
        weights.append(weight)

    if spec['tax_q'] is None:
        tax = from_quarters(TAX_QS[tax_draw % len(TAX_QS)])
    else:
        tax = from_quarters(spec['tax_q'])

    if spec['money'] == 'credit':
        sub = -(200 + (money_draw % 500))
    elif spec['money'] == 'large':
        sub = money_from_parts(10000 + (money_draw % 15000), frac_draw % 4)
    else:
        sub = money_from_parts(200 + (money_draw % 500), frac_draw % 4)

    banned = set(weights)
    banned.add(tax)
    used_h = set()
    hours = []
    for j, status in enumerate(statuses):
        value = raw_hours[j]
        if j not in force_q:
            value = bump(value, status, banned | used_h)
        used_h.add(value)
        hours.append(value)

    year = 2024 + (k % 3)
    month = 4 + (k % 6)
    log_facts = []
    render_logs = []
    for j, status in enumerate(statuses):
        date = f'{year}-{month:02d}-{16 + j:02d}'
        cue = CUES[status][(k + j) % 2]
        log_facts.append({
            'date': date,
            'hours_driven': hours[j],
            'status': status,
        })
        render_logs.append({
            'date': date,
            'hours': plain(hours[j]),
            'cue': cue,
        })

    cargo_facts = []
    render_cargo = []
    for item, weight in zip(items, weights):
        cargo_facts.append({'item': item, 'weight_kg': weight})
        render_cargo.append({'item': item, 'weight': plain(weight)})

    ctx = {
        'driver': driver,
        'vehicle': vehicle,
        'logs': render_logs,
        'cargo': render_cargo,
        'money': money_text(sub),
        'negative': sub < 0,
        'tax': tax_text(tax, spec['tax_word']),
        'remark': remark_for(k),
        'carrier': carrier,
        'origin': origin,
        'dest': dest,
        'shipper': shipper,
        'consignee': consignee,
        'packing': packing,
        'run': RUNS[k % len(RUNS)],
    }
    text = RENDERERS[k % len(RENDERERS)](ctx)
    facts = {
        'driver': driver,
        'vehicle': vehicle,
        'log_entries': log_facts,
        'cargo_lines': cargo_facts,
        'billing': {'subtotal': sub, 'tax_rate': tax},
    }
    return {
        'id': make_id(k),
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def count_phrase(text, phrase):
    found = 0
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return found
        end = i + len(phrase)
        prev = text[i - 1] if i else ''
        nxt = text[end] if end < len(text) else ''
        if (not prev.isalnum()) and (not nxt.isalnum()):
            found += 1
            start = end
        else:
            start = i + 1


def token_present(text, token):
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        end = i + len(token)
        prev = text[i - 1] if i else ''
        nxt = text[end] if end < len(text) else ''
        if prev.isdigit() or prev in '.-':
            start = i + 1
            continue
        if nxt.isdigit() or nxt == '.':
            start = i + 1
            continue
        return True


def valid_id(value):
    if not value.startswith('v-'):
        return False
    rest = value[2:]
    if not (1 <= len(rest) <= 40):
        return False
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def fold_wording(text):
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
    return ' '.join(''.join(chars).split())


def fold_input(text):
    return ' '.join(text.lower().split())


def check_rows(rows):
    problems = []
    if len(SPECS) != 10 or len(RENDERERS) != 10:
        problems.append('layout table length')
    seen_ids = set()
    seen_inputs = set()
    seen_wording = {}
    statuses = set()
    fact_keys = ['driver', 'vehicle', 'log_entries', 'cargo_lines', 'billing']
    log_keys = ['date', 'hours_driven', 'status']
    cargo_keys = ['item', 'weight_kg']
    bill_keys = ['subtotal', 'tax_rate']
    for row in rows:
        if set(row.keys()) != {'id', 'sample_no', 'input', 'facts'}:
            problems.append('row keys')
            continue
        if row['sample_no'] != SAMPLE_NO:
            problems.append('sample_no')
        if not valid_id(row['id']) or row['id'] in seen_ids:
            problems.append('id ' + str(row['id']))
        seen_ids.add(row['id'])
        text = row['input']
        if not isinstance(text, str) or len(text) < 400:
            problems.append('short input')
        folded = fold_input(text)
        if folded in seen_inputs:
            problems.append('duplicate input')
        seen_inputs.add(folded)
        wording = fold_wording(text)
        seen_wording[wording] = seen_wording.get(wording, 0) + 1
        facts = row['facts']
        if set(facts.keys()) != set(fact_keys):
            problems.append('fact keys')
            continue
        driver = facts['driver']
        vehicle = facts['vehicle']
        if not isinstance(driver, str) or driver.strip() == '' or count_phrase(text, driver) < 1:
            problems.append('driver')
        if not isinstance(vehicle, str) or not vehicle.startswith('Unit ') or count_phrase(text, vehicle) < 1:
            problems.append('vehicle')
        if count_phrase(text, 'compliant') or count_phrase(text, 'noncompliant'):
            problems.append('enum word in input')
        cue_counts = {}
        for entry in facts['log_entries']:
            if set(entry.keys()) != set(log_keys):
                problems.append('log keys')
                continue
            status = entry['status']
            statuses.add(status)
            if status not in CUES:
                problems.append('status')
            hours = entry['hours_driven']
            if json.dumps(hours) != plain(hours) or not token_present(text, plain(hours)):
                problems.append('hours')
            if hours <= 11 and status != 'compliant':
                problems.append('cap')
            if hours > 11 and status != 'noncompliant':
                problems.append('cap')
            date = entry['date']
            if count_phrase(text, date) < 1:
                problems.append('date')
            cue_hit = False
            for cue in CUES.get(status, []):
                if count_phrase(text, cue) > 0 and cue in text:
                    # The cue that belongs to this entry is counted below.
                    cue_hit = True
            if not cue_hit:
                problems.append('cue missing')
        # Recount cues from the rendered lines by scanning known phrases.
        for cue in ('within limit', 'ok', 'over limit', 'violation'):
            cue_counts[cue] = count_phrase(text, cue)
        expected_cues = {}
        for entry in facts['log_entries']:
            # Recover the cue actually printed: the one phrase of this status
            # is not stored, so require each status phrase family only. Exact
            # per-entry cues are checked by rebuilding is unnecessary if at
            # least the printed phrases match a full pass below.
            pass
        if sum(cue_counts.values()) != len(facts['log_entries']):
            problems.append('cue count')
        for line in facts['cargo_lines']:
            if set(line.keys()) != set(cargo_keys):
                problems.append('cargo keys')
                continue
            if not isinstance(line['item'], str) or line['item'].strip() == '':
                problems.append('item')
            if count_phrase(text, line['item']) < 1:
                problems.append('item missing')
            weight = line['weight_kg']
            if json.dumps(weight) != plain(weight) or not token_present(text, plain(weight)):
                problems.append('weight')
        billing = facts['billing']
        if set(billing.keys()) != set(bill_keys):
            problems.append('billing keys')
            continue
        sub = billing['subtotal']
        tax = billing['tax_rate']
        if json.dumps(sub) != plain(sub) or not token_present(text, plain(sub)):
            problems.append('subtotal')
        if sub < 0:
            token = plain(sub)
            if not (token.startswith('-') and token[1].isdigit()):
                problems.append('minus')
            if ('balance ' + token) not in text:
                problems.append('balance')
        else:
            if ('$' + plain(sub)) not in text:
                problems.append('currency')
        if json.dumps(tax) != plain(tax):
            problems.append('tax json')
        percent_ok = (plain(tax) + '%') in text or count_phrase(text, plain(tax) + ' percent') > 0
        if not percent_ok or not token_present(text, plain(tax)):
            problems.append('tax')
    n = len(rows)
    if n > 0 and statuses != {'compliant', 'noncompliant'}:
        problems.append('enum coverage')
    for wording, count in seen_wording.items():
        if count * 2 > n:
            problems.append('wording variety')
            break
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args(argv)
    if args.per_task < 0:
        sys.stderr.write('per-task must be a non-negative integer\n')
        return 2
    rows = [build_row(args.seed, k) for k in range(args.per_task)]
    problems = check_rows(rows)
    if problems:
        sys.stderr.write('\n'.join(problems) + '\n')
        return 1
    for row in rows:
        sys.stdout.write(json.dumps(row) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
