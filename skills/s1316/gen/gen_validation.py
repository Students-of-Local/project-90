import argparse
import hashlib
import json

SAMPLE_NO = 1316

VEHICLES = (
    'Redwood Compass 24DL',
    'Kalispell Bunkhouse 28',
    'Ironwood Horizon 31RK',
    'Sable Overland 22',
    'Northline Cabin 19',
    'Brookfield Scout 26FB',
    'Copperline Passport 30',
    'Windrow Haven 33',
    'Fairhaven Drift 18',
    'Stonegate Lantern 29B',
)

WRITERS = (
    'Riley Cho',
    'Sam Ortiz',
    'Jules Hart',
    'Morgan Hale',
    'Avery Quinn',
    'Casey Dunn',
    'Rowan Peck',
    'Blair Soto',
    'Noel Park',
    'Eden Marsh',
)

PRICES = (
    '14', '36', '48', '64', '75', '96', '110', '128', '156', '189', '240',
    '315', '420', '560', '740', '980', '12.5', '18.25', '24.5', '36.75',
    '48.5', '62.25', '79.5', '88.75', '114.5', '132.75', '156.5', '205.25',
    '248.5',
)

FLOATS = (
    '12.5', '18.25', '24.5', '36.75', '48.5', '62.25', '79.5', '88.75',
    '114.5', '132.75', '156.5', '205.25', '248.5',
)

TAXES = (
    '0', '4', '5', '5.5', '6', '6.25', '6.5', '7', '7.25', '7.5', '8',
    '8.25', '8.5', '8.75', '9', '9.5', '10', '10.25',
)

QTY = (1, 2, 3, 4, 5, 6, 8, 12)

KPARTS = (3, 1, 4, 2, 4, 3, 2, 2, 3, 4)
KSTEPS = (4, 2, 3, 3, 4, 2, 4, 3, 2, 3)
MODES = (
    'cents', 'plain', 'dollar_cents', 'dollar', 'cents', 'plain', 'dollar',
    'plain', 'cents', 'dollar',
)
ORDS = ('First', 'Second', 'Third', 'Fourth')

