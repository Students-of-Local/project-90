"""Deterministic checker for nutrition-label-rounding (21 CFR 101.9(c) & (d)(7)(ii))."""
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

REQUIRED_INPUTS = ["nutrients_per_serving", "population", "dv_basis"]

DECLARED_KEYS = {
    "calories",
    "total_fat_g",
    "saturated_fat_g",
    "trans_fat_g",
    "cholesterol_mg",
    "sodium_mg",
    "total_carbohydrate_g",
    "dietary_fiber_g",
    "total_sugars_g",
    "added_sugars_g",
    "protein_g",
}

DV_KEYS = {
    "total_fat_pct_dv",
    "saturated_fat_pct_dv",
    "cholesterol_pct_dv",
    "sodium_pct_dv",
    "total_carbohydrate_pct_dv",
    "dietary_fiber_pct_dv",
    "added_sugars_pct_dv",
    "protein_pct_dv",
}


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs

    val, errs = check_json_object_keys(output, {"declared", "percent_dv"})
    if errs or val is None:
        return errs

    fixes: list[str] = []
    decl = val["declared"]
    dv = val["percent_dv"]
    if not isinstance(decl, dict) or set(decl.keys()) != DECLARED_KEYS:
        fixes.append(f"FIX: 'declared' must be an object with exact keys {sorted(DECLARED_KEYS)}.")
    else:
        for k, v in decl.items():
            if isinstance(v, bool) or not isinstance(v, (int, float, str)):
                fixes.append(f"FIX: declared.{k} must be a number or FDA threshold string ('<1' / '<5').")
    if not isinstance(dv, dict) or set(dv.keys()) != DV_KEYS:
        fixes.append(f"FIX: 'percent_dv' must be an object with exact keys {sorted(DV_KEYS)}.")
    else:
        for k, v in dv.items():
            if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                fixes.append(f"FIX: percent_dv.{k} must be a non-negative integer whole percent per 21 CFR 101.9(d)(7)(ii).")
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
