#!/usr/bin/env python3
"""Two-layer checker for s1269: policy change review."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FIELDS = ["change_needed", "change_type", "premium_effect", "premium_change_amount", "coverage_effect", "effective_date"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; output raw JSON only."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    for k in FIELDS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    extra = set(obj) - set(FIELDS)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if obj.get("change_needed") not in ("yes", "no"):
        fixes.append("FIX: change_needed must be 'yes' or 'no'.")
    if obj.get("premium_effect") not in ("increase", "decrease", "no_change", "undetermined"):
        fixes.append("FIX: premium_effect must be increase, decrease, no_change, or undetermined.")
    if obj.get("coverage_effect") not in ("broader", "narrower", "unchanged"):
        fixes.append("FIX: coverage_effect must be broader, narrower, or unchanged.")
    amt = obj.get("premium_change_amount")
    if not isinstance(amt, (int, float)) or isinstance(amt, bool):
        fixes.append("FIX: premium_change_amount must be a number.")
    d = obj.get("effective_date")
    if not isinstance(d, str) or (d and not DATE_RE.match(d)):
        fixes.append("FIX: effective_date must be YYYY-MM-DD or empty.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in FIELDS:
        ev, ov = exp[k], obj[k]
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev != ov or type(ev) is not type(ov):
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
        elif isinstance(ev, (int, float)):
            if not isinstance(ov, (int, float)) or abs(float(ov) - float(ev)) > 0.005:
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
        else:
            if ev != ov:
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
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
