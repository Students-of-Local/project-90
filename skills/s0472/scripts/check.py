#!/usr/bin/env python3
"""Two-layer checker for s0472. Rejects empty, sentinel and wrong-shape output."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

KINDS = ("bar", "line", "histogram")
LABELS = ("mean", "min", "max")
SENTINELS = {"", "null", "none", "n/a", "na", "unknown", "tbd", "x", "todo", "..."}


def _parse(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if not text:
        return None, ["FIX: Output is empty."]
    if text.startswith("```"):
        return None, ["FIX: Remove markdown fences; return a bare JSON object."]
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return None, ["FIX: Output must be a single valid JSON object."]
    if not isinstance(obj, dict):
        return None, ["FIX: Top level must be a JSON object."]
    return obj, []


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_sentinel(v: Any) -> bool:
    return isinstance(v, str) and v.strip().lower() in SENTINELS


def check_runtime(case_input: Any, output: str) -> list[str]:
    obj, errs = _parse(output)
    if errs:
        return errs
    fixes: list[str] = []
    if set(obj.keys()) != {"report_summary", "chart"}:
        fixes.append("FIX: Top-level keys must be exactly report_summary and chart.")
        return fixes
    rs = obj["report_summary"]
    if not isinstance(rs, str) or not rs.strip() or _is_sentinel(rs):
        fixes.append("FIX: report_summary must be the department name.")
    chart = obj["chart"]
    if not isinstance(chart, dict) or set(chart.keys()) != {"kind", "title", "x_label", "y_label", "series"}:
        fixes.append("FIX: chart must have exactly kind, title, x_label, y_label, series.")
        return fixes
    if chart["kind"] not in KINDS:
        fixes.append("FIX: chart.kind must be bar, line or histogram.")
    for k in ("title", "y_label"):
        if not isinstance(chart[k], str) or not chart[k].strip() or _is_sentinel(chart[k]):
            fixes.append(f"FIX: chart.{k} must be a non-empty real string.")
    if chart["x_label"] != "Sample":
        fixes.append("FIX: chart.x_label must be the text Sample.")
    series = chart["series"]
    if not isinstance(series, list) or len(series) != 3:
        fixes.append("FIX: series must have exactly three entries.")
    else:
        for i, (entry, lab) in enumerate(zip(series, LABELS)):
            if not isinstance(entry, dict) or set(entry.keys()) != {"label", "value"}:
                fixes.append(f"FIX: series[{i}] must have exactly label and value.")
                continue
            if entry["label"] != lab:
                fixes.append(f"FIX: series[{i}].label must be {lab}.")
            if not _is_num(entry["value"]):
                fixes.append(f"FIX: series[{i}].value must be a finite JSON number, not a string.")
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(case["input"], output)
    if errors:
        return errors
    exp = case["expected"]
    obj = json.loads(output.strip())
    if obj["report_summary"] != exp["report_summary"]:
        errors.append("FAIL: report_summary differs from expected.")
    if obj["chart"]["kind"] != exp["chart"]["kind"]:
        errors.append("FAIL: chart.kind differs from expected.")
    if obj["chart"]["title"] != exp["chart"]["title"]:
        errors.append("FAIL: chart.title differs from expected.")
    if obj["chart"]["y_label"] != exp["chart"]["y_label"]:
        errors.append("FAIL: chart.y_label differs from expected.")
    for got, want in zip(obj["chart"]["series"], exp["chart"]["series"]):
        tol = 0.5 * 10 ** (-_decimals(want["value"]))
        if got["label"] != want["label"] or abs(got["value"] - want["value"]) > tol:
            errors.append(f"FAIL: series value for {want['label']} differs from expected.")
    return errors


def _decimals(x: float) -> int:
    s = repr(float(x))
    return len(s.split(".")[1]) if "." in s and "e" not in s else 0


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
