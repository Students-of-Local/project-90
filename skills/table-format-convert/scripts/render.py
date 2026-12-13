#!/usr/bin/env python3
"""Deterministic renderer for the table-format-convert Project 90 skill.

The <=3B student only transcribes: it copies the request (target format, column mapping,
sort, filter) and every source cell into one flat JSON card.  This script owns all of the
mechanical work that a small model gets wrong: column renaming and reordering, value type
normalization (int, decimal, ISO date), row filtering, deterministic sorting, and exact
serialization to Markdown, CSV, TSV, or JSONL.

Input  (--input): the student's raw JSON card.
Output (stdout): the finished table, or `FIX: ...` lines on stderr-free stdout with exit 1.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

TARGET_FORMATS = ("markdown", "csv", "tsv", "jsonl")
COLUMN_TYPES = ("text", "int", "decimal", "date")
REQUIRED_KEYS = ("target_format", "columns", "rows")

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


def _text(value):
    """Cell text for any JSON value the student might emit."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    return str(value)


def load_card(raw):
    """Parse the student's card, tolerating fences but nothing else structural."""
    text = raw.strip()
    if "```" in text:
        text = (
            text.replace("```json", "")
            .replace("```JSON", "")
            .replace("```", "")
            .strip()
        )
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError(
            "FIX: Output must be one raw JSON object with keys target_format, columns, sort_by, "
            "filter, rows."
        )
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"FIX: Invalid JSON syntax ({exc}). Use double quotes and commas between every key and value."
        )
    if not isinstance(data, dict):
        raise ValueError("FIX: Top-level JSON value must be one object {...}.")
    missing = [key for key in REQUIRED_KEYS if key not in data]
    if missing:
        raise ValueError("FIX: Missing required JSON keys: " + ", ".join(missing) + ".")
    return data


def parse_columns(data):
    """Read columns into (source_col, target_col, type) triples in requested order."""
    columns = data.get("columns")
    if not isinstance(columns, list) or not columns:
        raise ValueError(
            'FIX: "columns" must be a non-empty list of objects with source_col, target_col, and type.'
        )
    parsed = []
    for idx, item in enumerate(columns, start=1):
        if (
            isinstance(item, list)
            and len(item) == 3
            and all(isinstance(part, str) for part in item)
        ):
            source, target, kind = (part.strip() for part in item)
        elif isinstance(item, dict):
            source = _text(item.get("source_col")).strip()
            target = _text(item.get("target_col")).strip()
            kind = _text(item.get("type")).strip().lower()
        else:
            raise ValueError(
                f'FIX: columns[{idx}] must be an object {{"source_col": ..., "target_col": ..., '
                '"type": ...}}.'
            )
        if not source or not target or not kind:
            raise ValueError(
                f"FIX: columns[{idx}] must fill source_col, target_col, and type from the COLUMNS line."
            )
        if kind not in COLUMN_TYPES:
            raise ValueError(
                f"FIX: columns[{idx}] type {kind!r} is not allowed. Use one of: text, int, decimal, date."
            )
        parsed.append((source, target, kind))
    return parsed


def parse_rows(data):
    rows = data.get("rows")
    if not isinstance(rows, list):
        raise ValueError(
            'FIX: "rows" must be a list of objects, one per source data row.'
        )
    for idx, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ValueError(
                f"FIX: rows[{idx}] is not an object. Every row must be an object whose keys are the "
                "SOURCE column names and whose values are that row's cell text."
            )
    return rows


def _lookup(row, name):
    """Cell text for a source column, tolerating case and padding differences in the key."""
    if name in row:
        return _text(row[name])
    wanted = name.strip().lower()
    for key, value in row.items():
        if _text(key).strip().lower() == wanted:
            return _text(value)
    return None


def _amount(text):
    """Decimal value of a printed amount, or None when it is not a number."""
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


def _iso_date(text):
    """ISO date for a printed date, or None when the text is not a date."""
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


