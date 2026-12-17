#!/usr/bin/env python3
"""Deterministic renderer for hr-pto-loa-accrual-freeze."""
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
    def fn_render_loa(tid, d, u):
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
        if pr < ls or pr > le:
            accrual = "continue"
            day = 0
        else:
            day = (pr - ls).days + 1
            if lt == "parental" or day <= g:
                accrual = "continue"
            else:
                accrual = "pause"
        return {"task_id": tid, "status": "valid", "employee_id": eid, "leave_type": lt,
                "accrual": accrual, "leave_day": day, "grace_days": g}

    def fn_render_claw(tid, d, u):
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
        room = fp - floor if fp > floor else 0
        if st == "CA":
            limit = 0
        elif st == "NY":
            ten = u.div_he(fp, 10)
            limit = ten if ten < room else room
        else:
            limit = room
        cand = nh * rate
        if nh == 0:
            decision = "none"
            rec = 0
        elif (not auth) or limit <= 0:
            decision = "deny"
            rec = 0
        elif cand <= limit:
            decision = "allow"
            rec = cand
        else:
            decision = "cap"
            rec = limit
        return {"task_id": tid, "status": "valid", "employee_id": eid, "state": st,
                "authorized": auth, "requested_cents": cand, "recovered_cents": rec,
                "decision": decision, "floor_cents": floor}

    def fn_render_sabbatical(tid, d, u):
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
        unpaid = 0
        for s, e, p in parsed:
            if p is False:
                unpaid += (e - s).days + 1
        shift = unpaid - 30 if unpaid > 30 else 0
        try:
            mil = hd.replace(year=hd.year + 5)
        except ValueError:
            mil = hd.replace(year=hd.year + 5, day=28)
        elig = type(hd).fromordinal(mil.toordinal() + shift)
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

    def fn_render_sick(tid, d, u):
        eid = u.str_id(d.get("employee_id"))
        if eid is None:
            return u.inv(tid, "bad_emp")
        st = d.get("state")
        if type(st) is not str or st not in ("WA", "CA", "NY"):
            return u.inv(tid, "bad_state")
        sep = u.parse_date(d.get("separation_date"))
        reh = u.parse_date(d.get("rehire_date"))
        if sep is None or reh is None:
            return u.inv(tid, "bad_date")
        if reh < sep:
            return u.inv(tid, "bad_dates")
        hrs = u.int_in(d.get("unused_hours"), 0, 1000)
        if hrs is None:
            return u.inv(tid, "bad_hrs")
        try:
            end = sep.replace(year=sep.year + 1)
        except ValueError:
            end = sep.replace(year=sep.year + 1, day=28)
        eligible = sep <= reh <= end
        restored = hrs if eligible else 0
        return {"task_id": tid, "status": "valid", "employee_id": eid, "state": st,
                "gap_days": (reh - sep).days, "window_end": end.isoformat(),
                "eligible": eligible, "restored_hours": restored}

    def fn_render_pump(tid, d, u):
        eid = u.str_id(d.get("employee_id"))
        if eid is None:
            return u.inv(tid, "bad_emp")
        ex = d.get("exempt")
        if type(ex) is not bool:
            return u.inv(tid, "bad_exempt")
        mins = u.int_in(d.get("break_minutes"), 1, 480)
        if mins is None:
            return u.inv(tid, "bad_min")
        flags = {}
        for k in ("interrupted", "deducted", "overlaps_paid_rest", "partially_working", "room_private"):
            v = d.get(k)
            if type(v) is not bool:
                return u.inv(tid, "bad_flag")
            flags[k] = v
        space_ok = flags["room_private"]
        interrupt_ok = not flags["interrupted"]
        req_paid = flags["overlaps_paid_rest"] or flags["partially_working"]
        paid_ok = (not req_paid) or (not flags["deducted"])
        if ex:
            coverage = "exempt"
            compliant = True
        else:
            coverage = "covered"
            compliant = space_ok and interrupt_ok and paid_ok
        return {"task_id": tid, "status": "valid", "employee_id": eid, "coverage": coverage,
                "space_ok": space_ok, "interrupt_ok": interrupt_ok, "paid_required": req_paid,
                "paid_ok": paid_ok, "compliant": compliant}

    RENDER_FNS = {
        "hr-pto-loa-accrual-freeze": fn_render_loa,
        "hr-pto-negative-balance-claw": fn_render_claw,
        "hr-pto-sabbatical-vest-schedule": fn_render_sabbatical,
        "hr-pto-wa-paid-sick-reinstatement": fn_render_sick,
        "hr-pump-act-break-space-audit": fn_render_pump,
    }
    return RENDER_FNS


