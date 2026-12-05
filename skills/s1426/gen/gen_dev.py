import argparse
import hashlib
import json
from datetime import date, timedelta

SAMPLE_NO = 1426

FIRST = ["Ridgeway", "Alder Creek", "Cedar Hollow", "Marlow Bend", "Pinecrest", "Stonebridge", "Harlan Ford", "Quarry Hill",
         "Willow Run", "Tamarack", "Fenwick", "Larkspur", "North Ledger", "Copperfield", "Birchmoor", "Elk Meadow",
         "Sandhurst", "Oakvale", "Brindle Point", "Kestrel Flats", "Greywater", "Hazelton"]
SUFFIX = ["Biomass Plant", "Biomass Power Plant", "Bioenergy Plant", "Wood Waste Cogeneration Plant"]

DESCS = ["Hydraulic Feed Auger Bearing", "Boiler Grate Pin Set", "Fuel Conveyor Drive Chain", "Induced Draft Fan Belt",
         "Bag Filter Cartridge", "Ash Screw Conveyor Seal", "Air Preheater Gasket Kit", "Fuel Bin Level Probe",
         "Chipper Knife Blade", "Walking Floor Hydraulic Hose", "Steam Trap Assembly", "Feedwater Pump Mechanical Seal",
         "Rotary Airlock Vane Tip", "Economizer Tube Clamp", "Cyclone Wear Liner", "Thermocouple Type K Probe",
         "Gearbox Oil Filter", "Fuel Feeder Drive Motor Brush Set", "Boiler Sight Glass", "Pressure Transmitter",
         "Conveyor Idler Roller", "Stoker Grate Bar", "Flue Gas Damper Actuator", "Hammer Mill Screen",
         "Safety Valve Spring", "Cooling Tower Fill Pack", "Ash Hopper Vibrator", "Bearing Grease Cartridge",
         "V-Belt Drive Pulley", "Fuel Moisture Sensor", "Fire Brick Refractory Block", "Lime Feed Rotary Valve",
         "Water Treatment Resin Bag", "Turbine Lube Oil Pump Coupling", "Combustion Air Fan Impeller",
         "Bolt and Nut Kit M16", "Pipe Flange Gasket", "Limit Switch Assembly", "Soot Blower Nozzle", "Drum Level Transmitter",
         "Ceramic Fiber Rope Seal", "Screw Press Wear Plate", "Tipping Floor Hydraulic Cylinder", "Safety Glove Pack",
         "Spark Detector Lens", "Bucket Elevator Belt", "Cartridge Fuse 600V", "Pneumatic Solenoid Valve"]

VENDORS = ["Northfield Supply", "Kellan Industrial", "Marsh and Pike", "Tri-County Bearing", "Alpine Power Parts",
           "Dunmore Fluid Systems", "Redwater Mill Supply", "Corvane Controls", "Sable Ridge Hardware"]
PREFIX = ["BMP", "BP", "FDR", "BLR", "CNV", "STK", "ASH", "WTP"]

LABELS = {
    "pn": (["Part number", "Item number", "Stock code"], ["Part No.", "PN", "Part #", "Item #"]),
    "desc": (["Description", "Item description", "Part name", "Material description"], ["Description", "Desc"]),
    "stock": (["On hand", "Counted quantity", "Stock on hand", "Quantity counted"], ["OH qty", "Cnt qty", "On-hand qty", "QOH"]),
    "thr": (["Reorder point", "Minimum level", "Reorder threshold", "Trigger level"], ["ROP", "Min qty", "Reorder pt", "Min lvl"]),
    "po": (["On order", "Open purchase orders", "Open orders not yet received", "Outstanding on order"], ["Open PO qty", "PO open", "Open PO", "O/O qty"]),
    "cost": (["Unit cost", "Cost each", "Standard cost per unit", "Price per unit"], ["Unit $", "Cost/ea", "Std cost/ea", "UC"]),
    "rcv": (["Received since count", "Received after the count", "Receipts after count", "Delivered since count"],
            ["Rcvd since cnt", "Recd post-count", "Rcpt after cnt", "Rcvd after count"]),
}

