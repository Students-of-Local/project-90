#!/usr/bin/env python3
"""Two-layer checker for s1037 (sort, compile, update, merge records)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

TOP = ["master_rows", "merge_rows", "included_count", "included_total"]
ROW = ["record_no", "name", "change", "final_amount", "included", "rank"]
CHANGES = {
    "master_rows": {"updated", "unchanged"},
    "merge_rows": {"added", "duplicate_skipped"},
}
INT_KEYS = {"rank", "included_count"}
TOL = 0.001


def _isnum(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _isint(x: Any) -> bool:
    return _isnum(x) and float(x) == int(x)


def _parse(output: Any) -> Any:
    if not isinstance(output, str):
        return None
    try:
        return json.loads(output.strip())
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Reply must be exactly one JSON object: no ``` fences and no extra words."]
    if set(data.keys()) != set(TOP):
        return ["FIX: Top-level keys must be exactly master_rows, merge_rows, included_count, included_total."]
    fixes: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    inc_ranks: list[int] = []
    inc_total = 0.0
    structure_ok = True
    for part in ("master_rows", "merge_rows"):
        rows = data[part]
        if not isinstance(rows, list):
            fixes.append(f"FIX: {part} must be a list.")
            structure_ok = False
            continue
        for i, row in enumerate(rows):
            tag = f"{part}[{i}]"
            if not isinstance(row, dict) or set(row.keys()) != set(ROW):
                fixes.append(f"FIX: {tag} must have exactly the keys {', '.join(ROW)}.")
                structure_ok = False
                continue
            for k in ("record_no", "name"):
                v = row[k]
                if not isinstance(v, str):
                    fixes.append(f"FIX: {tag}.{k} must be a string.")
                    structure_ok = False
                elif v not in text:
                    fixes.append(f"FIX: {tag}.{k} '{v}' is not in the input. Copy it exactly.")
            if row["change"] not in CHANGES[part]:
                fixes.append(f"FIX: {tag}.change must be one of {sorted(CHANGES[part])}.")
                structure_ok = False
            if row["included"] not in ("yes", "no"):
                fixes.append(f"FIX: {tag}.included must be \"yes\" or \"no\".")
                structure_ok = False
            if not _isnum(row["final_amount"]):
                fixes.append(f"FIX: {tag}.final_amount must be a plain number (no $ and no commas).")
                structure_ok = False
            if not _isint(row["rank"]) or row["rank"] < 0:
                fixes.append(f"FIX: {tag}.rank must be a whole number, 0 or more.")
                structure_ok = False
            if not structure_ok:
                continue
            if row["change"] == "duplicate_skipped" and row["included"] != "no":
                fixes.append(f"FIX: {tag} is a duplicate_skipped row, so included must be \"no\".")
            if row["included"] == "no" and int(row["rank"]) != 0:
                fixes.append(f"FIX: {tag} is not included, so rank must be 0.")
            if row["included"] == "yes":
                if int(row["rank"]) < 1:
                    fixes.append(f"FIX: {tag} is included, so rank must be 1 or more.")
                inc_ranks.append(int(row["rank"]))
                inc_total += float(row["final_amount"])
    if not _isint(data["included_count"]):
        fixes.append("FIX: included_count must be a whole number.")
        structure_ok = False
    if not _isnum(data["included_total"]):
        fixes.append("FIX: included_total must be a plain number.")
        structure_ok = False
    if structure_ok and not fixes:
        n = len(inc_ranks)
        if sorted(inc_ranks) != list(range(1, n + 1)):
            fixes.append("FIX: Ranks of included rows must be exactly 1..N with no repeats and no gaps.")
        if int(data["included_count"]) != n:
            fixes.append(f"FIX: included_count must equal the number of included rows ({n}).")
        if abs(float(data["included_total"]) - inc_total) > 0.011:
            fixes.append(f"FIX: included_total must equal the sum of final_amount of included rows ({round(inc_total, 2)}).")
    return fixes


def _cmp(path: str, key: str, exp: Any, act: Any, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp.keys()) != set(act.keys()):
            errs.append(f"FAIL: {path} has wrong keys.")
            return
        for k in exp:
            _cmp(f"{path}.{k}", k, exp[k], act[k], errs)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(f"{path}[{i}]", key, e, a, errs)
    elif isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errs.append(f"FAIL: {path} is wrong.")
    elif isinstance(exp, (int, float)):
        if not _isnum(act):
            errs.append(f"FAIL: {path} should be a number.")
        elif key in INT_KEYS:
            if not _isint(act) or int(act) != int(exp):
                errs.append(f"FAIL: {path} is wrong.")
        elif abs(float(act) - float(exp)) > TOL:
            errs.append(f"FAIL: {path} is wrong.")
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append(f"FAIL: {path} is wrong.")
    else:
        if act != exp:
            errs.append(f"FAIL: {path} is wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    data = _parse(output)
    if not isinstance(data, dict):
        return errors or ["FAIL: output is not a JSON object."]
    _cmp("$", "", case["expected"], data, errors)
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
