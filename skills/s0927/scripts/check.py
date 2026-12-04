#!/usr/bin/env python3
"""Two-layer checker for the s0927 requisition skill."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

KINDS = ("supply", "equipment")
ACTIONS = ("order", "skip")
APPROVALS = ("manager", "none")
TOP_KEYS = {"building", "lines", "order_lines", "total_cost"}
LINE_KEYS = {"item", "kind", "action", "cases", "line_cost", "approval"}
TOL = 0.005


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v.is_integer()


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty."
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\s*\n?", "", s)
        s = re.sub(r"\n?```\s*$", "", s)
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not a single valid JSON object. Print only the JSON, nothing before or after it."


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _numbers(text: str) -> list[float]:
    t = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    out = []
    for m in re.findall(r"\d+(?:\.\d+)?", t):
        try:
            out.append(float(m))
        except ValueError:
            pass
    return out


def _runtime(case_input: Any, output: str):
    data, err = _parse(output)
    if err:
        return [err], None
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: The answer must be a JSON object."], None
    if set(data.keys()) != TOP_KEYS:
        return ["FIX: Top-level keys must be exactly building, lines, order_lines, total_cost."], None
    text = _input_text(case_input)
    nums = _numbers(text)
    if not isinstance(data["building"], str) or data["building"] not in text:
        fixes.append("FIX: building must be the building name copied exactly from the input.")
    lines = data["lines"]
    if not isinstance(lines, list):
        return fixes + ["FIX: lines must be a list."], None
    sum_cost = 0.0
    n_order = 0
    for i, ln in enumerate(lines, 1):
        tag = f"line {i}"
        if not isinstance(ln, dict) or set(ln.keys()) != LINE_KEYS:
            fixes.append(f"FIX: {tag} must have exactly the keys item, kind, action, cases, line_cost, approval.")
            continue
        if not isinstance(ln["item"], str) or ln["item"] not in text:
            fixes.append(f"FIX: {tag} item must be copied exactly from the input.")
        if ln["kind"] not in KINDS:
            fixes.append(f"FIX: {tag} kind must be supply or equipment.")
        if ln["action"] not in ACTIONS:
            fixes.append(f"FIX: {tag} action must be order or skip.")
        if ln["approval"] not in APPROVALS:
            fixes.append(f"FIX: {tag} approval must be manager or none.")
        if not _is_int(ln["cases"]) or ln["cases"] < 0:
            fixes.append(f"FIX: {tag} cases must be a whole number 0 or more.")
            continue
        if not _is_num(ln["line_cost"]) or ln["line_cost"] < 0:
            fixes.append(f"FIX: {tag} line_cost must be a number 0 or more.")
            continue
        if ln["action"] == "skip":
            if ln["cases"] != 0 or abs(ln["line_cost"]) > TOL or ln["approval"] != "none":
                fixes.append(f"FIX: {tag} is skip, so cases must be 0, line_cost 0 and approval none.")
        elif ln["action"] == "order":
            n_order += 1
            if ln["cases"] < 1:
                fixes.append(f"FIX: {tag} is order, so cases must be at least 1.")
            else:
                price = ln["line_cost"] / ln["cases"]
                if not any(abs(price - x) < TOL for x in nums):
                    fixes.append(f"FIX: {tag} line_cost divided by cases is not a case price found in the input; recompute cases times case price.")
        sum_cost += float(ln["line_cost"])
    if not _is_int(data["order_lines"]) or data["order_lines"] != n_order:
        fixes.append(f"FIX: order_lines must equal the number of lines with action order ({n_order}).")
    if not _is_num(data["total_cost"]) or abs(data["total_cost"] - sum_cost) > 0.006:
        fixes.append(f"FIX: total_cost must equal the sum of all line_cost values ({sum_cost:.2f}).")
    return fixes, data


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes, _ = _runtime(case_input, output)
    return fixes


def _same_num(a: Any, b: Any) -> bool:
    return _is_num(a) and _is_num(b) and abs(a - b) < TOL


def _same_int(a: Any, b: Any) -> bool:
    return _is_int(a) and _is_int(b) and int(a) == int(b)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    fixes, data = _runtime(case["input"], output)
    errors = list(fixes)
    if data is None:
        return errors
    exp = case["expected"]
    if isinstance(exp, str):
        exp = json.loads(exp)
    if set(data.keys()) != set(exp.keys()):
        errors.append("FAIL: top-level keys differ from expected.")
        return errors
    if not isinstance(data["building"], str) or data["building"] != exp["building"]:
        errors.append("FAIL: building differs from expected.")
    if not _same_int(data["order_lines"], exp["order_lines"]):
        errors.append("FAIL: order_lines differs from expected.")
    if not _same_num(data["total_cost"], exp["total_cost"]):
        errors.append("FAIL: total_cost differs from expected.")
    got_lines = data["lines"]
    exp_lines = exp["lines"]
    if not isinstance(got_lines, list) or len(got_lines) != len(exp_lines):
        errors.append("FAIL: number of lines differs from expected.")
        return errors
    for i, (g, e) in enumerate(zip(got_lines, exp_lines), 1):
        if not isinstance(g, dict) or set(g.keys()) != set(e.keys()):
            errors.append(f"FAIL: line {i} keys differ from expected.")
            continue
        for key in ("item", "kind", "action", "approval"):
            if not isinstance(g[key], str) or g[key] != e[key]:
                errors.append(f"FAIL: line {i} {key} differs from expected.")
        if not _same_int(g["cases"], e["cases"]):
            errors.append(f"FAIL: line {i} cases differs from expected.")
        if not _same_num(g["line_cost"], e["line_cost"]):
            errors.append(f"FAIL: line {i} line_cost differs from expected.")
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
