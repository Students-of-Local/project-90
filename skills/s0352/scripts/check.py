#!/usr/bin/env python3
"""Two-layer checker for s0352."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CHANGE_KINDS = {"schema", "query", "configuration", "procedure"}
VERDICTS = {"all_pass", "expected_failures_only"}
KEYS = ["system", "change_kind", "test_count", "expected_failures", "verdict_rule"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_int(v: Any) -> bool:
    return type(v) is int


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys system, change_kind, test_count, expected_failures, verdict_rule.")
        return fixes
    if not isinstance(obj["system"], str):
        fixes.append("FIX: system must be a string.")
    if obj["change_kind"] not in CHANGE_KINDS:
        fixes.append("FIX: change_kind must be one of schema, query, configuration, procedure.")
    if not _is_int(obj["test_count"]) or obj["test_count"] < 0:
        fixes.append("FIX: test_count must be a non-negative integer.")
    if not _is_int(obj["expected_failures"]) or obj["expected_failures"] < 0:
        fixes.append("FIX: expected_failures must be a non-negative integer.")
    if obj["verdict_rule"] not in VERDICTS:
        fixes.append("FIX: verdict_rule must be all_pass or expected_failures_only.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        if type(obj[k]) is not type(exp[k]):
            errors.append(f"FAIL: {k} has wrong JSON type.")
        elif obj[k] != exp[k]:
            errors.append(f"FAIL: {k} expected {exp[k]!r} got {obj[k]!r}.")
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
