#!/usr/bin/env python3
"""Deterministic renderer for cx-acct-seat-penetration-calc."""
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
    def fn_render_seat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        req = ("account_id", "licensed_seats", "addressable_headcount", "seat_price_cents")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        aid = u.str_id(d.get("account_id"))
        if aid is None:
            return u.inv(tid, "bad_account_id")
        lic = u.int_in(d.get("licensed_seats"), 0, 100000000)
        if lic is None:
            return u.inv(tid, "bad_licensed_seats")
        head = u.int_in(d.get("addressable_headcount"), 1, 100000000)
        if head is None:
            return u.inv(tid, "bad_addressable_headcount")
        price = u.int_in(d.get("seat_price_cents"), 0, 1000000000)
        if price is None:
            return u.inv(tid, "bad_seat_price_cents")
        pct = u.div_he(lic * 10000, head)
        ws = head - lic
        if ws < 0:
            ws = 0
        return {"task_id": tid, "status": "valid", "account_id": aid, "penetration_bps": pct, "whitespace_seats": ws, "expansion_tam_cents": ws * price}

    def fn_render_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        req = ("account_id", "arr_cents", "suite_skus", "owned_skus")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        aid = u.str_id(d.get("account_id"))
        if aid is None:
            return u.inv(tid, "bad_account_id")
        arr = u.int_in(d.get("arr_cents"), 0, 1000000000000)
        if arr is None:
            return u.inv(tid, "bad_arr_cents")
        suite_raw = d.get("suite_skus")
        owned_raw = d.get("owned_skus")
        pipe_raw = d.get("pipeline_skus")
        if pipe_raw is None:
            pipe_raw = []
        if not isinstance(suite_raw, list) or not isinstance(owned_raw, list) or not isinstance(pipe_raw, list):
            return u.inv(tid, "bad_sku_list")
        suite = []
        for item in suite_raw:
            if not isinstance(item, str):
                return u.inv(tid, "bad_sku_list")
            v = u.str_id(item)
            if v is None:
                return u.inv(tid, "bad_sku_list")
            suite.append(v)
        owned = []
        for item in owned_raw:
            if not isinstance(item, str):
                return u.inv(tid, "bad_sku_list")
            v = u.str_id(item)
            if v is None:
                return u.inv(tid, "bad_sku_list")
            owned.append(v)
        pipe = []
        for item in pipe_raw:
            if not isinstance(item, str):
                return u.inv(tid, "bad_sku_list")
            v = u.str_id(item)
            if v is None:
                return u.inv(tid, "bad_sku_list")
            pipe.append(v)
        if len(suite) == 0 or len(set(suite)) != len(suite):
            return u.inv(tid, "bad_suite_skus")
        suite_set = set(suite)
        owned_set = set(owned)
        pipe_set = set(pipe)
        if not owned_set.issubset(suite_set) or not pipe_set.issubset(suite_set):
            return u.inv(tid, "unknown_sku")
        if owned_set & pipe_set:
            return u.inv(tid, "overlap_sku")
        matrix = []
        unowned = 0
        for sku in suite:
            if sku in owned_set:
                state = "Owned"
            elif sku in pipe_set:
                state = "In-Pipeline"
            else:
                state = "Unowned"
                unowned += 1
            matrix.append({"sku": sku, "state": state})
        return {"task_id": tid, "status": "valid", "account_id": aid, "matrix": matrix, "owned_count": len(owned_set), "pipeline_count": len(pipe_set), "unowned_count": unowned, "whitespace_arr_cents": arr * unowned, "rank": 1}

    def fn_render_ae(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        req = ("annual_target_cents", "quota_per_rep_cents", "ramp_months", "attrition_bps", "starting_aes")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        target = u.int_in(d.get("annual_target_cents"), 0, 1000000000000)
        if target is None:
            return u.inv(tid, "bad_annual_target_cents")
        quota = u.int_in(d.get("quota_per_rep_cents"), 1, 1000000000000)
        if quota is None:
            return u.inv(tid, "bad_quota_per_rep_cents")
        ramp = u.int_in(d.get("ramp_months"), 0, 24)
        if ramp is None:
            return u.inv(tid, "bad_ramp_months")
        att = u.int_in(d.get("attrition_bps"), 0, 10000)
        if att is None:
            return u.inv(tid, "bad_attrition_bps")
        start = u.int_in(d.get("starting_aes"), 0, 1000000)
        if start is None:
            return u.inv(tid, "bad_starting_aes")
        den = quota * (10000 - att)
        if den <= 0:
            if target == 0:
                required_fte = 0
            else:
                return u.inv(tid, "zero_effective_quota")
        else:
            num = target * 10000
            required_fte = (num + den - 1) // den if num > 0 else 0
        existing_cap = u.div_he(start * quota * (10000 - att), 10000)
        gap = target - existing_cap
        if gap < 0:
            gap = 0
        if ramp == 0:
            ramp_bps = 120000
        else:
            ramp_bps = 0
            for m in range(1, 13):
                prod = m if m < ramp else ramp
                ramp_bps += u.div_he(prod * 10000, ramp)
        per_hire = u.div_he(quota * ramp_bps * (10000 - att), 120000 * 10000)
        if per_hire <= 0:
            if gap > 0:
                return u.inv(tid, "zero_hire_capacity")
            req_hires = 0
        else:
            req_hires = (gap + per_hire - 1) // per_hire if gap > 0 else 0
        quarterly = (req_hires + 3) // 4
        return {"task_id": tid, "status": "valid", "required_fte": required_fte, "existing_capacity_cents": existing_cap, "gap_cents": gap, "ramp_effective_bps": ramp_bps, "per_hire_capacity_cents": per_hire, "required_hires": req_hires, "quarterly_hires": quarterly}

    def fn_render_baddebt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        header = ("invoice_id", "rep_id", "invoice_cents", "commission_cents", "days_overdue", "written_off", "commission_paid")
        raw_csv = d.get("lines_csv")
        raw_json = d.get("lines")
        rows = []
        if raw_csv is not None:
            if not isinstance(raw_csv, str):
                return u.inv(tid, "bad_lines_csv")
            parsed = u.parse_csv(raw_csv, header, max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_lines_csv")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 7:
                    return u.inv(tid, "bad_row_width")
                inv_id = u.str_id(r[0])
                rep = u.str_id(r[1])
                invc = u.csv_int(r[2], 0, 1000000000000)
                comm = u.csv_int(r[3], 0, 1000000000000)
                days = u.csv_int(r[4], 0, 100000)
                wo = u.csv_bool(r[5])
                paid = u.csv_bool(r[6])
                if inv_id is None or rep is None or invc is None or comm is None or days is None or wo is None or paid is None:
                    return u.inv(tid, "bad_row")
                rows.append((inv_id, rep, invc, comm, days, wo, paid))
        elif raw_json is not None:
            if not isinstance(raw_json, list):
                return u.inv(tid, "bad_lines")
            for item in raw_json:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                inv_id = u.str_id(item.get("invoice_id"))
                rep = u.str_id(item.get("rep_id"))
                invc = u.int_in(item.get("invoice_cents"), 0, 1000000000000)
                comm = u.int_in(item.get("commission_cents"), 0, 1000000000000)
                days = u.int_in(item.get("days_overdue"), 0, 100000)
                wo_raw = item.get("written_off")
                paid_raw = item.get("commission_paid")
                if isinstance(wo_raw, bool):
                    wo = wo_raw
                elif isinstance(wo_raw, str):
                    wo = u.csv_bool(wo_raw)
                else:
                    wo = None
                if isinstance(paid_raw, bool):
                    paid = paid_raw
                elif isinstance(paid_raw, str):
                    paid = u.csv_bool(paid_raw)
                else:
                    paid = None
                if inv_id is None or rep is None or invc is None or comm is None or days is None or wo is None or paid is None:
                    return u.inv(tid, "bad_row")
                rows.append((inv_id, rep, invc, comm, days, wo, paid))
        else:
            return u.need(tid, ["lines"])
        ded = {}
        writeoff_cents = 0
        matched = 0
        total_ded = 0
        for inv_id, rep, invc, comm, days, wo, paid in rows:
            if days > 120 and wo:
                writeoff_cents += invc
                if paid:
                    ded[rep] = ded.get(rep, 0) + comm
                    matched += 1
                    total_ded += comm
        out = []
        for rep in sorted(ded.keys()):
            out.append({"rep_id": rep, "deduction_cents": ded[rep]})
        return {"task_id": tid, "status": "valid", "rep_deductions": out, "matched_invoices": matched, "writeoff_invoice_cents": writeoff_cents, "total_deduction_cents": total_ded}

    def fn_render_bookings(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        header = ("deal_id", "quarter", "bookings_cents", "term_months", "billed_cents", "cash_cents")
        raw_csv = d.get("lines_csv")
        raw_json = d.get("lines")
        rows = []
        if raw_csv is not None:
            if not isinstance(raw_csv, str):
                return u.inv(tid, "bad_lines_csv")
            parsed = u.parse_csv(raw_csv, header, max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_lines_csv")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 6:
                    return u.inv(tid, "bad_row_width")
                did = u.str_id(r[0])
                q = u.str_id(r[1])
                book = u.csv_int(r[2], 0, 1000000000000)
                term = u.csv_int(r[3], 1, 120)
                billed = u.csv_int(r[4], 0, 1000000000000)
                cash = u.csv_int(r[5], 0, 1000000000000)
                if did is None or q is None or book is None or term is None or billed is None or cash is None:
                    return u.inv(tid, "bad_row")
                rows.append((did, q, book, term, billed, cash))
        elif raw_json is not None:
            if not isinstance(raw_json, list):
                return u.inv(tid, "bad_lines")
            for item in raw_json:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                did = u.str_id(item.get("deal_id"))
                q = u.str_id(item.get("quarter"))
                book = u.int_in(item.get("bookings_cents"), 0, 1000000000000)
                term = u.int_in(item.get("term_months"), 1, 120)
                billed = u.int_in(item.get("billed_cents"), 0, 1000000000000)
                cash = u.int_in(item.get("cash_cents"), 0, 1000000000000)
                if did is None or q is None or book is None or term is None or billed is None or cash is None:
                    return u.inv(tid, "bad_row")
                rows.append((did, q, book, term, billed, cash))
        else:
            return u.need(tid, ["lines"])
        agg = {}
        for did, q, book, term, billed, cash in rows:
            adj = u.div_he(book * 3, term)
            cur = agg.get(q)
            if cur is None:
                cur = [0, 0, 0, 0]
                agg[q] = cur
            cur[0] += book
            cur[1] += adj
            cur[2] += billed
            cur[3] += cash
        qrows = []
        tb = ta = tbil = tc = 0
        all_tied = True
        for q in sorted(agg.keys()):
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

    RENDER_FNS = {
        "cx-acct-seat-penetration-calc": fn_render_seat,
        "cx-acct-whitespace-matrix-qa": fn_render_matrix,
        "cx-ae-capacity-headcount-math": fn_render_ae,
        "cx-bad-debt-comm-adjust-calc": fn_render_baddebt,
        "cx-bookings-billings-cash-tie": fn_render_bookings,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_fx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        missing = [k for k in ("deals", "rates") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        deals = d["deals"]
        rates = d["rates"]
        if not isinstance(deals, list) or not isinstance(rates, list):
            return u.inv(tid, "BAD_INPUT")
        if len(deals) == 0 or len(rates) == 0 or len(deals) > 50 or len(rates) > 200:
            return u.inv(tid, "BAD_INPUT")
        rmap = {}
        for r in rates:
            if not isinstance(r, dict):
                return u.inv(tid, "BAD_INPUT")
            if "d" not in r or "c" not in r or "r" not in r:
                return u.inv(tid, "BAD_INPUT")
            rdt = u.parse_date(r["d"])
            cur = u.str_id(r["c"], 8)
            val = u.int_in(r["r"], 0, 1000000000)
            if rdt is None or cur is None or val is None:
                return u.inv(tid, "BAD_INPUT")
            key = (rdt, cur)
            if key in rmap:
                return u.inv(tid, "BAD_INPUT")
            rmap[key] = val
        total = 0
        count = 0
        for x in deals:
            if not isinstance(x, dict):
                return u.inv(tid, "BAD_INPUT")
            if "d" not in x or "c" not in x or "a" not in x:
                return u.inv(tid, "BAD_INPUT")
            dt = u.parse_date(x["d"])
            cur = u.str_id(x["c"], 8)
            amt = u.int_in(x["a"], 0, 1000000000000)
            if dt is None or cur is None or amt is None:
                return u.inv(tid, "BAD_INPUT")
            rate = rmap.get((dt, cur))
            if rate is None:
                return u.inv(tid, "BAD_INPUT")
            total += u.div_he(amt * rate, 10000)
            count += 1
        return {"task_id": tid, "status": "valid", "total_usd_cents": total, "deals_converted": count}

    def fn_render_erp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        missing = [k for k in ("crm", "erp") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        crm = d["crm"]
        erp = d["erp"]
        if not isinstance(crm, list) or not isinstance(erp, list):
            return u.inv(tid, "BAD_INPUT")
        if len(crm) == 0 or len(erp) == 0 or len(crm) > 50 or len(erp) > 50:
            return u.inv(tid, "BAD_INPUT")
        emap = {}
        for e in erp:
            if not isinstance(e, dict):
                return u.inv(tid, "BAD_INPUT")
            if "i" not in e or "c" not in e or "l" not in e:
                return u.inv(tid, "BAD_INPUT")
            eid = u.str_id(e["i"], 40)
            cur = u.str_id(e["c"], 8)
            leg = u.str_id(e["l"], 20)
            if eid is None or cur is None or leg is None:
                return u.inv(tid, "BAD_INPUT")
            if eid in emap:
                return u.inv(tid, "BAD_INPUT")
            emap[eid] = (cur, leg)
        seen = set()
        used = set()
        matched = 0
        mismatched = 0
        for c in crm:
            if not isinstance(c, dict):
                return u.inv(tid, "BAD_INPUT")
            if "i" not in c or "e" not in c or "c" not in c or "l" not in c:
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
        parity = (mismatched == 0 and len(used) == len(emap))
        return {"task_id": tid, "status": "valid", "parity": parity, "matched": matched, "mismatched": mismatched}

    def fn_render_sync(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "mappings" not in d or d["mappings"] is None:
            return u.need(tid, ["mappings"])
        mappings = d["mappings"]
        if not isinstance(mappings, list) or len(mappings) == 0 or len(mappings) > 50:
            return u.inv(tid, "BAD_INPUT")
        type_mm = 0
        pick_mm = 0
        trunc = 0
        both = set()
        for m in mappings:
            if not isinstance(m, dict):
                return u.inv(tid, "BAD_INPUT")
            if not all(k in m for k in ("s", "t", "st", "tt", "w", "p")):
                return u.inv(tid, "BAD_INPUT")
            s = u.str_id(m["s"], 40)
            t = u.str_id(m["t"], 40)
            st = u.str_id(m["st"], 20)
            tt = u.str_id(m["tt"], 20)
            w = u.str_id(m["w"], 10)
            p = m["p"]
            if s is None or t is None or st is None or tt is None or w is None:
                return u.inv(tid, "BAD_INPUT")
            if w not in ("in", "out", "both"):
                return u.inv(tid, "BAD_INPUT")
            if type(p) is not bool:
                return u.inv(tid, "BAD_INPUT")
            if st != tt:
                type_mm += 1
            if st == "picklist" and tt == "picklist" and not p:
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

    def fn_render_gdpr(tid, d, u):
        import hashlib
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        missing = []
        if "tombstones" not in d or d["tombstones"] is None:
            missing.append("tombstones")
        has_json = "contacts" in d and d["contacts"] is not None
        has_csv = "contacts_csv" in d and d["contacts_csv"] is not None
        if not has_json and not has_csv:
            missing.append("contacts")
        if missing:
            return u.need(tid, missing)
        if has_json and has_csv:
            return u.inv(tid, "BAD_INPUT")
        tbs = d["tombstones"]
        if not isinstance(tbs, list) or len(tbs) > 1000:
            return u.inv(tid, "BAD_INPUT")
        tset = set()
        for h in tbs:
            if not isinstance(h, str) or len(h) != 64:
                return u.inv(tid, "BAD_INPUT")
            for ch in h:
                if ch not in "0123456789abcdef":
                    return u.inv(tid, "BAD_INPUT")
            tset.add(h)
        contacts = []
        if has_json:
            raw = d["contacts"]
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "BAD_INPUT")
            for x in raw:
                if not isinstance(x, dict):
                    return u.inv(tid, "BAD_INPUT")
                if "email" not in x or "age" not in x or "consent" not in x:
                    return u.inv(tid, "BAD_INPUT")
                es = u.str_id(x["email"], 120)
                age = u.int_in(x["age"], 0, 150)
                consent = x["consent"]
                if es is None or age is None or type(consent) is not bool:
                    return u.inv(tid, "BAD_INPUT")
                norm = es.strip().lower()
                if not norm or "@" not in norm:
                    return u.inv(tid, "BAD_INPUT")
                contacts.append(norm)
        else:
            raw = d["contacts_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_INPUT")
            rows = u.parse_csv(raw, ("email", "age", "consent"))
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "BAD_INPUT")
            if len(rows) > 50:
                return u.inv(tid, "BAD_INPUT")
            for idx, row in enumerate(rows):
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "BAD_INPUT")
                if idx == 0 and row[0] == "email" and row[1] == "age" and row[2] == "consent":
                    continue
                if not isinstance(row[0], str) or not isinstance(row[1], str) or not isinstance(row[2], str):
                    return u.inv(tid, "BAD_INPUT")
                es = u.str_id(row[0], 120)
                age = u.csv_int(row[1], 0, 150)
                consent = u.csv_bool(row[2])
                if es is None or age is None or consent is None:
                    return u.inv(tid, "BAD_INPUT")
                norm = es.strip().lower()
                if not norm or "@" not in norm:
                    return u.inv(tid, "BAD_INPUT")
                contacts.append(norm)
            if len(contacts) == 0:
                return u.inv(tid, "BAD_INPUT")
        blocked = 0
        allowed = 0
        for em in contacts:
            digest = hashlib.sha256(em.encode("utf-8")).hexdigest()
            if digest in tset:
                blocked += 1
            else:
                allowed += 1
        return {"task_id": tid, "status": "valid", "blocked": blocked > 0, "blocked_count": blocked, "allowed_count": allowed}

    def fn_render_pick(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        if "items" not in d or d["items"] is None:
            return u.need(tid, ["items"])
        items = d["items"]
        if not isinstance(items, list) or len(items) == 0 or len(items) > 50:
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
            if not isinstance(it, dict):
                return u.inv(tid, "BAD_INPUT")
            if "f" not in it or "v" not in it:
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
        for f, v in sorted(remap.keys()):
            table.append({"f": f, "v": v, "to": remap[(f, v)]})
        return {"task_id": tid, "status": "valid", "total": len(items), "rogue_count": len(table), "remap": table}

    RENDER_FNS = {
        "cx-crm-dated-fx-table-tie": fn_render_fx,
        "cx-crm-erp-account-id-parity": fn_render_erp,
        "cx-crm-field-sync-type-qa": fn_render_sync,
        "cx-crm-gdpr-tombstone-check": fn_render_gdpr,
        "cx-crm-picklist-drift-audit": fn_render_pick,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_opp_multithread_count(tid, d, u):
        req = ("stage", "internal_domain", "attendees")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        stage = d.get("stage")
        dom = d.get("internal_domain")
        att = d.get("attendees")
        if not isinstance(stage, str) or not isinstance(dom, str) or not isinstance(att, list) or len(att) > 200:
            return u.inv(tid, "bad_input")
        if stage not in ("1", "2", "3", "4", "5"):
            return u.inv(tid, "bad_input")
        dom = dom.strip().lower()
        if not dom or "@" in dom:
            return u.inv(tid, "bad_input")
        seen = set()
        for x in att:
            if not isinstance(x, str):
                return u.inv(tid, "bad_input")
            e = x.strip().lower()
            if e.count("@") != 1:
                continue
            local, host = e.split("@")
            if local and host and host != dom:
                seen.add(e)
        unique = len(seen)
        qual = stage in ("3", "4", "5")
        return {"task_id": tid, "status": "valid", "qualified": qual, "unique_external_attendees": unique, "flagged": bool(qual and unique < 2)}

    def fn_render_opp_zero_amt_contact(tid, d, u):
        req = ("amount", "contact_roles", "lead_source", "close_date", "as_of")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        amount = u.int_in(d.get("amount"), 0, 1000000000)
        roles = u.int_in(d.get("contact_roles"), 0, 1000000)
        src = d.get("lead_source")
        cdate = u.parse_date(d.get("close_date"))
        asof = u.parse_date(d.get("as_of"))
        if amount is None or roles is None or not isinstance(src, str) or cdate is None or asof is None:
            return u.inv(tid, "bad_input")
        issues = []
        if amount <= 1:
            issues.append("placeholder_amount")
        if roles == 0:
            issues.append("no_contact_roles")
        if src.strip() == "":
            issues.append("missing_lead_source")
        if cdate < asof:
            issues.append("past_close")
        return {"task_id": tid, "status": "valid", "ok": len(issues) == 0, "issues": issues}

    def fn_render_optout_cross_crm_sync(tid, d, u):
        req = ("salesforce_optouts", "hubspot_optouts", "outreach_optouts", "active_profiles")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        sets = []
        for k in req:
            arr = d.get(k)
            if not isinstance(arr, list) or len(arr) > 300:
                return u.inv(tid, "bad_input")
            norm = set()
            for x in arr:
                if not isinstance(x, str):
                    return u.inv(tid, "bad_input")
                e = x.strip().lower()
                if e.count("@") != 1:
                    return u.inv(tid, "bad_input")
                local, host = e.split("@")
                if not local or not host:
                    return u.inv(tid, "bad_input")
                norm.add(e)
            sets.append(norm)
        union = sets[0] | sets[1] | sets[2]
        missing = sorted(sets[3] & union)
        return {"task_id": tid, "status": "valid", "union_count": len(union), "missing": missing, "ok": len(missing) == 0}

    def fn_render_orderform_opp_prod_tieout(tid, d, u):
        req = ("signed", "crm")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        out = []
        for k in ("signed", "crm"):
            arr = d.get(k)
            if not isinstance(arr, list) or len(arr) > 100:
                return u.inv(tid, "bad_input")
            rows = []
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                for kk in ("sku", "qty", "start", "end", "cents"):
                    if kk not in it:
                        return u.inv(tid, "bad_input")
                sku = it.get("sku")
                qty = u.int_in(it.get("qty"), 1, 1000000)
                cents = u.int_in(it.get("cents"), 0, 1000000000000)
                sd = u.parse_date(it.get("start"))
                ed = u.parse_date(it.get("end"))
                if not isinstance(sku, str) or not (1 <= len(sku) <= 80) or qty is None or cents is None or sd is None or ed is None:
                    return u.inv(tid, "bad_input")
                if ed < sd:
                    return u.inv(tid, "bad_input")
                rows.append((sku, qty, sd, ed, cents))
            out.append(sorted(rows))
        from collections import Counter
        a, b = out
        ca, cb = Counter(a), Counter(b)
        var = sum((ca - cb).values()) + sum((cb - ca).values())
        return {"task_id": tid, "status": "valid", "ok": a == b, "signed_count": len(a), "crm_count": len(b), "variance": var}

    def fn_render_outbound_copy_spam_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "template" not in d:
            return u.need(tid, ["template"])
        t = d.get("template")
        if not isinstance(t, str) or len(t) > 20000:
            return u.inv(tid, "bad_input")
        import re
        words = len(t.split())
        links = len(re.findall(r"(?:https?://(?:www\.)?|(?<![:/])\bwww\.)", t, flags=re.IGNORECASE | re.ASCII))
        has_token = re.search(r"\{\{[^{}]*\}\}", t) is not None
        low = t.lower()
        spam = any(p in low for p in ("act now", "limited time", "risk-free", "guarantee", "free money", "click here"))
        ok = words <= 120 and links <= 2 and not has_token and not spam
        return {"task_id": tid, "status": "valid", "word_count": words, "link_count": links, "has_token": has_token, "spam": spam, "ok": ok}

    RENDER_FNS = {
        "cx-opp-multithread-count-qa": fn_render_opp_multithread_count,
        "cx-opp-zero-amt-contact-qa": fn_render_opp_zero_amt_contact,
        "cx-optout-cross-crm-sync": fn_render_optout_cross_crm_sync,
        "cx-orderform-opp-prod-tieout": fn_render_orderform_opp_prod_tieout,
        "cx-outbound-copy-spam-lint": fn_render_outbound_copy_spam_lint,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_overage(tid, d, u):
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

    def fn_render_arr_rollup(tid, d, u):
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

    def fn_render_forest(tid, d, u):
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

    def fn_render_cert(tid, d, u):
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

    def fn_render_dealreg(tid, d, u):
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

    RENDER_FNS = {
        "cx-overage-invoice-crm-sync": fn_render_overage,
        "cx-parent-acct-arr-rollup": fn_render_arr_rollup,
        "cx-parent-child-acct-rollup": fn_render_forest,
        "cx-partner-cert-tier-audit": fn_render_cert,
        "cx-partner-deal-reg-conflict": fn_render_dealreg,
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
