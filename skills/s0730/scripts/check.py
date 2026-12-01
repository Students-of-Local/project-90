#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> dict | None:
    try:
        obj = json.loads(output.strip())
    except (json.JSONDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be a single JSON object with no fences or prose."]
    for key in ("clip_name", "duration_seconds", "time_codes_consistent"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    extra = set(obj) - {"clip_name", "duration_seconds", "time_codes_consistent"}
    if extra:
        fixes.append(f"FIX: Remove extra keys {sorted(extra)}.")
    if "duration_seconds" in obj and (type(obj["duration_seconds"]) not in (int, float)):
        fixes.append("FIX: duration_seconds must be a number.")
    if "time_codes_consistent" in obj and type(obj["time_codes_consistent"]) is not bool:
        fixes.append("FIX: time_codes_consistent must be true or false.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if type(obj["clip_name"]) is not str or obj["clip_name"] != exp["clip_name"]:
        errors.append("FAIL: clip_name differs.")
    if type(obj["duration_seconds"]) not in (int, float) or abs(obj["duration_seconds"] - exp["duration_seconds"]) > 0.0005:
        errors.append("FAIL: duration_seconds differs.")
    if type(obj["time_codes_consistent"]) is not bool or obj["time_codes_consistent"] != exp["time_codes_consistent"]:
        errors.append("FAIL: time_codes_consistent differs.")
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
