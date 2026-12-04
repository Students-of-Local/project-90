#!/usr/bin/env python3
"""Two-layer checker for s0408 (shift work-assignment plan).

Layer 1 check_runtime: input + answer only, returns FIX: lines.
Layer 2 check_grade: runtime checks + exact comparison with case['expected'].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

JOB_KEYS = ["job_id", "worker", "machine", "slot_minutes", "required_minutes", "overrun_minutes", "action"]
TOP_KEYS = ["jobs", "jobs_needing_action"]
ACTIONS = ["on_plan", "overtime", "reassign"]


def _load(output: str):
    t = output.strip()
    if t.startswith("```"):
        lines = t.split("\n")
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    return json.loads(t)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    try:
        data = _load(output)
    except Exception:
        return ["FIX: Output is not valid JSON. Reply with one JSON object only, no prose, no ``` fences."]
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object with keys jobs and jobs_needing_action."]
    for k in TOP_KEYS:
        if k not in data:
            fixes.append("FIX: Missing top-level key '%s'." % k)
    for k in data:
        if k not in TOP_KEYS:
            fixes.append("FIX: Remove unknown top-level key '%s'." % k)
    jobs = data.get("jobs")
    if "jobs" in data and (not isinstance(jobs, list) or not jobs):
        fixes.append("FIX: 'jobs' must be a non-empty list, one entry per job on the sheet.")
        jobs = None
    if "jobs_needing_action" in data and not _is_int(data["jobs_needing_action"]):
        fixes.append("FIX: 'jobs_needing_action' must be a whole number (not text).")
    if fixes or jobs is None:
        return fixes

    text = _input_text(case_input)
    over_ot: list[int] = []
    over_re: list[int] = []
    needing = 0
    for i, job in enumerate(jobs):
        tag = "Job #%d" % (i + 1)
        if not isinstance(job, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        for k in JOB_KEYS:
            if k not in job:
                fixes.append("FIX: %s is missing key '%s'." % (tag, k))
        for k in job:
            if k not in JOB_KEYS:
                fixes.append("FIX: %s has unknown key '%s'. Remove it." % (tag, k))
        if any(k not in job for k in JOB_KEYS):
            continue
        for k in ("job_id", "worker", "machine"):
            v = job[k]
            if not isinstance(v, str) or not v:
                fixes.append("FIX: %s '%s' must be text copied from the sheet." % (tag, k))
            elif v not in text:
                fixes.append("FIX: %s '%s' value '%s' is not in the input. Copy it exactly, same capital letters." % (tag, k, v))
        okn = True
        for k in ("slot_minutes", "required_minutes", "overrun_minutes"):
            if not _is_int(job[k]):
                fixes.append("FIX: %s '%s' must be a plain whole number." % (tag, k))
                okn = False
        if job["action"] not in ACTIONS:
            fixes.append("FIX: %s action must be one of on_plan, overtime, reassign." % tag)
            continue
        if not okn:
            continue
        slot = int(job["slot_minutes"])
        req = int(job["required_minutes"])
        over = int(job["overrun_minutes"])
        want = max(0, req - slot)
        if over != want:
            fixes.append("FIX: %s overrun_minutes should be required_minutes - slot_minutes = %d (use 0 if negative), not %d." % (tag, want, over))
        act = job["action"]
        if (act == "on_plan") != (over == 0):
            fixes.append("FIX: %s action on_plan is only for overrun_minutes 0; any overrun above 0 is overtime or reassign." % tag)
        if act != "on_plan":
            needing += 1
        if act == "overtime":
            over_ot.append(over)
        elif act == "reassign":
            over_re.append(over)
    if over_ot and over_re and max(over_ot) >= min(over_re):
        fixes.append("FIX: overtime and reassign use one limit: every reassign overrun must be larger than every overtime overrun.")
    if not fixes and _is_int(data["jobs_needing_action"]) and int(data["jobs_needing_action"]) != needing:
        fixes.append("FIX: jobs_needing_action should be %d (count of jobs not on_plan)." % needing)
    return fixes


def _eq(got: Any, exp: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, int):
        if not (_is_int(got) and int(got) == exp):
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, str):
        if not (isinstance(got, str) and got == exp):
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s expected a list of %d items." % (path, len(exp)))
            return
        for i, (g, e) in enumerate(zip(got, exp)):
            _eq(g, e, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s keys differ from expected." % path)
            return
        for k in exp:
            _eq(got[k], exp[k], "%s.%s" % (path, k), errs)
    else:
        if got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    try:
        got = _load(output)
    except Exception:
        errors.append("FAIL: output is not valid JSON.")
        return errors
    _eq(got, expected, "$", errors)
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
