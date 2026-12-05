import argparse
import hashlib
import json
from datetime import date, timedelta

SAMPLE_NO = 1426

DESCS = [
    "Feed auger bearing", "Grate drive belt", "Fuel conveyor chain", "Boiler tube gasket",
    "Bag filter sleeve", "Ash screw seal", "Induced draft fan bearing", "Chip hopper level sensor",
    "Hydraulic ram seal kit", "Rotary valve vane", "Steam trap", "Type K thermocouple",
    "Pressure transmitter", "Lube oil filter", "Motor contactor", "Walking floor seal",
    "Soot blower nozzle", "Airlock tip", "Water sample cartridge", "Safety valve spring",
    "Gearbox oil", "Screw conveyor hanger", "Drag chain link", "Cyclone wear liner",
    "Bearing grease cartridge", "Flue gas analyzer cell", "Hydraulic hose", "Coupling spider insert",
    "Refractory patch mix", "Pump mechanical seal", "Chipper knife set", "Grate bar",
    "Limit switch", "Fuel moisture probe", "Fan belt guard", "Air compressor filter",
    "Boiler sight glass", "Ash conveyor roller", "Feedwater pump impeller", "Cooling tower fill sheet",
]
SUPPLIERS = ["Northgate Supply", "Calder Industrial", "Ridgeline Bearings", "Harlow Power Parts",
             "Fenwick Mill Supply", "Tallgrass Controls", "Bexley Hydraulics", "Orrin Filtration",
             "Quarry Road Fasteners", "Midland Boiler Works"]
PLANTS = ["Alder Creek", "Pinehurst", "Marrow Valley", "Cedar Falls", "Tamarack", "Wheatridge",
          "Brindle Hollow", "Oakmoor", "Kestrel Flats", "Sable Ridge"]
PREFIXES = ["BP", "BIO", "BM", "PL", "STK"]

LABELS = [
    {"pn": "Part No", "desc": "Description", "oh": "QOH", "rp": "ROP", "up": "Max", "cost": "Unit cost"},
    {"pn": "Part number", "desc": "Description", "oh": "On hand", "rp": "Reorder point",
     "up": "Order up to", "cost": "Unit cost"},
    {"pn": "Item", "desc": "Item description", "oh": "In stock", "rp": "Reorder level",
     "up": "Par level", "cost": "Cost each"},
]

