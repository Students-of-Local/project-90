#!/usr/bin/env python3
"""Clean-room independent verifier for onet-2034-schedule-appointments-patients."""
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

    def fn_check_pat_apt(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["slots"], 1, 10**5)
        b = u.int_in(d["booked"], 0, 10**5)
        n = u.int_in(d["no_show"], 0, 10**5)
        if any(x is None for x in (s, b, n)) or b > s or n > b:
            return u.inv(tid, "bad_input")
        free = s - b
        kept = b - n
        rate = rhe(10000 * kept, s)
        return {
            "task_id": tid,
            "status": "valid",
            "open_slots": free,
            "seen_cnt": kept,
            "util_bps": rate,
        }

    def fn_check_phm_db(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["records"], 1, 10**7)
        p = u.int_in(d["updated"], 0, 10**7)
        e = u.int_in(d["err_cnt"], 0, 10**7)
        if any(v is None for v in (r, p, e)) or p > r or e > r:
            return u.inv(tid, "bad_input")
        rem = r - p
        rate = he(10000 * e, r)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_rec": rem,
            "err_bps": rate,
            "healthy": (rem + e) == 0,
        }

    def fn_check_nrs_evl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["audits"], 1, 10**5)
        p = u.int_in(d["passed"], 0, 10**5)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(x is None for x in (a, p, m)) or p > a:
            return u.inv(tid, "bad_input")
        bad = a - p
        rate = rhe(10000 * p, a)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": bad,
            "pass_bps": rate,
            "meets_std": not (rate < m),
        }

    def fn_check_pat_edu(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["patients"], 1, 10**6)
        e = u.int_in(d["enrolled"], 1, 10**6)
        c = u.int_in(d["done_cnt"], 0, 10**6)
        if any(v is None for v in (p, e, c)) or e > p or c > e:
            return u.inv(tid, "bad_input")
        re_ = he(10000 * e, p)
        rc = he(10000 * c, e)
        return {
            "task_id": tid,
            "status": "valid",
            "enroll_bps": re_,
            "comp_bps": rc,
            "dropouts": e - c,
        }

    def fn_check_rx_file(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["rx_cnt"], 1, 10**6)
        f = u.int_in(d["filed"], 0, 10**6)
        m = u.int_in(d["missing_rx"], 0, 10**6)
        if any(x is None for x in (n, f, m)) or m + f > n:
            return u.inv(tid, "bad_input")
        rem = n - f
        rate = rhe(10000 * f, n)
        return {
            "task_id": tid,
            "status": "valid",
            "unfiled": rem,
            "filed_bps": rate,
            "complete": (rem + m) == 0,
        }

    CHECK_FNS = {
        "onet-2034-schedule-appointments-patients": fn_check_pat_apt,
        "onet-20406-update-troubleshoot-pharmacy-databases": fn_check_phm_db,
        "onet-20416-design-evaluation-programs-regarding-quality": fn_check_nrs_evl,
        "onet-20417-design-patient-education-programs-include": fn_check_pat_edu,
        "onet-2054-perform-clerical-tasks-filing-compiling": fn_check_rx_file,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_med_inv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["beg_qty"], 0, 10**7)
        r = u.int_in(d["rcvd"], 0, 10**7)
        s = u.int_in(d["used_q"], 0, 10**7)
        p = u.int_in(d["min_par"], 1, 10**7)
        if any(x is None for x in (b, r, s, p)) or (b + r) < s:
            return u.inv(tid, "bad_input")
        bal = (r + b) - s
        need = p - bal if p > bal else 0
        return {
            "task_id": tid,
            "status": "valid",
            "end_qty": bal,
            "reorder_q": need,
            "below_par": need > 0,
        }

    def fn_check_qa_mon(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["tests"], 1, 10**6)
        s = u.int_in(d["in_spec"], 0, 10**6)
        c = u.int_in(d["crit_fail"], 0, 10**6)
        if any(v is None for v in (n, s, c)) or s + c > n:
            return u.inv(tid, "bad_input")
        fail = n - s
        rate = rhe(10000 * s, n)
        ok = (c == 0) and (not (rate < 9500))
        return {
            "task_id": tid,
            "status": "valid",
            "out_spec": fail,
            "pass_bps": rate,
            "release_ok": ok,
        }

    def fn_check_arc_doc(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cases"], 1, 10**6)
        a = u.int_in(d["archived"], 0, 10**6)
        r = u.int_in(d["ret_yrs"], 1, 100)
        g = u.int_in(d["age_yrs"], 0, 150)
        if any(x is None for x in (c, a, r, g)) or a > c:
            return u.inv(tid, "bad_input")
        rem = c - a
        rate = he(10000 * a, c)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_arc": rem,
            "arc_bps": rate,
            "purge_elig": not (g < r),
        }

    def fn_check_ins_clm(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bill_c"], 1, 10**10)
        a = u.int_in(d["allow_c"], 1, 10**10)
        c = u.int_in(d["copay_c"], 0, 10**9)
        r = u.int_in(d["ins_bps"], 0, 10000)
        if any(v is None for v in (b, a, c, r)) or a > b or c > a:
            return u.inv(tid, "bad_input")
        adj = b - a
        net = a - c
        pay = rhe(r * net, 10000)
        pat = a - pay
        return {
            "task_id": tid,
            "status": "valid",
            "writeoff_c": adj,
            "ins_pay": pay,
            "pat_due": pat,
        }

    def fn_check_pat_hst(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["fields"], 1, 1000)
        f = u.int_in(d["filled"], 0, 1000)
        a = u.int_in(d["allerg_cnt"], 0, 100)
        if any(x is None for x in (n, f, a)) or f > n:
            return u.inv(tid, "bad_input")
        gap = n - f
        pct = he(10000 * f, n)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_f": gap,
            "comp_bps": pct,
            "flag_allerg": a != 0,
        }

    CHECK_FNS = {
        "onet-2057-prepare-maintain-record-records-inventories": fn_check_med_inv,
        "onet-20570-develop-implement-monitor-quality-control": fn_check_qa_mon,
        "onet-20573-archive-case-documentation-study-required": fn_check_arc_doc,
        "onet-2058-process-medical-insurance-claims-posting": fn_check_ins_clm,
        "onet-22717-collect-record-patient-medical-history": fn_check_pat_hst,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_pm_rec(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["instrs"], 1, 10**5)
        p = u.int_in(d["pm_done"], 0, 10**5)
        c = u.int_in(d["cal_pass"], 0, 10**5)
        if any(x is None for x in (n, p, c)) or p > n or c > n:
            return u.inv(tid, "bad_input")
        due = n - p
        rate = rhe(10000 * p, n)
        return {
            "task_id": tid,
            "status": "valid",
            "overdue_pm": due,
            "pm_bps": rate,
            "all_ready": (due + (n - c)) == 0,
        }

    def fn_check_rad_dos(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tot_cgy"], 100, 100000)
        f = u.int_in(d["fracs"], 1, 100)
        c = u.int_in(d["calc_cgy"], 1, 10000)
        if any(v is None for v in (t, f, c)):
            return u.inv(tid, "bad_input")
        dose = he(t, f)
        gap = c - dose
        mag = gap if gap >= 0 else -gap
        return {
            "task_id": tid,
            "status": "valid",
            "exp_frac": dose,
            "diff_cgy": gap,
            "within_tol": not (mag > 5),
        }

    def fn_check_rad_fld(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tgt_cgy"], 100, 100000)
        o = u.int_in(d["oar_cgy"], 0, 100000)
        l = u.int_in(d["oar_lim"], 1, 100000)
        if any(x is None for x in (t, o, l)):
            return u.inv(tid, "bad_input")
        rat = rhe(10000 * o, t)
        head = l - o
        return {
            "task_id": tid,
            "status": "valid",
            "oar_bps": rat,
            "margin_cgy": head,
            "safe_plan": head >= 0,
        }

    def fn_check_rad_log(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["presc_cgy"], 100, 100000)
        g = u.int_in(d["given_cgy"], 0, 100000)
        r = u.int_in(d["rem_fracs"], 1, 100)
        if any(v is None for v in (p, g, r)) or g > p:
            return u.inv(tid, "bad_input")
        left = p - g
        per_f = he(left, r)
        pct = he(10000 * g, p)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_cgy": left,
            "per_rem_frac": per_f,
            "done_bps": pct,
        }

    def fn_check_med_rec(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["charts"], 1, 10**6)
        s = u.int_in(d["signed"], 0, 10**6)
        f = u.int_in(d["defic_cnt"], 0, 10**6)
        if any(x is None for x in (c, s, f)) or s > c:
            return u.inv(tid, "bad_input")
        rem = c - s
        rate = rhe(10000 * s, c)
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned": rem,
            "sign_bps": rate,
            "clean_batch": (rem + f) == 0,
        }

    CHECK_FNS = {
        "onet-22778-compile-maintain-records-preventive-maintenance": fn_check_pm_rec,
        "onet-22833-calculate-verify-calculations-prescribed-radiatio": fn_check_rad_dos,
        "onet-22837-design-arrangement-radiation-fields-reduce": fn_check_rad_fld,
        "onet-22849-record-patient-radiation-doses-administered": fn_check_rad_log,
        "onet-22878-compile-maintain-patients-medical-records": fn_check_med_rec,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_him_cod(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["charts"], 1, 10**6)
        c = u.int_in(d["coded"], 1, 10**6)
        e = u.int_in(d["code_err"], 0, 10**6)
        if any(x is None for x in (n, c, e)) or c > n or e > c:
            return u.inv(tid, "bad_input")
        rem = n - c
        good = c - e
        rate = rhe(10000 * good, c)
        return {
            "task_id": tid,
            "status": "valid",
            "backlog": rem,
            "acc_bps": rate,
            "meets_acc": not (rate < 9500),
        }

    def fn_check_ehr_idx(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["recs"], 1, 10**7)
        i = u.int_in(d["indexed"], 0, 10**7)
        p = u.int_in(d["dup_mrn"], 0, 10**6)
        if any(v is None for v in (r, i, p)) or i > r or p > r:
            return u.inv(tid, "bad_input")
        ri = he(10000 * i, r)
        rd = he(10000 * p, r)
        ok = (i == r) and (not (rd > 100))
        return {
            "task_id": tid,
            "status": "valid",
            "idx_bps": ri,
            "dup_bps": rd,
            "clean_mpi": ok,
        }

    def fn_check_adm_dis(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["admits"], 0, 10**5)
        s = u.int_in(d["disch"], 0, 10**5)
        b = u.int_in(d["bed_cap"], 1, 10**5)
        if any(x is None for x in (a, s, b)) or s > a:
            return u.inv(tid, "bad_input")
        cur = a - s
        rate = rhe(10000 * cur, b)
        return {
            "task_id": tid,
            "status": "valid",
            "net_census": cur,
            "occ_bps": rate,
            "over_cap": cur - b > 0,
        }

    def fn_check_rec_cmp(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["audited"], 1, 10**6)
        c = u.int_in(d["comp_ok"], 0, 10**6)
        a = u.int_in(d["acc_ok"], 0, 10**6)
        if any(v is None for v in (n, c, a)) or c > n or a > n:
            return u.inv(tid, "bad_input")
        rc = he(10000 * c, n)
        ra = he(10000 * a, n)
        ok = not (rc < 9500 or ra < 9500)
        return {
            "task_id": tid,
            "status": "valid",
            "comp_bps": rc,
            "acc_bps": ra,
            "compliant": ok,
        }

    def fn_check_rec_scn(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pages"], 1, 10**7)
        s = u.int_in(d["scanned"], 1, 10**7)
        f = u.int_in(d["qc_fail"], 0, 10**7)
        if any(x is None for x in (p, s, f)) or s > p or f > s:
            return u.inv(tid, "bad_input")
        ok_p = s - f
        left = p - ok_p
        rate = rhe(10000 * ok_p, p)
        return {
            "task_id": tid,
            "status": "valid",
            "good_pages": ok_p,
            "rem_pages": left,
            "done_bps": rate,
        }

    CHECK_FNS = {
        "onet-22881-identify-compile-abstract-code-patient": fn_check_him_cod,
        "onet-22882-maintain-operate-variety-health-record": fn_check_ehr_idx,
        "onet-22885-process-patient-admission-discharge-documents": fn_check_adm_dis,
        "onet-22890-review-records-completeness-accuracy-compliance": fn_check_rec_cmp,
        "onet-22891-scan-patients-health-records-electronic": fn_check_rec_scn,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Schedule appointments for patients": "onet-2034-schedule-appointments-patients",
  "Update or troubleshoot pharmacy information databases": "onet-20406-update-troubleshoot-pharmacy-databases",
  "Design evaluation programs regarding the quality and effectiveness of nursing practice or organizational systems": "onet-20416-design-evaluation-programs-regarding-quality",
  "Design patient education programs that include information required": "onet-20417-design-patient-education-programs-include",
  "Perform clerical tasks, such as filing, compiling and maintaining prescription records, or composing letters": "onet-2054-perform-clerical-tasks-filing-compiling",
  "Prepare, maintain, and record records of inventories, receipts, purchases, or deliveries": "onet-2057-prepare-maintain-record-records-inventories",
  "Develop, implement, and monitor quality control and quality assurance programs": "onet-20570-develop-implement-monitor-quality-control",
  "Archive case documentation and study materials as required by regulations and laws": "onet-20573-archive-case-documentation-study-required",
  "Process medical insurance claims, posting bill amounts and calculating copayments": "onet-2058-process-medical-insurance-claims-posting",
  "Collect and record patient information": "onet-22717-collect-record-patient-medical-history",
  "Compile and maintain records of preventive maintenance and instrument performance checks according": "onet-22778-compile-maintain-records-preventive-maintenance",
  "Calculate, or verify calculations of, prescribed radiation doses": "onet-22833-calculate-verify-calculations-prescribed-radiatio",
  "Design the arrangement of radiation fields to reduce exposure to critical patient structures": "onet-22837-design-arrangement-radiation-fields-reduce",
  "Record patient information, such as radiation doses administered, in patient records": "onet-22849-record-patient-radiation-doses-administered",
  "Compile and maintain patients' medical records to document condition and treatment and to provide data": "onet-22878-compile-maintain-patients-medical-records",
  "Identify, compile, abstract, and code patient data, using standard classification systems": "onet-22881-identify-compile-abstract-code-patient",
  "Maintain or operate a variety of health record indexes or storage and retrieval systems to collect, classify": "onet-22882-maintain-operate-variety-health-record",
  "Process patient admission or discharge documents": "onet-22885-process-patient-admission-discharge-documents",
  "Review records for completeness, accuracy, and compliance with regulations": "onet-22890-review-records-completeness-accuracy-compliance",
  "Scan patients' health records into electronic formats": "onet-22891-scan-patients-health-records-electronic"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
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
