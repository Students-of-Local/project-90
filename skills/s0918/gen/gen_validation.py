import argparse
import hashlib
import json
import sys

SAMPLE_NO = 918

BARS = [
    'The Marlowe Room',
    'Salt Pine Taproom',
    'Wick House Bar',
    'Westbridge Taproom',
    'The Gilded Rail',
    'Oak Street Cellar',
    'Halyard Cocktail Bar',
    'Little Fathom',
    'Kiln House Lounge',
    'Vesper Room',
    'Bramble Court',
    'Iron Wharf Saloon',
    'Maple Rye House',
    'South Station Bar',
    'The Quiet Cask',
    'Elm Room',
]

VENDORS = [
    'Red Lantern Distributing',
    'Millwork Beverage House',
    'County Line Provisions',
    'Glasshouse Wholesale Co',
    'Fairwick Bottling Group',
    'Fork Vine Foods',
    'Eastwharf Beverage Co',
    'Brothers Row Supply',
    'North Pier Wholesale',
    'Lamp Street Provisions',
    'Ledger Lane Beverage',
    'Pond Street Goods',
]

POOLS = {
    'liquor': [
        'Marrow Bourbon 750ml',
        'Kessler Rye 1L',
        'Northline Vodka 1L',
        'Pellam Blanco Tequila 750ml',
        'Harrow Dark Rum 750ml',
        'Cinder Scotch 750ml',
        'Bramble Aperitif 750ml',
        'Lowrey Triple Sec 1L',
        'Fennel Amaro 750ml',
        'Quiet Hill Cognac 750ml',
        'Sable Irish Whiskey 750ml',
        'Orchard Gin 750ml',
    ],
    'wine': [
        'House Red Liter',
        'House White Liter',
        'Cava Split 187ml',
        'Sweet Vermouth 750ml',
        'Rose Bottle 750ml',
        'Port Style 750ml',
    ],
    'beer': [
        'Mill Lager Bottle',
        'Pier Pilsner Bottle',
        'Mill Stout Can',
        'Wheat Ale Bottle',
    ],
    'mixer': [
        'Tonic Water 1L',
        'Soda Water 1L',
        'Orange Juice 1L',
        'Ginger Soda 200ml',
        'Cane Syrup 1L',
        'Cranberry Juice 1L',
        'Cola Syrup 1L',
    ],
    'supply': [
        'Rail Towels',
        'Paper Straws',
        'Birch Stirrers',
        'Cocktail Olives',
        'Citrus Wheels Tub',
        'Well Salt',
        'Olive Brine Cups',
        'Linen Napkins',
        'Pick Sticks',
        'Cedar Bitters Bottle',
    ],
}

PACKS = {
    'liquor': (6, 12),
    'wine': (6, 12),
    'beer': (12, 24),
    'mixer': (6, 12),
    'supply': (1, 6, 10, 12, 24),
}

RANGES = {
    'liquor': (1450, 5200),
    'wine': (800, 2600),
    'beer': (150, 450),
    'mixer': (200, 900),
    'supply': (25, 375),
}

PLANS = [
    [('liquor', 'order'), ('liquor', 'requisition'), ('supply', 'order'), ('supply', 'requisition'), ('wine', 'none_high'), ('mixer', 'both')],
    [('liquor', 'exact'), ('wine', 'requisition'), ('beer', 'order'), ('supply', 'requisition'), ('mixer', 'both'), ('supply', 'none_full')],
    [('liquor', 'both'), ('liquor', 'order'), ('beer', 'requisition'), ('mixer', 'requisition'), ('supply', 'order'), ('wine', 'none_high')],
    [('wine', 'order'), ('liquor', 'requisition'), ('mixer', 'both'), ('supply', 'requisition'), ('beer', 'none_full'), ('supply', 'exact')],
    [('liquor', 'order'), ('beer', 'both'), ('wine', 'requisition'), ('supply', 'order'), ('mixer', 'requisition'), ('supply', 'none_high')],
    [('liquor', 'requisition'), ('liquor', 'exact'), ('mixer', 'order'), ('supply', 'both'), ('wine', 'none_full'), ('beer', 'requisition')],
    [('liquor', 'both'), ('wine', 'order'), ('beer', 'none_high'), ('supply', 'requisition'), ('mixer', 'order'), ('supply', 'requisition')],
    [('liquor', 'order'), ('beer', 'requisition'), ('wine', 'both'), ('mixer', 'none_full'), ('supply', 'order'), ('supply', 'exact')],
    [('liquor', 'exact'), ('liquor', 'requisition'), ('mixer', 'both'), ('supply', 'order'), ('beer', 'none_high'), ('wine', 'order')],
    [('beer', 'order'), ('wine', 'requisition'), ('liquor', 'both'), ('supply', 'requisition'), ('mixer', 'exact'), ('supply', 'none_full')],
]

