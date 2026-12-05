import argparse
import hashlib
import json

NL = chr(10)

EQUIPMENT = [
    'Cedarline Walk Mower',
    'Northfork Chainsaw',
    'Millpond Garden Tiller',
    'Hayfield Riding Mower',
    'Brookside String Trimmer',
    'Snowcap Snow Blower',
    'Orchard Mist Sprayer',
    'Lantern Inverter Generator',
    'Creekbed Lawn Edger',
    'Stonepath Log Splitter',
    'Willow Trash Pump',
    'Dune Cart Motor',
]

REPAIRS = [
    'Replaced the carburetor and the fuel hose',
    'Sharpened the chain and reset the depth gauges',
    'Installed a new recoil starter',
    'Cleaned the carburetor bowl and reset the float',
    'Replaced the spark plug and the air filter',
    'Rebuilt the gearbox and packed it with grease',
    'Set the blade and greased the spindle',
    'Replaced the auger belt and both shear pins',
    'Sealed the crankcase and refilled the oil',
    'Replaced the primer bulb and the inline filter',
    'Gapped the ignition coil and fitted a flywheel key',
    'Installed a new trimmer spool and cut the line',
]

COMPLAINTS = [
    'Customer said it hunts at idle.',
    'Customer said it will not start when cold.',
    'Customer said the pull cord snaps back.',
    'Customer said it smokes then clears.',
    'Customer said the handles shake while cutting.',
    'Customer said it stalls in tall grass.',
    'Customer said it floods after storage.',
    'Customer said the starter rope feels loose.',
    'Customer said it surges under load.',
    'Customer said the wheels pull to one side.',
]

TECHS = [
    'Nora Hale',
    'Owen Briggs',
    'Mae Quinn',
    'Seth Palmer',
    'Ruth Adler',
    'Helen Cho',
    'Ida Brooks',
    'Paul Ng',
    'Carl Boyd',
    'Ellen Marsh',
    'June Holt',
    'Theo Pike',
]

CUSTOMERS = [
    'Mara Ellison',
    'Dean Porter',
    'Lois Grant',
    'Neil Abbott',
    'Cora Finch',
    'Hugh Dalton',
    'Pearl Okonkwo',
    'Samir Haddad',
    'Greta Holm',
    'Felix Navarro',
    'Willa Trent',
    'Oscar Blum',
]

PREFIXES = ['CB', 'FL', 'SP', 'AF', 'BL', 'RG', 'PN', 'SH', 'GR', 'KY', 'NV', 'HX', 'QT', 'YM']

MARKERS = [
    'evening close copy for the service desk',
    'Saturday jacket stack filed after the test run',
    'west county stops after the route',
    'winter warranty drawer at the back wall',
    'pickup window with the customer waiting',
    'foreman transcription from the shop recorder',
    'carbon copy left in the bench tray',
    'machines going back home on the truck',
    'parts cage reconciliation before lockup',
    'whiteboard photo taken at close',
    'spring tune queue held at the counter',
    'rental returns checked in this morning',
]

TAGS = [
    'amber', 'birch', 'cedar', 'dune', 'elm', 'fern', 'glen', 'heath',
    'iris', 'juniper', 'kelp', 'lark', 'moss', 'north', 'oak', 'pine',
    'quince', 'ridge', 'sage', 'thorn', 'umbel', 'vine', 'wheat', 'yarrow',
]

TITLES = [
    'PARTS CAGE SLIP stapled to a bench note',
    'PICKUP SHEET from the front counter',
    'WARRANTY DRAWER COPY',
    'FOREMAN RECORDER TRANSCRIPT',
    'MOBILE ROUTE SHEET for the west county stops',
    'SEASONAL TUNE PACKET',
    'BENCH CARD carbon copy',
    'CUSTOMER INVOICE attached to the job',
    'DELIVERY LOG for machines going home',
    'CLOSEOUT WHITEBOARD transcribed after the photo',
]

SHOPS = [
    'Millford Small Engine',
    'Lantern Lane Repair',
    'Hayward Outdoor Motors',
    'Brookside Power Equipment',
    'Stonepath Field Service',
    'Fairlot Mower Works',
    'Creekbed Small Engines',
    'Northfork Engine Desk',
    'Snowcap Outdoor Repair',
    'Orchard Lane Engines',
]

