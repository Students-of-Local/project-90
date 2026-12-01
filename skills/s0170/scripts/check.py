#!/usr/bin/env python3
"""Two-layer checker for s0170.

check_runtime sees only input and output. check_grade compares against case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUSES = {"met", "partially_met", "not_met"}
OVERALL = {"on_track", "at_risk", "off_track"}


def _parse(output: str):
    text = output.strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc.__class__.__name__}). Output one JSON object only."


def _is_num(v: Any) -> bool:
    return type(v) in (int, float) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Top-level value must be a JSON object."]
    required = ["report_title", "period", "objectives", "financial_summary", "accomplishments", "overall_status"]
    for k in required:
        if k not in data:
            fixes.append(f"FIX: Missing key '{k}'.")
    extra = set(data) - set(required)
    if extra:
        fixes.append(f"FIX: Remove extra keys: {sorted(extra)}.")
    if not isinstance(data.get("report_title"), str):
        fixes.append("FIX: report_title must be a string.")
    if not isinstance(data.get("period"), str):
        fixes.append("FIX: period must be a string.")
    objs = data.get("objectives")
    if not isinstance(objs, list):
        fixes.append("FIX: objectives must be an array.")
    else:
        for i, o in enumerate(objs):
            if not isinstance(o, dict):
                fixes.append(f"FIX: objectives[{i}] must be an object.")
                continue
            for k in ("name", "target", "actual", "status"):
                if k not in o:
                    fixes.append(f"FIX: objectives[{i}] missing '{k}'.")
            if "target" in o and not _is_num(o["target"]):
                fixes.append(f"FIX: objectives[{i}].target must be a number.")
            if "actual" in o and not _is_num(o["actual"]):
                fixes.append(f"FIX: objectives[{i}].actual must be a number.")
            if o.get("status") not in STATUSES:
                fixes.append(f"FIX: objectives[{i}].status must be one of met, partially_met, not_met.")
    fs = data.get("financial_summary")
    if not isinstance(fs, dict):
        fixes.append("FIX: financial_summary must be an object.")
    else:
        for k in ("budget", "spend", "variance"):
            if k not in fs:
                fixes.append(f"FIX: financial_summary missing '{k}'.")
            elif not _is_num(fs[k]):
                fixes.append(f"FIX: financial_summary.{k} must be a number.")
    acc = data.get("accomplishments")
    if not isinstance(acc, list) or not all(isinstance(a, str) for a in acc):
        fixes.append("FIX: accomplishments must be an array of strings.")
    if data.get("overall_status") not in OVERALL:
        fixes.append("FIX: overall_status must be one of on_track, at_risk, off_track.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    data = json.loads(output.strip())
    if type(data) is not dict or set(data) != set(exp):
        return ["FAIL: top-level keys differ from expected."]
    for k in ("report_title", "period", "overall_status"):
        if type(data[k]) is not type(exp[k]) or data[k] != exp[k]:
            errors.append(f"FAIL: {k} differs.")
    if type(data["objectives"]) is not list or len(data["objectives"]) != len(exp["objectives"]):
        errors.append("FAIL: objectives length differs.")
    else:
        for i, (g, e) in enumerate(zip(data["objectives"], exp["objectives"])):
            for k in ("name", "status"):
                if type(g.get(k)) is not type(e[k]) or g.get(k) != e[k]:
                    errors.append(f"FAIL: objectives[{i}].{k} differs.")
            for k in ("target", "actual"):
                if type(g.get(k)) not in (int, float) or abs(g[k] - e[k]) > 1e-9:
                    errors.append(f"FAIL: objectives[{i}].{k} differs.")
    gf, ef = data["financial_summary"], exp["financial_summary"]
    for k in ("budget", "spend", "variance"):
        if type(gf.get(k)) not in (int, float) or abs(gf[k] - ef[k]) > 1e-9:
            errors.append(f"FAIL: financial_summary.{k} differs.")
    if data["accomplishments"] != exp["accomplishments"] or type(data["accomplishments"]) is not list:
        errors.append("FAIL: accomplishments differ.")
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
