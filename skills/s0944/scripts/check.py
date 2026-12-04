#!/usr/bin/env python3
"""Two-layer checker for s0944 (assign rooms to students)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str):
    text = output.strip()
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        lines = text.split("\n")
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output must be a single valid JSON object and nothing else (no prose, no extra text)."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return v == v and v not in (float("inf"), float("-inf")) and v == int(v)
    return False


def _structure(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object with the single key \"assignments\"."]
    if set(obj.keys()) != {"assignments"}:
        fixes.append("FIX: The only top-level key must be \"assignments\".")
    items = obj.get("assignments")
    if not isinstance(items, list):
        fixes.append("FIX: \"assignments\" must be a list with one entry per student.")
        return fixes
    for n, it in enumerate(items, 1):
        if not isinstance(it, dict) or set(it.keys()) != {"student", "room_position"}:
            fixes.append(f"FIX: Entry {n} must have exactly the keys \"student\" and \"room_position\".")
            continue
        if not isinstance(it["student"], str):
            fixes.append(f"FIX: Entry {n}: \"student\" must be text (the student's name).")
        if not _is_int(it["room_position"]):
            fixes.append(f"FIX: Entry {n}: \"room_position\" must be a whole number (0 if no room fits).")
        elif it["room_position"] < 0:
            fixes.append(f"FIX: Entry {n}: \"room_position\" cannot be negative.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _structure(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    seen = set()
    for n, it in enumerate(obj["assignments"], 1):
        name = it["student"]
        if name not in text:
            fixes.append(f"FIX: Entry {n}: student name '{name}' is not in the input; copy names exactly.")
        if name in seen:
            fixes.append(f"FIX: Student '{name}' appears twice; list each student once, in waiting-list order.")
        seen.add(name)
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    exp_items = expected["assignments"]
    got_items = obj["assignments"]
    if len(got_items) != len(exp_items):
        return [f"FAIL: expected {len(exp_items)} assignments, got {len(got_items)}."]
    errors = []
    for n, (g, e) in enumerate(zip(got_items, exp_items), 1):
        if g["student"] != e["student"]:
            errors.append(f"FAIL: entry {n}: student should be '{e['student']}' (waiting-list order, exact name).")
        if int(g["room_position"]) != int(e["room_position"]):
            errors.append(f"FAIL: entry {n} ({e['student']}): wrong room position.")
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
