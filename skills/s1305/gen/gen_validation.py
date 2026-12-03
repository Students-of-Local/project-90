import argparse
import hashlib
import json
import sys


MARKS = (
    'ash', 'birch', 'cedar', 'elm', 'fir', 'gum',
    'hazel', 'ivy', 'juniper', 'larch', 'maple', 'oak',
)

CLIENTS = (
    'Pine Hollow Homes',
    'Westfield Library Board',
    'Ada Quinn',
    'Northline Property Group',
    'Elm Street HOA',
    'Brightwater Cafe',
    'Keller Grain Cooperative',
    'Sable Ridge Apartments',
    'Orchard Lane Church',
    'Mesa Transit Shed',
    'Red Cedar Construction',
    'Lakeshore Finish Crew',
    'Ironwood Interiors',
    'Summit Framing Company',
    'Harper Mills',
    'Blue Heron Bakery',
    'Canton Fieldhouse',
    'Willow Creek Clinic',
    'Juniper Day School',
    'Hartwell Boat Works',
)

JOBS = (
    'Front Porch Stair Replacement',
    'Basement Storage Shelves',
    'Cafe Counter Rebuild',
    'Library Window Sills',
    'Grain Bin Stair Landing',
    'Choir Loft Railing',
    'Shed Door Frame',
    'Apartment Closet Built-ins',
    'Kitchen Pass-through Header',
    'Loading Dock Bumper Board',
    'Office Wall Blocking',
    'Clinic Handrail Repair',
    'Bakery Display Base',
    'Fieldhouse Bench Run',
    'School Cubbies',
    'Boat Shed Loft',
    'Porch Skirting',
    'Mudroom Bench',
    'Hallway Linen Cabinet',
    'Warehouse Mezzanine Gate',
)

ITEMS = (
    'Cedar decking board',
    'Galvanized joist hanger',
    'Construction adhesive tube',
    'Exterior door slab',
    'Pine stair tread',
    'Oak handrail blank',
    'Concrete anchor bolt',
    'Birch plywood sheet',
    'Finish nail carton',
    'Weather barrier roll',
    'Cabinet hinge pair',
    'Subfloor panel',
    'Primed casing stock',
    'Lag screw pack',
    'Cedar shingle bundle',
    'Blocking scrap bag',
    'Aluminum drip edge',
    'Felt underlayment roll',
    'Pocket door track',
    'Stair bracket set',
)

SUPPLIERS = (
    'Red Maple Lumber',
    'Hill County Hardware',
    'Plainfield Millwork',
    'Oak River Supply',
    'North Lot Hardware',
    'Fieldstone Fasteners',
    'Lowland Mill',
    'Harbor Joinery Shop',
    'West Cut Lumber',
    'Gray Owl Hardware',
)

HOURS_HALF = (0.5, 1.5, 2.5, 3.5, 6.5, 7.5, 8.5, 14.5, 16.5, 18.5, 22.5, 30.5, 36.5)
HOURS_INT = (4, 6, 8, 12, 16, 20, 24, 32, 40)
HOURS_HEAVY = (48, 60, 72, 80, 96, 120)
RATES = (42, 48, 52, 55, 58, 62, 68, 75, 84, 90)
RATES_HALF = (42.5, 47.5, 52.5, 57.5, 62.5, 67.5, 72.5)
MARKUPS = (4, 5, 6, 8, 9, 10, 12, 15, 18, 20, 25)
QTYS = (2, 3, 4, 6, 8, 12, 16, 18, 24, 30, 36, 48, 60, 72)
QTYS_BIG = (1000, 1250, 1500, 2400, 3600)
PRICES = (3, 4, 6, 8, 9, 11, 14, 18, 24, 27, 32, 36, 45, 54, 68, 85, 120, 180)
PRICES_HALF = (3.5, 6.5, 8.5, 9.5, 14.5, 19.5, 24.5, 27.5, 36.5, 42.5, 48.5)
PRICES_HIGH = (240, 375, 640, 875, 1280)

