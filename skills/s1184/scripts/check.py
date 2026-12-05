#!/usr/bin/env python3
"""Two-layer checker for s1184 correspondence records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KINDS = {"damage_claim", "credit_inquiry", "billing_inquiry", "invoice", "service_complaint"}
KEYS = ["customer_name", "account", "document_kind", "reference", "disputed_with_tax", "due_date"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output one bare JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be valid JSON."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append(f"FIX: Missing keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove extra keys: {', '.join(extra)}.")
    if "document_kind" in obj and obj["document_kind"] not in KINDS:
        fixes.append("FIX: document_kind must be one of the snake_case kinds.")
    if "due_date" in obj and not (isinstance(obj["due_date"], str) and len(obj["due_date"]) == 10):
        fixes.append("FIX: due_date must be YYYY-MM-DD.")
    return fixes


def _same_type(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return True
    return type(a) is type(b)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if k not in exp:
            continue
        if not _same_type(obj.get(k), exp[k]):
            errors.append(f"FAIL: {k} has wrong type.")
            continue
        if k == "disputed_with_tax":
            if abs(float(obj[k]) - float(exp[k])) > 0.005:
                errors.append(f"FAIL: {k} wrong value.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} wrong value.")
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
