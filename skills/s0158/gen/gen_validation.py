import argparse
import datetime
import hashlib
import json
import sys

NL = '\n'

DEPOTS = (
    'Bramble Yard',
    'Eastwick Depot',
    'Calder Reach',
    'Sable Point Depot',
    'Harrow Lane',
    'Vesper Terminal',
    'Oakmere Depot',
    'Redlan Wharf',
    'Pinion Gate',
    'Marrow Field Depot',
    'Cinder Basin',
    'Quillon Depot',
    'Varden Depot',
    'Mossgate Depot',
    'Telford Yard',
    'Ashby Hub',
    'Larkspur Dock',
    'Hemlock Depot',
)

CARRIERS = (
    'Harbor Supply Co',
    'Northline Freight',
    'Brightway Carriers',
    'Ostrel Logistics',
    'Cedar Lane Transport',
    'Vantor Haulage',
    'Red Lantern Cartage',
    'Piper Ridge Lines',
    'Dunwell Haulage',
    'Westacre Transport',
    'Lowen Field Freight',
    'Ashford Dray',
    'Yarrow Motors',
    'Fenn Cartage',
    'Bramble Cartage',
    'Saltmarsh Carriers',
    'Keelson Haulage',
    'Orchard Belt Freight',
)

CUES = {
    'received': ('received', 'delivered', 'signed for'),
    'in_transit': ('in transit', 'en route', 'pending'),
    'lost': ('lost', 'not located', 'claim filed'),
}

MARKS = (
    'cedar', 'birch', 'maple', 'alder', 'rowan', 'hazel', 'spruce', 'willow',
    'poplar', 'linden', 'aspen', 'holly', 'laurel', 'dogwood', 'sequoia', 'yew',
)

PLACES = (
    'north aisle', 'south aisle', 'east ramp', 'west ramp',
    'upper loft', 'lower loft', 'inner bay', 'outer bay',
)

PREFIXES = ('LN', 'BK', 'FR', 'WL', 'QD', 'MX', 'HV', 'CP', 'JR', 'TN')

POLICIES = (1, 2, 5, 7, 10, 14, 21, 30)


class Bag:
    def __init__(self, seed):
        self.seed = str(seed)
        self.n = 0

    def take(self, span):
        seed = self.seed
        n = self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n = n + 1
        return int.from_bytes(digest[:8], 'big') % span


def comma_int(whole):
    text = str(whole)
    if len(text) <= 3:
        return text
    head = len(text) % 3
    parts = []
    if head:
        parts.append(text[:head])
    i = head
    while i < len(text):
        parts.append(text[i:i + 3])
        i += 3
    return ','.join(parts)


def weight_for(bag, policy, comma, quarter):
    if comma:
        whole = 1000 + bag.take(8000)
    else:
        whole = 6 + bag.take(800)
    if quarter == 0 and whole == policy:
        whole += 37
    if quarter == 0:
        text = comma_int(whole) if comma else str(whole)
        return whole, text
    suffix = ('25', '5', '75')[quarter - 1]
    body = comma_int(whole) if comma else str(whole)
    text = body + '.' + suffix
    return float(str(whole) + '.' + suffix), text


