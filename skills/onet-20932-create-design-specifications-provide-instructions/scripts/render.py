#!/usr/bin/env python3
"""Deterministic renderer for onet-20932-create-design-specifications-provide-instructions."""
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
  "onet-20932-create-design-specifications-provide-instructions": "onet-20932-create-design-specifications-provide-instructions",
  "onet-20960-identify-opportunities-implement-changes-improve": "onet-20960-identify-opportunities-implement-changes-improve",
  "onet-20962-root-causes-failures-recommend-changes": "onet-20962-root-causes-failures-recommend-changes",
  "onet-21900-prepare-direct-preparation-product-layouts": "onet-21900-prepare-direct-preparation-product-layouts",
  "onet-21989-compile-maintain-records-documenting-engineering": "onet-21989-compile-maintain-records-documenting-engineering",
  "onet-21997-produce-electronics-drawings-graphics-representin": "onet-21997-produce-electronics-drawings-graphics-representin",
  "onet-21999-design-modify-engineering-schematics-electrical": "onet-21999-design-modify-engineering-schematics-electrical",
  "onet-22016-produce-electrical-electronic-mechanical-drawings": "onet-22016-produce-electrical-electronic-mechanical-drawings",
  "onet-22021-translate-electromechanical-drawings-design-speci": "onet-22021-translate-electromechanical-drawings-design-speci",
  "onet-22031-develop-implement-programs-address-problems": "onet-22031-develop-implement-programs-address-problems",
  "onet-22032-develop-production-inventory-quality-assurance": "onet-22032-develop-production-inventory-quality-assurance",
  "onet-22034-identify-opportunities-improvements-quality-cost": "onet-22034-identify-opportunities-improvements-quality-cost",
  "onet-22038-prepare-layouts-drawings-sketches-machinery": "onet-22038-prepare-layouts-drawings-sketches-machinery",
  "onet-22082-interpret-engineering-sketches-specifications-dra": "onet-22082-interpret-engineering-sketches-specifications-dra",
  "onet-22125-enter-global-positioning-gps-data": "onet-22125-enter-global-positioning-gps-data",
  "onet-22128-prepare-topographic-contour-maps-land": "onet-22128-prepare-topographic-contour-maps-land",
  "onet-22129-record-survey-measurements-descriptive-data": "onet-22129-record-survey-measurements-descriptive-data",
  "onet-23616-prepare-submit-compliance-operational-safety": "onet-23616-prepare-submit-compliance-operational-safety",
  "onet-23618-trace-electrical-circuitry-compliance-electrical": "onet-23618-trace-electrical-circuitry-compliance-electrical",
  "onet-23619-verify-well-field-monitoring-data": "onet-23619-verify-well-field-monitoring-data"
}
REQ_FIELDS = {
  "onet-20932-create-design-specifications-provide-instructions": [
    "specs",
    "revs",
    "pages",
    "sign_cnt"
  ],
  "onet-20960-identify-opportunities-implement-changes-improve": [
    "base_ms",
    "new_ms",
    "runs_day",
    "impl_cost"
  ],
  "onet-20962-root-causes-failures-recommend-changes": [
    "fails",
    "traced",
    "fixes",
    "open_act"
  ],
  "onet-21900-prepare-direct-preparation-product-layouts": [
    "len_mm",
    "wid_mm",
    "zones",
    "aisle_mm"
  ],
  "onet-21989-compile-maintain-records-documenting-engineering": [
    "docs",
    "indexed",
    "audits",
    "gaps"
  ],
  "onet-21997-produce-electronics-drawings-graphics-representin": [
    "sheets",
    "comps",
    "nets",
    "errs"
  ],
  "onet-21999-design-modify-engineering-schematics-electrical": [
    "volts",
    "amps_ma",
    "max_mw",
    "layers"
  ],
  "onet-22016-produce-electrical-electronic-mechanical-drawings": [
    "views",
    "dims",
    "tols",
    "checked"
  ],
  "onet-22021-translate-electromechanical-drawings-design-speci": [
    "parts",
    "mapped",
    "bom_ln",
    "mismat"
  ],
  "onet-22031-develop-implement-programs-address-problems": [
    "issues",
    "solved",
    "budget",
    "spent"
  ],
  "onet-22032-develop-production-inventory-quality-assurance": [
    "lots",
    "passed",
    "stock",
    "min_stk"
  ],
  "onet-22034-identify-opportunities-improvements-quality-cost": [
    "old_c",
    "new_c",
    "units",
    "def_drop"
  ],
  "onet-22038-prepare-layouts-drawings-sketches-machinery": [
    "machs",
    "bay_m2",
    "req_m2",
    "clr_mm"
  ],
  "onet-22082-interpret-engineering-sketches-specifications-dra": [
    "nom_um",
    "meas_um",
    "tol_um",
    "samples"
  ],
  "onet-22125-enter-global-positioning-gps-data": [
    "pts",
    "fixed",
    "hdop_cm",
    "max_cm"
  ],
  "onet-22128-prepare-topographic-contour-maps-land": [
    "min_m",
    "max_m",
    "step_m",
    "area_ha"
  ],
  "onet-22129-record-survey-measurements-descriptive-data": [
    "shots",
    "closed_mm",
    "max_mm",
    "sta_cnt"
  ],
  "onet-23616-prepare-submit-compliance-operational-safety": [
    "checks",
    "passed",
    "hazards",
    "days_due"
  ],
  "onet-23618-trace-electrical-circuitry-compliance-electrical": [
    "brnch",
    "traced",
    "faults",
    "load_a"
  ],
  "onet-23619-verify-well-field-monitoring-data": [
    "wells",
    "logs",
    "ppm_val",
    "ppm_lim"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-20932-create-design-specifications-provide-instructions": [
    "pages",
    "revs",
    "sign_cnt",
    "specs"
  ],
  "onet-20960-identify-opportunities-implement-changes-improve": [
    "base_ms",
    "impl_cost",
    "new_ms",
    "runs_day"
  ],
  "onet-20962-root-causes-failures-recommend-changes": [
    "fails",
    "fixes",
    "open_act",
    "traced"
  ],
  "onet-21900-prepare-direct-preparation-product-layouts": [
    "aisle_mm",
    "len_mm",
    "wid_mm",
    "zones"
  ],
  "onet-21989-compile-maintain-records-documenting-engineering": [
    "audits",
    "docs",
    "gaps",
    "indexed"
  ],
  "onet-21997-produce-electronics-drawings-graphics-representin": [
    "comps",
    "errs",
    "nets",
    "sheets"
  ],
  "onet-21999-design-modify-engineering-schematics-electrical": [
    "amps_ma",
    "layers",
    "max_mw",
    "volts"
  ],
  "onet-22016-produce-electrical-electronic-mechanical-drawings": [
    "checked",
    "dims",
    "tols",
    "views"
  ],
  "onet-22021-translate-electromechanical-drawings-design-speci": [
    "bom_ln",
    "mapped",
    "mismat",
    "parts"
  ],
  "onet-22031-develop-implement-programs-address-problems": [
    "budget",
    "issues",
    "solved",
    "spent"
  ],
  "onet-22032-develop-production-inventory-quality-assurance": [
    "lots",
    "min_stk",
    "passed",
    "stock"
  ],
  "onet-22034-identify-opportunities-improvements-quality-cost": [
    "def_drop",
    "new_c",
    "old_c",
    "units"
  ],
  "onet-22038-prepare-layouts-drawings-sketches-machinery": [
    "bay_m2",
    "clr_mm",
    "machs",
    "req_m2"
  ],
  "onet-22082-interpret-engineering-sketches-specifications-dra": [
    "meas_um",
    "nom_um",
    "samples",
    "tol_um"
  ],
  "onet-22125-enter-global-positioning-gps-data": [
    "fixed",
    "hdop_cm",
    "max_cm",
    "pts"
  ],
  "onet-22128-prepare-topographic-contour-maps-land": [
    "area_ha",
    "max_m",
    "min_m",
    "step_m"
  ],
  "onet-22129-record-survey-measurements-descriptive-data": [
    "closed_mm",
    "max_mm",
    "shots",
    "sta_cnt"
  ],
  "onet-23616-prepare-submit-compliance-operational-safety": [
    "checks",
    "days_due",
    "hazards",
    "passed"
  ],
  "onet-23618-trace-electrical-circuitry-compliance-electrical": [
    "brnch",
    "faults",
    "load_a",
    "traced"
  ],
  "onet-23619-verify-well-field-monitoring-data": [
    "logs",
    "ppm_lim",
    "ppm_val",
    "wells"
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

    def fn_render_dsp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["specs"], 1, 5000)
        rv = u.int_in(d["revs"], 0, 50000)
        pg = u.int_in(d["pages"], 1, 200000)
        sg = u.int_in(d["sign_cnt"], 0, 5000)
        if None in (sp, rv, pg, sg):
            return u.inv(tid, "bad_input")
        avg_p = u.div_he(pg, sp)
        rbps = u.div_he(rv * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_pages": avg_p,
            "rev_bps": rbps,
            "all_signed": sg >= sp,
        }

    def fn_render_imp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bm = u.int_in(d["base_ms"], 1, 10**6)
        nm = u.int_in(d["new_ms"], 1, 10**6)
        rd = u.int_in(d["runs_day"], 1, 100000)
        ic = u.int_in(d["impl_cost"], 0, 10**7)
        if None in (bm, nm, rd, ic):
            return u.inv(tid, "bad_input")
        sv = bm - nm
        gbps = u.div_he(sv * 10000, bm)
        return {
            "task_id": tid,
            "status": "valid",
            "saved_ms": sv,
            "gain_bps": gbps,
            "improved": sv > 0,
        }

    def fn_render_rca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["fails"], 1, 50000)
        tr = u.int_in(d["traced"], 0, 50000)
        fx = u.int_in(d["fixes"], 0, 50000)
        oa = u.int_in(d["open_act"], 0, 50000)
        if None in (fl, tr, fx, oa) or tr > fl:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tr * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "trace_bps": tbps,
            "untraced": fl - tr,
            "rca_closed": oa == 0 and fx >= tr,
        }

    def fn_render_pla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lm = u.int_in(d["len_mm"], 100, 100000)
        wm = u.int_in(d["wid_mm"], 100, 100000)
        zn = u.int_in(d["zones"], 1, 500)
        am = u.int_in(d["aisle_mm"], 0, 50000)
        if None in (lm, wm, zn, am) or am >= wm:
            return u.inv(tid, "bad_input")
        nw = wm - am
        ac = u.div_he(lm * nw, 100)
        zc = u.div_he(ac, zn)
        return {
            "task_id": tid,
            "status": "valid",
            "net_wid_mm": nw,
            "area_cm2": ac,
            "zone_cm2": zc,
        }

    def fn_render_ere(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs"], 1, 50000)
        ix = u.int_in(d["indexed"], 0, 50000)
        au = u.int_in(d["audits"], 1, 5000)
        gp = u.int_in(d["gaps"], 0, 5000)
        if None in (dc, ix, au, gp) or ix > dc:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(ix * 10000, dc)
        un = dc - ix
        return {
            "task_id": tid,
            "status": "valid",
            "index_bps": ibps,
            "unindexed": un,
            "audit_ok": gp == 0 and un == 0,
        }

    RENDER_FNS = {
        "onet-20932-create-design-specifications-provide-instructions": fn_render_dsp,
        "onet-20960-identify-opportunities-implement-changes-improve": fn_render_imp,
        "onet-20962-root-causes-failures-recommend-changes": fn_render_rca,
        "onet-21900-prepare-direct-preparation-product-layouts": fn_render_pla,
        "onet-21989-compile-maintain-records-documenting-engineering": fn_render_ere,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_edr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["sheets"], 1, 2000)
        cp = u.int_in(d["comps"], 1, 100000)
        nt = u.int_in(d["nets"], 1, 100000)
        er = u.int_in(d["errs"], 0, 50000)
        if None in (sh, cp, nt, er):
            return u.inv(tid, "bad_input")
        avg_c = u.div_he(cp, sh)
        nbps = u.div_he(nt * 10000, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_comps": avg_c,
            "net_bps": nbps,
            "drc_pass": er == 0,
        }

    def fn_render_esc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vl = u.int_in(d["volts"], 1, 1000)
        am = u.int_in(d["amps_ma"], 1, 50000)
        mm = u.int_in(d["max_mw"], 1, 10**8)
        ly = u.int_in(d["layers"], 1, 64)
        if None in (vl, am, mm, ly):
            return u.inv(tid, "bad_input")
        pw = vl * am
        hd = mm - pw
        return {
            "task_id": tid,
            "status": "valid",
            "power_mw": pw,
            "headroom_mw": hd,
            "within_cap": hd >= 0,
        }

    def fn_render_eem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vw = u.int_in(d["views"], 1, 500)
        dm = u.int_in(d["dims"], 1, 50000)
        tl = u.int_in(d["tols"], 0, 50000)
        ck = u.int_in(d["checked"], 0, 50000)
        if None in (vw, dm, tl, ck) or ck > dm:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ck * 10000, dm)
        rem = dm - ck
        return {
            "task_id": tid,
            "status": "valid",
            "check_bps": cbps,
            "unchecked": rem,
            "ready": rem == 0,
        }

    def fn_render_eml(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["parts"], 1, 50000)
        mp = u.int_in(d["mapped"], 0, 50000)
        bl = u.int_in(d["bom_ln"], 1, 50000)
        ms = u.int_in(d["mismat"], 0, 50000)
        if None in (pt, mp, bl, ms) or mp > pt:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mp * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "map_bps": mbps,
            "unmapped": pt - mp,
            "synced": ms == 0 and mp == pt,
        }

    def fn_render_pfi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        is_n = u.int_in(d["issues"], 1, 50000)
        sv = u.int_in(d["solved"], 0, 50000)
        bg = u.int_in(d["budget"], 1, 10**8)
        sp = u.int_in(d["spent"], 0, 10**8)
        if None in (is_n, sv, bg, sp) or sv > is_n:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(sv * 10000, is_n)
        rem = bg - sp
        return {
            "task_id": tid,
            "status": "valid",
            "solve_bps": rbps,
            "rem_budget": rem,
            "on_budget": rem >= 0,
        }

    RENDER_FNS = {
        "onet-21997-produce-electronics-drawings-graphics-representin": fn_render_edr,
        "onet-21999-design-modify-engineering-schematics-electrical": fn_render_esc,
        "onet-22016-produce-electrical-electronic-mechanical-drawings": fn_render_eem,
        "onet-22021-translate-electromechanical-drawings-design-speci": fn_render_eml,
        "onet-22031-develop-implement-programs-address-problems": fn_render_pfi,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_piq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["lots"], 1, 50000)
        ps = u.int_in(d["passed"], 0, 50000)
        st = u.int_in(d["stock"], 0, 10**7)
        ms = u.int_in(d["min_stk"], 1, 10**7)
        if None in (lt, ps, st, ms) or ps > lt:
            return u.inv(tid, "bad_input")
        qbps = u.div_he(ps * 10000, lt)
        buf = st - ms
        return {
            "task_id": tid,
            "status": "valid",
            "qa_bps": qbps,
            "stock_buf": buf,
            "healthy": qbps >= 9500 and buf >= 0,
        }

    def fn_render_qci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["old_c"], 1, 100000)
        nc = u.int_in(d["new_c"], 1, 100000)
        un = u.int_in(d["units"], 1, 100000)
        dd = u.int_in(d["def_drop"], -5000, 5000)
        if None in (oc, nc, un, dd):
            return u.inv(tid, "bad_input")
        su = oc - nc
        ts = su * un
        return {
            "task_id": tid,
            "status": "valid",
            "unit_save": su,
            "total_save": ts,
            "worth": ts > 0 and dd >= 0,
        }

    def fn_render_mla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["machs"], 1, 500)
        bm = u.int_in(d["bay_m2"], 10, 100000)
        rm = u.int_in(d["req_m2"], 1, 5000)
        cm = u.int_in(d["clr_mm"], 100, 10000)
        if None in (mc, bm, rm, cm):
            return u.inv(tid, "bad_input")
        tr = mc * rm
        sp = bm - tr
        return {
            "task_id": tid,
            "status": "valid",
            "req_total_m2": tr,
            "spare_m2": sp,
            "fits": sp >= 0 and cm >= 600,
        }

    def fn_render_isk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nm = u.int_in(d["nom_um"], 100, 10**6)
        ms = u.int_in(d["meas_um"], 100, 10**6)
        tl = u.int_in(d["tol_um"], 1, 50000)
        sp = u.int_in(d["samples"], 1, 10000)
        if None in (nm, ms, tl, sp):
            return u.inv(tid, "bad_input")
        er = abs(ms - nm)
        mg = tl - er
        return {
            "task_id": tid,
            "status": "valid",
            "err_um": er,
            "margin_um": mg,
            "in_spec": mg >= 0,
        }

    def fn_render_gps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pts"], 1, 100000)
        fx = u.int_in(d["fixed"], 0, 100000)
        hc = u.int_in(d["hdop_cm"], 1, 50000)
        mc = u.int_in(d["max_cm"], 1, 50000)
        if None in (pt, fx, hc, mc) or fx > pt:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fx * 10000, pt)
        ok_a = hc <= mc
        return {
            "task_id": tid,
            "status": "valid",
            "fix_bps": fbps,
            "acc_ok": ok_a,
            "valid_log": ok_a and fbps >= 9000,
        }

    RENDER_FNS = {
        "onet-22032-develop-production-inventory-quality-assurance": fn_render_piq,
        "onet-22034-identify-opportunities-improvements-quality-cost": fn_render_qci,
        "onet-22038-prepare-layouts-drawings-sketches-machinery": fn_render_mla,
        "onet-22082-interpret-engineering-sketches-specifications-dra": fn_render_isk,
        "onet-22125-enter-global-positioning-gps-data": fn_render_gps,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_top(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mn = u.int_in(d["min_m"], 0, 8000)
        mx = u.int_in(d["max_m"], 1, 9000)
        st = u.int_in(d["step_m"], 1, 200)
        ah = u.int_in(d["area_ha"], 1, 100000)
        if None in (mn, mx, st, ah) or mx <= mn:
            return u.inv(tid, "bad_input")
        rl = mx - mn
        ln = u.div_he(rl, st)
        return {
            "task_id": tid,
            "status": "valid",
            "relief_m": rl,
            "contours": ln,
            "steep": rl >= 100,
        }

    def fn_render_srv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shots"], 1, 50000)
        cl = u.int_in(d["closed_mm"], 0, 5000)
        mx = u.int_in(d["max_mm"], 1, 5000)
        sc = u.int_in(d["sta_cnt"], 1, 5000)
        if None in (sh, cl, mx, sc):
            return u.inv(tid, "bad_input")
        ps = u.div_he(sh, sc)
        mg = mx - cl
        return {
            "task_id": tid,
            "status": "valid",
            "shots_per_sta": ps,
            "margin_mm": mg,
            "closure_ok": mg >= 0,
        }

    def fn_render_saf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ck = u.int_in(d["checks"], 1, 10000)
        ps = u.int_in(d["passed"], 0, 10000)
        hz = u.int_in(d["hazards"], 0, 5000)
        dd = u.int_in(d["days_due"], 0, 365)
        if None in (ck, ps, hz, dd) or ps > ck:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ps * 10000, ck)
        return {
            "task_id": tid,
            "status": "valid",
            "comp_bps": cbps,
            "failed_chk": ck - ps,
            "ready_sub": hz == 0 and ps == ck,
        }

    def fn_render_ctr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        br = u.int_in(d["brnch"], 1, 5000)
        tr = u.int_in(d["traced"], 0, 5000)
        fl = u.int_in(d["faults"], 0, 5000)
        la = u.int_in(d["load_a"], 1, 10000)
        if None in (br, tr, fl, la) or tr > br:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tr * 10000, br)
        return {
            "task_id": tid,
            "status": "valid",
            "trace_bps": tbps,
            "untraced": br - tr,
            "code_ok": fl == 0 and tr == br,
        }

    def fn_render_wlm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wl = u.int_in(d["wells"], 1, 5000)
        lg = u.int_in(d["logs"], 1, 500000)
        pv = u.int_in(d["ppm_val"], 0, 50000)
        pl = u.int_in(d["ppm_lim"], 1, 50000)
        if None in (wl, lg, pv, pl):
            return u.inv(tid, "bad_input")
        avg_l = u.div_he(lg, wl)
        hd = pl - pv
        return {
            "task_id": tid,
            "status": "valid",
            "avg_logs": avg_l,
            "head_ppm": hd,
            "safe_lvl": hd >= 0,
        }

    RENDER_FNS = {
        "onet-22128-prepare-topographic-contour-maps-land": fn_render_top,
        "onet-22129-record-survey-measurements-descriptive-data": fn_render_srv,
        "onet-23616-prepare-submit-compliance-operational-safety": fn_render_saf,
        "onet-23618-trace-electrical-circuitry-compliance-electrical": fn_render_ctr,
        "onet-23619-verify-well-field-monitoring-data": fn_render_wlm,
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
