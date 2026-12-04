#!/usr/bin/env python3
"""Two-layer checker for s0158 logistics record maintenance."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ACTIONS = {"none", "close_record", "escalate_policy_breach", "open_claim", "follow_up_transit"}
STATUSES = {"received", "in_transit", "lost"}


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output bare JSON."]
    try:
        return json.loads(text), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output must be valid JSON ({exc.msg})."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for key in ("depot", "records", "breaches", "total_weight_kg"):
        if key not in obj:
            fixes.append(f"FIX: Missing key {key}.")
    if isinstance(obj.get("records"), list):
        for i, rec in enumerate(obj["records"]):
            if not isinstance(rec, dict):
                fixes.append(f"FIX: records[{i}] must be an object.")
                continue
            if rec.get("status") not in STATUSES:
                fixes.append(f"FIX: records[{i}].status must be one of received, in_transit, lost.")
            if rec.get("maintenance_action") not in ACTIONS:
                fixes.append(f"FIX: records[{i}].maintenance_action is not an allowed action.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj.get("depot") != exp["depot"]:
        errors.append("FAIL: depot differs.")
    if type(obj.get("breaches")) is not int or obj["breaches"] != exp["breaches"]:
        errors.append("FAIL: breaches differs.")
    tw = obj.get("total_weight_kg")
    if type(tw) not in (int, float) or abs(tw - exp["total_weight_kg"]) > 0.005:
        errors.append("FAIL: total_weight_kg differs.")
    if obj.get("records") != exp["records"]:
        errors.append("FAIL: records differ from expected.")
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
