#!/usr/bin/env python3
"""Deterministic renderer: one bounded JSON chart card in, one publication-grade editorial SVG out.

The <=3B student only copies the brief into a flat card (chart_type, title, subtitle,
x_label, y_label, source_note, accent_color, categories, data_lines). `data_lines` holds
each DATA row verbatim ("Name: 1, 2, 3"); this script parses the names and numbers, so
the student never builds nested series objects or number arrays. This script owns every
mechanical decision that makes a chart look published: nice axis ticks, thousands
separators, one accent plus warm neutrals, horizontal gridlines only, no top or right
spine, direct series labels, a finding title, and a source footnote.

It never writes files. It prints the SVG on stdout, or FIX: lines and exit code 1.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

W = 760
H = 480
PLOT_X0 = 104.0
PLOT_Y0 = 148.0
PLOT_X1 = 716.0
PLOT_Y1 = 384.0
PLOT_W = PLOT_X1 - PLOT_X0
PLOT_H = PLOT_Y1 - PLOT_Y0

INK = "#2E2A24"
MUTED = "#6E675C"
FAINT = "#8A8375"
GRID = "#E7E0D4"
AXIS = "#4A443B"
PAPER = "#FFFFFF"
WHITE = "#FFFFFF"
DECREASE = "#C9BDAA"
HEAT_LOW = "#F4EEE3"

PALETTE = (
    "#1F6F5C",
    "#A3471F",
    "#2F4B7C",
    "#3F6B3A",
    "#6B3F73",
    "#8A6D1F",
    "#2B6E8C",
    "#7A3E4A",
)
NEUTRALS = ("#8C8271", "#BEB2A0", "#5F594E")

CHART_TYPES = (
    "line",
    "bar",
    "grouped_bar",
    "stacked_bar",
    "scatter",
    "area",
    "histogram",
    "waterfall",
    "heatmap",
)
CARD_KEYS = (
    "chart_type",
    "title",
    "subtitle",
    "x_label",
    "y_label",
    "source_note",
    "accent_color",
    "categories",
    "data_lines",
)
SERIES_KEYS = (
    "chart_type",
    "title",
    "subtitle",
    "x_label",
    "y_label",
    "source_note",
    "accent_color",
    "categories",
    "series",
)
REQUIRED_KEYS = CARD_KEYS
DATA_NUMBER_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")

TITLE_SIZE = 20
BODY_SIZE = 12
TICK_SIZE = 11
SOURCE_SIZE = 11

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def _as_number(value: object) -> float | None:
    """Accept a JSON number or a plain numeric string; reject bools, NaN and infinity."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        out = float(value)
    elif isinstance(value, str):
        text = value.strip().replace(",", "")
        if not re.fullmatch(r"-?\d+(?:\.\d+)?", text):
            return None
        out = float(text)
    else:
        return None
    if not math.isfinite(out):
        return None
    return out


def _fmt(value: float) -> str:
    if abs(value) < 1e-9:
        value = 0.0
    if abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,}"
    text = f"{value:,.3f}".rstrip("0").rstrip(".")
    return text


def _est_width(text: str, size: float) -> float:
    return 0.56 * size * len(text)