def _init_b1():
    def render_dd214(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        br = d.get("branch")
        if type(br) is not str or br not in ("Army", "Navy", "Air Force", "Marines", "Coast Guard", "Space Force"):
            return u.inv(tid, "bad_branch")
        pg = d.get("pay_grade")
        if type(pg) is not str or len(pg) not in (2, 3) or pg[0] not in ("E", "W", "O"):
            return u.inv(tid, "bad_grade")
        rest = pg[1:]
        if not rest or not all("0" <= c <= "9" for c in rest) or rest[0] == "0":
            return u.inv(tid, "bad_grade")
        n = int(rest)
        lim = 9 if pg[0] == "E" else (5 if pg[0] == "W" else 10)
        if not 1 <= n <= lim:
            return u.inv(tid, "bad_grade")
        mos = d.get("mos_codes")
        if type(mos) is not list or not 1 <= len(mos) <= 12:
            return u.inv(tid, "bad_mos")
        codes = []
        for m in mos:
            if type(m) is not str or not 2 <= len(m) <= 6:
                return u.inv(tid, "bad_mos")
            if not ("0" <= m[0] <= "9" and "0" <= m[1] <= "9"):
                return u.inv(tid, "bad_mos")
            for ch in m[2:]:
                if not ("0" <= ch <= "9" or "A" <= ch <= "Z"):
                    return u.inv(tid, "bad_mos")
            codes.append(m)
        s0 = d.get("active_start")
        s1 = d.get("active_end")
        ds = u.parse_date(s0)
        de = u.parse_date(s1)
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
        return {
            "task_id": tid, "status": "valid", "branch": br, "pay_grade": pg,
            "mos_codes": sorted(set(codes)), "active_days": (de - ds).days,
            "discharge": dis, "clearance": clr,
        }

    def render_ats(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "rows_csv" in d:
            rows = u.parse_csv(d.get("rows_csv"), ("id", "email", "phone", "name"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            recs = [(r[0], r[1], r[2], r[3]) for r in rows]
        else:
            rows = d.get("rows")
            if type(rows) is not list or not 1 <= len(rows) <= 50:
                return u.inv(tid, "bad_rows")
            recs = []
            for r in rows:
                if type(r) is not dict or set(r.keys()) != {"id", "email", "phone", "name"}:
                    return u.inv(tid, "bad_row")
                vals = (r["id"], r["email"], r["phone"], r["name"])
                if not all(type(x) is str for x in vals):
                    return u.inv(tid, "bad_row")
                recs.append(vals)
        n = len(recs)
        ids = []
        ems = []
        phs = []
        nms = []
        for cid, em, ph, nm in recs:
            if u.str_id(cid, 80) is None:
                return u.inv(tid, "bad_id")
            if type(em) is not str:
                return u.inv(tid, "bad_email")
            es = em.strip().lower()
            if len(es) < 3 or len(es) > 120 or es.count("@") != 1 or any(ord(c) < 33 or ord(c) > 126 for c in es):
                return u.inv(tid, "bad_email")
            a, b = es.split("@")
            if not a or not b or "." not in b or b[0] == "." or b[-1] == ".":
                return u.inv(tid, "bad_email")
            if type(ph) is not str or any(c not in "0123456789 +-()." for c in ph):
                return u.inv(tid, "bad_phone")
            digits = "".join(c for c in ph if "0" <= c <= "9")
            if len(digits) < 7 or len(digits) > 15:
                return u.inv(tid, "bad_phone")
            if len(digits) == 10:
                pn = "+1" + digits
            elif len(digits) == 11 and digits[0] == "1":
                pn = "+" + digits
            else:
                pn = "+" + digits
            if type(nm) is not str:
                return u.inv(tid, "bad_name")
            kept = []
            for ch in nm.strip().lower():
                if "a" <= ch <= "z" or "0" <= ch <= "9" or ch == " ":
                    kept.append(ch)
            nn = " ".join("".join(kept).split())
            if not nn or len(nn) > 80:
                return u.inv(tid, "bad_name")
            ids.append(cid)
            ems.append(es)
            phs.append(pn)
            nms.append(nn)
        if len(set(ids)) != n:
            return u.inv(tid, "bad_id")
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                if ra < rb:
                    parent[rb] = ra
                else:
                    parent[ra] = rb

        seen = {}
        for i in range(n):
            for key in (("e", ems[i]), ("p", phs[i]), ("n", nms[i])):
                if key in seen:
                    union(i, seen[key])
                else:
                    seen[key] = i
        comps = {}
        for i in range(n):
            comps.setdefault(find(i), []).append(i)
        groups = []
        for idxs in comps.values():
            groups.append({
                "ids": sorted(ids[i] for i in idxs),
                "emails": sorted({ems[i] for i in idxs}),
                "phones": sorted({phs[i] for i in idxs}),
                "names": sorted({nms[i] for i in idxs}),
            })
        groups.sort(key=lambda g: tuple(g["ids"]))
        return {"task_id": tid, "status": "valid", "row_count": n, "groups": groups}

    def render_edu(tid, d, u):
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
        dot = raw.find(".")
        if dot == -1:
            whole, frac = raw, ""
        else:
            whole, frac = raw[:dot], raw[dot + 1:]
            if not frac or "." in frac or len(frac) > 3:
                return u.inv(tid, "bad_gpa")
        if not whole or not all("0" <= c <= "9" for c in whole) or (frac and not all("0" <= c <= "9" for c in frac)):
            return u.inv(tid, "bad_gpa")
        num = int(whole + frac)
        den = 10 ** len(frac)
        scale_s = d.get("gpa_scale")
        if type(scale_s) is not str or scale_s not in ("4.0", "10.0", "100"):
            return u.inv(tid, "bad_enum")
        scale = 4 if scale_s == "4.0" else (10 if scale_s == "10.0" else 100)
        if num > scale * den:
            return u.inv(tid, "bad_gpa")
        gpa4 = u.div_he(num * 400, den * scale)
        return {
            "task_id": tid, "status": "valid", "institution": inst, "degree": deg,
            "major": major, "grad_date": gd.isoformat(), "gpa_raw": raw,
            "gpa_scale": scale_s, "gpa_4x100": gpa4,
        }

    def render_board(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        bio = u.str_id(d.get("bio"), 2000)
        if bio is None:
            return u.inv(tid, "bad_bio")
        roles = d.get("roles")
        if type(roles) is not list or not 1 <= len(roles) <= 10:
            return u.inv(tid, "bad_roles")
        allowed = {"org", "role", "start", "end", "ticker", "audit_chair"}
        required = {"org", "role", "start", "end", "audit_chair"}
        entries = []
        for r in roles:
            if type(r) is not dict:
                return u.inv(tid, "bad_role")
            ks = set(r.keys())
            if not required.issubset(ks) or not ks.issubset(allowed):
                return u.inv(tid, "bad_role")
            org = u.str_id(r.get("org"), 80)
            role = u.str_id(r.get("role"), 80)
            if org is None or role is None:
                return u.inv(tid, "bad_role")
            s_raw, e_raw = r.get("start"), r.get("end")
            sd, ed = u.parse_date(s_raw), u.parse_date(e_raw)
            if sd is None or ed is None:
                return u.inv(tid, "bad_date")
            if ed < sd:
                return u.inv(tid, "bad_span")
            ac = r.get("audit_chair")
            if type(ac) is not bool:
                return u.inv(tid, "bad_role")
            tk = r.get("ticker", None)
            if tk is not None:
                if type(tk) is not str or not 1 <= len(tk) <= 5 or not all("A" <= c <= "Z" for c in tk):
                    return u.inv(tid, "bad_ticker")
            if org not in bio or role not in bio or s_raw not in bio or e_raw not in bio:
                return u.inv(tid, "ungrounded")
            if tk is not None and tk not in bio:
                return u.inv(tid, "ungrounded")
            entries.append((sd.isoformat(), ed.isoformat(), org, role, tk, (ed - sd).days, ac))
        entries.sort(key=lambda x: (x[0], x[1], x[2], x[3], x[4] or ""))
        out_roles = []
        tickers = set()
        chairs = set()
        for st, en, org, role, tk, days, ac in entries:
            if tk is not None:
                tickers.add(tk)
            if ac:
                chairs.add(org)
            out_roles.append({
                "org": org, "role": role, "ticker": tk, "start": st, "end": en,
                "term_days": days, "audit_chair": ac,
            })
        return {
            "task_id": tid, "status": "valid", "roles": out_roles,
            "tickers": sorted(tickers), "audit_chairs": sorted(chairs),
        }

    def render_faa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        certs = d.get("certs")
        if type(certs) is not list or not 1 <= len(certs) <= 10:
            return u.inv(tid, "bad_cert")
        allowed = {"ATP", "Commercial", "A&P", "CFI", "CFII", "MEI"}
        for c in certs:
            if type(c) is not str or c not in allowed:
                return u.inv(tid, "bad_cert")
        ratings = d.get("type_ratings")
        if type(ratings) is not list or len(ratings) > 20:
            return u.inv(tid, "bad_type")
        for t in ratings:
            if type(t) is not str or not 2 <= len(t) <= 12 or t[0] == "-" or t[-1] == "-":
                return u.inv(tid, "bad_type")
            for ch in t:
                if not ("A" <= ch <= "Z" or "0" <= ch <= "9" or ch == "-"):
                    return u.inv(tid, "bad_type")
        tot = u.int_in(d.get("total_hours"), 0, 100000)
        pic = u.int_in(d.get("pic_hours"), 0, 100000)
        sic = u.int_in(d.get("sic_hours"), 0, 100000)
        if tot is None or pic is None or sic is None:
            return u.inv(tid, "bad_hours")
        if tot < pic + sic:
            return u.inv(tid, "bad_hours")
        return {
            "task_id": tid, "status": "valid", "certs": sorted(set(certs)),
            "type_ratings": sorted(set(ratings)), "total_hours": tot,
            "pic_hours": pic, "sic_hours": sic, "other_hours": tot - pic - sic,
        }

    RENDER_FNS = {
        "hr-resume-dd214-mos-extract": render_dd214,
        "hr-resume-duplicate-profile-merge": render_ats,
        "hr-resume-education-gpa-norm": render_edu,
        "hr-resume-exec-board-roles": render_board,
        "hr-resume-faa-pilot-hours": render_faa,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_cdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("req_class", "req_endorsements", "cdl_class", "endorsements", "med_card_expiry", "age", "ref_date")
        miss = [f for f in fields if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        ranks = {"C": 1, "B": 2, "A": 3}
        allowed = ("H", "X", "T", "P")
        rc = u.str_id(d["req_class"], 4)
        if rc not in ranks:
            return u.inv(tid, "bad_input")
        cc = u.str_id(d["cdl_class"], 4)
        if cc not in ranks:
            return u.inv(tid, "bad_input")
        re_ = d["req_endorsements"]
        if not isinstance(re_, list):
            return u.inv(tid, "bad_input")
        rset = set()
        for x in re_:
            sx = u.str_id(x, 2)
            if sx is None or sx not in allowed or sx in rset:
                return u.inv(tid, "bad_input")
            rset.add(sx)
        ce = d["endorsements"]
        if not isinstance(ce, list):
            return u.inv(tid, "bad_input")
        cset = set()
        for x in ce:
            sx = u.str_id(x, 2)
            if sx is None or sx not in allowed or sx in cset:
                return u.inv(tid, "bad_input")
            cset.add(sx)
        med = u.parse_date(d["med_card_expiry"])
        if med is None:
            return u.inv(tid, "bad_input")
        ref = u.parse_date(d["ref_date"])
        if ref is None:
            return u.inv(tid, "bad_input")
        age = u.int_in(d["age"], 16, 100)
        if age is None:
            return u.inv(tid, "bad_input")
        class_ok = ranks[cc] >= ranks[rc]
        endorsements_ok = rset.issubset(cset)
        medical_ok = med > ref
        age_ok = age >= 21
        return {"task_id": tid, "status": "valid", "qualified": class_ok and endorsements_ok and medical_ok and age_ok,
                "class_ok": class_ok, "endorsements_ok": endorsements_ok, "medical_ok": medical_ok, "age_ok": age_ok}

    def fn_render_clearance(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("req_tier", "cand_tier", "status", "last_active_date", "ref_date")
        miss = [f for f in fields if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        tiers = {"none": 0, "public_trust": 1, "secret": 2, "top_secret": 3, "ts_sci": 4}
        req = u.str_id(d["req_tier"], 20)
        cand = u.str_id(d["cand_tier"], 20)
        st = u.str_id(d["status"], 20)
        if req not in tiers or cand not in tiers or st not in ("active", "break_in_service"):
            return u.inv(tid, "bad_input")
        last = u.parse_date(d["last_active_date"])
        ref = u.parse_date(d["ref_date"])
        if last is None or ref is None:
            return u.inv(tid, "bad_input")
        tier_ok = tiers[cand] >= tiers[req]
        if st == "active":
            cur_ok = True
        else:
            import datetime as _dt
            y = last.year + 2
            mo = last.month
            dy = last.day
            if mo == 2 and dy == 29:
                leap = (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))
                if not leap:
                    dy = 28
            expiry = _dt.date(y, mo, dy)
            cur_ok = last <= ref and ref <= expiry
        return {"task_id": tid, "status": "valid", "qualified": tier_ok and cur_ok, "tier_ok": tier_ok, "currency_ok": cur_ok}

    def fn_render_disp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        raw = None
        if "applicants_csv" in d and d["applicants_csv"] is not None:
            raw = d["applicants_csv"]
        elif "applicants" in d and d["applicants"] is not None:
            raw = d["applicants"]
        if raw is None:
            return u.need(tid, ["applicants_csv"])
        if not isinstance(raw, str):
            return u.inv(tid, "bad_input")
        rows = u.parse_csv(raw, ("applicant_id", "stage", "rejected", "disposition_code"), max_rows=50)
        if not isinstance(rows, list) or len(rows) == 0:
            return u.inv(tid, "bad_input")
        codes = {
            "application": ("NOT_MIN_QUAL", "WITHDRAWN", "POSITION_FILLED"),
            "screen": ("FAILED_ASSESSMENT", "WITHDRAWN", "POSITION_FILLED"),
            "interview": ("NOT_SELECTED", "WITHDRAWN", "DECLINED_OFFER", "POSITION_FILLED"),
            "offer": ("DECLINED_OFFER", "WITHDRAWN", "POSITION_FILLED"),
        }
        checked = 0
        rejected_n = 0
        ok = True
        for row in rows:
            if not isinstance(row, list) or len(row) != 4:
                return u.inv(tid, "bad_input")
            for c in row:
                if not isinstance(c, str):
                    return u.inv(tid, "bad_input")
            aid = u.csv_int(row[0], 1, 1000000000)
            if aid is None:
                return u.inv(tid, "bad_input")
            stage = u.str_id(row[1], 20)
            if stage not in codes:
                return u.inv(tid, "bad_input")
            rej = u.csv_bool(row[2])
            if rej is None:
                return u.inv(tid, "bad_input")
            code = row[3].strip()
            checked += 1
            if rej:
                rejected_n += 1
                if code == "" or code not in codes[stage]:
                    ok = False
            elif code != "":
                ok = False
        return {"task_id": tid, "status": "valid", "qa_pass": ok, "rows_checked": checked, "rejected_checked": rejected_n}

    def fn_render_finra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("req_exams", "exams", "ref_date")
        miss = [f for f in fields if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        import datetime as _dt
        exams = ("7", "63", "65", "66", "24")
        req = d["req_exams"]
        if not isinstance(req, list):
            return u.inv(tid, "bad_input")
        rset = set()
        for x in req:
            sx = u.str_id(x, 4)
            if sx is None or sx not in exams or sx in rset:
                return u.inv(tid, "bad_input")
            rset.add(sx)
        ref = u.parse_date(d["ref_date"])
        if ref is None:
            return u.inv(tid, "bad_input")
        lst = d["exams"]
        if not isinstance(lst, list):
            return u.inv(tid, "bad_input")
        seen = {}
        for it in lst:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            if "exam" not in it or "status" not in it or "end_date" not in it:
                return u.inv(tid, "bad_input")
            ex = u.str_id(it["exam"], 4)
            st = u.str_id(it["status"], 16)
            ed = u.parse_date(it["end_date"])
            if ex is None or ex not in exams or st not in ("active", "mqp", "lapsed") or ed is None or ex in seen:
                return u.inv(tid, "bad_input")
            seen[ex] = (st, ed)
        missing = []
        expired = []
        for ex in sorted(rset):
            if ex not in seen:
                missing.append(ex)
                continue
            st, ed = seen[ex]
            if st == "lapsed":
                y = ed.year + 2
                mo = ed.month
                dy = ed.day
                if mo == 2 and dy == 29:
                    leap = (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))
                    if not leap:
                        dy = 28
                exp = _dt.date(y, mo, dy)
                if not (ed <= ref <= exp):
                    expired.append(ex)
        return {"task_id": tid, "status": "valid", "qualified": not missing and not expired,
                "missing_exams": missing, "expired_exams": expired}

    def fn_render_flsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("birth_date", "ref_date", "job_code")
        miss = [f for f in fields if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        tbl = {"cashier": 14, "office": 14, "warehouse": 16, "cooking": 16,
               "forklift": 18, "slicer": 18, "power_mower": 18, "ho_roofing": 18}
        for i in range(1, 18):
            tbl["ho_%d" % i] = 18
        b = u.parse_date(d["birth_date"])
        r = u.parse_date(d["ref_date"])
        jc = u.str_id(d["job_code"], 20)
        if b is None or r is None or jc is None or jc not in tbl or r < b:
            return u.inv(tid, "bad_input")
        age = r.year - b.year - (1 if (r.month, r.day) < (b.month, b.day) else 0)
        mem = tbl[jc]
        return {"task_id": tid, "status": "valid", "eligible": age >= mem, "age_years": age, "min_age": mem}

    RENDER_FNS = {
        "hr-screen-cdl-endorse-gate": fn_render_cdl,
        "hr-screen-clearance-currency": fn_render_clearance,
        "hr-screen-disposition-code-qa": fn_render_disp,
        "hr-screen-finra-license-window": fn_render_finra,
        "hr-screen-flsa-minor-age-gate": fn_render_flsa,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_noncompete(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("state", "notice_date", "restriction_start", "restriction_end", "as_of_date", "annual_salary")
        miss = [k for k in fields if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d.get("state"), 2)
        if raw is None:
            return u.inv(tid, "bad_input")
        state = raw.upper()
        states = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())
        if state not in states:
            return u.inv(tid, "bad_input")
        nd = u.parse_date(d.get("notice_date"))
        rs = u.parse_date(d.get("restriction_start"))
        re_ = u.parse_date(d.get("restriction_end"))
        ad = u.parse_date(d.get("as_of_date"))
        sal = u.int_in(d.get("annual_salary"), 0, 1000000000)
        if nd is None or rs is None or re_ is None or ad is None or sal is None:
            return u.inv(tid, "bad_input")
        if re_ < rs:
            return u.inv(tid, "bad_input")
        import datetime as dt
        cut = dt.date(2024, 9, 4)
        if state in {"CA", "MN", "OK", "ND"}:
            verdict = "banned"
            rem = 0
        elif nd >= cut and sal <= 151164:
            verdict = "banned"
            rem = 0
        else:
            verdict = "enforceable"
            rem = (re_ - ad).days
            if rem < 0:
                rem = 0
        return {"task_id": tid, "status": "valid", "state": state, "verdict": verdict, "remaining_days": rem}

    def fn_render_nurse(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("license_state", "facility_state", "license_type", "license_status", "expiry_date", "as_of_date")
        miss = [k for k in fields if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        lraw = u.str_id(d.get("license_state"), 2)
        fraw = u.str_id(d.get("facility_state"), 2)
        traw = u.str_id(d.get("license_type"), 3)
        sraw = u.str_id(d.get("license_status"), 10)
        if lraw is None or fraw is None or traw is None or sraw is None:
            return u.inv(tid, "bad_input")
        ls = lraw.upper()
        fs = fraw.upper()
        lt = traw.upper()
        st = sraw.lower()
        us_juris = {
            "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN",
            "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH",
            "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT",
            "VT", "VA", "WA", "WV", "WI", "WY", "PR", "GU", "VI", "AS", "MP",
        }
        if ls not in us_juris or fs not in us_juris:
            return u.inv(tid, "bad_input")
        if lt not in {"RN", "LPN"} or st not in {"active", "inactive", "expired"}:
            return u.inv(tid, "bad_input")
        exp = u.parse_date(d.get("expiry_date"))
        asof = u.parse_date(d.get("as_of_date"))
        if exp is None or asof is None:
            return u.inv(tid, "bad_input")
        nlc = set("AL AZ CO DE FL GA GU ID IN IA KS KY LA ME MD MS MO MT NE NH NM NC ND OH OK SC SD TN TX UT VT VA WA WV WI WY".split())
        if st != "active" or exp < asof:
            verdict = "denied"
        elif ls == fs:
            verdict = "approved"
        elif ls in nlc and fs in nlc:
            verdict = "approved"
        else:
            verdict = "denied"
        return {"task_id": tid, "status": "valid", "license_state": ls, "facility_state": fs, "verdict": verdict}

    def fn_render_commute(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("zip", "lat_e4", "lon_e4", "hub_lat_e4", "hub_lon_e4", "max_miles")
        miss = [k for k in fields if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        zraw = u.str_id(d.get("zip"), 5)
        if zraw is None or len(zraw) != 5 or not u.digits(zraw):
            return u.inv(tid, "bad_input")
        lat1 = u.int_in(d.get("lat_e4"), -900000, 900000)
        lon1 = u.int_in(d.get("lon_e4"), -1800000, 1800000)
        lat2 = u.int_in(d.get("hub_lat_e4"), -900000, 900000)
        lon2 = u.int_in(d.get("hub_lon_e4"), -1800000, 1800000)
        maxm = u.int_in(d.get("max_miles"), 1, 1000)
        if lat1 is None or lon1 is None or lat2 is None or lon2 is None or maxm is None:
            return u.inv(tid, "bad_input")
        from math import isqrt
        sc = 1000000000
        pi = 3141592654
        hp = 1570796327
        def sin_fp(x):
            xx = (x * x) // sc
            t = x
            s = x
            sign = -1
            for n in range(1, 6):
                t = (t * xx) // (sc * ((2 * n) * (2 * n + 1)))
                s += sign * t
                sign = -sign
            return s
        def cos_fp(x):
            xx = (x * x) // sc
            t = sc
            s = sc
            sign = -1
            for n in range(1, 6):
                t = (t * xx) // (sc * ((2 * n - 1) * (2 * n)))
                s += sign * t
                sign = -sign
            return s
        def sin_any(a):
            if a < 0:
                a = -a
            if a > pi:
                a = a % (2 * pi)
            if a > pi:
                a = 2 * pi - a
            if a > hp:
                a = pi - a
            return sin_fp(a)
        lat1r = abs(lat1) * pi // 1800000
        lat2r = abs(lat2) * pi // 1800000
        dlatr = abs(lat1 - lat2) * pi // 1800000
        dlonr = abs(lon1 - lon2) * pi // 1800000
        s1 = sin_any(dlatr // 2)
        s2 = sin_any(dlonr // 2)
        c1 = cos_fp(lat1r)
        c2 = cos_fp(lat2r)
        a = (s1 * s1) // sc
        a += (((c1 * c2) // sc) * ((s2 * s2) // sc)) // sc
        if a > sc:
            a = sc
        if a < 0:
            a = 0
        root = isqrt(a * sc)
        lo = 0
        hi = hp
        for _ in range(32):
            mid = (lo + hi) // 2
            if sin_fp(mid) <= root:
                lo = mid
            else:
                hi = mid
        central = 2 * lo
        dist_x = (39587613 * central) // sc
        dist = u.div_he(dist_x, 10000)
        within = dist <= maxm
        verdict = "pass" if within else "fail"
        return {"task_id": tid, "status": "valid", "distance_miles": dist, "within": within, "verdict": verdict}

    def fn_render_osha(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("application_date", "initial_date", "initial_hours", "initial_cert_id", "refresher_date", "refresher_hours", "refresher_cert_id")
        miss = [k for k in fields if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ad = u.parse_date(d.get("application_date"))
        idt = u.parse_date(d.get("initial_date"))
        rd = u.parse_date(d.get("refresher_date"))
        ih = u.int_in(d.get("initial_hours"), 0, 1000)
        rh = u.int_in(d.get("refresher_hours"), 0, 1000)
        ic = u.str_id(d.get("initial_cert_id"), 80)
        rc = u.str_id(d.get("refresher_cert_id"), 80)
        if ad is None or idt is None or rd is None or ih is None or rh is None or ic is None or rc is None:
            return u.inv(tid, "bad_input")
        if ih < 40 or rh < 8 or idt > rd or rd > ad or (ad - rd).days > 365 or ic == rc:
            verdict = "denied"
        else:
            verdict = "approved"
        return {"task_id": tid, "status": "valid", "verdict": verdict}

    def fn_render_cooldown(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("application_date", "rejection_date", "rejection_stage", "rejection_job_family", "application_job_family")
        miss = [k for k in fields if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ad = u.parse_date(d.get("application_date"))
        rd = u.parse_date(d.get("rejection_date"))
        stage = u.str_id(d.get("rejection_stage"), 30)
        rf = u.str_id(d.get("rejection_job_family"), 80)
        af = u.str_id(d.get("application_job_family"), 80)
        if ad is None or rd is None or stage is None or rf is None or af is None:
            return u.inv(tid, "bad_input")
        if rd > ad:
            return u.inv(tid, "bad_input")
        diff = (ad - rd).days
        if stage.lower() == "onsite" and rf.lower() == af.lower() and diff <= 180:
            verdict = "blocked"
            left = 180 - diff
        else:
            verdict = "eligible"
            left = 0
        return {"task_id": tid, "status": "valid", "verdict": verdict, "cooldown_days_left": left}

    RENDER_FNS = {
        "hr-screen-noncompete-notice-flag": fn_render_noncompete,
        "hr-screen-nurse-compact-gate": fn_render_nurse,
        "hr-screen-onsite-commute-filter": fn_render_commute,
        "hr-screen-osha-hazwoper-gate": fn_render_osha,
        "hr-screen-reapply-cooldown-gate": fn_render_cooldown,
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
