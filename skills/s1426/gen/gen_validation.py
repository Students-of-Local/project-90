'''Blind validation cases for managing biomass plant parts and supply inventories.'''

import argparse
import hashlib
import json
import sys

NL = '\n'
SAMPLE_NO = 1426

PLANTS = [
    'Cedar Flue Biomass Plant',
    'Hawthorn Boiler Station',
    'Riverbend Chip Works',
    'Northkiln Energy Hall',
    'Millrace Bark Plant',
    'Stoneorchard Boiler House',
    'Prairie Stack Generating Station',
    'Lowater Feed Mill Plant',
    'Ironridge Thermal Yard',
    'Brookmash Powerhouse',
    'Dunlin Furnace Works',
    'Oakswitch Biomass Hall',
]

PARTS = [
    'Auger flight section',
    'Grate bar kit',
    'Ash conveyor belt',
    'Induced-draft fan bearing',
    'Baghouse sock',
    'Hydraulic hose spool',
    'Screw feeder liner',
    'Chip screen panel',
    'Rotary airlock seal',
    'Sootblower lance',
    'Drag chain link',
    'Fuel probe assembly',
    'Stoker ram shoe',
    'Underfire air damper',
    'Cyclone inlet vane',
    'Boiler feed pump seal',
]

SUPPLIES = [
    'High-temp grease tube',
    'Ash tote sack',
    'Refractory patch pail',
    'Boiler water test kit',
    'Graphite packing coil',
    'Silicone gasket sheet',
    'Penetrating oil can',
    'Welding rod bundle',
    'Filter media roll',
    'Caustic wash jug',
    'Lubricant barrel',
    'Rag bale',
    'Marking chalk box',
    'Sample bottle case',
    'Anti-seize tin',
    'Hopper spray bottle',
]

BINS = [
    'cage rack A',
    'cage rack B',
    'crib drawer',
    'mezzanine shelf',
    'ash-room hook',
    'boiler loft',
    'silo gallery',
    'grate scaffold',
]

CLERKS = [
    'Mara Ellison',
    'Chris Phelps',
    'Jonah Hale',
    'Rita Calder',
    'Owen Briggs',
    'Lena Voss',
    'Seth Marlow',
    'Ada Quinn',
    'Neil Porter',
    'Nell Harlow',
]

MONTHS = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December',
]

BINDERS = [
    'red binder',
    'blue binder',
    'green binder',
    'gray binder',
    'tan binder',
    'black binder',
    'white binder',
    'orange binder',
    'navy binder',
    'brown binder',
]

CYCLES = [
    'primary set',
    'follow-up set',
    'archive set',
    'spare set',
]

REORDER_CUES = ('below reorder', 'reorder now', 'at or below')
OK_CUES = ('sufficient', 'above reorder')
ALL_CUES = REORDER_CUES + OK_CUES

# Both stock calls appear in every row, with a different count edge per row.
ROW_FORCES = [
    ['zero', 'just_over', 'free'],
    ['equal', 'bulk', 'free', 'free'],
    ['under', 'sufficient', 'free', 'free', 'free'],
    ['reorder_now', 'above', 'lot1'],
    ['equal', 'sufficient', 'free', 'free', 'free', 'free'],
    ['under', 'above', 'bulk'],
    ['zero', 'sufficient'],
    ['equal', 'above', 'under', 'free'],
    ['under', 'sufficient', 'just_over', 'free', 'lot1'],
    ['reorder_now', 'above', 'equal', 'free'],
]

TITLES = [
    'BIOMASS PLANT STOREROOM CYCLE COUNT PACKET',
    'BIOMASS PLANT BIN CARD TRANSCRIPTION',
    'BIOMASS PLANT SHIFT TURNOVER STORES LOG',
    'BIOMASS PLANT PURCHASE LOT WORKSHEET',
    'BIOMASS PLANT OUTAGE MATERIAL CONTROL SHEET',
    'BIOMASS PLANT CAGE TERMINAL LISTING',
    'BIOMASS PLANT SUPERINTENDENT STORES BRIEF',
    'BIOMASS PLANT DOCK TO BIN RECONCILIATION',
    'BIOMASS PLANT MIN-MAX CARD FILE',
    'BIOMASS PLANT INVENTORY WALK-DOWN',
]

