"""Deterministic checker for budget-variance (promoted from f2f04a7b registry row; exact cent math)."""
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

REQUIRED_INPUTS = ["month", "categories"]


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    val, errs = check_json_object_keys(
        output,
        {"month", "items", "total_planned_cents", "total_actual_cents", "total_variance_cents", "total_variance_pct"},
    )
    if errs or val is None:
        return errs

    fixes: list[str] = []
    if not isinstance(val["month"], str) or not val["month"].strip():
        fixes.append("FIX: 'month' must be a YYYY-MM string.")
    items = val["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: 'items' must be a non-empty list.")
        return fixes

    sum_p = sum_a = sum_v = 0
    for i, it in enumerate(items):
        if not isinstance(it, dict) or set(it.keys()) != {"category", "planned_cents", "actual_cents", "variance_cents", "variance_pct", "status"}:
            fixes.append(f"FIX: items[{i}] missing required variance keys.")
            continue
        p, a, v = it["planned_cents"], it["actual_cents"], it["variance_cents"]
        if any(isinstance(x, bool) or not isinstance(x, int) for x in (p, a, v)):
            fixes.append(f"FIX: items[{i}] cent amounts must be integers.")
            continue
        if v != a - p:
            fixes.append(f"FIX: items[{i}] variance_cents ({v}) != actual_cents - planned_cents ({a - p}).")
        want_st = "over" if v > 0 else ("under" if v < 0 else "on_budget")
        if it["status"] != want_st:
            fixes.append(f"FIX: items[{i}] status {it['status']!r} != {want_st!r}.")
        sum_p += p
        sum_a += a
        sum_v += v

    if not fixes:
        if val["total_planned_cents"] != sum_p or val["total_actual_cents"] != sum_a or val["total_variance_cents"] != sum_v:
            fixes.append("FIX: Total planned/actual/variance cents do not equal the sum of item rows.")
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
