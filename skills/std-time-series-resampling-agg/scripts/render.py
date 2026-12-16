#!/usr/bin/env python3
"""Compute sensor series, CSV decomposition, missingness and flat JUnit results."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import io
import json
import math
from pathlib import Path
import re
from typing import Any

TASKS = (
    "std-time-series-resampling-agg",
    "std-csv-lookup-normalization-3nf",
    "std-data-missingness-mcar-matrix",
    "std-junit-xml-test-summary",
)
TASK_SET = frozenset(TASKS)

KEY_TO_TASK = {
    "ts_resample": "std-time-series-resampling-agg",
    "csv_3nf": "std-csv-lookup-normalization-3nf",
    "missingness_audit": "std-data-missingness-mcar-matrix",
    "junit_xml": "std-junit-xml-test-summary",
}

_TS_RE = re.compile(
    r"^([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.[0-9]{1,9})?([Zz]|([+-])([0-9]{2}):([0-9]{2}))$"
)
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_XML_NAME_RE = re.compile(r"^[A-Za-z_:][A-Za-z0-9._:-]*$")
_INTERVALS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600}
_DEFAULT_SENTINELS = ("", "N/A", "NA", "null", "NULL", "None", "-999")
_MAX_BINS = 2000


def _parse_csv(text):
    # csv.reader(strict=True) alone accepts quotes inside unquoted fields.
    quoted = False
    field_start = True
    if "\x00" in text:
        raise ValueError("NUL")
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == '"':
            if quoted and text[i:i+2] == '""':
                i += 2
                continue
            if not quoted and not field_start:
                raise ValueError("unescaped quote")
            quoted = not quoted
        field_start = not quoted and ch in ",\r\n"
        i += 1
    return list(csv.reader(io.StringIO(text, newline=""), strict=True))


def _serialize_csv(rows):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\r\n")
    lines = []
    for row in rows:
        buf.seek(0)
        buf.truncate()
        writer.writerow(row)
        lines.append(buf.getvalue()[:-2] + "\n")
    return "".join(lines)


def _xml_char(cp: int) -> bool:
    return (cp in (9, 10, 13) or 32 <= cp <= 0xD7FF or
            0xE000 <= cp <= 0xFFFD or 0x10000 <= cp <= 0x10FFFF)


def _valid_tree(root):
    # A nested test or outcome must never disappear from a passing report.
    children = {
        "testsuites": {"testsuite"},
        "testsuite": {"testcase", "properties", "system-out", "system-err"},
        "testcase": {"failure", "error", "skipped", "properties", "system-out", "system-err"},
        "properties": {"property"},
    }
    stack = [root]
    while stack:
        node = stack.pop()
        tags = [item["tag"] for item in node["children"]]
        if any(tag not in children.get(node["tag"], ()) for tag in tags):
            return False
        if node["tag"] == "testcase" and sum(t in ("failure", "error", "skipped") for t in tags) > 1:
            return False
        stack.extend(node["children"])
    return True
def _deny(tok: str) -> Any:
    raise ValueError(f"non-standard JSON token {tok!r}")


def _sloads(text: str) -> Any:
    def _hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f"duplicate JSON key {k!r}")
            out[k] = v
        return out

    return json.loads(text, parse_constant=_deny, object_pairs_hook=_hook)


def _dec(s: str) -> Decimal | None:
    t = s.strip()
    if len(t) > 64 or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", t):
        return None
    try:
        d = Decimal(t)
    except InvalidOperation:
        return None
    return d if d.is_finite() and -10 <= d.as_tuple().exponent <= 10 and d.adjusted() < 10 else None


def _err(tid: str, status: str, code: str) -> dict[str, Any]:
    return {"error": code, "status": status, "task_id": tid}


def _parse_utc_epoch(s: Any) -> int | None:
    if not isinstance(s, str):
        return None
    m = _TS_RE.match(s.strip())
    if not m:
        return None
    y, mo, da, hh, mm, ss = (int(m.group(i)) for i in range(1, 7))
    tz_raw = m.group(7)
    if tz_raw in ("Z", "z"):
        tz = timezone.utc
    else:
        sign = 1 if m.group(8) == "+" else -1
        oh, om = int(m.group(9)), int(m.group(10))
        if oh > 23 or om > 59:
            return None
        tz = timezone(timedelta(minutes=sign * (oh * 60 + om)))
    try:
        dt = datetime(y, mo, da, hh, mm, ss, tzinfo=tz).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        return None
    fraction = s.strip()[19:m.start(7)].lstrip(".")
    ns = int(fraction.ljust(9, "0"))
    delta = dt - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return (delta.days * 86400 + delta.seconds) * 1_000_000_000 + ns


def _fmt_utc(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _r6(d: Decimal) -> float:
    return float(round(d, 6))


# std-time-series-resampling-agg
def _t_ts_resample(raw: str) -> dict[str, Any]:
    tid = "std-time-series-resampling-agg"
    sp = _sloads(raw).get("ts_resample")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    csv_text = sp.get("csv_text")
    interval = sp.get("interval")
    fill_gaps = sp.get("fill_gaps", False)
    ffill = sp.get("ffill", False)
    if csv_text is None or (isinstance(csv_text, str) and not csv_text.strip()):
        return _err(tid, "needs_more_data", "EMPTY_SERIES")
    if interval is None:
        return _err(tid, "needs_more_data", "MISSING_INTERVAL")
    if not isinstance(csv_text, str) or not isinstance(interval, str) or interval not in _INTERVALS:
        return _err(tid, "invalid", "BAD_SERIES_SPEC")
    if not isinstance(fill_gaps, bool) or not isinstance(ffill, bool):
        return _err(tid, "invalid", "BAD_SERIES_SPEC")
    step = _INTERVALS[interval]

    try:
        rows = _parse_csv(csv_text)
    except (ValueError, csv.Error):
        return _err(tid, "invalid", "BAD_CSV")
    while rows and not rows[-1]:
        rows.pop()
    if len(rows) < 2:
        return _err(tid, "needs_more_data", "EMPTY_SERIES")
    header = [c.strip().lower() for c in rows[0]]
    if header != ["timestamp", "value"]:
        return _err(tid, "invalid", "BAD_HEADER")
    pts: list[tuple[int, int, Decimal]] = []
    for idx, row in enumerate(rows[1:], start=1):
        if len(row) != 2:
            return _err(tid, "invalid", "BAD_ROW")
        ep = _parse_utc_epoch(row[0])
        val = _dec(row[1])
        if ep is None or val is None:
            return _err(tid, "invalid", "BAD_ROW")
        pts.append((ep, idx, val))
    pts.sort(key=lambda t: (t[0], t[1]))

    grouped: dict[int, list[Decimal]] = {}
    for ep, _, val in pts:
        b = (ep // (step * 1_000_000_000)) * step
        grouped.setdefault(b, []).append(val)

    keys = sorted(grouped.keys())
    want_gaps = fill_gaps or ffill
    if len(keys) > _MAX_BINS:
        return _err(tid, "invalid", "TOO_MANY_BINS")
    if want_gaps:
        n_bins = ((keys[-1] - keys[0]) // step) + 1
        if n_bins > _MAX_BINS:
            return _err(tid, "invalid", "TOO_MANY_BINS")
        emit_keys = [keys[0] + k * step for k in range(n_bins)]
    else:
        emit_keys = keys

    bins: list[dict[str, Any]] = []
    gap_count = 0
    last_close: Decimal | None = None
    for b in emit_keys:
        vals = grouped.get(b)
        if vals:
            o, c = vals[0], vals[-1]
            hi, lo = max(vals), min(vals)
            tot = sum(vals, Decimal(0))
            last_close = c
            bins.append(
                {
                    "bucket_start_utc": _fmt_utc(b),
                    "close": _r6(c),
                    "count": len(vals),
                    "high": _r6(hi),
                    "is_ffilled": False,
                    "is_gap": False,
                    "low": _r6(lo),
                    "open": _r6(o),
                    "sum": _r6(tot),
                }
            )
        else:
            gap_count += 1
            if ffill and last_close is not None:
                fv = _r6(last_close)
                bins.append(
                    {
                        "bucket_start_utc": _fmt_utc(b),
                        "close": fv,
                        "count": 0,
                        "high": fv,
                        "is_ffilled": True,
                        "is_gap": True,
                        "low": fv,
                        "open": fv,
                        "sum": 0.0,
                    }
                )
            else:
                bins.append(
                    {
                        "bucket_start_utc": _fmt_utc(b),
                        "close": None,
                        "count": 0,
                        "high": None,
                        "is_ffilled": False,
                        "is_gap": True,
                        "low": None,
                        "open": None,
                        "sum": None,
                    }
                )
    return {
        "bin_count": len(bins),
        "bins": bins,
        "gap_count": gap_count,
        "interval": interval,
        "status": "valid",
        "task_id": tid,
        "total_points": len(pts),
    }


# std-csv-lookup-normalization-3nf
def _format_csv(header: list[str], rows: list[list[str]]) -> str:
    return _serialize_csv([header, *rows])


def _t_csv_3nf(raw: str) -> dict[str, Any]:
    tid = "std-csv-lookup-normalization-3nf"
    sp = _sloads(raw).get("csv_3nf")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    csv_text = sp.get("csv_text")
    lk_cols = sp.get("lookup_columns")
    fk_name = sp.get("fk_name", "lookup_id")
    if csv_text is None or (isinstance(csv_text, str) and not csv_text.strip()):
        return _err(tid, "needs_more_data", "EMPTY_CSV")
    if lk_cols is None or lk_cols == []:
        return _err(tid, "needs_more_data", "MISSING_LOOKUP_COLUMNS")
    if not isinstance(csv_text, str) or not isinstance(lk_cols, list) or not all(isinstance(c, str) and c for c in lk_cols):
        return _err(tid, "invalid", "BAD_3NF_SPEC")
    if not isinstance(fk_name, str) or not _IDENT_RE.fullmatch(fk_name):
        return _err(tid, "invalid", "BAD_3NF_SPEC")
    if len(set(lk_cols)) != len(lk_cols):
        return _err(tid, "invalid", "BAD_3NF_SPEC")

    try:
        rows = _parse_csv(csv_text)
    except (ValueError, csv.Error):
        return _err(tid, "invalid", "BAD_CSV")
    if len(rows) < 2:
        return _err(tid, "needs_more_data", "EMPTY_CSV")
    header = rows[0]
    if not header or any(not h.strip() for h in header) or len(set(header)) != len(header):
        return _err(tid, "invalid", "BAD_CSV")
    col_pos = {h: i for i, h in enumerate(header)}
    if any(c not in col_pos for c in lk_cols) or len(lk_cols) >= len(header):
        return _err(tid, "invalid", "BAD_3NF_SPEC")
    fact_cols = [h for h in header if h not in set(lk_cols)]
    if fk_name in header:
        return _err(tid, "invalid", "FK_COLLISION")

    data_rows = rows[1:]
    for r in data_rows:
        if len(r) != len(header):
            return _err(tid, "invalid", "BAD_CSV")

    lk_idx = [col_pos[c] for c in lk_cols]
    fact_idx = [col_pos[c] for c in fact_cols]
    uniq_keys = sorted({tuple(r[i] for i in lk_idx) for r in data_rows})
    key_to_id = {k: idx for idx, k in enumerate(uniq_keys, start=1)}

    lk_header = [fk_name, *lk_cols]
    lk_rows = [[str(key_to_id[k]), *k] for k in uniq_keys]
    fact_header = [*fact_cols, fk_name]
    fact_rows = [[*(r[i] for i in fact_idx), str(key_to_id[tuple(r[j] for j in lk_idx)])] for r in data_rows]

    # Verify exact lossless join reconstruction
    lookup_text = _format_csv(lk_header, lk_rows)
    fact_text = _format_csv(fact_header, fact_rows)
    if _parse_csv(lookup_text) != [lk_header, *lk_rows] or _parse_csv(fact_text) != [fact_header, *fact_rows]:
        return _err(tid, "invalid", "LOSSY_DECOMPOSITION")
    id_to_lk = {str(key_to_id[k]): k for k in uniq_keys}
    rebuilt: list[list[str]] = []
    for fr in fact_rows:
        lk_vals = id_to_lk[fr[-1]]
        row_map = {fact_cols[i]: fr[i] for i in range(len(fact_cols))}
        for i, col in enumerate(lk_cols):
            row_map[col] = lk_vals[i]
        rebuilt.append([row_map[h] for h in header])
    if rebuilt != data_rows:
        return _err(tid, "invalid", "LOSSY_DECOMPOSITION")

    return {
        "fact_csv": fact_text,
        "fact_row_count": len(fact_rows),
        "fk_name": fk_name,
        "lookup_csv": lookup_text,
        "lookup_row_count": len(lk_rows),
        "lossless_verified": True,
        "status": "valid",
        "task_id": tid,
    }


# std-data-missingness-mcar-matrix
def _t_missingness(raw: str) -> dict[str, Any]:
    tid = "std-data-missingness-mcar-matrix"
    sp = _sloads(raw).get("missingness_audit")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    csv_text = sp.get("csv_text")
    sent_raw = sp.get("sentinels")
    if csv_text is None or (isinstance(csv_text, str) and not csv_text.strip()):
        return _err(tid, "needs_more_data", "EMPTY_CSV")
    if not isinstance(csv_text, str):
        return _err(tid, "invalid", "BAD_CSV")
    if sent_raw is None:
        sent_set = {s.strip().lower() for s in _DEFAULT_SENTINELS}
    else:
        if not isinstance(sent_raw, list) or not all(isinstance(x, str) for x in sent_raw):
            return _err(tid, "invalid", "BAD_SENTINELS")
        sent_set = {""} | {x.strip().lower() for x in sent_raw}

    try:
        rows = _parse_csv(csv_text)
    except (ValueError, csv.Error):
        return _err(tid, "invalid", "BAD_CSV")
    if len(rows) < 2:
        return _err(tid, "needs_more_data", "EMPTY_CSV")
    header = [h.strip() for h in rows[0]]
    if not header or any(not h for h in header) or len(set(header)) != len(header):
        return _err(tid, "invalid", "BAD_CSV")
    data = rows[1:]
    for r in data:
        if len(r) != len(header):
            return _err(tid, "invalid", "BAD_CSV")

    n_rows = len(data)
    if len(header) > 256:
        return _err(tid, "invalid", "BAD_CSV")
    n_cols = len(header)
    col_masks: dict[str, list[int]] = {h: [] for h in header}
    hist: dict[int, int] = {}
    total_missing = 0
    for r in data:
        row_miss = 0
        for h, cell in zip(header, r):
            is_m = 1 if cell.strip().lower() in sent_set else 0
            col_masks[h].append(is_m)
            row_miss += is_m
        total_missing += row_miss
        hist[row_miss] = hist.get(row_miss, 0) + 1

    per_col: dict[str, dict[str, Any]] = {}
    for h in sorted(header):
        mc = sum(col_masks[h])
        per_col[h] = {"missing_count": mc, "missing_rate": round(mc / n_rows, 6)}

    pairs: list[dict[str, Any]] = []
    sorted_cols = sorted(header)
    for i in range(len(sorted_cols)):
        for j in range(i + 1, len(sorted_cols)):
            ca, cb = sorted_cols[i], sorted_cols[j]
            ma, mb = col_masks[ca], col_masks[cb]
            n11 = sum(1 for a, b in zip(ma, mb) if a == 1 and b == 1)
            if n11 == 0:
                continue
            n10 = sum(1 for a, b in zip(ma, mb) if a == 1 and b == 0)
            n01 = sum(1 for a, b in zip(ma, mb) if a == 0 and b == 1)
            n00 = n_rows - n11 - n10 - n01
            jaccard = round(n11 / (n11 + n10 + n01), 6)
            denom = math.sqrt((n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00))
            phi = round((n11 * n00 - n10 * n01) / denom, 6) if denom > 0.0 else None
            pairs.append(
                {
                    "both_missing": n11,
                    "col_a": ca,
                    "col_b": cb,
                    "jaccard": jaccard,
                    "phi": phi,
                }
            )
    pairs.sort(key=lambda p: (-p["both_missing"], p["col_a"], p["col_b"]))
    hist_out = {str(k): hist[k] for k in sorted(hist)}
    return {
        "co_missing_pairs": pairs,
        "col_count": n_cols,
        "complete_rows": hist.get(0, 0),
        "per_column": per_col,
        "row_count": n_rows,
        "row_missing_histogram": hist_out,
        "status": "valid",
        "task_id": tid,
        "total_missing_cells": total_missing,
    }


# std-junit-xml-test-summary (strict pure-Python XML parser)
def _unescape_xml(text: str) -> str | None:
    out: list[str] = []
    i, n = 0, len(text)
    named = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'"}
    while i < n:
        ch = text[i]
        if ch == "&":
            semi = text.find(";", i + 1)
            if semi == -1:
                return None
            ent = text[i + 1 : semi]
            if ent.startswith("#") and not re.fullmatch(r"#(?:x[0-9a-fA-F]+|[0-9]+)", ent):
                return None
            if ent in named:
                out.append(named[ent])
            elif ent.startswith("#x") or ent.startswith("#X"):
                try:
                    cp = int(ent[2:], 16)
                    if not _xml_char(cp):
                        return None
                    out.append(chr(cp))
                except ValueError:
                    return None
            elif ent.startswith("#"):
                try:
                    cp = int(ent[1:], 10)
                    if not _xml_char(cp):
                        return None
                    out.append(chr(cp))
                except ValueError:
                    return None
            else:
                return None
            i = semi + 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _parse_xml_root(src: str) -> dict[str, Any] | None:
    s = src.removeprefix("\ufeff")
    if any(not _xml_char(ord(ch)) for ch in s):
        return None
    if s.startswith("<?xml"):
        decl = re.match(r"""<\?xml[ \t\r\n]+version\s*=\s*(['"])1\.0\1(?:\s+encoding\s*=\s*(['"])[Uu][Tt][Ff]-8\2)?(?:\s+standalone\s*=\s*(['"])(?:yes|no)\3)?\s*\?>""", s)
        if not decl:
            return None
        s = s[decl.end():]
    i, n = 0, len(s)

    def _skip_ws_misc() -> bool:
        nonlocal i
        while i < n:
            while i < n and s[i] in " \t\r\n":
                i += 1
            if s.startswith("<!--", i):
                end = s.find("-->", i + 4)
                if end == -1 or "--" in s[i+4:end] or s[end-1] == "-":
                    return False
                i = end + 3
            else:
                break
        return True

    if not _skip_ws_misc():
        return None
    if i >= n or s[i] != "<" or s.startswith("</", i):
        return None

    stack: list[dict[str, Any]] = []
    root: dict[str, Any] | None = None

    while i < n:
        if not stack:
            if not _skip_ws_misc():
                return None
            if i >= n:
                break
            if root is not None:
                return None  # trailing content after root
        if s.startswith("<!--", i):
            end = s.find("-->", i + 4)
            if end == -1 or "--" in s[i+4:end] or s[end-1] == "-":
                return None
            i = end + 3
            continue
        if s.startswith("<![CDATA[", i):
            if not stack:
                return None
            end = s.find("]]>", i + 9)
            if end == -1:
                return None
            i = end + 3
            continue
        if s.startswith("</", i):
            if not stack:
                return None
            i += 2
            st = i
            while i < n and s[i] not in " \t\r\n>":
                i += 1
            cname = s[st:i]
            while i < n and s[i] in " \t\r\n":
                i += 1
            if i >= n or s[i] != ">":
                return None
            i += 1
            node = stack.pop()
            if node["tag"] != cname:
                return None
            continue
        if s[i] == "<":
            i += 1
            st = i
            while i < n and s[i] not in " \t\r\n/>":
                i += 1
            tag = s[st:i]
            if not tag or not _XML_NAME_RE.match(tag):
                return None
            attrs: dict[str, str] = {}
            self_close = False
            while i < n:
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n:
                    return None
                if s.startswith("/>", i):
                    self_close = True
                    i += 2
                    break
                if s[i] == ">":
                    i += 1
                    break
                if s[i-1] not in " \t\r\n":
                    return None
                ast = i
                while i < n and s[i] not in " \t\r\n=/>":
                    i += 1
                aname = s[ast:i]
                if not aname or not _XML_NAME_RE.match(aname) or aname in attrs:
                    return None
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n or s[i] != "=":
                    return None
                i += 1
                while i < n and s[i] in " \t\r\n":
                    i += 1
                if i >= n or s[i] not in ('"', "'"):
                    return None
                q = s[i]
                i += 1
                vst = i
                while i < n and s[i] != q:
                    if s[i] == "<":
                        return None
                    i += 1
                if i >= n:
                    return None
                val = _unescape_xml(s[vst:i])
                if val is None:
                    return None
                attrs[aname] = val
                i += 1
            elem: dict[str, Any] = {"tag": tag, "attrs": attrs, "children": []}
            if stack:
                stack[-1]["children"].append(elem)
            else:
                root = elem
            if not self_close:
                stack.append(elem)
            continue
        # Text content inside element
        if not stack:
            return None
        nxt = s.find("<", i)
        txt = s[i:] if nxt == -1 else s[i:nxt]
        if "]]>" in txt or _unescape_xml(txt) is None:
            return None
        i = n if nxt == -1 else nxt

    if stack or root is None:
        return None
    return root


def _parse_nn_int(val: str) -> int | None:
    t = val.strip()
    if not re.fullmatch(r"[0-9]{1,18}", t):
        return None
    return int(t)


def _t_junit_xml(raw: str) -> dict[str, Any]:
    tid = "std-junit-xml-test-summary"
    sp = _sloads(raw).get("junit_xml")
    if sp is None or sp == {}:
        return _err(tid, "needs_more_data", "MISSING_SPEC")
    if not isinstance(sp, dict):
        return _err(tid, "invalid", "BAD_SPEC")
    xml_text = sp.get("xml_text")
    if xml_text is None or (isinstance(xml_text, str) and not xml_text.strip()):
        return _err(tid, "needs_more_data", "EMPTY_XML")
    if not isinstance(xml_text, str):
        return _err(tid, "invalid", "BAD_XML")

    root = _parse_xml_root(xml_text)
    if root is None:
        return _err(tid, "invalid", "BAD_XML")
    if root["tag"] == "testsuite":
        suites = [root]
        root_attrs: dict[str, str] | None = None
    elif root["tag"] == "testsuites":
        if any(ch["tag"] != "testsuite" for ch in root["children"]):
            return _err(tid, "invalid", "BAD_JUNIT_STRUCTURE")
        suites = root["children"]
        if not suites:
            return _err(tid, "needs_more_data", "EMPTY_SUITES")
        root_attrs = root["attrs"]
    else:
        return _err(tid, "invalid", "BAD_JUNIT_ROOT")

    if not _valid_tree(root):
        return _err(tid, "invalid", "BAD_JUNIT_STRUCTURE")
    discrepancies: list[str] = []
    tot_tests = tot_fail = tot_err = tot_skip = 0
    tot_time = Decimal(0)
    tol = Decimal("0.001")

    for s_idx, suite in enumerate(suites):
        sname = suite["attrs"].get("name", f"suite_{s_idx}")
        t_cnt = f_cnt = e_cnt = k_cnt = 0
        s_time = Decimal(0)
        for ch in suite["children"]:
            if ch["tag"] != "testcase":
                continue
            t_cnt += 1
            if "time" in ch["attrs"]:
                dt = _dec(ch["attrs"]["time"])
                if dt is None or dt < 0:
                    return _err(tid, "invalid", "BAD_TIME_ATTR")
                s_time += dt
            for sub in ch["children"]:
                if sub["tag"] == "failure":
                    f_cnt += 1
                elif sub["tag"] == "error":
                    e_cnt += 1
                elif sub["tag"] == "skipped":
                    k_cnt += 1

        for attr, obs in (("tests", t_cnt), ("failures", f_cnt), ("errors", e_cnt), ("skipped", k_cnt)):
            if attr in suite["attrs"]:
                decl = _parse_nn_int(suite["attrs"][attr])
                if decl is None:
                    return _err(tid, "invalid", "BAD_COUNT_ATTR")
                if decl != obs:
                    discrepancies.append(f"suite:{sname}:{attr}_mismatch")
        if "time" in suite["attrs"]:
            decl_t = _dec(suite["attrs"]["time"])
            if decl_t is None or decl_t < 0:
                return _err(tid, "invalid", "BAD_TIME_ATTR")
            if abs(decl_t - s_time) > tol:
                discrepancies.append(f"suite:{sname}:time_mismatch")

        tot_tests += t_cnt
        tot_fail += f_cnt
        tot_err += e_cnt
        tot_skip += k_cnt
        tot_time += s_time

    if root_attrs is not None:
        for attr, obs in (("tests", tot_tests), ("failures", tot_fail), ("errors", tot_err), ("skipped", tot_skip)):
            if attr in root_attrs:
                decl = _parse_nn_int(root_attrs[attr])
                if decl is None:
                    return _err(tid, "invalid", "BAD_COUNT_ATTR")
                if decl != obs:
                    discrepancies.append(f"root:{attr}_mismatch")
        if "time" in root_attrs:
            decl_t = _dec(root_attrs["time"])
            if decl_t is None or decl_t < 0:
                return _err(tid, "invalid", "BAD_TIME_ATTR")
            if abs(decl_t - tot_time) > tol:
                discrepancies.append("root:time_mismatch")

    discrepancies.sort()
    return {
        "compliant": len(discrepancies) == 0,
        "discrepancies": discrepancies,
        "status": "valid",
        "suite_count": len(suites),
        "task_id": tid,
        "total_errors": tot_err,
        "total_failures": tot_fail,
        "total_skipped": tot_skip,
        "total_tests": tot_tests,
        "total_time_sec": _r6(tot_time),
    }


HANDLERS = {
    "std-time-series-resampling-agg": _t_ts_resample,
    "std-csv-lookup-normalization-3nf": _t_csv_3nf,
    "std-data-missingness-mcar-matrix": _t_missingness,
    "std-junit-xml-test-summary": _t_junit_xml,
}


def compute_for_input(tid: str, raw: str) -> dict[str, Any]:
    if not isinstance(tid, str) or tid not in HANDLERS:
        raise ValueError("unknown task")
    return HANDLERS[tid](raw)


def render(model_output: str) -> str:
    try:
        req = _sloads(model_output)
    except Exception as exc:
        raise ValueError("invalid request JSON") from exc
    if not isinstance(req, dict) or set(req.keys()) != {"task_id", "input"}:
        raise ValueError("request must have exact keys task_id and input")
    tid = req["task_id"]
    payload = req["input"]
    if not isinstance(tid, str) or tid not in TASK_SET:
        raise ValueError("unknown task_id")
    if not isinstance(payload, dict) or len(payload) != 1:
        raise ValueError("input must be a single-key JSON object")
    only_key = next(iter(payload.keys()))
    if KEY_TO_TASK.get(only_key) != tid:
        raise ValueError("task_id does not match input top-level key")
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    out = compute_for_input(tid, raw)
    return json.dumps(out, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    args = ap.parse_args(argv)
    text = Path(args.input).read_text(encoding="utf-8")
    try:
        print(render(text))
    except ValueError as exc:
        print(f"FIX: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