OPENERS = [
    'Slip copied at the cage window.',
    'Front counter typed this while the customer waited.',
    'Claim typed from pencil notes on the bench.',
    'uh the recorder picked up the following, with a truck idling outside.',
    'Sheet filled in the driveway at the stop.',
    'Packet started at the seasonal desk.',
    'Card written in pencil and then copied in ink.',
    'Office typed this from the bench card.',
    'Log written as the machine came off the truck.',
    'Photo of the board was typed up after close.',
]

SEPS = [
    'Next machine on the same slip',
    'Next jacket in the stack',
    'Next claim in the drawer',
    'Next note on the recorder',
    'Next stop on the route',
    'Next tune in the packet',
    'Next card on the bench',
    'Next line on the invoice',
    'Next drop on the log',
    'Next row on the board',
]

NONE = [
    'The cage sheet says no parts were used.',
    'Pickup note says no parts were used.',
    'Claim line says no parts were used.',
    'The tape says no parts were used.',
    'Route note says no parts were used.',
    'Tune sheet says no parts were used.',
    'The card says no parts were used.',
    'Invoice line says no parts were used.',
    'Delivery tag says no parts were used.',
    'The board says no parts were used.',
]

PARTS = [
    'Cage slip lists {pn} with {q} fitted to the machine.',
    'Counter released {pn} and the count fitted is {q}.',
    '{pn} came off the hook and {q} went onto the machine.',
    'Bin card {pn} shows {q} issued to the job.',
    'Drawer pull {pn} was used up in the amount of {q}.',
    'Bag tag {pn} carries a tally of {q}.',
    'Grease pencil line {pn} marks {q} consumed.',
    'Invoice line {pn} is marked used for {q}.',
    'Driver copied {pn} from the tag with {q} on the machine.',
    'Whiteboard shows {pn} beside a tally of {q}.',
]

EQUIP_FRAMES = [
    'Equipment on the stand is {eq}.',
    'The machine brought in is {eq}.',
    'Covered equipment is {eq}.',
    'Spoken machine is {eq}.',
    'Machine at the stop is {eq}.',
    'Booked machine is {eq}.',
    'Card names the machine as {eq}.',
    'Billed machine is {eq}.',
    'Machine on the truck is {eq}.',
    'Named machine is {eq}.',
]

REPAIR_FRAMES = [
    'Repair made: {rep}.',
    'The repair made reads {rep}.',
    'Work recorded as the repair made is {rep}.',
    'What he finished for the repair made is {rep}.',
    'Repair made on site is {rep}.',
    'Repair made during the tune is {rep}.',
    'Repair made on the card is {rep}.',
    'Repair made for the bill is {rep}.',
    'Repair made before delivery is {rep}.',
    'Repair made on the board is {rep}.',
]

TIME_FRAMES = [
    'The bench clock for this machine reads {m} minutes.',
    'Time spent closing this job was {m} minutes.',
    'The tech stayed on the stand for {m} minutes.',
    'Punch clock for the repair shows {m} minutes.',
    'Shop timer stopped at {m} minutes.',
    'Recorded time on the jacket is {m} minutes.',
    'Hands-on time before the test pull was {m} minutes.',
    'The service writer entered {m} minutes.',
    'Tag says the work took {m} minutes.',
    'Closeout stamp lists {m} minutes.',
]

WO_FRAMES = [
    'Jacket {wo} is clipped to the handle.',
    'The tag wired to the pull start reads {wo}.',
    'Warranty file is opened under {wo}.',
    'Recorder caught the jacket as {wo}.',
    'Route stop is written as {wo}.',
    'Tune packet cover shows {wo}.',
    'Carbon copy is stamped {wo}.',
    'Invoice references jacket {wo}.',
    'Delivery line cites {wo}.',
    'Whiteboard row starts with {wo}.',
]

WHO_FRAMES = [
    'Customer on the jacket is {name}.',
    'Pickup name on the sheet is {name}.',
    'Claimant shown is {name}.',
    'Voice on the tape belongs to {name}.',
    'Stop contact is {name}.',
    'Tune was booked by {name}.',
    'Card is made out to {name}.',
    'Bill-to line shows {name}.',
    'Deliver to {name}.',
    'Board lists the owner as {name}.',
]

