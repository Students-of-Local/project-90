"""Blind validation cases for in-house inventory transfer forms."""
import argparse
import hashlib
import json


ITEMS = [
    ('BRG-204', 'bearing'),
    ('SHF-310', 'shaft'),
    ('VLV-88', 'valve'),
    ('GSK-17', 'gasket'),
    ('PIN-440', 'pin'),
    ('RDR-19', 'reducer'),
    ('CPL-73', 'coupling'),
    ('WSH-301', 'washer'),
    ('HUB-250', 'hub'),
    ('NUT-55', 'nut'),
]
NOUN = {code: noun for code, noun in ITEMS}
LOCS = [
    'Kiln Room',
    'Saw Corner',
    'Hose Loft',
    'Pump Deck',
    'Paint Booth',
    'Crate Yard',
    'Tool Crib',
    'Mill Aisle',
    'Weld Bay',
    'North Bin',
    'Repair Shop',
    'Gear Loft',
    'Rivet Bench',
    'Finish Rack',
    'Spare Cage',
    'Clay Shed',
]
COSTS = [1.25, 2.5, 3.75, 4.5, 6.25, 7.5, 8.5, 9.25, 11.5, 13.75, 15.25, 18.75, 24.5, 31.25]
CUES = {
    'raw_materials': ['Raw Materials', 'RM', 'raw stock'],
    'work_in_process': ['WIP', 'Work in Process', 'work-in-process'],
    'finished_goods': ['Finished Goods', 'FG', 'finished stock'],
}
PREFIXES = ['MV', 'SL', 'HK', 'QR', 'WN', 'PD', 'JB', 'CX', 'LF', 'YT']
MARKS = ['amber', 'birch', 'cedar', 'dune', 'elm', 'flint', 'grove', 'hazel', 'iris', 'juniper']
TAILS = [
    'northworks plant stores jacket bookkeeping desk copy',
    'river mill ledger packet clerk support sheet',
    'night window handover binder shop folder',
    'cage terminal grid export book archive',
    'traveler pallet sheet count clip page',
    'index card stack crib drawer sleeve',
    'slash register stores control binder spine',
    'mail packet accounting inbox tray copy',
    'driver clip master stub plant file',
    'route chart booking key plant copy',
]
HEADS = [
    'NORTHWORKS TRANSFER JACKET {batch} mark {mark}. Stamp the book copy after the tickets and do not renumber the haul list.',
    'RIVER MILL BOOKKEEPER PACKET {batch} mark {mark}. Class words sit beside each place and the lines below are the tickets to book.',
    'NIGHT SHIFT HANDOVER {batch} mark {mark}. Ink is light at the margin. Read the dark figures and keep the call order.',
    'CAGE TERMINAL EXPORT {batch} mark {mark}. Fields are separated by semicolons and are not in master file order.',
    'INTERNAL HAUL TRAVELER {batch} mark {mark}. The pallet sheet rides with the load and the count clips sit with it.',
    'CRIB INDEX STACK {batch} mark {mark}. Cards were pulled as they sat in the drawer, not in alphabetical order.',
    'STORES SLASH REGISTER {batch} mark {mark}. Slashes separate fields. Only counted bins are on this sheet.',
    'MAIL TO COST ACCOUNTING {batch} mark {mark}. Book the tickets in the order written. The class words are the account key.',
    'BIN TICKET CLIP {batch} mark {mark}. The driver called these tickets in the order stacked here.',
    'ROUTE LIST AND ACCOUNT CHART {batch} mark {mark}. The route is the movement order and the chart is the booking key.',
]
ENDS = [
    'End of transfer jacket. Book copy stays in the plant file.',
    'End of distribution packet. Tickets above are the ones to book.',
    'End of handover. Stacked order is the call order.',
    'End of grid export. Semicolon rows are the source.',
    'End of traveler. Haul lines follow the sheet order.',
    'End of card stack. Drawer order is the order kept.',
    'End of slash register. Counted bins only.',
    'End of mail packet. Leave the class words as printed.',
    'End of ticket clip. Stack order is the call order.',
    'End of route list. Chart words are the booking key.',
]
TITLES = [
    {'moves': 'HAUL TICKETS IN CALL ORDER', 'items': 'PART CARDS', 'locs': 'PLACE BOOKINGS', 'bals': 'OPENING COUNT SLIPS'},
    {'moves': 'TICKETS FOR THE JOURNAL', 'items': 'CATALOG STUBS', 'locs': 'ACCOUNT MAP', 'bals': 'BIN FIGURES AT OPEN'},
    {'moves': 'CALLED MOVES THIS SHIFT', 'items': 'CRIB CARDS', 'locs': 'SHOP STAMPS', 'bals': 'NIGHT COUNTS'},
    {'moves': 'GRID MOVE ROWS', 'items': 'GRID CATALOG ROWS', 'locs': 'GRID PLACE ROWS', 'bals': 'GRID COUNT ROWS'},
    {'moves': 'PALLET TICKETS', 'items': 'TRAVELER PARTS', 'locs': 'CLASS STAMPS', 'bals': 'CLIPPED COUNTS'},
    {'moves': 'SLIPS IN DRAWER ORDER', 'items': 'PART INDEX', 'locs': 'PLACE INDEX', 'bals': 'COUNT INDEX'},
    {'moves': 'REGISTER MOVE LINES', 'items': 'REGISTER PART LINES', 'locs': 'REGISTER PLACE LINES', 'bals': 'REGISTER COUNT LINES'},
    {'moves': 'TICKETS IN THE MAIL', 'items': 'STUBS IN THE MAIL', 'locs': 'BOOKING LINES', 'bals': 'COUNTS IN THE MAIL'},
    {'moves': 'DRIVER CALLS', 'items': 'MASTER STUBS', 'locs': 'PLACE STUBS', 'bals': 'BIN TICKETS'},
    {'moves': 'ROUTE LINES', 'items': 'CHART PARTS', 'locs': 'CHART PLACES', 'bals': 'ROUTE COUNTS'},
]
ORDERS = [
    ['moves', 'items', 'locs', 'bals'],
    ['locs', 'bals', 'items', 'moves'],
    ['items', 'moves', 'bals', 'locs'],
    ['bals', 'items', 'moves', 'locs'],
    ['locs', 'items', 'moves', 'bals'],
    ['moves', 'bals', 'locs', 'items'],
    ['items', 'locs', 'bals', 'moves'],
    ['bals', 'moves', 'items', 'locs'],
    ['moves', 'locs', 'items', 'bals'],
    ['locs', 'moves', 'bals', 'items'],
]


