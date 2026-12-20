#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21332-conduct-site-audits-adherence-safety."""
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
  "onet-21332-conduct-site-audits-adherence-safety": "onet-21332-conduct-site-audits-adherence-safety",
  "onet-21360-maintain-metrics-reports-process-documentation": "onet-21360-maintain-metrics-reports-process-documentation",
  "onet-21361-examine-invoices-shipping-manifests-conformity": "onet-21361-examine-invoices-shipping-manifests-conformity",
  "onet-21363-evaluate-contractors-business-partners-operationa": "onet-21363-evaluate-contractors-business-partners-operationa",
  "onet-21369-review-invoices-orders-consumption-reports": "onet-21369-review-invoices-orders-consumption-reports",
  "onet-21370-collect-record-growth-production-environmental": "onet-21370-collect-record-growth-production-environmental",
  "onet-3327-develop-implement-quality-control-programs": "onet-3327-develop-implement-quality-control-programs",
  "onet-38-prepare-maintain-production-reports-personnel": "onet-38-prepare-maintain-production-reports-personnel",
  "onet-4-price-schedules-discount-rates": "onet-4-price-schedules-discount-rates",
  "onet-40-develop-implement-production-tracking-quality": "onet-40-develop-implement-production-tracking-quality",
  "onet-44-maintain-current-knowledge-quality-control": "onet-44-maintain-current-knowledge-quality-control",
  "onet-49-develop-maintain-computerized-record-management": "onet-49-develop-maintain-computerized-record-management",
  "onet-5-review-operational-records-reports-project": "onet-5-review-operational-records-reports-project",
  "onet-5097-examine-tickets-passes-verify-authenticity": "onet-5097-examine-tickets-passes-verify-authenticity",
  "onet-5099-maintain-order-adherence-safety-rules": "onet-5099-maintain-order-adherence-safety-rules",
  "onet-5117-record-details-attendance-sales-receipts": "onet-5117-record-details-attendance-sales-receipts",
  "onet-5133-schedule-use-recreation-facilities-golf": "onet-5133-schedule-use-recreation-facilities-golf",
  "onet-5194-prepare-maintain-attendance-activity-planning": "onet-5194-prepare-maintain-attendance-activity-planning",
  "onet-52-establish-schedules-assignments-staff-according": "onet-52-establish-schedules-assignments-staff-according",
  "onet-5201-review-interpret-government-codes-develop": "onet-5201-review-interpret-government-codes-develop"
}
REQ_FIELDS = {
  "onet-21332-conduct-site-audits-adherence-safety": [
    "chk_tot",
    "chk_ok",
    "haz_cnt",
    "env_viol"
  ],
  "onet-21360-maintain-metrics-reports-process-documentation": [
    "doc_req",
    "doc_cur",
    "log_ok",
    "trn_gap"
  ],
  "onet-21361-examine-invoices-shipping-manifests-conformity": [
    "shp_tot",
    "trf_ok",
    "man_ok",
    "val_err"
  ],
  "onet-21363-evaluate-contractors-business-partners-operationa": [
    "ops_scr",
    "saf_scr",
    "env_scr",
    "min_scr"
  ],
  "onet-21369-review-invoices-orders-consumption-reports": [
    "inv_cts",
    "wo_cts",
    "use_qty",
    "max_qty"
  ],
  "onet-21370-collect-record-growth-production-environmental": [
    "grw_mm",
    "min_mm",
    "yld_kg",
    "ph_x10"
  ],
  "onet-3327-develop-implement-quality-control-programs": [
    "insp_tot",
    "pass_cnt",
    "crit_def",
    "min_bps"
  ],
  "onet-38-prepare-maintain-production-reports-personnel": [
    "rpt_req",
    "rpt_done",
    "stf_tot",
    "rec_ok"
  ],
  "onet-4-price-schedules-discount-rates": [
    "base_cts",
    "qty_cnt",
    "disc_bps",
    "min_cts"
  ],
  "onet-40-develop-implement-production-tracking-quality": [
    "run_tot",
    "trk_ok",
    "def_cnt",
    "cap_def"
  ],
  "onet-44-maintain-current-knowledge-quality-control": [
    "ce_hrs",
    "req_hrs",
    "std_tot",
    "std_rev"
  ],
  "onet-49-develop-maintain-computerized-record-management": [
    "rec_tot",
    "bak_ok",
    "up_bps",
    "err_cnt"
  ],
  "onet-5-review-operational-records-reports-project": [
    "rev_cts",
    "cost_cts",
    "min_bps",
    "grow_bps"
  ],
  "onet-5097-examine-tickets-passes-verify-authenticity": [
    "tkt_tot",
    "val_cnt",
    "exp_cnt",
    "dup_cnt"
  ],
  "onet-5099-maintain-order-adherence-safety-rules": [
    "pat_cnt",
    "viol_cnt",
    "res_cnt",
    "inc_sev"
  ],
  "onet-5117-record-details-attendance-sales-receipts": [
    "att_cnt",
    "sls_cts",
    "rcp_cts",
    "rpr_cnt"
  ],
  "onet-5133-schedule-use-recreation-facilities-golf": [
    "tee_tot",
    "tee_bk",
    "ovb_cnt",
    "min_bps"
  ],
  "onet-5194-prepare-maintain-attendance-activity-planning": [
    "evt_tot",
    "att_log",
    "act_ok",
    "acct_ok"
  ],
  "onet-52-establish-schedules-assignments-staff-according": [
    "stf_av",
    "stf_req",
    "eq_av",
    "eq_req"
  ],
  "onet-5201-review-interpret-government-codes-develop": [
    "cod_tot",
    "proc_ok",
    "insp_ok",
    "viol_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21332-conduct-site-audits-adherence-safety": [
    "chk_ok",
    "chk_tot",
    "env_viol",
    "haz_cnt"
  ],
  "onet-21360-maintain-metrics-reports-process-documentation": [
    "doc_cur",
    "doc_req",
    "log_ok",
    "trn_gap"
  ],
  "onet-21361-examine-invoices-shipping-manifests-conformity": [
    "man_ok",
    "shp_tot",
    "trf_ok",
    "val_err"
  ],
  "onet-21363-evaluate-contractors-business-partners-operationa": [
    "env_scr",
    "min_scr",
    "ops_scr",
    "saf_scr"
  ],
  "onet-21369-review-invoices-orders-consumption-reports": [
    "inv_cts",
    "max_qty",
    "use_qty",
    "wo_cts"
  ],
  "onet-21370-collect-record-growth-production-environmental": [
    "grw_mm",
    "min_mm",
    "ph_x10",
    "yld_kg"
  ],
  "onet-3327-develop-implement-quality-control-programs": [
    "crit_def",
    "insp_tot",
    "min_bps",
    "pass_cnt"
  ],
  "onet-38-prepare-maintain-production-reports-personnel": [
    "rec_ok",
    "rpt_done",
    "rpt_req",
    "stf_tot"
  ],
  "onet-4-price-schedules-discount-rates": [
    "base_cts",
    "disc_bps",
    "min_cts",
    "qty_cnt"
  ],
  "onet-40-develop-implement-production-tracking-quality": [
    "cap_def",
    "def_cnt",
    "run_tot",
    "trk_ok"
  ],
  "onet-44-maintain-current-knowledge-quality-control": [
    "ce_hrs",
    "req_hrs",
    "std_rev",
    "std_tot"
  ],
  "onet-49-develop-maintain-computerized-record-management": [
    "bak_ok",
    "err_cnt",
    "rec_tot",
    "up_bps"
  ],
  "onet-5-review-operational-records-reports-project": [
    "cost_cts",
    "grow_bps",
    "min_bps",
    "rev_cts"
  ],
  "onet-5097-examine-tickets-passes-verify-authenticity": [
    "dup_cnt",
    "exp_cnt",
    "tkt_tot",
    "val_cnt"
  ],
  "onet-5099-maintain-order-adherence-safety-rules": [
    "inc_sev",
    "pat_cnt",
    "res_cnt",
    "viol_cnt"
  ],
  "onet-5117-record-details-attendance-sales-receipts": [
    "att_cnt",
    "rcp_cts",
    "rpr_cnt",
    "sls_cts"
  ],
  "onet-5133-schedule-use-recreation-facilities-golf": [
    "min_bps",
    "ovb_cnt",
    "tee_bk",
    "tee_tot"
  ],
  "onet-5194-prepare-maintain-attendance-activity-planning": [
    "acct_ok",
    "act_ok",
    "att_log",
    "evt_tot"
  ],
  "onet-52-establish-schedules-assignments-staff-according": [
    "eq_av",
    "eq_req",
    "stf_av",
    "stf_req"
  ],
  "onet-5201-review-interpret-government-codes-develop": [
    "cod_tot",
    "insp_ok",
    "proc_ok",
    "viol_cnt"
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

    def fn_check_sit_aud(tid, d, u):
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
        t = u.int_in(d["chk_tot"], 1, 1000)
        o = u.int_in(d["chk_ok"], 0, 1000)
        h = u.int_in(d["haz_cnt"], 0, 1000)
        v = u.int_in(d["env_viol"], 0, 1000)
        if any(x is None for x in (t, o, h, v)) or o > t:
            return u.inv(tid, "bad_input")
        gap = t - o
        rate = rhe(o * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_gap": gap,
            "chk_bps": rate,
            "site_ok": (gap + h + v) == 0,
        }

    def fn_check_met_doc(tid, d, u):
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
        r = u.int_in(d["doc_req"], 1, 2000)
        c = u.int_in(d["doc_cur"], 0, 2000)
        l = u.int_in(d["log_ok"], 0, 100)
        g = u.int_in(d["trn_gap"], 0, 2000)
        if any(x is None for x in (r, c, l, g)) or c > r:
            return u.inv(tid, "bad_input")
        old = r - c
        pct = rhe(c * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_doc": old,
            "cur_bps": pct,
            "doc_pass": (old + g) == 0 and (l > 0),
        }

    def fn_check_trf_man(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["shp_tot"], 1, 10000)
        t = u.int_in(d["trf_ok"], 0, 10000)
        m = u.int_in(d["man_ok"], 0, 10000)
        v = u.int_in(d["val_err"], 0, 10000)
        if any(x is None for x in (s, t, m, v)) or t > s or m > s:
            return u.inv(tid, "bad_input")
        g1 = s - t
        g2 = s - m
        return {
            "task_id": tid,
            "status": "valid",
            "bad_trf": g1,
            "bad_man": g2,
            "cust_ok": (g1 + g2 + v) == 0,
        }

    def fn_check_ctr_evl(tid, d, u):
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
        a = u.int_in(d["ops_scr"], 0, 100)
        b = u.int_in(d["saf_scr"], 0, 100)
        c = u.int_in(d["env_scr"], 0, 100)
        m = u.int_in(d["min_scr"], 50, 100)
        if any(x is None for x in (a, b, c, m)):
            return u.inv(tid, "bad_input")
        mn = a if a <= b else b
        if c < mn:
            mn = c
        mean = rhe(a + b + c, 3)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_scr": mean,
            "low_scr": mn,
            "ctr_pass": not (mn < m),
        }

    def fn_check_cns_inv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inv_cts"], 1, 10**10)
        w = u.int_in(d["wo_cts"], 1, 10**10)
        q = u.int_in(d["use_qty"], 0, 10**7)
        m = u.int_in(d["max_qty"], 1, 10**7)
        if any(x is None for x in (i, w, q, m)):
            return u.inv(tid, "bad_input")
        d1 = i - w if i > w else 0
        d2 = q - m if q > m else 0
        return {
            "task_id": tid,
            "status": "valid",
            "over_cts": d1,
            "over_qty": d2,
            "rev_pass": (d1 + d2) == 0,
        }

    CHECK_FNS = {
        "onet-21332-conduct-site-audits-adherence-safety": fn_check_sit_aud,
        "onet-21360-maintain-metrics-reports-process-documentation": fn_check_met_doc,
        "onet-21361-examine-invoices-shipping-manifests-conformity": fn_check_trf_man,
        "onet-21363-evaluate-contractors-business-partners-operationa": fn_check_ctr_evl,
        "onet-21369-review-invoices-orders-consumption-reports": fn_check_cns_inv,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_env_grw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["grw_mm"], 0, 10000)
        m = u.int_in(d["min_mm"], 1, 10000)
        y = u.int_in(d["yld_kg"], 0, 10**6)
        p = u.int_in(d["ph_x10"], 10, 140)
        if any(x is None for x in (g, m, y, p)):
            return u.inv(tid, "bad_input")
        gap = m - g if m > g else 0
        ok_p = (p > 59) and (p < 76)
        return {
            "task_id": tid,
            "status": "valid",
            "grw_gap": gap,
            "ph_ok": ok_p,
            "crop_ok": (gap == 0) and ok_p,
        }

    def fn_check_qc_prog(tid, d, u):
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
        t = u.int_in(d["insp_tot"], 1, 50000)
        p = u.int_in(d["pass_cnt"], 0, 50000)
        c = u.int_in(d["crit_def"], 0, 50000)
        m = u.int_in(d["min_bps"], 5000, 10000)
        if any(x is None for x in (t, p, c, m)) or p > t:
            return u.inv(tid, "bad_input")
        bad = t - p
        rate = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_cnt": bad,
            "pass_bps": rate,
            "qc_pass": (not (rate < m)) and (c == 0),
        }

    def fn_check_prd_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r1 = u.int_in(d["rpt_req"], 1, 2000)
        r2 = u.int_in(d["rpt_done"], 0, 2000)
        s1 = u.int_in(d["stf_tot"], 1, 5000)
        s2 = u.int_in(d["rec_ok"], 0, 5000)
        if any(x is None for x in (r1, r2, s1, s2)) or r2 > r1 or s2 > s1:
            return u.inv(tid, "bad_input")
        g1 = r1 - r2
        g2 = s1 - s2
        return {
            "task_id": tid,
            "status": "valid",
            "rpt_gap": g1,
            "rec_gap": g2,
            "adm_pass": (g1 + g2) == 0,
        }

    def fn_check_prc_dsc(tid, d, u):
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
        b = u.int_in(d["base_cts"], 1, 10**8)
        q = u.int_in(d["qty_cnt"], 1, 100000)
        r = u.int_in(d["disc_bps"], 0, 8000)
        m = u.int_in(d["min_cts"], 1, 10**8)
        if any(x is None for x in (b, q, r, m)):
            return u.inv(tid, "bad_input")
        up = rhe(b * (10000 - r), 10000)
        ext = q * up
        return {
            "task_id": tid,
            "status": "valid",
            "unit_cts": up,
            "tot_cts": ext,
            "floor_ok": not (up < m),
        }

    def fn_check_prd_trk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["run_tot"], 1, 50000)
        t = u.int_in(d["trk_ok"], 0, 50000)
        f = u.int_in(d["def_cnt"], 0, 50000)
        c = u.int_in(d["cap_def"], 0, 50000)
        if any(x is None for x in (r, t, f, c)) or t > r:
            return u.inv(tid, "bad_input")
        g1 = r - t
        g2 = f - c if f > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "untrk": g1,
            "over_def": g2,
            "trk_pass": (g1 + g2) == 0,
        }

    CHECK_FNS = {
        "onet-21370-collect-record-growth-production-environmental": fn_check_env_grw,
        "onet-3327-develop-implement-quality-control-programs": fn_check_qc_prog,
        "onet-38-prepare-maintain-production-reports-personnel": fn_check_prd_rec,
        "onet-4-price-schedules-discount-rates": fn_check_prc_dsc,
        "onet-40-develop-implement-production-tracking-quality": fn_check_prd_trk,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_qc_knw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["ce_hrs"], 0, 500)
        r = u.int_in(d["req_hrs"], 1, 500)
        t = u.int_in(d["std_tot"], 1, 200)
        v = u.int_in(d["std_rev"], 0, 200)
        if any(x is None for x in (c, r, t, v)) or v > t:
            return u.inv(tid, "bad_input")
        g1 = r - c if r > c else 0
        g2 = t - v
        return {
            "task_id": tid,
            "status": "valid",
            "hrs_gap": g1,
            "std_gap": g2,
            "curr_ok": (g1 + g2) == 0,
        }

    def fn_check_rec_sys(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rec_tot"], 1, 10**6)
        b = u.int_in(d["bak_ok"], 0, 100)
        p = u.int_in(d["up_bps"], 8000, 10000)
        e = u.int_in(d["err_cnt"], 0, 5000)
        if any(x is None for x in (r, b, p, e)):
            return u.inv(tid, "bad_input")
        ok_u = p > 9949
        return {
            "task_id": tid,
            "status": "valid",
            "up_ok": ok_u,
            "sys_pass": ok_u and (b > 0) and (e == 0),
        }

    def fn_check_sls_prf(tid, d, u):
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
        r = u.int_in(d["rev_cts"], 1, 10**11)
        c = u.int_in(d["cost_cts"], 0, 10**11)
        m = u.int_in(d["min_bps"], 0, 9000)
        g = u.int_in(d["grow_bps"], 0, 10000)
        if any(x is None for x in (r, c, m, g)):
            return u.inv(tid, "bad_input")
        net = r - c
        mb = rhe(net * 10000, r)
        nxt = r + rhe(r * g, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "prof_cts": net,
            "mgn_bps": mb,
            "proj_rev": nxt,
            "mgn_ok": not (mb < m),
        }

    def fn_check_tkt_vfy(tid, d, u):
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
        t = u.int_in(d["tkt_tot"], 1, 50000)
        v = u.int_in(d["val_cnt"], 0, 50000)
        e = u.int_in(d["exp_cnt"], 0, 50000)
        p = u.int_in(d["dup_cnt"], 0, 50000)
        if any(x is None for x in (t, v, e, p)) or (v + e + p) > t:
            return u.inv(tid, "bad_input")
        bad = t - (v + e + p)
        pct = rhe(v * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "fake_cnt": bad,
            "val_bps": pct,
            "gate_ok": (bad + e + p) == 0,
        }

    def fn_check_saf_ord(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pat_cnt"], 1, 5000)
        v = u.int_in(d["viol_cnt"], 0, 5000)
        r = u.int_in(d["res_cnt"], 0, 5000)
        s = u.int_in(d["inc_sev"], 0, 500)
        if any(x is None for x in (p, v, r, s)) or r > v:
            return u.inv(tid, "bad_input")
        rem = v - r
        return {
            "task_id": tid,
            "status": "valid",
            "open_viol": rem,
            "ord_pass": (rem + s) == 0,
        }

    CHECK_FNS = {
        "onet-44-maintain-current-knowledge-quality-control": fn_check_qc_knw,
        "onet-49-develop-maintain-computerized-record-management": fn_check_rec_sys,
        "onet-5-review-operational-records-reports-project": fn_check_sls_prf,
        "onet-5097-examine-tickets-passes-verify-authenticity": fn_check_tkt_vfy,
        "onet-5099-maintain-order-adherence-safety-rules": fn_check_saf_ord,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_att_rec(tid, d, u):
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
        a = u.int_in(d["att_cnt"], 1, 100000)
        s = u.int_in(d["sls_cts"], 0, 10**10)
        r = u.int_in(d["rcp_cts"], 0, 10**10)
        p = u.int_in(d["rpr_cnt"], 0, 5000)
        if any(x is None for x in (a, s, r, p)):
            return u.inv(tid, "bad_input")
        df = s - r if s >= r else r - s
        mean = rhe(s, a)
        return {
            "task_id": tid,
            "status": "valid",
            "var_cts": df,
            "per_att": mean,
            "tied_ok": not (df >= 1),
        }

    def fn_check_rec_fac(tid, d, u):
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
        t = u.int_in(d["tee_tot"], 1, 5000)
        b = u.int_in(d["tee_bk"], 0, 5000)
        o = u.int_in(d["ovb_cnt"], 0, 500)
        m = u.int_in(d["min_bps"], 1000, 10000)
        if any(x is None for x in (t, b, o, m)) or b > t:
            return u.inv(tid, "bad_input")
        free = t - b
        pct = rhe(b * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "open_tee": free,
            "book_bps": pct,
            "fac_ok": (not (pct < m)) and (o == 0),
        }

    def fn_check_act_pln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["evt_tot"], 1, 2000)
        a = u.int_in(d["att_log"], 0, 2000)
        b = u.int_in(d["act_ok"], 0, 2000)
        c = u.int_in(d["acct_ok"], 0, 2000)
        if any(x is None for x in (e, a, b, c)) or a > e or b > e or c > e:
            return u.inv(tid, "bad_input")
        tot = 3 * e - (a + b + c)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "pln_pass": not (tot >= 1),
        }

    def fn_check_stf_asg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s1 = u.int_in(d["stf_av"], 0, 5000)
        s2 = u.int_in(d["stf_req"], 1, 5000)
        e1 = u.int_in(d["eq_av"], 0, 5000)
        e2 = u.int_in(d["eq_req"], 1, 5000)
        if any(x is None for x in (s1, s2, e1, e2)):
            return u.inv(tid, "bad_input")
        g1 = s2 - s1 if s2 > s1 else 0
        g2 = e2 - e1 if e2 > e1 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "stf_gap": g1,
            "eq_gap": g2,
            "ready": (g1 + g2) == 0,
        }

    def fn_check_gov_cod(tid, d, u):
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
        t = u.int_in(d["cod_tot"], 1, 500)
        p = u.int_in(d["proc_ok"], 0, 500)
        i = u.int_in(d["insp_ok"], 0, 100)
        v = u.int_in(d["viol_cnt"], 0, 500)
        if any(x is None for x in (t, p, i, v)) or p > t:
            return u.inv(tid, "bad_input")
        gap = t - p
        rate = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "proc_gap": gap,
            "proc_bps": rate,
            "code_ok": (gap + v) == 0 and (i > 0),
        }

    CHECK_FNS = {
        "onet-5117-record-details-attendance-sales-receipts": fn_check_att_rec,
        "onet-5133-schedule-use-recreation-facilities-golf": fn_check_rec_fac,
        "onet-5194-prepare-maintain-attendance-activity-planning": fn_check_act_pln,
        "onet-52-establish-schedules-assignments-staff-according": fn_check_stf_asg,
        "onet-5201-review-interpret-government-codes-develop": fn_check_gov_cod,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Conduct site audits to ensure adherence to safety and environmental regulations": "onet-21332-conduct-site-audits-adherence-safety",
  "Maintain metrics, reports, process documentation, customer service logs, or training or safety records": "onet-21360-maintain-metrics-reports-process-documentation",
  "Examine invoices and shipping manifests for conformity to tariff and customs regulations": "onet-21361-examine-invoices-shipping-manifests-conformity",
  "Evaluate contractors or business partners for operational efficiency or safety or environmental performance records": "onet-21363-evaluate-contractors-business-partners-operationa",
  "Review invoices, work orders, consumption reports": "onet-21369-review-invoices-orders-consumption-reports",
  "Collect and record growth, production, and environmental data": "onet-21370-collect-record-growth-production-environmental",
  "Develop or implement quality control programs": "onet-3327-develop-implement-quality-control-programs",
  "Prepare and maintain production reports or personnel records": "onet-38-prepare-maintain-production-reports-personnel",
  "Determine price schedules and discount rates": "onet-4-price-schedules-discount-rates",
  "Develop or implement production tracking or quality control systems, analyzing production, quality control": "onet-40-develop-implement-production-tracking-quality",
  "Maintain current knowledge of the quality control field": "onet-44-maintain-current-knowledge-quality-control",
  "Develop and maintain computerized record management systems to store and process data": "onet-49-develop-maintain-computerized-record-management",
  "Review operational records and reports to project sales and determine profitability": "onet-5-review-operational-records-reports-project",
  "Examine tickets or passes to verify authenticity, using criteria such as color or date issued": "onet-5097-examine-tickets-passes-verify-authenticity",
  "Maintain order and ensure adherence to safety rules": "onet-5099-maintain-order-adherence-safety-rules",
  "Record details of attendance, sales, receipts, reservations, or repair activities": "onet-5117-record-details-attendance-sales-receipts",
  "Schedule the use of recreation facilities": "onet-5133-schedule-use-recreation-facilities-golf",
  "Prepare and maintain attendance, activity, planning, accounting": "onet-5194-prepare-maintain-attendance-activity-planning",
  "Establish work schedules and assignments for staff, according to workload, space, and equipment availability": "onet-52-establish-schedules-assignments-staff-according",
  "Review and interpret government codes and develop procedures to meet codes and to ensure facility safety": "onet-5201-review-interpret-government-codes-develop"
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
