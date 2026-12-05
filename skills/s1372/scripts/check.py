#!/usr/bin/env python3
"""Two-layer checker for s1372 (plating setups from a production schedule)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ENUMS = {
    "line": ["line_1", "line_2", "line_3"],
    "pretreatment": ["acid_pickle", "alkaline_clean", "zincate", "etch_catalyze"],
    "rack_type": ["barrel", "rack"],
    "setup_change": ["initial_setup", "same_line", "line_change"],
}
JOB_KEYS = ["job_no", "line", "pretreatment", "rack_type", "loads", "minutes_per_load", "setup_change"]


def _parse(output: str):
    s = output.strip()
    s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
    s = re.sub(r"\s*```$", "", s)
    try:
        return json.loads(s)
    except Exception:
        return None


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    data = _parse(output)
    if not isinstance(data, dict):
        return ["FIX: Reply must be exactly one JSON object, no extra words."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if set(data.keys()) != {"schedule_no", "jobs"}:
        fixes.append("FIX: Top-level keys must be exactly schedule_no and jobs.")
        return fixes
    sn = data["schedule_no"]
    if not isinstance(sn, str) or sn not in text:
        fixes.append("FIX: schedule_no must be copied exactly from the schedule header.")
    jobs = data["jobs"]
    if not isinstance(jobs, list) or not jobs:
        fixes.append("FIX: jobs must be a non-empty list, one entry per schedule row.")
        return fixes
    prev = None
    for i, j in enumerate(jobs):
        tag = "jobs[%d]" % i
        if not isinstance(j, dict) or set(j.keys()) != set(JOB_KEYS):
            fixes.append("FIX: %s must have exactly these keys: %s." % (tag, ", ".join(JOB_KEYS)))
            prev = None
            continue
        if not isinstance(j["job_no"], str) or j["job_no"] not in text:
            fixes.append("FIX: %s job_no must be copied exactly from the schedule." % tag)
        for k, allowed in ENUMS.items():
            if j[k] not in allowed or not isinstance(j[k], str):
                fixes.append("FIX: %s %s must be one of %s." % (tag, k, allowed))
        for k in ("loads", "minutes_per_load"):
            if not _is_int(j[k]) or j[k] < 1:
                fixes.append("FIX: %s %s must be a whole number of at least 1." % (tag, k))
        if j["line"] in ENUMS["line"] and j["setup_change"] in ENUMS["setup_change"]:
            if i == 0:
                want = "initial_setup"
            elif prev == j["line"]:
                want = "same_line"
            else:
                want = "line_change"
            if prev is not None or i == 0:
                if j["setup_change"] != want:
                    fixes.append("FIX: %s setup_change should be %s (compare its line with the previous job's line)." % (tag, want))
        prev = j["line"] if isinstance(j["line"], str) else None
    return fixes


def _diff(path: str, got: Any, exp: Any, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _diff(path + "." + k, got[k], exp[k], errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (g, e) in enumerate(zip(got, exp)):
            _diff("%s[%d]" % (path, i), g, e, errs)
    elif isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s is wrong." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s is wrong (expected %s)." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s is wrong." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s is wrong (expected %r)." % (path, exp))
    else:
        if got != exp:
            errs.append("FAIL: %s is wrong." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    data = _parse(output)
    if data is None:
        return errors or ["FAIL: output is not valid JSON."]
    _diff("$", data, case["expected"], errors)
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
