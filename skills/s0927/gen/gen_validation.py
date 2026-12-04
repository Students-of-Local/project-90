import argparse
import hashlib
import json
import sys

SAMPLE_NO = 927

SITES = [
    'Redcliff Middle School',
    'Pondview Elementary',
    'Ashlan High School',
    'Millford Civic Center',
    'Quarry Road Library',
    'Benton Public Works',
    'Hale County Clinic',
    'Ivy Terrace Recreation Center',
    'Southwell Courthouse',
    'Camden Senior Center',
    'Frost Lane Transit Barn',
    'Weller Arts Building',
    'Pine Notch Firehouse',
    'Dover Field Warehouse',
    'Lantern Hill School',
    'Brighton Park Pavilion',
]

SUPPLIES = [
    'Trash Liner 33 gal',
    'Trash Liner 44 gal',
    'Can Liner 10 gal',
    'Wet Mop Head',
    'Dust Mop 24 in',
    'Glass Cleaner 1 qt',
    'Neutral Cleaner 1 gal',
    'Bowl Cleaner 1 qt',
    'Paper Towel Roll',
    'Toilet Tissue Roll',
    'Hand Soap 1 gal',
    'Microfiber Cloth',
    'Floor Finish 1 gal',
    'Nitrile Glove Box',
    'Urinal Screen',
    'Scrub Pad 14 in',
]

EQUIPMENT = [
    'Wet Floor Sign',
    'Backpack Vacuum',
    'Upright Vacuum',
    'Mop Bucket',
    'Floor Fan',
    'Autoscrubber 20 in',
    'Lobby Broom',
    'Caution Cone',
    'Window Squeegee',
    'Shop Vacuum',
    'Carpet Extractor',
    'Janitor Cart',
    'Extension Cord 50 ft',
    'Dry Vacuum',
    'Burnisher 17 in',
    'Safety Cone',
]

CLERKS = [
    'R. Pell',
    'M. Soto',
    'A. Nguyen',
    'J. Okonkwo',
    'C. Alvarez',
    'T. Berg',
    'S. Patel',
    'L. Hoffman',
]

SHIFTS = ['day', 'swing', 'night', 'weekend']

TAGS = [
    'alpha', 'bravo', 'cedar', 'delta', 'ember', 'flint', 'grove', 'holly',
    'ivory', 'juniper', 'kelp', 'linen', 'maple', 'north', 'olive', 'pine',
    'quartz', 'ridge', 'sable', 'teak', 'umber', 'violet', 'willow', 'yarrow',
    'zinc', 'birch', 'coral', 'dune',
]

HEADERS = [
    'CAGE AUDIT {tag}. Building heading {site}. Clerk {clerk} walked the {shift} shift. Requisition supplies or equipment needed for cleaning and maintenance duties. A single line above ${limit} needs the supervisor, while a line at that amount or less can go to purchasing.',
    'Night packet {tag} from {site}. {clerk} posted the {shift} count so the lead can requisition supplies or equipment needed for cleaning and maintenance. Purchasing holds any one line above ${limit} for the supervisor.',
    'Work order attachment {tag}. Site name on the count book is {site}. {clerk} of the {shift} crew prepared this so supplies or equipment needed for cleaning and maintenance can be requisitioned. Lines above ${limit} wait on the supervisor.',
    'Par book page {tag} for {site}, entered by {clerk} during {shift} hours, to requisition supplies or equipment needed for cleaning and maintenance, with supervisor review above ${limit} on any one line.',
    'Turnover board {tag}. {site} custodial cage. {clerk} left this for the {shift} lead. Use it to requisition supplies or equipment needed for cleaning and maintenance. Supervisor approval starts above ${limit} for one line.',
    'Purchasing register {tag} tied to {site}. Counted by {clerk} on the {shift} shift. The register backs a requisition for supplies or equipment needed for cleaning and maintenance. One line above ${limit} is sent to the supervisor first.',
    'Delivery reconciliation {tag}. Door plate reads {site}. {clerk} matched the {shift} delivery to the par book for supplies or equipment needed for cleaning and maintenance. Anything above ${limit} on one line needs the supervisor.',
    'Budget stub {tag} for cleaning and maintenance at {site}. Prepared by {clerk} on the {shift} shift as the source for a requisition of supplies or equipment that are needed. The desk rule is supervisor review above ${limit} per line.',
    'Supervisor desk copy {tag}. {site}. From {clerk} on the {shift} round. Requisition the supplies or equipment needed for cleaning and maintenance from the lines below. Hold a line for the supervisor when it is above ${limit}.',
    'Annual cage review {tag} at {site}, signed by {clerk} for the {shift} crew. Write the requisition for supplies or equipment needed for cleaning and maintenance. Lines above ${limit} go to the supervisor.',
]

