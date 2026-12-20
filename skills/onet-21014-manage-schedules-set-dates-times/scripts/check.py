#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21014-manage-schedules-set-dates-times."""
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

    def fn_check_sch_mgt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["evt_tot"], 1, 2000)
        s = u.int_in(d["set_ok"], 0, 2000)
        c = u.int_in(d["clsh_n"], 0, 2000)
        b = u.int_in(d["buf_min"], 0, 120)
        if any(x is None for x in (e, s, c, b)) or s > e or c > e:
            return u.inv(tid, "bad_input")
        rem = e - s
        return {
            "task_id": tid,
            "status": "valid",
            "unsched_cnt": rem,
            "sched_clean": not (rem >= 1) and not (c >= 1) and not (b < 10),
        }

    def fn_check_app_ver(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["app_tot"], 1, 20000)
        c = u.int_in(d["comp_ok"], 0, 20000)
        a = u.int_in(d["acc_ok"], 0, 20000)
        r = u.int_in(d["rej_cnt"], 0, 20000)
        if any(x is None for x in (t, c, a, r)) or c > t or a > c or r > t:
            return u.inv(tid, "bad_input")

        def rhe(n, q):
            k, rem = divmod(n, q)
            if 2 * rem > q or (2 * rem == q and (k & 1)):
                k += 1
            return k

        rate = rhe(a * 100, t)
        return {
            "task_id": tid,
            "status": "valid",
            "ready_pct": rate,
            "queue_clean": not (a < t) and not (r >= 1),
        }

    def fn_check_fid_ver(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["doc_tot"], 1, 5000)
        s = u.int_in(d["seal_ok"], 0, 5000)
        m = u.int_in(d["mrz_ok"], 0, 5000)
        e = u.int_in(d["exp_cnt"], 0, 5000)
        if any(x is None for x in (t, s, m, e)) or s > t or m > t or e > t:
            return u.inv(tid, "bad_input")
        bad = 2 * t - s - m + e
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "auth_pass": not (bad >= 1),
        }

    def fn_check_mtg_min(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mtg_tot"], 1, 500)
        r = u.int_in(d["rec_ok"], 0, 500)
        e = u.int_in(d["ed_ok"], 0, 500)
        ds = u.int_in(d["dist_ok"], 0, 500)
        if any(x is None for x in (m, r, e, ds)) or r > m or e > r or ds > e:
            return u.inv(tid, "bad_input")
        tot = 3 * m - (r + e + ds)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "mins_done": not (tot >= 1),
        }

    def fn_check_vit_fsc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rec_tot"], 1, 50000)
        b = u.int_in(d["bal_ok"], 0, 50000)
        s = u.int_in(d["seal_ok"], 0, 50000)
        k = u.int_in(d["bkp_ok"], 0, 1)
        if any(x is None for x in (r, b, s, k)) or b > r or s > r:
            return u.inv(tid, "bad_input")
        bad = 2 * r - (b + s)
        return {
            "task_id": tid,
            "status": "valid",
            "rec_gaps": bad,
            "vault_ok": not (bad >= 1) and (k > 0),
        }

    CHECK_FNS = {
        "onet-21014-manage-schedules-set-dates-times": fn_check_sch_mgt,
        "onet-23267-evaluate-applications-verify-completeness-accurac": fn_check_app_ver,
        "onet-23268-verify-authenticity-documents-foreign-identificat": fn_check_fid_ver,
        "onet-23269-record-edit-minutes-meetings-distribute": fn_check_mtg_min,
        "onet-23272-record-maintain-vital-fiscal-records": fn_check_vit_fsc,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_lic_cod(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["app_tot"], 1, 20000)
        c = u.int_in(d["cod_ok"], 0, 20000)
        e = u.int_in(d["ent_ok"], 0, 20000)
        b = u.int_in(d["err_cnt"], 0, 20000)
        if any(x is None for x in (a, c, e, b)) or c > a or e > c or b > a:
            return u.inv(tid, "bad_input")
        tot = 2 * a - c - e + b
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": tot,
            "batch_clean": not (tot >= 1),
        }

    def fn_check_bud_ast(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bud_usd"], 100, 10**9)
        s = u.int_in(d["spn_usd"], 0, 10**9)
        e = u.int_in(d["enc_usd"], 0, 10**9)
        r = u.int_in(d["res_usd"], 0, 10**9)
        if any(x is None for x in (b, s, e, r)):
            return u.inv(tid, "bad_input")
        used = s + e
        free = b - used
        return {
            "task_id": tid,
            "status": "valid",
            "committed_usd": used,
            "unenc_usd": free,
            "reserve_intact": not (free < r),
        }

    def fn_check_crt_out(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cas_tot"], 1, 5000)
        o = u.int_in(d["ord_ok"], 0, 5000)
        k = u.int_in(d["dkt_ok"], 0, 5000)
        s = u.int_in(d["seal_ok"], 0, 5000)
        if any(x is None for x in (c, o, k, s)) or o > c or k > c or s > c:
            return u.inv(tid, "bad_input")
        tot = 3 * c - (o + k + s)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "docket_done": not (tot >= 1),
        }

    def fn_check_crt_sub(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fil_tot"], 1, 5000)
        s = u.int_in(d["sig_ok"], 0, 5000)
        p = u.int_in(d["fee_ok"], 0, 5000)
        b = u.int_in(d["def_cnt"], 0, 5000)
        if any(x is None for x in (f, s, p, b)) or s > f or p > f or b > f:
            return u.inv(tid, "bad_input")
        tot = 2 * f - s - p + b
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": tot,
            "filings_accept": not (tot >= 1),
        }

    def fn_check_prm_iss(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_tot"], 1, 5000)
        i = u.int_in(d["id_ok"], 0, 5000)
        f = u.int_in(d["fee_ok"], 0, 5000)
        s = u.int_in(d["iss_cnt"], 0, 5000)
        if any(x is None for x in (r, i, f, s)) or i > r or f > r:
            return u.inv(tid, "bad_input")
        cap = i if i <= f else f
        if s > cap:
            return u.inv(tid, "bad_input")
        rem = cap - s
        return {
            "task_id": tid,
            "status": "valid",
            "ready_to_issue": rem,
            "all_issued": not (s < r),
        }

    CHECK_FNS = {
        "onet-23277-code-license-applications-entry-computers": fn_check_lic_cod,
        "onet-23279-perform-budgeting-duties-assisting-budget": fn_check_bud_ast,
        "onet-23281-prepare-documents-recording-outcomes-court": fn_check_crt_out,
        "onet-23282-examine-legal-documents-submitted-courts": fn_check_crt_sub,
        "onet-23294-issue-various-permits-licenses-marriage": fn_check_prm_iss,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_sta_cod(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mod_tot"], 1, 500)
        t = u.int_in(d["tst_ok"], 0, 500)
        s = u.int_in(d["seed_ok"], 0, 500)
        l = u.int_in(d["lint_ok"], 0, 500)
        if any(x is None for x in (m, t, s, l)) or t > m or s > m or l > m:
            return u.inv(tid, "bad_input")
        tot = 3 * m - (t + s + l)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "code_ready": not (tot >= 1),
        }

    def fn_check_pur_fil(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["po_tot"], 1, 10000)
        q = u.int_in(d["req_ok"], 0, 10000)
        r = u.int_in(d["rcv_ok"], 0, 10000)
        i = u.int_in(d["inv_ok"], 0, 10000)
        if any(x is None for x in (p, q, r, i)) or q > p or r > p or i > p:
            return u.inv(tid, "bad_input")
        tot = 3 * p - (q + r + i)
        return {
            "task_id": tid,
            "status": "valid",
            "match_gaps": tot,
            "three_way_ok": not (tot >= 1),
        }

    def fn_check_bid_cmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["prc_a"], 1, 10**8)
        b = u.int_in(d["prc_b"], 1, 10**8)
        t1 = u.int_in(d["day_a"], 1, 365)
        t2 = u.int_in(d["day_b"], 1, 365)
        if any(x is None for x in (a, b, t1, t2)):
            return u.inv(tid, "bad_input")
        diff = b - a
        if a != b:
            win = a < b
        else:
            win = not (t1 > t2)
        return {
            "task_id": tid,
            "status": "valid",
            "a_savings": diff,
            "day_delta": t1 - t2,
            "pick_a": win,
        }

    def fn_check_fil_trk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["out_cnt"], 1, 20000)
        r = u.int_in(d["ret_cnt"], 0, 20000)
        v = u.int_in(d["ovr_cnt"], 0, 20000)
        l = u.int_in(d["lost_cnt"], 0, 20000)
        if any(x is None for x in (o, r, v, l)) or r + l > o or v > (o - r):
            return u.inv(tid, "bad_input")
        open_f = o - r
        return {
            "task_id": tid,
            "status": "valid",
            "still_out": open_f,
            "custody_ok": not (v >= 1) and not (l >= 1),
        }

    def fn_check_id_stmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["itm_tot"], 1, 50000)
        a = u.int_in(d["asg_ok"], 0, 50000)
        s = u.int_in(d["stmp_ok"], 0, 50000)
        p = u.int_in(d["dup_cnt"], 0, 50000)
        if any(x is None for x in (i, a, s, p)) or a > i or s > a or p > i:
            return u.inv(tid, "bad_input")
        bad = 2 * i - a - s + p
        return {
            "task_id": tid,
            "status": "valid",
            "defect_sum": bad,
            "stamp_clean": not (bad >= 1),
        }

    CHECK_FNS = {
        "onet-24048-write-code-statistical-applications": fn_check_sta_cod,
        "onet-2537-prepare-maintain-review-purchasing-files": fn_check_pur_fil,
        "onet-2538-compare-prices-specifications-delivery-dates": fn_check_bid_cmp,
        "onet-2595-track-removed-files-borrowed-files": fn_check_fil_trk,
        "onet-2601-assign-record-stamp-identification-numbers": fn_check_id_stmp,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_fil_ins(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cab_tot"], 1, 2000)
        n = u.int_in(d["insp_n"], 0, 2000)
        e = u.int_in(d["err_fnd"], 0, 10000)
        f = u.int_in(d["err_fix"], 0, 10000)
        if any(x is None for x in (c, n, e, f)) or n > c or f > e:
            return u.inv(tid, "bad_input")
        rem = e - f
        return {
            "task_id": tid,
            "status": "valid",
            "open_errors": rem,
            "insp_complete": not (n < c) and not (rem >= 1),
        }

    def fn_check_frm_des(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fld_tot"], 1, 500)
        l = u.int_in(d["lbl_ok"], 0, 500)
        r = u.int_in(d["req_ok"], 0, 500)
        v = u.int_in(d["rev_ok"], 0, 1)
        if any(x is None for x in (f, l, r, v)) or l > f or r > f:
            return u.inv(tid, "bad_input")
        bad = 2 * f - (l + r)
        return {
            "task_id": tid,
            "status": "valid",
            "field_gaps": bad,
            "form_ready": not (bad >= 1) and (v > 0),
        }

    def fn_check_bil_col(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bil_c"], 0, 10**9)
        p = u.int_in(d["pay_c"], 0, 10**9)
        c = u.int_in(d["cr_c"], 0, 10**9)
        f = u.int_in(d["fee_c"], 0, 10**8)
        if any(x is None for x in (b, p, c, f)):
            return u.inv(tid, "bad_input")
        rem = (b + f) - (p + c)
        return {
            "task_id": tid,
            "status": "valid",
            "bal_due_c": rem,
            "paid_in_full": not (rem >= 1),
        }

    def fn_check_tty_net(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["msg_tot"], 1, 50000)
        t = u.int_in(d["tx_ok"], 0, 50000)
        a = u.int_in(d["ack_ok"], 0, 50000)
        r = u.int_in(d["rty_cnt"], 0, 50000)
        if any(x is None for x in (m, t, a, r)) or t > m or a > t:
            return u.inv(tid, "bad_input")
        pend = m - a
        return {
            "task_id": tid,
            "status": "valid",
            "unack_msgs": pend,
            "link_clean": not (pend >= 1) and not (r >= 1),
        }

    def fn_check_emg_fil(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cal_tot"], 1, 50000)
        l = u.int_in(d["log_ok"], 0, 50000)
        t = u.int_in(d["ts_ok"], 0, 50000)
        ds = u.int_in(d["disp_ok"], 0, 50000)
        if any(x is None for x in (c, l, t, ds)) or l > c or t > c or ds > c:
            return u.inv(tid, "bad_input")
        tot = 3 * c - (l + t + ds)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "emg_complete": not (tot >= 1),
        }

    CHECK_FNS = {
        "onet-2604-perform-periodic-inspections-files-correct": fn_check_fil_ins,
        "onet-2608-design-forms-filing": fn_check_frm_des,
        "onet-2613-compute-bills-collect-payments-make": fn_check_bil_col,
        "onet-2708-enter-update-retrieve-teletype-networks": fn_check_tty_net,
        "onet-2714-maintain-files-relating-emergency-calls": fn_check_emg_fil,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Manage schedules and set dates, times, and locations for meetings and appointments": "onet-21014-manage-schedules-set-dates-times",
  "Evaluate information on applications to verify completeness and accuracy and": "onet-23267-evaluate-applications-verify-completeness-accurac",
  "Verify the authenticity of documents, such as foreign identification or immigration documents": "onet-23268-verify-authenticity-documents-foreign-identificat",
  "Record and edit the minutes of meetings and distribute to appropriate officials or staff members": "onet-23269-record-edit-minutes-meetings-distribute",
  "Record and maintain all vital and fiscal records and accounts": "onet-23272-record-maintain-vital-fiscal-records",
  "Code information on license applications for entry into computers": "onet-23277-code-license-applications-entry-computers",
  "Perform budgeting duties, such as assisting in budget preparation, expenditure review, or budget administration": "onet-23279-perform-budgeting-duties-assisting-budget",
  "Prepare documents recording the outcomes of court proceedings": "onet-23281-prepare-documents-recording-outcomes-court",
  "Examine legal documents submitted to courts for adherence to laws or court procedures": "onet-23282-examine-legal-documents-submitted-courts",
  "Issue various permits and licenses": "onet-23294-issue-various-permits-licenses-marriage",
  "Write code for statistical applications": "onet-24048-write-code-statistical-applications",
  "Prepare, maintain, and review purchasing files, reports and price lists": "onet-2537-prepare-maintain-review-purchasing-files",
  "Compare prices, specifications, and delivery dates to determine the best bid among potential suppliers": "onet-2538-compare-prices-specifications-delivery-dates",
  "Track materials removed from files to ensure that borrowed files are returned": "onet-2595-track-removed-files-borrowed-files",
  "Assign and record or stamp identification numbers or codes to index materials for filing": "onet-2601-assign-record-stamp-identification-numbers",
  "Perform periodic inspections of materials or files to ensure correct placement, legibility, or proper condition": "onet-2604-perform-periodic-inspections-files-correct",
  "Design forms related to filing systems": "onet-2608-design-forms-filing",
  "Compute bills, collect payments, and make change for guests": "onet-2613-compute-bills-collect-payments-make",
  "Enter, update, and retrieve information": "onet-2708-enter-update-retrieve-teletype-networks",
  "Maintain files of information relating to emergency calls": "onet-2714-maintain-files-relating-emergency-calls"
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
