import argparse
import datetime
import hashlib
import json


class R:
    def __init__(self, seed, i):
        self.seed = seed
        self.i = i
        self.n = 0

    def int(self, k):
        self.n += 1
        d = hashlib.sha256(f"{self.seed}-{self.i}-{self.n}".encode()).digest()
        return int.from_bytes(d[:8], "big") % k

    def pick(self, seq):
        return seq[self.int(len(seq))]

    def chance(self, num, den):
        return self.int(den) < num

    def shuffle(self, lst):
        for j in range(len(lst) - 1, 0, -1):
            k = self.int(j + 1)
            lst[j], lst[k] = lst[k], lst[j]


MAINT = [
    "Quarterly PM and calibration check",
    "Annual preventive maintenance",
    "Electrical safety inspection",
    "Calibration of flow sensor",
    "Preventive maintenance with filter change",
    "PM visit and leakage current test",
    "Output calibration against reference meter",
    "Routine inspection of cables and connectors",
    "Semiannual PM with alarm verification",
    "Performance inspection and cleaning",
    "Calibration of pressure transducer",
    "Battery capacity inspection",
]
REPAIR = [
    "Replaced infusion pump motor",
    "Replaced power supply board",
    "Repair of cracked display bezel",
    "Fixed intermittent alarm speaker",
    "Replaced SpO2 cable and connector",
    "Repair of door latch assembly",
    "Replaced battery pack",
    "Fixed loose patient lead connector",
    "Replaced cooling fan",
    "Repair of leaking tubing manifold",
    "Replaced touchscreen digitizer",
    "Fixed boot loop after power loss",
]
UPD = [
    "Firmware {v} safety recall",
    "Firmware {v} upgrade",
    "Software update {v} for dose library",
    "Required update {v} to pressure sensor driver",
    "Safety recall notice for power cord strain relief",
    "Firmware {v} cybersecurity patch",
    "Software update {v} to alarm limits module",
    "Required update for battery charging module",
]
CUES = {
    "maintenance": ["PM", "preventive", "calibration", "inspection"],
    "repair": ["repair", "replaced", "fixed"],
    "update": ["firmware", "software update", "safety recall", "required update"],
}
SCUES = {"done": ["completed", "done", "closed"], "open": ["pending", "open", "not yet"]}
STX = {"completed": "completed", "done": "done", "closed": "closed",
       "pending": "pending", "open": "open", "not yet": "not yet signed off"}
TECHS = ["R. Okafor", "M. Lindqvist", "T. Brandt", "S. Ibarra", "J. Nakamura",
         "P. Duval", "A. Castellano", "L. Yilmaz"]
SITES = ["North Wing ICU", "Cardiac Cath Lab", "Radiology Suite 3", "Dialysis Unit B",
         "Level 2 Surgery", "Pediatric Ward East", "Oncology Day Unit", "Emergency Dept Bay 4"]
DEVTYPES = ["infusion pump", "patient monitor", "ventilator", "defibrillator",
            "ultrasound system", "dialysis machine", "anesthesia machine", "syringe driver"]
VENDORS = ["Norvale Parts Co.", "Tessaro Service Group", "Kellner Biomedical Supply",
           "Brightwell Systems", "Corvane Biomedical"]
LABELS = {
    "date": ["Date", "Svc date", "Serviced", "Entry date", "Logged"],
    "desc": ["Description", "Work performed", "Notes", "Task", "Details"],
    "cost": ["Cost", "Charge (USD)", "Amount", "Billed", "Cost USD"],
    "status": ["Status", "State", "Disposition", "Stat."],
    "wo": ["WO", "Work order", "Ticket", "WO #"],
    "type": ["Type", "Category", "Class", "Event"],
    "tech": ["Tech", "Technician", "Engineer", "By"],
}


def take(r, pool, k):
    idx = list(range(len(pool)))
    r.shuffle(idx)
    return [pool[j] for j in idx[:k]]


def money(cents, fmt, force_dollar=False):
    d, c = divmod(cents, 100)
    ds = f"{d:,}" if fmt["comma"] else str(d)
    if c == 0 and fmt["trim"]:
        s = ds
    else:
        s = f"{ds}.{c:02d}"
    return ("$" if (fmt["dollar"] or force_dollar) else "") + s


