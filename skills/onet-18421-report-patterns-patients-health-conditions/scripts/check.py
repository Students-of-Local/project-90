#!/usr/bin/env python3
"""Clean-room independent verifier for onet-18421-report-patterns-patients-health-conditions."""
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

    def fn_check_pat_cond(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["coh_tot"], 1, 500000)
        c = u.int_in(d["cas_cur"], 0, 500000)
        p = u.int_in(d["cas_prv"], 0, 500000)
        t = u.int_in(d["thr_bps"], 1, 10000)
        if any(x is None for x in (n, c, p, t)) or c > n or p > n:
            return u.inv(tid, "bad_input")

        def rhe(num, den):
            k, rem = divmod(num, den)
            if 2 * rem > den or (2 * rem == den and (k & 1)):
                k += 1
            return k

        rate = rhe(c * 10000, n)
        diff = c - p
        return {
            "task_id": tid,
            "status": "valid",
            "prev_bps": rate,
            "case_delta": diff,
            "alert_flag": not (rate < t) and (diff >= 1),
        }

    def fn_check_phy_exam(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sys_tot"], 1, 20)
        o = u.int_in(d["doc_ok"], 0, 20)
        a = u.int_in(d["abn_cnt"], 0, 20)
        f = u.int_in(d["fu_log"], 0, 20)
        if any(x is None for x in (s, o, a, f)) or o > s or a > s or f > a:
            return u.inv(tid, "bad_input")
        g1 = s - o
        g2 = a - f
        return {
            "task_id": tid,
            "status": "valid",
            "undoc_sys": g1,
            "untracked_abn": g2,
            "exam_complete": not (g1 >= 1) and not (g2 >= 1),
        }

    def fn_check_med_narr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rec_tot"], 1, 10000)
        n = u.int_in(d["nar_ok"], 0, 10000)
        s = u.int_in(d["sig_ok"], 0, 10000)
        l = u.int_in(d["late_cnt"], 0, 10000)
        if any(x is None for x in (r, n, s, l)) or n > r or s > r or l > r:
            return u.inv(tid, "bad_input")
        bad = 2 * r - n - s + l
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "narr_pass": not (bad >= 1),
        }

    def fn_check_doc_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rpt_tot"], 1, 5000)
        f = u.int_in(d["fmt_ok"], 0, 5000)
        l = u.int_in(d["fil_ok"], 0, 5000)
        a = u.int_in(d["aud_ok"], 0, 5000)
        if any(x is None for x in (r, f, l, a)) or f > r or l > r or a > r:
            return u.inv(tid, "bad_input")
        tot = 3 * r - (f + l + a)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "doc_pass": not (tot >= 1),
        }

    def fn_check_adm_mgmt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tsk_tot"], 1, 10000)
        dn = u.int_in(d["done_cnt"], 0, 10000)
        s = u.int_in(d["sla_hit"], 0, 10000)
        o = u.int_in(d["ovr_cnt"], 0, 10000)
        if any(x is None for x in (t, dn, s, o)) or dn > t or s > dn or o > (t - dn):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        rem_t = t - dn
        rate = rhe(s * 100, t)
        return {
            "task_id": tid,
            "status": "valid",
            "open_tasks": rem_t,
            "sla_pct": rate,
            "ops_healthy": not (o >= 1) and not (rate < 90),
        }

    CHECK_FNS = {
        "onet-18421-report-patterns-patients-health-conditions": fn_check_pat_cond,
        "onet-18448-document-findings-physical-examinations": fn_check_phy_exam,
        "onet-18456-write-medical-records-provide-narrative": fn_check_med_narr,
        "onet-18524-write-reports-maintain-proper-documentation": fn_check_doc_rpt,
        "onet-18534-perform-administrative-business-management-tasks": fn_check_adm_mgmt,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_sup_rcv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["ord_qty"], 1, 100000)
        r = u.int_in(d["rcv_qty"], 0, 100000)
        dm = u.int_in(d["dmg_qty"], 0, 100000)
        t = u.int_in(d["temp_ok"], 0, 1)
        if any(x is None for x in (o, r, dm, t)) or dm > r:
            return u.inv(tid, "bad_input")
        net = r - dm
        diff = net - o
        return {
            "task_id": tid,
            "status": "valid",
            "usable_qty": net,
            "qty_var": diff,
            "accept_lot": (diff == 0) and not (dm >= 1) and (t > 0),
        }

    def fn_check_ci_prog(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["el_tot"], 1, 32)
        o = u.int_in(d["el_ok"], 0, 32)
        h = u.int_in(d["imp_hi"], 0, 32)
        m = u.int_in(d["map_ok"], 0, 1)
        if any(x is None for x in (t, o, h, m)) or o + h > t:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        rate = rhe(o * 100, t)
        return {
            "task_id": tid,
            "status": "valid",
            "active_pct": rate,
            "fit_pass": not (rate < 85) and not (h >= 1) and (m > 0),
        }

    def fn_check_aud_res(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["enr_cnt"], 1, 10000)
        t = u.int_in(d["tgt_cnt"], 1, 10000)
        p = u.int_in(d["drp_cnt"], 0, 10000)
        i = u.int_in(d["irb_ok"], 0, 1)
        if any(x is None for x in (e, t, p, i)) or p > e:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        kept = e - p
        rate = rhe(kept * 100, e)
        return {
            "task_id": tid,
            "status": "valid",
            "active_subj": kept,
            "retain_pct": rate,
            "powered_ok": not (kept < t) and (i > 0),
        }

    def fn_check_pt_prog(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_sc"], 0, 100)
        c = u.int_in(d["cur_sc"], 0, 100)
        g = u.int_in(d["goal_sc"], 1, 100)
        s = u.int_in(d["ses_cnt"], 1, 200)
        if any(x is None for x in (b, c, g, s)):
            return u.inv(tid, "bad_input")
        diff = c - b
        left = g - c if g > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "score_gain": diff,
            "goal_gap": left,
            "goal_met": not (c < g),
        }

    def fn_check_noi_lvl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["twa_db"], 30, 140)
        a = u.int_in(d["al_db"], 70, 95)
        p = u.int_in(d["pel_db"], 75, 100)
        k = u.int_in(d["peak_db"], 40, 160)
        if any(x is None for x in (t, a, p, k)) or p < a:
            return u.inv(tid, "bad_input")
        mar = p - t
        prog = not (t < a)
        ctrl = not (t < p) or (k >= 141)
        return {
            "task_id": tid,
            "status": "valid",
            "pel_margin_db": mar,
            "hcp_required": prog,
            "controls_req": ctrl,
        }

    CHECK_FNS = {
        "onet-18545-receive-store-incoming-supplies-verify": fn_check_sup_rcv,
        "onet-18674-program-monitor-cochlear-implants-fit": fn_check_ci_prog,
        "onet-18676-conduct-direct-research-hearing-balance": fn_check_aud_res,
        "onet-18686-monitor-patients-progress-provide-ongoing": fn_check_pt_prog,
        "onet-18687-measure-noise-levels-workplaces-conduct": fn_check_noi_lvl,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_stg_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pt_tot"], 1, 5000)
        i = u.int_in(d["init_ok"], 0, 5000)
        m = u.int_in(d["mid_ok"], 0, 5000)
        c = u.int_in(d["dc_ok"], 0, 5000)
        if any(x is None for x in (p, i, m, c)) or i > p or m > p or c > p:
            return u.inv(tid, "bad_input")
        tot = 3 * p - (i + m + c)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "stages_complete": not (tot >= 1),
        }

    def fn_check_phy_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_chk"], 1, 5000)
        dn = u.int_in(d["done_chk"], 0, 5000)
        a = u.int_in(d["abn_cnt"], 0, 5000)
        e = u.int_in(d["esc_cnt"], 0, 5000)
        if any(x is None for x in (r, dn, a, e)) or dn > r or a > dn or e > a:
            return u.inv(tid, "bad_input")
        g1 = r - dn
        g2 = a - e
        return {
            "task_id": tid,
            "status": "valid",
            "missed_chks": g1,
            "unescalated_abn": g2,
            "monitor_pass": not (g1 >= 1) and not (g2 >= 1),
        }

    def fn_check_ord_ent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["ord_tot"], 1, 20000)
        e = u.int_in(d["ent_ok"], 0, 20000)
        v = u.int_in(d["ver_ok"], 0, 20000)
        b = u.int_in(d["err_cnt"], 0, 20000)
        if any(x is None for x in (o, e, v, b)) or e > o or v > e or b > o:
            return u.inv(tid, "bad_input")
        tot = 2 * o - e - v + b
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": tot,
            "orders_clean": not (tot >= 1),
        }

    def fn_check_rx_inv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sku_tot"], 1, 10000)
        l = u.int_in(d["lot_ok"], 0, 10000)
        e = u.int_in(d["exp_bad"], 0, 10000)
        p = u.int_in(d["par_low"], 0, 10000)
        if any(x is None for x in (s, l, e, p)) or l > s or e > s or p > s:
            return u.inv(tid, "bad_input")
        bad = s - l + e
        return {
            "task_id": tid,
            "status": "valid",
            "safety_issues": bad,
            "reorder_needed": not (p <= 0),
            "inv_safe": not (bad >= 1),
        }

    def fn_check_tx_term(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["ben_rem"], 0, 100)
        r = u.int_in(d["rsk_cont"], 0, 100)
        a = u.int_in(d["alt_rdy"], 0, 1)
        c = u.int_in(d["cons_ok"], 0, 1)
        if any(x is None for x in (b, r, a, c)):
            return u.inv(tid, "bad_input")
        delta = r - b
        return {
            "task_id": tid,
            "status": "valid",
            "term_net_pts": delta,
            "recommend_stop": (delta >= 1) and (a > 0) and (c > 0),
        }

    CHECK_FNS = {
        "onet-18690-maintain-patient-records-stages-initial": fn_check_stg_rec,
        "onet-18696-complete-physical-checks-monitor-patients": fn_check_phy_chk,
        "onet-18698-complete-administrative-tasks-entering-orders": fn_check_ord_ent,
        "onet-18704-receive-store-inventory-pharmaceutical-supplies": fn_check_rx_inv,
        "onet-19183-assess-risks-benefits-treatment-termination": fn_check_tx_term,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_ref_corr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sph_c"], -2000, 2000)
        c = u.int_in(d["cyl_c"], -1000, 1000)
        a = u.int_in(d["axis_d"], 1, 180)
        p = u.int_in(d["add_c"], 0, 400)
        if any(x is None for x in (s, c, a, p)):
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            if n < 0:
                return -rhe(-n, q)
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        eq = s + rhe(c, 2)
        ns = s + c
        ncyl = -c
        nax = a - 90 if a > 90 else a + 90
        return {
            "task_id": tid,
            "status": "valid",
            "sph_eq_c": eq,
            "tr_sph_c": ns,
            "tr_cyl_c": ncyl,
            "tr_axis_d": nax,
        }

    def fn_check_ins_clm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["chg_c"], 1, 10**8)
        a = u.int_in(d["allw_c"], 0, 10**8)
        p = u.int_in(d["copay_c"], 0, 10**7)
        de = u.int_in(d["ded_c"], 0, 10**7)
        if any(x is None for x in (c, a, p, de)) or a > c:
            return u.inv(tid, "bad_input")
        adj = c - a
        raw = p + de
        pat = a if raw > a else raw
        ins = a - pat
        return {
            "task_id": tid,
            "status": "valid",
            "writeoff_c": adj,
            "pt_resp_c": pat,
            "plan_pay_c": ins,
        }

    def fn_check_chg_disp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["med_c"], 0, 10**7)
        e = u.int_in(d["eq_c"], 0, 10**7)
        q = u.int_in(d["qty_cnt"], 1, 1000)
        ds = u.int_in(d["disc_c"], 0, 10**7)
        if any(x is None for x in (m, e, q, ds)):
            return u.inv(tid, "bad_input")
        tot = q * m + q * e
        if ds > tot:
            return u.inv(tid, "bad_input")
        due = tot - ds
        return {
            "task_id": tid,
            "status": "valid",
            "gross_c": tot,
            "net_due_c": due,
        }

    def fn_check_gov_rpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sec_tot"], 1, 200)
        o = u.int_in(d["sec_ok"], 0, 200)
        a = u.int_in(d["att_ok"], 0, 1)
        r = u.int_in(d["days_rem"], -90, 365)
        if any(x is None for x in (s, o, a, r)) or o > s:
            return u.inv(tid, "bad_input")
        miss_s = s - o
        timely = not (r < 0)
        return {
            "task_id": tid,
            "status": "valid",
            "sec_gaps": miss_s,
            "on_time": timely,
            "ready_file": not (miss_s >= 1) and (a > 0) and timely,
        }

    def fn_check_hx_vit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sys_bp"], 50, 260)
        b = u.int_in(d["dia_bp"], 30, 160)
        h = u.int_in(d["hr_bpm"], 30, 220)
        o = u.int_in(d["hx_ok"], 0, 1)
        if any(x is None for x in (s, b, h, o)) or b >= s:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        dif = s - b
        mean_p = rhe(s + 2 * b, 3)
        hi_bp = not (s < 140) or not (b < 90)
        return {
            "task_id": tid,
            "status": "valid",
            "pulse_p": dif,
            "map_mmhg": mean_p,
            "htn_flag": hi_bp,
            "intake_ok": o > 0,
        }

    CHECK_FNS = {
        "onet-19263-calculate-corrections-refractive-errors": fn_check_ref_corr,
        "onet-1952-prepare-process-medical-insurance-claim": fn_check_ins_clm,
        "onet-1955-compute-charges-medication-equipment-dispensed": fn_check_chg_disp,
        "onet-20121-prepare-government-organizational-reports-include": fn_check_gov_rpt,
        "onet-2026-record-patients-medical-history-vital": fn_check_hx_vit,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Report patterns of patients' health conditions, such as disease status and births, to public health agencies": "onet-18421-report-patterns-patients-health-conditions",
  "Document findings of physical examinations": "onet-18448-document-findings-physical-examinations",
  "Write information in medical records or provide narrative summaries to communicate patient information": "onet-18456-write-medical-records-provide-narrative",
  "Write reports and maintain proper documentation of information": "onet-18524-write-reports-maintain-proper-documentation",
  "Perform administrative or business management tasks": "onet-18534-perform-administrative-business-management-tasks",
  "Receive and store incoming supplies, verify quantities against invoices": "onet-18545-receive-store-incoming-supplies-verify",
  "Program and monitor cochlear implants to fit the needs of patients": "onet-18674-program-monitor-cochlear-implants-fit",
  "Conduct or direct research on hearing or balance topics and report findings to help": "onet-18676-conduct-direct-research-hearing-balance",
  "Monitor patients' progress and provide ongoing observation of hearing or balance status": "onet-18686-monitor-patients-progress-provide-ongoing",
  "Measure noise levels in workplaces and conduct hearing conservation programs in industry, military, schools": "onet-18687-measure-noise-levels-workplaces-conduct",
  "Maintain patient records at all stages, including initial and subsequent evaluation and treatment activities": "onet-18690-maintain-patient-records-stages-initial",
  "Complete physical checks and monitor patients to detect unusual or harmful behavior and report observations": "onet-18696-complete-physical-checks-monitor-patients",
  "Complete administrative tasks": "onet-18698-complete-administrative-tasks-entering-orders",
  "Receive, store, and inventory pharmaceutical supplies or medications, check for out-of-date medications": "onet-18704-receive-store-inventory-pharmaceutical-supplies",
  "Assess the risks and benefits of treatment termination for clients": "onet-19183-assess-risks-benefits-treatment-termination",
  "Calculate corrections for refractive errors": "onet-19263-calculate-corrections-refractive-errors",
  "Prepare and process medical insurance claim forms and records": "onet-1952-prepare-process-medical-insurance-claim",
  "Compute charges for medication or equipment dispensed to hospital patients and enter data in computer": "onet-1955-compute-charges-medication-equipment-dispensed",
  "Prepare government or organizational reports which include birth, death, and disease statistics": "onet-20121-prepare-government-organizational-reports-include",
  "Record patients' medical history, vital statistics, or information such as test results in medical records": "onet-2026-record-patients-medical-history-vital"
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
