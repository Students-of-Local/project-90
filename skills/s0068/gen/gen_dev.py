#!/usr/bin/env python3
"""Development case generator for family s0068 (loss prevention exception review)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

FAMILY = "s0068"
SAMPLE_NOS = [68]

GUIDELINES = {
    "exception": {
        "max_amount": 250,
        "requires_manager_approval": True,
        "allowed_reasons": ["price_match", "damaged_goods", "customer_service"],
    },
    "cash": {
        "max_shortage": 5,
        "max_overage": 5,
        "requires_recount": True,
    },
}

STORES = ["ST-101", "ST-204", "ST-317", "ST-422", "ST-589"]
CASHIERS = ["C-amber", "C-bruno", "C-chen", "C-delia", "C-emeka", "C-farah"]
REASONS = ["price_match", "damaged_goods", "customer_service", "loyalty_override", "unknown"]


def _h(seed: int, n: int) -> int:
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def _pick(seed: int, n: int, options: list):
    return options[_h(seed, n) % len(options)]


def _int(seed: int, n: int, lo: int, hi: int) -> int:
    return lo + _h(seed, n) % (hi - lo + 1)


def _exception_record(seed: int, n: int) -> dict:
    amount = _int(seed, n * 7 + 1, 5, 600)
    reason = _pick(seed, n * 7 + 2, REASONS)
    approved = _h(seed, n * 7 + 3) % 3 != 0
    rec = {
        "record_id": f"EX-{seed}{n:03d}",
        "type": "exception",
        "store": _pick(seed, n * 7 + 4, STORES),
        "cashier": _pick(seed, n * 7 + 5, CASHIERS),
        "amount": amount,
        "reason": reason,
        "manager_approved": approved,
    }
    return rec


def _cash_record(seed: int, n: int) -> dict:
    shortage_or_over = _int(seed, n * 7 + 11, -12, 12)
    recounted = _h(seed, n * 7 + 12) % 4 != 0
    return {
        "record_id": f"CA-{seed}{n:03d}",
        "type": "cash",
        "store": _pick(seed, n * 7 + 13, STORES),
        "cashier": _pick(seed, n * 7 + 14, CASHIERS),
        "discrepancy": shortage_or_over,
        "recounted": recounted,
    }


def _judge(rec: dict) -> tuple[bool, str]:
    if rec["type"] == "exception":
        g = GUIDELINES["exception"]
        if rec["amount"] > g["max_amount"]:
            return False, f"amount {rec['amount']} exceeds limit {g['max_amount']}"
        if rec["reason"] not in g["allowed_reasons"]:
            return False, f"reason '{rec['reason']}' is not an allowed exception reason"
        if g["requires_manager_approval"] and not rec["manager_approved"]:
            return False, "no manager approval recorded"
        return True, "within limit, allowed reason, manager approved"
    g = GUIDELINES["cash"]
    d = rec["discrepancy"]
    if d < 0 and -d > g["max_shortage"]:
        return False, f"shortage of {-d} exceeds tolerance {g['max_shortage']}"
    if d > 0 and d > g["max_overage"]:
        return False, f"overage of {d} exceeds tolerance {g['max_overage']}"
    if d != 0 and g["requires_recount"] and not rec["recounted"]:
        return False, "discrepancy not recounted"
    return True, "discrepancy within tolerance" if d else "no discrepancy"


def _make_case(seed: int, sample_no: int, idx: int) -> dict:
    n = sample_no * 1000 + idx
    count = 1 + _int(seed, n * 3 + 900, 2, 6)
    records = []
    for j in range(count):
        k = n * 50 + j
        if _h(seed, k * 5 + 77) % 2 == 0:
            records.append(_exception_record(seed, k))
        else:
            records.append(_cash_record(seed, k))
    reviewed = []
    yes = no = 0
    for rec in records:
        ok, why = _judge(rec)
        reviewed.append({
            "record_id": rec["record_id"],
            "type": rec["type"],
            "adherent": ok,
            "reason": why,
        })
        if ok:
            yes += 1
        else:
            no += 1
    expected = {
        "reviewed": reviewed,
        "summary": {"total": len(reviewed), "adherent": yes, "non_adherent": no},
    }
    case_input = {
        "guidelines": GUIDELINES,
        "records": records,
    }
    return {
        "id": f"d-s{seed}-t{sample_no}-{idx:02d}",
        "sample_no": sample_no,
        "input": case_input,
        "expected": expected,
    }


def generate(seed: int, per_task: int) -> list[dict]:
    rows = []
    seen = set()
    for sample_no in SAMPLE_NOS:
        made = 0
        idx = 0
        while made < per_task:
            case = _make_case(seed, sample_no, idx)
            idx += 1
            key = json.dumps(case["input"], sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            rows.append(case)
            made += 1
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
