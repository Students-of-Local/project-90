#!/usr/bin/env python3
"""Clean-room independent verifier for leg-fdic-call-report-tieout."""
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

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50, min_rows: int = 1) -> list[list[str]] | None:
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
    if len(rows) < 1 + min_rows or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path

KEY_TO_TASK = {
  "leg-fdic-call-report-tieout": "leg-fdic-call-report-tieout",
  "leg-fec-pac-limit-itemize-qa": "leg-fec-pac-limit-itemize-qa",
  "leg-fedramp-poam-aging-audit": "leg-fedramp-poam-aging-audit",
  "leg-fedramp-ssp-crm-parity": "leg-fedramp-ssp-crm-parity",
  "leg-fedreg-comment-window-ics": "leg-fedreg-comment-window-ics",
  "leg-hsr-size-of-tx-threshold": "leg-hsr-size-of-tx-threshold",
  "leg-hud-fair-housing-affh-csv": "leg-hud-fair-housing-affh-csv",
  "leg-interlocal-jpa-cost-split": "leg-interlocal-jpa-cost-split",
  "leg-itc-sec337-target-schedule": "leg-itc-sec337-target-schedule",
  "leg-legislative-effective-cal": "leg-legislative-effective-cal",
  "leg-lei-gleif-level2-audit": "leg-lei-gleif-level2-audit",
  "leg-lobbyist-gift-threshold": "leg-lobbyist-gift-threshold",
  "leg-madrid-mm2-central-attack": "leg-madrid-mm2-central-attack",
  "leg-medicaid-cms-prior-auth": "leg-medicaid-cms-prior-auth",
  "leg-muni-bond-arbitrage-rebate": "leg-muni-bond-arbitrage-rebate",
  "leg-muni-code-violation-fines": "leg-muni-code-violation-fines",
  "leg-muni-court-speedy-trial": "leg-muni-court-speedy-trial",
  "leg-muni-lien-payoff-cert": "leg-muni-lien-payoff-cert",
  "leg-muni-procurement-protest": "leg-muni-procurement-protest",
  "leg-muni-tif-coverage-ratio": "leg-muni-tif-coverage-ratio"
}
REQ_FIELDS = {
  "leg-fdic-call-report-tieout": [
    "report"
  ],
  "leg-fec-pac-limit-itemize-qa": [
    "cycle_cap_usd",
    "receipts"
  ],
  "leg-fedramp-poam-aging-audit": [
    "as_of",
    "items"
  ],
  "leg-fedramp-ssp-crm-parity": [
    "ssp",
    "crm"
  ],
  "leg-fedreg-comment-window-ics": [
    "fr_citation",
    "rin",
    "docket",
    "pub_date",
    "effective_date",
    "close_date",
    "rule_days"
  ],
  "leg-hsr-size-of-tx-threshold": [
    "amount_cents",
    "buyer_cents",
    "seller_cents",
    "filing_date"
  ],
  "leg-hud-fair-housing-affh-csv": [
    "voucher_csv"
  ],
  "leg-interlocal-jpa-cost-split": [
    "total_cents",
    "members"
  ],
  "leg-itc-sec337-target-schedule": [
    "filing_date",
    "target_date",
    "bond_base_cents",
    "bond_bp"
  ],
  "leg-legislative-effective-cal": [
    "bill_csv"
  ],
  "leg-lei-gleif-level2-audit": [
    "as_of",
    "entities"
  ],
  "leg-lobbyist-gift-threshold": [
    "year",
    "regime"
  ],
  "leg-madrid-mm2-central-attack": [
    "as_of"
  ],
  "leg-medicaid-cms-prior-auth": [
    "plan"
  ],
  "leg-muni-bond-arbitrage-rebate": [
    "bond_id",
    "issue_date",
    "bond_bps"
  ],
  "leg-muni-code-violation-fines": [
    "as_of_date",
    "violations_csv"
  ],
  "leg-muni-court-speedy-trial": [
    "as_of_date",
    "docket_csv"
  ],
  "leg-muni-lien-payoff-cert": [
    "closing_date",
    "balances_csv"
  ],
  "leg-muni-procurement-protest": [
    "notice_id",
    "posted_date",
    "protest_days",
    "stay_automatic"
  ],
  "leg-muni-tif-coverage-ratio": [
    "annual_debt_service_cents",
    "covenant_floor_bps",
    "districts_csv"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-fdic-call-report-tieout": [
    "call_report_csv",
    "report"
  ],
  "leg-fec-pac-limit-itemize-qa": [
    "cycle_cap_usd",
    "receipts",
    "receipts_csv"
  ],
  "leg-fedramp-poam-aging-audit": [
    "as_of",
    "items",
    "items_csv"
  ],
  "leg-fedramp-ssp-crm-parity": [
    "crm",
    "ssp"
  ],
  "leg-fedreg-comment-window-ics": [
    "close_date",
    "docket",
    "effective_date",
    "fr_citation",
    "pub_date",
    "rin",
    "rule_days"
  ],
  "leg-hsr-size-of-tx-threshold": [
    "amount_cents",
    "buyer_cents",
    "cash_tender",
    "filing_date",
    "seller_cents"
  ],
  "leg-hud-fair-housing-affh-csv": [
    "rows",
    "voucher_csv"
  ],
  "leg-interlocal-jpa-cost-split": [
    "members",
    "total_cents"
  ],
  "leg-itc-sec337-target-schedule": [
    "bond_base_cents",
    "bond_bp",
    "filing_date",
    "target_date"
  ],
  "leg-legislative-effective-cal": [
    "bill_csv",
    "rows"
  ],
  "leg-lei-gleif-level2-audit": [
    "as_of",
    "entities"
  ],
  "leg-lobbyist-gift-threshold": [
    "gifts",
    "gifts_csv",
    "regime",
    "year"
  ],
  "leg-madrid-mm2-central-attack": [
    "as_of",
    "ir_csv",
    "irs"
  ],
  "leg-medicaid-cms-prior-auth": [
    "plan",
    "requests",
    "requests_csv"
  ],
  "leg-muni-bond-arbitrage-rebate": [
    "bond_bps",
    "bond_id",
    "issue_date",
    "periods",
    "periods_csv"
  ],
  "leg-muni-code-violation-fines": [
    "as_of_date",
    "violations",
    "violations_csv"
  ],
  "leg-muni-court-speedy-trial": [
    "as_of_date",
    "docket",
    "docket_csv"
  ],
  "leg-muni-lien-payoff-cert": [
    "balances",
    "balances_csv",
    "closing_date"
  ],
  "leg-muni-procurement-protest": [
    "notice_id",
    "posted_date",
    "protest_days",
    "stay_automatic"
  ],
  "leg-muni-tif-coverage-ratio": [
    "annual_debt_service_cents",
    "covenant_floor_bps",
    "districts",
    "districts_csv"
  ]
}.items()}
CSV_MODES = {
  "leg-fdic-call-report-tieout": [
    "report",
    "call_report_csv"
  ],
  "leg-fec-pac-limit-itemize-qa": [
    "receipts",
    "receipts_csv"
  ],
  "leg-fedramp-poam-aging-audit": [
    "items",
    "items_csv"
  ],
  "leg-hud-fair-housing-affh-csv": [
    "rows",
    "voucher_csv"
  ],
  "leg-legislative-effective-cal": [
    "rows",
    "bill_csv"
  ],
  "leg-lobbyist-gift-threshold": [
    "gifts",
    "gifts_csv"
  ],
  "leg-madrid-mm2-central-attack": [
    "irs",
    "ir_csv"
  ],
  "leg-medicaid-cms-prior-auth": [
    "requests",
    "requests_csv"
  ],
  "leg-muni-bond-arbitrage-rebate": [
    "periods",
    "periods_csv"
  ],
  "leg-muni-code-violation-fines": [
    "violations",
    "violations_csv"
  ],
  "leg-muni-court-speedy-trial": [
    "docket",
    "docket_csv"
  ],
  "leg-muni-lien-payoff-cert": [
    "balances",
    "balances_csv"
  ],
  "leg-muni-tif-coverage-ratio": [
    "districts",
    "districts_csv"
  ]
}
CSV_MISSING = {
  "leg-fdic-call-report-tieout": [
    "report"
  ],
  "leg-fec-pac-limit-itemize-qa": [
    "receipts"
  ],
  "leg-fedramp-poam-aging-audit": [
    "items"
  ],
  "leg-hud-fair-housing-affh-csv": [
    "rows",
    "voucher_csv"
  ],
  "leg-legislative-effective-cal": [
    "bill_csv",
    "rows"
  ],
  "leg-lobbyist-gift-threshold": [
    "gifts",
    "gifts_csv"
  ],
  "leg-madrid-mm2-central-attack": [
    "ir_csv",
    "irs"
  ],
  "leg-medicaid-cms-prior-auth": [
    "requests",
    "requests_csv"
  ],
  "leg-muni-bond-arbitrage-rebate": [
    "periods",
    "periods_csv"
  ],
  "leg-muni-code-violation-fines": [
    "violations",
    "violations_csv"
  ],
  "leg-muni-court-speedy-trial": [
    "docket",
    "docket_csv"
  ],
  "leg-muni-lien-payoff-cert": [
    "balances",
    "balances_csv"
  ],
  "leg-muni-tif-coverage-ratio": [
    "districts",
    "districts_csv"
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
        has_j = jf in payload and payload[jf] is not None
        has_c = cf in payload and payload[cf] is not None
        if not has_j and not has_c:
            miss.extend(CSV_MISSING[tid])
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def check_fdic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        csv_present = "call_report_csv" in d and d.get("call_report_csv") is not None
        json_present = "report" in d and d.get("report") is not None
        if not csv_present and not json_present:
            return u.need(tid, ["report"])
        cols = ("assets_k", "liab_k", "equity_k", "loans_total_k", "loans_subtotal_k", "deposits_total_k", "deposits_subtotal_k", "audited")
        if json_present:
            rr = d.get("report")
            if not isinstance(rr, list) or len(rr) != 1 or not isinstance(rr[0], dict):
                return u.inv(tid, "bad_report")
            obj = rr[0]
            numbers = []
            for name in cols[:7]:
                x = obj.get(name)
                if isinstance(x, bool) or not isinstance(x, int):
                    return u.inv(tid, "bad_" + name)
                y = u.int_in(x, 0, 10 ** 12)
                if y is None:
                    return u.inv(tid, "bad_" + name)
                numbers.append(y)
            z = obj.get("audited")
            if not isinstance(z, bool):
                return u.inv(tid, "bad_audited")
            audit_flag = z
        else:
            text = d.get("call_report_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(text, cols, max_rows=50)
            if table is None or len(table) != 1 or not isinstance(table[0], list) or len(table[0]) != 8:
                return u.inv(tid, "bad_csv")
            line = table[0]
            numbers = []
            for idx in range(7):
                y = u.csv_int(line[idx], 0, 10 ** 12)
                if y is None:
                    return u.inv(tid, "bad_number")
                numbers.append(y)
            audit_flag = u.csv_bool(line[7])
            if audit_flag is None:
                return u.inv(tid, "bad_audited")
        assets, liab, eq, loan_tot, loan_sub, dep_tot, dep_sub = numbers
        a_diff = assets - liab - eq
        l_diff = loan_tot - loan_sub
        d_diff = dep_tot - dep_sub
        return {"task_id": tid, "status": "valid", "assets_tied": a_diff == 0, "loans_tied": l_diff == 0, "deposits_tied": d_diff == 0, "all_tied": a_diff == 0 and l_diff == 0 and d_diff == 0, "diff_k": a_diff, "loan_diff_k": l_diff, "deposit_diff_k": d_diff, "audited": audit_flag}

    def check_fec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "cycle_cap_usd" not in d or d.get("cycle_cap_usd") is None:
            missing.append("cycle_cap_usd")
        uses_json = "receipts" in d and d.get("receipts") is not None
        uses_csv = "receipts_csv" in d and d.get("receipts_csv") is not None
        if not uses_json and not uses_csv:
            missing.append("receipts")
        if missing:
            return u.need(tid, sorted(missing))
        cap = u.int_in(d.get("cycle_cap_usd"), 1, 10 ** 12)
        if cap is None:
            return u.inv(tid, "bad_cycle_cap_usd")
        header = ("donor", "amount_usd", "employer", "occupation", "itemized")
        records = []
        if uses_json:
            arr = d.get("receipts")
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "bad_receipts")
            for entry in arr:
                if not isinstance(entry, dict):
                    return u.inv(tid, "bad_row")
                nm = entry.get("donor")
                if not isinstance(nm, str):
                    return u.inv(tid, "bad_donor")
                nm = u.str_id(nm, 80)
                if nm is None:
                    return u.inv(tid, "bad_donor")
                amount = entry.get("amount_usd")
                if isinstance(amount, bool):
                    amount = None
                elif isinstance(amount, int):
                    amount = u.int_in(amount, 0, 10 ** 12)
                elif isinstance(amount, str):
                    amount = u.csv_int(amount, 0, 10 ** 12)
                else:
                    amount = None
                if amount is None:
                    return u.inv(tid, "bad_amount_usd")
                er = entry.get("employer")
                oc = entry.get("occupation")
                if not isinstance(er, str) or not isinstance(oc, str):
                    return u.inv(tid, "bad_employer_occupation")
                flag = entry.get("itemized")
                if isinstance(flag, bool):
                    it = flag
                elif isinstance(flag, str):
                    it = u.csv_bool(flag)
                else:
                    it = None
                if it is None:
                    return u.inv(tid, "bad_itemized")
                records.append((nm, amount, er.strip(), oc.strip(), it))
        else:
            raw = d.get("receipts_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            grid = u.parse_csv(raw, header, max_rows=50, min_rows=0)
            if grid is None:
                return u.inv(tid, "bad_csv")
            for row in grid:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_csv")
                nm = u.str_id(row[0], 80)
                if nm is None:
                    return u.inv(tid, "bad_donor")
                amount = u.csv_int(row[1], 0, 10 ** 12)
                if amount is None:
                    return u.inv(tid, "bad_amount_usd")
                if not isinstance(row[2], str) or not isinstance(row[3], str):
                    return u.inv(tid, "bad_employer_occupation")
                it = u.csv_bool(row[4])
                if it is None:
                    return u.inv(tid, "bad_itemized")
                records.append((nm, amount, row[2].strip(), row[3].strip(), it))
        totals = {}
        missing_info = {}
        for nm, amount, er, oc, it in records:
            totals[nm] = totals.get(nm, 0) + amount
            bad = (not it) or er == "" or oc == ""
            missing_info[nm] = missing_info.get(nm, False) or bad
        donors = []
        un_list = []
        excess_total = 0
        for nm in sorted(totals):
            total = totals[nm]
            un = total > 200 and missing_info[nm]
            excess = total - cap if total > cap else 0
            donors.append({"donor": nm, "total_usd": total, "un_itemized": un, "excess_usd": excess})
            if un:
                un_list.append(nm)
            excess_total += excess
        return {"task_id": tid, "status": "valid", "cycle_cap_usd": cap, "donor_count": len(donors), "donors": donors, "un_itemized_donors": un_list, "excess_total_usd": excess_total}

    def check_poam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "as_of" not in d or d.get("as_of") is None:
            missing.append("as_of")
        uses_json = "items" in d and d.get("items") is not None
        uses_csv = "items_csv" in d and d.get("items_csv") is not None
        if not uses_json and not uses_csv:
            missing.append("items")
        if missing:
            return u.need(tid, sorted(missing))
        as_of_text = d.get("as_of")
        if not isinstance(as_of_text, str):
            return u.inv(tid, "bad_as_of")
        as_of = u.parse_date(as_of_text)
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        header = ("control", "severity", "status", "due", "vendor_approved")
        records = []
        if uses_json:
            arr = d.get("items")
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "bad_items")
            for entry in arr:
                if not isinstance(entry, dict):
                    return u.inv(tid, "bad_row")
                ctrl = entry.get("control")
                if not isinstance(ctrl, str):
                    return u.inv(tid, "bad_control")
                ctrl = u.str_id(ctrl, 80)
                if ctrl is None:
                    return u.inv(tid, "bad_control")
                sev = entry.get("severity")
                if not isinstance(sev, str) or sev not in ("High", "Moderate", "Low"):
                    return u.inv(tid, "bad_severity")
                st = entry.get("status")
                if not isinstance(st, str) or st not in ("Open", "Closed"):
                    return u.inv(tid, "bad_status")
                due_text = entry.get("due")
                if not isinstance(due_text, str):
                    return u.inv(tid, "bad_due")
                due = u.parse_date(due_text)
                if due is None:
                    return u.inv(tid, "bad_due")
                va = entry.get("vendor_approved")
                if isinstance(va, bool):
                    vend = va
                elif isinstance(va, str):
                    vend = u.csv_bool(va)
                else:
                    vend = None
                if vend is None:
                    return u.inv(tid, "bad_vendor_approved")
                records.append((ctrl, sev, st, due, vend))
        else:
            raw = d.get("items_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            grid = u.parse_csv(raw, header, max_rows=50, min_rows=0)
            if grid is None:
                return u.inv(tid, "bad_csv")
            for row in grid:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_csv")
                ctrl = u.str_id(row[0], 80)
                if ctrl is None:
                    return u.inv(tid, "bad_control")
                sev = row[1]
                if not isinstance(sev, str) or sev not in ("High", "Moderate", "Low"):
                    return u.inv(tid, "bad_severity")
                st = row[2]
                if not isinstance(st, str) or st not in ("Open", "Closed"):
                    return u.inv(tid, "bad_status")
                due = u.parse_date(row[3])
                if due is None:
                    return u.inv(tid, "bad_due")
                vend = u.csv_bool(row[4])
                if vend is None:
                    return u.inv(tid, "bad_vendor_approved")
                records.append((ctrl, sev, st, due, vend))
        out = []
        open_n = overdue_n = sla_n = esc_n = 0
        for ctrl, sev, st, due, vend in records:
            days = (as_of - due).days
            overdue = st == "Open" and days > 0
            sla = 30 if sev == "High" else (90 if sev == "Moderate" else 180)
            exceeds = overdue and days > sla
            escalate = exceeds and not vend
            dev_ok = exceeds and vend
            if st == "Open":
                open_n += 1
            if overdue:
                overdue_n += 1
            if exceeds:
                sla_n += 1
            if escalate:
                esc_n += 1
            out.append({"control": ctrl, "severity": sev, "status": st, "due": due.isoformat(), "overdue_days": days if days > 0 else 0, "overdue": overdue, "sla_exceeded": exceeds, "escalate": escalate, "deviation_ok": dev_ok})
        out.sort(key=lambda x: (x["control"], x["severity"], x["status"], x["due"]))
        return {"task_id": tid, "status": "valid", "open_count": open_n, "overdue_count": overdue_n, "sla_exceeded_count": sla_n, "escalated_count": esc_n, "items": out}

    def check_crm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("ssp", "crm"):
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        ssp = d.get("ssp")
        crm = d.get("crm")
        if not isinstance(ssp, list) or not isinstance(crm, list):
            return u.inv(tid, "bad_lists")
        allowed = ("Shared", "Customer", "Provider", "Inherited")
        required = set()
        covered = set()
        for entry in ssp:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_ssp_row")
            ctrl = entry.get("c")
            resp = entry.get("r")
            if not isinstance(ctrl, str):
                return u.inv(tid, "bad_control")
            ctrl = u.str_id(ctrl, 80)
            if ctrl is None:
                return u.inv(tid, "bad_control")
            if not isinstance(resp, str) or resp not in allowed:
                return u.inv(tid, "bad_responsibility")
            if resp == "Shared" or resp == "Customer":
                required.add(ctrl)
        for entry in crm:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_crm_row")
            ctrl = entry.get("c")
            guide = entry.get("g")
            if not isinstance(ctrl, str):
                return u.inv(tid, "bad_control")
            ctrl = u.str_id(ctrl, 80)
            if ctrl is None:
                return u.inv(tid, "bad_control")
            if not isinstance(guide, str) or len(guide) > 200:
                return u.inv(tid, "bad_guidance")
            if guide.strip() != "":
                covered.add(ctrl)
        req_s = sorted(required)
        orphans = [x for x in req_s if x not in covered]
        return {"task_id": tid, "status": "valid", "required_count": len(req_s), "matched_count": len(req_s) - len(orphans), "orphan_controls": orphans, "orphan_count": len(orphans)}

    def check_ics(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        needed = ("fr_citation", "rin", "docket", "pub_date", "effective_date", "close_date", "rule_days")
        absent = sorted(k for k in needed if d.get(k) is None)
        if absent:
            return u.need(tid, absent)

        def _parse_fr(raw):
            if type(raw) is not str:
                return None
            toks = raw.strip().split()
            if len(toks) != 3 or toks[1] != "FR":
                return None
            vol, pg = toks[0], toks[2]
            if not (1 <= len(vol) <= 3 and u.digits(vol)):
                return None
            if not (1 <= len(pg) <= 5 and u.digits(pg)):
                return None
            return f"{int(vol)} FR {int(pg)}"

        def _valid_rin(raw):
            if type(raw) is not str or len(raw) != 9:
                return False
            if raw[4] != "-" or not u.digits(raw[:4]) or not u.digits(raw[7:]):
                return False
            return "A" <= raw[5] <= "Z" and "A" <= raw[6] <= "Z"

        def _valid_docket(raw):
            if type(raw) is not str or len(raw) > 80 or "-" not in raw:
                return False
            segs = raw.split("-")
            for s in segs:
                if not s:
                    return False
                for ch in s:
                    if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                        return False
            return True

        canon_fr = _parse_fr(d.get("fr_citation"))
        if canon_fr is None:
            return u.inv(tid, "bad_fr_citation")
        rin_val = d.get("rin")
        if not _valid_rin(rin_val):
            return u.inv(tid, "bad_rin")
        dkt = d.get("docket")
        if not _valid_docket(dkt):
            return u.inv(tid, "bad_docket")

        p_raw, e_raw, c_raw = d.get("pub_date"), d.get("effective_date"), d.get("close_date")
        p_dt = u.parse_date(p_raw) if type(p_raw) is str else None
        if p_dt is None:
            return u.inv(tid, "bad_pub_date")
        e_dt = u.parse_date(e_raw) if type(e_raw) is str else None
        if e_dt is None:
            return u.inv(tid, "bad_effective_date")
        c_dt = u.parse_date(c_raw) if type(c_raw) is str else None
        if c_dt is None:
            return u.inv(tid, "bad_close_date")

        req_days = u.int_in(d.get("rule_days"), 30, 90)
        if req_days not in (30, 60, 90):
            return u.inv(tid, "bad_rule_days")

        span = c_dt.toordinal() - p_dt.toordinal()
        cal_lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//s154//EN",
            "BEGIN:VEVENT",
            f"UID:{dkt}",
            f"DTSTART;VALUE=DATE:{c_dt.year:04d}{c_dt.month:02d}{c_dt.day:02d}",
            f"SUMMARY:Comment deadline {canon_fr}",
            "END:VEVENT",
            "END:VCALENDAR",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "fr_citation": canon_fr,
            "rin": rin_val,
            "docket": dkt,
            "pub_date": p_dt.isoformat(),
            "effective_date": e_dt.isoformat(),
            "comment_close_date": c_dt.isoformat(),
            "window_days": span,
            "rule_days": req_days,
            "window_ok": span >= req_days,
            "ics": "\n".join(cal_lines),
        }

    CHECK_FNS = {
        "leg-fdic-call-report-tieout": check_fdic,
        "leg-fec-pac-limit-itemize-qa": check_fec,
        "leg-fedramp-poam-aging-audit": check_poam,
        "leg-fedramp-ssp-crm-parity": check_crm,
        "leg-fedreg-comment-window-ics": check_ics,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_hsr(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required_keys = ("amount_cents", "buyer_cents", "seller_cents", "filing_date")
        absent = sorted(k for k in required_keys if d.get(k) is None)
        if absent:
            return u.need(tid, absent)
        amt = u.int_in(d.get("amount_cents"), 0, 10**15)
        b = u.int_in(d.get("buyer_cents"), 0, 10**15)
        s = u.int_in(d.get("seller_cents"), 0, 10**15)
        fd = u.parse_date(d.get("filing_date"))
        if None in (amt, b, s, fd):
            return u.inv(tid, "bad_field")
        tender = d.get("cash_tender", False)
        if not isinstance(tender, bool):
            return u.inv(tid, "bad_bool")
        tx = amt >= 12640000000
        sp = (b >= 12640000000 and s >= 1264000000) or (s >= 12640000000 and b >= 1264000000)
        fil = tx and (amt >= 50510000000 or sp)
        wd = 15 if tender else 30
        we = (fd + datetime.timedelta(days=wd)).isoformat()
        return {"task_id": tid, "status": "valid", "transaction_threshold_met": tx,
                "size_of_person_met": sp, "filing_required": fil,
                "waiting_days": wd, "waiting_end": we, "cash_tender": tender}

    def fn_check_hud(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        hdr = ("id", "issuance", "expiration", "ext", "points", "rank")
        if d.get("rows") is not None:
            data = d.get("rows")
            if not isinstance(data, list) or len(data) == 0 or len(data) > 50:
                return u.inv(tid, "bad_rows")
            as_json = True
        elif d.get("voucher_csv") is not None:
            raw = d.get("voucher_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            data = u.parse_csv(raw, hdr, max_rows=50)
            if not data:
                return u.inv(tid, "bad_csv")
            as_json = False
        else:
            return u.need(tid, ["voucher_csv"])
        out = []
        for row in data:
            if as_json:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                vals = (u.str_id(row.get("id"), 40), u.parse_date(row.get("issuance")),
                        u.parse_date(row.get("expiration")), u.int_in(row.get("ext"), 0, 365),
                        u.int_in(row.get("points"), 0, 1000), u.int_in(row.get("rank"), 1, 1000))
            else:
                if not isinstance(row, (list, tuple)) or len(row) != 6:
                    return u.inv(tid, "bad_row")
                vals = (u.str_id(row[0], 40), u.parse_date(row[1]), u.parse_date(row[2]),
                        u.csv_int(row[3], 0, 365), u.csv_int(row[4], 0, 1000),
                        u.csv_int(row[5], 1, 1000))
            if None in vals:
                return u.inv(tid, "bad_row")
            vid, iss, exp, ext, pts, rk = vals
            days = (exp - iss).days
            allow = 60 + ext
            out.append({"id": vid, "window_days": days, "allowed_days": allow,
                        "window_ok": days == allow, "rank": rk, "points": pts})
        cnt = len(out)
        rank_list = sorted(r["rank"] for r in out)
        rok = rank_list == list(range(1, cnt + 1))
        if rok:
            seq = sorted(out, key=lambda x: x["rank"])
            for i in range(cnt - 1):
                if seq[i]["points"] < seq[i + 1]["points"]:
                    rok = False
                    break
        wok = all(r["window_ok"] for r in out)
        return {"task_id": tid, "status": "valid", "count": cnt, "rows": out,
                "windows_ok": wok, "rank_ok": rok, "ok": wok and rok}

    def fn_check_jpa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = sorted(k for k in ("total_cents", "members") if d.get(k) is None)
        if absent:
            return u.need(tid, absent)
        total = u.int_in(d.get("total_cents"), 0, 10**15)
        raw_members = d.get("members")
        if total is None or not isinstance(raw_members, list) or len(raw_members) < 1 or len(raw_members) > 100:
            return u.inv(tid, "bad_field")
        ms = []
        ids = set()
        for obj in raw_members:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_member")
            ident = u.str_id(obj.get("id"), 40)
            pop = u.int_in(obj.get("pop"), 1, 10**9)
            if ident is None or pop is None:
                return u.inv(tid, "bad_member")
            if ident in ids:
                return u.inv(tid, "dup_member")
            ids.add(ident)
            ms.append((ident, pop))
        pop_sum = sum(p for _, p in ms)
        rows = []
        for ident, pop in ms:
            q, r = divmod(total * pop, pop_sum)
            rows.append([ident, q, r])
        remaining = total - sum(x[1] for x in rows)
        order = sorted(range(len(rows)), key=lambda i: (-rows[i][2], rows[i][0]))
        for i in order[:remaining]:
            rows[i][1] += 1
        shares = sorted(({"id": x[0], "cents": x[1]} for x in rows), key=lambda y: y["id"])
        return {"task_id": tid, "status": "valid", "members": shares,
                "total_cents": total, "allocated_cents": sum(s["cents"] for s in shares),
                "count": len(shares)}

    def fn_check_itc(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        needed = ("filing_date", "target_date", "bond_base_cents", "bond_bp")
        miss = sorted(k for k in needed if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        fd = u.parse_date(d.get("filing_date"))
        td = u.parse_date(d.get("target_date"))
        bc = u.int_in(d.get("bond_base_cents"), 0, 10**15)
        bp = u.int_in(d.get("bond_bp"), 0, 10000)
        if None in (fd, td, bc, bp) or td < fd:
            return u.inv(tid, "bad_field")
        bond = u.div_he(bc * bp, 10000)
        return {"task_id": tid, "status": "valid",
                "notice_date": (fd + datetime.timedelta(days=45)).isoformat(),
                "early_disposition_date": (fd + datetime.timedelta(days=100)).isoformat(),
                "hearing_window_start": (fd + datetime.timedelta(days=150)).isoformat(),
                "hearing_window_end": (fd + datetime.timedelta(days=180)).isoformat(),
                "presidential_review_end": (td + datetime.timedelta(days=60)).isoformat(),
                "bond_cents": bond, "bond_bp": bp}

    def fn_check_leg(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        hdr = ("bill", "enacted", "sine", "rule")
        if d.get("rows") is not None:
            data = d.get("rows")
            if not isinstance(data, list) or len(data) == 0 or len(data) > 50:
                return u.inv(tid, "bad_rows")
            is_json = True
        elif d.get("bill_csv") is not None:
            raw = d.get("bill_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            data = u.parse_csv(raw, hdr, max_rows=50)
            if not data:
                return u.inv(tid, "bad_csv")
            is_json = False
        else:
            return u.need(tid, ["bill_csv"])
        allowed = {"90_sine_die", "jan1", "immediate"}
        rows = []
        for obj in data:
            if is_json:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_row")
                bid = u.str_id(obj.get("bill"), 40)
                en = u.parse_date(obj.get("enacted"))
                sr = obj.get("sine")
                rule = obj.get("rule")
            else:
                if not isinstance(obj, (list, tuple)) or len(obj) != 4:
                    return u.inv(tid, "bad_row")
                bid = u.str_id(obj[0], 40)
                en = u.parse_date(obj[1])
                sr = obj[2]
                rule = obj[3]
            if bid is None or en is None or not isinstance(rule, str) or rule not in allowed:
                return u.inv(tid, "bad_row")
            if sr is None or sr == "":
                sd = None
            else:
                sd = u.parse_date(sr)
                if sd is None:
                    return u.inv(tid, "bad_date")
            if rule == "immediate":
                ed = en
            elif rule == "jan1":
                ed = datetime.date(en.year + 1, 1, 1)
            else:
                if sd is None:
                    return u.inv(tid, "bad_date")
                ed = sd + datetime.timedelta(days=90)
            rows.append({"bill": bid, "effective": ed.isoformat(), "rule": rule})
        return {"task_id": tid, "status": "valid", "count": len(rows),
                "rows": rows, "ok": True}

    CHECK_FNS = {
        "leg-hsr-size-of-tx-threshold": fn_check_hsr,
        "leg-hud-fair-housing-affh-csv": fn_check_hud,
        "leg-interlocal-jpa-cost-split": fn_check_jpa,
        "leg-itc-sec337-target-schedule": fn_check_itc,
        "leg-legislative-effective-cal": fn_check_leg,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_lei(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("as_of", "entities"):
            if k not in d: missing.append(k)
        if missing: return u.need(tid, missing)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None: return u.inv(tid, "bad_date")
        ents = d.get("entities")
        if not isinstance(ents, list): return u.inv(tid, "bad_entities")
        def valid_lei(x):
            if type(x) is not str or len(x) != 20: return False
            parts = []
            for idx, ch in enumerate(x):
                if "0" <= ch <= "9": parts.append(ch)
                elif idx < 18 and "A" <= ch <= "Z": parts.append(str(ord(ch) - 55))
                else: return False
            return int("".join(parts)) % 97 == 1
        parsed = []
        for e in ents:
            if not isinstance(e, dict): return u.inv(tid, "bad_entity")
            lei = e.get("lei"); ren = u.parse_date(e.get("renewal"))
            dp = e.get("dp", ""); up = e.get("up", "")
            if not valid_lei(lei) or ren is None or not isinstance(dp, str) or not isinstance(up, str):
                return u.inv(tid, "bad_entity")
            if (dp and not valid_lei(dp)) or (up and not valid_lei(up)):
                return u.inv(tid, "bad_entity")
            parsed.append((lei, ren, dp, up))
        by_lei = {}
        for lei, ren, dp, up in parsed:
            by_lei[lei] = (dp, up)
        expired = 0
        for lei, ren, dp, up in parsed:
            if ren < as_of: expired += 1
        parity = 0
        for lei, ren, dp, up in parsed:
            if bool(dp) != bool(up):
                parity += 1
            elif dp:
                if dp == lei or up == lei:
                    parity += 1
                elif dp in by_lei and by_lei[dp][1] and by_lei[dp][1] != up:
                    parity += 1
        return {"task_id": tid, "status": "valid", "expired": expired, "parity_errors": parity}

    def fn_check_gift(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        need = []
        if "year" not in d: need.append("year")
        if "regime" not in d: need.append("regime")
        if need: return u.need(tid, need)
        year = u.int_in(d.get("year"), 1900, 2200)
        if year is None: return u.inv(tid, "bad_year")
        regime = d.get("regime")
        if not isinstance(regime, str) or regime not in ("zero", "federal", "state50"):
            return u.inv(tid, "bad_regime")
        parsed = []
        if "gifts" in d:
            items = d.get("gifts")
            if not isinstance(items, list) or len(items) > 50: return u.inv(tid, "bad_rows")
            for row in items:
                if not isinstance(row, dict): return u.inv(tid, "bad_row")
                off = u.str_id(row.get("official"), 80); ev = u.str_id(row.get("event_id"), 80)
                amt = u.int_in(row.get("amount_cents"), 0, 1000000000)
                meal = row.get("meal")
                if off is None or ev is None or amt is None or type(meal) is not bool:
                    return u.inv(tid, "bad_row")
                parsed.append((off, ev, amt))
        elif "gifts_csv" in d:
            raw = d.get("gifts_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("official", "event_id", "amount_cents", "meal"), 50, 0)
            if table is None: return u.inv(tid, "bad_csv")
            for row in table:
                if not isinstance(row, list) or len(row) != 4: return u.inv(tid, "bad_row")
                off = u.str_id(row[0], 80); ev = u.str_id(row[1], 80)
                amt = u.csv_int(row[2], 0, 1000000000); meal = u.csv_bool(row[3])
                if off is None or ev is None or amt is None or meal is None:
                    return u.inv(tid, "bad_row")
                parsed.append((off, ev, amt))
        else:
            return u.need(tid, ["gifts", "gifts_csv"])
        if regime == "zero": ev_cap, yr_cap = 0, 0
        elif regime == "federal": ev_cap, yr_cap = 2000, 5000
        else: ev_cap, yr_cap = 5000, 5000
        events = {}; years = {}; total = 0
        for off, ev, amt in parsed:
            events[(off, ev)] = events.get((off, ev), 0) + amt
            years[off] = years.get(off, 0) + amt
            total += amt
        bad = 0
        for val in events.values():
            if val > ev_cap: bad += 1
        for val in years.values():
            if val > yr_cap: bad += 1
        return {"task_id": tid, "status": "valid", "violations": bad, "total_cents": total}

    def fn_check_madrid(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        if "as_of" not in d: return u.need(tid, ["as_of"])
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None: return u.inv(tid, "bad_date")
        parsed = []
        if "irs" in d:
            items = d.get("irs")
            if not isinstance(items, list) or len(items) > 50: return u.inv(tid, "bad_rows")
            for row in items:
                if not isinstance(row, dict): return u.inv(tid, "bad_row")
                num = u.str_id(row.get("ir_number"), 80); dt = u.parse_date(row.get("ir_date"))
                cl = u.int_in(row.get("classes"), 1, 45); ac = row.get("active")
                if num is None or dt is None or cl is None or type(ac) is not bool:
                    return u.inv(tid, "bad_row")
                parsed.append((num, dt, ac))
        elif "ir_csv" in d:
            raw = d.get("ir_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("ir_number", "ir_date", "classes", "active"), 50, 0)
            if table is None: return u.inv(tid, "bad_csv")
            for row in table:
                if not isinstance(row, list) or len(row) != 4: return u.inv(tid, "bad_row")
                num = u.str_id(row[0], 80); dt = u.parse_date(row[1])
                cl = u.csv_int(row[2], 1, 45); ac = u.csv_bool(row[3])
                if num is None or dt is None or cl is None or ac is None:
                    return u.inv(tid, "bad_row")
                parsed.append((num, dt, ac))
        else:
            return u.need(tid, ["ir_csv", "irs"])
        def plus_years(dt, n):
            try: return dt.replace(year=dt.year + n)
            except ValueError: return dt.replace(year=dt.year + n, day=28)
        def plus_months(dt, n):
            total = dt.year * 12 + (dt.month - 1) + n
            yy, mm = divmod(total, 12); mm += 1; dd = dt.day
            while dd > 0:
                try: return dt.replace(year=yy, month=mm, day=dd)
                except ValueError: dd -= 1
        at_risk = 0
        for num, dt, ac in parsed:
            if ac and dt <= as_of < plus_years(dt, 5): at_risk += 1
        cutoff = plus_months(as_of, 3).isoformat()
        return {"task_id": tid, "status": "valid", "at_risk": at_risk, "cutoff": cutoff}

    def fn_check_medicaid(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        if "plan" not in d: return u.need(tid, ["plan"])
        plan = d.get("plan")
        if not isinstance(plan, str) or plan not in ("medicaid", "ma"): return u.inv(tid, "bad_plan")
        def ts_minutes(s):
            if type(s) is not str or len(s) != 16: return None
            if s[10] != "T" or s[13] != ":": return None
            for j in (11, 12, 14, 15):
                if s[j] < "0" or s[j] > "9": return None
            day = u.parse_date(s[:10])
            if day is None: return None
            hour = (ord(s[11]) - 48) * 10 + ord(s[12]) - 48
            minute = (ord(s[14]) - 48) * 10 + ord(s[15]) - 48
            if hour > 23 or minute > 59: return None
            return day.toordinal() * 1440 + hour * 60 + minute
        parsed = []
        if "requests" in d:
            items = d.get("requests")
            if not isinstance(items, list) or len(items) > 50: return u.inv(tid, "bad_rows")
            for row in items:
                if not isinstance(row, dict): return u.inv(tid, "bad_row")
                seq = u.int_in(row.get("seq"), 1, 1000000000); urg = row.get("urgent")
                if seq is None or type(urg) is not bool: return u.inv(tid, "bad_row")
                parsed.append((seq, urg, row.get("receipt"), row.get("decision")))
        elif "requests_csv" in d:
            raw = d.get("requests_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("seq", "urgent", "receipt", "decision"), 50, 0)
            if table is None: return u.inv(tid, "bad_csv")
            for row in table:
                if not isinstance(row, list) or len(row) != 4: return u.inv(tid, "bad_row")
                seq = u.csv_int(row[0], 1, 1000000000); urg = u.csv_bool(row[1])
                if seq is None or urg is None: return u.inv(tid, "bad_row")
                parsed.append((seq, urg, row[2], row[3]))
        else:
            return u.need(tid, ["requests", "requests_csv"])
        ids = set(); late = 0; total = 0
        for seq, urg, rec, dec in parsed:
            if seq in ids: return u.inv(tid, "dup_id")
            ids.add(seq)
            start = ts_minutes(rec); end = ts_minutes(dec)
            if start is None or end is None: return u.inv(tid, "bad_row")
            if end < start: return u.inv(tid, "bad_order")
            allowed = 4320 if urg else 10080
            if end - start > allowed: late += 1
            total += 1
        return {"task_id": tid, "status": "valid", "late": late, "total": total}

    def fn_check_muni(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        missing = []
        for key in ("bond_id", "issue_date", "bond_bps"):
            if key not in d: missing.append(key)
        if missing: return u.need(tid, missing)
        bond = u.str_id(d.get("bond_id"), 80); issue = u.parse_date(d.get("issue_date"))
        bps = u.int_in(d.get("bond_bps"), 0, 100000)
        if bond is None: return u.inv(tid, "bad_bond")
        if issue is None: return u.inv(tid, "bad_date")
        if bps is None: return u.inv(tid, "bad_bps")
        parsed = []
        if "periods" in d:
            items = d.get("periods")
            if not isinstance(items, list) or len(items) > 50: return u.inv(tid, "bad_rows")
            for row in items:
                if not isinstance(row, dict): return u.inv(tid, "bad_row")
                per = u.int_in(row.get("period"), 1, 60)
                pc = u.int_in(row.get("proceeds_cents"), 0, 1000000000000000)
                ib = u.int_in(row.get("invest_bps"), 0, 100000)
                days = u.int_in(row.get("days"), 1, 10000)
                if per is None or pc is None or ib is None or days is None:
                    return u.inv(tid, "bad_row")
                parsed.append((per, pc, ib, days))
        elif "periods_csv" in d:
            raw = d.get("periods_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("period", "proceeds_cents", "invest_bps", "days"), 50, 0)
            if table is None: return u.inv(tid, "bad_csv")
            for row in table:
                if not isinstance(row, list) or len(row) != 4: return u.inv(tid, "bad_row")
                per = u.csv_int(row[0], 1, 60); pc = u.csv_int(row[1], 0, 1000000000000000)
                ib = u.csv_int(row[2], 0, 100000); days = u.csv_int(row[3], 1, 10000)
                if per is None or pc is None or ib is None or days is None:
                    return u.inv(tid, "bad_row")
                parsed.append((per, pc, ib, days))
        else:
            return u.need(tid, ["periods", "periods_csv"])
        rebate = 0
        for per, pc, ib, days in parsed:
            b = u.div_he(pc * bps * days, 10000 * 365)
            v = u.div_he(pc * ib * days, 10000 * 365)
            if v > b: rebate += v - b
        def plus_years(dt, n):
            try: return dt.replace(year=dt.year + n)
            except ValueError: return dt.replace(year=dt.year + n, day=28)
        return {"task_id": tid, "status": "valid", "rebate_cents": rebate, "due_date": plus_years(issue, 5).isoformat()}

    CHECK_FNS = {
        "leg-lei-gleif-level2-audit": fn_check_lei,
        "leg-lobbyist-gift-threshold": fn_check_gift,
        "leg-madrid-mm2-central-attack": fn_check_madrid,
        "leg-medicaid-cms-prior-auth": fn_check_medicaid,
        "leg-muni-bond-arbitrage-rebate": fn_check_muni,
    }
    return CHECK_FNS


def _init_b3():
    def fn_c_fines(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        cols = ("violation_id", "service_date", "cure_days", "daily_fine_cents", "cured_date")
        a_raw = d.get("as_of_date")
        r_raw = d.get("violations_csv")
        j_rows = d.get("violations")
        a_date = u.parse_date(a_raw)
        if a_date is None:
            return u.inv(tid, "invalid_input")
        table = None
        if r_raw is not None:
            table = u.parse_csv(r_raw, cols, 50)
        elif isinstance(j_rows, (list, tuple)):
            if len(j_rows) > 50:
                return u.inv(tid, "invalid_input")
            table = []
            for row in j_rows:
                if isinstance(row, dict):
                    seq = [row.get(c, "") for c in cols]
                elif isinstance(row, (list, tuple)) and len(row) == len(cols):
                    seq = list(row)
                else:
                    return u.inv(tid, "invalid_input")
                norm = []
                for x in seq:
                    if isinstance(x, bool):
                        x = "true" if x else "false"
                    elif x is None:
                        x = ""
                    if not isinstance(x, (str, int)):
                        return u.inv(tid, "invalid_input")
                    norm.append(str(x))
                table.append(norm)
        if table is None or len(table) == 0:
            return u.inv(tid, "invalid_input")
        total = 0
        days_sum = 0
        out = []
        for row in table:
            if not isinstance(row, (list, tuple)) or len(row) != len(cols):
                return u.inv(tid, "invalid_input")
            vid = u.str_id(row[0])
            sv = u.parse_date(row[1])
            cd = u.csv_int(row[2], 0, 3650)
            fc = u.csv_int(row[3], 0, 100000000)
            if vid is None or sv is None or cd is None or fc is None:
                return u.inv(tid, "invalid_input")
            stop = a_date
            c_raw = row[4]
            if c_raw is not None and c_raw != "":
                cv = u.parse_date(c_raw)
                if cv is None:
                    return u.inv(tid, "invalid_input")
                stop = cv if cv < stop else stop
            expiry = sv.fromordinal(sv.toordinal() + cd)
            ndays = (stop - expiry).days if stop > expiry else 0
            cents = ndays * fc
            days_sum += ndays
            total += cents
            out.append({"violation_id": vid, "cure_expiry": expiry.isoformat(), "uncured_days": ndays, "fine_cents": cents})
        return {"task_id": tid, "status": "valid", "as_of_date": a_date.isoformat(), "total_lien_cents": total, "uncured_days": days_sum, "violations": out}

    def fn_c_speedy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        cols = ("case_id", "arrest_date", "continuance_days", "defense_tolled", "cutoff_days")
        a_raw = d.get("as_of_date")
        r_raw = d.get("docket_csv")
        j_rows = d.get("docket")
        a_date = u.parse_date(a_raw)
        if a_date is None:
            return u.inv(tid, "invalid_input")
        table = None
        if r_raw is not None:
            table = u.parse_csv(r_raw, cols, 50)
        elif isinstance(j_rows, (list, tuple)):
            if len(j_rows) > 50:
                return u.inv(tid, "invalid_input")
            table = []
            for row in j_rows:
                if isinstance(row, dict):
                    seq = [row.get(c, "") for c in cols]
                elif isinstance(row, (list, tuple)) and len(row) == len(cols):
                    seq = list(row)
                else:
                    return u.inv(tid, "invalid_input")
                norm = []
                for x in seq:
                    if isinstance(x, bool):
                        x = "true" if x else "false"
                    elif x is None:
                        x = ""
                    if not isinstance(x, (str, int)):
                        return u.inv(tid, "invalid_input")
                    norm.append(str(x))
                table.append(norm)
        if table is None or len(table) == 0:
            return u.inv(tid, "invalid_input")
        out = []
        dismissed = 0
        for row in table:
            if not isinstance(row, (list, tuple)) or len(row) != len(cols):
                return u.inv(tid, "invalid_input")
            cid = u.str_id(row[0])
            ar = u.parse_date(row[1])
            cd = u.csv_int(row[2], 0, 3650)
            tl = u.csv_bool(row[3])
            lim = u.csv_int(row[4], 1, 365)
            if cid is None or ar is None or cd is None or tl is None or lim is None:
                return u.inv(tid, "invalid_input")
            el = (a_date - ar).days if a_date > ar else 0
            if tl:
                el = el - cd
            if el < 0:
                el = 0
            flag = el >= lim
            if flag:
                dismissed += 1
            out.append({"case_id": cid, "countable_days": el, "cutoff_days": lim, "dismiss": flag})
        return {"task_id": tid, "status": "valid", "as_of_date": a_date.isoformat(), "dismissed_count": dismissed, "cases": out}

    def fn_c_payoff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        cols = ("account_id", "principal_cents", "assessment_cents", "penalty_cents", "annual_rate_bps", "accrual_start_date")
        c_raw = d.get("closing_date")
        r_raw = d.get("balances_csv")
        j_rows = d.get("balances")
        c_date = u.parse_date(c_raw)
        if c_date is None:
            return u.inv(tid, "invalid_input")
        table = None
        if r_raw is not None:
            table = u.parse_csv(r_raw, cols, 50)
        elif isinstance(j_rows, (list, tuple)):
            if len(j_rows) > 50:
                return u.inv(tid, "invalid_input")
            table = []
            for row in j_rows:
                if isinstance(row, dict):
                    seq = [row.get(c, "") for c in cols]
                elif isinstance(row, (list, tuple)) and len(row) == len(cols):
                    seq = list(row)
                else:
                    return u.inv(tid, "invalid_input")
                norm = []
                for x in seq:
                    if isinstance(x, bool):
                        x = "true" if x else "false"
                    elif x is None:
                        x = ""
                    if not isinstance(x, (str, int)):
                        return u.inv(tid, "invalid_input")
                    norm.append(str(x))
                table.append(norm)
        if table is None or len(table) == 0:
            return u.inv(tid, "invalid_input")
        total = 0
        out = []
        for row in table:
            if not isinstance(row, (list, tuple)) or len(row) != len(cols):
                return u.inv(tid, "invalid_input")
            aid = u.str_id(row[0])
            pr = u.csv_int(row[1], 0, 1000000000000)
            asm = u.csv_int(row[2], 0, 1000000000000)
            pen = u.csv_int(row[3], 0, 1000000000000)
            bps = u.csv_int(row[4], 0, 100000)
            dt = u.parse_date(row[5])
            if aid is None or pr is None or asm is None or pen is None or bps is None or dt is None:
                return u.inv(tid, "invalid_input")
            ndays = (c_date - dt).days if c_date > dt else 0
            base = pr + asm
            interest = u.div_he(base * bps * ndays, 365 * 10000)
            ltot = base + pen + interest
            total += ltot
            out.append({"account_id": aid, "interest_cents": interest, "total_cents": ltot})
        return {"task_id": tid, "status": "valid", "closing_date": c_date.isoformat(), "total_payoff_cents": total, "lines": out}

    def fn_c_protest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        nv = d.get("notice_id")
        pv = d.get("posted_date")
        dv = d.get("protest_days")
        sv = d.get("stay_automatic")
        nid = u.str_id(nv)
        pd = u.parse_date(pv)
        if isinstance(dv, bool):
            nd = None
        else:
            nd = u.int_in(dv, 0, 30)
        if nd is not None and nd not in (5, 7, 10):
            nd = None
        if isinstance(sv, bool):
            stay = sv
        elif isinstance(sv, str):
            stay = u.csv_bool(sv)
        else:
            stay = None
        if nid is None or pd is None or nd is None or stay is None:
            return u.inv(tid, "invalid_input")
        cut = pd.fromordinal(pd.toordinal() + nd)
        cs = cut.isoformat()
        ics = "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:" + nid + "\r\nDTSTART;VALUE=DATE:" + cs.replace("-", "") + "\r\nSUMMARY:Protest deadline " + nid + "\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        return {"task_id": tid, "status": "valid", "notice_id": nid, "cutoff_date": cs, "stay_automatic": stay, "award_status": ("stayed" if stay else "active"), "ics": ics}

    def fn_c_tif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        cols = ("district_id", "base_eav_cents", "current_eav_cents", "incremental_receipts_cents")
        debt_raw = d.get("annual_debt_service_cents")
        floor_raw = d.get("covenant_floor_bps")
        r_raw = d.get("districts_csv")
        j_rows = d.get("districts")
        debt = u.int_in(debt_raw, 1, 100000000000000)
        floor = u.int_in(floor_raw, 0, 1000000)
        if debt is None or floor is None:
            return u.inv(tid, "invalid_input")
        table = None
        if r_raw is not None:
            table = u.parse_csv(r_raw, cols, 50)
        elif isinstance(j_rows, (list, tuple)):
            if len(j_rows) > 50:
                return u.inv(tid, "invalid_input")
            table = []
            for row in j_rows:
                if isinstance(row, dict):
                    seq = [row.get(c, "") for c in cols]
                elif isinstance(row, (list, tuple)) and len(row) == len(cols):
                    seq = list(row)
                else:
                    return u.inv(tid, "invalid_input")
                norm = []
                for x in seq:
                    if isinstance(x, bool):
                        x = "true" if x else "false"
                    elif x is None:
                        x = ""
                    if not isinstance(x, (str, int)):
                        return u.inv(tid, "invalid_input")
                    norm.append(str(x))
                table.append(norm)
        if table is None or len(table) == 0:
            return u.inv(tid, "invalid_input")
        inc_total = 0
        pledged = 0
        for row in table:
            if not isinstance(row, (list, tuple)) or len(row) != len(cols):
                return u.inv(tid, "invalid_input")
            did = u.str_id(row[0])
            base = u.csv_int(row[1], 0, 100000000000000)
            cur = u.csv_int(row[2], 0, 100000000000000)
            rec = u.csv_int(row[3], 0, 100000000000000)
            if did is None or base is None or cur is None or rec is None:
                return u.inv(tid, "invalid_input")
            if cur > base:
                inc_total += cur - base
            pledged += rec
        dscr = u.div_he(pledged * 10000, debt)
        ok = pledged * 10000 >= floor * debt
        return {"task_id": tid, "status": "valid", "incremental_eav_total": inc_total, "pledged_increment_cents": pledged, "dscr_bps": dscr, "meets_covenant": ok}

    CHECK_FNS = {
        "leg-muni-code-violation-fines": fn_c_fines,
        "leg-muni-court-speedy-trial": fn_c_speedy,
        "leg-muni-lien-payoff-cert": fn_c_payoff,
        "leg-muni-procurement-protest": fn_c_protest,
        "leg-muni-tif-coverage-ratio": fn_c_tif,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Bank FFIEC 031/041 Call Report Schedule RC/RI CSV to balance-sheet tie": "leg-fdic-call-report-tieout",
  "FEC Form 3/3X donor receipts CSV to $200 itemization & cycle-cap audit": "leg-fec-pac-limit-itemize-qa",
  "FedRAMP monthly POA&M CSV to 30d/90d/180d overdue & deviation report": "leg-fedramp-poam-aging-audit",
  "FedRAMP SSP CIS table vs Customer Responsibility Matrix to orphan check": "leg-fedramp-ssp-crm-parity",
  "Federal Register proposed-rule metadata JSON to comment deadline .ics": "leg-fedreg-comment-window-ics",
  "M&A deal consideration + party revenue/assets to HSR filing & 30d .ics": "leg-hsr-size-of-tx-threshold",
  "Public housing waitlist & voucher lease-up CSV to HUD 120d port & audit": "leg-hud-fair-housing-affh-csv",
  "Municipal joint-powers agreement + population table to exact member shares": "leg-interlocal-jpa-cost-split",
  "ITC Section 337 investigation notice to target date, 100d & bond JSON": "leg-itc-sec337-target-schedule",
  "Enacted state bills log CSV to constitutional effective-date calendar": "leg-legislative-effective-cal",
  "Corporate subsidiary tree + GLEIF LEI JSON to annual renewal & Level 2": "leg-lei-gleif-level2-audit",
  "Executive/legislative official gift & meal log CSV to statutory limit QA": "leg-lobbyist-gift-threshold",
  "WIPO Madrid Protocol IR portfolio CSV to 5-year basic-mark risk audit": "leg-madrid-mm2-central-attack",
  "Medicaid/MA prior-authorization queue CSV to CMS 72h urgent / 7d standard": "leg-medicaid-cms-prior-auth",
  "Tax-exempt bond proceeds & investment yield CSV to IRS 5yr rebate calc": "leg-muni-bond-arbitrage-rebate",
  "Code enforcement inspection & cure-notice CSV to daily fine accrual JSON": "leg-muni-code-violation-fines",
  "Criminal/traffic docket arrest, arraignment & continuance CSV to speedy clock": "leg-muni-court-speedy-trial",
  "Municipal water/sewer/assessment balances CSV to closing payoff cert": "leg-muni-lien-payoff-cert",
  "Public bid award notice log to statutory debrief & protest cutoff .ics": "leg-muni-procurement-protest",
  "Municipal TIF tax-increment receipts + debt service CSV to covenant ratio": "leg-muni-tif-coverage-ratio"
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
