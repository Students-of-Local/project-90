#!/usr/bin/env python3
"""Two-layer checker for s0379: architect design information summary."""
from __future__ import annotations

import argparse
import datetime
import json
import math
import sys
from pathlib import Path
from typing import Any

SYSTEMS = {"steel_frame", "cast_in_place_concrete", "timber_frame", "masonry_bearing"}
STATUSES = {"schematic", "design_development", "construction_documents"}
BASES = {"materials_labour_contingency", "materials_labour"}
TOP_KEYS = ["element", "structure", "materials", "color", "equipment", "estimated_cost", "construction_time"]


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object with no fences."]


def _num_close(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    if not (math.isfinite(a) and math.isfinite(b)):
        return False
    scale = max(abs(a), abs(b), 1.0)
    return abs(a - b) <= 1e-6 * scale


def check_runtime(case_input: Any, output: str) -> list[str]:
    data, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(data, dict):
        return ["FIX: Top level must be one JSON object."]
    if list(data.keys()) != TOP_KEYS:
        fixes.append(f"FIX: Top-level keys must be exactly {TOP_KEYS} in that order.")
    st = data.get("structure", {})
    if isinstance(st, dict) and st.get("system") not in SYSTEMS:
        fixes.append("FIX: structure.system must be one of steel_frame, cast_in_place_concrete, timber_frame, masonry_bearing.")
    el = data.get("element", {})
    if isinstance(el, dict) and el.get("design_status") not in STATUSES:
        fixes.append("FIX: element.design_status must be schematic, design_development, or construction_documents.")
    ec = data.get("estimated_cost", {})
    if isinstance(ec, dict) and ec.get("basis") not in BASES:
        fixes.append("FIX: estimated_cost.basis must be materials_labour_contingency or materials_labour.")
    ct = data.get("construction_time", {})
    if isinstance(ct, dict):
        for k in ("start_date", "end_date"):
            try:
                datetime.date.fromisoformat(str(ct.get(k)))
            except ValueError:
                fixes.append(f"FIX: construction_time.{k} must be a real date in YYYY-MM-DD form.")
    for item in data.get("equipment", []) if isinstance(data.get("equipment"), list) else []:
        if not isinstance(item.get("quantity"), int) or isinstance(item.get("quantity"), bool):
            fixes.append("FIX: equipment quantity must be an integer, not text.")
            break
    return fixes


def _walk(expected: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(expected, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(expected) != set(got):
            errs.append(f"FAIL: {path} keys differ: expected {sorted(expected)}, got {sorted(got)}.")
            return
        for k in expected:
            _walk(expected[k], got[k], f"{path}.{k}", errs)
    elif isinstance(expected, list):
        if not isinstance(got, list) or len(got) != len(expected):
            errs.append(f"FAIL: {path} should be a list of {len(expected)} items.")
            return
        for i, (e, g) in enumerate(zip(expected, got)):
            _walk(e, g, f"{path}[{i}]", errs)
    elif isinstance(expected, bool) or expected is None:
        if got != expected:
            errs.append(f"FAIL: {path} expected {expected!r}, got {got!r}.")
    elif isinstance(expected, (int, float)):
        if not _num_close(expected, got):
            errs.append(f"FAIL: {path} expected {expected!r}, got {got!r}.")
    elif isinstance(expected, str):
        if type(got) is not str or got != expected:
            errs.append(f"FAIL: {path} expected {expected!r}, got {got!r}.")
    else:
        if got != expected:
            errs.append(f"FAIL: {path} mismatch.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    data, errs = _parse(output)
    if errs or data is None:
        return errors or errs
    expected = case["expected"]
    if not isinstance(expected, dict):
        return errors + ["FAIL: expected answer is not an object."]
    hidden: list[str] = []
    _walk(expected, data, "$", hidden)
    return errors + hidden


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
