#!/usr/bin/env python3
"""Two-layer checker for s0813 (orthoptic test interpretation)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ENUMS = {
    "acuity": ["normal", "interocular_difference", "reduced_both"],
    "alignment": ["aligned", "esotropia", "exotropia", "esophoria", "exophoria"],
    "pattern": ["none", "convergence_insufficiency_type", "divergence_excess_type",
                "convergence_excess_type", "divergence_insufficiency_type"],
    "npc": ["normal", "borderline", "remote"],
    "stereo": ["normal", "reduced", "poor"],
    "plan": ["routine_recall", "treatment_review", "urgent_referral"],
}
KEYS = ["patient_ref"] + list(ENUMS)


def _parse(output: str):
    t = output.strip()
    if t.startswith("```"):
        lines = t.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    try:
        return json.loads(t)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object and nothing else."]
    fixes: list[str] = []
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key {k}.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key {k}.")
    for k in KEYS:
        if k not in obj:
            continue
        v = obj[k]
        if not isinstance(v, str):
            fixes.append(f"FIX: {k} must be a string.")
        elif k in ENUMS and v not in ENUMS[k]:
            fixes.append(f"FIX: {k} must be one of {ENUMS[k]}.")
    if isinstance(obj.get("patient_ref"), str) and isinstance(case_input, str):
        if obj["patient_ref"] not in case_input:
            fixes.append("FIX: patient_ref must be copied exactly from the note.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    for k in KEYS:
        if obj.get(k) != exp.get(k):
            errors.append(f"FAIL: {k} is {obj.get(k)!r}, expected {exp.get(k)!r}.")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = (check_runtime(case["input"], output) if args.phase == "runtime"
              else check_grade(case, output))
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
