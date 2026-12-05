#!/usr/bin/env python3
"""Two-layer checker for s1312 (medical equipment maintenance records)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KINDS = ("maintenance", "repair", "update")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception as exc:  # noqa: BLE001
        return None, f"FIX: Output is not valid JSON ({exc}). Return one JSON object only."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for key in ("asset_tag", "model", "records"):
        if key not in obj:
            fixes.append(f"FIX: Missing key '{key}'.")
    if not isinstance(obj.get("records"), list):
        fixes.append("FIX: 'records' must be an array.")
        return fixes
    for i, rec in enumerate(obj["records"]):
        if not isinstance(rec, dict):
            fixes.append(f"FIX: records[{i}] must be an object.")
            continue
        d = rec.get("date")
        if not isinstance(d, str) or not DATE_RE.match(d):
            fixes.append(f"FIX: records[{i}].date must be YYYY-MM-DD.")
        if rec.get("kind") not in KINDS:
            fixes.append(f"FIX: records[{i}].kind must be one of maintenance, repair, update.")
        c = rec.get("cost_usd")
        if isinstance(c, bool) or not isinstance(c, (int, float)):
            fixes.append(f"FIX: records[{i}].cost_usd must be a plain number.")
    return fixes


def _same_number(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return False
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return False
    tol = 1e-9 * max(1.0, abs(float(b)))
    return abs(float(a) - float(b)) <= tol


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output)
    exp = case["expected"]
    if obj.get("asset_tag") != exp["asset_tag"]:
        errors.append("FAIL: asset_tag differs from expected.")
    if obj.get("model") != exp["model"]:
        errors.append("FAIL: model differs from expected.")
    got = obj.get("records", [])
    want = exp["records"]
    if len(got) != len(want):
        errors.append(f"FAIL: expected {len(want)} records, got {len(got)}.")
        return errors
    for i, (g, w) in enumerate(zip(got, want)):
        for key in ("date", "kind", "description"):
            if g.get(key) != w.get(key):
                errors.append(f"FAIL: records[{i}].{key} differs from expected.")
        if not _same_number(g.get("cost_usd"), w.get("cost_usd")):
            errors.append(f"FAIL: records[{i}].cost_usd differs from expected.")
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
