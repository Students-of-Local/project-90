import argparse
import hashlib
import json

PROGRAMS_A = ["Harbor Supply Co", "Northgate Freight", "Lakeview Medical Group", "Cedar Ridge Foods",
              "Bluewater Logistics", "Summit Credit Union", "Ironwood Energy", "Pinecrest Hospital",
              "Meridian Telecom", "Alder Point Insurance", "Stonebridge Retail", "Copperline Utilities",
              "Falcon Mills", "Redfern Pharma", "Oakhaven Bank", "Tidewater Shipping"]
PROGRAMS_B = ["Continuity", "Continuity Program", "Resilience Program", "Business Continuity"]
OWNERS = ["R. Okafor", "M. Lindqvist", "T. Brennan", "S. Adeyemi", "K. Moreau", "J. Tanaka", "P. Varga", "L. Haddad"]
SITES = ["Dayton DC", "Tampa hub", "Reno annex", "Leeds office", "Porto site", "Ghent campus"]

POOL_OP = [("Core platform uptime", "pct"), ("Order portal availability", "pct"),
           ("Alternate site availability", "pct"), ("Failover drill count", "count"),
           ("Tabletop drill completion", "count"), ("Backup recovery tests passed", "count"),
           ("Closed incident reviews", "count")]
POOL_FIN = [("Vendor cost avoidance", "usd"), ("Insurance premium savings", "usd"),
            ("Protected revenue retained", "usd"), ("Contingency budget reserve held", "usd"),
            ("Standby contract savings", "usd"), ("Grant revenue secured", "usd")]
STAT = ["exceeded", "met", "missed"]
CUES = {"met": ["met target", "on target"], "exceeded": ["exceeded", "above target"],
        "missed": ["missed", "below target"]}


class R:
    def __init__(self, seed, n):
        self.seed, self.n, self.k = seed, n, 0

    def int(self, m):
        self.k += 1
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.k}".encode()).digest()
        return int.from_bytes(d[:8], "big") % m

    def choice(self, lst):
        return lst[self.int(len(lst))]


def num(v, unit, comma, sign):
    if unit == "pct":
        return f"{v:.1f}"
    s = f"{v:,}" if (comma and v >= 1000) else str(v)
    if unit == "usd" and sign:
        s = "$" + s
    return s


def vs(v, o, comma, sign, prose):
    s = num(v, o["unit"], comma, sign)
    if prose:
        if o["unit"] == "pct":
            return s + " percent"
        if o["unit"] == "usd" and not sign:
            return s + " dollars"
    return s


def date(r):
    return f"20{23 + r.int(4)}-{1 + r.int(12):02d}-{1 + r.int(28):02d}"


def make_objectives(r):
    k = 2 + r.int(4)
    ops = list(POOL_OP)
    fins = list(POOL_FIN)
    chosen = [ops.pop(r.int(len(ops))), fins.pop(r.int(len(fins)))]
    rest = ops + fins
    while len(chosen) < k:
        chosen.append(rest.pop(r.int(len(rest))))
    keyed = sorted(chosen, key=lambda x: r.int(1000))
    base = r.int(3)
    objs = []
    for j, (name, unit) in enumerate(keyed):
        kind = "operational" if (name, unit) in POOL_OP else "financial"
        s = STAT[(base + j) % 3]
        if r.int(4) == 0:
            s = r.choice(STAT)
        if unit == "pct":
            t = round(99.0 + 0.1 * r.int(7), 1)
            d = 0.1 * (1 + r.int(3))
            a = t if s == "met" else (round(t + d, 1) if s == "exceeded" else round(t - d, 1))
        elif unit == "count":
            t = 6 + r.int(35)
            d = 1 + r.int(4)
            a = t if s == "met" else (t + d if s == "exceeded" else t - d)
        else:
            t = 500 * (40 + r.int(1800))
            p = 2 + r.int(13)
            d = max(500, int(round(t * p / 100 / 500)) * 500)
            a = t if s == "met" else (t + d if s == "exceeded" else t - d)
        objs.append({"name": name, "kind": kind, "unit": unit, "target": t, "actual": a,
                     "status": s, "phrase": CUES[s][r.int(2)], "owner": r.choice(OWNERS)})
    return objs


