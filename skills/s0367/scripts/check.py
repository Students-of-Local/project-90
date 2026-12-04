#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SEVERITIES = ["critical", "high", "medium", "low", "informational"]
STATUSES = ["open", "remediated", "accepted", "retest_pending"]
KEYS = ["client_name", "target_name", "tester_name", "test_end_date", "severity_counts", "findings"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: str) -> tuple[Any, list[str]]:
    text = output.strip()
    if text.startswith("```"):
        return None, ["FIX: Remove markdown code fences; output raw JSON only."]
    try:
        return json.loads(text), []
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != set(KEYS):
        fixes.append("FIX: Top-level keys must be exactly client_name, target_name, tester_name, test_end_date, severity_counts, findings.")
    for k in ("client_name", "target_name", "tester_name", "test_end_date"):
        if not isinstance(obj.get(k), str):
            fixes.append(f"FIX: {k} must be a string.")
    if isinstance(obj.get("test_end_date"), str) and not DATE_RE.match(obj["test_end_date"]):
        fixes.append("FIX: test_end_date must be YYYY-MM-DD.")
    sc = obj.get("severity_counts")
    if not isinstance(sc, dict) or set(sc.keys()) != set(SEVERITIES):
        fixes.append("FIX: severity_counts must contain exactly the five severity keys.")
    else:
        for s in SEVERITIES:
            if not _is_int(sc[s]) or sc[s] < 0:
                fixes.append(f"FIX: severity_counts.{s} must be a non-negative integer.")
    findings = obj.get("findings")
    if not isinstance(findings, list):
        fixes.append("FIX: findings must be an array.")
    else:
        for i, f in enumerate(findings):
            if not isinstance(f, dict) or set(f.keys()) != {"title", "severity", "cvss_score", "status", "remediation_due_date"}:
                fixes.append(f"FIX: findings[{i}] must have exactly title, severity, cvss_score, status, remediation_due_date.")
                continue
            if f["severity"] not in SEVERITIES:
                fixes.append(f"FIX: findings[{i}].severity must be one of the five enum values.")
            if f["status"] not in STATUSES:
                fixes.append(f"FIX: findings[{i}].status must be one of open, remediated, accepted, retest_pending.")
            if not isinstance(f["cvss_score"], (int, float)) or isinstance(f["cvss_score"], bool):
                fixes.append(f"FIX: findings[{i}].cvss_score must be a number.")
            if not isinstance(f["remediation_due_date"], str) or not DATE_RE.match(f["remediation_due_date"]):
                fixes.append(f"FIX: findings[{i}].remediation_due_date must be YYYY-MM-DD.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj = json.loads(output.strip())
    exp = case["expected"]
    for k in ("client_name", "target_name", "tester_name", "test_end_date"):
        if type(obj[k]) is not str or obj[k] != exp[k]:
            errors.append(f"FAIL: {k} mismatch.")
    if obj["severity_counts"] != exp["severity_counts"]:
        errors.append("FAIL: severity_counts mismatch.")
    if len(obj["findings"]) != len(exp["findings"]):
        errors.append("FAIL: findings count mismatch.")
    else:
        for i, (a, b) in enumerate(zip(obj["findings"], exp["findings"])):
            for k in ("title", "severity", "status", "remediation_due_date"):
                if type(a[k]) is not str or a[k] != b[k]:
                    errors.append(f"FAIL: findings[{i}].{k} mismatch.")
            if type(a["cvss_score"]) not in (int, float) or abs(float(a["cvss_score"]) - float(b["cvss_score"])) > 1e-9:
                errors.append(f"FAIL: findings[{i}].cvss_score mismatch.")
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
