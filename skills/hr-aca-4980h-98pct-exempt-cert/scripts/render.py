#!/usr/bin/env python3
"""Deterministic renderer for hr-aca-4980h-98pct-exempt-cert."""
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
  "hr-aca-4980h-98pct-exempt-cert": "hr-aca-4980h-98pct-exempt-cert",
  "hr-aca-95pct-4980h-exposure": "hr-aca-95pct-4980h-exposure",
  "hr-aca-ale-50-fte-threshold": "hr-aca-ale-50-fte-threshold",
  "hr-ada-assistive-tech-sla": "hr-ada-assistive-tech-sla",
  "hr-analytics-cost-per-hire-shrm": "hr-analytics-cost-per-hire-shrm",
  "hr-ben-erisa-5500-100-count": "hr-ben-erisa-5500-100-count",
  "hr-ben-pcory-fee-covered-lives": "hr-ben-pcory-fee-covered-lives",
  "hr-ben-rx-gag-gagclause-attest": "hr-ben-rx-gag-gagclause-attest",
  "hr-ben-sec125-key-25pct-test": "hr-ben-sec125-key-25pct-test",
  "hr-biz-ab5-abc-contractor-audit": "hr-biz-ab5-abc-contractor-audit",
  "hr-timecard-or-mfg-10h-55h-cap": "hr-timecard-or-mfg-10h-55h-cap",
  "hr-wfm-cross-train-skill-matrix": "hr-wfm-cross-train-skill-matrix",
  "hr-wfm-dot-hos-11h-14h-60h-qa": "hr-wfm-dot-hos-11h-14h-60h-qa",
  "hr-wfm-faa-part117-duty-limits": "hr-wfm-faa-part117-duty-limits",
  "hr-wfm-field-crew-perdiem-zones": "hr-wfm-field-crew-perdiem-zones",
  "hr-wfm-interval-shrinkage-audit": "hr-wfm-interval-shrinkage-audit",
  "hr-wfm-kiosk-badge-tailgate-qa": "hr-wfm-kiosk-badge-tailgate-qa",
  "hr-wfm-multi-site-labor-charge": "hr-wfm-multi-site-labor-charge",
  "hr-wfm-overtime-cost-attribution": "hr-wfm-overtime-cost-attribution",
  "hr-wfm-seasonal-peak-ramp-plan": "hr-wfm-seasonal-peak-ramp-plan"
}
REQ_FIELDS = {
  "hr-aca-4980h-98pct-exempt-cert": [
    "ft_total",
    "ft_offered",
    "dep_total",
    "dep_offered"
  ],
  "hr-aca-95pct-4980h-exposure": [
    "ft_total",
    "offered",
    "subsidized",
    "a_rate",
    "b_rate"
  ],
  "hr-aca-ale-50-fte-threshold": [
    "monthly_csv"
  ],
  "hr-ada-assistive-tech-sla": [
    "approvals",
    "deliveries"
  ],
  "hr-analytics-cost-per-hire-shrm": [
    "agency_cents",
    "board_cents",
    "travel_cents",
    "staff_cents",
    "hires",
    "dept"
  ],
  "hr-ben-erisa-5500-100-count": [
    "active",
    "cobra",
    "account_balance",
    "prior_year_count"
  ],
  "hr-ben-pcory-fee-covered-lives": [
    "method",
    "counts_csv",
    "rate_cents"
  ],
  "hr-ben-rx-gag-gagclause-attest": [
    "attestation_year",
    "attestation_date",
    "vendor_ids_csv",
    "attested_vendor_ids_csv",
    "carveout_date"
  ],
  "hr-ben-sec125-key-25pct-test": [
    "key_benefits_cents",
    "nonkey_benefits_cents",
    "total_benefits_cents"
  ],
  "hr-biz-ab5-abc-contractor-audit": [
    "free_from_control",
    "outside_usual_course",
    "independent_trade",
    "b2b_exemption_applies"
  ],
  "hr-timecard-or-mfg-10h-55h-cap": [
    "employee_id",
    "consent",
    "excess_voluntary",
    "daily_hours"
  ],
  "hr-wfm-cross-train-skill-matrix": [
    "site",
    "coverage"
  ],
  "hr-wfm-dot-hos-11h-14h-60h-qa": [
    "driver_id",
    "cycle",
    "logs"
  ],
  "hr-wfm-faa-part117-duty-limits": [
    "crew_id",
    "report_min",
    "segments",
    "duty_min",
    "rest_h",
    "sleep_h"
  ],
  "hr-wfm-field-crew-perdiem-zones": [
    "crew_id",
    "job_sites"
  ],
  "hr-wfm-interval-shrinkage-audit": [
    "scheduled_minutes",
    "pto_minutes",
    "sick_minutes",
    "training_minutes",
    "meeting_minutes",
    "coaching_minutes"
  ],
  "hr-wfm-kiosk-badge-tailgate-qa": [
    "punch_type",
    "clock_minute",
    "badge_minute",
    "remote_exempt"
  ],
  "hr-wfm-multi-site-labor-charge": [
    "home_cc",
    "base_rate_cents",
    "ot_premium_bp",
    "burden_bp"
  ],
  "hr-wfm-overtime-cost-attribution": [
    "callout_cents",
    "demand_cents",
    "training_cents",
    "holdover_cents",
    "total_ot_cents"
  ],
  "hr-wfm-seasonal-peak-ramp-plan": [
    "forecast_date",
    "weeks",
    "base_weekly_volume",
    "weekly_growth_bp",
    "uph",
    "shrinkage_bp"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-aca-4980h-98pct-exempt-cert": [
    "dep_offered",
    "dep_total",
    "ft_offered",
    "ft_total"
  ],
  "hr-aca-95pct-4980h-exposure": [
    "a_rate",
    "b_rate",
    "ft_total",
    "offered",
    "subsidized"
  ],
  "hr-aca-ale-50-fte-threshold": [
    "group_csv",
    "monthly_csv"
  ],
  "hr-ada-assistive-tech-sla": [
    "approvals",
    "deliveries"
  ],
  "hr-analytics-cost-per-hire-shrm": [
    "agency_cents",
    "board_cents",
    "dept",
    "hires",
    "staff_cents",
    "travel_cents"
  ],
  "hr-ben-erisa-5500-100-count": [
    "account_balance",
    "active",
    "cobra",
    "prior_year_count"
  ],
  "hr-ben-pcory-fee-covered-lives": [
    "counts_csv",
    "method",
    "rate_cents"
  ],
  "hr-ben-rx-gag-gagclause-attest": [
    "attestation_date",
    "attestation_year",
    "attested_vendor_ids_csv",
    "carveout_date",
    "vendor_ids_csv"
  ],
  "hr-ben-sec125-key-25pct-test": [
    "key_benefits_cents",
    "nonkey_benefits_cents",
    "total_benefits_cents"
  ],
  "hr-biz-ab5-abc-contractor-audit": [
    "b2b_exemption_applies",
    "free_from_control",
    "independent_trade",
    "outside_usual_course"
  ],
  "hr-timecard-or-mfg-10h-55h-cap": [
    "consent",
    "daily_hours",
    "employee_id",
    "excess_voluntary"
  ],
  "hr-wfm-cross-train-skill-matrix": [
    "coverage",
    "site"
  ],
  "hr-wfm-dot-hos-11h-14h-60h-qa": [
    "cycle",
    "driver_id",
    "logs",
    "logs_csv"
  ],
  "hr-wfm-faa-part117-duty-limits": [
    "crew_id",
    "duty_min",
    "report_min",
    "rest_h",
    "segments",
    "sleep_h"
  ],
  "hr-wfm-field-crew-perdiem-zones": [
    "crew_id",
    "job_sites"
  ],
  "hr-wfm-interval-shrinkage-audit": [
    "coaching_minutes",
    "meeting_minutes",
    "pto_minutes",
    "scheduled_minutes",
    "sick_minutes",
    "training_minutes"
  ],
  "hr-wfm-kiosk-badge-tailgate-qa": [
    "badge_minute",
    "clock_minute",
    "punch_type",
    "remote_exempt"
  ],
  "hr-wfm-multi-site-labor-charge": [
    "base_rate_cents",
    "burden_bp",
    "home_cc",
    "ot_premium_bp",
    "rows",
    "rows_csv"
  ],
  "hr-wfm-overtime-cost-attribution": [
    "callout_cents",
    "demand_cents",
    "holdover_cents",
    "total_ot_cents",
    "training_cents"
  ],
  "hr-wfm-seasonal-peak-ramp-plan": [
    "base_weekly_volume",
    "forecast_date",
    "shrinkage_bp",
    "uph",
    "weekly_growth_bp",
    "weeks"
  ]
}.items()}
CSV_MODES = {
  "hr-aca-ale-50-fte-threshold": [
    "monthly_csv",
    "group_csv"
  ],
  "hr-wfm-dot-hos-11h-14h-60h-qa": [
    "logs",
    "logs_csv"
  ],
  "hr-wfm-multi-site-labor-charge": [
    "rows",
    "rows_csv"
  ]
}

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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    TID1 = "hr-aca-4980h-98pct-exempt-cert"

    TID2 = "hr-aca-95pct-4980h-exposure"

    TID3 = "hr-aca-ale-50-fte-threshold"

    TID4 = "hr-ada-assistive-tech-sla"

    TID5 = "hr-analytics-cost-per-hire-shrm"

    def fn_render_offer98(tid, d, u):
        ft_total = u.int_in(d.get("ft_total"), 1, 1000000)
        ft_offered = u.int_in(d.get("ft_offered"), 0, 1000000)
        dep_total = u.int_in(d.get("dep_total"), 0, 1000000)
        dep_offered = u.int_in(d.get("dep_offered"), 0, 1000000)
        if ft_total is None or ft_offered is None or dep_total is None or dep_offered is None:
            return u.inv(tid, "bad_field")
        if ft_offered > ft_total or dep_offered > dep_total:
            return u.inv(tid, "over_total")
        ft_ok = ft_offered * 100 >= 98 * ft_total
        dep_ok = dep_offered * 100 >= 98 * dep_total
        return {
            "task_id": tid,
            "status": "valid",
            "eligible": bool(ft_ok and dep_ok),
            "ft_ok": bool(ft_ok),
            "dep_ok": bool(dep_ok),
            "ft_rate_bp": u.div_he(ft_offered * 10000, ft_total),
            "dep_rate_bp": u.div_he(dep_offered * 10000, dep_total) if dep_total > 0 else 0,
        }

    def fn_render_mec95(tid, d, u):
        ft_total = u.int_in(d.get("ft_total"), 1, 1000000)
        offered = u.int_in(d.get("offered"), 0, 1000000)
        subsidized = u.int_in(d.get("subsidized"), 0, 1000000)
        a_rate = u.int_in(d.get("a_rate"), 0, 10000000)
        b_rate = u.int_in(d.get("b_rate"), 0, 10000000)
        if ft_total is None or offered is None or subsidized is None or a_rate is None or b_rate is None:
            return u.inv(tid, "bad_field")
        if offered > ft_total or subsidized > ft_total:
            return u.inv(tid, "over_total")
        uncovered = ft_total - offered
        compliant = offered * 100 >= 95 * ft_total or uncovered <= 5
        a_cents = 0
        b_cents = 0
        if not compliant:
            if subsidized > 0 and ft_total > 30:
                a_cents = (ft_total - 30) * a_rate
        elif subsidized > 0:
            cap_a = max(0, ft_total - 30) * a_rate
            b_cents = min(subsidized * b_rate, cap_a)
        exposed = (a_cents > 0) or (b_cents > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(compliant),
            "exposed": bool(exposed),
            "a_cents": a_cents,
            "b_cents": b_cents,
        }

    def fn_render_ale50(tid, d, u):
        raw = d.get("monthly_csv")
        if raw is None:
            raw = d.get("group_csv")
        rows = u.parse_csv(raw, ("m", "e", "ft", "pt"), max_rows=50)
        if rows is None:
            return u.inv(tid, "bad_csv")
        month_tot = {}
        for r in rows:
            m = u.csv_int(r[0], 1, 12)
            e = u.str_id(r[1], 40)
            ft = u.csv_int(r[2], 0, 100000)
            pt = u.csv_int(r[3], 0, 10000000)
            if m is None or e is None or ft is None or pt is None:
                return u.inv(tid, "bad_row")
            month_tot[m] = month_tot.get(m, 0) + ft + pt // 120
        if len(month_tot) != 12:
            return u.inv(tid, "bad_months")
        total = sum(month_tot.values())
        avg = u.div_he(total, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "ale": avg >= 50,
            "avg_fte": avg,
            "total_fte": total,
        }

    def fn_render_ada_sla(tid, d, u):
        import datetime
        approvals = d.get("approvals")
        deliveries = d.get("deliveries")
        if type(approvals) is not list or type(deliveries) is not list:
            return u.inv(tid, "bad_field")
        if not approvals or not deliveries or len(approvals) > 10 or len(deliveries) > 10:
            return u.inv(tid, "bad_field")
        appr = {}
        for item in approvals:
            if type(item) is not str:
                return u.inv(tid, "bad_item")
            parts = item.split("|")
            if len(parts) != 2:
                return u.inv(tid, "bad_item")
            t = u.str_id(parts[0], 24)
            dt = u.parse_date(parts[1])
            if t is None or dt is None:
                return u.inv(tid, "bad_item")
            if t in appr:
                return u.inv(tid, "dup_ticket")
            appr[t] = dt
        deliv = {}
        for item in deliveries:
            if type(item) is not str:
                return u.inv(tid, "bad_item")
            parts = item.split("|")
            if len(parts) != 2:
                return u.inv(tid, "bad_item")
            t = u.str_id(parts[0], 24)
            dt = u.parse_date(parts[1])
            if t is None or dt is None:
                return u.inv(tid, "bad_item")
            if t in deliv:
                return u.inv(tid, "dup_ticket")
            deliv[t] = dt
        if set(appr.keys()) != set(deliv.keys()):
            return u.inv(tid, "no_bij")
        breaches = []
        for t in sorted(appr.keys()):
            ad = appr[t]
            dd = deliv[t]
            if dd < ad:
                return u.inv(tid, "bad_order")
            cnt = 0
            x = ad.toordinal() + 1
            end = dd.toordinal()
            while x <= end:
                if datetime.date.fromordinal(x).weekday() < 5:
                    cnt += 1
                x += 1
            if cnt > 10:
                breaches.append(t)
        return {
            "task_id": tid,
            "status": "valid",
            "tickets": len(appr),
            "on_time": len(breaches) == 0,
            "breaches": breaches,
        }

    def fn_render_cph_shrm(tid, d, u):
        agency = u.int_in(d.get("agency_cents"), 0, 1000000000000)
        board = u.int_in(d.get("board_cents"), 0, 1000000000000)
        travel = u.int_in(d.get("travel_cents"), 0, 1000000000000)
        staff = u.int_in(d.get("staff_cents"), 0, 1000000000000)
        hires = u.int_in(d.get("hires"), 1, 100000)
        dept = u.str_id(d.get("dept"), 40)
        if agency is None or board is None or travel is None or staff is None or hires is None or dept is None:
            return u.inv(tid, "bad_field")
        internal = board + travel + staff
        external = agency
        total = internal + external
        return {
            "task_id": tid,
            "status": "valid",
            "dept": dept,
            "internal_cents": internal,
            "external_cents": external,
            "total_cents": total,
            "cph_cents": u.div_he(total, hires),
            "internal_cph_cents": u.div_he(internal, hires),
            "agency_cph_cents": u.div_he(external, hires),
        }

    RENDER_FNS = {
        TID1: fn_render_offer98,
        TID2: fn_render_mec95,
        TID3: fn_render_ale50,
        TID4: fn_render_ada_sla,
        TID5: fn_render_cph_shrm,
    }

    _CSV12_50 = "m,e,ft,pt\n" + "\n".join(f"{m},A,50,0" for m in range(1, 13))

    _CSV12_60 = "m,e,ft,pt\n" + "\n".join(f"{m},A,60,0" for m in range(1, 13))
    return RENDER_FNS


