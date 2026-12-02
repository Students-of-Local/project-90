#!/usr/bin/env python3
"""Two-layer checker for s0872: client progress documentation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SENTENCES = {
    "met": "Objective met at target criterion.",
    "progressing": "Objective progressing toward target criterion.",
    "not_progressing": "Objective not progressing toward target criterion.",
}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output must be a single JSON object ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != {"client_code", "objectives"}:
        fixes.append("FIX: Top-level keys must be exactly client_code and objectives.")
    if not isinstance(obj.get("objectives"), list):
        fixes.append("FIX: objectives must be an array.")
        return fixes
    for i, item in enumerate(obj["objectives"]):
        if not isinstance(item, dict) or set(item.keys()) != {"objective_id", "status", "documentation"}:
            fixes.append(f"FIX: objectives[{i}] must have exactly objective_id, status, documentation.")
            continue
        if item["status"] not in SENTENCES:
            fixes.append(f"FIX: objectives[{i}].status must be met, progressing, or not_progressing.")
        elif item["documentation"] != SENTENCES[item["status"]]:
            fixes.append(f"FIX: objectives[{i}].documentation must be the exact sentence for its status.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["client_code"]) is not str or obj["client_code"] != exp["client_code"]:
        errors.append("FAIL: client_code mismatch.")
    if type(obj["objectives"]) is not list or len(obj["objectives"]) != len(exp["objectives"]):
        errors.append("FAIL: objectives count mismatch.")
        return errors
    for i, (got, want) in enumerate(zip(obj["objectives"], exp["objectives"])):
        for key in ("objective_id", "status", "documentation"):
            if type(got.get(key)) is not str or got.get(key) != want.get(key):
                errors.append(f"FAIL: objectives[{i}].{key} mismatch.")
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
