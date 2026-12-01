#!/usr/bin/env python3
"""Validation case generator for task 68 (Loss Prevention Managers).

The script is invoked as::

    python3 -I gen_validation.py --seed SEED --per-task N

It prints **N** JSON lines, each describing a test case that the skill must pass.
The output schema follows the specification in the problem statement.

The generator is deterministic – it derives all pseudo‑random values from SHA‑256
hashes of the provided seed combined with case indices.  No external randomness or
files are used.
"""

import argparse
import hashlib
import json
import sys
from collections import OrderedDict
from typing import List, Dict, Any

# ---------------------------------------------------------------------------
# Deterministic pseudo‑random helpers
# ---------------------------------------------------------------------------

def _hash_int(key: str) -> int:
    """Return an integer derived from SHA‑256 of *key*.

    The full hex digest is interpreted as a base‑16 integer.
    """
    return int(hashlib.sha256(key.encode()).hexdigest(), 16)


def _choose(seq: List[Any], seed: int) -> Any:
    """Choose an element from *seq* using *seed*.

    ``seed`` is any integer; the choice is ``seq[seed % len(seq)]``.
    """
    return seq[seed % len(seq)]

# ---------------------------------------------------------------------------
# Family description (hard‑coded – only one task for this wave)
# ---------------------------------------------------------------------------
FAMILY = {
    "sample_no": 68,
    "task_id": "15781",
    "statement": "Review loss prevention exception reports and cash discrepancies to ensure adherence to guidelines."
}

# ---------------------------------------------------------------------------
# Core case construction
# ---------------------------------------------------------------------------
def make_case(seed: str, idx: int) -> Dict[str, Any]:
    """Create a single validation case.

    * ``seed`` – the user supplied seed string.
    * ``idx``  – case index, 0‑based.
    """
    # Unique identifier – first 8 hex chars of a hash, prefixed with "v-"
    case_id = f"v-{hashlib.sha256(f'{seed}-{idx}'.encode()).hexdigest()[:8]}"

    # Derive a base integer for this case
    base = _hash_int(f"{seed}-{idx}")

    # Number of report records (1‑4)
    num_reports = 1 + (base % 4)

    reviewed: List[Dict[str, Any]] = []
    for j in range(num_reports):
        sub = _hash_int(f"{seed}-{idx}-{j}")
        # Choose a type among three options
        typ = _choose(["cash", "inventory", "theft"], sub)
        # Boolean adherent flag
        adherent = ((sub >> 2) & 1) == 0
        # Reason wording – vary a bit
        if adherent:
            reason = "No issues detected."
        else:
            reason = "Discrepancy exceeds allowed limit."
        # Record identifier – make it unique across all cases
        record_id = f"R{idx:02d}{j}"
        # Vary the order of keys for some records to emulate layout differences
        if (sub >> 3) & 1:
            # order: type, record_id, adherent, reason
            item = OrderedDict([
                ("type", typ),
                ("record_id", record_id),
                ("adherent", adherent),
                ("reason", reason),
            ])
        else:
            # order: record_id, type, adherent, reason (the canonical order)
            item = OrderedDict([
                ("record_id", record_id),
                ("type", typ),
                ("adherent", adherent),
                ("reason", reason),
            ])
        reviewed.append(item)

    # Summary counts
    total = len(reviewed)
    adherent_cnt = sum(1 for r in reviewed if r["adherent"])
    non_adherent_cnt = total - adherent_cnt

    summary = OrderedDict([
        ("total", total),
        ("adherent", adherent_cnt),
        ("non_adherent", non_adherent_cnt),
    ])

    # Input payload – varies layout a little (key order) and adds a dummy field
    if (base >> 5) & 1:
        input_obj = OrderedDict([
            ("extra_info", "generated case"),
            ("reports", reviewed),
        ])
    else:
        input_obj = OrderedDict([
            ("reports", reviewed),
            ("extra_info", "generated case"),
        ])

    expected = OrderedDict([
        ("reviewed", reviewed),
        ("summary", summary),
    ])

    case = {
        "id": case_id,
        "sample_no": FAMILY["sample_no"],
        "input": input_obj,
        "expected": expected,
    }
    return case


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0068.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation.")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per task (N).")
    args = parser.parse_args()

    N = args.per_task
    for i in range(N):
        case = make_case(args.seed, i)
        # json.dumps respects dict insertion order (Python 3.7+), giving us the layout
        # variations we introduced via OrderedDict.
        print(json.dumps(case, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
