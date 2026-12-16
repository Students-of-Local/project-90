#!/usr/bin/env python3
"""Deterministic pure-stdlib offline fixed-width CSV, WKT/GeoJSON, Git rebase autosquash & .mailmap engine for Suite 60."""

from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
import json
import math
import re
from pathlib import Path
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "fw_csv": "fixed-width-to-csv",
    "wkt_geo": "wkt-geojson-convert",
    "rebase_plan": "sw-git-rebase-todo-squash",
    "mailmap_gen": "sw-git-mailmap-dedupe",
}

TASK_TO_KEY: dict[str, str] = {v: k for k, v in KEY_TO_TASK.items()}


def _is_printable_ascii(s: str) -> bool:
    return all(32 <= ord(c) <= 126 for c in s)


# ---------------------------------------------------------------------------
# Task 1: fixed-width-to-csv (fw_csv)
# ---------------------------------------------------------------------------

COL_NAME_RE = re.compile(r"\A[A-Za-z_][A-Za-z0-9_-]{0,63}\Z", re.ASCII)
INT_VAL_RE = re.compile(r"\A([+-]?)([0-9]{1,18})\Z", re.ASCII)


def _fw_err(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "fixed-width-to-csv",
        "status": status,
        "row_count": 0,
        "record_min_width": 0,
        "headers": [],
        "records": [],
        "csv": None,
        "errors": sorted(set(errors)),
    }


def _format_csv_lossless(rows: list[list[str]]) -> str:
    out_lines: list[str] = []
    for r in rows:
        if len(r) == 1 and r[0] == "":
            out_lines.append('""')
            continue
        cells: list[str] = []
        for cell in r:
            if any(c in cell for c in (",", '"', "\r", "\n")):
                cells.append('"' + cell.replace('"', '""') + '"')
            else:
                cells.append(cell)
        out_lines.append(",".join(cells))
    return "\r\n".join(out_lines) + "\r\n"


def _parse_implied_decimal(raw_s: str, scale: int) -> str | None:
    m = INT_VAL_RE.fullmatch(raw_s)
    if not m:
        return None
    sign_ch, digits = m.group(1), m.group(2)
    if all(ch == "0" for ch in digits):
        return "0." + ("0" * scale)
    padded = digits.zfill(scale + 1)
    ip = padded[:-scale].lstrip("0") or "0"
    fp = padded[-scale:]
    sign = "-" if sign_ch == "-" else ""
    return f"{sign}{ip}.{fp}"


