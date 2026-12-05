#!/usr/bin/env python3
"""Deterministic checker for the s1305 carpentry estimate skill."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

NUM_FIELDS = ["materials_total", "labor_total", "subtotal", "markup_amount", "total"]
STR_FIELDS = ["client", "job"]
KEYS = STR_FIELDS + NUM_FIELDS


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    extra = set(obj) - set(KEYS)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    for k in STR_FIELDS:
        if k in obj and not isinstance(obj[k], str):
            fixes.append(f"FIX: '{k}' must be a string.")
    for k in NUM_FIELDS:
        if k in obj and not _is_num(obj[k]):
            fixes.append(f"FIX: '{k}' must be a number, not a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    fixes = check_runtime(case["input"], output)
    if fixes:
        return fixes
    obj = json.loads(output.strip().strip("`").replace("json\n", "", 1)) if output.strip().startswith("```") else json.loads(output.strip())
    exp = case["expected"]
    errs: list[str] = []
    for k in STR_FIELDS:
        if obj[k] != exp[k]:
            errs.append(f"FAIL: '{k}' expected {exp[k]!r} got {obj[k]!r}.")
    for k in NUM_FIELDS:
        if abs(float(obj[k]) - float(exp[k])) > 0.005:
            errs.append(f"FAIL: '{k}' expected {exp[k]} got {obj[k]}.")
    return errs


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
