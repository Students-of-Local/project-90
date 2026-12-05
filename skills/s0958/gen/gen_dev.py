import argparse
import hashlib
import json
import datetime

CUES = {
    'purchase': ['purchase received from', 'vendor delivery from'],
    'sale': ['sale at register to', 'sold to'],
    'requisition': ['requisition issued to', 'stock requisition for'],
}
KINDS = ['purchase', 'sale', 'requisition']

A = ['Maple', 'Birch', 'Cedar', 'Willow', 'Alder', 'Juniper', 'Aspen', 'Harbor', 'Summit', 'Copper', 'Linden', 'Sable', 'Briar', 'Falcon']
B = ['Court', 'Lane', 'Ridge', 'Street', 'Hollow', 'Crossing', 'Park', 'Point', 'Row', 'Corner']
C = ['Outfitters', 'Home Goods', 'Mercantile', 'Supply', 'Trading Post', 'Gifts', 'Apparel', 'Variety', 'Hardware']

VENDORS = ['Harbor Supply Co', 'Delta Textile Ltd', 'Norwood Wholesale', 'Kessler Imports', 'Brightway Distributors',
           'Orchard Paper Co', 'Tamarack Goods', 'Pinecrest Vendors Inc', 'Lowell Brothers', 'Sunvale Trading',
           'Quill and Anchor Ltd', 'Redfern Wholesale']
CUSTOMERS = ['Walk-in customer', 'Priya Natarajan', 'Tomas Reyes', 'Gwen Ashby', 'Omar Haddad', 'Lena Kowalski',
             'Corporate account Bluebell', 'Marcus Ellery', 'Yuki Hartmann', 'Online pickup customer', 'Dana Whitcomb']
DEPTS = ['Window Display', 'Seasonal Aisle', 'Back Office', 'Fitting Rooms', 'Stockroom Returns', 'Marketing',
         'Cafe Counter', 'Gift Wrap Desk', 'Staff Uniform Pool', 'Visual Merchandising']
ITEMS = ['Canvas tote', 'Wool scarf', 'Ceramic lamp', 'String lights', 'Glass candle jar', 'Leather belt', 'Cotton throw',
         'Steel water bottle', 'Garden trowel', 'Rain poncho', 'Picture frame 5x7', 'Beeswax candle', 'Trail socks',
         'Enamel mug', 'Door mat', 'Wooden spoon set', 'Notebook, lined', 'Silk ribbon spool', 'Pillar candle',
         'Kitchen towel pack', 'Bamboo tray', 'Wall clock']
PREFIXES = ['PO', 'S', 'RQ', 'REQ', 'INV', 'DL', 'SL', 'TR', 'MR', 'GR', 'RCV', 'T']
CLERKS = ['Rae', 'Ibo', 'Sam', 'Kit', 'Noor', 'Del']
BAYS = ['Bay A', 'Bay C', 'Front', 'Dock', 'Rear', 'Floor']


class Gen:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def r(self, m):
        self.k += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).hexdigest()
        return int(d[:12], 16) % m

    def pick(self, lst):
        return lst[self.r(len(lst))]


def fmt_int(v, commas):
    return f"{v:,}" if commas else str(v)


def fmt_price(cents, commas):
    d, c = divmod(cents, 100)
    ds = f"{d:,}" if commas else str(d)
    return f"{ds}.{c:02d}"


