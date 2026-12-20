#!/usr/bin/env python3
"""Deterministic renderer for leg-fdic-call-report-tieout."""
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
import sys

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
    def render_fdic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        jp = "report" in d and d.get("report") is not None
        cp = "call_report_csv" in d and d.get("call_report_csv") is not None
        if not jp and not cp:
            return u.need(tid, ["report"])
        hdr = ("assets_k", "liab_k", "equity_k", "loans_total_k", "loans_subtotal_k", "deposits_total_k", "deposits_subtotal_k", "audited")
        if jp:
            rep = d.get("report")
            if not isinstance(rep, list) or len(rep) != 1 or not isinstance(rep[0], dict):
                return u.inv(tid, "bad_report")
            row = rep[0]
            vals = []
            for k in hdr[:7]:
                v = row.get(k)
                if isinstance(v, bool) or not isinstance(v, int):
                    return u.inv(tid, "bad_" + k)
                iv = u.int_in(v, 0, 10 ** 12)
                if iv is None:
                    return u.inv(tid, "bad_" + k)
                vals.append(iv)
            av = row.get("audited")
            if not isinstance(av, bool):
                return u.inv(tid, "bad_audited")
            audited = av
        else:
            raw = d.get("call_report_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if rows is None or len(rows) != 1 or not isinstance(rows[0], list) or len(rows[0]) != 8:
                return u.inv(tid, "bad_csv")
            r = rows[0]
            vals = []
            for i in range(7):
                iv = u.csv_int(r[i], 0, 10 ** 12)
                if iv is None:
                    return u.inv(tid, "bad_number")
                vals.append(iv)
            audited = u.csv_bool(r[7])
            if audited is None:
                return u.inv(tid, "bad_audited")
        a, l, e, lt, ls, dt, ds = vals
        ad = a - (l + e)
        ld = lt - ls
        dd = dt - ds
        return {"task_id": tid, "status": "valid", "assets_tied": ad == 0, "loans_tied": ld == 0, "deposits_tied": dd == 0, "all_tied": ad == 0 and ld == 0 and dd == 0, "diff_k": ad, "loan_diff_k": ld, "deposit_diff_k": dd, "audited": audited}

    def render_fec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "cycle_cap_usd" not in d or d.get("cycle_cap_usd") is None:
            missing.append("cycle_cap_usd")
        jp = "receipts" in d and d.get("receipts") is not None
        cp = "receipts_csv" in d and d.get("receipts_csv") is not None
        if not jp and not cp:
            missing.append("receipts")
        if missing:
            return u.need(tid, sorted(missing))
        cap = u.int_in(d.get("cycle_cap_usd"), 1, 10 ** 12)
        if cap is None:
            return u.inv(tid, "bad_cycle_cap_usd")
        hdr = ("donor", "amount_usd", "employer", "occupation", "itemized")
        recs = []
        if jp:
            raw_rows = d.get("receipts")
            if not isinstance(raw_rows, list) or len(raw_rows) > 50:
                return u.inv(tid, "bad_receipts")
            for item in raw_rows:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                donor = item.get("donor")
                if not isinstance(donor, str):
                    return u.inv(tid, "bad_donor")
                donor = u.str_id(donor, 80)
                if donor is None:
                    return u.inv(tid, "bad_donor")
                amt = item.get("amount_usd")
                if isinstance(amt, bool):
                    amt = None
                elif isinstance(amt, int):
                    amt = u.int_in(amt, 0, 10 ** 12)
                elif isinstance(amt, str):
                    amt = u.csv_int(amt, 0, 10 ** 12)
                else:
                    amt = None
                if amt is None:
                    return u.inv(tid, "bad_amount_usd")
                emp = item.get("employer")
                occ = item.get("occupation")
                if not isinstance(emp, str) or not isinstance(occ, str):
                    return u.inv(tid, "bad_employer_occupation")
                itv = item.get("itemized")
                if isinstance(itv, bool):
                    it = itv
                elif isinstance(itv, str):
                    it = u.csv_bool(itv)
                else:
                    it = None
                if it is None:
                    return u.inv(tid, "bad_itemized")
                recs.append((donor, amt, emp.strip(), occ.strip(), it))
        else:
            raw = d.get("receipts_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, hdr, max_rows=50, min_rows=0)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "bad_csv")
                donor = u.str_id(r[0], 80)
                if donor is None:
                    return u.inv(tid, "bad_donor")
                amt = u.csv_int(r[1], 0, 10 ** 12)
                if amt is None:
                    return u.inv(tid, "bad_amount_usd")
                if not isinstance(r[2], str) or not isinstance(r[3], str):
                    return u.inv(tid, "bad_employer_occupation")
                it = u.csv_bool(r[4])
                if it is None:
                    return u.inv(tid, "bad_itemized")
                recs.append((donor, amt, r[2].strip(), r[3].strip(), it))
        totals = {}
        flags = {}
        for donor, amt, emp, occ, it in recs:
            totals[donor] = totals.get(donor, 0) + amt
            bad = (not it) or emp == "" or occ == ""
            flags[donor] = flags.get(donor, False) or bad
        donors = []
        un_list = []
        excess_total = 0
        for donor in sorted(totals):
            total = totals[donor]
            un = total > 200 and flags[donor]
            excess = total - cap if total > cap else 0
            donors.append({"donor": donor, "total_usd": total, "un_itemized": un, "excess_usd": excess})
            if un:
                un_list.append(donor)
            excess_total += excess
        return {"task_id": tid, "status": "valid", "cycle_cap_usd": cap, "donor_count": len(donors), "donors": donors, "un_itemized_donors": un_list, "excess_total_usd": excess_total}

    def render_poam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "as_of" not in d or d.get("as_of") is None:
            missing.append("as_of")
        jp = "items" in d and d.get("items") is not None
        cp = "items_csv" in d and d.get("items_csv") is not None
        if not jp and not cp:
            missing.append("items")
        if missing:
            return u.need(tid, sorted(missing))
        as_of_raw = d.get("as_of")
        if not isinstance(as_of_raw, str):
            return u.inv(tid, "bad_as_of")
        as_of = u.parse_date(as_of_raw)
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        hdr = ("control", "severity", "status", "due", "vendor_approved")
        recs = []
        if jp:
            raw_rows = d.get("items")
            if not isinstance(raw_rows, list) or len(raw_rows) > 50:
                return u.inv(tid, "bad_items")
            for item in raw_rows:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                c = item.get("control")
                if not isinstance(c, str):
                    return u.inv(tid, "bad_control")
                c = u.str_id(c, 80)
                if c is None:
                    return u.inv(tid, "bad_control")
                sev = item.get("severity")
                if not isinstance(sev, str) or sev not in ("High", "Moderate", "Low"):
                    return u.inv(tid, "bad_severity")
                st = item.get("status")
                if not isinstance(st, str) or st not in ("Open", "Closed"):
                    return u.inv(tid, "bad_status")
                due_raw = item.get("due")
                if not isinstance(due_raw, str):
                    return u.inv(tid, "bad_due")
                due = u.parse_date(due_raw)
                if due is None:
                    return u.inv(tid, "bad_due")
                va = item.get("vendor_approved")
                if isinstance(va, bool):
                    vab = va
                elif isinstance(va, str):
                    vab = u.csv_bool(va)
                else:
                    vab = None
                if vab is None:
                    return u.inv(tid, "bad_vendor_approved")
                recs.append((c, sev, st, due, vab))
        else:
            raw = d.get("items_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, hdr, max_rows=50, min_rows=0)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for r in rows:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "bad_csv")
                c = u.str_id(r[0], 80)
                if c is None:
                    return u.inv(tid, "bad_control")
                sev = r[1]
                if not isinstance(sev, str) or sev not in ("High", "Moderate", "Low"):
                    return u.inv(tid, "bad_severity")
                st = r[2]
                if not isinstance(st, str) or st not in ("Open", "Closed"):
                    return u.inv(tid, "bad_status")
                due = u.parse_date(r[3])
                if due is None:
                    return u.inv(tid, "bad_due")
                vab = u.csv_bool(r[4])
                if vab is None:
                    return u.inv(tid, "bad_vendor_approved")
                recs.append((c, sev, st, due, vab))
        out = []
        open_n = overdue_n = sla_n = esc_n = 0
        for c, sev, st, due, vab in recs:
            days = (as_of - due).days
            overdue = st == "Open" and days > 0
            sla = 30 if sev == "High" else (90 if sev == "Moderate" else 180)
            exceeds = overdue and days > sla
            escalate = exceeds and not vab
            dev_ok = exceeds and vab
            if st == "Open":
                open_n += 1
            if overdue:
                overdue_n += 1
            if exceeds:
                sla_n += 1
            if escalate:
                esc_n += 1
            out.append({"control": c, "severity": sev, "status": st, "due": due.isoformat(), "overdue_days": days if days > 0 else 0, "overdue": overdue, "sla_exceeded": exceeds, "escalate": escalate, "deviation_ok": dev_ok})
        out.sort(key=lambda x: (x["control"], x["severity"], x["status"], x["due"]))
        return {"task_id": tid, "status": "valid", "open_count": open_n, "overdue_count": overdue_n, "sla_exceeded_count": sla_n, "escalated_count": esc_n, "items": out}

    def render_crm(tid, d, u):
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
        req = set()
        have = set()
        for row in ssp:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_ssp_row")
            c = row.get("c")
            r = row.get("r")
            if not isinstance(c, str):
                return u.inv(tid, "bad_control")
            c = u.str_id(c, 80)
            if c is None:
                return u.inv(tid, "bad_control")
            if not isinstance(r, str) or r not in allowed:
                return u.inv(tid, "bad_responsibility")
            if r == "Shared" or r == "Customer":
                req.add(c)
        for row in crm:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_crm_row")
            c = row.get("c")
            g = row.get("g")
            if not isinstance(c, str):
                return u.inv(tid, "bad_control")
            c = u.str_id(c, 80)
            if c is None:
                return u.inv(tid, "bad_control")
            if not isinstance(g, str) or len(g) > 200:
                return u.inv(tid, "bad_guidance")
            if g.strip() != "":
                have.add(c)
        req_s = sorted(req)
        orphans = [x for x in req_s if x not in have]
        return {"task_id": tid, "status": "valid", "required_count": len(req_s), "matched_count": len(req_s) - len(orphans), "orphan_controls": orphans, "orphan_count": len(orphans)}

    def render_ics(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("fr_citation", "rin", "docket", "pub_date", "effective_date", "close_date", "rule_days")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        fr = d.get("fr_citation")
        if not isinstance(fr, str):
            return u.inv(tid, "bad_fr_citation")
        fr_parts = fr.strip().split()
        if len(fr_parts) != 3 or fr_parts[1] != "FR" or not (u.digits(fr_parts[0]) and 1 <= len(fr_parts[0]) <= 3) or not (u.digits(fr_parts[2]) and 1 <= len(fr_parts[2]) <= 5):
            return u.inv(tid, "bad_fr_citation")
        norm_fr = str(int(fr_parts[0])) + " FR " + str(int(fr_parts[2]))
        rin = d.get("rin")
        if not isinstance(rin, str) or len(rin) != 9 or not u.digits(rin[:4]) or rin[4] != "-" or not all("A" <= ch <= "Z" for ch in rin[5:7]) or not u.digits(rin[7:9]):
            return u.inv(tid, "bad_rin")
        docket = d.get("docket")
        if not isinstance(docket, str) or len(docket) > 80 or "-" not in docket or not all(bool(seg) and all(("A" <= ch <= "Z") or ("0" <= ch <= "9") for ch in seg) for seg in docket.split("-")):
            return u.inv(tid, "bad_docket")
        dates = {}
        for k in ("pub_date", "effective_date", "close_date"):
            v = d.get(k)
            if not isinstance(v, str):
                return u.inv(tid, "bad_" + k)
            dv = u.parse_date(v)
            if dv is None:
                return u.inv(tid, "bad_" + k)
            dates[k] = dv
        rd = u.int_in(d.get("rule_days"), 30, 90)
        if rd is None or rd not in (30, 60, 90):
            return u.inv(tid, "bad_rule_days")
        days = (dates["close_date"] - dates["pub_date"]).days
        window_ok = days >= rd
        ics = "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//s154//EN\nBEGIN:VEVENT\nUID:" + docket + "\nDTSTART;VALUE=DATE:" + dates["close_date"].strftime("%Y%m%d") + "\nSUMMARY:Comment deadline " + norm_fr + "\nEND:VEVENT\nEND:VCALENDAR"
        return {"task_id": tid, "status": "valid", "fr_citation": norm_fr, "rin": rin, "docket": docket, "pub_date": dates["pub_date"].isoformat(), "effective_date": dates["effective_date"].isoformat(), "comment_close_date": dates["close_date"].isoformat(), "window_days": days, "rule_days": rd, "window_ok": window_ok, "ics": ics}

    RENDER_FNS = {
        "leg-fdic-call-report-tieout": render_fdic,
        "leg-fec-pac-limit-itemize-qa": render_fec,
        "leg-fedramp-poam-aging-audit": render_poam,
        "leg-fedramp-ssp-crm-parity": render_crm,
        "leg-fedreg-comment-window-ics": render_ics,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_hsr(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("amount_cents", "buyer_cents", "seller_cents", "filing_date")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        amount = u.int_in(d.get("amount_cents"), 0, 10**15)
        buyer = u.int_in(d.get("buyer_cents"), 0, 10**15)
        seller = u.int_in(d.get("seller_cents"), 0, 10**15)
        filed = u.parse_date(d.get("filing_date"))
        if amount is None or buyer is None or seller is None or filed is None:
            return u.inv(tid, "bad_field")
        cash = d.get("cash_tender", False)
        if not isinstance(cash, bool):
            return u.inv(tid, "bad_bool")
        t1 = 12640000000
        t2 = 50510000000
        low = 1264000000
        tx_met = amount >= t1
        person_met = (buyer >= t1 and seller >= low) or (seller >= t1 and buyer >= low)
        required = tx_met and (amount >= t2 or person_met)
        days = 15 if cash else 30
        end = (filed + datetime.timedelta(days=days)).isoformat()
        return {"task_id": tid, "status": "valid", "transaction_threshold_met": tx_met,
                "size_of_person_met": person_met, "filing_required": required,
                "waiting_days": days, "waiting_end": end, "cash_tender": cash}

    def fn_render_hud(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        header = ("id", "issuance", "expiration", "ext", "points", "rank")
        if "rows" in d and d.get("rows") is not None:
            src = d.get("rows")
            if not isinstance(src, list) or not src or len(src) > 50:
                return u.inv(tid, "bad_rows")
            mode = "json"
        elif "voucher_csv" in d and d.get("voucher_csv") is not None:
            raw = d.get("voucher_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            src = u.parse_csv(raw, header, max_rows=50)
            if not src:
                return u.inv(tid, "bad_csv")
            mode = "csv"
        else:
            return u.need(tid, ["voucher_csv"])
        rows = []
        for item in src:
            if mode == "json":
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                vid = u.str_id(item.get("id"), 40)
                iss = u.parse_date(item.get("issuance"))
                exp = u.parse_date(item.get("expiration"))
                ext = u.int_in(item.get("ext"), 0, 365)
                pts = u.int_in(item.get("points"), 0, 1000)
                rk = u.int_in(item.get("rank"), 1, 1000)
            else:
                if not isinstance(item, (list, tuple)) or len(item) != 6:
                    return u.inv(tid, "bad_row")
                vid = u.str_id(item[0], 40)
                iss = u.parse_date(item[1])
                exp = u.parse_date(item[2])
                ext = u.csv_int(item[3], 0, 365)
                pts = u.csv_int(item[4], 0, 1000)
                rk = u.csv_int(item[5], 1, 1000)
            if None in (vid, iss, exp, ext, pts, rk):
                return u.inv(tid, "bad_row")
            wd = (exp - iss).days
            ad = 60 + ext
            rows.append({"id": vid, "window_days": wd, "allowed_days": ad,
                         "window_ok": wd == ad, "rank": rk, "points": pts})
        n = len(rows)
        ranks = [r["rank"] for r in rows]
        rank_ok = sorted(ranks) == list(range(1, n + 1))
        if rank_ok:
            ordered = sorted(rows, key=lambda r: r["rank"])
            for i in range(n - 1):
                if ordered[i]["points"] < ordered[i + 1]["points"]:
                    rank_ok = False
                    break
        windows_ok = all(r["window_ok"] for r in rows)
        return {"task_id": tid, "status": "valid", "count": n, "rows": rows,
                "windows_ok": windows_ok, "rank_ok": rank_ok,
                "ok": windows_ok and rank_ok}

    def fn_render_jpa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("total_cents", "members") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        total = u.int_in(d.get("total_cents"), 0, 10**15)
        members = d.get("members")
        if total is None or not isinstance(members, list) or not members or len(members) > 100:
            return u.inv(tid, "bad_field")
        parsed = []
        seen = set()
        for m in members:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_member")
            mid = u.str_id(m.get("id"), 40)
            pop = u.int_in(m.get("pop"), 1, 10**9)
            if mid is None or pop is None:
                return u.inv(tid, "bad_member")
            if mid in seen:
                return u.inv(tid, "dup_member")
            seen.add(mid)
            parsed.append({"id": mid, "pop": pop})
        total_pop = sum(m["pop"] for m in parsed)
        work = []
        for m in parsed:
            q, r = divmod(total * m["pop"], total_pop)
            work.append({"id": m["id"], "cents": q, "rem": r})
        left = total - sum(w["cents"] for w in work)
        order = sorted(range(len(work)), key=lambda i: (-work[i]["rem"], work[i]["id"]))
        for i in order[:left]:
            work[i]["cents"] += 1
        shares = sorted(({"id": w["id"], "cents": w["cents"]} for w in work),
                        key=lambda x: x["id"])
        return {"task_id": tid, "status": "valid", "members": shares,
                "total_cents": total, "allocated_cents": sum(s["cents"] for s in shares),
                "count": len(shares)}

    def fn_render_itc(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("filing_date", "target_date", "bond_base_cents", "bond_bp")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        filed = u.parse_date(d.get("filing_date"))
        target = u.parse_date(d.get("target_date"))
        base = u.int_in(d.get("bond_base_cents"), 0, 10**15)
        bp = u.int_in(d.get("bond_bp"), 0, 10000)
        if None in (filed, target, base, bp) or target < filed:
            return u.inv(tid, "bad_field")
        bond = u.div_he(base * bp, 10000)
        return {"task_id": tid, "status": "valid",
                "notice_date": (filed + datetime.timedelta(days=45)).isoformat(),
                "early_disposition_date": (filed + datetime.timedelta(days=100)).isoformat(),
                "hearing_window_start": (filed + datetime.timedelta(days=150)).isoformat(),
                "hearing_window_end": (filed + datetime.timedelta(days=180)).isoformat(),
                "presidential_review_end": (target + datetime.timedelta(days=60)).isoformat(),
                "bond_cents": bond, "bond_bp": bp}

    def fn_render_leg(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        header = ("bill", "enacted", "sine", "rule")
        if "rows" in d and d.get("rows") is not None:
            src = d.get("rows")
            if not isinstance(src, list) or not src or len(src) > 50:
                return u.inv(tid, "bad_rows")
            mode = "json"
        elif "bill_csv" in d and d.get("bill_csv") is not None:
            raw = d.get("bill_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            src = u.parse_csv(raw, header, max_rows=50)
            if not src:
                return u.inv(tid, "bad_csv")
            mode = "csv"
        else:
            return u.need(tid, ["bill_csv"])
        rules = {"90_sine_die", "jan1", "immediate"}
        out = []
        for item in src:
            if mode == "json":
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                bill = u.str_id(item.get("bill"), 40)
                enacted = u.parse_date(item.get("enacted"))
                sine_raw = item.get("sine")
                rule = item.get("rule")
            else:
                if not isinstance(item, (list, tuple)) or len(item) != 4:
                    return u.inv(tid, "bad_row")
                bill = u.str_id(item[0], 40)
                enacted = u.parse_date(item[1])
                sine_raw = item[2]
                rule = item[3]
            if bill is None or enacted is None or not isinstance(rule, str) or rule not in rules:
                return u.inv(tid, "bad_row")
            if sine_raw is None or sine_raw == "":
                sine = None
            else:
                sine = u.parse_date(sine_raw)
                if sine is None:
                    return u.inv(tid, "bad_date")
            if rule == "immediate":
                eff = enacted
            elif rule == "jan1":
                eff = datetime.date(enacted.year + 1, 1, 1)
            else:
                if sine is None:
                    return u.inv(tid, "bad_date")
                eff = sine + datetime.timedelta(days=90)
            out.append({"bill": bill, "effective": eff.isoformat(), "rule": rule})
        return {"task_id": tid, "status": "valid", "count": len(out),
                "rows": out, "ok": True}

    RENDER_FNS = {
        "leg-hsr-size-of-tx-threshold": fn_render_hsr,
        "leg-hud-fair-housing-affh-csv": fn_render_hud,
        "leg-interlocal-jpa-cost-split": fn_render_jpa,
        "leg-itc-sec337-target-schedule": fn_render_itc,
        "leg-legislative-effective-cal": fn_render_leg,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_lei(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if "as_of" not in d: miss.append("as_of")
        if "entities" not in d: miss.append("entities")
        if miss: return u.need(tid, miss)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None: return u.inv(tid, "bad_date")
        raw = d.get("entities")
        if not isinstance(raw, list): return u.inv(tid, "bad_entities")
        def lei_ok(s):
            if type(s) is not str or len(s) != 20: return False
            out = []
            for i, c in enumerate(s):
                if "0" <= c <= "9": out.append(c)
                elif i < 18 and "A" <= c <= "Z": out.append(str(ord(c) - 55))
                else: return False
            return int("".join(out)) % 97 == 1
        rows = []
        for r in raw:
            if not isinstance(r, dict): return u.inv(tid, "bad_entity")
            lei = r.get("lei"); ren = u.parse_date(r.get("renewal"))
            dp = r.get("dp", ""); up = r.get("up", "")
            if not lei_ok(lei) or ren is None or type(dp) is not str or type(up) is not str:
                return u.inv(tid, "bad_entity")
            if (dp != "" and not lei_ok(dp)) or (up != "" and not lei_ok(up)):
                return u.inv(tid, "bad_entity")
            rows.append((lei, ren, dp, up))
        amap = {x[0]: (x[2], x[3]) for x in rows}
        expired = sum(1 for x in rows if x[1] < as_of)
        perr = 0
        for lei, ren, dp, up in rows:
            if (dp == "") != (up == ""): perr += 1
            elif dp and (dp == lei or up == lei or (dp in amap and amap[dp][1] and amap[dp][1] != up)):
                perr += 1
        return {"task_id": tid, "status": "valid", "expired": expired, "parity_errors": perr}

    def fn_render_gift(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        miss = []
        if "year" not in d: miss.append("year")
        if "regime" not in d: miss.append("regime")
        if miss: return u.need(tid, miss)
        year = u.int_in(d.get("year"), 1900, 2200)
        if year is None: return u.inv(tid, "bad_year")
        regime = d.get("regime")
        if not isinstance(regime, str) or regime not in ("zero", "federal", "state50"):
            return u.inv(tid, "bad_regime")
        if "gifts" in d:
            rr = d.get("gifts")
            if not isinstance(rr, list) or len(rr) > 50: return u.inv(tid, "bad_rows")
            rows = []
            for r in rr:
                if not isinstance(r, dict): return u.inv(tid, "bad_row")
                off = u.str_id(r.get("official"), 80); ev = u.str_id(r.get("event_id"), 80)
                amt = u.int_in(r.get("amount_cents"), 0, 1000000000)
                meal = r.get("meal")
                if off is None or ev is None or amt is None or type(meal) is not bool:
                    return u.inv(tid, "bad_row")
                rows.append((off, ev, amt))
        elif "gifts_csv" in d:
            raw = d.get("gifts_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            tab = u.parse_csv(raw, ("official", "event_id", "amount_cents", "meal"), 50, 0)
            if tab is None: return u.inv(tid, "bad_csv")
            rows = []
            for r in tab:
                if not isinstance(r, list) or len(r) != 4: return u.inv(tid, "bad_row")
                off = u.str_id(r[0], 80); ev = u.str_id(r[1], 80)
                amt = u.csv_int(r[2], 0, 1000000000); meal = u.csv_bool(r[3])
                if off is None or ev is None or amt is None or meal is None:
                    return u.inv(tid, "bad_row")
                rows.append((off, ev, amt))
        else:
            return u.need(tid, ["gifts", "gifts_csv"])
        if regime == "zero": ev_lim, yr_lim = 0, 0
        elif regime == "federal": ev_lim, yr_lim = 2000, 5000
        else: ev_lim, yr_lim = 5000, 5000
        pe = {}; py = {}; tot = 0
        for off, ev, amt in rows:
            pe[(off, ev)] = pe.get((off, ev), 0) + amt
            py[off] = py.get(off, 0) + amt
            tot += amt
        viol = sum(1 for v in pe.values() if v > ev_lim) + sum(1 for v in py.values() if v > yr_lim)
        return {"task_id": tid, "status": "valid", "violations": viol, "total_cents": tot}

    def fn_render_madrid(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        if "as_of" not in d: return u.need(tid, ["as_of"])
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None: return u.inv(tid, "bad_date")
        if "irs" in d:
            rr = d.get("irs")
            if not isinstance(rr, list) or len(rr) > 50: return u.inv(tid, "bad_rows")
            rows = []
            for r in rr:
                if not isinstance(r, dict): return u.inv(tid, "bad_row")
                num = u.str_id(r.get("ir_number"), 80); dt = u.parse_date(r.get("ir_date"))
                cl = u.int_in(r.get("classes"), 1, 45); ac = r.get("active")
                if num is None or dt is None or cl is None or type(ac) is not bool:
                    return u.inv(tid, "bad_row")
                rows.append((num, dt, ac))
        elif "ir_csv" in d:
            raw = d.get("ir_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            tab = u.parse_csv(raw, ("ir_number", "ir_date", "classes", "active"), 50, 0)
            if tab is None: return u.inv(tid, "bad_csv")
            rows = []
            for r in tab:
                if not isinstance(r, list) or len(r) != 4: return u.inv(tid, "bad_row")
                num = u.str_id(r[0], 80); dt = u.parse_date(r[1])
                cl = u.csv_int(r[2], 1, 45); ac = u.csv_bool(r[3])
                if num is None or dt is None or cl is None or ac is None:
                    return u.inv(tid, "bad_row")
                rows.append((num, dt, ac))
        else:
            return u.need(tid, ["ir_csv", "irs"])
        def add_years(dt, n):
            try: return dt.replace(year=dt.year + n)
            except ValueError: return dt.replace(year=dt.year + n, day=28)
        def add_months(dt, n):
            tot = dt.year * 12 + (dt.month - 1) + n
            ny, nm0 = divmod(tot, 12); nm = nm0 + 1; day = dt.day
            if day <= 28: return dt.replace(year=ny, month=nm, day=day)
            while True:
                try: return dt.replace(year=ny, month=nm, day=day)
                except ValueError: day -= 1
        risk = 0
        for num, dt, ac in rows:
            if ac and as_of >= dt and as_of < add_years(dt, 5): risk += 1
        return {"task_id": tid, "status": "valid", "at_risk": risk, "cutoff": add_months(as_of, 3).isoformat()}

    def fn_render_medicaid(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        if "plan" not in d: return u.need(tid, ["plan"])
        plan = d.get("plan")
        if not isinstance(plan, str) or plan not in ("medicaid", "ma"): return u.inv(tid, "bad_plan")
        def parse_ts(s):
            if type(s) is not str or len(s) != 16: return None
            if s[10] != "T" or s[13] != ":": return None
            for i in (11, 12, 14, 15):
                if not ("0" <= s[i] <= "9"): return None
            dt = u.parse_date(s[:10])
            if dt is None: return None
            hh = (ord(s[11]) - 48) * 10 + (ord(s[12]) - 48)
            mm = (ord(s[14]) - 48) * 10 + (ord(s[15]) - 48)
            if hh > 23 or mm > 59: return None
            return dt.toordinal() * 1440 + hh * 60 + mm
        if "requests" in d:
            rr = d.get("requests")
            if not isinstance(rr, list) or len(rr) > 50: return u.inv(tid, "bad_rows")
            rows = []
            for r in rr:
                if not isinstance(r, dict): return u.inv(tid, "bad_row")
                seq = u.int_in(r.get("seq"), 1, 1000000000); urg = r.get("urgent")
                if seq is None or type(urg) is not bool: return u.inv(tid, "bad_row")
                rows.append((seq, urg, r.get("receipt"), r.get("decision")))
        elif "requests_csv" in d:
            raw = d.get("requests_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            tab = u.parse_csv(raw, ("seq", "urgent", "receipt", "decision"), 50, 0)
            if tab is None: return u.inv(tid, "bad_csv")
            rows = []
            for r in tab:
                if not isinstance(r, list) or len(r) != 4: return u.inv(tid, "bad_row")
                seq = u.csv_int(r[0], 1, 1000000000); urg = u.csv_bool(r[1])
                if seq is None or urg is None: return u.inv(tid, "bad_row")
                rows.append((seq, urg, r[2], r[3]))
        else:
            return u.need(tid, ["requests", "requests_csv"])
        seen = set(); late = 0; total = 0
        for seq, urg, rec, dec in rows:
            if seq in seen: return u.inv(tid, "dup_id")
            seen.add(seq)
            a = parse_ts(rec); b = parse_ts(dec)
            if a is None or b is None: return u.inv(tid, "bad_row")
            if b < a: return u.inv(tid, "bad_order")
            limit = 4320 if urg else 10080
            if b - a > limit: late += 1
            total += 1
        return {"task_id": tid, "status": "valid", "late": late, "total": total}

    def fn_render_muni(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_payload")
        miss = []
        for k in ("bond_id", "issue_date", "bond_bps"):
            if k not in d: miss.append(k)
        if miss: return u.need(tid, miss)
        bond = u.str_id(d.get("bond_id"), 80); issue = u.parse_date(d.get("issue_date"))
        bps = u.int_in(d.get("bond_bps"), 0, 100000)
        if bond is None: return u.inv(tid, "bad_bond")
        if issue is None: return u.inv(tid, "bad_date")
        if bps is None: return u.inv(tid, "bad_bps")
        if "periods" in d:
            rr = d.get("periods")
            if not isinstance(rr, list) or len(rr) > 50: return u.inv(tid, "bad_rows")
            rows = []
            for r in rr:
                if not isinstance(r, dict): return u.inv(tid, "bad_row")
                per = u.int_in(r.get("period"), 1, 60)
                pc = u.int_in(r.get("proceeds_cents"), 0, 1000000000000000)
                ib = u.int_in(r.get("invest_bps"), 0, 100000)
                days = u.int_in(r.get("days"), 1, 10000)
                if per is None or pc is None or ib is None or days is None:
                    return u.inv(tid, "bad_row")
                rows.append((per, pc, ib, days))
        elif "periods_csv" in d:
            raw = d.get("periods_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            tab = u.parse_csv(raw, ("period", "proceeds_cents", "invest_bps", "days"), 50, 0)
            if tab is None: return u.inv(tid, "bad_csv")
            rows = []
            for r in tab:
                if not isinstance(r, list) or len(r) != 4: return u.inv(tid, "bad_row")
                per = u.csv_int(r[0], 1, 60); pc = u.csv_int(r[1], 0, 1000000000000000)
                ib = u.csv_int(r[2], 0, 100000); days = u.csv_int(r[3], 1, 10000)
                if per is None or pc is None or ib is None or days is None:
                    return u.inv(tid, "bad_row")
                rows.append((per, pc, ib, days))
        else:
            return u.need(tid, ["periods", "periods_csv"])
        rebate = 0
        for per, pc, ib, days in rows:
            bond_earn = u.div_he(pc * bps * days, 10000 * 365)
            inv_earn = u.div_he(pc * ib * days, 10000 * 365)
            if inv_earn > bond_earn: rebate += inv_earn - bond_earn
        def add_years(dt, n):
            try: return dt.replace(year=dt.year + n)
            except ValueError: return dt.replace(year=dt.year + n, day=28)
        return {"task_id": tid, "status": "valid", "rebate_cents": rebate, "due_date": add_years(issue, 5).isoformat()}

    RENDER_FNS = {
        "leg-lei-gleif-level2-audit": fn_render_lei,
        "leg-lobbyist-gift-threshold": fn_render_gift,
        "leg-madrid-mm2-central-attack": fn_render_madrid,
        "leg-medicaid-cms-prior-auth": fn_render_medicaid,
        "leg-muni-bond-arbitrage-rebate": fn_render_muni,
    }
    return RENDER_FNS


def _init_b3():
    def fn_r_fines(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        asof_raw = d.get("as_of_date")
        raw = d.get("violations_csv")
        rows = d.get("violations")
        ad = u.parse_date(asof_raw)
        if ad is None:
            return u.inv(tid, "invalid_input")
        hdr = ("violation_id", "service_date", "cure_days", "daily_fine_cents", "cured_date")
        if raw is not None:
            tbl = u.parse_csv(raw, hdr, 50)
            if tbl is None:
                return u.inv(tid, "invalid_input")
        elif isinstance(rows, (list, tuple)):
            if len(rows) > 50:
                return u.inv(tid, "invalid_input")
            tbl = []
            for r in rows:
                if isinstance(r, dict):
                    vals = [r.get(k, "") for k in hdr]
                elif isinstance(r, (list, tuple)) and len(r) == len(hdr):
                    vals = list(r)
                else:
                    return u.inv(tid, "invalid_input")
                cells = []
                for v in vals:
                    if isinstance(v, bool):
                        v = "true" if v else "false"
                    elif v is None:
                        v = ""
                    if not isinstance(v, (str, int)):
                        return u.inv(tid, "invalid_input")
                    cells.append(str(v))
                tbl.append(cells)
        else:
            return u.inv(tid, "invalid_input")
        if not tbl:
            return u.inv(tid, "invalid_input")
        tot = 0
        tdays = 0
        lines = []
        for r in tbl:
            if not isinstance(r, (list, tuple)) or len(r) != len(hdr):
                return u.inv(tid, "invalid_input")
            vid = u.str_id(r[0])
            sd = u.parse_date(r[1])
            cdays = u.csv_int(r[2], 0, 3650)
            fine = u.csv_int(r[3], 0, 100000000)
            cr = r[4]
            if vid is None or sd is None or cdays is None or fine is None:
                return u.inv(tid, "invalid_input")
            end = ad
            if cr not in (None, ""):
                ced = u.parse_date(cr)
                if ced is None:
                    return u.inv(tid, "invalid_input")
                if ced < end:
                    end = ced
            exp = sd.fromordinal(sd.toordinal() + cdays)
            nd = 0 if end <= exp else (end - exp).days
            amt = nd * fine
            tot += amt
            tdays += nd
            lines.append({"violation_id": vid, "cure_expiry": exp.isoformat(), "uncured_days": nd, "fine_cents": amt})
        return {"task_id": tid, "status": "valid", "as_of_date": ad.isoformat(), "total_lien_cents": tot, "uncured_days": tdays, "violations": lines}

    def fn_r_speedy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        asof_raw = d.get("as_of_date")
        raw = d.get("docket_csv")
        rows = d.get("docket")
        ad = u.parse_date(asof_raw)
        if ad is None:
            return u.inv(tid, "invalid_input")
        hdr = ("case_id", "arrest_date", "continuance_days", "defense_tolled", "cutoff_days")
        if raw is not None:
            tbl = u.parse_csv(raw, hdr, 50)
            if tbl is None:
                return u.inv(tid, "invalid_input")
        elif isinstance(rows, (list, tuple)):
            if len(rows) > 50:
                return u.inv(tid, "invalid_input")
            tbl = []
            for r in rows:
                if isinstance(r, dict):
                    vals = [r.get(k, "") for k in hdr]
                elif isinstance(r, (list, tuple)) and len(r) == len(hdr):
                    vals = list(r)
                else:
                    return u.inv(tid, "invalid_input")
                cells = []
                for v in vals:
                    if isinstance(v, bool):
                        v = "true" if v else "false"
                    elif v is None:
                        v = ""
                    if not isinstance(v, (str, int)):
                        return u.inv(tid, "invalid_input")
                    cells.append(str(v))
                tbl.append(cells)
        else:
            return u.inv(tid, "invalid_input")
        if not tbl:
            return u.inv(tid, "invalid_input")
        cases = []
        dcnt = 0
        for r in tbl:
            if not isinstance(r, (list, tuple)) or len(r) != len(hdr):
                return u.inv(tid, "invalid_input")
            cid = u.str_id(r[0])
            adt = u.parse_date(r[1])
            cont = u.csv_int(r[2], 0, 3650)
            toll = u.csv_bool(r[3])
            cut = u.csv_int(r[4], 1, 365)
            if cid is None or adt is None or cont is None or toll is None or cut is None:
                return u.inv(tid, "invalid_input")
            raw_days = (ad - adt).days if ad > adt else 0
            counted = raw_days - (cont if toll else 0)
            if counted < 0:
                counted = 0
            dis = counted >= cut
            if dis:
                dcnt += 1
            cases.append({"case_id": cid, "countable_days": counted, "cutoff_days": cut, "dismiss": dis})
        return {"task_id": tid, "status": "valid", "as_of_date": ad.isoformat(), "dismissed_count": dcnt, "cases": cases}

    def fn_r_payoff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        close_raw = d.get("closing_date")
        raw = d.get("balances_csv")
        rows = d.get("balances")
        cd = u.parse_date(close_raw)
        if cd is None:
            return u.inv(tid, "invalid_input")
        hdr = ("account_id", "principal_cents", "assessment_cents", "penalty_cents", "annual_rate_bps", "accrual_start_date")
        if raw is not None:
            tbl = u.parse_csv(raw, hdr, 50)
            if tbl is None:
                return u.inv(tid, "invalid_input")
        elif isinstance(rows, (list, tuple)):
            if len(rows) > 50:
                return u.inv(tid, "invalid_input")
            tbl = []
            for r in rows:
                if isinstance(r, dict):
                    vals = [r.get(k, "") for k in hdr]
                elif isinstance(r, (list, tuple)) and len(r) == len(hdr):
                    vals = list(r)
                else:
                    return u.inv(tid, "invalid_input")
                cells = []
                for v in vals:
                    if isinstance(v, bool):
                        v = "true" if v else "false"
                    elif v is None:
                        v = ""
                    if not isinstance(v, (str, int)):
                        return u.inv(tid, "invalid_input")
                    cells.append(str(v))
                tbl.append(cells)
        else:
            return u.inv(tid, "invalid_input")
        if not tbl:
            return u.inv(tid, "invalid_input")
        tot = 0
        lines = []
        for r in tbl:
            if not isinstance(r, (list, tuple)) or len(r) != len(hdr):
                return u.inv(tid, "invalid_input")
            aid = u.str_id(r[0])
            pr = u.csv_int(r[1], 0, 1000000000000)
            ass = u.csv_int(r[2], 0, 1000000000000)
            pen = u.csv_int(r[3], 0, 1000000000000)
            rate = u.csv_int(r[4], 0, 100000)
            st = u.parse_date(r[5])
            if aid is None or pr is None or ass is None or pen is None or rate is None or st is None:
                return u.inv(tid, "invalid_input")
            days = (cd - st).days if cd > st else 0
            base = pr + ass
            intr = u.div_he(base * rate * days, 365 * 10000)
            line_tot = base + pen + intr
            tot += line_tot
            lines.append({"account_id": aid, "interest_cents": intr, "total_cents": line_tot})
        return {"task_id": tid, "status": "valid", "closing_date": cd.isoformat(), "total_payoff_cents": tot, "lines": lines}

    def fn_r_protest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        nid_raw = d.get("notice_id")
        p_raw = d.get("posted_date")
        days_raw = d.get("protest_days")
        stay_raw = d.get("stay_automatic")
        nid = u.str_id(nid_raw)
        pd = u.parse_date(p_raw)
        if isinstance(days_raw, bool):
            pdays = None
        else:
            pdays = u.int_in(days_raw, 0, 30)
        if pdays is not None and pdays not in (5, 7, 10):
            pdays = None
        if isinstance(stay_raw, bool):
            stay = stay_raw
        elif isinstance(stay_raw, str):
            stay = u.csv_bool(stay_raw)
        else:
            stay = None
        if nid is None or pd is None or pdays is None or stay is None:
            return u.inv(tid, "invalid_input")
        cut = pd.fromordinal(pd.toordinal() + pdays)
        cut_s = cut.isoformat()
        status = "stayed" if stay else "active"
        ics = "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:" + nid + "\r\nDTSTART;VALUE=DATE:" + cut_s.replace("-", "") + "\r\nSUMMARY:Protest deadline " + nid + "\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        return {"task_id": tid, "status": "valid", "notice_id": nid, "cutoff_date": cut_s, "stay_automatic": stay, "award_status": status, "ics": ics}

    def fn_r_tif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        debt_raw = d.get("annual_debt_service_cents")
        floor_raw = d.get("covenant_floor_bps")
        raw = d.get("districts_csv")
        rows = d.get("districts")
        debt = u.int_in(debt_raw, 1, 100000000000000)
        floor = u.int_in(floor_raw, 0, 1000000)
        if debt is None or floor is None:
            return u.inv(tid, "invalid_input")
        hdr = ("district_id", "base_eav_cents", "current_eav_cents", "incremental_receipts_cents")
        if raw is not None:
            tbl = u.parse_csv(raw, hdr, 50)
            if tbl is None:
                return u.inv(tid, "invalid_input")
        elif isinstance(rows, (list, tuple)):
            if len(rows) > 50:
                return u.inv(tid, "invalid_input")
            tbl = []
            for r in rows:
                if isinstance(r, dict):
                    vals = [r.get(k, "") for k in hdr]
                elif isinstance(r, (list, tuple)) and len(r) == len(hdr):
                    vals = list(r)
                else:
                    return u.inv(tid, "invalid_input")
                cells = []
                for v in vals:
                    if isinstance(v, bool):
                        v = "true" if v else "false"
                    elif v is None:
                        v = ""
                    if not isinstance(v, (str, int)):
                        return u.inv(tid, "invalid_input")
                    cells.append(str(v))
                tbl.append(cells)
        else:
            return u.inv(tid, "invalid_input")
        if not tbl:
            return u.inv(tid, "invalid_input")
        inc_tot = 0
        pledged = 0
        for r in tbl:
            if not isinstance(r, (list, tuple)) or len(r) != len(hdr):
                return u.inv(tid, "invalid_input")
            did = u.str_id(r[0])
            base = u.csv_int(r[1], 0, 100000000000000)
            cur = u.csv_int(r[2], 0, 100000000000000)
            rec = u.csv_int(r[3], 0, 100000000000000)
            if did is None or base is None or cur is None or rec is None:
                return u.inv(tid, "invalid_input")
            if cur > base:
                inc_tot += cur - base
            pledged += rec
        dscr = u.div_he(pledged * 10000, debt)
        meets = pledged * 10000 >= floor * debt
        return {"task_id": tid, "status": "valid", "incremental_eav_total": inc_tot, "pledged_increment_cents": pledged, "dscr_bps": dscr, "meets_covenant": meets}

    RENDER_FNS = {
        "leg-muni-code-violation-fines": fn_r_fines,
        "leg-muni-court-speedy-trial": fn_r_speedy,
        "leg-muni-lien-payoff-cert": fn_r_payoff,
        "leg-muni-procurement-protest": fn_r_protest,
        "leg-muni-tif-coverage-ratio": fn_r_tif,
    }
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
