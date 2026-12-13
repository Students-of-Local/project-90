#!/usr/bin/env python3
"""Two-layer checker for the spreadsheet-formula-build P90 skill.

Layer 1 (`runtime`) inspects the case input and the rendered workbook only:
structure, A1 references, row/column coverage, formula syntax, and that every data
cell still matches the table in the input (zero ground-truth access).

Layer 2 (`grade`) adds the hidden assertions: exact sheet name, exact headers,
exact Excel formula strings, exact evaluated values (1e-6), and number formats.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

FUNCTIONS = {
    "SUM",
    "AVERAGE",
    "MIN",
    "MAX",
    "COUNT",
    "COUNTA",
    "IF",
    "SUMIF",
    "COUNTIF",
    "SUMPRODUCT",
    "ROUND",
    "ABS",
    "AND",
    "OR",
}
REQUIRED_KEYS = ("sheet_name", "columns", "rows", "summary_rows", "number_formats")
TOKEN_RE = re.compile(
    r"(?P<num>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)"
    r'|(?P<text>"(?:[^"]|"")*")'
    r"|(?P<range>\$?[A-Za-z]{1,3}\$?\d+:\$?[A-Za-z]{1,3}\$?\d+)"
    r"|(?P<ref>\$?[A-Za-z]{1,3}\$?\d+)"
    r"|(?P<name>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<op><=|>=|<>|[=<>+\-*/^&%(),])"
    r"|(?P<space>\s+)"
)
REF_RE = re.compile(r"^\$?([A-Za-z]{1,3})\$?(\d+)$")
TOLERANCE = Decimal("0.000001")


def column_letters(index: int) -> str:
    letters = ""
    n = index
    while n > 0:
        n, remainder = divmod(n - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def column_number(letters: str) -> int:
    number = 0
    for ch in letters.upper():
        number = number * 26 + (ord(ch) - 64)
    return number


def cell_ref(col_index: int, row: int) -> str:
    return f"{column_letters(col_index)}{row}"


def split_ref(ref: str) -> tuple[int, int] | None:
    match = REF_RE.fullmatch(ref.strip())
    if not match:
        return None
    return column_number(match.group(1)), int(match.group(2))


# --------------------------------------------------------------------------- input parsing


def parse_case_input(text: str) -> dict[str, Any]:
    sheet = ""
    columns: list[str] = []
    rows: list[list[str]] = []
    in_data = False
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if stripped.upper().startswith("SHEET:"):
            sheet = stripped.split(":", 1)[1].strip()
            in_data = False
        elif stripped.upper().startswith("COLUMNS:"):
            body = stripped.split(":", 1)[1]
            columns = [part.strip() for part in body.split(",") if part.strip()]
            in_data = False
        elif stripped.upper().startswith("DATA:"):
            in_data = True
        elif stripped.upper().startswith("ASK:"):
            in_data = False
        elif in_data and stripped:
            cells = [part.strip() for part in re.split(r"[|\t]", stripped)]
            rows.append(cells)
    return {"sheet": sheet, "columns": columns, "rows": rows}


def parse_cell(raw: object) -> object:
    if raw is None:
        return ""
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, int):
        return Decimal(raw)
    if isinstance(raw, float):
        return Decimal(str(raw))
    text = str(raw).strip()
    if text == "":
        return ""
    body = text
    negative = False
    if body.startswith("(") and body.endswith(")"):
        negative = True
        body = body[1:-1].strip()
    percent = body.endswith("%")
    if percent:
        body = body[:-1].strip()
    for token in ("$", "€", "£", "¥", "USD", "EUR", "GBP", ","):
        body = body.replace(token, "")
    body = body.strip()
    if body in ("", "-", "n/a", "N/A"):
        return ""
    try:
        value = Decimal(body)
    except InvalidOperation:
        return text
    if percent:
        value = value / Decimal(100)
    if negative:
        value = -value
    return value


# --------------------------------------------------------------------------- workbook parsing


def parse_workbook(output: str) -> tuple[dict | None, list[str]]:
    text = output.strip()
    if not text:
        return None, ["P90_EMPTY"]
    if "```" in text:
        return None, ["P90_FENCE"]
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, ["P90_JSON"]
    if not isinstance(data, dict):
        return None, ["P90_OBJECT"]
    missing = [key for key in REQUIRED_KEYS if key not in data]
    if missing:
        # The graded projection records the same answer as a ref -> cell map. It is normalized
        # into rows/summary_rows before validation, so the checks below stay identical.
        if isinstance(data.get("cells"), dict) and all(
            key in data for key in ("sheet_name", "columns")
        ):
            return data, []
        return None, [f"P90_KEYS {','.join(missing)}"]
    return data, []


def _normalize_projection(workbook: dict, input_text: str) -> dict:
    """Expand a `cells` ref -> cell projection into the rows/summary_rows workbook body."""
    if "rows" in workbook or "summary_rows" in workbook:
        return workbook
    cells = workbook.get("cells")
    if not isinstance(cells, dict):
        return workbook
    data_count = len(parse_case_input(input_text)["rows"])
    last_data_row = data_count + 1
    columns = workbook.get("columns")
    width = len(columns) if isinstance(columns, list) else 0
    by_row: dict[int, dict[str, dict]] = {}
    unplaced: list[dict] = []
    for ref, cell in cells.items():
        parsed = split_ref(ref) if isinstance(ref, str) else None
        if parsed is None or not isinstance(cell, dict):
            unplaced.append(
                {"ref": ref, **cell}
                if isinstance(cell, dict)
                else {"ref": ref, "value": cell}
            )
            continue
        column, row = parsed
        by_row.setdefault(row, {})[column_letters(column)] = {"ref": ref, **cell}
    rows = []
    for row in range(2, 2 + data_count):
        given = by_row.get(row, {})
        rows.append(
            {
                "row": row,
                "cells": [
                    given.get(column_letters(index))
                    or {"ref": f"{column_letters(index)}{row}", "value": ""}
                    for index in range(1, width + 1)
                ],
            }
        )
    summary_rows = [
        {"row": row, "cells": [given[key] for key in sorted(given, key=column_number)]}
        for row in sorted(row for row in by_row if row > last_data_row)
        for given in (by_row[row],)
    ]
    if unplaced:
        summary_rows.append(
            {"row": last_data_row + len(summary_rows) + 1, "cells": unplaced}
        )
    normalized = dict(workbook)
    normalized.pop("cells", None)
    normalized["rows"] = rows
    normalized["summary_rows"] = summary_rows
    normalized.setdefault("number_formats", {})
    return normalized


def _check_formula(
    formula: object, last_row: int, last_col: int, ref: str
) -> list[str]:
    if not isinstance(formula, str) or not formula.startswith("="):
        return [f"P90_FORMULA_START {ref}"]
    body = formula[1:]
    depth = 0
    in_text = False
    pos = 0
    while pos < len(body):
        match = TOKEN_RE.match(body, pos)
        if not match:
            return [
                f"P90_FORMULA_CHAR {ref}"
            ]
        pos = match.end()
        kind = match.lastgroup or ""
        text = match.group(0)
        if kind == "space":
            continue
        if kind == "text":
            continue
        if kind == "num":
            continue
        if kind == "name":
            following = body[match.end() :].lstrip()
            if not following.startswith("("):
                return [f"P90_FORMULA_NAME {ref} {text}"]
            if text.upper() not in FUNCTIONS:
                return [f"P90_FORMULA_FUNC {ref} {text.upper()}"]
        elif kind == "ref":
            parsed = split_ref(text)
            if parsed is None:
                return [f"P90_FORMULA_REF {ref} {text}"]
            col, row = parsed
            if row < 1 or row > last_row or col < 1 or col > last_col:
                return [f"P90_FORMULA_OUTSIDE {ref} {text}"]
        elif kind == "range":
            first, second = text.split(":", 1)
            left = split_ref(first)
            right = split_ref(second)
            if left is None or right is None:
                return [f"P90_FORMULA_RANGE {ref} {text}"]
            for col, row in (left, right):
                if row < 1 or row > last_row or col < 1 or col > last_col:
                    return [f"P90_FORMULA_RANGE_OUTSIDE {ref} {text}"]
        elif kind == "op":
            if text == "(":
                depth += 1
            elif text == ")":
                depth -= 1
                if depth < 0:
                    return [f"P90_FORMULA_PAREN {ref}"]
            elif text == '"':
                in_text = not in_text
    if depth != 0:
        return [f"P90_FORMULA_PAREN {ref}"]
    if in_text:
        return [f"P90_FORMULA_QUOTE {ref}"]
    return []


def _flatten_cells(workbook: dict) -> tuple[dict[str, dict], list[str]]:
    cells: dict[str, dict] = {}
    fixes: list[str] = []
    for section in ("rows", "summary_rows"):
        rows = workbook.get(section)
        if not isinstance(rows, list):
            fixes.append(f"P90_LIST {section}")
            continue
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("cells"), list):
                fixes.append(
                    f"P90_ROW_LIST {section}"
                )
                continue
            for cell in row["cells"]:
                if not isinstance(cell, dict):
                    fixes.append(
                        f"P90_CELL_OBJECT {section}"
                    )
                    continue
                ref = cell.get("ref")
                if not isinstance(ref, str):
                    fixes.append(
                        f"P90_CELL_REF {section}"
                    )
                    continue
                if ref in cells:
                    fixes.append(f"P90_CELL_DUP {ref}")
                    continue
                cells[ref] = cell
    return cells, fixes


def check_runtime(input_text: str, output: str) -> list[str]:
    case = parse_case_input(input_text)
    workbook, fixes = parse_workbook(output)
    if workbook is None:
        return fixes
    workbook = _normalize_projection(workbook, input_text)

    sheet_name = workbook.get("sheet_name")
    if not isinstance(sheet_name, str) or not sheet_name.strip():
        fixes.append("P90_SHEET")

    columns = workbook.get("columns")
    if not isinstance(columns, list) or not columns:
        fixes.append("P90_COLUMNS_EMPTY")
        return fixes
    for column in columns:
        if not isinstance(column, str) or not column.strip():
            fixes.append("P90_COLUMNS_TEXT")
            return fixes
    if len({column.casefold() for column in columns}) != len(columns):
        fixes.append("P90_COLUMNS_DUP")
    width = len(columns)

    rows = workbook.get("rows")
    if not isinstance(rows, list) or not rows:
        fixes.append("P90_ROWS_EMPTY")
        return fixes
    expected_row = 2
    for row in rows:
        if not isinstance(row, dict):
            fixes.append(
                "P90_ROW_OBJECT"
            )
            continue
        if row.get("row") != expected_row:
            fixes.append(
                "P90_ROW_NUMBER"
            )
            return fixes
        expected_row += 1
    last_row = len(rows) + 1

    summary_rows = workbook.get("summary_rows")
    if not isinstance(summary_rows, list):
        fixes.append(
            "P90_TOTALS_TYPE"
        )
        return fixes
    if summary_rows:
        first_summary = last_row + 1
        for offset, row in enumerate(summary_rows):
            if not isinstance(row, dict):
                fixes.append("P90_TOTAL_OBJECT")
                return fixes
            if row.get("row") != first_summary + offset:
                fixes.append(
                    "P90_TOTAL_ORDER"
                )
                return fixes
        last_row += len(summary_rows)

    cells, cell_fixes = _flatten_cells(workbook)
    fixes.extend(cell_fixes)

    for ref, cell in cells.items():
        parsed = split_ref(ref)
        if parsed is None:
            fixes.append(f"P90_REF {ref}")
            continue
        col, row = parsed
        if col < 1 or col > width:
            fixes.append(
                f"P90_COL_EDGE {ref}"
            )
            continue
        if row < 2 or row > last_row:
            fixes.append(f"P90_ROW_EDGE {ref}")
            continue
        if "formula" in cell:
            fixes.extend(_check_formula(cell["formula"], last_row, width, ref))
        if "value" not in cell:
            fixes.append(f"P90_RESULT {ref}")
        elif isinstance(cell["value"], bool):
            fixes.append(
                f"P90_RESULT_BOOL {ref}"
            )
        elif cell["value"] is None:
            fixes.append(f"P90_RESULT_NULL {ref}")
        elif isinstance(cell["value"], float) and cell["value"] != cell["value"]:
            fixes.append(f"P90_RESULT_FINITE {ref}")
        if "formula" in cell and "value" not in cell:
            fixes.append(
                f"P90_RESULT_MISSING {ref}"
            )

    # Data rows must cover every column exactly once.
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        row_number = index + 2
        seen = set()
        for cell in row.get("cells", []):
            if not isinstance(cell, dict):
                continue
            parsed = split_ref(str(cell.get("ref", "")))
            if parsed is None:
                continue
            col, cell_row = parsed
            if cell_row != row_number:
                fixes.append(
                    f"P90_ROW_MEMBER {cell.get('ref')}"
                )
            seen.add(col)
        missing = [
            column_letters(col) for col in range(1, width + 1) if col not in seen
        ]
        if missing:
            fixes.append(
                f"P90_ROW_SLOTS {','.join(missing)}"
            )

    for row in summary_rows:
        if not isinstance(row, dict):
            continue
        row_number = row.get("row")
        refs = [
            cell.get("ref") for cell in row.get("cells", []) if isinstance(cell, dict)
        ]
        first = f"A{row_number}"
        if first not in refs:
            fixes.append(
                f"P90_TOTAL_LABEL {first}"
            )
        if not refs:
            fixes.append(f"P90_TOTAL_EMPTY {first}")

    formats = workbook.get("number_formats")
    if not isinstance(formats, dict):
        fixes.append(
            "P90_FORMATS_TYPE"
        )
    else:
        for key, value in formats.items():
            if not isinstance(key, str) or not isinstance(value, str):
                fixes.append(
                    "P90_FORMATS_TEXT"
                )

    data_columns = case["columns"]
    if data_columns:
        if columns[: len(data_columns)] != data_columns:
            fixes.append(
                "P90_COLUMN_ORDER"
            )
        else:
            for index, source_row in enumerate(case["rows"]):
                if index >= len(rows):
                    fixes.append(
                        "P90_ROW_MISSING"
                    )
                    break
                for col_index in range(len(data_columns)):
                    ref = cell_ref(col_index + 1, index + 2)
                    cell = cells.get(ref)
                    if cell is None:
                        continue
                    if "formula" in cell:
                        fixes.append(
                            f"P90_INPUT_FORMULA {ref}"
                        )
                        continue
                    want = parse_cell(
                        source_row[col_index] if col_index < len(source_row) else ""
                    )
                    got = parse_cell(cell.get("value"))
                    if isinstance(want, Decimal) and isinstance(got, Decimal):
                        if abs(want - got) > TOLERANCE:
                            fixes.append(
                                f"P90_INPUT_VALUE {ref}"
                            )
                    elif display(want) != display(got):
                        fixes.append(
                            f"P90_INPUT_TEXT {ref}"
                        )
            if len(rows) > len(case["rows"]):
                fixes.append(
                    "P90_ROW_EXTRA"
                )
        if (
            sheet_name is not None
            and isinstance(sheet_name, str)
            and sheet_name.strip() != case["sheet"]
        ):
            fixes.append(
                "P90_SHEET"
            )

    return fixes


def display(value: object) -> str:
    if isinstance(value, Decimal):
        text = format(value.normalize(), "f")
        return text
    return str(value)


# --------------------------------------------------------------------------- grading


def _norm_formula(text: object) -> str:
    formula = str(text or "").strip()
    out: list[str] = []
    in_text = False
    for ch in formula:
        if ch == '"':
            in_text = not in_text
            out.append(ch)
        elif in_text:
            out.append(ch)
        elif ch.isspace():
            continue
        else:
            out.append(ch.upper())
    return "".join(out)


def _numbers_equal(want: object, got: object) -> bool:
    if isinstance(want, bool) or isinstance(got, bool):
        return want is got
    if isinstance(want, (int, float)) and not isinstance(want, bool):
        if not isinstance(got, (int, float)) or isinstance(got, bool):
            return False
        try:
            return abs(Decimal(str(want)) - Decimal(str(got))) <= TOLERANCE
        except InvalidOperation:
            return False
    return False


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    workbook, _ = parse_workbook(output)
    if workbook is None:
        return errors
    workbook = _normalize_projection(workbook, str(case["input"]))
    expected = case["expected"]

    if workbook.get("sheet_name") != expected["sheet_name"]:
        errors.append(
            f"FAIL: sheet_name {workbook.get('sheet_name')!r} expected {expected['sheet_name']!r}"
        )
    if list(workbook.get("columns") or []) != list(expected["columns"]):
        errors.append(
            f"FAIL: columns {workbook.get('columns')} expected {expected['columns']}"
        )

    cells, _ = _flatten_cells(workbook)
    wanted: dict[str, dict] = expected["cells"]
    for ref in wanted:
        if ref not in cells:
            errors.append(f"FAIL: cell {ref} is missing")
    for ref in cells:
        if ref not in wanted:
            errors.append(f"FAIL: cell {ref} should not be in the workbook")

    for ref, want in wanted.items():
        got = cells.get(ref)
        if got is None:
            continue
        if "formula" in want:
            if _norm_formula(got.get("formula")) != _norm_formula(want["formula"]):
                errors.append(
                    f"FAIL: cell {ref} formula {got.get('formula')!r} expected {want['formula']!r}"
                )
        if "value" in want:
            want_value = want["value"]
            got_value = got.get("value")
            if isinstance(want_value, bool):
                if got_value is not want_value:
                    errors.append(
                        f"FAIL: cell {ref} value {got_value!r} expected {want_value!r}"
                    )
            elif isinstance(want_value, str):
                if not isinstance(got_value, str) or got_value != want_value:
                    errors.append(
                        f"FAIL: cell {ref} value {got_value!r} expected {want_value!r}"
                    )
            else:
                if isinstance(got_value, str):
                    try:
                        got_value = float(got_value)
                    except ValueError:
                        pass
                if not _numbers_equal(want_value, got_value):
                    errors.append(
                        f"FAIL: cell {ref} value {got_value!r} expected {want_value!r}"
                    )

    want_formats = expected.get("number_formats", {})
    got_formats = workbook.get("number_formats")
    if not isinstance(got_formats, dict):
        got_formats = {}
    for header, want in want_formats.items():
        if got_formats.get(header) != want:
            errors.append(
                f"FAIL: number format for {header!r} is {got_formats.get(header)!r} expected {want!r}"
            )
    for header in got_formats:
        if header not in want_formats:
            errors.append(f"FAIL: unexpected number format for {header!r}")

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