def cost_cents(r, kind):
    if kind == "repair":
        if r.chance(1, 8):
            return 0
        if r.chance(1, 2):
            d = 85 + r.int(900)
        else:
            d = 1000 + r.int(6000)
        c = 0 if r.chance(1, 2) else r.int(100)
        return d * 100 + c
    if kind == "maintenance":
        if r.chance(7, 10):
            return 0
        return (40 + r.int(260)) * 100 + (0 if r.chance(1, 2) else r.int(100))
    if r.chance(4, 5):
        return 0
    return (25 + r.int(150)) * 100


def gen_events(r, i):
    mode = i % 4
    m = 1 + r.int(3)
    rp = r.int(4)
    u = r.int(3)
    if i % 6 == 1:
        rp = 0
    if mode == 1:
        u = max(u, 1)
    if mode == 2:
        u = max(u, 2)
    while m + rp + u < 4:
        m += 1
    kinds = ["maintenance"] * m + ["repair"] * rp + ["update"] * u
    r.shuffle(kinds)
    maint = take(r, MAINT, m)
    reps = take(r, REPAIR, rp)
    upds = [t.format(v=f"{1 + r.int(8)}.{r.int(10)}") for t in take(r, UPD, u)]
    d = datetime.date(2023, 1, 1) + datetime.timedelta(days=r.int(500))
    evs = []
    mi = ri = ui = 0
    for k in kinds:
        d = d + datetime.timedelta(days=12 + r.int(80))
        if k == "maintenance":
            desc = maint[mi]
            mi += 1
        elif k == "repair":
            desc = reps[ri]
            ri += 1
        else:
            desc = upds[ui]
        if k == "update":
            if mode == 0:
                st = "done"
            elif mode == 1:
                st = "open" if ui == 0 else ("open" if r.chance(1, 2) else "done")
            elif mode == 2:
                st = "open"
            else:
                st = "open" if r.chance(1, 2) else "done"
            ui += 1
        else:
            st = "open" if r.chance(1, 7) else "done"
        evs.append({
            "date": d.isoformat(), "kind": k, "desc": desc, "status": st,
            "cents": cost_cents(r, k), "kcue": r.pick(CUES[k]), "scue": r.pick(SCUES[st]),
            "tech": r.pick(TECHS), "wo": 1000 + r.int(9000), "inv": 10000 + r.int(89999),
            "po": 50000 + r.int(49999), "vendor": r.pick(VENDORS), "bn": 100 + r.int(900),
        })
    if r.chance(1, 2) or i % 2 == 1:
        r.shuffle(evs)
    return evs


def layout_table(r, ctx, evs, fmt):
    cols = ["date", "desc", "cost", "status"]
    for c in ["wo", "type", "tech"]:
        if r.chance(1, 2):
            cols.append(c)
    r.shuffle(cols)
    labels = {c: r.pick(LABELS[c]) for c in cols}
    style = r.int(3)

    def row(cells):
        if style == 0:
            return " | ".join(cells)
        if style == 1:
            return "| " + " | ".join(cells) + " |"
        return "; ".join(cells)

    def cell(c, e):
        if c == "date":
            return e["date"]
        if c == "desc":
            return e["desc"]
        if c == "cost":
            return money(e["cents"], fmt)
        if c == "status":
            return STX[e["scue"]]
        if c == "wo":
            return f"WO-{e['wo']}"
        if c == "type":
            return e["kcue"]
        return e["tech"]

    if ctx["idfirst"]:
        intro = r.pick([
            "{id} - {dt}, {site}. Service register extract:",
            "{id} ({dt}, {site}) service history as exported from the CMMS:",
        ])
    else:
        intro = r.pick([
            "Service register for {dt}, asset tag {id}, {site}.",
            "CMMS extract - {site} - {dt} - device ID {id}:",
            "Biomed shop history for the {dt} tagged {id} ({site}):",
        ])
    lines = [intro.format(**ctx), row([labels[c] for c in cols])]
    for e in evs:
        lines.append(row([cell(c, e) for c in cols]))
    foot = r.pick(["", "Prepared by Biomed Shop {n}.", "Exported by {t}."])
    if foot:
        lines.append(foot.format(n=1 + r.int(4), t=r.pick(TECHS)))
    return "\n".join(lines)


PROSE = [
    "On {date} {tech} logged the following: {desc}. The cost was {cost} and the status is {st}.",
    "{date} - {desc} ({tech}); billed {cost}; {st}.",
    "Per work order {wo}, on {date} the shop recorded {desc}, with {cost} charged and the entry {st}.",
    "{tech} noted on {date}: {desc}. Charge: {cost}. Status: {st}.",
]


