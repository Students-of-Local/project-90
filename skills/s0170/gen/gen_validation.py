#!/usr/bin/env python3
"""Validation case generator for task s0170.

Runs as:
    python3 -I gen_validation.py --seed SEED --per-task N

It prints N JSON lines, each representing a test case that the skill must pass.
The script is deterministic – it derives all choices from SHA‑256 hashes of the
provided seed and the case index, never using the ``random`` module.
"""

import argparse
import hashlib
import json
import sys
from typing import List, Dict, Any

# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _hash_bytes(key: str) -> bytes:
    """Return deterministic bytes for *key* using SHA‑256.

    The function is a tiny wrapper around ``hashlib.sha256`` that always
    returns the raw digest (32 bytes).  All randomness in the generator comes
    from this function.
    """
    return hashlib.sha256(key.encode()).digest()


def _choose_status(byte_val: int, force_not_reported: bool = False) -> str:
    """Map a byte to one of the allowed status strings.

    If *force_not_reported* is True the function always returns "not_reported" –
    this guarantees that at least one case contains that status, which is a
    useful edge‑case for the skill.
    """
    if force_not_reported:
        return "not_reported"
    statuses = ["met", "partially_met", "not_met", "not_reported"]
    return statuses[byte_val % 4]


def _make_id(seed: str, idx: int) -> str:
    """Create a unique case id that respects the required pattern.

    The identifier starts with ``v-`` followed by 12 hex characters (12 ≤ 40).
    """
    suffix = hashlib.sha256(f"id-{seed}-{idx}".encode()).hexdigest()[:12]
    return f"v-{suffix}"


def _make_input(idx: int) -> str:
    """Create a distinct input string for each case.

    The wording varies slightly so that after lower‑casing and whitespace
    normalisation no two inputs are identical.
    """
    return f"Prepare report number {idx + 1} for sample 170."


def _make_report_title(seed: str, idx: int) -> str:
    h = hashlib.sha256(f"title-{seed}-{idx}".encode()).hexdigest()
    return f"Quarterly Report {h[:6].upper()}"


def _make_overall_summary(seed: str, idx: int) -> str:
    h = hashlib.sha256(f"summary-{seed}-{idx}".encode()).hexdigest()
    return f"Overall performance summary {h[:8]}"


def _make_objectives(seed: str, idx: int, force_not_reported: bool) -> List[Dict[str, str]]:
    """Generate a list of objective objects.

    The number of objectives is 1‑3, derived from the first byte of the hash.
    Each objective gets deterministic strings for its fields.
    """
    base_bytes = _hash_bytes(f"obj-count-{seed}-{idx}")
    count = (base_bytes[0] % 3) + 1  # 1, 2 or 3 objectives
    objs: List[Dict[str, str]] = []
    for j in range(count):
        # deterministic strings for objective and result
        obj_hash = hashlib.sha256(f"obj-{seed}-{idx}-{j}".encode()).hexdigest()
        objective = f"Objective {j + 1} ({obj_hash[:4]})"
        # a simple metric derived from the hash to keep it numeric‑looking
        metric = int(obj_hash[:6], 16) % 1000
        result = f"Result achieved with metric {metric}"
        # choose status – the very first case forces "not_reported"
        status_byte = _hash_bytes(f"status-{seed}-{idx}-{j}")[0]
        status = _choose_status(status_byte, force_not_reported and j == 0)
        objs.append({
            "objective": objective,
            "status": status,
            "result": result,
        })
    return objs


# ---------------------------------------------------------------------------
# Main generation routine
# ---------------------------------------------------------------------------

def generate_cases(seed: str, per_task: int) -> None:
    """Generate *per_task* validation cases for the single sample number.

    The function writes one JSON object per line to ``stdout``.  Each object
    follows the contract required by the meta‑checker.
    """
    sample_no = 170
    for i in range(per_task):
        case_id = _make_id(seed, i)
        input_str = _make_input(i)
        # The first case is forced to contain at least one "not_reported" status.
        force_not_reported = (i == 0)
        expected = {
            "report_title": _make_report_title(seed, i),
            "objectives": _make_objectives(seed, i, force_not_reported),
            "overall_summary": _make_overall_summary(seed, i),
        }
        case: Dict[str, Any] = {
            "id": case_id,
            "sample_no": sample_no,
            "input": input_str,
            "expected": expected,
        }
        # Output a single line JSON object.
        json.dump(case, sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0170.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per sample_no")
    args = parser.parse_args()

    if args.per_task <= 0:
        print("--per-task must be a positive integer", file=sys.stderr)
        return 1

    generate_cases(args.seed, args.per_task)
    return 0


if __name__ == "__main__":
    sys.exit(main())