INTROS = [
    'Item lines follow in requisition order.',
    'Night count lines, top to bottom.',
    'Attachment lines in shelf order.',
    'Par book lines in the order to buy.',
    'Turnover lines, keep this order.',
    'Register lines in sheet order.',
    'Delivery lines, do not reorder them.',
    'Stub lines in cage order.',
    'Desk lines in the order listed.',
    'Review lines, same order as the cage.',
]

LINES = [
    '{name}, class {cue}, on hand {oh}, on order {oo}, par level {par}, pack size {ps}, stocked for cleaning and maintenance rounds, pack price ${price}.',
    '{name} ({cue}), counted {oh}, already ordered {oo}, par {par}, {ps} per case, drawn for nightly cleaning and maintenance, case price ${price}.',
    '{name} marked {cue}, shelf units {oh}, inbound {oo}, should hold {par}, units in a pack {ps}, kept for building cleaning and maintenance, price per pack ${price}.',
    '{name}, {cue}, in the cage {oh}, open purchase {oo}, fill to {par}, {ps} per pack, reserved for cleaning and maintenance crews, contract price for one pack ${price}.',
    '{name} / {cue} / units here {oh} / on order {oo} / par level {par} / pack size {ps} / issued to cleaning and maintenance / pack price ${price}.',
    '{name}, goods {cue}, on hand {oh}, open purchase {oo}, should hold {par}, {ps} per case, for the cleaning and maintenance cage, case price ${price}.',
    '{name} [{cue}] counted {oh}, inbound {oo}, par {par}, units in a pack {ps}, noted on the cleaning and maintenance route, price per pack ${price}.',
    '{name}, type {cue}, shelf units {oh}, already ordered {oo}, fill to {par}, pack size {ps}, held for cleaning and maintenance work, contract price for one pack ${price}.',
    '{name} -- {cue} -- in the cage {oh} -- on order {oo} -- par level {par} -- {ps} per pack -- cleaning and maintenance stock -- pack price ${price}.',
    '{name}, classified {cue}, units here {oh}, inbound {oo}, should hold {par}, pack size {ps}, supporting cleaning and maintenance duties, price per pack ${price}.',
]

FOOTERS = [
    'Shelf counts are individual units. Order by the pack on the city contract. Ignore the coffee note in the margin.',
    'Inbound units are already bought and are not ordered again. The remarks column was blank except a smudge.',
    'The red stamp says the last delivery was short. Those units are already inside the inbound figure.',
    'No mixing instructions on this page. Prices are the contract pack price, not a single unit price.',
    'Aisle letters were skipped because they do not change the count. End of turnover.',
    'The vendor column was left off this register. The buyer already has the contract.',
    'A pencil line for lobby mats was crossed out and is not part of this count.',
    'This stub is not the purchase order. It is the count the custodian requisitions from.',
    'Desk copy only. The supervisor signs later if a line must wait.',
    'Review closed for the month. Blank rows for paper cups were left off on purpose.',
]


def digest(seed, n, prev=b''):
    base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    if not prev:
        return base
    return hashlib.sha256(prev + f"{seed}-{n}".encode()).digest()


