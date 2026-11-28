"""Deterministic checker for split-bill-calc (promoted from f2f04a7b; exact-cent proportional bill split)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
)

REQUIRED_INPUTS = ["receipt_note", "tax_cents", "tip_cents"]


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    val, errs = check_json_object_keys(output, {"shares", "subtotal_cents", "tax_cents", "tip_cents", "grand_total_cents"})
    if errs or val is None:
        return errs

    fixes: list[str] = []
    for k in ("subtotal_cents", "tax_cents", "tip_cents", "grand_total_cents"):
        if isinstance(val[k], bool) or not isinstance(val[k], int) or val[k] < 0:
            fixes.append(f"FIX: '{k}' must be a non-negative integer cent amount.")
    shares = val["shares"]
    if not isinstance(shares, dict) or not shares:
        fixes.append("FIX: 'shares' must be a non-empty object mapping diner name -> integer cents.")
        return fixes
    if not fixes:
        if val["subtotal_cents"] + val["tax_cents"] + val["tip_cents"] != val["grand_total_cents"]:
            fixes.append("FIX: subtotal_cents + tax_cents + tip_cents must equal grand_total_cents.")
        share_sum = 0
        for name, amt in shares.items():
            if not isinstance(name, str) or not name.strip() or isinstance(amt, bool) or not isinstance(amt, int) or amt < 0:
                fixes.append(f"FIX: Invalid share entry {name!r}: {amt!r}.")
            else:
                share_sum += amt
        if not fixes and share_sum != val["grand_total_cents"]:
            fixes.append(f"FIX: sum(shares) ({share_sum}) != grand_total_cents ({val['grand_total_cents']}).")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    got = json.loads(output.strip())
    exp = case["expected"]
    if got != exp:
        return [f"FAIL: Expected {exp!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)

if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
