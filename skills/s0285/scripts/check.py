#!/usr/bin/env python3
"""Two-layer checker for s0285: system design documentation record."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except (json.JSONDecodeError, TypeError) as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.__class__.__name__}). Return only one JSON object."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output or not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(obj, dict):
        return ["FIX: Top-level value must be a JSON object."]
    expected_keys = {"system_name", "design_specification", "installation_steps"}
    if set(obj.keys()) != expected_keys:
        fixes.append("FIX: Top-level keys must be exactly system_name, design_specification, installation_steps.")
    spec = obj.get("design_specification")
    if not isinstance(spec, dict) or set(spec.keys()) != {"component_count", "components"}:
        fixes.append("FIX: design_specification must have exactly component_count and components.")
    else:
        cc = spec.get("component_count")
        comps = spec.get("components")
        if not isinstance(cc, int) or isinstance(cc, bool):
            fixes.append("FIX: component_count must be an integer, not a string.")
        if not isinstance(comps, list):
            fixes.append("FIX: components must be an array.")
        else:
            if isinstance(cc, int) and cc != len(comps):
                fixes.append("FIX: component_count must equal the number of components.")
            for c in comps:
                if not isinstance(c, dict) or set(c.keys()) != {"name", "version"}:
                    fixes.append("FIX: each component needs exactly name and version.")
                    break
    steps = obj.get("installation_steps")
    if not isinstance(steps, list) or not all(isinstance(s, str) for s in steps):
        fixes.append("FIX: installation_steps must be an array of strings.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj["system_name"] != exp["system_name"]:
        errors.append("FAIL: system_name differs from expected.")
    if obj["design_specification"]["component_count"] != exp["design_specification"]["component_count"]:
        errors.append("FAIL: component_count differs from expected.")
    if obj["design_specification"]["components"] != exp["design_specification"]["components"]:
        errors.append("FAIL: components differ from expected.")
    if obj["installation_steps"] != exp["installation_steps"]:
        errors.append("FAIL: installation_steps differ from expected.")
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
