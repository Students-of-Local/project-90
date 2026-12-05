#!/usr/bin/env python3
"""Two-layer checker for s0723 (video console regulation)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

PARAMS = ["fidelity", "brightness", "contrast"]
ACTIONS = ["raise", "lower", "hold"]
STATUSES = ["ready", "adjust"]
TOP_KEYS = ["channel", "controls", "adjustments_needed", "status"]
CTRL_KEYS = ["parameter", "error", "action", "new_setting"]
TOL = 0.0005


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 3 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except ValueError:
        return None, "FIX: Output is not valid JSON. Reply with exactly one JSON object and nothing else."


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _structure(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if sorted(obj.keys()) != sorted(TOP_KEYS):
        return ["FIX: Top-level keys must be exactly channel, controls, adjustments_needed, status."]
    if not isinstance(obj["channel"], str):
        fixes.append("FIX: channel must be a string.")
    controls = obj["controls"]
    non_hold = 0
    if not isinstance(controls, list) or len(controls) != 3:
        fixes.append("FIX: controls must be a list of exactly 3 items (fidelity, brightness, contrast).")
    else:
        for i, c in enumerate(controls):
            tag = PARAMS[i]
            if not isinstance(c, dict) or sorted(c.keys()) != sorted(CTRL_KEYS):
                fixes.append("FIX: control %d must have exactly parameter, error, action, new_setting." % (i + 1))
                continue
            if c["parameter"] != tag:
                fixes.append("FIX: control %d must have parameter \"%s\" (order: fidelity, brightness, contrast)." % (i + 1, tag))
            if not _is_num(c["error"]):
                fixes.append("FIX: %s error must be a plain number." % tag)
            if not _is_num(c["new_setting"]):
                fixes.append("FIX: %s new_setting must be a plain number." % tag)
            if not isinstance(c["action"], str) or c["action"] not in ACTIONS:
                fixes.append("FIX: %s action must be raise, lower or hold." % tag)
                continue
            if c["action"] != "hold":
                non_hold += 1
            if _is_num(c["error"]):
                if c["action"] == "raise" and not c["error"] < 0:
                    fixes.append("FIX: %s is raise, so error (reading minus target) must be below 0." % tag)
                if c["action"] == "lower" and not c["error"] > 0:
                    fixes.append("FIX: %s is lower, so error (reading minus target) must be above 0." % tag)
    if not _is_int(obj["adjustments_needed"]):
        fixes.append("FIX: adjustments_needed must be a whole number.")
    elif isinstance(controls, list) and len(controls) == 3 and not fixes:
        if int(obj["adjustments_needed"]) != non_hold:
            fixes.append("FIX: adjustments_needed must equal the number of raise/lower actions (%d)." % non_hold)
    if not isinstance(obj["status"], str) or obj["status"] not in STATUSES:
        fixes.append("FIX: status must be ready or adjust.")
    elif _is_int(obj["adjustments_needed"]):
        want = "ready" if int(obj["adjustments_needed"]) == 0 else "adjust"
        if obj["status"] != want:
            fixes.append("FIX: status must be %s when adjustments_needed is %d." % (want, int(obj["adjustments_needed"])))
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _structure(obj)
    if not fixes:
        text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
        if obj["channel"] not in text:
            fixes.append("FIX: channel must be copied exactly from the log.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    errors = _structure(obj)
    if errors:
        return errors
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    if obj["channel"] != exp["channel"]:
        errors.append("FAIL: channel differs from expected.")
    for i, (g, e) in enumerate(zip(obj["controls"], exp["controls"])):
        tag = PARAMS[i]
        if g["parameter"] != e["parameter"]:
            errors.append("FAIL: %s parameter differs." % tag)
        if g["action"] != e["action"]:
            errors.append("FAIL: %s action should be %s." % (tag, e["action"]))
        if abs(g["error"] - e["error"]) > TOL:
            errors.append("FAIL: %s error is wrong." % tag)
        if abs(g["new_setting"] - e["new_setting"]) > TOL:
            errors.append("FAIL: %s new_setting is wrong." % tag)
    if len(obj["controls"]) != len(exp["controls"]):
        errors.append("FAIL: wrong number of controls.")
    if int(obj["adjustments_needed"]) != exp["adjustments_needed"]:
        errors.append("FAIL: adjustments_needed is wrong.")
    if obj["status"] != exp["status"]:
        errors.append("FAIL: status is wrong.")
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
