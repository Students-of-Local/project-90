#!/usr/bin/env python3
"""Two-layer checker for s0315.

Layer 1 check_runtime sees only the input and the output.
Layer 2 check_grade adds comparison against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object with no fences or prose."]


def _type_fixes(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("deliverable", "standards_checked", "all_standards_met", "submit"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if "deliverable" in obj and not isinstance(obj["deliverable"], str):
        fixes.append("FIX: 'deliverable' must be a string.")
    if "standards_checked" in obj:
        sc = obj["standards_checked"]
        if not isinstance(sc, list):
            fixes.append("FIX: 'standards_checked' must be an array.")
        else:
            for i, item in enumerate(sc):
                if not isinstance(item, dict) or not isinstance(item.get("standard"), str) or not isinstance(item.get("met"), bool):
                    fixes.append(f"FIX: standards_checked[{i}] needs string 'standard' and boolean 'met'.")
    for key in ("all_standards_met", "submit"):
        if key in obj and not isinstance(obj[key], bool):
            fixes.append(f"FIX: '{key}' must be a JSON boolean true or false.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = _type_fixes(obj)
    if fixes:
        return fixes
    all_met = all(item["met"] for item in obj["standards_checked"]) if obj["standards_checked"] else True
    if obj["all_standards_met"] != all_met:
        fixes.append("FIX: 'all_standards_met' must be true only if every standard has met=true.")
    if obj["submit"] != obj["all_standards_met"]:
        fixes.append("FIX: 'submit' must equal 'all_standards_met'.")
    return fixes


def _canon(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _canon(obj[k]) for k in sorted(obj)}
    if isinstance(obj, list):
        return [_canon(x) for x in obj]
    if isinstance(obj, str):
        return obj.strip()
    return obj


def _strict_equal(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return [e.replace("FIX:", "FAIL:") for e in errors]
    obj = json.loads(output)
    expected = case["expected"]
    if not _strict_equal(_canon(obj), _canon(expected)):
        errors.append("FAIL: Output does not match expected submission record.")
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
