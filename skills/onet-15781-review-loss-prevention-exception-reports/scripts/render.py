#!/usr/bin/env python3
"""Deterministic renderer for onet-15781-review-loss-prevention-exception-reports."""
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

    def fn_render_lp_exc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["exp_cts"], 0, 10**10)
        cc = u.int_in(d["cnt_cts"], 0, 10**10)
        tc = u.int_in(d["tol_cts"], 0, 10**7)
        xc = u.int_in(d["exc_cnt"], 0, 5000)
        if None in (ec, cc, tc, xc):
            return u.inv(tid, "bad_input")
        var = abs(cc - ec)
        return {
            "task_id": tid,
            "status": "valid",
            "var_cts": var,
            "over_tol": var > tc,
            "lp_pass": var <= tc and xc == 0,
        }

    def fn_render_tst_sum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tst_tot"], 1, 50000)
        tp = u.int_in(d["tst_pass"], 0, 50000)
        bc = u.int_in(d["blk_cnt"], 0, 50000)
        so = u.int_in(d["sec_ok"], 0, 100)
        if None in (tt, tp, bc, so) or tp + bc > tt:
            return u.inv(tid, "bad_input")
        fl = tt - tp - bc
        bps = u.div_he(tp * 10000, tt)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_cnt": fl,
            "pass_bps": bps,
            "sum_pass": fl == 0 and bc == 0 and so >= 1,
        }

    def fn_render_net_blp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["app_tot"], 1, 5000)
        mo = u.int_in(d["map_ok"], 0, 5000)
        sc = u.int_in(d["stale_cnt"], 0, 5000)
        rd = u.int_in(d["rev_days"], 0, 3650)
        if None in (at, mo, sc, rd) or mo > at or sc > at:
            return u.inv(tid, "bad_input")
        um = at - mo
        bps = u.div_he(mo * 10000, at)
        return {
            "task_id": tid,
            "status": "valid",
            "unmap": um,
            "map_bps": bps,
            "blp_pass": um == 0 and sc == 0 and rd <= 180,
        }

    def fn_render_int_tgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["tx_scn"], 1, 10**6)
        hs = u.int_in(d["hi_scr"], 0, 100000)
        rc = u.int_in(d["rev_cnt"], 0, 100000)
        ec = u.int_in(d["esc_cnt"], 0, 100000)
        if None in (ts, hs, rc, ec) or hs > ts or rc > hs or ec > rc:
            return u.inv(tid, "bad_input")
        unr = hs - rc
        bps = u.div_he(hs * 10000, ts)
        return {
            "task_id": tid,
            "status": "valid",
            "unrev": unr,
            "hit_bps": bps,
            "triage_ok": unr == 0,
        }

    def fn_render_dr_phys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["site_tot"], 1, 500)
        po = u.int_in(d["plan_ok"], 0, 500)
        rh = u.int_in(d["rto_hrs"], 1, 720)
        mr = u.int_in(d["max_rto"], 1, 720)
        if None in (st, po, rh, mr) or po > st:
            return u.inv(tid, "bad_input")
        np = st - po
        ov = max(0, rh - mr)
        return {
            "task_id": tid,
            "status": "valid",
            "no_plan": np,
            "over_rto": ov,
            "dr_pass": np == 0 and ov == 0,
        }

    RENDER_FNS = {
        "onet-15781-review-loss-prevention-exception-reports": fn_render_lp_exc,
        "onet-15947-write-reports-summarize-testing-descriptions": fn_render_tst_sum,
        "onet-15948-maintain-update-organization-technology-applicati": fn_render_net_blp,
        "onet-15950-identify-individual-transaction-targets-direct": fn_render_int_tgt,
        "onet-15962-develop-disaster-recovery-plans-physical": fn_render_dr_phys,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_sus_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gt = u.int_in(d["goal_tot"], 1, 500)
        go = u.int_in(d["goal_ok"], 0, 500)
        ca = u.int_in(d["co2_act"], 0, 10**7)
        cc = u.int_in(d["co2_cap"], 1, 10**7)
        if None in (gt, go, ca, cc) or go > gt:
            return u.inv(tid, "bad_input")
        gg = gt - go
        ov = max(0, ca - cc)
        return {
            "task_id": tid,
            "status": "valid",
            "goal_gap": gg,
            "co2_over": ov,
            "sus_pass": gg == 0 and ov == 0,
        }

    def fn_render_fac_sch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ha = u.int_in(d["hrs_av"], 1, 10000)
        hb = u.int_in(d["hrs_bk"], 0, 10000)
        cc = u.int_in(d["conf_cnt"], 0, 500)
        tb = u.int_in(d["tgt_bps"], 1000, 10000)
        if None in (ha, hb, cc, tb) or hb > ha:
            return u.inv(tid, "bad_input")
        bps = u.div_he(hb * 10000, ha)
        return {
            "task_id": tid,
            "status": "valid",
            "idle_hrs": ha - hb,
            "util_bps": bps,
            "fac_pass": bps >= tb and cc == 0,
        }

    def fn_render_cli_db(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rec_tot"], 1, 100000)
        vc = u.int_in(d["ver_cnt"], 0, 100000)
        dc = u.int_in(d["dup_cnt"], 0, 100000)
        bc = u.int_in(d["bnc_cnt"], 0, 100000)
        if None in (rt, vc, dc, bc) or vc > rt or dc > rt or bc > rt:
            return u.inv(tid, "bad_input")
        uv = rt - vc
        bps = u.div_he(vc * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "unver": uv,
            "ver_bps": bps,
            "db_pass": uv == 0 and dc == 0 and bc == 0,
        }

    def fn_render_gst_apt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["req_cnt"], 1, 5000)
        sc = u.int_in(d["sch_cnt"], 0, 5000)
        wm = u.int_in(d["wait_min"], 0, 1440)
        mw = u.int_in(d["max_wait"], 1, 1440)
        if None in (rc, sc, wm, mw) or sc > rc:
            return u.inv(tid, "bad_input")
        us = rc - sc
        ov = max(0, wm - mw)
        return {
            "task_id": tid,
            "status": "valid",
            "unsch": us,
            "over_wait": ov,
            "apt_pass": us == 0 and ov == 0,
        }

    def fn_render_htl_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rm_tot"], 1, 5000)
        rs = u.int_in(d["rm_sold"], 0, 5000)
        rv = u.int_in(d["rev_cts"], 0, 10**10)
        bd = u.int_in(d["bud_cts"], 1, 10**10)
        if None in (rt, rs, rv, bd) or rs > rt:
            return u.inv(tid, "bad_input")
        occ = u.div_he(rs * 10000, rt)
        revp = u.div_he(rv, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "occ_bps": occ,
            "revpar_cts": revp,
            "bud_met": rv >= bd,
        }

    RENDER_FNS = {
        "onet-15975-create-maintain-plans-documents-sustainability": fn_render_sus_pln,
        "onet-17605-coordinate-facility-schedules-maximize-usage": fn_render_fac_sch,
        "onet-17617-maintain-client-databases": fn_render_cli_db,
        "onet-17619-schedule-guest-appointments": fn_render_gst_apt,
        "onet-18599-monitor-revenue-activity-hotel-facility": fn_render_htl_rev,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_fnd_pay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["coll_cts"], 0, 10**10)
        ec = u.int_in(d["exp_cts"], 0, 10**10)
        rc = u.int_in(d["rec_cnt"], 1, 50000)
        uc = u.int_in(d["unrec_c"], 0, 50000)
        if None in (cc, ec, rc, uc) or uc > rc:
            return u.inv(tid, "bad_input")
        net = cc - ec
        return {
            "task_id": tid,
            "status": "valid",
            "net_cts": net,
            "surplus": net >= 0,
            "rec_pass": uc == 0,
        }

    def fn_render_grv_hrg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["case_tot"], 1, 2000)
        sc = u.int_in(d["sch_cnt"], 0, 2000)
        no = u.int_in(d["not_ok"], 0, 2000)
        sd = u.int_in(d["sla_days"], 1, 180)
        if None in (ct, sc, no, sd) or sc > ct or no > sc:
            return u.inv(tid, "bad_input")
        us = ct - sc
        un = sc - no
        return {
            "task_id": tid,
            "status": "valid",
            "unsch": us,
            "unnot": un,
            "hrg_pass": us == 0 and un == 0 and sd <= 30,
        }

    def fn_render_dnr_db(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["dnr_tot"], 1, 100000)
        uc = u.int_in(d["upd_cnt"], 0, 100000)
        dc = u.int_in(d["dup_cnt"], 0, 100000)
        oo = u.int_in(d["opt_ok"], 0, 100000)
        if None in (dt, uc, dc, oo) or uc > dt or dc > dt or oo > dt:
            return u.inv(tid, "bad_input")
        st = dt - uc
        bps = u.div_he(uc * 10000, dt)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_dnr": st,
            "upd_bps": bps,
            "dnr_pass": st == 0 and dc == 0 and oo == dt,
        }

    def fn_render_gft_mtc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["emp_cts"], 1, 10**10)
        mb = u.int_in(d["mtc_bps"], 0, 20000)
        cc = u.int_in(d["cap_cts"], 1, 10**10)
        pc = u.int_in(d["part_cnt"], 1, 50000)
        if None in (ec, mb, cc, pc):
            return u.inv(tid, "bad_input")
        raw = u.div_he(ec * mb, 10000)
        mtc = min(raw, cc)
        return {
            "task_id": tid,
            "status": "valid",
            "match_cts": mtc,
            "tot_cts": ec + mtc,
            "capped": raw > cc,
        }

    def fn_render_fnd_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gc = u.int_in(d["goal_cts"], 1, 10**10)
        rc = u.int_in(d["rsd_cts"], 0, 10**10)
        cc = u.int_in(d["cost_cts"], 0, 10**10)
        dc = u.int_in(d["dnr_cnt"], 1, 100000)
        if None in (gc, rc, cc, dc):
            return u.inv(tid, "bad_input")
        net = rc - cc
        bps = u.div_he(rc * 10000, gc)
        return {
            "task_id": tid,
            "status": "valid",
            "net_cts": net,
            "goal_bps": bps,
            "goal_met": rc >= gc,
        }

    RENDER_FNS = {
        "onet-18600-collect-payments-record-data-pertaining": fn_render_fnd_pay,
        "onet-18894-schedule-coordinate-details-grievance-hearings": fn_render_grv_hrg,
        "onet-18907-create-update-donor-databases": fn_render_dnr_db,
        "onet-18909-develop-corporate-fundraising-programs-employer": fn_render_gft_mtc,
        "onet-18911-develop-implement-fundraising-annual-giving": fn_render_fnd_cmp,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_fnd_mat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gc = u.int_in(d["gst_cnt"], 1, 10000)
        ec = u.int_in(d["env_cnt"], 0, 20000)
        bc = u.int_in(d["bid_cnt"], 0, 20000)
        bg = u.int_in(d["bag_cnt"], 0, 20000)
        if None in (gc, ec, bc, bg):
            return u.inv(tid, "bad_input")
        se = max(0, gc - ec)
        sb = max(0, gc - bc)
        sg = max(0, gc - bg)
        return {
            "task_id": tid,
            "status": "valid",
            "short_tot": se + sb + sg,
            "mat_ready": se == 0 and sb == 0 and sg == 0,
        }

    def fn_render_adm_sch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tsk_tot"], 1, 5000)
        ac = u.int_in(d["asg_cnt"], 0, 5000)
        ch = u.int_in(d["cov_hrs"], 0, 5000)
        rh = u.int_in(d["req_hrs"], 1, 5000)
        if None in (tt, ac, ch, rh) or ac > tt:
            return u.inv(tid, "bad_input")
        ua = tt - ac
        hg = max(0, rh - ch)
        return {
            "task_id": tid,
            "status": "valid",
            "unasg": ua,
            "hrs_gap": hg,
            "sch_pass": ua == 0 and hg == 0,
        }

    def fn_render_fil_sys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["doc_tot"], 1, 100000)
        fo = u.int_in(d["fil_ok"], 0, 100000)
        dc = u.int_in(d["dig_cnt"], 0, 100000)
        mc = u.int_in(d["mis_cnt"], 0, 100000)
        if None in (dt, fo, dc, mc) or fo > dt or dc > dt or mc > dt:
            return u.inv(tid, "bad_input")
        uf = dt - fo
        bps = u.div_he(dc * 10000, dt)
        return {
            "task_id": tid,
            "status": "valid",
            "unfil": uf,
            "dig_bps": bps,
            "fil_pass": uf == 0 and mc == 0,
        }

    def fn_render_ops_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rr = u.int_in(d["rpt_req"], 1, 2000)
        ro = u.int_in(d["rpt_ok"], 0, 2000)
        ec = u.int_in(d["err_cnt"], 0, 2000)
        lc = u.int_in(d["late_cnt"], 0, 2000)
        if None in (rr, ro, ec, lc) or ro > rr:
            return u.inv(tid, "bad_input")
        rg = rr - ro
        bps = u.div_he(ro * 10000, rr)
        return {
            "task_id": tid,
            "status": "valid",
            "rpt_gap": rg,
            "ok_bps": bps,
            "ops_pass": rg == 0 and ec == 0 and lc == 0,
        }

    def fn_render_sec_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["inc_tot"], 1, 5000)
        dc = u.int_in(d["doc_cnt"], 0, 5000)
        rc = u.int_in(d["rev_cnt"], 0, 5000)
        sm = u.int_in(d["sla_miss"], 0, 5000)
        if None in (it, dc, rc, sm) or dc > it or rc > dc:
            return u.inv(tid, "bad_input")
        ud = it - dc
        ur = dc - rc
        return {
            "task_id": tid,
            "status": "valid",
            "undoc": ud,
            "unrev": ur,
            "sec_pass": ud == 0 and ur == 0 and sm == 0,
        }

    RENDER_FNS = {
        "onet-18929-prepare-fundraising-envelopes-bid-sheets": fn_render_fnd_mat,
        "onet-21264-establish-schedules-organize-daily-administrative": fn_render_adm_sch,
        "onet-21266-manage-paper-electronic-filing-recording": fn_render_fil_sys,
        "onet-21281-prepare-review-operational-reports-schedules": fn_render_ops_rpt,
        "onet-21310-write-review-security-documents-incident": fn_render_sec_doc,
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
