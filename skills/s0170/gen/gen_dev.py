import argparse
import hashlib
import json

POOL = [
    ("Recovery Drill Completion", "drills", "at_least", 4, 24, 0),
    ("Backup Failure Rate", "pct", "at_most", 1, 8, 1),
    ("Recovery Time Objective Attainment", "pct", "at_least", 85, 99, 1),
    ("Critical Vendor Plans Reviewed", "plans", "at_least", 20, 90, 0),
    ("Unplanned Outage Hours", "hours", "at_most", 0, 40, 0),
    ("Staff Call Tree Reach", "pct", "at_least", 90, 100, 1),
    ("Incident Response Time", "minutes", "at_most", 15, 90, 0),
    ("Tabletop Exercises Held", "exercises", "at_least", 2, 12, 0),
    ("Business Impact Analyses Updated", "analyses", "at_least", 10, 60, 0),
    ("Plan Maintenance Cost", "USD", "at_most", 20000, 400000, 0),
    ("Recovered Revenue", "USD", "at_least", 50000, 900000, 0),
    ("Data Restore Test Passes", "tests", "at_least", 30, 400, 0),
    ("Alternate Site Readiness Score", "points", "at_least", 60, 100, 0),
    ("Open Audit Findings", "findings", "at_most", 0, 12, 0),
    ("Training Hours Delivered", "hours", "at_least", 200, 4800, 0),
    ("Downtime Cost Avoided", "USD", "at_least", 10000, 250000, 0),
    ("Supplier Risk Assessments Completed", "assessments", "at_least", 15, 150, 0),
    ("Notification Test Failures", "failures", "at_most", 0, 10, 0),
    ("Failover Duration", "minutes", "at_most", 5, 120, 0),
    ("Policy attestation rate", "pct", "at_least", 80, 100, 1),
    ("Overtime spend", "USD", "at_most", 8000, 120000, 0),
    ("Customer Orders Fulfilled", "orders", "at_least", 1200, 48000, 0),
    ("Mean time to restore", "hours", "at_most", 1, 12, 1),
    ("Documents Past Review Date", "documents", "at_most", 0, 25, 0),
    ("Sites With Current Plans", "sites", "at_least", 8, 120, 0),
    ("Emergency Contact Records Verified", "records", "at_least", 500, 9000, 0),
    ("Critical applications with tested recovery", "applications", "at_least", 12, 140, 0),
    ("Late Corrective Actions", "actions", "at_most", 0, 15, 0),
]

CUES = {
    "at_least": ["minimum", "at least", "target floor"],
    "at_most": ["maximum", "at most", "not to exceed"],
}

