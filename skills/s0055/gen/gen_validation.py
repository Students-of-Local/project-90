#!/usr/bin/env python3
"""Validation case generator for task s0055.

Running example:
    python3 -I gen_validation.py --seed myseed --per-task 10

The script prints one JSON object per line with the fields:
    id, sample_no, input, expected
as required by the contract.
"""

import argparse
import hashlib
import json
import sys
from datetime import date, timedelta
from typing import List, Dict, Any

# ---------------------------------------------------------------------------
# Deterministic pseudo‑random helpers (no random module allowed).
# ---------------------------------------------------------------------------

def _hash_bytes(seed: str, index: int) -> bytes:
    """Return SHA‑256 digest of the seed together with the case index.

    The same seed and index always produce the same bytes.
    """
    h = hashlib.sha256()
    h.update(f"{seed}-{index}".encode())
    return h.digest()


def _rand_int(seed: str, index: int, low: int, high: int) -> int:
    """Deterministic integer in [low, high)."""
    b = _hash_bytes(seed, index)
    # Use the first 4 bytes as an unsigned integer.
    val = int.from_bytes(b[:4], "big")
    return low + (val % (high - low))


def _rand_choice(seed: str, index: int, choices: List[Any]) -> Any:
    """Deterministic choice from a non‑empty list."""
    return choices[_rand_int(seed, index, 0, len(choices))]

# ---------------------------------------------------------------------------
# Generation of a single case.
# ---------------------------------------------------------------------------

def generate_case(seed: str, case_idx: int) -> Dict[str, Any]:
    """Create one validation case.

    Returns a dictionary ready to be emitted as a JSON line.
    """
    # Unique id – 8 characters derived from the hash, prefixed by "v-".
    raw = _hash_bytes(seed, case_idx)
    id_suffix = "".join(
        [
            "0123456789abcdefghijklmnopqrstuvwxyz"[b % 36]
            for b in raw[:8]
        ]
    )
    case_id = f"v-{id_suffix}"  # length OK (1‑40 chars after v-)

    # Subject identifier – deterministic but varied.
    subj_num = _rand_int(seed, case_idx * 10 + 1, 1, 1000)
    subject_id = f"SUBJ{subj_num:04d}"

    # Number of scheduled visits (0‑3).
    visit_count = _rand_int(seed, case_idx * 10 + 2, 0, 4)

    # Pre‑chosen locations – ensure different locations when possible.
    locations = ["Room A", "Room B", "Clinic X", "Lab 1", "Ward 3"]

    visits: List[Dict[str, str]] = []
    for v_idx in range(visit_count):
        # Visit label.
        visit_label = f"Visit {v_idx + 1}"

        # Date – offset days from a base date.
        day_offset = _rand_int(seed, case_idx * 10 + 3 + v_idx, 0, 365)
        visit_date = (date(2023, 1, 1) + timedelta(days=day_offset)).isoformat()

        # Start time – hour between 08 and 16, minutes 00 or 30.
        hour = _rand_int(seed, case_idx * 10 + 4 + v_idx, 8, 17)
        minute = _rand_choice(seed, case_idx * 10 + 5 + v_idx, ["00", "30"])
        start_time = f"{hour:02d}:{minute}"
        # End time – exactly one hour later, same minute.
        end_hour = hour + 1
        end_time = f"{end_hour:02d}:{minute}"

        # Location – pick a distinct one per visit when possible.
        location = locations[v_idx % len(locations)]

        visits.append(
            {
                "visit": visit_label,
                "date": visit_date,
                "start": start_time,
                "end": end_time,
                "location": location,
            }
        )

    # Input description – varied phrasing to avoid duplicates after normalisation.
    # We include the subject_id and the number of visits.
    phrasing = [
        f"Schedule for {subject_id}: {visit_count} visit(s).",
        f"Create a schedule for subject {subject_id} with {visit_count} appointments.",
        f"Plan {visit_count} visit(s) for {subject_id} as required.",
    ]
    input_text = _rand_choice(seed, case_idx * 10 + 6, phrasing)

    expected = {
        "subject_id": subject_id,
        "scheduled_visits": visits,
    }

    return {
        "id": case_id,
        "sample_no": 55,
        "input": input_text,
        "expected": expected,
    }


# ---------------------------------------------------------------------------
# Main entry point.
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0055.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation.")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per sample_no.")
    args = parser.parse_args()

    seed = args.seed
    n = args.per_task

    for i in range(n):
        case = generate_case(seed, i)
        # Output one JSON object per line.
        json.dump(case, sys.stdout, ensure_ascii=False, separators=(",", ":"))
        sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
