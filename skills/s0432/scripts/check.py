#!/usr/bin/env python3
"""Two-layer checker for s0432."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

AREAS = {"array", "wiring", "mounting", "inverter", "grounding", "documentation"}
STATUSES = {"pass", "fail", "not_verified"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(data.keys()) != {"project_name", "checklist"}:
        fixes.append("FIX: Top-level keys must be exactly project_name and checklist.")
    if not isinstance(data.get("project_name"), str):
        fixes.append("FIX: project_name must be a string.")
    cl = data.get("checklist")
    if not isinstance(cl, list):
        fixes.append("FIX: checklist must be an array.")
        return fixes
    for i, e in enumerate(cl):
        if not isinstance(e, dict) or set(e.keys()) != {"area", "item", "status"}:
            fixes.append(f"FIX: checklist[{i}] must have exactly area, item, status.")
            continue
        if e["area"] not in AREAS:
            fixes.append(f"FIX: checklist[{i}].area must be one of the allowed areas.")
        if not isinstance(e["item"], str):
            fixes.append(f"FIX: checklist[{i}].item must be a string.")
        if e["status"] not in STATUSES:
            fixes.append(f"FIX: checklist[{i}].status must be pass, fail, or not_verified.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    if type(got["project_name"]) is not type(exp["project_name"]) or got["project_name"] != exp["project_name"]:
        errors.append("FAIL: project_name differs from expected.")
    if not isinstance(got["checklist"], list) or len(got["checklist"]) != len(exp["checklist"]):
        errors.append("FAIL: checklist length differs from expected.")
        return errors
    for i, (g, e) in enumerate(zip(got["checklist"], exp["checklist"])):
        for k in ("area", "item", "status"):
            if type(g[k]) is not type(e[k]) or g[k] != e[k]:
                errors.append(f"FAIL: checklist[{i}].{k} differs from expected.")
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
