import argparse
import hashlib
import json
import sys

NL = chr(10)
SAMPLE_NO = 1436

PREFIXES = (
    'SH',
    'INB',
    'RCV',
    'LOT',
    'ASN',
    'DK',
    'WB',
    'PLT',
    'MX',
    'QC',
)

SUPPLIERS = (
    'Harbor Supply Co',
    'Northline Components',
    'Red Oak Fasteners',
    'Millwork Alloy',
    'Cedar Point Plastics',
    'Brightwater Metals',
    'Fieldstone Industrial',
    'Lantern Bolt Works',
    'Prairie Gauge LLC',
    'Westbend Castings',
)

ITEMS = (
    'steel hinge',
    'copper bushing',
    'nylon spacer',
    'brass pin',
    'aluminum bracket',
    'rubber grommet',
    'zinc washer',
    'ceramic nozzle',
    'maple dowel',
    'glass vial',
)

PARTIAL_Q = (50, 100, 250, 500, 750, 900, 990, 125, 375, 625, 875, 667)
TENTH_Q = (125, 167, 333, 375, 625, 667, 833, 875)
SMALL = (
    (8, 1, 875),
    (8, 2, 750),
    (16, 6, 625),
    (20, 1, 950),
    (25, 1, 960),
    (40, 1, 975),
    (50, 5, 900),
    (5, 1, 800),
    (5, 2, 600),
    (4, 1, 750),
)
COMMA_ROWS = (0, 2, 5, 7, 9)
WORD_PERCENT = (1, 3, 7, 9)


def fail(msg):
    sys.stderr.write(msg + NL)
    raise SystemExit(1)


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def take(self):
        digest = hashlib.sha256(f'{self.seed}-{self.n}'.encode()).digest()
        self.n += 1
        return int.from_bytes(digest, 'big')

    def int(self, bound):
        if bound <= 0:
            fail('bad bound')
        return self.take() % bound


def shuffle(seq, bag):
    arr = list(seq)
    i = len(arr) - 1
    while i > 0:
        j = bag.int(i + 1)
        arr[i], arr[j] = arr[j], arr[i]
        i -= 1
    return arr


def percent_tenths(received, rejected):
    usable = received - rejected
    q, r = divmod(usable * 1000, received)
    if r * 2 >= received:
        q += 1
    return q


def from_percent(received, q):
    if received <= 0 or q < 0 or q > 1000:
        fail('bad percent inputs')
    if received * q % 1000 != 0:
        fail('inexact usable percent')
    usable = received * q // 1000
    rejected = received - usable
    if percent_tenths(received, rejected) != q:
        fail('percent mismatch')
    return received, rejected, q


def make_counts(mode, bag):
    if mode == 8:
        rejected = bag.int(2)
        q = 0 if rejected else 1000
        return 1, rejected, q
    if mode == 5:
        received = (1 + bag.int(30)) * 1000
        return from_percent(received, 0)
    if mode == 0:
        received = (1 + bag.int(25)) * 1000
        return from_percent(received, 1000)
    if mode == 3:
        received, rejected, q = SMALL[bag.int(len(SMALL))]
        if percent_tenths(received, rejected) != q:
            fail('small table mismatch')
        return received, rejected, q
    if mode == 9:
        q = PARTIAL_Q[bag.int(len(PARTIAL_Q))]
        return from_percent(1000, q)
    if mode == 2:
        received = (100 + bag.int(900)) * 1000
    elif mode == 7:
        received = (5 + bag.int(80)) * 1000
    elif mode == 6:
        received = (1 + bag.int(40)) * 1000
    elif mode == 4:
        received = (2 + bag.int(20)) * 1000
    else:
        received = (1 + bag.int(15)) * 1000
    if mode == 6:
        q = TENTH_Q[bag.int(len(TENTH_Q))]
    else:
        q = PARTIAL_Q[bag.int(len(PARTIAL_Q))]
    return from_percent(received, q)


def fmt_int(n, commas):
    if n < 0:
        return '-' + fmt_int(-n, commas)
    if commas and n >= 1000:
        return f'{n:,}'
    return str(n)


def fmt_pct(q, word):
    shown = f'{q // 10}.{q % 10}'
    if word:
        return shown + ' percent'
    return shown + '%'


def pct_number(q):
    return float(f'{q // 10}.{q % 10}')


