import argparse
import hashlib
import json
import sys

SAMPLE_NO = 88

FIRST = ["Harbor", "Cedar Ridge", "Northfield", "Bluewater", "Maple Hollow", "Summit", "Larkspur",
         "Redstone", "Pinecrest", "Alder Creek", "Westbrook", "Copperfield", "Stonebridge",
         "Willow Bend", "Fairmont", "Kestrel", "Oakmont"]
SECOND = ["Supply Co", "Utilities", "Transit Authority", "Water District", "Health Partners",
          "Foods LLC", "Housing Authority", "Logistics Inc", "Power Cooperative", "School District",
          "Medical Group", "Manufacturing Co"]
RESERVE_NAMES = ["Operating Reserve", "Debt Service Reserve", "Capital Replacement Reserve",
                 "Rate Stabilization Reserve", "Insurance Reserve", "Liquidity Reserve",
                 "Bond Reserve", "Emergency Reserve", "Working Capital Reserve", "Pension Reserve"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
SOURCES = ["bond indenture", "state treasury regulation", "grant agreement", "board investment policy",
           "regulator filing rules"]

CUES = {
    "meets": ["equal to the minimum", "at the minimum", "meets minimum"],
    "below": ["below minimum", "shortfall", "under the minimum"],
    "exceeds": ["above minimum", "exceeds minimum", "surplus"],
}
CF_CUES = {
    "in_compliance": ["in compliance", "covenant met"],
    "out_of_compliance": ["out of compliance", "covenant breach"],
}


class Rng:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.i = 0

    def raw(self):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.i}".encode()).digest()
        self.i += 1
        return int.from_bytes(d[:8], "big")

    def int(self, a, b):
        return a + self.raw() % (b - a + 1)

    def choice(self, lst):
        return lst[self.raw() % len(lst)]

    def flag(self, num, den):
        return self.raw() % den < num

    def shuffle(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.raw() % (i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def cap(s):
    return s[0].upper() + s[1:]


def make_money(comma, dollar):
    def m(v):
        s = f"{abs(v):,}" if comma else str(abs(v))
        if v < 0:
            return "-" + s
        return ("$" + s) if dollar else s
    return m


def build(seed, n):
    R = Rng(seed, n)
    entity = R.choice(FIRST) + " " + R.choice(SECOND)
    yr = R.int(2023, 2026)
    pk = R.int(0, 3)
    if pk == 0:
        period = f"FY{yr} Q{R.int(1, 4)}"
    elif pk == 1:
        period = f"Q{R.int(1, 4)} {yr}"
    elif pk == 2:
        period = f"H{R.int(1, 2)} FY{yr}"
    else:
        period = f"{R.choice(MONTHS)} {yr}"

    k = R.choice([1, 2, 3, 4, 2, 3])
    names = R.shuffle(RESERVE_NAMES)[:k]
    all_ok = (n + seed) % 5 == 1
    mode = (n + seed) % 4
    if all_ok:
        mode = 1 + (n % 2)

    res = []
    for j, name in enumerate(names):
        if all_ok:
            status = ["meets", "exceeds"][(n + j) % 2]
        else:
            status = ["meets", "below", "exceeds"][(n + j + seed) % 3]
        unit = R.choice([500, 1000, 5000, 10000])
        req = unit * R.int(20, 400)
        delta = R.choice([1, 100, 500, 2500, 10000, max(1, (req // 20) // 100 * 100)])
        if delta >= req:
            delta = 1
        if status == "meets":
            bal = req
        elif status == "below":
            bal = req - delta
        else:
            bal = req + delta
        off = R.choice([-6, -4, -3, -2, -1, 1, 2, 3, 5])
        prior = bal + off * unit
        if prior <= 0:
            prior = bal + unit
        if prior == bal:
            prior = bal + unit
        cue = R.choice(CUES[status])
        res.append({"name": name, "balance": bal, "required_minimum": req, "status": status,
                    "cue": cue, "prior": prior})

    floor = 1000 * R.int(40, 900)
    cdelta = R.choice([1, 500, 2000, 15000, max(1, floor // 10)])
    if mode == 0:
        net = floor - cdelta
        if R.flag(1, 3):
            net = -1000 * R.int(5, 150)
    elif mode == 1:
        net = floor
    elif mode == 2:
        net = floor + cdelta
    else:
        net = floor - 1
    comp = "in_compliance" if net >= floor else "out_of_compliance"
    sup = 1000 * R.int(100, 900)
    pay = 1000 * R.int(80, 600)
    oth = 1000 * R.int(10, 150)
    rec = net + sup + pay + oth
    capex = 1000 * R.int(20, 300)
    cf_cue = R.choice(CF_CUES[comp])

    ctx = {
        "R": R,
        "entity": entity,
        "period": period,
        "res": res,
        "net": net,
        "floor": floor,
        "comp": comp,
        "cf_cue": cf_cue,
        "sup": sup, "pay": pay, "oth": oth, "rec": rec, "capex": capex,
        "entity_first": R.flag(1, 2),
        "m": make_money(R.flag(1, 2), R.flag(1, 3)),
        "bal_lbl": R.choice(["ending balance", "closing balance", "balance on hand", "bal."]),
        "min_lbl": R.choice(["required minimum", "regulatory minimum", "min. required", "minimum required"]),
        "net_lbl": R.choice(["net cash from operating activities", "net operating cash flow",
                             "net operating CF"]),
        "floor_lbl": R.choice(["covenant floor", "minimum net operating cash flow", "required floor"]),
        "show_prior": R.flag(1, 2),
        "show_capex": R.flag(1, 2),
    }
    layout = (n + seed) % 3
    if layout == 0:
        text = layout_table(ctx)
    elif layout == 1:
        text = layout_prose(ctx)
    else:
        text = layout_packet(ctx)

    facts = {
        "entity": entity,
        "period": period,
        "reserves": [{"name": r["name"], "balance": r["balance"],
                      "required_minimum": r["required_minimum"], "status": r["status"]} for r in res],
        "cash_flow": {"net_operating": net, "compliance_floor": floor, "compliance": comp},
    }
    return text, facts


def layout_table(c):
    R = c["R"]
    m = c["m"]
    sep = R.choice([" | ", " | ", "\t"])
    lines = []
    if c["entity_first"]:
        lines.append(f"{c['entity']} - treasury monitoring packet")
    else:
        lines.append("Treasury monitoring packet")
        lines.append(f"Prepared for the Controller of {c['entity']}")
    lines.append(f"{R.choice(['Reporting period', 'Period'])}: {c['period']}")
    lines.append("Source: treasury workbook export; minimums per regulator and board schedules.")
    lines.append("")
    lines.append("RESERVE SCHEDULE")
    cols = [(cap(c["bal_lbl"]), lambda r: m(r["balance"])),
            (cap(c["min_lbl"]), lambda r: m(r["required_minimum"])),
            ("Reviewer status", lambda r: r["cue"])]
    if c["show_prior"]:
        cols.append(("Prior-quarter balance", lambda r: m(r["prior"])))
    cols = R.shuffle(cols)
    lines.append(sep.join([R.choice(["Fund", "Reserve"])] + [h for h, _ in cols]))
    for r in c["res"]:
        lines.append(sep.join([r["name"]] + [f(r) for _, f in cols]))
    lines.append("")
    lines.append("OPERATING CASH FLOW")
    floor_first = R.flag(1, 3)
    floor_line = f"{cap(c['floor_lbl'])}{sep}{m(c['floor'])}"
    if floor_first:
        lines.append(floor_line)
    lines.append(f"Cash receipts from customers{sep}{m(c['rec'])}")
    lines.append(f"Supplier payments{sep}{m(-c['sup'])}")
    lines.append(f"Payroll and benefits{sep}{m(-c['pay'])}")
    lines.append(f"Debt interest and fees{sep}{m(-c['oth'])}")
    lines.append(f"{cap(c['net_lbl'])}{sep}{m(c['net'])}")
    if not floor_first:
        lines.append(floor_line)
    lines.append(f"Covenant test result{sep}{c['cf_cue']}")
    if c["show_capex"]:
        lines.append(f"Capital expenditures (investing, excluded from operating){sep}{m(c['capex'])}")
    return "\n".join(lines)


def layout_prose(c):
    R = c["R"]
    m = c["m"]
    if c["entity_first"]:
        intro = f"{c['entity']} closed {c['period']} with the reserve and cash flow positions described below."
    else:
        intro = f"This treasury monitoring note covers {c['entity']} for {c['period']}."
    parts = [intro, ""]
    sents = []
    for r in c["res"]:
        v = R.int(0, 2)
        bl, ml = c["bal_lbl"], c["min_lbl"]
        if v == 0:
            s = f"{r['name']} - {bl} {m(r['balance'])}, {ml} {m(r['required_minimum'])}; status noted: {r['cue']}."
        elif v == 1:
            s = (f"For {r['name']}, the {bl} was {m(r['balance'])} and the {ml} is "
                 f"{m(r['required_minimum'])}; status noted: {r['cue']}.")
        else:
            s = (f"The {r['name']} reports {bl} of {m(r['balance'])} versus a {ml} of "
                 f"{m(r['required_minimum'])}, which treasury marks as {r['cue']}.")
        if c["show_prior"]:
            s += f" Last quarter it held {m(r['prior'])}."
        sents.append(s)
    parts.append("Reserves. " + " ".join(sents))
    parts.append("")
    cf = (f"Cash flow. Customer receipts were {m(c['rec'])}, supplier payments {m(c['sup'])}, "
          f"payroll {m(c['pay'])} and interest and fees {m(c['oth'])}. "
          f"The {c['net_lbl']} was {m(c['net'])}. ")
    cf += f"The loan agreement sets a {c['floor_lbl']} of {m(c['floor'])}; covenant test: {c['cf_cue']}."
    if c["show_capex"]:
        cf += f" Capital expenditures of {m(c['capex'])} are investing items and are excluded from operating cash flow."
    parts.append(cf)
    return "\n".join(parts)


def layout_packet(c):
    R = c["R"]
    m = c["m"]
    out = []
    if c["entity_first"]:
        out.append(f"{c['entity']} treasury monitoring packet, {c['period']}")
        out.append("")
        d1 = ["=== MEMO 1 - Cover note ===",
              "To: Controller. Attached are the reserve ledger extract, the requirements schedule, "
              "the cash flow extract and the compliance officer notes."]
    else:
        d1 = ["=== MEMO 1 - Cover note ===",
              f"To: Controller. Re: {c['entity']}, {c['period']} monitoring packet. Attached are the "
              "reserve ledger extract, the requirements schedule, the cash flow extract and the "
              "compliance officer notes."]
    d2 = ["=== DOC 2 - Reserve ledger extract (period end) ==="]
    for r in c["res"]:
        s = f"{r['name']}: {c['bal_lbl']} {m(r['balance'])}"
        if c["show_prior"]:
            s += f"; prior quarter {m(r['prior'])}"
        d2.append(s)
    d3 = ["=== DOC 3 - Requirements schedule ==="]
    for r in c["res"]:
        d3.append(f"{r['name']}: {c['min_lbl']} {m(r['required_minimum'])} (source: {R.choice(SOURCES)})")
    d4 = ["=== DOC 4 - Cash flow extract ===",
          f"Receipts from customers {m(c['rec'])}",
          f"Supplier payments {m(c['sup'])}",
          f"Payroll and benefits {m(c['pay'])}",
          f"Interest and fees {m(c['oth'])}",
          f"{cap(c['net_lbl'])}: {m(c['net'])}",
          f"Loan agreement requirement - {c['floor_lbl']}: {m(c['floor'])}"]
    if c["show_capex"]:
        d4.append(f"Capital expenditures (investing, not operating): {m(c['capex'])}")
    d5 = ["=== DOC 5 - Compliance officer notes ==="]
    for r in c["res"]:
        d5.append(f"{r['name']}: {r['cue']}")
    d5.append(f"Operating cash flow test: {c['cf_cue']}")
    docs = [d2, d3, d4, d5]
    if R.flag(1, 2):
        docs = [d3, d2, d4, d5]
    if R.flag(1, 3):
        docs = [d5] + [d for d in docs if d is not d5]
    docs = [d1] + docs
    out.append("\n\n".join("\n".join(d) for d in docs))
    return "\n".join(out)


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
            continue
        seen.add(key)
        row = {"id": f"d-s{a.seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO,
               "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
