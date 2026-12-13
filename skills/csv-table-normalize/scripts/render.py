#!/usr/bin/env python3
"""Render a csv-table-normalize JSON transcription card into canonical CSV.

Reads one JSON object {"columns": [...], "rows": [[...], ...]} on --input and prints the cleaned
CSV.  All value formatting (email case, ISO dates, two-decimal amounts, title-case names) is done
here, deterministically, so the student model only has to transcribe cells faithfully.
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
CURRENCY_RE = re.compile(r"(?i)\b(?:usd|eur|gbp|cad|aud|jpy|chf)\b|[$€£¥]")
ISO_RE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
US_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
MONTH_FIRST_RE = re.compile(r"^([A-Za-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})$")
DAY_FIRST_RE = re.compile(r"^(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\.?,?\s+(\d{4})$")


def role(column: str) -> str:
    key = column.strip().lower()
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


def clean_date(cell: str) -> str:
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
                    return text
                d, month_name, y = match.groups()
                m = MONTHS.get(month_name.lower(), 0)
                d, y = int(d), int(y)
    try:
        return date(y, m, d).isoformat()
    except ValueError:
        return text


def clean_amount(cell: str) -> str:
    text = unquote(cell)
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    text = CURRENCY_RE.sub("", text)
    text = text.replace(",", "").replace(" ", "")
    if text.startswith("+"):
        text = text[1:]
    try:
        value = Decimal(text)
    except InvalidOperation:
        return unquote(cell)
    if negative and value > 0:
        value = -value
    return f"{value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"


def clean_cell(column: str, cell: str) -> str:
    kind = role(column)
    if kind == "email":
        return unquote(cell).lower()
    if kind == "date":
        return clean_date(cell)
    if kind == "amount":
        return clean_amount(cell)
    if kind == "name":
        return " ".join(unquote(cell).split()).title()
    return unquote(cell)


def load_card(raw: str) -> tuple[list[str], list[list[str]]]:
    text = raw.strip()
    if "```" in text:
        text = text.replace("```json", "").replace("```", "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError(
            "FIX: Output must be one raw JSON object with keys columns and rows."
        )
    data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError(
            "FIX: Top-level JSON value must be an object with keys columns and rows."
        )
    columns = data.get("columns")
    rows = data.get("rows")
    if (
        not isinstance(columns, list)
        or not columns
        or not all(isinstance(c, str) for c in columns)
    ):
        raise ValueError(
            "FIX: `columns` must be a non-empty list of the column names from COLUMNS."
        )
    if not isinstance(rows, list):
        raise ValueError(
            "FIX: `rows` must be a list of rows, each a list of cell strings."
        )
    clean_rows: list[list[str]] = []
    for idx, row in enumerate(rows, start=1):
        if not isinstance(row, list) or not all(isinstance(c, str) for c in row):
            raise ValueError(f"FIX: Row {idx} must be a list of cell strings.")
        cells = list(row)
        if len(cells) > len(columns):
            cells = cells[: len(columns) - 1] + [",".join(cells[len(columns) - 1 :])]
        elif len(cells) < len(columns):
            cells = cells + [""] * (len(columns) - len(cells))
        clean_rows.append(cells)
    return [c.strip() for c in columns], clean_rows


def is_blank_cell(cell: str) -> bool:
    return not cell.replace(",", "").replace('"', "").strip()


def render(columns: list[str], rows: list[list[str]]) -> str:
    header_key = [c.lower() for c in columns]
    out_rows = [columns]
    for row in rows:
        if all(is_blank_cell(cell) for cell in row):
            continue
        if [cell.strip().lower() for cell in row] == header_key:
            continue
        out_rows.append([clean_cell(columns[i], row[i]) for i in range(len(columns))])
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows(out_rows)
    return buffer.getvalue().rstrip("\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        columns, rows = load_card(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        message = str(exc) if str(exc).startswith("FIX:") else f"FIX: {exc}"
        print(message)
        return 1
    print(render(columns, rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
