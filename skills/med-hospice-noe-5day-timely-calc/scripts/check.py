#!/usr/bin/env python3
"""Clean-room independent verifier for med-hospice-noe-5day-timely-calc."""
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
    def fn_check_noe(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "payload_not_object")
        lacking = [k for k in ("hospice_start_date", "noe_receipt_date", "daily_rate_cents") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        s_dt = u.parse_date(d["hospice_start_date"])
        if s_dt is None:
            return u.inv(tid, "bad_start_date")
        r_dt = u.parse_date(d["noe_receipt_date"])
        if r_dt is None:
            return u.inv(tid, "bad_receipt_date")
        rate_c = u.int_in(d["daily_rate_cents"], 0, 10**9)
        if rate_c is None:
            return u.inv(tid, "bad_rate")
        lag = (r_dt - s_dt).days
        if lag < 0:
            return u.inv(tid, "receipt_before_start")
        pen_d = lag if lag > 5 else 0
        return {"task_id": tid, "status": "valid", "days_to_noe": lag, "timely": lag <= 5, "penalty_days": pen_d, "penalty_cents": pen_d * rate_c}

    def fn_check_rhc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "payload_not_object")
        specs = (
            ("prior_election_days", 0, 1000000, "bad_prior_days"),
            ("current_days", 1, 100000, "bad_current_days"),
            ("tier1_rate_cents", 0, 10**9, "bad_tier1_rate"),
            ("tier2_rate_cents", 0, 10**9, "bad_tier2_rate"),
            ("rn_minutes", 0, 1000000, "bad_rn_minutes"),
            ("sw_minutes", 0, 1000000, "bad_sw_minutes"),
            ("sia_rate_cents", 0, 10**9, "bad_sia_rate"),
        )
        lacking = [k for k, _, _, _ in specs if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        vals = {}
        for k, lo, hi, err in specs:
            v = u.int_in(d[k], lo, hi)
            if v is None:
                return u.inv(tid, err)
            vals[k] = v
        rem_t1 = max(0, 60 - vals["prior_election_days"])
        d_t1 = min(vals["current_days"], rem_t1)
        d_t2 = vals["current_days"] - d_t1
        rhc_c = d_t1 * vals["tier1_rate_cents"] + d_t2 * vals["tier2_rate_cents"]
        rn_u, sw_u = u.div_he(vals["rn_minutes"], 15), u.div_he(vals["sw_minutes"], 15)
        sia_u = rn_u + sw_u
        sia_c = sia_u * vals["sia_rate_cents"]
        return {
            "task_id": tid, "status": "valid", "tier1_days": d_t1, "tier2_days": d_t2,
            "rhc_cents": rhc_c, "rn_units": rn_u, "sw_units": sw_u,
            "sia_units": sia_u, "sia_cents": sia_c, "total_cents": rhc_c + sia_c,
        }

    def fn_check_census(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "payload_not_object")
        u_src = d.get("units")
        if u_src is None:
            return u.need(tid, ["units"])
        if type(u_src) is not list or not (1 <= len(u_src) <= 100):
            return u.inv(tid, "bad_units")
        req_k = ("unit_id", "midnight_prev", "admits", "discharges", "transfers_in", "transfers_out", "midnight_current")
        seen_ids: set[str] = set()
        cur_list, exp_list = [], []
        for rec in u_src:
            if type(rec) is not dict or any(rec.get(k) is None for k in req_k):
                return u.inv(tid, "bad_unit_item")
            uid = u.str_id(rec["unit_id"], cap=80)
            if uid is None:
                return u.inv(tid, "bad_unit_id")
            if uid in seen_ids:
                return u.inv(tid, "duplicate_unit_id")
            seen_ids.add(uid)
            nums = tuple(u.int_in(rec[k], 0, 1000000) for k in req_k[1:])
            if any(v is None for v in nums):
                return u.inv(tid, "bad_census_value")
            prev, adm, dis, tin, tout, cur = nums
            cur_list.append(cur)
            exp_list.append(prev + adm - dis + tin - tout)
        bad_n = sum(1 for c, e in zip(cur_list, exp_list) if c != e)
        return {
            "task_id": tid, "status": "valid", "balanced": bad_n == 0,
            "checked_units": len(cur_list), "mismatch_count": bad_n,
            "total_midnight_current": sum(cur_list), "total_expected_midnight": sum(exp_list),
        }

    def fn_check_fap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "payload_not_object")
        lacking = [k for k in ("application_date", "approval_date", "account_balance_cents", "payments") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        app_dt = u.parse_date(d["application_date"])
        if app_dt is None:
            return u.inv(tid, "bad_application_date")
        apr_dt = u.parse_date(d["approval_date"])
        if apr_dt is None:
            return u.inv(tid, "bad_approval_date")
        if apr_dt < app_dt:
            return u.inv(tid, "approval_before_application")
        bal_c = u.int_in(d["account_balance_cents"], 0, 10**12)
        if bal_c is None:
            return u.inv(tid, "bad_balance")
        p_src = d["payments"]
        if type(p_src) is not list or len(p_src) > 200:
            return u.inv(tid, "bad_payments")
        qual_amts = []
        hi_ord = app_dt.toordinal()
        lo_ord = hi_ord - 240
        for rec in p_src:
            if type(rec) is not dict or any(rec.get(k) is None for k in ("payment_date", "amount_cents", "self_pay")):
                return u.inv(tid, "bad_payment_item")
            p_dt = u.parse_date(rec["payment_date"])
            if p_dt is None:
                return u.inv(tid, "bad_payment_date")
            amt = u.int_in(rec["amount_cents"], 0, 10**12)
            if amt is None:
                return u.inv(tid, "bad_payment_amount")
            sp = rec["self_pay"]
            if type(sp) is not bool:
                return u.inv(tid, "bad_self_pay")
            if sp and lo_ord <= p_dt.toordinal() <= hi_ord:
                qual_amts.append(amt)
        return {
            "task_id": tid, "status": "valid", "lookback_days": 240,
            "qualifying_payment_count": len(qual_amts), "refund_cents": sum(qual_amts),
            "remaining_ar_writeoff_cents": bal_c,
        }

    def fn_check_agb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "payload_not_object")
        closed_pairs = []
        if d.get("claims") is not None:
            src = d["claims"]
            if type(src) is not list or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_claims")
            for rec in src:
                if type(rec) is not dict or any(rec.get(k) is None for k in ("closed", "gross_charge_cents", "allowed_cents")):
                    return u.inv(tid, "bad_claim_item")
                cl = rec["closed"]
                if type(cl) is not bool:
                    return u.inv(tid, "bad_closed")
                gr = u.int_in(rec["gross_charge_cents"], 0, 10**12)
                if gr is None:
                    return u.inv(tid, "bad_gross_cents")
                al = u.int_in(rec["allowed_cents"], 0, 10**12)
                if al is None:
                    return u.inv(tid, "bad_allowed_cents")
                if al > gr:
                    return u.inv(tid, "allowed_exceeds_gross")
                if cl:
                    closed_pairs.append((gr, al))
        else:
            txt = d["claims_csv"]
            if type(txt) is not str:
                return u.inv(tid, "bad_claims_csv")
            tbl = u.parse_csv(txt, ("closed", "gross_charge_cents", "allowed_cents"), max_rows=50)
            if tbl is None or not (1 <= len(tbl) <= 50):
                return u.inv(tid, "bad_claims_csv")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_claim_row")
                cl = u.csv_bool(row[0])
                if cl is None:
                    return u.inv(tid, "bad_closed")
                gr = u.csv_int(row[1], 0, 10**12)
                if gr is None:
                    return u.inv(tid, "bad_gross_cents")
                al = u.csv_int(row[2], 0, 10**12)
                if al is None:
                    return u.inv(tid, "bad_allowed_cents")
                if al > gr:
                    return u.inv(tid, "allowed_exceeds_gross")
                if cl:
                    closed_pairs.append((gr, al))
        sum_g = sum(g for g, _ in closed_pairs)
        sum_a = sum(a for _, a in closed_pairs)
        if sum_g <= 0:
            return u.inv(tid, "zero_gross")
        return {
            "task_id": tid, "status": "valid", "qualifying_claims": len(closed_pairs),
            "total_gross_charge_cents": sum_g, "total_allowed_cents": sum_a,
            "agb_pct_bps": u.div_he(sum_a * 10000, sum_g),
        }

    CHECK_FNS = {
        "med-hospice-noe-5day-timely-calc": fn_check_noe,
        "med-hospice-tiered-rhc-sia-calc": fn_check_rhc,
        "med-hospital-bed-board-census-tie": fn_check_census,
        "med-hospital-charity-100pct-retro": fn_check_fap,
        "med-hospital-charity-agb-lookback": fn_check_agb,
    }
    return CHECK_FNS


