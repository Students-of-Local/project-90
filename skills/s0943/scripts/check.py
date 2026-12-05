#!/usr/bin/env python3
"""Two-layer checker for s0943 (facility scheduling).

Layer 1 (runtime): sees only the input and the answer text.
Layer 2 (grade): runtime plus an exact, type-strict comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("booked", "too_long", "outside_hours", "full")
ITEM_KEYS = {"group", "decision", "unit", "start_hour"}


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty. Reply with the JSON object only."]
    if text.startswith("```"):
        return None, ["FIX: Do not wrap the answer in ``` fences. Reply with the raw JSON object only."]
    try:
        return json.loads(text), []
    except Exception:
        return None, ["FIX: Output is not valid JSON. Reply with exactly one JSON object and no other text."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(data, dict):
        return ["FIX: The answer must be a JSON object with keys schedule and booked_count."]
    if set(data.keys()) != {"schedule", "booked_count"}:
        return ["FIX: The object must have exactly the keys schedule and booked_count."]
    sched = data["schedule"]
    if not isinstance(sched, list):
        return ["FIX: schedule must be a list with one entry per request."]
    src = case_input if isinstance(case_input, str) else json.dumps(case_input)
    booked = 0
    for i, item in enumerate(sched):
        tag = f"schedule[{i}]"
        if not isinstance(item, dict) or set(item.keys()) != ITEM_KEYS:
            fixes.append(f"FIX: {tag} must have exactly the keys group, decision, unit, start_hour.")
            continue
        if not isinstance(item["group"], str):
            fixes.append(f"FIX: {tag}.group must be text copied from the request.")
        elif item["group"] not in src:
            fixes.append(f"FIX: {tag}.group '{item['group']}' is not written that way in the input. Copy the name exactly.")
        if item["decision"] not in DECISIONS or not isinstance(item["decision"], str):
            fixes.append(f"FIX: {tag}.decision must be one of booked, too_long, outside_hours, full.")
            continue
        if not _is_int(item["unit"]) or not _is_int(item["start_hour"]):
            fixes.append(f"FIX: {tag}.unit and {tag}.start_hour must be whole numbers, not text.")
            continue
        if item["decision"] == "booked":
            booked += 1
            if item["unit"] < 1:
                fixes.append(f"FIX: {tag} is booked, so unit must be 1 or higher.")
            if item["start_hour"] < 1 or item["start_hour"] > 24:
                fixes.append(f"FIX: {tag} is booked, so start_hour must be the requested hour on the 24-hour clock.")
        else:
            if item["unit"] != 0 or item["start_hour"] != 0:
                fixes.append(f"FIX: {tag} is not booked, so unit and start_hour must both be 0.")
    if not _is_int(data["booked_count"]):
        fixes.append("FIX: booked_count must be a whole number.")
    elif not fixes and int(data["booked_count"]) != booked:
        fixes.append(f"FIX: booked_count is {data['booked_count']} but {booked} entries are booked. Recount.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append(f"FAIL: {path} has wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} differs from expected.")
    elif exp != got:
        errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, dict) and "schedule" not in expected and "answer" in expected:
        expected = expected["answer"]
    got = json.loads(output.strip())
    errs: list[str] = []
    _cmp(expected, got, "answer", errs)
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
