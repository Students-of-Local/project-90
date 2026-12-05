#!/usr/bin/env python3
"""Two-layer checker for s0854 (MRI order review)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED = ["catalog_review", "code_check", "identity_check", "signature_check", "safety_check", "final_status"]
ENUMS = {
    "code_check": ["agrees", "conflicts", "no_catalog_match"],
    "identity_check": ["match", "mismatch"],
    "signature_check": ["signed", "unsigned"],
    "safety_check": ["clear", "conditional_review", "implant_hold", "renal_hold"],
    "final_status": ["confirmed", "clarify_order", "hold_for_safety"],
}
DECISIONS = ["prescribed", "not_prescribed"]


def _parse(output: str):
    text = output.strip() if isinstance(output, str) else ""
    if not text:
        return None, "FIX: Output is empty. Reply with one JSON object."
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not a single valid JSON object. Reply with only the JSON, nothing before or after it."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: The reply must be a JSON object with keys " + ", ".join(REQUIRED) + "."]
    fixes: list[str] = []
    for k in REQUIRED:
        if k not in obj:
            fixes.append("FIX: Missing key '%s'." % k)
    for k in obj:
        if k not in REQUIRED:
            fixes.append("FIX: Remove unknown key '%s'." % k)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    review = obj["catalog_review"]
    if not isinstance(review, list):
        return ["FIX: catalog_review must be a list with one entry per catalog line."]
    prescribed = 0
    for i, item in enumerate(review):
        if not isinstance(item, dict) or set(item.keys()) != {"code", "decision"}:
            fixes.append("FIX: catalog_review entry %d must have exactly the keys code and decision." % (i + 1))
            continue
        if not isinstance(item["code"], str) or item["code"] not in text:
            fixes.append("FIX: catalog_review entry %d: code must be copied exactly from the catalog in the input." % (i + 1))
        if item["decision"] not in DECISIONS or not isinstance(item["decision"], str):
            fixes.append("FIX: catalog_review entry %d: decision must be prescribed or not_prescribed." % (i + 1))
        elif item["decision"] == "prescribed":
            prescribed += 1
    for k, allowed in ENUMS.items():
        v = obj[k]
        if not isinstance(v, str) or v not in allowed:
            fixes.append("FIX: %s must be one of %s." % (k, ", ".join(allowed)))
    if fixes:
        return fixes
    if prescribed == 0 and obj["code_check"] != "no_catalog_match":
        fixes.append("FIX: No catalog line is prescribed, so code_check must be no_catalog_match.")
    if prescribed > 0 and obj["code_check"] == "no_catalog_match":
        fixes.append("FIX: A catalog line is prescribed, so code_check must be agrees or conflicts.")
    if obj["safety_check"] in ("implant_hold", "renal_hold"):
        want = "hold_for_safety"
    elif obj["signature_check"] == "unsigned" or obj["identity_check"] == "mismatch" or obj["code_check"] != "agrees":
        want = "clarify_order"
    else:
        want = "confirmed"
    if obj["final_status"] != want:
        fixes.append("FIX: With these checks final_status must be %s (apply the Step 7 rules in order)." % want)
    return fixes


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, dict):
        return isinstance(b, dict) and set(a.keys()) == set(b.keys()) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return isinstance(b, list) and len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, str):
        return isinstance(b, str) and a == b
    if isinstance(a, (int, float)):
        if not isinstance(b, (int, float)):
            return False
        return abs(a - b) < 1e-9
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    obj, err = _parse(output)
    if err:
        return errors or [err]
    if not _same(expected, obj):
        errors.append("FAIL: Answer differs from the expected answer.")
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
