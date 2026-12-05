#!/usr/bin/env python3
"""Two-layer checker for the MRI order review skill (s0854)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = [
    "order_number", "prescribed_region", "prescribed_contrast", "signature_check",
    "indication_check", "laterality_check", "order_date_check",
    "contrast_safety_check", "schedule_check", "decision",
]
PF = ["pass", "fail"]
PFN = ["pass", "fail", "not_needed"]
ENUMS = {
    "prescribed_region": ["brain", "cervical_spine", "lumbar_spine", "knee", "shoulder", "abdomen"],
    "prescribed_contrast": ["no_contrast", "with_contrast", "both"],
    "signature_check": PF,
    "indication_check": PF,
    "laterality_check": PFN,
    "order_date_check": PF,
    "contrast_safety_check": PFN,
    "schedule_check": PF,
    "decision": ["confirm_exam", "return_to_physician", "hold_contrast_safety", "correct_schedule"],
}


def _parse(output: str):
    t = output.strip()
    if t.startswith("```"):
        lines = t.split("\n")
        if len(lines) >= 2 and lines[-1].strip() == "```":
            t = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(t)
    except Exception:
        return None


def _decide(o: dict) -> str:
    if "fail" in (o["signature_check"], o["indication_check"], o["laterality_check"], o["order_date_check"]):
        return "return_to_physician"
    if o["contrast_safety_check"] == "fail":
        return "hold_contrast_safety"
    if o["schedule_check"] == "fail":
        return "correct_schedule"
    return "confirm_exam"


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be exactly one JSON object and nothing else (no fences, no prose)."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Remove unknown key '{k}'.")
    if fixes:
        return fixes
    for k in KEYS:
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: '{k}' must be a JSON string.")
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not obj["order_number"] or obj["order_number"] not in text:
        fixes.append("FIX: order_number must be copied exactly from the requisition.")
    for k, allowed in ENUMS.items():
        if obj[k] not in allowed:
            fixes.append(f"FIX: '{k}' must be one of {allowed}.")
    if fixes:
        return fixes
    lateral = obj["prescribed_region"] in ("knee", "shoulder")
    if lateral == (obj["laterality_check"] == "not_needed"):
        fixes.append("FIX: laterality_check is not_needed only when region is not knee or shoulder.")
    if (obj["prescribed_contrast"] == "no_contrast") != (obj["contrast_safety_check"] == "not_needed"):
        fixes.append("FIX: contrast_safety_check is not_needed only when prescribed_contrast is no_contrast.")
    if obj["decision"] != _decide(obj):
        fixes.append("FIX: decision does not follow the rule: any order check fail -> return_to_physician; else contrast safety fail -> hold_contrast_safety; else schedule fail -> correct_schedule; else confirm_exam.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer is not valid JSON."]
    if not isinstance(exp, dict):
        return ["FAIL: expected answer is not an object."]
    out: list[str] = []
    for k in sorted(set(exp) | set(obj)):
        if k not in obj:
            out.append(f"FAIL: missing '{k}'.")
        elif k not in exp:
            out.append(f"FAIL: unexpected '{k}'.")
        elif type(obj[k]) is not type(exp[k]):
            out.append(f"FAIL: '{k}' has the wrong type.")
        elif obj[k] != exp[k]:
            out.append(f"FAIL: '{k}' is {obj[k]!r}, expected {exp[k]!r}.")
    return out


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
