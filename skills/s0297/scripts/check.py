#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MESSAGES = {
    "problem": "Problem reported; investigating.",
    "resolution": "Problem resolved.",
    "change": "Change applied.",
    "update": "Update released.",
}
KEYS = ["notice_kind", "affected_area", "event_date", "status", "message"]


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except json.JSONDecodeError:
        return None


def check_runtime(case_input, output: str) -> list[str]:
    fixes: list[str] = []
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Use exactly these keys in order: " + ", ".join(KEYS) + ".")
    if obj.get("notice_kind") not in MESSAGES:
        fixes.append("FIX: notice_kind must be problem, resolution, change, or update.")
    elif obj.get("message") != MESSAGES[obj["notice_kind"]]:
        fixes.append("FIX: message must match notice_kind exactly.")
    if obj.get("status") not in ("ongoing", "resolved", "scheduled"):
        fixes.append("FIX: status must be ongoing, resolved, or scheduled.")
    return fixes


def check_grade(case: dict, output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    exp = case["expected"]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return errors or ["FAIL: not an object."]
    for k in KEYS:
        if type(obj.get(k)) is not type(exp[k]) or obj.get(k) != exp[k]:
            errors.append(f"FAIL: field {k} differs from expected.")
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