PROSE = [
    ["{pn} {desc} ({sup}): QOH {oh}, ROP {rp}, order-up-to max {up}, unit cost {cost}, bin {bin}.",
     "Bin {bin} holds {desc}, part {pn}, from {sup}; QOH is {oh}, ROP is {rp}, max {up}, unit cost {cost}."],
    ["{pn} {desc}: {oh} on hand, reorder point {rp}, order up to {up}, unit cost {cost}, supplier {sup}.",
     "The {desc} (part number {pn}, supplied by {sup}) shows {oh} on hand against a reorder point of {rp}; "
     "the plan is to order up to {up}, and it last cost {cost} per unit."],
    ["{pn} {desc} - {oh} in stock, reorder level {rp}, par level {up}, each costs {cost} ({sup}).",
     "For {desc}, item {pn}, there are {oh} in stock, the reorder level is {rp}, the par level is {up}, "
     "and each one costs {cost} from {sup}."],
]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def build(seed, n):
    idx = seed * 10 + n
    g = lambda tag, m: H(seed, n, tag) % m
    layout = idx % 3
    style = g("style", 3)
    comma = g("comma", 2) == 0
    dollar = g("dollar", 2) == 0
    plant = PLANTS[g("plant", len(PLANTS))]
    when = (date(2023, 1, 2) + timedelta(days=g("date", 700))).isoformat()
    ref = f"SL-{seed}{n:02d}"
    k = 2 + g("k", 6)

    chosen = []
    for d in sorted(DESCS, key=lambda d: H(seed, n, "d" + d)):
        if any(d in c or c in d for c in chosen):
            continue
        chosen.append(d)
        if len(chosen) == k:
            break

    prefix = PREFIXES[g("prefix", len(PREFIXES))]
    used = set()
    first = [2, 1, 4]
    rot = g("rot", 3)
    first = first[rot:] + first[:rot]
    pool_sc = [0, 1, 1, 2, 3, 4, 4, 5]
    parts = []
    extras = []
    for i, d in enumerate(chosen):
        t = f"p{i}"
        num = 1000 + H(seed, n, t + "n") % 9000
        while num in used:
            num += 1
            if num > 9999:
                num = 1000
        used.add(num)
        pn = f"{prefix}-{num}"
        if H(seed, n, t + "bulk") % 5 == 0:
            rp = 200 + H(seed, n, t + "rp") % 700
            up = rp + 300 + H(seed, n, t + "up") % 1200
        else:
            rp = 2 + H(seed, n, t + "rp") % 29
            up = rp + 3 + H(seed, n, t + "up") % 28
        sc = first[i] if i < 3 else pool_sc[H(seed, n, t + "sc") % len(pool_sc)]
        hv = H(seed, n, t + "oh")
        if sc == 0:
            oh = 0
        elif sc == 1:
            oh = rp - 1 - hv % min(rp, 7)
        elif sc == 2:
            oh = rp
        elif sc == 3:
            oh = rp + 1
        elif sc == 4:
            oh = rp + 1 + hv % (up - rp)
        else:
            oh = up + 1 + hv % 5
        tier = H(seed, n, t + "tier") % 10
        if tier < 6:
            dollars = 3 + H(seed, n, t + "c") % 77
        elif tier < 9:
            dollars = 80 + H(seed, n, t + "c") % 820
        else:
            dollars = 1000 + H(seed, n, t + "c") % 3500
        a = 1 + H(seed, n, t + "a") % 99
        if a % 10 == 0:
            a += 1
        cents = dollars * 100 + a
        parts.append({"part_number": pn, "description": d, "on_hand_qty": oh,
                      "reorder_point": rp, "order_up_to": up, "unit_cost": cents / 100})
        extras.append({
            "sup": SUPPLIERS[H(seed, n, t + "s") % len(SUPPLIERS)],
            "bin": "ABCDEF"[H(seed, n, t + "b") % 6] + "-" + f"{1 + H(seed, n, t + 'bn') % 40:02d}",
            "lead": 3 + H(seed, n, t + "l") % 40,
            "cents": cents,
        })

    def fi(v):
        return f"{v:,}" if comma else str(v)

    def fc(c, sign=True):
        s = f"{c // 100:,}" if comma else str(c // 100)
        s += f".{c % 100:02d}"
        return "$" + s if sign else s

    def order(tag, seq):
        return sorted(seq, key=lambda i: H(seed, n, tag + str(i)))

    L = LABELS[style]
    idxs = list(range(len(parts)))

    if layout == 0:
        sep = [" | ", "\t", " ; "][g("sep", 3)]
        merged = g("merged", 2) == 0
        with_lead = g("lead", 2) == 0
        cols = ["pn", "desc", "oh", "rp", "up", "cost", "bin"]
        if not merged:
            cols.append("sup")
        if with_lead:
            cols.append("lead")
        cols = sorted(cols, key=lambda c: H(seed, n, "col" + c))
        if g("pnfirst", 3) != 0:
            cols.remove("pn")
            cols.insert(0, "pn")
        costhdr = L["cost"] + ("" if dollar else " ($)")
        hdrs = {"pn": L["pn"], "desc": L["desc"], "oh": L["oh"], "rp": L["rp"], "up": L["up"],
                "cost": costhdr, "bin": "Bin", "sup": "Supplier", "lead": "Lead (days)"}
        out = [f"{plant} biomass plant - storeroom stock ledger, as of {when} (ref {ref})",
               ["Source: CMMS export, main storeroom. Amounts in USD.",
                "Weekly count sheet reconciled against the CMMS min/max settings.",
                "Spares and consumables only; chemicals are tracked separately."][g("note", 3)],
               "", sep.join(hdrs[c] for c in cols)]
        for i in idxs:
            p, e = parts[i], extras[i]
            cell = {
                "pn": p["part_number"],
                "desc": p["description"] + (f" - {e['sup']}" if merged else ""),
                "oh": fi(p["on_hand_qty"]), "rp": fi(p["reorder_point"]), "up": fi(p["order_up_to"]),
                "cost": fc(e["cents"], dollar), "bin": e["bin"], "sup": e["sup"], "lead": str(e["lead"]),
            }
            out.append(sep.join(cell[c] for c in cols))
        out += ["", "End of ledger. Questions go to the storeroom lead."]
        text = "\n".join(out)
    elif layout == 1:
        nointro = g("intro", 2) == 0
        sents = []
        for j, i in enumerate(idxs):
            p, e = parts[i], extras[i]
            tpls = PROSE[style]
            if nointro and j == 0:
                t = tpls[0]
            else:
                t = tpls[H(seed, n, f"tp{i}") % 2]
            sents.append(t.format(pn=p["part_number"], desc=p["description"], sup=e["sup"], bin=e["bin"],
                                  oh=fi(p["on_hand_qty"]), rp=fi(p["reorder_point"]),
                                  up=fi(p["order_up_to"]), cost=fc(e["cents"], True)))
        intros = [f"Storeroom memo {ref} from {plant} biomass plant, dated {when}. Here is where the parts and supplies stand after the weekly count. ",
                  f"Maintenance planner note for {plant} plant ({when}, ref {ref}): the stock figures below come from the storeroom count and the CMMS settings. "]
        closes = ["Prices are in USD as carried on the last purchase order.",
                  "The count was taken by the night shift and the bins were re-labelled afterwards.",
                  "Please keep these records in the shared maintenance folder."]
        text = ("" if nointro else intros[g("introv", 2)]) + " ".join(sents) + " " + closes[g("close", 3)]
    else:
        marks = [("=== ", " ==="), ("--- ", " ---"), ("[", "]")][g("mark", 3)]
        ohw = ["QOH {v}", "{v} on hand", "{v} in stock"][style]
        rpw = ["ROP {a} / max {b}", "reorder point {a}, order up to {b}", "reorder level {a}, par level {b}"][style]
        o1 = order("o1", idxs)
        o2 = order("o2", idxs)
        o3 = order("o3", idxs)
        d1 = [marks[0] + f"DOC 1: STOREROOM CYCLE COUNT, {plant} biomass plant, {when}" + marks[1],
              f"Counted by night shift, ref {ref}."]
        for i in o1:
            p, e = parts[i], extras[i]
            d1.append(f"{p['part_number']} {p['description']} - {ohw.format(v=fi(p['on_hand_qty']))}, bin {e['bin']}")
        d2 = [marks[0] + "DOC 2: CMMS MIN/MAX SETTINGS" + marks[1], "Exported from the maintenance system; settings reviewed yearly."]
        for i in o2:
            p = parts[i]
            d2.append(f"{p['part_number']}: " + rpw.format(a=fi(p["reorder_point"]), b=fi(p["order_up_to"])))
        d3 = [marks[0] + "DOC 3: VENDOR PRICE SHEET" + marks[1], "Prices in USD, per single unit."]
        for i in o3:
            p, e = parts[i], extras[i]
            d3.append(f"{e['sup']} | {p['part_number']} | {p['description']} | {fc(e['cents'], dollar)} each | lead time {e['lead']} days")
        text = "\n".join(d1) + "\n\n" + "\n".join(d2) + "\n\n" + "\n".join(d3)

    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO, "input": text,
            "facts": {"parts": parts}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == "__main__":
    main()
