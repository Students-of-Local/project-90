#!/usr/bin/env python3
"""Two-layer checker for s0170."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ALLOWED_STATUS = {"met", "partially_met", "not_met"}
SUMMARY_FOR = {
    "met": "Objective met.",
    "partially_met": "Objective partially met.",
    "not_met": "Objective not met.",
}
KEYS = ["objective", "status", "target_value", "actual_value", "variance", "achievement_pct", "summary"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown code fences; output a bare JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly these keys: " + ", ".join(KEYS) + ".")
    if not isinstance(obj.get("objective"), str):
        fixes.append("FIX: 'objective' must be a string.")
    for k in ("target_value", "actual_value", "variance", "achievement_pct"):
        if not _is_num(obj.get(k)):
            fixes.append(f"FIX: '{k}' must be a number, not a string.")
    if obj.get("status") not in ALLOWED_STATUS:
        fixes.append("FIX: 'status' must be one of met, partially_met, not_met.")
    if obj.get("summary") != SUMMARY_FOR.get(obj.get("status")):
        fixes.append("FIX: 'summary' must match the status sentence exactly.")
    if _is_num(obj.get("target_value")) and _is_num(obj.get("actual_value")) and _is_num(obj.get("variance")):
        if abs(obj["variance"] - (obj["actual_value"] - obj["target_value"])) > 1e-6:
            fixes.append("FIX: 'variance' must equal actual_value - target_value.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if k not in exp:
            continue
        ev, gv = exp[k], obj.get(k)
        if isinstance(ev, bool) or isinstance(gv, bool):
            if type(ev) is not type(gv) or ev != gv:
                errors.append(f"FAIL: '{k}' mismatch.")
        elif isinstance(ev, (int, float)):
            if not _is_num(gv) or abs(gv - ev) > 0.005:
                errors.append(f"FAIL: '{k}' expected {ev}, got {gv}.")
        else:
            if type(gv) is not type(ev) or gv != ev:
                errors.append(f"FAIL: '{k}' expected {ev!r}, got {gv!r}.")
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
