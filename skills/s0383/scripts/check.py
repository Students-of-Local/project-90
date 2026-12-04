#!/usr/bin/env python3
"""Two-layer checker for s0383 (electrical engineering study report).

Layer 1 (runtime): sees only the input text and the student's output.
Layer 2 (grade): runtime plus exact comparison with case["expected"].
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

TOP_KEYS = ["project_title", "site", "prepared_by", "study_date", "study_type", "scope",
            "report_type", "items", "summary"]
ITEM_KEYS = ["name", "utilization_pct", "status", "rank"]
SUM_KEYS = ["item_count", "within_count", "near_count", "exceed_count",
            "highest_utilization_pct", "total_cost", "recommendation"]
STUDY_TYPES = {"load_study", "voltage_drop_study", "short_circuit_study", "harmonic_study"}
SCOPES = {"existing_installation", "proposed_project"}
REPORT_TYPES = {"existing_installation": "condition_report", "proposed_project": "feasibility_report"}
STATUSES = {"within_limit", "near_limit", "exceeds_limit"}
RECS = {
    "existing_installation": ("corrective_action_required", "monitor_and_plan_upgrade", "no_action_needed"),
    "proposed_project": ("revise_design_before_approval", "approve_with_design_margin_review", "proceed_as_designed"),
}
TOL = 0.004


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _is_int(x: Any) -> bool:
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    return isinstance(x, float) and math.isfinite(x) and x.is_integer()


def _parse(output: str):
    text = output.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        data = json.loads(text)
    except Exception:
        return None, "FIX: Output is not valid JSON. Return exactly one JSON object and nothing else."
    if not isinstance(data, dict):
        return None, "FIX: Output must be a JSON object."
    return data, None


def _status_of(p: float) -> str:
    if p <= 80.0:
        return "within_limit"
    if p <= 100.0:
        return "near_limit"
    return "exceeds_limit"


def _rec_of(scope: str, exceed: int, near: int) -> str:
    a, b, c = RECS[scope]
    if exceed > 0:
        return a
    if near > 0:
        return b
    return c


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Return the JSON report."]
    data, err = _parse(output)
    if err:
        return [err]
    fixes: list[str] = []
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)

    if set(data.keys()) != set(TOP_KEYS):
        missing = [k for k in TOP_KEYS if k not in data]
        extra = [k for k in data if k not in TOP_KEYS]
        return ["FIX: Top-level keys must be exactly %s. Missing: %s. Extra: %s." % (TOP_KEYS, missing, extra)]

    for k in ("project_title", "site", "prepared_by"):
        v = data[k]
        if not isinstance(v, str) or not v:
            fixes.append("FIX: %s must be a non-empty string copied from the sheet." % k)
        elif v not in text:
            fixes.append("FIX: %s '%s' does not appear character for character in the input." % (k, v))
    d = data["study_date"]
    if not isinstance(d, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        fixes.append("FIX: study_date must be written YYYY-MM-DD.")
    else:
        try:
            datetime.date(int(d[:4]), int(d[5:7]), int(d[8:10]))
        except ValueError:
            fixes.append("FIX: study_date is not a real calendar date.")
        if d not in text:
            fixes.append("FIX: study_date %s does not appear in the input." % d)
    if data["study_type"] not in STUDY_TYPES:
        fixes.append("FIX: study_type must be one of %s." % sorted(STUDY_TYPES))
    scope = data["scope"]
    if scope not in SCOPES:
        fixes.append("FIX: scope must be existing_installation or proposed_project.")
        scope = None
    if scope and data["report_type"] != REPORT_TYPES[scope]:
        fixes.append("FIX: report_type must be %s when scope is %s." % (REPORT_TYPES[scope], scope))
    if not scope and data["report_type"] not in REPORT_TYPES.values():
        fixes.append("FIX: report_type must be condition_report or feasibility_report.")

    items = data["items"]
    pcts: list[float] = []
    statuses: list[str] = []
    items_ok = isinstance(items, list) and len(items) > 0
    if not items_ok:
        fixes.append("FIX: items must be a non-empty list, one entry per table row.")
    else:
        for i, it in enumerate(items):
            tag = "items[%d]" % i
            if not isinstance(it, dict) or set(it.keys()) != set(ITEM_KEYS):
                fixes.append("FIX: %s must have exactly the keys %s." % (tag, ITEM_KEYS))
                items_ok = False
                continue
            if not isinstance(it["name"], str) or not it["name"] or it["name"] not in text:
                fixes.append("FIX: %s name must be copied exactly from the table." % tag)
            if not _is_num(it["utilization_pct"]) or it["utilization_pct"] < 0:
                fixes.append("FIX: %s utilization_pct must be a non-negative number." % tag)
                items_ok = False
                continue
            if it["status"] not in STATUSES:
                fixes.append("FIX: %s status must be within_limit, near_limit or exceeds_limit." % tag)
                items_ok = False
                continue
            if not _is_int(it["rank"]) or it["rank"] < 1:
                fixes.append("FIX: %s rank must be a whole number 1 or more." % tag)
                items_ok = False
                continue
            p = float(it["utilization_pct"])
            if _status_of(p) != it["status"]:
                fixes.append("FIX: %s status should be %s for %.1f percent (80.0 or less within, up to 100.0 near, above 100.0 exceeds)." % (tag, _status_of(p), p))
            pcts.append(p)
            statuses.append(it["status"])
        if items_ok and len(pcts) == len(items):
            order = sorted(range(len(pcts)), key=lambda j: (-pcts[j], j))
            want = [0] * len(pcts)
            for pos, j in enumerate(order):
                want[j] = pos + 1
            got = [int(it["rank"]) for it in items]
            if got != want:
                fixes.append("FIX: ranks should be %s (1 = highest utilization_pct, earlier row wins ties)." % want)

    s = data["summary"]
    if not isinstance(s, dict) or set(s.keys()) != set(SUM_KEYS):
        fixes.append("FIX: summary must have exactly the keys %s." % SUM_KEYS)
        return fixes
    for k in ("item_count", "within_count", "near_count", "exceed_count"):
        if not _is_int(s[k]) or s[k] < 0:
            fixes.append("FIX: summary.%s must be a whole number." % k)
    for k in ("highest_utilization_pct", "total_cost"):
        if not _is_num(s[k]) or s[k] < 0:
            fixes.append("FIX: summary.%s must be a non-negative number." % k)
    if fixes:
        return fixes
    if len(statuses) == len(items if isinstance(items, list) else []) and statuses:
        n = len(statuses)
        if int(s["item_count"]) != n:
            fixes.append("FIX: summary.item_count must be %d." % n)
        w, nr, ex = statuses.count("within_limit"), statuses.count("near_limit"), statuses.count("exceeds_limit")
        if (int(s["within_count"]), int(s["near_count"]), int(s["exceed_count"])) != (w, nr, ex):
            fixes.append("FIX: counts should be within %d, near %d, exceed %d to match the item statuses." % (w, nr, ex))
        if abs(float(s["highest_utilization_pct"]) - max(pcts)) > TOL:
            fixes.append("FIX: highest_utilization_pct must equal the largest utilization_pct (%.1f)." % max(pcts))
        if scope in SCOPES:
            want_rec = _rec_of(scope, ex, nr)
            if s["recommendation"] != want_rec:
                fixes.append("FIX: recommendation should be %s for scope %s with %d exceeding and %d near." % (want_rec, scope, ex, nr))
    if s["recommendation"] not in RECS["existing_installation"] + RECS["proposed_project"]:
        fixes.append("FIX: recommendation is not an allowed value.")
    return fixes


def _cmp(exp: Any, act: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(exp.keys()) != set(act.keys()):
            errs.append("FAIL: %s keys differ from the expected keys." % path)
            return
        for k in exp:
            _cmp(exp[k], act[k], "%s.%s" % (path, k), errs)
    elif isinstance(exp, list):
        if not isinstance(act, list) or len(act) != len(exp):
            errs.append("FAIL: %s should be a list of %d entries." % (path, len(exp)))
            return
        for i, (e, a) in enumerate(zip(exp, act)):
            _cmp(e, a, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if not isinstance(act, bool) or act != exp:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, str):
        if not isinstance(act, str) or act != exp:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, int):
        if not _is_int(act) or int(act) != exp:
            errs.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, float):
        if not _is_num(act) or abs(float(act) - exp) > TOL:
            errs.append("FAIL: %s differs from expected." % path)
    else:
        if act != exp:
            errs.append("FAIL: %s differs from expected." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if not isinstance(output, str) or not output.strip():
        return errors or ["FAIL: empty output."]
    data, err = _parse(output)
    if err:
        return errors or [err]
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    _cmp(expected, data, "$", errors)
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
