#!/usr/bin/env python3
"""Deterministic two-layer checker for s0470 photo-plot tape specs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_LAYER_KEYS = ("layer", "mask_file", "aperture_count", "flash_count")


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object only."]


def _check_shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    if set(obj.keys()) != {"board", "layers"}:
        fixes.append("FIX: Top-level keys must be exactly `board` and `layers`.")
    if not isinstance(obj.get("board"), str):
        fixes.append("FIX: `board` must be a string.")
    layers = obj.get("layers")
    if not isinstance(layers, list):
        fixes.append("FIX: `layers` must be an array.")
        return fixes
    for i, layer in enumerate(layers):
        if not isinstance(layer, dict) or set(layer.keys()) != set(REQUIRED_LAYER_KEYS):
            fixes.append(f"FIX: layers[{i}] must have exactly the keys {', '.join(REQUIRED_LAYER_KEYS)}.")
            continue
        for key in ("layer", "mask_file"):
            if not isinstance(layer[key], str):
                fixes.append(f"FIX: layers[{i}].{key} must be a string.")
        for key in ("aperture_count", "flash_count"):
            v = layer[key]
            if type(v) is not int:
                fixes.append(f"FIX: layers[{i}].{key} must be an integer.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    return _check_shape(obj)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj.get("board") != exp["board"]:
        errors.append("FAIL: board mismatch.")
    got_layers = obj.get("layers", [])
    exp_layers = exp["layers"]
    if len(got_layers) != len(exp_layers):
        errors.append("FAIL: layer count mismatch.")
        return errors
    for i, (g, e) in enumerate(zip(got_layers, exp_layers)):
        for key in REQUIRED_LAYER_KEYS:
            gv, ev = g.get(key), e[key]
            if type(gv) is not type(ev) or gv != ev:
                errors.append(f"FAIL: layers[{i}].{key} mismatch.")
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
