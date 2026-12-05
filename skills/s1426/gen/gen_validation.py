import argparse
import datetime
import hashlib
import json

SAMPLE_NO = 1426

PARTS = [
    'Feed auger bearing',
    'Grate drive belt',
    'Baghouse pulse diaphragm',
    'Ash drag flight',
    'Stoker ram packing',
    'Chipper anvil insert',
    'Induced draft sheave',
    'Bed thermocouple well',
    'Sootblower lance tip',
    'Rotary airlock blade',
    'Condensate pump seal',
    'Underfire damper blade',
    'Fuel meter coupling',
    'Stack lamp assembly',
    'Boiler check disc',
    'Traveling grate link',
    'Cyclone inlet liner',
    'Conveyor skirt board',
    'Economizer tube shield',
    'Worm gear segment',
    'Trunnion housing cap',
    'Igniter spark rod',
    'Silo paddle switch',
    'Gear breather plug',
    'Ash sluice nozzle',
]
SUPPLIES = [
    'Lube filter element',
    'Hydraulic filter element',
    'Hog screen cloth',
    'Grease cartridge tube',
    'Boiler gasket sheet',
    'Sight glass mica',
    'Sample bottle kit',
    'Penetrant dye can',
    'Wiping rag bundle',
    'Antiseize compound jar',
    'Boiler treatment pail',
    'Gasket cement tube',
    'Graphite packing rope',
    'Spray adhesive can',
    'Shop towel roll',
    'Thread seal tape',
    'Solenoid coil pack',
    'Coupling insert kit',
    'Refractory patch pail',
]
PLANTS = [
    'Willow Bend', 'Glass River', 'Ironwood', 'Red Barn', 'High Prairie',
    'Cold Spring', 'Little Fork', 'Dry Creek', 'Round Hill', 'Blue Stem',
]
AREAS = [
    'fuel hall', 'boiler house', 'ash barn', 'turbine deck', 'chip yard', 'baghouse loft',
]
CAGES = [
    'north cage', 'south cage', 'east cage', 'west cage', 'loft cage', 'pit cage',
]
VENDORS = [
    'Northwind Millwork', 'Harborline Fasteners', 'Red Clay Industrial',
    'Lantern Boiler Supply', 'Fieldstone Bearings', 'Copperline Controls',
    'Prairie Filtration', 'Westfork Hydraulics', 'Stonebridge Power Parts',
    'Lowvale Refractory',
]
PREFIXES = ['INV', 'SP', 'WH', 'GS', 'KR', 'FL', 'CAT', 'BX']
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
MARK_A = ['ash', 'bed', 'chip', 'draft', 'flue', 'grate', 'hopper', 'idler', 'jack', 'kiln']
MARK_B = ['walk', 'audit', 'count', 'review', 'pass', 'round', 'sheet', 'note', 'file', 'log']
FORCED = [
    'zero', 'negative', 'equal', 'zero_floor', 'above',
    'over', 'at_target', 'far_below', 'bulk_below', 'bulk_equal',
]
AT_OR_ABOVE = ('equal', 'zero_floor', 'above', 'over', 'at_target', 'bulk_equal')
EXTRA = ['below', 'above', 'equal', 'zero', 'over', 'at_target']
LABELS = {
    'oh': 'on hand quantity',
    'rp': 'reorder point quantity',
    'up': 'order up to quantity',
    'price': 'unit cost each',
}
ORDER_KEYS = ['pn', 'name', 'oh', 'rp', 'up', 'price', 'vendor', 'cage', 'lead']
INVOICE_KEYS = ['price', 'vendor', 'pn', 'name', 'lead']
BIN_KEYS = ['cage', 'oh', 'pn', 'name', 'rp', 'up']
COVERS = [
    'Storeroom packet for managing parts and supply inventories at this biomass plant.',
    'Night file used to manage parts and supply inventories for the biomass plant.',
    'Walk packet for the technician who manages parts and supply inventories for the biomass plant.',
    'Invoice and bin ticket used to manage parts and supply inventories for the biomass plant.',
    'Planner mail used to manage parts and supply inventories for the biomass plant.',
    'Buy-meeting sheet used to manage parts and supply inventories for the biomass plant.',
]
NOTES = [
    'Figures were copied from the night cage count, the card file, and the last paid invoice.',
    'The storeroom lined up the shelf count, the card levels, and the paid price for this walk.',
    'Use the cage count, the card file, and the invoice together.',
]


