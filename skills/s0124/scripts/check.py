#!/usr/bin/env python3
"""Two-layer checker for s0124 (accounting method compliance exam)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = [
    "taxpayer",
    "total_gross_receipts",
    "size_status",
    "accrual_required",
    "method_finding",
    "governing_method",
    "entries",
    "total_misstated_amount",
]
ENUMS = {
    "size_status": ["at_or_under_limit", "over_limit"],
    "accrual_required": ["yes", "no"],
    "method_finding": ["compliant", "not_compliant"],
    "governing_method": ["cash", "accrual"],
}
ENTRY_FINDINGS = ["correct_year", "wrong_year"]


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _parse(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty."]
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove the ``` fences; output only the JSON object."]
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output is not valid JSON. Output exactly one JSON object and nothing else."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    keys = set(obj.keys())
    for k in TOP_KEYS:
        if k not in keys:
            fixes.append("FIX: Missing field '%s'." % k)
    for k in sorted(keys - set(TOP_KEYS)):
        fixes.append("FIX: Remove extra field '%s'." % k)
    if fixes:
        return fixes
    if not isinstance(obj["taxpayer"], str):
        fixes.append("FIX: taxpayer must be a string.")
    for k in ("total_gross_receipts", "total_misstated_amount"):
        if not _is_int(obj[k]):
            fixes.append("FIX: %s must be a whole number with no quotes, commas or $." % k)
    for k, allowed in ENUMS.items():
        if obj[k] not in allowed or not isinstance(obj[k], str):
            fixes.append("FIX: %s must be one of %s." % (k, ", ".join(allowed)))
    ents = obj["entries"]
    if not isinstance(ents, list):
        fixes.append("FIX: entries must be a list.")
        return fixes
    ids = []
    any_wrong = False
    for i, e in enumerate(ents):
        if not isinstance(e, dict) or set(e.keys()) != {"entry_id", "finding"}:
            fixes.append("FIX: entries[%d] must have exactly entry_id and finding." % i)
            continue
        if not isinstance(e["entry_id"], str):
            fixes.append("FIX: entries[%d].entry_id must be a string." % i)
        else:
            ids.append(e["entry_id"])
        if e["finding"] not in ENTRY_FINDINGS or not isinstance(e["finding"], str):
            fixes.append("FIX: entries[%d].finding must be correct_year or wrong_year." % i)
        elif e["finding"] == "wrong_year":
            any_wrong = True
    if fixes:
        return fixes
    if len(set(ids)) != len(ids):
        fixes.append("FIX: Each entry_id may appear only once.")
    if obj["total_misstated_amount"] < 0:
        fixes.append("FIX: total_misstated_amount cannot be negative.")
    if not any_wrong and obj["total_misstated_amount"] != 0:
        fixes.append("FIX: No entry is wrong_year, so total_misstated_amount must be 0.")
    if obj["accrual_required"] == "yes":
        if obj["size_status"] != "over_limit":
            fixes.append("FIX: accrual_required yes needs size_status over_limit.")
        if obj["governing_method"] != "accrual":
            fixes.append("FIX: accrual_required yes means governing_method must be accrual.")
    if obj["method_finding"] == "not_compliant" and obj["accrual_required"] != "yes":
        fixes.append("FIX: not_compliant is only possible when accrual_required is yes.")
    if obj["size_status"] == "over_limit" and obj["total_gross_receipts"] <= 0:
        fixes.append("FIX: total_gross_receipts looks wrong; add the 3 latest prior years.")
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if isinstance(obj["taxpayer"], str) and obj["taxpayer"] not in text:
        fixes.append("FIX: taxpayer must be copied exactly from the packet.")
    for i in ids:
        if i not in text:
            fixes.append("FIX: entry_id '%s' is not in the packet; copy ids exactly." % i)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s is wrong." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s expected %s." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %s." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected '%s'." % (path, exp))
    else:
        if got != exp:
            errs.append("FAIL: %s is wrong." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    obj = json.loads(output.strip())
    errs: list[str] = []
    _cmp(expected, obj, "answer", errs)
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
