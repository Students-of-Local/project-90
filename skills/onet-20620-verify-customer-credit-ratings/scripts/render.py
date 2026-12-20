#!/usr/bin/env python3
"""Deterministic renderer for onet-20620-verify-customer-credit-ratings."""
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

    def fn_render_crd_rat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sv = u.int_in(d["scr_val"], 300, 850)
        db = u.int_in(d["dti_bps"], 0, 10000)
        dc = u.int_in(d["dlq_cnt"], 0, 50)
        lc = u.int_in(d["lim_cts"], 100, 10**8)
        if None in (sv, db, dc, lc):
            return u.inv(tid, "bad_input")
        ok = sv >= 680 and db <= 4000 and dc == 0
        appr = lc if ok else u.div_he(lc, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "appr_cts": appr,
            "crd_ok": ok,
        }

    def fn_render_trv_pkg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pkg_tot"], 1, 5000)
        co = u.int_in(d["cnf_ok"], 0, 5000)
        vo = u.int_in(d["vnd_ok"], 0, 5000)
        po = u.int_in(d["pay_ok"], 0, 5000)
        if None in (pt, co, vo, po) or co > pt or vo > pt or po > pt:
            return u.inv(tid, "bad_input")
        gs = (pt - co) + (pt - vo) + (pt - po)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gs,
            "pkg_pass": gs == 0,
        }

    def fn_render_ord_tkt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["shr_cnt"], 1, 100000)
        lc = u.int_in(d["lim_cts"], 1, 10**6)
        bc = u.int_in(d["buy_cts"], 0, 10**11)
        so = u.int_in(d["sig_ok"], 0, 1)
        if None in (sc, lc, bc, so):
            return u.inv(tid, "bad_input")
        notl = sc * lc
        return {
            "task_id": tid,
            "status": "valid",
            "notl_cts": notl,
            "rem_cts": bc - notl,
            "tkt_ok": notl <= bc and so == 1,
        }

    def fn_render_pos_trd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["beg_cts"], 100, 10**10)
        en = u.int_in(d["end_cts"], 0, 10**10)
        fc = u.int_in(d["fee_cts"], 0, 10**7)
        pr = u.int_in(d["pnl_rpt"], -10**10, 10**10)
        if None in (bg, en, fc, pr):
            return u.inv(tid, "bad_input")
        net = en - bg - fc
        rbps = u.div_he(net * 10000, bg)
        return {
            "task_id": tid,
            "status": "valid",
            "net_pnl": net,
            "ret_bps": rbps,
            "tie_ok": net == pr,
        }

    def fn_render_fin_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["inc_cts"], 100, 10**9)
        sc = u.int_in(d["sav_cts"], 0, 10**9)
        dc = u.int_in(d["dbt_cts"], 0, 10**9)
        em = u.int_in(d["emg_mo"], 0, 60)
        if None in (ic, sc, dc, em):
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sc * 10000, ic)
        dbps = u.div_he(dc * 10000, ic)
        return {
            "task_id": tid,
            "status": "valid",
            "sav_bps": sbps,
            "dbt_bps": dbps,
            "pln_ok": sbps >= 1500 and dbps <= 3600 and em >= 6,
        }

    RENDER_FNS = {
        "onet-20620-verify-customer-credit-ratings": fn_render_crd_rat,
        "onet-20900-record-maintain-clients-vendors-travel": fn_render_trv_pkg,
        "onet-23197-complete-sales-order-tickets-submit": fn_render_ord_tkt,
        "onet-23198-report-positions-trading-results": fn_render_pos_trd,
        "onet-23204-develop-financial-plans-analysis-clients": fn_render_fin_pln,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "sec_txn": "onet-23205-review-securities-transactions-accuracy-conforman",
        "prc_mov": "onet-23208-track-analyze-factors-affect-price",
        "agr_prf": "onet-23211-evaluate-costs-revenue-agreements-continued",
        "bil_com": "onet-23213-calculate-costs-billings-commissions",
        "fin_rpt": "onet-23214-prepare-financial-reports-monitor-client",
    }

    def fn_render_sec_txn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["txn_tot"], 1, 50000)
        ao = u.int_in(d["acc_ok"], 0, 50000)
        ro = u.int_in(d["reg_ok"], 0, 50000)
        bc = u.int_in(d["brch_c"], 0, 50000)
        if None in (tt, ao, ro, bc) or ao > tt or ro > tt:
            return u.inv(tid, "bad_input")
        gs = (tt - ao) + (tt - ro)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gs,
            "conf_ok": gs == 0 and bc == 0,
        }

    def fn_render_prc_mov(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["old_cts"], 1, 10**8)
        nw = u.int_in(d["new_cts"], 1, 10**8)
        vb = u.int_in(d["vol_bps"], 0, 10000)
        ab = u.int_in(d["alt_bps"], 1, 5000)
        if None in (oc, nw, vb, ab):
            return u.inv(tid, "bad_input")
        chg = u.div_he((nw - oc) * 10000, oc)
        return {
            "task_id": tid,
            "status": "valid",
            "chg_bps": chg,
            "abs_bps": abs(chg),
            "alert": abs(chg) >= ab,
        }

    def fn_render_agr_prf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rev_cts"], 100, 10**9)
        cc = u.int_in(d["cst_cts"], 0, 10**9)
        mb = u.int_in(d["min_bps"], 0, 9000)
        rm = u.int_in(d["rem_mo"], 1, 120)
        if None in (rc, cc, mb, rm):
            return u.inv(tid, "bad_input")
        prof = rc - cc
        gbps = u.div_he(prof * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "prf_cts": prof,
            "mrg_bps": gbps,
            "keep_ok": gbps >= mb,
        }

    def fn_render_bil_com(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hc = u.int_in(d["hrs_cnt"], 1, 5000)
        rc = u.int_in(d["rate_ct"], 100, 10**6)
        cb = u.int_in(d["com_bps"], 0, 5000)
        ec = u.int_in(d["exp_cts"], 0, 10**8)
        if None in (hc, rc, cb, ec):
            return u.inv(tid, "bad_input")
        fee = hc * rc
        com = u.div_he(fee * cb, 10000)
        tot = fee + ec
        return {
            "task_id": tid,
            "status": "valid",
            "fee_cts": fee,
            "com_cts": com,
            "bil_cts": tot,
        }

    def fn_render_fin_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ca = u.int_in(d["cur_ast"], 0, 10**10)
        cl = u.int_in(d["cur_lia"], 1, 10**10)
        ch = u.int_in(d["cash_ct"], 0, 10**10)
        br = u.int_in(d["burn_ct"], 1, 10**9)
        if None in (ca, cl, ch, br):
            return u.inv(tid, "bad_input")
        rat = u.div_he(ca * 100, cl)
        run = ch // br
        return {
            "task_id": tid,
            "status": "valid",
            "cur_x100": rat,
            "run_mo": run,
            "liq_ok": rat >= 150 and run >= 12,
        }

    RENDER_FNS = {
        "onet-23205-review-securities-transactions-accuracy-conforman": fn_render_sec_txn,
        "onet-23208-track-analyze-factors-affect-price": fn_render_prc_mov,
        "onet-23211-evaluate-costs-revenue-agreements-continued": fn_render_agr_prf,
        "onet-23213-calculate-costs-billings-commissions": fn_render_bil_com,
        "onet-23214-prepare-financial-reports-monitor-client": fn_render_fin_rpt,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "rfq_snd": "onet-23219-prepare-send-requests-price-quotations",
        "svc_cmp": "onet-23224-compute-compare-costs-services",
        "sls_agr": "onet-23227-create-forms-agreements-complete-sales",
        "cli_led": "onet-23231-identify-prospective-customers-business-directori",
        "mkt_mon": "onet-23234-monitor-market-conditions-innovations-competitors",
    }

    def fn_render_rfq_snd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vt = u.int_in(d["vnd_tot"], 1, 500)
        sc = u.int_in(d["snt_cnt"], 0, 500)
        rc = u.int_in(d["rsp_cnt"], 0, 500)
        mr = u.int_in(d["min_rsp"], 1, 500)
        if None in (vt, sc, rc, mr) or sc > vt or rc > sc:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rc * 10000, vt)
        return {
            "task_id": tid,
            "status": "valid",
            "unsent": vt - sc,
            "rsp_bps": rbps,
            "rfq_ok": sc == vt and rc >= mr,
        }

    def fn_render_svc_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ba = u.int_in(d["bid_a"], 100, 10**9)
        bb = u.int_in(d["bid_b"], 100, 10**9)
        bc = u.int_in(d["bid_c"], 100, 10**9)
        bg = u.int_in(d["bgt_cts"], 100, 10**9)
        if None in (ba, bb, bc, bg):
            return u.inv(tid, "bad_input")
        low = min(ba, bb, bc)
        hi = max(ba, bb, bc)
        return {
            "task_id": tid,
            "status": "valid",
            "low_cts": low,
            "sav_cts": hi - low,
            "bgt_ok": low <= bg,
        }

    def fn_render_sls_agr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cls_tot"], 1, 200)
        co = u.int_in(d["cls_ok"], 0, 200)
        sc = u.int_in(d["sig_cnt"], 0, 20)
        sr = u.int_in(d["sig_req"], 1, 20)
        if None in (ct, co, sc, sr) or co > ct or sc > sr:
            return u.inv(tid, "bad_input")
        cg = ct - co
        sg = sr - sc
        return {
            "task_id": tid,
            "status": "valid",
            "cls_gap": cg,
            "sig_gap": sg,
            "agr_ok": cg == 0 and sg == 0,
        }

    def fn_render_cli_led(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["dir_cnt"], 0, 50000)
        rc = u.int_in(d["ref_cnt"], 0, 50000)
        qc = u.int_in(d["qul_cnt"], 0, 100000)
        dp = u.int_in(d["dup_cnt"], 0, 100000)
        if None in (dc, rc, qc, dp):
            return u.inv(tid, "bad_input")
        tot = dc + rc
        if tot == 0 or dp >= tot or qc > tot - dp:
            return u.inv(tid, "bad_input")
        uniq = tot - dp
        qbps = u.div_he(qc * 10000, uniq)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_cnt": uniq,
            "qul_bps": qbps,
            "pipe_ok": qbps >= 2500,
        }

    def fn_render_mkt_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["our_cts"], 100, 10**8)
        cc = u.int_in(d["cmp_cts"], 100, 10**8)
        fo = u.int_in(d["fea_our"], 0, 500)
        fc = u.int_in(d["fea_cmp"], 0, 500)
        if None in (oc, cc, fo, fc):
            return u.inv(tid, "bad_input")
        pbps = u.div_he((oc - cc) * 10000, cc)
        fgap = fo - fc
        return {
            "task_id": tid,
            "status": "valid",
            "prc_bps": pbps,
            "fea_net": fgap,
            "adv_ok": pbps <= 500 and fgap >= 0,
        }

    RENDER_FNS = {
        "onet-23219-prepare-send-requests-price-quotations": fn_render_rfq_snd,
        "onet-23224-compute-compare-costs-services": fn_render_svc_cmp,
        "onet-23227-create-forms-agreements-complete-sales": fn_render_sls_agr,
        "onet-23231-identify-prospective-customers-business-directori": fn_render_cli_led,
        "onet-23234-monitor-market-conditions-innovations-competitors": fn_render_mkt_mon,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "prc_bil": "onet-2405-establish-identify-prices-goods-services",
        "pay_rec": "onet-2411-calculate-total-payments-received-during",
        "txn_tot": "onet-2412-compute-record-totals-transactions",
        "nm_rpt": "onet-2421-compile-maintain-monetary-reports-records",
        "gst_chg": "onet-2423-post-charges-against-guests-patients",
    }

    def fn_render_prc_bil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qc = u.int_in(d["qty_cnt"], 1, 10000)
        pc = u.int_in(d["prc_cts"], 1, 10**6)
        tb = u.int_in(d["tax_bps"], 0, 2500)
        tp = u.int_in(d["tip_cts"], 0, 10**7)
        if None in (qc, pc, tb, tp):
            return u.inv(tid, "bad_input")
        sub = qc * pc
        tax = u.div_he(sub * tb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "sub_cts": sub,
            "tax_cts": tax,
            "bil_cts": sub + tax + tp,
        }

    def fn_render_pay_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["csh_cts"], 0, 10**9)
        cr = u.int_in(d["crd_cts"], 0, 10**9)
        ck = u.int_in(d["chk_cts"], 0, 10**9)
        sl = u.int_in(d["sls_cts"], 0, 3 * 10**9)
        if None in (cs, cr, ck, sl):
            return u.inv(tid, "bad_input")
        pay = cs + cr + ck
        var = pay - sl
        return {
            "task_id": tid,
            "status": "valid",
            "pay_cts": pay,
            "var_cts": var,
            "rec_ok": var == 0,
        }

    def fn_render_txn_tot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pos_cnt"], 1, 50000)
        ps = u.int_in(d["pos_cts"], 0, 10**9)
        rf = u.int_in(d["ref_cts"], 0, 10**9)
        nr = u.int_in(d["net_rpt"], -10**9, 10**9)
        if None in (pc, ps, rf, nr):
            return u.inv(tid, "bad_input")
        net = ps - rf
        avg = u.div_he(ps, pc)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cts": net,
            "avg_cts": avg,
            "tie_ok": net == nr,
        }

    def fn_render_nm_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["log_tot"], 1, 50000)
        vo = u.int_in(d["ver_ok"], 0, 50000)
        ld = u.int_in(d["lag_day"], 0, 365)
        cd = u.int_in(d["cap_day"], 1, 365)
        if None in (lt, vo, ld, cd) or vo > lt:
            return u.inv(tid, "bad_input")
        gap = lt - vo
        return {
            "task_id": tid,
            "status": "valid",
            "unver": gap,
            "rpt_ok": gap == 0 and ld <= cd,
        }

    def fn_render_gst_chg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["rm_cts"], 0, 10**8)
        sv = u.int_in(d["svc_cts"], 0, 10**8)
        dp = u.int_in(d["dep_cts"], 0, 10**8)
        br = u.int_in(d["bal_rpt"], -10**8, 2 * 10**8)
        if None in (rm, sv, dp, br):
            return u.inv(tid, "bad_input")
        chg = rm + sv
        due = chg - dp
        return {
            "task_id": tid,
            "status": "valid",
            "chg_cts": chg,
            "due_cts": due,
            "tie_ok": due == br,
        }

    RENDER_FNS = {
        "onet-2405-establish-identify-prices-goods-services": fn_render_prc_bil,
        "onet-2411-calculate-total-payments-received-during": fn_render_pay_rec,
        "onet-2412-compute-record-totals-transactions": fn_render_txn_tot,
        "onet-2421-compile-maintain-monetary-reports-records": fn_render_nm_rpt,
        "onet-2423-post-charges-against-guests-patients": fn_render_gst_chg,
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