def _eval_fw_csv(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict) or set(spec.keys()) != {"columns", "raw_text"}:
        return _fw_err("needs_more_data", ["BAD_SPEC"])
    cols_raw, raw_text = spec["columns"], spec["raw_text"]
    if not isinstance(cols_raw, list) or not isinstance(raw_text, str):
        return _fw_err("needs_more_data", ["BAD_SPEC"])
    if not cols_raw or raw_text == "":
        return _fw_err("needs_more_data", ["EMPTY_INPUT"])
    if len(cols_raw) > 64 or len(raw_text) > 100000:
        return _fw_err("invalid", ["LIMIT_EXCEEDED"])
    if any(ord(c) > 126 or (ord(c) < 32 and c not in ("\n", "\r")) for c in raw_text):
        return _fw_err("invalid", ["NON_ASCII_CONTENT"])

    errs: list[str] = []
    seen_names: set[str] = set()
    cols: list[tuple[str, int, int, str, int]] = []
    for c in cols_raw:
        if not isinstance(c, dict) or set(c.keys()) != {"name", "start", "end", "type", "scale"}:
            errs.append("INVALID_COLUMN")
            continue
        nm, st, en, tp, sc = c["name"], c["start"], c["end"], c["type"], c["scale"]
        if not isinstance(nm, str) or not COL_NAME_RE.fullmatch(nm):
            errs.append("INVALID_COLUMN")
            continue
        if nm in seen_names:
            errs.append("DUPLICATE_COLUMN")
            continue
        if type(st) is not int or type(en) is not int or type(sc) is not int:
            errs.append("INVALID_COLUMN")
            continue
        if not (1 <= st <= en <= 4096):
            errs.append("INVALID_COLUMN")
            continue
        if tp in ("str", "int"):
            if sc != 0:
                errs.append("INVALID_COLUMN")
                continue
        elif tp == "implied_decimal":
            if not (1 <= sc <= 6):
                errs.append("INVALID_COLUMN")
                continue
        else:
            errs.append("INVALID_COLUMN")
            continue
        seen_names.add(nm)
        cols.append((nm, st, en, tp, sc))

    if errs:
        return _fw_err("invalid", errs)

    # Check non-overlapping spans
    by_start = sorted(cols, key=lambda x: (x[1], x[2]))
    for idx in range(1, len(by_start)):
        if by_start[idx - 1][2] >= by_start[idx][1]:
            return _fw_err("invalid", ["OVERLAPPING_COLUMNS"])

    min_width = max(en for _, _, en, _, _ in cols)
    norm = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = norm.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if not lines:
        return _fw_err("needs_more_data", ["EMPTY_INPUT"])
    if len(lines) > 1000:
        return _fw_err("invalid", ["LIMIT_EXCEEDED"])

    headers = [nm for nm, _, _, _, _ in cols]
    records: list[dict[str, Any]] = []
    csv_rows: list[list[str]] = [headers]

    for ln in lines:
        if len(ln) < min_width:
            return _fw_err("invalid", ["SHORT_RECORD"])
        rec: dict[str, Any] = {}
        row_cells: list[str] = []
        for nm, st, en, tp, sc in cols:
            sliced = ln[st - 1 : en].strip()
            if tp == "str":
                rec[nm] = sliced
                row_cells.append(sliced)
            elif tp == "int":
                mi = INT_VAL_RE.fullmatch(sliced)
                if not mi:
                    return _fw_err("invalid", ["INVALID_VALUE"])
                iv = int(sliced)
                rec[nm] = iv
                row_cells.append(str(iv))
            else:
                dv = _parse_implied_decimal(sliced, sc)
                if dv is None:
                    return _fw_err("invalid", ["INVALID_VALUE"])
                rec[nm] = dv
                row_cells.append(dv)
        records.append(rec)
        csv_rows.append(row_cells)

    return {
        "task_id": "fixed-width-to-csv",
        "status": "valid",
        "row_count": len(records),
        "record_min_width": min_width,
        "headers": headers,
        "records": records,
        "csv": _format_csv_lossless(csv_rows),
        "errors": [],
    }


# ---------------------------------------------------------------------------
# Task 2: wkt-geojson-convert (wkt_geo)
# ---------------------------------------------------------------------------

WKT_NUM_RE = re.compile(r"\A[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)\Z", re.ASCII)
EWKT_SRID_RE = re.compile(r"\ASRID=([0-9]{1,8});\s*(.+)\Z", re.ASCII | re.IGNORECASE | re.DOTALL)


def _wkt_err(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "wkt-geojson-convert",
        "status": status,
        "srid": None,
        "geometry_type": None,
        "vertex_count": 0,
        "geojson": None,
        "wkt": None,
        "errors": sorted(set(errors)),
    }


def _norm_coord_dec(d: Decimal, is_lon: bool) -> tuple[Decimal | None, int | float | None, str | None, str | None]:
    bound = Decimal(180) if is_lon else Decimal(90)
    if d < -bound or d > bound:
        return None, None, None, "COORDINATE_OUT_OF_RANGE"
    if d == 0:
        return Decimal(0), 0, "0", None
    with localcontext() as ctx:
        ctx.prec = max(100, len(d.as_tuple().digits) + 16)
        if d == d.to_integral_value():
            iv = int(d)
            return Decimal(iv), iv, str(iv), None
        norm = d.normalize()
        wkt_s = format(norm, "f")
    if len(wkt_s) > 32:
        return None, None, None, "INVALID_COORDINATE"
    fv = float(wkt_s)
    if not math.isfinite(fv) or Decimal(repr(fv)) != d:
        return None, None, None, "INVALID_COORDINATE"
    return norm, fv, wkt_s, None


def _parse_wkt_num(tok: str, is_lon: bool) -> tuple[Decimal | None, int | float | None, str | None, str | None]:
    if len(tok) > 32 or not WKT_NUM_RE.fullmatch(tok):
        return None, None, None, "INVALID_COORDINATE"
    try:
        d = Decimal(tok)
    except InvalidOperation:
        return None, None, None, "INVALID_COORDINATE"
    return _norm_coord_dec(d, is_lon)


def _parse_json_num(v: Any, is_lon: bool) -> tuple[Decimal | None, int | float | None, str | None, str | None]:
    if type(v) is bool or not isinstance(v, (int, float)):
        return None, None, None, "INVALID_COORDINATE"
    if isinstance(v, float) and not math.isfinite(v):
        return None, None, None, "INVALID_COORDINATE"
    try:
        d = Decimal(repr(v))
    except InvalidOperation:
        return None, None, None, "INVALID_COORDINATE"
    return _norm_coord_dec(d, is_lon)


