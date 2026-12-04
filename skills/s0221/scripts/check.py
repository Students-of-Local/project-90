#!/usr/bin/env python3
"""Two-layer checker for the audit findings report (s0221).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

SEV = ("no_exception", "low", "medium", "high")
CAUSES = ("training", "system", "policy_gap", "oversight", "override", "none_noted")
RESP = ("agreed", "partially_agreed", "disagreed", "no_response")
STATUS = ("closed", "open_unresolved", "open_in_remediation")
RECS = ("train_staff", "enforce_system_control", "document_procedure", "add_supervisory_review", "restrict_and_monitor_overrides", "no_action")
REC_BY_CAUSE = {
    "training": "train_staff",
    "system": "enforce_system_control",
    "policy_gap": "document_procedure",
    "oversight": "add_supervisory_review",
    "override": "restrict_and_monitor_overrides",
}
OPINIONS = ("effective", "effective_with_exceptions", "ineffective")
AGG = ("below_materiality", "at_or_above_materiality")

TOP_SPEC = {
    "entity": "text",
    "audit_period": "text",
    "report_date": "date",
    "management_response_due": "date",
    "follow_up_date": "date",
    "findings": "list",
    "total_exceptions": "int",
    "total_projected_misstatement": "int",
    "high_count": "int",
    "medium_count": "int",
    "low_count": "int",
    "clean_count": "int",
    "open_items": "int",
    "aggregate_vs_materiality": ("enum", AGG),
    "overall_opinion": ("enum", OPINIONS),
}
FIND_SPEC = {
    "control_ref": "text",
    "area": "text",
    "condition": "text",
    "criteria": "text",
    "cause": ("enum", CAUSES),
    "exceptions": "int",
    "exception_rate_pct": "pct",
    "projected_misstatement": "int",
    "severity": ("enum", SEV),
    "recommendation": ("enum", RECS),
    "management_response": ("enum", RESP),
    "status": ("enum", STATUS),
}


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _parse_date(v: Any):
    if not isinstance(v, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", v):
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        return None


def _kind_ok(kind: Any, v: Any) -> bool:
    if kind == "text":
        return isinstance(v, str)
    if kind == "date":
        return _parse_date(v) is not None
    if kind == "int":
        return _isint(v) and v >= 0
    if kind == "pct":
        return _isnum(v) and 0 <= v <= 100
    if kind == "list":
        return isinstance(v, list) and len(v) > 0
    if isinstance(kind, tuple):
        return isinstance(v, str) and v in kind[1]
    return False


def _kind_name(kind: Any) -> str:
    if isinstance(kind, tuple):
        return "one of " + ", ".join(kind[1])
    return {"text": "a string", "date": "a real date YYYY-MM-DD", "int": "a whole number >= 0",
            "pct": "a number from 0 to 100", "list": "a non-empty array"}[kind]


def _shape(obj: dict, spec: dict, where: str) -> list[str]:
    fixes = []
    for k in spec:
        if k not in obj:
            fixes.append(f"FIX: {where}: missing key \"{k}\".")
        elif not _kind_ok(spec[k], obj[k]):
            fixes.append(f"FIX: {where}: \"{k}\" must be {_kind_name(spec[k])}.")
    for k in obj:
        if k not in spec:
            fixes.append(f"FIX: {where}: remove unknown key \"{k}\".")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        obj = json.loads(output.strip())
    except ValueError as e:
        return ["FIX: Output must be exactly one JSON object, no ``` fences or extra text (" + str(e)[:60] + ")."]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    fixes = _shape(obj, TOP_SPEC, "report")
    findings = obj.get("findings")
    if isinstance(findings, list):
        for i, f in enumerate(findings):
            if not isinstance(f, dict):
                fixes.append(f"FIX: findings[{i}] must be an object.")
            else:
                fixes += _shape(f, FIND_SPEC, f"findings[{i}]")
    if fixes:
        return fixes

    src = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    for k in ("entity", "audit_period", "report_date"):
        if obj[k] not in src:
            fixes.append(f"FIX: \"{k}\" must be copied exactly from the input (got {obj[k]!r}).")
    rd = _parse_date(obj["report_date"])
    if _parse_date(obj["management_response_due"]) != rd + timedelta(days=30):
        fixes.append("FIX: management_response_due must be report_date plus 30 calendar days.")
    if _parse_date(obj["follow_up_date"]) != rd + timedelta(days=90):
        fixes.append("FIX: follow_up_date must be report_date plus 90 calendar days.")

    counts = {s: 0 for s in SEV}
    tex = 0
    tproj = 0
    opened = 0
    for i, f in enumerate(findings):
        w = f"findings[{i}]"
        for k in ("control_ref", "area", "condition", "criteria"):
            if f[k] not in src:
                fixes.append(f"FIX: {w}.{k} must be copied exactly from the input (got {f[k]!r}).")
        sev = f["severity"]
        counts[sev] += 1
        tex += int(f["exceptions"])
        tproj += int(f["projected_misstatement"])
        if (int(f["exceptions"]) == 0) != (sev == "no_exception"):
            fixes.append(f"FIX: {w}: severity is no_exception exactly when exceptions is 0.")
        if int(f["exceptions"]) > 0 and f["exception_rate_pct"] >= 10 and sev in ("low", "no_exception"):
            fixes.append(f"FIX: {w}: rate of 10.0 or more means severity medium or high.")
        if int(f["exceptions"]) == 0 and (f["projected_misstatement"] != 0 or f["exception_rate_pct"] != 0):
            fixes.append(f"FIX: {w}: 0 exceptions means rate 0.0 and projected 0.")
        if sev == "no_exception":
            want_rec = "no_action"
            want_status = "closed"
        else:
            want_rec = REC_BY_CAUSE.get(f["cause"], "no_action")
            want_status = "open_unresolved" if f["management_response"] in ("disagreed", "no_response") else "open_in_remediation"
        if f["recommendation"] != want_rec:
            fixes.append(f"FIX: {w}: recommendation for cause {f['cause']} and severity {sev} must be {want_rec}.")
        if f["status"] != want_status:
            fixes.append(f"FIX: {w}: status must be {want_status}.")
        if want_status != "closed":
            opened += 1
    if obj["total_exceptions"] != tex:
        fixes.append(f"FIX: total_exceptions must be the sum of exceptions ({tex}).")
    if obj["total_projected_misstatement"] != tproj:
        fixes.append(f"FIX: total_projected_misstatement must be the sum of projected_misstatement ({tproj}).")
    for key, sv in (("high_count", "high"), ("medium_count", "medium"), ("low_count", "low"), ("clean_count", "no_exception")):
        if obj[key] != counts[sv]:
            fixes.append(f"FIX: {key} must be {counts[sv]} (number of findings with severity {sv}).")
    if obj["open_items"] != opened:
        fixes.append(f"FIX: open_items must be {opened} (findings whose status is not closed).")
    if counts["high"] >= 1:
        op = "ineffective"
    elif counts["medium"] + counts["low"] >= 1:
        op = "effective_with_exceptions"
    else:
        op = "effective"
    if obj["overall_opinion"] != op:
        fixes.append(f"FIX: overall_opinion must be {op} for these severities.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} must be an object.")
            return
        for k in exp:
            if k not in got:
                errs.append(f"FAIL: {path}.{k} missing.")
            else:
                _cmp(exp[k], got[k], f"{path}.{k}", errs)
        for k in got:
            if k not in exp:
                errs.append(f"FAIL: {path}.{k} unexpected.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} must be an array of {len(exp)} items.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, int):
        if not _isint(got) or int(got) != exp:
            errs.append(f"FAIL: {path} expected {exp}, got {got!r}.")
    elif isinstance(exp, float):
        if not _isnum(got) or abs(got - exp) > 1e-6:
            errs.append(f"FAIL: {path} expected {exp}, got {got!r}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}, got {got!r}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got = json.loads(output.strip())
    _cmp(case["expected"], got, "answer", errors)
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
