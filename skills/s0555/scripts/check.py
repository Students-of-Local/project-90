#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

KEYS = ["point", "latitude", "longitude", "datum", "fix_quality", "scene_id"]
QUALITIES = {"rtk_fixed", "dgps", "autonomous"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc})."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    if list(obj.keys()) != KEYS:
        fixes.append("FIX: Use exactly the keys point, latitude, longitude, datum, fix_quality, scene_id in that order.")
    lat, lon = obj.get("latitude"), obj.get("longitude")
    if not isinstance(lat, (int, float)) or isinstance(lat, bool) or not -90 <= lat <= 90:
        fixes.append("FIX: latitude must be a number between -90 and 90.")
    if not isinstance(lon, (int, float)) or isinstance(lon, bool) or not -180 <= lon <= 180:
        fixes.append("FIX: longitude must be a number between -180 and 180.")
    if obj.get("fix_quality") not in QUALITIES:
        fixes.append("FIX: fix_quality must be rtk_fixed, dgps or autonomous.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    for key in KEYS:
        got, want = obj.get(key), exp.get(key)
        if isinstance(want, float):
            if not isinstance(got, (int, float)) or isinstance(got, bool) or abs(got - want) > 1e-6:
                errors.append(f"FAIL: {key} expected {want!r}, got {got!r}.")
        elif type(got) is not type(want) or got != want:
            errors.append(f"FAIL: {key} expected {want!r}, got {got!r}.")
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
