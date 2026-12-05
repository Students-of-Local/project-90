#!/usr/bin/env python3
"""Two-layer checker for s1074 (inventory transfer form with monitored balances).

Layer 1 (runtime): sees only the input text and the answer; checks shape, enums and
internal consistency. Layer 2 (grade): runtime plus exact comparison to case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ["form_batch", "movements", "total_posted_value", "held_count"]
LINE_KEYS = ["move_ref", "item_code", "from_location", "to_location", "status", "qty_posted",
             "source_balance_after", "dest_balance_after", "transfer_value", "debit_account",
             "credit_account", "entry_type", "low_stock_alert"]
TEXT_KEYS = ["move_ref", "item_code", "from_location", "to_location"]
INT_KEYS = ["qty_posted", "source_balance_after", "dest_balance_after"]
STATUS = ("posted", "held_short_stock")
ACCOUNTS = ("raw_materials", "work_in_process", "finished_goods", "none")
ENTRY = ("journal_entry", "location_change_only", "held_no_entry")
YESNO = ("yes", "no")
TOL = 0.001


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    try:
        data = json.loads(output)
    except ValueError:
        return ["FIX: Output must be exactly one JSON object: no ``` fences, no extra words before or after."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    fixes: list[str] = []
    if set(data.keys()) != set(TOP_KEYS):
        fixes.append("FIX: Top-level keys must be exactly: " + ", ".join(TOP_KEYS) + ".")
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(data["form_batch"], str):
        fixes.append("FIX: form_batch must be a string.")
    elif data["form_batch"] not in text:
        fixes.append("FIX: form_batch must be copied exactly from the sheet.")
    lines = data["movements"]
    if not isinstance(lines, list) or not lines:
        fixes.append("FIX: movements must be a non-empty list with one line per movement.")
        return fixes
    total = 0.0
    held = 0
    ok_total = True
    for i, ln in enumerate(lines):
        tag = "movements[" + str(i + 1) + "]"
        if not isinstance(ln, dict) or set(ln.keys()) != set(LINE_KEYS):
            fixes.append("FIX: " + tag + " must have exactly these keys: " + ", ".join(LINE_KEYS) + ".")
            ok_total = False
            continue
        bad = False
        for k in TEXT_KEYS:
            if not isinstance(ln[k], str):
                fixes.append("FIX: " + tag + "." + k + " must be a string.")
                bad = True
            elif ln[k] not in text:
                fixes.append("FIX: " + tag + "." + k + " must be copied exactly from the sheet.")
        for k in INT_KEYS:
            if not _is_int(ln[k]) or ln[k] < 0:
                fixes.append("FIX: " + tag + "." + k + " must be a whole number, 0 or more.")
                bad = True
        if not _is_num(ln["transfer_value"]) or ln["transfer_value"] < 0:
            fixes.append("FIX: " + tag + ".transfer_value must be a number, 0 or more.")
            bad = True
        for k, allowed in (("status", STATUS), ("debit_account", ACCOUNTS), ("credit_account", ACCOUNTS),
                           ("entry_type", ENTRY), ("low_stock_alert", YESNO)):
            if ln[k] not in allowed:
                fixes.append("FIX: " + tag + "." + k + " must be one of: " + ", ".join(allowed) + ".")
                bad = True
        if bad:
            ok_total = False
            continue
        total += float(ln["transfer_value"])
        if ln["status"] == "held_short_stock":
            held += 1
            if (ln["qty_posted"] != 0 or abs(ln["transfer_value"]) > TOL or ln["debit_account"] != "none"
                    or ln["credit_account"] != "none" or ln["entry_type"] != "held_no_entry"
                    or ln["low_stock_alert"] != "no"):
                fixes.append("FIX: " + tag + " is held: qty_posted 0, transfer_value 0.0, accounts none, entry_type held_no_entry, low_stock_alert no.")
        else:
            if ln["qty_posted"] <= 0:
                fixes.append("FIX: " + tag + " is posted: qty_posted must be the moved quantity.")
            if ln["debit_account"] == "none" or ln["credit_account"] == "none":
                fixes.append("FIX: " + tag + " is posted: accounts must be the location account classes, not none.")
            elif ln["debit_account"] == ln["credit_account"] and ln["entry_type"] != "location_change_only":
                fixes.append("FIX: " + tag + " same debit and credit account means entry_type location_change_only.")
            elif ln["debit_account"] != ln["credit_account"] and ln["entry_type"] != "journal_entry":
                fixes.append("FIX: " + tag + " different debit and credit accounts means entry_type journal_entry.")
    if ok_total:
        if not _is_num(data["total_posted_value"]) or abs(data["total_posted_value"] - total) > 0.005:
            fixes.append("FIX: total_posted_value must equal the sum of all transfer_value fields.")
        if not _is_int(data["held_count"]) or int(data["held_count"]) != held:
            fixes.append("FIX: held_count must equal the number of held_short_stock lines.")
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append("FAIL: " + path + " should be an object.")
            return
        if set(exp.keys()) != set(act.keys()):
            errs.append("FAIL: " + path + " has wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], act[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append("FAIL: " + path + " should be a list of " + str(len(exp)) + " items.")
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, path + "[" + str(i) + "]", errs)
    elif isinstance(exp, bool):
        if act is not exp:
            errs.append("FAIL: " + path + " wrong.")
    elif isinstance(exp, int):
        if not _is_int(act) or int(act) != exp:
            errs.append("FAIL: " + path + " wrong value.")
    elif isinstance(exp, float):
        if not _is_num(act) or abs(float(act) - exp) > TOL:
            errs.append("FAIL: " + path + " wrong value.")
    else:
        if not isinstance(act, str) or act != exp:
            errs.append("FAIL: " + path + " wrong text.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    actual = json.loads(output)
    errs: list[str] = []
    _cmp(expected, actual, "$", errs)
    return errors + errs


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
