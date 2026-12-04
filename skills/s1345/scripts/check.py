#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATUSES = {"on_track", "at_risk", "delayed"}
KEYS = ["project_id", "site", "report_date", "percent_complete", "completed_items", "open_items", "status", "next_milestone"]


def _parse(output: str):
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object with the required keys and no fences."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unexpected key {k}.")
    if isinstance(obj.get("report_date"), str) and not DATE_RE.match(obj["report_date"]):
        fixes.append("FIX: report_date must be YYYY-MM-DD.")
    if isinstance(obj.get("next_milestone"), str) and not DATE_RE.match(obj["next_milestone"]):
        fixes.append("FIX: next_milestone must be YYYY-MM-DD.")
    if obj.get("status") not in STATUSES:
        fixes.append("FIX: status must be on_track, at_risk or delayed.")
    for k in ("completed_items", "open_items"):
        v = obj.get(k)
        if type(v) is not int:
            fixes.append(f"FIX: {k} must be an integer, not a string or float.")
    p = obj.get("percent_complete")
    if not (isinstance(p, (int, float)) and not isinstance(p, bool)):
        fixes.append("FIX: percent_complete must be a plain number without a % sign.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    exp = case.get("expected")
    if not isinstance(exp, dict):
        return errors
    obj = _parse(output)
    if not isinstance(obj, dict):
        return errors
    for k in KEYS:
        if k not in exp:
            continue
        ev, ov = exp[k], obj.get(k)
        if isinstance(ev, bool) or isinstance(ov, bool):
            if ev != ov or type(ev) is not type(ov):
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}")
        elif isinstance(ev, float) or isinstance(ov, float):
            if not (isinstance(ov, (int, float)) and abs(float(ov) - float(ev)) < 0.05):
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}")
        elif type(ev) is not type(ov) or ev != ov:
            errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}")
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