def table_doc(r, program, period, objs, pf, comma, sign):
    tl, al, sl = r.choice([("Target", "Actual", "Records status"), ("Goal", "Reported", "Status per records"),
                           ("Tgt", "Act.", "Records note")])
    cols = [
        ("Ref", lambda j, o: f"OBJ-{j + 1}"),
        ("Objective", lambda j, o: o["name"]),
        ("Owner", lambda j, o: o["owner"]),
        (tl, lambda j, o: vs(o["target"], o, comma, sign, False)),
        (al, lambda j, o: vs(o["actual"], o, comma, sign, False)),
        ("Unit", lambda j, o: {"pct": "%", "count": "count", "usd": "USD"}[o["unit"]]),
        (sl, lambda j, o: o["phrase"]),
    ]
    if r.int(2):
        cols = [cols[1], cols[0], cols[5], cols[4], cols[3], cols[2], cols[6]]
    else:
        cols = [cols[0], cols[1], cols[2], cols[3], cols[4], cols[5], cols[6]]
    if pf:
        first = f"{program} - objectives register"
    else:
        first = f"Objectives register for the continuity file of {program}, issued to the steering group"
    pl = r.choice(["Reporting period", "Period"])
    lines = [first, f"{pl}: {period}", f"Register ref: BCP-{1000 + r.int(9000)}", ""]
    lines.append("| " + " | ".join(c[0] for c in cols) + " |")
    lines.append("|" + "---|" * len(cols))
    for j, o in enumerate(objs):
        lines.append("| " + " | ".join(c[1](j, o) for c in cols) + " |")
    lines.append("")
    lines.append(f"Source extracts: ops log OL-{100 + r.int(900)}, finance ledger GL-{100 + r.int(900)}. "
                 f"Prepared by {r.choice(OWNERS)} on {date(r)}.")
    return "\n".join(lines)


def prose_doc(r, program, period, objs, pf, comma, sign):
    tl = r.choice(["target", "goal"])
    parts = []
    if pf:
        parts.append(f"{program} closed out {period} with the results below against its plan.")
    else:
        parts.append(f"This write-up covers {period} for {program}, drawn from the site logs and the finance ledger.")
    off = r.int(3)
    for j, o in enumerate(objs):
        t = vs(o["target"], o, comma, sign, True)
        a = vs(o["actual"], o, comma, sign, True)
        n, ph = o["name"], o["phrase"]
        v = (j + off) % 3
        if v == 0:
            parts.append(f"{n} carried a {tl} of {t}; the log shows {a}, and the records mark it as {ph}.")
        elif v == 1:
            parts.append(f"For {n}, the plan set {t} as the {tl} and the period closed at {a}, noted in the records as {ph}.")
        else:
            parts.append(f"Against a {tl} of {t}, {n} came in at {a} ({ph} per the review).")
    parts.append(f"Figures were compiled by {r.choice(OWNERS)} from the logs at {r.choice(SITES)} "
                 f"under change ticket CR-{1000 + r.int(9000)} and signed off on {date(r)}.")
    return " ".join(parts)


def packet_doc(r, program, period, objs, pf, comma, sign):
    ref = f"PK-{100 + r.int(900)}"
    tl = r.choice(["target", "goal", "plan value"])
    al = r.choice(["actual", "recorded", "result"])
    out = []
    out.append(f"{program} - continuity packet {ref}" if pf else f"Continuity packet {ref}")
    out.append("")
    out.append("=== Document 1: Plan extract ===")
    out.append(f"Program: {program}")
    out.append(f"Period: {period}")
    out.append("Objectives:")
    for j, o in enumerate(objs):
        out.append(f" {j + 1}. {o['name']} - {tl} {vs(o['target'], o, comma, sign, True)}")
    out.append("")
    out.append("=== Document 2: Operations and finance log ===")
    for o in objs:
        out.append(f"{date(r)} | {r.choice(SITES)} | {o['name']}: {al} {vs(o['actual'], o, comma, sign, True)} "
                   f"(entry LG-{1000 + r.int(9000)})")
    out.append("")
    out.append("=== Document 3: Review memo ===")
    out.append(f"From: {r.choice(OWNERS)}  Date: {date(r)}")
    out.append("Status noted in the records:")
    for o in objs:
        out.append(f"- {o['name']}: {o['phrase']}")
    return "\n".join(out)


def build(seed, n):
    r = R(seed, n)
    program = r.choice(PROGRAMS_A) + " " + r.choice(PROGRAMS_B)
    y = 2023 + r.int(4)
    form = r.int(4)
    if form in (0, 1):
        period = f"FY{y} Q{1 + r.int(4)}"
    elif form == 2:
        period = f"Q{1 + r.int(4)} {y}"
    else:
        period = f"{y} H{1 + r.int(2)}"
    objs = make_objectives(r)
    pf = r.int(2) == 0
    comma = r.int(2) == 0
    sign = r.int(2) == 0
    layout = (n + seed) % 3
    if layout == 0:
        text = table_doc(r, program, period, objs, pf, comma, sign)
    elif layout == 1:
        text = prose_doc(r, program, period, objs, pf, comma, sign)
    else:
        text = packet_doc(r, program, period, objs, pf, comma, sign)
    fo = []
    for o in objs:
        t, a = o["target"], o["actual"]
        if o["unit"] == "pct":
            t, a = float(f"{t:.1f}"), float(f"{a:.1f}")
        fo.append({"name": o["name"], "kind": o["kind"], "target": t, "actual": a,
                   "status_cue": o["status"]})
    facts = {"program": program, "period": period, "objectives": fo}
    return {"id": f"d-s{seed}-t170-{n:02d}", "sample_no": 170, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    for n in range(args.per_task):
        print(json.dumps(build(args.seed, n)))


if __name__ == "__main__":
    main()