PURPOSES = [
    'The stores technician must manage parts inventories and supply inventories for the biomass plant from the cycle count that follows.',
    'Use the transcribed cards to manage parts inventories and supply inventories for the biomass plant.',
    'Day crew will manage parts inventories and supply inventories for the biomass plant from the turnover that follows.',
    'The plant buyer will manage parts inventories and supply inventories for the biomass plant from the lot lines on this worksheet.',
    'The outage desk will manage parts inventories and supply inventories for the biomass plant with this material control sheet.',
    'The cage clerk will manage parts inventories and supply inventories for the biomass plant from this terminal listing.',
    'This brief shows how stores will manage parts inventories and supply inventories for the biomass plant.',
    'After the dock check, stores will manage parts inventories and supply inventories for the biomass plant from this reconciliation.',
    'The planner will manage parts inventories and supply inventories for the biomass plant from the copied min-max cards.',
    'On this walk-down the crew will manage parts inventories and supply inventories for the biomass plant.',
]

NOTES = [
    'The traveling grate is scheduled open, so the cage count has to be finished before the millwrights pull the stoker ram.',
    'Chip moisture has been high all week, and the storeroom is watching both the feeder side and the crib.',
    'The ash drag ran hot on the last shift. This turnover covers the parts hook and the supply crib only.',
    'The buyer will not release a blanket order without this lot worksheet from the biomass plant stores.',
    'During the outage the baghouse stays in service. This sheet is the material control list for the boiler house.',
    'The cage terminal was printed after the fan work order closed. The lines under this note are the shelf record.',
    'Sootblowing remains on the night calendar. Stores will stage only the lines in this brief.',
    'Freight was checked at the dock against the bins. This reconciliation is the record the crew will manage from.',
    'Min-max cards were copied from the cabinet beside the fuel silo for the storeroom file.',
    'The walk started beside the ash system and ended at the crib. Both inventories are written here.',
]

UNITS = [
    'Quantities on this cycle count are each.',
    'Card quantities are each.',
    'Turnover quantities are each.',
    'Worksheet quantities are each.',
    'Material quantities are each.',
    'Terminal quantities are each.',
    'Brief quantities are each.',
    'Reconciled quantities are each.',
    'Card-file quantities are each.',
    'Walk quantities are each.',
]

HEADERS = [
    'Description | Qty in bin | Min level | Standard buy | Stores call | Bin spot',
    'Tag layout: name, mark, buy, pieces, trigger, spot.',
    'Card layout places the call ahead of the usual buy, then the min level, then the pieces counted.',
    'Line layout: name, lot, bin count, min, call, and where it is kept.',
    'Line layout runs name, then physical count, then lot, then call, then trigger, then location.',
    'Comma layout: name, call, pieces, buy, min, spot.',
    'Each name is followed by minimum, bin count, standard order, call, and place.',
    'Row layout: name, card min, mark, std order, counted, bay.',
    'Card file layout: lot, mark, item, counted, min, slot.',
    'Walk layout lists shelf quantity, reorder level, purchase quantity, posted call, and area.',
]

SECTION_PAIRS = [
    ('Parts cage count', 'Supply crib count'),
    ('Parts bins', 'Supply bins'),
    ('Boiler parts on the hook', 'Consumable supplies in the crib'),
    ('Spare parts for the biomass boiler', 'Operating supplies'),
    ('Critical parts', 'Shift supplies'),
    ('Parts lines', 'Supply lines'),
    ('Inventory of parts', 'Inventory of supplies'),
    ('Parts reconciled', 'Supplies reconciled'),
    ('Parts min-max cards', 'Supply min-max cards'),
    ('Walk-down parts', 'Walk-down supplies'),
]

CLOSINGS = [
    'End of cycle count. The buyer sees only lines already marked on this packet.',
    'End of bin card transcription. Leave the cards on the crib hook.',
    'End of turnover. Day shift recounts anything left off this log.',
    'End of purchase lot worksheet. Send it to the plant buyer before noon.',
    'End of outage material control sheet. Post a copy on the boiler house board.',
    'End of cage terminal listing. The terminal clock is the time of record.',
    'End of superintendent brief. No separate spreadsheet follows this note.',
    'End of dock-to-bin reconciliation. Unmatched freight stays on the dock.',
    'End of min-max card file. Cards go back in the cabinet.',
    'End of inventory walk-down. The next walk is after sootblowing.',
]


