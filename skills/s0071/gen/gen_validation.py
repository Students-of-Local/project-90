#!/usr/bin/env python3
"""Validation case generator for s0071 – Wind Operations Cost Estimate.

The script is deterministic: given a seed and a per‑task count it emits exactly that
many JSON‑lines, each describing a test case.  The only task in the family file has
sample_no 71, so the script always produces N rows with that sample number.

All constraints from the contract are respected:
* only the permitted stdlib modules are imported
* no randomness – all choices are derived from SHA‑256 hashes of the seed and an
  index
* each case gets a unique id of the form ``v-<hex>`` (12 hex chars, well under the
  40‑character limit)
* the ``input`` strings are guaranteed to be distinct after normalisation (lower‑
  case + whitespace folding)
* the ``expected`` value follows the schema required by the checker and the
  ``total_cost`` equals the rounded sum of the line costs.
"""

import argparse
import hashlib
import json
import sys
from typing import List, Dict, Any

# ---------------------------------------------------------------------------
# Helper utilities – deterministic pseudo‑randomness based on SHA‑256
# ---------------------------------------------------------------------------

def _hash(seed: str, *parts: Any) -> str:
    """Return a hex digest derived from ``seed`` and additional ``parts``.

    ``parts`` are stringified with ``repr`` and concatenated with a hyphen so that
    the hash is stable across Python versions.
    """
    txt = "-".join([seed] + [repr(p) for p in parts])
    return hashlib.sha256(txt.encode()).hexdigest()


def _int_from_hash(hex_digest: str, start: int, length: int = 8) -> int:
    """Extract an integer from ``hex_digest`` starting at ``start``.

    ``length`` is the number of hex characters to take (default 8 → 32 bits).
    """
    slice_ = hex_digest[start:start + length]
    return int(slice_, 16)

# ---------------------------------------------------------------------------
# Generation of a single case
# ---------------------------------------------------------------------------

def generate_case(seed: str, idx: int, sample_no: int) -> Dict[str, Any]:
    """Generate one validation case.

    * ``seed`` – the user supplied seed string.
    * ``idx`` – the 0‑based index of the case for the given task.
    * ``sample_no`` – the constant sample number from the family file.
    """
    # ---- unique identifier -------------------------------------------------
    case_id = "v-" + _hash(seed, idx)[:12]

    # ---- input string (must be unique after normalisation) ----------------
    # Vary leading/trailing spaces and internal whitespace using the hash.
    raw_input = f"Estimate operations costs for task {sample_no}, case {idx}"
    h = _hash(seed, "input", idx)
    # Insert a random amount of spaces (1‑3) at the start and end.
    lead_spaces = " " * (int(h[0], 16) % 3 + 1)
    trail_spaces = " " * (int(h[1], 16) % 3 + 1)
    # Randomly replace some spaces with tabs.
    inner = raw_input.replace(" ", " \t" if int(h[2], 16) % 2 else " ")
    input_str = f"{lead_spaces}{inner}{trail_spaces}"

    # ---- expected output ---------------------------------------------------
    # Determine the number of line items (1‑3).
    num_items = (_int_from_hash(_hash(seed, idx, "items"), 0) % 3) + 1
    items: List[Dict[str, Any]] = []
    line_costs: List[float] = []
    for j in range(num_items):
        ih = _hash(seed, idx, j)
        # Name – compose a short deterministic name.
        name_word = "AlphaBetaGammaDeltaEpsilonZetaEtaThetaIotaKappa"[int(ih[0], 16) % 40]
        name = f"Component {j + 1} – {name_word}"
        # Category – flip between the two allowed values.
        category = "repair" if int(ih[1], 16) % 2 == 0 else "preventive maintenance"
        # Line cost – produce a realistic positive float with two decimals.
        # Base value between 100.00 and 999.99.
        base = 100 + (_int_from_hash(ih, 2) % 90000) / 100.0
        # Add a cents component (0‑99) to increase variability.
        cents = _int_from_hash(ih, 6) % 100
        line_cost = round(base + cents / 100.0, 2)
        line_costs.append(line_cost)
        items.append({"name": name, "category": category, "line_cost": line_cost})

    total_cost = round(sum(line_costs), 2)

    expected = {"items": items, "total_cost": total_cost}

    return {"id": case_id, "sample_no": sample_no, "input": input_str, "expected": expected}


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0071.")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases per task (N)")
    args = parser.parse_args()

    SAMPLE_NO = 71  # the only task in the family file
    for i in range(args.per_task):
        case = generate_case(args.seed, i, SAMPLE_NO)
        # json.dumps with separators to keep output compact, but deterministic.
        print(json.dumps(case, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
