#!/usr/bin/env python3
"""Deterministic two-layer checker for skill s0571.

Layer 1 (check_runtime): sees only the input and the candidate output.
Layer 2 (check_grade): adds hidden checks against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["client_id", "session_date", "session_type", "duration_minutes",
        "presenting_concern", "interventions", "status", "next_session"]
SESSION_TYPES = {"individual", "group", "family", "intake"}
INTERVENTIONS = {"cognitive_behavioral", "supportive", "psychoeducation",
                 "crisis_management", "assessment_only"}
STATUSES = {"complete", "incomplete", "referred"}
NEXT = {"scheduled", "not_scheduled", "termination"}


def _parse(output: str):
    try:
        obj = json.loads(output.strip())
    except (json.JSONDecodeError, ValueError):
        return None, ["FIX: Output must be a single valid JSON object with no fences or prose."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _is_int(v: Any) -> bool:
    return type(v) is int


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove keys not in the schema: " + ", ".join(extra) + ".")
    if "session_type" in obj and obj["session_type"] not in SESSION_TYPES:
        fixes.append("FIX: session_type must be one of individual, group, family, intake.")
    if "duration_minutes" in obj and (not _is_int(obj["duration_minutes"]) or obj["duration_minutes"] < 0):
        fixes.append("FIX: duration_minutes must be a non-negative integer.")
    if "interventions" in obj:
        iv = obj["interventions"]
        if not isinstance(iv, list) or any(not isinstance(x, str) or x not in INTERVENTIONS for x in iv):
            fixes.append("FIX: interventions must be a list using only the allowed intervention values.")
    if "status" in obj and obj["status"] not in STATUSES:
        fixes.append("FIX: status must be complete, incomplete, or referred.")
    if "next_session" in obj and obj["next_session"] not in NEXT:
        fixes.append("FIX: next_session must be scheduled, not_scheduled, or termination.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        ev, gv = exp[k], obj[k]
        if isinstance(ev, list):
            if not isinstance(gv, list) or gv != ev:
                errors.append(f"FAIL: {k} differs from expected.")
        elif isinstance(ev, bool) or ev is None:
            if type(gv) is not type(ev) or gv != ev:
                errors.append(f"FAIL: {k} differs from expected.")
        elif isinstance(ev, int):
            if not _is_int(gv) or gv != ev:
                errors.append(f"FAIL: {k} differs from expected.")
        elif isinstance(ev, str):
            if not isinstance(gv, str) or gv != ev:
                errors.append(f"FAIL: {k} differs from expected.")
        else:
            if gv != ev:
                errors.append(f"FAIL: {k} differs from expected.")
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
