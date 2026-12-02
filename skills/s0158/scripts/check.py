#!/usr/bin/env python3
"""Two-layer checker for s0158 (maintained logistics records)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_STATUS = {"delivered", "in_transit", "exception"}
ALLOWED_RETENTION = {"standard", "extended"}
KEYS = {"shipment_id", "status", "retention_class", "needs_review"}


def _parse(output: str) -> Any:
    text = output.strip()
    try:
        return json.loads(text)
    except Exception:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data = _parse(output)
    if not isinstance(data, dict) or set(data.keys()) != {"records"}:
        fixes.append("FIX: Output must be a JSON object with exactly one key `records`.")
        return fixes
    recs = data["records"]
    if not isinstance(recs, list):
        fixes.append("FIX: `records` must be an array.")
        return fixes
    for i, r in enumerate(recs):
        if not isinstance(r, dict) or set(r.keys()) != KEYS:
            fixes.append(f"FIX: record {i} must have exactly the keys {sorted(KEYS)}.")
            continue
        if r["status"] not in ALLOWED_STATUS:
            fixes.append(f"FIX: record {i} has invalid status {r['status']!r}.")
        if r["retention_class"] not in ALLOWED_RETENTION:
            fixes.append(f"FIX: record {i} has invalid retention_class {r['retention_class']!r}.")
        if not isinstance(r["needs_review"], bool):
            fixes.append(f"FIX: record {i} needs_review must be a JSON boolean.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    got = _parse(output)
    if got != expected:
        errors.append("FAIL: output differs from expected records.")
    for i, (e, g) in enumerate(zip(expected.get("records", []), got.get("records", []))):
        if type(e.get("needs_review")) is not type(g.get("needs_review")):
            errors.append(f"FAIL: record {i} needs_review type mismatch.")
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
