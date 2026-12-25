#!/usr/bin/env python3
"""Clean-room independent verifier for rental-cap-rate-calc."""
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
    def fn_check_cap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("purchase_price", "monthly_rent", "vacancy_bp", "annual_opex", "loan_amount", "interest_bp", "cash_invested")
        absent = sorted(k for k in keys if k not in d)
        if absent:
            return u.need(tid, absent)
        price = u.int_in(d.get("purchase_price"), 1, 10**12)
        if price is None:
            return u.inv(tid, "bad_purchase_price")
        rent = u.int_in(d.get("monthly_rent"), 0, 10**11)
        if rent is None:
            return u.inv(tid, "bad_monthly_rent")
        vacancy = u.int_in(d.get("vacancy_bp"), 0, 10000)
        if vacancy is None:
            return u.inv(tid, "bad_vacancy_bp")
        opex = u.int_in(d.get("annual_opex"), 0, 10**12)
        if opex is None:
            return u.inv(tid, "bad_annual_opex")
        loan = u.int_in(d.get("loan_amount"), 0, 10**12)
        if loan is None:
            return u.inv(tid, "bad_loan_amount")
        rate = u.int_in(d.get("interest_bp"), 0, 10000)
        if rate is None:
            return u.inv(tid, "bad_interest_bp")
        cash = u.int_in(d.get("cash_invested"), 1, 10**12)
        if cash is None:
            return u.inv(tid, "bad_cash_invested")
        annual = rent * 12
        allowance = u.div_he(annual * vacancy, 10000)
        effective = annual - allowance
        noi = effective - opex
        caprate = u.div_he(noi * 10000, price)
        debt = u.div_he(loan * rate, 10000)
        dscr = 0 if debt <= 0 else u.div_he(noi * 10000, debt)
        flow = noi - debt
        coc = u.div_he(flow * 10000, cash)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_annual_rent": annual,
            "vacancy_allowance": allowance,
            "effective_gross_income": effective,
            "noi": noi,
            "cap_rate_bp": caprate,
            "annual_debt_service": debt,
            "dscr_bp": dscr,
            "cash_flow": flow,
            "cash_on_cash_bp": coc,
        }

    def fn_check_deposit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("deposit_cents", "interest_cents", "move_out_date", "deadline_days", "deductions")
        lacking = sorted(k for k in fields if k not in d)
        if lacking:
            return u.need(tid, lacking)
        deposit = u.int_in(d.get("deposit_cents"), 0, 10**12)
        if deposit is None:
            return u.inv(tid, "bad_deposit")
        interest = u.int_in(d.get("interest_cents"), 0, 10**12)
        if interest is None:
            return u.inv(tid, "bad_interest")
        move_out = u.parse_date(d.get("move_out_date"))
        if move_out is None:
            return u.inv(tid, "bad_move_out_date")
        deadline_days = u.int_in(d.get("deadline_days"), 1, 365)
        if deadline_days is None:
            return u.inv(tid, "bad_deadline_days")
        items = d.get("deductions")
        if not isinstance(items, list) or len(items) > 50:
            return u.inv(tid, "bad_deductions")
        deducted = 0
        for entry in items:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_deductions")
            name = u.str_id(entry.get("label"))
            amount = u.int_in(entry.get("cents"), 0, 10**12)
            if name is None or amount is None:
                return u.inv(tid, "bad_deductions")
            deducted += amount
        from datetime import timedelta
        due_date = (move_out + timedelta(days=deadline_days)).isoformat()
        remaining = deposit + interest - deducted
        refund_due = remaining if remaining >= 0 else 0
        balance_due = 0 - remaining if remaining < 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "total_deductions_cents": deducted,
            "refund_due_cents": refund_due,
            "balance_due_cents": balance_due,
            "deadline_date": due_date,
        }

    def fn_check_occupancy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        needed = ("month", "rs")
        absent = sorted(k for k in needed if k not in d)
        if absent:
            return u.need(tid, absent)
        ym = d.get("month")
        if not isinstance(ym, str) or len(ym) != 7 or ym[4] != "-" or not all(c in "0123456789" for c in ym[:4] + ym[5:]):
            return u.inv(tid, "bad_month")
        y = int(ym[:4])
        mo = int(ym[5:])
        if y < 1900 or y > 2100 or mo < 1 or mo > 12:
            return u.inv(tid, "bad_month")
        rows = d.get("rs")
        if not isinstance(rows, list) or len(rows) > 50:
            return u.inv(tid, "bad_reservations")
        recs = []
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_reservation")
            ident = u.str_id(row.get("id"))
            channel = row.get("ch")
            if not isinstance(channel, str) or channel not in ("airbnb", "vrbo", "direct"):
                return u.inv(tid, "bad_reservation")
            checkin = u.parse_date(row.get("ci"))
            checkout = u.parse_date(row.get("co"))
            nightly = u.int_in(row.get("rate"), 0, 10**9)
            if ident is None or checkin is None or checkout is None or nightly is None or checkin >= checkout:
                return u.inv(tid, "bad_reservation")
            recs.append((ident, checkin, checkout, nightly, channel))
        recs.sort(key=lambda r: (r[1], r[2], r[0], r[4]))
        latest = None
        for r in recs:
            if latest is not None and r[1] < latest:
                return u.inv(tid, "double_booked")
            if latest is None or r[2] > latest:
                latest = r[2]
        from datetime import date
        month_start = date(y, mo, 1)
        month_end = date(y + 1, 1, 1) if mo == 12 else date(y, mo + 1, 1)
        dim = (month_end - month_start).days
        nights = 0
        revenue = 0
        for r in recs:
            lo = max(r[1], month_start)
            hi = min(r[2], month_end)
            if hi > lo:
                count = (hi - lo).days
                nights += count
                revenue += count * r[3]
        occupancy_bp = u.div_he(nights * 10000, dim)
        adr = u.div_he(revenue, nights) if nights else 0
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//blitz-factory//occupancy-calendar//EN"]
        for r in recs:
            ds = f"{r[1].year:04d}{r[1].month:02d}{r[1].day:02d}"
            de = f"{r[2].year:04d}{r[2].month:02d}{r[2].day:02d}"
            lines.append("BEGIN:VEVENT")
            lines.append(f"UID:{r[0]}-{r[4]}@blitz")
            lines.append(f"DTSTART;VALUE=DATE:{ds}")
            lines.append(f"DTEND;VALUE=DATE:{de}")
            lines.append(f"SUMMARY:{r[4]}")
            lines.append("END:VEVENT")
        lines.append("END:VCALENDAR")
        ics = "\r\n".join(lines) + "\r\n"
        return {
            "task_id": tid,
            "status": "valid",
            "occupied_nights": nights,
            "nights_in_month": dim,
            "occupancy_bp": occupancy_bp,
            "revenue_cents": revenue,
            "adr_cents": adr,
            "ics": ics,
        }

    CHECK_FNS = {
        "rental-cap-rate-calc": fn_check_cap,
        "security-deposit-ledger": fn_check_deposit,
        "short-term-occupancy-calendar": fn_check_occupancy,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_quote(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        fields = ("state", "tax_bps", "lines")
        for key in d:
            if key not in fields:
                return u.inv(tid, "unexpected_field")
        absent = []
        for f in fields:
            if f not in d or d[f] is None:
                absent.append(f)
        if absent:
            return u.need(tid, absent)
        state = u.str_id(d.get("state"))
        if state not in ("TX", "CA", "NY", "FL"):
            return u.inv(tid, "bad_state")
        tax_bps = u.int_in(d.get("tax_bps"), 0, 5000)
        if tax_bps is None:
            return u.inv(tid, "bad_tax_bps")
        lines = d.get("lines")
        if not isinstance(lines, list) or len(lines) < 1 or len(lines) > 50:
            return u.inv(tid, "bad_lines")
        sums = {"hw": 0, "saas": 0, "ps": 0}
        for item in lines:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_line")
            for key in item:
                if key not in ("kind", "cents"):
                    return u.inv(tid, "bad_line")
            kind = u.str_id(item.get("kind"))
            cents = u.int_in(item.get("cents"), 0, 10 ** 15)
            if kind not in ("hw", "saas", "ps") or cents is None:
                return u.inv(tid, "bad_line")
            sums[kind] += cents
        table = {"TX": (1, 1, 0), "CA": (1, 0, 0), "NY": (1, 1, 1), "FL": (1, 1, 0)}
        flags = table[state]
        taxable = sums["hw"] * flags[0] + sums["saas"] * flags[1] + sums["ps"] * flags[2]
        tax = u.div_he(taxable * tax_bps, 10000)
        subtotal = sums["hw"] + sums["saas"] + sums["ps"]
        return {"task_id": tid, "status": "valid", "hardware_cents": sums["hw"], "saas_cents": sums["saas"], "services_cents": sums["ps"], "taxable_cents": taxable, "exempt_cents": subtotal - taxable, "tax_cents": tax, "grand_total_cents": subtotal + tax}

    def fn_check_comm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        keys = ("base_renewal_cents", "expansion_cents", "renew_rate_bps", "new_rate_bps")
        for k in d:
            if k not in keys:
                return u.inv(tid, "unexpected_field")
        lacking = [k for k in keys if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        renewal_arr = u.int_in(d.get("base_renewal_cents"), 0, 10 ** 15)
        net_new_arr = u.int_in(d.get("expansion_cents"), 0, 10 ** 15)
        if renewal_arr is None or net_new_arr is None:
            return u.inv(tid, "bad_arr")
        renew_rate = u.int_in(d.get("renew_rate_bps"), 0, 10000)
        new_rate = u.int_in(d.get("new_rate_bps"), 0, 10000)
        if renew_rate is None or new_rate is None:
            return u.inv(tid, "bad_rate")
        renew_comm = u.div_he(renewal_arr * renew_rate, 10000)
        new_comm = u.div_he(net_new_arr * new_rate, 10000)
        return {"task_id": tid, "status": "valid", "renewal_arr_cents": renewal_arr, "net_new_arr_cents": net_new_arr, "renewal_comm_cents": renew_comm, "net_new_comm_cents": new_comm, "total_comm_cents": renew_comm + new_comm}

    def fn_check_icp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        permitted = ("w_head", "w_naics", "w_geo", "w_stack", "accounts", "accounts_csv")
        for k in d:
            if k not in permitted:
                return u.inv(tid, "unexpected_field")
        needed = ("w_head", "w_naics", "w_geo", "w_stack")
        missing = [f for f in needed if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        weights = []
        for f in needed:
            v = u.int_in(d.get(f), 0, 100)
            if v is None:
                return u.inv(tid, "bad_weights")
            weights.append(v)
        if sum(weights) != 100:
            return u.inv(tid, "bad_weights")
        wh, wn, wg, ws = weights
        j_present = "accounts" in d and d["accounts"] is not None
        c_present = "accounts_csv" in d and d["accounts_csv"] is not None
        if j_present and c_present:
            return u.inv(tid, "both_sources")
        if not j_present and not c_present:
            return u.need(tid, ["accounts", "accounts_csv"])
        valid_geo = ("US", "CA", "GB", "DE", "AU", "FR", "other")
        valid_stack = ("cloud", "hybrid", "none")
        records = []
        if j_present:
            items = d["accounts"]
            if not isinstance(items, list) or len(items) < 1 or len(items) > 50:
                return u.inv(tid, "bad_accounts")
            for obj in items:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_account")
                for k in obj:
                    if k not in ("headcount", "naics", "geo", "stack"):
                        return u.inv(tid, "bad_account")
                hc = u.int_in(obj.get("headcount"), 0, 10000000)
                na = u.int_in(obj.get("naics"), 0, 999999)
                ge = u.str_id(obj.get("geo"))
                st = u.str_id(obj.get("stack"))
                if hc is None or na is None or ge not in valid_geo or st not in valid_stack:
                    return u.inv(tid, "bad_account")
                records.append((hc, na, ge, st))
        else:
            csv_rows = u.parse_csv(d.get("accounts_csv"), ("headcount", "naics", "geo", "stack"), 50)
            if csv_rows is None:
                return u.inv(tid, "bad_csv")
            if len(csv_rows) < 1 or len(csv_rows) > 50:
                return u.inv(tid, "bad_accounts")
            for row in csv_rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_account")
                hc = u.csv_int(row[0], 0, 10000000)
                na = u.csv_int(row[1], 0, 999999)
                ge = u.str_id(row[2])
                st = u.str_id(row[3])
                if hc is None or na is None or ge not in valid_geo or st not in valid_stack:
                    return u.inv(tid, "bad_account")
                records.append((hc, na, ge, st))
        output = []
        for hc, na, ge, st in records:
            if hc >= 1000:
                hpts = 100
            elif hc >= 200:
                hpts = 70
            elif hc >= 50:
                hpts = 40
            else:
                hpts = 10
            code = na
            while code >= 100:
                code //= 100
            if code in (51, 54, 33):
                npts = 100
            elif code in (31, 42):
                npts = 60
            else:
                npts = 30
            if ge in ("US", "CA", "GB"):
                gpts = 100
            elif ge in ("DE", "AU", "FR"):
                gpts = 60
            else:
                gpts = 30
            if st == "cloud":
                spts = 100
            elif st == "hybrid":
                spts = 60
            else:
                spts = 0
            total = u.div_he(hpts * wh + npts * wn + gpts * wg + spts * ws, 100)
            if total >= 80:
                tier = "A"
            elif total >= 60:
                tier = "B"
            elif total >= 40:
                tier = "C"
            else:
                tier = "D"
            output.append({"score": total, "tier": tier})
        return {"task_id": tid, "status": "valid", "results": output}

    def fn_check_bounce(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        keys = ("org_domain", "senders", "senders_csv")
        for k in d:
            if k not in keys:
                return u.inv(tid, "unexpected_field")
        if "org_domain" not in d or d["org_domain"] is None:
            return u.need(tid, ["org_domain"])
        domain = u.str_id(d.get("org_domain"))
        if domain is None:
            return u.inv(tid, "bad_org")
        j_ok = "senders" in d and d["senders"] is not None
        c_ok = "senders_csv" in d and d["senders_csv"] is not None
        if j_ok and c_ok:
            return u.inv(tid, "both_sources")
        if not j_ok and not c_ok:
            return u.need(tid, ["senders", "senders_csv"])
        rows_parsed = []
        if j_ok:
            arr = d["senders"]
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 100:
                return u.inv(tid, "bad_senders")
            for obj in arr:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_row")
                for k in obj:
                    if k not in ("inbox", "sent", "bounced", "warmup_day"):
                        return u.inv(tid, "bad_row")
                inbox = u.str_id(obj.get("inbox"))
                sent = u.int_in(obj.get("sent"), 0, 1000000)
                bounced = u.int_in(obj.get("bounced"), 0, 1000000)
                day = u.int_in(obj.get("warmup_day"), 0, 60)
                if inbox is None or sent is None or bounced is None or day is None:
                    return u.inv(tid, "bad_row")
                if bounced > sent:
                    return u.inv(tid, "bad_bounce")
                rows_parsed.append((inbox, sent, bounced, day))
        else:
            csv_rows = u.parse_csv(d.get("senders_csv"), ("inbox", "sent", "bounced", "warmup_day"), 50)
            if csv_rows is None:
                return u.inv(tid, "bad_csv")
            if len(csv_rows) < 1 or len(csv_rows) > 100:
                return u.inv(tid, "bad_senders")
            for row in csv_rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_row")
                inbox = u.str_id(row[0])
                sent = u.csv_int(row[1], 0, 1000000)
                bounced = u.csv_int(row[2], 0, 1000000)
                day = u.csv_int(row[3], 0, 60)
                if inbox is None or sent is None or bounced is None or day is None:
                    return u.inv(tid, "bad_row")
                if bounced > sent:
                    return u.inv(tid, "bad_bounce")
                rows_parsed.append((inbox, sent, bounced, day))
        grouped = {}
        over_cap = 0
        for inbox, sent, bounced, day in rows_parsed:
            limit = 30 + 10 * day
            if limit > 200:
                limit = 200
            if sent > limit:
                over_cap += 1
            if inbox not in grouped:
                grouped[inbox] = [sent, bounced]
            else:
                grouped[inbox][0] += sent
                grouped[inbox][1] += bounced
        paused = 0
        peak = 0
        for inbox in grouped:
            sent = grouped[inbox][0]
            bounced = grouped[inbox][1]
            if sent > 0:
                rate_bps = u.div_he(bounced * 10000, sent)
                if rate_bps > peak:
                    peak = rate_bps
                if bounced * 50 > sent:
                    paused += 1
        return {"task_id": tid, "status": "valid", "inboxes": len(grouped), "cap_violations": over_cap, "bounce_alerts": paused, "max_bounce_bps": peak}

    def fn_check_slip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        keys = ("review_date", "events", "events_csv")
        for k in d:
            if k not in keys:
                return u.inv(tid, "unexpected_field")
        if "review_date" not in d or d["review_date"] is None:
            return u.need(tid, ["review_date"])
        review = u.parse_date(d.get("review_date"))
        if review is None:
            return u.inv(tid, "bad_date")
        j_present = "events" in d and d["events"] is not None
        c_present = "events_csv" in d and d["events_csv"] is not None
        if j_present and c_present:
            return u.inv(tid, "both_sources")
        if not j_present and not c_present:
            return u.need(tid, ["events", "events_csv"])
        allowed_fc = ("Commit", "Best-Case", "Pipeline", "Closed")
        records = []
        if j_present:
            arr = d["events"]
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
                return u.inv(tid, "bad_events")
            for obj in arr:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_event")
                for k in obj:
                    if k not in ("opp_id", "old_close", "new_close", "forecast", "is_open"):
                        return u.inv(tid, "bad_event")
                opp = u.str_id(obj.get("opp_id"))
                old_d = u.parse_date(obj.get("old_close"))
                new_d = u.parse_date(obj.get("new_close"))
                fc = u.str_id(obj.get("forecast"))
                flag = obj.get("is_open")
                if not isinstance(flag, bool):
                    return u.inv(tid, "bad_event")
                if opp is None or old_d is None or new_d is None:
                    return u.inv(tid, "bad_event")
                if fc not in allowed_fc:
                    return u.inv(tid, "bad_forecast")
                records.append((opp, old_d, new_d, fc, flag))
        else:
            csv_rows = u.parse_csv(d.get("events_csv"), ("opp_id", "old_close", "new_close", "forecast", "is_open"), 50)
            if csv_rows is None:
                return u.inv(tid, "bad_csv")
            if len(csv_rows) < 1 or len(csv_rows) > 50:
                return u.inv(tid, "bad_events")
            for row in csv_rows:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "bad_event")
                opp = u.str_id(row[0])
                old_d = u.parse_date(row[1])
                new_d = u.parse_date(row[2])
                fc = u.str_id(row[3])
                flag = u.csv_bool(row[4])
                if opp is None or old_d is None or new_d is None or flag is None:
                    return u.inv(tid, "bad_event")
                if fc not in allowed_fc:
                    return u.inv(tid, "bad_forecast")
                records.append((opp, old_d, new_d, fc, flag))
        counts = {}
        latest = {}
        for opp, old_d, new_d, fc, flag in records:
            if not flag:
                continue
            if opp not in counts:
                counts[opp] = 0
            if new_d > old_d:
                counts[opp] += 1
            latest[opp] = fc
        push_total = 0
        flagged = 0
        for opp in counts:
            push_total += counts[opp]
            if counts[opp] >= 3 and latest.get(opp) in ("Commit", "Best-Case"):
                flagged += 1
        return {"task_id": tid, "status": "valid", "open_deals": len(counts), "total_pushes": push_total, "chronic_flagged": flagged}

    CHECK_FNS = {
        "cx-hw-saas-quote-tax-split": fn_check_quote,
        "cx-hybrid-new-renew-comm-split": fn_check_comm,
        "cx-icp-fit-score-calc": fn_check_icp,
        "cx-inbox-warmup-bounce-guard": fn_check_bounce,
        "cx-opp-close-date-slip-audit": fn_check_slip,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_mdf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID_PAYLOAD")
        missing = []
        for f in ("partner_id", "budget_cents", "approved_ids"):
            if f not in d or d[f] is None:
                missing.append(f)
        json_claims = d.get("claims")
        csv_claims = d.get("claims_csv")
        if json_claims is None and csv_claims is None:
            missing.append("claims")
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("partner_id")) is None:
            return u.inv(tid, "INVALID_PARTNER")
        budget = u.int_in(d.get("budget_cents"), 0, 1000000000000000)
        if budget is None:
            return u.inv(tid, "INVALID_BUDGET")
        appr = d.get("approved_ids")
        if not isinstance(appr, list) or len(appr) > 100:
            return u.inv(tid, "INVALID_APPROVED_IDS")
        approved = set()
        for item in appr:
            if not isinstance(item, str):
                return u.inv(tid, "INVALID_APPROVED_IDS")
            sid = u.str_id(item)
            if sid is None:
                return u.inv(tid, "INVALID_APPROVED_IDS")
            approved.add(sid)
        claims = []
        if json_claims is not None:
            if not isinstance(json_claims, list) or len(json_claims) > 100:
                return u.inv(tid, "INVALID_CLAIMS")
            for rec in json_claims:
                if not isinstance(rec, dict):
                    return u.inv(tid, "INVALID_CLAIMS")
                cid = u.str_id(rec.get("id"))
                inv = rec.get("inv")
                lead = rec.get("lead")
                amt = u.int_in(rec.get("amt"), 0, 1000000000000000)
                if cid is None or not isinstance(inv, bool) or not isinstance(lead, bool) or amt is None:
                    return u.inv(tid, "INVALID_CLAIMS")
                claims.append((cid, inv, lead, amt))
        else:
            if not isinstance(csv_claims, str):
                return u.inv(tid, "INVALID_CLAIMS")
            parsed = u.parse_csv(csv_claims, ("id", "inv", "lead", "amt"), max_rows=100)
            if parsed is None:
                return u.inv(tid, "INVALID_CLAIMS")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "INVALID_CLAIMS")
                cid = u.str_id(row[0])
                inv = u.csv_bool(row[1])
                lead = u.csv_bool(row[2])
                amt = u.csv_int(row[3], 0, 1000000000000000)
                if cid is None or inv is None or lead is None or amt is None:
                    return u.inv(tid, "INVALID_CLAIMS")
                claims.append((cid, inv, lead, amt))
        if len(claims) == 0:
            return u.inv(tid, "INVALID_CLAIMS")
        total = 0
        for cid, inv, lead, amt in claims:
            if cid not in approved:
                return u.inv(tid, "CLAIM_NOT_APPROVED")
            if not inv:
                return u.inv(tid, "INVOICE_INVALID")
            if not lead:
                return u.inv(tid, "LEADS_MISSING")
            total += amt
            if total > budget:
                return u.inv(tid, "OVER_BUDGET")
        return {"task_id": tid, "status": "valid", "total_cents": total, "remaining_cents": budget - total, "claim_count": len(claims)}

    def fn_check_revshare(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID_PAYLOAD")
        fields = ("p", "rev", "ytd_rev", "ytd_paid", "cap", "floor", "tiers")
        missing = []
        for f in fields:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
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
        parsed = []
        last = 0
        for rec in tiers:
            if not isinstance(rec, dict):
                return u.inv(tid, "INVALID_TIERS")
            up = u.int_in(rec.get("u"), 0, 1000000000000000)
            bps = u.int_in(rec.get("bps"), 0, 10000)
            if up is None or bps is None or up <= last:
                return u.inv(tid, "INVALID_TIERS")
            parsed.append((up, bps))
            last = up
        raw = 0
        last = 0
        tail_bps = 0
        end = ytd_rev + rev
        for up, bps in parsed:
            lo = ytd_rev if ytd_rev > last else last
            hi = end if end < up else up
            if hi > lo:
                raw += u.div_he((hi - lo) * bps, 10000)
            last = up
            tail_bps = bps
        if end > last:
            lo = ytd_rev if ytd_rev > last else last
            if end > lo:
                raw += u.div_he((end - lo) * tail_bps, 10000)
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

    def fn_check_tier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID_PAYLOAD")
        fields = ("p", "kind", "exp", "rates", "sched")
        missing = []
        for f in fields:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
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
        last = -1
        for x in rates:
            v = u.int_in(x, 0, 10000)
            if v is None or v <= last:
                return u.inv(tid, "INVALID_RATES")
            last = v
        sched = d.get("sched")
        if not isinstance(sched, list) or len(sched) == 0 or len(sched) > 100:
            return u.inv(tid, "INVALID_SCHEDULE")
        groups = {}
        for rec in sched:
            if not isinstance(rec, dict):
                return u.inv(tid, "INVALID_SCHEDULE")
            line = u.str_id(rec.get("line"))
            s = u.int_in(rec.get("s"), 0, 1200)
            e = u.int_in(rec.get("e"), 0, 1200)
            if line is None or s is None or e is None or e <= s:
                return u.inv(tid, "INVALID_SCHEDULE")
            if line in groups:
                groups[line].append((s, e))
            else:
                groups[line] = [(s, e)]
        for line in groups:
            arr = sorted(groups[line])
            prev_end = -1
            for s, e in arr:
                if s < prev_end:
                    return u.inv(tid, "SCHEDULE_OVERLAP")
                prev_end = e
        return {"task_id": tid, "status": "valid", "rate_count": len(rates), "expiry_months": exp, "schedule_count": len(sched)}

    def fn_check_withhold(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID_PAYLOAD")
        fields = ("p", "gross", "treaty_bps", "w8")
        missing = []
        for f in fields:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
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

    def fn_check_terms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "INVALID_PAYLOAD")
        fields = ("q", "acv", "net_days", "freq")
        missing = []
        for f in fields:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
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

    CHECK_FNS = {
        "cx-partner-mdf-claim-audit": fn_check_mdf,
        "cx-partner-revshare-cap-tie": fn_check_revshare,
        "cx-partner-tier-matrix-check": fn_check_tier,
        "cx-partner-withholding-tax": fn_check_withhold,
        "cx-payment-terms-approval-gate": fn_check_terms,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_qvalue(tid, d, u):
        if not isinstance(d, dict) or "items" not in d or d.get("items") is None:
            return u.need(tid, ["items"])
        items = d.get("items")
        if not isinstance(items, list) or not (1 <= len(items) <= 50):
            return u.inv(tid, "bad_items")
        allowed = {"2.1", "3", "4.1", "5.1", "8"}
        bad_pairs = {frozenset(("3", "5.1")), frozenset(("4.1", "5.1")), frozenset(("2.1", "5.1"))}
        num, den = 0, 1
        seen = []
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
            num = num * m + n * den
            den = den * m
            seen.append(cls)
        tenths = (10 * num + den - 1) // den
        incompatible = False
        for i in range(len(seen)):
            for j in range(i + 1, len(seen)):
                if frozenset((seen[i], seen[j])) in bad_pairs:
                    incompatible = True
        q_le = tenths <= 10
        compliant = q_le and (not incompatible)
        return {"task_id": tid, "status": "valid", "q_tenths": tenths,
                "q_le_1": q_le, "incompatible": incompatible, "compliant": compliant}

    def fn_check_lithium(tid, d, u):
        keys = ("un", "wh", "cell_wh", "net_g")
        if not isinstance(d, dict):
            return u.need(tid, ["cell_wh", "net_g", "un", "wh"])
        missing = []
        for k in keys:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        un = u.str_id(d.get("un"), cap=8)
        if un not in ("3480", "3481") or un is None:
            return u.inv(tid, "bad_un")
        wh = u.int_in(d.get("wh"), 1, 100000)
        cell_wh = u.int_in(d.get("cell_wh"), 1, 100000)
        net_g = u.int_in(d.get("net_g"), 1, 1000000)
        if wh is None or cell_wh is None or net_g is None:
            return u.inv(tid, "bad_num")
        if cell_wh > 20 or wh > 100:
            section, limit_g, cao = "IA", 35000, True
        else:
            if un == "3480":
                ii_lim = 2500
            else:
                ii_lim = 5000
            if net_g > ii_lim:
                section, limit_g, cao = "IB", 35000, True
            else:
                section, limit_g, cao = "II", ii_lim, False
        ok = net_g <= limit_g
        return {"task_id": tid, "status": "valid", "section": section,
                "limit_g": limit_g, "cao_only": cao, "compliant": ok}

    def fn_check_hydro(tid, d, u):
        if not isinstance(d, dict) or "as_of" not in d or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_date")
        pairs = []
        if d.get("vessels_csv") is not None:
            raw = d.get("vessels_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("id", "leak_date", "hydro_date"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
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
        elif d.get("vessels") is not None:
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
        def plus_months(dt, months):
            t = (dt.year * 12 + dt.month - 1) + months
            y, m0 = divmod(t, 12)
            m = m0 + 1
            dim = calendar.monthrange(y, m)[1]
            return date(y, m, min(dt.day, dim))
        ids = [p[0] for p in pairs]
        if len(set(ids)) != len(ids):
            return u.inv(tid, "dup_id")
        out_rows, over = [], []
        for vid, ld, hd in pairs:
            lo = as_of > plus_months(ld, 30)
            ho = as_of > plus_months(hd, 60)
            out_rows.append({"id": vid, "leak_overdue": lo, "hydro_overdue": ho})
            if lo or ho:
                over.append(vid)
        over.sort()
        return {"task_id": tid, "status": "valid", "rows": out_rows,
                "overdue_ids": over, "overdue_count": len(over), "ok": not over}

    def fn_check_imdg(tid, d, u):
        if not isinstance(d, dict):
            return u.need(tid, ["classes"])
        if "classes" not in d or d["classes"] is None:
            return u.need(tid, ["classes"])
        classes = d["classes"]
        if not isinstance(classes, list) or len(classes) < 1 or len(classes) > 50:
            return u.inv(tid, "bad_classes")
        valid = {"2.1": 0, "3": 1, "4.1": 2, "5.1": 3, "8": 4}
        codes = {
            "2.1|3": 2, "2.1|4.1": 2, "2.1|5.1": 3, "2.1|8": 2,
            "3|4.1": 2, "3|5.1": 3, "3|8": 2, "4.1|5.1": 3,
            "4.1|8": 2, "5.1|8": 3,
        }
        got = []
        for c in classes:
            s = u.str_id(c, cap=8)
            if s is None or s not in valid:
                return u.inv(tid, "bad_class")
            got.append(s)
        mc, bad = 0, 0
        for x in range(len(got)):
            for y in range(x + 1, len(got)):
                if got[x] == got[y]:
                    code = 0
                else:
                    k = sorted([got[x], got[y]])
                    code = codes.get(k[0] + "|" + k[1], 1)
                mc = max(mc, code)
                if code >= 3:
                    bad += 1
        total = len(got) * (len(got) - 1) // 2
        return {"task_id": tid, "status": "valid", "pairs": total,
                "max_code": mc, "illegal_pairs": bad, "compliant": bad == 0}

    def fn_check_incoterms(tid, d, u):
        if not isinstance(d, dict) or d.get("incoterm") is None or d.get("items") is None:
            if not isinstance(d, dict):
                return u.need(tid, ["incoterm", "items"])
            miss = []
            if d.get("incoterm") is None:
                miss.append("incoterm")
            if d.get("items") is None:
                miss.append("items")
            return u.need(tid, miss)
        rule = u.str_id(d.get("incoterm"), cap=8)
        seller_owns = {
            "EXW": (), "FCA": ("origin", "export"), "FOB": ("origin", "export"),
            "CIF": ("origin", "export", "main", "insurance"),
            "CIP": ("origin", "export", "main", "insurance"),
            "DAP": ("origin", "export", "main"), "DPU": ("origin", "export", "main"),
            "DDP": ("origin", "export", "main", "duty"),
        }
        if rule is None or rule not in seller_owns:
            return u.inv(tid, "bad_incoterm")
        items = d.get("items")
        if not isinstance(items, list) or len(items) < 1 or len(items) > 50:
            return u.inv(tid, "bad_items")
        good_kinds = {"origin", "export", "main", "insurance", "duty"}
        sc, bc = 0, 0
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_item")
            kind = u.str_id(it.get("kind"), cap=16)
            cents = u.int_in(it.get("cents"), 0, 1000000000)
            if kind is None or kind not in good_kinds:
                return u.inv(tid, "bad_kind")
            if cents is None:
                return u.inv(tid, "bad_cents")
            if kind in seller_owns[rule]:
                sc += cents
            else:
                bc += cents
        return {"task_id": tid, "status": "valid", "seller_cents": sc,
                "buyer_cents": bc, "total_cents": sc + bc}

    CHECK_FNS = {
        "mfg-iata-dgd-qvalue-math": fn_check_qvalue,
        "mfg-iata-lithium-pi965-audit": fn_check_lithium,
        "mfg-ibc-tank-hydrotest-expiry": fn_check_hydro,
        "mfg-imdg-container-segregate": fn_check_imdg,
        "mfg-incoterms-cost-risk-split": fn_check_incoterms,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Hardware + SaaS + implementation hybrid quote to taxable vs exempt line split": "cx-hw-saas-quote-tax-split",
  "Hybrid expansion+early-renewal contract JSON to net-new vs base-renewal split": "cx-hybrid-new-renew-comm-split",
  "Enriched account CSV (headcount, NAICS, geo, stack) to bounded ICP A-D tier": "cx-icp-fit-score-calc",
  "Outbound SDR sender domains daily stats CSV to bounce >2% circuit-breaker": "cx-inbox-warmup-bounce-guard",
  "CRM opportunity field-history CSV to close-date push count & chronic-slip flag": "cx-opp-close-date-slip-audit",
  "Partner Market Development Fund (MDF) claims CSV to pre-approval & receipt QA": "cx-partner-mdf-claim-audit",
  "OEM embedded rev-share deals + annual ceiling/floor clauses to partner settle": "cx-partner-revshare-cap-tie",
  "Partner contract agreements (Referral/Reseller/OEM) to payout-rule lint": "cx-partner-tier-matrix-check",
  "Cross-border affiliate/partner payouts + W-8BEN tax treaties to net wire cents": "cx-partner-withholding-tax",
  "CPQ quote payment terms (Net 60/90, quarterly) to Finance approval routing": "cx-payment-terms-approval-gate",
  "Mixed-hazmat air outer box lines to IATA DGD Q-value <= 1.0 compliance math": "mfg-iata-dgd-qvalue-math",
  "Lithium-ion battery specs (Wh, cells, kg) to IATA PI 965-967 Section check": "mfg-iata-lithium-pi965-audit",
  "UN-spec IBC/drum/tank fleet CSV to 2.5-yr leakproof & 5-yr hydro expiry audit": "mfg-ibc-tank-hydrotest-expiry",
  "Ocean dangerous goods container manifest to IMDG 7.2 segregation audit": "mfg-imdg-container-segregate",
  "Freight quote line items + Incoterms 2020 rule to buyer/seller cost ledger": "mfg-incoterms-cost-risk-split",
  "Property purchase & expense inputs to NOI, cap rate, DSCR & CoC JSON": "rental-cap-rate-calc",
  "Deposit held + itemized repair invoices to statutory refund statement": "security-deposit-ledger",
  "Multi-channel iCal feeds (Airbnb/VRBO/Direct) to unified conflict-free .ics": "short-term-occupancy-calendar"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        key_hint = (" Exact keys: " + ", ".join(raw_pay.keys()) + ".") if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint}{key_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint}{key_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets." + key_hint]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
