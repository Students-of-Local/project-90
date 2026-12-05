import argparse
import hashlib
import json
import sys

CATS = ["spares", "consumables", "lubricants", "fasteners", "safety"]
CAT_CUES = {
    "spares": ["spare", "spares", "replacement part"],
    "consumables": ["consumable", "consumables", "filter media"],
    "lubricants": ["lubricant", "oil", "grease"],
    "fasteners": ["fastener", "bolt", "nut"],
    "safety": ["safety", "ppe", "protective"],
}
COND_CUES = {
    "serviceable": ["serviceable", "in service", "usable"],
    "quarantined": ["quarantined", "quarantine", "on hold"],
    "obsolete": ["obsolete", "superseded", "discontinued"],
}
POOL = {
    "spares": ["Feed auger bearing", "Grate drive chain", "Ash conveyor sprocket", "Fuel feeder gearmotor",
               "Induced draft fan impeller", "Boiler level transmitter", "Feedwater pump mechanical seal",
               "Hydraulic ram seal kit", "Type K thermocouple", "Walking floor wiper strip",
               "Rotary airlock tip seal", "Fuel chute limit switch"],
    "consumables": ["Baghouse filter sleeve", "Cartridge filter element", "Lime sorbent bag", "Ammonia test strips",
                    "Cleaning wipes carton", "Sample vials 40 ml", "Gasket sealant tube", "Welding rod 3.2 mm",
                    "Conductivity buffer solution", "Duct tape cloth roll"],
    "lubricants": ["Gearbox ISO VG 320 fluid", "Lithium complex EP2 cartridge", "Turbine ISO VG 46 fluid",
                   "Chain lube aerosol", "Hydraulic ISO VG 68 fluid", "Compressor synthetic fluid",
                   "Bearing high-temp compound", "Anti-seize paste"],
    "fasteners": ["M16 x 80 hex cap screw", "M12 flange screw", "M20 anchor stud", "Split pin 6 mm",
                  "M16 zinc washer", "M10 socket screw", "Hose clamp 50 mm", "Cotter ring 8 mm"],
    "safety": ["Nitrile gloves size L", "Half-mask respirator cartridge", "Corded hearing plugs",
               "Arc flash face shield", "Class E hard hat", "Dust mask FFP3", "Cut-resistant sleeve",
               "Fire-retardant coverall"],
}
SPEC = {
    "spares": dict(bmax=40, mults=[1, 2, 4, 5, 6, 10], units=["each", "set", "pair"], cost=(1500, 90000)),
    "consumables": dict(bmax=300, mults=[5, 10, 12, 20, 25, 50], units=["each", "box", "carton", "bag"], cost=(200, 18000)),
    "lubricants": dict(bmax=1200, mults=[1, 20, 25, 50, 100, 200], units=["litre", "kg", "drum", "cartridge"], cost=(300, 9000)),
    "fasteners": dict(bmax=6000, mults=[50, 100, 250, 500, 1000], units=["each", "box", "pack"], cost=(15, 1200)),
    "safety": dict(bmax=400, mults=[5, 10, 12, 20, 50], units=["pair", "box", "each", "set"], cost=(100, 12000)),
}
LB = {
    "book": ("book qty", "ledger on hand"),
    "receipts": ("rcpts", "received since last count"),
    "issues": ("issues", "issued since last count"),
    "counted": ("count qty", "physical count"),
    "rop": ("ROP", "reorder point"),
    "mult": ("pack", "order multiple"),
    "lt": ("LT days", "lead time in days"),
    "open": ("open PO qty", "on order"),
    "cost": ("unit cost", "cost per unit"),
}
DEPOT_A = ["Quillon", "Harrow Fen", "Tessin", "Marlow Bank", "Ostrava Row", "Pelham", "Kestrel Gate", "Dunmore",
           "Brindle", "Aldwick", "Corran", "Veyland", "Sorrel Hill", "Wexcombe"]
DEPOT_B = ["Depot", "Store", "Yard Store", "Warehouse", "Parts Store", "Depot"]
PLANTS = ["Alder Ridge Biomass Plant", "Thornby Wood Energy Plant", "Calder Moss Biomass Station",
          "Hollin Park Power Plant", "Reedmere Biomass Plant"]
WHO = ["Marta Veldt", "Joel Parkin", "Ines Duarte", "Tomas Hale", "Priya Nandakumar", "Owen Tresco",
       "Lena Voss", "Dario Fenn", "Aiko Brandt", "Sam Okoro"]
