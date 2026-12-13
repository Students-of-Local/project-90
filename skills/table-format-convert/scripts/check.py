#!/usr/bin/env python3
"""Deterministic two-layer checker for the table-format-convert Project 90 skill.

Layer 1 (`runtime`): reads ONLY the case input (the request lines plus the source table) and the
candidate output.  It re-derives the requested target format, the target header, and the number
of rows the request keeps, then verifies the finished table has that exact shape in that exact
format.  No ground truth is touched, so its FIX lines are safe to show the student.

Layer 2 (`grade`): runs Layer 1, then compares the finished table against case["expected"] line
by line and cell by cell, with no subset matching and no value tolerance.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

TARGET_FORMATS = ("markdown", "csv", "tsv", "jsonl")
COLUMN_TYPES = ("text", "int", "decimal", "date")
SHAPE_FIX = (
    "FIX: Output must be the finished table for the request: a header row with exactly the "
    "COLUMNS target names in order, then one row per source row the FILTER keeps. Output the "
    "JSON card with target_format, columns, sort_by, filter, and rows."
)
MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
CURRENCY_RE = re.compile(r"(?i)\b(?:usd|eur|gbp|cad|aud|jpy|chf)\b|[$€£¥]")
ISO_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
US_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
MONTH_FIRST_RE = re.compile(r"^([A-Za-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})$")
DAY_FIRST_RE = re.compile(r"^(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\.?,?\s+(\d{4})$")
FILTER_RE = re.compile(r"^\s*([^<>=!]+?)\s*(<=|>=|!=|==|=|<|>)\s*(.*?)\s*$")
HEADER_LINE_RE = re.compile(
    r"(?im)^\s*(target|columns|sort by|filter|source)\s*:\s*(.*?)\s*$"
)
TR_RE = re.compile(r"(?is)<tr[^>]*>(.*?)</tr\s*>")
CELL_RE = re.compile(r"(?is)<t[dh][^>]*>(.*?)</t[dh]\s*>")
TAG_RE = re.compile(r"(?s)<[^>]*>")


def _text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    return str(value)


def _amount(text: str) -> Decimal | None:
    value = _text(text).strip()
    if not value:
        return None
    negative = value.startswith("(") and value.endswith(")")
    if negative:
        value = value[1:-1]
    value = CURRENCY_RE.sub("", value).replace(",", "").replace(" ", "")
    if value.startswith("+"):
        value = value[1:]
    if not value or not re.match(r"^-?\d*\.?\d+$", value):
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    if negative and number > 0:
        number = -number
    return number


def _norm_op(op: str) -> str | None:
    cleaned = _text(op).strip().lower()
    if cleaned in {"", "=", "==", "eq"}:
        return "="
    if cleaned in {"!=", "<>", "ne"}:
        return "!="
    if cleaned == ">=":
        return ">="
    if cleaned == "<=":
        return "<="
    if cleaned == ">":
        return ">"
    if cleaned == "<":
        return "<"
    return None


def _compare(left: Any, right: Any, op: str) -> bool:
    if op == "=":
        return left == right
    if op == "!=":
        return left != right
    if op == ">":
        return left > right
    if op == ">=":
        return left >= right
    if op == "<":
        return left < right
    return left <= right


def _matches(cell_text: str, op: str, wanted: str) -> bool:
    left_num = _amount(cell_text)
    right_num = _amount(wanted)
    if left_num is not None and right_num is not None:
        return _compare(left_num, right_num, op)
    if op in {">", "<", ">=", "<="}:
        return _compare(cell_text.strip().casefold(), wanted.strip().casefold(), op)
    equal = cell_text.strip().casefold() == wanted.strip().casefold()
    return equal if op == "=" else not equal


def _parse_markdown_row(line: str) -> list[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    cells = re.split(r"(?<!\\)\|", body)
    return [cell.replace("\\|", "|").strip() for cell in cells]


def _is_separator(cells: list[str]) -> bool:
    return bool(cells) and all(re.match(r"^:?-{2,}:?$", cell.strip()) for cell in cells)


def _parse_html_rows(body: str) -> list[list[str]]:
    rows = []
    for raw in TR_RE.findall(body):
        cells = [_text(TAG_RE.sub("", cell)).strip() for cell in CELL_RE.findall(raw)]
        if cells:
            rows.append(cells)
    return rows


def parse_request(input_text: str) -> dict[str, Any]:
    """Read the request lines and the source table out of the case input."""
    lines = input_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    request: dict[str, Any] = {
        "target": "",
        "columns": [],
        "sort_by": None,
        "filter": None,
        "source_format": "",
        "header": [],
        "rows": [],
        "body": "",
    }
    body_start = 0
    for idx, line in enumerate(lines):
        match = HEADER_LINE_RE.match(line)
        if not match:
            continue
        key, value = match.group(1).lower(), match.group(2).strip()
        if key == "target":
            request["target"] = value.lower()
        elif key == "columns":
            request["columns"] = _parse_columns_line(value)
        elif key == "sort by":
            request["sort_by"] = None if value in {"", "-"} else value
        elif key == "filter":
            request["filter"] = None if value in {"", "-"} else value
        elif key == "source":
            request["source_format"] = value.lower()
            body_start = idx + 1
    body_lines = lines[body_start:] if body_start else []
    request["body"] = "\n".join(body_lines)
    header, rows = _parse_source(
        request["source_format"], body_lines, request["columns"]
    )
    request["header"] = header
    request["rows"] = rows
    return request


def _parse_columns_line(value: str) -> list[tuple[str, str, str]]:
    columns = []
    for part in value.split(","):
        chunk = part.strip()
        if not chunk:
            continue
        mapping, _sep, kind = chunk.partition(":")
        source, _arrow, target = mapping.partition("->")
        columns.append(
            (source.strip(), target.strip() or source.strip(), kind.strip().lower())
        )
    return columns


def _parse_source(
    source_format: str, body_lines: list[str], columns: list[tuple[str, str, str]]
) -> tuple[list[str], list[dict[str, str]]]:
    """Header names and raw cell rows of the source table, for row-count and key checks."""
    while body_lines and not body_lines[0].strip():
        body_lines = body_lines[1:]
    while body_lines and not body_lines[-1].strip():
        body_lines = body_lines[:-1]
    body = "\n".join(body_lines)

    if source_format == "html" or "<table" in body.lower():
        table = _parse_html_rows(body)
        if not table:
            return [], []
        return table[0], [_zip_row(table[0], row) for row in table[1:]]

    if source_format == "jsonl":
        header: list[str] = []
        rows = []
        for line in body_lines:
            text = line.strip()
            if not text:
                continue
            try:
                record = json.loads(text)
            except json.JSONDecodeError:
                continue
            if not isinstance(record, dict):
                continue
            if not header:
                header = [_text(key) for key in record]
            rows.append({_text(key): _text(value) for key, value in record.items()})
        return header, rows

    if source_format in {"csv", "tsv"}:
        delimiter = "\t" if source_format == "tsv" else ","
        try:
            table = list(csv.reader(io.StringIO(body), delimiter=delimiter))
        except csv.Error:
            return [], []
        table = [
            [cell.strip() for cell in row]
            for row in table
            if any(cell.strip() for cell in row)
        ]
        if not table:
            return [], []
        return table[0], [_zip_row(table[0], row) for row in table[1:]]

    table = []
    for line in body_lines:
        if not line.strip():
            continue
        cells = _parse_markdown_row(line)
        if _is_separator(cells):
            continue
        table.append(cells)
    if not table:
        return [], []
    return table[0], [_zip_row(table[0], row) for row in table[1:]]


def _zip_row(header: list[str], cells: list[str]) -> dict[str, str]:
    record = {}
    for idx, name in enumerate(header):
        record[name] = cells[idx] if idx < len(cells) else ""
    return record


def _expected_row_count(request: dict[str, Any]) -> int | None:
    """How many source rows the FILTER line keeps, or None when it cannot be derived."""
    rows = request["rows"]
    spec = request["filter"]
    if spec is None:
        return len(rows)
    match = FILTER_RE.match(spec)
    if not match:
        return None
    column, op, wanted = match.groups()
    normalized = _norm_op(op)
    if normalized is None:
        return None
    column = column.strip()
    if request["header"] and column not in request["header"]:
        for name in request["header"]:
            if name.lower() == column.lower():
                column = name
                break
        else:
            return None
    return sum(
        1 for row in rows if _matches(row.get(column, ""), normalized, wanted.strip())
    )


def _iso_date(text: str) -> str | None:
    value = _text(text).strip()
    iso = ISO_RE.match(value)
    if iso:
        y, m, d = (int(part) for part in iso.groups())
    else:
        us = US_RE.match(value)
        if us:
            m, d, y = (int(part) for part in us.groups())
        else:
            month_first = MONTH_FIRST_RE.match(value)
            if month_first:
                month_name, d, y = month_first.groups()
                m = MONTHS.get(month_name.lower(), 0)
                d, y = int(d), int(y)
            else:
                day_first = DAY_FIRST_RE.match(value)
                if not day_first:
                    return None
                d, month_name, y = day_first.groups()
                m = MONTHS.get(month_name.lower(), 0)
                d, y = int(d), int(y)
    try:
        return date(y, m, d).isoformat()
    except ValueError:
        return None


def _cell_shape_ok(cell: str, kind: str) -> str | None:
    """Why a finished cell does not match the requested column type, or None when it does."""
    text = cell.strip()
    if kind == "int":
        return (
            None
            if re.match(r"^-?\d+$", text)
            else "a whole number without commas or symbols"
        )
    if kind == "decimal":
        return (
            None
            if re.match(r"^-?\d+\.\d{2}$", text)
            else "a number with exactly two decimals"
        )
    if kind == "date":
        return None if _iso_date(text) == text else "a real date as YYYY-MM-DD"
    return None


def parse_output(
    output: str, target: str
) -> tuple[list[str] | None, list[list[str]] | None, list[str]]:
    """Header and data rows of the finished table, or FIX lines when it is malformed."""
    raw = output.strip("\ufeff").strip()
    if not raw:
        return (
            None,
            None,
            [
                "FIX: Output is empty. Your card rendered nothing; output the JSON card with target_format, "
                "columns, sort_by, filter, and rows."
            ],
        )
    if "```" in raw:
        return (
            None,
            None,
            [
                "FIX: Remove markdown code fences from the card. Output ONLY the raw JSON object."
            ],
        )

    if target == "jsonl":
        header: list[str] = []
        rows = []
        for idx, line in enumerate(raw.splitlines(), start=1):
            text = line.strip()
            if not text:
                continue
            try:
                record = json.loads(text)
            except json.JSONDecodeError:
                return (
                    None,
                    None,
                    [
                        f"FIX: Output line {idx} is not valid JSON. Every row must be one JSON object."
                    ],
                )
            if not isinstance(record, dict):
                return (
                    None,
                    None,
                    [
                        f"FIX: Output line {idx} must be a JSON object, not {type(record).__name__}."
                    ],
                )
            if not header:
                header = [_text(key) for key in record]
            rows.append([_text(value) for value in record.values()])
            if [_text(key) for key in record] != header:
                return (
                    None,
                    None,
                    [
                        "FIX: Every JSONL line must carry the same keys in the same order as the COLUMNS line."
                    ],
                )
        return header, rows, []

    if target == "markdown":
        lines = [line for line in raw.splitlines() if line.strip()]
        if not lines:
            return None, None, ["FIX: Output is empty. Output a Markdown table."]
        if not lines[0].strip().startswith("|"):
            return (
                None,
                None,
                [
                    "FIX: A Markdown table starts with a pipe row like | a | b |. Remove any prose or heading "
                    "before the table."
                ],
            )
        table = [_parse_markdown_row(line) for line in lines]
        header = table[0]
        if len(table) > 1 and _is_separator(table[1]):
            data = table[2:]
        else:
            return (
                None,
                None,
                [
                    "FIX: The Markdown table needs a separator row after the header, like | --- | --- |."
                ],
            )
        return header, data, []

    delimiter = "\t" if target == "tsv" else ","
    try:
        table = list(csv.reader(io.StringIO(raw), delimiter=delimiter))
    except csv.Error as exc:
        return None, None, [f"FIX: Output is not parseable {target.upper()} ({exc})."]
    table = [row for row in table if any(cell.strip() for cell in row)]
    if not table:
        return (
            None,
            None,
            [
                "FIX: Output is empty. Output a header row then one row per kept source row."
            ],
        )
    label = "TSV" if target == "tsv" else "CSV"
    if table[0][0].strip() in {"Here", "Below", "Sure", "The"}:
        return (
            None,
            None,
            [f"FIX: Remove prose. Output ONLY the {label} header row and data rows."],
        )
    return table[0], table[1:], []


def check_runtime(input_text: str, output: str) -> list[str]:
    request = parse_request(input_text)
    target = request["target"]
    if target not in TARGET_FORMATS:
        return [
            "FIX: The request names no usable TARGET, so the format cannot be checked."
        ]

    columns = request["columns"]
    if not columns:
        return ["FIX: The request names no COLUMNS mapping to verify against."]
    wanted_header = [target_name for _source, target_name, _kind in columns]

    header, rows, fixes = parse_output(output, target)
    if header is None or rows is None:
        return [SHAPE_FIX]
    fixes = list(fixes)

    if [cell.strip() for cell in header] != wanted_header:
        return [SHAPE_FIX]

    for idx, row in enumerate(rows, start=2):
        if len(row) != len(wanted_header):
            fixes.append(
                f"FIX: Line {idx} has {len(row)} cells but the header has {len(wanted_header)}. Keep one "
                "cell per target column."
            )
            continue
        for kind, cell in zip([kind for _s, _t, kind in columns], row):
            shape = _cell_shape_ok(cell, kind)
            if shape is not None:
                fixes.append(
                    f"FIX: Line {idx} cell {cell.strip()!r} is not {shape}. Copy the cell text exactly as "
                    "printed; the script formats it."
                )

    expected = _expected_row_count(request)
    if expected is not None and len(rows) != expected:
        fixes.append(
            "FIX: The output row count does not match the source rows the FILTER keeps. Copy every "
            "source row into rows and copy the FILTER line into filter; the script filters."
        )
    return fixes


def _normalize(text: str) -> list[str]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n").split("\n")
    return [line.rstrip() for line in lines]


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    input_text = str(case["input"])
    errors = check_runtime(input_text, output)
    if errors:
        return errors

    got = _normalize(output)
    expected_raw = case["expected"]
    expected = _normalize(
        expected_raw if isinstance(expected_raw, str) else json.dumps(expected_raw)
    )
    if got == expected:
        return []

    labels: list[str] = []
    if len(got) != len(expected):
        labels.append(f"FAIL: output has {len(got)} line(s), expected {len(expected)}.")
    for idx in range(min(len(got), len(expected))):
        if got[idx] != expected[idx]:
            labels.append(
                f"FAIL: line {idx + 1}: got {got[idx]!r}, expected {expected[idx]!r}"
            )
            break
    return labels or ["FAIL: rendered table differs from the expected table."]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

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
