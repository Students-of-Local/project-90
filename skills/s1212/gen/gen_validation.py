import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1212

WORK_TYPES = [
    'printing',
    'copying',
    'collating',
    'binding',
    'laminating',
    'cutting',
    'folding',
    'other',
]

CUES = {
    'printing': ['print run', 'printing', 'printed'],
    'copying': ['copy run', 'copying', 'copies of'],
    'collating': ['collate', 'collating'],
    'binding': ['bind', 'binding', 'bound'],
    'laminating': ['laminate', 'laminating'],
    'cutting': ['cut to', 'cutting', 'trim'],
    'folding': ['fold', 'folding'],
    'other': ['other operation'],
}

UNITS = ['copies', 'pages', 'sheets', 'sets', 'units']

MATERIALS = [
    'Ivory Cover Stock',
    'Matte Ink Cartridge',
    'Kraft Mailers',
    'Gloss Photo Paper',
    'Chipboard Backers',
    'Foil Stamp Ribbon',
    'Cotton Shop Towels',
    'Black Toner Bottle',
    'Transparent Sleeves',
    'White Envelopes',
    'Corrugated Pads',
    'Amber Vellum',
    'Slate Tab Dividers',
    'Natural Twine',
    'Recycled Cartons',
    'Bronze Clips',
    'Pearl Presentation Covers',
    'Cedar Name Badges',
]

PLACES = [
    'Parks desk',
    'Library reserve',
    'Facilities window',
    'Council clerk',
    'Clinic hallway',
    'Warehouse cage',
    'Training room',
    'Museum shop',
    'Transit office',
    'Harbor records',
]

PREFIXES = ['JO', 'WK', 'ORD', 'TKT', 'SHP', 'REQ', 'MC', 'OP', 'JB', 'FL']

MAT_COUNTS = [1, 3, 2, 4, 2, 1, 3, 2, 4, 3]

WORK_LINES = {
    'print run': 'Operators will handle a print run from the approved master.',
    'printing': 'Operators will handle printing from the approved master.',
    'printed': 'The pieces are to be printed from the approved master.',
    'copy run': 'Operators will start a copy run from the approved master.',
    'copying': 'Operators will handle copying from the approved master.',
    'copies of': 'Operators will make copies of the approved master.',
    'collate': 'Operators will collate the sections by hand.',
    'collating': 'Operators will handle collating the sections by hand.',
    'bind': 'Operators will bind the piece on the left edge.',
    'binding': 'Operators will handle binding on the left edge.',
    'bound': 'The piece is to be bound on the left edge.',
    'laminate': 'Operators will laminate both faces.',
    'laminating': 'Operators will handle laminating both faces.',
    'cut to': 'Operators will cut to the final size shown on the proof.',
    'cutting': 'Operators will handle cutting down to the final size.',
    'trim': 'Operators will trim the edges before packing.',
    'fold': 'Operators will fold the piece into thirds.',
    'folding': 'Operators will handle folding into thirds.',
    'other operation': 'Operators will hold the job for other operation until the lead assigns a machine.',
}


def digest_int(seed, label):
    return int.from_bytes(hashlib.sha256(f'{seed}-{label}'.encode()).digest(), 'big')


def pick_int(seed, label, lo, hi):
    return lo + digest_int(seed, label) % (hi - lo + 1)


def allocate(seed, label, lo, hi, reserved):
    span = hi - lo + 1
    start = digest_int(seed, label) % span
    for step in range(span):
        value = lo + (start + step) % span
        if value not in reserved:
            return value
    raise RuntimeError(label)


def choose_names(seed, index, count):
    picked = []
    cursor = 0
    while len(picked) < count:
        name = MATERIALS[pick_int(seed, f'matname-{index}-{cursor}', 0, len(MATERIALS) - 1)]
        cursor += 1
        if name not in picked:
            picked.append(name)
    return picked


def production_bounds(index):
    slot = index % 10
    if slot == 0:
        return 1, 9
    if slot == 1:
        return 20000, 75000
    if slot == 2:
        return 1000, 9999
    if slot == 6:
        return 100, 999
    return 12, 850


def material_bounds(index, material_index):
    slot = index % 10
    if slot in (0, 4) and material_index == 0:
        return 1, 3
    if slot % 2 == 0:
        return 2, 75
    return 1500, 9000


def cue_for(seed, index, work_type, unit):
    cues = CUES[work_type]
    if unit != 'copies':
        narrowed = [cue for cue in cues if 'copies' not in cue.split()]
        if narrowed:
            cues = narrowed
    return cues[pick_int(seed, f'cue-{index}', 0, len(cues) - 1)]


def shown_qty(value):
    return format(value, ',')


def stock_block(slot, materials):
    lines = []
    for row in materials:
        name = row['name']
        qty = shown_qty(row['quantity'])
        if slot == 0:
            lines.append(f'  {name}: {qty}')
        elif slot == 1:
            lines.append(f'- {name} ({qty})')
        elif slot == 2:
            lines.append(f'Draw {qty} of {name}.')
        elif slot == 3:
            lines.append(f'Already staged: {name} at {qty}.')
        elif slot == 4:
            lines.append(f'{name}    {qty}')
        elif slot == 5:
            lines.append(f'material row | {name} | {qty}')
        elif slot == 6:
            lines.append(f'{name} x {qty}')
        elif slot == 7:
            lines.append(f'Issue {qty} of {name}.')
        elif slot == 8:
            lines.append(f'Stage {qty} of {name} before noon.')
        else:
            lines.append(f'Stores will hold aside {qty} of {name}.')
    if slot == 6:
        return '; '.join(lines)
    if slot == 9:
        return ' '.join(lines)
    return '\n'.join(lines)


