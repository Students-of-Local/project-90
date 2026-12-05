#!/usr/bin/env python3
"""Two-layer checker for s0900 (surveillance log update)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

CATS = {"cheating_suspected", "procedure_violation", "patron_dispute", "medical_safety", "routine_activity"}
PRIOS = {"high", "medium", "low"}
ACTIONS = {"add_to_log", "skip_duplicate"}
CLOSES = {"notify_supervisor", "routine_close"}
TOP_KEYS = {"property", "shift_start_at", "entries", "next_entry_no", "added_count", "high_priority_added", "shift_close"}
ENTRY_KEYS = {"location", "logged_at", "category", "priority", "action", "entry_no"}
DT_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})Z$")


def _parse(output: str):
    s = output.strip()
    if s.startswith("```"):
        lines = s.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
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


def _valid_dt(v: Any) -> bool:
    if not isinstance(v, str):
        return False
    m = DT_RE.match(v)
    if not m:
        return False
    y, mo, d, h, mi, s = [int(x) for x in m.groups()]
    import calendar
    if not (1 <= mo <= 12) or not (1 <= d <= calendar.monthrange(y, mo)[1]):
        return False
    return h < 24 and mi < 60 and s < 60


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with the JSON object."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Output must be one valid JSON object with no extra text."]
    missing = TOP_KEYS - set(obj)
    extra = set(obj) - TOP_KEYS
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(sorted(missing)))
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(sorted(extra)))
    if missing:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    if not isinstance(obj["property"], str) or obj["property"] not in text:
        fixes.append("FIX: property must be copied exactly from the notebook header.")
    if not _valid_dt(obj["shift_start_at"]):
        fixes.append("FIX: shift_start_at must look like 2026-03-14T22:00:00Z.")
    for k in ("next_entry_no", "added_count", "high_priority_added"):
        if not _is_int(obj[k]):
            fixes.append("FIX: %s must be a plain integer." % k)
    if obj["shift_close"] not in CLOSES:
        fixes.append("FIX: shift_close must be notify_supervisor or routine_close.")
    entries = obj["entries"]
    if not isinstance(entries, list) or not entries:
        fixes.append("FIX: entries must be a non-empty list, one item per new note.")
        return fixes
    adds = []
    for n, e in enumerate(entries, 1):
        if not isinstance(e, dict) or set(e) != ENTRY_KEYS:
            fixes.append("FIX: entries item %d must have exactly keys %s." % (n, ", ".join(sorted(ENTRY_KEYS))))
            continue
        if not isinstance(e["location"], str) or e["location"] not in text:
            fixes.append("FIX: entries item %d location must be copied exactly from the notes." % n)
        if not _valid_dt(e["logged_at"]):
            fixes.append("FIX: entries item %d logged_at must look like 2026-03-15T00:20:00Z." % n)
        if e["category"] not in CATS:
            fixes.append("FIX: entries item %d category is not an allowed value." % n)
        if e["priority"] not in PRIOS:
            fixes.append("FIX: entries item %d priority must be high, medium or low." % n)
        if e["action"] not in ACTIONS:
            fixes.append("FIX: entries item %d action must be add_to_log or skip_duplicate." % n)
        if not _is_int(e["entry_no"]):
            fixes.append("FIX: entries item %d entry_no must be an integer." % n)
            continue
        if e["action"] == "skip_duplicate" and e["entry_no"] != 0:
            fixes.append("FIX: entries item %d is skip_duplicate so entry_no must be 0." % n)
        if e["action"] == "add_to_log":
            if e["entry_no"] < 1:
                fixes.append("FIX: entries item %d is add_to_log so entry_no must be 1 or more." % n)
            adds.append(e)
    if fixes:
        return fixes
    if obj["added_count"] != len(adds):
        fixes.append("FIX: added_count must equal the number of add_to_log entries (%d)." % len(adds))
    nos = [int(e["entry_no"]) for e in adds]
    if adds:
        if sorted(nos) != list(range(min(nos), min(nos) + len(nos))):
            fixes.append("FIX: entry numbers of added entries must be consecutive with no gaps.")
        ordered = sorted(adds, key=lambda e: e["logged_at"])
        for a, b in zip(ordered, ordered[1:]):
            if a["logged_at"] != b["logged_at"] and a["entry_no"] > b["entry_no"]:
                fixes.append("FIX: entry numbers must follow time order (earliest logged_at gets the lowest number).")
                break
        if obj["next_entry_no"] != max(nos) + 1:
            fixes.append("FIX: next_entry_no must be the highest new entry number plus 1.")
    high = sum(1 for e in adds if e["priority"] == "high")
    if obj["high_priority_added"] != high:
        fixes.append("FIX: high_priority_added must count add_to_log entries with priority high (%d)." % high)
    want = "notify_supervisor" if high >= 1 else "routine_close"
    if obj["shift_close"] != want:
        fixes.append("FIX: shift_close must be %s." % want)
    return fixes


def _same(a: Any, b: Any, path: str, errs: list[str]) -> None:
    if isinstance(b, bool):
        if a is not b:
            errs.append("FAIL: %s differs." % path)
    elif isinstance(b, int):
        if not _is_int(a) or int(a) != b:
            errs.append("FAIL: %s differs (expected integer %d)." % (path, b))
    elif isinstance(b, float):
        if isinstance(a, bool) or not isinstance(a, (int, float)) or abs(a - b) > 1e-9:
            errs.append("FAIL: %s differs." % path)
    elif isinstance(b, str):
        if not isinstance(a, str) or a != b:
            errs.append("FAIL: %s differs." % path)
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b):
            errs.append("FAIL: %s list length or type differs." % path)
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                _same(x, y, "%s[%d]" % (path, i), errs)
    elif isinstance(b, dict):
        if not isinstance(a, dict) or set(a) != set(b):
            errs.append("FAIL: %s keys differ." % path)
        else:
            for k in b:
                _same(a[k], b[k], path + "." + k, errs)
    else:
        if a != b:
            errs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    obj = _parse(output) if isinstance(output, str) else None
    if obj is None:
        errors.append("FAIL: output is not valid JSON.")
        return errors
    errs: list[str] = []
    _same(obj, expected, "$", errs)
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