class Roll:
    def __init__(self, seed, n):
        block = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        data = bytearray(block)
        while len(data) < 4096:
            block = hashlib.sha256(block).digest()
            data.extend(block)
        self.data = data
        self.at = 0

    def take(self, mod):
        val = int.from_bytes(self.data[self.at:self.at + 4], 'big')
        self.at += 4
        return val % mod


def shuffled(items, roll):
    pool = list(items)
    out = []
    while pool:
        out.append(pool.pop(roll.take(len(pool))))
    return out


def group_digits(whole):
    chunks = []
    rest = whole
    while rest:
        chunks.append(rest[-3:])
        rest = rest[:-3]
    return ','.join(reversed(chunks))


def show_int(value):
    if value < 0:
        sign = '-'
        digits = str(-value)
    else:
        sign = ''
        digits = str(value)
    if len(digits) > 3:
        digits = group_digits(digits)
    return sign + digits


def show_price(number, dollar):
    raw = str(number)
    sign = ''
    if raw.startswith('-'):
        sign = '-'
        raw = raw[1:]
    if '.' in raw and 'e' not in raw.lower():
        whole, frac = raw.split('.', 1)
        if whole.isdigit() and frac.isdigit():
            if len(frac) < 2:
                frac = frac.ljust(2, '0')
            body = sign + group_digits(whole) + '.' + frac
        else:
            body = sign + raw
    else:
        body = sign + raw
    if dollar:
        return '$' + body
    return body + ' dollars'


def integer_shadow(number):
    raw = str(number)
    if raw.endswith('.0'):
        return int(raw[:-2])
    return None


def levels(roll, mode):
    if mode == 'bulk_below' or mode == 'bulk_equal':
        rp = 2400 + roll.take(5000)
        up = rp + 600 + roll.take(2500)
        gap = 1 + roll.take(300)
        oh = rp if mode == 'bulk_equal' else rp - gap
        return oh, rp, up
    if mode == 'zero_floor':
        up = 4 + roll.take(15)
        return 0, 0, up
    rp = 2 + roll.take(28)
    up = rp + 2 + roll.take(22)
    if mode == 'zero':
        oh = 0
    elif mode == 'negative':
        oh = -1 - roll.take(4)
    elif mode == 'equal':
        oh = rp
    elif mode == 'below':
        oh = rp - 1
    elif mode == 'above':
        oh = rp + 1
    elif mode == 'over':
        oh = up + 1 + roll.take(8)
    elif mode == 'at_target':
        oh = up
    elif mode == 'far_below':
        oh = roll.take(2)
    else:
        oh = rp - 1
    return oh, rp, up


def choose_cents(roll, ban):
    band = roll.take(10)
    if band == 0:
        cents = roll.take(100)
    elif band < 7:
        cents = 100 + roll.take(9000)
    elif band < 9:
        cents = 10000 + roll.take(90000)
    else:
        cents = 100000 + roll.take(300000)
    guard = 0
    while guard < 80 and any(cents == q * 100 for q in ban if q >= 0):
        cents += 1
        guard += 1
    return cents


def pick_date(roll, ban):
    when = datetime.date(2023, 3, 1) + datetime.timedelta(days=roll.take(400))
    for _ in range(500):
        if when.day not in ban and when.year not in ban:
            return when
        when = when + datetime.timedelta(days=1)
    return when


