import argparse
import hashlib
import json
import sys

PRODUCTS = ["corn", "soybeans", "wheat", "oats", "barley", "sorghum"]
CUES = {
    "corn": ["corn", "yellow corn", "maize"],
    "soybeans": ["soybeans", "soy", "soya"],
    "wheat": ["wheat", "HRW wheat", "SRW wheat"],
    "oats": ["oats", "feed oats"],
    "barley": ["barley", "malting barley"],
    "sorghum": ["sorghum", "milo"],
}
STATUS_CUES = {
    "confirmed": ["confirmed", "firm order", "released"],
    "cancelled": ["cancelled", "canceled", "void"],
    "quote": ["quote", "inquiry", "not yet firm"],
}
CUSTOMERS = [
    "Ashland Poultry",
    "Two Rivers Milling Inc",
    "Keokuk Processors Inc",
    "Flatwater Cattle Co",
    "Blackbird Elevator Co",
    "Sandhill Dairy",
    "Bitterroot Growers Inc",
    "Red Oak Commodities",
    "Litchfield Seed Co",
    "High Plains Broilers",
    "Willow Creek Milling Inc",
    "Dry Creek Ranch",
    "Union Stock Yards Co",
    "Meridian Hatchery",
    "Pellam Shippers Co",
    "Coldwater Spur Dairy",
    "North Siding Buyers",
    "Rook Hollow Foods Inc",
    "Vesper Junction Co",
    "Lantern Hill Packing",
    "Blue Stem Cattle Co",
    "Iron Gate Foods",
    "Marrowbone Dairy Inc",
    "Trestle Road Co",
]
HOUSES = [
    "Rook Creek house",
    "Pellam yard",
    "Coldwater Spur desk",
    "Lantern Hill annex",
    "Marrowbone bins",
    "Trestle Road office",
    "Blue Stem pit",
    "Iron Gate shed",
    "Vesper Junction floor",
    "North Siding board",
]
CLERKS = [
    "N. Harrow", "P. Quill", "S. Brant", "L. Moss", "C. Adel",
    "R. Kemp", "D. Yarrow", "F. Ostler", "M. Pell", "J. Voss",
]
DAYS = [
    "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth",
    "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth", "fifteenth",
    "sixteenth", "seventeenth", "eighteenth", "nineteenth", "twentieth",
    "twenty-first", "twenty-second", "twenty-third", "twenty-fourth",
    "twenty-fifth", "twenty-sixth", "twenty-seventh", "twenty-eighth",
]
MONTHS = ["March", "April", "May", "June", "July", "August", "September", "October"]
PREFIXES = ["BK", "EL", "GN", "LF", "WH", "CX", "RD", "JM", "SB", "NP", "HV", "TQ"]
SHAPES = [
    {"k": 3, "lines": [(0, "confirmed"), (1, "confirmed"), (0, "cancelled"), (2, "quote"), (0, "confirmed")],
     "extra": False, "modes": ["short", "surplus", "idle_stock"], "repeat": None},
    {"k": 2, "lines": [(0, "confirmed"), (1, "confirmed"), (0, "confirmed")],
     "extra": True, "modes": ["inbound_only", "short", "idle_stock"], "repeat": (0, 2)},
    {"k": 2, "lines": [(0, "cancelled"), (0, "quote"), (1, "confirmed"), (1, "confirmed")],
     "extra": False, "modes": ["idle_stock", "exact"], "repeat": None},
    {"k": 4, "lines": [(0, "confirmed"), (1, "confirmed"), (2, "cancelled"), (3, "quote")],
     "extra": False, "modes": ["short", "exact", "idle_stock", "idle_stock"], "repeat": None},
    {"k": 3, "lines": [(0, "confirmed"), (1, "quote"), (0, "cancelled"), (2, "confirmed"), (1, "confirmed")],
     "extra": False, "modes": ["short", "surplus", "zero"], "repeat": (0, 4)},
    {"k": 3, "lines": [(0, "confirmed"), (0, "confirmed"), (1, "cancelled"), (1, "confirmed"), (2, "quote"), (2, "confirmed")],
     "extra": True, "modes": ["short", "surplus", "exact", "idle_stock"], "repeat": (1, 3)},
    {"k": 2, "lines": [(0, "confirmed"), (0, "quote"), (1, "cancelled"), (1, "confirmed")],
     "extra": True, "modes": ["zero_in", "inbound_only", "zero"], "repeat": None},
    {"k": 3, "lines": [(0, "quote"), (1, "confirmed"), (1, "cancelled"), (2, "confirmed"), (2, "confirmed")],
     "extra": False, "modes": ["idle_stock", "short", "surplus"], "repeat": (3, 4)},
    {"k": 4, "lines": [(0, "cancelled"), (0, "confirmed"), (1, "quote"), (2, "confirmed"), (3, "cancelled")],
     "extra": False, "modes": ["short", "idle_stock", "exact", "idle_stock"], "repeat": None},
    {"k": 2, "lines": [(0, "confirmed"), (1, "confirmed"), (0, "quote"), (1, "cancelled"), (0, "confirmed"), (1, "quote")],
     "extra": True, "modes": ["exact", "short", "idle_stock"], "repeat": (0, 4)},
]