class Stream:
    def __init__(self, seed, n):
        self.block = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.buf = self.block

    def _fill(self):
        self.block = hashlib.sha256(self.block).digest()
        self.buf += self.block

    def next_int(self, lo, hi):
        span = hi - lo + 1
        if span <= 0:
            raise RuntimeError('span')
        while len(self.buf) < 4:
            self._fill()
        val = int.from_bytes(self.buf[:4], 'big')
        self.buf = self.buf[4:]
        return lo + (val % span)

    def pick(self, options):
        return options[self.next_int(0, len(options) - 1)]

    def shuffle(self, options):
        items = list(options)
        for i in range(len(items) - 1, 0, -1):
            j = self.next_int(0, i)
            items[i], items[j] = items[j], items[i]
        return items


def phrase_in(text, phrase):
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        left_ok = i == 0 or not text[i - 1].isalnum()
        end = i + len(phrase)
        right_ok = end == len(text) or not text[end].isalnum()
        if left_ok and right_ok:
            return True
        start = i + 1


def number_in(text, token):
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        left_ok = i == 0 or not text[i - 1].isdigit()
        end = i + len(token)
        right_ok = end == len(text) or not text[end].isdigit()
        if left_ok and right_ok:
            if i > 0 and text[i - 1] == '-' and token[:1].isdigit():
                start = i + 1
                continue
            return True
        start = i + 1


def cue_for_reorder(oh, rp):
    if oh == 0:
        return 'reorder now'
    if oh == rp:
        return 'at or below'
    return 'below reorder'


def build_item(bag, name, kind, force):
    if force == 'zero':
        rp = bag.next_int(1, 25)
        oq = bag.next_int(1, 20)
        oh = 0
        status = 'reorder'
        cue = 'reorder now'
    elif force == 'equal':
        rp = bag.next_int(1, 40)
        oq = bag.next_int(1, 20)
        oh = rp
        status = 'reorder'
        cue = 'at or below'
    elif force == 'under':
        rp = bag.next_int(4, 40)
        oh = bag.next_int(1, rp - 1)
        oq = bag.next_int(1, 20)
        status = 'reorder'
        cue = 'below reorder'
    elif force == 'reorder_now':
        rp = bag.next_int(5, 30)
        oh = bag.next_int(0, rp)
        oq = bag.next_int(2, 16)
        status = 'reorder'
        cue = 'reorder now'
    elif force == 'just_over':
        rp = bag.next_int(1, 35)
        oq = bag.next_int(1, 18)
        oh = rp + 1
        status = 'ok'
        cue = 'above reorder'
    elif force == 'above':
        rp = bag.next_int(2, 30)
        oh = bag.next_int(rp + 2, rp + 40)
        oq = bag.next_int(1, 15)
        status = 'ok'
        cue = 'above reorder'
    elif force == 'sufficient':
        rp = bag.next_int(2, 20)
        oh = bag.next_int(rp + 1, rp + 25)
        oq = bag.next_int(1, 12)
        status = 'ok'
        cue = 'sufficient'
    elif force == 'bulk':
        rp = bag.next_int(80, 200)
        oh = bag.next_int(rp + 100, rp + 2000)
        oq = bag.next_int(20, 100)
        status = 'ok'
        cue = 'sufficient'
    elif force == 'lot1':
        rp = bag.next_int(2, 15)
        oq = 1
        if bag.next_int(0, 1) == 0:
            oh = bag.next_int(0, rp)
            status = 'reorder'
            cue = cue_for_reorder(oh, rp)
        else:
            oh = bag.next_int(rp + 1, rp + 10)
            status = 'ok'
            cue = 'sufficient'
    elif force == 'free':
        rp = bag.next_int(3, 50)
        oq = bag.next_int(1, 30)
        if bag.next_int(0, 1) == 0:
            oh = bag.next_int(0, rp)
            status = 'reorder'
            cue = cue_for_reorder(oh, rp)
        else:
            oh = bag.next_int(rp + 1, rp + 80)
            status = 'ok'
            cue = 'sufficient' if bag.next_int(0, 1) == 0 else 'above reorder'
    else:
        raise RuntimeError('force')
    if status == 'reorder':
        if oh > rp or cue not in REORDER_CUES:
            raise RuntimeError('reorder')
    elif status == 'ok':
        if oh <= rp or cue not in OK_CUES:
            raise RuntimeError('ok')
    else:
        raise RuntimeError('status')
    return {
        'part_name': name,
        'on_hand': oh,
        'reorder_point': rp,
        'order_qty': oq,
        'status': status,
        'cue': cue,
        'kind': kind,
        'bin': bag.pick(BINS),
    }


