#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-ies-lumen-method-rcr-fc."""
from __future__ import annotations
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)

def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path

KEY_TO_TASK = {
  "mfg-ies-lumen-method-rcr-fc": "mfg-ies-lumen-method-rcr-fc",
  "mfg-ifc4-spatial-hierarchy-qa": "mfg-ifc4-spatial-hierarchy-qa",
  "mfg-intersection-sight-triangle": "mfg-intersection-sight-triangle",
  "mfg-ite-trip-gen-los-delay": "mfg-ite-trip-gen-los-delay",
  "mfg-lateral-earth-ka-kp-surcharge": "mfg-lateral-earth-ka-kp-surcharge",
  "mfg-leed-v41-we-ea-points-calc": "mfg-leed-v41-we-ea-points-calc",
  "mfg-leo-sat-eclipse-momentum": "mfg-leo-sat-eclipse-momentum",
  "mfg-lopa-sil-pfdavg-risk-check": "mfg-lopa-sil-pfdavg-risk-check",
  "mfg-mannings-storm-sewer-hgl": "mfg-mannings-storm-sewer-hgl",
  "mfg-marine-hydrostatics-gm-gz": "mfg-marine-hydrostatics-gm-gz",
  "mfg-micro-hydro-penstock-yield": "mfg-micro-hydro-penstock-yield",
  "mfg-navisworks-clash-cluster-qa": "mfg-navisworks-clash-cluster-qa",
  "mfg-nds-timber-beam-adjust-calc": "mfg-nds-timber-beam-adjust-calc",
  "mfg-overhead-line-catenary-sag": "mfg-overhead-line-catenary-sag",
  "mfg-parking-garage-stall-geometry": "mfg-parking-garage-stall-geometry",
  "mfg-pid-isa51-tag-crossref-qa": "mfg-pid-isa51-tag-crossref-qa",
  "mfg-pile-group-efficiency-block": "mfg-pile-group-efficiency-block",
  "mfg-process-energy-delta-h-train": "mfg-process-energy-delta-h-train",
  "mfg-process-mass-balance-recycle": "mfg-process-mass-balance-recycle",
  "mfg-psychrometric-moist-air-solve": "mfg-psychrometric-moist-air-solve"
}
REQ_FIELDS = {
  "mfg-ies-lumen-method-rcr-fc": [
    "length",
    "width",
    "height",
    "wp",
    "ceil_refl",
    "wall_refl",
    "floor_refl",
    "lumens",
    "llf",
    "target",
    "cu_r1",
    "cu_v1",
    "cu_r2",
    "cu_v2"
  ],
  "mfg-ifc4-spatial-hierarchy-qa": [
    "proj_guid",
    "bldg_guid",
    "storey_guid",
    "space_guid",
    "elev_mm",
    "unit_scale_mm"
  ],
  "mfg-intersection-sight-triangle": [
    "major_speed",
    "minor_speed",
    "lanes",
    "lane_w",
    "case",
    "obstacle"
  ],
  "mfg-ite-trip-gen-los-delay": [
    "off",
    "ret",
    "res",
    "ro",
    "rr",
    "rs",
    "am",
    "pm",
    "ic",
    "pb",
    "in",
    "cap"
  ],
  "mfg-lateral-earth-ka-kp-surcharge": [
    "layers",
    "tilt",
    "water",
    "surcharge",
    "strip_q",
    "strip_b",
    "strip_x"
  ],
  "mfg-leed-v41-we-ea-points-calc": [
    "b_wc",
    "a_wc",
    "b_fc",
    "a_fc",
    "et_mm",
    "irr_mm",
    "e_cost",
    "e_ghg"
  ],
  "mfg-leo-sat-eclipse-momentum": [
    "alt_km",
    "inc_deg",
    "beta_deg",
    "array_w",
    "torque_mnm"
  ],
  "mfg-lopa-sil-pfdavg-risk-check": [
    "freq_x100",
    "tmel_x1e6",
    "pfd1",
    "pfd2",
    "pfd3",
    "indep"
  ],
  "mfg-mannings-storm-sewer-hgl": [
    "n_x1000",
    "dia_in",
    "s_x10000",
    "q_x1000",
    "inv_x100",
    "len_ft"
  ],
  "mfg-marine-hydrostatics-gm-gz": [
    "stations",
    "spacing",
    "kb_mm",
    "kg_mm",
    "disp_t",
    "fsm_tm",
    "min_gm"
  ],
  "mfg-micro-hydro-penstock-yield": [
    "head_ft",
    "dia_in",
    "len_ft",
    "eff_pct",
    "min_q"
  ],
  "mfg-navisworks-clash-cluster-qa": [
    "radius_in",
    "clashes"
  ],
  "mfg-nds-timber-beam-adjust-calc": [
    "span",
    "trib",
    "dl",
    "ll",
    "b",
    "d",
    "fb",
    "fv",
    "fc",
    "e",
    "cd",
    "cm",
    "ct",
    "cl",
    "cf",
    "cr"
  ],
  "mfg-overhead-line-catenary-sag": [
    "span",
    "w_mil",
    "ice_mil",
    "wind_mil",
    "t_warm",
    "t_ice",
    "attach_ft",
    "min_clr_ft"
  ],
  "mfg-parking-garage-stall-geometry": [
    "angle_deg",
    "stall_w_in",
    "stall_d_in",
    "aisle_w_in",
    "min_mod_in",
    "tot",
    "compact",
    "ev",
    "min_compact_pct",
    "min_ev_pct"
  ],
  "mfg-pid-isa51-tag-crossref-qa": [
    "line_class",
    "up_class",
    "down_class",
    "tag",
    "orphan_loops"
  ],
  "mfg-pile-group-efficiency-block": [
    "n",
    "p",
    "mx",
    "my",
    "x",
    "y",
    "sx2",
    "sy2",
    "q",
    "block_area",
    "pile_area"
  ],
  "mfg-process-energy-delta-h-train": [
    "m",
    "cp",
    "dt",
    "latent",
    "rxn",
    "steam_lat",
    "cw_dt"
  ],
  "mfg-process-mass-balance-recycle": [
    "fresh_a",
    "fresh_b",
    "product",
    "purge",
    "vent",
    "recycle",
    "conv"
  ],
  "mfg-psychrometric-moist-air-solve": [
    "tdb",
    "rh",
    "patm"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-ies-lumen-method-rcr-fc": [
    "ceil_refl",
    "cu_r1",
    "cu_r2",
    "cu_v1",
    "cu_v2",
    "floor_refl",
    "height",
    "length",
    "llf",
    "lumens",
    "target",
    "wall_refl",
    "width",
    "wp"
  ],
  "mfg-ifc4-spatial-hierarchy-qa": [
    "bldg_guid",
    "elev_mm",
    "proj_guid",
    "space_guid",
    "storey_guid",
    "unit_scale_mm"
  ],
  "mfg-intersection-sight-triangle": [
    "case",
    "lane_w",
    "lanes",
    "major_speed",
    "minor_speed",
    "obstacle"
  ],
  "mfg-ite-trip-gen-los-delay": [
    "am",
    "cap",
    "ic",
    "in",
    "off",
    "pb",
    "pm",
    "res",
    "ret",
    "ro",
    "rr",
    "rs"
  ],
  "mfg-lateral-earth-ka-kp-surcharge": [
    "layers",
    "strip_b",
    "strip_q",
    "strip_x",
    "surcharge",
    "tilt",
    "water"
  ],
  "mfg-leed-v41-we-ea-points-calc": [
    "a_fc",
    "a_wc",
    "b_fc",
    "b_wc",
    "e_cost",
    "e_ghg",
    "et_mm",
    "irr_mm"
  ],
  "mfg-leo-sat-eclipse-momentum": [
    "alt_km",
    "array_w",
    "beta_deg",
    "inc_deg",
    "torque_mnm"
  ],
  "mfg-lopa-sil-pfdavg-risk-check": [
    "freq_x100",
    "indep",
    "pfd1",
    "pfd2",
    "pfd3",
    "tmel_x1e6"
  ],
  "mfg-mannings-storm-sewer-hgl": [
    "dia_in",
    "inv_x100",
    "len_ft",
    "n_x1000",
    "q_x1000",
    "s_x10000"
  ],
  "mfg-marine-hydrostatics-gm-gz": [
    "disp_t",
    "fsm_tm",
    "kb_mm",
    "kg_mm",
    "min_gm",
    "spacing",
    "stations"
  ],
  "mfg-micro-hydro-penstock-yield": [
    "dia_in",
    "eff_pct",
    "flow_bins",
    "flow_bins_csv",
    "head_ft",
    "len_ft",
    "min_q"
  ],
  "mfg-navisworks-clash-cluster-qa": [
    "clashes",
    "radius_in"
  ],
  "mfg-nds-timber-beam-adjust-calc": [
    "b",
    "cd",
    "cf",
    "cl",
    "cm",
    "cr",
    "ct",
    "d",
    "dl",
    "e",
    "fb",
    "fc",
    "fv",
    "ll",
    "span",
    "trib"
  ],
  "mfg-overhead-line-catenary-sag": [
    "attach_ft",
    "ice_mil",
    "min_clr_ft",
    "span",
    "t_ice",
    "t_warm",
    "w_mil",
    "wind_mil"
  ],
  "mfg-parking-garage-stall-geometry": [
    "aisle_w_in",
    "angle_deg",
    "compact",
    "ev",
    "min_compact_pct",
    "min_ev_pct",
    "min_mod_in",
    "stall_d_in",
    "stall_w_in",
    "tot"
  ],
  "mfg-pid-isa51-tag-crossref-qa": [
    "down_class",
    "line_class",
    "orphan_loops",
    "tag",
    "up_class"
  ],
  "mfg-pile-group-efficiency-block": [
    "block_area",
    "mx",
    "my",
    "n",
    "p",
    "pile_area",
    "q",
    "sx2",
    "sy2",
    "x",
    "y"
  ],
  "mfg-process-energy-delta-h-train": [
    "cp",
    "cw_dt",
    "dt",
    "latent",
    "m",
    "rxn",
    "steam_lat"
  ],
  "mfg-process-mass-balance-recycle": [
    "conv",
    "fresh_a",
    "fresh_b",
    "product",
    "purge",
    "recycle",
    "vent"
  ],
  "mfg-psychrometric-moist-air-solve": [
    "patm",
    "rh",
    "tdb"
  ]
}.items()}
CSV_MODES = {
  "mfg-micro-hydro-penstock-yield": [
    "flow_bins",
    "flow_bins_csv"
  ]
}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _H.need(tid, list(req))
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _c_mfg_ies_lumen_method_rcr_fc(tid, d, u):
    need = ("length", "width", "height", "wp", "ceil_refl", "wall_refl", "floor_refl", "lumens", "llf", "target", "cu_r1", "cu_v1", "cu_r2", "cu_v2")
    keys = set(need)
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    for key in d.keys():
        if type(key) is not str or key not in keys:
            return u.inv(tid, "unexpected_field")
    miss = sorted([f for f in need if f not in d])
    if miss:
        return u.need(tid, miss)
    a = u.int_in(d["length"], 1, 10000)
    b = u.int_in(d["width"], 1, 10000)
    if a is None or b is None:
        return u.inv(tid, "bad_dimensions")
    h = u.int_in(d["height"], 1, 1000)
    w = u.int_in(d["wp"], 0, 1000)
    if h is None or w is None:
        return u.inv(tid, "bad_height")
    if w >= h:
        return u.inv(tid, "bad_work_plane")
    c1 = u.int_in(d["ceil_refl"], 0, 100)
    c2 = u.int_in(d["wall_refl"], 0, 100)
    c3 = u.int_in(d["floor_refl"], 0, 100)
    if c1 is None or c2 is None or c3 is None:
        return u.inv(tid, "bad_reflectance")
    lm = u.int_in(d["lumens"], 100, 1000000)
    lf = u.int_in(d["llf"], 1, 100)
    tg = u.int_in(d["target"], 1, 1000)
    if lm is None or lf is None or tg is None:
        return u.inv(tid, "bad_luminaire")
    x1 = u.int_in(d["cu_r1"], 0, 100)
    y1 = u.int_in(d["cu_v1"], 1, 100)
    x2 = u.int_in(d["cu_r2"], 0, 100)
    y2 = u.int_in(d["cu_v2"], 1, 100)
    if x1 is None or y1 is None or x2 is None or y2 is None:
        return u.inv(tid, "bad_cu")
    if x2 <= x1:
        return u.inv(tid, "bad_cu_range")
    hc = h - w
    rn = 5 * hc * (a + b)
    rd = a * b
    if rn < x1 * rd or rn > x2 * rd:
        return u.inv(tid, "rcr_out_of_range")
    rcr = u.div_he(rn * 1000, rd)
    top = y1 * 1000 * rd * (x2 - x1) + (y2 - y1) * 1000 * (rn - x1 * rd)
    bot = rd * (x2 - x1)
    cu = u.div_he(top, bot)
    if cu <= 0:
        return u.inv(tid, "bad_cu_range")
    fn = tg * a * b * 10000000
    fd = lm * cu * lf
    n = (fn + fd - 1) // fd
    ravg = u.div_he((c1 + c2 + c3) * 1000, 3)
    return {"task_id": tid, "status": "valid", "rcr_milli": rcr, "cu_milli": cu, "fixtures": n, "installed_lumens": n * lm, "avg_refl_milli": ravg}