def _init_b1():
    def ck_dsh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("medicare_ssi_days", "medicare_days", "medicaid_nonmedicare_days", "total_days")
        miss = []
        for k in keys:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        vals = []
        for k in keys:
            v = u.int_in(d[k], 0, 100000000)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        s, m, n, t = vals
        if m <= 0 or t <= 0 or s > m or n > t:
            return u.inv(tid, "bad_input")
        total_num = s * t + n * m
        total_den = m * t
        bps = u.div_he(total_num * 10000, total_den)
        factor = 10000
        if bps > 1500:
            factor = u.div_he(bps * 10000, 1500)
        return {
            "task_id": tid,
            "status": "valid",
            "dpp_bps": bps,
            "meets_threshold": bps >= 1500,
            "dsh_factor_bps": factor,
        }

    def ck_mrf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        st = u.str_id(d["state"], 2)
        lc = u.str_id(d["license"], 40)
        if st is None or lc is None:
            return u.inv(tid, "bad_input")
        rows = []
        if d.get("items") is not None:
            arr = d["items"]
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            for row in arr:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                nums = []
                for k in ("gross", "disc", "neg", "dmin", "dmax"):
                    x = u.int_in(row.get(k), 0, 1000000000)
                    if x is None:
                        return u.inv(tid, "bad_input")
                    nums.append(x)
                ml = row.get("mods")
                if not isinstance(ml, list) or not ml:
                    return u.inv(tid, "bad_input")
                for z in ml:
                    if not isinstance(z, str) or u.str_id(z, 20) is None:
                        return u.inv(tid, "bad_input")
                fl = row.get("active")
                if not isinstance(fl, bool):
                    return u.inv(tid, "bad_input")
                rows.append((nums, fl))
        else:
            txt = d.get("items_csv")
            if not isinstance(txt, str):
                return u.inv(tid, "bad_input")
            tab = u.parse_csv(txt, ("gross", "disc", "neg", "dmin", "dmax", "mods", "active"), max_rows=50)
            if not isinstance(tab, list):
                return u.inv(tid, "bad_input")
            if not tab:
                return u.inv(tid, "bad_input")
            for r in tab:
                if not isinstance(r, list) or len(r) != 7:
                    return u.inv(tid, "bad_input")
                nums = []
                for cell in r[:5]:
                    x = u.csv_int(cell, 0, 1000000000)
                    if x is None:
                        return u.inv(tid, "bad_input")
                    nums.append(x)
                if not isinstance(r[5], str) or u.str_id(r[5], 40) is None:
                    return u.inv(tid, "bad_input")
                fl = u.csv_bool(r[6])
                if fl is None:
                    return u.inv(tid, "bad_input")
                rows.append((nums, fl))
        gross_total = 0
        act_total = 0
        for nums, fl in rows:
            g, disc, neg, lo, hi = nums
            if lo > hi or hi > g or neg > g or disc > g:
                return u.inv(tid, "bad_input")
            gross_total += g
            if fl:
                act_total += 1
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(rows),
            "active_count": act_total,
            "total_gross_cents": gross_total,
        }

    def ck_oncall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("sh", "wd", "wk", "hd", "ct")
        miss = sorted(k for k in keys if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        rates = []
        for k in ("wd", "wk", "hd", "ct"):
            v = u.int_in(d[k], 0, 1000000000)
            if v is None:
                return u.inv(tid, "bad_input")
            rates.append(v)
        wd, wk, hd, ct = rates
        sh = d["sh"]
        if not isinstance(sh, list) or not sh or len(sh) > 500:
            return u.inv(tid, "bad_input")
        hol = set()
        if d.get("ho") is not None:
            hl = d["ho"]
            if not isinstance(hl, list) or len(hl) > 500:
                return u.inv(tid, "bad_input")
            for x in hl:
                dt = u.parse_date(x)
                if dt is None:
                    return u.inv(tid, "bad_input")
                hol.add(dt)
        items = []
        for row in sh:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            k = u.str_id(row.get("k"), 40)
            s = u.parse_date(row.get("s"))
            e = u.parse_date(row.get("e"))
            p = row.get("p")
            if k is None or s is None or e is None or not isinstance(p, bool) or e < s:
                return u.inv(tid, "bad_input")
            items.append((k, s, e, p))
        for i, a in enumerate(items):
            for b in items[i + 1:]:
                if a[3] and b[3] and a[0] == b[0] and not (a[2] < b[1] or b[2] < a[1]):
                    return u.inv(tid, "bad_input")
        pay = 0
        cnt_wd = 0
        cnt_wk = 0
        cnt_hd = 0
        cnt_p = 0
        for k, s, e, p in items:
            if p:
                cnt_p += 1
            if s in hol:
                cnt_hd += 1
                pay += hd
            elif s.weekday() >= 5:
                cnt_wk += 1
                pay += wk
            else:
                cnt_wd += 1
                pay += wd
        diff = pay - ct
        return {
            "task_id": tid,
            "status": "valid",
            "payout_cents": pay,
            "delta_cents": diff,
            "matches": diff == 0,
            "weekday_count": cnt_wd,
            "weekend_count": cnt_wk,
            "holiday_count": cnt_hd,
            "primary_count": cnt_p,
        }

    def ck_coder(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in ("logs", "coder") if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        coder = u.str_id(d["coder"], 40)
        logs = d["logs"]
        if coder is None or not isinstance(logs, list) or not logs:
            return u.inv(tid, "bad_input")
        mins = 0
        charts = 0
        wsum = 0
        groups = {}
        for row in logs:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            c = u.str_id(row.get("c"), 40)
            t = u.str_id(row.get("t"), 20)
            m = u.int_in(row.get("m"), 0, 1440)
            w = u.int_in(row.get("w"), 0, 1000000)
            if c is None or t is None or m is None or w is None:
                return u.inv(tid, "bad_input")
            if c != coder or m <= 0 or t not in ("ip", "op"):
                return u.inv(tid, "bad_input")
            mins += m
            charts += 1
            wsum += w
            g = groups.get(t, [0, 0])
            g[0] += 1
            g[1] += m
            groups[t] = g
        cmi = u.div_he(wsum, charts)
        ip = 0
        op = 0
        if "ip" in groups and groups["ip"][1] > 0:
            ip = u.div_he(groups["ip"][0] * 6000, groups["ip"][1])
        if "op" in groups and groups["op"][1] > 0:
            op = u.div_he(groups["op"][0] * 6000, groups["op"][1])
        return {
            "task_id": tid,
            "status": "valid",
            "productive_minutes": mins,
            "charts": charts,
            "ip_cph_centi": ip,
            "op_cph_centi": op,
            "cmi_bps": cmi,
        }

    def ck_hhs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted(k for k in ("age", "dx") if k not in d or d[k] is None)
        if miss:
            return u.need(tid, miss)
        age = u.int_in(d["age"], 0, 120)
        dx = d["dx"]
        if age is None or not isinstance(dx, list) or not dx:
            return u.inv(tid, "bad_input")
        table = {
            "E11": (19, 3000, 2000, 1000),
            "I50": (85, 3500, 2500, 1500),
            "J44": (111, 2500, 1500, 1000),
            "N18": (134, 2000, 1000, 500),
        }
        if age <= 1:
            tier = "infant"
            col = 3
        elif age < 18:
            tier = "child"
            col = 2
        else:
            tier = "adult"
            col = 1
        hcc = {}
        for code in dx:
            if not isinstance(code, str) or u.str_id(code, 20) is None:
                return u.inv(tid, "bad_input")
            pref = code[:3].upper()
            if pref not in table:
                return u.inv(tid, "bad_input")
            row = table[pref]
            hcc[row[0]] = row[col]
        if 19 in hcc and 85 in hcc:
            hcc.pop(19)
        score = 0
        for v in hcc.values():
            score += v
        return {
            "task_id": tid,
            "status": "valid",
            "tier": tier,
            "active": len(hcc),
            "risk_bps": score,
        }

    CHECK_FNS = {
        "med-hospital-dsh-ucp-ssi-factor": ck_dsh,
        "med-hospital-mrf-45cfr180-lint": ck_mrf,
        "med-hospital-oncall-stipend-payroll": ck_oncall,
        "med-icd10-coder-productivity-rollup": ck_coder,
        "med-icd10-risk-adj-elixhauser-hhs": ck_hhs,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_7th(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        needed = ("seventh_char", "encounter_phase", "fracture_type")
        miss = [k for k in needed if k not in d]
        if miss:
            return u.need(tid, sorted(miss))
        ch, ph, fr = d["seventh_char"], d["encounter_phase"], d["fracture_type"]
        if not isinstance(ch, str) or len(ch) != 1 or ch not in set("ABCDEFGHJKMNPS"):
            return u.inv(tid, "bad_7th_char")
        if not isinstance(ph, str) or ph not in {"initial", "subsequent", "sequela"}:
            return u.inv(tid, "bad_phase")
        if not isinstance(fr, str) or fr not in {"open", "closed", "unspecified"}:
            return u.inv(tid, "bad_fracture")
        phase_chars = {"initial": set("ABC"), "subsequent": set("DEFGHJKMNP"), "sequela": {"S"}}
        if ch not in phase_chars[ph]:
            return u.inv(tid, "phase_mismatch")
        if fr == "open" and ch not in {"B", "E"}:
            return u.inv(tid, "fracture_mismatch")
        if fr == "closed" and ch not in {"A", "D"}:
            return u.inv(tid, "fracture_mismatch")
        return {"task_id": tid, "status": "valid", "phase_ok": True, "fracture_ok": True, "consistent": True}

    def fn_check_dm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("dx_codes", "med_status", "med_codes")
        absent = [f for f in fields if f not in d]
        if absent:
            return u.need(tid, sorted(absent))
        codes = d["dx_codes"]
        if not isinstance(codes, list) or len(codes) < 1 or len(codes) > 50:
            return u.inv(tid, "bad_dx_codes")
        for item in codes:
            if not isinstance(item, str) or len(item) < 1 or len(item) > 20:
                return u.inv(tid, "bad_dx_codes")
        status = d["med_status"]
        if not isinstance(status, str) or status not in {"insulin", "oral", "injectable", "none"}:
            return u.inv(tid, "bad_med_status")
        meds = d["med_codes"]
        if not isinstance(meds, list) or len(meds) > 50:
            return u.inv(tid, "bad_med_codes")
        for item in meds:
            if not isinstance(item, str) or item not in {"Z79.4", "Z79.84", "Z79.85"}:
                return u.inv(tid, "bad_med_code")
        e10 = any(x.startswith("E10") for x in codes)
        e11 = any(x.startswith("E11") for x in codes)
        e13 = any(x.startswith("E13") for x in codes)
        if e10 and e11:
            return u.inv(tid, "e10_e11_conflict")
        if not (e10 or e11 or e13):
            return u.inv(tid, "no_diabetes_code")
        required = {"insulin": "Z79.4", "oral": "Z79.84", "injectable": "Z79.85"}.get(status)
        if required is not None and required not in meds:
            return u.inv(tid, "missing_med_status_code")
        return {"task_id": tid, "status": "valid", "conflict": False, "med_status_ok": True, "code_count": len(codes)}

    def fn_check_ex1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [f for f in ("dx_codes", "excludes_pairs") if f not in d]
        if absent:
            return u.need(tid, sorted(absent))
        codes = d["dx_codes"]
        if not isinstance(codes, list) or len(codes) < 1 or len(codes) > 50:
            return u.inv(tid, "bad_dx_codes")
        for item in codes:
            if not isinstance(item, str) or len(item) < 1 or len(item) > 20:
                return u.inv(tid, "bad_dx_codes")
        rules = d["excludes_pairs"]
        if not isinstance(rules, list) or len(rules) > 100:
            return u.inv(tid, "bad_excludes_map")
        for rule in rules:
            if not isinstance(rule, dict) or "a" not in rule or "b" not in rule:
                return u.inv(tid, "bad_excludes_map")
            left, right = rule["a"], rule["b"]
            if not isinstance(left, str) or not isinstance(right, str):
                return u.inv(tid, "bad_excludes_map")
            if not (1 <= len(left) <= 20) or not (1 <= len(right) <= 20):
                return u.inv(tid, "bad_excludes_map")
        present = set(codes)
        for rule in rules:
            if rule["a"] in present and rule["b"] in present:
                return u.inv(tid, "excludes1_conflict")
        return {"task_id": tid, "status": "valid", "violations": 0, "pair_count": len(rules)}

    def fn_check_seq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [f for f in ("dx_codes", "seq_pairs") if f not in d]
        if absent:
            return u.need(tid, sorted(absent))
        codes = d["dx_codes"]
        if not isinstance(codes, list) or len(codes) < 1 or len(codes) > 50:
            return u.inv(tid, "bad_dx_codes")
        for item in codes:
            if not isinstance(item, str) or len(item) < 1 or len(item) > 20:
                return u.inv(tid, "bad_dx_codes")
        rules = d["seq_pairs"]
        if not isinstance(rules, list) or len(rules) > 100:
            return u.inv(tid, "bad_seq_map")
        for rule in rules:
            if not isinstance(rule, dict) or "first" not in rule or "after" not in rule:
                return u.inv(tid, "bad_seq_map")
            before, later = rule["first"], rule["after"]
            if not isinstance(before, str) or not isinstance(later, str):
                return u.inv(tid, "bad_seq_map")
            if not (1 <= len(before) <= 20) or not (1 <= len(later) <= 20):
                return u.inv(tid, "bad_seq_map")
        index = {}
        for idx in range(len(codes)):
            c = codes[idx]
            if c not in index:
                index[c] = idx
        for rule in rules:
            f = rule["first"]
            a = rule["after"]
            if f in index and a in index and index[f] >= index[a]:
                return u.inv(tid, "sequence_violation")
        return {"task_id": tid, "status": "valid", "out_of_order": 0, "pair_count": len(rules)}

    def fn_check_ext(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [f for f in ("dx_codes", "encounter_phase") if f not in d]
        if absent:
            return u.need(tid, sorted(absent))
        codes = d["dx_codes"]
        if not isinstance(codes, list) or len(codes) < 1 or len(codes) > 50:
            return u.inv(tid, "bad_dx_codes")
        for item in codes:
            if not isinstance(item, str) or len(item) < 1 or len(item) > 20:
                return u.inv(tid, "bad_dx_codes")
        phase = d["encounter_phase"]
        if not isinstance(phase, str) or phase not in {"initial", "subsequent", "sequela"}:
            return u.inv(tid, "bad_phase")
        if codes[0][0] in {"V", "W", "X", "Y"}:
            return u.inv(tid, "external_primary")
        count92 = sum(1 for c in codes if c.startswith("Y92"))
        count93 = sum(1 for c in codes if c.startswith("Y93"))
        if count92 > 1:
            return u.inv(tid, "duplicate_y92")
        if count93 > 1:
            return u.inv(tid, "duplicate_y93")
        expected = {"initial": "A", "subsequent": "D", "sequela": "S"}[phase]
        for c in codes:
            if c[0] in {"V", "W", "X", "Y"} and not c.startswith("Y92") and not c.startswith("Y93"):
                if c[-1] != expected:
                    return u.inv(tid, "encounter_mismatch")
        return {"task_id": tid, "status": "valid", "primary_ok": True, "y92_ok": True, "y93_ok": True, "encounter_ok": True}

    CHECK_FNS = {
        "med-icd10cm-7th-char-encounter-ext": fn_check_7th,
        "med-icd10cm-diabetes-combo-audit": fn_check_dm,
        "med-icd10cm-excludes1-pair-audit": fn_check_ex1,
        "med-icd10cm-excludes2-seq-order": fn_check_seq,
        "med-icd10cm-external-cause-seq": fn_check_ext,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_fy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_payload")
        need = []
        if "codes" not in d or d["codes"] is None:
            need.append("codes")
        if "dos" not in d or d["dos"] is None:
            need.append("dos")
        if need:
            return u.need(tid, need)
        raw = d["codes"]
        if type(raw) is not list or len(raw) < 1 or len(raw) > 50:
            return u.inv(tid, "invalid_codes")
        clean = []
        for item in raw:
            v = u.str_id(item, cap=16)
            if v is None:
                return u.inv(tid, "invalid_code_value")
            clean.append(v)
        day = u.parse_date(d["dos"])
        if day is None:
            return u.inv(tid, "invalid_dos")
        tbl = {
            "E11.9": (2016, 10, 1, None, None, None, 1),
            "E11.8": (2016, 10, 1, 2024, 10, 1, 1),
            "E11": (2016, 10, 1, None, None, None, 0),
            "R40.2": (2011, 10, 1, None, None, None, 0),
            "R40.20": (2011, 10, 1, None, None, None, 1),
            "Z00.00": (2016, 10, 1, None, None, None, 1),
            "Z00": (2016, 10, 1, None, None, None, 0),
            "F01.50": (2016, 10, 1, None, None, None, 1),
        }
        out = []
        for code in clean:
            rec = tbl.get(code)
            if rec is None:
                out.append(code + ":unknown")
                continue
            ey, em, ed, dy, dm, dd, bill = rec
            eff = u.parse_date("%04d-%02d-%02d" % (ey, em, ed))
            if day < eff:
                out.append(code + ":not_effective")
            elif dy is not None:
                dele = u.parse_date("%04d-%02d-%02d" % (dy, dm, dd))
                if day >= dele:
                    out.append(code + ":deleted")
            if bill == 0:
                out.append(code + ":nonbillable")
        out = sorted(set(out))
        return {"task_id": tid, "status": "valid", "flags": out, "flag_count": len(out)}

    def fn_check_bilateral(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_payload")
        if "codes" not in d or d["codes"] is None:
            return u.need(tid, ["codes"])
        raw = d["codes"]
        if type(raw) is not list or len(raw) == 0 or len(raw) > 60:
            return u.inv(tid, "invalid_codes")
        items = []
        for x in raw:
            s = u.str_id(x, cap=16)
            if s is None:
                return u.inv(tid, "invalid_code_value")
            items.append(s)
        buckets = {}
        for c in items:
            if len(c) > 2 and c[-1] in "123":
                k = c[:-1]
                if k not in buckets:
                    buckets[k] = []
                if c[-1] not in buckets[k]:
                    buckets[k].append(c[-1])
        res = []
        for k in sorted(buckets):
            got = buckets[k]
            if "3" in got:
                if "1" in got:
                    res.append(k + ":3+1")
                if "2" in got:
                    res.append(k + ":3+2")
        res.sort()
        return {"task_id": tid, "status": "valid", "conflicts": res, "conflict_count": len(res)}

    def fn_check_laterality(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_payload")
        need = []
        if "code" not in d or d["code"] is None:
            need.append("code")
        if "side" not in d or d["side"] is None:
            need.append("side")
        if need:
            return u.need(tid, need)
        code = u.str_id(d["code"], cap=16)
        if code is None:
            return u.inv(tid, "invalid_code")
        side = d["side"]
        if type(side) is not str:
            return u.inv(tid, "invalid_side")
        side = u.str_id(side, cap=16)
        valid_sides = ("left", "right", "bilateral", "unspecified")
        if side not in valid_sides:
            return u.inv(tid, "invalid_side")
        if len(code) < 3 or code[-1] not in "1239":
            return u.inv(tid, "invalid_laterality_code")
        names = {"1": "right", "2": "left", "3": "bilateral", "9": "unspecified"}
        final = code[-1]
        expect = names[final]
        probs = []
        if expect != side:
            probs.append("side_mismatch")
        if final == "9" and side != "unspecified":
            probs.append("unspecified_leak")
        probs.sort()
        return {"task_id": tid, "status": "valid", "digit": int(final), "matches": expect == side, "issues": probs}

    def fn_check_mce(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_payload")
        need = []
        for k in ("age", "sex", "codes"):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        age = u.int_in(d["age"], 0, 130)
        if age is None:
            return u.inv(tid, "invalid_age")
        sex = d["sex"]
        if type(sex) is not str:
            return u.inv(tid, "invalid_sex")
        sex = u.str_id(sex, cap=16)
        if sex not in ("male", "female"):
            return u.inv(tid, "invalid_sex")
        raw = d["codes"]
        if type(raw) is not list or len(raw) == 0 or len(raw) > 50:
            return u.inv(tid, "invalid_codes")
        items = []
        for x in raw:
            s = u.str_id(x, cap=16)
            if s is None:
                return u.inv(tid, "invalid_code_value")
            items.append(s)
        rules = [
            ("F90", 0, 17, ""),
            ("N40", 18, 999, "male"),
            ("N41", 18, 999, "male"),
            ("C61", 18, 999, "male"),
            ("N80", 18, 999, "female"),
            ("N81", 18, 999, "female"),
            ("Z34", 12, 55, "female"),
            ("Z3A", 12, 55, "female"),
            ("G30", 18, 999, ""),
            ("P", 0, 17, ""),
            ("O", 12, 55, "female"),
        ]
        problems = []
        for code in items:
            match = None
            for p, lo, hi, sx in rules:
                if code.startswith(p):
                    match = (lo, hi, sx)
                    break
            if match is None:
                continue
            lo, hi, sx = match
            if age < lo or age > hi:
                problems.append(code + ":age")
            if sx and sex != sx:
                problems.append(code + ":sex")
        problems = sorted(set(problems))
        return {"task_id": tid, "status": "valid", "issues": problems, "issue_count": len(problems)}

    def fn_check_neoplasm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_payload")
        need = []
        if "code" not in d or d["code"] is None:
            need.append("code")
        if "behavior" not in d or d["behavior"] is None:
            need.append("behavior")
        if need:
            return u.need(tid, need)
        code = u.str_id(d["code"], cap=16)
        if code is None:
            return u.inv(tid, "invalid_code")
        beh = d["behavior"]
        if type(beh) is not str:
            return u.inv(tid, "invalid_behavior")
        beh = u.str_id(beh, cap=8)
        if beh not in ("/0", "/1", "/2", "/3", "/6"):
            return u.inv(tid, "invalid_behavior")
        if len(code) < 3 or code[0] not in ("C", "D"):
            return u.inv(tid, "invalid_neoplasm_code")
        d0 = code[1]
        d1 = code[2]
        if d0 < "0" or d0 > "9" or d1 < "0" or d1 > "9":
            return u.inv(tid, "invalid_neoplasm_code")
        num = int(d0) * 10 + int(d1)
        if code[0] == "C":
            if 77 <= num <= 79:
                expected = "/6"
            elif 0 <= num <= 76 or 80 <= num <= 96:
                expected = "/3"
            else:
                return u.inv(tid, "invalid_neoplasm_code")
        else:
            if 0 <= num <= 9:
                expected = "/2"
            elif 10 <= num <= 36:
                expected = "/0"
            elif 37 <= num <= 49:
                expected = "/1"
            else:
                return u.inv(tid, "invalid_neoplasm_code")
        return {"task_id": tid, "status": "valid", "expected": expected, "matches": expected == beh, "behavior": beh}

    CHECK_FNS = {
        "med-icd10cm-fy-effective-window": fn_check_fy,
        "med-icd10cm-laterality-bilateral-dup": fn_check_bilateral,
        "med-icd10cm-laterality-digit-check": fn_check_laterality,
        "med-icd10cm-mce-age-sex-conflict": fn_check_mce,
        "med-icd10cm-neoplasm-behavior-table": fn_check_neoplasm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Hospice election start date vs Notice of Election (NOE) 5-day penalty calc": "med-hospice-noe-5day-timely-calc",
  "Hospice Routine Home Care days 1-60 vs 61+ & last-7-day SIA billing math": "med-hospice-tiered-rhc-sia-calc",
  "Hospital unit ADT midnight census reconciliation (admit/transfer/discharge)": "med-hospital-bed-board-census-tie",
  "Approved 501(r) charity application retroactive 240-day account refund calc": "med-hospital-charity-100pct-retro",
  "12-month Medicare/commercial allowed claims CSV to IRS 501(r) AGB % calc": "med-hospital-charity-agb-lookback",
  "CMS Medicare DSH SSI-ratio + Medicaid-fraction DPP % calculation audit": "med-hospital-dsh-ucp-ssi-factor",
  "Hospital price-transparency CMS 2.0 machine-readable JSON/CSV schema audit": "med-hospital-mrf-45cfr180-lint",
  "Physician/specialist ED on-call calendar shifts vs contract stipend payout": "med-hospital-oncall-stipend-payroll",
  "HIM inpatient/outpatient coding queue timestamps to charts/hr & CMI math": "med-icd10-coder-productivity-rollup",
  "ACA Marketplace HHS-HCC risk-adjustment edge-server ICD-10 mapping check": "med-icd10-risk-adj-elixhauser-hhs",
  "Injury/fracture ICD-10-CM 7th-char (A/D/S/B-R) vs encounter type audit": "med-icd10cm-7th-char-encounter-ext",
  "ICD-10-CM E08-E13 diabetes combination code & Z79.4 insulin pairing": "med-icd10cm-diabetes-combo-audit",
  "Claim ICD-10-CM diagnosis array vs CMS Excludes1 mutual-exclusion check": "med-icd10cm-excludes1-pair-audit",
  "ICD-10-CM 'Code first / Use additional code' sequencing order validator": "med-icd10cm-excludes2-seq-order",
  "Injury/trauma claims V00-Y99 external cause, activity & status sequencing": "med-icd10cm-external-cause-seq",
  "ICD-10-CM encounter diagnosis batch vs Oct-1 fiscal-year validity check": "med-icd10cm-fy-effective-window",
  "Claim diagnosis list bilateral code vs separate left+right code conflict": "med-icd10cm-laterality-bilateral-dup",
  "ICD-10-CM laterality code position vs explicit Left/Right/Bilateral tag": "med-icd10cm-laterality-digit-check",
  "ICD-10-CM diagnosis codes vs patient age & sex CMS MCE edit validator": "med-icd10cm-mce-age-sex-conflict",
  "Oncology registry ICD-10-CM C/D0-D4 codes vs morphology behavior table": "med-icd10cm-neoplasm-behavior-table"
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