def _wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    words = str(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else current + " " + word
        if len(candidate) <= max_chars or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        merged = " ".join(lines)
        cut = max_chars * max_lines - 1
        lines = [merged[:cut] + "\u2026"]
    return lines


def _hex_rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _mix(color_a: str, color_b: str, t: float) -> str:
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    a = _hex_rgb(color_a)
    b = _hex_rgb(color_b)
    return "#" + "".join(f"{round(a[i] + (b[i] - a[i]) * t):02X}" for i in range(3))


def _luma(color: str) -> float:
    r, g, b = _hex_rgb(color)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def _nice_step(raw: float) -> float:
    if not math.isfinite(raw) or raw <= 0:
        return 1.0
    exponent = math.floor(math.log10(raw))
    fraction = raw / (10.0**exponent)
    if fraction <= 1.0:
        mantissa = 1.0
    elif fraction <= 2.0:
        mantissa = 2.0
    elif fraction <= 2.5:
        mantissa = 2.5
    elif fraction <= 5.0:
        mantissa = 5.0
    else:
        mantissa = 10.0
    return mantissa * (10.0**exponent)


def _ticks(low: float, high: float) -> list[float]:
    span = high - low
    if span <= 0:
        span = 1.0
    step = _nice_step(span / 4.0)
    start = math.floor(low / step + 1e-9) * step
    end = math.ceil(high / step - 1e-9) * step
    values: list[float] = []
    value = start
    while value <= end + step * 0.001 and len(values) < 12:
        values.append(round(value, 6))
        value += step
    return values


def _series_colors(accent: str, count: int) -> list[str]:
    colors = [accent]
    for neutral in NEUTRALS:
        if len(colors) >= count:
            break
        colors.append(neutral)
    while len(colors) < count:
        colors.append(NEUTRALS[-1])
    return colors


def validate_card(card: object) -> tuple[dict | None, list[str]]:
    """Normalise and bound one chart card. Every FIX line names the field and the rule."""
    if not isinstance(card, dict):
        return None, [
            "FIX: Output must be one JSON object with keys: "
            + ", ".join(REQUIRED_KEYS)
            + "."
        ]

    if "series" in card and "data_lines" in card:
        return None, [
            "FIX: Use data_lines only. Remove the nested series key; copy each DATA row into data_lines."
        ]
    data_mode = "series" not in card
    keys = CARD_KEYS if data_mode else SERIES_KEYS
    extra = [key for key in card if key not in keys]
    if extra:
        return None, [
            "FIX: Remove unknown keys: "
            + ", ".join(sorted(extra))
            + ". Use exactly these 9 keys: "
            + ", ".join(keys)
            + "."
        ]

    missing = [key for key in keys if key not in card]
    if missing:
        return None, [
            "FIX: Missing required keys: "
            + ", ".join(missing)
            + ". Use exactly these 9 keys: "
            + ", ".join(keys)
            + "."
        ]

    fixes: list[str] = []
    chart_type = str(card["chart_type"]).strip().lower()
    if chart_type not in CHART_TYPES:
        fixes.append(
            "FIX: chart_type must be exactly one of: " + ", ".join(CHART_TYPES) + "."
        )

    for key in ("title", "subtitle", "x_label", "y_label", "source_note"):
        value = card[key]
        if not isinstance(value, str) or not value.strip():
            fixes.append(
                f"FIX: `{key}` must be a non-empty string copied from the brief."
            )
            continue
        if len(value) > 180:
            fixes.append(f"FIX: `{key}` is too long; keep it under 180 characters.")

    accent = str(card["accent_color"]).strip().upper()
    if not HEX_RE.fullmatch(accent) or accent not in PALETTE:
        fixes.append(
            "FIX: accent_color must be one of these palette hex values: "
            + ", ".join(PALETTE)
            + "."
        )

    categories = card["categories"]
    if not isinstance(categories, list):
        fixes.append("FIX: `categories` must be a JSON array of label strings.")
        categories = []
    elif not 2 <= len(categories) <= 10:
        fixes.append("FIX: `categories` must hold between 2 and 10 labels.")
    clean_categories: list[str] = []
    for item in categories:
        if not isinstance(item, str) or not item.strip():
            fixes.append("FIX: every `categories` entry must be a non-empty string.")
            clean_categories.append("")
        elif len(item) > 18:
            fixes.append("FIX: category labels must be 18 characters or fewer.")
            clean_categories.append(item.strip())
        else:
            clean_categories.append(item.strip())

    if data_mode:
        raw_lines = card["data_lines"]
        raw_series: list[dict] = []
        if not isinstance(raw_lines, list):
            fixes.append(
                "FIX: `data_lines` must be a JSON array of strings, one string per DATA row."
            )
            raw_lines = []
        elif not 1 <= len(raw_lines) <= 4:
            fixes.append("FIX: `data_lines` must hold between 1 and 4 DATA rows.")
        for index, line in enumerate(raw_lines):
            if not isinstance(line, str) or not line.strip():
                fixes.append(
                    f"FIX: data_lines[{index}] must copy one whole DATA row as a string, like \"Name: 1, 2, 3\"."
                )
                continue
            if ":" not in line:
                fixes.append(
                    f"FIX: data_lines[{index}] must include the row name, a colon, and every number, like \"Name: 1, 2, 3\"."
                )
                continue
            name, rest = line.split(":", 1)
            numbers = [_as_number(token) for token in DATA_NUMBER_RE.findall(rest)]
            if not name.strip():
                fixes.append(
                    f"FIX: data_lines[{index}] is missing the series name before the colon."
                )
                continue
            if not numbers:
                fixes.append(
                    f"FIX: data_lines[{index}] must copy every number on that DATA row, exactly as written."
                )
                continue
            raw_series.append({"name": name.strip(), "values": numbers})
    else:
        raw_series = card["series"]
        if not isinstance(raw_series, list):
            fixes.append("FIX: `series` must be a JSON array of {name, values} objects.")
            raw_series = []
        elif not 1 <= len(raw_series) <= 4:
            fixes.append("FIX: `series` must hold between 1 and 4 series.")

    clean_series: list[dict] = []
    for index, entry in enumerate(raw_series):
        where = f"data_lines[{index}]" if data_mode else f"series[{index}]"
        if not isinstance(entry, dict):
            fixes.append(f"FIX: {where} must be a DATA row copied as a string.")
            continue
        if not data_mode:
            extra_keys = [key for key in entry if key not in ("name", "values")]
            if extra_keys:
                fixes.append(
                    f"FIX: {where} has unknown keys ({', '.join(sorted(extra_keys))}); keep only name and values."
                )
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            fixes.append(f"FIX: {where} is missing its series name.")
            name = str(name or "")
        values_raw = entry.get("values")
        if not isinstance(values_raw, list):
            fixes.append(f"FIX: {where} has no numbers to copy.")
            values_raw = []
        values: list[float] = []
        for value in values_raw:
            number = _as_number(value)
            if number is None:
                fixes.append(
                    f"FIX: {where} has a value that is not a plain number; copy the DATA numbers exactly."
                )
                number = 0.0
            values.append(number)
        if len(values) != len(clean_categories):
            fixes.append(
                f"FIX: {where} has {len(values)} values but there are {len(clean_categories)} categories; "
                "copy every number on that DATA row."
            )
        clean_series.append({"name": name.strip(), "values": values})

    if fixes:
        return None, fixes

    if chart_type in ("stacked_bar", "area", "histogram"):
        for series in clean_series:
            if any(value < 0 for value in series["values"]):
                return None, [
                    f"FIX: chart_type {chart_type} needs values that are zero or greater; negative values are not supported."
                ]

    if chart_type == "waterfall":
        values = clean_series[0]["values"]
        total = values[0] + sum(values[1:-1])
        if abs(total - values[-1]) > 0.005:
            return None, [
                "FIX: the waterfall closing total does not equal the opening value plus the middle deltas. "
                "Recheck the DATA row: last value = first value + every middle value."
            ]

    normalised = {
        "chart_type": chart_type,
        "title": str(card["title"]).strip(),
        "subtitle": str(card["subtitle"]).strip(),
        "x_label": str(card["x_label"]).strip(),
        "y_label": str(card["y_label"]).strip(),
        "source_note": str(card["source_note"]).strip(),
        "accent_color": accent,
        "categories": clean_categories,
        "series": clean_series,
    }
    return normalised, []


def _text_block(
    role: str,
    x: float,
    y: float,
    lines: list[str],
    size: float,
    fill: str,
    anchor: str = "start",
    weight: str = "400",
    line_height: float | None = None,
    rotate: float | None = None,
) -> dict:
    return {
        "role": role,
        "x": round(x, 2),
        "y": round(y, 2),
        "lines": lines,
        "size": size,
        "fill": fill,
        "anchor": anchor,
        "weight": weight,
        "line_height": line_height if line_height is not None else size + 6,
        "rotate": rotate,
    }


def _line_path(points: list[tuple[float, float]]) -> str:
    if not points:
        return ""
    head = f"M{points[0][0]:.2f},{points[0][1]:.2f}"
    rest = "".join(f" L{x:.2f},{y:.2f}" for x, y in points[1:])
    return head + rest


def build_scene(card: dict) -> dict:
    """Turn one normalised card into a deterministic scene graph (the single layout source)."""
    chart_type = card["chart_type"]
    categories = card["categories"]
    series = card["series"]
    accent = card["accent_color"]
    colors = _series_colors(accent, len(series))
    n_cat = len(categories)
    n_ser = len(series)

    texts: list[dict] = []
    marks: list[dict] = []
    connectors: list[dict] = []
    grid: list[float] = []
    y_ticks: list[dict] = []
    x_ticks: list[dict] = []
    baseline_y = PLOT_Y1

    title_lines = _wrap(card["title"], 56, 2)
    title_size = TITLE_SIZE
    if len(title_lines) > 1 and max(len(line) for line in title_lines) > 52:
        title_size = 19
    texts.append(
        _text_block(
            "title", 40, 36, title_lines, title_size, INK, weight="600", line_height=24
        )
    )
    subtitle_lines = _wrap(card["subtitle"], 100, 2)
    texts.append(
        _text_block(
            "subtitle",
            40,
            36 + 24 * len(title_lines) + 14,
            subtitle_lines,
            BODY_SIZE,
            MUTED,
        )
    )

    def ymap(value: float, low: float, high: float) -> float:
        span = high - low
        if span <= 0:
            span = 1.0
        return PLOT_Y1 - (value - low) / span * PLOT_H

    def xmap_band(index: int) -> float:
        return PLOT_X0 + PLOT_W * (index + 0.5) / n_cat

    if chart_type == "heatmap":
        cell_w = PLOT_W / n_cat
        cell_h = PLOT_H / n_ser
        flat = [value for entry in series for value in entry["values"]]
        low = min(flat)
        high = max(flat)
        span = (high - low) if high > low else 1.0
        for row_index, entry in enumerate(series):
            row_y = PLOT_Y0 + row_index * cell_h
            for col_index, value in enumerate(entry["values"]):
                t = (value - low) / span
                fill = _mix(HEAT_LOW, accent, 0.10 + 0.82 * t)
                cell_x = PLOT_X0 + col_index * cell_w
                marks.append(
                    {
                        "kind": "rect",
                        "x": cell_x + 1.0,
                        "y": row_y + 1.0,
                        "w": cell_w - 2.0,
                        "h": cell_h - 2.0,
                        "fill": fill,
                        "role": "cell",
                    }
                )
                texts.append(
                    _text_block(
                        "cell-value",
                        cell_x + cell_w / 2,
                        row_y + cell_h / 2 + 4,
                        [_fmt(value)],
                        12,
                        WHITE if _luma(fill) < 0.62 else INK,
                        anchor="middle",
                    )
                )
        for col_index, label in enumerate(categories):
            x_ticks.append(
                {
                    "x": PLOT_X0 + col_index * cell_w + cell_w / 2,
                    "label": label,
                    "rotate": 0.0,
                }
            )
        for row_index, entry in enumerate(series):
            texts.append(
                _text_block(
                    "rowlabel",
                    PLOT_X0 - 10,
                    PLOT_Y0 + row_index * cell_h + cell_h / 2 + 4,
                    [entry["name"]],
                    TICK_SIZE,
                    INK,
                    anchor="end",
                )
            )
        scale_x = PLOT_X1 - 104
        texts.append(
            _text_block(
                "scale-label", scale_x - 8, 128, ["Low"], 10, FAINT, anchor="end"
            )
        )
        for step in range(5):
            shade = _mix(HEAT_LOW, accent, 0.10 + 0.82 * (step / 4.0))
            marks.append(
                {
                    "kind": "rect",
                    "x": scale_x + step * 16,
                    "y": 118,
                    "w": 15,
                    "h": 9,
                    "fill": shade,
                    "role": "scale",
                }
            )
        texts.append(
            _text_block("scale-label", scale_x + 5 * 16 + 4, 128, ["High"], 10, FAINT)
        )
        y_ticks = []
        baseline_y = PLOT_Y1
    else:
        cumulative: list[float] = []
        if chart_type == "waterfall":
            running = series[0]["values"][0]
            cumulative = [running]
            for delta in series[0]["values"][1:-1]:
                running += delta
                cumulative.append(running)
        if chart_type == "stacked_bar":
            totals = []
            for index in range(n_cat):
                total = 0.0
                for entry in series:
                    total += max(0.0, entry["values"][index])
                totals.append(total)
            low = 0.0
            high = max(totals) if totals else 1.0
        elif chart_type == "waterfall":
            values = series[0]["values"]
            lows = [0.0, values[0], values[-1]] + [min(0.0, v) for v in cumulative]
            highs = [0.0, values[0], values[-1]] + cumulative
            low = min(lows)
            high = max(highs)
        else:
            flat = [value for entry in series for value in entry["values"]]
            low = min(flat + [0.0])
            high = max(flat + [0.0])
        if high - low < 1e-9:
            high = low + 1.0
        tick_values = _ticks(low, high)
        low, high = tick_values[0], tick_values[-1]
        for value in tick_values:
            tick_y = ymap(value, low, high)
            y_ticks.append({"y": tick_y, "label": _fmt(value)})
            if abs(value) > 1e-9 and tick_y > PLOT_Y0 + 2.0:
                grid.append(tick_y)
        baseline_y = ymap(0.0, low, high)

        band = PLOT_W / n_cat
        if chart_type == "scatter":
            numeric = [_as_number(label) for label in categories]
            if all(value is not None for value in numeric):
                x_low = min(numeric)
                x_high = max(numeric)
                if x_high <= x_low:
                    x_high = x_low + 1.0
                positions = [
                    PLOT_X0 + (float(value) - x_low) / (x_high - x_low) * PLOT_W
                    for value in numeric
                ]
            else:
                positions = [xmap_band(index) for index in range(n_cat)]
            for series_index, entry in enumerate(series):
                for cat_index, value in enumerate(entry["values"]):
                    marks.append(
                        {
                            "kind": "point",
                            "x": positions[cat_index],
                            "y": ymap(value, low, high),
                            "r": 4.2,
                            "fill": colors[series_index],
                            "role": "point",
                        }
                    )
            for cat_index, label in enumerate(categories):
                x_ticks.append(
                    {"x": positions[cat_index], "label": label, "rotate": 0.0}
                )
        elif chart_type in ("line", "area"):
            if chart_type == "area":
                stacked: list[list[float]] = []
                running = [0.0] * n_cat
                for entry in series:
                    running = [
                        running[i] + max(0.0, entry["values"][i]) for i in range(n_cat)
                    ]
                    stacked.append(list(running))
                lower = [0.0] * n_cat
                for series_index, entry in enumerate(series):
                    upper = stacked[series_index]
                    points_upper = [
                        (xmap_band(i), ymap(upper[i], low, high)) for i in range(n_cat)
                    ]
                    points_lower = [
                        (xmap_band(i), ymap(lower[i], low, high))
                        for i in range(n_cat - 1, -1, -1)
                    ]
                    area_path = _line_path(points_upper + points_lower) + " Z"
                    marks.append(
                        {
                            "kind": "path",
                            "d": area_path,
                            "fill": colors[series_index],
                            "stroke": "none",
                            "width": 0.0,
                            "opacity": 0.16 if series_index == 0 else 0.12,
                            "role": "area",
                        }
                    )
                    marks.append(
                        {
                            "kind": "path",
                            "d": _line_path(points_upper),
                            "fill": "none",
                            "stroke": colors[series_index],
                            "width": 2.2 if series_index == 0 else 1.8,
                            "opacity": 1.0,
                            "role": "line",
                        }
                    )
                    lower = upper
            else:
                for series_index, entry in enumerate(series):
                    points = [
                        (xmap_band(i), ymap(value, low, high))
                        for i, value in enumerate(entry["values"])
                    ]
                    marks.append(
                        {
                            "kind": "path",
                            "d": _line_path(points),
                            "fill": "none",
                            "stroke": colors[series_index],
                            "width": 2.4 if series_index == 0 else 1.8,
                            "opacity": 1.0,
                            "role": "line",
                        }
                    )
            for cat_index, label in enumerate(categories):
                x_ticks.append(
                    {"x": xmap_band(cat_index), "label": label, "rotate": 0.0}
                )
        elif chart_type in (
            "bar",
            "histogram",
            "waterfall",
            "grouped_bar",
            "stacked_bar",
        ):
            bar_width = band * 0.62
            if chart_type == "histogram":
                bar_width = band
            for cat_index, label in enumerate(categories):
                x_ticks.append(
                    {"x": xmap_band(cat_index), "label": label, "rotate": 0.0}
                )
            if chart_type == "waterfall":
                values = series[0]["values"]
                bar_width = band * 0.56
                for cat_index, value in enumerate(values):
                    center = xmap_band(cat_index)
                    if cat_index == 0:
                        start, end = 0.0, value
                    elif cat_index == len(values) - 1:
                        start, end = 0.0, value
                    else:
                        start, end = (
                            cumulative[cat_index - 1],
                            cumulative[cat_index - 1] + value,
                        )
                    top = ymap(max(start, end), low, high)
                    height = abs(ymap(start, low, high) - ymap(end, low, high))
                    fill = (
                        accent
                        if cat_index in (0, len(values) - 1)
                        else (accent if value >= 0 else DECREASE)
                    )
                    marks.append(
                        {
                            "kind": "rect",
                            "x": center - bar_width / 2,
                            "y": top,
                            "w": bar_width,
                            "h": max(1.0, height),
                            "fill": fill,
                            "role": "bar",
                        }
                    )
                    if 0 < cat_index < len(values) - 1:
                        connectors.append(
                            {
                                "kind": "connector",
                                "x1": center + bar_width / 2,
                                "y": ymap(cumulative[cat_index - 1], low, high),
                                "x2": xmap_band(cat_index + 1) - bar_width / 2,
                            }
                        )
            elif chart_type == "stacked_bar":
                running = [0.0] * n_cat
                for series_index, entry in enumerate(series):
                    for cat_index, value in enumerate(entry["values"]):
                        amount = max(0.0, value)
                        if amount <= 0:
                            continue
                        y_top = ymap(running[cat_index] + amount, low, high)
                        y_bottom = ymap(running[cat_index], low, high)
                        marks.append(
                            {
                                "kind": "rect",
                                "x": xmap_band(cat_index) - bar_width / 2,
                                "y": y_top,
                                "w": bar_width,
                                "h": max(1.0, y_bottom - y_top),
                                "fill": colors[series_index],
                                "role": "bar",
                            }
                        )
                        running[cat_index] += amount
            else:
                group_with_multiple = n_ser > 1
                if group_with_multiple:
                    group_w = band * 0.78
                    slot = group_w / n_ser
                    width_each = slot * 0.88
                for series_index, entry in enumerate(series):
                    for cat_index, value in enumerate(entry["values"]):
                        center = xmap_band(cat_index)
                        if group_with_multiple:
                            left = (
                                center
                                - group_w / 2
                                + slot * series_index
                                + (slot - width_each) / 2
                            )
                            width_use = width_each
                        else:
                            left = center - bar_width / 2
                            width_use = bar_width
                        top = ymap(max(0.0, value), low, high)
                        bottom = ymap(min(0.0, value), low, high)
                        marks.append(
                            {
                                "kind": "rect",
                                "x": left,
                                "y": top,
                                "w": width_use,
                                "h": max(1.0, bottom - top),
                                "fill": colors[series_index],
                                "role": "bar",
                            }
                        )

    # Direct series labels: end-of-line for line/area/scatter, an inline swatch row for marks.
    if chart_type in ("line", "area", "scatter"):
        anchors: list[dict] = []
        for series_index, entry in enumerate(series):
            last_x = PLOT_X1 - 4 if chart_type == "scatter" else xmap_band(n_cat - 1)
            anchors.append(
                {
                    "x": last_x,
                    "y": ymap(entry["values"][-1], low, high),
                    "name": entry["name"],
                    "index": series_index,
                }
            )
        ordered = sorted(anchors, key=lambda item: item["y"])
        cursor = PLOT_Y0 + 10
        for item in ordered:
            item["y"] = max(item["y"] - 9, cursor)
            cursor = item["y"] + 15
        for item in ordered:
            width = _est_width(item["name"], TICK_SIZE)
            fits_right = item["x"] + 9 + width <= W - 10
            anchor = "start" if fits_right else "end"
            text_x = item["x"] + 9 if fits_right else item["x"] - 9
            texts.append(
                _text_block(
                    "series-label",
                    text_x,
                    min(item["y"] + 4, PLOT_Y1 - 4),
                    [item["name"]],
                    TICK_SIZE,
                    colors[item["index"]],
                    anchor=anchor,
                )
            )
    elif chart_type != "heatmap":
        cursor_x = 40.0
        row_y = 124.0
        for series_index, entry in enumerate(series):
            width = _est_width(entry["name"], TICK_SIZE)
            if cursor_x + 14 + width > PLOT_X1 and cursor_x > 40.0:
                break
            marks.append(
                {
                    "kind": "rect",
                    "x": cursor_x,
                    "y": row_y - 9,
                    "w": 9,
                    "h": 9,
                    "fill": colors[series_index],
                    "role": "swatch",
                }
            )
            texts.append(
                _text_block(
                    "series-label",
                    cursor_x + 14,
                    row_y,
                    [entry["name"]],
                    TICK_SIZE,
                    INK,
                )
            )
            cursor_x += 14 + width + 24

    texts.append(
        _text_block(
            "x-label",
            (PLOT_X0 + PLOT_X1) / 2,
            430,
            [card["x_label"]],
            BODY_SIZE,
            INK,
            anchor="middle",
        )
    )
    texts.append(
        _text_block(
            "y-label",
            22,
            (PLOT_Y0 + PLOT_Y1) / 2,
            [card["y_label"]],
            BODY_SIZE,
            INK,
            anchor="middle",
            rotate=-90,
        )
    )
    source_lines = _wrap(card["source_note"], 108, 2)
    texts.append(_text_block("source", 40, 456, source_lines, SOURCE_SIZE, FAINT))

    return {
        "chart_type": chart_type,
        "plot": {"x0": PLOT_X0, "y0": PLOT_Y0, "x1": PLOT_X1, "y1": PLOT_Y1},
        "marks": marks,
        "connectors": connectors,
        "grid": grid,
        "baseline_y": baseline_y,
        "y_ticks": y_ticks,
        "x_ticks": x_ticks,
        "texts": texts,
        "width": W,
        "height": H,
        "aria": card["title"] + ". " + card["subtitle"],
    }


def _card_comment(card: dict) -> str:
    payload = json.dumps(card, separators=(",", ":"), ensure_ascii=True)
    return payload.replace("--", "\\u002d\\u002d")


def render_svg(card: dict) -> str:
    """Render one normalised card to an SVG document string."""
    scene = build_scene(card)
    plot = scene["plot"]
    out: list[str] = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{scene["width"]}" height="{scene["height"]}" '
        f'viewBox="0 0 {scene["width"]} {scene["height"]}" role="img" aria-label="{_esc(scene["aria"])}">'
    )
    out.append(f"<!--p90-card {_card_comment(card)}-->")
    out.append(
        f'<g data-role="plot" data-x0="{plot["x0"]:.2f}" data-y0="{plot["y0"]:.2f}" '
        f'data-x1="{plot["x1"]:.2f}" data-y1="{plot["y1"]:.2f}">'
    )
    for tick_y in scene["grid"]:
        out.append(
            f'<line class="grid" data-role="grid" x1="{plot["x0"]:.2f}" y1="{tick_y:.2f}" '
            f'x2="{plot["x1"]:.2f}" y2="{tick_y:.2f}" stroke="{GRID}" stroke-width="1"/>'
        )
    out.append(
        f'<line class="axis" data-role="axis" data-edge="bottom" x1="{plot["x0"]:.2f}" y1="{scene["baseline_y"]:.2f}" '
        f'x2="{plot["x1"]:.2f}" y2="{scene["baseline_y"]:.2f}" stroke="{AXIS}" stroke-width="1.2"/>'
    )
    for connector in scene["connectors"]:
        out.append(
            f'<line class="connector" data-role="connector" x1="{connector["x1"]:.2f}" y1="{connector["y"]:.2f}" '
            f'x2="{connector["x2"]:.2f}" y2="{connector["y"]:.2f}" stroke="{FAINT}" stroke-width="1" stroke-dasharray="3 3"/>'
        )
    for mark in scene["marks"]:
        if mark["kind"] == "rect":
            out.append(
                f'<rect data-role="{mark["role"]}" x="{mark["x"]:.2f}" y="{mark["y"]:.2f}" '
                f'width="{mark["w"]:.2f}" height="{mark["h"]:.2f}" fill="{mark["fill"]}"/>'
            )
        elif mark["kind"] == "path":
            opacity = mark.get("opacity", 1.0)
            out.append(
                f'<path data-role="{mark["role"]}" d="{mark["d"]}" fill="{mark["fill"]}" '
                f'fill-opacity="{opacity:.2f}" stroke="{mark["stroke"]}" stroke-width="{mark["width"]:.2f}" '
                f'stroke-linejoin="round" stroke-linecap="round"/>'
            )
        elif mark["kind"] == "point":
            out.append(
                f'<circle data-role="point" cx="{mark["x"]:.2f}" cy="{mark["y"]:.2f}" r="{mark["r"]:.2f}" '
                f'fill="{mark["fill"]}"/>'
            )
    for tick in scene["y_ticks"]:
        out.append(
            f'<text data-role="y-tick" x="{plot["x0"] - 12:.2f}" y="{tick["y"] + 4:.2f}" '
            f'font-size="{TICK_SIZE}" fill="{MUTED}" text-anchor="end">{_esc(tick["label"])}</text>'
        )
    rotate_x = False
    if scene["x_ticks"]:
        band = PLOT_W / max(1, len(scene["x_ticks"]))
        widest = max(_est_width(tick["label"], TICK_SIZE) for tick in scene["x_ticks"])
        rotate_x = widest > band * 0.9
    for tick in scene["x_ticks"]:
        if rotate_x:
            out.append(
                f'<text data-role="x-tick" x="{tick["x"] + 4:.2f}" y="{plot["y1"] + 16:.2f}" '
                f'font-size="{TICK_SIZE}" fill="{MUTED}" text-anchor="end" '
                f'transform="rotate(-32 {tick["x"] + 4:.2f} {plot["y1"] + 16:.2f})">{_esc(tick["label"])}</text>'
            )
        else:
            out.append(
                f'<text data-role="x-tick" x="{tick["x"]:.2f}" y="{plot["y1"] + 18:.2f}" '
                f'font-size="{TICK_SIZE}" fill="{MUTED}" text-anchor="middle">{_esc(tick["label"])}</text>'
            )
    for block in scene["texts"]:
        attrs = [
            f'data-role="{block["role"]}"',
            f'x="{block["x"]:.2f}"',
            f'y="{block["y"]:.2f}"',
            f'font-size="{block["size"]}"',
            f'fill="{block["fill"]}"',
            f'text-anchor="{block["anchor"]}"',
        ]
        if block["weight"] != "400":
            attrs.append(f'font-weight="{block["weight"]}"')
        if block["rotate"] is not None:
            attrs.append(
                f'transform="rotate({block["rotate"]} {block["x"]:.2f} {block["y"]:.2f})"'
            )
        spans = "".join(
            f'<tspan x="{block["x"]:.2f}" y="{block["y"] + index * block["line_height"]:.2f}">{_esc(line)}</tspan>'
            for index, line in enumerate(block["lines"])
        )
        out.append(f"<text {' '.join(attrs)}>{spans}</text>")
    out.append("</g>")
    out.append("</svg>")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8").strip()
    if not raw:
        print("FIX: Output is empty. Output one raw JSON chart card.")
        return 1
    if "```" in raw:
        print("FIX: Remove markdown code fences. Output ONLY one raw JSON object.")
        return 1
    if not (raw.startswith("{") and raw.endswith("}")):
        print(
            "FIX: Output must be one raw JSON object starting with { and ending with }."
        )
        return 1
    try:
        card = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(
            f"FIX: Invalid JSON ({exc.msg}). Output strictly valid JSON with double quotes."
        )
        return 1
    normalised, fixes = validate_card(card)
    if fixes or normalised is None:
        for line in fixes:
            print(line)
        return 1
    print(render_svg(normalised))
    return 0


if __name__ == "__main__":
    sys.exit(main())