def _no_overlap(values):
    for i, left in enumerate(values):
        for right in values[i + 1:]:
            if left in right or right in left:
                raise RuntimeError('overlapping name')


_no_overlap([code for code, _noun in ITEMS])
_no_overlap(LOCS)


def _mix(seed, n, step):
    base = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    return hashlib.sha256(base + step.to_bytes(4, 'big')).digest()


class Bag:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.step = 0

    def _digest(self):
        raw = _mix(self.seed, self.n, self.step)
        self.step += 1
        return raw

    def num(self, lo, hi):
        span = hi - lo + 1
        val = int.from_bytes(self._digest()[:4], 'big')
        return lo + (val % span)

    def pick(self, seq):
        return seq[self.num(0, len(seq) - 1)]

    def take(self, seq, k):
        pool = list(seq)
        chosen = []
        for _ in range(k):
            chosen.append(pool.pop(self.num(0, len(pool) - 1)))
        return chosen


def money(value):
    return f'{value:.2f}'.rstrip('0').rstrip('.')


def new_item(bag, pair):
    code, _noun = pair
    return {
        'item_code': code,
        'unit_cost': bag.pick(COSTS),
        'reorder_point': bag.num(4, 20),
    }


def pick_items(bag, k):
    return [new_item(bag, pair) for pair in bag.take(ITEMS, k)]


def pick_locs(bag, classes):
    names = bag.take(LOCS, len(classes))
    return [{'location': name, 'account_class': cls} for name, cls in zip(names, classes)]


def bal(item, loc, qty):
    return {'item_code': item['item_code'], 'location': loc['location'], 'on_hand': int(qty)}


def mov(ref, item, src, dst, qty):
    return {
        'move_ref': ref,
        'item_code': item['item_code'],
        'from_location': src['location'],
        'to_location': dst['location'],
        'qty': int(qty),
    }


