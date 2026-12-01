#!/usr/bin/env python3
"""Development case generator for skill s0052: budget summary JSON."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from decimal import Decimal, ROUND_HALF_UP

TASK_SAMPLE_NOS = [52]

BUDGET_PREFIXES = ["BUD", "RB", "CRC", "STU", "GR", "SITE"]
CURRENCIES = ["USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CHF"]
CATEGORIES = ["personnel", "travel", "supplies", "equipment", "subject-payments", "overhead", "lab-fees", "training"]
STATUSES = ["approved", "pending", "disbursed", "partial", "closed"]


def _h(seed: int, n: int, salt: str = "") -> int:
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def _pick(seq, seed, n, salt=""):
    return seq[_h(seed, n, salt) % len(seq)]


def _money(seed, n, salt, lo, hi):
    # amount in cents between lo and hi (inclusive), returned as 2dp Decimal
    span = hi - lo
    cents = lo * 100 + (_h(seed, n, salt) % (span * 100 + 1))
    return Decimal(cents) / Decimal(100)


def _r2(x: Decimal) -> float:
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _make_case(seed: int, n: int, sample_no: int):
    budget_id = f"{_pick(BUDGET_PREFIXES, seed, n, 'p')}-{(_h(seed, n, 'id') % 9000) + 1000}"
    currency = _pick(CURRENCIES, seed, n, 'cur')
    k = 2 + (_h(seed, n, 'k') % 4)  # 2..5 line items
    lines = []
    total_planned = Decimal(0)
    total_disbursed = Decimal(0)
    for i in range(k):
        cat = _pick(CATEGORIES, seed, n, f"cat{i}")
        planned = _money(seed, n, f"pl{i}", 500, 90000)
        status = _pick(STATUSES, seed, n, f"st{i}")
        if status in ("pending",):
            disb = Decimal(0)
        elif status == "closed":
            disb = planned
        else:
            frac = (_h(seed, n, f"fr{i}") % 101)  # 0..100 percent
            disb = (planned * Decimal(frac) / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_planned += planned
        total_disbursed += disb
        lines.append({
            "category": cat,
            "planned": f"{planned:.2f}",
            "disbursed": f"{disb:.2f}",
            "status": status,
        })
    remaining = total_planned - total_disbursed
    pct = (total_disbursed / total_planned * 100) if total_planned else Decimal(0)
    expected = {
        "budget_id": budget_id,
        "currency": currency,
        "total_planned": _r2(total_planned),
        "total_disbursed": _r2(total_disbursed),
        "remaining": _r2(remaining),
        "percent_used": _r2(pct),
    }
    text = (
        f"Budget {budget_id} ({currency}). Line items:\n"
        + "\n".join(
            f"- {l['category']}: planned {l['planned']}, disbursed {l['disbursed']}, status {l['status']}"
            for l in lines
        )
    )
    return {"input": text, "expected": expected}


def generate(seed: int, per_task: int):
    rows = []
    seen = set()
    for sample_no in TASK_SAMPLE_NOS:
        n = 0
        made = 0
        while made < per_task:
            case = _make_case(seed, n, sample_no)
            n += 1
            key = " ".join(case["input"].lower().split())
            if key in seen:
                continue
            seen.add(key)
            rows.append({
                "id": f"d-s{seed}-t{sample_no}-{made:02d}",
                "sample_no": sample_no,
                "input": case["input"],
                "expected": case["expected"],
            })
            made += 1
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
