import argparse
import hashlib
import json


class Rng:
    def __init__(self, key):
        self.key = key
        self.i = 0

    def next(self, m):
        self.i += 1
        h = hashlib.sha256(f"{self.key}-{self.i}".encode()).hexdigest()
        return int(h, 16) % m

    def pick(self, seq):
        return seq[self.next(len(seq))]

    def rint(self, a, b):
        return a + self.next(b - a + 1)

    def shuffle(self, seq):
        seq = list(seq)
        for i in range(len(seq) - 1, 0, -1):
            j = self.next(i + 1)
            seq[i], seq[j] = seq[j], seq[i]
        return seq


# name, cat, packs, rop_lo, rop_hi, add_lo, add_hi, price_lo, price_hi (cents per case)
CATALOG = [
    ("Glass cleaner, 1 gal", "supply", [4], 3, 8, 8, 20, 2400, 4200),
    ("Disinfectant wipes, 75 ct", "supply", [6, 12], 4, 10, 16, 40, 2200, 4800),
    ("Paper towel rolls", "supply", [12, 30], 20, 50, 60, 140, 2800, 5200),
    ("Toilet tissue, 2-ply", "supply", [48, 80], 24, 60, 100, 260, 3600, 6400),
    ("Trash liners, 33 gal", "supply", [100, 250], 150, 400, 500, 1700, 2400, 5200),
    ("Trash liners, 55 gal", "supply", [100, 150], 100, 300, 400, 1200, 3200, 6800),
    ("Hand soap refill, 1 L", "supply", [6, 12], 6, 12, 24, 48, 2800, 5400),
    ("Floor finish, 5 gal", "supply", [1], 1, 2, 3, 5, 6500, 12500),
    ("Neutral floor cleaner, 1 gal", "supply", [4], 4, 8, 12, 24, 2600, 4400),
    ("Bowl cleaner, 32 oz", "supply", [12], 6, 12, 24, 48, 2600, 4200),
    ("Wet mop heads", "supply", [6, 12], 4, 10, 18, 36, 3200, 6200),
    ("Microfiber cloths", "supply", [12, 24], 12, 30, 60, 120, 1800, 3600),
    ("Scouring pads", "supply", [10, 20], 10, 20, 40, 80, 900, 2200),
    ("Nitrile gloves, large", "supply", [10], 20, 50, 80, 160, 1400, 2600),
    ("Urinal screens", "supply", [12], 6, 12, 24, 48, 2000, 3800),
    ("Air freshener refills", "supply", [6], 6, 12, 24, 36, 2400, 4200),
    ("Heavy duty sponges", "supply", [20, 24], 10, 30, 60, 100, 1400, 2800),
    ("Multifold hand towels", "supply", [16], 8, 20, 40, 80, 3000, 5000),
    ("Vacuum bags, upright", "supply", [10], 10, 20, 30, 60, 1600, 3200),
    ("Degreaser, 1 qt", "supply", [12], 6, 12, 24, 36, 3400, 5600),
    ("Bleach, 1 gal", "supply", [6], 6, 12, 18, 36, 1800, 3000),
    ("Dust mop pads, 24 in", "supply", [6, 12], 4, 8, 16, 30, 2400, 4800),
    ("Stainless steel polish, 15 oz", "supply", [12], 6, 12, 24, 36, 3000, 4800),
    ("Carpet spot remover, 22 oz", "supply", [12], 6, 12, 24, 36, 3200, 5200),
    ("Ice melt, 50 lb", "supply", [1], 2, 4, 8, 12, 1100, 2200),
    ("Odor neutralizer, 1 gal", "supply", [4], 3, 6, 8, 16, 3400, 5400),
    ("Wet/dry vacuum", "equipment", [1], 1, 1, 1, 2, 9900, 34900),
    ("Upright vacuum", "equipment", [1], 1, 1, 1, 2, 14900, 32900),
    ("Backpack vacuum", "equipment", [1], 1, 1, 1, 2, 22900, 44900),
    ("Floor buffer, 17 in", "equipment", [1], 1, 1, 1, 1, 89900, 189900),
    ("Janitor cart", "equipment", [1], 1, 2, 1, 2, 12900, 29900),
    ("Mop bucket with wringer", "equipment", [1], 1, 2, 1, 3, 6900, 13900),
    ("Wet floor signs", "equipment", [2, 4], 2, 4, 2, 4, 3200, 6400),
    ("Dust pan and broom set", "equipment", [1], 2, 3, 2, 4, 1500, 3200),
    ("Telescoping duster", "equipment", [1], 1, 2, 1, 3, 1800, 3600),
    ("Window squeegee, 18 in", "equipment", [1], 2, 3, 1, 3, 1400, 2800),
    ("Extension pole, 12 ft", "equipment", [1], 1, 2, 1, 2, 2400, 4800),
    ("Trash can, 32 gal", "equipment", [1], 2, 4, 2, 4, 2400, 4800),
]

