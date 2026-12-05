#!/usr/bin/env python3
"""Two-layer checker for s0470 photo-plot tape summary."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

POLARITIES = {"positive", "negative"}
UNITS = {"mm", "mil"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except Exception as exc:
        return None, [f"FIX: Output is not valid JSON ({exc})."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if set(obj) != {"board_name", "units", "layers"}:
        fixes.append("FIX: Top-level keys must be exactly board_name, units, layers.")
    if obj.get("units") not in UNITS:
        fixes.append("FIX: units must be mm or mil.")
    layers = obj.get("layers")
    if not isinstance(layers, list):
        fixes.append("FIX: layers must be an array.")
        return fixes
    for i, layer in enumerate(layers):
        if not isinstance(layer, dict):
            fixes.append(f"FIX: layers[{i}] must be an object.")
            continue
        if layer.get("polarity") not in POLARITIES:
            fixes.append(f"FIX: layers[{i}].polarity must be positive or negative.")
        for key in ("aperture_count", "feature_count"):
            v = layer.get(key)
            if type(v) is not int or v < 0:
                fixes.append(f"FIX: layers[{i}].{key} must be a non-negative integer.")
        span = layer.get("coordinate_span")
        if isinstance(span, bool) or not isinstance(span, (int, float)) or not math.isfinite(span) or span < 0:
            fixes.append(f"FIX: layers[{i}].coordinate_span must be a non-negative number.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["board_name"]) is not str or obj["board_name"] != exp["board_name"]:
        errors.append("FAIL: board_name differs from expected.")
    if type(obj["units"]) is not str or obj["units"] != exp["units"]:
        errors.append("FAIL: units differs from expected.")
    got_layers = obj["layers"]
    exp_layers = exp["layers"]
    if len(got_layers) != len(exp_layers):
        errors.append("FAIL: layer count differs from expected.")
        return errors
    for i, (g, e) in enumerate(zip(got_layers, exp_layers)):
        for key in ("layer_name", "polarity"):
            if type(g.get(key)) is not str or g.get(key) != e[key]:
                errors.append(f"FAIL: layers[{i}].{key} differs from expected.")
        for key in ("aperture_count", "feature_count"):
            if type(g.get(key)) is not int or g.get(key) != e[key]:
                errors.append(f"FAIL: layers[{i}].{key} differs from expected.")
        if isinstance(g.get("coordinate_span"), bool) or not isinstance(g.get("coordinate_span"), (int, float)):
            errors.append(f"FAIL: layers[{i}].coordinate_span has wrong type.")
        elif abs(g["coordinate_span"] - e["coordinate_span"]) > 1e-3:
            errors.append(f"FAIL: layers[{i}].coordinate_span differs from expected.")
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
