#!/usr/bin/env python3
"""Two-layer checker for s0715 (compile game score from a scoring log).

Layer 1 (runtime): sees only case input and the answer; prints FIX: lines.
Layer 2 (grade): runtime + exact comparison to case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["game_id", "home_team", "away_team", "home_points", "away_points", "margin", "result"]
STR_KEYS = ["game_id", "home_team", "away_team", "result"]
INT_KEYS = ["home_points", "away_points", "margin"]
RESULTS = ("home_win", "away_win", "tie")


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty. Reply with one JSON object."]
    m = re.match(r"^```(?:json)?\s*\n(.*)\n```$", text, re.DOTALL)
    if m:
        text = m.group(1).strip()
    try:
        obj = json.loads(text)
    except ValueError:
        return None, ["FIX: Output is not a single valid JSON object. Print only the JSON object, no extra words."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object with curly braces."]
    return obj, []


def _shape(obj: dict) -> list[str]:
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    for k in STR_KEYS:
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: '{k}' must be a string.")
    for k in INT_KEYS:
        v = obj[k]
        if type(v) is not int:
            fixes.append(f"FIX: '{k}' must be a whole number (no quotes, no decimals).")
        elif v < 0:
            fixes.append(f"FIX: '{k}' cannot be negative.")
    if fixes:
        return fixes
    if obj["result"] not in RESULTS:
        fixes.append("FIX: 'result' must be exactly home_win, away_win or tie.")
        return fixes
    h, a = obj["home_points"], obj["away_points"]
    if obj["margin"] != abs(h - a):
        fixes.append("FIX: 'margin' must equal the larger total minus the smaller total.")
    want = "home_win" if h > a else ("away_win" if a > h else "tie")
    if obj["result"] != want:
        fixes.append(f"FIX: with home {h} and away {a}, 'result' must be {want}.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    fixes = _shape(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    for k in ("game_id", "home_team", "away_team"):
        if obj[k] not in text:
            fixes.append(f"FIX: '{k}' value '{obj[k]}' is not written in the scorebook; copy it exactly from the header.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    fails: list[str] = []
    for k in KEYS:
        if k not in expected:
            continue
        got, want = obj.get(k), expected[k]
        if type(got) is not type(want):
            fails.append(f"FAIL: '{k}' has wrong type.")
        elif got != want:
            fails.append(f"FAIL: '{k}' is {got!r}, expected {want!r}.")
    for k in obj:
        if k not in expected:
            fails.append(f"FAIL: unexpected key '{k}'.")
    return fails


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
