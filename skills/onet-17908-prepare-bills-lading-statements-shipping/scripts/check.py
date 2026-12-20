#!/usr/bin/env python3
"""Clean-room independent verifier for onet-17908-prepare-bills-lading-statements-shipping."""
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
  "onet-17908-prepare-bills-lading-statements-shipping": "onet-17908-prepare-bills-lading-statements-shipping",
  "onet-19541-design-implement-oversee-product-take": "onet-19541-design-implement-oversee-product-take",
  "onet-19542-evaluate-select-technology-solutions-improve": "onet-19542-evaluate-select-technology-solutions-improve",
  "onet-19833-review-environmental-records-freight-carriers": "onet-19833-review-environmental-records-freight-carriers",
  "onet-19995-evaluate-use-inventory-tracking-technology": "onet-19995-evaluate-use-inventory-tracking-technology",
  "onet-19996-develop-logistic-metrics-internal-analysis": "onet-19996-develop-logistic-metrics-internal-analysis",
  "onet-19998-evaluate-use-technologies-global-positioning": "onet-19998-evaluate-use-technologies-global-positioning",
  "onet-20001-develop-document-reverse-logistics-management": "onet-20001-develop-document-reverse-logistics-management",
  "onet-20004-review-global-national-regional-transportation": "onet-20004-review-global-national-regional-transportation",
  "onet-20005-requirements-compliance-environmental-certificati": "onet-20005-requirements-compliance-environmental-certificati",
  "onet-20007-develop-document-minimize-mitigate-carbon": "onet-20007-develop-document-minimize-mitigate-carbon",
  "onet-20008-assess-environmental-impact-energy-efficiency": "onet-20008-assess-environmental-impact-energy-efficiency",
  "onet-20177-perform-administrative-functions-reviewing-writin": "onet-20177-perform-administrative-functions-reviewing-writin",
  "onet-20693-check-load-documentation-completeness-accuracy": "onet-20693-check-load-documentation-completeness-accuracy",
  "onet-20943-manage-strategic-tactical-purchasing-material": "onet-20943-manage-strategic-tactical-purchasing-material",
  "onet-21350-monitor-inventory-levels-products-warehouses": "onet-21350-monitor-inventory-levels-products-warehouses",
  "onet-22-analyze-internal-recommend-implement-procedural": "onet-22-analyze-internal-recommend-implement-procedural",
  "onet-2532-inventory-quantities-sufficient-needs-ordering": "onet-2532-inventory-quantities-sufficient-needs-ordering",
  "onet-2681-adjust-inventory-records-reflect-product": "onet-2681-adjust-inventory-records-reflect-product",
  "onet-2706-record-details-calls-dispatches-messages": "onet-2706-record-details-calls-dispatches-messages"
}
REQ_FIELDS = {
  "onet-17908-prepare-bills-lading-statements-shipping": [
    "loads",
    "bol_cnt",
    "stmt_ok",
    "err_cnt"
  ],
  "onet-19541-design-implement-oversee-product-take": [
    "sold_u",
    "ret_u",
    "recy_u",
    "tgt_bps"
  ],
  "onet-19542-evaluate-select-technology-solutions-improve": [
    "vendors",
    "scored_v",
    "top_pts",
    "min_pts"
  ],
  "onet-19833-review-environmental-records-freight-carriers": [
    "carriers",
    "cert_ok",
    "co2_g_km",
    "cap_g_km"
  ],
  "onet-19995-evaluate-use-inventory-tracking-technology": [
    "sites",
    "rfid_ok",
    "acc_bps",
    "min_bps"
  ],
  "onet-19996-develop-logistic-metrics-internal-analysis": [
    "units_b",
    "kpis_ok",
    "auto_ok",
    "stale_k"
  ],
  "onet-19998-evaluate-use-technologies-global-positioning": [
    "trucks",
    "gps_on",
    "ping_sec",
    "max_sec"
  ],
  "onet-20001-develop-document-reverse-logistics-management": [
    "procs",
    "doc_ok",
    "rec_bps",
    "min_bps"
  ],
  "onet-20004-review-global-national-regional-transportation": [
    "lanes",
    "rev_ok",
    "save_k",
    "tgt_k"
  ],
  "onet-20005-requirements-compliance-environmental-certificati": [
    "reqs",
    "met_r",
    "aud_open",
    "days_left"
  ],
  "onet-20007-develop-document-minimize-mitigate-carbon": [
    "base_t",
    "cur_t",
    "tgt_bps",
    "doc_ok"
  ],
  "onet-20008-assess-environmental-impact-energy-efficiency": [
    "kwh_use",
    "ton_km",
    "cap_x10",
    "clean_bps"
  ],
  "onet-20177-perform-administrative-functions-reviewing-writin": [
    "docs",
    "rev_ok",
    "appr_ok",
    "backlog"
  ],
  "onet-20693-check-load-documentation-completeness-accuracy": [
    "loads",
    "comp_l",
    "acc_l",
    "err_cnt"
  ],
  "onet-20943-manage-strategic-tactical-purchasing-material": [
    "skus",
    "mrp_ok",
    "short_s",
    "save_bps"
  ],
  "onet-21350-monitor-inventory-levels-products-warehouses": [
    "skus",
    "in_band",
    "stockout",
    "overstk"
  ],
  "onet-22-analyze-internal-recommend-implement-procedural": [
    "procs",
    "rec_cnt",
    "impl_cnt",
    "gain_bps"
  ],
  "onet-2532-inventory-quantities-sufficient-needs-ordering": [
    "on_hand",
    "need_u",
    "min_buf",
    "pack_sz"
  ],
  "onet-2681-adjust-inventory-records-reflect-product": [
    "begin_u",
    "recv_u",
    "ship_u",
    "end_u"
  ],
  "onet-2706-record-details-calls-dispatches-messages": [
    "calls",
    "logged_c",
    "disp_c",
    "miss_c"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-17908-prepare-bills-lading-statements-shipping": [
    "bol_cnt",
    "err_cnt",
    "loads",
    "stmt_ok"
  ],
  "onet-19541-design-implement-oversee-product-take": [
    "recy_u",
    "ret_u",
    "sold_u",
    "tgt_bps"
  ],
  "onet-19542-evaluate-select-technology-solutions-improve": [
    "min_pts",
    "scored_v",
    "top_pts",
    "vendors"
  ],
  "onet-19833-review-environmental-records-freight-carriers": [
    "cap_g_km",
    "carriers",
    "cert_ok",
    "co2_g_km"
  ],
  "onet-19995-evaluate-use-inventory-tracking-technology": [
    "acc_bps",
    "min_bps",
    "rfid_ok",
    "sites"
  ],
  "onet-19996-develop-logistic-metrics-internal-analysis": [
    "auto_ok",
    "kpis_ok",
    "stale_k",
    "units_b"
  ],
  "onet-19998-evaluate-use-technologies-global-positioning": [
    "gps_on",
    "max_sec",
    "ping_sec",
    "trucks"
  ],
  "onet-20001-develop-document-reverse-logistics-management": [
    "doc_ok",
    "min_bps",
    "procs",
    "rec_bps"
  ],
  "onet-20004-review-global-national-regional-transportation": [
    "lanes",
    "rev_ok",
    "save_k",
    "tgt_k"
  ],
  "onet-20005-requirements-compliance-environmental-certificati": [
    "aud_open",
    "days_left",
    "met_r",
    "reqs"
  ],
  "onet-20007-develop-document-minimize-mitigate-carbon": [
    "base_t",
    "cur_t",
    "doc_ok",
    "tgt_bps"
  ],
  "onet-20008-assess-environmental-impact-energy-efficiency": [
    "cap_x10",
    "clean_bps",
    "kwh_use",
    "ton_km"
  ],
  "onet-20177-perform-administrative-functions-reviewing-writin": [
    "appr_ok",
    "backlog",
    "docs",
    "rev_ok"
  ],
  "onet-20693-check-load-documentation-completeness-accuracy": [
    "acc_l",
    "comp_l",
    "err_cnt",
    "loads"
  ],
  "onet-20943-manage-strategic-tactical-purchasing-material": [
    "mrp_ok",
    "save_bps",
    "short_s",
    "skus"
  ],
  "onet-21350-monitor-inventory-levels-products-warehouses": [
    "in_band",
    "overstk",
    "skus",
    "stockout"
  ],
  "onet-22-analyze-internal-recommend-implement-procedural": [
    "gain_bps",
    "impl_cnt",
    "procs",
    "rec_cnt"
  ],
  "onet-2532-inventory-quantities-sufficient-needs-ordering": [
    "min_buf",
    "need_u",
    "on_hand",
    "pack_sz"
  ],
  "onet-2681-adjust-inventory-records-reflect-product": [
    "begin_u",
    "end_u",
    "recv_u",
    "ship_u"
  ],
  "onet-2706-record-details-calls-dispatches-messages": [
    "calls",
    "disp_c",
    "logged_c",
    "miss_c"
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

    def fn_check_bst(tid, d, u):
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
        l = u.int_in(d["loads"], 1, 50000)
        b = u.int_in(d["bol_cnt"], 0, 50000)
        s = u.int_in(d["stmt_ok"], 0, 50000)
        e = u.int_in(d["err_cnt"], 0, 50000)
        if any(v is None for v in (l, b, s, e)) or b > l or s > l:
            return u.inv(tid, "bad_input")
        rb = rhe(b * 10000, l)
        rs = rhe(s * 10000, l)
        res = {"task_id": tid, "status": "valid"}
        res["bol_bps"] = rb
        res["stmt_bps"] = rs
        res["docs_clean"] = (b == l) and (s == l) and (e == 0)
        return res

    def fn_check_rtb(tid, d, u):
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
        s = u.int_in(d["sold_u"], 1, 10**7)
        r = u.int_in(d["ret_u"], 0, 10**7)
        c = u.int_in(d["recy_u"], 0, 10**7)
        t = u.int_in(d["tgt_bps"], 1, 10000)
        if any(v is None for v in (s, r, c, t)) or r > s or c > r:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, s)
        rc = rhe(c * 10000, r) if r else 0
        out = {"task_id": tid, "status": "valid"}
        out["ret_bps"] = rr
        out["recy_bps"] = rc
        out["goal_met"] = (rc >= t) and (r >= 1)
        return out

    def fn_check_sol(tid, d, u):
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
        v = u.int_in(d["vendors"], 1, 500)
        s = u.int_in(d["scored_v"], 0, 500)
        t = u.int_in(d["top_pts"], 0, 1000)
        m = u.int_in(d["min_pts"], 1, 1000)
        if any(x is None for x in (v, s, t, m)) or s > v:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, v)
        diff = t - m
        res = {"task_id": tid, "status": "valid"}
        res["scored_bps"] = rate
        res["pt_margin"] = diff
        res["select_ok"] = (s == v) and (t >= m)
        return res

    def fn_check_cen(tid, d, u):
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
        n = u.int_in(d["carriers"], 1, 5000)
        c = u.int_in(d["cert_ok"], 0, 5000)
        g = u.int_in(d["co2_g_km"], 1, 10000)
        m = u.int_in(d["cap_g_km"], 1, 10000)
        if any(v is None for v in (n, c, g, m)) or c > n:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, n)
        ex = g - m if g > m else 0
        out = {"task_id": tid, "status": "valid"}
        out["cert_bps"] = rate
        out["co2_excess"] = ex
        out["green_pass"] = (c == n) and (g <= m)
        return out

    def fn_check_trk(tid, d, u):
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
        s = u.int_in(d["sites"], 1, 5000)
        r = u.int_in(d["rfid_ok"], 0, 5000)
        a = u.int_in(d["acc_bps"], 0, 10000)
        m = u.int_in(d["min_bps"], 1, 10000)
        if any(v is None for v in (s, r, a, m)) or r > s:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, s)
        short = m - a if m > a else 0
        res = {"task_id": tid, "status": "valid"}
        res["rfid_bps"] = rate
        res["acc_gap"] = short
        res["track_ready"] = (r == s) and (a >= m)
        return res

    CHECK_FNS = {
        "onet-17908-prepare-bills-lading-statements-shipping": fn_check_bst,
        "onet-19541-design-implement-oversee-product-take": fn_check_rtb,
        "onet-19542-evaluate-select-technology-solutions-improve": fn_check_sol,
        "onet-19833-review-environmental-records-freight-carriers": fn_check_cen,
        "onet-19995-evaluate-use-inventory-tracking-technology": fn_check_trk,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_kdv(tid, d, u):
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
        b = u.int_in(d["units_b"], 1, 500)
        k = u.int_in(d["kpis_ok"], 0, 500)
        a = u.int_in(d["auto_ok"], 0, 500)
        s = u.int_in(d["stale_k"], 0, 500)
        if any(v is None for v in (b, k, a, s)) or k > b or a > k or s > k:
            return u.inv(tid, "bad_input")
        rk = rhe(k * 10000, b)
        ra = rhe(a * 10000, b)
        res = {"task_id": tid, "status": "valid"}
        res["kpi_bps"] = rk
        res["auto_bps"] = ra
        res["bi_live"] = (k == b) and (a == b) and (s == 0)
        return res

    def fn_check_gps(tid, d, u):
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
        t = u.int_in(d["trucks"], 1, 50000)
        g = u.int_in(d["gps_on"], 0, 50000)
        p = u.int_in(d["ping_sec"], 1, 3600)
        m = u.int_in(d["max_sec"], 1, 3600)
        if any(v is None for v in (t, g, p, m)) or g > t:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, t)
        ex = p - m if p > m else 0
        out = {"task_id": tid, "status": "valid"}
        out["gps_bps"] = rate
        out["ping_excess"] = ex
        out["gps_ready"] = (g == t) and (p <= m)
        return out

    def fn_check_rdo(tid, d, u):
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
        p = u.int_in(d["procs"], 1, 5000)
        dc = u.int_in(d["doc_ok"], 0, 5000)
        r = u.int_in(d["rec_bps"], 0, 10000)
        m = u.int_in(d["min_bps"], 1, 10000)
        if any(v is None for v in (p, dc, r, m)) or dc > p:
            return u.inv(tid, "bad_input")
        rate = rhe(dc * 10000, p)
        short = m - r if m > r else 0
        res = {"task_id": tid, "status": "valid"}
        res["doc_bps"] = rate
        res["rec_gap"] = short
        res["rev_ready"] = (dc == p) and (r >= m)
        return res

    def fn_check_trp(tid, d, u):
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
        l = u.int_in(d["lanes"], 1, 10000)
        r = u.int_in(d["rev_ok"], 0, 10000)
        s = u.int_in(d["save_k"], 0, 10**7)
        t = u.int_in(d["tgt_k"], 1, 10**7)
        if any(v is None for v in (l, r, s, t)) or r > l:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, l)
        cap = s if s < t else t
        rs = rhe(cap * 10000, t)
        out = {"task_id": tid, "status": "valid"}
        out["rev_bps"] = rr
        out["save_bps"] = rs
        out["tgt_hit"] = (r == l) and (s >= t)
        return out

    def fn_check_ecr(tid, d, u):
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
        r = u.int_in(d["reqs"], 1, 5000)
        m = u.int_in(d["met_r"], 0, 5000)
        a = u.int_in(d["aud_open"], 0, 5000)
        dy = u.int_in(d["days_left"], 0, 3650)
        if any(v is None for v in (r, m, a, dy)) or m > r:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, r)
        gap = r - m
        res = {"task_id": tid, "status": "valid"}
        res["met_bps"] = rate
        res["unmet_reqs"] = gap
        res["cert_valid"] = (gap == 0) and (a == 0) and (dy >= 30)
        return res

    CHECK_FNS = {
        "onet-19996-develop-logistic-metrics-internal-analysis": fn_check_kdv,
        "onet-19998-evaluate-use-technologies-global-positioning": fn_check_gps,
        "onet-20001-develop-document-reverse-logistics-management": fn_check_rdo,
        "onet-20004-review-global-national-regional-transportation": fn_check_trp,
        "onet-20005-requirements-compliance-environmental-certificati": fn_check_ecr,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_co2(tid, d, u):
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
        b = u.int_in(d["base_t"], 1, 10**7)
        c = u.int_in(d["cur_t"], 0, 10**7)
        t = u.int_in(d["tgt_bps"], 1, 10000)
        dc = u.int_in(d["doc_ok"], 0, 50)
        if any(v is None for v in (b, c, t, dc)):
            return u.inv(tid, "bad_input")
        red = b - c
        rate = rhe(red * 10000, b)
        res = {"task_id": tid, "status": "valid"}
        res["cut_tons"] = red
        res["cut_bps"] = rate
        res["goal_met"] = (rate >= t) and (dc >= 3)
        return res

    def fn_check_nrg(tid, d, u):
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
        k = u.int_in(d["kwh_use"], 1, 10**8)
        t = u.int_in(d["ton_km"], 1, 10**8)
        c = u.int_in(d["cap_x10"], 1, 100000)
        cl = u.int_in(d["clean_bps"], 0, 10000)
        if any(v is None for v in (k, t, c, cl)):
            return u.inv(tid, "bad_input")
        val = rhe(k * 10, t)
        ex = val - c if val > c else 0
        out = {"task_id": tid, "status": "valid"}
        out["kwh_tkm_x10"] = val
        out["cap_excess"] = ex
        out["eff_pass"] = (val <= c) and (cl >= 5000)
        return out

    def fn_check_adm(tid, d, u):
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
        n = u.int_in(d["docs"], 1, 50000)
        r = u.int_in(d["rev_ok"], 0, 50000)
        a = u.int_in(d["appr_ok"], 0, 50000)
        b = u.int_in(d["backlog"], 0, 50000)
        if any(v is None for v in (n, r, a, b)) or r > n or a > r:
            return u.inv(tid, "bad_input")
        rate = rhe(a * 10000, n)
        rem = n - a
        res = {"task_id": tid, "status": "valid"}
        res["appr_bps"] = rate
        res["pending_docs"] = rem
        res["queue_clear"] = (rem == 0) and (b == 0)
        return res

    def fn_check_lck(tid, d, u):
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
        l = u.int_in(d["loads"], 1, 50000)
        c = u.int_in(d["comp_l"], 0, 50000)
        a = u.int_in(d["acc_l"], 0, 50000)
        e = u.int_in(d["err_cnt"], 0, 50000)
        if any(v is None for v in (l, c, a, e)) or c > l or a > l:
            return u.inv(tid, "bad_input")
        rc = rhe(c * 10000, l)
        ra = rhe(a * 10000, l)
        out = {"task_id": tid, "status": "valid"}
        out["comp_bps"] = rc
        out["acc_bps"] = ra
        out["load_ok"] = (c == l) and (a == l) and (e == 0)
        return out

    def fn_check_mrp(tid, d, u):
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
        s = u.int_in(d["skus"], 1, 100000)
        m = u.int_in(d["mrp_ok"], 0, 100000)
        x = u.int_in(d["short_s"], 0, 100000)
        sv = u.int_in(d["save_bps"], 0, 10000)
        if any(v is None for v in (s, m, x, sv)) or m > s or x > s:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, s)
        gap = s - m
        res = {"task_id": tid, "status": "valid"}
        res["mrp_bps"] = rate
        res["unplanned"] = gap
        res["mrp_clean"] = (gap == 0) and (x == 0) and (sv >= 300)
        return res

    CHECK_FNS = {
        "onet-20007-develop-document-minimize-mitigate-carbon": fn_check_co2,
        "onet-20008-assess-environmental-impact-energy-efficiency": fn_check_nrg,
        "onet-20177-perform-administrative-functions-reviewing-writin": fn_check_adm,
        "onet-20693-check-load-documentation-completeness-accuracy": fn_check_lck,
        "onet-20943-manage-strategic-tactical-purchasing-material": fn_check_mrp,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_whl(tid, d, u):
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
        s = u.int_in(d["skus"], 1, 200000)
        b = u.int_in(d["in_band"], 0, 200000)
        z = u.int_in(d["stockout"], 0, 200000)
        o = u.int_in(d["overstk"], 0, 200000)
        if any(v is None for v in (s, b, z, o)) or b + z + o != s:
            return u.inv(tid, "bad_input")
        rate = rhe(b * 10000, s)
        bad = z + o
        res = {"task_id": tid, "status": "valid"}
        res["in_band_bps"] = rate
        res["out_of_band"] = bad
        res["wh_balanced"] = (z == 0) and (rate >= 9000)
        return res

    def fn_check_pch(tid, d, u):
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
        p = u.int_in(d["procs"], 1, 5000)
        r = u.int_in(d["rec_cnt"], 0, 5000)
        i = u.int_in(d["impl_cnt"], 0, 5000)
        g = u.int_in(d["gain_bps"], 0, 10000)
        if any(v is None for v in (p, r, i, g)) or r > p or i > r:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, r) if r else 10000
        left = r - i
        out = {"task_id": tid, "status": "valid"}
        out["impl_bps"] = rate
        out["pending_rec"] = left
        out["impact_ok"] = (left == 0) and (g >= 500)
        return out

    def fn_check_ior(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["on_hand"], 0, 10**7)
        n = u.int_in(d["need_u"], 1, 10**7)
        b = u.int_in(d["min_buf"], 0, 10**7)
        p = u.int_in(d["pack_sz"], 1, 10000)
        if any(v is None for v in (h, n, b, p)):
            return u.inv(tid, "bad_input")
        req_u = n + b
        gap = req_u - h if req_u > h else 0
        q, rem = divmod(gap, p)
        cnt = q + (1 if rem else 0)
        res = {"task_id": tid, "status": "valid"}
        res["short_u"] = gap
        res["order_packs"] = cnt
        res["order_qty"] = p * cnt
        return res

    def fn_check_iad(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["begin_u"], 0, 10**7)
        r = u.int_in(d["recv_u"], 0, 10**7)
        s = u.int_in(d["ship_u"], 0, 10**7)
        e = u.int_in(d["end_u"], 0, 10**7)
        if any(v is None for v in (b, r, s, e)) or s > b + r:
            return u.inv(tid, "bad_input")
        calc = (b + r) - s
        delta = e - calc
        out = {"task_id": tid, "status": "valid"}
        out["exp_end_u"] = calc
        out["adj_u"] = delta
        out["reconciled"] = e == calc
        return out

    def fn_check_dlg(tid, d, u):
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
        c = u.int_in(d["calls"], 1, 100000)
        l = u.int_in(d["logged_c"], 0, 100000)
        dp = u.int_in(d["disp_c"], 0, 100000)
        m = u.int_in(d["miss_c"], 0, 100000)
        if any(v is None for v in (c, l, dp, m)) or max(l, dp, m) > c:
            return u.inv(tid, "bad_input")
        rl = rhe(l * 10000, c)
        rd = rhe(dp * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["log_bps"] = rl
        res["disp_bps"] = rd
        res["desk_clean"] = (l == c) and (m == 0)
        return res

    CHECK_FNS = {
        "onet-21350-monitor-inventory-levels-products-warehouses": fn_check_whl,
        "onet-22-analyze-internal-recommend-implement-procedural": fn_check_pch,
        "onet-2532-inventory-quantities-sufficient-needs-ordering": fn_check_ior,
        "onet-2681-adjust-inventory-records-reflect-product": fn_check_iad,
        "onet-2706-record-details-calls-dispatches-messages": fn_check_dlg,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare bills of lading, statements of shipping records": "onet-17908-prepare-bills-lading-statements-shipping",
  "Design, implement, or oversee product take back or reverse logistics programs to ensure products are recycled": "onet-19541-design-implement-oversee-product-take",
  "Evaluate and select information or other technology solutions": "onet-19542-evaluate-select-technology-solutions-improve",
  "Review the environmental records of freight carriers to inform shipping decisions": "onet-19833-review-environmental-records-freight-carriers",
  "Evaluate the use of inventory tracking technology, Web-based warehousing software": "onet-19995-evaluate-use-inventory-tracking-technology",
  "Develop logistic metrics, internal analysis tools, or key performance indicators for business units": "onet-19996-develop-logistic-metrics-internal-analysis",
  "Evaluate the use of technologies": "onet-19998-evaluate-use-technologies-global-positioning",
  "Develop or document reverse logistics management processes to ensure maximal efficiency of product recycling": "onet-20001-develop-document-reverse-logistics-management",
  "Review global, national, or regional transportation or logistics reports for ways": "onet-20004-review-global-national-regional-transportation",
  "Determine requirements for compliance with environmental certification standards": "onet-20005-requirements-compliance-environmental-certificati",
  "Develop or document procedures to minimize or mitigate carbon output resulting": "onet-20007-develop-document-minimize-mitigate-carbon",
  "Assess the environmental impact or energy efficiency of logistics activities, using carbon mitigation software": "onet-20008-assess-environmental-impact-energy-efficiency",
  "Perform administrative functions": "onet-20177-perform-administrative-functions-reviewing-writin",
  "Check all load-related documentation for completeness and accuracy": "onet-20693-check-load-documentation-completeness-accuracy",
  "Manage activities related to strategic or tactical purchasing, material requirements planning": "onet-20943-manage-strategic-tactical-purchasing-material",
  "Monitor inventory levels of products or materials in warehouses": "onet-21350-monitor-inventory-levels-products-warehouses",
  "Analyze internal processes and recommend and implement procedural or policy changes to improve operations": "onet-22-analyze-internal-recommend-implement-procedural",
  "Determine if inventory quantities are sufficient for needs, ordering more materials when necessary": "onet-2532-inventory-quantities-sufficient-needs-ordering",
  "Adjust inventory records to reflect product movement": "onet-2681-adjust-inventory-records-reflect-product",
  "Record details of calls, dispatches, and messages": "onet-2706-record-details-calls-dispatches-messages"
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
        return ["FIX: payload disagrees with memo bullets. Keep every [...] as a JSON array (even 1-element [x]), keep every quoted string as one JSON string verbatim (never unquote numeric strings or split on ; | =), and keep unquoted numbers/booleans exact."]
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
