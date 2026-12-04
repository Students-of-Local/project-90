#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUIRED = ["entity", "period_end", "net_cash_flow", "reserve_ratio_pct", "reserve_status", "regulation"]
STATUSES = {"meets_requirement", "below_requirement"}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown code fences; output raw JSON only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    for k in REQUIRED:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(obj) - set(REQUIRED)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if not fixes:
        if not isinstance(obj["entity"], str):
            fixes.append("FIX: entity must be a string.")
        if not isinstance(obj["period_end"], str) or not DATE_RE.match(obj["period_end"]):
            fixes.append("FIX: period_end must be YYYY-MM-DD.")
        if not isinstance(obj["net_cash_flow"], (int, float)) or isinstance(obj["net_cash_flow"], bool):
            fixes.append("FIX: net_cash_flow must be a number.")
        if not isinstance(obj["reserve_ratio_pct"], (int, float)) or isinstance(obj["reserve_ratio_pct"], bool):
            fixes.append("FIX: reserve_ratio_pct must be a number.")
        if obj["reserve_status"] not in STATUSES:
            fixes.append("FIX: reserve_status must be meets_requirement or below_requirement.")
        if not isinstance(obj["regulation"], str):
            fixes.append("FIX: regulation must be a string.")
    return fixes


def _num_close(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(float(a) - float(b)) < 1e-6


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in REQUIRED:
        if k in ("net_cash_flow", "reserve_ratio_pct"):
            if not _num_close(obj[k], exp[k]):
                errors.append(f"FAIL: {k} expected {exp[k]} got {obj[k]}.")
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
