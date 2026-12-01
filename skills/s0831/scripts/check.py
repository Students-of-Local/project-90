#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


def _num_eq(a: Any, b: Any) -> bool:
    if type(a) is bool or type(b) is bool:
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    return math.isclose(float(a), float(b), rel_tol=0.0, abs_tol=1e-6)


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), []
    except json.JSONDecodeError as e:
        return None, [f"FIX: Output must be valid JSON ({e.msg})."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict) or set(obj.keys()) != {"measurements"}:
        fixes.append("FIX: Top-level object must have exactly the key 'measurements'.")
        return fixes
    ms = obj["measurements"]
    if not isinstance(ms, list):
        fixes.append("FIX: 'measurements' must be an array.")
        return fixes
    for i, m in enumerate(ms):
        if not isinstance(m, dict) or set(m.keys()) != {"name", "value_mm", "low_mm", "high_mm", "status"}:
            fixes.append(f"FIX: measurements[{i}] must have exactly name, value_mm, low_mm, high_mm, status.")
            continue
        if m["status"] not in ("normal", "low", "high"):
            fixes.append(f"FIX: measurements[{i}].status must be normal, low, or high.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case["expected"]
    got_ms = obj["measurements"]
    exp_ms = exp["measurements"]
    if len(got_ms) != len(exp_ms):
        return [f"FAIL: expected {len(exp_ms)} measurements, got {len(got_ms)}."]
    for i, (g, e) in enumerate(zip(got_ms, exp_ms)):
        if not isinstance(g["name"], str) or g["name"] != e["name"]:
            return [f"FAIL: measurements[{i}].name differs."]
        for k in ("value_mm", "low_mm", "high_mm"):
            if not _num_eq(g[k], e[k]):
                return [f"FAIL: measurements[{i}].{k} differs."]
        if not isinstance(g["status"], str) or g["status"] != e["status"]:
            return [f"FAIL: measurements[{i}].status differs."]
    return []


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
