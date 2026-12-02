#!/usr/bin/env python3
"""Deterministic two-layer checker for s0432."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

AREAS = {"array", "wiring", "mounting", "inverter", "grounding", "documentation"}
CHECKS = {"verify_panel_count", "verify_torque", "verify_grounding", "verify_labels", "verify_inverter_commissioned", "verify_permits"}
STATUSES = {"pass", "fail", "not_applicable"}


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Output must be a single JSON object."]
    if set(data.keys()) != {"project", "items"}:
        fixes.append("FIX: Object must have exactly the keys project and items.")
    if not isinstance(data.get("project"), str):
        fixes.append("FIX: project must be a string.")
    items = data.get("items")
    if not isinstance(items, list):
        fixes.append("FIX: items must be an array.")
        return fixes
    for i, it in enumerate(items):
        if not isinstance(it, dict) or set(it.keys()) != {"area", "check", "status"}:
            fixes.append(f"FIX: items[{i}] must have exactly area, check, status.")
            continue
        if it["area"] not in AREAS:
            fixes.append(f"FIX: items[{i}].area is not an allowed value.")
        if it["check"] not in CHECKS:
            fixes.append(f"FIX: items[{i}].check is not an allowed value.")
        if it["status"] not in STATUSES:
            fixes.append(f"FIX: items[{i}].status is not an allowed value.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    got = _parse(output)
    if got != expected:
        errors.append("FAIL: output does not match expected checklist.")
    if type(got.get("project")) is not str or got.get("project") != expected.get("project"):
        errors.append("FAIL: project mismatch.")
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
