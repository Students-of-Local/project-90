#!/usr/bin/env python3
"""Deterministic checker for csv-rfc4180-serialize (RFC 4180 §2)."""
from __future__ import annotations

import csv
import json
import io
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    has_code_fence,
    make_classify,
    parse_abstain,
    parse_sendback,
)

REQUIRED_INPUTS = ["columns", "records"]


def serialize_rfc4180(columns: list[str], records: list[dict[str, Any]]) -> str:
    """Serialize records into strict RFC 4180 CSV (CRLF, header, minimal quoting, "" escaping)."""
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=",", quotechar='"', doublequote=True, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    writer.writerow(columns)
    for rec in records:
        writer.writerow([str(rec.get(c, "")) for c in columns])
    return buf.getvalue()


def _parse_strict_rfc4180(text: str) -> tuple[list[list[str]] | None, str | None]:
    """Strict RFC 4180 §2 parser verifying CRLF record boundaries and valid double-quote escaping."""
    if not text:
        return None, "FIX: Output is empty."
    if has_code_fence(text):
        return None, "FIX: Do not wrap CSV output in markdown code fences."
    rows: list[list[str]] = []
    row: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == '"':
            # Quoted field
            i += 1
            chars: list[str] = []
            closed = False
            while i < n:
                ch = text[i]
                if ch == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        chars.append('"')
                        i += 2
                    else:
                        closed = True
                        i += 1
                        break
                else:
                    chars.append(ch)
                    i += 1
            if not closed:
                return None, "FIX: Unterminated quoted CSV field."
            field_val = "".join(chars)
            row.append(field_val)
            if i < n:
                if text[i] == ",":
                    i += 1
                    if i == n:
                        row.append("")
                        rows.append(row)
                        row = []
                elif text[i : i + 2] == "\r\n":
                    rows.append(row)
                    row = []
                    i += 2
                elif text[i] == "\n":
                    return None, "FIX: RFC 4180 requires CRLF (\\r\\n) record terminators, not LF."
                else:
                    return None, f"FIX: Unexpected character {text[i]!r} after closing quote."
            else:
                rows.append(row)
                row = []
        else:
            # Unquoted field
            start = i
            while i < n and text[i] not in ",\r\n\"":
                i += 1
            if i < n and text[i] == '"':
                return None, "FIX: Unquoted field may not contain double quotes per RFC 4180 §2.5."
            row.append(text[start:i])
            if i < n:
                if text[i] == ",":
                    i += 1
                    if i == n:
                        row.append("")
                        rows.append(row)
                        row = []
                elif text[i : i + 2] == "\r\n":
                    rows.append(row)
                    row = []
                    i += 2
                elif text[i] == "\n":
                    return None, "FIX: RFC 4180 requires CRLF (\\r\\n) record terminators, not LF."
                else:
                    return None, "FIX: Bare CR without LF in record terminator."
            else:
                rows.append(row)
                row = []
    if not rows:
        return None, "FIX: CSV has no rows."
    width = len(rows[0])
    for idx, r in enumerate(rows[1:], start=2):
        if len(r) != width:
            return None, f"FIX: Row {idx} has {len(r)} fields; header has {width} (RFC 4180 §2.4)."
    return rows, None


def check_runtime(case_input: Any, output: str) -> list[str]:
    if parse_abstain(output) is not None:
        return []
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs
    if parse_sendback(output) is not None:
        return []
    rows, err = _parse_strict_rfc4180(output)
    if err or rows is None:
        return [err or "FIX: Invalid RFC 4180 CSV."]
    if not output.endswith("\r\n"):
        return ["FIX: RFC 4180 CSV output must terminate records with CRLF (\\r\\n)."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs
    rows, err = _parse_strict_rfc4180(output)
    if err or rows is None:
        return [f"FAIL: {err}"]
    inp = case["input"]
    if inp.get("variant") == "messy" and isinstance(inp.get("text"), str):
        import re as _re
        mc = _re.search(r"^columns\s*[:=]\s*(\[.+\])$", inp["text"], _re.M)
        mr = _re.search(r"^records\s*[:=]\s*(\[.+\])$", inp["text"], _re.M)
        cols = json.loads(mc.group(1)) if mc else []
        recs = json.loads(mr.group(1)) if mr else []
    else:
        cols = inp["columns"]
        recs = inp["records"]
    if rows[0] != cols:
        return [f"FAIL: Header mismatch: expected {cols!r}, got {rows[0]!r}."]
    got_recs = [{cols[j]: r[j] for j in range(len(cols))} for r in rows[1:]]
    exp_recs = [{c: str(rec.get(c, "")) for c in cols} for rec in recs]
    if got_recs != exp_recs:
        return ["FAIL: Parsed CSV records do not match ground truth."]
    # Minimal quoting rule check: compare against strict canonical serialization
    exp_csv = serialize_rfc4180(cols, recs)
    if output != exp_csv:
        return ["FAIL: CSV serialization violates minimal quoting or canonical RFC 4180 formatting."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
