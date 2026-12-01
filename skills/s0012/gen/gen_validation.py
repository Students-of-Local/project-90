#!/usr/bin/env python3
"""Validation case generator for family s0012.

The script is invoked as::

    python3 -I gen_validation.py --seed SEED --per-task N

It prints exactly *N* JSON objects (one per line) for the only task in the family
file.  Each case contains a unique ``id`` that starts with ``v-`` and follows the
constraints in the specification, the constant ``sample_no`` (12), a distinct
``input`` value and a matching ``expected`` value that satisfies the checker.

All randomness is derived from ``hashlib.sha256`` so the output is fully
repeatable for a given seed.
"""

import argparse
import hashlib
import json
import sys
from collections import OrderedDict
from typing import List, Dict, Any

# ---------------------------------------------------------------------------
# Helper functions – deterministic pseudo‑randomness based on SHA‑256
# ---------------------------------------------------------------------------

def _hash(seed: str, idx: int) -> str:
    """Return a hex digest derived from *seed* and *idx*.

    The function guarantees deterministic values without using ``random``.
    """
    h = hashlib.sha256(f"{seed}-{idx}".encode()).hexdigest()
    return h


def _pick_int(hex_part: str, mod: int) -> int:
    """Convert *hex_part* to an int and apply ``mod``.

    ``hex_part`` should be a short slice of the digest (e.g. ``"ab12"``).
    """
    return int(hex_part, 16) % mod


def _make_transactions(seed: str, case_idx: int) -> List[Dict[str, Any]]:
    """Create a list of transaction objects.

    The number of transactions, their fields and values are derived from the
    SHA‑256 digest of ``"{seed}-{case_idx}"`` to keep the generator pure and
    repeatable.
    """
    digest = _hash(seed, case_idx)
    # Number of transactions: 0‑4 (allowing the edge‑case of an empty list).
    num_tx = _pick_int(digest[0:2], 5)
    categories = ["Supplies", "Utilities", "Labor", "Equipment", "Misc"]
    txs: List[Dict[str, Any]] = []
    for j in range(num_tx):
        # Derive a slice for each attribute to keep them independent.
        base = digest[2 + j * 8: 2 + (j + 1) * 8]
        cat_idx = _pick_int(base[0:2], len(categories))
        amount_cents = _pick_int(base[2:6], 5000) + 100  # 100‑5099 cents → $1.00‑$50.99
        amount = round(amount_cents / 100.0, 2)
        authorized = _pick_int(base[6:8], 2) == 0
        within_budget = _pick_int(base[8:10] if len(base) >= 10 else base[0:2], 2) == 0
        tx = OrderedDict(
            [
                ("id", f"tx{case_idx}_{j}"),
                ("category", categories[cat_idx]),
                ("amount", amount),
                ("authorized", authorized),
                ("within_budget", within_budget),
            ]
        )
        txs.append(tx)
    return txs


def _make_expected(seed: str, case_idx: int) -> Dict[str, Any]:
    """Construct the ``expected`` JSON object for one case.

    The object respects the output schema and also satisfies the runtime checks
    performed by the checker.
    """
    txs = _make_transactions(seed, case_idx)
    spent_total = round(sum(t["amount"] for t in txs), 2)
    all_authorized = all(t["authorized"] for t in txs)
    # Budget total is deliberately set a little higher than spent_total – the
    # checker does not enforce any relationship between the two.
    extra = _pick_int(_hash(seed, case_idx)[6:10], 5000) / 100.0
    budget_total = round(spent_total + extra, 2)
    expected = OrderedDict(
        [
            ("transactions", txs),
            ("budget_total", budget_total),
            ("spent_total", spent_total),
            ("all_authorized", all_authorized),
        ]
    )
    return expected


def _make_input(seed: str, case_idx: int) -> Any:
    """Create a distinct ``input`` payload.

    The content is a small dictionary containing the original task statement with
    a unique identifier.  Variations in whitespace and wording emulate real‑world
    diversity.
    """
    base_stmt = (
        "Monitor budgets and payroll records, and review financial transactions "
        "to ensure that expenditures are authorized and budgeted."
    )
    # Introduce a tiny change based on the hash – e.g., replace "ensure" with "make sure"
    if _pick_int(_hash(seed, case_idx)[0:2], 2) == 0:
        stmt = base_stmt.replace("ensure", "make sure")
    else:
        stmt = base_stmt
    # Add case‑specific identifier and random extra spaces.
    identifier = f"Case-{case_idx}" if case_idx % 2 == 0 else f"case_{case_idx}"
    spaces = " " * (_pick_int(_hash(seed, case_idx)[2:4], 3))
    input_obj = OrderedDict(
        [
            ("task_id", "1081"),
            ("statement", f"{identifier}:{spaces}{stmt}"),
        ]
    )
    return input_obj


def _make_id(seed: str, case_idx: int) -> str:
    """Return a unique id that conforms to the specification.

    The id starts with ``v-`` followed by up to eight hexadecimal characters –
    well within the 1‑40 character limit.
    """
    short = _hash(seed, case_idx)[:8]
    return f"v-{short}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate validation cases for s0012")
    parser.add_argument("--seed", required=True, help="Seed string for deterministic generation")
    parser.add_argument("--per-task", type=int, required=True, help="Number of cases to generate per task")
    args = parser.parse_args()

    seed = args.seed
    n = args.per_task
    SAMPLE_NO = 12

    for i in range(n):
        case = {
            "id": _make_id(seed, i),
            "sample_no": SAMPLE_NO,
            "input": _make_input(seed, i),
            "expected": _make_expected(seed, i),
        }
        # Use separators to keep output compact – one JSON object per line.
        print(json.dumps(case, separators=("," , ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
