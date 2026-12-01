#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_DEVICES = {"compensator", "shield", "wedge_filter"}
ALLOWED_PURPOSES = {"tissue_heterogeneity_correction", "organ_at_risk_protection", "dose_gradient_shaping"}
ALLOWED_PLACEMENTS = {"on_applicator", "on_tray", "in_beam_path"}


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as e:
        return None, [f"FIX: Output is not valid JSON ({e.msg}). Return one JSON object only, no fences."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != {"plan_id", "devices"}:
        fixes.append("FIX: Object must have exactly the keys plan_id and devices.")
    if not isinstance(obj.get("plan_id"), str):
        fixes.append("FIX: plan_id must be a string.")
    devs = obj.get("devices")
    if not isinstance(devs, list):
        fixes.append("FIX: devices must be an array.")
        return fixes
    for i, d in enumerate(devs):
        if not isinstance(d, dict) or set(d.keys()) != {"device", "purpose", "placement"}:
            fixes.append(f"FIX: devices[{i}] must have exactly device, purpose, placement.")
            continue
        if d["device"] not in ALLOWED_DEVICES:
            fixes.append(f"FIX: devices[{i}].device must be one of {sorted(ALLOWED_DEVICES)}.")
        if d["purpose"] not in ALLOWED_PURPOSES:
            fixes.append(f"FIX: devices[{i}].purpose must be one of {sorted(ALLOWED_PURPOSES)}.")
        if d["placement"] not in ALLOWED_PLACEMENTS:
            fixes.append(f"FIX: devices[{i}].placement must be one of {sorted(ALLOWED_PLACEMENTS)}.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if type(obj["plan_id"]) is not type(exp["plan_id"]) or obj["plan_id"] != exp["plan_id"]:
        errors.append("FAIL: plan_id differs from expected.")
    if type(obj["devices"]) is not list or len(obj["devices"]) != len(exp["devices"]):
        errors.append("FAIL: devices length differs from expected.")
        return errors
    for i, (got, want) in enumerate(zip(obj["devices"], exp["devices"])):
        for k in ("device", "purpose", "placement"):
            if type(got[k]) is not type(want[k]) or got[k] != want[k]:
                errors.append(f"FAIL: devices[{i}].{k} differs from expected.")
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
