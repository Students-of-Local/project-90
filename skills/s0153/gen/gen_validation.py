import argparse
import hashlib
import json
import sys

SAMPLE_NO = 153
NL = chr(10)

LANES = [
    'Harbor Supply Co',
    'Red Cedar Freight',
    'Northline Cartage',
    'Blue Mesa Logistics',
    'Copper Rail Hauling',
    'Pine Street Transfer',
    'Lakeshore Drayage',
    'Fieldstone Carriers',
    'Westwind Intermodal',
    'Granite Yard Lines',
    'Oak Bend Trucking',
    'Clearwater Cartage',
    'Iron Hill Transport',
    'Maple Crossing Freight',
    'Silver Bend Hauling',
    'Prairie Gate Lines',
    'Cedar Knob Transfer',
    'Riverward Logistics',
    'Brighton Yard Freight',
    'High Desert Cartage',
]

ORIGINS = [
    'Toledo yard', 'Sparks ramp', 'Duluth pier', 'Boise yard', 'Tulsa ramp',
    'Reno shed', 'Akron dock', 'Ogden yard', 'Lima ramp', 'Erie pier',
    'Bend yard', 'Nampa dock',
]

DESTS = [
    'Muncie dock', 'Provo shed', 'Ames dock', 'Flagstaff ramp', 'Laredo yard',
    'Billings shed', 'Decatur dock', 'Yuma ramp', 'Butte yard', 'Ithaca dock',
    'Pueblo shed', 'Marion ramp',
]

GOODS = [
    'packaged resin', 'crated parts', 'baled paper', 'bagged salt',
    'empty racks', 'canned goods', 'lumber bundles', 'steel coils',
    'tire racks', 'boxed fittings',
]

RATES = [
    1.25, 1.5, 1.75, 2.25, 2.5, 2.75, 3.25, 3.5, 3.75, 4.25,
    4.5, 4.75, 5.25, 5.5, 6.25, 6.5, 7.5, 8.25, 8.75, 9.5,
]

SPECS = [
    ('estimate', 'Please develop a cost estimate for the shipper named in this packet.', 1, 'plain'),
    ('forecast', 'Please develop a forecast for the shipper named in this packet.', 2, 'comma'),
    ('maintain', 'Please maintain the cost model for the shipper named in this packet.', 3, 'plain'),
    ('estimate', 'Develop the cost model and price a quote for the shipper named in this packet.', 4, 'dollarcomma'),
    ('forecast', 'Please develop a projection for the shipper named in this packet.', 1, 'zero'),
    ('maintain', 'Revise the cost model for the shipper named in this packet.', 2, 'comma'),
    ('maintain', 'Update the cost model for the shipper named in this packet.', 3, 'plain'),
    ('maintain', 'Maintain the cost estimate for the shipper named in this packet.', 2, 'dollar'),
    ('maintain', 'Maintain the forecast for the shipper named in this packet.', 4, 'neg'),
    ('estimate', 'Develop a cost estimate for the shipper named in this packet.', 1, 'plain'),
]


class Bag:
    def __init__(self, seed, n):
        self._digest = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
        self._buf = bytearray()
        self._i = 0

    def _pull(self, k):
        while len(self._buf) < self._i + k:
            self._buf.extend(self._digest)
            self._digest = hashlib.sha256(self._digest).digest()
        chunk = bytes(self._buf[self._i:self._i + k])
        self._i += k
        return chunk

    def byte(self):
        return self._pull(1)[0]

    def u16(self):
        return int.from_bytes(self._pull(2), 'big')


def show_number(value, commas=False, dollar=False):
    if isinstance(value, float):
        text = format(value, '.10f').rstrip('0').rstrip('.')
        return '$' + text if dollar else text
    number = int(value)
    sign = '-' if number < 0 else ''
    body = abs(number)
    digits = f'{body:,}' if commas and body >= 1000 else str(body)
    if dollar and number < 0:
        return '$-' + digits
    if dollar:
        return '$' + sign + digits
    return sign + digits


