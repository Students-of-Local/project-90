#!/usr/bin/env python3
"""Deterministic renderer for rental-cap-rate-calc."""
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
  "cx-hw-saas-quote-tax-split": "cx-hw-saas-quote-tax-split",
  "cx-hybrid-new-renew-comm-split": "cx-hybrid-new-renew-comm-split",
  "cx-icp-fit-score-calc": "cx-icp-fit-score-calc",
  "cx-inbox-warmup-bounce-guard": "cx-inbox-warmup-bounce-guard",
  "cx-opp-close-date-slip-audit": "cx-opp-close-date-slip-audit",
  "cx-partner-mdf-claim-audit": "cx-partner-mdf-claim-audit",
  "cx-partner-revshare-cap-tie": "cx-partner-revshare-cap-tie",
  "cx-partner-tier-matrix-check": "cx-partner-tier-matrix-check",
  "cx-partner-withholding-tax": "cx-partner-withholding-tax",
  "cx-payment-terms-approval-gate": "cx-payment-terms-approval-gate",
  "mfg-iata-dgd-qvalue-math": "mfg-iata-dgd-qvalue-math",
  "mfg-iata-lithium-pi965-audit": "mfg-iata-lithium-pi965-audit",
  "mfg-ibc-tank-hydrotest-expiry": "mfg-ibc-tank-hydrotest-expiry",
  "mfg-imdg-container-segregate": "mfg-imdg-container-segregate",
  "mfg-incoterms-cost-risk-split": "mfg-incoterms-cost-risk-split",
  "rental-cap-rate-calc": "rental-cap-rate-calc",
  "security-deposit-ledger": "security-deposit-ledger",
  "short-term-occupancy-calendar": "short-term-occupancy-calendar"
}
REQ_FIELDS = {
  "cx-hw-saas-quote-tax-split": [
    "state",
    "tax_bps",
    "lines"
  ],
  "cx-hybrid-new-renew-comm-split": [
    "base_renewal_cents",
    "expansion_cents",
    "renew_rate_bps",
    "new_rate_bps"
  ],
  "cx-icp-fit-score-calc": [
    "w_head",
    "w_naics",
    "w_geo",
    "w_stack"
  ],
  "cx-inbox-warmup-bounce-guard": [
    "org_domain"
  ],
  "cx-opp-close-date-slip-audit": [
    "review_date"
  ],
  "cx-partner-mdf-claim-audit": [
    "partner_id",
    "budget_cents",
    "approved_ids",
    "claims"
  ],
  "cx-partner-revshare-cap-tie": [
    "p",
    "rev",
    "ytd_rev",
    "ytd_paid",
    "cap",
    "floor",
    "tiers"
  ],
  "cx-partner-tier-matrix-check": [
    "p",
    "kind",
    "exp",
    "rates",
    "sched"
  ],
  "cx-partner-withholding-tax": [
    "p",
    "gross",
    "treaty_bps",
    "w8"
  ],
  "cx-payment-terms-approval-gate": [
    "q",
    "acv",
    "net_days",
    "freq"
  ],
  "mfg-iata-dgd-qvalue-math": [
    "items"
  ],
  "mfg-iata-lithium-pi965-audit": [
    "un",
    "wh",
    "cell_wh",
    "net_g"
  ],
  "mfg-ibc-tank-hydrotest-expiry": [
    "as_of"
  ],
  "mfg-imdg-container-segregate": [
    "classes"
  ],
  "mfg-incoterms-cost-risk-split": [
    "incoterm",
    "items"
  ],
  "rental-cap-rate-calc": [
    "purchase_price",
    "monthly_rent",
    "vacancy_bp",
    "annual_opex",
    "loan_amount",
    "interest_bp",
    "cash_invested"
  ],
  "security-deposit-ledger": [
    "deposit_cents",
    "interest_cents",
    "move_out_date",
    "deadline_days",
    "deductions"
  ],
  "short-term-occupancy-calendar": [
    "month",
    "rs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-hw-saas-quote-tax-split": [
    "lines",
    "state",
    "tax_bps"
  ],
  "cx-hybrid-new-renew-comm-split": [
    "base_renewal_cents",
    "expansion_cents",
    "new_rate_bps",
    "renew_rate_bps"
  ],
  "cx-icp-fit-score-calc": [
    "accounts",
    "accounts_csv",
    "w_geo",
    "w_head",
    "w_naics",
    "w_stack"
  ],
  "cx-inbox-warmup-bounce-guard": [
    "org_domain",
    "senders",
    "senders_csv"
  ],
  "cx-opp-close-date-slip-audit": [
    "events",
    "events_csv",
    "review_date"
  ],
  "cx-partner-mdf-claim-audit": [
    "approved_ids",
    "budget_cents",
    "claims",
    "claims_csv",
    "partner_id"
  ],
  "cx-partner-revshare-cap-tie": [
    "cap",
    "floor",
    "p",
    "rev",
    "tiers",
    "ytd_paid",
    "ytd_rev"
  ],
  "cx-partner-tier-matrix-check": [
    "exp",
    "kind",
    "p",
    "rates",
    "sched"
  ],
  "cx-partner-withholding-tax": [
    "gross",
    "p",
    "treaty_bps",
    "w8"
  ],
  "cx-payment-terms-approval-gate": [
    "acv",
    "freq",
    "net_days",
    "q"
  ],
  "mfg-iata-dgd-qvalue-math": [
    "items"
  ],
  "mfg-iata-lithium-pi965-audit": [
    "cell_wh",
    "net_g",
    "un",
    "wh"
  ],
  "mfg-ibc-tank-hydrotest-expiry": [
    "as_of",
    "vessels",
    "vessels_csv"
  ],
  "mfg-imdg-container-segregate": [
    "classes"
  ],
  "mfg-incoterms-cost-risk-split": [
    "incoterm",
    "items"
  ],
  "rental-cap-rate-calc": [
    "annual_opex",
    "cash_invested",
    "interest_bp",
    "loan_amount",
    "monthly_rent",
    "purchase_price",
    "vacancy_bp"
  ],
  "security-deposit-ledger": [
    "deadline_days",
    "deductions",
    "deposit_cents",
    "interest_cents",
    "move_out_date"
  ],
  "short-term-occupancy-calendar": [
    "month",
    "rs"
  ]
}.items()}
CSV_MODES = {
  "cx-icp-fit-score-calc": [
    "accounts",
    "accounts_csv"
  ],
  "cx-inbox-warmup-bounce-guard": [
    "senders",
    "senders_csv"
  ],
  "cx-opp-close-date-slip-audit": [
    "events",
    "events_csv"
  ],
  "cx-partner-mdf-claim-audit": [
    "claims",
    "claims_csv"
  ],
  "mfg-ibc-tank-hydrotest-expiry": [
    "vessels",
    "vessels_csv"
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
        return _check_envelope(tid, {})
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
    def fn_render_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("purchase_price", "monthly_rent", "vacancy_bp", "annual_opex", "loan_amount", "interest_bp", "cash_invested")
        missing = sorted(k for k in req if k not in d)
        if missing:
            return u.need(tid, missing)
        pp = u.int_in(d.get("purchase_price"), 1, 10**12)
        if pp is None:
            return u.inv(tid, "bad_purchase_price")
        mr = u.int_in(d.get("monthly_rent"), 0, 10**11)
        if mr is None:
            return u.inv(tid, "bad_monthly_rent")
        vb = u.int_in(d.get("vacancy_bp"), 0, 10000)
        if vb is None:
            return u.inv(tid, "bad_vacancy_bp")
        ao = u.int_in(d.get("annual_opex"), 0, 10**12)
        if ao is None:
            return u.inv(tid, "bad_annual_opex")
        la = u.int_in(d.get("loan_amount"), 0, 10**12)
        if la is None:
            return u.inv(tid, "bad_loan_amount")
        ib = u.int_in(d.get("interest_bp"), 0, 10000)
        if ib is None:
            return u.inv(tid, "bad_interest_bp")
        ci = u.int_in(d.get("cash_invested"), 1, 10**12)
        if ci is None:
            return u.inv(tid, "bad_cash_invested")
        gross = mr * 12
        vac = u.div_he(gross * vb, 10000)
        egi = gross - vac
        noi = egi - ao
        cap = u.div_he(noi * 10000, pp)
        ads = u.div_he(la * ib, 10000)
        dscr = u.div_he(noi * 10000, ads) if ads > 0 else 0
        cf = noi - ads
        coc = u.div_he(cf * 10000, ci)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_annual_rent": gross,
            "vacancy_allowance": vac,
            "effective_gross_income": egi,
            "noi": noi,
            "cap_rate_bp": cap,
            "annual_debt_service": ads,
            "dscr_bp": dscr,
            "cash_flow": cf,
            "cash_on_cash_bp": coc,
        }

    def fn_render_deposit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("deposit_cents", "interest_cents", "move_out_date", "deadline_days", "deductions")
        missing = sorted(k for k in req if k not in d)
        if missing:
            return u.need(tid, missing)
        dep = u.int_in(d.get("deposit_cents"), 0, 10**12)
        if dep is None:
            return u.inv(tid, "bad_deposit")
        intr = u.int_in(d.get("interest_cents"), 0, 10**12)
        if intr is None:
            return u.inv(tid, "bad_interest")
        out = u.parse_date(d.get("move_out_date"))
        if out is None:
            return u.inv(tid, "bad_move_out_date")
        days = u.int_in(d.get("deadline_days"), 1, 365)
        if days is None:
            return u.inv(tid, "bad_deadline_days")
        deds = d.get("deductions")
        if not isinstance(deds, list) or len(deds) > 50:
            return u.inv(tid, "bad_deductions")
        total = 0
        for item in deds:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_deductions")
            label = u.str_id(item.get("label"))
            cents = u.int_in(item.get("cents"), 0, 10**12)
            if label is None or cents is None:
                return u.inv(tid, "bad_deductions")
            total += cents
        from datetime import timedelta
        deadline = (out + timedelta(days=days)).isoformat()
        net = dep + intr - total
        refund = net if net >= 0 else 0
        balance = -net if net < 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "total_deductions_cents": total,
            "refund_due_cents": refund,
            "balance_due_cents": balance,
            "deadline_date": deadline,
        }

    def fn_render_occupancy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("month", "rs")
        missing = sorted(k for k in req if k not in d)
        if missing:
            return u.need(tid, missing)
        m = d.get("month")
        if not isinstance(m, str) or len(m) != 7 or m[4] != "-" or not all(c in "0123456789" for c in m[:4] + m[5:]):
            return u.inv(tid, "bad_month")
        year = int(m[:4])
        mon = int(m[5:])
        if year < 1900 or year > 2100 or mon < 1 or mon > 12:
            return u.inv(tid, "bad_month")
        rs = d.get("rs")
        if not isinstance(rs, list) or len(rs) > 50:
            return u.inv(tid, "bad_reservations")
        entries = []
        for item in rs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_reservation")
            rid = u.str_id(item.get("id"))
            ch = item.get("ch")
            if not isinstance(ch, str) or ch not in ("airbnb", "vrbo", "direct"):
                return u.inv(tid, "bad_reservation")
            ci = u.parse_date(item.get("ci"))
            co = u.parse_date(item.get("co"))
            rate = u.int_in(item.get("rate"), 0, 10**9)
            if rid is None or ci is None or co is None or rate is None or ci >= co:
                return u.inv(tid, "bad_reservation")
            entries.append((rid, ci, co, rate, ch))
        entries.sort(key=lambda e: (e[1], e[2], e[0], e[4]))
        max_end = None
        for e in entries:
            if max_end is not None and e[1] < max_end:
                return u.inv(tid, "double_booked")
            max_end = e[2] if max_end is None or e[2] > max_end else max_end
        from datetime import date
        start = date(year, mon, 1)
        end = date(year + 1, 1, 1) if mon == 12 else date(year, mon + 1, 1)
        total_days = (end - start).days
        occupied = 0
        revenue = 0
        for e in entries:
            a = e[1] if e[1] > start else start
            b = e[2] if e[2] < end else end
            if b > a:
                n = (b - a).days
                occupied += n
                revenue += n * e[3]
        occ_bp = u.div_he(occupied * 10000, total_days)
        adr = u.div_he(revenue, occupied) if occupied > 0 else 0
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//blitz-factory//occupancy-calendar//EN"]
        for e in entries:
            s = f"{e[1].year:04d}{e[1].month:02d}{e[1].day:02d}"
            t = f"{e[2].year:04d}{e[2].month:02d}{e[2].day:02d}"
            lines.extend([
                "BEGIN:VEVENT",
                f"UID:{e[0]}-{e[4]}@blitz",
                f"DTSTART;VALUE=DATE:{s}",
                f"DTEND;VALUE=DATE:{t}",
                f"SUMMARY:{e[4]}",
                "END:VEVENT",
            ])
        lines.append("END:VCALENDAR")
        ics = "\r\n".join(lines) + "\r\n"
        return {
            "task_id": tid,
            "status": "valid",
            "occupied_nights": occupied,
            "nights_in_month": total_days,
            "occupancy_bp": occ_bp,
            "revenue_cents": revenue,
            "adr_cents": adr,
            "ics": ics,
        }

    RENDER_FNS = {
        "rental-cap-rate-calc": fn_render_cap,
        "security-deposit-ledger": fn_render_deposit,
        "short-term-occupancy-calendar": fn_render_occupancy,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_quote(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        req = ("state", "tax_bps", "lines")
        for k in d:
            if k not in req:
                return u.inv(tid, "unexpected_field")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        st = u.str_id(d.get("state"))
        bp = u.int_in(d.get("tax_bps"), 0, 5000)
        ls = d.get("lines")
        if st not in ("TX", "CA", "NY", "FL"):
            return u.inv(tid, "bad_state")
        if bp is None:
            return u.inv(tid, "bad_tax_bps")
        if not isinstance(ls, list) or len(ls) < 1 or len(ls) > 50:
            return u.inv(tid, "bad_lines")
        hw = 0
        sa = 0
        ps = 0
        for x in ls:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_line")
            for k in x:
                if k not in ("kind", "cents"):
                    return u.inv(tid, "bad_line")
            kd = u.str_id(x.get("kind"))
            ct = u.int_in(x.get("cents"), 0, 10 ** 15)
            if kd not in ("hw", "saas", "ps") or ct is None:
                return u.inv(tid, "bad_line")
            if kd == "hw":
                hw += ct
            elif kd == "saas":
                sa += ct
            else:
                ps += ct
        rules = {"TX": (1, 1, 0), "CA": (1, 0, 0), "NY": (1, 1, 1), "FL": (1, 1, 0)}
        r = rules[st]
        taxable = hw * r[0] + sa * r[1] + ps * r[2]
        tax = u.div_he(taxable * bp, 10000)
        allc = hw + sa + ps
        return {"task_id": tid, "status": "valid", "hardware_cents": hw, "saas_cents": sa, "services_cents": ps, "taxable_cents": taxable, "exempt_cents": allc - taxable, "tax_cents": tax, "grand_total_cents": allc + tax}

    def fn_render_comm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        req = ("base_renewal_cents", "expansion_cents", "renew_rate_bps", "new_rate_bps")
        for k in d:
            if k not in req:
                return u.inv(tid, "unexpected_field")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        base = u.int_in(d.get("base_renewal_cents"), 0, 10 ** 15)
        exp = u.int_in(d.get("expansion_cents"), 0, 10 ** 15)
        if base is None or exp is None:
            return u.inv(tid, "bad_arr")
        rr = u.int_in(d.get("renew_rate_bps"), 0, 10000)
        nr = u.int_in(d.get("new_rate_bps"), 0, 10000)
        if rr is None or nr is None:
            return u.inv(tid, "bad_rate")
        rc = u.div_he(base * rr, 10000)
        nc = u.div_he(exp * nr, 10000)
        return {"task_id": tid, "status": "valid", "renewal_arr_cents": base, "net_new_arr_cents": exp, "renewal_comm_cents": rc, "net_new_comm_cents": nc, "total_comm_cents": rc + nc}

    def fn_render_icp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        allowed = ("w_head", "w_naics", "w_geo", "w_stack", "accounts", "accounts_csv")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unexpected_field")
        req = ("w_head", "w_naics", "w_geo", "w_stack")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        wh = u.int_in(d.get("w_head"), 0, 100)
        wn = u.int_in(d.get("w_naics"), 0, 100)
        wg = u.int_in(d.get("w_geo"), 0, 100)
        ws = u.int_in(d.get("w_stack"), 0, 100)
        if wh is None or wn is None or wg is None or ws is None:
            return u.inv(tid, "bad_weights")
        if wh + wn + wg + ws != 100:
            return u.inv(tid, "bad_weights")
        has_j = "accounts" in d and d["accounts"] is not None
        has_c = "accounts_csv" in d and d["accounts_csv"] is not None
        if has_j and has_c:
            return u.inv(tid, "both_sources")
        if not has_j and not has_c:
            return u.need(tid, ["accounts", "accounts_csv"])
        geos = ("US", "CA", "GB", "DE", "AU", "FR", "other")
        stacks = ("cloud", "hybrid", "none")
        parsed = []
        if has_j:
            rows = d["accounts"]
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_accounts")
            for x in rows:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_account")
                for k in x:
                    if k not in ("headcount", "naics", "geo", "stack"):
                        return u.inv(tid, "bad_account")
                a = u.int_in(x.get("headcount"), 0, 10000000)
                b = u.int_in(x.get("naics"), 0, 999999)
                g = u.str_id(x.get("geo"))
                s = u.str_id(x.get("stack"))
                if a is None or b is None or g not in geos or s not in stacks:
                    return u.inv(tid, "bad_account")
                parsed.append((a, b, g, s))
        else:
            rows = u.parse_csv(d.get("accounts_csv"), ("headcount", "naics", "geo", "stack"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            if len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_accounts")
            for r in rows:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_account")
                a = u.csv_int(r[0], 0, 10000000)
                b = u.csv_int(r[1], 0, 999999)
                g = u.str_id(r[2])
                s = u.str_id(r[3])
                if a is None or b is None or g not in geos or s not in stacks:
                    return u.inv(tid, "bad_account")
                parsed.append((a, b, g, s))
        results = []
        for a, b, g, s in parsed:
            hp = 100 if a >= 1000 else (70 if a >= 200 else (40 if a >= 50 else 10))
            prefix = b
            while prefix >= 100:
                prefix //= 100
            np = 100 if prefix in (51, 54, 33) else (60 if prefix in (31, 42) else 30)
            gp = 100 if g in ("US", "CA", "GB") else (60 if g in ("DE", "AU", "FR") else 30)
            sp = 100 if s == "cloud" else (60 if s == "hybrid" else 0)
            score = u.div_he(hp * wh + np * wn + gp * wg + sp * ws, 100)
            tier = "A" if score >= 80 else ("B" if score >= 60 else ("C" if score >= 40 else "D"))
            results.append({"score": score, "tier": tier})
        return {"task_id": tid, "status": "valid", "results": results}

    def fn_render_bounce(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        allowed = ("org_domain", "senders", "senders_csv")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unexpected_field")
        req = ("org_domain",)
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        org = u.str_id(d.get("org_domain"))
        if org is None:
            return u.inv(tid, "bad_org")
        has_j = "senders" in d and d["senders"] is not None
        has_c = "senders_csv" in d and d["senders_csv"] is not None
        if has_j and has_c:
            return u.inv(tid, "both_sources")
        if not has_j and not has_c:
            return u.need(tid, ["senders", "senders_csv"])
        parsed = []
        if has_j:
            rows = d["senders"]
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 100:
                return u.inv(tid, "bad_senders")
            for x in rows:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_row")
                for k in x:
                    if k not in ("inbox", "sent", "bounced", "warmup_day"):
                        return u.inv(tid, "bad_row")
                ib = u.str_id(x.get("inbox"))
                se = u.int_in(x.get("sent"), 0, 1000000)
                bo = u.int_in(x.get("bounced"), 0, 1000000)
                wd = u.int_in(x.get("warmup_day"), 0, 60)
                if ib is None or se is None or bo is None or wd is None:
                    return u.inv(tid, "bad_row")
                if bo > se:
                    return u.inv(tid, "bad_bounce")
                parsed.append((ib, se, bo, wd))
        else:
            rows = u.parse_csv(d.get("senders_csv"), ("inbox", "sent", "bounced", "warmup_day"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            if len(rows) < 1 or len(rows) > 100:
                return u.inv(tid, "bad_senders")
            for r in rows:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_row")
                ib = u.str_id(r[0])
                se = u.csv_int(r[1], 0, 1000000)
                bo = u.csv_int(r[2], 0, 1000000)
                wd = u.csv_int(r[3], 0, 60)
                if ib is None or se is None or bo is None or wd is None:
                    return u.inv(tid, "bad_row")
                if bo > se:
                    return u.inv(tid, "bad_bounce")
                parsed.append((ib, se, bo, wd))
        totals = {}
        cap_violations = 0
        for ib, se, bo, wd in parsed:
            cap = 30 + 10 * wd
            if cap > 200:
                cap = 200
            if se > cap:
                cap_violations += 1
            if ib in totals:
                totals[ib][0] += se
                totals[ib][1] += bo
            else:
                totals[ib] = [se, bo]
        alerts = 0
        max_bps = 0
        for ib in totals:
            se, bo = totals[ib]
            if se > 0:
                bps = u.div_he(bo * 10000, se)
                if bps > max_bps:
                    max_bps = bps
                if bo * 50 > se:
                    alerts += 1
        return {"task_id": tid, "status": "valid", "inboxes": len(totals), "cap_violations": cap_violations, "bounce_alerts": alerts, "max_bounce_bps": max_bps}

    def fn_render_slip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        allowed = ("review_date", "events", "events_csv")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unexpected_field")
        miss = [f for f in ("review_date",) if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        rd = u.parse_date(d.get("review_date"))
        if rd is None:
            return u.inv(tid, "bad_date")
        has_j = "events" in d and d["events"] is not None
        has_c = "events_csv" in d and d["events_csv"] is not None
        if has_j and has_c:
            return u.inv(tid, "both_sources")
        if not has_j and not has_c:
            return u.need(tid, ["events", "events_csv"])
        forecasts = ("Commit", "Best-Case", "Pipeline", "Closed")
        parsed = []
        if has_j:
            rows = d["events"]
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_events")
            for x in rows:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_event")
                for k in x:
                    if k not in ("opp_id", "old_close", "new_close", "forecast", "is_open"):
                        return u.inv(tid, "bad_event")
                ib = u.str_id(x.get("opp_id"))
                oc = u.parse_date(x.get("old_close"))
                nc = u.parse_date(x.get("new_close"))
                fc = u.str_id(x.get("forecast"))
                op = x.get("is_open")
                if not isinstance(op, bool):
                    return u.inv(tid, "bad_event")
                if ib is None or oc is None or nc is None:
                    return u.inv(tid, "bad_event")
                if fc not in forecasts:
                    return u.inv(tid, "bad_forecast")
                parsed.append((ib, oc, nc, fc, op))
        else:
            rows = u.parse_csv(d.get("events_csv"), ("opp_id", "old_close", "new_close", "forecast", "is_open"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            if len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_events")
            for r in rows:
                if not isinstance(r, list) or len(r) != 5:
                    return u.inv(tid, "bad_event")
                ib = u.str_id(r[0])
                oc = u.parse_date(r[1])
                nc = u.parse_date(r[2])
                fc = u.str_id(r[3])
                op = u.csv_bool(r[4])
                if ib is None or oc is None or nc is None or op is None:
                    return u.inv(tid, "bad_event")
                if fc not in forecasts:
                    return u.inv(tid, "bad_forecast")
                parsed.append((ib, oc, nc, fc, op))
        pushes = {}
        last_fc = {}
        for ib, oc, nc, fc, op in parsed:
            if not op:
                continue
            if ib not in pushes:
                pushes[ib] = 0
            if nc > oc:
                pushes[ib] += 1
            last_fc[ib] = fc
        total_pushes = 0
        chronic = 0
        for ib in pushes:
            total_pushes += pushes[ib]
            if pushes[ib] >= 3 and last_fc.get(ib) in ("Commit", "Best-Case"):
                chronic += 1
        return {"task_id": tid, "status": "valid", "open_deals": len(pushes), "total_pushes": total_pushes, "chronic_flagged": chronic}

    RENDER_FNS = {
        "cx-hw-saas-quote-tax-split": fn_render_quote,
        "cx-hybrid-new-renew-comm-split": fn_render_comm,
        "cx-icp-fit-score-calc": fn_render_icp,
        "cx-inbox-warmup-bounce-guard": fn_render_bounce,
        "cx-opp-close-date-slip-audit": fn_render_slip,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_mdf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID_PAYLOAD")
        miss = []
        for f in ("partner_id", "budget_cents", "approved_ids"):
            if d.get(f) is None:
                miss.append(f)
        cj = d.get("claims")
        cc = d.get("claims_csv")
        if cj is None and cc is None:
            miss.append("claims")
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("partner_id")) is None:
            return u.inv(tid, "INVALID_PARTNER")
        budget = u.int_in(d.get("budget_cents"), 0, 1000000000000000)
        if budget is None:
            return u.inv(tid, "INVALID_BUDGET")
        appr = d.get("approved_ids")
        if not isinstance(appr, list) or len(appr) > 100:
            return u.inv(tid, "INVALID_APPROVED_IDS")
        approved = set()
        for x in appr:
            if not isinstance(x, str):
                return u.inv(tid, "INVALID_APPROVED_IDS")
            sx = u.str_id(x)
            if sx is None:
                return u.inv(tid, "INVALID_APPROVED_IDS")
            approved.add(sx)
        rows = []
        if cj is not None:
            if not isinstance(cj, list) or len(cj) > 100:
                return u.inv(tid, "INVALID_CLAIMS")
            for rec in cj:
                if not isinstance(rec, dict):
                    return u.inv(tid, "INVALID_CLAIMS")
                cid = u.str_id(rec.get("id"))
                inv = rec.get("inv")
                lead = rec.get("lead")
                amt = u.int_in(rec.get("amt"), 0, 1000000000000000)
                if cid is None or not isinstance(inv, bool) or not isinstance(lead, bool) or amt is None:
                    return u.inv(tid, "INVALID_CLAIMS")
                rows.append((cid, inv, lead, amt))
        else:
            if not isinstance(cc, str):
                return u.inv(tid, "INVALID_CLAIMS")
            parsed = u.parse_csv(cc, ("id", "inv", "lead", "amt"), max_rows=100)
            if parsed is None:
                return u.inv(tid, "INVALID_CLAIMS")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "INVALID_CLAIMS")
                cid = u.str_id(r[0])
                inv = u.csv_bool(r[1])
                lead = u.csv_bool(r[2])
                amt = u.csv_int(r[3], 0, 1000000000000000)
                if cid is None or inv is None or lead is None or amt is None:
                    return u.inv(tid, "INVALID_CLAIMS")
                rows.append((cid, inv, lead, amt))
        if len(rows) == 0:
            return u.inv(tid, "INVALID_CLAIMS")
        total = 0
        for cid, inv, lead, amt in rows:
            if cid not in approved:
                return u.inv(tid, "CLAIM_NOT_APPROVED")
            if not inv:
                return u.inv(tid, "INVOICE_INVALID")
            if not lead:
                return u.inv(tid, "LEADS_MISSING")
            total += amt
            if total > budget:
                return u.inv(tid, "OVER_BUDGET")
        return {"task_id": tid, "status": "valid", "total_cents": total, "remaining_cents": budget - total, "claim_count": len(rows)}

    def fn_render_revshare(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID_PAYLOAD")
        req = ("p", "rev", "ytd_rev", "ytd_paid", "cap", "floor", "tiers")
        miss = [f for f in req if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("p")) is None:
            return u.inv(tid, "INVALID_PARTNER")
        rev = u.int_in(d.get("rev"), 0, 1000000000000000)
        ytd_rev = u.int_in(d.get("ytd_rev"), 0, 1000000000000000)
        ytd_paid = u.int_in(d.get("ytd_paid"), 0, 1000000000000000)
        cap = u.int_in(d.get("cap"), 0, 1000000000000000)
        floor = u.int_in(d.get("floor"), 0, 1000000000000000)
        if rev is None or ytd_rev is None or ytd_paid is None or cap is None or floor is None:
            return u.inv(tid, "INVALID_AMOUNT")
        tiers = d.get("tiers")
        if not isinstance(tiers, list) or len(tiers) == 0 or len(tiers) > 50:
            return u.inv(tid, "INVALID_TIERS")
        parsed_tiers = []
        prev = 0
        for rec in tiers:
            if not isinstance(rec, dict):
                return u.inv(tid, "INVALID_TIERS")
            up = u.int_in(rec.get("u"), 0, 1000000000000000)
            bps = u.int_in(rec.get("bps"), 0, 10000)
            if up is None or bps is None or up <= prev:
                return u.inv(tid, "INVALID_TIERS")
            parsed_tiers.append((up, bps))
            prev = up
        start = ytd_rev
        end = ytd_rev + rev
        raw = 0
        prev = 0
        last_bps = 0
        for up, bps in parsed_tiers:
            a = start if start > prev else prev
            b = end if end < up else up
            if b > a:
                raw += u.div_he((b - a) * bps, 10000)
            prev = up
            last_bps = bps
        if end > prev:
            a = start if start > prev else prev
            if end > a:
                raw += u.div_he((end - a) * last_bps, 10000)
        cap_remaining = cap - ytd_paid
        if cap_remaining < 0:
            return u.inv(tid, "CAP_EXCEEDED")
        if floor > cap_remaining:
            return u.inv(tid, "FLOOR_EXCEEDS_CAP")
        payout = raw
        if payout < floor:
            payout = floor
        if payout > cap_remaining:
            payout = cap_remaining
        return {"task_id": tid, "status": "valid", "raw_cents": raw, "payout_cents": payout, "remaining_cap_cents": cap_remaining - payout}

    def fn_render_tier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID_PAYLOAD")
        req = ("p", "kind", "exp", "rates", "sched")
        miss = [f for f in req if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("p")) is None:
            return u.inv(tid, "INVALID_PARTNER")
        kind = d.get("kind")
        if not isinstance(kind, str) or kind not in ("referral", "reseller", "oem"):
            return u.inv(tid, "KIND_INVALID")
        exp = u.int_in(d.get("exp"), 1, 360)
        if exp is None or exp not in (12, 24):
            return u.inv(tid, "EXPIRY_MONTHS_INVALID")
        rates = d.get("rates")
        if not isinstance(rates, list) or len(rates) == 0 or len(rates) > 50:
            return u.inv(tid, "INVALID_RATES")
        prev = -1
        for x in rates:
            v = u.int_in(x, 0, 10000)
            if v is None or v <= prev:
                return u.inv(tid, "INVALID_RATES")
            prev = v
        sched = d.get("sched")
        if not isinstance(sched, list) or len(sched) == 0 or len(sched) > 100:
            return u.inv(tid, "INVALID_SCHEDULE")
        by_line = {}
        for rec in sched:
            if not isinstance(rec, dict):
                return u.inv(tid, "INVALID_SCHEDULE")
            line = u.str_id(rec.get("line"))
            s = u.int_in(rec.get("s"), 0, 1200)
            e = u.int_in(rec.get("e"), 0, 1200)
            if line is None or s is None or e is None or e <= s:
                return u.inv(tid, "INVALID_SCHEDULE")
            by_line.setdefault(line, []).append((s, e))
        for line in by_line:
            arr = sorted(by_line[line])
            prev_end = -1
            for s, e in arr:
                if s < prev_end:
                    return u.inv(tid, "SCHEDULE_OVERLAP")
                prev_end = e
        return {"task_id": tid, "status": "valid", "rate_count": len(rates), "expiry_months": exp, "schedule_count": len(sched)}

    def fn_render_withhold(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID_PAYLOAD")
        req = ("p", "gross", "treaty_bps", "w8")
        miss = [f for f in req if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("p")) is None:
            return u.inv(tid, "INVALID_PARTNER")
        gross = u.int_in(d.get("gross"), 0, 1000000000000000)
        if gross is None:
            return u.inv(tid, "GROSS_INVALID")
        tb = u.int_in(d.get("treaty_bps"), 0, 10000)
        if tb is None or tb not in (0, 1500, 3000):
            return u.inv(tid, "TREATY_RATE_INVALID")
        w8 = d.get("w8")
        if not isinstance(w8, bool):
            return u.inv(tid, "W8_INVALID")
        rate = tb if w8 else 3000
        withheld = u.div_he(gross * rate, 10000)
        return {"task_id": tid, "status": "valid", "withhold_cents": withheld, "net_cents": gross - withheld}

    def fn_render_terms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID_PAYLOAD")
        req = ("q", "acv", "net_days", "freq")
        miss = [f for f in req if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("q")) is None:
            return u.inv(tid, "QUOTE_INVALID")
        acv = u.int_in(d.get("acv"), 0, 1000000000000000)
        if acv is None:
            return u.inv(tid, "ACV_INVALID")
        net_days = u.int_in(d.get("net_days"), 0, 365)
        if net_days is None:
            return u.inv(tid, "NET_DAYS_INVALID")
        freq = d.get("freq")
        if not isinstance(freq, str) or freq not in ("monthly", "quarterly", "annual"):
            return u.inv(tid, "FREQUENCY_INVALID")
        if acv > 25000000 or net_days > 90 or (freq == "quarterly" and acv > 10000000):
            gate = "CFO"
        elif acv > 5000000 or net_days > 30 or freq != "monthly":
            gate = "VP"
        else:
            gate = "AUTO"
        return {"task_id": tid, "status": "valid", "approval_gate": gate}

    RENDER_FNS = {
        "cx-partner-mdf-claim-audit": fn_render_mdf,
        "cx-partner-revshare-cap-tie": fn_render_revshare,
        "cx-partner-tier-matrix-check": fn_render_tier,
        "cx-partner-withholding-tax": fn_render_withhold,
        "cx-payment-terms-approval-gate": fn_render_terms,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_qvalue(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["items"])
        if "items" not in d or d.get("items") is None:
            return u.need(tid, ["items"])
        items = d.get("items")
        if not isinstance(items, list) or len(items) < 1 or len(items) > 50:
            return u.inv(tid, "bad_items")
        allowed = {"2.1", "3", "4.1", "5.1", "8"}
        incompat = {frozenset(("3", "5.1")), frozenset(("4.1", "5.1")), frozenset(("2.1", "5.1"))}
        from fractions import Fraction
        total = Fraction(0, 1)
        classes = []
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_item")
            n = u.int_in(it.get("n"), 1, 1000000)
            m = u.int_in(it.get("m"), 1, 1000000)
            cls = u.str_id(it.get("cls"), cap=8)
            if n is None or m is None:
                return u.inv(tid, "bad_num")
            if cls is None or cls not in allowed:
                return u.inv(tid, "bad_class")
            total += Fraction(n, m)
            classes.append(cls)
        x = total * 10
        tenths = (x.numerator + x.denominator - 1) // x.denominator
        inc = False
        for i in range(len(classes)):
            for j in range(i + 1, len(classes)):
                if frozenset((classes[i], classes[j])) in incompat:
                    inc = True
        q_le = tenths <= 10
        return {"task_id": tid, "status": "valid", "q_tenths": tenths,
                "q_le_1": q_le, "incompatible": inc, "compliant": q_le and not inc}

    def fn_render_lithium(tid, d, u):
        req = ("un", "wh", "cell_wh", "net_g")
        if not isinstance(d, dict):
            return u.need(tid, list(req))
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        un = u.str_id(d.get("un"), cap=8)
        wh = u.int_in(d.get("wh"), 1, 100000)
        cell_wh = u.int_in(d.get("cell_wh"), 1, 100000)
        net_g = u.int_in(d.get("net_g"), 1, 1000000)
        if un is None or un not in {"3480", "3481"}:
            return u.inv(tid, "bad_un")
        if wh is None or cell_wh is None or net_g is None:
            return u.inv(tid, "bad_num")
        if wh > 100 or cell_wh > 20:
            section, limit_g, cao = "IA", 35000, True
        else:
            ii_limit = 2500 if un == "3480" else 5000
            if net_g > ii_limit:
                section, limit_g, cao = "IB", 35000, True
            else:
                section, limit_g, cao = "II", ii_limit, False
        return {"task_id": tid, "status": "valid", "section": section,
                "limit_g": limit_g, "cao_only": cao, "compliant": net_g <= limit_g}

    def fn_render_hydro(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["as_of"])
        if "as_of" not in d or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_date")
        pairs = []
        if "vessels_csv" in d and d.get("vessels_csv") is not None:
            raw = d.get("vessels_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("id", "leak_date", "hydro_date"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_csv")
                vid = u.str_id(row[0])
                ld = u.parse_date(row[1])
                hd = u.parse_date(row[2])
                if vid is None:
                    return u.inv(tid, "bad_id")
                if ld is None or hd is None:
                    return u.inv(tid, "bad_date")
                pairs.append((vid, ld, hd))
        elif "vessels" in d and d.get("vessels") is not None:
            arr = d.get("vessels")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_vessels")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_vessels")
                vid = u.str_id(it.get("id"))
                ld = u.parse_date(it.get("leak_date"))
                hd = u.parse_date(it.get("hydro_date"))
                if vid is None:
                    return u.inv(tid, "bad_id")
                if ld is None or hd is None:
                    return u.inv(tid, "bad_date")
                pairs.append((vid, ld, hd))
        else:
            return u.need(tid, ["vessels"])
        import calendar
        from datetime import date
        def add_months(dt, months):
            idx = dt.month - 1 + months
            y = dt.year + idx // 12
            m = idx % 12 + 1
            last = calendar.monthrange(y, m)[1]
            day = dt.day if dt.day <= last else last
            return date(y, m, day)
        seen = set()
        for vid, _, _ in pairs:
            if vid in seen:
                return u.inv(tid, "dup_id")
            seen.add(vid)
        rows, overdue = [], []
        for vid, ld, hd in pairs:
            ldue = add_months(ld, 30)
            hdue = add_months(hd, 60)
            lo = as_of > ldue
            ho = as_of > hdue
            if lo or ho:
                overdue.append(vid)
            rows.append({"id": vid, "leak_overdue": lo, "hydro_overdue": ho})
        overdue.sort()
        return {"task_id": tid, "status": "valid", "rows": rows,
                "overdue_ids": overdue, "overdue_count": len(overdue), "ok": len(overdue) == 0}

    def fn_render_imdg(tid, d, u):
        if not isinstance(d, dict) or "classes" not in d or d.get("classes") is None:
            return u.need(tid, ["classes"])
        classes = d.get("classes")
        if not isinstance(classes, list) or not (1 <= len(classes) <= 50):
            return u.inv(tid, "bad_classes")
        allowed = {"2.1", "3", "4.1", "5.1", "8"}
        table = {
            ("2.1", "3"): 2, ("2.1", "4.1"): 2, ("2.1", "5.1"): 3, ("2.1", "8"): 2,
            ("3", "4.1"): 2, ("3", "5.1"): 3, ("3", "8"): 2,
            ("4.1", "5.1"): 3, ("4.1", "8"): 2, ("5.1", "8"): 3,
        }
        vals = []
        for c in classes:
            s = u.str_id(c, cap=8)
            if s is None or s not in allowed:
                return u.inv(tid, "bad_class")
            vals.append(s)
        n = len(vals)
        max_code, illegal = 0, 0
        for i in range(n):
            for j in range(i + 1, n):
                a, b = vals[i], vals[j]
                if a == b:
                    code = 0
                else:
                    code = table.get(tuple(sorted((a, b))), 1)
                if code > max_code:
                    max_code = code
                if code >= 3:
                    illegal += 1
        return {"task_id": tid, "status": "valid", "pairs": n * (n - 1) // 2,
                "max_code": max_code, "illegal_pairs": illegal, "compliant": illegal == 0}

    def fn_render_incoterms(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["incoterm", "items"])
        missing = [k for k in ("incoterm", "items") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        rule = u.str_id(d.get("incoterm"), cap=8)
        seller_map = {
            "EXW": set(), "FCA": {"origin", "export"}, "FOB": {"origin", "export"},
            "CIF": {"origin", "export", "main", "insurance"},
            "CIP": {"origin", "export", "main", "insurance"},
            "DAP": {"origin", "export", "main"}, "DPU": {"origin", "export", "main"},
            "DDP": {"origin", "export", "main", "duty"},
        }
        if rule is None or rule not in seller_map:
            return u.inv(tid, "bad_incoterm")
        items = d.get("items")
        if not isinstance(items, list) or not (1 <= len(items) <= 50):
            return u.inv(tid, "bad_items")
        kinds = {"origin", "export", "main", "insurance", "duty"}
        seller, buyer = 0, 0
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_item")
            kind = u.str_id(it.get("kind"), cap=16)
            cents = u.int_in(it.get("cents"), 0, 1000000000)
            if kind is None or kind not in kinds:
                return u.inv(tid, "bad_kind")
            if cents is None:
                return u.inv(tid, "bad_cents")
            if kind in seller_map[rule]:
                seller += cents
            else:
                buyer += cents
        return {"task_id": tid, "status": "valid", "seller_cents": seller,
                "buyer_cents": buyer, "total_cents": seller + buyer}

    RENDER_FNS = {
        "mfg-iata-dgd-qvalue-math": fn_render_qvalue,
        "mfg-iata-lithium-pi965-audit": fn_render_lithium,
        "mfg-ibc-tank-hydrotest-expiry": fn_render_hydro,
        "mfg-imdg-container-segregate": fn_render_imdg,
        "mfg-incoterms-cost-risk-split": fn_render_incoterms,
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
