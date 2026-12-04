import argparse
import hashlib
import json


BUILDINGS = [
    'Larkfield Public Library',
    'Westbrook Community Center',
    'Northpine Civic Hall',
    'Cedar Row Clinic',
    'Harbor Annex Workshop',
    'Millford Transit Barn',
    'Oak Street Senior Center',
    'Redcliff School Annex',
    'Pinegate Recreation Barn',
    'Southwell Courthouse',
    'Elm Yard Maintenance Shop',
    'Brighton Field House',
    'Quarry Hill Depot',
    'Maple Court Service Building',
    'Riverbend Assembly Hall',
]

SUPPLIES = [
    'Glass cleaner, gallon',
    'Disinfectant wipes',
    'Paper towel rolls',
    'Neutral floor cleaner',
    'Toilet tissue',
    'Hand soap, jug',
    'Can liners',
    'Microfiber cloths',
    'Cotton mop heads',
    'Scouring pads',
    'Urinal screens',
    'Bowl cleaner, quart',
    'Dust mop treatment',
    'Furniture polish',
    'Grout sponges',
    'Restroom deodorant blocks',
]

EQUIPMENT = [
    'Wet/dry vacuum',
    'Floor buffer',
    'Autoscrubber',
    'Upright vacuum',
    'Carpet extractor',
    'Pressure washer',
    'Backpack vacuum',
    'Battery burnisher',
    'Window squeegee',
    'Mop bucket',
    'Lobby dust mop',
    'Safety cones',
    'Wall washer',
    'Ride-on sweeper',
    'Tank vacuum',
]


def digest_int(seed, n):
    raw = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(raw, 'big')


def pick(seed, n, mod):
    return digest_int(seed, n) % mod


def ranged(seed, n, lo, hi):
    return lo + pick(seed, n, hi - lo + 1)


def cents_to_number(cents):
    cents = int(cents)
    whole, rem = divmod(cents, 100)
    if rem == 0:
        return whole
    text = f'{whole}.{rem:02d}'.rstrip('0')
    return json.loads(text)


def fmt_money(cents):
    cents = int(cents)
    whole, rem = divmod(cents, 100)
    return f'${whole}.{rem:02d}'


def line_cents(it):
    if it['on_hand'] > it['reorder_point']:
        return 0
    shortfall = it['par_level'] - it['on_hand']
    if shortfall <= 0:
        return 0
    pack = it['pack_size']
    cases = (shortfall + pack - 1) // pack
    return cases * it['price_cents']


def make_item(name, category, cue, on_hand, reorder, par, pack, price):
    pack = int(pack)
    if pack < 1:
        pack = 1
    reorder = int(reorder)
    par = int(par)
    on_hand = int(on_hand)
    if on_hand < 0:
        on_hand = 0
    if par <= reorder:
        par = reorder + pack
    price = int(price)
    if price < 100:
        price = 100
    return {
        'name': name,
        'category': category,
        'cue': cue,
        'on_hand': on_hand,
        'reorder_point': reorder,
        'par_level': par,
        'pack_size': pack,
        'price_cents': price,
    }


def money_supply(seed, n):
    price = ranged(seed, n, 650, 2899)
    if price % 100 == 0:
        price += 25
    return price


def money_equip(seed, n):
    return ranged(seed, n, 150, 1750) * 100


def boost_line(it, min_cents, step):
    guard = 0
    while line_cents(it) < min_cents and guard < 400:
        before = line_cents(it)
        it['price_cents'] += step
        guard += 1
        if line_cents(it) <= before:
            break


def force_gap(low, high):
    guard = 0
    while line_cents(high) < line_cents(low) + 800 and guard < 80:
        before = line_cents(high)
        high['price_cents'] += 500
        guard += 1
        if line_cents(high) <= before:
            break


def needed_items(items):
    out = []
    for it in items:
        if it['on_hand'] <= it['reorder_point'] and line_cents(it) > 0:
            out.append(it)
    return out


def price_set(items):
    found = set()
    for it in items:
        found.add(it['price_cents'])
    return found


