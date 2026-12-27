#!/usr/bin/env python3
"""Clean-room independent verifier for real-chartx-type-audit."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

ENCODINGS = {
    "bar": "categorical_bar_heights",
    "line": "ordered_series_points",
    "pie": "part_to_whole_slices",
    "radar": "radial_multi_axis_polygon",
    "box": "quartile_whisker_distribution",
    "area": "filled_cumulative_series",
}

ALIASES = {
    "bar_chart": "bar", "bar chart": "bar", "column": "bar", "grouped_bar": "bar", "stacked_bar": "bar",
    "line_chart": "line", "line chart": "line",
    "pie_chart": "pie", "pie chart": "pie", "donut": "pie", "ring": "pie", "rings": "pie",
    "radar_chart": "radar", "radar chart": "radar", "spider": "radar", "spider_chart": "radar",
    "box_plot": "box", "box plot": "box", "boxplot": "box", "box_and_whisker": "box",
    "area_chart": "area", "area chart": "area", "stacked_area": "area",
    "unreadable_image": "unreadable", "unknown": "unreadable", "blurry": "unreadable", "blank": "unreadable",
}


def compute_out(doc: dict[str, Any]) -> dict[str, Any]:
    raw = doc["chart_family"]
    k = re.sub(r"\s+", " ", raw.strip().lower())
    k = ALIASES.get(k, k)
    if k == "unreadable":
        return {"task_id": "real-chartx-type-audit", "status": "needs_more_data", "reason": "unreadable_image"}
    return {
        "task_id": "real-chartx-type-audit",
        "status": "valid",
        "chart_family": k,
        "recommended_encoding": ENCODINGS[k],
    }


def check_runtime(case: dict[str, Any], output: str) -> list[str]:
    del case
    s = (output or "").strip()
    if not s:
        return ['FIX: Empty output; emit {"chart_family":"<bar|line|pie|radar|box|area|unreadable>"}.']
    try:
        obj = json.loads(s)
    except Exception as exc:
        return [f"FIX: Malformed JSON ({type(exc).__name__})."]
    if type(obj) is not dict:
        return ["FIX: Root value must be a JSON object."]
    if "task_id" in obj and "status" in obj:
        if obj.get("task_id") != "real-chartx-type-audit":
            return ["FIX: task_id must be real-chartx-type-audit."]
        st = obj.get("status")
        if st == "needs_more_data":
            return [] if set(obj.keys()) == {"task_id", "status", "reason"} and obj.get("reason") == "unreadable_image" else ["FIX: Invalid refusal shape."]
        if st == "valid":
            fam = obj.get("chart_family")
            if set(obj.keys()) != {"task_id", "status", "chart_family", "recommended_encoding"} or fam not in ENCODINGS or obj.get("recommended_encoding") != ENCODINGS[fam]:
                return ["FIX: Invalid valid output shape or encoding."]
            return []
        return ["FIX: Invalid status value."]
    if set(obj.keys()) != {"chart_family"}:
        return ['FIX: Emit exact JSON {"chart_family":"<bar|line|pie|radar|box|area|unreadable>"}.']
    raw = obj["chart_family"]
    if type(raw) is not str or not raw.strip():
        return ['FIX: chart_family must be a string.']
    k = ALIASES.get(re.sub(r"\s+", " ", raw.strip().lower()), re.sub(r"\s+", " ", raw.strip().lower()))
    if k != "unreadable" and k not in ENCODINGS:
        return ["FIX: chart_family must be one of: bar, line, pie, radar, box, area, unreadable."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    rt = check_runtime(case, output)
    if rt:
        return rt
    doc = json.loads(output.strip())
    got = compute_out(doc) if set(doc.keys()) == {"chart_family"} else doc
    exp = case.get("expected")
    if got != exp:
        return ["FIX: chart_family classification does not match expected."]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    ap.add_argument("--mode", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade.")
        return 1
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case, out) if phase == "runtime" else check_grade(case, out)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
