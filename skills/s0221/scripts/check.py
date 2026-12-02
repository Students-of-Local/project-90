#!/usr/bin/env python3
"""Two-layer checker for s0221 (audit findings report).

Layer 1 (runtime): sees only the input text and the answer. Returns FIX: lines.
Layer 2 (grade): runtime + exact comparison with case["expected"].
Grade comparison: exact JSON-type match; integers exact; strings exact (no
normalization); object keys must match exactly; lists same length and order.
A surrounding ```json fence around the whole answer is tolerated.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

DIRECTIONS = ["overstated", "understated", "agreed"]
SEVERITIES = ["none", "trivial", "reportable", "material"]
ACTIONS = ["no_action", "correct_price", "move_period", "obtain_support", "reverse_entry", "investigate"]
CONCLUSIONS = ["no_exceptions", "exceptions_noted", "material_misstatement"]
TOP_KEYS = ["client", "findings", "exception_count", "total_absolute", "net_misstatement", "conclusion"]
FINDING_KEYS = ["ref", "direction", "amount", "severity", "action"]


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse(output: str):
    text = output.strip()
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text), None
    except ValueError as exc:
        return None, str(exc)


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input)
    except (TypeError, ValueError):
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj, err = _parse(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (%s). Reply with one JSON object only, no extra text." % err]
    if not isinstance(obj, dict):
        return ["FIX: Top level must be a JSON object."]
    missing = [k for k in TOP_KEYS if k not in obj]
    extra = [k for k in obj if k not in TOP_KEYS]
    if missing:
        fixes.append("FIX: Missing keys: %s." % ", ".join(missing))
    if extra:
        fixes.append("FIX: Remove unknown keys: %s." % ", ".join(str(k) for k in extra))
    if fixes:
        return fixes
    text = _input_text(case_input)
    if not isinstance(obj["client"], str):
        fixes.append("FIX: client must be a string.")
    elif obj["client"] not in text:
        fixes.append("FIX: client must be copied exactly from the workpaper.")
    for key in ("exception_count", "total_absolute", "net_misstatement"):
        if not _is_int(obj[key]):
            fixes.append("FIX: %s must be a whole-number integer (no quotes, no $, no commas)." % key)
    if obj["conclusion"] not in CONCLUSIONS or not isinstance(obj["conclusion"], str):
        fixes.append("FIX: conclusion must be one of %s." % ", ".join(CONCLUSIONS))
    findings = obj["findings"]
    if not isinstance(findings, list) or not findings:
        fixes.append("FIX: findings must be a non-empty list with one entry per tested item.")
        return fixes
    count = 0
    total = 0
    net = 0
    ok_nums = True
    for i, f in enumerate(findings):
        tag = "findings[%d]" % i
        if not isinstance(f, dict):
            fixes.append("FIX: %s must be an object." % tag)
            ok_nums = False
            continue
        miss = [k for k in FINDING_KEYS if k not in f]
        ext = [k for k in f if k not in FINDING_KEYS]
        if miss:
            fixes.append("FIX: %s is missing keys: %s." % (tag, ", ".join(miss)))
        if ext:
            fixes.append("FIX: %s has unknown keys: %s." % (tag, ", ".join(str(k) for k in ext)))
        if miss or ext:
            ok_nums = False
            continue
        if not isinstance(f["ref"], str) or f["ref"] not in text:
            fixes.append("FIX: %s ref must be copied exactly from the workpaper." % tag)
        if not _is_int(f["amount"]) or f["amount"] < 0:
            fixes.append("FIX: %s amount must be a non-negative integer." % tag)
            ok_nums = False
            continue
        for key, allowed in (("direction", DIRECTIONS), ("severity", SEVERITIES), ("action", ACTIONS)):
            if not isinstance(f[key], str) or f[key] not in allowed:
                fixes.append("FIX: %s %s must be one of %s." % (tag, key, ", ".join(allowed)))
                ok_nums = False
        if not ok_nums:
            continue
        amt = f["amount"]
        if (amt == 0) != (f["direction"] == "agreed"):
            fixes.append("FIX: %s direction is 'agreed' exactly when amount is 0." % tag)
        if (amt == 0) != (f["severity"] == "none"):
            fixes.append("FIX: %s severity is 'none' exactly when amount is 0." % tag)
        if (amt == 0) != (f["action"] == "no_action"):
            fixes.append("FIX: %s action is 'no_action' exactly when amount is 0." % tag)
        if amt != 0:
            count += 1
        total += amt
        if f["direction"] == "overstated":
            net += amt
        elif f["direction"] == "understated":
            net -= amt
    if ok_nums and not fixes:
        if obj["exception_count"] != count:
            fixes.append("FIX: exception_count should equal the number of findings with amount not 0 (%d)." % count)
        if obj["total_absolute"] != total:
            fixes.append("FIX: total_absolute should be the sum of all finding amounts (%d)." % total)
        if obj["net_misstatement"] != net:
            fixes.append("FIX: net_misstatement should be overstated amounts minus understated amounts (%d)." % net)
        if total == 0 and obj["conclusion"] != "no_exceptions":
            fixes.append("FIX: total_absolute is 0, so conclusion must be no_exceptions.")
        if total > 0 and obj["conclusion"] == "no_exceptions":
            fixes.append("FIX: there are differences, so conclusion cannot be no_exceptions.")
    return fixes


def _cmp(path: str, got: Any, exp: Any, out: list[str]) -> None:
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append("FAIL: %s should be an object." % path)
            return
        if set(got.keys()) != set(exp.keys()):
            out.append("FAIL: %s has wrong keys." % path)
            return
        for k in exp:
            _cmp(path + "." + str(k), got[k], exp[k], out)
    elif isinstance(exp, list):
        if not isinstance(got, list):
            out.append("FAIL: %s should be a list." % path)
            return
        if len(got) != len(exp):
            out.append("FAIL: %s has wrong length." % path)
            return
        for i, (g, e) in enumerate(zip(got, exp)):
            _cmp("%s[%d]" % (path, i), g, e, out)
    elif isinstance(exp, bool):
        if not (isinstance(got, bool) and got == exp):
            out.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, int):
        if not (_is_int(got) and got == exp):
            out.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, float):
        if not (isinstance(got, (int, float)) and not isinstance(got, bool) and abs(got - exp) < 1e-6):
            out.append("FAIL: %s differs from expected." % path)
    elif isinstance(exp, str):
        if not (isinstance(got, str) and got == exp):
            out.append("FAIL: %s differs from expected." % path)
    else:
        if got != exp:
            out.append("FAIL: %s differs from expected." % path)


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    obj, err = _parse(output if isinstance(output, str) else "")
    if err is not None:
        if not errors:
            errors.append("FAIL: output is not valid JSON.")
        return errors
    _cmp("$", obj, expected, errors)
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