LAYOUTS = [
    ['who', 'wo', 'complaint', 'parts', 'equip', 'repair', 'time', 'meter'],
    ['who', 'wo', 'equip', 'complaint', 'repair', 'time', 'parts', 'meter'],
    ['who', 'wo', 'repair', 'time', 'parts', 'equip', 'complaint', 'meter'],
    ['who', 'wo', 'time', 'equip', 'parts', 'repair', 'meter', 'complaint'],
    ['who', 'wo', 'repair', 'parts', 'equip', 'time', 'meter', 'complaint'],
    ['who', 'wo', 'parts', 'time', 'repair', 'equip', 'complaint', 'meter'],
    ['who', 'wo', 'equip', 'parts', 'time', 'repair', 'meter', 'complaint'],
    ['who', 'wo', 'repair', 'equip', 'parts', 'time', 'complaint', 'meter'],
    ['who', 'wo', 'complaint', 'equip', 'time', 'parts', 'meter', 'repair'],
    ['who', 'wo', 'time', 'repair', 'parts', 'complaint', 'equip', 'meter'],
]

LABOR = list(range(15, 241, 3))

BANNED = (
    'unit(s)',
    'qty:',
    'quantity',
    'labor duration',
    'work order ticket',
    'was serviced under',
    'order no:',
    'parts requisition',
    'repair description',
    'part number:',
    'labor minutes',
    'equipment id',
)


