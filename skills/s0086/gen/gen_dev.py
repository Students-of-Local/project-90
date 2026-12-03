#!/usr/bin/env python3
"""Development case generator for family s0086.

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
No expected answers are emitted; the answer key computes them from facts.
"""
import argparse
import hashlib
import json
import sys

SAMPLE_NO = 86

PROPERTIES = [
    "Harbor View Inn", "Cedar Hollow Lodge", "Maple Court Hotel",
    "Riverbend Suites", "Northgate Motor Lodge", "Silver Pine Resort",
    "Lakeside Mews", "Oak Terrace Inn",
]
PERIODS = [
    "March 2026", "Q2 2025", "April 2026", "Week 14 2026",
    "June 2025", "Q4 2025",
]
METHOD_WORDS = {
    "card": ["card", "visa", "mastercard"],
    "cash": ["cash"],
    "check": ["check", "cheque"],
    "bank_transfer": ["transfer", "wire", "ach"],
}
CATEGORY_WORDS = {
    "housekeeping": ["housekeeping", "laundry", "linen"],
    "maintenance": ["maintenance", "repair"],
    "utilities": ["utility", "electric", "water"],
    "supplies": ["supplies", "amenities"],
}
METHODS = list(METHOD_WORDS.keys())
CATEGORIES = list(CATEGORY_WORDS.keys())

PAYMENT_TEMPLATES = [
    "{cue} payment received: ${amt}",
    "Collected {cue} {amt} dollars",
    "{cue} receipt amount {amt}",
    "Payment, {cue}, {amt}",
]
EXP_TEMPLATES = [
    "{cue} expense recorded at {amt}",
    "Posted {cue} charge: ${amt}",
    "{cue} disbursement, amount {amt}",
    "Expenditure ({cue}) {amt}",
]


def h(seed, n, tag=""):
    digest = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(digest, 16)


def fmt_amount(value, mode):
    # value is in cents; mode selects thousands commas or plain digits
    dollars, cents = divmod(value, 100)
    if mode == 0:
        s = str(dollars)
    else:
        s = f"{dollars:,}"
    if cents == 0:
        return s
    return f"{s}.{cents:02d}"


def make_case(seed, n):
    k = h(seed, n)
    prop = PROPERTIES[k % len(PROPERTIES)]
    period = PERIODS[(k // 7) % len(PERIODS)]
    n_pay = 2 + (h(seed, n, "np") % 3)
    n_exp = 2 + (h(seed, n, "ne") % 3)
    comma_mode = h(seed, n, "cm") % 2
    name_first = (h(seed, n, "nf") % 2) == 0

    payments = []
    for i in range(n_pay):
        m = METHODS[h(seed, n, f"pm{i}") % len(METHODS)]
        cents = 10000 + (h(seed, n, f"pa{i}") % 900000)
        if h(seed, n, f"pz{i}") % 9 == 0:
            cents = 5000 * (1 + (h(seed, n, f"pq{i}") % 4))
        payments.append((m, cents))
    expenditures = []
    for i in range(n_exp):
        c = CATEGORIES[h(seed, n, f"ec{i}") % len(CATEGORIES)]
        cents = 5000 + (h(seed, n, f"ea{i}") % 400000)
        expenditures.append((c, cents))

    pay_lines = []
    for i, (m, cents) in enumerate(payments):
        cue = METHOD_WORDS[m][(h(seed, n, f"pc{i}") + i) % len(METHOD_WORDS[m])]
        tpl = PAYMENT_TEMPLATES[h(seed, n, f"pt{i}") % len(PAYMENT_TEMPLATES)]
        pay_lines.append(tpl.format(cue=cue, amt=fmt_amount(cents, comma_mode)))
    exp_lines = []
    for i, (c, cents) in enumerate(expenditures):
        cue = CATEGORY_WORDS[c][(h(seed, n, f"xc{i}") + i) % len(CATEGORY_WORDS[c])]
        tpl = EXP_TEMPLATES[h(seed, n, f"xt{i}") % len(EXP_TEMPLATES)]
        exp_lines.append(tpl.format(cue=cue, amt=fmt_amount(cents, comma_mode)))

    header = f"{prop} - {period}" if name_first else f"Ledger for {period}"
    lines = [
        f"Property: {prop}",
        f"Period: {period}",
        "Payment collection log:",
    ] + [f"  - {l}" for l in pay_lines] + [
        "Expenditure register:",
    ] + [f"  - {l}" for l in exp_lines]
    if not name_first:
        lines.insert(0, header)
    body = "\n".join(lines)

    facts = {
        "property_name": prop,
        "period": period,
        "payments": [
            {"method": m, "amount": cents / 100.0} for m, cents in payments
        ],
        "expenditures": [
            {"category": c, "amount": cents / 100.0} for c, cents in expenditures
        ],
    }
    return body, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    seen = set()
    out = []
    for n in range(args.per_task):
        body, facts = make_case(seed, n)
        key = " ".join(body.lower().split())
        tries = 0
        while key in seen and tries < 50:
            tries += 1
            body, facts = make_case(seed, n * 1000 + tries)
            key = " ".join(body.lower().split())
        seen.add(key)
        row = {
            "id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": body,
            "facts": facts,
        }
        out.append(json.dumps(row, sort_keys=True))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
