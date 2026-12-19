#!/usr/bin/env python3
"""Clean-room independent verifier for hr-aca-4980h-98pct-exempt-cert."""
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

    def fn_check_offer98(tid, d, u):
        ft_total = u.int_in(d.get("ft_total"), 1, 1000000)
        ft_offered = u.int_in(d.get("ft_offered"), 0, 1000000)
        dep_total = u.int_in(d.get("dep_total"), 0, 1000000)
        dep_offered = u.int_in(d.get("dep_offered"), 0, 1000000)
        if None in (ft_total, ft_offered, dep_total, dep_offered):
            return u.inv(tid, "bad_field")
        if ft_offered > ft_total or dep_offered > dep_total:
            return u.inv(tid, "over_total")
        ft_pass = ft_offered * 100 >= 98 * ft_total
        dep_pass = dep_offered * 100 >= 98 * dep_total
        ft_bp = u.div_he(ft_offered * 10000, ft_total)
        dep_bp = 0 if dep_total == 0 else u.div_he(dep_offered * 10000, dep_total)
        return {
            "task_id": tid,
            "status": "valid",
            "eligible": bool(ft_pass and dep_pass),
            "ft_ok": bool(ft_pass),
            "dep_ok": bool(dep_pass),
            "ft_rate_bp": ft_bp,
            "dep_rate_bp": dep_bp,
        }

    def fn_check_mec95(tid, d, u):
        ft_total = u.int_in(d.get("ft_total"), 1, 1000000)
        offered = u.int_in(d.get("offered"), 0, 1000000)
        subsidized = u.int_in(d.get("subsidized"), 0, 1000000)
        a_rate = u.int_in(d.get("a_rate"), 0, 10000000)
        b_rate = u.int_in(d.get("b_rate"), 0, 10000000)
        if None in (ft_total, offered, subsidized, a_rate, b_rate):
            return u.inv(tid, "bad_field")
        if offered > ft_total or subsidized > ft_total:
            return u.inv(tid, "over_total")
        gap = ft_total - offered
        ok = offered * 100 >= 95 * ft_total or gap <= 5
        a_limit = max(0, ft_total - 30) * a_rate
        a_cents = a_limit if (not ok and subsidized > 0) else 0
        b_cents = min(subsidized * b_rate, a_limit) if (ok and subsidized > 0) else 0
        has_pen = a_cents > 0 or b_cents > 0
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(ok),
            "exposed": bool(has_pen),
            "a_cents": a_cents,
            "b_cents": b_cents,
        }

    def fn_check_ale50(tid, d, u):
        raw = d.get("monthly_csv")
        if raw is None:
            raw = d.get("group_csv")
        rows = u.parse_csv(raw, ("m", "e", "ft", "pt"), max_rows=50)
        if rows is None:
            return u.inv(tid, "bad_csv")
        monthly = {}
        for row in rows:
            m = u.csv_int(row[0], 1, 12)
            e = u.str_id(row[1], 40)
            ft = u.csv_int(row[2], 0, 100000)
            pt = u.csv_int(row[3], 0, 10000000)
            if m is None or e is None or ft is None or pt is None:
                return u.inv(tid, "bad_row")
            monthly[m] = monthly.get(m, 0) + ft + pt // 120
        if len(monthly) != 12:
            return u.inv(tid, "bad_months")
        total = sum(monthly.values())
        avg = u.div_he(total, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "ale": avg >= 50,
            "avg_fte": avg,
            "total_fte": total,
        }

    def fn_check_ada_sla(tid, d, u):
        import datetime
        approvals = d.get("approvals")
        deliveries = d.get("deliveries")
        if type(approvals) is not list or type(deliveries) is not list:
            return u.inv(tid, "bad_field")
        if not approvals or not deliveries or len(approvals) > 10 or len(deliveries) > 10:
            return u.inv(tid, "bad_field")
        amap = {}
        for item in approvals:
            if type(item) is not str:
                return u.inv(tid, "bad_item")
            p = item.split("|")
            if len(p) != 2:
                return u.inv(tid, "bad_item")
            t = u.str_id(p[0], 24)
            dt = u.parse_date(p[1])
            if t is None or dt is None:
                return u.inv(tid, "bad_item")
            if t in amap:
                return u.inv(tid, "dup_ticket")
            amap[t] = dt
        dmap = {}
        for item in deliveries:
            if type(item) is not str:
                return u.inv(tid, "bad_item")
            p = item.split("|")
            if len(p) != 2:
                return u.inv(tid, "bad_item")
            t = u.str_id(p[0], 24)
            dt = u.parse_date(p[1])
            if t is None or dt is None:
                return u.inv(tid, "bad_item")
            if t in dmap:
                return u.inv(tid, "dup_ticket")
            dmap[t] = dt
        if set(amap) != set(dmap):
            return u.inv(tid, "no_bij")
        late = []
        for t in sorted(amap):
            ad = amap[t]
            dd = dmap[t]
            if dd < ad:
                return u.inv(tid, "bad_order")
            biz = 0
            cur = ad.toordinal()
            stop = dd.toordinal()
            while cur < stop:
                cur += 1
                if datetime.date.fromordinal(cur).weekday() < 5:
                    biz += 1
            if biz > 10:
                late.append(t)
        return {
            "task_id": tid,
            "status": "valid",
            "tickets": len(amap),
            "on_time": len(late) == 0,
            "breaches": late,
        }

    def fn_check_cph_shrm(tid, d, u):
        agency = u.int_in(d.get("agency_cents"), 0, 1000000000000)
        board = u.int_in(d.get("board_cents"), 0, 1000000000000)
        travel = u.int_in(d.get("travel_cents"), 0, 1000000000000)
        staff = u.int_in(d.get("staff_cents"), 0, 1000000000000)
        hires = u.int_in(d.get("hires"), 1, 100000)
        dept = u.str_id(d.get("dept"), 40)
        if None in (agency, board, travel, staff, hires, dept):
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

    CHECK_FNS = {
        TID1: fn_check_offer98,
        TID2: fn_check_mec95,
        TID3: fn_check_ale50,
        TID4: fn_check_ada_sla,
        TID5: fn_check_cph_shrm,
    }

    _CSV12_50 = "m,e,ft,pt\n" + "\n".join(f"{m},A,50,0" for m in range(1, 13))

    _CSV12_60 = "m,e,ft,pt\n" + "\n".join(f"{m},A,60,0" for m in range(1, 13))
    return CHECK_FNS