JOBS = (
    (
        'Galley tap stays dry while the pump keeps running',
        (
            ('Fresh water pump head', 'QP'),
            ('Strainer bowl screen', 'SB'),
            ('Inlet elbow fitting', 'IE'),
            ('City check cartridge', 'CC'),
        ),
        (
            'Shut the city spigot and open the galley tap',
            'Unplug the twelve volt lead and cap both hoses',
            'Set the replacement head and screen in the same orientation',
            'Restore city pressure and bleed the galley tap',
        ),
    ),
    (
        'Furnace blower runs but the burner will not light',
        (
            ('Sail switch paddle', 'SP'),
            ('Burner electrode pair', 'BE'),
            ('Limit disk thermostat', 'LD'),
            ('Gas valve coil', 'GV'),
        ),
        (
            'Close the tank valve and kill the thermostat call',
            'Lift the furnace door and note the wire colors',
            'Fit the new paddle and electrode and seat the coil',
            'Open the tank valve and run one full heat call',
        ),
    ),
    (
        'Slide room stops halfway and will not retract',
        (
            ('Slide motor gearbox', 'MG'),
            ('Rack shoe insert', 'RS'),
            ('Wipe bulb seal', 'WB'),
            ('Room limit switch', 'RL'),
        ),
        (
            'Park the room and kill the slide breaker',
            'Crank the manual override until the room is flush',
            'Exchange the gearbox shoe and wipe together',
            'Run the room out and back while watching the seal',
        ),
    ),
    (
        'Awning fabric is torn and the arms will not close',
        (
            ('Awning fabric roll', 'FR'),
            ('Arm spring cartridge', 'AC'),
            ('Roller end cap', 'RE'),
            ('Fabric set screw', 'FS'),
        ),
        (
            'Brace both arms before releasing the roller',
            'Roll the fabric off and bag the old hardware',
            'Install the spring cartridge end cap and set screw',
            'Tension the arms and confirm they lock closed',
        ),
    ),
    (
        'Trailer brakes pull hard to the curb side',
        (
            ('Brake shoe pair', 'BP'),
            ('Drum and bearing', 'DB'),
            ('Grease seal ring', 'GR'),
            ('Magnet return spring', 'MR'),
        ),
        (
            'Chock the wheels and jack the axle onto stands',
            'Pull the drum and lay the old shoes aside',
            'Pack the bearings and fit the new magnet and seal',
            'Adjust the star wheel and roll the coach forward',
        ),
    ),
    (
        'Water heater weeps from the relief opening',
        (
            ('Relief valve core', 'RC'),
            ('Anode rod pencil', 'AP'),
            ('Element flange gasket', 'EG'),
            ('Drain petcock body', 'DP'),
        ),
        (
            'Switch the heater off and let the tank cool',
            'Drain the tank below the fitting',
            'Swap the core rod gasket and petcock',
            'Refill and lift the relief lever once',
        ),
    ),
    (
        'Rear jack sinks overnight on level ground',
        (
            ('Jack cylinder ram', 'JR'),
            ('Pump solenoid block', 'PB'),
            ('Reservoir vent cap', 'VC'),
            ('Foot pad washer', 'FW'),
        ),
        (
            'Block the frame and take the weight off the jack',
            'Bleed the hydraulic line into a pan',
            'Exchange the ram block cap and washer',
            'Cycle the jack down and up and watch for drift',
        ),
    ),
    (
        'Fridge will not stay lit on propane',
        (
            ('Thermistor probe lead', 'TP'),
            ('Eyebrow control board', 'EB'),
            ('Burner orifice spud', 'OS'),
            ('Flue baffle plate', 'FB'),
        ),
        (
            'Kill the gas valve and open the access grille',
            'Pull the probe lead and mark the board connectors',
            'Set the new probe board spud and baffle',
            'Light the fridge on gas and confirm a steady flame',
        ),
    ),
    (
        'Coach batteries do not charge on shore power',
        (
            ('Converter fuse panel', 'FP'),
            ('Battery sense lead', 'SL'),
            ('Cooling fan blade', 'CF'),
            ('Transfer relay cube', 'TR'),
        ),
        (
            'Disconnect shore power and the battery main',
            'Open the converter door and photograph the fuses',
            'Replace the panel lead blade and relay together',
            'Reconnect shore power and confirm the charge lamp',
        ),
    ),
    (
        'Toilet valve leaks onto the bath floor',
        (
            ('Ball valve seal', 'VS'),
            ('Flush nozzle sprayer', 'FN'),
            ('Gate handle lever', 'GH'),
            ('Vent filter cartridge', 'VF'),
        ),
        (
            'Close the termination valve and rinse the bowl',
            'Drop the ball assembly and the nozzle from the flange',
            'Fit the new seal sprayer handle and cartridge',
            'Fill the bowl and check the floor for drips',
        ),
    ),
)

HEADS = (
    'MANUAL CLIP from the fresh-water chapter, Red Cedar Coach Works',
    'DIAGRAM SHEET, curb-side compartment, Lantern Bay RV',
    'VENDOR INVOICE stapled on the job packet, Mesa Fork Service',
    'PARTS COUNTER MEMO, Hollow Pines Garage',
    'FLAT-RATE MANUAL PAGE, Fairwater Coach Barn',
    'WARRANTY PRE-AUTH PACKET, Stone Road RV',
    'SHIFT HANDOFF copied beside the wall diagram, Orchard Bench Service',
    'MICROFICHE PRINT of the frame section, Creek Line Motors',
    'WHITEBOARD COPY from the morning bay meeting, High Bank Trailers',
    'COUNTER BOOK page under the register, North Siding RV',
)

VLINES = (
    'Data plate model:\n@@',
    'Title block on the diagram names coach @@ and stops there.',
    'Invoice header coach:\n@@',
    'Memo subject coach @@.',
    'Manual applicability line: @@',
    'Pre-auth model field @@ left of the serial block.',
    'Coach lettered on the bay board is @@ tonight.',
    'Header strip model @@',
    'Whiteboard top line @@',
    'Book index coach @@',
)