PREFIX = ["Larkfield", "Westbrook", "Cedar Hollow", "Mapleton", "Ridgeway", "Fairhaven",
          "Stonebridge", "Oakhurst", "Pinewood", "Brookside", "Harlow", "Elmstead",
          "Kingsmere", "Dunmore", "Alderwood"]
KIND = ["Public Library", "Community Center", "Elementary School", "Recreation Center",
        "Municipal Building", "Senior Center", "Health Clinic", "Annex", "Middle School",
        "Courthouse", "Fire Station", "Arts Center"]
COUNTERS = ["M. Okafor", "D. Lindqvist", "R. Patel", "S. Moreno", "T. Nakamura", "J. Abara",
            "L. Brandt", "K. Osei"]
VENDORS = ["Brightline Supply Co.", "Northgate Janitorial Wholesale", "Pinecrest Sanitary Supply",
           "Harbor and Vale Distributors", "Summit Facility Products"]

LABS = {
    "name": ["Item", "Description", "Item description", "Product"],
    "cat": ["Type", "Class", "Category", "Kind"],
    "oh": ["On hand", "Count", "In stock", "Qty on hand", "OH"],
    "rop": ["Reorder point", "Reorder at", "Min", "ROP", "Reorder pt"],
    "par": ["Par", "Par level", "Restock to", "Target level"],
    "pack": ["Pack size", "Units/case", "Case qty", "Pack", "Per case"],
    "price": ["Case price", "Price/case", "Cost per case", "Case cost", "Price per case"],
    "sku": ["Item #", "SKU", "Stock no."],
    "loc": ["Shelf", "Location", "Bin"],
}


def money(c, comma, dollar, dec):
    d, r = divmod(c, 100)
    s = f"{d:,}" if comma else str(d)
    if dec or r:
        s += f".{r:02d}"
    return ("$" if dollar else "") + s


def num(x, comma):
    return f"{x:,}" if (comma and x >= 1000) else str(x)


def as_number(c):
    return c // 100 if c % 100 == 0 else c / 100


