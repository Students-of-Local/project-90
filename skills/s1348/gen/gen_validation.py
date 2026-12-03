import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1348

SHOPS = [
    'Ridgeline Cycle Works',
    'Maple Street Bike Shop',
    'North Pier Cycles',
    'Cedar Bend Bicycle Co',
    'Lantern Alley Repair',
    'West Fork Wheelworks',
    'Quarry Road Bikes',
    'Elm Court Cycle',
    'Bayview Spoke Shop',
    'Ironbridge Bike Repair',
    'Hollow Creek Cycles',
    'Pine Marker Bicycles',
]

SUPPLIERS = [
    'Harbor Supply Co',
    'Summit Parts Wholesale',
    'Lakeshore Components',
    'Red Oak Distributors',
    'Prairie Rim Supply',
    'Copperline Bicycle Parts',
    'Fieldstone Components',
    'Northwind Parts House',
    'Meridian Cycle Supply',
    'Oak and Spoke Wholesale',
    'Brightwater Components',
    'Kestrel Parts Co',
]

PARTS = [
    '700c rear wheel 32H',
    'brake pad set road',
    '26 inch inner tube presta',
    '9-speed chain 116 links',
    'front derailleur clamp 31.8',
    'saddle rails chromoly',
    'pedal pair platform alloy',
    'rim tape roll 18mm',
    'shifter cable housing 4mm',
    'bottom bracket BSA 68mm',
    'cassette 11-32 8-speed',
    'handlebar tape black',
    'disc rotor 160mm 6-bolt',
    'fender set steel 700c',
    'chainring 34t 104bcd',
    'stem 90mm 7 degree',
    'grip pair brown',
    'spoke 2.0 x 290mm',
    'crank arm left 170mm',
    'headset cartridge sealed',
]

CUES = {
    'order': ('in stock', 'order'),
    'backorder': ('backorder', 'back-ordered'),
    'discontinued': ('discontinued', 'no longer stocked'),
}

PLANS = (
    ('order',),
    ('order', 'backorder', 'order'),
    ('discontinued', 'order', 'order', 'backorder', 'order'),
    ('backorder', 'order'),
    ('order', 'order', 'discontinued', 'order'),
    ('order', 'backorder', 'order', 'discontinued', 'order', 'backorder'),
    ('order', 'discontinued'),
    ('order', 'order', 'backorder'),
    ('backorder', 'order', 'discontinued', 'order'),
    ('order', 'order', 'order', 'backorder', 'discontinued'),
)

NOTES = (
    'The touring bike needs the parts before the Saturday ride clinic.',
    'A flat fix is waiting, and the customer is coming back tomorrow.',
    'The apprentice trued a spare, but the replacement still has to go on the list.',
    'Do not pull retail display stock for this.',
    'The stand schedule is full through Thursday.',
    'Payment stays on the house account.',
    'No substitute specs, even when a similar part looks cheaper.',
    'The buyer already checked the loft and these are the holes.',
)

PATTERNS = (
    'Ship {qty} of the {part} for the bicycle on the stand at ${money}, marked {cue}.',
    'Truck line names {part}, take {qty}, at ${money}, shown as {cue}, for the repair bench.',
    'Work order needs {part}, count {qty}, at USD {money}, listed {cue}, so the city bike can leave.',
    'Portal row has {part} with {qty} requested at ${money}, flagged {cue}, for the weekend freight.',
    'Read back {part}, send {qty}, at ${money}, called {cue}, and the clerk confirmed the spec.',
    'Weekly list adds {part} for {qty} builds at USD {money}, noted {cue}, after the loft was checked.',
    'Pad entry {part} tells the counter to send {qty} at ${money}, tagged {cue}, before noon.',
    'Will-call loads {qty}, item {part}, at ${money} each, printed {cue}, so the driver grabs the right box.',
    'Courier slip carries {part}, {qty} pieces, at ${money}, stamped {cue}, bagged for the alley.',
    'Bring {part} down from the loft, {qty} pieces, at USD {money}, chalked {cue}, before the doors open.',
)

