#!/usr/bin/env python3
"""Deterministic renderer for onet-2034-schedule-appointments-patients."""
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
  "onet-2034-schedule-appointments-patients": "onet-2034-schedule-appointments-patients",
  "onet-20406-update-troubleshoot-pharmacy-databases": "onet-20406-update-troubleshoot-pharmacy-databases",
  "onet-20416-design-evaluation-programs-regarding-quality": "onet-20416-design-evaluation-programs-regarding-quality",
  "onet-20417-design-patient-education-programs-include": "onet-20417-design-patient-education-programs-include",
  "onet-2054-perform-clerical-tasks-filing-compiling": "onet-2054-perform-clerical-tasks-filing-compiling",
  "onet-2057-prepare-maintain-record-records-inventories": "onet-2057-prepare-maintain-record-records-inventories",
  "onet-20570-develop-implement-monitor-quality-control": "onet-20570-develop-implement-monitor-quality-control",
  "onet-20573-archive-case-documentation-study-required": "onet-20573-archive-case-documentation-study-required",
  "onet-2058-process-medical-insurance-claims-posting": "onet-2058-process-medical-insurance-claims-posting",
  "onet-22717-collect-record-patient-medical-history": "onet-22717-collect-record-patient-medical-history",
  "onet-22778-compile-maintain-records-preventive-maintenance": "onet-22778-compile-maintain-records-preventive-maintenance",
  "onet-22833-calculate-verify-calculations-prescribed-radiatio": "onet-22833-calculate-verify-calculations-prescribed-radiatio",
  "onet-22837-design-arrangement-radiation-fields-reduce": "onet-22837-design-arrangement-radiation-fields-reduce",
  "onet-22849-record-patient-radiation-doses-administered": "onet-22849-record-patient-radiation-doses-administered",
  "onet-22878-compile-maintain-patients-medical-records": "onet-22878-compile-maintain-patients-medical-records",
  "onet-22881-identify-compile-abstract-code-patient": "onet-22881-identify-compile-abstract-code-patient",
  "onet-22882-maintain-operate-variety-health-record": "onet-22882-maintain-operate-variety-health-record",
  "onet-22885-process-patient-admission-discharge-documents": "onet-22885-process-patient-admission-discharge-documents",
  "onet-22890-review-records-completeness-accuracy-compliance": "onet-22890-review-records-completeness-accuracy-compliance",
  "onet-22891-scan-patients-health-records-electronic": "onet-22891-scan-patients-health-records-electronic"
}
REQ_FIELDS = {
  "onet-2034-schedule-appointments-patients": [
    "slots",
    "booked",
    "no_show"
  ],
  "onet-20406-update-troubleshoot-pharmacy-databases": [
    "records",
    "updated",
    "err_cnt"
  ],
  "onet-20416-design-evaluation-programs-regarding-quality": [
    "audits",
    "passed",
    "min_bps"
  ],
  "onet-20417-design-patient-education-programs-include": [
    "patients",
    "enrolled",
    "done_cnt"
  ],
  "onet-2054-perform-clerical-tasks-filing-compiling": [
    "rx_cnt",
    "filed",
    "missing_rx"
  ],
  "onet-2057-prepare-maintain-record-records-inventories": [
    "beg_qty",
    "rcvd",
    "used_q",
    "min_par"
  ],
  "onet-20570-develop-implement-monitor-quality-control": [
    "tests",
    "in_spec",
    "crit_fail"
  ],
  "onet-20573-archive-case-documentation-study-required": [
    "cases",
    "archived",
    "ret_yrs",
    "age_yrs"
  ],
  "onet-2058-process-medical-insurance-claims-posting": [
    "bill_c",
    "allow_c",
    "copay_c",
    "ins_bps"
  ],
  "onet-22717-collect-record-patient-medical-history": [
    "fields",
    "filled",
    "allerg_cnt"
  ],
  "onet-22778-compile-maintain-records-preventive-maintenance": [
    "instrs",
    "pm_done",
    "cal_pass"
  ],
  "onet-22833-calculate-verify-calculations-prescribed-radiatio": [
    "tot_cgy",
    "fracs",
    "calc_cgy"
  ],
  "onet-22837-design-arrangement-radiation-fields-reduce": [
    "tgt_cgy",
    "oar_cgy",
    "oar_lim"
  ],
  "onet-22849-record-patient-radiation-doses-administered": [
    "presc_cgy",
    "given_cgy",
    "rem_fracs"
  ],
  "onet-22878-compile-maintain-patients-medical-records": [
    "charts",
    "signed",
    "defic_cnt"
  ],
  "onet-22881-identify-compile-abstract-code-patient": [
    "charts",
    "coded",
    "code_err"
  ],
  "onet-22882-maintain-operate-variety-health-record": [
    "recs",
    "indexed",
    "dup_mrn"
  ],
  "onet-22885-process-patient-admission-discharge-documents": [
    "admits",
    "disch",
    "bed_cap"
  ],
  "onet-22890-review-records-completeness-accuracy-compliance": [
    "audited",
    "comp_ok",
    "acc_ok"
  ],
  "onet-22891-scan-patients-health-records-electronic": [
    "pages",
    "scanned",
    "qc_fail"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-2034-schedule-appointments-patients": [
    "booked",
    "no_show",
    "slots"
  ],
  "onet-20406-update-troubleshoot-pharmacy-databases": [
    "err_cnt",
    "records",
    "updated"
  ],
  "onet-20416-design-evaluation-programs-regarding-quality": [
    "audits",
    "min_bps",
    "passed"
  ],
  "onet-20417-design-patient-education-programs-include": [
    "done_cnt",
    "enrolled",
    "patients"
  ],
  "onet-2054-perform-clerical-tasks-filing-compiling": [
    "filed",
    "missing_rx",
    "rx_cnt"
  ],
  "onet-2057-prepare-maintain-record-records-inventories": [
    "beg_qty",
    "min_par",
    "rcvd",
    "used_q"
  ],
  "onet-20570-develop-implement-monitor-quality-control": [
    "crit_fail",
    "in_spec",
    "tests"
  ],
  "onet-20573-archive-case-documentation-study-required": [
    "age_yrs",
    "archived",
    "cases",
    "ret_yrs"
  ],
  "onet-2058-process-medical-insurance-claims-posting": [
    "allow_c",
    "bill_c",
    "copay_c",
    "ins_bps"
  ],
  "onet-22717-collect-record-patient-medical-history": [
    "allerg_cnt",
    "fields",
    "filled"
  ],
  "onet-22778-compile-maintain-records-preventive-maintenance": [
    "cal_pass",
    "instrs",
    "pm_done"
  ],
  "onet-22833-calculate-verify-calculations-prescribed-radiatio": [
    "calc_cgy",
    "fracs",
    "tot_cgy"
  ],
  "onet-22837-design-arrangement-radiation-fields-reduce": [
    "oar_cgy",
    "oar_lim",
    "tgt_cgy"
  ],
  "onet-22849-record-patient-radiation-doses-administered": [
    "given_cgy",
    "presc_cgy",
    "rem_fracs"
  ],
  "onet-22878-compile-maintain-patients-medical-records": [
    "charts",
    "defic_cnt",
    "signed"
  ],
  "onet-22881-identify-compile-abstract-code-patient": [
    "charts",
    "code_err",
    "coded"
  ],
  "onet-22882-maintain-operate-variety-health-record": [
    "dup_mrn",
    "indexed",
    "recs"
  ],
  "onet-22885-process-patient-admission-discharge-documents": [
    "admits",
    "bed_cap",
    "disch"
  ],
  "onet-22890-review-records-completeness-accuracy-compliance": [
    "acc_ok",
    "audited",
    "comp_ok"
  ],
  "onet-22891-scan-patients-health-records-electronic": [
    "pages",
    "qc_fail",
    "scanned"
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

    def fn_render_pat_apt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["slots"], 1, 10**5)
        bk = u.int_in(d["booked"], 0, 10**5)
        ns = u.int_in(d["no_show"], 0, 10**5)
        if None in (sl, bk, ns) or bk > sl or ns > bk:
            return u.inv(tid, "bad_input")
        seen = bk - ns
        ub = u.div_he(seen * 10000, sl)
        return {
            "task_id": tid,
            "status": "valid",
            "open_slots": sl - bk,
            "seen_cnt": seen,
            "util_bps": ub,
        }

    def fn_render_phm_db(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["records"], 1, 10**7)
        up = u.int_in(d["updated"], 0, 10**7)
        er = u.int_in(d["err_cnt"], 0, 10**7)
        if None in (rc, up, er) or up > rc or er > rc:
            return u.inv(tid, "bad_input")
        eb = u.div_he(er * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_rec": rc - up,
            "err_bps": eb,
            "healthy": er == 0 and up == rc,
        }

    def fn_render_nrs_evl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        au = u.int_in(d["audits"], 1, 10**5)
        ps = u.int_in(d["passed"], 0, 10**5)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (au, ps, mb) or ps > au:
            return u.inv(tid, "bad_input")
        pb = u.div_he(ps * 10000, au)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": au - ps,
            "pass_bps": pb,
            "meets_std": pb >= mb,
        }

    def fn_render_pat_edu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["patients"], 1, 10**6)
        en = u.int_in(d["enrolled"], 1, 10**6)
        dn = u.int_in(d["done_cnt"], 0, 10**6)
        if None in (pt, en, dn) or en > pt or dn > en:
            return u.inv(tid, "bad_input")
        eb = u.div_he(en * 10000, pt)
        cb = u.div_he(dn * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "enroll_bps": eb,
            "comp_bps": cb,
            "dropouts": en - dn,
        }

    def fn_render_rx_file(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rx = u.int_in(d["rx_cnt"], 1, 10**6)
        fl = u.int_in(d["filed"], 0, 10**6)
        ms = u.int_in(d["missing_rx"], 0, 10**6)
        if None in (rx, fl, ms) or fl + ms > rx:
            return u.inv(tid, "bad_input")
        fb = u.div_he(fl * 10000, rx)
        return {
            "task_id": tid,
            "status": "valid",
            "unfiled": rx - fl,
            "filed_bps": fb,
            "complete": fl == rx and ms == 0,
        }

    RENDER_FNS = {
        "onet-2034-schedule-appointments-patients": fn_render_pat_apt,
        "onet-20406-update-troubleshoot-pharmacy-databases": fn_render_phm_db,
        "onet-20416-design-evaluation-programs-regarding-quality": fn_render_nrs_evl,
        "onet-20417-design-patient-education-programs-include": fn_render_pat_edu,
        "onet-2054-perform-clerical-tasks-filing-compiling": fn_render_rx_file,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_med_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["beg_qty"], 0, 10**7)
        rc = u.int_in(d["rcvd"], 0, 10**7)
        us = u.int_in(d["used_q"], 0, 10**7)
        mp = u.int_in(d["min_par"], 1, 10**7)
        if None in (bg, rc, us, mp) or us > bg + rc:
            return u.inv(tid, "bad_input")
        end = bg + rc - us
        ord_q = max(0, mp - end)
        return {
            "task_id": tid,
            "status": "valid",
            "end_qty": end,
            "reorder_q": ord_q,
            "below_par": end < mp,
        }

    def fn_render_qa_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["tests"], 1, 10**6)
        sp = u.int_in(d["in_spec"], 0, 10**6)
        cf = u.int_in(d["crit_fail"], 0, 10**6)
        if None in (ts, sp, cf) or sp > ts or cf > ts - sp:
            return u.inv(tid, "bad_input")
        pb = u.div_he(sp * 10000, ts)
        return {
            "task_id": tid,
            "status": "valid",
            "out_spec": ts - sp,
            "pass_bps": pb,
            "release_ok": cf == 0 and pb >= 9500,
        }

    def fn_render_arc_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cases"], 1, 10**6)
        ar = u.int_in(d["archived"], 0, 10**6)
        ry = u.int_in(d["ret_yrs"], 1, 100)
        ay = u.int_in(d["age_yrs"], 0, 150)
        if None in (cs, ar, ry, ay) or ar > cs:
            return u.inv(tid, "bad_input")
        ab = u.div_he(ar * 10000, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_arc": cs - ar,
            "arc_bps": ab,
            "purge_elig": ay >= ry,
        }

    def fn_render_ins_clm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["bill_c"], 1, 10**10)
        al = u.int_in(d["allow_c"], 1, 10**10)
        cp = u.int_in(d["copay_c"], 0, 10**9)
        ib = u.int_in(d["ins_bps"], 0, 10000)
        if None in (bl, al, cp, ib) or al > bl or cp > al:
            return u.inv(tid, "bad_input")
        wo = bl - al
        rem = al - cp
        ip = u.div_he(rem * ib, 10000)
        pd = cp + (rem - ip)
        return {
            "task_id": tid,
            "status": "valid",
            "writeoff_c": wo,
            "ins_pay": ip,
            "pat_due": pd,
        }

    def fn_render_pat_hst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["fields"], 1, 1000)
        fd = u.int_in(d["filled"], 0, 1000)
        al = u.int_in(d["allerg_cnt"], 0, 100)
        if None in (fl, fd, al) or fd > fl:
            return u.inv(tid, "bad_input")
        cb = u.div_he(fd * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_f": fl - fd,
            "comp_bps": cb,
            "flag_allerg": al > 0,
        }

    RENDER_FNS = {
        "onet-2057-prepare-maintain-record-records-inventories": fn_render_med_inv,
        "onet-20570-develop-implement-monitor-quality-control": fn_render_qa_mon,
        "onet-20573-archive-case-documentation-study-required": fn_render_arc_doc,
        "onet-2058-process-medical-insurance-claims-posting": fn_render_ins_clm,
        "onet-22717-collect-record-patient-medical-history": fn_render_pat_hst,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_pm_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ins = u.int_in(d["instrs"], 1, 10**5)
        pm = u.int_in(d["pm_done"], 0, 10**5)
        cp = u.int_in(d["cal_pass"], 0, 10**5)
        if None in (ins, pm, cp) or pm > ins or cp > ins:
            return u.inv(tid, "bad_input")
        pb = u.div_he(pm * 10000, ins)
        return {
            "task_id": tid,
            "status": "valid",
            "overdue_pm": ins - pm,
            "pm_bps": pb,
            "all_ready": pm == ins and cp == ins,
        }

    def fn_render_rad_dos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tot_cgy"], 100, 100000)
        fr = u.int_in(d["fracs"], 1, 100)
        cc = u.int_in(d["calc_cgy"], 1, 10000)
        if None in (tc, fr, cc):
            return u.inv(tid, "bad_input")
        pf = u.div_he(tc, fr)
        df = cc - pf
        return {
            "task_id": tid,
            "status": "valid",
            "exp_frac": pf,
            "diff_cgy": df,
            "within_tol": abs(df) <= 5,
        }

    def fn_render_rad_fld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tg = u.int_in(d["tgt_cgy"], 100, 100000)
        oa = u.int_in(d["oar_cgy"], 0, 100000)
        ol = u.int_in(d["oar_lim"], 1, 100000)
        if None in (tg, oa, ol):
            return u.inv(tid, "bad_input")
        ob = u.div_he(oa * 10000, tg)
        return {
            "task_id": tid,
            "status": "valid",
            "oar_bps": ob,
            "margin_cgy": ol - oa,
            "safe_plan": oa <= ol,
        }

    def fn_render_rad_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["presc_cgy"], 100, 100000)
        gc = u.int_in(d["given_cgy"], 0, 100000)
        rf = u.int_in(d["rem_fracs"], 1, 100)
        if None in (pc, gc, rf) or gc > pc:
            return u.inv(tid, "bad_input")
        rem = pc - gc
        nxt = u.div_he(rem, rf)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cgy": rem,
            "per_rem_frac": nxt,
            "done_bps": u.div_he(gc * 10000, pc),
        }

    def fn_render_med_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["charts"], 1, 10**6)
        sg = u.int_in(d["signed"], 0, 10**6)
        df = u.int_in(d["defic_cnt"], 0, 10**6)
        if None in (ch, sg, df) or sg > ch:
            return u.inv(tid, "bad_input")
        sb = u.div_he(sg * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned": ch - sg,
            "sign_bps": sb,
            "clean_batch": sg == ch and df == 0,
        }

    RENDER_FNS = {
        "onet-22778-compile-maintain-records-preventive-maintenance": fn_render_pm_rec,
        "onet-22833-calculate-verify-calculations-prescribed-radiatio": fn_render_rad_dos,
        "onet-22837-design-arrangement-radiation-fields-reduce": fn_render_rad_fld,
        "onet-22849-record-patient-radiation-doses-administered": fn_render_rad_log,
        "onet-22878-compile-maintain-patients-medical-records": fn_render_med_rec,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_him_cod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["charts"], 1, 10**6)
        cd = u.int_in(d["coded"], 1, 10**6)
        er = u.int_in(d["code_err"], 0, 10**6)
        if None in (ch, cd, er) or cd > ch or er > cd:
            return u.inv(tid, "bad_input")
        ab = u.div_he((cd - er) * 10000, cd)
        return {
            "task_id": tid,
            "status": "valid",
            "backlog": ch - cd,
            "acc_bps": ab,
            "meets_acc": ab >= 9500,
        }

    def fn_render_ehr_idx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["recs"], 1, 10**7)
        ix = u.int_in(d["indexed"], 0, 10**7)
        dm = u.int_in(d["dup_mrn"], 0, 10**6)
        if None in (rc, ix, dm) or ix > rc or dm > rc:
            return u.inv(tid, "bad_input")
        ib = u.div_he(ix * 10000, rc)
        db = u.div_he(dm * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "idx_bps": ib,
            "dup_bps": db,
            "clean_mpi": db <= 100 and ix == rc,
        }

    def fn_render_adm_dis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ad = u.int_in(d["admits"], 0, 10**5)
        ds = u.int_in(d["disch"], 0, 10**5)
        bc = u.int_in(d["bed_cap"], 1, 10**5)
        if None in (ad, ds, bc) or ds > ad:
            return u.inv(tid, "bad_input")
        cen = ad - ds
        ob = u.div_he(cen * 10000, bc)
        return {
            "task_id": tid,
            "status": "valid",
            "net_census": cen,
            "occ_bps": ob,
            "over_cap": cen > bc,
        }

    def fn_render_rec_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        au = u.int_in(d["audited"], 1, 10**6)
        co = u.int_in(d["comp_ok"], 0, 10**6)
        ao = u.int_in(d["acc_ok"], 0, 10**6)
        if None in (au, co, ao) or co > au or ao > au:
            return u.inv(tid, "bad_input")
        cb = u.div_he(co * 10000, au)
        ab = u.div_he(ao * 10000, au)
        return {
            "task_id": tid,
            "status": "valid",
            "comp_bps": cb,
            "acc_bps": ab,
            "compliant": cb >= 9500 and ab >= 9500,
        }

    def fn_render_rec_scn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 10**7)
        sc = u.int_in(d["scanned"], 1, 10**7)
        qf = u.int_in(d["qc_fail"], 0, 10**7)
        if None in (pg, sc, qf) or sc > pg or qf > sc:
            return u.inv(tid, "bad_input")
        good = sc - qf
        gb = u.div_he(good * 10000, pg)
        return {
            "task_id": tid,
            "status": "valid",
            "good_pages": good,
            "rem_pages": pg - good,
            "done_bps": gb,
        }

    RENDER_FNS = {
        "onet-22881-identify-compile-abstract-code-patient": fn_render_him_cod,
        "onet-22882-maintain-operate-variety-health-record": fn_render_ehr_idx,
        "onet-22885-process-patient-admission-discharge-documents": fn_render_adm_dis,
        "onet-22890-review-records-completeness-accuracy-compliance": fn_render_rec_cmp,
        "onet-22891-scan-patients-health-records-electronic": fn_render_rec_scn,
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