def make_items(rng, k, force_buffer, all_skip):
    sup = rng.shuffle([c for c in CATALOG if c[1] == "supply"])
    eq = rng.shuffle([c for c in CATALOG if c[1] == "equipment"])
    ne = rng.rint(0, 3)
    if force_buffer:
        ne = max(ne, 1)
        eq = [c for c in eq if c[0].startswith("Floor buffer")] + [c for c in eq if not c[0].startswith("Floor buffer")]
    chosen = eq[:ne] + sup[:k - ne]
    chosen = rng.shuffle(chosen)
    items = []
    used_sku = set()
    for (name, cat, packs, rl, rh, al, ah, pl, ph) in chosen:
        pack = rng.pick(packs)
        rop = rng.rint(rl, rh)
        par = rop + rng.rint(al, ah)
        state = rng.next(5)
        if all_skip:
            state = 3 + rng.next(2)
        if state in (0, 1):
            oh = rng.rint(0, rop - 1) if rop > 0 else 0
        elif state == 2:
            oh = rop
        else:
            oh = rng.rint(rop + 1, par + max(1, (par - rop) // 2))
        c = rng.rint(pl, ph)
        m = rng.next(3)
        if m == 0:
            c = (c // 100) * 100
        elif m == 1:
            c = c - c % 5
        if c < 100:
            c = 100
        cue = rng.pick(["consumable", "supplies"]) if cat == "supply" else rng.pick(["equipment", "durable"])
        while True:
            sku = f"{rng.pick(['JC', 'CS', 'SK'])}-{rng.rint(1000, 9999)}"
            if sku not in used_sku:
                used_sku.add(sku)
                break
        loc = f"{rng.pick(['A', 'B', 'C', 'D'])}{rng.rint(1, 6)}"
        cases = 0
        if oh <= rop:
            need = par - oh
            cases = -(-need // pack)
        items.append({"name": name, "cat": cat, "oh": oh, "rop": rop, "par": par,
                      "pack": pack, "price_c": c, "cue": cue, "sku": sku, "loc": loc,
                      "cost_c": cases * c, "cases": cases})
    return items


def choose_limit(rng, items, mode):
    ordered = [it["cost_c"] for it in items if it["cases"] > 0]
    std = [50, 75, 100, 120, 150, 200, 250, 300, 400, 500, 750, 1000, 1500]
    if not ordered:
        return rng.pick(std) * 100
    cost = rng.pick(ordered)
    if mode == 0:
        return cost
    if mode == 1:
        return cost + 100
    if mode == 3:
        return max(cost - 100, 500)
    return rng.pick(std) * 100


def approval_text(rng, L):
    t = rng.next(4)
    if t == 0:
        return f"Approval limit: {L} per requisition line; any line at or above that amount needs manager sign-off."
    if t == 1:
        return f"Requisition lines costing {L} or more must be signed off by the manager before the order goes out."
    if t == 2:
        return (f"The manager sign-off threshold is {L}: a line total that reaches this cap needs the manager's "
                f"signature, anything under it goes straight to the vendor.")
    return (f"Purchasing policy: the spending limit is {L} per line without approval; at {L} or above, "
            f"the manager must approve the line.")


def render_table(C, rng):
    cols = ["sku", "name", "cat", "oh", "rop", "par", "pack", "price", "loc"]
    d = rng.next(3)
    if d == 0:
        cols.remove("sku")
    elif d == 1:
        cols.remove("loc")
    cols = rng.shuffle(cols)
    L = C["lab"]
    sep = rng.pick([" | ", "\t"])

    def row(vals):
        line = sep.join(vals)
        return "| " + line + " |" if sep == " | " else line

    hdr = []
    for c in cols:
        h = L[c]
        if c == "price" and not C["dollar"]:
            h += " ($)"
        hdr.append(h)
    lines = [row(hdr)]
    if sep == " | ":
        lines.append("|" + "|".join("---" for _ in cols) + "|")
    for it in C["items"]:
        m = {
            "sku": it["sku"], "name": it["name"], "cat": it["cue"],
            "oh": num(it["oh"], C["comma"]), "rop": num(it["rop"], C["comma"]),
            "par": num(it["par"], C["comma"]), "pack": num(it["pack"], C["comma"]),
            "price": money(it["price_c"], C["comma"], C["dollar"], C["dec"]),
            "loc": it["loc"],
        }
        lines.append(row([m[c] for c in cols]))
    title = rng.pick(["Custodial closet stock count", "Closet inventory and reorder worksheet",
                      "Janitor closet count sheet"])
    if C["bfirst"]:
        head = f"{C['bldg']}\n{title}, closet {C['closet']}. Counted by {C['counter']}."
    else:
        head = f"{title} for {C['bldg']}, closet {C['closet']}. Counted by {C['counter']}."
    tail = f"Prices are from the {C['vendor']} catalog."
    ap = C["approval"]
    if rng.next(2) == 0:
        return head + "\n" + ap + "\n\n" + "\n".join(lines) + "\n\n" + tail
    return head + "\n\n" + "\n".join(lines) + "\n\n" + ap + " " + tail


def prose_item(C, it, rng):
    nm, cue = it["name"], it["cue"]
    oh = num(it["oh"], C["comma"])
    rop = num(it["rop"], C["comma"])
    par = num(it["par"], C["comma"])
    pack = it["pack"]
    price = money(it["price_c"], C["comma"], True, C["dec"])
    if pack == 1:
        pk, unit = "sold each (a pack of 1)", "pack"
    else:
        pk, unit = f"sold in cases of {num(pack, C['comma'])}", "case"
    t = rng.next(4)
    if t == 0:
        s = (f"{nm} is classed as {cue}: the closet holds {oh} units, the reorder point is {rop}, "
             f"par is {par}, and the vendor has it {pk} at {price} per {unit}.")
    elif t == 1:
        s = (f"The count for {nm} ({cue}) came to {oh}. We reorder at {rop} or fewer and restock up to "
             f"{par}. It is {pk}, {price} per {unit}.")
    elif t == 2:
        s = (f"On the vendor sheet {nm} is {pk} for {price} per {unit}. On our shelf it is {cue} stock "
             f"with {oh} in stock, a reorder point of {rop} and a par level of {par}.")
    else:
        s = f"{nm} [{cue}] - qty {oh}, ROP {rop}, par {par}, pack {num(pack, C['comma'])}, {price} per {unit}."
    if rng.next(3) == 0:
        s += f" It sits on shelf {it['loc']}."
    return s


def render_prose(C, rng):
    if C["bfirst"]:
        intro = (f"{C['bldg']} custodial closet count, written up for the requisition by {C['counter']} "
                 f"in closet {C['closet']}.")
    else:
        intro = (f"Here is the closet count for {C['bldg']}, taken by {C['counter']} at the end of the "
                 f"shift in closet {C['closet']}.")
    sents = [prose_item(C, it, rng) for it in C["items"]]
    paras = []
    for i in range(0, len(sents), 3):
        paras.append(" ".join(sents[i:i + 3]))
    tail = f"Prices come from the {C['vendor']} catalog."
    if rng.next(2) == 0:
        paras[0] = intro + " " + C["approval"] + " " + paras[0]
        paras.append(tail)
    else:
        paras[0] = intro + " " + paras[0]
        paras.append(C["approval"] + " " + tail)
    return "\n\n".join(paras)


def render_packet(C, rng):
    L = C["lab"]
    items = C["items"]
    t1 = rng.pick(["STOCK COUNT SHEET", "CLOSET INVENTORY COUNT", "Custodial closet count"])
    if C["bfirst"]:
        h1 = f"{C['bldg']} - {t1}"
    else:
        h1 = f"{t1} - site: {C['bldg']}"
    d1 = [h1, f"Counted by {C['counter']}, closet {C['closet']}"]
    olab = rng.pick(["qty", "count", "on hand", "OH"])
    for it in items:
        d1.append(f"{it['sku']}  {it['name']}  [{it['cue']}]  {olab} {num(it['oh'], C['comma'])}  bin {it['loc']}")
    doc1 = "\n".join(d1)

    d2 = [rng.pick(["REORDER LEVELS", "PAR CARD", "Stock level card"])]
    for it in rng.shuffle(items):
        d2.append(f"{it['name']}: {L['rop'].lower()} {num(it['rop'], C['comma'])}; "
                  f"{L['par'].lower()} {num(it['par'], C['comma'])}")
    doc2 = "\n".join(d2)

    d3 = [f"{C['vendor']} - " + rng.pick(["PRICE LIST", f"QUOTE Q-{rng.rint(100, 999)}"])]
    for it in rng.shuffle(items):
        d3.append(f"{it['name']} | {num(it['pack'], C['comma'])} per case | "
                  f"{money(it['price_c'], C['comma'], True, C['dec'])}")
    d3.append("Terms: net 30, freight prepaid.")
    doc3 = "\n".join(d3)

    doc4 = "PURCHASING NOTE\n" + C["approval"] + " Orders are placed on Fridays."
    rest = rng.shuffle([doc2, doc3, doc4])
    return "\n\n---\n\n".join([doc1] + rest)


def build_row(seed, n):
    rng = Rng(f"{seed}-{n}-927")
    layout = (n + seed) % 3
    bldg = f"{rng.pick(PREFIX)} {rng.pick(KIND)}"
    k = rng.rint(4, 9)
    force_buffer = (n % 4 == 1)
    all_skip = (seed == 1 and n == 7)
    items = make_items(rng, k, force_buffer, all_skip)
    mode = (n + seed) % 4
    limit_c = choose_limit(rng, items, mode)
    comma = rng.next(2) == 0
    dec = rng.next(2) == 0
    dollar = rng.next(2) == 0
    bfirst = ((n // 2 + seed) % 2 == 0)
    lab = {key: rng.pick(v) for key, v in LABS.items()}
    L = money(limit_c, comma, True, dec)
    C = {
        "bldg": bldg, "items": items, "comma": comma, "dec": dec, "dollar": dollar,
        "bfirst": bfirst, "lab": lab, "counter": rng.pick(COUNTERS),
        "closet": f"{rng.pick(['A', 'B', 'C', 'E'])}-{rng.rint(1, 9)}",
        "vendor": rng.pick(VENDORS), "approval": approval_text(rng, L),
    }
    if layout == 0:
        text = render_table(C, rng)
    elif layout == 1:
        text = render_prose(C, rng)
    else:
        text = render_packet(C, rng)
    facts_items = []
    for it in items:
        facts_items.append({
            "name": it["name"], "category": it["cat"], "on_hand": it["oh"],
            "reorder_point": it["rop"], "par_level": it["par"], "pack_size": it["pack"],
            "case_price": as_number(it["price_c"]),
        })
    facts = {"building": bldg, "approval_limit": as_number(limit_c), "items": facts_items}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build_row(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            text = text + f"\nRef {a.seed}-{n}"
        seen.add(" ".join(text.lower().split()))
        row = {"id": f"d-s{a.seed}-t927-{n:02d}", "sample_no": 927, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
