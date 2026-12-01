#!/usr/bin/env python3
"""Two-layer checker for s0285."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["system_name", "design_summary", "components", "installation_steps"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown code fences; output raw JSON only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top-level value must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: The object must have exactly these keys: " + ", ".join(KEYS) + ".")
        return fixes
    if not isinstance(obj["system_name"], str):
        fixes.append("FIX: system_name must be a string.")
    if not isinstance(obj["design_summary"], str):
        fixes.append("FIX: design_summary must be a string.")
    for k in ("components", "installation_steps"):
        v = obj[k]
        if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
            fixes.append(f"FIX: {k} must be an array of strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong JSON type.")
            continue
        if isinstance(exp[k], str):
            if obj[k].strip() != exp[k].strip():
                errors.append(f"FAIL: {k} differs from expected.")
        elif isinstance(exp[k], list):
            if [str(x).strip() for x in obj[k]] != [str(x).strip() for x in exp[k]]:
                errors.append(f"FAIL: {k} differs from expected.")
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