def take_name(bag, pool, used):
    for _ in range(len(pool) * 2):
        name = pool[bag.byte() % len(pool)]
        if name not in used:
            used.add(name)
            return name
    return pool[bag.byte() % len(pool)]


def oh_phrase(kind, value):
    if kind == 'zero':
        return '0 dollars'
    if kind == 'neg':
        return show_number(value) + ' dollars'
    if kind == 'comma':
        return show_number(value, commas=True) + ' dollars'
    if kind == 'dollar':
        return show_number(value, dollar=True)
    if kind == 'dollarcomma':
        return show_number(value, commas=True, dollar=True)
    return show_number(value) + ' dollars'


def format_leg(style, leg, origin, dest, goods):
    rate = show_number(leg['rate_per_mile'])
    miles = show_number(leg['miles'], commas=style in (1, 5, 8))
    loads = show_number(leg['loads'])
    if style == 0:
        return [
            f'Movement from {origin} to {dest} hauling {goods}.',
            f'The carrier tariff is {rate} dollars per mile.',
            f'The distance is {miles} miles.',
            f'Dispatch booked {loads} loads.',
        ]
    if style == 1:
        return [
            f'Haul {origin} to {dest} ({goods}): bookings {loads} loads, then {miles} miles, tariff {rate} dollars per mile.',
        ]
    if style == 2:
        return [
            f'Invoice line for {goods}.',
            f'Origin {origin}. Destination {dest}.',
            f'Listed distance {miles} miles at a tariff of {rate} dollars per mile, with {loads} loads on the booking.',
        ]
    if style == 3:
        return [
            f'Schedule cell: {origin} / {dest} / {goods}.',
            f'{loads} loads; {miles} miles; {rate} dollars per mile.',
        ]
    if style == 4:
        return [
            f'From {origin} toward {dest} with {goods}, the booking shows {loads} loads over {miles} miles.',
            f'Tariff posted beside the movement: {rate} dollars per mile.',
        ]
    if style == 5:
        return [
            f'Card row {origin} to {dest}, commodity {goods}.',
            f'Distance on the card {miles} miles.',
            f'Dollars per mile on the card {rate}.',
            f'Loads on the card {loads}.',
        ]
    if style == 6:
        return [
            f'TRF {rate} dollars per mile | DST {miles} miles | BKG {loads} loads | FROM {origin} | TO {dest} | GOODS {goods}',
        ]
    if style == 7:
        return [
            f'Buyer schedule from {origin} to {dest} for {goods}.',
            f'Volume first: {loads} loads.',
            f'Length next: {miles} miles.',
            f'Price per mile last: {rate} dollars per mile.',
        ]
    if style == 8:
        return [
            f'Board entry {origin} -> {dest}, cargo {goods}.',
            f'Miles logged {miles}, loads logged {loads}, dollars per mile logged {rate}.',
        ]
    return [
        f'Jacket line. Pickup {origin}. Drop {dest}. Cargo {goods}.',
        f'Per-mile figure {rate} dollars per mile.',
        f'Mile count {miles} miles.',
        f'Load count {loads} loads.',
    ]


def leg_block(style, legs, trips):
    lines = []
    for index, (leg, trip) in enumerate(zip(legs, trips)):
        if index:
            lines.append('Another movement')
        origin, dest, goods = trip
        lines.extend(format_leg(style, leg, origin, dest, goods))
    return lines


def pick_overhead(kind, bag, used):
    if kind == 'zero':
        used.add(0)
        return 0
    if kind == 'neg':
        for _ in range(80):
            value = -100 - 5 * (bag.byte() % 121)
            if value not in used and abs(value) not in used:
                used.add(value)
                used.add(abs(value))
                return value
        raise RuntimeError('overhead')
    for _ in range(80):
        value = 2400 + (bag.u16() % 8000)
        if value not in used:
            used.add(value)
            return value
    raise RuntimeError('overhead')