PROFILES = (
    {'aud': 'client', 'n': 3, 'hours': 'half', 'rate': 'int', 'mark': 'pct', 'price': 'half', 'qty': 'norm'},
    {'aud': 'employer', 'n': 1, 'hours': 'int', 'rate': 'half', 'mark': 'word', 'price': 'int', 'qty': 'norm'},
    {'aud': 'client', 'n': 4, 'hours': 'half', 'rate': 'int', 'mark': 'zero', 'price': 'half', 'qty': 'norm'},
    {'aud': 'employer', 'n': 2, 'hours': 'heavy', 'rate': 'int', 'mark': 'word', 'price': 'int', 'qty': 'norm'},
    {'aud': 'client', 'n': 2, 'hours': 'int', 'rate': 'half', 'mark': 'pct', 'price': 'int', 'qty': 'big'},
    {'aud': 'employer', 'n': 3, 'hours': 'half', 'rate': 'int', 'mark': 'halfword', 'price': 'half', 'qty': 'norm'},
    {'aud': 'client', 'n': 1, 'hours': 'half', 'rate': 'int', 'mark': 'pct', 'price': 'high', 'qty': 'one'},
    {'aud': 'employer', 'n': 4, 'hours': 'int', 'rate': 'half', 'mark': 'word', 'price': 'int', 'qty': 'norm'},
    {'aud': 'client', 'n': 2, 'hours': 'heavy', 'rate': 'half', 'mark': 'pct', 'price': 'int', 'qty': 'norm'},
    {'aud': 'employer', 'n': 3, 'hours': 'tiny', 'rate': 'int', 'mark': 'pct', 'price': 'int', 'qty': 'big'},
)

DUTY = (
    'Standing duty on outside work is to prepare cost estimates for clients. From this folder, prepare a cost estimate for the client.',
    'Standing duty on in-house work is to prepare cost estimates for employers. From this folder, prepare a cost estimate for the employer.',
    'Before the homeowner meeting, prepare a cost estimate for the client.',
    'Payroll asked the shop to prepare a cost estimate for the employer.',
    'Bid desk note: prepare a cost estimate for the client and leave every sheet untotaled.',
    'Foreman request: prepare a cost estimate for the employer.',
    'Bring an unsigned sheet and prepare a cost estimate for the client.',
    'Maintenance desk: prepare a cost estimate for the employer before the crew is booked.',
    'Proposal backup. Prepare a cost estimate for the client from the untotaled lines.',
    'Plant request: prepare a cost estimate for the employer.',
)

MESS = (
    'Old stair stock was hauled off and is not on this order.',
    'The crew already has sawhorses, so none are listed here.',
    'Paint stays with the owner and stays outside this packet.',
    'A crossed-off phone note about extra trim is not part of the takeoff.',
    'Access is the side yard, and the alley gate stays shut.',
    'Haul-off finished last week and stays outside this request.',
    'The meeting is at the kitchen table, and the drawings stay in the trailer.',
    'Night work is refused, and the day shift has nothing extra listed.',
    'Scaffold belongs to the company and is not on the yard backup.',
    'The engineer will walk the mezzanine after the number is prepared.',
)

VEND = (
    'Supplier on the invoice: {name}.',
    'Company yard account: {name}.',
    'Figures were taken from {name}.',
    'Column figures were copied from {name}.',
    'Bought from {name}.',
    'Issue filled at {name}.',
    'Yard quote in the folder is from {name}.',
    'Stock comes from {name}.',
    'Backup was taken at {name}.',
    'Stores desk is {name}.',
)


class Bag:
    def __init__(self, seed, n):
        self.state = hashlib.sha256(f'{seed}-{n}'.encode()).digest()

    def num(self, mod):
        self.state = hashlib.sha256(self.state).digest()
        return int.from_bytes(self.state[:8], 'big') % mod


