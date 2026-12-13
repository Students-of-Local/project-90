#!/usr/bin/env python3
"""Deterministic editorial SVG renderer for the chart-builder Project 90 skill.

Input: the model's raw chart card (one JSON object). Output: one JSON envelope on
stdout holding the rendered SVG, a null PNG slot with a note, and the canonical card.

The SVG is self-contained, 1200x720, one accent plus neutrals, left/bottom axes only,
faint horizontal gridlines, direct labels, thousands separators, and a source footnote.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

W, H = 1200, 720
INK = "#17211D"
MUTED = "#5C6A63"
FAINT = "#8A968F"
RULE = "#C9D2CC"
GRID = "#E6EBE8"
TINT = "#F4F6F5"
WHITE = "#FFFFFF"
ACCENT = "#0F6B5C"
NEUTRALS = ("#7C8A84", "#9AA5A0", "#B9C3BD", "#CDD5D1", "#DDE3E0")
FONT = "Inter, -apple-system, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
CHARTS = (
    "bar",
    "line",
    "area",
    "scatter",
    "pie",
    "histogram",
    "stacked_bar",
    "grouped_bar",
)
X0, X1 = 92.0, 1136.0
Y0, Y1 = 168.0, 608.0
PNG_NOTE = (
    "PNG skipped: 2x rasterization needs cairosvg or matplotlib, which the P90 skill "
    "sandbox blocks; convert the SVG with any rasterizer to get chart@2x.png."
)


def _esc(text: object) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def fmt_num(value: float) -> str:
    """Thousands-separated number shared by the renderer and the checker."""
    q = round(float(value), 2)
    if abs(q - round(q)) < 1e-9:
        return f"{int(round(q)):,}"
    return f"{q:,.2f}".rstrip("0").rstrip(".")


def fmt_pct(value: float) -> str:
    """One-decimal percentage label shared with the checker."""
    q = round(float(value), 1)
    if abs(q - round(q)) < 1e-9:
        return f"{int(round(q))}%"
    return f"{q:.1f}%"


def is_hex(value: object) -> bool:
    if not isinstance(value, str) or len(value) != 7 or value[0] != "#":
        return False
    return all(ch in "0123456789abcdefABCDEF" for ch in value[1:])


def _finite(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _img_width(text: str, size: float) -> float:
    return len(text) * size * 0.56


def _text(
    x,
    y,
    body,
    size=12.0,
    fill=INK,
    weight=None,
    anchor="start",
    role=None,
    extra="",
):
    attrs = [
        f'x="{x:.1f}"',
        f'y="{y:.1f}"',
        f'font-family="{_esc(FONT)}"',
        f'font-size="{size:g}"',
        f'fill="{fill}"',
        f'text-anchor="{anchor}"',
    ]
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if role:
        attrs.append(f'data-role="{role}"')
    if extra:
        attrs.append(extra)
    return f"<text {' '.join(attrs)}>{_esc(body)}</text>"


def _line(x1, y1, x2, y2, stroke, width=1.0, role=None, dash=None, opacity=None):
    attrs = [
        f'x1="{x1:.1f}"',
        f'y1="{y1:.1f}"',
        f'x2="{x2:.1f}"',
        f'y2="{y2:.1f}"',
        f'stroke="{stroke}"',
        f'stroke-width="{width:g}"',
        'stroke-linecap="round"',
    ]
    if role:
        attrs.append(f'data-role="{role}"')
    if dash:
        attrs.append(f'stroke-dasharray="{dash}"')
    if opacity is not None:
        attrs.append(f'opacity="{opacity:g}"')
    return f"<line {' '.join(attrs)}/>"


def _point_mark(tag, attrs, title):
    body = f"<title>{_esc(title)}</title>"
    return f"<{tag} {' '.join(attrs)}>{body}</{tag}>"


def _nice_step(span: float) -> float:
    if span <= 0:
        return 1.0
    raw = span / 5.0
    mag = 10.0 ** math.floor(math.log10(raw))
    norm = raw / mag
    if norm <= 1.0:
        mult = 1.0
    elif norm <= 2.0:
        mult = 2.0
    elif norm <= 2.5:
        mult = 2.5
    elif norm <= 5.0:
        mult = 5.0
    else:
        mult = 10.0
    return mult * mag


def _axis_ticks(lo: float, hi: float) -> list:
    if not math.isfinite(lo) or not math.isfinite(hi):
        return []
    if abs(hi - lo) < 1e-12:
        hi = lo + 1.0
    step = _nice_step(hi - lo)
    start = math.floor(lo / step) * step
    end = math.ceil(hi / step) * step
    ticks = []
    value = start
    while value <= end + step * 1e-9 and len(ticks) < 9:
        ticks.append(round(value, 10))
        value += step
    return ticks


def _arc_path(cx, cy, r_out, r_in, a0, a1):
    large = 1 if (a1 - a0) > math.pi else 0
    p0 = (cx + r_out * math.cos(a0), cy + r_out * math.sin(a0))
    p1 = (cx + r_out * math.cos(a1), cy + r_out * math.sin(a1))
    p2 = (cx + r_in * math.cos(a1), cy + r_in * math.sin(a1))
    p3 = (cx + r_in * math.cos(a0), cy + r_in * math.sin(a0))
    return (
        f"M {p0[0]:.2f} {p0[1]:.2f} A {r_out:.2f} {r_out:.2f} 0 {large} 1 "
        f"{p1[0]:.2f} {p1[1]:.2f} L {p2[0]:.2f} {p2[1]:.2f} A {r_in:.2f} "
        f"{r_in:.2f} 0 {large} 0 {p3[0]:.2f} {p3[1]:.2f} Z"
    )


def _validate(card):
    fixes = []
    if not isinstance(card, dict):
        return ["FIX: Output one JSON object for the chart card."]
    wanted = [
        "chart",
        "title",
        "subtitle",
        "x_label",
        "y_label",
        "unit",
        "source",
        "series",
        "annotations",
    ]
    missing = [k for k in wanted if k not in card]
    extra = [k for k in card if k not in wanted]
    if missing:
        fixes.append(f"FIX: Missing card keys: {', '.join(missing)}.")
    if extra:
        fixes.append(f"FIX: Remove extra card keys: {', '.join(sorted(extra))}.")
    if fixes:
        return fixes
    if card["chart"] not in CHARTS:
        fixes.append("FIX: chart must be one of the supported chart types.")
    for key in ("title", "x_label", "y_label"):
        if not isinstance(card[key], str) or not card[key].strip():
            fixes.append(f'FIX: "{key}" must be a non-empty string.')
    for key in ("subtitle", "unit", "source"):
        if card[key] is not None and not isinstance(card[key], str):
            fixes.append(f'FIX: "{key}" must be a string or null.')
        elif isinstance(card[key], str) and not card[key].strip():
            fixes.append(f'FIX: "{key}" must be null when it is empty.')
    series = card["series"]
    if not isinstance(series, list) or not series:
        return fixes + [
            "FIX: series must be a non-empty list with at least one series."
        ]
    if len(series) > 5:
        fixes.append("FIX: Use at most five series in one chart.")
    colors = set()
    for i, item in enumerate(series):
        if not isinstance(item, dict):
            fixes.append(
                f"FIX: series[{i}] must be an object with name, color, points."
            )
            continue
        if set(item) != {"name", "color", "points"}:
            fixes.append(f"FIX: series[{i}] must have exactly name, color, points.")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            fixes.append(f"FIX: series[{i}].name must be a non-empty string.")
        color = item.get("color")
        if color is not None:
            if not is_hex(color):
                fixes.append(f'FIX: series[{i}].color must be null or "#RRGGBB".')
            else:
                colors.add(color.upper())
        points = item.get("points")
        if not isinstance(points, list) or not points:
            fixes.append(f"FIX: series[{i}].points must be a non-empty list.")
            continue
        if len(points) > 8:
            fixes.append(f"FIX: series[{i}] has too many points; use at most eight.")
        for j, point in enumerate(points):
            if not isinstance(point, dict) or set(point) != {"x", "y"}:
                fixes.append(f"FIX: series[{i}].points[{j}] must have exactly x and y.")
                continue
            if not isinstance(point["x"], str) or not point["x"].strip():
                fixes.append(
                    f"FIX: series[{i}].points[{j}].x must be a non-empty string."
                )
            if not _finite(point["y"]):
                fixes.append(f"FIX: series[{i}].points[{j}].y must be a finite number.")
    if len(colors) > 1:
        fixes.append("FIX: Use one accent color; only one series may set color.")
    if card["chart"] == "pie":
        if len(series) != 1:
            fixes.append("FIX: pie charts take exactly one series.")
        if isinstance(series[0], dict):
            for point in series[0].get("points", []) or []:
                if isinstance(point, dict) and _finite(point.get("y")):
                    if float(point["y"]) < 0:
                        fixes.append("FIX: pie slice values cannot be negative.")
    annotations = card["annotations"]
    if not isinstance(annotations, list):
        fixes.append("FIX: annotations must be a list (use [] when there are none).")
    elif len(annotations) > 3:
        fixes.append("FIX: Use at most 3 annotations.")
    else:
        xs = set()
        for item in series:
            if isinstance(item, dict):
                for point in item.get("points", []) or []:
                    if isinstance(point, dict) and isinstance(point.get("x"), str):
                        xs.add(point["x"])
        for i, item in enumerate(annotations):
            if not isinstance(item, dict) or set(item) != {"x", "text"}:
                fixes.append(f"FIX: annotations[{i}] must have exactly x and text.")
                continue
            if not isinstance(item["x"], str) or not isinstance(item["text"], str):
                fixes.append(f"FIX: annotations[{i}] needs string x and text.")
            elif not item["text"].strip():
                fixes.append(f"FIX: annotations[{i}].text must not be empty.")
            elif item["x"] not in xs:
                fixes.append(f"FIX: annotations[{i}].x must match an x label exactly.")
    return fixes


def _payload(card):
    chart = card["chart"]
    series = []
    for item in card["series"]:
        points = [{"x": str(p["x"]), "y": float(p["y"])} for p in item["points"]]
        series.append(
            {"name": item["name"], "color": item.get("color"), "points": points}
        )
    accent = ACCENT
    explicit = False
    for item in series:
        if item["color"]:
            accent = item["color"].upper()
            explicit = True
            break
    palette = []
    neutral_at = 0
    for i, item in enumerate(series):
        if item["color"]:
            palette.append(item["color"].upper())
        elif not explicit and i == 0:
            palette.append(accent)
        else:
            palette.append(NEUTRALS[neutral_at % len(NEUTRALS)])
            neutral_at += 1
    return chart, series, accent, palette


def _stacked_base(series, si, x):
    total = 0.0
    for prev in series[:si]:
        for point in prev["points"]:
            if point["x"] == x:
                total += point["y"]
    return total


def _render_svg(card, chart, series, accent, palette):
    parts = []
    add = parts.append
    add(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-label="{_esc(card["title"])}">'
    )
    add(
        f'<rect data-role="background" x="0" y="0" width="{W}" height="{H}" fill="{WHITE}"/>'
    )
    add(f'<rect x="64" y="34" width="34" height="3" fill="{accent}"/>')
    add(_text(64, 66, card["title"], size=26, fill=INK, weight=600, role="title"))
    if card["subtitle"]:
        add(_text(64, 94, card["subtitle"], size=14, fill=MUTED, role="subtitle"))

    if chart == "pie":
        _draw_pie(add, card, series, accent)
        return "\n".join(parts) + "\n</svg>"

    xs = []
    for item in series:
        for point in item["points"]:
            if point["x"] not in xs:
                xs.append(point["x"])
    values = [p["y"] for item in series for p in item["points"]]
    if chart == "stacked_bar":
        totals = []
        for x in xs:
            totals.append(
                sum(p["y"] for item in series for p in item["points"] if p["x"] == x)
            )
        value_max = max(totals)
        value_min = min(0.0, min(values))
    else:
        value_max = max(values)
        value_min = min(values)

    if chart in ("bar", "histogram", "stacked_bar", "grouped_bar", "area"):
        lo = min(0.0, value_min)
        hi = value_max
    else:
        lo = value_min
        hi = value_max
        if hi > lo:
            pad = (hi - lo) * 0.15
            lo = lo - pad
            if value_min >= 0:
                lo = max(0.0, lo)
        elif hi == lo:
            lo = 0.0 if hi >= 0 else hi
    if hi == lo:
        hi = lo + 1.0
    ticks = _axis_ticks(lo, hi)
    if len(ticks) >= 2:
        plot_lo, plot_hi = ticks[0], ticks[-1]
    else:
        plot_lo, plot_hi = lo, hi
    span = plot_hi - plot_lo or 1.0

    def ypx(value):
        return Y1 - (value - plot_lo) / span * (Y1 - Y0)

    if len(series) > 1 and chart in ("bar", "grouped_bar", "stacked_bar"):
        lx = X0
        for i, item in enumerate(series):
            add(
                f'<rect x="{lx:.1f}" y="120" width="11" height="11" rx="2" fill="{palette[i]}"/>'
            )
            add(
                _text(
                    lx + 17, 130, item["name"], size=12, fill=MUTED, role="series-chip"
                )
            )
            lx += 17 + _img_width(item["name"], 12) + 22

    for tick in ticks:
        y = ypx(tick)
        if abs(tick - plot_lo) > 1e-9:
            add(_line(X0, y, X1, y, GRID, 1.0, role="gridline"))
        add(
            _text(
                X0 - 12,
                y + 4,
                fmt_num(tick),
                size=11.5,
                fill=MUTED,
                anchor="end",
                role="y-tick",
            )
        )

    add(_line(X0, Y0, X0, Y1, RULE, 1.0, role="axis-y"))
    add(_line(X0, Y1, X1, Y1, RULE, 1.0, role="axis-x"))
    if plot_lo < 0 < plot_hi:
        add(_line(X0, ypx(0), X1, ypx(0), FAINT, 1.0, role="zero-line"))

    n = len(xs)
    slot = (X1 - X0) / max(n, 1)

    def cxp(index):
        return X0 + slot * (index + 0.5)

    for note in card["annotations"]:
        if note["x"] not in xs:
            continue
        x = cxp(xs.index(note["x"]))
        add(
            _line(
                x,
                Y0,
                x,
                Y1,
                accent,
                1.2,
                role="annotation-rule",
                dash="4 5",
                opacity=0.45,
            )
        )

    labels = []
    if chart in ("bar", "histogram", "grouped_bar", "stacked_bar"):
        _draw_bars(add, chart, series, palette, xs, ypx, slot, cxp, labels)
    else:
        _draw_lines(add, chart, series, palette, xs, ypx, cxp, labels)

    tick_size = 12.0 if n <= 8 else 11.0
    max_width = slot * 0.9
    for i, label in enumerate(xs):
        extra = ""
        if _img_width(label, tick_size) > max_width:
            extra = f'textLength="{max_width:.1f}" lengthAdjust="spacingAndGlyphs"'
        add(
            _text(
                cxp(i),
                Y1 + 24,
                label,
                size=tick_size,
                fill=MUTED,
                anchor="middle",
                role="x-tick",
                extra=extra,
            )
        )

    for label in labels:
        add(
            _text(
                label["x"],
                label["y"],
                label["text"],
                size=12,
                fill=label["fill"],
                anchor=label["anchor"],
                role="value-label",
            )
        )

    y_title = card["y_label"] + (f" ({card['unit']})" if card["unit"] else "")
    add(
        _text(
            (X0 + X1) / 2,
            664,
            card["x_label"],
            size=12,
            fill=MUTED,
            weight=600,
            anchor="middle",
            role="x-axis-title",
        )
    )
    add(
        f'<text x="28" y="{(Y0 + Y1) / 2:.1f}" '
        f'transform="rotate(-90 28 {(Y0 + Y1) / 2:.1f})" font-family="{_esc(FONT)}" '
        f'font-size="12" fill="{MUTED}" font-weight="600" text-anchor="middle" '
        f'data-role="y-axis-title">{_esc(y_title)}</text>'
    )

    for note in card["annotations"]:
        if note["x"] not in xs:
            continue
        x = cxp(xs.index(note["x"]))
        anchor = "middle"
        if x < X0 + 70:
            x, anchor = X0 + 6, "start"
        elif x > X1 - 70:
            x, anchor = X1 - 6, "end"
        add(
            f'<text x="{x:.1f}" y="{Y0 - 12:.1f}" font-family="{_esc(FONT)}" '
            f'font-size="12" fill="{INK}" text-anchor="{anchor}" stroke="{WHITE}" '
            f'stroke-width="3" paint-order="stroke" data-role="annotation">'
            f"{_esc(note['text'])}</text>"
        )

    add(_source_line(card))
    return "\n".join(parts) + "\n</svg>"


def _source_line(card):
    body = card["source"] if card["source"] else "Source: supplied request data"
    return (
        f'<text x="64" y="686" font-family="{_esc(FONT)}" font-size="11" '
        f'fill="{FAINT}" data-role="source">{_esc(body)}</text>'
    )


def _draw_bars(add, chart, series, palette, xs, ypx, slot, cxp, labels):
    k = len(series)
    if chart == "histogram":
        bar_w, cluster = slot - 2.4, slot
    elif chart == "grouped_bar":
        cluster = min(slot * 0.72, 164.0)
        gap = 3.0
        bar_w = (cluster - gap * (k - 1)) / k
    else:
        cluster = min(slot * 0.6, 108.0)
        bar_w = cluster

    for si, item in enumerate(series):
        color = palette[si]
        for point in item["points"]:
            if point["x"] not in xs:
                continue
            x_label = point["x"]
            y = point["y"]
            if chart == "grouped_bar":
                gap = 3.0
                x = cxp(xs.index(x_label)) - cluster / 2 + si * (bar_w + gap)
                top = ypx(max(y, 0.0))
                bottom = ypx(min(y, 0.0))
            elif chart == "stacked_bar":
                base = _stacked_base(series, si, x_label)
                x = cxp(xs.index(x_label)) - bar_w / 2
                top = ypx(base + y)
                bottom = ypx(base)
            elif chart == "histogram":
                x = X0 + slot * xs.index(x_label) + 1.2
                top = ypx(max(y, 0.0))
                bottom = ypx(min(y, 0.0))
            else:
                x = cxp(xs.index(x_label)) - bar_w / 2
                top = ypx(max(y, 0.0))
                bottom = ypx(min(y, 0.0))
            height = max(abs(bottom - top), 0.0)
            y_top = min(top, bottom)
            attrs = [
                f'x="{x:.1f}"',
                f'y="{y_top:.1f}"',
                f'width="{bar_w:.1f}"',
                f'height="{height:.1f}"',
                'rx="2"',
                f'fill="{color}"',
                f'data-series="{_esc(item["name"])}"',
                f'data-x="{_esc(x_label)}"',
                f'data-y="{fmt_num(y)}"',
            ]
            if chart == "stacked_bar":
                attrs.extend(['stroke="#FFFFFF"', 'stroke-width="2"'])
            add(_point_mark("rect", attrs, f"{item['name']}, {x_label}: {fmt_num(y)}"))
            if k == 1:
                body = fmt_num(y)
                label_x = x + bar_w / 2
                if y_top <= Y0 + 24 and height > 26:
                    labels.append(
                        {
                            "x": label_x,
                            "y": y_top + 16,
                            "text": body,
                            "anchor": "middle",
                            "fill": WHITE,
                        }
                    )
                elif y < 0:
                    labels.append(
                        {
                            "x": label_x,
                            "y": y_top + height + 16,
                            "text": body,
                            "anchor": "middle",
                            "fill": INK,
                        }
                    )
                else:
                    labels.append(
                        {
                            "x": label_x,
                            "y": y_top - 8,
                            "text": body,
                            "anchor": "middle",
                            "fill": INK,
                        }
                    )


def _draw_lines(add, chart, series, palette, xs, ypx, cxp, labels):
    for si, item in enumerate(series):
        color = palette[si]
        coords = []
        for point in item["points"]:
            if point["x"] in xs:
                coords.append((xs.index(point["x"]), point))
        coords.sort(key=lambda pair: pair[0])
        path = " ".join(
            f"{'M' if i == 0 else 'L'} {cxp(index):.2f} {ypx(point['y']):.2f}"
            for i, (index, point) in enumerate(coords)
        )
        if chart == "area" and coords:
            first = coords[0][0]
            last = coords[-1][0]
            add(
                f'<path d="{path} L {cxp(last):.2f} {ypx(0):.2f} '
                f'L {cxp(first):.2f} {ypx(0):.2f} Z" fill="{color}" opacity="0.13" '
                f'data-role="area"/>'
            )
        if chart != "scatter" and coords:
            add(
                f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.4" '
                f'stroke-linejoin="round" stroke-linecap="round" data-role="line"/>'
            )
        for index, point in coords:
            cx, cy = cxp(index), ypx(point["y"])
            r = 6.5 if chart == "scatter" else 4.6
            attrs = [
                f'cx="{cx:.2f}"',
                f'cy="{cy:.2f}"',
                f'r="{r:g}"',
                f'fill="{color}"',
                'stroke="#FFFFFF"',
                'stroke-width="2"',
                f'data-series="{_esc(item["name"])}"',
                f'data-x="{_esc(point["x"])}"',
                f'data-y="{fmt_num(point["y"])}"',
            ]
            add(
                _point_mark(
                    "circle",
                    attrs,
                    f"{item['name']}, {point['x']}: {fmt_num(point['y'])}",
                )
            )
        if coords:
            index, last = coords[-1]
            text = f"{item['name']} {fmt_num(last['y'])}"
            ly = ypx(last["y"]) + 4
            for prev in labels:
                if prev["anchor"] == "end" and abs(prev["y"] - ly) < 16:
                    ly = prev["y"] + 17
            pos = cxp(index) + 10
            anchor = "start"
            if pos + _img_width(text, 12) > X1 - 4:
                pos, anchor = X1 - 4, "end"
            labels.append(
                {"x": pos, "y": ly, "text": text, "anchor": anchor, "fill": color}
            )


def _ink_on(fill: str) -> str:
    """White on dark fills, ink on light fills, for readable slice labels."""
    raw = fill.lstrip("#")
    r, g, b = (int(raw[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return WHITE if lum < 0.5 else INK


def _draw_pie(add, card, series, accent):
    item = series[0]
    points = [p for p in item["points"] if p["y"] > 0]
    total = sum(p["y"] for p in points) or 1.0
    cx, cy, r_out, r_in = 424.0, 392.0, 172.0, 100.0
    angle = -math.pi / 2
    colors = [accent] + list(NEUTRALS)
    for i, point in enumerate(points):
        share = point["y"] / total
        sweep = share * 2 * math.pi
        fill = colors[i % len(colors)]
        if share >= 0.999:
            path = (
                f"M {cx - r_out:.2f} {cy:.2f} A {r_out:.2f} {r_out:.2f} 0 1 1 "
                f"{cx + r_out:.2f} {cy:.2f} A {r_out:.2f} {r_out:.2f} 0 1 1 "
                f"{cx - r_out:.2f} {cy:.2f} Z M {cx - r_in:.2f} {cy:.2f} "
                f"A {r_in:.2f} {r_in:.2f} 0 1 0 {cx + r_in:.2f} {cy:.2f} "
                f"A {r_in:.2f} {r_in:.2f} 0 1 0 {cx - r_in:.2f} {cy:.2f} Z"
            )
        else:
            path = _arc_path(cx, cy, r_out, r_in, angle, angle + sweep)
        pct = fmt_pct(share * 100)
        attrs = [
            f'd="{path}"',
            f'fill="{fill}"',
            'stroke="#FFFFFF"',
            'stroke-width="2"',
            f'data-series="{_esc(item["name"])}"',
            f'data-x="{_esc(point["x"])}"',
            f'data-y="{fmt_num(point["y"])}"',
            f'data-share="{fmt_pct(share * 100)}"',
        ]
        add(_point_mark("path", attrs, f"{point['x']}: {fmt_num(point['y'])} ({pct})"))
        if share >= 0.07:
            mid = angle + sweep / 2
            tx = cx + (r_out + r_in) / 2 * math.cos(mid)
            ty = cy + (r_out + r_in) / 2 * math.sin(mid) + 4
            ink = _ink_on(fill)
            add(
                _text(
                    tx, ty, pct, size=12, fill=ink, anchor="middle", role="slice-label"
                )
            )
        angle += sweep

    row_y = 262.0
    for i, point in enumerate(points):
        share = point["y"] / total
        add(
            f'<rect x="700" y="{row_y - 10:.1f}" width="12" height="12" rx="2" fill="{colors[i % len(colors)]}"/>'
        )
        add(_text(722, row_y, point["x"], size=13, fill=INK, role="legend-name"))
        if card["unit"] == "%":
            right = fmt_pct(share * 100)
        else:
            right = fmt_num(point["y"]) + (f" {card['unit']}" if card["unit"] else "")
        add(
            _text(
                X1,
                row_y,
                right,
                size=12.5,
                fill=MUTED,
                anchor="end",
                role="legend-value",
            )
        )
        row_y += 34

    add(
        _text(
            424,
            604,
            card["x_label"],
            size=12,
            fill=MUTED,
            weight=600,
            anchor="middle",
            role="x-axis-title",
        )
    )
    y_title = card["y_label"] + (f" ({card['unit']})" if card["unit"] else "")
    add(_text(700, 214, y_title, size=12, fill=MUTED, weight=600, role="y-axis-title"))
    add(_source_line(card))


def render_card(raw: str):
    text = raw.strip()
    if not text:
        return None, [
            "FIX: Output is empty. Output one raw JSON object for the chart card."
        ]
    if "```" in text:
        return None, ["FIX: Remove code fences. Output ONLY the raw JSON chart card."]
    try:
        card = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [
            f"FIX: Invalid JSON ({exc.msg}). Output one valid raw JSON object."
        ]
    fixes = _validate(card)
    if fixes:
        return None, fixes
    chart, series, accent, palette = _payload(card)
    svg = _render_svg(card, chart, series, accent, palette)
    envelope = {"svg": svg, "png": None, "png_note": PNG_NOTE, "spec": card}
    return envelope, []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    envelope, fixes = render_card(raw)
    if fixes or envelope is None:
        for line in fixes:
            print(line)
        return 1
    print(json.dumps(envelope, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
