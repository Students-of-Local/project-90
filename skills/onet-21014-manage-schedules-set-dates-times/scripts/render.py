#!/usr/bin/env python3
"""Deterministic renderer for onet-21014-manage-schedules-set-dates-times."""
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
  "onet-21014-manage-schedules-set-dates-times": "onet-21014-manage-schedules-set-dates-times",
  "onet-23267-evaluate-applications-verify-completeness-accurac": "onet-23267-evaluate-applications-verify-completeness-accurac",
  "onet-23268-verify-authenticity-documents-foreign-identificat": "onet-23268-verify-authenticity-documents-foreign-identificat",
  "onet-23269-record-edit-minutes-meetings-distribute": "onet-23269-record-edit-minutes-meetings-distribute",
  "onet-23272-record-maintain-vital-fiscal-records": "onet-23272-record-maintain-vital-fiscal-records",
  "onet-23277-code-license-applications-entry-computers": "onet-23277-code-license-applications-entry-computers",
  "onet-23279-perform-budgeting-duties-assisting-budget": "onet-23279-perform-budgeting-duties-assisting-budget",
  "onet-23281-prepare-documents-recording-outcomes-court": "onet-23281-prepare-documents-recording-outcomes-court",
  "onet-23282-examine-legal-documents-submitted-courts": "onet-23282-examine-legal-documents-submitted-courts",
  "onet-23294-issue-various-permits-licenses-marriage": "onet-23294-issue-various-permits-licenses-marriage",
  "onet-24048-write-code-statistical-applications": "onet-24048-write-code-statistical-applications",
  "onet-2537-prepare-maintain-review-purchasing-files": "onet-2537-prepare-maintain-review-purchasing-files",
  "onet-2538-compare-prices-specifications-delivery-dates": "onet-2538-compare-prices-specifications-delivery-dates",
  "onet-2595-track-removed-files-borrowed-files": "onet-2595-track-removed-files-borrowed-files",
  "onet-2601-assign-record-stamp-identification-numbers": "onet-2601-assign-record-stamp-identification-numbers",
  "onet-2604-perform-periodic-inspections-files-correct": "onet-2604-perform-periodic-inspections-files-correct",
  "onet-2608-design-forms-filing": "onet-2608-design-forms-filing",
  "onet-2613-compute-bills-collect-payments-make": "onet-2613-compute-bills-collect-payments-make",
  "onet-2708-enter-update-retrieve-teletype-networks": "onet-2708-enter-update-retrieve-teletype-networks",
  "onet-2714-maintain-files-relating-emergency-calls": "onet-2714-maintain-files-relating-emergency-calls"
}
REQ_FIELDS = {
  "onet-21014-manage-schedules-set-dates-times": [
    "evt_tot",
    "set_ok",
    "clsh_n",
    "buf_min"
  ],
  "onet-23267-evaluate-applications-verify-completeness-accurac": [
    "app_tot",
    "comp_ok",
    "acc_ok",
    "rej_cnt"
  ],
  "onet-23268-verify-authenticity-documents-foreign-identificat": [
    "doc_tot",
    "seal_ok",
    "mrz_ok",
    "exp_cnt"
  ],
  "onet-23269-record-edit-minutes-meetings-distribute": [
    "mtg_tot",
    "rec_ok",
    "ed_ok",
    "dist_ok"
  ],
  "onet-23272-record-maintain-vital-fiscal-records": [
    "rec_tot",
    "bal_ok",
    "seal_ok",
    "bkp_ok"
  ],
  "onet-23277-code-license-applications-entry-computers": [
    "app_tot",
    "cod_ok",
    "ent_ok",
    "err_cnt"
  ],
  "onet-23279-perform-budgeting-duties-assisting-budget": [
    "bud_usd",
    "spn_usd",
    "enc_usd",
    "res_usd"
  ],
  "onet-23281-prepare-documents-recording-outcomes-court": [
    "cas_tot",
    "ord_ok",
    "dkt_ok",
    "seal_ok"
  ],
  "onet-23282-examine-legal-documents-submitted-courts": [
    "fil_tot",
    "sig_ok",
    "fee_ok",
    "def_cnt"
  ],
  "onet-23294-issue-various-permits-licenses-marriage": [
    "req_tot",
    "id_ok",
    "fee_ok",
    "iss_cnt"
  ],
  "onet-24048-write-code-statistical-applications": [
    "mod_tot",
    "tst_ok",
    "seed_ok",
    "lint_ok"
  ],
  "onet-2537-prepare-maintain-review-purchasing-files": [
    "po_tot",
    "req_ok",
    "rcv_ok",
    "inv_ok"
  ],
  "onet-2538-compare-prices-specifications-delivery-dates": [
    "prc_a",
    "prc_b",
    "day_a",
    "day_b"
  ],
  "onet-2595-track-removed-files-borrowed-files": [
    "out_cnt",
    "ret_cnt",
    "ovr_cnt",
    "lost_cnt"
  ],
  "onet-2601-assign-record-stamp-identification-numbers": [
    "itm_tot",
    "asg_ok",
    "stmp_ok",
    "dup_cnt"
  ],
  "onet-2604-perform-periodic-inspections-files-correct": [
    "cab_tot",
    "insp_n",
    "err_fnd",
    "err_fix"
  ],
  "onet-2608-design-forms-filing": [
    "fld_tot",
    "lbl_ok",
    "req_ok",
    "rev_ok"
  ],
  "onet-2613-compute-bills-collect-payments-make": [
    "bil_c",
    "pay_c",
    "cr_c",
    "fee_c"
  ],
  "onet-2708-enter-update-retrieve-teletype-networks": [
    "msg_tot",
    "tx_ok",
    "ack_ok",
    "rty_cnt"
  ],
  "onet-2714-maintain-files-relating-emergency-calls": [
    "cal_tot",
    "log_ok",
    "ts_ok",
    "disp_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21014-manage-schedules-set-dates-times": [
    "buf_min",
    "clsh_n",
    "evt_tot",
    "set_ok"
  ],
  "onet-23267-evaluate-applications-verify-completeness-accurac": [
    "acc_ok",
    "app_tot",
    "comp_ok",
    "rej_cnt"
  ],
  "onet-23268-verify-authenticity-documents-foreign-identificat": [
    "doc_tot",
    "exp_cnt",
    "mrz_ok",
    "seal_ok"
  ],
  "onet-23269-record-edit-minutes-meetings-distribute": [
    "dist_ok",
    "ed_ok",
    "mtg_tot",
    "rec_ok"
  ],
  "onet-23272-record-maintain-vital-fiscal-records": [
    "bal_ok",
    "bkp_ok",
    "rec_tot",
    "seal_ok"
  ],
  "onet-23277-code-license-applications-entry-computers": [
    "app_tot",
    "cod_ok",
    "ent_ok",
    "err_cnt"
  ],
  "onet-23279-perform-budgeting-duties-assisting-budget": [
    "bud_usd",
    "enc_usd",
    "res_usd",
    "spn_usd"
  ],
  "onet-23281-prepare-documents-recording-outcomes-court": [
    "cas_tot",
    "dkt_ok",
    "ord_ok",
    "seal_ok"
  ],
  "onet-23282-examine-legal-documents-submitted-courts": [
    "def_cnt",
    "fee_ok",
    "fil_tot",
    "sig_ok"
  ],
  "onet-23294-issue-various-permits-licenses-marriage": [
    "fee_ok",
    "id_ok",
    "iss_cnt",
    "req_tot"
  ],
  "onet-24048-write-code-statistical-applications": [
    "lint_ok",
    "mod_tot",
    "seed_ok",
    "tst_ok"
  ],
  "onet-2537-prepare-maintain-review-purchasing-files": [
    "inv_ok",
    "po_tot",
    "rcv_ok",
    "req_ok"
  ],
  "onet-2538-compare-prices-specifications-delivery-dates": [
    "day_a",
    "day_b",
    "prc_a",
    "prc_b"
  ],
  "onet-2595-track-removed-files-borrowed-files": [
    "lost_cnt",
    "out_cnt",
    "ovr_cnt",
    "ret_cnt"
  ],
  "onet-2601-assign-record-stamp-identification-numbers": [
    "asg_ok",
    "dup_cnt",
    "itm_tot",
    "stmp_ok"
  ],
  "onet-2604-perform-periodic-inspections-files-correct": [
    "cab_tot",
    "err_fix",
    "err_fnd",
    "insp_n"
  ],
  "onet-2608-design-forms-filing": [
    "fld_tot",
    "lbl_ok",
    "req_ok",
    "rev_ok"
  ],
  "onet-2613-compute-bills-collect-payments-make": [
    "bil_c",
    "cr_c",
    "fee_c",
    "pay_c"
  ],
  "onet-2708-enter-update-retrieve-teletype-networks": [
    "ack_ok",
    "msg_tot",
    "rty_cnt",
    "tx_ok"
  ],
  "onet-2714-maintain-files-relating-emergency-calls": [
    "cal_tot",
    "disp_ok",
    "log_ok",
    "ts_ok"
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

    def fn_render_sch_mgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["evt_tot"], 1, 2000)
        so = u.int_in(d["set_ok"], 0, 2000)
        cn = u.int_in(d["clsh_n"], 0, 2000)
        bm = u.int_in(d["buf_min"], 0, 120)
        if None in (et, so, cn, bm) or so > et or cn > et:
            return u.inv(tid, "bad_input")
        unsc = et - so
        return {
            "task_id": tid,
            "status": "valid",
            "unsched_cnt": unsc,
            "sched_clean": unsc == 0 and cn == 0 and bm >= 10,
        }

    def fn_render_app_ver(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["app_tot"], 1, 20000)
        co = u.int_in(d["comp_ok"], 0, 20000)
        ao = u.int_in(d["acc_ok"], 0, 20000)
        rc = u.int_in(d["rej_cnt"], 0, 20000)
        if None in (at, co, ao, rc) or co > at or ao > co or rc > at:
            return u.inv(tid, "bad_input")
        pct = u.div_he(ao * 100, at)
        return {
            "task_id": tid,
            "status": "valid",
            "ready_pct": pct,
            "queue_clean": ao == at and rc == 0,
        }

    def fn_render_fid_ver(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["doc_tot"], 1, 5000)
        so = u.int_in(d["seal_ok"], 0, 5000)
        mo = u.int_in(d["mrz_ok"], 0, 5000)
        ec = u.int_in(d["exp_cnt"], 0, 5000)
        if None in (dt, so, mo, ec) or so > dt or mo > dt or ec > dt:
            return u.inv(tid, "bad_input")
        df = (dt - so) + (dt - mo) + ec
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "auth_pass": df == 0,
        }

    def fn_render_mtg_min(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["mtg_tot"], 1, 500)
        ro = u.int_in(d["rec_ok"], 0, 500)
        eo = u.int_in(d["ed_ok"], 0, 500)
        do = u.int_in(d["dist_ok"], 0, 500)
        if None in (mt, ro, eo, do) or ro > mt or eo > ro or do > eo:
            return u.inv(tid, "bad_input")
        gp = (mt - ro) + (mt - eo) + (mt - do)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "mins_done": gp == 0,
        }

    def fn_render_vit_fsc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rec_tot"], 1, 50000)
        bo = u.int_in(d["bal_ok"], 0, 50000)
        so = u.int_in(d["seal_ok"], 0, 50000)
        bk = u.int_in(d["bkp_ok"], 0, 1)
        if None in (rt, bo, so, bk) or bo > rt or so > rt:
            return u.inv(tid, "bad_input")
        gp = (rt - bo) + (rt - so)
        return {
            "task_id": tid,
            "status": "valid",
            "rec_gaps": gp,
            "vault_ok": gp == 0 and bk == 1,
        }

    RENDER_FNS = {
        "onet-21014-manage-schedules-set-dates-times": fn_render_sch_mgt,
        "onet-23267-evaluate-applications-verify-completeness-accurac": fn_render_app_ver,
        "onet-23268-verify-authenticity-documents-foreign-identificat": fn_render_fid_ver,
        "onet-23269-record-edit-minutes-meetings-distribute": fn_render_mtg_min,
        "onet-23272-record-maintain-vital-fiscal-records": fn_render_vit_fsc,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_lic_cod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["app_tot"], 1, 20000)
        co = u.int_in(d["cod_ok"], 0, 20000)
        eo = u.int_in(d["ent_ok"], 0, 20000)
        ec = u.int_in(d["err_cnt"], 0, 20000)
        if None in (at, co, eo, ec) or co > at or eo > co or ec > at:
            return u.inv(tid, "bad_input")
        df = (at - co) + (at - eo) + ec
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "batch_clean": df == 0,
        }

    def fn_render_bud_ast(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bu = u.int_in(d["bud_usd"], 100, 10**9)
        su = u.int_in(d["spn_usd"], 0, 10**9)
        eu = u.int_in(d["enc_usd"], 0, 10**9)
        ru = u.int_in(d["res_usd"], 0, 10**9)
        if None in (bu, su, eu, ru):
            return u.inv(tid, "bad_input")
        comm = su + eu
        rem = bu - comm
        return {
            "task_id": tid,
            "status": "valid",
            "committed_usd": comm,
            "unenc_usd": rem,
            "reserve_intact": rem >= ru,
        }

    def fn_render_crt_out(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cas_tot"], 1, 5000)
        oo = u.int_in(d["ord_ok"], 0, 5000)
        do = u.int_in(d["dkt_ok"], 0, 5000)
        so = u.int_in(d["seal_ok"], 0, 5000)
        if None in (ct, oo, do, so) or oo > ct or do > ct or so > ct:
            return u.inv(tid, "bad_input")
        gp = (ct - oo) + (ct - do) + (ct - so)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "docket_done": gp == 0,
        }

    def fn_render_crt_sub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fil_tot"], 1, 5000)
        so = u.int_in(d["sig_ok"], 0, 5000)
        fo = u.int_in(d["fee_ok"], 0, 5000)
        dc = u.int_in(d["def_cnt"], 0, 5000)
        if None in (ft, so, fo, dc) or so > ft or fo > ft or dc > ft:
            return u.inv(tid, "bad_input")
        df = (ft - so) + (ft - fo) + dc
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "filings_accept": df == 0,
        }

    def fn_render_prm_iss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["req_tot"], 1, 5000)
        io = u.int_in(d["id_ok"], 0, 5000)
        fo = u.int_in(d["fee_ok"], 0, 5000)
        ic = u.int_in(d["iss_cnt"], 0, 5000)
        if None in (rt, io, fo, ic) or io > rt or fo > rt or ic > min(io, fo):
            return u.inv(tid, "bad_input")
        elg = min(io, fo)
        pend = elg - ic
        return {
            "task_id": tid,
            "status": "valid",
            "ready_to_issue": pend,
            "all_issued": ic == rt,
        }

    RENDER_FNS = {
        "onet-23277-code-license-applications-entry-computers": fn_render_lic_cod,
        "onet-23279-perform-budgeting-duties-assisting-budget": fn_render_bud_ast,
        "onet-23281-prepare-documents-recording-outcomes-court": fn_render_crt_out,
        "onet-23282-examine-legal-documents-submitted-courts": fn_render_crt_sub,
        "onet-23294-issue-various-permits-licenses-marriage": fn_render_prm_iss,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_sta_cod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["mod_tot"], 1, 500)
        to = u.int_in(d["tst_ok"], 0, 500)
        so = u.int_in(d["seed_ok"], 0, 500)
        lo = u.int_in(d["lint_ok"], 0, 500)
        if None in (mt, to, so, lo) or to > mt or so > mt or lo > mt:
            return u.inv(tid, "bad_input")
        gp = (mt - to) + (mt - so) + (mt - lo)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "code_ready": gp == 0,
        }

    def fn_render_pur_fil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["po_tot"], 1, 10000)
        rq = u.int_in(d["req_ok"], 0, 10000)
        rc = u.int_in(d["rcv_ok"], 0, 10000)
        io = u.int_in(d["inv_ok"], 0, 10000)
        if None in (pt, rq, rc, io) or rq > pt or rc > pt or io > pt:
            return u.inv(tid, "bad_input")
        gp = (pt - rq) + (pt - rc) + (pt - io)
        return {
            "task_id": tid,
            "status": "valid",
            "match_gaps": gp,
            "three_way_ok": gp == 0,
        }

    def fn_render_bid_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pa = u.int_in(d["prc_a"], 1, 10**8)
        pb = u.int_in(d["prc_b"], 1, 10**8)
        da = u.int_in(d["day_a"], 1, 365)
        db = u.int_in(d["day_b"], 1, 365)
        if None in (pa, pb, da, db):
            return u.inv(tid, "bad_input")
        sav = pb - pa
        aw = (pa < pb) or (pa == pb and da <= db)
        return {
            "task_id": tid,
            "status": "valid",
            "a_savings": sav,
            "day_delta": da - db,
            "pick_a": aw,
        }

    def fn_render_fil_trk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["out_cnt"], 1, 20000)
        rc = u.int_in(d["ret_cnt"], 0, 20000)
        ov = u.int_in(d["ovr_cnt"], 0, 20000)
        lc = u.int_in(d["lost_cnt"], 0, 20000)
        if None in (oc, rc, ov, lc) or rc + lc > oc or ov > oc - rc:
            return u.inv(tid, "bad_input")
        still = oc - rc
        return {
            "task_id": tid,
            "status": "valid",
            "still_out": still,
            "custody_ok": ov == 0 and lc == 0,
        }

    def fn_render_id_stmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["itm_tot"], 1, 50000)
        ao = u.int_in(d["asg_ok"], 0, 50000)
        so = u.int_in(d["stmp_ok"], 0, 50000)
        dc = u.int_in(d["dup_cnt"], 0, 50000)
        if None in (it, ao, so, dc) or ao > it or so > ao or dc > it:
            return u.inv(tid, "bad_input")
        df = (it - ao) + (it - so) + dc
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": df,
            "stamp_clean": df == 0,
        }

    RENDER_FNS = {
        "onet-24048-write-code-statistical-applications": fn_render_sta_cod,
        "onet-2537-prepare-maintain-review-purchasing-files": fn_render_pur_fil,
        "onet-2538-compare-prices-specifications-delivery-dates": fn_render_bid_cmp,
        "onet-2595-track-removed-files-borrowed-files": fn_render_fil_trk,
        "onet-2601-assign-record-stamp-identification-numbers": fn_render_id_stmp,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_fil_ins(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cab_tot"], 1, 2000)
        in_ = u.int_in(d["insp_n"], 0, 2000)
        ef = u.int_in(d["err_fnd"], 0, 10000)
        fx = u.int_in(d["err_fix"], 0, 10000)
        if None in (ct, in_, ef, fx) or in_ > ct or fx > ef:
            return u.inv(tid, "bad_input")
        unfix = ef - fx
        return {
            "task_id": tid,
            "status": "valid",
            "open_errors": unfix,
            "insp_complete": in_ == ct and unfix == 0,
        }

    def fn_render_frm_des(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fld_tot"], 1, 500)
        lo = u.int_in(d["lbl_ok"], 0, 500)
        ro = u.int_in(d["req_ok"], 0, 500)
        rv = u.int_in(d["rev_ok"], 0, 1)
        if None in (ft, lo, ro, rv) or lo > ft or ro > ft:
            return u.inv(tid, "bad_input")
        gp = (ft - lo) + (ft - ro)
        return {
            "task_id": tid,
            "status": "valid",
            "field_gaps": gp,
            "form_ready": gp == 0 and rv == 1,
        }

    def fn_render_bil_col(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["bil_c"], 0, 10**9)
        pc = u.int_in(d["pay_c"], 0, 10**9)
        cc = u.int_in(d["cr_c"], 0, 10**9)
        fc = u.int_in(d["fee_c"], 0, 10**8)
        if None in (bc, pc, cc, fc):
            return u.inv(tid, "bad_input")
        due = bc + fc - pc - cc
        return {
            "task_id": tid,
            "status": "valid",
            "bal_due_c": due,
            "paid_in_full": due <= 0,
        }

    def fn_render_tty_net(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["msg_tot"], 1, 50000)
        to = u.int_in(d["tx_ok"], 0, 50000)
        ao = u.int_in(d["ack_ok"], 0, 50000)
        rc = u.int_in(d["rty_cnt"], 0, 50000)
        if None in (mt, to, ao, rc) or to > mt or ao > to:
            return u.inv(tid, "bad_input")
        unack = mt - ao
        return {
            "task_id": tid,
            "status": "valid",
            "unack_msgs": unack,
            "link_clean": unack == 0 and rc == 0,
        }

    def fn_render_emg_fil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cal_tot"], 1, 50000)
        lo = u.int_in(d["log_ok"], 0, 50000)
        to = u.int_in(d["ts_ok"], 0, 50000)
        do = u.int_in(d["disp_ok"], 0, 50000)
        if None in (ct, lo, to, do) or lo > ct or to > ct or do > ct:
            return u.inv(tid, "bad_input")
        gp = (ct - lo) + (ct - to) + (ct - do)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gp,
            "emg_complete": gp == 0,
        }

    RENDER_FNS = {
        "onet-2604-perform-periodic-inspections-files-correct": fn_render_fil_ins,
        "onet-2608-design-forms-filing": fn_render_frm_des,
        "onet-2613-compute-bills-collect-payments-make": fn_render_bil_col,
        "onet-2708-enter-update-retrieve-teletype-networks": fn_render_tty_net,
        "onet-2714-maintain-files-relating-emergency-calls": fn_render_emg_fil,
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