def approval_above(items, seed, n):
    top = 0
    for it in needed_items(items):
        amount = line_cents(it)
        if amount > top:
            top = amount
    prices = price_set(items)
    approval = ((top // 100) + 1 + ranged(seed, n, 1, 18)) * 100
    guard = 0
    while approval in prices and guard < 25:
        approval += 100
        guard += 1
    return approval


def approval_below(items, seed, n):
    for it in needed_items(items):
        step = 100 if it['price_cents'] % 100 == 0 else 25
        boost_line(it, 6000, step)
    bot = None
    for it in needed_items(items):
        amount = line_cents(it)
        if bot is None or amount < bot:
            bot = amount
    prices = price_set(items)
    options = []
    dollar = 20
    hi_dollar = (bot - 1) // 100
    while dollar <= hi_dollar:
        cents = dollar * 100
        if cents not in prices and cents < bot:
            options.append(cents)
        dollar += 1
    if options:
        return options[pick(seed, n, len(options))]
    approval = ((bot - 1) // 100) * 100
    guard = 0
    while (approval in prices or approval >= bot or approval <= 0) and guard < 30:
        approval -= 100
        guard += 1
    if approval <= 0 or approval >= bot:
        approval = bot - 100
        if approval < 100:
            approval = 100
    return approval


def approval_between(items, seed, n):
    guard = 0
    while guard < 40:
        lo = None
        hi = None
        for it in needed_items(items):
            amount = line_cents(it)
            if lo is None or amount < lo:
                lo = amount
            if hi is None or amount > hi:
                hi = amount
        prices = price_set(items)
        options = []
        approval = ((lo // 100) + 1) * 100
        while approval < hi:
            if approval not in prices:
                options.append(approval)
            approval += 100
        if options:
            return options[pick(seed, n, len(options))]
        rich = None
        for it in needed_items(items):
            if rich is None or line_cents(it) > line_cents(rich):
                rich = it
        rich['price_cents'] += 500
        guard += 1
    lo = None
    for it in needed_items(items):
        amount = line_cents(it)
        if lo is None or amount < lo:
            lo = amount
    return lo + 1


def approval_equal(target, items):
    prices = price_set(items)
    guard = 0
    while guard < 20:
        total = line_cents(target)
        if total > 0 and total not in prices:
            return total
        target['par_level'] += target['pack_size']
        guard += 1
    return line_cents(target)


def ndiv_pack(shortfall, seed, n):
    cands = []
    pack = 2
    while pack <= 8:
        if shortfall % pack != 0:
            cands.append(pack)
        pack += 1
    if not cands:
        pack = 3
        if shortfall % pack == 0:
            return 5
        return pack
    return cands[pick(seed, n, len(cands))]


def take_names(seed, i, pool, k, salt):
    order = list(range(len(pool)))
    order.sort(key=lambda j: (digest_int(seed, salt + i * 250 + j), j))
    names = []
    for idx in order[:k]:
        names.append(pool[idx])
    return names


def cues_for(i):
    if i % 2 == 0:
        return 'supplies', 'equipment'
    return 'consumable', 'durable'


def short_supply(name, cue, seed, b, mode, pack_mode):
    reorder = ranged(seed, b, 6, 16)
    if mode == 'zero':
        on_hand = 0
    elif mode == 'equal':
        on_hand = reorder
    else:
        on_hand = ranged(seed, b + 1, 0, reorder - 1)
    if pack_mode == 'one':
        pack = 1
        par = reorder + ranged(seed, b + 2, 2, 6)
    elif pack_mode == 'div':
        pack = ranged(seed, b + 2, 2, 6)
        mult = ranged(seed, b + 3, 2, 5)
        par = reorder + pack * mult
    else:
        par = reorder + ranged(seed, b + 2, 3, 14)
        shortfall = par - on_hand
        pack = ndiv_pack(shortfall, seed, b + 3)
        if shortfall % pack == 0:
            par += 1
    price = money_supply(seed, b + 4)
    return make_item(name, 'supply', cue, on_hand, reorder, par, pack, price)


def healthy_supply(name, cue, seed, b, just_above):
    reorder = ranged(seed, b, 5, 18)
    par = reorder + ranged(seed, b + 1, 3, 12)
    if just_above:
        on_hand = reorder + 1
    else:
        on_hand = reorder + 1 + ranged(seed, b + 2, 0, 5)
    pack = ranged(seed, b + 3, 2, 12)
    price = money_supply(seed, b + 4)
    return make_item(name, 'supply', cue, on_hand, reorder, par, pack, price)


def short_equip(name, cue, seed, b, mode, pack_mode):
    reorder = ranged(seed, b, 1, 4)
    if mode == 'zero':
        on_hand = 0
    elif mode == 'equal':
        on_hand = reorder
    elif reorder == 1:
        on_hand = 0
    else:
        on_hand = ranged(seed, b + 1, 0, reorder - 1)
    if pack_mode == 'one':
        pack = 1
        par = reorder + ranged(seed, b + 2, 2, 5)
    else:
        par = reorder + ranged(seed, b + 2, 2, 8)
        shortfall = par - on_hand
        pack = ndiv_pack(shortfall, seed, b + 3)
        if shortfall % pack == 0:
            par += 1
    price = money_equip(seed, b + 4)
    return make_item(name, 'equipment', cue, on_hand, reorder, par, pack, price)


def healthy_equip(name, cue, seed, b, overstock):
    reorder = ranged(seed, b, 1, 3)
    par = reorder + ranged(seed, b + 1, 1, 3)
    if overstock:
        on_hand = par + ranged(seed, b + 2, 1, 6)
    else:
        on_hand = reorder + 1 + ranged(seed, b + 2, 0, 4)
    pack = 1
    price = money_equip(seed, b + 3)
    return make_item(name, 'equipment', cue, on_hand, reorder, par, pack, price)


def build_items(seed, i):
    sup_cue, eq_cue = cues_for(i)
    b = 8000 + i * 500
    snames = take_names(seed, i, SUPPLIES, 2, 20000)
    enames = take_names(seed, i, EQUIPMENT, 2, 40000)
    kind = i % 10
    if kind == 0:
        items = [
            short_supply(snames[0], sup_cue, seed, b + 20, 'below', 'ndiv'),
            healthy_equip(enames[0], eq_cue, seed, b + 40, False),
        ]
        approval = approval_above(items, seed, b + 90)
    elif kind == 1:
        items = [
            short_equip(enames[0], eq_cue, seed, b + 20, 'zero', 'one'),
            healthy_equip(enames[1], eq_cue, seed, b + 40, False),
        ]
        approval = approval_equal(items[0], items)
    elif kind == 2:
        items = [
            short_supply(snames[0], sup_cue, seed, b + 20, 'equal', 'div'),
            short_equip(enames[0], eq_cue, seed, b + 40, 'equal', 'one'),
        ]
        force_gap(items[0], items[1])
        approval = approval_between(items, seed, b + 90)
    elif kind == 3:
        items = [
            healthy_supply(snames[0], sup_cue, seed, b + 20, True),
            short_equip(enames[0], eq_cue, seed, b + 40, 'equal', 'one'),
        ]
        approval = approval_equal(items[1], items)
    elif kind == 4:
        items = [
            healthy_equip(enames[0], eq_cue, seed, b + 20, True),
            healthy_supply(snames[0], sup_cue, seed, b + 40, False),
            short_supply(snames[1], sup_cue, seed, b + 60, 'below', 'ndiv'),
        ]
        approval = approval_below(items, seed, b + 90)
    elif kind == 5:
        items = [
            short_equip(enames[0], eq_cue, seed, b + 20, 'equal', 'ndiv'),
            short_supply(snames[0], sup_cue, seed, b + 40, 'equal', 'div'),
        ]
        force_gap(items[1], items[0])
        approval = approval_between(items, seed, b + 90)
    elif kind == 6:
        items = [
            short_supply(snames[0], sup_cue, seed, b + 20, 'below', 'ndiv'),
            short_equip(enames[0], eq_cue, seed, b + 40, 'equal', 'one'),
            short_supply(snames[1], sup_cue, seed, b + 60, 'equal', 'div'),
        ]
        approval = approval_below(items, seed, b + 90)
    elif kind == 7:
        items = [
            healthy_supply(snames[0], sup_cue, seed, b + 20, False),
            healthy_equip(enames[0], eq_cue, seed, b + 40, False),
            healthy_supply(snames[1], sup_cue, seed, b + 60, True),
            short_equip(enames[1], eq_cue, seed, b + 80, 'zero', 'one'),
        ]
        approval = approval_below(items, seed, b + 90)
    elif kind == 8:
        items = [
            healthy_supply(snames[0], sup_cue, seed, b + 20, False),
            short_supply(snames[1], sup_cue, seed, b + 40, 'zero', 'ndiv'),
        ]
        approval = approval_above(items, seed, b + 90)
    else:
        items = [
            healthy_supply(snames[0], sup_cue, seed, b + 20, True),
            healthy_equip(enames[0], eq_cue, seed, b + 40, False),
            short_supply(snames[1], sup_cue, seed, b + 60, 'below', 'one'),
        ]
        approval = approval_above(items, seed, b + 90)
    return approval, items


def unpack(it):
    name = it['name']
    cue = it['cue']
    on_hand = it['on_hand']
    reorder = it['reorder_point']
    par = it['par_level']
    pack = it['pack_size']
    price = fmt_money(it['price_cents'])
    return name, cue, on_hand, reorder, par, pack, price


def render(kind, building, approval, items):
    money = fmt_money(approval)
    lines = [building]
    if kind == 0:
        lines.append('Night shift count for cleaning and maintenance duties.')
        lines.append('Main custodial closet.')
        lines.append(f'A requisition line needs manager sign-off at {money} or above.')
        lines.append('')
        for it in items:
            name, cue, on_hand, reorder, par, pack, price = unpack(it)
            lines.append('Bin card')
            lines.append('Keep this card with the bin.')
            lines.append(f'Item: {name}')
            lines.append(f'Class: {cue}')
            lines.append(f'On hand: {on_hand}')
            lines.append(f'Reorder point: {reorder}')
            lines.append(f'Par level: {par}')
            lines.append(f'Units in a case: {pack}')
            lines.append(f'Case price: {price}')
            lines.append('')
        lines.append('End of bin cards.')
    elif kind == 1:
        lines.append('Janitor closet count sheet.')
        lines.append('Loading dock cage.')
        lines.append('Prepared for cleaning and maintenance duties.')
        lines.append(f'Any single line at {money} or higher must wait for the manager.')
        lines.append('')
        for it in items:
            name, cue, on_hand, reorder, par, pack, price = unpack(it)
            lines.append('Stock row')
            lines.append('Counted in the cage.')
            lines.append(name)
            lines.append(f'Case price {price}')
            lines.append(f'Case size {pack}')
            lines.append(f'Par {par}')
            lines.append(f'Reorder {reorder}')
            lines.append(f'Count {on_hand}')
            lines.append(f'Kind {cue}')
            lines.append('')
        lines.append('End of closet count.')
    elif kind == 2:
        lines.append('Memorandum')
        lines.append('To the purchasing desk')
        lines.append('From the custodial lead')
        lines.append('Subject: purchasing backup for cleaning and maintenance duties.')
        lines.append(f'The manager reviews each line of {money} or more.')
        lines.append('Walk notes')
        lines.append('')
        for it in items:
            name, cue, on_hand, reorder, par, pack, price = unpack(it)
            lines.append(f'{name} is filed as {cue}.')
            lines.append(f'Shelf count is {on_hand}.')
            lines.append(f'The reorder mark is {reorder}.')
            lines.append(f'Fill target is {par}.')
            lines.append(f'Units in one full case: {pack}.')
            lines.append(f'Case cost: {price}.')
            lines.append('')
        lines.append('End of memorandum.')
    elif kind == 3:
        lines.append('Work order packet')
        lines.append('Service corridor cage.')
        lines.append('Duties on this packet: cleaning and maintenance duties.')
        lines.append(f'Hold any line that reaches {money} or above for manager sign-off.')
        lines.append('')
        for it in items:
            name, cue, on_hand, reorder, par, pack, price = unpack(it)
            lines.append('Register row')
            lines.append('Entered from the work order packet.')
            lines.append(f'Hand count {on_hand}')
            lines.append(f'Description {name}')
            lines.append(f'Fill to {par}')
            lines.append(f'Tag {cue}')
            lines.append(f'Pack units {pack}')
            lines.append(f'Full case cost {price}')
            lines.append(f'Trigger {reorder}')
            lines.append('')
        lines.append('End of work order packet.')
    elif kind == 4:
        lines.append('Cage inspection')
        lines.append('Receiving cage.')
        lines.append('Purpose: cleaning and maintenance duties.')
        lines.append(f'Manager sign-off starts when a line is {money} or above.')
        lines.append('')
        for it in items:
            name, cue, on_hand, reorder, par, pack, price = unpack(it)
            lines.append('Stock block')
            lines.append('Read off the shelf label.')
            lines.append(f'Kind of goods: {cue}')
            lines.append(f'Description column: {name}')
            lines.append(f'Price of one case: {price}')
            lines.append(f'How many to a case: {pack}')
            lines.append(f'Par fill: {par}')
            lines.append(f'Reorder if this low: {reorder}')
            lines.append(f'Counted today: {on_hand}')
            lines.append('')
        lines.append('End of cage inspection.')
    elif kind == 5:
        lines.append('Storeroom export')
        lines.append('East wing closet.')
        lines.append('Supports cleaning and maintenance duties.')
        lines.append('Codebook: kind is the stock class, on_hand is the units counted, reorder_at is the reorder point, par_fill is the target stock, per_case is the units in one case, case_cost is the price of one full case.')
        lines.append(f'Manager sign-off is required at {money} or above.')
        lines.append('name, kind, case_cost, per_case, par_fill, reorder_at, on_hand')
        q = chr(34)
        for it in items:
            name, cue, on_hand, reorder, par, pack, price = unpack(it)
            bits = [q + name + q, cue, price, str(pack), str(par), str(reorder), str(on_hand)]
            lines.append(', '.join(bits))
        lines.append('End of export.')
    elif kind == 6:
        lines.append('Facilities closet log')
        lines.append('Pool deck closet.')
        lines.append('Crew assignment: cleaning and maintenance duties.')
        lines.append(f'A line of {money} or above needs the manager.')
        lines.append('')
        for it in items:
            name, cue, on_hand, reorder, par, pack, price = unpack(it)
            lines.append('Entry')
            lines.append('Copied from the bin tag.')
            lines.append(f'Name on the bin: {name}')
            lines.append(f'Units now: {on_hand}')
            lines.append(f'Marked: {cue}')
            lines.append(f'Order again at: {reorder}')
            lines.append(f'Cost per case: {price}')
            lines.append(f'Restock up to: {par}')
            lines.append(f'Pieces in the case: {pack}')
            lines.append('')
        lines.append('End of closet log.')
    elif kind == 7:
        lines.append('Vendor price book stapled to the cage tally')
        lines.append('Workshop cage.')
        lines.append('Covers cleaning and maintenance duties.')
        lines.append(f'Manager signature on lines of {money} and up.')
        lines.append('')
        for it in items:
            name, cue, on_hand, reorder, par, pack, price = unpack(it)
            lines.append('Book line')
            lines.append('Matched to the vendor page.')
            lines.append(f'Vendor case price {price}')
            lines.append(name)
            lines.append(f'Sold as {pack} per case')
            lines.append(f'Class word: {cue}')
            lines.append(f'Tally count {on_hand}')
            lines.append(f'Tally par {par}')
            lines.append(f'Tally reorder {reorder}')
            lines.append('')
        lines.append('End of price book.')
    elif kind == 8:
        lines.append('Shift handover')
        lines.append('Lobby closet.')
        lines.append('Outgoing crew finished cleaning and maintenance duties.')
        lines.append(f'Manager sign-off begins at {money} or above.')
        lines.append('Closet check')
        lines.append('')
        for it in items:
            name, cue, on_hand, reorder, par, pack, price = unpack(it)
            lines.append(f'Look at {name}.')
            lines.append(f'File it as {cue}.')
            lines.append(f'Shelf quantity {on_hand}')
            lines.append(f'Reorder point {reorder}')
            lines.append(f'Par quantity {par}')
            lines.append(f'Units per case {pack}')
            lines.append(f'Case cost {price}')
            lines.append('')
        lines.append('End of handover.')
    else:
        lines.append('Par sheet for the custodial crew')
        lines.append('Garage closet.')
        lines.append('Work type: cleaning and maintenance duties.')
        lines.append(f'Lines of {money} or above need manager sign-off.')
        lines.append('Posted on the par sheet.')
        lines.append('ITEM ~ KIND ~ SHELF QTY ~ REORDER QTY ~ PAR QTY ~ CASE QTY ~ CASE COST')
        for it in items:
            name, cue, on_hand, reorder, par, pack, price = unpack(it)
            lines.append(f'{name} ~ {cue} ~ {on_hand} ~ {reorder} ~ {par} ~ {pack} ~ {price}')
        lines.append('End of par sheet.')
    nl = chr(10)
    return nl.join(lines).rstrip() + nl


def building_for(seed, i):
    order = list(range(len(BUILDINGS)))
    order.sort(key=lambda j: (digest_int(seed, 60000 + j), j))
    return BUILDINGS[order[i % len(BUILDINGS)]]


def public_item(it):
    return {
        'name': it['name'],
        'category': it['category'],
        'on_hand': it['on_hand'],
        'reorder_point': it['reorder_point'],
        'par_level': it['par_level'],
        'pack_size': it['pack_size'],
        'case_price': cents_to_number(it['price_cents']),
    }


def build_row(seed, i):
    approval, items = build_items(seed, i)
    building = building_for(seed, i)
    text = render(i % 10, building, approval, items)
    facts_items = []
    for it in items:
        facts_items.append(public_item(it))
    return {
        'id': f'v-t927-{i:02d}',
        'sample_no': 927,
        'input': text,
        'facts': {
            'building': building,
            'approval_limit': cents_to_number(approval),
            'items': facts_items,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    i = 0
    while i < args.per_task:
        print(json.dumps(build_row(args.seed, i)))
        i += 1


if __name__ == '__main__':
    main()
