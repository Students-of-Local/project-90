#!/usr/bin/env python3
"""Two-layer checker for s0656 (reading-list bibliography)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DECISIONS = ["core", "supplementary", "exclude_duplicate", "exclude_not_scholarly",
             "exclude_too_old", "exclude_unavailable", "exclude_off_topic", "exclude_over_budget"]
KEPT = ("core", "supplementary")
TOP = ["unit_title", "entries", "included_count", "core_count", "total_pages"]
ENTRY = ["author", "title", "venue", "year", "pages", "decision", "week", "rank"]
ENTRY_INT = ["year", "pages", "week", "rank"]


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _parse(output: str):
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    if text.startswith("```"):
        return None, ["FIX: Remove the ``` fences; reply with the bare JSON object only."]
    try:
        return json.loads(text), []
    except Exception as e:  # noqa: BLE001
        return None, ["FIX: Output is not valid JSON (%s). Reply with one JSON object only." % str(e)[:80]]


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _parse(output)
    if fixes:
        return fixes
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    for k in TOP:
        if k not in obj:
            fixes.append("FIX: Missing key '%s'." % k)
    for k in obj:
        if k not in TOP:
            fixes.append("FIX: Unknown key '%s'." % k)
    if fixes:
        return fixes
    if not isinstance(obj["unit_title"], str):
        fixes.append("FIX: unit_title must be a string.")
    for k in ("included_count", "core_count", "total_pages"):
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append("FIX: %s must be a whole number >= 0." % k)
    if not isinstance(obj["entries"], list) or not obj["entries"]:
        fixes.append("FIX: entries must be a non-empty list, one entry per record in export order.")
        return fixes
    kept_ranks = []
    kept_pages = 0
    kept_n = 0
    core_n = 0
    for n, e in enumerate(obj["entries"], 1):
        tag = "entry %d" % n
        if not isinstance(e, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        for k in ENTRY:
            if k not in e:
                fixes.append("FIX: %s is missing '%s'." % (tag, k))
        for k in e:
            if k not in ENTRY:
                fixes.append("FIX: %s has unknown key '%s'." % (tag, k))
        if any(k not in e for k in ENTRY):
            continue
        for k in ("author", "title", "venue", "decision"):
            if not isinstance(e[k], str):
                fixes.append("FIX: %s field %s must be a string." % (tag, k))
        bad_int = False
        for k in ENTRY_INT:
            if not _is_int(e[k]) or e[k] < 0:
                fixes.append("FIX: %s field %s must be a whole number >= 0." % (tag, k))
                bad_int = True
        if isinstance(e["decision"], str) and e["decision"] not in DECISIONS:
            fixes.append("FIX: %s decision '%s' is not one of %s." % (tag, e["decision"], ", ".join(DECISIONS)))
            continue
        if bad_int or not isinstance(e["decision"], str):
            continue
        if e["decision"] in KEPT:
            kept_n += 1
            kept_pages += int(e["pages"])
            kept_ranks.append(int(e["rank"]))
            if e["decision"] == "core":
                core_n += 1
            if int(e["week"]) < 1:
                fixes.append("FIX: %s is kept, so week must be 1 or more." % tag)
            if int(e["rank"]) < 1:
                fixes.append("FIX: %s is kept, so rank must be 1 or more." % tag)
        else:
            if int(e["week"]) != 0 or int(e["rank"]) != 0:
                fixes.append("FIX: %s is excluded, so week and rank must both be 0." % tag)
    if fixes:
        return fixes
    if sorted(kept_ranks) != list(range(1, kept_n + 1)):
        fixes.append("FIX: Ranks of kept entries must be exactly 1..%d with no repeats or gaps." % kept_n)
    if int(obj["included_count"]) != kept_n:
        fixes.append("FIX: included_count should be %d (entries that are core or supplementary)." % kept_n)
    if int(obj["core_count"]) != core_n:
        fixes.append("FIX: core_count should be %d (entries decided core)." % core_n)
    if int(obj["total_pages"]) != kept_pages:
        fixes.append("FIX: total_pages should be %d (sum of pages of kept entries only)." % kept_pages)
    return fixes


def _diff(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if len(out) >= 8:
        return
    if isinstance(exp, bool) or isinstance(got, bool):
        if exp is not got:
            out.append("FAIL: %s differs." % path)
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append("FAIL: %s should be an object." % path)
            return
        if set(exp) != set(got):
            out.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _diff(exp[k], got[k], path + "." + k, out)
        return
    if isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            out.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _diff(a, b, "%s[%d]" % (path, i), out)
        return
    if isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            out.append("FAIL: %s expected %r." % (path, exp))
        return
    if isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            out.append("FAIL: %s expected %r." % (path, exp))
        return
    if not isinstance(got, str) or got != exp:
        out.append("FAIL: %s expected %r." % (path, exp))


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        expected = json.loads(expected)
    got = json.loads(output.strip())
    out: list[str] = []
    _diff(expected, got, "$", out)
    return out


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
