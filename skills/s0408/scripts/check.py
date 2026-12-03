#!/usr/bin/env python3
"""Two-layer checker for s0408 (shift work-assignment check).

Layer 1 (runtime): sees only the input and the candidate output; prints FIX: lines.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("run_as_planned", "reassign_to_top_worker", "reschedule")
KEYS = {"job_id", "required_minutes", "available_minutes", "decision"}


def _parse(output: str) -> Any:
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    return json.loads(s)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v) and v == int(v)
    return False


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    try:
        obj = _parse(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with one JSON object only, no extra text."]
    if not isinstance(obj, dict) or set(obj.keys()) != {"jobs"}:
        return ['FIX: Output must be an object with exactly one key, "jobs".']
    jobs = obj["jobs"]
    if not isinstance(jobs, list) or not jobs:
        return ['FIX: "jobs" must be a non-empty list with one entry per scheduled job.']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for i, item in enumerate(jobs):
        tag = f"jobs[{i}]"
        if not isinstance(item, dict):
            fixes.append(f"FIX: {tag} must be an object.")
            continue
        if set(item.keys()) != KEYS:
            fixes.append(f"FIX: {tag} must have exactly the keys job_id, required_minutes, available_minutes, decision.")
            continue
        if not isinstance(item["job_id"], str):
            fixes.append(f"FIX: {tag}.job_id must be a string.")
        elif item["job_id"] not in text:
            fixes.append(f"FIX: {tag}.job_id '{item['job_id']}' is not in the input; copy the job number exactly.")
        ok = True
        for k in ("required_minutes", "available_minutes"):
            if not _is_int(item[k]):
                fixes.append(f"FIX: {tag}.{k} must be a whole number (no quotes, no decimals).")
                ok = False
            elif item[k] < 0:
                fixes.append(f"FIX: {tag}.{k} must not be negative (use 0).")
                ok = False
        dec = item["decision"]
        if not isinstance(dec, str) or dec not in DECISIONS:
            fixes.append(f"FIX: {tag}.decision must be one of run_as_planned, reassign_to_top_worker, reschedule.")
            continue
        if ok:
            req, av = item["required_minutes"], item["available_minutes"]
            if req <= av and dec != "run_as_planned":
                fixes.append(f"FIX: {tag}: required_minutes {req} <= available_minutes {av}, so decision must be run_as_planned.")
            if req > av and dec == "run_as_planned":
                fixes.append(f"FIX: {tag}: required_minutes {req} > available_minutes {av}, so decision cannot be run_as_planned.")
    return fixes


def _compare(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or not math.isfinite(got) or abs(got - exp) > 1e-9:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} expected a list of length {len(exp)}.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _compare(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} expected keys {sorted(exp.keys())}.")
            return
        for k in exp:
            _compare(exp[k], got[k], f"{path}.{k}", errs)
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    try:
        got = _parse(output)
    except Exception:
        errors.append("FAIL: output is not parseable JSON.")
        return errors
    _compare(expected, got, "$", errors)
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