SUPPLIERS = ["Northfield Industrial", "Kessler Supply Co", "Brightwater Parts", "Anvil and Gray", "Midland Stores Ltd"]
REQS = [
    "Please reconcile the count against the ledger, give the stock position, say whether we need to reorder and how many, what that order would cost, and whether the stock can still be issued.",
    "Reconcile it, flag any variance, and tell me the reorder decision, the order quantity and its value, and whether the item can go out on issue.",
    "What is the variance, where does the stock position stand, do we reorder, how many, and can it be issued?",
    "Work out the book balance and variance, decide on a reorder (quantity and dollar value), and confirm if the stock is fit to issue.",
    "Need the reconciled status for this line: variance, position including open orders, reorder yes or no with quantity and value, and issue status.",
]
LETTERS = "ABCDEFGHJKLMNPRSTVWXZ"


def build(seed, n):
    idx = seed * 10 + n

    def H(tag):
        return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)

    def pick(lst, tag):
        return lst[H(tag) % len(lst)]

    def ri(a, b, tag):
        return a + H(tag) % (b - a + 1)

    cat = CATS[(idx * 3 + idx // 5) % 5]
    cond = ["serviceable", "quarantined", "serviceable", "obsolete", "serviceable"][idx % 5]
    vtype = ["match", "shortage", "overage"][idx % 3]
    layout = (idx + idx // 3) % 3
    sc = ["above", "at", "below1", "below", "above1"][(idx * 2 + idx // 10) % 5]
    comma = H("comma") % 2 == 0
    abbr = H("abbr") % 2 == 0

    spec = SPEC[cat]
    S = spec["bmax"]
    b = ri(S // 2, S, "b")
    r = 0 if H("r0") % 10 < 3 else ri(1, max(1, S // 2), "r")
    tot = b + r
    i = ri(0, tot - 8, "i")
    bal = tot - i
    if vtype == "match":
        d = 0
    elif vtype == "shortage":
        d = bal if idx % 7 == 4 else ri(1, max(1, bal // 4), "d")
    else:
        d = ri(1, max(1, bal // 5), "d")
    c = bal + d if vtype == "overage" else bal - d
    m = pick(spec["mults"], "m")
    o = 0 if H("o0") % 2 == 0 else m * ri(1, 3, "o")
    sp = c + o
    if sc in ("above", "at", "above1") and sp < 4:
        sc = "below"
    if sc == "above":
        rop = sp - ri(2, max(2, sp // 3 + 1), "k")
    elif sc == "above1":
        rop = sp - 1
    elif sc == "at":
        rop = sp
    elif sc == "below1":
        rop = sp + 1
    else:
        rop = sp + ri(2, max(3, sp), "k")
    rop = max(1, rop)
    lt = ri(3, 90, "lt")
    cost = round(ri(spec["cost"][0], spec["cost"][1], "cost") / 100.0, 2)
    unit = pick(spec["units"], "unit")
    desc = pick(POOL[cat], "desc")
    used_pn = set()

    def mkpn(tag):
        while True:
            p = pick(LETTERS, tag + "a") + pick(LETTERS, tag + "b") + "-" + str(ri(1000, 9999, tag + "c"))
            if H(tag + "s") % 2:
                p += "-" + pick(LETTERS, tag + "d")
            if p not in used_pn:
                used_pn.add(p)
                return p
            tag += "x"

    pn = mkpn("pn")
    depot = pick(DEPOT_A, "dep") + " " + pick(DEPOT_B, "depb")
    plant = pick(PLANTS, "plant")
    who = pick(WHO, "who")
    first = who.split()[0]
    date = "2025-%02d-%02d" % (ri(1, 12, "mo"), ri(1, 28, "dy"))
    cls = pick(CAT_CUES[cat], "clscue")
    cnd = pick(COND_CUES[cond], "cndcue")
    req = pick(REQS, "req")
    supplier = pick(SUPPLIERS, "sup")

    def N(v):
        return f"{v:,}" if comma and v >= 1000 else str(v)

    def C(v):
        return f"{v:,.2f}" if comma and v >= 1000 else f"{v:.2f}"

    def lab(f, cap=False):
        s = LB[f][0 if abbr else 1]
        return s[0].upper() + s[1:] if cap else s

    # other items
    others = []
    for j in range(ri(2, 4, "nother")):
        oc = pick(CATS, f"oc{j}")
        sp2 = SPEC[oc]
        cands = [x for x in POOL[oc] if x != desc]
        ob = ri(sp2["bmax"] // 2, sp2["bmax"], f"ob{j}")
        orr = ri(0, sp2["bmax"] // 3, f"or{j}")
        oi = ri(0, max(0, ob + orr - 5), f"oi{j}")
        obal = ob + orr - oi
        oc2 = max(0, obal + ri(-3, 3, f"od{j}"))
        om = pick(sp2["mults"], f"om{j}")
        others.append(dict(
            pn=mkpn(f"opn{j}"), desc=pick(cands, f"odesc{j}"), unit=pick(sp2["units"], f"ou{j}"),
            book=ob, rcpt=orr, iss=oi, cnt=oc2, rop=ri(1, max(2, obal), f"orop{j}"), mult=om,
            lt=ri(3, 90, f"olt{j}"), open=0 if H(f"oo{j}") % 2 else om * ri(1, 2, f"oq{j}"),
            cost=round(ri(sp2["cost"][0], sp2["cost"][1], f"oco{j}") / 100.0, 2)))
    target = dict(pn=pn, desc=desc, unit=unit, book=b, rcpt=r, iss=i, cnt=c, rop=rop, mult=m, lt=lt, open=o, cost=cost)

    def with_target(tag):
        rows = list(others)
        pos = H(tag) % (len(rows) + 1)
        rows.insert(pos, target)
        return rows

    def tbl(headers, rows, tag):
        sep = " | " if H(tag + "sep") % 2 == 0 else " ; "
        lines = [sep.join(headers)]
        if H(tag + "dash") % 2 == 0:
            lines.append("-" * 40)
        for rw in rows:
            lines.append(sep.join(rw))
        return "\n".join(lines)

    def val(f, it):
        return {"book": N(it["book"]), "receipts": N(it["rcpt"]), "issues": N(it["iss"]), "counted": N(it["cnt"]),
                "rop": N(it["rop"]), "mult": N(it["mult"]), "lt": str(it["lt"]), "open": N(it["open"]),
                "cost": C(it["cost"])}[f]

    if layout == 0:
        cols = ["book", "receipts", "issues", "counted", "rop", "mult", "lt", "open", "cost"]
        cols.sort(key=lambda x: H("col" + x))
        heads = ["Part no", "Description", "UoM"] + [lab(x, True) for x in cols]
        rows = [[it["pn"], it["desc"], it["unit"]] + [val(x, it) for x in cols] for it in with_target("posA")]
        hv = H("headA") % 3
        if hv == 0:
            head = f"{depot} | stock ledger extract with physical count | count date {date} | prepared by {who}"
        elif hv == 1:
            head = f"STOCK LEDGER EXTRACT - {plant}, store: {depot}, cycle count {date}, counted by {who}"
        else:
            head = f"Cycle count reconciliation sheet. Location {depot} ({plant}). Date {date}."
        foot = pick([
            f"Item under review: {pn}. Stock class: {cls}. Condition on ledger: {cnd}.",
            f"Review line {pn} - class {cls}, ledger condition {cnd}.",
        ], "footA")
        text = head + "\n\n" + tbl(heads, rows, "tA") + "\n\nQuantities are in the unit of measure shown; costs are in dollars.\n" + foot + "\n" + req
    elif layout == 1:
        pv = H("pv") % 3
        if pv == 0:
            text = (f"{depot} count note from {who}, {date}. Part {pn} ({desc}) was cycle counted today. "
                    f"Unit of measure: {unit}. Stock class: {cls}. The ledger showed {N(b)} on hand at the last count; "
                    f"{N(r)} received since then and {N(i)} issued. On the shelf we counted {N(c)}. "
                    f"The reorder point is {N(rop)}, the supplier ships in multiples of {N(m)} with a lead time of {lt} days, "
                    f"and {N(o)} are already on open purchase orders. Last paid ${C(cost)} a unit. "
                    f"Condition on the ledger: {cnd}. {req}")
        elif pv == 1:
            text = (f"Hi {first}, quick one from the plant store at {plant}. At {depot} we finished the cycle count on {date}. "
                    f"Item {pn}, {desc}: {lab('book')} {N(b)}; {lab('receipts')} {N(r)}; {lab('issues')} {N(i)}; "
                    f"{lab('counted')} {N(c)}. Supplier terms: {lab('mult')} {N(m)}, {lab('lt')} {lt}; "
                    f"{lab('rop')} {N(rop)}; {lab('open')} {N(o)}; {lab('cost')} ${C(cost)}. "
                    f"Unit of measure {unit}, class {cls}, condition {cnd}. {req}")
        else:
            text = (f"{depot}. Inventory control memo, {date}, from {who} to the plant maintenance planner. "
                    f"Subject: {desc}, part number {pn}. We opened the period with {N(b)} in the ledger. "
                    f"During the period the store booked {N(r)} in and {N(i)} out against work orders. "
                    f"The bin was counted by hand at {N(c)}. Replenishment data: reorder point {N(rop)}, "
                    f"supplier pack size {N(m)}, delivery lead time {lt} days, {N(o)} on open POs, "
                    f"standard cost ${C(cost)} per unit. Unit of measure: {unit}. "
                    f"Classified as {cls}; the ledger condition is {cnd}. {req}")
    else:
        docs = []
        rows = with_target("pL")
        docs.append(("LEDGER BALANCES AT LAST COUNT",
                     f"Run date {date}, location {depot}" if H("dl") % 2 else f"Source: ledger system, {plant}",
                     tbl(["Part", "Description", lab("book", True)],
                         [[x["pn"], x["desc"], N(x["book"])] for x in rows], "tL")))
        rows = with_target("pG")
        docs.append(("GOODS RECEIVED SINCE LAST COUNT", f"Supplier: {supplier}",
                     tbl(["Part", "Qty " + lab("receipts"), "Delivery note"],
                         [[x["pn"], N(x["rcpt"]), "DN-%d" % ri(1000, 9999, "dn" + x["pn"])] for x in rows], "tG")))
        rows = with_target("pI")
        docs.append(("ISSUES SUMMARY SINCE LAST COUNT", "Booked against maintenance work orders",
                     tbl(["Part", "Qty " + lab("issues"), "Work orders"],
                         [[x["pn"], N(x["iss"]), str(ri(1, 6, "wo" + x["pn"]))] for x in rows], "tI")))
        rows = with_target("pC")
        docs.append(("COUNT SHEET", f"Counted by {who} on {date}",
                     tbl(["Part", "Bin", lab("counted", True)],
                         [[x["pn"], "B%d-%d" % (ri(1, 9, "bn" + x["pn"]), ri(10, 60, "bm" + x["pn"])), N(x["cnt"])] for x in rows], "tC")))
        rows = with_target("pP")
        docs.append(("PURCHASING PARAMETERS", f"Buyer file, preferred supplier {supplier}",
                     tbl(["Part", lab("rop", True), lab("mult", True), lab("lt", True), lab("open", True), lab("cost", True)],
                         [[x["pn"], N(x["rop"]), N(x["mult"]), str(x["lt"]), N(x["open"]), C(x["cost"])] for x in rows], "tP")))
        rows = with_target("pM")
        docs.append(("ITEM MASTER EXTRACT", "Descriptions and units of measure",
                     tbl(["Part", "Description", "UoM"], [[x["pn"], x["desc"], x["unit"]] for x in rows], "tM")))
        docs.append(("STOCK STATUS NOTE", f"Ref SN-{ri(100, 999, 'sn')}, {date}",
                     f"Part {pn} is classed as {cls}. Condition recorded in the ledger: {cnd}."))
        order = sorted(range(len(docs)), key=lambda k: H(f"ord{k}"))
        parts = []
        for k, di in enumerate(order, 1):
            t, sub, body = docs[di]
            parts.append(f"[{k}] {t}\n{sub}\n{body}")
        hv = H("headC") % 2
        if hv == 0:
            head = f"{depot} reconciliation packet, {len(docs)} documents"
        else:
            head = f"Packet for the cycle count of {date} issued by {who}; location {depot}; {len(docs)} documents"
        text = head + "\n\n" + "\n\n".join(parts) + f"\n\nRequest for part {pn}: {req}"

    facts = {
        "depot": depot,
        "item": {
            "part_no": pn, "description": desc, "category": cat, "unit": unit, "book_qty": b,
            "receipts_qty": r, "issues_qty": i, "counted_qty": c, "reorder_point": rop,
            "order_multiple": m, "lead_time_days": lt, "open_orders_qty": o, "unit_cost": cost,
            "condition": cond,
        },
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            text += f"\nCount reference {a.seed}-{n}."
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t1426-{n:02d}", "sample_no": 1426, "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
