import argparse
import hashlib
import json
import sys

NL = chr(10)

NAMES = (
    'Alden Archer',
    'Bryn Blake',
    'Cora Carr',
    'Dale Dunn',
    'Edith Ellison',
    'Felix Fenn',
    'Greta Hale',
    'Hugo Ibarra',
    'Ines Jolley',
    'Jules Kerr',
    'Kit Lang',
    'Leah Moss',
    'Marc Nolan',
    'Nora Pell',
    'Owen Quinn',
    'Pia Rossi',
    'Quinn Sable',
    'Rosa Trent',
    'Seth Unger',
    'Thea Voss',
    'Ula Werner',
    'Vera Yates',
    'Willa Zahn',
    'Yuri Bass',
    'Zane Crowe',
    'Adam Doyle',
    'Bess Foley',
    'Carl Gomez',
    'Maple Freight Co',
    'Juniper Lane Co',
    'Bright Wharf Tours',
    'Birch And Pine Co',
    'Lowell Transit Co',
    'West Prairie Tours',
    'North Harbor Co',
    'Elm Street Goods',
    'Pilot Range Co',
    'Copper Hill Tours',
    'Sandy Brook Co',
    'Little Canyon Tours',
)

SERVICES = (
    'Red Cedar Rail',
    'Mesa Hopper',
    'Glass Bay Sailing',
    'Orchard Circle Tour',
    'Larkspur Express',
    'Blue Quarry Flight',
    'Kestrel Ferry',
    'Amber Line',
    'Stonebridge Tour',
    'Yellow Pier Sailing',
)

