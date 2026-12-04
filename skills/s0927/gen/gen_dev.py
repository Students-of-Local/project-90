import argparse
import hashlib
import json
import datetime


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.i = 0

    def r(self, k):
        self.i += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.i}".encode()).digest()
        return int.from_bytes(d[:8], 'big') % k

    def pick(self, lst):
        return lst[self.r(len(lst))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.r(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


SUPPLIES = [
    ("Trash Liner 33 gal", [100, 150, 250], 24, 62),
    ("Trash Liner 55 gal", [50, 100, 150], 28, 70),
    ("Trash Liner 13 gal", [200, 500], 18, 55),
    ("Wet Mop Head", [1, 6, 12], 4, 24),
    ("Dust Mop Head 36 in", [1, 6], 8, 30),
    ("Paper Towel Roll", [6, 12, 30], 22, 58),
    ("Toilet Tissue 2-ply", [24, 48, 96], 26, 72),
    ("Hand Soap Refill 800 mL", [6, 12], 34, 80),
    ("Glass Cleaner 32 oz", [1, 6, 12], 3, 42),
    ("Neutral Floor Cleaner 1 gal", [1, 4], 9, 48),
    ("Disinfectant Spray 19 oz", [6, 12], 24, 68),
    ("Nitrile Gloves Large", [100, 200], 9, 36),
    ("Urinal Screen", [10, 12], 14, 40),
    ("Sponge Scrub Pad", [10, 20], 6, 22),
    ("Bowl Cleaner 24 oz", [12], 20, 46),
    ("Microfiber Cloth", [12, 24], 10, 34),
    ("Floor Finish 5 gal", [1, 2], 38, 120),
    ("Odor Neutralizer 1 gal", [1, 4], 12, 60),
    ("Air Freshener Refill", [6, 12], 18, 50),
    ("Paper Seat Cover", [250, 500], 8, 24),
]

EQUIP = [
    ("Wet Floor Sign", [1], 9, 24, 2, 10),
    ("Caution Cone 28 in", [1, 4], 8, 22, 2, 8),
    ("Backpack Vacuum", [1], 260, 520, 1, 3),
    ("Mop Bucket Combo", [1], 65, 190, 1, 4),
    ("Floor Machine 17 in", [1], 890, 1650, 1, 2),
    ("Janitor Cart", [1], 110, 320, 1, 4),
    ("Lobby Dust Pan", [1, 2], 6, 19, 2, 8),
    ("Wet Dry Vacuum 12 gal", [1], 95, 260, 1, 3),
    ("Flat Mop Frame", [1], 12, 34, 2, 8),
    ("Window Squeegee 18 in", [1, 2], 9, 26, 2, 6),
    ("Extension Pole", [1], 15, 42, 2, 6),
    ("Spray Bottle 32 oz", [1, 6], 1, 4, 6, 24),
]

PREFIX = ["Eastgate", "Larkfield", "Ridgemont", "Harbor View", "Cedar Hollow", "Northbrook",
          "Maple Grove", "Stonebridge", "Willow Creek", "Fairmount", "Summit Park", "Oakdale",
          "Brightwater", "Kingsley"]
SUFFIX = ["Middle School", "Elementary School", "High School", "Community Center", "Public Library",
          "Municipal Building", "Medical Office", "Recreation Center", "Administration Building",
          "Senior Center"]
WHO = ["R. Tillman", "A. Moreno", "D. Kessler", "L. Abara", "P. Nowak", "S. Whitfield",
       "T. Barrow", "N. Castellan"]

LABELS = {
    'on_hand': ["On hand", "Qty on hand", "OH", "Counted"],
    'on_order': ["On order", "PO qty", "Open PO", "Ordered"],
    'par_level': ["Par", "Par level", "Target par"],
    'pack_size': ["Pack size", "Units/pack", "Pk qty", "Each per pack"],
    'pack_price': ["Pack price", "Price/pack", "Cost per pack", "Price per pack"],
}

LIMIT_TEXT = [
    "Purchasing rule: any single requisition line above {L} must be approved by the supervisor before it is ordered.",
    "The supervisor's approval limit is {L} per line.",
    "Line ceiling for the custodial budget is {L}; a line costing more than that cap waits for supervisor sign-off, and a line at or under it can be ordered directly.",
    "Maximum per line without supervisor approval: {L}.",
]


def ok(c):
    return c > 0 and (c % 10 != 0 or c % 100 == 0)


def num(n, comma):
    return f"{n:,}" if comma else str(n)


def money(c, comma):
    d, cc = divmod(c, 100)
    s = f"{d:,}" if comma else str(d)
    if cc != 0:
        s += f".{cc:02d}"
    return s


def fval(c):
    return c // 100 if c % 100 == 0 else round(c / 100, 2)


def build_item(r, name, kind, sizes, lo, hi, parr, force_need):
    size = r.pick(sizes)
    dollars = lo + r.r(hi - lo + 1)
    if r.r(10) < 3:
        cents = dollars * 100
    else:
        cents = dollars * 100 + 1 + r.r(99)
        if cents % 10 == 0:
            cents += 1
    if kind == 'equipment':
        par = parr[0] + r.r(parr[1] - parr[0] + 1)
    elif size == 1:
        par = 3 + r.r(18)
    else:
        par = size * (1 + r.r(4))
        if size > 1 and r.r(3) == 0:
            par += r.r(size)
    x = r.r(100)
    if force_need or x < 55:
        sc = 0
    elif x < 70:
        sc = 1
    elif x < 82:
        sc = 2
    else:
        sc = 3
    if sc == 0:
        oh = r.r(par * 6 // 10 + 1)
        oo = 0 if r.r(3) else r.r(par // 4 + 1)
        if oh >= par:
            oh = par - 1
        if oh + oo >= par:
            oo = 0
    elif sc == 1:
        oh = r.r(par)
        oo = max(1, par - oh) + r.r(2) * 0
    elif sc == 2:
        oh, oo = par, 0
    else:
        oh = par + 1 + r.r(max(2, par // 2))
        oo = r.r(2) * r.r(size + 1)
    return {"item": name, "kind": kind, "on_hand": oh, "on_order": oo, "par_level": par,
            "pack_size": size, "cents": cents}


def cost_of(it):
    need = max(0, it["par_level"] - it["on_hand"] - it["on_order"])
    packs = -(-need // it["pack_size"])
    return packs * it["cents"], packs


def kw(it):
    return "consumable" if it["kind"] == "supply" else "equipment"


def render_table(r, d):
    comma, sign = d['comma'], d['sign']
    site, items, L = d['site'], d['items'], d['limit']
    keys = r.shuffle(['on_hand', 'on_order', 'par_level', 'pack_size', 'pack_price'])
    lab = {k: r.pick(LABELS[k]) for k in keys}
    type_lab = r.pick(["Type", "Class", "Category"])
    type_end = r.r(2) == 1
    head = ["Bin", "Item"] + ([] if type_end else [type_lab]) + [lab[k] for k in keys] + ([type_lab] if type_end else [])
    lines = []
    if d['sitefirst']:
        lines.append(f"{site} - custodial stockroom count sheet")
        lines.append(f"Counted {d['date']} by {d['who']}.")
    else:
        lines.append(f"STOCKROOM COUNT SHEET - closet inventory at {site}, counted {d['date']} by {d['who']}")
    lim = LIMIT_TEXT[d['limtext']].format(L="$" + money(L, comma))
    if d['limfirst']:
        lines.append(lim)
    lines.append("")
    lines.append(" | ".join(head))
    for i, it in enumerate(items):
        cells = [f"{r.pick(['A', 'B', 'C', 'S'])}-{1 + r.r(40)}", it['item']]
        t = kw(it)
        if not type_end:
            cells.append(t)
        for k in keys:
            if k == 'pack_price':
                cells.append(("$" if sign else "") + money(it['cents'], comma))
            else:
                cells.append(num(it[k], comma))
        if type_end:
            cells.append(t)
        lines.append(" | ".join(cells))
    if not d['limfirst']:
        lines.append("")
        lines.append(lim)
    return "\n".join(lines)


def prose_item(r, it, comma, tpl):
    p = "$" + money(it['cents'], comma)
    a = dict(item=it['item'], kw=kw(it), oh=num(it['on_hand'], comma), oo=num(it['on_order'], comma),
             par=num(it['par_level'], comma), ps=num(it['pack_size'], comma), p=p)
    if tpl == 0:
        s = "{item} ({kw}) - {oh} on hand, {oo} on order, par {par}; packs of {ps} at {p} per pack."
    elif tpl == 1:
        s = "For {item}, a {kw} line, we counted {oh} in the closet and {oo} are already on order. The par level is {par}, and the vendor sells it in packs of {ps} for {p} per pack."
    else:
        s = "The closet has {oh} of {item} ({kw}); open orders cover {oo} more, and we keep {par} as the par level. Pack size is {ps}, pack price {p}."
    return s.format(**a)


def render_prose(r, d):
    comma = d['comma']
    site, items, L = d['site'], d['items'], d['limit']
    if d['sitefirst']:
        intro = f"{site} stockroom count, done {d['date']} by {d['who']}. Here is what is on the shelves and what is already coming."
    else:
        intro = f"This is the count for the custodial closet at {site}, done on {d['date']} by {d['who']}. Here is what is on the shelves and what is already coming."
    lim = LIMIT_TEXT[d['limtext']].format(L="$" + money(L, comma))
    tpls = [r.r(3) for _ in items]
    sents = [prose_item(r, it, comma, t) for it, t in zip(items, tpls)]
    sep = "\n" if r.r(2) else " "
    parts = [intro]
    if d['limfirst']:
        parts.append(lim)
    parts.append(sep.join(sents))
    if not d['limfirst']:
        parts.append(lim)
    return "\n\n".join(parts)


def render_packet(r, d):
    comma = d['comma']
    site, items, L = d['site'], d['items'], d['limit']
    lim = LIMIT_TEXT[d['limtext']].format(L="$" + money(L, comma))
    if d['sitefirst']:
        memo = f"{site} Facilities Department\nMEMO to Purchasing from {d['who']}, head custodian, dated {d['date']}\nSubject: supply and equipment requisition\n{lim}"
    else:
        memo = f"MEMO\nTo: Purchasing\nFrom: {d['who']}, head custodian\nDate: {d['date']}\nRe: supply and equipment requisition for {site}\n{lim}"
    oh_l = r.pick(["on hand", "counted", "OH"])
    oo_l = r.pick(["on order", "PO", "open order"])
    par_l = r.pick(["par", "par level"])
    cl = ["STOCKROOM COUNT"]
    for it in items:
        cl.append(f"{it['item']} | {kw(it)} | {oh_l} {num(it['on_hand'], comma)} | {oo_l} {num(it['on_order'], comma)} | {par_l} {num(it['par_level'], comma)}")
    count = "\n".join(cl)
    pw = r.pick(["pack of", "sold in packs of", "case of"])
    pl = ["VENDOR PRICE LIST"]
    for it in r.shuffle(items):
        pl.append(f"{it['item']}: {pw} {num(it['pack_size'], comma)}, ${money(it['cents'], comma)} per pack")
    price = "\n".join(pl)
    if d['sitefirst']:
        docs = [memo] + r.shuffle([count, price])
    else:
        docs = r.shuffle([memo, count, price])
    return "\n\n----\n\n".join(docs)


def gen(seed, n):
    r = R(seed, n)
    d = {}
    d['comma'] = r.r(2) == 1
    d['sign'] = r.r(2) == 1
    d['sitefirst'] = r.r(2) == 0
    d['limfirst'] = r.r(2) == 0
    d['limtext'] = r.r(len(LIMIT_TEXT))
    d['site'] = r.pick(PREFIX) + " " + r.pick(SUFFIX)
    d['who'] = r.pick(WHO)
    d['date'] = (datetime.date(2024, 1, 1) + datetime.timedelta(days=r.r(600))).isoformat()
    k = 4 + r.r(6)
    ns = 1 + r.r(k - 1)
    ne = k - ns
    sup = r.shuffle(SUPPLIES)[:ns]
    eq = r.shuffle(EQUIP)[:ne]
    sitems = [build_item(r, name, 'supply', sizes, lo, hi, None, i == 0)
              for i, (name, sizes, lo, hi) in enumerate(sup)]
    eitems = [build_item(r, name, 'equipment', sizes, lo, hi, (pl, ph), False)
              for (name, sizes, lo, hi, pl, ph) in eq]
    items = sitems + eitems
    if r.r(2):
        items = r.shuffle(items)
    mode = r.r(4)
    limit = None
    cands = []
    for it in items:
        c, p = cost_of(it)
        if p > 0:
            cands.append(c)
    cands = [c for c in cands if ok(c)]
    if cands and mode in (0, 1):
        limit = r.pick(cands)
    elif cands and mode == 2:
        c = r.pick(cands)
        if ok(c - 1):
            limit = c - 1
    if limit is None:
        limit = r.pick([75, 100, 120, 150, 200, 250, 300, 500, 750, 1000, 1500]) * 100
    d['items'] = items
    d['limit'] = limit
    layout = (n + seed) % 3
    if layout == 0:
        text = render_table(r, d)
    elif layout == 1:
        text = render_prose(r, d)
    else:
        text = render_packet(r, d)
    facts = {
        "site": d['site'],
        "approval_limit": fval(limit),
        "items": [{"item": it['item'], "kind": it['kind'], "on_hand": it['on_hand'],
                   "on_order": it['on_order'], "par_level": it['par_level'],
                   "pack_size": it['pack_size'], "pack_price": fval(it['cents'])} for it in items],
    }
    return {"id": f"d-s{seed}-t927-{n:02d}", "sample_no": 927, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(gen(a.seed, n)))


if __name__ == "__main__":
    main()
