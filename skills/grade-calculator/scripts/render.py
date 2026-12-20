#!/usr/bin/env python3
"""Deterministic renderer for grade-calculator."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "grade-calculator": "grade-calculator",
  "onet-10956-evaluate-grade-examinations-assignments-papers": "onet-10956-evaluate-grade-examinations-assignments-papers",
  "onet-10961-notify-instructors-errors-problems-assignments": "onet-10961-notify-instructors-errors-problems-assignments",
  "onet-10979-collect-evaluate-data-community-program": "onet-10979-collect-evaluate-data-community-program",
  "onet-10980-maintain-records-services-provided-effects": "onet-10980-maintain-records-services-provided-effects",
  "onet-10981-schedule-make-regular-visits-farmers": "onet-10981-schedule-make-regular-visits-farmers",
  "onet-10985-conduct-agricultural-research-analyze-data": "onet-10985-conduct-agricultural-research-analyze-data",
  "onet-17020-schedule-tutoring-appointments-students-parents": "onet-17020-schedule-tutoring-appointments-students-parents",
  "onet-17021-research-recommend-textbooks-software-equipment": "onet-17021-research-recommend-textbooks-software-equipment",
  "onet-17026-review-class-material-students-discussing": "onet-17026-review-class-material-students-discussing",
  "onet-17029-maintain-records-students-assessment-results": "onet-17029-maintain-records-students-assessment-results",
  "onet-19093-maintain-accurate-complete-student-records": "onet-19093-maintain-accurate-complete-student-records",
  "onet-19097-prepare-reports-students-required-administration": "onet-19097-prepare-reports-students-required-administration",
  "onet-20061-prepare-laboratory-course-syllabi-homework": "onet-20061-prepare-laboratory-course-syllabi-homework",
  "onet-20241-select-store-order-issue-inventory": "onet-20241-select-store-order-issue-inventory",
  "onet-21063-develop-write-individualized-education-programs": "onet-21063-develop-write-individualized-education-programs",
  "onet-21110-develop-department-course-schedules": "onet-21110-develop-department-course-schedules",
  "onet-21131-write-letters-recommendation-students": "onet-21131-write-letters-recommendation-students",
  "onet-22351-prepare-assignments-teacher-volunteers": "onet-22351-prepare-assignments-teacher-volunteers",
  "onet-22393-distribute-collect-tests-homework-assignments": "onet-22393-distribute-collect-tests-homework-assignments"
}
REQ_FIELDS = {
  "grade-calculator": [
    "hw_pct",
    "exm_pct",
    "hw_wt",
    "pass_pt"
  ],
  "onet-10956-evaluate-grade-examinations-assignments-papers": [
    "subs_n",
    "grd_n",
    "late_n",
    "min_bps"
  ],
  "onet-10961-notify-instructors-errors-problems-assignments": [
    "asgs_n",
    "err_n",
    "sent_n",
    "sla_hr"
  ],
  "onet-10979-collect-evaluate-data-community-program": [
    "surv_n",
    "resp_n",
    "need_n",
    "min_bps"
  ],
  "onet-10980-maintain-records-services-provided-effects": [
    "sess_n",
    "imp_n",
    "log_ok",
    "min_bps"
  ],
  "onet-10981-schedule-make-regular-visits-farmers": [
    "farms_n",
    "done_n",
    "miles_n",
    "cap_mi"
  ],
  "onet-10985-conduct-agricultural-research-analyze-data": [
    "plots_n",
    "ctrl_kg",
    "trt_kg",
    "min_bps"
  ],
  "onet-17020-schedule-tutoring-appointments-students-parents": [
    "slots_n",
    "book_n",
    "conf_n",
    "cap_n"
  ],
  "onet-17021-research-recommend-textbooks-software-equipment": [
    "items_n",
    "unit_c",
    "budg_c",
    "align_n"
  ],
  "onet-17026-review-class-material-students-discussing": [
    "probs_n",
    "solv_n",
    "mins_n",
    "min_bps"
  ],
  "onet-17029-maintain-records-students-assessment-results": [
    "stud_n",
    "prof_n",
    "fb_n",
    "min_bps"
  ],
  "onet-19093-maintain-accurate-complete-student-records": [
    "recs_n",
    "comp_n",
    "err_n",
    "max_err"
  ],
  "onet-19097-prepare-reports-students-required-administration": [
    "rpts_n",
    "on_tm",
    "late_n",
    "min_bps"
  ],
  "onet-20061-prepare-laboratory-course-syllabi-homework": [
    "labs_n",
    "kits_n",
    "std_n",
    "per_kit"
  ],
  "onet-20241-select-store-order-issue-inventory": [
    "on_hnd",
    "iss_n",
    "ord_n",
    "par_n"
  ],
  "onet-21063-develop-write-individualized-education-programs": [
    "goals_n",
    "met_n",
    "rev_d",
    "lim_d"
  ],
  "onet-21110-develop-department-course-schedules": [
    "secs_n",
    "rooms_n",
    "cfl_n",
    "cap_sec"
  ],
  "onet-21131-write-letters-recommendation-students": [
    "reqs_n",
    "sent_n",
    "due_d",
    "min_bps"
  ],
  "onet-22351-prepare-assignments-teacher-volunteers": [
    "vols_n",
    "tasks_n",
    "hrs_tot",
    "max_hr"
  ],
  "onet-22393-distribute-collect-tests-homework-assignments": [
    "dist_n",
    "coll_n",
    "abs_n",
    "min_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "grade-calculator": [
    "exm_pct",
    "hw_pct",
    "hw_wt",
    "pass_pt"
  ],
  "onet-10956-evaluate-grade-examinations-assignments-papers": [
    "grd_n",
    "late_n",
    "min_bps",
    "subs_n"
  ],
  "onet-10961-notify-instructors-errors-problems-assignments": [
    "asgs_n",
    "err_n",
    "sent_n",
    "sla_hr"
  ],
  "onet-10979-collect-evaluate-data-community-program": [
    "min_bps",
    "need_n",
    "resp_n",
    "surv_n"
  ],
  "onet-10980-maintain-records-services-provided-effects": [
    "imp_n",
    "log_ok",
    "min_bps",
    "sess_n"
  ],
  "onet-10981-schedule-make-regular-visits-farmers": [
    "cap_mi",
    "done_n",
    "farms_n",
    "miles_n"
  ],
  "onet-10985-conduct-agricultural-research-analyze-data": [
    "ctrl_kg",
    "min_bps",
    "plots_n",
    "trt_kg"
  ],
  "onet-17020-schedule-tutoring-appointments-students-parents": [
    "book_n",
    "cap_n",
    "conf_n",
    "slots_n"
  ],
  "onet-17021-research-recommend-textbooks-software-equipment": [
    "align_n",
    "budg_c",
    "items_n",
    "unit_c"
  ],
  "onet-17026-review-class-material-students-discussing": [
    "min_bps",
    "mins_n",
    "probs_n",
    "solv_n"
  ],
  "onet-17029-maintain-records-students-assessment-results": [
    "fb_n",
    "min_bps",
    "prof_n",
    "stud_n"
  ],
  "onet-19093-maintain-accurate-complete-student-records": [
    "comp_n",
    "err_n",
    "max_err",
    "recs_n"
  ],
  "onet-19097-prepare-reports-students-required-administration": [
    "late_n",
    "min_bps",
    "on_tm",
    "rpts_n"
  ],
  "onet-20061-prepare-laboratory-course-syllabi-homework": [
    "kits_n",
    "labs_n",
    "per_kit",
    "std_n"
  ],
  "onet-20241-select-store-order-issue-inventory": [
    "iss_n",
    "on_hnd",
    "ord_n",
    "par_n"
  ],
  "onet-21063-develop-write-individualized-education-programs": [
    "goals_n",
    "lim_d",
    "met_n",
    "rev_d"
  ],
  "onet-21110-develop-department-course-schedules": [
    "cap_sec",
    "cfl_n",
    "rooms_n",
    "secs_n"
  ],
  "onet-21131-write-letters-recommendation-students": [
    "due_d",
    "min_bps",
    "reqs_n",
    "sent_n"
  ],
  "onet-22351-prepare-assignments-teacher-volunteers": [
    "hrs_tot",
    "max_hr",
    "tasks_n",
    "vols_n"
  ],
  "onet-22393-distribute-collect-tests-homework-assignments": [
    "abs_n",
    "coll_n",
    "dist_n",
    "min_bps"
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

    def fn_render_grd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hw = u.int_in(d["hw_pct"], 0, 100)
        ex = u.int_in(d["exm_pct"], 0, 100)
        wt = u.int_in(d["hw_wt"], 1, 99)
        ps = u.int_in(d["pass_pt"], 40, 95)
        if None in (hw, ex, wt, ps):
            return u.inv(tid, "bad_input")
        ew = 100 - wt
        num = hw * wt + ex * ew
        fin = u.div_he(num, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "exm_wt": ew,
            "final_pct": fin,
            "passed": fin >= ps,
        }

    def fn_render_exg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sb = u.int_in(d["subs_n"], 1, 10000)
        gr = u.int_in(d["grd_n"], 0, 10000)
        lt = u.int_in(d["late_n"], 0, 10000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (sb, gr, lt, mb) or gr > sb or lt > sb:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(gr * 10000, sb)
        rem = sb - gr
        return {
            "task_id": tid,
            "status": "valid",
            "grade_bps": gbps,
            "pend_n": rem,
            "batch_done": gbps >= mb and rem == 0,
        }

    def fn_render_enf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ag = u.int_in(d["asgs_n"], 1, 5000)
        er = u.int_in(d["err_n"], 0, 5000)
        sn = u.int_in(d["sent_n"], 0, 5000)
        sl = u.int_in(d["sla_hr"], 1, 168)
        if None in (ag, er, sn, sl) or er > ag or sn > er:
            return u.inv(tid, "bad_input")
        unsent = er - sn
        ebps = u.div_he(er * 10000, ag)
        return {
            "task_id": tid,
            "status": "valid",
            "unsent_n": unsent,
            "err_bps": ebps,
            "all_sent": unsent == 0,
        }

    def fn_render_cmn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sv = u.int_in(d["surv_n"], 1, 50000)
        rs = u.int_in(d["resp_n"], 1, 50000)
        nd = u.int_in(d["need_n"], 0, 50000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (sv, rs, nd, mb) or rs > sv or nd > rs:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rs * 10000, sv)
        nbps = u.div_he(nd * 10000, rs)
        return {
            "task_id": tid,
            "status": "valid",
            "resp_bps": rbps,
            "need_bps": nbps,
            "launch_ok": rbps >= mb and nbps >= 5000,
        }

    def fn_render_svr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ss = u.int_in(d["sess_n"], 1, 20000)
        im = u.int_in(d["imp_n"], 0, 20000)
        lg = u.int_in(d["log_ok"], 0, 20000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (ss, im, lg, mb) or im > ss or lg > ss:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(im * 10000, ss)
        lbps = u.div_he(lg * 10000, ss)
        return {
            "task_id": tid,
            "status": "valid",
            "imp_bps": ibps,
            "log_bps": lbps,
            "eff_ok": ibps >= mb and lg == ss,
        }

    RENDER_FNS = {
        "grade-calculator": fn_render_grd,
        "onet-10956-evaluate-grade-examinations-assignments-papers": fn_render_exg,
        "onet-10961-notify-instructors-errors-problems-assignments": fn_render_enf,
        "onet-10979-collect-evaluate-data-community-program": fn_render_cmn,
        "onet-10980-maintain-records-services-provided-effects": fn_render_svr,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_frv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fm = u.int_in(d["farms_n"], 1, 5000)
        dn = u.int_in(d["done_n"], 0, 5000)
        ml = u.int_in(d["miles_n"], 0, 500000)
        cm = u.int_in(d["cap_mi"], 1, 500000)
        if None in (fm, dn, ml, cm) or dn > fm:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(dn * 10000, fm)
        rem = fm - dn
        return {
            "task_id": tid,
            "status": "valid",
            "visit_bps": vbps,
            "left_n": rem,
            "plan_ok": rem == 0 and ml <= cm,
        }

    def fn_render_agr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pl = u.int_in(d["plots_n"], 1, 5000)
        ct = u.int_in(d["ctrl_kg"], 1, 10**6)
        tr = u.int_in(d["trt_kg"], 1, 10**6)
        mb = u.int_in(d["min_bps"], 50, 50000)
        if None in (pl, ct, tr, mb):
            return u.inv(tid, "bad_input")
        gain = tr - ct
        gbps = u.div_he(gain * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "gain_kg": gain,
            "gain_bps": gbps,
            "sig_lift": gbps >= mb,
        }

    def fn_render_tut(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["slots_n"], 1, 5000)
        bk = u.int_in(d["book_n"], 0, 5000)
        cf = u.int_in(d["conf_n"], 0, 5000)
        cp = u.int_in(d["cap_n"], 1, 5000)
        if None in (sl, bk, cf, cp) or bk > sl or cf > bk:
            return u.inv(tid, "bad_input")
        open_n = sl - bk
        cbps = u.div_he(cf * 10000, bk) if bk > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "open_n": open_n,
            "conf_bps": cbps,
            "within_cap": bk <= cp,
        }

    def fn_render_txr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items_n"], 1, 2000)
        uc = u.int_in(d["unit_c"], 100, 10**6)
        bg = u.int_in(d["budg_c"], 100, 10**9)
        al = u.int_in(d["align_n"], 0, 2000)
        if None in (it, uc, bg, al) or al > it:
            return u.inv(tid, "bad_input")
        tot = it * uc
        abps = u.div_he(al * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_c": tot,
            "align_bps": abps,
            "rec_ok": tot <= bg and al == it,
        }

    def fn_render_clr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["probs_n"], 1, 2000)
        sv = u.int_in(d["solv_n"], 0, 2000)
        mn = u.int_in(d["mins_n"], 1, 1440)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (pr, sv, mn, mb) or sv > pr:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sv * 10000, pr)
        pace = u.div_he(mn * 60, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "solv_bps": sbps,
            "sec_prob": pace,
            "rev_pass": sbps >= mb,
        }

    RENDER_FNS = {
        "onet-10981-schedule-make-regular-visits-farmers": fn_render_frv,
        "onet-10985-conduct-agricultural-research-analyze-data": fn_render_agr,
        "onet-17020-schedule-tutoring-appointments-students-parents": fn_render_tut,
        "onet-17021-research-recommend-textbooks-software-equipment": fn_render_txr,
        "onet-17026-review-class-material-students-discussing": fn_render_clr,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_asm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stud_n"], 1, 20000)
        pr = u.int_in(d["prof_n"], 0, 20000)
        fb = u.int_in(d["fb_n"], 0, 20000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (st, pr, fb, mb) or pr > st or fb > st:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pr * 10000, st)
        fbps = u.div_he(fb * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "prof_bps": pbps,
            "fb_bps": fbps,
            "goal_met": pbps >= mb and fb == st,
        }

    def fn_render_stu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["recs_n"], 1, 50000)
        cm = u.int_in(d["comp_n"], 0, 50000)
        er = u.int_in(d["err_n"], 0, 50000)
        me = u.int_in(d["max_err"], 0, 5000)
        if None in (rc, cm, er, me) or cm > rc or er > rc:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cm * 10000, rc)
        inc = rc - cm
        return {
            "task_id": tid,
            "status": "valid",
            "comp_bps": cbps,
            "incomp_n": inc,
            "audit_ok": inc == 0 and er <= me,
        }

    def fn_render_adr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rp = u.int_in(d["rpts_n"], 1, 5000)
        ot = u.int_in(d["on_tm"], 0, 5000)
        lt = u.int_in(d["late_n"], 0, 5000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (rp, ot, lt, mb) or ot + lt > rp:
            return u.inv(tid, "bad_input")
        obps = u.div_he(ot * 10000, rp)
        pend = rp - ot - lt
        return {
            "task_id": tid,
            "status": "valid",
            "ontime_bps": obps,
            "open_rpts": pend,
            "sla_met": obps >= mb and pend == 0,
        }

    def fn_render_lbm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lb = u.int_in(d["labs_n"], 1, 200)
        kt = u.int_in(d["kits_n"], 0, 5000)
        st = u.int_in(d["std_n"], 1, 5000)
        pk = u.int_in(d["per_kit"], 1, 20)
        if None in (lb, kt, st, pk):
            return u.inv(tid, "bad_input")
        need = (st + pk - 1) // pk
        tot = need * lb
        short = max(0, tot - kt)
        return {
            "task_id": tid,
            "status": "valid",
            "req_kits": tot,
            "short_kits": short,
            "lab_ready": short == 0,
        }

    def fn_render_cli(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oh = u.int_in(d["on_hnd"], 0, 50000)
        is_n = u.int_in(d["iss_n"], 0, 50000)
        od = u.int_in(d["ord_n"], 0, 50000)
        pr = u.int_in(d["par_n"], 1, 50000)
        if None in (oh, is_n, od, pr) or is_n > oh:
            return u.inv(tid, "bad_input")
        net = oh - is_n + od
        buy = max(0, pr - net)
        return {
            "task_id": tid,
            "status": "valid",
            "proj_qty": net,
            "order_qty": buy,
            "reorder": buy > 0,
        }

    RENDER_FNS = {
        "onet-17029-maintain-records-students-assessment-results": fn_render_asm,
        "onet-19093-maintain-accurate-complete-student-records": fn_render_stu,
        "onet-19097-prepare-reports-students-required-administration": fn_render_adr,
        "onet-20061-prepare-laboratory-course-syllabi-homework": fn_render_lbm,
        "onet-20241-select-store-order-issue-inventory": fn_render_cli,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_iep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gl = u.int_in(d["goals_n"], 1, 500)
        mt = u.int_in(d["met_n"], 0, 500)
        rv = u.int_in(d["rev_d"], 0, 1000)
        lm = u.int_in(d["lim_d"], 30, 730)
        if None in (gl, mt, rv, lm) or mt > gl:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mt * 10000, gl)
        left = lm - rv
        return {
            "task_id": tid,
            "status": "valid",
            "met_bps": mbps,
            "days_left": left,
            "in_comp": left >= 0,
        }

    def fn_render_dps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["secs_n"], 1, 2000)
        rm = u.int_in(d["rooms_n"], 1, 1000)
        cf = u.int_in(d["cfl_n"], 0, 2000)
        cp = u.int_in(d["cap_sec"], 1, 50)
        if None in (sc, rm, cf, cp) or cf > sc:
            return u.inv(tid, "bad_input")
        cap = rm * cp
        ubps = u.div_he(sc * 10000, cap)
        return {
            "task_id": tid,
            "status": "valid",
            "cap_tot": cap,
            "util_bps": ubps,
            "sched_ok": cf == 0 and sc <= cap,
        }

    def fn_render_rcl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs_n"], 1, 2000)
        sn = u.int_in(d["sent_n"], 0, 2000)
        dd = u.int_in(d["due_d"], 0, 365)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (rq, sn, dd, mb) or sn > rq:
            return u.inv(tid, "bad_input")
        rem = rq - sn
        sbps = u.div_he(sn * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_ltrs": rem,
            "sent_bps": sbps,
            "on_track": sbps >= mb or dd >= 7,
        }

    def fn_render_vol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vl = u.int_in(d["vols_n"], 1, 1000)
        tk = u.int_in(d["tasks_n"], 1, 10000)
        hr = u.int_in(d["hrs_tot"], 1, 50000)
        mh = u.int_in(d["max_hr"], 1, 200)
        if None in (vl, tk, hr, mh):
            return u.inv(tid, "bad_input")
        avg = u.div_he(hr * 10, vl)
        tpv = u.div_he(tk * 10, vl)
        return {
            "task_id": tid,
            "status": "valid",
            "hrs_x10": avg,
            "tsk_x10": tpv,
            "load_ok": avg <= mh * 10,
        }

    def fn_render_hwc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["dist_n"], 1, 10000)
        cl = u.int_in(d["coll_n"], 0, 10000)
        ab = u.int_in(d["abs_n"], 0, 10000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (ds, cl, ab, mb) or cl + ab > ds or ds == ab:
            return u.inv(tid, "bad_input")
        exp = ds - ab
        cbps = u.div_he(cl * 10000, exp)
        return {
            "task_id": tid,
            "status": "valid",
            "exp_n": exp,
            "coll_bps": cbps,
            "all_in": cl == exp and cbps >= mb,
        }

    RENDER_FNS = {
        "onet-21063-develop-write-individualized-education-programs": fn_render_iep,
        "onet-21110-develop-department-course-schedules": fn_render_dps,
        "onet-21131-write-letters-recommendation-students": fn_render_rcl,
        "onet-22351-prepare-assignments-teacher-volunteers": fn_render_vol,
        "onet-22393-distribute-collect-tests-homework-assignments": fn_render_hwc,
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
