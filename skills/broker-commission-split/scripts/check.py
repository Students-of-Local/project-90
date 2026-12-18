#!/usr/bin/env python3
"""Clean-room independent verifier for broker-commission-split."""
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
    def fn_check_broker(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = []
        for k in ("policy_premium_cents", "commission_rate_bps", "gross_commission_cents"):
            if k not in d:
                need.append(k)
        if "splits" not in d and "splits_csv" not in d:
            need.append("splits")
        if need:
            return u.need(tid, sorted(need))
        premium = u.int_in(d.get("policy_premium_cents"), 0, 10**12)
        rate = u.int_in(d.get("commission_rate_bps"), 0, 10000)
        gross = u.int_in(d.get("gross_commission_cents"), 0, 10**12)
        if premium is None or rate is None or gross is None:
            return u.inv(tid, "bad_int")
        if u.div_he(premium * rate, 10000) != gross:
            return u.inv(tid, "gross_commission_mismatch")
        splits = []
        if "splits_csv" in d:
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
        if sum(s["split_bps"] for s in splits) != 10000:
            return u.inv(tid, "split_sum_not_100")
        ledger = []
        spent = 0
        for i, s in enumerate(splits):
            if i == len(splits) - 1:
                cents = gross - spent
            else:
                cents = u.div_he(gross * s["split_bps"], 10000)
                spent += cents
            ledger.append({"producer": s["producer"], "split_bps": s["split_bps"], "commission_cents": cents})
        return {"task_id": tid, "status": "valid", "policy_premium_cents": premium, "commission_rate_bps": rate, "gross_commission_cents": gross, "splits_total_bps": 10000, "ledger": ledger}

    def fn_check_claim(tid, d, u):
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
        remaining = loss - ded if loss > ded else 0
        insurer = u.div_he(remaining * coins, 10000)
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

    def fn_check_fnol(tid, d, u):
        import datetime as _dt
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("policy_number", "loss_datetime", "location", "involved_parties", "damage_category", "police_report")
        lacking = sorted(k for k in fields if k not in d)
        if lacking:
            return u.need(tid, lacking)
        pol_no = u.str_id(d["policy_number"], cap=80)
        loc_s = u.str_id(d["location"], cap=120)
        if pol_no is None or loc_s is None:
            return u.inv(tid, "bad_string")
        raw_ts = d["loss_datetime"]
        if type(raw_ts) is not str or not raw_ts.isascii() or len(raw_ts) != 19 or raw_ts[10] != "T":
            return u.inv(tid, "bad_datetime")
        try:
            parsed_ts = _dt.datetime.fromisoformat(raw_ts)
        except ValueError:
            return u.inv(tid, "bad_datetime")
        if parsed_ts.strftime("%Y-%m-%dT%H:%M:%S") != raw_ts:
            return u.inv(tid, "bad_datetime")
        raw_p = d["involved_parties"]
        if type(raw_p) is not list or not (1 <= len(raw_p) <= 50):
            return u.inv(tid, "bad_parties")
        party_list = []
        for entry in raw_p:
            val = u.str_id(entry, cap=80)
            if val is None:
                return u.inv(tid, "bad_parties")
            party_list.append(val)
        dmg = d["damage_category"]
        if type(dmg) is not str or dmg not in frozenset(("collision", "fire", "water", "theft", "liability", "other")):
            return u.inv(tid, "bad_damage_category")
        has_pr = d["police_report"]
        if type(has_pr) is not bool:
            return u.inv(tid, "bad_police_report")
        return {
            "task_id": tid, "status": "valid", "policy_number": pol_no,
            "loss_datetime": raw_ts, "location": loc_s, "involved_parties": party_list,
            "damage_category": dmg, "police_report": has_pr,
        }

    def fn_check_acord125(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("fein", "entity_type", "naics_code", "sic_code", "loss_years", "loss_total_cents", "named_insured", "schedule", "prior_carrier")
        lacking = sorted(k for k in fields if k not in d)
        if lacking:
            return u.need(tid, lacking)
        raw_fein = d["fein"]
        if type(raw_fein) is not str or not raw_fein.isascii():
            return u.inv(tid, "bad_fein")
        if len(raw_fein) == 10 and raw_fein[2] == "-":
            fein_d = raw_fein[:2] + raw_fein[3:]
        elif len(raw_fein) == 9 and "-" not in raw_fein:
            fein_d = raw_fein
        else:
            return u.inv(tid, "bad_fein")
        if not (len(fein_d) == 9 and fein_d.isdigit()):
            return u.inv(tid, "bad_fein")
        etype = d["entity_type"]
        if type(etype) is not str or etype not in frozenset(("LLC", "Corporation", "Partnership", "Sole Proprietor")):
            return u.inv(tid, "bad_entity_type")
        naics_c = d["naics_code"]
        if type(naics_c) is not str or not naics_c.isascii() or len(naics_c) != 6 or not naics_c.isdigit():
            return u.inv(tid, "bad_naics")
        sic_c = d["sic_code"]
        if type(sic_c) is not str or not sic_c.isascii() or len(sic_c) != 4 or not sic_c.isdigit():
            return u.inv(tid, "bad_sic")
        yrs = u.int_in(d["loss_years"], 0, 100)
        if yrs is None:
            return u.inv(tid, "bad_loss_years")
        if yrs != 5:
            return u.inv(tid, "loss_years_not_5")
        tot_loss = u.int_in(d["loss_total_cents"], 0, 10**12)
        if tot_loss is None:
            return u.inv(tid, "bad_loss_total")
        ins_name = u.str_id(d["named_insured"], cap=80)
        prev_car = u.str_id(d["prior_carrier"], cap=80)
        if ins_name is None or prev_car is None:
            return u.inv(tid, "bad_string")
        raw_sch = d["schedule"]
        if type(raw_sch) is not list or not (1 <= len(raw_sch) <= 50):
            return u.inv(tid, "bad_schedule")
        sch_set = set()
        for entry in raw_sch:
            if type(entry) is not str:
                return u.inv(tid, "bad_schedule")
            item_s = u.str_id(entry, cap=80)
            if item_s is None or item_s in sch_set:
                return u.inv(tid, "bad_schedule")
            sch_set.add(item_s)
        if ins_name not in sch_set:
            return u.inv(tid, "named_insured_not_in_schedule")
        return {
            "task_id": tid, "status": "valid", "fein": fein_d, "entity_type": etype,
            "naics_code": naics_c, "sic_code": sic_c, "loss_years": yrs,
            "loss_total_cents": tot_loss, "loss_avg_cents": u.div_he(tot_loss, 5),
            "named_insured": ins_name, "schedule_count": len(sch_set), "prior_carrier": prev_car,
        }

    def fn_check_acord126(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if "schedule" not in d:
            return u.need(tid, ["schedule"])
        raw_sch = d["schedule"]
        if type(raw_sch) is not list or not (1 <= len(raw_sch) <= 50):
            return u.inv(tid, "bad_schedule")
        basis_map = {"18465": "sales", "88147": "payroll", "61210": "area"}
        out_rows = []
        sum_exp = 0
        for obj in raw_sch:
            if type(obj) is not dict:
                return u.inv(tid, "bad_row")
            cls_c = u.str_id(obj.get("class_code"), cap=80)
            bas = obj.get("basis")
            if cls_c is None or type(bas) is not str:
                return u.inv(tid, "bad_row")
            if cls_c not in basis_map:
                return u.inv(tid, "unknown_class_code")
            if bas != basis_map[cls_c]:
                return u.inv(tid, "basis_mismatch")
            ex_v = u.int_in(obj.get("exposure"), 1, 10**12)
            if ex_v is None:
                return u.inv(tid, "bad_exposure")
            sum_exp += ex_v
            out_rows.append({"class_code": cls_c, "basis": bas, "exposure": ex_v})
        return {
            "task_id": tid, "status": "valid", "schedule_count": len(out_rows),
            "total_exposure": sum_exp, "schedule": out_rows,
        }

    CHECK_FNS = {
        "broker-commission-split": fn_check_broker,
        "claim-payout-coinsurance": fn_check_claim,
        "fnol-claim-intake-json": fn_check_fnol,
        "gov-ins-acord125-app-validate": fn_check_acord125,
        "gov-ins-acord126-gl-exposure-chk": fn_check_acord126,
    }
    return CHECK_FNS


def _init_b1():
    def check_130(tid, d, u):
        req = ("state", "class_code", "employee_count", "annual_remuneration", "officer_count", "officer_payroll", "officer_excluded")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        st = u.str_id(d.get("state"), 2)
        cc = u.str_id(d.get("class_code"), 8)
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

    def check_140(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["policy_number"])
        if d.get("policy_number") is None:
            return u.need(tid, ["policy_number"])
        if u.str_id(d.get("policy_number"), 40) is None:
            return u.inv(tid, "policy_number")
        allowed = ("frame", "joisted_masonry", "non_combustible", "fire_resistive")
        rows = []
        if d.get("locations") is not None:
            locs = d.get("locations")
            if not isinstance(locs, list) or len(locs) == 0 or len(locs) > 50:
                return u.inv(tid, "locations")
            for it in locs:
                if not isinstance(it, dict):
                    return u.inv(tid, "location")
                vals = []
                for key, lo, hi in (("building", 0, 1000000000000), ("bpp", 0, 1000000000000), ("bi", 0, 1000000000000), ("tiv", 0, 1000000000000), ("sqft", 1, 1000000000)):
                    vals.append(u.int_in(it.get(key), lo, hi))
                if any(v is None for v in vals):
                    return u.inv(tid, "numbers")
                cs = it.get("construction")
                if not isinstance(cs, str) or cs.strip().lower() not in allowed:
                    return u.inv(tid, "cope")
                if not isinstance(it.get("sprinkler"), bool):
                    return u.inv(tid, "cope")
                rows.append((vals[0], vals[1], vals[2], vals[3], vals[4]))
        elif d.get("locations_csv") is not None:
            raw = d.get("locations_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "csv")
            prs = u.parse_csv(raw, ("loc", "building", "bpp", "bi", "tiv", "sqft", "construction", "sprinkler"), max_rows=50)
            if prs is None or len(prs) == 0 or len(prs) > 50:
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

    def check_25(tid, d, u):
        req = ("holder", "wording", "eff", "exp", "asof", "each", "agg", "auto", "wc", "rating")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        holder = u.str_id(d.get("holder"), 80)
        wording = u.str_id(d.get("wording"), 200)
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
        rating = u.str_id(d.get("rating"), 4)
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

    def check_27(tid, d, u):
        req = ("clause", "loan_no", "loan_amt", "dw_rcv", "wh_ded", "wind", "hail")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        clause = u.str_id(d.get("clause"), 200)
        loan_no = u.str_id(d.get("loan_no"), 60)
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

    def check_28(tid, d, u):
        req = ("bldg", "bpp", "bi", "value", "coins", "rcv_box", "ord_law")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        bl = u.int_in(d.get("bldg"), 1, 1000000000000)
        bp = u.int_in(d.get("bpp"), 0, 1000000000000)
        bi = u.int_in(d.get("bi"), 1, 1000000000000)
        val = u.int_in(d.get("value"), 1, 1000000000000)
        if bl is None or bp is None or bi is None or val is None:
            return u.inv(tid, "limits")
        coins = u.str_id(d.get("coins"), 8)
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

    CHECK_FNS = {
        "gov-ins-acord130-wc-state-class": check_130,
        "gov-ins-acord140-sov-tiv-tieout": check_140,
        "gov-ins-acord25-gl-wc-auto-gate": check_25,
        "gov-ins-acord27-mortgagee-check": check_27,
        "gov-ins-acord28-comm-prop-audit": check_28,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_reserve(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            miss = []
            for k in ("claim", "paid", "reserve", "tier", "cap"):
                if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                    miss.append(k)
            if miss:
                return u.need(tid, miss)
            if not isinstance(d.get("tier"), str) or d.get("tier") not in ("desk", "supervisor", "vp"):
                return u.inv(tid, "invalid_input")
            claim = u.str_id(d.get("claim"), 80)
            paid = u.int_in(d.get("paid"), 0, 10**15)
            res = u.int_in(d.get("reserve"), 0, 10**15)
            cap = u.int_in(d.get("cap"), 0, 10**15)
            if claim is None or paid is None or res is None or cap is None:
                return u.inv(tid, "invalid_input")
            incurred = paid + res
            overage = incurred - cap if incurred > cap else 0
            return {"task_id": tid, "status": "valid", "incurred_cents": incurred,
                    "authorized": incurred <= cap, "overage_cents": overage}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_check_eo(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            miss = []
            for k in ("policy", "signed_app", "um_uim", "binder", "declined_quote"):
                if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                    miss.append(k)
            if miss:
                return u.need(tid, miss)
            policy = u.str_id(d.get("policy"), 80)
            flags = (d.get("signed_app"), d.get("um_uim"), d.get("binder"), d.get("declined_quote"))
            if policy is None or any(not isinstance(f, bool) for f in flags):
                return u.inv(tid, "invalid_input")
            missing = sum(1 for f in flags if f is False)
            return {"task_id": tid, "status": "valid", "issue_ready": missing == 0,
                    "missing_count": missing}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_check_bill(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            header = ("p", "g", "n", "e", "c", "ag", "an", "ae", "ac", "ab")
            raw = d.get("rows_csv")
            rows = []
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
                    intr = [u.csv_int(row[i], 0, 10**15) for i in range(1, 9)]
                    ab = u.csv_bool(row[9])
                    if p is None or ab is None or any(v is None for v in intr):
                        return u.inv(tid, "invalid_input")
                    rows.append((p, intr, ab))
            elif "rows" in d and d.get("rows") is not None:
                if not isinstance(d.get("rows"), list) or len(d.get("rows")) < 1 or len(d.get("rows")) > 50:
                    return u.inv(tid, "invalid_input")
                for item in d.get("rows"):
                    if not isinstance(item, dict):
                        return u.inv(tid, "invalid_input")
                    p = u.str_id(item.get("p"), 80)
                    intr = [u.int_in(item.get(k), 0, 10**15) for k in ("g", "n", "e", "c", "ag", "an", "ae", "ac")]
                    ab = item.get("ab")
                    if p is None or not isinstance(ab, bool) or any(v is None for v in intr):
                        return u.inv(tid, "invalid_input")
                    rows.append((p, intr, ab))
            else:
                return u.need(tid, ["rows"])
            discrepancies = 0
            agency_rows = 0
            for p, intr, ab in rows:
                for i in (0, 1, 2, 3):
                    if intr[i] != intr[i + 4]:
                        discrepancies += 1
                if ab is True:
                    agency_rows += 1
            return {"task_id": tid, "status": "valid", "row_count": len(rows), "tied": discrepancies == 0,
                    "discrepancy_fields": discrepancies, "agency_rows": agency_rows}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_check_agreed(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            miss = []
            for k in ("policy", "av_exp", "loss_dt", "loss", "value", "limit", "coins_pct"):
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
            if policy is None or av_exp is None or loss_dt is None or loss is None or value is None or limit is None:
                return u.inv(tid, "invalid_input")
            if cp != 80 and cp != 90:
                return u.inv(tid, "invalid_input")
            waiver = loss_dt <= av_exp
            if waiver:
                pen = 0
            else:
                need = u.div_he(value * cp, 100)
                pen = 0 if limit >= need else u.div_he(loss * (need - limit), need)
            return {"task_id": tid, "status": "valid", "waiver_applied": waiver,
                    "penalty_cents": pen, "payable_cents": min(limit, loss - pen)}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_check_alae(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            header = ("lob", "ind", "med", "def", "adj", "exp", "prem", "closed")
            raw = d.get("rows_csv")
            rows = []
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
                    intr = [u.csv_int(row[i], 0, 10**15) for i in range(1, 7)]
                    closed = u.csv_bool(row[7])
                    if lob is None or closed is None or any(v is None for v in intr):
                        return u.inv(tid, "invalid_input")
                    rows.append((lob, intr, closed))
            elif "rows" in d and d.get("rows") is not None:
                if not isinstance(d.get("rows"), list) or len(d.get("rows")) < 1 or len(d.get("rows")) > 50:
                    return u.inv(tid, "invalid_input")
                for item in d.get("rows"):
                    if not isinstance(item, dict):
                        return u.inv(tid, "invalid_input")
                    lob = u.str_id(item.get("lob"), 80)
                    intr = [u.int_in(item.get(k), 0, 10**15) for k in ("ind", "med", "def", "adj", "exp", "prem")]
                    closed = item.get("closed")
                    if lob is None or not isinstance(closed, bool) or any(v is None for v in intr):
                        return u.inv(tid, "invalid_input")
                    rows.append((lob, intr, closed))
            else:
                return u.need(tid, ["rows"])
            ind = med = defense = adj = exp = prem = 0
            for lob, intr, closed in rows:
                ind += intr[0]
                med += intr[1]
                defense += intr[2]
                adj += intr[3]
                exp += intr[4]
                prem += intr[5]
            pure = ind + med
            alae = defense + adj
            if prem <= 0 or pure <= 0:
                return u.inv(tid, "invalid_input")
            lr = u.div_he((pure + alae) * 10000, prem)
            er = u.div_he(exp * 10000, prem)
            return {"task_id": tid, "status": "valid", "row_count": len(rows),
                    "pure_loss_cents": pure, "alae_cents": alae, "premium_cents": prem,
                    "expense_cents": exp, "alae_to_loss_bps": u.div_he(alae * 10000, pure),
                    "loss_ratio_bps": lr, "expense_ratio_bps": er,
                    "combined_ratio_bps": lr + er}
        except Exception:
            return u.inv(tid, "invalid_input")

    CHECK_FNS = {
        "gov-ins-adjuster-reserve-auth": fn_check_reserve,
        "gov-ins-agency-eo-bind-file-qa": fn_check_eo,
        "gov-ins-agency-vs-direct-bill": fn_check_bill,
        "gov-ins-agreed-value-waiver-chk": fn_check_agreed,
        "gov-ins-alae-to-loss-ratio-lob": fn_check_alae,
    }
    return CHECK_FNS


def _init_b3():
    def chk_order_coins(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("loss_cents", "coins_pct", "ded_cents", "sublimit_cents", "order")
        absent = sorted(k for k in keys if k not in d)
        if absent:
            return u.need(tid, absent)
        vals = [
            u.int_in(d.get("loss_cents"), 0, 10**15),
            u.int_in(d.get("coins_pct"), 0, 100),
            u.int_in(d.get("ded_cents"), 0, 10**15),
            u.int_in(d.get("sublimit_cents"), 1, 10**15),
        ]
        order = u.str_id(d.get("order"))
        if any(v is None for v in vals) or order is None:
            return u.inv(tid, "bad_field")
        loss, coins, ded, sub = vals
        if order == "coins_ded_sub":
            x = u.div_he(loss * coins, 100)
            pay = max(x - ded, 0)
        elif order == "ded_coins_sub":
            y = max(loss - ded, 0)
            pay = u.div_he(y * coins, 100)
        else:
            return u.inv(tid, "bad_field")
        pay = min(pay, sub)
        return {"task_id": tid, "status": "valid", "pay_cents": pay}

    def chk_diminished_value(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in ("nada_cents", "severity_bp", "mileage_bp"):
            if k not in d:
                return u.need(tid, [k for k in ("nada_cents", "severity_bp", "mileage_bp") if k not in d])
        nada = u.int_in(d.get("nada_cents"), 0, 10**15)
        sev = u.int_in(d.get("severity_bp"), 0, 10000)
        mil = u.int_in(d.get("mileage_bp"), 0, 10000)
        if nada is None or sev is None or mil is None:
            return u.inv(tid, "bad_field")
        pay = u.div_he(u.div_he(u.div_he(nada * 10, 100) * sev, 10000) * mil, 10000)
        return {"task_id": tid, "status": "valid", "dv_cents": pay}

    def chk_driver_exclusion(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("driver_dl", "driver_dob", "listed_dls", "listed_dobs", "excluded_dls", "household_member", "permissive_use")
        missing = [f for f in fields if f not in d]
        if missing:
            return u.need(tid, missing)
        vals = [u.str_id(d.get("driver_dl")), u.parse_date(d.get("driver_dob")),
                u.str_id(d.get("listed_dls")), u.str_id(d.get("listed_dobs")),
                u.str_id(d.get("excluded_dls"))]
        if any(v is None for v in vals):
            return u.inv(tid, "bad_field")
        hh = d.get("household_member")
        pu = d.get("permissive_use")
        if not isinstance(hh, bool) or not isinstance(pu, bool):
            return u.inv(tid, "bad_field")
        dl = vals[0].strip().upper()
        dob = vals[1].isoformat()
        listed = [x.strip().upper() for x in vals[2].split(",") if x.strip()]
        raw_dobs = [x.strip() for x in vals[3].split(",") if x.strip()]
        if len(listed) != len(raw_dobs):
            return u.inv(tid, "bad_field")
        norm_dobs = [u.parse_date(x) for x in raw_dobs]
        if any(dt is None for dt in norm_dobs):
            return u.inv(tid, "bad_field")
        pairs = {(d_id, dt.isoformat()) for d_id, dt in zip(listed, norm_dobs)}
        excl = [x.strip().upper() for x in vals[4].split(",") if x.strip()]
        if dl in excl:
            return {"task_id": tid, "status": "valid", "covered": False, "reason": "excluded_driver"}
        if (dl, dob) in pairs:
            return {"task_id": tid, "status": "valid", "covered": True, "reason": "listed_driver"}
        if hh and pu:
            return {"task_id": tid, "status": "valid", "covered": True, "reason": "household_permissive"}
        return {"task_id": tid, "status": "valid", "covered": False, "reason": "unlisted_driver"}

    def chk_cg_endorsement(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = ("ai_ongoing", "ai_completed", "primary_noncontributory", "waiver_subrogation")
        gone = [k for k in need if k not in d]
        if gone:
            return u.need(tid, gone)
        ongoing = u.str_id(d.get("ai_ongoing"))
        completed = u.str_id(d.get("ai_completed"))
        pnc = d.get("primary_noncontributory")
        wos = d.get("waiver_subrogation")
        if ongoing is None or completed is None or not isinstance(pnc, bool) or not isinstance(wos, bool):
            return u.inv(tid, "bad_field")
        checks = [
            ongoing.replace(" ", "").upper() == "CG2010",
            completed.replace(" ", "").upper() == "CG2037",
            pnc is True,
            wos is True,
        ]
        defects = len([c for c in checks if not c])
        return {"task_id": tid, "status": "valid", "compliant": defects == 0, "defects": defects}

    def chk_erisa_5500(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("lives", "premiums_cents", "claims_cents", "retention_cents", "commissions_cents", "fees_cents")
        absent = sorted(k for k in keys if k not in d)
        if absent:
            return u.need(tid, absent)
        vals = [u.int_in(d.get("lives"), 0, 10**9)]
        for k in ("premiums_cents", "claims_cents", "retention_cents", "commissions_cents", "fees_cents"):
            vals.append(u.int_in(d.get(k), 0, 10**15))
        if any(v is None for v in vals):
            return u.inv(tid, "bad_field")
        lives, prem, claims, ret, comm, fees = vals
        tied = prem == claims + ret + comm + fees
        return {"task_id": tid, "status": "valid", "filing_required": lives > 100, "tied_out": tied}

    CHECK_FNS = {
        "gov-ins-ded-sublimit-coins-order": chk_order_coins,
        "gov-ins-diminished-value-17c": chk_diminished_value,
        "gov-ins-driver-exclusion-verify": chk_driver_exclusion,
        "gov-ins-endorsement-cg2010-audit": chk_cg_endorsement,
        "gov-ins-erisa-5500-sched-a": chk_erisa_5500,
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
