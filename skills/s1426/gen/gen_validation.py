import argparse
import hashlib
import json
import sys

# Blind validation cases for biomass plant parts and supply inventory.

SAMPLE_NO = 1426

PLANTS = (
    'Holt Spur Biomass Plant',
    'Red Kiln Biomass Plant',
    'Silt Creek Biomass Plant',
    'Wagon Yard Biomass Plant',
    'Dry Stack Biomass Plant',
    'Millrace Biomass Plant',
    'Ash Cart Biomass Plant',
    'Low Barn Biomass Plant',
    'Twin Hopper Biomass Plant',
    'Glass Kiln Biomass Plant',
    'Cold Hearth Biomass Plant',
    'Long Flume Biomass Plant',
)

SPARES = (
    ('SPR-1844-K', 'Walking Floor Chain Flight Bar'),
    ('SPR-2291-M', 'Stoker Ram Wear Shoe Insert'),
    ('SPR-3055-R', 'Boiler Feed Pump Coupling Guard'),
    ('SPR-4170-T', 'Induced Draft Fan Hub Bolt'),
    ('SPR-5288-W', 'Ash Drag Flight Bar Link'),
    ('SPR-6402-Y', 'Superheat Header End Cap Stud'),
    ('SPR-7516-K', 'Rotary Valve Packing Sleeve Kit'),
    ('SPR-8633-M', 'Underfire Air Damper Arm Pin'),
    ('SPR-9748-R', 'Chip Screen Deck Panel Clamp'),
    ('SPR-1860-T', 'Stack Opacity Meter Lens Ring'),
)

SUPPLIES = (
    ('SUP-2144-W', 'High Temperature Anti Seize Compound'),
    ('SUP-3260-Y', 'Boiler Water Oxygen Scavenger Pail'),
    ('SUP-4388-K', 'Ash Conditioner Polymer Sack Pallet'),
    ('SUP-5412-M', 'Low Hydrogen Welding Electrode Box'),
    ('SUP-6530-R', 'Silica Cloth Dust Filter Bag'),
    ('SUP-7655-T', 'Graphite Packing Ring Spool Set'),
    ('SUP-8771-W', 'Conveyor Skirt Rubber Sheet Roll'),
    ('SUP-9894-Y', 'Sight Glass Gasket Kit Pack'),
    ('SUP-2418-K', 'Penetrating Chain Lubricant Spray Can'),
    ('SUP-3527-M', 'Air Set Refractory Mortar Pail'),
)

PLACES = (
    'grate aisle',
    'chemical crib',
    'baghouse mezzanine',
    'fuel yard shed',
    'boiler house cage',
    'ash dock locker',
)

VENDORS = (
    'Northline Industrial',
    'Pebble Forge Supply',
    'Harrow Machine Works',
    'Quiet River Fasteners',
    'Little Oak Hydraulics',
    'Bright Lantern Chemicals',
)

LENGTHS = (2, 3, 4, 5, 2, 4, 3, 5, 3, 4)

HEADERS = {
    'kind': 'inventory class',
    'desc': 'description',
    'pn': 'catalog',
    'place': 'cage',
    'vendor': 'vendor',
    'soh': 'stock on hand',
    'thr': 'reorder threshold',
    'po': 'open purchase order quantity',
    'cost': 'unit cost',
    'rec': 'received since count',
}

TITLES = (
    'FAX FROM THE BOILER HOUSE CRIB',
    'VENDOR INVOICE STAPLED TO CRIB CARDS',
    'SPARE BOARD AND SUPPLY BOARD',
    'OUTAGE MATERIAL CARDS',
    'MONTH END STORES VALUATION ROLL',
    'DOCK TICKETS WALL CHART AND BUYER LIST',
    'NIGHT WATCH STORES GRID',
    'TYPED CLIPBOARD FROM THE CAGE',
    'PURCHASING COMMITTEE APPENDIX',
    'CAGE TALLY WITH BUYER STICKY LINES',
)

BLURBS = (
    'Night watch faxed this crib tally so the biomass plant can manage spare parts and operating supplies from one shelf count.',
    'Purchasing stapled the vendor invoice to the crib cards and the unloading tickets. Use all three to manage spare parts and operating supplies.',
    'The planner keeps spare parts on one board and operating supplies on the other. Both boards are in this packet.',
    'These outage cards are the cage copy for spare parts and operating supplies before the biomass plant shutdown.',
    'Accounting asked stores for a valuation roll of spare parts and operating supplies still carried at the biomass plant.',
    'Receiving, the cage wall chart, and the buyer list are clipped together for spare parts and operating supplies.',
    'The stores keeper copied the night watch grid for spare parts and operating supplies at the biomass plant.',
    'A clerk typed the cage clipboard as written. It covers spare parts and operating supplies.',
    'The purchasing committee appendix is the buying packet for spare parts and operating supplies.',
    'The cage tally is on the top line of each item and the buyer sticky is on the line under it.',
)

