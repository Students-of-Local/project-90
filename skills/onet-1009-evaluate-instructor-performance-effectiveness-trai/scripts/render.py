#!/usr/bin/env python3
"""Deterministic renderer for onet-1009-evaluate-instructor-performance-effectiveness-trai."""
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

    def fn_render_t1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["record_id"])
        uc = u.int_in(d["unit_count"], 1, 10000)
        sb = u.int_in(d["score_bps"], 0, 10000)
        tb = u.int_in(d["target_bps"], 1, 10000)
        if rid is None or uc is None or sb is None or tb is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "record_id": rid,
                "effectiveness_bps": sb, "gap_bps": sb - tb,
                "rating_bps": u.div_he(sb * 10000, tb), "meets_target": sb >= tb}

    def fn_render_t2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["record_id"])
        uc = u.int_in(d["unit_count"], 1, 10000)
        sb = u.int_in(d["score_bps"], 0, 10000)
        tb = u.int_in(d["target_bps"], 1, 10000)
        if rid is None or uc is None or sb is None or tb is None:
            return u.inv(tid, "bad_input")
        deficit = tb - sb if tb > sb else 0
        return {"task_id": tid, "status": "valid", "record_id": rid,
                "completeness_bps": sb, "deficit_bps": deficit,
                "readiness_bps": u.div_he(sb * 10000, tb), "ready": sb >= tb}

    def fn_render_t3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["record_id"])
        uc = u.int_in(d["unit_count"], 1, 10000)
        sb = u.int_in(d["score_bps"], 0, 10000)
        tb = u.int_in(d["target_bps"], 1, 10000)
        if rid is None or uc is None or sb is None or tb is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "record_id": rid,
                "need_gap_bps": tb - sb, "coverage_bps": u.div_he(sb * 10000, tb),
                "action_needed": sb < tb}

    def fn_render_t4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["record_id"])
        uc = u.int_in(d["unit_count"], 1, 10000)
        sb = u.int_in(d["score_bps"], 0, 10000)
        tb = u.int_in(d["target_bps"], 1, 10000)
        if rid is None or uc is None or sb is None or tb is None:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "record_id": rid,
                "rate_bps": sb, "margin_bps": sb - tb, "sample_ok": uc >= 30}

    def fn_render_t5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["record_id"])
        uc = u.int_in(d["unit_count"], 1, 10000)
        sb = u.int_in(d["score_bps"], 0, 10000)
        tb = u.int_in(d["target_bps"], 1, 10000)
        if rid is None or uc is None or sb is None or tb is None:
            return u.inv(tid, "bad_input")
        per = u.div_he(sb * 10000, uc)
        over = per - tb if per > tb else 0
        return {"task_id": tid, "status": "valid", "record_id": rid,
                "hours_per_unit_bps": per, "overtime_bps": over, "shift_ok": per <= tb}

    RENDER_FNS = {T1: fn_render_t1, T2: fn_render_t2, T3: fn_render_t3,
                  T4: fn_render_t4, T5: fn_render_t5}
    return RENDER_FNS


