#!/usr/bin/env python3
"""Two-layer checker for s1345 project status reports."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATUSES = {"complete", "in_progress", "not_started", "blocked"}
KEYS = ["project_id", "project_name", "site_name", "report_date",
        "overall_percent_complete", "milestones", "open_items"]


def _parse(output: str):
    try:
        return json.loads(output.strip()), None
    except json.JSONDecodeError as e:
        return None, f"FIX: Output is not valid JSON ({e.msg})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    for k in KEYS:
        if k not in data:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(data) - set(KEYS)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if isinstance(data.get("report_date"), str) and not DATE_RE.match(data["report_date"]):
        fixes.append("FIX: report_date must be YYYY-MM-DD.")
    for m in data.get("milestones", []) or []:
        if not isinstance(m, dict):
            fixes.append("FIX: Each milestone must be an object.")
            continue
        if m.get("status") not in STATUSES:
            fixes.append(f"FIX: Invalid milestone status {m.get('status')!r}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output.strip())
    exp = case["expected"]
    for k in KEYS:
        ev, gv = exp[k], data[k]
        if isinstance(ev, bool) or isinstance(gv, bool):
            if type(ev) is not type(gv) or ev != gv:
                errors.append(f"FAIL: {k} mismatch.")
        elif isinstance(ev, float) or isinstance(gv, float):
            if not isinstance(gv, (int, float)) or abs(float(gv) - float(ev)) > 0.05:
                errors.append(f"FAIL: {k} numeric mismatch.")
        elif type(ev) is not type(gv) or ev != gv:
            errors.append(f"FAIL: {k} mismatch.")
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
