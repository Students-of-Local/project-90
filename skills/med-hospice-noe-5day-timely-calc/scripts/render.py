#!/usr/bin/env python3
"""Deterministic renderer for med-hospice-noe-5day-timely-calc."""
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
  "med-hospice-noe-5day-timely-calc": "med-hospice-noe-5day-timely-calc",
  "med-hospice-tiered-rhc-sia-calc": "med-hospice-tiered-rhc-sia-calc",
  "med-hospital-bed-board-census-tie": "med-hospital-bed-board-census-tie",
  "med-hospital-charity-100pct-retro": "med-hospital-charity-100pct-retro",
  "med-hospital-charity-agb-lookback": "med-hospital-charity-agb-lookback",
  "med-hospital-dsh-ucp-ssi-factor": "med-hospital-dsh-ucp-ssi-factor",
  "med-hospital-mrf-45cfr180-lint": "med-hospital-mrf-45cfr180-lint",
  "med-hospital-oncall-stipend-payroll": "med-hospital-oncall-stipend-payroll",
  "med-icd10-coder-productivity-rollup": "med-icd10-coder-productivity-rollup",
  "med-icd10-risk-adj-elixhauser-hhs": "med-icd10-risk-adj-elixhauser-hhs",
  "med-icd10cm-7th-char-encounter-ext": "med-icd10cm-7th-char-encounter-ext",
  "med-icd10cm-diabetes-combo-audit": "med-icd10cm-diabetes-combo-audit",
  "med-icd10cm-excludes1-pair-audit": "med-icd10cm-excludes1-pair-audit",
  "med-icd10cm-excludes2-seq-order": "med-icd10cm-excludes2-seq-order",
  "med-icd10cm-external-cause-seq": "med-icd10cm-external-cause-seq",
  "med-icd10cm-fy-effective-window": "med-icd10cm-fy-effective-window",
  "med-icd10cm-laterality-bilateral-dup": "med-icd10cm-laterality-bilateral-dup",
  "med-icd10cm-laterality-digit-check": "med-icd10cm-laterality-digit-check",
  "med-icd10cm-mce-age-sex-conflict": "med-icd10cm-mce-age-sex-conflict",
  "med-icd10cm-neoplasm-behavior-table": "med-icd10cm-neoplasm-behavior-table"
}
REQ_FIELDS = {
  "med-hospice-noe-5day-timely-calc": [
    "hospice_start_date",
    "noe_receipt_date",
    "daily_rate_cents"
  ],
  "med-hospice-tiered-rhc-sia-calc": [
    "prior_election_days",
    "current_days",
    "tier1_rate_cents",
    "tier2_rate_cents",
    "rn_minutes",
    "sw_minutes",
    "sia_rate_cents"
  ],
  "med-hospital-bed-board-census-tie": [
    "units"
  ],
  "med-hospital-charity-100pct-retro": [
    "application_date",
    "approval_date",
    "account_balance_cents",
    "payments"
  ],
  "med-hospital-charity-agb-lookback": [
    "claims"
  ],
  "med-hospital-dsh-ucp-ssi-factor": [
    "medicare_ssi_days",
    "medicare_days",
    "medicaid_nonmedicare_days",
    "total_days"
  ],
  "med-hospital-mrf-45cfr180-lint": [
    "state",
    "license",
    "items"
  ],
  "med-hospital-oncall-stipend-payroll": [
    "sh",
    "wd",
    "wk",
    "hd",
    "ct"
  ],
  "med-icd10-coder-productivity-rollup": [
    "logs",
    "coder"
  ],
  "med-icd10-risk-adj-elixhauser-hhs": [
    "age",
    "dx"
  ],
  "med-icd10cm-7th-char-encounter-ext": [
    "seventh_char",
    "encounter_phase",
    "fracture_type"
  ],
  "med-icd10cm-diabetes-combo-audit": [
    "dx_codes",
    "med_status",
    "med_codes"
  ],
  "med-icd10cm-excludes1-pair-audit": [
    "dx_codes",
    "excludes_pairs"
  ],
  "med-icd10cm-excludes2-seq-order": [
    "dx_codes",
    "seq_pairs"
  ],
  "med-icd10cm-external-cause-seq": [
    "dx_codes",
    "encounter_phase"
  ],
  "med-icd10cm-fy-effective-window": [
    "codes",
    "dos"
  ],
  "med-icd10cm-laterality-bilateral-dup": [
    "codes"
  ],
  "med-icd10cm-laterality-digit-check": [
    "code",
    "side"
  ],
  "med-icd10cm-mce-age-sex-conflict": [
    "age",
    "sex",
    "codes"
  ],
  "med-icd10cm-neoplasm-behavior-table": [
    "code",
    "behavior"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-hospice-noe-5day-timely-calc": [
    "daily_rate_cents",
    "hospice_start_date",
    "noe_receipt_date"
  ],
  "med-hospice-tiered-rhc-sia-calc": [
    "current_days",
    "prior_election_days",
    "rn_minutes",
    "sia_rate_cents",
    "sw_minutes",
    "tier1_rate_cents",
    "tier2_rate_cents"
  ],
  "med-hospital-bed-board-census-tie": [
    "units"
  ],
  "med-hospital-charity-100pct-retro": [
    "account_balance_cents",
    "application_date",
    "approval_date",
    "payments"
  ],
  "med-hospital-charity-agb-lookback": [
    "claims",
    "claims_csv"
  ],
  "med-hospital-dsh-ucp-ssi-factor": [
    "medicaid_nonmedicare_days",
    "medicare_days",
    "medicare_ssi_days",
    "total_days"
  ],
  "med-hospital-mrf-45cfr180-lint": [
    "items",
    "items_csv",
    "license",
    "state"
  ],
  "med-hospital-oncall-stipend-payroll": [
    "ct",
    "hd",
    "ho",
    "sh",
    "wd",
    "wk"
  ],
  "med-icd10-coder-productivity-rollup": [
    "coder",
    "logs"
  ],
  "med-icd10-risk-adj-elixhauser-hhs": [
    "age",
    "dx"
  ],
  "med-icd10cm-7th-char-encounter-ext": [
    "encounter_phase",
    "fracture_type",
    "seventh_char"
  ],
  "med-icd10cm-diabetes-combo-audit": [
    "dx_codes",
    "med_codes",
    "med_status"
  ],
  "med-icd10cm-excludes1-pair-audit": [
    "dx_codes",
    "excludes_pairs"
  ],
  "med-icd10cm-excludes2-seq-order": [
    "dx_codes",
    "seq_pairs"
  ],
  "med-icd10cm-external-cause-seq": [
    "dx_codes",
    "encounter_phase"
  ],
  "med-icd10cm-fy-effective-window": [
    "codes",
    "dos"
  ],
  "med-icd10cm-laterality-bilateral-dup": [
    "codes"
  ],
  "med-icd10cm-laterality-digit-check": [
    "code",
    "side"
  ],
  "med-icd10cm-mce-age-sex-conflict": [
    "age",
    "codes",
    "sex"
  ],
  "med-icd10cm-neoplasm-behavior-table": [
    "behavior",
    "code"
  ]
}.items()}
CSV_MODES = {
  "med-hospital-charity-agb-lookback": [
    "claims",
    "claims_csv"
  ],
  "med-hospital-mrf-45cfr180-lint": [
    "items",
    "items_csv"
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
        if payload.get(jf) is None and payload.get(cf) is None:
            miss.append(jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_noe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("hospice_start_date", "noe_receipt_date", "daily_rate_cents")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        sv = d.get("hospice_start_date")
        rv = d.get("noe_receipt_date")
        if not isinstance(sv, str):
            return u.inv(tid, "bad_start_date")
        if not isinstance(rv, str):
            return u.inv(tid, "bad_receipt_date")
        start = u.parse_date(sv)
        if start is None:
            return u.inv(tid, "bad_start_date")
        receipt = u.parse_date(rv)
        if receipt is None:
            return u.inv(tid, "bad_receipt_date")
        rate = u.int_in(d.get("daily_rate_cents"), 0, 1000000000)
        if rate is None:
            return u.inv(tid, "bad_rate")
        days = (receipt - start).days
        if days < 0:
            return u.inv(tid, "receipt_before_start")
        penalty_days = days if days > 5 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "days_to_noe": days,
            "timely": days <= 5,
            "penalty_days": penalty_days,
            "penalty_cents": penalty_days * rate,
        }

    def fn_render_rhc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = (
            "prior_election_days",
            "current_days",
            "tier1_rate_cents",
            "tier2_rate_cents",
            "rn_minutes",
            "sw_minutes",
            "sia_rate_cents",
        )
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        prior = u.int_in(d.get("prior_election_days"), 0, 1000000)
        if prior is None:
            return u.inv(tid, "bad_prior_days")
        cur = u.int_in(d.get("current_days"), 1, 100000)
        if cur is None:
            return u.inv(tid, "bad_current_days")
        r1 = u.int_in(d.get("tier1_rate_cents"), 0, 1000000000)
        if r1 is None:
            return u.inv(tid, "bad_tier1_rate")
        r2 = u.int_in(d.get("tier2_rate_cents"), 0, 1000000000)
        if r2 is None:
            return u.inv(tid, "bad_tier2_rate")
        rn = u.int_in(d.get("rn_minutes"), 0, 1000000)
        if rn is None:
            return u.inv(tid, "bad_rn_minutes")
        sw = u.int_in(d.get("sw_minutes"), 0, 1000000)
        if sw is None:
            return u.inv(tid, "bad_sw_minutes")
        sr = u.int_in(d.get("sia_rate_cents"), 0, 1000000000)
        if sr is None:
            return u.inv(tid, "bad_sia_rate")
        total = prior + cur
        old_t1 = prior if prior < 60 else 60
        new_t1 = total if total < 60 else 60
        t1_days = new_t1 - old_t1
        if t1_days < 0:
            t1_days = 0
        if t1_days > cur:
            t1_days = cur
        t2_days = cur - t1_days
        rhc = t1_days * r1 + t2_days * r2
        rn_units = u.div_he(rn, 15)
        sw_units = u.div_he(sw, 15)
        sia_units = rn_units + sw_units
        sia = sia_units * sr
        return {
            "task_id": tid,
            "status": "valid",
            "tier1_days": t1_days,
            "tier2_days": t2_days,
            "rhc_cents": rhc,
            "rn_units": rn_units,
            "sw_units": sw_units,
            "sia_units": sia_units,
            "sia_cents": sia,
            "total_cents": rhc + sia,
        }

    def fn_render_census(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        if "units" not in d or d.get("units") is None:
            return u.need(tid, ["units"])
        units = d.get("units")
        if not isinstance(units, list):
            return u.inv(tid, "bad_units")
        if len(units) == 0 or len(units) > 100:
            return u.inv(tid, "bad_units")
        checked = 0
        mism = 0
        total_cur = 0
        total_exp = 0
        seen = set()
        for item in units:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_unit_item")
            for k in (
                "unit_id",
                "midnight_prev",
                "admits",
                "discharges",
                "transfers_in",
                "transfers_out",
                "midnight_current",
            ):
                if k not in item or item.get(k) is None:
                    return u.inv(tid, "bad_unit_item")
            uid = u.str_id(item.get("unit_id"), cap=80)
            if uid is None:
                return u.inv(tid, "bad_unit_id")
            if not isinstance(uid, str):
                return u.inv(tid, "bad_unit_id")
            if uid in seen:
                return u.inv(tid, "duplicate_unit_id")
            seen.add(uid)
            prev = u.int_in(item.get("midnight_prev"), 0, 1000000)
            if prev is None:
                return u.inv(tid, "bad_census_value")
            adm = u.int_in(item.get("admits"), 0, 1000000)
            if adm is None:
                return u.inv(tid, "bad_census_value")
            dis = u.int_in(item.get("discharges"), 0, 1000000)
            if dis is None:
                return u.inv(tid, "bad_census_value")
            tin = u.int_in(item.get("transfers_in"), 0, 1000000)
            if tin is None:
                return u.inv(tid, "bad_census_value")
            tout = u.int_in(item.get("transfers_out"), 0, 1000000)
            if tout is None:
                return u.inv(tid, "bad_census_value")
            cur = u.int_in(item.get("midnight_current"), 0, 1000000)
            if cur is None:
                return u.inv(tid, "bad_census_value")
            exp = prev + adm - dis + tin - tout
            checked += 1
            total_cur += cur
            total_exp += exp
            if cur != exp:
                mism += 1
        return {
            "task_id": tid,
            "status": "valid",
            "balanced": mism == 0,
            "checked_units": checked,
            "mismatch_count": mism,
            "total_midnight_current": total_cur,
            "total_expected_midnight": total_exp,
        }

    def fn_render_fap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = (
            "application_date",
            "approval_date",
            "account_balance_cents",
            "payments",
        )
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        av = d.get("application_date")
        pv = d.get("approval_date")
        if not isinstance(av, str):
            return u.inv(tid, "bad_application_date")
        if not isinstance(pv, str):
            return u.inv(tid, "bad_approval_date")
        app = u.parse_date(av)
        if app is None:
            return u.inv(tid, "bad_application_date")
        apr = u.parse_date(pv)
        if apr is None:
            return u.inv(tid, "bad_approval_date")
        if apr < app:
            return u.inv(tid, "approval_before_application")
        balance = u.int_in(d.get("account_balance_cents"), 0, 1000000000000)
        if balance is None:
            return u.inv(tid, "bad_balance")
        payments = d.get("payments")
        if not isinstance(payments, list):
            return u.inv(tid, "bad_payments")
        if len(payments) > 200:
            return u.inv(tid, "bad_payments")
        lookback = app.toordinal() - 240
        app_ord = app.toordinal()
        refund = 0
        count = 0
        for item in payments:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_payment_item")
            for k in ("payment_date", "amount_cents", "self_pay"):
                if k not in item or item.get(k) is None:
                    return u.inv(tid, "bad_payment_item")
            pdv = item.get("payment_date")
            if not isinstance(pdv, str):
                return u.inv(tid, "bad_payment_date")
            pdate = u.parse_date(pdv)
            if pdate is None:
                return u.inv(tid, "bad_payment_date")
            amt = u.int_in(item.get("amount_cents"), 0, 1000000000000)
            if amt is None:
                return u.inv(tid, "bad_payment_amount")
            sp = item.get("self_pay")
            if not isinstance(sp, bool):
                return u.inv(tid, "bad_self_pay")
            po = pdate.toordinal()
            if sp and lookback <= po <= app_ord:
                refund += amt
                count += 1
        return {
            "task_id": tid,
            "status": "valid",
            "lookback_days": 240,
            "qualifying_payment_count": count,
            "refund_cents": refund,
            "remaining_ar_writeoff_cents": balance,
        }

    def fn_render_agb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        q = 0
        total_gross = 0
        total_allowed = 0
        if d.get("claims") is not None:
            claims = d.get("claims")
            if not isinstance(claims, list):
                return u.inv(tid, "bad_claims")
            if len(claims) == 0 or len(claims) > 50:
                return u.inv(tid, "bad_claims")
            for item in claims:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_claim_item")
                for k in ("closed", "gross_charge_cents", "allowed_cents"):
                    if k not in item or item.get(k) is None:
                        return u.inv(tid, "bad_claim_item")
                closed = item.get("closed")
                if not isinstance(closed, bool):
                    return u.inv(tid, "bad_closed")
                gross = u.int_in(item.get("gross_charge_cents"), 0, 1000000000000)
                if gross is None:
                    return u.inv(tid, "bad_gross_cents")
                allowed = u.int_in(item.get("allowed_cents"), 0, 1000000000000)
                if allowed is None:
                    return u.inv(tid, "bad_allowed_cents")
                if allowed > gross:
                    return u.inv(tid, "allowed_exceeds_gross")
                if closed:
                    q += 1
                    total_gross += gross
                    total_allowed += allowed
        else:
            raw = d.get("claims_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_claims_csv")
            rows = u.parse_csv(
                raw,
                ("closed", "gross_charge_cents", "allowed_cents"),
                max_rows=50,
            )
            if rows is None:
                return u.inv(tid, "bad_claims_csv")
            if len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "bad_claims_csv")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_claim_row")
                closed = u.csv_bool(row[0])
                if closed is None:
                    return u.inv(tid, "bad_closed")
                gross = u.csv_int(row[1], 0, 1000000000000)
                if gross is None:
                    return u.inv(tid, "bad_gross_cents")
                allowed = u.csv_int(row[2], 0, 1000000000000)
                if allowed is None:
                    return u.inv(tid, "bad_allowed_cents")
                if allowed > gross:
                    return u.inv(tid, "allowed_exceeds_gross")
                if closed:
                    q += 1
                    total_gross += gross
                    total_allowed += allowed
        if total_gross <= 0:
            return u.inv(tid, "zero_gross")
        bps = u.div_he(total_allowed * 10000, total_gross)
        return {
            "task_id": tid,
            "status": "valid",
            "qualifying_claims": q,
            "total_gross_charge_cents": total_gross,
            "total_allowed_cents": total_allowed,
            "agb_pct_bps": bps,
        }

    RENDER_FNS = {
        "med-hospice-noe-5day-timely-calc": fn_render_noe,
        "med-hospice-tiered-rhc-sia-calc": fn_render_rhc,
        "med-hospital-bed-board-census-tie": fn_render_census,
        "med-hospital-charity-100pct-retro": fn_render_fap,
        "med-hospital-charity-agb-lookback": fn_render_agb,
    }
    return RENDER_FNS


def _init_b1():
    def fn_dsh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("medicare_ssi_days", "medicare_days", "medicaid_nonmedicare_days", "total_days")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        s = u.int_in(d["medicare_ssi_days"], 0, 100000000)
        m = u.int_in(d["medicare_days"], 0, 100000000)
        n = u.int_in(d["medicaid_nonmedicare_days"], 0, 100000000)
        t = u.int_in(d["total_days"], 0, 100000000)
        if s is None or m is None or n is None or t is None:
            return u.inv(tid, "bad_input")
        if m <= 0 or t <= 0 or s > m or n > t:
            return u.inv(tid, "bad_input")
        num = s * t + n * m
        den = m * t
        dpp_bps = u.div_he(num * 10000, den)
        meets = dpp_bps >= 1500
        factor_bps = 10000 if dpp_bps <= 1500 else u.div_he(dpp_bps * 10000, 1500)
        return {
            "task_id": tid,
            "status": "valid",
            "dpp_bps": dpp_bps,
            "meets_threshold": meets,
            "dsh_factor_bps": factor_bps,
        }

    def fn_mrf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        state = u.str_id(d["state"], 2)
        lic = u.str_id(d["license"], 40)
        if state is None or lic is None:
            return u.inv(tid, "bad_input")
        rows = []
        if "items" in d and d.get("items") is not None:
            raw = d["items"]
            if not isinstance(raw, list):
                return u.inv(tid, "bad_input")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                vals = []
                for k in ("gross", "disc", "neg", "dmin", "dmax"):
                    v = u.int_in(it.get(k), 0, 1000000000)
                    if v is None:
                        return u.inv(tid, "bad_input")
                    vals.append(v)
                mods = it.get("mods")
                if not isinstance(mods, list) or len(mods) == 0:
                    return u.inv(tid, "bad_input")
                for x in mods:
                    if not isinstance(x, str) or u.str_id(x, 20) is None:
                        return u.inv(tid, "bad_input")
                act = it.get("active")
                if not isinstance(act, bool):
                    return u.inv(tid, "bad_input")
                rows.append((vals, act))
        else:
            raw = d.get("items_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("gross", "disc", "neg", "dmin", "dmax", "mods", "active"), max_rows=50)
            if not isinstance(parsed, list):
                return u.inv(tid, "bad_input")
            if len(parsed) == 0:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 7:
                    return u.inv(tid, "bad_input")
                vals = []
                for c in r[:5]:
                    v = u.csv_int(c, 0, 1000000000)
                    if v is None:
                        return u.inv(tid, "bad_input")
                    vals.append(v)
                if not isinstance(r[5], str) or u.str_id(r[5], 40) is None:
                    return u.inv(tid, "bad_input")
                act = u.csv_bool(r[6])
                if act is None:
                    return u.inv(tid, "bad_input")
                rows.append((vals, act))
        total_gross = 0
        active_count = 0
        for vals, act in rows:
            gross, disc, neg, dmin, dmax = vals
            if dmin > dmax or dmax > gross or neg > gross or disc > gross:
                return u.inv(tid, "bad_input")
            total_gross += gross
            if act:
                active_count += 1
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(rows),
            "active_count": active_count,
            "total_gross_cents": total_gross,
        }

    def fn_oncall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("sh", "wd", "wk", "hd", "ct")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        wd = u.int_in(d["wd"], 0, 1000000000)
        wk = u.int_in(d["wk"], 0, 1000000000)
        hd = u.int_in(d["hd"], 0, 1000000000)
        ct = u.int_in(d["ct"], 0, 1000000000)
        if wd is None or wk is None or hd is None or ct is None:
            return u.inv(tid, "bad_input")
        sh = d["sh"]
        if not isinstance(sh, list) or len(sh) == 0 or len(sh) > 500:
            return u.inv(tid, "bad_input")
        holidays = set()
        if "ho" in d and d.get("ho") is not None:
            ho = d["ho"]
            if not isinstance(ho, list) or len(ho) > 500:
                return u.inv(tid, "bad_input")
            for x in ho:
                dt = u.parse_date(x)
                if dt is None:
                    return u.inv(tid, "bad_input")
                holidays.add(dt)
        parsed = []
        for item in sh:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            k = u.str_id(item.get("k"), 40)
            s = u.parse_date(item.get("s"))
            e = u.parse_date(item.get("e"))
            p = item.get("p")
            if k is None or s is None or e is None or not isinstance(p, bool):
                return u.inv(tid, "bad_input")
            if e < s:
                return u.inv(tid, "bad_input")
            parsed.append((k, s, e, p))
        for i in range(len(parsed)):
            for j in range(i + 1, len(parsed)):
                a = parsed[i]
                b = parsed[j]
                if a[3] and b[3] and a[0] == b[0] and a[1] <= b[2] and b[1] <= a[2]:
                    return u.inv(tid, "bad_input")
        payout = 0
        wc = 0
        kc = 0
        hc = 0
        prim = 0
        for k, s, e, p in parsed:
            if p:
                prim += 1
            if s in holidays:
                hc += 1
                payout += hd
            elif s.weekday() >= 5:
                kc += 1
                payout += wk
            else:
                wc += 1
                payout += wd
        delta = payout - ct
        return {
            "task_id": tid,
            "status": "valid",
            "payout_cents": payout,
            "delta_cents": delta,
            "matches": delta == 0,
            "weekday_count": wc,
            "weekend_count": kc,
            "holiday_count": hc,
            "primary_count": prim,
        }

    def fn_coder(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("logs", "coder")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        coder = u.str_id(d["coder"], 40)
        logs = d["logs"]
        if coder is None or not isinstance(logs, list) or len(logs) == 0:
            return u.inv(tid, "bad_input")
        total_min = 0
        count = 0
        weight_sum = 0
        by_type = {}
        for item in logs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            c = u.str_id(item.get("c"), 40)
            t = u.str_id(item.get("t"), 20)
            m = u.int_in(item.get("m"), 0, 1440)
            w = u.int_in(item.get("w"), 0, 1000000)
            if c is None or t is None or m is None or w is None:
                return u.inv(tid, "bad_input")
            if c != coder or m <= 0 or t not in ("ip", "op"):
                return u.inv(tid, "bad_input")
            total_min += m
            count += 1
            weight_sum += w
            slot = by_type.get(t, [0, 0])
            slot[0] += 1
            slot[1] += m
            by_type[t] = slot
        cmi_bps = u.div_he(weight_sum, count)
        ip_cph = 0
        op_cph = 0
        if "ip" in by_type and by_type["ip"][1] > 0:
            ip_cph = u.div_he(by_type["ip"][0] * 6000, by_type["ip"][1])
        if "op" in by_type and by_type["op"][1] > 0:
            op_cph = u.div_he(by_type["op"][0] * 6000, by_type["op"][1])
        return {
            "task_id": tid,
            "status": "valid",
            "productive_minutes": total_min,
            "charts": count,
            "ip_cph_centi": ip_cph,
            "op_cph_centi": op_cph,
            "cmi_bps": cmi_bps,
        }

    def fn_hhs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("age", "dx")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        age = u.int_in(d["age"], 0, 120)
        dx = d["dx"]
        if age is None or not isinstance(dx, list) or len(dx) == 0:
            return u.inv(tid, "bad_input")
        tbl = {
            "E11": (19, 3000, 2000, 1000),
            "I50": (85, 3500, 2500, 1500),
            "J44": (111, 2500, 1500, 1000),
            "N18": (134, 2000, 1000, 500),
        }
        if age <= 1:
            tier = "infant"
            idx = 3
        elif age < 18:
            tier = "child"
            idx = 2
        else:
            tier = "adult"
            idx = 1
        active = {}
        for code in dx:
            if not isinstance(code, str) or u.str_id(code, 20) is None:
                return u.inv(tid, "bad_input")
            key = code[:3].upper()
            if key not in tbl:
                return u.inv(tid, "bad_input")
            entry = tbl[key]
            active[entry[0]] = entry[idx]
        if 85 in active and 19 in active:
            del active[19]
        risk = 0
        for v in active.values():
            risk += v
        return {
            "task_id": tid,
            "status": "valid",
            "tier": tier,
            "active": len(active),
            "risk_bps": risk,
        }

    RENDER_FNS = {
        "med-hospital-dsh-ucp-ssi-factor": fn_dsh,
        "med-hospital-mrf-45cfr180-lint": fn_mrf,
        "med-hospital-oncall-stipend-payroll": fn_oncall,
        "med-icd10-coder-productivity-rollup": fn_coder,
        "med-icd10-risk-adj-elixhauser-hhs": fn_hhs,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_7th(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("seventh_char", "encounter_phase", "fracture_type")
        missing = sorted([f for f in req if f not in d])
        if missing:
            return u.need(tid, missing)
        sc, ph, ft = d["seventh_char"], d["encounter_phase"], d["fracture_type"]
        if not isinstance(sc, str) or len(sc) != 1 or sc not in "ABCDEFGHJKMNPS":
            return u.inv(tid, "bad_7th_char")
        if not isinstance(ph, str) or ph not in ("initial", "subsequent", "sequela"):
            return u.inv(tid, "bad_phase")
        if not isinstance(ft, str) or ft not in ("open", "closed", "unspecified"):
            return u.inv(tid, "bad_fracture")
        groups = {"initial": "ABC", "subsequent": "DEFGHJKMNP", "sequela": "S"}
        if sc not in groups[ph]:
            return u.inv(tid, "phase_mismatch")
        if ft == "open" and sc not in "BE":
            return u.inv(tid, "fracture_mismatch")
        if ft == "closed" and sc not in "AD":
            return u.inv(tid, "fracture_mismatch")
        return {"task_id": tid, "status": "valid", "phase_ok": True, "fracture_ok": True, "consistent": True}

    def fn_render_dm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("dx_codes", "med_status", "med_codes")
        missing = sorted([f for f in req if f not in d])
        if missing:
            return u.need(tid, missing)
        dx = d["dx_codes"]
        if not isinstance(dx, list) or len(dx) == 0 or len(dx) > 50:
            return u.inv(tid, "bad_dx_codes")
        for c in dx:
            if not isinstance(c, str) or len(c) == 0 or len(c) > 20:
                return u.inv(tid, "bad_dx_codes")
        ms = d["med_status"]
        if not isinstance(ms, str) or ms not in ("insulin", "oral", "injectable", "none"):
            return u.inv(tid, "bad_med_status")
        mc = d["med_codes"]
        if not isinstance(mc, list) or len(mc) > 50:
            return u.inv(tid, "bad_med_codes")
        allowed = {"Z79.4", "Z79.84", "Z79.85"}
        for c in mc:
            if not isinstance(c, str) or c not in allowed:
                return u.inv(tid, "bad_med_code")
        has10 = has11 = has13 = False
        for c in dx:
            if c.startswith("E10"):
                has10 = True
            elif c.startswith("E11"):
                has11 = True
            elif c.startswith("E13"):
                has13 = True
        if has10 and has11:
            return u.inv(tid, "e10_e11_conflict")
        if not (has10 or has11 or has13):
            return u.inv(tid, "no_diabetes_code")
        need = {"insulin": "Z79.4", "oral": "Z79.84", "injectable": "Z79.85"}.get(ms)
        if need is not None and need not in mc:
            return u.inv(tid, "missing_med_status_code")
        return {"task_id": tid, "status": "valid", "conflict": False, "med_status_ok": True, "code_count": len(dx)}

    def fn_render_ex1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("dx_codes", "excludes_pairs")
        missing = sorted([f for f in req if f not in d])
        if missing:
            return u.need(tid, missing)
        dx = d["dx_codes"]
        if not isinstance(dx, list) or len(dx) == 0 or len(dx) > 50:
            return u.inv(tid, "bad_dx_codes")
        for c in dx:
            if not isinstance(c, str) or len(c) == 0 or len(c) > 20:
                return u.inv(tid, "bad_dx_codes")
        pairs = d["excludes_pairs"]
        if not isinstance(pairs, list) or len(pairs) > 100:
            return u.inv(tid, "bad_excludes_map")
        for p in pairs:
            if not isinstance(p, dict) or "a" not in p or "b" not in p:
                return u.inv(tid, "bad_excludes_map")
            a, b = p["a"], p["b"]
            if not isinstance(a, str) or not isinstance(b, str):
                return u.inv(tid, "bad_excludes_map")
            if len(a) == 0 or len(b) == 0 or len(a) > 20 or len(b) > 20:
                return u.inv(tid, "bad_excludes_map")
        ds = set(dx)
        for p in pairs:
            if p["a"] in ds and p["b"] in ds:
                return u.inv(tid, "excludes1_conflict")
        return {"task_id": tid, "status": "valid", "violations": 0, "pair_count": len(pairs)}

    def fn_render_seq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("dx_codes", "seq_pairs")
        missing = sorted([f for f in req if f not in d])
        if missing:
            return u.need(tid, missing)
        dx = d["dx_codes"]
        if not isinstance(dx, list) or len(dx) == 0 or len(dx) > 50:
            return u.inv(tid, "bad_dx_codes")
        for c in dx:
            if not isinstance(c, str) or len(c) == 0 or len(c) > 20:
                return u.inv(tid, "bad_dx_codes")
        pairs = d["seq_pairs"]
        if not isinstance(pairs, list) or len(pairs) > 100:
            return u.inv(tid, "bad_seq_map")
        for p in pairs:
            if not isinstance(p, dict) or "first" not in p or "after" not in p:
                return u.inv(tid, "bad_seq_map")
            a, b = p["first"], p["after"]
            if not isinstance(a, str) or not isinstance(b, str):
                return u.inv(tid, "bad_seq_map")
            if len(a) == 0 or len(b) == 0 or len(a) > 20 or len(b) > 20:
                return u.inv(tid, "bad_seq_map")
        pos = {}
        for i, c in enumerate(dx):
            if c not in pos:
                pos[c] = i
        for p in pairs:
            if p["first"] in pos and p["after"] in pos and pos[p["first"]] >= pos[p["after"]]:
                return u.inv(tid, "sequence_violation")
        return {"task_id": tid, "status": "valid", "out_of_order": 0, "pair_count": len(pairs)}

    def fn_render_ext(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("dx_codes", "encounter_phase")
        missing = sorted([f for f in req if f not in d])
        if missing:
            return u.need(tid, missing)
        dx = d["dx_codes"]
        if not isinstance(dx, list) or len(dx) == 0 or len(dx) > 50:
            return u.inv(tid, "bad_dx_codes")
        for c in dx:
            if not isinstance(c, str) or len(c) == 0 or len(c) > 20:
                return u.inv(tid, "bad_dx_codes")
        ph = d["encounter_phase"]
        if not isinstance(ph, str) or ph not in ("initial", "subsequent", "sequela"):
            return u.inv(tid, "bad_phase")
        if dx[0][0] in "VWXY":
            return u.inv(tid, "external_primary")
        y92 = y93 = 0
        for c in dx:
            if c.startswith("Y92"):
                y92 += 1
            elif c.startswith("Y93"):
                y93 += 1
        if y92 > 1:
            return u.inv(tid, "duplicate_y92")
        if y93 > 1:
            return u.inv(tid, "duplicate_y93")
        want = {"initial": "A", "subsequent": "D", "sequela": "S"}[ph]
        for c in dx:
            if c[0] in "VWXY" and not c.startswith("Y92") and not c.startswith("Y93"):
                if c[-1] != want:
                    return u.inv(tid, "encounter_mismatch")
        return {"task_id": tid, "status": "valid", "primary_ok": True, "y92_ok": True, "y93_ok": True, "encounter_ok": True}

    RENDER_FNS = {
        "med-icd10cm-7th-char-encounter-ext": fn_render_7th,
        "med-icd10cm-diabetes-combo-audit": fn_render_dm,
        "med-icd10cm-excludes1-pair-audit": fn_render_ex1,
        "med-icd10cm-excludes2-seq-order": fn_render_seq,
        "med-icd10cm-external-cause-seq": fn_render_ext,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_fy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        miss = [k for k in ("codes", "dos") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        codes = d.get("codes")
        if not isinstance(codes, list) or len(codes) == 0 or len(codes) > 50:
            return u.inv(tid, "invalid_codes")
        vals = []
        for x in codes:
            s = u.str_id(x, cap=16)
            if s is None:
                return u.inv(tid, "invalid_code_value")
            vals.append(s)
        dos = u.parse_date(d.get("dos"))
        if dos is None:
            return u.inv(tid, "invalid_dos")
        tab = {
            "E11.9": ("2016-10-01", None, 1),
            "E11.8": ("2016-10-01", "2024-10-01", 1),
            "E11": ("2016-10-01", None, 0),
            "R40.2": ("2011-10-01", None, 0),
            "R40.20": ("2011-10-01", None, 1),
            "Z00.00": ("2016-10-01", None, 1),
            "Z00": ("2016-10-01", None, 0),
            "F01.50": ("2016-10-01", None, 1),
        }
        flags = []
        for c in vals:
            row = tab.get(c)
            if row is None:
                flags.append(c + ":unknown")
                continue
            eff = u.parse_date(row[0])
            dele = u.parse_date(row[1]) if row[1] is not None else None
            if dos < eff:
                flags.append(c + ":not_effective")
            elif dele is not None and dos >= dele:
                flags.append(c + ":deleted")
            if row[2] == 0:
                flags.append(c + ":nonbillable")
        flags = sorted(set(flags))
        return {"task_id": tid, "status": "valid", "flags": flags, "flag_count": len(flags)}

    def fn_render_bilateral(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        if "codes" not in d or d["codes"] is None:
            return u.need(tid, ["codes"])
        codes = d["codes"]
        if not isinstance(codes, list) or len(codes) == 0 or len(codes) > 60:
            return u.inv(tid, "invalid_codes")
        vals = []
        for x in codes:
            s = u.str_id(x, cap=16)
            if s is None:
                return u.inv(tid, "invalid_code_value")
            vals.append(s)
        group = {}
        for c in vals:
            if len(c) >= 3 and c[-1] in ("1", "2", "3"):
                group.setdefault(c[:-1], set()).add(c[-1])
        bad = []
        for stem in sorted(group):
            ds = group[stem]
            if "3" in ds and "1" in ds:
                bad.append(stem + ":3+1")
            if "3" in ds and "2" in ds:
                bad.append(stem + ":3+2")
        bad = sorted(bad)
        return {"task_id": tid, "status": "valid", "conflicts": bad, "conflict_count": len(bad)}

    def fn_render_laterality(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        miss = [k for k in ("code", "side") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        code = u.str_id(d.get("code"), cap=16)
        if code is None:
            return u.inv(tid, "invalid_code")
        side = d.get("side")
        if not isinstance(side, str):
            return u.inv(tid, "invalid_side")
        side = u.str_id(side, cap=16)
        if side not in ("left", "right", "bilateral", "unspecified"):
            return u.inv(tid, "invalid_side")
        if len(code) < 3 or code[-1] not in ("1", "2", "3", "9"):
            return u.inv(tid, "invalid_laterality_code")
        digit = int(code[-1])
        exp = {1: "right", 2: "left", 3: "bilateral", 9: "unspecified"}[digit]
        issues = []
        if exp != side:
            issues.append("side_mismatch")
        if digit == 9 and side != "unspecified":
            issues.append("unspecified_leak")
        issues = sorted(issues)
        return {"task_id": tid, "status": "valid", "digit": digit, "matches": exp == side, "issues": issues}

    def fn_render_mce(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        miss = [k for k in ("age", "sex", "codes") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        age = u.int_in(d.get("age"), 0, 130)
        if age is None:
            return u.inv(tid, "invalid_age")
        sex = d.get("sex")
        if not isinstance(sex, str):
            return u.inv(tid, "invalid_sex")
        sex = u.str_id(sex, cap=16)
        if sex not in ("male", "female"):
            return u.inv(tid, "invalid_sex")
        codes = d.get("codes")
        if not isinstance(codes, list) or len(codes) == 0 or len(codes) > 50:
            return u.inv(tid, "invalid_codes")
        vals = []
        for x in codes:
            s = u.str_id(x, cap=16)
            if s is None:
                return u.inv(tid, "invalid_code_value")
            vals.append(s)
        tab = {
            "P": (0, 17, ""),
            "F90": (0, 17, ""),
            "O": (12, 55, "female"),
            "Z34": (12, 55, "female"),
            "Z3A": (12, 55, "female"),
            "N40": (18, 999, "male"),
            "N41": (18, 999, "male"),
            "C61": (18, 999, "male"),
            "N80": (18, 999, "female"),
            "N81": (18, 999, "female"),
            "G30": (18, 999, ""),
        }
        keys = sorted(tab.keys(), key=lambda p: (-len(p), p))
        issues = []
        for c in vals:
            rule = None
            for p in keys:
                if c.startswith(p):
                    rule = tab[p]
                    break
            if rule is None:
                continue
            lo, hi, req = rule
            if age < lo or age > hi:
                issues.append(c + ":age")
            if req != "" and sex != req:
                issues.append(c + ":sex")
        issues = sorted(set(issues))
        return {"task_id": tid, "status": "valid", "issues": issues, "issue_count": len(issues)}

    def fn_render_neoplasm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        miss = [k for k in ("code", "behavior") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        code = u.str_id(d.get("code"), cap=16)
        if code is None:
            return u.inv(tid, "invalid_code")
        beh = d.get("behavior")
        if not isinstance(beh, str):
            return u.inv(tid, "invalid_behavior")
        beh = u.str_id(beh, cap=8)
        if beh not in ("/0", "/1", "/2", "/3", "/6"):
            return u.inv(tid, "invalid_behavior")
        if len(code) < 3 or code[0] not in ("C", "D"):
            return u.inv(tid, "invalid_neoplasm_code")
        a = code[1]
        b = code[2]
        if a not in "0123456789" or b not in "0123456789":
            return u.inv(tid, "invalid_neoplasm_code")
        n = int(a + b)
        exp = ""
        if code[0] == "C":
            if 77 <= n <= 79:
                exp = "/6"
            elif n <= 76 or 80 <= n <= 96:
                exp = "/3"
            else:
                return u.inv(tid, "invalid_neoplasm_code")
        else:
            if n <= 9:
                exp = "/2"
            elif n <= 36:
                exp = "/0"
            elif n <= 49:
                exp = "/1"
            else:
                return u.inv(tid, "invalid_neoplasm_code")
        return {"task_id": tid, "status": "valid", "expected": exp, "matches": exp == beh, "behavior": beh}

    RENDER_FNS = {
        "med-icd10cm-fy-effective-window": fn_render_fy,
        "med-icd10cm-laterality-bilateral-dup": fn_render_bilateral,
        "med-icd10cm-laterality-digit-check": fn_render_laterality,
        "med-icd10cm-mce-age-sex-conflict": fn_render_mce,
        "med-icd10cm-neoplasm-behavior-table": fn_render_neoplasm,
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
