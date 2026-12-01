#!/usr/bin/env python3
"""Development case generator for s0071 (wind operations cost estimate)."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

FAMILY = "s0071"
SAMPLE_NO = 71

REPAIRS = [
    ("gearbox bearing replacement", 4200.0),
    ("blade leading-edge repair", 850.0),
    ("pitch motor swap", 2300.5),
    ("yaw drive seal replacement", 640.0),
    ("main shaft inspection repair", 1575.25),
    ("converter cabinet fan repair", 395.0),
    ("hydraulic pump rebuild", 1210.0),
    ("transformer bushing repair", 3050.75),
]
PREVENTIVE = [
    ("quarterly gearbox oil change", 310.0),
    ("blade inspection by drone", 225.5),
    ("tower bolt torque check", 118.0),
    ("brake pad inspection", 74.25),
    ("lubrication of yaw bearing", 96.4),
    ("filter replacement in nacelle", 52.0),
    ("anemometer calibration", 140.0),
    ("cable insulation test", 188.6),
]


def _h(seed: int, n: int) -> int:
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def _money(x: float) -> float:
    return round(x, 2)


def make_case(seed: int, n: int, idx: int) -> dict:
    h = _h(seed, n * 1000 + idx)
    count = 1 + (h % 5)
    items = []
    total = 0.0
    for k in range(count):
        hk = _h(seed, n * 1000 + idx * 37 + k)
        if hk % 2 == 0:
            name, unit = REPAIRS[(hk >> 3) % len(REPAIRS)]
            cat = "repair"
        else:
            name, unit = PREVENTIVE[(hk >> 3) % len(PREVENTIVE)]
            cat = "preventive maintenance"
        qty = 1 + ((hk >> 9) % 6)
        line = _money(unit * qty)
        total += line
        items.append({"name": name, "category": cat, "quantity": qty,
                      "unit_cost": unit, "line_cost": line})
    total = _money(total)
    lines = [f"{it['name']}, {it['quantity']} x {it['unit_cost']:.2f}" for it in items]
    text = ("Estimate the total cost of these wind turbine maintenance and repair items: "
            "quantity times unit cost for each, then sum them. Items: " + "; ".join(lines) + ".")
    expected = {
        "items": [{"name": it["name"], "category": it["category"], "line_cost": it["line_cost"]}
                  for it in items],
        "total_cost": total,
    }
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{idx:02d}", "sample_no": SAMPLE_NO,
            "input": text, "expected": expected}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    idx = 0
    out = []
    while len(out) < args.per_task:
        case = make_case(args.seed, SAMPLE_NO, idx)
        idx += 1
        key = " ".join(case["input"].lower().split())
        if key in seen:
            continue
        seen.add(key)
        out.append(case)
    for case in out:
        sys.stdout.write(json.dumps(case, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
