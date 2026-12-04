import argparse
import hashlib
import json

NL = chr(10)

PREFIXES = ('LOG', 'CGO', 'AWB', 'BKG', 'MSC', 'HLCU', 'FILE', 'REF', 'CNS', 'WARE')
FIRMS = (
    'Hartwell Gauge Co', 'Pellham Fastener Works', 'Calder Foundry', 'Northglass Optics',
    'Redoak Timber Goods', 'Sable Marine Parts', 'Vesper Textile Mill', 'Ironwood Valve Works',
    'Lumen Circuit Boards', 'Bracken Paper Co', 'Holt Emery Tools', 'Mirepoix Supply',
    'Kestrel Pump Co', 'Brightlane Ceramics', 'Dunlin Rope and Twine', 'Quarry Street Tile',
)
BROKERS = (
    'Pellham Brokerage', 'Northwharf Entry Services', 'Cedar Bond Filers', 'Lantern Customs Desk',
    'Harrow Entry Room', 'Siltline Filings', 'Brightlane Entry Desk', 'Quarry Bond Office',
)
PORTS = (
    'Baltimore', 'Charleston', 'Miami', 'Tacoma', 'Mobile',
    'Philadelphia', 'Boston', 'New Orleans', 'Jacksonville', 'Portland',
)
VESSELS = (
    'NORDIC BIRCH', 'CEDAR WAKE', 'HARBOR LARK', 'QUIET SHOAL', 'AMBER TIDE',
    'PLOVER KEY', 'SILT RUNNER', 'GLASS FERRY', 'WOOL CURRENT', 'TILE BARGE',
)
MONTHS = (
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
)
ORIGINS = (
    'Japan', 'Italy', 'Poland', 'Spain', 'Romania', 'Finland',
    'Chile', 'Morocco', 'Peru', 'Austria', 'Greece', 'Hungary',
)
UNITS = ('pieces', 'sheets', 'rolls', 'sacks', 'lengths', 'pairs', 'boxes', 'coils')
GOODS = (
    ('brass gate valves', '8481.80.3015'),
    ('oak veneer sheets', '4408.90.0120'),
    ('ceramic standoff insulators', '8546.20.0091'),
    ('wool camp blankets', '6301.90.0018'),
    ('bronze pump impellers', '8413.91.9082'),
    ('copper busbar sticks', '7407.10.1510'),
    ('linen glass towels', '6302.91.0048'),
    ('rubber conveyor belts', '4010.12.9055'),
    ('aluminum window frames', '7610.10.0026'),
    ('paper lab notebooks', '4820.10.2044'),
    ('welded steel chain', '7315.82.1010'),
    ('cotton canvas rolls', '5208.19.2026'),
    ('porcelain floor tiles', '6907.21.1018'),
    ('hydraulic hose lengths', '4009.21.0030'),
    ('stainless pipe couplings', '7307.29.0094'),
    ('plastic bottle caps', '3923.50.0010'),
    ('leather waist belts', '4203.30.0030'),
    ('frozen blueberry sacks', '0811.90.2240'),
    ('graphite seal rings', '6815.10.0110'),
    ('zinc door hinges', '8302.10.3060'),
)
RATES = (
    '3', '4', '6', '7', '9', '11', '12', '13', '14', '17', '18', '19',
    '21', '22', '23', '24', '26', '27', '28', '29', '31', '33', '35', '37',
)
PATTERNS = (
    ((False, False), (False, False), (False, False)),
    ((False, False),),
    ((False, True), (True, False), (False, False), (False, False)),
    ((False, False), (False, False)),
    ((False, False), (False, False), (False, False), (False, False), (False, True)),
    ((False, False), (True, False), (False, False)),
    ((True, False), (False, False)),
    ((False, False), (False, False), (False, False), (False, False)),
    ((False, True), (False, False)),
    ((False, False), (True, False), (False, False)),
)
TITLES = (
    'ENTRY SUMMARY DRAFT',
    'FORWARDER ARRIVAL NOTE',
    'DOCK RECEIPT',
    'PURCHASE REGISTER',
    'AIR WAYBILL PACKET',
    'TERMINAL RELEASE LOG',
    'COMPLIANCE EXHIBIT',
    'DISBURSEMENT REQUEST',
    'SECURITY FILING PACK',
    'FILER WORKBOOK',
)
CLOSINGS = (
    'Calculate the duty payment and the tariff payment owed on this shipment.',
    'Work the duty owed and the tariff owed for the shipment before filing.',
    'The duty payment and the tariff payment on the shipment are still open.',
    'Please calculate duty and tariff payments owed against the shipment.',
    'Assessment still open for the duty payment and the tariff payment on the shipment.',
    'Cargo is released, while the duty and the tariff owed on the shipment are not.',
    'Counsel asks for the duty and the tariff owed on the shipment.',
    'No disbursement until the duty and tariff payments owed on the shipment are calculated.',
    'The filing is separate from the duty and tariff payments owed on the shipment.',
    'The workbook lists the lines so the duty and tariff payments owed on the shipment can be calculated.',
)
TALLY_T = (
    'Filed articles on shipment ',
    'Arrival merchandise on shipment ',
    'Receipt lines on shipment ',
    'Register lines on shipment ',
    'Air cargo on shipment ',
    'Released cargo on shipment ',
    'Exhibit lines on shipment ',
    'Ledger lines on shipment ',
    'Filing lines on shipment ',
    'Workbook lines on shipment ',
)
RATE_T = (
    'Duty and tariff percents on shipment ',
    'MFN and extra percents on shipment ',
    'Binding percents on shipment ',
    'Scheduled percents on shipment ',
    'Airbill percents on shipment ',
    'Terminal percents on shipment ',
    'Exhibit percents on shipment ',
    'Request percents on shipment ',
    'Listed percents on shipment ',
    'Sheet percents on shipment ',
)
DECOY_T = (
    'Not on shipment ',
    'Excluded from shipment ',
    'Absent from shipment ',
    'Outside shipment ',
    'Not loaded on shipment ',
    'Not released with shipment ',
    'Not in the exhibit for shipment ',
    'Not in the ledger for shipment ',
    'Not in the filing for shipment ',
    'Not in the workbook for shipment ',
)
LABELS = (
    {'qty': 'pack count', 'extension': 'seller figure', 'entered': 'entered customs figure', 'hts': 'heading', 'base': 'duty percent', 'add': 'tariff percent'},
    {'qty': 'unit count', 'extension': 'commercial figure', 'entered': 'cbp customs figure', 'hts': 'schedule code', 'base': 'mfn duty percent', 'add': 'extra tariff percent'},
    {'qty': 'piece count', 'extension': 'vendor figure', 'entered': 'merchandise customs figure', 'hts': 'binding code', 'base': 'ordinary duty percent', 'add': 'chapter tariff percent'},
    {'qty': 'order count', 'extension': 'purchase figure', 'entered': 'reported customs figure', 'hts': 'register code', 'base': 'scheduled duty percent', 'add': 'imposed tariff percent'},
    {'qty': 'how many', 'extension': 'cargo figure', 'entered': 'filed customs figure', 'hts': 'airbill code', 'base': 'column duty percent', 'add': 'heading tariff percent'},
    {'qty': 'release count', 'extension': 'dock figure', 'entered': 'assessment customs figure', 'hts': 'dock code', 'base': 'port duty percent', 'add': 'supplemental tariff percent'},
    {'qty': 'exhibit count', 'extension': 'exhibit figure', 'entered': 'line customs figure', 'hts': 'exhibit code', 'base': 'primary duty percent', 'add': 'secondary tariff percent'},
    {'qty': 'request count', 'extension': 'ledger figure', 'entered': 'posted customs figure', 'hts': 'ledger code', 'base': 'listed duty percent', 'add': 'special tariff percent'},
    {'qty': 'filing count', 'extension': 'security figure', 'entered': 'worksheet customs figure', 'hts': 'filing code', 'base': 'recorded duty percent', 'add': 'recorded tariff percent'},
    {'qty': 'sheet count', 'extension': 'sheet figure', 'entered': 'entry customs figure', 'hts': 'sheet code', 'base': 'invoice duty percent', 'add': 'invoice tariff percent'},
)
TALLY_ORDERS = (
    ('qty', 'extension', 'entered', 'hts'),
    ('hts', 'entered', 'qty', 'extension'),
    ('extension', 'qty', 'hts', 'entered'),
    ('entered', 'hts', 'extension', 'qty'),
    ('qty', 'hts', 'entered', 'extension'),
    ('hts', 'extension', 'entered', 'qty'),
    ('entered', 'qty', 'hts', 'extension'),
    ('extension', 'entered', 'hts', 'qty'),
    ('qty', 'entered', 'extension', 'hts'),
    ('hts', 'qty', 'extension', 'entered'),
)
RATE_ORDERS = (
    ('base', 'add', 'hts'),
    ('add', 'hts', 'base'),
    ('hts', 'base', 'add'),
    ('add', 'base', 'hts'),
    ('base', 'hts', 'add'),
    ('hts', 'add', 'base'),
    ('base', 'add', 'hts'),
    ('add', 'base', 'hts'),
    ('hts', 'base', 'add'),
    ('add', 'hts', 'base'),
)
MODES = ('trd', 'rdt', 'drt', 'tdr', 'rtd', 'dtr', 'art', 'art2', 'art3', 'art4')


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def draw(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        return int.from_bytes(digest[:8], 'big')

    def below(self, limit):
        return self.draw() % limit

    def shuffle(self, items):
        items = list(items)
        i = len(items) - 1
        while i > 0:
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]
            i -= 1
        return items


