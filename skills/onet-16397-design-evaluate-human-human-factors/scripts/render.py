#!/usr/bin/env python3
"""Deterministic renderer for onet-16397-design-evaluate-human-human-factors."""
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
import sys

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

    def fn_render_hfc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stations"], 1, 5000)
        eo = u.int_in(d["ergo_ok"], 0, 5000)
        lk = u.int_in(d["lift_kg"], 1, 200)
        mk = u.int_in(d["max_kg"], 1, 200)
        if None in (st, eo, lk, mk) or eo > st:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(eo * 10000, st)
        ov = max(0, lk - mk)
        return {
            "task_id": tid,
            "status": "valid",
            "ergo_bps": ebps,
            "lift_excess": ov,
            "ergo_pass": eo == st and ov == 0,
        }

    def fn_render_edc2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs"], 1, 50000)
        ad = u.int_in(d["appr_d"], 0, 50000)
        cd = u.int_in(d["cur_d"], 0, 50000)
        ec = u.int_in(d["err_cnt"], 0, 50000)
        if None in (dc, ad, cd, ec) or ad > dc or cd > dc:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ad * 10000, dc)
        cbps = u.div_he(cd * 10000, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "appr_bps": abps,
            "cur_bps": cbps,
            "doc_clean": ad == dc and cd == dc and ec == 0,
        }

    def fn_render_mmd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["specs"], 1, 5000)
        ro = u.int_in(d["rev_ok"], 0, 5000)
        fo = u.int_in(d["fab_ok"], 0, 5000)
        du = u.int_in(d["die_um"], 50, 50000)
        if None in (sp, ro, fo, du) or ro > sp or fo > sp:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, sp)
        fbps = u.div_he(fo * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rbps,
            "fab_bps": fbps,
            "mems_ready": ro == sp and fo == sp,
        }

    def fn_render_mml(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["cells"], 1, 50000)
        dr = u.int_in(d["drc_ok"], 0, 50000)
        lv = u.int_in(d["lvs_ok"], 0, 50000)
        ar = u.int_in(d["area_um2"], 100, 10**9)
        if None in (cl, dr, lv, ar) or dr > cl or lv > cl:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dr * 10000, cl)
        lbps = u.div_he(lv * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "drc_bps": dbps,
            "lvs_bps": lbps,
            "tapeout_ok": dr == cl and lv == cl,
        }

    def fn_render_nan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["batches"], 1, 5000)
        po = u.int_in(d["pure_ok"], 0, 5000)
        sn = u.int_in(d["size_nm"], 1, 10000)
        mn = u.int_in(d["max_nm"], 1, 10000)
        if None in (bt, po, sn, mn) or po > bt:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(po * 10000, bt)
        ov = max(0, sn - mn)
        return {
            "task_id": tid,
            "status": "valid",
            "pure_bps": pbps,
            "nm_excess": ov,
            "nano_pass": po == bt and ov == 0,
        }

    RENDER_FNS = {
        "onet-16397-design-evaluate-human-human-factors": fn_render_hfc,
        "onet-16492-create-maintain-formal-engineering-documents": fn_render_edc2,
        "onet-16502-develop-formal-documentation-microelectromechanic": fn_render_mmd,
        "onet-16503-create-schematics-physical-layouts-integrated": fn_render_mml,
        "onet-16544-design-engineer-nanomaterials-nanodevices-nano": fn_render_nan,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_wnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["turbines"], 1, 2000)
        so = u.int_in(d["space_ok"], 0, 2000)
        mw = u.int_in(d["mw_each"], 1, 50)
        mn = u.int_in(d["min_mw"], 1, 100000)
        if None in (tb, so, mw, mn) or so > tb:
            return u.inv(tid, "bad_input")
        tot_mw = tb * mw
        sbps = u.div_he(so * 10000, tb)
        return {
            "task_id": tid,
            "status": "valid",
            "total_mw": tot_mw,
            "space_bps": sbps,
            "farm_ready": so == tb and tot_mw >= mn,
        }

    def fn_render_sch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nd = u.int_in(d["nodes"], 1, 50000)
        mn = u.int_in(d["match_n"], 0, 50000)
        so = u.int_in(d["spec_ok"], 0, 50000)
        ms = u.int_in(d["miss_n"], 0, 50000)
        if None in (nd, mn, so, ms) or mn > nd or so > nd or ms > nd:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mn * 10000, nd)
        sbps = u.div_he(so * 10000, nd)
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "spec_bps": sbps,
            "sch_clean": mn == nd and so == nd and ms == 0,
        }

    def fn_render_mtr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["meters"], 1, 50000)
        ro = u.int_in(d["read_ok"], 0, 50000)
        ib = u.int_in(d["in_band"], 0, 50000)
        ec = u.int_in(d["err_cnt"], 0, 50000)
        if None in (mt, ro, ib, ec) or ro > mt or ib > ro:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, mt)
        ibps = u.div_he(ib * 10000, mt)
        return {
            "task_id": tid,
            "status": "valid",
            "read_bps": rbps,
            "band_bps": ibps,
            "log_pass": ib == mt and ec == 0,
        }

    def fn_render_man(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps"], 1, 5000)
        vs = u.int_in(d["ver_s"], 0, 5000)
        wo = u.int_in(d["warn_ok"], 0, 5000)
        gc = u.int_in(d["gap_cnt"], 0, 5000)
        if None in (st, vs, wo, gc) or vs > st or wo > st:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vs * 10000, st)
        wbps = u.div_he(wo * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "warn_bps": wbps,
            "manual_ok": vs == st and wo == st and gc == 0,
        }

    def fn_render_val(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prots"], 1, 5000)
        pp = u.int_in(d["pass_p"], 0, 5000)
        sp = u.int_in(d["sign_p"], 0, 5000)
        do = u.int_in(d["dev_open"], 0, 5000)
        if None in (pr, pp, sp, do) or pp > pr or sp > pp:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pp * 10000, pr)
        sbps = u.div_he(sp * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "sign_bps": sbps,
            "val_closed": sp == pr and do == 0,
        }

    RENDER_FNS = {
        "onet-16559-create-maintain-wind-farm-layouts": fn_render_wnd,
        "onet-16602-read-interpret-blueprints-schematics-specificatio": fn_render_sch,
        "onet-17866-record-report-operational-data-readings": fn_render_mtr,
        "onet-17869-read-interpret-instruction-manuals-technical": fn_render_man,
        "onet-18146-prepare-maintain-review-validation-compliance": fn_render_val,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_pqa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units_n"], 1, 500000)
        pu = u.int_in(d["pass_u"], 0, 500000)
        cd = u.int_in(d["crit_def"], 0, 500000)
        mb = u.int_in(d["min_bps"], 1, 10000)
        if None in (un, pu, cd, mb) or pu > un or cd > un - pu:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pu * 10000, un)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "fail_u": un - pu,
            "lot_accept": cd == 0 and pbps >= mb,
        }

    def fn_render_pdf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prints"], 1, 50000)
        cp = u.int_in(d["clean_p"], 0, 50000)
        sp = u.int_in(d["spots_n"], 0, 50000)
        bl = u.int_in(d["blurs_n"], 0, 50000)
        if None in (pr, cp, sp, bl) or cp > pr:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cp * 10000, pr)
        defs = sp + bl
        return {
            "task_id": tid,
            "status": "valid",
            "clean_bps": cbps,
            "defect_hits": defs,
            "batch_clean": cp == pr and defs == 0,
        }

    def fn_render_prc2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jb = u.int_in(d["jobs"], 1, 50000)
        qt = u.int_in(d["qty_tot"], 1, 10**7)
        mc = u.int_in(d["mat_cts"], 0, 10**10)
        cc = u.int_in(d["chg_cts"], 1, 10**10)
        if None in (jb, qt, mc, cc):
            return u.inv(tid, "bad_input")
        margin = cc - mc
        mbps = u.div_he(margin * 10000, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "margin_cts": margin,
            "margin_bps": mbps,
            "profitable": margin > 0,
        }

    def fn_render_oeq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jb = u.int_in(d["jobs"], 1, 50000)
        eo = u.int_in(d["eqp_ok"], 0, 50000)
        mo = u.int_in(d["mat_ok"], 0, 50000)
        lh = u.int_in(d["lead_h"], 1, 2000)
        if None in (jb, eo, mo, lh) or eo > jb or mo > jb:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(eo * 10000, jb)
        mbps = u.div_he(mo * 10000, jb)
        return {
            "task_id": tid,
            "status": "valid",
            "eqp_bps": ebps,
            "mat_bps": mbps,
            "ready_run": eo == jb and mo == jb and lh <= 48,
        }

    def fn_render_qap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["sops"], 1, 5000)
        ro = u.int_in(d["rev_ok"], 0, 5000)
        to = u.int_in(d["train_ok"], 0, 5000)
        ag = u.int_in(d["age_days"], 0, 3650)
        if None in (sp, ro, to, ag) or ro > sp or to > sp:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, sp)
        tbps = u.div_he(to * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rbps,
            "train_bps": tbps,
            "qms_ok": ro == sp and to == sp and ag <= 365,
        }

    RENDER_FNS = {
        "onet-18175-evaluate-manufactured-products-according-specific": fn_render_pqa,
        "onet-19466-examine-developed-prints-defects-broken": fn_render_pdf,
        "onet-19472-maintain-records-quantities-types-processing": fn_render_prc2,
        "onet-19480-read-orders-required-techniques-equipment": fn_render_oeq,
        "onet-20197-prepare-maintain-revise-quality-assurance": fn_render_qap,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_din(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items"], 1, 50000)
        ci = u.int_in(d["conf_it"], 0, 50000)
        to = u.int_in(d["test_ok"], 0, 50000)
        nr = u.int_in(d["ncr_cnt"], 0, 50000)
        if None in (it, ci, to, nr) or ci > it or to > it:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ci * 10000, it)
        tbps = u.div_he(to * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "conf_bps": cbps,
            "test_bps": tbps,
            "design_pass": ci == it and to == it and nr == 0,
        }

    def fn_render_aer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs"], 1, 10000)
        vr = u.int_in(d["ver_r"], 0, 10000)
        sf = u.int_in(d["sf_x100"], 50, 1000)
        ms = u.int_in(d["min_sf"], 100, 1000)
        if None in (rq, vr, sf, ms) or vr > rq:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, rq)
        margin = sf - ms
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "sf_margin": margin,
            "aero_pass": vr == rq and margin >= 0,
        }

    def fn_render_cfb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["parts"], 1, 10000)
        gc = u.int_in(d["gcode_ok"], 0, 10000)
        dr = u.int_in(d["dry_ok"], 0, 10000)
        tc = u.int_in(d["tool_cnt"], 1, 200)
        if None in (pt, gc, dr, tc) or gc > pt or dr > gc:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(gc * 10000, pt)
        dbps = u.div_he(dr * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "gcode_bps": gbps,
            "dry_bps": dbps,
            "ready_cut": dr == pt,
        }

    def fn_render_cad(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["models"], 1, 10000)
        co = u.int_in(d["cam_ok"], 0, 10000)
        cc = u.int_in(d["col_cnt"], 0, 10000)
        ro = u.int_in(d["rev_ok"], 0, 10000)
        if None in (md, co, cc, ro) or co > md or ro > md:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(co * 10000, md)
        rbps = u.div_he(ro * 10000, md)
        return {
            "task_id": tid,
            "status": "valid",
            "cam_bps": cbps,
            "rev_bps": rbps,
            "cad_ready": co == md and ro == md and cc == 0,
        }

    def fn_render_pin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pieces"], 1, 50000)
        ns = u.int_in(d["nested"], 0, 50000)
        yb = u.int_in(d["yield_bps"], 0, 10000)
        mb = u.int_in(d["min_bps"], 1, 10000)
        if None in (pc, ns, yb, mb) or ns > pc:
            return u.inv(tid, "bad_input")
        nbps = u.div_he(ns * 10000, pc)
        gap = max(0, mb - yb)
        return {
            "task_id": tid,
            "status": "valid",
            "nest_bps": nbps,
            "yield_gap": gap,
            "cut_ready": ns == pc and gap == 0,
        }

    RENDER_FNS = {
        "onet-20725-evaluate-product-data-design-inspections": fn_render_din,
        "onet-20726-develop-design-criteria-aeronautical-aerospace": fn_render_aer,
        "onet-20924-program-computer-numerical-control-cnc": fn_render_cfb,
        "onet-20925-use-computer-aided-design-cad": fn_render_cad,
        "onet-20930-input-specifications-computers-assist-pattern": fn_render_pin,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
