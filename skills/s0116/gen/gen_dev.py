#!/usr/bin/env python3
"""Development case generator for family s0116.

Prints one JSON object per line: {"id", "sample_no", "input", "expected"}.
Deterministic given --seed and --per-task; uses only stdlib hashing for choices.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

SAMPLE_NOS = [116]

CLASSES = [
    ("substandard-medical", 0.60, 0.1),
    ("substandard-occupational", 0.70, 0.2),
    ("substandard-geographic", 0.75, 0.3),
    ("substandard-claims-history", 0.65, 0.4),
    ("substandard-vehicle-age", 0.80, 0.5),
]

ENDORSEMENTS = [
    "Exclusion Endorsement",
    "Surcharge Endorsement",
    "Restricted Coverage Endorsement",
    "Protective Safeguards Endorsement",
    "Increased Deductible Endorsement",
    "Limited Territory Endorsement",
]

NAMES = ["Harbor", "Cedar", "Summit", "Maple", "Riverbend", "Oakfield", "Pinecrest", "Lakeview"]
CITIES = ["Westvale", "Northgate", "Eastmere", "Southholm", "Brightwater", "Kestrel Bay"]


def _h(seed: int, n: int, salt: str = "") -> int:
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def _pick(seq, seed, n, salt=""):
    return seq[_h(seed, n, salt) % len(seq)]


def _make_case(seed: int, sample_no: int, n: int):
    cls_name, base_factor, _ = _pick(CLASSES, seed, n, "cls")
    # Deterministic factor variation in a bounded band around the base.
    jitter = ((_h(seed, n, "fac") % 21) - 10) / 100.0  # -0.10 .. +0.10
    factor = round(min(0.95, max(0.10, base_factor + jitter)), 2)
    base_value = 50000 + (_h(seed, n, "val") % 450) * 1000  # 50k..499k
    base_value = int(base_value)
    adjusted = round(base_value * factor, 2)

    k = 1 + (_h(seed, n, "end") % 3)
    start = _h(seed, n, "endstart") % len(ENDORSEMENTS)
    endorsements = [ENDORSEMENTS[(start + i) % len(ENDORSEMENTS)] for i in range(k)]

    rating = "Decline" if factor < 0.30 else ("Rate with surcharge" if factor < 0.80 else "Standard rate with endorsement")

    risk_id = f"RSK-{seed}{n:02d}-{_pick(NAMES, seed, n, 'nm')[:3].upper()}"
    city = _pick(CITIES, seed, n, "city")
    desc = (
        f"Risk {risk_id} located in {city} classified as {cls_name}. "
        f"Declared value {base_value}. Apply value factor {factor} and endorsements as required."
    )

    inp = {
        "risk_id": risk_id,
        "description": desc,
        "declared_value": base_value,
        "reference": {"classification": cls_name, "value_factor": factor},
    }
    expected = {
        "risk_id": risk_id,
        "classification": cls_name,
        "value_factor": factor,
        "adjusted_value": adjusted,
        "endorsements": endorsements,
        "rating_decision": rating,
    }
    return inp, expected


def generate(seed: int, per_task: int):
    rows = []
    seen = set()
    for sample_no in SAMPLE_NOS:
        produced = 0
        n = 0
        while produced < per_task:
            inp, expected = _make_case(seed, sample_no, n)
            key = json.dumps(inp, sort_keys=True).lower()
            n += 1
            if key in seen:
                continue
            seen.add(key)
            rows.append({
                "id": f"d-s{seed}-t{sample_no}-{produced:02d}",
                "sample_no": sample_no,
                "input": inp,
                "expected": expected,
            })
            produced += 1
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
