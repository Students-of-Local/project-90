#!/usr/bin/env python3
"""Two-layer checker for s0656 (outside-reading bibliography)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ("include", "exclude_level", "exclude_format", "exclude_year",
             "exclude_unavailable", "exclude_limit")


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    return json.dumps(case_input, ensure_ascii=False)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _parse(output: str):
    try:
        return json.loads(output), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with one JSON object only, no ``` fences, no extra words."


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object with keys course and entries."]
    if set(data.keys()) != {"course", "entries"}:
        return ["FIX: Top level keys must be exactly course and entries."]
    src = _text(case_input)
    if not isinstance(data["course"], str) or data["course"] not in src:
        fixes.append("FIX: course must be the course code copied exactly from the input.")
    entries = data["entries"]
    if not isinstance(entries, list) or not entries:
        fixes.append("FIX: entries must be a non-empty list with one object per candidate source.")
        return fixes
    included = []
    for n, e in enumerate(entries, 1):
        if not isinstance(e, dict) or set(e.keys()) != {"author", "title", "decision", "position"}:
            fixes.append("FIX: entry %d must have exactly author, title, decision, position." % n)
            continue
        if not isinstance(e["author"], str) or e["author"] not in src:
            fixes.append("FIX: entry %d author must be copied exactly from the input." % n)
        if not isinstance(e["title"], str) or e["title"] not in src:
            fixes.append("FIX: entry %d title must be copied exactly from the input." % n)
        if e["decision"] not in DECISIONS:
            fixes.append("FIX: entry %d decision must be one of %s." % (n, ", ".join(DECISIONS)))
            continue
        if not _is_int(e["position"]):
            fixes.append("FIX: entry %d position must be a whole number." % n)
            continue
        pos = int(e["position"])
        if e["decision"] == "include":
            if pos < 1:
                fixes.append("FIX: entry %d is included so position must be 1 or more." % n)
            else:
                included.append((pos, str(e["author"]).casefold(), n))
        elif pos != 0:
            fixes.append("FIX: entry %d is not included so position must be 0." % n)
    if included:
        positions = sorted(p for p, _, _ in included)
        if positions != list(range(1, len(positions) + 1)):
            fixes.append("FIX: included positions must be 1, 2, 3 ... with no gaps or repeats.")
        ordered = sorted(included)
        for a, b in zip(ordered, ordered[1:]):
            if a[1] > b[1]:
                fixes.append("FIX: included entries must be in A to Z order of author by position.")
                break
    return fixes


def _same(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: %s keys differ from expected." % path)
            return
        for k in exp:
            _same(exp[k], got[k], path + "." + k, errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _same(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, int) or (isinstance(exp, float) and exp.is_integer()):
        if not _is_int(got) or int(got) != int(exp):
            errs.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s expected %r." % (path, exp))
    else:
        if got != exp:
            errs.append("FAIL: %s expected %r." % (path, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    data, err = _parse(output)
    if err:
        return [err]
    errs: list[str] = []
    _same(expected, data, "answer", errs)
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