def pick_legs(bag, count, used, zero_last):
    legs = []
    for _ in range(count):
        rate = None
        for _try in range(40):
            candidate = RATES[bag.byte() % len(RATES)]
            if candidate not in used:
                rate = candidate
                used.add(candidate)
                break
        if rate is None:
            raise RuntimeError('rate')
        miles = None
        for _try in range(80):
            candidate = 180 + (bag.u16() % 2000)
            if candidate not in used:
                miles = candidate
                used.add(miles)
                break
        if miles is None:
            raise RuntimeError('miles')
        loads = None
        for _try in range(40):
            candidate = 1 + (bag.byte() % 12)
            if candidate not in used:
                loads = candidate
                used.add(loads)
                break
        if loads is None:
            raise RuntimeError('loads')
        legs.append({'rate_per_mile': rate, 'miles': miles, 'loads': loads})
    if zero_last:
        used.discard(legs[-1]['loads'])
        legs[-1]['loads'] = 0
        used.add(0)
    return legs


def render(index, ctx):
    lane = ctx['lane']
    request = ctx['request']
    legs = ctx['legs']
    oh = ctx['oh']
    if index == 0:
        body = [
            'MEMORANDUM',
            'Cost engineering desk, north annex',
            'File KDRN',
            'Written the fourteenth of March, twenty twenty-six',
            '',
            request,
            '',
            'Shipper of record',
            lane,
            '',
            'Lane card',
            *legs,
            '',
            'Allocation slip',
            f'Charge the shipper file {oh} for fixed overhead.',
            '',
            'Fuel surcharge and accessorials are not in this packet.',
            'Hand note: use this card, not the retired binder.',
            'Clerk Morgan Hale will file the packet.',
        ]
    elif index == 1:
        body = [
            'CARRIER INVOICE',
            'Attached planning sheet follows the invoice lines.',
            'File BLMH',
            'Fourteenth of March, twenty twenty-six',
            '',
            'Allocation ticket',
            f'Post {oh} as fixed overhead for the cycle before reading the hauls.',
            '',
            'Haul block',
            *legs,
            '',
            request,
            '',
            'Account name on the invoice',
            lane,
            '',
            'Stamp reads RECEIVED. Dock copy was smudged; figures on this sheet were retyped.',
            'Fuel invoice: not enclosed.',
            'Clerk Pat Nguyen',
        ]
    elif index == 2:
        body = [
            'STANDING MODEL LEDGER',
            'Page one of one, written out so no stray figure is implied.',
            'File QWRT',
            '',
            'Bill-to party',
            lane,
            '',
            request,
            '',
            'Burden line',
            f'Enter {oh} once as fixed overhead on the standing file.',
            '',
            'Open movements',
            *legs,
            '',
            'Prior verbal figure is scratched out and is not restated here.',
            'Fuel and accessorials stay on a side bill that is absent from this page.',
            'Clerk Riley Chen',
        ]
    elif index == 3:
        body = [
            'LETTER',
            'To the commercial desk',
            'File HXLC',
            'Dated the fourteenth of March, twenty twenty-six',
            '',
            request,
            '',
            'Schedule of movements',
            *legs,
            '',
            'Bill-to party',
            lane,
            '',
            f'Bill {oh} as fixed overhead and do not spread that fixed charge across the movements.',
            '',
            'Enclosure: empty envelope for the circular, no figures inside.',
            'Clerk Jordan Brooks',
        ]
    elif index == 4:
        body = [
            'QUARTER SLIP',
            'Forward-cycle volumes for the planning packet',
            'File NVPS',
            '',
            request,
            '',
            'Burden on this slip',
            f'Record {oh} as fixed overhead; nothing else on this slip is fixed.',
            '',
            'Shipper',
            lane,
            '',
            'Single movement',
            *legs,
            '',
            'Margin note: binder copy is stale and was not copied onto this slip.',
            'Accessorial sheet: not attached.',
            'Clerk Casey Ortiz',
        ]
    elif index == 5:
        body = [
            'CHANGE FORM',
            'Thursday meeting backup, reprinted after a pulled booking',
            'File TMPD',
            '',
            'Card rows',
            *legs,
            '',
            'Shipper named on the form',
            lane,
            '',
            'Burden after the card rows',
            f'Post {oh} as fixed overhead after the rows above.',
            '',
            request,
            '',
            'Second movement was pulled; a zero booking stays on the card.',
            'Side bill for trailer wash is filed elsewhere and has no figure here.',
            'Clerk Avery Singh',
        ]
    elif index == 6:
        body = [
            'NIGHT DESK REGISTER',
            'File CJWY',
            'Codebook: TRF means dollars per mile, DST means miles, BKG means loads, and BUR on the burden line means fixed overhead in dollars.',
            'The shipper line is the account name. Ignore any retired card in the drawer.',
            '',
            request,
            '',
            'SHIPPER',
            lane,
            '',
            'REGISTER',
            *legs,
            '',
            f'BUR {oh} is the fixed overhead for this register.',
            '',
            'Night clerk could not read the old card; this register replaces it.',
            'Fuel docket: not in the tray.',
            'Clerk Quinn Parker',
        ]
    elif index == 7:
        body = [
            'BID FOLDER',
            'Cover sheet plus buyer schedule',
            'File RGFB',
            '',
            'Burden shown on the cover, ahead of the schedule',
            f'Add {oh} as fixed overhead a single time.',
            '',
            request,
            '',
            'Shipper on the tab',
            lane,
            '',
            'Buyer schedule',
            *legs,
            '',
            'Buyer wrote see me in the margin, with no extra figures.',
            'Accessorial sheet was left out of the folder on purpose.',
            'Clerk Drew Alvarez',
        ]
    elif index == 8:
        body = [
            'PLANNING BOARD NOTE',
            'Signed balance and four board entries',
            'File YSNK',
            '',
            request,
            '',
            'Board entries',
            *legs,
            '',
            'Balance line',
            f'Fixed overhead balance {oh} on this note.',
            '',
            'File the note under the shipper name',
            lane,
            '',
            'Use the signed balance as written, one time.',
            'Fuel clause is blank on this note.',
            'Clerk Skyler Bennett',
        ]
    else:
        body = [
            'ROUTE JACKET',
            'Single movement reprinted after a misspelled drop name was fixed',
            'File WPLM',
            '',
            'Jacket shipper',
            lane,
            '',
            'Burden clipped to the jacket',
            f'Hold {oh} as fixed overhead on the jacket.',
            '',
            request,
            '',
            'Movement block',
            *legs,
            '',
            'Fuel receipt pocket is empty.',
            'Clerk Reese Dalton',
        ]
    return NL.join(body)


def build_row(seed, n):
    spec = SPECS[n % 10]
    model, request, count, kind = spec
    bag = Bag(seed, n)
    used = set()
    lane = LANES[bag.byte() % len(LANES)]
    overhead = pick_overhead(kind, bag, used)
    legs = pick_legs(bag, count, used, zero_last=(n % 10 == 5))
    taken = set()
    trips = []
    for _ in range(count):
        origin = take_name(bag, ORIGINS, taken)
        dest = take_name(bag, DESTS, taken)
        goods = take_name(bag, GOODS, taken)
        trips.append((origin, dest, goods))
    text = render(n % 10, {
        'lane': lane,
        'request': request,
        'legs': leg_block(n % 10, legs, trips),
        'oh': oh_phrase(kind, overhead),
    })
    facts = {
        'lane': lane,
        'model': model,
        'lanes': legs,
        'overhead': overhead,
    }
    return {
        'id': f'v-t15872-{n:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(build_row(args.seed, n)) + NL)


if __name__ == '__main__':
    main()
