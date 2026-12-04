import argparse
import hashlib
import json

SAMPLE_NO = 918

BARS = ["The Gull & Anchor", "Lantern Room", "Copperfield Taproom", "Harbor Light Lounge",
        "Pine Street Tavern", "Southgate Social", "Juniper Room", "Mill Pond Grill",
        "Kestrel Bar", "Alder Court Pub"]

LIQUOR = ["Harbor Gold Rum 750ml", "Old Pier Gin 1L", "Copper Kettle Bourbon 750ml",
          "Blue Heron Vodka 1L", "Juniper Hill Gin 750ml", "Red Cedar Rye Whiskey 750ml",
          "Salt Marsh Blanco Tequila 750ml", "Foxglove Dry Vermouth 750ml",
          "Iron Bridge Triple Sec 1L", "Maple Ridge Amaretto 750ml", "Silver Birch Scotch 750ml",
          "Larkspur Aperitivo 1L", "Driftwood Spiced Rum 1L", "Stone Mill Brandy 750ml",
          "Tidewater Vodka 1L", "North Fork Reposado Tequila 750ml",
          "Lantern Coffee Liqueur 750ml", "Quarry Hill Mezcal 750ml",
          "Wren Cove Dark Rum 750ml", "Cinder Peak Bourbon 1L"]
MIXER = ["Lime Juice 1L", "Lemon Juice 1L", "Simple Syrup 1L", "Club Soda 1L",
         "Tonic Water 200ml", "Ginger Beer 12oz", "Angostura Bitters 4oz",
         "Orange Bitters 5oz", "Maraschino Cherries 16oz", "Cocktail Olives 32oz",
         "Cranberry Juice 1L", "Grenadine 750ml", "Sour Mix 1L", "Lakeside Lager 12oz",
         "Pine Street IPA 12oz"]
BULK = ["Cocktail Napkins", "Cocktail Straws", "Stir Sticks", "Cocktail Picks",
        "Bar Coasters", "Paper Lids"]
SINGLE = ["Bar Towels", "Ice Scoop", "Jigger 2oz", "Muddler", "Bottle Pourers",
          "Shaker Tin", "Channel Knife", "Citrus Peeler", "Wine Key"]
POOLS = {"liquor": LIQUOR, "mixer": MIXER, "bulk": BULK, "single": SINGLE}
LOCS = {"liquor": ["back bar", "speed rail", "under bar", "liquor cage"],
        "mixer": ["walk-in cooler", "under bar", "back bar"],
        "bulk": ["dry storage", "rear cage"],
        "single": ["under bar", "dry storage"]}
CATS = {"liquor": "Spirits", "mixer": "Mixers", "bulk": "Paper goods", "single": "Smallwares"}

CUES = {"vendor": ["Vendor", "Distributor", "Supplier"],
        "storeroom": ["Storeroom", "Requisition", "House stock"],
        "discontinued": ["Discontinued", "No longer available", "Do not reorder"]}

LAB = {
    "item": ["Item", "Product", "Description"],
    "oh": ["On hand", "OH", "Qty on hand", "Count", "In stock"],
    "oo": ["On order", "Incoming", "Open PO qty", "OO", "Already ordered"],
    "par": ["Par", "Par level", "PAR", "Target stock"],
    "pack": ["Pack size", "Case of", "Units/cs", "Pack"],
    "price": ["Case price", "Price/cs", "Cost per case", "Case cost"],
    "src": ["Source", "Supply from", "Obtained from"],
}

INTROS = [
    "Closing count is done. What do we need to buy or pull for the weekend? Whole cases, with the cost please.",
    "Here is the count from tonight. Work out what we need for the next few shifts, in whole cases, and what it costs.",
    "Count sheet below. Please figure out what to get for the bar and what it will cost.",
]
OUTROS = [
    "Tell me what to buy or pull, in whole cases, and what it costs.",
    "Please work out the quantities and the cost for the weekend.",
]
FOOTERS = ["Counted at close; back bar and walk-in included.",
           "Count done by the closing shift.",
           "Partial bottles were rounded to whole units."]


