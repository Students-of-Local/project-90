#!/usr/bin/env python3
"""Deterministic renderer for leg-prompt-payment-interest."""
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

    def fn_render_prompt_pay(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("invoice_date", "acceptance_date", "payment_date", "amount_cents", "rate_bp")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        inv = u.parse_date(d["invoice_date"])
        acc = u.parse_date(d["acceptance_date"])
        pay = u.parse_date(d["payment_date"])
        if inv is None or acc is None or pay is None:
            return u.inv(tid, "bad_field")
        amt = u.int_in(d["amount_cents"], 1, 10 ** 15)
        bp = u.int_in(d["rate_bp"], 0, 10000)
        if amt is None or bp is None:
            return u.inv(tid, "bad_value")
        start = inv if inv >= acc else acc
        due = start + timedelta(days=30)
        late = (pay - due).days
        if late < 0:
            late = 0
        interest = u.div_he(amt * bp * late, 3650000)
        return {"task_id": tid, "status": "valid", "due_date": due.isoformat(), "days_late": late, "interest_cents": interest}

    def fn_render_ptab_ipr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("service_date", "filing_date", "total_words", "excluded_words")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        sd = u.parse_date(d["service_date"])
        fd = u.parse_date(d["filing_date"])
        if sd is None or fd is None:
            return u.inv(tid, "bad_field")
        tw = u.int_in(d["total_words"], 0, 10 ** 8)
        ex = u.int_in(d["excluded_words"], 0, 10 ** 8)
        if tw is None or ex is None or ex > tw:
            return u.inv(tid, "bad_value")
        y = sd.year + 1
        try:
            anniv = sd.replace(year=y)
        except ValueError:
            anniv = sd.replace(year=y, day=28)
        bar_ok = fd <= anniv
        body = tw - ex
        word_ok = body <= 14000
        return {"task_id": tid, "status": "valid", "bar_ok": bar_ok, "body_words": body, "wordcount_ok": word_ok, "compliant": bool(bar_ok and word_ok)}

    def fn_render_fta_clause(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("clauses", "rolling_stock_pct", "quote_text")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        cl = d["clauses"]
        if not isinstance(cl, list):
            return u.inv(tid, "bad_field")
        for x in cl:
            if not isinstance(x, str):
                return u.inv(tid, "bad_field")
        allowed = ("buy_america", "ada", "drug_alcohol", "lobbying")
        for x in cl:
            if x not in allowed:
                return u.inv(tid, "bad_value")
        pct = u.int_in(d["rolling_stock_pct"], 0, 100)
        if pct is None:
            return u.inv(tid, "bad_value")
        qt = d["quote_text"]
        if not isinstance(qt, str):
            return u.inv(tid, "bad_field")
        if len(qt.strip()) == 0 or len(qt) > 1000:
            return u.inv(tid, "bad_value")
        present = set(cl)
        missing_clauses = sorted([c for c in allowed if c not in present])
        quote_grounded = len(qt.strip()) > 0
        return {"task_id": tid, "status": "valid", "missing_clauses": missing_clauses, "rolling_stock_ok": pct >= 60, "quote_grounded": quote_grounded, "compliant": bool((not missing_clauses) and pct >= 60 and quote_grounded)}

    def fn_render_bond(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("contract_cents", "bid_bond_cents", "perf_bond_cents", "payment_bond_cents", "surety_c570", "poa_date", "bond_date")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        contract = u.int_in(d["contract_cents"], 1, 10 ** 15)
        bid = u.int_in(d["bid_bond_cents"], 0, 10 ** 15)
        perf = u.int_in(d["perf_bond_cents"], 0, 10 ** 15)
        payment = u.int_in(d["payment_bond_cents"], 0, 10 ** 15)
        if contract is None or bid is None or perf is None or payment is None:
            return u.inv(tid, "bad_value")
        poa = u.parse_date(d["poa_date"])
        bond = u.parse_date(d["bond_date"])
        if poa is None or bond is None:
            return u.inv(tid, "bad_field")
        sv = d["surety_c570"]
        if isinstance(sv, bool):
            listed = sv
        elif isinstance(sv, str):
            listed = u.csv_bool(sv)
            if listed is None:
                return u.inv(tid, "bad_value")
        else:
            return u.inv(tid, "bad_field")
        threshold = u.div_he(contract * 5, 100)
        amounts_ok = perf >= contract and payment >= contract and bid >= threshold
        penal_match = perf == payment
        poa_parity = poa == bond
        return {"task_id": tid, "status": "valid", "bond_amounts_ok": amounts_ok, "penal_sum_match": penal_match, "poa_date_parity": poa_parity, "surety_listed": listed, "compliant": bool(listed and amounts_ok and penal_match and poa_parity)}

    def fn_render_puc_outage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        header = ("event_id", "customers_out", "minutes_out", "major", "report_delay_min")
        miss = []
        if "total_customers" not in d or d.get("total_customers") is None:
            miss.append("total_customers")
        has_json = "outages" in d and d.get("outages") is not None
        has_csv = "outages_csv" in d and d.get("outages_csv") is not None
        if not has_json and not has_csv:
            miss.append("outages")
        if miss:
            return u.need(tid, miss)
        tc = u.int_in(d["total_customers"], 1, 10 ** 9)
        if tc is None:
            return u.inv(tid, "bad_value")
        rows = []
        if has_csv:
            raw = d["outages_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, header, 50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if len(parsed) > 0 and isinstance(parsed[0], (list, tuple)) and tuple(parsed[0]) == header:
                parsed = parsed[1:]
            if len(parsed) > 50:
                return u.inv(tid, "bad_csv")
            for row in parsed:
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
                for k in header:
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

    RENDER_FNS = {
        "leg-prompt-payment-interest": fn_render_prompt_pay,
        "leg-ptab-ipr-wordcount-bar-qa": fn_render_ptab_ipr,
        "leg-public-transit-fta-clause": fn_render_fta_clause,
        "leg-public-works-bond-verify": fn_render_bond,
        "leg-puc-utility-outage-sla": fn_render_puc_outage,
    }
    return RENDER_FNS


def _init_b1():
    def r_qsbs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        j = d.get("issuances") if "issuances" in d else None
        c = d.get("issuances_csv") if "issuances_csv" in d else None
        if j is None and c is None:
            return u.need(tid, ["issuances"])
        rows = []
        if j is not None:
            if not isinstance(j, list):
                return u.inv(tid, "bad_type")
            if not j:
                return u.inv(tid, "no_rows")
            for x in j:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_row")
                ent, orig, red = x.get("entity"), x.get("original"), x.get("redemption")
                gb = u.int_in(x.get("gross_before"), 0, 1000000000000000)
                ga = u.int_in(x.get("gross_after"), 0, 1000000000000000)
                idt = u.parse_date(x.get("issue_date"))
                adt = u.parse_date(x.get("as_of_date"))
                if not isinstance(ent, str) or not isinstance(orig, bool) or gb is None or ga is None or idt is None or adt is None or not isinstance(red, bool):
                    return u.inv(tid, "bad_row")
                rows.append((ent, orig, gb, ga, idt, adt, red))
        else:
            ps = u.parse_csv(c, ("entity", "original", "gross_before", "gross_after", "issue_date", "as_of_date", "redemption"), max_rows=50)
            if ps is None:
                return u.inv(tid, "bad_csv")
            if not ps:
                return u.inv(tid, "no_rows")
            for r in ps:
                if len(r) != 7:
                    return u.inv(tid, "bad_row")
                orig, gb, ga = u.csv_bool(r[1]), u.csv_int(r[2], 0, 1000000000000000), u.csv_int(r[3], 0, 1000000000000000)
                idt, adt, red = u.parse_date(r[4]), u.parse_date(r[5]), u.csv_bool(r[6])
                if orig is None or gb is None or ga is None or idt is None or adt is None or red is None:
                    return u.inv(tid, "bad_row")
                rows.append((r[0], orig, gb, ga, idt, adt, red))
        for ent, orig, gb, ga, idt, adt, red in rows:
            if ent != "C":
                return u.inv(tid, "bad_entity")
            if not orig:
                return u.inv(tid, "not_original")
            if gb > 50000000 or ga > 75000000:
                return u.inv(tid, "gross_limit")
            try:
                target = idt.replace(year=idt.year + 5)
            except ValueError:
                target = idt.replace(year=idt.year + 5, day=28)
            if adt < target:
                return u.inv(tid, "holding_period")
            if red:
                return u.inv(tid, "redemption")
        return {"task_id": tid, "status": "valid", "eligible": True, "count": len(rows)}

    def r_redistrict(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        j = d.get("assignments") if "assignments" in d else None
        c = d.get("assignments_csv") if "assignments_csv" in d else None
        if j is None and c is None:
            return u.need(tid, ["assignments"])
        rows = []
        if j is not None:
            if not isinstance(j, list):
                return u.inv(tid, "bad_type")
            if not j:
                return u.inv(tid, "no_rows")
            for x in j:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_row")
                b, dist = x.get("block"), x.get("district")
                pop = u.int_in(x.get("pop"), 0, 1000000000000)
                if not isinstance(b, str) or not isinstance(dist, str) or pop is None:
                    return u.inv(tid, "bad_row")
                rows.append((b, pop, dist))
        else:
            ps = u.parse_csv(c, ("block", "pop", "district"), max_rows=50)
            if ps is None:
                return u.inv(tid, "bad_csv")
            if not ps:
                return u.inv(tid, "no_rows")
            for r in ps:
                if len(r) != 3:
                    return u.inv(tid, "bad_row")
                pop = u.csv_int(r[1], 0, 1000000000000)
                if pop is None:
                    return u.inv(tid, "bad_row")
                rows.append((r[0], pop, r[2]))
        seen, sums = set(), {}
        for b, pop, dist in rows:
            if not b or not dist:
                return u.inv(tid, "unassigned")
            if b in seen:
                return u.inv(tid, "dup_block")
            seen.add(b)
            sums[dist] = sums.get(dist, 0) + pop
        n = len(sums)
        if n == 0:
            return u.inv(tid, "no_rows")
        total = sum(sums.values())
        ideal = u.div_he(total, n)
        if ideal == 0:
            dev = 0
        else:
            mx = 0
            for s in sums.values():
                a = s - ideal
                if a < 0:
                    a = -a
                if a > mx:
                    mx = a
            dev = u.div_he(mx * 100, ideal)
        if dev > 10:
            return u.inv(tid, "dev_exceeded")
        return {"task_id": tid, "status": "valid", "districts": n, "max_dev_pct": dev, "within_5": dev <= 5}

    def r_sop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        sr = d.get("sla_days") if "sla_days" in d else None
        j = d.get("sops") if "sops" in d else None
        c = d.get("sops_csv") if "sops_csv" in d else None
        miss = []
        if sr is None:
            miss.append("sla_days")
        if j is None and c is None:
            miss.append("sops")
        if miss:
            return u.need(tid, sorted(miss))
        sla = u.int_in(sr, 1, 365)
        if sla is None:
            return u.inv(tid, "bad_sla")
        rows = []
        if j is not None:
            if not isinstance(j, list):
                return u.inv(tid, "bad_type")
            if not j:
                return u.inv(tid, "no_rows")
            for x in j:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_row")
                t = x.get("ticket")
                rec, esc, dl = u.parse_date(x.get("received")), u.parse_date(x.get("escalated")), u.parse_date(x.get("deadline"))
                if not isinstance(t, str) or rec is None or esc is None or dl is None:
                    return u.inv(tid, "bad_row")
                rows.append((t, rec, esc, dl))
        else:
            ps = u.parse_csv(c, ("ticket", "received", "escalated", "deadline"), max_rows=50)
            if ps is None:
                return u.inv(tid, "bad_csv")
            if not ps:
                return u.inv(tid, "no_rows")
            for r in ps:
                if len(r) != 4:
                    return u.inv(tid, "bad_row")
                rec, esc, dl = u.parse_date(r[1]), u.parse_date(r[2]), u.parse_date(r[3])
                if rec is None or esc is None or dl is None:
                    return u.inv(tid, "bad_row")
                rows.append((r[0], rec, esc, dl))
        seen, maxd = set(), 0
        for t, rec, esc, dl in rows:
            tv = u.str_id(t)
            if tv is None:
                return u.inv(tid, "bad_ticket")
            if tv in seen:
                return u.inv(tid, "dup_ticket")
            seen.add(tv)
            if esc < rec:
                return u.inv(tid, "sla_breach")
            diff = (esc - rec).days
            if diff > 1:
                return u.inv(tid, "sla_breach")
            if dl.toordinal() != esc.toordinal() + sla:
                return u.inv(tid, "bad_deadline")
            if diff > maxd:
                maxd = diff
        return {"task_id": tid, "status": "valid", "count": len(rows), "max_hours": maxd * 24}

    def r_10b18(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        ar = d.get("adtv") if "adtv" in d else None
        j = d.get("trades") if "trades" in d else None
        c = d.get("trades_csv") if "trades_csv" in d else None
        miss = []
        if ar is None:
            miss.append("adtv")
        if j is None and c is None:
            miss.append("trades")
        if miss:
            return u.need(tid, sorted(miss))
        adtv = u.int_in(ar, 1, 1000000000000000)
        if adtv is None:
            return u.inv(tid, "bad_adtv")
        rows = []
        if j is not None:
            if not isinstance(j, list):
                return u.inv(tid, "bad_type")
            if not j:
                return u.inv(tid, "no_rows")
            for x in j:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_row")
                br = x.get("broker")
                mn = u.int_in(x.get("minute"), 0, 1440)
                pr = u.int_in(x.get("price"), 0, 1000000000000000)
                bd = u.int_in(x.get("bid"), 0, 1000000000000000)
                ls = u.int_in(x.get("last"), 0, 1000000000000000)
                vl = u.int_in(x.get("volume"), 0, 1000000000000000)
                if not isinstance(br, str) or mn is None or pr is None or bd is None or ls is None or vl is None:
                    return u.inv(tid, "bad_row")
                rows.append((br, mn, pr, bd, ls, vl))
        else:
            ps = u.parse_csv(c, ("broker", "minute", "price", "bid", "last", "volume"), max_rows=50)
            if ps is None:
                return u.inv(tid, "bad_csv")
            if not ps:
                return u.inv(tid, "no_rows")
            for r in ps:
                if len(r) != 6:
                    return u.inv(tid, "bad_row")
                mn, pr = u.csv_int(r[1], 0, 1440), u.csv_int(r[2], 0, 1000000000000000)
                bd, ls, vl = u.csv_int(r[3], 0, 1000000000000000), u.csv_int(r[4], 0, 1000000000000000), u.csv_int(r[5], 0, 1000000000000000)
                if mn is None or pr is None or bd is None or ls is None or vl is None:
                    return u.inv(tid, "bad_row")
                rows.append((r[0], mn, pr, bd, ls, vl))
        brokers, total = set(), 0
        for br, mn, pr, bd, ls, vl in rows:
            bv = u.str_id(br)
            if bv is None:
                return u.inv(tid, "bad_broker")
            brokers.add(bv)
            if len(brokers) > 1:
                return u.inv(tid, "multi_broker")
            if mn < 1 or mn >= 360:
                return u.inv(tid, "bad_time")
            if pr > (bd if bd > ls else ls):
                return u.inv(tid, "bad_price")
            total += vl
        if total * 4 > adtv:
            return u.inv(tid, "volume_cap")
        return {"task_id": tid, "status": "valid", "volume": total, "cap": u.div_he(adtv, 4)}

    def r_comment(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        cs = d.get("comments") if "comments" in d else None
        if cs is None:
            return u.need(tid, ["comments"])
        if not isinstance(cs, list):
            return u.inv(tid, "bad_type")
        if not cs:
            return u.inv(tid, "no_comments")
        if len(cs) > 500:
            return u.inv(tid, "too_many")
        import hashlib
        seen, counts, lens = set(), {}, {}
        for x in cs:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_row")
            cid, txt = x.get("id"), x.get("text")
            if not isinstance(cid, str) or not isinstance(txt, str):
                return u.inv(tid, "bad_row")
            idv = u.str_id(cid)
            if idv is None:
                return u.inv(tid, "bad_id")
            if idv in seen:
                return u.inv(tid, "dup_id")
            seen.add(idv)
            norm = "".join(ch for ch in txt.lower() if ch.isalnum() or ch.isspace())
            norm = " ".join(norm.split())
            if norm == "":
                return u.inv(tid, "empty_text")
            h = hashlib.sha256(norm.encode("utf-8")).hexdigest()
            counts[h] = counts.get(h, 0) + 1
            lens[h] = len(norm)
        total = len(cs)
        unique = len(counts)
        if sum(counts.values()) != total:
            return u.inv(tid, "count_mismatch")
        subs = sum(1 for h in counts if lens[h] >= 20)
        return {"task_id": tid, "status": "valid", "total": total, "unique": unique, "duplicates": total - unique, "substantive_unique": subs}

    RENDER_FNS = {
        "leg-qsbs-1202-eligibility-qa": r_qsbs,
        "leg-redistricting-pop-deviation": r_redistrict,
        "leg-reg-agent-sop-sla-audit": r_sop,
        "leg-rule-10b18-buyback-cap": r_10b18,
        "leg-rulemaking-comment-cluster": r_comment,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_sam_exclusions(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("entity_name", "tin", "officers") if f not in d or d[f] is None]
        if "exclusions" not in d and "exclusions_csv" not in d:
            missing.append("exclusions")
        if missing:
            return u.need(tid, sorted(missing))
        entity = d.get("entity_name")
        if not isinstance(entity, str) or not entity.strip():
            return u.inv(tid, "bad_name")
        tin = d.get("tin")
        if not isinstance(tin, str) or not tin.strip():
            return u.inv(tid, "bad_tin")
        officers = d.get("officers")
        if not isinstance(officers, list):
            return u.inv(tid, "bad_officers")
        for o in officers:
            if not isinstance(o, str) or not o.strip():
                return u.inv(tid, "bad_officers")
        uei = d.get("uei", "")
        if uei is None:
            uei = ""
        if not isinstance(uei, str):
            return u.inv(tid, "bad_uei")
        recs = []
        hdr = ("seq", "name", "tin", "uei", "active")
        if "exclusions" in d and d["exclusions"] is not None:
            ex = d["exclusions"]
            if not isinstance(ex, list):
                return u.inv(tid, "bad_exclusions")
            for it in ex:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_exclusions")
                nm, rt, ru, ac = it.get("name"), it.get("tin", ""), it.get("uei", ""), it.get("active")
                if not isinstance(nm, str) or not nm.strip() or not isinstance(rt, str) or not isinstance(ru, str) or type(ac) is not bool:
                    return u.inv(tid, "bad_exclusions")
                recs.append((nm, rt, ru, ac))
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
                seq = u.csv_int(row[0], 1, 100000000)
                nm = row[1].strip()
                ac = u.csv_bool(row[4])
                if seq is None or not nm or ac is None:
                    return u.inv(tid, "bad_exclusions")
                recs.append((nm, row[2], row[3], ac))
        def nn(s):
            return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in s).split())
        def ni(s):
            return "".join(ch.upper() for ch in s if ch.isalnum())
        names = [entity] + officers
        bnames = [nn(x) for x in names]
        btoks = [set(t for t in x.split() if len(t) >= 3) for x in bnames]
        tin_n, uei_n = ni(tin), ni(uei)
        exact = fuzzy = active = 0
        for nm, rt, ru, ac in recs:
            if ac is not True:
                continue
            active += 1
            rname, rtin, ruei = nn(nm), ni(rt), ni(ru)
            rtoks = set(t for t in rname.split() if len(t) >= 3)
            for i in range(len(bnames)):
                hit = bnames[i] == rname or (tin_n and rtin and tin_n == rtin) or (uei_n and ruei and uei_n == ruei)
                if hit:
                    exact += 1
                elif btoks[i] & rtoks:
                    fuzzy += 1
        return {"task_id": tid, "status": "valid", "blocked": exact > 0 or fuzzy > 0, "exact_matches": exact, "fuzzy_matches": fuzzy, "names_checked": len(names), "records_checked": active}

    def fn_render_sam_uei(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("uei", "cage", "reg_status", "expiry_date", "bid_date", "exclusions")
        miss = [f for f in req if f not in d or d[f] is None]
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
        ex = d.get("exclusions")
        if not isinstance(ex, list):
            return u.inv(tid, "bad_exclusions")
        act_cnt = 0
        for it in ex:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_exclusions")
            es, ed = it.get("status"), it.get("end_date", "")
            if ed is None:
                ed = ""
            if not isinstance(es, str) or not isinstance(ed, str):
                return u.inv(tid, "bad_exclusions")
            dend = None
            if ed.strip():
                dend = u.parse_date(ed)
                if dend is None:
                    return u.inv(tid, "bad_exclusions")
            if es.strip().lower() == "active" and (dend is None or dend >= bid):
                act_cnt += 1
        reg_ok = sl == "active"
        exp_ok = bid <= exp
        return {"task_id": tid, "status": "valid", "clear": reg_ok and exp_ok and act_cnt == 0, "active_exclusions": act_cnt, "expiry_ok": exp_ok, "registration_active": reg_ok}

    def fn_render_sca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [f for f in ("hw_rate_cents", "benefit_credit_cents") if f not in d or d[f] is None]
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
        rows_out = []
        hdr = ("employee_id", "week", "regular_hours", "eligible")
        if "hours" in d and d["hours"] is not None:
            hrs = d["hours"]
            if not isinstance(hrs, list):
                return u.inv(tid, "bad_hours")
            for it in hrs:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_hours")
                eid = it.get("employee_id")
                wk = u.int_in(it.get("week"), 1, 53)
                rh = u.int_in(it.get("regular_hours"), 0, 168)
                el = it.get("eligible")
                if not isinstance(eid, str) or not eid.strip() or wk is None or rh is None or type(el) is not bool:
                    return u.inv(tid, "bad_hours")
                rows_out.append((eid.strip(), wk, rh, el))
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
                eid = row[0].strip()
                wk = u.csv_int(row[1], 1, 53)
                rh = u.csv_int(row[2], 0, 168)
                el = u.csv_bool(row[3])
                if not eid or wk is None or rh is None or el is None:
                    return u.inv(tid, "bad_hours")
                rows_out.append((eid, wk, rh, el))
        totals = {}
        for eid, wk, rh, el in rows_out:
            if el is True:
                key = (eid, wk)
                totals[key] = totals.get(key, 0) + rh
        eligible_hours = sum(min(v, 40) for v in totals.values())
        due = eligible_hours * rate
        return {"task_id": tid, "status": "valid", "eligible_hours": eligible_hours, "fringe_due_cents": due, "credit_cents": credit, "reconcile_cents": due - credit}

    def fn_render_sebi(tid, d, u):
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
        gated = ("AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "GR", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "LI", "NO", "GB", "UK", "CA", "AU")
        is_gated = c in gated
        thr = is_gated and cnt < 150
        emp_ex = is_gated and emp
        return {"task_id": tid, "status": "valid", "filing_required": bool(is_gated and not thr and not emp_ex), "threshold_exempt": thr, "employee_exempt": emp_ex}

    def fn_render_sec10k(tid, d, u):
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
        def norm(s):
            return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in s).split())
        eset = set(norm(x) for x in ex21)
        mset = set(norm(m.get("name")) for m in master if m.get("active") is True)
        return {"task_id": tid, "status": "valid", "entity_parity": eset == mset, "cert_period_ok": cy == fy, "cert_date_ok": ceo == cfo and ceo == fdt}

    RENDER_FNS = {
        "leg-sam-exclusions-fuzzy-clear": fn_render_sam_exclusions,
        "leg-sam-uei-cage-attest-check": fn_render_sam_uei,
        "leg-sca-health-welfare-calc": fn_render_sca,
        "leg-sebi-eu-prospectus-exempt": fn_render_sebi,
        "leg-sec-10k-exhibits-21-31-32": fn_render_sec10k,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_t1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("header_unit", "scale", "currency", "reporting_currency")
        miss = sorted([k for k in req if k not in d or d.get(k) is None])
        if miss:
            return u.need(tid, miss)
        hu, sc, cur, rep = d.get("header_unit"), d.get("scale"), d.get("currency"), d.get("reporting_currency")
        if not isinstance(hu, str) or not isinstance(cur, str) or not isinstance(rep, str):
            return u.inv(tid, "bad_input")
        scv = u.int_in(sc, -3, 9)
        if scv is None or isinstance(sc, bool):
            return u.inv(tid, "bad_input")
        hu_n, cur_n, rep_n = hu.strip().lower(), cur.strip(), rep.strip()
        scale_map = {"thousandths": -3, "thousands": 3, "millions": 6, "billions": 9}
        if hu_n not in scale_map or scv not in (-3, 3, 6, 9):
            return u.inv(tid, "bad_input")
        if len(cur_n) != 3 or not cur_n.isalpha() or not cur_n.isupper():
            return u.inv(tid, "bad_input")
        if len(rep_n) != 3 or not rep_n.isalpha() or not rep_n.isupper():
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "scale_ok": scv == scale_map[hu_n], "currency_ok": cur_n == rep_n}

    def fn_render_t2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("shares", "notional", "month_shares", "month_notional")
        raw, alt = d.get("blotter_csv"), d.get("blotter")
        if raw is None and alt is None:
            return u.need(tid, ["blotter_csv"])
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, hdr, 50)
        elif isinstance(alt, str):
            rows = u.parse_csv(alt, hdr, 50)
        elif isinstance(alt, (list, tuple)):
            rows = []
            for item in alt:
                if isinstance(item, dict):
                    row = []
                    for k in hdr:
                        v = item.get(k)
                        if v is None:
                            row.append("")
                        elif isinstance(v, str):
                            row.append(v)
                        elif isinstance(v, bool):
                            row.append("true" if v else "false")
                        else:
                            row.append(str(v))
                    rows.append(row)
                elif isinstance(item, (list, tuple)):
                    rows.append(list(item))
                else:
                    return u.inv(tid, "bad_input")
        else:
            return u.inv(tid, "bad_input")
        if rows is None or len(rows) == 0:
            return u.inv(tid, "bad_input")
        ds = dn = ms = mn = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 4:
                return u.inv(tid, "bad_input")
            vals = []
            for c in row:
                if not isinstance(c, str):
                    if isinstance(c, bool):
                        c = "true" if c else "false"
                    elif c is None:
                        c = ""
                    else:
                        c = str(c)
                v = u.csv_int(c, 0, 10**15)
                if v is None:
                    return u.inv(tid, "bad_input")
                vals.append(v)
            ds += vals[0]
            dn += vals[1]
            ms += vals[2]
            mn += vals[3]
        daily = ds >= 2000000 or dn >= 20000000
        monthly = ms >= 20000000 or mn >= 200000000
        return {"task_id": tid, "status": "valid", "daily_shares": ds, "daily_notional": dn, "month_shares": ms,
                "month_notional": mn, "daily_trigger": daily, "month_trigger": monthly, "form13h_required": daily or monthly}

    def fn_render_t3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("date", "side", "shares", "price_cents", "exempt")
        raw, alt = d.get("trades_csv"), d.get("trades")
        if raw is None and alt is None:
            return u.need(tid, ["trades_csv"])
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, hdr, 50)
        elif isinstance(alt, str):
            rows = u.parse_csv(alt, hdr, 50)
        elif isinstance(alt, (list, tuple)):
            rows = []
            for item in alt:
                if isinstance(item, dict):
                    row = []
                    for k in hdr:
                        v = item.get(k)
                        if v is None:
                            row.append("")
                        elif isinstance(v, str):
                            row.append(v)
                        elif isinstance(v, bool):
                            row.append("true" if v else "false")
                        else:
                            row.append(str(v))
                    rows.append(row)
                elif isinstance(item, (list, tuple)):
                    rows.append(list(item))
                else:
                    return u.inv(tid, "bad_input")
        else:
            return u.inv(tid, "bad_input")
        if rows is None or len(rows) == 0:
            return u.inv(tid, "bad_input")
        trades = []
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 5:
                return u.inv(tid, "bad_input")
            cells = []
            for c in row:
                if isinstance(c, str):
                    cells.append(c)
                elif isinstance(c, bool):
                    cells.append("true" if c else "false")
                elif c is None:
                    cells.append("")
                else:
                    cells.append(str(c))
            dt = u.parse_date(cells[0])
            side = u.str_id(cells[1], 10)
            sh = u.csv_int(cells[2], 1, 10**12)
            pr = u.csv_int(cells[3], 0, 10**12)
            ex = u.csv_bool(cells[4])
            if dt is None or side is None or sh is None or pr is None or ex is None:
                return u.inv(tid, "bad_input")
            side_n = side.strip().lower()
            if side_n not in ("buy", "sell"):
                return u.inv(tid, "bad_input")
            trades.append((dt, side_n, sh, pr, ex))
        def add6(dt):
            m = dt.month + 6
            y = dt.year + (m - 1) // 12
            mm = (m - 1) % 12 + 1
            leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
            dims = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
            return dt.replace(year=y, month=mm, day=min(dt.day, dims[mm - 1]))
        best = 0
        low = 0
        high = 0
        matched = False
        for b in trades:
            if b[4] or b[1] != "buy":
                continue
            for s in trades:
                if s[4] or s[1] != "sell":
                    continue
                if s[0] > b[0]:
                    ok = s[0] < add6(b[0])
                else:
                    ok = b[0] < add6(s[0])
                if not ok:
                    continue
                spread = s[3] - b[3]
                if spread <= 0:
                    continue
                prof = spread * (b[2] if b[2] < s[2] else s[2])
                if not matched or prof > best:
                    matched = True
                    best = prof
                    low = b[3]
                    high = s[3]
        return {"task_id": tid, "status": "valid", "matched": matched, "low_buy_cents": low,
                "high_sell_cents": high, "recoverable_cents": best}

    def fn_render_t4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("director", "employed_3yr", "comp_120k", "auditor_partner", "biz_200k_5pct", "committee")
        raw, alt = d.get("directors_csv"), d.get("directors")
        if raw is None and alt is None:
            return u.need(tid, ["directors_csv"])
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, hdr, 50)
        elif isinstance(alt, str):
            rows = u.parse_csv(alt, hdr, 50)
        elif isinstance(alt, (list, tuple)):
            rows = []
            for item in alt:
                if isinstance(item, dict):
                    row = []
                    for k in hdr:
                        v = item.get(k)
                        if v is None:
                            row.append("")
                        elif isinstance(v, str):
                            row.append(v)
                        elif isinstance(v, bool):
                            row.append("true" if v else "false")
                        else:
                            row.append(str(v))
                    rows.append(row)
                elif isinstance(item, (list, tuple)):
                    rows.append(list(item))
                else:
                    return u.inv(tid, "bad_input")
        else:
            return u.inv(tid, "bad_input")
        if rows is None or len(rows) == 0:
            return u.inv(tid, "bad_input")
        has_a = has_c = False
        ok_a = ok_c = True
        indep_count = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 6:
                return u.inv(tid, "bad_input")
            cells = []
            for c in row:
                if isinstance(c, str):
                    cells.append(c)
                elif isinstance(c, bool):
                    cells.append("true" if c else "false")
                elif c is None:
                    cells.append("")
                else:
                    cells.append(str(c))
            director = u.str_id(cells[0], 80)
            flags = [u.csv_bool(cells[i]) for i in range(1, 5)]
            committee = u.str_id(cells[5], 20)
            if director is None or committee is None or any(f is None for f in flags):
                return u.inv(tid, "bad_input")
            comm = committee.strip().lower()
            if comm not in ("audit", "comp", "both", "none"):
                return u.inv(tid, "bad_input")
            independent = not any(flags)
            if independent:
                indep_count += 1
            if comm in ("audit", "both"):
                has_a = True
                if not independent:
                    ok_a = False
            if comm in ("comp", "both"):
                has_c = True
                if not independent:
                    ok_c = False
        audit_ok = has_a and ok_a
        comp_ok = has_c and ok_c
        return {"task_id": tid, "status": "valid", "audit_independent": audit_ok, "comp_independent": comp_ok,
                "all_independent": audit_ok and comp_ok, "independent_count": indep_count}

    def fn_render_t5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("asset_type", "maturity_days", "amount")
        raw, alt = d.get("holdings_csv"), d.get("holdings")
        if raw is None and alt is None:
            return u.need(tid, ["holdings_csv"])
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, hdr, 50)
        elif isinstance(alt, str):
            rows = u.parse_csv(alt, hdr, 50)
        elif isinstance(alt, (list, tuple)):
            rows = []
            for item in alt:
                if isinstance(item, dict):
                    row = []
                    for k in hdr:
                        v = item.get(k)
                        if v is None:
                            row.append("")
                        elif isinstance(v, str):
                            row.append(v)
                        elif isinstance(v, bool):
                            row.append("true" if v else "false")
                        else:
                            row.append(str(v))
                    rows.append(row)
                elif isinstance(item, (list, tuple)):
                    rows.append(list(item))
                else:
                    return u.inv(tid, "bad_input")
        else:
            return u.inv(tid, "bad_input")
        if rows is None or len(rows) == 0:
            return u.inv(tid, "bad_input")
        total = daily_amt = weekly_amt = wam_num = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_input")
            cells = []
            for c in row:
                if isinstance(c, str):
                    cells.append(c)
                elif isinstance(c, bool):
                    cells.append("true" if c else "false")
                elif c is None:
                    cells.append("")
                else:
                    cells.append(str(c))
            at = u.str_id(cells[0], 20)
            days = u.csv_int(cells[1], 0, 10000)
            amt = u.csv_int(cells[2], 1, 10**15)
            if at is None or days is None or amt is None:
                return u.inv(tid, "bad_input")
            kind = at.strip().lower()
            if kind not in ("cash", "treasury", "repo", "agency", "municipal", "corporate"):
                return u.inv(tid, "bad_input")
            total += amt
            wam_num += amt * days
            daily = kind in ("cash", "treasury") or days <= 1
            weekly = daily or days <= 7 or (kind == "repo" and days <= 7) or (kind == "agency" and days <= 60)
            if daily:
                daily_amt += amt
            if weekly:
                weekly_amt += amt
        if total <= 0:
            return u.inv(tid, "bad_input")
        daily_pct = u.div_he(daily_amt * 100, total)
        weekly_pct = u.div_he(weekly_amt * 100, total)
        wam = u.div_he(wam_num, total)
        return {"task_id": tid, "status": "valid", "daily_pct": daily_pct, "weekly_pct": weekly_pct,
                "wam_days": wam, "daily_ok": daily_pct >= 25, "weekly_ok": weekly_pct >= 50, "wam_ok": wam <= 60}

    RENDER_FNS = {
        "leg-sec-10k-xbrl-unit-scale-qa": fn_render_t1,
        "leg-sec-13h-large-trader-check": fn_render_t2,
        "leg-sec-16-section16b-swing": fn_render_t3,
        "leg-sec-202a-director-indep": fn_render_t4,
        "leg-sec-2a7-mmf-liquidity-calc": fn_render_t5,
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
