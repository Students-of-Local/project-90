#!/usr/bin/env python3
"""Deterministic checker for iso6709-coord-convert (ISO 6709:2022 decimal degrees, 6 dp)."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    is_clean_number,
    make_classify,
    parse_abstain,
)

REQUIRED_INPUTS = ["coord_text", "precision_dp"]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    obj, errs = check_json_object_keys(output, {"lat", "lon"})
    if errs or obj is None:
        return errs
    fixes: list[str] = []
    lat, lon = obj["lat"], obj["lon"]
    if not is_clean_number(lat) or not (-90.0 <= float(lat) <= 90.0):
        fixes.append("FIX: 'lat' must be a finite number in [-90, 90].")
    if not is_clean_number(lon) or not (-180.0 <= float(lon) <= 180.0):
        fixes.append("FIX: 'lon' must be a finite number in [-180, 180].")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    obj, _ = check_json_object_keys(output, {"lat", "lon"})
    assert obj is not None
    exp = case["expected"]
    glat = round(float(obj["lat"]), 6)
    glon = round(float(obj["lon"]), 6)
    if glat != exp["lat"] or glon != exp["lon"]:
        return [f"FAIL: Expected ({exp['lat']}, {exp['lon']}), got ({glat}, {glon})."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
