#!/usr/bin/env python3
"""Validation case generator for family s0059.

Usage:
    python3 -I gen_validation.py --seed SEED --per-task N

The script prints exactly N JSON lines, each representing a test case for the
single task (sample_no 59) defined in the family file. The output is fully
 deterministic – the same SEED and N always produce the same cases.

Only the standard library modules listed in the contract are imported.
"""

import argparse
import hashlib
import json
import sys
from collections import OrderedDict
from typing import List

# ---------------------------------------------------------------------------
# Deterministic helpers (no random module allowed)
# ---------------------------------------------------------------------------

def _hash_int(seed: str) -> int:
    """Return an integer derived from SHA‑256 of *seed*.

    The integer is in the range [0, 2**256). It is used as a source of
    pseudo‑randomness that is fully deterministic.
    """
    return int(hashlib.sha256(seed.encode()).hexdigest(), 16)


def _choose(seq: List[str], idx: int) -> str:
    """Pick an element from *seq* based on *idx*.

    ``idx`` may be any integer; the choice is ``seq[idx % len(seq)]``.
    """
    return seq[idx % len(seq)]

# ---------------------------------------------------------------------------
# Data used for generating diverse cases
# ---------------------------------------------------------------------------

AREAS = [
    "Riverdale Basin",
    "Lakeview District",
    "Coastal Zone",
    "Mountain Basin",
    "Urban Watershed",
    "Northern Plains",
    "Southern Highlands",
    "Eastern Estuary",
    "Western Creek",
    "Central Valley",
    "Midland Reservoir",
    "Southern Lagoon",
    "Northern Fjord",
    "Highland Springs",
    "Lowland Marsh",
    "Greenfield Region",
    "Bluewater Catchment",
    "Sunset Peninsula",
    "Maple Creek",
    "Pine Ridge",
]

METRICS = ["use", "demand", "quality"]
STATUSES = ["normal", "elevated", "critical"]

UNITS_USE_DEMAND = ["cubic meters per day", "m³/day", "L/s"]
UNITS_QUALITY = ["mg/L", "ppm", "µg/L"]

# ---------------------------------------------------------------------------
# Main generator
# ---------------------------------------------------------------------------

def generate_cases(seed: str, per_task: int) -> List[dict]:
    cases = []
    sample_no = 59  # from the family file
    for i in range(per_task):
        # Derive a base integer from the seed and the index
        base_int = _hash_int(f"{seed}-{i}")

        # Choose metric, status, area, unit in a deterministic way
        metric = _choose(METRICS, base_int)
        status = _choose(STATUSES, base_int // 3)
        area = _choose(AREAS, base_int // 9)
        unit_options = UNITS_QUALITY if metric == "quality" else UNITS_USE_DEMAND
        unit = _choose(unit_options, base_int // 27)

        # Produce a numeric value – we keep a sensible range and include edge cases
        #   value = (-1000 .. 1000) with two decimal places; zero and negatives appear.
        raw_val = (base_int % 200_001) - 100_000  # -100000 .. 100000
        value = round(raw_val / 100.0, 2)  # -1000.00 .. 1000.00

        # Build a unique identifier – 8 hex chars after the required prefix.
        case_id = f"v-{hashlib.sha256(f'{seed}-{i}'.encode()).hexdigest()[:8]}"

        # Input string – varied wording and guaranteed uniqueness.
        prompt_variants = [
            f"Provide a report on water {metric} for the {area}.",
            f"What is the current {metric} status in {area}?",
            f"Monitor the {metric} metrics in {area} and indicate any issues.",
        ]
        input_text = _choose(prompt_variants, base_int // 45) + f" (case {i})"

        # Expected JSON object – we deliberately vary the key order.
        if i % 2 == 0:
            expected = OrderedDict([
                ("area", area),
                ("metric", metric),
                ("status", status),
                ("value", value),
                ("unit", unit),
            ])
        else:
            expected = OrderedDict([
                ("unit", unit),
                ("value", value),
                ("status", status),
                ("metric", metric),
                ("area", area),
            ])

        case = {
            "id": case_id,
            "sample_no": sample_no,
            "input": input_text,
            "expected": expected,
        }
        cases.append(case)
    return cases


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0059.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per task (N)")
    args = parser.parse_args()

    cases = generate_cases(args.seed, args.per_task)
    for case in cases:
        # json.dumps will respect insertion order of dict/OrderedDict (Python 3.7+)
        print(json.dumps(case, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
