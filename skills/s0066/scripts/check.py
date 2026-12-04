#!/usr/bin/env python3
"""Two-layer checker for s0066 (compliance review of draft fund documents)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

FINDINGS = ["ok", "prohibited_claim", "figure_mismatch", "missing_legend", "stale_data"]
DOC_TYPES = ["offering_document", "marketing_material"]
OVERALL = ["cleared", "revise_and_resubmit", "do_not_release"]
TOP_KEYS = {"fund_name", "document_type", "items", "items_flagged", "overall_decision"}


def _parse(output: str):
    text = output.strip()
    m = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text), None
    except ValueError as exc:
        return None, str(exc)


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v == int(v)


def _input_text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(case_input)


def check_runtime(case_input: Any, output: str) -> list[str]:
    fixes: list[str] = []
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object."]
    obj, err = _parse(output)
    if err is not None:
        return ["FIX: Output is not valid JSON (" + err + "). Reply with one JSON object, no extra words."]
    if not isinstance(obj, dict):
        return ["FIX: Output must be a JSON object."]
    keys = set(obj.keys())
    for k in sorted(TOP_KEYS - keys):
        fixes.append("FIX: Missing key '" + k + "'.")
    for k in sorted(keys - TOP_KEYS):
        fixes.append("FIX: Remove unknown key '" + k + "'.")
    text = _input_text(case_input)
    fn = obj.get("fund_name")
    if "fund_name" in obj:
        if not isinstance(fn, str):
            fixes.append("FIX: fund_name must be a string.")
        elif fn not in text:
            fixes.append("FIX: fund_name must be copied exactly from the input, same capitals.")
    if "document_type" in obj and obj["document_type"] not in DOC_TYPES:
        fixes.append("FIX: document_type must be offering_document or marketing_material.")
    findings: list[str] = []
    items = obj.get("items")
    if "items" in obj:
        if not isinstance(items, list) or not items:
            fixes.append("FIX: items must be a non-empty list, one entry per draft item.")
        else:
            for i, it in enumerate(items):
                tag = "items[" + str(i) + "]"
                if not isinstance(it, dict):
                    fixes.append("FIX: " + tag + " must be an object with item_id and finding.")
                    continue
                if set(it.keys()) != {"item_id", "finding"}:
                    fixes.append("FIX: " + tag + " must have exactly the keys item_id and finding.")
                iid = it.get("item_id")
                if not isinstance(iid, str) or iid not in text:
                    fixes.append("FIX: " + tag + ".item_id must be copied exactly from the register.")
                fd = it.get("finding")
                if fd not in FINDINGS or not isinstance(fd, str):
                    fixes.append("FIX: " + tag + ".finding must be one of " + ", ".join(FINDINGS) + ".")
                else:
                    findings.append(fd)
    if "items_flagged" in obj:
        fl = obj["items_flagged"]
        if not _is_int(fl):
            fixes.append("FIX: items_flagged must be a whole number, not text.")
        elif isinstance(items, list) and len(findings) == len(items):
            n = sum(1 for f in findings if f != "ok")
            if int(fl) != n:
                fixes.append("FIX: items_flagged must equal the number of findings that are not ok (" + str(n) + ").")
    if "overall_decision" in obj:
        ov = obj["overall_decision"]
        if ov not in OVERALL or not isinstance(ov, str):
            fixes.append("FIX: overall_decision must be cleared, revise_and_resubmit or do_not_release.")
        elif isinstance(items, list) and len(findings) == len(items):
            if "prohibited_claim" in findings:
                want = "do_not_release"
            elif any(f != "ok" for f in findings):
                want = "revise_and_resubmit"
            else:
                want = "cleared"
            if ov != want:
                fixes.append("FIX: overall_decision should be " + want + " for these findings.")
    return fixes


def _eq(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append("FAIL: " + path + " differs from the expected value.")
    elif isinstance(exp, int):
        if not _is_int(got) or int(got) != exp:
            errs.append("FAIL: " + path + " differs from the expected value.")
    elif isinstance(exp, float):
        if isinstance(got, bool) or not isinstance(got, (int, float)) or abs(got - exp) > 1e-9:
            errs.append("FAIL: " + path + " differs from the expected value.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append("FAIL: " + path + " differs from the expected value.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append("FAIL: " + path + " must be a list of the expected length.")
        else:
            for i, (e, g) in enumerate(zip(exp, got)):
                _eq(e, g, path + "[" + str(i) + "]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append("FAIL: " + path + " must be an object with the expected keys.")
        else:
            for k in exp:
                _eq(exp[k], got[k], path + "." + k, errs)
    elif exp is None:
        if got is not None:
            errs.append("FAIL: " + path + " should be null.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = list(check_runtime(case["input"], output))
    expected = case.get("expected")
    if expected is None:
        return errors
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except ValueError:
            pass
    obj, err = _parse(output) if isinstance(output, str) else (None, "bad")
    if err is not None:
        errors.append("FAIL: output is not valid JSON.")
        return errors
    _eq(expected, obj, "answer", errors)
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
