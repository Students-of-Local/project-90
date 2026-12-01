#!/usr/bin/env python3
"""Development case generator for skill family s0167 (duty and tariff calculation)."""
import argparse
import hashlib
import json
import sys
from decimal import Decimal, ROUND_HALF_UP

TASK_SAMPLE_NOS = [167]
CURRENCIES = ["USD", "EUR", "GBP", "CAD", "JPY"]
SHIP_ITEMS = [
    "ceramic kitchenware", "woven cotton textiles", "industrial fasteners",
    "LED display panels", "wooden furniture parts", "stainless steel cutlery",
    "rubber gaskets", "plastic storage bins", "electric kettles", "glass bottles",
]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def money(x):
    return float(Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP))


def make_case(seed, sample_no, idx):
    k = h(seed, idx, f"t{sample_no}")
    item = SHIP_ITEMS[k % len(SHIP_ITEMS)]
    currency = CURRENCIES[(k >> 4) % len(CURRENCIES)]
    value = Decimal((k >> 8) % 900000 + 1000) / Decimal(100)
    rate_pct = Decimal((k >> 20) % 250) / Decimal(10)  # 0.0 .. 24.9 percent
    fee_flat = Decimal((k >> 30) % 60) + Decimal("0.5")
    fee_pct = Decimal((k >> 36) % 30) / Decimal(10)  # 0.0 .. 2.9 percent
    qty = (k >> 40) % 400 + 1
    dec_value = value * qty
    duty = dec_value * rate_pct / Decimal(100)
    fee = fee_flat + dec_value * fee_pct / Decimal(100)
    duty_r = money(duty)
    fee_r = money(fee)
    total_r = money(Decimal(str(duty_r)) + Decimal(str(fee_r)))
    text = (
        f"Shipment of {qty} units of {item}, declared value {money(value)} {currency} per unit. "
        f"Duty rate {rate_pct}% ad valorem on total declared value. "
        f"Processing fee: flat {money(fee_flat)} {currency} plus {fee_pct}% of total declared value. "
        f"Compute duty_amount, fee_amount, total_owed (duty + fee) in {currency}."
    )
    expected = {"duty_amount": duty_r, "fee_amount": fee_r,
                "total_owed": total_r, "currency": currency}
    return text, expected


def generate(seed, per_task):
    rows = []
    seen = set()
    for sample_no in TASK_SAMPLE_NOS:
        n = 0
        idx = 0
        while n < per_task:
            text, expected = make_case(seed, sample_no, idx)
            idx += 1
            key = " ".join(text.lower().split())
            if key in seen:
                continue
            seen.add(key)
            rows.append({
                "id": f"d-s{seed}-t{sample_no}-{n:02d}",
                "sample_no": sample_no,
                "input": text,
                "expected": expected,
            })
            n += 1
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
