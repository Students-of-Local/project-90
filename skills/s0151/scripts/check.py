#!/usr/bin/env python3
"""Two-layer checker for s0151 (store revenue, sales, expenses).

Layer 1 (runtime): input text + answer only. Layer 2 (grade): also compares with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

TOP_NUM = ["gross_sales", "refunds", "net_sales", "shipping_revenue", "total_revenue", "total_expenses", "net_profit"]
EXP_KEYS = ["cost_of_goods", "shipping_postage", "platform_fees", "advertising", "software", "other"]
TOP_KEYS = ["store", "gross_sales", "refunds", "net_sales", "shipping_revenue", "total_revenue", "expenses", "total_expenses", "net_profit"]
TOL = 0.005


def _isnum(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _load(output: Any):
    if not isinstance(output, str):
        return None, "FIX: Output must be text containing one JSON object."
    s = output.strip()
    if not s:
        return None, "FIX: Output is empty."
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s).strip()
    try:
        return json.loads(s), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Print only one JSON object, nothing before or after it."


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _load(output)
    if err:
        return [err]
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."]
    fixes: list[str] = []
    missing = [k for k in TOP_KEYS if k not in obj]
    extra = [k for k in obj if k not in TOP_KEYS]
    if missing:
        fixes.append("FIX: Missing keys: " + ", ".join(missing) + ".")
    if extra:
        fixes.append("FIX: Remove unknown keys: " + ", ".join(extra) + ".")
    if fixes:
        return fixes
    if not isinstance(obj["store"], str):
        fixes.append("FIX: store must be a string.")
    for k in TOP_NUM:
        if not _isnum(obj[k]):
            fixes.append("FIX: " + k + " must be a plain JSON number (no quotes, no $ sign).")
    ex = obj["expenses"]
    if not isinstance(ex, dict):
        fixes.append("FIX: expenses must be an object with the six category keys.")
        return fixes
    em = [k for k in EXP_KEYS if k not in ex]
    ee = [k for k in ex if k not in EXP_KEYS]
    if em:
        fixes.append("FIX: expenses is missing: " + ", ".join(em) + ".")
    if ee:
        fixes.append("FIX: expenses has unknown keys: " + ", ".join(ee) + ".")
    if not em and not ee:
        for k in EXP_KEYS:
            if not _isnum(ex[k]):
                fixes.append("FIX: expenses." + k + " must be a plain JSON number.")
    if fixes:
        return fixes
    text = str(case_input)
    if obj["store"] not in text or not obj["store"]:
        fixes.append("FIX: store must be copied exactly from the input header, same capital letters.")
    for k in TOP_NUM:
        if k != "net_profit" and obj[k] < 0:
            fixes.append("FIX: " + k + " cannot be negative.")
    for k in EXP_KEYS:
        if ex[k] < 0:
            fixes.append("FIX: expenses." + k + " cannot be negative.")
    if abs(obj["gross_sales"] - obj["refunds"] - obj["net_sales"]) > TOL:
        fixes.append("FIX: net_sales must equal gross_sales minus refunds.")
    if obj["refunds"] > obj["gross_sales"] + TOL:
        fixes.append("FIX: refunds cannot be larger than gross_sales.")
    if abs(obj["net_sales"] + obj["shipping_revenue"] - obj["total_revenue"]) > TOL:
        fixes.append("FIX: total_revenue must equal net_sales plus shipping_revenue.")
    if abs(sum(ex[k] for k in EXP_KEYS) - obj["total_expenses"]) > TOL:
        fixes.append("FIX: total_expenses must equal the sum of the six expense categories.")
    if abs(obj["total_revenue"] - obj["total_expenses"] - obj["net_profit"]) > TOL:
        fixes.append("FIX: net_profit must equal total_revenue minus total_expenses.")
    pcts = set(re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", text, re.I))
    if len(pcts) == 1:
        pct = float(next(iter(pcts)))
        fee = obj["net_sales"] * pct / 100.0
        if abs(fee - ex["platform_fees"]) > 0.011:
            fixes.append("FIX: platform_fees must be net_sales x " + next(iter(pcts)) + "% rounded to cents.")
    return fixes


def _cmp_num(name: str, got: Any, want: Any, errs: list[str]) -> None:
    if not _isnum(got):
        errs.append("FAIL: " + name + " must be a number.")
        return
    if not _isnum(want):
        errs.append("FAIL: bad expected for " + name + ".")
        return
    if abs(float(got) - float(want)) >= TOL:
        errs.append("FAIL: " + name + " is wrong.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _load(output)
    exp = case["expected"]
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer is unreadable."]
    errs: list[str] = []
    if set(obj.keys()) != set(exp.keys()):
        errs.append("FAIL: keys differ from the expected answer.")
        return errs
    if not isinstance(obj["store"], str) or obj["store"] != exp["store"]:
        errs.append("FAIL: store is wrong.")
    for k in TOP_NUM:
        _cmp_num(k, obj[k], exp[k], errs)
    if not isinstance(exp["expenses"], dict) or set(obj["expenses"].keys()) != set(exp["expenses"].keys()):
        errs.append("FAIL: expenses keys differ from the expected answer.")
        return errs
    for k in EXP_KEYS:
        _cmp_num("expenses." + k, obj["expenses"][k], exp["expenses"][k], errs)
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