TLINES = (
    'The county sticker inside the parts drawer is @@ on this ticket.',
    'Register window posting: @@ for parts sales in this township.',
    'Add the township schedule @@ before the customer copy prints.',
    'Drawer card shows @@ for every parts sale at this bench.',
    'Posted beside the manual: @@ parts add-on for the county.',
    'Warranty desk uses @@ on hardware, same as the counter.',
    'Incoming tech note says the register is set for @@ this month.',
    'Fiche jacket stamp reads @@ as the parts add-on.',
    'Bay board footer: @@ on hardware only.',
    'Counter book tax line prints @@ under the shop name.',
)

MONEY = (
    'Figures in this schedule are dollars apiece.',
    'Legend amounts are dollars apiece.',
    'Invoice amounts are dollars apiece.',
    'Card amounts are dollars apiece.',
    'Page amounts are dollars apiece.',
    'Authorized amounts are dollars apiece.',
    'Bin amounts are dollars apiece.',
    'Index amounts are dollars apiece.',
    'Board amounts are dollars apiece.',
    'Book amounts are dollars apiece.',
)

PLABELS = (
    'Materials schedule copied from the service manual, in the order printed.',
    'Legend under the diagram, top to bottom.',
    'Hardware lines on the vendor invoice.',
    'Cards the counter set aside for this memo.',
    'Required hardware on the flat-rate page.',
    'Parts the warranty desk authorized.',
    'Bin list copied under the diagram note.',
    'Index lines from the fiche.',
    'Parts copied under the work sequence.',
    'Lines from the counter book.',
)

SLABELS = (
    'Work sequence from the manual margin, in reading order.',
    'Notes penciled on the diagram, in reading order.',
    'Shop sequence stapled behind the invoice.',
    'Order of work the foreman wrote under the cards.',
    'Procedure printed under the flat-rate heading.',
    'Repair order on the pre-auth.',
    'Sequence the outgoing tech left.',
    'Steps printed on the fiche jacket.',
    'Work copied across the whiteboard.',
    'Procedure slip tucked in the counter book.',
)

LABORS = (
    'Labor stays on the clock sheet.',
    'No labor dollars are written on this figure.',
    'This invoice is hardware only.',
    'Clock time is a separate ticket.',
    'Flat rate time is not on this page.',
    'Warranty labor is a different form.',
    'Hours stay on the clock, not on this handoff.',
    'Fiche page has no labor column.',
    'Board shows parts only.',
    'Counter book page is parts and the add-on.',
)

EXTRAS = (
    'Customer declined the cabinet quote from last week.',
    'The winterizing sketch on the back is a different job.',
    'Freight was prepaid and is already signed off.',
    'A second coach in the yard is outside this memo.',
    'The previous page in the manual is a different model.',
    'Photos of the failed hardware are in the sleeve.',
    'The outgoing tech wrote this before lunch.',
    'The fiche card was dusty and was read under the lamp.',
    'Rain started after the board was copied.',
    'The register tape from yesterday was recycled.',
)

SKETCH = (
    '',
    '(sketch, not to scale) [ A ]----[ B ]----[ C ] curb side, door open',
    '',
    '',
    '',
    '',
    '(wall diagram) [ motor ]~~[ rail ]~~[ seal bulb ] door end at the left',
    '',
    '',
    '',
)

ORDER = (
    ('head', 'scene', 'vline', 'money', 'plabel', 'parts', 'slabel', 'steps', 'tline'),
    ('head', 'sketch', 'tline', 'vline', 'slabel', 'steps', 'money', 'plabel', 'parts', 'scene'),
    ('head', 'scene', 'money', 'plabel', 'parts', 'vline', 'tline', 'slabel', 'steps'),
    ('head', 'slabel', 'steps', 'vline', 'scene', 'money', 'plabel', 'parts', 'tline'),
    ('head', 'vline', 'tline', 'slabel', 'steps', 'scene', 'money', 'plabel', 'parts'),
    ('head', 'money', 'plabel', 'parts', 'slabel', 'steps', 'tline', 'scene', 'vline'),
    ('head', 'sketch', 'scene', 'slabel', 'steps', 'money', 'plabel', 'parts', 'vline', 'tline'),
    ('head', 'vline', 'scene', 'money', 'plabel', 'parts', 'slabel', 'steps', 'tline'),
    ('head', 'slabel', 'steps', 'money', 'plabel', 'parts', 'tline', 'scene', 'vline'),
    ('head', 'tline', 'money', 'plabel', 'parts', 'vline', 'scene', 'slabel', 'steps'),
)


