#!/usr/bin/env python3
"""Validation case generator for skill s0274.

Runs as:
    python3 -I gen_validation.py --seed SEED --per-task N
where N is the number of cases to generate per sample (expected 10).

The script prints one JSON object per line to stdout. Each object has the keys
`id`, `sample_no`, `input`, and `expected`.
"""

import argparse
import hashlib
import json
import sys
from typing import List, Dict, Any

# ---------------------------------------------------------------------------
# Helper utilities (deterministic, no random module)
# ---------------------------------------------------------------------------

def _hash_int(key: str, mod: int) -> int:
    """Return a deterministic integer in range(mod) derived from *key*.

    Uses SHA‑256; the result is the integer value of the hex digest modulo *mod*.
    """
    h = hashlib.sha256(key.encode()).hexdigest()
    return int(h, 16) % mod

def _base36(num: int) -> str:
    """Convert a non‑negative integer to base‑36 representation.

    Uses digits 0‑9 and lowercase letters a‑z.
    """
    if num == 0:
        return "0"
    chars = []
    while num:
        num, rem = divmod(num, 36)
        chars.append("0123456789abcdefghijklmnopqrstuvwxyz"[rem])
    return "".join(reversed(chars))

def _gen_case_id(seed: str, idx: int) -> str:
    """Generate a unique case identifier.

    The identifier starts with ``v-`` followed by 1‑40 allowed characters.
    """
    raw = _hash_int(f"{seed}-{idx}", 36 ** 12)  # enough length
    b36 = _base36(raw)
    # truncate/pad to between 1 and 40 characters, keep it lowercase
    body = b36[:40]
    return f"v-{body}"

# ---------------------------------------------------------------------------
# Core generation logic
# ---------------------------------------------------------------------------

def _make_case(seed: str, idx: int, sample_no: int) -> Dict[str, Any]:
    """Create a single validation case.

    The *input* is a JSON object containing a ``records`` array.  Each record
    carries ``id``, ``value``, ``weight`` and optionally a flag indicating an
    inaccuracy.  The *expected* output follows the schema required by the skill.
    """
    # -------------------------------------------------------------------
    # Determine how many records this case will contain (1‑3)
    # -------------------------------------------------------------------
    rec_cnt = 1 + _hash_int(f"{seed}-{idx}-cnt", 3)  # yields 1‑3 records

    organized: List[Dict[str, Any]] = []
    inaccuracies: List[str] = []
    weighted_total = 0.0

    for r in range(rec_cnt):
        # Derive deterministic values for this record
        base_key = f"{seed}-{idx}-{r}"
        rec_id = f"rec{r}"
        # value: 0‑99 + 0.5 (float)
        val_int = _hash_int(base_key + "-val", 100)
        value = round(val_int + 0.5, 2)
        # weight: 1‑5 (float)
        weight = float(1 + _hash_int(base_key + "-wt", 5))
        # adjusted = value * weight (rounded to 2 decimals)
        adjusted = round(value * weight, 2)
        # Determine if this record is flagged as inaccurate (≈20% chance)
        inc_flag = _hash_int(base_key + "-inc", 10) < 2
        if inc_flag:
            inaccuracies.append(rec_id)
        organized.append({
            "id": rec_id,
            "value": value,
            "weight": weight,
            "adjusted": adjusted,
        })
        weighted_total += adjusted

    weighted_total = round(weighted_total, 2)

    # -------------------------------------------------------------------
    # Build the *input* JSON.  To vary layout we shuffle field order per case.
    # The shuffling is deterministic using the hash.
    # -------------------------------------------------------------------
    top_fields = [
        ("records", organized),
        ("description", f"Case generated from seed {seed!r}, index {idx}."),
        ("meta", {"sample_no": sample_no, "case_index": idx}),
    ]
    # Determine an order index: a small hash decides the permutation
    order_key = _hash_int(f"{seed}-{idx}-order", 6)
    if order_key == 0:
        ordered = top_fields
    elif order_key == 1:
        ordered = top_fields[::-1]
    elif order_key == 2:
        ordered = [top_fields[1], top_fields[0], top_fields[2]]
    elif order_key == 3:
        ordered = [top_fields[2], top_fields[1], top_fields[0]]
    elif order_key == 4:
        ordered = [top_fields[0], top_fields[2], top_fields[1]]
    else:
        ordered = [top_fields[2], top_fields[0], top_fields[1]]

    input_obj: Dict[str, Any] = {}
    for k, v in ordered:
        input_obj[k] = v

    case = {
        "id": _gen_case_id(seed, idx),
        "sample_no": sample_no,
        "input": input_obj,
        "expected": {
            "organized": organized,
            "inaccuracies": inaccuracies,
            "weighted_total": weighted_total,
        },
    }
    return case

# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0274")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases to generate per sample_no")
    args = parser.parse_args()

    # The family file defines a single sample_no: 274
    SAMPLE_NO = 274
    N = args.per_task

    for i in range(N):
        case = _make_case(args.seed, i, SAMPLE_NO)
        # Print one JSON object per line, compact representation
        print(json.dumps(case, separators=(",", ":")))

if __name__ == "__main__":
    main()
