#!/usr/bin/env python3
"""Two-layer checker for s0772 (patient profile and medication list).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runs layer 1 plus an exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path
from typing import Any

ACTIONS = ("establish_new_profile", "maintain_existing_profile")
STATUSES = ("continue", "strength_changed", "removed")
RESULTS = ("add_to_profile", "update_strength", "no_change", "remove_from_profile", "allergy_hold", "pharmacist_review")
KEYS = ("patient_name", "patient_id", "profile_action", "profile_updated", "profile_review", "order_results", "active_medication_count")


def _n(s: Any) -> str:
    return " ".join(str(s).lower().split())


def _parse(output: str):
    text = output.strip()
    fence = "`" * 3
    if len(text) > 6 and text.startswith(fence) and text.endswith(fence):
        text = text[3:-3].strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    return json.loads(text)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _valid_date(s: Any) -> bool:
    if not isinstance(s, str) or len(s) != 10 or s[4] != "-" or s[7] != "-":
        return False
    digits = s[:4] + s[5:7] + s[8:]
    if not all(c in "0123456789" for c in digits):
        return False
    try:
        datetime.date(int(s[:4]), int(s[5:7]), int(s[8:]))
    except ValueError:
        return False
    return True


def _list_fixes(obj: dict, key: str, second: str, allowed: tuple) -> list[str]:
    fx: list[str] = []
    val = obj[key]
    if not isinstance(val, list):
        return ["FIX: " + key + " must be a JSON array."]
    for i, it in enumerate(val):
        tag = key + "[" + str(i) + "]"
        if not isinstance(it, dict) or set(it.keys()) != {"drug", second}:
            fx.append("FIX: " + tag + " must be an object with exactly the keys drug and " + second + ".")
            continue
        if not isinstance(it["drug"], str) or not it["drug"].strip():
            fx.append("FIX: " + tag + ".drug must be a non-empty string copied from the input.")
        if not isinstance(it[second], str) or it[second] not in allowed:
            fx.append("FIX: " + tag + "." + second + " must be one of: " + ", ".join(allowed) + ".")
    return fx


def _structure(obj: Any) -> list[str]:
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    fx: list[str] = []
    for k in KEYS:
        if k not in obj:
            fx.append("FIX: Missing key " + k + ".")
    for k in obj:
        if k not in KEYS:
            fx.append("FIX: Unknown key " + str(k) + "; remove it.")
    if fx:
        return fx
    for k in ("patient_name", "patient_id"):
        if not isinstance(obj[k], str) or not obj[k].strip():
            fx.append("FIX: " + k + " must be a non-empty string copied from the input.")
    if not isinstance(obj["profile_action"], str) or obj["profile_action"] not in ACTIONS:
        fx.append("FIX: profile_action must be establish_new_profile or maintain_existing_profile.")
    if not _valid_date(obj["profile_updated"]):
        fx.append("FIX: profile_updated must be a real date written YYYY-MM-DD.")
    if not _is_int(obj["active_medication_count"]) or obj["active_medication_count"] < 0:
        fx.append("FIX: active_medication_count must be a whole number (not a string), 0 or more.")
    fx += _list_fixes(obj, "profile_review", "status", STATUSES)
    fx += _list_fixes(obj, "order_results", "result", RESULTS)
    return fx


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        obj = _parse(output)
    except ValueError:
        return ["FIX: Output must be exactly one JSON object with no text before or after it."]
    fx = _structure(obj)
    if fx:
        return fx
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in ("patient_name", "patient_id", "profile_updated"):
        if obj[k] not in text:
            fx.append("FIX: " + k + " value '" + obj[k] + "' does not appear in the input; copy it exactly.")
    for sec in ("profile_review", "order_results"):
        for it in obj[sec]:
            if it["drug"] not in text:
                fx.append("FIX: drug '" + it["drug"] + "' in " + sec + " does not appear in the input; copy it exactly.")
    if fx:
        return fx
    results = obj["order_results"]
    by_drug: dict[str, list[str]] = {}
    for it in results:
        by_drug.setdefault(_n(it["drug"]), []).append(it["result"])
    for it in obj["profile_review"]:
        mine = by_drug.get(_n(it["drug"]), [])
        st = it["status"]
        if st == "removed" and "remove_from_profile" not in mine:
            fx.append("FIX: " + it["drug"] + " is removed but no order for it has result remove_from_profile.")
        if st == "strength_changed" and ("update_strength" not in mine or "remove_from_profile" in mine):
            fx.append("FIX: " + it["drug"] + " is strength_changed but no order for it has result update_strength.")
        if st == "continue" and ("update_strength" in mine or "remove_from_profile" in mine):
            fx.append("FIX: " + it["drug"] + " has an update or remove order, so its status cannot be continue.")
    kept = sum(1 for it in obj["profile_review"] if it["status"] != "removed")
    added = sum(1 for it in results if it["result"] == "add_to_profile")
    if obj["active_medication_count"] != kept + added:
        fx.append("FIX: active_medication_count must be " + str(kept) + " kept + " + str(added) + " added = " + str(kept + added) + ".")
    if obj["profile_action"] == "establish_new_profile" and obj["profile_review"]:
        fx.append("FIX: a new profile has no current medication list, so profile_review must be [].")
    return fx


def _same(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool) or isinstance(got, bool):
        if not (isinstance(exp, bool) and isinstance(got, bool) and exp == got):
            errs.append("FAIL: " + path + " differs from the expected value.")
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: " + path + " has the wrong keys or type.")
            return
        for k in exp:
            _same(exp[k], got[k], path + "." + str(k), errs)
        return
    if isinstance(exp, list):
        if not isinstance(got, list) or len(exp) != len(got):
            errs.append("FAIL: " + path + " has the wrong length or type.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _same(e, g, path + "[" + str(i) + "]", errs)
        return
    if isinstance(exp, (int, float)):
        if not isinstance(got, (int, float)) or abs(exp - got) > 1e-9:
            errs.append("FAIL: " + path + " differs from the expected number.")
        return
    if not isinstance(got, str) or got != exp:
        errs.append("FAIL: " + path + " differs from the expected text.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    try:
        got = _parse(output) if isinstance(output, str) and output.strip() else None
    except ValueError:
        got = None
    if got is None:
        return errors or ["FAIL: output is not valid JSON."]
    _same(expected, got, "output", errors)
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
