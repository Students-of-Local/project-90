#!/usr/bin/env python3
"""Validation case generator for s0158.

Generates N validation cases for the single task with sample_no 158. The output
conforms to the contract described in the problem statement. All randomness is
derived deterministically from the supplied seed using SHA‑256, so the same
seed always yields the same cases.
"""

import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

# ---------------------------------------------------------------------------
# Deterministic pseudo‑random helpers
# ---------------------------------------------------------------------------

def _hash_bytes(seed: str, index: int) -> bytes:
    """Return 32‑byte SHA‑256 digest of ``"{seed}-{index}"``.

    The function is the sole source of variability; no ``random`` module is used.
    """
    h = hashlib.sha256()
    h.update(f"{seed}-{index}".encode())
    return h.digest()


def _int_from_bytes(b: bytes) -> int:
    """Convert a sequence of bytes to a non‑negative integer.

    ``int.from_bytes`` with big‑endian ordering provides a deterministic mapping.
    """
    return int.from_bytes(b, "big")

# ---------------------------------------------------------------------------
# Data pools – invented, neutral content only
# ---------------------------------------------------------------------------

_PLACE_NAMES = [
    "Arlington", "Bayside", "Cedarfield", "Dunhaven", "Eastridge",
    "Frostgate", "Greendale", "Harborview", "Ivytown", "Juniper Hollow",
]

_VIOLATION_TEMPLATES = [
    "Late shipment",
    "Missing customs paperwork",
    "Incorrect quantity recorded",
    "Origin/destination mismatch",
    "Policy code XYZ not applied",
]

# ---------------------------------------------------------------------------
# Core case builder
# ---------------------------------------------------------------------------

def build_case(seed: str, idx: int, sample_no: int) -> dict:
    """Return a single validation case dictionary.

    The structure matches the required output format:
    ``{"id": ..., "sample_no": ..., "input": ..., "expected": ...}``
    """
    # ----- deterministic hash ------------------------------------------------
    digest = _hash_bytes(seed, idx)
    # Use slices of the digest for different fields
    # (all slices are 4‑byte chunks; converting to int yields a wide range).
    int_a = _int_from_bytes(digest[0:4])
    int_b = _int_from_bytes(digest[4:8])
    int_c = _int_from_bytes(digest[8:12])
    int_d = _int_from_bytes(digest[12:16])
    int_e = _int_from_bytes(digest[16:20])
    int_f = _int_from_bytes(digest[20:24])

    # ----- id ---------------------------------------------------------------
    # 12 hex chars = 12 characters, within the 1‑40 limit after the "v-" prefix.
    case_id = f"v-{digest.hex()[:12]}"

    # ----- input ------------------------------------------------------------
    # Ensure uniqueness even after lower‑casing / whitespace folding.
    # We embed the index and a short hash fragment.
    input_str = f"Case {idx} – {digest.hex()[:6]}"

    # ----- expected fields ---------------------------------------------------
    # record_id – a neutral identifier, using the first 8 hex chars.
    record_id = f"REC-{digest.hex()[:8]}"

    # shipment_date – deterministic date between 2000‑01‑01 and 2025‑12‑31.
    base = date(2000, 1, 1)
    days_offset = int_a % 9500  # about 26 years range.
    shipment_date = (base + timedelta(days=days_offset)).isoformat()

    # quantity – non‑negative integer, allowing zero.
    quantity = int_b % 1001  # 0‑1000 inclusive.

    # origin / destination – pick from the place list, ensuring they differ.
    origin = _PLACE_NAMES[int_c % len(_PLACE_NAMES)]
    # Choose destination ensuring it's not the same as origin.
    dest_index = (int_d % (len(_PLACE_NAMES) - 1))
    if dest_index >= _PLACE_NAMES.index(origin):
        dest_index += 1
    destination = _PLACE_NAMES[dest_index]

    # Decide compliance flag. We make it true when we generate zero violations.
    # ``int_e % 5`` gives a small distribution; value 0 => compliant.
    compliant_flag = (int_e % 5) == 0

    # Violations – empty when compliant, otherwise 1‑3 items.
    violations = []
    if not compliant_flag:
        # Number of violations: 1‑3 based on another slice.
        count = (int_f % 3) + 1
        for i in range(count):
            tmpl = _VIOLATION_TEMPLATES[(int_f + i) % len(_VIOLATION_TEMPLATES)]
            violations.append(tmpl)
    else:
        # Ensure empty list when compliant.
        violations = []

    expected = {
        "record_id": record_id,
        "shipment_date": shipment_date,
        "quantity": quantity,
        "origin": origin,
        "destination": destination,
        "policy_compliant": compliant_flag,
        "violations": violations,
    }

    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_str,
        "expected": expected,
    }


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0158.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation.")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per sample_no.")
    args = parser.parse_args()

    SAMPLE_NO = 158  # from the family file
    for i in range(args.per_task):
        case = build_case(args.seed, i, SAMPLE_NO)
        # Ensure each line is a single JSON object (no trailing commas).
        json.dump(case, sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
