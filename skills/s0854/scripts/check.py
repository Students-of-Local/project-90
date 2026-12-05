#!/usr/bin/env python3
"""Two-layer checker for s0854 (MRI order review).

Layer 1 (runtime): sees only the input text and the student's reply.
Layer 2 (grade): runtime checks plus exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CODES = {
    "brain": ["70551", "70552", "70553"],
    "cervical_spine": ["72141", "72142", "72156"],
    "lumbar_spine": ["72148", "72149", "72158"],
    "shoulder": ["73221", "73222", "73223"],
    "knee": ["73721", "73722", "73723"],
    "abdomen": ["74181", "74182", "74183"],
}
IDX = {"without": 0, "with": 1, "with_and_without": 2}
ALL_CODES = [c for v in CODES.values() for c in v]
REASONS = ["none", "unsigned_order", "patient_mismatch", "code_mismatch",
           "laterality_missing", "implant_unsafe", "egfr_low"]
ENUMS = {
    "region": list(CODES),
    "contrast": list(IDX),
    "correct_code": ALL_CODES,
    "laterality": ["left", "right", "bilateral", "not_stated"],
    "signed": ["yes", "no"],
    "patient_match": ["yes", "no"],
    "implant": ["none", "mr_conditional", "mr_unsafe"],
    "egfr_check": ["not_needed", "ok", "low"],
    "decision": ["confirm", "hold"],
    "reason": REASONS,
}
KEYS = ["order_no", "region", "contrast", "correct_code", "code_written", "laterality",
        "signed", "patient_match", "implant", "egfr_check", "decision", "reason"]


def _parse(output: Any) -> Any:
    if not isinstance(output, str):
        return None
    s = output.strip()
    if s.startswith("```"):
        lines = s.splitlines()[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = " ".join(lines).strip()
    try:
        return json.loads(s)
    except Exception:
        return None


def _text(case_input: Any) -> str:
    if isinstance(case_input, str):
        return case_input
    try:
        return json.dumps(case_input, ensure_ascii=False)
    except Exception:
        return str(case_input)


def _derive_reason(o: dict) -> str:
    if o["signed"] == "no":
        return "unsigned_order"
    if o["patient_match"] == "no":
        return "patient_mismatch"
    if o["code_written"].strip() != o["correct_code"]:
        return "code_mismatch"
    if o["region"] in ("shoulder", "knee") and o["laterality"] == "not_stated":
        return "laterality_missing"
    if o["implant"] == "mr_unsafe":
        return "implant_unsafe"
    if o["egfr_check"] == "low":
        return "egfr_low"
    return "none"


def check_runtime(case_input: Any, output: str) -> list[str]:
    if not isinstance(output, str) or not output.strip():
        return ["FIX: Output is empty. Reply with one JSON object {\"orders\": [...]}."]
    obj = _parse(output)
    if not isinstance(obj, dict):
        return ["FIX: Reply must be exactly one valid JSON object with no extra text."]
    if set(obj.keys()) != {"orders"}:
        return ["FIX: The only top-level key must be \"orders\"."]
    orders = obj["orders"]
    if not isinstance(orders, list) or not orders:
        return ["FIX: \"orders\" must be a non-empty list with one object per order."]
    text = _text(case_input)
    fixes: list[str] = []
    for i, o in enumerate(orders):
        lab = f"orders[{i}]"
        if not isinstance(o, dict):
            fixes.append(f"FIX: {lab} must be an object.")
            continue
        missing = [k for k in KEYS if k not in o]
        extra = [k for k in o if k not in KEYS]
        if missing:
            fixes.append(f"FIX: {lab} is missing keys: {', '.join(missing)}.")
        if extra:
            fixes.append(f"FIX: {lab} has unknown keys: {', '.join(extra)}.")
        if missing or extra:
            continue
        bad = False
        for k in KEYS:
            if not isinstance(o[k], str):
                fixes.append(f"FIX: {lab}.{k} must be a string.")
                bad = True
        if bad:
            continue
        for k, allowed in ENUMS.items():
            if o[k] not in allowed:
                fixes.append(f"FIX: {lab}.{k} = {o[k]!r} is not allowed. Use one of: {', '.join(allowed)}.")
                bad = True
        if o["order_no"] not in text:
            fixes.append(f"FIX: {lab}.order_no {o['order_no']!r} is not in the input. Copy it exactly.")
        if o["code_written"] not in text:
            fixes.append(f"FIX: {lab}.code_written {o['code_written']!r} is not in the input. Copy the 5 digits written on the order.")
        if bad:
            continue
        want_code = CODES[o["region"]][IDX[o["contrast"]]]
        if o["correct_code"] != want_code:
            fixes.append(f"FIX: {lab}.correct_code must be {want_code} for {o['region']} + {o['contrast']} (use the table, not the code on the order).")
        if o["contrast"] == "without" and o["egfr_check"] != "not_needed":
            fixes.append(f"FIX: {lab}.egfr_check must be not_needed when contrast is without.")
        if o["contrast"] != "without" and o["egfr_check"] == "not_needed":
            fixes.append(f"FIX: {lab}.egfr_check must be ok or low when contrast is {o['contrast']} (low means eGFR below 30).")
        want_reason = _derive_reason(o)
        if o["reason"] != want_reason:
            fixes.append(f"FIX: {lab}.reason should be {want_reason} given its own fields (first true rule in the reason list).")
        want_dec = "confirm" if o["reason"] == "none" else "hold"
        if o["decision"] != want_dec:
            fixes.append(f"FIX: {lab}.decision must be {want_dec} when reason is {o['reason']}.")
    return fixes


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a) == set(b) and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = [e.replace("FIX:", "FAIL:", 1) for e in check_runtime(case["input"], output)]
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            pass
    obj = _parse(output)
    if not isinstance(obj, dict):
        if not errors:
            errors.append("FAIL: Output is not a JSON object.")
        return errors
    if not _same(obj, exp):
        e_orders = exp.get("orders") if isinstance(exp, dict) else None
        g_orders = obj.get("orders")
        if isinstance(e_orders, list) and isinstance(g_orders, list):
            if len(e_orders) != len(g_orders):
                errors.append(f"FAIL: expected {len(e_orders)} orders, got {len(g_orders)}.")
            for i, (e, g) in enumerate(zip(e_orders, g_orders)):
                if not _same(e, g):
                    if isinstance(e, dict) and isinstance(g, dict):
                        for k in e:
                            if not _same(e.get(k), g.get(k)):
                                errors.append(f"FAIL: orders[{i}].{k} expected {e[k]!r}, got {g.get(k)!r}.")
                    else:
                        errors.append(f"FAIL: orders[{i}] differs from expected.")
        if not errors:
            errors.append("FAIL: Output differs from expected answer.")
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
