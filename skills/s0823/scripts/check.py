#!/usr/bin/env python3
"""Two-layer checker for s0823 (refraction corrections)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOL = 0.0005
NUM = ["minus_sphere", "minus_cylinder", "spherical_equivalent", "contact_sphere", "contact_cylinder"]
INT = ["minus_axis", "contact_axis"]
STR = {"eye": ["OD", "OS"], "compensation": ["applied", "not_needed"]}
KEYS = ["eye", "minus_sphere", "minus_cylinder", "minus_axis", "spherical_equivalent",
        "compensation", "contact_sphere", "contact_cylinder", "contact_axis"]


def _parse(output: str):
    t = output.strip()
    if t.startswith("```"):
        lines = t.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    try:
        return json.loads(t), None
    except Exception:
        return None, "FIX: Output must be one valid JSON object and nothing else."


def _isnum(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _isint(v):
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == int(v)


def _shape(obj) -> list[str]:
    fixes = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key {k}.")
    if fixes:
        return fixes
    for k, allowed in STR.items():
        if not isinstance(obj[k], str) or obj[k] not in allowed:
            fixes.append(f"FIX: {k} must be exactly one of {allowed}.")
    for k in NUM:
        if not _isnum(obj[k]):
            fixes.append(f"FIX: {k} must be a JSON number, not text.")
    for k in INT:
        if not _isint(obj[k]):
            fixes.append(f"FIX: {k} must be a whole-number JSON integer.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _shape(obj)
    if fixes:
        return fixes
    if obj["minus_cylinder"] > 0:
        fixes.append("FIX: minus_cylinder must be zero or negative. Transpose: sphere+cyl, cyl*-1, axis +/-90.")
    for k in INT:
        if not 1 <= obj[k] <= 180:
            fixes.append(f"FIX: {k} must be from 1 to 180.")
    if abs(obj["spherical_equivalent"] - (obj["minus_sphere"] + obj["minus_cylinder"] / 2)) > TOL:
        fixes.append("FIX: spherical_equivalent must be minus_sphere + minus_cylinder / 2.")
    if obj["contact_axis"] != obj["minus_axis"]:
        fixes.append("FIX: contact_axis must equal minus_axis.")
    f1 = obj["minus_sphere"]
    f2 = f1 + obj["minus_cylinder"]
    big = max(abs(f1), abs(f2)) >= 4 - 1e-9
    if big and obj["compensation"] != "applied":
        fixes.append("FIX: a meridian is 4.00 D or stronger, so compensation must be applied.")
    if not big and obj["compensation"] != "not_needed":
        fixes.append("FIX: both meridians are under 4.00 D, so compensation must be not_needed.")
    if obj["compensation"] == "not_needed":
        if abs(obj["contact_sphere"] - obj["minus_sphere"]) > TOL or abs(obj["contact_cylinder"] - obj["minus_cylinder"]) > TOL:
            fixes.append("FIX: with not_needed the contact values must equal the minus-form values.")
    else:
        for k in ("contact_sphere", "contact_cylinder"):
            if abs(obj[k] * 4 - round(obj[k] * 4)) > 1e-6:
                fixes.append(f"FIX: {k} must be a multiple of 0.25.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output)
    if err or _shape(obj):
        return errors or [err]
    exp = case["expected"]
    for k in STR:
        if obj[k] != exp[k]:
            errors.append(f"FAIL: {k} is {obj[k]!r}, expected {exp[k]!r}.")
    for k in NUM:
        if abs(float(obj[k]) - float(exp[k])) > TOL:
            errors.append(f"FAIL: {k} is {obj[k]}, expected {exp[k]}.")
    for k in INT:
        if int(obj[k]) != int(exp[k]):
            errors.append(f"FAIL: {k} is {obj[k]}, expected {exp[k]}.")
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