def mark_for(index):
    if index < len(MARKS):
        return MARKS[index]
    return MARKS[index % len(MARKS)] + MARKS[(index // len(MARKS)) % len(MARKS)]


def shuffle(items, bag):
    items = list(items)
    i = len(items) - 1
    while i > 0:
        j = bag.take(i + 1)
        items[i], items[j] = items[j], items[i]
        i -= 1
    return items


def shift(day, count):
    return day + datetime.timedelta(days=count)


def start_for(bag, index, status, kind):
    if status == 'received' and kind == 'ontime' and index % 7 == 1:
        return datetime.date(2024, 2, 26)
    if status == 'received' and kind == 'late' and index % 7 == 0:
        return datetime.date(2025, 12, 28)
    if status == 'in_transit' and index % 2 == 0:
        return datetime.date(2024, 11, 2)
    if status == 'in_transit':
        return datetime.date(2026, 3, 18)
    if status == 'lost' and index % 3 == 0:
        return datetime.date(2024, 1, 8)
    return shift(datetime.date(2024, 6, 1), bag.take(500))


def gaps_for(bag, policy, index):
    if index % 4 == 0:
        on_time = policy
    elif index % 4 == 1:
        on_time = 0
    else:
        on_time = bag.take(policy + 1)
    if index % 4 == 2:
        late = policy + 1
    else:
        late = policy + 1 + bag.take(18)
    if index % 7 == 0 and late < 6:
        late = 6
        if late <= policy:
            late = policy + 1
    return on_time, late


def new_id(bag, used):
    while True:
        sid = PREFIXES[bag.take(len(PREFIXES))] + '-' + str(10000 + bag.take(90000))
        if sid not in used:
            used.add(sid)
            return sid


def build_records(bag, policy, index):
    on_time, late = gaps_for(bag, policy, index)
    specs = [
        ('received', 'ontime'),
        ('received', 'late'),
        ('in_transit', 'open'),
        ('lost', 'open'),
    ]
    extra = bag.take(3)
    for _ in range(extra):
        specs.append((('received', 'in_transit', 'lost')[bag.take(3)], 'extra'))
    specs = shuffle(specs, bag)
    quarters = []
    for _ in specs:
        quarters.append(bag.take(4))
    if all(q == 0 for q in quarters):
        quarters[0] = 1
    if all(q != 0 for q in quarters):
        quarters[1] = 0
    comma_at = bag.take(len(specs))
    used = set()
    records = []
    for k, spec in enumerate(specs):
        status, kind = spec
        if status == 'received' and kind == 'ontime':
            gap = on_time
        elif status == 'received' and kind == 'late':
            gap = late
        elif status == 'received':
            gap = on_time if bag.take(2) == 0 else late
        else:
            gap = None
        start = start_for(bag, index, status, kind)
        if status == 'received':
            receipt = shift(start, gap).isoformat()
        else:
            receipt = 'none'
        value, text = weight_for(bag, policy, k == comma_at, quarters[k])
        records.append({
            'shipment_id': new_id(bag, used),
            'carrier': CARRIERS[bag.take(len(CARRIERS))],
            'dispatch_date': start.isoformat(),
            'receipt_date': receipt,
            'status': status,
            'weight_kg': value,
            'cue': CUES[status][bag.take(len(CUES[status]))],
            'wtext': text,
        })
    if index % 2 == 0 and len(records) > 1:
        records[1]['carrier'] = records[0]['carrier']
    return records


def line_for(layout, rec):
    sid = rec['shipment_id']
    carrier = rec['carrier']
    disp = rec['dispatch_date']
    receipt = rec['receipt_date']
    cue = rec['cue']
    kilos = rec['wtext']
    if layout == 0:
        return sid + '    ' + carrier + '    weight ' + kilos + ' kg    dispatch date ' + disp + '    receipt date ' + receipt + '    ' + cue
    if layout == 1:
        return 'Hauler ' + carrier + ' shows weight ' + kilos + ' kg on the stub. Date of dispatch ' + disp + '. Date of receipt ' + receipt + '. Clerk wrote ' + cue + '. Bill ' + sid + '.'
    if layout == 2:
        return '- ' + cue + ' on bill ' + sid + ', dispatched ' + disp + ', receipt date ' + receipt + ', hauler ' + carrier + ', weight ' + kilos + ' kg'
    if layout == 3:
        return 'Journal ' + sid + ', date of receipt ' + receipt + ', dispatch date ' + disp + ', hauler ' + carrier + ', weight ' + kilos + ' kg, mark ' + cue + '.'
    if layout == 4:
        return NL.join((
            'Bill ' + sid,
            'Hauler ' + carrier,
            'Dispatch date ' + disp,
            'Receipt date ' + receipt,
            'Scale weight ' + kilos + ' kg sits on the pallet ticket for this card',
            'Mark ' + cue,
        ))
    if layout == 5:
        return cue + ', weight ' + kilos + ' kg, dispatch date ' + disp + ', date of receipt ' + receipt + ', ' + carrier + ', bill ' + sid + '.'
    if layout == 6:
        return carrier + ' hauled bill ' + sid + ', dispatch date ' + disp + ', receipt date ' + receipt + ', marked ' + cue + ', at weight ' + kilos + ' kg.'
    if layout == 7:
        return NL.join((
            sid + ' ' + carrier + ' date of dispatch ' + disp + ' scale weight ' + kilos + ' kg',
            'receipt date ' + receipt + ' mark ' + cue,
        ))
    if layout == 8:
        return 'Load ' + sid + ' via ' + carrier + ', dispatched ' + disp + ', date of receipt ' + receipt + ', ' + cue + ', weight ' + kilos + ' kg.'
    return 'bill ' + sid + ' / hauler ' + carrier + ' / out dispatch date ' + disp + ' / inbound receipt date ' + receipt + ' / weight ' + kilos + ' kg / ' + cue


def header_for(layout, depot, policy, mark, place):
    span = 'which allows ' + str(policy) + ' days.'
    if layout == 0:
        top = 'Night dock tally for ' + depot + '. Binder ' + mark + '. Pile sits on the ' + place + '. File these loads under the corporate logistics manual, ' + span
        note = 'Forklift lane was slick after rain. The clerk initialed the tally before dawn.'
        cols = 'Bill    Hauler    Kilos    Dispatch date    Receipt date    Mark'
    elif layout == 1:
        top = 'Invoice stubs clipped for ' + depot + '. Binder ' + mark + '. Stack rests on the ' + place + '. Update the invoice file under the corporate logistics manual, ' + span
        note = 'Staple the stubs beside the manual card. Do not reorder the blocks.'
        cols = ''
    elif layout == 2:
        top = 'Handoff to the records desk at ' + depot + '. Binder ' + mark + '. Tray is on the ' + place + '. Keep the desk file current under the corporate logistics manual, ' + span
        note = 'The desk lamp flickered. Leave the handoff in the wire tray.'
        cols = ''
    elif layout == 3:
        top = 'Warehouse journal, ' + depot + '. Binder ' + mark + '. Book hangs on the ' + place + '. Post the journal under the corporate logistics manual, ' + span
        note = 'Aisle paint is fresh. Do not block the journal with pallets.'
        cols = ''
    elif layout == 4:
        top = 'Card file pulled at ' + depot + '. Binder ' + mark + '. Box is by the ' + place + '. Re-file these cards under the corporate logistics manual, ' + span
        note = 'Cards stay in the order below. The rubber band remains on the stack.'
        cols = ''
    elif layout == 5:
        top = 'Bay audit sheet, ' + depot + '. Binder ' + mark + '. Clipboard is at the ' + place + '. Check the bay sheet against the corporate logistics manual, ' + span
        note = 'Audit pencil is on the clipboard. Ignore the coffee ring.'
        cols = ''
    elif layout == 6:
        top = 'Outbound board at ' + depot + '. Binder ' + mark + '. Board faces the ' + place + '. Bring the outbound board in line with the corporate logistics manual, ' + span
        note = 'Board eraser is worn. Read the lines from top to bottom.'
        cols = ''
    elif layout == 7:
        top = 'Carrier reconciliation for ' + depot + '. Binder ' + mark + '. Folder is on the ' + place + '. Reconcile these carrier lines under the corporate logistics manual, ' + span
        note = 'This pass covers the open files. Trailer seals stay in the other folder.'
        cols = ''
    elif layout == 8:
        top = 'Shift log, ' + depot + '. Binder ' + mark + '. Book is at the ' + place + '. Close the shift log under the corporate logistics manual, ' + span
        note = 'The crews overlapped by a short while. The log below is the one to file.'
        cols = ''
    else:
        top = 'Filing slip from ' + depot + '. Binder ' + mark + '. Slip belongs on the ' + place + '. Put this slip in the cabinet under the corporate logistics manual, ' + span
        note = 'The slip goes in the cabinet beside the manual. Keep the line order.'
        cols = ''
    if cols:
        return NL.join((top, note, cols))
    return NL.join((top, note))


def render(layout, depot, policy, mark, place, records):
    parts = [header_for(layout, depot, policy, mark, place)]
    for rec in records:
        parts.append(line_for(layout, rec))
    sep = NL + NL if layout == 4 else NL
    return sep.join(parts)


def facts_of(depot, policy, records):
    clean = []
    for rec in records:
        clean.append({
            'shipment_id': rec['shipment_id'],
            'carrier': rec['carrier'],
            'dispatch_date': rec['dispatch_date'],
            'receipt_date': rec['receipt_date'],
            'status': rec['status'],
            'weight_kg': rec['weight_kg'],
        })
    return {'depot': depot, 'policy_days': policy, 'records': clean}


def build(bag, index):
    depot = DEPOTS[bag.take(len(DEPOTS))]
    policy = POLICIES[bag.take(len(POLICIES))]
    place = PLACES[bag.take(len(PLACES))]
    records = build_records(bag, policy, index)
    text = render(index % 10, depot, policy, mark_for(index), place, records)
    return {
        'id': 'v-t158-' + format(index, '02d'),
        'sample_no': 158,
        'input': text,
        'facts': facts_of(depot, policy, records),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    bag = Bag(args.seed)
    index = 0
    while index < args.per_task:
        sys.stdout.write(json.dumps(build(bag, index), ensure_ascii=True) + NL)
        index += 1


if __name__ == '__main__':
    main()
