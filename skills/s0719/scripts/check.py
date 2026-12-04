#!/usr/bin/env python3
"""Two-layer checker for s0719: notify supervisors of major equipment repairs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = {"supervisor", "overall", "notify_count", "items"}
ITEM_KEYS = {"equipment", "decision", "reason", "priority"}
OVERALL = {"notify_supervisor", "no_notice_needed"}
DECISION = {"notify_supervisor", "no_notice"}
REASON = {"cost_at_or_over_threshold", "vendor_service_required", "cost_and_vendor", "not_major"}
PRIORITY = {"urgent", "routine", "none"}


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) >= 2 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except Exception as exc:  # noqa: BLE001
        return None, "FIX: Output is not valid JSON (%s). Reply with one JSON object only." % exc.__class__.__name__


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not output.strip():
        return ["FIX: Output is empty."]
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Output must be a JSON object."]
    keys = set(data.keys())
    if keys != TOP_KEYS:
        missing = sorted(TOP_KEYS - keys)
        extra = sorted(keys - TOP_KEYS)
        if missing:
            fixes.append("FIX: Missing keys: %s." % ", ".join(missing))
        if extra:
            fixes.append("FIX: Remove keys: %s." % ", ".join(extra))
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    sup = data["supervisor"]
    if not isinstance(sup, str):
        fixes.append("FIX: supervisor must be a string.")
    elif sup not in text:
        fixes.append("FIX: supervisor must be copied exactly from the input.")
    if data["overall"] not in OVERALL or not isinstance(data["overall"], str):
        fixes.append("FIX: overall must be notify_supervisor or no_notice_needed.")
    if not _is_int(data["notify_count"]):
        fixes.append("FIX: notify_count must be a whole number (not text).")
    items = data["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: items must be a non-empty list, one entry per log line.")
        return fixes
    notify = 0
    for i, it in enumerate(items, 1):
        if not isinstance(it, dict) or set(it.keys()) != ITEM_KEYS:
            fixes.append("FIX: item %d must have exactly the keys equipment, decision, reason, priority." % i)
            continue
        eq = it["equipment"]
        if not isinstance(eq, str) or eq not in text:
            fixes.append("FIX: item %d equipment must be copied exactly from the log." % i)
        ok = True
        for key, allowed in (("decision", DECISION), ("reason", REASON), ("priority", PRIORITY)):
            v = it[key]
            if not isinstance(v, str) or v not in allowed:
                fixes.append("FIX: item %d %s must be one of: %s." % (i, key, ", ".join(sorted(allowed))))
                ok = False
        if not ok:
            continue
        if it["decision"] == "notify_supervisor":
            notify += 1
            if it["reason"] == "not_major" or it["priority"] == "none":
                fixes.append("FIX: item %d is notify_supervisor, so reason must name a major cause and priority must be urgent or routine." % i)
        else:
            if it["reason"] != "not_major" or it["priority"] != "none":
                fixes.append("FIX: item %d is no_notice, so reason must be not_major and priority none." % i)
    if _is_int(data["notify_count"]) and int(data["notify_count"]) != notify:
        fixes.append("FIX: notify_count must equal the number of items with decision notify_supervisor (%d)." % notify)
    if data["overall"] in OVERALL:
        want = "notify_supervisor" if notify > 0 else "no_notice_needed"
        if data["overall"] != want:
            fixes.append("FIX: overall must be %s." % want)
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s list length or type differs from expected." % path)
        else:
            for i, (e, g) in enumerate(zip(exp, got)):
                _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: %s keys differ from expected." % path)
        else:
            for k in exp:
                _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
    else:
        if got != exp:
            errs.append("FAIL: %s differs from expected." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    data, err = _parse(output)
    if err or data is None:
        return errors or ["FAIL: unparsable output."]
    _cmp(case["expected"], data, "answer", errors)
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
