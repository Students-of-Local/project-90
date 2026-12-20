#!/usr/bin/env python3
"""Deterministic renderer for med-hipaa-roi-authorization-lint."""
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
  "med-hipaa-roi-authorization-lint": "med-hipaa-roi-authorization-lint",
  "med-hipaa-sanction-policy-log-audit": "med-hipaa-sanction-policy-log-audit",
  "med-hipaa-sra-risk-register-matrix": "med-hipaa-sra-risk-register-matrix",
  "med-hipaa-training-completion-roster": "med-hipaa-training-completion-roster",
  "med-hipaa-user-termination-deprov": "med-hipaa-user-termination-deprov",
  "med-hipaa-workstation-encryption-tie": "med-hipaa-workstation-encryption-tie",
  "med-home-health-evv-gps-visit-audit": "med-home-health-evv-gps-visit-audit",
  "med-home-health-pdgm-lupa-calc": "med-home-health-pdgm-lupa-calc",
  "med-home-health-rap-noa-5day-audit": "med-home-health-rap-noa-5day-audit",
  "med-hospice-cap-aggregate-calc": "med-hospice-cap-aggregate-calc",
  "med-icd10cm-placeholder-x-pad": "med-icd10cm-placeholder-x-pad",
  "med-icd10cm-poa-exempt-validator": "med-icd10cm-poa-exempt-validator",
  "med-icd10cm-syntax-dot-normalize": "med-icd10cm-syntax-dot-normalize",
  "med-icd10cm-to-icd9-gems-crosswalk": "med-icd10cm-to-icd9-gems-crosswalk",
  "med-icd10cm-trimester-gest-week": "med-icd10cm-trimester-gest-week",
  "med-inpatient-transfer-drg-math": "med-inpatient-transfer-drg-math",
  "med-interpreter-vendor-invoice-tie": "med-interpreter-vendor-invoice-tie",
  "med-ipf-perdiem-ect-ed-adjust": "med-ipf-perdiem-ect-ed-adjust",
  "med-iv-admixture-overfill-osmolarity": "med-iv-admixture-overfill-osmolarity",
  "med-lockbox-era-cash-tieout": "med-lockbox-era-cash-tieout"
}
REQ_FIELDS = {
  "med-hipaa-roi-authorization-lint": [
    "elements"
  ],
  "med-hipaa-sanction-policy-log-audit": [
    "tickets"
  ],
  "med-hipaa-sra-risk-register-matrix": [
    "as_of",
    "assets"
  ],
  "med-hipaa-training-completion-roster": [
    "as_of",
    "staff"
  ],
  "med-hipaa-user-termination-deprov": [
    "users"
  ],
  "med-hipaa-workstation-encryption-tie": [
    "endpoints_csv",
    "patch_sla_days"
  ],
  "med-home-health-evv-gps-visit-audit": [
    "visits_csv",
    "geofence_m"
  ],
  "med-home-health-pdgm-lupa-calc": [
    "visits_csv",
    "lupa_threshold",
    "full_period_cents",
    "per_visit_cents"
  ],
  "med-home-health-rap-noa-5day-audit": [
    "soc_date",
    "noa_date",
    "period_rate_cents"
  ],
  "med-hospice-cap-aggregate-calc": [
    "cap_amount_cents",
    "beneficiaries_csv"
  ],
  "med-icd10cm-placeholder-x-pad": [
    "codes"
  ],
  "med-icd10cm-poa-exempt-validator": [
    "rows"
  ],
  "med-icd10cm-syntax-dot-normalize": [
    "codes",
    "format"
  ],
  "med-icd10cm-to-icd9-gems-crosswalk": [
    "direction",
    "code",
    "records"
  ],
  "med-icd10cm-trimester-gest-week": [
    "codes"
  ],
  "med-inpatient-transfer-drg-math": [
    "discharge_status",
    "drg_payment_cents",
    "geometric_mean_los",
    "length_of_stay"
  ],
  "med-interpreter-vendor-invoice-tie": [
    "modality",
    "unit",
    "duration_minutes",
    "min_minutes",
    "rate_cents",
    "invoice_cents"
  ],
  "med-ipf-perdiem-ect-ed-adjust": [
    "base_rate_cents",
    "length_of_stay_days",
    "ed_admission",
    "comorbidity_bp",
    "ect_count",
    "ect_addon_cents"
  ],
  "med-iv-admixture-overfill-osmolarity": [
    "base_bag_ml",
    "additive_ml",
    "drug_mg",
    "solute_mosm"
  ],
  "med-lockbox-era-cash-tieout": [
    "deposit_trace",
    "posted_trace",
    "bank_deposit_cents",
    "eft_835_cents",
    "check_cents",
    "card_batch_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-hipaa-roi-authorization-lint": [
    "elements"
  ],
  "med-hipaa-sanction-policy-log-audit": [
    "tickets"
  ],
  "med-hipaa-sra-risk-register-matrix": [
    "as_of",
    "assets"
  ],
  "med-hipaa-training-completion-roster": [
    "as_of",
    "staff"
  ],
  "med-hipaa-user-termination-deprov": [
    "users"
  ],
  "med-hipaa-workstation-encryption-tie": [
    "endpoints_csv",
    "patch_sla_days"
  ],
  "med-home-health-evv-gps-visit-audit": [
    "geofence_m",
    "visits_csv"
  ],
  "med-home-health-pdgm-lupa-calc": [
    "full_period_cents",
    "lupa_threshold",
    "per_visit_cents",
    "visits_csv"
  ],
  "med-home-health-rap-noa-5day-audit": [
    "noa_date",
    "period_rate_cents",
    "soc_date"
  ],
  "med-hospice-cap-aggregate-calc": [
    "beneficiaries_csv",
    "cap_amount_cents"
  ],
  "med-icd10cm-placeholder-x-pad": [
    "codes"
  ],
  "med-icd10cm-poa-exempt-validator": [
    "rows"
  ],
  "med-icd10cm-syntax-dot-normalize": [
    "codes",
    "format"
  ],
  "med-icd10cm-to-icd9-gems-crosswalk": [
    "code",
    "direction",
    "records"
  ],
  "med-icd10cm-trimester-gest-week": [
    "codes"
  ],
  "med-inpatient-transfer-drg-math": [
    "discharge_status",
    "drg_payment_cents",
    "geometric_mean_los",
    "length_of_stay"
  ],
  "med-interpreter-vendor-invoice-tie": [
    "duration_minutes",
    "invoice_cents",
    "min_minutes",
    "modality",
    "rate_cents",
    "unit"
  ],
  "med-ipf-perdiem-ect-ed-adjust": [
    "base_rate_cents",
    "comorbidity_bp",
    "ect_addon_cents",
    "ect_count",
    "ed_admission",
    "length_of_stay_days"
  ],
  "med-iv-admixture-overfill-osmolarity": [
    "additive_ml",
    "base_bag_ml",
    "drug_mg",
    "overfill_ml",
    "peripheral_limit_mosm_l",
    "solute_mosm"
  ],
  "med-lockbox-era-cash-tieout": [
    "bank_deposit_cents",
    "card_batch_cents",
    "check_cents",
    "deposit_trace",
    "eft_835_cents",
    "posted_trace"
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
    def fn_render_roi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "elements" not in d or d.get("elements") is None:
            return u.need(tid, ["elements"])
        els = d.get("elements")
        if not isinstance(els, list):
            return u.inv(tid, "bad_elements")
        req = ("info", "recipient", "purpose", "expire", "sig", "date", "revoke", "redisclose", "noncond")
        seen = set()
        for e in els:
            if not isinstance(e, str):
                return u.inv(tid, "bad_element_type")
            seen.add(e)
        for r in req:
            if r not in seen:
                return u.inv(tid, "incomplete_roi")
        return {"task_id": tid, "status": "valid", "required_present": 9, "complete": True}

    def fn_render_ticket(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "tickets" not in d or d.get("tickets") is None:
            return u.need(tid, ["tickets"])
        tickets = d.get("tickets")
        if not isinstance(tickets, list):
            return u.inv(tid, "bad_tickets")
        if len(tickets) == 0:
            return u.need(tid, ["tickets"])
        allowed = {"unintentional", "snooping", "misdirected_fax"}
        on_time = late = signed = unsigned = 0
        for t in tickets:
            if not isinstance(t, dict):
                return u.inv(tid, "bad_ticket")
            for k in ("id", "intake", "sla", "disp", "closed", "sign"):
                if k not in t or t.get(k) is None:
                    return u.inv(tid, "bad_ticket")
            if u.str_id(t.get("id"), cap=80) is None:
                return u.inv(tid, "bad_ticket_id")
            intake = u.parse_date(t.get("intake"))
            closed = u.parse_date(t.get("closed"))
            if intake is None or closed is None:
                return u.inv(tid, "bad_date")
            sla = u.int_in(t.get("sla"), 1, 365)
            if sla is None:
                return u.inv(tid, "bad_sla")
            disp = t.get("disp")
            if not isinstance(disp, str) or disp not in allowed:
                return u.inv(tid, "bad_disposition")
            sign = t.get("sign")
            if not isinstance(sign, bool):
                return u.inv(tid, "bad_sign")
            if closed < intake:
                return u.inv(tid, "bad_dates")
            if (closed - intake).days <= sla:
                on_time += 1
            else:
                late += 1
            if sign:
                signed += 1
            else:
                unsigned += 1
        return {"task_id": tid, "status": "valid", "on_time": on_time, "late": late, "signed": signed, "unsigned": unsigned}

    def fn_render_sra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("as_of", "assets") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        assets = d.get("assets")
        if not isinstance(assets, list):
            return u.inv(tid, "bad_assets")
        if len(assets) == 0:
            return u.need(tid, ["assets"])
        max_risk = high_count = overdue = 0
        for a in assets:
            if not isinstance(a, dict):
                return u.inv(tid, "bad_asset")
            for k in ("id", "l", "i", "owner", "due", "done"):
                if k not in a or a.get(k) is None:
                    return u.inv(tid, "bad_asset")
            if u.str_id(a.get("id"), cap=80) is None:
                return u.inv(tid, "bad_asset_id")
            l = u.int_in(a.get("l"), 1, 5)
            im = u.int_in(a.get("i"), 1, 5)
            if l is None or im is None:
                return u.inv(tid, "bad_score")
            owner = a.get("owner")
            if not isinstance(owner, str):
                return u.inv(tid, "bad_owner")
            due = u.parse_date(a.get("due"))
            if due is None:
                return u.inv(tid, "bad_date")
            done = a.get("done")
            if not isinstance(done, bool):
                return u.inv(tid, "bad_done")
            risk = l * im
            if risk > max_risk:
                max_risk = risk
            if risk >= 10:
                high_count += 1
                if len(owner.strip()) == 0:
                    return u.inv(tid, "missing_remediation")
            if (not done) and due < as_of:
                overdue += 1
        return {"task_id": tid, "status": "valid", "max_risk": max_risk, "high_count": high_count, "overdue": overdue}

    def fn_render_training(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("as_of", "staff") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        staff = d.get("staff")
        if not isinstance(staff, list):
            return u.inv(tid, "bad_staff")
        if len(staff) == 0:
            return u.need(tid, ["staff"])
        active = expired = new_overdue = compliant = 0
        for s in staff:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_staff_row")
            for k in ("id", "hire", "active"):
                if k not in s or s.get(k) is None:
                    return u.inv(tid, "bad_staff_row")
            if u.str_id(s.get("id"), cap=80) is None:
                return u.inv(tid, "bad_staff_id")
            hire = u.parse_date(s.get("hire"))
            if hire is None:
                return u.inv(tid, "bad_date")
            act = s.get("active")
            if not isinstance(act, bool):
                return u.inv(tid, "bad_active")
            done_raw = s.get("done")
            if done_raw is None or done_raw == "":
                done = None
            else:
                done = u.parse_date(done_raw)
                if done is None:
                    return u.inv(tid, "bad_date")
            if not act:
                continue
            active += 1
            if done is None:
                if (as_of - hire).days > 30:
                    new_overdue += 1
                else:
                    compliant += 1
            elif (as_of - done).days > 365:
                expired += 1
            else:
                compliant += 1
        return {"task_id": tid, "status": "valid", "active": active, "expired": expired, "new_overdue": new_overdue, "compliant": compliant}

    def fn_render_term(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "users" not in d or d.get("users") is None:
            return u.need(tid, ["users"])
        users = d.get("users")
        if not isinstance(users, list):
            return u.inv(tid, "bad_users")
        if len(users) == 0:
            return u.need(tid, ["users"])
        orphaned = lag_over = total = 0
        for x in users:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_user")
            for k in ("id", "term", "active"):
                if k not in x or x.get(k) is None:
                    return u.inv(tid, "bad_user")
            if u.str_id(x.get("id"), cap=80) is None:
                return u.inv(tid, "bad_user_id")
            term = u.parse_date(x.get("term"))
            if term is None:
                return u.inv(tid, "bad_date")
            act = x.get("active")
            if not isinstance(act, bool):
                return u.inv(tid, "bad_active")
            dis_raw = x.get("dis")
            if dis_raw is None or dis_raw == "":
                dis = None
            else:
                dis = u.parse_date(dis_raw)
                if dis is None:
                    return u.inv(tid, "bad_date")
            total += 1
            if act:
                orphaned += 1
            if dis is not None:
                if dis < term:
                    return u.inv(tid, "bad_dates")
                if (dis - term).days > 1:
                    lag_over += 1
        return {"task_id": tid, "status": "valid", "total": total, "orphaned": orphaned, "lag_over_24h": lag_over}

    RENDER_FNS = {
        "med-hipaa-roi-authorization-lint": fn_render_roi,
        "med-hipaa-sanction-policy-log-audit": fn_render_ticket,
        "med-hipaa-sra-risk-register-matrix": fn_render_sra,
        "med-hipaa-training-completion-roster": fn_render_training,
        "med-hipaa-user-termination-deprov": fn_render_term,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_hipaa(tid, d, u):
        req = ("endpoints_csv", "patch_sla_days")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for f in req:
            if f not in d or d.get(f) is None or d.get(f) == "":
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        raw = d.get("endpoints_csv")
        sla = u.int_in(d.get("patch_sla_days"), 0, 3650)
        if sla is None or not isinstance(raw, str):
            return u.inv(tid, "bad_input")
        rows = u.parse_csv(raw, ("device_id", "active", "encrypted", "autolock_min", "patch_days"))
        if rows is None:
            return u.inv(tid, "bad_input")
        active = enc_active = lock_ok = patch_ok = compliant = 0
        for r in rows:
            if not isinstance(r, list) or len(r) != 5:
                return u.inv(tid, "bad_input")
            dev = u.str_id(r[0])
            act = u.csv_bool(r[1])
            enc = u.csv_bool(r[2])
            lock = u.csv_int(r[3], 0, 1440)
            patch = u.csv_int(r[4], 0, 3650)
            if dev is None or act is None or enc is None or lock is None or patch is None:
                return u.inv(tid, "bad_input")
            if act:
                active += 1
                if enc:
                    enc_active += 1
                l_ok = lock <= 15
                p_ok = patch <= sla
                if l_ok:
                    lock_ok += 1
                if p_ok:
                    patch_ok += 1
                if enc and l_ok and p_ok:
                    compliant += 1
        if active == 0:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "active": active, "encrypted": enc_active,
                "lock_ok": lock_ok, "patch_ok": patch_ok, "compliant": compliant,
                "passed": compliant == active}

    def fn_render_evv(tid, d, u):
        from math import isqrt
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for f in ("visits_csv", "geofence_m"):
            if f not in d or d.get(f) is None or d.get(f) == "":
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        raw = d.get("visits_csv")
        radius = u.int_in(d.get("geofence_m"), 1, 100000)
        if radius is None or not isinstance(raw, str):
            return u.inv(tid, "bad_input")
        rows = u.parse_csv(raw, ("visit_id", "patient_id", "day", "start_min", "end_min",
                                 "lat_micro", "lon_micro", "home_lat_micro",
                                 "home_lon_micro", "billed_units"))
        if rows is None:
            return u.inv(tid, "bad_input")
        S = 1000000000
        PI = 3141592653

        def sin_s(x):
            x = x % (2 * PI)
            if x > PI:
                x -= 2 * PI
            if x > PI // 2:
                x = PI - x
            elif x < -(PI // 2):
                x = -PI - x
            term = x
            acc = x
            for k in range(1, 8):
                num = -(term * x * x)
                den = S * S * (2 * k) * (2 * k + 1)
                term = -(abs(num) // den) if num < 0 else num // den
                acc += term
            return acc

        def dist_m(lat1, lon1, lat2, lon2):
            dlat = (lat2 - lat1) * PI // 180000000
            dlon = (lon2 - lon1) * PI // 180000000
            sh = sin_s(dlat // 2)
            sl = sin_s(dlon // 2)
            c1 = sin_s(lat1 * PI // 180000000 + PI // 2)
            c2 = sin_s(lat2 * PI // 180000000 + PI // 2)
            a_s2 = sh * sh + ((c1 * c2 // S) * (sl * sl) // S)
            if a_s2 < 0:
                a_s2 = 0
            if a_s2 > S * S:
                a_s2 = S * S
            x = isqrt(a_s2)
            asin_s = x + ((x * x // S) * x // S) // 6
            return (2 * 6371000 * asin_s) // S

        geo_bad = unit_bad = 0
        spans = []
        for r in rows:
            if not isinstance(r, list) or len(r) != 10:
                return u.inv(tid, "bad_input")
            vid = u.str_id(r[0])
            pid = u.str_id(r[1])
            day = u.parse_date(r[2])
            st = u.csv_int(r[3], 0, 1439)
            en = u.csv_int(r[4], 1, 1440)
            lat = u.csv_int(r[5], -90000000, 90000000)
            lon = u.csv_int(r[6], -180000000, 180000000)
            hlat = u.csv_int(r[7], -90000000, 90000000)
            hlon = u.csv_int(r[8], -180000000, 180000000)
            billed = u.csv_int(r[9], 0, 96)
            if (vid is None or pid is None or day is None or st is None or en is None
                    or lat is None or lon is None or hlat is None or hlon is None
                    or billed is None or en <= st):
                return u.inv(tid, "bad_input")
            if dist_m(lat, lon, hlat, hlon) > radius:
                geo_bad += 1
            if billed != (en - st) // 15:
                unit_bad += 1
            spans.append((pid, day, st, en))
        overlaps = 0
        for i in range(len(spans)):
            for j in range(i + 1, len(spans)):
                a = spans[i]
                b = spans[j]
                if a[0] == b[0] and a[1] == b[1] and max(a[2], b[2]) < min(a[3], b[3]):
                    overlaps += 1
        return {"task_id": tid, "status": "valid", "visits": len(spans),
                "geofence_failures": geo_bad, "unit_mismatches": unit_bad,
                "overlap_pairs": overlaps, "passed": geo_bad == 0 and unit_bad == 0 and overlaps == 0}

    def fn_render_pdgm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for f in ("visits_csv", "lupa_threshold", "full_period_cents", "per_visit_cents"):
            if f not in d or d.get(f) is None or d.get(f) == "":
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        raw = d.get("visits_csv")
        thr = u.int_in(d.get("lupa_threshold"), 2, 6)
        full = u.int_in(d.get("full_period_cents"), 0, 1000000000)
        per = u.int_in(d.get("per_visit_cents"), 0, 1000000000)
        if thr is None or full is None or per is None or not isinstance(raw, str):
            return u.inv(tid, "bad_input")
        rows = u.parse_csv(raw, ("visit_id", "skilled", "visit_date"))
        if rows is None:
            return u.inv(tid, "bad_input")
        skilled = 0
        for r in rows:
            if not isinstance(r, list) or len(r) != 3:
                return u.inv(tid, "bad_input")
            vid = u.str_id(r[0])
            sk = u.csv_bool(r[1])
            day = u.parse_date(r[2])
            if vid is None or sk is None or day is None:
                return u.inv(tid, "bad_input")
            if sk:
                skilled += 1
        is_lupa = skilled < thr
        pay = skilled * per if is_lupa else full
        return {"task_id": tid, "status": "valid", "skilled_visits": skilled,
                "lupa": is_lupa, "payment_cents": pay}

    def fn_render_noa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for f in ("soc_date", "noa_date", "period_rate_cents"):
            if f not in d or d.get(f) is None or d.get(f) == "":
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        soc = u.parse_date(d.get("soc_date"))
        noa = u.parse_date(d.get("noa_date"))
        rate = u.int_in(d.get("period_rate_cents"), 0, 1000000000)
        if soc is None or noa is None or rate is None:
            return u.inv(tid, "bad_input")
        elapsed = (noa - soc).days
        if elapsed < 0:
            return u.inv(tid, "bad_input")
        late = elapsed - 5 if elapsed > 5 else 0
        eff = late if late <= 30 else 30
        penalty = u.div_he(rate * eff, 30)
        return {"task_id": tid, "status": "valid", "elapsed_days": elapsed,
                "timely": elapsed <= 5, "late_days": late,
                "penalty_cents": penalty, "payment_cents": rate - penalty}

    def fn_render_hospice(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for f in ("cap_amount_cents", "beneficiaries_csv"):
            if f not in d or d.get(f) is None or d.get(f) == "":
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        cap = u.int_in(d.get("cap_amount_cents"), 0, 1000000000)
        raw = d.get("beneficiaries_csv")
        if cap is None or not isinstance(raw, str):
            return u.inv(tid, "bad_input")
        rows = u.parse_csv(raw, ("beneficiary_id", "covered_days", "payments_cents"))
        if rows is None:
            return u.inv(tid, "bad_input")
        total = 0
        indiv = 0
        count = 0
        for r in rows:
            if not isinstance(r, list) or len(r) != 3:
                return u.inv(tid, "bad_input")
            bid = u.str_id(r[0])
            days = u.csv_int(r[1], 1, 366)
            pay = u.csv_int(r[2], 0, 1000000000)
            if bid is None or days is None or pay is None:
                return u.inv(tid, "bad_input")
            count += 1
            total += pay
            share = u.div_he(cap * days, 365)
            if pay > share:
                indiv += pay - share
        if count == 0:
            return u.inv(tid, "bad_input")
        aggregate = cap * count
        stream = total - aggregate if total > aggregate else 0
        return {"task_id": tid, "status": "valid", "beneficiaries": count,
                "aggregate_cap_cents": aggregate, "total_payments_cents": total,
                "streamlined_repay_cents": stream, "patient_repay_cents": indiv,
                "cap_exceeded": total > aggregate}

    RENDER_FNS = {
        "med-hipaa-workstation-encryption-tie": fn_render_hipaa,
        "med-home-health-evv-gps-visit-audit": fn_render_evv,
        "med-home-health-pdgm-lupa-calc": fn_render_pdgm,
        "med-home-health-rap-noa-5day-audit": fn_render_noa,
        "med-hospice-cap-aggregate-calc": fn_render_hospice,
    }

    _h1 = "device_id,active,encrypted,autolock_min,patch_days"

    _h2 = "visit_id,patient_id,day,start_min,end_min,lat_micro,lon_micro,home_lat_micro,home_lon_micro,billed_units"

    _h3 = "visit_id,skilled,visit_date"

    _h5 = "beneficiary_id,covered_days,payments_cents"
    return RENDER_FNS


def _init_b2():
    def render_x_pad(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid")
        if "codes" not in d or d["codes"] is None:
            return u.need(tid, ["codes"])
        raw = d["codes"]
        if type(raw) is not list or len(raw) < 1 or len(raw) > 50:
            return u.inv(tid, "invalid")
        out = []
        for item in raw:
            if type(item) is not str or len(item) == 0 or item != item.strip() or item != item.upper():
                return u.inv(tid, "invalid")
            if "." in item:
                if item.count(".") != 1 or item.index(".") != 3:
                    return u.inv(tid, "invalid")
                code = item.replace(".", "")
            else:
                code = item
            if len(code) < 3 or len(code) > 7:
                return u.inv(tid, "invalid")
            for ch in code:
                if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    return u.inv(tid, "invalid")
            if code[0] not in "STOM" or not ("0" <= code[1] <= "9") or not ("0" <= code[2] <= "9"):
                return u.inv(tid, "invalid")
            if len(code) < 7:
                code = code + "X" * (7 - len(code))
            out.append(code)
        return {"task_id": tid, "status": "valid", "codes": out, "count": len(out)}

    def render_poa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid")
        if "rows" not in d or d["rows"] is None:
            return u.need(tid, ["rows"])
        rows = d["rows"]
        if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "invalid")
        out = []
        exempt_count = 0
        for row in rows:
            if type(row) is not dict or "code" not in row or "poa" not in row:
                return u.inv(tid, "invalid")
            code = row["code"]
            poa = row["poa"]
            if type(code) is not str or type(poa) is not str:
                return u.inv(tid, "invalid")
            if len(code) == 0 or code != code.strip() or code != code.upper():
                return u.inv(tid, "invalid")
            if "." in code:
                if code.count(".") != 1 or code.index(".") != 3:
                    return u.inv(tid, "invalid")
                c = code.replace(".", "")
            else:
                c = code
            if len(c) < 3 or len(c) > 7 or c[0] == "U" or not ("A" <= c[0] <= "Z"):
                return u.inv(tid, "invalid")
            for ch in c:
                if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    return u.inv(tid, "invalid")
            if poa not in ("", "Y", "N", "U", "W", "1"):
                return u.inv(tid, "invalid")
            exempt = c[0] == "Z"
            if c[0] == "E" and len(c) >= 4 and ("0" <= c[1] <= "9") and ("0" <= c[2] <= "9") and ("0" <= c[3] <= "9"):
                if "800" <= c[1:4] <= "999":
                    exempt = True
            if exempt:
                if poa not in ("", "1"):
                    return u.inv(tid, "invalid")
                exempt_count += 1
            else:
                if poa not in ("Y", "N", "U", "W"):
                    return u.inv(tid, "invalid")
            out.append(c)
        return {"task_id": tid, "status": "valid", "codes": out, "exempt_count": exempt_count, "count": len(out)}

    def render_syntax(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid")
        miss = []
        if "codes" not in d or d["codes"] is None:
            miss.append("codes")
        if "format" not in d or d["format"] is None:
            miss.append("format")
        if miss:
            return u.need(tid, miss)
        codes = d["codes"]
        fmt = d["format"]
        if type(fmt) is not str or fmt not in ("dotted", "plain"):
            return u.inv(tid, "invalid")
        if type(codes) is not list or len(codes) < 1 or len(codes) > 50:
            return u.inv(tid, "invalid")
        out = []
        for item in codes:
            if type(item) is not str or len(item) == 0 or item != item.strip() or item != item.upper():
                return u.inv(tid, "invalid")
            if "." in item:
                if item.count(".") != 1 or item.index(".") != 3:
                    return u.inv(tid, "invalid")
                c = item.replace(".", "")
            else:
                c = item
            if len(c) < 3 or len(c) > 7:
                return u.inv(tid, "invalid")
            if not ("A" <= c[0] <= "T" or "V" <= c[0] <= "Z"):
                return u.inv(tid, "invalid")
            if not ("0" <= c[1] <= "9"):
                return u.inv(tid, "invalid")
            if not (("0" <= c[2] <= "9") or c[2] in ("A", "B")):
                return u.inv(tid, "invalid")
            for ch in c:
                if ch == "U" or not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    return u.inv(tid, "invalid")
            if fmt == "dotted" and len(c) > 3:
                out.append(c[:3] + "." + c[3:])
            else:
                out.append(c)
        return {"task_id": tid, "status": "valid", "codes": out, "count": len(out)}

    def render_gems(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid")
        miss = []
        for f in ("direction", "code", "records"):
            if f not in d or d[f] is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        direction, code, records = d["direction"], d["code"], d["records"]
        if type(direction) is not str or direction not in ("forward", "backward"):
            return u.inv(tid, "invalid")
        if type(code) is not str or len(code) == 0 or len(code) > 80:
            return u.inv(tid, "invalid")
        if type(records) is not list or len(records) < 1 or len(records) > 50:
            return u.inv(tid, "invalid")
        matches = []
        for r in records:
            if type(r) is not dict or "s" not in r or "t" not in r:
                return u.inv(tid, "invalid")
            s, t = r["s"], r["t"]
            if type(s) is not str or type(t) is not str or len(s) == 0 or len(t) == 0 or len(s) > 80 or len(t) > 80:
                return u.inv(tid, "invalid")
            a = r.get("a", False)
            c = r.get("c", False)
            k = r.get("k", 0)
            if type(a) is not bool or type(c) is not bool:
                return u.inv(tid, "invalid")
            if type(k) is not int or k < 0 or k > 99:
                return u.inv(tid, "invalid")
            if (direction == "forward" and s == code) or (direction == "backward" and t == code):
                matches.append((t if direction == "forward" else s, a, c, k))
        if len(matches) == 0:
            return u.inv(tid, "invalid")
        targets = sorted({m[0] for m in matches})
        exact = approximate = combination = cluster = False
        if len(targets) > 1 or len(matches) > 1:
            cluster = True
        else:
            a, c, k = matches[0][1], matches[0][2], matches[0][3]
            if a:
                approximate = True
            elif c:
                combination = True
            elif k > 0:
                cluster = True
            else:
                exact = True
        return {
            "task_id": tid, "status": "valid", "exact": exact, "approximate": approximate,
            "combination": combination, "cluster": cluster, "targets": targets, "count": len(targets),
        }

    def render_ob(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid")
        if "codes" not in d or d["codes"] is None:
            return u.need(tid, ["codes"])
        codes = d["codes"]
        if type(codes) is not list or len(codes) < 1 or len(codes) > 50:
            return u.inv(tid, "invalid")
        o_digits = []
        weeks_list = []
        for item in codes:
            if type(item) is not str or len(item) == 0 or item != item.strip() or item != item.upper():
                return u.inv(tid, "invalid")
            if "." in item:
                if item.count(".") != 1 or item.index(".") != 3:
                    return u.inv(tid, "invalid")
                c = item.replace(".", "")
            else:
                c = item
            if len(c) < 3 or len(c) > 7:
                return u.inv(tid, "invalid")
            for ch in c:
                if ch == "U" or not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    return u.inv(tid, "invalid")
            if len(c) >= 4 and c[:3] == "Z3A":
                if len(c) != 5 or not ("0" <= c[3] <= "9") or not ("0" <= c[4] <= "9"):
                    return u.inv(tid, "invalid")
                w = (ord(c[3]) - 48) * 10 + (ord(c[4]) - 48)
                if w < 0 or w > 42:
                    return u.inv(tid, "invalid")
                weeks_list.append(w)
            elif c[0] == "O":
                if len(c) < 4 or c[-1] not in "0123":
                    return u.inv(tid, "invalid")
                o_digits.append(c[-1])
        if len(o_digits) == 0 or len(weeks_list) == 0:
            return u.inv(tid, "invalid")
        if len(set(weeks_list)) != 1:
            return u.inv(tid, "invalid")
        weeks = weeks_list[0]
        if weeks < 14:
            expected = 1
        elif weeks < 28:
            expected = 2
        else:
            expected = 3
        want = "123"[expected - 1]
        for digit in o_digits:
            if digit != want:
                return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "trimester": expected, "weeks": weeks,
            "o_count": len(o_digits), "match": True,
        }

    RENDER_FNS = {
        "med-icd10cm-placeholder-x-pad": render_x_pad,
        "med-icd10cm-poa-exempt-validator": render_poa,
        "med-icd10cm-syntax-dot-normalize": render_syntax,
        "med-icd10cm-to-icd9-gems-crosswalk": render_gems,
        "med-icd10cm-trimester-gest-week": render_ob,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_transfer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [
            f
            for f in (
                "discharge_status",
                "drg_payment_cents",
                "geometric_mean_los",
                "length_of_stay",
            )
            if f not in d or d.get(f) is None
        ]
        if missing:
            return u.need(tid, missing)
        st = u.str_id(d.get("discharge_status"), 2)
        if st is None or len(st) != 2 or not all("0" <= c <= "9" for c in st):
            return u.inv(tid, "bad_discharge_status")
        drg = u.int_in(d.get("drg_payment_cents"), 0, 1000000000)
        gmlos = u.int_in(d.get("geometric_mean_los"), 1, 365)
        los = u.int_in(d.get("length_of_stay"), 1, 365)
        if drg is None or gmlos is None or los is None:
            return u.inv(tid, "bad_number")
        if st in ("02", "03", "05", "06", "62", "63", "65"):
            per_diem = u.div_he(drg, gmlos)
            raw = per_diem * (los + 1)
            capped = raw > drg
            payment = drg if capped else raw
            return {
                "task_id": tid,
                "status": "valid",
                "transfer_applies": True,
                "per_diem_cents": per_diem,
                "payment_cents": payment,
                "capped": capped,
            }
        return {
            "task_id": tid,
            "status": "valid",
            "transfer_applies": False,
            "per_diem_cents": 0,
            "payment_cents": drg,
            "capped": False,
        }

    def fn_render_interp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [
            f
            for f in (
                "modality",
                "unit",
                "duration_minutes",
                "min_minutes",
                "rate_cents",
                "invoice_cents",
            )
            if f not in d or d.get(f) is None
        ]
        if missing:
            return u.need(tid, missing)
        modality = u.str_id(d.get("modality"), 20)
        unit = u.str_id(d.get("unit"), 10)
        if modality is None or modality not in ("VRI", "OPI", "IN_PERSON"):
            return u.inv(tid, "bad_modality")
        if unit is None or unit not in ("MINUTE", "HOUR"):
            return u.inv(tid, "bad_unit")
        dur = u.int_in(d.get("duration_minutes"), 1, 1440)
        minimum = u.int_in(d.get("min_minutes"), 0, 1440)
        rate = u.int_in(d.get("rate_cents"), 1, 10000000)
        invoice = u.int_in(d.get("invoice_cents"), 0, 1000000000)
        if dur is None or minimum is None or rate is None or invoice is None:
            return u.inv(tid, "bad_number")
        billable = max(dur, minimum)
        if unit == "MINUTE":
            expected = billable * rate
        else:
            expected = u.div_he(billable * rate, 60)
        variance = invoice - expected
        return {
            "task_id": tid,
            "status": "valid",
            "billable_minutes": billable,
            "expected_cents": expected,
            "variance_cents": variance,
            "tied": variance == 0,
        }

    def fn_render_ipf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [
            f
            for f in (
                "base_rate_cents",
                "length_of_stay_days",
                "ed_admission",
                "comorbidity_bp",
                "ect_count",
                "ect_addon_cents",
            )
            if f not in d or d.get(f) is None
        ]
        if missing:
            return u.need(tid, missing)
        base = u.int_in(d.get("base_rate_cents"), 1, 1000000)
        days = u.int_in(d.get("length_of_stay_days"), 1, 365)
        ed = d.get("ed_admission")
        if type(ed) is not bool:
            return u.inv(tid, "bad_ed_flag")
        como = u.int_in(d.get("comorbidity_bp"), 10000, 20000)
        ect_count = u.int_in(d.get("ect_count"), 0, 100)
        ect_rate = u.int_in(d.get("ect_addon_cents"), 0, 1000000)
        if base is None or days is None or como is None or ect_count is None or ect_rate is None:
            return u.inv(tid, "bad_number")
        per_diem = 0
        for day in range(1, days + 1):
            if day == 1:
                factor = 11900 if ed else 10000
            elif day <= 5:
                factor = 10000
            elif day <= 10:
                factor = 9500
            elif day <= 15:
                factor = 9000
            elif day <= 22:
                factor = 8500
            else:
                factor = 8000
            per_diem += u.div_he(base * factor * como, 100000000)
        ect_total = ect_count * ect_rate
        return {
            "task_id": tid,
            "status": "valid",
            "per_diem_cents": per_diem,
            "ect_addon_cents": ect_total,
            "total_cents": per_diem + ect_total,
        }

    def fn_render_iv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [
            f
            for f in ("base_bag_ml", "additive_ml", "drug_mg", "solute_mosm")
            if f not in d or d.get(f) is None
        ]
        if missing:
            return u.need(tid, missing)
        base = u.int_in(d.get("base_bag_ml"), 1, 2000)
        add = u.int_in(d.get("additive_ml"), 0, 1000)
        drug = u.int_in(d.get("drug_mg"), 0, 100000)
        solute = u.int_in(d.get("solute_mosm"), 0, 100000)
        if base is None or add is None or drug is None or solute is None:
            return u.inv(tid, "bad_number")
        if "overfill_ml" in d and d.get("overfill_ml") is not None:
            overfill = u.int_in(d.get("overfill_ml"), 0, 500)
            if overfill is None:
                return u.inv(tid, "bad_overfill")
        else:
            overfill = 0
        if "peripheral_limit_mosm_l" in d and d.get("peripheral_limit_mosm_l") is not None:
            limit = u.int_in(d.get("peripheral_limit_mosm_l"), 100, 2000)
            if limit is None:
                return u.inv(tid, "bad_limit")
        else:
            limit = 900
        final_vol = base + add + overfill
        conc_milli = u.div_he(drug * 1000, final_vol)
        mosm_l = u.div_he(solute * 1000, final_vol)
        return {
            "task_id": tid,
            "status": "valid",
            "final_volume_ml": final_vol,
            "final_conc_mg_ml_milli": conc_milli,
            "solute_mosm_per_l": mosm_l,
            "peripheral_safe": mosm_l <= limit,
            "overfill_ml": overfill,
        }

    def fn_render_lockbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [
            f
            for f in (
                "deposit_trace",
                "posted_trace",
                "bank_deposit_cents",
                "eft_835_cents",
                "check_cents",
                "card_batch_cents",
            )
            if f not in d or d.get(f) is None
        ]
        if missing:
            return u.need(tid, missing)
        dep = u.str_id(d.get("deposit_trace"), 80)
        posted = u.str_id(d.get("posted_trace"), 80)
        if dep is None or posted is None or not dep or not posted:
            return u.inv(tid, "bad_trace")
        bank = u.int_in(d.get("bank_deposit_cents"), 0, 1000000000)
        eft = u.int_in(d.get("eft_835_cents"), 0, 1000000000)
        chk = u.int_in(d.get("check_cents"), 0, 1000000000)
        card = u.int_in(d.get("card_batch_cents"), 0, 1000000000)
        if bank is None or eft is None or chk is None or card is None:
            return u.inv(tid, "bad_number")
        trace_match = dep == posted
        posted_total = eft + chk + card
        variance = bank - posted_total
        return {
            "task_id": tid,
            "status": "valid",
            "trace_match": trace_match,
            "posted_total_cents": posted_total,
            "variance_cents": variance,
            "zero_variance": trace_match and variance == 0,
        }

    RENDER_FNS = {
        "med-inpatient-transfer-drg-math": fn_render_transfer,
        "med-interpreter-vendor-invoice-tie": fn_render_interp,
        "med-ipf-perdiem-ect-ed-adjust": fn_render_ipf,
        "med-iv-admixture-overfill-osmolarity": fn_render_iv,
        "med-lockbox-era-cash-tieout": fn_render_lockbox,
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