def mix(seed, n, block):
    if block == 0:
        return hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return hashlib.sha256(f"{seed}-{n}-{block}".encode()).digest()


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.buf = b''
        self.block = 0

    def _more(self):
        self.buf += mix(self.seed, self.n, self.block)
        self.block += 1

    def u(self, mod):
        while len(self.buf) < 4:
            self._more()
        val = int.from_bytes(self.buf[:4], 'big')
        self.buf = self.buf[4:]
        return val % mod


def take(rng, items, k):
    bag = list(range(len(items)))
    got = []
    for _ in range(k):
        got.append(bag.pop(rng.u(len(bag))))
    got.sort()
    return [items[i] for i in got]


def lot_code(n):
    letters = 'abcdefghijklmnopqrstuvwxyz'
    return letters[n % 26] + letters[(n // 26) % 26] + letters[(n // 676) % 26]


def as_number(text):
    if '.' in text:
        return float(text)
    return int(text)


def render_price(text, mode):
    value = as_number(text)
    if mode == 'plain':
        shown = text
    elif mode == 'dollar':
        shown = '$' + text
    elif mode == 'cents':
        shown = f'{value:,.2f}'
    else:
        shown = '$' + f'{value:,.2f}'
    return value, shown


def tax_show(text, style):
    if style % 2 == 0:
        return text + '%'
    return text + ' percent'


def part_no(seed, n, prefix, j, used):
    bump = 0
    while True:
        raw = hashlib.sha256(f"{seed}-{n}-cat-{j}-{bump}".encode()).digest()
        num = 2400 + int.from_bytes(raw[:2], 'big') % 6000
        letter = 'ABCFGHJKLMN'[raw[2] % 11]
        pn = f'{prefix}-{num}-{letter}'
        if pn not in used:
            used.add(pn)
            return pn
        bump += 1


def fmt_part(style, p):
    name = p['name']
    number = p['number']
    qty = p['qty']
    price = p['price']
    cue = p['cue']
    if style == 0:
        return f'{name}\n    catalog {number}\n    pull {qty}\n    sell {price}\n    shelf note {cue}'
    if style == 1:
        return f'{cue} | {name} | stamp {number} | ticket {price} | need {qty}'
    if style == 2:
        return f'{number}  {name}  {cue}  {price}  take {qty}'
    if style == 3:
        return f'Card for {name}. Stamp {number}. They need {qty}. Counter figure {price}. Marked {cue}.'
    if style == 4:
        return f'{name} / {number} / count {qty} / list {price} / {cue}'
    if style == 5:
        return '\n'.join((
            f'Bin tag {cue}',
            f'Item {name}',
            f'Index {number}',
            f'Pieces {qty}',
            f'Charge column {price}',
        ))
    if style == 6:
        return f'({cue}) {name} [{number}] draw {qty} @ {price}'
    if style == 7:
        return '\n'.join((
            f'Fiche {number}',
            f'Name {name}',
            f'How many {qty}',
            f'Dollars {price}',
            f'Availability {cue}',
        ))
    if style == 8:
        return f'- {name} ({number}): bring {qty}, marked {cue}, at the counter for {price}'
    return f'{number}\n{cue}\n{qty} x {name}\nselling amount {price}'


def fmt_step(style, i, step):
    mark = ORDS[i]
    if style == 0:
        return f'{mark}: {step}'
    if style == 1:
        return f'[{mark}] {step}'
    if style == 2:
        return f'{mark} | {step}'
    if style == 3:
        return f'{mark} - {step}'
    if style == 4:
        return f'{mark}. {step}'
    if style == 5:
        return f'Task {mark}: {step}'
    if style == 6:
        return f'{mark}) {step}'
    if style == 7:
        return f'* {mark} * {step}'
    if style == 8:
        return f'{mark} --> {step}'
    return f'({mark}) {step}'


def scenery(style, c):
    lot = c['lot']
    writer = c['writer']
    packet = c['packet']
    miles = c['miles']
    complaint = c['complaint']
    lot_line = f'Yard lot {lot} holds the coach overnight.'
    who = f'Writer {writer} opened packet {packet} after mileage {miles}.'
    concern = f'Concern from the service writer: {complaint}.'
    rows = [who, lot_line, concern, LABORS[style], EXTRAS[style]]
    if style % 3 == 1:
        rows = [concern, who, EXTRAS[style], lot_line, LABORS[style]]
    elif style % 3 == 2:
        rows = [lot_line, LABORS[style], who, EXTRAS[style], concern]
    return '\n'.join(rows)


def document(style, c):
    parts = '\n\n'.join(fmt_part(style, p) for p in c['parts'])
    steps = '\n'.join(fmt_step(style, i, s) for i, s in enumerate(c['steps']))
    blob = {
        'head': HEADS[style],
        'scene': scenery(style, c),
        'vline': VLINES[style].replace('@@', c['vehicle']),
        'tline': TLINES[style].replace('@@', c['tax']),
        'money': MONEY[style],
        'plabel': PLABELS[style],
        'parts': parts,
        'slabel': SLABELS[style],
        'steps': steps,
        'sketch': SKETCH[style],
    }
    return '\n\n'.join(blob[key] for key in ORDER[style] if blob[key]) + '\n'


def build(seed, n):
    style = n % 10
    rng = Rng(seed, n)
    complaint, catalog, procedure = JOBS[style]
    chosen = take(rng, catalog, KPARTS[style])
    pool = FLOATS if style == 7 else PRICES
    rows = []
    for name, prefix in chosen:
        rows.append({
            'name': name,
            'prefix': prefix,
            'price': pool[rng.u(len(pool))],
            'qty': QTY[rng.u(len(QTY))],
            'status': 'in_stock' if rng.u(2) == 0 else 'order_required',
        })
    tax_text = TAXES[rng.u(len(TAXES))]
    packet = f'{30000 + rng.u(50000):,}'
    miles = f'{40000 + rng.u(20000):,}'
    if style == 3:
        tax_text = '0'
    elif style == 6:
        tax_text = '10.25'
    if style == 8 and tax_text == '0':
        tax_text = '6.5'
    if style == 2:
        rows[-1]['price'] = '1540'
    if style == 8:
        rows[0]['price'] = '0'
    if style == 5:
        for row in rows:
            row['qty'] = 1
    if style == 6:
        rows[0]['qty'] = 12
    if len(rows) == 1:
        rows[0]['status'] = 'in_stock' if n % 2 == 0 else 'order_required'
    elif all(row['status'] == 'in_stock' for row in rows):
        rows[-1]['status'] = 'order_required'
    elif all(row['status'] == 'order_required' for row in rows):
        rows[0]['status'] = 'in_stock'
    display = []
    facts_parts = []
    used = set()
    in_cues = ('in stock', 'on hand')
    out_cues = ('special order', 'backordered', 'not stocked')
    for j, row in enumerate(rows):
        number = part_no(seed, n, row['prefix'], j, used)
        value, shown = render_price(row['price'], MODES[style])
        if row['status'] == 'in_stock':
            cue = in_cues[(n + j) % 2]
        else:
            cue = out_cues[(n + j) % 3]
        display.append({
            'name': row['name'],
            'number': number,
            'qty': str(row['qty']),
            'price': shown,
            'cue': cue,
        })
        facts_parts.append({
            'part_name': row['name'],
            'part_number': number,
            'unit_price': value,
            'quantity': row['qty'],
            'status': row['status'],
        })
    steps = list(procedure[:KSTEPS[style]])
    ctx = {
        'vehicle': VEHICLES[style],
        'tax': tax_show(tax_text, style),
        'parts': display,
        'steps': steps,
        'writer': WRITERS[style],
        'lot': lot_code(n),
        'packet': packet,
        'miles': miles,
        'complaint': complaint,
    }
    facts = {
        'vehicle': VEHICLES[style],
        'tax_rate_percent': as_number(tax_text),
        'parts': facts_parts,
        'steps': steps,
    }
    return {
        'id': f'v-1316-{n:02d}',
        'sample_no': SAMPLE_NO,
        'input': document(style, ctx),
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n), ensure_ascii=True))


if __name__ == '__main__':
    main()