def _tokenize_wkt(body: str) -> list[str] | None:
    toks: list[str] = []
    i, n = 0, len(body)
    while i < n:
        ch = body[i]
        if ch in (" ", "\t", "\n", "\r"):
            i += 1
        elif ch in ("(", ")", ","):
            toks.append(ch)
            i += 1
        else:
            j = i
            while j < n and body[j] not in (" ", "\t", "\n", "\r", "(", ")", ","):
                j += 1
            toks.append(body[i:j])
            i = j
    return toks


def _parse_wkt_coord_seq(toks: list[str], pos: int) -> tuple[list[tuple[Decimal, Decimal, int | float, int | float, str, str]] | None, int, str | None]:
    if pos >= len(toks) or toks[pos] != "(":
        return None, pos, "INVALID_WKT"
    pos += 1
    pts: list[tuple[Decimal, Decimal, int | float, int | float, str, str]] = []
    while True:
        if pos + 1 >= len(toks):
            return None, pos, "INVALID_WKT"
        tx, ty = toks[pos], toks[pos + 1]
        if tx in ("(", ")", ",") or ty in ("(", ")", ","):
            return None, pos, "INVALID_WKT"
        dx, jx, wx, ex = _parse_wkt_num(tx, True)
        if ex:
            return None, pos, ex
        dy, jy, wy, ey = _parse_wkt_num(ty, False)
        if ey:
            return None, pos, ey
        assert dx is not None and dy is not None and jx is not None and jy is not None and wx is not None and wy is not None
        pts.append((dx, dy, jx, jy, wx, wy))
        pos += 2
        if pos >= len(toks):
            return None, pos, "INVALID_WKT"
        if toks[pos] == ")":
            return pts, pos + 1, None
        if toks[pos] == ",":
            pos += 1
            continue
        return None, pos, "INVALID_COORDINATE"


def _check_ring(pts: list[tuple[Decimal, Decimal, int | float, int | float, str, str]]) -> str | None:
    if len(pts) < 4:
        return "INVALID_RING"
    if (pts[0][0], pts[0][1]) != (pts[-1][0], pts[-1][1]):
        return "UNCLOSED_RING"
    distinct = {(p[0], p[1]) for p in pts}
    if len(distinct) < 3:
        return "DEGENERATE_RING"
    # Exact shoelace twice-area using arbitrary-precision Fraction rejects all collinear / zero-area rings
    fpts = [(Fraction(p[0]), Fraction(p[1])) for p in pts]
    area2 = Fraction(0)
    for (x1, y1), (x2, y2) in zip(fpts, fpts[1:]):
        area2 += x1 * y2 - x2 * y1
    if area2 == 0:
        return "DEGENERATE_RING"
    return None