def disposition(received, rejected):
    if rejected == 0:
        return 'No pieces were set aside. The lot can leave the dock.'
    if rejected == received:
        return 'Nothing in the lot passed. Hold the entire shipment in quarantine.'
    return 'Passed pieces can move to stores. Held pieces stay in the reject tub for the buyer.'


def make_sid(i, bag, banned):
    prefix = PREFIXES[i % len(PREFIXES)]
    cycle = i // len(PREFIXES)
    if cycle:
        prefix = prefix + '-' + 'ABCDEFGHJKLMNPQRSTUVWXYZ'[(cycle - 1) % 23]
    style = bag.int(2)
    chosen = None
    for _ in range(40):
        n = 10000 + bag.int(800000)
        if style == 0:
            if n in banned:
                continue
            chosen = f'{prefix}-{n}'
            break
        left = n // 100
        right = n % 100
        if n in banned or left in banned or right in banned:
            continue
        chosen = f'{prefix}-{left}-{right:02d}'
        break
    if chosen is None:
        n = 990000 + i
        while n in banned:
            n += 1
        chosen = f'{prefix}-{n}'
    return chosen


def pick_po(bag, banned):
    for _ in range(30):
        po = 600000 + bag.int(300000)
        if po not in banned:
            return po
    po = 650000
    while po in banned:
        po += 1
    return po


def word_char(ch):
    return ch.isalnum() or ch == '_'


def has_phrase(text, phrase):
    if phrase is None or phrase == '' or phrase.strip() == '':
        return False
    start = 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            return False
        before_ok = i == 0 or not word_char(text[i - 1])
        end = i + len(phrase)
        after_ok = end == len(text) or not word_char(text[end])
        if before_ok and after_ok:
            return True
        start = i + 1


def join(parts):
    return NL.join(parts)


def t0(sid, supplier, item, recv, rej, pct, disp, po):
    return join([
        'INCOMING MATERIAL INSPECTION REPORT',
        'Receiving desk, door D, day shift.',
        'Carrier noted on the packet: Minton Freight. Cartons arrived sealed and intact.',
        'The figures below were taken after the pieces were unloaded and sorted. They belong to this shipment.',
        'Shipment identifier',
        sid,
        'Supplier of record',
        supplier,
        'Article inspected',
        item,
        'Count of units unloaded',
        recv,
        'Units rejected during inspection',
        rej,
        'Usable share of the lot',
        pct,
        disp,
        'Fit check was a go or no-go on the critical dimension. Photographs stay with the packet.',
    ])


def t1(sid, supplier, item, recv, rej, pct, disp, po):
    return join([
        'From: receiving dock',
        'To: quality cage',
        'Subject: sort finished for one inbound shipment',
        'The morning truck was unloaded at aisle K. Pallets were staged for putaway after the sort.',
        f'The morning truck brought cartons from {supplier}.',
        'Bill of lading shipment',
        sid,
        'Contents checked against the packing list',
        item,
        'Tally block copied from the sheet clipped to the bill',
        'Pieces on that sheet',
        recv,
        'Pieces pulled into the reject tub',
        rej,
        'Usable portion of this delivery',
        pct,
        disp,
        'The reject tub stays at the dock until the buyer calls for it.',
    ])


def t2(sid, supplier, item, recv, rej, pct, disp, po):
    return join([
        'MEMORANDUM',
        'To: inventory control',
        'From: incoming inspection',
        'Re: one line to post on the receiving register',
        'Post the register row below. Counts were taken at the bench after the sort. Do not post the vendor invoice quantity.',
        'Ship ref | Vendor | Part | Qty in | Qty bad | Usable share',
        f'{sid} | {supplier} | {item} | {recv} | {rej} | {pct}',
        'The usable share cell is the share of this shipment that passed inspection.',
        disp,
        'Scrap tickets for any bad pieces are in the red folder.',
    ])


def t3(sid, supplier, item, recv, rej, pct, disp, po):
    return join([
        'NIGHT SORT LOG',
        'Bench B. The scale was not used. This part is a piece count.',
        'Both piles were counted twice because the first pass was rushed. The second count matched. The lines below are that second count.',
        'Item on the tote label',
        item,
        'Vendor name on the packing slip',
        supplier,
        'Ticket number',
        sid,
        'Rejected pile',
        rej,
        'Received pile before the sort',
        recv,
        'Recorded usable share',
        pct,
        disp,
        'Totes moved to the mezzanine after the log was signed.',
    ])


