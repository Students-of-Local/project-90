#!/usr/bin/env python3
"""Validation case generator for family s0116.

The script is invoked as:
    python3 -I gen_validation.py --seed SEED --per-task N
where N is the number of cases to generate for each task (the family has a single task
with sample_no 116). It prints exactly N JSON lines, each representing a distinct test
case.

Only the standard library modules listed in the contract are used.
"""

import argparse
import hashlib
import json
import sys
from typing import List, Dict, Any

# ---------------------------------------------------------------------------
# Deterministic pseudo‑random helpers – we cannot import ``random``.
# ---------------------------------------------------------------------------

def _hash_int(seed: str, index: int) -> int:
    """Return a deterministic integer derived from ``seed`` and ``index``.

    The integer is the first 16 bytes of the SHA‑256 digest interpreted as a
    big‑endian unsigned integer.
    """
    h = hashlib.sha256(f"{seed}-{index}".encode()).digest()
    return int.from_bytes(h[:16], "big")


def _choose_from(seq: List[Any], rng: int) -> Any:
    """Pick an element from *seq* using *rng* as a source of entropy.

    ``rng`` is a non‑negative integer; the selection is ``seq[rng % len(seq)]``.
    """
    return seq[rng % len(seq)]


# ---------------------------------------------------------------------------
# Core case generation.
# ---------------------------------------------------------------------------

def generate_cases(seed: str, per_task: int) -> List[Dict[str, Any]]:
    """Generate validation cases for the single task of family s0116.

    Each case is a dictionary with the keys required by the validation harness:
    ``id``, ``sample_no``, ``input`` and ``expected``.
    """
    cases: List[Dict[str, Any]] = []

    # Fixed data for the family – the only task we need to handle.
    sample_no = 116
    classifications = [
        "Substandard",
        "Standard",
        "Preferred",
        "High Risk",
        "Low Risk",
    ]
    endorsements_pool = [
        "Endorsement A",
        "Endorsement B",
        "Endorsement C",
        "Endorsement D",
    ]
    rating_options = [
        "Apply Rating",
        "No Rating Needed",
        "Review Required",
    ]

    for i in range(per_task):
        rng = _hash_int(seed, i)
        # -------------------------------------------------------------------
        # Build deterministic fields.
        # -------------------------------------------------------------------
        # Unique identifier – use first 12 hex characters (allowed characters).
        id_suffix = hashlib.sha256(f"{seed}-{i}".encode()).hexdigest()[:12]
        case_id = f"v-{id_suffix}"

        # risk_id – a five‑digit number prefixed with 'R'.
        risk_num = (rng % 90000) + 10000  # ensures 5 digits, no leading zero.
        risk_id = f"R{risk_num:05d}"

        # classification – pick from the list.
        classification = _choose_from(classifications, rng // 7)

        # value_factor – between 0.1 (exclusive) and 1.0 (exclusive).
        vf_raw = (rng % 900) / 1000.0 + 0.1  # 0.1 .. 0.999
        value_factor = round(vf_raw, 3)

        # Base policy value – vary between 50,000 and 100,000.
        base_value = (rng % 50001) + 50000
        adjusted_value = round(base_value * value_factor, 2)

        # endorsements – decide inclusion using bits of the hash.
        endorsements: List[str] = []
        for idx, endorse in enumerate(endorsements_pool):
            if (rng >> (idx + 3)) & 1:
                endorsements.append(endorse)
        # Ensure we have at most three endorsements (already true) and keep order.

        # rating_decision – pick from the rating options.
        rating_decision = _choose_from(rating_options, rng // 13)

        # -------------------------------------------------------------------
        # Assemble expected output matching the schema.
        # -------------------------------------------------------------------
        expected = {
            "risk_id": risk_id,
            "classification": classification,
            "value_factor": value_factor,
            "adjusted_value": adjusted_value,
            "endorsements": endorsements,
            "rating_decision": rating_decision,
        }

        # -------------------------------------------------------------------
        # Craft a free‑form input string – must be unique (case‑insensitive).
        # -------------------------------------------------------------------
        input_str = (
            f"Risk {risk_id} is classified as {classification}. "
            f"Base policy value is ${base_value:,}."
        )

        # -------------------------------------------------------------------
        # Append the case.
        # -------------------------------------------------------------------
        case = {
            "id": case_id,
            "sample_no": sample_no,
            "input": input_str,
            "expected": expected,
        }
        cases.append(case)

    return cases


# ---------------------------------------------------------------------------
# Main entry point.
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0116.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation.")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per task (N).")
    args = parser.parse_args()

    if args.per_task <= 0:
        print("--per-task must be a positive integer", file=sys.stderr)
        return 1

    cases = generate_cases(args.seed, args.per_task)
    for case in cases:
        # json.dumps ensures proper escaping; we output one JSON object per line.
        print(json.dumps(case, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
