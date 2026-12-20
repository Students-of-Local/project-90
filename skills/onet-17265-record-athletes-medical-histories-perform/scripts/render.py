#!/usr/bin/env python3
"""Deterministic renderer for onet-17265-record-athletes-medical-histories-perform."""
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

    def fn_render_ath_hx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["ros_tot"], 1, 2000)
        ho = u.int_in(d["hx_ok"], 0, 2000)
        po = u.int_in(d["ppe_ok"], 0, 2000)
        cc = u.int_in(d["conc_clr"], 0, 2000)
        if None in (rt, ho, po, cc) or ho > rt or po > rt or cc > rt:
            return u.inv(tid, "bad_input")
        gp = (rt - ho) + (rt - po) + (rt - cc)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "roster_cleared": gp == 0,
        }

    def fn_render_ath_care(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["inj_tot"], 1, 2000)
        tl = u.int_in(d["tx_log"], 0, 2000)
        ro = u.int_in(d["rtp_ok"], 0, 2000)
        oc = u.int_in(d["open_cnt"], 0, 2000)
        if None in (it, tl, ro, oc) or tl > it or ro + oc > it:
            return u.inv(tid, "bad_input")
        unlog = it - tl
        pend = it - ro - oc
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_cnt": unlog,
            "untracked_cnt": pend,
            "care_current": unlog == 0 and pend == 0,
        }

    def fn_render_out_prg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ep = u.int_in(d["evt_pln"], 1, 500)
        er = u.int_in(d["evt_run"], 0, 500)
        at = u.int_in(d["att_tot"], 0, 500000)
        ag = u.int_in(d["att_goal"], 1, 500000)
        if None in (ep, er, at, ag) or er > ep:
            return u.inv(tid, "bad_input")
        epct = u.div_he(er * 100, ep)
        apct = u.div_he(at * 100, ag)
        return {
            "task_id": tid,
            "status": "valid",
            "evt_pct": epct,
            "att_pct": apct,
            "goal_met": epct >= 90 and apct >= 100,
        }

    def fn_render_trn_prg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["trn_tot"], 1, 2000)
        md = u.int_in(d["mod_done"], 0, 2000)
        eo = u.int_in(d["exam_ok"], 0, 2000)
        so = u.int_in(d["sup_ok"], 0, 2000)
        if None in (tt, md, eo, so) or md > tt or eo > tt or so > tt:
            return u.inv(tid, "bad_input")
        gp = (tt - md) + (tt - eo) + (tt - so)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "cohort_ready": gp == 0,
        }

    def fn_render_tst_auth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pos_cnt"], 1, 50000)
        rc = u.int_in(d["rep_cnt"], 0, 50000)
        lh = u.int_in(d["lag_hr"], 0, 720)
        sh = u.int_in(d["sla_hr"], 1, 168)
        if None in (pc, rc, lh, sh) or rc > pc:
            return u.inv(tid, "bad_input")
        unrep = pc - rc
        late = max(0, lh - sh)
        return {
            "task_id": tid,
            "status": "valid",
            "unreported_cnt": unrep,
            "sla_over_hr": late,
            "compliant": unrep == 0 and late == 0,
        }

    RENDER_FNS = {
        "onet-17265-record-athletes-medical-histories-perform": fn_render_ath_hx,
        "onet-17268-record-athletes-medical-care-maintain": fn_render_ath_care,
        "onet-17317-develop-implement-evaluate-programs-outreach": fn_render_out_prg,
        "onet-17374-develop-implement-training-programs-trainees": fn_render_trn_prg,
        "onet-17376-summarize-test-results-report-authorities": fn_render_tst_auth,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_seq_man(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stp_tot"], 1, 200)
        oo = u.int_in(d["ord_ok"], 0, 200)
        cs = u.int_in(d["cyc_sec"], 1, 86400)
        cp = u.int_in(d["cap_sec"], 1, 86400)
        if None in (st, oo, cs, cp) or oo > st:
            return u.inv(tid, "bad_input")
        slack = cp - cs
        return {
            "task_id": tid,
            "status": "valid",
            "seq_gaps": st - oo,
            "time_slack_s": slack,
            "seq_optimal": oo == st and slack >= 0,
        }

    def fn_render_psy_need(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ph = u.int_in(d["phq_scr"], 0, 27)
        ga = u.int_in(d["gad_scr"], 0, 21)
        rf = u.int_in(d["risk_flg"], 0, 1)
        rc = u.int_in(d["ref_cnt"], 0, 10)
        if None in (ph, ga, rf, rc):
            return u.inv(tid, "bad_input")
        tot = ph + ga
        urg = (rf == 1) or (ph >= 15) or (ga >= 15)
        return {
            "task_id": tid,
            "status": "valid",
            "distress_sum": tot,
            "urgent_flag": urg,
            "plan_covered": (not urg) or (rc >= 1),
        }

    def fn_render_con_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rpt_tot"], 1, 2000)
        hs = u.int_in(d["hx_sec"], 0, 2000)
        ps = u.int_in(d["pln_sec"], 0, 2000)
        sh = u.int_in(d["sent_hr"], 0, 720)
        if None in (rt, hs, ps, sh) or hs > rt or ps > rt:
            return u.inv(tid, "bad_input")
        gp = (rt - hs) + (rt - ps)
        return {
            "task_id": tid,
            "status": "valid",
            "sec_gaps": gp,
            "within_48h": sh <= 48,
            "consult_ok": gp == 0 and sh <= 48,
        }

    def fn_render_res_shr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stu_tot"], 1, 500)
        io = u.int_in(d["irb_ok"], 0, 500)
        do = u.int_in(d["deid_ok"], 0, 500)
        so = u.int_in(d["shr_ok"], 0, 500)
        if None in (st, io, do, so) or io > st or do > st or so > st:
            return u.inv(tid, "bad_input")
        gp = (st - io) + (st - do) + (st - so)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "share_ready": gp == 0,
        }

    def fn_render_std_care(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["std_tot"], 1, 500)
        mc = u.int_in(d["met_cnt"], 0, 500)
        gh = u.int_in(d["gap_hi"], 0, 500)
        rc = u.int_in(d["rec_cnt"], 0, 500)
        if None in (st, mc, gh, rc) or mc > st or gh > st - mc:
            return u.inv(tid, "bad_input")
        pct = u.div_he(mc * 100, st)
        return {
            "task_id": tid,
            "status": "valid",
            "unmet_cnt": st - mc,
            "met_pct": pct,
            "recs_cover_hi": rc >= gh,
        }

    RENDER_FNS = {
        "onet-17384-optimal-time-sequences-methods-manual": fn_render_seq_man,
        "onet-17503-assess-patients-psychological-emotional-needs": fn_render_psy_need,
        "onet-17511-write-detailed-consultation-reports-provide": fn_render_con_rpt,
        "onet-17513-collect-share-research-projects-patient": fn_render_res_shr,
        "onet-17515-evaluate-make-recommendations-standards-care": fn_render_std_care,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_grt_fnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["req_usd"], 1000, 10**8)
        cp = u.int_in(d["cap_usd"], 1000, 10**8)
        mt = u.int_in(d["mat_usd"], 0, 10**8)
        so = u.int_in(d["sec_ok"], 0, 1)
        if None in (rq, cp, mt, so):
            return u.inv(tid, "bad_input")
        tot = rq + mt
        mpct = u.div_he(mt * 100, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "proj_usd": tot,
            "match_pct": mpct,
            "submit_ok": rq <= cp and so == 1,
        }

    def fn_render_dat_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["top_tot"], 1, 500)
        co = u.int_in(d["col_ok"], 0, 500)
        vo = u.int_in(d["val_ok"], 0, 500)
        ro = u.int_in(d["rpt_ok"], 0, 500)
        if None in (tt, co, vo, ro) or co > tt or vo > tt or ro > tt:
            return u.inv(tid, "bad_input")
        gp = (tt - co) + (tt - vo) + (tt - ro)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "report_ready": gp == 0,
        }

    def fn_render_doc_care(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["enc_tot"], 1, 10000)
        no = u.int_in(d["not_ok"], 0, 10000)
        co = u.int_in(d["cod_ok"], 0, 10000)
        so = u.int_in(d["cos_ok"], 0, 10000)
        if None in (et, no, co, so) or no > et or co > et or so > et:
            return u.inv(tid, "bad_input")
        gp = (et - no) + (et - co) + (et - so)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "doc_complete": gp == 0,
        }

    def fn_render_rx_trnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rx_cur"], 0, 500000)
        rp = u.int_in(d["rx_prv"], 1, 500000)
        hr = u.int_in(d["hi_rsk"], 0, 500000)
        ro = u.int_in(d["rev_ok"], 0, 500000)
        if None in (rc, rp, hr, ro) or hr > rc or ro > hr:
            return u.inv(tid, "bad_input")
        chg = rc - rp
        pct = u.div_he(chg * 100, rp)
        return {
            "task_id": tid,
            "status": "valid",
            "rx_delta": chg,
            "delta_pct": pct,
            "unrev_hi_rsk": hr - ro,
            "audit_clean": ro == hr and pct <= 20,
        }

    def fn_render_phm_fil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fil_tot"], 1, 50000)
        do = u.int_in(d["dea_ok"], 0, 50000)
        lo = u.int_in(d["lot_ok"], 0, 50000)
        ro = u.int_in(d["ret_ok"], 0, 50000)
        if None in (ft, do, lo, ro) or do > ft or lo > ft or ro > ft:
            return u.inv(tid, "bad_input")
        gp = (ft - do) + (ft - lo) + (ft - ro)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "phm_compliant": gp == 0,
        }

    RENDER_FNS = {
        "onet-17516-identify-funding-sources-write-grant": fn_render_grt_fnd,
        "onet-17673-collect-report-data-topics-patient": fn_render_dat_rpt,
        "onet-18020-prepare-reports-document-patients-care": fn_render_doc_care,
        "onet-1810-analyze-prescribing-trends-monitor-patient": fn_render_rx_trnd,
        "onet-1812-maintain-records-pharmacy-files-patient": fn_render_phm_fil,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_cas_sub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cas_tot"], 1, 5000)
        so = u.int_in(d["sum_ok"], 0, 5000)
        bo = u.int_in(d["sub_ok"], 0, 5000)
        lc = u.int_in(d["late_cnt"], 0, 5000)
        if None in (ct, so, bo, lc) or so > ct or bo > ct or lc > ct:
            return u.inv(tid, "bad_input")
        gp = (ct - so) + (ct - bo) + lc
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": gp,
            "sub_clean": gp == 0,
        }

    def fn_render_fu_sched(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["due_cnt"], 1, 10000)
        bc = u.int_in(d["bkd_cnt"], 0, 10000)
        kc = u.int_in(d["kept_cnt"], 0, 10000)
        oc = u.int_in(d["over_cnt"], 0, 10000)
        if None in (dc, bc, kc, oc) or bc > dc or kc > bc or oc > dc:
            return u.inv(tid, "bad_input")
        unbk = dc - bc
        kpct = u.div_he(kc * 100, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "unbooked_cnt": unbk,
            "kept_pct": kpct,
            "fu_on_track": unbk == 0 and oc == 0 and kpct >= 85,
        }

    def fn_render_rec_det(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rec_tot"], 1, 20000)
        do = u.int_in(d["dtl_ok"], 0, 20000)
        ao = u.int_in(d["aud_ok"], 0, 20000)
        ec = u.int_in(d["err_cnt"], 0, 20000)
        if None in (rt, do, ao, ec) or do > rt or ao > rt or ec > rt:
            return u.inv(tid, "bad_input")
        df = (rt - do) + (rt - ao) + ec
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "rec_pass": df == 0,
        }

    def fn_render_cme_trk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["req_hr"], 1, 500)
        eh = u.int_in(d["earn_hr"], 0, 500)
        er = u.int_in(d["eth_req"], 0, 100)
        et = u.int_in(d["eth_hr"], 0, 100)
        if None in (rq, eh, er, et) or er > rq or et > eh:
            return u.inv(tid, "bad_input")
        tgap = max(0, rq - eh)
        egap = max(0, er - et)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_gap_hr": tgap,
            "eth_gap_hr": egap,
            "cme_met": tgap == 0 and egap == 0,
        }

    def fn_render_id_hx18(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pt_tot"], 1, 20000)
        io = u.int_in(d["id_ok"], 0, 20000)
        ho = u.int_in(d["hx_ok"], 0, 20000)
        dm = u.int_in(d["dup_mrn"], 0, 20000)
        if None in (pt, io, ho, dm) or io > pt or ho > pt or dm > pt:
            return u.inv(tid, "bad_input")
        df = (pt - io) + (pt - ho) + dm
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "id_hx_ok": df == 0,
        }

    RENDER_FNS = {
        "onet-1837-prepare-submit-case-reports-summaries": fn_render_cas_sub,
        "onet-18379-schedule-follow-visits-monitor-patients": fn_render_fu_sched,
        "onet-18399-maintain-complete-detailed-records-patients": fn_render_rec_det,
        "onet-18406-maintain-professional-development-postgraduate-ed": fn_render_cme_trk,
        "onet-18418-document-patients-histories-identifying-data": fn_render_id_hx18,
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