NOTES = (
    'Shelf stock on hand was counted on the as-of date. Received since count was unloaded later and was not on the shelf. Open purchase order quantity is still at the vendor. Reorder threshold is the minimum to keep. Unit cost is dollars per unit.',
    'The invoice lists the unit cost and the open purchase order quantity. The crib card lists stock on hand and the reorder threshold. The unloading ticket lists received since count.',
    'Read each board on its own. Stock on hand does not include received since count. Open purchase order quantity has not arrived.',
    'Each card is one catalog item. Stock on hand is the shelf. Received since count came in after the count. Unit cost is last on the card.',
    'This roll is the source for managing spare parts and operating supplies. Do not fold received since count into the shelf count.',
    'The wall chart is the shelf and the reorder threshold. The buyer list is what is still due. The dock ticket is what arrived after the count, with the unit cost.',
    'The grid follows the radio log. Stock on hand is the shelf figure called in. Received since count was a later truck.',
    'The clipboard order is the order the clerk walked the cage. Unit cost sits at the end of each line.',
    'Committee rows put the catalog first and the unit cost last. Stock on hand is the shelf count only.',
    'The first line of an item names the cage. The second line carries stock on hand, the reorder threshold, the open purchase order quantity, received since count, and the unit cost.',
)


class Stream:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self, nbytes):
        buf = b''
        while len(buf) < nbytes:
            seed = self.seed
            n = self.n
            buf += hashlib.sha256(f"{seed}-{n}".encode()).digest()
            self.n += 1
        return buf[:nbytes]

    def randint(self, lo, hi):
        span = hi - lo + 1
        val = int.from_bytes(self.take(4), 'big')
        return lo + (val % span)

    def shuffle(self, items):
        items = list(items)
        for i in range(len(items) - 1, 0, -1):
            j = self.randint(0, i)
            items[i], items[j] = items[j], items[i]
        return items


def quantities(stream, spec):
    if spec == 0:
        return 0, stream.randint(4, 12), 0, 0
    if spec == 1:
        return stream.randint(0, 3), stream.randint(8, 16), stream.randint(0, 2), stream.randint(0, 2)
    if spec == 2:
        thr = stream.randint(4, 10)
        return stream.randint(0, 2), thr, thr, 0
    if spec == 3:
        thr = stream.randint(2, 14)
        return thr, thr, 0, 0
    if spec == 4:
        thr = stream.randint(6, 14)
        soh = stream.randint(0, 3)
        return soh, thr, 0, thr - soh
    if spec == 5:
        thr = stream.randint(8, 15)
        return 1, thr, thr, 1
    if spec == 6:
        thr = stream.randint(10, 30)
        return thr + stream.randint(20, 80), thr, stream.randint(0, 8), stream.randint(0, 5)
    if spec == 7:
        return 0, 1, 0, 0
    if spec == 8:
        thr = stream.randint(3, 9)
        return 0, thr, stream.randint(0, 4), thr
    thr = stream.randint(10, 18)
    return stream.randint(1, 4), thr, stream.randint(1, 3), 0


def money(stream, spec):
    if spec == 7:
        whole = stream.randint(0, 4)
    elif spec == 6:
        whole = stream.randint(500, 899)
    else:
        whole = stream.randint(6, 180)
    cents = (25, 50, 75)[stream.randint(0, 2)]
    text = f'{whole}.{cents:02d}'
    return float(text), text


def pick_lines(stream, k):
    spares = stream.shuffle(SPARES)
    supplies = stream.shuffle(SUPPLIES)
    chosen = [('spare', spares[0]), ('supply', supplies[0])]
    rest = [('spare', item) for item in spares[1:]] + [('supply', item) for item in supplies[1:]]
    rest = stream.shuffle(rest)
    chosen.extend(rest[:k - 2])
    return stream.shuffle(chosen)


def arrange(kind, lines):
    if kind == 2:
        spares = [ln for ln in lines if ln['kind'] == 'spare']
        supplies = [ln for ln in lines if ln['kind'] == 'supply']
        return spares + supplies
    return lines


def cell(ln, key):
    if key == 'kind':
        val = 'spare part' if ln['kind'] == 'spare' else 'operating supply'
    elif key == 'desc':
        val = ln['description']
    elif key == 'pn':
        val = ln['part_number']
    elif key == 'place':
        val = ln['place']
    elif key == 'vendor':
        val = ln['vendor']
    elif key == 'soh':
        val = str(ln['stock_on_hand'])
    elif key == 'thr':
        val = str(ln['reorder_threshold'])
    elif key == 'po':
        val = str(ln['open_po_quantity'])
    elif key == 'rec':
        val = str(ln['received_since_count'])
    elif key == 'cost':
        val = '$' + ln['cost_text']
    else:
        raise KeyError(key)
    return HEADERS[key] + ': ' + val


def row_text(ln, keys):
    return ', '.join(cell(ln, key) for key in keys)


def section(title, lines, keys):
    out = [title]
    for ln in lines:
        out.append(row_text(ln, keys))
    return out


