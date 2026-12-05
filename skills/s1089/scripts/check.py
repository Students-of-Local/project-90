#!/usr/bin/env python3
"""Two-layer checker for s1089: verify customer ticket resolution."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KEYS = ["ticket_id", "resolved", "post_change_value", "verification_date"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except json.JSONDecodeError as exc:
        return None, f"FIX: Output is not valid JSON ({exc.msg})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if sorted(obj.keys()) != sorted(KEYS):
        fixes.append("FIX: Output must have exactly the keys ticket_id, resolved, post_change_value, verification_date.")
    if obj.get("resolved") not in ("resolved", "not_resolved"):
        fixes.append("FIX: resolved must be \"resolved\" or \"not_resolved\".")
    v = obj.get("post_change_value")
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        fixes.append("FIX: post_change_value must be a number.")
    d = obj.get("verification_date")
    if not isinstance(d, str) or not DATE_RE.match(d):
        fixes.append("FIX: verification_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    if not isinstance(obj["ticket_id"], str) or obj["ticket_id"] != exp["ticket_id"]:
        errors.append("FAIL: ticket_id mismatch.")
    if not isinstance(obj["resolved"], str) or obj["resolved"] != exp["resolved"]:
        errors.append("FAIL: resolved mismatch.")
    if (not isinstance(obj["post_change_value"], (int, float)) or isinstance(obj["post_change_value"], bool)
            or abs(float(obj["post_change_value"]) - float(exp["post_change_value"])) > 1e-6):
        errors.append("FAIL: post_change_value mismatch.")
    if not isinstance(obj["verification_date"], str) or obj["verification_date"] != exp["verification_date"]:
        errors.append("FAIL: verification_date mismatch.")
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
