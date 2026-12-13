#!/usr/bin/env python3
"""Two-layer checker for the chart-builder Project 90 skill.

Layer 1 (runtime) reads the case request (the OUT line plus the JSON chart card) and the
candidate envelope, then verifies the card, the rendered SVG artifact, and every data
point against the request. Layer 2 (grade) runs Layer 1 and compares the card exactly
with the hidden expected card. Stdlib only: the SVG is parsed by the local well-formedness
scanner below, and PNG is null because the skill sandbox blocks rasterizers.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

W, H = 1200.0, 720.0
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
INK = "#17211D"
MUTED = "#5C6A63"
FAINT = "#8A968F"
RULE = "#C9D2CC"
GRID = "#E6EBE8"
TINT = "#F4F6F5"
WHITE = "#FFFFFF"
ACCENT = "#0F6B5C"
NEUTRALS = ("#7C8A84", "#9AA5A0", "#B9C3BD", "#CDD5D1", "#DDE3E0")
ENVELOPE_KEYS = {"svg", "png", "png_note", "spec"}
CARD_KEYS = [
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

_ENTITY = re.compile(r"&(?:amp|lt|gt|quot|apos|#\d{1,7}|#x[0-9A-Fa-f]{1,6});")
_TAG = re.compile(
    r"<(/?)([A-Za-z][A-Za-z0-9:_-]*)"
    r'((?:\s+[A-Za-z_:][A-Za-z0-9_.:-]*\s*=\s*"[^"]*")*)\s*(/?)>'
)
_ATTR = re.compile(r'([A-Za-z_:][A-Za-z0-9_.:-]*)\s*=\s*"([^"]*)"')


def fmt_num(value: float) -> str:
    q = round(float(value), 2)
    if abs(q - round(q)) < 1e-9:
        return f"{int(round(q)):,}"
    return f"{q:,.2f}".rstrip("0").rstrip(".")


def fmt_pct(value: float) -> str:
    q = round(float(value), 1)
    if abs(q - round(q)) < 1e-9:
        return f"{int(round(q))}%"
    return f"{q:.1f}%"


def _finite(value) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _is_hex(value) -> bool:
    if not isinstance(value, str) or len(value) != 7 or value[0] != "#":
        return False
    return all(ch in "0123456789abcdefABCDEF" for ch in value[1:])


def _label(value: str) -> str:
    return f'"{value}"' if value else "value"


def _diff(actual, expected, path: str, out: list, limit: int = 12) -> None:
    if len(out) >= limit:
        return
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            out.append(f"FIX: {path} must be a JSON object.")
            return
        for key in expected:
            if key not in actual:
                out.append(f"FIX: {path} is missing {_label(key)}.")
        for key in actual:
            if key not in expected:
                out.append(f"FIX: {path} has an extra key; remove it.")
        for key in expected:
            if key in actual:
                _diff(actual[key], expected[key], f"{path}.{key}", out, limit)
        return
    if isinstance(expected, list):
        if not isinstance(actual, list):
            out.append(f"FIX: {path} must be a JSON array.")
            return
        if len(actual) != len(expected):
            out.append(
                f"FIX: {path} does not have the right number of items."
            )
        for i in range(min(len(actual), len(expected))):
            _diff(actual[i], expected[i], f"{path}[{i}]", out, limit)
        return
    if expected is None:
        if actual is not None:
            out.append(f"FIX: {path} must be null.")
        return
    if isinstance(expected, bool):
        if actual is not expected:
            out.append(f"FIX: {path} must be {str(expected).lower()}.")
        return
    if isinstance(expected, (int, float)):
        if not _finite(actual) or abs(float(actual) - float(expected)) > 1e-6:
            out.append(f"FIX: {path} does not match the number in the request.")
        return
    if not isinstance(actual, str) or actual != expected:
        out.append(f"FIX: {path} must copy the request text exactly.")


def _schema_fixes(card) -> list:
    fixes = []
    if not isinstance(card, dict):
        return ["FIX: The card must be one JSON object."]
    missing = [k for k in CARD_KEYS if k not in card]
    extra = [k for k in card if k not in CARD_KEYS]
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
    series = card["series"]
    if not isinstance(series, list) or not series:
        return fixes + ["FIX: series must be a non-empty list."]
    if len(series) > 5:
        fixes.append("FIX: Use at most five series in one chart.")
    colors = set()
    for i, item in enumerate(series):
        if not isinstance(item, dict):
            fixes.append(f"FIX: series[{i}] must be an object.")
            continue
        if set(item) != {"name", "color", "points"}:
            fixes.append(f"FIX: series[{i}] must have exactly name, color, points.")
        if not isinstance(item.get("name"), str) or not item.get("name", "").strip():
            fixes.append(f"FIX: series[{i}].name must be a non-empty string.")
        color = item.get("color")
        if color is not None:
            if not _is_hex(color):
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
        fixes.append("FIX: annotations must be a list.")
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
            elif item["x"] not in xs:
                fixes.append(f"FIX: annotations[{i}].x must match an x label exactly.")
    return fixes


def _parse_request(case_input):
    if isinstance(case_input, dict):
        return case_input, None
    text = (
        case_input
        if isinstance(case_input, str)
        else json.dumps(case_input, ensure_ascii=False)
    )
    lines = text.splitlines()
    out_path = None
    start = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if out_path is None and stripped.upper().startswith("OUT:"):
            out_path = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("{"):
            start = i
            break
    if start is None:
        return None, out_path
    payload = "\n".join(lines[start:]).strip()
    try:
        return json.loads(payload), out_path
    except json.JSONDecodeError:
        return None, out_path


def _unescape(text: str) -> str:
    def swap(match):
        token = match.group(1)
        if token == "amp":
            return "&"
        if token == "lt":
            return "<"
        if token == "gt":
            return ">"
        if token == "quot":
            return '"'
        if token == "apos":
            return "'"
        if token.startswith("#x"):
            return chr(int(token[2:], 16))
        return chr(int(token[1:]))

    return re.sub(r"&(amp|lt|gt|quot|apos|#\d{1,7}|#x[0-9A-Fa-f]{1,6});", swap, text)


def _text_ok(text: str) -> bool:
    pos = 0
    while True:
        amp = text.find("&", pos)
        if amp < 0:
            return True
        if not _ENTITY.match(text, amp):
            return False
        pos = amp + 1


def _xml_errors(svg: str) -> list:
    errs = []
    if not isinstance(svg, str) or not svg.strip():
        return ["FIX: The rendered SVG is empty."]
    pos = 0
    stack = []
    roots = 0
    size = len(svg)
    while pos < size:
        lt = svg.find("<", pos)
        text = svg[pos:] if lt < 0 else svg[pos:lt]
        if text:
            if not _text_ok(text):
                errs.append("FIX: The SVG has an unescaped ampersand in text.")
                return errs
            if not stack and text.strip():
                errs.append("FIX: The SVG has text outside its root element.")
                return errs
        if lt < 0:
            break
        if svg.startswith("<!--", lt):
            end = svg.find("-->", lt + 4)
            if end < 0:
                return errs + ["FIX: The SVG has an unterminated comment."]
            pos = end + 3
            continue
        if svg.startswith("<?", lt):
            end = svg.find("?>", lt + 2)
            if end < 0:
                return errs + ["FIX: The SVG has an unterminated declaration."]
            pos = end + 2
            continue
        match = _TAG.match(svg, lt)
        if not match:
            return errs + ["FIX: The SVG is not well-formed XML: malformed tag."]
        closing, name, attrs, selfclose = match.groups()
        for attr_match in _ATTR.finditer(attrs):
            if not _text_ok(attr_match.group(2)):
                return errs + [
                    "FIX: The SVG has an unescaped ampersand in an attribute."
                ]
        if closing:
            if not stack or stack[-1] != name:
                return errs + [
                    "FIX: The SVG is not well-formed XML: mismatched closing tag."
                ]
            stack.pop()
            if not stack:
                pass
        else:
            if not stack:
                roots += 1
            if not selfclose:
                stack.append(name)
        pos = match.end()
    if stack:
        return errs + ["FIX: The SVG is not well-formed XML: unclosed tag."]
    if roots != 1:
        return errs + ["FIX: The SVG must have exactly one root element."]
    return errs


def _attrs(text: str) -> dict:
    return {key: _unescape(val) for key, val in _ATTR.findall(text)}


def _elements(svg: str, names) -> list:
    pattern = re.compile(r"<(" + "|".join(names) + r")([^<>]*?)(/?)>", re.S)
    found = []
    for match in pattern.finditer(svg):
        tag, attr_text, selfclose = match.groups()
        inner = ""
        if not selfclose:
            end = svg.find(f"</{tag}>", match.end())
            if end >= 0:
                inner = svg[match.end() : end]
        found.append({"tag": tag, "attrs": _attrs(attr_text), "inner": inner})
    return found


def _text_nodes(svg: str) -> list:
    nodes = []
    for element in _elements(svg, ["text"]):
        body = _unescape(re.sub(r"<[^>]*>", "", element["inner"])).strip()
        if body:
            nodes.append({"text": body, "attrs": element["attrs"]})
    return nodes


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _check_svg(svg: str, want: dict, fixes: list) -> None:
    for problem in _xml_errors(svg):
        fixes.append(problem)
    if fixes:
        return
    root_match = re.match(r"\s*<svg\b([^>]*)>", svg, re.S)
    if not root_match:
        fixes.append("FIX: The artifact must start with one <svg> root element.")
        return
    root = _attrs(root_match.group(1))
    if root.get("viewBox") != "0 0 1200 720":
        fixes.append('FIX: The SVG must use viewBox="0 0 1200 720".')
    if root.get("width") != "1200" or root.get("height") != "720":
        fixes.append("FIX: The SVG must be 1200 by 720.")

    background = [
        e
        for e in _elements(svg, ["rect"])
        if e["attrs"].get("data-role") == "background"
    ]
    if not background:
        fixes.append("FIX: The SVG needs a full white background rectangle.")
    else:
        bg = background[0]["attrs"]
        if (
            bg.get("fill", "").upper() != WHITE
            or _num(bg.get("width")) != W
            or _num(bg.get("height")) != H
        ):
            fixes.append("FIX: The background must cover 1200 by 720 in white.")

    roles = {}
    for element in _elements(svg, ["line", "rect", "circle", "path", "text"]):
        role = element["attrs"].get("data-role")
        if role:
            roles[role] = roles.get(role, 0) + 1
    for banned in ("spine-top", "spine-right", "axis-top", "axis-right", "gridline-v"):
        if banned in roles:
            fixes.append(
                f"FIX: Remove the {banned} element; axes stay left and bottom only."
            )
    if want["chart"] != "pie":
        if roles.get("axis-x", 0) < 1 or roles.get("axis-y", 0) < 1:
            fixes.append("FIX: The chart needs left and bottom axis rules.")

        gridlines = [
            e
            for e in _elements(svg, ["line"])
            if e["attrs"].get("data-role") == "gridline"
        ]
        if len(gridlines) < 2:
            fixes.append("FIX: Draw faint horizontal gridlines on the value axis.")
        for element in gridlines:
            attrs = element["attrs"]
            y1, y2 = _num(attrs.get("y1")), _num(attrs.get("y2"))
            if y1 is None or y2 is None or abs(y1 - y2) > 0.01:
                fixes.append("FIX: Gridlines must be horizontal only.")
                break

    texts = _text_nodes(svg)
    values = {node["text"] for node in texts}
    for node in texts:
        lowered = node["text"].lower()
        for token in ("nan", "infinity"):
            if re.search(rf"(?<![a-z]){token}(?![a-z])", lowered):
                fixes.append(
                    "FIX: Remove the non-finite value from the chart."
                )
                break

    title = want["title"]
    if title not in values:
        fixes.append(
            "FIX: The chart title is missing or does not match the card title."
        )
    if want["subtitle"]:
        if want["subtitle"] not in values:
            fixes.append("FIX: The subtitle is missing from the chart.")
    if want["x_label"] not in values:
        fixes.append("FIX: The x-axis title is missing from the chart.")
    y_title = want["y_label"] + (f" ({want['unit']})" if want["unit"] else "")
    if y_title not in values:
        fixes.append("FIX: The y-axis title must include the label and the unit.")
    if want["source"]:
        if want["source"] not in values:
            fixes.append("FIX: The source footnote is missing from the chart.")
    else:
        if not any(node.startswith("Source:") for node in values):
            fixes.append("FIX: Every chart needs a source footnote.")

    series = want["series"]
    if want["chart"] != "pie":
        needs_label = len(series) > 1 or want["chart"] in ("line", "area", "scatter")
        for item in series if needs_label else []:
            name = item["name"]
            if not any(node == name or node.startswith(name + " ") for node in values):
                fixes.append(
                    "FIX: A series label is missing from the chart."
                )

    xs = []
    for item in series:
        for point in item["points"]:
            if point["x"] not in xs:
                xs.append(point["x"])
    for x in xs:
        if x not in values:
            fixes.append("FIX: An x tick label is missing from the chart.")

    tick_nodes = [node for node in texts if node["attrs"].get("data-role") == "x-tick"]
    axis_x = [
        e for e in _elements(svg, ["line"]) if e["attrs"].get("data-role") == "axis-x"
    ]
    if want["chart"] != "pie" and len(tick_nodes) != len(xs):
        fixes.append(
            "FIX: Draw one tick label for every x value, with nothing skipped."
        )
    if axis_x and want["chart"] != "pie":
        x1 = _num(axis_x[0]["attrs"].get("x1"))
        x2 = _num(axis_x[0]["attrs"].get("x2"))
        if x1 is not None and x2 is not None and tick_nodes:
            slot = abs(x2 - x1) / max(len(tick_nodes), 1)
            for node in tick_nodes:
                length = _num(node["attrs"].get("textLength"))
                if length is None:
                    size = _num(node["attrs"].get("font-size")) or 12.0
                    length = len(node["text"]) * size * 0.56
                if length > slot * 1.02:
                    fixes.append(
                        "FIX: X tick labels would overlap; fit or compress every label."
                    )
                    break

    marks = []
    for element in _elements(svg, ["rect", "circle", "path"]):
        attrs = element["attrs"]
        if "data-series" in attrs and "data-x" in attrs and "data-y" in attrs:
            marks.append(element)
    total = sum(len(item["points"]) for item in series)
    if len(marks) != total:
        fixes.append(
            "FIX: The chart does not show every point from the card."
        )
    for item in series:
        for point in item["points"]:
            hit = None
            for mark in marks:
                attrs = mark["attrs"]
                if (
                    attrs.get("data-series") == item["name"]
                    and attrs.get("data-x") == point["x"]
                    and attrs.get("data-y") == fmt_num(point["y"])
                ):
                    hit = mark
                    break
            if hit is None:
                fixes.append(
                    "FIX: A data point is missing from the chart or has no value."
                )
                continue
            if "<title" not in hit["inner"] or fmt_num(point["y"]) not in _unescape(
                hit["inner"]
            ):
                fixes.append(
                    "FIX: A data point is missing its value title."
                )
            attrs = hit["attrs"]
            if hit["tag"] == "rect":
                if (_num(attrs.get("width")) or 0) <= 0 or (
                    _num(attrs.get("height")) or 0
                ) < 0:
                    fixes.append(
                        "FIX: A bar has no drawable width or a negative height."
                    )
            elif hit["tag"] == "circle":
                if (_num(attrs.get("r")) or 0) <= 0:
                    fixes.append("FIX: A point marker has no radius.")
            else:
                if not attrs.get("d"):
                    fixes.append("FIX: A slice path has no geometry.")

    chart = want["chart"]
    if len(series) == 1 and chart in ("bar", "histogram"):
        for point in series[0]["points"]:
            if fmt_num(point["y"]) not in values:
                fixes.append(
                    "FIX: Label every bar value visibly on a single-series bar chart."
                )
    if chart in ("line", "area", "scatter"):
        for item in series:
            last = item["points"][-1]
            expected = f"{item['name']} {fmt_num(last['y'])}"
            if expected not in values:
                fixes.append(
                    "FIX: A series is missing its direct end label."
                )
    if chart == "pie":
        total_value = sum(float(p["y"]) for p in series[0]["points"]) or 1.0
        for point in series[0]["points"]:
            pct = fmt_pct(float(point["y"]) / total_value * 100)
            if pct not in values:
                fixes.append(
                    "FIX: A pie slice is missing its share label."
                )

    accent = ACCENT
    for item in series:
        if item["color"]:
            accent = item["color"].upper()
            break
    allowed = {WHITE, INK, MUTED, FAINT, RULE, GRID, TINT, ACCENT, accent, *NEUTRALS}
    used = set()
    for match in re.finditer(r'(?:fill|stroke|stop-color)="(#[0-9A-Fa-f]{6})"', svg):
        used.add(match.group(1).upper())
    stray = sorted(used - allowed)
    if stray:
        fixes.append(
            "FIX: Use one accent color plus neutral greys; remove colors outside that palette."
        )

    sizes = []
    for match in re.finditer(r'font-size="([0-9.]+)"', svg):
        sizes.append(float(match.group(1)))
    if not sizes:
        fixes.append("FIX: The chart has no readable text.")
    else:
        if min(sizes) < 10:
            fixes.append(
                "FIX: Text must stay at 11-12pt or larger; nothing below 10px."
            )
        if max(sizes) < 20:
            fixes.append("FIX: The title needs headline type (at least 20px).")
        if sum(1 for s in sizes if 11 <= s <= 13) < 4:
            fixes.append("FIX: Use readable 11-12pt type for labels and ticks.")


def _parse_candidate(output: str):
    """Return (kind, payload, fixes) for an envelope or a bare card candidate."""
    text = (output or "").strip()
    if not text:
        return (
            None,
            None,
            ["FIX: Output is empty. Render the card into the SVG envelope."],
        )
    if "```" in text:
        return None, None, ["FIX: Remove code fences; output the raw JSON only."]
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return (
            None,
            None,
            ["FIX: Output one JSON object, either the card or the envelope."],
        )
    if not isinstance(payload, dict):
        return None, None, ["FIX: The output must be one JSON object."]
    keys = set(payload)
    if keys == set(CARD_KEYS):
        schema = _schema_fixes(payload)
        if schema:
            return None, None, schema
        return "card", payload, []
    if keys != ENVELOPE_KEYS:
        missing = sorted(ENVELOPE_KEYS - keys)
        extra = sorted(keys - ENVELOPE_KEYS)
        problems = []
        if missing:
            problems.append(f"FIX: The output is missing: {', '.join(missing)}.")
        if extra:
            problems.append(f"FIX: Remove output keys: {', '.join(extra)}.")
        return None, None, problems
    if not isinstance(payload["svg"], str) or not payload["svg"].strip():
        return None, None, ["FIX: envelope.svg must hold the rendered SVG markup."]
    if payload["png"] is not None:
        return (
            None,
            None,
            ["FIX: envelope.png must be null; the sandbox skips the 2x PNG."],
        )
    if not isinstance(payload["png_note"], str) or not payload["png_note"].strip():
        return None, None, ["FIX: envelope.png_note must explain the skipped PNG."]
    if not isinstance(payload["spec"], dict):
        return None, None, ["FIX: envelope.spec must be the chart card object."]
    schema = _schema_fixes(payload["spec"])
    if schema:
        return None, None, schema
    return "envelope", payload, []


def check_runtime(case_input, output: str) -> list:
    kind, payload, fixes = _parse_candidate(output)
    if fixes or payload is None:
        return fixes or ["FIX: Invalid output."]
    want, _out_path = _parse_request(case_input)
    if not isinstance(want, dict):
        return ["FIX: The case request is not readable as a JSON chart card."]
    card = payload if kind == "card" else payload["spec"]
    diffs = []
    _diff(card, want, "spec", diffs)
    fixes.extend(diffs)
    if not fixes and kind == "envelope":
        _check_svg(payload["svg"], want, fixes)
    return fixes


def _parse_case(case):
    case_input = case.get("input")
    expected = case.get("expected")
    if isinstance(expected, str):
        try:
            expected = json.loads(expected)
        except json.JSONDecodeError:
            pass
    return case_input, expected


def check_grade(case, output: str) -> list:
    fixes = check_runtime(case.get("input"), output)
    if fixes:
        return fixes
    _case_input, expected = _parse_case(case)
    if not isinstance(expected, dict):
        return ["FIX: The expected card is missing."]
    kind, payload, _ = _parse_candidate(output)
    card = payload if kind == "card" else payload["spec"]
    diffs = []
    _diff(card, expected, "spec", diffs)
    return diffs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    if args.phase == "runtime":
        issues = check_runtime(case["input"], output)
    else:
        issues = check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
