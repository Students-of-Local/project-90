#!/usr/bin/env python3
"""Two-layer checker for s1175 (space availability and assignment)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("assigned", "insufficient_space", "not_operating")
KEYS = ("customer", "decision", "first_space", "last_space", "open_after")
INT_KEYS = ("first_space", "last_space", "open_after")


def _strip(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        lines = t.split("\n")[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        t = "\n".join(lines).strip()
    return t


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return math.isfinite(v) and v == int(v)
    return False


def _parse(output: str):
    try:
        return json.loads(_strip(output)), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with one JSON object only, no extra words."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict) or set(obj.keys()) != {"results"}:
        return ['FIX: Top level must be an object with exactly one key: "results".']
    res = obj["results"]
    if not isinstance(res, list) or not res:
        return ['FIX: "results" must be a non-empty list, one entry per request.']
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    for i, r in enumerate(res, 1):
        tag = "Result %d" % i
        if not isinstance(r, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(r.keys()) != set(KEYS):
            fixes.append("FIX: %s must have exactly the keys %s." % (tag, ", ".join(KEYS)))
            continue
        if not isinstance(r["customer"], str) or r["customer"] not in text:
            fixes.append("FIX: %s customer must be copied exactly from the request list." % tag)
        if r["decision"] not in DECISIONS:
            fixes.append("FIX: %s decision must be one of assigned, insufficient_space, not_operating." % tag)
        bad = False
        for k in INT_KEYS:
            if not _is_int(r[k]) or r[k] < 0:
                fixes.append("FIX: %s %s must be a whole number 0 or more (no quotes)." % (tag, k))
                bad = True
        if bad or r["decision"] not in DECISIONS:
            continue
        if r["decision"] == "assigned":
            if r["first_space"] < 1 or r["last_space"] < r["first_space"]:
                fixes.append("FIX: %s assigned needs first_space >= 1 and last_space >= first_space." % tag)
        else:
            if r["first_space"] != 0 or r["last_space"] != 0:
                fixes.append("FIX: %s not assigned, so first_space and last_space must be 0." % tag)
            if r["decision"] == "not_operating" and r["open_after"] != 0:
                fixes.append("FIX: %s not_operating needs open_after 0." % tag)
    return fixes


def _cmp(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if isinstance(b, dict):
        if not isinstance(a, dict) or set(a.keys()) != set(b.keys()):
            errs.append("FAIL: %s keys differ from expected." % path)
            return
        for k in b:
            _cmp(a[k], b[k], path + "." + k, errs)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            errs.append("FAIL: %s list length differs from expected." % path)
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _cmp(x, y, "%s[%d]" % (path, i), errs)
    elif isinstance(b, bool):
        if not (isinstance(a, bool) and a == b):
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(b, int):
        if not (_is_int(a) and a == b):
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(b, str):
        if not (isinstance(a, str) and a == b):
            errs.append("FAIL: %s differs from expected." % path)
    else:
        if a != b:
            errs.append("FAIL: %s differs from expected." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, err = _parse(output)
    if err:
        return [err]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    errs: list[str] = []
    _cmp(obj, expected, "answer", errs)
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
