#!/usr/bin/env python3
"""Two-layer checker for s1378 material requirement / yield tasks."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOL = 1e-3


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:
        return None, f"FIX: Output is not valid JSON ({exc.__class__.__name__})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for key in ("product", "charged_kg", "ingredients"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if "charged_kg" in obj and not isinstance(obj["charged_kg"], (int, float)) or isinstance(obj.get("charged_kg"), bool):
        fixes.append("FIX: charged_kg must be a number.")
    if "ingredients" in obj and not isinstance(obj["ingredients"], list):
        fixes.append("FIX: ingredients must be an array.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    got = json.loads(output)
    exp = case["expected"]
    if set(got.keys()) != set(exp.keys()):
        errors.append("FAIL: top-level keys differ from expected.")
    if got.get("product") != exp.get("product") or type(got.get("product")) is not str:
        errors.append("FAIL: product differs.")
    gc = got.get("charged_kg")
    ec = exp.get("charged_kg")
    if type(gc) not in (int, float) or type(ec) not in (int, float) or not math.isclose(gc, ec, abs_tol=TOL):
        errors.append("FAIL: charged_kg differs.")
    gi = got.get("ingredients")
    ei = exp.get("ingredients")
    if not isinstance(gi, list) or not isinstance(ei, list) or len(gi) != len(ei):
        errors.append("FAIL: ingredients list differs in length.")
    else:
        for g, e in zip(gi, ei):
            if not isinstance(g, dict) or g.get("name") != e.get("name") or type(g.get("name")) is not str:
                errors.append("FAIL: ingredient name differs.")
                break
            gv, ev = g.get("required_kg"), e.get("required_kg")
            if type(gv) not in (int, float) or type(ev) not in (int, float) or not math.isclose(gv, ev, abs_tol=TOL):
                errors.append("FAIL: ingredient required_kg differs.")
                break
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input"), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