STATIONS = [
    'main well',
    'service bar',
    'upstairs rail',
    'lobby counter',
    'banquet bar',
    'roof rail',
    'library nook',
    'courtyard well',
    'oyster counter',
    'late rail',
]


class Draw:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def bits(self):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        return int.from_bytes(digest, 'big')

    def integer(self, lo, hi):
        return lo + self.bits() % (hi - lo + 1)

    def pick(self, seq):
        return seq[self.bits() % len(seq)]


def shuffled(draw, seq):
    items = list(seq)
    i = len(items) - 1
    while i > 0:
        j = draw.bits() % (i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def choose_text(draw, options, blocked):
    allowed = []
    for option in options:
        if all(option not in other and other not in option for other in blocked):
            allowed.append(option)
    if not allowed:
        allowed = list(options)
    return draw.pick(allowed)


def counts(draw, role, pack):
    if role == 'none_high':
        reorder = draw.integer(2, 7)
        on_hand = reorder + draw.integer(1, 4)
        par = on_hand + draw.integer(2, 9)
        store = draw.integer(0, 12)
    elif role == 'none_full':
        on_hand = draw.integer(1, 8)
        reorder = on_hand + draw.integer(0, 4)
        par = draw.integer(0, on_hand)
        store = draw.integer(0, 10)
    elif role == 'requisition':
        reorder = draw.integer(1, 8)
        if draw.integer(0, 1) == 0:
            on_hand = reorder
        else:
            on_hand = draw.integer(0, reorder)
        need = draw.integer(1, 8)
        par = on_hand + need
        store = need + draw.integer(1, 7)
    elif role == 'order':
        reorder = draw.integer(1, 8)
        on_hand = draw.integer(0, reorder)
        store = 0
        if pack == 1:
            left = draw.integer(1, 8)
        else:
            left = draw.integer(1, 2) * pack + draw.integer(1, pack - 1)
        par = on_hand + left
    elif role == 'both':
        reorder = draw.integer(1, 8)
        on_hand = draw.integer(0, reorder)
        store = draw.integer(1, 6)
        if pack == 1:
            left = draw.integer(1, 6)
        else:
            left = draw.integer(0, 2) * pack + draw.integer(1, pack - 1)
        par = on_hand + store + left
    elif role == 'exact':
        reorder = draw.integer(1, 6)
        on_hand = reorder
        store = 0
        par = on_hand + draw.integer(1, 3) * pack
    else:
        raise RuntimeError(role)
    return on_hand, reorder, par, store


def choose_price(draw, kind, used):
    lo, hi = RANGES[kind]
    cents = draw.integer(lo, hi)
    cents -= cents % 25
    if cents < 25:
        cents = 25
    if cents % 100 == 0 and (cents // 100) in used:
        cents += 25
    text = f'{cents // 100}.{cents % 100:02d}'
    return float(text), text


def build_items(draw, bar, plan):
    v1 = choose_text(draw, VENDORS, [bar])
    v2 = choose_text(draw, VENDORS, [bar, v1])
    v3 = choose_text(draw, VENDORS, [bar, v1, v2])
    vendors = [v1, v2, v3]
    used = []
    items = []
    for i, (kind, role) in enumerate(plan):
        vendor = vendors[i % 3]
        blocked = [bar, vendor, v1, v2, v3]
        blocked.extend(used)
        name = choose_text(draw, POOLS[kind], blocked)
        used.append(name)
        pack = draw.pick(PACKS[kind])
        on_hand, reorder, par, store = counts(draw, role, pack)
        price, price_text = choose_price(draw, kind, {on_hand, reorder, par, store, pack})
        items.append({
            'kind': kind,
            'name': name,
            'vendor': vendor,
            'on_hand': on_hand,
            'reorder_point': reorder,
            'par': par,
            'storeroom_stock': store,
            'pack_size': pack,
            'unit_price': price,
            'price_text': price_text,
        })
    return items


def spirits_first(items):
    head = [it for it in items if it['kind'] in ('liquor', 'wine', 'beer')]
    tail = [it for it in items if it['kind'] not in ('liquor', 'wine', 'beer')]
    return head + tail


def public_item(it):
    return {
        'name': it['name'],
        'vendor': it['vendor'],
        'on_hand': it['on_hand'],
        'reorder_point': it['reorder_point'],
        'par': it['par'],
        'storeroom_stock': it['storeroom_stock'],
        'pack_size': it['pack_size'],
        'unit_price': it['unit_price'],
    }


def cell(it, key):
    if key == 'price':
        return '$' + it['price_text']
    return str(it[key])


def frame(banner, blurb, station, bar, endword, body):
    lines = [banner, f'Venue: {bar}', f'Station: {station}', blurb]
    lines.extend(body)
    lines.append(f'{endword} {bar}.')
    return '\n'.join(lines)


def table(banner, blurb, station, bar, endword, columns, items, note=''):
    body = []
    if note:
        body.append(note)
    body.append(' / '.join(label for label, _key in columns))
    for it in items:
        body.append(' / '.join(cell(it, key) for _label, key in columns))
    return frame(banner, blurb, station, bar, endword, body)


def sections(banner, blurb, station, bar, endword, blocks, items, note=''):
    body = []
    if note:
        body.append(note)
    for title, columns in blocks:
        body.append(title)
        body.append(' / '.join(label for label, _key in columns))
        for it in items:
            body.append(' / '.join(cell(it, key) for _label, key in columns))
    return frame(banner, blurb, station, bar, endword, body)


def line_ticket(it):
    name = it['name']
    vendor = it['vendor']
    store = it['storeroom_stock']
    on_hand = it['on_hand']
    pack = it['pack_size']
    reorder = it['reorder_point']
    par = it['par']
    price = it['price_text']
    return (
        f'Ticket for {name} sold by {vendor}, storeroom {store}, '
        f'on hand {on_hand}, case pack {pack}, '
        f'reorder point {reorder}, par {par}, '
        f'unit price ${price}'
    )


def line_note(it):
    name = it['name']
    vendor = it['vendor']
    store = it['storeroom_stock']
    on_hand = it['on_hand']
    pack = it['pack_size']
    reorder = it['reorder_point']
    par = it['par']
    price = it['price_text']
    return (
        f'Counted {name} sold by {vendor} with case pack {pack}, '
        f'storeroom {store}, on hand {on_hand}, '
        f'par {par}, reorder point {reorder}, '
        f'unit price ${price}'
    )


def line_friday(it):
    name = it['name']
    vendor = it['vendor']
    store = it['storeroom_stock']
    on_hand = it['on_hand']
    pack = it['pack_size']
    reorder = it['reorder_point']
    par = it['par']
    price = it['price_text']
    return (
        f'Supplier {vendor} lists {name} at {price} dollars a bottle, '
        f'with par {par}, on hand {on_hand}, storeroom {store}, '
        f'case pack {pack}, reorder point {reorder}'
    )


def prose(banner, blurb, station, bar, endword, formatter, items):
    body = [formatter(it) for it in items]
    return frame(banner, blurb, station, bar, endword, body)


def render_0(bar, items, station):
    columns = [
        ('vendor', 'vendor'),
        ('product', 'name'),
        ('unit price', 'price'),
        ('case pack', 'pack_size'),
        ('storeroom', 'storeroom_stock'),
        ('par', 'par'),
        ('reorder point', 'reorder_point'),
        ('on hand', 'on_hand'),
    ]
    return table(
        'WELL BOOK PAGE',
        'Well book for the main liquor and supplies count. Rows run top to bottom.',
        station, bar, 'End of well book for', columns, items,
    )


def render_1(bar, items, station):
    columns = [
        ('product', 'name'),
        ('vendor', 'vendor'),
        ('storeroom', 'storeroom_stock'),
        ('case pack', 'pack_size'),
        ('unit price', 'price'),
        ('on hand', 'on_hand'),
        ('par', 'par'),
        ('reorder point', 'reorder_point'),
    ]
    return table(
        'SERVICE BAR CLOSE SHEET',
        'Service-bar close sheet. Liquor, wine, beer, mixers and dry supplies are all on this page. Top to bottom is the sheet order.',
        station, bar, 'End of close sheet for', columns, items,
    )


def render_2(bar, items, station):
    blocks = [
        ('RAIL CARD', [
            ('product', 'name'),
            ('vendor', 'vendor'),
            ('on hand', 'on_hand'),
            ('reorder point', 'reorder_point'),
            ('par', 'par'),
        ]),
        ('CAGE CARD', [
            ('product', 'name'),
            ('vendor', 'vendor'),
            ('storeroom', 'storeroom_stock'),
        ]),
        ('CASE PRICE CARD', [
            ('product', 'name'),
            ('vendor', 'vendor'),
            ('case pack', 'pack_size'),
            ('unit price', 'price'),
        ]),
    ]
    return sections(
        'RAIL CAGE AND CASE CARDS',
        'Three cards make one packet: the rail card, the cage card, and the vendor case card. The rail card top-to-bottom order is the sheet order; the other cards repeat it. Liquor and supplies are both listed.',
        station, bar, 'End of three-card packet for', blocks, items,
    )


def render_3(bar, items, station):
    return prose(
        'TRANSFER LINES FOR THE BUYER',
        'One transfer line per product, liquor and supplies together. Lines run top to bottom in sheet order.',
        station, bar, 'End of transfer lines for', line_ticket, items,
    )


def render_4(bar, items, station):
    columns = [
        ('product', 'name'),
        ('par', 'par'),
        ('vendor', 'vendor'),
        ('on hand', 'on_hand'),
        ('unit price', 'price'),
        ('storeroom', 'storeroom_stock'),
        ('case pack', 'pack_size'),
        ('reorder point', 'reorder_point'),
    ]
    return table(
        'UPSTAIRS RAIL CLIPBOARD',
        'Clipboard from the upstairs rail. Count liquor and bar supplies. Sheet order is top to bottom.',
        station, bar, 'End of upstairs clipboard for', columns, items,
        note='The penciled first pass was erased after a spill. This ink count stands.',
    )


def render_5(bar, items, station):
    columns = [
        ('product', 'name'),
        ('vendor', 'vendor'),
        ('on hand', 'on_hand'),
        ('unit price', 'price'),
        ('par', 'par'),
        ('case pack', 'pack_size'),
        ('reorder point', 'reorder_point'),
        ('storeroom', 'storeroom_stock'),
    ]
    return table(
        'SPIRITS REGISTER THEN DRY STORES',
        'Spirits and other liquor, wine and beer are printed before mixers and dry supplies. That printed order is the sheet order.',
        station, bar, 'End of spirits-and-stores sheet for', columns, items,
    )


def render_6(bar, items, station):
    return prose(
        'NIGHT LEAD CLOSE NOTE',
        'Close note from the night lead. One sentence per product, liquor and supplies, in sheet order.',
        station, bar, 'End of night-lead note for', line_note, items,
    )


def render_7(bar, items, station):
    columns = [
        ('vendor', 'vendor'),
        ('unit price', 'price'),
        ('case pack', 'pack_size'),
        ('product', 'name'),
        ('reorder point', 'reorder_point'),
        ('storeroom', 'storeroom_stock'),
        ('on hand', 'on_hand'),
        ('par', 'par'),
    ]
    return table(
        'BUYER COPY OF THE COUNT',
        'Buyer copy for liquor and supplies. Bottle price sits in its own column. Sheet order is top to bottom.',
        station, bar, 'End of buyer copy for', columns, items,
    )


def render_8(bar, items, station):
    blocks = [
        ('CAGE BIN CARD', [
            ('vendor', 'vendor'),
            ('product', 'name'),
            ('storeroom', 'storeroom_stock'),
        ]),
        ('VENDOR PRICE LEAF', [
            ('vendor', 'vendor'),
            ('case pack', 'pack_size'),
            ('unit price', 'price'),
            ('product', 'name'),
        ]),
        ('RAIL COUNT CARD', [
            ('vendor', 'vendor'),
            ('reorder point', 'reorder_point'),
            ('on hand', 'on_hand'),
            ('par', 'par'),
            ('product', 'name'),
        ]),
    ]
    return sections(
        'CAGE PRICE AND RAIL PACKET',
        'Cage card, then the price leaf, then the rail card. The cage card order is the sheet order; later cards repeat those products. Liquor and supplies share this packet.',
        station, bar, 'End of cage-price-rail packet for', blocks, items,
        note='The patio well is a different packet and is not listed here.',
    )


def render_9(bar, items, station):
    return prose(
        'FRIDAY LIQUOR AND SUPPLIES PACKET',
        'Friday packet for liquor and supplies. Each line is one product in sheet order.',
        station, bar, 'End of Friday packet for', line_friday, items,
    )


RENDERERS = [
    render_0,
    render_1,
    render_2,
    render_3,
    render_4,
    render_5,
    render_6,
    render_7,
    render_8,
    render_9,
]


def build_row(draw, index):
    bar = choose_text(draw, BARS, [])
    plan = shuffled(draw, PLANS[index % len(PLANS)])
    items = build_items(draw, bar, plan)
    if index % 10 == 5:
        items = spirits_first(items)
    text = RENDERERS[index % 10](bar, items, STATIONS[index % 10])
    facts = {'bar_name': bar, 'items': [public_item(it) for it in items]}
    return {
        'id': f'v-t918-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    draw = Draw(args.seed)
    index = 0
    while index < args.per_task:
        sys.stdout.write(json.dumps(build_row(draw, index), ensure_ascii=False) + '\n')
        index += 1


if __name__ == '__main__':
    main()
