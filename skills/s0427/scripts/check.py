#!/usr/bin/env python3
"""Two-layer checker for s0427 backup plan."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    if set(data.keys()) != {"controller", "backups"}:
        fixes.append("FIX: Output must have exactly the keys controller and backups.")
    if not isinstance(data.get("backups"), list):
        fixes.append("FIX: backups must be an array.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = _parse(output)
    exp = case["expected"]
    if type(data["controller"]) is not str or data["controller"] != exp["controller"]:
        errors.append("FAIL: controller mismatch.")
    if not isinstance(data["backups"], list) or len(data["backups"]) != len(exp["backups"]):
        errors.append("FAIL: backups length mismatch.")
        return errors
    for got, want in zip(data["backups"], exp["backups"]):
        if type(got) is not dict or set(got.keys()) != set(want.keys()):
            errors.append("FAIL: backup entry keys mismatch.")
            continue
        for key in want:
            gv, wv = got[key], want[key]
            if type(gv) is not type(wv) or gv != wv:
                errors.append(f"FAIL: field {key} mismatch.")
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
