#!/usr/bin/env python3
"""Deterministic renderer for onet-18421-report-patterns-patients-health-conditions."""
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
  "onet-18421-report-patterns-patients-health-conditions": "onet-18421-report-patterns-patients-health-conditions",
  "onet-18448-document-findings-physical-examinations": "onet-18448-document-findings-physical-examinations",
  "onet-18456-write-medical-records-provide-narrative": "onet-18456-write-medical-records-provide-narrative",
  "onet-18524-write-reports-maintain-proper-documentation": "onet-18524-write-reports-maintain-proper-documentation",
  "onet-18534-perform-administrative-business-management-tasks": "onet-18534-perform-administrative-business-management-tasks",
  "onet-18545-receive-store-incoming-supplies-verify": "onet-18545-receive-store-incoming-supplies-verify",
  "onet-18674-program-monitor-cochlear-implants-fit": "onet-18674-program-monitor-cochlear-implants-fit",
  "onet-18676-conduct-direct-research-hearing-balance": "onet-18676-conduct-direct-research-hearing-balance",
  "onet-18686-monitor-patients-progress-provide-ongoing": "onet-18686-monitor-patients-progress-provide-ongoing",
  "onet-18687-measure-noise-levels-workplaces-conduct": "onet-18687-measure-noise-levels-workplaces-conduct",
  "onet-18690-maintain-patient-records-stages-initial": "onet-18690-maintain-patient-records-stages-initial",
  "onet-18696-complete-physical-checks-monitor-patients": "onet-18696-complete-physical-checks-monitor-patients",
  "onet-18698-complete-administrative-tasks-entering-orders": "onet-18698-complete-administrative-tasks-entering-orders",
  "onet-18704-receive-store-inventory-pharmaceutical-supplies": "onet-18704-receive-store-inventory-pharmaceutical-supplies",
  "onet-19183-assess-risks-benefits-treatment-termination": "onet-19183-assess-risks-benefits-treatment-termination",
  "onet-19263-calculate-corrections-refractive-errors": "onet-19263-calculate-corrections-refractive-errors",
  "onet-1952-prepare-process-medical-insurance-claim": "onet-1952-prepare-process-medical-insurance-claim",
  "onet-1955-compute-charges-medication-equipment-dispensed": "onet-1955-compute-charges-medication-equipment-dispensed",
  "onet-20121-prepare-government-organizational-reports-include": "onet-20121-prepare-government-organizational-reports-include",
  "onet-2026-record-patients-medical-history-vital": "onet-2026-record-patients-medical-history-vital"
}
REQ_FIELDS = {
  "onet-18421-report-patterns-patients-health-conditions": [
    "coh_tot",
    "cas_cur",
    "cas_prv",
    "thr_bps"
  ],
  "onet-18448-document-findings-physical-examinations": [
    "sys_tot",
    "doc_ok",
    "abn_cnt",
    "fu_log"
  ],
  "onet-18456-write-medical-records-provide-narrative": [
    "rec_tot",
    "nar_ok",
    "sig_ok",
    "late_cnt"
  ],
  "onet-18524-write-reports-maintain-proper-documentation": [
    "rpt_tot",
    "fmt_ok",
    "fil_ok",
    "aud_ok"
  ],
  "onet-18534-perform-administrative-business-management-tasks": [
    "tsk_tot",
    "done_cnt",
    "sla_hit",
    "ovr_cnt"
  ],
  "onet-18545-receive-store-incoming-supplies-verify": [
    "ord_qty",
    "rcv_qty",
    "dmg_qty",
    "temp_ok"
  ],
  "onet-18674-program-monitor-cochlear-implants-fit": [
    "el_tot",
    "el_ok",
    "imp_hi",
    "map_ok"
  ],
  "onet-18676-conduct-direct-research-hearing-balance": [
    "enr_cnt",
    "tgt_cnt",
    "drp_cnt",
    "irb_ok"
  ],
  "onet-18686-monitor-patients-progress-provide-ongoing": [
    "base_sc",
    "cur_sc",
    "goal_sc",
    "ses_cnt"
  ],
  "onet-18687-measure-noise-levels-workplaces-conduct": [
    "twa_db",
    "al_db",
    "pel_db",
    "peak_db"
  ],
  "onet-18690-maintain-patient-records-stages-initial": [
    "pt_tot",
    "init_ok",
    "mid_ok",
    "dc_ok"
  ],
  "onet-18696-complete-physical-checks-monitor-patients": [
    "req_chk",
    "done_chk",
    "abn_cnt",
    "esc_cnt"
  ],
  "onet-18698-complete-administrative-tasks-entering-orders": [
    "ord_tot",
    "ent_ok",
    "ver_ok",
    "err_cnt"
  ],
  "onet-18704-receive-store-inventory-pharmaceutical-supplies": [
    "sku_tot",
    "lot_ok",
    "exp_bad",
    "par_low"
  ],
  "onet-19183-assess-risks-benefits-treatment-termination": [
    "ben_rem",
    "rsk_cont",
    "alt_rdy",
    "cons_ok"
  ],
  "onet-19263-calculate-corrections-refractive-errors": [
    "sph_c",
    "cyl_c",
    "axis_d",
    "add_c"
  ],
  "onet-1952-prepare-process-medical-insurance-claim": [
    "chg_c",
    "allw_c",
    "copay_c",
    "ded_c"
  ],
  "onet-1955-compute-charges-medication-equipment-dispensed": [
    "med_c",
    "eq_c",
    "qty_cnt",
    "disc_c"
  ],
  "onet-20121-prepare-government-organizational-reports-include": [
    "sec_tot",
    "sec_ok",
    "att_ok",
    "days_rem"
  ],
  "onet-2026-record-patients-medical-history-vital": [
    "sys_bp",
    "dia_bp",
    "hr_bpm",
    "hx_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-18421-report-patterns-patients-health-conditions": [
    "cas_cur",
    "cas_prv",
    "coh_tot",
    "thr_bps"
  ],
  "onet-18448-document-findings-physical-examinations": [
    "abn_cnt",
    "doc_ok",
    "fu_log",
    "sys_tot"
  ],
  "onet-18456-write-medical-records-provide-narrative": [
    "late_cnt",
    "nar_ok",
    "rec_tot",
    "sig_ok"
  ],
  "onet-18524-write-reports-maintain-proper-documentation": [
    "aud_ok",
    "fil_ok",
    "fmt_ok",
    "rpt_tot"
  ],
  "onet-18534-perform-administrative-business-management-tasks": [
    "done_cnt",
    "ovr_cnt",
    "sla_hit",
    "tsk_tot"
  ],
  "onet-18545-receive-store-incoming-supplies-verify": [
    "dmg_qty",
    "ord_qty",
    "rcv_qty",
    "temp_ok"
  ],
  "onet-18674-program-monitor-cochlear-implants-fit": [
    "el_ok",
    "el_tot",
    "imp_hi",
    "map_ok"
  ],
  "onet-18676-conduct-direct-research-hearing-balance": [
    "drp_cnt",
    "enr_cnt",
    "irb_ok",
    "tgt_cnt"
  ],
  "onet-18686-monitor-patients-progress-provide-ongoing": [
    "base_sc",
    "cur_sc",
    "goal_sc",
    "ses_cnt"
  ],
  "onet-18687-measure-noise-levels-workplaces-conduct": [
    "al_db",
    "peak_db",
    "pel_db",
    "twa_db"
  ],
  "onet-18690-maintain-patient-records-stages-initial": [
    "dc_ok",
    "init_ok",
    "mid_ok",
    "pt_tot"
  ],
  "onet-18696-complete-physical-checks-monitor-patients": [
    "abn_cnt",
    "done_chk",
    "esc_cnt",
    "req_chk"
  ],
  "onet-18698-complete-administrative-tasks-entering-orders": [
    "ent_ok",
    "err_cnt",
    "ord_tot",
    "ver_ok"
  ],
  "onet-18704-receive-store-inventory-pharmaceutical-supplies": [
    "exp_bad",
    "lot_ok",
    "par_low",
    "sku_tot"
  ],
  "onet-19183-assess-risks-benefits-treatment-termination": [
    "alt_rdy",
    "ben_rem",
    "cons_ok",
    "rsk_cont"
  ],
  "onet-19263-calculate-corrections-refractive-errors": [
    "add_c",
    "axis_d",
    "cyl_c",
    "sph_c"
  ],
  "onet-1952-prepare-process-medical-insurance-claim": [
    "allw_c",
    "chg_c",
    "copay_c",
    "ded_c"
  ],
  "onet-1955-compute-charges-medication-equipment-dispensed": [
    "disc_c",
    "eq_c",
    "med_c",
    "qty_cnt"
  ],
  "onet-20121-prepare-government-organizational-reports-include": [
    "att_ok",
    "days_rem",
    "sec_ok",
    "sec_tot"
  ],
  "onet-2026-record-patients-medical-history-vital": [
    "dia_bp",
    "hr_bpm",
    "hx_ok",
    "sys_bp"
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

    def fn_render_pat_cond(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["coh_tot"], 1, 500000)
        cc = u.int_in(d["cas_cur"], 0, 500000)
        cp = u.int_in(d["cas_prv"], 0, 500000)
        tb = u.int_in(d["thr_bps"], 1, 10000)
        if None in (ct, cc, cp, tb) or cc > ct or cp > ct:
            return u.inv(tid, "bad_input")
        prev_b = u.div_he(cc * 10000, ct)
        chg = cc - cp
        return {
            "task_id": tid,
            "status": "valid",
            "prev_bps": prev_b,
            "case_delta": chg,
            "alert_flag": prev_b >= tb and chg > 0,
        }

    def fn_render_phy_exam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sys_tot"], 1, 20)
        do = u.int_in(d["doc_ok"], 0, 20)
        ac = u.int_in(d["abn_cnt"], 0, 20)
        fl = u.int_in(d["fu_log"], 0, 20)
        if None in (st, do, ac, fl) or do > st or ac > st or fl > ac:
            return u.inv(tid, "bad_input")
        ug = st - do
        uf = ac - fl
        return {
            "task_id": tid,
            "status": "valid",
            "undoc_sys": ug,
            "untracked_abn": uf,
            "exam_complete": ug == 0 and uf == 0,
        }

    def fn_render_med_narr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rec_tot"], 1, 10000)
        no = u.int_in(d["nar_ok"], 0, 10000)
        so = u.int_in(d["sig_ok"], 0, 10000)
        lc = u.int_in(d["late_cnt"], 0, 10000)
        if None in (rt, no, so, lc) or no > rt or so > rt or lc > rt:
            return u.inv(tid, "bad_input")
        df = (rt - no) + (rt - so) + lc
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "narr_pass": df == 0,
        }

    def fn_render_doc_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rpt_tot"], 1, 5000)
        fo = u.int_in(d["fmt_ok"], 0, 5000)
        lo = u.int_in(d["fil_ok"], 0, 5000)
        ao = u.int_in(d["aud_ok"], 0, 5000)
        if None in (rt, fo, lo, ao) or fo > rt or lo > rt or ao > rt:
            return u.inv(tid, "bad_input")
        gp = (rt - fo) + (rt - lo) + (rt - ao)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "doc_pass": gp == 0,
        }

    def fn_render_adm_mgmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tsk_tot"], 1, 10000)
        dn = u.int_in(d["done_cnt"], 0, 10000)
        sh = u.int_in(d["sla_hit"], 0, 10000)
        ov = u.int_in(d["ovr_cnt"], 0, 10000)
        if None in (tt, dn, sh, ov) or dn > tt or sh > dn or ov > tt - dn:
            return u.inv(tid, "bad_input")
        opn = tt - dn
        spct = u.div_he(sh * 100, tt)
        return {
            "task_id": tid,
            "status": "valid",
            "open_tasks": opn,
            "sla_pct": spct,
            "ops_healthy": ov == 0 and spct >= 90,
        }

    RENDER_FNS = {
        "onet-18421-report-patterns-patients-health-conditions": fn_render_pat_cond,
        "onet-18448-document-findings-physical-examinations": fn_render_phy_exam,
        "onet-18456-write-medical-records-provide-narrative": fn_render_med_narr,
        "onet-18524-write-reports-maintain-proper-documentation": fn_render_doc_rpt,
        "onet-18534-perform-administrative-business-management-tasks": fn_render_adm_mgmt,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_sup_rcv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oq = u.int_in(d["ord_qty"], 1, 100000)
        rq = u.int_in(d["rcv_qty"], 0, 100000)
        dq = u.int_in(d["dmg_qty"], 0, 100000)
        to = u.int_in(d["temp_ok"], 0, 1)
        if None in (oq, rq, dq, to) or dq > rq:
            return u.inv(tid, "bad_input")
        good = rq - dq
        var = good - oq
        return {
            "task_id": tid,
            "status": "valid",
            "usable_qty": good,
            "qty_var": var,
            "accept_lot": var == 0 and dq == 0 and to == 1,
        }

    def fn_render_ci_prog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["el_tot"], 1, 32)
        eo = u.int_in(d["el_ok"], 0, 32)
        ih = u.int_in(d["imp_hi"], 0, 32)
        mo = u.int_in(d["map_ok"], 0, 1)
        if None in (et, eo, ih, mo) or eo + ih > et:
            return u.inv(tid, "bad_input")
        pct = u.div_he(eo * 100, et)
        return {
            "task_id": tid,
            "status": "valid",
            "active_pct": pct,
            "fit_pass": pct >= 85 and ih == 0 and mo == 1,
        }

    def fn_render_aud_res(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["enr_cnt"], 1, 10000)
        tc = u.int_in(d["tgt_cnt"], 1, 10000)
        dc = u.int_in(d["drp_cnt"], 0, 10000)
        io = u.int_in(d["irb_ok"], 0, 1)
        if None in (ec, tc, dc, io) or dc > ec:
            return u.inv(tid, "bad_input")
        act = ec - dc
        ret = u.div_he(act * 100, ec)
        return {
            "task_id": tid,
            "status": "valid",
            "active_subj": act,
            "retain_pct": ret,
            "powered_ok": act >= tc and io == 1,
        }

    def fn_render_pt_prog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bs = u.int_in(d["base_sc"], 0, 100)
        cs = u.int_in(d["cur_sc"], 0, 100)
        gs = u.int_in(d["goal_sc"], 1, 100)
        sc = u.int_in(d["ses_cnt"], 1, 200)
        if None in (bs, cs, gs, sc):
            return u.inv(tid, "bad_input")
        gain = cs - bs
        rem = max(0, gs - cs)
        return {
            "task_id": tid,
            "status": "valid",
            "score_gain": gain,
            "goal_gap": rem,
            "goal_met": cs >= gs,
        }

    def fn_render_noi_lvl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tw = u.int_in(d["twa_db"], 30, 140)
        al = u.int_in(d["al_db"], 70, 95)
        pl = u.int_in(d["pel_db"], 75, 100)
        pk = u.int_in(d["peak_db"], 40, 160)
        if None in (tw, al, pl, pk) or pl < al:
            return u.inv(tid, "bad_input")
        hcp = tw >= al
        eng = tw >= pl or pk > 140
        return {
            "task_id": tid,
            "status": "valid",
            "pel_margin_db": pl - tw,
            "hcp_required": hcp,
            "controls_req": eng,
        }

    RENDER_FNS = {
        "onet-18545-receive-store-incoming-supplies-verify": fn_render_sup_rcv,
        "onet-18674-program-monitor-cochlear-implants-fit": fn_render_ci_prog,
        "onet-18676-conduct-direct-research-hearing-balance": fn_render_aud_res,
        "onet-18686-monitor-patients-progress-provide-ongoing": fn_render_pt_prog,
        "onet-18687-measure-noise-levels-workplaces-conduct": fn_render_noi_lvl,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_stg_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pt_tot"], 1, 5000)
        io = u.int_in(d["init_ok"], 0, 5000)
        mo = u.int_in(d["mid_ok"], 0, 5000)
        do = u.int_in(d["dc_ok"], 0, 5000)
        if None in (pt, io, mo, do) or io > pt or mo > pt or do > pt:
            return u.inv(tid, "bad_input")
        gp = (pt - io) + (pt - mo) + (pt - do)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "stages_complete": gp == 0,
        }

    def fn_render_phy_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["req_chk"], 1, 5000)
        dc = u.int_in(d["done_chk"], 0, 5000)
        ac = u.int_in(d["abn_cnt"], 0, 5000)
        ec = u.int_in(d["esc_cnt"], 0, 5000)
        if None in (rc, dc, ac, ec) or dc > rc or ac > dc or ec > ac:
            return u.inv(tid, "bad_input")
        miss_c = rc - dc
        unesc = ac - ec
        return {
            "task_id": tid,
            "status": "valid",
            "missed_chks": miss_c,
            "unescalated_abn": unesc,
            "monitor_pass": miss_c == 0 and unesc == 0,
        }

    def fn_render_ord_ent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ot = u.int_in(d["ord_tot"], 1, 20000)
        eo = u.int_in(d["ent_ok"], 0, 20000)
        vo = u.int_in(d["ver_ok"], 0, 20000)
        ec = u.int_in(d["err_cnt"], 0, 20000)
        if None in (ot, eo, vo, ec) or eo > ot or vo > eo or ec > ot:
            return u.inv(tid, "bad_input")
        df = (ot - eo) + (ot - vo) + ec
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "orders_clean": df == 0,
        }

    def fn_render_rx_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sku_tot"], 1, 10000)
        lo = u.int_in(d["lot_ok"], 0, 10000)
        eb = u.int_in(d["exp_bad"], 0, 10000)
        pl = u.int_in(d["par_low"], 0, 10000)
        if None in (st, lo, eb, pl) or lo > st or eb > st or pl > st:
            return u.inv(tid, "bad_input")
        iss = (st - lo) + eb
        return {
            "task_id": tid,
            "status": "valid",
            "safety_issues": iss,
            "reorder_needed": pl > 0,
            "inv_safe": iss == 0,
        }

    def fn_render_tx_term(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        br = u.int_in(d["ben_rem"], 0, 100)
        rc = u.int_in(d["rsk_cont"], 0, 100)
        ar = u.int_in(d["alt_rdy"], 0, 1)
        co = u.int_in(d["cons_ok"], 0, 1)
        if None in (br, rc, ar, co):
            return u.inv(tid, "bad_input")
        net = rc - br
        return {
            "task_id": tid,
            "status": "valid",
            "term_net_pts": net,
            "recommend_stop": net > 0 and ar == 1 and co == 1,
        }

    RENDER_FNS = {
        "onet-18690-maintain-patient-records-stages-initial": fn_render_stg_rec,
        "onet-18696-complete-physical-checks-monitor-patients": fn_render_phy_chk,
        "onet-18698-complete-administrative-tasks-entering-orders": fn_render_ord_ent,
        "onet-18704-receive-store-inventory-pharmaceutical-supplies": fn_render_rx_inv,
        "onet-19183-assess-risks-benefits-treatment-termination": fn_render_tx_term,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_ref_corr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["sph_c"], -2000, 2000)
        cy = u.int_in(d["cyl_c"], -1000, 1000)
        ax = u.int_in(d["axis_d"], 1, 180)
        ad = u.int_in(d["add_c"], 0, 400)
        if None in (sp, cy, ax, ad):
            return u.inv(tid, "bad_input")
        se = sp + u.div_he(cy, 2)
        t_sph = sp + cy
        t_cyl = -cy
        t_ax = ax + 90 if ax <= 90 else ax - 90
        return {
            "task_id": tid,
            "status": "valid",
            "sph_eq_c": se,
            "tr_sph_c": t_sph,
            "tr_cyl_c": t_cyl,
            "tr_axis_d": t_ax,
        }

    def fn_render_ins_clm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["chg_c"], 1, 10**8)
        al = u.int_in(d["allw_c"], 0, 10**8)
        cp = u.int_in(d["copay_c"], 0, 10**7)
        dd = u.int_in(d["ded_c"], 0, 10**7)
        if None in (ch, al, cp, dd) or al > ch:
            return u.inv(tid, "bad_input")
        wo = ch - al
        pt = min(al, cp + dd)
        pay = al - pt
        return {
            "task_id": tid,
            "status": "valid",
            "writeoff_c": wo,
            "pt_resp_c": pt,
            "plan_pay_c": pay,
        }

    def fn_render_chg_disp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["med_c"], 0, 10**7)
        ec = u.int_in(d["eq_c"], 0, 10**7)
        qc = u.int_in(d["qty_cnt"], 1, 1000)
        dc = u.int_in(d["disc_c"], 0, 10**7)
        if None in (mc, ec, qc, dc):
            return u.inv(tid, "bad_input")
        sub = (mc + ec) * qc
        if dc > sub:
            return u.inv(tid, "bad_input")
        net = sub - dc
        return {
            "task_id": tid,
            "status": "valid",
            "gross_c": sub,
            "net_due_c": net,
        }

    def fn_render_gov_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sec_tot"], 1, 200)
        so = u.int_in(d["sec_ok"], 0, 200)
        ao = u.int_in(d["att_ok"], 0, 1)
        dr = u.int_in(d["days_rem"], -90, 365)
        if None in (st, so, ao, dr) or so > st:
            return u.inv(tid, "bad_input")
        gap = st - so
        return {
            "task_id": tid,
            "status": "valid",
            "sec_gaps": gap,
            "on_time": dr >= 0,
            "ready_file": gap == 0 and ao == 1 and dr >= 0,
        }

    def fn_render_hx_vit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sb = u.int_in(d["sys_bp"], 50, 260)
        db = u.int_in(d["dia_bp"], 30, 160)
        hr = u.int_in(d["hr_bpm"], 30, 220)
        ho = u.int_in(d["hx_ok"], 0, 1)
        if None in (sb, db, hr, ho) or db >= sb:
            return u.inv(tid, "bad_input")
        pp = sb - db
        mp = db + u.div_he(pp, 3)
        return {
            "task_id": tid,
            "status": "valid",
            "pulse_p": pp,
            "map_mmhg": mp,
            "htn_flag": sb >= 140 or db >= 90,
            "intake_ok": ho == 1,
        }

    RENDER_FNS = {
        "onet-19263-calculate-corrections-refractive-errors": fn_render_ref_corr,
        "onet-1952-prepare-process-medical-insurance-claim": fn_render_ins_clm,
        "onet-1955-compute-charges-medication-equipment-dispensed": fn_render_chg_disp,
        "onet-20121-prepare-government-organizational-reports-include": fn_render_gov_rpt,
        "onet-2026-record-patients-medical-history-vital": fn_render_hx_vit,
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
