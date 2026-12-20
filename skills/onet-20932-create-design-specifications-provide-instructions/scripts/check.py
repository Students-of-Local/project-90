#!/usr/bin/env python3
"""Clean-room independent verifier for onet-20932-create-design-specifications-provide-instructions."""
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

    def fn_check_dsp(tid, d, u):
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
        r = u.int_in(d["revs"], 0, 50000)
        p = u.int_in(d["pages"], 1, 200000)
        g = u.int_in(d["sign_cnt"], 0, 5000)
        if any(v is None for v in (s, r, p, g)):
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["avg_pages"] = rhe(p, s)
        res["rev_bps"] = rhe(r * 10000, s)
        res["all_signed"] = g >= s
        return res

    def fn_check_imp(tid, d, u):
        def rhe(n, q):
            sgn = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            v = a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
            return sgn * v
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_ms"], 1, 10**6)
        n = u.int_in(d["new_ms"], 1, 10**6)
        r = u.int_in(d["runs_day"], 1, 100000)
        c = u.int_in(d["impl_cost"], 0, 10**7)
        if any(v is None for v in (b, n, r, c)):
            return u.inv(tid, "bad_input")
        diff = b - n
        out = {"task_id": tid, "status": "valid"}
        out["saved_ms"] = diff
        out["gain_bps"] = rhe(diff * 10000, b)
        out["improved"] = b > n
        return out

    def fn_check_rca(tid, d, u):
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
        f = u.int_in(d["fails"], 1, 50000)
        t = u.int_in(d["traced"], 0, 50000)
        x = u.int_in(d["fixes"], 0, 50000)
        o = u.int_in(d["open_act"], 0, 50000)
        if any(v is None for v in (f, t, x, o)) or t > f:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["trace_bps"] = rhe(t * 10000, f)
        res["untraced"] = f - t
        res["rca_closed"] = (o == 0) and (x >= t)
        return res

    def fn_check_pla(tid, d, u):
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
        l = u.int_in(d["len_mm"], 100, 100000)
        w = u.int_in(d["wid_mm"], 100, 100000)
        z = u.int_in(d["zones"], 1, 500)
        a = u.int_in(d["aisle_mm"], 0, 50000)
        if any(v is None for v in (l, w, z, a)) or a >= w:
            return u.inv(tid, "bad_input")
        net = w - a
        ar = rhe(l * net, 100)
        out = {"task_id": tid, "status": "valid"}
        out["net_wid_mm"] = net
        out["area_cm2"] = ar
        out["zone_cm2"] = rhe(ar, z)
        return out

    def fn_check_ere(tid, d, u):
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
        dc = u.int_in(d["docs"], 1, 50000)
        ix = u.int_in(d["indexed"], 0, 50000)
        au = u.int_in(d["audits"], 1, 5000)
        gp = u.int_in(d["gaps"], 0, 5000)
        if any(v is None for v in (dc, ix, au, gp)) or ix > dc:
            return u.inv(tid, "bad_input")
        rem = dc - ix
        res = {"task_id": tid, "status": "valid"}
        res["index_bps"] = rhe(ix * 10000, dc)
        res["unindexed"] = rem
        res["audit_ok"] = (gp == 0) and (rem == 0)
        return res

    CHECK_FNS = {
        "onet-20932-create-design-specifications-provide-instructions": fn_check_dsp,
        "onet-20960-identify-opportunities-implement-changes-improve": fn_check_imp,
        "onet-20962-root-causes-failures-recommend-changes": fn_check_rca,
        "onet-21900-prepare-direct-preparation-product-layouts": fn_check_pla,
        "onet-21989-compile-maintain-records-documenting-engineering": fn_check_ere,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_edr(tid, d, u):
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
        s = u.int_in(d["sheets"], 1, 2000)
        c = u.int_in(d["comps"], 1, 100000)
        n = u.int_in(d["nets"], 1, 100000)
        e = u.int_in(d["errs"], 0, 50000)
        if any(v is None for v in (s, c, n, e)):
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["avg_comps"] = rhe(c, s)
        res["net_bps"] = rhe(n * 10000, c)
        res["drc_pass"] = e == 0
        return res

    def fn_check_esc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["volts"], 1, 1000)
        a = u.int_in(d["amps_ma"], 1, 50000)
        m = u.int_in(d["max_mw"], 1, 10**8)
        l = u.int_in(d["layers"], 1, 64)
        if any(x is None for x in (v, a, m, l)):
            return u.inv(tid, "bad_input")
        p = a * v
        rem = m - p
        out = {"task_id": tid, "status": "valid"}
        out["power_mw"] = p
        out["headroom_mw"] = rem
        out["within_cap"] = p <= m
        return out

    def fn_check_eem(tid, d, u):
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
        v = u.int_in(d["views"], 1, 500)
        dm = u.int_in(d["dims"], 1, 50000)
        t = u.int_in(d["tols"], 0, 50000)
        c = u.int_in(d["checked"], 0, 50000)
        if any(x is None for x in (v, dm, t, c)) or c > dm:
            return u.inv(tid, "bad_input")
        left = dm - c
        res = {"task_id": tid, "status": "valid"}
        res["check_bps"] = rhe(c * 10000, dm)
        res["unchecked"] = left
        res["ready"] = left == 0
        return res

    def fn_check_eml(tid, d, u):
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
        p = u.int_in(d["parts"], 1, 50000)
        m = u.int_in(d["mapped"], 0, 50000)
        b = u.int_in(d["bom_ln"], 1, 50000)
        s = u.int_in(d["mismat"], 0, 50000)
        if any(v is None for v in (p, m, b, s)) or m > p:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["map_bps"] = rhe(m * 10000, p)
        out["unmapped"] = p - m
        out["synced"] = (s == 0) and (m == p)
        return out

    def fn_check_pfi(tid, d, u):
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
        i = u.int_in(d["issues"], 1, 50000)
        s = u.int_in(d["solved"], 0, 50000)
        b = u.int_in(d["budget"], 1, 10**8)
        p = u.int_in(d["spent"], 0, 10**8)
        if any(v is None for v in (i, s, b, p)) or s > i:
            return u.inv(tid, "bad_input")
        diff = b - p
        res = {"task_id": tid, "status": "valid"}
        res["solve_bps"] = rhe(s * 10000, i)
        res["rem_budget"] = diff
        res["on_budget"] = b >= p
        return res

    CHECK_FNS = {
        "onet-21997-produce-electronics-drawings-graphics-representin": fn_check_edr,
        "onet-21999-design-modify-engineering-schematics-electrical": fn_check_esc,
        "onet-22016-produce-electrical-electronic-mechanical-drawings": fn_check_eem,
        "onet-22021-translate-electromechanical-drawings-design-speci": fn_check_eml,
        "onet-22031-develop-implement-programs-address-problems": fn_check_pfi,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_piq(tid, d, u):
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
        l = u.int_in(d["lots"], 1, 50000)
        p = u.int_in(d["passed"], 0, 50000)
        s = u.int_in(d["stock"], 0, 10**7)
        m = u.int_in(d["min_stk"], 1, 10**7)
        if any(v is None for v in (l, p, s, m)) or p > l:
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, l)
        diff = s - m
        res = {"task_id": tid, "status": "valid"}
        res["qa_bps"] = rate
        res["stock_buf"] = diff
        res["healthy"] = (rate >= 9500) and (diff >= 0)
        return res

    def fn_check_qci(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["old_c"], 1, 100000)
        n = u.int_in(d["new_c"], 1, 100000)
        q = u.int_in(d["units"], 1, 100000)
        dr = u.int_in(d["def_drop"], -5000, 5000)
        if any(v is None for v in (o, n, q, dr)):
            return u.inv(tid, "bad_input")
        du = o - n
        tot = q * du
        out = {"task_id": tid, "status": "valid"}
        out["unit_save"] = du
        out["total_save"] = tot
        out["worth"] = (tot > 0) and (dr >= 0)
        return out

    def fn_check_mla(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["machs"], 1, 500)
        b = u.int_in(d["bay_m2"], 10, 100000)
        r = u.int_in(d["req_m2"], 1, 5000)
        c = u.int_in(d["clr_mm"], 100, 10000)
        if any(v is None for v in (m, b, r, c)):
            return u.inv(tid, "bad_input")
        need = r * m
        free = b - need
        res = {"task_id": tid, "status": "valid"}
        res["req_total_m2"] = need
        res["spare_m2"] = free
        res["fits"] = (free >= 0) and (c >= 600)
        return res

    def fn_check_isk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nom_um"], 100, 10**6)
        m = u.int_in(d["meas_um"], 100, 10**6)
        t = u.int_in(d["tol_um"], 1, 50000)
        s = u.int_in(d["samples"], 1, 10000)
        if any(v is None for v in (n, m, t, s)):
            return u.inv(tid, "bad_input")
        dv = m - n if m >= n else n - m
        rem = t - dv
        out = {"task_id": tid, "status": "valid"}
        out["err_um"] = dv
        out["margin_um"] = rem
        out["in_spec"] = dv <= t
        return out

    def fn_check_gps(tid, d, u):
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
        p = u.int_in(d["pts"], 1, 100000)
        f = u.int_in(d["fixed"], 0, 100000)
        h = u.int_in(d["hdop_cm"], 1, 50000)
        m = u.int_in(d["max_cm"], 1, 50000)
        if any(v is None for v in (p, f, h, m)) or f > p:
            return u.inv(tid, "bad_input")
        rate = rhe(f * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["fix_bps"] = rate
        res["acc_ok"] = h <= m
        res["valid_log"] = (h <= m) and (rate >= 9000)
        return res

    CHECK_FNS = {
        "onet-22032-develop-production-inventory-quality-assurance": fn_check_piq,
        "onet-22034-identify-opportunities-improvements-quality-cost": fn_check_qci,
        "onet-22038-prepare-layouts-drawings-sketches-machinery": fn_check_mla,
        "onet-22082-interpret-engineering-sketches-specifications-dra": fn_check_isk,
        "onet-22125-enter-global-positioning-gps-data": fn_check_gps,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_top(tid, d, u):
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
        lo = u.int_in(d["min_m"], 0, 8000)
        hi = u.int_in(d["max_m"], 1, 9000)
        st = u.int_in(d["step_m"], 1, 200)
        ar = u.int_in(d["area_ha"], 1, 100000)
        if any(v is None for v in (lo, hi, st, ar)) or hi <= lo:
            return u.inv(tid, "bad_input")
        span = hi - lo
        res = {"task_id": tid, "status": "valid"}
        res["relief_m"] = span
        res["contours"] = rhe(span, st)
        res["steep"] = span >= 100
        return res

    def fn_check_srv(tid, d, u):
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
        s = u.int_in(d["shots"], 1, 50000)
        c = u.int_in(d["closed_mm"], 0, 5000)
        m = u.int_in(d["max_mm"], 1, 5000)
        st = u.int_in(d["sta_cnt"], 1, 5000)
        if any(v is None for v in (s, c, m, st)):
            return u.inv(tid, "bad_input")
        diff = m - c
        out = {"task_id": tid, "status": "valid"}
        out["shots_per_sta"] = rhe(s, st)
        out["margin_mm"] = diff
        out["closure_ok"] = c <= m
        return out

    def fn_check_saf(tid, d, u):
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
        c = u.int_in(d["checks"], 1, 10000)
        p = u.int_in(d["passed"], 0, 10000)
        h = u.int_in(d["hazards"], 0, 5000)
        dy = u.int_in(d["days_due"], 0, 365)
        if any(v is None for v in (c, p, h, dy)) or p > c:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["comp_bps"] = rhe(p * 10000, c)
        res["failed_chk"] = c - p
        res["ready_sub"] = (h == 0) and (p == c)
        return res

    def fn_check_ctr(tid, d, u):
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
        b = u.int_in(d["brnch"], 1, 5000)
        t = u.int_in(d["traced"], 0, 5000)
        f = u.int_in(d["faults"], 0, 5000)
        l = u.int_in(d["load_a"], 1, 10000)
        if any(v is None for v in (b, t, f, l)) or t > b:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["trace_bps"] = rhe(t * 10000, b)
        out["untraced"] = b - t
        out["code_ok"] = (f == 0) and (t == b)
        return out

    def fn_check_wlm(tid, d, u):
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
        w = u.int_in(d["wells"], 1, 5000)
        l = u.int_in(d["logs"], 1, 500000)
        v = u.int_in(d["ppm_val"], 0, 50000)
        m = u.int_in(d["ppm_lim"], 1, 50000)
        if any(x is None for x in (w, l, v, m)):
            return u.inv(tid, "bad_input")
        diff = m - v
        res = {"task_id": tid, "status": "valid"}
        res["avg_logs"] = rhe(l, w)
        res["head_ppm"] = diff
        res["safe_lvl"] = v <= m
        return res

    CHECK_FNS = {
        "onet-22128-prepare-topographic-contour-maps-land": fn_check_top,
        "onet-22129-record-survey-measurements-descriptive-data": fn_check_srv,
        "onet-23616-prepare-submit-compliance-operational-safety": fn_check_saf,
        "onet-23618-trace-electrical-circuitry-compliance-electrical": fn_check_ctr,
        "onet-23619-verify-well-field-monitoring-data": fn_check_wlm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Create design specifications to provide instructions on garment sewing and assembly": "onet-20932-create-design-specifications-provide-instructions",
  "Identify opportunities or implement changes to improve manufacturing processes or products or to reduce costs": "onet-20960-identify-opportunities-implement-changes-improve",
  "Determine root causes of failures or recommend changes in designs, tolerances, or processing methods": "onet-20962-root-causes-failures-recommend-changes",
  "Prepare, or direct the preparation of, product or system layouts and detailed drawings and schematics": "onet-21900-prepare-direct-preparation-product-layouts",
  "Compile and maintain records documenting engineering schematics, installed equipment": "onet-21989-compile-maintain-records-documenting-engineering",
  "Produce electronics drawings or other graphics representing industrial control, instrumentation, sensors": "onet-21997-produce-electronics-drawings-graphics-representin",
  "Design or modify engineering schematics for electrical transmission and distribution systems or": "onet-21999-design-modify-engineering-schematics-electrical",
  "Produce electrical, electronic": "onet-22016-produce-electrical-electronic-mechanical-drawings",
  "Translate electromechanical drawings into design specifications, applying principles of engineering": "onet-22021-translate-electromechanical-drawings-design-speci",
  "Develop or implement programs to address problems related to production, materials, safety, or quality": "onet-22031-develop-implement-programs-address-problems",
  "Develop production, inventory, or quality assurance programs": "onet-22032-develop-production-inventory-quality-assurance",
  "Identify opportunities for improvements in quality, cost, or efficiency of automation equipment": "onet-22034-identify-opportunities-improvements-quality-cost",
  "Prepare layouts, drawings, or sketches of machinery or equipment": "onet-22038-prepare-layouts-drawings-sketches-machinery",
  "Interpret engineering sketches, specifications, or drawings": "onet-22082-interpret-engineering-sketches-specifications-dra",
  "Enter Global Positioning System (GPS) data, legal deeds, field notes": "onet-22125-enter-global-positioning-gps-data",
  "Prepare topographic or contour maps of land surveyed, including site features and other relevant information": "onet-22128-prepare-topographic-contour-maps-land",
  "Record survey measurements or descriptive data, using notes, drawings, sketches, or inked tracings": "onet-22129-record-survey-measurements-descriptive-data",
  "Prepare and submit compliance, operational, and safety forms or reports": "onet-23616-prepare-submit-compliance-operational-safety",
  "Trace electrical circuitry to ensure compliance of electrical systems with applicable codes or laws": "onet-23618-trace-electrical-circuitry-compliance-electrical",
  "Verify that well field monitoring data conforms to applicable regulations": "onet-23619-verify-well-field-monitoring-data"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
