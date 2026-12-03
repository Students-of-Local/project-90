import argparse
import hashlib
import json
import datetime

TASKS = [
    (159, ["on_time_delivery_rate", "order_fulfillment_rate", "inventory_turns"]),
    (1435, ["defect_percentage", "average_defects_per_batch"]),
]

CUES = {
    "on_time_delivery_rate": ["on-time delivery rate", "on time delivery"],
    "order_fulfillment_rate": ["order fulfillment rate", "orders filled complete"],
    "inventory_turns": ["inventory turns", "inventory turnover"],
    "defect_percentage": ["defect percentage", "percent defective"],
    "average_defects_per_batch": ["average defects per batch", "mean defects per batch"],
}

KEYS = ["ref", "status", "due", "done", "a1", "a2"]
FACTKEY = {"due": "date_due", "done": "date_done", "a1": "amount_1", "a2": "amount_2"}

LABELS = {
    "on_time_delivery_rate": {
        "ref": ["PO no.", "Order ref"], "status": ["Status", "Line status"],
        "due": ["Promised date", "Due date"], "done": ["Delivered on", "Actual receipt"],
        "a1": ["Qty ordered", "Ordered units"], "a2": ["Qty received", "Units received"]},
    "order_fulfillment_rate": {
        "ref": ["SO no.", "Order"], "status": ["Status", "State"],
        "due": ["Requested ship", "Ship by"], "done": ["Shipped on", "Ship date"],
        "a1": ["Qty ordered", "Units ordered"], "a2": ["Qty shipped", "Units shipped"]},
    "inventory_turns": {
        "ref": ["Month", "Period"], "status": ["Status", "Period status"],
        "due": ["Period start", "From"], "done": ["Period end", "To"],
        "a1": ["COGS", "Cost of goods sold"], "a2": ["Ending inventory", "End inv value"]},
    "defect_percentage": {
        "ref": ["Lot", "Lot ID"], "status": ["Status", "Lot status"],
        "due": ["Scheduled", "Sched. date"], "done": ["Inspected on", "Inspection date"],
        "a1": ["Units inspected", "Inspected qty"], "a2": ["Units defective", "Defects found"]},
    "average_defects_per_batch": {
        "ref": ["Batch", "Batch ID"], "status": ["Status", "Batch status"],
        "due": ["Scheduled", "Sched. date"], "done": ["Inspected on", "Inspection date"],
        "a1": ["Units inspected", "Sample size"], "a2": ["Defects", "Defects found"]},
}

TITLES = {
    "on_time_delivery_rate": ["supplier delivery log", "purchase order receiving log"],
    "order_fulfillment_rate": ["sales order log", "customer order shipment log"],
    "inventory_turns": ["monthly stock report", "month-end inventory report"],
    "defect_percentage": ["inspection log", "lot inspection record"],
    "average_defects_per_batch": ["batch inspection log", "batch quality record"],
}

ENT = ["Apex Freight", "Delta Parts", "Kestrel Metals", "Orion Pack", "Pinecrest Foods", "Vantage Tools"]
SITE = ["North yard", "East dock", "Plant B", "Main store", "West annex", "Cold room"]
PEOPLE = ["R. Okafor", "L. Brandt", "M. Quist", "T. Varga", "S. Idowu", "J. Marlow"]
LINES = ["Line North", "Line South", "Line East", "Line West"]
SHIFT = ["Day", "Night", "Swing"]
FILL = {
    "on_time_delivery_rate": [("Supplier", ENT), ("Dock", SITE)],
    "order_fulfillment_rate": [("Customer", ENT), ("Warehouse", SITE)],
    "inventory_turns": [("Warehouse", SITE), ("Planner", PEOPLE)],
    "defect_percentage": [("Line", LINES), ("Inspector", PEOPLE)],
    "average_defects_per_batch": [("Line", LINES), ("Shift", SHIFT)],
}

FIRST = ["Harbor", "Northgate", "Brightline", "Cedar", "Redwood", "Summit", "Lakeshore",
         "Ironwood", "Maple", "Copperfield", "Alder", "Stonebridge", "Riverbend", "Falcon"]