def _c_mfg_ifc4_spatial_hierarchy_qa(tid, d, u):
    req = ("proj_guid", "bldg_guid", "storey_guid", "space_guid", "elev_mm", "unit_scale_mm")
    ok = set(req)
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    for key in d.keys():
        if type(key) is not str or key not in ok:
            return u.inv(tid, "unexpected_field")
    miss = sorted([f for f in req if f not in d])
    if miss:
        return u.need(tid, miss)
    arr = []
    for f in ("proj_guid", "bldg_guid", "storey_guid", "space_guid"):
        gid = d[f]
        if type(gid) is not str or len(gid) != 22:
            return u.inv(tid, "bad_guid")
        for c in gid:
            if c not in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$":
                return u.inv(tid, "bad_guid")
        arr.append(gid)
    if len(set(arr)) != 4:
        return u.inv(tid, "duplicate_guid")
    el = u.int_in(d["elev_mm"], -1000000, 1000000)
    if el is None:
        return u.inv(tid, "bad_elevation")
    if el == 0:
        return u.inv(tid, "zero_elevation")
    sc = u.int_in(d["unit_scale_mm"], 1, 1000)
    if sc is None or sc not in (1, 1000):
        return u.inv(tid, "invalid_unit_scale")
    return {"task_id": tid, "status": "valid", "guid_unique": True, "containment_ok": True, "space_elev_mm": el, "unit_scale_mm": sc, "si_ok": True}

