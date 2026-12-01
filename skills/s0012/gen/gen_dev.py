#!/usr/bin/env python3
"""Development case generator for family s0012 (budget and transaction review)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

FAMILY_ID = "s0012"
SAMPLE_NOS = [12]
CATEGORIES = [
    "produce", "dairy", "meat", "cleaning supplies", "kitchen equipment",
    "uniforms", "utilities", "payroll", "repairs", "marketing",
]
VENDORS = ["Harbor Foods", "Northfield Supply", "Lakeside Provisions", "Maple Ridge Co", "Cedar Goods"]


def _h(seed: int, n: int, salt: str = "") -> int:
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def _pick(seq, seed, n, salt):
    return seq[_h(seed, n, salt) % len(seq)]


def _amount_cents(seed, n, salt, lo, hi):
    return lo + _h(seed, n, salt) % (hi - lo + 1)


def make_case(seed: int, sample_no: int, idx: int):
    n = idx
    ntx = 2 + _h(seed, n, "ntx") % 5
    budget_cents = _amount_cents(seed, n, "budget", 50000, 900000)
    txs = []
    spent_cents = 0
    all_auth = True
    for j in range(ntx):
        cat = _pick(CATEGORIES, seed, n * 100 + j, "cat")
        vendor = _pick(VENDORS, seed, n * 100 + j, "vendor")
        amt = _amount_cents(seed, n * 100 + j, "amt", 1000, 180000)
        auth = _h(seed, n * 100 + j, "auth") % 5 != 0
        if not auth:
            all_auth = False
        spent_cents += amt
        txs.append({
            "id": f"T{j + 1:03d}",
            "category": cat,
            "vendor": vendor,
            "amount_cents": amt,
            "authorized": auth,
        })
    # within_budget is evaluated against the running total, in order
    running = 0
    expected_txs = []
    for t in txs:
        running += t["amount_cents"]
        expected_txs.append({
            "id": t["id"],
            "category": t["category"],
            "amount": round(t["amount_cents"] / 100, 2),
            "authorized": t["authorized"],
            "within_budget": running <= budget_cents,
        })
    expected = {
        "transactions": expected_txs,
        "budget_total": round(budget_cents / 100, 2),
        "spent_total": round(spent_cents / 100, 2),
        "all_authorized": all_auth,
    }
    lines = [f"Budget (total): {budget_cents / 100:.2f}"]
    for t in txs:
        lines.append(
            f"{t['id']} | {t['vendor']} | {t['category']} | {t['amount_cents'] / 100:.2f} | "
            f"authorized: {'yes' if t['authorized'] else 'no'}"
        )
    text = "\n".join(lines)
    inp = {"record": text}
    case_id = f"d-s{seed}-t{sample_no}-{idx:02d}"
    return {"id": case_id, "sample_no": sample_no, "input": inp, "expected": expected}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for sample_no in SAMPLE_NOS:
        count = 0
        idx = 0
        while count < args.per_task:
            case = make_case(args.seed, sample_no, idx)
            idx += 1
            key = json.dumps(case["input"], sort_keys=True).lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(case)
            count += 1
    for c in out:
        sys.stdout.write(json.dumps(c, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