def render_item(style, it):
    name = it['part_name']
    oh = str(it['on_hand'])
    rp = str(it['reorder_point'])
    oq = str(it['order_qty'])
    cue = it['cue']
    spot = it['bin']
    if style == 0:
        return f'{name} | {oh} | {rp} | {oq} | {cue} | {spot}'
    if style == 1:
        return f'Tag {name} || marked {cue} || buy {oq} || pieces {oh} || trigger {rp} || spot {spot}'
    if style == 2:
        return NL.join([
            f'CARD {name}',
            f'Call posted {cue}',
            f'Usual buy {oq}',
            f'Min level {rp}',
            f'Pieces counted {oh}',
            f'Hook {spot}',
        ])
    if style == 3:
        return f'{name} .... lot {oq} / bin {oh} / min {rp} / {cue} / kept at {spot}'
    if style == 4:
        return f'{name} // physical {oh} // lot {oq} // {cue} // trigger {rp} // location {spot}'
    if style == 5:
        return f'{name}, {cue}, {oh}, {oq}, {rp}, {spot}'
    if style == 6:
        return f'{name} (minimum {rp}; bin count {oh}; standard order {oq}; call {cue}; place {spot})'
    if style == 7:
        return f'ROW {name} :: card min {rp} :: mark {cue} :: std order {oq} :: counted {oh} :: bay {spot}'
    if style == 8:
        return f'LOT {oq} | MARK {cue} | ITEM {name} | COUNTED {oh} | MIN {rp} | SLOT {spot}'
    if style == 9:
        return NL.join([
            f'* {name}',
            f'    shelf quantity {oh}',
            f'    reorder level {rp}',
            f'    purchase quantity {oq}',
            f'    posted call {cue}',
            f'    area {spot}',
        ])
    raise RuntimeError('style')


def assert_chunk(chunk, it):
    if not phrase_in(chunk, it['part_name']):
        raise RuntimeError('name')
    if not phrase_in(chunk, it['cue']):
        raise RuntimeError('cue')
    for key in ('on_hand', 'reorder_point', 'order_qty'):
        if not number_in(chunk, str(it[key])):
            raise RuntimeError(key)


def render_doc(style, plant, items, clerk, sheet_no, when, binder, cycle):
    part_title, supply_title = SECTION_PAIRS[style]
    parts = [it for it in items if it['kind'] == 'part']
    supplies = [it for it in items if it['kind'] == 'supply']
    if not parts or not supplies:
        raise RuntimeError('split')
    if style % 2 == 1:
        groups = [(supply_title, supplies), (part_title, parts)]
    else:
        groups = [(part_title, parts), (supply_title, supplies)]
    ordered = []
    blocks = []
    for title, group in groups:
        blocks.append(title)
        for it in group:
            chunk = render_item(style, it)
            assert_chunk(chunk, it)
            blocks.append(chunk)
            ordered.append(it)
        blocks.append('')
    body = NL.join(blocks).rstrip()
    top = NL.join([
        TITLES[style],
        f'Letterhead: {plant}',
        f'Count sheet {sheet_no}',
        f'When: {when}',
        f'Prepared by {clerk}',
        f'Binder: {binder}, {cycle}',
        PURPOSES[style],
        NOTES[style],
        UNITS[style],
    ])
    bottom = CLOSINGS[style]
    shell = NL.join([top, HEADERS[style], part_title, supply_title, bottom])
    for cue in ALL_CUES:
        if cue in shell:
            raise RuntimeError('leak')
    if not phrase_in(top, plant):
        raise RuntimeError('plant')
    text = top + NL + HEADERS[style] + NL + NL + body + NL + bottom + NL
    return text, ordered