def _eval_wkt_geo(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict) or set(spec.keys()) != {"source_format", "payload"}:
        return _wkt_err("needs_more_data", ["BAD_SPEC"])
    fmt, payload = spec["source_format"], spec["payload"]
    if not isinstance(fmt, str):
        return _wkt_err("needs_more_data", ["BAD_SPEC"])
    if fmt == "wkt":
        if not isinstance(payload, str):
            return _wkt_err("needs_more_data", ["BAD_SPEC"])
        s = payload.strip()
        if not s:
            return _wkt_err("needs_more_data", ["EMPTY_GEOMETRY"])
        if len(payload) > 65536 or not _is_printable_ascii(payload.replace("\n", " ").replace("\r", " ").replace("\t", " ")):
            return _wkt_err("invalid", ["INVALID_WKT"])

        m_srid = EWKT_SRID_RE.fullmatch(s)
        if m_srid:
            if int(m_srid.group(1)) != 4326:
                return _wkt_err("invalid", ["UNSUPPORTED_SRID"])
            s = m_srid.group(2).strip()

        toks = _tokenize_wkt(s)
        if not toks or len(toks) < 2:
            return _wkt_err("invalid", ["INVALID_WKT"])
        gtype_up = toks[0].upper()
        if toks[1].upper() == "EMPTY":
            return _wkt_err("invalid", ["EMPTY_GEOMETRY"])

        if gtype_up == "POINT":
            pts, pos, err = _parse_wkt_coord_seq(toks, 1)
            if err or pts is None or pos != len(toks) or len(pts) != 1:
                return _wkt_err("invalid", [err or "INVALID_GEOMETRY"])
            p = pts[0]
            return {
                "task_id": "wkt-geojson-convert",
                "status": "valid",
                "srid": 4326,
                "geometry_type": "Point",
                "vertex_count": 1,
                "geojson": {"type": "Point", "coordinates": [p[2], p[3]]},
                "wkt": f"POINT ({p[4]} {p[5]})",
                "errors": [],
            }
        if gtype_up == "LINESTRING":
            pts, pos, err = _parse_wkt_coord_seq(toks, 1)
            if err or pts is None or pos != len(toks):
                return _wkt_err("invalid", [err or "INVALID_WKT"])
            if len(pts) < 2:
                return _wkt_err("invalid", ["INVALID_GEOMETRY"])
            return {
                "task_id": "wkt-geojson-convert",
                "status": "valid",
                "srid": 4326,
                "geometry_type": "LineString",
                "vertex_count": len(pts),
                "geojson": {"type": "LineString", "coordinates": [[p[2], p[3]] for p in pts]},
                "wkt": "LINESTRING (" + ", ".join(f"{p[4]} {p[5]}" for p in pts) + ")",
                "errors": [],
            }
        if gtype_up == "POLYGON":
            if toks[1] != "(":
                return _wkt_err("invalid", ["INVALID_WKT"])
            pos = 2
            rings = []
            while True:
                pts, pos, err = _parse_wkt_coord_seq(toks, pos)
                if err or pts is None:
                    return _wkt_err("invalid", [err or "INVALID_WKT"])
                rerr = _check_ring(pts)
                if rerr:
                    return _wkt_err("invalid", [rerr])
                rings.append(pts)
                if pos >= len(toks):
                    return _wkt_err("invalid", ["INVALID_WKT"])
                if toks[pos] == ")":
                    pos += 1
                    break
                if toks[pos] == ",":
                    pos += 1
                    continue
                return _wkt_err("invalid", ["INVALID_WKT"])
            if pos != len(toks):
                return _wkt_err("invalid", ["INVALID_WKT"])
            vcount = sum(len(r) for r in rings)
            gj = {"type": "Polygon", "coordinates": [[[p[2], p[3]] for p in r] for r in rings]}
            wkt = "POLYGON (" + ", ".join("(" + ", ".join(f"{p[4]} {p[5]}" for p in r) + ")" for r in rings) + ")"
            return {
                "task_id": "wkt-geojson-convert",
                "status": "valid",
                "srid": 4326,
                "geometry_type": "Polygon",
                "vertex_count": vcount,
                "geojson": gj,
                "wkt": wkt,
                "errors": [],
            }
        if gtype_up == "MULTIPOLYGON":
            if toks[1] != "(":
                return _wkt_err("invalid", ["INVALID_WKT"])
            pos = 2
            polys = []
            while True:
                if pos >= len(toks) or toks[pos] != "(":
                    return _wkt_err("invalid", ["INVALID_WKT"])
                pos += 1
                rings = []
                while True:
                    pts, pos, err = _parse_wkt_coord_seq(toks, pos)
                    if err or pts is None:
                        return _wkt_err("invalid", [err or "INVALID_WKT"])
                    rerr = _check_ring(pts)
                    if rerr:
                        return _wkt_err("invalid", [rerr])
                    rings.append(pts)
                    if pos >= len(toks):
                        return _wkt_err("invalid", ["INVALID_WKT"])
                    if toks[pos] == ")":
                        pos += 1
                        break
                    if toks[pos] == ",":
                        pos += 1
                        continue
                    return _wkt_err("invalid", ["INVALID_WKT"])
                polys.append(rings)
                if pos >= len(toks):
                    return _wkt_err("invalid", ["INVALID_WKT"])
                if toks[pos] == ")":
                    pos += 1
                    break
                if toks[pos] == ",":
                    pos += 1
                    continue
                return _wkt_err("invalid", ["INVALID_WKT"])
            if pos != len(toks):
                return _wkt_err("invalid", ["INVALID_WKT"])
            vcount = sum(len(r) for poly in polys for r in poly)
            gj = {"type": "MultiPolygon", "coordinates": [[[[p[2], p[3]] for p in r] for r in poly] for poly in polys]}
            wkt = "MULTIPOLYGON (" + ", ".join(
                "(" + ", ".join("(" + ", ".join(f"{p[4]} {p[5]}" for p in r) + ")" for r in poly) + ")"
                for poly in polys
            ) + ")"
            return {
                "task_id": "wkt-geojson-convert",
                "status": "valid",
                "srid": 4326,
                "geometry_type": "MultiPolygon",
                "vertex_count": vcount,
                "geojson": gj,
                "wkt": wkt,
                "errors": [],
            }
        return _wkt_err("invalid", ["UNSUPPORTED_GEOMETRY_TYPE"])

    if fmt == "geojson":
        if not isinstance(payload, dict):
            return _wkt_err("needs_more_data", ["BAD_SPEC"])
        if not payload:
            return _wkt_err("needs_more_data", ["EMPTY_GEOMETRY"])
        if set(payload.keys()) != {"type", "coordinates"}:
            return _wkt_err("invalid", ["INVALID_GEOMETRY"])
        gt, coords = payload["type"], payload["coordinates"]
        if not isinstance(gt, str) or not isinstance(coords, list):
            return _wkt_err("invalid", ["INVALID_GEOMETRY"])

        def _parse_pt(raw_pt: Any) -> tuple[tuple[Decimal, Decimal, int | float, int | float, str, str] | None, str | None]:
            if not isinstance(raw_pt, list) or len(raw_pt) != 2:
                return None, "INVALID_COORDINATE"
            dx, jx, wx, ex = _parse_json_num(raw_pt[0], True)
            if ex:
                return None, ex
            dy, jy, wy, ey = _parse_json_num(raw_pt[1], False)
            if ey:
                return None, ey
            assert dx is not None and dy is not None and jx is not None and jy is not None and wx is not None and wy is not None
            return (dx, dy, jx, jy, wx, wy), None

        if gt == "Point":
            pt, err = _parse_pt(coords)
            if err or pt is None:
                return _wkt_err("invalid", [err or "INVALID_GEOMETRY"])
            return {
                "task_id": "wkt-geojson-convert",
                "status": "valid",
                "srid": 4326,
                "geometry_type": "Point",
                "vertex_count": 1,
                "geojson": {"type": "Point", "coordinates": [pt[2], pt[3]]},
                "wkt": f"POINT ({pt[4]} {pt[5]})",
                "errors": [],
            }
        if gt == "LineString":
            if len(coords) < 2:
                return _wkt_err("invalid", ["INVALID_GEOMETRY"])
            pts = []
            for rp in coords:
                pt, err = _parse_pt(rp)
                if err or pt is None:
                    return _wkt_err("invalid", [err or "INVALID_GEOMETRY"])
                pts.append(pt)
            return {
                "task_id": "wkt-geojson-convert",
                "status": "valid",
                "srid": 4326,
                "geometry_type": "LineString",
                "vertex_count": len(pts),
                "geojson": {"type": "LineString", "coordinates": [[p[2], p[3]] for p in pts]},
                "wkt": "LINESTRING (" + ", ".join(f"{p[4]} {p[5]}" for p in pts) + ")",
                "errors": [],
            }
        if gt == "Polygon":
            if not coords:
                return _wkt_err("invalid", ["EMPTY_GEOMETRY"])
            rings = []
            for rr in coords:
                if not isinstance(rr, list):
                    return _wkt_err("invalid", ["INVALID_RING"])
                pts = []
                for rp in rr:
                    pt, err = _parse_pt(rp)
                    if err or pt is None:
                        return _wkt_err("invalid", [err or "INVALID_COORDINATE"])
                    pts.append(pt)
                rerr = _check_ring(pts)
                if rerr:
                    return _wkt_err("invalid", [rerr])
                rings.append(pts)
            vcount = sum(len(r) for r in rings)
            gj = {"type": "Polygon", "coordinates": [[[p[2], p[3]] for p in r] for r in rings]}
            wkt = "POLYGON (" + ", ".join("(" + ", ".join(f"{p[4]} {p[5]}" for p in r) + ")" for r in rings) + ")"
            return {
                "task_id": "wkt-geojson-convert",
                "status": "valid",
                "srid": 4326,
                "geometry_type": "Polygon",
                "vertex_count": vcount,
                "geojson": gj,
                "wkt": wkt,
                "errors": [],
            }
        if gt == "MultiPolygon":
            if not coords:
                return _wkt_err("invalid", ["EMPTY_GEOMETRY"])
            polys = []
            for rpoly in coords:
                if not isinstance(rpoly, list) or not rpoly:
                    return _wkt_err("invalid", ["INVALID_GEOMETRY"])
                rings = []
                for rr in rpoly:
                    if not isinstance(rr, list):
                        return _wkt_err("invalid", ["INVALID_RING"])
                    pts = []
                    for rp in rr:
                        pt, err = _parse_pt(rp)
                        if err or pt is None:
                            return _wkt_err("invalid", [err or "INVALID_COORDINATE"])
                        pts.append(pt)
                    rerr = _check_ring(pts)
                    if rerr:
                        return _wkt_err("invalid", [rerr])
                    rings.append(pts)
                polys.append(rings)
            vcount = sum(len(r) for poly in polys for r in poly)
            gj = {"type": "MultiPolygon", "coordinates": [[[[p[2], p[3]] for p in r] for r in poly] for poly in polys]}
            wkt = "MULTIPOLYGON (" + ", ".join(
                "(" + ", ".join("(" + ", ".join(f"{p[4]} {p[5]}" for p in r) + ")" for r in poly) + ")"
                for poly in polys
            ) + ")"
            return {
                "task_id": "wkt-geojson-convert",
                "status": "valid",
                "srid": 4326,
                "geometry_type": "MultiPolygon",
                "vertex_count": vcount,
                "geojson": gj,
                "wkt": wkt,
                "errors": [],
            }
        return _wkt_err("invalid", ["UNSUPPORTED_GEOMETRY_TYPE"])

    return _wkt_err("invalid", ["INVALID_FORMAT"])


