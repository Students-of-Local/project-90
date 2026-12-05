#!/usr/bin/env python3
"""Two-layer checker for s0427 (robot program/parameter back-up plan).

Layer 1 (runtime): sees only the input text and the candidate output.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

KEYS = ["robot", "backup_date", "mode", "items", "programs_backed_up", "parameters_backed_up"]
ITEM_KEYS = ["file", "kind", "action"]
MODES = ("full", "incremental")
KINDS = ("program", "parameter")
ACTIONS = ("back_up", "skip")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse(output: Any) -> tuple[Any, str | None]:
    if not isinstance(output, str):
        return None, "output is not text"
    s = output.strip()
    if not s:
        return None, "output is empty"
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    try:
        return json.loads(s), None
    except ValueError as exc:
        return None, "output is not valid JSON (%s)" % exc


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v.is_integer()


def _valid_date(s: Any) -> bool:
    if not isinstance(s, str) or not DATE_RE.match(s):
        return False
    try:
        datetime.date.fromisoformat(s)
    except ValueError:
        return False
    return True


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    obj, err = _parse(output)
    if err:
        return ["FIX: " + err + ". Reply with one JSON object only."]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for k in KEYS:
        if k not in obj:
            fixes.append("FIX: Missing key `%s`." % k)
    for k in obj:
        if k not in KEYS:
            fixes.append("FIX: Remove unknown key `%s`." % k)
    if fixes:
        return fixes
    if not isinstance(obj["robot"], str) or obj["robot"] not in text:
        fixes.append("FIX: `robot` must be the robot name copied exactly from the input.")
    if not _valid_date(obj["backup_date"]):
        fixes.append("FIX: `backup_date` must be a real date written YYYY-MM-DD.")
    elif obj["backup_date"] not in text:
        fixes.append("FIX: `backup_date` must be the back-up date written in the input.")
    if obj["mode"] not in MODES:
        fixes.append("FIX: `mode` must be `full` or `incremental`.")
    items = obj["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: `items` must be a non-empty list with one entry per file.")
        return fixes
    progs = 0
    params = 0
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            fixes.append("FIX: items[%d] must be an object." % i)
            continue
        for k in ITEM_KEYS:
            if k not in it:
                fixes.append("FIX: items[%d] is missing `%s`." % (i, k))
        for k in it:
            if k not in ITEM_KEYS:
                fixes.append("FIX: items[%d] has unknown key `%s`." % (i, k))
        if any(k not in it for k in ITEM_KEYS):
            continue
        if not isinstance(it["file"], str) or it["file"] not in text:
            fixes.append("FIX: items[%d].file must be a file name copied exactly from the input." % i)
        if it["kind"] not in KINDS:
            fixes.append("FIX: items[%d].kind must be `program` or `parameter`." % i)
        if it["action"] not in ACTIONS:
            fixes.append("FIX: items[%d].action must be `back_up` or `skip`." % i)
        if obj["mode"] == "full" and it["action"] == "skip":
            fixes.append("FIX: items[%d] is `skip` but a full back-up copies every file." % i)
        if it["action"] == "back_up":
            if it["kind"] == "program":
                progs += 1
            elif it["kind"] == "parameter":
                params += 1
    if not _is_int(obj["programs_backed_up"]) or obj["programs_backed_up"] != progs:
        fixes.append("FIX: `programs_backed_up` must equal the number of program items with action back_up (%d)." % progs)
    if not _is_int(obj["parameters_backed_up"]) or obj["parameters_backed_up"] != params:
        fixes.append("FIX: `parameters_backed_up` must equal the number of parameter items with action back_up (%d)." % params)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, int):
        if not _is_int(got) or got != exp:
            errs.append("FAIL: %s should be the integer %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or not math.isfinite(got) or abs(got - exp) > 1e-6:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s should be %r." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d entries." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got) != set(exp):
            errs.append("FAIL: %s should be an object with keys %s." % (path, sorted(exp)))
            return
        for k in exp:
            _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
    elif exp is None:
        if got is not None:
            errs.append("FAIL: %s should be null." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    obj, err = _parse(output)
    if err:
        errors.append("FAIL: " + err)
        return errors
    _cmp(expected, obj, "$", errors)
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
