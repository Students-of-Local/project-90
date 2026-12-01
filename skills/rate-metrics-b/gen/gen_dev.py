#!/usr/bin/env python3
"""Development case generator for rate-metrics-b.

Prints one JSON object per line: {"id", "sample_no", "input", "expected"}.
Usage: python3 -I gen_dev.py --seed S --per-task N
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

SAMPLE_NOS = [159, 1435]

CO_NAMES = ["Harbor Freight Co", "Northgate Supply", "Ridgeline Parts", "Bluewater Goods",
            "Cedar Hollow Ltd", "Summit Dist.", "Pinecrest Mfg", "Lakeview Foods"]
PLACES = ["Plant 3", "Warehouse East", "Line B", "Dock 7", "Site Kappa", "Hub North"]
UNITS_COUNT = ["orders", "shipments", "units", "lines", "deliveries"]


def h(seed: int, n: int) -> int:
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n * 131 + salt) % len(seq)]


def rnd_int(seed, n, salt, lo, hi):
    return lo + h(seed, n * 977 + salt) % (hi - lo + 1)


def r2(x: float) -> float:
    return round(x + 1e-12, 2)


def make_ontime(seed, n):
    total = rnd_int(seed, n, 1, 20, 4000)
    ontime = rnd_int(seed, n, 2, 0, total)
    co = pick(CO_NAMES, seed, n, 3)
    place = pick(PLACES, seed, n, 4)
    unit = pick(UNITS_COUNT, seed, n, 5)
    variant = n % 3
    if variant == 0:
        text = f"{co} ({place}): {ontime} of {total} {unit} arrived on or before the promised date this month. Compute the on-time delivery rate as a percentage."
    elif variant == 1:
        text = f"on-time count={ontime} total={total} ({unit}, {place}) -> on-time delivery rate %?"
    else:
        text = f"Last quarter {co}: {ontime}/{total} {unit} were delivered on time. What's the on-time rate?"
    result = r2(100.0 * ontime / total)
    expected = {
        "metric": "on-time delivery rate",
        "formula": "on_time / total * 100",
        "numerator": float(ontime),
        "denominator": float(total),
        "result": result,
        "unit": "percent",
    }
    return text, expected


def make_fill(seed, n):
    ordered = rnd_int(seed, n, 11, 50, 9000)
    shipped = rnd_int(seed, n, 12, 0, ordered)
    co = pick(CO_NAMES, seed, n, 13)
    text = f"Order fill check for {co}: ordered {ordered} units, shipped {shipped} units. Give the order fulfillment (fill) rate."
    expected = {
        "metric": "order fulfillment rate",
        "formula": "shipped / ordered * 100",
        "numerator": float(shipped),
        "denominator": float(ordered),
        "result": r2(100.0 * shipped / ordered),
        "unit": "percent",
    }
    return text, expected


def make_turns(seed, n):
    cogs = rnd_int(seed, n, 21, 1000, 900000)
    avg_inv_cents = rnd_int(seed, n, 22, 500, 300000)
    place = pick(PLACES, seed, n, 23)
    text = f"{place}: annual cost of goods sold ${cogs}.00, average inventory value ${avg_inv_cents}.00. Compute inventory turns."
    result = r2(cogs / avg_inv_cents)
    expected = {
        "metric": "inventory turns",
        "formula": "cost_of_goods_sold / average_inventory",
        "numerator": float(cogs),
        "denominator": float(avg_inv_cents),
        "result": result,
        "unit": "turns",
    }
    return text, expected


def make_defect(seed, n):
    inspected = rnd_int(seed, n, 31, 10, 20000)
    defective = rnd_int(seed, n, 32, 0, inspected)
    line = pick(PLACES, seed, n, 33)
    variant = n % 2
    if variant == 0:
        text = f"{line}: {defective} defective pieces out of {inspected} inspected. Compute the defect percentage."
    else:
        text = f"Inspection tally at {line} -- defects {defective}, inspected {inspected}. Defect % please."
    expected = {
        "metric": "defect percentage",
        "formula": "defective / inspected * 100",
        "numerator": float(defective),
        "denominator": float(inspected),
        "result": r2(100.0 * defective / inspected),
        "unit": "percent",
    }
    return text, expected


MAKERS_BY_SAMPLE = {
    159: [make_ontime, make_fill, make_turns],
    1435: [make_defect, make_ontime],
}


def build(seed: int, per_task: int):
    rows = []
    seen = set()
    for sample_no in SAMPLE_NOS:
        makers = MAKERS_BY_SAMPLE[sample_no]
        produced = 0
        n = 0
        while produced < per_task:
            maker = makers[(n + produced) % len(makers)]
            text, expected = maker(seed, n * 10 + produced + sample_no)
            key = " ".join(text.lower().split())
            n += 1
            if key in seen:
                if n > 10000:
                    break
                continue
            seen.add(key)
            idx = produced
            rows.append({
                "id": f"d-s{seed}-t{sample_no}-{idx:02d}",
                "sample_no": sample_no,
                "input": text,
                "expected": expected,
            })
            produced += 1
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