def plain(value):
    number = float(value)
    if number == int(number):
        whole = int(number)
        if abs(whole) >= 1000:
            return f'{whole:,}'
        return str(whole)
    return f'{number:.2f}'.rstrip('0').rstrip('.')


def money(value):
    number = float(value)
    if number == int(number):
        return '$' + plain(value)
    return f'${number:.2f}'


def percent_text(value, wordy):
    body = plain(value)
    if wordy:
        return body + ' percent'
    return body + '%'


def stated(text, phrase):
    if not phrase or not phrase.strip():
        return False
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before_ok = at == 0 or not text[at - 1].isalnum()
        after = at + len(phrase)
        after_ok = after == len(text) or not text[after].isalnum()
        if before_ok and after_ok:
            return True
        start = at + 1


def folder_mark(i):
    n = len(MARKS)
    parts = [MARKS[i % n]]
    value = i // n
    while value:
        parts.append(MARKS[value % n])
        value //= n
    return ' '.join(parts)


def choose_name(bag, pool, blocked):
    start = bag.num(len(pool))
    for step in range(len(pool)):
        name = pool[(start + step) % len(pool)]
        if any(name in other or other in name for other in blocked):
            continue
        return name
    raise RuntimeError('name')


def choose_items(bag, n, blocked):
    picked = []
    guard = 0
    while len(picked) < n:
        guard += 1
        if guard > 500:
            raise RuntimeError('items')
        name = ITEMS[bag.num(len(ITEMS))]
        if name in picked:
            continue
        if any(name in other or other in name for other in list(blocked) + picked):
            continue
        picked.append(name)
    return picked


def pick_unique(bag, pool, used):
    start = bag.num(len(pool))
    for step in range(len(pool)):
        value = pool[(start + step) % len(pool)]
        if float(value) not in used:
            used.add(float(value))
            return value
    value = 5000 + bag.num(4000)
    while float(value) in used:
        value += 1
    used.add(float(value))
    return value


def item_block(materials, kind):
    chunks = []
    for row in materials:
        item = row['item']
        qty = plain(row['quantity'])
        price = money(row['unit_price'])
        if kind == 0:
            chunks.append('\n'.join((
                item,
                f'Pieces written on the yard ticket come to {qty}.',
                f'The yard ticket charges {price} apiece.',
            )))
        elif kind == 1:
            chunks.append(f'Stores will issue {item}, count {qty}, ticket {price} apiece.')
        elif kind == 2:
            chunks.append(
                f'On the walk, {item} was counted at {qty} pieces, with the yard at {price} apiece.'
            )
        elif kind == 3:
            chunks.append(f'{item} | {qty} | {price}')
        elif kind == 4:
            chunks.append(f'{item} - {qty} pieces - {price} apiece')
        elif kind == 5:
            chunks.append(f'At {price} apiece, the stores issue lists {qty} of {item}.')
        elif kind == 6:
            chunks.append(
                f'Bring {item} for this meeting: the count is listed as {qty} and the yard shows {price} apiece.'
            )
        elif kind == 7:
            chunks.append(
                f'Issue line for {item}. Count comes to {qty}. Apiece charge comes to {price}.'
            )
        elif kind == 8:
            chunks.append(
                f'Backup ticket shows {price} apiece for {item}, and the count comes to {qty}.'
            )
        elif kind == 9:
            chunks.append(f'{item} / count {qty} / apiece {price}')
        else:
            raise RuntimeError('kind')
    return '\n\n'.join(chunks)