def build(seed, n):
    g = Gen(seed, n)
    store = f"{g.pick(A)} {g.pick(B)} {g.pick(C)}"
    layout = (n + seed) % 3
    commas = g.r(2) == 0
    store_first = g.r(2) == 0
    count = 3 + g.r(6)
    items = []
    while len(items) < 4:
        it = g.pick(ITEMS)
        if it not in items:
            items.append(it)
    order = KINDS[:]
    # rotate / shuffle the first three kinds
    rot = g.r(3)
    order = order[rot:] + order[:rot]
    if g.r(2):
        order = [order[1], order[0], order[2]]
    kinds = order[:]
    while len(kinds) < count:
        kinds.append(g.pick(KINDS + ['purchase', 'sale']))
    if g.r(2):
        # keep some variety in order: swap a couple of positions after the first three
        i = g.r(count)
        j = g.r(count)
        kinds[i], kinds[j] = kinds[j], kinds[i]
        if len(set(kinds)) < 3:
            kinds = order + kinds[3:]
    entries = []
    used = set()
    base = 100 + g.r(8000)
    for idx in range(count):
        kind = kinds[idx]
        while True:
            pre = g.pick(PREFIXES)
            num = base + idx * (1 + g.r(7)) + g.r(3)
            width = 4 if g.r(3) else 2
            doc = f"{pre}-{num:0{width}d}"
            if doc not in used:
                used.add(doc)
                break
        cue = g.pick(CUES[kind])
        party = g.pick({'purchase': VENDORS, 'sale': CUSTOMERS, 'requisition': DEPTS}[kind])
        item = g.pick(items)
        if kind == 'purchase':
            qty = 1000 + g.r(2500) if g.r(4) == 0 else 6 + g.r(120)
            cents = (300 + g.r(4000)) * 10 // 10
            cents = (cents // 10) * 10 + 1 + g.r(9)
        elif kind == 'sale':
            qty = 1 + g.r(6)
            if g.r(8) == 0:
                cents = 100000 + g.r(40000)
            else:
                cents = 499 + g.r(20000)
            cents = (cents // 10) * 10 + 1 + g.r(9)
        else:
            qty = 1 + g.r(40)
            cents = 150 + g.r(3000)
            cents = (cents // 10) * 10 + 1 + g.r(9)
        entries.append({'doc_no': doc, 'kind': kind, 'party': party, 'item': item,
                        'quantity': qty, 'unit_price': round(cents / 100.0, 2), '_c': cents, '_cue': cue})
    dt = datetime.date(2024, 1, 2) + datetime.timedelta(days=g.r(330))
    dstyle = g.r(3)
    ds = [dt.strftime('%B %d, %Y'), dt.isoformat(), dt.strftime('%d %b %Y')][dstyle]

    qlab = g.pick(['Qty', 'Quantity', 'Units', 'Count'])
    plab = g.pick(['Unit price', 'Price each', 'Cost ea', 'Price/unit'])
    dlab = g.pick(['Doc no', 'Document', 'Ref', 'Slip'])
    text = ''
    if layout == 0:
        if store_first:
            head = g.pick([f"{store} - daily stock and sales log, {ds}", f"{store} daily stock log for {ds}"])
        else:
            head = g.pick([f"Daily stock and sales log, {ds}. Store: {store}",
                           f"Floor supervisor's log for {ds} at {store}"])
        cols = ['doc', 'what', 'item', 'qty', 'price']
        for i in range(len(cols) - 1, 0, -1):
            j = g.r(i + 1)
            cols[i], cols[j] = cols[j], cols[i]
        extra = g.r(3)
        if extra == 1:
            cols.insert(g.r(len(cols) + 1), 'clerk')
        elif extra == 2:
            cols.insert(g.r(len(cols) + 1), 'bay')
        names = {'doc': dlab, 'what': 'Details', 'item': 'Item', 'qty': qlab, 'price': plab,
                 'clerk': 'Clerk', 'bay': 'Area'}
        lines = [head, '', '| ' + ' | '.join(names[c] for c in cols) + ' |']
        for e in entries:
            cell = {'doc': e['doc_no'], 'what': f"{e['_cue']} {e['party']}", 'item': e['item'],
                    'qty': fmt_int(e['quantity'], commas), 'price': '$' + fmt_price(e['_c'], commas),
                    'clerk': g.pick(CLERKS), 'bay': g.pick(BAYS)}
            lines.append('| ' + ' | '.join(cell[c] for c in cols) + ' |')
        lines.append('')
        lines.append(g.pick(['End of log.', 'Supervisor to file this log with the day books.', 'Totals to follow once the log is closed.']))
        text = '\n'.join(lines)
    elif layout == 1:
        if store_first:
            head = f"{store} kept this stock log on {ds}."
        else:
            head = g.pick([f"On {ds} the supervisor at {store} wrote up the stock log.",
                           f"This is the stock log for {store}, dated {ds}."])
        parts = [head]
        uw = g.pick(['units', 'pieces'])
        for e in entries:
            q = fmt_int(e['quantity'], commas)
            p = fmt_price(e['_c'], commas)
            t = g.r(3)
            if t == 0:
                s = f"Document {e['doc_no']}: {e['_cue']} {e['party']}, {q} {uw} of {e['item']} at ${p} each."
            elif t == 1:
                s = f"{e['doc_no']} - {e['_cue']} {e['party']}; {e['item']}, {q} {uw}, ${p} per unit."
            else:
                s = f"Under {e['doc_no']} we logged {e['_cue']} {e['party']} covering {q} x {e['item']} priced at ${p} a unit."
            parts.append(s)
        parts.append(g.pick(['Nothing else was written up today.', 'No other paperwork crossed the desk.']))
        text = (' ' if g.r(2) else '\n').join(parts)
    else:
        if store_first:
            head = f"{store} - paperwork packet for {ds}, collected by the floor supervisor."
        else:
            head = g.pick([f"Paperwork packet for {ds} from {store}; each slip below is filed separately.",
                           f"Slips gathered at the {store} desk on {ds}."])
        blocks = [head]
        for i, e in enumerate(entries):
            q = fmt_int(e['quantity'], commas)
            p = fmt_price(e['_c'], commas)
            t = g.r(3)
            if t == 0:
                b = f"== {e['doc_no']} ==\nNote from the floor: {e['_cue']} {e['party']}. Goods: {e['item']}. {qlab} {q}, {plab.lower()} ${p}. Initialed by {g.pick(CLERKS)}."
            elif t == 1:
                b = f"-- slip {e['doc_no']} --\n{e['item']} went through today: {e['_cue']} {e['party']}. We counted {q} at ${p} apiece. Left in {g.pick(BAYS)}."
            else:
                b = f"[{dlab}: {e['doc_no']}] {e['_cue']} {e['party']} - {e['item']} / {qlab.lower()} {q} / ${p} each. Checked by {g.pick(CLERKS)}."
            blocks.append(b)
        text = '\n\n'.join(blocks)
    facts_entries = [{k: v for k, v in e.items() if not k.startswith('_')} for e in entries]
    return text, {'store': store, 'entries': facts_entries}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        norm = ' '.join(text.lower().split())
        salt = 0
        while norm in seen:
            salt += 1
            text, facts = build(a.seed + 1000 * salt, n)
            norm = ' '.join(text.lower().split())
        seen.add(norm)
        row = {'id': f"d-s{a.seed}-t958-{n:02d}", 'sample_no': 958, 'input': text, 'facts': facts}
        print(json.dumps(row))


main()
