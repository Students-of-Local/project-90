#!/usr/bin/env python3
"""Clean-room independent verifier for onet-2720-monitor-alarm-detect-emergencies-fires."""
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

    def fn_check_alm_mon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        z = u.int_in(d["zon_tot"], 1, 500)
        o = u.int_in(d["zon_ok"], 0, 500)
        t = u.int_in(d["trig_n"], 0, 500)
        s = u.int_in(d["disp_s"], 1, 3600)
        if any(x is None for x in (z, o, t, s)) or o > z or t > z:
            return u.inv(tid, "bad_input")
        down = z - o
        return {
            "task_id": tid,
            "status": "valid",
            "offline_zones": down,
            "panel_ok": not (down >= 1) and not (s > 60),
        }

    def fn_check_exe_sch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mtg_cnt"], 1, 100)
        c = u.int_in(d["conf_n"], 0, 100)
        b = u.int_in(d["buf_ok"], 0, 100)
        h = u.int_in(d["hrs_bkd"], 1, 80)
        if any(x is None for x in (m, c, b, h)) or c > m or b > m:
            return u.inv(tid, "bad_input")
        gap = m - b
        return {
            "task_id": tid,
            "status": "valid",
            "unbuffered_cnt": gap,
            "cal_healthy": not (c >= 1) and not (gap >= 1) and not (h > 40),
        }

    def fn_check_mem_anl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sub_tot"], 1, 5000)
        r = u.int_in(d["rev_cnt"], 0, 5000)
        p = u.int_in(d["pri_hi"], 0, 5000)
        h = u.int_in(d["sla_hit"], 0, 5000)
        if any(x is None for x in (s, r, p, h)) or r > s or p > s or h > r:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        open_m = s - r
        rate = rhe(h * 100, s)
        return {
            "task_id": tid,
            "status": "valid",
            "unread_cnt": open_m,
            "sla_pct": rate,
            "inbox_clear": not (open_m >= 1) and not (rate < 95),
        }

    def fn_check_res_cmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["src_tot"], 1, 500)
        v = u.int_in(d["ver_cnt"], 0, 500)
        c = u.int_in(d["cit_ok"], 0, 500)
        t = u.int_in(d["tab_ok"], 0, 1)
        if any(x is None for x in (s, v, c, t)) or v > s or c > s:
            return u.inv(tid, "bad_input")
        bad = 2 * s - (v + c)
        return {
            "task_id": tid,
            "status": "valid",
            "source_gaps": bad,
            "brief_ready": not (bad >= 1) and (t > 0),
        }

    def fn_check_frm_pol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["frm_tot"], 1, 5000)
        l = u.int_in(d["fld_ok"], 0, 5000)
        p = u.int_in(d["pol_ok"], 0, 5000)
        s = u.int_in(d["sig_ok"], 0, 5000)
        if any(x is None for x in (f, l, p, s)) or l > f or p > f or s > f:
            return u.inv(tid, "bad_input")
        tot = 3 * f - (l + p + s)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "forms_valid": not (tot >= 1),
        }

    CHECK_FNS = {
        "onet-2720-monitor-alarm-detect-emergencies-fires": fn_check_alm_mon,
        "onet-2770-manage-maintain-executives-schedules": fn_check_exe_sch,
        "onet-2772-read-analyze-incoming-memos-submissions": fn_check_mem_anl,
        "onet-2780-conduct-research-compile-data-prepare": fn_check_res_cmp,
        "onet-2795-complete-forms-accordance-company": fn_check_frm_pol,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_day_trk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["tsk_pln"], 1, 500)
        dn = u.int_in(d["tsk_dn"], 0, 500)
        l = u.int_in(d["late_n"], 0, 500)
        h = u.int_in(d["hrs_cap"], 1, 24)
        if any(x is None for x in (p, dn, l, h)) or dn > p or l > p:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        left = p - dn
        rate = rhe(dn * 100, p)
        return {
            "task_id": tid,
            "status": "valid",
            "open_tasks": left,
            "done_pct": rate,
            "day_on_track": not (left >= 1) and not (l >= 1),
        }

    def fn_check_lay_app(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lay_tot"], 1, 500)
        g = u.int_in(d["grid_ok"], 0, 500)
        b = u.int_in(d["bleed_ok"], 0, 500)
        s = u.int_in(d["sign_ok"], 0, 500)
        if any(x is None for x in (l, g, b, s)) or g > l or b > l or s > l:
            return u.inv(tid, "bad_input")
        tot = 3 * l - (g + b + s)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "layout_approved": not (tot >= 1),
        }

    def fn_check_prt_cnv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fil_tot"], 1, 5000)
        c = u.int_in(d["cmyk_ok"], 0, 5000)
        p = u.int_in(d["dpi_ok"], 0, 5000)
        n = u.int_in(d["fnt_ok"], 0, 5000)
        if any(x is None for x in (f, c, p, n)) or c > f or p > f or n > f:
            return u.inv(tid, "bad_input")
        tot = 3 * f - (c + p + n)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "press_ready": not (tot >= 1),
        }

    def fn_check_aut_ver(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["doc_tot"], 1, 10000)
        c = u.int_in(d["calc_ok"], 0, 10000)
        a = u.int_in(d["auth_ok"], 0, 10000)
        b = u.int_in(d["dis_cnt"], 0, 10000)
        if any(x is None for x in (t, c, a, b)) or c > t or a > t or b > t:
            return u.inv(tid, "bad_input")
        tot = 2 * t - c - a + b
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": tot,
            "auth_clean": not (tot >= 1),
        }

    def fn_check_csh_exc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["in_c"], 0, 10**9)
        o = u.int_in(d["out_c"], 0, 10**9)
        c = u.int_in(d["chip_c"], 0, 10**9)
        l = u.int_in(d["ctr_lim"], 100000, 10**8)
        if any(x is None for x in (i, o, c, l)):
            return u.inv(tid, "bad_input")
        diff = i - o - c
        big = (i > l) or (o > l)
        return {
            "task_id": tid,
            "status": "valid",
            "cage_var_c": diff,
            "ctr_required": big,
            "balanced": not (diff != 0),
        }

    CHECK_FNS = {
        "onet-2809-establish-schedules-keep-track-daily": fn_check_day_trk,
        "onet-2824-prepare-sample-layouts-approval-computer": fn_check_lay_app,
        "onet-2827-convert-various-types-files-printing": fn_check_prt_cnv,
        "onet-4667-verify-accuracy-reports-authorization-forms": fn_check_aut_ver,
        "onet-4674-record-casino-exchange-transactions-cash": fn_check_csh_exc,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_fnd_asg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pool_c"], 100, 10**9)
        a = u.int_in(d["asg_c"], 0, 10**9)
        o = u.int_in(d["app_ok"], 0, 1)
        c = u.int_in(d["unalloc_cap"], 0, 10**8)
        if any(x is None for x in (p, a, o, c)):
            return u.inv(tid, "bad_input")
        left = p - a
        return {
            "task_id": tid,
            "status": "valid",
            "unalloc_c": left,
            "assign_ok": not (left < 0) and not (left > c) and (o > 0),
        }

    def fn_check_new_acc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_tot"], 1, 5000)
        p = u.int_in(d["prov_n"], 0, 5000)
        m = u.int_in(d["mfa_ok"], 0, 5000)
        b = u.int_in(d["rbac_ok"], 0, 5000)
        if any(x is None for x in (r, p, m, b)) or p > r or m > p or b > p:
            return u.inv(tid, "bad_input")
        tot = 3 * r - (p + m + b)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "prov_clean": not (tot >= 1),
        }

    def fn_check_acc_ent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["acc_tot"], 1, 10000)
        k = u.int_in(d["kyc_ok"], 0, 10000)
        e = u.int_in(d["ent_ok"], 0, 10000)
        p = u.int_in(d["dup_cnt"], 0, 10000)
        if any(x is None for x in (a, k, e, p)) or k > a or e > a or p > a:
            return u.inv(tid, "bad_input")
        bad = 2 * a - k - e + p
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "onboard_ok": not (bad >= 1),
        }

    def fn_check_lck_rep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["box_tot"], 1, 500)
        r = u.int_in(d["rep_bkd"], 0, 500)
        du = u.int_in(d["dual_ok"], 0, 500)
        s = u.int_in(d["sla_day"], 0, 90)
        if any(x is None for x in (b, r, du, s)) or r > b or du > r:
            return u.inv(tid, "bad_input")
        rem = b - r
        return {
            "task_id": tid,
            "status": "valid",
            "unbooked_cnt": rem,
            "vault_sched_ok": not (rem >= 1) and not (du < b) and not (s > 5),
        }

    def fn_check_fig_cmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["rec_a_c"], -10**9, 10**9)
        b = u.int_in(d["rec_b_c"], -10**9, 10**9)
        t = u.int_in(d["tol_c"], 0, 10**6)
        n = u.int_in(d["line_n"], 1, 100000)
        if any(x is None for x in (a, b, t, n)):
            return u.inv(tid, "bad_input")
        dl = a - b
        mag = dl if dl >= 0 else -dl
        return {
            "task_id": tid,
            "status": "valid",
            "diff_c": dl,
            "abs_diff_c": mag,
            "within_tol": not (mag > t),
        }

    CHECK_FNS = {
        "onet-4676-prepare-reports-assignment-company-funds": fn_check_fnd_asg,
        "onet-4677-establish-new-computer-accounts": fn_check_new_acc,
        "onet-4723-compile-about-new-accounts-enter": fn_check_acc_ent,
        "onet-4735-schedule-repairs-locks-safe-deposit": fn_check_lck_rep,
        "onet-5161-compare-figures-one-record-against": fn_check_fig_cmp,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_prf_cal(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sht_tot"], 1, 5000)
        r = u.int_in(d["read_n"], 0, 5000)
        f = u.int_in(d["err_fnd"], 0, 20000)
        c = u.int_in(d["err_cor"], 0, 20000)
        if any(x is None for x in (s, r, f, c)) or r > s or c > f:
            return u.inv(tid, "bad_input")
        g1 = s - r
        g2 = f - c
        return {
            "task_id": tid,
            "status": "valid",
            "unread_sheets": g1,
            "open_proof_err": g2,
            "proof_done": not (g1 >= 1) and not (g2 >= 1),
        }

    def fn_check_apt_upd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["apt_tot"], 1, 5000)
        c = u.int_in(d["conf_n"], 0, 5000)
        x = u.int_in(d["clsh_n"], 0, 5000)
        r = u.int_in(d["rem_ok"], 0, 5000)
        if any(v is None for v in (a, c, x, r)) or c > a or x > a or r > a:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        rate = rhe(c * 100, a)
        return {
            "task_id": tid,
            "status": "valid",
            "confirm_pct": rate,
            "sched_ok": not (x >= 1) and not (r < a) and not (rate < 90),
        }

    def fn_check_spc_prg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prg_tot"], 1, 500)
        r = u.int_in(d["rm_ok"], 0, 500)
        e = u.int_in(d["eq_ok"], 0, 500)
        c = u.int_in(d["clsh_n"], 0, 500)
        if any(x is None for x in (p, r, e, c)) or r > p or e > p or c > p:
            return u.inv(tid, "bad_input")
        bad = 2 * p - r - e + c
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "prog_ready": not (bad >= 1),
        }

    def fn_check_apt_mak(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["slot_tot"], 1, 5000)
        b = u.int_in(d["bkd_cnt"], 0, 5000)
        db = u.int_in(d["dbl_cnt"], 0, 5000)
        w = u.int_in(d["wait_n"], 0, 5000)
        if any(x is None for x in (s, b, db, w)) or b > s or db > b:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        free = s - b
        pct = rhe(b * 100, s)
        return {
            "task_id": tid,
            "status": "valid",
            "open_slots": free,
            "util_pct": pct,
            "book_clean": not (db >= 1),
        }

    def fn_check_law_lib(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vol_tot"], 1, 100000)
        c = u.int_in(d["cat_ok"], 0, 100000)
        s = u.int_in(d["sup_ok"], 0, 100000)
        m = u.int_in(d["miss_n"], 0, 100000)
        if any(x is None for x in (v, c, s, m)) or c > v or s > v or m > v:
            return u.inv(tid, "bad_input")
        bad = 2 * v - c - s + m
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "lib_current": not (bad >= 1),
        }

    CHECK_FNS = {
        "onet-5165-read-proof-sheets-aloud-calling": fn_check_prf_cal,
        "onet-751-schedule-appointments-maintain-update-appointment": fn_check_apt_upd,
        "onet-759-schedule-space-equipment-special-programs": fn_check_spc_prg,
        "onet-766-schedule-make-appointments": fn_check_apt_mak,
        "onet-768-organize-maintain-law-libraries-documents": fn_check_law_lib,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Monitor alarm systems to detect emergencies, such as fires and illegal entry into establishments": "onet-2720-monitor-alarm-detect-emergencies-fires",
  "Manage and maintain executives' schedules": "onet-2770-manage-maintain-executives-schedules",
  "Read and analyze incoming memos, submissions": "onet-2772-read-analyze-incoming-memos-submissions",
  "Conduct research, compile data, and prepare papers for consideration and presentation by executives, committees": "onet-2780-conduct-research-compile-data-prepare",
  "Complete forms in accordance with company procedures": "onet-2795-complete-forms-accordance-company",
  "Establish work procedures or schedules and keep track of the daily work of clerical staff": "onet-2809-establish-schedules-keep-track-daily",
  "Prepare sample layouts for approval, using computer software": "onet-2824-prepare-sample-layouts-approval-computer",
  "Convert various types of files for printing or for the Internet, using computer software": "onet-2827-convert-various-types-files-printing",
  "Verify accuracy of reports, such as authorization forms, transaction reconciliations, or exchange summary reports": "onet-4667-verify-accuracy-reports-authorization-forms",
  "Record casino exchange transactions, using cash registers": "onet-4674-record-casino-exchange-transactions-cash",
  "Prepare reports, including assignment of company funds or recording of department revenues": "onet-4676-prepare-reports-assignment-company-funds",
  "Establish new computer accounts": "onet-4677-establish-new-computer-accounts",
  "Compile information about new accounts, enter account information into computers": "onet-4723-compile-about-new-accounts-enter",
  "Schedule repairs for locks on safe-deposit boxes": "onet-4735-schedule-repairs-locks-safe-deposit",
  "Compare information or figures on one record against same data on other records, or with original copy": "onet-5161-compare-figures-one-record-against",
  "Read proof sheets aloud, calling out punctuation marks and spelling unusual words and proper names": "onet-5165-read-proof-sheets-aloud-calling",
  "Schedule appointments and maintain and update appointment calendars": "onet-751-schedule-appointments-maintain-update-appointment",
  "Schedule space or equipment for special programs and prepare lists of participants": "onet-759-schedule-space-equipment-special-programs",
  "Schedule and make appointments": "onet-766-schedule-make-appointments",
  "Organize and maintain law libraries, documents, and case files": "onet-768-organize-maintain-law-libraries-documents"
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