class Bag:
    def __init__(self, seed, n):
        self.seed = str(seed)
        self.n = n
        self.data = b''
        self.at = 0

    def byte(self):
        if self.at >= len(self.data):
            prev = self.data[-32:] if self.data else b''
            self.data += digest(self.seed, self.n, prev)
        value = self.data[self.at]
        self.at += 1
        return value


def tag_for(index):
    if index < len(TAGS):
        return TAGS[index]
    return TAGS[index % len(TAGS)] + ' ' + TAGS[(index // len(TAGS)) % len(TAGS)]


def rotate(pool, start):
    cut = start % len(pool)
    return pool[cut:] + pool[:cut]


def quarter_between(bag, lo, hi):
    lo = int(lo)
    hi = int(hi)
    if hi < lo:
        hi = lo
    lo_q = (lo + 24) // 25
    hi_q = hi // 25
    if hi_q < lo_q:
        hi_q = lo_q
    return (lo_q + bag.byte() % (hi_q - lo_q + 1)) * 25


def money_out(cents):
    whole, frac = divmod(int(cents), 100)
    if frac == 0:
        return whole, str(whole)
    text = f'{whole}.{frac:02d}'
    return json.loads(text), text


def make_item(name, kind, on_hand, on_order, par, pack, cents):
    return {
        'item': name,
        'kind': kind,
        'on_hand': int(on_hand),
        'on_order': int(on_order),
        'par_level': int(par),
        'pack_size': int(pack),
        'cents': int(cents),
    }


def scene_round_and_hold(bag, supplies, equipment):
    limit = [120, 150, 180, 200, 240][bag.byte() % 5]
    pack = [10, 12, 20, 24, 25, 50][bag.byte() % 6]
    short = pack + 1 + bag.byte() % (pack - 1)
    on_order = bag.byte() % 5
    on_hand = bag.byte() % 20
    price = quarter_between(bag, 425, (limit * 100 - 1) // 2)
    supply = make_item(supplies[0], 'supply', on_hand, on_order, on_hand + on_order + short, pack, price)
    working = bag.byte() % 3
    gear = make_item(
        equipment[0], 'equipment', working, 0, working + 1, 1,
        quarter_between(bag, limit * 100 + 25, limit * 100 + 5000),
    )
    par = 6 + bag.byte() % 6
    have = bag.byte() % (par + 1)
    idle = make_item(supplies[1], 'supply', have, par - have, par, 6, quarter_between(bag, 500, 2000))
    return limit, [supply, gear, idle]


def scene_even_under(bag, supplies, equipment):
    limit = [200, 250, 300, 400][bag.byte() % 4]
    pack = [6, 12, 24][bag.byte() % 3]
    packs = 1 + bag.byte() % 3
    on_order = bag.byte() % 3
    on_hand = bag.byte() % 8
    price = quarter_between(bag, 300, (limit * 100 - 1) // packs)
    supply = make_item(
        supplies[0], 'supply', on_hand, on_order, on_hand + on_order + packs * pack, pack, price,
    )
    working = bag.byte() % 2
    gear = make_item(
        equipment[0], 'equipment', working, 0, working + 1, 1,
        quarter_between(bag, 800, limit * 100 - 1),
    )
    return limit, [supply, gear]


def scene_supply_only(bag, supplies, equipment):
    limit = [100, 140, 175][bag.byte() % 3]
    pack = [8, 10, 12, 24][bag.byte() % 4]
    short = 1 + bag.byte() % (pack - 1)
    on_order = bag.byte() % 4
    on_hand = bag.byte() % 12
    supply = make_item(
        supplies[0], 'supply', on_hand, on_order, on_hand + on_order + short, pack,
        quarter_between(bag, 450, limit * 100 - 1),
    )
    par = 2 + bag.byte() % 3
    gear = make_item(
        equipment[0], 'equipment', par + 1 + bag.byte() % 3, bag.byte() % 2, par, 1,
        quarter_between(bag, 1500, 9000),
    )
    return limit, [supply, gear]


def scene_equipment_only(bag, supplies, equipment):
    limit = [80, 100, 130][bag.byte() % 3]
    par = 4 + bag.byte() % 10
    have = bag.byte() % (par + 1)
    supply = make_item(
        supplies[0], 'supply', have, par - have, par, [4, 6, 12][bag.byte() % 3],
        quarter_between(bag, 400, 3000),
    )
    working = bag.byte() % 3
    gear = make_item(
        equipment[0], 'equipment', working, 0, working + 1 + bag.byte() % 2, 1,
        quarter_between(bag, limit * 100 + 25, limit * 100 + 6000),
    )
    return limit, [supply, gear]


def scene_open_orders(bag, supplies, equipment):
    limit = [160, 200, 240, 300][bag.byte() % 4]
    on_order = 6 + bag.byte() % 3
    on_hand = bag.byte() % 2
    short = 1 + bag.byte() % 3
    supply = make_item(
        supplies[0], 'supply', on_hand, on_order, on_hand + on_order + short, 6,
        quarter_between(bag, 500, limit * 100 - 1),
    )
    gear_order = 1 + bag.byte() % 2
    gear_hand = bag.byte() % 2
    gear = make_item(
        equipment[0], 'equipment', gear_hand, gear_order, gear_hand + gear_order + 1, 1,
        quarter_between(bag, limit * 100 + 25, limit * 100 + 4500),
    )
    return limit, [supply, gear]


def scene_just_under(bag, supplies, equipment):
    limit = [60, 75, 90, 110][bag.byte() % 4]
    pack = [24, 36, 48][bag.byte() % 3]
    on_hand = 4 + bag.byte() % 9
    supply = make_item(
        supplies[0], 'supply', on_hand, 0, on_hand + 1, pack,
        quarter_between(bag, 500, limit * 100 - 50),
    )
    gear = make_item(equipment[0], 'equipment', 1, 0, 2, 1, limit * 100 - 25)
    return limit, [supply, gear]


def scene_exact_limit(bag, supplies, equipment):
    packs = [2, 3, 4][bag.byte() % 3]
    unit = [9, 12, 15, 18, 24][bag.byte() % 5]
    limit = packs * unit
    pack = [5, 6, 10][bag.byte() % 3]
    on_order = bag.byte() % 3
    on_hand = bag.byte() % 4
    supply = make_item(
        supplies[0], 'supply', on_hand, on_order, on_hand + on_order + packs * pack, pack, unit * 100,
    )
    par = 2 + bag.byte() % 5
    have = bag.byte() % (par + 1)
    gear = make_item(equipment[0], 'equipment', have, par - have, par, 1, quarter_between(bag, 1200, 7000))
    return limit, [supply, gear]


def scene_wide(bag, supplies, equipment):
    limit = [150, 180, 220][bag.byte() % 3]
    pack = [6, 12][bag.byte() % 2]
    on_hand = bag.byte() % 5
    on_order = bag.byte() % 3
    ordered = make_item(
        supplies[0], 'supply', on_hand, on_order, on_hand + on_order + pack, pack,
        quarter_between(bag, 800, 4000),
    )
    par = 5 + bag.byte() % 6
    have = bag.byte() % (par + 1)
    idle = make_item(supplies[1], 'supply', have, par - have, par, 6, quarter_between(bag, 500, 2000))
    working = bag.byte() % 2
    held = make_item(
        equipment[0], 'equipment', working, 0, working + 1, 1,
        quarter_between(bag, limit * 100 + 25, limit * 100 + 8000),
    )
    small = make_item(equipment[1], 'equipment', 0, 0, 2, 1, quarter_between(bag, 1000, 5000))
    over_par = 3 + bag.byte() % 4
    extra = make_item(supplies[2], 'supply', over_par + 2, 1, over_par, 10, quarter_between(bag, 700, 2500))
    return limit, [ordered, idle, held, small, extra]


def scene_empty_cage(bag, supplies, equipment):
    limit = 500
    pack = [10, 12, 24][bag.byte() % 3]
    groups = 2 + bag.byte() % 3
    extra = 1 + bag.byte() % (pack - 1)
    packs = groups + 1
    supply = make_item(
        supplies[0], 'supply', 0, 0, groups * pack + extra, pack,
        quarter_between(bag, 400, (limit * 100 - 1) // packs),
    )
    gear = make_item(
        equipment[0], 'equipment', 0, 1, 4, 1,
        quarter_between(bag, 800, (limit * 100 - 1) // 3),
    )
    par = 3 + bag.byte() % 4
    spare = make_item(supplies[1], 'supply', par, 0, par, 4, quarter_between(bag, 600, 2200))
    return limit, [supply, gear, spare]


def scene_both_held(bag, supplies, equipment):
    limit = [15, 20, 25, 30][bag.byte() % 4]
    on_hand = bag.byte() % 3
    supply = make_item(
        supplies[0], 'supply', on_hand, 0, on_hand + 1, 1,
        quarter_between(bag, (limit + 5) * 100, (limit + 30) * 100),
    )
    on_order = bag.byte() % 2
    gear = make_item(
        equipment[0], 'equipment', 0, on_order, on_order + 1, 1,
        quarter_between(bag, (limit + 8) * 100, (limit + 40) * 100),
    )
    par = 2 + bag.byte() % 3
    idle = make_item(
        equipment[1], 'equipment', par + 1, bag.byte() % 2, par, 1,
        quarter_between(bag, 900, 4000),
    )
    return limit, [supply, gear, idle]


SCENES = [
    scene_round_and_hold,
    scene_even_under,
    scene_supply_only,
    scene_equipment_only,
    scene_open_orders,
    scene_just_under,
    scene_exact_limit,
    scene_wide,
    scene_empty_cage,
    scene_both_held,
]


def render(index, site, clerk, shift, limit, items):
    slot = index % 10
    head = HEADERS[slot].format(tag=tag_for(index), site=site, clerk=clerk, shift=shift, limit=limit)
    body = []
    for entry in items:
        _price, text = money_out(entry['cents'])
        cue = 'consumable' if entry['kind'] == 'supply' else 'equipment'
        body.append(LINES[slot].format(
            name=entry['item'], cue=cue, oh=entry['on_hand'], oo=entry['on_order'],
            par=entry['par_level'], ps=entry['pack_size'], price=text,
        ))
    return '\n'.join([head, '', INTROS[slot], *body, '', FOOTERS[slot]])


def build_row(seed, index):
    bag = Bag(seed, index)
    site = SITES[bag.byte() % len(SITES)]
    clerk = CLERKS[bag.byte() % len(CLERKS)]
    shift = SHIFTS[bag.byte() % len(SHIFTS)]
    supplies = rotate(SUPPLIES, bag.byte())
    equipment = rotate(EQUIPMENT, bag.byte())
    limit, items = SCENES[index % len(SCENES)](bag, supplies, equipment)
    facts = {'site': site, 'approval_limit': limit, 'items': []}
    for entry in items:
        price, _text = money_out(entry['cents'])
        facts['items'].append({
            'item': entry['item'],
            'kind': entry['kind'],
            'on_hand': entry['on_hand'],
            'on_order': entry['on_order'],
            'par_level': entry['par_level'],
            'pack_size': entry['pack_size'],
            'pack_price': price,
        })
    row_id = f'v-t927-{index:02d}' if index < 100 else f'v-t927-{index}'
    return {'id': row_id, 'sample_no': SAMPLE_NO, 'input': render(index, site, clerk, shift, limit, items), 'facts': facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for index in range(args.per_task):
        sys.stdout.write(json.dumps(build_row(args.seed, index)) + '\n')


if __name__ == '__main__':
    main()
