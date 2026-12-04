#!/usr/bin/env python3
"""Two-layer checker for s0066 (compliance review of offering/marketing documents)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SECTIONS = ["risk_factors", "fees_and_expenses", "conflicts_of_interest", "redemption_terms"]
GROUPS = {
    "fee_findings": ["ok", "correct_fee"],
    "performance_findings": ["ok", "add_net_figure", "add_disclaimer", "extend_period"],
    "statement_findings": ["ok", "remove", "add_caution", "add_disclosure"],
}
KEYS = {"fund_name", "missing_sections", "fee_findings", "performance_findings",
        "statement_findings", "issue_count", "overall"}


def _text(x: Any) -> str:
    return x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v.is_integer()


def _parse(output: str):
    t = output.strip()
    if t.startswith("```") and t.endswith("```") and len(t) >= 6:
        t = t[3:-3]
        if t.lower().startswith("json"):
            t = t[4:]
    try:
        return json.loads(t), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with one JSON object only, nothing before or after it."


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not output or not output.strip():
        return ["FIX: Output is empty."]
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."]
    fixes: list[str] = []
    for k in sorted(KEYS - set(obj)):
        fixes.append("FIX: Missing key " + k + ".")
    for k in sorted(set(obj) - KEYS):
        fixes.append("FIX: Remove unknown key " + k + ".")
    if fixes:
        return fixes
    text = _text(case_input)
    ok_shape = True

    fn = obj["fund_name"]
    if not isinstance(fn, str):
        fixes.append("FIX: fund_name must be a string.")
    elif fn not in text:
        fixes.append("FIX: fund_name must be copied exactly from the document.")

    ms = obj["missing_sections"]
    if not isinstance(ms, list) or any(not isinstance(x, str) or x not in SECTIONS for x in ms):
        fixes.append("FIX: missing_sections must be a list of: " + ", ".join(SECTIONS) + ".")
        ok_shape = False
    else:
        if len(set(ms)) != len(ms):
            fixes.append("FIX: missing_sections has a duplicate.")
        if ms != [s for s in SECTIONS if s in ms]:
            fixes.append("FIX: missing_sections must follow the order " + ", ".join(SECTIONS) + ".")

    non_ok = 0
    for name, allowed in GROUPS.items():
        arr = obj[name]
        if not isinstance(arr, list):
            fixes.append("FIX: " + name + " must be a list.")
            ok_shape = False
            continue
        for i, it in enumerate(arr):
            if not isinstance(it, dict) or set(it) != {"ref", "action"}:
                fixes.append("FIX: " + name + "[" + str(i) + "] must have exactly keys ref and action.")
                ok_shape = False
                continue
            if not isinstance(it["ref"], str) or it["ref"] not in text:
                fixes.append("FIX: " + name + "[" + str(i) + "].ref must be copied exactly from the document.")
            if not isinstance(it["action"], str) or it["action"] not in allowed:
                fixes.append("FIX: " + name + "[" + str(i) + "].action must be one of: " + ", ".join(allowed) + ".")
                ok_shape = False
            elif it["action"] != "ok":
                non_ok += 1

    ic = obj["issue_count"]
    if not _is_int(ic):
        fixes.append("FIX: issue_count must be an integer.")
    elif ok_shape:
        want = non_ok + len(ms)
        if int(ic) != want:
            fixes.append("FIX: issue_count must equal non-ok actions plus missing sections (" + str(want) + ").")
    ov = obj["overall"]
    if not isinstance(ov, str) or ov not in ("approve", "revise"):
        fixes.append("FIX: overall must be approve or revise.")
    elif ok_shape and _is_int(ic):
        want_ov = "approve" if int(ic) == 0 else "revise"
        if ov != want_ov:
            fixes.append("FIX: overall is approve only when issue_count is 0, otherwise revise.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append("FAIL: " + path + " should be an object.")
            return
        for k in exp:
            if k not in got:
                out.append("FAIL: " + path + "." + k + " is missing.")
            else:
                _cmp(exp[k], got[k], path + "." + k, out)
        for k in got:
            if k not in exp:
                out.append("FAIL: " + path + "." + k + " is not expected.")
    elif isinstance(exp, list):
        if not isinstance(got, list):
            out.append("FAIL: " + path + " should be a list.")
            return
        if len(exp) != len(got):
            out.append("FAIL: " + path + " has " + str(len(got)) + " items, expected " + str(len(exp)) + ".")
            return
        for i, (e, g) in enumerate(zip(exp, got)):
            _cmp(e, g, path + "[" + str(i) + "]", out)
    elif isinstance(exp, bool):
        if got is not exp:
            out.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            out.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            out.append("FAIL: " + path + " is wrong.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append("FAIL: " + path + " is wrong.")
    elif got != exp:
        out.append("FAIL: " + path + " is wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    obj, err = _parse(output) if output and output.strip() else (None, "empty")
    if err:
        if not errors:
            errors.append("FAIL: output could not be parsed.")
        return errors
    _cmp(case["expected"], obj, "answer", errors)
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