def case_id(seed, index):
    n = index
    token = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:6]
    return 'v-t167-' + f'{index:02d}' + '-' + token


def money(n, style):
    body = f'{n:,}'
    if style == 0:
        return 'USD ' + body
    if style == 1:
        return '$' + body
    if style == 2:
        return body + ' USD'
    return body


def pct(shown, words):
    if words:
        return shown + ' percent'
    return shown + '%'


def claim(n, step, used):
    while n in used:
        n += step
    used.add(n)
    return n


def choose_entered(extension, higher, bag, used):
    delta = 30 + bag.below(40) * 10
    if higher:
        raw = extension + delta
    else:
        raw = extension - delta
        if raw < 200:
            raw = extension + delta
    n = raw - (raw % 10)
    if n < 200:
        n = 200
    return claim(n, 10, used)


def guide(labels):
    return (
        'Match ' + labels['hts'] + ' within an article. '
        + labels['entered'] + ' is the declared customs amount. '
        + labels['base'] + ' is the base duty. '
        + labels['add'] + ' is the additional tariff. '
        + 'Use only those on shipment rows. '
        + 'Leave out ' + labels['extension'] + ' and leave out every off shipment row.'
    )


def one_field(ln, key, labels, style, words, off):
    flag = 'off shipment' if off else 'on shipment'
    label = labels[key]
    if key == 'qty':
        payload = str(ln['qty']) + ' ' + ln['unit']
    elif key == 'extension':
        payload = money(ln['extension'], style)
    elif key == 'entered':
        payload = money(ln['entered'], style)
    elif key == 'hts':
        payload = ln['hts']
    elif key == 'base':
        payload = pct(ln['base_shown'], words)
    else:
        payload = pct(ln['add_shown'], words)
    return flag + ' ' + ln['desc'] + ' / ' + ln['origin'] + ' / ' + label + ' / ' + payload


