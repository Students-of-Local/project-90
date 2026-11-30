#!/usr/bin/env python3
"""Deterministic two-layer checker for the table-convert Project 90 skill.

Layer 1 (`runtime`): inspects ONLY case["input"] and candidate output to verify
format selection, strict column alignment, value preservation / grounding,
zero placeholders, and explicit sort ordering.
Layer 2 (`grade`): runs Layer 1 + exact verification against case["expected"].
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

PREAMBLE_RE = re.compile(
    r"^(?:here\s+is\b|here's\b|sure(?:[,!:]|\s|$)|certainly(?:[,!:]|\s|$)|below\s+is\b|table:|output:|result:)",
    re.I,
)
PLACEHOLDER_TOKENS = {"todo", "tbd", "placeholder", "<value>", "[value]", "xxx"}

FORMAT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("markdown", re.compile(r"\b(?:format|output\s+format)\s*:\s*(?:markdown|md|gfm)\b", re.I)),
    ("csv", re.compile(r"\b(?:format|output\s+format)\s*:\s*csv\b", re.I)),
    ("json", re.compile(r"\b(?:format|output\s+format)\s*:\s*json\b", re.I)),
    ("markdown", re.compile(r"\b(?:convert|format|render|output|turn|export)\b[^\n]{0,40}\b(?:to|as|into)\s+(?:a\s+|an\s+)?(?:aligned\s+)?(?:markdown|gfm)(?:\s+pipe)?(?:\s+table)?\b", re.I)),
    ("csv", re.compile(r"\b(?:convert|format|render|output|turn|export)\b[^\n]{0,40}\b(?:to|as|into)\s+(?:a\s+|an\s+)?(?:rfc[- ]?4180\s+)?csv(?:\s+table)?\b", re.I)),
    ("json", re.compile(r"\b(?:convert|format|render|output|turn|export)\b[^\n]{0,40}\b(?:to|as|into)\s+(?:a\s+|an\s+)?json(?:\s+table|\s+array)?\b", re.I)),
)

SORT_DIRECTIVE_RE = re.compile(
    r"\bsort(?:ed)?\s+by\s+([A-Za-z0-9][A-Za-z0-9 _-]{0,40}?)\s+(asc(?:ending)?|desc(?:ending)?)\b",
    re.I,
)
MD_SEP_CELL_RE = re.compile(r"^-{3,}$")
UNESCAPED_PIPE_RE = re.compile(r"(?<!\\)\|")
NUMERIC_RE = re.compile(r"^[+-]?[$€£]?\s*\d[\d,]*(?:\.\d+)?%?$|^[$€£]\s*[+-]?\d[\d,]*(?:\.\d+)?%?$|^[+-]?\.\d+%?$")
LEADING_ZERO_CODE_RE = re.compile(r"^0\d+$")


def _normalize_for_grounding(text: str) -> str:
    s = unicodedata.normalize("NFC", text)
    s = s.replace("\\|", "|")
    s = s.replace("\u00a0", " ").replace("\t", " ").replace("\r", " ").replace("\n", " ")
    for marker in ("**", "__", "`", '"', "\u201c", "\u201d"):
        s = s.replace(marker, "")
    s = re.sub(r"(?<!\w)['\u2018\u2019]|['\u2018\u2019](?!\w)", "", s)
    return re.sub(r" {2,}", " ", s).strip().casefold()


def _detect_requested_format(input_text: str) -> str | None:
    hits: set[str] = set()
    for fmt, pat in FORMAT_PATTERNS:
        if pat.search(input_text):
            hits.add(fmt)
    if len(hits) == 1:
        return next(iter(hits))
    return None


def _detect_output_format(raw: str) -> str:
    if raw.startswith("["):
        return "json"
    lines = [ln for ln in raw.splitlines() if ln.strip()]
    if lines and all(ln.strip().startswith("|") and ln.strip().endswith("|") for ln in lines):
        return "markdown"
    return "csv"


def _parse_numeric(cell: str) -> Decimal | None:
    s = cell.strip()
    if not s or not NUMERIC_RE.match(s):
        return None
    cleaned = s.replace(",", "").replace("$", "").replace("€", "").replace("£", "").replace("%", "").replace(" ", "")
    if LEADING_ZERO_CODE_RE.match(cleaned.lstrip("+-")):
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _parse_markdown_table(raw: str) -> tuple[list[str] | None, list[list[str]] | None, list[str]]:
    fixes: list[str] = []
    lines = raw.splitlines()
    if any(not ln.strip() for ln in lines):
        return None, None, ["FIX: Remove blank lines inside the Markdown table."]
    if len(lines) < 3:
        return None, None, ["FIX: Markdown table must have header row, separator row, and at least 1 data row."]

    parsed_rows: list[list[str]] = []
    raw_cells_rows: list[list[str]] = []
    expected_cols: int | None = None

    for idx, line in enumerate(lines, start=1):
        if not (line.startswith("|") and line.endswith("|")):
            return None, None, [f"FIX: Markdown line {idx} must start and end with `|`. Got: {line!r}"]
        raw_cells = UNESCAPED_PIPE_RE.split(line[1:-1])
        if expected_cols is None:
            expected_cols = len(raw_cells)
            if expected_cols < 2:
                return None, None, ["FIX: Markdown table must have at least 2 columns."]
        elif len(raw_cells) != expected_cols:
            return None, None, [
                f"FIX: Markdown line {idx} has {len(raw_cells)} columns, expected {expected_cols}."
            ]
        raw_cells_rows.append(raw_cells)
        parsed_rows.append([cell.strip().replace("\\|", "|") for cell in raw_cells])

    assert expected_cols is not None
    sep_row = parsed_rows[1]
    for j, sep_cell in enumerate(sep_row, start=1):
        if not MD_SEP_CELL_RE.match(sep_cell):
            return None, None, [
                f"FIX: Markdown separator column {j} must contain at least 3 dashes (`---`), got {sep_cell!r}."
            ]

    header_esc = [c.replace("|", "\\|") for c in parsed_rows[0]]
    data_esc = [[c.replace("|", "\\|") for c in row] for row in parsed_rows[2:]]
    target_widths = [
        max(3, len(header_esc[j]), *(len(r[j]) for r in data_esc))
        for j in range(expected_cols)
    ]

    for row_idx, raw_cells in enumerate(raw_cells_rows, start=1):
        for j in range(expected_cols):
            cell_raw = raw_cells[j]
            w = target_widths[j]
            if len(cell_raw) != w + 2 or not (cell_raw.startswith(" ") and cell_raw.endswith(" ")):
                fixes.append(
                    f"FIX: Markdown column {j + 1} is misaligned on line {row_idx} "
                    f"(expected padded width {w + 2}, got {len(cell_raw)})."
                )
                break
            expected_inner = ("-" * w) if row_idx == 2 else (
                header_esc[j].ljust(w) if row_idx == 1 else data_esc[row_idx - 3][j].ljust(w)
            )
            if cell_raw[1:-1] != expected_inner:
                fixes.append(
                    f"FIX: Markdown column {j + 1} on line {row_idx} must be left-aligned to width {w}."
                )
                break

    if fixes:
        return None, None, fixes
    return parsed_rows[0], parsed_rows[2:], []


def _parse_csv_table(raw: str) -> tuple[list[str] | None, list[list[str]] | None, list[str]]:
    lines = raw.splitlines()
    if any(not ln.strip() for ln in lines):
        return None, None, ["FIX: Remove blank lines from the CSV output."]
    if lines and (lines[0].strip().startswith("+--") or lines[0].strip().startswith("|")):
        return None, None, ["FIX: Output contains ASCII/Markdown borders instead of RFC-4180 CSV."]
    try:
        rows = list(csv.reader(io.StringIO(raw)))
    except csv.Error as exc:
        return None, None, [f"FIX: Invalid CSV syntax ({exc})."]
    if len(rows) < 2:
        return None, None, ["FIX: CSV output must have a header row and at least 1 data row."]
    headers = rows[0]
    if len(headers) < 2:
        return None, None, ["FIX: CSV table must have at least 2 columns."]
    fixes: list[str] = []
    for idx, row in enumerate(rows, start=1):
        if len(row) != len(headers):
            fixes.append(f"FIX: CSV row {idx} has {len(row)} columns, expected {len(headers)}.")
            break
        for c_idx, cell in enumerate(row, start=1):
            if cell != cell.strip():
                fixes.append(f"FIX: CSV row {idx} col {c_idx} has unstripped whitespace ({cell!r}).")
                break
            if (len(cell) >= 4 and cell.startswith("**") and cell.endswith("**")) or (
                len(cell) >= 4 and cell.startswith("__") and cell.endswith("__")
            ):
                fixes.append(f"FIX: CSV row {idx} col {c_idx} contains markdown formatting wrappers ({cell!r}).")
                break
    if fixes:
        return None, None, fixes
    return headers, rows[1:], []


def _parse_json_table(raw: str) -> tuple[list[str] | None, list[list[str]] | None, list[str]]:
    if not (raw.startswith("[") and raw.endswith("]")):
        return None, None, ["FIX: JSON table must start with `[` and end with `]` with zero surrounding prose."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, None, [f"FIX: Invalid JSON syntax ({exc})."]
    if not isinstance(data, list) or len(data) == 0:
        return None, None, ["FIX: JSON table must be a non-empty array of row objects."]
    if not all(isinstance(item, dict) for item in data):
        return None, None, ["FIX: Every element in the JSON table array must be an object `{...}`."]

    headers = list(data[0].keys())
    if len(headers) < 2:
        return None, None, ["FIX: JSON table rows must have at least 2 keys."]

    rows: list[list[str]] = []
    for idx, item in enumerate(data, start=1):
        keys = list(item.keys())
        if keys != headers:
            return None, None, [f"FIX: JSON row {idx} keys {keys} do not match header keys {headers}."]
        row: list[str] = []
        for k in headers:
            val = item[k]
            if not isinstance(val, str):
                return None, None, [f"FIX: JSON row {idx} key {k!r} must be a string, got {type(val).__name__}."]
            if val != val.strip():
                return None, None, [f"FIX: JSON row {idx} key {k!r} has unstripped whitespace ({val!r})."]
            row.append(val)
        rows.append(row)

    return headers, rows, []


def check_runtime(input_text: str, output: str) -> list[str]:
    raw = output.strip()
    if not raw:
        return ["FIX: Output is empty. Output the converted table only."]
    if "```" in raw:
        return ["FIX: Remove markdown code fences (```). Output ONLY the table itself."]

    first_line = raw.splitlines()[0].strip()
    if PREAMBLE_RE.match(first_line):
        return ["FIX: Remove conversational preamble. Start immediately with the table."]

    out_fmt = _detect_output_format(raw)
    req_fmt = _detect_requested_format(input_text)
    if req_fmt is not None and out_fmt != req_fmt:
        return [f"FIX: Input requests {req_fmt} format, not {out_fmt}. Output strictly {req_fmt}."]

    if out_fmt == "markdown":
        headers, rows, parse_fixes = _parse_markdown_table(raw)
    elif out_fmt == "json":
        headers, rows, parse_fixes = _parse_json_table(raw)
    else:
        headers, rows, parse_fixes = _parse_csv_table(raw)

    if parse_fixes or headers is None or rows is None:
        return parse_fixes

    fixes: list[str] = []
    if any(not h.strip() for h in headers):
        fixes.append("FIX: All column headers must be non-empty.")
    seen_h: set[str] = set()
    for h in headers:
        hcf = h.strip().casefold()
        if hcf in seen_h:
            fixes.append(f"FIX: Duplicate column header {h!r}.")
        seen_h.add(hcf)

    norm_source = _normalize_for_grounding(input_text)
    for h in headers:
        nh = _normalize_for_grounding(h)
        if not nh or nh not in norm_source:
            fixes.append(f"FIX: Column header {h!r} is not grounded in the input text.")

    for r_idx, row in enumerate(rows, start=1):
        for c_idx, cell in enumerate(row, start=1):
            if not cell:
                continue
            nc = _normalize_for_grounding(cell)
            if nc in PLACEHOLDER_TOKENS and nc not in norm_source:
                fixes.append(f"FIX: Row {r_idx} col {c_idx} contains ungrounded placeholder {cell!r}.")
            elif nc not in norm_source:
                fixes.append(
                    f"FIX: Row {r_idx} col {c_idx} value {cell!r} does not preserve an input value."
                )

    m_sort = SORT_DIRECTIVE_RE.search(input_text)
    if m_sort and not fixes:
        req_col = m_sort.group(1).strip().casefold()
        desc = m_sort.group(2).lower().startswith("desc")
        col_map = {h.strip().casefold(): idx for idx, h in enumerate(headers)}
        if req_col in col_map:
            s_idx = col_map[req_col]
            col_vals = [r[s_idx] for r in rows]
            non_empty = [v for v in col_vals if v != ""]
            empty_tail = col_vals[len(non_empty) :]
            if any(v != "" for v in empty_tail):
                fixes.append(f"FIX: Empty cells in sorted column {headers[s_idx]!r} must appear at the bottom.")
            else:
                parsed_nums = [_parse_numeric(v) for v in non_empty]
                if non_empty and all(p is not None for p in parsed_nums):
                    expected_nums = sorted(parsed_nums, reverse=desc)  # type: ignore[type-var]
                    if parsed_nums != expected_nums:
                        direction = "descending" if desc else "ascending"
                        fixes.append(f"FIX: Rows are not sorted {direction} by column {headers[s_idx]!r}.")
                else:
                    expected_strs = sorted(non_empty, key=lambda s: (s.casefold(), s), reverse=desc)
                    if non_empty != expected_strs:
                        direction = "descending" if desc else "ascending"
                        fixes.append(f"FIX: Rows are not sorted {direction} by column {headers[s_idx]!r}.")

    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    errors = check_runtime(str(case["input"]), output)
    if errors:
        return errors

    got = output.strip()
    exp = str(case["expected"]).strip()
    if got == exp:
        return []

    got_lines = got.splitlines()
    exp_lines = exp.splitlines()
    fail_lines: list[str] = [
        f"FAIL: Output does not match expected table ({len(got_lines)} lines vs expected {len(exp_lines)} lines)."
    ]
    for idx in range(max(len(got_lines), len(exp_lines))):
        g_ln = got_lines[idx] if idx < len(got_lines) else "<EOF>"
        e_ln = exp_lines[idx] if idx < len(exp_lines) else "<EOF>"
        if g_ln != e_ln:
            fail_lines.append(f"FAIL: First difference at line {idx + 1}: got {g_ln!r}, expected {e_ln!r}.")
            break
    return fail_lines


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")

    issues = check_runtime(str(case["input"]), output) if args.phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            print(line)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
