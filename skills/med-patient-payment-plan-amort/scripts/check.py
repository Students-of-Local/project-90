#!/usr/bin/env python3
"""Clean-room independent verifier for med-patient-payment-plan-amort."""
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
  "med-patient-payment-plan-amort": "med-patient-payment-plan-amort",
  "med-patient-refund-escheatment-audit": "med-patient-refund-escheatment-audit",
  "med-patient-safety-event-taxonomy": "med-patient-safety-event-taxonomy",
  "med-payer-835-era-interest-l6-tie": "med-payer-835-era-interest-l6-tie",
  "med-payer-charge-crosswalk-coverage": "med-payer-charge-crosswalk-coverage",
  "med-payer-naic-edi-id-crosswalk": "med-payer-naic-edi-id-crosswalk",
  "med-payer-pa-rule-matrix-lookup": "med-payer-pa-rule-matrix-lookup",
  "med-payer-prior-auth-turnaround-log": "med-payer-prior-auth-turnaround-log",
  "med-payer-tic-innetwork-chunk": "med-payer-tic-innetwork-chunk",
  "med-pbm-nadac-mac-dir-margin-audit": "med-pbm-nadac-mac-dir-margin-audit",
  "med-pharmacy-temp-stability-budget": "med-pharmacy-temp-stability-budget",
  "med-prior-auth-expiry-ics": "med-prior-auth-expiry-ics",
  "med-prior-auth-unit-ledger": "med-prior-auth-unit-ledger",
  "med-prompt-pay-interest-calc": "med-prompt-pay-interest-calc",
  "med-provider-directory-caa-90d-sla": "med-provider-directory-caa-90d-sla",
  "med-rural-cah-method-ii-115pct-calc": "med-rural-cah-method-ii-115pct-calc",
  "med-rx-allergy-syringe-kit-epipen-qty": "med-rx-allergy-syringe-kit-epipen-qty",
  "med-rx-antibiotic-iv-to-po-flag-log": "med-rx-antibiotic-iv-to-po-flag-log",
  "med-rx-biosimilar-interchange-state": "med-rx-biosimilar-interchange-state",
  "med-rx-expiration-refill-limit-check": "med-rx-expiration-refill-limit-check"
}
REQ_FIELDS = {
  "med-patient-payment-plan-amort": [
    "balance_cents",
    "term_months",
    "min_payment_cents"
  ],
  "med-patient-refund-escheatment-audit": [
    "as_of_date",
    "checks"
  ],
  "med-patient-safety-event-taxonomy": [
    "event_category",
    "harm_scale",
    "incident_date",
    "root_cause_deadline",
    "anonymous"
  ],
  "med-payer-835-era-interest-l6-tie": [
    "state",
    "claim_amount_cents",
    "days_late",
    "plb_lines",
    "amti_lines"
  ],
  "med-payer-charge-crosswalk-coverage": [
    "orders",
    "crosswalk"
  ],
  "med-payer-naic-edi-id-crosswalk": [
    "naic_codes",
    "payer_ids"
  ],
  "med-payer-pa-rule-matrix-lookup": [
    "proc",
    "pos",
    "plan",
    "rules"
  ],
  "med-payer-prior-auth-turnaround-log": [
    "submitted",
    "decided"
  ],
  "med-payer-tic-innetwork-chunk": [
    "plan"
  ],
  "med-pbm-nadac-mac-dir-margin-audit": [
    "ingredient",
    "disp_fee",
    "acq",
    "copay"
  ],
  "med-pharmacy-temp-stability-budget": [
    "budget",
    "logs"
  ],
  "med-prior-auth-expiry-ics": [
    "auths",
    "asof"
  ],
  "med-prior-auth-unit-ledger": [
    "approved",
    "threshold",
    "start",
    "end",
    "claims"
  ],
  "med-prompt-pay-interest-calc": [
    "principal",
    "received",
    "paid",
    "sla_days",
    "apr_bps"
  ],
  "med-provider-directory-caa-90d-sla": [
    "asof",
    "providers"
  ],
  "med-rural-cah-method-ii-115pct-calc": [
    "tob",
    "rev_codes",
    "mpfs_allowed_cents"
  ],
  "med-rx-allergy-syringe-kit-epipen-qty": [
    "billing_unit",
    "pkg_size",
    "qty"
  ],
  "med-rx-antibiotic-iv-to-po-flag-log": [
    "iv_start",
    "iv_end",
    "po_start",
    "po_end"
  ],
  "med-rx-biosimilar-interchange-state": [
    "ref_ndc",
    "bio_ndc",
    "fda_ok",
    "state",
    "delay_hrs",
    "notified"
  ],
  "med-rx-expiration-refill-limit-check": [
    "written_date",
    "schedule",
    "refills",
    "fills",
    "as_of"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-patient-payment-plan-amort": [
    "balance_cents",
    "min_payment_cents",
    "term_months"
  ],
  "med-patient-refund-escheatment-audit": [
    "as_of_date",
    "checks"
  ],
  "med-patient-safety-event-taxonomy": [
    "anonymous",
    "event_category",
    "harm_scale",
    "incident_date",
    "reporter_id",
    "reporter_name",
    "root_cause_deadline"
  ],
  "med-payer-835-era-interest-l6-tie": [
    "amti_lines",
    "claim_amount_cents",
    "days_late",
    "plb_lines",
    "state"
  ],
  "med-payer-charge-crosswalk-coverage": [
    "crosswalk",
    "orders"
  ],
  "med-payer-naic-edi-id-crosswalk": [
    "mappings",
    "naic_codes",
    "payer_ids"
  ],
  "med-payer-pa-rule-matrix-lookup": [
    "plan",
    "pos",
    "proc",
    "rules"
  ],
  "med-payer-prior-auth-turnaround-log": [
    "decided",
    "submitted"
  ],
  "med-payer-tic-innetwork-chunk": [
    "plan",
    "rows",
    "rows_csv"
  ],
  "med-pbm-nadac-mac-dir-margin-audit": [
    "acq",
    "copay",
    "dir",
    "disp_fee",
    "ingredient",
    "tx_fee"
  ],
  "med-pharmacy-temp-stability-budget": [
    "budget",
    "logs"
  ],
  "med-prior-auth-expiry-ics": [
    "asof",
    "auths",
    "auths_csv"
  ],
  "med-prior-auth-unit-ledger": [
    "approved",
    "claims",
    "end",
    "start",
    "threshold"
  ],
  "med-prompt-pay-interest-calc": [
    "apr_bps",
    "paid",
    "principal",
    "received",
    "sla_days"
  ],
  "med-provider-directory-caa-90d-sla": [
    "asof",
    "providers"
  ],
  "med-rural-cah-method-ii-115pct-calc": [
    "mpfs_allowed_cents",
    "rev_codes",
    "tob"
  ],
  "med-rx-allergy-syringe-kit-epipen-qty": [
    "billing_unit",
    "pkg_size",
    "qty"
  ],
  "med-rx-antibiotic-iv-to-po-flag-log": [
    "iv_end",
    "iv_start",
    "po_end",
    "po_start"
  ],
  "med-rx-biosimilar-interchange-state": [
    "bio_ndc",
    "delay_hrs",
    "fda_ok",
    "notified",
    "ref_ndc",
    "state"
  ],
  "med-rx-expiration-refill-limit-check": [
    "as_of",
    "fills",
    "refills",
    "schedule",
    "written_date"
  ]
}.items()}
CSV_MODES = {
  "med-payer-tic-innetwork-chunk": [
    "rows",
    "rows_csv"
  ],
  "med-prior-auth-expiry-ics": [
    "auths",
    "auths_csv"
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
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_payment(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("balance_cents", "term_months", "min_payment_cents")
        missing = [f for f in required if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        balance = u.int_in(d.get("balance_cents"), 0, 10 ** 12)
        if balance is None:
            return u.inv(tid, "bad_balance")
        months = u.int_in(d.get("term_months"), 1, 360)
        if months is None:
            return u.inv(tid, "bad_term")
        floor_pay = u.int_in(d.get("min_payment_cents"), 0, 10 ** 12)
        if floor_pay is None:
            return u.inv(tid, "bad_min_payment")
        regular = balance // months
        last = balance - regular * (months - 1)
        ok_min = True if balance == 0 else regular >= floor_pay
        if not ok_min:
            return u.inv(tid, "below_min_payment")
        total = regular * (months - 1) + last
        return {"task_id": tid, "status": "valid", "balance_cents": balance, "term_months": months,
                "min_payment_cents": floor_pay, "base_installment_cents": regular,
                "final_installment_cents": last, "total_cents": total, "meets_min_payment": True}

    def fn_check_escheat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("as_of_date", "checks") if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        ad_raw = d.get("as_of_date")
        if not isinstance(ad_raw, str):
            return u.inv(tid, "bad_as_of_date")
        as_of = u.parse_date(ad_raw)
        if as_of is None:
            return u.inv(tid, "bad_as_of_date")
        rows = d.get("checks")
        if not isinstance(rows, list):
            return u.inv(tid, "bad_checks")
        years = {"CA": 3, "NY": 5, "TX": 3, "FL": 5, "PA": 3, "IL": 3, "OH": 5, "VA": 5,
                 "WA": 3, "NV": 1, "MI": 3, "NC": 5, "GA": 3, "AZ": 3, "MA": 3, "NJ": 3}
        per_state = {}
        total_eligible = 0
        total_ineligible = 0
        count = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_check_item")
            if u.str_id(row.get("check_id"), 40) is None:
                return u.inv(tid, "bad_check_id")
            st = u.str_id(row.get("state"), 8)
            if st is None or st not in years:
                return u.inv(tid, "bad_state")
            id_raw = row.get("issue_date")
            if not isinstance(id_raw, str):
                return u.inv(tid, "bad_issue_date")
            issue = u.parse_date(id_raw)
            if issue is None:
                return u.inv(tid, "bad_issue_date")
            cents = u.int_in(row.get("amount_cents"), 0, 10 ** 12)
            if cents is None:
                return u.inv(tid, "bad_amount")
            elapsed = (as_of - issue).days
            if elapsed < 0:
                return u.inv(tid, "issue_after_as_of")
            if st not in per_state:
                per_state[st] = [0, 0]
            if elapsed >= years[st] * 365:
                per_state[st][0] += 1
                per_state[st][1] += cents
                total_eligible += cents
            else:
                total_ineligible += cents
            count += 1
        states_out = [{"state": k, "eligible_count": per_state[k][0], "eligible_cents": per_state[k][1]}
                      for k in sorted(per_state.keys())]
        return {"task_id": tid, "status": "valid", "total_checks": count,
                "eligible_total_cents": total_eligible, "ineligible_cents": total_ineligible,
                "by_state": states_out}

    def fn_check_safety(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("event_category", "harm_scale", "incident_date", "root_cause_deadline", "anonymous")
        missing = [f for f in required if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        allowed = {"medication_error", "fall", "surgical_event", "device_malfunction", "laboratory_error",
                   "patient_misidentification", "infection", "pressure_injury", "other"}
        ec_raw = d.get("event_category")
        if not isinstance(ec_raw, str):
            return u.inv(tid, "bad_event_category")
        ec = u.str_id(ec_raw, 64)
        if ec is None or ec not in allowed:
            return u.inv(tid, "bad_event_category")
        hm_raw = d.get("harm_scale")
        if not isinstance(hm_raw, str):
            return u.inv(tid, "bad_harm_scale")
        hm = u.str_id(hm_raw, 2)
        if hm is None or len(hm) != 1 or hm not in "ABCDEFGHI":
            return u.inv(tid, "bad_harm_scale")
        in_raw = d.get("incident_date")
        if not isinstance(in_raw, str):
            return u.inv(tid, "bad_incident_date")
        incident = u.parse_date(in_raw)
        if incident is None:
            return u.inv(tid, "bad_incident_date")
        dl_raw = d.get("root_cause_deadline")
        if not isinstance(dl_raw, str):
            return u.inv(tid, "bad_deadline")
        deadline = u.parse_date(dl_raw)
        if deadline is None:
            return u.inv(tid, "bad_deadline")
        if deadline < incident:
            return u.inv(tid, "deadline_before_incident")
        is_anon = d.get("anonymous")
        if not isinstance(is_anon, bool):
            return u.inv(tid, "bad_anonymous_flag")
        name_out = None
        id_out = None
        if not is_anon:
            rn = d.get("reporter_name")
            ri = d.get("reporter_id")
            if rn is not None:
                if not isinstance(rn, str):
                    return u.inv(tid, "bad_reporter")
                name_out = u.str_id(rn, 80)
                if name_out is None:
                    return u.inv(tid, "bad_reporter")
            if ri is not None:
                if not isinstance(ri, str):
                    return u.inv(tid, "bad_reporter")
                id_out = u.str_id(ri, 80)
                if id_out is None:
                    return u.inv(tid, "bad_reporter")
        return {"task_id": tid, "status": "valid", "event_category": ec, "harm_scale": hm,
                "anonymous": is_anon, "reporter_name": name_out, "reporter_id": id_out,
                "deadline_days": (deadline - incident).days, "metadata_stripped": bool(is_anon)}

    def fn_check_interest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("state", "claim_amount_cents", "days_late", "plb_lines", "amti_lines")
        missing = [f for f in required if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        table = {"CA": 1000, "NY": 1200, "TX": 1800, "FL": 1200, "PA": 600, "IL": 900,
                 "OH": 1000, "VA": 800, "WA": 1200, "MI": 1000}
        st_raw = d.get("state")
        if not isinstance(st_raw, str):
            return u.inv(tid, "bad_state")
        st = u.str_id(st_raw, 8)
        if st is None or st not in table:
            return u.inv(tid, "bad_state")
        amount = u.int_in(d.get("claim_amount_cents"), 0, 10 ** 12)
        if amount is None:
            return u.inv(tid, "bad_claim_amount")
        days = u.int_in(d.get("days_late"), 0, 36500)
        if days is None:
            return u.inv(tid, "bad_days_late")
        plb_rows = d.get("plb_lines")
        if not isinstance(plb_rows, list):
            return u.inv(tid, "bad_plb_lines")
        total_l6 = 0
        for row in plb_rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_plb_lines")
            rc = u.str_id(row.get("code"), 16)
            cents = u.int_in(row.get("cents"), 0, 10 ** 12)
            if rc is None or cents is None:
                return u.inv(tid, "bad_plb_lines")
            if rc == "L6":
                total_l6 += cents
        amti_rows = d.get("amti_lines")
        if not isinstance(amti_rows, list):
            return u.inv(tid, "bad_amti_lines")
        total_amti = 0
        for row in amti_rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_amti_lines")
            rc = u.str_id(row.get("code"), 16)
            cents = u.int_in(row.get("cents"), 0, 10 ** 12)
            if rc is None or cents is None:
                return u.inv(tid, "bad_amti_lines")
            if rc == "I":
                total_amti += cents
        statute = u.div_he(amount * days * table[st], 10000 * 365)
        return {"task_id": tid, "status": "valid", "state": st, "claim_amount_cents": amount,
                "days_late": days, "l6_received_cents": total_l6, "amti_interest_cents": total_amti,
                "statutory_interest_cents": statute, "l6_vs_amti_diff_cents": total_l6 - total_amti,
                "l6_vs_statute_diff_cents": total_l6 - statute,
                "tie_ok": bool(total_l6 == total_amti and total_l6 == statute)}

    def fn_check_crosswalk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("orders", "crosswalk") if d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        order_rows = d.get("orders")
        if not isinstance(order_rows, list):
            return u.inv(tid, "bad_orderable_items")
        active_map = {}
        for row in order_rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_orderable_items")
            code = u.str_id(row.get("id"), 40)
            flag = row.get("on")
            if code is None or not isinstance(flag, bool):
                return u.inv(tid, "bad_orderable_items")
            active_map[code] = flag
        map_rows = d.get("crosswalk")
        if not isinstance(map_rows, list):
            return u.inv(tid, "bad_crosswalk")
        mapped = {}
        dead_codes = 0
        for row in map_rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_crosswalk")
            code = u.str_id(row.get("id"), 40)
            cpt = u.str_id(row.get("cpt"), 8)
            rev = u.str_id(row.get("rev"), 8)
            if code is None or cpt is None or rev is None:
                return u.inv(tid, "bad_crosswalk")
            modifier = row.get("mod")
            if modifier is not None:
                if not isinstance(modifier, str):
                    return u.inv(tid, "bad_crosswalk")
                if u.str_id(modifier, 4) is None:
                    return u.inv(tid, "bad_crosswalk")
            ok_cpt = len(cpt) == 5 and (cpt.isdigit() or (cpt[0].isalpha() and cpt[1:].isdigit()))
            if not ok_cpt or not (len(rev) == 4 and rev.isdigit()):
                return u.inv(tid, "bad_crosswalk")
            if code not in active_map or not active_map[code]:
                dead_codes += 1
            else:
                mapped[code] = True
        total_active = sum(1 for v in active_map.values() if v)
        total_covered = sum(1 for k, v in active_map.items() if v and mapped.get(k, False))
        coverage_bps = (10000 * total_covered // total_active) if total_active else 10000
        return {"task_id": tid, "status": "valid", "active_count": total_active,
                "covered_count": total_covered, "coverage_bps": coverage_bps,
                "dead_code_count": dead_codes,
                "full_coverage": bool(total_active > 0 and total_covered == total_active and dead_codes == 0)}

    CHECK_FNS = {
        "med-patient-payment-plan-amort": fn_check_payment,
        "med-patient-refund-escheatment-audit": fn_check_escheat,
        "med-patient-safety-event-taxonomy": fn_check_safety,
        "med-payer-835-era-interest-l6-tie": fn_check_interest,
        "med-payer-charge-crosswalk-coverage": fn_check_crosswalk,
    }
    return CHECK_FNS


def _init_b1():
    T1 = "med-payer-naic-edi-id-crosswalk"

    T2 = "med-payer-pa-rule-matrix-lookup"

    T3 = "med-payer-prior-auth-turnaround-log"

    T4 = "med-payer-tic-innetwork-chunk"

    T5 = "med-pbm-nadac-mac-dir-margin-audit"

    def fn_check_naic(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_PAYLOAD")
        if any(k not in {"naic_codes", "payer_ids", "mappings"} for k in d):
            return u.inv(tid, "UNKNOWN_FIELD")
        is_blank = lambda v: v is None or (isinstance(v, str) and not v.strip())
        absent = [k for k in ("naic_codes", "payer_ids") if is_blank(d.get(k))]
        if absent:
            return u.need(tid, absent)
        raw_naics, raw_payers = d["naic_codes"], d["payer_ids"]
        if not isinstance(raw_naics, list) or not raw_naics or not isinstance(raw_payers, list) or not raw_payers:
            return u.inv(tid, "BAD_VALUE")

        def _norm_naic(val):
            if not isinstance(val, str):
                return None
            txt = val.strip()
            if not (1 <= len(txt) <= 5) or not all("0" <= ch <= "9" for ch in txt):
                return None
            return txt.zfill(5)

        naic_set = set()
        for entry in raw_naics:
            code = _norm_naic(entry)
            if code is None:
                return u.inv(tid, "BAD_VALUE")
            if code in naic_set:
                return u.inv(tid, "DUP_NAIC")
            naic_set.add(code)
        payer_set = set()
        for entry in raw_payers:
            pid = u.str_id(entry, 80)
            if pid is None:
                return u.inv(tid, "BAD_VALUE")
            if pid in payer_set:
                return u.inv(tid, "DUP_PAYER_ID")
            payer_set.add(pid)
        raw_maps = d.get("mappings")
        if raw_maps is None:
            raw_maps = []
        if not isinstance(raw_maps, list):
            return u.inv(tid, "BAD_VALUE")
        req_mkeys = frozenset(("naic", "payer_id", "status"))
        seen_pairs = set()
        live_naics = set()
        live_payers = set()
        n_active = 0
        n_flagged = 0
        for obj in raw_maps:
            if not isinstance(obj, dict) or obj.keys() != req_mkeys:
                return u.inv(tid, "BAD_VALUE")
            m_code = _norm_naic(obj["naic"])
            m_pid = u.str_id(obj["payer_id"], 80)
            m_st = obj["status"]
            if m_code is None or m_code not in naic_set or m_pid is None or m_pid not in payer_set:
                return u.inv(tid, "BAD_VALUE")
            if not isinstance(m_st, str) or m_st not in {"active", "stale", "merged"}:
                return u.inv(tid, "BAD_VALUE")
            pair = (m_code, m_pid)
            if pair in seen_pairs:
                return u.inv(tid, "DUP_MAPPING")
            seen_pairs.add(pair)
            if m_st == "active":
                if m_code in live_naics or m_pid in live_payers:
                    return u.inv(tid, "ID_COLLISION")
                live_naics.add(m_code)
                live_payers.add(m_pid)
                n_active += 1
            else:
                n_flagged += 1
        return {
            "task_id": tid,
            "status": "valid",
            "naic_count": len(naic_set),
            "payer_count": len(payer_set),
            "active_count": n_active,
            "flagged_count": n_flagged,
        }

    def fn_check_pa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_PAYLOAD")
        if any(k not in {"proc", "pos", "plan", "rules"} for k in d):
            return u.inv(tid, "UNKNOWN_FIELD")
        is_blank = lambda v: v is None or (isinstance(v, str) and not v.strip())
        absent = [k for k in ("proc", "pos", "plan", "rules") if is_blank(d.get(k))]
        if absent:
            return u.need(tid, absent)

        def _clean_proc(val):
            if not isinstance(val, str):
                return None
            txt = val.strip().upper()
            if not (1 <= len(txt) <= 8) or not all(("A" <= ch <= "Z" or "0" <= ch <= "9") for ch in txt):
                return None
            return txt

        q_proc = _clean_proc(d["proc"])
        q_pos = u.int_in(d["pos"], 1, 99)
        q_plan = u.str_id(d["plan"], 40)
        rule_list = d["rules"]
        if None in (q_proc, q_pos, q_plan) or not isinstance(rule_list, list) or not rule_list:
            return u.inv(tid, "BAD_VALUE")
        req_rkeys = frozenset(("proc", "pos", "plan", "pa", "portal"))
        matrix = {}
        for item in rule_list:
            if not isinstance(item, dict) or item.keys() != req_rkeys:
                return u.inv(tid, "BAD_VALUE")
            r_proc = _clean_proc(item["proc"])
            r_pos = u.int_in(item["pos"], 1, 99)
            r_plan = u.str_id(item["plan"], 40)
            r_pa = item["pa"]
            r_portal = u.str_id(item["portal"], 40)
            if None in (r_proc, r_pos, r_plan, r_portal) or type(r_pa) is not bool:
                return u.inv(tid, "BAD_VALUE")
            rk = (r_proc, r_pos, r_plan)
            if rk in matrix:
                return u.inv(tid, "DUP_RULE")
            matrix[rk] = (r_pa, r_portal)
        hit = matrix.get((q_proc, q_pos, q_plan))
        if hit is None:
            return u.inv(tid, "NO_RULE")
        return {"task_id": tid, "status": "valid", "matched": True, "pa_required": hit[0], "portal": hit[1]}

    def fn_check_sla(tid, d, u):
        import datetime as dt_mod
        if type(d) is not dict:
            return u.inv(tid, "BAD_PAYLOAD")
        if any(k not in {"submitted", "decided"} for k in d):
            return u.inv(tid, "UNKNOWN_FIELD")
        is_blank = lambda v: v is None or (isinstance(v, str) and not v.strip())
        absent = [k for k in ("submitted", "decided") if is_blank(d.get(k))]
        if absent:
            return u.need(tid, absent)
        dt_sub = u.parse_date(d["submitted"])
        dt_dec = u.parse_date(d["decided"])
        if dt_sub is None or dt_dec is None:
            return u.inv(tid, "BAD_DATE")
        o_sub = dt_sub.toordinal()
        o_dec = dt_dec.toordinal()
        cal_days = o_dec - o_sub
        if cal_days < 0:
            return u.inv(tid, "DATE_ORDER")
        if cal_days > 3660:
            return u.inv(tid, "BAD_VALUE")
        biz_days = sum(1 for ord_d in range(o_sub + 1, o_dec + 1) if dt_mod.date.fromordinal(ord_d).weekday() < 5)
        return {
            "task_id": tid,
            "status": "valid",
            "calendar_days": cal_days,
            "business_days": biz_days,
            "urgent_breach": cal_days > 3,
            "standard_breach": cal_days > 7,
        }

    def fn_check_tic(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_PAYLOAD")
        if any(k not in {"plan", "rows", "rows_csv"} for k in d):
            return u.inv(tid, "UNKNOWN_FIELD")
        is_blank = lambda v: v is None or (isinstance(v, str) and not v.strip())
        absent = []
        if is_blank(d.get("plan")):
            absent.append("plan")
        use_json = not is_blank(d.get("rows"))
        use_csv = not is_blank(d.get("rows_csv"))
        if not use_json and not use_csv:
            absent.append("rows")
        if absent:
            return u.need(tid, absent)
        plan_name = u.str_id(d["plan"], 40)
        if plan_name is None or (use_json and use_csv):
            return u.inv(tid, "BAD_VALUE")
        cols = ("ref", "npi", "tin", "code", "rtype", "cents", "net")
        col_set = frozenset(cols)
        records = []
        if use_csv:
            blob = d["rows_csv"]
            if not isinstance(blob, str):
                return u.inv(tid, "BAD_CSV")
            table = u.parse_csv(blob, cols, 50)
            if table is None:
                return u.inv(tid, "BAD_CSV")
            if not table:
                return u.inv(tid, "NO_ROWS")
            for cells in table:
                if not isinstance(cells, (list, tuple)) or len(cells) != 7:
                    return u.inv(tid, "BAD_CSV")
                records.append(list(cells))
        else:
            raw_list = d["rows"]
            if not isinstance(raw_list, list) or not raw_list:
                return u.inv(tid, "BAD_VALUE")
            for obj in raw_list:
                if not isinstance(obj, dict) or obj.keys() != col_set:
                    return u.inv(tid, "BAD_VALUE")
                records.append([obj[col] for col in cols])
        dedup = {}
        for rec in records:
            ref_s = u.str_id(rec[0], 40)
            npi_s = u.str_id(rec[1], 20)
            tin_s = u.str_id(rec[2], 20)
            code_s = u.str_id(rec[3], 20)
            rtype_s = u.str_id(rec[4], 40)
            if use_csv:
                amt_c = u.csv_int(rec[5], 1, 10000000)
                in_net = u.csv_bool(rec[6])
            else:
                amt_c = u.int_in(rec[5], 1, 10000000)
                in_net = rec[6] if type(rec[6]) is bool else None
            if None in (ref_s, npi_s, tin_s, code_s, rtype_s):
                return u.inv(tid, "BAD_ROW")
            npi_clean = npi_s.strip()
            tin_clean = tin_s.strip()
            code_clean = code_s.strip().upper()
            rtype_clean = rtype_s.strip()
            if len(npi_clean) != 10 or not all("0" <= ch <= "9" for ch in npi_clean):
                return u.inv(tid, "BAD_ROW")
            if len(tin_clean) != 9 or not all("0" <= ch <= "9" for ch in tin_clean):
                return u.inv(tid, "BAD_ROW")
            if not (1 <= len(code_clean) <= 10) or not all(("A" <= ch <= "Z" or "0" <= ch <= "9") for ch in code_clean):
                return u.inv(tid, "BAD_ROW")
            if rtype_clean not in {"negotiated", "fee", "percent"}:
                return u.inv(tid, "BAD_RATE_TYPE")
            if in_net is None:
                return u.inv(tid, "BAD_ROW")
            if amt_c is None:
                return u.inv(tid, "BAD_CENTS")
            k_row = (npi_clean, tin_clean, code_clean)
            v_row = (ref_s.strip(), rtype_clean, amt_c, in_net)
            prev = dedup.get(k_row)
            if prev is not None and prev != v_row:
                return u.inv(tid, "DUP_CONFLICT")
            dedup[k_row] = v_row
        return {
            "task_id": tid,
            "status": "valid",
            "input_rows": len(records),
            "unique_rows": len(dedup),
            "duplicates": len(records) - len(dedup),
            "total_cents": sum(val[2] for val in dedup.values()),
        }

    def fn_check_pbm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_PAYLOAD")
        if any(k not in {"ingredient", "disp_fee", "acq", "copay", "dir", "tx_fee"} for k in d):
            return u.inv(tid, "UNKNOWN_FIELD")
        is_blank = lambda v: v is None or (isinstance(v, str) and not v.strip())
        absent = [k for k in ("ingredient", "disp_fee", "acq", "copay") if is_blank(d.get(k))]
        if absent:
            return u.need(tid, absent)
        ing_c = u.int_in(d["ingredient"], 0, 10 ** 10)
        disp_c = u.int_in(d["disp_fee"], 0, 10 ** 9)
        acq_c = u.int_in(d["acq"], 0, 10 ** 10)
        cop_c = u.int_in(d["copay"], 0, 10 ** 10)
        dir_raw = 0 if d.get("dir") is None else d.get("dir")
        tx_raw = 0 if d.get("tx_fee") is None else d.get("tx_fee")
        dir_c = u.int_in(dir_raw, 0, 10 ** 9)
        tx_c = u.int_in(tx_raw, 0, 10 ** 9)
        if None in (ing_c, disp_c, acq_c, cop_c, dir_c, tx_c):
            return u.inv(tid, "BAD_CENTS")
        rev_c = ing_c + disp_c
        if rev_c <= 0:
            return u.inv(tid, "BAD_VALUE")
        tot_cost = acq_c + dir_c + tx_c
        profit = rev_c - tot_cost
        return {
            "task_id": tid,
            "status": "valid",
            "gross_cents": rev_c,
            "cost_cents": tot_cost,
            "net_cents": profit,
            "copay_cents": cop_c,
            "margin_bps": u.div_he(profit * 10000, rev_c),
        }

    CHECK_FNS = {
        T1: fn_check_naic,
        T2: fn_check_pa,
        T3: fn_check_sla,
        T4: fn_check_tic,
        T5: fn_check_pbm,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_temp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need_keys = ("budget", "logs")
        absent = [k for k in need_keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        cap = u.int_in(d["budget"], 0, 1000000)
        if cap is None:
            return u.inv(tid, "invalid_input")
        rows = d["logs"]
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "invalid_input")
        acc = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            if set(row.keys()) != {"stage", "min"}:
                return u.inv(tid, "invalid_input")
            which = row["stage"]
            if not isinstance(which, str) or which not in ("warehouse", "transit", "clinic"):
                return u.inv(tid, "invalid_input")
            m = u.int_in(row["min"], 0, 100000)
            if m is None:
                return u.inv(tid, "invalid_input")
            acc = acc + m
        over = acc - cap if acc > cap else 0
        return {"task_id": tid, "status": "valid", "total_minutes": acc,
                "budget_minutes": cap, "over_by": over, "within_budget": acc <= cap}

    def fn_check_expiry(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "auths" in d and "auths_csv" in d:
            return u.inv(tid, "invalid_input")
        has_j = "auths" in d and d["auths"] is not None
        has_c = "auths_csv" in d and d["auths_csv"] is not None
        lacking = []
        if "asof" not in d or d["asof"] is None:
            lacking.append("asof")
        if not has_j and not has_c:
            lacking.append("auths")
        if lacking:
            return u.need(tid, lacking)
        a_s = d["asof"]
        if not isinstance(a_s, str):
            return u.inv(tid, "invalid_input")
        base = u.parse_date(a_s)
        if base is None:
            return u.inv(tid, "invalid_input")
        recs = []
        if has_c:
            table = u.parse_csv(d["auths_csv"], ("auth_id", "start", "end", "retro_days", "covered"), 50)
            if table is None:
                return u.inv(tid, "invalid_input")
            for cell in table:
                ident = u.str_id(cell[0], 40)
                d1, d2 = u.parse_date(cell[1]), u.parse_date(cell[2])
                retro_d = u.csv_int(cell[3], 0, 365)
                flag = u.csv_bool(cell[4])
                if ident is None or d1 is None or d2 is None or retro_d is None or flag is None:
                    return u.inv(tid, "invalid_input")
                recs.append((ident, d1, d2, retro_d, flag))
        else:
            listing = d["auths"]
            if not isinstance(listing, list) or len(listing) < 1 or len(listing) > 50:
                return u.inv(tid, "invalid_input")
            for entry in listing:
                if not isinstance(entry, dict):
                    return u.inv(tid, "invalid_input")
                if set(entry.keys()) != {"auth_id", "start", "end", "retro_days", "covered"}:
                    return u.inv(tid, "invalid_input")
                ident = u.str_id(entry["auth_id"], 40)
                first, last = entry["start"], entry["end"]
                if not isinstance(first, str) or not isinstance(last, str):
                    return u.inv(tid, "invalid_input")
                d1, d2 = u.parse_date(first), u.parse_date(last)
                retro_d = u.int_in(entry["retro_days"], 0, 365)
                flag = entry["covered"]
                if ident is None or d1 is None or d2 is None or retro_d is None or type(flag) is not bool:
                    return u.inv(tid, "invalid_input")
                recs.append((ident, d1, d2, retro_d, flag))
        used = set()
        for ident, d1, d2, retro_d, flag in recs:
            if ident in used or d1 > d2:
                return u.inv(tid, "invalid_input")
            used.add(ident)
        out_auths, out_events = [], []
        for ident, d1, d2, retro_d, flag in sorted(recs, key=lambda y: y[0]):
            t14 = d2 - datetime.timedelta(days=14)
            t7 = d2 - datetime.timedelta(days=7)
            tretro = d2 + datetime.timedelta(days=retro_d)
            live = d1 <= base <= d2
            out_auths.append({"id": ident, "end": d2.isoformat(), "days_left": (d2 - base).days,
                              "active": live, "covered": flag, "renewal_14": t14.isoformat(),
                              "renewal_7": t7.isoformat(), "retro_deadline": tretro.isoformat()})
            if live:
                out_events.append({"uid": ident + "-r14", "date": t14.isoformat(), "kind": "renew14"})
                out_events.append({"uid": ident + "-r7", "date": t7.isoformat(), "kind": "renew7"})
                out_events.append({"uid": ident + "-retro", "date": tretro.isoformat(), "kind": "retro"})
        out_events.sort(key=lambda z: (z["date"], z["uid"]))
        live_n = 0
        for a in out_auths:
            if a["active"]:
                live_n += 1
        return {"task_id": tid, "status": "valid", "asof": base.isoformat(),
                "active_count": live_n, "auths": out_auths,
                "event_count": len(out_events), "events": out_events}

    def fn_check_units(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        keys_needed = ("approved", "threshold", "start", "end", "claims")
        gone = [k for k in keys_needed if k not in d or d[k] is None]
        if gone:
            return u.need(tid, gone)
        total_auth = u.int_in(d["approved"], 1, 100000)
        low_mark = u.int_in(d["threshold"], 0, 100000)
        if total_auth is None or low_mark is None:
            return u.inv(tid, "invalid_input")
        b1, b2 = d["start"], d["end"]
        if not isinstance(b1, str) or not isinstance(b2, str):
            return u.inv(tid, "invalid_input")
        win_start, win_end = u.parse_date(b1), u.parse_date(b2)
        if win_start is None or win_end is None or win_start > win_end:
            return u.inv(tid, "invalid_input")
        events = d["claims"]
        if not isinstance(events, list) or len(events) < 1 or len(events) > 50:
            return u.inv(tid, "invalid_input")
        used_units, beyond, in_win = 0, 0, 0
        for ev in events:
            if not isinstance(ev, dict):
                return u.inv(tid, "invalid_input")
            if set(ev.keys()) != {"dos", "units", "status"}:
                return u.inv(tid, "invalid_input")
            dstr = ev["dos"]
            if not isinstance(dstr, str):
                return u.inv(tid, "invalid_input")
            service_day = u.parse_date(dstr)
            qty = u.int_in(ev["units"], 1, 100000)
            kind = ev["status"]
            if service_day is None or qty is None or not isinstance(kind, str) or kind not in ("billed", "scheduled"):
                return u.inv(tid, "invalid_input")
            if service_day > win_end:
                beyond += 1
            elif win_start <= service_day <= win_end:
                used_units += qty
                in_win += 1
        left = total_auth - used_units
        return {"task_id": tid, "status": "valid", "deducted_units": used_units,
                "remaining_units": left, "window_claims": in_win,
                "late_dos_count": beyond, "alert": left <= low_mark or beyond > 0}

    def fn_check_interest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need = ("principal", "received", "paid", "sla_days", "apr_bps")
        absent = [k for k in need if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        amt = u.int_in(d["principal"], 1, 1000000000000)
        clock = u.int_in(d["sla_days"], 1, 365)
        rate_bp = u.int_in(d["apr_bps"], 0, 10000)
        if amt is None or clock is None or rate_bp is None:
            return u.inv(tid, "invalid_input")
        d_received, d_paid = d["received"], d["paid"]
        if not isinstance(d_received, str) or not isinstance(d_paid, str):
            return u.inv(tid, "invalid_input")
        day0, day1 = u.parse_date(d_received), u.parse_date(d_paid)
        if day0 is None or day1 is None or day1 < day0:
            return u.inv(tid, "invalid_input")
        elapsed = (day1 - day0).days
        late_days = elapsed - clock if elapsed > clock else 0
        cents = u.div_he(amt * rate_bp * late_days, 10000 * 365)
        return {"task_id": tid, "status": "valid", "days_to_pay": elapsed,
                "overdue_days": late_days, "interest_cents": cents,
                "total_owed_cents": amt + cents, "overdue": late_days > 0}

    def fn_check_caa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        fields = ("asof", "providers")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        date_raw = d["asof"]
        if not isinstance(date_raw, str):
            return u.inv(tid, "invalid_input")
        day = u.parse_date(date_raw)
        if day is None:
            return u.inv(tid, "invalid_input")
        records = d["providers"]
        if not isinstance(records, list) or len(records) < 1 or len(records) > 50:
            return u.inv(tid, "invalid_input")
        unique = set()
        results, oldest, expired = [], 0, 0
        for rec in records:
            if not isinstance(rec, dict):
                return u.inv(tid, "invalid_input")
            if set(rec.keys()) != {"npi", "specialty", "address", "phone", "accepting", "verified"}:
                return u.inv(tid, "invalid_input")
            npi = rec["npi"]
            if not isinstance(npi, str) or len(npi) != 10:
                return u.inv(tid, "invalid_input")
            for ch in npi:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "invalid_input")
            digits = "80840" + npi
            acc = 0
            pos = 0
            for ch in reversed(digits):
                x = int(ch)
                if pos % 2 == 1:
                    x = x * 2
                    if x > 9:
                        x = x - 9
                acc += x
                pos += 1
            if acc % 10 != 0:
                return u.inv(tid, "invalid_input")
            spec = u.str_id(rec["specialty"], 80)
            addr = u.str_id(rec["address"], 120)
            phone = rec["phone"]
            accepting = rec["accepting"]
            vraw = rec["verified"]
            if spec is None or addr is None:
                return u.inv(tid, "invalid_input")
            if not isinstance(phone, str) or len(phone) != 12 or phone[3] != "-" or phone[7] != "-":
                return u.inv(tid, "invalid_input")
            if phone[0] < "2" or phone[0] > "9":
                return u.inv(tid, "invalid_input")
            for j, ch in enumerate(phone):
                if j == 3 or j == 7:
                    continue
                if ch < "0" or ch > "9":
                    return u.inv(tid, "invalid_input")
            if type(accepting) is not bool:
                return u.inv(tid, "invalid_input")
            if not isinstance(vraw, str):
                return u.inv(tid, "invalid_input")
            verified = u.parse_date(vraw)
            if verified is None or verified > day:
                return u.inv(tid, "invalid_input")
            if npi in unique:
                return u.inv(tid, "invalid_input")
            unique.add(npi)
            age_days = (day - verified).days
            is_old = age_days > 90
            if is_old:
                expired += 1
            if age_days > oldest:
                oldest = age_days
            results.append({"npi": npi, "age_days": age_days, "stale": is_old})
        results.sort(key=lambda r: r["npi"])
        return {"task_id": tid, "status": "valid", "provider_count": len(results),
                "stale_count": expired, "max_age_days": oldest,
                "compliant": expired == 0, "providers": results}

    CHECK_FNS = {
        "med-pharmacy-temp-stability-budget": fn_check_temp,
        "med-prior-auth-expiry-ics": fn_check_expiry,
        "med-prior-auth-unit-ledger": fn_check_units,
        "med-prompt-pay-interest-calc": fn_check_interest,
        "med-provider-directory-caa-90d-sla": fn_check_caa,
    }
    return CHECK_FNS


def _init_b3():
    def fn_c_cah(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        tob = d.get("tob")
        if type(tob) is not str or u.str_id(tob, 8) is None:
            return u.inv(tid, "bad_input")
        if len(tob) != 4 or tob[0:3] != "085" or not ("0" <= tob[3] <= "9"):
            return u.inv(tid, "bad_input")
        revs = d.get("rev_codes")
        if not isinstance(revs, list) or isinstance(revs, (str, bytes)) or len(revs) == 0 or len(revs) > 50:
            return u.inv(tid, "bad_input")
        for x in revs:
            s = u.str_id(x, 8)
            if s is None or len(s) != 4:
                return u.inv(tid, "bad_input")
            if s[0:3] != "096" and s[0:3] != "097" and s[0:3] != "098":
                return u.inv(tid, "bad_input")
            if s[3] not in "0123456789xX":
                return u.inv(tid, "bad_input")
        cents = u.int_in(d.get("mpfs_allowed_cents"), 0, 100000000)
        if cents is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "rev_count": len(revs),
            "mpfs_allowed_cents": cents,
            "expected_reimb_cents": u.div_he(cents * 92, 100),
        }

    def fn_c_pkg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        unit = d.get("billing_unit")
        if type(unit) is not str or unit not in "EA,ML,GM".replace(",", " ").split():
            return u.inv(tid, "bad_input")
        pack = u.int_in(d.get("pkg_size"), 1, 100000)
        if pack is None:
            return u.inv(tid, "bad_input")
        qty = u.int_in(d.get("qty"), 1, 100000000)
        if qty is None:
            return u.inv(tid, "bad_input")
        q, r = divmod(qty, pack)
        return {
            "task_id": tid,
            "status": "valid",
            "multiple_ok": r == 0,
            "packages": q,
        }

    def fn_c_ivpo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        s1 = u.parse_date(d.get("iv_start"))
        e1 = u.parse_date(d.get("iv_end"))
        s2 = u.parse_date(d.get("po_start"))
        e2 = u.parse_date(d.get("po_end"))
        if None in (s1, e1, s2, e2):
            return u.inv(tid, "bad_input")
        if not (s1 <= e1 and s2 <= e2):
            return u.inv(tid, "bad_input")
        span = (e1 - s1).days + 1
        hit = False
        if s2 <= e1 and s1 <= e2:
            hit = True
        return {
            "task_id": tid,
            "status": "valid",
            "iv_days": span,
            "iv_hours": span * 24,
            "po_overlap": hit,
        }

    def fn_c_bio(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        ref = d.get("ref_ndc")
        bio = d.get("bio_ndc")
        if type(ref) is not str or type(bio) is not str:
            return u.inv(tid, "bad_input")
        if u.str_id(ref, 20) is None or u.str_id(bio, 20) is None:
            return u.inv(tid, "bad_input")
        if len(ref) != 11 or len(bio) != 11 or ref == bio:
            return u.inv(tid, "bad_input")
        if not all("0" <= ch <= "9" for ch in ref):
            return u.inv(tid, "bad_input")
        if not all("0" <= ch <= "9" for ch in bio):
            return u.inv(tid, "bad_input")
        fda = d.get("fda_ok")
        if type(fda) is not bool:
            return u.inv(tid, "bad_input")
        st = u.str_id(d.get("state"), 8)
        if st == "CA":
            lim = 24
        elif st == "TX":
            lim = 24
        elif st == "NY":
            lim = 48
        elif st == "FL":
            lim = 24
        elif st == "OH":
            lim = 72
        else:
            return u.inv(tid, "bad_input")
        delay = u.int_in(d.get("delay_hrs"), 0, 100000)
        notif = d.get("notified")
        if delay is None or type(notif) is not bool:
            return u.inv(tid, "bad_input")
        ok_time = delay <= lim
        return {
            "task_id": tid,
            "status": "valid",
            "fda_ok": fda,
            "notify_within_limit": ok_time,
            "substitution_allowed": fda and notif and ok_time,
        }

    def fn_c_rx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        wd = u.parse_date(d.get("written_date"))
        ao = u.parse_date(d.get("as_of"))
        if wd is None or ao is None:
            return u.inv(tid, "bad_input")
        sch = u.str_id(d.get("schedule"), 8)
        if sch is None:
            return u.inv(tid, "bad_input")
        if sch not in {"none", "II", "III", "IV", "V"}:
            return u.inv(tid, "bad_input")
        r = u.int_in(d.get("refills"), 0, 20)
        f = u.int_in(d.get("fills"), 0, 20)
        if r is None or f is None:
            return u.inv(tid, "bad_input")
        limits = {"none": (20, 365), "II": (0, 180), "III": (5, 180), "IV": (5, 180), "V": (5, 180)}
        cap, days = limits[sch]
        if r > cap:
            return u.inv(tid, "bad_input")
        if f > r + 1:
            return u.inv(tid, "bad_input")
        exp = type(wd).fromordinal(wd.toordinal() + days)
        left = r if f == 0 else r + 1 - f
        return {
            "task_id": tid,
            "status": "valid",
            "max_refills": cap,
            "validity_days": days,
            "expiry_date": exp.isoformat(),
            "expired": bool(ao > exp),
            "refills_left": left,
        }

    CHECK_FNS = {
        "med-rural-cah-method-ii-115pct-calc": fn_c_cah,
        "med-rx-allergy-syringe-kit-epipen-qty": fn_c_pkg,
        "med-rx-antibiotic-iv-to-po-flag-log": fn_c_ivpo,
        "med-rx-biosimilar-interchange-state": fn_c_bio,
        "med-rx-expiration-refill-limit-check": fn_c_rx,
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
