#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VERDICTS = {"compliant", "non-compliant"}
REASONS = {
    "method matches statutory requirement",
    "method differs from statutory requirement",
}
CATEGORIES = {"cash", "accrual", "hybrid"}
KEYS = ["entity", "method_category", "verdict", "reason"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no prose or fences."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Use exactly the keys entity, method_category, verdict, reason.")
    if obj.get("method_category") not in CATEGORIES:
        fixes.append("FIX: method_category must be cash, accrual, or hybrid.")
    if obj.get("verdict") not in VERDICTS:
        fixes.append("FIX: verdict must be compliant or non-compliant.")
    if obj.get("reason") not in REASONS:
        fixes.append("FIX: reason must be one of the two fixed strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, _ = _parse(output)
    if obj is None:
        return errors or ["FAIL: not parseable"]
    exp = case["expected"]
    for k in KEYS:
        if k not in exp:
            continue
        got, want = obj.get(k), exp[k]
        if type(got) is not type(want) or got != want:
            errors.append(f"FAIL: {k} expected {want!r} got {got!r}")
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