def paragraphs(kind, ctx):
    client = ctx['client']
    job = ctx['job']
    hours = ctx['hours']
    rate = ctx['rate']
    mark = ctx['mark']
    items = ctx['items']
    duty = ctx['duty']
    mess = ctx['mess']
    vendor = ctx['vendor']
    tag = ctx['tag']
    if kind == 0:
        return [
            'WORK ORDER AND YARD INVOICE',
            f'Outside party on the work order: {client}.',
            f'Scope line on the work order: {job}.',
            duty,
            vendor,
            mess,
            items,
            f'Hours sit on the time slip, which books {hours} against this scope.',
            f'The hourly charge on the crew slip is posted as {rate} an hour.',
            f'Markup on material is carried on the office card, which prints {mark} on material.',
            f'Packet tag {tag}.',
        ]
    if kind == 1:
        return [
            'IN-HOUSE ESTIMATE REQUEST',
            duty,
            f'Employer on this request: {client}.',
            f'Hours sit with payroll, and the time slip books {hours} on the company crew.',
            f'Crew charge posted on that slip: {rate} an hour.',
            'Purchasing register, still untotaled:',
            items,
            f'The stores rule under the register prints {mark} on material.',
            f'Shop folder title: {job}.',
            vendor,
            mess,
            f'File under {tag}.',
        ]
    if kind == 2:
        return [
            'SITE WALK NOTES',
            f'Scope seen on the walk: {job}.',
            items,
            f'Walk sheet footer prints {mark} on material, decided before the walk.',
            f'The time slip brought back from the walk books {hours} for the crew.',
            f'Hourly charge noted on the slip is posted as {rate} an hour.',
            f'Outside party for the bid: {client}.',
            duty,
            vendor,
            mess,
            f'Drawer card {tag}.',
        ]
    if kind == 3:
        return [
            'TAKEOFF SCHEDULE',
            'Description | Pieces | Apiece',
            items,
            f'Crew slip beside the schedule posts {rate} an hour.',
            f'The same slip books {hours} for the crew on this scope.',
            f'Schedule footer prints {mark} on material.',
            f'Scope named on the schedule: {job}.',
            f'Outside party named on the schedule: {client}.',
            duty,
            vendor,
            mess,
            f'Bin card {tag}.',
        ]
    if kind == 4:
        return [
            'BID SOURCE FOLDER',
            f'Outside party: {client}.',
            items,
            f'Job written on the bid jacket: {job}.',
            f'Jacket note prints {mark} on material.',
            f'Crew charge copied onto the jacket is posted as {rate} an hour.',
            f'Time slip clipped behind the jacket books {hours} for the crew.',
            duty,
            vendor,
            mess,
            f'Jacket tag {tag}.',
        ]
    if kind == 5:
        return [
            'STORES ISSUE AND TIME SLIP',
            items,
            duty,
            f'Stores footer prints {mark} on material.',
            f'Time slip stapled to the issue books {hours} for the company crew.',
            f'That slip posts {rate} an hour.',
            f'Work name on the issue: {job}.',
            f'Employer named on the issue: {client}.',
            vendor,
            mess,
            f'Cage card {tag}.',
        ]
    if kind == 6:
        return [
            'CLIENT MEETING PACKET',
            f'Outside party meeting us: {client}.',
            f'Work they want estimated: {job}.',
            items,
            f'Time slip in the packet books {hours} for the crew.',
            f'Hourly charge in the packet is posted as {rate} an hour.',
            f'Office card in the packet prints {mark} on material.',
            duty,
            vendor,
            mess,
            f'Meeting tag {tag}.',
        ]
    if kind == 7:
        return [
            'MAINTENANCE DESK MEMO',
            f'In-house scope: {job}.',
            items,
            f'Desk time slip books {hours} for the company crew.',
            f'Desk card prints {mark} on material.',
            f'Crew charge on the desk copy is posted as {rate} an hour.',
            f'Employer on the memo: {client}.',
            duty,
            vendor,
            mess,
            f'Memo tag {tag}.',
        ]
    if kind == 8:
        return [
            'CREW SLIP WITH YARD BACKUP',
            f'Crew charge on the slip is posted as {rate} an hour.',
            f'The slip books {hours} for the crew.',
            'Yard backup, not yet extended:',
            items,
            f'Backup footer prints {mark} on material.',
            f'Outside party on the slip: {client}.',
            f'Scope on the slip: {job}.',
            duty,
            vendor,
            mess,
            f'Slip tag {tag}.',
        ]
    if kind == 9:
        return [
            'PLANT WORK REQUEST',
            f'Plant card prints {mark} on material before any extension.',
            items,
            f'A short time slip with the request books {hours} for the company crew.',
            f'Crew charge written on the request is posted as {rate} an hour.',
            f'Work named on the request: {job}.',
            f'Employer named on the request: {client}.',
            duty,
            vendor,
            mess,
            f'Plant tag {tag}.',
        ]
    raise RuntimeError('template')


