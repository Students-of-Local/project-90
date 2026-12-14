#!/usr/bin/env python3
"""Render a raw NISO RP-9 KBART Phase II TSV transcription into a validation report.

The <=3B student copies the raw KBART TSV input lines verbatim between BEGIN_TSV and
END_TSV markers. This script validates the 25-column NISO RP-9-2014 KBART Phase II
holdings table: header schema, row column counts, publication_title, print and online
ISSN mod-11 and ISBN-13 mod-10 check digits, chronological date_first/last_issue ranges,
monograph publication dates, RFC 3986 HTTP/HTTPS title_url syntax (case-insensitive
http/https scheme, DNS hostname or localhost without userinfo/IP literals, optional
port 1..65535, RFC 3986 path/query/fragment with strict %HH percent-encoding),
publication_type, and access_type.
"""

from __future__ import annotations

import argparse
import calendar
import datetime
import json
import re
import sys
from pathlib import Path

KBART_COLUMNS = (
    "publication_title",
    "print_identifier",
    "online_identifier",
    "date_first_issue_online",
    "num_first_vol_online",
    "num_first_issue_online",
    "date_last_issue_online",
    "num_last_vol_online",
    "num_last_issue_online",
    "title_url",
    "first_author",
    "title_id",
    "embargo_info",
    "coverage_depth",
    "notes",
    "publisher_name",
    "publication_type",
    "date_monograph_published_print",
    "date_monograph_published_online",
    "monograph_volume",
    "monograph_edition",
    "first_editor",
    "parent_publication_title_id",
    "preceding_publication_title_id",
    "access_type",
)

COL_IDX = {name: i for i, name in enumerate(KBART_COLUMNS)}
_ISSN_RE = re.compile(r"^(\d{4})-(\d{3})([\dXx])$")
_ISBN13_CLEAN_RE = re.compile(r"^(97[89])\d{10}$")
_DATE_Y_RE = re.compile(r"^(\d{4})$")
_DATE_YM_RE = re.compile(r"^(\d{4})-(\d{2})$")
_DATE_YMD_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_VALID_PUB_TYPES = {"Serial", "Monograph"}
_VALID_ACCESS_TYPES = {"P", "F"}


class CardError(ValueError):
    """Input card shape error carrying a static FIX line."""


def _is_valid_issn(value: str) -> bool:
    m = _ISSN_RE.fullmatch(value)
    if not m:
        return False
    digits = m.group(1) + m.group(2)
    check = m.group(3).upper()
    total = sum((8 - i) * int(ch) for i, ch in enumerate(digits))
    check_val = 10 if check == "X" else int(check)
    return (total + check_val) % 11 == 0


def _is_valid_isbn13(raw: str) -> bool:
    compact = raw.replace("-", "")
    if not _ISBN13_CLEAN_RE.fullmatch(compact):
        return False
    total = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(compact[:12]))
    expected = (10 - (total % 10)) % 10
    return int(compact[12]) == expected


def _classify_identifier_error(value: str) -> str | None:
    if not value:
        return None
    if _ISSN_RE.fullmatch(value):
        return None if _is_valid_issn(value) else "INVALID_ISSN_CHECK_DIGIT"
    compact = value.replace("-", "")
    if re.fullmatch(r"[\d-]+", value) and not value.startswith("-") and not value.endswith("-") and "--" not in value:
        if _ISBN13_CLEAN_RE.fullmatch(compact):
            return None if _is_valid_isbn13(value) else "INVALID_ISBN13_CHECK_DIGIT"
    return "INVALID_IDENTIFIER_FORMAT"


def _parse_kbart_date_bounds(value: str) -> tuple[datetime.date, datetime.date] | None:
    m = _DATE_Y_RE.fullmatch(value)
    if m:
        y = int(m.group(1))
        if 1000 <= y <= 2999:
            return datetime.date(y, 1, 1), datetime.date(y, 12, 31)
        return None
    m = _DATE_YM_RE.fullmatch(value)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        if 1000 <= y <= 2999 and 1 <= mo <= 12:
            last_day = calendar.monthrange(y, mo)[1]
            return datetime.date(y, mo, 1), datetime.date(y, mo, last_day)
        return None
    m = _DATE_YMD_RE.fullmatch(value)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1000 <= y <= 2999:
            try:
                dt = datetime.date(y, mo, d)
                return dt, dt
            except ValueError:
                return None
    return None


_HOST_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_PATH_CHAR = r"(?:[A-Za-z0-9\-._~!$&'()*+,;=:@/]|%[0-9A-Fa-f]{2})"
_QUERY_FRAG_CHAR = r"(?:[A-Za-z0-9\-._~!$&'()*+,;=:@/?]|%[0-9A-Fa-f]{2})"
_URL_RE = re.compile(
    r"(?i)^https?://"
    + rf"(?P<host>{_HOST_LABEL}(?:\.{_HOST_LABEL})+|localhost)"
    + r"(?::(?P<port>\d{1,5}))?"
    + rf"(?:/{_PATH_CHAR}*)?"
    + rf"(?:\?{_QUERY_FRAG_CHAR}*)?"
    + rf"(?:#{_QUERY_FRAG_CHAR}*)?$"
)


def _is_valid_url(value: str) -> bool:
    if not value or any(ch.isspace() for ch in value):
        return False
    m = _URL_RE.fullmatch(value)
    if not m:
        return False
    host = m.group("host")
    if len(host) > 253:
        return False
    port = m.group("port")
    if port is not None:
        if len(port) > 1 and port.startswith("0"):
            return False
        if not 1 <= int(port) <= 65535:
            return False
    return True


