#!/usr/bin/env python3
"""Two-layer checker for s0129 (tax forms needed from a packet of records)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

TOTALS = ["interest_total", "dividend_total", "itemized_total", "net_self_employment_profit"]
FLAGS = ["schedule_1", "schedule_a", "schedule_b", "schedule_c", "schedule_d_8949",
         "schedule_e", "schedule_se", "form_8863"]
REPORTS = ["form_1040", "schedule_1", "schedule_a", "schedule_b", "schedule_c",
           "schedule_d_8949", "schedule_e", "form_8863", "none"]
REPORT_FLAGS = ["schedule_1", "schedule_a", "schedule_b", "schedule_c", "schedule_d_8949",
                "schedule_e", "form_8863"]
TOL = 0.004


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _d(v: Any) -> Decimal:
    return Decimal(str(v))


def _parse(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty. Answer with one JSON object."]
    text = output.strip()
    if text.startswith("```"):
        lines = text.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text), []
    except ValueError:
        return None, ["FIX: Output is not valid JSON. Reply with exactly one JSON object and no extra text."]


def _structure(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."]
    want = set(TOTALS) | set(FLAGS) | {"records"}
    for k in sorted(want - set(obj)):
        fixes.append(f"FIX: Missing key '{k}'.")
    for k in sorted(set(obj) - want):
        fixes.append(f"FIX: Remove unknown key '{k}'.")
    for k in TOTALS:
        if k in obj and not _num(obj[k]):
            fixes.append(f"FIX: '{k}' must be a plain number (no quotes, no $, no commas).")
    for k in FLAGS:
        if k in obj and obj[k] not in ("yes", "no"):
            fixes.append(f"FIX: '{k}' must be the string \"yes\" or \"no\".")
    recs = obj.get("records")
    if "records" in obj:
        if not isinstance(recs, list):
            fixes.append("FIX: 'records' must be a list.")
        else:
            for i, r in enumerate(recs, 1):
                if not isinstance(r, dict) or set(r) != {"payer", "reports_on"}:
                    fixes.append(f"FIX: records entry {i} must have exactly the keys payer and reports_on.")
                    continue
                if not isinstance(r["payer"], str):
                    fixes.append(f"FIX: records entry {i} payer must be a string.")
                if r["reports_on"] not in REPORTS:
                    fixes.append(f"FIX: records entry {i} reports_on must be one of {', '.join(REPORTS)}.")
    return fixes


def _consistency(obj: dict) -> list[str]:
    fixes: list[str] = []
    interest, div, net = _d(obj["interest_total"]), _d(obj["dividend_total"]), _d(obj["net_self_employment_profit"])
    want_b = interest > 1500 or div > 1500
    if (obj["schedule_b"] == "yes") != want_b:
        fixes.append("FIX: schedule_b is yes only when interest_total or dividend_total is MORE than 1500 (exactly 1500 is no).")
    if (obj["schedule_se"] == "yes") != (net >= 400):
        fixes.append("FIX: schedule_se is yes only when net_self_employment_profit is 400 or more.")
    if obj["schedule_se"] == "yes" and obj["schedule_c"] != "yes":
        fixes.append("FIX: schedule_se yes requires schedule_c yes.")
    reports = [r["reports_on"] for r in obj["records"]]
    for rep in REPORT_FLAGS:
        has = rep in reports
        flag = obj[rep] == "yes"
        if has and not flag:
            fixes.append(f"FIX: a record is reported on {rep} but the {rep} flag is no.")
        if flag and not has and rep != "schedule_1":
            fixes.append(f"FIX: the {rep} flag is yes but no record has reports_on {rep}.")
    s1 = obj["schedule_1"] == "yes"
    needs_s1 = "schedule_1" in reports or obj["schedule_c"] == "yes" or obj["schedule_e"] == "yes"
    if s1 != needs_s1:
        fixes.append("FIX: schedule_1 is yes when a record is unemployment, student loan interest, IRA, self-employment, business expense or rental; otherwise no.")
    return fixes


def _core(output: Any):
    obj, fixes = _parse(output)
    if fixes:
        return None, fixes
    fixes = _structure(obj)
    if fixes:
        return obj, fixes
    return obj, _consistency(obj)


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, fixes = _core(output)
    if fixes:
        return fixes
    text = case_input if isinstance(case_input, str) else json.dumps(case_input, ensure_ascii=False)
    for i, r in enumerate(obj["records"], 1):
        if r["payer"] not in text:
            fixes.append(f"FIX: records entry {i} payer '{r['payer']}' is not found in the input. Copy the name exactly.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool) or isinstance(got, bool):
        if exp is not got:
            errs.append(f"FAIL: {path} differs.")
        return
    if isinstance(exp, dict):
        if not isinstance(got, dict) or set(exp) != set(got):
            errs.append(f"FAIL: {path} keys differ.")
            return
        for k in exp:
            _cmp(exp[k], got[k], f"{path}.{k}", errs)
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(exp) != len(got):
            errs.append(f"FAIL: {path} length differs.")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} expected {exp!r}.")
    elif _num(exp):
        if not _num(got) or abs(float(got) - float(exp)) > TOL:
            errs.append(f"FAIL: {path} expected {exp}.")
    else:
        if got != exp:
            errs.append(f"FAIL: {path} differs.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    obj, errors = _core(output)
    if errors:
        return errors
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            return ["FAIL: expected answer is unreadable."]
    if isinstance(expected, dict) and "records" not in expected and isinstance(expected.get("answer"), dict):
        expected = expected["answer"]
    if not isinstance(expected, dict):
        return ["FAIL: case has no expected answer."]
    errs: list[str] = []
    _cmp(expected, obj, "answer", errs)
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
