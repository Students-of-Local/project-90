#!/usr/bin/env python3
"""Deterministic two-layer checker for the editorial-chart-spec Project 90 skill.

Layer 1 (`runtime`): reads the editorial brief (case["input"]) and either the bare JSON
chart card or the rendered SVG. It proves the card is complete and bounded and that the
brief was copied exactly; when the candidate is an SVG it also proves the artifact is a
real editorial chart: explicit viewBox, axis ticks, series marks, horizontal gridlines
only, no top or right spine, no NaN or Infinity, and no overflowing text.
Layer 2 (`grade`): runs Layer 1, then compares the rendered card against case["expected"]
field by field: chart type, title, labels, units, source note, accent, categories, and
every series name and value.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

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
REQUIRED_KEYS = (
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
DATA_KEYS = (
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
BAR_TYPES = ("bar", "grouped_bar", "stacked_bar", "histogram", "waterfall")
AXIS_TEXT_ROLES = (
    "subtitle",
    "source",
    "x-label",
    "y-label",
    "x-tick",
    "y-tick",
    "series-label",
    "rowlabel",
)

FENCE = chr(96) * 3
CARD_RE = re.compile(r"<!--p90-card (\{.*?\})-->", re.S)
VIEWBOX_RE = re.compile(r"^\s*0 0 (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)\s*$")
NUM = r"-?\d+(?:\.\d+)?"
NUMBER_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
HEX_RE = re.compile(r"^#[0-9A-F]{6}$")
LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z ]{0,14}?):\s*(.*)$")

BRIEF_FIELDS = {
    "CHART": "chart_type",
    "HEADLINE": "title",
    "SUBTITLE": "subtitle",
    "X AXIS": "x_label",
    "Y AXIS": "y_label",
    "SOURCE": "source_note",
    "ACCENT": "accent_color",
    "CATEGORIES": "categories",
}

FIELD_FIX = {
    "chart_type": "FIX: `chart_type` must be the CHART value verbatim.",
    "title": "FIX: `title` must copy the HEADLINE exactly, word for word.",
    "subtitle": "FIX: `subtitle` must copy the SUBTITLE exactly.",
    "x_label": "FIX: `x_label` must copy the X AXIS exactly.",
    "y_label": "FIX: `y_label` must copy the Y AXIS exactly.",
    "source_note": "FIX: `source_note` must copy the SOURCE exactly.",
    "accent_color": "FIX: `accent_color` must copy the ACCENT hex code exactly.",
}


def _norm(text: str) -> str:
    return " ".join(str(text).replace("\u2019", "'").split()).strip().casefold()


def _tidy(text: str) -> str:
    return _norm(text).rstrip(" .;:")


def _unescape(text: str) -> str:
    return (
        text.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
        .replace("&amp;", "&")
    )


def _attrs(raw: str) -> dict[str, str]:
    return {
        m.group(1): m.group(2)
        for m in re.finditer(r'([A-Za-z_][\w.:-]*)="([^"]*)"', raw)
    }


def _as_float(value: Any) -> float | None:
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
    return out if math.isfinite(out) else None


def _text_items(svg: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for match in re.finditer(r"<text([^>]*)>(.*?)</text>", svg, re.S):
        attrs = _attrs(match.group(1))
        inner = re.sub(r"<[^>]+>", " ", match.group(2))
        content = " ".join(_unescape(inner).split())
        rotate = "rotate" in attrs.get("transform", "")
        items.append(
            {
                "role": attrs.get("data-role", ""),
                "x": _as_float(attrs.get("x", "")),
                "y": _as_float(attrs.get("y", "")),
                "size": _as_float(attrs.get("font-size", "")),
                "anchor": attrs.get("text-anchor", "start"),
                "content": content,
                "rotate": rotate,
            }
        )
    return items


def _shapes(svg: str, tag: str) -> list[dict[str, str]]:
    return [_attrs(m.group(1)) for m in re.finditer(r"<" + tag + r"([^>]*)/>", svg)]


def _horizontal(shape: dict[str, str]) -> bool:
    x1, y1, x2, y2 = (_as_float(shape.get(k, "")) for k in ("x1", "y1", "x2", "y2"))
    return None not in (x1, y1, x2, y2) and abs(y1 - y2) < 0.01


def _vertical(shape: dict[str, str]) -> bool:
    x1, y1, x2, y2 = (_as_float(shape.get(k, "")) for k in ("x1", "y1", "x2", "y2"))
    return None not in (x1, y1, x2, y2) and abs(x1 - x2) < 0.01


def _span(shape: dict[str, str]) -> float:
    x1, x2 = _as_float(shape.get("x1", "")), _as_float(shape.get("x2", ""))
    return abs((x2 or 0.0) - (x1 or 0.0))


def _length(shape: dict[str, str]) -> float:
    x1, y1, x2, y2 = (_as_float(shape.get(k, "")) for k in ("x1", "y1", "x2", "y2"))
    if None in (x1, y1, x2, y2):
        return 0.0
    return math.hypot(x2 - x1, y2 - y1)


def _card_from(svg: str) -> tuple[dict[str, Any] | None, list[str]]:
    matches = CARD_RE.findall(svg)
    if not matches:
        return None, [
            "FIX: The rendered SVG lost the structured card. Re-emit the whole chart card."
        ]
    if len(matches) > 1:
        return None, ["FIX: Emit exactly one chart card."]
    try:
        card = json.loads(matches[0])
    except json.JSONDecodeError:
        return None, [
            "FIX: The structured card inside the SVG is not valid JSON; output strictly valid JSON."
        ]
    if not isinstance(card, dict):
        return None, ["FIX: Output must be one raw JSON object."]
    return card, []


def validate_card(card: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    fixes: list[str] = []
    if "series" in card and "data_lines" in card:
        return None, [
            "FIX: Use exactly one data shape: keep data_lines and remove series."
        ]
    data_mode = "series" not in card
    keys = DATA_KEYS if data_mode else REQUIRED_KEYS
    extra = [key for key in card if key not in keys]
    if extra:
        fixes.append(
            "FIX: Remove unknown keys: "
            + ", ".join(sorted(extra))
            + ". Use exactly these 9 keys: "
            + ", ".join(keys)
            + "."
        )
    missing = [key for key in keys if key not in card]
    if missing:
        return None, [
            "FIX: Missing required keys: "
            + ", ".join(missing)
            + ". Use exactly these 9 keys: "
            + ", ".join(keys)
            + "."
        ]

    chart_type = str(card["chart_type"]).strip().lower()
    if chart_type not in CHART_TYPES:
        fixes.append(
            "FIX: chart_type must be one of the supported chart types, copied from the CHART field."
        )

    texts: dict[str, str] = {}
    for key in ("title", "subtitle", "x_label", "y_label", "source_note"):
        value = card[key]
        if not isinstance(value, str) or not value.strip():
            fixes.append(
                f"FIX: `{key}` must be a non-empty string copied from the brief."
            )
            continue
        if len(value) > 180:
            fixes.append(f"FIX: `{key}` is too long; keep it under 180 characters.")
        texts[key] = value.strip()

    accent = str(card["accent_color"]).strip().upper()
    if not HEX_RE.match(accent) or accent not in PALETTE:
        fixes.append(
            "FIX: accent_color must be a palette hex code copied from the ACCENT field."
        )

    categories = card["categories"]
    clean_categories: list[str] = []
    if not isinstance(categories, list):
        fixes.append("FIX: `categories` must be a JSON array of label strings.")
    else:
        if not 2 <= len(categories) <= 10:
            fixes.append("FIX: `categories` must hold between 2 and 10 labels.")
        for item in categories:
            if not isinstance(item, str) or not item.strip():
                fixes.append(
                    "FIX: every `categories` entry must be a non-empty string."
                )
                clean_categories.append("")
            else:
                if len(item) > 18:
                    fixes.append("FIX: category labels must be 18 characters or fewer.")
                clean_categories.append(item.strip())

    raw_series: Any
    if data_mode:
        raw_lines = card["data_lines"]
        raw_series = []
        if not isinstance(raw_lines, list):
            fixes.append(
                "FIX: `data_lines` must be a JSON array of strings, one string per DATA row."
            )
            raw_lines = []
        elif not 1 <= len(raw_lines) <= 4:
            fixes.append("FIX: `data_lines` must hold between 1 and 4 DATA rows.")
        for index, line in enumerate(raw_lines):
            if not isinstance(line, str) or not line.strip() or ":" not in line:
                fixes.append(
                    f"FIX: data_lines[{index}] must copy one whole DATA row as a string, like \"Name: 1, 2, 3\"."
                )
                continue
            name, rest = line.split(":", 1)
            numbers = [_as_float(token) for token in NUMBER_RE.findall(rest)]
            if not name.strip() or not numbers:
                fixes.append(
                    f"FIX: data_lines[{index}] must include the row name and every number, like \"Name: 1, 2, 3\"."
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
    clean_series: list[dict[str, Any]] = []
    for index, entry in enumerate(raw_series):
        where = f"data_lines[{index}]" if data_mode else f"series[{index}]"
        if not isinstance(entry, dict):
            fixes.append(
                f"FIX: {where} must be an object with keys name and values."
            )
            continue
        if not data_mode:
            extra_keys = [key for key in entry if key not in ("name", "values")]
            if extra_keys:
                fixes.append(
                    f"FIX: {where} has unknown keys ({', '.join(sorted(extra_keys))}); keep only name and values."
                )
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            fixes.append(
                f"FIX: {where} is missing its series name."
            )
            name = str(name or "")
        values_raw = entry.get("values")
        values: list[float] = []
        if not isinstance(values_raw, list):
            fixes.append(
                f"FIX: {where} has no numbers to copy."
            )
            values_raw = []
        for value in values_raw:
            number = _as_float(value)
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
        for entry in clean_series:
            if any(value < 0 for value in entry["values"]):
                return None, [
                    f"FIX: chart_type {chart_type} needs values that are zero or greater."
                ]

    if chart_type == "waterfall":
        values = clean_series[0]["values"]
        if abs(values[0] + sum(values[1:-1]) - values[-1]) > 0.005:
            return None, [
                "FIX: the waterfall closing total does not equal the opening value plus the middle deltas. "
                "Recheck the DATA row."
            ]

    return {
        "chart_type": chart_type,
        "title": texts.get("title", ""),
        "subtitle": texts.get("subtitle", ""),
        "x_label": texts.get("x_label", ""),
        "y_label": texts.get("y_label", ""),
        "source_note": texts.get("source_note", ""),
        "accent_color": accent,
        "categories": clean_categories,
        "series": clean_series,
    }, []


def _check_geometry(
    svg: str,
    card: dict[str, Any],
    texts: list[dict[str, Any]],
    lines: list[dict[str, str]],
) -> list[str]:
    fixes: list[str] = []
    plot = [item for item in re.finditer(r'<g([^>]*data-role="plot"[^>]*)>', svg)]
    if not plot:
        return ["FIX: The SVG is missing its plot area; re-emit the chart card."]
    attrs = _attrs(plot[0].group(1))
    x0 = _as_float(attrs.get("data-x0", ""))
    y0 = _as_float(attrs.get("data-y0", ""))
    x1 = _as_float(attrs.get("data-x1", ""))
    y1 = _as_float(attrs.get("data-y1", ""))
    if None in (x0, y0, x1, y1) or not (x0 < x1 and y0 < y1):
        return ["FIX: The SVG plot area geometry is invalid; re-emit the chart card."]
    assert x0 is not None and x1 is not None and y0 is not None and y1 is not None

    width_match = re.search(r'viewBox="0 0 (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)"', svg)
    canvas_w = float(width_match.group(1)) if width_match else 760.0

    grid_lines = [line for line in lines if line.get("data-role") == "grid"]
    axis_lines = [line for line in lines if line.get("data-role") == "axis"]
    if not axis_lines:
        fixes.append("FIX: The SVG is missing its baseline axis.")
    else:
        axis = axis_lines[0]
        axis_y = _as_float(axis.get("y1", ""))
        if axis_y is None or abs(axis_y - y1) > 0.5 or not _horizontal(axis):
            fixes.append(
                "FIX: The baseline axis must sit on the bottom of the plot area."
            )
        if abs(_span(axis) - (x1 - x0)) > 1.0:
            fixes.append("FIX: The baseline axis must span the full plot width.")

    horizontal = [line for line in lines if _horizontal(line)]
    for line in horizontal:
        line_y = _as_float(line.get("y1", ""))
        if line_y is None:
            continue
        if line_y < y0 - 0.5:
            fixes.append(
                "FIX: Remove the top spine; only horizontal gridlines inside the plot are allowed."
            )
            break
        if line_y <= y0 + 0.5 and _span(line) >= (x1 - x0) * 0.9:
            fixes.append(
                "FIX: Remove the top spine; only horizontal gridlines inside the plot are allowed."
            )
            break
    for line in lines:
        if not _vertical(line):
            continue
        line_x = _as_float(line.get("x1", ""))
        if line_x is None:
            continue
        if line_x >= x1 - 0.5 and _length(line) > 4:
            fixes.append(
                "FIX: Remove the right spine; the chart has no right frame line."
            )
            break
        if (
            x0 + 1.0 < line_x < x1 - 1.0
            and _length(line) > 8
            and line.get("data-role") != "connector"
        ):
            fixes.append(
                "FIX: Remove vertical gridlines; only faint horizontal gridlines are allowed."
            )
            break

    if card["chart_type"] != "heatmap":
        if len(grid_lines) < 2:
            fixes.append("FIX: Draw faint horizontal gridlines at the y-axis ticks.")
        for line in grid_lines:
            if not _horizontal(line):
                fixes.append("FIX: Only horizontal gridlines are allowed.")
                break
            if abs(_span(line) - (x1 - x0)) > 1.0:
                fixes.append("FIX: Gridlines must span the full plot width.")
                break
            line_y = _as_float(line.get("y1", ""))
            if line_y is None or not (y0 < line_y < y1):
                fixes.append("FIX: Gridlines must stay inside the plot area.")
                break

    bars = [rect for rect in _shapes(svg, "rect") if rect.get("data-role") == "bar"]
    cells = [rect for rect in _shapes(svg, "rect") if rect.get("data-role") == "cell"]
    points = _shapes(svg, "circle")
    paths = [path for path in _shapes(svg, "path") if path.get("data-role") == "line"]
    n_cat = len(card["categories"])
    n_ser = len(card["series"])
    chart_type = card["chart_type"]
    if chart_type in BAR_TYPES:
        expected = (
            n_cat
            if chart_type in ("bar", "histogram", "waterfall") and n_ser == 1
            else n_cat * n_ser
        )
        if chart_type == "waterfall":
            expected = n_cat
        if len(bars) != expected:
            fixes.append(
                f"FIX: Draw exactly one bar per plotted value (expected {expected} bars, found {len(bars)})."
            )
    elif chart_type == "heatmap":
        if len(cells) != n_cat * n_ser:
            fixes.append(
                f"FIX: Draw exactly one heatmap cell per value (expected {n_cat * n_ser}, found {len(cells)})."
            )
    elif chart_type == "scatter":
        if len(points) != n_cat * n_ser:
            fixes.append(
                f"FIX: Draw exactly one point per value (expected {n_cat * n_ser}, found {len(points)})."
            )
    else:
        if len(paths) != n_ser:
            fixes.append(
                f"FIX: Draw exactly one line per series (expected {n_ser}, found {len(paths)})."
            )

    for rect in bars + cells:
        rect_x = _as_float(rect.get("x", ""))
        rect_y = _as_float(rect.get("y", ""))
        rect_w = _as_float(rect.get("width", ""))
        rect_h = _as_float(rect.get("height", ""))
        if None in (rect_x, rect_y, rect_w, rect_h):
            fixes.append(
                "FIX: A mark has a non-numeric position; re-emit the chart card."
            )
            break
        if (
            rect_x < x0 - 1
            or rect_x + rect_w > x1 + 1
            or rect_y < y0 - 1
            or rect_y + rect_h > y1 + 1
        ):
            fixes.append(
                "FIX: A mark falls outside the plot area; re-emit the chart card."
            )
            break
    for point in points:
        px = _as_float(point.get("cx", ""))
        py = _as_float(point.get("cy", ""))
        if (
            px is None
            or py is None
            or not (x0 - 1 <= px <= x1 + 1)
            or not (y0 - 1 <= py <= y1 + 1)
        ):
            fixes.append(
                "FIX: A point falls outside the plot area; re-emit the chart card."
            )
            break
    for path in paths:
        numbers = [_as_float(piece) for piece in re.findall(NUM, path.get("d", ""))]
        values = [value for value in numbers if value is not None]
        if len(values) < 4:
            fixes.append(
                "FIX: A series line has no drawable points; re-emit the chart card."
            )
            break
        xs = values[0::2]
        ys = values[1::2]
        if min(xs) < x0 - 1 or max(xs) > x1 + 1 or min(ys) < y0 - 1 or max(ys) > y1 + 1:
            fixes.append(
                "FIX: A series line leaves the plot area; re-emit the chart card."
            )
            break

    for item in texts:
        if item["role"] == "title":
            if item["size"] is None or not 16 <= item["size"] <= 24:
                fixes.append("FIX: The title must render between 16 and 24 points.")
        elif item["role"] in AXIS_TEXT_ROLES:
            if item["size"] is None or not 10 <= item["size"] <= 12:
                fixes.append(
                    f"FIX: `{item['role']}` text must render at 10 to 12 points."
                )

    for item in texts:
        if item["x"] is None or item["y"] is None or not item["content"]:
            continue
        if item["rotate"]:
            continue
        estimate = 0.56 * (item["size"] or 11.0) * len(item["content"])
        if item["anchor"] == "middle":
            left, right = item["x"] - estimate / 2, item["x"] + estimate / 2
        elif item["anchor"] == "end":
            left, right = item["x"] - estimate, item["x"]
        else:
            left, right = item["x"], item["x"] + estimate
        if left < 2 or right > canvas_w - 2:
            fixes.append(
                f"FIX: `{item['role']}` text overflows the canvas; keep titles and labels shorter."
            )
            break
    return fixes


def check_structure(svg: str, card: dict[str, Any]) -> list[str]:
    fixes: list[str] = []
    body = svg.strip()
    if not body.startswith("<svg") or not body.endswith("</svg>"):
        return [
            "FIX: Output must be one complete SVG document starting with <svg and ending with </svg>."
        ]
    if FENCE in svg:
        return [
            "FIX: Remove markdown code fences; the renderer already emitted the final SVG."
        ]
    if re.search(r"(?i)\b(?:nan|infinity)\b", svg):
        fixes.append(
            "FIX: The chart contains NaN or Infinity; fix the numbers in the card."
        )

    header = re.search(r"<svg([^>]*)>", svg)
    if not header:
        return ["FIX: Output must be one complete SVG document."]
    attrs = _attrs(header.group(1))
    viewbox = attrs.get("viewBox", "")
    box = VIEWBOX_RE.match(viewbox)
    if not box:
        return ['FIX: The SVG needs an explicit viewBox such as viewBox="0 0 760 480".']
    canvas_w, canvas_h = float(box.group(1)), float(box.group(2))
    if not 600 <= canvas_w <= 2400 or not 360 <= canvas_h <= 1600:
        fixes.append(
            "FIX: The SVG viewBox must be a publication canvas between 600x360 and 2400x1600."
        )
    for key in ("width", "height"):
        value = _as_float(attrs.get(key, ""))
        if value is None:
            fixes.append(f"FIX: The SVG needs a numeric {key} attribute.")
    for match in re.finditer(
        r'\b(x|y|x1|y1|x2|y2|cx|cy|r|width|height|font-size)="([^"]*)"', svg
    ):
        if _as_float(match.group(2)) is None and match.group(1) != "width":
            fixes.append(f"FIX: Attribute {match.group(1)} must be a finite number.")
            break

    texts = _text_items(svg)
    lines = _shapes(svg, "line")
    fixes.extend(_check_geometry(svg, card, texts, lines))

    by_role: dict[str, list[dict[str, Any]]] = {}
    for item in texts:
        by_role.setdefault(item["role"], []).append(item)
    for role, key in (
        ("title", "title"),
        ("subtitle", "subtitle"),
        ("x-label", "x_label"),
        ("y-label", "y_label"),
        ("source", "source_note"),
    ):
        found = by_role.get(role, [])
        if len(found) != 1:
            fixes.append(
                f"FIX: The SVG needs exactly one rendered `{role}` text element."
            )
            continue
        if _tidy(found[0]["content"]) != _tidy(card[key]):
            fixes.append(
                f"FIX: The rendered `{role}` must equal the card text for `{key}`."
            )

    series_texts = {
        _tidy(item["content"])
        for item in by_role.get("series-label", []) + by_role.get("rowlabel", [])
    }
    for entry in card["series"]:
        if _tidy(entry["name"]) not in series_texts:
            fixes.append(
                "FIX: Every series needs a direct label; the rendered chart is missing one series name."
            )
            break

    ticks = by_role.get("x-tick", [])
    if len(ticks) != len(card["categories"]):
        fixes.append(
            "FIX: Label every category on the x-axis; the tick count must equal the category count."
        )
    else:
        rendered = [_tidy(item["content"]) for item in ticks]
        for label in card["categories"]:
            if _tidy(label) not in rendered:
                fixes.append(
                    "FIX: Every category label must be drawn as an x-axis tick."
                )
                break

    y_ticks = by_role.get("y-tick", [])
    if card["chart_type"] == "heatmap":
        if y_ticks:
            fixes.append("FIX: A heatmap uses row labels, not y-axis ticks.")
    else:
        if len(y_ticks) < 3:
            fixes.append("FIX: Draw at least three y-axis tick labels.")
        else:
            pairs = []
            for item in y_ticks:
                value = _as_float(item["content"].replace(",", ""))
                if value is None:
                    fixes.append("FIX: Every y-axis tick label must be a plain number.")
                    break
                pairs.append((item["y"] or 0.0, value))
            else:
                pairs.sort()
                values = [value for _y, value in pairs]
                if any(values[i] <= values[i + 1] for i in range(len(values) - 1)):
                    fixes.append(
                        "FIX: Y-axis ticks must increase from the bottom of the plot to the top."
                    )
            labels = " ".join(item["content"] for item in y_ticks)
            if re.search(r"\d{4,}", labels.replace(",", "")) and "," not in labels:
                fixes.append(
                    "FIX: Format y-axis ticks with thousands separators (for example 12,000)."
                )
    return fixes


def parse_brief(text: str) -> dict[str, Any]:
    """Parse the structured editorial brief. Unknown shapes simply return fewer fields."""
    fields: dict[str, Any] = {}
    rows: list[tuple[str, list[float]]] = []
    in_data = False
    for raw_line in str(text).splitlines():
        line = raw_line.strip()
        if not line:
            in_data = False
            continue
        if in_data:
            key = ""
            rest = ""
            if ":" in line:
                key, rest = line.split(":", 1)
            elif "|" in line:
                key, rest = line.split("|", 1)
            else:
                in_data = False
                continue
            numbers = []
            for token in NUMBER_RE.findall(rest):
                value = _as_float(token)
                if value is not None:
                    numbers.append(value)
            if key.strip() and numbers:
                rows.append((key.strip(), numbers))
            continue
        match = LABEL_RE.match(line)
        if not match:
            continue
        label = match.group(1).strip().upper()
        value = match.group(2).strip()
        if label == "DATA":
            in_data = True
            continue
        if label in BRIEF_FIELDS:
            fields[BRIEF_FIELDS[label]] = value
    if rows:
        fields["series"] = [{"name": name, "values": values} for name, values in rows]
    if "categories" in fields:
        fields["categories"] = [
            piece.strip()
            for piece in re.split(r"[,;]", fields["categories"])
            if piece.strip()
        ]
    return fields


def _check_brief(brief_text: str, card: dict[str, Any]) -> list[str]:
    brief = parse_brief(brief_text)
    if "chart_type" not in brief and "series" not in brief:
        return []
    fixes: list[str] = []
    if "chart_type" in brief and _norm(card["chart_type"]) != _norm(
        brief["chart_type"]
    ):
        fixes.append(FIELD_FIX["chart_type"])
    for key in ("title", "subtitle", "x_label", "y_label", "source_note"):
        if key in brief and _tidy(card[key]) != _tidy(brief[key]):
            fixes.append(FIELD_FIX[key])
    if (
        "accent_color" in brief
        and card["accent_color"].upper() != brief["accent_color"].upper().strip()
    ):
        fixes.append(FIELD_FIX["accent_color"])
    if "categories" in brief and len(brief["categories"]) == len(card["categories"]):
        for want, got in zip(brief["categories"], card["categories"]):
            if _norm(want) != _norm(got):
                fixes.append(
                    "FIX: `categories` must list every CATEGORIES label in the same order."
                )
                break
    elif "categories" in brief:
        fixes.append(
            "FIX: `categories` must list every CATEGORIES label in the same order."
        )

    if "series" in brief:
        if len(brief["series"]) != len(card["series"]):
            fixes.append("FIX: `series` must hold one entry per DATA row.")
        else:
            for want, got in zip(brief["series"], card["series"]):
                if _norm(want["name"]) != _norm(got["name"]):
                    fixes.append(
                        "FIX: Series names must copy the DATA row names in order."
                    )
                    break
                if len(want["values"]) != len(got["values"]) or any(
                    abs(a - b) > 1e-6 for a, b in zip(want["values"], got["values"])
                ):
                    fixes.append(
                        "FIX: Series values must copy the DATA row numbers in order; one value is wrong."
                    )
                    break
    return fixes


def _raw_card(raw: str) -> dict[str, Any] | None:
    """The bare JSON card a candidate returns before the renderer wraps it in SVG.

    `unit` is grading-only metadata in the expected card, never part of the 9-key card the
    model writes, so a string `unit` is set aside. Any other extra key still fails validation.
    """
    if not (raw.startswith("{") and raw.endswith("}")):
        return None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    if isinstance(payload.get("unit"), str):
        payload = {key: value for key, value in payload.items() if key != "unit"}
    return payload


def check_runtime(input_text: str, output: str) -> list[str]:
    raw = str(output or "").strip()
    if not raw:
        return ["FIX: Output is empty. Output one raw JSON chart card."]
    if not raw.startswith("<svg"):
        card = _raw_card(raw)
        normalised, fixes = validate_card(card) if card is not None else (None, [])
        if normalised is None:
            return fixes or [
                "FIX: Output must be one raw JSON chart card or the rendered SVG document."
            ]
        return _check_brief(str(input_text or ""), normalised)
    card, fixes = _card_from(raw)
    if card is None:
        return fixes
    normalised, card_fixes = validate_card(card)
    if normalised is None:
        return card_fixes
    fixes = list(card_fixes)
    fixes.extend(check_structure(raw, normalised))
    fixes.extend(_check_brief(str(input_text or ""), normalised))
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case.get("input", "")), output)
    card, _ = _card_from(str(output or ""))
    if card is None:
        return errors
    normalised, _ = validate_card(card)
    if normalised is None:
        return errors

    expected = case["expected"]
    required = (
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
    missing = [key for key in required if key not in expected]
    if missing:
        return errors + ["FAIL: expected data is incomplete for this case."]

    if normalised["chart_type"] != str(expected["chart_type"]):
        errors.append("FAIL: wrong chart_type")
    for key in ("title", "subtitle", "x_label", "y_label", "source_note"):
        if _tidy(normalised[key]) != _tidy(str(expected[key])):
            errors.append(f"FAIL: wrong {key}")
    if normalised["accent_color"].upper() != str(expected["accent_color"]).upper():
        errors.append("FAIL: wrong accent_color")

    want_categories = [str(item) for item in expected["categories"]]
    if len(want_categories) != len(normalised["categories"]) or any(
        _norm(a) != _norm(b) for a, b in zip(want_categories, normalised["categories"])
    ):
        errors.append("FAIL: wrong categories")

    want_series = expected["series"]
    if not isinstance(want_series, list):
        return errors + ["FAIL: expected series is not a list."]
    if len(want_series) != len(normalised["series"]):
        errors.append("FAIL: wrong series count")
    else:
        for want, got in zip(want_series, normalised["series"]):
            if _norm(str(want.get("name", ""))) != _norm(got["name"]):
                errors.append("FAIL: wrong series name")
                continue
            want_values = [float(value) for value in want.get("values", [])]
            if len(want_values) != len(got["values"]) or any(
                abs(a - b) > 1e-6 for a, b in zip(want_values, got["values"])
            ):
                errors.append("FAIL: wrong series values")

    unit = str(expected.get("unit", "")).strip()
    if unit:
        haystack = (normalised["y_label"] + " " + normalised["subtitle"]).casefold()
        if unit.casefold() not in haystack:
            errors.append("FAIL: missing unit in the axis title or subtitle")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = (
        check_runtime(str(case["input"]), output)
        if args.phase == "runtime"
        else check_grade(case, output)
    )
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
