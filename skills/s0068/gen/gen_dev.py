#!/usr/bin/env python3
"""Development case generator for family s0068 (loss prevention exception review)."""
import argparse
import hashlib
import json
import sys

NAMES = ["Dana Whitfield", "Omar Reyes", "Lena Park", "Ivan Cole", "Marta Nguyen",
         "Priya Raman", "Tomas Ilic", "Grace Okafor", "Felix Brandt", "Noor Haddad"]
REGISTERS = ["Register 1", "Register 2", "Register 3", "Register 4", "Front Lane 2", "Express Lane 5"]
TYPES = ["void", "refund", "discount_override", "no_sale"]
TYPE_LABEL = {"void": "Void", "refund": "Refund", "discount_override": "Discount Override", "no_sale": "No Sale"}
APPROVE_CUE = {"yes": "Approved by manager", "no": "No manager approval"}
TASK_STATEMENT = ("Review loss prevention exception reports and cash discrepancies to ensure adherence "
                  "to guidelines.")


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def money(x, commas):
    if commas and abs(x) >= 1000:
        return f"{x:,.2f}"
    return f"{x:.2f}"


def build_facts(seed, n):
    tol = pick([2.5, 5.0, 3.0, 10.0], seed, n, "tol")
    esc = pick([10.0, 20.0, 25.0, 50.0], seed, n, "esc")
    appr = pick([50.0, 100.0, 150.0, 250.0], seed, n, "appr")
    limits = {t: 1 + (h(seed, n, "lim" + t) % 5) for t in TYPES}
    k = 1 + h(seed, n, "nex") % 4
    exceptions = []
    used = set()
    for i in range(k):
        assoc = pick(NAMES, seed, n, f"as{i}")
        typ = pick(TYPES, seed, n, f"ty{i}")
        if (assoc, typ) in used:
            continue
        used.add((assoc, typ))
        cnt = 1 + h(seed, n, f"c{i}") % (limits[typ] + 3)
        if typ == "no_sale":
            amt = 0.0
        else:
            amt = round(20 + (h(seed, n, f"a{i}") % 30000) / 100.0, 2)
        appr_flag = pick(["yes", "no"], seed, n, f"ap{i}")
        exceptions.append({"associate": assoc, "exception_type": typ, "count": cnt,
                           "total_amount": amt, "approved": appr_flag})
    nd = 1 + h(seed, n, "nd") % 3
    drawers = []
    for i in range(nd):
        reg = REGISTERS[(h(seed, n, f"r{i}") % len(REGISTERS))]
        exp = round(500 + (h(seed, n, f"e{i}") % 150000) / 100.0, 2)
        delta = [0.0, -tol, tol, -(esc + 1.25), esc + 2.5, -1.75, 3.10][h(seed, n, f"d{i}") % 7]
        drawers.append({"register": reg, "expected_cash": exp,
                        "counted_cash": round(exp + delta, 2)})
    return {"cash_tolerance": tol, "cash_escalation": esc, "approval_threshold": appr,
            "count_limits": limits, "exceptions": exceptions, "drawers": drawers}


def render(seed, n, f):
    commas = h(seed, n, "comma") % 2 == 0
    layout = h(seed, n, "layout") % 3
    lines = []
    lines.append("STORE LOSS PREVENTION PACKET")
    lines.append(f"Guideline: cash over/short tolerance ${money(f['cash_tolerance'], False)}; "
                 f"drawer variance above ${money(f['cash_escalation'], False)} must be escalated.")
    lines.append(f"Guideline: exception rows with total above ${money(f['approval_threshold'], commas)} need manager approval.")
    lim = f["count_limits"]
    lines.append(f"Guideline: max per associate per shift - voids {lim['void']}, refunds {lim['refund']}, "
                 f"discount overrides {lim['discount_override']}, no sales {lim['no_sale']}.")
    lines.append("")
    lines.append("POS exception report:")
    for e in f["exceptions"]:
        amt = money(e["total_amount"], commas)
        if layout == 0:
            lines.append(f"  {e['associate']} | {TYPE_LABEL[e['exception_type']]} | count {e['count']} | "
                         f"total ${amt} | {APPROVE_CUE[e['approved']]}")
        elif layout == 1:
            lines.append(f"{e['associate']} had {e['count']} {TYPE_LABEL[e['exception_type']].lower()} "
                         f"exception(s) totaling ${amt}. {APPROVE_CUE[e['approved']]}.")
        else:
            lines.append(f"- Associate {e['associate']}: {TYPE_LABEL[e['exception_type']]}, qty {e['count']}, "
                         f"amount {amt}; {APPROVE_CUE[e['approved']]}")
    lines.append("")
    lines.append("Cash count log:")
    for d in f["drawers"]:
        lines.append(f"{d['register']}: expected {money(d['expected_cash'], commas)}, "
                     f"counted {money(d['counted_cash'], commas)}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        f = build_facts(a.seed, n)
        row = {"id": f"d-s{a.seed}-t68-{n:02d}", "sample_no": 68,
               "input": render(a.seed, n, f), "facts": f}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
