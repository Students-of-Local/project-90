#!/usr/bin/env python3
"""Clean-room independent verifier for onet-22893-transcribe-medical-reports."""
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
  "onet-22893-transcribe-medical-reports": "onet-22893-transcribe-medical-reports",
  "onet-23915-record-evaluate-patient-family-health": "onet-23915-record-evaluate-patient-family-health",
  "onet-23924-enter-prescription-computer-databases": "onet-23924-enter-prescription-computer-databases",
  "onet-320-develop-policies-food-service-nutritional": "onet-320-develop-policies-food-service-nutritional",
  "onet-322-develop-curriculum-prepare-manuals-visual": "onet-322-develop-curriculum-prepare-manuals-visual",
  "onet-333-write-research-reports-publications-document": "onet-333-write-research-reports-publications-document",
  "onet-396-prepare-submit-reports-charts-treatment": "onet-396-prepare-submit-reports-charts-treatment",
  "onet-4148-calculate-measure-record-radiation-dosage": "onet-4148-calculate-measure-record-radiation-dosage",
  "onet-4155-record-process-results": "onet-4155-record-process-results",
  "onet-4163-develop-treatment-nuclear-medicine-treatment": "onet-4163-develop-treatment-nuclear-medicine-treatment",
  "onet-4203-prepare-orders-instructions-grinding-lenses": "onet-4203-prepare-orders-instructions-grinding-lenses",
  "onet-4205-maintain-records-customer-prescriptions-orders": "onet-4205-maintain-records-customer-prescriptions-orders",
  "onet-4206-perform-administrative-duties-tracking-inventory": "onet-4206-perform-administrative-duties-tracking-inventory",
  "onet-515-record-food-fluid-intake-output": "onet-515-record-food-fluid-intake-output",
  "onet-552-record-treatment-patient-records": "onet-552-record-treatment-patient-records",
  "onet-563-schedule-appointments-prepare-bills-receive": "onet-563-schedule-appointments-prepare-bills-receive",
  "onet-6944-monitor-patients-physical-emotional-well": "onet-6944-monitor-patients-physical-emotional-well",
  "onet-6954-issue-medications-dispensary-maintain-records": "onet-6954-issue-medications-dispensary-maintain-records",
  "onet-7774-collect-record-maintain-patient-medical": "onet-7774-collect-record-maintain-patient-medical",
  "onet-7817-prepare-government-organizational-reports-birth": "onet-7817-prepare-government-organizational-reports-birth"
}
REQ_FIELDS = {
  "onet-22893-transcribe-medical-reports": [
    "lines",
    "err_cnt",
    "turn_hrs",
    "sla_hrs"
  ],
  "onet-23915-record-evaluate-patient-family-health": [
    "kcal_in",
    "kcal_tgt",
    "prot_g",
    "prot_min"
  ],
  "onet-23924-enter-prescription-computer-databases": [
    "rx_tot",
    "entered",
    "flag_cnt"
  ],
  "onet-320-develop-policies-food-service-nutritional": [
    "meals",
    "sod_mg",
    "sod_lim",
    "fiber_g"
  ],
  "onet-322-develop-curriculum-prepare-manuals-visual": [
    "modules",
    "done_mod",
    "aids_cnt"
  ],
  "onet-333-write-research-reports-publications-document": [
    "papers",
    "reviewed",
    "cit_cnt"
  ],
  "onet-396-prepare-submit-reports-charts-treatment": [
    "patients",
    "charted",
    "late_cnt"
  ],
  "onet-4148-calculate-measure-record-radiation-dosage": [
    "rcvd_mbq",
    "used_mbq",
    "disp_mbq"
  ],
  "onet-4155-record-process-results": [
    "procs",
    "recorded",
    "abn_cnt"
  ],
  "onet-4163-develop-treatment-nuclear-medicine-treatment": [
    "wt_kg",
    "mbq_kg",
    "max_mbq"
  ],
  "onet-4203-prepare-orders-instructions-grinding-lenses": [
    "sph_x100",
    "cyl_x100",
    "axis_deg"
  ],
  "onet-4205-maintain-records-customer-prescriptions-orders": [
    "frame_c",
    "lens_c",
    "paid_c"
  ],
  "onet-4206-perform-administrative-duties-tracking-inventory": [
    "skus",
    "in_stock",
    "low_cnt"
  ],
  "onet-515-record-food-fluid-intake-output": [
    "oral_ml",
    "iv_ml",
    "urine_ml",
    "drain_ml"
  ],
  "onet-552-record-treatment-patient-records": [
    "orders",
    "charted",
    "cosigned"
  ],
  "onet-563-schedule-appointments-prepare-bills-receive": [
    "proc_c",
    "ins_c",
    "paid_c"
  ],
  "onet-6944-monitor-patients-physical-emotional-well": [
    "checks",
    "alerts",
    "pain_max"
  ],
  "onet-6954-issue-medications-dispensary-maintain-records": [
    "stock_u",
    "issued_u",
    "ret_u"
  ],
  "onet-7774-collect-record-maintain-patient-medical": [
    "visits",
    "logged",
    "labs_att"
  ],
  "onet-7817-prepare-government-organizational-reports-birth": [
    "pop_k",
    "births",
    "deaths"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-22893-transcribe-medical-reports": [
    "err_cnt",
    "lines",
    "sla_hrs",
    "turn_hrs"
  ],
  "onet-23915-record-evaluate-patient-family-health": [
    "kcal_in",
    "kcal_tgt",
    "prot_g",
    "prot_min"
  ],
  "onet-23924-enter-prescription-computer-databases": [
    "entered",
    "flag_cnt",
    "rx_tot"
  ],
  "onet-320-develop-policies-food-service-nutritional": [
    "fiber_g",
    "meals",
    "sod_lim",
    "sod_mg"
  ],
  "onet-322-develop-curriculum-prepare-manuals-visual": [
    "aids_cnt",
    "done_mod",
    "modules"
  ],
  "onet-333-write-research-reports-publications-document": [
    "cit_cnt",
    "papers",
    "reviewed"
  ],
  "onet-396-prepare-submit-reports-charts-treatment": [
    "charted",
    "late_cnt",
    "patients"
  ],
  "onet-4148-calculate-measure-record-radiation-dosage": [
    "disp_mbq",
    "rcvd_mbq",
    "used_mbq"
  ],
  "onet-4155-record-process-results": [
    "abn_cnt",
    "procs",
    "recorded"
  ],
  "onet-4163-develop-treatment-nuclear-medicine-treatment": [
    "max_mbq",
    "mbq_kg",
    "wt_kg"
  ],
  "onet-4203-prepare-orders-instructions-grinding-lenses": [
    "axis_deg",
    "cyl_x100",
    "sph_x100"
  ],
  "onet-4205-maintain-records-customer-prescriptions-orders": [
    "frame_c",
    "lens_c",
    "paid_c"
  ],
  "onet-4206-perform-administrative-duties-tracking-inventory": [
    "in_stock",
    "low_cnt",
    "skus"
  ],
  "onet-515-record-food-fluid-intake-output": [
    "drain_ml",
    "iv_ml",
    "oral_ml",
    "urine_ml"
  ],
  "onet-552-record-treatment-patient-records": [
    "charted",
    "cosigned",
    "orders"
  ],
  "onet-563-schedule-appointments-prepare-bills-receive": [
    "ins_c",
    "paid_c",
    "proc_c"
  ],
  "onet-6944-monitor-patients-physical-emotional-well": [
    "alerts",
    "checks",
    "pain_max"
  ],
  "onet-6954-issue-medications-dispensary-maintain-records": [
    "issued_u",
    "ret_u",
    "stock_u"
  ],
  "onet-7774-collect-record-maintain-patient-medical": [
    "labs_att",
    "logged",
    "visits"
  ],
  "onet-7817-prepare-government-organizational-reports-birth": [
    "births",
    "deaths",
    "pop_k"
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

    def fn_check_med_trn(tid, d, u):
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
        l = u.int_in(d["lines"], 1, 10**6)
        e = u.int_in(d["err_cnt"], 0, 10**6)
        t = u.int_in(d["turn_hrs"], 1, 1000)
        s = u.int_in(d["sla_hrs"], 1, 1000)
        if any(x is None for x in (l, e, t, s)) or e > l:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * (l - e), l)
        timely = not (t > s)
        ok = timely and (not (rate < 9800))
        return {
            "task_id": tid,
            "status": "valid",
            "acc_bps": rate,
            "on_time": timely,
            "qa_pass": ok,
        }

    def fn_check_nut_hst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        k1 = u.int_in(d["kcal_in"], 100, 10000)
        k0 = u.int_in(d["kcal_tgt"], 500, 6000)
        p = u.int_in(d["prot_g"], 0, 500)
        m = u.int_in(d["prot_min"], 10, 300)
        if any(v is None for v in (k1, k0, p, m)):
            return u.inv(tid, "bad_input")
        delta = k1 - k0
        mag = delta if delta >= 0 else -delta
        short = m - p if m > p else 0
        return {
            "task_id": tid,
            "status": "valid",
            "kcal_diff": delta,
            "prot_gap": short,
            "meets_nut": (not (mag > 250)) and (short == 0),
        }

    def fn_check_rx_ent(tid, d, u):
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
        n = u.int_in(d["rx_tot"], 1, 10**6)
        e = u.int_in(d["entered"], 0, 10**6)
        f = u.int_in(d["flag_cnt"], 0, 10**6)
        if any(x is None for x in (n, e, f)) or e > n or f > e:
            return u.inv(tid, "bad_input")
        rem = n - e
        rate = he(10000 * e, n)
        return {
            "task_id": tid,
            "status": "valid",
            "queued": rem,
            "ent_bps": rate,
            "needs_rph": f != 0,
        }

    def fn_check_nut_pol(tid, d, u):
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
        m = u.int_in(d["meals"], 1, 10)
        s = u.int_in(d["sod_mg"], 1, 10000)
        l = u.int_in(d["sod_lim"], 500, 5000)
        f = u.int_in(d["fiber_g"], 0, 200)
        if any(v is None for v in (m, s, l, f)):
            return u.inv(tid, "bad_input")
        per = rhe(s, m)
        ov = s - l if s > l else 0
        return {
            "task_id": tid,
            "status": "valid",
            "sod_per_meal": per,
            "sod_over": ov,
            "policy_ok": (ov == 0) and (not (f < 25)),
        }

    def fn_check_edu_cur(tid, d, u):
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
        m = u.int_in(d["modules"], 1, 500)
        c = u.int_in(d["done_mod"], 0, 500)
        a = u.int_in(d["aids_cnt"], 0, 5000)
        if any(x is None for x in (m, c, a)) or c > m:
            return u.inv(tid, "bad_input")
        left = m - c
        pct = he(10000 * c, m)
        per = he(10 * a, m)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_mod": left,
            "done_bps": pct,
            "aids_per_x10": per,
        }

    CHECK_FNS = {
        "onet-22893-transcribe-medical-reports": fn_check_med_trn,
        "onet-23915-record-evaluate-patient-family-health": fn_check_nut_hst,
        "onet-23924-enter-prescription-computer-databases": fn_check_rx_ent,
        "onet-320-develop-policies-food-service-nutritional": fn_check_nut_pol,
        "onet-322-develop-curriculum-prepare-manuals-visual": fn_check_edu_cur,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_res_pub(tid, d, u):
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
        p = u.int_in(d["papers"], 1, 10000)
        r = u.int_in(d["reviewed"], 0, 10000)
        c = u.int_in(d["cit_cnt"], 0, 10**7)
        if any(x is None for x in (p, r, c)) or r > p:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * r, p)
        per = rhe(c, p)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rate,
            "avg_cit": per,
            "all_reviewed": p - r == 0,
        }

    def fn_check_trt_rpt(tid, d, u):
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
        p = u.int_in(d["patients"], 1, 10**5)
        c = u.int_in(d["charted"], 0, 10**5)
        l = u.int_in(d["late_cnt"], 0, 10**5)
        if any(v is None for v in (p, c, l)) or c > p or l > c:
            return u.inv(tid, "bad_input")
        gap = p - c
        good = c - l
        rate = he(10000 * good, p)
        return {
            "task_id": tid,
            "status": "valid",
            "uncharted": gap,
            "ontime_bps": rate,
            "team_ready": (gap + l) == 0,
        }

    def fn_check_nuc_dos(tid, d, u):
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
        r = u.int_in(d["rcvd_mbq"], 1, 10**7)
        m = u.int_in(d["used_mbq"], 0, 10**7)
        k = u.int_in(d["disp_mbq"], 0, 10**7)
        if any(x is None for x in (r, m, k)) or k + m > r:
            return u.inv(tid, "bad_input")
        left = r - (m + k)
        pct = rhe(10000 * m, r)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_mbq": left,
            "used_bps": pct,
            "closed_lot": left <= 0,
        }

    def fn_check_prc_res(tid, d, u):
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
        p = u.int_in(d["procs"], 1, 10**6)
        r = u.int_in(d["recorded"], 1, 10**6)
        a = u.int_in(d["abn_cnt"], 0, 10**6)
        if any(v is None for v in (p, r, a)) or r > p or a > r:
            return u.inv(tid, "bad_input")
        rem = p - r
        rate = he(10000 * a, r)
        return {
            "task_id": tid,
            "status": "valid",
            "pending": rem,
            "abn_bps": rate,
            "needs_rev": a != 0,
        }

    def fn_check_nuc_trt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wt_kg"], 1, 300)
        r = u.int_in(d["mbq_kg"], 1, 200)
        m = u.int_in(d["max_mbq"], 10, 50000)
        if any(x is None for x in (w, r, m)):
            return u.inv(tid, "bad_input")
        dose = r * w
        use = m if dose > m else dose
        return {
            "task_id": tid,
            "status": "valid",
            "calc_mbq": dose,
            "admin_mbq": use,
            "capped": dose - m > 0,
        }

    CHECK_FNS = {
        "onet-333-write-research-reports-publications-document": fn_check_res_pub,
        "onet-396-prepare-submit-reports-charts-treatment": fn_check_trt_rpt,
        "onet-4148-calculate-measure-record-radiation-dosage": fn_check_nuc_dos,
        "onet-4155-record-process-results": fn_check_prc_res,
        "onet-4163-develop-treatment-nuclear-medicine-treatment": fn_check_nuc_trt,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_opt_ord(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            v = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sg * v
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sph_x100"], -2000, 2000)
        c = u.int_in(d["cyl_x100"], -800, 800)
        a = u.int_in(d["axis_deg"], 1, 180)
        if any(x is None for x in (s, c, a)):
            return u.inv(tid, "bad_input")
        eq = s + rhe(c, 2)
        mag = eq if eq >= 0 else -eq
        return {
            "task_id": tid,
            "status": "valid",
            "sph_eq_x100": eq,
            "toric": not (c == 0),
            "high_rx": not (mag < 600),
        }

    def fn_check_opt_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["frame_c"], 0, 10**8)
        l = u.int_in(d["lens_c"], 1, 10**8)
        p = u.int_in(d["paid_c"], 0, 10**9)
        if any(v is None for v in (f, l, p)):
            return u.inv(tid, "bad_input")
        sub = l + f
        rem = sub - p if sub > p else 0
        return {
            "task_id": tid,
            "status": "valid",
            "order_tot": sub,
            "bal_due": rem,
            "paid_full": rem == 0,
        }

    def fn_check_adm_inv(tid, d, u):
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
        n = u.int_in(d["skus"], 1, 10**6)
        s = u.int_in(d["in_stock"], 0, 10**6)
        l = u.int_in(d["low_cnt"], 0, 10**6)
        if any(x is None for x in (n, s, l)) or s > n or l > s:
            return u.inv(tid, "bad_input")
        out = n - s
        rate = he(10000 * s, n)
        return {
            "task_id": tid,
            "status": "valid",
            "stockouts": out,
            "stock_bps": rate,
            "needs_po": (out + l) > 0,
        }

    def fn_check_io_bal(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["oral_ml"], 0, 20000)
        b = u.int_in(d["iv_ml"], 0, 20000)
        c = u.int_in(d["urine_ml"], 0, 20000)
        e = u.int_in(d["drain_ml"], 0, 20000)
        if any(v is None for v in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        ins = b + a
        outs = e + c
        bal = ins - outs
        return {
            "task_id": tid,
            "status": "valid",
            "tot_in_ml": ins,
            "tot_out_ml": outs,
            "net_ml": bal,
            "pos_bal": ins > outs,
        }

    def fn_check_trt_rec(tid, d, u):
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
        n = u.int_in(d["orders"], 1, 10**5)
        c = u.int_in(d["charted"], 0, 10**5)
        s = u.int_in(d["cosigned"], 0, 10**5)
        if any(x is None for x in (n, c, s)) or c > n or s > c:
            return u.inv(tid, "bad_input")
        gap = n - c
        rate = rhe(10000 * s, n)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_ch": gap,
            "cosign_bps": rate,
            "complete": (n - s) == 0,
        }

    CHECK_FNS = {
        "onet-4203-prepare-orders-instructions-grinding-lenses": fn_check_opt_ord,
        "onet-4205-maintain-records-customer-prescriptions-orders": fn_check_opt_rec,
        "onet-4206-perform-administrative-duties-tracking-inventory": fn_check_adm_inv,
        "onet-515-record-food-fluid-intake-output": fn_check_io_bal,
        "onet-552-record-treatment-patient-records": fn_check_trt_rec,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_dnt_bil(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["proc_c"], 1, 10**9)
        i = u.int_in(d["ins_c"], 0, 10**9)
        p = u.int_in(d["paid_c"], 0, 10**9)
        if any(x is None for x in (c, i, p)) or i > c:
            return u.inv(tid, "bad_input")
        owe = c - i
        rem = owe - p if owe > p else 0
        return {
            "task_id": tid,
            "status": "valid",
            "pat_share": owe,
            "bal_due": rem,
            "settled": p >= owe,
        }

    def fn_check_pat_obs(tid, d, u):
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
        c = u.int_in(d["checks"], 1, 1000)
        a = u.int_in(d["alerts"], 0, 1000)
        p = u.int_in(d["pain_max"], 0, 10)
        if any(v is None for v in (c, a, p)) or a > c:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * a, c)
        esc = not (a == 0 and p < 7)
        stb = (a == 0) and (not (p > 3))
        return {
            "task_id": tid,
            "status": "valid",
            "alert_bps": rate,
            "escalate": esc,
            "stable": stb,
        }

    def fn_check_dsp_med(tid, d, u):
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
        s = u.int_in(d["stock_u"], 1, 10**6)
        i = u.int_in(d["issued_u"], 0, 10**6)
        r = u.int_in(d["ret_u"], 0, 10**6)
        if any(x is None for x in (s, i, r)) or i > s or r > i:
            return u.inv(tid, "bad_input")
        out = i - r
        left = s - out
        pct = he(10000 * out, s)
        return {
            "task_id": tid,
            "status": "valid",
            "net_issued": out,
            "rem_stock": left,
            "disp_bps": pct,
        }

    def fn_check_pat_col(tid, d, u):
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
        v = u.int_in(d["visits"], 1, 10**5)
        l = u.int_in(d["logged"], 0, 10**5)
        b = u.int_in(d["labs_att"], 0, 10**5)
        if any(x is None for x in (v, l, b)) or l > v or b > v:
            return u.inv(tid, "bad_input")
        rem = v - l
        rate = rhe(10000 * l, v)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged": rem,
            "log_bps": rate,
            "complete": (rem + (v - b)) == 0,
        }

    def fn_check_vit_sta(tid, d, u):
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
        p = u.int_in(d["pop_k"], 1, 10**6)
        b = u.int_in(d["births"], 0, 10**7)
        k = u.int_in(d["deaths"], 0, 10**7)
        if any(x is None for x in (p, b, k)):
            return u.inv(tid, "bad_input")
        rb = he(10 * b, p)
        rd = he(10 * k, p)
        return {
            "task_id": tid,
            "status": "valid",
            "birth_x10": rb,
            "death_x10": rd,
            "nat_inc": b - k,
        }

    CHECK_FNS = {
        "onet-563-schedule-appointments-prepare-bills-receive": fn_check_dnt_bil,
        "onet-6944-monitor-patients-physical-emotional-well": fn_check_pat_obs,
        "onet-6954-issue-medications-dispensary-maintain-records": fn_check_dsp_med,
        "onet-7774-collect-record-maintain-patient-medical": fn_check_pat_col,
        "onet-7817-prepare-government-organizational-reports-birth": fn_check_vit_sta,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Transcribe medical reports": "onet-22893-transcribe-medical-reports",
  "Record and evaluate patient and family health and food history": "onet-23915-record-evaluate-patient-family-health",
  "Enter prescription information into computer databases": "onet-23924-enter-prescription-computer-databases",
  "Develop policies for food service or nutritional programs to assist in health promotion and disease control": "onet-320-develop-policies-food-service-nutritional",
  "Develop curriculum and prepare manuals, visual aids, course outlines, and other materials used in teaching": "onet-322-develop-curriculum-prepare-manuals-visual",
  "Write research reports and other publications to document and communicate research findings": "onet-333-write-research-reports-publications-document",
  "Prepare and submit reports and charts to treatment team": "onet-396-prepare-submit-reports-charts-treatment",
  "Calculate, measure, and record radiation dosage or radiopharmaceuticals received, used, and disposed": "onet-4148-calculate-measure-record-radiation-dosage",
  "Record and process results of procedures": "onet-4155-record-process-results",
  "Develop treatment procedures for nuclear medicine treatment programs": "onet-4163-develop-treatment-nuclear-medicine-treatment",
  "Prepare work orders and instructions for grinding lenses and fabricating eyeglasses": "onet-4203-prepare-orders-instructions-grinding-lenses",
  "Maintain records of customer prescriptions, work orders, and payments": "onet-4205-maintain-records-customer-prescriptions-orders",
  "Perform administrative duties": "onet-4206-perform-administrative-duties-tracking-inventory",
  "Record food and fluid intake and output": "onet-515-record-food-fluid-intake-output",
  "Record treatment information in patient records": "onet-552-record-treatment-patient-records",
  "Schedule appointments, prepare bills and receive payment for dental services, complete insurance forms": "onet-563-schedule-appointments-prepare-bills-receive",
  "Monitor patients' physical and emotional well-being and report unusual behavior or physical ailments": "onet-6944-monitor-patients-physical-emotional-well",
  "Issue medications from dispensary and maintain records in accordance with specified procedures": "onet-6954-issue-medications-dispensary-maintain-records",
  "Collect, record, and maintain patient information, such as medical history, reports, or examination results": "onet-7774-collect-record-maintain-patient-medical",
  "Prepare government and organizational reports on birth, death, and disease statistics, workforce evaluations": "onet-7817-prepare-government-organizational-reports-birth"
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
