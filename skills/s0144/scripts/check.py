#!/usr/bin/env python3
"""Two-layer checker for s0144: transaction confirmation e-mail as JSON."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["to", "subject", "body"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    issues = []
    if set(obj.keys()) != set(KEYS):
        issues.append("FIX: Use exactly the keys to, subject, body.")
    for k in KEYS:
        if k in obj and not isinstance(obj[k], str):
            issues.append(f"FIX: The value of {k} must be a string.")
    return obj, issues


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, issues = _parse(output)
    if issues:
        return issues
    fixes = []
    if "```" in output:
        fixes.append("FIX: Remove code fences.")
    if obj["subject"].strip() == "":
        fixes.append("FIX: Subject must not be empty.")
    if not obj["body"].strip():
        fixes.append("FIX: Body must not be empty.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    exp = case["expected"]
    obj, issues = _parse(output)
    if issues:
        return ["FAIL: " + i[5:] for i in issues]
    errors = []
    for k in KEYS:
        if type(obj.get(k)) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong type.")
        elif obj.get(k) != exp[k]:
            errors.append(f"FAIL: {k} does not match expected.")
    if "```" in output:
        errors.append("FAIL: Code fences present.")
    errors.extend(f"FAIL: {f[5:]}" for f in check_runtime(case["input"], output) if not f.startswith("FAIL"))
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
