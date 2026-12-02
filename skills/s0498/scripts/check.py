#!/usr/bin/env python3
from __future__ import annotations

import json
import math
import re
import sys

KEYS = ["station", "curvature_refraction_correction_m", "atmospheric_scale_correction_ppm", "traverse_misclosure_m", "adjusted_azimuth_deg", "level_run_elevation_m"]
NUMERIC = KEYS[1:]


def _parse(output):
    try:
        obj = json.loads(output.strip())
    except (ValueError, TypeError):
        return None
    if not isinstance(obj, dict) or list(obj.keys()) != KEYS:
        return None
    return obj


def _close(a, b):
    if not isinstance(a, (int, float)) or isinstance(a, bool):
        return False
    if not isinstance(b, (int, float)) or isinstance(b, bool):
        return False
    return math.isclose(float(a), float(b), rel_tol=0, abs_tol=1e-6)


def check_runtime(case_input, output):
    fixes = []
    obj = _parse(output)
    if obj is None:
        return ["FIX: Output must be one JSON object with exactly the six keys in order."]
    if not isinstance(obj["station"], str):
        fixes.append("FIX: station must be a string.")
    for k in NUMERIC:
        v = obj[k]
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
            fixes.append(f"FIX: {k} must be a finite number, not a string.")
    return fixes


def check_grade(case, output):
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = _parse(output)
    exp = case["expected"]
    if obj["station"] != exp["station"]:
        errors.append("FAIL: station differs.")
    for k in NUMERIC:
        if not _close(obj[k], exp[k]):
            errors.append(f"FAIL: {k} differs.")
    return errors


def main():
    import argparse
    from pathlib import Path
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
