#!/usr/bin/env python3
"""Two-layer checker for the rate-metrics skill.

Layer 1 (runtime): input text + answer only. Layer 2 (grade): adds comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

CUES = {
    "on_time_delivery_rate": ["on-time delivery rate", "on time delivery"],
    "order_fulfillment_rate": ["order fulfillment rate", "orders filled complete"],
    "inventory_turns": ["inventory turns", "inventory turnover"],
    "defect_percentage": ["defect percentage", "percent defective"],
    "average_defects_per_batch": ["average defects per batch", "mean defects per batch"],
}
PERCENT = ("on_time_delivery_rate", "order_fulfillment_rate", "defect_percentage")
KEYS = {"company", "metric", "rows", "active_rows", "numerator", "denominator", "result"}
OUTCOMES = ("ok", "miss", "skip")
TOL = 0.001


def _isnum(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _text(ci: Any) -> str:
    return ci if isinstance(ci, str) else json.dumps(ci, ensure_ascii=False)


def _parse(output: Any):
    if not isinstance(output, str) or not output.strip():
        return None, ["FIX: Output is empty."]
    s = output.strip()
    if s.startswith("```"):
        return None, ["FIX: Remove the ``` fences; reply with the JSON object only."]
    try:
        data = json.loads(s)
    except ValueError:
        return None, ["FIX: Output is not a single valid JSON object. Remove any extra words."]
    if not isinstance(data, dict):
        return None, ["FIX: Output must be a JSON object."]
    return data, []


def _runtime(case_input: Any, output: Any):
    data, fixes = _parse(output)
    if data is None:
        return None, fixes
    text = _text(case_input)
    low = text.lower()
    keys = set(data.keys())
    if keys != KEYS:
        miss = sorted(KEYS - keys)
        extra = sorted(keys - KEYS)
        if miss:
            fixes.append("FIX: Missing keys: " + ", ".join(miss))
        if extra:
            fixes.append("FIX: Remove unknown keys: " + ", ".join(extra))
        return data, fixes
    comp = data["company"]
    if not isinstance(comp, str) or not comp or comp not in text:
        fixes.append("FIX: company must be the company name copied exactly from the report header.")
    metric = data["metric"]
    if metric not in CUES:
        fixes.append("FIX: metric must be one of: " + ", ".join(CUES))
        metric = None
    elif not any(c in low for c in CUES[metric]):
        fixes.append("FIX: metric does not match the metric named in the report title.")
    rows = data["rows"]
    nonskip = 0
    oks = 0
    rows_ok = isinstance(rows, list) and len(rows) > 0
    if not rows_ok:
        fixes.append("FIX: rows must be a non-empty list with one entry per log row.")
    else:
        for i, r in enumerate(rows):
            if not isinstance(r, dict) or set(r.keys()) != {"ref", "outcome"}:
                fixes.append(f"FIX: rows[{i}] must have exactly ref and outcome.")
                rows_ok = False
                continue
            if not isinstance(r["ref"], str) or not r["ref"] or r["ref"] not in text:
                fixes.append(f"FIX: rows[{i}].ref must be copied exactly from the log.")
            if r["outcome"] not in OUTCOMES:
                fixes.append(f"FIX: rows[{i}].outcome must be ok, miss or skip.")
                rows_ok = False
                continue
            if r["outcome"] != "skip":
                nonskip += 1
            if r["outcome"] == "ok":
                oks += 1
            if r["outcome"] == "miss" and metric in ("inventory_turns", "defect_percentage", "average_defects_per_batch"):
                fixes.append(f"FIX: rows[{i}] must be ok or skip for this metric; miss is not used.")
    ar = data["active_rows"]
    if not isinstance(ar, int) or isinstance(ar, bool):
        fixes.append("FIX: active_rows must be an integer.")
    elif rows_ok and ar != nonskip:
        fixes.append(f"FIX: active_rows must be the number of rows that are not skip ({nonskip}).")
    nums_ok = True
    for k in ("numerator", "denominator", "result"):
        if not _isnum(data[k]) or data[k] < 0:
            fixes.append(f"FIX: {k} must be a plain non-negative number (no quotes, no % sign).")
            nums_ok = False
    if metric and nums_ok and rows_ok and isinstance(ar, int) and not isinstance(ar, bool):
        num, den, res = data["numerator"], data["denominator"], data["result"]
        if metric in ("on_time_delivery_rate", "order_fulfillment_rate"):
            if abs(num - oks) > TOL:
                fixes.append(f"FIX: numerator must be the count of ok rows ({oks}).")
            if abs(den - nonskip) > TOL:
                fixes.append(f"FIX: denominator must be active_rows ({nonskip}).")
        if metric == "average_defects_per_batch" and abs(den - nonskip) > TOL:
            fixes.append(f"FIX: denominator must be active_rows ({nonskip}).")
        scale = 100 if metric in PERCENT else 1
        exp = num / den * scale if den > 0 else 0.0
        if abs(res - exp) > 0.011:
            fixes.append("FIX: result must equal numerator / denominator" + (" * 100" if scale == 100 else "") + f" (about {round(exp, 2)}).")
    return data, fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    return _runtime(case_input, output)[1]


def _same(exp: Any, got: Any, path: str, errs: list[str]) -> None:
    if isinstance(exp, bool):
        if not isinstance(got, bool) or got != exp:
            errs.append(f"FAIL: {path} should be {exp!r}.")
    elif isinstance(exp, (int, float)):
        if not _isnum(got):
            errs.append(f"FAIL: {path} should be a number.")
        elif not (abs(got - exp) < TOL):
            errs.append(f"FAIL: {path} has the wrong value.")
    elif isinstance(exp, str):
        if not isinstance(got, str) or got != exp:
            errs.append(f"FAIL: {path} has the wrong text.")
    elif isinstance(exp, list):
        if not isinstance(got, list) or len(got) != len(exp):
            errs.append(f"FAIL: {path} should be a list of {len(exp)} items.")
        else:
            for i, (e, g) in enumerate(zip(exp, got)):
                _same(e, g, f"{path}[{i}]", errs)
    elif isinstance(exp, dict):
        if not isinstance(got, dict) or set(got.keys()) != set(exp.keys()):
            errs.append(f"FAIL: {path} has the wrong keys.")
        else:
            for k in exp:
                _same(exp[k], got[k], f"{path}.{k}", errs)
    elif got != exp:
        errs.append(f"FAIL: {path} has the wrong value.")


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    data, errors = _runtime(case["input"], output)
    if data is None:
        return errors
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except ValueError:
            pass
    _same(exp, data, "answer", errors)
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