# ---------------------------------------------------------------------------
# Task 3: sw-git-rebase-todo-squash (rebase_plan)
# ---------------------------------------------------------------------------

SHA_RE = re.compile(r"\A[0-9a-f]{7,40}\Z", re.ASCII)


def _rebase_err(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "sw-git-rebase-todo-squash",
        "status": status,
        "commit_count": 0,
        "reordered_count": 0,
        "orphan_autosquash_shas": [],
        "todo_entries": [],
        "todo_text": None,
        "errors": sorted(set(errors)),
    }


def _eval_rebase_plan(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict) or set(spec.keys()) != {"commits"}:
        return _rebase_err("needs_more_data", ["BAD_SPEC"])
    commits_raw = spec["commits"]
    if not isinstance(commits_raw, list):
        return _rebase_err("needs_more_data", ["BAD_SPEC"])
    if not commits_raw:
        return _rebase_err("needs_more_data", ["EMPTY_COMMITS"])
    if len(commits_raw) > 256:
        return _rebase_err("invalid", ["LIMIT_EXCEEDED"])

    errs: list[str] = []
    seen_shas: set[str] = set()
    commits: list[tuple[str, str]] = []
    for c in commits_raw:
        if not isinstance(c, dict) or set(c.keys()) != {"sha", "subject"}:
            errs.append("INVALID_COMMIT")
            continue
        sha, subj = c["sha"], c["subject"]
        if not isinstance(sha, str) or not SHA_RE.fullmatch(sha):
            errs.append("INVALID_SHA")
            continue
        if sha in seen_shas:
            errs.append("DUPLICATE_SHA")
            continue
        if not isinstance(subj, str) or not subj.strip() or len(subj) > 200 or not _is_printable_ascii(subj):
            errs.append("INVALID_COMMIT")
            continue
        s_clean = subj.strip()
        if s_clean in ("fixup!", "squash!"):
            errs.append("INVALID_AUTOSQUASH")
            continue
        seen_shas.add(sha)
        commits.append((sha, s_clean))

    if errs:
        return _rebase_err("invalid", errs)

    # Each base group is [base_pick_entry, attached_autosquash...]
    groups: list[list[dict[str, str]]] = []
    orphans: list[str] = []
    reordered = 0

    for sha, subj in commits:
        action: str | None = None
        needle = ""
        if subj.startswith("fixup! "):
            action = "fixup"
            needle = subj[7:].strip()
        elif subj.startswith("squash! "):
            action = "squash"
            needle = subj[8:].strip()
        if action is not None:
            # Repeatedly strip nested fixup!/squash! prefixes like git sequencer.c
            while needle.startswith("fixup! ") or needle.startswith("squash! "):
                needle = needle[7:].strip() if needle.startswith("fixup! ") else needle[8:].strip()
            if not needle or needle in ("fixup!", "squash!"):
                return _rebase_err("invalid", ["INVALID_AUTOSQUASH"])
            target_idx = -1
            # 1. Exact subject match among earlier non-autosquash pick commits
            for gi, grp in enumerate(groups):
                b_sub = grp[0]["subject"]
                if not (b_sub.startswith("fixup! ") or b_sub.startswith("squash! ")) and b_sub == needle:
                    target_idx = gi
                    break
            # 2. Unique unambiguous SHA prefix match (ahead of partial subject prefix per git sequencer.c)
            if target_idx == -1 and SHA_RE.fullmatch(needle):
                sha_hits = [gi for gi, grp in enumerate(groups) if grp[0]["action"] == "pick" and grp[0]["sha"].startswith(needle)]
                if len(sha_hits) == 1:
                    target_idx = sha_hits[0]
            # 3. Prefix subject match among earlier non-autosquash pick commits
            if target_idx == -1:
                for gi, grp in enumerate(groups):
                    b_sub = grp[0]["subject"]
                    if not (b_sub.startswith("fixup! ") or b_sub.startswith("squash! ")) and b_sub.startswith(needle):
                        target_idx = gi
                        break
            if target_idx != -1:
                groups[target_idx].append({"action": action, "sha": sha, "subject": subj})
                reordered += 1
            else:
                orphans.append(sha)
                groups.append([{"action": "pick", "sha": sha, "subject": subj}])
        else:
            groups.append([{"action": "pick", "sha": sha, "subject": subj}])

    entries = [e for grp in groups for e in grp]
    todo_text = "\n".join(f"{e['action']} {e['sha']} {e['subject']}" for e in entries) + "\n"
    return {
        "task_id": "sw-git-rebase-todo-squash",
        "status": "valid",
        "commit_count": len(entries),
        "reordered_count": reordered,
        "orphan_autosquash_shas": orphans,
        "todo_entries": entries,
        "todo_text": todo_text,
        "errors": [],
    }


