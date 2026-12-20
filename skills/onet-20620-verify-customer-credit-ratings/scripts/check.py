#!/usr/bin/env python3
"""Clean-room independent verifier for onet-20620-verify-customer-credit-ratings."""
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
  "onet-20620-verify-customer-credit-ratings": "onet-20620-verify-customer-credit-ratings",
  "onet-20900-record-maintain-clients-vendors-travel": "onet-20900-record-maintain-clients-vendors-travel",
  "onet-23197-complete-sales-order-tickets-submit": "onet-23197-complete-sales-order-tickets-submit",
  "onet-23198-report-positions-trading-results": "onet-23198-report-positions-trading-results",
  "onet-23204-develop-financial-plans-analysis-clients": "onet-23204-develop-financial-plans-analysis-clients",
  "onet-23205-review-securities-transactions-accuracy-conforman": "onet-23205-review-securities-transactions-accuracy-conforman",
  "onet-23208-track-analyze-factors-affect-price": "onet-23208-track-analyze-factors-affect-price",
  "onet-23211-evaluate-costs-revenue-agreements-continued": "onet-23211-evaluate-costs-revenue-agreements-continued",
  "onet-23213-calculate-costs-billings-commissions": "onet-23213-calculate-costs-billings-commissions",
  "onet-23214-prepare-financial-reports-monitor-client": "onet-23214-prepare-financial-reports-monitor-client",
  "onet-23219-prepare-send-requests-price-quotations": "onet-23219-prepare-send-requests-price-quotations",
  "onet-23224-compute-compare-costs-services": "onet-23224-compute-compare-costs-services",
  "onet-23227-create-forms-agreements-complete-sales": "onet-23227-create-forms-agreements-complete-sales",
  "onet-23231-identify-prospective-customers-business-directori": "onet-23231-identify-prospective-customers-business-directori",
  "onet-23234-monitor-market-conditions-innovations-competitors": "onet-23234-monitor-market-conditions-innovations-competitors",
  "onet-2405-establish-identify-prices-goods-services": "onet-2405-establish-identify-prices-goods-services",
  "onet-2411-calculate-total-payments-received-during": "onet-2411-calculate-total-payments-received-during",
  "onet-2412-compute-record-totals-transactions": "onet-2412-compute-record-totals-transactions",
  "onet-2421-compile-maintain-monetary-reports-records": "onet-2421-compile-maintain-monetary-reports-records",
  "onet-2423-post-charges-against-guests-patients": "onet-2423-post-charges-against-guests-patients"
}
REQ_FIELDS = {
  "onet-20620-verify-customer-credit-ratings": [
    "scr_val",
    "dti_bps",
    "dlq_cnt",
    "lim_cts"
  ],
  "onet-20900-record-maintain-clients-vendors-travel": [
    "pkg_tot",
    "cnf_ok",
    "vnd_ok",
    "pay_ok"
  ],
  "onet-23197-complete-sales-order-tickets-submit": [
    "shr_cnt",
    "lim_cts",
    "buy_cts",
    "sig_ok"
  ],
  "onet-23198-report-positions-trading-results": [
    "beg_cts",
    "end_cts",
    "fee_cts",
    "pnl_rpt"
  ],
  "onet-23204-develop-financial-plans-analysis-clients": [
    "inc_cts",
    "sav_cts",
    "dbt_cts",
    "emg_mo"
  ],
  "onet-23205-review-securities-transactions-accuracy-conforman": [
    "txn_tot",
    "acc_ok",
    "reg_ok",
    "brch_c"
  ],
  "onet-23208-track-analyze-factors-affect-price": [
    "old_cts",
    "new_cts",
    "vol_bps",
    "alt_bps"
  ],
  "onet-23211-evaluate-costs-revenue-agreements-continued": [
    "rev_cts",
    "cst_cts",
    "min_bps",
    "rem_mo"
  ],
  "onet-23213-calculate-costs-billings-commissions": [
    "hrs_cnt",
    "rate_ct",
    "com_bps",
    "exp_cts"
  ],
  "onet-23214-prepare-financial-reports-monitor-client": [
    "cur_ast",
    "cur_lia",
    "cash_ct",
    "burn_ct"
  ],
  "onet-23219-prepare-send-requests-price-quotations": [
    "vnd_tot",
    "snt_cnt",
    "rsp_cnt",
    "min_rsp"
  ],
  "onet-23224-compute-compare-costs-services": [
    "bid_a",
    "bid_b",
    "bid_c",
    "bgt_cts"
  ],
  "onet-23227-create-forms-agreements-complete-sales": [
    "cls_tot",
    "cls_ok",
    "sig_cnt",
    "sig_req"
  ],
  "onet-23231-identify-prospective-customers-business-directori": [
    "dir_cnt",
    "ref_cnt",
    "qul_cnt",
    "dup_cnt"
  ],
  "onet-23234-monitor-market-conditions-innovations-competitors": [
    "our_cts",
    "cmp_cts",
    "fea_our",
    "fea_cmp"
  ],
  "onet-2405-establish-identify-prices-goods-services": [
    "qty_cnt",
    "prc_cts",
    "tax_bps",
    "tip_cts"
  ],
  "onet-2411-calculate-total-payments-received-during": [
    "csh_cts",
    "crd_cts",
    "chk_cts",
    "sls_cts"
  ],
  "onet-2412-compute-record-totals-transactions": [
    "pos_cnt",
    "pos_cts",
    "ref_cts",
    "net_rpt"
  ],
  "onet-2421-compile-maintain-monetary-reports-records": [
    "log_tot",
    "ver_ok",
    "lag_day",
    "cap_day"
  ],
  "onet-2423-post-charges-against-guests-patients": [
    "rm_cts",
    "svc_cts",
    "dep_cts",
    "bal_rpt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-20620-verify-customer-credit-ratings": [
    "dlq_cnt",
    "dti_bps",
    "lim_cts",
    "scr_val"
  ],
  "onet-20900-record-maintain-clients-vendors-travel": [
    "cnf_ok",
    "pay_ok",
    "pkg_tot",
    "vnd_ok"
  ],
  "onet-23197-complete-sales-order-tickets-submit": [
    "buy_cts",
    "lim_cts",
    "shr_cnt",
    "sig_ok"
  ],
  "onet-23198-report-positions-trading-results": [
    "beg_cts",
    "end_cts",
    "fee_cts",
    "pnl_rpt"
  ],
  "onet-23204-develop-financial-plans-analysis-clients": [
    "dbt_cts",
    "emg_mo",
    "inc_cts",
    "sav_cts"
  ],
  "onet-23205-review-securities-transactions-accuracy-conforman": [
    "acc_ok",
    "brch_c",
    "reg_ok",
    "txn_tot"
  ],
  "onet-23208-track-analyze-factors-affect-price": [
    "alt_bps",
    "new_cts",
    "old_cts",
    "vol_bps"
  ],
  "onet-23211-evaluate-costs-revenue-agreements-continued": [
    "cst_cts",
    "min_bps",
    "rem_mo",
    "rev_cts"
  ],
  "onet-23213-calculate-costs-billings-commissions": [
    "com_bps",
    "exp_cts",
    "hrs_cnt",
    "rate_ct"
  ],
  "onet-23214-prepare-financial-reports-monitor-client": [
    "burn_ct",
    "cash_ct",
    "cur_ast",
    "cur_lia"
  ],
  "onet-23219-prepare-send-requests-price-quotations": [
    "min_rsp",
    "rsp_cnt",
    "snt_cnt",
    "vnd_tot"
  ],
  "onet-23224-compute-compare-costs-services": [
    "bgt_cts",
    "bid_a",
    "bid_b",
    "bid_c"
  ],
  "onet-23227-create-forms-agreements-complete-sales": [
    "cls_ok",
    "cls_tot",
    "sig_cnt",
    "sig_req"
  ],
  "onet-23231-identify-prospective-customers-business-directori": [
    "dir_cnt",
    "dup_cnt",
    "qul_cnt",
    "ref_cnt"
  ],
  "onet-23234-monitor-market-conditions-innovations-competitors": [
    "cmp_cts",
    "fea_cmp",
    "fea_our",
    "our_cts"
  ],
  "onet-2405-establish-identify-prices-goods-services": [
    "prc_cts",
    "qty_cnt",
    "tax_bps",
    "tip_cts"
  ],
  "onet-2411-calculate-total-payments-received-during": [
    "chk_cts",
    "crd_cts",
    "csh_cts",
    "sls_cts"
  ],
  "onet-2412-compute-record-totals-transactions": [
    "net_rpt",
    "pos_cnt",
    "pos_cts",
    "ref_cts"
  ],
  "onet-2421-compile-maintain-monetary-reports-records": [
    "cap_day",
    "lag_day",
    "log_tot",
    "ver_ok"
  ],
  "onet-2423-post-charges-against-guests-patients": [
    "bal_rpt",
    "dep_cts",
    "rm_cts",
    "svc_cts"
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
        "crd_rat": "onet-20620-verify-customer-credit-ratings",
        "trv_pkg": "onet-20900-record-maintain-clients-vendors-travel",
        "ord_tkt": "onet-23197-complete-sales-order-tickets-submit",
        "pos_trd": "onet-23198-report-positions-trading-results",
        "fin_pln": "onet-23204-develop-financial-plans-analysis-clients",
    }

    def fn_check_crd_rat(tid, d, u):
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
        s = u.int_in(d["scr_val"], 300, 850)
        b = u.int_in(d["dti_bps"], 0, 10000)
        k = u.int_in(d["dlq_cnt"], 0, 50)
        l = u.int_in(d["lim_cts"], 100, 10**8)
        if any(x is None for x in (s, b, k, l)):
            return u.inv(tid, "bad_input")
        good = (s > 679) and not (b > 4000) and not (k >= 1)
        lim = l if good else rhe(l, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "appr_cts": lim,
            "crd_ok": good,
        }

    def fn_check_trv_pkg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["pkg_tot"], 1, 5000)
        c = u.int_in(d["cnf_ok"], 0, 5000)
        v = u.int_in(d["vnd_ok"], 0, 5000)
        p = u.int_in(d["pay_ok"], 0, 5000)
        if any(x is None for x in (t, c, v, p)) or c > t or v > t or p > t:
            return u.inv(tid, "bad_input")
        tot = 3 * t - (c + v + p)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "pkg_pass": not (tot >= 1),
        }

    def fn_check_ord_tkt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["shr_cnt"], 1, 100000)
        p = u.int_in(d["lim_cts"], 1, 10**6)
        b = u.int_in(d["buy_cts"], 0, 10**11)
        s = u.int_in(d["sig_ok"], 0, 1)
        if any(x is None for x in (q, p, b, s)):
            return u.inv(tid, "bad_input")
        val = q * p
        left = b - val
        return {
            "task_id": tid,
            "status": "valid",
            "notl_cts": val,
            "rem_cts": left,
            "tkt_ok": not (left < 0) and (s > 0),
        }

    def fn_check_pos_trd(tid, d, u):
        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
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
        b = u.int_in(d["beg_cts"], 100, 10**10)
        e = u.int_in(d["end_cts"], 0, 10**10)
        f = u.int_in(d["fee_cts"], 0, 10**7)
        r = u.int_in(d["pnl_rpt"], -10**10, 10**10)
        if any(x is None for x in (b, e, f, r)):
            return u.inv(tid, "bad_input")
        pnl = e - (b + f)
        pct = rhe(pnl * 10000, b)
        return {
            "task_id": tid,
            "status": "valid",
            "net_pnl": pnl,
            "ret_bps": pct,
            "tie_ok": (pnl - r) == 0,
        }

    def fn_check_fin_pln(tid, d, u):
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
        i = u.int_in(d["inc_cts"], 100, 10**9)
        s = u.int_in(d["sav_cts"], 0, 10**9)
        b = u.int_in(d["dbt_cts"], 0, 10**9)
        m = u.int_in(d["emg_mo"], 0, 60)
        if any(x is None for x in (i, s, b, m)):
            return u.inv(tid, "bad_input")
        sr = rhe(s * 10000, i)
        dr = rhe(b * 10000, i)
        return {
            "task_id": tid,
            "status": "valid",
            "sav_bps": sr,
            "dbt_bps": dr,
            "pln_ok": (sr > 1499) and not (dr > 3600) and (m > 5),
        }

    CHECK_FNS = {
        "onet-20620-verify-customer-credit-ratings": fn_check_crd_rat,
        "onet-20900-record-maintain-clients-vendors-travel": fn_check_trv_pkg,
        "onet-23197-complete-sales-order-tickets-submit": fn_check_ord_tkt,
        "onet-23198-report-positions-trading-results": fn_check_pos_trd,
        "onet-23204-develop-financial-plans-analysis-clients": fn_check_fin_pln,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "sec_txn": "onet-23205-review-securities-transactions-accuracy-conforman",
        "prc_mov": "onet-23208-track-analyze-factors-affect-price",
        "agr_prf": "onet-23211-evaluate-costs-revenue-agreements-continued",
        "bil_com": "onet-23213-calculate-costs-billings-commissions",
        "fin_rpt": "onet-23214-prepare-financial-reports-monitor-client",
    }

    def fn_check_sec_txn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["txn_tot"], 1, 50000)
        a = u.int_in(d["acc_ok"], 0, 50000)
        r = u.int_in(d["reg_ok"], 0, 50000)
        b = u.int_in(d["brch_c"], 0, 50000)
        if any(x is None for x in (t, a, r, b)) or a > t or r > t:
            return u.inv(tid, "bad_input")
        gap = 2 * t - (a + r)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gap,
            "conf_ok": (gap + b) == 0,
        }

    def fn_check_prc_mov(tid, d, u):
        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["old_cts"], 1, 10**8)
        w = u.int_in(d["new_cts"], 1, 10**8)
        v = u.int_in(d["vol_bps"], 0, 10000)
        a = u.int_in(d["alt_bps"], 1, 5000)
        if any(x is None for x in (o, w, v, a)):
            return u.inv(tid, "bad_input")
        bps = rhe((w - o) * 10000, o)
        mag = -bps if bps < 0 else bps
        return {
            "task_id": tid,
            "status": "valid",
            "chg_bps": bps,
            "abs_bps": mag,
            "alert": not (mag < a),
        }

    def fn_check_agr_prf(tid, d, u):
        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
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
        r = u.int_in(d["rev_cts"], 100, 10**9)
        c = u.int_in(d["cst_cts"], 0, 10**9)
        m = u.int_in(d["min_bps"], 0, 9000)
        k = u.int_in(d["rem_mo"], 1, 120)
        if any(x is None for x in (r, c, m, k)):
            return u.inv(tid, "bad_input")
        net = r - c
        pct = rhe(net * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "prf_cts": net,
            "mrg_bps": pct,
            "keep_ok": not (pct < m),
        }

    def fn_check_bil_com(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["hrs_cnt"], 1, 5000)
        r = u.int_in(d["rate_ct"], 100, 10**6)
        b = u.int_in(d["com_bps"], 0, 5000)
        e = u.int_in(d["exp_cts"], 0, 10**8)
        if any(x is None for x in (h, r, b, e)):
            return u.inv(tid, "bad_input")
        lab = h * r
        cut = rhe(lab * b, 10000)
        inv = lab + e
        return {
            "task_id": tid,
            "status": "valid",
            "fee_cts": lab,
            "com_cts": cut,
            "bil_cts": inv,
        }

    def fn_check_fin_rpt(tid, d, u):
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
        a = u.int_in(d["cur_ast"], 0, 10**10)
        l = u.int_in(d["cur_lia"], 1, 10**10)
        c = u.int_in(d["cash_ct"], 0, 10**10)
        b = u.int_in(d["burn_ct"], 1, 10**9)
        if any(x is None for x in (a, l, c, b)):
            return u.inv(tid, "bad_input")
        cr = rhe(a * 100, l)
        mo, _ = divmod(c, b)
        return {
            "task_id": tid,
            "status": "valid",
            "cur_x100": cr,
            "run_mo": mo,
            "liq_ok": (cr > 149) and (mo > 11),
        }

    CHECK_FNS = {
        "onet-23205-review-securities-transactions-accuracy-conforman": fn_check_sec_txn,
        "onet-23208-track-analyze-factors-affect-price": fn_check_prc_mov,
        "onet-23211-evaluate-costs-revenue-agreements-continued": fn_check_agr_prf,
        "onet-23213-calculate-costs-billings-commissions": fn_check_bil_com,
        "onet-23214-prepare-financial-reports-monitor-client": fn_check_fin_rpt,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "rfq_snd": "onet-23219-prepare-send-requests-price-quotations",
        "svc_cmp": "onet-23224-compute-compare-costs-services",
        "sls_agr": "onet-23227-create-forms-agreements-complete-sales",
        "cli_led": "onet-23231-identify-prospective-customers-business-directori",
        "mkt_mon": "onet-23234-monitor-market-conditions-innovations-competitors",
    }

    def fn_check_rfq_snd(tid, d, u):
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
        v = u.int_in(d["vnd_tot"], 1, 500)
        s = u.int_in(d["snt_cnt"], 0, 500)
        r = u.int_in(d["rsp_cnt"], 0, 500)
        m = u.int_in(d["min_rsp"], 1, 500)
        if any(x is None for x in (v, s, r, m)) or s > v or r > s:
            return u.inv(tid, "bad_input")
        rem = v - s
        pct = rhe(r * 10000, v)
        return {
            "task_id": tid,
            "status": "valid",
            "unsent": rem,
            "rsp_bps": pct,
            "rfq_ok": not (rem >= 1) and not (r < m),
        }

    def fn_check_svc_cmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["bid_a"], 100, 10**9)
        b = u.int_in(d["bid_b"], 100, 10**9)
        c = u.int_in(d["bid_c"], 100, 10**9)
        k = u.int_in(d["bgt_cts"], 100, 10**9)
        if any(x is None for x in (a, b, c, k)):
            return u.inv(tid, "bad_input")
        srt = sorted((a, b, c))
        return {
            "task_id": tid,
            "status": "valid",
            "low_cts": srt[0],
            "sav_cts": srt[2] - srt[0],
            "bgt_ok": not (srt[0] > k),
        }

    def fn_check_sls_agr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["cls_tot"], 1, 200)
        o = u.int_in(d["cls_ok"], 0, 200)
        s = u.int_in(d["sig_cnt"], 0, 20)
        r = u.int_in(d["sig_req"], 1, 20)
        if any(x is None for x in (t, o, s, r)) or o > t or s > r:
            return u.inv(tid, "bad_input")
        g1 = t - o
        g2 = r - s
        return {
            "task_id": tid,
            "status": "valid",
            "cls_gap": g1,
            "sig_gap": g2,
            "agr_ok": (g1 + g2) == 0,
        }

    def fn_check_cli_led(tid, d, u):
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
        a = u.int_in(d["dir_cnt"], 0, 50000)
        r = u.int_in(d["ref_cnt"], 0, 50000)
        q = u.int_in(d["qul_cnt"], 0, 100000)
        p = u.int_in(d["dup_cnt"], 0, 100000)
        if any(x is None for x in (a, r, q, p)):
            return u.inv(tid, "bad_input")
        raw = a + r
        if raw < 1 or p >= raw or q > (raw - p):
            return u.inv(tid, "bad_input")
        net = raw - p
        rate = rhe(q * 10000, net)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_cnt": net,
            "qul_bps": rate,
            "pipe_ok": rate > 2499,
        }

    def fn_check_mkt_mon(tid, d, u):
        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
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
        o = u.int_in(d["our_cts"], 100, 10**8)
        c = u.int_in(d["cmp_cts"], 100, 10**8)
        f = u.int_in(d["fea_our"], 0, 500)
        m = u.int_in(d["fea_cmp"], 0, 500)
        if any(x is None for x in (o, c, f, m)):
            return u.inv(tid, "bad_input")
        prem = rhe((o - c) * 10000, c)
        edge = f - m
        return {
            "task_id": tid,
            "status": "valid",
            "prc_bps": prem,
            "fea_net": edge,
            "adv_ok": not (prem > 500) and not (edge < 0),
        }

    CHECK_FNS = {
        "onet-23219-prepare-send-requests-price-quotations": fn_check_rfq_snd,
        "onet-23224-compute-compare-costs-services": fn_check_svc_cmp,
        "onet-23227-create-forms-agreements-complete-sales": fn_check_sls_agr,
        "onet-23231-identify-prospective-customers-business-directori": fn_check_cli_led,
        "onet-23234-monitor-market-conditions-innovations-competitors": fn_check_mkt_mon,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "prc_bil": "onet-2405-establish-identify-prices-goods-services",
        "pay_rec": "onet-2411-calculate-total-payments-received-during",
        "txn_tot": "onet-2412-compute-record-totals-transactions",
        "nm_rpt": "onet-2421-compile-maintain-monetary-reports-records",
        "gst_chg": "onet-2423-post-charges-against-guests-patients",
    }

    def fn_check_prc_bil(tid, d, u):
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
        q = u.int_in(d["qty_cnt"], 1, 10000)
        p = u.int_in(d["prc_cts"], 1, 10**6)
        b = u.int_in(d["tax_bps"], 0, 2500)
        t = u.int_in(d["tip_cts"], 0, 10**7)
        if any(x is None for x in (q, p, b, t)):
            return u.inv(tid, "bad_input")
        base = q * p
        tx = rhe(base * b, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "sub_cts": base,
            "tax_cts": tx,
            "bil_cts": sum((base, tx, t)),
        }

    def fn_check_pay_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["csh_cts"], 0, 10**9)
        b = u.int_in(d["crd_cts"], 0, 10**9)
        c = u.int_in(d["chk_cts"], 0, 10**9)
        s = u.int_in(d["sls_cts"], 0, 3 * 10**9)
        if any(x is None for x in (a, b, c, s)):
            return u.inv(tid, "bad_input")
        tot = sum((a, b, c))
        diff = tot - s
        return {
            "task_id": tid,
            "status": "valid",
            "pay_cts": tot,
            "var_cts": diff,
            "rec_ok": abs(diff) < 1,
        }

    def fn_check_txn_tot(tid, d, u):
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
        c = u.int_in(d["pos_cnt"], 1, 50000)
        p = u.int_in(d["pos_cts"], 0, 10**9)
        f = u.int_in(d["ref_cts"], 0, 10**9)
        r = u.int_in(d["net_rpt"], -10**9, 10**9)
        if any(x is None for x in (c, p, f, r)):
            return u.inv(tid, "bad_input")
        bal = p - f
        mu = rhe(p, c)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cts": bal,
            "avg_cts": mu,
            "tie_ok": (bal - r) == 0,
        }

    def fn_check_nm_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["log_tot"], 1, 50000)
        v = u.int_in(d["ver_ok"], 0, 50000)
        l = u.int_in(d["lag_day"], 0, 365)
        c = u.int_in(d["cap_day"], 1, 365)
        if any(x is None for x in (t, v, l, c)) or v > t:
            return u.inv(tid, "bad_input")
        rem = t - v
        return {
            "task_id": tid,
            "status": "valid",
            "unver": rem,
            "rpt_ok": not (rem >= 1) and not (l > c),
        }

    def fn_check_gst_chg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rm_cts"], 0, 10**8)
        s = u.int_in(d["svc_cts"], 0, 10**8)
        p = u.int_in(d["dep_cts"], 0, 10**8)
        b = u.int_in(d["bal_rpt"], -10**8, 2 * 10**8)
        if any(x is None for x in (r, s, p, b)):
            return u.inv(tid, "bad_input")
        grs = r + s
        net = grs - p
        return {
            "task_id": tid,
            "status": "valid",
            "chg_cts": grs,
            "due_cts": net,
            "tie_ok": abs(net - b) < 1,
        }

    CHECK_FNS = {
        "onet-2405-establish-identify-prices-goods-services": fn_check_prc_bil,
        "onet-2411-calculate-total-payments-received-during": fn_check_pay_rec,
        "onet-2412-compute-record-totals-transactions": fn_check_txn_tot,
        "onet-2421-compile-maintain-monetary-reports-records": fn_check_nm_rpt,
        "onet-2423-post-charges-against-guests-patients": fn_check_gst_chg,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Verify customer credit ratings": "onet-20620-verify-customer-credit-ratings",
  "Record and maintain information on clients, vendors, and travel packages": "onet-20900-record-maintain-clients-vendors-travel",
  "Complete sales order tickets and submit for processing of client-requested transactions": "onet-23197-complete-sales-order-tickets-submit",
  "Report all positions or trading results": "onet-23198-report-positions-trading-results",
  "Develop financial plans, based on analysis of clients' financial status": "onet-23204-develop-financial-plans-analysis-clients",
  "Review all securities transactions to ensure accuracy of information and conformance": "onet-23205-review-securities-transactions-accuracy-conforman",
  "Track and analyze factors that affect price movement": "onet-23208-track-analyze-factors-affect-price",
  "Evaluate costs and revenue of agreements to determine continued profitability": "onet-23211-evaluate-costs-revenue-agreements-continued",
  "Calculate costs for billings or commissions": "onet-23213-calculate-costs-billings-commissions",
  "Prepare financial reports to monitor client or corporate finances": "onet-23214-prepare-financial-reports-monitor-client",
  "Prepare and send requests for price quotations to all companies in a particular market": "onet-23219-prepare-send-requests-price-quotations",
  "Compute and compare costs of services": "onet-23224-compute-compare-costs-services",
  "Create forms or agreements to complete sales": "onet-23227-create-forms-agreements-complete-sales",
  "Identify prospective customers using business directories, leads from clients": "onet-23231-identify-prospective-customers-business-directori",
  "Monitor market conditions, innovations, and competitors' services, prices, and sales": "onet-23234-monitor-market-conditions-innovations-competitors",
  "Establish or identify prices of goods, services, or admission, and tabulate bills": "onet-2405-establish-identify-prices-goods-services",
  "Calculate total payments received during a time period, and reconcile this with total sales": "onet-2411-calculate-total-payments-received-during",
  "Compute and record totals of transactions": "onet-2412-compute-record-totals-transactions",
  "Compile and maintain non-monetary reports and records": "onet-2421-compile-maintain-monetary-reports-records",
  "Post charges against guests' or patients' accounts": "onet-2423-post-charges-against-guests-patients"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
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