def pick_names(roll, k, n):
    parts = shuffled(PARTS, roll)
    supplies = shuffled(SUPPLIES, roll)
    if k == 1:
        if (n // 6) % 2 == 1:
            return [supplies[0]]
        return [parts[0]]
    n_part = 1 + roll.take(k - 1)
    chosen = parts[:n_part] + supplies[:k - n_part]
    return shuffled(chosen, roll)


def marker_for(n):
    return MARK_A[n % 10] + ' ' + MARK_B[(n // 10) % 10] + ' ' + MARK_A[(n // 100) % 10]


def field_line(key, view, labels):
    if key == 'pn':
        return 'Catalog ' + view['pn']
    if key == 'name':
        return 'Nomenclature ' + view['name']
    if key == 'vendor':
        return 'Seller ' + view['vendor']
    if key == 'cage':
        return 'Cage ' + view['cage']
    if key == 'lead':
        return 'Seller wait: ' + view['lead'] + ' days'
    if key == 'price':
        return labels['price'] + ': ' + view['price']
    return labels[key] + ': ' + view[key]


def header_lines(ctx):
    return [
        ctx['cover'],
        ctx['plant'] + ' biomass plant, ' + ctx['area'],
        'Walk ' + ctx['marker'] + ' dated ' + ctx['stamp'] + '.',
        ctx['note'],
        '',
    ]


def joined(view, keys, labels, sep):
    bits = [field_line(key, view, labels) for key in keys]
    return sep.join(bits)


def render_log(ctx):
    lines = header_lines(ctx)
    lines.append('CAGE LOG')
    lines.append('Each line is one catalog item from the night count and the card file.')
    for view in ctx['views']:
        lines.append(joined(view, ctx['order'], ctx['labels'], ', ') + '.')
    lines.append('End of cage log.')
    return '\n'.join(lines)


def render_cards(ctx):
    lines = header_lines(ctx)
    lines.append('BIN CARDS')
    lines.append('One card per catalog item.')
    for view in ctx['views']:
        lines.append('----')
        for key in ctx['order']:
            lines.append(field_line(key, view, ctx['labels']))
        lines.append('----')
    lines.append('End of bin cards.')
    return '\n'.join(lines)


def render_split(ctx):
    lines = header_lines(ctx)
    lines.append('PACKET: VENDOR INVOICE PLUS BIN TICKET')
    lines.append('Match the catalog on the invoice to the same catalog on the bin ticket.')
    lines.append('')
    lines.append('VENDOR INVOICE')
    lines.append('Prices are the last amount paid for one unit.')
    for view in ctx['views']:
        lines.append(joined(view, ctx['inv_order'], ctx['labels'], ', ') + '.')
    lines.append('')
    lines.append('BIN TICKET')
    lines.append('Counts and card levels from the cage walk.')
    for view in ctx['views']:
        lines.append(joined(view, ctx['bin_order'], ctx['labels'], ', ') + '.')
    lines.append('End of packet.')
    return '\n'.join(lines)


def render_sheet(ctx):
    lines = header_lines(ctx)
    lines.append('CAGE SHEET')
    lines.append('Rows are separated below. Read the label in each cell.')
    for view in ctx['views']:
        lines.append(joined(view, ctx['order'], ctx['labels'], ' // '))
    lines.append('End of cage sheet.')
    return '\n'.join(lines)


def render_email(ctx):
    lines = [
        'To: Maintenance planner',
        'From: Storeroom keeper, ' + ctx['plant'] + ' biomass plant',
        'Subject: ' + ctx['area'] + ' inventory walk ' + ctx['marker'],
        '',
    ]
    lines.extend(header_lines(ctx))
    lines.append('The blocks below are the parts and supply inventory as the cages stood.')
    for view in ctx['views']:
        lines.append('')
        for key in ctx['order']:
            lines.append(field_line(key, view, ctx['labels']))
    lines.append('')
    lines.append('End of message.')
    return '\n'.join(lines)


def render_req(ctx):
    lines = header_lines(ctx)
    lines.append('PURCHASE REQUISITION DRAFT')
    lines.append('Weekly buy meeting sheet for the storeroom. Every catalog line is listed, not only the short ones.')
    for view in ctx['views']:
        lines.append(joined(view, ctx['order'], ctx['labels'], ' ~~ '))
    lines.append('End of requisition draft.')
    return '\n'.join(lines)


RENDERERS = [render_log, render_cards, render_split, render_sheet, render_email, render_req]


def make_view(draft, dollar):
    return {
        'pn': draft['part_number'],
        'name': draft['description'],
        'oh': show_int(draft['on_hand_qty']),
        'rp': show_int(draft['reorder_point']),
        'up': show_int(draft['order_up_to']),
        'price': show_price(draft['unit_cost'], dollar),
        'vendor': draft['vendor'],
        'cage': draft['cage'],
        'lead': show_int(draft['lead']),
    }


def assert_stated(text, views):
    for view in views:
        for key in ('pn', 'name', 'oh', 'rp', 'up', 'price'):
            piece = field_line(key, view, LABELS)
            if piece not in text:
                raise RuntimeError('missing ' + key)


def build(seed, n):
    roll = Roll(seed, n)
    k = 1 + (n % 6)
    names = pick_names(roll, k, n)
    mode0 = FORCED[n % 10]
    modes = [mode0]
    if k > 1:
        if mode0 in AT_OR_ABOVE:
            modes.append('below')
        else:
            modes.append('equal')
    while len(modes) < k:
        modes.append(EXTRA[roll.take(len(EXTRA))])
    cages = shuffled(CAGES, roll)
    vendors = shuffled(VENDORS, roll)
    drafts = []
    ban = set()
    for i, name in enumerate(names):
        oh, rp, up = levels(roll, modes[i])
        drafts.append({
            'description': name,
            'on_hand_qty': oh,
            'reorder_point': rp,
            'order_up_to': up,
            'vendor': vendors[i],
            'cage': cages[i],
        })
        ban.update((oh, rp, up))
    for draft in drafts:
        cents = choose_cents(roll, ban)
        draft['unit_cost'] = json.loads('%d.%02d' % (cents // 100, cents % 100))
        shadow = integer_shadow(draft['unit_cost'])
        if shadow is not None:
            ban.add(shadow)
    used = set()
    for draft in drafts:
        prefix = PREFIXES[roll.take(len(PREFIXES))]
        num = 1000 + roll.take(9000)
        guard = 0
        while num in used or num in ban:
            num += 1
            if num > 9999:
                num = 1000
            guard += 1
            if guard > 9000:
                break
        used.add(num)
        draft['part_number'] = prefix + '-' + str(num)
    when = pick_date(roll, ban)
    for draft in drafts:
        lead = 8 + roll.take(25)
        while lead in ban or lead == when.day or lead == when.year:
            lead += 1
        draft['lead'] = lead
    dollar = roll.take(2) == 1
    layout = n % 6
    ctx = {
        'plant': PLANTS[roll.take(len(PLANTS))],
        'area': AREAS[roll.take(len(AREAS))],
        'marker': marker_for(n),
        'stamp': str(when.day) + ' ' + MONTHS[when.month - 1] + ' ' + str(when.year),
        'cover': COVERS[layout],
        'note': NOTES[n % 3],
        'labels': LABELS,
        'order': shuffled(ORDER_KEYS, roll),
        'inv_order': shuffled(INVOICE_KEYS, roll),
        'bin_order': shuffled(BIN_KEYS, roll),
        'views': [make_view(draft, dollar) for draft in drafts],
    }
    text = RENDERERS[layout](ctx)
    assert_stated(text, ctx['views'])
    facts_parts = []
    for draft in drafts:
        facts_parts.append({
            'part_number': draft['part_number'],
            'description': draft['description'],
            'on_hand_qty': draft['on_hand_qty'],
            'reorder_point': draft['reorder_point'],
            'order_up_to': draft['order_up_to'],
            'unit_cost': draft['unit_cost'],
        })
    tag = hashlib.sha256(f"{seed}-{n}".encode()).hexdigest()[:6]
    return {
        'id': 'v-t1426-' + tag + '-' + '%02d' % n,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {'parts': facts_parts},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n), ensure_ascii=True))


if __name__ == '__main__':
    main()
