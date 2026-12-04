#!/usr/bin/env python3
"""Two-layer checker for s0369 (security control quality from performance indicators)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

RATINGS = ("effective", "needs_improvement", "ineffective")
OVERALL = ("strong", "adequate", "weak")
TOP = {"controls", "effective_count", "needs_improvement_count", "ineffective_count", "overall_quality"}
CKEYS = {"control_id", "rate_percent", "rating"}
TOL = 0.01


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v.is_integer()


def _is_num(v: Any) -> bool:
    return (not isinstance(v, bool)) and isinstance(v, (int, float)) and math.isfinite(v)


def _parse(output: str):
    text = output.strip() if isinstance(output, str) else ""
    if not text:
        return None, ["FIX: Output is empty."]
    if text.startswith("```"):
        return None, ["FIX: Remove the ``` fences; reply with the JSON object only."]
    try:
        obj = json.loads(text)
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Reply with one JSON object and nothing else."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _shape(obj: dict) -> list[str]:
    fixes: list[str] = []
    keys = set(obj.keys())
    for k in sorted(TOP - keys):
        fixes.append(f"FIX: Missing field '{k}'.")
    for k in sorted(keys - TOP):
        fixes.append(f"FIX: Remove unknown field '{k}'.")
    ctrls = obj.get("controls")
    if "controls" in obj:
        if not isinstance(ctrls, list) or not ctrls:
            fixes.append("FIX: 'controls' must be a non-empty array with one entry per control row.")
        else:
            for i, c in enumerate(ctrls):
                if not isinstance(c, dict):
                    fixes.append(f"FIX: controls[{i}] must be an object.")
                    continue
                ck = set(c.keys())
                for k in sorted(CKEYS - ck):
                    fixes.append(f"FIX: controls[{i}] is missing '{k}'.")
                for k in sorted(ck - CKEYS):
                    fixes.append(f"FIX: controls[{i}] has unknown field '{k}'.")
                if "control_id" in c and not isinstance(c["control_id"], str):
                    fixes.append(f"FIX: controls[{i}].control_id must be a string.")
                if "rate_percent" in c:
                    if not _is_num(c["rate_percent"]):
                        fixes.append(f"FIX: controls[{i}].rate_percent must be a number (no % sign, no quotes).")
                    elif c["rate_percent"] < 0:
                        fixes.append(f"FIX: controls[{i}].rate_percent must not be negative.")
                if "rating" in c and (not isinstance(c["rating"], str) or c["rating"] not in RATINGS):
                    fixes.append(f"FIX: controls[{i}].rating must be one of {', '.join(RATINGS)}.")
    for k in ("effective_count", "needs_improvement_count", "ineffective_count"):
        if k in obj and (not _is_int(obj[k]) or obj[k] < 0):
            fixes.append(f"FIX: '{k}' must be a non-negative integer.")
    if "overall_quality" in obj and (not isinstance(obj["overall_quality"], str) or obj["overall_quality"] not in OVERALL):
        fixes.append(f"FIX: 'overall_quality' must be one of {', '.join(OVERALL)}.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    fixes = _shape(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    tally = {r: 0 for r in RATINGS}
    for i, c in enumerate(obj["controls"]):
        if c["control_id"] not in text:
            fixes.append(f"FIX: controls[{i}].control_id '{c['control_id']}' does not appear in the input; copy the ID exactly.")
        tally[c["rating"]] += 1
    ids = [c["control_id"] for c in obj["controls"]]
    if len(set(ids)) != len(ids):
        fixes.append("FIX: A control_id appears twice; list each control once.")
    if tally["effective"] != obj["effective_count"]:
        fixes.append(f"FIX: effective_count should be {tally['effective']} to match the ratings.")
    if tally["needs_improvement"] != obj["needs_improvement_count"]:
        fixes.append(f"FIX: needs_improvement_count should be {tally['needs_improvement']} to match the ratings.")
    if tally["ineffective"] != obj["ineffective_count"]:
        fixes.append(f"FIX: ineffective_count should be {tally['ineffective']} to match the ratings.")
    if tally["ineffective"] >= 1:
        want = "weak"
    elif tally["needs_improvement"] == 0:
        want = "strong"
    else:
        want = "adequate"
    if obj["overall_quality"] != want:
        fixes.append(f"FIX: overall_quality should be '{want}' for these ratings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except ValueError:
            return ["FAIL: expected answer is unreadable."]
    obj = json.loads(output.strip())
    errs: list[str] = []
    if set(obj.keys()) != set(exp.keys()):
        errs.append("FAIL: field set differs from expected.")
        return errs
    ec, oc = exp["controls"], obj["controls"]
    if len(ec) != len(oc):
        errs.append(f"FAIL: expected {len(ec)} controls, got {len(oc)}.")
    else:
        for i, (e, o) in enumerate(zip(ec, oc)):
            if o["control_id"] != e["control_id"]:
                errs.append(f"FAIL: controls[{i}].control_id expected '{e['control_id']}'.")
            if not _is_num(o["rate_percent"]) or abs(float(o["rate_percent"]) - float(e["rate_percent"])) > TOL:
                errs.append(f"FAIL: controls[{i}].rate_percent expected {e['rate_percent']}.")
            if o["rating"] != e["rating"]:
                errs.append(f"FAIL: controls[{i}].rating expected '{e['rating']}'.")
    for k in ("effective_count", "needs_improvement_count", "ineffective_count"):
        if not _is_int(obj[k]) or int(obj[k]) != int(exp[k]):
            errs.append(f"FAIL: {k} expected {exp[k]}.")
    if obj["overall_quality"] != exp["overall_quality"]:
        errs.append(f"FAIL: overall_quality expected '{exp['overall_quality']}'.")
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
