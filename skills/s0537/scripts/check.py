#!/usr/bin/env python3
"""Two-layer checker for s0537 (Hardy-Weinberg chi-square)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["locus", "allele_a_frequency", "allele_b_frequency", "chi_square", "degrees_of_freedom", "equilibrium_rejected"]


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes = []
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Output must have exactly the keys: " + ", ".join(KEYS) + ".")
    if obj.get("equilibrium_rejected") not in ("yes", "no"):
        fixes.append("FIX: equilibrium_rejected must be \"yes\" or \"no\".")
    if not isinstance(obj.get("degrees_of_freedom"), int) or isinstance(obj.get("degrees_of_freedom"), bool):
        fixes.append("FIX: degrees_of_freedom must be an integer.")
    return fixes


def _close(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return math.isclose(float(a), float(b), rel_tol=0.0, abs_tol=1e-4)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    for k in KEYS:
        if k not in exp:
            continue
        if k in ("locus", "equilibrium_rejected"):
            if type(obj.get(k)) is not type(exp[k]) or obj.get(k) != exp[k]:
                errors.append(f"FAIL: {k} mismatch.")
        elif k == "degrees_of_freedom":
            if type(obj.get(k)) is not int or obj.get(k) != exp[k]:
                errors.append(f"FAIL: {k} mismatch.")
        else:
            if not _close(obj.get(k), exp[k]):
                errors.append(f"FAIL: {k} mismatch.")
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
