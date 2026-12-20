#!/usr/bin/env python3
"""Clean-room independent verifier for gov-pub-liquor-license-proximity."""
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
  "gov-pub-liquor-license-proximity": "gov-pub-liquor-license-proximity",
  "gov-pub-muni-bond-debt-service": "gov-pub-muni-bond-debt-service",
  "gov-pub-muni-cemetery-care-fund": "gov-pub-muni-cemetery-care-fund",
  "gov-pub-muni-utility-block-audit": "gov-pub-muni-utility-block-audit",
  "gov-pub-municipal-lien-payoff": "gov-pub-municipal-lien-payoff",
  "gov-pub-offduty-detail-invoice": "gov-pub-offduty-detail-invoice",
  "gov-pub-ordinance-codify-diff": "gov-pub-ordinance-codify-diff",
  "gov-pub-sign-permit-code-check": "gov-pub-sign-permit-code-check",
  "gov-pub-snowplow-salt-inventory": "gov-pub-snowplow-salt-inventory",
  "leg-edgar-13f-holdings-xml": "leg-edgar-13f-holdings-xml",
  "leg-edgar-8k-item-clock-audit": "leg-edgar-8k-item-clock-audit",
  "leg-edgar-def14a-sct-payratio": "leg-edgar-def14a-sct-payratio",
  "leg-edgar-dei-cover-extract": "leg-edgar-dei-cover-extract",
  "leg-edgar-form-d-regd-extract": "leg-edgar-form-d-regd-extract",
  "leg-hague-design-view-audit": "leg-hague-design-view-audit",
  "leg-p3-availability-deduction": "leg-p3-availability-deduction",
  "leg-pacer-docket-pending-list": "leg-pacer-docket-pending-list",
  "leg-paris-priority-6m-12m-ics": "leg-paris-priority-6m-12m-ics",
  "leg-patent-pct-ib306-record-chg": "leg-patent-pct-ib306-record-chg",
  "leg-tm-abandon-revival-2mo-ics": "leg-tm-abandon-revival-2mo-ics"
}
REQ_FIELDS = {
  "gov-pub-liquor-license-proximity": [
    "dist_ft",
    "min_ft",
    "ward_cnt",
    "ward_cap"
  ],
  "gov-pub-muni-bond-debt-service": [
    "prin_k",
    "int_k",
    "rev_k",
    "min_bps"
  ],
  "gov-pub-muni-cemetery-care-fund": [
    "plot_usd",
    "mark_usd",
    "inter_usd",
    "care_bps"
  ],
  "gov-pub-muni-utility-block-audit": [
    "used_gal",
    "t1_cap",
    "t1_cents",
    "t2_cents"
  ],
  "gov-pub-municipal-lien-payoff": [
    "util_usd",
    "mow_usd",
    "code_usd",
    "days_late"
  ],
  "gov-pub-offduty-detail-invoice": [
    "hrs_x10",
    "rate_usd",
    "officers",
    "admin_bps"
  ],
  "gov-pub-ordinance-codify-diff": [
    "amended",
    "repealed",
    "added",
    "eff_days"
  ],
  "gov-pub-sign-permit-code-check": [
    "area_sf",
    "max_sf",
    "hgt_ft",
    "max_ft"
  ],
  "gov-pub-snowplow-salt-inventory": [
    "lane_mi",
    "lbs_mi",
    "stock_ton",
    "passes"
  ],
  "leg-edgar-13f-holdings-xml": [
    "infotable_xml",
    "reported_total_k"
  ],
  "leg-edgar-8k-item-clock-audit": [
    "filings",
    "on_time",
    "max_days",
    "item_cnt"
  ],
  "leg-edgar-def14a-sct-payratio": [
    "ceo_k",
    "med_k",
    "sal_k",
    "eq_k"
  ],
  "leg-edgar-dei-cover-extract": [
    "cover_html"
  ],
  "leg-edgar-form-d-regd-extract": [
    "form_d_xml"
  ],
  "leg-hague-design-view-audit": [
    "views_n",
    "sym_ok",
    "figs_n",
    "broken_n"
  ],
  "leg-p3-availability-deduction": [
    "base_k",
    "out_min",
    "rate_k",
    "cap_bps"
  ],
  "leg-pacer-docket-pending-list": [
    "docket_html"
  ],
  "leg-paris-priority-6m-12m-ics": [
    "win_mo",
    "elap_mo",
    "rem_days",
    "claims_n"
  ],
  "leg-patent-pct-ib306-record-chg": [
    "elap_mo",
    "changes",
    "verified",
    "days_buf"
  ],
  "leg-tm-abandon-revival-2mo-ics": [
    "elap_d",
    "fee_usd",
    "paid_usd",
    "classes"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-pub-liquor-license-proximity": [
    "dist_ft",
    "min_ft",
    "ward_cap",
    "ward_cnt"
  ],
  "gov-pub-muni-bond-debt-service": [
    "int_k",
    "min_bps",
    "prin_k",
    "rev_k"
  ],
  "gov-pub-muni-cemetery-care-fund": [
    "care_bps",
    "inter_usd",
    "mark_usd",
    "plot_usd"
  ],
  "gov-pub-muni-utility-block-audit": [
    "t1_cap",
    "t1_cents",
    "t2_cents",
    "used_gal"
  ],
  "gov-pub-municipal-lien-payoff": [
    "code_usd",
    "days_late",
    "mow_usd",
    "util_usd"
  ],
  "gov-pub-offduty-detail-invoice": [
    "admin_bps",
    "hrs_x10",
    "officers",
    "rate_usd"
  ],
  "gov-pub-ordinance-codify-diff": [
    "added",
    "amended",
    "eff_days",
    "repealed"
  ],
  "gov-pub-sign-permit-code-check": [
    "area_sf",
    "hgt_ft",
    "max_ft",
    "max_sf"
  ],
  "gov-pub-snowplow-salt-inventory": [
    "lane_mi",
    "lbs_mi",
    "passes",
    "stock_ton"
  ],
  "leg-edgar-13f-holdings-xml": [
    "infotable_xml",
    "reported_total_k"
  ],
  "leg-edgar-8k-item-clock-audit": [
    "filings",
    "item_cnt",
    "max_days",
    "on_time"
  ],
  "leg-edgar-def14a-sct-payratio": [
    "ceo_k",
    "eq_k",
    "med_k",
    "sal_k"
  ],
  "leg-edgar-dei-cover-extract": [
    "cover_html"
  ],
  "leg-edgar-form-d-regd-extract": [
    "form_d_xml"
  ],
  "leg-hague-design-view-audit": [
    "broken_n",
    "figs_n",
    "sym_ok",
    "views_n"
  ],
  "leg-p3-availability-deduction": [
    "base_k",
    "cap_bps",
    "out_min",
    "rate_k"
  ],
  "leg-pacer-docket-pending-list": [
    "docket_html"
  ],
  "leg-paris-priority-6m-12m-ics": [
    "claims_n",
    "elap_mo",
    "rem_days",
    "win_mo"
  ],
  "leg-patent-pct-ib306-record-chg": [
    "changes",
    "days_buf",
    "elap_mo",
    "verified"
  ],
  "leg-tm-abandon-revival-2mo-ics": [
    "classes",
    "elap_d",
    "fee_usd",
    "paid_usd"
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
    ROUTES = {
        "liq_prx": "gov-pub-liquor-license-proximity",
        "bnd_dsv": "gov-pub-muni-bond-debt-service",
        "cem_fnd": "gov-pub-muni-cemetery-care-fund",
        "utl_blk": "gov-pub-muni-utility-block-audit",
        "lin_pay": "gov-pub-municipal-lien-payoff",
    }

    def fn_check_lpx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        d0 = u.int_in(d["dist_ft"], 0, 50000)
        m0 = u.int_in(d["min_ft"], 50, 10000)
        w0 = u.int_in(d["ward_cnt"], 0, 500)
        p0 = u.int_in(d["ward_cap"], 1, 500)
        if any(v is None for v in (d0, m0, w0, p0)):
            return u.inv(tid, "bad_input")
        diff = d0 - m0
        left = p0 - w0 if p0 > w0 else 0
        res = {"task_id": tid, "status": "valid"}
        res["dist_gap"] = diff
        res["slots_left"] = left
        res["eligible"] = (d0 >= m0) and (p0 > w0)
        return res

    def fn_check_bds(tid, d, u):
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
        p = u.int_in(d["prin_k"], 1, 1000000)
        i = u.int_in(d["int_k"], 0, 1000000)
        r = u.int_in(d["rev_k"], 1, 10000000)
        m = u.int_in(d["min_bps"], 10000, 30000)
        if any(v is None for v in (p, i, r, m)):
            return u.inv(tid, "bad_input")
        tot = i + p
        ratio = rhe(10000 * r, tot)
        out = {"task_id": tid, "status": "valid"}
        out["total_ds_k"] = tot
        out["cov_bps"] = ratio
        out["cov_met"] = not (ratio < m)
        return out

    def fn_check_cmf(tid, d, u):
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
        p = u.int_in(d["plot_usd"], 0, 1000000)
        m = u.int_in(d["mark_usd"], 0, 500000)
        t = u.int_in(d["inter_usd"], 0, 500000)
        c = u.int_in(d["care_bps"], 500, 5000)
        if any(v is None for v in (p, m, t, c)) or p + m + t == 0:
            return u.inv(tid, "bad_input")
        tot = t + m + p
        care = rhe(c * p, 10000)
        gen = tot - care
        res = {"task_id": tid, "status": "valid"}
        res["gross_usd"] = tot
        res["care_usd"] = care
        res["gen_usd"] = gen
        res["care_ok"] = not (care < 1000)
        return res

    def fn_check_ubk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["used_gal"], 0, 1000000)
        c = u.int_in(d["t1_cap"], 100, 100000)
        a = u.int_in(d["t1_cents"], 1, 5000)
        b = u.int_in(d["t2_cents"], 1, 10000)
        if any(v is None for v in (g, c, a, b)):
            return u.inv(tid, "bad_input")
        g1 = g if g <= c else c
        g2 = g - c if g > c else 0
        amt = a * g1 + b * g2
        out = {"task_id": tid, "status": "valid"}
        out["t1_gal"] = g1
        out["t2_gal"] = g2
        out["bill_cents"] = amt
        out["over_t1"] = g > c
        return out

    def fn_check_lpy(tid, d, u):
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
        w = u.int_in(d["util_usd"], 0, 500000)
        m = u.int_in(d["mow_usd"], 0, 100000)
        k = u.int_in(d["code_usd"], 0, 500000)
        l = u.int_in(d["days_late"], 0, 3650)
        if any(v is None for v in (w, m, k, l)):
            return u.inv(tid, "bad_input")
        sub = k + m + w
        fee = rhe(l * sub, 3650)
        due = fee + sub
        res = {"task_id": tid, "status": "valid"}
        res["base_usd"] = sub
        res["pen_usd"] = fee
        res["payoff_usd"] = due
        res["high_lien"] = not (due < 5000)
        return res

    CHECK_FNS = {
        "gov-pub-liquor-license-proximity": fn_check_lpx,
        "gov-pub-muni-bond-debt-service": fn_check_bds,
        "gov-pub-muni-cemetery-care-fund": fn_check_cmf,
        "gov-pub-muni-utility-block-audit": fn_check_ubk,
        "gov-pub-municipal-lien-payoff": fn_check_lpy,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "ofd_inv": "gov-pub-offduty-detail-invoice",
        "ord_cdf": "gov-pub-ordinance-codify-diff",
        "sgn_prm": "gov-pub-sign-permit-code-check",
        "snw_slt": "gov-pub-snowplow-salt-inventory",
        "sec_13f": "leg-edgar-13f-holdings-xml",
    }

    def fn_check_ofd(tid, d, u):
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
        h = u.int_in(d["hrs_x10"], 10, 2000)
        r = u.int_in(d["rate_usd"], 20, 500)
        o = u.int_in(d["officers"], 1, 200)
        a = u.int_in(d["admin_bps"], 0, 3000)
        if any(v is None for v in (h, r, o, a)):
            return u.inv(tid, "bad_input")
        base = rhe(o * r * h, 10)
        fee = rhe(a * base, 10000)
        sm = fee + base
        res = {"task_id": tid, "status": "valid"}
        res["labor_usd"] = base
        res["admin_usd"] = fee
        res["total_usd"] = sm
        res["over_cap"] = sm > 10000
        return res

    def fn_check_ocd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["amended"], 0, 5000)
        r = u.int_in(d["repealed"], 0, 5000)
        d0 = u.int_in(d["added"], 0, 5000)
        e = u.int_in(d["eff_days"], 1, 365)
        if any(v is None for v in (a, r, d0, e)) or a + r + d0 == 0:
            return u.inv(tid, "bad_input")
        cnt = d0 + r + a
        delta = d0 - r
        out = {"task_id": tid, "status": "valid"}
        out["total_chg"] = cnt
        out["net_sec"] = delta
        out["fast_eff"] = e <= 29
        return out

    def fn_check_sgn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["area_sf"], 1, 5000)
        m = u.int_in(d["max_sf"], 10, 5000)
        h = u.int_in(d["hgt_ft"], 1, 200)
        f = u.int_in(d["max_ft"], 5, 200)
        if any(v is None for v in (a, m, h, f)):
            return u.inv(tid, "bad_input")
        ex_a = a - m if a > m else 0
        ex_h = h - f if h > f else 0
        res = {"task_id": tid, "status": "valid"}
        res["area_over"] = ex_a
        res["hgt_over"] = ex_h
        res["code_ok"] = (a <= m) and (h <= f)
        return res

    def fn_check_snw(tid, d, u):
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
        l = u.int_in(d["lane_mi"], 1, 10000)
        r = u.int_in(d["lbs_mi"], 50, 2000)
        s = u.int_in(d["stock_ton"], 0, 100000)
        p = u.int_in(d["passes"], 1, 20)
        if any(v is None for v in (l, r, s, p)):
            return u.inv(tid, "bad_input")
        req_t = rhe(p * r * l, 2000)
        bal = s - req_t
        out = {"task_id": tid, "status": "valid"}
        out["need_ton"] = req_t
        out["rem_ton"] = bal
        out["stock_ok"] = s >= req_t
        return out

    def fn_check_s13(tid, d, u):
        def chk_cusip(code):
            if len(code) != 9 or code[8] < "0" or code[8] > "9":
                return False
            acc = 0
            for pos in range(8):
                ch = code[pos]
                if "0" <= ch <= "9":
                    num = ord(ch) - 48
                elif "A" <= ch <= "Z":
                    num = ord(ch) - 55
                elif ch in "*@#":
                    num = 36 + "*@#".index(ch)
                else:
                    return False
                if pos & 1:
                    num <<= 1
                q, r = divmod(num, 10)
                acc += q + r
            return (10 - (acc % 10)) % 10 == int(code[8])

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        target = u.int_in(d["reported_total_k"], 1, 100000000)
        txt = d["infotable_xml"]
        if target is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = txt.strip()
        if len(s) > 800 or s[:4] != "<it>" or s[-5:] != "</it>":
            return u.inv(tid, "bad_input")
        inner = s[4:-5].strip()
        if not inner:
            return u.inv(tid, "bad_input")
        i = 0
        ln = len(inner)
        rcnt = vcnt = vtot = stot = 0
        while i < ln:
            while i < ln and inner[i] == " ":
                i += 1
            if i >= ln:
                break
            if inner[i:i + 3] != "<r>":
                return u.inv(tid, "bad_input")
            j = inner.find("</r>", i + 3)
            if j == -1:
                return u.inv(tid, "bad_input")
            seg = inner[i + 3:j]
            a1, a2 = seg.find("<c>"), seg.find("</c>")
            b1, b2 = seg.find("<v>"), seg.find("</v>")
            e1, e2 = seg.find("<s1>"), seg.find("</s1>")
            if a1 < 0 or a2 <= a1 or b1 <= a2 or b2 <= b1 or e1 <= b2 or e2 <= e1:
                return u.inv(tid, "bad_input")
            cp = seg[a1 + 3:a2].strip()
            vk = u.csv_int(seg[b1 + 3:b2].strip(), 1, 100000000)
            sh = u.csv_int(seg[e1 + 4:e2].strip(), 1, 1000000000)
            if len(cp) != 9 or vk is None or sh is None:
                return u.inv(tid, "bad_input")
            rcnt += 1
            if rcnt > 15:
                return u.inv(tid, "bad_input")
            if chk_cusip(cp):
                vcnt += 1
            vtot += vk
            stot += sh
            i = j + 4
        if rcnt == 0:
            return u.inv(tid, "bad_input")
        bad = rcnt - vcnt
        gap = vtot - target
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": rcnt,
            "valid_cusip_count": vcnt,
            "bad_cusip_count": bad,
            "sum_value_k": vtot,
            "total_shares": stot,
            "diff_k": gap,
            "tie_ok": (bad == 0) and (gap == 0),
        }

    CHECK_FNS = {
        "gov-pub-offduty-detail-invoice": fn_check_ofd,
        "gov-pub-ordinance-codify-diff": fn_check_ocd,
        "gov-pub-sign-permit-code-check": fn_check_sgn,
        "gov-pub-snowplow-salt-inventory": fn_check_snw,
        "leg-edgar-13f-holdings-xml": fn_check_s13,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "sec_8k": "leg-edgar-8k-item-clock-audit",
        "def_14a": "leg-edgar-def14a-sct-payratio",
        "dei_cov": "leg-edgar-dei-cover-extract",
        "frm_d": "leg-edgar-form-d-regd-extract",
        "hag_vw": "leg-hague-design-view-audit",
    }

    def fn_check_s8k(tid, d, u):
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
        f = u.int_in(d["filings"], 1, 5000)
        o = u.int_in(d["on_time"], 0, 5000)
        m = u.int_in(d["max_days"], 0, 100)
        i = u.int_in(d["item_cnt"], 1, 50)
        if any(v is None for v in (f, o, m, i)) or o > f:
            return u.inv(tid, "bad_input")
        miss_n = f - o
        bps = rhe(10000 * o, f)
        res = {"task_id": tid, "status": "valid"}
        res["late_cnt"] = miss_n
        res["rate_bps"] = bps
        res["timely"] = (o == f) and (m < 5)
        return res

    def fn_check_d14(tid, d, u):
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
        c = u.int_in(d["ceo_k"], 1, 10000000)
        m = u.int_in(d["med_k"], 1, 1000000)
        s = u.int_in(d["sal_k"], 0, 10000000)
        e = u.int_in(d["eq_k"], 0, 10000000)
        if any(v is None for v in (c, m, s, e)):
            return u.inv(tid, "bad_input")
        sm = e + s
        mult = rhe(c, m)
        out = {"task_id": tid, "status": "valid"}
        out["neo_sum_k"] = sm
        out["pay_ratio"] = mult
        out["high_ratio"] = not (mult < 200)
        return out

    def fn_check_dei(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["cover_html"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = txt.strip()
        if len(s) > 800 or s[:4] != "<ix>" or s[-5:] != "</ix>":
            return u.inv(tid, "bad_input")
        inner = s[4:-5].strip()
        if not inner:
            return u.inv(tid, "bad_input")
        tbl = {}
        i = 0
        ln = len(inner)
        while i < ln:
            while i < ln and inner[i] == " ":
                i += 1
            if i >= ln:
                break
            if inner[i:i + 6] != "<f n='":
                return u.inv(tid, "bad_input")
            k_end = inner.find("'>", i + 6)
            if k_end == -1:
                return u.inv(tid, "bad_input")
            key = inner[i + 6:k_end]
            v_end = inner.find("</f>", k_end + 2)
            if v_end == -1 or key[:4] != "dei:" or key in tbl:
                return u.inv(tid, "bad_input")
            val = inner[k_end + 2:v_end].strip()
            if not val:
                return u.inv(tid, "bad_input")
            tbl[key] = val
            if len(tbl) > 12:
                return u.inv(tid, "bad_input")
            i = v_end + 4
        if not tbl:
            return u.inv(tid, "bad_input")
        must = ("dei:EntityCentralIndexKey", "dei:DocumentType", "dei:EntityRegistrantName", "dei:EntityCommonStockSharesOutstanding")
        gap = sum(1 for k in must if k not in tbl)
        cik = tbl.get("dei:EntityCentralIndexKey", "")
        c_ok = len(cik) == 10 and all("0" <= c <= "9" for c in cik)
        dt = tbl.get("dei:DocumentType", "")
        sv = u.csv_int(tbl.get("dei:EntityCommonStockSharesOutstanding", ""), 1, 100000000000)
        sh = 0 if sv is None else sv
        return {
            "task_id": tid,
            "status": "valid",
            "fact_count": len(tbl),
            "missing_req_count": gap,
            "cik": cik,
            "cik_valid": c_ok,
            "doc_type": dt,
            "shares_out": sh,
            "cover_ok": (gap == 0) and c_ok and (dt in {"10-K", "10-Q", "8-K", "20-F"}) and (sh > 0),
        }

    def fn_check_fmd(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["form_d_xml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = txt.strip()
        if len(s) > 400 or s[:4] != "<ed>" or s[-5:] != "</ed>":
            return u.inv(tid, "bad_input")
        inner = s[4:-5]
        order = ("ex", "off", "sold", "inv", "nonacc", "st")
        fields = {}
        cur = 0
        for nm in order:
            o_tag = f"<{nm}>"
            c_tag = f"</{nm}>"
            if not inner.startswith(o_tag, cur):
                return u.inv(tid, "bad_input")
            end = inner.find(c_tag, cur + len(o_tag))
            if end == -1:
                return u.inv(tid, "bad_input")
            fields[nm] = inner[cur + len(o_tag):end].strip()
            cur = end + len(c_tag)
        if cur != len(inner):
            return u.inv(tid, "bad_input")
        tbl = {"06b": "506b", "06c": "506c", "504": "504"}
        if fields["ex"] not in tbl:
            return u.inv(tid, "bad_input")
        o = u.csv_int(fields["off"], 1, 100000000)
        sd = u.csv_int(fields["sold"], 0, 100000000)
        iv = u.csv_int(fields["inv"], 0, 10000)
        na = u.csv_int(fields["nonacc"], 0, 10000)
        if any(v is None for v in (o, sd, iv, na)) or sd > o or na > iv:
            return u.inv(tid, "bad_input")
        st_list = [z.strip() for z in fields["st"].split(",") if z.strip()]
        if len(st_list) < 1 or len(st_list) > 52 or len(set(st_list)) != len(st_list):
            return u.inv(tid, "bad_input")
        for st in st_list:
            if len(st) != 2 or not ("A" <= st[0] <= "Z" and "A" <= st[1] <= "Z"):
                return u.inv(tid, "bad_input")
        rule = tbl[fields["ex"]]
        pass_flag = (na == 0) if rule == "506c" else ((na <= 35) if rule == "506b" else (o <= 10000))
        return {
            "task_id": tid,
            "status": "valid",
            "exemption": rule,
            "remaining_k": o - sd,
            "sold_bps": rhe(sd * 10000, o),
            "state_count": len(st_list),
            "regd_ok": pass_flag,
        }

    def fn_check_hgv(tid, d, u):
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
        v = u.int_in(d["views_n"], 1, 50)
        s = u.int_in(d["sym_ok"], 0, 50)
        f = u.int_in(d["figs_n"], 1, 200)
        b = u.int_in(d["broken_n"], 0, 200)
        if any(v is None for v in (v, s, f, b)) or s > v:
            return u.inv(tid, "bad_input")
        short = 7 - v if v < 7 else 0
        rate = rhe(10000 * s, v)
        res = {"task_id": tid, "status": "valid"}
        res["miss_vw"] = short
        res["sym_bps"] = rate
        res["hague_ok"] = (v >= 7) and (s == v) and (b == 0)
        return res

    CHECK_FNS = {
        "leg-edgar-8k-item-clock-audit": fn_check_s8k,
        "leg-edgar-def14a-sct-payratio": fn_check_d14,
        "leg-edgar-dei-cover-extract": fn_check_dei,
        "leg-edgar-form-d-regd-extract": fn_check_fmd,
        "leg-hague-design-view-audit": fn_check_hgv,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "p3_ded": "leg-p3-availability-deduction",
        "pcr_dkt": "leg-pacer-docket-pending-list",
        "par_pri": "leg-paris-priority-6m-12m-ics",
        "pct_306": "leg-patent-pct-ib306-record-chg",
        "tm_rev": "leg-tm-abandon-revival-2mo-ics",
    }

    def fn_check_p3d(tid, d, u):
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
        b = u.int_in(d["base_k"], 100, 10000000)
        o = u.int_in(d["out_min"], 0, 50000)
        r = u.int_in(d["rate_k"], 1, 10000)
        c = u.int_in(d["cap_bps"], 100, 5000)
        if any(v is None for v in (b, o, r, c)):
            return u.inv(tid, "bad_input")
        gross = r * o
        lim = rhe(c * b, 10000)
        use = gross if gross <= lim else lim
        rem = b - use
        res = {"task_id": tid, "status": "valid"}
        res["ded_k"] = use
        res["net_k"] = rem
        res["capped"] = gross > lim
        return res

    def fn_check_pcr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["docket_html"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = txt.strip()
        if len(s) > 800 or s[:7] != "<table>" or s[-8:] != "</table>":
            return u.inv(tid, "bad_input")
        inner = s[7:-8].strip()
        if not inner:
            return u.inv(tid, "bad_input")
        i = 0
        ln = len(inner)
        recs = []
        while i < ln:
            while i < ln and inner[i] == " ":
                i += 1
            if i >= ln:
                break
            if inner[i:i + 4] != "<tr ":
                return u.inv(tid, "bad_input")
            gt = inner.find(">", i + 4)
            if gt == -1:
                return u.inv(tid, "bad_input")
            cl = inner.find("</tr>", gt + 1)
            if cl == -1:
                return u.inv(tid, "bad_input")
            am = {}
            for part in inner[i + 4:gt].strip().split():
                ep = part.find("=")
                if ep <= 0:
                    return u.inv(tid, "bad_input")
                ak, av = part[:ep], part[ep + 1:]
                if len(av) < 3 or av[0] != "'" or av[-1] != "'" or ak in am:
                    return u.inv(tid, "bad_input")
                am[ak] = av[1:-1]
            if not {"n", "d", "k"}.issubset(am) or not set(am).issubset({"n", "d", "k", "m"}):
                return u.inv(tid, "bad_input")
            num = u.csv_int(am["n"], 1, 99999)
            day = u.parse_date(am["d"])
            kind = am["k"]
            mid = am.get("m", "")
            if num is None or day is None or kind not in {"complaint", "answer", "motion", "order", "notice"}:
                return u.inv(tid, "bad_input")
            if kind in {"motion", "order"} and not mid:
                return u.inv(tid, "bad_input")
            recs.append((num, day, kind, mid))
            if len(recs) > 20:
                return u.inv(tid, "bad_input")
            i = cl + 5
        if not recs:
            return u.inv(tid, "bad_input")
        oerr = 0
        mots = set()
        ruls = set()
        prev_n = None
        prev_d = None
        for num, day, kind, mid in recs:
            if prev_n is not None and (day < prev_d or num <= prev_n):
                oerr += 1
            prev_n, prev_d = num, day
            if kind == "motion":
                mots.add(mid)
            elif kind == "order" and mid in mots:
                ruls.add(mid)
        pend = len(mots) - len(ruls)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(recs),
            "motion_count": len(mots),
            "ruled_count": len(ruls),
            "open_motion_count": pend,
            "order_errors": oerr,
            "docket_clean": (pend + oerr) == 0,
        }

    def fn_check_prs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["win_mo"], 6, 12)
        e = u.int_in(d["elap_mo"], 0, 36)
        r = u.int_in(d["rem_days"], 0, 400)
        c = u.int_in(d["claims_n"], 1, 500)
        if any(v is None for v in (w, e, r, c)):
            return u.inv(tid, "bad_input")
        left = w - e if w > e else 0
        late = e > w
        res = {"task_id": tid, "status": "valid"}
        res["mo_left"] = left
        res["overdue"] = late
        res["urgent"] = (e <= w) and (r <= 30)
        return res

    def fn_check_pct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["elap_mo"], 0, 60)
        c = u.int_in(d["changes"], 1, 500)
        v = u.int_in(d["verified"], 0, 500)
        b = u.int_in(d["days_buf"], 0, 1000)
        if any(v is None for v in (e, c, v, b)) or v > c:
            return u.inv(tid, "bad_input")
        left = c - v
        rem = 30 - e if e < 30 else 0
        out = {"task_id": tid, "status": "valid"}
        out["pend_chg"] = left
        out["mo_rem"] = rem
        out["cutoff_ok"] = (e <= 30) and (v == c)
        return out

    def fn_check_tmr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["elap_d"], 0, 365)
        f = u.int_in(d["fee_usd"], 50, 5000)
        p = u.int_in(d["paid_usd"], 0, 50000)
        c = u.int_in(d["classes"], 1, 45)
        if any(v is None for v in (e, f, p, c)):
            return u.inv(tid, "bad_input")
        rem = 60 - e if e < 60 else 0
        owed = c * f - p if c * f > p else 0
        res = {"task_id": tid, "status": "valid"}
        res["days_left"] = rem
        res["fee_due"] = owed
        res["rev_ok"] = (e <= 60) and (p >= c * f)
        return res

    CHECK_FNS = {
        "leg-p3-availability-deduction": fn_check_p3d,
        "leg-pacer-docket-pending-list": fn_check_pcr,
        "leg-paris-priority-6m-12m-ics": fn_check_prs,
        "leg-patent-pct-ib306-record-chg": fn_check_pct,
        "leg-tm-abandon-revival-2mo-ics": fn_check_tmr,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Liquor-license applications + school/church geo coords & ward quotas to audit": "gov-pub-liquor-license-proximity",
  "General-obligation / revenue bond serial maturity table to P&I & coverage tie": "gov-pub-muni-bond-debt-service",
  "Municipal cemetery interment, marker-permit & plot-sale receipts to fund split": "gov-pub-muni-cemetery-care-fund",
  "Municipal water/sewer/trash billing export vs rate ordinance blocks to audit": "gov-pub-muni-utility-block-audit",
  "Municipal lien-search parcel request to unpaid utility, mowing & code payoff": "gov-pub-municipal-lien-payoff",
  "Off-duty police/fire detail timesheets + vendor billing rates to invoice tie": "gov-pub-offduty-detail-invoice",
  "Passed municipal ordinances log to code-section amendment, repeal & effective QA": "gov-pub-ordinance-codify-diff",
  "Commercial sign permit specs (area, height, frontage) to zoning sign-code audit": "gov-pub-sign-permit-code-check",
  "Winter snow-route lane-miles + truck spreader rates to salt tonnage & route": "gov-pub-snowplow-salt-inventory",
  "SEC Form 13F-HR infotable XML to CUSIP check & x1000 market-value sum": "leg-edgar-13f-holdings-xml",
  "SEC Form 8-K filing batch metadata to Item enum & 4-biz-day timeliness": "leg-edgar-8k-item-clock-audit",
  "SEC DEF 14A Summary Comp Table text to NEO pay column sum & CEO ratio": "leg-edgar-def14a-sct-payratio",
  "SEC Form 10-K/10-Q iXBRL cover-page HTML to dei: facts & CIK JSON": "leg-edgar-dei-cover-extract",
  "SEC Form D XML filing to Reg D 506(b)/506(c) exemption & state-notice": "leg-edgar-form-d-regd-extract",
  "Hague / USPTO design patent figure metadata JSON to 7-view symmetry audit": "leg-hague-design-view-audit",
  "Public-private concession KPI outage log to availability-payment net JSON": "leg-p3-availability-deduction",
  "PACER / CM-ECF docket HTML/text to chronological entry & open-motion": "leg-pacer-docket-pending-list",
  "First-filed utility/design/TM priority dates to Paris 6m/12m deadline": "leg-paris-priority-6m-12m-ics",
  "PCT Rule 92bis assignment/address update log to 30-month cutoff check": "leg-patent-pct-ib306-record-chg",
  "USPTO Trademark Notice of Abandonment log to 2-month petition window": "leg-tm-abandon-revival-2mo-ics"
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