SPECS = (
    {
        'inventory': (
            ('2026-04-06', 'economy', 3, 20, 56, 'open', 'held'),
            ('2026-04-06', 'business', 0, 8, 18, 'open', 'held'),
            ('2026-04-07', 'economy', 14, 20, 50, 'stop_sale', 'held'),
        ),
        'requests': (
            (0, '2026-04-06', 'economy', 2),
            (1, '2026-04-06', 'economy', 2),
            (2, '2026-04-06', 'business', 1),
            (3, '2026-04-07', 'economy', 1),
            (4, '2026-04-08', 'economy', 1),
            (5, '2026-04-06', 'economy', 1),
        ),
    },
    {
        'inventory': (
            ('2026-05-11', 'first', 4, 6, 16, 'open', 'held'),
            ('2026-05-11', 'economy', 5, 24, 58, 'open', 'held'),
            ('2026-05-12', 'first', 6, 8, 16, 'stop_sale', 'held'),
        ),
        'requests': (
            (0, '2026-05-11', 'first', 4),
            (1, '2026-05-11', 'economy', 5),
            (2, '2026-05-11', 'first', 1),
            (3, '2026-05-12', 'first', 1),
            (4, '2026-05-11', 'economy', 1),
        ),
    },
    {
        'inventory': (
            ('2026-06-02', 'economy', 8, 12, 30, 'open', 'held'),
            ('2026-06-02', 'business', 8, 10, 24, 'open', 'held'),
            ('2026-06-02', 'first', 3, 4, 12, 'stop_sale', 'held'),
        ),
        'requests': (
            (0, '2026-06-02', 'economy', 9),
            (1, '2026-06-02', 'economy', 8),
            (2, '2026-06-02', 'business', 3),
            (3, '2026-06-02', 'first', 1),
            (4, '2026-06-02', 'business', 6),
            (5, '2026-06-02', 'business', 5),
        ),
    },
    {
        'inventory': (
            ('2026-03-14', 'economy', 15, 22, 50, 'stop_sale', 'held'),
            ('2026-03-15', 'economy', 4, 18, 52, 'open', 'held'),
            ('2026-03-16', 'economy', 0, 20, 48, 'open', 'held'),
            ('2026-03-15', 'business', 8, 12, 26, 'open', 'held'),
        ),
        'requests': (
            (0, '2026-03-14', 'economy', 2),
            (1, '2026-03-15', 'economy', 4),
            (2, '2026-03-16', 'economy', 1),
            (3, '2026-03-15', 'business', 8),
            (4, '2026-03-15', 'economy', 1),
            (5, '2026-03-18', 'business', 2),
        ),
    },
    {
        'inventory': (
            ('2026-08-01', 'economy', 3, 14, 40, 'open', 'held'),
            ('2026-08-01', 'business', 5, 10, 22, 'open', 'held'),
            ('2026-08-02', 'first', 0, 4, 10, 'open', 'held'),
            ('2026-08-02', 'economy', 10, 16, 40, 'stop_sale', 'held'),
        ),
        'requests': (
            (0, '2026-08-01', 'economy', 4),
            (1, '2026-08-01', 'economy', 3),
            (2, '2026-08-01', 'business', 5),
            (3, '2026-08-01', 'business', 1),
            (4, '2026-08-02', 'first', 1),
            (5, '2026-08-02', 'economy', 2),
        ),
    },
    {
        'inventory': (
            ('2026-09-09', 'economy', 2, 16, 44, 'open', 'held'),
            ('2026-09-09', 'business', 5, 10, 24, 'open', 'held'),
            ('2026-09-09', 'first', 3, 6, 14, 'open', 'held'),
            ('2026-09-20', 'economy', 11, 18, 40, 'stop_sale', 'held'),
        ),
        'requests': (
            (0, '2026-09-09', 'economy', 2),
            (1, '2026-09-09', 'business', 5),
            (2, '2026-09-09', 'first', 3),
            (3, '2026-09-09', 'economy', 1),
            (4, '2026-09-20', 'economy', 1),
            (5, '2026-09-09', 'first', 1),
        ),
    },
    {
        'inventory': (
            ('2026-02-17', 'first', 7, 8, 16, 'open', 'held'),
            ('2026-02-17', 'economy', 0, 12, 40, 'stop_sale', 'unsold'),
            ('2026-02-18', 'economy', 3, 16, 46, 'open', 'held'),
        ),
        'requests': (
            (0, '2026-02-17', 'first', 4),
            (1, '2026-02-17', 'economy', 2),
            (2, '2026-02-17', 'first', 3),
            (3, '2026-02-17', 'first', 1),
            (4, '2026-02-18', 'economy', 3),
            (5, '2026-02-18', 'economy', 1),
        ),
    },
    {
        'inventory': (
            ('2026-07-19', 'economy', 3, 14, 36, 'open', 'held'),
            ('2026-07-19', 'business', 5, 8, 18, 'stop_sale', 'held'),
            ('2026-07-19', 'first', 0, 4, 10, 'open', 'held'),
        ),
        'requests': (
            (0, '2026-07-19', 'economy', 1),
            (1, '2026-07-19', 'economy', 1),
            (2, '2026-07-19', 'economy', 1),
            (3, '2026-07-19', 'economy', 1),
            (4, '2026-07-19', 'business', 1),
            (5, '2026-07-19', 'first', 1),
        ),
    },
    {
        'inventory': (
            ('2026-11-21', 'economy', 7, 7, 7, 'open', 'empty'),
            ('2026-11-22', 'business', 6, 10, 22, 'open', 'held'),
            ('2026-11-21', 'first', 2, 4, 10, 'stop_sale', 'held'),
        ),
        'requests': (
            (0, '2026-11-21', 'business', 2),
            (1, '2026-11-22', 'economy', 2),
            (2, '2026-11-21', 'economy', 6),
            (3, '2026-11-22', 'business', 6),
            (4, '2026-11-21', 'economy', 2),
            (5, '2026-11-21', 'first', 1),
            (6, '2026-11-21', 'economy', 1),
        ),
    },
    {
        'inventory': (
            ('2026-12-02', 'business', 5, 12, 28, 'open', 'held'),
            ('2026-12-02', 'first', 1, 4, 9, 'open', 'held'),
            ('2026-12-03', 'economy', 9, 18, 50, 'open', 'held'),
            ('2026-12-03', 'business', 8, 12, 24, 'stop_sale', 'held'),
        ),
        'requests': (
            (0, '2026-12-02', 'business', 6),
            (1, '2026-12-02', 'business', 5),
            (2, '2026-12-02', 'first', 1),
            (3, '2026-12-02', 'first', 1),
            (4, '2026-12-03', 'economy', 9),
            (5, '2026-12-03', 'business', 1),
            (6, '2026-12-02', 'business', 1),
        ),
    },
)


def draw_uint(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], 'big')


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def uint(self):
        value = draw_uint(self.seed, self.n)
        self.n += 1
        return value


def cabin_phrase(cabin, economy_phrase):
    phrases = {
        'economy': economy_phrase,
        'business': 'Business',
        'first': 'First',
    }
    return phrases[cabin]


def sale_phrase(status):
    phrases = {
        'open': 'OPEN',
        'stop_sale': 'STOP SALE',
    }
    return phrases[status]


def inventory_numbers(draw, remaining, min_cap, hi, mode):
    if mode == 'empty':
        draw.uint()
        capacity = remaining
        booked = 0
    elif mode == 'unsold':
        capacity = min_cap + draw.uint() % (hi - min_cap + 1)
        booked = 0
    else:
        lo = max(min_cap, remaining + 1)
        capacity = lo + draw.uint() % (hi - lo + 1)
        booked = capacity - remaining
    assert capacity >= 1
    assert 0 <= booked <= capacity
    return capacity, booked


