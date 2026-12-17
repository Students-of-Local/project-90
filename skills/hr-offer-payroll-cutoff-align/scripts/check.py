#!/usr/bin/env python3
"""Clean-room independent verifier for hr-offer-payroll-cutoff-align."""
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
    def fn_check_payroll(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = ("start_date", "pay_frequency", "holidays")
        missing = sorted([k for k in need_keys if k not in d])
        if missing:
            return u.need(tid, missing)
        sd = u.parse_date(d.get("start_date"))
        freq = d.get("pay_frequency")
        if sd is None or not isinstance(freq, str) or freq not in ("biweekly", "semimonthly"):
            return u.inv(tid, "bad_input")
        hols = d.get("holidays")
        if not isinstance(hols, list) or len(hols) > 100:
            return u.inv(tid, "bad_input")
        parsed_hols = []
        for h in hols:
            if not isinstance(h, str):
                return u.inv(tid, "bad_input")
            one = u.parse_date(h)
            if one is None:
                return u.inv(tid, "bad_input")
            parsed_hols.append(one)
        if sd in parsed_hols:
            return u.inv(tid, "bad_input")
        if freq == "biweekly":
            if sd.weekday() != 0:
                return u.inv(tid, "bad_input")
        elif sd.day not in (1, 15):
            return u.inv(tid, "bad_input")
        if "calendar" in d:
            data = d.get("calendar")
            if not isinstance(data, list) or len(data) == 0 or len(data) > 50:
                return u.inv(tid, "bad_input")
            table = []
            for row in data:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                out_row = []
                for cell in row:
                    if isinstance(cell, bool) or cell is None or not isinstance(cell, (str, int)):
                        return u.inv(tid, "bad_input")
                    out_row.append(str(cell))
                table.append(out_row)
        elif "calendar_csv" in d:
            data = d.get("calendar_csv")
            if not isinstance(data, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(data, ("period_start", "period_end", "pay_date", "hours"), 50)
            if table is None or len(table) == 0:
                return u.inv(tid, "bad_input")
        else:
            return u.need(tid, ["calendar_csv"])
        chosen = None
        for row in table:
            a = u.parse_date(row[0])
            b = u.parse_date(row[1])
            c = u.parse_date(row[2])
            hrs = u.csv_int(row[3], 0, 400)
            if a is None or b is None or c is None or hrs is None or b < a or c < b:
                return u.inv(tid, "bad_input")
            if a <= sd <= b and chosen is None:
                chosen = (a, b, c, hrs)
        if chosen is None:
            return u.inv(tid, "bad_input")
        a, b, c, hrs = chosen
        span = (b - a).days + 1
        worked = (b - sd).days + 1
        result_hours = u.div_he(hrs * worked, span)
        return {"task_id": tid, "status": "valid", "first_paycheck_date": c.isoformat(), "prorated_hours": result_hours, "pay_frequency": freq}

    def fn_check_stipend(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("wfh_cents", "phone_cents", "wellness_cents", "signon_cents", "accountable_cents", "cap_cents", "receipts")
        missing = sorted([k for k in keys if k not in d])
        if missing:
            return u.need(tid, missing)
        picked = []
        for name in keys[:-1]:
            num = u.int_in(d.get(name), 0, 100000000)
            if num is None:
                return u.inv(tid, "bad_input")
            picked.append(num)
        w, p, we, s, a, cap = picked
        receipts = d.get("receipts")
        if not isinstance(receipts, bool):
            return u.inv(tid, "bad_input")
        nontax = a if receipts else 0
        taxable = w + p + we + s + (a - nontax)
        total = w + p + we + s + a
        if total > cap:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "taxable_cents": taxable, "non_taxable_cents": nontax, "total_cents": total, "receipts": receipts}

    def fn_check_interim(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = ("as_of", "interim_start", "daily_cents", "extended", "backfilled")
        missing = sorted([k for k in required if k not in d])
        if missing:
            return u.need(tid, missing)
        a = u.parse_date(d.get("as_of"))
        s = u.parse_date(d.get("interim_start"))
        c = u.int_in(d.get("daily_cents"), 0, 100000000)
        e = d.get("extended")
        b = d.get("backfilled")
        if a is None or s is None or c is None or not isinstance(e, bool) or not isinstance(b, bool) or a < s:
            return u.inv(tid, "bad_input")
        elapsed = (a - s).days
        cap = 180 if e else 90
        is_expired = elapsed > cap and not b
        ending = s + datetime.timedelta(days=cap)
        paid = min(elapsed, cap) * c
        return {"task_id": tid, "status": "valid", "active_days": elapsed, "limit_days": cap, "expired": is_expired, "stipend_end_date": ending.isoformat(), "accrued_cents": paid}

    def fn_check_contractor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "as_of" not in d:
            return u.need(tid, ["as_of"])
        audit = u.parse_date(d.get("as_of"))
        if audit is None:
            return u.inv(tid, "bad_input")
        if "engagements" in d:
            val = d.get("engagements")
            if not isinstance(val, list) or len(val) == 0 or len(val) > 50:
                return u.inv(tid, "bad_input")
            table = []
            for row in val:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "bad_input")
                pair = []
                for cell in row:
                    if isinstance(cell, bool) or cell is None or not isinstance(cell, (str, int)):
                        return u.inv(tid, "bad_input")
                    pair.append(str(cell))
                table.append(pair)
        elif "engagements_csv" in d:
            val = d.get("engagements_csv")
            if not isinstance(val, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(val, ("start_date", "end_date"), 50)
            if table is None or len(table) == 0:
                return u.inv(tid, "bad_input")
        else:
            return u.need(tid, ["engagements_csv"])
        days_total = 0
        for row in table:
            begin = u.parse_date(row[0])
            finish = u.parse_date(row[1])
            if begin is None or finish is None or finish < begin or finish > audit:
                return u.inv(tid, "bad_input")
            days_total += (finish - begin).days + 1
        months_total = u.div_he(days_total, 30)
        level = "24mo_cap" if months_total > 24 else ("18mo_alert" if months_total > 18 else "ok")
        return {"task_id": tid, "status": "valid", "total_days": days_total, "cumulative_months": months_total, "alert": level}

    def fn_check_chain(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "as_of" not in d:
            return u.need(tid, ["as_of"])
        when = u.parse_date(d.get("as_of"))
        if when is None:
            return u.inv(tid, "bad_input")
        if "events" in d:
            data = d.get("events")
            if not isinstance(data, list) or len(data) == 0 or len(data) > 50:
                return u.inv(tid, "bad_input")
            parsed = []
            for row in data:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                if not isinstance(row[0], str) or not isinstance(row[1], str) or not isinstance(row[2], str):
                    return u.inv(tid, "bad_input")
                flag = row[3]
                if isinstance(flag, bool):
                    good = flag
                elif isinstance(flag, str):
                    good = u.csv_bool(flag)
                    if good is None:
                        return u.inv(tid, "bad_input")
                else:
                    return u.inv(tid, "bad_input")
                parsed.append([row[0], row[1], row[2], good])
        elif "events_csv" in d:
            data = d.get("events_csv")
            if not isinstance(data, str):
                return u.inv(tid, "bad_input")
            raw = u.parse_csv(data, ("employee_id", "manager_id", "effective_date", "active"), 50)
            if raw is None or len(raw) == 0:
                return u.inv(tid, "bad_input")
            parsed = []
            for row in raw:
                good = u.csv_bool(row[3])
                if good is None:
                    return u.inv(tid, "bad_input")
                parsed.append([row[0], row[1], row[2], good])
        else:
            return u.need(tid, ["events_csv"])
        current = {}
        for row in parsed:
            emp = u.str_id(row[0], 80)
            if emp is None:
                return u.inv(tid, "bad_input")
            if row[1] == "":
                mgr = None
            else:
                mgr = u.str_id(row[1], 80)
                if mgr is None:
                    return u.inv(tid, "bad_input")
            dt = u.parse_date(row[2])
            if dt is None:
                return u.inv(tid, "bad_input")
            if dt <= when and (emp not in current or dt >= current[emp][0]):
                current[emp] = (dt, mgr, row[3])
        live = {e for e, v in current.items() if v[2]}
        if not live:
            return u.inv(tid, "bad_input")
        root_count = sum(1 for e in live if current[e][1] is None)
        deepest = 0
        for e in live:
            visited = set()
            node = e
            dpt = 0
            while True:
                if node in visited:
                    return u.inv(tid, "bad_input")
                visited.add(node)
                parent = current[node][1]
                if parent is None:
                    break
                if parent not in live:
                    return u.inv(tid, "bad_input")
                node = parent
                dpt += 1
            if dpt > deepest:
                deepest = dpt
        if root_count != 1:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "active_count": len(live), "max_depth": deepest, "single_tree": True}

    CHECK_FNS = {
        "hr-offer-payroll-cutoff-align": fn_check_payroll,
        "hr-offer-stipend-tax-classify": fn_check_stipend,
        "hr-org-acting-interim-expiry": fn_check_interim,
        "hr-org-contractor-coemploy-cap": fn_check_contractor,
        "hr-org-effective-dated-chain": fn_check_chain,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_perf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        blob = d.get("ratings_csv") if d.get("ratings_csv") is not None else d.get("ratings")
        if blob is None:
            return u.need(tid, ["ratings_csv"])
        if type(blob) is not str:
            return u.inv(tid, "bad_input")
        parsed = u.parse_csv(blob, ("manager_id", "department", "cycle", "rating"), max_rows=50)
        if not parsed:
            return u.inv(tid, "bad_input")
        by_key = {}
        for cols in parsed:
            if type(cols) is not list or len(cols) != 4:
                return u.inv(tid, "bad_input")
            mgr = u.str_id(cols[0])
            dept = u.str_id(cols[1])
            cyc = u.csv_int(cols[2], 1900, 2200)
            score = u.csv_int(cols[3], 1, 5)
            if mgr is None or dept is None or cyc is None or score is None:
                return u.inv(tid, "bad_input")
            by_key.setdefault((mgr, dept), {}).setdefault(cyc, []).append(score)
        rows_out = []
        tally = {"positive": 0, "negative": 0, "none": 0}
        for mgr, dept in sorted(by_key):
            per_cyc = by_key[(mgr, dept)]
            cycs = sorted(per_cyc)
            avgs = [u.div_he(sum(per_cyc[c]) * 100, len(per_cyc[c])) for c in cycs]
            diff = avgs[-1] - avgs[0]
            drift = "positive" if diff >= 25 else ("negative" if diff <= -25 else "none")
            tally[drift] += 1
            rows_out.append({
                "manager_id": mgr, "department": dept, "cycles": len(cycs),
                "first_cycle": cycs[0], "last_cycle": cycs[-1],
                "first_mean_x100": avgs[0], "last_mean_x100": avgs[-1],
                "delta_x100": diff, "flag": drift,
            })
        return {"task_id": tid, "status": "valid", "rows": rows_out, "counts": tally}

    def fn_check_pfl_topup(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("state", "annual_salary_cents", "pto_balance_minutes") if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        rules = {
            "CA": (9000, 162600), "NY": (6700, 118700), "WA": (9000, 149500),
            "MA": (8000, 184300), "CO": (9000, 130000), "OR": (10000, 200000),
        }
        st = d["state"]
        sal = u.int_in(d["annual_salary_cents"], 0, 10**11)
        pto_m = u.int_in(d["pto_balance_minutes"], 0, 240000)
        if type(st) is not str or st not in rules or sal is None or pto_m is None:
            return u.inv(tid, "bad_input")
        rate_bp, cap_c = rules[st]
        wk = u.div_he(sal, 52)
        if wk <= 0:
            pfl_c = gap_c = used_m = top_c = comb_c = comb_bp = 0
        else:
            pfl_c = min(wk, cap_c, u.div_he(wk * rate_bp, 10000))
            gap_c = wk - pfl_c
            hr_c = u.div_he(wk, 40)
            if hr_c <= 0 or gap_c <= 0:
                used_m = 0
            else:
                req_m = -(-(gap_c * 60) // hr_c)
                used_m = min(pto_m, req_m)
            top_c = 0 if hr_c <= 0 else min(gap_c, u.div_he(used_m * hr_c, 60))
            comb_c = min(wk, pfl_c + top_c)
            comb_bp = u.div_he(comb_c * 10000, wk)
        return {
            "task_id": tid, "status": "valid", "state": st, "weekly_gross_cents": wk,
            "pfl_weekly_cents": pfl_c, "shortfall_cents": gap_c, "topup_minutes": used_m,
            "topup_cents": top_c, "combined_cents": comb_c, "combined_bp": comb_bp,
        }

    def fn_check_pfl_elig(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("state", "tenure_weeks", "hours_worked", "qualifying_wages_cents") if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        st = d["state"]
        tw = u.int_in(d["tenure_weeks"], 0, 5200)
        hw = u.int_in(d["hours_worked"], 0, 100000)
        wg = u.int_in(d["qualifying_wages_cents"], 0, 10**12)
        gates = {
            "CA": ("base_wages", 600000, "insufficient_wages", lambda: wg),
            "NY": ("tenure_weeks", 26, "insufficient_tenure", lambda: tw),
            "WA": ("hours_worked", 820, "insufficient_hours", lambda: hw),
            "MA": ("base_wages", 630000, "insufficient_wages", lambda: wg),
            "CO": ("base_wages", 250000, "insufficient_wages", lambda: wg),
            "OR": ("base_wages", 100000, "insufficient_wages", lambda: wg),
        }
        if type(st) is not str or st not in gates or tw is None or hw is None or wg is None:
            return u.inv(tid, "bad_input")
        gname, req_v, fail_reason, getter = gates[st]
        passed = getter() >= req_v
        return {
            "task_id": tid, "status": "valid", "state": st, "eligible": passed,
            "reason": "eligible" if passed else fail_reason, "gate": gname, "required": req_v,
        }

    def fn_check_probation(tid, d, u):
        import datetime as _dt
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        blob = d.get("hires_csv") if d.get("hires_csv") is not None else d.get("hires")
        asof_s = d.get("as_of_date")
        lacking = []
        if blob is None:
            lacking.append("hires_csv")
        if asof_s is None:
            lacking.append("as_of_date")
        if lacking:
            return u.need(tid, lacking)
        if type(blob) is not str:
            return u.inv(tid, "bad_input")
        asof_dt = u.parse_date(asof_s)
        if asof_dt is None:
            return u.inv(tid, "bad_input")
        parsed = u.parse_csv(blob, ("employee_id", "manager_id", "start_date"), max_rows=50)
        if not parsed:
            return u.inv(tid, "bad_input")
        by_emp = {}
        tally = {"due": 0, "upcoming": 0}
        for cols in parsed:
            if type(cols) is not list or len(cols) != 3:
                return u.inv(tid, "bad_input")
            emp = u.str_id(cols[0])
            mgr = u.str_id(cols[1])
            st_dt = u.parse_date(cols[2])
            if emp is None or mgr is None or st_dt is None or emp in by_emp:
                return u.inv(tid, "bad_input")
            m30 = st_dt + _dt.timedelta(days=30)
            m60 = st_dt + _dt.timedelta(days=60)
            m90 = st_dt + _dt.timedelta(days=90)
            ben_y, ben_m = (m30.year + 1, 1) if m30.month == 12 else (m30.year, m30.month + 1)
            ben_dt = _dt.date(ben_y, ben_m, 1)
            st30 = "due" if m30 <= asof_dt else "upcoming"
            st60 = "due" if m60 <= asof_dt else "upcoming"
            st90 = "due" if m90 <= asof_dt else "upcoming"
            tally[st30] += 1
            tally[st60] += 1
            tally[st90] += 1
            by_emp[emp] = {
                "employee_id": emp, "manager_id": mgr, "start_date": st_dt.isoformat(),
                "day30": m30.isoformat(), "day60": m60.isoformat(), "day90": m90.isoformat(),
                "benefits_effective": ben_dt.isoformat(),
                "status30": st30, "status60": st60, "status90": st90,
            }
        return {"task_id": tid, "status": "valid", "hires": [by_emp[k] for k in sorted(by_emp)], "counts": tally}

    def fn_check_attend(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("employees", "entries") if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        raw_e, raw_ent = d["employees"], d["entries"]
        if type(raw_e) is not list or type(raw_ent) is not list:
            return u.inv(tid, "bad_input")
        emp_set = set()
        for item in raw_e:
            eid = u.str_id(item)
            if eid is None or eid in emp_set:
                return u.inv(tid, "bad_input")
            emp_set.add(eid)
        if not emp_set:
            return u.inv(tid, "bad_input")
        protected = frozenset(("FMLA", "ADA", "PWFA", "PSL"))
        valid_tags = protected | {"NONE"}
        flagged = []
        for rec in raw_ent:
            if type(rec) is not dict:
                return u.inv(tid, "bad_input")
            eid = u.str_id(rec.get("employee_id"))
            tag = rec.get("tag")
            pts = u.int_in(rec.get("points"), 0, 100)
            if eid is None or eid not in emp_set or type(tag) is not str or tag not in valid_tags or pts is None:
                return u.inv(tid, "bad_input")
            if tag in protected and pts > 0:
                flagged.append({"employee_id": eid, "tag": tag, "points": pts})
        flagged.sort(key=lambda r: (r["employee_id"], r["tag"]))
        return {
            "task_id": tid, "status": "valid", "violation_count": len(flagged),
            "ok": not flagged, "violations": flagged, "roster_size": len(emp_set),
        }

    CHECK_FNS = {
        "hr-perf-rating-inflation-drift": fn_check_perf,
        "hr-pfl-state-pto-topup-100pct": fn_check_pfl_topup,
        "hr-pfml-ca-ny-wa-ma-co-or-elig": fn_check_pfl_elig,
        "hr-probation-90d-checkins": fn_check_probation,
        "hr-pto-attend-point-discipline": fn_check_attend,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_kin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        needed = ("accrued_sick_hours", "allowed_kincare_hours", "attendance_points")
        absent = []
        for name in needed:
            if name not in d or d[name] is None:
                absent.append(name)
        if absent:
            return u.need(tid, absent)
        accrued = u.int_in(d["accrued_sick_hours"], 0, 100000)
        allowed = u.int_in(d["allowed_kincare_hours"], 0, 100000)
        points = u.int_in(d["attendance_points"], 0, 100000)
        if accrued is None or allowed is None or points is None or allowed > accrued:
            return u.inv(tid, "BAD_INPUT")
        half_up = (accrued + 1) // 2
        clean = (points == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(allowed >= half_up and clean),
            "min_kincare_hours": half_up,
            "zero_points": clean,
        }

    def fn_check_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        keys = ("annual_accrual_hours", "accrual_cap_hours", "forfeited_hours")
        if any(k not in d or d[k] is None for k in keys):
            return u.need(tid, [k for k in keys if k not in d or d[k] is None])
        ann = u.int_in(d["annual_accrual_hours"], 1, 100000)
        cap = u.int_in(d["accrual_cap_hours"], 0, 500000)
        lost = u.int_in(d["forfeited_hours"], 0, 100000)
        if ann is None or cap is None or lost is None:
            return u.inv(tid, "BAD_INPUT")
        floor_cap = (3 * ann + 1) // 2
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(2 * cap >= 3 * ann and lost == 0),
            "min_cap_hours": floor_cap,
            "zero_forfeit": bool(lost == 0),
        }

    def fn_check_coverage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        need_keys = ("shift_date", "peak_start", "peak_end", "certified_total", "approved_absent", "coverage_floor")
        gaps = [k for k in need_keys if k not in d or d[k] is None]
        if gaps:
            return u.need(tid, gaps)
        s = u.parse_date(d["shift_date"])
        a = u.parse_date(d["peak_start"])
        b = u.parse_date(d["peak_end"])
        c = u.int_in(d["certified_total"], 0, 100000)
        x = u.int_in(d["approved_absent"], 0, 100000)
        f = u.int_in(d["coverage_floor"], 0, 100000)
        if s is None or a is None or b is None or a > b:
            return u.inv(tid, "BAD_INPUT")
        if c is None or x is None or f is None or x > c:
            return u.inv(tid, "BAD_INPUT")
        left = c - x
        in_range = (a <= s <= b)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": bool(in_range and left >= f),
            "remaining_certified": left,
            "within_peak": in_range,
        }

    def fn_check_cashout(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        keys = ("work_state", "unused_hours", "hourly_rate_cents", "policy_cashout")
        if any(k not in d or d[k] is None for k in keys):
            return u.need(tid, [k for k in keys if k not in d or d[k] is None])
        st = u.str_id(d["work_state"], cap=2)
        hrs = u.int_in(d["unused_hours"], 0, 100000)
        cents = u.int_in(d["hourly_rate_cents"], 0, 10000000)
        pol = d["policy_cashout"]
        if st is None or len(st) != 2 or not st.isascii() or not st.isalpha() or st != st.upper():
            return u.inv(tid, "BAD_INPUT")
        if hrs is None or cents is None or not isinstance(pol, bool):
            return u.inv(tid, "BAD_INPUT")
        forced = st in ("CA", "IL", "CO", "MA", "MT", "NE", "ND", "RI")
        paid = forced or pol
        return {
            "task_id": tid,
            "status": "valid",
            "mandatory_cashout": forced,
            "payout_cents": hrs * cents if paid else 0,
        }

    def fn_check_floating(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        cols = ("employee_id", "hire_date", "annual_grant_hours", "granted_hours", "used_hours", "jurisdiction")
        if "floating_records_csv" in d and d["floating_records_csv"] is not None:
            blob = d["floating_records_csv"]
            if not isinstance(blob, str):
                return u.inv(tid, "BAD_INPUT")
            table = u.parse_csv(blob, cols, max_rows=50)
            if table is None:
                return u.inv(tid, "BAD_INPUT")
            if table and isinstance(table[0], (list, tuple)) and tuple(table[0]) == cols:
                table = table[1:]
        elif "floating_records" in d and d["floating_records"] is not None:
            table = d["floating_records"]
            if not isinstance(table, list):
                return u.inv(tid, "BAD_INPUT")
        else:
            return u.need(tid, ["floating_records_csv"])
        if not isinstance(table, list) or len(table) == 0 or len(table) > 50:
            return u.inv(tid, "BAD_INPUT")
        expired_sum = 0
        valid_grants = True
        for item in table:
            if isinstance(item, dict):
                cells = []
                for col in cols:
                    if col not in item or item[col] is None:
                        return u.inv(tid, "BAD_INPUT")
                    cells.append(item[col])
            elif isinstance(item, (list, tuple)):
                if len(item) != 6:
                    return u.inv(tid, "BAD_INPUT")
                cells = list(item)
            else:
                return u.inv(tid, "BAD_INPUT")
            if not isinstance(cells[0], str) or u.str_id(cells[0], cap=40) is None:
                return u.inv(tid, "BAD_INPUT")
            hired = u.parse_date(cells[1]) if isinstance(cells[1], str) else None
            if hired is None:
                return u.inv(tid, "BAD_INPUT")
            parsed = []
            for raw_cell in cells[2:5]:
                if isinstance(raw_cell, str):
                    n = u.csv_int(raw_cell, 0, 100000)
                elif isinstance(raw_cell, int) and not isinstance(raw_cell, bool):
                    n = u.int_in(raw_cell, 0, 100000)
                else:
                    n = None
                if n is None:
                    return u.inv(tid, "BAD_INPUT")
                parsed.append(n)
            grant_annual, grant_actual, hours_used = parsed
            if grant_annual < 1 or hours_used > grant_actual:
                return u.inv(tid, "BAD_INPUT")
            place = u.str_id(cells[5], cap=2) if isinstance(cells[5], str) else None
            if place is None or place not in ("CA", "TX", "NY"):
                return u.inv(tid, "BAD_INPUT")
            q = (hired.month - 1) // 3 + 1
            prorata = u.div_he(grant_annual * (5 - q), 4)
            if grant_actual != prorata:
                valid_grants = False
            expired_sum += grant_actual - hours_used
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": valid_grants,
            "row_count": len(table),
            "expired_hours": expired_sum,
        }

    CHECK_FNS = {
        "hr-pto-ca-kin-care-half-check": fn_check_kin,
        "hr-pto-ca-reasonable-cap-audit": fn_check_cap,
        "hr-pto-concurrent-team-matrix": fn_check_coverage,
        "hr-pto-final-pay-cashout-states": fn_check_cashout,
        "hr-pto-hybrid-floating-holidays": fn_check_floating,
    }
    return CHECK_FNS


def _init_b3():
    T_CA = "hr-sep-ca-waiting-time-30d"

    T_COBRA = "hr-sep-cobra-subsidy-tax-split"

    T_COMM = "hr-sep-comm-post-term-cutoff"

    T_DRAW = "hr-sep-commission-draw-forgive"

    T_CARD = "hr-sep-corp-card-offset-gate"

    def c_ca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        has_json = "final_pays" in d
        has_csv = "final_pays_csv" in d
        if not has_json and not has_csv:
            return u.need(tid, ["final_pays", "final_pays_csv"])
        parsed_rows = []
        if has_json:
            src = d["final_pays"]
            if not isinstance(src, list):
                return u.inv(tid, "bad_rows")
            if len(src) == 0:
                return u.inv(tid, "empty_rows")
            for obj in src:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_row")
                a = u.parse_date(obj.get("term_date"))
                b = u.parse_date(obj.get("pay_date"))
                h = u.int_in(obj.get("daily_hours"), 1, 24)
                w = u.int_in(obj.get("wage_cents"), 0, 100000000)
                if a is None or b is None or h is None or w is None:
                    return u.inv(tid, "bad_row")
                parsed_rows.append((a, b, h, w))
        else:
            src = d["final_pays_csv"]
            if not isinstance(src, str):
                return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(src, ("term_date", "pay_date", "daily_hours", "wage_cents"), max_rows=50)
            if tbl is None:
                return u.inv(tid, "bad_csv")
            if len(tbl) == 0:
                return u.inv(tid, "empty_rows")
            for line in tbl:
                if not isinstance(line, list) or len(line) != 4:
                    return u.inv(tid, "bad_row")
                a = u.parse_date(line[0])
                b = u.parse_date(line[1])
                h = u.csv_int(line[2], 1, 24)
                w = u.csv_int(line[3], 0, 100000000)
                if a is None or b is None or h is None or w is None:
                    return u.inv(tid, "bad_row")
                parsed_rows.append((a, b, h, w))
        total = 0
        maxd = 0
        for a, b, h, w in parsed_rows:
            dl = (b - a).days
            if dl < 0:
                return u.inv(tid, "pay_before_term")
            cap = dl if dl <= 30 else 30
            total += (h * w) * cap
            maxd = cap if cap > maxd else maxd
        return {"task_id": tid, "status": "valid", "row_count": len(parsed_rows), "penalty_cents": total, "max_delay_days": maxd}

    def c_cobra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "payment_type" not in d or "amount_cents" not in d:
            need = []
            if "payment_type" not in d:
                need.append("payment_type")
            if "amount_cents" not in d:
                need.append("amount_cents")
            return u.need(tid, need)
        kind = d["payment_type"]
        if not isinstance(kind, str) or kind != "direct_to_carrier" and kind != "lump_sum_cash":
            return u.inv(tid, "bad_payment_type")
        cents = u.int_in(d["amount_cents"], 0, 1000000000000)
        if cents is None:
            return u.inv(tid, "bad_amount")
        if kind == "direct_to_carrier":
            return {"task_id": tid, "status": "valid", "classification": "nontaxable_irc_106", "taxable_cents": 0, "nontaxable_cents": cents}
        return {"task_id": tid, "status": "valid", "classification": "taxable_w2_supplemental", "taxable_cents": cents, "nontaxable_cents": 0}

    def c_comm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = []
        if "term_date" not in d:
            need.append("term_date")
        if "commission_rate_bp" not in d:
            need.append("commission_rate_bp")
        if not ("deals" in d or "deals_csv" in d):
            need.append("deals")
            need.append("deals_csv")
        if need:
            return u.need(tid, need)
        term = u.parse_date(d["term_date"])
        if term is None:
            return u.inv(tid, "bad_term_date")
        rate = u.int_in(d["commission_rate_bp"], 0, 10000)
        if rate is None:
            return u.inv(tid, "bad_rate")
        entries = []
        if "deals" in d:
            src = d["deals"]
            if not isinstance(src, list):
                return u.inv(tid, "bad_deals")
            for obj in src:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_deal")
                invd = u.parse_date(obj.get("invoice_date"))
                got = obj.get("collected")
                if not isinstance(got, bool):
                    return u.inv(tid, "bad_deal")
                cents = u.int_in(obj.get("amount_cents"), 0, 1000000000000)
                if invd is None or cents is None:
                    return u.inv(tid, "bad_deal")
                entries.append((invd, got, cents))
        else:
            src = d["deals_csv"]
            if not isinstance(src, str):
                return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(src, ("invoice_date", "collected", "amount_cents"), max_rows=50)
            if tbl is None:
                return u.inv(tid, "bad_csv")
            for line in tbl:
                if not isinstance(line, list) or len(line) != 3:
                    return u.inv(tid, "bad_deal")
                invd = u.parse_date(line[0])
                got = u.csv_bool(line[1])
                cents = u.csv_int(line[2], 0, 1000000000000)
                if invd is None or got is None or cents is None:
                    return u.inv(tid, "bad_deal")
                entries.append((invd, got, cents))
        cls = []
        paid = 0
        ec = 0
        xc = 0
        open_amt = 0
        for invd, got, cents in entries:
            if invd <= term:
                paid += u.div_he(cents * rate, 10000)
                ec += 1
                cls.append("earned_pre_term")
            else:
                xc += 1
                cls.append("post_term_excluded")
                if got is False:
                    open_amt += cents
        return {"task_id": tid, "status": "valid", "classification": cls, "earned_count": ec, "excluded_count": xc, "earned_commission_cents": paid, "uncollected_post_term_cents": open_amt}

    def c_draw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "draw_type" not in d or "draw_balance_cents" not in d or "earned_commission_cents" not in d:
            need = []
            for k in ("draw_type", "draw_balance_cents", "earned_commission_cents"):
                if k not in d:
                    need.append(k)
            return u.need(tid, need)
        kind = d["draw_type"]
        if not isinstance(kind, str) or kind not in ("non_recoverable", "recoverable"):
            return u.inv(tid, "bad_draw_type")
        bal = u.int_in(d["draw_balance_cents"], 0, 1000000000000)
        earn = u.int_in(d["earned_commission_cents"], 0, 1000000000000)
        if bal is None or earn is None:
            return u.inv(tid, "bad_amount")
        if kind == "non_recoverable":
            return {"task_id": tid, "status": "valid", "classification": "forgiven_non_recoverable", "forgiven_cents": bal, "recovery_cents": 0, "net_pay_cents": earn, "residual_deficit_cents": 0}
        rec = earn if earn < bal else bal
        return {"task_id": tid, "status": "valid", "classification": "applied_recoverable", "forgiven_cents": 0, "recovery_cents": rec, "net_pay_cents": earn - rec, "residual_deficit_cents": bal - rec}

    def c_card(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("state", "balance_cents", "final_wages_cents", "minimum_wage_floor_cents")
        if any(k not in d for k in keys):
            need = []
            for k in keys:
                if k not in d:
                    need.append(k)
            return u.need(tid, need)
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
        avail = wages - floor
        if avail < 0:
            avail = 0
        off = min(bal, avail)
        reason = "permitted_above_floor" if off > 0 else "min_wage_floor"
        return {"task_id": tid, "status": "valid", "state": st, "offset_allowed": off > 0, "offset_cents": off, "remaining_balance_cents": bal - off, "reason": reason}

    CHECK_FNS = {T_CA: c_ca, T_COBRA: c_cobra, T_COMM: c_comm, T_DRAW: c_draw, T_CARD: c_card}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