def make_id(i):
    body = f't1305-{i:02d}' if i < 100 else f't1305-{i}'
    if not 1 <= len(body) <= 40:
        raise RuntimeError('id')
    return 'v-' + body


def build_row(seed, i):
    kind = i % 10
    profile = PROFILES[kind]
    bag = Bag(seed, i)
    client = choose_name(bag, CLIENTS, [])
    job = choose_name(bag, JOBS, [client])
    items = choose_items(bag, profile['n'], [client, job])
    supplier = choose_name(bag, SUPPLIERS, [client, job, *items])
    used = set()
    hours = None
    markup = None
    if profile['hours'] == 'tiny':
        hours = 0.5
        used.add(0.5)
    if profile['mark'] == 'zero':
        markup = 0
        used.add(0.0)
    elif profile['mark'] == 'halfword':
        markup = 12.5
        used.add(12.5)
    if hours is None:
        pool = {'half': HOURS_HALF, 'int': HOURS_INT, 'heavy': HOURS_HEAVY}[profile['hours']]
        hours = pick_unique(bag, pool, used)
    if markup is None:
        markup = pick_unique(bag, MARKUPS, used)
    rate = pick_unique(bag, RATES_HALF if profile['rate'] == 'half' else RATES, used)
    materials = []
    for index, item in enumerate(items):
        if profile['qty'] == 'one':
            if 1.0 in used:
                qty = pick_unique(bag, QTYS, used)
            else:
                qty = 1
                used.add(1.0)
        elif profile['qty'] == 'big' and index == 0:
            qty = pick_unique(bag, QTYS_BIG, used)
        else:
            qty = pick_unique(bag, QTYS, used)
        if profile['price'] == 'half':
            price = pick_unique(bag, PRICES_HALF, used)
        elif profile['price'] == 'high':
            price = pick_unique(bag, PRICES_HIGH, used)
        else:
            price = pick_unique(bag, PRICES, used)
        materials.append({'item': item, 'quantity': qty, 'unit_price': price})
    wordy = profile['mark'] in ('word', 'halfword')
    facts = {
        'client': client,
        'job_name': job,
        'materials': materials,
        'labor_hours': hours,
        'labor_rate': rate,
        'markup_percent': markup,
    }
    ctx = {
        'client': client,
        'job': job,
        'hours': plain(hours),
        'rate': money(rate),
        'mark': percent_text(markup, wordy),
        'items': item_block(materials, kind),
        'duty': DUTY[kind],
        'mess': MESS[kind],
        'vendor': VEND[kind].format(name=supplier),
        'tag': folder_mark(i),
    }
    text = '\n'.join(paragraphs(kind, ctx)).strip() + '\n'
    fragments = [client, job, plain(hours), money(rate), percent_text(markup, wordy), supplier]
    for row in materials:
        fragments.extend((row['item'], plain(row['quantity']), money(row['unit_price'])))
    for fragment in fragments:
        if not stated(text, fragment):
            raise RuntimeError('missing fragment')
    return {
        'id': make_id(i),
        'sample_no': 1305,
        'input': text,
        'facts': facts,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for i in range(args.per_task):
        sys.stdout.write(json.dumps(build_row(args.seed, i), ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