def pick_names(draw, index, count):
    shift = draw.uint() % len(NAMES)
    start = (shift + index * 11) % len(NAMES)
    chosen = []
    step = 0
    while step < count:
        chosen.append(NAMES[(start + step * 3) % len(NAMES)])
        step += 1
    assert len(set(chosen)) == len(chosen)
    return chosen


def render_sheet(facts, economy_phrase):
    lines = [
        'SPACE CONTROL SHEET',
        'Union concourse space control for the reservation counter.',
        'Chart heading %s' % facts['service_name'],
        'Inventory rows follow, one departure and class on each line.',
    ]
    for row in facts['inventory']:
        lines.append(
            'Date %s | Class %s | Sale %s | Allotment %s | Already booked %s' % (
                row['date'],
                cabin_phrase(row['cabin'], economy_phrase),
                sale_phrase(row['status']),
                row['capacity'],
                row['booked'],
            )
        )
    lines.append('Requests in the order received at the counter.')
    lines.append('Work the request list from top to bottom against the chart.')
    for row in facts['requests']:
        lines.append(
            'Customer %s | Date %s | Class %s | Spaces %s' % (
                row['customer'],
                row['date'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['party_size'],
            )
        )
    lines.append('End of sheet.')
    return NL.join(lines)


def render_email(facts, economy_phrase):
    lines = [
        'From the revenue desk',
        'Night note from the revenue desk to the ticket counter.',
        'Subject chart for %s' % facts['service_name'],
        'The inventory we are holding tonight is copied below.',
    ]
    for row in facts['inventory']:
        lines.append(
            'On %s the %s cabin shows %s booked out of %s, and the sale flag reads %s.' % (
                row['date'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['booked'],
                row['capacity'],
                sale_phrase(row['status']),
            )
        )
    lines.append('Please work the call list in the order it is written.')
    lines.append('Hold each call against the chart above before you move to the next call.')
    for row in facts['requests']:
        lines.append(
            'Party of %s under %s asked for %s on %s.' % (
                row['party_size'],
                row['customer'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['date'],
            )
        )
    lines.append('That is the full handoff.')
    return NL.join(lines)


def render_manifest(facts, economy_phrase):
    lines = [
        'SAILING MANIFEST',
        'Pier office copy of the sailing space chart and the call slips.',
        facts['service_name'],
        'Block inventory',
    ]
    for row in facts['inventory']:
        lines.append('---')
        lines.append('Class: %s' % cabin_phrase(row['cabin'], economy_phrase))
        lines.append('Departure: %s' % row['date'])
        lines.append('Sale: %s' % sale_phrase(row['status']))
        lines.append('Spaces on the boat: %s' % row['capacity'])
        lines.append('Spaces already sold: %s' % row['booked'])
    lines.append('Waitlist slips, top slip before the next')
    lines.append('Take the slips from top to bottom and mark the chart as you go.')
    for row in facts['requests']:
        lines.append(
            'Slip for %s; travel %s; %s; count %s' % (
                row['customer'],
                row['date'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['party_size'],
            )
        )
    return NL.join(lines)


def render_fax(facts, economy_phrase):
    lines = [
        'FACSIMILE ALLOTMENT',
        'Allotment desk facsimile for the morning shift.',
        'Header service %s' % facts['service_name'],
        'Each inventory record lists sold seats before the allotment.',
    ]
    for row in facts['inventory']:
        lines.append(
            'Sold %s / Allotment %s / Flag %s / Class %s / Depart %s' % (
                row['booked'],
                row['capacity'],
                sale_phrase(row['status']),
                cabin_phrase(row['cabin'], economy_phrase),
                row['date'],
            )
        )
    lines.append('Booking calls, keep this sequence')
    lines.append('Keep the booking calls in the printed sequence.')
    for row in facts['requests']:
        lines.append(
            'Seats %s / Class %s / Depart %s / Name %s' % (
                row['party_size'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['date'],
                row['customer'],
            )
        )
    lines.append('End facsimile')
    return NL.join(lines)


def render_blotter(facts, economy_phrase):
    lines = [
        'RAIL BLOTTER',
        'Rail ticket office blotter for departures on this chart.',
        'Posted chart %s' % facts['service_name'],
        'Held inventory',
    ]
    for row in facts['inventory']:
        lines.append(
            '%s departing %s holds %s with %s already taken (%s)' % (
                cabin_phrase(row['cabin'], economy_phrase),
                row['date'],
                row['capacity'],
                row['booked'],
                sale_phrase(row['status']),
            )
        )
    lines.append('Counter requests, do not reorder')
    for row in facts['requests']:
        lines.append(
            '%s wants %s in %s for %s' % (
                row['customer'],
                row['party_size'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['date'],
            )
        )
    return NL.join(lines)


def render_bulletin(facts, economy_phrase):
    lines = [
        'FLIGHT CLOSEOUT BULLETIN',
        'Closeout room bulletin before the counter starts the queue.',
        'Load for %s' % facts['service_name'],
        'Cabin inventory as of the morning pull',
    ]
    for row in facts['inventory']:
        lines.append(
            '%s; booked %s; seats fitted %s; class %s; date %s' % (
                sale_phrase(row['status']),
                row['booked'],
                row['capacity'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['date'],
            )
        )
    lines.append('Queue of customer requests in receipt order')
    lines.append('Serve the queue in receipt order.')
    for row in facts['requests']:
        lines.append(
            'Request %s seats, %s, class %s, date %s' % (
                row['party_size'],
                row['customer'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['date'],
            )
        )
    return NL.join(lines)


def render_daybook(facts, economy_phrase):
    lines = [
        'AGENCY DAY BOOK',
        'Agency floor day book, inventory note then the call log.',
        'Page for %s' % facts['service_name'],
        'Morning inventory note',
    ]
    for row in facts['inventory']:
        lines.append(
            'The %s %s departure is marked %s. We can seat %s and the ticketed count is %s.' % (
                row['date'],
                cabin_phrase(row['cabin'], economy_phrase),
                sale_phrase(row['status']),
                row['capacity'],
                row['booked'],
            )
        )
    lines.append('Calls logged afterward, earliest call before the later ones')
    for row in facts['requests']:
        lines.append(
            'Logged %s for %s, %s, asking for %s seats.' % (
                row['customer'],
                row['date'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['party_size'],
            )
        )
    return NL.join(lines)


def render_clipboard(facts, economy_phrase):
    lines = [
        'PIER CLIPBOARD',
        'Pier shed clipboard used while groups are entered.',
        facts['service_name'],
        'Inventory grid',
        'Departure; Class; Condition; Ticketed; Allotment',
    ]
    for row in facts['inventory']:
        lines.append(
            '%s; %s; %s; %s; %s' % (
                row['date'],
                cabin_phrase(row['cabin'], economy_phrase),
                sale_phrase(row['status']),
                row['booked'],
                row['capacity'],
            )
        )
    lines.append('Request grid in listed order')
    lines.append('Read the request grid from top to bottom.')
    lines.append('How many; Class; Departure; Who')
    for row in facts['requests']:
        lines.append(
            '%s; %s; %s; %s' % (
                row['party_size'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['date'],
                row['customer'],
            )
        )
    return NL.join(lines)


def render_wire(facts, economy_phrase):
    lines = [
        'COUNTER WIRE',
        'Wire copy left for the counter by the night inventory clerk.',
        'inventory copy for %s' % facts['service_name'],
        'Chart lines, then the calls underneath.',
    ]
    for row in facts['inventory']:
        lines.append(
            '- %s / %s / flag %s / sold %s / room %s' % (
                row['date'],
                cabin_phrase(row['cabin'], economy_phrase),
                sale_phrase(row['status']),
                row['booked'],
                row['capacity'],
            )
        )
    lines.append('requests as they came in:')
    lines.append('The calls are already in arrival order.')
    for row in facts['requests']:
        lines.append(
            '- %s / %s / %s / needs %s' % (
                row['customer'],
                row['date'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['party_size'],
            )
        )
    lines.append('wire closed')
    return NL.join(lines)


def render_load(facts, economy_phrase):
    lines = [
        'LOAD SHEET',
        'Dock office load sheet for spaces still held.',
        'Vessel or flight named %s' % facts['service_name'],
        'Control totals by date and class',
    ]
    for row in facts['inventory']:
        lines.append(
            '[%s] %s total spaces %s, of which %s are taken, flag %s' % (
                row['date'],
                cabin_phrase(row['cabin'], economy_phrase),
                row['capacity'],
                row['booked'],
                sale_phrase(row['status']),
            )
        )
    lines.append('Assignment queue, preserve order')
    for row in facts['requests']:
        lines.append(
            'Hold %s spaces on %s for %s in %s if the chart allows.' % (
                row['party_size'],
                row['date'],
                row['customer'],
                cabin_phrase(row['cabin'], economy_phrase),
            )
        )
    return NL.join(lines)


RENDERERS = (
    render_sheet,
    render_email,
    render_manifest,
    render_fax,
    render_blotter,
    render_bulletin,
    render_daybook,
    render_clipboard,
    render_wire,
    render_load,
)


def build_case(index, draw):
    kind = index % 10
    economy_phrase = 'Coach' if kind % 2 else 'Economy'
    service_name = '%s %s' % (SERVICES[kind], 700 + (draw.uint() % 80))
    chosen = pick_names(draw, index, 7)
    spec = SPECS[kind]
    inventory = []
    for date, cabin, remaining, min_cap, hi, status, mode in spec['inventory']:
        capacity, booked = inventory_numbers(draw, remaining, min_cap, hi, mode)
        inventory.append({
            'date': date,
            'cabin': cabin,
            'capacity': capacity,
            'booked': booked,
            'status': status,
        })
    requests = []
    for name_index, date, cabin, party_size in spec['requests']:
        requests.append({
            'customer': chosen[name_index],
            'date': date,
            'cabin': cabin,
            'party_size': party_size,
        })
    facts = {
        'service_name': service_name,
        'inventory': inventory,
        'requests': requests,
    }
    text = RENDERERS[kind](facts, economy_phrase)
    return facts, economy_phrase, text


def contains_number(text, value):
    token = str(value)
    start = 0
    while True:
        at = text.find(token, start)
        assert at >= 0
        before = text[at - 1] if at else ' '
        after_at = at + len(token)
        after = text[after_at] if after_at < len(text) else ' '
        if (not before.isdigit()) and (not after.isdigit()):
            return
        start = at + 1


def assert_document(text, facts, economy_phrase):
    assert facts['service_name'].strip() == facts['service_name']
    assert facts['service_name'].strip() != ''
    assert facts['service_name'] in text
    seen = set()
    statuses = set()
    cabins = set()
    for row in facts['inventory']:
        key = (row['date'], row['cabin'])
        assert key not in seen
        seen.add(key)
        statuses.add(row['status'])
        cabins.add(row['cabin'])
        assert row['date'] in text
        assert cabin_phrase(row['cabin'], economy_phrase) in text
        assert sale_phrase(row['status']) in text
        contains_number(text, row['capacity'])
        contains_number(text, row['booked'])
    assert statuses == {'open', 'stop_sale'}
    assert len(cabins) >= 2
    assert len(facts['requests']) >= 2
    for row in facts['requests']:
        assert row['customer'].strip() == row['customer']
        assert row['customer'].strip() != ''
        assert row['customer'] in text
        assert row['date'] in text
        assert cabin_phrase(row['cabin'], economy_phrase) in text
        contains_number(text, row['party_size'])
        assert row['party_size'] >= 1


def wording_of(text):
    out = []
    in_digits = False
    for ch in text:
        if ch.isdigit():
            if not in_digits:
                out.append('0')
            in_digits = True
        else:
            in_digits = False
            out.append(ch)
    return ' '.join(''.join(out).split())


def assert_id(value):
    assert value.startswith('v-')
    body = value[2:]
    assert 1 <= len(body) <= 40
    for ch in body:
        assert ch.isalnum() or ch == '-'


def assert_set(records):
    folded = set()
    wording_counts = {}
    cabins = set()
    statuses = set()
    ids = []
    for record in records:
        assert 'expected' not in record
        assert_id(record['id'])
        ids.append(record['id'])
        folded_key = ' '.join(record['input'].lower().split())
        assert folded_key not in folded
        folded.add(folded_key)
        wording = wording_of(record['input'])
        wording_counts[wording] = wording_counts.get(wording, 0) + 1
        for row in record['facts']['inventory']:
            cabins.add(row['cabin'])
            statuses.add(row['status'])
        for row in record['facts']['requests']:
            cabins.add(row['cabin'])
    assert len(ids) == len(set(ids))
    assert len(cabins) >= 2
    assert len(statuses) >= 2
    limit = len(records) // 2
    for wording in wording_counts:
        assert wording_counts[wording] <= limit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    assert len(SPECS) == 10
    assert len(RENDERERS) == 10
    assert len(SERVICES) == 10
    assert len(NAMES) >= 21
    draw = Draw(args.seed)
    records = []
    index = 0
    while index < args.per_task:
        facts, economy_phrase, text = build_case(index, draw)
        assert_document(text, facts, economy_phrase)
        records.append({
            'id': 'v-1175-%02d' % index,
            'sample_no': 1175,
            'input': text,
            'facts': facts,
        })
        index += 1
    assert_set(records)
    for record in records:
        sys.stdout.write(json.dumps(record) + NL)


if __name__ == '__main__':
    main()