def ref_list(idx, count):
    prefix = PREFIXES[idx % 10]
    start = 3 + (idx % 5)
    step = 2 + (idx % 3)
    return [f'{prefix}-{start + i * step:02d}' for i in range(count)]


def scenario(idx, bag):
    kind = idx % 10
    # Cross-class post stays above reorder; same-class post lands on it.
    if kind == 0:
        items = pick_items(bag, 2)
        locs = pick_locs(bag, ['raw_materials', 'work_in_process', 'finished_goods', 'raw_materials'])
        first, second = items
        rm, wip, _fg, rm2 = locs
        rop_a = bag.num(6, 16)
        cushion = bag.num(6, 14)
        qty_a = bag.num(2, 8)
        on_a = rop_a + cushion + qty_a
        first['reorder_point'] = rop_a
        rop_b = bag.num(4, 14)
        qty_b = bag.num(3, 12)
        on_b = rop_b + qty_b
        second['reorder_point'] = rop_b
        refs = ref_list(idx, 2)
        bals = [bal(first, rm, on_a), bal(second, rm, on_b), bal(first, wip, bag.num(1, 6))]
        moves = [mov(refs[0], first, rm, wip, qty_a), mov(refs[1], second, rm, rm2, qty_b)]
    # A short request is held, then a smaller request from the same bin posts.
    elif kind == 1:
        items = pick_items(bag, 2)
        locs = pick_locs(bag, ['work_in_process', 'finished_goods', 'raw_materials'])
        first, second = items
        wip, fg, rm = locs
        on = bag.num(12, 24)
        hold = on + bag.num(2, 10)
        post = bag.num(1, on - 1)
        after = on - post
        first['reorder_point'] = after + bag.num(1, 5)
        second['reorder_point'] = bag.num(4, 16)
        refs = ref_list(idx, 2)
        bals = [bal(first, wip, on), bal(first, fg, bag.num(1, 8)), bal(second, rm, bag.num(6, 20))]
        moves = [mov(refs[0], first, wip, fg, hold), mov(refs[1], first, wip, fg, post)]
    # Two posts of one item; only the second leaves the source below reorder.
    elif kind == 2:
        items = pick_items(bag, 2)
        locs = pick_locs(bag, ['raw_materials', 'work_in_process', 'finished_goods'])
        first, second = items
        rm, wip, fg = locs
        rop = bag.num(10, 22)
        gap = bag.num(4, 10)
        drop = bag.num(2, 6)
        qty1 = bag.num(5, 12)
        after1 = rop + gap
        on = after1 + qty1
        qty2 = gap + drop
        first['reorder_point'] = rop
        refs = ref_list(idx, 2)
        bals = [bal(first, rm, on), bal(first, wip, bag.num(1, 5)), bal(second, fg, bag.num(8, 18))]
        moves = [mov(refs[0], first, rm, wip, qty1), mov(refs[1], first, rm, wip, qty2)]
    # Request equals the whole bin and still posts; another item moves across classes.
    elif kind == 3:
        items = pick_items(bag, 2)
        locs = pick_locs(bag, ['raw_materials', 'work_in_process', 'finished_goods'])
        first, second = items
        rm, wip, fg = locs
        on = bag.num(8, 26)
        first['reorder_point'] = bag.num(1, 6)
        on2 = bag.num(20, 35)
        qty2 = bag.num(2, 6)
        second['reorder_point'] = bag.num(1, 4)
        refs = ref_list(idx, 2)
        bals = [bal(first, rm, on), bal(second, wip, on2)]
        moves = [mov(refs[0], first, rm, wip, on), mov(refs[1], second, wip, fg, qty2)]
    # The second issue posts only because the first receipt already landed.
    elif kind == 4:
        items = pick_items(bag, 2)
        locs = pick_locs(bag, ['raw_materials', 'work_in_process', 'finished_goods'])
        first, second = items
        rm, wip, fg = locs
        after_rm = bag.num(3, 9)
        leave = bag.num(1, 3)
        rop = max(after_rm, leave) + bag.num(1, 4)
        qty1 = bag.num(8, 16)
        on_rm = after_rm + qty1
        wip_open = bag.num(1, 4)
        qty2 = wip_open + qty1 - leave
        first['reorder_point'] = rop
        refs = ref_list(idx, 2)
        bals = [bal(first, rm, on_rm), bal(first, wip, wip_open), bal(second, fg, bag.num(6, 16))]
        moves = [mov(refs[0], first, rm, wip, qty1), mov(refs[1], first, wip, fg, qty2)]
    # The item is stocked somewhere else; the named source bin was not counted.
    elif kind == 5:
        items = pick_items(bag, 2)
        locs = pick_locs(bag, ['raw_materials', 'work_in_process', 'finished_goods'])
        first, second = items
        rm, wip, fg = locs
        qty_hold = bag.num(2, 9)
        on_b = bag.num(18, 40)
        qty_b = bag.num(4, 9)
        after = on_b - qty_b
        second['reorder_point'] = max(1, after - bag.num(0, 3))
        refs = ref_list(idx, 2)
        bals = [bal(first, wip, bag.num(5, 15)), bal(second, fg, on_b)]
        moves = [mov(refs[0], first, rm, fg, qty_hold), mov(refs[1], second, fg, wip, qty_b)]
    # Two count lines for one bin; either line alone is short of the request.
    elif kind == 6:
        items = pick_items(bag, 2)
        locs = pick_locs(bag, ['raw_materials', 'work_in_process', 'finished_goods'])
        first, second = items
        rm, wip, fg = locs
        part1 = bag.num(10, 20)
        part2 = bag.num(10, 20)
        hi = max(part1, part2)
        total = part1 + part2
        qty = bag.num(hi + 1, total - 1)
        after = total - qty
        first['reorder_point'] = after + bag.num(1, 4)
        on_c = bag.num(16, 30)
        qty_c = bag.num(2, 5)
        second['reorder_point'] = bag.num(1, 3)
        refs = ref_list(idx, 2)
        bals = [bal(first, rm, part1), bal(first, rm, part2), bal(second, fg, on_c)]
        moves = [mov(refs[0], first, rm, wip, qty), mov(refs[1], second, fg, rm, qty_c)]
    # Finished stock returns to process, then a same-class move falls below reorder.
    elif kind == 7:
        items = pick_items(bag, 2)
        locs = pick_locs(bag, ['finished_goods', 'work_in_process', 'finished_goods', 'raw_materials'])
        first, second = items
        fg, wip, fg2, _rm = locs
        remain = bag.num(1, 4)
        qty2 = bag.num(6, 12)
        after1 = remain + qty2
        qty1 = bag.num(3, 8)
        on = after1 + qty1
        first['reorder_point'] = remain + bag.num(1, 3)
        refs = ref_list(idx, 2)
        bals = [bal(first, fg, on), bal(first, wip, bag.num(1, 4)), bal(second, fg2, bag.num(8, 18))]
        moves = [mov(refs[0], first, fg, wip, qty1), mov(refs[1], first, fg, fg2, qty2)]
    # Hold, cross-class, same-class low, and an exact drain in one clip.
    elif kind == 8:
        items = pick_items(bag, 3)
        locs = pick_locs(bag, ['raw_materials', 'work_in_process', 'finished_goods', 'raw_materials'])
        first, second, third = items
        rm, wip, fg, rm2 = locs
        rop0 = bag.num(8, 14)
        gap = bag.num(2, 6)
        after1 = rop0 + gap
        qty1 = bag.num(4, 8)
        on0 = after1 + qty1
        qty3 = bag.num(6, 12)
        if qty3 <= gap:
            qty3 = gap + 1
        if qty3 > after1:
            qty3 = after1
        first['reorder_point'] = rop0
        on1 = bag.num(3, 8)
        qty_hold = on1 + bag.num(2, 7)
        on2 = bag.num(5, 12)
        third['reorder_point'] = bag.num(1, 4)
        refs = ref_list(idx, 4)
        bals = [bal(first, rm, on0), bal(second, wip, on1), bal(third, fg, on2)]
        moves = [
            mov(refs[0], first, rm, wip, qty1),
            mov(refs[1], second, wip, fg, qty_hold),
            mov(refs[2], first, rm, rm2, qty3),
            mov(refs[3], third, fg, wip, on2),
        ]
    # One low cross-class post, one short request, one same-class post that stays healthy.
    else:
        items = pick_items(bag, 3)
        locs = pick_locs(bag, ['raw_materials', 'finished_goods', 'work_in_process', 'work_in_process'])
        first, second, third = items
        rm, fg, wip, wip2 = locs
        rop = bag.num(10, 18)
        qty = bag.num(6, 12)
        after = bag.num(0, 4)
        on = after + qty
        if after >= rop:
            rop = after + 2
        first['reorder_point'] = rop
        on_b = bag.num(4, 9)
        qty_b = on_b + bag.num(2, 6)
        on_c = bag.num(20, 34)
        qty_c = bag.num(2, 6)
        third['reorder_point'] = bag.num(1, 4)
        refs = ref_list(idx, 3)
        bals = [bal(first, rm, on), bal(second, fg, on_b), bal(third, wip, on_c)]
        moves = [
            mov(refs[0], first, rm, fg, qty),
            mov(refs[1], second, fg, wip, qty_b),
            mov(refs[2], third, wip, wip2, qty_c),
        ]
    return {'items': items, 'locations': locs, 'balances': bals, 'movements': moves}