def _init_b1():
    def fn_render_proposal(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        rc = u.int_in(d["requested_cents"], 0, 10**12)
        mc = u.int_in(d["match_cents"], 0, 10**12)
        ec = u.int_in(d["eligible_cents"], 0, 10**12)
        pg = u.int_in(d["pages"], 1, 500)
        if None in (rc, mc, ec, pg): return u.inv(tid, "bad_input")
        tot = rc + mc
        if tot <= 0: return u.inv(tid, "bad_input")
        mb = u.div_he(mc * 10000, tot)
        eb = u.div_he(min(ec, tot) * 10000, tot)
        sc = min(100, (mb + eb) // 200)
        return {"task_id": tid, "status": "valid", "total_cents": tot, "match_bps": mb, "eligible_bps": eb, "score": sc}

    def fn_render_sustain(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        b = u.int_in(d["baseline"], 0, 10**9)
        t = u.int_in(d["target"], 0, 10**9)
        a = u.int_in(d["actual"], 0, 10**9)
        w = u.int_in(d["weight_bps"], 0, 10000)
        if None in (b, t, a, w): return u.inv(tid, "bad_input")
        gap = b - t
        if gap <= 0: return u.inv(tid, "bad_input")
        gain = b - a
        rate = u.div_he(gain * 10000, gap)
        weighted = rate * w // 10000
        return {"task_id": tid, "status": "valid", "improvement": gain, "attainment_bps": rate, "weighted_bps": weighted}

    def fn_render_audit(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        mj = u.int_in(d["findings_major"], 0, 1000)
        mn = u.int_in(d["findings_minor"], 0, 1000)
        ob = u.int_in(d["findings_obs"], 0, 1000)
        ad = u.int_in(d["audit_days"], 1, 365)
        if None in (mj, mn, ob, ad): return u.inv(tid, "bad_input")
        rp = mj * 5 + mn * 2 + ob
        sb = max(0, 10000 - rp * 100)
        return {"task_id": tid, "status": "valid", "risk_points": rp, "score_bps": sb}

    def fn_render_sop(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        tot = u.int_in(d["procedures_total"], 1, 100000)
        rev = u.int_in(d["procedures_reviewed"], 0, 100000)
        upd = u.int_in(d["procedures_updated"], 0, 100000)
        od = u.int_in(d["overdue_days"], 0, 3650)
        if None in (tot, rev, upd, od): return u.inv(tid, "bad_input")
        if rev > tot or upd > tot: return u.inv(tid, "bad_input")
        rb = u.div_he(rev * 10000, tot)
        ub = u.div_he(upd * 10000, tot)
        sb = max(0, min(rb, ub) - od * 10)
        return {"task_id": tid, "status": "valid", "review_bps": rb, "update_bps": ub, "score_bps": sb}

    def fn_render_defect(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        miss = [f for f in req if f not in d or d[f] is None]
        if miss: return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d): return u.inv(tid, "bad_input")
        up = u.int_in(d["units_produced"], 1, 10**9)
        du = u.int_in(d["defect_units"], 0, 10**9)
        ri = u.int_in(d["root_causes_identified"], 0, 10000)
        rt = u.int_in(d["root_causes_total"], 1, 10000)
        if None in (up, du, ri, rt): return u.inv(tid, "bad_input")
        if du > up or ri > rt: return u.inv(tid, "bad_input")
        db = u.div_he(du * 10000, up)
        rb = u.div_he(ri * 10000, rt)
        sb = max(0, rb - db)
        return {"task_id": tid, "status": "valid", "defect_bps": db, "root_cause_bps": rb, "score_bps": sb}

    RENDER_FNS = {
        "onet-15371-write-project-proposals-grant-applications": fn_render_proposal,
        "onet-15382-monitor-evaluate-effectiveness-sustainability-pro": fn_render_sustain,
        "onet-15412-audit-inspect-subcontractor-facilities-external": fn_render_audit,
        "onet-15415-review-update-standard-operating-quality": fn_render_sop,
        "onet-15416-produce-reports-regarding-nonconformance-products": fn_render_defect,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_schedule(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("subject_id", "visit_date", "duration_min", "slots", "capacity_per_slot")
        miss = [f for f in req if d.get(f) is None]
        if miss: return u.need(tid, miss)
        sid = u.str_id(d["subject_id"]); vd = u.parse_date(d["visit_date"])
        dur = u.int_in(d["duration_min"], 1, 1440); sl = u.int_in(d["slots"], 1, 100)
        cap = u.int_in(d["capacity_per_slot"], 1, 1000)
        if None in (sid, vd, dur, sl, cap): return u.inv(tid, "bad_input")
        need = (dur + 59) // 60; tot = sl * cap
        if tot < need: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": tot - need}

    def fn_render_water_gis(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("basin_id", "sample_date", "points", "area_sq_m", "flow_lps")
        miss = [f for f in req if d.get(f) is None]
        if miss: return u.need(tid, miss)
        bid = u.str_id(d["basin_id"]); sd = u.parse_date(d["sample_date"])
        pts = u.int_in(d["points"], 1, 10000); area = u.int_in(d["area_sq_m"], 1, 1000000000)
        flow = u.int_in(d["flow_lps"], 0, 1000000000)
        if None in (bid, sd, pts, area, flow): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": u.div_he(pts * 1000000, area) + flow}

    def fn_render_water_health(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("water_body_id", "report_date", "ph_tenths", "do_mg_l_tenths", "turbidity_ntu")
        miss = [f for f in req if d.get(f) is None]
        if miss: return u.need(tid, miss)
        wid = u.str_id(d["water_body_id"]); rd = u.parse_date(d["report_date"])
        ph = u.int_in(d["ph_tenths"], 0, 140); do = u.int_in(d["do_mg_l_tenths"], 0, 200)
        tb = u.int_in(d["turbidity_ntu"], 0, 10000)
        if None in (wid, rd, ph, do, tb): return u.inv(tid, "bad_input")
        sc = 1000 - abs(ph - 70) * 10 - abs(do - 80) * 5 - tb // 10
        if sc < 0: sc = 0
        return {"task_id": tid, "status": "valid", "value": sc}

    def fn_render_security_val(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("policy_id", "effective_date", "portfolio_cents", "collateral_cents", "haircut_bps")
        miss = [f for f in req if d.get(f) is None]
        if miss: return u.need(tid, miss)
        pid = u.str_id(d["policy_id"]); ed = u.parse_date(d["effective_date"])
        port = u.int_in(d["portfolio_cents"], 0, 1000000000000000)
        coll = u.int_in(d["collateral_cents"], 0, 1000000000000000)
        hc = u.int_in(d["haircut_bps"], 0, 10000)
        if None in (pid, ed, port, coll, hc): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": port - u.div_he(port * hc, 10000) - coll}

    def fn_render_offering_docs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("doc_id", "filing_date", "pages", "review_hours", "cost_cents_per_page")
        miss = [f for f in req if d.get(f) is None]
        if miss: return u.need(tid, miss)
        did = u.str_id(d["doc_id"]); fd = u.parse_date(d["filing_date"])
        pg = u.int_in(d["pages"], 1, 10000); hr = u.int_in(d["review_hours"], 0, 100000)
        cpp = u.int_in(d["cost_cents_per_page"], 0, 1000000000)
        if None in (did, fd, pg, hr, cpp): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "value": pg * cpp + hr * 15000}

    RENDER_FNS = {
        "onet-15612-schedule-subjects-appointments-inpatient-stays": fn_render_schedule,
        "onet-15619-compile-water-resource-data-geographic": fn_render_water_gis,
        "onet-15620-compile-maintain-documentation-health-body": fn_render_water_health,
        "onet-15664-develop-implement-monitor-security-valuation": fn_render_security_val,
        "onet-15673-develop-direct-development-offering-documents": fn_render_offering_docs,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_cash(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("store_id", "audit_date", "counted_cents", "expected_cents", "deposit_cents", "variance_limit_bps")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        sid = u.str_id(d["store_id"]); dt = u.parse_date(d["audit_date"])
        cc = u.int_in(d["counted_cents"], 0, 10**12); ec = u.int_in(d["expected_cents"], 0, 10**12)
        dc = u.int_in(d["deposit_cents"], 0, 10**12); bps = u.int_in(d["variance_limit_bps"], 0, 10000)
        if None in (sid, dt, cc, ec, dc, bps): return u.inv(tid, "bad_input")
        var = cc - ec; gap = dc - cc; tol = u.div_he(ec * bps, 10000)
        return {"task_id": tid, "status": "valid", "variance_cents": var, "deposit_gap_cents": gap, "tolerance_cents": tol, "ok": abs(var) <= tol and gap == 0}

    def fn_render_paper(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("location_id", "review_date", "documents_reviewed", "errors_found", "shortage_cents", "sales_cents", "threshold_bps")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        lid = u.str_id(d["location_id"]); dt = u.parse_date(d["review_date"])
        docs = u.int_in(d["documents_reviewed"], 1, 10**6); errs = u.int_in(d["errors_found"], 0, 10**6)
        short = u.int_in(d["shortage_cents"], 0, 10**12); sales = u.int_in(d["sales_cents"], 1, 10**12)
        thr = u.int_in(d["threshold_bps"], 0, 10000)
        if None in (lid, dt, docs, errs, short, sales, thr): return u.inv(tid, "bad_input")
        if errs > docs: return u.inv(tid, "bad_input")
        er = u.div_he(errs * 10000, docs); sr = u.div_he(short * 10000, sales)
        return {"task_id": tid, "status": "valid", "error_rate_bps": er, "shortage_bps": sr, "flagged": er > thr or sr > thr}

    def fn_render_bad(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("record_id", "log_date", "bad_checks", "offenders", "alarm_activations", "repeat_offenders")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        rid = u.str_id(d["record_id"]); dt = u.parse_date(d["log_date"])
        bc = u.int_in(d["bad_checks"], 0, 10**6); off = u.int_in(d["offenders"], 1, 10**6)
        aa = u.int_in(d["alarm_activations"], 0, 10**6); ro = u.int_in(d["repeat_offenders"], 0, 10**6)
        if None in (rid, dt, bc, off, aa, ro): return u.inv(tid, "bad_input")
        if ro > off: return u.inv(tid, "bad_input")
        total = bc + aa; rate = u.div_he(ro * 10000, off)
        return {"task_id": tid, "status": "valid", "total_events": total, "repeat_rate_bps": rate, "risk_flag": rate >= 2500 or total >= 10}

    def fn_render_loss(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("activity_id", "activity_date", "cases_total", "cases_closed", "loss_cents", "recovered_cents")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        aid = u.str_id(d["activity_id"]); dt = u.parse_date(d["activity_date"])
        tot = u.int_in(d["cases_total"], 0, 10**6); clo = u.int_in(d["cases_closed"], 0, 10**6)
        loss = u.int_in(d["loss_cents"], 0, 10**12); rec = u.int_in(d["recovered_cents"], 0, 10**12)
        if None in (aid, dt, tot, clo, loss, rec): return u.inv(tid, "bad_input")
        if clo > tot or rec > loss: return u.inv(tid, "bad_input")
        bps = 0 if loss == 0 else u.div_he(rec * 10000, loss)
        return {"task_id": tid, "status": "valid", "open_cases": tot - clo, "net_loss_cents": loss - rec, "recovery_bps": bps}

    def fn_render_sec(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("region_id", "assessment_date", "locations", "high_risk_locations", "guards_available", "cost_per_guard_cents", "budget_cents")
        miss = [k for k in req if k not in d]
        if miss: return u.need(tid, miss)
        rid = u.str_id(d["region_id"]); dt = u.parse_date(d["assessment_date"])
        loc = u.int_in(d["locations"], 1, 10**6); hr = u.int_in(d["high_risk_locations"], 0, 10**6)
        ga = u.int_in(d["guards_available"], 0, 10**6); cpg = u.int_in(d["cost_per_guard_cents"], 0, 10**12)
        bud = u.int_in(d["budget_cents"], 0, 10**12)
        if None in (rid, dt, loc, hr, ga, cpg, bud): return u.inv(tid, "bad_input")
        if hr > loc: return u.inv(tid, "bad_input")
        need = loc + hr
        cost = need * cpg
        cov = 0 if need == 0 else u.div_he(ga * 10000, need)
        return {"task_id": tid, "status": "valid", "required_guards": need, "deployment_cost_cents": cost, "coverage_bps": cov, "adequate": ga >= need and cost <= bud}

    RENDER_FNS = {
        "onet-15782-perform-cash-audits-deposit-investigations": fn_render_cash,
        "onet-15784-monitor-review-paperwork-prevent-error": fn_render_paper,
        "onet-15785-maintain-databases-bad-check-logs": fn_render_bad,
        "onet-15796-maintain-documentation-loss-prevention-activity": fn_render_loss,
        "onet-15802-assess-security-needs-across-locations": fn_render_sec,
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
