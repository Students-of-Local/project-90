#!/usr/bin/env python3
"""Two-layer checker for the s0946 animal care record skill."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

TOP_KEYS = [
    "animal_name", "species", "record_date", "weight_change_kg", "weight_status",
    "intake_percent", "intake_status", "observations", "next_step",
]
W_STATUS = ("gain", "loss", "stable")
I_STATUS = ("full", "reduced", "poor")
R_TYPE = ("health", "diet", "behavior")
FLAGS = ("routine", "follow_up")
NEXT = ("escalate", "routine")
TOL = 0.004


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except ValueError as exc:
        return None, str(exc)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Write one JSON object."]
    obj, err = _parse(output)
    if err is not None or not isinstance(obj, dict):
        return ["FIX: Output must be exactly one JSON object with no extra text."]
    missing = [k for k in TOP_KEYS if k not in obj]
    extra = [k for k in obj if k not in TOP_KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing))
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra))
    if missing:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in ("animal_name", "species"):
        v = obj[k]
        if not isinstance(v, str) or not v:
            fixes.append(f"FIX: {k} must be a non-empty string copied from the log.")
        elif v not in text:
            fixes.append(f"FIX: {k} must be copied exactly as written in the log.")
    d = obj["record_date"]
    if not isinstance(d, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", d):
        fixes.append("FIX: record_date must be a string like 2026-03-14.")
    else:
        try:
            date.fromisoformat(d)
        except ValueError:
            fixes.append("FIX: record_date is not a real calendar date.")
        if d not in text:
            fixes.append("FIX: record_date must be the date written in the log.")
    if not _is_num(obj["weight_change_kg"]):
        fixes.append("FIX: weight_change_kg must be a number (not a string).")
    if obj["weight_status"] not in W_STATUS or not isinstance(obj["weight_status"], str):
        fixes.append("FIX: weight_status must be gain, loss or stable.")
    if not _is_int(obj["intake_percent"]):
        fixes.append("FIX: intake_percent must be a whole number (not a string).")
    if not isinstance(obj["intake_status"], str) or obj["intake_status"] not in I_STATUS:
        fixes.append("FIX: intake_status must be full, reduced or poor.")
    if not isinstance(obj["next_step"], str) or obj["next_step"] not in NEXT:
        fixes.append("FIX: next_step must be escalate or routine.")
    obs = obj["observations"]
    any_follow = False
    if not isinstance(obs, list) or not obs:
        fixes.append("FIX: observations must be a non-empty list, one object per note line.")
    else:
        for i, o in enumerate(obs):
            if not isinstance(o, dict) or sorted(o.keys()) != ["flag", "record_type"]:
                fixes.append(f"FIX: observations[{i}] must have exactly record_type and flag.")
                continue
            if not isinstance(o["record_type"], str) or o["record_type"] not in R_TYPE:
                fixes.append(f"FIX: observations[{i}].record_type must be health, diet or behavior.")
            if not isinstance(o["flag"], str) or o["flag"] not in FLAGS:
                fixes.append(f"FIX: observations[{i}].flag must be routine or follow_up.")
            elif o["flag"] == "follow_up":
                any_follow = True
    if fixes:
        return fixes
    pct = obj["intake_percent"]
    want_i = "full" if pct >= 90 else ("reduced" if pct >= 50 else "poor")
    if obj["intake_status"] != want_i:
        fixes.append(f"FIX: intake_status must be {want_i} for intake_percent {pct} (90+ full, 50-89 reduced, below 50 poor).")
    ch = obj["weight_change_kg"]
    if obj["weight_status"] == "loss" and ch >= 0:
        fixes.append("FIX: weight_status loss needs a negative weight_change_kg.")
    if obj["weight_status"] == "gain" and ch <= 0:
        fixes.append("FIX: weight_status gain needs a positive weight_change_kg.")
    want_n = "escalate" if (any_follow or obj["weight_status"] == "loss" or obj["intake_status"] == "poor") else "routine"
    if obj["next_step"] != want_n:
        fixes.append(f"FIX: next_step must be {want_n} (escalate if any follow_up flag, weight loss, or poor intake).")
    return fixes


def _cmp(path: str, exp: Any, got: Any, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict) or sorted(exp.keys()) != sorted(got.keys()):
            errs.append(f"FAIL: {path} keys differ from expected.")
            return
        for k in exp:
            _cmp(f"{path}.{k}", exp[k], got[k], errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} list length differs from expected.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(f"{path}[{i}]", e, g, errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, float):
        if not _is_num(got) or abs(float(got) - exp) > TOL:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    _cmp("$", expected, obj, errors)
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