def render_order(slot, job_id, work_line, quantity, unit, materials, place):
    stock = stock_block(slot, materials)
    produced = f'{shown_qty(quantity)} {unit}'
    if slot == 0:
        return (
            'IN-PLANT REPRO SHOP\n'
            'JOB JACKET\n'
            f'Job order {job_id} is posted for {place}.\n'
            'Stock pull\n'
            f'{stock}\n'
            f'{work_line}\n'
            f'When the bench is done, deliver {produced} to {place}.\n'
            'Keep the master at the bench until the clerk signs the jacket.'
        )
    if slot == 1:
        return (
            'From: Scheduling\n'
            'To: Machine operators\n'
            f'Subject: Night work for {place}\n'
            '\n'
            f'Please finish {produced} before the lobby closes.\n'
            f'{work_line}\n'
            f'Shelf list for job order {job_id}:\n'
            f'{stock}\n'
            'Reply on this note if the shelf is short.'
        )
    if slot == 2:
        return (
            'TRAVELER CARD\n'
            f'Walk this card with job order {job_id}.\n'
            f'{stock}\n'
            f'{work_line}\n'
            f'Stop when the finished stack equals {produced}.\n'
            f'Initial each line as it is finished and drop the card at {place}.'
        )
    if slot == 3:
        return (
            f'Shift handoff for {place}\n'
            f'Open job order {job_id} stays with the incoming crew.\n'
            f'{work_line}\n'
            f'They still owe the desk {produced}.\n'
            f'{stock}\n'
            'The outgoing crew left the feeder loaded.'
        )
    if slot == 4:
        return (
            'DEPARTMENT WORK SLIP\n'
            f'Office: {place}\n'
            f'Finished amount requested: {produced}\n'
            f'{work_line}\n'
            'Supplies\n'
            f'{stock}\n'
            f'Quote job order {job_id} if the office calls about this slip.\n'
            'Regular hours only. No lobby handoff after the window closes.'
        )
    if slot == 5:
        return (
            f'Floor log for {place}\n'
            f'{stock}\n'
            f'Reference job order {job_id} in the margin.\n'
            f'{work_line}\n'
            f'Target for the log: {produced}.\n'
            'Setup was checked against the proof on the clipboard.'
        )
    if slot == 6:
        return (
            'Board note\n'
            f'Output to post for {place}: {produced}.\n'
            f'{work_line}\n'
            f'Bring {stock}.\n'
            f'Chalk job order {job_id} on the carton.\n'
            'Wipe the note once the carton leaves the room.'
        )
    if slot == 7:
        return (
            f'Internal requisition for {place}\n'
            f'Form number {job_id}.\n'
            f'{work_line}\n'
            'Issue list\n'
            f'{stock}\n'
            f'The room was asked to produce {produced}.\n'
            'File the form with the office packet after issue.'
        )
    if slot == 8:
        return (
            'Dispatch note\n'
            f'{work_line}\n'
            f'Pallet label {job_id} goes to {place}.\n'
            f'{stock}\n'
            f'Release {produced} once the pallet is complete.\n'
            'The afternoon truck is the last pickup from this dock.'
        )
    return (
        'Memorandum\n'
        f'To the machine operators serving {place}.\n'
        f'Complete job order {job_id} during regular hours.\n'
        f'{stock}\n'
        f'The finished delivery should total {produced}.\n'
        f'{work_line}\n'
        'Return the memorandum clipped to the delivery.'
    )


def build_row(seed, index):
    work_type = WORK_TYPES[(pick_int(seed, 'work-origin', 0, len(WORK_TYPES) - 1) + index) % len(WORK_TYPES)]
    unit = UNITS[(pick_int(seed, 'unit-origin', 0, len(UNITS) - 1) + index) % len(UNITS)]
    cue = cue_for(seed, index, work_type, unit)
    place = PLACES[pick_int(seed, f'place-{index}', 0, len(PLACES) - 1)]
    job_num = pick_int(seed, f'jobnum-{index}', 1000, 9999)
    job_id = f'{PREFIXES[index % len(PREFIXES)]}-{job_num}'
    low, high = production_bounds(index)
    quantity = allocate(seed, f'qty-{index}', low, high, {job_num})
    reserved = {job_num, quantity}
    materials = []
    for material_index, name in enumerate(choose_names(seed, index, MAT_COUNTS[index % 10])):
        low, high = material_bounds(index, material_index)
        material_qty = allocate(seed, f'mq-{index}-{material_index}', low, high, reserved)
        reserved.add(material_qty)
        materials.append({'name': name, 'quantity': material_qty})
    text = render_order(index % 10, job_id, WORK_LINES[cue], quantity, unit, materials, place)
    return {
        'id': f'v-1212-{index:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': {
            'job_id': job_id,
            'work_type': work_type,
            'quantity': quantity,
            'unit': unit,
            'materials': materials,
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for index in range(args.per_task):
        sys.stdout.write(json.dumps(build_row(args.seed, index), ensure_ascii=True))
        sys.stdout.write('\n')


if __name__ == '__main__':
    main()
