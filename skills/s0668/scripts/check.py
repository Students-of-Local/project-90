#!/usr/bin/env python3
"""Deterministic two-layer checker for s0668."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

FIELDS = ["student_id", "name", "sessions_held", "sessions_attended", "attendance_rate", "letter_grade", "grade_points", "record_status"]
LETTERS = {"A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D", "F", "INC", "W"}
STATUS = {"complete", "incomplete", "withdrawn"}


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
    if set(data.keys()) != {"course", "term", "students"}:
        fixes.append("FIX: Top-level keys must be course, term, students.")
    if not isinstance(data.get("students"), list):
        fixes.append("FIX: students must be an array.")
        return fixes
    for i, s in enumerate(data["students"]):
        if not isinstance(s, dict) or set(s.keys()) != set(FIELDS):
            fixes.append(f"FIX: student {i} must have exactly the keys {FIELDS}.")
            continue
        if not isinstance(s["sessions_held"], int) or isinstance(s["sessions_held"], bool):
            fixes.append(f"FIX: student {i} sessions_held must be an integer.")
        if s["letter_grade"] not in LETTERS:
            fixes.append(f"FIX: student {i} letter_grade must be one of the allowed letters.")
        if s["record_status"] not in STATUS:
            fixes.append(f"FIX: student {i} record_status must be complete, incomplete, or withdrawn.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    got = _parse(output)
    if type(got) is not dict or got.keys() != expected.keys():
        return ["FAIL: top-level structure differs from expected."]
    for key in ("course", "term"):
        if type(got[key]) is not str or got[key] != expected[key]:
            return [f"FAIL: {key} differs."]
    if type(got["students"]) is not list or len(got["students"]) != len(expected["students"]):
        return ["FAIL: student count differs."]
    for i, (g, e) in enumerate(zip(got["students"], expected["students"])):
        if type(g) is not dict or g.keys() != e.keys():
            return [f"FAIL: student {i} keys differ."]
        for f in FIELDS:
            gv, ev = g[f], e[f]
            if type(gv) is not type(ev):
                return [f"FAIL: student {i} field {f} type differs."]
            if isinstance(ev, float):
                if not math.isclose(gv, ev, rel_tol=0, abs_tol=0.005):
                    return [f"FAIL: student {i} field {f} differs."]
            elif gv != ev:
                return [f"FAIL: student {i} field {f} differs."]
    return []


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
