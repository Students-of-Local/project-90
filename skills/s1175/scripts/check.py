#!/usr/bin/env python3
"""Two-layer checker for s1175 (space availability and assignment)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("assigned", "not_available")


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    if text.startswith("```"):
        return None, ["FIX: Do not wrap the output in ``` fences; print only the JSON object."]
    try:
        return json.loads(text), []
    except Exception:
        return None, ["FIX: Output is not valid JSON. Print exactly one JSON object and no other text."]


def _shape(data: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object with keys requests and spaces."]
    if set(data.keys()) != {"requests", "spaces"}:
        return ["FIX: Top-level keys must be exactly requests and spaces."]
    reqs, spcs = data["requests"], data["spaces"]
    if not isinstance(reqs, list) or not isinstance(spcs, list):
        return ["FIX: requests and spaces must both be arrays."]
    for n, r in enumerate(reqs, 1):
        if not isinstance(r, dict) or set(r.keys()) != {"customer", "open_matching", "decision", "spaces_assigned"}:
            fixes.append(f"FIX: requests item {n} must have exactly customer, open_matching, decision, spaces_assigned.")
            continue
        if not isinstance(r["customer"], str):
            fixes.append(f"FIX: requests item {n}: customer must be a string.")
        if not _is_int(r["open_matching"]) or r["open_matching"] < 0:
            fixes.append(f"FIX: requests item {n}: open_matching must be a whole number 0 or more.")
        if r["decision"] not in DECISIONS:
            fixes.append(f"FIX: requests item {n}: decision must be assigned or not_available.")
        if not _is_int(r["spaces_assigned"]) or r["spaces_assigned"] < 0:
            fixes.append(f"FIX: requests item {n}: spaces_assigned must be a whole number 0 or more.")
    for n, s in enumerate(spcs, 1):
        if not isinstance(s, dict) or set(s.keys()) != {"space_id", "assigned_request"}:
            fixes.append(f"FIX: spaces item {n} must have exactly space_id and assigned_request.")
            continue
        if not isinstance(s["space_id"], str):
            fixes.append(f"FIX: spaces item {n}: space_id must be a string.")
        if not _is_int(s["assigned_request"]) or s["assigned_request"] < 0:
            fixes.append(f"FIX: spaces item {n}: assigned_request must be a whole number 0 or more.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, fixes = _parse(output)
    if fixes:
        return fixes
    fixes = _shape(data)
    if fixes:
        return fixes
    reqs, spcs = data["requests"], data["spaces"]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for n, r in enumerate(reqs, 1):
        if r["customer"] not in text:
            fixes.append(f"FIX: requests item {n}: customer '{r['customer']}' is not written that way in the input; copy it exactly.")
        count = sum(1 for s in spcs if int(s["assigned_request"]) == n)
        if count != int(r["spaces_assigned"]):
            fixes.append(f"FIX: request {n} says spaces_assigned {r['spaces_assigned']} but {count} chart rows have assigned_request {n}.")
        if (r["decision"] == "assigned") != (int(r["spaces_assigned"]) > 0):
            fixes.append(f"FIX: request {n}: decision assigned needs spaces_assigned above 0; not_available needs 0.")
        if int(r["spaces_assigned"]) > int(r["open_matching"]):
            fixes.append(f"FIX: request {n}: spaces_assigned cannot exceed open_matching.")
    for n, s in enumerate(spcs, 1):
        if s["space_id"] not in text:
            fixes.append(f"FIX: spaces item {n}: space_id '{s['space_id']}' is not in the input; copy it exactly.")
        if int(s["assigned_request"]) > len(reqs):
            fixes.append(f"FIX: spaces item {n}: assigned_request is larger than the number of requests.")
    return fixes


def _eq(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append(f"FAIL: {path} keys differ.")
            return
        for k in exp:
            _eq(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} array length or type differs.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _eq(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, (int, float)):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            errs.append(f"FAIL: {path} should be a number.")
        elif isinstance(exp, int) and not _is_int(got):
            errs.append(f"FAIL: {path} should be a whole number.")
        elif abs(float(got) - float(exp)) > 1e-9:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data = json.loads(output.strip())
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            return ["FAIL: expected answer is not JSON."]
    errs: list[str] = []
    _eq(expected, data, "answer", errs)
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
