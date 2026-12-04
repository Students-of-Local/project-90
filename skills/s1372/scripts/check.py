#!/usr/bin/env python3
"""Two-layer checker for the s1372 plating setup skill."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

BATHS = {"zinc", "nickel", "chrome", "copper"}
CHANGES = {"none", "bath_change", "first_job"}


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict) or set(data.keys()) != {"machine_id", "setups"}:
        fixes.append("FIX: Top-level keys must be exactly machine_id and setups.")
        return fixes
    if not isinstance(data["machine_id"], str):
        fixes.append("FIX: machine_id must be a string.")
    if not isinstance(data["setups"], list):
        fixes.append("FIX: setups must be an array.")
        return fixes
    for i, entry in enumerate(data["setups"]):
        if not isinstance(entry, dict) or set(entry.keys()) != {"job_no", "bath", "setup_change"}:
            fixes.append(f"FIX: setups[{i}] must have exactly job_no, bath, setup_change.")
            continue
        if entry["bath"] not in BATHS:
            fixes.append(f"FIX: setups[{i}].bath must be zinc, nickel, chrome or copper.")
        if entry["setup_change"] not in CHANGES:
            fixes.append(f"FIX: setups[{i}].setup_change must be none, bath_change or first_job.")
    if i_first := (data["setups"][0] if data["setups"] and isinstance(data["setups"][0], dict) else None):
        if i_first.get("setup_change") not in (None, "first_job"):
            fixes.append("FIX: The first job on a machine must have setup_change first_job.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if type(got["machine_id"]) is not str or got["machine_id"] != exp["machine_id"]:
        errors.append("FAIL: machine_id differs from expected.")
    if len(got["setups"]) != len(exp["setups"]):
        errors.append("FAIL: number of setups differs from expected.")
        return errors
    for i, (g, e) in enumerate(zip(got["setups"], exp["setups"])):
        for key in ("job_no", "bath", "setup_change"):
            if type(g[key]) is not str or g[key] != e[key]:
                errors.append(f"FAIL: setups[{i}].{key} differs from expected.")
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
