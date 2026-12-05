#!/usr/bin/env python3
"""Two-layer checker for family s1345."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

STATUS = {"ahead", "on_schedule", "behind"}
NEXT = {"proceed_next_phase", "close_out_milestones", "escalate_delay", "await_inspection"}
PHASE = {"survey", "civil", "erection", "antenna_mount", "commissioning"}
KEYS = ["project_id", "site_name", "phase", "percent_complete", "milestones_done",
        "milestones_total", "schedule_variance_days", "schedule_status", "next_action"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    try:
        obj = json.loads(output)
    except Exception:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    extra = set(obj) - set(KEYS)
    if extra:
        fixes.append(f"FIX: Remove unexpected keys: {sorted(extra)}.")
    if obj.get("phase") not in PHASE:
        fixes.append("FIX: phase must be one of the listed enum values.")
    if obj.get("schedule_status") not in STATUS:
        fixes.append("FIX: schedule_status must be ahead, on_schedule or behind.")
    if obj.get("next_action") not in NEXT:
        fixes.append("FIX: next_action must be one of the listed enum values.")
    return fixes


def _num_eq(a: Any, b: Any, tol: float) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return abs(a - b) <= tol


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for k in KEYS:
        ev = exp[k]
        ov = obj.get(k)
        if isinstance(ev, str):
            if type(ov) is not str or ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
        elif isinstance(ev, bool):
            if type(ov) is not bool or ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
        elif isinstance(ev, int):
            if type(ov) is not int or ov != ev:
                errors.append(f"FAIL: {k} expected {ev!r} got {ov!r}.")
        elif isinstance(ev, float):
            if not _num_eq(ov, ev, 0.05):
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
