#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21874-review-employee-safety-programs-adequacy."""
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
  "onet-21874-review-employee-safety-programs-adequacy": "onet-21874-review-employee-safety-programs-adequacy",
  "onet-21880-compile-analyze-interpret-statistical-data": "onet-21880-compile-analyze-interpret-statistical-data",
  "onet-21881-write-revise-safety-regulations-codes": "onet-21881-write-revise-safety-regulations-codes",
  "onet-21887-design-complete-hull-superstructure-according": "onet-21887-design-complete-hull-superstructure-according",
  "onet-21893-prepare-plans-estimates-design-construction": "onet-21893-prepare-plans-estimates-design-construction",
  "onet-21902-maintain-records-engineering-department-expense": "onet-21902-maintain-records-engineering-department-expense",
  "onet-21907-maintain-contact-formulate-reports-contractors": "onet-21907-maintain-contact-formulate-reports-contractors",
  "onet-21912-review-requests-compare-them-previous": "onet-21912-review-requests-compare-them-previous",
  "onet-21913-analyze-data-feasibility-product-proposals": "onet-21913-analyze-data-feasibility-product-proposals",
  "onet-21914-schedule-machine-overhauls-servicing-electrical": "onet-21914-schedule-machine-overhauls-servicing-electrical",
  "onet-21981-review-electrical-engineering-plans-adherence": "onet-21981-review-electrical-engineering-plans-adherence",
  "onet-21984-maintain-logs-manuals-document-testing": "onet-21984-maintain-logs-manuals-document-testing",
  "onet-21986-calculate-design-specifications-cost-material": "onet-21986-calculate-design-specifications-cost-material",
  "onet-22005-analyze-engineering-designs-logic-digital": "onet-22005-analyze-engineering-designs-logic-digital",
  "onet-22010-develop-implement-programs-environmental-impact": "onet-22010-develop-implement-programs-environmental-impact",
  "onet-22011-establish-maintain-inventory-records-documentatio": "onet-22011-establish-maintain-inventory-records-documentatio",
  "onet-22023-analyze-estimate-report-production-costs": "onet-22023-analyze-estimate-report-production-costs",
  "onet-22039-prepare-production-documents-standard-operating": "onet-22039-prepare-production-documents-standard-operating",
  "onet-22051-monitor-equipment-during-operation-adherence": "onet-22051-monitor-equipment-during-operation-adherence",
  "onet-22052-collect-compile-nanotechnology-research-engineeri": "onet-22052-collect-compile-nanotechnology-research-engineeri"
}
REQ_FIELDS = {
  "onet-21874-review-employee-safety-programs-adequacy": [
    "programs",
    "review_date"
  ],
  "onet-21880-compile-analyze-interpret-statistical-data": [
    "incidents",
    "period_start",
    "period_end"
  ],
  "onet-21881-write-revise-safety-regulations-codes": [
    "regulations",
    "revision_date"
  ],
  "onet-21887-design-complete-hull-superstructure-according": [
    "specs",
    "test_data"
  ],
  "onet-21893-prepare-plans-estimates-design-construction": [
    "plans",
    "budget_cents",
    "timeline_weeks"
  ],
  "onet-21902-maintain-records-engineering-department-expense": [
    "budget_cents",
    "labor_cents",
    "equip_cents",
    "vendor_cents"
  ],
  "onet-21907-maintain-contact-formulate-reports-contractors": [
    "milestones_due",
    "milestones_done",
    "open_rfis",
    "max_rfis"
  ],
  "onet-21912-review-requests-compare-them-previous": [
    "prev_hours",
    "est_hours",
    "prev_cents",
    "est_cents",
    "var_cap_bps"
  ],
  "onet-21913-analyze-data-feasibility-product-proposals": [
    "unit_price_cents",
    "unit_cost_cents",
    "dev_cents",
    "forecast_units"
  ],
  "onet-21914-schedule-machine-overhauls-servicing-electrical": [
    "run_hrs",
    "overhaul_iv_hrs",
    "daily_hrs",
    "crew_hrs_needed"
  ],
  "onet-21981-review-electrical-engineering-plans-adherence": [
    "load_amps",
    "breaker_amps",
    "cont_load",
    "wire_ampacity"
  ],
  "onet-21984-maintain-logs-manuals-document-testing": [
    "tests_run",
    "tests_failed",
    "log_entries",
    "min_entries_per_test"
  ],
  "onet-21986-calculate-design-specifications-cost-material": [
    "material_kg",
    "cents_per_kg",
    "waste_bps",
    "eng_hrs",
    "eng_rate_cents"
  ],
  "onet-22005-analyze-engineering-designs-logic-digital": [
    "clock_mhz",
    "setup_ps",
    "comb_ps",
    "clk_q_ps"
  ],
  "onet-22010-develop-implement-programs-environmental-impact": [
    "base_co2_kg",
    "target_cut_bps",
    "actual_co2_kg",
    "offset_kg"
  ],
  "onet-22011-establish-maintain-inventory-records-documentatio": [
    "sku",
    "qty",
    "unit_cost_cents",
    "as_of"
  ],
  "onet-22023-analyze-estimate-report-production-costs": [
    "units",
    "material_cents",
    "labor_cents",
    "overhead_cents"
  ],
  "onet-22039-prepare-production-documents-standard-operating": [
    "doc_id",
    "revision",
    "effective_date",
    "approved"
  ],
  "onet-22051-monitor-equipment-during-operation-adherence": [
    "asset_id",
    "pressure_kpa",
    "min_kpa",
    "max_kpa"
  ],
  "onet-22052-collect-compile-nanotechnology-research-engineeri": [
    "sample_id",
    "measurement",
    "unit",
    "replicates"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21874-review-employee-safety-programs-adequacy": [
    "auditor",
    "programs",
    "review_date"
  ],
  "onet-21880-compile-analyze-interpret-statistical-data": [
    "incidents",
    "period_end",
    "period_start",
    "severity_index"
  ],
  "onet-21881-write-revise-safety-regulations-codes": [
    "jurisdiction",
    "regulations",
    "revision_date"
  ],
  "onet-21887-design-complete-hull-superstructure-according": [
    "material_factor",
    "specs",
    "test_data"
  ],
  "onet-21893-prepare-plans-estimates-design-construction": [
    "budget_cents",
    "contractor",
    "plans",
    "timeline_weeks"
  ],
  "onet-21902-maintain-records-engineering-department-expense": [
    "budget_cents",
    "equip_cents",
    "labor_cents",
    "vendor_cents"
  ],
  "onet-21907-maintain-contact-formulate-reports-contractors": [
    "max_rfis",
    "milestones_done",
    "milestones_due",
    "open_rfis"
  ],
  "onet-21912-review-requests-compare-them-previous": [
    "est_cents",
    "est_hours",
    "prev_cents",
    "prev_hours",
    "var_cap_bps"
  ],
  "onet-21913-analyze-data-feasibility-product-proposals": [
    "dev_cents",
    "forecast_units",
    "unit_cost_cents",
    "unit_price_cents"
  ],
  "onet-21914-schedule-machine-overhauls-servicing-electrical": [
    "crew_hrs_needed",
    "daily_hrs",
    "overhaul_iv_hrs",
    "run_hrs"
  ],
  "onet-21981-review-electrical-engineering-plans-adherence": [
    "breaker_amps",
    "cont_load",
    "load_amps",
    "wire_ampacity"
  ],
  "onet-21984-maintain-logs-manuals-document-testing": [
    "log_entries",
    "min_entries_per_test",
    "tests_failed",
    "tests_run"
  ],
  "onet-21986-calculate-design-specifications-cost-material": [
    "cents_per_kg",
    "eng_hrs",
    "eng_rate_cents",
    "material_kg",
    "waste_bps"
  ],
  "onet-22005-analyze-engineering-designs-logic-digital": [
    "clk_q_ps",
    "clock_mhz",
    "comb_ps",
    "setup_ps"
  ],
  "onet-22010-develop-implement-programs-environmental-impact": [
    "actual_co2_kg",
    "base_co2_kg",
    "offset_kg",
    "target_cut_bps"
  ],
  "onet-22011-establish-maintain-inventory-records-documentatio": [
    "as_of",
    "location",
    "qty",
    "sku",
    "unit_cost_cents"
  ],
  "onet-22023-analyze-estimate-report-production-costs": [
    "batch",
    "labor_cents",
    "material_cents",
    "overhead_cents",
    "units"
  ],
  "onet-22039-prepare-production-documents-standard-operating": [
    "approved",
    "doc_id",
    "effective_date",
    "owner",
    "revision"
  ],
  "onet-22051-monitor-equipment-during-operation-adherence": [
    "asset_id",
    "max_kpa",
    "min_kpa",
    "pressure_kpa",
    "shift"
  ],
  "onet-22052-collect-compile-nanotechnology-research-engineeri": [
    "measurement",
    "operator",
    "replicates",
    "sample_id",
    "unit"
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

    def fn_check_review_safety(tid, d, u):
        if type(d) != dict: return u.inv(tid, "bad_value")
        required = REQ_FIELDS[tid]
        absent = []
        for r in required:
            if r not in d: absent.append(r)
        if absent: return u.need(tid, absent)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_value")
        prog = d["programs"]
        if not isinstance(prog, list) or not prog: return u.inv(tid, "bad_value")
        for item in prog:
            if not isinstance(item, str): return u.inv(tid, "bad_value")
            if len(item) > 200: return u.inv(tid, "bad_value")
        dt = u.parse_date(d["review_date"])
        if dt is None: return u.inv(tid, "bad_date")
        aud = d.get("auditor")
        if aud is not None:
            if not isinstance(aud, str): return u.inv(tid, "bad_value")
            if len(aud) > 100: return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "program_count": len(prog), "review_date": d["review_date"]}

    def fn_check_analyze_stats(tid, d, u):
        if type(d) != dict: return u.inv(tid, "bad_value")
        need_fields = []
        for rf in REQ_FIELDS[tid]:
            if rf not in d: need_fields.append(rf)
        if need_fields: return u.need(tid, need_fields)
        for ky in d:
            if ky not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_value")
        inc = d["incidents"]
        if not isinstance(inc, list): return u.inv(tid, "bad_value")
        sum_inc = 0
        for v in inc:
            n = u.int_in(v, 0, 10000)
            if n is None: return u.inv(tid, "bad_value")
            sum_inc += n
        ps = u.parse_date(d["period_start"])
        pe = u.parse_date(d["period_end"])
        if ps is None or pe is None: return u.inv(tid, "bad_date")
        if ps > pe: return u.inv(tid, "bad_date")
        sv = d.get("severity_index")
        if sv is not None:
            if u.int_in(sv, 1, 100) is None: return u.inv(tid, "bad_range")
        return {"task_id": tid, "status": "valid", "total_incidents": sum_inc, "period_days": (pe - ps).days}

    def fn_check_write_regs(tid, d, u):
        if type(d) != dict: return u.inv(tid, "bad_value")
        reqs = REQ_FIELDS[tid]
        miss = []
        for rq in reqs:
            if rq not in d: miss.append(rq)
        if miss: return u.need(tid, miss)
        for ky in d:
            if ky not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_value")
        rg = d["regulations"]
        if not isinstance(rg, list) or not rg: return u.inv(tid, "bad_value")
        for it in rg:
            if not isinstance(it, str): return u.inv(tid, "bad_value")
            if len(it) > 500: return u.inv(tid, "bad_value")
        rd = u.parse_date(d["revision_date"])
        if rd is None: return u.inv(tid, "bad_date")
        jd = d.get("jurisdiction")
        if jd is not None:
            if not isinstance(jd, str): return u.inv(tid, "bad_value")
            if len(jd) > 50: return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "regulation_count": len(rg), "revision_date": d["revision_date"]}

    def fn_check_design_hull(tid, d, u):
        if type(d) != dict: return u.inv(tid, "bad_value")
        needf = []
        for rf in REQ_FIELDS[tid]:
            if rf not in d: needf.append(rf)
        if needf: return u.need(tid, needf)
        for key in d:
            if key not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_value")
        sp = d["specs"]
        if not isinstance(sp, dict): return u.inv(tid, "bad_value")
        for k, v in sp.items():
            if not isinstance(k, str): return u.inv(tid, "bad_value")
            if not isinstance(v, (int, str)): return u.inv(tid, "bad_value")
        td = d["test_data"]
        if not isinstance(td, list): return u.inv(tid, "bad_value")
        for val in td:
            if not isinstance(val, (int, str)): return u.inv(tid, "bad_value")
        mf = d.get("material_factor")
        if mf is not None:
            if u.int_in(mf, 1, 1000) is None: return u.inv(tid, "bad_range")
        return {"task_id": tid, "status": "valid", "spec_count": len(sp), "test_count": len(td)}

    def fn_check_prepare_plans(tid, d, u):
        if type(d) != dict: return u.inv(tid, "bad_value")
        req = REQ_FIELDS[tid]
        mis = []
        for r in req:
            if r not in d: mis.append(r)
        if mis: return u.need(tid, mis)
        for ky in d:
            if ky not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_value")
        pl = d["plans"]
        if not isinstance(pl, list) or not pl: return u.inv(tid, "bad_value")
        for it in pl:
            if not isinstance(it, str): return u.inv(tid, "bad_value")
            if len(it) > 150: return u.inv(tid, "bad_value")
        bg = u.int_in(d["budget_cents"], 0, 1000000000)
        if bg is None: return u.inv(tid, "bad_range")
        wk = u.int_in(d["timeline_weeks"], 1, 520)
        if wk is None: return u.inv(tid, "bad_range")
        ct = d.get("contractor")
        if ct is not None:
            if not isinstance(ct, str): return u.inv(tid, "bad_value")
            if len(ct) > 80: return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "plan_count": len(pl), "budget_dollars": bg // 100, "timeline_weeks": wk}

    CHECK_FNS = {
        "onet-21874-review-employee-safety-programs-adequacy": fn_check_review_safety,
        "onet-21880-compile-analyze-interpret-statistical-data": fn_check_analyze_stats,
        "onet-21881-write-revise-safety-regulations-codes": fn_check_write_regs,
        "onet-21887-design-complete-hull-superstructure-according": fn_check_design_hull,
        "onet-21893-prepare-plans-estimates-design-construction": fn_check_prepare_plans
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_dexp(tid, d, u):
        def he(n, q):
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
        cap = u.int_in(d["budget_cents"], 1, 10**14)
        l = u.int_in(d["labor_cents"], 0, 10**14)
        e = u.int_in(d["equip_cents"], 0, 10**14)
        v = u.int_in(d["vendor_cents"], 0, 10**14)
        if any(x is None for x in (cap, l, e, v)):
            return u.inv(tid, "bad_input")
        tot = sum((l, e, v))
        return {
            "task_id": tid,
            "status": "valid",
            "spent_cents": tot,
            "remaining_cents": cap - tot,
            "util_bps": he(tot * 10000, cap),
            "over_budget": tot > cap,
        }

    def fn_check_crpt(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m_due = u.int_in(d["milestones_due"], 1, 10000)
        m_done = u.int_in(d["milestones_done"], 0, 10000)
        open_q = u.int_in(d["open_rfis"], 0, 10000)
        lim_q = u.int_in(d["max_rfis"], 0, 10000)
        if any(v is None for v in (m_due, m_done, open_q, lim_q)) or m_done > m_due:
            return u.inv(tid, "bad_input")
        bps = bankers(m_done * 10000, m_due)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_milestones": m_due - m_done,
            "completion_bps": bps,
            "on_track": bps >= 8000 and open_q <= lim_q,
        }

    def fn_check_sreq(tid, d, u):
        def round_he(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h0 = u.int_in(d["prev_hours"], 1, 1000000)
        h1 = u.int_in(d["est_hours"], 0, 1000000)
        c0 = u.int_in(d["prev_cents"], 1, 10**13)
        c1 = u.int_in(d["est_cents"], 0, 10**13)
        cap = u.int_in(d["var_cap_bps"], 0, 10000)
        if any(x is None for x in (h0, h1, c0, c1, cap)):
            return u.inv(tid, "bad_input")
        dh = round_he((h1 - h0) * 10000, h0)
        dc = round_he((c1 - c0) * 10000, c0)
        flag = (dh > cap or dh < -cap) or (dc > cap or dc < -cap)
        return {
            "task_id": tid,
            "status": "valid",
            "hours_var_bps": dh,
            "cost_var_bps": dc,
            "needs_review": flag,
        }

    def fn_check_pfeas(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["unit_price_cents"], 1, 10**9)
        c = u.int_in(d["unit_cost_cents"], 0, 10**9)
        dev = u.int_in(d["dev_cents"], 0, 10**14)
        qty = u.int_in(d["forecast_units"], 1, 10**8)
        if any(v is None for v in (p, c, dev, qty)):
            return u.inv(tid, "bad_input")
        m = p - c
        be = -((-dev) // m) if m > 0 else None
        prof = qty * m - dev
        return {
            "task_id": tid,
            "status": "valid",
            "unit_margin_cents": m,
            "breakeven_units": be,
            "net_profit_cents": prof,
            "feasible": m > 0 and prof >= 0,
        }

    def fn_check_movhl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["run_hrs"], 0, 10**7)
        step = u.int_in(d["overhaul_iv_hrs"], 1, 10**6)
        per_day = u.int_in(d["daily_hrs"], 1, 24)
        work = u.int_in(d["crew_hrs_needed"], 1, 10000)
        if any(v is None for v in (r, step, per_day, work)):
            return u.inv(tid, "bad_input")
        mod = r % step
        if mod == 0:
            left = 0 if r > 0 else step
        else:
            left = step - mod
        days, _ = divmod(left, per_day)
        shifts = -((-work) // 8)
        return {
            "task_id": tid,
            "status": "valid",
            "hrs_to_overhaul": left,
            "days_until": days,
            "crew_shifts": shifts,
            "due_now": left == 0,
        }

    CHECK_FNS = {
        "onet-21902-maintain-records-engineering-department-expense": fn_check_dexp,
        "onet-21907-maintain-contact-formulate-reports-contractors": fn_check_crpt,
        "onet-21912-review-requests-compare-them-previous": fn_check_sreq,
        "onet-21913-analyze-data-feasibility-product-proposals": fn_check_pfeas,
        "onet-21914-schedule-machine-overhauls-servicing-electrical": fn_check_movhl,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_eplan(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["load_amps"], 1, 10000)
        bk = u.int_in(d["breaker_amps"], 1, 10000)
        cont = d["cont_load"]
        amp = u.int_in(d["wire_ampacity"], 1, 10000)
        if any(x is None for x in (ld, bk, amp)) or not isinstance(cont, bool):
            return u.inv(tid, "bad_input")
        need_a = -((-(ld * 125)) // 100) if cont else ld
        b_ok = bk >= need_a
        w_ok = amp >= bk
        return {
            "task_id": tid,
            "status": "valid",
            "required_amps": need_a,
            "breaker_ok": b_ok,
            "wire_ok": w_ok,
            "compliant": b_ok and w_ok,
        }

    def fn_check_slog(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        lack = [nm for nm in req if d.get(nm) is None]
        if lack:
            return u.need(tid, lack)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["tests_run"], 1, 100000)
        f = u.int_in(d["tests_failed"], 0, 100000)
        e = u.int_in(d["log_entries"], 0, 10**7)
        m = u.int_in(d["min_entries_per_test"], 1, 1000)
        if any(v is None for v in (n, f, e, m)) or f > n:
            return u.inv(tid, "bad_input")
        min_e = n * m
        ok_cnt = n - f
        return {
            "task_id": tid,
            "status": "valid",
            "required_entries": min_e,
            "log_complete": e >= min_e,
            "pass_bps": he(ok_cnt * 10000, n),
        }

    def fn_check_rest(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        kg = u.int_in(d["material_kg"], 1, 10**7)
        cpk = u.int_in(d["cents_per_kg"], 1, 10**8)
        w = u.int_in(d["waste_bps"], 0, 10000)
        h = u.int_in(d["eng_hrs"], 0, 100000)
        r = u.int_in(d["eng_rate_cents"], 0, 10**8)
        if any(x is None for x in (kg, cpk, w, h, r)):
            return u.inv(tid, "bad_input")
        gkg = -((-(kg * (10000 + w))) // 10000)
        mc = gkg * cpk
        ec = h * r
        return {
            "task_id": tid,
            "status": "valid",
            "gross_kg": gkg,
            "material_cents": mc,
            "eng_cents": ec,
            "total_cents": sum((mc, ec)),
        }

    def fn_check_logic(tid, d, u):
        def bankers(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [nm for nm in req if d.get(nm) is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["clock_mhz"], 1, 10000)
        su = u.int_in(d["setup_ps"], 0, 100000)
        cb = u.int_in(d["comb_ps"], 0, 1000000)
        q = u.int_in(d["clk_q_ps"], 0, 100000)
        if any(v is None for v in (f, su, cb, q)):
            return u.inv(tid, "bad_input")
        per = bankers(1000000, f)
        tot = sum((su, cb, q))
        sl = per - tot
        return {
            "task_id": tid,
            "status": "valid",
            "period_ps": per,
            "path_ps": tot,
            "slack_ps": sl,
            "timing_met": tot <= per,
        }

    def fn_check_eprog(tid, d, u):
        def he(n, q):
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
        b0 = u.int_in(d["base_co2_kg"], 1, 10**10)
        cut = u.int_in(d["target_cut_bps"], 0, 10000)
        act = u.int_in(d["actual_co2_kg"], 0, 10**10)
        off = u.int_in(d["offset_kg"], 0, 10**10)
        if any(v is None for v in (b0, cut, act, off)):
            return u.inv(tid, "bad_input")
        goal = he(b0 * (10000 - cut), 10000)
        net = act - off if act > off else 0
        return {
            "task_id": tid,
            "status": "valid",
            "target_co2_kg": goal,
            "net_co2_kg": net,
            "target_met": net <= goal,
        }

    CHECK_FNS = {
        "onet-21981-review-electrical-engineering-plans-adherence": fn_check_eplan,
        "onet-21984-maintain-logs-manuals-document-testing": fn_check_slog,
        "onet-21986-calculate-design-specifications-cost-material": fn_check_rest,
        "onet-22005-analyze-engineering-designs-logic-digital": fn_check_logic,
        "onet-22010-develop-implement-programs-environmental-impact": fn_check_eprog,
    }
    return CHECK_FNS


def _init_b3():
    import datetime

    ROUTES = {
        "inv_rec": "onet-22011-establish-maintain-inventory-records-documentatio",
        "prod_cost": "onet-22023-analyze-estimate-report-production-costs",
        "prod_doc": "onet-22039-prepare-production-documents-standard-operating",
        "equip_mon": "onet-22051-monitor-equipment-during-operation-adherence",
        "nano_data": "onet-22052-collect-compile-nanotechnology-research-engineeri",
    }

    def fn_check_inv_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        absent = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                absent.append(f)
        if absent:
            return u.need(tid, absent)
        sku = u.str_id(d["sku"])
        qty = u.int_in(d["qty"], 0, 1000000)
        cost = u.int_in(d["unit_cost_cents"], 0, 100000000)
        as_of = u.parse_date(d["as_of"])
        loc = d.get("location", "main")
        if sku is None or qty is None or cost is None or as_of is None or u.str_id(loc) is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "sku": sku, "qty": qty,
                "unit_cost_cents": cost, "total_cents": qty * cost,
                "as_of": as_of.isoformat(), "location": loc}

    def fn_check_prod_cost(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        absent = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                absent.append(f)
        if absent:
            return u.need(tid, absent)
        units = u.int_in(d["units"], 1, 1000000)
        mat = u.int_in(d["material_cents"], 0, 1000000000)
        lab = u.int_in(d["labor_cents"], 0, 1000000000)
        ovh = u.int_in(d["overhead_cents"], 0, 1000000000)
        batch = d.get("batch", "b1")
        if units is None or mat is None or lab is None or ovh is None or u.str_id(batch) is None:
            return u.inv(tid, "bad_input")
        total = mat + lab + ovh
        return {"task_id": tid, "status": "valid", "units": units,
                "material_cents": mat, "labor_cents": lab, "overhead_cents": ovh,
                "total_cents": total, "per_unit_cents": u.div_he(total, units), "batch": batch}

    def fn_check_prod_doc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        absent = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                absent.append(f)
        if absent:
            return u.need(tid, absent)
        doc_id = u.str_id(d["doc_id"])
        rev = u.int_in(d["revision"], 1, 10000)
        eff = u.parse_date(d["effective_date"])
        appr = d["approved"]
        owner = d.get("owner", "qa")
        if doc_id is None or rev is None or eff is None or type(appr) is not bool or u.str_id(owner) is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "doc_id": doc_id, "revision": rev,
                "effective_date": eff.isoformat(), "approved": appr, "owner": owner}

    def fn_check_equip_mon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        absent = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                absent.append(f)
        if absent:
            return u.need(tid, absent)
        asset = u.str_id(d["asset_id"])
        p = u.int_in(d["pressure_kpa"], 0, 1000000)
        lo = u.int_in(d["min_kpa"], 0, 1000000)
        hi = u.int_in(d["max_kpa"], 0, 1000000)
        shift = d.get("shift", "a")
        if asset is None or p is None or lo is None or hi is None or lo > hi or u.str_id(shift) is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "asset_id": asset,
                "pressure_kpa": p, "min_kpa": lo, "max_kpa": hi,
                "within_spec": lo <= p <= hi, "shift": shift}

    def fn_check_nano_data(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        for k in d:
            if k not in ALLOWED_FIELDS[tid]:
                return u.inv(tid, "bad_input")
        absent = []
        for f in REQ_FIELDS[tid]:
            if f not in d:
                absent.append(f)
        if absent:
            return u.need(tid, absent)
        sid = u.str_id(d["sample_id"])
        meas = u.int_in(d["measurement"], -1000000000, 1000000000)
        unit = u.str_id(d["unit"])
        reps = u.int_in(d["replicates"], 1, 1000)
        op = d.get("operator", "tech")
        if sid is None or meas is None or unit is None or reps is None or u.str_id(op) is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "sample_id": sid,
                "measurement": meas, "unit": unit, "replicates": reps,
                "mean": u.div_he(meas, reps), "operator": op}

    CHECK_FNS = {
        ROUTES["inv_rec"]: fn_check_inv_rec,
        ROUTES["prod_cost"]: fn_check_prod_cost,
        ROUTES["prod_doc"]: fn_check_prod_doc,
        ROUTES["equip_mon"]: fn_check_equip_mon,
        ROUTES["nano_data"]: fn_check_nano_data,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Review employee safety programs to determine their adequacy": "onet-21874-review-employee-safety-programs-adequacy",
  "Compile, analyze, and interpret statistical data related to occupational illnesses and accidents": "onet-21880-compile-analyze-interpret-statistical-data",
  "Write and revise safety regulations and codes": "onet-21881-write-revise-safety-regulations-codes",
  "Design complete hull and superstructure according to specifications and test data": "onet-21887-design-complete-hull-superstructure-according",
  "Prepare plans, estimates, design and construction schedules, and contract specifications": "onet-21893-prepare-plans-estimates-design-construction",
  "Maintain records of engineering department activities": "onet-21902-maintain-records-engineering-department-expense",
  "Maintain contact with, and formulate reports for": "onet-21907-maintain-contact-formulate-reports-contractors",
  "Review work requests and compare them with previous work completed on ships": "onet-21912-review-requests-compare-them-previous",
  "Analyze data to determine feasibility of product proposals": "onet-21913-analyze-data-feasibility-product-proposals",
  "Schedule machine overhauls and the servicing of electrical, heating, ventilation, refrigeration, water": "onet-21914-schedule-machine-overhauls-servicing-electrical",
  "Review electrical engineering plans to ensure adherence to design specifications and compliance": "onet-21981-review-electrical-engineering-plans-adherence",
  "Maintain system logs or manuals to document testing or operation of equipment": "onet-21984-maintain-logs-manuals-document-testing",
  "Calculate design specifications or cost, material, and resource estimates": "onet-21986-calculate-design-specifications-cost-material",
  "Analyze engineering designs of logic or digital circuitry, motor controls, instrumentation": "onet-22005-analyze-engineering-designs-logic-digital",
  "Develop or implement programs related to the environmental impact of engineering activities": "onet-22010-develop-implement-programs-environmental-impact",
  "Establish and maintain inventory, records, or documentation systems": "onet-22011-establish-maintain-inventory-records-documentatio",
  "Analyze, estimate, or report production costs": "onet-22023-analyze-estimate-report-production-costs",
  "Prepare production documents": "onet-22039-prepare-production-documents-standard-operating",
  "Monitor equipment during operation to ensure adherence to specifications for characteristics such as pressure": "onet-22051-monitor-equipment-during-operation-adherence",
  "Collect or compile nanotechnology research or engineering data": "onet-22052-collect-compile-nanotechnology-research-engineeri"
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
