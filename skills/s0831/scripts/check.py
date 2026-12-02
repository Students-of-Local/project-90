#!/usr/bin/env python3
"""Two-layer checker for s0831."""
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
        fixes.append("FIX: Output is empty.")
        return fixes
    obj = _parse(output)
    if not isinstance(obj, dict):
        fixes.append("FIX: Output must be a single JSON object.")
        return fixes
    if set(obj.keys()) != {"patient_label", "abnormalities"}:
        fixes.append("FIX: Output must have exactly the keys patient_label and abnormalities.")
    if not isinstance(obj.get("patient_label"), str):
        fixes.append("FIX: patient_label must be a string.")
    if not isinstance(obj.get("abnormalities"), list):
        fixes.append("FIX: abnormalities must be an array.")
    else:
        for item in obj["abnormalities"]:
            if not isinstance(item, dict) or set(item.keys()) != {"name", "direction"}:
                fixes.append("FIX: Each abnormality needs exactly name and direction.")
                break
            if item["direction"] not in ("high", "low"):
                fixes.append("FIX: direction must be \"high\" or \"low\".")
                break
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if type(obj["patient_label"]) is not str or obj["patient_label"] != exp["patient_label"]:
        errors.append("FAIL: patient_label differs from expected.")
    got = obj["abnormalities"]
    want = exp["abnormalities"]
    if len(got) != len(want):
        errors.append("FAIL: abnormalities count differs from expected.")
    else:
        for g, w in zip(got, want):
            if type(g.get("name")) is not str or g["name"] != w["name"]:
                errors.append("FAIL: abnormality name differs from expected.")
                break
            if g["direction"] != w["direction"]:
                errors.append("FAIL: abnormality direction differs from expected.")
                break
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
