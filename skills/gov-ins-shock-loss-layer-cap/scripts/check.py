#!/usr/bin/env python3
"""Clean-room independent verifier for gov-ins-shock-loss-layer-cap."""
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
  "gov-ins-shock-loss-layer-cap": "gov-ins-shock-loss-layer-cap",
  "gov-ins-sir-aggregate-erosion": "gov-ins-sir-aggregate-erosion",
  "gov-ins-siu-redflag-rule-score": "gov-ins-siu-redflag-rule-score",
  "gov-ins-sr22-bmc91x-filing-sla": "gov-ins-sr22-bmc91x-filing-sla",
  "gov-ins-stoploss-spec-agg-audit": "gov-ins-stoploss-spec-agg-audit",
  "gov-ins-surplus-lines-tax-stamp": "gov-ins-surplus-lines-tax-stamp",
  "gov-ins-totalloss-salvage-tax": "gov-ins-totalloss-salvage-tax",
  "gov-ins-treaty-qs-xol-cession": "gov-ins-treaty-qs-xol-cession",
  "gov-ins-triangle-ay-dev-build": "gov-ins-triangle-ay-dev-build",
  "gov-ins-trust-account-sweep-tie": "gov-ins-trust-account-sweep-tie",
  "gov-ins-uepr-daily-prorata-tie": "gov-ins-uepr-daily-prorata-tie",
  "gov-ins-um-uim-stacking-offset": "gov-ins-um-uim-stacking-offset",
  "gov-ins-umbrella-underlying-gap": "gov-ins-umbrella-underlying-gap",
  "gov-ins-wc-froi-osha-intake": "gov-ins-wc-froi-osha-intake",
  "gov-ins-wc-payroll-audit-trueup": "gov-ins-wc-payroll-audit-trueup",
  "workers-comp-emr-audit": "workers-comp-emr-audit"
}
REQ_FIELDS = {
  "gov-ins-shock-loss-layer-cap": [
    "claims"
  ],
  "gov-ins-sir-aggregate-erosion": [
    "payments",
    "per_occurrence_sir_cents",
    "aggregate_sir_cents"
  ],
  "gov-ins-siu-redflag-rule-score": [
    "bind_date",
    "loss_date",
    "policy_type",
    "loss_type",
    "prior_same_vin_claim"
  ],
  "gov-ins-sr22-bmc91x-filing-sla": [
    "filing_id",
    "filing_type",
    "status",
    "req_min_cents",
    "filed_cents"
  ],
  "gov-ins-stoploss-spec-agg-audit": [
    "claims",
    "spec_ded_cents",
    "agg_attach_cents"
  ],
  "gov-ins-surplus-lines-tax-stamp": [
    "id",
    "state",
    "premium",
    "tax_bps",
    "stamp_bps",
    "fee",
    "billed",
    "diligent"
  ],
  "gov-ins-totalloss-salvage-tax": [
    "id",
    "acv",
    "tax_bps",
    "title",
    "tag",
    "ded",
    "salvage"
  ],
  "gov-ins-treaty-qs-xol-cession": [
    "id",
    "qs_bps",
    "comm_bps",
    "ret",
    "lim"
  ],
  "gov-ins-triangle-ay-dev-build": [
    "id"
  ],
  "gov-ins-trust-account-sweep-tie": [
    "id",
    "cash",
    "payables",
    "retainers"
  ],
  "gov-ins-uepr-daily-prorata-tie": [
    "valuation_date"
  ],
  "gov-ins-um-uim-stacking-offset": [
    "vehicles",
    "veh_uim_cents",
    "bi_payout_cents",
    "rule",
    "stacked"
  ],
  "gov-ins-umbrella-underlying-gap": [
    "req_occ_cents",
    "req_agg_cents",
    "umb_expiry",
    "underlying"
  ],
  "gov-ins-wc-froi-osha-intake": [
    "report_text",
    "employer",
    "lost_days",
    "medical_treatment"
  ],
  "gov-ins-wc-payroll-audit-trueup": [
    "class_code",
    "rate_cents",
    "est_payroll_cents",
    "cap_cents"
  ],
  "workers-comp-emr-audit": [
    "emr_bp",
    "classes_csv"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-ins-shock-loss-layer-cap": [
    "basic_limit_cents",
    "claims",
    "claims_csv"
  ],
  "gov-ins-sir-aggregate-erosion": [
    "aggregate_sir_cents",
    "payments",
    "payments_csv",
    "per_occurrence_sir_cents"
  ],
  "gov-ins-siu-redflag-rule-score": [
    "bind_date",
    "limit_increase_date",
    "loss_date",
    "loss_type",
    "policy_type",
    "prior_same_vin_claim"
  ],
  "gov-ins-sr22-bmc91x-filing-sla": [
    "cancel_date",
    "filed_cents",
    "filing_id",
    "filing_type",
    "notice_date",
    "reinstated_date",
    "req_min_cents",
    "status"
  ],
  "gov-ins-stoploss-spec-agg-audit": [
    "agg_attach_cents",
    "claims",
    "claims_csv",
    "laser_ded_cents",
    "laser_member_ids",
    "spec_ded_cents"
  ],
  "gov-ins-surplus-lines-tax-stamp": [
    "billed",
    "diligent",
    "fee",
    "id",
    "premium",
    "stamp_bps",
    "state",
    "tax_bps"
  ],
  "gov-ins-totalloss-salvage-tax": [
    "acv",
    "ded",
    "id",
    "salvage",
    "tag",
    "tax_bps",
    "title"
  ],
  "gov-ins-treaty-qs-xol-cession": [
    "comm_bps",
    "id",
    "lim",
    "qs_bps",
    "records",
    "records_csv",
    "ret"
  ],
  "gov-ins-triangle-ay-dev-build": [
    "id",
    "tx",
    "tx_csv"
  ],
  "gov-ins-trust-account-sweep-tie": [
    "cash",
    "id",
    "payables",
    "retainers"
  ],
  "gov-ins-uepr-daily-prorata-tie": [
    "policies_csv",
    "policy_rows",
    "valuation_date"
  ],
  "gov-ins-um-uim-stacking-offset": [
    "bi_payout_cents",
    "rule",
    "stacked",
    "veh_uim_cents",
    "vehicles"
  ],
  "gov-ins-umbrella-underlying-gap": [
    "req_agg_cents",
    "req_occ_cents",
    "umb_expiry",
    "underlying"
  ],
  "gov-ins-wc-froi-osha-intake": [
    "employer",
    "lost_days",
    "medical_treatment",
    "report_text"
  ],
  "gov-ins-wc-payroll-audit-trueup": [
    "cap_cents",
    "class_code",
    "est_payroll_cents",
    "payroll_csv",
    "payroll_rows",
    "rate_cents"
  ],
  "workers-comp-emr-audit": [
    "classes_csv",
    "emr_bp",
    "expected_total_cents",
    "min_premium_cents",
    "rows"
  ]
}.items()}
CSV_MODES = {
  "gov-ins-shock-loss-layer-cap": [
    "claims",
    "claims_csv"
  ],
  "gov-ins-sir-aggregate-erosion": [
    "payments",
    "payments_csv"
  ],
  "gov-ins-stoploss-spec-agg-audit": [
    "claims",
    "claims_csv"
  ],
  "gov-ins-treaty-qs-xol-cession": [
    "records",
    "records_csv"
  ],
  "gov-ins-triangle-ay-dev-build": [
    "tx",
    "tx_csv"
  ],
  "gov-ins-uepr-daily-prorata-tie": [
    "policy_rows",
    "policies_csv"
  ],
  "gov-ins-wc-payroll-audit-trueup": [
    "payroll_rows",
    "payroll_csv"
  ],
  "workers-comp-emr-audit": [
    "rows",
    "classes_csv"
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
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_shock_loss_cap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if "basic_limit_cents" in d:
            lim = u.int_in(d.get("basic_limit_cents"), 1, 1000000000000)
            if lim is None:
                return u.inv(tid, "bad_limit")
        else:
            lim = 10000000
        vals = []
        csv_raw = d.get("claims_csv")
        if "claims_csv" in d and csv_raw is not None:
            if type(csv_raw) is not str:
                return u.inv(tid, "bad_claims")
            table = u.parse_csv(csv_raw, ("id", "loss_cents"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_claims")
            idx = 0
            while idx < len(table):
                r = table[idx]
                if type(r) not in (list, tuple) or len(r) != 2:
                    return u.inv(tid, "bad_claims")
                if u.str_id(r[0]) is None:
                    return u.inv(tid, "bad_claims")
                v = u.csv_int(r[1], 0, 1000000000000)
                if v is None:
                    return u.inv(tid, "bad_claims")
                vals.append(v)
                idx += 1
        elif "claims" in d and d.get("claims") is not None:
            arr = d.get("claims")
            if type(arr) is not list:
                return u.inv(tid, "bad_claims")
            for item in arr:
                if type(item) is not dict:
                    return u.inv(tid, "bad_claims")
                if u.str_id(item.get("id")) is None:
                    return u.inv(tid, "bad_claims")
                v = u.int_in(item.get("loss_cents"), 0, 1000000000000)
                if v is None:
                    return u.inv(tid, "bad_claims")
                vals.append(v)
        else:
            return u.need(tid, ["claims"])
        capped = [v if v <= lim else lim for v in vals]
        basic_sum = sum(capped)
        total_sum = sum(vals)
        return {
            "task_id": tid,
            "status": "valid",
            "claim_count": len(vals),
            "basic_limit_cents": lim,
            "basic_loss_cents": basic_sum,
            "excess_loss_cents": total_sum - basic_sum,
            "total_uncapped_loss_cents": total_sum,
            "split_balanced": basic_sum + (total_sum - basic_sum) == total_sum,
        }

    def fn_check_sir_erosion(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        miss = []
        if "per_occurrence_sir_cents" not in d:
            miss.append("per_occurrence_sir_cents")
        if "aggregate_sir_cents" not in d:
            miss.append("aggregate_sir_cents")
        csv_ok = "payments_csv" in d and d.get("payments_csv") is not None
        json_ok = "payments" in d and d.get("payments") is not None
        if not csv_ok and not json_ok:
            miss.append("payments")
        if miss:
            return u.need(tid, miss)
        po = u.int_in(d.get("per_occurrence_sir_cents"), 0, 1000000000000)
        ag = u.int_in(d.get("aggregate_sir_cents"), 0, 1000000000000)
        if po is None or ag is None:
            return u.inv(tid, "bad_sir")
        amounts = []
        if csv_ok:
            raw = d.get("payments_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_payments")
            table = u.parse_csv(raw, ("id", "paid_cents"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_payments")
            for r in table:
                if type(r) not in (list, tuple) or len(r) != 2:
                    return u.inv(tid, "bad_payments")
                if u.str_id(r[0]) is None:
                    return u.inv(tid, "bad_payments")
                v = u.csv_int(r[1], 0, 1000000000000)
                if v is None:
                    return u.inv(tid, "bad_payments")
                amounts.append(v)
        else:
            arr = d.get("payments")
            if type(arr) is not list:
                return u.inv(tid, "bad_payments")
            for item in arr:
                if type(item) is not dict:
                    return u.inv(tid, "bad_payments")
                if u.str_id(item.get("id")) is None:
                    return u.inv(tid, "bad_payments")
                v = u.int_in(item.get("paid_cents"), 0, 1000000000000)
                if v is None:
                    return u.inv(tid, "bad_payments")
                amounts.append(v)
        total = sum(amounts)
        kept = 0
        left = ag
        for amt in amounts:
            per_cap = min(amt, po)
            chunk = min(per_cap, left)
            kept += chunk
            left -= chunk
        return {
            "task_id": tid,
            "status": "valid",
            "payment_count": len(amounts),
            "per_occurrence_sir_cents": po,
            "aggregate_sir_cents": ag,
            "total_paid_cents": total,
            "retained_total_cents": kept,
            "carrier_excess_due_cents": total - kept,
            "aggregate_remaining_cents": left,
        }

    def fn_check_siu_redflag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        needed = ("bind_date", "loss_date", "policy_type", "loss_type", "prior_same_vin_claim")
        absent = [k for k in needed if k not in d]
        if absent:
            return u.need(tid, absent)
        bdate = u.parse_date(d.get("bind_date"))
        ldate = u.parse_date(d.get("loss_date"))
        if bdate is None or ldate is None:
            return u.inv(tid, "bad_date")
        ptype = d.get("policy_type")
        ltype = d.get("loss_type")
        if not (ptype == "commercial" or ptype == "personal"):
            return u.inv(tid, "bad_enum")
        if not (ltype == "fire" or ltype == "water" or ltype == "theft"):
            return u.inv(tid, "bad_enum")
        prior = d.get("prior_same_vin_claim")
        if type(prior) is not bool:
            return u.inv(tid, "bad_bool")
        inc = None
        if "limit_increase_date" in d and d.get("limit_increase_date") is not None and d.get("limit_increase_date") != "":
            inc = u.parse_date(d.get("limit_increase_date"))
            if inc is None:
                return u.inv(tid, "bad_date")
        hits = set()
        if 0 <= (ldate - bdate).days <= 29:
            hits.add("LOSS_WITHIN_30D_POST_BIND")
        if inc is not None and 0 <= (ldate - inc).days <= 60:
            hits.add("RECENT_LIMIT_INCREASE")
        if prior is True:
            hits.add("PRIOR_SAME_VIN_CLAIM")
        if ptype == "commercial" and ltype == "fire" and ldate.weekday() >= 5:
            hits.add("WEEKEND_COMMERCIAL_FIRE")
        ordered = sorted(hits)
        return {
            "task_id": tid,
            "status": "valid",
            "policy_type": ptype,
            "loss_type": ltype,
            "rules": ordered,
            "rule_count": len(ordered),
            "referral_required": len(ordered) > 0,
        }

    def fn_check_sr22_sla(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        needed = ("filing_id", "filing_type", "status", "req_min_cents", "filed_cents")
        absent = []
        for k in needed:
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        if u.str_id(d.get("filing_id")) is None:
            return u.inv(tid, "bad_id")
        ft = d.get("filing_type")
        st = d.get("status")
        if not (ft == "SR22" or ft == "FR44" or ft == "BMC91X"):
            return u.inv(tid, "bad_enum")
        if not (st == "active" or st == "cancelled" or st == "pending" or st == "reinstated"):
            return u.inv(tid, "bad_enum")
        rmin = u.int_in(d.get("req_min_cents"), 0, 1000000000000)
        fnum = u.int_in(d.get("filed_cents"), 0, 1000000000000)
        if rmin is None or fnum is None:
            return u.inv(tid, "bad_limit")
        vals = {}
        for key in ("cancel_date", "notice_date", "reinstated_date"):
            vals[key] = None
            if key in d:
                raw = d.get(key)
                if raw is not None and raw != "":
                    parsed = u.parse_date(raw)
                    if parsed is None:
                        return u.inv(tid, "bad_date")
                    vals[key] = parsed
        flags = set()
        if st != "active":
            flags.add("FILING_NOT_ACTIVE")
        if fnum < rmin:
            flags.add("LIMIT_BELOW_MIN")
        cd = vals["cancel_date"]
        nd = vals["notice_date"]
        rd = vals["reinstated_date"]
        if cd is not None:
            window = 30 if ft == "BMC91X" else 15
            if nd is None or (cd - nd).days < window:
                flags.add("NOTICE_SLA_BREACH")
        if cd is not None and rd is not None and (rd - cd).days > 0:
            flags.add("REINSTATEMENT_GAP")
        ordered = sorted(flags)
        return {
            "task_id": tid,
            "status": "valid",
            "filing_type": ft,
            "filing_status": st,
            "alerts": ordered,
            "alert_count": len(ordered),
            "ok": len(ordered) == 0,
        }

    def fn_check_stoploss_audit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        miss = []
        if "spec_ded_cents" not in d:
            miss.append("spec_ded_cents")
        if "agg_attach_cents" not in d:
            miss.append("agg_attach_cents")
        csv_ok = "claims_csv" in d and d.get("claims_csv") is not None
        json_ok = "claims" in d and d.get("claims") is not None
        if not csv_ok and not json_ok:
            miss.append("claims")
        if miss:
            return u.need(tid, miss)
        sp = u.int_in(d.get("spec_ded_cents"), 0, 1000000000000)
        aa = u.int_in(d.get("agg_attach_cents"), 0, 1000000000000)
        if sp is None or aa is None:
            return u.inv(tid, "bad_deductible")
        laser = set()
        if "laser_member_ids" in d and d.get("laser_member_ids") is not None:
            ids = d.get("laser_member_ids")
            if type(ids) is not list:
                return u.inv(tid, "bad_laser")
            for elem in ids:
                sval = u.str_id(elem)
                if sval is None:
                    return u.inv(tid, "bad_laser")
                laser.add(sval)
        lded = sp
        if "laser_ded_cents" in d and d.get("laser_ded_cents") is not None:
            lded = u.int_in(d.get("laser_ded_cents"), 0, 1000000000000)
            if lded is None:
                return u.inv(tid, "bad_laser")
        by_member = {}
        if csv_ok:
            raw = d.get("claims_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_claims")
            table = u.parse_csv(raw, ("member", "paid_cents"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_claims")
            for r in table:
                if type(r) not in (list, tuple) or len(r) != 2:
                    return u.inv(tid, "bad_claims")
                member = u.str_id(r[0])
                paid = u.csv_int(r[1], 0, 1000000000000)
                if member is None or paid is None:
                    return u.inv(tid, "bad_claims")
                by_member[member] = by_member.get(member, 0) + paid
        else:
            arr = d.get("claims")
            if type(arr) is not list:
                return u.inv(tid, "bad_claims")
            for item in arr:
                if type(item) is not dict:
                    return u.inv(tid, "bad_claims")
                member = u.str_id(item.get("member"))
                paid = u.int_in(item.get("paid_cents"), 0, 1000000000000)
                if member is None or paid is None:
                    return u.inv(tid, "bad_claims")
                by_member[member] = by_member.get(member, 0) + paid
        total = sum(by_member.values())
        spec_sum = 0
        for member, amt in by_member.items():
            cap = lded if member in laser else sp
            if amt > cap:
                spec_sum += amt - cap
        raw_agg = max(0, total - aa)
        agg_part = max(0, raw_agg - spec_sum)
        used_lasers = 0
        for member in laser:
            if member in by_member:
                used_lasers += 1
        return {
            "task_id": tid,
            "status": "valid",
            "member_count": len(by_member),
            "total_paid_cents": total,
            "specific_deductible_cents": sp,
            "aggregate_attachment_cents": aa,
            "lasered_deductible_cents": lded,
            "lasered_applied_count": used_lasers,
            "specific_recovery_cents": spec_sum,
            "aggregate_excess_cents": agg_part,
            "total_stoploss_recovery_cents": spec_sum + agg_part,
        }

    CHECK_FNS = {
        "gov-ins-shock-loss-layer-cap": fn_check_shock_loss_cap,
        "gov-ins-sir-aggregate-erosion": fn_check_sir_erosion,
        "gov-ins-siu-redflag-rule-score": fn_check_siu_redflag,
        "gov-ins-sr22-bmc91x-filing-sla": fn_check_sr22_sla,
        "gov-ins-stoploss-spec-agg-audit": fn_check_stoploss_audit,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_surplus(tid, d, u):
        fields = ("id", "state", "premium", "tax_bps", "stamp_bps", "fee", "billed", "diligent")
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = sorted(k for k in fields if k not in d or d[k] is None)
        if lacking:
            return u.need(tid, lacking)
        if u.str_id(d["id"], cap=80) is None or u.str_id(d["state"], cap=80) is None:
            return u.inv(tid, "bad_field")
        prem = u.int_in(d["premium"], 0, 10**12)
        tax_r = u.int_in(d["tax_bps"], 0, 10000)
        st_r = u.int_in(d["stamp_bps"], 0, 10000)
        fee_c = u.int_in(d["fee"], 0, 10**9)
        bill_c = u.int_in(d["billed"], 0, 10**12)
        dil = d["diligent"]
        if any(v is None for v in (prem, tax_r, st_r, fee_c, bill_c)) or dil is not True:
            return u.inv(tid, "bad_field")
        tax_c = u.div_he(prem * tax_r, 10000)
        stamp_c = u.div_he(prem * st_r, 10000)
        tot_c = prem + tax_c + stamp_c + fee_c
        if tot_c != bill_c:
            return u.inv(tid, "bad_field")
        return {
            "task_id": tid, "status": "valid", "premium": prem, "tax": tax_c,
            "stamp": stamp_c, "fee": fee_c, "total": tot_c, "diligent": True,
        }

    def fn_check_totalloss(tid, d, u):
        fields = ("id", "acv", "tax_bps", "title", "tag", "ded", "salvage")
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = sorted(k for k in fields if k not in d or d[k] is None)
        if lacking:
            return u.need(tid, lacking)
        if u.str_id(d["id"], cap=80) is None:
            return u.inv(tid, "bad_field")
        v = {}
        for k, hi in (("acv", 10**12), ("tax_bps", 10000), ("title", 10**12), ("tag", 10**12), ("ded", 10**12), ("salvage", 10**12)):
            val = u.int_in(d[k], 0, hi)
            if val is None:
                return u.inv(tid, "bad_field")
            v[k] = val
        tax_c = u.div_he(v["acv"] * v["tax_bps"], 10000)
        payout = v["acv"] + tax_c + v["title"] + v["tag"] - v["ded"] - v["salvage"]
        if payout < 0:
            return u.inv(tid, "bad_field")
        return {
            "task_id": tid, "status": "valid", "acv": v["acv"], "tax": tax_c,
            "title": v["title"], "tag": v["tag"], "deductible": v["ded"],
            "salvage": v["salvage"], "net": payout,
        }

    def fn_check_treaty(tid, d, u):
        fields = ("id", "qs_bps", "comm_bps", "ret", "lim")
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = sorted(k for k in fields if k not in d or d[k] is None)
        if lacking:
            return u.need(tid, lacking)
        if u.str_id(d["id"], cap=80) is None:
            return u.inv(tid, "bad_field")
        qs_r = u.int_in(d["qs_bps"], 0, 10000)
        cm_r = u.int_in(d["comm_bps"], 0, 10000)
        ret_c = u.int_in(d["ret"], 0, 10**12)
        lim_c = u.int_in(d["lim"], 0, 10**12)
        if any(v is None for v in (qs_r, cm_r, ret_c, lim_c)):
            return u.inv(tid, "bad_field")
        pairs = []
        if d.get("records") is not None:
            jlist = d["records"]
            if type(jlist) is not list or not (1 <= len(jlist) <= 50):
                return u.inv(tid, "bad_field")
            for obj in jlist:
                if type(obj) is not dict or u.str_id(obj.get("id"), cap=80) is None:
                    return u.inv(tid, "bad_field")
                pv = u.int_in(obj.get("p"), 0, 10**12)
                cv = u.int_in(obj.get("c"), 0, 10**12)
                if pv is None or cv is None or obj.get("ok") is not True:
                    return u.inv(tid, "bad_field")
                pairs.append((pv, cv))
        elif d.get("records_csv") is not None:
            blob = d["records_csv"]
            if type(blob) is not str:
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(blob, ("id", "p", "c", "ok"), max_rows=50)
            if parsed is None or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "bad_field")
            for cols in parsed:
                if type(cols) is not list or len(cols) != 4 or u.str_id(cols[0], cap=80) is None:
                    return u.inv(tid, "bad_field")
                pv = u.csv_int(cols[1], 0, 10**12)
                cv = u.csv_int(cols[2], 0, 10**12)
                if pv is None or cv is None or u.csv_bool(cols[3]) is not True:
                    return u.inv(tid, "bad_field")
                pairs.append((pv, cv))
        else:
            return u.need(tid, ["records", "records_csv"])
        sum_gp = sum_qp = sum_cm = sum_gc = sum_qc = sum_xol = 0
        for pv, cv in pairs:
            ceded_p = u.div_he(pv * qs_r, 10000)
            ceded_q = u.div_he(cv * qs_r, 10000)
            sum_gp += pv
            sum_qp += ceded_p
            sum_cm += u.div_he(ceded_p * cm_r, 10000)
            sum_gc += cv
            sum_qc += ceded_q
            sum_xol += min(lim_c, max(0, (cv - ceded_q) - ret_c))
        tot_ceded_c = sum_qc + sum_xol
        tot_net_c = sum_gc - tot_ceded_c
        tot_ret_p = sum_gp - sum_qp
        return {
            "task_id": tid, "status": "valid", "gross_premium": sum_gp, "ceded_premium": sum_qp,
            "commission": sum_cm, "retained_premium": tot_ret_p, "net_premium": tot_ret_p + sum_cm,
            "gross_claim": sum_gc, "ceded_claim": tot_ceded_c, "retained_claim": tot_net_c,
            "rows": len(pairs), "tieout": True,
        }

    def fn_check_triangle(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if "id" not in d or d["id"] is None:
            return u.need(tid, ["id"])
        if u.str_id(d["id"], cap=80) is None:
            return u.inv(tid, "bad_field")
        entries = []
        valid_m = frozenset((12, 24, 36))
        if d.get("tx") is not None:
            jlist = d["tx"]
            if type(jlist) is not list or not (1 <= len(jlist) <= 50):
                return u.inv(tid, "bad_field")
            for obj in jlist:
                if type(obj) is not dict or u.str_id(obj.get("id"), cap=80) is None:
                    return u.inv(tid, "bad_field")
                ay_v = u.int_in(obj.get("ay"), 2000, 2100)
                mo_v = u.int_in(obj.get("m"), 1, 120)
                pd_v = u.int_in(obj.get("paid"), 0, 10**15)
                in_v = u.int_in(obj.get("inc"), 0, 10**15)
                if ay_v is None or mo_v not in valid_m or pd_v is None or in_v is None or obj.get("rep") is not True:
                    return u.inv(tid, "bad_field")
                entries.append((ay_v, mo_v, pd_v, in_v))
        elif d.get("tx_csv") is not None:
            blob = d["tx_csv"]
            if type(blob) is not str:
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(blob, ("id", "ay", "m", "paid", "inc", "rep"), max_rows=50)
            if parsed is None or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "bad_field")
            for cols in parsed:
                if type(cols) is not list or len(cols) != 6 or u.str_id(cols[0], cap=80) is None:
                    return u.inv(tid, "bad_field")
                ay_v = u.csv_int(cols[1], 2000, 2100)
                mo_v = u.csv_int(cols[2], 1, 120)
                pd_v = u.csv_int(cols[3], 0, 10**15)
                in_v = u.csv_int(cols[4], 0, 10**15)
                if ay_v is None or mo_v not in valid_m or pd_v is None or in_v is None or u.csv_bool(cols[5]) is not True:
                    return u.inv(tid, "bad_field")
                entries.append((ay_v, mo_v, pd_v, in_v))
        else:
            return u.need(tid, ["tx", "tx_csv"])
        totals = {}
        for ay_v, mo_v, pd_v, in_v in entries:
            prev_p, prev_i = totals.get((ay_v, mo_v), (0, 0))
            totals[(ay_v, mo_v)] = (prev_p + pd_v, prev_i + in_v)
        out_cells = [
            {"accident_year": ay_v, "eval_month": mo_v, "paid": totals[(ay_v, mo_v)][0], "incurred": totals[(ay_v, mo_v)][1]}
            for ay_v, mo_v in sorted(totals)
        ]
        return {
            "task_id": tid, "status": "valid", "cells": out_cells, "cell_count": len(out_cells),
            "total_paid": sum(c["paid"] for c in out_cells),
            "total_incurred": sum(c["incurred"] for c in out_cells), "rows": len(entries),
        }

    def fn_check_trust(tid, d, u):
        fields = ("id", "cash", "payables", "retainers")
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = sorted(k for k in fields if k not in d or d[k] is None)
        if lacking:
            return u.need(tid, lacking)
        if u.str_id(d["id"], cap=80) is None:
            return u.inv(tid, "bad_field")
        cash_c = u.int_in(d["cash"], 0, 10**15)
        pay_c = u.int_in(d["payables"], 0, 10**15)
        ret_c = u.int_in(d["retainers"], 0, 10**15)
        if cash_c is None or pay_c is None or ret_c is None:
            return u.inv(tid, "bad_field")
        req_c = pay_c + ret_c
        if cash_c < req_c:
            return u.inv(tid, "bad_field")
        return {
            "task_id": tid, "status": "valid", "cash": cash_c, "payables": pay_c,
            "retainers": ret_c, "required": req_c, "surplus": cash_c - req_c, "solvent": True,
        }

    CHECK_FNS = {
        "gov-ins-surplus-lines-tax-stamp": fn_check_surplus,
        "gov-ins-totalloss-salvage-tax": fn_check_totalloss,
        "gov-ins-treaty-qs-xol-cession": fn_check_treaty,
        "gov-ins-triangle-ay-dev-build": fn_check_triangle,
        "gov-ins-trust-account-sweep-tie": fn_check_trust,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_uepr(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            vraw = d.get("valuation_date")
            if vraw is None:
                return u.need(tid, ["valuation_date"])
            vdate = u.parse_date(vraw)
            if vdate is None:
                return u.inv(tid, "bad_input")
            parsed_rows = []
            jrows = d.get("policy_rows")
            crows = d.get("policies_csv")
            if jrows is not None:
                if not isinstance(jrows, list) or len(jrows) < 1:
                    return u.inv(tid, "bad_input")
                for row in jrows:
                    if not isinstance(row, dict):
                        return u.inv(tid, "bad_input")
                    pid = u.str_id(row.get("policy_id"))
                    sd = u.parse_date(row.get("start"))
                    ed = u.parse_date(row.get("end"))
                    amt = u.int_in(row.get("written_cents"), 0, 100000000000000)
                    if pid is None or sd is None or ed is None or amt is None or ed < sd:
                        return u.inv(tid, "bad_input")
                    parsed_rows.append((pid, sd, ed, amt))
            elif crows is not None:
                if not isinstance(crows, str):
                    return u.inv(tid, "bad_input")
                table = u.parse_csv(crows, ("policy_id", "start", "end", "written_cents"))
                if table is None or len(table) < 1:
                    return u.inv(tid, "bad_input")
                for cells in table:
                    if not isinstance(cells, list) or len(cells) != 4:
                        return u.inv(tid, "bad_input")
                    pid = u.str_id(cells[0])
                    sd = u.parse_date(cells[1])
                    ed = u.parse_date(cells[2])
                    amt = u.csv_int(cells[3], 0, 100000000000000)
                    if pid is None or sd is None or ed is None or amt is None or ed < sd:
                        return u.inv(tid, "bad_input")
                    parsed_rows.append((pid, sd, ed, amt))
            else:
                return u.need(tid, ["policy_rows"])
            ids = []
            for item in parsed_rows:
                if item[0] in ids:
                    return u.inv(tid, "bad_input")
                ids.append(item[0])
            result = []
            sum_w = 0
            sum_e = 0
            sum_u = 0
            for pid, sd, ed, amt in parsed_rows:
                total_days = (ed - sd).days + 1
                if vdate < sd:
                    active = 0
                elif vdate > ed:
                    active = total_days
                else:
                    active = (vdate - sd).days + 1
                earned = u.div_he(amt * active, total_days)
                unearned = amt - earned
                sum_w += amt
                sum_e += earned
                sum_u += unearned
                result.append({"policy_id": pid, "written_cents": amt, "in_force_days": active, "policy_days": total_days, "earned_cents": earned, "unearned_cents": unearned})
            return {"task_id": tid, "status": "valid", "valuation_date": vdate.isoformat(), "policies": result, "total_written_cents": sum_w, "total_earned_cents": sum_e, "total_unearned_cents": sum_u, "tie_ok": sum_e + sum_u == sum_w}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_uim(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            missing = []
            for key in ("vehicles", "veh_uim_cents", "bi_payout_cents", "rule", "stacked"):
                if key not in d or d.get(key) is None:
                    missing.append(key)
            if missing:
                return u.need(tid, missing)
            cars = u.int_in(d.get("vehicles"), 1, 20)
            per = u.int_in(d.get("veh_uim_cents"), 0, 100000000000000)
            payout = u.int_in(d.get("bi_payout_cents"), 0, 100000000000000)
            rule = d.get("rule")
            flag = d.get("stacked")
            if cars is None or per is None or payout is None:
                return u.inv(tid, "bad_input")
            if type(rule) is not str or rule not in ("difference_in_limits", "add_on"):
                return u.inv(tid, "bad_input")
            if type(flag) is not bool:
                return u.inv(tid, "bad_input")
            cap = per * cars if flag else per
            if rule == "difference_in_limits":
                sub = payout if payout < cap else cap
                uim = cap - sub
            else:
                sub = 0
                uim = cap
            return {"task_id": tid, "status": "valid", "vehicles": cars, "veh_uim_cents": per, "rule": rule, "stacked": flag, "stacked_limit_cents": cap, "offset_cents": sub, "uim_payable_cents": uim, "total_recovery_cents": payout + uim}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_umbrella(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            missing = []
            for key in ("req_occ_cents", "req_agg_cents", "umb_expiry", "underlying"):
                if key not in d or d.get(key) is None:
                    missing.append(key)
            if missing:
                return u.need(tid, missing)
            req_o = u.int_in(d.get("req_occ_cents"), 0, 100000000000000)
            req_a = u.int_in(d.get("req_agg_cents"), 0, 100000000000000)
            umb = u.parse_date(d.get("umb_expiry"))
            policies = d.get("underlying")
            if req_o is None or req_a is None or umb is None or not isinstance(policies, list) or len(policies) == 0:
                return u.inv(tid, "bad_input")
            out = []
            bad = 0
            for p in policies:
                if not isinstance(p, dict):
                    return u.inv(tid, "bad_input")
                line = p.get("line")
                occ = u.int_in(p.get("occ_cents"), 0, 100000000000000)
                agg = u.int_in(p.get("agg_cents"), 0, 100000000000000)
                exp = u.parse_date(p.get("expiry"))
                if type(line) is not str or line not in ("GL", "AL", "EL") or occ is None or agg is None or exp is None:
                    return u.inv(tid, "bad_input")
                ok_o = occ >= req_o
                ok_a = agg >= req_a
                ok_e = exp >= umb
                is_gap = not (ok_o and ok_a and ok_e)
                if is_gap:
                    bad += 1
                out.append({"line": line, "occ_cents": occ, "agg_cents": agg, "expiry": exp.isoformat(), "occ_ok": ok_o, "agg_ok": ok_a, "expiry_ok": ok_e, "gap": is_gap})
            return {"task_id": tid, "status": "valid", "req_occ_cents": req_o, "req_agg_cents": req_a, "umb_expiry": umb.isoformat(), "items": out, "gap_count": bad, "coverage_ok": bad == 0}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_froi(tid, d, u):
        try:
            import re
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            missing = []
            for key in ("report_text", "employer", "lost_days", "medical_treatment"):
                if key not in d or d.get(key) is None:
                    missing.append(key)
            if missing:
                return u.need(tid, missing)
            txt = d.get("report_text")
            emp = u.str_id(d.get("employer"), 80)
            days = u.int_in(d.get("lost_days"), 0, 365)
            med = d.get("medical_treatment")
            if type(txt) is not str or len(txt) == 0 or len(txt) > 5000:
                return u.inv(tid, "bad_input")
            if emp is None or days is None or type(med) is not bool:
                return u.inv(tid, "bad_input")
            dmt = re.search(r"(\d{4}-\d{2}-\d{2})", txt)
            tmt = re.search(r"\b([01]\d|2[0-3]):([0-5]\d)\b", txt)
            if dmt is None or tmt is None:
                return u.inv(tid, "bad_input")
            dt = u.parse_date(dmt.group(1))
            if dt is None:
                return u.inv(tid, "bad_input")
            low = txt.lower()
            part = "OTHER"
            for kw, code in (("back", "BACK"), ("knee", "KNEE"), ("hand", "HAND"), ("eye", "EYE"), ("shoulder", "SHOULDER"), ("foot", "FOOT"), ("head", "HEAD")):
                if kw in low:
                    part = code
                    break
            nature = "OTHER"
            for kw, code in (("lift", "LIFTING"), ("fall", "FALL"), ("struck", "STRUCK"), ("cut", "CUT"), ("burn", "BURN")):
                if kw in low:
                    nature = code
                    break
            if days > 1:
                itype = "lost_time"
                rec = True
            elif med:
                itype = "medical_only"
                rec = True
            else:
                itype = "medical_only"
                rec = False
            return {"task_id": tid, "status": "valid", "employer": emp, "injury_date": dt.isoformat(), "shift_time": tmt.group(0), "body_part_code": part, "cause_code": nature, "lost_days": days, "medical_treatment": med, "injury_type": itype, "osha_recordable": rec, "osha_300_flag": rec}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_payroll(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            missing = []
            for key in ("class_code", "rate_cents", "est_payroll_cents", "cap_cents"):
                if key not in d or d.get(key) is None:
                    missing.append(key)
            if missing:
                return u.need(tid, missing)
            code0 = u.str_id(d.get("class_code"))
            rate = u.int_in(d.get("rate_cents"), 0, 1000000)
            est = u.int_in(d.get("est_payroll_cents"), 0, 100000000000000)
            cap = u.int_in(d.get("cap_cents"), 0, 100000000000000)
            if code0 is None or rate is None or est is None or cap is None:
                return u.inv(tid, "bad_input")
            parsed_rows = []
            jrows = d.get("payroll_rows")
            crows = d.get("payroll_csv")
            if jrows is not None:
                if not isinstance(jrows, list) or len(jrows) < 1:
                    return u.inv(tid, "bad_input")
                for row in jrows:
                    if not isinstance(row, dict):
                        return u.inv(tid, "bad_input")
                    rc = u.str_id(row.get("class_code"))
                    reg = u.int_in(row.get("regular_cents"), 0, 100000000000000)
                    ot = u.int_in(row.get("ot_cents"), 0, 100000000000000)
                    if rc is None or reg is None or ot is None:
                        return u.inv(tid, "bad_input")
                    parsed_rows.append((rc, reg, ot))
            elif crows is not None:
                if not isinstance(crows, str):
                    return u.inv(tid, "bad_input")
                table = u.parse_csv(crows, ("class_code", "regular_cents", "ot_cents"))
                if table is None or len(table) < 1:
                    return u.inv(tid, "bad_input")
                for cells in table:
                    if not isinstance(cells, list) or len(cells) != 3:
                        return u.inv(tid, "bad_input")
                    rc = u.str_id(cells[0])
                    reg = u.csv_int(cells[1], 0, 100000000000000)
                    ot = u.csv_int(cells[2], 0, 100000000000000)
                    if rc is None or reg is None or ot is None:
                        return u.inv(tid, "bad_input")
                    parsed_rows.append((rc, reg, ot))
            else:
                return u.need(tid, ["payroll_rows"])
            totals = {}
            for rc, reg, ot in parsed_rows:
                if rc not in totals:
                    totals[rc] = [0, 0]
                totals[rc][0] += reg
                totals[rc][1] += ot
            out_classes = []
            sum_capped = 0
            audit = 0
            for code in sorted(totals.keys()):
                reg = totals[code][0]
                ot = totals[code][1]
                excluded = u.div_he(ot, 3)
                countable = reg + ot - excluded
                capped = countable if cap == 0 or countable <= cap else cap
                premium = u.div_he(capped * rate, 10000)
                sum_capped += capped
                audit += premium
                out_classes.append({"class_code": code, "regular_cents": reg, "ot_cents": ot, "ot_excluded_cents": excluded, "countable_payroll_cents": countable, "capped_payroll_cents": capped, "premium_cents": premium})
            estimated = u.div_he(est * rate, 10000)
            delta = audit - estimated
            if delta > 0:
                outcome = "additional"
            elif delta < 0:
                outcome = "return"
            else:
                outcome = "no_change"
            return {"task_id": tid, "status": "valid", "class_code": code0, "rate_cents": rate, "classes": out_classes, "total_capped_payroll_cents": sum_capped, "estimated_premium_cents": estimated, "audit_premium_cents": audit, "audit_delta_cents": delta, "outcome": outcome}
        except Exception:
            return u.inv(tid, "bad_input")

    CHECK_FNS = {
        "gov-ins-uepr-daily-prorata-tie": fn_check_uepr,
        "gov-ins-um-uim-stacking-offset": fn_check_uim,
        "gov-ins-umbrella-underlying-gap": fn_check_umbrella,
        "gov-ins-wc-froi-osha-intake": fn_check_froi,
        "gov-ins-wc-payroll-audit-trueup": fn_check_payroll,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_workers_comp_emr_audit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        absent = []
        raw_emr = d.get("emr_bp")
        if raw_emr is None:
            absent.append("emr_bp")
        raw_csv = d.get("classes_csv")
        raw_rows = d.get("rows")
        if raw_csv is None and raw_rows is None:
            absent.append("classes_csv")
        if absent:
            return u.need(tid, absent)
        emr_bp = u.int_in(raw_emr, 1, 30000)
        if emr_bp is None:
            return u.inv(tid, "bad_emr")
        subtotal = 0
        active_count = 0
        if raw_csv is not None:
            if type(raw_csv) is not str:
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(
                raw_csv,
                ("class_code", "payroll_cents", "rate_cents", "active"),
                max_rows=50,
            )
            if table is None:
                return u.inv(tid, "bad_csv")
            if len(table) == 0:
                return u.inv(tid, "no_classes")
            for fields in table:
                if type(fields) is not list or len(fields) != 4:
                    return u.inv(tid, "bad_row")
                if u.str_id(fields[0], cap=16) is None:
                    return u.inv(tid, "bad_row")
                pay = u.csv_int(fields[1], 0, 1000000000000)
                if pay is None:
                    return u.inv(tid, "bad_row")
                rate = u.csv_int(fields[2], 0, 1000000000)
                if rate is None:
                    return u.inv(tid, "bad_row")
                flag = u.csv_bool(fields[3])
                if flag is None:
                    return u.inv(tid, "bad_row")
                if flag:
                    subtotal = subtotal + u.div_he(pay * rate, 10000)
                    active_count = active_count + 1
        else:
            if type(raw_rows) is not list:
                return u.inv(tid, "bad_rows")
            if len(raw_rows) == 0:
                return u.inv(tid, "no_classes")
            for rec in raw_rows:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_row")
                if u.str_id(rec.get("class_code"), cap=16) is None:
                    return u.inv(tid, "bad_row")
                pay = u.int_in(rec.get("payroll_cents"), 0, 1000000000000)
                if pay is None:
                    return u.inv(tid, "bad_row")
                rate = u.int_in(rec.get("rate_cents"), 0, 1000000000)
                if rate is None:
                    return u.inv(tid, "bad_row")
                flag = rec.get("active")
                if type(flag) is not bool:
                    return u.inv(tid, "bad_row")
                if flag:
                    subtotal = subtotal + u.div_he(pay * rate, 10000)
                    active_count = active_count + 1
        if active_count == 0:
            return u.inv(tid, "no_classes")
        raw_min = d.get("min_premium_cents")
        floor_prem = 0
        if raw_min is not None:
            floor_prem = u.int_in(raw_min, 0, 1000000000000000)
            if floor_prem is None:
                return u.inv(tid, "bad_min")
        manual_prem = subtotal if subtotal >= floor_prem else floor_prem
        adjusted = u.div_he(manual_prem * emr_bp, 10000)
        raw_expected = d.get("expected_total_cents")
        if raw_expected is not None:
            expected = u.int_in(raw_expected, 0, 1000000000000000)
            if expected is None:
                return u.inv(tid, "bad_expected")
            if expected != adjusted:
                return u.inv(tid, "premium_mismatch")
        return {
            "task_id": tid,
            "status": "valid",
            "manual_premium_cents": manual_prem,
            "emr_adjusted_total_cents": adjusted,
            "class_count": active_count,
        }

    CHECK_FNS = {"workers-comp-emr-audit": fn_check_workers_comp_emr_audit}

    _DEV_CSV = "class_code,payroll_cents,rate_cents,active\n8810,1000000,150,true"

    _HELD_CSV = "class_code,payroll_cents,rate_cents,active\n8742,2000000,200,true"

    _PROBE_CSV = "class_code,payroll_cents,rate_cents,active\n8810,500000,125,true"
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Historical individual claims CSV to primary ($100k) vs excess-layer loss split": "gov-ins-shock-loss-layer-cap",
  "Casualty loss payments CSV + per-claim & aggregate SIR caps to carrier excess due": "gov-ins-sir-aggregate-erosion",
  "Claim metadata + policy history JSON to deterministic SIU referral red-flag log": "gov-ins-siu-redflag-rule-score",
  "State SR-22 / FR-44 / BMC-91X financial-responsibility filings log to deadline QA": "gov-ins-sr22-bmc91x-filing-sla",
  "Self-funded health claims CSV + specific/aggregate attachment to stop-loss recovery": "gov-ins-stoploss-spec-agg-audit",
  "Non-admitted surplus-lines binder + state tax table to tax, stamping fee & total": "gov-ins-surplus-lines-tax-stamp",
  "Auto total-loss CCC valuation + state tax/title + salvage bid to net claim cost": "gov-ins-totalloss-salvage-tax",
  "Gross policy premiums & claims CSV + QS/XoL treaty terms to net ceded/retained": "gov-ins-treaty-qs-xol-cession",
  "Claim transaction history CSV to accident-year x 12/24/36m loss triangle matrix": "gov-ins-triangle-ay-dev-build",
  "Insurance agency premium-trust bank ledger vs carrier payables to fiduciary tie": "gov-ins-trust-account-sweep-tie",
  "Policy written-premium register + valuation date to earned vs unearned (UEPR) CSV": "gov-ins-uepr-daily-prorata-tie",
  "Multi-vehicle UM/UIM policy + at-fault BI payout to stacked & offset UIM cap": "gov-ins-um-uim-stacking-offset",
  "Umbrella/Excess policy schedule vs underlying GL/AL/EL limits to coverage-gap": "gov-ins-umbrella-underlying-gap",
  "Workplace injury report text to FROI body-part/nature codes & OSHA 300 flag": "gov-ins-wc-froi-osha-intake",
  "Estimated WC payroll vs actual year-end payroll CSV to premium audit true-up": "gov-ins-wc-payroll-audit-trueup",
  "Payroll-by-NCCI-class CSV to exact manual premium & EMR-adjusted total": "workers-comp-emr-audit"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
