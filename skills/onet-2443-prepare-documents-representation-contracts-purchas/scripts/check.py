#!/usr/bin/env python3
"""Clean-room independent verifier for onet-2443-prepare-documents-representation-contracts-purchas."""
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

    def fn_check_dp(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["docs_n"], 1, 500)
        s = u.int_in(d["signed_n"], 0, 500)
        p = u.int_in(d["pages_n"], 1, 5000)
        if any(x is None for x in (n, s, p)) or s > n:
            return u.inv(tid, "bad_input")
        rem = n - s
        bps = rhe(s * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "open_docs": rem,
            "signed_bps": bps,
            "closing_ok": not (rem > 0),
        }

    def fn_check_cp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["subj_sf"], 200, 50000)
        p = u.int_in(d["comp_psf"], 20, 5000)
        a = u.int_in(d["adj_usd"], -500000, 500000)
        if any(x is None for x in (s, p, a)):
            return u.inv(tid, "bad_input")
        val = (p * s) + a
        if val < 1:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "est_usd": val,
            "premium": a >= 1,
        }

    def fn_check_bm(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["list_n"], 1, 5000)
        b = u.int_in(d["in_budg"], 0, 5000)
        r = u.int_in(d["beds_ok"], 0, 5000)
        if any(x is None for x in (n, b, r)) or b > n or r > n:
            return u.inv(tid, "bad_input")
        bps = rhe(b * 10000, n)
        ok = False
        if b > 2 and r > 2:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "fit_bps": bps,
            "strong_match": ok,
        }

    def fn_check_me(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["loan_usd"], 10000, 10000000)
        r = u.int_in(d["apr_bps"], 100, 2000)
        p = u.int_in(d["pts_bps"], 0, 600)
        if any(x is None for x in (l, r, p)):
            return u.inv(tid, "bad_input")
        intr = rhe(l * r, 10000)
        fee = rhe(l * p, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "yr1_int": intr,
            "pts_usd": fee,
            "low_rate": not (r > 650),
        }

    def fn_check_ft(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["terms_n"], 1, 500)
        m = u.int_in(d["met_n"], 0, 500)
        l = u.int_in(d["late_n"], 0, 500)
        if any(x is None for x in (t, m, l)) or m > t or l > t:
            return u.inv(tid, "bad_input")
        gap = t - m
        bps = rhe(m * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "open_n": gap,
            "met_bps": bps,
            "on_track": not (gap > 0 or l > 0),
        }

    CHECK_FNS = {
        "onet-2443-prepare-documents-representation-contracts-purchas": fn_check_dp,
        "onet-2447-compare-property-similar-properties-recently": fn_check_cp,
        "onet-2449-generate-lists-properties-compatible-buyers": fn_check_bm,
        "onet-2459-evaluate-mortgage-options-help-clients": fn_check_me,
        "onet-4601-monitor-fulfillment-purchase-contract-terms": fn_check_ft,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_lc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_hrs"], 1, 200)
        h = u.int_in(d["done_hrs"], 0, 400)
        f = u.int_in(d["fair_hrs"], 0, 100)
        if any(x is None for x in (r, h, f)) or f > h:
            return u.inv(tid, "bad_input")
        need = max(0, r - h)
        ok = False
        if need == 0 and f > 2:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "rem_hrs": need,
            "ce_met": ok,
        }

    def fn_check_pc(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files_n"], 1, 5000)
        p = u.int_in(d["passed_n"], 0, 5000)
        x = u.int_in(d["defects_n"], 0, 5000)
        if any(v is None for v in (f, p, x)) or p > f:
            return u.inv(tid, "bad_input")
        bad = f - p
        bps = rhe(p * 10000, f)
        return {
            "task_id": tid,
            "status": "valid",
            "failed_n": bad,
            "pass_bps": bps,
            "review_ok": not (bad > 0 or x > 0),
        }

    def fn_check_zt(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["codes_n"], 1, 5000)
        c = u.int_in(d["cur_n"], 0, 5000)
        s = u.int_in(d["stale_n"], 0, 5000)
        if any(x is None for x in (n, c, s)) or (c + s) > n:
            return u.inv(tid, "bad_input")
        bps = rhe(c * 10000, n)
        ok = False
        if s == 0 and c == n:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "cur_bps": bps,
            "up_to_date": ok,
        }

    def fn_check_te(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inc_usd"], 0, 1000000)
        c = u.int_in(d["cap_usd"], 1000, 1000000)
        h = u.int_in(d["hh_size"], 1, 20)
        if any(x is None for x in (i, c, h)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "margin_usd": c - i,
            "eligible": not (i > c),
        }

    def fn_check_sc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vendors"], 1, 500)
        a = u.int_in(d["active_n"], 0, 500)
        m = u.int_in(d["mo_usd"], 100, 1000000)
        if any(x is None for x in (v, a, m)) or a > v:
            return u.inv(tid, "bad_input")
        off = v - a
        return {
            "task_id": tid,
            "status": "valid",
            "ann_usd": 12 * m,
            "inactive_n": off,
            "all_active": not (off > 0),
        }

    CHECK_FNS = {
        "onet-4605-maintain-knowledge-real-estate-law": fn_check_lc,
        "onet-4606-check-completed-loan-attorneys-professionals": fn_check_pc,
        "onet-4609-maintain-awareness-current-income-tax": fn_check_zt,
        "onet-7227-certify-eligibility-prospective-tenants-following": fn_check_te,
        "onet-7234-prepare-administer-contracts-provision-property": fn_check_sc,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_vz(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["assessed"], 1000, 100000000)
        m = u.int_in(d["mill_bps"], 10, 1000)
        g = u.int_in(d["growth_bps"], -2000, 5000)
        if any(x is None for x in (v, m, g)):
            return u.inv(tid, "bad_input")
        tx = rhe(v * m, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_usd": tx,
            "high_growth": not (g < 300),
        }

    def fn_check_d2(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["price_usd"], 10000, 50000000)
        l = u.int_in(d["land_pct"], 0, 90)
        m = u.int_in(d["months_in"], 1, 12)
        if any(x is None for x in (p, l, m)):
            return u.inv(tid, "bad_input")
        b = rhe(p * (100 - l), 100)
        yr = rhe(2 * b, 55)
        first = rhe(yr * m, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "bldg_usd": b,
            "ann_dep": yr,
            "yr1_dep": first,
            "high_bldg": not (l > 25),
        }

    def fn_check_eq(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cost_usd"], 10, 10000000)
        m = u.int_in(d["marg_bps"], 0, 10000)
        l = u.int_in(d["lead_days"], 1, 365)
        if any(x is None for x in (c, m, l)):
            return u.inv(tid, "bad_input")
        tot = c + rhe(c * m, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "quote_usd": tot,
            "fast_ship": not (l > 14),
        }

    def fn_check_be(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mat_usd"], 0, 10000000)
        l = u.int_in(d["lab_usd"], 0, 10000000)
        c = u.int_in(d["cont_bps"], 0, 5000)
        if any(x is None for x in (m, l, c)) or (m + l) < 1:
            return u.inv(tid, "bad_input")
        sub = m + l
        tot = sub + rhe(sub * c, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "base_usd": sub,
            "bid_usd": tot,
            "lab_heavy": m < l,
        }

    def fn_check_mm(tid, d, u):
        def rhe(a, b):
            if a < 0:
                return -rhe(-a, b)
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["our_usd"], 1, 1000000)
        c = u.int_in(d["comp_usd"], 1, 1000000)
        s = u.int_in(d["sku_cnt"], 1, 50000)
        if any(x is None for x in (o, c, s)):
            return u.inv(tid, "bad_input")
        gap = o - c
        bps = rhe(gap * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "diff_usd": gap,
            "diff_bps": bps,
            "priced_under": c > o,
        }

    CHECK_FNS = {
        "onet-7245-analyze-property-values-taxes-zoning": fn_check_vz,
        "property-depreciation-27yr": fn_check_d2,
        "onet-8116-estimate-quote-prices-credit-contract": fn_check_eq,
        "onet-8118-prepare-drawings-estimates-bids-meet": fn_check_be,
        "onet-8122-monitor-market-conditions-product-innovations": fn_check_mm,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_sp(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["quota_usd"], 100, 50000000)
        a = u.int_in(d["actual_usd"], 0, 50000000)
        r = u.int_in(d["reps_n"], 1, 1000)
        if any(x is None for x in (q, a, r)):
            return u.inv(tid, "bad_input")
        bps = rhe(a * 10000, q)
        avg = rhe(a, r)
        return {
            "task_id": tid,
            "status": "valid",
            "attain_bps": bps,
            "per_rep": avg,
            "goal_met": not (a < q),
        }

    def fn_check_tq(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["accts_n"], 1, 10000)
        b = u.int_in(d["base_kusd"], 10, 500000)
        g = u.int_in(d["grow_bps"], 0, 10000)
        if any(x is None for x in (n, b, g)):
            return u.inv(tid, "bad_input")
        tgt = b + rhe(b * g, 10000)
        each = rhe(tgt * 1000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "tgt_kusd": tgt,
            "per_acct": each,
            "high_pot": not (g < 1500),
        }

    def fn_check_el(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["day_usd"], 10, 50000)
        n = u.int_in(d["days_n"], 1, 365)
        p = u.int_in(d["dep_usd"], 0, 200000)
        if any(x is None for x in (r, n, p)):
            return u.inv(tid, "bad_input")
        fee = n * r
        return {
            "task_id": tid,
            "status": "valid",
            "rent_usd": fee,
            "due_usd": fee + p,
            "long_term": not (n < 30),
        }

    def fn_check_ct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["seats_n"], 1, 10000)
        u_v = u.int_in(d["seat_usd"], 10, 5000)
        s = u.int_in(d["sla_bps"], 9000, 10000)
        if any(x is None for x in (n, u_v, s)):
            return u.inv(tid, "bad_input")
        val = u_v * n
        return {
            "task_id": tid,
            "status": "valid",
            "acv_usd": val,
            "high_sla": not (s < 9950),
            "ent_deal": not (val < 25000),
        }

    def fn_check_td(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["specs_n"], 1, 5000)
        c = u.int_in(d["docd_n"], 0, 5000)
        r = u.int_in(d["rev_ok"], 0, 5000)
        if any(x is None for x in (s, c, r)) or c > s or r > c:
            return u.inv(tid, "bad_input")
        gap = s - c
        bps = rhe(c * 10000, s)
        ok = False
        if gap == 0 and r == s:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "undocd_n": gap,
            "cov_bps": bps,
            "docs_done": ok,
        }

    CHECK_FNS = {
        "onet-9661-monitor-sales-staff-performance-goals": fn_check_sp,
        "onet-9671-analyze-details-sales-territories-assess": fn_check_tq,
        "onet-9675-prepare-rental-lease-agreements-specifying": fn_check_el,
        "onet-9690-create-sales-service-contracts-products": fn_check_ct,
        "onet-9695-write-technical-documentation-products": fn_check_td,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare documents such as representation contracts, purchase agreements, closing statements, deeds, and leases": "onet-2443-prepare-documents-representation-contracts-purchas",
  "Compare a property with similar properties that have recently sold to determine its competitive market price": "onet-2447-compare-property-similar-properties-recently",
  "Generate lists of properties that are compatible with buyers' needs and financial resources": "onet-2449-generate-lists-properties-compatible-buyers",
  "Evaluate mortgage options to help clients obtain financing at the best prevailing rates and terms": "onet-2459-evaluate-mortgage-options-help-clients",
  "Monitor fulfillment of purchase contract terms to ensure that they are handled in a timely manner": "onet-4601-monitor-fulfillment-purchase-contract-terms",
  "Maintain knowledge of real estate law, local economies, fair housing laws, types of available mortgages": "onet-4605-maintain-knowledge-real-estate-law",
  "Check work completed by loan officers, attorneys, or other professionals to ensure that it is performed properly": "onet-4606-check-completed-loan-attorneys-professionals",
  "Maintain awareness of current income tax regulations, local zoning, building and tax laws": "onet-4609-maintain-awareness-current-income-tax",
  "Determine and certify the eligibility of prospective tenants, following government regulations": "onet-7227-certify-eligibility-prospective-tenants-following",
  "Prepare and administer contracts for provision of property services": "onet-7234-prepare-administer-contracts-provision-property",
  "Analyze information on property values, taxes, zoning, population growth": "onet-7245-analyze-property-values-taxes-zoning",
  "Estimate or quote prices, credit or contract terms, warranties, and delivery dates": "onet-8116-estimate-quote-prices-credit-contract",
  "Prepare drawings, estimates, and bids that meet specific customer needs": "onet-8118-prepare-drawings-estimates-bids-meet",
  "Monitor market conditions, product innovations, and competitors' products, prices, and sales": "onet-8122-monitor-market-conditions-product-innovations",
  "Monitor sales staff performance to ensure that goals are met": "onet-9661-monitor-sales-staff-performance-goals",
  "Analyze details of sales territories to assess their growth potential and to set quotas": "onet-9671-analyze-details-sales-territories-assess",
  "Prepare rental or lease agreements, specifying charges and payment procedures for use of machinery, tools": "onet-9675-prepare-rental-lease-agreements-specifying",
  "Create sales or service contracts for products or services": "onet-9690-create-sales-service-contracts-products",
  "Write technical documentation for products": "onet-9695-write-technical-documentation-products",
  "Rental purchase price, land/building split & placed-in-service date to 27.5-yr table": "property-depreciation-27yr"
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
