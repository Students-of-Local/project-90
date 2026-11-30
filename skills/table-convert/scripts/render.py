#!/usr/bin/env python3
"""Deterministic renderer for the table-convert Project 90 skill.

Pure function of `--input` only: parses structured extraction JSON emitted by the
student model, aligns labeled row cells to `columns`, normalizes wrappers and
whitespace, applies row drops, updates, deduplication, and sorting, and formats
aligned Markdown pipe tables, RFC-4180 CSV, or compact single-line JSON arrays.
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

ALLOWED_TOP_KEYS = {
    "format",
    "columns",
    "rows",
    "updates",
    "drops",
    "sort_by",
    "sort_desc",
    "dedupe",
}
CELL_KEYS = {"column", "value"}
UPDATE_KEYS = {"row_key", "column", "new_value"}

FORMAT_ALIASES = {
    "markdown": "markdown",
    "md": "markdown",
    "gfm": "markdown",
    "csv": "csv",
    "json": "json",
}

_NORDIC_FOLD = str.maketrans(
    {
        "ø": "o",
        "Ø": "O",
        "æ": "ae",
        "Æ": "AE",
        "ß": "ss",
        "ł": "l",
        "Ł": "L",
        "đ": "d",
        "Đ": "D",
        "œ": "oe",
        "Œ": "OE",
    }
)

_BULLET_PREFIX_RE = re.compile(r"^(?:[-*+]\s+|\d+[.)]\s+)")
_ROW_INDEX_RE = re.compile(r"^(?:row\s*#?\s*|#)?(\d+)$", re.I)
_NUMERIC_RE = re.compile(
    r"^[+-]?[$€£]?\s*\d[\d,]*(?:\.\d+)?%?$|^[$€£]\s*[+-]?\d[\d,]*(?:\.\d+)?%?$|^[+-]?\.\d+%?$"
)
_LEADING_ZERO_CODE_RE = re.compile(r"^0\d+$")


def _collapse_ws(text: str) -> str:
    cleaned = unicodedata.normalize("NFC", text)
    cleaned = cleaned.replace("\u00a0", " ").replace("\t", " ").replace("\r", " ").replace("\n", " ")
    return re.sub(r" {2,}", " ", cleaned).strip()


def _strip_wrappers(raw_text: str) -> str:
    s = _collapse_ws(raw_text)
    for _ in range(4):
        prev = s
        if len(s) >= 4 and ((s.startswith("**") and s.endswith("**")) or (s.startswith("__") and s.endswith("__"))):
            s = s[2:-2].strip()
        elif len(s) >= 2 and s.startswith("`") and s.endswith("`") and "`" not in s[1:-1]:
            s = s[1:-1].strip()
        elif len(s) >= 3 and s.startswith("*") and s.endswith("*") and "*" not in s[1:-1]:
            s = s[1:-1].strip()
        elif len(s) >= 2 and (
            (s[0] == '"' and s[-1] == '"')
            or (s[0] == "'" and s[-1] == "'")
            or (s[0] == "\u201c" and s[-1] == "\u201d")
            or (s[0] == "\u2018" and s[-1] == "\u2019")
        ):
            s = s[1:-1].strip()
        s = _collapse_ws(s)
        if s == prev:
            break
    return s


def _normalize_cell(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, bool):
        return "true" if val else "false"
    s = _strip_wrappers(str(val))
    if "\\|" in s:
        s = _strip_wrappers(s.replace("\\|", "|"))
    return s


def _normalize_header(val: Any) -> str:
    s = _normalize_cell(val)
    s = _BULLET_PREFIX_RE.sub("", s).strip()
    if s.endswith(":"):
        s = s[:-1].strip()
    return _strip_wrappers(s)


def _fold_text(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.translate(_NORDIC_FOLD))
    return "".join(ch for ch in nfkd if unicodedata.category(ch) != "Mn")


def _build_col_index(columns: list[str]) -> tuple[dict[str, int], dict[str, int]]:
    exact_map = {c.casefold(): i for i, c in enumerate(columns)}
    folded_map: dict[str, int] = {}
    collisions: set[str] = set()
    for i, c in enumerate(columns):
        fc = _fold_text(c).casefold()
        if fc in folded_map:
            collisions.add(fc)
        else:
            folded_map[fc] = i
    for fc in collisions:
        folded_map.pop(fc, None)
    return exact_map, folded_map


def _resolve_column(name: str, exact_map: dict[str, int], folded_map: dict[str, int]) -> int | None:
    cf = name.casefold()
    if cf in exact_map:
        return exact_map[cf]
    fcf = _fold_text(name).casefold()
    return folded_map.get(fcf)


def _align_rows(
    raw_rows: list[Any],
    columns: list[str],
    exact_map: dict[str, int],
    folded_map: dict[str, int],
) -> tuple[list[list[str]], list[str]]:
    aligned: list[list[str]] = []
    ncols = len(columns)

    for r_idx, raw_row in enumerate(raw_rows, start=1):
        if not isinstance(raw_row, list):
            return [], [f"FIX: rows[{r_idx}] must be an array of {{\"column\", \"value\"}} cell objects."]
        if not raw_row:
            return [], [f"FIX: rows[{r_idx}] must contain one cell object per column {columns}."]

        row_slots: dict[int, str] = {}
        for c_pos, cell_obj in enumerate(raw_row, start=1):
            if not isinstance(cell_obj, dict) or set(cell_obj.keys()) != CELL_KEYS:
                return [], [
                    f"FIX: rows[{r_idx}] cell {c_pos} must be an object with exact keys 'column' and 'value'."
                ]
            raw_col = cell_obj["column"]
            if not isinstance(raw_col, str):
                return [], [f"FIX: rows[{r_idx}] cell {c_pos} 'column' must be a string."]
            col_name = _normalize_header(raw_col)
            if not col_name:
                return [], [f"FIX: rows[{r_idx}] cell {c_pos} has an empty 'column' name."]

            col_idx = _resolve_column(col_name, exact_map, folded_map)
            if col_idx is None:
                return [], [
                    f"FIX: rows[{r_idx}] contains unknown column {col_name!r}; valid columns are {columns}."
                ]
            if col_idx in row_slots:
                return [], [
                    f"FIX: rows[{r_idx}] contains duplicate entry for column {columns[col_idx]!r}."
                ]
            row_slots[col_idx] = _normalize_cell(cell_obj["value"])

        if len(row_slots) != ncols:
            missing_cols = [columns[i] for i in range(ncols) if i not in row_slots]
            return [], [
                f"FIX: rows[{r_idx}] is missing column(s) {missing_cols}; every row must include all columns {columns}."
            ]

        aligned.append([row_slots[i] for i in range(ncols)])

    return aligned, []


def _parse_numeric(cell: str) -> Decimal | None:
    s = cell.strip()
    if not s or not _NUMERIC_RE.match(s):
        return None
    cleaned = s.replace(",", "").replace("$", "").replace("€", "").replace("£", "").replace("%", "").replace(" ", "")
    if _LEADING_ZERO_CODE_RE.match(cleaned.lstrip("+-")):
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _apply_drops(
    rows: list[list[str]],
    exact_map: dict[str, int],
    folded_map: dict[str, int],
    drops: list[Any],
) -> list[list[str]]:
    if not drops:
        return rows
    out = list(rows)
    for raw_drop in drops:
        d = _normalize_cell(raw_drop)
        if not d:
            continue
        handled_kv = False
        for sep in ("=", ":"):
            if sep not in d:
                continue
            k_part, v_part = d.split(sep, 1)
            k_norm = _normalize_header(k_part)
            c_idx = _resolve_column(k_norm, exact_map, folded_map)
            if c_idx is not None:
                v_cf = _normalize_cell(v_part).casefold()
                filtered = [r for r in out if r[c_idx].casefold() != v_cf]
                if len(filtered) == len(out):
                    v_fcf = _fold_text(v_cf).casefold()
                    filtered = [r for r in out if _fold_text(r[c_idx]).casefold() != v_fcf]
                out = filtered
                handled_kv = True
                break
        if handled_kv:
            continue

        d_cf = d.casefold()
        filtered = [r for r in out if all(cell.casefold() != d_cf for cell in r)]
        if len(filtered) == len(out):
            d_fcf = _fold_text(d).casefold()
            filtered = [r for r in out if all(_fold_text(cell).casefold() != d_fcf for cell in r)]
        out = filtered
    return out


def _apply_updates(
    rows: list[list[str]],
    columns: list[str],
    exact_map: dict[str, int],
    folded_map: dict[str, int],
    updates: list[Any],
) -> tuple[list[list[str]], list[str]]:
    out = [list(r) for r in rows]

    for idx, upd in enumerate(updates, start=1):
        if not isinstance(upd, dict) or set(upd.keys()) != UPDATE_KEYS:
            return [], [f"FIX: updates[{idx}] must be an object with exact keys row_key, column, new_value."]
        rk = _normalize_cell(upd["row_key"])
        if not rk:
            return [], [f"FIX: updates[{idx}].row_key must be non-empty."]
        col = _normalize_header(upd["column"])
        nv = _normalize_cell(upd["new_value"])

        c_idx = _resolve_column(col, exact_map, folded_map) if col else None
        if c_idx is None:
            return [], [f"FIX: updates[{idx}].column {col!r} is not in columns {columns}."]

        rk_cf = rk.casefold()
        matched = [r_idx for r_idx, r in enumerate(out) if any(cell.casefold() == rk_cf for cell in r)]
        if not matched:
            rk_fcf = _fold_text(rk).casefold()
            matched = [
                r_idx
                for r_idx, r in enumerate(out)
                if any(_fold_text(cell).casefold() == rk_fcf for cell in r)
            ]
        if not matched:
            m_row = _ROW_INDEX_RE.match(rk)
            if m_row:
                one_based = int(m_row.group(1))
                if 1 <= one_based <= len(out):
                    matched = [one_based - 1]
        if not matched:
            return [], [f"FIX: updates[{idx}].row_key {rk!r} did not match any row cell in rows."]
        for r_idx in matched:
            out[r_idx][c_idx] = nv

    return out, []


def _apply_dedupe(rows: list[list[str]]) -> list[list[str]]:
    seen: set[tuple[str, ...]] = set()
    out: list[list[str]] = []
    for r in rows:
        key = tuple(r)
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def _apply_sort(
    rows: list[list[str]],
    columns: list[str],
    exact_map: dict[str, int],
    folded_map: dict[str, int],
    sort_by: str,
    sort_desc: bool,
) -> tuple[list[list[str]], list[str]]:
    sb = _normalize_header(sort_by)
    if not sb:
        return rows, []
    s_idx = _resolve_column(sb, exact_map, folded_map)
    if s_idx is None:
        return rows, [f"FIX: `sort_by` column {sb!r} is not in columns {columns}."]

    non_empty = [r for r in rows if r[s_idx] != ""]
    empty = [r for r in rows if r[s_idx] == ""]

    parsed_nums = [_parse_numeric(r[s_idx]) for r in non_empty]
    if non_empty and all(val is not None for val in parsed_nums):
        paired = list(zip(non_empty, parsed_nums))
        paired.sort(key=lambda item: item[1], reverse=sort_desc)  # type: ignore[arg-type]
        sorted_non_empty = [item[0] for item in paired]
    else:
        sorted_non_empty = sorted(
            non_empty,
            key=lambda r: (r[s_idx].casefold(), r[s_idx]),
            reverse=sort_desc,
        )

    return sorted_non_empty + empty, []


def _render_markdown(columns: list[str], rows: list[list[str]]) -> str:
    esc_cols = [c.replace("|", "\\|") for c in columns]
    esc_rows = [[cell.replace("|", "\\|") for cell in r] for r in rows]
    ncols = len(esc_cols)
    widths = [
        max(3, len(esc_cols[j]), *(len(r[j]) for r in esc_rows))
        for j in range(ncols)
    ]
    lines = [
        "| " + " | ".join(esc_cols[j].ljust(widths[j]) for j in range(ncols)) + " |",
        "| " + " | ".join("-" * widths[j] for j in range(ncols)) + " |",
    ]
    for r in esc_rows:
        lines.append("| " + " | ".join(r[j].ljust(widths[j]) for j in range(ncols)) + " |")
    return "\n".join(lines)


def _render_csv(columns: list[str], rows: list[list[str]]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(columns)
    for r in rows:
        writer.writerow(r)
    return buf.getvalue().rstrip("\n")


def _render_json(columns: list[str], rows: list[list[str]]) -> str:
    records = [{columns[j]: row[j] for j in range(len(columns))} for row in rows]
    return json.dumps(records, ensure_ascii=False)


def render_table_json(raw_text: str) -> tuple[str | None, list[str]]:
    raw = raw_text.strip()
    if not raw:
        return None, ["FIX: Output is empty. Output one raw JSON object."]
    if "```" in raw:
        return None, ["FIX: Remove markdown code fences. Output ONLY one raw JSON object starting with `{`."]
    if not (raw.startswith("{") and raw.endswith("}")):
        return None, ["FIX: Output must be a single raw JSON object starting with `{` and ending with `}`."]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"FIX: Invalid JSON syntax ({exc}). Output strictly valid JSON."]
    if not isinstance(data, dict):
        return None, ["FIX: Top-level JSON value must be an object `{...}`."]

    for req in ("format", "columns", "rows"):
        if req not in data:
            return None, [f"FIX: Missing required key `{req}`."]
    extra = sorted(set(data.keys()) - ALLOWED_TOP_KEYS)
    if extra:
        return None, [f"FIX: Remove unexpected top-level keys: {', '.join(extra)}."]

    if not isinstance(data["format"], str):
        return None, [f"FIX: `format` must be 'markdown', 'csv', or 'json', got {data['format']!r}."]
    raw_fmt = _strip_wrappers(data["format"]).lower()
    fmt = FORMAT_ALIASES.get(raw_fmt)
    if fmt is None:
        return None, [f"FIX: `format` must be 'markdown', 'csv', or 'json', got {data['format']!r}."]

    raw_cols = data["columns"]
    if not isinstance(raw_cols, list) or len(raw_cols) < 2:
        return None, ["FIX: `columns` must be a list of at least 2 column names."]
    columns = [_normalize_header(c) for c in raw_cols]
    if any(not c for c in columns):
        return None, ["FIX: Every column header in `columns` must be non-empty."]
    seen_cols: set[str] = set()
    for c in columns:
        cf = c.casefold()
        if cf in seen_cols:
            return None, [f"FIX: Duplicate column header {c!r} in `columns`."]
        seen_cols.add(cf)

    raw_rows = data["rows"]
    if not isinstance(raw_rows, list) or len(raw_rows) == 0:
        return None, ["FIX: `rows` must be a non-empty array of row arrays."]

    updates = data.get("updates", [])
    if not isinstance(updates, list):
        return None, ["FIX: `updates` must be a JSON array."]
    drops = data.get("drops", [])
    if not isinstance(drops, list):
        return None, ["FIX: `drops` must be a JSON array."]
    sort_by = data.get("sort_by", "")
    if not isinstance(sort_by, str):
        return None, ["FIX: `sort_by` must be a string."]
    sort_desc = data.get("sort_desc", False)
    if not isinstance(sort_desc, bool):
        return None, ["FIX: `sort_desc` must be a boolean (`true` or `false`)."]
    dedupe = data.get("dedupe", False)
    if not isinstance(dedupe, bool):
        return None, ["FIX: `dedupe` must be a boolean (`true` or `false`)."]

    exact_map, folded_map = _build_col_index(columns)
    rows, align_fixes = _align_rows(raw_rows, columns, exact_map, folded_map)
    if align_fixes:
        return None, align_fixes

    rows = _apply_drops(rows, exact_map, folded_map, drops)
    if not rows:
        return None, ["FIX: All rows were removed by `drops`; keep active rows."]

    rows, upd_fixes = _apply_updates(rows, columns, exact_map, folded_map, updates)
    if upd_fixes:
        return None, upd_fixes

    if dedupe:
        rows = _apply_dedupe(rows)

    rows, sort_fixes = _apply_sort(rows, columns, exact_map, folded_map, sort_by, sort_desc)
    if sort_fixes:
        return None, sort_fixes

    if fmt == "markdown":
        return _render_markdown(columns, rows), []
    if fmt == "csv":
        return _render_csv(columns, rows), []
    return _render_json(columns, rows), []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--case", default=None)
    args = ap.parse_args()
    if args.case:
        pass

    raw = Path(args.input).read_text(encoding="utf-8")
    rendered, fixes = render_table_json(raw)
    if fixes or rendered is None:
        for line in fixes:
            print(line)
        return 1
    print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
