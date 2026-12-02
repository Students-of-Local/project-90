#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUSES = {"improving", "stable", "worsening", "resolved"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as e:
        return None, f"FIX: Output is not valid JSON ({e})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in ("patient_name", "record_id", "entries"):
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    if isinstance(obj.get("entries"), list):
        for i, e in enumerate(obj["entries"]):
            if not isinstance(e, dict):
                fixes.append(f"FIX: entries[{i}] must be an object.")
                continue
            if e.get("status") not in STATUSES:
                fixes.append(f"FIX: entries[{i}].status must be one of improving, stable, worsening, resolved.")
    else:
        fixes.append("FIX: entries must be a list.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj.get("patient_name")) is not str or obj["patient_name"] != exp["patient_name"]:
        errors.append("FAIL: patient_name mismatch.")
    if type(obj.get("record_id")) is not str or obj["record_id"] != exp["record_id"]:
        errors.append("FAIL: record_id mismatch.")
    if type(obj.get("entries")) is not list or len(obj["entries"]) != len(exp["entries"]):
        errors.append("FAIL: entries count mismatch.")
        return errors
    for i, (got, want) in enumerate(zip(obj["entries"], exp["entries"])):
        for k in ("date", "condition", "treatment", "status"):
            if type(got.get(k)) is not str or got[k] != want[k]:
                errors.append(f"FAIL: entries[{i}].{k} mismatch.")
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