def render(kind, lines):
    chunks = []
    if kind == 0:
        chunks += section('CRIB TALLY', lines, ('kind', 'desc', 'pn', 'place', 'vendor', 'soh', 'thr', 'po', 'rec', 'cost'))
    elif kind == 1:
        chunks += section('VENDOR INVOICE', lines, ('desc', 'pn', 'vendor', 'po', 'cost'))
        chunks.append('')
        chunks += section('CRIB CARD', lines, ('kind', 'desc', 'pn', 'place', 'soh', 'thr'))
        chunks.append('')
        chunks += section('UNLOADING TICKET', lines, ('desc', 'pn', 'rec'))
    elif kind == 2:
        spares = [ln for ln in lines if ln['kind'] == 'spare']
        supplies = [ln for ln in lines if ln['kind'] == 'supply']
        chunks += section('SPARE PARTS BOARD', spares, ('pn', 'desc', 'place', 'soh', 'thr', 'po', 'rec', 'cost'))
        chunks.append('')
        chunks += section('OPERATING SUPPLIES BOARD', supplies, ('desc', 'vendor', 'rec', 'po', 'thr', 'soh', 'pn', 'cost'))
    elif kind == 3:
        chunks += section('OUTAGE CARD', lines, ('place', 'kind', 'desc', 'pn', 'rec', 'soh', 'po', 'thr', 'vendor', 'cost'))
    elif kind == 4:
        chunks += section('VALUATION ROLL', lines, ('vendor', 'pn', 'desc', 'kind', 'rec', 'po', 'soh', 'thr', 'cost'))
    elif kind == 5:
        chunks += section('DOCK TICKET', lines, ('desc', 'pn', 'rec', 'cost'))
        chunks.append('')
        chunks += section('WALL CHART', lines, ('kind', 'desc', 'pn', 'place', 'thr', 'soh'))
        chunks.append('')
        chunks += section('BUYER LIST', lines, ('desc', 'pn', 'vendor', 'po'))
    elif kind == 6:
        chunks += section('WATCH LINE', lines, ('place', 'vendor', 'kind', 'desc', 'pn', 'thr', 'rec', 'po', 'soh', 'cost'))
    elif kind == 7:
        chunks += section('CLIPBOARD LINE', lines, ('desc', 'kind', 'pn', 'soh', 'rec', 'thr', 'po', 'place', 'vendor', 'cost'))
    elif kind == 8:
        chunks += section('COMMITTEE ROW', lines, ('pn', 'desc', 'po', 'rec', 'thr', 'soh', 'kind', 'vendor', 'cost'))
    else:
        for ln in lines:
            if chunks:
                chunks.append('')
            chunks.append(row_text(ln, ('kind', 'desc', 'pn', 'place', 'vendor')))
            chunks.append(row_text(ln, ('desc', 'pn', 'thr', 'soh', 'po', 'rec', 'cost')))
    return '\n'.join(chunks)


def document(kind, plant, as_of, lines):
    body = render(kind, lines)
    return '\n'.join((
        TITLES[kind],
        'Records header: ' + plant,
        'Stock count as of ' + as_of + '.',
        BLURBS[kind],
        '',
        body,
        '',
        NOTES[kind],
    ))


def to_fact(ln):
    return {
        'part_number': ln['part_number'],
        'description': ln['description'],
        'stock_on_hand': ln['stock_on_hand'],
        'reorder_threshold': ln['reorder_threshold'],
        'open_po_quantity': ln['open_po_quantity'],
        'unit_cost': ln['unit_cost'],
        'received_since_count': ln['received_since_count'],
    }


def build_row(stream, i, plant, offset):
    year = stream.randint(2024, 2026)
    month = stream.randint(1, 12)
    day = stream.randint(1, 28)
    as_of = f'{year:04d}-{month:02d}-{day:02d}'
    kind = (i + offset) % 10
    profile = i % 10
    picked = pick_lines(stream, LENGTHS[profile])
    lines = []
    for index, (cls, pair) in enumerate(picked):
        pn, desc = pair
        spec = profile if index == 0 else (profile + index) % 10
        soh, thr, po, rec = quantities(stream, spec)
        cost, cost_text = money(stream, spec)
        lines.append({
            'kind': cls,
            'part_number': pn,
            'description': desc,
            'place': PLACES[stream.randint(0, len(PLACES) - 1)],
            'vendor': VENDORS[stream.randint(0, len(VENDORS) - 1)],
            'stock_on_hand': soh,
            'reorder_threshold': thr,
            'open_po_quantity': po,
            'received_since_count': rec,
            'unit_cost': cost,
            'cost_text': cost_text,
        })
    lines = arrange(kind, lines)
    token = stream.take(4).hex()[:8]
    return {
        'id': f'v-{token}-{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': document(kind, plant, as_of, lines),
        'facts': {
            'plant': plant,
            'as_of': as_of,
            'parts': [to_fact(ln) for ln in lines],
        },
    }


def build(seed, per_task):
    stream = Stream(str(seed))
    plants = stream.shuffle(PLANTS)
    offset = stream.randint(0, 9)
    rows = []
    for i in range(per_task):
        rows.append(build_row(stream, i, plants[i % len(plants)], offset))
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args(argv)
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + '\n')


if __name__ == '__main__':
    main(sys.argv[1:])
