#!/usr/bin/env python3
"""Two-layer checker for s0390 (drawing + inspection report verdict)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KEYS = ["part_number", "revision", "report_no", "units", "features",
        "out_of_tolerance_count", "critical_out_count", "disposition"]
FKEYS = ["id", "criticality", "deviation", "status"]
INT_KEYS = {"out_of_tolerance_count", "critical_out_count"}
UNITS = {"mm", "in"}
CRIT = {"critical", "minor"}
STATUS = {"in_tolerance", "over_limit", "under_limit"}
DISP = {"accept", "review", "reject"}
TOL = 2e-5


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def _parse(output: str):
    s = output.strip()
    if s.startswith("```") and s.endswith("```") and len(s) > 6:
        lines = s.split("\n")
        if len(lines) >= 3:
            s = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(s), None
    except Exception:
        return None, "Output is not valid JSON. Reply with one JSON object and nothing else."


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with the JSON object."]
    obj, err = _parse(output)
    if err:
        return ["FIX: " + err]
    if not isinstance(obj, dict):
        return ["FIX: The top level must be a JSON object."]
    fixes: list[str] = []
    missing = [k for k in KEYS if k not in obj]
    extra = [k for k in obj if k not in KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing))
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra))
    if missing or extra:
        return fixes
    text = _text(case_input)
    for k in ("part_number", "revision", "report_no"):
        v = obj[k]
        if not isinstance(v, str) or not v:
            fixes.append(f"FIX: {k} must be a non-empty string copied from the input.")
        elif v not in text:
            fixes.append(f"FIX: {k} '{v}' does not appear in the input. Copy it exactly.")
    if obj["units"] not in UNITS or not isinstance(obj["units"], str):
        fixes.append("FIX: units must be \"mm\" or \"in\".")
    feats = obj["features"]
    out_n = 0
    crit_out = 0
    rows_ok = isinstance(feats, list) and len(feats) > 0
    if not rows_ok:
        fixes.append("FIX: features must be a non-empty list.")
        feats = []
    for i, r in enumerate(feats):
        tag = f"features[{i}]"
        if not isinstance(r, dict) or set(r.keys()) != set(FKEYS):
            fixes.append(f"FIX: {tag} must have exactly the keys id, criticality, deviation, status.")
            rows_ok = False
            continue
        if not isinstance(r["id"], str) or r["id"] not in text:
            fixes.append(f"FIX: {tag}.id must be a feature ID copied exactly from the input.")
        if not isinstance(r["criticality"], str) or r["criticality"] not in CRIT:
            fixes.append(f"FIX: {tag}.criticality must be \"critical\" or \"minor\".")
        if not _isnum(r["deviation"]):
            fixes.append(f"FIX: {tag}.deviation must be a number (not text).")
        if not isinstance(r["status"], str) or r["status"] not in STATUS:
            fixes.append(f"FIX: {tag}.status must be in_tolerance, over_limit or under_limit.")
            rows_ok = False
            continue
        if _isnum(r["deviation"]):
            if r["status"] == "over_limit" and r["deviation"] < 0:
                fixes.append(f"FIX: {tag} is over_limit so deviation (measured - nominal) cannot be negative.")
            if r["status"] == "under_limit" and r["deviation"] > 0:
                fixes.append(f"FIX: {tag} is under_limit so deviation (measured - nominal) cannot be positive.")
        if r["status"] != "in_tolerance":
            out_n += 1
            if r["criticality"] == "critical":
                crit_out += 1
    if not _isint(obj["out_of_tolerance_count"]):
        fixes.append("FIX: out_of_tolerance_count must be an integer.")
    elif rows_ok and int(obj["out_of_tolerance_count"]) != out_n:
        fixes.append(f"FIX: out_of_tolerance_count should be {out_n} (features whose status is not in_tolerance).")
    if not _isint(obj["critical_out_count"]):
        fixes.append("FIX: critical_out_count must be an integer.")
    elif rows_ok and int(obj["critical_out_count"]) != crit_out:
        fixes.append(f"FIX: critical_out_count should be {crit_out} (critical features that are out).")
    if not isinstance(obj["disposition"], str) or obj["disposition"] not in DISP:
        fixes.append("FIX: disposition must be accept, review or reject.")
    elif rows_ok:
        want = "reject" if crit_out else ("review" if out_n else "accept")
        if obj["disposition"] != want:
            fixes.append(f"FIX: disposition should be {want} for these statuses.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append(f"FAIL: {path} should be an object.")
            return
        if set(exp) != set(got):
            errs.append(f"FAIL: {path} has the wrong keys.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append(f"FAIL: {path} differs.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} differs from expected.")
    elif isinstance(exp, (int, float)):
        key = path.rsplit(".", 1)[-1]
        if key in INT_KEYS:
            if not _isint(got) or int(got) != int(exp):
                errs.append(f"FAIL: {path} differs from expected.")
        else:
            if not _isnum(got) or abs(float(got) - float(exp)) > TOL:
                errs.append(f"FAIL: {path} differs from expected.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return ["FAIL: " + err]
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer unreadable."]
    errs: list[str] = []
    _cmp(exp, obj, "answer", errs)
    return errs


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
