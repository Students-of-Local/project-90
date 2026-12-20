#!/usr/bin/env python3
"""Deterministic renderer for onet-2443-prepare-documents-representation-contracts-purchas."""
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
  "onet-2443-prepare-documents-representation-contracts-purchas": "onet-2443-prepare-documents-representation-contracts-purchas",
  "onet-2447-compare-property-similar-properties-recently": "onet-2447-compare-property-similar-properties-recently",
  "onet-2449-generate-lists-properties-compatible-buyers": "onet-2449-generate-lists-properties-compatible-buyers",
  "onet-2459-evaluate-mortgage-options-help-clients": "onet-2459-evaluate-mortgage-options-help-clients",
  "onet-4601-monitor-fulfillment-purchase-contract-terms": "onet-4601-monitor-fulfillment-purchase-contract-terms",
  "onet-4605-maintain-knowledge-real-estate-law": "onet-4605-maintain-knowledge-real-estate-law",
  "onet-4606-check-completed-loan-attorneys-professionals": "onet-4606-check-completed-loan-attorneys-professionals",
  "onet-4609-maintain-awareness-current-income-tax": "onet-4609-maintain-awareness-current-income-tax",
  "onet-7227-certify-eligibility-prospective-tenants-following": "onet-7227-certify-eligibility-prospective-tenants-following",
  "onet-7234-prepare-administer-contracts-provision-property": "onet-7234-prepare-administer-contracts-provision-property",
  "onet-7245-analyze-property-values-taxes-zoning": "onet-7245-analyze-property-values-taxes-zoning",
  "onet-8116-estimate-quote-prices-credit-contract": "onet-8116-estimate-quote-prices-credit-contract",
  "onet-8118-prepare-drawings-estimates-bids-meet": "onet-8118-prepare-drawings-estimates-bids-meet",
  "onet-8122-monitor-market-conditions-product-innovations": "onet-8122-monitor-market-conditions-product-innovations",
  "onet-9661-monitor-sales-staff-performance-goals": "onet-9661-monitor-sales-staff-performance-goals",
  "onet-9671-analyze-details-sales-territories-assess": "onet-9671-analyze-details-sales-territories-assess",
  "onet-9675-prepare-rental-lease-agreements-specifying": "onet-9675-prepare-rental-lease-agreements-specifying",
  "onet-9690-create-sales-service-contracts-products": "onet-9690-create-sales-service-contracts-products",
  "onet-9695-write-technical-documentation-products": "onet-9695-write-technical-documentation-products",
  "property-depreciation-27yr": "property-depreciation-27yr"
}
REQ_FIELDS = {
  "onet-2443-prepare-documents-representation-contracts-purchas": [
    "docs_n",
    "signed_n",
    "pages_n"
  ],
  "onet-2447-compare-property-similar-properties-recently": [
    "subj_sf",
    "comp_psf",
    "adj_usd"
  ],
  "onet-2449-generate-lists-properties-compatible-buyers": [
    "list_n",
    "in_budg",
    "beds_ok"
  ],
  "onet-2459-evaluate-mortgage-options-help-clients": [
    "loan_usd",
    "apr_bps",
    "pts_bps"
  ],
  "onet-4601-monitor-fulfillment-purchase-contract-terms": [
    "terms_n",
    "met_n",
    "late_n"
  ],
  "onet-4605-maintain-knowledge-real-estate-law": [
    "req_hrs",
    "done_hrs",
    "fair_hrs"
  ],
  "onet-4606-check-completed-loan-attorneys-professionals": [
    "files_n",
    "passed_n",
    "defects_n"
  ],
  "onet-4609-maintain-awareness-current-income-tax": [
    "codes_n",
    "cur_n",
    "stale_n"
  ],
  "onet-7227-certify-eligibility-prospective-tenants-following": [
    "inc_usd",
    "cap_usd",
    "hh_size"
  ],
  "onet-7234-prepare-administer-contracts-provision-property": [
    "vendors",
    "active_n",
    "mo_usd"
  ],
  "onet-7245-analyze-property-values-taxes-zoning": [
    "assessed",
    "mill_bps",
    "growth_bps"
  ],
  "onet-8116-estimate-quote-prices-credit-contract": [
    "cost_usd",
    "marg_bps",
    "lead_days"
  ],
  "onet-8118-prepare-drawings-estimates-bids-meet": [
    "mat_usd",
    "lab_usd",
    "cont_bps"
  ],
  "onet-8122-monitor-market-conditions-product-innovations": [
    "our_usd",
    "comp_usd",
    "sku_cnt"
  ],
  "onet-9661-monitor-sales-staff-performance-goals": [
    "quota_usd",
    "actual_usd",
    "reps_n"
  ],
  "onet-9671-analyze-details-sales-territories-assess": [
    "accts_n",
    "base_kusd",
    "grow_bps"
  ],
  "onet-9675-prepare-rental-lease-agreements-specifying": [
    "day_usd",
    "days_n",
    "dep_usd"
  ],
  "onet-9690-create-sales-service-contracts-products": [
    "seats_n",
    "seat_usd",
    "sla_bps"
  ],
  "onet-9695-write-technical-documentation-products": [
    "specs_n",
    "docd_n",
    "rev_ok"
  ],
  "property-depreciation-27yr": [
    "price_usd",
    "land_pct",
    "months_in"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-2443-prepare-documents-representation-contracts-purchas": [
    "docs_n",
    "pages_n",
    "signed_n"
  ],
  "onet-2447-compare-property-similar-properties-recently": [
    "adj_usd",
    "comp_psf",
    "subj_sf"
  ],
  "onet-2449-generate-lists-properties-compatible-buyers": [
    "beds_ok",
    "in_budg",
    "list_n"
  ],
  "onet-2459-evaluate-mortgage-options-help-clients": [
    "apr_bps",
    "loan_usd",
    "pts_bps"
  ],
  "onet-4601-monitor-fulfillment-purchase-contract-terms": [
    "late_n",
    "met_n",
    "terms_n"
  ],
  "onet-4605-maintain-knowledge-real-estate-law": [
    "done_hrs",
    "fair_hrs",
    "req_hrs"
  ],
  "onet-4606-check-completed-loan-attorneys-professionals": [
    "defects_n",
    "files_n",
    "passed_n"
  ],
  "onet-4609-maintain-awareness-current-income-tax": [
    "codes_n",
    "cur_n",
    "stale_n"
  ],
  "onet-7227-certify-eligibility-prospective-tenants-following": [
    "cap_usd",
    "hh_size",
    "inc_usd"
  ],
  "onet-7234-prepare-administer-contracts-provision-property": [
    "active_n",
    "mo_usd",
    "vendors"
  ],
  "onet-7245-analyze-property-values-taxes-zoning": [
    "assessed",
    "growth_bps",
    "mill_bps"
  ],
  "onet-8116-estimate-quote-prices-credit-contract": [
    "cost_usd",
    "lead_days",
    "marg_bps"
  ],
  "onet-8118-prepare-drawings-estimates-bids-meet": [
    "cont_bps",
    "lab_usd",
    "mat_usd"
  ],
  "onet-8122-monitor-market-conditions-product-innovations": [
    "comp_usd",
    "our_usd",
    "sku_cnt"
  ],
  "onet-9661-monitor-sales-staff-performance-goals": [
    "actual_usd",
    "quota_usd",
    "reps_n"
  ],
  "onet-9671-analyze-details-sales-territories-assess": [
    "accts_n",
    "base_kusd",
    "grow_bps"
  ],
  "onet-9675-prepare-rental-lease-agreements-specifying": [
    "day_usd",
    "days_n",
    "dep_usd"
  ],
  "onet-9690-create-sales-service-contracts-products": [
    "seat_usd",
    "seats_n",
    "sla_bps"
  ],
  "onet-9695-write-technical-documentation-products": [
    "docd_n",
    "rev_ok",
    "specs_n"
  ],
  "property-depreciation-27yr": [
    "land_pct",
    "months_in",
    "price_usd"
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

    def fn_render_dp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dn = u.int_in(d["docs_n"], 1, 500)
        sn = u.int_in(d["signed_n"], 0, 500)
        pg = u.int_in(d["pages_n"], 1, 5000)
        if None in (dn, sn, pg) or sn > dn:
            return u.inv(tid, "bad_input")
        op = dn - sn
        return {
            "task_id": tid,
            "status": "valid",
            "open_docs": op,
            "signed_bps": u.div_he(sn * 10000, dn),
            "closing_ok": op == 0,
        }

    def fn_render_cp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sf = u.int_in(d["subj_sf"], 200, 50000)
        ps = u.int_in(d["comp_psf"], 20, 5000)
        aj = u.int_in(d["adj_usd"], -500000, 500000)
        if None in (sf, ps, aj):
            return u.inv(tid, "bad_input")
        ev = sf * ps + aj
        if ev <= 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "est_usd": ev,
            "premium": aj > 0,
        }

    def fn_render_bm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["list_n"], 1, 5000)
        ib = u.int_in(d["in_budg"], 0, 5000)
        bk = u.int_in(d["beds_ok"], 0, 5000)
        if None in (ln, ib, bk) or ib > ln or bk > ln:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "fit_bps": u.div_he(ib * 10000, ln),
            "strong_match": ib >= 3 and bk >= 3,
        }

    def fn_render_me(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["loan_usd"], 10000, 10000000)
        ap = u.int_in(d["apr_bps"], 100, 2000)
        pt = u.int_in(d["pts_bps"], 0, 600)
        if None in (ln, ap, pt):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "yr1_int": u.div_he(ln * ap, 10000),
            "pts_usd": u.div_he(ln * pt, 10000),
            "low_rate": ap <= 650,
        }

    def fn_render_ft(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["terms_n"], 1, 500)
        mn = u.int_in(d["met_n"], 0, 500)
        lt = u.int_in(d["late_n"], 0, 500)
        if None in (tn, mn, lt) or mn > tn or lt > tn:
            return u.inv(tid, "bad_input")
        op = tn - mn
        return {
            "task_id": tid,
            "status": "valid",
            "open_n": op,
            "met_bps": u.div_he(mn * 10000, tn),
            "on_track": op == 0 and lt == 0,
        }

    RENDER_FNS = {
        "onet-2443-prepare-documents-representation-contracts-purchas": fn_render_dp,
        "onet-2447-compare-property-similar-properties-recently": fn_render_cp,
        "onet-2449-generate-lists-properties-compatible-buyers": fn_render_bm,
        "onet-2459-evaluate-mortgage-options-help-clients": fn_render_me,
        "onet-4601-monitor-fulfillment-purchase-contract-terms": fn_render_ft,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_lc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rh = u.int_in(d["req_hrs"], 1, 200)
        dh = u.int_in(d["done_hrs"], 0, 400)
        fh = u.int_in(d["fair_hrs"], 0, 100)
        if None in (rh, dh, fh) or fh > dh:
            return u.inv(tid, "bad_input")
        rm = rh - dh if dh < rh else 0
        return {
            "task_id": tid,
            "status": "valid",
            "rem_hrs": rm,
            "ce_met": rm == 0 and fh >= 3,
        }

    def fn_render_pc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["files_n"], 1, 5000)
        pn = u.int_in(d["passed_n"], 0, 5000)
        df = u.int_in(d["defects_n"], 0, 5000)
        if None in (fn, pn, df) or pn > fn:
            return u.inv(tid, "bad_input")
        fl = fn - pn
        return {
            "task_id": tid,
            "status": "valid",
            "failed_n": fl,
            "pass_bps": u.div_he(pn * 10000, fn),
            "review_ok": fl == 0 and df == 0,
        }

    def fn_render_zt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["codes_n"], 1, 5000)
        cr = u.int_in(d["cur_n"], 0, 5000)
        st = u.int_in(d["stale_n"], 0, 5000)
        if None in (cn, cr, st) or (cr + st) > cn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "cur_bps": u.div_he(cr * 10000, cn),
            "up_to_date": st == 0 and cr == cn,
        }

    def fn_render_te(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["inc_usd"], 0, 1000000)
        cp = u.int_in(d["cap_usd"], 1000, 1000000)
        hh = u.int_in(d["hh_size"], 1, 20)
        if None in (ic, cp, hh):
            return u.inv(tid, "bad_input")
        uc = ic <= cp
        return {
            "task_id": tid,
            "status": "valid",
            "margin_usd": cp - ic,
            "eligible": uc,
        }

    def fn_render_sc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vn = u.int_in(d["vendors"], 1, 500)
        ac = u.int_in(d["active_n"], 0, 500)
        mo = u.int_in(d["mo_usd"], 100, 1000000)
        if None in (vn, ac, mo) or ac > vn:
            return u.inv(tid, "bad_input")
        ia = vn - ac
        return {
            "task_id": tid,
            "status": "valid",
            "ann_usd": mo * 12,
            "inactive_n": ia,
            "all_active": ia == 0,
        }

    RENDER_FNS = {
        "onet-4605-maintain-knowledge-real-estate-law": fn_render_lc,
        "onet-4606-check-completed-loan-attorneys-professionals": fn_render_pc,
        "onet-4609-maintain-awareness-current-income-tax": fn_render_zt,
        "onet-7227-certify-eligibility-prospective-tenants-following": fn_render_te,
        "onet-7234-prepare-administer-contracts-provision-property": fn_render_sc,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_vz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        as_v = u.int_in(d["assessed"], 1000, 100000000)
        mb = u.int_in(d["mill_bps"], 10, 1000)
        gb = u.int_in(d["growth_bps"], -2000, 5000)
        if None in (as_v, mb, gb):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tax_usd": u.div_he(as_v * mb, 10000),
            "high_growth": gb >= 300,
        }

    def fn_render_d2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["price_usd"], 10000, 50000000)
        lp = u.int_in(d["land_pct"], 0, 90)
        mi = u.int_in(d["months_in"], 1, 12)
        if None in (pr, lp, mi):
            return u.inv(tid, "bad_input")
        bl = u.div_he(pr * (100 - lp), 100)
        an = u.div_he(bl * 2, 55)
        y1 = u.div_he(an * mi, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "bldg_usd": bl,
            "ann_dep": an,
            "yr1_dep": y1,
            "high_bldg": lp <= 25,
        }

    def fn_render_eq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cost_usd"], 10, 10000000)
        mb = u.int_in(d["marg_bps"], 0, 10000)
        ld = u.int_in(d["lead_days"], 1, 365)
        if None in (cs, mb, ld):
            return u.inv(tid, "bad_input")
        qt = cs + u.div_he(cs * mb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "quote_usd": qt,
            "fast_ship": ld <= 14,
        }

    def fn_render_be(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["mat_usd"], 0, 10000000)
        lb = u.int_in(d["lab_usd"], 0, 10000000)
        cb = u.int_in(d["cont_bps"], 0, 5000)
        if None in (mt, lb, cb) or (mt + lb) == 0:
            return u.inv(tid, "bad_input")
        bs = mt + lb
        bd = bs + u.div_he(bs * cb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_usd": bs,
            "bid_usd": bd,
            "lab_heavy": lb > mt,
        }

    def fn_render_mm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ou = u.int_in(d["our_usd"], 1, 1000000)
        cu = u.int_in(d["comp_usd"], 1, 1000000)
        sk = u.int_in(d["sku_cnt"], 1, 50000)
        if None in (ou, cu, sk):
            return u.inv(tid, "bad_input")
        df = ou - cu
        return {
            "task_id": tid,
            "status": "valid",
            "diff_usd": df,
            "diff_bps": u.div_he(df * 10000, cu),
            "priced_under": ou < cu,
        }

    RENDER_FNS = {
        "onet-7245-analyze-property-values-taxes-zoning": fn_render_vz,
        "property-depreciation-27yr": fn_render_d2,
        "onet-8116-estimate-quote-prices-credit-contract": fn_render_eq,
        "onet-8118-prepare-drawings-estimates-bids-meet": fn_render_be,
        "onet-8122-monitor-market-conditions-product-innovations": fn_render_mm,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_sp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qt = u.int_in(d["quota_usd"], 100, 50000000)
        ac = u.int_in(d["actual_usd"], 0, 50000000)
        rp = u.int_in(d["reps_n"], 1, 1000)
        if None in (qt, ac, rp):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "attain_bps": u.div_he(ac * 10000, qt),
            "per_rep": u.div_he(ac, rp),
            "goal_met": ac >= qt,
        }

    def fn_render_tq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["accts_n"], 1, 10000)
        bs = u.int_in(d["base_kusd"], 10, 500000)
        gb = u.int_in(d["grow_bps"], 0, 10000)
        if None in (ac, bs, gb):
            return u.inv(tid, "bad_input")
        tg = bs + u.div_he(bs * gb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "tgt_kusd": tg,
            "per_acct": u.div_he(tg * 1000, ac),
            "high_pot": gb >= 1500,
        }

    def fn_render_el(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        du = u.int_in(d["day_usd"], 10, 50000)
        dn = u.int_in(d["days_n"], 1, 365)
        dp = u.int_in(d["dep_usd"], 0, 200000)
        if None in (du, dn, dp):
            return u.inv(tid, "bad_input")
        rn = du * dn
        return {
            "task_id": tid,
            "status": "valid",
            "rent_usd": rn,
            "due_usd": rn + dp,
            "long_term": dn >= 30,
        }

    def fn_render_ct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["seats_n"], 1, 10000)
        su = u.int_in(d["seat_usd"], 10, 5000)
        sb = u.int_in(d["sla_bps"], 9000, 10000)
        if None in (st, su, sb):
            return u.inv(tid, "bad_input")
        ac = st * su
        return {
            "task_id": tid,
            "status": "valid",
            "acv_usd": ac,
            "high_sla": sb >= 9950,
            "ent_deal": ac >= 25000,
        }

    def fn_render_td(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["specs_n"], 1, 5000)
        dc = u.int_in(d["docd_n"], 0, 5000)
        rv = u.int_in(d["rev_ok"], 0, 5000)
        if None in (sp, dc, rv) or dc > sp or rv > dc:
            return u.inv(tid, "bad_input")
        ud = sp - dc
        return {
            "task_id": tid,
            "status": "valid",
            "undocd_n": ud,
            "cov_bps": u.div_he(dc * 10000, sp),
            "docs_done": ud == 0 and rv == sp,
        }

    RENDER_FNS = {
        "onet-9661-monitor-sales-staff-performance-goals": fn_render_sp,
        "onet-9671-analyze-details-sales-territories-assess": fn_render_tq,
        "onet-9675-prepare-rental-lease-agreements-specifying": fn_render_el,
        "onet-9690-create-sales-service-contracts-products": fn_render_ct,
        "onet-9695-write-technical-documentation-products": fn_render_td,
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