def _c_mfg_intersection_sight_triangle(tid, d, u):
    req = ("major_speed", "minor_speed", "lanes", "lane_w", "case", "obstacle")
    ok = set(req)
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    for key in d.keys():
        if type(key) is not str or key not in ok:
            return u.inv(tid, "unexpected_field")
    miss = sorted([f for f in req if f not in d])
    if miss:
        return u.need(tid, miss)
    a = u.int_in(d["major_speed"], 10, 100)
    b = u.int_in(d["minor_speed"], 5, 100)
    if a is None or b is None:
        return u.inv(tid, "bad_speed")
    ln = u.int_in(d["lanes"], 1, 8)
    wd = u.int_in(d["lane_w"], 8, 16)
    if ln is None or wd is None:
        return u.inv(tid, "bad_lanes")
    cs = d["case"]
    if type(cs) is not str or cs not in ("B1", "B2", "F"):
        return u.inv(tid, "bad_case")
    ob = d["obstacle"]
    if type(ob) is not str or len(ob) < 1 or len(ob) > 200:
        return u.inv(tid, "bad_obstacle")
    poly = []
    for chunk in ob.split(";"):
        pair = chunk.split(",")
        if len(pair) != 2:
            return u.inv(tid, "bad_obstacle")
        vals = []
        for raw in pair:
            t = raw
            sgn = 1
            if t.startswith("-"):
                sgn = -1
                t = t[1:]
            if not t or len(t) > 6 or not t.isascii() or not t.isdigit():
                return u.inv(tid, "bad_obstacle")
            v = sgn * int(t)
            if v < -10000 or v > 10000:
                return u.inv(tid, "bad_obstacle")
            vals.append(v)
        poly.append((vals[0], vals[1]))
    if len(poly) < 3 or len(poly) > 20:
        return u.inv(tid, "bad_obstacle")
    mult = 100 if cs == "B1" else (125 if cs == "B2" else 80)
    isdm = u.div_he(a * 12 * mult, 100)
    isdn = b * 10
    offset = u.div_he(ln * wd, 2)
    if isdn == offset:
        return u.inv(tid, "degenerate_triangle")
    ax, ay = 0, -isdn
    bx, by = isdm, -offset
    cx, cy = -isdm, -offset
    hits = 0
    for qx, qy in poly:
        e1 = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax)
        e2 = (cx - bx) * (qy - by) - (cy - by) * (qx - bx)
        e3 = (ax - cx) * (qy - cy) - (ay - cy) * (qx - cx)
        if not ((e1 < 0 or e2 < 0 or e3 < 0) and (e1 > 0 or e2 > 0 or e3 > 0)):
            hits += 1
    area2 = abs(2 * isdm * (isdn - offset))
    return {"task_id": tid, "status": "valid", "isd_major_ft": isdm, "isd_minor_ft": isdn, "triangle_area2": area2, "clear": hits == 0, "conflicts": hits}

def _c_mfg_ite_trip_gen_los_delay(tid, d, u):
    req = ("off", "ret", "res", "ro", "rr", "rs", "am", "pm", "ic", "pb", "in", "cap")
    ok = set(req)
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    for key in d.keys():
        if type(key) is not str or key not in ok:
            return u.inv(tid, "unexpected_field")
    miss = sorted([f for f in req if f not in d])
    if miss:
        return u.need(tid, miss)
    a = u.int_in(d["off"], 0, 1000000)
    b = u.int_in(d["ret"], 0, 1000000)
    c = u.int_in(d["res"], 0, 1000000)
    if a is None or b is None or c is None:
        return u.inv(tid, "bad_land_use")
    if a + b + c == 0:
        return u.inv(tid, "no_land_use")
    x1 = u.int_in(d["ro"], 0, 10000)
    x2 = u.int_in(d["rr"], 0, 10000)
    x3 = u.int_in(d["rs"], 0, 10000)
    if x1 is None or x2 is None or x3 is None:
        return u.inv(tid, "bad_rate")
    am = u.int_in(d["am"], 1, 100)
    pm = u.int_in(d["pm"], 1, 100)
    if am is None or pm is None:
        return u.inv(tid, "bad_peak_pct")
    ic = u.int_in(d["ic"], 0, 90)
    pb = u.int_in(d["pb"], 0, 90)
    if ic is None or pb is None:
        return u.inv(tid, "bad_reduction")
    pin = u.int_in(d["in"], 0, 100)
    if pin is None:
        return u.inv(tid, "bad_split")
    cap = u.int_in(d["cap"], 100, 1000000)
    if cap is None:
        return u.inv(tid, "bad_capacity")
    gross = a * x1 + b * x2 + c * x3
    if gross <= 0:
        return u.inv(tid, "no_trips")
    inter = u.div_he(gross * ic, 100)
    rem = gross - inter
    pby = u.div_he(rem * pb, 100)
    net = rem - pby
    amt = u.div_he(net * am, 100)
    pmt = u.div_he(net * pm, 100)
    ami = u.div_he(amt * pin, 100)
    amo = amt - ami
    pmi = u.div_he(pmt * pin, 100)
    pmo = pmt - pmi
    bp = u.div_he(pmt * 10000, cap)
    if bp <= 6000:
        g = "A"
    elif bp <= 7000:
        g = "B"
    elif bp <= 8000:
        g = "C"
    elif bp <= 9000:
        g = "D"
    elif bp <= 10000:
        g = "E"
    else:
        g = "F"
    return {"task_id": tid, "status": "valid", "gross_daily": gross, "internal": inter, "passby": pby, "net_daily": net, "am_peak": amt, "pm_peak": pmt, "am_in": ami, "am_out": amo, "pm_in": pmi, "pm_out": pmo, "vc_bp": bp, "los": g}

