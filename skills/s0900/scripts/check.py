#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["subject", "area", "observer", "log"]
ITEM_KEYS = ["time", "location", "activity"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key `{k}`.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    if isinstance(obj.get("log"), list):
        for i, item in enumerate(obj["log"]):
            if not isinstance(item, dict) or set(item) != set(ITEM_KEYS):
                fixes.append(f"FIX: log[{i}] must have exactly keys time, location, activity.")
    else:
        if "log" in obj:
            fixes.append("FIX: `log` must be an array.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in REQUIRED:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: `{k}` has wrong type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: `{k}` does not match expected.")
    if isinstance(obj.get("log"), list) and isinstance(exp.get("log"), list):
        if len(obj["log"]) != len(exp["log"]):
            errors.append("FAIL: log length differs from expected.")
        else:
            for i, (a, b) in enumerate(zip(obj["log"], exp["log"])):
                for k in ITEM_KEYS:
                    if type(a.get(k)) is not type(b.get(k)) or a.get(k) != b.get(k):
                        errors.append(f"FAIL: log[{i}].{k} does not match expected.")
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
