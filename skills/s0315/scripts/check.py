#!/usr/bin/env python3
"""Two-layer checker for s0315 (deliverable quality-gate submission)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOP_KEYS = ["deliverables", "submit_count", "hold_count", "package"]
ROW_KEYS = ["name", "review_check", "defect_check", "pass_rate_check", "decision"]
PF = ("pass", "fail")
PACKAGES = ("full_package", "partial_package", "nothing_to_submit")


def _parse(output: str):
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty."
    if s.startswith("```"):
        lines = s.split(chr(10))
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = chr(10).join(lines).strip()
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output must be one valid JSON object and nothing else."


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _norm(s: str) -> str:
    return " ".join(s.split())


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."]
    fixes: list[str] = []
    if set(obj.keys()) != set(TOP_KEYS):
        return ["FIX: Top-level keys must be exactly: " + ", ".join(TOP_KEYS) + "."]
    rows = obj["deliverables"]
    if not isinstance(rows, list) or not rows:
        return ["FIX: deliverables must be a non-empty list."]
    text = case_input if isinstance(case_input, str) else None
    ntext = _norm(text) if text is not None else None
    submit = 0
    hold = 0
    for i, r in enumerate(rows):
        tag = "deliverable " + str(i + 1)
        if not isinstance(r, dict) or set(r.keys()) != set(ROW_KEYS):
            fixes.append("FIX: " + tag + " must have exactly the keys: " + ", ".join(ROW_KEYS) + ".")
            continue
        if not isinstance(r["name"], str):
            fixes.append("FIX: " + tag + " name must be a string.")
        elif ntext is not None and _norm(r["name"]) not in ntext:
            fixes.append("FIX: " + tag + " name '" + r["name"] + "' is not written like that in the input; copy it exactly.")
        bad = False
        for k in ("review_check", "defect_check", "pass_rate_check"):
            if r[k] not in PF or not isinstance(r[k], str):
                fixes.append("FIX: " + tag + " " + k + " must be \"pass\" or \"fail\".")
                bad = True
        if r["decision"] not in ("submit", "hold") or not isinstance(r["decision"], str):
            fixes.append("FIX: " + tag + " decision must be \"submit\" or \"hold\".")
            continue
        if not bad:
            allpass = all(r[k] == "pass" for k in ("review_check", "defect_check", "pass_rate_check"))
            if allpass and r["decision"] != "submit":
                fixes.append("FIX: " + tag + " has three passes, so decision must be submit.")
            if (not allpass) and r["decision"] != "hold":
                fixes.append("FIX: " + tag + " has a failed check, so decision must be hold.")
        if r["decision"] == "submit":
            submit += 1
        else:
            hold += 1
    if not _is_int(obj["submit_count"]) or obj["submit_count"] != submit:
        fixes.append("FIX: submit_count must be the number of submit decisions (" + str(submit) + ").")
    if not _is_int(obj["hold_count"]) or obj["hold_count"] != hold:
        fixes.append("FIX: hold_count must be the number of hold decisions (" + str(hold) + ").")
    if obj["package"] not in PACKAGES or not isinstance(obj["package"], str):
        fixes.append("FIX: package must be full_package, partial_package or nothing_to_submit.")
    else:
        if hold == 0:
            want = "full_package"
        elif submit == 0:
            want = "nothing_to_submit"
        else:
            want = "partial_package"
        if obj["package"] != want:
            fixes.append("FIX: package must be " + want + " for " + str(submit) + " submit and " + str(hold) + " hold.")
    return fixes


def _cmp(exp: Any, got: Any, path: str, out: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            out.append("FAIL: " + path + " differs from expected.")
    elif isinstance(exp, int):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            out.append("FAIL: " + path + " must be an integer.")
        elif isinstance(got, float) and (got != got or got != int(got)):
            out.append("FAIL: " + path + " must be a whole number.")
        elif int(got) != exp:
            out.append("FAIL: " + path + " is " + str(got) + ", expected " + str(exp) + ".")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)):
            out.append("FAIL: " + path + " must be a number.")
        elif abs(got - exp) > 1e-9:
            out.append("FAIL: " + path + " is " + str(got) + ", expected " + str(exp) + ".")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            out.append("FAIL: " + path + " is " + repr(got) + ", expected " + repr(exp) + ".")
    elif isinstance(exp, list):
        if not isinstance(got, list):
            out.append("FAIL: " + path + " must be a list.")
        elif len(got) != len(exp):
            out.append("FAIL: " + path + " has " + str(len(got)) + " items, expected " + str(len(exp)) + ".")
        else:
            for i, (e, g) in enumerate(zip(exp, got)):
                _cmp(e, g, path + "[" + str(i) + "]", out)
    elif isinstance(exp, dict):
        if not isinstance(got, dict):
            out.append("FAIL: " + path + " must be an object.")
        else:
            if set(got.keys()) != set(exp.keys()):
                out.append("FAIL: " + path + " has wrong keys.")
            for k in exp:
                if k in got:
                    _cmp(exp[k], got[k], path + "." + k, out)
    else:
        if got != exp:
            out.append("FAIL: " + path + " differs from expected.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    expected = case["expected"]
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except Exception:
            pass
    obj, err = _parse(output)
    if err:
        return [err]
    out: list[str] = []
    _cmp(expected, obj, "answer", out)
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