class Bag:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def nxt(self):
        seed, n = self.seed, self.n
        digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self.n += 1
        return int.from_bytes(digest, "big")

    def randint(self, lo, hi):
        return lo + self.nxt() % (hi - lo + 1)

    def pick(self, seq):
        return seq[self.randint(0, len(seq) - 1)]

    def shuffle(self, seq):
        items = list(seq)
        for i in range(len(items) - 1, 0, -1):
            j = self.randint(0, i)
            items[i], items[j] = items[j], items[i]
        return items


def conflicts(n, blocked, amounts, equal_ok):
    if n == 0:
        return False
    s = str(n)
    for t in blocked:
        if s == t or s in t or t in s:
            return True
    for t in amounts:
        if s == t:
            if not equal_ok:
                return True
            continue
        if s in t or t in s:
            return True
    return False


def draw_free(bag, lo, hi, blocked, amounts, equal_ok):
    for _ in range(400):
        n = bag.randint(lo, hi)
        if n and not conflicts(n, blocked, amounts, equal_ok):
            return n
    start = bag.randint(lo, hi)
    span = hi - lo + 1
    for step in range(span):
        n = lo + (start - lo + step) % span
        if n and not conflicts(n, blocked, amounts, equal_ok):
            return n
    raise RuntimeError("number draw failed")


def fmt(n):
    if n >= 1000:
        return f"{n:,}"
    return str(n)


def word_ok(text, phrase):
    start = 0
    while True:
        at = text.find(phrase, start)
        if at < 0:
            return False
        before = text[at - 1] if at else ""
        after_at = at + len(phrase)
        after = text[after_at] if after_at < len(text) else ""
        if not (before.isalnum() or before == "_") and not (after.isalnum() or after == "_"):
            return True
        start = at + 1


def propose(bag, mode, demand):
    if mode == "zero":
        return 0, 0
    if mode == "idle_stock":
        inbound = 0 if bag.randint(0, 2) == 0 else bag.randint(80, 900)
        return bag.randint(80, 2800), inbound
    if mode == "short":
        if demand < 1:
            return 0, 0
        cover = bag.randint(0, demand - 1)
        inbound = bag.randint(0, cover)
        return cover - inbound, inbound
    if mode == "surplus":
        extra = bag.randint(200, 3500)
        inbound = 0 if bag.randint(0, 1) == 0 else bag.randint(80, 1500)
        return demand + extra, inbound
    if mode == "exact":
        if demand < 1:
            return 0, 0
        inbound = bag.randint(0, demand)
        return demand - inbound, inbound
    if mode == "zero_in":
        if demand < 1:
            return 0, 0
        return bag.randint(0, demand - 1), 0
    if mode == "inbound_only":
        if demand < 2:
            return 0, 0
        return 0, bag.randint(1, demand - 1)
    raise RuntimeError("bad mode")


