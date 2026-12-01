#!/usr/bin/env python3
"""Development case generator for interest-fee-charges."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from decimal import Decimal, ROUND_HALF_UP

FAMILY_TASKS = [1058, 1083]
NAMES = ["Alder Co", "Birch Traders", "Cedar Mill", "Dunmore LLC", "Elm Street Shop",
         "Fenwick Supply", "Garnet Works", "Harbor Goods", "Ivory Stationers", "Juniper Farm"]


def _h(seed: int, n: int) -> int:
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def _pick(seed: int, n: int, options: list):
    return options[_h(seed, n) % len(options)]


def _money(d: Decimal) -> str:
    return str(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _make_case(seed: int, sample_no: int, n: int) -> dict:
    key = seed * 1000 + n
    principal = Decimal(_h(seed, key * 3 + 1) % 900000 + 10000) / 100
    rate_bp = _h(seed, key * 3 + 2) % 2400 + 200  # basis points annual
    months = _h(seed, key * 3 + 3) % 12 + 1
    fee = Decimal(_h(seed, key * 5 + 4) % 5000) / 100
    service = Decimal(_h(seed, key * 5 + 5) % 2000) / 100
    discount = Decimal(_h(seed, key * 5 + 6) % 3000) / 100
    equity = Decimal(_h(seed, key * 5 + 7) % 1500) / 100
    name = _pick(seed, key, NAMES)
    interest = (principal * Decimal(rate_bp) / Decimal(10000) * Decimal(months) / Decimal(12)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)
    balance = principal + interest + fee + service - discount - equity
    expected = {
        "interest_charge": _money(interest),
        "fees": _money(fee),
        "service_charge": _money(service),
        "discount": _money(discount),
        "principal": _money(principal),
        "equity": _money(equity),
        "balance_due": _money(balance),
    }
    inp = {
        "account_holder": name,
        "principal": _money(principal),
        "annual_rate_percent": f"{rate_bp / 100:.2f}",
        "months_outstanding": months,
        "fees": _money(fee),
        "service_charge": _money(service),
        "discount": _money(discount),
        "equity": _money(equity),
    }
    return {"id": f"d-s{seed}-t{sample_no}-{n:02d}", "sample_no": sample_no,
            "input": inp, "expected": expected}


def generate(seed: int, per_task: int) -> list[dict]:
    rows = []
    seen = set()
    for sample_no in FAMILY_TASKS:
        n = 0
        while len([r for r in rows if r["sample_no"] == sample_no]) < per_task:
            case = _make_case(seed, sample_no, n)
            n += 1
            sig = json.dumps(case["input"], sort_keys=True)
            if sig in seen:
                continue
            seen.add(sig)
            rows.append(case)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
