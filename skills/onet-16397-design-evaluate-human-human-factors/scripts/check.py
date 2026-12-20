#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16397-design-evaluate-human-human-factors."""
from __future__ import annotations
import re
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
  "onet-16397-design-evaluate-human-human-factors": "onet-16397-design-evaluate-human-human-factors",
  "onet-16492-create-maintain-formal-engineering-documents": "onet-16492-create-maintain-formal-engineering-documents",
  "onet-16502-develop-formal-documentation-microelectromechanic": "onet-16502-develop-formal-documentation-microelectromechanic",
  "onet-16503-create-schematics-physical-layouts-integrated": "onet-16503-create-schematics-physical-layouts-integrated",
  "onet-16544-design-engineer-nanomaterials-nanodevices-nano": "onet-16544-design-engineer-nanomaterials-nanodevices-nano",
  "onet-16559-create-maintain-wind-farm-layouts": "onet-16559-create-maintain-wind-farm-layouts",
  "onet-16602-read-interpret-blueprints-schematics-specificatio": "onet-16602-read-interpret-blueprints-schematics-specificatio",
  "onet-17866-record-report-operational-data-readings": "onet-17866-record-report-operational-data-readings",
  "onet-17869-read-interpret-instruction-manuals-technical": "onet-17869-read-interpret-instruction-manuals-technical",
  "onet-18146-prepare-maintain-review-validation-compliance": "onet-18146-prepare-maintain-review-validation-compliance",
  "onet-18175-evaluate-manufactured-products-according-specific": "onet-18175-evaluate-manufactured-products-according-specific",
  "onet-19466-examine-developed-prints-defects-broken": "onet-19466-examine-developed-prints-defects-broken",
  "onet-19472-maintain-records-quantities-types-processing": "onet-19472-maintain-records-quantities-types-processing",
  "onet-19480-read-orders-required-techniques-equipment": "onet-19480-read-orders-required-techniques-equipment",
  "onet-20197-prepare-maintain-revise-quality-assurance": "onet-20197-prepare-maintain-revise-quality-assurance",
  "onet-20725-evaluate-product-data-design-inspections": "onet-20725-evaluate-product-data-design-inspections",
  "onet-20726-develop-design-criteria-aeronautical-aerospace": "onet-20726-develop-design-criteria-aeronautical-aerospace",
  "onet-20924-program-computer-numerical-control-cnc": "onet-20924-program-computer-numerical-control-cnc",
  "onet-20925-use-computer-aided-design-cad": "onet-20925-use-computer-aided-design-cad",
  "onet-20930-input-specifications-computers-assist-pattern": "onet-20930-input-specifications-computers-assist-pattern"
}
REQ_FIELDS = {
  "onet-16397-design-evaluate-human-human-factors": [
    "stations",
    "ergo_ok",
    "lift_kg",
    "max_kg"
  ],
  "onet-16492-create-maintain-formal-engineering-documents": [
    "docs",
    "appr_d",
    "cur_d",
    "err_cnt"
  ],
  "onet-16502-develop-formal-documentation-microelectromechanic": [
    "specs",
    "rev_ok",
    "fab_ok",
    "die_um"
  ],
  "onet-16503-create-schematics-physical-layouts-integrated": [
    "cells",
    "drc_ok",
    "lvs_ok",
    "area_um2"
  ],
  "onet-16544-design-engineer-nanomaterials-nanodevices-nano": [
    "batches",
    "pure_ok",
    "size_nm",
    "max_nm"
  ],
  "onet-16559-create-maintain-wind-farm-layouts": [
    "turbines",
    "space_ok",
    "mw_each",
    "min_mw"
  ],
  "onet-16602-read-interpret-blueprints-schematics-specificatio": [
    "nodes",
    "match_n",
    "spec_ok",
    "miss_n"
  ],
  "onet-17866-record-report-operational-data-readings": [
    "meters",
    "read_ok",
    "in_band",
    "err_cnt"
  ],
  "onet-17869-read-interpret-instruction-manuals-technical": [
    "steps",
    "ver_s",
    "warn_ok",
    "gap_cnt"
  ],
  "onet-18146-prepare-maintain-review-validation-compliance": [
    "prots",
    "pass_p",
    "sign_p",
    "dev_open"
  ],
  "onet-18175-evaluate-manufactured-products-according-specific": [
    "units_n",
    "pass_u",
    "crit_def",
    "min_bps"
  ],
  "onet-19466-examine-developed-prints-defects-broken": [
    "prints",
    "clean_p",
    "spots_n",
    "blurs_n"
  ],
  "onet-19472-maintain-records-quantities-types-processing": [
    "jobs",
    "qty_tot",
    "mat_cts",
    "chg_cts"
  ],
  "onet-19480-read-orders-required-techniques-equipment": [
    "jobs",
    "eqp_ok",
    "mat_ok",
    "lead_h"
  ],
  "onet-20197-prepare-maintain-revise-quality-assurance": [
    "sops",
    "rev_ok",
    "train_ok",
    "age_days"
  ],
  "onet-20725-evaluate-product-data-design-inspections": [
    "items",
    "conf_it",
    "test_ok",
    "ncr_cnt"
  ],
  "onet-20726-develop-design-criteria-aeronautical-aerospace": [
    "reqs",
    "ver_r",
    "sf_x100",
    "min_sf"
  ],
  "onet-20924-program-computer-numerical-control-cnc": [
    "parts",
    "gcode_ok",
    "dry_ok",
    "tool_cnt"
  ],
  "onet-20925-use-computer-aided-design-cad": [
    "models",
    "cam_ok",
    "col_cnt",
    "rev_ok"
  ],
  "onet-20930-input-specifications-computers-assist-pattern": [
    "pieces",
    "nested",
    "yield_bps",
    "min_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16397-design-evaluate-human-human-factors": [
    "ergo_ok",
    "lift_kg",
    "max_kg",
    "stations"
  ],
  "onet-16492-create-maintain-formal-engineering-documents": [
    "appr_d",
    "cur_d",
    "docs",
    "err_cnt"
  ],
  "onet-16502-develop-formal-documentation-microelectromechanic": [
    "die_um",
    "fab_ok",
    "rev_ok",
    "specs"
  ],
  "onet-16503-create-schematics-physical-layouts-integrated": [
    "area_um2",
    "cells",
    "drc_ok",
    "lvs_ok"
  ],
  "onet-16544-design-engineer-nanomaterials-nanodevices-nano": [
    "batches",
    "max_nm",
    "pure_ok",
    "size_nm"
  ],
  "onet-16559-create-maintain-wind-farm-layouts": [
    "min_mw",
    "mw_each",
    "space_ok",
    "turbines"
  ],
  "onet-16602-read-interpret-blueprints-schematics-specificatio": [
    "match_n",
    "miss_n",
    "nodes",
    "spec_ok"
  ],
  "onet-17866-record-report-operational-data-readings": [
    "err_cnt",
    "in_band",
    "meters",
    "read_ok"
  ],
  "onet-17869-read-interpret-instruction-manuals-technical": [
    "gap_cnt",
    "steps",
    "ver_s",
    "warn_ok"
  ],
  "onet-18146-prepare-maintain-review-validation-compliance": [
    "dev_open",
    "pass_p",
    "prots",
    "sign_p"
  ],
  "onet-18175-evaluate-manufactured-products-according-specific": [
    "crit_def",
    "min_bps",
    "pass_u",
    "units_n"
  ],
  "onet-19466-examine-developed-prints-defects-broken": [
    "blurs_n",
    "clean_p",
    "prints",
    "spots_n"
  ],
  "onet-19472-maintain-records-quantities-types-processing": [
    "chg_cts",
    "jobs",
    "mat_cts",
    "qty_tot"
  ],
  "onet-19480-read-orders-required-techniques-equipment": [
    "eqp_ok",
    "jobs",
    "lead_h",
    "mat_ok"
  ],
  "onet-20197-prepare-maintain-revise-quality-assurance": [
    "age_days",
    "rev_ok",
    "sops",
    "train_ok"
  ],
  "onet-20725-evaluate-product-data-design-inspections": [
    "conf_it",
    "items",
    "ncr_cnt",
    "test_ok"
  ],
  "onet-20726-develop-design-criteria-aeronautical-aerospace": [
    "min_sf",
    "reqs",
    "sf_x100",
    "ver_r"
  ],
  "onet-20924-program-computer-numerical-control-cnc": [
    "dry_ok",
    "gcode_ok",
    "parts",
    "tool_cnt"
  ],
  "onet-20925-use-computer-aided-design-cad": [
    "cam_ok",
    "col_cnt",
    "models",
    "rev_ok"
  ],
  "onet-20930-input-specifications-computers-assist-pattern": [
    "min_bps",
    "nested",
    "pieces",
    "yield_bps"
  ]
}.items()}
CSV_MODES = {}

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
        return _check_envelope(tid, {})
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():

    def fn_check_hfc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stations"], 1, 5000)
        e = u.int_in(d["ergo_ok"], 0, 5000)
        l = u.int_in(d["lift_kg"], 1, 200)
        m = u.int_in(d["max_kg"], 1, 200)
        if any(v is None for v in (s, e, l, m)) or e > s:
            return u.inv(tid, "bad_input")
        rate = rhe(e * 10000, s)
        ex = l - m if l > m else 0
        res = {"task_id": tid, "status": "valid"}
        res["ergo_bps"] = rate
        res["lift_excess"] = ex
        res["ergo_pass"] = (e == s) and (l <= m)
        return res

    def fn_check_edc2(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["docs"], 1, 50000)
        a = u.int_in(d["appr_d"], 0, 50000)
        c = u.int_in(d["cur_d"], 0, 50000)
        e = u.int_in(d["err_cnt"], 0, 50000)
        if any(v is None for v in (n, a, c, e)) or a > n or c > n:
            return u.inv(tid, "bad_input")
        ra = rhe(a * 10000, n)
        rc = rhe(c * 10000, n)
        out = {"task_id": tid, "status": "valid"}
        out["appr_bps"] = ra
        out["cur_bps"] = rc
        out["doc_clean"] = (a == n) and (c == n) and (e == 0)
        return out

    def fn_check_mmd(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["specs"], 1, 5000)
        r = u.int_in(d["rev_ok"], 0, 5000)
        f = u.int_in(d["fab_ok"], 0, 5000)
        du = u.int_in(d["die_um"], 50, 50000)
        if any(v is None for v in (s, r, f, du)) or r > s or f > s:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, s)
        rf = rhe(f * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["rev_bps"] = rr
        res["fab_bps"] = rf
        res["mems_ready"] = (r == s) and (f == s)
        return res

    def fn_check_mml(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cells"], 1, 50000)
        dr = u.int_in(d["drc_ok"], 0, 50000)
        l = u.int_in(d["lvs_ok"], 0, 50000)
        a = u.int_in(d["area_um2"], 100, 10**9)
        if any(v is None for v in (c, dr, l, a)) or dr > c or l > c:
            return u.inv(tid, "bad_input")
        rd = rhe(dr * 10000, c)
        rl = rhe(l * 10000, c)
        out = {"task_id": tid, "status": "valid"}
        out["drc_bps"] = rd
        out["lvs_bps"] = rl
        out["tapeout_ok"] = (dr == c) and (l == c)
        return out

    def fn_check_nan(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["batches"], 1, 5000)
        p = u.int_in(d["pure_ok"], 0, 5000)
        s = u.int_in(d["size_nm"], 1, 10000)
        m = u.int_in(d["max_nm"], 1, 10000)
        if any(v is None for v in (b, p, s, m)) or p > b:
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, b)
        ex = s - m if s > m else 0
        res = {"task_id": tid, "status": "valid"}
        res["pure_bps"] = rate
        res["nm_excess"] = ex
        res["nano_pass"] = (p == b) and (s <= m)
        return res

    CHECK_FNS = {
        "onet-16397-design-evaluate-human-human-factors": fn_check_hfc,
        "onet-16492-create-maintain-formal-engineering-documents": fn_check_edc2,
        "onet-16502-develop-formal-documentation-microelectromechanic": fn_check_mmd,
        "onet-16503-create-schematics-physical-layouts-integrated": fn_check_mml,
        "onet-16544-design-engineer-nanomaterials-nanodevices-nano": fn_check_nan,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_wnd(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["turbines"], 1, 2000)
        s = u.int_in(d["space_ok"], 0, 2000)
        w = u.int_in(d["mw_each"], 1, 50)
        m = u.int_in(d["min_mw"], 1, 100000)
        if any(v is None for v in (t, s, w, m)) or s > t:
            return u.inv(tid, "bad_input")
        cap = w * t
        rate = rhe(s * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["total_mw"] = cap
        res["space_bps"] = rate
        res["farm_ready"] = (s == t) and (cap >= m)
        return res

    def fn_check_sch(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nodes"], 1, 50000)
        m = u.int_in(d["match_n"], 0, 50000)
        s = u.int_in(d["spec_ok"], 0, 50000)
        x = u.int_in(d["miss_n"], 0, 50000)
        if any(v is None for v in (n, m, s, x)) or max(m, s, x) > n:
            return u.inv(tid, "bad_input")
        rm = rhe(m * 10000, n)
        rs = rhe(s * 10000, n)
        out = {"task_id": tid, "status": "valid"}
        out["match_bps"] = rm
        out["spec_bps"] = rs
        out["sch_clean"] = (m == n) and (s == n) and (x == 0)
        return out

    def fn_check_mtr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["meters"], 1, 50000)
        r = u.int_in(d["read_ok"], 0, 50000)
        b = u.int_in(d["in_band"], 0, 50000)
        e = u.int_in(d["err_cnt"], 0, 50000)
        if any(v is None for v in (m, r, b, e)) or r > m or b > r:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, m)
        rb = rhe(b * 10000, m)
        res = {"task_id": tid, "status": "valid"}
        res["read_bps"] = rr
        res["band_bps"] = rb
        res["log_pass"] = (b == m) and (e == 0)
        return res

    def fn_check_man(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["steps"], 1, 5000)
        v = u.int_in(d["ver_s"], 0, 5000)
        w = u.int_in(d["warn_ok"], 0, 5000)
        g = u.int_in(d["gap_cnt"], 0, 5000)
        if any(x is None for x in (s, v, w, g)) or v > s or w > s:
            return u.inv(tid, "bad_input")
        rv = rhe(v * 10000, s)
        rw = rhe(w * 10000, s)
        out = {"task_id": tid, "status": "valid"}
        out["ver_bps"] = rv
        out["warn_bps"] = rw
        out["manual_ok"] = (v == s) and (w == s) and (g == 0)
        return out

    def fn_check_val(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["prots"], 1, 5000)
        p = u.int_in(d["pass_p"], 0, 5000)
        s = u.int_in(d["sign_p"], 0, 5000)
        dv = u.int_in(d["dev_open"], 0, 5000)
        if any(v is None for v in (n, p, s, dv)) or p > n or s > p:
            return u.inv(tid, "bad_input")
        rp = rhe(p * 10000, n)
        rs = rhe(s * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rp
        res["sign_bps"] = rs
        res["val_closed"] = (s == n) and (dv == 0)
        return res

    CHECK_FNS = {
        "onet-16559-create-maintain-wind-farm-layouts": fn_check_wnd,
        "onet-16602-read-interpret-blueprints-schematics-specificatio": fn_check_sch,
        "onet-17866-record-report-operational-data-readings": fn_check_mtr,
        "onet-17869-read-interpret-instruction-manuals-technical": fn_check_man,
        "onet-18146-prepare-maintain-review-validation-compliance": fn_check_val,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_pqa(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["units_n"], 1, 500000)
        p = u.int_in(d["pass_u"], 0, 500000)
        c = u.int_in(d["crit_def"], 0, 500000)
        m = u.int_in(d["min_bps"], 1, 10000)
        if any(v is None for v in (n, p, c, m)) or p > n or c > n - p:
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, n)
        bad = n - p
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rate
        res["fail_u"] = bad
        res["lot_accept"] = (c == 0) and (rate >= m)
        return res

    def fn_check_pdf(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prints"], 1, 50000)
        c = u.int_in(d["clean_p"], 0, 50000)
        s = u.int_in(d["spots_n"], 0, 50000)
        b = u.int_in(d["blurs_n"], 0, 50000)
        if any(v is None for v in (p, c, s, b)) or c > p:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, p)
        tot = s + b
        out = {"task_id": tid, "status": "valid"}
        out["clean_bps"] = rate
        out["defect_hits"] = tot
        out["batch_clean"] = (c == p) and (tot == 0)
        return out

    def fn_check_prc2(tid, d, u):
        def rhe(n, q):
            sgn = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sgn * r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        j = u.int_in(d["jobs"], 1, 50000)
        q = u.int_in(d["qty_tot"], 1, 10**7)
        m = u.int_in(d["mat_cts"], 0, 10**10)
        c = u.int_in(d["chg_cts"], 1, 10**10)
        if any(v is None for v in (j, q, m, c)):
            return u.inv(tid, "bad_input")
        prof = c - m
        rate = rhe(prof * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["margin_cts"] = prof
        res["margin_bps"] = rate
        res["profitable"] = c > m
        return res

    def fn_check_oeq(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        j = u.int_in(d["jobs"], 1, 50000)
        e = u.int_in(d["eqp_ok"], 0, 50000)
        m = u.int_in(d["mat_ok"], 0, 50000)
        l = u.int_in(d["lead_h"], 1, 2000)
        if any(v is None for v in (j, e, m, l)) or e > j or m > j:
            return u.inv(tid, "bad_input")
        re_ = rhe(e * 10000, j)
        rm = rhe(m * 10000, j)
        out = {"task_id": tid, "status": "valid"}
        out["eqp_bps"] = re_
        out["mat_bps"] = rm
        out["ready_run"] = (e == j) and (m == j) and (l <= 48)
        return out

    def fn_check_qap(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sops"], 1, 5000)
        r = u.int_in(d["rev_ok"], 0, 5000)
        t = u.int_in(d["train_ok"], 0, 5000)
        a = u.int_in(d["age_days"], 0, 3650)
        if any(v is None for v in (s, r, t, a)) or r > s or t > s:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, s)
        rt = rhe(t * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["rev_bps"] = rr
        res["train_bps"] = rt
        res["qms_ok"] = (r == s) and (t == s) and (a <= 365)
        return res

    CHECK_FNS = {
        "onet-18175-evaluate-manufactured-products-according-specific": fn_check_pqa,
        "onet-19466-examine-developed-prints-defects-broken": fn_check_pdf,
        "onet-19472-maintain-records-quantities-types-processing": fn_check_prc2,
        "onet-19480-read-orders-required-techniques-equipment": fn_check_oeq,
        "onet-20197-prepare-maintain-revise-quality-assurance": fn_check_qap,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_din(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["items"], 1, 50000)
        c = u.int_in(d["conf_it"], 0, 50000)
        t = u.int_in(d["test_ok"], 0, 50000)
        r = u.int_in(d["ncr_cnt"], 0, 50000)
        if any(v is None for v in (n, c, t, r)) or c > n or t > n:
            return u.inv(tid, "bad_input")
        rc = rhe(c * 10000, n)
        rt = rhe(t * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["conf_bps"] = rc
        res["test_bps"] = rt
        res["design_pass"] = (c == n) and (t == n) and (r == 0)
        return res

    def fn_check_aer(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["reqs"], 1, 10000)
        v = u.int_in(d["ver_r"], 0, 10000)
        s = u.int_in(d["sf_x100"], 50, 1000)
        m = u.int_in(d["min_sf"], 100, 1000)
        if any(x is None for x in (r, v, s, m)) or v > r:
            return u.inv(tid, "bad_input")
        rate = rhe(v * 10000, r)
        diff = s - m
        out = {"task_id": tid, "status": "valid"}
        out["ver_bps"] = rate
        out["sf_margin"] = diff
        out["aero_pass"] = (v == r) and (s >= m)
        return out

    def fn_check_cfb(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["parts"], 1, 10000)
        g = u.int_in(d["gcode_ok"], 0, 10000)
        dr = u.int_in(d["dry_ok"], 0, 10000)
        t = u.int_in(d["tool_cnt"], 1, 200)
        if any(v is None for v in (p, g, dr, t)) or g > p or dr > g:
            return u.inv(tid, "bad_input")
        rg = rhe(g * 10000, p)
        rd = rhe(dr * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["gcode_bps"] = rg
        res["dry_bps"] = rd
        res["ready_cut"] = dr == p
        return res

    def fn_check_cad(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["models"], 1, 10000)
        c = u.int_in(d["cam_ok"], 0, 10000)
        x = u.int_in(d["col_cnt"], 0, 10000)
        r = u.int_in(d["rev_ok"], 0, 10000)
        if any(v is None for v in (m, c, x, r)) or c > m or r > m:
            return u.inv(tid, "bad_input")
        rc = rhe(c * 10000, m)
        rr = rhe(r * 10000, m)
        out = {"task_id": tid, "status": "valid"}
        out["cam_bps"] = rc
        out["rev_bps"] = rr
        out["cad_ready"] = (c == m) and (r == m) and (x == 0)
        return out

    def fn_check_pin(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pieces"], 1, 50000)
        n = u.int_in(d["nested"], 0, 50000)
        y = u.int_in(d["yield_bps"], 0, 10000)
        m = u.int_in(d["min_bps"], 1, 10000)
        if any(v is None for v in (p, n, y, m)) or n > p:
            return u.inv(tid, "bad_input")
        rate = rhe(n * 10000, p)
        short = m - y if m > y else 0
        res = {"task_id": tid, "status": "valid"}
        res["nest_bps"] = rate
        res["yield_gap"] = short
        res["cut_ready"] = (n == p) and (y >= m)
        return res

    CHECK_FNS = {
        "onet-20725-evaluate-product-data-design-inspections": fn_check_din,
        "onet-20726-develop-design-criteria-aeronautical-aerospace": fn_check_aer,
        "onet-20924-program-computer-numerical-control-cnc": fn_check_cfb,
        "onet-20925-use-computer-aided-design-cad": fn_check_cad,
        "onet-20930-input-specifications-computers-assist-pattern": fn_check_pin,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Design or evaluate human work systems": "onet-16397-design-evaluate-human-human-factors",
  "Create or maintain formal engineering documents": "onet-16492-create-maintain-formal-engineering-documents",
  "Develop formal documentation for microelectromechanical systems (MEMS) devices": "onet-16502-develop-formal-documentation-microelectromechanic",
  "Create schematics and physical layouts of integrated microelectromechanical systems (MEMS) components or packaged": "onet-16503-create-schematics-physical-layouts-integrated",
  "Design or engineer nanomaterials, nanodevices, nano-enabled products, or nanosystems": "onet-16544-design-engineer-nanomaterials-nanodevices-nano",
  "Create or maintain wind farm layouts, schematics, or other visual documentation for wind farms": "onet-16559-create-maintain-wind-farm-layouts",
  "Read and interpret blueprints, schematics, work specifications, drawings, or charts": "onet-16602-read-interpret-blueprints-schematics-specificatio",
  "Record or report operational data, such as readings on meters, instruments, and gauges": "onet-17866-record-report-operational-data-readings",
  "Read and interpret instruction manuals or technical drawings related": "onet-17869-read-interpret-instruction-manuals-technical",
  "Prepare, maintain, or review validation and compliance documentation": "onet-18146-prepare-maintain-review-validation-compliance",
  "Evaluate manufactured products according to specifications and quality standards": "onet-18175-evaluate-manufactured-products-according-specific",
  "Examine developed prints for defects, such as broken lines, spots, or blurs": "onet-19466-examine-developed-prints-defects-broken",
  "Maintain records, such as quantities or types of processing completed, materials used, or customer charges": "onet-19472-maintain-records-quantities-types-processing",
  "Read work orders to determine required processes, techniques, materials, or equipment": "onet-19480-read-orders-required-techniques-equipment",
  "Prepare, maintain, or revise quality assurance documentation or procedures": "onet-20197-prepare-maintain-revise-quality-assurance",
  "Evaluate product data or design from inspections or reports for conformance to engineering principles": "onet-20725-evaluate-product-data-design-inspections",
  "Develop design criteria for aeronautical or aerospace products or systems": "onet-20726-develop-design-criteria-aeronautical-aerospace",
  "Program computer numerical control (CNC) machines to fabricate model parts": "onet-20924-program-computer-numerical-control-cnc",
  "Use computer-aided design (CAD) and computer-aided manufacturing (CAM) software or hardware": "onet-20925-use-computer-aided-design-cad",
  "Input specifications into computers to assist with pattern design and pattern cutting": "onet-20930-input-specifications-computers-assist-pattern"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