class Rng:
    def __init__(self, seed, n, salt):
        self.seed = seed
        self.n = n
        self.salt = salt
        self.k = 0

    def u(self):
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.salt}-{self.k}".encode()).digest()
        self.k += 1
        return int.from_bytes(h[:8], "big")

    def i(self, a, b):
        return a + self.u() % (b - a + 1)

    def c(self, seq):
        return seq[self.u() % len(seq)]

    def chance(self, p):
        return self.u() % 1000 < int(p * 1000)

    def shuffle(self, seq):
        seq = list(seq)
        for j in range(len(seq) - 1, 0, -1):
            m = self.u() % (j + 1)
            seq[j], seq[m] = seq[m], seq[j]
        return seq


def cap(s):
    return s[:1].upper() + s[1:]


def params(r, kind):
    if kind == "liquor":
        pack = r.c([6, 6, 12, 12, 1])
        par = r.i(6, 24)
        unit = r.i(36, 220) / 4.0
        price = round(unit * pack, 2)
        g = 1
    elif kind == "mixer":
        pack = r.c([12, 24, 6, 12])
        par = r.i(12, 48)
        unit = r.i(20, 140) / 20.0
        price = round(unit * pack, 2)
        g = 1
    elif kind == "bulk":
        pack = r.c([250, 500, 1000])
        par = 250 * r.i(6, 24)
        price = r.i(48, 380) / 4.0
        g = 50
    else:
        pack = 1
        par = r.i(4, 24)
        price = r.i(10, 152) / 4.0
        g = 1
    return pack, par, price, g


