#!/usr/bin/env python3
"""Two-layer checker for s1037 (merge, sort and compile record lists).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime plus comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

STATUSES = ("kept", "replaced", "updated", "added", "skipped")
KEEP = ("kept", "updated", "added")
TOP = ("rows", "record_count", "total_amount")
ROW = ("record_id", "status", "position", "final_amount")
TOL = 0.0005


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _parse(output: str):
    s = output.strip()
    if s.startswith("```") and s.endswith("```") and len(s) > 6:
        lines = s.split("\n")
        if len(lines) >= 3:
            s = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(s), None
    except ValueError as exc:
        return None, str(exc)


def _structure(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object with keys rows, record_count, total_amount."]
    for k in TOP:
        if k not in obj:
            fixes.append(f"FIX: Missing key `{k}`.")
    for k in obj:
        if k not in TOP:
            fixes.append(f"FIX: Remove unknown key `{k}`.")
    if fixes:
        return fixes
    if not isinstance(obj["rows"], list):
        return ["FIX: `rows` must be a list."]
    if not _is_int(obj["record_count"]) or obj["record_count"] < 0:
        fixes.append("FIX: `record_count` must be a whole number, 0 or more.")
    if not _is_num(obj["total_amount"]) or obj["total_amount"] < 0:
        fixes.append("FIX: `total_amount` must be a plain number, 0 or more.")
    for n, row in enumerate(obj["rows"], 1):
        if not isinstance(row, dict):
            fixes.append(f"FIX: Row {n} must be an object.")
            continue
        for k in ROW:
            if k not in row:
                fixes.append(f"FIX: Row {n} is missing `{k}`.")
        for k in row:
            if k not in ROW:
                fixes.append(f"FIX: Row {n} has unknown key `{k}`.")
        if any(k not in row for k in ROW):
            continue
        if not isinstance(row["record_id"], str):
            fixes.append(f"FIX: Row {n} record_id must be a string.")
        if not isinstance(row["status"], str) or row["status"] not in STATUSES:
            fixes.append(f"FIX: Row {n} status must be one of {', '.join(STATUSES)}.")
        if not _is_int(row["position"]) or row["position"] < 0:
            fixes.append(f"FIX: Row {n} position must be a whole number, 0 or more.")
        if not _is_num(row["final_amount"]) or row["final_amount"] < 0:
            fixes.append(f"FIX: Row {n} final_amount must be a plain number, 0 or more.")
    return fixes


def _consistency(case_input: Any, obj: dict) -> list[str]:
    fixes: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    rows = obj["rows"]
    if not rows:
        fixes.append("FIX: `rows` is empty; write one row for every record line.")
    positions = []
    total = 0.0
    for n, row in enumerate(rows, 1):
        if row["record_id"] not in text:
            fixes.append(f"FIX: Row {n} record_id `{row['record_id']}` is not in the input; copy it exactly.")
        if row["status"] in KEEP:
            if int(row["position"]) < 1:
                fixes.append(f"FIX: Row {n} is `{row['status']}` so its position must be 1 or more.")
            positions.append(int(row["position"]))
            total += row["final_amount"]
        else:
            if int(row["position"]) != 0:
                fixes.append(f"FIX: Row {n} is `{row['status']}` so its position must be 0.")
            if abs(row["final_amount"]) > 1e-9:
                fixes.append(f"FIX: Row {n} is `{row['status']}` so its final_amount must be 0.")
    if sorted(positions) != list(range(1, len(positions) + 1)):
        fixes.append("FIX: Positions of kept, updated and added rows must be 1, 2, 3, ... with no gaps or repeats.")
    if int(obj["record_count"]) != len(positions):
        fixes.append(f"FIX: record_count must be {len(positions)} (rows that are kept, updated or added).")
    if abs(obj["total_amount"] - total) > 0.005:
        fixes.append(f"FIX: total_amount must equal the sum of final_amount, which is {round(total, 2)}.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err is not None:
        return ["FIX: Output must be only one valid JSON object (no fences, no extra text): " + err]
    fixes = _structure(obj)
    if fixes:
        return fixes
    return _consistency(case_input, obj)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    out: list[str] = []
    if len(obj["rows"]) != len(exp["rows"]):
        return [f"FAIL: expected {len(exp['rows'])} rows, got {len(obj['rows'])}."]
    for n, (got, want) in enumerate(zip(obj["rows"], exp["rows"]), 1):
        if got["record_id"] != want["record_id"]:
            out.append(f"FAIL: row {n} record_id differs.")
        if got["status"] != want["status"]:
            out.append(f"FAIL: row {n} status differs.")
        if int(got["position"]) != int(want["position"]):
            out.append(f"FAIL: row {n} position differs.")
        if abs(float(got["final_amount"]) - float(want["final_amount"])) > TOL:
            out.append(f"FAIL: row {n} final_amount differs.")
    if int(obj["record_count"]) != int(exp["record_count"]):
        out.append("FAIL: record_count differs.")
    if abs(float(obj["total_amount"]) - float(exp["total_amount"])) > TOL:
        out.append("FAIL: total_amount differs.")
    return out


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
