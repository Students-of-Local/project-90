#!/usr/bin/env python3
"""Two-layer checker for s0750: proofread transcript spelling."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except (json.JSONDecodeError, ValueError) as exc:
        return None, [f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    data, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    corr = data.get("corrections")
    if not isinstance(corr, list):
        return ["FIX: `corrections` must be a list."]
    cnt = data.get("correction_count")
    if not isinstance(cnt, int) or isinstance(cnt, bool):
        fixes.append("FIX: `correction_count` must be an integer.")
    elif cnt != len(corr):
        fixes.append(f"FIX: `correction_count` is {cnt} but `corrections` has {len(corr)} entries.")
    for i, c in enumerate(corr):
        if not isinstance(c, dict):
            fixes.append(f"FIX: corrections[{i}] must be an object.")
            continue
        if not isinstance(c.get("line"), int) or isinstance(c.get("line"), bool):
            fixes.append(f"FIX: corrections[{i}].line must be an integer.")
    return fixes


def _same_value(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        return abs(a - b) <= 1e-9
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got, _ = _parse(output)
    exp = case["expected"]
    for key in exp:
        if key not in got:
            errors.append(f"FAIL: missing key {key}")
        elif not _same_value(got[key], exp[key]):
            errors.append(f"FAIL: {key} differs from expected")
    for key in got:
        if key not in exp:
            errors.append(f"FAIL: unexpected key {key}")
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
