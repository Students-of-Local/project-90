#!/usr/bin/env python3
"""Two-layer checker for s1346 (locate tower sites with mapping-software export)."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

MATCH = ["found", "not_in_map"]
STATES = ["active", "decommissioned", "pending", "not_found"]
ACCESS = ["paved", "gravel", "trail_4wd", "not_found"]
KEYS = ["work_order_no", "match", "latitude", "longitude", "record_state", "access"]
TOL = 1e-9


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input)
    except (TypeError, ValueError):
        return str(case_input)


def _parse(output: str):
    text = output.strip() if isinstance(output, str) else ""
    if not text:
        return None, ["FIX: Output is empty. Print the JSON object."]
    if text.startswith("```"):
        return None, ["FIX: Remove the ``` fences; print only the JSON object."]
    try:
        data = json.loads(text)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Print one JSON object like {\"results\": [...]}."]
    return data, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(data, dict) or set(data.keys()) != {"results"}:
        return ["FIX: The top level must be an object with exactly one key, \"results\"."]
    results = data["results"]
    if not isinstance(results, list) or not results:
        return ["FIX: \"results\" must be a non-empty list, one entry per work order."]
    text = _input_text(case_input)
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", text)]
    for i, item in enumerate(results, 1):
        tag = "results[%d]" % i
        if not isinstance(item, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(item.keys()) != set(KEYS):
            fixes.append("FIX: %s must have exactly the keys %s." % (tag, ", ".join(KEYS)))
            continue
        won = item["work_order_no"]
        if not isinstance(won, str) or won not in text:
            fixes.append("FIX: %s work_order_no must be copied exactly from a work order." % tag)
        if item["match"] not in MATCH or not isinstance(item["match"], str):
            fixes.append("FIX: %s match must be found or not_in_map." % tag)
        if not isinstance(item["record_state"], str) or item["record_state"] not in STATES:
            fixes.append("FIX: %s record_state must be one of %s." % (tag, ", ".join(STATES)))
        if not isinstance(item["access"], str) or item["access"] not in ACCESS:
            fixes.append("FIX: %s access must be one of %s." % (tag, ", ".join(ACCESS)))
        for k in ("latitude", "longitude"):
            if not _isnum(item[k]):
                fixes.append("FIX: %s %s must be a JSON number, not text." % (tag, k))
        if fixes:
            continue
        if item["match"] == "not_in_map":
            if item["latitude"] != 0 or item["longitude"] != 0 or item["record_state"] != "not_found" or item["access"] != "not_found":
                fixes.append("FIX: %s is not_in_map, so latitude and longitude are 0.0 and record_state and access are not_found." % tag)
        else:
            if item["record_state"] == "not_found" or item["access"] == "not_found":
                fixes.append("FIX: %s is found, so record_state and access must come from the map row." % tag)
            for k in ("latitude", "longitude"):
                if not any(abs(n - item[k]) < 1e-9 for n in nums):
                    fixes.append("FIX: %s %s %s does not appear in the map export; copy it exactly from the row with the same site ID." % (tag, k, item[k]))
    return fixes


def _cmp(exp: Any, got: Any, path: str, errors: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errors.append("FAIL: %s should be an object." % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errors.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errors)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errors.append("FAIL: %s should be a list of length %d." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errors)
    elif isinstance(exp, bool):
        if got is not exp:
            errors.append("FAIL: %s wrong boolean." % path)
    elif isinstance(exp, (int, float)):
        if not _isnum(got) or abs(float(got) - float(exp)) > TOL:
            errors.append("FAIL: %s expected %r, got %r." % (path, exp, got))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errors.append("FAIL: %s expected %r, got %r." % (path, exp, got))
    elif exp != got:
        errors.append("FAIL: %s mismatch." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    data, bad = _parse(output)
    if bad:
        return errors or bad
    _cmp(case["expected"], data, "$", errors)
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case["input"], output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
