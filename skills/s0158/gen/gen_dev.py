#!/usr/bin/env python3
"""Development case generator for skill family s0158 (logistics record maintenance)."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import sys

TASK_SAMPLE_NOS = [158]
REQUIRED_KEYS = ["record_id", "shipment_date", "quantity", "origin", "destination", "policy_compliant", "violations"]

PLACES = [
    "Harbor Hub North", "Riverside Depot", "Central Warehouse 4", "Eastgate Dock",
    "Westfield Yard", "Lakeview Cross-Dock", "Summit Distribution", "Pinecrest Annex",
    "Millbrook Terminal", "Oakridge Store 12", "Bayside Port", "Hillcrest Hub",
]
STATUS_WORDS = ["shipped", "received", "in transit", "pending"]


def _h(seed, n):
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def _pick(seq, seed, n, salt):
    return seq[_h(f"{seed}-{salt}", n) % len(seq)]


def _date(seed, n):
    base = datetime.date(2022, 1, 1)
    off = _h(f"{seed}-date", n) % 900
    return base + datetime.timedelta(days=off)


def make_case(seed, n, task_no):
    tag = f"{seed}-{task_no}-{n}"
    d = _date(seed, n * 7 + task_no)
    qty = (_h(f"{seed}-qty", n) % 4000) + 1
    origin = _pick(PLACES, seed, n, "o")
    dest = _pick(PLACES, seed, n + 3, "d")
    if dest == origin:
        dest = PLACES[(PLACES.index(origin) + 1) % len(PLACES)]
    rec_num = 100000 + (_h(f"{seed}-rec", n) % 899999)
    record_id = f"LOG-{rec_num}"

    # Policy rules: quantity must be positive, date ISO, origin != destination,
    # record_id must match LOG-<digits>, shipment within 2024-12-31 cutoff.
    violations = []
    fmt_style = _h(f"{seed}-style", n) % 6
    if fmt_style == 0:
        date_in = d.strftime("%d/%m/%Y")
    elif fmt_style == 1:
        date_in = d.strftime("%b %d %Y")
    else:
        date_in = d.isoformat()
    qty_in = str(qty) if fmt_style != 2 else f"{qty:,}"
    if fmt_style == 3:
        qty_in = f"{qty}.0"
    rec_in = record_id.lower() if fmt_style == 4 else record_id

    dest_in = dest
    if _h(f"{seed}-zero", n) % 9 == 0:
        qty_in = "0"
        qty = 0
        violations.append("quantity must be positive")
    if _h(f"{seed}-same", n) % 11 == 0:
        dest_in = origin
        violations.append("origin and destination are identical")
    if d > datetime.date(2024, 12, 31):
        violations.append("shipment date is after policy cutoff 2024-12-31")

    text = (f"Record {rec_in}: shipped {qty_in} units from {origin} to {dest_in} "
            f"on {date_in}, status {_pick(STATUS_WORDS, seed, n, 's')}.")
    if fmt_style == 5:
        text = (f"ID {rec_in} | {origin} -> {dest_in} | {qty_in} pcs | {date_in}")

    expected = {
        "record_id": record_id.upper(),
        "shipment_date": d.isoformat(),
        "quantity": qty,
        "origin": origin,
        "destination": dest_in,
        "policy_compliant": len(violations) == 0,
        "violations": violations,
    }
    inp = {"record": text, "policy": "standard-v1"}
    return {
        "id": f"d-s{seed}-t{task_no}-{n:02d}",
        "sample_no": task_no,
        "input": inp,
        "expected": expected,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    for task_no in TASK_SAMPLE_NOS:
        count = 0
        n = 0
        while count < args.per_task:
            c = make_case(args.seed, n, task_no)
            n += 1
            key = json.dumps(c["input"], sort_keys=True).lower()
            if key in seen:
                continue
            seen.add(key)
            sys.stdout.write(json.dumps(c, ensure_ascii=False) + "\n")
            count += 1


if __name__ == "__main__":
    main()
