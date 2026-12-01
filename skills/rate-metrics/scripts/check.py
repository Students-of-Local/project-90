#!/usr/bin/env python3
"""Two-layer checker for the rate-metrics skill. Standard library only."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

UNITS = {"percent", "ratio", "count", "average"}
REQUIRED = ["metric", "formula", "numerator", "denominator", "result", "unit"]
FENCE = re.compile(r"```")


def _parse(output: str) -> tuple[dict[str, Any] | None, list[str]]:
    fixes: list[str] = []
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty. Return one JSON object."]
    if FENCE.search(text):
        fixes.append("FIX: Remove the ``` markdown fences; output raw JSON only.")
        text = FENCE.sub("", text).strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, fixes + ["FIX: Output is not valid JSON. Return one JSON object with the required keys."]
    if not isinstance(obj, dict):
        return None, fixes + ["FIX: The top-level value must be a JSON object."]
    return obj, fixes


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _schema_fixes(obj: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    for key in REQUIRED:
        if key not in obj:
            fixes.append(f"FIX: Missing required key '{key}'.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    for key in ("numerator", "denominator", "result"):
        if key in obj and not _num(obj[key]):
            fixes.append(f"FIX: '{key}' must be a number, not a string.")
    if "unit" in obj and obj["unit"] not in UNITS:
        fixes.append(f"FIX: 'unit' must be one of percent, ratio, count, average.")
    if _num(obj.get("denominator")) and obj["denominator"] == 0:
        fixes.append("FIX: Denominator is 0; the input is invalid, do not divide by zero.")
    return fixes


def _arith_fixes(obj: dict[str, Any]) -> list[str]:
    n, d, r, u = obj.get("numerator"), obj.get("denominator"), obj.get("result"), obj.get("unit")
    if not (_num(n) and _num(d) and _num(r)) or d == 0 or u not in UNITS:
        return []
    expected = n / d * 100 if u == "percent" else n / d
    if u == "count":
        expected = n
    if abs(round(expected, 2) - r) > 0.011:
        return [f"FIX: 'result' should be {round(expected, 2)} (numerator / denominator, scaled by unit); recompute."]
    return []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    fixes += _schema_fixes(obj)
    if not fixes:
        fixes += _arith_fixes(obj)
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return [e.replace("FIX:", "FAIL:") for e in errors]
    expected = case.get("expected", {})
    obj, _ = _parse(output)
    assert obj is not None
    for key in ("numerator", "denominator", "unit"):
        if key in expected and obj.get(key) != expected[key]:
            errors.append(f"FAIL: '{key}' is {obj.get(key)!r}, expected {expected[key]!r}.")
    if "result" in expected and _num(obj.get("result")):
        if abs(obj["result"] - expected["result"]) > 0.011:
            errors.append(f"FAIL: 'result' is {obj['result']}, expected {expected['result']}.")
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