def emit(lines, keys, labels, style, words, off):
    out = []
    for ln in lines:
        for key in keys:
            out.append(one_field(ln, key, labels, style, words, off))
    return out


def build_input(kind, d):
    labels = LABELS[kind]
    style = kind % 4
    words = kind in (2, 5, 8)
    head = [
        TITLES[kind],
        'Shipment ' + d['sid'],
        'Broker ' + d['broker'],
        'Importer ' + d['importer'],
        'Consignee ' + d['consignee'],
        'Unlading port ' + d['port'],
        'Vessel ' + d['vessel'],
        'Bill ' + d['bl'],
        'Invoice ' + d['invoice'],
        'Terms FOB',
        'Date ' + str(d['day']) + ' ' + d['month'] + ' ' + str(d['year']),
        'Cartons ' + str(d['cartons']),
        'Gross kilograms ' + str(d['kg']),
        'Ocean freight ' + money(d['freight'], style) + ' billed apart from merchandise',
        guide(labels),
        CLOSINGS[kind],
    ]
    t_title = TALLY_T[kind] + d['sid']
    r_title = RATE_T[kind] + d['sid']
    d_title = DECOY_T[kind] + d['sid'] + ' extra headings'
    tally = emit(d['lines'], TALLY_ORDERS[kind], labels, style, words, False)
    rates = emit(d['lines'], RATE_ORDERS[kind], labels, style, words, False)
    decoys = emit(d['decoys'], RATE_ORDERS[kind], labels, style, words, True)
    mode = MODES[kind]
    if mode == 'trd':
        body = [t_title] + tally + [r_title] + rates + [d_title] + decoys
    elif mode == 'rdt':
        body = [r_title] + rates + [d_title] + decoys + [t_title] + tally
    elif mode == 'drt':
        body = [d_title] + decoys + [r_title] + rates + [t_title] + tally
    elif mode == 'tdr':
        body = [t_title] + tally + [d_title] + decoys + [r_title] + rates
    elif mode == 'rtd':
        body = [r_title] + rates + [t_title] + tally + [d_title] + decoys
    elif mode == 'dtr':
        body = [d_title] + decoys + [t_title] + tally + [r_title] + rates
    elif mode == 'art':
        body = [t_title, r_title]
        keys = TALLY_ORDERS[kind] + RATE_ORDERS[kind]
        for ln in d['lines']:
            body.extend(emit([ln], keys, labels, style, words, False))
        body.append(d_title)
        body.extend(decoys)
    elif mode == 'art2':
        body = [d_title] + decoys + [r_title, t_title]
        keys = RATE_ORDERS[kind] + TALLY_ORDERS[kind]
        for ln in d['lines']:
            body.extend(emit([ln], keys, labels, style, words, False))
    elif mode == 'art3':
        body = [r_title]
        keys = ('hts', 'base', 'add', 'entered', 'qty', 'extension')
        for ln in d['lines']:
            body.extend(emit([ln], keys, labels, style, words, False))
        body.append(d_title)
        body.extend(decoys)
    else:
        body = [t_title]
        keys = ('qty', 'extension', 'hts', 'add', 'base', 'entered')
        for ln in d['lines']:
            body.extend(emit([ln], keys, labels, style, words, False))
        body.append(d_title)
        body.extend(decoys)
    return NL.join(head + body)


