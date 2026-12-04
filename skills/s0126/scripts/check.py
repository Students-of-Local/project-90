#!/usr/bin/env python3
"""Two-layer checker for s0126."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "institution",
    "assets_equal_liabilities_plus_equity",
    "net_operating_income",
    "loans_documented",
    "loans_missing_documentation",
    "documentation_status",
]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except Exception as e:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({e})."


def _num_eq(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 1e-6


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append(f"FIX: Keys must be exactly {KEYS} in that order.")
    if not isinstance(obj.get("assets_equal_liabilities_plus_equity"), bool):
        fixes.append("FIX: assets_equal_liabilities_plus_equity must be a JSON boolean.")
    for k in ("loans_documented", "loans_missing_documentation"):
        v = obj.get(k)
        if isinstance(v, bool) or not isinstance(v, int):
            fixes.append(f"FIX: {k} must be an integer.")
    if obj.get("documentation_status") not in ("complete", "incomplete"):
        fixes.append("FIX: documentation_status must be 'complete' or 'incomplete'.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if k not in exp:
            continue
        ev = exp[k]
        ov = obj[k]
        if isinstance(ev, bool):
            if ov is not ev:
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
        elif isinstance(ev, (int, float)):
            if not _num_eq(ov, ev):
                errors.append(f"FAIL: {k} expected {ev} got {ov!r}.")
        else:
            if ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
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