def item_line(style, item, tail):
    code = item['item_code']
    noun = NOUN[code]
    cost = money(item['unit_cost'])
    rop = item['reorder_point']
    if style == 0:
        return f'Part card {code} {noun} listed at unit ${cost} with reorder {rop} pieces {tail}'
    if style == 1:
        return f'Catalog stub {code} {noun} unit ${cost} beside reorder {rop} pieces {tail}'
    if style == 2:
        return f'Crib card {noun} {code} unit ${cost} low reorder {rop} pieces {tail}'
    if style == 3:
        return f'{code}; {noun}; unit ${cost}; reorder {rop}; {tail}'
    if style == 4:
        return f'Traveler part {code} ({noun}) unit ${cost} and reorder {rop} pieces {tail}'
    if style == 5:
        return f'Index {code} {noun} / unit ${cost} / reorder {rop} / {tail}'
    if style == 6:
        return f'{code} / {noun} / unit ${cost} / reorder {rop} / {tail}'
    if style == 7:
        return f'Stub {noun} identified {code} unit ${cost} reorder {rop} pieces {tail}'
    if style == 8:
        return f'Master stub {code} {noun} unit ${cost} and reorder {rop} pieces {tail}'
    return f'Chart line {code} {noun} unit ${cost} reorder {rop} pieces {tail}'