SECOND = ["Supply", "Metals", "Plastics", "Foods", "Components", "Logistics", "Textiles", "Tools", "Packaging"]
SUFFIX = ["Co", "Inc", "Ltd", "LLC", "Corp"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

NOTES = [
    "Source: ERP export, unedited.",
    "Prepared by the planning office.",
    "Cancelled lines are kept in the file for audit.",
    "Rows are listed in log order.",
    "Contact the analyst with questions.",
    "Totals were not carried over from the old sheet.",
]

ASKS = [
    "Requested: the {cue} for the rows below.",
    "Please give the {cue} for this log.",
    "Management wants the {cue} for the period shown.",
    "Task: report the {cue} from this file.",
]


class Rng:
    def __init__(self, key):
        self.key = key
        self.i = 0

    def u(self):
        self.i += 1
        h = hashlib.sha256(f"{self.key}-{self.i}".encode()).hexdigest()
        return int(h[:12], 16)

    def rint(self, a, b):
        return a + self.u() % (b - a + 1)

    def choice(self, seq):
        return seq[self.u() % len(seq)]

    def chance(self, p):
        return self.u() % 1000 < p * 1000

    def shuffle(self, seq):
        seq = list(seq)
        for i in range(len(seq) - 1, 0, -1):
            j = self.u() % (i + 1)
            seq[i], seq[j] = seq[j], seq[i]
        return seq


def fmt(x, comma, cur=False):
    if isinstance(x, float) and x != int(x):
        s = ("%.2f" % x).rstrip("0")
        ip, fp = s.split(".")
    else:
        ip, fp = str(int(x)), None
    if comma:
        ip = "{:,}".format(int(ip))
    s = ip + ("." + fp if fp else "")
    return "$" + s if cur else s


def low(s):
    if len(s) > 1 and s[1].islower():
        return s[0].lower() + s[1:]
    return s


def make_company(rng):
    return "%s %s %s" % (rng.choice(FIRST), rng.choice(SECOND), rng.choice(SUFFIX))


def make_lines(rng, metric):
    n = rng.rint(4, 8)
    ncan = min(rng.choice([0, 1, 1, 1, 2, 2, 3]), n - 2)
    idx = rng.shuffle(list(range(n)))
    can = set(idx[:ncan])
    act = [i for i in range(n) if i not in can]
    lines = []
    if metric == "inventory_turns":
        year = rng.choice([2024, 2025])
        m0 = rng.rint(0, 12 - n)
        for i in range(n):
            m = m0 + i
            due = datetime.date(year, m + 1, 1)
            nxt = datetime.date(year + (m + 1) // 12, (m + 1) % 12 + 1, 1)
            done = nxt - datetime.timedelta(days=1)
            cogs = rng.rint(2000, 9500) * 10
            if rng.chance(0.3):
                cogs = cogs + rng.choice([0.5, 0.25, 0.75])
            inv = rng.rint(800, 4500) * 10
            lines.append((MONTHS[m], i in can, due, done, cogs, inv))
    else:
        d = datetime.date(rng.choice([2024, 2025]), rng.rint(1, 10), rng.rint(1, 25))
        if metric == "on_time_delivery_rate":
            deltas = [rng.choice([-2, -1, 0, 0, 0, 1, 1, 2, 3, 6]) for _ in range(n)]
            if 0 not in [deltas[i] for i in act]:
                deltas[act[0]] = 0
            if not any(deltas[i] > 0 for i in act):
                deltas[act[-1]] = rng.rint(1, 3)
            num = rng.rint(1000, 8900)
            pre = rng.choice(["PO-", "PUR-", "DL-"])
            for i in range(n):
                d = d + datetime.timedelta(days=rng.rint(1, 6))
                num += rng.rint(1, 7)
                a1 = rng.rint(2, 60) * 10
                a2 = a1
                if rng.chance(0.25):
                    a2 = a1 - rng.rint(5, max(5, a1 // 4))
                if i in can and rng.chance(0.5):
                    a2 = 0
                lines.append((pre + str(num), i in can, d, d + datetime.timedelta(days=deltas[i]), a1, a2))
        elif metric == "order_fulfillment_rate":
            short = [rng.chance(0.4) for _ in range(n)]
            if all(short[i] for i in act):
                short[act[0]] = False
            if not any(short[i] for i in act):
                short[act[-1]] = True
            num = rng.rint(20, 880)
            pre = rng.choice(["SO-", "ORD-", "CO-"])
            for i in range(n):
                d = d + datetime.timedelta(days=rng.rint(1, 4))
                num += rng.rint(1, 6)
                a1 = rng.rint(10, 400)
                a2 = a1
                if short[i]:
                    a2 = max(0, a1 - rng.rint(1, max(1, a1 // 3)))
                if i in can and rng.chance(0.5):
                    a2 = 0
                done = d + datetime.timedelta(days=rng.choice([-1, 0, 0, 1, 2, 3]))
                lines.append((pre + str(num), i in can, d, done, a1, a2))
        elif metric == "defect_percentage":
            letter = rng.choice("ABCDEFGH")
            num = rng.rint(1, 30)
            for i in range(n):
                d = d + datetime.timedelta(days=rng.rint(3, 9))
                a1 = rng.rint(30, 300) * 10
                a2 = a1 * rng.rint(0, 40) // 1000 + rng.rint(0, 2)
                done = d + datetime.timedelta(days=rng.choice([0, 0, 1, 2]))
                lines.append(("Lot %s%d" % (letter, num), i in can, d, done, a1, a2))
                num += rng.rint(1, 3)
        else:
            pre = rng.choice(["B-", "Batch "])
            num = rng.rint(1, 40)
            for i in range(n):
                d = d + datetime.timedelta(days=rng.rint(1, 3))
                a1 = rng.rint(10, 90) * 10
                a2 = rng.rint(0, 18)
                done = d + datetime.timedelta(days=rng.choice([0, 0, 1]))
                lines.append((pre + str(num), i in can, d, done, a1, a2))
                num += rng.rint(1, 2)
    out = []
    for ref, cancelled, due, done, a1, a2 in lines:
        out.append({
            "ref": ref,
            "status": "cancelled" if cancelled else "active",
            "date_due": due.isoformat(),
            "date_done": done.isoformat(),
            "amount_1": a1,
            "amount_2": a2,
        })
    return out


def make_case(seed, n_per, sample_no, metrics, k):
    g = seed * n_per + k
    rng = Rng("%d-%d-%d" % (seed, sample_no, k))
    if len(metrics) == 3:
        metric = metrics[(g + g // 3) % 3]
    else:
        metric = metrics[(g + g // 3) % 2]
    layout = g % 3
    company_first = (g % 2 == 0)
    comma = (g // 3) % 2 == 1
    cur = metric == "inventory_turns" and rng.chance(0.5)
    company = make_company(rng)
    lines = make_lines(rng, metric)
    cue = rng.choice(CUES[metric])
    title = rng.choice(TITLES[metric])
    aw = rng.choice(["closed", "received", "active"])
    cw = rng.choice(["cancelled", "voided"])
    var = {key: rng.rint(0, 1) for key in KEYS}
    lab = {key: LABELS[metric][key][var[key]] for key in KEYS}
    fill = FILL[metric]
    nf = rng.rint(1, 2)
    fvals = [[rng.choice(fill[0][1]), rng.choice(fill[1][1])] for _ in lines]
    ask = rng.choice(ASKS).format(cue=cue)
    note = rng.choice(NOTES) if rng.chance(0.7) else ""

    def val(key, ln):
        if key == "ref":
            return ln["ref"]
        if key == "status":
            return aw if ln["status"] == "active" else cw
        if key in ("due", "done"):
            return ln[FACTKEY[key]]
        return fmt(ln[FACTKEY[key]], comma, cur)

    text = []
    if layout == 0:
        if company_first:
            text.append(rng.choice(["%s %s, ERP export", "%s, %s extract", "%s - %s"]) % (company, title))
        else:
            text.append(rng.choice([
                "Extract of the %s for %s, pulled from the ERP.",
                "This %s belongs to %s and covers the period listed.",
                "Source report: %s, %s site office."]) % (title, company))
        text.append(ask)
        text.append("")
        order = rng.shuffle(KEYS + ["f1", "f2"][:nf])
        if rng.chance(0.7):
            order.remove("ref")
            order.insert(0, "ref")
        sep = " | " if rng.chance(0.6) else "\t"
        hdr = []
        for key in order:
            if key == "f1":
                hdr.append(fill[0][0])
            elif key == "f2":
                hdr.append(fill[1][0])
            else:
                hdr.append(lab[key])
        text.append(sep.join(hdr))
        for i, ln in enumerate(lines):
            cells = []
            for key in order:
                if key == "f1":
                    cells.append(fvals[i][0])
                elif key == "f2":
                    cells.append(fvals[i][1])
                else:
                    cells.append(val(key, ln))
            text.append(sep.join(cells))
        if note:
            text.append("")
            text.append(note)
    elif layout == 1:
        if company_first:
            text.append("%s sent over its %s for the period." % (company, title))
        else:
            text.append("This %s was sent over by %s for the period." % (title, company))
        text.append(ask)
        t = rng.rint(0, 1)
        for i, ln in enumerate(lines):
            r = ln["ref"]
            st = val("status", ln)
            p = {key: val(key, ln) for key in KEYS}
            if t == 0:
                s = ("Line %s shows status %s, with %s %s and %s %s; the figures are %s %s and %s %s."
                     % (r, st, low(lab["due"]), p["due"], low(lab["done"]), p["done"],
                        low(lab["a1"]), p["a1"], low(lab["a2"]), p["a2"]))
            else:
                s = ("%s was logged as %s. It had %s %s and %s %s, on %s %s and %s %s."
                     % (r, st, low(lab["a1"]), p["a1"], low(lab["a2"]), p["a2"],
                        low(lab["due"]), p["due"], low(lab["done"]), p["done"]))
            s += " The %s was %s." % (fill[0][0].lower(), fvals[i][0])
            text.append(s)
        if note:
            text.append(note)
    else:
        if company_first:
            text.append("%s document packet" % company)
        else:
            text.append("Document packet received for %s, forwarded by the operations desk" % company)
        text.append("== Document 1: request ==")
        text.append("Memo from the operations manager. " + ask)
        order = rng.shuffle(KEYS)
        if rng.chance(0.7):
            order.remove("ref")
            order.insert(0, "ref")
        rows = []
        for i, ln in enumerate(lines):
            parts = ["%s: %s" % (lab[key], val(key, ln)) for key in order]
            parts.append("%s: %s" % (fill[0][0], fvals[i][0]))
            rows.append("Row %d - " % (i + 1) + "; ".join(parts))
        if len(rows) >= 5:
            h = len(rows) // 2
            chunks = [rows[:h], rows[h:]]
        else:
            chunks = [rows]
        dn = 2
        for ci, ch in enumerate(chunks):
            suffix = ", page %d" % (ci + 1) if len(chunks) > 1 else ""
            text.append("== Document %d: %s%s ==" % (dn, title, suffix))
            text.extend(ch)
            dn += 1
        text.append("== Document %d: note ==" % dn)
        text.append(note if note else "Forwarded as received, no edits made.")
    inp = "\n".join(text)
    facts = {"company": company, "metric": metric, "lines": lines}
    return {
        "id": "d-s%d-t%d-%02d" % (seed, sample_no, k),
        "sample_no": sample_no,
        "input": inp,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=5)
    a = ap.parse_args()
    for sample_no, metrics in TASKS:
        for k in range(a.per_task):
            print(json.dumps(make_case(a.seed, a.per_task, sample_no, metrics, k)))


if __name__ == "__main__":
    main()
