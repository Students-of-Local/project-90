#!/usr/bin/env python3
"""Deterministic renderer for broker-commission-split."""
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
  "broker-commission-split": "broker-commission-split",
  "claim-payout-coinsurance": "claim-payout-coinsurance",
  "fnol-claim-intake-json": "fnol-claim-intake-json",
  "gov-ins-acord125-app-validate": "gov-ins-acord125-app-validate",
  "gov-ins-acord126-gl-exposure-chk": "gov-ins-acord126-gl-exposure-chk",
  "gov-ins-acord130-wc-state-class": "gov-ins-acord130-wc-state-class",
  "gov-ins-acord140-sov-tiv-tieout": "gov-ins-acord140-sov-tiv-tieout",
  "gov-ins-acord25-gl-wc-auto-gate": "gov-ins-acord25-gl-wc-auto-gate",
  "gov-ins-acord27-mortgagee-check": "gov-ins-acord27-mortgagee-check",
  "gov-ins-acord28-comm-prop-audit": "gov-ins-acord28-comm-prop-audit",
  "gov-ins-adjuster-reserve-auth": "gov-ins-adjuster-reserve-auth",
  "gov-ins-agency-eo-bind-file-qa": "gov-ins-agency-eo-bind-file-qa",
  "gov-ins-agency-vs-direct-bill": "gov-ins-agency-vs-direct-bill",
  "gov-ins-agreed-value-waiver-chk": "gov-ins-agreed-value-waiver-chk",
  "gov-ins-alae-to-loss-ratio-lob": "gov-ins-alae-to-loss-ratio-lob",
  "gov-ins-ded-sublimit-coins-order": "gov-ins-ded-sublimit-coins-order",
  "gov-ins-diminished-value-17c": "gov-ins-diminished-value-17c",
  "gov-ins-driver-exclusion-verify": "gov-ins-driver-exclusion-verify",
  "gov-ins-endorsement-cg2010-audit": "gov-ins-endorsement-cg2010-audit",
  "gov-ins-erisa-5500-sched-a": "gov-ins-erisa-5500-sched-a"
}
REQ_FIELDS = {
  "broker-commission-split": [
    "policy_premium_cents",
    "commission_rate_bps",
    "gross_commission_cents",
    "splits"
  ],
  "claim-payout-coinsurance": [
    "covered_loss_cents",
    "deductible_cents",
    "coinsurance_bps",
    "sublimit_cents",
    "policy_limit_cents",
    "oop_max_cents"
  ],
  "fnol-claim-intake-json": [
    "policy_number",
    "loss_datetime",
    "location",
    "involved_parties",
    "damage_category",
    "police_report"
  ],
  "gov-ins-acord125-app-validate": [
    "fein",
    "entity_type",
    "naics_code",
    "sic_code",
    "loss_years",
    "loss_total_cents",
    "named_insured",
    "schedule",
    "prior_carrier"
  ],
  "gov-ins-acord126-gl-exposure-chk": [
    "schedule"
  ],
  "gov-ins-acord130-wc-state-class": [
    "state",
    "class_code",
    "employee_count",
    "annual_remuneration",
    "officer_count",
    "officer_payroll",
    "officer_excluded"
  ],
  "gov-ins-acord140-sov-tiv-tieout": [
    "policy_number"
  ],
  "gov-ins-acord25-gl-wc-auto-gate": [
    "holder",
    "wording",
    "eff",
    "exp",
    "asof",
    "each",
    "agg",
    "auto",
    "wc",
    "rating"
  ],
  "gov-ins-acord27-mortgagee-check": [
    "clause",
    "loan_no",
    "loan_amt",
    "dw_rcv",
    "wh_ded",
    "wind",
    "hail"
  ],
  "gov-ins-acord28-comm-prop-audit": [
    "bldg",
    "bpp",
    "bi",
    "value",
    "coins",
    "rcv_box",
    "ord_law"
  ],
  "gov-ins-adjuster-reserve-auth": [
    "claim",
    "paid",
    "reserve",
    "tier",
    "cap"
  ],
  "gov-ins-agency-eo-bind-file-qa": [
    "policy",
    "signed_app",
    "um_uim",
    "binder",
    "declined_quote"
  ],
  "gov-ins-agency-vs-direct-bill": [
    "rows"
  ],
  "gov-ins-agreed-value-waiver-chk": [
    "policy",
    "av_exp",
    "loss_dt",
    "loss",
    "value",
    "limit",
    "coins_pct"
  ],
  "gov-ins-alae-to-loss-ratio-lob": [
    "rows"
  ],
  "gov-ins-ded-sublimit-coins-order": [
    "loss_cents",
    "coins_pct",
    "ded_cents",
    "sublimit_cents",
    "order"
  ],
  "gov-ins-diminished-value-17c": [
    "nada_cents",
    "severity_bp",
    "mileage_bp"
  ],
  "gov-ins-driver-exclusion-verify": [
    "driver_dl",
    "driver_dob",
    "listed_dls",
    "listed_dobs",
    "excluded_dls",
    "household_member",
    "permissive_use"
  ],
  "gov-ins-endorsement-cg2010-audit": [
    "ai_ongoing",
    "ai_completed",
    "primary_noncontributory",
    "waiver_subrogation"
  ],
  "gov-ins-erisa-5500-sched-a": [
    "lives",
    "premiums_cents",
    "claims_cents",
    "retention_cents",
    "commissions_cents",
    "fees_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "broker-commission-split": [
    "commission_rate_bps",
    "gross_commission_cents",
    "policy_premium_cents",
    "splits",
    "splits_csv"
  ],
  "claim-payout-coinsurance": [
    "coinsurance_bps",
    "covered_loss_cents",
    "deductible_cents",
    "oop_max_cents",
    "policy_limit_cents",
    "sublimit_cents"
  ],
  "fnol-claim-intake-json": [
    "damage_category",
    "involved_parties",
    "location",
    "loss_datetime",
    "police_report",
    "policy_number"
  ],
  "gov-ins-acord125-app-validate": [
    "entity_type",
    "fein",
    "loss_total_cents",
    "loss_years",
    "naics_code",
    "named_insured",
    "prior_carrier",
    "schedule",
    "sic_code"
  ],
  "gov-ins-acord126-gl-exposure-chk": [
    "schedule"
  ],
  "gov-ins-acord130-wc-state-class": [
    "annual_remuneration",
    "class_code",
    "employee_count",
    "officer_count",
    "officer_excluded",
    "officer_payroll",
    "state"
  ],
  "gov-ins-acord140-sov-tiv-tieout": [
    "locations",
    "locations_csv",
    "policy_number"
  ],
  "gov-ins-acord25-gl-wc-auto-gate": [
    "agg",
    "asof",
    "auto",
    "each",
    "eff",
    "exp",
    "holder",
    "rating",
    "wc",
    "wording"
  ],
  "gov-ins-acord27-mortgagee-check": [
    "clause",
    "dw_rcv",
    "hail",
    "loan_amt",
    "loan_no",
    "wh_ded",
    "wind"
  ],
  "gov-ins-acord28-comm-prop-audit": [
    "bi",
    "bldg",
    "bpp",
    "coins",
    "ord_law",
    "rcv_box",
    "value"
  ],
  "gov-ins-adjuster-reserve-auth": [
    "cap",
    "claim",
    "paid",
    "reserve",
    "tier"
  ],
  "gov-ins-agency-eo-bind-file-qa": [
    "binder",
    "declined_quote",
    "policy",
    "signed_app",
    "um_uim"
  ],
  "gov-ins-agency-vs-direct-bill": [
    "rows",
    "rows_csv"
  ],
  "gov-ins-agreed-value-waiver-chk": [
    "av_exp",
    "coins_pct",
    "limit",
    "loss",
    "loss_dt",
    "policy",
    "value"
  ],
  "gov-ins-alae-to-loss-ratio-lob": [
    "rows",
    "rows_csv"
  ],
  "gov-ins-ded-sublimit-coins-order": [
    "coins_pct",
    "ded_cents",
    "loss_cents",
    "order",
    "sublimit_cents"
  ],
  "gov-ins-diminished-value-17c": [
    "mileage_bp",
    "nada_cents",
    "severity_bp"
  ],
  "gov-ins-driver-exclusion-verify": [
    "driver_dl",
    "driver_dob",
    "excluded_dls",
    "household_member",
    "listed_dls",
    "listed_dobs",
    "permissive_use"
  ],
  "gov-ins-endorsement-cg2010-audit": [
    "ai_completed",
    "ai_ongoing",
    "primary_noncontributory",
    "waiver_subrogation"
  ],
  "gov-ins-erisa-5500-sched-a": [
    "claims_cents",
    "commissions_cents",
    "fees_cents",
    "lives",
    "premiums_cents",
    "retention_cents"
  ]
}.items()}
CSV_MODES = {
  "broker-commission-split": [
    "splits",
    "splits_csv"
  ],
  "gov-ins-acord140-sov-tiv-tieout": [
    "locations",
    "locations_csv"
  ],
  "gov-ins-agency-vs-direct-bill": [
    "rows",
    "rows_csv"
  ],
  "gov-ins-alae-to-loss-ratio-lob": [
    "rows",
    "rows_csv"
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
    def fn_render_broker(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("policy_premium_cents", "commission_rate_bps", "gross_commission_cents") if k not in d]
        has_json = "splits" in d
        has_csv = "splits_csv" in d
        if not has_json and not has_csv:
            missing.append("splits")
        if missing:
            return u.need(tid, sorted(missing))
        premium = u.int_in(d.get("policy_premium_cents"), 0, 10**12)
        rate = u.int_in(d.get("commission_rate_bps"), 0, 10000)
        gross = u.int_in(d.get("gross_commission_cents"), 0, 10**12)
        if premium is None or rate is None or gross is None:
            return u.inv(tid, "bad_int")
        if u.div_he(premium * rate, 10000) != gross:
            return u.inv(tid, "gross_commission_mismatch")
        splits = []
        if has_csv:
            raw = d.get("splits_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_splits_csv")
            rows = u.parse_csv(raw, ("producer", "split_bps"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_splits_csv")
            if not rows:
                return u.inv(tid, "empty_splits")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_splits_csv")
                prod = u.str_id(row[0], cap=80)
                bps = u.csv_int(row[1], 0, 10000)
                if prod is None or bps is None:
                    return u.inv(tid, "bad_splits_csv")
                splits.append({"producer": prod, "split_bps": bps})
        else:
            raw_splits = d.get("splits")
            if not isinstance(raw_splits, list) or len(raw_splits) == 0:
                return u.inv(tid, "bad_splits")
            for item in raw_splits:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_splits")
                prod = u.str_id(item.get("producer"), cap=80)
                bps = u.int_in(item.get("split_bps"), 0, 10000)
                if prod is None or bps is None:
                    return u.inv(tid, "bad_splits")
                splits.append({"producer": prod, "split_bps": bps})
        total_bps = sum(s["split_bps"] for s in splits)
        if total_bps != 10000:
            return u.inv(tid, "split_sum_not_100")
        ledger = []
        allocated = 0
        for i, s in enumerate(splits):
            if i == len(splits) - 1:
                cents = gross - allocated
            else:
                cents = u.div_he(gross * s["split_bps"], 10000)
                allocated += cents
            ledger.append({"producer": s["producer"], "split_bps": s["split_bps"], "commission_cents": cents})
        return {"task_id": tid, "status": "valid", "policy_premium_cents": premium, "commission_rate_bps": rate, "gross_commission_cents": gross, "splits_total_bps": total_bps, "ledger": ledger}

    def fn_render_claim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("covered_loss_cents", "deductible_cents", "coinsurance_bps", "sublimit_cents", "policy_limit_cents", "oop_max_cents")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        loss = u.int_in(d.get("covered_loss_cents"), 0, 10**12)
        ded = u.int_in(d.get("deductible_cents"), 0, 10**12)
        coins = u.int_in(d.get("coinsurance_bps"), 0, 10000)
        sub = u.int_in(d.get("sublimit_cents"), 0, 10**12)
        limit = u.int_in(d.get("policy_limit_cents"), 0, 10**12)
        oop = u.int_in(d.get("oop_max_cents"), 0, 10**12)
        if loss is None or ded is None or coins is None or sub is None or limit is None or oop is None:
            return u.inv(tid, "bad_int")
        after = loss - ded if loss > ded else 0
        insurer = u.div_he(after * coins, 10000)
        cap = sub if sub < limit else limit
        if insurer > cap:
            insurer = cap
        insured = loss - insurer
        if insured > oop:
            insured = oop
            insurer = loss - insured
            if insurer > cap:
                insurer = cap
            insured = loss - insurer
        if insurer + insured != loss:
            return u.inv(tid, "tieout_failed")
        return {"task_id": tid, "status": "valid", "covered_loss_cents": loss, "deductible_cents": ded, "coinsurance_bps": coins, "insurer_paid_cents": insurer, "insured_paid_cents": insured}

    def fn_render_fnol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("policy_number", "loss_datetime", "location", "involved_parties", "damage_category", "police_report")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        pol = u.str_id(d.get("policy_number"), cap=80)
        loc = u.str_id(d.get("location"), cap=120)
        if pol is None or loc is None:
            return u.inv(tid, "bad_string")
        dt_raw = d.get("loss_datetime")
        if not isinstance(dt_raw, str) or not dt_raw.isascii() or len(dt_raw) != 19 or dt_raw[10] != "T":
            return u.inv(tid, "bad_datetime")
        import datetime
        try:
            dt = datetime.datetime.strptime(dt_raw, "%Y-%m-%dT%H:%M:%S")
        except Exception:
            return u.inv(tid, "bad_datetime")
        if dt.strftime("%Y-%m-%dT%H:%M:%S") != dt_raw:
            return u.inv(tid, "bad_datetime")
        parties = d.get("involved_parties")
        if not isinstance(parties, list) or len(parties) == 0 or len(parties) > 50:
            return u.inv(tid, "bad_parties")
        clean = []
        for p in parties:
            s = u.str_id(p, cap=80)
            if s is None:
                return u.inv(tid, "bad_parties")
            clean.append(s)
        cat = d.get("damage_category")
        if not isinstance(cat, str) or cat not in {"collision", "fire", "water", "theft", "liability", "other"}:
            return u.inv(tid, "bad_damage_category")
        pr = d.get("police_report")
        if not isinstance(pr, bool):
            return u.inv(tid, "bad_police_report")
        return {"task_id": tid, "status": "valid", "policy_number": pol, "loss_datetime": dt_raw, "location": loc, "involved_parties": clean, "damage_category": cat, "police_report": pr}

    def fn_render_acord125(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("fein", "entity_type", "naics_code", "sic_code", "loss_years", "loss_total_cents", "named_insured", "schedule", "prior_carrier")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        fein_raw = d.get("fein")
        if not isinstance(fein_raw, str) or not fein_raw.isascii():
            return u.inv(tid, "bad_fein")
        if len(fein_raw) == 10 and fein_raw[2] == "-":
            digits = fein_raw[0:2] + fein_raw[3:]
        elif len(fein_raw) == 9 and "-" not in fein_raw:
            digits = fein_raw
        else:
            return u.inv(tid, "bad_fein")
        if len(digits) != 9 or not digits.isdigit():
            return u.inv(tid, "bad_fein")
        ent = d.get("entity_type")
        if not isinstance(ent, str) or ent not in {"LLC", "Corporation", "Partnership", "Sole Proprietor"}:
            return u.inv(tid, "bad_entity_type")
        naics = d.get("naics_code")
        if not isinstance(naics, str) or not naics.isascii() or len(naics) != 6 or not naics.isdigit():
            return u.inv(tid, "bad_naics")
        sic = d.get("sic_code")
        if not isinstance(sic, str) or not sic.isascii() or len(sic) != 4 or not sic.isdigit():
            return u.inv(tid, "bad_sic")
        ly = u.int_in(d.get("loss_years"), 0, 100)
        if ly is None:
            return u.inv(tid, "bad_loss_years")
        if ly != 5:
            return u.inv(tid, "loss_years_not_5")
        lt = u.int_in(d.get("loss_total_cents"), 0, 10**12)
        if lt is None:
            return u.inv(tid, "bad_loss_total")
        insured = u.str_id(d.get("named_insured"), cap=80)
        carrier = u.str_id(d.get("prior_carrier"), cap=80)
        if insured is None or carrier is None:
            return u.inv(tid, "bad_string")
        sched = d.get("schedule")
        if not isinstance(sched, list) or len(sched) == 0 or len(sched) > 50:
            return u.inv(tid, "bad_schedule")
        clean = []
        seen = set()
        for x in sched:
            if not isinstance(x, str):
                return u.inv(tid, "bad_schedule")
            s = u.str_id(x, cap=80)
            if s is None or s in seen:
                return u.inv(tid, "bad_schedule")
            seen.add(s)
            clean.append(s)
        if insured not in seen:
            return u.inv(tid, "named_insured_not_in_schedule")
        return {"task_id": tid, "status": "valid", "fein": digits, "entity_type": ent, "naics_code": naics, "sic_code": sic, "loss_years": ly, "loss_total_cents": lt, "loss_avg_cents": u.div_he(lt, 5), "named_insured": insured, "schedule_count": len(clean), "prior_carrier": carrier}

    def fn_render_acord126(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "schedule" not in d:
            return u.need(tid, ["schedule"])
        sched = d.get("schedule")
        if not isinstance(sched, list) or len(sched) == 0 or len(sched) > 50:
            return u.inv(tid, "bad_schedule")
        mandated = {"18465": "sales", "88147": "payroll", "61210": "area"}
        rows = []
        total = 0
        for item in sched:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_row")
            code = u.str_id(item.get("class_code"), cap=80)
            basis = item.get("basis")
            if code is None or not isinstance(basis, str):
                return u.inv(tid, "bad_row")
            if code not in mandated:
                return u.inv(tid, "unknown_class_code")
            if basis != mandated[code]:
                return u.inv(tid, "basis_mismatch")
            exp = u.int_in(item.get("exposure"), 1, 10**12)
            if exp is None:
                return u.inv(tid, "bad_exposure")
            total += exp
            rows.append({"class_code": code, "basis": basis, "exposure": exp})
        return {"task_id": tid, "status": "valid", "schedule_count": len(rows), "total_exposure": total, "schedule": rows}

    RENDER_FNS = {
        "broker-commission-split": fn_render_broker,
        "claim-payout-coinsurance": fn_render_claim,
        "fnol-claim-intake-json": fn_render_fnol,
        "gov-ins-acord125-app-validate": fn_render_acord125,
        "gov-ins-acord126-gl-exposure-chk": fn_render_acord126,
    }
    return RENDER_FNS


def _init_b1():
    def render_130(tid, d, u):
        req = ("state", "class_code", "employee_count", "annual_remuneration", "officer_count", "officer_payroll", "officer_excluded")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        st = u.str_id(d.get("state"), cap=2)
        cc = u.str_id(d.get("class_code"), cap=8)
        if st is None or len(st) != 2 or not st.isalpha() or not st.isupper():
            return u.inv(tid, "state")
        if cc is None or not cc.isdigit():
            return u.inv(tid, "class_code")
        ec = u.int_in(d.get("employee_count"), 0, 100000)
        ar = u.int_in(d.get("annual_remuneration"), 0, 1000000000000)
        oc = u.int_in(d.get("officer_count"), 0, 1000)
        op = u.int_in(d.get("officer_payroll"), 0, 1000000000000)
        oe = d.get("officer_excluded")
        if ec is None or ar is None or oc is None or op is None or not isinstance(oe, bool):
            return u.inv(tid, "fields")
        if oc > ec or op > ar:
            return u.inv(tid, "payroll_tie")
        if oe:
            if oc != 0 or op != 0:
                return u.inv(tid, "officer_cap")
            avg = 0
        else:
            if oc == 0 and op != 0:
                return u.inv(tid, "officer_cap")
            if oc > 0 and (op < oc * 15000 or op > oc * 500000):
                return u.inv(tid, "officer_cap")
            avg = u.div_he(op, oc) if oc else 0
        return {"task_id": tid, "status": "valid", "covered_employees": ec - (oc if oe else 0), "officer_avg": avg}

    def render_140(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["policy_number"])
        if "policy_number" not in d or d.get("policy_number") is None:
            return u.need(tid, ["policy_number"])
        if u.str_id(d.get("policy_number"), cap=40) is None:
            return u.inv(tid, "policy_number")
        allowed = ("frame", "joisted_masonry", "non_combustible", "fire_resistive")
        rows = []
        if "locations" in d and d.get("locations") is not None:
            locs = d.get("locations")
            if not isinstance(locs, list) or not locs or len(locs) > 50:
                return u.inv(tid, "locations")
            for it in locs:
                if not isinstance(it, dict):
                    return u.inv(tid, "location")
                b = u.int_in(it.get("building"), 0, 1000000000000)
                p = u.int_in(it.get("bpp"), 0, 1000000000000)
                bi = u.int_in(it.get("bi"), 0, 1000000000000)
                tiv = u.int_in(it.get("tiv"), 0, 1000000000000)
                sq = u.int_in(it.get("sqft"), 1, 1000000000)
                if b is None or p is None or bi is None or tiv is None or sq is None:
                    return u.inv(tid, "numbers")
                cs = it.get("construction")
                if not isinstance(cs, str) or cs.strip().lower() not in allowed:
                    return u.inv(tid, "cope")
                if not isinstance(it.get("sprinkler"), bool):
                    return u.inv(tid, "cope")
                rows.append((b, p, bi, tiv, sq))
        elif "locations_csv" in d and d.get("locations_csv") is not None:
            raw = d.get("locations_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "csv")
            prs = u.parse_csv(raw, ("loc", "building", "bpp", "bi", "tiv", "sqft", "construction", "sprinkler"), max_rows=50)
            if prs is None or not prs or len(prs) > 50:
                return u.inv(tid, "csv")
            for row in prs:
                if not isinstance(row, (list, tuple)) or len(row) != 8:
                    return u.inv(tid, "csv")
                b = u.csv_int(row[1], 0, 1000000000000)
                p = u.csv_int(row[2], 0, 1000000000000)
                bi = u.csv_int(row[3], 0, 1000000000000)
                tiv = u.csv_int(row[4], 0, 1000000000000)
                sq = u.csv_int(row[5], 1, 1000000000)
                sp = u.csv_bool(row[7])
                if b is None or p is None or bi is None or tiv is None or sq is None or sp is None:
                    return u.inv(tid, "numbers")
                cs = row[6].strip().lower() if isinstance(row[6], str) else None
                if cs not in allowed:
                    return u.inv(tid, "cope")
                rows.append((b, p, bi, tiv, sq))
        else:
            return u.need(tid, ["locations", "locations_csv"])
        total = 0
        max_psf = 0
        for b, p, bi, tiv, sq in rows:
            if b + p + bi != tiv:
                return u.inv(tid, "tiv_mismatch")
            psf = u.div_he(tiv, sq)
            if psf < 20 or psf > 2000:
                return u.inv(tid, "psf_bound")
            total += tiv
            if psf > max_psf:
                max_psf = psf
        return {"task_id": tid, "status": "valid", "location_count": len(rows), "total_tiv": total, "max_psf": max_psf}

    def render_25(tid, d, u):
        req = ("holder", "wording", "eff", "exp", "asof", "each", "agg", "auto", "wc", "rating")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        holder = u.str_id(d.get("holder"), cap=80)
        wording = u.str_id(d.get("wording"), cap=200)
        if holder is None:
            return u.inv(tid, "holder")
        if wording is None or "certificate holder" not in wording.lower():
            return u.inv(tid, "wording")
        eff = u.parse_date(d.get("eff"))
        exp = u.parse_date(d.get("exp"))
        asof = u.parse_date(d.get("asof"))
        if eff is None or exp is None or asof is None:
            return u.inv(tid, "dates")
        if not (eff < exp and eff <= asof <= exp):
            return u.inv(tid, "dates")
        rating = u.str_id(d.get("rating"), cap=4)
        if rating is None or rating not in ("A++", "A+", "A", "A-"):
            return u.inv(tid, "rating")
        each = u.int_in(d.get("each"), 0, 1000000000000)
        agg = u.int_in(d.get("agg"), 0, 1000000000000)
        auto = u.int_in(d.get("auto"), 0, 1000000000000)
        wc = u.int_in(d.get("wc"), 0, 1000000000000)
        if each is None or agg is None or auto is None or wc is None:
            return u.inv(tid, "limits")
        if each < 1000000 or agg < each or auto < 1000000 or wc < 500000:
            return u.inv(tid, "limits")
        return {"task_id": tid, "status": "valid", "days_left": (exp - asof).days, "gl_ok": True, "limit_total": each + agg + auto + wc}

    def render_27(tid, d, u):
        req = ("clause", "loan_no", "loan_amt", "dw_rcv", "wh_ded", "wind", "hail")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        clause = u.str_id(d.get("clause"), cap=200)
        loan_no = u.str_id(d.get("loan_no"), cap=60)
        if clause is None:
            return u.inv(tid, "clause")
        cu = clause.upper()
        if "ISAOA" not in cu or "ATIMA" not in cu:
            return u.inv(tid, "clause")
        if loan_no is None:
            return u.inv(tid, "loan_no")
        la = u.int_in(d.get("loan_amt"), 0, 1000000000000)
        rc = u.int_in(d.get("dw_rcv"), 0, 1000000000000)
        if la is None or rc is None:
            return u.inv(tid, "amounts")
        if rc < la:
            return u.inv(tid, "rcv_short")
        dd = u.int_in(d.get("wh_ded"), 0, 1000000000)
        if dd is None:
            return u.inv(tid, "deductible")
        if dd > 5000:
            return u.inv(tid, "deductible")
        w = d.get("wind")
        h = d.get("hail")
        if not isinstance(w, bool) or not isinstance(h, bool):
            return u.inv(tid, "peril")
        if not w or not h:
            return u.inv(tid, "peril")
        return {"task_id": tid, "status": "valid", "coverage_excess": rc - la, "deductible": dd}

    def render_28(tid, d, u):
        req = ("bldg", "bpp", "bi", "value", "coins", "rcv_box", "ord_law")
        if not isinstance(d, dict):
            return u.need(tid, sorted(req))
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        bl = u.int_in(d.get("bldg"), 1, 1000000000000)
        bp = u.int_in(d.get("bpp"), 0, 1000000000000)
        bi = u.int_in(d.get("bi"), 1, 1000000000000)
        val = u.int_in(d.get("value"), 1, 1000000000000)
        if bl is None or bp is None or bi is None or val is None:
            return u.inv(tid, "limits")
        coins = u.str_id(d.get("coins"), cap=8)
        if coins is None:
            return u.inv(tid, "coinsurance")
        cn = coins.lower()
        if cn not in ("80", "90", "100", "agreed"):
            return u.inv(tid, "coinsurance")
        rc = d.get("rcv_box")
        ol = d.get("ord_law")
        if not isinstance(rc, bool) or not isinstance(ol, bool):
            return u.inv(tid, "endorsement")
        if not rc:
            return u.inv(tid, "valuation")
        if not ol:
            return u.inv(tid, "ordinance")
        if cn == "agreed":
            ok = True
        else:
            ok = (bl + bp) * 100 >= val * int(cn)
        if not ok:
            return u.inv(tid, "coinsurance")
        return {"task_id": tid, "status": "valid", "total_limit": bl + bp + bi, "coinsurance_ok": True}

    RENDER_FNS = {
        "gov-ins-acord130-wc-state-class": render_130,
        "gov-ins-acord140-sov-tiv-tieout": render_140,
        "gov-ins-acord25-gl-wc-auto-gate": render_25,
        "gov-ins-acord27-mortgagee-check": render_27,
        "gov-ins-acord28-comm-prop-audit": render_28,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_reserve(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            req = ("claim", "paid", "reserve", "tier", "cap")
            miss = []
            for k in req:
                if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                    miss.append(k)
            if miss:
                return u.need(tid, miss)
            claim = u.str_id(d.get("claim"), 80)
            paid = u.int_in(d.get("paid"), 0, 10**15)
            res = u.int_in(d.get("reserve"), 0, 10**15)
            tier = d.get("tier")
            cap = u.int_in(d.get("cap"), 0, 10**15)
            if not isinstance(tier, str) or tier not in ("desk", "supervisor", "vp"):
                return u.inv(tid, "invalid_input")
            if claim is None or paid is None or res is None or cap is None:
                return u.inv(tid, "invalid_input")
            total = paid + res
            over = total - cap
            if over < 0:
                over = 0
            return {"task_id": tid, "status": "valid", "incurred_cents": total,
                    "authorized": total <= cap, "overage_cents": over}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_render_eo(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            req = ("policy", "signed_app", "um_uim", "binder", "declined_quote")
            miss = []
            for k in req:
                if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                    miss.append(k)
            if miss:
                return u.need(tid, miss)
            policy = u.str_id(d.get("policy"), 80)
            flags = [d.get("signed_app"), d.get("um_uim"), d.get("binder"), d.get("declined_quote")]
            if policy is None:
                return u.inv(tid, "invalid_input")
            for f in flags:
                if not isinstance(f, bool):
                    return u.inv(tid, "invalid_input")
            miss_count = 0
            for f in flags:
                if f is False:
                    miss_count += 1
            return {"task_id": tid, "status": "valid", "issue_ready": miss_count == 0,
                    "missing_count": miss_count}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_render_bill(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            header = ("p", "g", "n", "e", "c", "ag", "an", "ae", "ac", "ab")
            raw = d.get("rows_csv")
            parsed = []
            if raw is not None and not (isinstance(raw, str) and raw == ""):
                if not isinstance(raw, str):
                    return u.inv(tid, "invalid_input")
                table = u.parse_csv(raw, header)
                if not isinstance(table, list) or len(table) < 1 or len(table) > 50:
                    return u.inv(tid, "invalid_input")
                for row in table:
                    if not isinstance(row, list) or len(row) != 10:
                        return u.inv(tid, "invalid_input")
                    p = u.str_id(row[0], 80)
                    vals = [u.csv_int(row[i], 0, 10**15) for i in range(1, 9)]
                    ab = u.csv_bool(row[9])
                    if p is None or ab is None or any(v is None for v in vals):
                        return u.inv(tid, "invalid_input")
                    parsed.append((p, vals, ab))
            elif "rows" in d and d.get("rows") is not None:
                rows = d.get("rows")
                if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                    return u.inv(tid, "invalid_input")
                for item in rows:
                    if not isinstance(item, dict):
                        return u.inv(tid, "invalid_input")
                    p = u.str_id(item.get("p"), 80)
                    vals = [u.int_in(item.get(k), 0, 10**15) for k in ("g", "n", "e", "c", "ag", "an", "ae", "ac")]
                    ab = item.get("ab")
                    if p is None or not isinstance(ab, bool) or any(v is None for v in vals):
                        return u.inv(tid, "invalid_input")
                    parsed.append((p, vals, ab))
            else:
                return u.need(tid, ["rows"])
            disc = 0
            agency_rows = 0
            tied = True
            for p, vals, ab in parsed:
                pairs = ((vals[0], vals[4]), (vals[1], vals[5]), (vals[2], vals[6]), (vals[3], vals[7]))
                for x, y in pairs:
                    if x != y:
                        disc += 1
                        tied = False
                if ab:
                    agency_rows += 1
            return {"task_id": tid, "status": "valid", "row_count": len(parsed), "tied": tied,
                    "discrepancy_fields": disc, "agency_rows": agency_rows}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_render_agreed(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            req = ("policy", "av_exp", "loss_dt", "loss", "value", "limit", "coins_pct")
            miss = []
            for k in req:
                if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                    miss.append(k)
            if miss:
                return u.need(tid, miss)
            policy = u.str_id(d.get("policy"), 80)
            av_exp = u.parse_date(d.get("av_exp"))
            loss_dt = u.parse_date(d.get("loss_dt"))
            loss = u.int_in(d.get("loss"), 0, 10**15)
            value = u.int_in(d.get("value"), 1, 10**15)
            limit = u.int_in(d.get("limit"), 0, 10**15)
            cp = u.int_in(d.get("coins_pct"), 80, 90)
            if policy is None or av_exp is None or loss_dt is None or loss is None:
                return u.inv(tid, "invalid_input")
            if value is None or limit is None or cp is None or (cp != 80 and cp != 90):
                return u.inv(tid, "invalid_input")
            waived = loss_dt <= av_exp
            if waived:
                penalty = 0
            else:
                required = u.div_he(value * cp, 100)
                if limit >= required:
                    penalty = 0
                else:
                    penalty = u.div_he(loss * (required - limit), required)
            return {"task_id": tid, "status": "valid", "waiver_applied": waived,
                    "penalty_cents": penalty, "payable_cents": min(limit, loss - penalty)}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_render_alae(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            header = ("lob", "ind", "med", "def", "adj", "exp", "prem", "closed")
            raw = d.get("rows_csv")
            parsed = []
            if raw is not None and not (isinstance(raw, str) and raw == ""):
                if not isinstance(raw, str):
                    return u.inv(tid, "invalid_input")
                table = u.parse_csv(raw, header)
                if not isinstance(table, list) or len(table) < 1 or len(table) > 50:
                    return u.inv(tid, "invalid_input")
                for row in table:
                    if not isinstance(row, list) or len(row) != 8:
                        return u.inv(tid, "invalid_input")
                    lob = u.str_id(row[0], 80)
                    vals = [u.csv_int(row[i], 0, 10**15) for i in range(1, 7)]
                    closed = u.csv_bool(row[7])
                    if lob is None or closed is None or any(v is None for v in vals):
                        return u.inv(tid, "invalid_input")
                    parsed.append((lob, vals, closed))
            elif "rows" in d and d.get("rows") is not None:
                rows = d.get("rows")
                if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                    return u.inv(tid, "invalid_input")
                for item in rows:
                    if not isinstance(item, dict):
                        return u.inv(tid, "invalid_input")
                    lob = u.str_id(item.get("lob"), 80)
                    vals = [u.int_in(item.get(k), 0, 10**15) for k in ("ind", "med", "def", "adj", "exp", "prem")]
                    closed = item.get("closed")
                    if lob is None or not isinstance(closed, bool) or any(v is None for v in vals):
                        return u.inv(tid, "invalid_input")
                    parsed.append((lob, vals, closed))
            else:
                return u.need(tid, ["rows"])
            t_ind = t_med = t_def = t_adj = t_exp = t_prem = 0
            for lob, vals, closed in parsed:
                t_ind += vals[0]
                t_med += vals[1]
                t_def += vals[2]
                t_adj += vals[3]
                t_exp += vals[4]
                t_prem += vals[5]
            pure = t_ind + t_med
            alae = t_def + t_adj
            if t_prem <= 0 or pure <= 0:
                return u.inv(tid, "invalid_input")
            loss_bps = u.div_he((pure + alae) * 10000, t_prem)
            exp_bps = u.div_he(t_exp * 10000, t_prem)
            return {"task_id": tid, "status": "valid", "row_count": len(parsed),
                    "pure_loss_cents": pure, "alae_cents": alae, "premium_cents": t_prem,
                    "expense_cents": t_exp, "alae_to_loss_bps": u.div_he(alae * 10000, pure),
                    "loss_ratio_bps": loss_bps, "expense_ratio_bps": exp_bps,
                    "combined_ratio_bps": loss_bps + exp_bps}
        except Exception:
            return u.inv(tid, "invalid_input")

    RENDER_FNS = {
        "gov-ins-adjuster-reserve-auth": fn_render_reserve,
        "gov-ins-agency-eo-bind-file-qa": fn_render_eo,
        "gov-ins-agency-vs-direct-bill": fn_render_bill,
        "gov-ins-agreed-value-waiver-chk": fn_render_agreed,
        "gov-ins-alae-to-loss-ratio-lob": fn_render_alae,
    }
    return RENDER_FNS


def _init_b3():
    def fn_order_coins(tid, d, u):
        fields = ("loss_cents", "coins_pct", "ded_cents", "sublimit_cents", "order")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        loss = u.int_in(d["loss_cents"], 0, 10**15)
        coins = u.int_in(d["coins_pct"], 0, 100)
        ded = u.int_in(d["ded_cents"], 0, 10**15)
        sub = u.int_in(d["sublimit_cents"], 1, 10**15)
        order = u.str_id(d["order"])
        if loss is None or coins is None or ded is None or sub is None or order is None:
            return u.inv(tid, "bad_field")
        if order == "coins_ded_sub":
            amt = u.div_he(loss * coins, 100)
            amt = amt - ded
            if amt < 0:
                amt = 0
            if amt > sub:
                amt = sub
        elif order == "ded_coins_sub":
            amt = loss - ded
            if amt < 0:
                amt = 0
            amt = u.div_he(amt * coins, 100)
            if amt > sub:
                amt = sub
        else:
            return u.inv(tid, "bad_field")
        return {"task_id": tid, "status": "valid", "pay_cents": amt}

    def fn_diminished_value(tid, d, u):
        fields = ("nada_cents", "severity_bp", "mileage_bp")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        nada = u.int_in(d["nada_cents"], 0, 10**15)
        sev = u.int_in(d["severity_bp"], 0, 10000)
        mil = u.int_in(d["mileage_bp"], 0, 10000)
        if nada is None or sev is None or mil is None:
            return u.inv(tid, "bad_field")
        base = u.div_he(nada * 10, 100)
        mid = u.div_he(base * sev, 10000)
        pay = u.div_he(mid * mil, 10000)
        return {"task_id": tid, "status": "valid", "dv_cents": pay}

    def fn_driver_exclusion(tid, d, u):
        fields = ("driver_dl", "driver_dob", "listed_dls", "listed_dobs", "excluded_dls", "household_member", "permissive_use")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        dl = u.str_id(d["driver_dl"])
        dob = u.parse_date(d["driver_dob"])
        ldls = u.str_id(d["listed_dls"])
        ldobs = u.str_id(d["listed_dobs"])
        ex = u.str_id(d["excluded_dls"])
        hh = d["household_member"]
        pu = d["permissive_use"]
        if dl is None or dob is None or ldls is None or ldobs is None or ex is None:
            return u.inv(tid, "bad_field")
        if not isinstance(hh, bool) or not isinstance(pu, bool):
            return u.inv(tid, "bad_field")
        ndl = dl.strip().upper()
        excluded = [t.strip().upper() for t in ex.split(",") if t.strip()]
        listed = [t.strip().upper() for t in ldls.split(",") if t.strip()]
        raw_dobs = [t.strip() for t in ldobs.split(",") if t.strip()]
        if len(listed) != len(raw_dobs):
            return u.inv(tid, "bad_field")
        parsed_dobs = []
        for tok in raw_dobs:
            dt = u.parse_date(tok)
            if dt is None:
                return u.inv(tid, "bad_field")
            parsed_dobs.append(dt.isoformat())
        listed_pairs = set(zip(listed, parsed_dobs))
        iso = dob.isoformat()
        if ndl in excluded:
            covered = False
            reason = "excluded_driver"
        elif (ndl, iso) in listed_pairs:
            covered = True
            reason = "listed_driver"
        elif hh and pu:
            covered = True
            reason = "household_permissive"
        else:
            covered = False
            reason = "unlisted_driver"
        return {"task_id": tid, "status": "valid", "covered": covered, "reason": reason}

    def fn_cg_endorsement(tid, d, u):
        fields = ("ai_ongoing", "ai_completed", "primary_noncontributory", "waiver_subrogation")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        ongoing = u.str_id(d["ai_ongoing"])
        completed = u.str_id(d["ai_completed"])
        pnc = d["primary_noncontributory"]
        wos = d["waiver_subrogation"]
        if ongoing is None or completed is None:
            return u.inv(tid, "bad_field")
        if not isinstance(pnc, bool) or not isinstance(wos, bool):
            return u.inv(tid, "bad_field")
        defects = 0
        if ongoing.replace(" ", "").upper() != "CG2010":
            defects += 1
        if completed.replace(" ", "").upper() != "CG2037":
            defects += 1
        if not pnc:
            defects += 1
        if not wos:
            defects += 1
        return {"task_id": tid, "status": "valid", "compliant": defects == 0, "defects": defects}

    def fn_erisa_5500(tid, d, u):
        fields = ("lives", "premiums_cents", "claims_cents", "retention_cents", "commissions_cents", "fees_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in fields if k not in d]
        if miss:
            return u.need(tid, miss)
        lives = u.int_in(d["lives"], 0, 10**9)
        prem = u.int_in(d["premiums_cents"], 0, 10**15)
        claims = u.int_in(d["claims_cents"], 0, 10**15)
        ret = u.int_in(d["retention_cents"], 0, 10**15)
        comm = u.int_in(d["commissions_cents"], 0, 10**15)
        fees = u.int_in(d["fees_cents"], 0, 10**15)
        if lives is None or prem is None or claims is None or ret is None or comm is None or fees is None:
            return u.inv(tid, "bad_field")
        tied = (claims + ret + comm + fees) == prem
        return {"task_id": tid, "status": "valid", "filing_required": lives > 100, "tied_out": tied}

    RENDER_FNS = {
        "gov-ins-ded-sublimit-coins-order": fn_order_coins,
        "gov-ins-diminished-value-17c": fn_diminished_value,
        "gov-ins-driver-exclusion-verify": fn_driver_exclusion,
        "gov-ins-endorsement-cg2010-audit": fn_cg_endorsement,
        "gov-ins-erisa-5500-sched-a": fn_erisa_5500,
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
    if type(inp) is not dict:
        raise ValueError("input must be a JSON object")
    if len(inp) == 1:
        rk = next(iter(inp))
        if rk in KEY_TO_TASK:
            if KEY_TO_TASK[rk] != handler:
                raise ValueError("handler does not match input route key")
            payload = inp[rk]
        else:
            payload = inp
    else:
        payload = inp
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