WRAPPERS = [
'''Message from the service counter

This goes to the order desk at {supplier}.
The buyer wrote it {date} after looking through the stands.
Please order these bicycle parts for the crimson commuter and do not swap specs.
{note}

{block}

Charge the bench account for {shop}. Leave the cartons at the alley door.
''',
'''FAX TRANSMITTAL

Destination wholesaler: {supplier}
Originating bench: {shop}
Stamp {date}

Order the bicycle parts on this transmittal for the amber hybrid. Ignore the pencil scratch about a different rotor. The typed lines are the ones to pick.
{note}

{block}

No extra pages. Ask for a voice confirmation if a line will miss the truck.
''',
'''WORK ORDER PACKET

{shop} opened this packet {date}. Two city bikes are in stands for wheel and brake work, tagged with painter tape. The buyer is ready to order bicycle parts from {supplier} rather than waiting on a walk-in.
{note}

{block}

Retail hangers are not part of this release. The moss-green frame can leave once these land.
''',
'''DEALER CART PRINTOUT

Account at {supplier}. The portal timed out once, and this printout is the cart that was actually submitted.
{block}
This cart is the order for bicycle parts, placed for {shop}.
Saved {date}. {note}
The cobalt road bike stays in the stand until the cart ships.
''',
'''OUTBOUND CALL LOG

{date}
{shop} parts line called {supplier}. The clerk put the buyer on hold, then repeated each line.
The call is to order bicycle parts for the slate touring frame.
{note}

{block}

The buyer accepted the read-back and asked that nothing be substituted.
''',
'''WEEKLY SHORTAGE NOTE

{date}
Use this note to order bicycle parts. Last week short list was already received. This note is only the new shortage for the ochre city bike.
{note}

{block}

Send the bill to {supplier} and keep the packing slip for {shop}.
''',
'''COUNTER PAD COPY

House: {shop}
The top sheet of the pad got coffee on it. The lines below were copied clean for the indigo mixte.
The pad is the order for bicycle parts.
{note}

{block}

Wholesaler to call: {supplier}. Copied {date}.
''',
'''WILL-CALL SLIP

Driver window {date}. Will-call is how we order bicycle parts for the sand-colored commuter. Stage boxes on the will-call shelf, not the sales floor.
Vendor {supplier}.
{note}

{block}

Bench name on the tag: {shop}.
''',
'''COURIER RELEASE

Hand to {supplier} with the morning courier.
{block}
The courier is carrying the order for bicycle parts for the plum step-through. The courier refuses loose spokes, so bag small hardware before pickup.
Release written {date} by {shop}.
{note}
''',
'''{block}
Chalk copied {date}. This chalk is today order for bicycle parts for the ivory gravel bike. The loft light is out, so the buyer copied this from the board by the grinder.
{note}
Supplier named on the board: {supplier}.
Shop named under the date: {shop}.
''',
]


def entropy(seed, n):
    block = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    out = bytearray(block)
    while len(out) < 256:
        block = hashlib.sha256(block).digest()
        out.extend(block)
    return bytes(out)


def money_token(value, comma):
    if isinstance(value, int) and not isinstance(value, bool):
        if comma and value >= 1000:
            return f'{value:,}'
        return str(value)
    text = f'{value:.2f}'.rstrip('0').rstrip('.')
    if not (comma and value >= 1000):
        return text
    whole, dot, frac = text.partition('.')
    return f'{int(whole):,}' + (dot + frac if dot else '')


def build_lines(data, plan, comma, row_index):
    used = []
    lines = []
    for n, status in enumerate(plan):
        base = 20 + n * 8
        idx = data[base] % len(PARTS)
        guard = 0
        while idx in used and guard < len(PARTS):
            idx = (idx + 1) % len(PARTS)
            guard += 1
        used.append(idx)
        cents = (0, 25, 50, 75)[data[base + 1] % 4]
        if data[base + 3] % 5 == 0:
            dollars = 1100 + data[base + 2] % 700
        else:
            dollars = 6 + data[base + 2] % 80
        qty = 1 + data[base + 4] % 9
        if cents == 0:
            value = dollars
        else:
            value = dollars + cents / 100.0
        cue = CUES[status][(data[base + 5] + n + row_index) % 2]
        lines.append({
            'part_name': PARTS[idx],
            'quantity': qty,
            'unit_price': value,
            'status': status,
            'cue': cue,
            'price_text': money_token(value, comma),
        })
    return lines


def build_row(seed, i):
    data = entropy(seed, i)
    plan = PLANS[i % len(PLANS)]
    comma = (i % 2 == 0)
    lines = build_lines(data, plan, comma, i)
    if i % 10 == 0:
        lines[0]['quantity'] = 1
    elif i % 10 == 6:
        lines[0]['quantity'] = 24
    if i % 10 in (4, 5):
        dollars = 1000 + data[15] % 800
        lines[-1]['unit_price'] = dollars
        lines[-1]['price_text'] = money_token(dollars, comma)
    elif i % 10 == 1:
        lines[0]['unit_price'] = 6.25
        lines[0]['price_text'] = money_token(6.25, comma)
    shop = SHOPS[(data[0] + i) % len(SHOPS)]
    supplier = SUPPLIERS[(data[1] + i * 3) % len(SUPPLIERS)]
    year = 2024 + data[6] % 3
    month = 1 + data[7] % 12
    day = 1 + data[8] % 28
    order_date = f'{year:04d}-{month:02d}-{day:02d}'
    note = NOTES[data[5] % len(NOTES)]
    block = '\n'.join(
        PATTERNS[i % len(PATTERNS)].format(
            part=line['part_name'],
            qty=line['quantity'],
            money=line['price_text'],
            cue=line['cue'],
        )
        for line in lines
    )
    text = WRAPPERS[i % len(WRAPPERS)].format(
        shop=shop,
        supplier=supplier,
        date=order_date,
        note=note,
        block=block,
    ).strip()
    facts = {
        'shop': shop,
        'supplier': supplier,
        'order_date': order_date,
        'lines': [
            {
                'part_name': line['part_name'],
                'quantity': line['quantity'],
                'unit_price': line['unit_price'],
                'status': line['status'],
            }
            for line in lines
        ],
    }
    return {
        'id': f'v-s1348-{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for i in range(args.per_task):
        sys.stdout.write(json.dumps(build_row(args.seed, i), ensure_ascii=False))
        sys.stdout.write('\n')


if __name__ == '__main__':
    main()
