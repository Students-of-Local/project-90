#!/usr/bin/env python3
"""Deterministic renderer for onet-22438-analyze-performance-data-effectiveness-instructio."""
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
  "onet-22438-analyze-performance-data-effectiveness-instructio": "onet-22438-analyze-performance-data-effectiveness-instructio",
  "onet-22445-develop-master-course-documentation-manuals": "onet-22445-develop-master-course-documentation-manuals",
  "onet-5731-evaluate-grade-students-performed-design": "onet-5731-evaluate-grade-students-performed-design",
  "onet-5886-prepare-submit-required-reports-instruction": "onet-5886-prepare-submit-required-reports-instruction",
  "onet-6188-compile-bibliographies-specialized-outside-reading": "onet-6188-compile-bibliographies-specialized-outside-reading",
  "onet-6216-compile-administer-grade-examinations-assign": "onet-6216-compile-administer-grade-examinations-assign",
  "onet-6311-evaluate-grade-students-class-assignments": "onet-6311-evaluate-grade-students-class-assignments",
  "onet-6335-prepare-course-syllabi-homework-assignments": "onet-6335-prepare-course-syllabi-homework-assignments",
  "onet-6337-maintain-student-attendance-records-grades": "onet-6337-maintain-student-attendance-records-grades",
  "onet-6449-prepare-reports-maintain-records-student": "onet-6449-prepare-reports-maintain-records-student",
  "onet-6457-develop-teaching-aids-instructional-software": "onet-6457-develop-teaching-aids-instructional-software",
  "onet-6509-prepare-implement-remedial-programs-students": "onet-6509-prepare-implement-remedial-programs-students",
  "onet-6542-assign-grade-class-homework": "onet-6542-assign-grade-class-homework",
  "onet-6576-prepare-administer-grade-tests-assignments": "onet-6576-prepare-administer-grade-tests-assignments",
  "onet-6784-maintain-accurate-complete-student-records": "onet-6784-maintain-accurate-complete-student-records",
  "onet-6867-interpret-enforce-provisions-state-education": "onet-6867-interpret-enforce-provisions-state-education",
  "onet-6873-prepare-grant-proposals-budgets-program": "onet-6873-prepare-grant-proposals-budgets-program",
  "onet-6875-update-content-educational-programs-students": "onet-6875-update-content-educational-programs-students",
  "onet-6878-prepare-approve-manuals-guidelines-reports": "onet-6878-prepare-approve-manuals-guidelines-reports",
  "onet-8675-prepare-instructional-program-objectives-outlines": "onet-8675-prepare-instructional-program-objectives-outlines"
}
REQ_FIELDS = {
  "onet-22438-analyze-performance-data-effectiveness-instructio": [
    "pre_sc",
    "post_sc",
    "coht_n",
    "min_lft"
  ],
  "onet-22445-develop-master-course-documentation-manuals": [
    "mods_n",
    "std_ok",
    "rev_n",
    "min_bps"
  ],
  "onet-5731-evaluate-grade-students-performed-design": [
    "crit_n",
    "pts_got",
    "pts_max",
    "pass_bp"
  ],
  "onet-5886-prepare-submit-required-reports-instruction": [
    "req_n",
    "sub_n",
    "app_n",
    "min_bps"
  ],
  "onet-6188-compile-bibliographies-specialized-outside-reading": [
    "src_n",
    "peer_n",
    "rec_n",
    "min_src"
  ],
  "onet-6216-compile-administer-grade-examinations-assign": [
    "exms_n",
    "seat_n",
    "grd_n",
    "del_n"
  ],
  "onet-6311-evaluate-grade-students-class-assignments": [
    "pprs_n",
    "avg_pt",
    "pass_n",
    "min_bps"
  ],
  "onet-6335-prepare-course-syllabi-homework-assignments": [
    "wks_n",
    "hw_n",
    "hnd_n",
    "min_wk"
  ],
  "onet-6337-maintain-student-attendance-records-grades": [
    "days_n",
    "pres_n",
    "exc_n",
    "min_bps"
  ],
  "onet-6449-prepare-reports-maintain-records-student": [
    "trns_n",
    "cert_n",
    "hrs_n",
    "min_hr"
  ],
  "onet-6457-develop-teaching-aids-instructional-software": [
    "aids_n",
    "a11y_ok",
    "unit_n",
    "min_bps"
  ],
  "onet-6509-prepare-implement-remedial-programs-students": [
    "enr_n",
    "exit_n",
    "wks_n",
    "min_bps"
  ],
  "onet-6542-assign-grade-class-homework": [
    "asg_n",
    "turn_n",
    "grd_n",
    "min_bps"
  ],
  "onet-6576-prepare-administer-grade-tests-assignments": [
    "tst_n",
    "mean_sc",
    "targ_sc",
    "retest"
  ],
  "onet-6784-maintain-accurate-complete-student-records": [
    "kids_n",
    "imm_ok",
    "rpt_ok",
    "min_bps"
  ],
  "onet-6867-interpret-enforce-provisions-state-education": [
    "rules_n",
    "comp_n",
    "cit_n",
    "max_cit"
  ],
  "onet-6873-prepare-grant-proposals-budgets-program": [
    "ask_c",
    "mat_c",
    "cap_c",
    "idc_bps"
  ],
  "onet-6875-update-content-educational-programs-students": [
    "mods_n",
    "upd_n",
    "obs_n",
    "min_bps"
  ],
  "onet-6878-prepare-approve-manuals-guidelines-reports": [
    "docs_n",
    "rev_n",
    "app_n",
    "min_bps"
  ],
  "onet-8675-prepare-instructional-program-objectives-outlines": [
    "objs_n",
    "map_n",
    "lsn_n",
    "min_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-22438-analyze-performance-data-effectiveness-instructio": [
    "coht_n",
    "min_lft",
    "post_sc",
    "pre_sc"
  ],
  "onet-22445-develop-master-course-documentation-manuals": [
    "min_bps",
    "mods_n",
    "rev_n",
    "std_ok"
  ],
  "onet-5731-evaluate-grade-students-performed-design": [
    "crit_n",
    "pass_bp",
    "pts_got",
    "pts_max"
  ],
  "onet-5886-prepare-submit-required-reports-instruction": [
    "app_n",
    "min_bps",
    "req_n",
    "sub_n"
  ],
  "onet-6188-compile-bibliographies-specialized-outside-reading": [
    "min_src",
    "peer_n",
    "rec_n",
    "src_n"
  ],
  "onet-6216-compile-administer-grade-examinations-assign": [
    "del_n",
    "exms_n",
    "grd_n",
    "seat_n"
  ],
  "onet-6311-evaluate-grade-students-class-assignments": [
    "avg_pt",
    "min_bps",
    "pass_n",
    "pprs_n"
  ],
  "onet-6335-prepare-course-syllabi-homework-assignments": [
    "hnd_n",
    "hw_n",
    "min_wk",
    "wks_n"
  ],
  "onet-6337-maintain-student-attendance-records-grades": [
    "days_n",
    "exc_n",
    "min_bps",
    "pres_n"
  ],
  "onet-6449-prepare-reports-maintain-records-student": [
    "cert_n",
    "hrs_n",
    "min_hr",
    "trns_n"
  ],
  "onet-6457-develop-teaching-aids-instructional-software": [
    "a11y_ok",
    "aids_n",
    "min_bps",
    "unit_n"
  ],
  "onet-6509-prepare-implement-remedial-programs-students": [
    "enr_n",
    "exit_n",
    "min_bps",
    "wks_n"
  ],
  "onet-6542-assign-grade-class-homework": [
    "asg_n",
    "grd_n",
    "min_bps",
    "turn_n"
  ],
  "onet-6576-prepare-administer-grade-tests-assignments": [
    "mean_sc",
    "retest",
    "targ_sc",
    "tst_n"
  ],
  "onet-6784-maintain-accurate-complete-student-records": [
    "imm_ok",
    "kids_n",
    "min_bps",
    "rpt_ok"
  ],
  "onet-6867-interpret-enforce-provisions-state-education": [
    "cit_n",
    "comp_n",
    "max_cit",
    "rules_n"
  ],
  "onet-6873-prepare-grant-proposals-budgets-program": [
    "ask_c",
    "cap_c",
    "idc_bps",
    "mat_c"
  ],
  "onet-6875-update-content-educational-programs-students": [
    "min_bps",
    "mods_n",
    "obs_n",
    "upd_n"
  ],
  "onet-6878-prepare-approve-manuals-guidelines-reports": [
    "app_n",
    "docs_n",
    "min_bps",
    "rev_n"
  ],
  "onet-8675-prepare-instructional-program-objectives-outlines": [
    "lsn_n",
    "map_n",
    "min_bps",
    "objs_n"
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

    def fn_render_prf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["pre_sc"], 1, 1000)
        ps = u.int_in(d["post_sc"], 0, 1000)
        ch = u.int_in(d["coht_n"], 1, 50000)
        ml = u.int_in(d["min_lft"], 100, 10000)
        if None in (pr, ps, ch, ml):
            return u.inv(tid, "bad_input")
        dl = ps - pr
        lbps = u.div_he(dl * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "gain_pts": dl,
            "lift_bps": lbps,
            "eff_met": lbps >= ml,
        }

    def fn_render_mst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["mods_n"], 1, 2000)
        so = u.int_in(d["std_ok"], 0, 2000)
        rv = u.int_in(d["rev_n"], 0, 2000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (md, so, rv, mb) or so > md or rv > md:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, md)
        gap = md - so
        return {
            "task_id": tid,
            "status": "valid",
            "std_bps": sbps,
            "gap_mods": gap,
            "accred_ok": sbps >= mb and rv == md,
        }

    def fn_render_dsn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["crit_n"], 1, 500)
        pg = u.int_in(d["pts_got"], 0, 50000)
        pm = u.int_in(d["pts_max"], 1, 50000)
        pb = u.int_in(d["pass_bp"], 100, 10000)
        if None in (cr, pg, pm, pb) or pg > pm:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(pg * 10000, pm)
        avg = u.div_he(pg * 10, cr)
        return {
            "task_id": tid,
            "status": "valid",
            "score_bps": sbps,
            "avg_x10": avg,
            "studio_ok": sbps >= pb,
        }

    def fn_render_inr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["req_n"], 1, 5000)
        sb = u.int_in(d["sub_n"], 0, 5000)
        ap = u.int_in(d["app_n"], 0, 5000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (rq, sb, ap, mb) or sb > rq or ap > sb:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ap * 10000, rq)
        pend = rq - ap
        return {
            "task_id": tid,
            "status": "valid",
            "app_bps": abps,
            "pend_n": pend,
            "all_clear": abps >= mb and pend == 0,
        }

    def fn_render_rdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sr = u.int_in(d["src_n"], 1, 5000)
        pr = u.int_in(d["peer_n"], 0, 5000)
        rc = u.int_in(d["rec_n"], 0, 5000)
        ms = u.int_in(d["min_src"], 1, 5000)
        if None in (sr, pr, rc, ms) or pr > sr or rc > sr:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pr * 10000, sr)
        rbps = u.div_he(rc * 10000, sr)
        return {
            "task_id": tid,
            "status": "valid",
            "peer_bps": pbps,
            "rec_bps": rbps,
            "list_ok": sr >= ms and pbps >= 6000,
        }

    RENDER_FNS = {
        "onet-22438-analyze-performance-data-effectiveness-instructio": fn_render_prf,
        "onet-22445-develop-master-course-documentation-manuals": fn_render_mst,
        "onet-5731-evaluate-grade-students-performed-design": fn_render_dsn,
        "onet-5886-prepare-submit-required-reports-instruction": fn_render_inr,
        "onet-6188-compile-bibliographies-specialized-outside-reading": fn_render_rdb,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_exa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["exms_n"], 1, 5000)
        st = u.int_in(d["seat_n"], 1, 50000)
        gr = u.int_in(d["grd_n"], 0, 50000)
        dl = u.int_in(d["del_n"], 0, 5000)
        if None in (ex, st, gr, dl) or gr > st or dl > ex:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(gr * 10000, st)
        rem = st - gr
        return {
            "task_id": tid,
            "status": "valid",
            "grade_bps": gbps,
            "left_n": rem,
            "all_grd": rem == 0,
        }

    def fn_render_asg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pp = u.int_in(d["pprs_n"], 1, 10000)
        av = u.int_in(d["avg_pt"], 0, 100)
        ps = u.int_in(d["pass_n"], 0, 10000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (pp, av, ps, mb) or ps > pp:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ps * 10000, pp)
        fl = pp - ps
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "fail_n": fl,
            "class_ok": pbps >= mb and av >= 70,
        }

    def fn_render_syl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wk = u.int_in(d["wks_n"], 1, 52)
        hw = u.int_in(d["hw_n"], 0, 500)
        hn = u.int_in(d["hnd_n"], 0, 500)
        mw = u.int_in(d["min_wk"], 1, 52)
        if None in (wk, hw, hn, mw):
            return u.inv(tid, "bad_input")
        tot = hw + hn
        per = u.div_he(tot * 10, wk)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_items": tot,
            "per_wk_x10": per,
            "syl_ok": wk >= mw and hw >= wk,
        }

    def fn_render_att(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dy = u.int_in(d["days_n"], 1, 365)
        pr = u.int_in(d["pres_n"], 0, 365)
        ex = u.int_in(d["exc_n"], 0, 365)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (dy, pr, ex, mb) or pr + ex > dy:
            return u.inv(tid, "bad_input")
        unex = dy - pr - ex
        abps = u.div_he(pr * 10000, dy)
        return {
            "task_id": tid,
            "status": "valid",
            "unexc_n": unex,
            "att_bps": abps,
            "att_ok": abps >= mb,
        }

    def fn_render_trn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["trns_n"], 1, 5000)
        ct = u.int_in(d["cert_n"], 0, 5000)
        hr = u.int_in(d["hrs_n"], 1, 500000)
        mh = u.int_in(d["min_hr"], 1, 1000)
        if None in (tr, ct, hr, mh) or ct > tr:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ct * 10000, tr)
        avg = u.div_he(hr * 10, tr)
        return {
            "task_id": tid,
            "status": "valid",
            "cert_bps": cbps,
            "hrs_x10": avg,
            "trn_ok": avg >= mh * 10 and ct == tr,
        }

    RENDER_FNS = {
        "onet-6216-compile-administer-grade-examinations-assign": fn_render_exa,
        "onet-6311-evaluate-grade-students-class-assignments": fn_render_asg,
        "onet-6335-prepare-course-syllabi-homework-assignments": fn_render_syl,
        "onet-6337-maintain-student-attendance-records-grades": fn_render_att,
        "onet-6449-prepare-reports-maintain-records-student": fn_render_trn,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_aid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ad = u.int_in(d["aids_n"], 1, 5000)
        ac = u.int_in(d["a11y_ok"], 0, 5000)
        un = u.int_in(d["unit_n"], 1, 500)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (ad, ac, un, mb) or ac > ad:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ac * 10000, ad)
        per = u.div_he(ad * 10, un)
        return {
            "task_id": tid,
            "status": "valid",
            "a11y_bps": abps,
            "per_unit": per,
            "aid_ok": abps >= mb,
        }

    def fn_render_rem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["enr_n"], 1, 5000)
        ex = u.int_in(d["exit_n"], 0, 5000)
        wk = u.int_in(d["wks_n"], 1, 52)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (en, ex, wk, mb) or ex > en:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(ex * 10000, en)
        stay = en - ex
        return {
            "task_id": tid,
            "status": "valid",
            "exit_bps": ebps,
            "stay_n": stay,
            "prog_ok": ebps >= mb,
        }

    def fn_render_chw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ag = u.int_in(d["asg_n"], 1, 10000)
        tn = u.int_in(d["turn_n"], 0, 10000)
        gr = u.int_in(d["grd_n"], 0, 10000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (ag, tn, gr, mb) or tn > ag or gr > tn:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tn * 10000, ag)
        left = tn - gr
        return {
            "task_id": tid,
            "status": "valid",
            "turn_bps": tbps,
            "ungrd_n": left,
            "hw_ok": tbps >= mb and left == 0,
        }

    def fn_render_tsp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["tst_n"], 1, 500)
        mn = u.int_in(d["mean_sc"], 0, 100)
        tg = u.int_in(d["targ_sc"], 50, 100)
        rt = u.int_in(d["retest"], 0, 5000)
        if None in (ts, mn, tg, rt):
            return u.inv(tid, "bad_input")
        dl = mn - tg
        return {
            "task_id": tid,
            "status": "valid",
            "delta_sc": dl,
            "retest_n": rt,
            "on_targ": dl >= 0 and rt == 0,
        }

    def fn_render_chd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kd = u.int_in(d["kids_n"], 1, 10000)
        im = u.int_in(d["imm_ok"], 0, 10000)
        rp = u.int_in(d["rpt_ok"], 0, 10000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (kd, im, rp, mb) or im > kd or rp > kd:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(im * 10000, kd)
        rbps = u.div_he(rp * 10000, kd)
        return {
            "task_id": tid,
            "status": "valid",
            "imm_bps": ibps,
            "rpt_bps": rbps,
            "rec_ok": ibps >= mb and rbps >= mb,
        }

    RENDER_FNS = {
        "onet-6457-develop-teaching-aids-instructional-software": fn_render_aid,
        "onet-6509-prepare-implement-remedial-programs-students": fn_render_rem,
        "onet-6542-assign-grade-class-homework": fn_render_chw,
        "onet-6576-prepare-administer-grade-tests-assignments": fn_render_tsp,
        "onet-6784-maintain-accurate-complete-student-records": fn_render_chd,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_edc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rl = u.int_in(d["rules_n"], 1, 5000)
        cm = u.int_in(d["comp_n"], 0, 5000)
        ct = u.int_in(d["cit_n"], 0, 5000)
        mc = u.int_in(d["max_cit"], 0, 500)
        if None in (rl, cm, ct, mc) or cm > rl:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cm * 10000, rl)
        gap = rl - cm
        return {
            "task_id": tid,
            "status": "valid",
            "comp_bps": cbps,
            "gap_n": gap,
            "code_ok": gap == 0 and ct <= mc,
        }

    def fn_render_grt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ak = u.int_in(d["ask_c"], 1000, 10**9)
        mt = u.int_in(d["mat_c"], 0, 10**9)
        cp = u.int_in(d["cap_c"], 1000, 10**9)
        id_b = u.int_in(d["idc_bps"], 0, 6000)
        if None in (ak, mt, cp, id_b):
            return u.inv(tid, "bad_input")
        idc = u.div_he(ak * id_b, 10000)
        tot = ak + idc + mt
        return {
            "task_id": tid,
            "status": "valid",
            "idc_c": idc,
            "tot_proj_c": tot,
            "within_cap": ak + idc <= cp,
        }

    def fn_render_cur(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["mods_n"], 1, 5000)
        up = u.int_in(d["upd_n"], 0, 5000)
        ob = u.int_in(d["obs_n"], 0, 5000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (md, up, ob, mb) or up + ob > md:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(up * 10000, md)
        return {
            "task_id": tid,
            "status": "valid",
            "upd_bps": ubps,
            "obs_left": ob,
            "cur_ok": ubps >= mb and ob == 0,
        }

    def fn_render_gdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs_n"], 1, 5000)
        rv = u.int_in(d["rev_n"], 0, 5000)
        ap = u.int_in(d["app_n"], 0, 5000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (dc, rv, ap, mb) or rv > dc or ap > rv:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ap * 10000, dc)
        rem = dc - ap
        return {
            "task_id": tid,
            "status": "valid",
            "app_bps": abps,
            "unapp_n": rem,
            "pub_ready": abps >= mb and rem == 0,
        }

    def fn_render_lsn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ob = u.int_in(d["objs_n"], 1, 5000)
        mp = u.int_in(d["map_n"], 0, 5000)
        ls = u.int_in(d["lsn_n"], 1, 1000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (ob, mp, ls, mb) or mp > ob:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mp * 10000, ob)
        per = u.div_he(ob * 10, ls)
        return {
            "task_id": tid,
            "status": "valid",
            "map_bps": mbps,
            "obj_lsn_x10": per,
            "aligned": mbps >= mb,
        }

    RENDER_FNS = {
        "onet-6867-interpret-enforce-provisions-state-education": fn_render_edc,
        "onet-6873-prepare-grant-proposals-budgets-program": fn_render_grt,
        "onet-6875-update-content-educational-programs-students": fn_render_cur,
        "onet-6878-prepare-approve-manuals-guidelines-reports": fn_render_gdl,
        "onet-8675-prepare-instructional-program-objectives-outlines": fn_render_lsn,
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