def _c_mfg_lateral_earth_ka_kp_surcharge(tid, d, u):
    req = ("layers", "tilt", "water", "surcharge", "strip_q", "strip_b", "strip_x")
    ok = set(req)
    if type(d) is not dict:
        return u.inv(tid, "bad_payload")
    for key in d.keys():
        if type(key) is not str or key not in ok:
            return u.inv(tid, "unexpected_field")
    miss = sorted([f for f in req if f not in d])
    if miss:
        return u.need(tid, miss)
    ls = d["layers"]
    if type(ls) is not str or len(ls) < 1 or len(ls) > 200:
        return u.inv(tid, "bad_layers")
    lay = []
    H = 0
    for seg in ls.split(";"):
        parts = seg.split(",")
        if len(parts) != 4:
            return u.inv(tid, "bad_layers")
        vals = []
        for p in parts:
            if not p or len(p) > 6 or not p.isascii() or not p.isdigit():
                return u.inv(tid, "bad_layers")
            vals.append(int(p))
        h, c, phi, gam = vals[0], vals[1], vals[2], vals[3]
        if h < 1 or h > 100 or c < 0 or c > 5000 or phi < 0 or phi > 50 or gam < 60 or gam > 200:
            return u.inv(tid, "bad_layers")
        lay.append((h, c, phi, gam))
        H += h
    if len(lay) < 1 or len(lay) > 10 or H > 1000:
        return u.inv(tid, "bad_layers")
    tilt = u.int_in(d["tilt"], 0, 30)
    if tilt is None:
        return u.inv(tid, "bad_tilt")
    water = u.int_in(d["water"], 0, H)
    if water is None:
        return u.inv(tid, "bad_water")
    sq = u.int_in(d["surcharge"], 0, 5000)
    if sq is None:
        return u.inv(tid, "bad_surcharge")
    stq = u.int_in(d["strip_q"], 0, 5000)
    stb = u.int_in(d["strip_b"], 1, 100)
    stx = u.int_in(d["strip_x"], 0, 100)
    if stq is None or stb is None or stx is None:
        return u.inv(tid, "bad_strip")
    KA = (1000, 840, 704, 589, 490, 406, 333, 271, 217, 171, 132)
    SN = (0, 87, 174, 259, 342, 423, 500, 574, 643, 707, 766)
    tf = 1000 + tilt * 8
    z = 0
    vs = sq
    soil = 0
    kas = 0
    kps = 0
    k0s = 0
    for h, c, phi, gam in lay:
        i = phi // 5
        r = phi % 5
        if r == 0:
            ka0 = KA[i]
            sn = SN[i]
        else:
            ka0 = KA[i] + u.div_he((KA[i + 1] - KA[i]) * r, 5)
            sn = SN[i] + u.div_he((SN[i + 1] - SN[i]) * r, 5)
        kp = u.div_he(1000000, ka0)
        k0 = 1000 - sn
        ka = u.div_he(ka0 * tf, 1000)
        kas += ka * h
        kps += kp * h
        k0s += k0 * h
        if water >= z + h:
            subs = [(h, gam, z)]
        elif water <= z:
            subs = [(h, max(0, gam - 62), z)]
        else:
            dry = water - z
            wet = h - dry
            subs = []
            if dry > 0:
                subs.append((dry, gam, z))
            if wet > 0:
                subs.append((wet, max(0, gam - 62), z + dry))
        from math import isqrt
        ka_rt = isqrt(ka * 1000)
        coh = u.div_he(2 * c * ka_rt, 1000)
        for t, ge, ztop in subs:
            mid = vs + u.div_he(ge * t, 2)
            p = u.div_he(ka * mid, 1000) - coh
            if p < 0:
                p = 0
            soil += p * t
            vs += ge * t
        z += h
    ksa = u.div_he(kas, H)
    kpa = u.div_he(kps, H)
    k0a = u.div_he(k0s, H)
    strip = u.div_he(stq * H * stb, stb + 2 * stx + H)
    hydro = u.div_he(62 * (H - water) * (H - water), 2) if water < H else 0
    total = soil + hydro + strip
    return {"task_id": tid, "status": "valid", "height_ft": H, "ka_permille": ksa, "kp_permille": kpa, "k0_permille": k0a, "soil_thrust_plf": soil, "strip_thrust_plf": strip, "thrust_plf": total, "water_ft": water}

def _c_mfg_leed_v41_we_ea_points_calc(tid, d, u):
    bw = u.int_in(d["b_wc"], 5, 60)
    aw = u.int_in(d["a_wc"], 0, 60)
    bf = u.int_in(d["b_fc"], 5, 60)
    af = u.int_in(d["a_fc"], 0, 60)
    et = u.int_in(d["et_mm"], 1, 2000)
    ir = u.int_in(d["irr_mm"], 0, 2000)
    ec = u.int_in(d["e_cost"], 0, 100)
    eg = u.int_in(d["e_ghg"], 0, 100)
    if bw is None or aw is None or bf is None or af is None or et is None or ir is None or ec is None or eg is None:
        return u.inv(tid, "bad_field")
    ind = u.div_he((bw + bf - aw - af) * 100, bw + bf)
    land = u.div_he((et - ir) * 100, et)
    if ec < 5: epts = 0
    elif ec < 10: epts = 2
    elif ec < 14: epts = 4
    elif ec < 20: epts = 6
    elif ec < 26: epts = 8
    elif ec < 32: epts = 10
    elif ec < 38: epts = 12
    elif ec < 44: epts = 14
    else: epts = 16
    epts = epts + (1 if eg >= 25 else 0)
    if epts > 18: epts = 18
    wpts = 0
    for th, p in ((25, 1), (30, 2), (35, 3), (40, 4), (45, 5), (50, 6)):
        if ind >= th: wpts = p
    return {"task_id": tid, "status": "valid", "indoor_reduction_pct": ind, "landscape_reduction_pct": land, "we_prereq": ind >= 20, "we_points": wpts, "eac2_points": epts}

