#!/usr/bin/env python3
"""Development case generator for family s0124.

Prints N JSON case rows per sample_no (only sample 124) to stdout.
Usage: python3 -I gen_dev.py --seed S --per-task N
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

SAMPLE_NOS = [124]

SYSTEMS = [
    ("a cash-basis ledger for a small retail shop", "cash", "ordinary cash receipts"),
    ("an accrual-basis general ledger for a manufacturer", "accrual", "matching of revenue and expense"),
    ("a hybrid method for a construction contractor using percentage-of-completion", "hybrid", "long-term contract method"),
    ("a LIFO inventory system for a distributor", "lifo", "inventory valuation"),
    ("a cash-basis books-and-records set for a sole proprietor with mixed personal expenses", "cash", "personal expense commingling"),
    ("an accrual system that deducts reserves for future warranty claims", "accrual", "reserve accounting"),
    ("a sales-tax reporting system that bases revenue on invoices not cash received", "accrual", "sales-tax timing"),
    ("a depreciation schedule using straight-line for tax purposes on all equipment", "depreciation", "cost recovery"),
]

PROVISIONS = {
    "cash": ["IRC section 446", "IRC section 61"],
    "accrual": ["IRC section 446", "IRC section 451"],
    "hybrid": ["IRC section 460", "IRC section 446"],
    "lifo": ["IRC section 472", "IRC section 446"],
    "depreciation": ["IRC section 167", "IRC section 168"],
}

COMPLIANT_NOTE = {
    True: "consistent with the cited provisions",
    False: "inconsistent with the cited provisions",
}


def _h(seed: int, n: int) -> int:
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def make_case(seed: int, sample_no: int, idx: int) -> dict:
    h = _h(seed, sample_no * 1000 + idx)
    desc, basis, topic = SYSTEMS[h % len(SYSTEMS)]
    appropriate = (h >> 8) % 3 != 0
    compliant = (h >> 12) % 4 != 0
    if not appropriate:
        compliant = compliant and ((h >> 16) % 2 == 0)
    provs = PROVISIONS.get(basis, ["IRC section 446"])
    if (h >> 20) % 3 == 0 and len(provs) > 1:
        provs = provs[:1]
    methods = [basis, topic.split()[0]]
    lead = ["Review", "Examine", "Assess"][(h >> 24) % 3]
    input_text = (
        f"{lead} the following: {desc}. The records show {topic}. "
        f"Cited provisions: {', '.join(provs)}. Ledger variant {idx}."
    )
    verdict = "appropriate" if appropriate else "not appropriate"
    comp = "compliant" if compliant else "non-compliant"
    rationale = (
        f"The {basis} method for {topic} is {verdict} and the arrangement is {comp}; "
        f"it is {COMPLIANT_NOTE[compliant]}."
    )
    return {
        "id": f"d-s{seed}-t{sample_no}-{idx:02d}",
        "sample_no": sample_no,
        "input": input_text,
        "expected": {
            "appropriate": appropriate,
            "compliant": compliant,
            "methods_reviewed": methods,
            "provisions_cited": provs,
            "rationale": rationale,
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()

    seen: set[str] = set()
    out = []
    for sample_no in SAMPLE_NOS:
        idx = 0
        while sum(1 for r in out if r["sample_no"] == sample_no) < args.per_task:
            row = make_case(args.seed, sample_no, idx)
            idx += 1
            key = " ".join(row["input"].lower().split())
            if key in seen:
                continue
            seen.add(key)
            out.append(row)
    for row in out:
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