def check_facts(facts):
    if set(facts) != {'plant_name', 'items'}:
        raise RuntimeError('facts')
    plant = facts['plant_name']
    if not isinstance(plant, str) or not plant.strip():
        raise RuntimeError('plant')
    items = facts['items']
    if not isinstance(items, list) or not items:
        raise RuntimeError('items')
    for item in items:
        if set(item) != {'part_name', 'on_hand', 'reorder_point', 'order_qty', 'status'}:
            raise RuntimeError('item')
        if not isinstance(item['part_name'], str) or not item['part_name'].strip():
            raise RuntimeError('part')
        for key in ('on_hand', 'reorder_point', 'order_qty'):
            value = item[key]
            if isinstance(value, bool) or not isinstance(value, int):
                raise RuntimeError(key)
        if item['status'] not in ('reorder', 'ok'):
            raise RuntimeError('status')


def check_id(value):
    if not value.startswith('v-'):
        raise RuntimeError('id')
    rest = value[2:]
    if not 1 <= len(rest) <= 40:
        raise RuntimeError('id')
    for ch in rest:
        if not (ch.isalnum() or ch == '-'):
            raise RuntimeError('id')


def wording_key(text):
    chars = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            while i < n and text[i].isdigit():
                i += 1
            chars.append('0')
            continue
        if text[i].isspace():
            while i < n and text[i].isspace():
                i += 1
            if chars and chars[-1] != ' ':
                chars.append(' ')
            continue
        chars.append(text[i])
        i += 1
    if chars and chars[-1] == ' ':
        chars.pop()
    return ''.join(chars)


def build_row(seed, n):
    bag = Stream(seed, n)
    forces = ROW_FORCES[n % 10]
    count = len(forces)
    n_parts = bag.next_int(1, count - 1)
    part_names = bag.shuffle(PARTS)[:n_parts]
    supply_names = bag.shuffle(SUPPLIES)[:count - n_parts]
    tagged = [('part', name) for name in part_names]
    tagged.extend(('supply', name) for name in supply_names)
    tagged = bag.shuffle(tagged)
    if len(tagged) != count:
        raise RuntimeError('align')
    items = []
    for (kind, name), force in zip(tagged, forces):
        items.append(build_item(bag, name, kind, force))
    plant = bag.pick(PLANTS)
    clerk = bag.pick(CLERKS)
    month = bag.pick(MONTHS)
    day = bag.next_int(1, 28)
    when = f'{day} {month} 2026'
    sheet_no = 3000 + n * 13 + bag.next_int(0, 9)
    style = n % 10
    text, ordered = render_doc(
        style,
        plant,
        items,
        clerk,
        sheet_no,
        when,
        BINDERS[style],
        CYCLES[(n // 10) % len(CYCLES)],
    )
    facts = {
        'plant_name': plant,
        'items': [
            {
                'part_name': it['part_name'],
                'on_hand': it['on_hand'],
                'reorder_point': it['reorder_point'],
                'order_qty': it['order_qty'],
                'status': it['status'],
            }
            for it in ordered
        ],
    }
    check_facts(facts)
    if not phrase_in(text, plant):
        raise RuntimeError('plant text')
    row_id = f'v-s1426-{n:02d}'
    check_id(row_id)
    return {
        'id': row_id,
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    total = args.per_task
    if total < 1:
        raise SystemExit(2)
    rows = [build_row(args.seed, index) for index in range(total)]
    seen_ids = set()
    seen_inputs = set()
    wording = {}
    seen_status = set()
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            raise RuntimeError('row')
        if row['sample_no'] != SAMPLE_NO:
            raise RuntimeError('sample')
        folded = ' '.join(row['input'].lower().split())
        if row['id'] in seen_ids or folded in seen_inputs:
            raise RuntimeError('duplicate')
        seen_ids.add(row['id'])
        seen_inputs.add(folded)
        key = wording_key(row['input'])
        wording[key] = wording.get(key, 0) + 1
        for item in row['facts']['items']:
            seen_status.add(item['status'])
    for count in wording.values():
        if count * 2 > total:
            raise RuntimeError('wording')
    if not {'reorder', 'ok'} <= seen_status:
        raise RuntimeError('enum')
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
