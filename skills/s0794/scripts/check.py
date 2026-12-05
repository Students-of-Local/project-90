#!/usr/bin/env python3
"""Two-layer checker for s0794 (procedure documentation record)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

PERF = ["completed_as_planned", "completed_modified", "not_completed"]
INTERP = ["normal", "benign", "indeterminate", "suspicious"]
OUTC = ["no_complication", "minor_complication", "major_complication"]
DOSE = ["required", "not_required"]
FOLLOW = ["within_24_hours", "within_1_week", "within_2_weeks", "within_30_days", "routine"]
TOP = ["procedures_documented", "complications_documented", "entries"]
ENTRY = ["accession", "procedure", "procedure_date", "performance", "interpretation",
         "outcome", "dose_review", "follow_up"]
ENUMS = {"performance": PERF, "interpretation": INTERP, "outcome": OUTC,
         "dose_review": DOSE, "follow_up": FOLLOW}


def _parse(output: str):
    text = output.strip()
    m = re.match(r"^```[a-zA-Z]*\s*\n(.*?)\n?```$", text, re.S)
    if m:
        text = m.group(1).strip()
    return json.loads(text)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _follow(performance, interpretation, outcome):
    if outcome == "major_complication":
        return "within_24_hours"
    if outcome == "minor_complication":
        return "within_1_week"
    if performance == "not_completed":
        return "within_1_week"
    if interpretation == "suspicious":
        return "within_2_weeks"
    if interpretation == "indeterminate":
        return "within_30_days"
    return "routine"


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with the JSON record only."]
    try:
        obj = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with one JSON object and no other text."]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != set(TOP):
        fixes.append("FIX: Top-level keys must be exactly: " + ", ".join(TOP) + ".")
    for k in ("procedures_documented", "complications_documented"):
        if k in obj and not _is_int(obj[k]):
            fixes.append("FIX: " + k + " must be a whole number, not text.")
    entries = obj.get("entries")
    if not isinstance(entries, list):
        fixes.append("FIX: entries must be a list with one object per procedure.")
        return fixes
    text_in = case_input if isinstance(case_input, str) else json.dumps(case_input)
    comp = 0
    for i, e in enumerate(entries):
        tag = "entries[" + str(i) + "]"
        if not isinstance(e, dict):
            fixes.append("FIX: " + tag + " must be an object.")
            continue
        if set(e.keys()) != set(ENTRY):
            fixes.append("FIX: " + tag + " keys must be exactly: " + ", ".join(ENTRY) + ".")
            continue
        for k in ("accession", "procedure", "procedure_date"):
            v = e[k]
            if not isinstance(v, str):
                fixes.append("FIX: " + tag + "." + k + " must be text.")
            elif v not in text_in:
                fixes.append("FIX: " + tag + "." + k + " '" + v + "' is not written in the log; copy it exactly.")
        for k, allowed in ENUMS.items():
            if e[k] not in allowed or not isinstance(e[k], str):
                fixes.append("FIX: " + tag + "." + k + " must be one of: " + ", ".join(allowed) + ".")
        if all(isinstance(e[k], str) and e[k] in ENUMS[k] for k in ENUMS):
            if e["outcome"] != "no_complication":
                comp += 1
            want = _follow(e["performance"], e["interpretation"], e["outcome"])
            if e["follow_up"] != want:
                fixes.append("FIX: " + tag + ".follow_up should be " + want + " by the priority rule.")
    if _is_int(obj.get("procedures_documented")) and int(obj["procedures_documented"]) != len(entries):
        fixes.append("FIX: procedures_documented must equal the number of entries (" + str(len(entries)) + ").")
    if _is_int(obj.get("complications_documented")) and int(obj["complications_documented"]) != comp:
        fixes.append("FIX: complications_documented must count entries whose outcome is not no_complication (" + str(comp) + ").")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: " + path + " should be an object.")
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: " + path + " keys differ from expected.")
            return
        for k in exp:
            _cmp(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: " + path + " should be a list of " + str(len(exp)) + " items.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, path + "[" + str(i) + "]", errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: " + path + " differs.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: " + path + " expected " + str(exp) + ".")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: " + path + " expected " + str(exp) + ".")
    else:
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: " + path + " expected '" + str(exp) + "'.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    got = _parse(output)
    _cmp(expected, got, "$", errors)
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
