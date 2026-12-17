#!/usr/bin/env python3
"""Deterministic renderer for med-patient-payment-plan-amort."""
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
    def fn_render_payment(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("balance_cents", "term_months", "min_payment_cents")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        bal = u.int_in(d.get("balance_cents"), 0, 10 ** 12)
        if bal is None:
            return u.inv(tid, "bad_balance")
        term = u.int_in(d.get("term_months"), 1, 360)
        if term is None:
            return u.inv(tid, "bad_term")
        minpay = u.int_in(d.get("min_payment_cents"), 0, 10 ** 12)
        if minpay is None:
            return u.inv(tid, "bad_min_payment")
        base = bal // term
        final = bal - base * (term - 1)
        min_ok = True if bal == 0 else base >= minpay
        if not min_ok:
            return u.inv(tid, "below_min_payment")
        return {"task_id": tid, "status": "valid", "balance_cents": bal, "term_months": term,
                "min_payment_cents": minpay, "base_installment_cents": base,
                "final_installment_cents": final, "total_cents": base * (term - 1) + final,
                "meets_min_payment": True}

    def fn_render_escheat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("as_of_date", "checks") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        raw_date = d.get("as_of_date")
        if not isinstance(raw_date, str):
            return u.inv(tid, "bad_as_of_date")
        as_of = u.parse_date(raw_date)
        if as_of is None:
            return u.inv(tid, "bad_as_of_date")
        checks = d.get("checks")
        if not isinstance(checks, list):
            return u.inv(tid, "bad_checks")
        dorm = {"CA": 3, "NY": 5, "TX": 3, "FL": 5, "PA": 3, "IL": 3, "OH": 5, "VA": 5,
                "WA": 3, "NV": 1, "MI": 3, "NC": 5, "GA": 3, "AZ": 3, "MA": 3, "NJ": 3}
        totals = {}
        eligible_total = 0
        ineligible_cents = 0
        total_checks = 0
        for it in checks:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_check_item")
            cid = u.str_id(it.get("check_id"), 40)
            if cid is None:
                return u.inv(tid, "bad_check_id")
            state = u.str_id(it.get("state"), 8)
            if state is None or state not in dorm:
                return u.inv(tid, "bad_state")
            issue_raw = it.get("issue_date")
            if not isinstance(issue_raw, str):
                return u.inv(tid, "bad_issue_date")
            issued = u.parse_date(issue_raw)
            if issued is None:
                return u.inv(tid, "bad_issue_date")
            amt = u.int_in(it.get("amount_cents"), 0, 10 ** 12)
            if amt is None:
                return u.inv(tid, "bad_amount")
            days = (as_of - issued).days
            if days < 0:
                return u.inv(tid, "issue_after_as_of")
            if state not in totals:
                totals[state] = [0, 0]
            if days >= dorm[state] * 365:
                totals[state][0] += 1
                totals[state][1] += amt
                eligible_total += amt
            else:
                ineligible_cents += amt
            total_checks += 1
        by_state = [{"state": s, "eligible_count": totals[s][0], "eligible_cents": totals[s][1]}
                    for s in sorted(totals)]
        return {"task_id": tid, "status": "valid", "total_checks": total_checks,
                "eligible_total_cents": eligible_total, "ineligible_cents": ineligible_cents,
                "by_state": by_state}

    def fn_render_safety(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("event_category", "harm_scale", "incident_date", "root_cause_deadline", "anonymous")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        cats = {"medication_error", "fall", "surgical_event", "device_malfunction", "laboratory_error",
                "patient_misidentification", "infection", "pressure_injury", "other"}
        raw_cat = d.get("event_category")
        if not isinstance(raw_cat, str):
            return u.inv(tid, "bad_event_category")
        cat = u.str_id(raw_cat, 64)
        if cat is None or cat not in cats:
            return u.inv(tid, "bad_event_category")
        raw_hs = d.get("harm_scale")
        if not isinstance(raw_hs, str):
            return u.inv(tid, "bad_harm_scale")
        hs = u.str_id(raw_hs, 2)
        if hs is None or len(hs) != 1 or hs not in "ABCDEFGHI":
            return u.inv(tid, "bad_harm_scale")
        raw_inc = d.get("incident_date")
        if not isinstance(raw_inc, str):
            return u.inv(tid, "bad_incident_date")
        inc = u.parse_date(raw_inc)
        if inc is None:
            return u.inv(tid, "bad_incident_date")
        raw_dl = d.get("root_cause_deadline")
        if not isinstance(raw_dl, str):
            return u.inv(tid, "bad_deadline")
        dl = u.parse_date(raw_dl)
        if dl is None:
            return u.inv(tid, "bad_deadline")
        if dl < inc:
            return u.inv(tid, "deadline_before_incident")
        anon = d.get("anonymous")
        if not isinstance(anon, bool):
            return u.inv(tid, "bad_anonymous_flag")
        out_name = None
        out_id = None
        if not anon:
            rname = d.get("reporter_name")
            rid = d.get("reporter_id")
            if rname is not None:
                if not isinstance(rname, str):
                    return u.inv(tid, "bad_reporter")
                out_name = u.str_id(rname, 80)
                if out_name is None:
                    return u.inv(tid, "bad_reporter")
            if rid is not None:
                if not isinstance(rid, str):
                    return u.inv(tid, "bad_reporter")
                out_id = u.str_id(rid, 80)
                if out_id is None:
                    return u.inv(tid, "bad_reporter")
        return {"task_id": tid, "status": "valid", "event_category": cat, "harm_scale": hs,
                "anonymous": anon, "reporter_name": out_name, "reporter_id": out_id,
                "deadline_days": (dl - inc).days, "metadata_stripped": bool(anon)}

    def fn_render_interest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("state", "claim_amount_cents", "days_late", "plb_lines", "amti_lines")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        rates = {"CA": 1000, "NY": 1200, "TX": 1800, "FL": 1200, "PA": 600, "IL": 900,
                 "OH": 1000, "VA": 800, "WA": 1200, "MI": 1000}
        raw_state = d.get("state")
        if not isinstance(raw_state, str):
            return u.inv(tid, "bad_state")
        state = u.str_id(raw_state, 8)
        if state is None or state not in rates:
            return u.inv(tid, "bad_state")
        claim = u.int_in(d.get("claim_amount_cents"), 0, 10 ** 12)
        if claim is None:
            return u.inv(tid, "bad_claim_amount")
        late = u.int_in(d.get("days_late"), 0, 36500)
        if late is None:
            return u.inv(tid, "bad_days_late")
        plb = d.get("plb_lines")
        if not isinstance(plb, list):
            return u.inv(tid, "bad_plb_lines")
        received = 0
        for line in plb:
            if not isinstance(line, dict):
                return u.inv(tid, "bad_plb_lines")
            code = u.str_id(line.get("code"), 16)
            cents = u.int_in(line.get("cents"), 0, 10 ** 12)
            if code is None or cents is None:
                return u.inv(tid, "bad_plb_lines")
            if code == "L6":
                received += cents
        amti = d.get("amti_lines")
        if not isinstance(amti, list):
            return u.inv(tid, "bad_amti_lines")
        claim_interest = 0
        for line in amti:
            if not isinstance(line, dict):
                return u.inv(tid, "bad_amti_lines")
            code = u.str_id(line.get("code"), 16)
            cents = u.int_in(line.get("cents"), 0, 10 ** 12)
            if code is None or cents is None:
                return u.inv(tid, "bad_amti_lines")
            if code == "I":
                claim_interest += cents
        statutory = u.div_he(claim * late * rates[state], 10000 * 365)
        return {"task_id": tid, "status": "valid", "state": state, "claim_amount_cents": claim,
                "days_late": late, "l6_received_cents": received, "amti_interest_cents": claim_interest,
                "statutory_interest_cents": statutory, "l6_vs_amti_diff_cents": received - claim_interest,
                "l6_vs_statute_diff_cents": received - statutory,
                "tie_ok": bool(received == claim_interest and received == statutory)}

    def fn_render_crosswalk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("orders", "crosswalk") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        orders = d.get("orders")
        if not isinstance(orders, list):
            return u.inv(tid, "bad_orderable_items")
        order_map = {}
        for item in orders:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_orderable_items")
            lc = u.str_id(item.get("id"), 40)
            on = item.get("on")
            if lc is None or not isinstance(on, bool):
                return u.inv(tid, "bad_orderable_items")
            order_map[lc] = on
        cross = d.get("crosswalk")
        if not isinstance(cross, list):
            return u.inv(tid, "bad_crosswalk")
        covered = {}
        dead = 0
        for row in cross:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_crosswalk")
            lc = u.str_id(row.get("id"), 40)
            cpt = u.str_id(row.get("cpt"), 8)
            rev = u.str_id(row.get("rev"), 8)
            if lc is None or cpt is None or rev is None:
                return u.inv(tid, "bad_crosswalk")
            mod_raw = row.get("mod")
            if mod_raw is not None:
                if not isinstance(mod_raw, str):
                    return u.inv(tid, "bad_crosswalk")
                if u.str_id(mod_raw, 4) is None:
                    return u.inv(tid, "bad_crosswalk")
            valid_cpt = len(cpt) == 5 and (cpt.isdigit() or (cpt[0].isalpha() and cpt[1:].isdigit()))
            if not valid_cpt or not (len(rev) == 4 and rev.isdigit()):
                return u.inv(tid, "bad_crosswalk")
            if lc not in order_map or not order_map[lc]:
                dead += 1
            else:
                covered[lc] = True
        active_count = sum(1 for v in order_map.values() if v)
        covered_count = sum(1 for k, v in order_map.items() if v and covered.get(k, False))
        bps = (10000 * covered_count // active_count) if active_count else 10000
        return {"task_id": tid, "status": "valid", "active_count": active_count,
                "covered_count": covered_count, "coverage_bps": bps, "dead_code_count": dead,
                "full_coverage": bool(active_count > 0 and covered_count == active_count and dead == 0)}

    RENDER_FNS = {
        "med-patient-payment-plan-amort": fn_render_payment,
        "med-patient-refund-escheatment-audit": fn_render_escheat,
        "med-patient-safety-event-taxonomy": fn_render_safety,
        "med-payer-835-era-interest-l6-tie": fn_render_interest,
        "med-payer-charge-crosswalk-coverage": fn_render_crosswalk,
    }
    return RENDER_FNS


def _init_b1():
    T1 = "med-payer-naic-edi-id-crosswalk"

    T2 = "med-payer-pa-rule-matrix-lookup"

    T3 = "med-payer-prior-auth-turnaround-log"

    T4 = "med-payer-tic-innetwork-chunk"

    T5 = "med-pbm-nadac-mac-dir-margin-audit"

    def fn_render_naic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        allowed = {"naic_codes", "payer_ids", "mappings"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "UNKNOWN_FIELD")
        def miss(v):
            return v is None or (isinstance(v, str) and v.strip() == "")
        missing = [f for f in ("naic_codes", "payer_ids") if f not in d or miss(d.get(f))]
        if missing:
            return u.need(tid, missing)
        codes_raw, ids_raw = d.get("naic_codes"), d.get("payer_ids")
        if not isinstance(codes_raw, list) or len(codes_raw) == 0:
            return u.inv(tid, "BAD_VALUE")
        if not isinstance(ids_raw, list) or len(ids_raw) == 0:
            return u.inv(tid, "BAD_VALUE")
        naics = set()
        for v in codes_raw:
            if not isinstance(v, str):
                return u.inv(tid, "BAD_VALUE")
            s = v.strip()
            if len(s) < 1 or len(s) > 5 or any(c not in "0123456789" for c in s):
                return u.inv(tid, "BAD_VALUE")
            n = s.zfill(5)
            if n in naics:
                return u.inv(tid, "DUP_NAIC")
            naics.add(n)
        payers = set()
        for v in ids_raw:
            pid = u.str_id(v, 80)
            if pid is None:
                return u.inv(tid, "BAD_VALUE")
            if pid in payers:
                return u.inv(tid, "DUP_PAYER_ID")
            payers.add(pid)
        maps_raw = d.get("mappings", [])
        if maps_raw is None:
            maps_raw = []
        if not isinstance(maps_raw, list):
            return u.inv(tid, "BAD_VALUE")
        active = 0
        flagged = 0
        seen = set()
        an, ap = set(), set()
        for m in maps_raw:
            if not isinstance(m, dict) or set(m.keys()) != {"naic", "payer_id", "status"}:
                return u.inv(tid, "BAD_VALUE")
            mnaic = m.get("naic")
            if not isinstance(mnaic, str):
                return u.inv(tid, "BAD_VALUE")
            ms = mnaic.strip()
            if len(ms) < 1 or len(ms) > 5 or any(c not in "0123456789" for c in ms):
                return u.inv(tid, "BAD_VALUE")
            mn = ms.zfill(5)
            if mn not in naics:
                return u.inv(tid, "BAD_VALUE")
            mp = u.str_id(m.get("payer_id"), 80)
            if mp is None or mp not in payers:
                return u.inv(tid, "BAD_VALUE")
            st = m.get("status")
            if not isinstance(st, str) or st not in ("active", "stale", "merged"):
                return u.inv(tid, "BAD_VALUE")
            pair = (mn, mp)
            if pair in seen:
                return u.inv(tid, "DUP_MAPPING")
            seen.add(pair)
            if st == "active":
                if mn in an or mp in ap:
                    return u.inv(tid, "ID_COLLISION")
                an.add(mn); ap.add(mp); active += 1
            else:
                flagged += 1
        return {"task_id": tid, "status": "valid", "naic_count": len(naics), "payer_count": len(payers), "active_count": active, "flagged_count": flagged}

    def fn_render_pa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        allowed = {"proc", "pos", "plan", "rules"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "UNKNOWN_FIELD")
        def miss(v):
            return v is None or (isinstance(v, str) and v.strip() == "")
        missing = [f for f in ("proc", "pos", "plan", "rules") if f not in d or miss(d.get(f))]
        if missing:
            return u.need(tid, missing)
        def norm_proc(v):
            if not isinstance(v, str):
                return None
            s = v.strip().upper()
            if not (1 <= len(s) <= 8) or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for c in s):
                return None
            return s
        p = norm_proc(d.get("proc"))
        pos = u.int_in(d.get("pos"), 1, 99)
        plan = u.str_id(d.get("plan"), 40)
        if p is None or pos is None or plan is None:
            return u.inv(tid, "BAD_VALUE")
        rules_raw = d.get("rules")
        if not isinstance(rules_raw, list) or len(rules_raw) == 0:
            return u.inv(tid, "BAD_VALUE")
        table = {}
        for r in rules_raw:
            if not isinstance(r, dict) or set(r.keys()) != {"proc", "pos", "plan", "pa", "portal"}:
                return u.inv(tid, "BAD_VALUE")
            rp = norm_proc(r.get("proc"))
            rpos = u.int_in(r.get("pos"), 1, 99)
            rplan = u.str_id(r.get("plan"), 40)
            pa = r.get("pa")
            portal = u.str_id(r.get("portal"), 40)
            if rp is None or rpos is None or rplan is None or not isinstance(pa, bool) or portal is None:
                return u.inv(tid, "BAD_VALUE")
            key = (rp, rpos, rplan)
            if key in table:
                return u.inv(tid, "DUP_RULE")
            table[key] = (pa, portal)
        found = table.get((p, pos, plan))
        if found is None:
            return u.inv(tid, "NO_RULE")
        return {"task_id": tid, "status": "valid", "matched": True, "pa_required": found[0], "portal": found[1]}

    def fn_render_sla(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        allowed = {"submitted", "decided"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "UNKNOWN_FIELD")
        def miss(v):
            return v is None or (isinstance(v, str) and v.strip() == "")
        missing = [f for f in ("submitted", "decided") if f not in d or miss(d.get(f))]
        if missing:
            return u.need(tid, missing)
        s = u.parse_date(d.get("submitted"))
        e = u.parse_date(d.get("decided"))
        if s is None or e is None:
            return u.inv(tid, "BAD_DATE")
        days = (e - s).days
        if days < 0:
            return u.inv(tid, "DATE_ORDER")
        if days > 3660:
            return u.inv(tid, "BAD_VALUE")
        biz = 0
        for i in range(1, days + 1):
            if (s + datetime.timedelta(days=i)).weekday() < 5:
                biz += 1
        return {"task_id": tid, "status": "valid", "calendar_days": days, "business_days": biz, "urgent_breach": days > 3, "standard_breach": days > 7}

    def fn_render_tic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        allowed = {"plan", "rows", "rows_csv"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "UNKNOWN_FIELD")
        def miss(v):
            return v is None or (isinstance(v, str) and v.strip() == "")
        missing = []
        if "plan" not in d or miss(d.get("plan")):
            missing.append("plan")
        has_rows = "rows" in d and not miss(d.get("rows"))
        has_csv = "rows_csv" in d and not miss(d.get("rows_csv"))
        if not has_rows and not has_csv:
            missing.append("rows")
        if missing:
            return u.need(tid, missing)
        plan = u.str_id(d.get("plan"), 40)
        if plan is None or (has_rows and has_csv):
            return u.inv(tid, "BAD_VALUE")
        header = ("ref", "npi", "tin", "code", "rtype", "cents", "net")
        raw_rows = []
        is_csv = has_csv
        if has_csv:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            parsed = u.parse_csv(raw, header, 50)
            if parsed is None:
                return u.inv(tid, "BAD_CSV")
            if not parsed:
                return u.inv(tid, "NO_ROWS")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != len(header):
                    return u.inv(tid, "BAD_CSV")
                raw_rows.append(list(row))
        else:
            rows = d.get("rows")
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "BAD_VALUE")
            hset = set(header)
            for r in rows:
                if not isinstance(r, dict) or set(r.keys()) != hset:
                    return u.inv(tid, "BAD_VALUE")
                raw_rows.append([r.get(h) for h in header])
        uniq = {}
        for row in raw_rows:
            ref = u.str_id(row[0], 40)
            npi = u.str_id(row[1], 20)
            tin = u.str_id(row[2], 20)
            code = u.str_id(row[3], 20)
            rtype = u.str_id(row[4], 40)
            if is_csv:
                cents = u.csv_int(row[5], 1, 10000000)
                net = u.csv_bool(row[6])
            else:
                cents = u.int_in(row[5], 1, 10000000)
                nv = row[6]
                net = nv if isinstance(nv, bool) else None
            if ref is None or npi is None or tin is None or code is None or rtype is None:
                return u.inv(tid, "BAD_ROW")
            npi_s, tin_s = npi.strip(), tin.strip()
            code_s, rtype_s = code.strip().upper(), rtype.strip()
            if len(npi_s) != 10 or any(c not in "0123456789" for c in npi_s):
                return u.inv(tid, "BAD_ROW")
            if len(tin_s) != 9 or any(c not in "0123456789" for c in tin_s):
                return u.inv(tid, "BAD_ROW")
            if len(code_s) < 1 or len(code_s) > 10 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for c in code_s):
                return u.inv(tid, "BAD_ROW")
            if rtype_s not in ("negotiated", "fee", "percent"):
                return u.inv(tid, "BAD_RATE_TYPE")
            if net is None:
                return u.inv(tid, "BAD_ROW")
            if cents is None:
                return u.inv(tid, "BAD_CENTS")
            key = (npi_s, tin_s, code_s)
            val = (ref.strip(), rtype_s, cents, net)
            if key in uniq:
                if uniq[key] != val:
                    return u.inv(tid, "DUP_CONFLICT")
            else:
                uniq[key] = val
        total = sum(v[2] for v in uniq.values())
        return {"task_id": tid, "status": "valid", "input_rows": len(raw_rows), "unique_rows": len(uniq), "duplicates": len(raw_rows) - len(uniq), "total_cents": total}

    def fn_render_pbm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        allowed = {"ingredient", "disp_fee", "acq", "copay", "dir", "tx_fee"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "UNKNOWN_FIELD")
        def miss(v):
            return v is None or (isinstance(v, str) and v.strip() == "")
        missing = [f for f in ("ingredient", "disp_fee", "acq", "copay") if f not in d or miss(d.get(f))]
        if missing:
            return u.need(tid, missing)
        ing = u.int_in(d.get("ingredient"), 0, 10000000000)
        fee = u.int_in(d.get("disp_fee"), 0, 1000000000)
        acq = u.int_in(d.get("acq"), 0, 10000000000)
        cop = u.int_in(d.get("copay"), 0, 10000000000)
        raw_dir = d.get("dir", 0)
        raw_tx = d.get("tx_fee", 0)
        if raw_dir is None:
            raw_dir = 0
        if raw_tx is None:
            raw_tx = 0
        dv = u.int_in(raw_dir, 0, 1000000000)
        tv = u.int_in(raw_tx, 0, 1000000000)
        if ing is None or fee is None or acq is None or cop is None or dv is None or tv is None:
            return u.inv(tid, "BAD_CENTS")
        gross = ing + fee
        if gross <= 0:
            return u.inv(tid, "BAD_VALUE")
        cost = acq + dv + tv
        net = gross - cost
        bps = u.div_he(net * 10000, gross)
        return {"task_id": tid, "status": "valid", "gross_cents": gross, "cost_cents": cost, "net_cents": net, "copay_cents": cop, "margin_bps": bps}

    RENDER_FNS = {
        T1: fn_render_naic,
        T2: fn_render_pa,
        T3: fn_render_sla,
        T4: fn_render_tic,
        T5: fn_render_pbm,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_temp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("budget", "logs")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        budget = u.int_in(d["budget"], 0, 1000000)
        if budget is None:
            return u.inv(tid, "invalid_input")
        logs = d["logs"]
        if not isinstance(logs, list) or len(logs) < 1 or len(logs) > 50:
            return u.inv(tid, "invalid_input")
        total = 0
        for item in logs:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            if set(item.keys()) != {"stage", "min"}:
                return u.inv(tid, "invalid_input")
            stage = item["stage"]
            if not isinstance(stage, str) or stage not in ("warehouse", "transit", "clinic"):
                return u.inv(tid, "invalid_input")
            mins = u.int_in(item["min"], 0, 100000)
            if mins is None:
                return u.inv(tid, "invalid_input")
            total += mins
        return {"task_id": tid, "status": "valid", "total_minutes": total,
                "budget_minutes": budget, "over_by": total - budget if total > budget else 0,
                "within_budget": total <= budget}

    def fn_render_expiry(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "auths" in d and "auths_csv" in d:
            return u.inv(tid, "invalid_input")
        has_j = "auths" in d and d["auths"] is not None
        has_c = "auths_csv" in d and d["auths_csv"] is not None
        missing = []
        if "asof" not in d or d["asof"] is None:
            missing.append("asof")
        if not has_j and not has_c:
            missing.append("auths")
        if missing:
            return u.need(tid, missing)
        asof_s = d["asof"]
        if not isinstance(asof_s, str):
            return u.inv(tid, "invalid_input")
        asof = u.parse_date(asof_s)
        if asof is None:
            return u.inv(tid, "invalid_input")
        rows = []
        if has_c:
            parsed = u.parse_csv(d["auths_csv"], ("auth_id", "start", "end", "retro_days", "covered"), 50)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            for r in parsed:
                aid = u.str_id(r[0], 40)
                sd, ed = u.parse_date(r[1]), u.parse_date(r[2])
                rd = u.csv_int(r[3], 0, 365)
                cov = u.csv_bool(r[4])
                if aid is None or sd is None or ed is None or rd is None or cov is None:
                    return u.inv(tid, "invalid_input")
                rows.append((aid, sd, ed, rd, cov))
        else:
            arr = d["auths"]
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
                return u.inv(tid, "invalid_input")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                if set(item.keys()) != {"auth_id", "start", "end", "retro_days", "covered"}:
                    return u.inv(tid, "invalid_input")
                aid = u.str_id(item["auth_id"], 40)
                sraw, eraw = item["start"], item["end"]
                if not isinstance(sraw, str) or not isinstance(eraw, str):
                    return u.inv(tid, "invalid_input")
                sd, ed = u.parse_date(sraw), u.parse_date(eraw)
                rd = u.int_in(item["retro_days"], 0, 365)
                cov = item["covered"]
                if aid is None or sd is None or ed is None or rd is None or type(cov) is not bool:
                    return u.inv(tid, "invalid_input")
                rows.append((aid, sd, ed, rd, cov))
        seen = set()
        for aid, sd, ed, rd, cov in rows:
            if aid in seen or sd > ed:
                return u.inv(tid, "invalid_input")
            seen.add(aid)
        auths_out, events = [], []
        for aid, sd, ed, rd, cov in sorted(rows, key=lambda x: x[0]):
            r14 = ed - datetime.timedelta(days=14)
            r7 = ed - datetime.timedelta(days=7)
            retro = ed + datetime.timedelta(days=rd)
            active = sd <= asof <= ed
            auths_out.append({"id": aid, "end": ed.isoformat(), "days_left": (ed - asof).days,
                              "active": active, "covered": cov, "renewal_14": r14.isoformat(),
                              "renewal_7": r7.isoformat(), "retro_deadline": retro.isoformat()})
            if active:
                events.append({"uid": aid + "-r14", "date": r14.isoformat(), "kind": "renew14"})
                events.append({"uid": aid + "-r7", "date": r7.isoformat(), "kind": "renew7"})
                events.append({"uid": aid + "-retro", "date": retro.isoformat(), "kind": "retro"})
        events.sort(key=lambda e: (e["date"], e["uid"]))
        return {"task_id": tid, "status": "valid", "asof": asof.isoformat(),
                "active_count": sum(1 for a in auths_out if a["active"]),
                "auths": auths_out, "event_count": len(events), "events": events}

    def fn_render_units(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("approved", "threshold", "start", "end", "claims")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        approved = u.int_in(d["approved"], 1, 100000)
        threshold = u.int_in(d["threshold"], 0, 100000)
        if approved is None or threshold is None:
            return u.inv(tid, "invalid_input")
        sraw, eraw = d["start"], d["end"]
        if not isinstance(sraw, str) or not isinstance(eraw, str):
            return u.inv(tid, "invalid_input")
        start, end = u.parse_date(sraw), u.parse_date(eraw)
        if start is None or end is None or start > end:
            return u.inv(tid, "invalid_input")
        claims = d["claims"]
        if not isinstance(claims, list) or len(claims) < 1 or len(claims) > 50:
            return u.inv(tid, "invalid_input")
        deducted, late, window_count = 0, 0, 0
        for item in claims:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            if set(item.keys()) != {"dos", "units", "status"}:
                return u.inv(tid, "invalid_input")
            draw = item["dos"]
            if not isinstance(draw, str):
                return u.inv(tid, "invalid_input")
            dos = u.parse_date(draw)
            units = u.int_in(item["units"], 1, 100000)
            status = item["status"]
            if dos is None or units is None or not isinstance(status, str) or status not in ("billed", "scheduled"):
                return u.inv(tid, "invalid_input")
            if dos > end:
                late += 1
            elif start <= dos <= end:
                deducted += units
                window_count += 1
        remaining = approved - deducted
        return {"task_id": tid, "status": "valid", "deducted_units": deducted,
                "remaining_units": remaining, "window_claims": window_count,
                "late_dos_count": late, "alert": remaining <= threshold or late > 0}

    def fn_render_interest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("principal", "received", "paid", "sla_days", "apr_bps")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        principal = u.int_in(d["principal"], 1, 1000000000000)
        sla = u.int_in(d["sla_days"], 1, 365)
        apr = u.int_in(d["apr_bps"], 0, 10000)
        if principal is None or sla is None or apr is None:
            return u.inv(tid, "invalid_input")
        rraw, praw = d["received"], d["paid"]
        if not isinstance(rraw, str) or not isinstance(praw, str):
            return u.inv(tid, "invalid_input")
        received, paid = u.parse_date(rraw), u.parse_date(praw)
        if received is None or paid is None or paid < received:
            return u.inv(tid, "invalid_input")
        days = (paid - received).days
        overdue = days - sla if days > sla else 0
        interest = u.div_he(principal * apr * overdue, 10000 * 365)
        return {"task_id": tid, "status": "valid", "days_to_pay": days,
                "overdue_days": overdue, "interest_cents": interest,
                "total_owed_cents": principal + interest, "overdue": overdue > 0}

    def fn_render_caa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("asof", "providers")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        araw = d["asof"]
        if not isinstance(araw, str):
            return u.inv(tid, "invalid_input")
        asof = u.parse_date(araw)
        if asof is None:
            return u.inv(tid, "invalid_input")
        providers = d["providers"]
        if not isinstance(providers, list) or len(providers) < 1 or len(providers) > 50:
            return u.inv(tid, "invalid_input")
        seen = set()
        out, max_age, stale = [], 0, 0
        for item in providers:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            if set(item.keys()) != {"npi", "specialty", "address", "phone", "accepting", "verified"}:
                return u.inv(tid, "invalid_input")
            npi = item["npi"]
            if not isinstance(npi, str) or len(npi) != 10:
                return u.inv(tid, "invalid_input")
            for ch in npi:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "invalid_input")
            ds = "80840" + npi
            checksum = 0
            for idx, ch in enumerate(reversed(ds)):
                val = int(ch)
                if idx % 2 == 1:
                    val *= 2
                    if val > 9:
                        val -= 9
                checksum += val
            if checksum % 10 != 0:
                return u.inv(tid, "invalid_input")
            spec = u.str_id(item["specialty"], 80)
            addr = u.str_id(item["address"], 120)
            phone = item["phone"]
            accepting = item["accepting"]
            vraw = item["verified"]
            if spec is None or addr is None:
                return u.inv(tid, "invalid_input")
            if not isinstance(phone, str) or len(phone) != 12 or phone[3] != "-" or phone[7] != "-":
                return u.inv(tid, "invalid_input")
            if phone[0] < "2" or phone[0] > "9":
                return u.inv(tid, "invalid_input")
            for i, ch in enumerate(phone):
                if i == 3 or i == 7:
                    continue
                if ch < "0" or ch > "9":
                    return u.inv(tid, "invalid_input")
            if type(accepting) is not bool:
                return u.inv(tid, "invalid_input")
            if not isinstance(vraw, str):
                return u.inv(tid, "invalid_input")
            vd = u.parse_date(vraw)
            if vd is None or vd > asof:
                return u.inv(tid, "invalid_input")
            if npi in seen:
                return u.inv(tid, "invalid_input")
            seen.add(npi)
            age = (asof - vd).days
            old = age > 90
            if old:
                stale += 1
            if age > max_age:
                max_age = age
            out.append({"npi": npi, "age_days": age, "stale": old})
        out.sort(key=lambda r: r["npi"])
        return {"task_id": tid, "status": "valid", "provider_count": len(out),
                "stale_count": stale, "max_age_days": max_age,
                "compliant": stale == 0, "providers": out}

    RENDER_FNS = {
        "med-pharmacy-temp-stability-budget": fn_render_temp,
        "med-prior-auth-expiry-ics": fn_render_expiry,
        "med-prior-auth-unit-ledger": fn_render_units,
        "med-prompt-pay-interest-calc": fn_render_interest,
        "med-provider-directory-caa-90d-sla": fn_render_caa,
    }
    return RENDER_FNS


def _init_b3():
    def fn_r_cah(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        tob = u.str_id(d.get("tob"), 8)
        if tob is None or len(tob) != 4 or tob[:3] != "085" or tob[3] not in "0123456789":
            return u.inv(tid, "bad_input")
        revs = d.get("rev_codes")
        if type(revs) is not list or len(revs) < 1 or len(revs) > 50:
            return u.inv(tid, "bad_input")
        n = 0
        for item in revs:
            code = u.str_id(item, 8)
            if code is None or len(code) != 4 or code[:3] not in ("096", "097", "098"):
                return u.inv(tid, "bad_input")
            if code[3] not in "0123456789xX":
                return u.inv(tid, "bad_input")
            n += 1
        allowed = u.int_in(d.get("mpfs_allowed_cents"), 0, 100000000)
        if allowed is None:
            return u.inv(tid, "bad_input")
        reimb = u.div_he(allowed * 115 * 80, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_count": n,
            "mpfs_allowed_cents": allowed,
            "expected_reimb_cents": reimb,
        }

    def fn_r_pkg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        unit = u.str_id(d.get("billing_unit"), 8)
        if unit not in ("EA", "ML", "GM"):
            return u.inv(tid, "bad_input")
        pkg = u.int_in(d.get("pkg_size"), 1, 100000)
        if pkg is None:
            return u.inv(tid, "bad_input")
        qty = u.int_in(d.get("qty"), 1, 100000000)
        if qty is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "multiple_ok": qty % pkg == 0,
            "packages": qty // pkg,
        }

    def fn_r_ivpo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        a = u.parse_date(d.get("iv_start"))
        b = u.parse_date(d.get("iv_end"))
        c = u.parse_date(d.get("po_start"))
        e = u.parse_date(d.get("po_end"))
        if a is None or b is None or c is None or e is None:
            return u.inv(tid, "bad_input")
        if b < a or e < c:
            return u.inv(tid, "bad_input")
        days = (b - a).days + 1
        overlap = not (e < a or c > b)
        return {
            "task_id": tid,
            "status": "valid",
            "iv_days": days,
            "iv_hours": days * 24,
            "po_overlap": overlap,
        }

    def fn_r_bio(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        ref = u.str_id(d.get("ref_ndc"), 20)
        bio = u.str_id(d.get("bio_ndc"), 20)
        if ref is None or bio is None or len(ref) != 11 or len(bio) != 11:
            return u.inv(tid, "bad_input")
        for ch in ref + bio:
            if ch not in "0123456789":
                return u.inv(tid, "bad_input")
        if ref == bio:
            return u.inv(tid, "bad_input")
        if type(d.get("fda_ok")) is not bool:
            return u.inv(tid, "bad_input")
        state = u.str_id(d.get("state"), 8)
        limits = {"CA": 24, "TX": 24, "NY": 48, "FL": 24, "OH": 72}
        if state not in limits:
            return u.inv(tid, "bad_input")
        delay = u.int_in(d.get("delay_hrs"), 0, 100000)
        if delay is None or type(d.get("notified")) is not bool:
            return u.inv(tid, "bad_input")
        within = delay <= limits[state]
        return {
            "task_id": tid,
            "status": "valid",
            "fda_ok": d["fda_ok"],
            "notify_within_limit": within,
            "substitution_allowed": d["fda_ok"] and d["notified"] and within,
        }

    def fn_r_rx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        written = u.parse_date(d.get("written_date"))
        as_of = u.parse_date(d.get("as_of"))
        if written is None or as_of is None:
            return u.inv(tid, "bad_input")
        sched = u.str_id(d.get("schedule"), 8)
        if sched not in ("none", "II", "III", "IV", "V"):
            return u.inv(tid, "bad_input")
        refills = u.int_in(d.get("refills"), 0, 20)
        fills = u.int_in(d.get("fills"), 0, 20)
        if refills is None or fills is None:
            return u.inv(tid, "bad_input")
        if sched == "II":
            cap, days = 0, 180
        elif sched == "none":
            cap, days = 20, 365
        else:
            cap, days = 5, 180
        if refills > cap or fills > refills + 1:
            return u.inv(tid, "bad_input")
        expiry = type(written).fromordinal(written.toordinal() + days)
        used = fills - 1 if fills > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "max_refills": cap,
            "validity_days": days,
            "expiry_date": expiry.isoformat(),
            "expired": as_of > expiry,
            "refills_left": refills - used,
        }

    RENDER_FNS = {
        "med-rural-cah-method-ii-115pct-calc": fn_r_cah,
        "med-rx-allergy-syringe-kit-epipen-qty": fn_r_pkg,
        "med-rx-antibiotic-iv-to-po-flag-log": fn_r_ivpo,
        "med-rx-biosimilar-interchange-state": fn_r_bio,
        "med-rx-expiration-refill-limit-check": fn_r_rx,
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
