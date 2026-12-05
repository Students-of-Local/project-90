#!/usr/bin/env python3
"""Two-layer checker for family s0511 (map production job sheet)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

SCALES = [5000, 10000, 25000, 50000, 100000, 250000, 500000, 1000000]
INTERVALS = [5, 10, 20, 50, 100, 200, 500]
LAYOUTS = ["map_sheet", "profile_chart", "schematic_sheet"]
ACTIONS = ["add_to_map", "update_on_map", "delete_from_map"]
TOP_KEYS = ["map_title", "layout", "scale_denominator", "scale_bar_1km_cm",
            "contour_interval_m", "points"]
POINT_KEYS = ["name", "longitude_dd", "latitude_dd", "utm_zone", "action"]
INT_FIELDS = {"scale_denominator", "contour_interval_m", "utm_zone"}
TOL = 1e-5


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v.is_integer()


def _load(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty."]
    try:
        obj = json.loads(output.strip())
    except Exception:
        return None, ["FIX: Output must be exactly one JSON object, with no ``` fences and no extra text."]
    if not isinstance(obj, dict):
        return None, ["FIX: Output must be a JSON object."]
    return obj, []


def _keys(obj: dict, want: list, where: str) -> list[str]:
    fixes = []
    for k in want:
        if k not in obj:
            fixes.append(f"FIX: {where} is missing key '{k}'.")
    for k in obj:
        if k not in want:
            fixes.append(f"FIX: {where} has unknown key '{k}'.")
    return fixes


def _structure(obj: dict) -> list[str]:
    fixes = _keys(obj, TOP_KEYS, "the object")
    if fixes:
        return fixes
    if not isinstance(obj["map_title"], str):
        fixes.append("FIX: map_title must be a string.")
    if obj["layout"] not in LAYOUTS:
        fixes.append("FIX: layout must be map_sheet, profile_chart or schematic_sheet.")
    sd = obj["scale_denominator"]
    if not _is_int(sd) or (sd != 0 and int(sd) not in SCALES):
        fixes.append("FIX: scale_denominator must be 0 or one of " + ", ".join(map(str, SCALES)) + ".")
    if not _is_num(obj["scale_bar_1km_cm"]) or obj["scale_bar_1km_cm"] < 0:
        fixes.append("FIX: scale_bar_1km_cm must be a number >= 0.")
    ci = obj["contour_interval_m"]
    if not _is_int(ci) or (ci != 0 and int(ci) not in INTERVALS):
        fixes.append("FIX: contour_interval_m must be 0 or one of " + ", ".join(map(str, INTERVALS)) + ".")
    pts = obj["points"]
    if not isinstance(pts, list) or not pts:
        fixes.append("FIX: points must be a non-empty list.")
        return fixes
    for i, p in enumerate(pts):
        where = f"points[{i}]"
        if not isinstance(p, dict):
            fixes.append(f"FIX: {where} must be an object.")
            continue
        fixes += _keys(p, POINT_KEYS, where)
        if any(k not in p for k in POINT_KEYS):
            continue
        if not isinstance(p["name"], str):
            fixes.append(f"FIX: {where}.name must be a string.")
        lon, lat = p["longitude_dd"], p["latitude_dd"]
        if not _is_num(lon) or not -180 <= lon <= 180:
            fixes.append(f"FIX: {where}.longitude_dd must be a number from -180 to 180.")
        if not _is_num(lat) or not -90 <= lat <= 90:
            fixes.append(f"FIX: {where}.latitude_dd must be a number from -90 to 90.")
        z = p["utm_zone"]
        if not _is_int(z) or not 1 <= z <= 60:
            fixes.append(f"FIX: {where}.utm_zone must be a whole number 1 to 60.")
        elif _is_num(lon) and -180 <= lon <= 180:
            x = (lon + 180) / 6
            if abs(x - round(x)) > 0.001:
                zz = min(60, math.floor(x) + 1)
                if zz != int(z):
                    fixes.append(f"FIX: {where}.utm_zone should be {zz} for longitude {lon} (whole part of (lon+180)/6, plus 1).")
        if p["action"] not in ACTIONS:
            fixes.append(f"FIX: {where}.action must be add_to_map, update_on_map or delete_from_map.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _load(output)
    if fixes:
        return fixes
    fixes = _structure(obj)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    if obj["map_title"] not in text:
        fixes.append("FIX: map_title must be copied exactly from the job sheet.")
    for i, p in enumerate(obj["points"]):
        if p["name"] not in text:
            fixes.append(f"FIX: points[{i}].name must be copied exactly from the register.")
    sd, bar, ci = int(obj["scale_denominator"]), obj["scale_bar_1km_cm"], int(obj["contour_interval_m"])
    if obj["layout"] == "schematic_sheet":
        if sd != 0 or bar != 0 or ci != 0:
            fixes.append("FIX: a schematic diagram is not to scale: scale_denominator, scale_bar_1km_cm and contour_interval_m must be 0.")
    else:
        if sd == 0 or ci == 0 or bar == 0:
            fixes.append("FIX: a map or profile needs a non-zero scale, scale bar and contour interval.")
        elif abs(bar - 100000 / sd) > 1e-4:
            fixes.append(f"FIX: scale_bar_1km_cm should be 100000 / {sd} = {round(100000 / sd, 4)}.")
    return fixes


def _cmp(exp: Any, act: Any, path: str, fixes: list[str]) -> None:
    key = path.rsplit(".", 1)[-1].split("[")[0]
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            fixes.append(f"FAIL: {path} should be an object.")
            return
        for k in exp:
            if k not in act:
                fixes.append(f"FAIL: {path} is missing '{k}'.")
        for k in act:
            if k not in exp:
                fixes.append(f"FAIL: {path} has unexpected '{k}'.")
        for k in exp:
            if k in act:
                _cmp(exp[k], act[k], f"{path}.{k}", fixes)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            fixes.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, f"{path}[{i}]", fixes)
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            fixes.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            fixes.append(f"FAIL: {path} should be {exp}.")
    elif key in INT_FIELDS:
        if not _is_int(act) or int(act) != int(exp):
            fixes.append(f"FAIL: {path} should be {exp}.")
    else:
        if not _is_num(act) or abs(act - exp) > TOL:
            fixes.append(f"FAIL: {path} should be {exp}.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, load_fixes = _load(output)
    if load_fixes or obj is None:
        return errors or load_fixes
    _cmp(case["expected"], obj, "$", errors)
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
