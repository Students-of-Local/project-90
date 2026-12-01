#!/usr/bin/env python3
"""Deterministic two-layer checker for s0055.

Layer 1 (check_runtime): sees only the input and the candidate output.
Layer 2 (check_grade): adds hidden checks against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any


def _parse_json(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except (json.JSONDecodeError, TypeError):
        return None, ["FIX: Output must be a single valid JSON object with no fences or prose."]


def _valid_visit(v: Any) -> list[str]:
    errs: list[str] = []
    if not isinstance(v, dict):
        return ["FIX: Each scheduled visit must be a JSON object."]
    for key in ("visit", "date", "start", "end", "location"):
        if key not in v or not isinstance(v[key], str):
            errs.append(f"FIX: Visit field '{key}' must be a string.")
    if isinstance(v.get("date"), str):
        try:
            datetime.strptime(v["date"], "%Y-%m-%d")
        except ValueError:
            errs.append("FIX: Dates must be in YYYY-MM-DD format.")
    for key in ("start", "end"):
        if isinstance(v.get(key), str):
            try:
                datetime.strptime(v[key], "%H:%M")
            except ValueError:
                errs.append(f"FIX: Times '{key}' must be in HH:MM 24-hour format.")
    return errs


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse_json(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    fixes: list[str] = []
    if set(obj.keys()) != {"subject_id", "scheduled_visits"}:
        fixes.append("FIX: Top-level keys must be exactly subject_id and scheduled_visits.")
    if not isinstance(obj.get("subject_id"), str):
        fixes.append("FIX: subject_id must be a string.")
    visits = obj.get("scheduled_visits")
    if not isinstance(visits, list):
        fixes.append("FIX: scheduled_visits must be an array.")
        return fixes
    for v in visits:
        fixes.extend(_valid_visit(v))
    # Overlap check per location.
    by_loc: dict[str, list[tuple[str, str, str]]] = {}
    for v in visits:
        if isinstance(v, dict) and all(isinstance(v.get(k), str) for k in ("date", "start", "end", "location")):
            by_loc.setdefault(v["location"], []).append((v["date"], v["start"], v["end"]))
    for loc, items in by_loc.items():
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                if items[i][0] == items[j][0] and items[i][1] < items[j][2] and items[j][1] < items[i][2]:
                    fixes.append(f"FIX: Overlapping bookings at location '{loc}' on {items[i][0]}; move one visit.")
    return fixes


def _same_scalar(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, float):
        return abs(a - b) < 1e-9
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if not _same_scalar(obj["subject_id"], exp["subject_id"]):
        errors.append("FAIL: subject_id does not match expected.")
    got = obj["scheduled_visits"]
    want = exp["scheduled_visits"]
    if type(got) is not list or len(got) != len(want):
        errors.append("FAIL: scheduled_visits count or type differs from expected.")
        return errors
    for i, (g, w) in enumerate(zip(got, want)):
        if type(g) is not dict or set(g.keys()) != set(w.keys()):
            errors.append(f"FAIL: visit {i} keys differ from expected.")
            continue
        for k in w:
            if not _same_scalar(g[k], w[k]):
                errors.append(f"FAIL: visit {i} field '{k}' differs from expected.")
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
