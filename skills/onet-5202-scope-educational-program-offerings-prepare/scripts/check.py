#!/usr/bin/env python3
"""Clean-room independent verifier for onet-5202-scope-educational-program-offerings-prepare."""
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
  "onet-5202-scope-educational-program-offerings-prepare": "onet-5202-scope-educational-program-offerings-prepare",
  "onet-5265-prepare-submit-detailed-summary-reports": "onet-5265-prepare-submit-detailed-summary-reports",
  "onet-5268-issue-cash-money-orders": "onet-5268-issue-cash-money-orders",
  "onet-5433-collect-analyze-data-customer-demographics": "onet-5433-collect-analyze-data-customer-demographics",
  "onet-5434-prepare-reports-findings-illustrating-data": "onet-5434-prepare-reports-findings-illustrating-data",
  "onet-5436-forecast-track-marketing-sales-trends": "onet-5436-forecast-track-marketing-sales-trends",
  "onet-5438-measure-effectiveness-marketing-advertising-commun": "onet-5438-measure-effectiveness-marketing-advertising-commun",
  "onet-5442-monitor-industry-statistics-follow-trends": "onet-5442-monitor-industry-statistics-follow-trends",
  "onet-57-prepare-activity-reports-inform-management": "onet-57-prepare-activity-reports-inform-management",
  "onet-61-review-analyze-facility-data-aid": "onet-61-review-analyze-facility-data-aid",
  "onet-638-schedule-client-appointments": "onet-638-schedule-client-appointments",
  "onet-640-update-maintain-customer-records-beauty": "onet-640-update-maintain-customer-records-beauty",
  "onet-6980-develop-program-plans-individuals-assist": "onet-6980-develop-program-plans-individuals-assist",
  "onet-6988-process-contract-cancellations-students-unable": "onet-6988-process-contract-cancellations-students-unable",
  "onet-6994-compile-residents-daily-quantities-supplies": "onet-6994-compile-residents-daily-quantities-supplies",
  "onet-7191-monitor-staffing-levels-games-tables": "onet-7191-monitor-staffing-levels-games-tables",
  "onet-7193-prepare-schedules-station-arrangements-keep": "onet-7193-prepare-schedules-station-arrangements-keep",
  "onet-7195-establish-policies-issues-type-gambling": "onet-7195-establish-policies-issues-type-gambling",
  "onet-7196-track-supplies-money-tables-perform": "onet-7196-track-supplies-money-tables-perform",
  "onet-7198-monitor-credit-extended-players": "onet-7198-monitor-credit-extended-players"
}
REQ_FIELDS = {
  "onet-5202-scope-educational-program-offerings-prepare": [
    "crs_tot",
    "sch_ok",
    "dsc_ok",
    "cap_tot"
  ],
  "onet-5265-prepare-submit-detailed-summary-reports": [
    "br_tot",
    "rpt_sub",
    "sum_ok",
    "err_cnt"
  ],
  "onet-5268-issue-cash-money-orders": [
    "ord_cnt",
    "face_cts",
    "fee_cts",
    "max_cts"
  ],
  "onet-5433-collect-analyze-data-customer-demographics": [
    "resp_cnt",
    "val_cnt",
    "seg_cnt",
    "min_resp"
  ],
  "onet-5434-prepare-reports-findings-illustrating-data": [
    "fnd_tot",
    "cht_cnt",
    "txt_ok",
    "rev_ok"
  ],
  "onet-5436-forecast-track-marketing-sales-trends": [
    "fcst_cts",
    "act_cts",
    "tol_bps",
    "lead_cnt"
  ],
  "onet-5438-measure-effectiveness-marketing-advertising-commun": [
    "spd_cts",
    "rev_cts",
    "min_roas",
    "conv_cnt"
  ],
  "onet-5442-monitor-industry-statistics-follow-trends": [
    "src_tot",
    "src_rev",
    "ind_bps",
    "own_bps"
  ],
  "onet-57-prepare-activity-reports-inform-management": [
    "prg_tot",
    "on_plan",
    "mile_hit",
    "mile_tot"
  ],
  "onet-61-review-analyze-facility-data-aid": [
    "cash_cts",
    "min_cts",
    "rsk_open",
    "util_bps"
  ],
  "onet-638-schedule-client-appointments": [
    "slot_tot",
    "bk_cnt",
    "dbl_bk",
    "no_show"
  ],
  "onet-640-update-maintain-customer-records-beauty": [
    "cli_tot",
    "rec_upd",
    "alg_ok",
    "dup_cnt"
  ],
  "onet-6980-develop-program-plans-individuals-assist": [
    "cli_cnt",
    "pln_cnt",
    "rev_cnt",
    "goal_ok"
  ],
  "onet-6988-process-contract-cancellations-students-unable": [
    "fee_cts",
    "used_days",
    "term_days",
    "pen_cts"
  ],
  "onet-6994-compile-residents-daily-quantities-supplies": [
    "res_cnt",
    "sup_used",
    "sup_stk",
    "min_stk"
  ],
  "onet-7191-monitor-staffing-levels-games-tables": [
    "tbl_open",
    "dlr_on",
    "min_dlr",
    "brk_need"
  ],
  "onet-7193-prepare-schedules-station-arrangements-keep": [
    "stn_tot",
    "stn_cov",
    "att_cnt",
    "abs_cnt"
  ],
  "onet-7195-establish-policies-issues-type-gambling": [
    "pol_req",
    "pol_pub",
    "reg_ok",
    "rev_days"
  ],
  "onet-7196-track-supplies-money-tables-perform": [
    "open_cts",
    "fill_cts",
    "cred_cts",
    "cls_cts"
  ],
  "onet-7198-monitor-credit-extended-players": [
    "lim_cts",
    "used_cts",
    "req_cts",
    "past_due"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-5202-scope-educational-program-offerings-prepare": [
    "cap_tot",
    "crs_tot",
    "dsc_ok",
    "sch_ok"
  ],
  "onet-5265-prepare-submit-detailed-summary-reports": [
    "br_tot",
    "err_cnt",
    "rpt_sub",
    "sum_ok"
  ],
  "onet-5268-issue-cash-money-orders": [
    "face_cts",
    "fee_cts",
    "max_cts",
    "ord_cnt"
  ],
  "onet-5433-collect-analyze-data-customer-demographics": [
    "min_resp",
    "resp_cnt",
    "seg_cnt",
    "val_cnt"
  ],
  "onet-5434-prepare-reports-findings-illustrating-data": [
    "cht_cnt",
    "fnd_tot",
    "rev_ok",
    "txt_ok"
  ],
  "onet-5436-forecast-track-marketing-sales-trends": [
    "act_cts",
    "fcst_cts",
    "lead_cnt",
    "tol_bps"
  ],
  "onet-5438-measure-effectiveness-marketing-advertising-commun": [
    "conv_cnt",
    "min_roas",
    "rev_cts",
    "spd_cts"
  ],
  "onet-5442-monitor-industry-statistics-follow-trends": [
    "ind_bps",
    "own_bps",
    "src_rev",
    "src_tot"
  ],
  "onet-57-prepare-activity-reports-inform-management": [
    "mile_hit",
    "mile_tot",
    "on_plan",
    "prg_tot"
  ],
  "onet-61-review-analyze-facility-data-aid": [
    "cash_cts",
    "min_cts",
    "rsk_open",
    "util_bps"
  ],
  "onet-638-schedule-client-appointments": [
    "bk_cnt",
    "dbl_bk",
    "no_show",
    "slot_tot"
  ],
  "onet-640-update-maintain-customer-records-beauty": [
    "alg_ok",
    "cli_tot",
    "dup_cnt",
    "rec_upd"
  ],
  "onet-6980-develop-program-plans-individuals-assist": [
    "cli_cnt",
    "goal_ok",
    "pln_cnt",
    "rev_cnt"
  ],
  "onet-6988-process-contract-cancellations-students-unable": [
    "fee_cts",
    "pen_cts",
    "term_days",
    "used_days"
  ],
  "onet-6994-compile-residents-daily-quantities-supplies": [
    "min_stk",
    "res_cnt",
    "sup_stk",
    "sup_used"
  ],
  "onet-7191-monitor-staffing-levels-games-tables": [
    "brk_need",
    "dlr_on",
    "min_dlr",
    "tbl_open"
  ],
  "onet-7193-prepare-schedules-station-arrangements-keep": [
    "abs_cnt",
    "att_cnt",
    "stn_cov",
    "stn_tot"
  ],
  "onet-7195-establish-policies-issues-type-gambling": [
    "pol_pub",
    "pol_req",
    "reg_ok",
    "rev_days"
  ],
  "onet-7196-track-supplies-money-tables-perform": [
    "cls_cts",
    "cred_cts",
    "fill_cts",
    "open_cts"
  ],
  "onet-7198-monitor-credit-extended-players": [
    "lim_cts",
    "past_due",
    "req_cts",
    "used_cts"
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

    def fn_check_edu_scp(tid, d, u):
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
        c = u.int_in(d["crs_tot"], 1, 2000)
        s = u.int_in(d["sch_ok"], 0, 2000)
        x = u.int_in(d["dsc_ok"], 0, 2000)
        p = u.int_in(d["cap_tot"], 1, 100000)
        if any(v is None for v in (c, s, x, p)) or s > c or x > c:
            return u.inv(tid, "bad_input")
        g1 = c - s
        g2 = c - x
        mean = rhe(p, c)
        return {
            "task_id": tid,
            "status": "valid",
            "sch_gap": g1,
            "dsc_gap": g2,
            "avg_cap": mean,
            "edu_pass": (g1 + g2) == 0,
        }

    def fn_check_pos_rpt(tid, d, u):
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
        b = u.int_in(d["br_tot"], 1, 5000)
        r = u.int_in(d["rpt_sub"], 0, 5000)
        s = u.int_in(d["sum_ok"], 0, 100)
        e = u.int_in(d["err_cnt"], 0, 5000)
        if any(x is None for x in (b, r, s, e)) or r > b:
            return u.inv(tid, "bad_input")
        gap = b - r
        pct = rhe(r * 10000, b)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_rpt": gap,
            "sub_bps": pct,
            "pos_pass": (gap + e) == 0 and (s > 0),
        }

    def fn_check_mon_ord(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["ord_cnt"], 1, 1000)
        f = u.int_in(d["face_cts"], 100, 10**6)
        k = u.int_in(d["fee_cts"], 0, 10**5)
        m = u.int_in(d["max_cts"], 1000, 10**6)
        if any(x is None for x in (n, f, k, m)):
            return u.inv(tid, "bad_input")
        amt = n * f + n * k
        ex = f - m if f > m else 0
        return {
            "task_id": tid,
            "status": "valid",
            "tot_cts": amt,
            "over_cts": ex,
            "ord_ok": not (ex >= 1),
        }

    def fn_check_dem_dat(tid, d, u):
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
        r = u.int_in(d["resp_cnt"], 1, 10**6)
        v = u.int_in(d["val_cnt"], 0, 10**6)
        s = u.int_in(d["seg_cnt"], 1, 500)
        m = u.int_in(d["min_resp"], 1, 100000)
        if any(x is None for x in (r, v, s, m)) or v > r:
            return u.inv(tid, "bad_input")
        rate = rhe(v * 10000, r)
        seg = rhe(v, s)
        return {
            "task_id": tid,
            "status": "valid",
            "val_bps": rate,
            "per_seg": seg,
            "samp_ok": not (v < m),
        }

    def fn_check_fnd_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fnd_tot"], 1, 500)
        c = u.int_in(d["cht_cnt"], 0, 500)
        t = u.int_in(d["txt_ok"], 0, 500)
        r = u.int_in(d["rev_ok"], 0, 100)
        if any(x is None for x in (f, c, t, r)) or c > f or t > f:
            return u.inv(tid, "bad_input")
        g1 = f - c
        g2 = f - t
        return {
            "task_id": tid,
            "status": "valid",
            "no_cht": g1,
            "no_txt": g2,
            "rpt_pass": (g1 + g2) == 0 and (r > 0),
        }

    CHECK_FNS = {
        "onet-5202-scope-educational-program-offerings-prepare": fn_check_edu_scp,
        "onet-5265-prepare-submit-detailed-summary-reports": fn_check_pos_rpt,
        "onet-5268-issue-cash-money-orders": fn_check_mon_ord,
        "onet-5433-collect-analyze-data-customer-demographics": fn_check_dem_dat,
        "onet-5434-prepare-reports-findings-illustrating-data": fn_check_fnd_rpt,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_mkt_trd(tid, d, u):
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
        f = u.int_in(d["fcst_cts"], 1, 10**11)
        a = u.int_in(d["act_cts"], 0, 10**11)
        t = u.int_in(d["tol_bps"], 100, 5000)
        l = u.int_in(d["lead_cnt"], 0, 10**6)
        if any(x is None for x in (f, a, t, l)):
            return u.inv(tid, "bad_input")
        df = a - f if a >= f else f - a
        rate = rhe(df * 10000, f)
        return {
            "task_id": tid,
            "status": "valid",
            "err_cts": df,
            "err_bps": rate,
            "fcst_ok": not (rate > t),
        }

    def fn_check_mkt_eff(tid, d, u):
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
        s = u.int_in(d["spd_cts"], 1, 10**10)
        r = u.int_in(d["rev_cts"], 0, 10**11)
        m = u.int_in(d["min_roas"], 1000, 100000)
        c = u.int_in(d["conv_cnt"], 1, 10**6)
        if any(x is None for x in (s, r, m, c)):
            return u.inv(tid, "bad_input")
        rb = rhe(r * 10000, s)
        cp = rhe(s, c)
        return {
            "task_id": tid,
            "status": "valid",
            "roas_bps": rb,
            "cpa_cts": cp,
            "eff_ok": not (rb < m),
        }

    def fn_check_ind_stt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["src_tot"], 1, 500)
        r = u.int_in(d["src_rev"], 0, 500)
        i = u.int_in(d["ind_bps"], 0, 10000)
        o = u.int_in(d["own_bps"], 0, 10000)
        if any(x is None for x in (t, r, i, o)) or r > t:
            return u.inv(tid, "bad_input")
        gap = t - r
        sp = o - i
        return {
            "task_id": tid,
            "status": "valid",
            "unrev": gap,
            "beat_bps": sp,
            "outperf": (gap == 0) and not (sp < 0),
        }

    def fn_check_act_rpt(tid, d, u):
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
        p = u.int_in(d["prg_tot"], 1, 500)
        o = u.int_in(d["on_plan"], 0, 500)
        h = u.int_in(d["mile_hit"], 0, 5000)
        t = u.int_in(d["mile_tot"], 1, 5000)
        if any(x is None for x in (p, o, h, t)) or o > p or h > t:
            return u.inv(tid, "bad_input")
        gap = p - o
        rate = rhe(h * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "off_plan": gap,
            "mile_bps": rate,
            "mgmt_ok": (gap + (t - h)) == 0,
        }

    def fn_check_fac_rsk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cash_cts"], 0, 10**11)
        m = u.int_in(d["min_cts"], 1, 10**11)
        r = u.int_in(d["rsk_open"], 0, 500)
        p = u.int_in(d["util_bps"], 0, 10000)
        if any(x is None for x in (c, m, r, p)):
            return u.inv(tid, "bad_input")
        gap = m - c if m > c else 0
        ok_c = gap == 0
        return {
            "task_id": tid,
            "status": "valid",
            "cash_gap": gap,
            "cash_ok": ok_c,
            "fac_pass": ok_c and (r == 0) and (p > 6999),
        }

    CHECK_FNS = {
        "onet-5436-forecast-track-marketing-sales-trends": fn_check_mkt_trd,
        "onet-5438-measure-effectiveness-marketing-advertising-commun": fn_check_mkt_eff,
        "onet-5442-monitor-industry-statistics-follow-trends": fn_check_ind_stt,
        "onet-57-prepare-activity-reports-inform-management": fn_check_act_rpt,
        "onet-61-review-analyze-facility-data-aid": fn_check_fac_rsk,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_cli_apt(tid, d, u):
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
        s = u.int_in(d["slot_tot"], 1, 5000)
        b = u.int_in(d["bk_cnt"], 0, 5000)
        c = u.int_in(d["dbl_bk"], 0, 500)
        n = u.int_in(d["no_show"], 0, 5000)
        if any(x is None for x in (s, b, c, n)) or b > s or n > b:
            return u.inv(tid, "bad_input")
        free = s - b
        rate = rhe(b * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "open_slot": free,
            "fill_bps": rate,
            "apt_ok": (c + n) == 0,
        }

    def fn_check_cus_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["cli_tot"], 1, 50000)
        r = u.int_in(d["rec_upd"], 0, 50000)
        a = u.int_in(d["alg_ok"], 0, 50000)
        p = u.int_in(d["dup_cnt"], 0, 50000)
        if any(x is None for x in (t, r, a, p)) or r > t or a > t or p > t:
            return u.inv(tid, "bad_input")
        g1 = t - r
        g2 = t - a
        return {
            "task_id": tid,
            "status": "valid",
            "stale_rec": g1,
            "no_alg": g2,
            "rec_pass": (g1 + g2 + p) == 0,
        }

    def fn_check_ind_pln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cli_cnt"], 1, 5000)
        p = u.int_in(d["pln_cnt"], 0, 5000)
        r = u.int_in(d["rev_cnt"], 0, 5000)
        g = u.int_in(d["goal_ok"], 0, 5000)
        if any(x is None for x in (c, p, r, g)) or p > c or r > p or g > p:
            return u.inv(tid, "bad_input")
        g1 = c - p
        g2 = p - r
        return {
            "task_id": tid,
            "status": "valid",
            "no_pln": g1,
            "unrev": g2,
            "pln_pass": (g1 + g2 + (c - g)) == 0,
        }

    def fn_check_res_can(tid, d, u):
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
        f = u.int_in(d["fee_cts"], 100, 10**9)
        u1 = u.int_in(d["used_days"], 0, 365)
        t = u.int_in(d["term_days"], 1, 365)
        p = u.int_in(d["pen_cts"], 0, 10**8)
        if any(x is None for x in (f, u1, t, p)) or u1 > t:
            return u.inv(tid, "bad_input")
        left = t - u1
        cr = rhe(f * left, t)
        net = cr - p if cr > p else 0
        return {
            "task_id": tid,
            "status": "valid",
            "rem_days": left,
            "ref_cts": net,
            "has_ref": net >= 1,
        }

    def fn_check_res_sup(tid, d, u):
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
        r = u.int_in(d["res_cnt"], 1, 5000)
        u1 = u.int_in(d["sup_used"], 0, 100000)
        s = u.int_in(d["sup_stk"], 0, 100000)
        m = u.int_in(d["min_stk"], 1, 100000)
        if any(x is None for x in (r, u1, s, m)) or u1 > s:
            return u.inv(tid, "bad_input")
        rem = s - u1
        avg = rhe(u1, r)
        return {
            "task_id": tid,
            "status": "valid",
            "end_stk": rem,
            "per_res": avg,
            "reorder": m > rem,
        }

    CHECK_FNS = {
        "onet-638-schedule-client-appointments": fn_check_cli_apt,
        "onet-640-update-maintain-customer-records-beauty": fn_check_cus_rec,
        "onet-6980-develop-program-plans-individuals-assist": fn_check_ind_pln,
        "onet-6988-process-contract-cancellations-students-unable": fn_check_res_can,
        "onet-6994-compile-residents-daily-quantities-supplies": fn_check_res_sup,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_tbl_stf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tbl_open"], 1, 500)
        o = u.int_in(d["dlr_on"], 0, 2000)
        m = u.int_in(d["min_dlr"], 1, 2000)
        b = u.int_in(d["brk_need"], 0, 500)
        if any(x is None for x in (t, o, m, b)):
            return u.inv(tid, "bad_input")
        need = m if m >= (t + b) else (t + b)
        short = need - o if need > o else 0
        return {
            "task_id": tid,
            "status": "valid",
            "req_dlr": need,
            "dlr_gap": short,
            "stf_ok": not (short >= 1),
        }

    def fn_check_stn_sch(tid, d, u):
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
        t = u.int_in(d["stn_tot"], 1, 500)
        c = u.int_in(d["stn_cov"], 0, 500)
        p = u.int_in(d["att_cnt"], 0, 2000)
        b = u.int_in(d["abs_cnt"], 0, 2000)
        if any(x is None for x in (t, c, p, b)) or c > t:
            return u.inv(tid, "bad_input")
        gap = t - c
        sm = p + b
        rate = 10000 if sm == 0 else rhe(p * 10000, sm)
        return {
            "task_id": tid,
            "status": "valid",
            "uncov_stn": gap,
            "att_bps": rate,
            "sch_ok": (gap + b) == 0,
        }

    def fn_check_gmb_pol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["pol_req"], 1, 500)
        p = u.int_in(d["pol_pub"], 0, 500)
        o = u.int_in(d["reg_ok"], 0, 100)
        v = u.int_in(d["rev_days"], 0, 3650)
        if any(x is None for x in (r, p, o, v)) or p > r:
            return u.inv(tid, "bad_input")
        gap = r - p
        return {
            "task_id": tid,
            "status": "valid",
            "pol_gap": gap,
            "pol_pass": (gap == 0) and (o > 0) and (v < 366),
        }

    def fn_check_tbl_mon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["open_cts"], 0, 10**10)
        f = u.int_in(d["fill_cts"], 0, 10**10)
        r = u.int_in(d["cred_cts"], 0, 10**10)
        c = u.int_in(d["cls_cts"], 0, 10**10)
        if any(x is None for x in (o, f, r, c)):
            return u.inv(tid, "bad_input")
        wl = (c + r) - (o + f)
        return {
            "task_id": tid,
            "status": "valid",
            "win_cts": wl,
            "house_win": not (wl < 0),
        }

    def fn_check_ply_crd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lim_cts"], 100, 10**10)
        u1 = u.int_in(d["used_cts"], 0, 10**10)
        r = u.int_in(d["req_cts"], 1, 10**10)
        p = u.int_in(d["past_due"], 0, 10**10)
        if any(x is None for x in (l, u1, r, p)):
            return u.inv(tid, "bad_input")
        rem = l - u1 if l > u1 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "avail_cts": rem,
            "approve": (not (r > rem)) and (p == 0),
        }

    CHECK_FNS = {
        "onet-7191-monitor-staffing-levels-games-tables": fn_check_tbl_stf,
        "onet-7193-prepare-schedules-station-arrangements-keep": fn_check_stn_sch,
        "onet-7195-establish-policies-issues-type-gambling": fn_check_gmb_pol,
        "onet-7196-track-supplies-money-tables-perform": fn_check_tbl_mon,
        "onet-7198-monitor-credit-extended-players": fn_check_ply_crd,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Determine the scope of educational program offerings and prepare drafts of program schedules and descriptions": "onet-5202-scope-educational-program-offerings-prepare",
  "Prepare and submit detailed and summary reports of post office activities to designated supervisors": "onet-5265-prepare-submit-detailed-summary-reports",
  "Issue and cash money orders": "onet-5268-issue-cash-money-orders",
  "Collect and analyze data on customer demographics, preferences, needs": "onet-5433-collect-analyze-data-customer-demographics",
  "Prepare reports of findings, illustrating data graphically and translating complex findings into written text": "onet-5434-prepare-reports-findings-illustrating-data",
  "Forecast and track marketing and sales trends, analyzing collected data": "onet-5436-forecast-track-marketing-sales-trends",
  "Measure the effectiveness of marketing, advertising, and communications programs and strategies": "onet-5438-measure-effectiveness-marketing-advertising-commun",
  "Monitor industry statistics and follow trends in trade literature": "onet-5442-monitor-industry-statistics-follow-trends",
  "Prepare activity reports to inform management of the status and implementation plans of programs, services": "onet-57-prepare-activity-reports-inform-management",
  "Review and analyze facility activities and data to aid planning and cash and risk management and": "onet-61-review-analyze-facility-data-aid",
  "Schedule client appointments": "onet-638-schedule-client-appointments",
  "Update and maintain customer information records, such as beauty services provided": "onet-640-update-maintain-customer-records-beauty",
  "Develop program plans for individuals or assist in plan development": "onet-6980-develop-program-plans-individuals-assist",
  "Process contract cancellations for students who are unable to follow residence hall policies and procedures": "onet-6988-process-contract-cancellations-students-unable",
  "Compile information such as residents' daily activities and the quantities of supplies used": "onet-6994-compile-residents-daily-quantities-supplies",
  "Monitor staffing levels to ensure that games and tables are adequately staffed for each shift": "onet-7191-monitor-staffing-levels-games-tables",
  "Prepare work schedules and station arrangements and keep attendance records": "onet-7193-prepare-schedules-station-arrangements-keep",
  "Establish policies on issues": "onet-7195-establish-policies-issues-type-gambling",
  "Track supplies of money to tables and perform any required paperwork": "onet-7196-track-supplies-money-tables-perform",
  "Monitor credit extended to players": "onet-7198-monitor-credit-extended-players"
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