def layout_prose(r, ctx, evs, fmt):
    if ctx["idfirst"]:
        intro = r.pick([
            "{id} is a {dt} in {site}. The shop's records for it follow.",
            "{id}, the {dt} assigned to {site}, has the following service history.",
        ])
    else:
        intro = r.pick([
            "This note covers the {dt} in {site} with asset tag {id}.",
            "Records for the {dt} ({site}), device ID {id}, are written up below.",
            "Below is the shop history for {dt} {id} in {site}.",
        ])
    sents = []
    for e in evs:
        t = r.pick(PROSE)
        sents.append(t.format(date=e["date"], tech=e["tech"], desc=e["desc"],
                              cost=money(e["cents"], fmt, True), st=STX[e["scue"]], wo=f"WO-{e['wo']}"))
    sep = "\n" if r.chance(1, 2) else " "
    return intro.format(**ctx) + "\n" + sep.join(sents)


def layout_packet(r, ctx, evs, fmt):
    if ctx["idfirst"]:
        docs = ["{id}: {dt} in {site}. Service papers attached, in no particular order.".format(**ctx)]
    else:
        docs = ["[Cover sheet]\nAsset tag {id}, a {dt} in {site}. Attached are the service papers for this unit, in no particular order.".format(**ctx)]
    for e in evs:
        m = money(e["cents"], fmt, True)
        st = STX[e["scue"]]
        v = r.int(2)
        f = dict(date=e["date"], tech=e["tech"], desc=e["desc"], cost=m, st=st, wo=e["wo"],
                 inv=e["inv"], po=e["po"], vendor=e["vendor"], bn=e["bn"])
        if e["kind"] == "maintenance":
            if v == 0:
                t = "[Service sheet WO-{wo}]\nDate {date}, technician {tech}. Task performed: {desc}. Labor billed {cost}. Sheet status {st}."
            else:
                t = "[Checklist WO-{wo}]\n{tech} worked this one on {date}: {desc}. Charge to cost center {cost}. Marked {st}."
        elif e["kind"] == "repair":
            if v == 0:
                t = "[Vendor invoice INV-{inv}]\n{vendor} invoiced on {date} for the job: {desc}. Amount due {cost} against PO {po}. Work order status {st}."
            else:
                t = "[Work order WO-{wo}]\nRaised {date} by {tech} - {desc}. Parts and labor came to {cost} (purchase order {po}). Ticket {st}."
        else:
            if v == 0:
                t = "[Manufacturer bulletin B-{bn}]\nDated {date}. Action for this model: {desc}. Charge {cost}. Field action {st}."
            else:
                t = "[Biomed memo]\n{tech} wrote on {date} regarding {desc}. Cost {cost}. Item {st}."
        docs.append(t.format(**f))
    return "\n\n".join(docs)


def build(seed, i):
    r = R(seed, i)
    prefix = r.pick(["MED", "BME", "ICU", "RAD", "INF", "DX", "PT"])
    dev_id = f"{prefix}-{r.int(10000):04d}"
    ctx = {"id": dev_id, "dt": r.pick(DEVTYPES), "site": r.pick(SITES),
           "idfirst": (i + seed) % 2 == 0}
    fmt = {"comma": r.chance(1, 2), "trim": r.chance(1, 2), "dollar": r.chance(1, 2)}
    evs = gen_events(r, i)
    layout = (i + seed) % 3
    if layout == 0:
        text = layout_table(r, ctx, evs, fmt)
    elif layout == 1:
        text = layout_prose(r, ctx, evs, fmt)
    else:
        text = layout_packet(r, ctx, evs, fmt)
    fev = []
    for e in evs:
        c = e["cents"]
        cost = int(c // 100) if c % 100 == 0 else c / 100
        fev.append({"date": e["date"], "kind": e["kind"], "cost": cost,
                    "status": e["status"], "description": e["desc"]})
    open_updates = [e["desc"] for e in evs if e["kind"] == "update" and e["status"] == "open"]
    facts = {"device": {"id": dev_id}, "events": fev, "open_updates": open_updates}
    return {"id": f"d-s{seed}-t1312-{i:02d}", "sample_no": 1312, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        print(json.dumps(build(a.seed, i)))


if __name__ == "__main__":
    main()
