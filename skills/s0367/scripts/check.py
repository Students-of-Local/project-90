#!/usr/bin/env python3
"""Deterministic checker for s0367 (penetration test findings report)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SEVERITIES = ["critical", "high", "medium", "low", "informational"]
STATUSES = ["open", "remediated", "accepted", "false_positive"]


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    for key in ("engagement", "total", "counts", "entries"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if fixes:
        return fixes
    entries = obj["entries"]
    if not isinstance(entries, list):
        return ["FIX: 'entries' must be an array."]
    if obj["total"] != len(entries) or type(obj["total"]) is not int:
        fixes.append("FIX: 'total' must equal the number of entries.")
    counts = obj["counts"]
    if not isinstance(counts, dict):
        fixes.append("FIX: 'counts' must be an object.")
    else:
        for sev in SEVERITIES:
            n = sum(1 for e in entries if isinstance(e, dict) and e.get("severity") == sev)
            if counts.get(sev) != n or type(counts.get(sev)) is not int:
                fixes.append(f"FIX: counts['{sev}'] must be {n}.")
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            fixes.append(f"FIX: entry {i} must be an object.")
            continue
        if e.get("severity") not in SEVERITIES:
            fixes.append(f"FIX: entry {i} severity must be one of {SEVERITIES}.")
        if e.get("status") not in STATUSES:
            fixes.append(f"FIX: entry {i} status must be one of {STATUSES}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    obj = json.loads(output)
    for key in ("engagement", "total", "counts", "entries"):
        if type(obj[key]) is not type(expected[key]):
            errors.append(f"FAIL: '{key}' has wrong JSON type.")
        elif obj[key] != expected[key]:
            errors.append(f"FAIL: '{key}' differs from expected.")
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
