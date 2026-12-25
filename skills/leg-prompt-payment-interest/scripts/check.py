#!/usr/bin/env python3
"""Clean-room independent verifier for leg-prompt-payment-interest."""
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
  "leg-prompt-payment-interest": "leg-prompt-payment-interest",
  "leg-ptab-ipr-wordcount-bar-qa": "leg-ptab-ipr-wordcount-bar-qa",
  "leg-public-transit-fta-clause": "leg-public-transit-fta-clause",
  "leg-public-works-bond-verify": "leg-public-works-bond-verify",
  "leg-puc-utility-outage-sla": "leg-puc-utility-outage-sla",
  "leg-qsbs-1202-eligibility-qa": "leg-qsbs-1202-eligibility-qa",
  "leg-redistricting-pop-deviation": "leg-redistricting-pop-deviation",
  "leg-reg-agent-sop-sla-audit": "leg-reg-agent-sop-sla-audit",
  "leg-rule-10b18-buyback-cap": "leg-rule-10b18-buyback-cap",
  "leg-rulemaking-comment-cluster": "leg-rulemaking-comment-cluster",
  "leg-sam-exclusions-fuzzy-clear": "leg-sam-exclusions-fuzzy-clear",
  "leg-sam-uei-cage-attest-check": "leg-sam-uei-cage-attest-check",
  "leg-sca-health-welfare-calc": "leg-sca-health-welfare-calc",
  "leg-sebi-eu-prospectus-exempt": "leg-sebi-eu-prospectus-exempt",
  "leg-sec-10k-exhibits-21-31-32": "leg-sec-10k-exhibits-21-31-32",
  "leg-sec-10k-xbrl-unit-scale-qa": "leg-sec-10k-xbrl-unit-scale-qa",
  "leg-sec-13h-large-trader-check": "leg-sec-13h-large-trader-check",
  "leg-sec-16-section16b-swing": "leg-sec-16-section16b-swing",
  "leg-sec-202a-director-indep": "leg-sec-202a-director-indep",
  "leg-sec-2a7-mmf-liquidity-calc": "leg-sec-2a7-mmf-liquidity-calc"
}
REQ_FIELDS = {
  "leg-prompt-payment-interest": [
    "invoice_date",
    "acceptance_date",
    "payment_date",
    "amount_cents",
    "rate_bp"
  ],
  "leg-ptab-ipr-wordcount-bar-qa": [
    "service_date",
    "filing_date",
    "total_words",
    "excluded_words"
  ],
  "leg-public-transit-fta-clause": [
    "clauses",
    "rolling_stock_pct",
    "quote_text"
  ],
  "leg-public-works-bond-verify": [
    "contract_cents",
    "bid_bond_cents",
    "perf_bond_cents",
    "payment_bond_cents",
    "surety_c570",
    "poa_date",
    "bond_date"
  ],
  "leg-puc-utility-outage-sla": [
    "total_customers"
  ],
  "leg-qsbs-1202-eligibility-qa": [
    "issuances"
  ],
  "leg-redistricting-pop-deviation": [
    "assignments"
  ],
  "leg-reg-agent-sop-sla-audit": [
    "sla_days",
    "sops"
  ],
  "leg-rule-10b18-buyback-cap": [
    "adtv",
    "trades"
  ],
  "leg-rulemaking-comment-cluster": [
    "comments"
  ],
  "leg-sam-exclusions-fuzzy-clear": [
    "entity_name",
    "tin",
    "officers"
  ],
  "leg-sam-uei-cage-attest-check": [
    "uei",
    "cage",
    "reg_status",
    "expiry_date",
    "bid_date",
    "exclusions"
  ],
  "leg-sca-health-welfare-calc": [
    "hw_rate_cents",
    "benefit_credit_cents"
  ],
  "leg-sebi-eu-prospectus-exempt": [
    "country",
    "non_qualified_count",
    "employee_exemption"
  ],
  "leg-sec-10k-exhibits-21-31-32": [
    "fy",
    "cy",
    "fdate",
    "ceo",
    "cfo",
    "ex21",
    "master"
  ],
  "leg-sec-10k-xbrl-unit-scale-qa": [
    "header_unit",
    "scale",
    "currency",
    "reporting_currency"
  ],
  "leg-sec-13h-large-trader-check": [
    "blotter_csv"
  ],
  "leg-sec-16-section16b-swing": [
    "trades_csv"
  ],
  "leg-sec-202a-director-indep": [
    "directors_csv"
  ],
  "leg-sec-2a7-mmf-liquidity-calc": [
    "holdings_csv"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-prompt-payment-interest": [
    "acceptance_date",
    "amount_cents",
    "invoice_date",
    "payment_date",
    "rate_bp"
  ],
  "leg-ptab-ipr-wordcount-bar-qa": [
    "excluded_words",
    "filing_date",
    "service_date",
    "total_words"
  ],
  "leg-public-transit-fta-clause": [
    "clauses",
    "quote_text",
    "rolling_stock_pct"
  ],
  "leg-public-works-bond-verify": [
    "bid_bond_cents",
    "bond_date",
    "contract_cents",
    "payment_bond_cents",
    "perf_bond_cents",
    "poa_date",
    "surety_c570"
  ],
  "leg-puc-utility-outage-sla": [
    "outages",
    "outages_csv",
    "total_customers"
  ],
  "leg-qsbs-1202-eligibility-qa": [
    "issuances",
    "issuances_csv"
  ],
  "leg-redistricting-pop-deviation": [
    "assignments",
    "assignments_csv"
  ],
  "leg-reg-agent-sop-sla-audit": [
    "sla_days",
    "sops",
    "sops_csv"
  ],
  "leg-rule-10b18-buyback-cap": [
    "adtv",
    "trades",
    "trades_csv"
  ],
  "leg-rulemaking-comment-cluster": [
    "comments"
  ],
  "leg-sam-exclusions-fuzzy-clear": [
    "entity_name",
    "exclusions",
    "exclusions_csv",
    "officers",
    "tin",
    "uei"
  ],
  "leg-sam-uei-cage-attest-check": [
    "bid_date",
    "cage",
    "exclusions",
    "expiry_date",
    "reg_status",
    "uei"
  ],
  "leg-sca-health-welfare-calc": [
    "benefit_credit_cents",
    "hours",
    "hours_csv",
    "hw_rate_cents"
  ],
  "leg-sebi-eu-prospectus-exempt": [
    "country",
    "employee_exemption",
    "non_qualified_count"
  ],
  "leg-sec-10k-exhibits-21-31-32": [
    "ceo",
    "cfo",
    "cy",
    "ex21",
    "fdate",
    "fy",
    "master"
  ],
  "leg-sec-10k-xbrl-unit-scale-qa": [
    "currency",
    "header_unit",
    "reporting_currency",
    "scale"
  ],
  "leg-sec-13h-large-trader-check": [
    "blotter",
    "blotter_csv"
  ],
  "leg-sec-16-section16b-swing": [
    "trades",
    "trades_csv"
  ],
  "leg-sec-202a-director-indep": [
    "directors",
    "directors_csv"
  ],
  "leg-sec-2a7-mmf-liquidity-calc": [
    "holdings",
    "holdings_csv"
  ]
}.items()}
CSV_MODES = {
  "leg-puc-utility-outage-sla": [
    "outages",
    "outages_csv"
  ],
  "leg-qsbs-1202-eligibility-qa": [
    "issuances",
    "issuances_csv"
  ],
  "leg-redistricting-pop-deviation": [
    "assignments",
    "assignments_csv"
  ],
  "leg-reg-agent-sop-sla-audit": [
    "sops",
    "sops_csv"
  ],
  "leg-rule-10b18-buyback-cap": [
    "trades",
    "trades_csv"
  ],
  "leg-sam-exclusions-fuzzy-clear": [
    "exclusions",
    "exclusions_csv"
  ],
  "leg-sca-health-welfare-calc": [
    "hours",
    "hours_csv"
  ],
  "leg-sec-13h-large-trader-check": [
    "blotter",
    "blotter_csv"
  ],
  "leg-sec-16-section16b-swing": [
    "trades",
    "trades_csv"
  ],
  "leg-sec-202a-director-indep": [
    "directors",
    "directors_csv"
  ],
  "leg-sec-2a7-mmf-liquidity-calc": [
    "holdings",
    "holdings_csv"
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
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    import datetime as _dt

    def fn_check_prompt_pay(tid, d, u):
        from datetime import date
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("invoice_date", "acceptance_date", "payment_date", "amount_cents", "rate_bp")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        idt = u.parse_date(d["invoice_date"])
        adt = u.parse_date(d["acceptance_date"])
        pdt = u.parse_date(d["payment_date"])
        if idt is None or adt is None or pdt is None:
            return u.inv(tid, "bad_field")
        cents = u.int_in(d["amount_cents"], 1, 10 ** 15)
        bps = u.int_in(d["rate_bp"], 0, 10000)
        if cents is None or bps is None:
            return u.inv(tid, "bad_value")
        base = idt.toordinal()
        if adt.toordinal() > base:
            base = adt.toordinal()
        due_ord = base + 30
        late = pdt.toordinal() - due_ord
        if late < 0:
            late = 0
        due = date.fromordinal(due_ord)
        interest = u.div_he(cents * bps * late, 3650000)
        return {"task_id": tid, "status": "valid", "due_date": due.isoformat(), "days_late": late, "interest_cents": interest}

    def fn_check_ptab_ipr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("service_date", "filing_date", "total_words", "excluded_words")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        s = u.parse_date(d["service_date"])
        f = u.parse_date(d["filing_date"])
        if s is None or f is None:
            return u.inv(tid, "bad_field")
        total = u.int_in(d["total_words"], 0, 10 ** 8)
        excl = u.int_in(d["excluded_words"], 0, 10 ** 8)
        if total is None or excl is None or excl > total:
            return u.inv(tid, "bad_value")
        ny = s.year + 1
        if s.month == 2 and s.day == 29:
            limit = s.__class__(ny, 2, 28)
        else:
            limit = s.__class__(ny, s.month, s.day)
        bar_ok = f <= limit
        body = total - excl
        word_ok = body <= 14000
        return {"task_id": tid, "status": "valid", "bar_ok": bar_ok, "body_words": body, "wordcount_ok": word_ok, "compliant": bool(bar_ok and word_ok)}

    def fn_check_fta_clause(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("clauses", "rolling_stock_pct", "quote_text")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        arr = d["clauses"]
        if not isinstance(arr, list):
            return u.inv(tid, "bad_field")
        for item in arr:
            if not isinstance(item, str):
                return u.inv(tid, "bad_field")
        reqs = ("buy_america", "ada", "drug_alcohol", "lobbying")
        for item in arr:
            if item not in reqs:
                return u.inv(tid, "bad_value")
        pct = u.int_in(d["rolling_stock_pct"], 0, 100)
        if pct is None:
            return u.inv(tid, "bad_value")
        txt = d["quote_text"]
        if not isinstance(txt, str):
            return u.inv(tid, "bad_field")
        if len(txt.strip()) == 0 or len(txt) > 1000:
            return u.inv(tid, "bad_value")
        have = set()
        for item in arr:
            have.add(item)
        missing_clauses = sorted([c for c in reqs if c not in have])
        quote_grounded = len(txt.strip()) > 0
        return {"task_id": tid, "status": "valid", "missing_clauses": missing_clauses, "rolling_stock_ok": pct >= 60, "quote_grounded": quote_grounded, "compliant": bool((not missing_clauses) and pct >= 60 and quote_grounded)}

    def fn_check_bond(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("contract_cents", "bid_bond_cents", "perf_bond_cents", "payment_bond_cents", "surety_c570", "poa_date", "bond_date")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        c = u.int_in(d["contract_cents"], 1, 10 ** 15)
        b = u.int_in(d["bid_bond_cents"], 0, 10 ** 15)
        pf = u.int_in(d["perf_bond_cents"], 0, 10 ** 15)
        pm = u.int_in(d["payment_bond_cents"], 0, 10 ** 15)
        if c is None or b is None or pf is None or pm is None:
            return u.inv(tid, "bad_value")
        pd = u.parse_date(d["poa_date"])
        bd = u.parse_date(d["bond_date"])
        if pd is None or bd is None:
            return u.inv(tid, "bad_field")
        raw = d["surety_c570"]
        if isinstance(raw, bool):
            listed = raw
        elif isinstance(raw, str):
            listed = u.csv_bool(raw)
            if listed is None:
                return u.inv(tid, "bad_value")
        else:
            return u.inv(tid, "bad_field")
        min_bid = u.div_he(c * 5, 100)
        amounts_ok = pf >= c and pm >= c and b >= min_bid
        penal_match = pf == pm
        poa_parity = pd == bd
        return {"task_id": tid, "status": "valid", "bond_amounts_ok": amounts_ok, "penal_sum_match": penal_match, "poa_date_parity": poa_parity, "surety_listed": listed, "compliant": bool(listed and amounts_ok and penal_match and poa_parity)}

    def fn_check_puc_outage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        cols = ("event_id", "customers_out", "minutes_out", "major", "report_delay_min")
        miss = []
        if "total_customers" not in d or d.get("total_customers") is None:
            miss.append("total_customers")
        use_j = "outages" in d and d.get("outages") is not None
        use_c = "outages_csv" in d and d.get("outages_csv") is not None
        if not use_j and not use_c:
            miss.append("outages")
        if miss:
            return u.need(tid, miss)
        tc = u.int_in(d["total_customers"], 1, 10 ** 9)
        if tc is None:
            return u.inv(tid, "bad_value")
        rows = []
        if use_c:
            raw = d["outages_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            data = u.parse_csv(raw, cols, 50)
            if data is None:
                return u.inv(tid, "bad_csv")
            if len(data) > 0 and isinstance(data[0], (list, tuple)) and tuple(data[0]) == cols:
                data = data[1:]
            if len(data) > 50:
                return u.inv(tid, "bad_csv")
            for row in data:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_csv")
                if not all(isinstance(cell, str) for cell in row):
                    return u.inv(tid, "bad_csv")
                eid = u.str_id(row[0])
                co = u.csv_int(row[1], 0, 10 ** 9)
                mo = u.csv_int(row[2], 0, 10 ** 6)
                mj = u.csv_bool(row[3])
                dl = u.csv_int(row[4], 0, 10 ** 6)
                if eid is None or co is None or mo is None or mj is None or dl is None:
                    return u.inv(tid, "bad_csv")
                rows.append((eid, co, mo, mj, dl))
        else:
            arr = d["outages"]
            if not isinstance(arr, list):
                return u.inv(tid, "bad_field")
            if len(arr) > 50:
                return u.inv(tid, "bad_value")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_field")
                for k in cols:
                    if k not in item:
                        return u.inv(tid, "bad_field")
                eid = u.str_id(item.get("event_id"))
                co = u.int_in(item.get("customers_out"), 0, 10 ** 9)
                mo = u.int_in(item.get("minutes_out"), 0, 10 ** 6)
                mraw = item.get("major")
                if isinstance(mraw, bool):
                    mj = mraw
                elif isinstance(mraw, str):
                    mj = u.csv_bool(mraw)
                else:
                    mj = None
                dl = u.int_in(item.get("report_delay_min"), 0, 10 ** 6)
                if eid is None or co is None or mo is None or mj is None or dl is None:
                    return u.inv(tid, "bad_field")
                rows.append((eid, co, mo, mj, dl))
        cm = 0
        ci = 0
        late = []
        for eid, co, mo, mj, dl in rows:
            cm += co * mo
            ci += co
            if mj and dl > 120:
                late.append(eid)
        late_sorted = sorted(late)
        return {"task_id": tid, "status": "valid", "customer_minutes": cm, "saidi": u.div_he(cm, tc), "saifi": u.div_he(ci * 1000, tc), "late_major_events": late_sorted, "compliant": len(late_sorted) == 0}

    CHECK_FNS = {
        "leg-prompt-payment-interest": fn_check_prompt_pay,
        "leg-ptab-ipr-wordcount-bar-qa": fn_check_ptab_ipr,
        "leg-public-transit-fta-clause": fn_check_fta_clause,
        "leg-public-works-bond-verify": fn_check_bond,
        "leg-puc-utility-outage-sla": fn_check_puc_outage,
    }
    return CHECK_FNS


def _init_b1():
    def c_qsbs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ji = d["issuances"] if "issuances" in d else None
        ci = d["issuances_csv"] if "issuances_csv" in d else None
        if ji is None and ci is None:
            return u.need(tid, ["issuances"])
        out = []
        if ji is not None:
            if not isinstance(ji, list):
                return u.inv(tid, "bad_type")
            if len(ji) == 0:
                return u.inv(tid, "no_rows")
            for it in ji:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                a = it.get("entity")
                b = it.get("original")
                c1 = u.int_in(it.get("gross_before"), 0, 1000000000000000)
                c2 = u.int_in(it.get("gross_after"), 0, 1000000000000000)
                d1 = u.parse_date(it.get("issue_date"))
                d2 = u.parse_date(it.get("as_of_date"))
                e = it.get("redemption")
                if not isinstance(a, str) or not isinstance(b, bool) or c1 is None or c2 is None or d1 is None or d2 is None or not isinstance(e, bool):
                    return u.inv(tid, "bad_row")
                out.append((a, b, c1, c2, d1, d2, e))
        else:
            tab = u.parse_csv(ci, ("entity", "original", "gross_before", "gross_after", "issue_date", "as_of_date", "redemption"), max_rows=50)
            if tab is None:
                return u.inv(tid, "bad_csv")
            if len(tab) == 0:
                return u.inv(tid, "no_rows")
            for r in tab:
                if len(r) != 7:
                    return u.inv(tid, "bad_row")
                b, c1, c2 = u.csv_bool(r[1]), u.csv_int(r[2], 0, 1000000000000000), u.csv_int(r[3], 0, 1000000000000000)
                d1, d2, e = u.parse_date(r[4]), u.parse_date(r[5]), u.csv_bool(r[6])
                if b is None or c1 is None or c2 is None or d1 is None or d2 is None or e is None:
                    return u.inv(tid, "bad_row")
                out.append((r[0], b, c1, c2, d1, d2, e))
        for a, b, c1, c2, d1, d2, e in out:
            if a != "C":
                return u.inv(tid, "bad_entity")
            if b is not True:
                return u.inv(tid, "not_original")
            if c1 > 50000000 or c2 > 75000000:
                return u.inv(tid, "gross_limit")
            try:
                lim = d1.replace(year=d1.year + 5)
            except ValueError:
                lim = d1.replace(year=d1.year + 5, day=28)
            if d2 < lim:
                return u.inv(tid, "holding_period")
            if e is True:
                return u.inv(tid, "redemption")
        return {"task_id": tid, "status": "valid", "eligible": True, "count": len(out)}

    def c_redistrict(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ji = d["assignments"] if "assignments" in d else None
        ci = d["assignments_csv"] if "assignments_csv" in d else None
        if ji is None and ci is None:
            return u.need(tid, ["assignments"])
        out = []
        if ji is not None:
            if not isinstance(ji, list):
                return u.inv(tid, "bad_type")
            if len(ji) == 0:
                return u.inv(tid, "no_rows")
            for it in ji:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                blk, dst = it.get("block"), it.get("district")
                p = u.int_in(it.get("pop"), 0, 1000000000000)
                if not isinstance(blk, str) or not isinstance(dst, str) or p is None:
                    return u.inv(tid, "bad_row")
                out.append((blk, p, dst))
        else:
            tab = u.parse_csv(ci, ("block", "pop", "district"), max_rows=50)
            if tab is None:
                return u.inv(tid, "bad_csv")
            if len(tab) == 0:
                return u.inv(tid, "no_rows")
            for r in tab:
                if len(r) != 3:
                    return u.inv(tid, "bad_row")
                p = u.csv_int(r[1], 0, 1000000000000)
                if p is None:
                    return u.inv(tid, "bad_row")
                out.append((r[0], p, r[2]))
        used, agg = set(), {}
        for blk, p, dst in out:
            if blk == "" or dst == "":
                return u.inv(tid, "unassigned")
            if blk in used:
                return u.inv(tid, "dup_block")
            used.add(blk)
            agg[dst] = agg.get(dst, 0) + p
        k = len(agg)
        if k == 0:
            return u.inv(tid, "no_rows")
        tot = sum(agg.values())
        ide = u.div_he(tot, k)
        if ide == 0:
            dv = 0
        else:
            worst = 0
            for s in agg.values():
                diff = s - ide
                if diff < 0:
                    diff = -diff
                if diff > worst:
                    worst = diff
            dv = u.div_he(worst * 100, ide)
        if dv > 10:
            return u.inv(tid, "dev_exceeded")
        return {"task_id": tid, "status": "valid", "districts": k, "max_dev_pct": dv, "within_5": dv <= 5}

    def c_sop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        sr = d["sla_days"] if "sla_days" in d else None
        ji = d["sops"] if "sops" in d else None
        ci = d["sops_csv"] if "sops_csv" in d else None
        need = []
        if sr is None:
            need.append("sla_days")
        if ji is None and ci is None:
            need.append("sops")
        if need:
            return u.need(tid, sorted(need))
        sla = u.int_in(sr, 1, 365)
        if sla is None:
            return u.inv(tid, "bad_sla")
        out = []
        if ji is not None:
            if not isinstance(ji, list):
                return u.inv(tid, "bad_type")
            if len(ji) == 0:
                return u.inv(tid, "no_rows")
            for it in ji:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                tk = it.get("ticket")
                r0, r1, r2 = u.parse_date(it.get("received")), u.parse_date(it.get("escalated")), u.parse_date(it.get("deadline"))
                if not isinstance(tk, str) or r0 is None or r1 is None or r2 is None:
                    return u.inv(tid, "bad_row")
                out.append((tk, r0, r1, r2))
        else:
            tab = u.parse_csv(ci, ("ticket", "received", "escalated", "deadline"), max_rows=50)
            if tab is None:
                return u.inv(tid, "bad_csv")
            if len(tab) == 0:
                return u.inv(tid, "no_rows")
            for r in tab:
                if len(r) != 4:
                    return u.inv(tid, "bad_row")
                r0, r1, r2 = u.parse_date(r[1]), u.parse_date(r[2]), u.parse_date(r[3])
                if r0 is None or r1 is None or r2 is None:
                    return u.inv(tid, "bad_row")
                out.append((r[0], r0, r1, r2))
        used, longest = set(), 0
        for tk, r0, r1, r2 in out:
            tidv = u.str_id(tk)
            if tidv is None:
                return u.inv(tid, "bad_ticket")
            if tidv in used:
                return u.inv(tid, "dup_ticket")
            used.add(tidv)
            if r1 < r0:
                return u.inv(tid, "sla_breach")
            gap = (r1 - r0).days
            if gap > 1:
                return u.inv(tid, "sla_breach")
            if r2.toordinal() != r1.toordinal() + sla:
                return u.inv(tid, "bad_deadline")
            if gap > longest:
                longest = gap
        return {"task_id": tid, "status": "valid", "count": len(out), "max_hours": longest * 24}

    def c_10b18(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ar = d["adtv"] if "adtv" in d else None
        ji = d["trades"] if "trades" in d else None
        ci = d["trades_csv"] if "trades_csv" in d else None
        need = []
        if ar is None:
            need.append("adtv")
        if ji is None and ci is None:
            need.append("trades")
        if need:
            return u.need(tid, sorted(need))
        adtv = u.int_in(ar, 1, 1000000000000000)
        if adtv is None:
            return u.inv(tid, "bad_adtv")
        out = []
        if ji is not None:
            if not isinstance(ji, list):
                return u.inv(tid, "bad_type")
            if len(ji) == 0:
                return u.inv(tid, "no_rows")
            for it in ji:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                br = it.get("broker")
                mn = u.int_in(it.get("minute"), 0, 1440)
                pr = u.int_in(it.get("price"), 0, 1000000000000000)
                bd = u.int_in(it.get("bid"), 0, 1000000000000000)
                ls = u.int_in(it.get("last"), 0, 1000000000000000)
                vl = u.int_in(it.get("volume"), 0, 1000000000000000)
                if not isinstance(br, str) or mn is None or pr is None or bd is None or ls is None or vl is None:
                    return u.inv(tid, "bad_row")
                out.append((br, mn, pr, bd, ls, vl))
        else:
            tab = u.parse_csv(ci, ("broker", "minute", "price", "bid", "last", "volume"), max_rows=50)
            if tab is None:
                return u.inv(tid, "bad_csv")
            if len(tab) == 0:
                return u.inv(tid, "no_rows")
            for r in tab:
                if len(r) != 6:
                    return u.inv(tid, "bad_row")
                mn, pr = u.csv_int(r[1], 0, 1440), u.csv_int(r[2], 0, 1000000000000000)
                bd, ls, vl = u.csv_int(r[3], 0, 1000000000000000), u.csv_int(r[4], 0, 1000000000000000), u.csv_int(r[5], 0, 1000000000000000)
                if mn is None or pr is None or bd is None or ls is None or vl is None:
                    return u.inv(tid, "bad_row")
                out.append((r[0], mn, pr, bd, ls, vl))
        bset, sumv = set(), 0
        for br, mn, pr, bd, ls, vl in out:
            bv = u.str_id(br)
            if bv is None:
                return u.inv(tid, "bad_broker")
            bset.add(bv)
            if len(bset) > 1:
                return u.inv(tid, "multi_broker")
            if mn < 1 or mn >= 360:
                return u.inv(tid, "bad_time")
            hi = bd if bd > ls else ls
            if pr > hi:
                return u.inv(tid, "bad_price")
            sumv += vl
        if sumv * 4 > adtv:
            return u.inv(tid, "volume_cap")
        return {"task_id": tid, "status": "valid", "volume": sumv, "cap": u.div_he(adtv, 4)}

    def c_comment(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        cs = d["comments"] if "comments" in d else None
        if cs is None:
            return u.need(tid, ["comments"])
        if not isinstance(cs, list):
            return u.inv(tid, "bad_type")
        if len(cs) == 0:
            return u.inv(tid, "no_comments")
        if len(cs) > 500:
            return u.inv(tid, "too_many")
        import hashlib
        ids, bucket, size = set(), {}, {}
        for it in cs:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_row")
            cid, txt = it.get("id"), it.get("text")
            if not isinstance(cid, str) or not isinstance(txt, str):
                return u.inv(tid, "bad_row")
            idv = u.str_id(cid)
            if idv is None:
                return u.inv(tid, "bad_id")
            if idv in ids:
                return u.inv(tid, "dup_id")
            ids.add(idv)
            s = "".join(ch for ch in txt.lower() if ch.isalnum() or ch.isspace())
            s = " ".join(s.split())
            if s == "":
                return u.inv(tid, "empty_text")
            hv = hashlib.sha256(s.encode("utf-8")).hexdigest()
            bucket[hv] = bucket.get(hv, 0) + 1
            size[hv] = len(s)
        n = len(cs)
        uniq = len(bucket)
        if sum(bucket.values()) != n:
            return u.inv(tid, "count_mismatch")
        sub = sum(1 for hv in bucket if size[hv] >= 20)
        return {"task_id": tid, "status": "valid", "total": n, "unique": uniq, "duplicates": n - uniq, "substantive_unique": sub}

    CHECK_FNS = {
        "leg-qsbs-1202-eligibility-qa": c_qsbs,
        "leg-redistricting-pop-deviation": c_redistrict,
        "leg-reg-agent-sop-sla-audit": c_sop,
        "leg-rule-10b18-buyback-cap": c_10b18,
        "leg-rulemaking-comment-cluster": c_comment,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_sam_exclusions(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for f in ("entity_name", "tin", "officers"):
            if f not in d or d[f] is None:
                miss.append(f)
        if "exclusions" not in d and "exclusions_csv" not in d:
            miss.append("exclusions")
        if miss:
            return u.need(tid, sorted(miss))
        ent, tin, offs = d.get("entity_name"), d.get("tin"), d.get("officers")
        if not isinstance(ent, str) or not ent.strip():
            return u.inv(tid, "bad_name")
        if not isinstance(tin, str) or not tin.strip():
            return u.inv(tid, "bad_tin")
        if not isinstance(offs, list):
            return u.inv(tid, "bad_officers")
        for o in offs:
            if not isinstance(o, str) or not o.strip():
                return u.inv(tid, "bad_officers")
        uei = d.get("uei", "")
        if uei is None:
            uei = ""
        if not isinstance(uei, str):
            return u.inv(tid, "bad_uei")
        rows_out = []
        hdr = ("seq", "name", "tin", "uei", "active")
        if "exclusions" in d and d["exclusions"] is not None:
            if not isinstance(d["exclusions"], list):
                return u.inv(tid, "bad_exclusions")
            for it in d["exclusions"]:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_exclusions")
                nm, rt, ru, ac = it.get("name"), it.get("tin", ""), it.get("uei", ""), it.get("active")
                if not isinstance(nm, str) or not nm.strip() or not isinstance(rt, str) or not isinstance(ru, str) or type(ac) is not bool:
                    return u.inv(tid, "bad_exclusions")
                rows_out.append((nm, rt, ru, ac))
        else:
            raw = d.get("exclusions_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_exclusions")
            rows = u.parse_csv(raw, hdr, max_rows=200)
            if rows is None:
                return u.inv(tid, "bad_exclusions")
            for row in rows:
                if not isinstance(row, list):
                    return u.inv(tid, "bad_exclusions")
                if len(row) == len(hdr) and all(isinstance(c, str) for c in row):
                    if tuple(c.strip().lower() for c in row) == tuple(h.lower() for h in hdr):
                        continue
                if len(row) != len(hdr) or not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "bad_exclusions")
                if u.csv_int(row[0], 1, 100000000) is None or not row[1].strip() or u.csv_bool(row[4]) is None:
                    return u.inv(tid, "bad_exclusions")
                rows_out.append((row[1].strip(), row[2], row[3], u.csv_bool(row[4])))
        def norm_name(s):
            return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in s).split())
        def norm_id(s):
            return "".join(ch.upper() for ch in s if ch.isalnum())
        bid_names = [ent] + offs
        bid_norm = [norm_name(x) for x in bid_names]
        bid_tok = [set(t for t in x.split() if len(t) >= 3) for x in bid_norm]
        tid_n, uid_n = norm_id(tin), norm_id(uei)
        ex_cnt = fz_cnt = rec_cnt = 0
        for nm, rt, ru, ac in rows_out:
            if ac is not True:
                continue
            rec_cnt += 1
            rn, rti, rui = norm_name(nm), norm_id(rt), norm_id(ru)
            rtk = set(t for t in rn.split() if len(t) >= 3)
            for idx, bn in enumerate(bid_norm):
                if bn == rn or (tid_n and rti and tid_n == rti) or (uid_n and rui and uid_n == rui):
                    ex_cnt += 1
                elif bid_tok[idx] & rtk:
                    fz_cnt += 1
        return {"task_id": tid, "status": "valid", "blocked": bool(ex_cnt or fz_cnt), "exact_matches": ex_cnt, "fuzzy_matches": fz_cnt, "names_checked": len(bid_names), "records_checked": rec_cnt}

    def fn_check_sam_uei(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("uei", "cage", "reg_status", "expiry_date", "bid_date", "exclusions")
        miss = []
        for f in req:
            if f not in d or d[f] is None:
                miss.append(f)
        if miss:
            return u.need(tid, sorted(miss))
        uei, cage, st = d.get("uei"), d.get("cage"), d.get("reg_status")
        if not isinstance(uei, str) or len(uei.strip()) != 12 or not uei.strip().isalnum():
            return u.inv(tid, "bad_uei")
        if not isinstance(cage, str) or len(cage.strip()) != 5 or not cage.strip().isalnum():
            return u.inv(tid, "bad_cage")
        if not isinstance(st, str):
            return u.inv(tid, "bad_status")
        sl = st.strip().lower()
        if sl not in ("active", "inactive", "suspended"):
            return u.inv(tid, "bad_status")
        exp = u.parse_date(d.get("expiry_date"))
        bid = u.parse_date(d.get("bid_date"))
        if exp is None or bid is None:
            return u.inv(tid, "bad_date")
        if not isinstance(d.get("exclusions"), list):
            return u.inv(tid, "bad_exclusions")
        active = 0
        for it in d["exclusions"]:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_exclusions")
            es, ed = it.get("status"), it.get("end_date", "")
            if ed is None:
                ed = ""
            if not isinstance(es, str) or not isinstance(ed, str):
                return u.inv(tid, "bad_exclusions")
            de = None
            if ed.strip():
                de = u.parse_date(ed)
                if de is None:
                    return u.inv(tid, "bad_exclusions")
            if es.strip().lower() == "active" and (de is None or de >= bid):
                active += 1
        reg_ok = sl == "active"
        exp_ok = bid <= exp
        return {"task_id": tid, "status": "valid", "clear": bool(reg_ok and exp_ok and active == 0), "active_exclusions": active, "expiry_ok": exp_ok, "registration_active": reg_ok}

    def fn_check_sca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for f in ("hw_rate_cents", "benefit_credit_cents"):
            if f not in d or d[f] is None:
                miss.append(f)
        if "hours" not in d and "hours_csv" not in d:
            miss.append("hours")
        if miss:
            return u.need(tid, sorted(miss))
        rate = u.int_in(d.get("hw_rate_cents"), 0, 100000000)
        if rate is None:
            return u.inv(tid, "bad_rate")
        credit = u.int_in(d.get("benefit_credit_cents"), 0, 1000000000000000)
        if credit is None:
            return u.inv(tid, "bad_credit")
        parsed = []
        hdr = ("employee_id", "week", "regular_hours", "eligible")
        if "hours" in d and d["hours"] is not None:
            if not isinstance(d["hours"], list):
                return u.inv(tid, "bad_hours")
            for it in d["hours"]:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_hours")
                eid, wk, rh, el = it.get("employee_id"), u.int_in(it.get("week"), 1, 53), u.int_in(it.get("regular_hours"), 0, 168), it.get("eligible")
                if not isinstance(eid, str) or not eid.strip() or wk is None or rh is None or type(el) is not bool:
                    return u.inv(tid, "bad_hours")
                parsed.append((eid.strip(), wk, rh, el))
        else:
            raw = d.get("hours_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_hours")
            rows = u.parse_csv(raw, hdr, max_rows=500)
            if rows is None:
                return u.inv(tid, "bad_hours")
            for row in rows:
                if not isinstance(row, list):
                    return u.inv(tid, "bad_hours")
                if len(row) == len(hdr) and all(isinstance(c, str) for c in row):
                    if tuple(c.strip().lower() for c in row) == tuple(h.lower() for h in hdr):
                        continue
                if len(row) != len(hdr) or not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "bad_hours")
                eid, wk, rh, el = row[0].strip(), u.csv_int(row[1], 1, 53), u.csv_int(row[2], 0, 168), u.csv_bool(row[3])
                if not eid or wk is None or rh is None or el is None:
                    return u.inv(tid, "bad_hours")
                parsed.append((eid, wk, rh, el))
        acc = {}
        for eid, wk, rh, el in parsed:
            if el is True:
                k = (eid, wk)
                acc[k] = acc.get(k, 0) + rh
        elig = 0
        for v in acc.values():
            elig += v if v <= 40 else 40
        due = elig * rate
        return {"task_id": tid, "status": "valid", "eligible_hours": elig, "fringe_due_cents": due, "credit_cents": credit, "reconcile_cents": due - credit}

    def fn_check_sebi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("country", "non_qualified_count", "employee_exemption")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, sorted(miss))
        country = d.get("country")
        if not isinstance(country, str):
            return u.inv(tid, "bad_country")
        c = country.strip().upper()
        if len(c) != 2 or not c.isascii() or not c.isalpha():
            return u.inv(tid, "bad_country")
        cnt = u.int_in(d.get("non_qualified_count"), 0, 1000000000)
        if cnt is None:
            return u.inv(tid, "bad_count")
        emp = d.get("employee_exemption")
        if type(emp) is not bool:
            return u.inv(tid, "bad_flag")
        gset = {"AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "LI", "NO", "GB", "UK", "CA", "AU"}
        g = c in gset
        th = bool(g and cnt < 150)
        ee = bool(g and emp)
        return {"task_id": tid, "status": "valid", "filing_required": bool(g and not th and not ee), "threshold_exempt": th, "employee_exempt": ee}

    def fn_check_sec10k(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("fy", "cy", "fdate", "ceo", "cfo", "ex21", "master")
        miss = [f for f in req if f not in d or d[f] is None]
        if miss:
            return u.need(tid, sorted(miss))
        fy = u.int_in(d.get("fy"), 1900, 2200)
        cy = u.int_in(d.get("cy"), 1900, 2200)
        if fy is None or cy is None:
            return u.inv(tid, "bad_year")
        fdt = u.parse_date(d.get("fdate"))
        ceo = u.parse_date(d.get("ceo"))
        cfo = u.parse_date(d.get("cfo"))
        if fdt is None or ceo is None or cfo is None:
            return u.inv(tid, "bad_date")
        ex21 = d.get("ex21")
        if not isinstance(ex21, list):
            return u.inv(tid, "bad_exhibit21")
        for x in ex21:
            if not isinstance(x, str) or not x.strip():
                return u.inv(tid, "bad_exhibit21")
        master = d.get("master")
        if not isinstance(master, list):
            return u.inv(tid, "bad_master")
        for m in master:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_master")
            nm, ac = m.get("name"), m.get("active")
            if not isinstance(nm, str) or not nm.strip() or type(ac) is not bool:
                return u.inv(tid, "bad_master")
        def norm_name(s):
            return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in s).split())
        ex_set = set(norm_name(x) for x in ex21)
        active_set = set(norm_name(m.get("name")) for m in master if m.get("active") is True)
        return {"task_id": tid, "status": "valid", "entity_parity": ex_set == active_set, "cert_period_ok": cy == fy, "cert_date_ok": ceo == cfo and ceo == fdt}

    CHECK_FNS = {
        "leg-sam-exclusions-fuzzy-clear": fn_check_sam_exclusions,
        "leg-sam-uei-cage-attest-check": fn_check_sam_uei,
        "leg-sca-health-welfare-calc": fn_check_sca,
        "leg-sebi-eu-prospectus-exempt": fn_check_sebi,
        "leg-sec-10k-exhibits-21-31-32": fn_check_sec10k,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_t1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("header_unit", "scale", "currency", "reporting_currency")
        missing = []
        for k in fields:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        header = d.get("header_unit")
        scale = d.get("scale")
        currency = d.get("currency")
        reporting = d.get("reporting_currency")
        if not isinstance(header, str) or not isinstance(currency, str) or not isinstance(reporting, str):
            return u.inv(tid, "bad_input")
        if isinstance(scale, bool):
            return u.inv(tid, "bad_input")
        s = u.int_in(scale, -3, 9)
        if s is None:
            return u.inv(tid, "bad_input")
        header_key = header.strip().lower()
        expected = {"thousandths": -3, "thousands": 3, "millions": 6, "billions": 9}
        if header_key not in expected or s not in (-3, 3, 6, 9):
            return u.inv(tid, "bad_input")
        cur = currency.strip()
        rep = reporting.strip()
        for code in (cur, rep):
            if len(code) != 3 or not code.isalpha() or not code.isupper():
                return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "scale_ok": s == expected[header_key], "currency_ok": cur == rep}

    def fn_check_t2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        cols = ("shares", "notional", "month_shares", "month_notional")
        raw = d.get("blotter_csv")
        alt = d.get("blotter")
        if raw is None and alt is None:
            return u.need(tid, ["blotter_csv"])
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, cols, 50)
        elif isinstance(alt, str):
            rows = u.parse_csv(alt, cols, 50)
        elif isinstance(alt, (list, tuple)):
            rows = []
            for entry in alt:
                if isinstance(entry, dict):
                    line = []
                    for c in cols:
                        x = entry.get(c)
                        if x is None:
                            line.append("")
                        elif isinstance(x, str):
                            line.append(x)
                        elif isinstance(x, bool):
                            line.append("true" if x else "false")
                        else:
                            line.append(str(x))
                    rows.append(line)
                elif isinstance(entry, (list, tuple)):
                    rows.append(list(entry))
                else:
                    return u.inv(tid, "bad_input")
        else:
            return u.inv(tid, "bad_input")
        if rows is None or len(rows) == 0:
            return u.inv(tid, "bad_input")
        totals = [0, 0, 0, 0]
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_input")
            for i in range(4):
                cell = row[i]
                if not isinstance(cell, str):
                    if isinstance(cell, bool):
                        cell = "true" if cell else "false"
                    elif cell is None:
                        cell = ""
                    else:
                        cell = str(cell)
                n = u.csv_int(cell, 0, 10**15)
                if n is None:
                    return u.inv(tid, "bad_input")
                totals[i] += n
        daily = totals[0] >= 2000000 or totals[1] >= 20000000
        monthly = totals[2] >= 20000000 or totals[3] >= 200000000
        return {"task_id": tid, "status": "valid", "daily_shares": totals[0], "daily_notional": totals[1],
                "month_shares": totals[2], "month_notional": totals[3], "daily_trigger": daily, "month_trigger": monthly,
                "form13h_required": daily or monthly}

    def fn_check_t3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        cols = ("date", "side", "shares", "price_cents", "exempt")
        raw = d.get("trades_csv")
        alt = d.get("trades")
        if raw is None and alt is None:
            return u.need(tid, ["trades_csv"])
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, cols, 50)
        elif isinstance(alt, str):
            rows = u.parse_csv(alt, cols, 50)
        elif isinstance(alt, (list, tuple)):
            rows = []
            for entry in alt:
                if isinstance(entry, dict):
                    line = []
                    for c in cols:
                        x = entry.get(c)
                        if x is None:
                            line.append("")
                        elif isinstance(x, str):
                            line.append(x)
                        elif isinstance(x, bool):
                            line.append("true" if x else "false")
                        else:
                            line.append(str(x))
                    rows.append(line)
                elif isinstance(entry, (list, tuple)):
                    rows.append(list(entry))
                else:
                    return u.inv(tid, "bad_input")
        else:
            return u.inv(tid, "bad_input")
        if rows is None or len(rows) == 0:
            return u.inv(tid, "bad_input")
        parsed = []
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 5:
                return u.inv(tid, "bad_input")
            out = []
            for value in row:
                if isinstance(value, str):
                    out.append(value)
                elif isinstance(value, bool):
                    out.append("true" if value else "false")
                elif value is None:
                    out.append("")
                else:
                    out.append(str(value))
            day = u.parse_date(out[0])
            side = u.str_id(out[1], 10)
            shares = u.csv_int(out[2], 1, 10**12)
            price = u.csv_int(out[3], 0, 10**12)
            exempt = u.csv_bool(out[4])
            if day is None or side is None or shares is None or price is None or exempt is None:
                return u.inv(tid, "bad_input")
            side_clean = side.strip().lower()
            if side_clean not in ("buy", "sell"):
                return u.inv(tid, "bad_input")
            parsed.append({"date": day, "side": side_clean, "shares": shares, "price": price, "exempt": exempt})
        def plus_six(dt):
            month = dt.month + 6
            year = dt.year + (month - 1) // 12
            mon = (month - 1) % 12 + 1
            leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
            dims = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
            return dt.replace(year=year, month=mon, day=min(dt.day, dims[mon - 1]))
        match = False
        recover = 0
        low = 0
        high = 0
        for buy in parsed:
            if buy["exempt"] or buy["side"] != "buy":
                continue
            for sell in parsed:
                if sell["exempt"] or sell["side"] != "sell":
                    continue
                if sell["date"] > buy["date"]:
                    within = sell["date"] < plus_six(buy["date"])
                else:
                    within = buy["date"] < plus_six(sell["date"])
                if not within:
                    continue
                diff = sell["price"] - buy["price"]
                if diff <= 0:
                    continue
                qty = min(buy["shares"], sell["shares"])
                profit = diff * qty
                if not match or profit > recover:
                    match = True
                    recover = profit
                    low = buy["price"]
                    high = sell["price"]
        return {"task_id": tid, "status": "valid", "matched": match, "low_buy_cents": low,
                "high_sell_cents": high, "recoverable_cents": recover}

    def fn_check_t4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        cols = ("director", "employed_3yr", "comp_120k", "auditor_partner", "biz_200k_5pct", "committee")
        raw = d.get("directors_csv")
        alt = d.get("directors")
        if raw is None and alt is None:
            return u.need(tid, ["directors_csv"])
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, cols, 50)
        elif isinstance(alt, str):
            rows = u.parse_csv(alt, cols, 50)
        elif isinstance(alt, (list, tuple)):
            rows = []
            for entry in alt:
                if isinstance(entry, dict):
                    line = []
                    for c in cols:
                        x = entry.get(c)
                        if x is None:
                            line.append("")
                        elif isinstance(x, str):
                            line.append(x)
                        elif isinstance(x, bool):
                            line.append("true" if x else "false")
                        else:
                            line.append(str(x))
                    rows.append(line)
                elif isinstance(entry, (list, tuple)):
                    rows.append(list(entry))
                else:
                    return u.inv(tid, "bad_input")
        else:
            return u.inv(tid, "bad_input")
        if rows is None or len(rows) == 0:
            return u.inv(tid, "bad_input")
        audit_ok = comp_ok = True
        audit_seen = comp_seen = False
        count = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 6:
                return u.inv(tid, "bad_input")
            vals = []
            for cell in row:
                if isinstance(cell, str):
                    vals.append(cell)
                elif isinstance(cell, bool):
                    vals.append("true" if cell else "false")
                elif cell is None:
                    vals.append("")
                else:
                    vals.append(str(cell))
            who = u.str_id(vals[0], 80)
            b1 = u.csv_bool(vals[1])
            b2 = u.csv_bool(vals[2])
            b3 = u.csv_bool(vals[3])
            b4 = u.csv_bool(vals[4])
            comm = u.str_id(vals[5], 20)
            if who is None or comm is None or b1 is None or b2 is None or b3 is None or b4 is None:
                return u.inv(tid, "bad_input")
            comm_n = comm.strip().lower()
            if comm_n not in ("audit", "comp", "both", "none"):
                return u.inv(tid, "bad_input")
            independent = not (b1 or b2 or b3 or b4)
            if independent:
                count += 1
            if comm_n in ("audit", "both"):
                audit_seen = True
                if not independent:
                    audit_ok = False
            if comm_n in ("comp", "both"):
                comp_seen = True
                if not independent:
                    comp_ok = False
        a_ok = audit_seen and audit_ok
        c_ok = comp_seen and comp_ok
        return {"task_id": tid, "status": "valid", "audit_independent": a_ok, "comp_independent": c_ok,
                "all_independent": a_ok and c_ok, "independent_count": count}

    def fn_check_t5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        cols = ("asset_type", "maturity_days", "amount")
        raw = d.get("holdings_csv")
        alt = d.get("holdings")
        if raw is None and alt is None:
            return u.need(tid, ["holdings_csv"])
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, cols, 50)
        elif isinstance(alt, str):
            rows = u.parse_csv(alt, cols, 50)
        elif isinstance(alt, (list, tuple)):
            rows = []
            for entry in alt:
                if isinstance(entry, dict):
                    line = []
                    for c in cols:
                        x = entry.get(c)
                        if x is None:
                            line.append("")
                        elif isinstance(x, str):
                            line.append(x)
                        elif isinstance(x, bool):
                            line.append("true" if x else "false")
                        else:
                            line.append(str(x))
                    rows.append(line)
                elif isinstance(entry, (list, tuple)):
                    rows.append(list(entry))
                else:
                    return u.inv(tid, "bad_input")
        else:
            return u.inv(tid, "bad_input")
        if rows is None or len(rows) == 0:
            return u.inv(tid, "bad_input")
        total = 0
        daily_total = 0
        weekly_total = 0
        weighted = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_input")
            vals = []
            for cell in row:
                if isinstance(cell, str):
                    vals.append(cell)
                elif isinstance(cell, bool):
                    vals.append("true" if cell else "false")
                elif cell is None:
                    vals.append("")
                else:
                    vals.append(str(cell))
            kind_raw = u.str_id(vals[0], 20)
            days = u.csv_int(vals[1], 0, 10000)
            amount = u.csv_int(vals[2], 1, 10**15)
            if kind_raw is None or days is None or amount is None:
                return u.inv(tid, "bad_input")
            kind = kind_raw.strip().lower()
            if kind not in ("cash", "treasury", "repo", "agency", "municipal", "corporate"):
                return u.inv(tid, "bad_input")
            total += amount
            weighted += amount * days
            daily = kind in ("cash", "treasury") or days <= 1
            weekly = daily or days <= 7 or (kind == "repo" and days <= 7) or (kind == "agency" and days <= 60)
            if daily:
                daily_total += amount
            if weekly:
                weekly_total += amount
        if total <= 0:
            return u.inv(tid, "bad_input")
        d_pct = u.div_he(daily_total * 100, total)
        w_pct = u.div_he(weekly_total * 100, total)
        wam = u.div_he(weighted, total)
        return {"task_id": tid, "status": "valid", "daily_pct": d_pct, "weekly_pct": w_pct,
                "wam_days": wam, "daily_ok": d_pct >= 25, "weekly_ok": w_pct >= 50, "wam_ok": wam <= 60}

    CHECK_FNS = {
        "leg-sec-10k-xbrl-unit-scale-qa": fn_check_t1,
        "leg-sec-13h-large-trader-check": fn_check_t2,
        "leg-sec-16-section16b-swing": fn_check_t3,
        "leg-sec-202a-director-indep": fn_check_t4,
        "leg-sec-2a7-mmf-liquidity-calc": fn_check_t5,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Agency vendor invoice receipt/acceptance dates to Prompt Payment interest": "leg-prompt-payment-interest",
  "PTAB Inter Partes Review petition draft + service date to 1yr & 14k check": "leg-ptab-ipr-wordcount-bar-qa",
  "Transit procurement contract text to FTA Buy America & Title VI checklist": "leg-public-transit-fta-clause",
  "Public construction contract + bid/perf/payment bonds to face-value audit": "leg-public-works-bond-verify",
  "Electric/telecom outage ticket CSV to PUC SAIDI/SAIFI & notice SLA JSON": "leg-puc-utility-outage-sla",
  "C-Corp stock issuance, balance sheet & redemption CSV to IRC 1202 QSBS": "leg-qsbs-1202-eligibility-qa",
  "Proposed district census-block assignment CSV to ideal-pop % deviation": "leg-redistricting-pop-deviation",
  "Registered agent Service of Process intake log CSV to 24h forwarding SLA": "leg-reg-agent-sop-sla-audit",
  "Daily share-repurchase execution CSV + 4-wk ADTV to Rule 10b-18 safe QA": "leg-rule-10b18-buyback-cap",
  "Agency NPRM public comment JSONL to form-letter cluster & unique count": "leg-rulemaking-comment-cluster",
  "Bidder officer/entity list vs SAM Exclusions CSV to clearance log JSON": "leg-sam-exclusions-fuzzy-clear",
  "Vendor bid packet + SAM.gov JSON export to UEI, CAGE & active-date audit": "leg-sam-uei-cage-attest-check",
  "Service Contract Act hours CSV + WD health-welfare rate to fringe tie-out": "leg-sca-health-welfare-calc",
  "Employee global equity plan grant counts by country to local filing gate": "leg-sebi-eu-prospectus-exempt",
  "SEC Form 10-K Exhibits 21, 23, 31 & 32 packet to subsidiary & SOX audit": "leg-sec-10k-exhibits-21-31-32",
  "SEC XBRL HTML/XML numeric table tags to scale-factor & unit consistency": "leg-sec-10k-xbrl-unit-scale-qa",
  "Daily NMS equity/option trading blotter CSV to SEC Rule 13h-1 Form 13H": "leg-sec-13h-large-trader-check",
  "Insider Form 4 buy/sell trades CSV to Section 16(b) 6-month short-swing": "leg-sec-16-section16b-swing",
  "Public company D&O questionnaire CSV to Nasdaq 5605 / NYSE 303A audit": "leg-sec-202a-director-indep",
  "Money-market fund holdings CSV to SEC Rule 2a-7 25% daily / 50% weekly": "leg-sec-2a7-mmf-liquidity-calc"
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
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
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
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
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