# ---------------------------------------------------------------------------
# Task 4: sw-git-mailmap-dedupe (mailmap_gen)
# ---------------------------------------------------------------------------

EMAIL_RE = re.compile(r"\A([A-Za-z0-9._%+-]{1,64})@([A-Za-z0-9.-]{1,190})\Z", re.ASCII)


def _mail_err(status: str, errors: list[str]) -> dict[str, Any]:
    return {
        "task_id": "sw-git-mailmap-dedupe",
        "status": status,
        "identity_count": 0,
        "entry_count": 0,
        "mailmap_lines": [],
        "mailmap_text": None,
        "errors": sorted(set(errors)),
    }


def _valid_person_name(s: Any) -> str | None:
    if not isinstance(s, str) or not s.strip() or len(s) > 100 or not _is_printable_ascii(s):
        return None
    if any(ch in s for ch in ("<", ">", "#")):
        return None
    return " ".join(s.split())


def _valid_email(s: Any) -> str | None:
    if not isinstance(s, str) or not _is_printable_ascii(s):
        return None
    st = s.strip()
    m = EMAIL_RE.fullmatch(st)
    if not m:
        return None
    loc, dom = m.group(1), m.group(2)
    if loc.startswith(".") or loc.endswith(".") or ".." in loc:
        return None
    lbs = dom.split(".")
    if len(lbs) < 2 or len(lbs[-1]) < 2 or not lbs[-1].isalpha():
        return None
    if not all(1 <= len(lb) <= 63 and not lb.startswith("-") and not lb.endswith("-") and all(c.isalnum() or c == "-" for c in lb) for lb in lbs):
        return None
    return st.lower()