def quantities(r, par, pack, g):
    pu = par // g
    sc = r.c(["short", "short", "short", "part", "part", "covered", "exact", "over",
              "zero", "multiple", "multiple"])
    oh = oo = 0
    if sc == "multiple":
        need = r.i(1, 2) * pack
        if need <= par:
            return par - need, 0
        sc = "short"
    if sc == "short":
        oh = r.i(0, max(0, pu * 6 // 10)) * g
        oo = 0
    elif sc == "part":
        oh = r.i(0, pu // 3) * g
        oo = r.i(1, max(1, pu // 3)) * g
    elif sc == "covered":
        oo_u = r.i(1, max(1, pu // 2))
        oh = (pu - oo_u + r.i(0, 2)) * g
        oo = oo_u * g
    elif sc == "exact":
        oh_u = r.i(0, pu)
        oh = oh_u * g
        oo = (pu - oh_u) * g
    elif sc == "over":
        oh = (pu + r.i(1, max(2, pu // 3))) * g
        oo = 0
    return oh, oo


def build(seed, n, salt):
    r = Rng(seed, n, salt)
    layout = (n + seed) % 3
    comma = r.chance(0.5)
    pstyle = r.i(0, 1)
    k = r.i(3, 8) if layout != 2 else r.i(3, 6)
    bar = r.c(BARS)
    lab = {key: r.c(v) for key, v in LAB.items()}

    def fi(v):
        return f"{v:,}" if (comma and v >= 1000) else str(v)

    def fp(p, dollar=None):
        s = f"{p:,.2f}" if (comma and p >= 1000) else f"{p:.2f}"
        d = (pstyle == 0) if dollar is None else dollar
        return ("$" + s) if d else s

    kinds = []
    for _ in range(k):
        v = r.i(0, 99)
        kinds.append("liquor" if v < 45 else "mixer" if v < 65 else "bulk" if v < 80 else "single")
    if "bulk" not in kinds and r.chance(0.6):
        kinds[r.i(0, k - 1)] = "bulk"

    sources = []
    for _ in range(k):
        v = r.i(0, 99)
        sources.append("vendor" if v < 55 else "storeroom" if v < 85 else "discontinued")
    if (n + seed) % 2 == 0 and "discontinued" not in sources:
        sources[k - 1] = "discontinued"
    if "vendor" not in sources:
        sources[0] = "vendor"
    if "storeroom" not in sources and k >= 4:
        sources[1] = "storeroom"

    used = set()
    lines = []
    for idx in range(k):
        kind = kinds[idx]
        pool = [x for x in POOLS[kind] if x not in used]
        if not pool:
            for kk in ("liquor", "mixer", "single", "bulk"):
                pool = [x for x in POOLS[kk] if x not in used]
                if pool:
                    kind = kk
                    break
        item = r.c(pool)
        used.add(item)
        pack, par, price, g = params(r, kind)
        oh, oo = quantities(r, par, pack, g)
        src = sources[idx]
        lines.append({"item": item, "source": src, "on_hand": oh, "on_order": oo,
                      "par": par, "pack_size": pack, "case_price": round(price, 2),
                      "cue": r.c(CUES[src]), "loc": r.c(LOCS[kind]), "cat": CATS[kind]})

    if layout == 0:
        text = layout_table(r, lines, lab, bar, fi, fp, pstyle)
    elif layout == 1:
        text = layout_prose(r, lines, bar, fi, fp, n % 2 == 0)
    else:
        text = layout_packet(r, lines, lab, bar, fi, fp)

    facts_lines = []
    for L in lines:
        facts_lines.append({"item": L["item"], "source": L["source"], "on_hand": L["on_hand"],
                            "on_order": L["on_order"], "par": L["par"],
                            "pack_size": L["pack_size"], "case_price": L["case_price"]})
    return text, {"lines": facts_lines}


def layout_table(r, lines, lab, bar, fi, fp, pstyle):
    pk = r.i(0, 2)

    def packcell(L):
        p = fi(L["pack_size"])
        if pk == 0:
            return f"{p}/cs"
        if pk == 1:
            return p
        return f"case of {p}"

    pricehead = lab["price"] + (" ($)" if pstyle == 1 else "")
    cols = [
        ("item", lab["item"], lambda L: L["item"]),
        ("oh", lab["oh"], lambda L: fi(L["on_hand"])),
        ("oo", lab["oo"], lambda L: fi(L["on_order"])),
        ("par", lab["par"], lambda L: fi(L["par"])),
        ("pack", lab["pack"], packcell),
        ("price", pricehead, lambda L: fp(L["case_price"])),
        ("src", lab["src"], lambda L: L["cue"]),
    ]
    if r.chance(0.7):
        cols.append(("loc", "Location", lambda L: L["loc"]))
    if r.chance(0.5):
        cols.append(("cat", "Category", lambda L: L["cat"]))
    cols = r.shuffle(cols)
    if r.chance(0.7):
        cols = [c for c in cols if c[0] == "item"] + [c for c in cols if c[0] != "item"]
    tab = r.chance(0.3)
    sep = "\t" if tab else " | "
    out = []
    out.append(r.c([f"{bar} - bar count sheet", f"BAR PAR SHEET / {bar}", f"Closing count, {bar}"]))
    out.append(r.c(INTROS))
    out.append("")
    out.append(sep.join(c[1] for c in cols))
    if not tab:
        out.append("-" * 20)
    for L in lines:
        out.append(sep.join(c[2](L) for c in cols))
    out.append("")
    out.append(r.c(FOOTERS))
    return "\n".join(out)


def layout_prose(r, lines, bar, fi, fp, item_first):
    paras = []
    for idx, L in enumerate(lines):
        item, loc = L["item"], L["loc"]
        oh, oo, par = fi(L["on_hand"]), fi(L["on_order"]), fi(L["par"])
        pack, price, cue = fi(L["pack_size"]), fp(L["case_price"], True), L["cue"]
        if idx == 0 and item_first:
            leads = [f"{item} ({loc}): ", f"{item} - {loc}. "]
        else:
            leads = [f"{item} ({loc}): ", f"{item} - {loc}. ", f"For {item} ({loc}), ",
                     f"Over at the {loc}, {item}: "]
        lead = r.c(leads)
        c_oh = r.c([f"we counted {oh} on hand", f"{oh} in stock after the count",
                    f"qty on hand is {oh}", f"the shelf holds {oh}"])
        c_oo = r.c([f"{oo} on order", f"{oo} already incoming on the open PO",
                    f"the open order covers {oo}", f"{oo} units still on order"])
        c_par = r.c([f"par is {par}", f"we want to carry {par} (par level)",
                     f"par level {par}", f"the target par is {par}"])
        c_pack = r.c([f"it comes {pack}/cs", f"case of {pack}", f"packed {pack} per case",
                      f"pack size {pack}"])
        c_price = r.c([f"a case runs {price}", f"case price {price}", f"{price} per case",
                       f"cost per case {price}"])
        c_src = r.c([f"Source: {cue}", f"Supply route: {cue}", f"Obtained from: {cue}",
                     f"Marked {cue} on the sheet"])
        part1 = ", ".join(r.shuffle([c_oh, c_oo, c_par]))
        part2 = c_pack + r.c([" and ", ", "]) + c_price
        paras.append(f"{lead}{part1}. {cap(part2)}. {cap(c_src)}.")
    out = []
    if not item_first:
        out.append(r.c([f"Notes for {bar}, closing count:", f"{bar} - end of shift count notes."]))
        out.append("")
    out.append("\n\n".join(paras))
    out.append("")
    out.append(r.c(OUTROS))
    return "\n".join(out)


def layout_packet(r, lines, lab, bar, fi, fp):
    s1, s2, s3 = r.i(0, 2), r.i(0, 1), r.i(0, 1)
    d1 = [f"COUNT SHEET - {bar}"]
    for L in lines:
        item, loc = L["item"], L["loc"]
        oh, par = fi(L["on_hand"]), fi(L["par"])
        if s1 == 0:
            d1.append(f"{item} ({loc}): {lab['oh']} {oh}, {lab['par']} {par}")
        elif s1 == 1:
            d1.append(f"- {item} | {loc} | {lab['oh']}: {oh} | {lab['par']}: {par}")
        else:
            d1.append(f"{cap(loc)}: {item}, {lab['oh']} {oh} (par {par})")
    d2 = ["OPEN PO LOG - units not yet received"]
    for L in lines:
        item, oo = L["item"], fi(L["on_order"])
        if s2 == 0:
            d2.append(f"{item}: {lab['oo']} {oo}")
        else:
            d2.append(f"PO line: {item}, qty {oo} incoming")
    d3 = ["PRICE LIST AND SOURCING"]
    for L in lines:
        item, cue = L["item"], L["cue"]
        pack, price = fi(L["pack_size"]), fp(L["case_price"])
        if s3 == 0:
            d3.append(f"{item} | {cue} | {pack}/cs | {price}")
        else:
            d3.append(f"{item}: {cue}; {lab['pack']} {pack}; {lab['price']} {price}")
    docs = r.shuffle(["\n".join(d1), "\n".join(d2), "\n".join(d3)])
    memo = r.c(["Memo from the closing bartender: the three sheets below go together. "
                "Please work out what we need for the weekend, in whole cases, with the cost.",
                "Attached: this week's count, the open PO log and the price list. "
                "What do we need to buy or pull, and what does it cost?"])
    return memo + "\n\n---\n\n" + "\n\n---\n\n".join(docs)


def norm(s):
    return " ".join(s.lower().split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        salt = 0
        while True:
            text, facts = build(a.seed, n, salt)
            key = norm(text)
            if key not in seen:
                seen.add(key)
                break
            salt += 1
        row = {"id": f"d-s{a.seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO,
               "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
