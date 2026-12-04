import argparse
import hashlib
import json
import sys

STORES = ["Harbor Supply Co", "Lakeview Pharmacy", "Northgate Market Inc", "Riverbend Grocers", "Maple Street Foods", "Cedar Point Outfitters", "Summit Hardware Co", "Bayfront Electronics"]
PREFIXES = ["LPX", "LPR", "EXC", "RPT"]
KINDS = ["cash_variance", "void", "refund", "price_override"]
KIND_CUES = {
    "cash_variance": ["cash over/short", "drawer variance", "till variance", "cash short", "cash over"],
    "void": ["void", "voided transaction"],
    "refund": ["refund"],
    "price_override": ["price override", "manual price change"],
}
APPROVALS = ["manager", "self", "none", "not_required"]
APPROVAL_CUES = {
    "manager": ["manager approved", "mgr override", "approved by manager"],
    "self": ["self-approved", "cashier override"],
    "none": ["no approval", "unapproved", "none"],
    "not_required": ["n/a", "not required"],
}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def money(v, commas):
    if commas and v >= 1000:
        return f"${v:,.2f}"
    return f"${v:.2f}"


def build(seed, n):
    store = pick(STORES, seed, n, "store")
    prefix = pick(PREFIXES, seed, n, "pre")
    report_id = f"{prefix}-{1000 + h(seed, n, 'rid') % 90000}"
    tol = round(1 + (h(seed, n, "tol") % 80) / 4.0, 2)
    inv = round(tol + 5 + (h(seed, n, "inv") % 400) / 4.0, 2)
    appr = round(inv + 10 + (h(seed, n, "apl") % 800) / 2.0, 2)
    count = 3 + h(seed, n, "cnt") % 4
    entries = []
    for i in range(count):
        kind = pick(KINDS, seed, n, f"k{i}")
        if kind == "cash_variance":
            amt = round((h(seed, n, f"a{i}") % 6000) / 100.0 + 0.5, 2)
            if i == 0:
                amt = round(tol, 2)
            appr_v = "not_required"
        else:
            amt = round((h(seed, n, f"a{i}") % 200000) / 100.0 + 1, 2)
            if i == 1:
                amt = round(appr, 2)
            appr_v = pick(APPROVALS[:3], seed, n, f"p{i}")
        entries.append({"ref": f"R{n % 9 + 1}-{100 + i + 1:04d}", "kind": kind, "amount": amt, "approval": appr_v})
    return {
        "store": store,
        "report_id": report_id,
        "cash_tolerance": tol,
        "investigate_limit": inv,
        "approval_limit": appr,
        "entries": entries,
    }


def verdict(e, f):
    if e["kind"] == "cash_variance":
        if e["amount"] <= f["cash_tolerance"]:
            return "compliant"
        if e["amount"] > f["investigate_limit"]:
            return "investigate"
        return "document_variance"
    if e["amount"] > f["approval_limit"] and e["approval"] not in ("manager",):
        return "missing_approval"
    if e["amount"] > f["approval_limit"]:
        return "compliant"
    if e["approval"] == "none":
        return "missing_approval"
    return "compliant"


def render(f, seed, n):
    style = h(seed, n, "style") % 3
    commas = h(seed, n, "com") % 2 == 0
    lines = []
    if style == 0:
        lines.append(f"{f['store']} loss prevention exception report {f['report_id']}")
        lines.append(f"Policy: cash over/short tolerance {money(f['cash_tolerance'], commas)}; investigate above {money(f['investigate_limit'], commas)}; approval required above {money(f['approval_limit'], commas)}.")
        lines.append("Rows:")
        for e in f["entries"]:
            kc = pick(KIND_CUES[e["kind"]], seed, n, e["ref"])
            ac = pick(APPROVAL_CUES[e["approval"]], seed, n, e["ref"] + "a")
            lines.append(f"- {e['ref']} | {kc} | {money(e['amount'], commas)} | {ac}")
    elif style == 1:
        lines.append(f"Store exception packet for {f['store']} (report {f['report_id']}).")
        lines.append(f"Cash limits: tolerance {money(f['cash_tolerance'], commas)}, investigation threshold {money(f['investigate_limit'], commas)}. The manager approval limit is {money(f['approval_limit'], commas)}.")
        for e in f["entries"]:
            kc = pick(KIND_CUES[e["kind"]], seed, n, e["ref"] + "x")
            ac = pick(APPROVAL_CUES[e["approval"]], seed, n, e["ref"] + "y")
            lines.append(f"Row {e['ref']} shows a {kc} of {money(e['amount'], commas)}, status {ac}.")
    else:
        lines.append(f"Report {f['report_id']} | {f['store']}")
        lines.append("ref | type | amount | approval")
        for e in f["entries"]:
            kc = pick(KIND_CUES[e["kind"]], seed, n, e["ref"] + "t")
            ac = pick(APPROVAL_CUES[e["approval"]], seed, n, e["ref"] + "u")
            lines.append(f"{e['ref']} | {kc} | {money(e['amount'], commas)} | {ac}")
        lines.append(f"Tolerance {money(f['cash_tolerance'], commas)} / investigate {money(f['investigate_limit'], commas)} / approval {money(f['approval_limit'], commas)}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        f = build(a.seed, n)
        inp = render(f, a.seed, n)
        row = {
            "id": f"d-s{a.seed}-s0068-{n:02d}",
            "sample_no": 68,
            "input": inp,
            "facts": f,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