def loc_line(style, loc, cue, tail):
    name = loc['location']
    if style == 0:
        return f'Place {name} carries booking words {cue} beside the account chart {tail}'
    if style == 1:
        return f'Booking key {name} classed {cue} for the internal book {tail}'
    if style == 2:
        return f'Shop place {name} marked {cue} on the class stamp {tail}'
    if style == 3:
        return f'{name}; class {cue}; {tail}'
    if style == 4:
        return f'Stamp {name} with class words {cue} for the traveler {tail}'
    if style == 5:
        return f'Card place {name} / {cue} / {tail}'
    if style == 6:
        return f'{name} / {cue} / {tail}'
    if style == 7:
        return f'Book {name} to the words {cue} before the tickets are copied {tail}'
    if style == 8:
        return f'Stub place {name} account words {cue} kept with the tickets {tail}'
    return f'Chart {name} uses the words {cue} as its booking class {tail}'


def bal_line(style, row, shelf, tail):
    code = row['item_code']
    noun = NOUN[code]
    loc = row['location']
    qty = row['on_hand']
    if style == 0:
        return f'Count slip {code} {noun} {shelf} at {loc} shows {qty} on hand {tail}'
    if style == 1:
        return f'Opening bin {loc} {shelf} {code} {noun} figure {qty} on hand {tail}'
    if style == 2:
        return f'Night count {loc} {shelf} for {code} {noun} reads {qty} on hand {tail}'
    if style == 3:
        return f'{loc}; {shelf}; {code}; {noun}; on hand {qty}; {tail}'
    if style == 4:
        return f'Clip {code} {noun} {shelf} bin {loc} count {qty} on hand {tail}'
    if style == 5:
        return f'Card {loc} {shelf} {code} {noun} on hand {qty} {tail}'
    if style == 6:
        return f'{code} / {loc} / {shelf} / on hand {qty} / {tail}'
    if style == 7:
        return f'Counted {qty} on hand for {code} {noun} on {shelf} at {loc} {tail}'
    if style == 8:
        return f'Bin ticket {loc} holds {code} {noun} {shelf} on hand {qty} {tail}'
    return f'Route count {code} {noun} stored at {loc} {shelf} on hand {qty} {tail}'


