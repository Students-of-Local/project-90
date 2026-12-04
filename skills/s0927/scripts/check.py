#!/usr/bin/env python3
"""Two-layer checker for s0927 (custodial requisition JSON)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("order", "hold_for_approval", "no_order")
KINDS = ("supply", "equipment")
TOP_KEYS = {"site", "lines", "total_cost"}
LINE_KEYS = {"item", "kind", "decision", "packs_to_order", "line_cost"}
TOL = 0.001


def _parse(output: str):
    text = (output or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
        text = text.strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output must be a single valid JSON object with no extra text."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v.is_integer()


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _shape(obj: Any, case_input: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object with site, lines, total_cost."]
    if set(obj.keys()) != TOP_KEYS:
        fixes.append("FIX: Top-level keys must be exactly site, lines, total_cost.")
        return fixes
    if not isinstance(obj["site"], str):
        fixes.append("FIX: site must be a string.")
    if not _is_num(obj["total_cost"]):
        fixes.append("FIX: total_cost must be a number.")
    lines = obj["lines"]
    if not isinstance(lines, list) or not lines:
        fixes.append("FIX: lines must be a non-empty array with one entry per item row.")
        return fixes
    running = 0.0
    ok_costs = _is_num(obj["total_cost"])
    text_in = case_input if isinstance(case_input, str) else None
    if text_in is not None and isinstance(obj["site"], str) and obj["site"] not in text_in:
        fixes.append("FIX: site must be copied exactly from the sheet heading.")
    for i, ln in enumerate(lines):
        tag = f"lines[{i}]"
        if not isinstance(ln, dict) or set(ln.keys()) != LINE_KEYS:
            fixes.append(f"FIX: {tag} must have exactly item, kind, decision, packs_to_order, line_cost.")
            ok_costs = False
            continue
        if not isinstance(ln["item"], str):
            fixes.append(f"FIX: {tag}.item must be a string.")
        elif text_in is not None and ln["item"] not in text_in:
            fixes.append(f"FIX: {tag}.item '{ln['item']}' is not copied exactly from the sheet.")
        if ln["kind"] not in KINDS or not isinstance(ln["kind"], str):
            fixes.append(f"FIX: {tag}.kind must be supply or equipment.")
        if not isinstance(ln["decision"], str) or ln["decision"] not in DECISIONS:
            fixes.append(f"FIX: {tag}.decision must be order, hold_for_approval or no_order.")
        if not _is_int(ln["packs_to_order"]) or ln["packs_to_order"] < 0:
            fixes.append(f"FIX: {tag}.packs_to_order must be a whole number >= 0.")
            ok_costs = False
            continue
        if not _is_num(ln["line_cost"]) or ln["line_cost"] < 0:
            fixes.append(f"FIX: {tag}.line_cost must be a number >= 0.")
            ok_costs = False
            continue
        packs = int(ln["packs_to_order"])
        if ln["decision"] == "no_order" and (packs != 0 or abs(ln["line_cost"]) > TOL):
            fixes.append(f"FIX: {tag} is no_order so packs_to_order and line_cost must be 0.")
        if ln["decision"] in ("order", "hold_for_approval") and packs == 0:
            fixes.append(f"FIX: {tag} has 0 packs so its decision must be no_order.")
        running += float(ln["line_cost"])
    if ok_costs and abs(running - float(obj["total_cost"])) > 0.005 * max(len(lines), 1):
        fixes.append("FIX: total_cost must equal the sum of all line_cost values.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not (output or "").strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    return _shape(obj, case_input)


def _same_num(a: Any, b: Any) -> bool:
    return _is_num(a) and _is_num(b) and abs(float(a) - float(b)) <= TOL


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    if isinstance(exp, dict) and "lines" not in exp and isinstance(exp.get("answer"), dict):
        exp = exp["answer"]
    out: list[str] = []
    if obj["site"] != exp["site"]:
        out.append(f"FAIL: site should be {exp['site']!r}.")
    if not _same_num(obj["total_cost"], exp["total_cost"]):
        out.append(f"FAIL: total_cost should be {exp['total_cost']}.")
    if len(obj["lines"]) != len(exp["lines"]):
        out.append(f"FAIL: expected {len(exp['lines'])} lines, got {len(obj['lines'])}.")
        return out
    for i, (got, want) in enumerate(zip(obj["lines"], exp["lines"])):
        if got["item"] != want["item"]:
            out.append(f"FAIL: lines[{i}].item should be {want['item']!r}.")
        if got["kind"] != want["kind"]:
            out.append(f"FAIL: lines[{i}].kind should be {want['kind']}.")
        if got["decision"] != want["decision"]:
            out.append(f"FAIL: lines[{i}].decision should be {want['decision']}.")
        if int(got["packs_to_order"]) != int(want["packs_to_order"]):
            out.append(f"FAIL: lines[{i}].packs_to_order should be {want['packs_to_order']}.")
        if not _same_num(got["line_cost"], want["line_cost"]):
            out.append(f"FAIL: lines[{i}].line_cost should be {want['line_cost']}.")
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
