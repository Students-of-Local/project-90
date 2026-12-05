#!/usr/bin/env python3
"""Deterministic checker for s1485: carrier rules compliance findings."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DOC_TYPES = {"operating_rules", "qualification_guidelines", "training_testing_program"}
STATUSES = {"compliant", "non_compliant"}
TOP_KEYS = {"carrier", "document_type", "regulation", "findings"}
FINDING_KEYS = {"item_id", "status"}


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    try:
        return json.loads(text), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object with no fences or prose."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    extra = set(obj) - TOP_KEYS
    missing = TOP_KEYS - set(obj)
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    if missing:
        fixes.append(f"FIX: Add missing keys: {sorted(missing)}.")
    if obj.get("document_type") not in DOC_TYPES:
        fixes.append("FIX: document_type must be operating_rules, qualification_guidelines, or training_testing_program.")
    findings = obj.get("findings")
    if not isinstance(findings, list):
        fixes.append("FIX: findings must be an array.")
    else:
        for i, f in enumerate(findings):
            if not isinstance(f, dict) or set(f) != FINDING_KEYS:
                fixes.append(f"FIX: findings[{i}] must have exactly item_id and status.")
                continue
            if f["status"] not in STATUSES:
                fixes.append(f"FIX: findings[{i}].status must be compliant or non_compliant.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in ("carrier", "document_type", "regulation"):
        if type(obj[key]) is not str or obj[key] != exp[key]:
            errors.append(f"FAIL: {key} mismatch: got {obj[key]!r}, expected {exp[key]!r}.")
    got = obj["findings"]
    want = exp["findings"]
    if len(got) != len(want):
        errors.append(f"FAIL: expected {len(want)} findings, got {len(got)}.")
    for i, (g, w) in enumerate(zip(got, want)):
        if type(g.get("item_id")) is not str or g.get("item_id") != w["item_id"]:
            errors.append(f"FAIL: findings[{i}].item_id mismatch.")
        if type(g.get("status")) is not str or g.get("status") != w["status"]:
            errors.append(f"FAIL: findings[{i}].status mismatch: expected {w['status']}.")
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
