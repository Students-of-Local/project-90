#!/usr/bin/env python3
"""Clean-room independent verifier for onet-2723-schedule-dispatch-crews-equipment-service."""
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
  "onet-2723-schedule-dispatch-crews-equipment-service": "onet-2723-schedule-dispatch-crews-equipment-service",
  "onet-2727-prepare-daily-run-schedules": "onet-2727-prepare-daily-run-schedules",
  "onet-2730-monitor-personnel-equipment-locations-utilization": "onet-2730-monitor-personnel-equipment-locations-utilization",
  "onet-2731-record-maintain-files-records-customer": "onet-2731-record-maintain-files-records-customer",
  "onet-2732-types-amounts-equipment-vehicles-personnel": "onet-2732-types-amounts-equipment-vehicles-personnel",
  "onet-66-monitor-analyze-sales-records-trends": "onet-66-monitor-analyze-sales-records-trends",
  "onet-745-receive-payment-record-receipts-services": "onet-745-receive-payment-record-receipts-services",
  "onet-778-receive-route-messages-documents-laboratory": "onet-778-receive-route-messages-documents-laboratory",
  "onet-784-perform-various-clerical-administrative-functions": "onet-784-perform-various-clerical-administrative-functions",
  "onet-8153-verify-ownership-transaction-dividend-distribution": "onet-8153-verify-ownership-transaction-dividend-distribution",
  "onet-832-maintain-update-filing-inventory-mailing": "onet-832-maintain-update-filing-inventory-mailing",
  "onet-8564-transmit-explain-orders": "onet-8564-transmit-explain-orders",
  "onet-8565-check-specifications-loaded-unloaded-against": "onet-8565-check-specifications-loaded-unloaded-against",
  "onet-8570-prepare-maintain-records-reports-employee": "onet-8570-prepare-maintain-records-reports-employee",
  "onet-8577-schedule-times-shipment-modes-transportation": "onet-8577-schedule-times-shipment-modes-transportation",
  "onet-8579-estimate-material-time-staffing-requirements": "onet-8579-estimate-material-time-staffing-requirements",
  "onet-8589-review-orders-production-schedules-blueprints": "onet-8589-review-orders-production-schedules-blueprints",
  "onet-8592-maintain-verify-records-time-expenditures": "onet-8592-maintain-verify-records-time-expenditures",
  "onet-8593-interpret-transportation-tariff-regulations-shippi": "onet-8593-interpret-transportation-tariff-regulations-shippi",
  "onet-8595-prepare-compile-submit-reports-operations": "onet-8595-prepare-compile-submit-reports-operations"
}
REQ_FIELDS = {
  "onet-2723-schedule-dispatch-crews-equipment-service": [
    "jobs",
    "assign_j",
    "crews",
    "max_j"
  ],
  "onet-2727-prepare-daily-run-schedules": [
    "runs",
    "on_sched",
    "hrs_tot",
    "cap_hrs"
  ],
  "onet-2730-monitor-personnel-equipment-locations-utilization": [
    "units",
    "act_u",
    "idle_u",
    "min_bps"
  ],
  "onet-2731-record-maintain-files-records-customer": [
    "reqs",
    "logged_r",
    "billed_c",
    "exp_c"
  ],
  "onet-2732-types-amounts-equipment-vehicles-personnel": [
    "sites",
    "trucks_s",
    "crew_s",
    "avail_c"
  ],
  "onet-66-monitor-analyze-sales-records-trends": [
    "cur_k",
    "prev_k",
    "tgt_bps",
    "skus_up"
  ],
  "onet-745-receive-payment-record-receipts-services": [
    "due_cts",
    "paid_cts",
    "rcpt_cnt",
    "inv_cnt"
  ],
  "onet-778-receive-route-messages-documents-laboratory": [
    "docs",
    "routed_d",
    "sla_min",
    "max_min"
  ],
  "onet-784-perform-various-clerical-administrative-functions": [
    "items",
    "in_stock",
    "min_qty",
    "open_po"
  ],
  "onet-8153-verify-ownership-transaction-dividend-distribution": [
    "shares",
    "div_cts",
    "verified",
    "holders"
  ],
  "onet-832-maintain-update-filing-inventory-mailing": [
    "recs",
    "updated",
    "mail_ok",
    "err_cnt"
  ],
  "onet-8564-transmit-explain-orders": [
    "orders",
    "sent_o",
    "ack_o",
    "clar_cnt"
  ],
  "onet-8565-check-specifications-loaded-unloaded-against": [
    "items",
    "match_it",
    "wt_act",
    "wt_ord"
  ],
  "onet-8570-prepare-maintain-records-reports-employee": [
    "workers",
    "hrs_tot",
    "wage_cts",
    "rcpt_cts"
  ],
  "onet-8577-schedule-times-shipment-modes-transportation": [
    "ships",
    "booked_s",
    "air_s",
    "sea_s"
  ],
  "onet-8579-estimate-material-time-staffing-requirements": [
    "units_p",
    "hrs_u",
    "crew_n",
    "mat_cts"
  ],
  "onet-8589-review-orders-production-schedules-blueprints": [
    "orders",
    "rev_ok",
    "bp_ok",
    "conflict"
  ],
  "onet-8592-maintain-verify-records-time-expenditures": [
    "claims",
    "ver_c",
    "spent_k",
    "bud_k"
  ],
  "onet-8593-interpret-transportation-tariff-regulations-shippi": [
    "loads",
    "tariff_ok",
    "safe_ok",
    "fine_cts"
  ],
  "onet-8595-prepare-compile-submit-reports-operations": [
    "reports",
    "sub_on_t",
    "acc_cnt",
    "rev_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-2723-schedule-dispatch-crews-equipment-service": [
    "assign_j",
    "crews",
    "jobs",
    "max_j"
  ],
  "onet-2727-prepare-daily-run-schedules": [
    "cap_hrs",
    "hrs_tot",
    "on_sched",
    "runs"
  ],
  "onet-2730-monitor-personnel-equipment-locations-utilization": [
    "act_u",
    "idle_u",
    "min_bps",
    "units"
  ],
  "onet-2731-record-maintain-files-records-customer": [
    "billed_c",
    "exp_c",
    "logged_r",
    "reqs"
  ],
  "onet-2732-types-amounts-equipment-vehicles-personnel": [
    "avail_c",
    "crew_s",
    "sites",
    "trucks_s"
  ],
  "onet-66-monitor-analyze-sales-records-trends": [
    "cur_k",
    "prev_k",
    "skus_up",
    "tgt_bps"
  ],
  "onet-745-receive-payment-record-receipts-services": [
    "due_cts",
    "inv_cnt",
    "paid_cts",
    "rcpt_cnt"
  ],
  "onet-778-receive-route-messages-documents-laboratory": [
    "docs",
    "max_min",
    "routed_d",
    "sla_min"
  ],
  "onet-784-perform-various-clerical-administrative-functions": [
    "in_stock",
    "items",
    "min_qty",
    "open_po"
  ],
  "onet-8153-verify-ownership-transaction-dividend-distribution": [
    "div_cts",
    "holders",
    "shares",
    "verified"
  ],
  "onet-832-maintain-update-filing-inventory-mailing": [
    "err_cnt",
    "mail_ok",
    "recs",
    "updated"
  ],
  "onet-8564-transmit-explain-orders": [
    "ack_o",
    "clar_cnt",
    "orders",
    "sent_o"
  ],
  "onet-8565-check-specifications-loaded-unloaded-against": [
    "items",
    "match_it",
    "wt_act",
    "wt_ord"
  ],
  "onet-8570-prepare-maintain-records-reports-employee": [
    "hrs_tot",
    "rcpt_cts",
    "wage_cts",
    "workers"
  ],
  "onet-8577-schedule-times-shipment-modes-transportation": [
    "air_s",
    "booked_s",
    "sea_s",
    "ships"
  ],
  "onet-8579-estimate-material-time-staffing-requirements": [
    "crew_n",
    "hrs_u",
    "mat_cts",
    "units_p"
  ],
  "onet-8589-review-orders-production-schedules-blueprints": [
    "bp_ok",
    "conflict",
    "orders",
    "rev_ok"
  ],
  "onet-8592-maintain-verify-records-time-expenditures": [
    "bud_k",
    "claims",
    "spent_k",
    "ver_c"
  ],
  "onet-8593-interpret-transportation-tariff-regulations-shippi": [
    "fine_cts",
    "loads",
    "safe_ok",
    "tariff_ok"
  ],
  "onet-8595-prepare-compile-submit-reports-operations": [
    "acc_cnt",
    "reports",
    "rev_ok",
    "sub_on_t"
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

    def fn_check_cds(tid, d, u):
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
        j = u.int_in(d["jobs"], 1, 50000)
        a = u.int_in(d["assign_j"], 0, 50000)
        c = u.int_in(d["crews"], 1, 5000)
        m = u.int_in(d["max_j"], 1, 100)
        if any(v is None for v in (j, a, c, m)) or a > j:
            return u.inv(tid, "bad_input")
        lim = m * c
        rate = rhe(a * 10000, j)
        res = {"task_id": tid, "status": "valid"}
        res["assign_bps"] = rate
        res["crew_cap"] = lim
        res["disp_ok"] = (a == j) and (a <= lim)
        return res

    def fn_check_rsc2(tid, d, u):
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
        r = u.int_in(d["runs"], 1, 10000)
        o = u.int_in(d["on_sched"], 0, 10000)
        h = u.int_in(d["hrs_tot"], 1, 100000)
        c = u.int_in(d["cap_hrs"], 1, 100000)
        if any(v is None for v in (r, o, h, c)) or o > r:
            return u.inv(tid, "bad_input")
        rate = rhe(o * 10000, r)
        ex = h - c if h > c else 0
        out = {"task_id": tid, "status": "valid"}
        out["sched_bps"] = rate
        out["hrs_over"] = ex
        out["day_ok"] = (o == r) and (h <= c)
        return out

    def fn_check_utl(tid, d, u):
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
        n = u.int_in(d["units"], 1, 50000)
        a = u.int_in(d["act_u"], 0, 50000)
        i = u.int_in(d["idle_u"], 0, 50000)
        m = u.int_in(d["min_bps"], 1, 10000)
        if any(v is None for v in (n, a, i, m)) or a + i > n:
            return u.inv(tid, "bad_input")
        rate = rhe(a * 10000, n)
        rem = n - (a + i)
        res = {"task_id": tid, "status": "valid"}
        res["util_bps"] = rate
        res["maint_u"] = rem
        res["util_met"] = rate >= m
        return res

    def fn_check_crc(tid, d, u):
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
        r = u.int_in(d["reqs"], 1, 100000)
        l = u.int_in(d["logged_r"], 0, 100000)
        b = u.int_in(d["billed_c"], 0, 10**10)
        e = u.int_in(d["exp_c"], 0, 10**10)
        if any(v is None for v in (r, l, b, e)) or l > r:
            return u.inv(tid, "bad_input")
        rate = rhe(l * 10000, r)
        diff = b - e
        out = {"task_id": tid, "status": "valid"}
        out["log_bps"] = rate
        out["net_cts"] = diff
        out["acct_ok"] = (l == r) and (b >= e)
        return out

    def fn_check_res(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sites"], 1, 5000)
        t = u.int_in(d["trucks_s"], 1, 50)
        c = u.int_in(d["crew_s"], 1, 100)
        a = u.int_in(d["avail_c"], 0, 500000)
        if any(v is None for v in (s, t, c, a)):
            return u.inv(tid, "bad_input")
        tr = t * s
        cr = c * s
        gap = cr - a if cr > a else 0
        res = {"task_id": tid, "status": "valid"}
        res["req_trucks"] = tr
        res["req_crew"] = cr
        res["short_crew"] = gap
        res["staffed"] = a >= cr
        return res

    CHECK_FNS = {
        "onet-2723-schedule-dispatch-crews-equipment-service": fn_check_cds,
        "onet-2727-prepare-daily-run-schedules": fn_check_rsc2,
        "onet-2730-monitor-personnel-equipment-locations-utilization": fn_check_utl,
        "onet-2731-record-maintain-files-records-customer": fn_check_crc,
        "onet-2732-types-amounts-equipment-vehicles-personnel": fn_check_res,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_str(tid, d, u):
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
        c = u.int_in(d["cur_k"], 0, 10**8)
        p = u.int_in(d["prev_k"], 1, 10**8)
        t = u.int_in(d["tgt_bps"], 0, 50000)
        s = u.int_in(d["skus_up"], 0, 100000)
        if any(v is None for v in (c, p, t, s)):
            return u.inv(tid, "bad_input")
        chg = c - p
        rate = rhe(chg * 10000, p)
        res = {"task_id": tid, "status": "valid"}
        res["sales_delta_k"] = chg
        res["growth_bps"] = rate
        res["beat_tgt"] = rate >= t
        return res

    def fn_check_prc(tid, d, u):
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
        du = u.int_in(d["due_cts"], 1, 10**10)
        p = u.int_in(d["paid_cts"], 0, 10**10)
        r = u.int_in(d["rcpt_cnt"], 0, 100000)
        i = u.int_in(d["inv_cnt"], 1, 100000)
        if any(v is None for v in (du, p, r, i)) or r > i:
            return u.inv(tid, "bad_input")
        rem = du - p if du > p else 0
        rate = rhe(r * 10000, i)
        out = {"task_id": tid, "status": "valid"}
        out["bal_due_cts"] = rem
        out["rcpt_bps"] = rate
        out["settled"] = (p >= du) and (r == i)
        return out

    def fn_check_lrt(tid, d, u):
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
        n = u.int_in(d["docs"], 1, 100000)
        r = u.int_in(d["routed_d"], 0, 100000)
        s = u.int_in(d["sla_min"], 1, 1440)
        m = u.int_in(d["max_min"], 1, 1440)
        if any(v is None for v in (n, r, s, m)) or r > n:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, n)
        ex = m - s if m > s else 0
        res = {"task_id": tid, "status": "valid"}
        res["routed_bps"] = rate
        res["sla_over_m"] = ex
        res["routing_ok"] = (r == n) and (m <= s)
        return res

    def fn_check_cli2(tid, d, u):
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
        n = u.int_in(d["items"], 1, 50000)
        s = u.int_in(d["in_stock"], 0, 50000)
        m = u.int_in(d["min_qty"], 1, 50000)
        o = u.int_in(d["open_po"], 0, 5000)
        if any(v is None for v in (n, s, m, o)) or s > n:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, n)
        gap = n - s
        out = {"task_id": tid, "status": "valid"}
        out["stock_bps"] = rate
        out["low_items"] = gap
        out["supplies_ok"] = (gap == 0) or (o >= gap)
        return out

    def fn_check_div(tid, d, u):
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
        s = u.int_in(d["shares"], 1, 10**8)
        dc = u.int_in(d["div_cts"], 1, 100000)
        v = u.int_in(d["verified"], 0, 100000)
        h = u.int_in(d["holders"], 1, 100000)
        if any(x is None for x in (s, dc, v, h)) or v > h:
            return u.inv(tid, "bad_input")
        tot = dc * s
        rate = rhe(v * 10000, h)
        res = {"task_id": tid, "status": "valid"}
        res["payout_cts"] = tot
        res["ver_bps"] = rate
        res["ready_pay"] = v == h
        return res

    CHECK_FNS = {
        "onet-66-monitor-analyze-sales-records-trends": fn_check_str,
        "onet-745-receive-payment-record-receipts-services": fn_check_prc,
        "onet-778-receive-route-messages-documents-laboratory": fn_check_lrt,
        "onet-784-perform-various-clerical-administrative-functions": fn_check_cli2,
        "onet-8153-verify-ownership-transaction-dividend-distribution": fn_check_div,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_fil(tid, d, u):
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
        r = u.int_in(d["recs"], 1, 200000)
        p = u.int_in(d["updated"], 0, 200000)
        m = u.int_in(d["mail_ok"], 0, 200000)
        e = u.int_in(d["err_cnt"], 0, 200000)
        if any(v is None for v in (r, p, m, e)) or p > r or m > r:
            return u.inv(tid, "bad_input")
        rp = rhe(p * 10000, r)
        rm = rhe(m * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["upd_bps"] = rp
        res["mail_bps"] = rm
        res["sys_clean"] = (p == r) and (m == r) and (e == 0)
        return res

    def fn_check_otx(tid, d, u):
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
        o = u.int_in(d["orders"], 1, 50000)
        s = u.int_in(d["sent_o"], 0, 50000)
        a = u.int_in(d["ack_o"], 0, 50000)
        c = u.int_in(d["clar_cnt"], 0, 50000)
        if any(v is None for v in (o, s, a, c)) or s > o or a > s:
            return u.inv(tid, "bad_input")
        rate = rhe(a * 10000, o)
        rem = o - a
        out = {"task_id": tid, "status": "valid"}
        out["ack_bps"] = rate
        out["pending_ack"] = rem
        out["all_acked"] = rem == 0
        return out

    def fn_check_lvr(tid, d, u):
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
        n = u.int_in(d["items"], 1, 50000)
        m = u.int_in(d["match_it"], 0, 50000)
        a = u.int_in(d["wt_act"], 1, 10**6)
        o = u.int_in(d["wt_ord"], 1, 10**6)
        if any(v is None for v in (n, m, a, o)) or m > n:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, n)
        gap = a - o if a >= o else o - a
        res = {"task_id": tid, "status": "valid"}
        res["match_bps"] = rate
        res["wt_diff"] = gap
        res["spec_match"] = (m == n) and (gap <= 50)
        return res

    def fn_check_emr(tid, d, u):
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
        w = u.int_in(d["workers"], 1, 10000)
        h = u.int_in(d["hrs_tot"], 1, 100000)
        r = u.int_in(d["wage_cts"], 1, 100000)
        c = u.int_in(d["rcpt_cts"], 0, 10**10)
        if any(v is None for v in (w, h, r, c)):
            return u.inv(tid, "bad_input")
        pay = r * h
        per = rhe(h * 10, w)
        out = {"task_id": tid, "status": "valid"}
        out["payroll_cts"] = pay
        out["avg_hrs_x10"] = per
        out["net_rcpt_cts"] = c - pay
        return out

    def fn_check_smod(tid, d, u):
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
        s = u.int_in(d["ships"], 1, 50000)
        b = u.int_in(d["booked_s"], 0, 50000)
        a = u.int_in(d["air_s"], 0, 50000)
        o = u.int_in(d["sea_s"], 0, 50000)
        if any(v is None for v in (s, b, a, o)) or b > s or a + o > b:
            return u.inv(tid, "bad_input")
        grd = b - (a + o)
        rate = rhe(b * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["book_bps"] = rate
        res["ground_s"] = grd
        res["all_booked"] = b == s
        return res

    CHECK_FNS = {
        "onet-832-maintain-update-filing-inventory-mailing": fn_check_fil,
        "onet-8564-transmit-explain-orders": fn_check_otx,
        "onet-8565-check-specifications-loaded-unloaded-against": fn_check_lvr,
        "onet-8570-prepare-maintain-records-reports-employee": fn_check_emr,
        "onet-8577-schedule-times-shipment-modes-transportation": fn_check_smod,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_pes(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["units_p"], 1, 50000)
        h = u.int_in(d["hrs_u"], 1, 500)
        c = u.int_in(d["crew_n"], 1, 500)
        m = u.int_in(d["mat_cts"], 1, 10**6)
        if any(v is None for v in (n, h, c, m)):
            return u.inv(tid, "bad_input")
        hrs = h * n
        cap = 8 * c
        q, rem = divmod(hrs, cap)
        dy = q + (1 if rem else 0)
        res = {"task_id": tid, "status": "valid"}
        res["total_hrs"] = hrs
        res["crew_days"] = dy
        res["mat_total_cts"] = m * n
        return res

    def fn_check_obl(tid, d, u):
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
        o = u.int_in(d["orders"], 1, 50000)
        r = u.int_in(d["rev_ok"], 0, 50000)
        b = u.int_in(d["bp_ok"], 0, 50000)
        c = u.int_in(d["conflict"], 0, 50000)
        if any(v is None for v in (o, r, b, c)) or r > o or b > o:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, o)
        rb = rhe(b * 10000, o)
        out = {"task_id": tid, "status": "valid"}
        out["rev_bps"] = rr
        out["bp_bps"] = rb
        out["sched_clear"] = (r == o) and (b == o) and (c == 0)
        return out

    def fn_check_evr(tid, d, u):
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
        c = u.int_in(d["claims"], 1, 50000)
        v = u.int_in(d["ver_c"], 0, 50000)
        s = u.int_in(d["spent_k"], 0, 10**7)
        b = u.int_in(d["bud_k"], 1, 10**7)
        if any(x is None for x in (c, v, s, b)) or v > c:
            return u.inv(tid, "bad_input")
        rate = rhe(v * 10000, c)
        ex = s - b if s > b else 0
        res = {"task_id": tid, "status": "valid"}
        res["ver_bps"] = rate
        res["over_bud_k"] = ex
        res["exp_clean"] = (v == c) and (s <= b)
        return res

    def fn_check_trf(tid, d, u):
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
        l = u.int_in(d["loads"], 1, 50000)
        t = u.int_in(d["tariff_ok"], 0, 50000)
        s = u.int_in(d["safe_ok"], 0, 50000)
        f = u.int_in(d["fine_cts"], 0, 10**9)
        if any(v is None for v in (l, t, s, f)) or t > l or s > l:
            return u.inv(tid, "bad_input")
        rt = rhe(t * 10000, l)
        rs = rhe(s * 10000, l)
        out = {"task_id": tid, "status": "valid"}
        out["tariff_bps"] = rt
        out["safe_bps"] = rs
        out["reg_pass"] = (t == l) and (s == l) and (f == 0)
        return out

    def fn_check_opr(tid, d, u):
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
        n = u.int_in(d["reports"], 1, 5000)
        s = u.int_in(d["sub_on_t"], 0, 5000)
        a = u.int_in(d["acc_cnt"], 0, 5000)
        r = u.int_in(d["rev_ok"], 0, 5000)
        if any(v is None for v in (n, s, a, r)) or s > n or r > n:
            return u.inv(tid, "bad_input")
        rs = rhe(s * 10000, n)
        rr = rhe(r * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["on_time_bps"] = rs
        res["rev_bps"] = rr
        res["ops_clean"] = (s == n) and (r == n) and (a == 0)
        return res

    CHECK_FNS = {
        "onet-8579-estimate-material-time-staffing-requirements": fn_check_pes,
        "onet-8589-review-orders-production-schedules-blueprints": fn_check_obl,
        "onet-8592-maintain-verify-records-time-expenditures": fn_check_evr,
        "onet-8593-interpret-transportation-tariff-regulations-shippi": fn_check_trf,
        "onet-8595-prepare-compile-submit-reports-operations": fn_check_opr,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Schedule or dispatch workers, work crews, equipment, or service vehicles to appropriate locations": "onet-2723-schedule-dispatch-crews-equipment-service",
  "Prepare daily work and run schedules": "onet-2727-prepare-daily-run-schedules",
  "Monitor personnel or equipment locations and utilization to coordinate service and schedules": "onet-2730-monitor-personnel-equipment-locations-utilization",
  "Record and maintain files or records of customer requests, work or services performed, charges, expenses": "onet-2731-record-maintain-files-records-customer",
  "Determine types or amounts of equipment, vehicles, materials, or personnel required": "onet-2732-types-amounts-equipment-vehicles-personnel",
  "Monitor and analyze sales records, trends, or economic conditions to anticipate consumer buying patterns": "onet-66-monitor-analyze-sales-records-trends",
  "Receive payment and record receipts for services": "onet-745-receive-payment-record-receipts-services",
  "Receive and route messages or documents, such as laboratory results, to appropriate staff": "onet-778-receive-route-messages-documents-laboratory",
  "Perform various clerical or administrative functions, such as ordering and maintaining an inventory of supplies": "onet-784-perform-various-clerical-administrative-functions",
  "Verify ownership and transaction information and dividend distribution instructions to ensure conformance": "onet-8153-verify-ownership-transaction-dividend-distribution",
  "Maintain and update filing, inventory, mailing, and database systems, either manually or using a computer": "onet-832-maintain-update-filing-inventory-mailing",
  "Transmit and explain work orders to laborers": "onet-8564-transmit-explain-orders",
  "Check specifications of materials loaded or unloaded against information contained in work orders": "onet-8565-check-specifications-loaded-unloaded-against",
  "Prepare and maintain work records and reports of information such as employee time and wages, daily receipts": "onet-8570-prepare-maintain-records-reports-employee",
  "Schedule times of shipment and modes of transportation for materials": "onet-8577-schedule-times-shipment-modes-transportation",
  "Estimate material, time, and staffing requirements for a given project": "onet-8579-estimate-material-time-staffing-requirements",
  "Review orders, production schedules, blueprints": "onet-8589-review-orders-production-schedules-blueprints",
  "Maintain or verify records of time, materials, expenditures, or crew activities": "onet-8592-maintain-verify-records-time-expenditures",
  "Interpret transportation or tariff regulations, shipping orders, safety regulations": "onet-8593-interpret-transportation-tariff-regulations-shippi",
  "Prepare, compile, and submit reports on work activities, operations, production, or work-related accidents": "onet-8595-prepare-compile-submit-reports-operations"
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