def t4(sid, supplier, item, recv, rej, pct, disp, po):
    return join([
        'HOLD AND RELEASE TAG',
        'Tied to the lead carton. Do not move the pallet until quality signs the tag.',
        'The block below is the inspection result for the full shipment.',
        f'Purchase order {po} is cited on the pallet packet.',
        'Barcode value',
        sid,
        'Vendor printed on the tag',
        supplier,
        'Part description',
        item,
        'Good share',
        pct,
        'Rejected units',
        rej,
        'Received units',
        recv,
        disp,
        'Cartons were dry and the labels matched the purchase packet.',
    ])


def t5(sid, supplier, item, recv, rej, pct, disp, po):
    return join([
        'NONCONFORMING MATERIAL NOTICE',
        'Quality hold cage. One copy stays with the lot and one copy goes to the buyer.',
        'This notice covers the full shipment, not a spot check.',
        'Reference',
        sid,
        'Vendor named on this notice',
        supplier,
        'Part named on this notice',
        item,
        'Reject quantity written on the notice',
        rej,
        'Quantity received on the same notice',
        recv,
        'Usable percent shown in the yield box',
        pct,
        'Reason: the pieces missed the critical feature. Quarantine location is cage C, shelf B.',
        disp,
    ])


def t6(sid, supplier, item, recv, rej, pct, disp, po):
    return join([
        'QC WORKBOOK PRINTOUT',
        'Sheet name: incoming piece count. Printed for the inspection file.',
        'Column order on this sheet is not the order used on the dock form.',
        'The received column and the rejected column are the full shipment after every piece was sorted.',
        f'Purchase order filed with the sheet: {po}.',
        'Usable percent | Supplier | Item | Rejected | Shipment | Received',
        f'{pct} | {supplier} | {item} | {rej} | {sid} | {recv}',
        disp,
        'The printout is the copy that stays in the inspection file.',
    ])


def t7(sid, supplier, item, recv, rej, pct, disp, po):
    return join([
        'SAMPLER NOTEBOOK',
        'Page from the incoming book. A retain was pulled after the sort and stored on the shelf.',
        'The retain is not the shipment quantity. The lines below are the whole shipment.',
        'Full shipment identifier',
        sid,
        'House supplier',
        supplier,
        'Named item',
        item,
        'Shipment pieces received',
        recv,
        'Shipment pieces rejected',
        rej,
        'Usable percent for the shipment',
        pct,
        'Every piece in the shipment was sorted before the retain was pulled from the pieces that passed.',
        disp,
    ])


def t8(sid, supplier, item, recv, rej, pct, disp, po):
    return join([
        'DELIVERY LOG',
        'Door B. A single carton arrived on this delivery. The log is the source for the piece count.',
        'The driver left before the paperwork was finished. A photo of the carton label is in the shift folder.',
        'Code on the carton label',
        sid,
        'Sold by',
        supplier,
        'Contents',
        item,
        'Pieces booked in on the log',
        recv,
        'Pieces set aside as not usable',
        rej,
        'Usable portion written on the log',
        pct,
        disp,
        'No shortage claim was opened against the carrier.',
    ])


def t9(sid, supplier, item, recv, rej, pct, disp, po):
    return join([
        'PIECE-COUNT TICKET',
        'Posted at the inbound window. This ticket covers one shipment.',
        'Counters worked the pallet in two passes. The first-pass notes were scratched out and are not to be read.',
        'The lines below are the second pass, and the two passes matched.',
        'Supplier on the ticket',
        supplier,
        'Shipment on the ticket',
        sid,
        'Item on the ticket',
        item,
        'Second-pass total on the pallet',
        recv,
        'Second-pass rejects',
        rej,
        'Yield the counters wrote down',
        pct,
        disp,
        'Putaway crew uses the second-pass figures only.',
    ])


TEMPLATES = (t0, t1, t2, t3, t4, t5, t6, t7, t8, t9)


def fold_input(text):
    return ' '.join(text.lower().split())


