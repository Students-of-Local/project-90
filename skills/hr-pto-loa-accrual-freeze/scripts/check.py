#!/usr/bin/env python3
"""Clean-room independent verifier for hr-pto-loa-accrual-freeze."""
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
  "hr-pto-loa-accrual-freeze": "hr-pto-loa-accrual-freeze",
  "hr-pto-negative-balance-claw": "hr-pto-negative-balance-claw",
  "hr-pto-sabbatical-vest-schedule": "hr-pto-sabbatical-vest-schedule",
  "hr-pto-wa-paid-sick-reinstatement": "hr-pto-wa-paid-sick-reinstatement",
  "hr-pump-act-break-space-audit": "hr-pump-act-break-space-audit",
  "hr-resume-dd214-mos-extract": "hr-resume-dd214-mos-extract",
  "hr-resume-duplicate-profile-merge": "hr-resume-duplicate-profile-merge",
  "hr-resume-education-gpa-norm": "hr-resume-education-gpa-norm",
  "hr-resume-exec-board-roles": "hr-resume-exec-board-roles",
  "hr-resume-faa-pilot-hours": "hr-resume-faa-pilot-hours",
  "hr-screen-cdl-endorse-gate": "hr-screen-cdl-endorse-gate",
  "hr-screen-clearance-currency": "hr-screen-clearance-currency",
  "hr-screen-disposition-code-qa": "hr-screen-disposition-code-qa",
  "hr-screen-finra-license-window": "hr-screen-finra-license-window",
  "hr-screen-flsa-minor-age-gate": "hr-screen-flsa-minor-age-gate",
  "hr-screen-noncompete-notice-flag": "hr-screen-noncompete-notice-flag",
  "hr-screen-nurse-compact-gate": "hr-screen-nurse-compact-gate",
  "hr-screen-onsite-commute-filter": "hr-screen-onsite-commute-filter",
  "hr-screen-osha-hazwoper-gate": "hr-screen-osha-hazwoper-gate",
  "hr-screen-reapply-cooldown-gate": "hr-screen-reapply-cooldown-gate"
}
REQ_FIELDS = {
  "hr-pto-loa-accrual-freeze": [
    "employee_id",
    "leave_type",
    "leave_start",
    "leave_end",
    "pto_run_date",
    "grace_days"
  ],
  "hr-pto-negative-balance-claw": [
    "employee_id",
    "state",
    "negative_hours",
    "hourly_rate_cents",
    "final_pay_cents",
    "hours_worked",
    "min_wage_cents",
    "auth_signed"
  ],
  "hr-pto-sabbatical-vest-schedule": [
    "employee_id",
    "hire_date",
    "as_of_date",
    "breaks"
  ],
  "hr-pto-wa-paid-sick-reinstatement": [
    "employee_id",
    "state",
    "separation_date",
    "rehire_date",
    "unused_hours"
  ],
  "hr-pump-act-break-space-audit": [
    "employee_id",
    "exempt",
    "break_minutes",
    "interrupted",
    "deducted",
    "overlaps_paid_rest",
    "partially_working",
    "room_private"
  ],
  "hr-resume-dd214-mos-extract": [
    "branch",
    "pay_grade",
    "mos_codes",
    "active_start",
    "active_end",
    "discharge",
    "clearance"
  ],
  "hr-resume-duplicate-profile-merge": [
    "rows"
  ],
  "hr-resume-education-gpa-norm": [
    "institution",
    "degree",
    "major",
    "grad_date",
    "gpa_raw",
    "gpa_scale"
  ],
  "hr-resume-exec-board-roles": [
    "bio",
    "roles"
  ],
  "hr-resume-faa-pilot-hours": [
    "certs",
    "type_ratings",
    "total_hours",
    "pic_hours",
    "sic_hours"
  ],
  "hr-screen-cdl-endorse-gate": [
    "req_class",
    "req_endorsements",
    "cdl_class",
    "endorsements",
    "med_card_expiry",
    "age",
    "ref_date"
  ],
  "hr-screen-clearance-currency": [
    "req_tier",
    "cand_tier",
    "status",
    "last_active_date",
    "ref_date"
  ],
  "hr-screen-disposition-code-qa": [
    "applicants_csv"
  ],
  "hr-screen-finra-license-window": [
    "req_exams",
    "exams",
    "ref_date"
  ],
  "hr-screen-flsa-minor-age-gate": [
    "birth_date",
    "ref_date",
    "job_code"
  ],
  "hr-screen-noncompete-notice-flag": [
    "state",
    "notice_date",
    "restriction_start",
    "restriction_end",
    "as_of_date",
    "annual_salary"
  ],
  "hr-screen-nurse-compact-gate": [
    "license_state",
    "facility_state",
    "license_type",
    "license_status",
    "expiry_date",
    "as_of_date"
  ],
  "hr-screen-onsite-commute-filter": [
    "zip",
    "lat_e4",
    "lon_e4",
    "hub_lat_e4",
    "hub_lon_e4",
    "max_miles"
  ],
  "hr-screen-osha-hazwoper-gate": [
    "application_date",
    "initial_date",
    "initial_hours",
    "initial_cert_id",
    "refresher_date",
    "refresher_hours",
    "refresher_cert_id"
  ],
  "hr-screen-reapply-cooldown-gate": [
    "application_date",
    "rejection_date",
    "rejection_stage",
    "rejection_job_family",
    "application_job_family"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-pto-loa-accrual-freeze": [
    "employee_id",
    "grace_days",
    "leave_end",
    "leave_start",
    "leave_type",
    "pto_run_date"
  ],
  "hr-pto-negative-balance-claw": [
    "auth_signed",
    "employee_id",
    "final_pay_cents",
    "hourly_rate_cents",
    "hours_worked",
    "min_wage_cents",
    "negative_hours",
    "state"
  ],
  "hr-pto-sabbatical-vest-schedule": [
    "as_of_date",
    "breaks",
    "breaks_csv",
    "employee_id",
    "hire_date"
  ],
  "hr-pto-wa-paid-sick-reinstatement": [
    "employee_id",
    "rehire_date",
    "separation_date",
    "state",
    "unused_hours"
  ],
  "hr-pump-act-break-space-audit": [
    "break_minutes",
    "deducted",
    "employee_id",
    "exempt",
    "interrupted",
    "overlaps_paid_rest",
    "partially_working",
    "room_private"
  ],
  "hr-resume-dd214-mos-extract": [
    "active_end",
    "active_start",
    "branch",
    "clearance",
    "discharge",
    "mos_codes",
    "pay_grade"
  ],
  "hr-resume-duplicate-profile-merge": [
    "rows",
    "rows_csv"
  ],
  "hr-resume-education-gpa-norm": [
    "degree",
    "gpa_raw",
    "gpa_scale",
    "grad_date",
    "institution",
    "major"
  ],
  "hr-resume-exec-board-roles": [
    "bio",
    "roles"
  ],
  "hr-resume-faa-pilot-hours": [
    "certs",
    "pic_hours",
    "sic_hours",
    "total_hours",
    "type_ratings"
  ],
  "hr-screen-cdl-endorse-gate": [
    "age",
    "cdl_class",
    "endorsements",
    "med_card_expiry",
    "ref_date",
    "req_class",
    "req_endorsements"
  ],
  "hr-screen-clearance-currency": [
    "cand_tier",
    "last_active_date",
    "ref_date",
    "req_tier",
    "status"
  ],
  "hr-screen-disposition-code-qa": [
    "applicants",
    "applicants_csv"
  ],
  "hr-screen-finra-license-window": [
    "exams",
    "ref_date",
    "req_exams"
  ],
  "hr-screen-flsa-minor-age-gate": [
    "birth_date",
    "job_code",
    "ref_date"
  ],
  "hr-screen-noncompete-notice-flag": [
    "annual_salary",
    "as_of_date",
    "notice_date",
    "restriction_end",
    "restriction_start",
    "state"
  ],
  "hr-screen-nurse-compact-gate": [
    "as_of_date",
    "expiry_date",
    "facility_state",
    "license_state",
    "license_status",
    "license_type"
  ],
  "hr-screen-onsite-commute-filter": [
    "hub_lat_e4",
    "hub_lon_e4",
    "lat_e4",
    "lon_e4",
    "max_miles",
    "zip"
  ],
  "hr-screen-osha-hazwoper-gate": [
    "application_date",
    "initial_cert_id",
    "initial_date",
    "initial_hours",
    "refresher_cert_id",
    "refresher_date",
    "refresher_hours"
  ],
  "hr-screen-reapply-cooldown-gate": [
    "application_date",
    "application_job_family",
    "rejection_date",
    "rejection_job_family",
    "rejection_stage"
  ]
}.items()}
CSV_MODES = {
  "hr-pto-sabbatical-vest-schedule": [
    "breaks",
    "breaks_csv"
  ],
  "hr-resume-duplicate-profile-merge": [
    "rows",
    "rows_csv"
  ],
  "hr-screen-disposition-code-qa": [
    "applicants",
    "applicants_csv"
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
    def fn_check_loa(tid, d, u):
        eid = u.str_id(d.get("employee_id"))
        if eid is None:
            return u.inv(tid, "bad_emp")
        lt = d.get("leave_type")
        if type(lt) is not str or lt not in ("personal", "std", "ltd", "parental"):
            return u.inv(tid, "bad_type")
        ls = u.parse_date(d.get("leave_start"))
        le = u.parse_date(d.get("leave_end"))
        pr = u.parse_date(d.get("pto_run_date"))
        if ls is None or le is None or pr is None:
            return u.inv(tid, "bad_date")
        if le < ls:
            return u.inv(tid, "bad_dates")
        g = u.int_in(d.get("grace_days"), 0, 90)
        if g is None:
            return u.inv(tid, "bad_grace")
        outside = pr < ls or pr > le
        day = 0 if outside else (pr - ls).days + 1
        if outside or lt == "parental" or day <= g:
            accrual = "continue"
        else:
            accrual = "pause"
        return {"task_id": tid, "status": "valid", "employee_id": eid, "leave_type": lt,
                "accrual": accrual, "leave_day": day, "grace_days": g}

    def fn_check_claw(tid, d, u):
        eid = u.str_id(d.get("employee_id"))
        if eid is None:
            return u.inv(tid, "bad_emp")
        st = d.get("state")
        if type(st) is not str or st not in ("CA", "NY", "MA", "TX"):
            return u.inv(tid, "bad_state")
        nh = u.int_in(d.get("negative_hours"), 0, 500)
        if nh is None:
            return u.inv(tid, "bad_hours")
        rate = u.int_in(d.get("hourly_rate_cents"), 0, 500000)
        if rate is None:
            return u.inv(tid, "bad_rate")
        fp = u.int_in(d.get("final_pay_cents"), 0, 100000000)
        if fp is None:
            return u.inv(tid, "bad_pay")
        hw = u.int_in(d.get("hours_worked"), 1, 168)
        if hw is None:
            return u.inv(tid, "bad_hrs")
        mw = u.int_in(d.get("min_wage_cents"), 0, 100000)
        if mw is None:
            return u.inv(tid, "bad_mw")
        auth = d.get("auth_signed")
        if type(auth) is not bool:
            return u.inv(tid, "bad_auth")
        floor = mw * hw
        room = max(0, fp - floor)
        limit = 0 if st == "CA" else (min(u.div_he(fp, 10), room) if st == "NY" else room)
        cand = nh * rate
        if nh == 0:
            decision, rec = "none", 0
        elif (not auth) or limit <= 0:
            decision, rec = "deny", 0
        elif cand <= limit:
            decision, rec = "allow", cand
        else:
            decision, rec = "cap", limit
        return {"task_id": tid, "status": "valid", "employee_id": eid, "state": st,
                "authorized": auth, "requested_cents": cand, "recovered_cents": rec,
                "decision": decision, "floor_cents": floor}

    def fn_check_sabbatical(tid, d, u):
        eid = u.str_id(d.get("employee_id"))
        if eid is None:
            return u.inv(tid, "bad_emp")
        hd = u.parse_date(d.get("hire_date"))
        ad = u.parse_date(d.get("as_of_date"))
        if hd is None or ad is None:
            return u.inv(tid, "bad_date")
        if ad < hd:
            return u.inv(tid, "bad_dates")
        parsed = []
        if "breaks_csv" in d:
            rows = u.parse_csv(d.get("breaks_csv"), ("start", "end", "paid"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                s = u.parse_date(r[0])
                e = u.parse_date(r[1])
                p = u.csv_bool(r[2])
                if s is None or e is None or p is None or e < s:
                    return u.inv(tid, "bad_row")
                parsed.append((s, e, p))
        else:
            raw = d.get("breaks")
            if type(raw) is not list or len(raw) > 50:
                return u.inv(tid, "bad_row")
            for r in raw:
                if type(r) is not list or len(r) != 3:
                    return u.inv(tid, "bad_row")
                s = u.parse_date(r[0])
                e = u.parse_date(r[1])
                if type(r[2]) is not bool or s is None or e is None or e < s:
                    return u.inv(tid, "bad_row")
                parsed.append((s, e, r[2]))
        unpaid = sum((e - s).days + 1 for s, e, p in parsed if p is False)
        shift = max(0, unpaid - 30)
        try:
            mil = hd.replace(year=hd.year + 5)
        except ValueError:
            mil = hd.replace(year=hd.year + 5, day=28)
        elig = hd.fromordinal(mil.toordinal() + shift)
        eligible = ad >= elig
        adj = (ad - hd).days - shift
        years = adj // 365 if adj > 0 else 0
        weeks = 0
        if eligible:
            weeks = 4
            if years >= 10:
                weeks = 5
            if years >= 15:
                weeks = 6
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "unpaid_loa_days": unpaid, "shift_days": shift,
                "eligibility_date": elig.isoformat(), "eligible": eligible,
                "tenure_years": years, "grant_weeks": weeks}

    def fn_check_sick(tid, d, u):
        import calendar as _cal
        import datetime as _dt
        emp = u.str_id(d.get("employee_id"))
        if emp is None:
            return u.inv(tid, "bad_emp")
        juris = d.get("state")
        if type(juris) is not str or juris not in frozenset(("WA", "CA", "NY")):
            return u.inv(tid, "bad_state")
        sep_dt = u.parse_date(d.get("separation_date"))
        rehire_dt = u.parse_date(d.get("rehire_date"))
        if sep_dt is None or rehire_dt is None:
            return u.inv(tid, "bad_date")
        gap = (rehire_dt - sep_dt).days
        if gap < 0:
            return u.inv(tid, "bad_dates")
        unused = u.int_in(d.get("unused_hours"), 0, 1000)
        if unused is None:
            return u.inv(tid, "bad_hrs")
        next_yr = sep_dt.year + 1
        cutoff = _dt.date(next_yr, sep_dt.month, min(sep_dt.day, _cal.monthrange(next_yr, sep_dt.month)[1]))
        is_elig = rehire_dt <= cutoff
        return {
            "task_id": tid,
            "status": "valid",
            "employee_id": emp,
            "state": juris,
            "gap_days": gap,
            "window_end": cutoff.isoformat(),
            "eligible": is_elig,
            "restored_hours": unused if is_elig else 0,
        }

    def fn_check_pump(tid, d, u):
        eid = u.str_id(d.get("employee_id"))
        if eid is None:
            return u.inv(tid, "bad_emp")
        ex = d.get("exempt")
        if type(ex) is not bool:
            return u.inv(tid, "bad_exempt")
        mins = u.int_in(d.get("break_minutes"), 1, 480)
        if mins is None:
            return u.inv(tid, "bad_min")
        vals = []
        for k in ("interrupted", "deducted", "overlaps_paid_rest", "partially_working", "room_private"):
            v = d.get(k)
            if type(v) is not bool:
                return u.inv(tid, "bad_flag")
            vals.append(v)
        interrupted, deducted, overlap, partial, private = vals
        space_ok = private
        interrupt_ok = not interrupted
        req_paid = overlap or partial
        paid_ok = (not req_paid) or (not deducted)
        if ex:
            coverage = "exempt"
            compliant = True
        else:
            coverage = "covered"
            compliant = space_ok and interrupt_ok and paid_ok
        return {"task_id": tid, "status": "valid", "employee_id": eid, "coverage": coverage,
                "space_ok": space_ok, "interrupt_ok": interrupt_ok, "paid_required": req_paid,
                "paid_ok": paid_ok, "compliant": compliant}

    CHECK_FNS = {
        "hr-pto-loa-accrual-freeze": fn_check_loa,
        "hr-pto-negative-balance-claw": fn_check_claw,
        "hr-pto-sabbatical-vest-schedule": fn_check_sabbatical,
        "hr-pto-wa-paid-sick-reinstatement": fn_check_sick,
        "hr-pump-act-break-space-audit": fn_check_pump,
    }
    return CHECK_FNS


def _init_b1():
    def check_dd214(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        branches = ("Army", "Navy", "Air Force", "Marines", "Coast Guard", "Space Force")
        br = d.get("branch")
        if not isinstance(br, str) or type(br) is not str or br not in branches:
            return u.inv(tid, "bad_branch")
        pg = d.get("pay_grade")
        if type(pg) is not str or len(pg) < 2 or len(pg) > 3:
            return u.inv(tid, "bad_grade")
        if pg[0] not in "EWO" or not all("0" <= c <= "9" for c in pg[1:]) or pg[1] == "0":
            return u.inv(tid, "bad_grade")
        val = int(pg[1:])
        if pg[0] == "E" and val > 9:
            return u.inv(tid, "bad_grade")
        if pg[0] == "W" and val > 5:
            return u.inv(tid, "bad_grade")
        if pg[0] == "O" and val > 10:
            return u.inv(tid, "bad_grade")
        if val < 1:
            return u.inv(tid, "bad_grade")
        mos = d.get("mos_codes")
        if type(mos) is not list or len(mos) == 0 or len(mos) > 12:
            return u.inv(tid, "bad_mos")
        for m in mos:
            if type(m) is not str or len(m) < 2 or len(m) > 6:
                return u.inv(tid, "bad_mos")
            for i, ch in enumerate(m):
                if i < 2:
                    if not ("0" <= ch <= "9"):
                        return u.inv(tid, "bad_mos")
                elif not ("0" <= ch <= "9" or "A" <= ch <= "Z"):
                    return u.inv(tid, "bad_mos")
        ds = u.parse_date(d.get("active_start"))
        de = u.parse_date(d.get("active_end"))
        if ds is None or de is None:
            return u.inv(tid, "bad_date")
        if de < ds:
            return u.inv(tid, "bad_span")
        dis = d.get("discharge")
        if type(dis) is not str or dis not in ("Honorable", "General", "Other"):
            return u.inv(tid, "bad_enum")
        clr = d.get("clearance")
        if type(clr) is not str or clr not in ("None", "Secret", "Top Secret"):
            return u.inv(tid, "bad_enum")
        out_codes = sorted(set(mos))
        return {
            "task_id": tid, "status": "valid", "branch": br, "pay_grade": pg,
            "mos_codes": out_codes, "active_days": (de - ds).days,
            "discharge": dis, "clearance": clr,
        }

    def check_ats(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "rows_csv" in d:
            parsed = u.parse_csv(d.get("rows_csv"), ("id", "email", "phone", "name"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            recs = []
            for r in parsed:
                recs.append((r[0], r[1], r[2], r[3]))
        else:
            raw = d.get("rows")
            if type(raw) is not list or not 1 <= len(raw) <= 50:
                return u.inv(tid, "bad_rows")
            recs = []
            for r in raw:
                if type(r) is not dict or set(r.keys()) != {"id", "email", "phone", "name"}:
                    return u.inv(tid, "bad_row")
                if not all(type(r[k]) is str for k in ("id", "email", "phone", "name")):
                    return u.inv(tid, "bad_row")
                recs.append((r["id"], r["email"], r["phone"], r["name"]))
        n = len(recs)
        ids, ems, phs, nms = [], [], [], []
        for cid, em, ph, nm in recs:
            if u.str_id(cid, 80) is None:
                return u.inv(tid, "bad_id")
            if type(em) is not str:
                return u.inv(tid, "bad_email")
            es = em.strip().lower()
            if len(es) < 3 or len(es) > 120 or es.count("@") != 1:
                return u.inv(tid, "bad_email")
            for ch in es:
                if ord(ch) < 33 or ord(ch) > 126:
                    return u.inv(tid, "bad_email")
            local, dom = es.split("@")
            if not local or not dom or "." not in dom or dom.startswith(".") or dom.endswith("."):
                return u.inv(tid, "bad_email")
            if type(ph) is not str:
                return u.inv(tid, "bad_phone")
            for ch in ph:
                if ch not in "0123456789 +-().":
                    return u.inv(tid, "bad_phone")
            dg = "".join(ch for ch in ph if "0" <= ch <= "9")
            if len(dg) < 7 or len(dg) > 15:
                return u.inv(tid, "bad_phone")
            pn = "+1" + dg if len(dg) == 10 else ("+" + dg)
            if type(nm) is not str:
                return u.inv(tid, "bad_name")
            nn = " ".join("".join(ch if ("a" <= ch <= "z" or "0" <= ch <= "9" or ch == " ") else "" for ch in nm.strip().lower()).split())
            if not nn or len(nn) > 80:
                return u.inv(tid, "bad_name")
            ids.append(cid)
            ems.append(es)
            phs.append(pn)
            nms.append(nn)
        if len(set(ids)) != n:
            return u.inv(tid, "bad_id")
        comp = {i: i for i in range(n)}

        def root(x):
            while comp[x] != x:
                comp[x] = comp[comp[x]]
                x = comp[x]
            return x

        buckets = {}
        for i in range(n):
            for k in (("e", ems[i]), ("p", phs[i]), ("n", nms[i])):
                if k in buckets:
                    a, b = root(i), root(buckets[k])
                    if a != b:
                        if a < b:
                            comp[b] = a
                        else:
                            comp[a] = b
                else:
                    buckets[k] = i
        parts = {}
        for i in range(n):
            parts.setdefault(root(i), []).append(i)
        groups = []
        for idxs in parts.values():
            groups.append({
                "ids": sorted(ids[i] for i in idxs),
                "emails": sorted(set(ems[i] for i in idxs)),
                "phones": sorted(set(phs[i] for i in idxs)),
                "names": sorted(set(nms[i] for i in idxs)),
            })
        groups.sort(key=lambda g: tuple(g["ids"]))
        return {"task_id": tid, "status": "valid", "row_count": n, "groups": groups}

    def check_edu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        inst = u.str_id(d.get("institution"), 80)
        if inst is None:
            return u.inv(tid, "bad_inst")
        deg = d.get("degree")
        if type(deg) is not str or deg not in ("AA", "BA", "BS", "MS", "PhD", "JD", "MD"):
            return u.inv(tid, "bad_enum")
        major = u.str_id(d.get("major"), 80)
        if major is None:
            return u.inv(tid, "bad_major")
        gd = u.parse_date(d.get("grad_date"))
        if gd is None:
            return u.inv(tid, "bad_date")
        raw = u.str_id(d.get("gpa_raw"), 12)
        if raw is None:
            return u.inv(tid, "bad_gpa")
        parts = raw.split(".")
        if len(parts) > 2 or len(parts[0]) == 0:
            return u.inv(tid, "bad_gpa")
        if len(parts) == 2 and (len(parts[1]) == 0 or len(parts[1]) > 3):
            return u.inv(tid, "bad_gpa")
        if not all("0" <= c <= "9" for c in parts[0]):
            return u.inv(tid, "bad_gpa")
        frac = parts[1] if len(parts) == 2 else ""
        if frac and not all("0" <= c <= "9" for c in frac):
            return u.inv(tid, "bad_gpa")
        num = int(parts[0] + frac)
        den = 10 ** len(frac)
        sc = d.get("gpa_scale")
        if type(sc) is not str or sc not in ("4.0", "10.0", "100"):
            return u.inv(tid, "bad_enum")
        scale = {"4.0": 4, "10.0": 10, "100": 100}[sc]
        if num < 0 or num > scale * den:
            return u.inv(tid, "bad_gpa")
        return {
            "task_id": tid, "status": "valid", "institution": inst, "degree": deg,
            "major": major, "grad_date": gd.isoformat(), "gpa_raw": raw,
            "gpa_scale": sc, "gpa_4x100": u.div_he(num * 400, den * scale),
        }

    def check_board(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        bio = u.str_id(d.get("bio"), 2000)
        if bio is None:
            return u.inv(tid, "bad_bio")
        roles = d.get("roles")
        if type(roles) is not list or len(roles) < 1 or len(roles) > 10:
            return u.inv(tid, "bad_roles")
        allowed = {"org", "role", "start", "end", "ticker", "audit_chair"}
        needed = {"org", "role", "start", "end", "audit_chair"}
        rows = []
        for r in roles:
            if type(r) is not dict:
                return u.inv(tid, "bad_role")
            keys = set(r.keys())
            if needed - keys or keys - allowed:
                return u.inv(tid, "bad_role")
            org = u.str_id(r.get("org"), 80)
            role = u.str_id(r.get("role"), 80)
            if org is None or role is None:
                return u.inv(tid, "bad_role")
            s_raw, e_raw = r.get("start"), r.get("end")
            sd = u.parse_date(s_raw)
            ed = u.parse_date(e_raw)
            if sd is None or ed is None:
                return u.inv(tid, "bad_date")
            if ed < sd:
                return u.inv(tid, "bad_span")
            ac = r.get("audit_chair")
            if type(ac) is not bool:
                return u.inv(tid, "bad_role")
            tk = r.get("ticker", None)
            if tk is not None:
                if type(tk) is not str or len(tk) < 1 or len(tk) > 5:
                    return u.inv(tid, "bad_ticker")
                for ch in tk:
                    if not ("A" <= ch <= "Z"):
                        return u.inv(tid, "bad_ticker")
            for token in (org, role, s_raw, e_raw):
                if token not in bio:
                    return u.inv(tid, "ungrounded")
            if tk is not None and tk not in bio:
                return u.inv(tid, "ungrounded")
            rows.append((sd.isoformat(), ed.isoformat(), org, role, tk, (ed - sd).days, ac))
        rows.sort(key=lambda x: (x[0], x[1], x[2], x[3], x[4] or ""))
        out = []
        tks = []
        chs = []
        for st, en, org, role, tk, days, ac in rows:
            if tk is not None and tk not in tks:
                tks.append(tk)
            if ac and org not in chs:
                chs.append(org)
            out.append({
                "org": org, "role": role, "ticker": tk, "start": st, "end": en,
                "term_days": days, "audit_chair": ac,
            })
        return {
            "task_id": tid, "status": "valid", "roles": out,
            "tickers": sorted(tks), "audit_chairs": sorted(chs),
        }

    def check_faa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        certs = d.get("certs")
        if type(certs) is not list or len(certs) < 1 or len(certs) > 10:
            return u.inv(tid, "bad_cert")
        allowed = {"ATP", "Commercial", "A&P", "CFI", "CFII", "MEI"}
        for c in certs:
            if not (type(c) is str and c in allowed):
                return u.inv(tid, "bad_cert")
        ratings = d.get("type_ratings")
        if type(ratings) is not list or len(ratings) > 20:
            return u.inv(tid, "bad_type")
        for t in ratings:
            if type(t) is not str or len(t) < 2 or len(t) > 12:
                return u.inv(tid, "bad_type")
            for i, ch in enumerate(t):
                if i == 0 or i == len(t) - 1:
                    if not ("A" <= ch <= "Z" or "0" <= ch <= "9"):
                        return u.inv(tid, "bad_type")
                elif not ("A" <= ch <= "Z" or "0" <= ch <= "9" or ch == "-"):
                    return u.inv(tid, "bad_type")
        tot = u.int_in(d.get("total_hours"), 0, 100000)
        pic = u.int_in(d.get("pic_hours"), 0, 100000)
        sic = u.int_in(d.get("sic_hours"), 0, 100000)
        if tot is None or pic is None or sic is None or tot < pic + sic:
            return u.inv(tid, "bad_hours")
        return {
            "task_id": tid, "status": "valid", "certs": sorted(set(certs)),
            "type_ratings": sorted(set(ratings)), "total_hours": tot,
            "pic_hours": pic, "sic_hours": sic, "other_hours": tot - pic - sic,
        }

    CHECK_FNS = {
        "hr-resume-dd214-mos-extract": check_dd214,
        "hr-resume-duplicate-profile-merge": check_ats,
        "hr-resume-education-gpa-norm": check_edu,
        "hr-resume-exec-board-roles": check_board,
        "hr-resume-faa-pilot-hours": check_faa,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_cdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("req_class", "req_endorsements", "cdl_class", "endorsements", "med_card_expiry", "age", "ref_date"):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        classes = {"C": 1, "B": 2, "A": 3}
        end_ok = {"H", "X", "T", "P"}
        rq = u.str_id(d["req_class"], 4)
        cd = u.str_id(d["cdl_class"], 4)
        if rq not in classes or cd not in classes:
            return u.inv(tid, "bad_input")
        rq_e = d["req_endorsements"]
        cd_e = d["endorsements"]
        if not isinstance(rq_e, list) or not isinstance(cd_e, list):
            return u.inv(tid, "bad_input")
        s1 = set()
        for v in rq_e:
            t = u.str_id(v, 2)
            if t is None or t not in end_ok or t in s1:
                return u.inv(tid, "bad_input")
            s1.add(t)
        s2 = set()
        for v in cd_e:
            t = u.str_id(v, 2)
            if t is None or t not in end_ok or t in s2:
                return u.inv(tid, "bad_input")
            s2.add(t)
        md = u.parse_date(d["med_card_expiry"])
        rd = u.parse_date(d["ref_date"])
        ag = u.int_in(d["age"], 16, 100)
        if md is None or rd is None or ag is None:
            return u.inv(tid, "bad_input")
        c_ok = classes[cd] >= classes[rq]
        e_ok = s1 <= s2
        m_ok = md > rd
        a_ok = ag >= 21
        return {"task_id": tid, "status": "valid", "qualified": c_ok and e_ok and m_ok and a_ok,
                "class_ok": c_ok, "endorsements_ok": e_ok, "medical_ok": m_ok, "age_ok": a_ok}

    def fn_check_clearance(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("req_tier", "cand_tier", "status", "last_active_date", "ref_date")
        miss = [f for f in fields if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        import datetime as _dt
        order = {"none": 0, "public_trust": 1, "secret": 2, "top_secret": 3, "ts_sci": 4}
        r = u.str_id(d["req_tier"], 20)
        c = u.str_id(d["cand_tier"], 20)
        s = u.str_id(d["status"], 20)
        if r not in order or c not in order or (s != "active" and s != "break_in_service"):
            return u.inv(tid, "bad_input")
        ldt = u.parse_date(d["last_active_date"])
        rdt = u.parse_date(d["ref_date"])
        if ldt is None or rdt is None:
            return u.inv(tid, "bad_input")
        t_ok = order[c] >= order[r]
        if s == "active":
            cu_ok = True
        else:
            ny = ldt.year + 2
            nm = ldt.month
            nd = ldt.day
            if nm == 2 and nd == 29 and not (ny % 4 == 0 and (ny % 100 != 0 or ny % 400 == 0)):
                nd = 28
            end = _dt.date(ny, nm, nd)
            cu_ok = not (rdt < ldt) and not (rdt > end)
        return {"task_id": tid, "status": "valid", "qualified": t_ok and cu_ok, "tier_ok": t_ok, "currency_ok": cu_ok}

    def fn_check_disp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        raw = d.get("applicants_csv")
        if raw is None:
            raw = d.get("applicants")
        if raw is None:
            return u.need(tid, ["applicants_csv"])
        if not isinstance(raw, str):
            return u.inv(tid, "bad_input")
        rows = u.parse_csv(raw, ("applicant_id", "stage", "rejected", "disposition_code"), max_rows=50)
        if not isinstance(rows, list) or len(rows) == 0:
            return u.inv(tid, "bad_input")
        allow = {
            "application": {"NOT_MIN_QUAL", "WITHDRAWN", "POSITION_FILLED"},
            "screen": {"FAILED_ASSESSMENT", "WITHDRAWN", "POSITION_FILLED"},
            "interview": {"NOT_SELECTED", "WITHDRAWN", "DECLINED_OFFER", "POSITION_FILLED"},
            "offer": {"DECLINED_OFFER", "WITHDRAWN", "POSITION_FILLED"},
        }
        n = 0
        rn = 0
        good = True
        for row in rows:
            if not isinstance(row, list) or len(row) != 4 or any(not isinstance(x, str) for x in row):
                return u.inv(tid, "bad_input")
            if u.csv_int(row[0], 1, 1000000000) is None:
                return u.inv(tid, "bad_input")
            st = u.str_id(row[1], 20)
            if st not in allow:
                return u.inv(tid, "bad_input")
            rv = u.csv_bool(row[2])
            if rv is None:
                return u.inv(tid, "bad_input")
            dc = row[3].strip()
            n += 1
            if rv:
                rn += 1
                if dc == "" or dc not in allow[st]:
                    good = False
            else:
                if dc != "":
                    good = False
        return {"task_id": tid, "status": "valid", "qa_pass": good, "rows_checked": n, "rejected_checked": rn}

    def fn_check_finra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        for k in ("req_exams", "exams", "ref_date"):
            if k not in d or d[k] is None:
                return u.need(tid, [k for k in ("req_exams", "exams", "ref_date") if k not in d or d[k] is None])
        import datetime as _dt
        allowed = {"7", "63", "65", "66", "24"}
        rq = d["req_exams"]
        if not isinstance(rq, list):
            return u.inv(tid, "bad_input")
        rset = set()
        for v in rq:
            t = u.str_id(v, 4)
            if t is None or t not in allowed or t in rset:
                return u.inv(tid, "bad_input")
            rset.add(t)
        rd = u.parse_date(d["ref_date"])
        if rd is None:
            return u.inv(tid, "bad_input")
        lst = d["exams"]
        if not isinstance(lst, list):
            return u.inv(tid, "bad_input")
        table = {}
        for it in lst:
            if not isinstance(it, dict) or not all(k in it for k in ("exam", "status", "end_date")):
                return u.inv(tid, "bad_input")
            ex = u.str_id(it["exam"], 4)
            st = u.str_id(it["status"], 16)
            ed = u.parse_date(it["end_date"])
            if ex is None or ex not in allowed or (st != "active" and st != "mqp" and st != "lapsed") or ed is None or ex in table:
                return u.inv(tid, "bad_input")
            table[ex] = (st, ed)
        missing = []
        expired = []
        for ex in sorted(rset):
            if ex not in table:
                missing.append(ex)
            else:
                st, ed = table[ex]
                if st == "lapsed":
                    ny = ed.year + 2
                    nm = ed.month
                    nd = ed.day
                    if nm == 2 and nd == 29 and not (ny % 4 == 0 and (ny % 100 != 0 or ny % 400 == 0)):
                        nd = 28
                    lim = _dt.date(ny, nm, nd)
                    if rd < ed or rd > lim:
                        expired.append(ex)
        return {"task_id": tid, "status": "valid", "qualified": len(missing) == 0 and len(expired) == 0,
                "missing_exams": missing, "expired_exams": expired}

    def fn_check_flsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("birth_date", "ref_date", "job_code")
        miss = [f for f in fields if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        limits = {"cashier": 14, "office": 14, "warehouse": 16, "cooking": 16,
                  "forklift": 18, "slicer": 18, "power_mower": 18, "ho_roofing": 18}
        for k in range(1, 18):
            limits["ho_" + str(k)] = 18
        bd = u.parse_date(d["birth_date"])
        rd = u.parse_date(d["ref_date"])
        jc = u.str_id(d["job_code"], 20)
        if bd is None or rd is None or jc is None or jc not in limits or rd < bd:
            return u.inv(tid, "bad_input")
        age = rd.year - bd.year
        if (rd.month, rd.day) < (bd.month, bd.day):
            age -= 1
        mn = limits[jc]
        return {"task_id": tid, "status": "valid", "eligible": age >= mn, "age_years": age, "min_age": mn}

    CHECK_FNS = {
        "hr-screen-cdl-endorse-gate": fn_check_cdl,
        "hr-screen-clearance-currency": fn_check_clearance,
        "hr-screen-disposition-code-qa": fn_check_disp,
        "hr-screen-finra-license-window": fn_check_finra,
        "hr-screen-flsa-minor-age-gate": fn_check_flsa,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_noncompete(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("state", "notice_date", "restriction_start", "restriction_end", "as_of_date", "annual_salary")
        missing = sorted(k for k in keys if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        sraw = u.str_id(d["state"], 2)
        if not isinstance(sraw, str):
            return u.inv(tid, "bad_input")
        st = sraw.upper()
        valid_states = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())
        if len(st) != 2 or not st.isalpha() or st not in valid_states:
            return u.inv(tid, "bad_input")
        notice = u.parse_date(d["notice_date"])
        start = u.parse_date(d["restriction_start"])
        end = u.parse_date(d["restriction_end"])
        asof = u.parse_date(d["as_of_date"])
        pay = u.int_in(d["annual_salary"], 0, 1000000000)
        if notice is None or start is None or end is None or asof is None or pay is None or end < start:
            return u.inv(tid, "bad_input")
        import datetime
        banned_by_state = st in {"CA", "MN", "OK", "ND"}
        banned_by_ftc = notice >= datetime.date(2024, 9, 4) and pay <= 151164
        if banned_by_state or banned_by_ftc:
            result, days = "banned", 0
        else:
            result = "enforceable"
            days = (end - asof).days if (end - asof).days > 0 else 0
        return {"task_id": tid, "status": "valid", "state": st, "verdict": result, "remaining_days": days}

    def fn_check_nurse(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("license_state", "facility_state", "license_type", "license_status", "expiry_date", "as_of_date")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        vals = []
        for key, cap in (("license_state", 2), ("facility_state", 2), ("license_type", 3), ("license_status", 10)):
            v = u.str_id(d[key], cap)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        ls, fs, lt, st = vals[0].upper(), vals[1].upper(), vals[2].upper(), vals[3].lower()
        us_codes = {
            "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN",
            "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH",
            "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT",
            "VT", "VA", "WA", "WV", "WI", "WY", "PR", "GU", "VI", "AS", "MP",
        }
        if ls not in us_codes or fs not in us_codes or lt not in {"RN", "LPN"} or st not in {"active", "inactive", "expired"}:
            return u.inv(tid, "bad_input")
        exp = u.parse_date(d["expiry_date"])
        asof = u.parse_date(d["as_of_date"])
        if exp is None or asof is None:
            return u.inv(tid, "bad_input")
        compact = set("AL AZ CO DE FL GA GU ID IN IA KS KY LA ME MD MS MO MT NE NH NM NC ND OH OK SC SD TN TX UT VT VA WA WV WI WY".split())
        ok = st == "active" and exp >= asof and (ls == fs or (ls in compact and fs in compact))
        return {"task_id": tid, "status": "valid", "license_state": ls, "facility_state": fs, "verdict": "approved" if ok else "denied"}

    def fn_check_commute(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("zip", "lat_e4", "lon_e4", "hub_lat_e4", "hub_lon_e4", "max_miles")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        z = u.str_id(d["zip"], 5)
        if z is None or len(z) != 5 or not u.digits(z):
            return u.inv(tid, "bad_input")
        a_lat = u.int_in(d["lat_e4"], -900000, 900000)
        a_lon = u.int_in(d["lon_e4"], -1800000, 1800000)
        b_lat = u.int_in(d["hub_lat_e4"], -900000, 900000)
        b_lon = u.int_in(d["hub_lon_e4"], -1800000, 1800000)
        lim = u.int_in(d["max_miles"], 1, 1000)
        if a_lat is None or a_lon is None or b_lat is None or b_lon is None or lim is None:
            return u.inv(tid, "bad_input")
        from math import isqrt
        S = 1000000000
        PI = 3141592654
        HP = 1570796327
        def sine(x):
            x2 = (x * x) // S
            term = x
            total = x
            sign = -1
            for k in range(1, 6):
                term = (term * x2) // (S * ((2 * k) * (2 * k + 1)))
                total += sign * term
                sign = -sign
            return total
        def cosine(x):
            x2 = (x * x) // S
            term = S
            total = S
            sign = -1
            for k in range(1, 6):
                term = (term * x2) // (S * ((2 * k - 1) * (2 * k)))
                total += sign * term
                sign = -sign
            return total
        def s_value(a):
            if a < 0:
                a = -a
            if a > PI:
                a = a % (2 * PI)
            if a > PI:
                a = 2 * PI - a
            if a > HP:
                a = PI - a
            return sine(a)
        u_lat1 = abs(a_lat) * PI // 1800000
        u_lat2 = abs(b_lat) * PI // 1800000
        u_dlat = abs(a_lat - b_lat) * PI // 1800000
        u_dlon = abs(a_lon - b_lon) * PI // 1800000
        s_lat = s_value(u_dlat // 2)
        s_lon = s_value(u_dlon // 2)
        c_lat1 = cosine(u_lat1)
        c_lat2 = cosine(u_lat2)
        val = (s_lat * s_lat) // S
        val += (((c_lat1 * c_lat2) // S) * ((s_lon * s_lon) // S)) // S
        if val > S:
            val = S
        if val < 0:
            val = 0
        target = isqrt(val * S)
        low = 0
        high = HP
        for _ in range(32):
            md = (low + high) // 2
            if sine(md) <= target:
                low = md
            else:
                high = md
        miles_x = (39587613 * (2 * low)) // S
        miles = u.div_he(miles_x, 10000)
        ok = miles <= lim
        return {"task_id": tid, "status": "valid", "distance_miles": miles, "within": ok, "verdict": "pass" if ok else "fail"}

    def fn_check_osha(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("application_date", "initial_date", "initial_hours", "initial_cert_id", "refresher_date", "refresher_hours", "refresher_cert_id")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        app = u.parse_date(d["application_date"])
        ini = u.parse_date(d["initial_date"])
        ref = u.parse_date(d["refresher_date"])
        h1 = u.int_in(d["initial_hours"], 0, 1000)
        h2 = u.int_in(d["refresher_hours"], 0, 1000)
        c1 = u.str_id(d["initial_cert_id"], 80)
        c2 = u.str_id(d["refresher_cert_id"], 80)
        if app is None or ini is None or ref is None or h1 is None or h2 is None or c1 is None or c2 is None:
            return u.inv(tid, "bad_input")
        good = h1 >= 40 and h2 >= 8 and ini <= ref and ref <= app and (app - ref).days <= 365 and c1 != c2
        return {"task_id": tid, "status": "valid", "verdict": "approved" if good else "denied"}

    def fn_check_cooldown(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("application_date", "rejection_date", "rejection_stage", "rejection_job_family", "application_job_family")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        app = u.parse_date(d["application_date"])
        rej = u.parse_date(d["rejection_date"])
        stg = u.str_id(d["rejection_stage"], 30)
        rfam = u.str_id(d["rejection_job_family"], 80)
        afam = u.str_id(d["application_job_family"], 80)
        if app is None or rej is None or stg is None or rfam is None or afam is None or rej > app:
            return u.inv(tid, "bad_input")
        gap = (app - rej).days
        hit = stg.lower() == "onsite" and rfam.lower() == afam.lower() and gap <= 180
        return {"task_id": tid, "status": "valid", "verdict": "blocked" if hit else "eligible", "cooldown_days_left": 180 - gap if hit else 0}

    CHECK_FNS = {
        "hr-screen-noncompete-notice-flag": fn_check_noncompete,
        "hr-screen-nurse-compact-gate": fn_check_nurse,
        "hr-screen-onsite-commute-filter": fn_check_commute,
        "hr-screen-osha-hazwoper-gate": fn_check_osha,
        "hr-screen-reapply-cooldown-gate": fn_check_cooldown,
    }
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
