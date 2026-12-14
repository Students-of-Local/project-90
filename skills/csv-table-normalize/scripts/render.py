#!/usr/bin/env python3
"""Render a csv-table-normalize transcription card into canonical CSV.

The <=3B student only copies the input lines, verbatim, into one JSON card.  This script
owns every mechanical step a small model gets wrong: request-line parsing, delimiter
detection, header snake_casing, quote handling, whitespace/date/currency/number
normalization, unquoted-comma repair, blank and repeated-header row removal, deduping, and
optional sorting.

Input  (--input): the student's raw JSON card.
Output (stdout): the finished CSV, or `FIX: ...` lines on stdout with exit 1.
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
from itertools import combinations
from pathlib import Path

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

NAME_COLUMNS = {
    "name",
    "full_name",
    "fullname",
    "customer",
    "client",
    "contact",
    "person",
}
DATE_COLUMNS = {"joined", "signup", "created", "birthday", "dob"}
MONEY_KEYS = (
    "amount",
    "price",
    "total",
    "cost",
    "fee",
    "balance",
    "subtotal",
    "salary",
    "paid",
)
DELIMITERS = (",", ";", "\t", "|")
CURRENCY_RE = re.compile(r"(?i)\b(?:usd|eur|gbp|cad|aud|jpy|chf)\b|[$€£¥]")
ISO_RE = re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$")
US_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
MONTH_FIRST_RE = re.compile(r"^([A-Za-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})$")
DAY_FIRST_RE = re.compile(r"^(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\.?,?\s+(\d{4})$")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
COLUMNS_RE = re.compile(r"(?i)^\s*columns?\s*:\s*(.*)$")
CSV_MARKER_RE = re.compile(r"(?i)^\s*csv\s*:?\s*$")
SORT_RE = re.compile(r"(?i)^\s*sort\s+by\s*:\s*(.*)$")
DELIM_RE = re.compile(r"(?i)^\s*delimiter\s*:\s*(.*)$")

DEFAULT_FLAGS = {
    "snake_case_headers": True,
    "trim": True,
    "lowercase_emails": True,
    "title_case_names": True,
    "iso_dates": True,
    "two_decimal_amounts": True,
    "dedupe_rows": True,
}


def _text(value: object) -> str:
    if value is None:
        return ""
    return value if isinstance(value, str) else str(value)


def snake_case(name: str) -> str:
    text = re.sub(r"[^0-9A-Za-z]+", "_", name.strip())
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", text)
    return re.sub(r"_+", "_", text).strip("_").lower()


def role(column: str) -> str:
    key = snake_case(column)
    if "email" in key or "e-mail" in key:
        return "email"
    if "date" in key or key in DATE_COLUMNS:
        return "date"
    if any(word in key for word in MONEY_KEYS):
        return "amount"
    if key in NAME_COLUMNS:
        return "name"
    return "text"


def unquote(cell: str) -> str:
    text = cell.strip()
    while len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        text = text[1:-1].replace('""', '"').strip()
    return text


def _date_parts(cell: str) -> tuple[int, int, int] | None:
    text = unquote(cell)
    match = ISO_RE.match(text)
    if match:
        y, m, d = (int(g) for g in match.groups())
    else:
        match = US_RE.match(text)
        if match:
            m, d, y = (int(g) for g in match.groups())
        else:
            match = MONTH_FIRST_RE.match(text)
            if match:
                month_name, d, y = match.groups()
                m = MONTHS.get(month_name.lower(), 0)
                d, y = int(d), int(y)
            else:
                match = DAY_FIRST_RE.match(text)
                if not match:
                    return None
                d, month_name, y = match.groups()
                m = MONTHS.get(month_name.lower(), 0)
                d, y = int(d), int(y)
    try:
        date(y, m, d)
    except ValueError:
        return None
    return y, m, d


def clean_date(cell: str) -> str:
    parts = _date_parts(cell)
    if parts is None:
        return unquote(cell)
    y, m, d = parts
    return f"{y:04d}-{m:02d}-{d:02d}"


def _amount_value(cell: str) -> Decimal | None:
    text = unquote(cell)
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    if text.startswith("-"):
        negative = True
        text = text[1:]
    if text.endswith("-"):
        negative = True
        text = text[:-1]
    text = CURRENCY_RE.sub("", text)
    text = text.replace(",", "").replace(" ", "").replace("\u00a0", "")
    if text.startswith("+"):
        text = text[1:]
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    if negative and value > 0:
        value = -value
    return value


def clean_amount(cell: str) -> str:
    value = _amount_value(cell)
    if value is None:
        return unquote(cell)
    return f"{value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"


def clean_cell(column: str, cell: str, flags: dict[str, bool]) -> str:
    kind = role(column)
    if kind == "email":
        text = unquote(cell)
        return text.lower() if flags["lowercase_emails"] else text
    if kind == "date":
        return clean_date(cell) if flags["iso_dates"] else unquote(cell)
    if kind == "amount":
        return clean_amount(cell) if flags["two_decimal_amounts"] else unquote(cell)
    if kind == "name":
        text = unquote(cell)
        if flags["trim"]:
            text = " ".join(text.split())
        return text.title() if flags["title_case_names"] else text
    text = unquote(cell)
    return " ".join(text.split()) if flags["trim"] else text


def _cell_fits(kind: str, cell: str) -> int:
    text = unquote(cell)
    if not text:
        return 0
    if kind == "email":
        return 3 if EMAIL_RE.match(text) else 0
    if kind == "date":
        return 3 if _date_parts(text) is not None else 0
    if kind == "amount":
        return 3 if _amount_value(text) is not None else 0
    return 1


def _split_cells(line: str, delimiter: str) -> list[str]:
    try:
        row = next(
            csv.reader(
                io.StringIO(line.lstrip()),
                delimiter=delimiter,
                skipinitialspace=True,
            )
        )
    except (csv.Error, StopIteration):
        raise ValueError(
            "FIX: A source line could not be parsed. Copy that line again exactly as printed, "
            "including its quotes."
        )
    return [cell.strip() for cell in row]


def _parse_any(text: str, delimiter: str) -> list[str]:
    try:
        return [
            cell.strip()
            for cell in next(
                csv.reader(
                    io.StringIO(text.lstrip()),
                    delimiter=delimiter,
                    skipinitialspace=True,
                )
            )
        ]
    except (csv.Error, StopIteration):
        return [text]


def _detect_delimiter(lines: list[str], expected: int | None) -> str:
    visible = [line for line in lines if line.strip()]
    best_key = (float("-inf"), -1)
    best = ","
    for delimiter in DELIMITERS:
        counts = [len(_parse_any(line, delimiter)) for line in visible]
        if expected:
            hit = sum(1 for count in counts if count == expected)
            near = sum(1 for count in counts if expected <= count <= expected + 2)
            score = hit * 10 + near * 3 - abs(sum(counts) - expected * len(counts))
        else:
            mode = max(counts.count(count) for count in counts) if counts else 0
            score = mode * 10 + (max(counts) if counts else 0)
        key = (score, sum(line.count(delimiter) for line in visible))
        if key > best_key:
            best_key, best = key, delimiter
    return best


def _columns_value(value: str) -> list[str]:
    best: list[str] = [value.strip()]
    for delimiter in DELIMITERS:
        cells = _parse_any(value, delimiter)
        if len(cells) > len(best):
            best = cells
    return [cell for cell in best if cell.strip()]


def parse_source(lines: list[str]) -> tuple[list[str], list[str], dict[str, object]]:
    """Columns, data lines and options parsed from the copied request and CSV lines."""
    text_lines = [_text(line).rstrip("\r") for line in lines]
    columns: list[str] | None = None
    after = 0
    for idx, line in enumerate(text_lines):
        match = COLUMNS_RE.match(line)
        if match:
            columns = _columns_value(match.group(1))
            after = idx + 1
            break

    marker = None
    for idx in range(after, len(text_lines)):
        if CSV_MARKER_RE.match(text_lines[idx]):
            marker = idx
            break
    if marker is None:
        for idx, line in enumerate(text_lines):
            if CSV_MARKER_RE.match(line):
                marker = idx
                break
    data = text_lines[marker + 1 :] if marker is not None else text_lines[after:]

    options: dict[str, object] = {"delimiter": None, "sort_by": None}
    kept: list[str] = []
    for line in data:
        if (match := SORT_RE.match(line)) is not None:
            value = match.group(1).strip()
            options["sort_by"] = None if value in {"", "-"} else value
            continue
        if (match := DELIM_RE.match(line)) is not None:
            options["delimiter"] = match.group(1).strip()
            continue
        if line.strip().lower() in {"csv:", "csv", "source: csv"}:
            continue
        kept.append(line)
    data = kept

    if columns is None:
        head = next((idx for idx, line in enumerate(data) if line.strip()), None)
        if head is None:
            raise ValueError("FIX: source_lines is empty. Copy every input line exactly as printed.")
        delimiter = _detect_delimiter(data[head : head + 2], None)
        columns = [cell for cell in _split_cells(data[head], delimiter) if cell.strip()]
        data = data[head + 1 :]
    if not columns:
        raise ValueError("FIX: The input has no COLUMNS line, so the header cannot be built.")

    expected = len(columns)
    explicit = options.get("delimiter")
    if isinstance(explicit, str) and explicit:
        lookup = {"tab": "\t", "comma": ",", "semicolon": ";", "pipe": "|"}
        options["delimiter"] = lookup.get(explicit.lower(), explicit[0])
    else:
        options["delimiter"] = _detect_delimiter(data, expected)
    return columns, data, options


def load_card(raw: str) -> tuple[list[str], list[list[str]], dict[str, bool], dict[str, object]]:
    text = raw.strip()
    if "```" in text:
        text = text.replace("```json", "").replace("```JSON", "").replace("```", "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError(
            "FIX: Output must be one raw JSON object with a source_lines list."
        )
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"FIX: Invalid JSON syntax ({exc}). Escape every double quote inside a copied line as \\\"."
        )
    if not isinstance(data, dict):
        raise ValueError("FIX: Top-level JSON value must be one object {...}.")

    flags = dict(DEFAULT_FLAGS)
    raw_flags = data.get("flags")
    if isinstance(raw_flags, dict):
        for key, default in DEFAULT_FLAGS.items():
            value = raw_flags.get(key)
            if isinstance(value, bool):
                flags[key] = value

    if isinstance(data.get("source_lines"), (list, str)):
        raw_lines = data["source_lines"]
        raw_lines = raw_lines.splitlines() if isinstance(raw_lines, str) else raw_lines
        lines = [part for line in raw_lines for part in _text(line).split("\n")]
        if not lines:
            raise ValueError("FIX: source_lines is empty. Copy every input line exactly as printed.")
        columns, data_lines, options = parse_source(lines)
        if flags["snake_case_headers"]:
            columns = [snake_case(column) for column in columns]
        rows = [
            _split_cells(line, str(options["delimiter"]))
            for line in data_lines
            if line.strip()
        ]
        return columns, rows, flags, options

    columns = data.get("columns")
    rows = data.get("rows")
    if (
        not isinstance(columns, list)
        or not columns
        or not all(isinstance(column, str) for column in columns)
    ):
        raise ValueError(
            "FIX: Output must carry source_lines, or columns plus rows copied from the input."
        )
    if not isinstance(rows, list):
        raise ValueError("FIX: rows must be a list of rows, each a list of cell strings.")
    clean_rows: list[list[str]] = []
    for idx, row in enumerate(rows, start=1):
        if not isinstance(row, list) or not all(isinstance(cell, str) for cell in row):
            raise ValueError(f"FIX: Row {idx} must be a list of cell strings.")
        clean_rows.append(list(row))
    if flags["snake_case_headers"]:
        columns = [snake_case(column) for column in columns]
    return columns, clean_rows, flags, {"delimiter": None, "sort_by": None}


def is_blank_cell(cell: str) -> bool:
    return not cell.replace(",", "").replace('"', "").strip()


def _repair_row(cells: list[str], kinds: list[str]) -> list[str]:
    count = len(kinds)
    if len(cells) == count:
        return cells
    if len(cells) < count:
        raise ValueError(
            f"FIX: A data row has {len(cells)} cells but the COLUMNS line names {count}. "
            "Copy that source line again exactly as printed."
        )
    best: tuple[tuple[int, int, tuple[int, ...]], list[str]] | None = None
    for cuts in combinations(range(1, len(cells)), count - 1):
        bounds = (0, *cuts, len(cells))
        groups = [
            (",".join(cells[bounds[i] : bounds[i + 1]]) if kinds[i] == "amount" else ", ".join(cells[bounds[i] : bounds[i + 1]])).strip()
            for i in range(count)
        ]
        valid = sum(_cell_fits(kind, group) for kind, group in zip(kinds, groups))
        merges = sum(bounds[i + 1] - bounds[i] - 1 for i in range(count))
        key = (-valid, merges, bounds)
        if best is None or key < best[0]:
            best = (key, groups)
    if best is None:
        raise ValueError("FIX: A data row could not be split into the requested columns.")
    return best[1]


def _sort_key(kind: str, value: str) -> object:
    if kind == "amount":
        number = _amount_value(value)
        return number if number is not None else Decimal(0)
    if kind == "date":
        parts = _date_parts(value)
        return parts if parts is not None else (9999, 99, 99)
    return value.casefold()


def render(
    columns: list[str],
    rows: list[list[str]],
    flags: dict[str, bool] | None = None,
    options: dict[str, object] | None = None,
) -> str:
    active = dict(DEFAULT_FLAGS)
    if flags:
        active.update(flags)
    options = options or {}
    kinds = [role(column) for column in columns]
    header_key = [column.strip().lower() for column in columns]
    cleaned_rows: list[list[str]] = []
    seen: set[tuple[str, ...]] = set()
    for row in rows:
        if all(is_blank_cell(cell) for cell in row):
            continue
        if [snake_case(cell) for cell in row] == header_key:
            continue
        cells = _repair_row(row, kinds)
        cleaned = [clean_cell(columns[i], cells[i], active) for i in range(len(columns))]
        key = tuple(cleaned)
        if active["dedupe_rows"] and key in seen:
            continue
        seen.add(key)
        cleaned_rows.append(cleaned)

    sort_by = options.get("sort_by")
    if isinstance(sort_by, str) and sort_by:
        parts = sort_by.split()
        name = parts[0]
        reverse = len(parts) > 1 and parts[1].lower().startswith("desc")
        index = next((i for i, column in enumerate(columns) if column.lower() == name.lower()), None)
        if index is None:
            index = next((i for i, column in enumerate(columns) if snake_case(column) == snake_case(name)), None)
        if index is not None:
            cleaned_rows.sort(key=lambda row: _sort_key(kinds[index], row[index]), reverse=reverse)

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(cleaned_rows)
    return buffer.getvalue().rstrip("\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        columns, rows, flags, options = load_card(raw)
        output = render(columns, rows, flags, options)
    except (ValueError, json.JSONDecodeError) as exc:
        message = str(exc) if str(exc).startswith("FIX:") else f"FIX: {exc}"
        print(message)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
