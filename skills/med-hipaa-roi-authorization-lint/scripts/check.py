#!/usr/bin/env python3
"""Clean-room independent verifier for med-hipaa-roi-authorization-lint."""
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
    def fn_check_roi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        el_src = d.get("elements")
        if el_src is None:
            return u.need(tid, ["elements"])
        if type(el_src) is not list:
            return u.inv(tid, "bad_elements")
        if any(type(x) is not str for x in el_src):
            return u.inv(tid, "bad_element_type")
        must = {"info", "recipient", "purpose", "expire", "sig", "date", "revoke", "redisclose", "noncond"}
        if not must.issubset(set(el_src)):
            return u.inv(tid, "incomplete_roi")
        return {"task_id": tid, "status": "valid", "required_present": 9, "complete": True}

    def fn_check_ticket(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        t_src = d.get("tickets")
        if t_src is None:
            return u.need(tid, ["tickets"])
        if type(t_src) is not list:
            return u.inv(tid, "bad_tickets")
        if not t_src:
            return u.need(tid, ["tickets"])
        valid_disp = {"unintentional", "snooping", "misdirected_fax"}
        parsed = []
        for rec in t_src:
            if type(rec) is not dict or any(rec.get(k) is None for k in ("id", "intake", "sla", "disp", "closed", "sign")):
                return u.inv(tid, "bad_ticket")
            if u.str_id(rec["id"], cap=80) is None:
                return u.inv(tid, "bad_ticket_id")
            d_in, d_cl = u.parse_date(rec["intake"]), u.parse_date(rec["closed"])
            if d_in is None or d_cl is None:
                return u.inv(tid, "bad_date")
            sla_d = u.int_in(rec["sla"], 1, 365)
            if sla_d is None:
                return u.inv(tid, "bad_sla")
            if type(rec["disp"]) is not str or rec["disp"] not in valid_disp:
                return u.inv(tid, "bad_disposition")
            if type(rec["sign"]) is not bool:
                return u.inv(tid, "bad_sign")
            if d_cl < d_in:
                return u.inv(tid, "bad_dates")
            parsed.append(((d_cl - d_in).days <= sla_d, rec["sign"]))
        n_on = sum(1 for ok_t, _ in parsed if ok_t)
        n_sg = sum(1 for _, sg in parsed if sg)
        return {"task_id": tid, "status": "valid", "on_time": n_on, "late": len(parsed) - n_on, "signed": n_sg, "unsigned": len(parsed) - n_sg}

    def fn_check_sra(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = [k for k in ("as_of", "assets") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        ref_dt = u.parse_date(d["as_of"])
        if ref_dt is None:
            return u.inv(tid, "bad_as_of")
        a_src = d["assets"]
        if type(a_src) is not list:
            return u.inv(tid, "bad_assets")
        if not a_src:
            return u.need(tid, ["assets"])
        risks = []
        od_cnt = 0
        for rec in a_src:
            if type(rec) is not dict or any(rec.get(k) is None for k in ("id", "l", "i", "owner", "due", "done")):
                return u.inv(tid, "bad_asset")
            if u.str_id(rec["id"], cap=80) is None:
                return u.inv(tid, "bad_asset_id")
            lv, iv = u.int_in(rec["l"], 1, 5), u.int_in(rec["i"], 1, 5)
            if lv is None or iv is None:
                return u.inv(tid, "bad_score")
            ow = rec["owner"]
            if type(ow) is not str:
                return u.inv(tid, "bad_owner")
            due_dt = u.parse_date(rec["due"])
            if due_dt is None:
                return u.inv(tid, "bad_date")
            dn = rec["done"]
            if type(dn) is not bool:
                return u.inv(tid, "bad_done")
            rk = lv * iv
            if rk >= 10 and not ow.strip():
                return u.inv(tid, "missing_remediation")
            risks.append(rk)
            if (not dn) and due_dt < ref_dt:
                od_cnt += 1
        return {"task_id": tid, "status": "valid", "max_risk": max(risks), "high_count": sum(1 for r in risks if r >= 10), "overdue": od_cnt}

    def fn_check_training(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = [k for k in ("as_of", "staff") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        ref_dt = u.parse_date(d["as_of"])
        if ref_dt is None:
            return u.inv(tid, "bad_as_of")
        st_src = d["staff"]
        if type(st_src) is not list:
            return u.inv(tid, "bad_staff")
        if not st_src:
            return u.need(tid, ["staff"])
        buckets = {"active": 0, "expired": 0, "new_overdue": 0, "compliant": 0}
        for rec in st_src:
            if type(rec) is not dict or any(rec.get(k) is None for k in ("id", "hire", "active")):
                return u.inv(tid, "bad_staff_row")
            if u.str_id(rec["id"], cap=80) is None:
                return u.inv(tid, "bad_staff_id")
            h_dt = u.parse_date(rec["hire"])
            if h_dt is None:
                return u.inv(tid, "bad_date")
            if type(rec["active"]) is not bool:
                return u.inv(tid, "bad_active")
            dn_raw = rec.get("done")
            dn_dt = None if (dn_raw is None or dn_raw == "") else u.parse_date(dn_raw)
            if dn_raw not in (None, "") and dn_dt is None:
                return u.inv(tid, "bad_date")
            if not rec["active"]:
                continue
            buckets["active"] += 1
            if dn_dt is None:
                buckets["new_overdue" if (ref_dt - h_dt).days > 30 else "compliant"] += 1
            else:
                buckets["expired" if (ref_dt - dn_dt).days > 365 else "compliant"] += 1
        return {"task_id": tid, "status": "valid", **buckets}

    def fn_check_term(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        u_src = d.get("users")
        if u_src is None:
            return u.need(tid, ["users"])
        if type(u_src) is not list:
            return u.inv(tid, "bad_users")
        if not u_src:
            return u.need(tid, ["users"])
        n_orph = n_lag = 0
        for rec in u_src:
            if type(rec) is not dict or any(rec.get(k) is None for k in ("id", "term", "active")):
                return u.inv(tid, "bad_user")
            if u.str_id(rec["id"], cap=80) is None:
                return u.inv(tid, "bad_user_id")
            t_dt = u.parse_date(rec["term"])
            if t_dt is None:
                return u.inv(tid, "bad_date")
            if type(rec["active"]) is not bool:
                return u.inv(tid, "bad_active")
            dis_raw = rec.get("dis")
            dis_dt = None if (dis_raw is None or dis_raw == "") else u.parse_date(dis_raw)
            if dis_raw not in (None, "") and dis_dt is None:
                return u.inv(tid, "bad_date")
            if rec["active"]:
                n_orph += 1
            if dis_dt is not None:
                if dis_dt < t_dt:
                    return u.inv(tid, "bad_dates")
                if (dis_dt - t_dt).days > 1:
                    n_lag += 1
        return {"task_id": tid, "status": "valid", "total": len(u_src), "orphaned": n_orph, "lag_over_24h": n_lag}

    CHECK_FNS = {
        "med-hipaa-roi-authorization-lint": fn_check_roi,
        "med-hipaa-sanction-policy-log-audit": fn_check_ticket,
        "med-hipaa-sra-risk-register-matrix": fn_check_sra,
        "med-hipaa-training-completion-roster": fn_check_training,
        "med-hipaa-user-termination-deprov": fn_check_term,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_hipaa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("endpoints_csv", "patch_sla_days"):
            if k not in d or d.get(k) is None or d.get(k) == "":
                need.append(k)
        if need:
            return u.need(tid, need)
        csv_text = d.get("endpoints_csv")
        limit = u.int_in(d.get("patch_sla_days"), 0, 3650)
        if limit is None or not isinstance(csv_text, str):
            return u.inv(tid, "bad_input")
        table = u.parse_csv(csv_text, ("device_id", "active", "encrypted", "autolock_min", "patch_days"))
        if table is None:
            return u.inv(tid, "bad_input")
        tot = encd = lok = pok = good = 0
        for row in table:
            if not isinstance(row, list) or len(row) != 5:
                return u.inv(tid, "bad_input")
            v0 = u.str_id(row[0])
            v1 = u.csv_bool(row[1])
            v2 = u.csv_bool(row[2])
            v3 = u.csv_int(row[3], 0, 1440)
            v4 = u.csv_int(row[4], 0, 3650)
            if v0 is None or v1 is None or v2 is None or v3 is None or v4 is None:
                return u.inv(tid, "bad_input")
            if v1:
                tot += 1
                encd += 1 if v2 else 0
                a = v3 <= 15
                b = v4 <= limit
                lok += 1 if a and v1 else 0
                pok += 1 if b and v1 else 0
                good += 1 if (v2 and a and b) else 0
        if tot == 0:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "active": tot, "encrypted": encd,
                "lock_ok": lok, "patch_ok": pok, "compliant": good, "passed": good == tot}

    def fn_check_evv(tid, d, u):
        from math import isqrt
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("visits_csv", "geofence_m"):
            if k not in d or d.get(k) is None or d.get(k) == "":
                need.append(k)
        if need:
            return u.need(tid, need)
        csv_text = d.get("visits_csv")
        lim = u.int_in(d.get("geofence_m"), 1, 100000)
        if lim is None or not isinstance(csv_text, str):
            return u.inv(tid, "bad_input")
        table = u.parse_csv(csv_text, ("visit_id", "patient_id", "day", "start_min", "end_min",
                                       "lat_micro", "lon_micro", "home_lat_micro",
                                       "home_lon_micro", "billed_units"))
        if table is None:
            return u.inv(tid, "bad_input")
        SC = 1000000000
        P = 3141592653

        def sfix(v):
            v = v % (2 * P)
            if v > P:
                v -= 2 * P
            if v > P // 2:
                v = P - v
            elif v < -(P // 2):
                v = -P - v
            t = v
            out = v
            for n in range(1, 8):
                num = -(t * v * v)
                den = SC * SC * (2 * n) * (2 * n + 1)
                t = -(abs(num) // den) if num < 0 else num // den
                out += t
            return out

        def meters(la1, lo1, la2, lo2):
            dp = (la2 - la1) * P // 180000000
            dq = (lo2 - lo1) * P // 180000000
            h1 = sfix(dp // 2)
            h2 = sfix(dq // 2)
            k1 = sfix(la1 * P // 180000000 + P // 2)
            k2 = sfix(la2 * P // 180000000 + P // 2)
            z_s2 = h1 * h1 + ((k1 * k2 // SC) * (h2 * h2) // SC)
            if z_s2 < 0:
                z_s2 = 0
            if z_s2 > SC * SC:
                z_s2 = SC * SC
            q = isqrt(z_s2)
            ang = q + ((q * q // SC) * q // SC) // 6
            return (2 * 6371000 * ang) // SC

        gf = um = 0
        recs = []
        for r in table:
            if not isinstance(r, list) or len(r) != 10:
                return u.inv(tid, "bad_input")
            vid = u.str_id(r[0])
            pid = u.str_id(r[1])
            day = u.parse_date(r[2])
            st = u.csv_int(r[3], 0, 1439)
            en = u.csv_int(r[4], 1, 1440)
            la = u.csv_int(r[5], -90000000, 90000000)
            lo = u.csv_int(r[6], -180000000, 180000000)
            hla = u.csv_int(r[7], -90000000, 90000000)
            hlo = u.csv_int(r[8], -180000000, 180000000)
            bu = u.csv_int(r[9], 0, 96)
            if (vid is None or pid is None or day is None or st is None or en is None
                    or la is None or lo is None or hla is None or hlo is None
                    or bu is None or en <= st):
                return u.inv(tid, "bad_input")
            if meters(la, lo, hla, hlo) > lim:
                gf += 1
            if bu != (en - st) // 15:
                um += 1
            recs.append((pid, day, st, en))
        ov = 0
        for i, a in enumerate(recs):
            for b in recs[i + 1:]:
                if a[0] == b[0] and a[1] == b[1] and max(a[2], b[2]) < min(a[3], b[3]):
                    ov += 1
        return {"task_id": tid, "status": "valid", "visits": len(recs),
                "geofence_failures": gf, "unit_mismatches": um,
                "overlap_pairs": ov, "passed": gf == 0 and um == 0 and ov == 0}

    def fn_check_pdgm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("visits_csv", "lupa_threshold", "full_period_cents", "per_visit_cents"):
            if k not in d or d.get(k) is None or d.get(k) == "":
                need.append(k)
        if need:
            return u.need(tid, need)
        csv_text = d.get("visits_csv")
        limit = u.int_in(d.get("lupa_threshold"), 2, 6)
        whole = u.int_in(d.get("full_period_cents"), 0, 1000000000)
        each = u.int_in(d.get("per_visit_cents"), 0, 1000000000)
        if limit is None or whole is None or each is None or not isinstance(csv_text, str):
            return u.inv(tid, "bad_input")
        table = u.parse_csv(csv_text, ("visit_id", "skilled", "visit_date"))
        if table is None:
            return u.inv(tid, "bad_input")
        count = 0
        for row in table:
            if not isinstance(row, list) or len(row) != 3:
                return u.inv(tid, "bad_input")
            vid = u.str_id(row[0])
            sk = u.csv_bool(row[1])
            day = u.parse_date(row[2])
            if vid is None or sk is None or day is None:
                return u.inv(tid, "bad_input")
            count += 1 if sk else 0
        lupa_flag = count < limit
        pay = (count * each) if lupa_flag else whole
        return {"task_id": tid, "status": "valid", "skilled_visits": count,
                "lupa": lupa_flag, "payment_cents": pay}

    def fn_check_noa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("soc_date", "noa_date", "period_rate_cents"):
            if k not in d or d.get(k) is None or d.get(k) == "":
                need.append(k)
        if need:
            return u.need(tid, need)
        start = u.parse_date(d.get("soc_date"))
        accept = u.parse_date(d.get("noa_date"))
        amount = u.int_in(d.get("period_rate_cents"), 0, 1000000000)
        if start is None or accept is None or amount is None:
            return u.inv(tid, "bad_input")
        gap = (accept - start).days
        if gap < 0:
            return u.inv(tid, "bad_input")
        late = max(0, gap - 5)
        charged_days = 30 if late > 30 else late
        pen = u.div_he(amount * charged_days, 30)
        return {"task_id": tid, "status": "valid", "elapsed_days": gap,
                "timely": gap <= 5, "late_days": late,
                "penalty_cents": pen, "payment_cents": amount - pen}

    def fn_check_hospice(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("cap_amount_cents", "beneficiaries_csv"):
            if k not in d or d.get(k) is None or d.get(k) == "":
                need.append(k)
        if need:
            return u.need(tid, need)
        cap = u.int_in(d.get("cap_amount_cents"), 0, 1000000000)
        csv_text = d.get("beneficiaries_csv")
        if cap is None or not isinstance(csv_text, str):
            return u.inv(tid, "bad_input")
        table = u.parse_csv(csv_text, ("beneficiary_id", "covered_days", "payments_cents"))
        if table is None:
            return u.inv(tid, "bad_input")
        total = indiv = cnt = 0
        for row in table:
            if not isinstance(row, list) or len(row) != 3:
                return u.inv(tid, "bad_input")
            bid = u.str_id(row[0])
            days = u.csv_int(row[1], 1, 366)
            pay = u.csv_int(row[2], 0, 1000000000)
            if bid is None or days is None or pay is None:
                return u.inv(tid, "bad_input")
            cnt += 1
            total += pay
            allow = u.div_he(cap * days, 365)
            indiv += max(0, pay - allow)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        agg = cap * cnt
        stream = max(0, total - agg)
        return {"task_id": tid, "status": "valid", "beneficiaries": cnt,
                "aggregate_cap_cents": agg, "total_payments_cents": total,
                "streamlined_repay_cents": stream, "patient_repay_cents": indiv,
                "cap_exceeded": total > agg}

    CHECK_FNS = {
        "med-hipaa-workstation-encryption-tie": fn_check_hipaa,
        "med-home-health-evv-gps-visit-audit": fn_check_evv,
        "med-home-health-pdgm-lupa-calc": fn_check_pdgm,
        "med-home-health-rap-noa-5day-audit": fn_check_noa,
        "med-hospice-cap-aggregate-calc": fn_check_hospice,
    }

    _h1 = "device_id,active,encrypted,autolock_min,patch_days"

    _h2 = "visit_id,patient_id,day,start_min,end_min,lat_micro,lon_micro,home_lat_micro,home_lon_micro,billed_units"

    _h3 = "visit_id,skilled,visit_date"

    _h5 = "beneficiary_id,covered_days,payments_cents"
    return CHECK_FNS


def _init_b2():
    def check_x_pad(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid")
        if d.get("codes") is None:
            return u.need(tid, ["codes"])
        arr = d["codes"]
        if type(arr) is not list or len(arr) < 1 or len(arr) > 50:
            return u.inv(tid, "invalid")
        norm = []
        for v in arr:
            if type(v) is not str or len(v) == 0 or v != v.strip() or v != v.upper():
                return u.inv(tid, "invalid")
            if "." in v:
                if v.count(".") != 1 or v.index(".") != 3:
                    return u.inv(tid, "invalid")
                c = v.replace(".", "")
            else:
                c = v
            if len(c) < 3 or len(c) > 7:
                return u.inv(tid, "invalid")
            for ch in c:
                ok = ("A" <= ch <= "Z") or ("0" <= ch <= "9")
                if not ok:
                    return u.inv(tid, "invalid")
            if not (c[0] in "STOM" and "0" <= c[1] <= "9" and "0" <= c[2] <= "9"):
                return u.inv(tid, "invalid")
            if len(c) < 7:
                c = c + "X" * (7 - len(c))
            norm.append(c)
        return {"task_id": tid, "status": "valid", "codes": norm, "count": len(norm)}

    def check_poa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid")
        if d.get("rows") is None:
            return u.need(tid, ["rows"])
        rows = d["rows"]
        if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "invalid")
        codes = []
        ex = 0
        for r in rows:
            if type(r) is not dict or "code" not in r or "poa" not in r:
                return u.inv(tid, "invalid")
            code, poa = r["code"], r["poa"]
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
            if len(c) < 3 or len(c) > 7 or not ("A" <= c[0] <= "Z") or c[0] == "U":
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
                ex += 1
            elif poa not in ("Y", "N", "U", "W"):
                return u.inv(tid, "invalid")
            codes.append(c)
        return {"task_id": tid, "status": "valid", "codes": codes, "exempt_count": ex, "count": len(codes)}

    def check_syntax(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid")
        miss = []
        if d.get("codes") is None:
            miss.append("codes")
        if d.get("format") is None:
            miss.append("format")
        if miss:
            return u.need(tid, miss)
        codes, fmt = d["codes"], d["format"]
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

    def check_gems(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid")
        miss = []
        for f in ("direction", "code", "records"):
            if d.get(f) is None:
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

    def check_ob(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid")
        if d.get("codes") is None:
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

    CHECK_FNS = {
        "med-icd10cm-placeholder-x-pad": check_x_pad,
        "med-icd10cm-poa-exempt-validator": check_poa,
        "med-icd10cm-syntax-dot-normalize": check_syntax,
        "med-icd10cm-to-icd9-gems-crosswalk": check_gems,
        "med-icd10cm-trimester-gest-week": check_ob,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_transfer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = (
            "discharge_status",
            "drg_payment_cents",
            "geometric_mean_los",
            "length_of_stay",
        )
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        code = u.str_id(d.get("discharge_status"), 2)
        if code is None or len(code) != 2 or not all("0" <= x <= "9" for x in code):
            return u.inv(tid, "bad_discharge_status")
        full = u.int_in(d.get("drg_payment_cents"), 0, 1000000000)
        gm = u.int_in(d.get("geometric_mean_los"), 1, 365)
        stay = u.int_in(d.get("length_of_stay"), 1, 365)
        if full is None or gm is None or stay is None:
            return u.inv(tid, "bad_number")
        if code == "02" or code == "03" or code == "05" or code == "06" or code == "62" or code == "63" or code == "65":
            unit = u.div_he(full, gm)
            gross = unit * (stay + 1)
            cap = gross > full
            pay = full if cap else gross
            return {
                "task_id": tid,
                "status": "valid",
                "transfer_applies": True,
                "per_diem_cents": unit,
                "payment_cents": pay,
                "capped": cap,
            }
        return {
            "task_id": tid,
            "status": "valid",
            "transfer_applies": False,
            "per_diem_cents": 0,
            "payment_cents": full,
            "capped": False,
        }

    def fn_check_interp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = (
            "modality",
            "unit",
            "duration_minutes",
            "min_minutes",
            "rate_cents",
            "invoice_cents",
        )
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        mod = u.str_id(d.get("modality"), 20)
        unit = u.str_id(d.get("unit"), 10)
        if mod is None or (mod != "VRI" and mod != "OPI" and mod != "IN_PERSON"):
            return u.inv(tid, "bad_modality")
        if unit is None or (unit != "MINUTE" and unit != "HOUR"):
            return u.inv(tid, "bad_unit")
        dur = u.int_in(d.get("duration_minutes"), 1, 1440)
        minimum = u.int_in(d.get("min_minutes"), 0, 1440)
        rate = u.int_in(d.get("rate_cents"), 1, 10000000)
        invoice = u.int_in(d.get("invoice_cents"), 0, 1000000000)
        if dur is None or minimum is None or rate is None or invoice is None:
            return u.inv(tid, "bad_number")
        billable = dur if dur >= minimum else minimum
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

    def fn_check_ipf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = (
            "base_rate_cents",
            "length_of_stay_days",
            "ed_admission",
            "comorbidity_bp",
            "ect_count",
            "ect_addon_cents",
        )
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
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
        total_daily = 0
        for day in range(1, days + 1):
            if day == 1:
                bp = 11900 if ed else 10000
            elif day <= 5:
                bp = 10000
            elif day <= 10:
                bp = 9500
            elif day <= 15:
                bp = 9000
            elif day <= 22:
                bp = 8500
            else:
                bp = 8000
            total_daily += u.div_he(base * bp * como, 100000000)
        addon = ect_count * ect_rate
        return {
            "task_id": tid,
            "status": "valid",
            "per_diem_cents": total_daily,
            "ect_addon_cents": addon,
            "total_cents": total_daily + addon,
        }

    def fn_check_iv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("base_bag_ml", "additive_ml", "drug_mg", "solute_mosm")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        base = u.int_in(d.get("base_bag_ml"), 1, 2000)
        add = u.int_in(d.get("additive_ml"), 0, 1000)
        drug = u.int_in(d.get("drug_mg"), 0, 100000)
        solute = u.int_in(d.get("solute_mosm"), 0, 100000)
        if base is None or add is None or drug is None or solute is None:
            return u.inv(tid, "bad_number")
        overfill = 0
        if d.get("overfill_ml") is not None:
            overfill = u.int_in(d.get("overfill_ml"), 0, 500)
            if overfill is None:
                return u.inv(tid, "bad_overfill")
        limit = 900
        if d.get("peripheral_limit_mosm_l") is not None:
            limit = u.int_in(d.get("peripheral_limit_mosm_l"), 100, 2000)
            if limit is None:
                return u.inv(tid, "bad_limit")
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

    def fn_check_lockbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = (
            "deposit_trace",
            "posted_trace",
            "bank_deposit_cents",
            "eft_835_cents",
            "check_cents",
            "card_batch_cents",
        )
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        dep = u.str_id(d.get("deposit_trace"), 80)
        posted = u.str_id(d.get("posted_trace"), 80)
        if dep is None or posted is None or len(dep) == 0 or len(posted) == 0:
            return u.inv(tid, "bad_trace")
        bank = u.int_in(d.get("bank_deposit_cents"), 0, 1000000000)
        eft = u.int_in(d.get("eft_835_cents"), 0, 1000000000)
        chk = u.int_in(d.get("check_cents"), 0, 1000000000)
        card = u.int_in(d.get("card_batch_cents"), 0, 1000000000)
        if bank is None or eft is None or chk is None or card is None:
            return u.inv(tid, "bad_number")
        match = dep == posted
        total = eft + chk + card
        diff = bank - total
        return {
            "task_id": tid,
            "status": "valid",
            "trace_match": match,
            "posted_total_cents": total,
            "variance_cents": diff,
            "zero_variance": match and diff == 0,
        }

    CHECK_FNS = {
        "med-inpatient-transfer-drg-math": fn_check_transfer,
        "med-interpreter-vendor-invoice-tie": fn_check_interp,
        "med-ipf-perdiem-ect-ed-adjust": fn_check_ipf,
        "med-iv-admixture-overfill-osmolarity": fn_check_iv,
        "med-lockbox-era-cash-tieout": fn_check_lockbox,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "HIPAA 45 CFR 164.508 Release of Information (ROI) form field validator": "med-hipaa-roi-authorization-lint",
  "Privacy compliance investigation ticket log to SLA & closure tracking": "med-hipaa-sanction-policy-log-audit",
  "HIPAA Security Risk Analysis (45 CFR 164.308) asset likelihood x impact": "med-hipaa-sra-risk-register-matrix",
  "Active hospital/clinic staff roster vs annual HIPAA privacy/security LMS": "med-hipaa-training-completion-roster",
  "HR employee termination timestamps vs EHR/VPN account disablement audit": "med-hipaa-user-termination-deprov",
  "Clinical endpoint inventory (MDM/EDR) vs ePHI full-disk encryption audit": "med-hipaa-workstation-encryption-tie",
  "21st Century Cures EVV home-care clock-in/out GPS & service-code audit": "med-home-health-evv-gps-visit-audit",
  "Home Health 30-day PDGM period visits vs LUPA threshold payment calculator": "med-home-health-pdgm-lupa-calc",
  "Home health Notice of Admission (NOA) 5-calendar-day timely-filing calc": "med-home-health-rap-noa-5day-audit",
  "Annual CMS hospice aggregate cap (beneficiary count * statutory cap) math": "med-hospice-cap-aggregate-calc",
  "7th-character ICD-10-CM codes to mandatory 'X' placeholder padding lint": "med-icd10cm-placeholder-x-pad",
  "Inpatient diagnosis POA indicator (Y/N/U/W/1) vs CMS POA-exempt list": "med-icd10cm-poa-exempt-validator",
  "Mixed ICD-10-CM code list to strict syntax & dot-position normalizer": "med-icd10cm-syntax-dot-normalize",
  "Historical ICD-9-CM to ICD-10-CM CMS GEMs crosswalk resolver & flagger": "med-icd10cm-to-icd9-gems-crosswalk",
  "Obstetric O-chapter ICD-10-CM trimester digit vs Z3A gestational weeks": "med-icd10cm-trimester-gest-week",
  "Acute-to-PAC transfer DRG geometric mean LOS to per-diem proration cents": "med-inpatient-transfer-drg-math",
  "VRI/OPI/in-person medical interpreter session logs vs vendor invoice tie": "med-interpreter-vendor-invoice-tie",
  "Inpatient Psychiatric Facility (IPF) day 1-22 variable per-diem & ECT calc": "med-ipf-perdiem-ect-ed-adjust",
  "IV sterile admixture additive mL + base bag overfill to final mOsm/L & vol": "med-iv-admixture-overfill-osmolarity",
  "Daily bank lockbox deposit batches vs 835 ERA & POS cash posting log": "med-lockbox-era-cash-tieout"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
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
