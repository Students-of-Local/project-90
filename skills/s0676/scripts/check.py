#!/usr/bin/env python3
"""Two-layer checker for s0676 (reading-list bibliography).

Layer 1 check_runtime: input + answer only, returns FIX: lines.
Layer 2 check_grade: runtime checks + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

KINDS = ("primary_source", "secondary_source", "reference_work")
KIND_RANK = {k: i for i, k in enumerate(KINDS)}
DECISIONS = ("include", "exclude")
REASONS = ("ok", "wrong_topic", "wrong_level", "too_long", "too_old", "unavailable")
TOP_KEYS = {"included_count", "entries"}
ENTRY_KEYS = {"author", "title", "kind", "decision", "reason", "order"}


def _parse(output: str):
    text = (output or "").strip()
    if not text:
        return None, "FIX: Output is empty. Reply with one JSON object."
    m = re.match(r"^```[a-zA-Z]*\s*\n(.*?)\n?```\s*$", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with only the JSON object."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: The answer must be a JSON object with keys included_count and entries."]
    if set(data.keys()) != TOP_KEYS:
        return ["FIX: The top-level keys must be exactly included_count and entries."]
    entries = data["entries"]
    if not isinstance(entries, list):
        return ["FIX: entries must be a list."]
    if not _is_int(data["included_count"]):
        fixes.append("FIX: included_count must be a whole number.")
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    inc = []
    for n, e in enumerate(entries, 1):
        tag = "entries[%d]" % n
        if not isinstance(e, dict):
            fixes.append("FIX: %s must be an object." % tag)
            continue
        if set(e.keys()) != ENTRY_KEYS:
            fixes.append("FIX: %s must have exactly the keys author, title, kind, decision, reason, order." % tag)
            continue
        for k in ("author", "title"):
            if not isinstance(e[k], str):
                fixes.append("FIX: %s.%s must be a string." % (tag, k))
            elif e[k] not in text:
                fixes.append("FIX: %s.%s '%s' is not written that way in the input; copy it exactly." % (tag, k, e[k]))
        for k, allowed in (("kind", KINDS), ("decision", DECISIONS), ("reason", REASONS)):
            if e[k] not in allowed or not isinstance(e[k], str):
                fixes.append("FIX: %s.%s must be one of %s." % (tag, k, ", ".join(allowed)))
        if not _is_int(e["order"]):
            fixes.append("FIX: %s.order must be a whole number." % tag)
            continue
        if e["decision"] == "include":
            if e["reason"] != "ok":
                fixes.append("FIX: %s is include, so its reason must be ok." % tag)
            if e["order"] < 1:
                fixes.append("FIX: %s is include, so its order must be 1 or more." % tag)
            inc.append(e)
        elif e["decision"] == "exclude":
            if e["reason"] == "ok":
                fixes.append("FIX: %s is exclude, so its reason cannot be ok." % tag)
            if e["order"] != 0:
                fixes.append("FIX: %s is exclude, so its order must be 0." % tag)
    if fixes:
        return fixes
    if _is_int(data["included_count"]) and int(data["included_count"]) != len(inc):
        fixes.append("FIX: included_count is %s but %d entries are include." % (data["included_count"], len(inc)))
    orders = sorted(int(e["order"]) for e in inc)
    if orders != list(range(1, len(inc) + 1)):
        fixes.append("FIX: order numbers of included entries must be exactly 1, 2, 3, ... with no gaps or repeats.")
    else:
        ranked = sorted(inc, key=lambda e: int(e["order"]))
        for a, b in zip(ranked, ranked[1:]):
            ka, kb = KIND_RANK.get(a["kind"], 9), KIND_RANK.get(b["kind"], 9)
            if ka > kb or (ka == kb and a["author"].lower() > b["author"].lower()):
                fixes.append("FIX: order must go primary_source, then secondary_source, then reference_work, and by author surname A to Z inside each kind.")
                break
    return fixes


def _diff(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s differs." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s should be %s." % (path, exp))
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s should be %s." % (path, exp))
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s should be '%s'." % (path, exp))
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d items." % (path, len(exp)))
            return
        for i, (a, b) in enumerate(zip(exp, got)):
            _diff(a, b, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s has the wrong keys." % path)
            return
        for k in exp:
            _diff(exp[k], got[k], "%s.%s" % (path, k), errs)
    else:
        if got != exp:
            errs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    data, _ = _parse(output)
    errs: list[str] = []
    _diff(case["expected"], data, "answer", errs)
    return errors + errs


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
