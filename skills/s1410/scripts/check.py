#!/usr/bin/env python3
"""Two-layer checker for s1410 (work order -> sequence and specifications JSON)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOL = 1e-6
TOP_KEYS = ["work_order_no", "lot_id", "operations", "total_process_minutes"]
OP_KEYS = ["name", "run_order", "total_minutes", "temp_low_c", "temp_high_c"]


def _is_num(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        return math.isfinite(v)
    return False


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float) and math.isfinite(v):
        return v == int(v)
    return False


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty. Reply with the JSON object."]
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        inner = text[3:-3]
        nl = inner.find("\n")
        if inner[:nl].strip().lower() in ("json", ""):
            inner = inner[nl + 1:]
        text = inner.strip()
    try:
        return json.loads(text), []
    except Exception:
        return None, ["FIX: Output is not a single valid JSON object. Reply with only the JSON, no extra text."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if obj is None:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."]
    src = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if set(obj.keys()) != set(TOP_KEYS):
        fixes.append("FIX: Top-level keys must be exactly: " + ", ".join(TOP_KEYS) + ".")
        return fixes
    for k in ("work_order_no", "lot_id"):
        v = obj[k]
        if not isinstance(v, str):
            fixes.append(f"FIX: {k} must be a string.")
        elif v not in src:
            fixes.append(f"FIX: {k} '{v}' is not written that way in the input. Copy it exactly.")
    if not _is_int(obj["total_process_minutes"]):
        fixes.append("FIX: total_process_minutes must be a whole number.")
    ops = obj["operations"]
    if not isinstance(ops, list) or not ops:
        fixes.append("FIX: operations must be a non-empty list.")
        return fixes
    orders = []
    total = 0
    ok_total = True
    for i, o in enumerate(ops):
        tag = f"operations[{i}]"
        if not isinstance(o, dict) or set(o.keys()) != set(OP_KEYS):
            fixes.append(f"FIX: {tag} must have exactly the keys: " + ", ".join(OP_KEYS) + ".")
            ok_total = False
            continue
        if not isinstance(o["name"], str) or o["name"] not in src:
            fixes.append(f"FIX: {tag}.name must be an operation name copied exactly from the input.")
        if not _is_int(o["run_order"]) or o["run_order"] < 1:
            fixes.append(f"FIX: {tag}.run_order must be a whole number 1 or more.")
        else:
            orders.append(int(o["run_order"]))
        if not _is_int(o["total_minutes"]) or o["total_minutes"] < 0:
            fixes.append(f"FIX: {tag}.total_minutes must be a whole number 0 or more.")
            ok_total = False
        else:
            total += int(o["total_minutes"])
        lo, hi = o["temp_low_c"], o["temp_high_c"]
        if not _is_num(lo) or not _is_num(hi):
            fixes.append(f"FIX: {tag} temp_low_c and temp_high_c must be numbers.")
        elif lo > hi:
            fixes.append(f"FIX: {tag} temp_low_c (setpoint - tolerance) must not exceed temp_high_c (setpoint + tolerance).")
    if len(orders) == len(ops) and sorted(orders) != list(range(1, len(ops) + 1)):
        fixes.append("FIX: run_order must use each number 1..N exactly once.")
    if ok_total and _is_int(obj["total_process_minutes"]) and int(obj["total_process_minutes"]) != total:
        fixes.append(f"FIX: total_process_minutes must equal the sum of total_minutes ({total}).")
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp.keys()) != set(act.keys()):
            errs.append(f"FAIL: {path} keys differ from expected.")
            return
        for k in exp:
            _cmp(exp[k], act[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errs.append(f"FAIL: {path} wrong.")
    elif isinstance(exp, int):
        if not _is_int(act) or int(act) != exp:
            errs.append(f"FAIL: {path} wrong (expected {exp}).")
    elif isinstance(exp, float):
        if not _is_num(act) or abs(act - exp) > TOL:
            errs.append(f"FAIL: {path} wrong (expected {exp}).")
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append(f"FAIL: {path} wrong (expected '{exp}').")
    else:
        if act != exp:
            errs.append(f"FAIL: {path} wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    obj, _ = _parse(output)
    if obj is None:
        return errors or ["FAIL: unparseable output."]
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    _cmp(exp, obj, "answer", errors)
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
