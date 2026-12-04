#!/usr/bin/env python3
"""Two-layer checker for s0221 (audit findings report)."""
from __future__ import annotations

import argparse
import datetime
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

TOL = 0.004
AREAS = ["revenue", "receivables", "inventory", "payables", "payroll", "fixed_assets", "cash"]
SEV = {"no_exception": 0, "trivial": 1, "immaterial": 2, "material": 3}
ACTION = {"no_exception": "none", "trivial": "note_only", "immaterial": "propose_adjustment", "material": "escalate_to_partner"}
DIRS = ["none", "overstated", "understated"]
CONCL = ["unmodified", "qualified", "adverse"]
TOP_KEYS = ["entity", "period_end", "items", "items_tested", "exception_count", "material_count",
            "gross_misstatement", "net_misstatement", "conclusion"]
ITEM_KEYS = ["ref", "area", "finding", "direction", "difference", "action"]


def _parse(output: str):
    s = output.strip()
    if s.startswith("```") and s.endswith("```") and len(s) >= 6:
        s = s[3:-3]
        if s.startswith("json"):
            s = s[4:]
        s = s.strip()
    try:
        return json.loads(s), None
    except Exception as exc:  # noqa: BLE001
        return None, "FIX: Output is not valid JSON (%s). Return one JSON object only." % str(exc)[:60]


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_int(v) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and math.isfinite(v) and v == int(v)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty."]
    text = case_input if isinstance(case_input, str) else json.dumps(case_input)
    data, err = _parse(output)
    if err:
        return [err]
    if not isinstance(data, dict):
        return ["FIX: Top level must be a JSON object."]
    missing = [k for k in TOP_KEYS if k not in data]
    extra = [k for k in data if k not in TOP_KEYS]
    if missing:
        fixes.append("FIX: Missing keys: %s." % ", ".join(missing))
    if extra:
        fixes.append("FIX: Remove unknown keys: %s." % ", ".join(extra))
    if missing:
        return fixes

    ent = data["entity"]
    if not isinstance(ent, str) or ent not in text:
        fixes.append("FIX: entity must be the client name copied exactly from the input.")
    pe = data["period_end"]
    ok_date = False
    if isinstance(pe, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", pe):
        try:
            datetime.date.fromisoformat(pe)
            ok_date = True
        except ValueError:
            ok_date = False
    if not ok_date:
        fixes.append("FIX: period_end must be a real date written YYYY-MM-DD.")
    elif pe not in text:
        fixes.append("FIX: period_end must be the period end date stated in the input.")

    items = data["items"]
    if not isinstance(items, list) or not items:
        fixes.append("FIX: items must be a non-empty list with one object per tested row.")
        return fixes
    pairs = []
    gross = 0.0
    net = 0.0
    exc = 0
    matc = 0
    bad_item = False
    for i, it in enumerate(items):
        tag = "items[%d]" % i
        if not isinstance(it, dict):
            fixes.append("FIX: %s must be an object." % tag)
            bad_item = True
            continue
        if set(it.keys()) != set(ITEM_KEYS):
            fixes.append("FIX: %s must have exactly the keys %s." % (tag, ", ".join(ITEM_KEYS)))
            bad_item = True
            continue
        if not isinstance(it["ref"], str) or it["ref"] not in text:
            fixes.append("FIX: %s ref must be copied exactly from the input." % tag)
        if it["area"] not in AREAS:
            fixes.append("FIX: %s area must be one of %s." % (tag, ", ".join(AREAS)))
        if it["finding"] not in SEV:
            fixes.append("FIX: %s finding must be one of %s." % (tag, ", ".join(SEV)))
            bad_item = True
            continue
        if it["direction"] not in DIRS:
            fixes.append("FIX: %s direction must be none, overstated or understated." % tag)
            bad_item = True
            continue
        if not _is_num(it["difference"]) or it["difference"] < 0:
            fixes.append("FIX: %s difference must be a number, not negative, not quoted." % tag)
            bad_item = True
            continue
        d = float(it["difference"])
        f = it["finding"]
        if it["action"] != ACTION[f]:
            fixes.append("FIX: %s action for finding %s must be %s." % (tag, f, ACTION[f]))
        if (f == "no_exception") != (d < 0.005):
            fixes.append("FIX: %s finding no_exception only when difference is 0." % tag)
        if (it["direction"] == "none") != (d < 0.005):
            fixes.append("FIX: %s direction is none only when difference is 0." % tag)
        pairs.append((d, SEV[f], tag))
        gross += d
        if it["direction"] == "overstated":
            net += d
        elif it["direction"] == "understated":
            net -= d
        if f != "no_exception":
            exc += 1
        if f == "material":
            matc += 1
    for a in pairs:
        for b in pairs:
            if a[0] < b[0] - 0.005 and a[1] > b[1]:
                fixes.append("FIX: %s has a smaller difference than %s but a more severe finding; recheck the thresholds." % (a[2], b[2]))
    if bad_item:
        return fixes
    if not _is_int(data["items_tested"]) or data["items_tested"] != len(items):
        fixes.append("FIX: items_tested must be the number of rows (%d)." % len(items))
    if not _is_int(data["exception_count"]) or data["exception_count"] != exc:
        fixes.append("FIX: exception_count must be the number of rows whose finding is not no_exception (%d)." % exc)
    if not _is_int(data["material_count"]) or data["material_count"] != matc:
        fixes.append("FIX: material_count must be the number of material rows (%d)." % matc)
    if not _is_num(data["gross_misstatement"]) or abs(data["gross_misstatement"] - gross) > TOL * 2:
        fixes.append("FIX: gross_misstatement must be the sum of all differences (%.2f)." % gross)
    if not _is_num(data["net_misstatement"]) or abs(data["net_misstatement"] - net) > TOL * 2:
        fixes.append("FIX: net_misstatement must be overstated differences minus understated differences (%.2f)." % net)
    if data["conclusion"] not in CONCL:
        fixes.append("FIX: conclusion must be unmodified, qualified or adverse.")
    elif matc > 0 and data["conclusion"] == "unmodified":
        fixes.append("FIX: a material finding means gross is at or above materiality, so conclusion cannot be unmodified.")
    return fixes


def _cmp(exp, got, path, errs):
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            errs.append("FAIL: %s should be an object." % path)
            return
        if set(exp.keys()) != set(got.keys()):
            errs.append("FAIL: %s keys differ from the expected keys." % path)
        for k in exp:
            if k in got:
                _cmp(exp[k], got[k], "%s.%s" % (path, k), errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: %s should be a list of %d entries." % (path, len(exp)))
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, "%s[%d]" % (path, i), errs)
    elif isinstance(exp, bool):
        if got is not exp:
            errs.append("FAIL: %s wrong boolean." % path)
    elif isinstance(exp, (int, float)):
        if not _is_num(got) or abs(float(got) - float(exp)) > TOL:
            errs.append("FAIL: %s has the wrong number." % path)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: %s has the wrong text." % path)
    else:
        if got != exp:
            errs.append("FAIL: %s differs." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:  # noqa: BLE001
            pass
    data, err = _parse(output) if isinstance(output, str) else (None, "FAIL: output not text")
    if err:
        errors.append("FAIL: output is not valid JSON.")
        return errors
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