def _eval_mailmap_gen(spec: Any) -> dict[str, Any]:
    if not isinstance(spec, dict) or set(spec.keys()) != {"identities"}:
        return _mail_err("needs_more_data", ["BAD_SPEC"])
    ids_raw = spec["identities"]
    if not isinstance(ids_raw, list):
        return _mail_err("needs_more_data", ["BAD_SPEC"])
    if not ids_raw:
        return _mail_err("needs_more_data", ["EMPTY_IDENTITIES"])
    if len(ids_raw) > 128:
        return _mail_err("invalid", ["LIMIT_EXCEEDED"])

    errs: list[str] = []
    # Map every lowercased email -> owning canonical_email to enforce zero collisions across distinct people
    email_owner: dict[str, str] = {}
    parsed_ids: list[tuple[str, str, list[tuple[str | None, str]]]] = []

    for item in ids_raw:
        if not isinstance(item, dict) or set(item.keys()) != {"canonical_name", "canonical_email", "aliases"}:
            errs.append("INVALID_IDENTITY")
            continue
        cname = _valid_person_name(item["canonical_name"])
        cemail = _valid_email(item["canonical_email"])
        aliases_raw = item["aliases"]
        if cname is None:
            errs.append("INVALID_NAME")
        if cemail is None:
            errs.append("INVALID_EMAIL")
        if not isinstance(aliases_raw, list) or len(aliases_raw) > 64:
            errs.append("INVALID_IDENTITY")
            continue
        if cname is None or cemail is None:
            continue
        if cemail in email_owner:
            errs.append("EMAIL_COLLISION" if email_owner[cemail] != cemail else "DUPLICATE_CANONICAL_EMAIL")
            continue
        email_owner[cemail] = cemail

        seen_al: set[tuple[str | None, str]] = set()
        al_clean: list[tuple[str | None, str]] = []
        for al in aliases_raw:
            if not isinstance(al, dict) or set(al.keys()) != {"name", "email"}:
                errs.append("INVALID_ALIAS")
                continue
            aname_raw, aemail_raw = al["name"], al["email"]
            if aname_raw is None:
                aname: str | None = None
            else:
                aname = _valid_person_name(aname_raw)
                if aname is None:
                    errs.append("INVALID_NAME")
                    continue
            aemail = _valid_email(aemail_raw)
            if aemail is None:
                errs.append("INVALID_EMAIL")
                continue
            if aemail in email_owner and email_owner[aemail] != cemail:
                errs.append("EMAIL_COLLISION")
                continue
            if aname == cname and aemail == cemail:
                errs.append("REDUNDANT_ALIAS")
                continue
            key_al = (aname, aemail)
            if key_al in seen_al:
                errs.append("DUPLICATE_ALIAS")
                continue
            seen_al.add(key_al)
            email_owner[aemail] = cemail
            al_clean.append(key_al)

        parsed_ids.append((cname, cemail, al_clean))

    if errs:
        return _mail_err("invalid", errs)

    lines: list[str] = []
    for cname, cemail, aliases in sorted(parsed_ids, key=lambda x: (x[1], x[0])):
        for aname, aemail in sorted(aliases, key=lambda x: (x[1], x[0] or "")):
            if aname is None:
                lines.append(f"{cname} <{cemail}> <{aemail}>")
            else:
                lines.append(f"{cname} <{cemail}> {aname} <{aemail}>")

    text = ("\n".join(lines) + "\n") if lines else ""
    return {
        "task_id": "sw-git-mailmap-dedupe",
        "status": "valid",
        "identity_count": len(parsed_ids),
        "entry_count": len(lines),
        "mailmap_lines": lines,
        "mailmap_text": text,
        "errors": [],
    }