def _extract_source_lines(raw: str) -> list[str]:
    normalized = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    start_idx = None
    end_idx = None
    for idx, line in enumerate(lines):
        if line.strip() == "BEGIN_TSV" and start_idx is None:
            start_idx = idx
        elif line.strip() == "END_TSV" and start_idx is not None:
            end_idx = idx
            break
    if start_idx is None or end_idx is None:
        raise CardError("FIX: wrap the exact raw input lines between BEGIN_TSV and END_TSV with no extra text.")
    return lines[start_idx + 1 : end_idx]


def validate_kbart_lines(raw_lines: list[str]) -> dict:
    non_empty = [line for line in raw_lines if line.strip() != ""]
    if not non_empty:
        return {
            "status": "needs_more_data",
            "total_rows": 0,
            "valid_rows": 0,
            "invalid_rows": 0,
            "errors": [{"row": 0, "field": "file", "code": "NO_DATA_ROWS"}],
        }

    header_cols = [c.strip() for c in non_empty[0].split("\t")]
    header_errors: list[dict] = []
    if len(header_cols) != len(KBART_COLUMNS):
        header_errors.append({"row": 0, "field": "header", "code": "INVALID_HEADER_COLUMN_COUNT"})
    elif tuple(header_cols) != KBART_COLUMNS:
        header_errors.append({"row": 0, "field": "header", "code": "INVALID_HEADER_COLUMNS"})

    data_lines = non_empty[1:]
    if header_errors:
        return {
            "status": "invalid",
            "total_rows": len(data_lines),
            "valid_rows": 0,
            "invalid_rows": len(data_lines),
            "errors": sorted(header_errors, key=lambda e: (e["row"], e["field"], e["code"])),
        }

    if not data_lines:
        return {
            "status": "needs_more_data",
            "total_rows": 0,
            "valid_rows": 0,
            "invalid_rows": 0,
            "errors": [{"row": 0, "field": "file", "code": "NO_DATA_ROWS"}],
        }

    errors: list[dict] = []
    valid_rows = 0
    invalid_rows = 0

    for row_num, line in enumerate(data_lines, start=1):
        cols = line.split("\t")
        row_errors: list[dict] = []
        if len(cols) != len(KBART_COLUMNS):
            row_errors.append({"row": row_num, "field": "row", "code": "WRONG_COLUMN_COUNT"})
            errors.extend(row_errors)
            invalid_rows += 1
            continue

        vals = {name: cols[idx].strip() for name, idx in COL_IDX.items()}

        if not vals["publication_title"]:
            row_errors.append({"row": row_num, "field": "publication_title", "code": "MISSING_PUBLICATION_TITLE"})

        for id_field in ("print_identifier", "online_identifier"):
            err_code = _classify_identifier_error(vals[id_field])
            if err_code:
                row_errors.append({"row": row_num, "field": id_field, "code": err_code})

        first_bounds = None
        last_bounds = None
        if vals["date_first_issue_online"]:
            first_bounds = _parse_kbart_date_bounds(vals["date_first_issue_online"])
            if first_bounds is None:
                row_errors.append({"row": row_num, "field": "date_first_issue_online", "code": "INVALID_DATE_FORMAT"})
        if vals["date_last_issue_online"]:
            last_bounds = _parse_kbart_date_bounds(vals["date_last_issue_online"])
            if last_bounds is None:
                row_errors.append({"row": row_num, "field": "date_last_issue_online", "code": "INVALID_DATE_FORMAT"})
        if first_bounds is not None and last_bounds is not None and first_bounds[0] > last_bounds[1]:
            row_errors.append({"row": row_num, "field": "date_last_issue_online", "code": "CHRONOLOGY_REVERSED"})

        for m_field in ("date_monograph_published_print", "date_monograph_published_online"):
            if vals[m_field] and _parse_kbart_date_bounds(vals[m_field]) is None:
                row_errors.append({"row": row_num, "field": m_field, "code": "INVALID_DATE_FORMAT"})

        if not vals["title_url"]:
            row_errors.append({"row": row_num, "field": "title_url", "code": "MISSING_TITLE_URL"})
        elif not _is_valid_url(vals["title_url"]):
            row_errors.append({"row": row_num, "field": "title_url", "code": "INVALID_TITLE_URL"})

        if vals["publication_type"] and vals["publication_type"] not in _VALID_PUB_TYPES:
            row_errors.append({"row": row_num, "field": "publication_type", "code": "INVALID_PUBLICATION_TYPE"})

        if vals["access_type"] and vals["access_type"] not in _VALID_ACCESS_TYPES:
            row_errors.append({"row": row_num, "field": "access_type", "code": "INVALID_ACCESS_TYPE"})

        if row_errors:
            invalid_rows += 1
            errors.extend(row_errors)
        else:
            valid_rows += 1

    errors.sort(key=lambda e: (e["row"], e["field"], e["code"]))
    status = "invalid" if errors else "valid"
    return {
        "status": status,
        "total_rows": len(data_lines),
        "valid_rows": valid_rows,
        "invalid_rows": invalid_rows,
        "errors": errors,
    }


def render(raw: str) -> str:
    lines = _extract_source_lines(raw)
    report = validate_kbart_lines(lines)
    return json.dumps(report, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except CardError as exc:
        sys.stdout.write(str(exc) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
