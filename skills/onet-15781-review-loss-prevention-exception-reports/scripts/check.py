#!/usr/bin/env python3
"""Clean-room independent verifier for onet-15781-review-loss-prevention-exception-reports."""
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
  "onet-15781-review-loss-prevention-exception-reports": "onet-15781-review-loss-prevention-exception-reports",
  "onet-15947-write-reports-summarize-testing-descriptions": "onet-15947-write-reports-summarize-testing-descriptions",
  "onet-15948-maintain-update-organization-technology-applicati": "onet-15948-maintain-update-organization-technology-applicati",
  "onet-15950-identify-individual-transaction-targets-direct": "onet-15950-identify-individual-transaction-targets-direct",
  "onet-15962-develop-disaster-recovery-plans-physical": "onet-15962-develop-disaster-recovery-plans-physical",
  "onet-15975-create-maintain-plans-documents-sustainability": "onet-15975-create-maintain-plans-documents-sustainability",
  "onet-17605-coordinate-facility-schedules-maximize-usage": "onet-17605-coordinate-facility-schedules-maximize-usage",
  "onet-17617-maintain-client-databases": "onet-17617-maintain-client-databases",
  "onet-17619-schedule-guest-appointments": "onet-17619-schedule-guest-appointments",
  "onet-18599-monitor-revenue-activity-hotel-facility": "onet-18599-monitor-revenue-activity-hotel-facility",
  "onet-18600-collect-payments-record-data-pertaining": "onet-18600-collect-payments-record-data-pertaining",
  "onet-18894-schedule-coordinate-details-grievance-hearings": "onet-18894-schedule-coordinate-details-grievance-hearings",
  "onet-18907-create-update-donor-databases": "onet-18907-create-update-donor-databases",
  "onet-18909-develop-corporate-fundraising-programs-employer": "onet-18909-develop-corporate-fundraising-programs-employer",
  "onet-18911-develop-implement-fundraising-annual-giving": "onet-18911-develop-implement-fundraising-annual-giving",
  "onet-18929-prepare-fundraising-envelopes-bid-sheets": "onet-18929-prepare-fundraising-envelopes-bid-sheets",
  "onet-21264-establish-schedules-organize-daily-administrative": "onet-21264-establish-schedules-organize-daily-administrative",
  "onet-21266-manage-paper-electronic-filing-recording": "onet-21266-manage-paper-electronic-filing-recording",
  "onet-21281-prepare-review-operational-reports-schedules": "onet-21281-prepare-review-operational-reports-schedules",
  "onet-21310-write-review-security-documents-incident": "onet-21310-write-review-security-documents-incident"
}
REQ_FIELDS = {
  "onet-15781-review-loss-prevention-exception-reports": [
    "exp_cts",
    "cnt_cts",
    "tol_cts",
    "exc_cnt"
  ],
  "onet-15947-write-reports-summarize-testing-descriptions": [
    "tst_tot",
    "tst_pass",
    "blk_cnt",
    "sec_ok"
  ],
  "onet-15948-maintain-update-organization-technology-applicati": [
    "app_tot",
    "map_ok",
    "stale_cnt",
    "rev_days"
  ],
  "onet-15950-identify-individual-transaction-targets-direct": [
    "tx_scn",
    "hi_scr",
    "rev_cnt",
    "esc_cnt"
  ],
  "onet-15962-develop-disaster-recovery-plans-physical": [
    "site_tot",
    "plan_ok",
    "rto_hrs",
    "max_rto"
  ],
  "onet-15975-create-maintain-plans-documents-sustainability": [
    "goal_tot",
    "goal_ok",
    "co2_act",
    "co2_cap"
  ],
  "onet-17605-coordinate-facility-schedules-maximize-usage": [
    "hrs_av",
    "hrs_bk",
    "conf_cnt",
    "tgt_bps"
  ],
  "onet-17617-maintain-client-databases": [
    "rec_tot",
    "ver_cnt",
    "dup_cnt",
    "bnc_cnt"
  ],
  "onet-17619-schedule-guest-appointments": [
    "req_cnt",
    "sch_cnt",
    "wait_min",
    "max_wait"
  ],
  "onet-18599-monitor-revenue-activity-hotel-facility": [
    "rm_tot",
    "rm_sold",
    "rev_cts",
    "bud_cts"
  ],
  "onet-18600-collect-payments-record-data-pertaining": [
    "coll_cts",
    "exp_cts",
    "rec_cnt",
    "unrec_c"
  ],
  "onet-18894-schedule-coordinate-details-grievance-hearings": [
    "case_tot",
    "sch_cnt",
    "not_ok",
    "sla_days"
  ],
  "onet-18907-create-update-donor-databases": [
    "dnr_tot",
    "upd_cnt",
    "dup_cnt",
    "opt_ok"
  ],
  "onet-18909-develop-corporate-fundraising-programs-employer": [
    "emp_cts",
    "mtc_bps",
    "cap_cts",
    "part_cnt"
  ],
  "onet-18911-develop-implement-fundraising-annual-giving": [
    "goal_cts",
    "rsd_cts",
    "cost_cts",
    "dnr_cnt"
  ],
  "onet-18929-prepare-fundraising-envelopes-bid-sheets": [
    "gst_cnt",
    "env_cnt",
    "bid_cnt",
    "bag_cnt"
  ],
  "onet-21264-establish-schedules-organize-daily-administrative": [
    "tsk_tot",
    "asg_cnt",
    "cov_hrs",
    "req_hrs"
  ],
  "onet-21266-manage-paper-electronic-filing-recording": [
    "doc_tot",
    "fil_ok",
    "dig_cnt",
    "mis_cnt"
  ],
  "onet-21281-prepare-review-operational-reports-schedules": [
    "rpt_req",
    "rpt_ok",
    "err_cnt",
    "late_cnt"
  ],
  "onet-21310-write-review-security-documents-incident": [
    "inc_tot",
    "doc_cnt",
    "rev_cnt",
    "sla_miss"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-15781-review-loss-prevention-exception-reports": [
    "cnt_cts",
    "exc_cnt",
    "exp_cts",
    "tol_cts"
  ],
  "onet-15947-write-reports-summarize-testing-descriptions": [
    "blk_cnt",
    "sec_ok",
    "tst_pass",
    "tst_tot"
  ],
  "onet-15948-maintain-update-organization-technology-applicati": [
    "app_tot",
    "map_ok",
    "rev_days",
    "stale_cnt"
  ],
  "onet-15950-identify-individual-transaction-targets-direct": [
    "esc_cnt",
    "hi_scr",
    "rev_cnt",
    "tx_scn"
  ],
  "onet-15962-develop-disaster-recovery-plans-physical": [
    "max_rto",
    "plan_ok",
    "rto_hrs",
    "site_tot"
  ],
  "onet-15975-create-maintain-plans-documents-sustainability": [
    "co2_act",
    "co2_cap",
    "goal_ok",
    "goal_tot"
  ],
  "onet-17605-coordinate-facility-schedules-maximize-usage": [
    "conf_cnt",
    "hrs_av",
    "hrs_bk",
    "tgt_bps"
  ],
  "onet-17617-maintain-client-databases": [
    "bnc_cnt",
    "dup_cnt",
    "rec_tot",
    "ver_cnt"
  ],
  "onet-17619-schedule-guest-appointments": [
    "max_wait",
    "req_cnt",
    "sch_cnt",
    "wait_min"
  ],
  "onet-18599-monitor-revenue-activity-hotel-facility": [
    "bud_cts",
    "rev_cts",
    "rm_sold",
    "rm_tot"
  ],
  "onet-18600-collect-payments-record-data-pertaining": [
    "coll_cts",
    "exp_cts",
    "rec_cnt",
    "unrec_c"
  ],
  "onet-18894-schedule-coordinate-details-grievance-hearings": [
    "case_tot",
    "not_ok",
    "sch_cnt",
    "sla_days"
  ],
  "onet-18907-create-update-donor-databases": [
    "dnr_tot",
    "dup_cnt",
    "opt_ok",
    "upd_cnt"
  ],
  "onet-18909-develop-corporate-fundraising-programs-employer": [
    "cap_cts",
    "emp_cts",
    "mtc_bps",
    "part_cnt"
  ],
  "onet-18911-develop-implement-fundraising-annual-giving": [
    "cost_cts",
    "dnr_cnt",
    "goal_cts",
    "rsd_cts"
  ],
  "onet-18929-prepare-fundraising-envelopes-bid-sheets": [
    "bag_cnt",
    "bid_cnt",
    "env_cnt",
    "gst_cnt"
  ],
  "onet-21264-establish-schedules-organize-daily-administrative": [
    "asg_cnt",
    "cov_hrs",
    "req_hrs",
    "tsk_tot"
  ],
  "onet-21266-manage-paper-electronic-filing-recording": [
    "dig_cnt",
    "doc_tot",
    "fil_ok",
    "mis_cnt"
  ],
  "onet-21281-prepare-review-operational-reports-schedules": [
    "err_cnt",
    "late_cnt",
    "rpt_ok",
    "rpt_req"
  ],
  "onet-21310-write-review-security-documents-incident": [
    "doc_cnt",
    "inc_tot",
    "rev_cnt",
    "sla_miss"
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

    def fn_check_lp_exc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["exp_cts"], 0, 10**10)
        c = u.int_in(d["cnt_cts"], 0, 10**10)
        t = u.int_in(d["tol_cts"], 0, 10**7)
        x = u.int_in(d["exc_cnt"], 0, 5000)
        if any(v is None for v in (e, c, t, x)):
            return u.inv(tid, "bad_input")
        df = c - e if c >= e else e - c
        ov = df > t
        return {
            "task_id": tid,
            "status": "valid",
            "var_cts": df,
            "over_tol": ov,
            "lp_pass": (not ov) and (x == 0),
        }

    def fn_check_tst_sum(tid, d, u):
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
        t = u.int_in(d["tst_tot"], 1, 50000)
        p = u.int_in(d["tst_pass"], 0, 50000)
        b = u.int_in(d["blk_cnt"], 0, 50000)
        s = u.int_in(d["sec_ok"], 0, 100)
        if any(x is None for x in (t, p, b, s)) or (p + b) > t:
            return u.inv(tid, "bad_input")
        bad = t - (p + b)
        rate = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_cnt": bad,
            "pass_bps": rate,
            "sum_pass": (bad + b) == 0 and (s > 0),
        }

    def fn_check_net_blp(tid, d, u):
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
        a = u.int_in(d["app_tot"], 1, 5000)
        m = u.int_in(d["map_ok"], 0, 5000)
        s = u.int_in(d["stale_cnt"], 0, 5000)
        r = u.int_in(d["rev_days"], 0, 3650)
        if any(x is None for x in (a, m, s, r)) or m > a or s > a:
            return u.inv(tid, "bad_input")
        gap = a - m
        pct = rhe(m * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "unmap": gap,
            "map_bps": pct,
            "blp_pass": (gap + s) == 0 and (r < 181),
        }

    def fn_check_int_tgt(tid, d, u):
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
        t = u.int_in(d["tx_scn"], 1, 10**6)
        h = u.int_in(d["hi_scr"], 0, 100000)
        r = u.int_in(d["rev_cnt"], 0, 100000)
        e = u.int_in(d["esc_cnt"], 0, 100000)
        if any(x is None for x in (t, h, r, e)) or h > t or r > h or e > r:
            return u.inv(tid, "bad_input")
        gap = h - r
        rate = rhe(h * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unrev": gap,
            "hit_bps": rate,
            "triage_ok": not (gap >= 1),
        }

    def fn_check_dr_phys(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["site_tot"], 1, 500)
        p = u.int_in(d["plan_ok"], 0, 500)
        r = u.int_in(d["rto_hrs"], 1, 720)
        m = u.int_in(d["max_rto"], 1, 720)
        if any(x is None for x in (s, p, r, m)) or p > s:
            return u.inv(tid, "bad_input")
        g1 = s - p
        g2 = r - m if r > m else 0
        return {
            "task_id": tid,
            "status": "valid",
            "no_plan": g1,
            "over_rto": g2,
            "dr_pass": (g1 + g2) == 0,
        }

    CHECK_FNS = {
        "onet-15781-review-loss-prevention-exception-reports": fn_check_lp_exc,
        "onet-15947-write-reports-summarize-testing-descriptions": fn_check_tst_sum,
        "onet-15948-maintain-update-organization-technology-applicati": fn_check_net_blp,
        "onet-15950-identify-individual-transaction-targets-direct": fn_check_int_tgt,
        "onet-15962-develop-disaster-recovery-plans-physical": fn_check_dr_phys,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_sus_pln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["goal_tot"], 1, 500)
        o = u.int_in(d["goal_ok"], 0, 500)
        a = u.int_in(d["co2_act"], 0, 10**7)
        c = u.int_in(d["co2_cap"], 1, 10**7)
        if any(x is None for x in (t, o, a, c)) or o > t:
            return u.inv(tid, "bad_input")
        g1 = t - o
        g2 = a - c if a > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "goal_gap": g1,
            "co2_over": g2,
            "sus_pass": (g1 + g2) == 0,
        }

    def fn_check_fac_sch(tid, d, u):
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
        a = u.int_in(d["hrs_av"], 1, 10000)
        b = u.int_in(d["hrs_bk"], 0, 10000)
        c = u.int_in(d["conf_cnt"], 0, 500)
        t = u.int_in(d["tgt_bps"], 1000, 10000)
        if any(x is None for x in (a, b, c, t)) or b > a:
            return u.inv(tid, "bad_input")
        free = a - b
        rate = rhe(b * 10000, a)
        return {
            "task_id": tid,
            "status": "valid",
            "idle_hrs": free,
            "util_bps": rate,
            "fac_pass": (not (rate < t)) and (c == 0),
        }

    def fn_check_cli_db(tid, d, u):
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
        t = u.int_in(d["rec_tot"], 1, 100000)
        v = u.int_in(d["ver_cnt"], 0, 100000)
        p = u.int_in(d["dup_cnt"], 0, 100000)
        b = u.int_in(d["bnc_cnt"], 0, 100000)
        if any(x is None for x in (t, v, p, b)) or v > t or p > t or b > t:
            return u.inv(tid, "bad_input")
        gap = t - v
        pct = rhe(v * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unver": gap,
            "ver_bps": pct,
            "db_pass": (gap + p + b) == 0,
        }

    def fn_check_gst_apt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_cnt"], 1, 5000)
        s = u.int_in(d["sch_cnt"], 0, 5000)
        w = u.int_in(d["wait_min"], 0, 1440)
        m = u.int_in(d["max_wait"], 1, 1440)
        if any(x is None for x in (r, s, w, m)) or s > r:
            return u.inv(tid, "bad_input")
        g1 = r - s
        g2 = w - m if w > m else 0
        return {
            "task_id": tid,
            "status": "valid",
            "unsch": g1,
            "over_wait": g2,
            "apt_pass": (g1 + g2) == 0,
        }

    def fn_check_htl_rev(tid, d, u):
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
        t = u.int_in(d["rm_tot"], 1, 5000)
        s = u.int_in(d["rm_sold"], 0, 5000)
        r = u.int_in(d["rev_cts"], 0, 10**10)
        b = u.int_in(d["bud_cts"], 1, 10**10)
        if any(x is None for x in (t, s, r, b)) or s > t:
            return u.inv(tid, "bad_input")
        o_bps = rhe(s * 10000, t)
        rp = rhe(r, t)
        return {
            "task_id": tid,
            "status": "valid",
            "occ_bps": o_bps,
            "revpar_cts": rp,
            "bud_met": not (r < b),
        }

    CHECK_FNS = {
        "onet-15975-create-maintain-plans-documents-sustainability": fn_check_sus_pln,
        "onet-17605-coordinate-facility-schedules-maximize-usage": fn_check_fac_sch,
        "onet-17617-maintain-client-databases": fn_check_cli_db,
        "onet-17619-schedule-guest-appointments": fn_check_gst_apt,
        "onet-18599-monitor-revenue-activity-hotel-facility": fn_check_htl_rev,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_fnd_pay(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["coll_cts"], 0, 10**10)
        e = u.int_in(d["exp_cts"], 0, 10**10)
        r = u.int_in(d["rec_cnt"], 1, 50000)
        n = u.int_in(d["unrec_c"], 0, 50000)
        if any(x is None for x in (c, e, r, n)) or n > r:
            return u.inv(tid, "bad_input")
        bal = c - e
        return {
            "task_id": tid,
            "status": "valid",
            "net_cts": bal,
            "surplus": not (bal < 0),
            "rec_pass": not (n >= 1),
        }

    def fn_check_grv_hrg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["case_tot"], 1, 2000)
        s = u.int_in(d["sch_cnt"], 0, 2000)
        n = u.int_in(d["not_ok"], 0, 2000)
        l = u.int_in(d["sla_days"], 1, 180)
        if any(x is None for x in (t, s, n, l)) or s > t or n > s:
            return u.inv(tid, "bad_input")
        g1 = t - s
        g2 = s - n
        return {
            "task_id": tid,
            "status": "valid",
            "unsch": g1,
            "unnot": g2,
            "hrg_pass": (g1 + g2) == 0 and (l < 31),
        }

    def fn_check_dnr_db(tid, d, u):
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
        t = u.int_in(d["dnr_tot"], 1, 100000)
        p = u.int_in(d["upd_cnt"], 0, 100000)
        q = u.int_in(d["dup_cnt"], 0, 100000)
        o = u.int_in(d["opt_ok"], 0, 100000)
        if any(x is None for x in (t, p, q, o)) or p > t or q > t or o > t:
            return u.inv(tid, "bad_input")
        gap = t - p
        rate = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_dnr": gap,
            "upd_bps": rate,
            "dnr_pass": (gap + q + (t - o)) == 0,
        }

    def fn_check_gft_mtc(tid, d, u):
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
        e = u.int_in(d["emp_cts"], 1, 10**10)
        m = u.int_in(d["mtc_bps"], 0, 20000)
        c = u.int_in(d["cap_cts"], 1, 10**10)
        p = u.int_in(d["part_cnt"], 1, 50000)
        if any(x is None for x in (e, m, c, p)):
            return u.inv(tid, "bad_input")
        est = rhe(e * m, 10000)
        hit = est > c
        act = c if hit else est
        return {
            "task_id": tid,
            "status": "valid",
            "match_cts": act,
            "tot_cts": e + act,
            "capped": hit,
        }

    def fn_check_fnd_cmp(tid, d, u):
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
        g = u.int_in(d["goal_cts"], 1, 10**10)
        r = u.int_in(d["rsd_cts"], 0, 10**10)
        c = u.int_in(d["cost_cts"], 0, 10**10)
        n = u.int_in(d["dnr_cnt"], 1, 100000)
        if any(x is None for x in (g, r, c, n)):
            return u.inv(tid, "bad_input")
        pf = r - c
        pct = rhe(r * 10000, g)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cts": pf,
            "goal_bps": pct,
            "goal_met": not (r < g),
        }

    CHECK_FNS = {
        "onet-18600-collect-payments-record-data-pertaining": fn_check_fnd_pay,
        "onet-18894-schedule-coordinate-details-grievance-hearings": fn_check_grv_hrg,
        "onet-18907-create-update-donor-databases": fn_check_dnr_db,
        "onet-18909-develop-corporate-fundraising-programs-employer": fn_check_gft_mtc,
        "onet-18911-develop-implement-fundraising-annual-giving": fn_check_fnd_cmp,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_fnd_mat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gst_cnt"], 1, 10000)
        e = u.int_in(d["env_cnt"], 0, 20000)
        b = u.int_in(d["bid_cnt"], 0, 20000)
        a = u.int_in(d["bag_cnt"], 0, 20000)
        if any(x is None for x in (g, e, b, a)):
            return u.inv(tid, "bad_input")
        d1 = g - e if g > e else 0
        d2 = g - b if g > b else 0
        d3 = g - a if g > a else 0
        sm = d1 + d2 + d3
        return {
            "task_id": tid,
            "status": "valid",
            "short_tot": sm,
            "mat_ready": not (sm >= 1),
        }

    def fn_check_adm_sch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tsk_tot"], 1, 5000)
        a = u.int_in(d["asg_cnt"], 0, 5000)
        c = u.int_in(d["cov_hrs"], 0, 5000)
        r = u.int_in(d["req_hrs"], 1, 5000)
        if any(x is None for x in (t, a, c, r)) or a > t:
            return u.inv(tid, "bad_input")
        g1 = t - a
        g2 = r - c if r > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "unasg": g1,
            "hrs_gap": g2,
            "sch_pass": (g1 + g2) == 0,
        }

    def fn_check_fil_sys(tid, d, u):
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
        t = u.int_in(d["doc_tot"], 1, 100000)
        f = u.int_in(d["fil_ok"], 0, 100000)
        g = u.int_in(d["dig_cnt"], 0, 100000)
        m = u.int_in(d["mis_cnt"], 0, 100000)
        if any(x is None for x in (t, f, g, m)) or f > t or g > t or m > t:
            return u.inv(tid, "bad_input")
        gap = t - f
        rate = rhe(g * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unfil": gap,
            "dig_bps": rate,
            "fil_pass": (gap + m) == 0,
        }

    def fn_check_ops_rpt(tid, d, u):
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
        r = u.int_in(d["rpt_req"], 1, 2000)
        o = u.int_in(d["rpt_ok"], 0, 2000)
        e = u.int_in(d["err_cnt"], 0, 2000)
        l = u.int_in(d["late_cnt"], 0, 2000)
        if any(x is None for x in (r, o, e, l)) or o > r:
            return u.inv(tid, "bad_input")
        gap = r - o
        pct = rhe(o * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "rpt_gap": gap,
            "ok_bps": pct,
            "ops_pass": (gap + e + l) == 0,
        }

    def fn_check_sec_doc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["inc_tot"], 1, 5000)
        n = u.int_in(d["doc_cnt"], 0, 5000)
        r = u.int_in(d["rev_cnt"], 0, 5000)
        s = u.int_in(d["sla_miss"], 0, 5000)
        if any(x is None for x in (t, n, r, s)) or n > t or r > n:
            return u.inv(tid, "bad_input")
        g1 = t - n
        g2 = n - r
        return {
            "task_id": tid,
            "status": "valid",
            "undoc": g1,
            "unrev": g2,
            "sec_pass": (g1 + g2 + s) == 0,
        }

    CHECK_FNS = {
        "onet-18929-prepare-fundraising-envelopes-bid-sheets": fn_check_fnd_mat,
        "onet-21264-establish-schedules-organize-daily-administrative": fn_check_adm_sch,
        "onet-21266-manage-paper-electronic-filing-recording": fn_check_fil_sys,
        "onet-21281-prepare-review-operational-reports-schedules": fn_check_ops_rpt,
        "onet-21310-write-review-security-documents-incident": fn_check_sec_doc,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Review loss prevention exception reports and cash discrepancies to ensure adherence to guidelines": "onet-15781-review-loss-prevention-exception-reports",
  "Write reports to summarize testing activities": "onet-15947-write-reports-summarize-testing-descriptions",
  "Maintain and update organization information technology applications and network systems blueprints": "onet-15948-maintain-update-organization-technology-applicati",
  "Identify individual or transaction targets to direct intelligence collection": "onet-15950-identify-individual-transaction-targets-direct",
  "Develop disaster recovery plans for physical locations with critical assets, such as data centers": "onet-15962-develop-disaster-recovery-plans-physical",
  "Create or maintain plans or other documents related to sustainability projects": "onet-15975-create-maintain-plans-documents-sustainability",
  "Coordinate facility schedules to maximize usage and efficiency": "onet-17605-coordinate-facility-schedules-maximize-usage",
  "Maintain client databases": "onet-17617-maintain-client-databases",
  "Schedule guest appointments": "onet-17619-schedule-guest-appointments",
  "Monitor the revenue activity of the hotel or facility": "onet-18599-monitor-revenue-activity-hotel-facility",
  "Collect payments and record data pertaining to funds and expenditures": "onet-18600-collect-payments-record-data-pertaining",
  "Schedule or coordinate the details of grievance hearings or other meetings": "onet-18894-schedule-coordinate-details-grievance-hearings",
  "Create or update donor databases": "onet-18907-create-update-donor-databases",
  "Develop corporate fundraising programs, such as employer gift-matching": "onet-18909-develop-corporate-fundraising-programs-employer",
  "Develop or implement fundraising activities, such as annual giving campaigns or direct mail programs": "onet-18911-develop-implement-fundraising-annual-giving",
  "Prepare materials such as fundraising envelopes, bid sheets, or gift bags for charitable events": "onet-18929-prepare-fundraising-envelopes-bid-sheets",
  "Establish work procedures or schedules to organize the daily work of administrative staff": "onet-21264-establish-schedules-organize-daily-administrative",
  "Manage paper or electronic filing systems by recording information, updating paperwork, or maintaining documents": "onet-21266-manage-paper-electronic-filing-recording",
  "Prepare and review operational reports and schedules to ensure accuracy and efficiency": "onet-21281-prepare-review-operational-reports-schedules",
  "Write or review security-related documents": "onet-21310-write-review-security-documents-incident"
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