def fold_wording(text):
    raw = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isdigit():
            while i < n and text[i].isdigit():
                i += 1
            raw.append('0')
            continue
        if ch.isspace():
            while i < n and text[i].isspace():
                i += 1
            raw.append(' ')
            continue
        raw.append(ch.lower())
        i += 1
    return ''.join(raw).strip()


def valid_id(ident):
    if not ident.startswith('v-'):
        return False
    body = ident[2:]
    if not (1 <= len(body) <= 40):
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def check_row(row, received, rejected, q, recv_s, rej_s, pct_s):
    if 'expected' in row or 'expected' in row['facts'] or 'expected' in row['facts']['shipment']:
        fail('expected key')
    ident = row['id']
    if not valid_id(ident):
        fail('bad id')
    text = row['input']
    ship = row['facts']['shipment']
    if ship['shipment_id'].strip() == '' or ship['supplier'].strip() == '' or ship['item_name'].strip() == '':
        fail('blank string fact')
    if type(ship['received_count']) is not int or type(ship['rejected_count']) is not int:
        fail('count type')
    if type(ship['usable_percent_rounded']) is not float:
        fail('percent type')
    if ship['received_count'] != received or ship['rejected_count'] != rejected:
        fail('count mismatch')
    if ship['usable_percent_rounded'] != pct_number(q):
        fail('stored percent mismatch')
    if set(row['facts'].keys()) != {'shipment'}:
        fail('facts keys')
    if set(ship.keys()) != {
        'shipment_id',
        'supplier',
        'item_name',
        'received_count',
        'rejected_count',
        'usable_percent_rounded',
    }:
        fail('shipment keys')
    for phrase in (ship['shipment_id'], ship['supplier'], ship['item_name'], recv_s, rej_s, pct_s):
        if not has_phrase(text, phrase):
            fail('fact missing from input')
    if received < 1 or rejected < 0 or rejected > received:
        fail('impossible counts')
    if percent_tenths(received, rejected) != q:
        fail('row percent drift')


def build(seed, n):
    if n < 0:
        fail('per-task must be non-negative')
    bag = Bag(seed)
    suppliers = shuffle(SUPPLIERS, bag)
    items = shuffle(ITEMS, bag)
    rows = []
    seen_ids = set()
    seen_inputs = set()
    wording_counts = {}
    for i in range(n):
        mode = i % 10
        received, rejected, q = make_counts(mode, bag)
        usable = received - rejected
        banned = {received, rejected, usable, q, q // 10}
        po = pick_po(bag, banned)
        banned.add(po)
        sid = make_sid(i, bag, banned)
        supplier = suppliers[i % len(suppliers)]
        item = items[i % len(items)]
        commas = mode in COMMA_ROWS
        word = mode in WORD_PERCENT
        recv_s = fmt_int(received, commas)
        rej_s = fmt_int(rejected, commas)
        pct_s = fmt_pct(q, word)
        disp = disposition(received, rejected)
        text = TEMPLATES[mode](sid, supplier, item, recv_s, rej_s, pct_s, disp, str(po))
        if i >= 10:
            text = text + NL + 'Binder ' + 'ABCDEFGHJKLMNPQRSTUVWXYZ'[(i // 10 - 1) % 23]
        ident = f'v-1436-{i:02d}'
        row = {
            'id': ident,
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': {
                'shipment': {
                    'shipment_id': sid,
                    'supplier': supplier,
                    'item_name': item,
                    'received_count': received,
                    'rejected_count': rejected,
                    'usable_percent_rounded': pct_number(q),
                }
            },
        }
        check_row(row, received, rejected, q, recv_s, rej_s, pct_s)
        if ident in seen_ids:
            fail('duplicate id')
        seen_ids.add(ident)
        folded = fold_input(text)
        if folded in seen_inputs:
            fail('duplicate input')
        seen_inputs.add(folded)
        wording = fold_wording(text)
        wording_counts[wording] = wording_counts.get(wording, 0) + 1
        rows.append(row)
    if n >= 2:
        cap = n // 2
        for count in wording_counts.values():
            if count > cap:
                fail('wording not varied')
    return rows


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args(argv)
    rows = build(args.seed, args.per_task)
    chunks = [json.dumps(row, ensure_ascii=True, allow_nan=False) for row in rows]
    if chunks:
        sys.stdout.write(NL.join(chunks) + NL)


if __name__ == '__main__':
    main(sys.argv[1:])
