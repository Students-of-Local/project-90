#!/usr/bin/env python3
"""Independent two-layer checker for std-kbart-serial-holdings-lint.

Layer 1 (runtime) reads ONLY case["input"] (raw 25-column NISO RP-9 KBART Phase II TSV)
and the rendered JSON validation report. It independently validates the KBART TSV from
scratch and emits static rule-only FIX lines on stdout without leaking expected values.

Layer 2 (grade) runs Layer 1 and compares the parsed validation report with case["expected"].
"""

from __future__ import annotations

import argparse
import calendar
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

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
_REPORT_KEYS = {"status", "total_rows", "valid_rows", "invalid_rows", "errors"}


def _issn_ok(value: str) -> bool:
    m = _ISSN_RE.fullmatch(value)
    if not m:
        return False
    digits = m.group(1) + m.group(2)
    check = 10 if m.group(3).upper() == "X" else int(m.group(3))
    return (sum((8 - i) * int(ch) for i, ch in enumerate(digits)) + check) % 11 == 0


def _isbn13_ok(raw: str) -> bool:
    compact = raw.replace("-", "")
    if not _ISBN13_CLEAN_RE.fullmatch(compact):
        return False
    total = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(compact[:12]))
    return int(compact[12]) == (10 - (total % 10)) % 10


def _id_error(value: str) -> str | None:
    if not value:
        return None
    if _ISSN_RE.fullmatch(value):
        return None if _issn_ok(value) else "INVALID_ISSN_CHECK_DIGIT"
    compact = value.replace("-", "")
    if re.fullmatch(r"[\d-]+", value) and not value.startswith("-") and not value.endswith("-") and "--" not in value:
        if _ISBN13_CLEAN_RE.fullmatch(compact):
            return None if _isbn13_ok(value) else "INVALID_ISBN13_CHECK_DIGIT"
    return "INVALID_IDENTIFIER_FORMAT"


def _date_bounds(value: str) -> tuple[datetime.date, datetime.date] | None:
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
            return datetime.date(y, mo, 1), datetime.date(y, mo, calendar.monthrange(y, mo)[1])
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


def _url_ok(value: str) -> bool:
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


def _compute_from_raw_input(raw_input: str) -> dict[str, Any]:
    raw_lines = raw_input.replace("\r\n", "\n").replace("\r", "\n").split("\n")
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
    header_errors: list[dict[str, Any]] = []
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

    errors: list[dict[str, Any]] = []
    valid_rows = 0
    invalid_rows = 0
    for row_num, line in enumerate(data_lines, start=1):
        cols = line.split("\t")
        row_errors: list[dict[str, Any]] = []
        if len(cols) != len(KBART_COLUMNS):
            row_errors.append({"row": row_num, "field": "row", "code": "WRONG_COLUMN_COUNT"})
            errors.extend(row_errors)
            invalid_rows += 1
            continue

        vals = {name: cols[idx].strip() for name, idx in COL_IDX.items()}
        if not vals["publication_title"]:
            row_errors.append({"row": row_num, "field": "publication_title", "code": "MISSING_PUBLICATION_TITLE"})
        for id_field in ("print_identifier", "online_identifier"):
            err = _id_error(vals[id_field])
            if err:
                row_errors.append({"row": row_num, "field": id_field, "code": err})

        first_b = _date_bounds(vals["date_first_issue_online"]) if vals["date_first_issue_online"] else None
        if vals["date_first_issue_online"] and first_b is None:
            row_errors.append({"row": row_num, "field": "date_first_issue_online", "code": "INVALID_DATE_FORMAT"})
        last_b = _date_bounds(vals["date_last_issue_online"]) if vals["date_last_issue_online"] else None
        if vals["date_last_issue_online"] and last_b is None:
            row_errors.append({"row": row_num, "field": "date_last_issue_online", "code": "INVALID_DATE_FORMAT"})
        if first_b is not None and last_b is not None and first_b[0] > last_b[1]:
            row_errors.append({"row": row_num, "field": "date_last_issue_online", "code": "CHRONOLOGY_REVERSED"})

        for m_field in ("date_monograph_published_print", "date_monograph_published_online"):
            if vals[m_field] and _date_bounds(vals[m_field]) is None:
                row_errors.append({"row": row_num, "field": m_field, "code": "INVALID_DATE_FORMAT"})

        if not vals["title_url"]:
            row_errors.append({"row": row_num, "field": "title_url", "code": "MISSING_TITLE_URL"})
        elif not _url_ok(vals["title_url"]):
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
    return {
        "status": "invalid" if errors else "valid",
        "total_rows": len(data_lines),
        "valid_rows": valid_rows,
        "invalid_rows": invalid_rows,
        "errors": errors,
    }