def _init_b1():
    def fn_erisa_c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = ("active", "cobra", "account_balance", "prior_year_count")
        missing = [k for k in need if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, sorted(missing))
        a = u.int_in(d["active"], 0, 1000000)
        if a is None:
            return u.inv(tid, "bad_active")
        c = u.int_in(d["cobra"], 0, 1000000)
        if c is None:
            return u.inv(tid, "bad_cobra")
        b = u.int_in(d["account_balance"], 0, 1000000)
        if b is None:
            return u.inv(tid, "bad_account_balance")
        p = u.int_in(d["prior_year_count"], 0, 1000000)
        if p is None:
            return u.inv(tid, "bad_prior_year_count")
        cnt = a + c + b
        band = 80 <= cnt <= 120
        flag = (p >= 100) if band else (cnt >= 100)
        return {"task_id": tid, "status": "valid", "participant_count": cnt,
                "audit_required": flag, "transition_rule_applied": band}

    def fn_pcori_c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = ("method", "counts_csv", "rate_cents")
        missing = [k for k in required if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, sorted(missing))
        method = u.str_id(d["method"], 30)
        if method != "snapshot" and method != "actual_count" and method != "form_5500":
            return u.inv(tid, "bad_method")
        s = d["counts_csv"]
        if not isinstance(s, str):
            return u.inv(tid, "bad_counts_csv")
        s = s.strip()
        if len(s) == 0 or len(s) > 200:
            return u.inv(tid, "bad_counts_csv")
        chunks = s.split(",")
        if len(chunks) > 12:
            return u.inv(tid, "bad_counts_csv")
        nums = []
        for chunk in chunks:
            x = u.csv_int(chunk.strip(), 0, 100000000)
            if x is None:
                return u.inv(tid, "bad_counts_csv")
            nums.append(x)
        if method == "snapshot" and len(nums) != 12:
            return u.inv(tid, "bad_counts_csv")
        if method == "form_5500" and len(nums) != 1:
            return u.inv(tid, "bad_counts_csv")
        r = u.int_in(d["rate_cents"], 1, 100000)
        if r is None:
            return u.inv(tid, "bad_rate_cents")
        total = 0
        for x in nums:
            total += x
        count = len(nums)
        return {"task_id": tid, "status": "valid",
                "average_lives": u.div_he(total, count),
                "fee_cents": u.div_he(total * r, count),
                "rate_cents": r, "periods": count}

    def fn_caa_c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("attestation_year", "attestation_date", "vendor_ids_csv", "attested_vendor_ids_csv", "carveout_date")
        absent = [f for f in fields if f not in d or d[f] is None or d[f] == ""]
        if absent:
            return u.need(tid, sorted(absent))
        yr = u.int_in(d["attestation_year"], 2000, 2100)
        if yr is None:
            return u.inv(tid, "bad_attestation_year")
        ad = u.parse_date(d["attestation_date"])
        if ad is None:
            return u.inv(tid, "bad_attestation_date")
        cd = u.parse_date(d["carveout_date"])
        if cd is None:
            return u.inv(tid, "bad_carveout_date")
        def ids_of(raw):
            if not isinstance(raw, str):
                return None
            txt = raw.strip()
            if not txt or len(txt) > 500:
                return None
            ids = []
            for item in txt.split(","):
                x = u.str_id(item.strip(), 40)
                if x is None:
                    return None
                ids.append(x)
            seen = set()
            for x in ids:
                if x in seen:
                    return None
                seen.add(x)
            return ids
        left = ids_of(d["vendor_ids_csv"])
        if left is None:
            return u.inv(tid, "bad_vendor_ids_csv")
        right = ids_of(d["attested_vendor_ids_csv"])
        if right is None:
            return u.inv(tid, "bad_attested_vendor_ids_csv")
        sl = set(left)
        sr = set(right)
        same = len(sl) == len(sr) and len(sl & sr) == len(sl)
        timely = ad.year == yr
        carve = cd <= ad
        return {"task_id": tid, "status": "valid", "attestation_on_time": timely,
                "vendors_bijection": same, "carveout_ok": carve,
                "compliant": timely and same and carve}

    def fn_sec125_c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = ("key_benefits_cents", "nonkey_benefits_cents", "total_benefits_cents")
        missing = [k for k in required if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, sorted(missing))
        k = u.int_in(d["key_benefits_cents"], 0, 1000000000000)
        if k is None:
            return u.inv(tid, "bad_key_benefits_cents")
        nk = u.int_in(d["nonkey_benefits_cents"], 0, 1000000000000)
        if nk is None:
            return u.inv(tid, "bad_nonkey_benefits_cents")
        tot = u.int_in(d["total_benefits_cents"], 0, 1000000000000)
        if tot is None:
            return u.inv(tid, "bad_total_benefits_cents")
        tied = k + nk == tot
        share = u.div_he(k * 10000, tot) if tot > 0 else 0
        under = k <= tot // 4 if tot % 4 == 0 else (k * 4 < tot + 1 and k * 4 <= tot)
        under = (k * 4) <= tot
        return {"task_id": tid, "status": "valid", "tieout": tied,
                "concentration_pass": under, "key_share_bps": share,
                "sec125_compliant": tied and under}

    def fn_ab5_c(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("free_from_control", "outside_usual_course", "independent_trade", "b2b_exemption_applies")
        absent = [f for f in fields if f not in d or d[f] is None or d[f] == ""]
        if absent:
            return u.need(tid, sorted(absent))
        def as_bool(v):
            if isinstance(v, bool):
                return v
            if isinstance(v, str):
                return u.csv_bool(v)
            return None
        va = as_bool(d["free_from_control"])
        if va is None:
            return u.inv(tid, "bad_free_from_control")
        vb = as_bool(d["outside_usual_course"])
        if vb is None:
            return u.inv(tid, "bad_outside_usual_course")
        vc = as_bool(d["independent_trade"])
        if vc is None:
            return u.inv(tid, "bad_independent_trade")
        ve = as_bool(d["b2b_exemption_applies"])
        if ve is None:
            return u.inv(tid, "bad_b2b_exemption_applies")
        abc_ok = va and vb and vc
        b2b_ok = ve and va and vc
        return {"task_id": tid, "status": "valid", "abc_exempt": abc_ok,
                "b2b_exempt": b2b_ok, "misclassification_risk": not (abc_ok or b2b_ok)}

    CHECK_FNS = {
        "hr-ben-erisa-5500-100-count": fn_erisa_c,
        "hr-ben-pcory-fee-covered-lives": fn_pcori_c,
        "hr-ben-rx-gag-gagclause-attest": fn_caa_c,
        "hr-ben-sec125-key-25pct-test": fn_sec125_c,
        "hr-biz-ab5-abc-contractor-audit": fn_ab5_c,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_or_timecard(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("employee_id", "consent", "excess_voluntary", "daily_hours")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        emp = u.str_id(d.get("employee_id"))
        if emp is None:
            return u.inv(tid, "bad_employee_id")
        c = d.get("consent")
        if type(c) is not bool:
            return u.inv(tid, "bad_consent")
        ev = d.get("excess_voluntary")
        if type(ev) is not bool:
            return u.inv(tid, "bad_excess_voluntary")
        arr = d.get("daily_hours")
        if not isinstance(arr, list) or len(arr) != 7:
            return u.inv(tid, "bad_daily_hours")
        tot = 0
        dot = 0
        for x in arr:
            y = u.int_in(x, 0, 24)
            if y is None:
                return u.inv(tid, "bad_daily_hours")
            tot += y
            if y > 10:
                dot += y - 10
        over = tot - 55 if tot > 55 else 0
        cap = 60 if c else 55
        bad = tot > cap or (over > 0 and not (c and ev))
        return {"task_id": tid, "status": "valid", "employee_id": emp, "weekly_total": tot, "daily_ot_hours": dot, "excess_hours": over, "weekly_cap": cap, "compliant": not bad}

    def fn_check_skill_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("site", "coverage")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        site = u.str_id(d.get("site"))
        if site is None:
            return u.inv(tid, "bad_site")
        rows = d.get("coverage")
        if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "bad_coverage")
        by_station = {}
        crit_stations = set()
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_row")
            st = u.str_id(row.get("station"))
            sh = u.str_id(row.get("shift"))
            if st is None or sh is None:
                return u.inv(tid, "bad_row")
            is_crit = row.get("critical")
            if type(is_crit) is not bool:
                return u.inv(tid, "bad_row")
            cert = row.get("certified")
            if not isinstance(cert, list) or len(cert) > 50:
                return u.inv(tid, "bad_row")
            if st not in by_station:
                by_station[st] = set()
            for w in cert:
                w2 = u.str_id(w)
                if w2 is None:
                    return u.inv(tid, "bad_row")
                by_station[st].add(w2)
            if is_crit:
                crit_stations.add(st)
        alerts = []
        for st in sorted(by_station.keys()):
            backups = len(by_station[st]) - 1
            if backups < 0:
                backups = 0
            if st in crit_stations and backups <= 1:
                alerts.append(st)
        return {"task_id": tid, "status": "valid", "site": site, "station_count": len(by_station), "alert_count": len(alerts), "alerts": alerts}

    def fn_check_hos_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if "driver_id" not in d or d["driver_id"] is None:
            miss.append("driver_id")
        if "cycle" not in d or d["cycle"] is None:
            miss.append("cycle")
        has_logs = "logs" in d and d["logs"] is not None
        has_csv = "logs_csv" in d and d["logs_csv"] is not None
        if not has_logs and not has_csv:
            miss.append("logs")
        if miss:
            return u.need(tid, miss)
        did = u.str_id(d.get("driver_id"))
        if did is None:
            return u.inv(tid, "bad_driver_id")
        cyc = d.get("cycle")
        if cyc not in ("60_7", "70_8"):
            return u.inv(tid, "bad_cycle")
        rows = []
        if has_logs:
            raw = d.get("logs")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_logs")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_logs")
                day = u.int_in(item.get("day"), 1, 31)
                drv = u.int_in(item.get("driving_h"), 0, 24)
                dut = u.int_in(item.get("duty_h"), 0, 24)
                off = u.int_in(item.get("off_h"), 0, 48)
                brk = item.get("break_taken")
                if day is None or drv is None or dut is None or off is None or type(brk) is not bool:
                    return u.inv(tid, "bad_logs")
                if dut < drv:
                    return u.inv(tid, "bad_logs")
                rows.append((day, drv, dut, off, brk))
        else:
            raw = d.get("logs_csv")
            if not isinstance(raw, str) or raw == "":
                return u.inv(tid, "bad_csv")
            hdr = ("day", "driving_h", "duty_h", "off_h", "break_taken")
            try:
                table = u.parse_csv(raw, hdr, 50)
            except Exception:
                return u.inv(tid, "bad_csv")
            if table is None:
                return u.inv(tid, "bad_csv")
            if len(table) > 0 and isinstance(table[0], (list, tuple)) and tuple(table[0]) == hdr:
                table = table[1:]
            if len(table) == 0 or len(table) > 50:
                return u.inv(tid, "bad_csv")
            for line in table:
                if not isinstance(line, (list, tuple)) or len(line) != 5:
                    return u.inv(tid, "bad_csv")
                day = u.csv_int(line[0], 1, 31)
                drv = u.csv_int(line[1], 0, 24)
                dut = u.csv_int(line[2], 0, 24)
                off = u.csv_int(line[3], 0, 48)
                brk = u.csv_bool(line[4])
                if day is None or drv is None or dut is None or off is None or brk is None:
                    return u.inv(tid, "bad_csv")
                if dut < drv:
                    return u.inv(tid, "bad_csv")
                rows.append((day, drv, dut, off, brk))
        cap = 60 if cyc == "60_7" else 70
        win = 7 if cyc == "60_7" else 8
        dv = False
        duv = False
        bv = False
        cv = False
        win_vals = []
        for day, drv, dut, off, brk in rows:
            if drv > 11:
                dv = True
            if dut > 14:
                duv = True
            if drv > 8 and not brk:
                bv = True
            if off >= 34:
                win_vals = []
            win_vals.append(dut)
            if len(win_vals) > win:
                win_vals = win_vals[-win:]
            if sum(win_vals) > cap:
                cv = True
        return {"task_id": tid, "status": "valid", "driver_id": did, "cycle": cyc, "day_count": len(rows), "driving_violation": dv, "duty_violation": duv, "break_violation": bv, "cycle_violation": cv, "compliant": not (dv or duv or bv or cv)}

    def fn_check_faa117(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("crew_id", "report_min", "segments", "duty_min", "rest_h", "sleep_h")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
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

    def fn_check_perdiem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("crew_id", "job_sites")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        crew = u.str_id(d.get("crew_id"))
        if crew is None:
            return u.inv(tid, "bad_crew_id")
        jobs = d.get("job_sites")
        if not isinstance(jobs, list) or len(jobs) == 0 or len(jobs) > 50:
            return u.inv(tid, "bad_job_sites")
        sites_out = []
        t_sub = 0
        t_rig = 0
        t_portal = 0
        for item in jobs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_row")
            name = u.str_id(item.get("site"))
            if name is None:
                return u.inv(tid, "bad_row")
            miles = u.int_in(item.get("miles"), 0, 2000)
            travel_h = u.int_in(item.get("travel_h"), 0, 24)
            overnight = item.get("overnight")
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
            sites_out.append({"site": name, "zone": zone, "subsistence_cents": sub, "rig_pay_cents": rig, "portal_cents": portal})
            t_sub += sub
            t_rig += rig
            t_portal += portal
        return {"task_id": tid, "status": "valid", "crew_id": crew, "site_count": len(sites_out), "subsistence_cents": t_sub, "rig_pay_cents": t_rig, "portal_cents": t_portal, "sites": sites_out}

    CHECK_FNS = {
        "hr-timecard-or-mfg-10h-55h-cap": fn_check_or_timecard,
        "hr-wfm-cross-train-skill-matrix": fn_check_skill_matrix,
        "hr-wfm-dot-hos-11h-14h-60h-qa": fn_check_hos_audit,
        "hr-wfm-faa-part117-duty-limits": fn_check_faa117,
        "hr-wfm-field-crew-perdiem-zones": fn_check_perdiem,
    }
    return CHECK_FNS


def _init_b3():
    def check_shrinkage(tid, d, u):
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
        keys = ("pto_minutes", "sick_minutes", "training_minutes",
                "meeting_minutes", "coaching_minutes")
        short = ("pto", "sick", "training", "meeting", "coaching")
        nums = {}
        for k in keys:
            v = u.int_in(d.get(k), 0, 1000000000)
            if v is None:
                return u.inv(tid, "bad_" + k)
            nums[k] = v
        tot = sum(nums.values())
        if tot > sched:
            return u.inv(tid, "bucket_sum_mismatch")
        out_b = []
        for lbl, k in zip(short, keys):
            c = nums[k]
            out_b.append({"bucket": lbl, "minutes": c,
                          "share_bp": u.div_he(c * 10000, sched)})
        return {
            "task_id": tid, "status": "valid", "scheduled_minutes": sched,
            "shrinkage_minutes": tot, "productive_minutes": sched - tot,
            "total_share_bp": u.div_he(tot * 10000, sched), "buckets": out_b,
        }

    def check_badge(tid, d, u):
        req = ("punch_type", "clock_minute", "badge_minute", "remote_exempt")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pt = d.get("punch_type")
        if not isinstance(pt, str) or (pt != "in" and pt != "out"):
            return u.inv(tid, "bad_punch_type")
        c = u.int_in(d.get("clock_minute"), 0, 1000000000)
        if c is None:
            return u.inv(tid, "bad_clock_minute")
        b = u.int_in(d.get("badge_minute"), 0, 1000000000)
        if b is None:
            return u.inv(tid, "bad_badge_minute")
        r = d.get("remote_exempt")
        if not isinstance(r, bool):
            return u.inv(tid, "bad_remote_exempt")
        diff = c - b
        skip = True if r else False
        flag = False if skip else (diff < -30 or diff > 30)
        return {
            "task_id": tid, "status": "valid", "punch_type": pt,
            "delta_minutes": diff, "excluded": skip, "alert": flag,
        }

    def check_labor(tid, d, u):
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
        rv = d.get("rows")
        cv = d.get("rows_csv")
        if rv is None and cv is None:
            return u.need(tid, ["rows"])
        parsed = []
        if rv is not None:
            if not isinstance(rv, list) or len(rv) < 1 or len(rv) > 50:
                return u.inv(tid, "bad_rows")
            for r in rv:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_row")
                w = u.str_id(r.get("worker"), 40)
                m = u.int_in(r.get("minutes"), 1, 1000000)
                ot = r.get("ot")
                st = u.str_id(r.get("site"), 40)
                if w is None or m is None or not isinstance(ot, bool) or st is None:
                    return u.inv(tid, "bad_row")
                parsed.append((st, m, ot))
        else:
            if not isinstance(cv, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(cv, ("worker", "minutes", "ot", "site"), max_rows=50)
            if rows is None or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                w = u.str_id(row[0], 40)
                m = u.csv_int(row[1], 1, 1000000)
                ot = u.csv_bool(row[2])
                st = u.str_id(row[3], 40)
                if w is None or m is None or ot is None or st is None:
                    return u.inv(tid, "bad_row")
                parsed.append((st, m, ot))
        by = {}
        for st, m, ot in parsed:
            wage = u.div_he(base * m, 60)
            prem = 0 if not ot else u.div_he(base * m * otbp, 600000)
            bur = u.div_he((wage + prem) * brbp, 10000)
            if st not in by:
                by[st] = [0, 0, 0, 0, 0]
            by[st][0] += m
            by[st][1] += wage
            by[st][2] += prem
            by[st][3] += bur
            by[st][4] += wage + prem + bur
        out_c = []
        sm = 0
        stot = 0
        for st in sorted(by.keys()):
            a = by[st]
            out_c.append({
                "site": st, "minutes": a[0], "wage_cents": a[1],
                "ot_premium_cents": a[2], "burden_cents": a[3],
                "total_cents": a[4],
            })
            sm += a[0]
            stot += a[4]
        return {
            "task_id": tid, "status": "valid", "home_cc": home,
            "charges": out_c, "total_minutes": sm, "total_cents": stot,
        }

    def check_ot(tid, d, u):
        req = ("callout_cents", "demand_cents", "training_cents",
               "holdover_cents", "total_ot_cents")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pairs = (("callout_cents", "Callout-Backfill"),
                 ("demand_cents", "Demand-Surge"),
                 ("training_cents", "Training"),
                 ("holdover_cents", "Holdover"))
        nums = {}
        for k, _ in pairs:
            v = u.int_in(d.get(k), 0, 1000000000)
            if v is None:
                return u.inv(tid, "bad_" + k)
            nums[k] = v
        total = u.int_in(d.get("total_ot_cents"), 0, 1000000000)
        if total is None:
            return u.inv(tid, "bad_total_ot_cents")
        if sum(nums.values()) != total:
            return u.inv(tid, "ot_sum_mismatch")
        rows = [(lbl, nums[k]) for k, lbl in pairs]
        rows.sort(key=lambda x: (-x[1], x[0]))
        ledger = []
        acc = 0
        for lbl, c in rows:
            acc += c
            sb = 0 if total == 0 else u.div_he(c * 10000, total)
            cb = 0 if total == 0 else u.div_he(acc * 10000, total)
            ledger.append({"cause": lbl, "cents": c,
                           "share_bp": sb, "cumulative_bp": cb})
        return {
            "task_id": tid, "status": "valid", "total_ot_cents": total,
            "driver_count": 4, "ledger": ledger,
        }

    def check_ramp(tid, d, u):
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
        v = base
        hi = 0
        tot = 0
        for i in range(weeks):
            h = (v * 10000 + den - 1) // den
            a = d0.toordinal() + 7 * i
            ws = _dt.date.fromordinal(a)
            os = _dt.date.fromordinal(a - 21)
            plan.append({
                "week": i + 1, "week_start": ws.isoformat(), "volume": v,
                "headcount": h, "onboard_start": os.isoformat(),
            })
            if h > hi:
                hi = h
            tot += h
            v = u.div_he(v * (10000 + growth), 10000)
        return {
            "task_id": tid, "status": "valid", "lead_weeks": 3,
            "plan": plan, "peak_headcount": hi, "total_headcount_weeks": tot,
        }

    CHECK_FNS = {
        "hr-wfm-interval-shrinkage-audit": check_shrinkage,
        "hr-wfm-kiosk-badge-tailgate-qa": check_badge,
        "hr-wfm-multi-site-labor-charge": check_labor,
        "hr-wfm-overtime-cost-attribution": check_ot,
        "hr-wfm-seasonal-peak-ramp-plan": check_ramp,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "1094-C Qualifying Offer / 98% Offer Method eligibility test across ALE": "hr-aca-4980h-98pct-exempt-cert",
  "Monthly ACA FTE offer-of-coverage summary to 95% MEC & §4980H(a)/(b)": "hr-aca-95pct-4980h-exposure",
  "Monthly FT headcount + PT hours CSV across controlled group to 50 FTE": "hr-aca-ale-50-fte-threshold",
  "Approved ADA equipment/software orders + IT procurement to 10-day SLA": "hr-ada-assistive-tech-sla",
  "Recruiting spend ledger (agencies, boards, travel, staff) to SHRM CPH": "hr-analytics-cost-per-hire-shrm",
  "Jan 1 eligible/enrolled health & 401(k) participant count to Form 5500": "hr-ben-erisa-5500-100-count",
  "Self-funded / HRA monthly member snapshots to IRS Form 720 PCORI fee": "hr-ben-pcory-fee-covered-lives",
  "PBM/TPA vendor contracts + annual CAA attestation log to compliance QA": "hr-ben-rx-gag-gagclause-attest",
  "Section 125 cafeteria elections + Key/HCE flags to 25% concentration": "hr-ben-sec125-key-25pct-test",
  "1099 contractor intake questionnaires to CA AB5 ABC-test & DOL 6-factor": "hr-biz-ab5-abc-contractor-audit",
  "Oregon manufacturing plant timecards to 10h/day & 55h/week statutory cap": "hr-timecard-or-mfg-10h-55h-cap",
  "Station-by-worker certification matrix to single-point-of-failure alert": "hr-wfm-cross-train-skill-matrix",
  "Fleet driver ELD duty/driving logs CSV to FMCSA 11h/14h/60-70h HOS audit": "hr-wfm-dot-hos-11h-14h-60h-qa",
  "Flight crew roster + block times to FAA Part 117 FDP & 10h rest check": "hr-wfm-faa-part117-duty-limits",
  "Utility/telecom crew dispatch GPS zones to subsistence & drive-time pay": "hr-wfm-field-crew-perdiem-zones",
  "Call-center agent schedule vs adherence/AUX logs to shrinkage % table": "hr-wfm-interval-shrinkage-audit",
  "Facility access badge-in vs timeclock punch logs to buddy-punch alert": "hr-wfm-kiosk-badge-tailgate-qa",
  "Borrowed-staff cross-store timecards CSV to inter-store cost charge": "hr-wfm-multi-site-labor-charge",
  "Weekly plant OT dollars by shift/cause code to Pareto driver ledger": "hr-wfm-overtime-cost-attribution",
  "Forecasted daily parcel/order volumes + UPH rates to seasonal hire plan": "hr-wfm-seasonal-peak-ramp-plan"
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
    if len(st) <= 30 and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.split("\n")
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
    body = lines[2:] if len(lines) >= 2 else []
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
        return ["FIX: bad JSON."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: bad JSON."]
    if type(out) is not dict:
        return ["FIX: bad JSON."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if wf_bad not in VERIFIERS:
                return [f"FIX: unknown workflow '{wf_bad}'. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return [f"FIX: wrong workflow '{tid}'; match the Subject line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" The memo has EXACTLY {len(raw_pay)} bullet key(s); output ONLY those {len(raw_pay)} key(s) and ZERO extra keys from the title line." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or renamed key in fields (or wrong container type).{cnt_hint} Keep quoted strings as single JSON strings (never arrays/objects)."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: fields omitted required memo key(s).{cnt_hint} Copy EVERY bullet from the memo verbatim into fields."]
        return [f"FIX: extracted fields disagree with the request memo.{cnt_hint} Keep exact key names, quoted strings as strings, unquoted integers as numbers, and arrays verbatim."]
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
