#!/usr/bin/env python3
"""Two-layer checker for s0317 (QA test specification handoff).

Layer 1 (runtime): sees only case input and the candidate output.
Layer 2 (grade): runtime checks plus an exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

PRIORITIES = ("P1", "P2", "P3")
TYPES = ("full_functional", "regression", "fix_verification")
TEAMS = ("gameplay_qa", "network_qa", "ui_qa", "media_qa")
KEYS = ("build_label", "qa_lead", "specs", "total_test_passes", "p1_count")
SPEC_KEYS = ("feature_id", "priority", "test_type", "qa_team", "test_passes")


def _parse(output: Any):
    if not isinstance(output, str):
        return None, "FIX: Output must be a JSON text."
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty. Reply with one JSON object."
    if s.startswith("```"):
        lines = s.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with exactly one JSON object and no extra text."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input)
    except Exception:
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object with keys " + ", ".join(KEYS) + "."]
    for k in KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key '{k}'.")
    for k in obj:
        if k not in KEYS:
            fixes.append(f"FIX: Unknown key '{k}'. Remove it.")
    if fixes:
        return fixes
    text = _text(case_input)
    for k in ("build_label", "qa_lead"):
        if not isinstance(obj[k], str):
            fixes.append(f"FIX: '{k}' must be a string.")
        elif obj[k] not in text:
            fixes.append(f"FIX: '{k}' value '{obj[k]}' is not written that way in the input. Copy it exactly.")
    specs = obj["specs"]
    if not isinstance(specs, list) or not specs:
        fixes.append("FIX: 'specs' must be a non-empty list with one entry per feature.")
        return fixes
    total = 0
    p1 = 0
    ok_nums = True
    for i, sp in enumerate(specs):
        tag = f"specs[{i}]"
        if not isinstance(sp, dict):
            fixes.append(f"FIX: {tag} must be an object.")
            ok_nums = False
            continue
        for k in SPEC_KEYS:
            if k not in sp:
                fixes.append(f"FIX: {tag} is missing '{k}'.")
                ok_nums = False
        for k in sp:
            if k not in SPEC_KEYS:
                fixes.append(f"FIX: {tag} has unknown key '{k}'. Remove it.")
        if not all(k in sp for k in SPEC_KEYS):
            continue
        fid = sp["feature_id"]
        if not isinstance(fid, str) or fid not in text:
            fixes.append(f"FIX: {tag} feature_id {fid!r} is not an id written in the input. Copy it exactly.")
        if sp["priority"] not in PRIORITIES or not isinstance(sp["priority"], str):
            fixes.append(f"FIX: {tag} priority must be one of P1, P2, P3.")
        if not isinstance(sp["test_type"], str) or sp["test_type"] not in TYPES:
            fixes.append(f"FIX: {tag} test_type must be one of {', '.join(TYPES)}.")
        if not isinstance(sp["qa_team"], str) or sp["qa_team"] not in TEAMS:
            fixes.append(f"FIX: {tag} qa_team must be one of {', '.join(TEAMS)}.")
        if not _is_int(sp["test_passes"]) or int(sp["test_passes"]) < 1:
            fixes.append(f"FIX: {tag} test_passes must be a whole number of 1 or more.")
            ok_nums = False
            continue
        tp = int(sp["test_passes"])
        total += tp
        if sp["priority"] == "P1":
            p1 += 1
            if tp % 2 != 0:
                fixes.append(f"FIX: {tag} is P1, so test_passes must be platform count x 2 (an even number).")
    if ok_nums:
        if not _is_int(obj["total_test_passes"]):
            fixes.append("FIX: 'total_test_passes' must be a whole number.")
        elif int(obj["total_test_passes"]) != total:
            fixes.append(f"FIX: 'total_test_passes' must be the sum of all test_passes, which is {total}.")
        if not _is_int(obj["p1_count"]):
            fixes.append("FIX: 'p1_count' must be a whole number.")
        elif int(obj["p1_count"]) != p1:
            fixes.append(f"FIX: 'p1_count' must be the number of P1 specs, which is {p1}.")
    return fixes


def _compare(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or not math.isfinite(got) \
                or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} should be {exp}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _compare(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} has the wrong set of keys.")
            return
        for k in exp:
            _compare(exp[k], got[k], f"{path}.{k}", errs)
    elif exp is None:
        if got is not None:
            errs.append(f"FAIL: {path} should be null.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    obj, err = _parse(output)
    if err:
        return errors
    _compare(expected, obj, "answer", errors)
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