def _init_b1():
    def fn_erisa_r(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("active", "cobra", "account_balance", "prior_year_count")
        miss = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        active = u.int_in(d["active"], 0, 1000000)
        if active is None:
            return u.inv(tid, "bad_active")
        cobra = u.int_in(d["cobra"], 0, 1000000)
        if cobra is None:
            return u.inv(tid, "bad_cobra")
        acct = u.int_in(d["account_balance"], 0, 1000000)
        if acct is None:
            return u.inv(tid, "bad_account_balance")
        prior = u.int_in(d["prior_year_count"], 0, 1000000)
        if prior is None:
            return u.inv(tid, "bad_prior_year_count")
        total = active + cobra + acct
        if 80 <= total <= 120:
            audit = prior >= 100
            trans = True
        else:
            audit = total >= 100
            trans = False
        return {"task_id": tid, "status": "valid", "participant_count": total,
                "audit_required": audit, "transition_rule_applied": trans}

    def fn_pcori_r(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("method", "counts_csv", "rate_cents")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        m = u.str_id(d["method"], 30)
        if m not in ("snapshot", "actual_count", "form_5500"):
            return u.inv(tid, "bad_method")
        raw = d["counts_csv"]
        if not isinstance(raw, str):
            return u.inv(tid, "bad_counts_csv")
        raw = raw.strip()
        if not raw or len(raw) > 200:
            return u.inv(tid, "bad_counts_csv")
        parts = raw.split(",")
        if len(parts) < 1 or len(parts) > 12:
            return u.inv(tid, "bad_counts_csv")
        vals = []
        for part in parts:
            v = u.csv_int(part.strip(), 0, 100000000)
            if v is None:
                return u.inv(tid, "bad_counts_csv")
            vals.append(v)
        if m == "snapshot" and len(vals) != 12:
            return u.inv(tid, "bad_counts_csv")
        if m == "form_5500" and len(vals) != 1:
            return u.inv(tid, "bad_counts_csv")
        rate = u.int_in(d["rate_cents"], 1, 100000)
        if rate is None:
            return u.inv(tid, "bad_rate_cents")
        tot = sum(vals)
        n = len(vals)
        avg = u.div_he(tot, n)
        fee = u.div_he(tot * rate, n)
        return {"task_id": tid, "status": "valid", "average_lives": avg,
                "fee_cents": fee, "rate_cents": rate, "periods": n}

    def fn_caa_r(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("attestation_year", "attestation_date", "vendor_ids_csv", "attested_vendor_ids_csv", "carveout_date")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        year = u.int_in(d["attestation_year"], 2000, 2100)
        if year is None:
            return u.inv(tid, "bad_attestation_year")
        adate = u.parse_date(d["attestation_date"])
        if adate is None:
            return u.inv(tid, "bad_attestation_date")
        cdate = u.parse_date(d["carveout_date"])
        if cdate is None:
            return u.inv(tid, "bad_carveout_date")
        def parse_ids(raw):
            if not isinstance(raw, str):
                return None
            raw = raw.strip()
            if not raw or len(raw) > 500:
                return None
            out = []
            for piece in raw.split(","):
                sid = u.str_id(piece.strip(), 40)
                if sid is None:
                    return None
                out.append(sid)
            if len(out) != len(set(out)):
                return None
            return out
        vids = parse_ids(d["vendor_ids_csv"])
        if vids is None:
            return u.inv(tid, "bad_vendor_ids_csv")
        aids = parse_ids(d["attested_vendor_ids_csv"])
        if aids is None:
            return u.inv(tid, "bad_attested_vendor_ids_csv")
        on_time = adate.year == year
        bij = set(vids) == set(aids)
        carve_ok = cdate <= adate
        ok = on_time and bij and carve_ok
        return {"task_id": tid, "status": "valid", "attestation_on_time": on_time,
                "vendors_bijection": bij, "carveout_ok": carve_ok, "compliant": ok}

    def fn_sec125_r(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("key_benefits_cents", "nonkey_benefits_cents", "total_benefits_cents")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        key = u.int_in(d["key_benefits_cents"], 0, 1000000000000)
        if key is None:
            return u.inv(tid, "bad_key_benefits_cents")
        nonkey = u.int_in(d["nonkey_benefits_cents"], 0, 1000000000000)
        if nonkey is None:
            return u.inv(tid, "bad_nonkey_benefits_cents")
        total = u.int_in(d["total_benefits_cents"], 0, 1000000000000)
        if total is None:
            return u.inv(tid, "bad_total_benefits_cents")
        tie = (key + nonkey) == total
        bps = u.div_he(key * 10000, total) if total > 0 else 0
        conc = (key * 4) <= total
        return {"task_id": tid, "status": "valid", "tieout": tie,
                "concentration_pass": conc, "key_share_bps": bps,
                "sec125_compliant": tie and conc}

    def fn_ab5_r(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("free_from_control", "outside_usual_course", "independent_trade", "b2b_exemption_applies")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        def pb(v):
            if isinstance(v, bool):
                return v
            if isinstance(v, str):
                return u.csv_bool(v)
            return None
        a = pb(d["free_from_control"])
        if a is None:
            return u.inv(tid, "bad_free_from_control")
        b = pb(d["outside_usual_course"])
        if b is None:
            return u.inv(tid, "bad_outside_usual_course")
        c = pb(d["independent_trade"])
        if c is None:
            return u.inv(tid, "bad_independent_trade")
        e = pb(d["b2b_exemption_applies"])
        if e is None:
            return u.inv(tid, "bad_b2b_exemption_applies")
        abc = a and b and c
        b2b = e and a and c
        return {"task_id": tid, "status": "valid", "abc_exempt": abc,
                "b2b_exempt": b2b, "misclassification_risk": not (abc or b2b)}

    RENDER_FNS = {
        "hr-ben-erisa-5500-100-count": fn_erisa_r,
        "hr-ben-pcory-fee-covered-lives": fn_pcori_r,
        "hr-ben-rx-gag-gagclause-attest": fn_caa_r,
        "hr-ben-sec125-key-25pct-test": fn_sec125_r,
        "hr-biz-ab5-abc-contractor-audit": fn_ab5_r,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_or_timecard(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("employee_id", "consent", "excess_voluntary", "daily_hours")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        emp = u.str_id(d.get("employee_id"))
        if emp is None:
            return u.inv(tid, "bad_employee_id")
        consent = d.get("consent")
        if type(consent) is not bool:
            return u.inv(tid, "bad_consent")
        vol = d.get("excess_voluntary")
        if type(vol) is not bool:
            return u.inv(tid, "bad_excess_voluntary")
        hours = d.get("daily_hours")
        if not isinstance(hours, list) or len(hours) != 7:
            return u.inv(tid, "bad_daily_hours")
        total = 0
        daily_ot = 0
        for h in hours:
            v = u.int_in(h, 0, 24)
            if v is None:
                return u.inv(tid, "bad_daily_hours")
            total += v
            if v > 10:
                daily_ot += v - 10
        excess = total - 55 if total > 55 else 0
        cap = 60 if consent else 55
        violation = total > cap or (excess > 0 and not (consent and vol))
        return {"task_id": tid, "status": "valid", "employee_id": emp, "weekly_total": total, "daily_ot_hours": daily_ot, "excess_hours": excess, "weekly_cap": cap, "compliant": not violation}

    def fn_render_skill_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("site", "coverage")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        site = u.str_id(d.get("site"))
        if site is None:
            return u.inv(tid, "bad_site")
        cov = d.get("coverage")
        if not isinstance(cov, list) or len(cov) == 0 or len(cov) > 50:
            return u.inv(tid, "bad_coverage")
        workers = {}
        critical = set()
        for row in cov:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_row")
            st = u.str_id(row.get("station"))
            sh = u.str_id(row.get("shift"))
            if st is None or sh is None:
                return u.inv(tid, "bad_row")
            crit = row.get("critical")
            if type(crit) is not bool:
                return u.inv(tid, "bad_row")
            cert = row.get("certified")
            if not isinstance(cert, list) or len(cert) > 50:
                return u.inv(tid, "bad_row")
            if st not in workers:
                workers[st] = set()
            for w in cert:
                w2 = u.str_id(w)
                if w2 is None:
                    return u.inv(tid, "bad_row")
                workers[st].add(w2)
            if crit:
                critical.add(st)
        alerts = []
        for st in sorted(workers.keys()):
            backups = len(workers[st]) - 1
            if backups < 0:
                backups = 0
            if st in critical and backups <= 1:
                alerts.append(st)
        return {"task_id": tid, "status": "valid", "site": site, "station_count": len(workers), "alert_count": len(alerts), "alerts": alerts}

    def fn_render_hos_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "driver_id" not in d or d["driver_id"] is None:
            missing.append("driver_id")
        if "cycle" not in d or d["cycle"] is None:
            missing.append("cycle")
        has_logs = "logs" in d and d["logs"] is not None
        has_csv = "logs_csv" in d and d["logs_csv"] is not None
        if not has_logs and not has_csv:
            missing.append("logs")
        if missing:
            return u.need(tid, missing)
        did = u.str_id(d.get("driver_id"))
        if did is None:
            return u.inv(tid, "bad_driver_id")
        cycle = d.get("cycle")
        if cycle not in ("60_7", "70_8"):
            return u.inv(tid, "bad_cycle")
        parsed_rows = []
        if has_logs:
            raw_logs = d.get("logs")
            if not isinstance(raw_logs, list) or len(raw_logs) == 0 or len(raw_logs) > 50:
                return u.inv(tid, "bad_logs")
            for row in raw_logs:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_logs")
                day = u.int_in(row.get("day"), 1, 31)
                driving = u.int_in(row.get("driving_h"), 0, 24)
                duty = u.int_in(row.get("duty_h"), 0, 24)
                off = u.int_in(row.get("off_h"), 0, 48)
                brk = row.get("break_taken")
                if day is None or driving is None or duty is None or off is None or type(brk) is not bool:
                    return u.inv(tid, "bad_logs")
                if duty < driving:
                    return u.inv(tid, "bad_logs")
                parsed_rows.append((day, driving, duty, off, brk))
        else:
            raw_csv = d.get("logs_csv")
            if not isinstance(raw_csv, str) or raw_csv == "":
                return u.inv(tid, "bad_csv")
            hdr = ("day", "driving_h", "duty_h", "off_h", "break_taken")
            try:
                parsed = u.parse_csv(raw_csv, hdr, 50)
            except Exception:
                return u.inv(tid, "bad_csv")
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if len(parsed) > 0 and isinstance(parsed[0], (list, tuple)) and tuple(parsed[0]) == hdr:
                parsed = parsed[1:]
            if len(parsed) == 0 or len(parsed) > 50:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_csv")
                day = u.csv_int(row[0], 1, 31)
                driving = u.csv_int(row[1], 0, 24)
                duty = u.csv_int(row[2], 0, 24)
                off = u.csv_int(row[3], 0, 48)
                brk = u.csv_bool(row[4])
                if day is None or driving is None or duty is None or off is None or brk is None:
                    return u.inv(tid, "bad_csv")
                if duty < driving:
                    return u.inv(tid, "bad_csv")
                parsed_rows.append((day, driving, duty, off, brk))
        cap = 60 if cycle == "60_7" else 70
        win = 7 if cycle == "60_7" else 8
        drive_v = False
        duty_v = False
        break_v = False
        cycle_v = False
        window = []
        for day, driving, duty, off, brk in parsed_rows:
            if driving > 11:
                drive_v = True
            if duty > 14:
                duty_v = True
            if driving > 8 and not brk:
                break_v = True
            if off >= 34:
                window = []
            window.append(duty)
            if len(window) > win:
                window = window[-win:]
            if sum(window) > cap:
                cycle_v = True
        return {"task_id": tid, "status": "valid", "driver_id": did, "cycle": cycle, "day_count": len(parsed_rows), "driving_violation": drive_v, "duty_violation": duty_v, "break_violation": break_v, "cycle_violation": cycle_v, "compliant": not (drive_v or duty_v or break_v or cycle_v)}

    def fn_render_faa117(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("crew_id", "report_min", "segments", "duty_min", "rest_h", "sleep_h")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        crew = u.str_id(d.get("crew_id"))
        if crew is None:
            return u.inv(tid, "bad_crew_id")
        report = u.int_in(d.get("report_min"), 0, 1439)
        segments = u.int_in(d.get("segments"), 1, 9)
        duty_min = u.int_in(d.get("duty_min"), 0, 1440)
        rest_h = u.int_in(d.get("rest_h"), 0, 48)
        sleep_h = u.int_in(d.get("sleep_h"), 0, 24)
        if report is None or segments is None or duty_min is None or rest_h is None or sleep_h is None:
            return u.inv(tid, "bad_field")
        table = (
            (0, 239, "0000-0359", (9, 9, 9, 9, 9, 9, 9, 9, 9)),
            (240, 299, "0400-0459", (10, 10, 10, 10, 10, 10, 10, 10, 9)),
            (300, 359, "0500-0559", (12, 12, 12, 12, 12, 11, 11, 10, 9)),
            (360, 419, "0600-0659", (13, 13, 12, 12, 12, 11, 11, 10, 9)),
            (420, 719, "0700-1159", (14, 14, 13, 13, 12, 12, 11, 10, 9)),
            (720, 779, "1200-1259", (13, 13, 13, 13, 12, 11, 11, 10, 9)),
            (780, 1079, "1300-1759", (13, 13, 13, 13, 12, 11, 11, 10, 9)),
            (1080, 1139, "1800-1859", (12, 12, 12, 12, 12, 11, 11, 10, 9)),
            (1140, 1199, "1900-1959", (12, 12, 12, 12, 11, 11, 11, 10, 9)),
            (1200, 1259, "2000-2059", (11, 11, 11, 11, 10, 10, 10, 10, 9)),
            (1260, 1319, "2100-2159", (11, 11, 11, 11, 10, 10, 10, 10, 9)),
            (1320, 1379, "2200-2259", (10, 10, 10, 10, 10, 9, 9, 9, 9)),
            (1380, 1439, "2300-2359", (9, 9, 9, 9, 9, 9, 9, 9, 9)),
        )
        band = ""
        max_h = 0
        for lo, hi, label, vals in table:
            if lo <= report <= hi:
                band = label
                max_h = vals[segments - 1]
                break
        max_fdp_min = max_h * 60
        fdp_ok = duty_min <= max_fdp_min
        rest_ok = rest_h >= 10
        sleep_ok = sleep_h >= 8
        return {"task_id": tid, "status": "valid", "crew_id": crew, "report_band": band, "segments": segments, "max_fdp_min": max_fdp_min, "fdp_ok": fdp_ok, "rest_ok": rest_ok, "sleep_ok": sleep_ok, "compliant": fdp_ok and rest_ok and sleep_ok}

    def fn_render_perdiem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("crew_id", "job_sites")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        crew = u.str_id(d.get("crew_id"))
        if crew is None:
            return u.inv(tid, "bad_crew_id")
        jobs = d.get("job_sites")
        if not isinstance(jobs, list) or len(jobs) == 0 or len(jobs) > 50:
            return u.inv(tid, "bad_job_sites")
        out_sites = []
        total_sub = 0
        total_rig = 0
        total_portal = 0
        for row in jobs:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_row")
            name = u.str_id(row.get("site"))
            if name is None:
                return u.inv(tid, "bad_row")
            miles = u.int_in(row.get("miles"), 0, 2000)
            travel_h = u.int_in(row.get("travel_h"), 0, 24)
            overnight = row.get("overnight")
            if miles is None or travel_h is None or type(overnight) is not bool:
                return u.inv(tid, "bad_row")
            if miles <= 60:
                zone = "local"
                sub = 0
                rig = 0
                portal = 0
            else:
                if miles <= 150:
                    zone = "overnight_1"
                    rate_sub = 5500
                    rate_rig = 150
                    rate_portal = 1500
                else:
                    zone = "overnight_2"
                    rate_sub = 7000
                    rate_rig = 200
                    rate_portal = 2500
                if overnight:
                    sub = rate_sub
                    rig = travel_h * rate_rig
                    portal = rate_portal
                else:
                    sub = 0
                    rig = 0
                    portal = 0
            out_sites.append({"site": name, "zone": zone, "subsistence_cents": sub, "rig_pay_cents": rig, "portal_cents": portal})
            total_sub += sub
            total_rig += rig
            total_portal += portal
        return {"task_id": tid, "status": "valid", "crew_id": crew, "site_count": len(out_sites), "subsistence_cents": total_sub, "rig_pay_cents": total_rig, "portal_cents": total_portal, "sites": out_sites}

    RENDER_FNS = {
        "hr-timecard-or-mfg-10h-55h-cap": fn_render_or_timecard,
        "hr-wfm-cross-train-skill-matrix": fn_render_skill_matrix,
        "hr-wfm-dot-hos-11h-14h-60h-qa": fn_render_hos_audit,
        "hr-wfm-faa-part117-duty-limits": fn_render_faa117,
        "hr-wfm-field-crew-perdiem-zones": fn_render_perdiem,
    }
    return RENDER_FNS


def _init_b3():
    def render_shrinkage(tid, d, u):
        req = ("scheduled_minutes", "pto_minutes", "sick_minutes",
               "training_minutes", "meeting_minutes", "coaching_minutes")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        sched = u.int_in(d.get("scheduled_minutes"), 1, 1000000000)
        if sched is None:
            return u.inv(tid, "bad_scheduled_minutes")
        names = ("pto_minutes", "sick_minutes", "training_minutes",
                 "meeting_minutes", "coaching_minutes")
        labels = ("pto", "sick", "training", "meeting", "coaching")
        vals = []
        for k in names:
            v = u.int_in(d.get(k), 0, 1000000000)
            if v is None:
                return u.inv(tid, "bad_" + k)
            vals.append(v)
        total = sum(vals)
        if total > sched:
            return u.inv(tid, "bucket_sum_mismatch")
        buckets = []
        for i in range(5):
            buckets.append({
                "bucket": labels[i], "minutes": vals[i],
                "share_bp": u.div_he(vals[i] * 10000, sched),
            })
        return {
            "task_id": tid, "status": "valid", "scheduled_minutes": sched,
            "shrinkage_minutes": total, "productive_minutes": sched - total,
            "total_share_bp": u.div_he(total * 10000, sched), "buckets": buckets,
        }

    def render_badge(tid, d, u):
        req = ("punch_type", "clock_minute", "badge_minute", "remote_exempt")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ptype = d.get("punch_type")
        if not isinstance(ptype, str) or ptype not in ("in", "out"):
            return u.inv(tid, "bad_punch_type")
        clk = u.int_in(d.get("clock_minute"), 0, 1000000000)
        if clk is None:
            return u.inv(tid, "bad_clock_minute")
        bdg = u.int_in(d.get("badge_minute"), 0, 1000000000)
        if bdg is None:
            return u.inv(tid, "bad_badge_minute")
        rem = d.get("remote_exempt")
        if not isinstance(rem, bool):
            return u.inv(tid, "bad_remote_exempt")
        delta = clk - bdg
        excluded = bool(rem)
        alert = False if excluded else not (-30 <= delta <= 30)
        return {
            "task_id": tid, "status": "valid", "punch_type": ptype,
            "delta_minutes": delta, "excluded": excluded, "alert": alert,
        }

    def render_labor(tid, d, u):
        req = ("home_cc", "base_rate_cents", "ot_premium_bp", "burden_bp")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        home = u.str_id(d.get("home_cc"), 40)
        if home is None:
            return u.inv(tid, "bad_home_cc")
        base = u.int_in(d.get("base_rate_cents"), 100, 1000000)
        if base is None:
            return u.inv(tid, "bad_base_rate_cents")
        otbp = u.int_in(d.get("ot_premium_bp"), 0, 20000)
        if otbp is None:
            return u.inv(tid, "bad_ot_premium_bp")
        brbp = u.int_in(d.get("burden_bp"), 0, 10000)
        if brbp is None:
            return u.inv(tid, "bad_burden_bp")
        has_rows = "rows" in d and d.get("rows") is not None
        has_csv = "rows_csv" in d and d.get("rows_csv") is not None
        if not has_rows and not has_csv:
            return u.need(tid, ["rows"])
        entries = []
        if has_rows:
            rows = d.get("rows")
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_rows")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                w = u.str_id(r.get("worker"), 40)
                m = u.int_in(r.get("minutes"), 1, 1000000)
                ot = r.get("ot")
                site = u.str_id(r.get("site"), 40)
                if w is None or m is None or not isinstance(ot, bool) or site is None:
                    return u.inv(tid, "bad_row")
                entries.append((site, m, ot))
        else:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("worker", "minutes", "ot", "site"), max_rows=50)
            if parsed is None or len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                w = u.str_id(row[0], 40)
                m = u.csv_int(row[1], 1, 1000000)
                ot = u.csv_bool(row[2])
                site = u.str_id(row[3], 40)
                if w is None or m is None or ot is None or site is None:
                    return u.inv(tid, "bad_row")
                entries.append((site, m, ot))
        agg = {}
        for site, m, ot in entries:
            wage = u.div_he(base * m, 60)
            prem = u.div_he(base * m * otbp, 600000) if ot else 0
            bur = u.div_he((wage + prem) * brbp, 10000)
            tot = wage + prem + bur
            if site not in agg:
                agg[site] = [0, 0, 0, 0, 0]
            a = agg[site]
            a[0] += m
            a[1] += wage
            a[2] += prem
            a[3] += bur
            a[4] += tot
        charges = []
        tm = 0
        tc = 0
        for site in sorted(agg.keys()):
            a = agg[site]
            charges.append({
                "site": site, "minutes": a[0], "wage_cents": a[1],
                "ot_premium_cents": a[2], "burden_cents": a[3],
                "total_cents": a[4],
            })
            tm += a[0]
            tc += a[4]
        return {
            "task_id": tid, "status": "valid", "home_cc": home,
            "charges": charges, "total_minutes": tm, "total_cents": tc,
        }

    def render_ot(tid, d, u):
        req = ("callout_cents", "demand_cents", "training_cents",
               "holdover_cents", "total_ot_cents")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        fields = (("callout_cents", "Callout-Backfill"),
                  ("demand_cents", "Demand-Surge"),
                  ("training_cents", "Training"),
                  ("holdover_cents", "Holdover"))
        vals = {}
        for f, _ in fields:
            v = u.int_in(d.get(f), 0, 1000000000)
            if v is None:
                return u.inv(tid, "bad_" + f)
            vals[f] = v
        total = u.int_in(d.get("total_ot_cents"), 0, 1000000000)
        if total is None:
            return u.inv(tid, "bad_total_ot_cents")
        s = sum(vals.values())
        if s != total:
            return u.inv(tid, "ot_sum_mismatch")
        items = [(lbl, vals[f]) for f, lbl in fields]
        items.sort(key=lambda x: (-x[1], x[0]))
        ledger = []
        run = 0
        for lbl, c in items:
            run += c
            sb = 0 if total == 0 else u.div_he(c * 10000, total)
            cb = 0 if total == 0 else u.div_he(run * 10000, total)
            ledger.append({"cause": lbl, "cents": c,
                           "share_bp": sb, "cumulative_bp": cb})
        return {
            "task_id": tid, "status": "valid", "total_ot_cents": total,
            "driver_count": 4, "ledger": ledger,
        }

    def render_ramp(tid, d, u):
        import datetime as _dt
        req = ("forecast_date", "weeks", "base_weekly_volume",
               "weekly_growth_bp", "uph", "shrinkage_bp")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        d0 = u.parse_date(d.get("forecast_date"))
        if d0 is None:
            return u.inv(tid, "bad_forecast_date")
        weeks = u.int_in(d.get("weeks"), 1, 52)
        if weeks is None:
            return u.inv(tid, "bad_weeks")
        base = u.int_in(d.get("base_weekly_volume"), 1, 1000000000)
        if base is None:
            return u.inv(tid, "bad_base_weekly_volume")
        growth = u.int_in(d.get("weekly_growth_bp"), 0, 5000)
        if growth is None:
            return u.inv(tid, "bad_weekly_growth_bp")
        uph = u.int_in(d.get("uph"), 1, 100000)
        if uph is None:
            return u.inv(tid, "bad_uph")
        shr = u.int_in(d.get("shrinkage_bp"), 0, 9000)
        if shr is None:
            return u.inv(tid, "bad_shrinkage_bp")
        den = uph * 40 * (10000 - shr)
        plan = []
        vol = base
        peak = 0
        hsum = 0
        for i in range(weeks):
            hc = (vol * 10000 + den - 1) // den
            ws = _dt.date.fromordinal(d0.toordinal() + 7 * i)
            os = _dt.date.fromordinal(d0.toordinal() + 7 * i - 21)
            plan.append({
                "week": i + 1, "week_start": ws.isoformat(), "volume": vol,
                "headcount": hc, "onboard_start": os.isoformat(),
            })
            if hc > peak:
                peak = hc
            hsum += hc
            vol = u.div_he(vol * (10000 + growth), 10000)
        return {
            "task_id": tid, "status": "valid", "lead_weeks": 3,
            "plan": plan, "peak_headcount": peak, "total_headcount_weeks": hsum,
        }

    RENDER_FNS = {
        "hr-wfm-interval-shrinkage-audit": render_shrinkage,
        "hr-wfm-kiosk-badge-tailgate-qa": render_badge,
        "hr-wfm-multi-site-labor-charge": render_labor,
        "hr-wfm-overtime-cost-attribution": render_ot,
        "hr-wfm-seasonal-peak-ramp-plan": render_ramp,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict:
        raise ValueError("input must be a JSON object")
    if len(inp) == 1:
        rk = next(iter(inp))
        if rk in KEY_TO_TASK:
            if KEY_TO_TASK[rk] != handler:
                raise ValueError("handler does not match input route key")
            payload = inp[rk]
        else:
            payload = inp
    else:
        payload = inp
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
