#!/usr/bin/env python3
"""Deterministic renderer for gov-ins-shock-loss-layer-cap."""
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
    def fn_render_shock_loss_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "basic_limit_cents" in d:
            limit = u.int_in(d.get("basic_limit_cents"), 1, 1000000000000)
            if limit is None:
                return u.inv(tid, "bad_limit")
        else:
            limit = 10000000
        losses = []
        if "claims_csv" in d and d.get("claims_csv") is not None:
            raw = d.get("claims_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_claims")
            rows = u.parse_csv(raw, ("id", "loss_cents"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_claims")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_claims")
                if u.str_id(row[0]) is None:
                    return u.inv(tid, "bad_claims")
                loss = u.csv_int(row[1], 0, 1000000000000)
                if loss is None:
                    return u.inv(tid, "bad_claims")
                losses.append(loss)
        elif "claims" in d and d.get("claims") is not None:
            claims = d.get("claims")
            if not isinstance(claims, list):
                return u.inv(tid, "bad_claims")
            for c in claims:
                if not isinstance(c, dict):
                    return u.inv(tid, "bad_claims")
                if u.str_id(c.get("id")) is None:
                    return u.inv(tid, "bad_claims")
                loss = u.int_in(c.get("loss_cents"), 0, 1000000000000)
                if loss is None:
                    return u.inv(tid, "bad_claims")
                losses.append(loss)
        else:
            return u.need(tid, ["claims"])
        basic = 0
        excess = 0
        total = 0
        for loss in losses:
            total += loss
            if loss > limit:
                basic += limit
                excess += loss - limit
            else:
                basic += loss
        return {
            "task_id": tid,
            "status": "valid",
            "claim_count": len(losses),
            "basic_limit_cents": limit,
            "basic_loss_cents": basic,
            "excess_loss_cents": excess,
            "total_uncapped_loss_cents": total,
            "split_balanced": basic + excess == total,
        }

    def fn_render_sir_erosion(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "per_occurrence_sir_cents" not in d:
            missing.append("per_occurrence_sir_cents")
        if "aggregate_sir_cents" not in d:
            missing.append("aggregate_sir_cents")
        use_csv = "payments_csv" in d and d.get("payments_csv") is not None
        use_json = "payments" in d and d.get("payments") is not None
        if not use_csv and not use_json:
            missing.append("payments")
        if missing:
            return u.need(tid, missing)
        per_occ = u.int_in(d.get("per_occurrence_sir_cents"), 0, 1000000000000)
        agg = u.int_in(d.get("aggregate_sir_cents"), 0, 1000000000000)
        if per_occ is None or agg is None:
            return u.inv(tid, "bad_sir")
        paid_list = []
        if use_csv:
            raw = d.get("payments_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_payments")
            rows = u.parse_csv(raw, ("id", "paid_cents"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_payments")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_payments")
                if u.str_id(row[0]) is None:
                    return u.inv(tid, "bad_payments")
                val = u.csv_int(row[1], 0, 1000000000000)
                if val is None:
                    return u.inv(tid, "bad_payments")
                paid_list.append(val)
        else:
            plist = d.get("payments")
            if not isinstance(plist, list):
                return u.inv(tid, "bad_payments")
            for p in plist:
                if not isinstance(p, dict):
                    return u.inv(tid, "bad_payments")
                if u.str_id(p.get("id")) is None:
                    return u.inv(tid, "bad_payments")
                val = u.int_in(p.get("paid_cents"), 0, 1000000000000)
                if val is None:
                    return u.inv(tid, "bad_payments")
                paid_list.append(val)
        retained = 0
        remaining = agg
        total = 0
        for paid in paid_list:
            total += paid
            occ_ret = paid if paid < per_occ else per_occ
            take = occ_ret if occ_ret < remaining else remaining
            retained += take
            remaining -= take
        return {
            "task_id": tid,
            "status": "valid",
            "payment_count": len(paid_list),
            "per_occurrence_sir_cents": per_occ,
            "aggregate_sir_cents": agg,
            "total_paid_cents": total,
            "retained_total_cents": retained,
            "carrier_excess_due_cents": total - retained,
            "aggregate_remaining_cents": remaining,
        }

    def fn_render_siu_redflag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("bind_date", "loss_date", "policy_type", "loss_type", "prior_same_vin_claim")
        missing = []
        for f in req:
            if f not in d:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        bind = u.parse_date(d.get("bind_date"))
        loss = u.parse_date(d.get("loss_date"))
        if bind is None or loss is None:
            return u.inv(tid, "bad_date")
        policy_type = d.get("policy_type")
        loss_type = d.get("loss_type")
        if policy_type not in ("commercial", "personal"):
            return u.inv(tid, "bad_enum")
        if loss_type not in ("fire", "water", "theft"):
            return u.inv(tid, "bad_enum")
        prior = d.get("prior_same_vin_claim")
        if not isinstance(prior, bool):
            return u.inv(tid, "bad_bool")
        li = None
        if "limit_increase_date" in d and d.get("limit_increase_date") not in (None, ""):
            li = u.parse_date(d.get("limit_increase_date"))
            if li is None:
                return u.inv(tid, "bad_date")
        rules = []
        post = (loss - bind).days
        if 0 <= post < 30:
            rules.append("LOSS_WITHIN_30D_POST_BIND")
        if li is not None:
            gap = (loss - li).days
            if 0 <= gap <= 60:
                rules.append("RECENT_LIMIT_INCREASE")
        if prior:
            rules.append("PRIOR_SAME_VIN_CLAIM")
        if policy_type == "commercial" and loss_type == "fire" and loss.weekday() >= 5:
            rules.append("WEEKEND_COMMERCIAL_FIRE")
        rules.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "policy_type": policy_type,
            "loss_type": loss_type,
            "rules": rules,
            "rule_count": len(rules),
            "referral_required": len(rules) > 0,
        }

    def fn_render_sr22_sla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("filing_id", "filing_type", "status", "req_min_cents", "filed_cents")
        missing = []
        for f in req:
            if f not in d:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("filing_id")) is None:
            return u.inv(tid, "bad_id")
        ft = d.get("filing_type")
        st = d.get("status")
        if ft not in ("SR22", "FR44", "BMC91X"):
            return u.inv(tid, "bad_enum")
        if st not in ("active", "cancelled", "pending", "reinstated"):
            return u.inv(tid, "bad_enum")
        req_min = u.int_in(d.get("req_min_cents"), 0, 1000000000000)
        filed = u.int_in(d.get("filed_cents"), 0, 1000000000000)
        if req_min is None or filed is None:
            return u.inv(tid, "bad_limit")
        dates = {}
        for k in ("cancel_date", "notice_date", "reinstated_date"):
            dates[k] = None
            if k in d and d.get(k) not in (None, ""):
                parsed = u.parse_date(d.get(k))
                if parsed is None:
                    return u.inv(tid, "bad_date")
                dates[k] = parsed
        alerts = []
        if st != "active":
            alerts.append("FILING_NOT_ACTIVE")
        if filed < req_min:
            alerts.append("LIMIT_BELOW_MIN")
        cancel = dates["cancel_date"]
        notice = dates["notice_date"]
        reinst = dates["reinstated_date"]
        if cancel is not None:
            need_days = 30 if ft == "BMC91X" else 15
            if notice is None:
                alerts.append("NOTICE_SLA_BREACH")
            elif (cancel - notice).days < need_days:
                alerts.append("NOTICE_SLA_BREACH")
        if cancel is not None and reinst is not None:
            if (reinst - cancel).days > 0:
                alerts.append("REINSTATEMENT_GAP")
        alerts.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "filing_type": ft,
            "filing_status": st,
            "alerts": alerts,
            "alert_count": len(alerts),
            "ok": len(alerts) == 0,
        }

    def fn_render_stoploss_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "spec_ded_cents" not in d:
            missing.append("spec_ded_cents")
        if "agg_attach_cents" not in d:
            missing.append("agg_attach_cents")
        use_csv = "claims_csv" in d and d.get("claims_csv") is not None
        use_json = "claims" in d and d.get("claims") is not None
        if not use_csv and not use_json:
            missing.append("claims")
        if missing:
            return u.need(tid, missing)
        spec = u.int_in(d.get("spec_ded_cents"), 0, 1000000000000)
        agg = u.int_in(d.get("agg_attach_cents"), 0, 1000000000000)
        if spec is None or agg is None:
            return u.inv(tid, "bad_deductible")
        laser_ids = set()
        if "laser_member_ids" in d and d.get("laser_member_ids") is not None:
            raw_ids = d.get("laser_member_ids")
            if not isinstance(raw_ids, list):
                return u.inv(tid, "bad_laser")
            for item in raw_ids:
                sid = u.str_id(item)
                if sid is None:
                    return u.inv(tid, "bad_laser")
                laser_ids.add(sid)
        laser_ded = spec
        if "laser_ded_cents" in d and d.get("laser_ded_cents") is not None:
            laser_ded = u.int_in(d.get("laser_ded_cents"), 0, 1000000000000)
            if laser_ded is None:
                return u.inv(tid, "bad_laser")
        totals = {}
        if use_csv:
            raw = d.get("claims_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_claims")
            rows = u.parse_csv(raw, ("member", "paid_cents"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_claims")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_claims")
                mid = u.str_id(row[0])
                paid = u.csv_int(row[1], 0, 1000000000000)
                if mid is None or paid is None:
                    return u.inv(tid, "bad_claims")
                totals[mid] = totals.get(mid, 0) + paid
        else:
            clist = d.get("claims")
            if not isinstance(clist, list):
                return u.inv(tid, "bad_claims")
            for c in clist:
                if not isinstance(c, dict):
                    return u.inv(tid, "bad_claims")
                mid = u.str_id(c.get("member"))
                paid = u.int_in(c.get("paid_cents"), 0, 1000000000000)
                if mid is None or paid is None:
                    return u.inv(tid, "bad_claims")
                totals[mid] = totals.get(mid, 0) + paid
        total_paid = 0
        spec_rec = 0
        for mid, tot in totals.items():
            total_paid += tot
            ded = laser_ded if mid in laser_ids else spec
            if tot > ded:
                spec_rec += tot - ded
        agg_raw = total_paid - agg if total_paid > agg else 0
        agg_excess = agg_raw - spec_rec if agg_raw > spec_rec else 0
        applied = 0
        for mid in laser_ids:
            if mid in totals:
                applied += 1
        return {
            "task_id": tid,
            "status": "valid",
            "member_count": len(totals),
            "total_paid_cents": total_paid,
            "specific_deductible_cents": spec,
            "aggregate_attachment_cents": agg,
            "lasered_deductible_cents": laser_ded,
            "lasered_applied_count": applied,
            "specific_recovery_cents": spec_rec,
            "aggregate_excess_cents": agg_excess,
            "total_stoploss_recovery_cents": spec_rec + agg_excess,
        }

    RENDER_FNS = {
        "gov-ins-shock-loss-layer-cap": fn_render_shock_loss_cap,
        "gov-ins-sir-aggregate-erosion": fn_render_sir_erosion,
        "gov-ins-siu-redflag-rule-score": fn_render_siu_redflag,
        "gov-ins-sr22-bmc91x-filing-sla": fn_render_sr22_sla,
        "gov-ins-stoploss-spec-agg-audit": fn_render_stoploss_audit,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_surplus(tid, d, u):
        req = ("id", "state", "premium", "tax_bps", "stamp_bps", "fee", "billed", "diligent")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        if u.str_id(d.get("id"), cap=80) is None or u.str_id(d.get("state"), cap=80) is None:
            return u.inv(tid, "bad_field")
        p = u.int_in(d.get("premium"), 0, 10**12)
        tr = u.int_in(d.get("tax_bps"), 0, 10000)
        sr = u.int_in(d.get("stamp_bps"), 0, 10000)
        fee = u.int_in(d.get("fee"), 0, 10**9)
        billed = u.int_in(d.get("billed"), 0, 10**12)
        ds = d.get("diligent")
        if None in (p, tr, sr, fee, billed) or type(ds) is not bool or not ds:
            return u.inv(tid, "bad_field")
        tax = u.div_he(p * tr, 10000)
        stamp = u.div_he(p * sr, 10000)
        total = p + tax + stamp + fee
        if total != billed:
            return u.inv(tid, "bad_field")
        return {"task_id": tid, "status": "valid", "premium": p, "tax": tax, "stamp": stamp, "fee": fee, "total": total, "diligent": True}

    def fn_render_totalloss(tid, d, u):
        req = ("id", "acv", "tax_bps", "title", "tag", "ded", "salvage")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        if u.str_id(d.get("id"), cap=80) is None:
            return u.inv(tid, "bad_field")
        acv = u.int_in(d.get("acv"), 0, 10**12)
        tr = u.int_in(d.get("tax_bps"), 0, 10000)
        title = u.int_in(d.get("title"), 0, 10**12)
        tag = u.int_in(d.get("tag"), 0, 10**12)
        ded = u.int_in(d.get("ded"), 0, 10**12)
        salvage = u.int_in(d.get("salvage"), 0, 10**12)
        if None in (acv, tr, title, tag, ded, salvage):
            return u.inv(tid, "bad_field")
        tax = u.div_he(acv * tr, 10000)
        net = acv + tax + title + tag - ded - salvage
        if net < 0:
            return u.inv(tid, "bad_field")
        return {"task_id": tid, "status": "valid", "acv": acv, "tax": tax, "title": title, "tag": tag, "deductible": ded, "salvage": salvage, "net": net}

    def fn_render_treaty(tid, d, u):
        req = ("id", "qs_bps", "comm_bps", "ret", "lim")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        if u.str_id(d.get("id"), cap=80) is None:
            return u.inv(tid, "bad_field")
        qs = u.int_in(d.get("qs_bps"), 0, 10000)
        comm = u.int_in(d.get("comm_bps"), 0, 10000)
        ret = u.int_in(d.get("ret"), 0, 10**12)
        lim = u.int_in(d.get("lim"), 0, 10**12)
        if None in (qs, comm, ret, lim):
            return u.inv(tid, "bad_field")
        rows = []
        recs = d.get("records")
        if recs is not None:
            if type(recs) is not list or not (1 <= len(recs) <= 50):
                return u.inv(tid, "bad_field")
            for item in recs:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_field")
                if u.str_id(item.get("id"), cap=80) is None:
                    return u.inv(tid, "bad_field")
                pp = u.int_in(item.get("p"), 0, 10**12)
                cc = u.int_in(item.get("c"), 0, 10**12)
                ok = item.get("ok")
                if pp is None or cc is None or type(ok) is not bool or not ok:
                    return u.inv(tid, "bad_field")
                rows.append((pp, cc))
        elif d.get("records_csv") is not None:
            raw = d.get("records_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(raw, ("id", "p", "c", "ok"), max_rows=50)
            if parsed is None or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "bad_field")
            for row in parsed:
                if type(row) is not list or len(row) != 4:
                    return u.inv(tid, "bad_field")
                if u.str_id(row[0], cap=80) is None:
                    return u.inv(tid, "bad_field")
                pp = u.csv_int(row[1], 0, 10**12)
                cc = u.csv_int(row[2], 0, 10**12)
                ok = u.csv_bool(row[3])
                if pp is None or cc is None or ok is not True:
                    return u.inv(tid, "bad_field")
                rows.append((pp, cc))
        else:
            return u.need(tid, ["records", "records_csv"])
        gp = qp = cm = gc = qc = xol = 0
        for pp, cc in rows:
            qpp = u.div_he(pp * qs, 10000)
            qcc = u.div_he(cc * qs, 10000)
            gp += pp
            qp += qpp
            cm += u.div_he(qpp * comm, 10000)
            gc += cc
            qc += qcc
            held = cc - qcc
            ex = held - ret
            if ex < 0:
                ex = 0
            if ex > lim:
                ex = lim
            xol += ex
        ceded_c = qc + xol
        net_c = gc - ceded_c
        ret_p = gp - qp
        net_p = ret_p + cm
        return {"task_id": tid, "status": "valid", "gross_premium": gp, "ceded_premium": qp, "commission": cm, "retained_premium": ret_p, "net_premium": net_p, "gross_claim": gc, "ceded_claim": ceded_c, "retained_claim": net_c, "rows": len(rows), "tieout": gp == ret_p + qp and gc == net_c + ceded_c}

    def fn_render_triangle(tid, d, u):
        req = ("id",)
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        if u.str_id(d.get("id"), cap=80) is None:
            return u.inv(tid, "bad_field")
        rows = []
        tx = d.get("tx")
        if tx is not None:
            if type(tx) is not list or not (1 <= len(tx) <= 50):
                return u.inv(tid, "bad_field")
            for item in tx:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_field")
                if u.str_id(item.get("id"), cap=80) is None:
                    return u.inv(tid, "bad_field")
                ay = u.int_in(item.get("ay"), 2000, 2100)
                m = u.int_in(item.get("m"), 1, 120)
                paid = u.int_in(item.get("paid"), 0, 10**15)
                inc = u.int_in(item.get("inc"), 0, 10**15)
                rep = item.get("rep")
                if ay is None or m is None or paid is None or inc is None or type(rep) is not bool or not rep or m not in (12, 24, 36):
                    return u.inv(tid, "bad_field")
                rows.append((ay, m, paid, inc))
        elif d.get("tx_csv") is not None:
            raw = d.get("tx_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(raw, ("id", "ay", "m", "paid", "inc", "rep"), max_rows=50)
            if parsed is None or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "bad_field")
            for row in parsed:
                if type(row) is not list or len(row) != 6:
                    return u.inv(tid, "bad_field")
                if u.str_id(row[0], cap=80) is None:
                    return u.inv(tid, "bad_field")
                ay = u.csv_int(row[1], 2000, 2100)
                m = u.csv_int(row[2], 1, 120)
                paid = u.csv_int(row[3], 0, 10**15)
                inc = u.csv_int(row[4], 0, 10**15)
                rep = u.csv_bool(row[5])
                if ay is None or m is None or paid is None or inc is None or rep is not True or m not in (12, 24, 36):
                    return u.inv(tid, "bad_field")
                rows.append((ay, m, paid, inc))
        else:
            return u.need(tid, ["tx", "tx_csv"])
        agg = {}
        for ay, m, paid, inc in rows:
            key = (ay, m)
            cur = agg.get(key)
            if cur is None:
                agg[key] = [paid, inc]
            else:
                cur[0] += paid
                cur[1] += inc
        cells = []
        tp = ti = 0
        for ay, m in sorted(agg):
            pp, ii = agg[(ay, m)]
            cells.append({"accident_year": ay, "eval_month": m, "paid": pp, "incurred": ii})
            tp += pp
            ti += ii
        return {"task_id": tid, "status": "valid", "cells": cells, "cell_count": len(cells), "total_paid": tp, "total_incurred": ti, "rows": len(rows)}

    def fn_render_trust(tid, d, u):
        req = ("id", "cash", "payables", "retainers")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, sorted(miss))
        if u.str_id(d.get("id"), cap=80) is None:
            return u.inv(tid, "bad_field")
        cash = u.int_in(d.get("cash"), 0, 10**15)
        pay = u.int_in(d.get("payables"), 0, 10**15)
        ret = u.int_in(d.get("retainers"), 0, 10**15)
        if None in (cash, pay, ret):
            return u.inv(tid, "bad_field")
        required = pay + ret
        if cash < required:
            return u.inv(tid, "bad_field")
        return {"task_id": tid, "status": "valid", "cash": cash, "payables": pay, "retainers": ret, "required": required, "surplus": cash - required, "solvent": True}

    RENDER_FNS = {
        "gov-ins-surplus-lines-tax-stamp": fn_render_surplus,
        "gov-ins-totalloss-salvage-tax": fn_render_totalloss,
        "gov-ins-treaty-qs-xol-cession": fn_render_treaty,
        "gov-ins-triangle-ay-dev-build": fn_render_triangle,
        "gov-ins-trust-account-sweep-tie": fn_render_trust,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_uepr(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            if d.get("valuation_date") is None:
                return u.need(tid, ["valuation_date"])
            vd = u.parse_date(d.get("valuation_date"))
            if vd is None:
                return u.inv(tid, "bad_input")
            rows = []
            if d.get("policy_rows") is not None:
                raw = d.get("policy_rows")
                if not isinstance(raw, list) or len(raw) == 0:
                    return u.inv(tid, "bad_input")
                for it in raw:
                    if not isinstance(it, dict):
                        return u.inv(tid, "bad_input")
                    pid = u.str_id(it.get("policy_id"))
                    st = u.parse_date(it.get("start"))
                    en = u.parse_date(it.get("end"))
                    wc = u.int_in(it.get("written_cents"), 0, 100000000000000)
                    if pid is None or st is None or en is None or wc is None or en < st:
                        return u.inv(tid, "bad_input")
                    rows.append((pid, st, en, wc))
            elif d.get("policies_csv") is not None:
                raw = d.get("policies_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_input")
                parsed = u.parse_csv(raw, ("policy_id", "start", "end", "written_cents"))
                if parsed is None or len(parsed) == 0:
                    return u.inv(tid, "bad_input")
                for cells in parsed:
                    if not isinstance(cells, list) or len(cells) != 4:
                        return u.inv(tid, "bad_input")
                    pid = u.str_id(cells[0])
                    st = u.parse_date(cells[1])
                    en = u.parse_date(cells[2])
                    wc = u.csv_int(cells[3], 0, 100000000000000)
                    if pid is None or st is None or en is None or wc is None or en < st:
                        return u.inv(tid, "bad_input")
                    rows.append((pid, st, en, wc))
            else:
                return u.need(tid, ["policy_rows"])
            seen = []
            for r in rows:
                if r[0] in seen:
                    return u.inv(tid, "bad_input")
                seen.append(r[0])
            out = []
            tw = te = tu = 0
            for pid, st, en, wc in rows:
                term = (en - st).days + 1
                if vd < st:
                    ed = 0
                elif vd > en:
                    ed = term
                else:
                    ed = (vd - st).days + 1
                earned = u.div_he(wc * ed, term)
                unearned = wc - earned
                tw += wc
                te += earned
                tu += unearned
                out.append({"policy_id": pid, "written_cents": wc, "in_force_days": ed, "policy_days": term, "earned_cents": earned, "unearned_cents": unearned})
            return {"task_id": tid, "status": "valid", "valuation_date": vd.isoformat(), "policies": out, "total_written_cents": tw, "total_earned_cents": te, "total_unearned_cents": tu, "tie_ok": te + tu == tw}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_uim(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            need = []
            for f in ("vehicles", "veh_uim_cents", "bi_payout_cents", "rule", "stacked"):
                if f not in d or d.get(f) is None:
                    need.append(f)
            if need:
                return u.need(tid, need)
            nv = u.int_in(d.get("vehicles"), 1, 20)
            lim = u.int_in(d.get("veh_uim_cents"), 0, 100000000000000)
            bi = u.int_in(d.get("bi_payout_cents"), 0, 100000000000000)
            rule = d.get("rule")
            stacked = d.get("stacked")
            if nv is None or lim is None or bi is None:
                return u.inv(tid, "bad_input")
            if type(rule) is not str or rule not in ("difference_in_limits", "add_on"):
                return u.inv(tid, "bad_input")
            if type(stacked) is not bool:
                return u.inv(tid, "bad_input")
            stacked_limit = lim * nv if stacked else lim
            if rule == "difference_in_limits":
                offset = bi if bi < stacked_limit else stacked_limit
                payable = stacked_limit - offset
            else:
                offset = 0
                payable = stacked_limit
            return {"task_id": tid, "status": "valid", "vehicles": nv, "veh_uim_cents": lim, "rule": rule, "stacked": stacked, "stacked_limit_cents": stacked_limit, "offset_cents": offset, "uim_payable_cents": payable, "total_recovery_cents": bi + payable}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_umbrella(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            need = []
            for f in ("req_occ_cents", "req_agg_cents", "umb_expiry", "underlying"):
                if f not in d or d.get(f) is None:
                    need.append(f)
            if need:
                return u.need(tid, need)
            ro = u.int_in(d.get("req_occ_cents"), 0, 100000000000000)
            ra = u.int_in(d.get("req_agg_cents"), 0, 100000000000000)
            ue = u.parse_date(d.get("umb_expiry"))
            raw = d.get("underlying")
            if ro is None or ra is None or ue is None or not isinstance(raw, list) or len(raw) == 0:
                return u.inv(tid, "bad_input")
            items = []
            gaps = 0
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                line = it.get("line")
                occ = u.int_in(it.get("occ_cents"), 0, 100000000000000)
                agg = u.int_in(it.get("agg_cents"), 0, 100000000000000)
                exp = u.parse_date(it.get("expiry"))
                if type(line) is not str or line not in ("GL", "AL", "EL") or occ is None or agg is None or exp is None:
                    return u.inv(tid, "bad_input")
                oo = occ >= ro
                ao = agg >= ra
                eo = exp >= ue
                gap = not (oo and ao and eo)
                if gap:
                    gaps += 1
                items.append({"line": line, "occ_cents": occ, "agg_cents": agg, "expiry": exp.isoformat(), "occ_ok": oo, "agg_ok": ao, "expiry_ok": eo, "gap": gap})
            return {"task_id": tid, "status": "valid", "req_occ_cents": ro, "req_agg_cents": ra, "umb_expiry": ue.isoformat(), "items": items, "gap_count": gaps, "coverage_ok": gaps == 0}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_froi(tid, d, u):
        try:
            import re
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            need = []
            for f in ("report_text", "employer", "lost_days", "medical_treatment"):
                if f not in d or d.get(f) is None:
                    need.append(f)
            if need:
                return u.need(tid, need)
            text = d.get("report_text")
            employer = u.str_id(d.get("employer"), 80)
            lost = u.int_in(d.get("lost_days"), 0, 365)
            med = d.get("medical_treatment")
            if type(text) is not str or len(text) == 0 or len(text) > 5000:
                return u.inv(tid, "bad_input")
            if employer is None or lost is None or type(med) is not bool:
                return u.inv(tid, "bad_input")
            dm = re.search(r"(\d{4}-\d{2}-\d{2})", text)
            tm = re.search(r"\b([01]\d|2[0-3]):([0-5]\d)\b", text)
            if dm is None or tm is None:
                return u.inv(tid, "bad_input")
            inj_date = u.parse_date(dm.group(1))
            if inj_date is None:
                return u.inv(tid, "bad_input")
            low = text.lower()
            body = "OTHER"
            for kw, code in (("back", "BACK"), ("knee", "KNEE"), ("hand", "HAND"), ("eye", "EYE"), ("shoulder", "SHOULDER"), ("foot", "FOOT"), ("head", "HEAD")):
                if kw in low:
                    body = code
                    break
            cause = "OTHER"
            for kw, code in (("lift", "LIFTING"), ("fall", "FALL"), ("struck", "STRUCK"), ("cut", "CUT"), ("burn", "BURN")):
                if kw in low:
                    cause = code
                    break
            if lost > 1:
                kind = "lost_time"
                flag = True
            elif med:
                kind = "medical_only"
                flag = True
            else:
                kind = "medical_only"
                flag = False
            return {"task_id": tid, "status": "valid", "employer": employer, "injury_date": inj_date.isoformat(), "shift_time": tm.group(0), "body_part_code": body, "cause_code": cause, "lost_days": lost, "medical_treatment": med, "injury_type": kind, "osha_recordable": flag, "osha_300_flag": flag}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_payroll(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            need = []
            for f in ("class_code", "rate_cents", "est_payroll_cents", "cap_cents"):
                if f not in d or d.get(f) is None:
                    need.append(f)
            if need:
                return u.need(tid, need)
            cc = u.str_id(d.get("class_code"))
            rate = u.int_in(d.get("rate_cents"), 0, 1000000)
            est = u.int_in(d.get("est_payroll_cents"), 0, 100000000000000)
            cap = u.int_in(d.get("cap_cents"), 0, 100000000000000)
            if cc is None or rate is None or est is None or cap is None:
                return u.inv(tid, "bad_input")
            rows = []
            if d.get("payroll_rows") is not None:
                raw = d.get("payroll_rows")
                if not isinstance(raw, list) or len(raw) == 0:
                    return u.inv(tid, "bad_input")
                for it in raw:
                    if not isinstance(it, dict):
                        return u.inv(tid, "bad_input")
                    rc = u.str_id(it.get("class_code"))
                    reg = u.int_in(it.get("regular_cents"), 0, 100000000000000)
                    ot = u.int_in(it.get("ot_cents"), 0, 100000000000000)
                    if rc is None or reg is None or ot is None:
                        return u.inv(tid, "bad_input")
                    rows.append((rc, reg, ot))
            elif d.get("payroll_csv") is not None:
                raw = d.get("payroll_csv")
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_input")
                parsed = u.parse_csv(raw, ("class_code", "regular_cents", "ot_cents"))
                if parsed is None or len(parsed) == 0:
                    return u.inv(tid, "bad_input")
                for cells in parsed:
                    if not isinstance(cells, list) or len(cells) != 3:
                        return u.inv(tid, "bad_input")
                    rc = u.str_id(cells[0])
                    reg = u.csv_int(cells[1], 0, 100000000000000)
                    ot = u.csv_int(cells[2], 0, 100000000000000)
                    if rc is None or reg is None or ot is None:
                        return u.inv(tid, "bad_input")
                    rows.append((rc, reg, ot))
            else:
                return u.need(tid, ["payroll_rows"])
            agg = {}
            for rc, reg, ot in rows:
                if rc not in agg:
                    agg[rc] = [0, 0]
                agg[rc][0] += reg
                agg[rc][1] += ot
            classes = []
            total_capped = 0
            audit_prem = 0
            for code in sorted(agg.keys()):
                reg = agg[code][0]
                ot = agg[code][1]
                excl = u.div_he(ot, 3)
                incl = ot - excl
                countable = reg + incl
                capped = countable if cap == 0 or countable <= cap else cap
                prem = u.div_he(capped * rate, 10000)
                total_capped += capped
                audit_prem += prem
                classes.append({"class_code": code, "regular_cents": reg, "ot_cents": ot, "ot_excluded_cents": excl, "countable_payroll_cents": countable, "capped_payroll_cents": capped, "premium_cents": prem})
            est_prem = u.div_he(est * rate, 10000)
            delta = audit_prem - est_prem
            if delta > 0:
                outcome = "additional"
            elif delta < 0:
                outcome = "return"
            else:
                outcome = "no_change"
            return {"task_id": tid, "status": "valid", "class_code": cc, "rate_cents": rate, "classes": classes, "total_capped_payroll_cents": total_capped, "estimated_premium_cents": est_prem, "audit_premium_cents": audit_prem, "audit_delta_cents": delta, "outcome": outcome}
        except Exception:
            return u.inv(tid, "bad_input")

    RENDER_FNS = {
        "gov-ins-uepr-daily-prorata-tie": fn_render_uepr,
        "gov-ins-um-uim-stacking-offset": fn_render_uim,
        "gov-ins-umbrella-underlying-gap": fn_render_umbrella,
        "gov-ins-wc-froi-osha-intake": fn_render_froi,
        "gov-ins-wc-payroll-audit-trueup": fn_render_payroll,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_workers_comp_emr_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        emr_raw = d.get("emr_bp")
        if emr_raw is None:
            missing.append("emr_bp")
        csv_raw = d.get("classes_csv")
        rows_raw = d.get("rows")
        if csv_raw is None and rows_raw is None:
            missing.append("classes_csv")
        if missing:
            return u.need(tid, missing)
        emr = u.int_in(emr_raw, 1, 30000)
        if emr is None:
            return u.inv(tid, "bad_emr")
        manual_sum = 0
        class_count = 0
        if csv_raw is not None:
            if not isinstance(csv_raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(
                csv_raw,
                ("class_code", "payroll_cents", "rate_cents", "active"),
                max_rows=50,
            )
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if len(parsed) == 0:
                return u.inv(tid, "no_classes")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                code = u.str_id(row[0], cap=16)
                if code is None:
                    return u.inv(tid, "bad_row")
                payroll = u.csv_int(row[1], 0, 1000000000000)
                if payroll is None:
                    return u.inv(tid, "bad_row")
                rate = u.csv_int(row[2], 0, 1000000000)
                if rate is None:
                    return u.inv(tid, "bad_row")
                active = u.csv_bool(row[3])
                if active is None:
                    return u.inv(tid, "bad_row")
                if active:
                    manual_sum += u.div_he(payroll * rate, 10000)
                    class_count += 1
        else:
            if not isinstance(rows_raw, list):
                return u.inv(tid, "bad_rows")
            if len(rows_raw) == 0:
                return u.inv(tid, "no_classes")
            for item in rows_raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                code = u.str_id(item.get("class_code"), cap=16)
                if code is None:
                    return u.inv(tid, "bad_row")
                payroll = u.int_in(item.get("payroll_cents"), 0, 1000000000000)
                if payroll is None:
                    return u.inv(tid, "bad_row")
                rate = u.int_in(item.get("rate_cents"), 0, 1000000000)
                if rate is None:
                    return u.inv(tid, "bad_row")
                active = item.get("active")
                if not isinstance(active, bool):
                    return u.inv(tid, "bad_row")
                if active:
                    manual_sum += u.div_he(payroll * rate, 10000)
                    class_count += 1
        if class_count == 0:
            return u.inv(tid, "no_classes")
        min_raw = d.get("min_premium_cents")
        min_prem = 0
        if min_raw is not None:
            min_prem = u.int_in(min_raw, 0, 1000000000000000)
            if min_prem is None:
                return u.inv(tid, "bad_min")
        manual = manual_sum if manual_sum >= min_prem else min_prem
        total = u.div_he(manual * emr, 10000)
        exp_raw = d.get("expected_total_cents")
        if exp_raw is not None:
            expected = u.int_in(exp_raw, 0, 1000000000000000)
            if expected is None:
                return u.inv(tid, "bad_expected")
            if expected != total:
                return u.inv(tid, "premium_mismatch")
        return {
            "task_id": tid,
            "status": "valid",
            "manual_premium_cents": manual,
            "emr_adjusted_total_cents": total,
            "class_count": class_count,
        }

    RENDER_FNS = {"workers-comp-emr-audit": fn_render_workers_comp_emr_audit}

    _DEV_CSV = "class_code,payroll_cents,rate_cents,active\n8810,1000000,150,true"

    _HELD_CSV = "class_code,payroll_cents,rate_cents,active\n8742,2000000,200,true"

    _PROBE_CSV = "class_code,payroll_cents,rate_cents,active\n8810,500000,125,true"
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
