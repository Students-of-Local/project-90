#!/usr/bin/env python3
"""Two-layer checker for s0170."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _num_ok(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    tol = max(abs(b), 1.0) * 1e-9
    return abs(a - b) <= tol


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    try:
        data = json.loads(output)
    except Exception:
        return ["FIX: Output must be a single JSON object."]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    for key in ("program", "period", "results"):
        if key not in data:
            fixes.append(f"FIX: Missing key {key}.")
    if not isinstance(data.get("results"), list):
        fixes.append("FIX: results must be a list.")
    for i, r in enumerate(data.get("results") or []):
        if not isinstance(r, dict):
            fixes.append(f"FIX: results[{i}] must be an object.")
            continue
        for k in ("objective", "kind", "target", "actual", "variance", "status"):
            if k not in r:
                fixes.append(f"FIX: results[{i}] missing {k}.")
        if r.get("kind") not in ("operational", "financial"):
            fixes.append(f"FIX: results[{i}].kind must be operational or financial.")
        if r.get("status") not in ("met", "exceeded", "missed"):
            fixes.append(f"FIX: results[{i}].status must be met, exceeded or missed.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    got = json.loads(output)
    if not isinstance(got.get("program"), str) or got["program"] != exp["program"]:
        errors.append("FAIL: program mismatch.")
    if not isinstance(got.get("period"), str) or got["period"] != exp["period"]:
        errors.append("FAIL: period mismatch.")
    exp_results = exp["results"]
    got_results = got.get("results", [])
    if len(got_results) != len(exp_results):
        errors.append("FAIL: results length mismatch.")
        return errors
    for i, (g, e) in enumerate(zip(got_results, exp_results)):
        if g.get("objective") != e["objective"]:
            errors.append(f"FAIL: results[{i}].objective mismatch.")
        if g.get("kind") != e["kind"]:
            errors.append(f"FAIL: results[{i}].kind mismatch.")
        if g.get("status") != e["status"]:
            errors.append(f"FAIL: results[{i}].status mismatch.")
        for k in ("target", "actual", "variance"):
            if not _num_ok(g.get(k), e[k]):
                errors.append(f"FAIL: results[{i}].{k} mismatch.")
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