def pair_ok(on_hand, inbound, blocked, amounts):
    for n in (on_hand, inbound):
        if n and conflicts(n, blocked, amounts, True):
            return False
    if on_hand and inbound:
        s, t = str(on_hand), str(inbound)
        if s in t or t in s:
            return False
    return True


def stash(on_hand, inbound, amounts):
    if on_hand:
        amounts.add(str(on_hand))
    if inbound:
        amounts.add(str(inbound))


def sweep(mode, demand):
    if mode == "idle_stock":
        for on_hand in range(80, 2400, 20):
            yield on_hand, 0
    elif mode in ("short", "zero_in"):
        for on_hand in range(1, max(demand, 1)):
            yield on_hand, 0
    elif mode == "surplus":
        for extra in range(200, 5000, 10):
            yield demand + extra, 0
    elif mode == "exact":
        if demand > 0:
            yield demand, 0
            yield 0, demand
        for inbound in range(demand + 1):
            yield demand - inbound, inbound
    elif mode == "inbound_only":
        for inbound in range(1, max(demand, 1)):
            yield 0, inbound
    else:
        yield 0, 0


def draw_pair(bag, mode, demand, blocked, amounts):
    if demand == 0 and mode != "zero":
        mode = "idle_stock"
    for _ in range(800):
        on_hand, inbound = propose(bag, mode, demand)
        if pair_ok(on_hand, inbound, blocked, amounts):
            stash(on_hand, inbound, amounts)
            return on_hand, inbound
    for on_hand, inbound in sweep(mode, demand):
        if pair_ok(on_hand, inbound, blocked, amounts):
            stash(on_hand, inbound, amounts)
            return on_hand, inbound
    return 0, 0


def choose_cue(bag, product, seen):
    opts = CUES[product]
    used = seen.setdefault(product, [])
    fresh = [c for c in opts if c not in used]
    pick = bag.pick(fresh or opts)
    used.append(pick)
    return pick


def header(kind, house, clerk, when):
    banners = [
        f"BUYER BLOTTER\n{house}\nPrepared by {clerk}. Book dated {when}.",
        f"YARD NOTE\n{house}\nFrom {clerk}, {when}.",
        f"SCALE HOUSE MAIL\nFrom: {clerk} at {house}\nTo: the grain buyer\nSubject: spindle and bin board\nDay: {when}",
        f"SLIP PACKET\n{house}\nClerk {clerk}. {when}.",
        f"REGISTER CODE BOOK\n{house}\nA booking row is account, then desk mark, then bushels, then ticket, then grain wording.\nA yard row is grain wording, then bushels dumped, then bushels still rolling.\nClerk {clerk}. {when}.",
        f"INCOMING FAX\nTo the buyer at {house}\nFrom {clerk}\nDay {when}\nAbout bookings to set beside the yard",
        f"DELIVERY DESK LOG\nLocation: {house}\nKeeper: {clerk}\nDay: {when}",
        f"MORNING SHEET\n{house} / {clerk} / {when}",
        f"STAPLED COVER\nHouse {house}\nWho typed it: {clerk}\nWhen: {when}\nUnder this cover: the booking list and the yard list.",
        f"DESK LETTER\n{house}\nBuyer desk\n{when}\n{clerk} left this letter with the morning book.",
    ]
    return banners[kind]


def order_title(kind):
    return [
        "Open orders, top of the pile first",
        "Orders on the spindle, in the order received",
        "Copied off the spindle from top to bottom.",
        "Customer slips",
        "BOOKINGS",
        "Slips follow.",
        "Customer orders logged this morning",
        "Order pile, top first",
        "ORDER LIST",
        "The order pile, copied in order",
    ][kind]


