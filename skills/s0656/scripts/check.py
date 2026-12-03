#!/usr/bin/env python3
"""Two-layer checker for s0656 (outside-reading bibliography)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ["include", "exclude_type", "exclude_topic", "exclude_year", "exclude_duplicate"]
ASSIGNMENTS = ["required", "recommended", "none"]


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (%s). Reply with one JSON object only." % err]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object with keys course and entries."]
    fixes: list[str] = []
    if set(data.keys()) != {"course", "entries"}:
        return ["FIX: Top-level keys must be exactly course and entries."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    course = data["course"]
    if not isinstance(course, str) or not course or course not in text:
        fixes.append("FIX: course must be the course code copied exactly from the input (e.g. EDU 540).")
    entries = data["entries"]
    if not isinstance(entries, list) or not entries:
        fixes.append("FIX: entries must be a non-empty list, one object per source.")
        return fixes
    included_positions = []
    included_titles_so_far: list[str] = []
    for n, e in enumerate(entries, 1):
        if not isinstance(e, dict) or set(e.keys()) != {"title", "decision", "assignment", "position"}:
            fixes.append("FIX: entry %d must have exactly title, decision, assignment, position." % n)
            continue
        t, d, a, p = e["title"], e["decision"], e["assignment"], e["position"]
        ok = True
        if not isinstance(t, str) or t not in text:
            fixes.append("FIX: entry %d title must be copied exactly from the input." % n)
            ok = False
        if d not in DECISIONS:
            fixes.append("FIX: entry %d decision must be one of %s." % (n, ", ".join(DECISIONS)))
            ok = False
        if a not in ASSIGNMENTS:
            fixes.append("FIX: entry %d assignment must be one of %s." % (n, ", ".join(ASSIGNMENTS)))
            ok = False
        if not _is_int(p) or p < 0:
            fixes.append("FIX: entry %d position must be a whole number, 0 or more (not text)." % n)
            ok = False
        if not ok:
            continue
        if d == "include":
            if a == "none":
                fixes.append("FIX: entry %d is include so assignment must be required or recommended." % n)
            if int(p) < 1:
                fixes.append("FIX: entry %d is include so position must be 1 or more." % n)
            included_positions.append(int(p))
            included_titles_so_far.append(t)
        else:
            if a != "none":
                fixes.append("FIX: entry %d is not include so assignment must be none." % n)
            if int(p) != 0:
                fixes.append("FIX: entry %d is not include so position must be 0." % n)
            if d == "exclude_duplicate" and t not in included_titles_so_far:
                fixes.append("FIX: entry %d is exclude_duplicate but no earlier included entry has this title." % n)
    if sorted(included_positions) != list(range(1, len(included_positions) + 1)):
        fixes.append("FIX: positions of included entries must be 1, 2, 3, ... with no gaps or repeats.")
    return fixes


def _deep_diff(exp: Any, act: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            out.append("FAIL: %s should be an object." % path)
            return
        if set(exp.keys()) != set(act.keys()):
            out.append("FAIL: %s keys differ from expected." % path)
            return
        for k in exp:
            _deep_diff(exp[k], act[k], path + "." + k, out)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            out.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (x, y) in enumerate(zip(exp, act)):
            _deep_diff(x, y, "%s[%d]" % (path, i), out)
    elif isinstance(exp, bool):
        if act is not exp:
            out.append("FAIL: %s differs." % path)
    elif isinstance(exp, int):
        if not _is_int(act) or int(act) != exp:
            out.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(act, bool) or not isinstance(act, (int, float)) or abs(act - exp) > 1e-9:
            out.append("FAIL: %s expected %r." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            out.append("FAIL: %s expected %r." % (path, exp))
    else:
        if act != exp:
            out.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:  # noqa: BLE001
            pass
    data, err = _parse(output) if isinstance(output, str) else (None, "not text")
    if err is not None:
        errors.append("FAIL: output is not valid JSON.")
        return errors
    _deep_diff(expected, data, "$", errors)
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
