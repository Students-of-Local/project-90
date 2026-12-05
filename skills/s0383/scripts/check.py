#!/usr/bin/env python3
"""Two-layer checker for the s0383 load study report."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP = ["project_name", "study_type", "circuits", "total_rated_amps",
       "total_projected_amps", "overloaded_count", "recommendation"]
ROW = ["circuit_id", "projected_amps", "utilization_percent", "status"]


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _isint(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == int(v)


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception:
        return None, "FIX: Output must be one raw JSON object only, no ``` fences, no extra text."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    if set(obj.keys()) != set(TOP):
        fixes.append("FIX: Keys must be exactly: " + ", ".join(TOP))
        return fixes
    if not isinstance(obj["project_name"], str):
        fixes.append("FIX: project_name must be a string.")
    if obj["study_type"] not in ("existing", "potential"):
        fixes.append("FIX: study_type must be existing or potential.")
    if obj["recommendation"] not in ("no_action", "monitor", "upgrade"):
        fixes.append("FIX: recommendation must be no_action, monitor or upgrade.")
    if not _isint(obj["total_rated_amps"]):
        fixes.append("FIX: total_rated_amps must be a whole number.")
    if not _isnum(obj["total_projected_amps"]):
        fixes.append("FIX: total_projected_amps must be a number.")
    if not _isint(obj["overloaded_count"]):
        fixes.append("FIX: overloaded_count must be a whole number.")
    rows = obj["circuits"]
    if not isinstance(rows, list) or not rows:
        fixes.append("FIX: circuits must be a non-empty list.")
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if isinstance(obj["project_name"], str) and obj["project_name"] not in text:
        fixes.append("FIX: project_name must be copied exactly from the input.")
    n_over = n_watch = 0
    tot = 0.0
    for i, r in enumerate(rows):
        if not isinstance(r, dict) or set(r.keys()) != set(ROW):
            fixes.append(f"FIX: circuits[{i}] keys must be exactly: " + ", ".join(ROW))
            continue
        if not isinstance(r["circuit_id"], str) or r["circuit_id"] not in text:
            fixes.append(f"FIX: circuits[{i}].circuit_id must be copied exactly from the input.")
        if not _isnum(r["projected_amps"]) or not _isnum(r["utilization_percent"]):
            fixes.append(f"FIX: circuits[{i}] projected_amps and utilization_percent must be numbers.")
            continue
        u = r["utilization_percent"]
        want = "overloaded" if u > 100 else ("watch" if u > 80 else "ok")
        if r["status"] != want:
            fixes.append(f"FIX: circuits[{i}] status for utilization {u} must be {want} (ok <=80, watch >80 to 100, overloaded >100).")
        n_over += want == "overloaded"
        n_watch += want == "watch"
        tot += r["projected_amps"]
    if _isnum(obj["total_projected_amps"]) and abs(tot - obj["total_projected_amps"]) > 0.051:
        fixes.append("FIX: total_projected_amps must equal the sum of circuits projected_amps.")
    if _isint(obj["overloaded_count"]) and obj["overloaded_count"] != n_over:
        fixes.append("FIX: overloaded_count must equal the number of circuits with status overloaded.")
    rec = "upgrade" if n_over else ("monitor" if n_watch else "no_action")
    if obj["recommendation"] != rec:
        fixes.append(f"FIX: recommendation should be {rec} for these statuses.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if got is not exp:
            errs.append(f"FAIL: {path} wrong.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, int):
        if not _isint(got) or int(got) != exp:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, float):
        if not _isnum(got) or abs(got - exp) > 0.001:
            errs.append(f"FAIL: {path} expected {exp}.")
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} keys wrong.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} list length wrong.")
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _cmp(a, b, f"{path}[{i}]", errs)
    elif got != exp:
        errs.append(f"FAIL: {path} wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    got, _ = _parse(output)
    _cmp(case["expected"], got, "$", errors)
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
