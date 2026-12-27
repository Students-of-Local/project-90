#!/usr/bin/env python3
"""Deterministic renderer for real-chartx-type-audit."""
from __future__ import annotations

import argparse
import json
import re
import sys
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


def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict or set(payload.keys()) != {"chart_family"}:
        return {"task_id": "real-chartx-type-audit", "status": "invalid", "error": "bad_shape"}
    raw = payload["chart_family"]
    if type(raw) is not str or not raw.strip():
        return {"task_id": "real-chartx-type-audit", "status": "invalid", "error": "bad_input"}
    k = re.sub(r"\s+", " ", raw.strip().lower())
    k = ALIASES.get(k, k)
    if k == "unreadable":
        return {"task_id": "real-chartx-type-audit", "status": "needs_more_data", "reason": "unreadable_image"}
    if k not in ENCODINGS:
        return {"task_id": "real-chartx-type-audit", "status": "invalid", "error": "bad_input"}
    return {
        "task_id": "real-chartx-type-audit",
        "status": "valid",
        "chart_family": k,
        "recommended_encoding": ENCODINGS[k],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=None)
    ap.add_argument("--output", default=None)
    args = ap.parse_args(argv)
    try:
        raw = Path(args.input).read_text(encoding="utf-8") if args.input else (Path(args.output).read_text(encoding="utf-8") if args.output else sys.stdin.read())
    except (OSError, UnicodeDecodeError):
        print("FIX: Could not read input.")
        return 1
    if not raw.strip():
        print('FIX: Empty output; emit {"chart_family":"<bar|line|pie|radar|box|area|unreadable>"}.')
        return 1
    try:
        data = json.loads(raw)
    except Exception:
        print('FIX: Malformed JSON; emit {"chart_family":"<bar|line|pie|radar|box|area|unreadable>"}.')
        return 1
    res = render(data)
    if res.get("error"):
        print('FIX: Emit exact key "chart_family" with one of: bar, line, pie, radar, box, area, unreadable.')
        return 1
    print(json.dumps(res, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
