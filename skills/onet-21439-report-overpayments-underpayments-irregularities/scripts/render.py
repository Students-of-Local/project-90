#!/usr/bin/env python3
"""Deterministic renderer for onet-21439-report-overpayments-underpayments-irregularities."""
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
import sys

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

    def fn_render_ovp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["billed_c"], 100, 10**9)
        pd = u.int_in(d["paid_c"], 0, 10**9)
        tl = u.int_in(d["tol_c"], 0, 10**7)
        fl = u.int_in(d["flag_n"], 0, 500)
        if None in (bl, pd, tl, fl):
            return u.inv(tid, "bad_input")
        df = pd - bl
        av = abs(df)
        return {
            "task_id": tid,
            "status": "valid",
            "diff_c": df,
            "overpaid": df > tl,
            "underpaid": df < -tl,
            "report_req": av > tl or fl > 0,
        }

    def fn_render_dpr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rw = u.int_in(d["rows_n"], 1, 10**6)
        cl = u.int_in(d["clean_n"], 0, 10**6)
        bt = u.int_in(d["batch_n"], 1, 5000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (rw, cl, bt, mb) or cl > rw:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cl * 10000, rw)
        rej = rw - cl
        return {
            "task_id": tid,
            "status": "valid",
            "clean_bps": cbps,
            "rej_rows": rej,
            "sub_ok": cbps >= mb,
        }

    def fn_render_cmv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["comp1_c"], 1000, 10**10)
        b = u.int_in(d["comp2_c"], 1000, 10**10)
        c = u.int_in(d["comp3_c"], 1000, 10**10)
        rp = u.int_in(d["rep_c"], 1000, 10**10)
        if None in (a, b, c, rp):
            return u.inv(tid, "bad_input")
        avg = u.div_he(a + b + c, 3)
        gap = rp - avg
        return {
            "task_id": tid,
            "status": "valid",
            "comp_avg_c": avg,
            "rep_gap_c": gap,
            "mkt_below": avg < rp,
        }

    def fn_render_adb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["recs_n"], 1, 100000)
        ix = u.int_in(d["idx_n"], 0, 100000)
        st = u.int_in(d["stale_n"], 0, 100000)
        ms = u.int_in(d["max_stl"], 0, 50000)
        if None in (rc, ix, st, ms) or ix > rc or st > rc:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(ix * 10000, rc)
        fr = rc - st
        return {
            "task_id": tid,
            "status": "valid",
            "idx_bps": ibps,
            "fresh_n": fr,
            "db_ok": ix == rc and st <= ms,
        }

    def fn_render_fmv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mk = u.int_in(d["mkt_c"], 1000, 10**10)
        cs = u.int_in(d["cost_c"], 1000, 10**10)
        ic = u.int_in(d["inc_c"], 1000, 10**10)
        sm = u.int_in(d["spread_m"], 100, 5000)
        if None in (mk, cs, ic, sm):
            return u.inv(tid, "bad_input")
        hi = max(mk, cs, ic)
        lo = min(mk, cs, ic)
        sp = u.div_he((hi - lo) * 10000, lo)
        avg = u.div_he(mk + cs + ic, 3)
        return {
            "task_id": tid,
            "status": "valid",
            "blend_c": avg,
            "spread_bps": sp,
            "tight_val": sp <= sm,
        }

    RENDER_FNS = {
        "onet-21439-report-overpayments-underpayments-irregularities": fn_render_ovp,
        "onet-21441-prepare-reports-submitted-company-data": fn_render_dpr,
        "onet-21535-calculate-value-property-comparisons-recent": fn_render_cmv,
        "onet-21536-create-maintain-database-completed-appraisals": fn_render_adb,
        "onet-21537-type-valuation-make-fair-market": fn_render_fmv,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_phy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sf = u.int_in(d["sqft_n"], 100, 10**6)
        lt = u.int_in(d["lot_sf"], 100, 10**7)
        ql = u.int_in(d["qual_sc"], 1, 100)
        ms = u.int_in(d["min_sc"], 1, 100)
        if None in (sf, lt, ql, ms):
            return u.inv(tid, "bad_input")
        cov = u.div_he(sf * 10000, lt)
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": cov,
            "qual_gap": ql - ms,
            "std_met": ql >= ms and cov <= 6500,
        }

    def fn_render_vfr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["cur_c"], 1000, 10**10)
        gr = u.int_in(d["grw_bps"], 0, 2000)
        yr = u.int_in(d["yrs_n"], 1, 30)
        tg = u.int_in(d["targ_c"], 1000, 10**10)
        if None in (cr, gr, yr, tg):
            return u.inv(tid, "bad_input")
        add = u.div_he(cr * gr * yr, 10000)
        proj = cr + add
        return {
            "task_id": tid,
            "status": "valid",
            "gain_c": add,
            "proj_c": proj,
            "hits_targ": proj >= tg,
        }

    def fn_render_art(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items_n"], 1, 2000)
        ap = u.int_in(d["app_c"], 100, 10**9)
        in_c = u.int_in(d["ins_c"], 100, 10**9)
        ct = u.int_in(d["cert_n"], 0, 2000)
        if None in (it, ap, in_c, ct) or ct > it:
            return u.inv(tid, "bad_input")
        gap = ap - in_c
        cbps = u.div_he(ct * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "ins_gap_c": gap,
            "cert_bps": cbps,
            "underins": gap > 0,
        }

    def fn_render_est(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        es = u.int_in(d["est_c"], 1000, 10**10)
        lo = u.int_in(d["low_c"], 1000, 10**10)
        hi = u.int_in(d["high_c"], 1000, 10**10)
        mt = u.int_in(d["mth_n"], 1, 10)
        if None in (es, lo, hi, mt) or lo > hi:
            return u.inv(tid, "bad_input")
        mid = u.div_he(lo + hi, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "band_mid_c": mid,
            "band_w_c": hi - lo,
            "in_band": lo <= es <= hi and mt >= 2,
        }

    def fn_render_mkt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["sales_n"], 1, 50000)
        md = u.int_in(d["med_c"], 1000, 10**10)
        pr = u.int_in(d["prev_c"], 1000, 10**10)
        ms = u.int_in(d["min_sl"], 1, 50000)
        if None in (sl, md, pr, ms):
            return u.inv(tid, "bad_input")
        dl = md - pr
        ybps = u.div_he(dl * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "delta_c": dl,
            "yoy_bps": ybps,
            "sample_ok": sl >= ms,
        }

    RENDER_FNS = {
        "onet-21538-document-physical-characteristics-property-measur": fn_render_phy,
        "onet-21539-forecast-value-property": fn_render_vfr,
        "onet-21547-write-submit-appraisal-reports-property": fn_render_art,
        "onet-21550-prepare-written-reports-estimate-property": fn_render_est,
        "onet-21552-collect-analyze-relevant-data-identify": fn_render_mkt,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_prc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prcl_n"], 1, 100000)
        up = u.int_in(d["upd_n"], 0, 100000)
        ms = u.int_in(d["miss_n"], 0, 100000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (pr, up, ms, mb) or up + ms > pr:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(up * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "upd_bps": ubps,
            "stale_n": pr - up,
            "roll_ok": ubps >= mb and ms == 0,
        }

    def fn_render_xfr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        xf = u.int_in(d["xfr_n"], 1, 50000)
        vr = u.int_in(d["ver_n"], 0, 50000)
        ar = u.int_in(d["arms_n"], 0, 50000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (xf, vr, ar, mb) or vr > xf or ar > vr:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, xf)
        abps = u.div_he(ar * 10000, vr) if vr > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "arms_bps": abps,
            "audit_ok": vbps >= mb,
        }

    def fn_render_noi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rent_c"], 1000, 10**10)
        op = u.int_in(d["opex_c"], 0, 10**10)
        vl = u.int_in(d["val_c"], 1000, 10**11)
        mc = u.int_in(d["min_cap"], 100, 5000)
        if None in (rn, op, vl, mc):
            return u.inv(tid, "bad_input")
        noi = rn - op
        cbps = u.div_he(noi * 10000, vl)
        return {
            "task_id": tid,
            "status": "valid",
            "noi_c": noi,
            "cap_bps": cbps,
            "hurdle_ok": cbps >= mc,
        }

    def fn_render_zon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ht = u.int_in(d["ht_ft"], 5, 2000)
        mx = u.int_in(d["max_ft"], 5, 2000)
        fr = u.int_in(d["far_x10"], 1, 500)
        cf = u.int_in(d["cap_far"], 1, 500)
        if None in (ht, mx, fr, cf):
            return u.inv(tid, "bad_input")
        h_ov = max(0, ht - mx)
        f_ov = max(0, fr - cf)
        return {
            "task_id": tid,
            "status": "valid",
            "ht_over": h_ov,
            "far_over": f_ov,
            "zoning_ok": h_ov == 0 and f_ov == 0,
        }

    def fn_render_leg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["lots_n"], 1, 5000)
        mt = u.int_in(d["mtch_n"], 0, 5000)
        be = u.int_in(d["bnd_err"], 0, 5000)
        me = u.int_in(d["max_err"], 0, 500)
        if None in (lt, mt, be, me) or mt > lt:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mt * 10000, lt)
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "gap_lots": lt - mt,
            "legal_ok": mt == lt and be <= me,
        }

    RENDER_FNS = {
        "onet-21553-prepare-maintain-current-data-each": fn_render_prc,
        "onet-21558-review-about-transfers-property-its": fn_render_xfr,
        "onet-21562-examine-income-records-operating-costs": fn_render_noi,
        "onet-21566-check-building-codes-zoning-bylaws": fn_render_zon,
        "onet-21567-verify-legal-descriptions-properties-comparing": fn_render_leg,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_rpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sf = u.int_in(d["sqft_n"], 100, 10**6)
        cs = u.int_in(d["cost_sf"], 100, 500000)
        dp = u.int_in(d["dep_bps"], 0, 8000)
        ic = u.int_in(d["ins_c"], 1000, 10**11)
        if None in (sf, cs, dp, ic):
            return u.inv(tid, "bad_input")
        rcv = sf * cs
        acv = u.div_he(rcv * (10000 - dp), 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "rcv_c": rcv,
            "acv_c": acv,
            "co_ins_ok": ic * 100 >= rcv * 80,
        }

    def fn_render_ptr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["sale_bp"], 0, 5000)
        bl = u.int_in(d["bld_bp"], 0, 5000)
        rn = u.int_in(d["rent_bp"], 0, 5000)
        cp = u.int_in(d["cap_bp"], 100, 5000)
        if None in (sl, bl, rn, cp):
            return u.inv(tid, "bad_input")
        avg = u.div_he(sl + bl + rn, 3)
        gap = sl - bl
        return {
            "task_id": tid,
            "status": "valid",
            "avg_bps": avg,
            "cost_gap": gap,
            "hot_mkt": avg > cp,
        }

    def fn_render_fcm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fd = u.int_in(d["flds_n"], 1, 500)
        fl = u.int_in(d["fill_n"], 0, 500)
        at = u.int_in(d["atch_n"], 0, 200)
        rq = u.int_in(d["req_at"], 0, 200)
        if None in (fd, fl, at, rq) or fl > fd:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fl * 10000, fd)
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": fbps,
            "atch_gap": max(0, rq - at),
            "form_ok": fl == fd and at >= rq,
        }

    def fn_render_cam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dm = u.int_in(d["dmg_c"], 100, 10**9)
        dp = u.int_in(d["dep_c"], 0, 10**9)
        dd = u.int_in(d["ded_c"], 0, 10**8)
        lm = u.int_in(d["lim_c"], 1000, 10**9)
        if None in (dm, dp, dd, lm) or dp > dm:
            return u.inv(tid, "bad_input")
        acv = dm - dp
        net = max(0, acv - dd)
        pay = min(lm, net)
        return {
            "task_id": tid,
            "status": "valid",
            "acv_c": acv,
            "payout_c": pay,
            "lim_hit": net > lm,
        }

    def fn_render_atf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs_n"], 1, 5000)
        ps = u.int_in(d["post_n"], 0, 5000)
        dp = u.int_in(d["dup_n"], 0, 5000)
        sl = u.int_in(d["sla_hr"], 1, 168)
        if None in (dc, ps, dp, sl) or ps > dc or dp > ps:
            return u.inv(tid, "bad_input")
        uniq = ps - dp
        pbps = u.div_he(uniq * 10000, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_post": uniq,
            "post_bps": pbps,
            "file_ok": ps == dc and dp == 0,
        }

    RENDER_FNS = {
        "onet-21572-estimate-building-replacement-costs-building": fn_render_rpl,
        "onet-21577-analyze-trends-sales-prices-construction": fn_render_ptr,
        "onet-23313-prepare-insurance-claim-forms-documents": fn_render_fcm,
        "onet-23314-calculate-amount-claim": fn_render_cam,
        "onet-23315-post-attach-claim-file": fn_render_atf,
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