def stock_title(kind):
    return [
        "Bins and loads already bought",
        "Yard position, one line per grain, in bushels",
        "Bin board, top to bottom",
        "Yard schedule, rolling loads before dumped bushels",
        "YARD",
        "Yard lines follow.",
        "What the yard already has",
        "Yard rows",
        "YARD LIST",
        "The yard book, copied in order",
    ][kind]


def remark(kind):
    return [
        "Two slips were pinned together. Figures are bushels.",
        "The yard count was taken before the doors opened.",
        "Every slip that was still on the spindle is copied above.",
        "The yard schedule sits behind the slips.",
        "Read the code book before either list.",
        "The fax ends after the yard lines.",
        "Logged while the trucks were still in the yard.",
        "Yard rows are listed before the order pile.",
        "The cover sits on both lists.",
        "The letter follows the pile from top to bottom.",
    ][kind]


def booking_line(kind, o):
    no, who, grain, bu, mark = o["order_no"], o["customer"], o["cue"], o["qty_s"], o["status_cue"]
    if kind == 0:
        return f"{no}    {who}    {grain}    {bu} bushels    {mark}"
    if kind == 1:
        return f"{who} filed ticket {no}. The slip names {grain}. Bushels written down: {bu}. Desk mark: {mark}."
    if kind == 2:
        return f"Slip {no}. Account {who}. They named {grain}. Bushels written there: {bu}. Mark written there: {mark}."
    if kind == 3:
        return f"Ticket {no}\nBuyer account {who}\nGrain named {grain}\nBushels entered {bu}\nHow the desk marked it: {mark}"
    if kind == 4:
        return f"{who}; {mark}; {bu} bushels; {no}; {grain}"
    if kind == 5:
        return f"{no} / {grain} / {who} / {mark} / {bu} bushels"
    if kind == 6:
        return f"{who}    ticket {no}    {bu} bushels of {grain}    marked {mark}"
    if kind == 7:
        return f"{mark} | {bu} bushels | {grain} | {who} | {no}"
    if kind == 8:
        return f"Account {who} asked under ticket {no}. Grain wording {grain}. Bushel count {bu}. Desk mark {mark}."
    return f"Next. {who}, ticket {no}, grain {grain}, bushels {bu}, mark {mark}."


def stock_line(kind, s):
    grain, held, rolling = s["cue"], s["on_s"], s["in_s"]
    if kind == 0:
        return f"{grain}    {held} bushels dumped    {rolling} bushels bought and not dumped"
    if kind == 1:
        return f"For {grain}, the bins hold {held} bushels and loads already purchased but not dumped come to {rolling} bushels."
    if kind == 2:
        return f"Board row for {grain}: dumped in the house {held} bushels; purchased and still rolling {rolling} bushels."
    if kind == 3:
        return f"{rolling} bushels still rolling    {held} bushels already dumped    {grain}"
    if kind == 4:
        return f"{grain}; {held} bushels dumped; {rolling} bushels still rolling"
    if kind == 5:
        return f"{grain} / dumped {held} bushels / still rolling {rolling} bushels"
    if kind == 6:
        return f"{grain}    {held} bushels under roof    {rolling} bushels purchased and not here"
    if kind == 7:
        return f"{held} bushels under roof | {rolling} bushels purchased and not here | {grain}"
    if kind == 8:
        return f"Grain wording {grain}. Count under roof {held}. Count purchased and not dumped {rolling}."
    return f"Next. {grain}, under roof {held} bushels, purchased and not dumped {rolling} bushels."


