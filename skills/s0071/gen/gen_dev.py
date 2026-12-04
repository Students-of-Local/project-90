import argparse
import hashlib
import json

TASK_NO = 71

CUES = {
    "preventive": ["Preventive maintenance", "Scheduled service", "PM"],
    "repair": ["Corrective repair", "Repair", "Breakdown fix"],
    "operations": ["Site operations", "Operations", "Remote monitoring"],
}
CATS = ["preventive", "repair", "operations"]

NOTES = {
    "preventive": ["gearbox oil and filter change", "tower bolt torque check", "yaw bearing greasing",
                   "generator brush inspection", "pitch bearing greasing", "transformer thermal scan",
                   "blade root bolt check"],
    "repair": ["pitch motor swap", "gearbox bearing replacement", "blade leading-edge damage",
               "converter fault trip", "yaw drive failure", "main shaft seal leak", "anemometer fault"],
    "operations": ["SCADA alarm watch overnight", "monthly generation report", "site access road check",
                   "wildlife curtailment log", "met mast data review", "grid operator call log"],
}

NAMES1 = ["Harbor", "Quillon", "Cedar", "Brindle", "Northgate", "Saltmarsh", "Tamarack", "Kestrel",
          "Ironwood", "Larkspur", "Windmere", "Copper Creek", "Falcon", "Stonebrook", "Marlow", "Sable",
          "Redcliff", "Overlook", "Ashgrove", "Pinnacle"]
NAMES2 = ["Ridge", "Mesa", "Hollow", "Bluff", "Flats", "Crest", "Summit", "Prairie", "Point", "Basin",
          "Heights", "Plateau"]