def check_runtime(case_input: str, output: str) -> list[str]:
    text = output.strip()
    if not text:
        return ["FIX: output must be a non-empty JSON validation report."]
    try:
        report = json.loads(text)
    except json.JSONDecodeError:
        return ["FIX: output must be valid JSON with no markdown fences or prose."]
    if not isinstance(report, dict) or set(report.keys()) != _REPORT_KEYS:
        return ["FIX: report JSON must include all five required top-level audit fields."]
    if report["status"] not in {"valid", "invalid", "needs_more_data"}:
        return ["FIX: status field must use an allowed KBART audit state."]
    for key in ("total_rows", "valid_rows", "invalid_rows"):
        if type(report[key]) is not int or report[key] < 0:
            return [f"FIX: {key} must be a non-negative integer."]
    if not isinstance(report["errors"], list):
        return ["FIX: errors must be a JSON array of row/field/code objects."]
    for item in report["errors"]:
        if not isinstance(item, dict) or set(item.keys()) != {"row", "field", "code"}:
            return ["FIX: every error entry must contain exact keys row, field, and code."]
        if type(item["row"]) is not int or item["row"] < 0 or not isinstance(item["field"], str) or not isinstance(item["code"], str):
            return ["FIX: every error entry must have integer row >= 0 and string field/code."]

    if not isinstance(case_input, str):
        return ["FIX: case input must be a raw KBART TSV string."]

    computed = _compute_from_raw_input(case_input)
    issues: list[str] = []
    if report["total_rows"] != computed["total_rows"] or report["valid_rows"] != computed["valid_rows"] or report["invalid_rows"] != computed["invalid_rows"]:
        issues.append("FIX: copy every raw TSV line and tab delimiter verbatim so row tallies reconcile.")
    if report["status"] != computed["status"]:
        issues.append("FIX: copy every raw TSV line verbatim so the overall audit state reconciles.")
    if report["errors"] != computed["errors"]:
        rep_codes = {e["code"] for e in report["errors"]}
        comp_codes = {e["code"] for e in computed["errors"]}
        if "WRONG_COLUMN_COUNT" in (rep_codes ^ comp_codes):
            issues.append("FIX: tab count on a data line drifted; remove any extra trailing tab at line end and preserve every interior empty tab verbatim.")
        else:
            issues.append("FIX: copy every raw TSV column verbatim without editing values or dropping tabs.")
    return issues


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    issues = check_runtime(case.get("input", ""), output)
    if issues:
        return issues
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: case expected payload is missing or malformed."]
    actual = json.loads(output.strip())
    if json.dumps(actual, sort_keys=True, separators=(",", ":")) != json.dumps(expected, sort_keys=True, separators=(",", ":")):
        return ["FAIL: validation report does not match expected KBART holdings audit."]
    return []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if not phase:
        sys.stdout.write("FIX: specify runtime or grade phase.\n")
        return 1
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input", ""), output) if phase == "runtime" else check_grade(case, output)
    if issues:
        for line in issues:
            sys.stdout.write(line + "\n")
        return 1
    sys.stdout.write("PASS\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
