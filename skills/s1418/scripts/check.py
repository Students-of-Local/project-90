#!/usr/bin/env python3
"""Deterministic checker for s1418: record machine malfunction details."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
TYPES = {"jam", "temperature_fault", "pressure_fault", "motor_fault", "spinneret_clog", "other"}
KEYS = ["machine_id", "date", "time", "malfunction_type", "description", "action_taken", "downtime_minutes"]


def _parse(output: str) -> Any:
    try:
        return json.loads(output)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data = _parse(output)
    if not isinstance(data, dict) or set(data.keys()) != {"malfunctions"}:
        return ["FIX: Output must be a JSON object with only the key 'malfunctions'."]
    items = data["malfunctions"]
    if not isinstance(items, list):
        return ["FIX: 'malfunctions' must be an array."]
    for i, m in enumerate(items):
        if not isinstance(m, dict) or set(m.keys()) != set(KEYS):
            fixes.append(f"FIX: Entry {i} must have exactly the keys {KEYS}.")
            continue
        if not isinstance(m["date"], str) or not DATE_RE.match(m["date"]):
            fixes.append(f"FIX: Entry {i} date must be YYYY-MM-DD.")
        if not isinstance(m["time"], str) or not TIME_RE.match(m["time"]):
            fixes.append(f"FIX: Entry {i} time must be YYYY-MM-DDTHH:MM:SSZ.")
        if m["malfunction_type"] not in TYPES:
            fixes.append(f"FIX: Entry {i} malfunction_type must be one of {sorted(TYPES)}.")
        if not isinstance(m["downtime_minutes"], int) or isinstance(m["downtime_minutes"], bool):
            fixes.append(f"FIX: Entry {i} downtime_minutes must be an integer.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    got = json.loads(output)
    exp_items = expected["malfunctions"]
    got_items = got["malfunctions"]
    if len(got_items) != len(exp_items):
        return [f"FAIL: expected {len(exp_items)} malfunctions, got {len(got_items)}."]
    for i, (g, e) in enumerate(zip(got_items, exp_items)):
        for k in KEYS:
            gv, ev = g[k], e[k]
            if type(gv) is not type(ev) or gv != ev:
                return [f"FAIL: entry {i} field {k} differs: got {gv!r}, expected {ev!r}."]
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
