#!/usr/bin/env python3
"""Validation case generator for task 167 (duty & tariff calculation).

Run as:
    python3 -I gen_validation.py --seed SEED --per-task N

It prints N JSON lines, each with the keys:
    id, sample_no, input, expected
The rows are deterministic, uniquely identified, and obey the output schema.
"""

import argparse
import hashlib
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from collections import OrderedDict

# ---------------------------------------------------------------------------
# Deterministic pseudo‑random helpers (no `random` module allowed)
# ---------------------------------------------------------------------------

def _hash(seed: str) -> str:
    """Return a hex digest for the given seed string."""
    return hashlib.sha256(seed.encode()).hexdigest()

def _int_from_hash(h: str, start: int, length: int = 8) -> int:
    """Convert a slice of a hex digest to an integer.
    ``start`` is the index of the first character, ``length`` the slice length.
    """
    return int(h[start:start + length], 16)

# ---------------------------------------------------------------------------
# Value generators – all derived from the same deterministic hash
# ---------------------------------------------------------------------------

def _make_values(idx: int, seed: str):
    """Generate a tuple (shipment_value, duty_percent, fee_fixed, currency).
    ``idx`` is the case index (0‑based). Values are deterministic but look
    random enough for validation purposes.
    """
    h = _hash(f"{seed}-{idx}")

    # Shipment value: $1,000 – $100,000 (two decimal places)
    raw_val = _int_from_hash(h, 0) % 99001 + 1000
    shipment_value = Decimal(raw_val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Duty percent: 0% – 10% (two decimal places). Index 0 forces 0% to hit an edge case.
    if idx == 0:
        duty_percent = Decimal("0.00")
    else:
        raw_duty = _int_from_hash(h, 8) % 1001  # 0‑1000 → 0.00‑10.00
        duty_percent = (Decimal(raw_duty) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Fee fixed: $0 – $200 (two decimal places). Index 1 forces 0 fee.
    if idx == 1:
        fee_fixed = Decimal("0.00")
    else:
        raw_fee = _int_from_hash(h, 16) % 20001  # 0‑20000 → cents
        fee_fixed = (Decimal(raw_fee) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Currency selection from a short list.
    currencies = ["USD", "EUR", "JPY", "GBP"]
    cur_idx = _int_from_hash(h, 24) % len(currencies)
    currency = currencies[cur_idx]

    return shipment_value, duty_percent, fee_fixed, currency

# ---------------------------------------------------------------------------
# JSON rendering helpers – we vary whitespace and key order deliberately
# ---------------------------------------------------------------------------

def _order_keys(keys, h):
    """Return a deterministic permutation of *keys* based on hash *h*.
    ``h`` is a hex string; we use its characters to drive a simple stable sort.
    """
    # Pair each key with a derived integer and sort.
    paired = [(key, _int_from_hash(h, i * 2)) for i, key in enumerate(keys)]
    paired.sort(key=lambda kv: kv[1])
    return [k for k, _ in paired]

def _render_input(shipment_value, duty_percent, fee_fixed, currency, h):
    """Create a JSON string representing the input, with varied formatting.
    ``h`` is the deterministic hash for this case; we use parts of it to decide
    whether to pretty‑print or compact the JSON and to order the keys.
    """
    base = {
        "shipment_value": float(shipment_value),
        "duty_percent": float(duty_percent),
        "fee_fixed": float(fee_fixed),
        "currency": currency,
    }

    # Determine key order.
    ordered_keys = _order_keys(list(base.keys()), h)
    ordered = OrderedDict((k, base[k]) for k in ordered_keys)

    # Decide on formatting: compact vs pretty‑print.
    pretty = (_int_from_hash(h, 32) % 2) == 0
    if pretty:
        return json.dumps(ordered, indent=2, separators=(',', ': '))
    else:
        return json.dumps(ordered, separators=(',', ':'))

# ---------------------------------------------------------------------------
# Main case builder
# ---------------------------------------------------------------------------

def build_case(idx: int, seed: str, sample_no: int) -> dict:
    shipment_value, duty_percent, fee_fixed, currency = _make_values(idx, seed)
    h = _hash(f"{seed}-{idx}")

    # Compute expected monetary amounts.
    duty_amount = (shipment_value * duty_percent / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    fee_amount = fee_fixed.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total_owed = (duty_amount + fee_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    expected = {
        "duty_amount": float(duty_amount),
        "fee_amount": float(fee_amount),
        "total_owed": float(total_owed),
        "currency": currency,
    }

    case = {
        "id": f"v-{_hash(f'{seed}-id-{idx}')[:12]}",
        "sample_no": sample_no,
        "input": _render_input(shipment_value, duty_percent, fee_fixed, currency, h),
        "expected": expected,
    }
    return case

# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Generate validation cases for s0167.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation.")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases to generate per task.")
    args = parser.parse_args()

    SAMPLE_NO = 167
    for i in range(args.per_task):
        case = build_case(i, args.seed, SAMPLE_NO)
        # One JSON object per line, no extra whitespace.
        print(json.dumps(case, separators=(",", ":")))

if __name__ == "__main__":
    main()
