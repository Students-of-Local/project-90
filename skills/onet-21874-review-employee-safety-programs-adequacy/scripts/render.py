#!/usr/bin/env python3
"""Deterministic renderer for onet-21874-review-employee-safety-programs-adequacy."""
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

    def fn_render_review_safety(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_value")
        programs = d.get("programs")
        if not isinstance(programs, list) or len(programs) == 0: return u.inv(tid, "bad_value")
        for p in programs:
            if not isinstance(p, str) or len(p) > 200: return u.inv(tid, "bad_value")
        review_date = u.parse_date(d.get("review_date"))
        if review_date is None: return u.inv(tid, "bad_date")
        auditor = d.get("auditor")
        if auditor is not None and (not isinstance(auditor, str) or len(auditor) > 100): return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "program_count": len(programs), "review_date": d["review_date"]}

    def fn_render_analyze_stats(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_value")
        incidents = d.get("incidents")
        if not isinstance(incidents, list): return u.inv(tid, "bad_value")
        total = 0
        for i in incidents:
            val = u.int_in(i, 0, 10000)
            if val is None: return u.inv(tid, "bad_value")
            total += val
        start = u.parse_date(d.get("period_start"))
        end = u.parse_date(d.get("period_end"))
        if start is None or end is None: return u.inv(tid, "bad_date")
        if start > end: return u.inv(tid, "bad_date")
        sev = d.get("severity_index")
        if sev is not None:
            si = u.int_in(sev, 1, 100)
            if si is None: return u.inv(tid, "bad_range")
        return {"task_id": tid, "status": "valid", "total_incidents": total, "period_days": (end - start).days}

    def fn_render_write_regs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_value")
        regs = d.get("regulations")
        if not isinstance(regs, list) or len(regs) == 0: return u.inv(tid, "bad_value")
        for r in regs:
            if not isinstance(r, str) or len(r) > 500: return u.inv(tid, "bad_value")
        rev_date = u.parse_date(d.get("revision_date"))
        if rev_date is None: return u.inv(tid, "bad_date")
        jur = d.get("jurisdiction")
        if jur is not None and (not isinstance(jur, str) or len(jur) > 50): return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "regulation_count": len(regs), "revision_date": d["revision_date"]}

    def fn_render_design_hull(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_value")
        specs = d.get("specs")
        if not isinstance(specs, dict): return u.inv(tid, "bad_value")
        for sk, sv in specs.items():
            if not isinstance(sk, str) or not isinstance(sv, (int, str)): return u.inv(tid, "bad_value")
        test_data = d.get("test_data")
        if not isinstance(test_data, list): return u.inv(tid, "bad_value")
        for td in test_data:
            if not isinstance(td, (int, str)): return u.inv(tid, "bad_value")
        mf = d.get("material_factor")
        if mf is not None:
            fac = u.int_in(mf, 1, 1000)
            if fac is None: return u.inv(tid, "bad_range")
        return {"task_id": tid, "status": "valid", "spec_count": len(specs), "test_count": len(test_data)}

    def fn_render_prepare_plans(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_value")
        missing = [f for f in REQ_FIELDS[tid] if f not in d]
        if missing: return u.need(tid, missing)
        for k in d:
            if k not in ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_value")
        plans = d.get("plans")
        if not isinstance(plans, list) or len(plans) == 0: return u.inv(tid, "bad_value")
        for p in plans:
            if not isinstance(p, str) or len(p) > 150: return u.inv(tid, "bad_value")
        budget = u.int_in(d.get("budget_cents"), 0, 1000000000)
        if budget is None: return u.inv(tid, "bad_range")
        weeks = u.int_in(d.get("timeline_weeks"), 1, 520)
        if weeks is None: return u.inv(tid, "bad_range")
        cont = d.get("contractor")
        if cont is not None and (not isinstance(cont, str) or len(cont) > 80): return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "plan_count": len(plans), "budget_dollars": budget // 100, "timeline_weeks": weeks}

    RENDER_FNS = {
        "onet-21874-review-employee-safety-programs-adequacy": fn_render_review_safety,
        "onet-21880-compile-analyze-interpret-statistical-data": fn_render_analyze_stats,
        "onet-21881-write-revise-safety-regulations-codes": fn_render_write_regs,
        "onet-21887-design-complete-hull-superstructure-according": fn_render_design_hull,
        "onet-21893-prepare-plans-estimates-design-construction": fn_render_prepare_plans
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_dexp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["budget_cents"], 1, 10**14)
        lb = u.int_in(d["labor_cents"], 0, 10**14)
        eq = u.int_in(d["equip_cents"], 0, 10**14)
        vn = u.int_in(d["vendor_cents"], 0, 10**14)
        if None in (bd, lb, eq, vn):
            return u.inv(tid, "bad_input")
        spent = lb + eq + vn
        rem = bd - spent
        util = u.div_he(spent * 10000, bd)
        return {
            "task_id": tid,
            "status": "valid",
            "spent_cents": spent,
            "remaining_cents": rem,
            "util_bps": util,
            "over_budget": spent > bd,
        }

    def fn_render_crpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        due = u.int_in(d["milestones_due"], 1, 10000)
        done = u.int_in(d["milestones_done"], 0, 10000)
        rfi = u.int_in(d["open_rfis"], 0, 10000)
        mr = u.int_in(d["max_rfis"], 0, 10000)
        if None in (due, done, rfi, mr) or done > due:
            return u.inv(tid, "bad_input")
        pct = u.div_he(done * 10000, due)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_milestones": due - done,
            "completion_bps": pct,
            "on_track": (pct >= 8000) and (rfi <= mr),
        }

    def fn_render_sreq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ph = u.int_in(d["prev_hours"], 1, 1000000)
        eh = u.int_in(d["est_hours"], 0, 1000000)
        pc = u.int_in(d["prev_cents"], 1, 10**13)
        ec = u.int_in(d["est_cents"], 0, 10**13)
        vc = u.int_in(d["var_cap_bps"], 0, 10000)
        if None in (ph, eh, pc, ec, vc):
            return u.inv(tid, "bad_input")
        hv = u.div_he((eh - ph) * 10000, ph)
        cv = u.div_he((ec - pc) * 10000, pc)
        return {
            "task_id": tid,
            "status": "valid",
            "hours_var_bps": hv,
            "cost_var_bps": cv,
            "needs_review": (abs(hv) > vc) or (abs(cv) > vc),
        }

    def fn_render_pfeas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        up = u.int_in(d["unit_price_cents"], 1, 10**9)
        uc = u.int_in(d["unit_cost_cents"], 0, 10**9)
        dv = u.int_in(d["dev_cents"], 0, 10**14)
        fu = u.int_in(d["forecast_units"], 1, 10**8)
        if None in (up, uc, dv, fu):
            return u.inv(tid, "bad_input")
        margin = up - uc
        be_units = (dv + margin - 1) // margin if margin > 0 else None
        net_profit = margin * fu - dv
        return {
            "task_id": tid,
            "status": "valid",
            "unit_margin_cents": margin,
            "breakeven_units": be_units,
            "net_profit_cents": net_profit,
            "feasible": (margin > 0) and (net_profit >= 0),
        }

    def fn_render_movhl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rh = u.int_in(d["run_hrs"], 0, 10**7)
        iv = u.int_in(d["overhaul_iv_hrs"], 1, 10**6)
        dh = u.int_in(d["daily_hrs"], 1, 24)
        ch = u.int_in(d["crew_hrs_needed"], 1, 10000)
        if None in (rh, iv, dh, ch):
            return u.inv(tid, "bad_input")
        rem_hrs = max(0, iv - (rh % iv)) if rh % iv != 0 else (0 if rh > 0 else iv)
        days_until = rem_hrs // dh
        shifts_req = (ch + 7) // 8
        return {
            "task_id": tid,
            "status": "valid",
            "hrs_to_overhaul": rem_hrs,
            "days_until": days_until,
            "crew_shifts": shifts_req,
            "due_now": rem_hrs == 0,
        }

    RENDER_FNS = {
        "onet-21902-maintain-records-engineering-department-expense": fn_render_dexp,
        "onet-21907-maintain-contact-formulate-reports-contractors": fn_render_crpt,
        "onet-21912-review-requests-compare-them-previous": fn_render_sreq,
        "onet-21913-analyze-data-feasibility-product-proposals": fn_render_pfeas,
        "onet-21914-schedule-machine-overhauls-servicing-electrical": fn_render_movhl,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_eplan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        la = u.int_in(d["load_amps"], 1, 10000)
        ba = u.int_in(d["breaker_amps"], 1, 10000)
        cl = d["cont_load"]
        wa = u.int_in(d["wire_ampacity"], 1, 10000)
        if None in (la, ba, wa) or type(cl) is not bool:
            return u.inv(tid, "bad_input")
        req_amps = (la * 125 + 99) // 100 if cl else la
        return {
            "task_id": tid,
            "status": "valid",
            "required_amps": req_amps,
            "breaker_ok": ba >= req_amps,
            "wire_ok": wa >= ba,
            "compliant": (ba >= req_amps) and (wa >= ba),
        }

    def fn_render_slog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["tests_run"], 1, 100000)
        tf = u.int_in(d["tests_failed"], 0, 100000)
        le = u.int_in(d["log_entries"], 0, 10**7)
        me = u.int_in(d["min_entries_per_test"], 1, 1000)
        if None in (tr, tf, le, me) or tf > tr:
            return u.inv(tid, "bad_input")
        req_ent = tr * me
        pass_bps = u.div_he((tr - tf) * 10000, tr)
        return {
            "task_id": tid,
            "status": "valid",
            "required_entries": req_ent,
            "log_complete": le >= req_ent,
            "pass_bps": pass_bps,
        }

    def fn_render_rest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mk = u.int_in(d["material_kg"], 1, 10**7)
        ck = u.int_in(d["cents_per_kg"], 1, 10**8)
        wb = u.int_in(d["waste_bps"], 0, 10000)
        eh = u.int_in(d["eng_hrs"], 0, 100000)
        er = u.int_in(d["eng_rate_cents"], 0, 10**8)
        if None in (mk, ck, wb, eh, er):
            return u.inv(tid, "bad_input")
        gross_kg = (mk * (10000 + wb) + 9999) // 10000
        mat_c = gross_kg * ck
        eng_c = eh * er
        return {
            "task_id": tid,
            "status": "valid",
            "gross_kg": gross_kg,
            "material_cents": mat_c,
            "eng_cents": eng_c,
            "total_cents": mat_c + eng_c,
        }

    def fn_render_logic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mhz = u.int_in(d["clock_mhz"], 1, 10000)
        sp = u.int_in(d["setup_ps"], 0, 100000)
        cp = u.int_in(d["comb_ps"], 0, 1000000)
        cq = u.int_in(d["clk_q_ps"], 0, 100000)
        if None in (mhz, sp, cp, cq):
            return u.inv(tid, "bad_input")
        period_ps = u.div_he(1000000, mhz)
        path_ps = cq + cp + sp
        slack_ps = period_ps - path_ps
        return {
            "task_id": tid,
            "status": "valid",
            "period_ps": period_ps,
            "path_ps": path_ps,
            "slack_ps": slack_ps,
            "timing_met": slack_ps >= 0,
        }

    def fn_render_eprog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bs = u.int_in(d["base_co2_kg"], 1, 10**10)
        tc = u.int_in(d["target_cut_bps"], 0, 10000)
        ac = u.int_in(d["actual_co2_kg"], 0, 10**10)
        of = u.int_in(d["offset_kg"], 0, 10**10)
        if None in (bs, tc, ac, of):
            return u.inv(tid, "bad_input")
        target_kg = u.div_he(bs * (10000 - tc), 10000)
        net_kg = max(0, ac - of)
        return {
            "task_id": tid,
            "status": "valid",
            "target_co2_kg": target_kg,
            "net_co2_kg": net_kg,
            "target_met": net_kg <= target_kg,
        }

    RENDER_FNS = {
        "onet-21981-review-electrical-engineering-plans-adherence": fn_render_eplan,
        "onet-21984-maintain-logs-manuals-document-testing": fn_render_slog,
        "onet-21986-calculate-design-specifications-cost-material": fn_render_rest,
        "onet-22005-analyze-engineering-designs-logic-digital": fn_render_logic,
        "onet-22010-develop-implement-programs-environmental-impact": fn_render_eprog,
    }
    return RENDER_FNS


def _init_b3():
    import datetime

    ROUTES = {
        "inv_rec": "onet-22011-establish-maintain-inventory-records-documentatio",
        "prod_cost": "onet-22023-analyze-estimate-report-production-costs",
        "prod_doc": "onet-22039-prepare-production-documents-standard-operating",
        "equip_mon": "onet-22051-monitor-equipment-during-operation-adherence",
        "nano_data": "onet-22052-collect-compile-nanotechnology-research-engineeri",
    }

    def fn_render_inv_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        sku = u.str_id(d.get("sku"))
        qty = u.int_in(d.get("qty"), 0, 1000000)
        cost = u.int_in(d.get("unit_cost_cents"), 0, 100000000)
        as_of = u.parse_date(d.get("as_of"))
        loc = d.get("location", "main")
        if sku is None or qty is None or cost is None or as_of is None or u.str_id(loc) is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "sku": sku, "qty": qty,
                "unit_cost_cents": cost, "total_cents": qty * cost,
                "as_of": as_of.isoformat(), "location": loc}

    def fn_render_prod_cost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        units = u.int_in(d.get("units"), 1, 1000000)
        mat = u.int_in(d.get("material_cents"), 0, 1000000000)
        lab = u.int_in(d.get("labor_cents"), 0, 1000000000)
        ovh = u.int_in(d.get("overhead_cents"), 0, 1000000000)
        batch = d.get("batch", "b1")
        if units is None or mat is None or lab is None or ovh is None or u.str_id(batch) is None:
            return u.inv(tid, "bad_input")
        total = mat + lab + ovh
        return {"task_id": tid, "status": "valid", "units": units,
                "material_cents": mat, "labor_cents": lab, "overhead_cents": ovh,
                "total_cents": total, "per_unit_cents": u.div_he(total, units), "batch": batch}

    def fn_render_prod_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        doc_id = u.str_id(d.get("doc_id"))
        rev = u.int_in(d.get("revision"), 1, 10000)
        eff = u.parse_date(d.get("effective_date"))
        appr = d.get("approved")
        owner = d.get("owner", "qa")
        if doc_id is None or rev is None or eff is None or not isinstance(appr, bool) or u.str_id(owner) is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "doc_id": doc_id, "revision": rev,
                "effective_date": eff.isoformat(), "approved": appr, "owner": owner}

    def fn_render_equip_mon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        asset = u.str_id(d.get("asset_id"))
        p = u.int_in(d.get("pressure_kpa"), 0, 1000000)
        lo = u.int_in(d.get("min_kpa"), 0, 1000000)
        hi = u.int_in(d.get("max_kpa"), 0, 1000000)
        shift = d.get("shift", "a")
        if asset is None or p is None or lo is None or hi is None or lo > hi or u.str_id(shift) is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "asset_id": asset,
                "pressure_kpa": p, "min_kpa": lo, "max_kpa": hi,
                "within_spec": lo <= p <= hi, "shift": shift}

    def fn_render_nano_data(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        miss = [f for f in REQ_FIELDS[tid] if f not in d]
        if miss:
            return u.need(tid, miss)
        sid = u.str_id(d.get("sample_id"))
        meas = u.int_in(d.get("measurement"), -1000000000, 1000000000)
        unit = u.str_id(d.get("unit"))
        reps = u.int_in(d.get("replicates"), 1, 1000)
        op = d.get("operator", "tech")
        if sid is None or meas is None or unit is None or reps is None or u.str_id(op) is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "sample_id": sid,
                "measurement": meas, "unit": unit, "replicates": reps,
                "mean": u.div_he(meas, reps), "operator": op}

    RENDER_FNS = {
        ROUTES["inv_rec"]: fn_render_inv_rec,
        ROUTES["prod_cost"]: fn_render_prod_cost,
        ROUTES["prod_doc"]: fn_render_prod_doc,
        ROUTES["equip_mon"]: fn_render_equip_mon,
        ROUTES["nano_data"]: fn_render_nano_data,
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