def coerce_cell(value, kind, label, row_no):
    """Return (display text, sort key) for one cell, or raise a FIX line naming the cell."""
    text = _text(value).strip().replace("\r", " ").replace("\n", " ")
    if kind == "text":
        return re.sub(r"\s+", " ", text).strip(), re.sub(
            r"\s+", " ", text
        ).strip().casefold()
    if kind == "int":
        number = _amount(text)
        if number is None:
            raise ValueError(
                f"FIX: Row {row_no} column {label!r} value {text!r} is not an integer. Copy the cell "
                "text exactly as printed."
            )
        whole = int(number.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return str(whole), Decimal(whole)
    if kind == "decimal":
        number = _amount(text)
        if number is None:
            raise ValueError(
                f"FIX: Row {row_no} column {label!r} value {text!r} is not a number. Copy the cell "
                "text exactly as printed, currency sign and all."
            )
        if number == 0:
            number = abs(number)
        rounded = number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return f"{rounded:.2f}", rounded
    iso = _iso_date(text)
    if iso is None:
        raise ValueError(
            f"FIX: Row {row_no} column {label!r} value {text!r} is not a date. Copy the cell text "
            "exactly as printed."
        )
    return iso, iso


def _norm_op(op):
    cleaned = _text(op).strip().lower()
    if cleaned in {"", "=", "==", "eq", "is"}:
        return "="
    if cleaned in {"!=", "<>", "ne", "not"}:
        return "!="
    if cleaned in {">=", "ge", ">="}:
        return ">="
    if cleaned in {"<=", "le"}:
        return "<="
    if cleaned == ">":
        return ">"
    if cleaned == "<":
        return "<"
    return None


def parse_filter(raw):
    """Read the filter into (column, op, value), or None when there is no filter."""
    if raw is None:
        return None
    if isinstance(raw, dict):
        column = _text(raw.get("column")).strip() or _text(raw.get("col")).strip()
        if not column:
            return None
        op = _norm_op(raw.get("op")) or "="
        value = _text(raw.get("value")).strip()
        return (column, op, value)
    text = _text(raw).strip()
    if not text or text == "-":
        return None
    match = FILTER_RE.match(text)
    if not match:
        return None
    column, op, value = match.groups()
    normalized = _norm_op(op)
    if normalized is None:
        return None
    return (column.strip(), normalized, value.strip())


def _compare(left, right, op):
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


def matches(cell_text, op, wanted):
    """Filter match on the raw printed cell, numeric when both sides are numbers."""
    left_num = _amount(cell_text)
    right_num = _amount(wanted)
    if left_num is not None and right_num is not None:
        return _compare(left_num, right_num, op)
    if op in {">", "<", ">=", "<="}:
        return _compare(
            _text(cell_text).strip().casefold(), _text(wanted).strip().casefold(), op
        )
    equal = _text(cell_text).strip().casefold() == _text(wanted).strip().casefold()
    return equal if op == "=" else not equal


def parse_sort(sort_by):
    """Read `sort_by` into (column, descending), or None when no sorting is requested."""
    text = _text(sort_by).strip()
    if not text or text == "-":
        return None
    if text.lower().startswith("by "):
        text = text[3:].strip()
    parts = text.split()
    descending = False
    if len(parts) > 1 and parts[-1].lower() in {
        "asc",
        "ascending",
        "desc",
        "descending",
    }:
        descending = parts[-1].lower().startswith("desc")
        parts = parts[:-1]
    if not parts:
        return None
    return " ".join(parts).strip(), descending


def _resolve(columns, name):
    wanted = _text(name).strip().lower()
    for source, target, _kind in columns:
        if _text(target).strip().lower() == wanted:
            return source, target
    for source, target, _kind in columns:
        if _text(source).strip().lower() == wanted:
            return source, target
    return None


def render_markdown(header, rows):
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for row in rows:
        cells = [
            _text(cell).replace("|", "\\|").replace("\r", " ").replace("\n", " ")
            for cell in row
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def render_delimited(header, rows, delimiter):
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().rstrip("\n")


def render_jsonl(header, rows, kinds):
    lines = []
    for row in rows:
        record = {}
        for name, kind, cell in zip(header, kinds, row):
            record[name] = int(cell) if kind == "int" else cell
        lines.append(json.dumps(record, ensure_ascii=False))
    return "\n".join(lines)


def render_card(data):
    """Turn a parsed card into the finished table string."""
    target = _text(data.get("target_format")).strip().lower()
    if target not in TARGET_FORMATS:
        raise ValueError(
            f"FIX: target_format {target!r} is not allowed. Use one of: markdown, csv, tsv, jsonl."
        )
    columns = parse_columns(data)
    raw_rows = parse_rows(data)

    filter_spec = parse_filter(data.get("filter"))
    if filter_spec is not None:
        resolved = _resolve(columns, filter_spec[0])
        column_name = filter_spec[0]
        if resolved is not None:
            column_name = resolved[0]
        kept = []
        for idx, row in enumerate(raw_rows, start=1):
            cell = _lookup(row, column_name)
            if cell is None and resolved is not None:
                cell = _lookup(row, resolved[1])
            if cell is None:
                continue
            if matches(cell, filter_spec[1], filter_spec[2]):
                kept.append(row)
        raw_rows = kept

    table = []
    for idx, row in enumerate(raw_rows, start=1):
        record = {}
        for source, _target, _kind in columns:
            if _lookup(row, source) is None:
                keys = ", ".join(sorted(_text(key) for key in row)) or "none"
                raise ValueError(
                    f"FIX: Row {idx} has no key for source column {source!r} (row keys: {keys}). Use "
                    "the SOURCE column names as the keys of every row object."
                )
        for source, tgt, kind in columns:
            display, key = coerce_cell(_lookup(row, source), kind, tgt, idx)
            record[tgt] = (display, key)
        table.append(record)

    order = parse_sort(data.get("sort_by"))
    descending = False
    if order is not None:
        sort_column, descending = order
        if table and sort_column not in table[0]:
            raise ValueError(
                "FIX: sort_by "
                + repr(sort_column)
                + " does not match any target_col. Use the target column name from the COLUMNS line."
            )
        if table:
            table.sort(key=lambda item: item[sort_column][1], reverse=descending)

    header = [target_name for _source, target_name, _kind in columns]
    kinds = [kind for _source, _target, kind in columns]
    rows = [[record[name][0] for name in header] for record in table]

    if target == "markdown":
        return render_markdown(header, rows)
    if target == "csv":
        return render_delimited(header, rows, ",")
    if target == "tsv":
        return render_delimited(header, rows, "\t")
    return render_jsonl(header, rows, kinds)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        data = load_card(raw)
        output = render_card(data)
    except (ValueError, json.JSONDecodeError) as exc:
        message = str(exc) if str(exc).startswith("FIX:") else f"FIX: {exc}"
        print(message)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
