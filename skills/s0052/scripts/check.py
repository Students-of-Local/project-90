#!/usr/bin/env python3
"""Two-layer checker for s0052."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in ("study_id", "currency", "categories", "total_budgeted", "total_disbursed", "total_variance"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if isinstance(obj.get("categories"), list):
        for i, c in enumerate(obj["categories"]):
            if not isinstance(c, dict):
                fixes.append(f"FIX: categories[{i}] must be an object.")
                continue
            if c.get("status") not in ("within", "over", "under"):
                fixes.append(f"FIX: categories[{i}].status must be within, over or under.")
    return fixes


def _same_value(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, bool):
        return a == b
    if isinstance(a, (int, float)):
        return abs(a - b) < 1e-9
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same_value(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same_value(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in exp:
        if k not in obj:
            errors.append(f"FAIL: missing {k}")
        elif not _same_value(obj[k], exp[k]):
            errors.append(f"FAIL: {k} differs from expected")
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
