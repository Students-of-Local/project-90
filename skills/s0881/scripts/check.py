#!/usr/bin/env python3
"""Two-layer checker for s0881 (security shift report).

Layer 1 (runtime): sees only the input text and the candidate output; FIX: lines.
Layer 2 (grade): runtime checks plus strict comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

NL = chr(10)
CATS = ["routine_patrol", "access_control", "equipment_damage", "property_damage", "theft",
        "unauthorized_person", "unusual_occurrence"]
DAILY = ("routine_patrol", "access_control")
SEVS = ["none", "minor", "major", "critical"]
SECTIONS = ["daily_activity", "incident_report"]
STATUSES = ["all_routine", "irregularities_logged", "escalate"]
TOP_KEYS = ["site", "guard", "shift_date", "report_due", "entries", "irregularity_count",
            "total_loss", "highest_severity", "overall_status"]
ENTRY_KEYS = ["time", "location", "category", "section", "severity"]
TOL = 0.001


def _parse(output: str) -> Any:
    s = output.strip()
    lines = s.split(NL)
    if len(lines) >= 2 and lines[0].startswith("```") and lines[-1].strip() == "```":
        s = NL.join(lines[1:-1]).strip()
    return json.loads(s)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def _is_num(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    return isinstance(v, (int, float)) and math.isfinite(v)


def _to_date(v: Any):
    if not isinstance(v, str) or len(v) != 10 or not v.isascii():
        return None
    if v[4] != "-" or v[7] != "-" or not v.replace("-", "").isdigit():
        return None
    try:
        return date.fromisoformat(v)
    except ValueError:
        return None


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    try:
        obj = _parse(output)
    except ValueError:
        return ["FIX: Output is not valid JSON. Reply with exactly one JSON object, no extra text."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    missing = [k for k in TOP_KEYS if k not in obj]
    extra = [k for k in obj if k not in TOP_KEYS]
    if missing or extra:
        if missing:
            fixes.append("FIX: Missing keys: " + ", ".join(missing))
        if extra:
            fixes.append("FIX: Remove unknown keys: " + ", ".join(str(k) for k in extra))
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)

    for k in ("site", "guard"):
        v = obj[k]
        if not isinstance(v, str) or not v:
            fixes.append("FIX: " + k + " must be a non-empty string.")
        elif text and v not in text:
            fixes.append("FIX: " + k + " must be copied exactly from the log (same capitals).")

    sd = _to_date(obj["shift_date"])
    rd = _to_date(obj["report_due"])
    if sd is None:
        fixes.append("FIX: shift_date must be a real date written YYYY-MM-DD.")
    if rd is None:
        fixes.append("FIX: report_due must be a real date written YYYY-MM-DD.")

    entries = obj["entries"]
    rows_ok = isinstance(entries, list) and len(entries) > 0
    count = 0
    top = 0
    if not rows_ok:
        fixes.append("FIX: entries must be a non-empty list with one object per log entry.")
    else:
        for i, e in enumerate(entries):
            tag = "entries[" + str(i) + "]"
            if not isinstance(e, dict) or sorted(e.keys()) != sorted(ENTRY_KEYS):
                fixes.append("FIX: " + tag + " must have exactly the keys " + ", ".join(ENTRY_KEYS) + ".")
                rows_ok = False
                continue
            row_ok = True
            for k in ("time", "location"):
                v = e[k]
                if not isinstance(v, str) or not v:
                    fixes.append("FIX: " + tag + "." + k + " must be a string.")
                    row_ok = False
                elif text and v not in text:
                    fixes.append("FIX: " + tag + "." + k + " must be copied exactly from the log.")
            for k, allowed in (("category", CATS), ("section", SECTIONS), ("severity", SEVS)):
                v = e[k]
                if not isinstance(v, str) or v not in allowed:
                    fixes.append("FIX: " + tag + "." + k + " must be one of " + ", ".join(allowed) + ".")
                    row_ok = False
            if not row_ok:
                rows_ok = False
                continue
            daily = e["category"] in DAILY
            if daily != (e["section"] == "daily_activity"):
                fixes.append("FIX: " + tag + ".section must be daily_activity only for routine_patrol or access_control.")
            if (e["severity"] == "none") != (e["section"] == "daily_activity"):
                fixes.append("FIX: " + tag + ".severity is none only for daily_activity entries.")
            if e["section"] == "incident_report":
                count += 1
            top = max(top, SEVS.index(e["severity"]))

    ic = obj["irregularity_count"]
    if not _is_int(ic) or ic < 0:
        fixes.append("FIX: irregularity_count must be a whole number, not text.")
        ic = None
    elif rows_ok and ic != count:
        fixes.append("FIX: irregularity_count must equal the number of incident_report entries (" + str(count) + ").")
    tl = obj["total_loss"]
    if not _is_num(tl) or tl < 0:
        fixes.append("FIX: total_loss must be a number >= 0 with no $ or commas.")
    hs = obj["highest_severity"]
    if not isinstance(hs, str) or hs not in SEVS:
        fixes.append("FIX: highest_severity must be one of " + ", ".join(SEVS) + ".")
    elif rows_ok and hs != SEVS[top]:
        fixes.append("FIX: highest_severity must be the highest entry severity (" + SEVS[top] + ").")
    st = obj["overall_status"]
    if not isinstance(st, str) or st not in STATUSES:
        fixes.append("FIX: overall_status must be one of " + ", ".join(STATUSES) + ".")
    elif rows_ok:
        want = "all_routine" if count == 0 else ("escalate" if top == 3 else "irregularities_logged")
        if st != want:
            fixes.append("FIX: overall_status should be " + want + ".")
    if sd is not None and rd is not None and rows_ok:
        want_due = sd + timedelta(days=1) if count else sd
        if rd != want_due:
            fixes.append("FIX: report_due should be " + want_due.isoformat() + " (same day if no irregularities, else next day).")
    return fixes


def _cmp(exp: Any, out: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(out, bool) or out != exp:
            errs.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, int):
        if not _is_int(out) or out != exp:
            errs.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, float):
        if not _is_num(out) or abs(out - exp) > TOL:
            errs.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, str):
        if not isinstance(out, str) or out != exp:
            errs.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, list):
        if not isinstance(out, list) or len(out) != len(exp):
            errs.append("FAIL: " + path + " has the wrong length or type.")
            return
        for i, (a, b) in enumerate(zip(exp, out)):
            _cmp(a, b, path + "[" + str(i) + "]", errs)
    elif isinstance(exp, dict):
        if not isinstance(out, dict) or set(out.keys()) != set(exp.keys()):
            errs.append("FAIL: " + path + " has the wrong keys or type.")
            return
        for k in exp:
            _cmp(exp[k], out[k], path + "." + str(k), errs)
    elif exp is None:
        if out is not None:
            errs.append("FAIL: " + path + " should be null.")
    else:
        errs.append("FAIL: " + path + " has an unsupported expected type.")


def _expected(case: dict[str, Any]) -> Any:
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except ValueError:
            pass
    if isinstance(exp, dict) and list(exp.keys()) == ["answer"]:
        exp = exp["answer"]
    return exp


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case.get("input"), output)
    try:
        obj = _parse(output) if isinstance(output, str) else None
    except ValueError:
        obj = None
    if obj is None:
        if not errors:
            errors.append("FAIL: output could not be parsed.")
        return errors
    _cmp(_expected(case), obj, "answer", errors)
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