def move_line(style, row, tail):
    ref = row['move_ref']
    code = row['item_code']
    noun = NOUN[code]
    src = row['from_location']
    dst = row['to_location']
    qty = row['qty']
    if style == 0:
        return f'Haul slip {ref} calls for {qty} pieces of part {code} {noun} leaving {src} entering {dst} {tail}'
    if style == 1:
        return f'Distribution line {ref} {code} {noun} departs {src} arrives {dst} request {qty} pieces {tail}'
    if style == 2:
        return f'Called ticket {ref} move {code} {noun} out of {src} over to {dst} for {qty} pieces {tail}'
    if style == 3:
        return f'{ref}; {qty}; {code}; {noun}; {src}; {dst}; {tail}'
    if style == 4:
        return f'Ticket {ref} hauls {code} {noun} from {src} toward {dst} load {qty} pieces {tail}'
    if style == 5:
        return f'Slip {ref} / {code} / {noun} / {src} / {dst} / pieces {qty} / {tail}'
    if style == 6:
        return f'{ref} / {src} / {dst} / {code} / {noun} / pieces {qty} / {tail}'
    if style == 7:
        return f'Please move {qty} pieces {code} {noun} from {src} to {dst} under ticket {ref} {tail}'
    if style == 8:
        return f'Driver call {ref} pick {code} {noun} at {src} drop at {dst} load {qty} pieces {tail}'
    return f'Route {ref} {src} to {dst} part {code} {noun} load {qty} pieces {tail}'


def balance_lines(style, balances, tail):
    seen = {}
    lines = []
    for row in balances:
        key = (row['item_code'], row['location'])
        shelf = 'main shelf' if seen.get(key, 0) == 0 else 'overflow shelf'
        seen[key] = seen.get(key, 0) + 1
        lines.append(bal_line(style, row, shelf, tail))
    return lines


def render(idx, facts, cues):
    style = idx % 10
    tail = TAILS[style]
    lines = [
        HEADS[style].format(batch=facts['form_batch'], mark=MARKS[style]),
        '',
    ]
    blocks = {
        'items': [TITLES[style]['items']] + [item_line(style, item, tail) for item in facts['items']],
        'locs': [TITLES[style]['locs']] + [loc_line(style, loc, cues[loc['location']], tail) for loc in facts['locations']],
        'bals': [TITLES[style]['bals']] + balance_lines(style, facts['balances'], tail),
        'moves': [TITLES[style]['moves']] + [move_line(style, row, tail) for row in facts['movements']],
    }
    if style % 3 == 1:
        blocks['items'] = [blocks['items'][0]] + list(reversed(blocks['items'][1:]))
    if style % 3 == 2:
        blocks['locs'] = [blocks['locs'][0]] + list(reversed(blocks['locs'][1:]))
    if style % 3 == 0:
        blocks['bals'] = [blocks['bals'][0]] + list(reversed(blocks['bals'][1:]))
    for key in ORDERS[style]:
        lines.extend(blocks[key])
        lines.append('')
    lines.append(ENDS[style])
    return '\n'.join(lines).strip() + '\n'


def make_row(seed, idx):
    bag = Bag(seed, idx)
    batch = f'ITF-{7000 + idx * 23 + bag.num(0, 18)}'
    built = scenario(idx, bag)
    cues = {}
    for i, loc in enumerate(built['locations']):
        cues[loc['location']] = CUES[loc['account_class']][(idx + i) % 3]
    facts = {
        'form_batch': batch,
        'items': built['items'],
        'locations': built['locations'],
        'balances': built['balances'],
        'movements': built['movements'],
    }
    return {
        'id': f'v-t1074-{idx:02d}',
        'sample_no': 1074,
        'input': render(idx, facts, cues),
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for idx in range(args.per_task):
        print(json.dumps(make_row(args.seed, idx), ensure_ascii=False))


if __name__ == '__main__':
    main()
