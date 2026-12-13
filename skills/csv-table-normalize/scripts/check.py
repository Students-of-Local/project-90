#!/usr/bin/env python3
"""Deterministic two-layer checker for the csv-table-normalize Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and the candidate output (plain CSV with the
requested header, equal field counts, and per-column value shapes: lowercase email, YYYY-MM-DD
date, two-decimal amount, title-cased name, no blank rows, no fences or prose).
Layer 2 (`grade`):   runs Layer 1, then compares parsed output rows against case["expected"]
cell by cell, in order, with no subset matching.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

COLUMNS_RE = re.compile(r"(?im)^\s*columns?\s*:?\s*(.+?)\s*$")
CSV_MARKER_RE = re.compile(r"(?im)^\s*csv\s*:?\s*$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
AMOUNT_RE = re.compile(r"^-?\d+\.\d{2}$")
EMAIL_RE = re.compile(r"^[a-z0-9._%+\-']+@[a-z0-9.\-]+\.[a-z]{2,}$")
NAME_WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")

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


def _split_row(line: str) -> list[str]:
    rows = list(csv.reader(io.StringIO(line)))
    return [cell.strip() for cell in rows[0]] if rows else []


def _columns_from_input(input_text: str) -> list[str] | None:
    match = COLUMNS_RE.search(input_text)
    if match:
        cols = [c.strip() for c in next(csv.reader(io.StringIO(match.group(1))))]
        cols = [c for c in cols if c]
        if cols:
            return cols
    body = _csv_block(input_text)
    if body:
        first = _split_row(body[0])
        if first and all(first):
            return first
    return None


def _csv_block(input_text: str) -> list[str]:
    lines = input_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    marker = None
    for idx, line in enumerate(lines):
        if CSV_MARKER_RE.match(line):
            marker = idx
            break
    if marker is not None:
        lines = lines[marker + 1 :]
    else:
        col_idx = None
        for idx, line in enumerate(lines):
            if COLUMNS_RE.match(line):
                col_idx = idx
                break
        if col_idx is not None:
            lines = lines[col_idx + 1 :]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def _role(column: str) -> str:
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


def _title_case_ok(cell: str) -> bool:
    if cell != cell.title():
        return False
    for word in NAME_WORD_RE.findall(cell):
        if not word[0].isupper():
            return False
    return True


def _valid_date(cell: str) -> bool:
    if not ISO_DATE_RE.match(cell):
        return False
    try:
        date.fromisoformat(cell)
    except ValueError:
        return False
    return True


def parse_output(output: str) -> tuple[list[list[str]] | None, list[str]]:
    """Parse the candidate into stripped CSV rows, or return FIX lines."""
    raw = output.strip("\ufeff").strip()
    if not raw:
        return None, ["FIX: Output is empty. Output the header row and one row per kept input row."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY plain CSV text."]
    if raw.startswith("{") or raw.startswith("["):
        return None, ["FIX: Output plain CSV text, not JSON."]
    try:
        reader = csv.reader(io.StringIO(raw))
        rows = [[cell.strip() for cell in row] for row in reader]
    except csv.Error:
        return None, ["FIX: Output is not parseable CSV. Quote every cell that contains a comma."]
    return rows, []


def check_runtime(input_text: str, output: str) -> list[str]:
    """Case-blind format contract: header shape, field counts, and per-column value shapes.

    Every diagnostic is generic on purpose: the same bad output must produce the same FIX lines
    whatever case it is run against, so no case value or answer can appear here.
    """
    rows, fixes = parse_output(output)
    if rows is None:
        return fixes

    columns = _columns_from_input(input_text)
    if not columns:
        return ["FIX: The input names no COLUMNS line, so the header cannot be checked."]

    while rows and not any(rows[-1]):
        rows.pop()
    if not rows:
        return ["FIX: Output is empty. Output the header row and the cleaned data rows."]

    header = rows[0]
    if header != columns:
        return [
            "FIX: The first line must be exactly the header row named by the COLUMNS line, "
            "same names and same order."
        ]

    roles = [_role(c) for c in columns]
    data = rows[1:]
    if not data:
        fixes.append("FIX: Output has no data rows. Keep every non-blank input row, in input order.")
        return fixes

    for idx, row in enumerate(data, start=2):
        if not any(row):
            fixes.append(f"FIX: Line {idx} is a blank row. Remove fully blank rows.")
            continue
        if row == header:
            fixes.append(f"FIX: Line {idx} repeats the header row. Remove it.")
            continue
        if len(row) != len(columns):
            fixes.append(
                f"FIX: Line {idx} has a different number of fields than the header. Quote cells that "
                "contain commas so each row has exactly one field per column."
            )
            continue
        for col_idx, (cell, kind) in enumerate(zip(row, roles)):
            if not cell:
                fixes.append(f"FIX: Line {idx} has an empty cell. Every cell must carry its cleaned value.")
            elif kind == "email" and not EMAIL_RE.match(cell):
                fixes.append(
                    f"FIX: Line {idx} email cell must be one lowercase email address, with no spaces."
                )
            elif kind == "date" and not _valid_date(cell):
                fixes.append(f"FIX: Line {idx} date cell must be a real date written as YYYY-MM-DD.")
            elif kind == "amount" and not AMOUNT_RE.match(cell):
                fixes.append(
                    f"FIX: Line {idx} amount cell must be a plain decimal with exactly two decimal "
                    "places, like 1234.50 or -45.00, with no currency symbol or thousands comma."
                )
            elif kind == "name" and not _title_case_ok(cell):
                fixes.append(f"FIX: Line {idx} name cell must be title-cased, like Alice Smith.")
    return fixes


def _expected_rows(expected: Any) -> list[list[str]]:
    rows, _ = parse_output(str(expected))
    return rows or []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    got_rows, _ = parse_output(output)
    exp_rows = _expected_rows(case["expected"])
    if got_rows is None or not exp_rows:
        return ["FAIL: Output or expected value is not parseable CSV."]

    while got_rows and not any(got_rows[-1]):
        got_rows.pop()
    if exp_rows and not any(exp_rows[-1]):
        exp_rows.pop()

    if got_rows[0] != exp_rows[0]:
        return [f"FAIL: header {got_rows[0]!r} expected {exp_rows[0]!r}"]

    got_data, exp_data = got_rows[1:], exp_rows[1:]
    diffs: list[str] = []
    if len(got_data) != len(exp_data):
        diffs.append(
            f"FAIL: output has {len(got_data)} data rows, expected {len(exp_data)}."
        )
    for idx in range(min(len(got_data), len(exp_data))):
        got, exp = got_data[idx], exp_data[idx]
        if len(got) != len(exp):
            diffs.append(
                f"FAIL: row {idx + 1} has {len(got)} cells, expected {len(exp)}."
            )
            continue
        for col_idx, (g_cell, e_cell) in enumerate(zip(got, exp)):
            if g_cell != e_cell:
                diffs.append(
                    f"FAIL: row {idx + 1} column {exp_rows[0][col_idx]!r}: got {g_cell!r}, expected {e_cell!r}."
                )
    return diffs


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
