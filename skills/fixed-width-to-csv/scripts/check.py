#!/usr/bin/env python3
"""Independent strict runtime and grade checker for Suite 60."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal, InvalidOperation, localcontext
import io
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

UNIFORM_RUNTIME_FIX = (
    "FIX: Output does not match the required task_id or exact deterministic result "
    "for the supplied input. Copy the supplied single-key object into input verbatim, "
    "keep empty strings/lists/objects intact, and match task_id from the routing table."
)


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("dup")
        d[k] = v
    return d


def _loads_strict(text: str) -> Any:
    def _bad(c: str) -> Any:
        raise ValueError(c)
    def _finite(s: str) -> float:
        v = float(s)
        if not math.isfinite(v):
            raise ValueError("nonfinite")
        return v
    try:
        return json.loads(text, object_pairs_hook=_no_dup, parse_constant=_bad, parse_float=_finite)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("bad json") from exc


def _eq_typed(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq_typed(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq_typed(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_ok(s: str) -> bool:
    return all(32 <= ord(c) <= 126 for c in s)


# ---------------------------------------------------------------------------
# Independent Task 1 verifier: fixed-width-to-csv (with stdlib csv.reader proof)
# ---------------------------------------------------------------------------

def _ver_fw(spec: Any, out: dict[str, Any]) -> bool:
    tid = "fixed-width-to-csv"
    def err_obj(st: str, es: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": st, "row_count": 0, "record_min_width": 0, "headers": [], "records": [], "csv": None, "errors": sorted(set(es))}

    if not isinstance(spec, dict) or set(spec) != {"columns", "raw_text"} or not isinstance(spec["columns"], list) or not isinstance(spec["raw_text"], str):
        return _eq_typed(out, err_obj("needs_more_data", ["BAD_SPEC"]))
    cols_in, raw = spec["columns"], spec["raw_text"]
    if not cols_in or raw == "":
        return _eq_typed(out, err_obj("needs_more_data", ["EMPTY_INPUT"]))
    if len(cols_in) > 64 or len(raw) > 100000:
        return _eq_typed(out, err_obj("invalid", ["LIMIT_EXCEEDED"]))
    if any(ord(c) > 126 or (ord(c) < 32 and c not in ("\n", "\r")) for c in raw):
        return _eq_typed(out, err_obj("invalid", ["NON_ASCII_CONTENT"]))

    es: set[str] = set()
    names: set[str] = set()
    cols: list[tuple[str, int, int, str, int]] = []
    for c in cols_in:
        if not isinstance(c, dict) or set(c) != {"name", "start", "end", "type", "scale"}:
            es.add("INVALID_COLUMN")
            continue
        nm, st, en, tp, sc = c["name"], c["start"], c["end"], c["type"], c["scale"]
        if not isinstance(nm, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,63}", nm, re.ASCII):
            es.add("INVALID_COLUMN")
            continue
        if nm in names:
            es.add("DUPLICATE_COLUMN")
            continue
        if type(st) is not int or type(en) is not int or type(sc) is not int or not (1 <= st <= en <= 4096):
            es.add("INVALID_COLUMN")
            continue
        if tp in ("str", "int"):
            if sc != 0:
                es.add("INVALID_COLUMN")
                continue
        elif tp == "implied_decimal":
            if not (1 <= sc <= 6):
                es.add("INVALID_COLUMN")
                continue
        else:
            es.add("INVALID_COLUMN")
            continue
        names.add(nm)
        cols.append((nm, st, en, tp, sc))
    if es:
        return _eq_typed(out, err_obj("invalid", list(es)))

    occupied: set[int] = set()
    for _, st, en, _, _ in cols:
        for pos in range(st, en + 1):
            if pos in occupied:
                return _eq_typed(out, err_obj("invalid", ["OVERLAPPING_COLUMNS"]))
            occupied.add(pos)

    min_w = max(en for _, _, en, _, _ in cols)
    lns = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lns and lns[-1] == "":
        lns = lns[:-1]
    if not lns:
        return _eq_typed(out, err_obj("needs_more_data", ["EMPTY_INPUT"]))
    if len(lns) > 1000:
        return _eq_typed(out, err_obj("invalid", ["LIMIT_EXCEEDED"]))

    hdrs = [c[0] for c in cols]
    recs: list[dict[str, Any]] = []
    expected_rows: list[list[str]] = [hdrs]
    int_rx = re.compile(r"([+-]?)([0-9]{1,18})", re.ASCII)

    for ln in lns:
        if len(ln) < min_w:
            return _eq_typed(out, err_obj("invalid", ["SHORT_RECORD"]))
        rec: dict[str, Any] = {}
        r_cells: list[str] = []
        for nm, st, en, tp, sc in cols:
            s = ln[st - 1 : en].strip()
            if tp == "str":
                rec[nm] = s
                r_cells.append(s)
            elif tp == "int":
                if not int_rx.fullmatch(s):
                    return _eq_typed(out, err_obj("invalid", ["INVALID_VALUE"]))
                iv = int(s)
                rec[nm] = iv
                r_cells.append(str(iv))
            else:
                m = int_rx.fullmatch(s)
                if not m:
                    return _eq_typed(out, err_obj("invalid", ["INVALID_VALUE"]))
                iv = int(s)
                # Independent Decimal scaling by 10^-scale
                q = Decimal(iv).scaleb(-sc)
                ds = format(q, f".{sc}f")
                if ds.startswith("-0.") and set(ds[3:]) == {"0"}:
                    ds = ds[1:]
                rec[nm] = ds
                r_cells.append(ds)
        recs.append(rec)
        expected_rows.append(r_cells)

    # Independent CSV round-trip proof via stdlib csv.reader(strict=True)
    cand_csv = out.get("csv")
    if not isinstance(cand_csv, str) or not cand_csv.endswith("\r\n") or "\r" in cand_csv.replace("\r\n", ""):
        return False
    try:
        parsed_rows = list(csv.reader(io.StringIO(cand_csv, newline=""), strict=True))
    except csv.Error:
        return False
    if parsed_rows != expected_rows:
        return False

    csv_parts: list[str] = []
    for row in expected_rows:
        if len(row) == 1 and row[0] == "":
            csv_parts.append('""\r\n')
        else:
            b = io.StringIO()
            csv.writer(b, delimiter=",", quotechar='"', quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n", doublequote=True).writerow(row)
            csv_parts.append(b.getvalue())

    return _eq_typed(out, {
        "task_id": tid,
        "status": "valid",
        "row_count": len(recs),
        "record_min_width": min_w,
        "headers": hdrs,
        "records": recs,
        "csv": "".join(csv_parts),
        "errors": [],
    })


# ---------------------------------------------------------------------------
# Independent Task 2 verifier: wkt-geojson-convert (full round-trip vertex proof)
# ---------------------------------------------------------------------------

def _norm_dec(d: Decimal, is_lon: bool) -> tuple[Decimal, int | float, str] | tuple[None, None, str]:
    lim = Decimal(180) if is_lon else Decimal(90)
    if d < -lim or d > lim:
        return None, None, "COORDINATE_OUT_OF_RANGE"
    if d == 0:
        return Decimal(0), 0, "0"
    with localcontext() as ctx:
        ctx.prec = max(100, len(d.as_tuple().digits) + 16)
        if d == d.to_integral_value():
            iv = int(d)
            return Decimal(iv), iv, str(iv)
        nd = d.normalize()
        ws = format(nd, "f")
    if len(ws) > 32:
        return None, None, "INVALID_COORDINATE"
    fv = float(ws)
    if not math.isfinite(fv) or Decimal(repr(fv)) != d:
        return None, None, "INVALID_COORDINATE"
    return nd, fv, ws


def _ring_area_nonzero(pts: list[tuple[Decimal, Decimal]]) -> bool:
    """Exact integer-ratio shoelace check (independent of Fraction/float)."""
    num_sum = 0
    den_prod = 1
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        x1n, x1d = x1.as_integer_ratio()
        y1n, y1d = y1.as_integer_ratio()
        x2n, x2d = x2.as_integer_ratio()
        y2n, y2d = y2.as_integer_ratio()
        tn = x1n * y2n * x2d * y1d - x2n * y1n * x1d * y2d
        td = x1d * y2d * x2d * y1d
        num_sum = num_sum * td + tn * den_prod
        den_prod *= td
        g = math.gcd(num_sum, den_prod)
        if g > 1:
            num_sum //= g
            den_prod //= g
    return num_sum != 0


def _parse_wkt_indep(text: str) -> tuple[str | None, Any, Any, int, str | None]:
    """Independent WKT/EWKT parser returning (geom_type, dec_coords, json_coords, vcount, err)."""
    s = text.strip()
    m_sr = re.fullmatch(r"SRID=([0-9]{1,8});\s*(.+)", s, re.ASCII | re.IGNORECASE | re.DOTALL)
    if m_sr:
        if int(m_sr.group(1)) != 4326:
            return None, None, None, 0, "UNSUPPORTED_SRID"
        s = m_sr.group(2).strip()
    toks = re.findall(r"[(),]|[^\s(),]+", s)
    if len(toks) < 2:
        return None, None, None, 0, "INVALID_WKT"
    kind = toks[0].upper()
    if toks[1].upper() == "EMPTY":
        return None, None, None, 0, "EMPTY_GEOMETRY"
    pos = 1

    def _read_seq() -> tuple[list[tuple[Decimal, Decimal]] | None, list[list[int | float]] | None, str | None]:
        nonlocal pos
        if pos >= len(toks) or toks[pos] != "(":
            return None, None, "INVALID_WKT"
        pos += 1
        dpts: list[tuple[Decimal, Decimal]] = []
        jpts: list[list[int | float]] = []
        num_rx = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)", re.ASCII)
        while True:
            if pos + 1 >= len(toks):
                return None, None, "INVALID_WKT"
            tx, ty = toks[pos], toks[pos + 1]
            if tx in ("(", ")", ",") or ty in ("(", ")", ","):
                return None, None, "INVALID_WKT"
            if len(tx) > 32 or not num_rx.fullmatch(tx) or len(ty) > 32 or not num_rx.fullmatch(ty):
                return None, None, "INVALID_COORDINATE"
            try:
                dx0, dy0 = Decimal(tx), Decimal(ty)
            except InvalidOperation:
                return None, None, "INVALID_COORDINATE"
            dx, jx, ex = _norm_dec(dx0, True)
            if dx is None:
                return None, None, ex
            dy, jy, ey = _norm_dec(dy0, False)
            if dy is None:
                return None, None, ey
            assert jx is not None and jy is not None
            dpts.append((dx, dy))
            jpts.append([jx, jy])
            pos += 2
            if pos >= len(toks):
                return None, None, "INVALID_WKT"
            if toks[pos] == ")":
                pos += 1
                return dpts, jpts, None
            if toks[pos] == ",":
                pos += 1
                continue
            return None, None, "INVALID_COORDINATE"

    def _ring_err(dp: list[tuple[Decimal, Decimal]]) -> str | None:
        if len(dp) < 4:
            return "INVALID_RING"
        if dp[0] != dp[-1]:
            return "UNCLOSED_RING"
        if len(set(dp)) < 3 or not _ring_area_nonzero(dp):
            return "DEGENERATE_RING"
        return None

    if kind == "POINT":
        dp, jp, err = _read_seq()
        if err or dp is None or jp is None or pos != len(toks) or len(dp) != 1:
            return None, None, None, 0, err or "INVALID_GEOMETRY"
        return "Point", dp[0], jp[0], 1, None
    if kind == "LINESTRING":
        dp, jp, err = _read_seq()
        if err or dp is None or jp is None or pos != len(toks):
            return None, None, None, 0, err or "INVALID_WKT"
        if len(dp) < 2:
            return None, None, None, 0, "INVALID_GEOMETRY"
        return "LineString", dp, jp, len(dp), None
    if kind == "POLYGON":
        if toks[pos] != "(":
            return None, None, None, 0, "INVALID_WKT"
        pos += 1
        d_rings, j_rings = [], []
        while True:
            dp, jp, err = _read_seq()
            if err or dp is None or jp is None:
                return None, None, None, 0, err or "INVALID_WKT"
            re_err = _ring_err(dp)
            if re_err:
                return None, None, None, 0, re_err
            d_rings.append(dp)
            j_rings.append(jp)
            if pos >= len(toks):
                return None, None, None, 0, "INVALID_WKT"
            if toks[pos] == ")":
                pos += 1
                break
            if toks[pos] == ",":
                pos += 1
                continue
            return None, None, None, 0, "INVALID_WKT"
        if pos != len(toks):
            return None, None, None, 0, "INVALID_WKT"
        return "Polygon", d_rings, j_rings, sum(len(r) for r in d_rings), None
    if kind == "MULTIPOLYGON":
        if toks[pos] != "(":
            return None, None, None, 0, "INVALID_WKT"
        pos += 1
        d_polys, j_polys = [], []
        while True:
            if pos >= len(toks) or toks[pos] != "(":
                return None, None, None, 0, "INVALID_WKT"
            pos += 1
            dr, jr = [], []
            while True:
                dp, jp, err = _read_seq()
                if err or dp is None or jp is None:
                    return None, None, None, 0, err or "INVALID_WKT"
                re_err = _ring_err(dp)
                if re_err:
                    return None, None, None, 0, re_err
                dr.append(dp)
                jr.append(jp)
                if pos >= len(toks):
                    return None, None, None, 0, "INVALID_WKT"
                if toks[pos] == ")":
                    pos += 1
                    break
                if toks[pos] == ",":
                    pos += 1
                    continue
                return None, None, None, 0, "INVALID_WKT"
            d_polys.append(dr)
            j_polys.append(jr)
            if pos >= len(toks):
                return None, None, None, 0, "INVALID_WKT"
            if toks[pos] == ")":
                pos += 1
                break
            if toks[pos] == ",":
                pos += 1
                continue
            return None, None, None, 0, "INVALID_WKT"
        if pos != len(toks):
            return None, None, None, 0, "INVALID_WKT"
        return "MultiPolygon", d_polys, j_polys, sum(len(r) for p in d_polys for r in p), None
    return None, None, None, 0, "UNSUPPORTED_GEOMETRY_TYPE"


def _parse_gj_indep(obj: dict[str, Any]) -> tuple[str | None, Any, Any, int, str | None]:
    if set(obj) != {"type", "coordinates"} or not isinstance(obj["type"], str) or not isinstance(obj["coordinates"], list):
        return None, None, None, 0, "INVALID_GEOMETRY"
    gt, coords = obj["type"], obj["coordinates"]

    def _pt(p: Any) -> tuple[tuple[Decimal, Decimal] | None, list[int | float] | None, str | None]:
        if not isinstance(p, list) or len(p) != 2:
            return None, None, "INVALID_COORDINATE"
        a, b = p[0], p[1]
        if type(a) is bool or type(b) is bool or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
            return None, None, "INVALID_COORDINATE"
        if (isinstance(a, float) and not math.isfinite(a)) or (isinstance(b, float) and not math.isfinite(b)):
            return None, None, "INVALID_COORDINATE"
        dx, jx, ex = _norm_dec(Decimal(repr(a)), True)
        if dx is None:
            return None, None, ex
        dy, jy, ey = _norm_dec(Decimal(repr(b)), False)
        if dy is None:
            return None, None, ey
        assert jx is not None and jy is not None
        return (dx, dy), [jx, jy], None

    def _ring(r: Any) -> tuple[list[tuple[Decimal, Decimal]] | None, list[list[int | float]] | None, str | None]:
        if not isinstance(r, list):
            return None, None, "INVALID_RING"
        dp, jp = [], []
        for p in r:
            d, j, e = _pt(p)
            if e or d is None or j is None:
                return None, None, e or "INVALID_COORDINATE"
            dp.append(d)
            jp.append(j)
        if len(dp) < 4:
            return None, None, "INVALID_RING"
        if dp[0] != dp[-1]:
            return None, None, "UNCLOSED_RING"
        if len(set(dp)) < 3 or not _ring_area_nonzero(dp):
            return None, None, "DEGENERATE_RING"
        return dp, jp, None

    if gt == "Point":
        d, j, e = _pt(coords)
        if e or d is None or j is None:
            return None, None, None, 0, e or "INVALID_GEOMETRY"
        return "Point", d, j, 1, None
    if gt == "LineString":
        if len(coords) < 2:
            return None, None, None, 0, "INVALID_GEOMETRY"
        dp, jp = [], []
        for p in coords:
            d, j, e = _pt(p)
            if e or d is None or j is None:
                return None, None, None, 0, e or "INVALID_COORDINATE"
            dp.append(d)
            jp.append(j)
        return "LineString", dp, jp, len(dp), None
    if gt == "Polygon":
        if not coords:
            return None, None, None, 0, "EMPTY_GEOMETRY"
        dr, jr = [], []
        for r in coords:
            dp, jp, e = _ring(r)
            if e or dp is None or jp is None:
                return None, None, None, 0, e
            dr.append(dp)
            jr.append(jp)
        return "Polygon", dr, jr, sum(len(x) for x in dr), None
    if gt == "MultiPolygon":
        if not coords:
            return None, None, None, 0, "EMPTY_GEOMETRY"
        dp_all, jp_all = [], []
        for poly in coords:
            if not isinstance(poly, list) or not poly:
                return None, None, None, 0, "INVALID_GEOMETRY"
            dr, jr = [], []
            for r in poly:
                dp, jp, e = _ring(r)
                if e or dp is None or jp is None:
                    return None, None, None, 0, e
                dr.append(dp)
                jr.append(jp)
            dp_all.append(dr)
            jp_all.append(jr)
        return "MultiPolygon", dp_all, jp_all, sum(len(x) for p in dp_all for x in p), None
    return None, None, None, 0, "UNSUPPORTED_GEOMETRY_TYPE"


def _fmt_pt_wkt(pt: tuple[Decimal, Decimal]) -> str:
    def _f(d: Decimal) -> str:
        if d == 0:
            return "0"
        with localcontext() as ctx:
            ctx.prec = max(100, len(d.as_tuple().digits) + 16)
            return str(int(d)) if d == d.to_integral_value() else format(d.normalize(), "f")
    return f"{_f(pt[0])} {_f(pt[1])}"


def _ver_wkt(spec: Any, out: dict[str, Any]) -> bool:
    tid = "wkt-geojson-convert"
    def err_obj(st: str, es: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": st, "srid": None, "geometry_type": None, "vertex_count": 0, "geojson": None, "wkt": None, "errors": sorted(set(es))}

    if not isinstance(spec, dict) or set(spec) != {"source_format", "payload"} or not isinstance(spec["source_format"], str):
        return _eq_typed(out, err_obj("needs_more_data", ["BAD_SPEC"]))
    fmt, pl = spec["source_format"], spec["payload"]
    if fmt == "wkt":
        if not isinstance(pl, str):
            return _eq_typed(out, err_obj("needs_more_data", ["BAD_SPEC"]))
        if not pl.strip():
            return _eq_typed(out, err_obj("needs_more_data", ["EMPTY_GEOMETRY"]))
        if len(pl) > 65536 or not _ascii_ok(pl.replace("\n", " ").replace("\r", " ").replace("\t", " ")):
            return _eq_typed(out, err_obj("invalid", ["INVALID_WKT"]))
        gt, dcoords, jcoords, vcnt, err = _parse_wkt_indep(pl)
    elif fmt == "geojson":
        if not isinstance(pl, dict):
            return _eq_typed(out, err_obj("needs_more_data", ["BAD_SPEC"]))
        if not pl:
            return _eq_typed(out, err_obj("needs_more_data", ["EMPTY_GEOMETRY"]))
        gt, dcoords, jcoords, vcnt, err = _parse_gj_indep(pl)
    else:
        return _eq_typed(out, err_obj("invalid", ["INVALID_FORMAT"]))

    if err or gt is None:
        return _eq_typed(out, err_obj("invalid", [err or "INVALID_GEOMETRY"]))

    # Independent lossless round-trip proof on BOTH candidate out["wkt"] and out["geojson"]
    if not isinstance(out.get("wkt"), str) or not isinstance(out.get("geojson"), dict):
        return False
    gt_w, dc_w, _, vc_w, e_w = _parse_wkt_indep(out["wkt"])
    gt_g, dc_g, _, vc_g, e_g = _parse_gj_indep(out["geojson"])
    if e_w or e_g or gt_w != gt or gt_g != gt or vc_w != vcnt or vc_g != vcnt or dc_w != dcoords or dc_g != dcoords:
        return False

    if gt == "Point":
        wkt = f"POINT ({_fmt_pt_wkt(dcoords)})"
    elif gt == "LineString":
        wkt = "LINESTRING (" + ", ".join(_fmt_pt_wkt(p) for p in dcoords) + ")"
    elif gt == "Polygon":
        wkt = "POLYGON (" + ", ".join("(" + ", ".join(_fmt_pt_wkt(p) for p in r) + ")" for r in dcoords) + ")"
    else:
        wkt = "MULTIPOLYGON (" + ", ".join("(" + ", ".join("(" + ", ".join(_fmt_pt_wkt(p) for p in r) + ")" for r in poly) + ")" for poly in dcoords) + ")"

    return _eq_typed(out, {
        "task_id": tid,
        "status": "valid",
        "srid": 4326,
        "geometry_type": gt,
        "vertex_count": vcnt,
        "geojson": {"type": gt, "coordinates": jcoords},
        "wkt": wkt,
        "errors": [],
    })


# ---------------------------------------------------------------------------
# Independent Task 3 verifier: sw-git-rebase-todo-squash (SHA bijection + parse)
# ---------------------------------------------------------------------------

def _ver_rebase(spec: Any, out: dict[str, Any]) -> bool:
    tid = "sw-git-rebase-todo-squash"
    def err_obj(st: str, es: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": st, "commit_count": 0, "reordered_count": 0, "orphan_autosquash_shas": [], "todo_entries": [], "todo_text": None, "errors": sorted(set(es))}

    if not isinstance(spec, dict) or set(spec) != {"commits"} or not isinstance(spec["commits"], list):
        return _eq_typed(out, err_obj("needs_more_data", ["BAD_SPEC"]))
    cs = spec["commits"]
    if not cs:
        return _eq_typed(out, err_obj("needs_more_data", ["EMPTY_COMMITS"]))
    if len(cs) > 256:
        return _eq_typed(out, err_obj("invalid", ["LIMIT_EXCEEDED"]))

    es: set[str] = set()
    seen: set[str] = set()
    rows: list[tuple[str, str]] = []
    sha_rx = re.compile(r"[0-9a-f]{7,40}", re.ASCII)
    for c in cs:
        if not isinstance(c, dict) or set(c) != {"sha", "subject"}:
            es.add("INVALID_COMMIT")
            continue
        sh, sb = c["sha"], c["subject"]
        if not isinstance(sh, str) or not sha_rx.fullmatch(sh):
            es.add("INVALID_SHA")
            continue
        if sh in seen:
            es.add("DUPLICATE_SHA")
            continue
        if not isinstance(sb, str) or not sb.strip() or len(sb) > 200 or not _ascii_ok(sb):
            es.add("INVALID_COMMIT")
            continue
        sc = sb.strip()
        if sc in ("fixup!", "squash!"):
            es.add("INVALID_AUTOSQUASH")
            continue
        seen.add(sh)
        rows.append((sh, sc))
    if es:
        return _eq_typed(out, err_obj("invalid", list(es)))

    # Independent flat insertion autosquash simulation
    order: list[dict[str, str]] = []
    # Track list of base indices in `order` where non-autosquash picks live, and attached counts
    base_slots: list[tuple[str, str, list[dict[str, str]]]] = []
    orphans: list[str] = []
    reord = 0

    for sh, sc in rows:
        if sc.startswith("fixup! ") or sc.startswith("squash! "):
            act = "fixup" if sc.startswith("fixup! ") else "squash"
            ndl = sc[len(act) + 2:].strip()
            while ndl.startswith("fixup! ") or ndl.startswith("squash! "):
                ndl = ndl[7:].strip() if ndl.startswith("fixup! ") else ndl[8:].strip()
            if not ndl or ndl in ("fixup!", "squash!"):
                return _eq_typed(out, err_obj("invalid", ["INVALID_AUTOSQUASH"]))
            hit = -1
            for idx, (_bsh, bsb, _att) in enumerate(base_slots):
                if not (bsb.startswith("fixup! ") or bsb.startswith("squash! ")) and bsb == ndl:
                    hit = idx
                    break
            if hit == -1 and sha_rx.fullmatch(ndl):
                matches = [idx for idx, (bsh, _bsb, _att) in enumerate(base_slots) if bsh.startswith(ndl)]
                if len(matches) == 1:
                    hit = matches[0]
            if hit == -1:
                for idx, (_bsh, bsb, _att) in enumerate(base_slots):
                    if not (bsb.startswith("fixup! ") or bsb.startswith("squash! ")) and bsb.startswith(ndl):
                        hit = idx
                        break
            if hit != -1:
                base_slots[hit][2].append({"action": act, "sha": sh, "subject": sc})
                reord += 1
            else:
                orphans.append(sh)
                base_slots.append((sh, sc, []))
        else:
            base_slots.append((sh, sc, []))

    for bsh, bsb, att in base_slots:
        order.append({"action": "pick", "sha": bsh, "subject": bsb})
        order.extend(att)

    # Independent todo_text parse & SHA bijection check
    cand_txt = out.get("todo_text")
    if not isinstance(cand_txt, str) or not cand_txt.endswith("\n"):
        return False
    parsed_lines = cand_txt[:-1].split("\n")
    if len(parsed_lines) != len(rows):
        return False
    parsed_shas = []
    for pln in parsed_lines:
        m = re.fullmatch(r"(pick|fixup|squash) ([0-9a-f]{7,40}) (.+)", pln, re.ASCII)
        if not m:
            return False
        parsed_shas.append(m.group(2))
    if set(parsed_shas) != seen or len(parsed_shas) != len(seen):
        return False

    txt = "\n".join(f"{e['action']} {e['sha']} {e['subject']}" for e in order) + "\n"
    return _eq_typed(out, {
        "task_id": tid,
        "status": "valid",
        "commit_count": len(order),
        "reordered_count": reord,
        "orphan_autosquash_shas": orphans,
        "todo_entries": order,
        "todo_text": txt,
        "errors": [],
    })


# ---------------------------------------------------------------------------
# Independent Task 4 verifier: sw-git-mailmap-dedupe (gitmailmap(5) line parser)
# ---------------------------------------------------------------------------

def _ok_name(s: Any) -> str | None:
    if not isinstance(s, str) or not s.strip() or len(s) > 100 or not _ascii_ok(s) or any(c in s for c in "<>#"):
        return None
    return " ".join(s.split())


def _ok_email(s: Any) -> str | None:
    if not isinstance(s, str) or not _ascii_ok(s):
        return None
    st = s.strip()
    m = re.fullmatch(r"([A-Za-z0-9._%+-]{1,64})@([A-Za-z0-9.-]{1,190})", st, re.ASCII)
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


def _ver_mailmap(spec: Any, out: dict[str, Any]) -> bool:
    tid = "sw-git-mailmap-dedupe"
    def err_obj(st: str, es: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": st, "identity_count": 0, "entry_count": 0, "mailmap_lines": [], "mailmap_text": None, "errors": sorted(set(es))}

    if not isinstance(spec, dict) or set(spec) != {"identities"} or not isinstance(spec["identities"], list):
        return _eq_typed(out, err_obj("needs_more_data", ["BAD_SPEC"]))
    ids = spec["identities"]
    if not ids:
        return _eq_typed(out, err_obj("needs_more_data", ["EMPTY_IDENTITIES"]))
    if len(ids) > 128:
        return _eq_typed(out, err_obj("invalid", ["LIMIT_EXCEEDED"]))

    es: set[str] = set()
    owner: dict[str, str] = {}
    clean_ids: list[tuple[str, str, list[tuple[str | None, str]]]] = []

    for it in ids:
        if not isinstance(it, dict) or set(it) != {"canonical_name", "canonical_email", "aliases"}:
            es.add("INVALID_IDENTITY")
            continue
        cn = _ok_name(it["canonical_name"])
        ce = _ok_email(it["canonical_email"])
        als = it["aliases"]
        if cn is None:
            es.add("INVALID_NAME")
        if ce is None:
            es.add("INVALID_EMAIL")
        if not isinstance(als, list) or len(als) > 64:
            es.add("INVALID_IDENTITY")
            continue
        if cn is None or ce is None:
            continue
        if ce in owner:
            es.add("EMAIL_COLLISION" if owner[ce] != ce else "DUPLICATE_CANONICAL_EMAIL")
            continue
        owner[ce] = ce

        seen_a: set[tuple[str | None, str]] = set()
        a_out: list[tuple[str | None, str]] = []
        for al in als:
            if not isinstance(al, dict) or set(al) != {"name", "email"}:
                es.add("INVALID_ALIAS")
                continue
            an = None if al["name"] is None else _ok_name(al["name"])
            if al["name"] is not None and an is None:
                es.add("INVALID_NAME")
                continue
            ae = _ok_email(al["email"])
            if ae is None:
                es.add("INVALID_EMAIL")
                continue
            if ae in owner and owner[ae] != ce:
                es.add("EMAIL_COLLISION")
                continue
            if an == cn and ae == ce:
                es.add("REDUNDANT_ALIAS")
                continue
            pair = (an, ae)
            if pair in seen_a:
                es.add("DUPLICATE_ALIAS")
                continue
            seen_a.add(pair)
            owner[ae] = ce
            a_out.append(pair)
        clean_ids.append((cn, ce, a_out))

    if es:
        return _eq_typed(out, err_obj("invalid", list(es)))

    lines: list[str] = []
    for cn, ce, als in sorted(clean_ids, key=lambda x: (x[1], x[0])):
        for an, ae in sorted(als, key=lambda x: (x[1], x[0] or "")):
            lines.append(f"{cn} <{ce}> <{ae}>" if an is None else f"{cn} <{ce}> {an} <{ae}>")
    txt = ("\n".join(lines) + "\n") if lines else ""

    # Independent gitmailmap(5) line syntax & zero-collision proof on candidate output
    cand_txt = out.get("mailmap_text")
    if not isinstance(cand_txt, str):
        return False
    if lines:
        if not cand_txt.endswith("\n"):
            return False
        clines = cand_txt[:-1].split("\n")
        if len(clines) != len(lines):
            return False
        seen_src_owner: dict[str, str] = {}
        line_rx = re.compile(r"^([^<>#]+?) <([^<>\s]+)> (?:([^<>#]+?) )?<([^<>\s]+)>$")
        for cl in clines:
            m = line_rx.fullmatch(cl)
            if not m:
                return False
            dst_email, src_email = m.group(2), m.group(4)
            if src_email in seen_src_owner and seen_src_owner[src_email] != dst_email:
                return False
            seen_src_owner[src_email] = dst_email
    elif cand_txt != "":
        return False

    return _eq_typed(out, {
        "task_id": tid,
        "status": "valid",
        "identity_count": len(clean_ids),
        "entry_count": len(lines),
        "mailmap_lines": lines,
        "mailmap_text": txt,
        "errors": [],
    })


VERIFIERS = {
    "fixed-width-to-csv": _ver_fw,
    "wkt-geojson-convert": _ver_wkt,
    "sw-git-rebase-todo-squash": _ver_rebase,
    "sw-git-mailmap-dedupe": _ver_mailmap,
}


def check_runtime(case_input_text: str, output_text: str) -> tuple[bool, str]:
    try:
        native = _loads_strict(case_input_text)
        rendered = _loads_strict(output_text)
    except ValueError:
        return False, UNIFORM_RUNTIME_FIX
    if not isinstance(native, dict) or len(native) != 1 or not isinstance(rendered, dict):
        return False, UNIFORM_RUNTIME_FIX
    k = next(iter(native))
    if k not in KEY_TO_TASK or rendered.get("task_id") != KEY_TO_TASK[k]:
        return False, UNIFORM_RUNTIME_FIX
    if VERIFIERS[KEY_TO_TASK[k]](native[k], rendered):
        return True, "PASS"
    return False, UNIFORM_RUNTIME_FIX


def check_grade(case_obj: dict[str, Any], output_text: str) -> tuple[bool, str]:
    try:
        rendered = _loads_strict(output_text)
    except ValueError:
        return False, "FIX: Graded output is not valid strict JSON."
    if _eq_typed(rendered, case_obj.get("expected")):
        return True, "PASS"
    return False, "FIX: Graded output does not match expected result."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["runtime", "grade"])
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    if args.phase == "runtime":
        ok, msg = check_runtime(case_obj["input"], out_text)
    else:
        ok, msg = check_grade(case_obj, out_text)
    print(msg)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
