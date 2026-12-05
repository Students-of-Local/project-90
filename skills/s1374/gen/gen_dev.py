import argparse
import hashlib
import json


class R:
    def __init__(self, seed, row):
        self.seed = seed
        self.row = row
        self.c = 0

    def n(self, k):
        h = hashlib.sha256(f"{self.seed}-{self.row}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(h[:8], 'big') % k

    def pick(self, lst):
        return lst[self.n(len(lst))]

    def take(self, lst):
        return lst.pop(self.n(len(lst)))


def shuffle(r, lst):
    a = list(lst)
    for i in range(len(a) - 1, 0, -1):
        j = r.n(i + 1)
        a[i], a[j] = a[j], a[i]
    return a


CLIENTS = [
    "Harbor Supply Co", "Northgate Print Shop", "Maple Ridge Dental", "Cedar Point Hardware",
    "Bluebird Cafe", "Lakeside Garden Club", "Summit Credit Union", "Alder Street Bakery",
    "Redwood Animal Clinic", "Granite Peak Outfitters", "Willow Creek Library", "Oakhurst Realty",
    "Pinecrest Hotel", "Silverline Transit", "Fairview Community College", "Copperfield Farms",
    "Juniper Books", "Stonebridge Brewery", "Meadowlark School", "Ironwood Fitness",
    "Brightwater Pharmacy", "Tidewater Marine Supply", "Sunrise Orchard", "Foxglove Florist",
    "Evergreen Tool Rental", "Kestrel Bike Works", "Lantern Yoga Studio", "Quarry Hill Winery",
    "Prairie Wind Energy", "Harvest Moon Diner", "Clearwater Plumbing", "Beacon Hill Museum",
    "Orchard Lane Nursery", "Thistle Tea House", "Marlow Auto Parts", "Birchwood Camp",
    "Topaz Jewelers", "Westfield Rotary Club", "Cobalt Electric",
]
PRODUCTS = [
    "Spring Flyer", "Menu", "Fall Catalog", "Open House Brochure", "Holiday Mailer",
    "Annual Report Insert", "Service Price Sheet", "Member Newsletter", "Event Program",
    "Trade Show Handout", "Gift Guide", "Winter Rate Card", "Tri-fold Brochure",
    "Welcome Packet", "Product Sheet",
]
HEAD_NAMES = ["Headline", "Title", "Cover Line", "Masthead"]
BODY_NAMES = [
    "Subhead", "Intro", "Body Copy", "Price List", "Sidebar Tips", "Caption", "Footer",
    "Pull Quote", "Byline", "Legal Notice", "Contact Block", "Schedule", "Directions",
    "Offer Box", "Credits", "Testimonial", "Specials", "Hours", "Disclaimer",
]
HEAD_TEXTS = [
    "Spring Sale Starts Friday", "Annual Open House", "Fresh Baked Daily", "Winter Hours Begin",
    "Meet Your New Neighbors", "Quality You Can Trust", "Join Us This Season", "Welcome Back Members",
]
BODY_TEXTS = [
    "Everything in store is marked down", "Oil blades twice a year", "Open daily 9 to 5",
    "Rakes 12 Shovels 15", "Call ahead to reserve a table", "Free parking behind the building",
    "Ask about allergens", "Bring this flyer for a free gift", "All sales are final after thirty days",
    "Visit our website for the full schedule", "Members receive early entry",
    "Classes fill quickly so register early", "Gift cards are available at the front desk",
    "Proceeds support local youth programs", "Lunch served from noon until two",
    "Soup Salad Bread", "Pie Stew Roast", "Closed on public holidays", "Delivery within ten miles",
    "Parking permits required on weekdays",
]
CUES = {
    'enlarge': ['enlarge', 'increase', 'make larger'],
    'reduce': ['reduce', 'shrink', 'make smaller'],
    'keep': ['keep', 'no change', 'leave as is'],
}
KINDS = ['enlarge', 'reduce', 'keep']
DL = ["Page text depth", "Live area height", "Text depth per page", "Type area depth"]
GL = ["Gap between blocks", "Space between blocks", "Block spacing", "Inter-block gap"]
HDR = {
    'name': ["Block", "Item", "Label", "Element"],
    'text': ["Copy", "Text", "Keyed copy", "Copy to key"],
    'lines': ["Lines", "Ln", "Line count", "No. of lines"],
    'size': ["Size", "Pt size", "Current size", "Type size"],
    'change': ["Change", "Size action", "Action", "Markup"],
    'delta': ["By", "Delta", "Amount", "Pts"],
}
FACES = ["Garamond", "Helvetica", "Palatino", "Futura Bold", "Times Roman", "Gill Sans", "Caslon"]
BASES = [400, 450, 480, 500, 540, 600, 624, 650, 700, 720, 792, 800, 864, 1000, 1008, 1200]
GAPS = [6, 8, 9, 10, 12, 12, 14, 16, 18, 24, 0, 12]


def fmt(n, comma):
    return f"{n:,}" if comma and n >= 1000 else str(n)


def phrase(b):
    if b['change'] == 'keep':
        return f"{b['cue']} (0 pt)"
    return f"{b['cue']} by {b['delta_pt']} pt"


def set_change(r, b, kind):
    b['change'] = kind
    b['cue'] = r.pick(CUES[kind])
    if kind == 'keep':
        b['delta_pt'] = 0
    elif kind == 'enlarge':
        b['delta_pt'] = 1 + r.n(8)
    else:
        b['delta_pt'] = 1 + r.n(min(8, b['size_pt'] - 5))


def new_size(b):
    if b['change'] == 'enlarge':
        return b['size_pt'] + b['delta_pt']
    if b['change'] == 'reduce':
        return b['size_pt'] - b['delta_pt']
    return b['size_pt']


def make_blocks(r, n):
    heads = list(HEAD_NAMES)
    bodies = list(BODY_NAMES)
    htx = list(HEAD_TEXTS)
    btx = list(BODY_TEXTS)
    blocks = []
    for i in range(n):
        if i == 0:
            name = r.take(heads)
            text = r.take(htx)
            size = 24 + r.n(25)
            lines = 1 + r.n(3)
        else:
            name = r.take(bodies)
            text = r.take(btx)
            size = [8, 9, 10, 10, 11, 12, 12, 14, 16, 18, 20, 24][r.n(12)]
            lines = 1 + r.n(24)
        b = {'name': name, 'text': text, 'lines': lines, 'size_pt': size}
        k = r.n(10)
        kind = 'enlarge' if k < 4 else ('reduce' if k < 7 else 'keep')
        set_change(r, b, kind)
        blocks.append(b)
    if len(set(b['change'] for b in blocks)) == 1:
        cur = blocks[1]['change']
        other = [k for k in KINDS if k != cur]
        set_change(r, blocks[1], r.pick(other))
    return blocks


def choose_depth(r, blocks, gap, add):
    hs = [b['lines'] * (new_size(b) + add) for b in blocks]
    mx = max(hs)
    n = len(blocks)
    mode = r.n(6)
    if mode in (2, 3):
        start = 1 + r.n(max(1, n - 2))
        for k in range(start, n):
            s = sum(hs[:k + 1]) + k * gap
            if mode == 2 and s >= mx:
                return s
            if mode == 3 and s - 1 >= mx:
                return s - 1
    if mode == 4:
        return mx
    base = r.pick(BASES)
    if base < mx:
        return mx + r.n(60)
    return base


def spec_items(r, c):
    D = fmt(c['depth'], c['comma'])
    dl = r.pick(DL)
    di = r.pick([f"{dl}: {D} pt", f"{dl} {D} points", f"{dl} = {D} pt"])
    gl = r.pick(GL)
    gi = r.pick([f"{gl}: {c['gap']} pt", f"{gl} {c['gap']} points"])
    a = c['add']
    li = r.pick([
        f"Leading = size + {a} pt",
        f"Leading rule: point size plus {a} pt",
        f"Leading: add {a} pt to the size",
        f"Leading is size + {a} pt",
    ])
    ex = [
        f"Copies: {fmt(c['qty'], c['comma'])}",
        f"Due {c['due']}",
        f"Stock: {c['stock']}",
        f"Colors {c['colors']}",
        f"Customer PO {c['po']}",
        f"Proof round {c['proof']}",
    ]
    ex = shuffle(r, ex)[:4]
    return [di, gi, li] + ex


def chunk_lines(r, items, size=4):
    items = shuffle(r, items)
    out = []
    for i in range(0, len(items), size):
        out.append("; ".join(items[i:i + size]))
    return "\n".join(out)


def layout_a(r, c):
    blocks = c['blocks']
    cols = ['name', 'text', 'lines', 'size', 'change', 'delta']
    if r.n(10) < 7:
        order = ['name'] + shuffle(r, cols[1:])
    else:
        order = shuffle(r, cols)
    sep = ' | ' if r.n(2) else '\t'
    plain = r.n(2) == 0
    hdr = []
    for k in order:
        h = r.pick(HDR[k])
        if plain and k in ('size', 'delta'):
            h += ' (pt)'
        hdr.append(h)
    rows = [sep.join(hdr)]
    for b in blocks:
        cells = []
        for k in order:
            if k == 'name':
                cells.append(b['name'])
            elif k == 'text':
                cells.append(b['text'])
            elif k == 'lines':
                cells.append(str(b['lines']))
            elif k == 'size':
                cells.append(str(b['size_pt']) if plain else f"{b['size_pt']} pt")
            elif k == 'change':
                cells.append(b['cue'])
            else:
                cells.append(str(b['delta_pt']) if plain else f"{b['delta_pt']} pt")
        rows.append(sep.join(cells))
    if c['start_job']:
        head = f"{c['job']} - prepress job ticket {c['jobno']}"
    else:
        head = f"PREPRESS JOB TICKET {c['jobno']}\nJob: {c['job']}"
    body = chunk_lines(r, spec_items(r, c))
    tail = f"Prepared by {c['ops']}"
    return head + "\n" + body + "\n\n" + "\n".join(rows) + "\n\n" + tail


def layout_b(r, c):
    D = fmt(c['depth'], c['comma'])
    a = c['add']
    g = c['gap']
    meta = f"{fmt(c['qty'], c['comma'])} copies on {c['stock']}, due {c['due']}"
    if c['start_job']:
        intro = f"{c['job']} - job ticket {c['jobno']}: {meta}."
    else:
        intro = f"Ticket {c['jobno']} is for the {c['job']} job ({meta})."
    t = r.n(3)
    if t == 0:
        spec = (f"The {r.pick(DL).lower()} is {D} pt, with {g} pt of space between blocks, "
                f"and the leading rule is size + {a} pt.")
    elif t == 1:
        spec = (f"Every page has {D} pt of live area depth; leave a {g} pt gap after each block; "
                f"leading comes to the point size plus {a} pt.")
    else:
        spec = (f"Set the page text depth at {D} pt. Block spacing is {g} pt. "
                f"Leading: size + {a} pt.")
    quote = r.n(2) == 0
    sents = []
    for b in c['blocks']:
        ph = phrase(b)
        tx = f'"{b["text"]}"' if quote else b['text']
        v = r.n(3)
        if v == 0:
            s = (f"The {b['name']} block reads {tx}. It runs {b['lines']} lines set at "
                 f"{b['size_pt']} pt; instruction: {ph}.")
        elif v == 1:
            s = (f"{b['name']} - copy: {tx} - {b['lines']} lines at {b['size_pt']} pt - "
                 f"markup says {ph}.")
        else:
            s = (f"{b['name']} has {b['lines']} lines of copy at {b['size_pt']} pt, keyed as: "
                 f"{tx}. Markup: {ph}.")
        sents.append(s)
    joiner = "\n" if r.n(2) else " "
    return intro + " " + spec + "\n\n" + joiner.join(sents)


def layout_c(r, c):
    blocks = c['blocks']
    items = spec_items(r, c)
    if c['start_job']:
        first = f"{c['job']} - production packet, 4 documents\n"
        tk = f"=== JOB TICKET {c['jobno']} ===\n"
    else:
        first = ""
        tk = f"=== JOB TICKET {c['jobno']} ===\nJob: {c['job']}\n"
    ticket = tk + chunk_lines(r, items)
    lines_in_deck = r.n(2) == 0
    dstyle = r.n(2)
    deck = ["=== COPY DECK (client approved) ==="]
    spec = ["=== TYPE SPEC SHEET ==="]
    mk = [f"=== EDITOR MARKUP, proof round {c['proof']} ==="]
    for b in blocks:
        if lines_in_deck:
            if dstyle:
                deck.append(f"{b['name']} - {b['text']} - {b['lines']} lines")
            else:
                deck.append(f"{b['name']}: {b['text']} [{b['lines']} lines]")
            spec.append(f"{b['name']} | {r.pick(FACES)} | {b['size_pt']} pt")
        else:
            if dstyle:
                deck.append(f"{b['name']} - {b['text']}")
            else:
                deck.append(f"{b['name']}: {b['text']}")
            spec.append(f"{b['name']} | {r.pick(FACES)} | {b['size_pt']} pt | {b['lines']} lines")
        mk.append(f"{b['name']}: {phrase(b)}")
    rest = shuffle(r, ["\n".join(deck), "\n".join(spec), "\n".join(mk)])
    return first + ticket + "\n\n" + "\n\n".join(rest)


def build(seed, row, N):
    r = R(seed, row)
    g = seed * N + row
    job = f"{CLIENTS[g % len(CLIENTS)]} {PRODUCTS[(g // len(CLIENTS) + g * 5 + seed) % len(PRODUCTS)]}"
    n = 3 + r.n(6)
    blocks = make_blocks(r, n)
    gap = r.pick(GAPS)
    add = 1 + r.n(4)
    depth = choose_depth(r, blocks, gap, add)
    c = {
        'job': job, 'blocks': blocks, 'gap': gap, 'add': add, 'depth': depth,
        'comma': r.n(2) == 0,
        'start_job': r.n(2) == 0,
        'jobno': f"J-{1000 + r.n(9000)}",
        'qty': r.pick([500, 1000, 1500, 2500, 5000, 10000]),
        'due': f"2025-{1 + r.n(12):02d}-{1 + r.n(28):02d}",
        'stock': r.pick(["80 lb gloss text", "100 lb matte cover", "60 lb uncoated offset", "70 lb silk text"]),
        'colors': r.pick(["4/4", "1/1", "4/0", "2/2"]),
        'po': 10000 + r.n(90000),
        'proof': 1 + r.n(3),
        'ops': r.pick(["MK", "JT", "RD", "LS", "AP"]),
    }
    lay = (row + seed) % 3
    if lay == 0:
        text = layout_a(r, c)
    elif lay == 1:
        text = layout_b(r, c)
    else:
        text = layout_c(r, c)
    facts = {
        'job_name': job,
        'page_depth_pt': depth,
        'gap_pt': gap,
        'leading_add_pt': add,
        'blocks': [
            {
                'name': b['name'], 'text': b['text'], 'lines': b['lines'],
                'size_pt': b['size_pt'], 'change': b['change'], 'delta_pt': b['delta_pt'],
            }
            for b in blocks
        ],
    }
    return {
        'id': f"d-s{seed}-t1374-{row:02d}",
        'sample_no': 1374,
        'input': text,
        'facts': facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    for row in range(a.per_task):
        print(json.dumps(build(a.seed, row, a.per_task)))


if __name__ == '__main__':
    main()