SUFFIX = ["Wind Farm"] * 5 + ["Wind Park", "Wind Energy Center"]
PREFIX = ["WO-", "WO-", "WO-", "MO-", "WR-", "JOB-"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
MON3 = [m[:3] for m in MONTHS]

REQUESTS = [
    "Please estimate what each order will cost and give the category totals and the grand total.",
    "Need a cost estimate for every order above, plus the totals by category and overall.",
    "Can you work out the cost of each order and roll them up by category and in total?",
]

H_LABELS = ["Labor hrs", "Crew hours", "Hours"]
P_LABELS = ["Parts", "Materials", "Parts & materials"]
E_LABELS = ["Equipment", "Crane/lift rental", "Vehicle/crane rental"]
T_LABELS = ["Type", "Work type", "Category"]
I_LABELS = ["WO #", "Work order", "Order ID", "Ref"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.i = 0

    def int(self, m):
        self.i += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.i}".encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def pick(self, lst):
        return lst[self.int(len(lst))]

    def shuffle(self, lst):
        keyed = [(self.int(1000000), k, x) for k, x in enumerate(lst)]
        keyed.sort()
        return [x for _, _, x in keyed]


def money(v, style):
    if style == 0:
        return str(v)
    if style == 1:
        return f"{v:,}"
    return "$" + f"{v:,}"


def money_p(v, style):
    s = money(v, style)
    return s if style == 2 else s + " dollars"


def make_orders(rng):
    k = rng.pick([1, 2, 3, 3, 4, 4, 5, 6, 7, 8])
    wide = rng.int(2) == 0
    num = (1000 + rng.int(8900)) if wide else (100 + rng.int(800))
    off = rng.int(3)
    orders = []
    prefix = rng.pick(PREFIX)
    for i in range(k):
        if k >= 3 and i < 3:
            cat = CATS[(off + i) % 3]
        else:
            cat = rng.pick(CATS)
        if cat == "preventive":
            hq = 6 + rng.int(70)
            parts = rng.pick([0, 150, 380, 640, 1250, 1800, 2400, 3100, 950])
            equip = rng.pick([0, 0, 0, 350, 900])
        elif cat == "repair":
            hq = 16 + rng.int(400)
            parts = rng.pick([0, 1800, 4200, 9600, 14300, 22750, 38000, 52000, 87500, 126000])
            equip = rng.pick([0, 2500, 6500, 12000, 18500, 24000])
        else:
            hq = 6 + rng.int(60)
            parts = rng.pick([0, 0, 120, 260, 480])
            equip = rng.pick([0, 0, 0, 400, 750])
        hv = hq / 4
        if hq % 4 == 0:
            hv = hq // 4
        orders.append({
            "order_id": f"{prefix}{num}",
            "category": cat,
            "labor_hours": hv,
            "parts_cost": parts,
            "equipment_cost": equip,
        })
        num += 1 + rng.int(6)
    return orders


def rate_text(r, style):
    if style == 0:
        return f"${r}/hr"
    if style == 1:
        return f"{r} dollars per hour"
    return f"${r} per hour"


def build(seed, n):
    rng = R(seed, n)
    site = f"{rng.pick(NAMES1)} {rng.pick(NAMES2)} {rng.pick(SUFFIX)}"
    rp = 95 + rng.int(66)
    rr = 150 + rng.int(91)
    ro = 70 + rng.int(51)
    orders = make_orders(rng)
    layout = (n + seed) % 3
    name_first = rng.int(2) == 0
    mstyle = rng.int(3)
    rstyle = rng.int(3)
    period = f"{rng.pick(MONTHS)} 2024"
    cue_rate = {c: rng.pick(CUES[c]) for c in CATS}
    rates = {"preventive": rp, "repair": rr, "operations": ro}
    rvar = rng.int(3)
    if rvar == 0:
        rate_line = (f"Labor rate card: {cue_rate['preventive']} {rate_text(rp, rstyle)} | "
                     f"{cue_rate['repair']} {rate_text(rr, rstyle)} | "
                     f"{cue_rate['operations']} {rate_text(ro, rstyle)}. Rates effective 2024-01-01.")
    elif rvar == 1:
        rate_line = (f"Labor is billed at {rate_text(rp, rstyle)} for {cue_rate['preventive']}, "
                     f"{rate_text(rr, rstyle)} for {cue_rate['repair']} and "
                     f"{rate_text(ro, rstyle)} for {cue_rate['operations']}, travel time included.")
    else:
        rate_line = (f"Crew rate card this quarter - {cue_rate['preventive']}: {rate_text(rp, rstyle)}; "
                     f"{cue_rate['repair']}: {rate_text(rr, rstyle)}; "
                     f"{cue_rate['operations']}: {rate_text(ro, rstyle)}.")
    request = rng.pick(REQUESTS)

    # per-order extras
    extras = []
    for o in orders:
        t = f"T-{1 + rng.int(60):02d}"
        m = 1 + rng.int(12)
        d = 1 + rng.int(28)
        if rng.int(2) == 0:
            date = f"2024-{m:02d}-{d:02d}"
        else:
            date = f"{d} {MON3[m - 1]} 2024"
        note = rng.pick(NOTES[o["category"]])
        cue = rng.pick(CUES[o["category"]])
        extras.append((t, date, note, cue))

    if layout == 0:
        text = table_layout(rng, site, name_first, period, rate_line, request, orders, extras, mstyle)
    elif layout == 1:
        text = prose_layout(rng, site, name_first, period, rate_line, request, orders, extras, mstyle)
    else:
        text = packet_layout(rng, site, name_first, period, rate_line, request, orders, extras, mstyle)

    facts = {
        "site_name": site,
        "rate_preventive": rp,
        "rate_repair": rr,
        "rate_operations": ro,
        "orders": orders,
    }
    return text, facts


def table_layout(rng, site, name_first, period, rate_line, request, orders, extras, ms):
    if name_first:
        head = f"{site} - work order packet, {period}"
    else:
        head = f"Work order packet for {site}, {period}"
    keys = ["id", "type", "hours", "parts", "equip", "turb", "date", "note"]
    keys = rng.shuffle(keys)
    if rng.int(2) == 0:
        keys.remove("id")
        keys.insert(0, "id")
    labels = {
        "id": rng.pick(I_LABELS), "type": rng.pick(T_LABELS), "hours": rng.pick(H_LABELS),
        "parts": rng.pick(P_LABELS), "equip": rng.pick(E_LABELS), "turb": "Turbine",
        "date": rng.pick(["Date", "Closed"]), "note": "Job note",
    }
    sep = rng.pick([" | ", "\t"])
    lines = [head, rate_line, ""]
    lines.append(sep.join(labels[k] for k in keys))
    for o, (t, date, note, cue) in zip(orders, extras):
        cell = {
            "id": o["order_id"], "type": cue, "hours": str(o["labor_hours"]),
            "parts": money(o["parts_cost"], ms), "equip": money(o["equipment_cost"], ms),
            "turb": t, "date": date, "note": note,
        }
        lines.append(sep.join(cell[k] for k in keys))
    lines.append("")
    lines.append("The equipment column covers crane, lift or vehicle rental billed by vendors.")
    lines.append(request)
    return "\n".join(lines)


def prose_layout(rng, site, name_first, period, rate_line, request, orders, extras, ms):
    if name_first:
        head = f"{site} closed out the following work orders for {period}."
    else:
        head = f"Here are the work orders closed out at {site} for {period}."
    sents = []
    for o, (t, date, note, cue) in zip(orders, extras):
        h = str(o["labor_hours"])
        p = money_p(o["parts_cost"], ms)
        e = money_p(o["equipment_cost"], ms)
        oid = o["order_id"]
        v = rng.int(3)
        if v == 0:
            s = (f"{oid} ({cue}) on turbine {t}, {date}: {h} labor hours, parts and materials {p}, "
                 f"equipment rental {e}; {note}.")
        elif v == 1:
            s = (f"The crew closed {oid} on {t} on {date} as {cue}, booking {h} hrs against it with "
                 f"{p} in parts and {e} for crane or lift hire ({note}).")
        else:
            s = (f"For {oid}, classed as {cue}, the crew logged {h} hours on turbine {t}; "
                 f"materials cost {p} and rented equipment cost {e}. Job: {note}.")
        sents.append(s)
    return head + " " + rate_line + "\n\n" + " ".join(sents) + "\n\n" + request


def packet_layout(rng, site, name_first, period, rate_line, request, orders, extras, ms):
    if name_first:
        head = f"{site} - work order packet, {period}"
    else:
        head = f"Work order packet, {period}, site: {site}"
    lines = [head, "", "--- Document 1: labor rate card ---", rate_line, ""]
    order_variant = rng.int(3)
    hl = rng.pick(["labor hours", "crew hrs", "hours on job"])
    pl = rng.pick(["parts", "materials", "parts and materials"])
    el = rng.pick(["crane/lift rental", "equipment", "vehicle rental"])
    for i, (o, (t, date, note, cue)) in enumerate(zip(orders, extras)):
        lines.append(f"--- Document {i + 2}: work order slip ---")
        lines.append(f"Ref {o['order_id']}. Turbine {t}, opened {date}. Work type: {cue}.")
        fields = [f"{hl} {o['labor_hours']}",
                  f"{pl} {money(o['parts_cost'], ms)}",
                  f"{el} {money(o['equipment_cost'], ms)}"]
        if order_variant == 0:
            fields = fields
        elif order_variant == 1:
            fields = [fields[2], fields[0], fields[1]]
        else:
            fields = [fields[1], fields[2], fields[0]]
        lines.append("Charges: " + "; ".join(fields) + f". Note: {note}.")
        lines.append("")
    lines.append(f"--- Document {len(orders) + 2}: request ---")
    lines.append(request)
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        bump = 0
        while key in seen:
            bump += 1
            text, facts = build(a.seed, n + 1000 * bump)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t{TASK_NO}-{n:02d}", "sample_no": TASK_NO,
               "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
