#!/usr/bin/env python3
"""Deterministic checker for s0333: network size adjustment."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ACTIONS = {"grow", "keep", "shrink"}
KEYS = ["segment", "required_units", "current_units", "action"]


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return json.loads(text)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty. Return one JSON object with keys segment, required_units, current_units, action."]
    try:
        obj = _parse(output)
    except Exception:
        return ["FIX: Output must be a single valid JSON object with no extra prose."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys segment, required_units, current_units, action.")
    if not isinstance(obj.get("segment"), str):
        fixes.append("FIX: segment must be a string copied exactly from the input.")
    for k in ("required_units", "current_units"):
        v = obj.get(k)
        if type(v) is not int or v < 0:
            fixes.append(f"FIX: {k} must be a non-negative integer (JSON number, not a string).")
    if obj.get("action") not in ACTIONS:
        fixes.append("FIX: action must be one of grow, keep, shrink.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj["segment"] != exp["segment"]:
        errors.append("FAIL: segment does not match expected.")
    if type(obj["required_units"]) is not int or obj["required_units"] != exp["required_units"]:
        errors.append("FAIL: required_units does not match expected.")
    if type(obj["current_units"]) is not int or obj["current_units"] != exp["current_units"]:
        errors.append("FAIL: current_units does not match expected.")
    if obj["action"] != exp["action"]:
        errors.append("FAIL: action does not match expected.")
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
