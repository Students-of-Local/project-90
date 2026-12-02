#!/usr/bin/env python3
"""Two-layer checker for s0392 (concrete takeoff from a structural schedule).

Layer 1 (runtime): sees only the input text and the answer; checks shape, types and
internal arithmetic consistency; prints FIX: lines.
Layer 2 (grade): structure + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any

MIXES = ["3000", "3500", "4000", "4500"]
ELEMENTS = ["footing", "slab", "wall", "grade_beam"]
TOP_KEYS = {"project", "members", "total_volume_cf", "orders", "total_order_cy"}
MEMBER_KEYS = {"mark", "element", "quantity", "length_in", "width_in", "depth_in", "mix_psi", "volume_cf"}
TOL = 0.0005


def _isint(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _r2(q: Fraction) -> Fraction:
    return Fraction(math.floor(q * 100 + Fraction(1, 2)), 100)


def _load(output: str):
    text = (output or "").strip()
    if not text:
        return None, ["FIX: Output is empty. Return one JSON object."]
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        obj = json.loads(text)
    except Exception:
        return None, ["FIX: Output is not valid JSON. Return only one JSON object, no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _structure(obj: dict) -> list[str]:
    fixes: list[str] = []
    if set(obj.keys()) != TOP_KEYS:
        fixes.append("FIX: Top-level keys must be exactly: project, members, total_volume_cf, orders, total_order_cy.")
        return fixes
    if not isinstance(obj["project"], str):
        fixes.append("FIX: project must be a string.")
    ms = obj["members"]
    if not isinstance(ms, list) or not ms:
        fixes.append("FIX: members must be a non-empty array.")
        ms = []
    for i, m in enumerate(ms):
        tag = f"members[{i}]"
        if not isinstance(m, dict) or set(m.keys()) != MEMBER_KEYS:
            fixes.append(f"FIX: {tag} must have exactly the keys mark, element, quantity, length_in, width_in, depth_in, mix_psi, volume_cf.")
            continue
        if not isinstance(m["mark"], str):
            fixes.append(f"FIX: {tag}.mark must be a string.")
        if m["element"] not in ELEMENTS or not isinstance(m["element"], str):
            fixes.append(f"FIX: {tag}.element must be one of footing, slab, wall, grade_beam.")
        for k in ("quantity", "length_in", "width_in", "depth_in"):
            if not _isint(m[k]) or m[k] < 0:
                fixes.append(f"FIX: {tag}.{k} must be a whole number (integer) of at least 0.")
        if not isinstance(m["mix_psi"], str) or m["mix_psi"] not in MIXES:
            fixes.append(f"FIX: {tag}.mix_psi must be a string: \"3000\", \"3500\", \"4000\" or \"4500\".")
        if not _isnum(m["volume_cf"]):
            fixes.append(f"FIX: {tag}.volume_cf must be a number.")
    for k in ("total_volume_cf", "total_order_cy"):
        if not _isnum(obj[k]):
            fixes.append(f"FIX: {k} must be a number.")
    od = obj["orders"]
    if not isinstance(od, list) or len(od) != 4:
        fixes.append("FIX: orders must have exactly 4 entries in the order 3000, 3500, 4000, 4500.")
    else:
        for i, o in enumerate(od):
            if not isinstance(o, dict) or set(o.keys()) != {"mix_psi", "order_cy"}:
                fixes.append(f"FIX: orders[{i}] must have exactly mix_psi and order_cy.")
                continue
            if o["mix_psi"] != MIXES[i] or not isinstance(o["mix_psi"], str):
                fixes.append(f"FIX: orders[{i}].mix_psi must be the string \"{MIXES[i]}\".")
            if not _isnum(o["order_cy"]):
                fixes.append(f"FIX: orders[{i}].order_cy must be a number.")
    return fixes


def _waste_from_text(text: str):
    vals = set()
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", text):
        ctx = text[max(0, m.start() - 60): m.end() + 60].lower()
        if "waste" in ctx or "overage" in ctx:
            vals.add(m.group(1))
    if len(vals) == 1:
        return Fraction(next(iter(vals)))
    return None


def _consistency(obj: dict, text: str) -> list[str]:
    fixes: list[str] = []
    ms = obj["members"]
    for i, m in enumerate(ms):
        exp = _r2(Fraction(m["quantity"] * m["length_in"] * m["width_in"] * m["depth_in"], 1728))
        if abs(m["volume_cf"] - float(exp)) > 0.0051:
            fixes.append(f"FIX: members[{i}].volume_cf should be quantity x length_in x width_in x depth_in / 1728 = {float(exp)}.")
        if text and m["mark"] not in text:
            fixes.append(f"FIX: members[{i}].mark \"{m['mark']}\" is not in the input; copy the mark exactly.")
    tot = sum(m["volume_cf"] for m in ms)
    if abs(tot - obj["total_volume_cf"]) > 0.011:
        fixes.append(f"FIX: total_volume_cf should be the sum of member volumes = {round(tot, 2)}.")
    waste = _waste_from_text(text)
    order_sum = 0.0
    for i, mix in enumerate(MIXES):
        order_sum += obj["orders"][i]["order_cy"]
        if waste is not None:
            s = sum(round(m["volume_cf"] * 100) for m in ms if m["mix_psi"] == mix)
            exp = _r2(Fraction(s, 100) * (100 + waste) / 100 / 27)
            if abs(obj["orders"][i]["order_cy"] - float(exp)) > 0.0051:
                fixes.append(f"FIX: orders for mix {mix} should be (sum of volume_cf of that mix) x (1 + waste/100) / 27 = {float(exp)}.")
    if abs(order_sum - obj["total_order_cy"]) > 0.011:
        fixes.append(f"FIX: total_order_cy should be the sum of the four order_cy values = {round(order_sum, 2)}.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _load(output)
    if fixes:
        return fixes
    fixes = _structure(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    return _consistency(obj, text)


def _compare(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} has wrong keys or type.")
            return
        for k in exp:
            _compare(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} has wrong length or type.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _compare(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, int):
        if not _isint(got) or got != exp:
            errs.append(f"FAIL: {path} expected integer {exp}.")
    elif isinstance(exp, float):
        if not _isnum(got) or abs(got - exp) > TOL:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} mismatch.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    obj, fixes = _load(output)
    if fixes:
        return fixes
    fixes = _structure(obj)
    if fixes:
        return fixes
    errs: list[str] = []
    _compare(case["expected"], obj, "answer", errs)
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
