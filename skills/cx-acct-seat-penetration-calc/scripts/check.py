#!/usr/bin/env python3
"""Clean-room independent verifier for cx-acct-seat-penetration-calc."""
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
  "cx-acct-seat-penetration-calc": "cx-acct-seat-penetration-calc",
  "cx-acct-whitespace-matrix-qa": "cx-acct-whitespace-matrix-qa",
  "cx-ae-capacity-headcount-math": "cx-ae-capacity-headcount-math",
  "cx-bad-debt-comm-adjust-calc": "cx-bad-debt-comm-adjust-calc",
  "cx-bookings-billings-cash-tie": "cx-bookings-billings-cash-tie",
  "cx-crm-dated-fx-table-tie": "cx-crm-dated-fx-table-tie",
  "cx-crm-erp-account-id-parity": "cx-crm-erp-account-id-parity",
  "cx-crm-field-sync-type-qa": "cx-crm-field-sync-type-qa",
  "cx-crm-gdpr-tombstone-check": "cx-crm-gdpr-tombstone-check",
  "cx-crm-picklist-drift-audit": "cx-crm-picklist-drift-audit",
  "cx-opp-multithread-count-qa": "cx-opp-multithread-count-qa",
  "cx-opp-zero-amt-contact-qa": "cx-opp-zero-amt-contact-qa",
  "cx-optout-cross-crm-sync": "cx-optout-cross-crm-sync",
  "cx-orderform-opp-prod-tieout": "cx-orderform-opp-prod-tieout",
  "cx-outbound-copy-spam-lint": "cx-outbound-copy-spam-lint",
  "cx-overage-invoice-crm-sync": "cx-overage-invoice-crm-sync",
  "cx-parent-acct-arr-rollup": "cx-parent-acct-arr-rollup",
  "cx-parent-child-acct-rollup": "cx-parent-child-acct-rollup",
  "cx-partner-cert-tier-audit": "cx-partner-cert-tier-audit",
  "cx-partner-deal-reg-conflict": "cx-partner-deal-reg-conflict"
}
REQ_FIELDS = {
  "cx-acct-seat-penetration-calc": [
    "account_id",
    "licensed_seats",
    "addressable_headcount",
    "seat_price_cents"
  ],
  "cx-acct-whitespace-matrix-qa": [
    "account_id",
    "arr_cents",
    "suite_skus",
    "owned_skus"
  ],
  "cx-ae-capacity-headcount-math": [
    "annual_target_cents",
    "quota_per_rep_cents",
    "ramp_months",
    "attrition_bps",
    "starting_aes"
  ],
  "cx-bad-debt-comm-adjust-calc": [
    "lines"
  ],
  "cx-bookings-billings-cash-tie": [
    "lines"
  ],
  "cx-crm-dated-fx-table-tie": [
    "deals",
    "rates"
  ],
  "cx-crm-erp-account-id-parity": [
    "crm",
    "erp"
  ],
  "cx-crm-field-sync-type-qa": [
    "mappings"
  ],
  "cx-crm-gdpr-tombstone-check": [
    "tombstones"
  ],
  "cx-crm-picklist-drift-audit": [
    "items"
  ],
  "cx-opp-multithread-count-qa": [
    "stage",
    "internal_domain",
    "attendees"
  ],
  "cx-opp-zero-amt-contact-qa": [
    "amount",
    "contact_roles",
    "lead_source",
    "close_date",
    "as_of"
  ],
  "cx-optout-cross-crm-sync": [
    "salesforce_optouts",
    "hubspot_optouts",
    "outreach_optouts",
    "active_profiles"
  ],
  "cx-orderform-opp-prod-tieout": [
    "signed",
    "crm"
  ],
  "cx-outbound-copy-spam-lint": [
    "template"
  ],
  "cx-overage-invoice-crm-sync": [
    "invoices",
    "opps"
  ],
  "cx-parent-acct-arr-rollup": [
    "total",
    "contracts"
  ],
  "cx-parent-child-acct-rollup": [
    "accounts"
  ],
  "cx-partner-cert-tier-audit": [
    "partner_id",
    "arr",
    "as_of",
    "certs"
  ],
  "cx-partner-deal-reg-conflict": [
    "domain",
    "submitted",
    "approved",
    "touches"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-acct-seat-penetration-calc": [
    "account_id",
    "addressable_headcount",
    "licensed_seats",
    "seat_price_cents"
  ],
  "cx-acct-whitespace-matrix-qa": [
    "account_id",
    "arr_cents",
    "owned_skus",
    "pipeline_skus",
    "suite_skus"
  ],
  "cx-ae-capacity-headcount-math": [
    "annual_target_cents",
    "attrition_bps",
    "quota_per_rep_cents",
    "ramp_months",
    "starting_aes"
  ],
  "cx-bad-debt-comm-adjust-calc": [
    "lines",
    "lines_csv"
  ],
  "cx-bookings-billings-cash-tie": [
    "lines",
    "lines_csv"
  ],
  "cx-crm-dated-fx-table-tie": [
    "deals",
    "rates"
  ],
  "cx-crm-erp-account-id-parity": [
    "crm",
    "erp"
  ],
  "cx-crm-field-sync-type-qa": [
    "mappings"
  ],
  "cx-crm-gdpr-tombstone-check": [
    "contacts",
    "contacts_csv",
    "tombstones"
  ],
  "cx-crm-picklist-drift-audit": [
    "items"
  ],
  "cx-opp-multithread-count-qa": [
    "attendees",
    "internal_domain",
    "stage"
  ],
  "cx-opp-zero-amt-contact-qa": [
    "amount",
    "as_of",
    "close_date",
    "contact_roles",
    "lead_source"
  ],
  "cx-optout-cross-crm-sync": [
    "active_profiles",
    "hubspot_optouts",
    "outreach_optouts",
    "salesforce_optouts"
  ],
  "cx-orderform-opp-prod-tieout": [
    "crm",
    "signed"
  ],
  "cx-outbound-copy-spam-lint": [
    "template"
  ],
  "cx-overage-invoice-crm-sync": [
    "invoices",
    "opps"
  ],
  "cx-parent-acct-arr-rollup": [
    "contracts",
    "total"
  ],
  "cx-parent-child-acct-rollup": [
    "accounts"
  ],
  "cx-partner-cert-tier-audit": [
    "arr",
    "as_of",
    "certs",
    "partner_id"
  ],
  "cx-partner-deal-reg-conflict": [
    "approved",
    "domain",
    "submitted",
    "touches"
  ]
}.items()}
CSV_MODES = {
  "cx-bad-debt-comm-adjust-calc": [
    "lines",
    "lines_csv"
  ],
  "cx-bookings-billings-cash-tie": [
    "lines",
    "lines_csv"
  ],
  "cx-crm-gdpr-tombstone-check": [
    "contacts",
    "contacts_csv"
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_seat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        keys = ["account_id", "licensed_seats", "addressable_headcount", "seat_price_cents"]
        missing = []
        for k in keys:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        account = u.str_id(d.get("account_id"))
        if account is None:
            return u.inv(tid, "bad_account_id")
        licensed = u.int_in(d.get("licensed_seats"), 0, 100000000)
        if licensed is None:
            return u.inv(tid, "bad_licensed_seats")
        headcount = u.int_in(d.get("addressable_headcount"), 1, 100000000)
        if headcount is None:
            return u.inv(tid, "bad_addressable_headcount")
        seat_price = u.int_in(d.get("seat_price_cents"), 0, 1000000000)
        if seat_price is None:
            return u.inv(tid, "bad_seat_price_cents")
        penetration = u.div_he(licensed * 10000, headcount)
        remaining = headcount - licensed
        if remaining < 0:
            remaining = 0
        return {"task_id": tid, "status": "valid", "account_id": account, "penetration_bps": penetration, "whitespace_seats": remaining, "expansion_tam_cents": remaining * seat_price}

    def fn_check_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        required = ["account_id", "arr_cents", "suite_skus", "owned_skus"]
        absent = [k for k in required if d.get(k) is None]
        if absent:
            return u.need(tid, sorted(absent))
        account = u.str_id(d.get("account_id"))
        if account is None:
            return u.inv(tid, "bad_account_id")
        arr = u.int_in(d.get("arr_cents"), 0, 1000000000000)
        if arr is None:
            return u.inv(tid, "bad_arr_cents")
        raw_lists = [d.get("suite_skus"), d.get("owned_skus"), d.get("pipeline_skus") if d.get("pipeline_skus") is not None else []]
        for raw in raw_lists:
            if not isinstance(raw, list):
                return u.inv(tid, "bad_sku_list")
        clean = []
        for raw in raw_lists:
            vals = []
            for item in raw:
                if not isinstance(item, str):
                    return u.inv(tid, "bad_sku_list")
                checked = u.str_id(item)
                if checked is None:
                    return u.inv(tid, "bad_sku_list")
                vals.append(checked)
            clean.append(vals)
        suite = clean[0]
        owned = clean[1]
        pipe = clean[2]
        if not suite or len(set(suite)) != len(suite):
            return u.inv(tid, "bad_suite_skus")
        suite_set = set(suite)
        owned_set = set(owned)
        pipe_set = set(pipe)
        if (owned_set | pipe_set) - suite_set:
            return u.inv(tid, "unknown_sku")
        if owned_set & pipe_set:
            return u.inv(tid, "overlap_sku")
        rows = []
        unowned = 0
        for sku in suite:
            if sku in owned_set:
                state = "Owned"
            elif sku in pipe_set:
                state = "In-Pipeline"
            else:
                state = "Unowned"
                unowned += 1
            rows.append({"sku": sku, "state": state})
        return {"task_id": tid, "status": "valid", "account_id": account, "matrix": rows, "owned_count": len(owned_set), "pipeline_count": len(pipe_set), "unowned_count": unowned, "whitespace_arr_cents": arr * unowned, "rank": 1}

    def fn_check_ae(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        fields = ["annual_target_cents", "quota_per_rep_cents", "ramp_months", "attrition_bps", "starting_aes"]
        missing = []
        for f in fields:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, sorted(missing))
        target = u.int_in(d.get("annual_target_cents"), 0, 1000000000000)
        if target is None:
            return u.inv(tid, "bad_annual_target_cents")
        quota = u.int_in(d.get("quota_per_rep_cents"), 1, 1000000000000)
        if quota is None:
            return u.inv(tid, "bad_quota_per_rep_cents")
        ramp = u.int_in(d.get("ramp_months"), 0, 24)
        if ramp is None:
            return u.inv(tid, "bad_ramp_months")
        attrition = u.int_in(d.get("attrition_bps"), 0, 10000)
        if attrition is None:
            return u.inv(tid, "bad_attrition_bps")
        starting = u.int_in(d.get("starting_aes"), 0, 1000000)
        if starting is None:
            return u.inv(tid, "bad_starting_aes")
        effective = quota * (10000 - attrition)
        if effective <= 0:
            if target != 0:
                return u.inv(tid, "zero_effective_quota")
            required_fte = 0
        else:
            required_fte = 0
            if target > 0:
                numerator = target * 10000
                required_fte = (numerator + effective - 1) // effective
        existing = u.div_he(starting * quota * (10000 - attrition), 10000)
        gap = target - existing
        if gap < 0:
            gap = 0
        if ramp == 0:
            ramp_bps = 120000
        else:
            total = 0
            for month in range(1, 13):
                capped = month if month < ramp else ramp
                total += u.div_he(capped * 10000, ramp)
            ramp_bps = total
        per_hire = u.div_he(quota * ramp_bps * (10000 - attrition), 120000 * 10000)
        if per_hire <= 0:
            if gap > 0:
                return u.inv(tid, "zero_hire_capacity")
            hires = 0
        else:
            hires = 0
            if gap > 0:
                hires = (gap + per_hire - 1) // per_hire
        quarterly = (hires + 3) // 4
        return {"task_id": tid, "status": "valid", "required_fte": required_fte, "existing_capacity_cents": existing, "gap_cents": gap, "ramp_effective_bps": ramp_bps, "per_hire_capacity_cents": per_hire, "required_hires": hires, "quarterly_hires": quarterly}

    def fn_check_baddebt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        cols = ("invoice_id", "rep_id", "invoice_cents", "commission_cents", "days_overdue", "written_off", "commission_paid")
        csv_text = d.get("lines_csv")
        json_rows = d.get("lines")
        clean = []
        if csv_text is not None:
            if not isinstance(csv_text, str):
                return u.inv(tid, "bad_lines_csv")
            table = u.parse_csv(csv_text, cols, max_rows=50)
            if table is None:
                return u.inv(tid, "bad_lines_csv")
            for row in table:
                if not isinstance(row, list) or len(row) != 7:
                    return u.inv(tid, "bad_row_width")
                vals = [
                    u.str_id(row[0]),
                    u.str_id(row[1]),
                    u.csv_int(row[2], 0, 1000000000000),
                    u.csv_int(row[3], 0, 1000000000000),
                    u.csv_int(row[4], 0, 100000),
                    u.csv_bool(row[5]),
                    u.csv_bool(row[6]),
                ]
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_row")
                clean.append(tuple(vals))
        elif json_rows is not None:
            if not isinstance(json_rows, list):
                return u.inv(tid, "bad_lines")
            for item in json_rows:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                wo = item.get("written_off")
                paid = item.get("commission_paid")
                if isinstance(wo, str):
                    wo = u.csv_bool(wo)
                elif not isinstance(wo, bool):
                    wo = None
                if isinstance(paid, str):
                    paid = u.csv_bool(paid)
                elif not isinstance(paid, bool):
                    paid = None
                vals = [
                    u.str_id(item.get("invoice_id")),
                    u.str_id(item.get("rep_id")),
                    u.int_in(item.get("invoice_cents"), 0, 1000000000000),
                    u.int_in(item.get("commission_cents"), 0, 1000000000000),
                    u.int_in(item.get("days_overdue"), 0, 100000),
                    wo,
                    paid,
                ]
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_row")
                clean.append(tuple(vals))
        else:
            return u.need(tid, ["lines"])
        by_rep = {}
        writeoff_cents = 0
        matched = 0
        total_ded = 0
        for inv_id, rep, invc, comm, days, wo, paid in clean:
            if days > 120 and wo:
                writeoff_cents += invc
                if paid:
                    by_rep[rep] = by_rep.get(rep, 0) + comm
                    matched += 1
                    total_ded += comm
        rep_rows = [{"rep_id": rep, "deduction_cents": by_rep[rep]} for rep in sorted(by_rep)]
        return {"task_id": tid, "status": "valid", "rep_deductions": rep_rows, "matched_invoices": matched, "writeoff_invoice_cents": writeoff_cents, "total_deduction_cents": total_ded}

    def fn_check_bookings(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        cols = ("deal_id", "quarter", "bookings_cents", "term_months", "billed_cents", "cash_cents")
        csv_text = d.get("lines_csv")
        json_rows = d.get("lines")
        clean = []
        if csv_text is not None:
            if not isinstance(csv_text, str):
                return u.inv(tid, "bad_lines_csv")
            table = u.parse_csv(csv_text, cols, max_rows=50)
            if table is None:
                return u.inv(tid, "bad_lines_csv")
            for row in table:
                if not isinstance(row, list) or len(row) != 6:
                    return u.inv(tid, "bad_row_width")
                vals = [
                    u.str_id(row[0]),
                    u.str_id(row[1]),
                    u.csv_int(row[2], 0, 1000000000000),
                    u.csv_int(row[3], 1, 120),
                    u.csv_int(row[4], 0, 1000000000000),
                    u.csv_int(row[5], 0, 1000000000000),
                ]
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_row")
                clean.append(tuple(vals))
        elif json_rows is not None:
            if not isinstance(json_rows, list):
                return u.inv(tid, "bad_lines")
            for item in json_rows:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                vals = [
                    u.str_id(item.get("deal_id")),
                    u.str_id(item.get("quarter")),
                    u.int_in(item.get("bookings_cents"), 0, 1000000000000),
                    u.int_in(item.get("term_months"), 1, 120),
                    u.int_in(item.get("billed_cents"), 0, 1000000000000),
                    u.int_in(item.get("cash_cents"), 0, 1000000000000),
                ]
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_row")
                clean.append(tuple(vals))
        else:
            return u.need(tid, ["lines"])
        agg = {}
        for did, q, book, term, billed, cash in clean:
            adj = u.div_he(book * 3, term)
            entry = agg.setdefault(q, [0, 0, 0, 0])
            entry[0] += book
            entry[1] += adj
            entry[2] += billed
            entry[3] += cash
        qrows = []
        tb = ta = tbil = tc = 0
        all_tied = True
        for q in sorted(agg):
            b, adj, bil, ca = agg[q]
            tie_b = adj == bil
            tie_c = bil == ca
            if not (tie_b and tie_c):
                all_tied = False
            qrows.append({"quarter": q, "bookings_cents": b, "adjusted_billings_cents": adj, "billed_cents": bil, "cash_cents": ca, "billed_tie": tie_b, "cash_tie": tie_c})
            tb += b
            ta += adj
            tbil += bil
            tc += ca
        return {"task_id": tid, "status": "valid", "quarters": qrows, "total_bookings_cents": tb, "total_adjusted_billings_cents": ta, "total_billed_cents": tbil, "total_cash_cents": tc, "all_tied": all_tied}

    CHECK_FNS = {
        "cx-acct-seat-penetration-calc": fn_check_seat,
        "cx-acct-whitespace-matrix-qa": fn_check_matrix,
        "cx-ae-capacity-headcount-math": fn_check_ae,
        "cx-bad-debt-comm-adjust-calc": fn_check_baddebt,
        "cx-bookings-billings-cash-tie": fn_check_bookings,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_fx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_INPUT")
        miss = []
        if "deals" not in d or d["deals"] is None:
            miss.append("deals")
        if "rates" not in d or d["rates"] is None:
            miss.append("rates")
        if miss:
            return u.need(tid, miss)
        dls = d["deals"]
        rts = d["rates"]
        if type(dls) is not list or type(rts) is not list:
            return u.inv(tid, "BAD_INPUT")
        if len(dls) < 1 or len(rts) < 1 or len(dls) > 50 or len(rts) > 200:
            return u.inv(tid, "BAD_INPUT")
        table = {}
        for row in rts:
            if type(row) is not dict or not ("d" in row and "c" in row and "r" in row):
                return u.inv(tid, "BAD_INPUT")
            dd = u.parse_date(row["d"])
            cc = u.str_id(row["c"], 8)
            rr = u.int_in(row["r"], 0, 1000000000)
            if dd is None or cc is None or rr is None:
                return u.inv(tid, "BAD_INPUT")
            k = (dd, cc)
            if k in table:
                return u.inv(tid, "BAD_INPUT")
            table[k] = rr
        total = 0
        n = 0
        for row in dls:
            if type(row) is not dict or not ("d" in row and "c" in row and "a" in row):
                return u.inv(tid, "BAD_INPUT")
            dd = u.parse_date(row["d"])
            cc = u.str_id(row["c"], 8)
            aa = u.int_in(row["a"], 0, 1000000000000)
            if dd is None or cc is None or aa is None:
                return u.inv(tid, "BAD_INPUT")
            rv = table.get((dd, cc))
            if rv is None:
                return u.inv(tid, "BAD_INPUT")
            total += u.div_he(aa * rv, 10000)
            n += 1
        return {"task_id": tid, "status": "valid", "total_usd_cents": total, "deals_converted": n}

    def fn_check_erp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_INPUT")
        miss = []
        if "crm" not in d or d["crm"] is None:
            miss.append("crm")
        if "erp" not in d or d["erp"] is None:
            miss.append("erp")
        if miss:
            return u.need(tid, miss)
        crm = d["crm"]
        erp = d["erp"]
        if type(crm) is not list or type(erp) is not list:
            return u.inv(tid, "BAD_INPUT")
        if len(crm) < 1 or len(erp) < 1 or len(crm) > 50 or len(erp) > 50:
            return u.inv(tid, "BAD_INPUT")
        emap = {}
        for e in erp:
            if type(e) is not dict or not ("i" in e and "c" in e and "l" in e):
                return u.inv(tid, "BAD_INPUT")
            eid = u.str_id(e["i"], 40)
            cur = u.str_id(e["c"], 8)
            leg = u.str_id(e["l"], 20)
            if eid is None or cur is None or leg is None or eid in emap:
                return u.inv(tid, "BAD_INPUT")
            emap[eid] = (cur, leg)
        seen = set()
        used = set()
        matched = 0
        mismatched = 0
        for c in crm:
            if type(c) is not dict or not ("i" in c and "e" in c and "c" in c and "l" in c):
                return u.inv(tid, "BAD_INPUT")
            cid = u.str_id(c["i"], 40)
            eid = u.str_id(c["e"], 40)
            cur = u.str_id(c["c"], 8)
            leg = u.str_id(c["l"], 20)
            if cid is None or eid is None or cur is None or leg is None:
                return u.inv(tid, "BAD_INPUT")
            if cid in seen:
                return u.inv(tid, "BAD_INPUT")
            seen.add(cid)
            target = emap.get(eid)
            if target is None or target[0] != cur or target[1] != leg or eid in used:
                mismatched += 1
            else:
                used.add(eid)
                matched += 1
        return {"task_id": tid, "status": "valid", "parity": (mismatched == 0 and len(used) == len(emap)), "matched": matched, "mismatched": mismatched}

    def fn_check_sync(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_INPUT")
        if "mappings" not in d or d["mappings"] is None:
            return u.need(tid, ["mappings"])
        mappings = d["mappings"]
        if type(mappings) is not list or len(mappings) < 1 or len(mappings) > 50:
            return u.inv(tid, "BAD_INPUT")
        type_mm = 0
        pick_mm = 0
        trunc = 0
        both = set()
        for m in mappings:
            if type(m) is not dict or not ("s" in m and "t" in m and "st" in m and "tt" in m and "w" in m and "p" in m):
                return u.inv(tid, "BAD_INPUT")
            s = u.str_id(m["s"], 40)
            t = u.str_id(m["t"], 40)
            st = u.str_id(m["st"], 20)
            tt = u.str_id(m["tt"], 20)
            w = u.str_id(m["w"], 10)
            p = m["p"]
            if s is None or t is None or st is None or tt is None or w is None:
                return u.inv(tid, "BAD_INPUT")
            if w != "in" and w != "out" and w != "both":
                return u.inv(tid, "BAD_INPUT")
            if type(p) is not bool:
                return u.inv(tid, "BAD_INPUT")
            if st != tt:
                type_mm += 1
            if st == "picklist" and tt == "picklist" and p is False:
                pick_mm += 1
            if st == "text" and (tt == "picklist" or tt == "phone" or tt == "email"):
                trunc += 1
            if w == "both" and s != t:
                both.add((s, t))
        loops = 0
        seen_pairs = set()
        for a, b in both:
            if (b, a) in both:
                pair = (a, b) if a < b else (b, a)
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    loops += 1
        return {"task_id": tid, "status": "valid", "type_mismatches": type_mm, "picklist_mismatches": pick_mm, "truncation_risks": trunc, "overwrite_loops": loops}

    def fn_check_gdpr(tid, d, u):
        import hashlib
        if type(d) is not dict:
            return u.inv(tid, "BAD_INPUT")
        miss = []
        if "tombstones" not in d or d["tombstones"] is None:
            miss.append("tombstones")
        j = "contacts" in d and d["contacts"] is not None
        c = "contacts_csv" in d and d["contacts_csv"] is not None
        if not j and not c:
            miss.append("contacts")
        if miss:
            return u.need(tid, miss)
        if j and c:
            return u.inv(tid, "BAD_INPUT")
        tbs = d["tombstones"]
        if type(tbs) is not list or len(tbs) > 1000:
            return u.inv(tid, "BAD_INPUT")
        tset = set()
        for h in tbs:
            if type(h) is not str or len(h) != 64:
                return u.inv(tid, "BAD_INPUT")
            for ch in h:
                if ch not in "0123456789abcdef":
                    return u.inv(tid, "BAD_INPUT")
            tset.add(h)
        emails = []
        if j:
            raw = d["contacts"]
            if type(raw) is not list or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "BAD_INPUT")
            for x in raw:
                if type(x) is not dict or not ("email" in x and "age" in x and "consent" in x):
                    return u.inv(tid, "BAD_INPUT")
                es = u.str_id(x["email"], 120)
                age = u.int_in(x["age"], 0, 150)
                consent = x["consent"]
                if es is None or age is None or type(consent) is not bool:
                    return u.inv(tid, "BAD_INPUT")
                norm = es.strip().lower()
                if not norm or "@" not in norm:
                    return u.inv(tid, "BAD_INPUT")
                emails.append(norm)
        else:
            raw = d["contacts_csv"]
            if type(raw) is not str:
                return u.inv(tid, "BAD_INPUT")
            rows = u.parse_csv(raw, ("email", "age", "consent"))
            if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "BAD_INPUT")
            for idx, row in enumerate(rows):
                if type(row) is not list and type(row) is not tuple:
                    return u.inv(tid, "BAD_INPUT")
                if len(row) != 3:
                    return u.inv(tid, "BAD_INPUT")
                if idx == 0 and row[0] == "email" and row[1] == "age" and row[2] == "consent":
                    continue
                if type(row[0]) is not str or type(row[1]) is not str or type(row[2]) is not str:
                    return u.inv(tid, "BAD_INPUT")
                es = u.str_id(row[0], 120)
                age = u.csv_int(row[1], 0, 150)
                consent = u.csv_bool(row[2])
                if es is None or age is None or consent is None:
                    return u.inv(tid, "BAD_INPUT")
                norm = es.strip().lower()
                if not norm or "@" not in norm:
                    return u.inv(tid, "BAD_INPUT")
                emails.append(norm)
            if len(emails) == 0:
                return u.inv(tid, "BAD_INPUT")
        blocked = 0
        allowed = 0
        for em in emails:
            digest = hashlib.sha256(em.encode("utf-8")).hexdigest()
            if digest in tset:
                blocked += 1
            else:
                allowed += 1
        return {"task_id": tid, "status": "valid", "blocked": blocked > 0, "blocked_count": blocked, "allowed_count": allowed}

    def fn_check_pick(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "BAD_INPUT")
        if "items" not in d or d["items"] is None:
            return u.need(tid, ["items"])
        items = d["items"]
        if type(items) is not list or len(items) < 1 or len(items) > 50:
            return u.inv(tid, "BAD_INPUT")
        canon = {
            "lead_source": {"web", "referral", "event", "outbound", "partner", "other"},
            "industry": {"saas", "fintech", "healthcare", "retail", "manufacturing", "other"},
            "loss_reason": {"price", "competition", "no_budget", "timing", "no_decision", "other"},
        }
        alias = {
            ("lead_source", "website"): "web",
            ("lead_source", "web site"): "web",
            ("lead_source", "trade show"): "event",
            ("lead_source", "cold call"): "outbound",
            ("industry", "software"): "saas",
            ("industry", "financial services"): "fintech",
            ("industry", "health care"): "healthcare",
            ("loss_reason", "too expensive"): "price",
            ("loss_reason", "lost to competitor"): "competition",
            ("loss_reason", "no budget"): "no_budget",
        }
        remap = {}
        for it in items:
            if type(it) is not dict or not ("f" in it and "v" in it):
                return u.inv(tid, "BAD_INPUT")
            f = u.str_id(it["f"], 20)
            v = u.str_id(it["v"], 60)
            if f is None or v is None or f not in canon:
                return u.inv(tid, "BAD_INPUT")
            norm = " ".join(v.strip().lower().split())
            if not norm:
                return u.inv(tid, "BAD_INPUT")
            if norm in canon[f]:
                target = norm
            else:
                target = alias.get((f, norm), "other")
            if v != target:
                remap[(f, v)] = target
            if len(remap) > 50:
                return u.inv(tid, "BAD_INPUT")
        table = []
        for f, v in sorted(remap):
            table.append({"f": f, "v": v, "to": remap[(f, v)]})
        return {"task_id": tid, "status": "valid", "total": len(items), "rogue_count": len(table), "remap": table}

    CHECK_FNS = {
        "cx-crm-dated-fx-table-tie": fn_check_fx,
        "cx-crm-erp-account-id-parity": fn_check_erp,
        "cx-crm-field-sync-type-qa": fn_check_sync,
        "cx-crm-gdpr-tombstone-check": fn_check_gdpr,
        "cx-crm-picklist-drift-audit": fn_check_pick,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_opp_multithread_count(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("stage", "internal_domain", "attendees") if k not in d]
        if miss:
            return u.need(tid, miss)
        stage = d.get("stage")
        dom = d.get("internal_domain")
        att = d.get("attendees")
        valid = isinstance(stage, str) and isinstance(dom, str) and isinstance(att, list) and len(att) <= 200
        if not valid or stage not in ("1", "2", "3", "4", "5"):
            return u.inv(tid, "bad_input")
        dom = dom.strip().lower()
        if dom == "" or "@" in dom:
            return u.inv(tid, "bad_input")
        ext = set()
        for item in att:
            if not isinstance(item, str):
                return u.inv(tid, "bad_input")
            e = item.strip().lower()
            if e.count("@") == 1:
                parts = e.split("@")
                if parts[0] and parts[1] and parts[1] != dom:
                    ext.add(e)
        cnt = len(ext)
        qual = stage == "3" or stage == "4" or stage == "5"
        return {"task_id": tid, "status": "valid", "qualified": qual, "unique_external_attendees": cnt, "flagged": bool(qual and cnt < 2)}

    def fn_check_opp_zero_amt_contact(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("amount", "contact_roles", "lead_source", "close_date", "as_of"):
            if k not in d:
                need.append(k)
        if need:
            return u.need(tid, need)
        amount = u.int_in(d.get("amount"), 0, 1000000000)
        roles = u.int_in(d.get("contact_roles"), 0, 1000000)
        src = d.get("lead_source")
        cdate = u.parse_date(d.get("close_date"))
        asof = u.parse_date(d.get("as_of"))
        if amount is None or roles is None or not isinstance(src, str) or cdate is None or asof is None:
            return u.inv(tid, "bad_input")
        issues = []
        if amount == 0 or amount == 1:
            issues.append("placeholder_amount")
        if roles < 1:
            issues.append("no_contact_roles")
        if len(src.strip()) == 0:
            issues.append("missing_lead_source")
        if not cdate >= asof:
            issues.append("past_close")
        return {"task_id": tid, "status": "valid", "ok": len(issues) == 0, "issues": issues}

    def fn_check_optout_cross_crm_sync(tid, d, u):
        keys = ("salesforce_optouts", "hubspot_optouts", "outreach_optouts", "active_profiles")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing_fields = [k for k in keys if k not in d]
        if missing_fields:
            return u.need(tid, missing_fields)
        parsed = []
        for k in keys:
            arr = d.get(k)
            if not isinstance(arr, list) or len(arr) > 300:
                return u.inv(tid, "bad_input")
            cur = set()
            for raw in arr:
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_input")
                email = raw.strip().lower()
                if email.count("@") != 1:
                    return u.inv(tid, "bad_input")
                p = email.split("@")
                if len(p) != 2 or not p[0] or not p[1]:
                    return u.inv(tid, "bad_input")
                cur.add(email)
            parsed.append(cur)
        all_opt = parsed[0].union(parsed[1], parsed[2])
        missing = sorted(parsed[3].intersection(all_opt))
        return {"task_id": tid, "status": "valid", "union_count": len(all_opt), "missing": missing, "ok": len(missing) == 0}

    def fn_check_orderform_opp_prod_tieout(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("signed", "crm") if k not in d]
        if miss:
            return u.need(tid, miss)
        sides = []
        for k in ("signed", "crm"):
            arr = d.get(k)
            if not isinstance(arr, list) or len(arr) > 100:
                return u.inv(tid, "bad_input")
            rows = []
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                if not all(x in item for x in ("sku", "qty", "start", "end", "cents")):
                    return u.inv(tid, "bad_input")
                sku = item.get("sku")
                qty = u.int_in(item.get("qty"), 1, 1000000)
                cents = u.int_in(item.get("cents"), 0, 1000000000000)
                sd = u.parse_date(item.get("start"))
                ed = u.parse_date(item.get("end"))
                if not isinstance(sku, str) or len(sku) == 0 or len(sku) > 80 or qty is None or cents is None or sd is None or ed is None:
                    return u.inv(tid, "bad_input")
                if ed < sd:
                    return u.inv(tid, "bad_input")
                rows.append((sku, qty, sd, ed, cents))
            sides.append(sorted(rows))
        from collections import Counter
        a, b = sides
        ca, cb = Counter(a), Counter(b)
        var = sum((ca - cb).values()) + sum((cb - ca).values())
        return {"task_id": tid, "status": "valid", "ok": a == b, "signed_count": len(a), "crm_count": len(b), "variance": var}

    def fn_check_outbound_copy_spam_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "template" not in d:
            return u.need(tid, ["template"])
        t = d.get("template")
        if not isinstance(t, str) or len(t) > 20000:
            return u.inv(tid, "bad_input")
        import re
        words = len(t.split())
        low = t.lower()
        links = len(re.findall(r"(?:https?://(?:www\.)?|(?<![:/])\bwww\.)", t, flags=re.IGNORECASE | re.ASCII))
        has_token = False
        pos = t.find("{{")
        while pos != -1 and not has_token:
            end = pos + 2
            while end < len(t):
                c = t[end]
                if c == "{":
                    break
                if c == "}":
                    if end + 1 < len(t) and t[end + 1] == "}":
                        has_token = True
                    break
                end += 1
            pos = t.find("{{", pos + 1)
        spam = False
        for p in ("act now", "limited time", "risk-free", "guarantee", "free money", "click here"):
            if p in low:
                spam = True
                break
        ok = words <= 120 and links <= 2 and not has_token and not spam
        return {"task_id": tid, "status": "valid", "word_count": words, "link_count": links, "has_token": has_token, "spam": spam, "ok": ok}

    CHECK_FNS = {
        "cx-opp-multithread-count-qa": fn_check_opp_multithread_count,
        "cx-opp-zero-amt-contact-qa": fn_check_opp_zero_amt_contact,
        "cx-optout-cross-crm-sync": fn_check_optout_cross_crm_sync,
        "cx-orderform-opp-prod-tieout": fn_check_orderform_opp_prod_tieout,
        "cx-outbound-copy-spam-lint": fn_check_outbound_copy_spam_lint,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_overage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        m = [k for k in ("invoices", "opps") if k not in d]
        if m:
            return u.need(tid, m)
        inv, opps = d["invoices"], d["opps"]
        if not isinstance(inv, list) or not isinstance(opps, list):
            return u.inv(tid, "bad_type")
        if not inv or len(inv) > 100 or len(opps) > 100:
            return u.inv(tid, "bad_value")
        it = 0
        for x in inv:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_type")
            a = u.str_id(x.get("acct"), 32) if "acct" in x else None
            c = u.int_in(x.get("cents"), 0, 10**13) if "cents" in x else None
            if a is None or c is None:
                return u.inv(tid, "bad_value")
            it += c
        crm = 0
        for x in opps:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_type")
            a = u.str_id(x.get("acct"), 32) if "acct" in x else None
            c = u.int_in(x.get("cents"), 0, 10**13) if "cents" in x else None
            s = x.get("st")
            if a is None or c is None or not isinstance(s, str) or s not in ("open", "won", "lost"):
                return u.inv(tid, "bad_value")
            if s != "lost":
                crm += c
        df = it - crm
        return {"task_id": tid, "status": "valid", "invoice_total_cents": it, "crm_uplift_cents": crm, "unlogged_diff_cents": df, "flagged": df != 0}

    def fn_check_arr_rollup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        m = [k for k in ("total", "contracts") if k not in d]
        if m:
            return u.need(tid, m)
        t = u.int_in(d["total"], 0, 10**15)
        cs = d["contracts"]
        if t is None:
            return u.inv(tid, "bad_value")
        if not isinstance(cs, list):
            return u.inv(tid, "bad_type")
        if not cs or len(cs) > 100:
            return u.inv(tid, "bad_value")
        seen = set()
        agg = {}
        s = 0
        for x in cs:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_type")
            cid = u.str_id(x.get("cid"), 32) if "cid" in x else None
            pid = u.str_id(x.get("pid"), 32) if "pid" in x else None
            arr = u.int_in(x.get("arr"), 0, 10**15) if "arr" in x else None
            act = x.get("active")
            if cid is None or pid is None or arr is None or not isinstance(act, bool):
                return u.inv(tid, "bad_value")
            if cid in seen:
                return u.inv(tid, "bad_value")
            seen.add(cid)
            if act:
                agg[pid] = agg.get(pid, 0) + arr
                s += arr
        out = {k: agg[k] for k in sorted(agg)}
        return {"task_id": tid, "status": "valid", "parent_arrs": out, "active_total_cents": s, "company_total_cents": t, "parity": s == t}

    def fn_check_forest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "accounts" not in d:
            return u.need(tid, ["accounts"])
        accts = d["accounts"]
        if not isinstance(accts, list):
            return u.inv(tid, "bad_type")
        if not accts or len(accts) > 100:
            return u.inv(tid, "bad_value")
        ids = set()
        info = {}
        for x in accts:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_type")
            i = u.str_id(x.get("id"), 32) if "id" in x else None
            p = x.get("parent")
            if i is None or not isinstance(p, str) or (p != "" and u.str_id(p, 32) is None):
                return u.inv(tid, "bad_value")
            e = u.int_in(x.get("emp"), 0, 10**7) if "emp" in x else None
            a = u.int_in(x.get("arr"), 0, 10**15) if "arr" in x else None
            if e is None or a is None or i in ids:
                return u.inv(tid, "bad_value")
            ids.add(i)
            info[i] = (p, e, a)
        for i in info:
            p = info[i][0]
            if p != "" and p not in ids:
                return u.inv(tid, "bad_value")
        roots = {}
        for i in info:
            cur = i
            seen = set()
            while info[cur][0] != "":
                if cur in seen:
                    return u.inv(tid, "bad_value")
                seen.add(cur)
                cur = info[cur][0]
            roots[i] = cur
        agg = {}
        for i, (p, e, a) in info.items():
            r = roots[i]
            if r not in agg:
                agg[r] = [0, 0]
            agg[r][0] += e
            agg[r][1] += a
        out = [{"root": k, "emp": agg[k][0], "arr": agg[k][1]} for k in sorted(agg)]
        return {"task_id": tid, "status": "valid", "roots": out, "total_emp": sum(v[0] for v in agg.values()), "total_arr": sum(v[1] for v in agg.values())}

    def fn_check_cert(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        m = [k for k in ("partner_id", "arr", "as_of", "certs") if k not in d]
        if m:
            return u.need(tid, m)
        pid = u.str_id(d["partner_id"], 32)
        arr = u.int_in(d["arr"], 0, 10**15)
        as_of = u.parse_date(d["as_of"])
        cs = d["certs"]
        if pid is None or arr is None or as_of is None:
            return u.inv(tid, "bad_value")
        if not isinstance(cs, list):
            return u.inv(tid, "bad_type")
        if len(cs) > 100:
            return u.inv(tid, "bad_value")
        staff = set()
        for x in cs:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_type")
            sid = u.str_id(x.get("sid"), 32) if "sid" in x else None
            act = x.get("active")
            exp = u.parse_date(x.get("exp")) if "exp" in x else None
            if sid is None or not isinstance(act, bool) or exp is None:
                return u.inv(tid, "bad_value")
            if act and exp >= as_of:
                staff.add(sid)
        hc = len(staff)
        tier = "platinum" if arr >= 20000000 and hc >= 5 else ("gold" if arr >= 5000000 and hc >= 2 else "none")
        return {"task_id": tid, "status": "valid", "tier": tier, "headcount": hc, "arr_ok": arr >= 5000000}

    def fn_check_dealreg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        m = [k for k in ("domain", "submitted", "approved", "touches") if k not in d]
        if m:
            return u.need(tid, m)
        dom = u.str_id(d["domain"], 80)
        sub = u.parse_date(d["submitted"])
        app = u.parse_date(d["approved"])
        ts = d["touches"]
        if dom is None or sub is None or app is None:
            return u.inv(tid, "bad_value")
        if not isinstance(ts, list):
            return u.inv(tid, "bad_type")
        if len(ts) > 100 or app < sub:
            return u.inv(tid, "bad_value")
        dlow = dom.lower()
        dup = False
        for x in ts:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_type")
            td = u.str_id(x.get("dom"), 80) if "dom" in x else None
            last = u.parse_date(x.get("last")) if "last" in x else None
            act = x.get("active")
            if td is None or last is None or not isinstance(act, bool):
                return u.inv(tid, "bad_value")
            if act and td.lower() == dlow:
                delta = (sub - last).days
                if 0 <= delta <= 30:
                    dup = True
        breach = (app - sub).days > 2
        return {"task_id": tid, "status": "valid", "duplicate": dup, "sla_breached": breach, "conflict": dup or breach}

    CHECK_FNS = {
        "cx-overage-invoice-crm-sync": fn_check_overage,
        "cx-parent-acct-arr-rollup": fn_check_arr_rollup,
        "cx-parent-child-acct-rollup": fn_check_forest,
        "cx-partner-cert-tier-audit": fn_check_cert,
        "cx-partner-deal-reg-conflict": fn_check_dealreg,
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
        if "handler" in out and "input" in out:
            return ["FIX: renderer rejected envelope. Set handler to the exact top-level key in the user JSON and copy the user input object unchanged into input."]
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
