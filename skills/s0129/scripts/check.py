#!/usr/bin/env python3
"""Two-layer checker for s0129."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ORDER = ["Schedule 1", "Schedule A", "Schedule B", "Schedule C",
         "Schedule D and Form 8949", "Schedule E", "Form 8863"]
NONE = "No extra form"
FORMS = [NONE] + ORDER


def _load(output: Any):
    if not isinstance(output, str):
        return None
    t = output.strip()
    if t.startswith("```") and t.endswith("```") and len(t) > 6:
        t = t[3:-3].strip()
        if t.startswith("json"):
            t = t[4:].strip()
    try:
        return json.loads(t)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj = _load(output)
    if not isinstance(obj, dict):
        return ["FIX: Reply must be exactly one valid JSON object, no extra text."]
    if set(obj.keys()) != {"taxpayer", "record_forms", "forms_to_file"}:
        return ["FIX: Keys must be exactly taxpayer, record_forms, forms_to_file."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(obj["taxpayer"], str):
        fixes.append("FIX: taxpayer must be a string.")
    elif obj["taxpayer"] not in text:
        fixes.append("FIX: taxpayer must be copied exactly from the packet.")
    rf = obj["record_forms"]
    used = set()
    if not isinstance(rf, list) or not rf:
        fixes.append("FIX: record_forms must be a non-empty list, one entry per document.")
    else:
        for i, e in enumerate(rf):
            if not isinstance(e, dict) or set(e.keys()) != {"issuer", "form"}:
                fixes.append(f"FIX: record_forms[{i}] must have exactly issuer and form.")
                continue
            if not isinstance(e["issuer"], str) or e["issuer"] not in text:
                fixes.append(f"FIX: record_forms[{i}].issuer must be copied exactly from the packet.")
            if not isinstance(e["form"], str) or e["form"] not in FORMS:
                fixes.append(f"FIX: record_forms[{i}].form must be one of {FORMS}.")
            elif e["form"] != NONE:
                used.add(e["form"])
    ff = obj["forms_to_file"]
    if not isinstance(ff, list) or any(not isinstance(x, str) or x not in ORDER for x in ff):
        fixes.append(f"FIX: forms_to_file must be a list of values from {ORDER}.")
    elif not fixes:
        want = [f for f in ORDER if f in used]
        if ff != want:
            fixes.append(f"FIX: forms_to_file should list each used form once in the fixed order: {want}.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if type(exp) is not type(got):
        errs.append(f"FAIL: {path} has the wrong type.")
    elif isinstance(exp, dict):
        if set(exp) != set(got):
            errs.append(f"FAIL: {path} keys differ.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if len(exp) != len(got):
            errs.append(f"FAIL: {path} length differs.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, (int, float)) and not isinstance(exp, bool):
        if abs(exp - got) > 1e-9:
            errs.append(f"FAIL: {path} differs.")
    elif exp != got:
        errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            pass
    if isinstance(exp, dict) and "record_forms" not in exp and isinstance(exp.get("answer"), dict):
        exp = exp["answer"]
    _cmp(exp, _load(output), "out", errors)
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