OFFICES = ["Continuity Office", "Risk Operations", "Resilience Services", "Enterprise Preparedness"]
OWNERS = ["IT Ops", "Facilities", "Procurement", "HR", "Finance", "Security", "Logistics", "Legal"]
ANALYSTS = ["R. Alvarez", "J. Okafor", "M. Lindqvist", "T. Nakamura", "S. Brennan", "P. Duarte"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
SPANS = ["Jan-Mar", "Apr-Jun", "Jul-Sep", "Oct-Dec"]

NAME_FIRST = [
    "{name} ({P}) closed the period at {av}.",
    "{name} ended the period at {av} versus {P}.",
    "{name}: {P}; actual {av}.",
]
MID = [
    "For {name}, the plan stated {P}; the measured result was {av}.",
    "Operations logged {av} on {name} against {P}.",
    "Against {P}, the {name} line finished at {av}.",
]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def next(self, k):
        h = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).hexdigest()
        self.c += 1
        return int(h[:12], 16) % k

    def pick(self, lst):
        return lst[self.next(len(lst))]

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.next(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def is_large(p):
    return p[1] == "USD" or p[4] >= 1000


def numtxt(v, sc, comma):
    if sc == 10:
        w, f = divmod(v, 10)
    else:
        w, f = v, 0
    s = f"{w:,}" if comma else str(w)
    if f:
        s += f".{f}"
    return s


def numval(v, sc):
    if sc == 10:
        if v % 10:
            return v / 10
        return v // 10
    return v


def wu(o, txt, ctx):
    u = o["unit"]
    if u == "USD":
        return "$" + txt if ctx["dollar"] else txt + " USD"
    if u == "pct":
        return txt + " percent"
    return txt + " " + u


def cuep(cue, tv):
    if cue in ("minimum", "maximum", "target floor"):
        return f"a {cue} of {tv}"
    return f"{cue} {tv}"


def gen_date(r):
    return f"{2024 + r.next(3)}-{1 + r.next(12):02d}-{1 + r.next(28):02d}"


def gen_period(r):
    y = 2023 + r.next(4)
    k = r.next(7)
    if k == 0:
        return f"FY{y} Q{1 + r.next(4)}"
    if k == 1:
        return f"Q{1 + r.next(4)} {y}"
    if k == 2:
        return f"FY{y} H{1 + r.next(2)}"
    if k == 3:
        return f"{r.pick(MONTHS)} {y}"
    if k == 4:
        return f"Calendar Year {y}"
    if k == 5:
        return f"{r.pick(SPANS)} {y}"
    return f"FY{y} Q{1 + r.next(4)}"


def finance_line(r, ctx, style):
    spend = 20000 + r.next(480000)
    spend = spend // 100 * 100
    bud = spend + 1000 * (1 + r.next(60)) if r.next(3) else max(1000, spend - 1000 * (1 + r.next(20)))
    sp = numtxt(spend, 1, ctx["comma"])
    bu = numtxt(bud, 1, ctx["comma"])
    if style == 0:
        return f"Program spend YTD {sp} USD against an approved budget of {bu} USD."
    if style == 1:
        return f"Finance note: spend for the period was ${sp} versus a budget of ${bu}; vendor invoices INV-{1000 + r.next(9000)} were posted."
    return f"Budget line BCP-OPS: approved {bu} USD, committed {sp} USD."


def layout_table(r, period, objs, ctx):
    labels = {
        "obj": r.pick(["Objective", "KPI", "Measure", "Objective name"]),
        "rule": r.pick(["Limit type", "Rule", "Direction", "Basis"]),
        "tgt": r.pick(["Target", "Goal", "Tgt", "Threshold"]),
        "act": r.pick(["Actual", "Measured", "Act.", "Result"]),
        "code": r.pick(["Ref", "Code", "Obj ID"]),
        "unit": r.pick(["Unit", "UoM"]),
        "owner": r.pick(["Owner", "Lead", "Dept"]),
    }
    cols = r.shuffle(["obj", "rule", "tgt", "act"])
    use_code = r.next(2) == 0
    code_in_name = use_code and r.next(2) == 0
    use_unit = r.next(3) > 0
    use_owner = r.next(2) == 0
    extras = []
    if use_code and not code_in_name:
        extras.append("code")
    if use_unit:
        extras.append("unit")
    if use_owner:
        extras.append("owner")
    for e in extras:
        pos = r.next(len(cols) + 1)
        cols.insert(pos, e)

    def cell(o, key):
        if key == "obj":
            return f"{o['name']} ({o['code']})" if code_in_name else o["name"]
        if key == "rule":
            return o["cue"]
        if key in ("tgt", "act"):
            txt = o["tt"] if key == "tgt" else o["at"]
            if o["unit"] == "USD" and not use_unit and ctx["dollar"]:
                return "$" + txt
            return txt
        if key == "code":
            return o["code"]
        if key == "unit":
            return o["unit"]
        return o["owner"]

    pipes = r.next(2) == 0
    header = [labels[c] for c in cols]
    rows = [[cell(o, c) for c in cols] for o in objs]
    lines = []
    title = r.pick(["BUSINESS CONTINUITY PROGRAM - RESULTS REGISTER", "Objective tracking register",
                    "Continuity plan scorecard extract", "Operational results log"])
    lines.append(title)
    lines.append(r.pick(["Reporting period: {p}", "Period: {p}", "Period covered: {p}"]).format(p=period))
    lines.append(f"Plan ref: BCP-{ctx['ref']} | Prepared by {ctx['analyst']} | Office: {ctx['office']}")
    lines.append("")
    if pipes:
        lines.append("| " + " | ".join(header) + " |")
        lines.append("|" + "|".join(["---"] * len(header)) + "|")
        for row in rows:
            lines.append("| " + " | ".join(row) + " |")
    else:
        lines.append(" | ".join(header))
        for row in rows:
            lines.append(" | ".join(row))
    lines.append("")
    if r.next(2) == 0:
        lines.append(finance_line(r, ctx, r.next(3)))
    lines.append(r.pick([
        f"Source: incident tracker and backup console exports, reviewed {gen_date(r)}.",
        f"Figures as of the {gen_date(r)} data pull; open questions go to {ctx['analyst']}.",
        "Rows follow the order of the approved plan.",
    ]))
    return "\n".join(lines)


def layout_prose(r, period, objs, ctx):
    period_first = r.next(2) == 0
    sents = []
    if period_first:
        sents.append(r.pick([
            f"{period} review of the continuity program, prepared by the {ctx['office']}.",
            f"{period}: results summary notes from the {ctx['office']}.",
        ]))
    for k, o in enumerate(objs):
        tv = wu(o, o["tt"], ctx)
        av = wu(o, o["at"], ctx)
        P = cuep(o["cue"], tv)
        if k == 0 and not period_first:
            tpl = r.pick(NAME_FIRST)
        else:
            tpl = r.pick(NAME_FIRST + MID)
        sents.append(tpl.format(name=o["name"], P=P, av=av))
        x = r.next(6)
        if x == 0:
            sents.append(f"{o['owner']} owns the follow-up.")
        elif x == 1:
            sents.append(f"Data came from the {r.pick(['incident tracker', 'backup console', 'vendor portal', 'drill log'])}.")
    if r.next(2) == 0:
        sents.append(finance_line(r, ctx, 1 if r.next(2) else 0))
    if not period_first:
        sents.append(f"All figures above cover {period}.")
    sents.append(f"Plan reference BCP-{ctx['ref']}, reviewed on {gen_date(r)} by {ctx['analyst']}.")
    cut = max(1, len(sents) // 2)
    return " ".join(sents[:cut]) + "\n\n" + " ".join(sents[cut:])


def layout_packet(r, period, objs, ctx):
    use_code = r.next(2) == 0
    sep = r.pick([" - ", ": ", " | "])
    label = r.pick(["actual", "measured", "recorded", "result", "Act."])
    email = r.next(2) == 0

    def pre(o):
        return o["code"] + " " if use_code else ""

    charter = []
    for o in objs:
        tv = wu(o, o["tt"], ctx)
        charter.append(f"  {pre(o)}{o['name']}{sep}{o['cue']} {tv}")
    log = []
    for o in r.shuffle(objs):
        av = wu(o, o["at"], ctx)
        log.append(f"  {pre(o)}{o['name']}{sep}{label} {av}")
    fin = finance_line(r, ctx, r.next(3)) if r.next(3) > 0 else None
    parts = []
    if email:
        parts.append(f"From: {ctx['analyst']}\nSubject: Continuity objectives for {period}\n\nTargets as approved in plan BCP-{ctx['ref']}:\n" + "\n".join(charter))
        parts.append(f"From: Operations data desk\nSubject: Period figures\n\nMeasured results pulled on {gen_date(r)}:\n" + "\n".join(log))
        if fin:
            parts.append(f"From: Finance liaison\nSubject: Spend check\n\n{fin}")
        return "\n\n---\n\n".join(parts)
    total = 3 if fin else 2
    parts.append(f"=== DOC 1 of {total}: Objective charter, {period} ===\nPlan ref BCP-{ctx['ref']}, approved {gen_date(r)} by the steering committee ({ctx['office']}).\nObjectives and their limits:\n" + "\n".join(charter))
    parts.append(f"=== DOC 2 of {total}: Operations log extract ===\nPulled by {ctx['analyst']} from the tracking systems.\n" + "\n".join(log))
    if fin:
        parts.append(f"=== DOC 3 of {total}: Finance note ===\n{fin}")
    return "\n\n".join(parts)


def make(seed, i, salt):
    r = R(seed, i + 1000 * salt)
    period = gen_period(r)
    n = 1 if r.next(14) == 0 else 2 + r.next(5)
    pool = r.shuffle(POOL)
    sel = pool[:n]
    if r.next(2) == 0 and not any(is_large(p) for p in sel):
        for p in pool[n:]:
            if is_large(p):
                sel[0] = p
                break
    x = r.next(100)
    kind = "all" if x < 22 else ("none" if x < 42 else "partial")
    if n == 1 and kind == "partial":
        kind = "all" if r.next(2) else "none"
    if kind == "all":
        hits = [True] * n
    elif kind == "none":
        hits = [False] * n
    else:
        hits = [r.next(2) == 0 for _ in range(n)]
        hits[0] = True
        hits[1] = False
        hits = r.shuffle(hits)
    ctx = {
        "comma": r.next(2) == 0,
        "dollar": r.next(2) == 0,
        "ref": 1000 + r.next(9000),
        "analyst": r.pick(ANALYSTS),
        "office": r.pick(OFFICES),
    }
    base = 100 + r.next(800)
    objs = []
    facts_objs = []
    for k, (p, h) in enumerate(zip(sel, hits)):
        name, unit, dirn, lo, hi, dec = p
        sc = 10 if dec else 1
        t = lo * sc + r.next((hi - lo) * sc + 1)
        if unit == "USD":
            t = max(t // 100 * 100, lo)
        if dirn == "at_least" and t == 0:
            t = 1
        step = 50 if unit == "USD" else 1
        d = step * (1 + r.next(max(1, (t // 12) // step)))
        cap = 100 * sc if unit == "pct" else None
        if h:
            if r.next(10) < 3:
                a = t
            elif dirn == "at_least":
                a = t + d
            else:
                a = max(0, t - d)
        else:
            dd = step if r.next(10) < 4 else d
            a = max(0, t - dd) if dirn == "at_least" else t + dd
        if cap is not None and a > cap:
            a = cap
        cue = r.pick(CUES[dirn])
        o = {
            "name": name, "unit": unit, "cue": cue, "code": f"BC-{base + k}",
            "owner": r.pick(OWNERS),
            "tt": numtxt(t, sc, ctx["comma"]), "at": numtxt(a, sc, ctx["comma"]),
        }
        objs.append(o)
        facts_objs.append({"name": name, "target": numval(t, sc), "actual": numval(a, sc), "direction": dirn})
    layout = (i + seed) % 3
    if layout == 0:
        text = layout_table(r, period, objs, ctx)
    elif layout == 1:
        text = layout_prose(r, period, objs, ctx)
    else:
        text = layout_packet(r, period, objs, ctx)
    return text, {"period": period, "objectives": facts_objs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seen = set()
    for i in range(args.per_task):
        salt = 0
        while True:
            text, facts = make(args.seed, i, salt)
            key = " ".join(text.lower().split())
            if key not in seen:
                break
            salt += 1
        seen.add(key)
        row = {"id": f"d-s{args.seed}-t170-{i:02d}", "sample_no": 170, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
