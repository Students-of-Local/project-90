#!/usr/bin/env python3
"""Two-layer checker for s0533 (differential expression calls).

Layer 1 (runtime): sees only the input and the answer.
Layer 2 (grade): runtime + exact comparison with case["expected"].
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

CALLS = ["upregulated", "downregulated", "not_significant", "low_signal"]
VERDICTS = ["differential_expression_found", "no_differential_expression"]
COUNT_KEYS = {
    "up_count": "upregulated",
    "down_count": "downregulated",
    "not_significant_count": "not_significant",
    "low_signal_count": "low_signal",
}
TOP_KEYS = ["dataset_id", "calls", "up_count", "down_count",
            "not_significant_count", "low_signal_count", "verdict"]


def _parse(output: str) -> tuple[Any, str | None]:
    text = output.strip()
    if not text:
        return None, "FIX: Output is empty. Reply with one JSON object."
    if text.startswith("```") and text.endswith("```") and len(text) > 6:
        lines = text.split("\n")
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    try:
        return json.loads(text), None
    except Exception:
        return None, "FIX: Output is not valid JSON. Reply with exactly one JSON object and nothing else."


def _is_int(v: Any) -> bool:
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    return isinstance(v, float) and v == v and v not in (float("inf"), float("-inf")) and v.is_integer()


def _shape(obj: Any) -> list[str]:
    fixes: list[str] = []
    if not isinstance(obj, dict):
        return ["FIX: The answer must be a JSON object."]
    for k in TOP_KEYS:
        if k not in obj:
            fixes.append(f"FIX: Missing key `{k}`.")
    for k in obj:
        if k not in TOP_KEYS:
            fixes.append(f"FIX: Remove unknown key `{k}`.")
    if fixes:
        return fixes
    if not isinstance(obj["dataset_id"], str):
        fixes.append("FIX: `dataset_id` must be a string.")
    if not isinstance(obj["calls"], list):
        fixes.append("FIX: `calls` must be an array.")
    else:
        for i, item in enumerate(obj["calls"]):
            if not isinstance(item, dict) or set(item.keys()) != {"gene", "call"}:
                fixes.append(f"FIX: calls[{i}] must be an object with exactly `gene` and `call`.")
                continue
            if not isinstance(item["gene"], str):
                fixes.append(f"FIX: calls[{i}].gene must be a string.")
            if not isinstance(item["call"], str) or item["call"] not in CALLS:
                fixes.append(
                    f"FIX: calls[{i}].call must be one of {', '.join(CALLS)}.")
    for k in COUNT_KEYS:
        if not _is_int(obj[k]) or obj[k] < 0:
            fixes.append(f"FIX: `{k}` must be a whole number, 0 or more.")
    if not isinstance(obj["verdict"], str) or obj["verdict"] not in VERDICTS:
        fixes.append(f"FIX: `verdict` must be one of {', '.join(VERDICTS)}.")
    return fixes


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, err = _parse(output)
    if err:
        return [err]
    fixes = _shape(obj)
    if fixes:
        return fixes
    src = case_input if isinstance(case_input, str) else json.dumps(case_input)
    calls = obj["calls"]
    if obj["dataset_id"] not in src:
        fixes.append("FIX: `dataset_id` must be the dataset name copied exactly from the input header.")
    for i, item in enumerate(calls):
        if item["gene"] not in src:
            fixes.append(f"FIX: calls[{i}].gene `{item['gene']}` is not written like that in the input; copy names exactly.")
    tally = {c: 0 for c in CALLS}
    for item in calls:
        tally[item["call"]] += 1
    for k, c in COUNT_KEYS.items():
        if int(obj[k]) != tally[c]:
            fixes.append(f"FIX: `{k}` is {obj[k]} but {tally[c]} rows are called {c}. Recount.")
    expected_verdict = (
        "differential_expression_found"
        if tally["upregulated"] + tally["downregulated"] >= 1
        else "no_differential_expression"
    )
    if obj["verdict"] != expected_verdict:
        fixes.append(f"FIX: `verdict` should be {expected_verdict} given your calls.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    obj, _ = _parse(output)
    exp = case.get("expected")
    if isinstance(exp, str):
        try:
            exp = json.loads(exp)
        except Exception:
            return ["FAIL: expected answer is not valid JSON."]
    if not isinstance(exp, dict):
        return ["FAIL: expected answer missing."]
    errs: list[str] = []
    if set(obj.keys()) != set(exp.keys()):
        errs.append("FAIL: keys differ from the expected answer.")
    if obj.get("dataset_id") != exp.get("dataset_id"):
        errs.append("FAIL: dataset_id differs from expected.")
    ec = exp.get("calls", [])
    oc = obj.get("calls", [])
    if len(oc) != len(ec):
        errs.append(f"FAIL: expected {len(ec)} calls, got {len(oc)}.")
    else:
        for i, (a, b) in enumerate(zip(oc, ec)):
            if a.get("gene") != b.get("gene"):
                errs.append(f"FAIL: calls[{i}].gene differs from expected.")
            if a.get("call") != b.get("call"):
                errs.append(f"FAIL: calls[{i}].call is {a.get('call')}, expected {b.get('call')}.")
    for k in COUNT_KEYS:
        if not _is_int(obj.get(k)) or int(obj[k]) != int(exp[k]):
            errs.append(f"FAIL: {k} differs from expected.")
    if obj.get("verdict") != exp.get("verdict"):
        errs.append("FAIL: verdict differs from expected.")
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
