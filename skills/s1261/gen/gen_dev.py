import argparse
import hashlib
import json

FAMILY = "s1261"
TASK_SN = 1261

FIRST = ["Dana", "Marcus", "Priya", "Tomas", "Lena", "Omar", "Grace", "Ibrahim", "Mei", "Samuel", "Noor", "Felix"]
LAST = ["Whitfield", "Oyelaran", "Ferreira", "Nakamura", "Brennan", "Haddad", "Kowalski", "Mensah", "Lindqvist", "Ortega", "Chen", "Adeyemi"]

STANDARD_CUES = {
    "strict": ["strict standard", "strict criteria"],
    "standard": ["standard criteria", "standard policy"],
}

LATE_TPL = [
    "Late payments (90+ days, last 24 months): {v}",
    "90-day late count: {v}",
    "Payments 90 or more days late in the last 24 months: {v}",
]
MISS_TPL = [
    "Missed payments, last 12 months: {v}",
    "Missed payments (12m): {v}",
    "Count of missed payments in the past year: {v}",
]
UTIL_TPL = [
    "Revolving utilization: {v}",
    "Revolving credit utilization stands at {v}",
    "Utilization ratio on revolving lines: {v}",
]
HIST_TPL = [
    "Credit history on file: {v} months",
    "Months of history: {v}",
    "Age of file: {v} months",
]
DERO_TPL = [
    "Derogatory marks (public records/collections): {v}",
    "Derogatory public records and collections on file: {v}",
    "Count of derogatory items: {v}",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_util(v):
    return f"{v:.1f}%" if (h(0, 0, str(v)) % 2 == 0) else f"{v:.1f} percent"


def build(seed, n):
    r = lambda k, m: h(seed, n, k) % m
    name = f"{FIRST[r('f', len(FIRST))]} {LAST[r('l', len(LAST))]}"
    std = "strict" if r("std", 2) == 0 else "standard"
    cues = STANDARD_CUES[std]
    cue = cues[r("cue", len(cues))]
    late = r("late", 5)
    miss = r("miss", 4)
    util = round(10 + r("util", 9000) / 100.0, 1)
    hist = 6 + r("hist", 180)
    dero = r("dero", 3)

    # Decision logic (mirrors answer key).
    late_lim = 1 if std == "strict" else 2
    miss_lim = 0 if std == "strict" else 1
    util_lim = 35.0 if std == "strict" else 60.0
    hist_min = 24 if std == "strict" else 12
    if late > late_lim:
        reason = "late_payments_exceed_limit"
    elif miss > miss_lim:
        reason = "missed_payments_exceed_limit"
    elif util > util_lim:
        reason = "utilization_too_high"
    elif hist < hist_min:
        reason = "insufficient_history"
    elif dero > 0:
        reason = "derogatory_marks_present"
    else:
        reason = "meets_standard"

    # Build the document, varying surface form.
    k = r("tpl", 3)
    name_first = r("nf", 2) == 0
    thousands = hist >= 1000  # not reached often, kept for form variety
    lines = []
    lines.append(LATE_TPL[k].format(v=late))
    lines.append(MISS_TPL[r("mt", 3)].format(v=miss))
    lines.append(UTIL_TPL[r("ut", 3)].format(v=fmt_util(util)))
    lines.append(HIST_TPL[r("ht", 3)].format(v=hist))
    lines.append(DERO_TPL[r("dt", 3)].format(v=dero))
    if r("ord", 2) == 0:
        lines.reverse()
    body = "\n".join(lines)
    standard_line = f"Apply the {cue} for this decision."
    head = f"Credit record for {name}." if name_first else f"Applicant review. Customer: {name}."
    text = f"{head}\n{body}\n{standard_line}\nDecide whether to approve new credit."

    facts = {
        "customer_name": name,
        "late_payments_90d": late,
        "missed_payments_12m": miss,
        "utilization_pct": util,
        "months_history": hist,
        "derogatory_marks": dero,
        "standard": std,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SN}-{n:02d}",
            "sample_no": TASK_SN,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