def _c_mfg_leo_sat_eclipse_momentum(tid, d, u):
    from math import isqrt
    alt = u.int_in(d["alt_km"], 100, 100000)
    inc = u.int_in(d["inc_deg"], 0, 180)
    beta = u.int_in(d["beta_deg"], 0, 90)
    aw = u.int_in(d["array_w"], 1, 100000)
    tq = u.int_in(d["torque_mnm"], 0, 100000)
    if None in (alt, inc, beta, aw, tq):
        return u.inv(tid, "bad_field")
    def sin_fp(x):
        x2 = x * x // 1_000_000
        x3 = x2 * x // 1_000_000
        x5 = x3 * x2 // 1_000_000
        x7 = x5 * x2 // 1_000_000
        x9 = x7 * x2 // 1_000_000
        return x - x3 // 6 + x5 // 120 - x7 // 5040 + x9 // 362880
    pi_fp = 3141593
    half = 1570796
    radius = alt + 6371
    root = isqrt(radius * radius * radius * 1_000_000 // 398600)
    period = u.div_he(2 * 355 * root, 113000)
    q = 6371 * 1_000_000 // radius
    brad = beta * pi_fp // 180
    if sin_fp(brad) >= q:
        ecl = 0
    else:
        cosb = sin_fp(half - brad)
        ratio = isqrt(1_000_000_000_000 - q * q) * 1_000_000 // cosb
        if ratio > 1_000_000:
            ratio = 1_000_000
        lo, hi = 0, half
        for _ in range(22):
            mid = (lo + hi) // 2
            if sin_fp(half - mid) > ratio:
                lo = mid + 1
            else:
                hi = mid
        ecl = u.div_he(lo * 1000, pi_fp)
    dur = u.div_he(period * ecl, 1000)
    avg = u.div_he(aw * (1000 - ecl), 1000)
    return {"task_id": tid, "status": "valid", "inclination_deg": inc, "orbit_period_sec": period, "eclipse_fraction_permille": ecl, "array_avg_w": avg, "wheel_momentum_mnms": tq * dur}

def _c_mfg_lopa_sil_pfdavg_risk_check(tid, d, u):
    fq = u.int_in(d["freq_x100"], 1, 100000)
    tm = u.int_in(d["tmel_x1e6"], 1, 1000000)
    p1 = u.int_in(d["pfd1"], 1, 1000000)
    p2 = u.int_in(d["pfd2"], 1, 1000000)
    p3 = u.int_in(d["pfd3"], 1, 1000000)
    ind = d["indep"]
    if fq is None or tm is None or p1 is None or p2 is None or p3 is None or not isinstance(ind, bool) or type(ind) is not bool:
        return u.inv(tid, "bad_field")
    freq = fq * 10_000
    prod = p1 * p2 * p3 if ind else 10 ** 18
    risk = u.div_he(freq * prod, 1_000_000_000_000)
    ok = freq * prod <= tm * 10 ** 18
    req = u.div_he(tm * 10 ** 27, freq * prod)
    if req < 100001: sil = 4
    elif req < 1000001: sil = 3
    elif req < 10000001: sil = 2
    elif req < 100000001: sil = 1
    else: sil = 0
    return {"task_id": tid, "status": "valid", "independence_ok": ind, "mitigated_risk_per_yr_x1e12": risk, "risk_ok": ok, "required_pfd_x1e9": req, "required_sif_sil": sil}

def _c_mfg_mannings_storm_sewer_hgl(tid, d, u):
    from math import isqrt
    n = u.int_in(d["n_x1000"], 5, 200)
    dia = u.int_in(d["dia_in"], 6, 144)
    sl = u.int_in(d["s_x10000"], 1, 2000)
    q = u.int_in(d["q_x1000"], 0, 1000000)
    inv = u.int_in(d["inv_x100"], 0, 100000)
    ln = u.int_in(d["len_ft"], 1, 5000)
    if None in (n, dia, sl, q, inv, ln):
        return u.inv(tid, "bad_field")
    def icbrt(x):
        lo, hi = 0, 1
        while hi * hi * hi <= x:
            hi *= 2
        while lo + 1 < hi:
            m = (lo + hi) // 2
            if m * m * m <= x:
                lo = m
            else:
                hi = m
        return lo
    area = dia * dia * 355 * 1_000_000 // (113 * 576)
    rs = dia * 1_000_000 // 48
    r23 = icbrt(rs * rs) * 100
    sqs = isqrt(sl * 100_000_000)
    cf = (1486 * 1_000_000) // n
    qf = u.div_he(u.div_he(u.div_he(cf * area, 1_000_000) * r23, 1_000_000) * sqs, 1_000_000)
    qfull = u.div_he(qf, 1000)
    if qfull <= 0:
        return u.inv(tid, "bad_field")
    vfull = u.div_he(u.div_he(u.div_he(cf * r23, 1_000_000) * sqs, 1_000_000), 10000)
    vel_ok = 200 <= vfull <= 1000
    qr = u.div_he(q * 1000, qfull)
    ty = (0, 100, 200, 300, 400, 500, 600, 700, 800)
    tq = (0, 21, 88, 196, 337, 500, 672, 837, 977)
    dr = 0
    if q > 0:
        if qr >= 977:
            dr = 1000
        else:
            for i in range(8):
                if qr <= tq[i + 1]:
                    dr = ty[i] + u.div_he((qr - tq[i]) * 100, tq[i + 1] - tq[i])
                    break
    depth = u.div_he(dr * dia, 120)
    hd = inv + depth
    loss = u.div_he(sl * ln * qr * qr, 100_000_000)
    return {"task_id": tid, "status": "valid", "q_full_cfs_x1000": qfull, "v_full_fps_x100": vfull, "velocity_ok": vel_ok, "d_over_D_x1000": dr, "hgl_down_ft_x100": hd, "hgl_up_ft_x100": hd + loss}

def _c_mfg_marine_hydrostatics_gm_gz(tid, d, u):
    st = d["stations"]
    sp = u.int_in(d["spacing"], 100, 50000)
    kb = u.int_in(d["kb_mm"], 0, 50000)
    kg = u.int_in(d["kg_mm"], 0, 50000)
    disp = u.int_in(d["disp_t"], 1, 1000000)
    fsm = u.int_in(d["fsm_tm"], 0, 10000000)
    mg = u.int_in(d["min_gm"], 0, 2000)
    if not isinstance(st, list) or len(st) != 7 or None in (sp, kb, kg, disp, fsm, mg):
        return u.inv(tid, "bad_field")
    ys = []
    for x in st:
        if type(x) is not int or type(x) is bool or x < 0 or x > 50000:
            return u.inv(tid, "bad_field")
        ys.append(x)
    w = (1, 4, 2, 4, 2, 4, 1)
    sw = 0
    s3 = 0
    for y, k in zip(ys, w):
        sw += k * y
        s3 += k * y * y * y
    aw = u.div_he(2 * sp * sw, 30000)
    bm = u.div_he(2 * sp * s3, 9_000_000_000 * disp)
    gm = kb + bm - kg
    fsc = u.div_he(fsm * 1000, disp)
    corr = gm - fsc
    return {"task_id": tid, "status": "valid", "aw_m2_x100": aw, "bm_mm": bm, "gm_mm": gm, "fsc_mm": fsc, "gm_corr_mm": corr, "gm_ok": corr > mg}

def _c_mfg_micro_hydro_penstock_yield(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    missing = [k for k in ("head_ft", "dia_in", "len_ft", "eff_pct", "min_q") if d.get(k) is None]
    if d.get("flow_bins") is None and d.get("flow_bins_csv") is None:
        missing.append("flow_bins")
    if missing:
        return u.need(tid, missing)
    hd = u.int_in(d.get("head_ft"), 1, 5000)
    di = u.int_in(d.get("dia_in"), 1, 120)
    ln = u.int_in(d.get("len_ft"), 0, 50000)
    ef = u.int_in(d.get("eff_pct"), 1, 100)
    mq = u.int_in(d.get("min_q"), 0, 100000)
    if None in (hd, di, ln, ef, mq):
        return u.inv(tid, "bad_int")
    pairs = []
    if d.get("flow_bins_csv") is not None:
        raw = d.get("flow_bins_csv")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_bin")
        rows = u.parse_csv(raw, ("month", "flow_cfs", "hours"), 50)
        if rows is None:
            return u.inv(tid, "bad_bin")
        for row in rows:
            if not isinstance(row, list) or len(row) < 3:
                return u.inv(tid, "bad_bin")
            qv = u.csv_int(row[1], 0, 100000)
            hv = u.csv_int(row[2], 0, 9000)
            if qv is None or hv is None:
                return u.inv(tid, "bad_bin")
            pairs.append((qv, hv))
    else:
        raw = d.get("flow_bins")
        if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
            return u.inv(tid, "bad_bin")
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_bin")
            qv = u.int_in(item.get("flow_cfs"), 0, 100000)
            hv = u.int_in(item.get("hours"), 0, 9000)
            if qv is None or hv is None:
                return u.inv(tid, "bad_bin")
            pairs.append((qv, hv))
    if not pairs:
        return u.inv(tid, "bad_bin")
    d5 = di * di * di * di * di
    cnt = 0
    hrs = 0
    nsum = 0
    enum = 0
    mx = 0
    for qv, hv in pairs:
        loss = u.div_he(126 * ln * qv * qv, d5)
        net = hd - loss
        if net < 0:
            net = 0
        if qv >= mq and net > 0:
            cnt += 1
            hrs += hv
            nsum += net
            enum += qv * net * hv
            if net > mx:
                mx = net
    out_mwh = u.div_he(enum * ef * 8464, 10000000000)
    avg = u.div_he(nsum, cnt) if cnt > 0 else 0
    return {"task_id": tid, "status": "valid", "annual_mwh": out_mwh, "active_bins": cnt,
            "total_hours": hrs, "mean_net_head_ft": avg, "max_net_head_ft": mx}

def _c_mfg_navisworks_clash_cluster_qa(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    missing = [k for k in ("radius_in", "clashes") if d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    rad = u.int_in(d.get("radius_in"), 1, 600)
    if rad is None:
        return u.inv(tid, "bad_int")
    raw = d.get("clashes")
    if not isinstance(raw, list) or len(raw) > 200:
        return u.inv(tid, "bad_clashes")
    pts = []
    excl = 0
    for c in raw:
        if not isinstance(c, dict):
            return u.inv(tid, "bad_clashes")
        px = u.int_in(c.get("x"), -1000000, 1000000)
        py = u.int_in(c.get("y"), -1000000, 1000000)
        pz = u.int_in(c.get("z"), -1000000, 1000000)
        tl = u.int_in(c.get("t"), 0, 100000)
        da = u.str_id(c.get("a"), 20)
        db = u.str_id(c.get("b"), 20)
        if None in (px, py, pz, tl, da, db):
            return u.inv(tid, "bad_clashes")
        if da not in ("MEP", "Struct") or db not in ("MEP", "Struct"):
            return u.inv(tid, "bad_discipline")
        if tl <= 250:
            excl += 1
            continue
        pts.append((px, py, pz, da, db))
    lim = rad * rad
    groups = []
    for px, py, pz, da, db in pts:
        hit = False
        for g in groups:
            ddx = px - g["x"]
            ddy = py - g["y"]
            ddz = pz - g["z"]
            if ddx * ddx + ddy * ddy + ddz * ddz <= lim:
                g["n"] += 1
                g["s"] = g["s"] or (da == "Struct" or db == "Struct")
                g["m"] = g["m"] or (da == "MEP" or db == "MEP")
                hit = True
                break
        if not hit:
            groups.append({"x": px, "y": py, "z": pz, "n": 1,
                           "s": (da == "Struct" or db == "Struct"),
                           "m": (da == "MEP" or db == "MEP")})
    n_struct = 0
    n_mep = 0
    for g in groups:
        if g["s"]:
            n_struct += 1
        elif g["m"]:
            n_mep += 1
    return {"task_id": tid, "status": "valid", "penetrations": len(groups),
            "hard_clashes": len(pts), "excluded": excl,
            "struct_clusters": n_struct, "mep_clusters": n_mep}

def _c_mfg_nds_timber_beam_adjust_calc(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = REQ_FIELDS.get(tid, ())
    missing = [k for k in req if d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    bounds = (("span", 1, 200), ("trib", 1, 100), ("dl", 0, 200), ("ll", 0, 400), ("b", 2, 24),
              ("d", 4, 48), ("fb", 100, 5000), ("fv", 20, 1000), ("fc", 100, 2000),
              ("e", 100000, 3000000), ("cd", 500, 2000), ("cm", 500, 2000), ("ct", 500, 2000),
              ("cl", 500, 2000), ("cf", 500, 2000), ("cr", 500, 2000))
    q = {}
    for k, lo, hi in bounds:
        n = u.int_in(d.get(k), lo, hi)
        if n is None:
            return u.inv(tid, "bad_int")
        q[k] = n
    span = q["span"]
    b = q["b"]
    dep = q["d"]
    fb_adj = u.div_he(q["fb"] * q["cd"] * q["cm"] * q["ct"] * q["cl"] * q["cf"] * q["cr"], 1000000000000000000)
    fv_adj = u.div_he(q["fv"] * q["cd"] * q["cm"] * q["ct"], 1000000000)
    fc_adj = u.div_he(q["fc"] * q["cm"] * q["ct"] * q["cr"], 1000000000)
    w = (q["dl"] + q["ll"]) * q["trib"]
    moment = u.div_he(w * span * span * 3, 2)
    fb_act = u.div_he(moment * 6, b * dep * dep)
    fv_act = u.div_he(3 * w * span, 4 * b * dep)
    lin = span * 12
    lin2 = lin * lin
    lin3 = lin2 * lin
    lin4 = lin3 * lin
    dep3 = dep * dep * dep
    defl_m = u.div_he(5 * w * lin4 * 1000, 384 * q["e"] * b * dep3)
    bend_ok = fb_act <= fb_adj
    shear_ok = fv_act <= fv_adj
    defl_ok = 5 * w * lin3 * 360 <= 384 * q["e"] * b * dep3
    return {"task_id": tid, "status": "valid", "fb_adj_psi": fb_adj, "fv_adj_psi": fv_adj,
            "fc_adj_psi": fc_adj, "fb_actual_psi": fb_act, "fv_actual_psi": fv_act,
            "defl_milli_in": defl_m, "bending_ok": bend_ok, "shear_ok": shear_ok,
            "defl_ok": defl_ok, "all_ok": bend_ok and shear_ok and defl_ok}

def _c_mfg_overhead_line_catenary_sag(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = REQ_FIELDS.get(tid, ())
    missing = [k for k in req if d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    specs = (("span", 1, 5000), ("w_mil", 1, 100000), ("ice_mil", 0, 100000), ("wind_mil", 0, 100000),
             ("t_warm", 50, 100000), ("t_ice", 50, 100000), ("attach_ft", 5, 500), ("min_clr_ft", 1, 500))
    q = {}
    for k, lo, hi in specs:
        n = u.int_in(d.get(k), lo, hi)
        if n is None:
            return u.inv(tid, "bad_int")
        q[k] = n
    L = q["span"]
    L2 = L * L
    warm_w = q["w_mil"]
    warm_t = q["t_warm"]
    ice_w = q["w_mil"] + q["ice_mil"] + q["wind_mil"]
    ice_t = q["t_ice"]
    sag_w = u.div_he(warm_w * L2 * (48000000 * warm_t * warm_t + warm_w * warm_w * L2), 384000000 * warm_t * warm_t * warm_t)
    sag_i = u.div_he(ice_w * L2 * (48000000 * ice_t * ice_t + ice_w * ice_w * L2), 384000000 * ice_t * ice_t * ice_t)
    clr_w = q["attach_ft"] * 1000 - sag_w
    clr_i = q["attach_ft"] * 1000 - sag_i
    min_c = q["min_clr_ft"] * 1000
    warm_ok = clr_w >= min_c
    ice_ok = clr_i >= min_c
    return {"task_id": tid, "status": "valid", "sag_warm_milli_ft": sag_w, "sag_ice_milli_ft": sag_i,
            "clr_warm_milli_ft": clr_w, "clr_ice_milli_ft": clr_i, "min_clr_milli_ft": min_c,
            "warm_ok": warm_ok, "ice_ok": ice_ok, "all_ok": warm_ok and ice_ok}

def _c_mfg_parking_garage_stall_geometry(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = REQ_FIELDS.get(tid, ())
    missing = [k for k in req if d.get(k) is None]
    if missing:
        return u.need(tid, missing)
    ang = u.int_in(d.get("angle_deg"), 0, 360)
    if ang not in (45, 60, 90):
        return u.inv(tid, "bad_angle")
    bounds = (("stall_w_in", 60, 144), ("stall_d_in", 120, 300), ("aisle_w_in", 100, 400),
              ("min_mod_in", 100, 800), ("tot", 1, 5000), ("compact", 0, 5000),
              ("ev", 0, 5000), ("min_compact_pct", 0, 100), ("min_ev_pct", 0, 100))
    q = {}
    for k, lo, hi in bounds:
        n = u.int_in(d.get(k), lo, hi)
        if n is None:
            return u.inv(tid, "bad_int")
        q[k] = n
    if q["compact"] > q["tot"] or q["ev"] > q["tot"]:
        return u.inv(tid, "bad_count")
    sin_tab = {45: 707, 60: 866, 90: 1000}
    cos_tab = {45: 707, 60: 500, 90: 0}
    proj = u.div_he(q["stall_d_in"] * sin_tab[ang] + q["stall_w_in"] * cos_tab[ang], 1000)
    mod = proj + q["aisle_w_in"]
    sqft = u.div_he(mod * q["stall_w_in"], 144)
    cpct = u.div_he(q["compact"] * 100, q["tot"])
    epct = u.div_he(q["ev"] * 100, q["tot"])
    mod_ok = mod >= q["min_mod_in"]
    comp_ok = cpct >= q["min_compact_pct"]
    ev_ok = epct >= q["min_ev_pct"]
    return {"task_id": tid, "status": "valid", "projection_in": proj, "module_w_in": mod,
            "sqft_per_stall": sqft, "compact_pct": cpct, "ev_pct": epct,
            "module_ok": mod_ok, "compact_ok": comp_ok, "ev_ok": ev_ok,
            "all_ok": mod_ok and comp_ok and ev_ok}

def _c_mfg_pid_isa51_tag_crossref_qa(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    keys = ("line_class", "up_class", "down_class", "tag", "orphan_loops")
    absent = [k for k in keys if k not in d]
    if absent:
        return u.need(tid, absent)
    a = u.int_in(d.get("line_class"), 1, 40)
    b = u.int_in(d.get("up_class"), 1, 40)
    c = u.int_in(d.get("down_class"), 1, 40)
    s = u.str_id(d.get("tag"), 20)
    o = u.int_in(d.get("orphan_loops"), 0, 10000)
    if a is None or b is None or c is None or s is None or o is None:
        return u.inv(tid, "bad_field")
    tag_ok = 0
    chunks = s.split("-")
    if len(chunks) == 2 and 2 <= len(chunks[0]) <= 4 and 2 <= len(chunks[1]) <= 4:
        left = 1
        for ch in chunks[0]:
            if not ("A" <= ch <= "Z"):
                left = 0
        right = 1
        for ch in chunks[1]:
            if not ("0" <= ch <= "9"):
                right = 0
        if left and right:
            tag_ok = 1
    return {"task_id": tid, "status": "valid", "spec_match": 1 if a == b and b == c else 0, "tag_ok": tag_ok, "loop_ok": 1 if o == 0 else 0}

def _c_mfg_pile_group_efficiency_block(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    keys = ("n", "p", "mx", "my", "x", "y", "sx2", "sy2", "q", "block_area", "pile_area")
    absent = [k for k in keys if k not in d]
    if absent:
        return u.need(tid, absent)
    n = u.int_in(d.get("n"), 1, 400)
    p = u.int_in(d.get("p"), 0, 1000000000)
    mx = u.int_in(d.get("mx"), 0, 1000000000000)
    my = u.int_in(d.get("my"), 0, 1000000000000)
    x = u.int_in(d.get("x"), 0, 100000)
    y = u.int_in(d.get("y"), 0, 100000)
    sx2 = u.int_in(d.get("sx2"), 1, 1000000000000)
    sy2 = u.int_in(d.get("sy2"), 1, 1000000000000)
    q = u.int_in(d.get("q"), 1, 1000000000)
    ba = u.int_in(d.get("block_area"), 1, 1000000000)
    pa = u.int_in(d.get("pile_area"), 1, 1000000000)
    if n is None or p is None or mx is None or my is None or x is None or y is None or sx2 is None or sy2 is None or q is None or ba is None or pa is None:
        return u.inv(tid, "bad_field")
    rmax = u.div_he(p, n) + u.div_he(mx * x, sx2) + u.div_he(my * y, sy2)
    eff = u.div_he(1000 * ba, n * pa)
    return {"task_id": tid, "status": "valid", "max_reaction": rmax, "eff_permille": eff, "ok": 1 if rmax <= q else 0}

def _c_mfg_process_energy_delta_h_train(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    keys = ("m", "cp", "dt", "latent", "rxn", "steam_lat", "cw_dt")
    absent = [k for k in keys if k not in d]
    if absent:
        return u.need(tid, absent)
    m = u.int_in(d.get("m"), 1, 10000000)
    cp = u.int_in(d.get("cp"), 1, 1000)
    dt = u.int_in(d.get("dt"), 1, 1000)
    lat = u.int_in(d.get("latent"), 0, 100000)
    rxn = u.int_in(d.get("rxn"), -100000, 100000)
    sl = u.int_in(d.get("steam_lat"), 1, 100000)
    cw = u.int_in(d.get("cw_dt"), 1, 100)
    if m is None or cp is None or dt is None or lat is None or rxn is None or sl is None or cw is None:
        return u.inv(tid, "bad_field")
    q = m * (cp * dt + lat + rxn)
    return {"task_id": tid, "status": "valid", "q_btu": q, "steam_lb_hr": u.div_he(q, sl), "cw_gpm": u.div_he(q, 500 * cw)}

def _c_mfg_process_mass_balance_recycle(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    keys = ("fresh_a", "fresh_b", "product", "purge", "vent", "recycle", "conv")
    absent = [k for k in keys if k not in d]
    if absent:
        return u.need(tid, absent)
    fa = u.int_in(d.get("fresh_a"), 1, 1000000000)
    fb = u.int_in(d.get("fresh_b"), 1, 1000000000)
    pr = u.int_in(d.get("product"), 0, 1000000000)
    pu = u.int_in(d.get("purge"), 0, 1000000000)
    ve = u.int_in(d.get("vent"), 0, 1000000000)
    re = u.int_in(d.get("recycle"), 0, 1000000000)
    cv = u.int_in(d.get("conv"), 0, 1000)
    if fa is None or fb is None or pr is None or pu is None or ve is None or re is None or cv is None:
        return u.inv(tid, "bad_field")
    total_in = fa + fb
    total_out = pr + pu + ve
    delta = abs(total_in - total_out)
    ppm = u.div_he(1000000 * delta, total_in)
    return {"task_id": tid, "status": "valid", "imbalance_ppm": ppm, "closure_ok": 1 if 1000000 * delta < 100 * total_in else 0, "conv_permille": cv}

def _c_mfg_psychrometric_moist_air_solve(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    keys = ("tdb", "rh", "patm")
    absent = [k for k in keys if k not in d]
    if absent:
        return u.need(tid, absent)
    tdb = u.int_in(d.get("tdb"), 40, 120)
    rh = u.int_in(d.get("rh"), 1, 100)
    patm = u.int_in(d.get("patm"), 50, 110)
    if tdb is None or rh is None or patm is None:
        return u.inv(tid, "bad_field")

    def psat(t):
        tc = u.div_he((t - 32) * 5000000, 9)
        xs = u.div_he(1727 * tc * 1000000000, 100 * (tc + 237300000))
        term = 1000000000
        total = 1000000000
        k = 1
        while k <= 40:
            term = (term * xs) // (1000000000 * k)
            total += term
            if term == 0:
                break
            k += 1
        return u.div_he(610780 * total, 1000000000)

    pws = psat(tdb)
    pa = patm * 1000000
    pv = u.div_he(pws * rh, 100)
    if pv >= pa or pv <= 0:
        return u.inv(tid, "bad_field")
    grains = u.div_he(7000 * 621945 * pv, 1000000 * (pa - pv))
    hm = 240 * tdb + u.div_he(grains * (1061000 + 444 * tdb), 7000)
    low = -100
    high = 200
    tdp = -100
    while low <= high:
        mid = (low + high) // 2
        if psat(mid) <= pv:
            tdp = mid
            low = mid + 1
        else:
            high = mid - 1
    tk = u.div_he((tdb * 100 + 45967) * 5000000, 900)
    fac = u.div_he(7000 * 1000000 + 1607858 * grains, 7000)
    vx = u.div_he(287042 * tk * fac, 1000000000000000 * patm)
    return {"task_id": tid, "status": "valid", "w_gr_lb": grains, "h_btu_lb_x1000": hm, "tdp_f": tdp, "v_m3_kg_x1000": vx}

VERIFIERS = {
    "mfg-ies-lumen-method-rcr-fc": _c_mfg_ies_lumen_method_rcr_fc,
    "mfg-ifc4-spatial-hierarchy-qa": _c_mfg_ifc4_spatial_hierarchy_qa,
    "mfg-intersection-sight-triangle": _c_mfg_intersection_sight_triangle,
    "mfg-ite-trip-gen-los-delay": _c_mfg_ite_trip_gen_los_delay,
    "mfg-lateral-earth-ka-kp-surcharge": _c_mfg_lateral_earth_ka_kp_surcharge,
    "mfg-leed-v41-we-ea-points-calc": _c_mfg_leed_v41_we_ea_points_calc,
    "mfg-leo-sat-eclipse-momentum": _c_mfg_leo_sat_eclipse_momentum,
    "mfg-lopa-sil-pfdavg-risk-check": _c_mfg_lopa_sil_pfdavg_risk_check,
    "mfg-mannings-storm-sewer-hgl": _c_mfg_mannings_storm_sewer_hgl,
    "mfg-marine-hydrostatics-gm-gz": _c_mfg_marine_hydrostatics_gm_gz,
    "mfg-micro-hydro-penstock-yield": _c_mfg_micro_hydro_penstock_yield,
    "mfg-navisworks-clash-cluster-qa": _c_mfg_navisworks_clash_cluster_qa,
    "mfg-nds-timber-beam-adjust-calc": _c_mfg_nds_timber_beam_adjust_calc,
    "mfg-overhead-line-catenary-sag": _c_mfg_overhead_line_catenary_sag,
    "mfg-parking-garage-stall-geometry": _c_mfg_parking_garage_stall_geometry,
    "mfg-pid-isa51-tag-crossref-qa": _c_mfg_pid_isa51_tag_crossref_qa,
    "mfg-pile-group-efficiency-block": _c_mfg_pile_group_efficiency_block,
    "mfg-process-energy-delta-h-train": _c_mfg_process_energy_delta_h_train,
    "mfg-process-mass-balance-recycle": _c_mfg_process_mass_balance_recycle,
    "mfg-psychrometric-moist-air-solve": _c_mfg_psychrometric_moist_air_solve,
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
    return []

def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
