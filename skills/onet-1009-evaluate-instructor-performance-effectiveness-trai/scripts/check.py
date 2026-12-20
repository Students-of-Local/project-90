#!/usr/bin/env python3
"""Clean-room independent verifier for onet-1009-evaluate-instructor-performance-effectiveness-trai."""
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
  "onet-1009-evaluate-instructor-performance-effectiveness-trai": "onet-1009-evaluate-instructor-performance-effectiveness-trai",
  "onet-1013-develop-organize-training-manuals-multimedia": "onet-1013-develop-organize-training-manuals-multimedia",
  "onet-1015-analyze-training-needs-develop-new": "onet-1015-analyze-training-needs-develop-new",
  "onet-10870-prepare-reports-selection-survey-statistics": "onet-10870-prepare-reports-selection-survey-statistics",
  "onet-1106-assign-duties-schedule-shifts": "onet-1106-assign-duties-schedule-shifts",
  "onet-15371-write-project-proposals-grant-applications": "onet-15371-write-project-proposals-grant-applications",
  "onet-15382-monitor-evaluate-effectiveness-sustainability-pro": "onet-15382-monitor-evaluate-effectiveness-sustainability-pro",
  "onet-15412-audit-inspect-subcontractor-facilities-external": "onet-15412-audit-inspect-subcontractor-facilities-external",
  "onet-15415-review-update-standard-operating-quality": "onet-15415-review-update-standard-operating-quality",
  "onet-15416-produce-reports-regarding-nonconformance-products": "onet-15416-produce-reports-regarding-nonconformance-products",
  "onet-15612-schedule-subjects-appointments-inpatient-stays": "onet-15612-schedule-subjects-appointments-inpatient-stays",
  "onet-15619-compile-water-resource-data-geographic": "onet-15619-compile-water-resource-data-geographic",
  "onet-15620-compile-maintain-documentation-health-body": "onet-15620-compile-maintain-documentation-health-body",
  "onet-15664-develop-implement-monitor-security-valuation": "onet-15664-develop-implement-monitor-security-valuation",
  "onet-15673-develop-direct-development-offering-documents": "onet-15673-develop-direct-development-offering-documents",
  "onet-15782-perform-cash-audits-deposit-investigations": "onet-15782-perform-cash-audits-deposit-investigations",
  "onet-15784-monitor-review-paperwork-prevent-error": "onet-15784-monitor-review-paperwork-prevent-error",
  "onet-15785-maintain-databases-bad-check-logs": "onet-15785-maintain-databases-bad-check-logs",
  "onet-15796-maintain-documentation-loss-prevention-activity": "onet-15796-maintain-documentation-loss-prevention-activity",
  "onet-15802-assess-security-needs-across-locations": "onet-15802-assess-security-needs-across-locations"
}
REQ_FIELDS = {
  "onet-1009-evaluate-instructor-performance-effectiveness-trai": [
    "record_id",
    "unit_count",
    "score_bps",
    "target_bps"
  ],
  "onet-1013-develop-organize-training-manuals-multimedia": [
    "record_id",
    "unit_count",
    "score_bps",
    "target_bps"
  ],
  "onet-1015-analyze-training-needs-develop-new": [
    "record_id",
    "unit_count",
    "score_bps",
    "target_bps"
  ],
  "onet-10870-prepare-reports-selection-survey-statistics": [
    "record_id",
    "unit_count",
    "score_bps",
    "target_bps"
  ],
  "onet-1106-assign-duties-schedule-shifts": [
    "record_id",
    "unit_count",
    "score_bps",
    "target_bps"
  ],
  "onet-15371-write-project-proposals-grant-applications": [
    "requested_cents",
    "match_cents",
    "eligible_cents",
    "pages"
  ],
  "onet-15382-monitor-evaluate-effectiveness-sustainability-pro": [
    "baseline",
    "target",
    "actual",
    "weight_bps"
  ],
  "onet-15412-audit-inspect-subcontractor-facilities-external": [
    "findings_major",
    "findings_minor",
    "findings_obs",
    "audit_days"
  ],
  "onet-15415-review-update-standard-operating-quality": [
    "procedures_total",
    "procedures_reviewed",
    "procedures_updated",
    "overdue_days"
  ],
  "onet-15416-produce-reports-regarding-nonconformance-products": [
    "units_produced",
    "defect_units",
    "root_causes_identified",
    "root_causes_total"
  ],
  "onet-15612-schedule-subjects-appointments-inpatient-stays": [
    "subject_id",
    "visit_date",
    "duration_min",
    "slots",
    "capacity_per_slot"
  ],
  "onet-15619-compile-water-resource-data-geographic": [
    "basin_id",
    "sample_date",
    "points",
    "area_sq_m",
    "flow_lps"
  ],
  "onet-15620-compile-maintain-documentation-health-body": [
    "water_body_id",
    "report_date",
    "ph_tenths",
    "do_mg_l_tenths",
    "turbidity_ntu"
  ],
  "onet-15664-develop-implement-monitor-security-valuation": [
    "policy_id",
    "effective_date",
    "portfolio_cents",
    "collateral_cents",
    "haircut_bps"
  ],
  "onet-15673-develop-direct-development-offering-documents": [
    "doc_id",
    "filing_date",
    "pages",
    "review_hours",
    "cost_cents_per_page"
  ],
  "onet-15782-perform-cash-audits-deposit-investigations": [
    "store_id",
    "audit_date",
    "counted_cents",
    "expected_cents",
    "deposit_cents",
    "variance_limit_bps"
  ],
  "onet-15784-monitor-review-paperwork-prevent-error": [
    "location_id",
    "review_date",
    "documents_reviewed",
    "errors_found",
    "shortage_cents",
    "sales_cents",
    "threshold_bps"
  ],
  "onet-15785-maintain-databases-bad-check-logs": [
    "record_id",
    "log_date",
    "bad_checks",
    "offenders",
    "alarm_activations",
    "repeat_offenders"
  ],
  "onet-15796-maintain-documentation-loss-prevention-activity": [
    "activity_id",
    "activity_date",
    "cases_total",
    "cases_closed",
    "loss_cents",
    "recovered_cents"
  ],
  "onet-15802-assess-security-needs-across-locations": [
    "region_id",
    "assessment_date",
    "locations",
    "high_risk_locations",
    "guards_available",
    "cost_per_guard_cents",
    "budget_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-1009-evaluate-instructor-performance-effectiveness-trai": [
    "record_id",
    "score_bps",
    "target_bps",
    "unit_count"
  ],
  "onet-1013-develop-organize-training-manuals-multimedia": [
    "record_id",
    "score_bps",
    "target_bps",
    "unit_count"
  ],
  "onet-1015-analyze-training-needs-develop-new": [
    "record_id",
    "score_bps",
    "target_bps",
    "unit_count"
  ],
  "onet-10870-prepare-reports-selection-survey-statistics": [
    "record_id",
    "score_bps",
    "target_bps",
    "unit_count"
  ],
  "onet-1106-assign-duties-schedule-shifts": [
    "record_id",
    "score_bps",
    "target_bps",
    "unit_count"
  ],
  "onet-15371-write-project-proposals-grant-applications": [
    "eligible_cents",
    "match_cents",
    "pages",
    "requested_cents"
  ],
  "onet-15382-monitor-evaluate-effectiveness-sustainability-pro": [
    "actual",
    "baseline",
    "target",
    "weight_bps"
  ],
  "onet-15412-audit-inspect-subcontractor-facilities-external": [
    "audit_days",
    "findings_major",
    "findings_minor",
    "findings_obs"
  ],
  "onet-15415-review-update-standard-operating-quality": [
    "overdue_days",
    "procedures_reviewed",
    "procedures_total",
    "procedures_updated"
  ],
  "onet-15416-produce-reports-regarding-nonconformance-products": [
    "defect_units",
    "root_causes_identified",
    "root_causes_total",
    "units_produced"
  ],
  "onet-15612-schedule-subjects-appointments-inpatient-stays": [
    "capacity_per_slot",
    "duration_min",
    "slots",
    "subject_id",
    "visit_date"
  ],
  "onet-15619-compile-water-resource-data-geographic": [
    "area_sq_m",
    "basin_id",
    "flow_lps",
    "points",
    "sample_date"
  ],
  "onet-15620-compile-maintain-documentation-health-body": [
    "do_mg_l_tenths",
    "ph_tenths",
    "report_date",
    "turbidity_ntu",
    "water_body_id"
  ],
  "onet-15664-develop-implement-monitor-security-valuation": [
    "collateral_cents",
    "effective_date",
    "haircut_bps",
    "policy_id",
    "portfolio_cents"
  ],
  "onet-15673-develop-direct-development-offering-documents": [
    "cost_cents_per_page",
    "doc_id",
    "filing_date",
    "pages",
    "review_hours"
  ],
  "onet-15782-perform-cash-audits-deposit-investigations": [
    "audit_date",
    "counted_cents",
    "deposit_cents",
    "expected_cents",
    "store_id",
    "variance_limit_bps"
  ],
  "onet-15784-monitor-review-paperwork-prevent-error": [
    "documents_reviewed",
    "errors_found",
    "location_id",
    "review_date",
    "sales_cents",
    "shortage_cents",
    "threshold_bps"
  ],
  "onet-15785-maintain-databases-bad-check-logs": [
    "alarm_activations",
    "bad_checks",
    "log_date",
    "offenders",
    "record_id",
    "repeat_offenders"
  ],
  "onet-15796-maintain-documentation-loss-prevention-activity": [
    "activity_date",
    "activity_id",
    "cases_closed",
    "cases_total",
    "loss_cents",
    "recovered_cents"
  ],
  "onet-15802-assess-security-needs-across-locations": [
    "assessment_date",
    "budget_cents",
    "cost_per_guard_cents",
    "guards_available",
    "high_risk_locations",
    "locations",
    "region_id"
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
    T1 = "onet-1009-evaluate-instructor-performance-effectiveness-trai"

    T2 = "onet-1013-develop-organize-training-manuals-multimedia"

    T3 = "onet-1015-analyze-training-needs-develop-new"

    T4 = "onet-10870-prepare-reports-selection-survey-statistics"

    T5 = "onet-1106-assign-duties-schedule-shifts"

    REQ = ("record_id", "unit_count", "score_bps", "target_bps")

    def fn_check_t1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = []
        for f in REQ:
            if d.get(f) is None:
                absent.append(f)
        if absent:
            return u.need(tid, absent)
        parsed = [u.str_id(d["record_id"]), u.int_in(d["unit_count"], 1, 10000),
                  u.int_in(d["score_bps"], 0, 10000), u.int_in(d["target_bps"], 1, 10000)]
        if any(v is None for v in parsed):
            return u.inv(tid, "bad_input")
        rid, uc, sb, tb = parsed
        return {"task_id": tid, "status": "valid", "record_id": rid,
                "effectiveness_bps": sb, "gap_bps": sb - tb,
                "rating_bps": u.div_he(sb * 10000, tb), "meets_target": sb >= tb}

    def fn_check_t2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        holes = [f for f in REQ if d.get(f) is None]
        if holes:
            return u.need(tid, holes)
        rid = u.str_id(d["record_id"])
        uc = u.int_in(d["unit_count"], 1, 10000)
        sb = u.int_in(d["score_bps"], 0, 10000)
        tb = u.int_in(d["target_bps"], 1, 10000)
        if rid is None or uc is None or sb is None or tb is None:
            return u.inv(tid, "bad_input")
        short = max(0, tb - sb)
        return {"task_id": tid, "status": "valid", "record_id": rid,
                "completeness_bps": sb, "deficit_bps": short,
                "readiness_bps": u.div_he(sb * 10000, tb), "ready": sb >= tb}

    def fn_check_t3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in REQ if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        vals = [u.str_id(d["record_id"]), u.int_in(d["unit_count"], 1, 10000),
                u.int_in(d["score_bps"], 0, 10000), u.int_in(d["target_bps"], 1, 10000)]
        if None in vals:
            return u.inv(tid, "bad_input")
        rid, uc, sb, tb = vals
        cov = u.div_he(sb * 10000, tb)
        return {"task_id": tid, "status": "valid", "record_id": rid,
                "need_gap_bps": tb - sb, "coverage_bps": cov,
                "action_needed": sb < tb}

    def fn_check_t4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gaps = []
        for f in REQ:
            if d.get(f) is None:
                gaps.append(f)
        if gaps:
            return u.need(tid, gaps)
        rid = u.str_id(d["record_id"])
        uc = u.int_in(d["unit_count"], 1, 10000)
        sb = u.int_in(d["score_bps"], 0, 10000)
        tb = u.int_in(d["target_bps"], 1, 10000)
        if rid is None or uc is None or sb is None or tb is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "record_id": rid,
                "rate_bps": sb, "margin_bps": sb - tb, "sample_ok": uc >= 30}

    def fn_check_t5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        holes = [f for f in REQ if d.get(f) is None]
        if holes:
            return u.need(tid, holes)
        parsed = [u.str_id(d["record_id"]), u.int_in(d["unit_count"], 1, 10000),
                  u.int_in(d["score_bps"], 0, 10000), u.int_in(d["target_bps"], 1, 10000)]
        if any(v is None for v in parsed):
            return u.inv(tid, "bad_input")
        rid, uc, sb, tb = parsed
        per = u.div_he(sb * 10000, uc)
        return {"task_id": tid, "status": "valid", "record_id": rid,
                "hours_per_unit_bps": per, "overtime_bps": max(0, per - tb),
                "shift_ok": per <= tb}

    CHECK_FNS = {T1: fn_check_t1, T2: fn_check_t2, T3: fn_check_t3,
                 T4: fn_check_t4, T5: fn_check_t5}
    return CHECK_FNS


def _init_b1():
    def fn_check_proposal(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        absent = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if absent: return u.need(tid, absent)
        allowed = ALLOWED_FIELDS[tid]
        for k in d:
            if k not in allowed: return u.inv(tid, "bad_input")
        v = {}
        for f, lo, hi in (("requested_cents", 0, 10**12), ("match_cents", 0, 10**12), ("eligible_cents", 0, 10**12), ("pages", 1, 500)):
            x = u.int_in(d[f], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            v[f] = x
        tot = v["requested_cents"] + v["match_cents"]
        if tot <= 0: return u.inv(tid, "bad_input")
        m = u.div_he(v["match_cents"] * 10000, tot)
        e = u.div_he(min(v["eligible_cents"], tot) * 10000, tot)
        s = min(100, (m + e) // 200)
        return {"task_id": tid, "status": "valid", "total_cents": tot, "match_bps": m, "eligible_bps": e, "score": s}

    def fn_check_sustain(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if need: return u.need(tid, need)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        b = u.int_in(d["baseline"], 0, 10**9)
        t = u.int_in(d["target"], 0, 10**9)
        a = u.int_in(d["actual"], 0, 10**9)
        w = u.int_in(d["weight_bps"], 0, 10000)
        if b is None or t is None or a is None or w is None: return u.inv(tid, "bad_input")
        span = b - t
        if span <= 0: return u.inv(tid, "bad_input")
        delta = b - a
        att = u.div_he(delta * 10000, span)
        wb = att * w // 10000
        return {"task_id": tid, "status": "valid", "improvement": delta, "attainment_bps": att, "weighted_bps": wb}

    def fn_check_audit(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        vals = []
        for f, lo, hi in (("findings_major", 0, 1000), ("findings_minor", 0, 1000), ("findings_obs", 0, 1000), ("audit_days", 1, 365)):
            x = u.int_in(d[f], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            vals.append(x)
        rp = vals[0] * 5 + vals[1] * 2 + vals[2]
        sb = max(0, 10000 - rp * 100)
        return {"task_id": tid, "status": "valid", "risk_points": rp, "score_bps": sb}

    def fn_check_sop(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if need: return u.need(tid, need)
        if set(d) - ALLOWED_FIELDS[tid]: return u.inv(tid, "bad_input")
        tot = u.int_in(d["procedures_total"], 1, 100000)
        rev = u.int_in(d["procedures_reviewed"], 0, 100000)
        upd = u.int_in(d["procedures_updated"], 0, 100000)
        od = u.int_in(d["overdue_days"], 0, 3650)
        if tot is None or rev is None or upd is None or od is None: return u.inv(tid, "bad_input")
        if rev > tot or upd > tot: return u.inv(tid, "bad_input")
        rb = u.div_he(rev * 10000, tot)
        ub = u.div_he(upd * 10000, tot)
        sb = max(0, min(rb, ub) - od * 10)
        return {"task_id": tid, "status": "valid", "review_bps": rb, "update_bps": ub, "score_bps": sb}

    def fn_check_defect(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = [f for f in REQ_FIELDS[tid] if f not in d or d[f] is None]
        if missing: return u.need(tid, missing)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        vals = []
        for f, lo, hi in (("units_produced", 1, 10**9), ("defect_units", 0, 10**9), ("root_causes_identified", 0, 10000), ("root_causes_total", 1, 10000)):
            x = u.int_in(d[f], lo, hi)
            if x is None: return u.inv(tid, "bad_input")
            vals.append(x)
        up, du, ri, rt = vals
        if du > up or ri > rt: return u.inv(tid, "bad_input")
        db = u.div_he(du * 10000, up)
        rb = u.div_he(ri * 10000, rt)
        sb = max(0, rb - db)
        return {"task_id": tid, "status": "valid", "defect_bps": db, "root_cause_bps": rb, "score_bps": sb}

    CHECK_FNS = {
        "onet-15371-write-project-proposals-grant-applications": fn_check_proposal,
        "onet-15382-monitor-evaluate-effectiveness-sustainability-pro": fn_check_sustain,
        "onet-15412-audit-inspect-subcontractor-facilities-external": fn_check_audit,
        "onet-15415-review-update-standard-operating-quality": fn_check_sop,
        "onet-15416-produce-reports-regarding-nonconformance-products": fn_check_defect,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_schedule(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("subject_id", "visit_date", "duration_min", "slots", "capacity_per_slot")
        absent = []
        for k in keys:
            if k not in d or d[k] is None: absent.append(k)
        if absent: return u.need(tid, absent)
        a = u.str_id(d["subject_id"]); b = u.parse_date(d["visit_date"])
        c = u.int_in(d["duration_min"], 1, 1440); e = u.int_in(d["slots"], 1, 100)
        g = u.int_in(d["capacity_per_slot"], 1, 1000)
        if a is None or b is None or c is None or e is None or g is None: return u.inv(tid, "bad_input")
        req_slots = (c - 1) // 60 + 1; avail = e * g
        if avail < req_slots: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": avail - req_slots}

    def fn_check_water_gis(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("basin_id", "sample_date", "points", "area_sq_m", "flow_lps")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        if u.str_id(d["basin_id"]) is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["sample_date"]) is None: return u.inv(tid, "bad_input")
        x3 = u.int_in(d["points"], 1, 10000)
        if x3 is None: return u.inv(tid, "bad_input")
        x4 = u.int_in(d["area_sq_m"], 1, 1000000000)
        if x4 is None: return u.inv(tid, "bad_input")
        x5 = u.int_in(d["flow_lps"], 0, 1000000000)
        if x5 is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": u.div_he(x3 * 1000000, x4) + x5}

    def fn_check_water_health(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("water_body_id", "report_date", "ph_tenths", "do_mg_l_tenths", "turbidity_ntu")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        if u.str_id(d["water_body_id"]) is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["report_date"]) is None: return u.inv(tid, "bad_input")
        p = u.int_in(d["ph_tenths"], 0, 140)
        if p is None: return u.inv(tid, "bad_input")
        o = u.int_in(d["do_mg_l_tenths"], 0, 200)
        if o is None: return u.inv(tid, "bad_input")
        t = u.int_in(d["turbidity_ntu"], 0, 10000)
        if t is None: return u.inv(tid, "bad_input")
        val = 1000 - abs(p - 70) * 10 - abs(o - 80) * 5 - t // 10
        if val < 0: val = 0
        return {"task_id": tid, "status": "valid", "value": val}

    def fn_check_security_val(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("policy_id", "effective_date", "portfolio_cents", "collateral_cents", "haircut_bps")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        if u.str_id(d["policy_id"]) is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["effective_date"]) is None: return u.inv(tid, "bad_input")
        p = u.int_in(d["portfolio_cents"], 0, 1000000000000000)
        if p is None: return u.inv(tid, "bad_input")
        c = u.int_in(d["collateral_cents"], 0, 1000000000000000)
        if c is None: return u.inv(tid, "bad_input")
        h = u.int_in(d["haircut_bps"], 0, 10000)
        if h is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": p - u.div_he(p * h, 10000) - c}

    def fn_check_offering_docs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("doc_id", "filing_date", "pages", "review_hours", "cost_cents_per_page")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent: return u.need(tid, absent)
        if u.str_id(d["doc_id"]) is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["filing_date"]) is None: return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 10000)
        if pg is None: return u.inv(tid, "bad_input")
        hr = u.int_in(d["review_hours"], 0, 100000)
        if hr is None: return u.inv(tid, "bad_input")
        cpp = u.int_in(d["cost_cents_per_page"], 0, 1000000000)
        if cpp is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": pg * cpp + hr * 15000}

    CHECK_FNS = {
        "onet-15612-schedule-subjects-appointments-inpatient-stays": fn_check_schedule,
        "onet-15619-compile-water-resource-data-geographic": fn_check_water_gis,
        "onet-15620-compile-maintain-documentation-health-body": fn_check_water_health,
        "onet-15664-develop-implement-monitor-security-valuation": fn_check_security_val,
        "onet-15673-develop-direct-development-offering-documents": fn_check_offering_docs,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_cash(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = []
        for k in ("store_id", "audit_date", "counted_cents", "expected_cents", "deposit_cents", "variance_limit_bps"):
            if k not in d: absent.append(k)
        if absent: return u.need(tid, absent)
        if u.str_id(d["store_id"]) is None: return u.inv(tid, "bad_input")
        if u.parse_date(d["audit_date"]) is None: return u.inv(tid, "bad_input")
        nums = []
        for k, lo, hi in (("counted_cents", 0, 10**12), ("expected_cents", 0, 10**12), ("deposit_cents", 0, 10**12), ("variance_limit_bps", 0, 10000)):
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            nums.append(v)
        counted, expected, deposit, limit = nums
        diff = counted - expected; dep = deposit - counted
        allow = u.div_he(expected * limit, 10000)
        good = dep == 0 and -allow <= diff <= allow
        return {"task_id": tid, "status": "valid", "variance_cents": diff, "deposit_gap_cents": dep, "tolerance_cents": allow, "ok": good}

    def fn_check_paper(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = []
        for k in ("location_id", "review_date", "documents_reviewed", "errors_found", "shortage_cents", "sales_cents", "threshold_bps"):
            if k not in d: need.append(k)
        if need: return u.need(tid, need)
        if u.str_id(d["location_id"]) is None or u.parse_date(d["review_date"]) is None: return u.inv(tid, "bad_input")
        reviewed = u.int_in(d["documents_reviewed"], 1, 10**6)
        found = u.int_in(d["errors_found"], 0, 10**6)
        shortage = u.int_in(d["shortage_cents"], 0, 10**12)
        sales = u.int_in(d["sales_cents"], 1, 10**12)
        threshold = u.int_in(d["threshold_bps"], 0, 10000)
        if reviewed is None or found is None or shortage is None or sales is None or threshold is None: return u.inv(tid, "bad_input")
        if found > reviewed: return u.inv(tid, "bad_input")
        rate = u.div_he(found * 10000, reviewed)
        ratio = u.div_he(shortage * 10000, sales)
        return {"task_id": tid, "status": "valid", "error_rate_bps": rate, "shortage_bps": ratio, "flagged": rate > threshold or ratio > threshold}

    def fn_check_bad(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = []
        for k in ("record_id", "log_date", "bad_checks", "offenders", "alarm_activations", "repeat_offenders"):
            if k not in d: absent.append(k)
        if absent: return u.need(tid, absent)
        if u.str_id(d["record_id"]) is None or u.parse_date(d["log_date"]) is None: return u.inv(tid, "bad_input")
        checks = u.int_in(d["bad_checks"], 0, 10**6)
        people = u.int_in(d["offenders"], 1, 10**6)
        alarms = u.int_in(d["alarm_activations"], 0, 10**6)
        repeats = u.int_in(d["repeat_offenders"], 0, 10**6)
        if checks is None or people is None or alarms is None or repeats is None: return u.inv(tid, "bad_input")
        if repeats > people: return u.inv(tid, "bad_input")
        events = checks + alarms
        repeat_bps = u.div_he(repeats * 10000, people)
        return {"task_id": tid, "status": "valid", "total_events": events, "repeat_rate_bps": repeat_bps, "risk_flag": repeat_bps >= 2500 or events >= 10}

    def fn_check_loss(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = []
        for k in ("activity_id", "activity_date", "cases_total", "cases_closed", "loss_cents", "recovered_cents"):
            if k not in d: missing.append(k)
        if missing: return u.need(tid, missing)
        if u.str_id(d["activity_id"]) is None or u.parse_date(d["activity_date"]) is None: return u.inv(tid, "bad_input")
        total_cases = u.int_in(d["cases_total"], 0, 10**6)
        closed = u.int_in(d["cases_closed"], 0, 10**6)
        loss = u.int_in(d["loss_cents"], 0, 10**12)
        recovered = u.int_in(d["recovered_cents"], 0, 10**12)
        if total_cases is None or closed is None or loss is None or recovered is None: return u.inv(tid, "bad_input")
        if closed > total_cases or recovered > loss: return u.inv(tid, "bad_input")
        bps = 0 if loss == 0 else u.div_he(recovered * 10000, loss)
        return {"task_id": tid, "status": "valid", "open_cases": total_cases - closed, "net_loss_cents": loss - recovered, "recovery_bps": bps}

    def fn_check_sec(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        absent = []
        for k in ("region_id", "assessment_date", "locations", "high_risk_locations", "guards_available", "cost_per_guard_cents", "budget_cents"):
            if k not in d: absent.append(k)
        if absent: return u.need(tid, absent)
        if u.str_id(d["region_id"]) is None or u.parse_date(d["assessment_date"]) is None: return u.inv(tid, "bad_input")
        vals = []
        for k, lo, hi in (("locations", 1, 10**6), ("high_risk_locations", 0, 10**6), ("guards_available", 0, 10**6), ("cost_per_guard_cents", 0, 10**12), ("budget_cents", 0, 10**12)):
            v = u.int_in(d[k], lo, hi)
            if v is None: return u.inv(tid, "bad_input")
            vals.append(v)
        loc, hr, ga, cpg, bud = vals
        if hr > loc: return u.inv(tid, "bad_input")
        need = loc + hr
        cost = cpg * need
        cov = 0 if need == 0 else u.div_he(ga * 10000, need)
        return {"task_id": tid, "status": "valid", "required_guards": need, "deployment_cost_cents": cost, "coverage_bps": cov, "adequate": ga >= need and cost <= bud}

    CHECK_FNS = {
        "onet-15782-perform-cash-audits-deposit-investigations": fn_check_cash,
        "onet-15784-monitor-review-paperwork-prevent-error": fn_check_paper,
        "onet-15785-maintain-databases-bad-check-logs": fn_check_bad,
        "onet-15796-maintain-documentation-loss-prevention-activity": fn_check_loss,
        "onet-15802-assess-security-needs-across-locations": fn_check_sec,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Evaluate instructor performance and the effectiveness of training programs": "onet-1009-evaluate-instructor-performance-effectiveness-trai",
  "Develop and organize training manuals, multimedia visual aids, and other educational materials": "onet-1013-develop-organize-training-manuals-multimedia",
  "Analyze training needs to develop new training programs or modify and improve existing programs": "onet-1015-analyze-training-needs-develop-new",
  "Prepare reports of selection, survey, or other statistics and recommendations for corrective action": "onet-10870-prepare-reports-selection-survey-statistics",
  "Assign duties to workers, and schedule shifts": "onet-1106-assign-duties-schedule-shifts",
  "Write project proposals, grant applications, or other documents to pursue funding for environmental initiatives": "onet-15371-write-project-proposals-grant-applications",
  "Monitor and evaluate effectiveness of sustainability programs": "onet-15382-monitor-evaluate-effectiveness-sustainability-pro",
  "Audit and inspect subcontractor facilities including external laboratories": "onet-15412-audit-inspect-subcontractor-facilities-external",
  "Review and update standard operating procedures or quality assurance manuals": "onet-15415-review-update-standard-operating-quality",
  "Produce reports regarding nonconformance of products or processes, daily production quality, root cause analyses": "onet-15416-produce-reports-regarding-nonconformance-products",
  "Schedule subjects for appointments, procedures, or inpatient stays as required by study protocols": "onet-15612-schedule-subjects-appointments-inpatient-stays",
  "Compile water resource data, using geographic information systems (GIS) or global position systems (GPS) software": "onet-15619-compile-water-resource-data-geographic",
  "Compile and maintain documentation on the health of a body of water": "onet-15620-compile-maintain-documentation-health-body",
  "Develop, implement, or monitor security valuation policies": "onet-15664-develop-implement-monitor-security-valuation",
  "Develop or direct development of offering documents or marketing materials": "onet-15673-develop-direct-development-offering-documents",
  "Perform cash audits and deposit investigations to fully account for store cash": "onet-15782-perform-cash-audits-deposit-investigations",
  "Monitor and review paperwork procedures and systems to prevent error-related shortages": "onet-15784-monitor-review-paperwork-prevent-error",
  "Maintain databases such as bad check logs, reports on multiple offenders, and alarm activation lists": "onet-15785-maintain-databases-bad-check-logs",
  "Maintain documentation of all loss prevention activity": "onet-15796-maintain-documentation-loss-prevention-activity",
  "Assess security needs across locations to ensure proper deployment of loss prevention resources": "onet-15802-assess-security-needs-across-locations"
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
