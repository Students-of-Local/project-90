#!/usr/bin/env python3
"""Two-layer checker for s0865 (clerical report from lab animal census)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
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
    if obj.get("report_title") != "Animal Census Report":
        fixes.append("FIX: report_title must be exactly 'Animal Census Report'.")
    rooms = obj.get("rooms")
    if not isinstance(rooms, list):
        fixes.append("FIX: rooms must be an array.")
    else:
        total = 0
        for r in rooms:
            if not isinstance(r, dict) or not isinstance(r.get("animal_count"), int) or isinstance(r.get("animal_count"), bool):
                fixes.append("FIX: each room needs an integer animal_count.")
                break
            total += r["animal_count"]
        else:
            if isinstance(obj.get("total_animals"), int) and obj["total_animals"] != total:
                fixes.append("FIX: total_animals must equal the sum of room animal_counts.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        return abs(a - b) < 1e-9
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if err or not isinstance(obj, dict):
        return errors or ["FAIL: unparseable output"]
    if not _same(obj, case["expected"]):
        errors.append("FAIL: output does not match expected answer.")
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
