#!/usr/bin/env python3
"""Clean-room independent verifier for onet-17265-record-athletes-medical-histories-perform."""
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
  "onet-17265-record-athletes-medical-histories-perform": "onet-17265-record-athletes-medical-histories-perform",
  "onet-17268-record-athletes-medical-care-maintain": "onet-17268-record-athletes-medical-care-maintain",
  "onet-17317-develop-implement-evaluate-programs-outreach": "onet-17317-develop-implement-evaluate-programs-outreach",
  "onet-17374-develop-implement-training-programs-trainees": "onet-17374-develop-implement-training-programs-trainees",
  "onet-17376-summarize-test-results-report-authorities": "onet-17376-summarize-test-results-report-authorities",
  "onet-17384-optimal-time-sequences-methods-manual": "onet-17384-optimal-time-sequences-methods-manual",
  "onet-17503-assess-patients-psychological-emotional-needs": "onet-17503-assess-patients-psychological-emotional-needs",
  "onet-17511-write-detailed-consultation-reports-provide": "onet-17511-write-detailed-consultation-reports-provide",
  "onet-17513-collect-share-research-projects-patient": "onet-17513-collect-share-research-projects-patient",
  "onet-17515-evaluate-make-recommendations-standards-care": "onet-17515-evaluate-make-recommendations-standards-care",
  "onet-17516-identify-funding-sources-write-grant": "onet-17516-identify-funding-sources-write-grant",
  "onet-17673-collect-report-data-topics-patient": "onet-17673-collect-report-data-topics-patient",
  "onet-18020-prepare-reports-document-patients-care": "onet-18020-prepare-reports-document-patients-care",
  "onet-1810-analyze-prescribing-trends-monitor-patient": "onet-1810-analyze-prescribing-trends-monitor-patient",
  "onet-1812-maintain-records-pharmacy-files-patient": "onet-1812-maintain-records-pharmacy-files-patient",
  "onet-1837-prepare-submit-case-reports-summaries": "onet-1837-prepare-submit-case-reports-summaries",
  "onet-18379-schedule-follow-visits-monitor-patients": "onet-18379-schedule-follow-visits-monitor-patients",
  "onet-18399-maintain-complete-detailed-records-patients": "onet-18399-maintain-complete-detailed-records-patients",
  "onet-18406-maintain-professional-development-postgraduate-ed": "onet-18406-maintain-professional-development-postgraduate-ed",
  "onet-18418-document-patients-histories-identifying-data": "onet-18418-document-patients-histories-identifying-data"
}
REQ_FIELDS = {
  "onet-17265-record-athletes-medical-histories-perform": [
    "ros_tot",
    "hx_ok",
    "ppe_ok",
    "conc_clr"
  ],
  "onet-17268-record-athletes-medical-care-maintain": [
    "inj_tot",
    "tx_log",
    "rtp_ok",
    "open_cnt"
  ],
  "onet-17317-develop-implement-evaluate-programs-outreach": [
    "evt_pln",
    "evt_run",
    "att_tot",
    "att_goal"
  ],
  "onet-17374-develop-implement-training-programs-trainees": [
    "trn_tot",
    "mod_done",
    "exam_ok",
    "sup_ok"
  ],
  "onet-17376-summarize-test-results-report-authorities": [
    "pos_cnt",
    "rep_cnt",
    "lag_hr",
    "sla_hr"
  ],
  "onet-17384-optimal-time-sequences-methods-manual": [
    "stp_tot",
    "ord_ok",
    "cyc_sec",
    "cap_sec"
  ],
  "onet-17503-assess-patients-psychological-emotional-needs": [
    "phq_scr",
    "gad_scr",
    "risk_flg",
    "ref_cnt"
  ],
  "onet-17511-write-detailed-consultation-reports-provide": [
    "rpt_tot",
    "hx_sec",
    "pln_sec",
    "sent_hr"
  ],
  "onet-17513-collect-share-research-projects-patient": [
    "stu_tot",
    "irb_ok",
    "deid_ok",
    "shr_ok"
  ],
  "onet-17515-evaluate-make-recommendations-standards-care": [
    "std_tot",
    "met_cnt",
    "gap_hi",
    "rec_cnt"
  ],
  "onet-17516-identify-funding-sources-write-grant": [
    "req_usd",
    "cap_usd",
    "mat_usd",
    "sec_ok"
  ],
  "onet-17673-collect-report-data-topics-patient": [
    "top_tot",
    "col_ok",
    "val_ok",
    "rpt_ok"
  ],
  "onet-18020-prepare-reports-document-patients-care": [
    "enc_tot",
    "not_ok",
    "cod_ok",
    "cos_ok"
  ],
  "onet-1810-analyze-prescribing-trends-monitor-patient": [
    "rx_cur",
    "rx_prv",
    "hi_rsk",
    "rev_ok"
  ],
  "onet-1812-maintain-records-pharmacy-files-patient": [
    "fil_tot",
    "dea_ok",
    "lot_ok",
    "ret_ok"
  ],
  "onet-1837-prepare-submit-case-reports-summaries": [
    "cas_tot",
    "sum_ok",
    "sub_ok",
    "late_cnt"
  ],
  "onet-18379-schedule-follow-visits-monitor-patients": [
    "due_cnt",
    "bkd_cnt",
    "kept_cnt",
    "over_cnt"
  ],
  "onet-18399-maintain-complete-detailed-records-patients": [
    "rec_tot",
    "dtl_ok",
    "aud_ok",
    "err_cnt"
  ],
  "onet-18406-maintain-professional-development-postgraduate-ed": [
    "req_hr",
    "earn_hr",
    "eth_req",
    "eth_hr"
  ],
  "onet-18418-document-patients-histories-identifying-data": [
    "pt_tot",
    "id_ok",
    "hx_ok",
    "dup_mrn"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-17265-record-athletes-medical-histories-perform": [
    "conc_clr",
    "hx_ok",
    "ppe_ok",
    "ros_tot"
  ],
  "onet-17268-record-athletes-medical-care-maintain": [
    "inj_tot",
    "open_cnt",
    "rtp_ok",
    "tx_log"
  ],
  "onet-17317-develop-implement-evaluate-programs-outreach": [
    "att_goal",
    "att_tot",
    "evt_pln",
    "evt_run"
  ],
  "onet-17374-develop-implement-training-programs-trainees": [
    "exam_ok",
    "mod_done",
    "sup_ok",
    "trn_tot"
  ],
  "onet-17376-summarize-test-results-report-authorities": [
    "lag_hr",
    "pos_cnt",
    "rep_cnt",
    "sla_hr"
  ],
  "onet-17384-optimal-time-sequences-methods-manual": [
    "cap_sec",
    "cyc_sec",
    "ord_ok",
    "stp_tot"
  ],
  "onet-17503-assess-patients-psychological-emotional-needs": [
    "gad_scr",
    "phq_scr",
    "ref_cnt",
    "risk_flg"
  ],
  "onet-17511-write-detailed-consultation-reports-provide": [
    "hx_sec",
    "pln_sec",
    "rpt_tot",
    "sent_hr"
  ],
  "onet-17513-collect-share-research-projects-patient": [
    "deid_ok",
    "irb_ok",
    "shr_ok",
    "stu_tot"
  ],
  "onet-17515-evaluate-make-recommendations-standards-care": [
    "gap_hi",
    "met_cnt",
    "rec_cnt",
    "std_tot"
  ],
  "onet-17516-identify-funding-sources-write-grant": [
    "cap_usd",
    "mat_usd",
    "req_usd",
    "sec_ok"
  ],
  "onet-17673-collect-report-data-topics-patient": [
    "col_ok",
    "rpt_ok",
    "top_tot",
    "val_ok"
  ],
  "onet-18020-prepare-reports-document-patients-care": [
    "cod_ok",
    "cos_ok",
    "enc_tot",
    "not_ok"
  ],
  "onet-1810-analyze-prescribing-trends-monitor-patient": [
    "hi_rsk",
    "rev_ok",
    "rx_cur",
    "rx_prv"
  ],
  "onet-1812-maintain-records-pharmacy-files-patient": [
    "dea_ok",
    "fil_tot",
    "lot_ok",
    "ret_ok"
  ],
  "onet-1837-prepare-submit-case-reports-summaries": [
    "cas_tot",
    "late_cnt",
    "sub_ok",
    "sum_ok"
  ],
  "onet-18379-schedule-follow-visits-monitor-patients": [
    "bkd_cnt",
    "due_cnt",
    "kept_cnt",
    "over_cnt"
  ],
  "onet-18399-maintain-complete-detailed-records-patients": [
    "aud_ok",
    "dtl_ok",
    "err_cnt",
    "rec_tot"
  ],
  "onet-18406-maintain-professional-development-postgraduate-ed": [
    "earn_hr",
    "eth_hr",
    "eth_req",
    "req_hr"
  ],
  "onet-18418-document-patients-histories-identifying-data": [
    "dup_mrn",
    "hx_ok",
    "id_ok",
    "pt_tot"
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

    def fn_check_ath_hx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["ros_tot"], 1, 2000)
        h = u.int_in(d["hx_ok"], 0, 2000)
        p = u.int_in(d["ppe_ok"], 0, 2000)
        c = u.int_in(d["conc_clr"], 0, 2000)
        if any(x is None for x in (r, h, p, c)) or h > r or p > r or c > r:
            return u.inv(tid, "bad_input")
        tot = 3 * r - (h + p + c)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "roster_cleared": not (tot >= 1),
        }

    def fn_check_ath_care(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["inj_tot"], 1, 2000)
        t = u.int_in(d["tx_log"], 0, 2000)
        r = u.int_in(d["rtp_ok"], 0, 2000)
        o = u.int_in(d["open_cnt"], 0, 2000)
        if any(x is None for x in (i, t, r, o)) or t > i or r + o > i:
            return u.inv(tid, "bad_input")
        miss_t = i - t
        miss_s = i - (r + o)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_cnt": miss_t,
            "untracked_cnt": miss_s,
            "care_current": not (miss_t >= 1) and not (miss_s >= 1),
        }

    def fn_check_out_prg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["evt_pln"], 1, 500)
        r = u.int_in(d["evt_run"], 0, 500)
        a = u.int_in(d["att_tot"], 0, 500000)
        g = u.int_in(d["att_goal"], 1, 500000)
        if any(x is None for x in (p, r, a, g)) or r > p:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        e_rate = rhe(r * 100, p)
        a_rate = rhe(a * 100, g)
        return {
            "task_id": tid,
            "status": "valid",
            "evt_pct": e_rate,
            "att_pct": a_rate,
            "goal_met": not (e_rate < 90) and not (a_rate < 100),
        }

    def fn_check_trn_prg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["trn_tot"], 1, 2000)
        m = u.int_in(d["mod_done"], 0, 2000)
        e = u.int_in(d["exam_ok"], 0, 2000)
        s = u.int_in(d["sup_ok"], 0, 2000)
        if any(x is None for x in (t, m, e, s)) or m > t or e > t or s > t:
            return u.inv(tid, "bad_input")
        tot = 3 * t - (m + e + s)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "cohort_ready": not (tot >= 1),
        }

    def fn_check_tst_auth(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pos_cnt"], 1, 50000)
        r = u.int_in(d["rep_cnt"], 0, 50000)
        l = u.int_in(d["lag_hr"], 0, 720)
        s = u.int_in(d["sla_hr"], 1, 168)
        if any(x is None for x in (p, r, l, s)) or r > p:
            return u.inv(tid, "bad_input")
        open_r = p - r
        exc = l - s if l > s else 0
        return {
            "task_id": tid,
            "status": "valid",
            "unreported_cnt": open_r,
            "sla_over_hr": exc,
            "compliant": not (open_r >= 1) and not (exc >= 1),
        }

    CHECK_FNS = {
        "onet-17265-record-athletes-medical-histories-perform": fn_check_ath_hx,
        "onet-17268-record-athletes-medical-care-maintain": fn_check_ath_care,
        "onet-17317-develop-implement-evaluate-programs-outreach": fn_check_out_prg,
        "onet-17374-develop-implement-training-programs-trainees": fn_check_trn_prg,
        "onet-17376-summarize-test-results-report-authorities": fn_check_tst_auth,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_seq_man(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stp_tot"], 1, 200)
        o = u.int_in(d["ord_ok"], 0, 200)
        c = u.int_in(d["cyc_sec"], 1, 86400)
        k = u.int_in(d["cap_sec"], 1, 86400)
        if any(x is None for x in (s, o, c, k)) or o > s:
            return u.inv(tid, "bad_input")
        miss_o = s - o
        rem = k - c
        return {
            "task_id": tid,
            "status": "valid",
            "seq_gaps": miss_o,
            "time_slack_s": rem,
            "seq_optimal": not (miss_o >= 1) and not (rem < 0),
        }

    def fn_check_psy_need(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["phq_scr"], 0, 27)
        g = u.int_in(d["gad_scr"], 0, 21)
        f = u.int_in(d["risk_flg"], 0, 1)
        r = u.int_in(d["ref_cnt"], 0, 10)
        if any(x is None for x in (p, g, f, r)):
            return u.inv(tid, "bad_input")
        sm = p + g
        hi = (f > 0) or not (p < 15) or not (g < 15)
        cov = True if not hi else (r > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "distress_sum": sm,
            "urgent_flag": hi,
            "plan_covered": cov,
        }

    def fn_check_con_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rpt_tot"], 1, 2000)
        h = u.int_in(d["hx_sec"], 0, 2000)
        p = u.int_in(d["pln_sec"], 0, 2000)
        t = u.int_in(d["sent_hr"], 0, 720)
        if any(x is None for x in (r, h, p, t)) or h > r or p > r:
            return u.inv(tid, "bad_input")
        bad = 2 * r - (h + p)
        timely = not (t > 48)
        return {
            "task_id": tid,
            "status": "valid",
            "sec_gaps": bad,
            "within_48h": timely,
            "consult_ok": timely and not (bad >= 1),
        }

    def fn_check_res_shr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["stu_tot"], 1, 500)
        i = u.int_in(d["irb_ok"], 0, 500)
        e = u.int_in(d["deid_ok"], 0, 500)
        h = u.int_in(d["shr_ok"], 0, 500)
        if any(x is None for x in (s, i, e, h)) or i > s or e > s or h > s:
            return u.inv(tid, "bad_input")
        tot = 3 * s - (i + e + h)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "share_ready": not (tot >= 1),
        }

    def fn_check_std_care(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["std_tot"], 1, 500)
        m = u.int_in(d["met_cnt"], 0, 500)
        g = u.int_in(d["gap_hi"], 0, 500)
        r = u.int_in(d["rec_cnt"], 0, 500)
        if any(x is None for x in (s, m, g, r)) or m > s or g > (s - m):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        open_g = s - m
        rate = rhe(m * 100, s)
        return {
            "task_id": tid,
            "status": "valid",
            "unmet_cnt": open_g,
            "met_pct": rate,
            "recs_cover_hi": not (r < g),
        }

    CHECK_FNS = {
        "onet-17384-optimal-time-sequences-methods-manual": fn_check_seq_man,
        "onet-17503-assess-patients-psychological-emotional-needs": fn_check_psy_need,
        "onet-17511-write-detailed-consultation-reports-provide": fn_check_con_rpt,
        "onet-17513-collect-share-research-projects-patient": fn_check_res_shr,
        "onet-17515-evaluate-make-recommendations-standards-care": fn_check_std_care,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_grt_fnd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_usd"], 1000, 10**8)
        c = u.int_in(d["cap_usd"], 1000, 10**8)
        m = u.int_in(d["mat_usd"], 0, 10**8)
        s = u.int_in(d["sec_ok"], 0, 1)
        if any(x is None for x in (r, c, m, s)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        bud = r + m
        share = rhe(m * 100, bud)
        return {
            "task_id": tid,
            "status": "valid",
            "proj_usd": bud,
            "match_pct": share,
            "submit_ok": not (r > c) and (s > 0),
        }

    def fn_check_dat_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["top_tot"], 1, 500)
        c = u.int_in(d["col_ok"], 0, 500)
        v = u.int_in(d["val_ok"], 0, 500)
        r = u.int_in(d["rpt_ok"], 0, 500)
        if any(x is None for x in (t, c, v, r)) or c > t or v > t or r > t:
            return u.inv(tid, "bad_input")
        tot = 3 * t - (c + v + r)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "report_ready": not (tot >= 1),
        }

    def fn_check_doc_care(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["enc_tot"], 1, 10000)
        n = u.int_in(d["not_ok"], 0, 10000)
        c = u.int_in(d["cod_ok"], 0, 10000)
        s = u.int_in(d["cos_ok"], 0, 10000)
        if any(x is None for x in (e, n, c, s)) or n > e or c > e or s > e:
            return u.inv(tid, "bad_input")
        tot = 3 * e - (n + c + s)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "doc_complete": not (tot >= 1),
        }

    def fn_check_rx_trnd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["rx_cur"], 0, 500000)
        p = u.int_in(d["rx_prv"], 1, 500000)
        h = u.int_in(d["hi_rsk"], 0, 500000)
        r = u.int_in(d["rev_ok"], 0, 500000)
        if any(x is None for x in (c, p, h, r)) or h > c or r > h:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        diff = c - p
        rate = rhe(diff * 100, p)
        open_h = h - r
        return {
            "task_id": tid,
            "status": "valid",
            "rx_delta": diff,
            "delta_pct": rate,
            "unrev_hi_rsk": open_h,
            "audit_clean": not (open_h >= 1) and not (rate > 20),
        }

    def fn_check_phm_fil(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fil_tot"], 1, 50000)
        a = u.int_in(d["dea_ok"], 0, 50000)
        l = u.int_in(d["lot_ok"], 0, 50000)
        r = u.int_in(d["ret_ok"], 0, 50000)
        if any(x is None for x in (f, a, l, r)) or a > f or l > f or r > f:
            return u.inv(tid, "bad_input")
        tot = 3 * f - (a + l + r)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "phm_compliant": not (tot >= 1),
        }

    CHECK_FNS = {
        "onet-17516-identify-funding-sources-write-grant": fn_check_grt_fnd,
        "onet-17673-collect-report-data-topics-patient": fn_check_dat_rpt,
        "onet-18020-prepare-reports-document-patients-care": fn_check_doc_care,
        "onet-1810-analyze-prescribing-trends-monitor-patient": fn_check_rx_trnd,
        "onet-1812-maintain-records-pharmacy-files-patient": fn_check_phm_fil,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_cas_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cas_tot"], 1, 5000)
        s = u.int_in(d["sum_ok"], 0, 5000)
        b = u.int_in(d["sub_ok"], 0, 5000)
        l = u.int_in(d["late_cnt"], 0, 5000)
        if any(x is None for x in (c, s, b, l)) or s > c or b > c or l > c:
            return u.inv(tid, "bad_input")
        tot = 2 * c - s - b + l
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": tot,
            "sub_clean": not (tot >= 1),
        }

    def fn_check_fu_sched(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        du = u.int_in(d["due_cnt"], 1, 10000)
        bk = u.int_in(d["bkd_cnt"], 0, 10000)
        kp = u.int_in(d["kept_cnt"], 0, 10000)
        ov = u.int_in(d["over_cnt"], 0, 10000)
        if any(x is None for x in (du, bk, kp, ov)) or bk > du or kp > bk or ov > du:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        miss_b = du - bk
        rate = rhe(kp * 100, du)
        return {
            "task_id": tid,
            "status": "valid",
            "unbooked_cnt": miss_b,
            "kept_pct": rate,
            "fu_on_track": not (miss_b >= 1) and not (ov >= 1) and not (rate < 85),
        }

    def fn_check_rec_det(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rec_tot"], 1, 20000)
        t = u.int_in(d["dtl_ok"], 0, 20000)
        a = u.int_in(d["aud_ok"], 0, 20000)
        e = u.int_in(d["err_cnt"], 0, 20000)
        if any(x is None for x in (r, t, a, e)) or t > r or a > r or e > r:
            return u.inv(tid, "bad_input")
        bad = 2 * r - t - a + e
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "rec_pass": not (bad >= 1),
        }

    def fn_check_cme_trk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_hr"], 1, 500)
        e = u.int_in(d["earn_hr"], 0, 500)
        q = u.int_in(d["eth_req"], 0, 100)
        h = u.int_in(d["eth_hr"], 0, 100)
        if any(x is None for x in (r, e, q, h)) or q > r or h > e:
            return u.inv(tid, "bad_input")
        gt = r - e if r > e else 0
        ge = q - h if q > h else 0
        return {
            "task_id": tid,
            "status": "valid",
            "tot_gap_hr": gt,
            "eth_gap_hr": ge,
            "cme_met": not (gt >= 1) and not (ge >= 1),
        }

    def fn_check_id_hx18(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pt_tot"], 1, 20000)
        i = u.int_in(d["id_ok"], 0, 20000)
        h = u.int_in(d["hx_ok"], 0, 20000)
        m = u.int_in(d["dup_mrn"], 0, 20000)
        if any(x is None for x in (p, i, h, m)) or i > p or h > p or m > p:
            return u.inv(tid, "bad_input")
        tot = 2 * p - i - h + m
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": tot,
            "id_hx_ok": not (tot >= 1),
        }

    CHECK_FNS = {
        "onet-1837-prepare-submit-case-reports-summaries": fn_check_cas_sub,
        "onet-18379-schedule-follow-visits-monitor-patients": fn_check_fu_sched,
        "onet-18399-maintain-complete-detailed-records-patients": fn_check_rec_det,
        "onet-18406-maintain-professional-development-postgraduate-ed": fn_check_cme_trk,
        "onet-18418-document-patients-histories-identifying-data": fn_check_id_hx18,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Record athletes' medical histories, and perform physical examinations": "onet-17265-record-athletes-medical-histories-perform",
  "Record athletes' medical care information, and maintain medical records": "onet-17268-record-athletes-medical-care-maintain",
  "Develop, implement, or evaluate programs such as outreach activities, community mental health programs": "onet-17317-develop-implement-evaluate-programs-outreach",
  "Develop and implement training programs for trainees, medical students": "onet-17374-develop-implement-training-programs-trainees",
  "Summarize test results and report to appropriate authorities": "onet-17376-summarize-test-results-report-authorities",
  "Determine optimal time sequences and methods for manual or robotic cell harvests": "onet-17384-optimal-time-sequences-methods-manual",
  "Assess patients' psychological or emotional needs": "onet-17503-assess-patients-psychological-emotional-needs",
  "Write detailed consultation reports to provide information on complex genetic concepts": "onet-17511-write-detailed-consultation-reports-provide",
  "Collect for, or share with, research projects patient data on specific genetic disorders or syndromes": "onet-17513-collect-share-research-projects-patient",
  "Evaluate or make recommendations for standards of care or clinical operations": "onet-17515-evaluate-make-recommendations-standards-care",
  "Identify funding sources and write grant proposals for eligible programs or services": "onet-17516-identify-funding-sources-write-grant",
  "Collect and report data on topics": "onet-17673-collect-report-data-topics-patient",
  "Prepare reports to document patients' care activities": "onet-18020-prepare-reports-document-patients-care",
  "Analyze prescribing trends to monitor patient compliance and to prevent excessive usage or harmful interactions": "onet-1810-analyze-prescribing-trends-monitor-patient",
  "Maintain records, such as pharmacy files, patient profiles, charge system files, inventories": "onet-1812-maintain-records-pharmacy-files-patient",
  "Prepare and submit case reports or summaries to government or mental health agencies": "onet-1837-prepare-submit-case-reports-summaries",
  "Schedule follow-up visits to monitor patients or evaluate health or illness care": "onet-18379-schedule-follow-visits-monitor-patients",
  "Maintain complete and detailed records of patients' health care plans and prognoses": "onet-18399-maintain-complete-detailed-records-patients",
  "Maintain professional development through activities such as postgraduate education, continuing education": "onet-18406-maintain-professional-development-postgraduate-ed",
  "Document patients' histories": "onet-18418-document-patients-histories-identifying-data"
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
