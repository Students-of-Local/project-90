#!/usr/bin/env python3
"""
Validation case generator for task s0052.
Generates exactly N (= --per-task) cases for each sample_no defined in the family file.
All cases are deterministic and derived from the provided seed – no randomness module is used.
"""

import argparse
import hashlib
import json
import sys
from typing import List, Dict, Any

# ------------------------------------------------------------
# Helper deterministic pseudo‑random utilities based on SHA‑256
# ------------------------------------------------------------

def _hash(seed: str) -> str:
    """Return a hex digest for the given seed string."""
    return hashlib.sha256(seed.encode()).hexdigest()

def _float_from_hash(hex_part: str) -> float:
    """Convert a hex substring to a float in [0, 1)."""
    # Use up to 12 hex chars (48 bits) for good precision.
    value = int(hex_part, 16)
    max_val = 1 << (4 * len(hex_part))
    return value / max_val

# ------------------------------------------------------------
# Core case generation
# ------------------------------------------------------------

def generate_cases(seed: str, per_task: int) -> List[Dict[str, Any]]:
    """Generate validation cases for the single task in s0052.

    Each case is a dict ready to be serialised as a JSON line with the keys:
        id, sample_no, input, expected
    """
    sample_no = 52  # from the family file
    cases: List[Dict[str, Any]] = []
    currency_choices = ["USD", "EUR", "GBP", "JPY", "CAD", "AUD", "CHF"]

    for i in range(per_task):
        # -----------------------------------------------------------------
        # Deterministic identifiers and numbers derived from the seed
        # -----------------------------------------------------------------
        base_hash = _hash(f"{seed}-{sample_no}-{i}")
        # id – starts with v- and contains only hex characters (0‑9a‑f)
        case_id = f"v-{base_hash[:12]}"

        # Input – a short, unique sentence (different after lower‑casing)
        case_input = f"Generate budget summary for case {i}."

        # budget_id – a short string based on hash
        budget_id = f"BUD-{base_hash[:8].upper()}"
        # currency – pick by hashing another slice
        currency_index = int(base_hash[8:10], 16) % len(currency_choices)
        currency = currency_choices[currency_index]
        # total_planned – between 1,000 and 10,000 (inclusive)
        total_planned_raw = int(base_hash[10:14], 16)  # 0‑65535
        total_planned = 1000 + (total_planned_raw % 9001)
        total_planned = round(float(total_planned), 2)

        # total_disbursed – special edge cases for first two rows
        if i == 0:
            total_disbursed = 0.0
        elif i == 1:
            total_disbursed = total_planned
        else:
            prop = _float_from_hash(base_hash[14:22])  # ~0‑1
            total_disbursed = round(total_planned * prop, 2)
        # remaining and percent_used derived from the above values
        remaining = round(total_planned - total_disbursed, 2)
        percent_used = round((total_disbursed / total_planned) * 100 if total_planned != 0 else 0, 2)

        expected = {
            "budget_id": budget_id,
            "currency": currency,
            "total_planned": total_planned,
            "total_disbursed": total_disbursed,
            "remaining": remaining,
            "percent_used": percent_used,
        }

        case = {
            "id": case_id,
            "sample_no": sample_no,
            "input": case_input,
            "expected": expected,
        }
        cases.append(case)
    return cases

# ------------------------------------------------------------
# Main entry point
# ------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0052")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per sample_no (N)")
    args = parser.parse_args()

    cases = generate_cases(args.seed, args.per_task)
    for case in cases:
        # Each line must be a single JSON object
        json_line = json.dumps(case, ensure_ascii=False)
        print(json_line)
    return 0

if __name__ == "__main__":
    sys.exit(main())
