#!/usr/bin/env python3
"""Development case generator for family s0151.

Prints one JSON object per line: {"id", "sample_no", "input", "expected"}.
Usage: python3 -I gen_dev.py --seed S --per-task N
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from decimal import Decimal

SAMPLE_NOS = [151]

CUSTOMERS = ["alpha", "bravo", "cedar", "delta", "ember", "fjord", "gale", "harbor"]
EXPENSE_LABELS = ["ads", "shipping", "packaging", "fees", "software", "supplies"]


def h(seed: int, n: int, salt: str) -> int:
    digest = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return int(digest, 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def money(seed, n, salt, lo, hi):
    # amounts in cents, rendered with two decimals
    span = hi - lo
    cents = lo + (h(seed, n, salt) % (span + 1))
    return Decimal(cents) / Decimal(100)


def fmt_amt(d: Decimal, style: int) -> str:
    if style == 0:
        return f"{d:.2f}"
    if style == 1:
        return f"{d:.1f}" if d == d.quantize(Decimal('0.1')) else f"{d:.2f}"
    return str(d.normalize()) if d == d.to_integral() is False else f"{d:.2f}"


def build_case(seed: int, n: int, task_idx: int):
    count = 3 + (h(seed, n, "count") % 9)  # 3..11 records
    lines = []
    rev = Decimal(0)
    cnt = 0
    exp = Decimal(0)
    for i in range(count):
        salt = f"rec{i}"
        roll = h(seed, n, salt + "kind") % 10
        if roll < 6:
            kind = "sale"
        elif roll < 8:
            kind = "expense"
        else:
            kind = "refund"
        amt = money(seed, n, salt + "amt", 500, 25000)
        if kind == "expense":
            label = pick(EXPENSE_LABELS, seed, n, salt + "lab")
            lines.append(f"expense {fmt_amt(amt, h(seed, n, salt + 'st') % 2)} {label}")
            exp += amt
        elif kind == "refund":
            cust = pick(CUSTOMERS, seed, n, salt + "cust")
            lines.append(f"refund {fmt_amt(amt, h(seed, n, salt + 'st') % 2)} order-{cust}")
            rev -= amt
        else:
            cust = pick(CUSTOMERS, seed, n, salt + "cust")
            lines.append(f"sale {fmt_amt(amt, h(seed, n, salt + 'st') % 2)} order-{cust}")
            rev += amt
            cnt += 1
    # guarantee at least one sale so the case is meaningful
    if cnt == 0:
        amt = money(seed, n, "forced", 1000, 9000)
        lines.append(f"sale {amt:.2f} order-forced")
        rev += amt
        cnt += 1
    text = "\n".join(lines)
    expected = {
        "revenue": float(rev),
        "sales_count": cnt,
        "expenses": float(exp),
        "net": float(rev - exp),
    }
    return text, expected


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()

    seen = set()
    out = []
    for task_idx, sample_no in enumerate(SAMPLE_NOS):
        for n in range(args.per_task):
            text, expected = build_case(args.seed, n * 7919 + task_idx, task_idx)
            key = " ".join(text.lower().split())
            tries = 0
            while key in seen and tries < 50:
                tries += 1
                text, expected = build_case(args.seed, n * 7919 + task_idx + 100000 * tries, task_idx)
                key = " ".join(text.lower().split())
            seen.add(key)
            cid = f"d-s{args.seed}-t{sample_no}-{n:02d}"
            out.append({"id": cid, "sample_no": sample_no, "input": text, "expected": expected})

    for row in out:
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
