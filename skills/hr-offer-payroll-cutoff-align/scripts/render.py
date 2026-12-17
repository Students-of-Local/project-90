#!/usr/bin/env python3
"""Deterministic renderer for hr-offer-payroll-cutoff-align."""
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
  "hr-offer-payroll-cutoff-align": "hr-offer-payroll-cutoff-align",
  "hr-offer-stipend-tax-classify": "hr-offer-stipend-tax-classify",
  "hr-org-acting-interim-expiry": "hr-org-acting-interim-expiry",
  "hr-org-contractor-coemploy-cap": "hr-org-contractor-coemploy-cap",
  "hr-org-effective-dated-chain": "hr-org-effective-dated-chain",
  "hr-perf-rating-inflation-drift": "hr-perf-rating-inflation-drift",
  "hr-pfl-state-pto-topup-100pct": "hr-pfl-state-pto-topup-100pct",
  "hr-pfml-ca-ny-wa-ma-co-or-elig": "hr-pfml-ca-ny-wa-ma-co-or-elig",
  "hr-probation-90d-checkins": "hr-probation-90d-checkins",
  "hr-pto-attend-point-discipline": "hr-pto-attend-point-discipline",
  "hr-pto-ca-kin-care-half-check": "hr-pto-ca-kin-care-half-check",
  "hr-pto-ca-reasonable-cap-audit": "hr-pto-ca-reasonable-cap-audit",
  "hr-pto-concurrent-team-matrix": "hr-pto-concurrent-team-matrix",
  "hr-pto-final-pay-cashout-states": "hr-pto-final-pay-cashout-states",
  "hr-pto-hybrid-floating-holidays": "hr-pto-hybrid-floating-holidays",
  "hr-sep-ca-waiting-time-30d": "hr-sep-ca-waiting-time-30d",
  "hr-sep-cobra-subsidy-tax-split": "hr-sep-cobra-subsidy-tax-split",
  "hr-sep-comm-post-term-cutoff": "hr-sep-comm-post-term-cutoff",
  "hr-sep-commission-draw-forgive": "hr-sep-commission-draw-forgive",
  "hr-sep-corp-card-offset-gate": "hr-sep-corp-card-offset-gate"
}
REQ_FIELDS = {
  "hr-offer-payroll-cutoff-align": [
    "start_date",
    "pay_frequency",
    "holidays"
  ],
  "hr-offer-stipend-tax-classify": [
    "wfh_cents",
    "phone_cents",
    "wellness_cents",
    "signon_cents",
    "accountable_cents",
    "cap_cents",
    "receipts"
  ],
  "hr-org-acting-interim-expiry": [
    "as_of",
    "interim_start",
    "daily_cents",
    "extended",
    "backfilled"
  ],
  "hr-org-contractor-coemploy-cap": [
    "as_of"
  ],
  "hr-org-effective-dated-chain": [
    "as_of"
  ],
  "hr-perf-rating-inflation-drift": [
    "ratings_csv"
  ],
  "hr-pfl-state-pto-topup-100pct": [
    "state",
    "annual_salary_cents",
    "pto_balance_minutes"
  ],
  "hr-pfml-ca-ny-wa-ma-co-or-elig": [
    "state",
    "tenure_weeks",
    "hours_worked",
    "qualifying_wages_cents"
  ],
  "hr-probation-90d-checkins": [
    "hires_csv",
    "as_of_date"
  ],
  "hr-pto-attend-point-discipline": [
    "employees",
    "entries"
  ],
  "hr-pto-ca-kin-care-half-check": [
    "accrued_sick_hours",
    "allowed_kincare_hours",
    "attendance_points"
  ],
  "hr-pto-ca-reasonable-cap-audit": [
    "annual_accrual_hours",
    "accrual_cap_hours",
    "forfeited_hours"
  ],
  "hr-pto-concurrent-team-matrix": [
    "shift_date",
    "peak_start",
    "peak_end",
    "certified_total",
    "approved_absent",
    "coverage_floor"
  ],
  "hr-pto-final-pay-cashout-states": [
    "work_state",
    "unused_hours",
    "hourly_rate_cents",
    "policy_cashout"
  ],
  "hr-pto-hybrid-floating-holidays": [
    "floating_records_csv"
  ],
  "hr-sep-ca-waiting-time-30d": [
    "final_pays",
    "final_pays_csv"
  ],
  "hr-sep-cobra-subsidy-tax-split": [
    "payment_type",
    "amount_cents"
  ],
  "hr-sep-comm-post-term-cutoff": [
    "term_date",
    "commission_rate_bp",
    "deals",
    "deals_csv"
  ],
  "hr-sep-commission-draw-forgive": [
    "draw_type",
    "draw_balance_cents",
    "earned_commission_cents"
  ],
  "hr-sep-corp-card-offset-gate": [
    "state",
    "balance_cents",
    "final_wages_cents",
    "minimum_wage_floor_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-offer-payroll-cutoff-align": [
    "calendar",
    "calendar_csv",
    "holidays",
    "pay_frequency",
    "start_date"
  ],
  "hr-offer-stipend-tax-classify": [
    "accountable_cents",
    "cap_cents",
    "phone_cents",
    "receipts",
    "signon_cents",
    "wellness_cents",
    "wfh_cents"
  ],
  "hr-org-acting-interim-expiry": [
    "as_of",
    "backfilled",
    "daily_cents",
    "extended",
    "interim_start"
  ],
  "hr-org-contractor-coemploy-cap": [
    "as_of",
    "engagements",
    "engagements_csv"
  ],
  "hr-org-effective-dated-chain": [
    "as_of",
    "events",
    "events_csv"
  ],
  "hr-perf-rating-inflation-drift": [
    "ratings",
    "ratings_csv"
  ],
  "hr-pfl-state-pto-topup-100pct": [
    "annual_salary_cents",
    "pto_balance_minutes",
    "state"
  ],
  "hr-pfml-ca-ny-wa-ma-co-or-elig": [
    "hours_worked",
    "qualifying_wages_cents",
    "state",
    "tenure_weeks"
  ],
  "hr-probation-90d-checkins": [
    "as_of_date",
    "hires",
    "hires_csv"
  ],
  "hr-pto-attend-point-discipline": [
    "employees",
    "entries"
  ],
  "hr-pto-ca-kin-care-half-check": [
    "accrued_sick_hours",
    "allowed_kincare_hours",
    "attendance_points",
    "record_id"
  ],
  "hr-pto-ca-reasonable-cap-audit": [
    "accrual_cap_hours",
    "annual_accrual_hours",
    "forfeited_hours",
    "record_id"
  ],
  "hr-pto-concurrent-team-matrix": [
    "approved_absent",
    "certified_total",
    "coverage_floor",
    "peak_end",
    "peak_start",
    "record_id",
    "shift_date"
  ],
  "hr-pto-final-pay-cashout-states": [
    "hourly_rate_cents",
    "policy_cashout",
    "record_id",
    "unused_hours",
    "work_state"
  ],
  "hr-pto-hybrid-floating-holidays": [
    "floating_records",
    "floating_records_csv",
    "record_id"
  ],
  "hr-sep-ca-waiting-time-30d": [
    "final_pays",
    "final_pays_csv",
    "ref"
  ],
  "hr-sep-cobra-subsidy-tax-split": [
    "amount_cents",
    "payment_type",
    "ref"
  ],
  "hr-sep-comm-post-term-cutoff": [
    "commission_rate_bp",
    "deals",
    "deals_csv",
    "ref",
    "term_date"
  ],
  "hr-sep-commission-draw-forgive": [
    "draw_balance_cents",
    "draw_type",
    "earned_commission_cents",
    "ref"
  ],
  "hr-sep-corp-card-offset-gate": [
    "balance_cents",
    "final_wages_cents",
    "minimum_wage_floor_cents",
    "ref",
    "state"
  ]
}.items()}
CSV_MODES = {
  "hr-offer-payroll-cutoff-align": [
    "calendar",
    "calendar_csv"
  ],
  "hr-org-contractor-coemploy-cap": [
    "engagements",
    "engagements_csv"
  ],
  "hr-org-effective-dated-chain": [
    "events",
    "events_csv"
  ],
  "hr-perf-rating-inflation-drift": [
    "ratings_csv",
    "ratings"
  ],
  "hr-probation-90d-checkins": [
    "hires_csv",
    "hires"
  ],
  "hr-pto-hybrid-floating-holidays": [
    "floating_records",
    "floating_records_csv"
  ],
  "hr-sep-ca-waiting-time-30d": [
    "final_pays",
    "final_pays_csv"
  ],
  "hr-sep-comm-post-term-cutoff": [
    "deals",
    "deals_csv"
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
    def fn_render_payroll(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("start_date", "pay_frequency", "holidays")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        start = u.parse_date(d.get("start_date"))
        pf = d.get("pay_frequency")
        if start is None or not isinstance(pf, str) or pf not in ("biweekly", "semimonthly"):
            return u.inv(tid, "bad_input")
        hol = d.get("holidays")
        if not isinstance(hol, list) or len(hol) > 100:
            return u.inv(tid, "bad_input")
        hset = []
        for x in hol:
            if not isinstance(x, str):
                return u.inv(tid, "bad_input")
            hd = u.parse_date(x)
            if hd is None:
                return u.inv(tid, "bad_input")
            hset.append(hd)
        if start in hset:
            return u.inv(tid, "bad_input")
        if (pf == "biweekly" and start.weekday() != 0) or (pf == "semimonthly" and start.day not in (1, 15)):
            return u.inv(tid, "bad_input")
        if "calendar" in d:
            raw = d.get("calendar")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_input")
            rows = []
            for r in raw:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_input")
                cells = []
                for c in r:
                    if isinstance(c, bool) or c is None or not isinstance(c, (str, int)):
                        return u.inv(tid, "bad_input")
                    cells.append(str(c))
                rows.append(cells)
        elif "calendar_csv" in d:
            raw = d.get("calendar_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("period_start", "period_end", "pay_date", "hours"), 50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
        else:
            return u.need(tid, ["calendar_csv"])
        found = None
        for r in rows:
            ps = u.parse_date(r[0])
            pe = u.parse_date(r[1])
            pd = u.parse_date(r[2])
            h = u.csv_int(r[3], 0, 400)
            if ps is None or pe is None or pd is None or h is None or pe < ps or pd < pe:
                return u.inv(tid, "bad_input")
            if ps <= start <= pe and found is None:
                found = (ps, pe, pd, h)
        if found is None:
            return u.inv(tid, "bad_input")
        ps, pe, pd, h = found
        total_days = (pe - ps).days + 1
        elig = (pe - start).days + 1
        prorated = u.div_he(h * elig, total_days)
        return {"task_id": tid, "status": "valid", "first_paycheck_date": pd.isoformat(), "prorated_hours": prorated, "pay_frequency": pf}

    def fn_render_stipend(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("wfh_cents", "phone_cents", "wellness_cents", "signon_cents", "accountable_cents", "cap_cents", "receipts")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        vals = []
        for k in ("wfh_cents", "phone_cents", "wellness_cents", "signon_cents", "accountable_cents", "cap_cents"):
            v = u.int_in(d.get(k), 0, 100000000)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        wfh, phone, well, signon, acct, cap = vals
        rec = d.get("receipts")
        if not isinstance(rec, bool):
            return u.inv(tid, "bad_input")
        non_tax = acct if rec else 0
        taxable = wfh + phone + well + signon + (0 if rec else acct)
        total = wfh + phone + well + signon + acct
        if total > cap:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "taxable_cents": taxable, "non_taxable_cents": non_tax, "total_cents": total, "receipts": rec}

    def fn_render_interim(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("as_of", "interim_start", "daily_cents", "extended", "backfilled")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        as_of = u.parse_date(d.get("as_of"))
        start = u.parse_date(d.get("interim_start"))
        daily = u.int_in(d.get("daily_cents"), 0, 100000000)
        ext = d.get("extended")
        back = d.get("backfilled")
        if as_of is None or start is None or daily is None or not isinstance(ext, bool) or not isinstance(back, bool) or as_of < start:
            return u.inv(tid, "bad_input")
        days = (as_of - start).days
        limit = 180 if ext else 90
        expired = (days > limit) and (not back)
        end = start + datetime.timedelta(days=limit)
        accrued = (days if days < limit else limit) * daily
        return {"task_id": tid, "status": "valid", "active_days": days, "limit_days": limit, "expired": expired, "stipend_end_date": end.isoformat(), "accrued_cents": accrued}

    def fn_render_contractor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "as_of" not in d:
            return u.need(tid, ["as_of"])
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_input")
        if "engagements" in d:
            raw = d.get("engagements")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_input")
            rows = []
            for r in raw:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "bad_input")
                cells = []
                for c in r:
                    if isinstance(c, bool) or c is None or not isinstance(c, (str, int)):
                        return u.inv(tid, "bad_input")
                    cells.append(str(c))
                rows.append(cells)
        elif "engagements_csv" in d:
            raw = d.get("engagements_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("start_date", "end_date"), 50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_input")
        else:
            return u.need(tid, ["engagements_csv"])
        total = 0
        for r in rows:
            s = u.parse_date(r[0])
            e = u.parse_date(r[1])
            if s is None or e is None or e < s or e > as_of:
                return u.inv(tid, "bad_input")
            total += (e - s).days + 1
        months = u.div_he(total, 30)
        alert = "24mo_cap" if months > 24 else ("18mo_alert" if months > 18 else "ok")
        return {"task_id": tid, "status": "valid", "total_days": total, "cumulative_months": months, "alert": alert}

    def fn_render_chain(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "as_of" not in d:
            return u.need(tid, ["as_of"])
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_input")
        if "events" in d:
            raw = d.get("events")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_input")
            rows = []
            for r in raw:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_input")
                if not isinstance(r[0], str) or not isinstance(r[1], str) or not isinstance(r[2], str):
                    return u.inv(tid, "bad_input")
                if isinstance(r[3], bool):
                    act = r[3]
                elif isinstance(r[3], str):
                    act = u.csv_bool(r[3])
                    if act is None:
                        return u.inv(tid, "bad_input")
                else:
                    return u.inv(tid, "bad_input")
                rows.append([r[0], r[1], r[2], act])
        elif "events_csv" in d:
            raw = d.get("events_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            raw_rows = u.parse_csv(raw, ("employee_id", "manager_id", "effective_date", "active"), 50)
            if raw_rows is None or len(raw_rows) == 0:
                return u.inv(tid, "bad_input")
            rows = []
            for r in raw_rows:
                act = u.csv_bool(r[3])
                if act is None:
                    return u.inv(tid, "bad_input")
                rows.append([r[0], r[1], r[2], act])
        else:
            return u.need(tid, ["events_csv"])
        latest = {}
        for r in rows:
            eid = u.str_id(r[0], 80)
            if eid is None:
                return u.inv(tid, "bad_input")
            mraw = r[1]
            if mraw == "":
                mid = None
            else:
                mid = u.str_id(mraw, 80)
                if mid is None:
                    return u.inv(tid, "bad_input")
            eff = u.parse_date(r[2])
            if eff is None:
                return u.inv(tid, "bad_input")
            if eff <= as_of and (eid not in latest or eff >= latest[eid][0]):
                latest[eid] = (eff, mid, r[3])
        active = {e for e, v in latest.items() if v[2]}
        if len(active) == 0:
            return u.inv(tid, "bad_input")
        roots = sum(1 for e in active if latest[e][1] is None)
        max_depth = 0
        for e in active:
            seen = set()
            cur = e
            depth = 0
            while True:
                if cur in seen:
                    return u.inv(tid, "bad_input")
                seen.add(cur)
                mid = latest[cur][1]
                if mid is None:
                    break
                if mid not in active:
                    return u.inv(tid, "bad_input")
                cur = mid
                depth += 1
            if depth > max_depth:
                max_depth = depth
        if roots != 1:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "active_count": len(active), "max_depth": max_depth, "single_tree": True}

    RENDER_FNS = {
        "hr-offer-payroll-cutoff-align": fn_render_payroll,
        "hr-offer-stipend-tax-classify": fn_render_stipend,
        "hr-org-acting-interim-expiry": fn_render_interim,
        "hr-org-contractor-coemploy-cap": fn_render_contractor,
        "hr-org-effective-dated-chain": fn_render_chain,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_perf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("ratings_csv") is not None:
            raw = d.get("ratings_csv")
        elif d.get("ratings") is not None:
            raw = d.get("ratings")
        else:
            return u.need(tid, ["ratings_csv"])
        if not isinstance(raw, str):
            return u.inv(tid, "bad_input")
        rows = u.parse_csv(raw, ("manager_id", "department", "cycle", "rating"), max_rows=50)
        if rows is None or not isinstance(rows, list) or len(rows) == 0:
            return u.inv(tid, "bad_input")
        groups = {}
        for row in rows:
            if not isinstance(row, list) or len(row) != 4:
                return u.inv(tid, "bad_input")
            mid = u.str_id(row[0])
            dep = u.str_id(row[1])
            cyc = u.csv_int(row[2], 1900, 2200)
            rat = u.csv_int(row[3], 1, 5)
            if mid is None or dep is None or cyc is None or rat is None:
                return u.inv(tid, "bad_input")
            key = (mid, dep)
            if key not in groups:
                groups[key] = {}
            if cyc not in groups[key]:
                groups[key][cyc] = []
            groups[key][cyc].append(rat)
        out = []
        counts = {"positive": 0, "negative": 0, "none": 0}
        for mid, dep in sorted(groups.keys()):
            cm = groups[(mid, dep)]
            cycles = sorted(cm.keys())
            means = []
            for c in cycles:
                vals = cm[c]
                s = 0
                for v in vals:
                    s += v
                means.append(u.div_he(s * 100, len(vals)))
            first_mean = means[0]
            last_mean = means[-1]
            delta = last_mean - first_mean
            if delta >= 25:
                flag = "positive"
            elif delta <= -25:
                flag = "negative"
            else:
                flag = "none"
            counts[flag] += 1
            out.append({"manager_id": mid, "department": dep, "cycles": len(cycles), "first_cycle": cycles[0], "last_cycle": cycles[-1], "first_mean_x100": first_mean, "last_mean_x100": last_mean, "delta_x100": delta, "flag": flag})
        return {"task_id": tid, "status": "valid", "rows": out, "counts": counts}

    def fn_render_pfl_topup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("state", "annual_salary_cents", "pto_balance_minutes"):
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        st = d.get("state")
        if not isinstance(st, str) or st not in ("CA", "NY", "WA", "MA", "CO", "OR"):
            return u.inv(tid, "bad_input")
        sal = u.int_in(d.get("annual_salary_cents"), 0, 100000000000)
        pto = u.int_in(d.get("pto_balance_minutes"), 0, 240000)
        if sal is None or pto is None:
            return u.inv(tid, "bad_input")
        if st == "CA":
            rate = 9000; cap = 162600
        elif st == "NY":
            rate = 6700; cap = 118700
        elif st == "WA":
            rate = 9000; cap = 149500
        elif st == "MA":
            rate = 8000; cap = 184300
        elif st == "CO":
            rate = 9000; cap = 130000
        else:
            rate = 10000; cap = 200000
        weekly = u.div_he(sal, 52)
        if weekly <= 0:
            pfl = 0; shortfall = 0; used = 0; topup = 0; combined = 0; bp = 0
        else:
            pfl = u.div_he(weekly * rate, 10000)
            if pfl > cap:
                pfl = cap
            if pfl > weekly:
                pfl = weekly
            shortfall = weekly - pfl
            hourly = u.div_he(weekly, 40)
            if hourly <= 0 or shortfall <= 0:
                used = 0
            else:
                needed = (shortfall * 60 + hourly - 1) // hourly
                used = pto if needed > pto else needed
            if hourly <= 0:
                topup = 0
            else:
                topup = u.div_he(used * hourly, 60)
                if topup > shortfall:
                    topup = shortfall
            combined = pfl + topup
            if combined > weekly:
                combined = weekly
            bp = u.div_he(combined * 10000, weekly)
        return {"task_id": tid, "status": "valid", "state": st, "weekly_gross_cents": weekly, "pfl_weekly_cents": pfl, "shortfall_cents": shortfall, "topup_minutes": used, "topup_cents": topup, "combined_cents": combined, "combined_bp": bp}

    def fn_render_pfl_elig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("state", "tenure_weeks", "hours_worked", "qualifying_wages_cents"):
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        st = d.get("state")
        if not isinstance(st, str) or st not in ("CA", "NY", "WA", "MA", "CO", "OR"):
            return u.inv(tid, "bad_input")
        tw = u.int_in(d.get("tenure_weeks"), 0, 5200)
        hw = u.int_in(d.get("hours_worked"), 0, 100000)
        wg = u.int_in(d.get("qualifying_wages_cents"), 0, 1000000000000)
        if tw is None or hw is None or wg is None:
            return u.inv(tid, "bad_input")
        if st == "CA":
            gate = "base_wages"; required = 600000; ok = wg >= required
            reason = "eligible" if ok else "insufficient_wages"
        elif st == "NY":
            gate = "tenure_weeks"; required = 26; ok = tw >= required
            reason = "eligible" if ok else "insufficient_tenure"
        elif st == "WA":
            gate = "hours_worked"; required = 820; ok = hw >= required
            reason = "eligible" if ok else "insufficient_hours"
        elif st == "MA":
            gate = "base_wages"; required = 630000; ok = wg >= required
            reason = "eligible" if ok else "insufficient_wages"
        elif st == "CO":
            gate = "base_wages"; required = 250000; ok = wg >= required
            reason = "eligible" if ok else "insufficient_wages"
        else:
            gate = "base_wages"; required = 100000; ok = wg >= required
            reason = "eligible" if ok else "insufficient_wages"
        return {"task_id": tid, "status": "valid", "state": st, "eligible": ok, "reason": reason, "gate": gate, "required": required}

    def fn_render_probation(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if d.get("hires_csv") is not None:
            raw = d.get("hires_csv")
        elif d.get("hires") is not None:
            raw = d.get("hires")
        else:
            raw = None
            missing.append("hires_csv")
        asof_raw = d.get("as_of_date")
        if asof_raw is None:
            missing.append("as_of_date")
        if missing:
            return u.need(tid, missing)
        if not isinstance(raw, str):
            return u.inv(tid, "bad_input")
        asof = u.parse_date(asof_raw)
        if asof is None:
            return u.inv(tid, "bad_input")
        rows = u.parse_csv(raw, ("employee_id", "manager_id", "start_date"), max_rows=50)
        if rows is None or not isinstance(rows, list) or len(rows) == 0:
            return u.inv(tid, "bad_input")
        seen = set()
        out = []
        counts = {"due": 0, "upcoming": 0}
        for row in rows:
            if not isinstance(row, list) or len(row) != 3:
                return u.inv(tid, "bad_input")
            eid = u.str_id(row[0])
            mid = u.str_id(row[1])
            sd = u.parse_date(row[2])
            if eid is None or mid is None or sd is None:
                return u.inv(tid, "bad_input")
            if eid in seen:
                return u.inv(tid, "bad_input")
            seen.add(eid)
            d30 = sd + datetime.timedelta(days=30)
            d60 = sd + datetime.timedelta(days=60)
            d90 = sd + datetime.timedelta(days=90)
            if d30.month == 12:
                by = d30.year + 1
                bm = 1
            else:
                by = d30.year
                bm = d30.month + 1
            ben = datetime.date(by, bm, 1)
            s30 = "due" if d30 <= asof else "upcoming"
            s60 = "due" if d60 <= asof else "upcoming"
            s90 = "due" if d90 <= asof else "upcoming"
            counts[s30] += 1
            counts[s60] += 1
            counts[s90] += 1
            out.append({"employee_id": eid, "manager_id": mid, "start_date": sd.isoformat(), "day30": d30.isoformat(), "day60": d60.isoformat(), "day90": d90.isoformat(), "benefits_effective": ben.isoformat(), "status30": s30, "status60": s60, "status90": s90})
        out.sort(key=lambda x: x["employee_id"])
        return {"task_id": tid, "status": "valid", "hires": out, "counts": counts}

    def fn_render_attend(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "employees" not in d or d.get("employees") is None:
            missing.append("employees")
        if "entries" not in d or d.get("entries") is None:
            missing.append("entries")
        if missing:
            return u.need(tid, missing)
        emps = d.get("employees")
        ents = d.get("entries")
        if not isinstance(emps, list) or not isinstance(ents, list):
            return u.inv(tid, "bad_input")
        roster = set()
        for e in emps:
            sid = u.str_id(e)
            if sid is None or sid in roster:
                return u.inv(tid, "bad_input")
            roster.add(sid)
        if len(roster) == 0:
            return u.inv(tid, "bad_input")
        viol = []
        for ent in ents:
            if not isinstance(ent, dict):
                return u.inv(tid, "bad_input")
            eid = u.str_id(ent.get("employee_id"))
            tag = ent.get("tag")
            pts = u.int_in(ent.get("points"), 0, 100)
            if eid is None or not isinstance(tag, str) or tag not in ("FMLA", "ADA", "PWFA", "PSL", "NONE") or pts is None:
                return u.inv(tid, "bad_input")
            if eid not in roster:
                return u.inv(tid, "bad_input")
            if tag in ("FMLA", "ADA", "PWFA", "PSL") and pts > 0:
                viol.append({"employee_id": eid, "tag": tag, "points": pts})
        viol.sort(key=lambda x: (x["employee_id"], x["tag"]))
        return {"task_id": tid, "status": "valid", "violation_count": len(viol), "ok": len(viol) == 0, "violations": viol, "roster_size": len(roster)}

    RENDER_FNS = {
        "hr-perf-rating-inflation-drift": fn_render_perf,
        "hr-pfl-state-pto-topup-100pct": fn_render_pfl_topup,
        "hr-pfml-ca-ny-wa-ma-co-or-elig": fn_render_pfl_elig,
        "hr-probation-90d-checkins": fn_render_probation,
        "hr-pto-attend-point-discipline": fn_render_attend,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_kin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("accrued_sick_hours", "allowed_kincare_hours", "attendance_points")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        a = u.int_in(d["accrued_sick_hours"], 0, 100000)
        k = u.int_in(d["allowed_kincare_hours"], 0, 100000)
        p = u.int_in(d["attendance_points"], 0, 100000)
        if a is None or k is None or p is None or k > a:
            return u.inv(tid, "BAD_INPUT")
        minimum = (a + 1) // 2
        zero_points = (p == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(k >= minimum and zero_points),
            "min_kincare_hours": minimum,
            "zero_points": zero_points,
        }

    def fn_render_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("annual_accrual_hours", "accrual_cap_hours", "forfeited_hours")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        annual = u.int_in(d["annual_accrual_hours"], 1, 100000)
        cap = u.int_in(d["accrual_cap_hours"], 0, 500000)
        forfeited = u.int_in(d["forfeited_hours"], 0, 100000)
        if annual is None or cap is None or forfeited is None:
            return u.inv(tid, "BAD_INPUT")
        min_cap = (3 * annual + 1) // 2
        cap_ok = (2 * cap >= 3 * annual)
        no_forfeit = (forfeited == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(cap_ok and no_forfeit),
            "min_cap_hours": min_cap,
            "zero_forfeit": no_forfeit,
        }

    def fn_render_coverage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("shift_date", "peak_start", "peak_end", "certified_total", "approved_absent", "coverage_floor")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        shift = u.parse_date(d["shift_date"])
        start = u.parse_date(d["peak_start"])
        end = u.parse_date(d["peak_end"])
        total = u.int_in(d["certified_total"], 0, 100000)
        absent = u.int_in(d["approved_absent"], 0, 100000)
        floor = u.int_in(d["coverage_floor"], 0, 100000)
        if shift is None or start is None or end is None or start > end:
            return u.inv(tid, "BAD_INPUT")
        if total is None or absent is None or floor is None or absent > total:
            return u.inv(tid, "BAD_INPUT")
        remaining = total - absent
        within = (start <= shift <= end)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(within and remaining >= floor),
            "remaining_certified": remaining,
            "within_peak": within,
        }

    def fn_render_cashout(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        req = ("work_state", "unused_hours", "hourly_rate_cents", "policy_cashout")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        state = u.str_id(d["work_state"], cap=2)
        hours = u.int_in(d["unused_hours"], 0, 100000)
        rate = u.int_in(d["hourly_rate_cents"], 0, 10000000)
        policy = d["policy_cashout"]
        if state is None or len(state) != 2 or not state.isascii() or not state.isalpha() or state != state.upper():
            return u.inv(tid, "BAD_INPUT")
        if hours is None or rate is None or not isinstance(policy, bool):
            return u.inv(tid, "BAD_INPUT")
        mandatory = state in ("CA", "IL", "CO", "MA", "MT", "NE", "ND", "RI")
        pay = mandatory or policy
        payout = hours * rate if pay else 0
        return {
            "task_id": tid,
            "status": "valid",
            "mandatory_cashout": mandatory,
            "payout_cents": payout,
        }

    def fn_render_floating(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        header = ("employee_id", "hire_date", "annual_grant_hours", "granted_hours", "used_hours", "jurisdiction")
        if "floating_records_csv" in d and d["floating_records_csv"] is not None:
            raw = d["floating_records_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_INPUT")
            rows = u.parse_csv(raw, header, max_rows=50)
            if rows is None:
                return u.inv(tid, "BAD_INPUT")
        elif "floating_records" in d and d["floating_records"] is not None:
            rows = d["floating_records"]
            if not isinstance(rows, list):
                return u.inv(tid, "BAD_INPUT")
        else:
            return u.need(tid, ["floating_records_csv"])
        if not isinstance(rows, list) or not rows or len(rows) > 50:
            return u.inv(tid, "BAD_INPUT")
        total_expired = 0
        all_ok = True
        for row in rows:
            if isinstance(row, dict):
                vals = []
                for key in header:
                    if key not in row or row[key] is None:
                        return u.inv(tid, "BAD_INPUT")
                    vals.append(row[key])
            elif isinstance(row, (list, tuple)):
                if len(row) != 6:
                    return u.inv(tid, "BAD_INPUT")
                vals = list(row)
            else:
                return u.inv(tid, "BAD_INPUT")
            if not isinstance(vals[0], str) or u.str_id(vals[0], cap=40) is None:
                return u.inv(tid, "BAD_INPUT")
            hire = u.parse_date(vals[1]) if isinstance(vals[1], str) else None
            if hire is None:
                return u.inv(tid, "BAD_INPUT")
            nums = []
            for cell in vals[2:5]:
                if isinstance(cell, str):
                    val = u.csv_int(cell, 0, 100000)
                elif isinstance(cell, int) and not isinstance(cell, bool):
                    val = u.int_in(cell, 0, 100000)
                else:
                    val = None
                if val is None:
                    return u.inv(tid, "BAD_INPUT")
                nums.append(val)
            annual, granted, used = nums
            if annual < 1 or used > granted:
                return u.inv(tid, "BAD_INPUT")
            jur = u.str_id(vals[5], cap=2) if isinstance(vals[5], str) else None
            if jur is None or jur not in ("CA", "TX", "NY"):
                return u.inv(tid, "BAD_INPUT")
            quarter = (hire.month - 1) // 3 + 1
            expected = u.div_he(annual * (5 - quarter), 4)
            if granted != expected:
                all_ok = False
            total_expired += granted - used
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": all_ok,
            "row_count": len(rows),
            "expired_hours": total_expired,
        }

    RENDER_FNS = {
        "hr-pto-ca-kin-care-half-check": fn_render_kin,
        "hr-pto-ca-reasonable-cap-audit": fn_render_cap,
        "hr-pto-concurrent-team-matrix": fn_render_coverage,
        "hr-pto-final-pay-cashout-states": fn_render_cashout,
        "hr-pto-hybrid-floating-holidays": fn_render_floating,
    }
    return RENDER_FNS


def _init_b3():
    T_CA = "hr-sep-ca-waiting-time-30d"

    T_COBRA = "hr-sep-cobra-subsidy-tax-split"

    T_COMM = "hr-sep-comm-post-term-cutoff"

    T_DRAW = "hr-sep-commission-draw-forgive"

    T_CARD = "hr-sep-corp-card-offset-gate"

    def r_ca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "final_pays" not in d and "final_pays_csv" not in d:
            return u.need(tid, ["final_pays", "final_pays_csv"])
        rows = []
        if "final_pays" in d:
            arr = d["final_pays"]
            if not isinstance(arr, list):
                return u.inv(tid, "bad_rows")
            if not arr:
                return u.inv(tid, "empty_rows")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                term = u.parse_date(it.get("term_date"))
                pay = u.parse_date(it.get("pay_date"))
                hrs = u.int_in(it.get("daily_hours"), 1, 24)
                wage = u.int_in(it.get("wage_cents"), 0, 100000000)
                if term is None or pay is None or hrs is None or wage is None:
                    return u.inv(tid, "bad_row")
                rows.append((term, pay, hrs, wage))
        else:
            raw = d["final_pays_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("term_date", "pay_date", "daily_hours", "wage_cents"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if not parsed:
                return u.inv(tid, "empty_rows")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                term = u.parse_date(row[0])
                pay = u.parse_date(row[1])
                hrs = u.csv_int(row[2], 1, 24)
                wage = u.csv_int(row[3], 0, 100000000)
                if term is None or pay is None or hrs is None or wage is None:
                    return u.inv(tid, "bad_row")
                rows.append((term, pay, hrs, wage))
        total = 0
        maxd = 0
        for term, pay, hrs, wage in rows:
            delta = (pay - term).days
            if delta < 0:
                return u.inv(tid, "pay_before_term")
            days = 30 if delta > 30 else delta
            total += hrs * wage * days
            if days > maxd:
                maxd = days
        return {"task_id": tid, "status": "valid", "row_count": len(rows), "penalty_cents": total, "max_delay_days": maxd}

    def r_cobra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("payment_type", "amount_cents") if k not in d]
        if miss:
            return u.need(tid, miss)
        pt = d["payment_type"]
        if not isinstance(pt, str) or pt not in ("direct_to_carrier", "lump_sum_cash"):
            return u.inv(tid, "bad_payment_type")
        amt = u.int_in(d["amount_cents"], 0, 1000000000000)
        if amt is None:
            return u.inv(tid, "bad_amount")
        if pt == "direct_to_carrier":
            return {"task_id": tid, "status": "valid", "classification": "nontaxable_irc_106", "taxable_cents": 0, "nontaxable_cents": amt}
        return {"task_id": tid, "status": "valid", "classification": "taxable_w2_supplemental", "taxable_cents": amt, "nontaxable_cents": 0}

    def r_comm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if "term_date" not in d:
            miss.append("term_date")
        if "commission_rate_bp" not in d:
            miss.append("commission_rate_bp")
        if "deals" not in d and "deals_csv" not in d:
            miss.extend(["deals", "deals_csv"])
        if miss:
            return u.need(tid, miss)
        term = u.parse_date(d["term_date"])
        if term is None:
            return u.inv(tid, "bad_term_date")
        rate = u.int_in(d["commission_rate_bp"], 0, 10000)
        if rate is None:
            return u.inv(tid, "bad_rate")
        deals = []
        if "deals" in d:
            arr = d["deals"]
            if not isinstance(arr, list):
                return u.inv(tid, "bad_deals")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_deal")
                dt = u.parse_date(it.get("invoice_date"))
                coll = it.get("collected")
                if not isinstance(coll, bool):
                    return u.inv(tid, "bad_deal")
                amt = u.int_in(it.get("amount_cents"), 0, 1000000000000)
                if dt is None or amt is None:
                    return u.inv(tid, "bad_deal")
                deals.append((dt, coll, amt))
        else:
            raw = d["deals_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("invoice_date", "collected", "amount_cents"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "bad_deal")
                dt = u.parse_date(row[0])
                coll = u.csv_bool(row[1])
                amt = u.csv_int(row[2], 0, 1000000000000)
                if dt is None or coll is None or amt is None:
                    return u.inv(tid, "bad_deal")
                deals.append((dt, coll, amt))
        classes = []
        earned = 0
        ec = 0
        xc = 0
        uncol = 0
        for dt, coll, amt in deals:
            if dt <= term:
                earned += u.div_he(amt * rate, 10000)
                ec += 1
                classes.append("earned_pre_term")
            else:
                xc += 1
                classes.append("post_term_excluded")
                if not coll:
                    uncol += amt
        return {"task_id": tid, "status": "valid", "classification": classes, "earned_count": ec, "excluded_count": xc, "earned_commission_cents": earned, "uncollected_post_term_cents": uncol}

    def r_draw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("draw_type", "draw_balance_cents", "earned_commission_cents") if k not in d]
        if miss:
            return u.need(tid, miss)
        dt = d["draw_type"]
        if not isinstance(dt, str) or dt not in ("non_recoverable", "recoverable"):
            return u.inv(tid, "bad_draw_type")
        bal = u.int_in(d["draw_balance_cents"], 0, 1000000000000)
        earn = u.int_in(d["earned_commission_cents"], 0, 1000000000000)
        if bal is None or earn is None:
            return u.inv(tid, "bad_amount")
        if dt == "non_recoverable":
            return {"task_id": tid, "status": "valid", "classification": "forgiven_non_recoverable", "forgiven_cents": bal, "recovery_cents": 0, "net_pay_cents": earn, "residual_deficit_cents": 0}
        rec = bal if bal < earn else earn
        return {"task_id": tid, "status": "valid", "classification": "applied_recoverable", "forgiven_cents": 0, "recovery_cents": rec, "net_pay_cents": earn - rec, "residual_deficit_cents": bal - rec}

    def r_card(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("state", "balance_cents", "final_wages_cents", "minimum_wage_floor_cents") if k not in d]
        if miss:
            return u.need(tid, miss)
        st = d["state"]
        if not isinstance(st, str) or st not in ("CA", "NY", "MA", "IL", "TX", "FL", "WA"):
            return u.inv(tid, "bad_state")
        bal = u.int_in(d["balance_cents"], 0, 1000000000000)
        wages = u.int_in(d["final_wages_cents"], 0, 1000000000000)
        floor = u.int_in(d["minimum_wage_floor_cents"], 0, 1000000000000)
        if bal is None or wages is None or floor is None:
            return u.inv(tid, "bad_amount")
        if st in ("CA", "NY", "MA", "IL"):
            return {"task_id": tid, "status": "valid", "state": st, "offset_allowed": False, "offset_cents": 0, "remaining_balance_cents": bal, "reason": "prohibiting_state"}
        room = wages - floor
        if room < 0:
            room = 0
        off = bal if bal < room else room
        reason = "permitted_above_floor" if off > 0 else "min_wage_floor"
        return {"task_id": tid, "status": "valid", "state": st, "offset_allowed": off > 0, "offset_cents": off, "remaining_balance_cents": bal - off, "reason": reason}

    RENDER_FNS = {T_CA: r_ca, T_COBRA: r_cobra, T_COMM: r_comm, T_DRAW: r_draw, T_CARD: r_card}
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
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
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
