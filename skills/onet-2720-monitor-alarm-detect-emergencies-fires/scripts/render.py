#!/usr/bin/env python3
"""Deterministic renderer for onet-2720-monitor-alarm-detect-emergencies-fires."""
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
  "onet-2720-monitor-alarm-detect-emergencies-fires": "onet-2720-monitor-alarm-detect-emergencies-fires",
  "onet-2770-manage-maintain-executives-schedules": "onet-2770-manage-maintain-executives-schedules",
  "onet-2772-read-analyze-incoming-memos-submissions": "onet-2772-read-analyze-incoming-memos-submissions",
  "onet-2780-conduct-research-compile-data-prepare": "onet-2780-conduct-research-compile-data-prepare",
  "onet-2795-complete-forms-accordance-company": "onet-2795-complete-forms-accordance-company",
  "onet-2809-establish-schedules-keep-track-daily": "onet-2809-establish-schedules-keep-track-daily",
  "onet-2824-prepare-sample-layouts-approval-computer": "onet-2824-prepare-sample-layouts-approval-computer",
  "onet-2827-convert-various-types-files-printing": "onet-2827-convert-various-types-files-printing",
  "onet-4667-verify-accuracy-reports-authorization-forms": "onet-4667-verify-accuracy-reports-authorization-forms",
  "onet-4674-record-casino-exchange-transactions-cash": "onet-4674-record-casino-exchange-transactions-cash",
  "onet-4676-prepare-reports-assignment-company-funds": "onet-4676-prepare-reports-assignment-company-funds",
  "onet-4677-establish-new-computer-accounts": "onet-4677-establish-new-computer-accounts",
  "onet-4723-compile-about-new-accounts-enter": "onet-4723-compile-about-new-accounts-enter",
  "onet-4735-schedule-repairs-locks-safe-deposit": "onet-4735-schedule-repairs-locks-safe-deposit",
  "onet-5161-compare-figures-one-record-against": "onet-5161-compare-figures-one-record-against",
  "onet-5165-read-proof-sheets-aloud-calling": "onet-5165-read-proof-sheets-aloud-calling",
  "onet-751-schedule-appointments-maintain-update-appointment": "onet-751-schedule-appointments-maintain-update-appointment",
  "onet-759-schedule-space-equipment-special-programs": "onet-759-schedule-space-equipment-special-programs",
  "onet-766-schedule-make-appointments": "onet-766-schedule-make-appointments",
  "onet-768-organize-maintain-law-libraries-documents": "onet-768-organize-maintain-law-libraries-documents"
}
REQ_FIELDS = {
  "onet-2720-monitor-alarm-detect-emergencies-fires": [
    "zon_tot",
    "zon_ok",
    "trig_n",
    "disp_s"
  ],
  "onet-2770-manage-maintain-executives-schedules": [
    "mtg_cnt",
    "conf_n",
    "buf_ok",
    "hrs_bkd"
  ],
  "onet-2772-read-analyze-incoming-memos-submissions": [
    "sub_tot",
    "rev_cnt",
    "pri_hi",
    "sla_hit"
  ],
  "onet-2780-conduct-research-compile-data-prepare": [
    "src_tot",
    "ver_cnt",
    "cit_ok",
    "tab_ok"
  ],
  "onet-2795-complete-forms-accordance-company": [
    "frm_tot",
    "fld_ok",
    "pol_ok",
    "sig_ok"
  ],
  "onet-2809-establish-schedules-keep-track-daily": [
    "tsk_pln",
    "tsk_dn",
    "late_n",
    "hrs_cap"
  ],
  "onet-2824-prepare-sample-layouts-approval-computer": [
    "lay_tot",
    "grid_ok",
    "bleed_ok",
    "sign_ok"
  ],
  "onet-2827-convert-various-types-files-printing": [
    "fil_tot",
    "cmyk_ok",
    "dpi_ok",
    "fnt_ok"
  ],
  "onet-4667-verify-accuracy-reports-authorization-forms": [
    "doc_tot",
    "calc_ok",
    "auth_ok",
    "dis_cnt"
  ],
  "onet-4674-record-casino-exchange-transactions-cash": [
    "in_c",
    "out_c",
    "chip_c",
    "ctr_lim"
  ],
  "onet-4676-prepare-reports-assignment-company-funds": [
    "pool_c",
    "asg_c",
    "app_ok",
    "unalloc_cap"
  ],
  "onet-4677-establish-new-computer-accounts": [
    "req_tot",
    "prov_n",
    "mfa_ok",
    "rbac_ok"
  ],
  "onet-4723-compile-about-new-accounts-enter": [
    "acc_tot",
    "kyc_ok",
    "ent_ok",
    "dup_cnt"
  ],
  "onet-4735-schedule-repairs-locks-safe-deposit": [
    "box_tot",
    "rep_bkd",
    "dual_ok",
    "sla_day"
  ],
  "onet-5161-compare-figures-one-record-against": [
    "rec_a_c",
    "rec_b_c",
    "tol_c",
    "line_n"
  ],
  "onet-5165-read-proof-sheets-aloud-calling": [
    "sht_tot",
    "read_n",
    "err_fnd",
    "err_cor"
  ],
  "onet-751-schedule-appointments-maintain-update-appointment": [
    "apt_tot",
    "conf_n",
    "clsh_n",
    "rem_ok"
  ],
  "onet-759-schedule-space-equipment-special-programs": [
    "prg_tot",
    "rm_ok",
    "eq_ok",
    "clsh_n"
  ],
  "onet-766-schedule-make-appointments": [
    "slot_tot",
    "bkd_cnt",
    "dbl_cnt",
    "wait_n"
  ],
  "onet-768-organize-maintain-law-libraries-documents": [
    "vol_tot",
    "cat_ok",
    "sup_ok",
    "miss_n"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-2720-monitor-alarm-detect-emergencies-fires": [
    "disp_s",
    "trig_n",
    "zon_ok",
    "zon_tot"
  ],
  "onet-2770-manage-maintain-executives-schedules": [
    "buf_ok",
    "conf_n",
    "hrs_bkd",
    "mtg_cnt"
  ],
  "onet-2772-read-analyze-incoming-memos-submissions": [
    "pri_hi",
    "rev_cnt",
    "sla_hit",
    "sub_tot"
  ],
  "onet-2780-conduct-research-compile-data-prepare": [
    "cit_ok",
    "src_tot",
    "tab_ok",
    "ver_cnt"
  ],
  "onet-2795-complete-forms-accordance-company": [
    "fld_ok",
    "frm_tot",
    "pol_ok",
    "sig_ok"
  ],
  "onet-2809-establish-schedules-keep-track-daily": [
    "hrs_cap",
    "late_n",
    "tsk_dn",
    "tsk_pln"
  ],
  "onet-2824-prepare-sample-layouts-approval-computer": [
    "bleed_ok",
    "grid_ok",
    "lay_tot",
    "sign_ok"
  ],
  "onet-2827-convert-various-types-files-printing": [
    "cmyk_ok",
    "dpi_ok",
    "fil_tot",
    "fnt_ok"
  ],
  "onet-4667-verify-accuracy-reports-authorization-forms": [
    "auth_ok",
    "calc_ok",
    "dis_cnt",
    "doc_tot"
  ],
  "onet-4674-record-casino-exchange-transactions-cash": [
    "chip_c",
    "ctr_lim",
    "in_c",
    "out_c"
  ],
  "onet-4676-prepare-reports-assignment-company-funds": [
    "app_ok",
    "asg_c",
    "pool_c",
    "unalloc_cap"
  ],
  "onet-4677-establish-new-computer-accounts": [
    "mfa_ok",
    "prov_n",
    "rbac_ok",
    "req_tot"
  ],
  "onet-4723-compile-about-new-accounts-enter": [
    "acc_tot",
    "dup_cnt",
    "ent_ok",
    "kyc_ok"
  ],
  "onet-4735-schedule-repairs-locks-safe-deposit": [
    "box_tot",
    "dual_ok",
    "rep_bkd",
    "sla_day"
  ],
  "onet-5161-compare-figures-one-record-against": [
    "line_n",
    "rec_a_c",
    "rec_b_c",
    "tol_c"
  ],
  "onet-5165-read-proof-sheets-aloud-calling": [
    "err_cor",
    "err_fnd",
    "read_n",
    "sht_tot"
  ],
  "onet-751-schedule-appointments-maintain-update-appointment": [
    "apt_tot",
    "clsh_n",
    "conf_n",
    "rem_ok"
  ],
  "onet-759-schedule-space-equipment-special-programs": [
    "clsh_n",
    "eq_ok",
    "prg_tot",
    "rm_ok"
  ],
  "onet-766-schedule-make-appointments": [
    "bkd_cnt",
    "dbl_cnt",
    "slot_tot",
    "wait_n"
  ],
  "onet-768-organize-maintain-law-libraries-documents": [
    "cat_ok",
    "miss_n",
    "sup_ok",
    "vol_tot"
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

    def fn_render_alm_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        zt = u.int_in(d["zon_tot"], 1, 500)
        zo = u.int_in(d["zon_ok"], 0, 500)
        tn = u.int_in(d["trig_n"], 0, 500)
        ds = u.int_in(d["disp_s"], 1, 3600)
        if None in (zt, zo, tn, ds) or zo > zt or tn > zt:
            return u.inv(tid, "bad_input")
        off = zt - zo
        return {
            "task_id": tid,
            "status": "valid",
            "offline_zones": off,
            "panel_ok": off == 0 and ds <= 60,
        }

    def fn_render_exe_sch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mc = u.int_in(d["mtg_cnt"], 1, 100)
        cn = u.int_in(d["conf_n"], 0, 100)
        bo = u.int_in(d["buf_ok"], 0, 100)
        hb = u.int_in(d["hrs_bkd"], 1, 80)
        if None in (mc, cn, bo, hb) or cn > mc or bo > mc:
            return u.inv(tid, "bad_input")
        nob = mc - bo
        return {
            "task_id": tid,
            "status": "valid",
            "unbuffered_cnt": nob,
            "cal_healthy": cn == 0 and nob == 0 and hb <= 40,
        }

    def fn_render_mem_anl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sub_tot"], 1, 5000)
        rc = u.int_in(d["rev_cnt"], 0, 5000)
        ph = u.int_in(d["pri_hi"], 0, 5000)
        sh = u.int_in(d["sla_hit"], 0, 5000)
        if None in (st, rc, ph, sh) or rc > st or ph > st or sh > rc:
            return u.inv(tid, "bad_input")
        rem = st - rc
        spct = u.div_he(sh * 100, st)
        return {
            "task_id": tid,
            "status": "valid",
            "unread_cnt": rem,
            "sla_pct": spct,
            "inbox_clear": rem == 0 and spct >= 95,
        }

    def fn_render_res_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["src_tot"], 1, 500)
        vc = u.int_in(d["ver_cnt"], 0, 500)
        co = u.int_in(d["cit_ok"], 0, 500)
        to = u.int_in(d["tab_ok"], 0, 1)
        if None in (st, vc, co, to) or vc > st or co > st:
            return u.inv(tid, "bad_input")
        gp = (st - vc) + (st - co)
        return {
            "task_id": tid,
            "status": "valid",
            "source_gaps": gp,
            "brief_ready": gp == 0 and to == 1,
        }

    def fn_render_frm_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["frm_tot"], 1, 5000)
        fo = u.int_in(d["fld_ok"], 0, 5000)
        po = u.int_in(d["pol_ok"], 0, 5000)
        so = u.int_in(d["sig_ok"], 0, 5000)
        if None in (ft, fo, po, so) or fo > ft or po > ft or so > ft:
            return u.inv(tid, "bad_input")
        gp = (ft - fo) + (ft - po) + (ft - so)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "forms_valid": gp == 0,
        }

    RENDER_FNS = {
        "onet-2720-monitor-alarm-detect-emergencies-fires": fn_render_alm_mon,
        "onet-2770-manage-maintain-executives-schedules": fn_render_exe_sch,
        "onet-2772-read-analyze-incoming-memos-submissions": fn_render_mem_anl,
        "onet-2780-conduct-research-compile-data-prepare": fn_render_res_cmp,
        "onet-2795-complete-forms-accordance-company": fn_render_frm_pol,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_day_trk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tp = u.int_in(d["tsk_pln"], 1, 500)
        td = u.int_in(d["tsk_dn"], 0, 500)
        ln = u.int_in(d["late_n"], 0, 500)
        hc = u.int_in(d["hrs_cap"], 1, 24)
        if None in (tp, td, ln, hc) or td > tp or ln > tp:
            return u.inv(tid, "bad_input")
        rem = tp - td
        pct = u.div_he(td * 100, tp)
        return {
            "task_id": tid,
            "status": "valid",
            "open_tasks": rem,
            "done_pct": pct,
            "day_on_track": rem == 0 and ln == 0,
        }

    def fn_render_lay_app(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["lay_tot"], 1, 500)
        go = u.int_in(d["grid_ok"], 0, 500)
        bo = u.int_in(d["bleed_ok"], 0, 500)
        so = u.int_in(d["sign_ok"], 0, 500)
        if None in (lt, go, bo, so) or go > lt or bo > lt or so > lt:
            return u.inv(tid, "bad_input")
        gp = (lt - go) + (lt - bo) + (lt - so)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "layout_approved": gp == 0,
        }

    def fn_render_prt_cnv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fil_tot"], 1, 5000)
        co = u.int_in(d["cmyk_ok"], 0, 5000)
        do = u.int_in(d["dpi_ok"], 0, 5000)
        fo = u.int_in(d["fnt_ok"], 0, 5000)
        if None in (ft, co, do, fo) or co > ft or do > ft or fo > ft:
            return u.inv(tid, "bad_input")
        gp = (ft - co) + (ft - do) + (ft - fo)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "press_ready": gp == 0,
        }

    def fn_render_aut_ver(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["doc_tot"], 1, 10000)
        co = u.int_in(d["calc_ok"], 0, 10000)
        ao = u.int_in(d["auth_ok"], 0, 10000)
        dc = u.int_in(d["dis_cnt"], 0, 10000)
        if None in (dt, co, ao, dc) or co > dt or ao > dt or dc > dt:
            return u.inv(tid, "bad_input")
        df = (dt - co) + (dt - ao) + dc
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "auth_clean": df == 0,
        }

    def fn_render_csh_exc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["in_c"], 0, 10**9)
        oc = u.int_in(d["out_c"], 0, 10**9)
        cc = u.int_in(d["chip_c"], 0, 10**9)
        cl = u.int_in(d["ctr_lim"], 100000, 10**8)
        if None in (ic, oc, cc, cl):
            return u.inv(tid, "bad_input")
        var = ic - (oc + cc)
        return {
            "task_id": tid,
            "status": "valid",
            "cage_var_c": var,
            "ctr_required": ic > cl or oc > cl,
            "balanced": var == 0,
        }

    RENDER_FNS = {
        "onet-2809-establish-schedules-keep-track-daily": fn_render_day_trk,
        "onet-2824-prepare-sample-layouts-approval-computer": fn_render_lay_app,
        "onet-2827-convert-various-types-files-printing": fn_render_prt_cnv,
        "onet-4667-verify-accuracy-reports-authorization-forms": fn_render_aut_ver,
        "onet-4674-record-casino-exchange-transactions-cash": fn_render_csh_exc,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_fnd_asg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pool_c"], 100, 10**9)
        ac = u.int_in(d["asg_c"], 0, 10**9)
        ao = u.int_in(d["app_ok"], 0, 1)
        uc = u.int_in(d["unalloc_cap"], 0, 10**8)
        if None in (pc, ac, ao, uc):
            return u.inv(tid, "bad_input")
        rem = pc - ac
        return {
            "task_id": tid,
            "status": "valid",
            "unalloc_c": rem,
            "assign_ok": rem >= 0 and rem <= uc and ao == 1,
        }

    def fn_render_new_acc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["req_tot"], 1, 5000)
        pn = u.int_in(d["prov_n"], 0, 5000)
        mo = u.int_in(d["mfa_ok"], 0, 5000)
        ro = u.int_in(d["rbac_ok"], 0, 5000)
        if None in (rt, pn, mo, ro) or pn > rt or mo > pn or ro > pn:
            return u.inv(tid, "bad_input")
        gp = (rt - pn) + (rt - mo) + (rt - ro)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "prov_clean": gp == 0,
        }

    def fn_render_acc_ent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["acc_tot"], 1, 10000)
        ko = u.int_in(d["kyc_ok"], 0, 10000)
        eo = u.int_in(d["ent_ok"], 0, 10000)
        dc = u.int_in(d["dup_cnt"], 0, 10000)
        if None in (at, ko, eo, dc) or ko > at or eo > at or dc > at:
            return u.inv(tid, "bad_input")
        df = (at - ko) + (at - eo) + dc
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "onboard_ok": df == 0,
        }

    def fn_render_lck_rep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["box_tot"], 1, 500)
        rb = u.int_in(d["rep_bkd"], 0, 500)
        do = u.int_in(d["dual_ok"], 0, 500)
        sd = u.int_in(d["sla_day"], 0, 90)
        if None in (bt, rb, do, sd) or rb > bt or do > rb:
            return u.inv(tid, "bad_input")
        unbk = bt - rb
        return {
            "task_id": tid,
            "status": "valid",
            "unbooked_cnt": unbk,
            "vault_sched_ok": unbk == 0 and do == bt and sd <= 5,
        }

    def fn_render_fig_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ra = u.int_in(d["rec_a_c"], -10**9, 10**9)
        rb = u.int_in(d["rec_b_c"], -10**9, 10**9)
        tc = u.int_in(d["tol_c"], 0, 10**6)
        ln = u.int_in(d["line_n"], 1, 100000)
        if None in (ra, rb, tc, ln):
            return u.inv(tid, "bad_input")
        diff = ra - rb
        return {
            "task_id": tid,
            "status": "valid",
            "diff_c": diff,
            "abs_diff_c": abs(diff),
            "within_tol": abs(diff) <= tc,
        }

    RENDER_FNS = {
        "onet-4676-prepare-reports-assignment-company-funds": fn_render_fnd_asg,
        "onet-4677-establish-new-computer-accounts": fn_render_new_acc,
        "onet-4723-compile-about-new-accounts-enter": fn_render_acc_ent,
        "onet-4735-schedule-repairs-locks-safe-deposit": fn_render_lck_rep,
        "onet-5161-compare-figures-one-record-against": fn_render_fig_cmp,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_prf_cal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sht_tot"], 1, 5000)
        rn = u.int_in(d["read_n"], 0, 5000)
        ef = u.int_in(d["err_fnd"], 0, 20000)
        ec = u.int_in(d["err_cor"], 0, 20000)
        if None in (st, rn, ef, ec) or rn > st or ec > ef:
            return u.inv(tid, "bad_input")
        unr = st - rn
        unx = ef - ec
        return {
            "task_id": tid,
            "status": "valid",
            "unread_sheets": unr,
            "open_proof_err": unx,
            "proof_done": unr == 0 and unx == 0,
        }

    def fn_render_apt_upd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["apt_tot"], 1, 5000)
        cn = u.int_in(d["conf_n"], 0, 5000)
        cl = u.int_in(d["clsh_n"], 0, 5000)
        ro = u.int_in(d["rem_ok"], 0, 5000)
        if None in (at, cn, cl, ro) or cn > at or cl > at or ro > at:
            return u.inv(tid, "bad_input")
        cpct = u.div_he(cn * 100, at)
        return {
            "task_id": tid,
            "status": "valid",
            "confirm_pct": cpct,
            "sched_ok": cl == 0 and ro == at and cpct >= 90,
        }

    def fn_render_spc_prg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["prg_tot"], 1, 500)
        ro = u.int_in(d["rm_ok"], 0, 500)
        eo = u.int_in(d["eq_ok"], 0, 500)
        cl = u.int_in(d["clsh_n"], 0, 500)
        if None in (pt, ro, eo, cl) or ro > pt or eo > pt or cl > pt:
            return u.inv(tid, "bad_input")
        df = (pt - ro) + (pt - eo) + cl
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "prog_ready": df == 0,
        }

    def fn_render_apt_mak(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["slot_tot"], 1, 5000)
        bc = u.int_in(d["bkd_cnt"], 0, 5000)
        dc = u.int_in(d["dbl_cnt"], 0, 5000)
        wn = u.int_in(d["wait_n"], 0, 5000)
        if None in (st, bc, dc, wn) or bc > st or dc > bc:
            return u.inv(tid, "bad_input")
        opn = st - bc
        util = u.div_he(bc * 100, st)
        return {
            "task_id": tid,
            "status": "valid",
            "open_slots": opn,
            "util_pct": util,
            "book_clean": dc == 0,
        }

    def fn_render_law_lib(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vt = u.int_in(d["vol_tot"], 1, 100000)
        co = u.int_in(d["cat_ok"], 0, 100000)
        so = u.int_in(d["sup_ok"], 0, 100000)
        mn = u.int_in(d["miss_n"], 0, 100000)
        if None in (vt, co, so, mn) or co > vt or so > vt or mn > vt:
            return u.inv(tid, "bad_input")
        df = (vt - co) + (vt - so) + mn
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "lib_current": df == 0,
        }

    RENDER_FNS = {
        "onet-5165-read-proof-sheets-aloud-calling": fn_render_prf_cal,
        "onet-751-schedule-appointments-maintain-update-appointment": fn_render_apt_upd,
        "onet-759-schedule-space-equipment-special-programs": fn_render_spc_prg,
        "onet-766-schedule-make-appointments": fn_render_apt_mak,
        "onet-768-organize-maintain-law-libraries-documents": fn_render_law_lib,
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
