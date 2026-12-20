#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21439-report-overpayments-underpayments-irregularities."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "onet-21439-report-overpayments-underpayments-irregularities": "onet-21439-report-overpayments-underpayments-irregularities",
  "onet-21441-prepare-reports-submitted-company-data": "onet-21441-prepare-reports-submitted-company-data",
  "onet-21535-calculate-value-property-comparisons-recent": "onet-21535-calculate-value-property-comparisons-recent",
  "onet-21536-create-maintain-database-completed-appraisals": "onet-21536-create-maintain-database-completed-appraisals",
  "onet-21537-type-valuation-make-fair-market": "onet-21537-type-valuation-make-fair-market",
  "onet-21538-document-physical-characteristics-property-measur": "onet-21538-document-physical-characteristics-property-measur",
  "onet-21539-forecast-value-property": "onet-21539-forecast-value-property",
  "onet-21547-write-submit-appraisal-reports-property": "onet-21547-write-submit-appraisal-reports-property",
  "onet-21550-prepare-written-reports-estimate-property": "onet-21550-prepare-written-reports-estimate-property",
  "onet-21552-collect-analyze-relevant-data-identify": "onet-21552-collect-analyze-relevant-data-identify",
  "onet-21553-prepare-maintain-current-data-each": "onet-21553-prepare-maintain-current-data-each",
  "onet-21558-review-about-transfers-property-its": "onet-21558-review-about-transfers-property-its",
  "onet-21562-examine-income-records-operating-costs": "onet-21562-examine-income-records-operating-costs",
  "onet-21566-check-building-codes-zoning-bylaws": "onet-21566-check-building-codes-zoning-bylaws",
  "onet-21567-verify-legal-descriptions-properties-comparing": "onet-21567-verify-legal-descriptions-properties-comparing",
  "onet-21572-estimate-building-replacement-costs-building": "onet-21572-estimate-building-replacement-costs-building",
  "onet-21577-analyze-trends-sales-prices-construction": "onet-21577-analyze-trends-sales-prices-construction",
  "onet-23313-prepare-insurance-claim-forms-documents": "onet-23313-prepare-insurance-claim-forms-documents",
  "onet-23314-calculate-amount-claim": "onet-23314-calculate-amount-claim",
  "onet-23315-post-attach-claim-file": "onet-23315-post-attach-claim-file"
}
REQ_FIELDS = {
  "onet-21439-report-overpayments-underpayments-irregularities": [
    "billed_c",
    "paid_c",
    "tol_c",
    "flag_n"
  ],
  "onet-21441-prepare-reports-submitted-company-data": [
    "rows_n",
    "clean_n",
    "batch_n",
    "min_bps"
  ],
  "onet-21535-calculate-value-property-comparisons-recent": [
    "comp1_c",
    "comp2_c",
    "comp3_c",
    "rep_c"
  ],
  "onet-21536-create-maintain-database-completed-appraisals": [
    "recs_n",
    "idx_n",
    "stale_n",
    "max_stl"
  ],
  "onet-21537-type-valuation-make-fair-market": [
    "mkt_c",
    "cost_c",
    "inc_c",
    "spread_m"
  ],
  "onet-21538-document-physical-characteristics-property-measur": [
    "sqft_n",
    "lot_sf",
    "qual_sc",
    "min_sc"
  ],
  "onet-21539-forecast-value-property": [
    "cur_c",
    "grw_bps",
    "yrs_n",
    "targ_c"
  ],
  "onet-21547-write-submit-appraisal-reports-property": [
    "items_n",
    "app_c",
    "ins_c",
    "cert_n"
  ],
  "onet-21550-prepare-written-reports-estimate-property": [
    "est_c",
    "low_c",
    "high_c",
    "mth_n"
  ],
  "onet-21552-collect-analyze-relevant-data-identify": [
    "sales_n",
    "med_c",
    "prev_c",
    "min_sl"
  ],
  "onet-21553-prepare-maintain-current-data-each": [
    "prcl_n",
    "upd_n",
    "miss_n",
    "min_bps"
  ],
  "onet-21558-review-about-transfers-property-its": [
    "xfr_n",
    "ver_n",
    "arms_n",
    "min_bps"
  ],
  "onet-21562-examine-income-records-operating-costs": [
    "rent_c",
    "opex_c",
    "val_c",
    "min_cap"
  ],
  "onet-21566-check-building-codes-zoning-bylaws": [
    "ht_ft",
    "max_ft",
    "far_x10",
    "cap_far"
  ],
  "onet-21567-verify-legal-descriptions-properties-comparing": [
    "lots_n",
    "mtch_n",
    "bnd_err",
    "max_err"
  ],
  "onet-21572-estimate-building-replacement-costs-building": [
    "sqft_n",
    "cost_sf",
    "dep_bps",
    "ins_c"
  ],
  "onet-21577-analyze-trends-sales-prices-construction": [
    "sale_bp",
    "bld_bp",
    "rent_bp",
    "cap_bp"
  ],
  "onet-23313-prepare-insurance-claim-forms-documents": [
    "flds_n",
    "fill_n",
    "atch_n",
    "req_at"
  ],
  "onet-23314-calculate-amount-claim": [
    "dmg_c",
    "dep_c",
    "ded_c",
    "lim_c"
  ],
  "onet-23315-post-attach-claim-file": [
    "docs_n",
    "post_n",
    "dup_n",
    "sla_hr"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21439-report-overpayments-underpayments-irregularities": [
    "billed_c",
    "flag_n",
    "paid_c",
    "tol_c"
  ],
  "onet-21441-prepare-reports-submitted-company-data": [
    "batch_n",
    "clean_n",
    "min_bps",
    "rows_n"
  ],
  "onet-21535-calculate-value-property-comparisons-recent": [
    "comp1_c",
    "comp2_c",
    "comp3_c",
    "rep_c"
  ],
  "onet-21536-create-maintain-database-completed-appraisals": [
    "idx_n",
    "max_stl",
    "recs_n",
    "stale_n"
  ],
  "onet-21537-type-valuation-make-fair-market": [
    "cost_c",
    "inc_c",
    "mkt_c",
    "spread_m"
  ],
  "onet-21538-document-physical-characteristics-property-measur": [
    "lot_sf",
    "min_sc",
    "qual_sc",
    "sqft_n"
  ],
  "onet-21539-forecast-value-property": [
    "cur_c",
    "grw_bps",
    "targ_c",
    "yrs_n"
  ],
  "onet-21547-write-submit-appraisal-reports-property": [
    "app_c",
    "cert_n",
    "ins_c",
    "items_n"
  ],
  "onet-21550-prepare-written-reports-estimate-property": [
    "est_c",
    "high_c",
    "low_c",
    "mth_n"
  ],
  "onet-21552-collect-analyze-relevant-data-identify": [
    "med_c",
    "min_sl",
    "prev_c",
    "sales_n"
  ],
  "onet-21553-prepare-maintain-current-data-each": [
    "min_bps",
    "miss_n",
    "prcl_n",
    "upd_n"
  ],
  "onet-21558-review-about-transfers-property-its": [
    "arms_n",
    "min_bps",
    "ver_n",
    "xfr_n"
  ],
  "onet-21562-examine-income-records-operating-costs": [
    "min_cap",
    "opex_c",
    "rent_c",
    "val_c"
  ],
  "onet-21566-check-building-codes-zoning-bylaws": [
    "cap_far",
    "far_x10",
    "ht_ft",
    "max_ft"
  ],
  "onet-21567-verify-legal-descriptions-properties-comparing": [
    "bnd_err",
    "lots_n",
    "max_err",
    "mtch_n"
  ],
  "onet-21572-estimate-building-replacement-costs-building": [
    "cost_sf",
    "dep_bps",
    "ins_c",
    "sqft_n"
  ],
  "onet-21577-analyze-trends-sales-prices-construction": [
    "bld_bp",
    "cap_bp",
    "rent_bp",
    "sale_bp"
  ],
  "onet-23313-prepare-insurance-claim-forms-documents": [
    "atch_n",
    "fill_n",
    "flds_n",
    "req_at"
  ],
  "onet-23314-calculate-amount-claim": [
    "ded_c",
    "dep_c",
    "dmg_c",
    "lim_c"
  ],
  "onet-23315-post-attach-claim-file": [
    "docs_n",
    "dup_n",
    "post_n",
    "sla_hr"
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

    def fn_check_ovp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["billed_c"], 100, 10**9)
        p = u.int_in(d["paid_c"], 0, 10**9)
        t = u.int_in(d["tol_c"], 0, 10**7)
        f = u.int_in(d["flag_n"], 0, 500)
        if any(v is None for v in (b, p, t, f)):
            return u.inv(tid, "bad_input")
        dl = p - b
        mag = dl if dl >= 0 else -dl
        res = {"task_id": tid, "status": "valid"}
        res["diff_c"] = dl
        res["overpaid"] = p > b + t
        res["underpaid"] = b > p + t
        res["report_req"] = (mag > t) or (f != 0)
        return res

    def fn_check_dpr(tid, d, u):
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
        r = u.int_in(d["rows_n"], 1, 10**6)
        c = u.int_in(d["clean_n"], 0, 10**6)
        b = u.int_in(d["batch_n"], 1, 5000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (r, c, b, m)) or c > r:
            return u.inv(tid, "bad_input")
        pct = rhe(c * 10000, r)
        bad = r - c
        out = {"task_id": tid, "status": "valid"}
        out["clean_bps"] = pct
        out["rej_rows"] = bad
        out["sub_ok"] = m <= pct
        return out

    def fn_check_cmv(tid, d, u):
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
        x = u.int_in(d["comp1_c"], 1000, 10**10)
        y = u.int_in(d["comp2_c"], 1000, 10**10)
        z = u.int_in(d["comp3_c"], 1000, 10**10)
        r = u.int_in(d["rep_c"], 1000, 10**10)
        if any(v is None for v in (x, y, z, r)):
            return u.inv(tid, "bad_input")
        mn = rhe(z + y + x, 3)
        df = r - mn
        res = {"task_id": tid, "status": "valid"}
        res["comp_avg_c"] = mn
        res["rep_gap_c"] = df
        res["mkt_below"] = r > mn
        return res

    def fn_check_adb(tid, d, u):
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
        r = u.int_in(d["recs_n"], 1, 100000)
        i = u.int_in(d["idx_n"], 0, 100000)
        s = u.int_in(d["stale_n"], 0, 100000)
        m = u.int_in(d["max_stl"], 0, 50000)
        if any(v is None for v in (r, i, s, m)) or i > r or s > r:
            return u.inv(tid, "bad_input")
        pct = rhe(i * 10000, r)
        cur = r - s
        out = {"task_id": tid, "status": "valid"}
        out["idx_bps"] = pct
        out["fresh_n"] = cur
        out["db_ok"] = (i == r) and (s <= m)
        return out

    def fn_check_fmv(tid, d, u):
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
        a = u.int_in(d["mkt_c"], 1000, 10**10)
        b = u.int_in(d["cost_c"], 1000, 10**10)
        c = u.int_in(d["inc_c"], 1000, 10**10)
        m = u.int_in(d["spread_m"], 100, 5000)
        if any(v is None for v in (a, b, c, m)):
            return u.inv(tid, "bad_input")
        vals = sorted((a, b, c))
        sp = rhe((vals[2] - vals[0]) * 10000, vals[0])
        mn = rhe(a + b + c, 3)
        res = {"task_id": tid, "status": "valid"}
        res["blend_c"] = mn
        res["spread_bps"] = sp
        res["tight_val"] = m >= sp
        return res

    CHECK_FNS = {
        "onet-21439-report-overpayments-underpayments-irregularities": fn_check_ovp,
        "onet-21441-prepare-reports-submitted-company-data": fn_check_dpr,
        "onet-21535-calculate-value-property-comparisons-recent": fn_check_cmv,
        "onet-21536-create-maintain-database-completed-appraisals": fn_check_adb,
        "onet-21537-type-valuation-make-fair-market": fn_check_fmv,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_phy(tid, d, u):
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
        s = u.int_in(d["sqft_n"], 100, 10**6)
        l = u.int_in(d["lot_sf"], 100, 10**7)
        q = u.int_in(d["qual_sc"], 1, 100)
        m = u.int_in(d["min_sc"], 1, 100)
        if any(v is None for v in (s, l, q, m)):
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, l)
        df = q - m
        res = {"task_id": tid, "status": "valid"}
        res["cov_bps"] = rate
        res["qual_gap"] = df
        res["std_met"] = (m <= q) and (rate <= 6500)
        return res

    def fn_check_vfr(tid, d, u):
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
        c = u.int_in(d["cur_c"], 1000, 10**10)
        g = u.int_in(d["grw_bps"], 0, 2000)
        y = u.int_in(d["yrs_n"], 1, 30)
        t = u.int_in(d["targ_c"], 1000, 10**10)
        if any(v is None for v in (c, g, y, t)):
            return u.inv(tid, "bad_input")
        inc = rhe(y * g * c, 10000)
        fut = inc + c
        out = {"task_id": tid, "status": "valid"}
        out["gain_c"] = inc
        out["proj_c"] = fut
        out["hits_targ"] = t <= fut
        return out

    def fn_check_art(tid, d, u):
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
        i = u.int_in(d["items_n"], 1, 2000)
        a = u.int_in(d["app_c"], 100, 10**9)
        n = u.int_in(d["ins_c"], 100, 10**9)
        c = u.int_in(d["cert_n"], 0, 2000)
        if any(v is None for v in (i, a, n, c)) or c > i:
            return u.inv(tid, "bad_input")
        df = a - n
        rate = rhe(c * 10000, i)
        res = {"task_id": tid, "status": "valid"}
        res["ins_gap_c"] = df
        res["cert_bps"] = rate
        res["underins"] = a > n
        return res

    def fn_check_est(tid, d, u):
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
        e = u.int_in(d["est_c"], 1000, 10**10)
        l = u.int_in(d["low_c"], 1000, 10**10)
        h = u.int_in(d["high_c"], 1000, 10**10)
        m = u.int_in(d["mth_n"], 1, 10)
        if any(v is None for v in (e, l, h, m)) or l > h:
            return u.inv(tid, "bad_input")
        ct = rhe(h + l, 2)
        wd = h - l
        out = {"task_id": tid, "status": "valid"}
        out["band_mid_c"] = ct
        out["band_w_c"] = wd
        out["in_band"] = (e >= l) and (e <= h) and (m >= 2)
        return out

    def fn_check_mkt(tid, d, u):
        def rhe(n, q):
            neg = n < 0
            m = -n if neg else n
            a, b = divmod(m, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r if neg else r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sales_n"], 1, 50000)
        c = u.int_in(d["med_c"], 1000, 10**10)
        p = u.int_in(d["prev_c"], 1000, 10**10)
        m = u.int_in(d["min_sl"], 1, 50000)
        if any(v is None for v in (s, c, p, m)):
            return u.inv(tid, "bad_input")
        df = c - p
        rate = rhe(df * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["delta_c"] = df
        res["yoy_bps"] = rate
        res["sample_ok"] = m <= s
        return res

    CHECK_FNS = {
        "onet-21538-document-physical-characteristics-property-measur": fn_check_phy,
        "onet-21539-forecast-value-property": fn_check_vfr,
        "onet-21547-write-submit-appraisal-reports-property": fn_check_art,
        "onet-21550-prepare-written-reports-estimate-property": fn_check_est,
        "onet-21552-collect-analyze-relevant-data-identify": fn_check_mkt,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_prc(tid, d, u):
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
        p = u.int_in(d["prcl_n"], 1, 100000)
        x = u.int_in(d["upd_n"], 0, 100000)
        g = u.int_in(d["miss_n"], 0, 100000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (p, x, g, m)) or x + g > p:
            return u.inv(tid, "bad_input")
        rate = rhe(x * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["upd_bps"] = rate
        res["stale_n"] = p - x
        res["roll_ok"] = (rate >= m) and (g == 0)
        return res

    def fn_check_xfr(tid, d, u):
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
        x = u.int_in(d["xfr_n"], 1, 50000)
        v = u.int_in(d["ver_n"], 0, 50000)
        a = u.int_in(d["arms_n"], 0, 50000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(k is None for k in (x, v, a, m)) or v > x or a > v:
            return u.inv(tid, "bad_input")
        rv = rhe(v * 10000, x)
        ra = rhe(a * 10000, v) if v != 0 else 0
        out = {"task_id": tid, "status": "valid"}
        out["ver_bps"] = rv
        out["arms_bps"] = ra
        out["audit_ok"] = m <= rv
        return out

    def fn_check_noi(tid, d, u):
        def rhe(n, q):
            neg = n < 0
            m = -n if neg else n
            a, b = divmod(m, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r if neg else r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rent_c"], 1000, 10**10)
        o = u.int_in(d["opex_c"], 0, 10**10)
        v = u.int_in(d["val_c"], 1000, 10**11)
        m = u.int_in(d["min_cap"], 100, 5000)
        if any(x is None for x in (r, o, v, m)):
            return u.inv(tid, "bad_input")
        net = r - o
        rate = rhe(net * 10000, v)
        res = {"task_id": tid, "status": "valid"}
        res["noi_c"] = net
        res["cap_bps"] = rate
        res["hurdle_ok"] = m <= rate
        return res

    def fn_check_zon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["ht_ft"], 5, 2000)
        m = u.int_in(d["max_ft"], 5, 2000)
        f = u.int_in(d["far_x10"], 1, 500)
        c = u.int_in(d["cap_far"], 1, 500)
        if any(v is None for v in (h, m, f, c)):
            return u.inv(tid, "bad_input")
        eh = h - m if h > m else 0
        ef = f - c if f > c else 0
        out = {"task_id": tid, "status": "valid"}
        out["ht_over"] = eh
        out["far_over"] = ef
        out["zoning_ok"] = (h <= m) and (f <= c)
        return out

    def fn_check_leg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lots_n"], 1, 5000)
        t = u.int_in(d["mtch_n"], 0, 5000)
        e = u.int_in(d["bnd_err"], 0, 5000)
        m = u.int_in(d["max_err"], 0, 500)
        if any(v is None for v in (l, t, e, m)) or t > l:
            return u.inv(tid, "bad_input")
        rate = rhe(t * 10000, l)
        res = {"task_id": tid, "status": "valid"}
        res["match_bps"] = rate
        res["gap_lots"] = l - t
        res["legal_ok"] = (t == l) and (e <= m)
        return res

    CHECK_FNS = {
        "onet-21553-prepare-maintain-current-data-each": fn_check_prc,
        "onet-21558-review-about-transfers-property-its": fn_check_xfr,
        "onet-21562-examine-income-records-operating-costs": fn_check_noi,
        "onet-21566-check-building-codes-zoning-bylaws": fn_check_zon,
        "onet-21567-verify-legal-descriptions-properties-comparing": fn_check_leg,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_rpl(tid, d, u):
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
        s = u.int_in(d["sqft_n"], 100, 10**6)
        c = u.int_in(d["cost_sf"], 100, 500000)
        p = u.int_in(d["dep_bps"], 0, 8000)
        i = u.int_in(d["ins_c"], 1000, 10**11)
        if any(v is None for v in (s, c, p, i)):
            return u.inv(tid, "bad_input")
        rep = c * s
        act = rhe((10000 - p) * rep, 10000)
        res = {"task_id": tid, "status": "valid"}
        res["rcv_c"] = rep
        res["acv_c"] = act
        res["co_ins_ok"] = 5 * i >= 4 * rep
        return res

    def fn_check_ptr(tid, d, u):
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
        s = u.int_in(d["sale_bp"], 0, 5000)
        b = u.int_in(d["bld_bp"], 0, 5000)
        r = u.int_in(d["rent_bp"], 0, 5000)
        c = u.int_in(d["cap_bp"], 100, 5000)
        if any(v is None for v in (s, b, r, c)):
            return u.inv(tid, "bad_input")
        mn = rhe(r + b + s, 3)
        df = s - b
        out = {"task_id": tid, "status": "valid"}
        out["avg_bps"] = mn
        out["cost_gap"] = df
        out["hot_mkt"] = c < mn
        return out

    def fn_check_fcm(tid, d, u):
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
        n = u.int_in(d["flds_n"], 1, 500)
        f = u.int_in(d["fill_n"], 0, 500)
        a = u.int_in(d["atch_n"], 0, 200)
        r = u.int_in(d["req_at"], 0, 200)
        if any(v is None for v in (n, f, a, r)) or f > n:
            return u.inv(tid, "bad_input")
        rate = rhe(f * 10000, n)
        gap = r - a if r > a else 0
        res = {"task_id": tid, "status": "valid"}
        res["fill_bps"] = rate
        res["atch_gap"] = gap
        res["form_ok"] = (f == n) and (a >= r)
        return res

    def fn_check_cam(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["dmg_c"], 100, 10**9)
        p = u.int_in(d["dep_c"], 0, 10**9)
        x = u.int_in(d["ded_c"], 0, 10**8)
        l = u.int_in(d["lim_c"], 1000, 10**9)
        if any(v is None for v in (g, p, x, l)) or p > g:
            return u.inv(tid, "bad_input")
        val = g - p
        sub = val - x if val > x else 0
        amt = l if sub > l else sub
        out = {"task_id": tid, "status": "valid"}
        out["acv_c"] = val
        out["payout_c"] = amt
        out["lim_hit"] = l < sub
        return out

    def fn_check_atf(tid, d, u):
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
        n = u.int_in(d["docs_n"], 1, 5000)
        p = u.int_in(d["post_n"], 0, 5000)
        x = u.int_in(d["dup_n"], 0, 5000)
        h = u.int_in(d["sla_hr"], 1, 168)
        if any(v is None for v in (n, p, x, h)) or p > n or x > p:
            return u.inv(tid, "bad_input")
        net = p - x
        rate = rhe(net * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["uniq_post"] = net
        res["post_bps"] = rate
        res["file_ok"] = (p == n) and (x == 0)
        return res

    CHECK_FNS = {
        "onet-21572-estimate-building-replacement-costs-building": fn_check_rpl,
        "onet-21577-analyze-trends-sales-prices-construction": fn_check_ptr,
        "onet-23313-prepare-insurance-claim-forms-documents": fn_check_fcm,
        "onet-23314-calculate-amount-claim": fn_check_cam,
        "onet-23315-post-attach-claim-file": fn_check_atf,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Report overpayments, underpayments, and other irregularities": "onet-21439-report-overpayments-underpayments-irregularities",
  "Prepare reports to be submitted to company's data processing department": "onet-21441-prepare-reports-submitted-company-data",
  "Calculate the value of property based on comparisons to recent sales, estimated cost to reproduce": "onet-21535-calculate-value-property-comparisons-recent",
  "Create and maintain a database of completed appraisals": "onet-21536-create-maintain-database-completed-appraisals",
  "Determine the appropriate type of valuation to make": "onet-21537-type-valuation-make-fair-market",
  "Document physical characteristics of property such as measurements, quality, and design": "onet-21538-document-physical-characteristics-property-measur",
  "Forecast the value of property": "onet-21539-forecast-value-property",
  "Write and submit appraisal reports for property, such as jewelry, art, antiques, collectibles, and equipment": "onet-21547-write-submit-appraisal-reports-property",
  "Prepare written reports that estimate property values, outline methods by which the estimations were made": "onet-21550-prepare-written-reports-estimate-property",
  "Collect and analyze relevant data to identify real estate market trends": "onet-21552-collect-analyze-relevant-data-identify",
  "Prepare and maintain current data on each parcel assessed": "onet-21553-prepare-maintain-current-data-each",
  "Review information about transfers of property to ensure its accuracy, checking basic information on buyers": "onet-21558-review-about-transfers-property-its",
  "Examine income records and operating costs of income properties": "onet-21562-examine-income-records-operating-costs",
  "Check building codes and zoning bylaws to determine any effects on the properties being appraised": "onet-21566-check-building-codes-zoning-bylaws",
  "Verify legal descriptions of properties by comparing them to county records": "onet-21567-verify-legal-descriptions-properties-comparing",
  "Estimate building replacement costs, using building valuation manuals and professional cost estimators": "onet-21572-estimate-building-replacement-costs-building",
  "Analyze trends in sales prices, construction costs, and rents": "onet-21577-analyze-trends-sales-prices-construction",
  "Prepare insurance claim forms or related documents, and review them for completeness": "onet-23313-prepare-insurance-claim-forms-documents",
  "Calculate amount of claim": "onet-23314-calculate-amount-claim",
  "Post or attach information to claim file": "onet-23315-post-attach-claim-file"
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
