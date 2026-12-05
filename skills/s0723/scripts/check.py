#!/usr/bin/env python3
"""Two-layer checker for s0723 (video console regulation).

Layer 1 (runtime): sees only the input and the answer; checks shape, enums and
internal consistency. Messages name the rule, never the expected values.
Layer 2 (grade): runtime checks + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ACTIONS = ("raise", "lower", "hold")
STATUSES = ("on_spec", "adjust")
ITEM_KEYS = {
    "feed_name", "brightness_action", "brightness_amount", "contrast_action",
    "contrast_amount", "fidelity_action", "fidelity_amount", "status",
}
CONTROLS = ("brightness", "contrast", "fidelity")
TOL = 0.02


def _load(output: str) -> Any:
    s = output.strip()
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", s, re.S)
    if m:
        s = m.group(1)
    try:
        return json.loads(s)
    except Exception:
        return None


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Write the JSON object."]
    obj = _load(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object with no extra text before or after it."]
    if set(obj.keys()) != {"feeds"}:
        return ['FIX: The only top-level key must be "feeds".']
    feeds = obj["feeds"]
    if not isinstance(feeds, list) or not (1 <= len(feeds) <= 4):
        return ['FIX: "feeds" must be a list with one object per feed row on the sheet (1 to 4).']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for i, item in enumerate(feeds):
        p = f"feeds[{i}]"
        if not isinstance(item, dict):
            fixes.append(f"FIX: {p} must be an object.")
            continue
        keys = set(item.keys())
        if keys != ITEM_KEYS:
            fixes.append(f"FIX: {p} must have exactly the eight keys of the output format (missing or extra key).")
            continue
        name = item["feed_name"]
        if not isinstance(name, str) or not name:
            fixes.append(f"FIX: {p}.feed_name must be text copied from the sheet.")
        elif name not in text:
            fixes.append(f"FIX: {p}.feed_name must be copied character for character from the sheet.")
        acts = []
        for c in CONTROLS:
            a = item[c + "_action"]
            amt = item[c + "_amount"]
            if a not in ACTIONS or not isinstance(a, str):
                fixes.append(f"FIX: {p}.{c}_action must be one of raise, lower, hold.")
                continue
            acts.append(a)
            if not _isnum(amt):
                fixes.append(f"FIX: {p}.{c}_amount must be a JSON number, not text.")
                continue
            if amt < 0:
                fixes.append(f"FIX: {p}.{c}_amount must not be negative; direction belongs in the action.")
            elif a == "hold" and amt != 0:
                fixes.append(f"FIX: {p}.{c}_amount must be 0 when the action is hold.")
            elif a != "hold" and amt == 0:
                fixes.append(f"FIX: {p}.{c}_amount must be above 0 when the action is raise or lower.")
        st = item["status"]
        if st not in STATUSES or not isinstance(st, str):
            fixes.append(f"FIX: {p}.status must be on_spec or adjust.")
        elif len(acts) == 3:
            want_on = all(a == "hold" for a in acts)
            if want_on != (st == "on_spec"):
                fixes.append(f"FIX: {p}.status must be on_spec only when all three actions are hold.")
    return fixes


def _compare(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} does not match the console rules.")
    elif isinstance(exp, (int, float)):
        if not _isnum(got):
            errs.append(f"FAIL: {path} has the wrong type.")
        elif abs(float(got) - float(exp)) > TOL:
            errs.append(f"FAIL: {path} does not match the console rules.")
    elif isinstance(exp, str):
        if not isinstance(got, str):
            errs.append(f"FAIL: {path} has the wrong type.")
        elif got != exp:
            errs.append(f"FAIL: {path} does not match the console rules.")
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} has the wrong type.")
            return
        if set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} has missing or extra keys.")
            return
        for k in exp:
            _compare(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append(f"FAIL: {path} has the wrong type.")
            return
        if len(got) != len(exp):
            errs.append(f"FAIL: {path} has the wrong number of entries.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _compare(e, g, f"{path}[{i}]", errs)
    else:
        if got != exp:
            errs.append(f"FAIL: {path} does not match.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    got = _load(output)
    errs: list[str] = []
    _compare(expected, got, "answer", errs)
    return errs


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