def take_rate(pool, zero):
    if zero:
        return '0', 0
    shown = pool.pop()
    return shown, int(shown)


def one_row(seed, index, bag):
    kind = index % 10
    pattern = PATTERNS[kind]
    importer = FIRMS[bag.below(len(FIRMS))]
    consignee = FIRMS[bag.below(len(FIRMS))]
    if consignee == importer:
        consignee = FIRMS[(FIRMS.index(importer) + 1) % len(FIRMS)]
    broker = BROKERS[bag.below(len(BROKERS))]
    port = PORTS[bag.below(len(PORTS))]
    vessel = VESSELS[bag.below(len(VESSELS))]
    month = MONTHS[bag.below(12)]
    day = 1 + bag.below(28)
    used = {2026, day}
    serial = claim(10000 + index * 700 + bag.below(600), 1, used)
    inv = claim(3000 + index * 90 + bag.below(70), 1, used)
    bln = claim(400000 + index * 4000 + bag.below(2000), 1, used)
    freight = claim(50 + bag.below(12) * 10, 10, used)
    kg = claim(120 + bag.below(80) * 5, 5, used)
    cartons = claim(2 + bag.below(20), 1, used)
    sid = PREFIXES[kind] + '-' + str(serial)
    goods = bag.shuffle(GOODS)
    origins = bag.shuffle(ORIGINS)
    rate_pool = bag.shuffle(RATES)
    higher = index % 2 == 0
    lines = []
    for i, flags in enumerate(pattern):
        desc, hts = goods[i]
        if kind == 4:
            qty = 40 + bag.below(80)
            price = 200 + bag.below(300)
        elif kind == 1:
            qty = 2 + bag.below(5)
            price = 50 + bag.below(40)
        else:
            qty = 6 + bag.below(30)
            price = 20 + bag.below(100)
        unit = UNITS[bag.below(len(UNITS))]
        extension = claim(qty * price, 10, used)
        entered = choose_entered(extension, higher, bag, used)
        b_shown, b_val = take_rate(rate_pool, flags[0])
        a_shown, a_val = take_rate(rate_pool, flags[1])
        lines.append({
            'desc': desc,
            'origin': origins[i],
            'hts': hts,
            'qty': qty,
            'unit': unit,
            'extension': extension,
            'entered': entered,
            'base_shown': b_shown,
            'base': b_val,
            'add_shown': a_shown,
            'add': a_val,
        })
    decoys = []
    j = 0
    while j < 2:
        desc, hts = goods[len(pattern) + j]
        b_shown, _b_val = take_rate(rate_pool, False)
        a_shown, _a_val = take_rate(rate_pool, False)
        decoys.append({
            'desc': desc,
            'origin': origins[len(pattern) + j],
            'hts': hts,
            'base_shown': b_shown,
            'add_shown': a_shown,
        })
        j += 1
    packet = {
        'sid': sid,
        'broker': broker,
        'importer': importer,
        'consignee': consignee,
        'port': port,
        'vessel': vessel,
        'bl': 'MBL' + str(bln),
        'invoice': 'CI-' + str(inv),
        'day': day,
        'month': month,
        'year': 2026,
        'cartons': cartons,
        'kg': kg,
        'freight': freight,
        'lines': lines,
        'decoys': decoys,
    }
    facts_lines = []
    for ln in lines:
        facts_lines.append({
            'declared_value': ln['entered'],
            'base_rate': ln['base'],
            'additional_rate': ln['add'],
        })
    return {
        'id': case_id(seed, index),
        'sample_no': 167,
        'input': build_input(kind, packet),
        'facts': {'shipment_id': sid, 'lines': facts_lines},
    }


def rows_for(seed, per_task):
    seed = str(seed)
    bag = Bag(seed)
    return [one_row(seed, i, bag) for i in range(per_task)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in rows_for(args.seed, args.per_task):
        print(json.dumps(row))


if __name__ == '__main__':
    main()
