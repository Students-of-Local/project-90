#!/usr/bin/env python3
"""Development case generator for s0059 (water monitoring summary)."""
import argparse
import hashlib
import json
import sys

AREAS = [
    "Cedar Basin", "North Ridge District", "Lower Harrow Valley", "Silver Creek Reach",
    "Maple Flats", "Eastfork Watershed", "Quarry Lake Zone", "Bramble Delta",
    "Ashgrove Aquifer", "Pinecrest Corridor", "Orchard Hollow", "Tern River Segment",
]
METRICS = ["use", "demand", "quality"]
UNITS = {
    "use": ["megaliters per day", "cubic meters per day", "thousand gallons per day"],
    "demand": ["megaliters per day", "cubic meters per day", "thousand gallons per day"],
    "quality": ["mg/L", "NTU", "ppm"],
}


def _h(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def _pick(seq, digest, offset=0):
    return seq[digest[offset % len(digest)] % len(seq)]


def _make(seed, sample_no, idx):
    d = _h(seed, f"{sample_no}-{idx}")
    area = _pick(AREAS, d, 0)
    metric = _pick(METRICS, d, 1)
    unit = _pick(UNITS[metric], d, 2)
    # value in a range depending on metric
    raw = int.from_bytes(d[4:8], "big")
    if metric == "quality":
        value = round((raw % 1500) / 100.0, 2)
        thresholds = (1.0, 3.0)
    else:
        value = round(100 + (raw % 90000) / 10.0, 1)
        thresholds = (3000.0, 6000.0)
    lo, hi = thresholds
    if value >= hi:
        status = "critical"
    elif value >= lo:
        status = "elevated"
    else:
        status = "normal"
    desc = (
        f"Area: {area}. Monitoring station reports {metric} reading of {value} {unit} "
        f"over the last reporting period (reference {idx})."
    )
    expected = {
        "area": area,
        "metric": metric,
        "status": status,
        "value": float(value),
        "unit": unit,
    }
    return {"input": desc, "expected": expected}


def generate(seed, per_task):
    rows = []
    seen = set()
    sample_no = 59
    i = 0
    produced = 0
    while produced < per_task:
        case = _make(seed, sample_no, i)
        i += 1
        key = " ".join(case["input"].lower().split())
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "id": f"d-s{seed}-t773-{produced:02d}",
            "sample_no": sample_no,
            "input": case["input"],
            "expected": case["expected"],
        })
        produced += 1
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for row in generate(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
