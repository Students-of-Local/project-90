#!/usr/bin/env python3
"""Validation case generator for the *rate-metrics-b* family.

The script is invoked as::

    python3 -I gen_validation.py --seed SEED --per-task N

It prints exactly ``N`` cases for every ``sample_no`` defined in the family file
(there are two tasks, so the total number of lines is ``2 * N``).  Each line is a JSON
object with the keys ``id``, ``sample_no``, ``input`` and ``expected``.

Only the standard library modules listed in the contract are used; randomisation
comes from SHA‑256 hashes of ``seed`` plus the task identifiers so that the same
seed always yields the same cases.
"""

import argparse
import hashlib
import json
import math
import sys
from typing import List, Tuple

# ---------------------------------------------------------------------------
# Family definition – copied from the specification (kept in‑script to avoid
# external file access).
# ---------------------------------------------------------------------------
FAMILY = {
    "tasks": [
        {
            "sample_no": 159,
            "onet_soc": "13-1081.02",
            "task_id": "15902",
            "statement": "Compute reporting metrics, such as on-time delivery rates, order fulfillment rates, or inventory turns."
        },
        {
            "sample_no": 1435,
            "onet_soc": "51-9061.00",
            "task_id": "20303",
            "statement": "Compute defect percentages or averages, using formulas and calculators."
        }
    ]
}

# ---------------------------------------------------------------------------
# Helper utilities – deterministic pseudo‑randomness based on SHA‑256.
# ---------------------------------------------------------------------------
def _hash_bytes(seed: str) -> bytes:
    """Return the raw bytes of ``sha256(seed)``.

    The caller can slice the returned bytes to obtain as many deterministic
    pseudo‑random values as needed.
    """
    return hashlib.sha256(seed.encode()).digest()

def _int_from_bytes(b: bytes) -> int:
    """Interpret a byte string as a big‑endian unsigned integer."""
    return int.from_bytes(b, "big")

def _deterministic_choice(seq: List, idx: int) -> Tuple[object, int]:
    """Pick an element from ``seq`` using the deterministic index ``idx``.

    Returns the selected element and the next index position (``idx + 1``).
    """
    choice = seq[idx % len(seq)]
    return choice, idx + 1

def _permute(keys: List[str], seed_bytes: bytes) -> List[str]:
    """Return a deterministic permutation of ``keys``.

    A simple Fisher‑Yates shuffle driven by the bytes from ``seed_bytes``.
    """
    items = list(keys)
    n = len(items)
    i = 0
    for k in range(n - 1, 0, -1):
        # Use two bytes to get a number in range [0, k]
        rand = _int_from_bytes(seed_bytes[i:i + 2])
        i += 2
        j = rand % (k + 1)
        items[k], items[j] = items[j], items[k]
    return items

# ---------------------------------------------------------------------------
# Core generator logic.
# ---------------------------------------------------------------------------
def generate_cases(seed: str, per_task: int) -> List[dict]:
    cases = []

    metric_options = [
        "On‑time delivery rate",
        "Order fill rate",
        "Inventory turns",
        "Defect percentage",
        "Average processing time"
    ]
    unit_options = ["%", "turns", "units"]

    for task in FAMILY["tasks"]:
        sample_no = task["sample_no"]
        for i in range(per_task):
            # Build a deterministic hash that is unique for this case.
            hash_input = f"{seed}-{sample_no}-{i}"
            h_bytes = _hash_bytes(hash_input)
            # -------------------- ID --------------------
            # Use the first 12 hex characters (allowed characters) after the "v-" prefix.
            id_suffix = hashlib.sha256(hash_input.encode()).hexdigest()[:12]
            case_id = f"v-{id_suffix}"

            # ------------------- Metric -------------------
            metric, idx = _deterministic_choice(metric_options, 0)
            # -------------------- Unit --------------------
            unit, idx = _deterministic_choice(unit_options, idx)

            # ---------------- Numbers -------------------
            # Denominator: between 10 and 99 inclusive.
            denom_raw = _int_from_bytes(h_bytes[2:4])
            denominator = (denom_raw % 90) + 10
            # Numerator: at least 1 and at most denominator.
            numer_raw = _int_from_bytes(h_bytes[4:6])
            numerator = (numer_raw % denominator) + 1

            # ---------------- Result -------------------
            if unit == "%":
                result = numerator / denominator * 100.0
            else:
                result = numerator / denominator
            # Keep two decimal places – the checker tolerates 0.005.
            result = round(result, 2)

            # ---------------- Formula -------------------
            if unit == "%":
                formula = f"({numerator}/{denominator})*100"
            else:
                formula = f"{numerator}/{denominator}"

            expected = {
                "metric": metric,
                "formula": formula,
                "numerator": numerator,
                "denominator": denominator,
                "result": result,
                "unit": unit
            }

            # ---------------- Input ---------------------
            # The skill expects a JSON object containing the same four fields.
            # To vary layout we permutation‑shuffle the key order.
            input_keys = ["metric", "numerator", "denominator", "unit"]
            shuffled_keys = _permute(input_keys, h_bytes[6:])
            # Build the JSON string manually to control whitespace.
            parts = []
            for key in shuffled_keys:
                value = expected[key]
                # JSON encode the value (numbers stay numbers, strings become quoted).
                json_val = json.dumps(value)
                parts.append(f'"{key}": {json_val}')
            # Insert a random amount of spaces after commas (0‑2 spaces).
            spaces = ["", " ", "  "]
            sep = "," + spaces[_int_from_bytes(h_bytes[8:9]) % 3]
            input_str = "{" + sep.join(parts) + "}"

            case_obj = {
                "id": case_id,
                "sample_no": sample_no,
                "input": input_str,
                "expected": expected
            }
            cases.append(case_obj)
    return cases

# ---------------------------------------------------------------------------
# CLI entry point.
# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for rate‑metrics‑b")
    parser.add_argument("--seed", required=True, help="Random seed string (deterministic)")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per task (N)")
    args = parser.parse_args()

    if args.per_task <= 0:
        sys.stderr.write("--per-task must be a positive integer\n")
        return 1

    cases = generate_cases(args.seed, args.per_task)
    for case in cases:
        # Use compact representation – the checker tolerates any whitespace.
        print(json.dumps(case, separators=(",", ":")))
    return 0

if __name__ == "__main__":
    sys.exit(main())
