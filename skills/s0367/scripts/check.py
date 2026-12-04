#!/usr/bin/env python3
"""Two-layer checker for s0367: penetration test finding documentation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SEVERITIES = {"critical", "high", "medium", "low", "informational"}
STATUSES = {"open", "exploited", "mitigated", "not_reproduced"}
REMEDIATIONS = {"patch", "configuration_change", "compensating_control", "accept_risk"}
FIELDS = ("finding_id", "title", "affected_asset", "severity", "status", "cvss_score", "evidence_ref", "remediation")


def _parse(output: str) -> tuple[Any, list[str]]:
    try:
        return json.loads(output), []
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Output is not valid JSON ({exc.msg}). Return one JSON object only."]


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output.strip():
        return ["FIX: Output is empty."]
    data, errs = _parse(output)
    if errs:
        return errs
    if not isinstance(data, dict) or set(data.keys()) != {"findings"} or not isinstance(data["findings"], list):
        return ["FIX: Top level must be an object with exactly one key, \"findings\", holding a list."]
    fixes: list[str] = []
    for i, item in enumerate(data["findings"]):
        if not isinstance(item, dict) or set(item.keys()) != set(FIELDS):
            fixes.append(f"FIX: findings[{i}] must have exactly the keys {', '.join(FIELDS)}.")
            continue
        if item["severity"] not in SEVERITIES:
            fixes.append(f"FIX: findings[{i}].severity must be one of {sorted(SEVERITIES)}.")
        if item["status"] not in STATUSES:
            fixes.append(f"FIX: findings[{i}].status must be one of {sorted(STATUSES)}.")
        if item["remediation"] not in REMEDIATIONS:
            fixes.append(f"FIX: findings[{i}].remediation must be one of {sorted(REMEDIATIONS)}.")
        s = item["cvss_score"]
        if isinstance(s, bool) or not isinstance(s, (int, float)) or not (0 <= s <= 10):
            fixes.append(f"FIX: findings[{i}].cvss_score must be a number from 0 to 10.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-6
    return type(a) is type(b) and a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data, _ = _parse(output)
    expected = case["expected"]
    got = data["findings"]
    want = expected["findings"]
    if len(got) != len(want):
        return [f"FAIL: expected {len(want)} findings, got {len(got)}."]
    for i, (g, w) in enumerate(zip(got, want)):
        for field in FIELDS:
            if not _same(g[field], w[field]):
                errors.append(f"FAIL: findings[{i}].{field} expected {w[field]!r}, got {g[field]!r}.")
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
