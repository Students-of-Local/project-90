#!/usr/bin/env python3
"""Deterministic renderer for onet-2723-schedule-dispatch-crews-equipment-service."""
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

    def fn_render_cds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jb = u.int_in(d["jobs"], 1, 50000)
        aj = u.int_in(d["assign_j"], 0, 50000)
        cr = u.int_in(d["crews"], 1, 5000)
        mj = u.int_in(d["max_j"], 1, 100)
        if None in (jb, aj, cr, mj) or aj > jb:
            return u.inv(tid, "bad_input")
        cap = cr * mj
        abps = u.div_he(aj * 10000, jb)
        return {
            "task_id": tid,
            "status": "valid",
            "assign_bps": abps,
            "crew_cap": cap,
            "disp_ok": aj == jb and aj <= cap,
        }

    def fn_render_rsc2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["runs"], 1, 10000)
        os_c = u.int_in(d["on_sched"], 0, 10000)
        ht = u.int_in(d["hrs_tot"], 1, 100000)
        ch = u.int_in(d["cap_hrs"], 1, 100000)
        if None in (rn, os_c, ht, ch) or os_c > rn:
            return u.inv(tid, "bad_input")
        obps = u.div_he(os_c * 10000, rn)
        ov = max(0, ht - ch)
        return {
            "task_id": tid,
            "status": "valid",
            "sched_bps": obps,
            "hrs_over": ov,
            "day_ok": os_c == rn and ov == 0,
        }

    def fn_render_utl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 50000)
        au = u.int_in(d["act_u"], 0, 50000)
        iu = u.int_in(d["idle_u"], 0, 50000)
        mb = u.int_in(d["min_bps"], 1, 10000)
        if None in (un, au, iu, mb) or au + iu > un:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(au * 10000, un)
        maint = un - au - iu
        return {
            "task_id": tid,
            "status": "valid",
            "util_bps": ubps,
            "maint_u": maint,
            "util_met": ubps >= mb,
        }

    def fn_render_crc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs"], 1, 100000)
        lr = u.int_in(d["logged_r"], 0, 100000)
        bc = u.int_in(d["billed_c"], 0, 10**10)
        ec = u.int_in(d["exp_c"], 0, 10**10)
        if None in (rq, lr, bc, ec) or lr > rq:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lr * 10000, rq)
        net = bc - ec
        return {
            "task_id": tid,
            "status": "valid",
            "log_bps": lbps,
            "net_cts": net,
            "acct_ok": lr == rq and net >= 0,
        }

    def fn_render_res(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sites"], 1, 5000)
        ts = u.int_in(d["trucks_s"], 1, 50)
        cs = u.int_in(d["crew_s"], 1, 100)
        ac = u.int_in(d["avail_c"], 0, 500000)
        if None in (st, ts, cs, ac):
            return u.inv(tid, "bad_input")
        need_t = st * ts
        need_c = st * cs
        short_c = max(0, need_c - ac)
        return {
            "task_id": tid,
            "status": "valid",
            "req_trucks": need_t,
            "req_crew": need_c,
            "short_crew": short_c,
            "staffed": short_c == 0,
        }

    RENDER_FNS = {
        "onet-2723-schedule-dispatch-crews-equipment-service": fn_render_cds,
        "onet-2727-prepare-daily-run-schedules": fn_render_rsc2,
        "onet-2730-monitor-personnel-equipment-locations-utilization": fn_render_utl,
        "onet-2731-record-maintain-files-records-customer": fn_render_crc,
        "onet-2732-types-amounts-equipment-vehicles-personnel": fn_render_res,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_str(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ck = u.int_in(d["cur_k"], 0, 10**8)
        pk = u.int_in(d["prev_k"], 1, 10**8)
        tb = u.int_in(d["tgt_bps"], 0, 50000)
        su = u.int_in(d["skus_up"], 0, 100000)
        if None in (ck, pk, tb, su):
            return u.inv(tid, "bad_input")
        diff = ck - pk
        gbps = u.div_he(diff * 10000, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "sales_delta_k": diff,
            "growth_bps": gbps,
            "beat_tgt": gbps >= tb,
        }

    def fn_render_prc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["due_cts"], 1, 10**10)
        pc = u.int_in(d["paid_cts"], 0, 10**10)
        rc = u.int_in(d["rcpt_cnt"], 0, 100000)
        ic = u.int_in(d["inv_cnt"], 1, 100000)
        if None in (dc, pc, rc, ic) or rc > ic:
            return u.inv(tid, "bad_input")
        bal = max(0, dc - pc)
        rbps = u.div_he(rc * 10000, ic)
        return {
            "task_id": tid,
            "status": "valid",
            "bal_due_cts": bal,
            "rcpt_bps": rbps,
            "settled": bal == 0 and rc == ic,
        }

    def fn_render_lrt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs"], 1, 100000)
        rd = u.int_in(d["routed_d"], 0, 100000)
        sm = u.int_in(d["sla_min"], 1, 1440)
        mm = u.int_in(d["max_min"], 1, 1440)
        if None in (dc, rd, sm, mm) or rd > dc:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rd * 10000, dc)
        ov = max(0, mm - sm)
        return {
            "task_id": tid,
            "status": "valid",
            "routed_bps": rbps,
            "sla_over_m": ov,
            "routing_ok": rd == dc and ov == 0,
        }

    def fn_render_cli2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items"], 1, 50000)
        is_c = u.int_in(d["in_stock"], 0, 50000)
        mq = u.int_in(d["min_qty"], 1, 50000)
        op = u.int_in(d["open_po"], 0, 5000)
        if None in (it, is_c, mq, op) or is_c > it:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(is_c * 10000, it)
        low = it - is_c
        return {
            "task_id": tid,
            "status": "valid",
            "stock_bps": sbps,
            "low_items": low,
            "supplies_ok": low == 0 or op >= low,
        }

    def fn_render_div(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shares"], 1, 10**8)
        dc = u.int_in(d["div_cts"], 1, 100000)
        vr = u.int_in(d["verified"], 0, 100000)
        hl = u.int_in(d["holders"], 1, 100000)
        if None in (sh, dc, vr, hl) or vr > hl:
            return u.inv(tid, "bad_input")
        payout = sh * dc
        vbps = u.div_he(vr * 10000, hl)
        return {
            "task_id": tid,
            "status": "valid",
            "payout_cts": payout,
            "ver_bps": vbps,
            "ready_pay": vr == hl,
        }

    RENDER_FNS = {
        "onet-66-monitor-analyze-sales-records-trends": fn_render_str,
        "onet-745-receive-payment-record-receipts-services": fn_render_prc,
        "onet-778-receive-route-messages-documents-laboratory": fn_render_lrt,
        "onet-784-perform-various-clerical-administrative-functions": fn_render_cli2,
        "onet-8153-verify-ownership-transaction-dividend-distribution": fn_render_div,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_fil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["recs"], 1, 200000)
        up = u.int_in(d["updated"], 0, 200000)
        mo = u.int_in(d["mail_ok"], 0, 200000)
        ec = u.int_in(d["err_cnt"], 0, 200000)
        if None in (rc, up, mo, ec) or up > rc or mo > rc:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(up * 10000, rc)
        mbps = u.div_he(mo * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "upd_bps": ubps,
            "mail_bps": mbps,
            "sys_clean": up == rc and mo == rc and ec == 0,
        }

    def fn_render_otx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 50000)
        so = u.int_in(d["sent_o"], 0, 50000)
        ao = u.int_in(d["ack_o"], 0, 50000)
        cc = u.int_in(d["clar_cnt"], 0, 50000)
        if None in (od, so, ao, cc) or so > od or ao > so:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ao * 10000, od)
        pend = od - ao
        return {
            "task_id": tid,
            "status": "valid",
            "ack_bps": abps,
            "pending_ack": pend,
            "all_acked": pend == 0,
        }

    def fn_render_lvr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items"], 1, 50000)
        mi = u.int_in(d["match_it"], 0, 50000)
        wa = u.int_in(d["wt_act"], 1, 10**6)
        wo = u.int_in(d["wt_ord"], 1, 10**6)
        if None in (it, mi, wa, wo) or mi > it:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mi * 10000, it)
        wdiff = abs(wa - wo)
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "wt_diff": wdiff,
            "spec_match": mi == it and wdiff <= 50,
        }

    def fn_render_emr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wk = u.int_in(d["workers"], 1, 10000)
        ht = u.int_in(d["hrs_tot"], 1, 100000)
        wc = u.int_in(d["wage_cts"], 1, 100000)
        rc = u.int_in(d["rcpt_cts"], 0, 10**10)
        if None in (wk, ht, wc, rc):
            return u.inv(tid, "bad_input")
        payroll = ht * wc
        avg_h = u.div_he(ht * 10, wk)
        return {
            "task_id": tid,
            "status": "valid",
            "payroll_cts": payroll,
            "avg_hrs_x10": avg_h,
            "net_rcpt_cts": rc - payroll,
        }

    def fn_render_smod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["ships"], 1, 50000)
        bk = u.int_in(d["booked_s"], 0, 50000)
        ar = u.int_in(d["air_s"], 0, 50000)
        se = u.int_in(d["sea_s"], 0, 50000)
        if None in (sh, bk, ar, se) or bk > sh or ar + se > bk:
            return u.inv(tid, "bad_input")
        ground = bk - ar - se
        bbps = u.div_he(bk * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "book_bps": bbps,
            "ground_s": ground,
            "all_booked": bk == sh,
        }

    RENDER_FNS = {
        "onet-832-maintain-update-filing-inventory-mailing": fn_render_fil,
        "onet-8564-transmit-explain-orders": fn_render_otx,
        "onet-8565-check-specifications-loaded-unloaded-against": fn_render_lvr,
        "onet-8570-prepare-maintain-records-reports-employee": fn_render_emr,
        "onet-8577-schedule-times-shipment-modes-transportation": fn_render_smod,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_pes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        up = u.int_in(d["units_p"], 1, 50000)
        hu = u.int_in(d["hrs_u"], 1, 500)
        cn = u.int_in(d["crew_n"], 1, 500)
        mc = u.int_in(d["mat_cts"], 1, 10**6)
        if None in (up, hu, cn, mc):
            return u.inv(tid, "bad_input")
        tot_h = up * hu
        days = (tot_h + cn * 8 - 1) // (cn * 8)
        return {
            "task_id": tid,
            "status": "valid",
            "total_hrs": tot_h,
            "crew_days": days,
            "mat_total_cts": up * mc,
        }

    def fn_render_obl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 50000)
        ro = u.int_in(d["rev_ok"], 0, 50000)
        bo = u.int_in(d["bp_ok"], 0, 50000)
        cf = u.int_in(d["conflict"], 0, 50000)
        if None in (od, ro, bo, cf) or ro > od or bo > od:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, od)
        bbps = u.div_he(bo * 10000, od)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rbps,
            "bp_bps": bbps,
            "sched_clear": ro == od and bo == od and cf == 0,
        }

    def fn_render_evr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["claims"], 1, 50000)
        vc = u.int_in(d["ver_c"], 0, 50000)
        sk = u.int_in(d["spent_k"], 0, 10**7)
        bk = u.int_in(d["bud_k"], 1, 10**7)
        if None in (cl, vc, sk, bk) or vc > cl:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vc * 10000, cl)
        ov = max(0, sk - bk)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "over_bud_k": ov,
            "exp_clean": vc == cl and ov == 0,
        }

    def fn_render_trf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["loads"], 1, 50000)
        to = u.int_in(d["tariff_ok"], 0, 50000)
        so = u.int_in(d["safe_ok"], 0, 50000)
        fc = u.int_in(d["fine_cts"], 0, 10**9)
        if None in (ld, to, so, fc) or to > ld or so > ld:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(to * 10000, ld)
        sbps = u.div_he(so * 10000, ld)
        return {
            "task_id": tid,
            "status": "valid",
            "tariff_bps": tbps,
            "safe_bps": sbps,
            "reg_pass": to == ld and so == ld and fc == 0,
        }

    def fn_render_opr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rp = u.int_in(d["reports"], 1, 5000)
        st = u.int_in(d["sub_on_t"], 0, 5000)
        ac = u.int_in(d["acc_cnt"], 0, 5000)
        ro = u.int_in(d["rev_ok"], 0, 5000)
        if None in (rp, st, ac, ro) or st > rp or ro > rp:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(st * 10000, rp)
        rbps = u.div_he(ro * 10000, rp)
        return {
            "task_id": tid,
            "status": "valid",
            "on_time_bps": sbps,
            "rev_bps": rbps,
            "ops_clean": st == rp and ro == rp and ac == 0,
        }

    RENDER_FNS = {
        "onet-8579-estimate-material-time-staffing-requirements": fn_render_pes,
        "onet-8589-review-orders-production-schedules-blueprints": fn_render_obl,
        "onet-8592-maintain-verify-records-time-expenditures": fn_render_evr,
        "onet-8593-interpret-transportation-tariff-regulations-shippi": fn_render_trf,
        "onet-8595-prepare-compile-submit-reports-operations": fn_render_opr,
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
