#!/usr/bin/env python3
"""Two-layer checker for s0719 (notify supervisor of major equipment repairs).

Layer 1 (runtime): sees only the input and the answer; prints FIX: lines.
Layer 2 (grade): runtime checks plus strict comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REASONS = ["cost_over_threshold", "safety_hazard", "both", "none"]
TOP_KEYS = {"supervisor", "items", "notify_count"}
ITEM_KEYS = {"equipment", "notify", "reason"}


def _parse(output: str) -> Any:
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 2 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    return json.loads(text)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    try:
        data = _parse(output)
    except ValueError:
        return ["FIX: Output must be exactly one JSON object, with no extra words before or after it."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object with keys supervisor, items, notify_count."]
    if set(data.keys()) != TOP_KEYS:
        fixes.append("FIX: Top-level keys must be exactly supervisor, items, notify_count.")
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    sup = data["supervisor"]
    if not isinstance(sup, str) or not sup:
        fixes.append("FIX: supervisor must be the supervisor's name as a string.")
    elif sup not in text:
        fixes.append("FIX: supervisor must be copied exactly from the input (no title words).")
    items = data["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: items must be a non-empty list with one entry per log row.")
        return fixes
    yes = 0
    for i, it in enumerate(items):
        tag = "items[%d]" % i
        if not isinstance(it, dict) or set(it.keys()) != ITEM_KEYS:
            fixes.append("FIX: %s must have exactly equipment, notify, reason." % tag)
            continue
        eq = it["equipment"]
        if not isinstance(eq, str) or not eq or eq not in text:
            fixes.append("FIX: %s equipment must be copied exactly from the log row." % tag)
        if it["notify"] not in ("yes", "no"):
            fixes.append("FIX: %s notify must be yes or no." % tag)
            continue
        if not isinstance(it["reason"], str) or it["reason"] not in REASONS:
            fixes.append("FIX: %s reason must be cost_over_threshold, safety_hazard, both or none." % tag)
            continue
        if (it["notify"] == "yes") != (it["reason"] != "none"):
            fixes.append("FIX: %s notify must be no exactly when reason is none." % tag)
        if it["notify"] == "yes":
            yes += 1
    nc = data["notify_count"]
    if not _is_int(nc):
        fixes.append("FIX: notify_count must be a whole number, not text.")
    elif int(nc) != yes:
        fixes.append("FIX: notify_count must equal the number of items with notify yes (%d)." % yes)
    return fixes


def _compare(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: %s keys differ from expected." % path)
            return
        for k in exp:
            _compare(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            errs.append("FAIL: %s should be a list." % path)
            return
        if len(exp) != len(got):
            errs.append("FAIL: %s has %d entries, expected %d." % (path, len(got), len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _compare(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s differs from expected." % path)
    else:
        if got != exp:
            errs.append("FAIL: %s differs from expected." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    try:
        data = _parse(output) if isinstance(output, str) else None
    except ValueError:
        data = None
    if data is None:
        errors.append("FAIL: output is not parseable JSON.")
        return errors
    _compare(expected, data, "answer", errors)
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