CLAUSES = {
    "stock": (["counted {n} on hand", "{n} units were on the shelf at count", "the count came to {n} units"],
              ["OH qty {n}", "QOH {n}", "counted qty {n}"]),
    "thr": (["the reorder point is {n}", "the minimum stocking level is {n}", "reorder threshold {n} units"],
            ["ROP {n}", "min qty {n}", "reorder pt {n}"]),
    "po": (["{n} units still on open purchase orders", "purchasing shows {n} on order and not yet received", "open orders total {n} units"],
           ["open PO qty {n}", "{n} on open POs", "PO open {n}"]),
    "cost": (["it costs {n} each", "unit cost is {n}", "carried at {n} per unit"],
             ["UC {n}", "{n}/ea", "std cost {n} ea"]),
    "rcv": (["{n} units were received after the count", "receiving logged {n} units since the count", "{n} units arrived on the dock after the count date"],
            ["rcvd since cnt {n}", "{n} recd post-count", "receipts after count qty {n}"]),
}


class R:
    def __init__(self, seed, idx):
        self.seed = seed
        self.idx = idx
        self.c = 0

    def n(self, m):
        d = hashlib.sha256(f"{self.seed}-{self.idx}-{self.c}".encode()).hexdigest()
        self.c += 1
        return int(d[:12], 16) % m

    def pick(self, lst):
        return lst[self.n(len(lst))]

    def chance(self, p):
        return self.n(100) < p

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.n(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def make_parts(r, count, idx, seed):
    descs = []
    while len(descs) < count:
        d = r.pick(DESCS)
        if d not in descs:
            descs.append(d)
    style = r.n(4)
    pnfmt = r.n(4)
    pre = r.pick(PREFIX)
    used = set()
    base = (idx * 4 + seed * 2 + r.n(2)) % 9
    parts, extras = [], []
    for j in range(count):
        while True:
            num = 100 + r.n(9800)
            letter = "ABCDEFGH"[r.n(8)]
            if pnfmt == 0:
                pn = f"{pre}-{num:04d}-{letter}"
            elif pnfmt == 1:
                pn = f"{pre}-{num:04d}"
            elif pnfmt == 2:
                pn = f"{pre}{num:05d}"
            else:
                pn = f"{pre}-{num // 100:02d}-{num % 100 + 100:03d}"
            if pn not in used:
                used.add(pn)
                break
        sc = r.pick([1, 1, 1, 2, 10, 25])
        t = (3 + r.n(18)) * sc
        kind = (base + j * 2) % 9
        s = po = rc = 0
        if kind == 0:
            s = r.n(t)
        elif kind == 1:
            s = r.n(t)
            rc = r.n(max(1, t - s)) if r.chance(40) else 0
            short = t - (s + rc)
            po = short + r.n(t)
        elif kind == 2:
            s = r.n(max(1, t - 2))
            rc = 0
            short = t - s
            po = 1 + r.n(short - 1)
        elif kind == 3:
            s = t + 1 + r.n(t * 2)
            rc = r.n(4) if r.chance(30) else 0
        elif kind == 4:
            rc = min(t, r.n(4)) if r.chance(50) else 0
            s = t - rc
            po = r.n(t) if r.chance(40) else 0
        elif kind == 5:
            s = r.n(t)
            rc = t - s + 1 + r.n(t // 2 + 1)
            po = r.n(t) if r.chance(30) else 0
        elif kind == 6:
            s = 0
            po = r.n(t * 2)
        elif kind == 7:
            s = t + 1 + r.n(t)
            po = 1 + r.n(t)
            rc = r.n(5)
        else:
            s = t + 1
            po = 0
            rc = 0
        tier = r.n(10)
        if tier < 5:
            cents = 25 + r.n(2500)
        elif tier < 9:
            cents = 2500 + r.n(25000)
        else:
            cents = 25000 + r.n(450000)
        desc = descs[j]
        if style == 3:
            desc = desc.upper()
        parts.append({"part_number": pn, "description": desc, "stock_on_hand": s, "reorder_threshold": t,
                      "open_po_quantity": po, "unit_cost": round(cents / 100, 2), "received_since_count": rc})
        extras.append({"bin": f"{'ABCDEF'[r.n(6)]}{1 + r.n(9)}-{1 + r.n(30):02d}", "vendor": r.pick(VENDORS),
                       "lead": 3 + r.n(43), "uom": r.pick(["EA", "EA", "SET", "KIT", "BOX"])})
    return parts, extras


def fdate(d, style):
    if style == 0:
        return d.isoformat()
    if style == 1:
        return d.strftime("%m/%d/%Y")
    if style == 2:
        return d.strftime("%d %b %Y")
    return d.strftime("%b %d, %Y")


def build(seed, idx):
    r = R(seed, idx)
    layout = (idx + seed) % 3
    plant = r.pick(FIRST) + " " + r.pick(SUFFIX)
    as_of = date(2025, 1, 6) + timedelta(days=r.n(700))
    count = r.pick([1, 2, 3, 3, 4, 4, 5, 6, 7, 8])
    parts, extras = make_parts(r, count, idx, seed)
    comma = r.chance(50)
    dollar = r.chance(50)
    abbr = r.chance(50)
    plant_first = r.chance(50)
    dstyle = r.n(4)
    sheet = 1000 + r.n(9000)
    lab = {k: r.pick(v[1] if abbr else v[0]) for k, v in LABELS.items()}
    iso = as_of.isoformat()

    def fi(n):
        return f"{n:,}" if comma else str(n)

    def money(c):
        s = f"{c:,.2f}" if comma else f"{c:.2f}"
        return "$" + s if dollar else s

    def after(k):
        return as_of + timedelta(days=1 + k)

    if layout == 0:
        cols = []
        merged = r.chance(35)
        if merged:
            cols.append((r.pick(["Item", "Part / description", "Stock item"]), lambda i, p: f"{p['part_number']} {p['description']}"))
        else:
            cols.append((lab["pn"], lambda i, p: p["part_number"]))
            cols.append((lab["desc"], lambda i, p: p["description"]))
        cols.append((lab["stock"], lambda i, p: fi(p["stock_on_hand"])))
        cols.append((lab["thr"], lambda i, p: fi(p["reorder_threshold"])))
        cols.append((lab["po"], lambda i, p: fi(p["open_po_quantity"])))
        cols.append((lab["cost"], lambda i, p: money(p["unit_cost"])))
        cols.append((lab["rcv"], lambda i, p: fi(p["received_since_count"])))
        noise = [("Bin", lambda i, p: extras[i]["bin"]), ("Vendor", lambda i, p: extras[i]["vendor"]),
                 ("UOM", lambda i, p: extras[i]["uom"]), ("Lead days", lambda i, p: str(extras[i]["lead"]))]
        for c in r.shuffle(noise)[:1 + r.n(3)]:
            cols.append(c)
        cols = r.shuffle(cols)
        lines = []
        if plant_first:
            lines.append(plant)
            lines.append(f"Stock ledger extract, ref LR-{sheet}. Count date {iso}; reconciled {fdate(after(2 + r.n(4)), dstyle)}.")
        else:
            lines.append(f"Stock ledger extract LR-{sheet}, storeroom count at {plant}, as of {iso}.")
            lines.append(f"Reconciliation run {fdate(after(2 + r.n(4)), dstyle)}.")
        lines.append("Receipts posted after the count are in their own column; the open PO column excludes anything already received.")
        lines.append("")
        lines.append(" | ".join(c[0] for c in cols))
        lines.append("-+-".join("-" * min(8, len(c[0])) for c in cols))
        for i, p in enumerate(parts):
            lines.append(" | ".join(c[1](i, p) for c in cols))
        lines.append("")
        lines.append(r.pick(["Prepared by stores clerk; values to be extended at unit cost.",
                             "Count taken by night shift. Open PO list pulled from purchasing the same morning.",
                             "Totals not carried on this extract."]))
        text = "\n".join(lines)
    elif layout == 1:
        if plant_first:
            intro = f"{plant} stores count, memo {sheet}, count date {iso}. Here is what the storeroom reported for each part."
        else:
            intro = f"Storeroom notes from the count at {plant} on {iso} (memo {sheet}). Part by part:"
        paras = [intro]
        for i, p in enumerate(parts):
            ex = extras[i]
            vals = {"stock": fi(p["stock_on_hand"]), "thr": fi(p["reorder_threshold"]), "po": fi(p["open_po_quantity"]),
                    "cost": money(p["unit_cost"]), "rcv": fi(p["received_since_count"])}
            cl = []
            for k in ["stock", "thr", "po", "cost", "rcv"]:
                tpl = r.pick(CLAUSES[k][1 if abbr else 0])
                cl.append(tpl.format(n=vals[k]))
            cl.append(r.pick([f"bin {ex['bin']}", f"vendor {ex['vendor']}", f"supplier lead time {ex['lead']} days"]))
            cl = r.shuffle(cl)
            v = r.n(4)
            if v == 0:
                head = f"{p['description']} ({p['part_number']})"
            elif v == 1:
                head = f"Part {p['part_number']} ({p['description']})"
            elif v == 2:
                head = f"{p['part_number']} - {p['description']}"
            else:
                head = f"For part number {p['part_number']}, {p['description']}"
            paras.append(head + ": " + "; ".join(cl) + ".")
        paras.append(r.pick(["Purchasing has not changed any quantities since the count.", "Nothing else was issued from these bins during the reconciliation.", "Please reconcile against the reorder points."]))
        text = "\n".join(paras)
    else:
        bar = r.pick(["== {} ==", "--- {} ---", "[{}]"])
        docs = []
        title = f"{plant} - Storeroom Count Sheet no. {sheet}" if plant_first else f"Storeroom Count Sheet no. {sheet} for {plant}"
        d1 = [bar.format(title), f"Count date: {iso}"]
        for i, p in enumerate(parts):
            d1.append(f"{p['part_number']}  {p['description']}  {lab['stock']} {fi(p['stock_on_hand'])} {extras[i]['uom']}  bin {extras[i]['bin']}")
        d2 = [bar.format("REORDER POINT SCHEDULE")]
        for i, p in enumerate(parts):
            d2.append(f"{p['part_number']}: {lab['thr']} {fi(p['reorder_threshold'])}, lead time {extras[i]['lead']} days")
        d3 = [bar.format("OPEN PURCHASE ORDERS")]
        d4 = [bar.format("RECEIVING LOG")]
        d5 = [bar.format("STANDARD COST LIST")]
        for i, p in enumerate(parts):
            po = p["open_po_quantity"]
            pn = p["part_number"]
            if po == 0:
                d3.append(f"{pn}: 0 units on open POs")
            elif po >= 2 and r.chance(40):
                a = 1 + r.n(po - 1)
                for q in (a, po - a):
                    d3.append(f"PO-{4000 + r.n(5000)} | {extras[i]['vendor']} | {pn} | {lab['po']} {fi(q)} | due {fdate(after(5 + r.n(30)), dstyle)}")
                d3.append(f"{pn} total open: {fi(po)}")
            else:
                d3.append(f"PO-{4000 + r.n(5000)} | {extras[i]['vendor']} | {pn} | {lab['po']} {fi(po)} | due {fdate(after(5 + r.n(30)), dstyle)}")
            if r.chance(40):
                d4.append(f"{fdate(as_of - timedelta(days=1 + r.n(20)), dstyle)} | RCV-{2000 + r.n(7000)} | {pn} | qty {1 + r.n(12)} | posted before the count, already in the counted stock")
            rc = p["received_since_count"]
            if rc == 0:
                d4.append(f"{pn}: 0 units received since count")
            elif rc >= 2 and r.chance(40):
                a = 1 + r.n(rc - 1)
                for k, q in enumerate((a, rc - a)):
                    d4.append(f"{fdate(after(k + r.n(3)), dstyle)} | RCV-{2000 + r.n(7000)} | {pn} | qty {fi(q)} | received to stores")
                d4.append(f"{pn} total {lab['rcv']}: {fi(rc)}")
            else:
                d4.append(f"{fdate(after(r.n(6)), dstyle)} | RCV-{2000 + r.n(7000)} | {pn} | qty {fi(rc)} | received to stores")
            d5.append(f"{pn} {p['description']}: {money(p['unit_cost'])} per unit ({lab['cost']})")
        rest = r.shuffle([d2, d3, d4, d5])
        docs = [d1] + rest
        text = "\n\n".join("\n".join(d) for d in docs)

    facts = {"plant": plant, "as_of": iso, "parts": parts}
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{idx:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = build(a.seed, i)
        k = " ".join(row["input"].lower().split())
        bump = 0
        while k in seen:
            bump += 1
            row["input"] += f"\nRef {bump}"
            k = " ".join(row["input"].lower().split())
        seen.add(k)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