def render(kind, house, clerk, when, orders, stocks):
    order_block = [order_title(kind)]
    if kind == 0:
        order_block.append("Ticket    Account    Grain    Bushels    Desk mark")
    for item in orders:
        order_block.append(booking_line(kind, item))
    stock_block = [stock_title(kind)]
    if kind == 0:
        stock_block.append("Grain    Dumped here    Bought and not dumped")
    for item in stocks:
        stock_block.append(stock_line(kind, item))
    if kind in (1, 4, 7, 9):
        body = stock_block + [""] + order_block
    else:
        body = order_block + [""] + stock_block
    parts = [header(kind, house, clerk, when), ""] + body + ["", remark(kind)]
    return "\n".join(parts)


def check_row(text, orders, stocks):
    for item in orders:
        for phrase in (item["order_no"], item["customer"], item["cue"], item["status_cue"], item["qty_s"]):
            if not word_ok(text, phrase):
                raise RuntimeError("order phrase missing")
    for item in stocks:
        for phrase in (item["cue"], item["on_s"], item["in_s"]):
            if not word_ok(text, phrase):
                raise RuntimeError("stock phrase missing")


def build(bag, i):
    shape = SHAPES[i % len(SHAPES)]
    kind = i % 10
    ring = bag.shuffle(PRODUCTS)
    ring = ring[i % 6:] + ring[: i % 6]
    mapping = [ring[s] for s in range(shape["k"])]
    extra = ring[shape["k"]] if shape["extra"] else None
    blocked, amounts = set(), set()
    prefix = bag.pick(PREFIXES)
    pool = bag.shuffle(CUSTOMERS)
    cursor = 0
    customers = []
    repeat = shape["repeat"]
    for li, _line in enumerate(shape["lines"]):
        if repeat and li == repeat[1]:
            customers.append(customers[repeat[0]])
        else:
            customers.append(pool[cursor])
            cursor += 1
    seen = {}
    display_orders = []
    facts_orders = []
    demand = {p: 0 for p in mapping}
    small = i % 10 == 3
    for li, (slot, status) in enumerate(shape["lines"]):
        product = mapping[slot]
        serial = draw_free(bag, 20000, 89999, blocked, amounts, False)
        blocked.add(str(serial))
        lo, hi = (40, 900) if small or li % 2 == 0 else (1100, 9400)
        qty = draw_free(bag, lo, hi, blocked, amounts, False)
        amounts.add(str(qty))
        if status == "confirmed":
            demand[product] += qty
        cue = choose_cue(bag, product, seen)
        display_orders.append({
            "order_no": f"{prefix}-{serial}",
            "customer": customers[li],
            "cue": cue,
            "qty_s": fmt(qty),
            "status_cue": bag.pick(STATUS_CUES[status]),
        })
        facts_orders.append({
            "order_no": display_orders[-1]["order_no"],
            "customer": customers[li],
            "product": product,
            "quantity": qty,
            "status": status,
        })
    inv_products = list(mapping)
    if extra:
        inv_products.append(extra)
        demand[extra] = 0
    display_stocks = []
    facts_stocks = []
    for pi, product in enumerate(inv_products):
        on_hand, inbound = draw_pair(bag, shape["modes"][pi], demand[product], blocked, amounts)
        display_stocks.append({
            "cue": choose_cue(bag, product, seen),
            "on_s": fmt(on_hand),
            "in_s": fmt(inbound),
        })
        facts_stocks.append({"product": product, "on_hand": on_hand, "inbound": inbound})
    house = HOUSES[kind]
    clerk = bag.pick(CLERKS)
    when = f"the {bag.pick(DAYS)} of {bag.pick(MONTHS)}"
    text = render(kind, house, clerk, when, display_orders, display_stocks)
    check_row(text, display_orders, display_stocks)
    return {
        "id": f"v-t140-{i:02d}",
        "sample_no": 140,
        "input": text,
        "facts": {"orders": facts_orders, "inventory": facts_stocks},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    bag = Bag(args.seed)
    rows = [build(bag, i) for i in range(args.per_task)]
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
