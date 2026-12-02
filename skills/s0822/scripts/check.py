#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DATE_KEYS = ("date",)


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be a single JSON object."]
    for k in ("patient_name", "scan_type", "date", "start_time", "duration_minutes", "room"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if isinstance(obj.get("duration_minutes"), bool) or not isinstance(obj.get("duration_minutes"), int):
        fixes.append("FIX: duration_minutes must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    for k in exp:
        if k not in obj:
            errors.append(f"FAIL: missing {k}")
            continue
        ev, ov = exp[k], obj[k]
        if type(ev) is not type(ov):
            errors.append(f"FAIL: type mismatch for {k}")
        elif isinstance(ev, float):
            if abs(ev - ov) >= 1e-6:
                errors.append(f"FAIL: {k} differs")
        elif ev != ov:
            errors.append(f"FAIL: {k} differs")
    extra = set(obj) - set(exp)
    if extra:
        errors.append("FAIL: unexpected keys")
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
