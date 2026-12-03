#!/usr/bin/env python3
"""Two-layer checker for s0392 (concrete takeoff from drawing and spec)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

MIX = ["3000", "4000", "5000"]
KINDS = ["footing", "slab", "pier"]
TOP = ["project_name", "sheet_no", "mix_psi", "elements", "total_area_sf",
       "total_volume_cf", "order_cy", "base_stone_cy", "trucks"]
EL = ["mark", "kind", "area_sf", "volume_cf"]
NUM_TOP = ["total_area_sf", "total_volume_cf", "order_cy", "base_stone_cy"]
INT_PATHS = {"trucks"}
TOL = 0.004


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty."
    if s.startswith("`"):
        return None, "FIX: Remove the ``` fences; output only the JSON object."
    try:
        return json.loads(s), None
    except ValueError as e:
        return None, "FIX: Output is not valid JSON (" + str(e) + ")."


def _shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be one JSON object."]
    for k in TOP:
        if k not in obj:
            fixes.append("FIX: Missing key " + k + ".")
    for k in obj:
        if k not in TOP:
            fixes.append("FIX: Remove unknown key " + str(k) + ".")
    if fixes:
        return fixes
    for k in ("project_name", "sheet_no"):
        if not isinstance(obj[k], str) or not obj[k]:
            fixes.append("FIX: " + k + " must be a non-empty string.")
    if obj["mix_psi"] not in MIX or not isinstance(obj["mix_psi"], str):
        fixes.append("FIX: mix_psi must be the string \"3000\", \"4000\" or \"5000\" (digits only, quoted).")
    for k in NUM_TOP:
        if not _isnum(obj[k]) or obj[k] < 0:
            fixes.append("FIX: " + k + " must be a number that is 0 or more.")
    if not _isint(obj["trucks"]) or obj["trucks"] < 0:
        fixes.append("FIX: trucks must be a whole number.")
    els = obj["elements"]
    if not isinstance(els, list) or not els:
        fixes.append("FIX: elements must be a non-empty list, one object per schedule row.")
        return fixes
    for i, e in enumerate(els):
        if not isinstance(e, dict):
            fixes.append("FIX: elements[" + str(i) + "] must be an object.")
            continue
        for k in EL:
            if k not in e:
                fixes.append("FIX: elements[" + str(i) + "] missing key " + k + ".")
        for k in e:
            if k not in EL:
                fixes.append("FIX: elements[" + str(i) + "] remove unknown key " + str(k) + ".")
        if any(k not in e for k in EL):
            continue
        if not isinstance(e["mark"], str) or not e["mark"]:
            fixes.append("FIX: elements[" + str(i) + "].mark must be a string.")
        if e["kind"] not in KINDS or not isinstance(e["kind"], str):
            fixes.append("FIX: elements[" + str(i) + "].kind must be footing, slab or pier.")
        for k in ("area_sf", "volume_cf"):
            if not _isnum(e[k]) or e[k] < 0:
                fixes.append("FIX: elements[" + str(i) + "]." + k + " must be a number that is 0 or more.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _shape(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    flat = text.replace(",", "")
    els = obj["elements"]
    if abs(sum(e["area_sf"] for e in els) - obj["total_area_sf"]) > 0.006:
        fixes.append("FIX: total_area_sf must equal the sum of the element area_sf values.")
    if abs(sum(e["volume_cf"] for e in els) - obj["total_volume_cf"]) > 0.006:
        fixes.append("FIX: total_volume_cf must equal the sum of the element volume_cf values.")
    if obj["order_cy"] * 27 + 0.2 < obj["total_volume_cf"]:
        fixes.append("FIX: order_cy must be at least total_volume_cf / 27 (waste only adds).")
    if obj["order_cy"] > 0 and obj["trucks"] < 1:
        fixes.append("FIX: trucks must be at least 1 when order_cy is above 0.")
    slabs = [e for e in els if e["kind"] == "slab"]
    if not slabs and obj["base_stone_cy"] != 0:
        fixes.append("FIX: base_stone_cy must be 0 when there are no slab rows.")
    if slabs and obj["base_stone_cy"] <= 0:
        fixes.append("FIX: base_stone_cy must be above 0 when a slab row exists.")
    for i, e in enumerate(els):
        if e["mark"] not in text:
            fixes.append("FIX: elements[" + str(i) + "].mark " + e["mark"] + " is not in the input; copy marks exactly.")
    if obj["project_name"] not in text:
        fixes.append("FIX: project_name must be copied exactly from the title block.")
    if obj["sheet_no"] not in text:
        fixes.append("FIX: sheet_no must be copied exactly from the title block.")
    if obj["mix_psi"] not in flat:
        fixes.append("FIX: mix_psi " + obj["mix_psi"] + " does not match the psi in the specification notes.")
    return fixes


def _cmp(exp: Any, act: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            out.append("FAIL: " + path + " should be an object.")
            return
        for k in exp:
            if k not in act:
                out.append("FAIL: " + path + "." + k + " is missing.")
        for k in act:
            if k not in exp:
                out.append("FAIL: " + path + "." + str(k) + " is not allowed.")
        for k in exp:
            if k in act:
                _cmp(exp[k], act[k], path + "." + k if path else k, out)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            out.append("FAIL: " + path + " should be a list of " + str(len(exp)) + " items.")
            return
        for i, (x, y) in enumerate(zip(exp, act)):
            _cmp(x, y, path + "[" + str(i) + "]", out)
    elif isinstance(exp, bool):
        if not (isinstance(act, bool) and act == exp):
            out.append("FAIL: " + path + " wrong.")
    elif isinstance(exp, str):
        if not (isinstance(act, str) and act == exp):
            out.append("FAIL: " + path + " should be " + repr(exp) + ".")
    elif path in INT_PATHS:
        if not (_isint(act) and int(act) == int(exp)):
            out.append("FAIL: " + path + " should be the whole number " + str(exp) + ".")
    elif _isnum(exp):
        if not (_isnum(act) and abs(act - exp) <= TOL):
            out.append("FAIL: " + path + " should be " + str(exp) + ".")
    else:
        if act != exp:
            out.append("FAIL: " + path + " wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            return ["FAIL: expected answer unreadable."]
    obj, err = _parse(output)
    if err:
        return [err]
    out: list[str] = []
    _cmp(expected, obj, "", out)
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