# ---------------------------------------------------------------------------
# Dispatcher & CLI
# ---------------------------------------------------------------------------

def compute(task_id: str, raw_input: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw_input, dict) or len(raw_input) != 1:
        raise ValueError("input must be a single-key JSON object")
    key = TASK_TO_KEY.get(task_id)
    if key is None or key not in raw_input:
        raise ValueError("task_id does not match input key")
    spec = raw_input[key]
    if task_id == "fixed-width-to-csv":
        return _eval_fw_csv(spec)
    if task_id == "wkt-geojson-convert":
        return _eval_wkt_geo(spec)
    if task_id == "sw-git-rebase-todo-squash":
        return _eval_rebase_plan(spec)
    if task_id == "sw-git-mailmap-dedupe":
        return _eval_mailmap_gen(spec)
    raise ValueError("unknown task_id")


def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("Duplicate JSON key in response; keep only one copy of each field.")
        out[k] = v
    return out


def _loads_strict(text: str) -> Any:
    def _bad_const(c: str) -> Any:
        raise ValueError(f"Unsupported JSON constant {c!r}.")
    def _strict_float(s: str) -> float:
        v = float(s)
        if not math.isfinite(v):
            raise ValueError("Non-finite float literal.")
        return v
    try:
        return json.loads(text, object_pairs_hook=_no_dup_pairs, parse_constant=_bad_const, parse_float=_strict_float)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Return one compact single-line JSON object with keys task_id and input.") from exc


def render(text: str) -> str:
    envelope = _loads_strict(text)
    if not isinstance(envelope, dict) or set(envelope.keys()) != {"task_id", "input"}:
        raise ValueError("Return one JSON object with only task_id and input.")
    task_id = envelope.get("task_id")
    inp = envelope.get("input")
    if not isinstance(task_id, str) or task_id not in TASK_TO_KEY:
        raise ValueError("Set task_id to the exact value from the routing table.")
    if not isinstance(inp, dict) or len(inp) != 1 or TASK_TO_KEY[task_id] not in inp:
        raise ValueError("Copy the supplied single-key object into input unchanged and match task_id.")
    result = compute(task_id, inp)
    return json.dumps(result, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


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
