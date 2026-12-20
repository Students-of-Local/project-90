#!/usr/bin/env python3
"""Deterministic renderer for onet-22893-transcribe-medical-reports."""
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

    def fn_render_med_trn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["lines"], 1, 10**6)
        er = u.int_in(d["err_cnt"], 0, 10**6)
        th = u.int_in(d["turn_hrs"], 1, 1000)
        sh = u.int_in(d["sla_hrs"], 1, 1000)
        if None in (ln, er, th, sh) or er > ln:
            return u.inv(tid, "bad_input")
        ab = u.div_he((ln - er) * 10000, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "acc_bps": ab,
            "on_time": th <= sh,
            "qa_pass": ab >= 9800 and th <= sh,
        }

    def fn_render_nut_hst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ki = u.int_in(d["kcal_in"], 100, 10000)
        kt = u.int_in(d["kcal_tgt"], 500, 6000)
        pg = u.int_in(d["prot_g"], 0, 500)
        pm = u.int_in(d["prot_min"], 10, 300)
        if None in (ki, kt, pg, pm):
            return u.inv(tid, "bad_input")
        kd = ki - kt
        return {
            "task_id": tid,
            "status": "valid",
            "kcal_diff": kd,
            "prot_gap": max(0, pm - pg),
            "meets_nut": abs(kd) <= 250 and pg >= pm,
        }

    def fn_render_rx_ent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rx_tot"], 1, 10**6)
        en = u.int_in(d["entered"], 0, 10**6)
        fl = u.int_in(d["flag_cnt"], 0, 10**6)
        if None in (rt, en, fl) or en > rt or fl > en:
            return u.inv(tid, "bad_input")
        eb = u.div_he(en * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "queued": rt - en,
            "ent_bps": eb,
            "needs_rph": fl > 0,
        }

    def fn_render_nut_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ml = u.int_in(d["meals"], 1, 10)
        sm = u.int_in(d["sod_mg"], 1, 10000)
        sl = u.int_in(d["sod_lim"], 500, 5000)
        fg = u.int_in(d["fiber_g"], 0, 200)
        if None in (ml, sm, sl, fg):
            return u.inv(tid, "bad_input")
        avg_s = u.div_he(sm, ml)
        return {
            "task_id": tid,
            "status": "valid",
            "sod_per_meal": avg_s,
            "sod_over": max(0, sm - sl),
            "policy_ok": sm <= sl and fg >= 25,
        }

    def fn_render_edu_cur(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["modules"], 1, 500)
        dm = u.int_in(d["done_mod"], 0, 500)
        ac = u.int_in(d["aids_cnt"], 0, 5000)
        if None in (md, dm, ac) or dm > md:
            return u.inv(tid, "bad_input")
        db = u.div_he(dm * 10000, md)
        am = u.div_he(ac * 10, md)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_mod": md - dm,
            "done_bps": db,
            "aids_per_x10": am,
        }

    RENDER_FNS = {
        "onet-22893-transcribe-medical-reports": fn_render_med_trn,
        "onet-23915-record-evaluate-patient-family-health": fn_render_nut_hst,
        "onet-23924-enter-prescription-computer-databases": fn_render_rx_ent,
        "onet-320-develop-policies-food-service-nutritional": fn_render_nut_pol,
        "onet-322-develop-curriculum-prepare-manuals-visual": fn_render_edu_cur,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_res_pub(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pp = u.int_in(d["papers"], 1, 10000)
        rv = u.int_in(d["reviewed"], 0, 10000)
        ct = u.int_in(d["cit_cnt"], 0, 10**7)
        if None in (pp, rv, ct) or rv > pp:
            return u.inv(tid, "bad_input")
        rb = u.div_he(rv * 10000, pp)
        ac = u.div_he(ct, pp)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rb,
            "avg_cit": ac,
            "all_reviewed": rv == pp,
        }

    def fn_render_trt_rpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["patients"], 1, 10**5)
        ch = u.int_in(d["charted"], 0, 10**5)
        lt = u.int_in(d["late_cnt"], 0, 10**5)
        if None in (pt, ch, lt) or ch > pt or lt > ch:
            return u.inv(tid, "bad_input")
        ot = ch - lt
        ob = u.div_he(ot * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "uncharted": pt - ch,
            "ontime_bps": ob,
            "team_ready": ch == pt and lt == 0,
        }

    def fn_render_nuc_dos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rcvd_mbq"], 1, 10**7)
        us = u.int_in(d["used_mbq"], 0, 10**7)
        ds = u.int_in(d["disp_mbq"], 0, 10**7)
        if None in (rc, us, ds) or us + ds > rc:
            return u.inv(tid, "bad_input")
        rem = rc - us - ds
        ub = u.div_he(us * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_mbq": rem,
            "used_bps": ub,
            "closed_lot": rem == 0,
        }

    def fn_render_prc_res(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["procs"], 1, 10**6)
        rc = u.int_in(d["recorded"], 1, 10**6)
        ab = u.int_in(d["abn_cnt"], 0, 10**6)
        if None in (pr, rc, ab) or rc > pr or ab > rc:
            return u.inv(tid, "bad_input")
        an = u.div_he(ab * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "pending": pr - rc,
            "abn_bps": an,
            "needs_rev": ab > 0,
        }

    def fn_render_nuc_trt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wt = u.int_in(d["wt_kg"], 1, 300)
        mk = u.int_in(d["mbq_kg"], 1, 200)
        mx = u.int_in(d["max_mbq"], 10, 50000)
        if None in (wt, mk, mx):
            return u.inv(tid, "bad_input")
        raw = wt * mk
        cap = min(raw, mx)
        return {
            "task_id": tid,
            "status": "valid",
            "calc_mbq": raw,
            "admin_mbq": cap,
            "capped": raw > mx,
        }

    RENDER_FNS = {
        "onet-333-write-research-reports-publications-document": fn_render_res_pub,
        "onet-396-prepare-submit-reports-charts-treatment": fn_render_trt_rpt,
        "onet-4148-calculate-measure-record-radiation-dosage": fn_render_nuc_dos,
        "onet-4155-record-process-results": fn_render_prc_res,
        "onet-4163-develop-treatment-nuclear-medicine-treatment": fn_render_nuc_trt,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_opt_ord(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["sph_x100"], -2000, 2000)
        cy = u.int_in(d["cyl_x100"], -800, 800)
        ax = u.int_in(d["axis_deg"], 1, 180)
        if None in (sp, cy, ax):
            return u.inv(tid, "bad_input")
        se = sp + u.div_he(cy, 2)
        return {
            "task_id": tid,
            "status": "valid",
            "sph_eq_x100": se,
            "toric": cy != 0,
            "high_rx": abs(se) >= 600,
        }

    def fn_render_opt_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fr = u.int_in(d["frame_c"], 0, 10**8)
        ln = u.int_in(d["lens_c"], 1, 10**8)
        pd = u.int_in(d["paid_c"], 0, 10**9)
        if None in (fr, ln, pd):
            return u.inv(tid, "bad_input")
        tot = fr + ln
        due = max(0, tot - pd)
        return {
            "task_id": tid,
            "status": "valid",
            "order_tot": tot,
            "bal_due": due,
            "paid_full": pd >= tot,
        }

    def fn_render_adm_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sk = u.int_in(d["skus"], 1, 10**6)
        st = u.int_in(d["in_stock"], 0, 10**6)
        lw = u.int_in(d["low_cnt"], 0, 10**6)
        if None in (sk, st, lw) or st > sk or lw > st:
            return u.inv(tid, "bad_input")
        sb = u.div_he(st * 10000, sk)
        return {
            "task_id": tid,
            "status": "valid",
            "stockouts": sk - st,
            "stock_bps": sb,
            "needs_po": st < sk or lw > 0,
        }

    def fn_render_io_bal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        om = u.int_in(d["oral_ml"], 0, 20000)
        iv = u.int_in(d["iv_ml"], 0, 20000)
        ur = u.int_in(d["urine_ml"], 0, 20000)
        dr = u.int_in(d["drain_ml"], 0, 20000)
        if None in (om, iv, ur, dr):
            return u.inv(tid, "bad_input")
        tin = om + iv
        tout = ur + dr
        net = tin - tout
        return {
            "task_id": tid,
            "status": "valid",
            "tot_in_ml": tin,
            "tot_out_ml": tout,
            "net_ml": net,
            "pos_bal": net > 0,
        }

    def fn_render_trt_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 10**5)
        ch = u.int_in(d["charted"], 0, 10**5)
        cs = u.int_in(d["cosigned"], 0, 10**5)
        if None in (od, ch, cs) or ch > od or cs > ch:
            return u.inv(tid, "bad_input")
        cb = u.div_he(cs * 10000, od)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_ch": od - ch,
            "cosign_bps": cb,
            "complete": ch == od and cs == od,
        }

    RENDER_FNS = {
        "onet-4203-prepare-orders-instructions-grinding-lenses": fn_render_opt_ord,
        "onet-4205-maintain-records-customer-prescriptions-orders": fn_render_opt_rec,
        "onet-4206-perform-administrative-duties-tracking-inventory": fn_render_adm_inv,
        "onet-515-record-food-fluid-intake-output": fn_render_io_bal,
        "onet-552-record-treatment-patient-records": fn_render_trt_rec,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_dnt_bil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["proc_c"], 1, 10**9)
        ic = u.int_in(d["ins_c"], 0, 10**9)
        pd = u.int_in(d["paid_c"], 0, 10**9)
        if None in (pc, ic, pd) or ic > pc:
            return u.inv(tid, "bad_input")
        pat = pc - ic
        bal = max(0, pat - pd)
        return {
            "task_id": tid,
            "status": "valid",
            "pat_share": pat,
            "bal_due": bal,
            "settled": bal == 0,
        }

    def fn_render_pat_obs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["checks"], 1, 1000)
        al = u.int_in(d["alerts"], 0, 1000)
        pm = u.int_in(d["pain_max"], 0, 10)
        if None in (ch, al, pm) or al > ch:
            return u.inv(tid, "bad_input")
        ab = u.div_he(al * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "alert_bps": ab,
            "escalate": al > 0 or pm >= 7,
            "stable": al == 0 and pm <= 3,
        }

    def fn_render_dsp_med(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["stock_u"], 1, 10**6)
        is_ = u.int_in(d["issued_u"], 0, 10**6)
        rt = u.int_in(d["ret_u"], 0, 10**6)
        if None in (st, is_, rt) or is_ > st or rt > is_:
            return u.inv(tid, "bad_input")
        net = is_ - rt
        rem = st - net
        return {
            "task_id": tid,
            "status": "valid",
            "net_issued": net,
            "rem_stock": rem,
            "disp_bps": u.div_he(net * 10000, st),
        }

    def fn_render_pat_col(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = u.int_in(d["visits"], 1, 10**5)
        lg = u.int_in(d["logged"], 0, 10**5)
        lb = u.int_in(d["labs_att"], 0, 10**5)
        if None in (vs, lg, lb) or lg > vs or lb > vs:
            return u.inv(tid, "bad_input")
        l_bps = u.div_he(lg * 10000, vs)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged": vs - lg,
            "log_bps": l_bps,
            "complete": lg == vs and lb == vs,
        }

    def fn_render_vit_sta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["pop_k"], 1, 10**6)
        br = u.int_in(d["births"], 0, 10**7)
        dt = u.int_in(d["deaths"], 0, 10**7)
        if None in (pk, br, dt):
            return u.inv(tid, "bad_input")
        bx = u.div_he(br * 10, pk)
        dx = u.div_he(dt * 10, pk)
        return {
            "task_id": tid,
            "status": "valid",
            "birth_x10": bx,
            "death_x10": dx,
            "nat_inc": br - dt,
        }

    RENDER_FNS = {
        "onet-563-schedule-appointments-prepare-bills-receive": fn_render_dnt_bil,
        "onet-6944-monitor-patients-physical-emotional-well": fn_render_pat_obs,
        "onet-6954-issue-medications-dispensary-maintain-records": fn_render_dsp_med,
        "onet-7774-collect-record-maintain-patient-medical": fn_render_pat_col,
        "onet-7817-prepare-government-organizational-reports-birth": fn_render_vit_sta,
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