def seed_digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def marker_for(n):
    return MARKERS[n % len(MARKERS)] + ', ' + TAGS[n % len(TAGS)] + ' slip ' + TAGS[(n // len(TAGS)) % len(TAGS)]


def make_draw(blob):
    def draw(salt):
        return hashlib.sha256(blob + b'|' + salt.encode()).digest()
    return draw


def pick(draw, seq, used, salt):
    span = len(seq)
    for bump in range(span):
        item = seq[draw(salt + '-' + str(bump))[0] % span]
        if item not in used:
            used.append(item)
            return item
    for item in seq:
        if item not in used:
            used.append(item)
            return item
    raise SystemExit(1)


def pick_num(draw, used, salt):
    for bump in range(80):
        raw = draw(salt + '-' + str(bump))
        num = 2500 + (int.from_bytes(raw[:2], 'big') % 7000)
        if num not in used:
            used.append(num)
            return num, raw
    raise SystemExit(1)


def parts_text(parts, style):
    if not parts:
        return NONE[style]
    bits = []
    for part in parts:
        bits.append(PARTS[style].format(pn=part['part_number'], q=part['quantity']))
    return ' '.join(bits)


def render_order(order, style):
    chunks = {
        'who': WHO_FRAMES[style].format(name=order['customer']),
        'complaint': order['complaint'],
        'parts': parts_text(order['parts'], style),
        'equip': EQUIP_FRAMES[style].format(eq=order['equipment']),
        'repair': REPAIR_FRAMES[style].format(rep=order['repair']),
        'time': TIME_FRAMES[style].format(m=order['labor_minutes']),
        'wo': WO_FRAMES[style].format(wo=order['work_order']),
        'meter': 'Arrival hour meter showed ' + str(order['meter']) + '. The hour meter is not time spent.',
    }
    sep = NL if style % 2 == 0 else ' '
    return sep.join(chunks[key] for key in LAYOUTS[style])


def document(style, marker, tech, orders):
    lines = [
        TITLES[style],
        'Shop: ' + SHOPS[style],
        'Tech: ' + tech,
        'Filing note: ' + marker,
        '',
        OPENERS[style],
        '',
    ]
    for index, order in enumerate(orders):
        if index:
            lines.append('')
            lines.append(SEPS[style])
            lines.append('')
        lines.append(render_order(order, style))
    lines.append('')
    lines.append('Signed and left in the finished tray.')
    return NL.join(lines)


def build_orders(draw, n):
    n_orders = 1 + (n % 3)
    used_eq = []
    used_rep = []
    used_who = []
    used_comp = []
    used_nums = []
    used_labor = []
    used_meters = []
    clean = []
    shown = []
    meters = []
    for i in range(n_orders):
        num, _raw = pick_num(draw, used_nums, 'wo-' + str(i))
        wo = 'WO-' + str(num)
        eq = pick(draw, EQUIPMENT, used_eq, 'eq-' + str(i))
        rep = pick(draw, REPAIRS, used_rep, 'rep-' + str(i))
        customer = pick(draw, CUSTOMERS, used_who, 'who-' + str(i))
        complaint = pick(draw, COMPLAINTS, used_comp, 'comp-' + str(i))
        labor = LABOR[(draw('lab-' + str(i))[0] + n + i) % len(LABOR)]
        guard = 0
        while labor in used_labor and guard < len(LABOR):
            labor = LABOR[(LABOR.index(labor) + 1) % len(LABOR)]
            guard += 1
        used_labor.append(labor)
        meter = 1100 + (int.from_bytes(draw('meter-' + str(i))[:2], 'big') % 800)
        guard = 0
        while meter in used_meters and guard < 40:
            meter = 1100 + ((meter - 1100 + 7) % 800)
            guard += 1
        used_meters.append(meter)
        parts = []
        empty = n % 4 == 0 and i == n_orders - 1
        if not empty:
            k = 1 + ((n + i + draw('k-' + str(i))[0]) % 3)
            for j in range(k):
                pnum, praw = pick_num(draw, used_nums, 'pn-' + str(i) + '-' + str(j))
                pref = PREFIXES[praw[2] % len(PREFIXES)]
                pn = pref + '-' + str(pnum)
                qty = 1 + ((draw('q-' + str(i) + '-' + str(j))[0] + n + j) % 6)
                parts.append({'part_number': pn, 'quantity': qty})
        facts = {
            'work_order': wo,
            'equipment': eq,
            'repair': rep,
            'labor_minutes': labor,
            'parts': parts,
        }
        view = {
            'work_order': wo,
            'equipment': eq,
            'repair': rep,
            'labor_minutes': labor,
            'parts': parts,
            'meter': meter,
            'complaint': complaint,
            'customer': customer,
        }
        clean.append(facts)
        shown.append(view)
        meters.append(meter)
    return clean, shown, meters


def stated(text, phrase):
    if not phrase or not phrase.strip():
        return False
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ''
        end = at + len(phrase)
        after = text[end] if end < len(text) else ''
        if not before.isalnum() and not after.isalnum():
            return True
        start = at + 1


def number_tokens(text):
    vals = []
    i = 0
    size = len(text)
    while i < size:
        prev = text[i - 1] if i else ''
        if text[i].isdigit() and not (prev.isdigit() or prev == '.'):
            j = i + 1
            while j < size and text[j].isdigit():
                j += 1
            nxt = text[j] if j < size else ''
            nxt2 = text[j + 1] if j + 1 < size else ''
            if nxt == '.' and nxt2.isdigit():
                i = j + 1
                continue
            if nxt == ',' and j + 4 <= size and text[j + 1:j + 4].isdigit() and (j + 4 == size or not text[j + 4].isdigit()):
                i = j + 1
                continue
            vals.append(int(text[i:j]))
            i = j
        else:
            i += 1
    return vals


def consume(tokens, value):
    for i, tok in enumerate(tokens):
        if tok == value:
            tokens.pop(i)
            return True
    return False


def bad_hyphen(text):
    for i, ch in enumerate(text):
        if ch == '-' and i + 1 < len(text) and text[i + 1].isdigit():
            prev = text[i - 1] if i else ''
            if not prev.isalpha():
                return True
    return False


def bad_comma(text):
    for i, ch in enumerate(text):
        if ch.isdigit() and i + 1 < len(text) and text[i + 1] == ',':
            return True
        if ch == ',' and i + 1 < len(text) and text[i + 1].isdigit():
            return True
    return False


def fits(text, orders, meters):
    if bad_hyphen(text) or bad_comma(text) or '|' in text:
        return False
    low = text.lower()
    for phrase in BANNED:
        if phrase in low:
            return False
    tokens = number_tokens(text)
    if len(orders) != len(meters):
        return False
    for order, meter in zip(orders, meters):
        keys = {'work_order', 'equipment', 'repair', 'labor_minutes', 'parts'}
        if set(order) != keys:
            return False
        if not stated(text, order['work_order']):
            return False
        if not stated(text, order['equipment']):
            return False
        if not stated(text, order['repair']):
            return False
        labor = order['labor_minutes']
        if not isinstance(labor, int) or isinstance(labor, bool):
            return False
        if not consume(tokens, labor):
            return False
        if not consume(tokens, int(order['work_order'].split('-')[1])):
            return False
        if not consume(tokens, meter):
            return False
        if not isinstance(order['parts'], list):
            return False
        for part in order['parts']:
            if set(part) != {'part_number', 'quantity'}:
                return False
            if not stated(text, part['part_number']):
                return False
            qty = part['quantity']
            if not isinstance(qty, int) or isinstance(qty, bool) or qty < 1:
                return False
            if not consume(tokens, qty):
                return False
            if not consume(tokens, int(part['part_number'].split('-')[1])):
                return False
    return tokens == []


def id_ok(ident):
    if not ident.startswith('v-'):
        return False
    body = ident[2:]
    if not 1 <= len(body) <= 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def fold(text):
    return ' '.join(text.split()).lower()


def pool_ok(seq):
    for i, left in enumerate(seq):
        if not left or not left.strip():
            return False
        for j, right in enumerate(seq):
            if i != j and left in right:
                return False
    return True


def static_digit(seq):
    for item in seq:
        for ch in item:
            if ch.isdigit():
                return True
    return False


def check_lists():
    groups = [
        OPENERS, PARTS, EQUIP_FRAMES, REPAIR_FRAMES, TIME_FRAMES, WO_FRAMES,
        WHO_FRAMES, NONE, TITLES, SHOPS, SEPS, LAYOUTS,
    ]
    for group in groups:
        if len(group) != 10:
            return False
    needed = {'who', 'complaint', 'parts', 'equip', 'repair', 'time', 'wo', 'meter'}
    for layout in LAYOUTS:
        if set(layout) != needed or len(layout) != 8:
            return False
    if len(MARKERS) != 12 or len(TAGS) != 24:
        return False
    if len(EQUIPMENT) < 3 or len(REPAIRS) < 3 or len(TECHS) < 3:
        return False
    if len(CUSTOMERS) < 3 or len(COMPLAINTS) < 3 or len(PREFIXES) < 2:
        return False
    if len(LABOR) < 3:
        return False
    if not pool_ok(EQUIPMENT) or not pool_ok(REPAIRS):
        return False
    for eq in EQUIPMENT:
        for rep in REPAIRS:
            if eq in rep or rep in eq:
                return False
    tables = [
        EQUIPMENT, REPAIRS, COMPLAINTS, TECHS, CUSTOMERS, PREFIXES, MARKERS, TAGS,
        TITLES, SHOPS, OPENERS, SEPS, NONE, PARTS, EQUIP_FRAMES, REPAIR_FRAMES,
        TIME_FRAMES, WO_FRAMES, WHO_FRAMES,
    ]
    for table in tables:
        if static_digit(table):
            return False
    return True


def build_case(seed, n):
    blob = seed_digest(seed, n)
    draw = make_draw(blob)
    style = n % 10
    marker = marker_for(n)
    tech = TECHS[draw('tech')[0] % len(TECHS)]
    clean, shown, meters = build_orders(draw, n)
    text = document(style, marker, tech, shown)
    if not fits(text, clean, meters):
        raise SystemExit(1)
    token = blob.hex()[:6]
    ident = 'v-s1338-' + str(n).zfill(2) + '-' + token
    if not id_ok(ident):
        raise SystemExit(1)
    return {
        'id': ident,
        'sample_no': 1338,
        'input': text,
        'facts': {'orders': clean},
    }


def main():
    if not check_lists():
        raise SystemExit(1)
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    if args.per_task < 0:
        raise SystemExit(1)
    seen_ids = []
    seen_text = []
    rows = []
    for n in range(args.per_task):
        row = build_case(args.seed, n)
        folded = fold(row['input'])
        if row['id'] in seen_ids or folded in seen_text:
            raise SystemExit(1)
        seen_ids.append(row['id'])
        seen_text.append(folded)
        rows.append(row)
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
