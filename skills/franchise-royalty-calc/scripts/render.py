#!/usr/bin/env python3
"""Deterministic renderer for franchise-royalty-calc."""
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
  "franchise-royalty-calc": "franchise-royalty-calc",
  "freelance-project-quote": "freelance-project-quote",
  "hr-401k-compensation-def-audit": "hr-401k-compensation-def-audit",
  "hr-401k-late-remittance-calc": "hr-401k-late-remittance-calc",
  "hr-aca-1094c-agg-ale-efile": "hr-aca-1094c-agg-ale-efile",
  "hr-analytics-headcount-walk": "hr-analytics-headcount-walk",
  "hr-analytics-hris-pii-rbac-audit": "hr-analytics-hris-pii-rbac-audit",
  "hr-ben-401k-adp-acp-testing": "hr-ben-401k-adp-acp-testing",
  "hr-ben-carrier-ageband-invoice": "hr-ben-carrier-ageband-invoice",
  "hr-ben-edi-834-hris-reconcile": "hr-ben-edi-834-hris-reconcile",
  "hr-biz-exec-travel-security-log": "hr-biz-exec-travel-security-log",
  "hr-biz-global-holiday-bridge-opt": "hr-biz-global-holiday-bridge-opt",
  "hr-biz-hris-api-webhook-dlq-qa": "hr-biz-hris-api-webhook-dlq-qa",
  "hr-biz-hybrid-badge-desk-ratio": "hr-biz-hybrid-badge-desk-ratio",
  "hr-biz-job-board-cpl-cpq-roi": "hr-biz-job-board-cpl-cpq-roi",
  "hr-biz-lsa-lifestyle-tax-split": "hr-biz-lsa-lifestyle-tax-split",
  "hr-biz-ma-census-harmonization": "hr-biz-ma-census-harmonization",
  "hr-biz-office-catering-meal-132": "hr-biz-office-catering-meal-132",
  "hr-biz-office-emergency-warden": "hr-biz-office-emergency-warden",
  "hr-biz-onsite-ergonomic-stipend": "hr-biz-onsite-ergonomic-stipend"
}
REQ_FIELDS = {
  "franchise-royalty-calc": [
    "royalty_bp",
    "ad_fund_bp"
  ],
  "freelance-project-quote": [
    "milestones",
    "expenses_cents",
    "contingency_bp",
    "deposit_bp"
  ],
  "hr-401k-compensation-def-audit": [
    "plan_included_codes",
    "plan_excluded_codes",
    "payroll_earn_codes"
  ],
  "hr-401k-late-remittance-calc": [
    "entries"
  ],
  "hr-aca-1094c-agg-ale-efile": [
    "ein",
    "ale_group_eins",
    "entities"
  ],
  "hr-analytics-headcount-walk": [
    "department",
    "entity",
    "start",
    "hires",
    "transfers_in",
    "terms",
    "transfers_out",
    "end"
  ],
  "hr-analytics-hris-pii-rbac-audit": [
    "review_id"
  ],
  "hr-ben-401k-adp-acp-testing": [
    "employees"
  ],
  "hr-ben-carrier-ageband-invoice": [
    "effective_date",
    "employees",
    "bill_cents"
  ],
  "hr-ben-edi-834-hris-reconcile": [
    "hris",
    "edi"
  ],
  "hr-biz-exec-travel-security-log": [
    "trips"
  ],
  "hr-biz-global-holiday-bridge-opt": [
    "days",
    "offices",
    "min_staff"
  ],
  "hr-biz-hris-api-webhook-dlq-qa": [
    "as_of",
    "rows"
  ],
  "hr-biz-hybrid-badge-desk-ratio": [
    "floors",
    "sqft_per_desk"
  ],
  "hr-biz-job-board-cpl-cpq-roi": [
    "rows"
  ],
  "hr-biz-lsa-lifestyle-tax-split": [
    "employee_id",
    "category",
    "wallet_cents",
    "amount_cents"
  ],
  "hr-biz-ma-census-harmonization": [
    "employee_id",
    "level",
    "pto_hours",
    "start_date",
    "as_of",
    "plan",
    "hourly_cents"
  ],
  "hr-biz-office-catering-meal-132": [
    "invoice_id",
    "meal_type",
    "amount_cents",
    "attendees"
  ],
  "hr-biz-office-emergency-warden": [
    "floor_id",
    "day",
    "occupied",
    "wardens",
    "aed"
  ],
  "hr-biz-onsite-ergonomic-stipend": [
    "employee_id",
    "start_date",
    "claim_date",
    "amount_cents",
    "prior_cents_36mo",
    "serial"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "franchise-royalty-calc": [
    "ad_fund_bp",
    "rows",
    "royalty_bp",
    "sales_csv"
  ],
  "freelance-project-quote": [
    "contingency_bp",
    "deposit_bp",
    "expenses_cents",
    "milestones"
  ],
  "hr-401k-compensation-def-audit": [
    "payroll_earn_codes",
    "plan_excluded_codes",
    "plan_included_codes"
  ],
  "hr-401k-late-remittance-calc": [
    "entries",
    "plan_type"
  ],
  "hr-aca-1094c-agg-ale-efile": [
    "ale_group_eins",
    "ein",
    "entities"
  ],
  "hr-analytics-headcount-walk": [
    "department",
    "end",
    "entity",
    "hires",
    "start",
    "terms",
    "transfers_in",
    "transfers_out"
  ],
  "hr-analytics-hris-pii-rbac-audit": [
    "review_id",
    "roles",
    "roles_csv"
  ],
  "hr-ben-401k-adp-acp-testing": [
    "employees"
  ],
  "hr-ben-carrier-ageband-invoice": [
    "bill_cents",
    "effective_date",
    "employees"
  ],
  "hr-ben-edi-834-hris-reconcile": [
    "edi",
    "hris"
  ],
  "hr-biz-exec-travel-security-log": [
    "trips"
  ],
  "hr-biz-global-holiday-bridge-opt": [
    "days",
    "min_staff",
    "offices"
  ],
  "hr-biz-hris-api-webhook-dlq-qa": [
    "as_of",
    "dlq_csv",
    "rows"
  ],
  "hr-biz-hybrid-badge-desk-ratio": [
    "floors",
    "sqft_per_desk"
  ],
  "hr-biz-job-board-cpl-cpq-roi": [
    "rows",
    "spend_csv"
  ],
  "hr-biz-lsa-lifestyle-tax-split": [
    "amount_cents",
    "category",
    "employee_id",
    "wallet_cents"
  ],
  "hr-biz-ma-census-harmonization": [
    "as_of",
    "employee_id",
    "hourly_cents",
    "level",
    "plan",
    "pto_hours",
    "start_date"
  ],
  "hr-biz-office-catering-meal-132": [
    "amount_cents",
    "attendees",
    "invoice_id",
    "meal_type"
  ],
  "hr-biz-office-emergency-warden": [
    "aed",
    "day",
    "floor_id",
    "occupied",
    "wardens"
  ],
  "hr-biz-onsite-ergonomic-stipend": [
    "amount_cents",
    "claim_date",
    "employee_id",
    "prior_cents_36mo",
    "serial",
    "start_date"
  ]
}.items()}
CSV_MODES = {
  "franchise-royalty-calc": [
    "rows",
    "sales_csv"
  ],
  "hr-analytics-hris-pii-rbac-audit": [
    "roles",
    "roles_csv"
  ],
  "hr-biz-hris-api-webhook-dlq-qa": [
    "rows",
    "dlq_csv"
  ],
  "hr-biz-job-board-cpl-cpq-roi": [
    "rows",
    "spend_csv"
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
    import datetime

    def fn_render_franchise(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("royalty_bp", "ad_fund_bp")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        r_bp = u.int_in(d.get("royalty_bp"), 0, 10000)
        a_bp = u.int_in(d.get("ad_fund_bp"), 0, 10000)
        if r_bp is None or a_bp is None:
            return u.inv(tid, "bad_rate")
        has_rows = "rows" in d and d.get("rows") is not None
        has_csv = "sales_csv" in d and d.get("sales_csv") is not None
        if not has_rows and not has_csv:
            return u.need(tid, ["rows_or_sales_csv"])
        hdr = ("location", "gross_sales_cents", "sales_tax_cents", "gift_card_cents")
        parsed = []
        if has_csv:
            raw = d.get("sales_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list) or not rows:
                return u.inv(tid, "bad_csv_rows")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_csv_row")
                if [x.strip() if isinstance(x, str) else x for x in r] == list(hdr):
                    continue
                if not isinstance(r[0], str) or not r[0].strip():
                    return u.inv(tid, "bad_location")
                g = u.csv_int(r[1], 0, 10 ** 12)
                tx = u.csv_int(r[2], 0, 10 ** 12)
                gc = u.csv_int(r[3], 0, 10 ** 12)
                if g is None or tx is None or gc is None:
                    return u.inv(tid, "bad_csv_int")
                parsed.append((r[0].strip(), g, tx, gc))
            if not parsed:
                return u.inv(tid, "bad_csv_rows")
        else:
            rows = d.get("rows")
            if not isinstance(rows, list) or not rows or len(rows) > 50:
                return u.inv(tid, "bad_rows")
            for row in rows:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_row")
                loc = u.str_id(row.get("location"))
                g = u.int_in(row.get("gross_sales_cents"), 0, 10 ** 12)
                tx = u.int_in(row.get("sales_tax_cents"), 0, 10 ** 12)
                gc = u.int_in(row.get("gift_card_cents"), 0, 10 ** 12)
                if loc is None or g is None or tx is None or gc is None:
                    return u.inv(tid, "bad_row_values")
                parsed.append((loc, g, tx, gc))
        out_rows = []
        tn = tr = ta = 0
        for loc, g, tx, gc in parsed:
            net = g - tx - gc
            if net < 0:
                return u.inv(tid, "negative_net")
            roy = u.div_he(net * r_bp, 10000)
            ad = u.div_he(net * a_bp, 10000)
            out_rows.append({"location": loc, "net_sales_cents": net, "royalty_cents": roy, "ad_fund_cents": ad})
            tn += net
            tr += roy
            ta += ad
        return {"task_id": tid, "status": "valid", "rows": out_rows,
                "totals": {"net_sales_cents": tn, "royalty_cents": tr, "ad_fund_cents": ta, "total_fees_cents": tr + ta}}

    def fn_render_freelance(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("milestones", "expenses_cents", "contingency_bp", "deposit_bp")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        ms = d.get("milestones")
        exp = u.int_in(d.get("expenses_cents"), 0, 10 ** 12)
        cbp = u.int_in(d.get("contingency_bp"), 0, 10000)
        dbp = u.int_in(d.get("deposit_bp"), 0, 10000)
        if not isinstance(ms, list) or not ms or len(ms) > 50:
            return u.inv(tid, "bad_milestones")
        if exp is None or cbp is None or dbp is None:
            return u.inv(tid, "bad_amounts")
        out = []
        labor = 0
        for m in ms:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_milestone")
            hb = u.int_in(m.get("hours_bp"), 0, 10 ** 12)
            rc = u.int_in(m.get("rate_cents"), 0, 10 ** 12)
            if hb is None or rc is None:
                return u.inv(tid, "bad_milestone_values")
            lc = u.div_he(hb * rc, 100)
            out.append({"hours_bp": hb, "rate_cents": rc, "labor_cents": lc})
            labor += lc
        subtotal = labor + exp
        cont = u.div_he(subtotal * cbp, 10000)
        total = subtotal + cont
        deposit = u.div_he(total * dbp, 10000)
        return {"task_id": tid, "status": "valid", "milestones": out, "labor_cents": labor,
                "expenses_cents": exp, "subtotal_cents": subtotal, "contingency_cents": cont,
                "total_cents": total, "deposit_cents": deposit, "balance_cents": total - deposit}

    def fn_render_401k_comp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("plan_included_codes", "plan_excluded_codes", "payroll_earn_codes")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        inc = d.get("plan_included_codes")
        exc = d.get("plan_excluded_codes")
        pay = d.get("payroll_earn_codes")
        if not isinstance(inc, list) or not isinstance(exc, list):
            return u.inv(tid, "bad_plan_codes")
        if not isinstance(pay, list) or len(pay) > 500:
            return u.inv(tid, "bad_payroll_codes")
        iset = set()
        for x in inc:
            if not isinstance(x, str):
                return u.inv(tid, "bad_plan_code")
            sx = u.str_id(x)
            if sx is None:
                return u.inv(tid, "bad_plan_code")
            iset.add(sx)
        eset = set()
        for x in exc:
            if not isinstance(x, str):
                return u.inv(tid, "bad_plan_code")
            sx = u.str_id(x)
            if sx is None:
                return u.inv(tid, "bad_plan_code")
            eset.add(sx)
        inc_cents = exc_cents = 0
        bad_inc = []
        bad_exc = []
        for p in pay:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_payroll_row")
            code = u.str_id(p.get("code"))
            amt = u.int_in(p.get("amount_cents"), 0, 10 ** 12)
            matchable = p.get("matchable")
            if not isinstance(matchable, bool) or code is None or amt is None:
                return u.inv(tid, "bad_payroll_values")
            expected = (code in iset) and (code not in eset)
            if matchable:
                inc_cents += amt
            else:
                exc_cents += amt
            if matchable and not expected:
                bad_inc.append(code)
            if expected and not matchable:
                bad_exc.append(code)
        return {"task_id": tid, "status": "valid", "included_cents": inc_cents, "excluded_cents": exc_cents,
                "improperly_included": bad_inc, "improperly_excluded": bad_exc,
                "error_count": len(bad_inc) + len(bad_exc)}

    def fn_render_401k_late(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        if "entries" not in d or d.get("entries") is None:
            return u.need(tid, ["entries"])
        plan = d.get("plan_type", "small")
        if plan is None:
            plan = "small"
        if not isinstance(plan, str) or plan not in ("small", "large"):
            return u.inv(tid, "bad_plan_type")
        entries = d.get("entries")
        if not isinstance(entries, list) or not entries or len(entries) > 500:
            return u.inv(tid, "bad_entries")
        threshold = 7 if plan == "small" else 3
        out = []
        late_count = 0
        late_cents = 0
        lost_days = 0
        for e in entries:
            if not isinstance(e, dict):
                return u.inv(tid, "bad_entry")
            cd = u.parse_date(e.get("check_date"))
            wd = u.parse_date(e.get("wire_date"))
            amt = u.int_in(e.get("amount_cents"), 0, 10 ** 12)
            if cd is None or wd is None or amt is None:
                return u.inv(tid, "bad_entry_values")
            if wd < cd:
                return u.inv(tid, "bad_date_order")
            cur = cd
            lag = 0
            while cur < wd:
                cur = cur + datetime.timedelta(days=1)
                if cur.weekday() < 5:
                    lag += 1
            late = lag > threshold
            excess = lag - threshold if late else 0
            if late:
                late_count += 1
                late_cents += amt
                lost_days += excess
            out.append({"check_date": cd.isoformat(), "wire_date": wd.isoformat(), "amount_cents": amt,
                        "business_days_lag": lag, "late": late, "lost_earnings_days": excess})
        return {"task_id": tid, "status": "valid", "plan_type": plan, "entries": out,
                "late_count": late_count, "late_cents": late_cents, "total_lost_earnings_days": lost_days}

    def fn_render_aca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("ein", "ale_group_eins", "entities")
        miss = sorted(k for k in req if k not in d or d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        ein = u.str_id(d.get("ein"))
        if ein is None:
            return u.inv(tid, "bad_ein")
        ag = d.get("ale_group_eins")
        ents = d.get("entities")
        if not isinstance(ag, list) or not isinstance(ents, list) or not ents or len(ents) > 100:
            return u.inv(tid, "bad_entities")
        all_eins = {ein}
        for x in ag:
            if not isinstance(x, str):
                return u.inv(tid, "bad_group_ein")
            sx = u.str_id(x)
            if sx is None:
                return u.inv(tid, "bad_group_ein")
            all_eins.add(sx)
        p3f = [0] * 12
        p3t = [0] * 12
        combined = 0
        for e in ents:
            if not isinstance(e, dict):
                return u.inv(tid, "bad_entity")
            eein = u.str_id(e.get("ein"))
            ft = e.get("full_time")
            tt = e.get("total")
            if eein is None or not isinstance(ft, list) or not isinstance(tt, list) or len(ft) != 12 or len(tt) != 12:
                return u.inv(tid, "bad_entity_values")
            all_eins.add(eein)
            vals_f = []
            vals_t = []
            for i in range(12):
                fv = u.int_in(ft[i], 0, 10 ** 9)
                tv = u.int_in(tt[i], 0, 10 ** 9)
                if fv is None or tv is None:
                    return u.inv(tid, "bad_entity_counts")
                vals_f.append(fv)
                vals_t.append(tv)
                p3f[i] += fv
                p3t[i] += tv
            combined += max(vals_t)
        return {"task_id": tid, "status": "valid", "part3_full_time_monthly": p3f,
                "part3_total_monthly": p3t, "combined_1095c_forms": combined,
                "efile_required": combined >= 10, "part4_ale_group_eins": sorted(all_eins)}

    RENDER_FNS = {
        "franchise-royalty-calc": fn_render_franchise,
        "freelance-project-quote": fn_render_freelance,
        "hr-401k-compensation-def-audit": fn_render_401k_comp,
        "hr-401k-late-remittance-calc": fn_render_401k_late,
        "hr-aca-1094c-agg-ale-efile": fn_render_aca,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_headcount(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("department", "entity", "start", "hires", "transfers_in", "terms", "transfers_out", "end")
        miss = []
        for k in req:
            v = d.get(k)
            if v is None or (isinstance(v, str) and v.strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        dep = u.str_id(d.get("department"))
        ent = u.str_id(d.get("entity"))
        if dep is None or ent is None:
            return u.inv(tid, "hc_id")
        vals = {}
        for k in ("start", "hires", "transfers_in", "terms", "transfers_out", "end"):
            n = u.int_in(d.get(k), 0, 100000000)
            if n is None:
                return u.inv(tid, "hc_int")
            vals[k] = n
        delta = vals["start"] + vals["hires"] + vals["transfers_in"] - vals["terms"] - vals["transfers_out"] - vals["end"]
        if delta != 0:
            return u.inv(tid, "hc_delta")
        return {"task_id": tid, "status": "valid", "department": dep, "entity": ent,
                "start_hc": vals["start"], "end_hc": vals["end"], "delta": 0}

    def fn_render_rbac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        rid = d.get("review_id")
        if rid is None or (isinstance(rid, str) and rid.strip() == ""):
            return u.need(tid, ["review_id"])
        if u.str_id(rid) is None:
            return u.inv(tid, "rbac_review")
        rv = d.get("roles")
        cv = d.get("roles_csv")
        has_j = rv is not None and not (isinstance(rv, str) and rv.strip() == "")
        has_c = cv is not None and not (isinstance(cv, str) and cv.strip() == "")
        if not has_j and not has_c:
            return u.need(tid, ["roles"])
        if has_c:
            if not isinstance(cv, str):
                return u.inv(tid, "rbac_csv")
            rows = u.parse_csv(cv, ("user", "role", "dept", "perm", "scope_dept"), max_rows=50)
            if rows is None:
                return u.inv(tid, "rbac_csv")
        else:
            if not isinstance(rv, list) or len(rv) > 50:
                return u.inv(tid, "rbac_roles")
            rows = rv
        flags = []
        for row in rows:
            if isinstance(row, dict):
                raw = [row.get("user"), row.get("role"), row.get("dept"), row.get("perm"), row.get("scope_dept")]
            elif isinstance(row, (list, tuple)) and len(row) == 5:
                raw = list(row)
            else:
                return u.inv(tid, "rbac_row")
            cells = []
            for c in raw:
                if not isinstance(c, str):
                    return u.inv(tid, "rbac_row")
                s = u.str_id(c)
                if s is None:
                    return u.inv(tid, "rbac_row")
                cells.append(s)
            user, role, dept, perm, scope = cells
            if role not in ("payroll", "hr"):
                if perm in ("ssn", "bank", "medical") or (perm == "salary" and scope != dept):
                    flags.append(user + ":" + perm)
        flags = sorted(flags)
        return {"task_id": tid, "status": "valid", "checked": len(rows), "flag_count": len(flags),
                "flags": flags, "compliant": len(flags) == 0}

    def fn_render_adp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        emp = d.get("employees")
        if emp is None:
            return u.need(tid, ["employees"])
        if not isinstance(emp, list):
            return u.inv(tid, "adp_emp")
        if len(emp) == 0:
            return u.need(tid, ["employees"])
        if len(emp) > 50:
            return u.inv(tid, "adp_emp")
        hdef = hcon = ndef = ncon = hc = nc = 0
        for row in emp:
            if not isinstance(row, dict):
                return u.inv(tid, "adp_row")
            empid = u.str_id(row.get("id"))
            hce = row.get("hce")
            defr = u.int_in(row.get("deferral_bps"), 0, 10000)
            cont = u.int_in(row.get("contrib_bps"), 0, 10000)
            if empid is None or not isinstance(hce, bool) or defr is None or cont is None:
                return u.inv(tid, "adp_row")
            if hce:
                hdef += defr
                hcon += cont
                hc += 1
            else:
                ndef += defr
                ncon += cont
                nc += 1
        if hc == 0 or nc == 0:
            return u.inv(tid, "adp_group")
        h_adp = u.div_he(hdef, hc)
        n_adp = u.div_he(ndef, nc)
        h_acp = u.div_he(hcon, hc)
        n_acp = u.div_he(ncon, nc)
        dmax = max(u.div_he(n_adp * 125, 100), n_adp + 200)
        cmax = max(u.div_he(n_acp * 125, 100), n_acp + 200)
        dok = h_adp <= dmax
        cok = h_acp <= cmax
        return {"task_id": tid, "status": "valid", "hce_adp_bps": h_adp, "nhce_adp_bps": n_adp,
                "adp_max_bps": dmax, "adp_pass": dok, "hce_acp_bps": h_acp, "nhce_acp_bps": n_acp,
                "acp_max_bps": cmax, "acp_pass": cok, "both_pass": dok and cok}

    def fn_render_ageband(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        req = ("effective_date", "employees", "bill_cents")
        miss = []
        for k in req:
            v = d.get(k)
            if v is None or (isinstance(v, str) and v.strip() == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        eff = u.parse_date(d.get("effective_date"))
        if eff is None:
            return u.inv(tid, "age_date")
        emp = d.get("employees")
        if not isinstance(emp, list):
            return u.inv(tid, "age_employees")
        if len(emp) == 0:
            return u.need(tid, ["employees"])
        if len(emp) > 50:
            return u.inv(tid, "age_employees")
        bill = u.int_in(d.get("bill_cents"), 0, 1000000000000)
        if bill is None:
            return u.inv(tid, "age_bill")
        total = 0
        for row in emp:
            if not isinstance(row, dict):
                return u.inv(tid, "age_row")
            empid = u.str_id(row.get("id"))
            birth = u.parse_date(row.get("birth_date"))
            cov = u.int_in(row.get("coverage_k"), 0, 100000)
            if empid is None:
                return u.inv(tid, "age_emp")
            if birth is None:
                return u.inv(tid, "age_date")
            if cov is None:
                return u.inv(tid, "age_cov")
            age = eff.year - birth.year - ((eff.month, eff.day) < (birth.month, birth.day))
            if age < 0 or age > 120:
                return u.inv(tid, "age_date")
            if age < 30:
                rate = 10
            elif age < 40:
                rate = 15
            elif age < 50:
                rate = 25
            elif age < 60:
                rate = 40
            elif age < 70:
                rate = 65
            else:
                rate = 100
            total += cov * rate
        if total != bill:
            return u.inv(tid, "invoice_mismatch")
        return {"task_id": tid, "status": "valid", "total_cents": total, "bill_cents": bill,
                "delta_cents": 0, "matched": True, "employee_count": len(emp)}

    def fn_render_edi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        miss = []
        if d.get("hris") is None:
            miss.append("hris")
        if d.get("edi") is None:
            miss.append("edi")
        if miss:
            return u.need(tid, miss)
        hr = d.get("hris")
        ed = d.get("edi")
        if not isinstance(hr, list) or not isinstance(ed, list):
            return u.inv(tid, "edi_list")
        if len(hr) == 0:
            return u.need(tid, ["hris"])
        if len(ed) == 0:
            return u.need(tid, ["edi"])
        if len(hr) > 50 or len(ed) > 50:
            return u.inv(tid, "edi_list")
        status = {}
        prem = {}
        newhire = {}
        for row in hr:
            if not isinstance(row, dict):
                return u.inv(tid, "edi_row")
            mid = u.str_id(row.get("id"))
            st = row.get("status")
            pr = u.int_in(row.get("prem"), 0, 1000000000000)
            nh = row.get("new")
            if mid is None or st not in ("active", "terminated") or pr is None or not isinstance(nh, bool):
                return u.inv(tid, "edi_row")
            if mid in status:
                return u.inv(tid, "edi_dup")
            status[mid] = st
            prem[mid] = pr
            newhire[mid] = nh
        active = {}
        for row in ed:
            if not isinstance(row, dict):
                return u.inv(tid, "edi_row")
            mid = u.str_id(row.get("id"))
            st = row.get("status")
            pr = u.int_in(row.get("prem"), 0, 1000000000000)
            if mid is None or st not in ("active", "terminated") or pr is None:
                return u.inv(tid, "edi_row")
            if mid in active:
                return u.inv(tid, "edi_dup")
            if st == "active":
                active[mid] = pr
        ghost = sorted([m for m in active if m in status and status[m] == "terminated"])
        missing = sorted([m for m in status if status[m] == "active" and newhire[m] and m not in active])
        gx = sum(active[m] for m in ghost)
        mx = sum(prem[m] for m in missing)
        return {"task_id": tid, "status": "valid", "ghost_ids": ghost, "missing_ids": missing,
                "ghost_exp_cents": gx, "missing_exp_cents": mx, "ghost_count": len(ghost),
                "missing_count": len(missing)}

    RENDER_FNS = {
        "hr-analytics-headcount-walk": fn_render_headcount,
        "hr-analytics-hris-pii-rbac-audit": fn_render_rbac,
        "hr-ben-401k-adp-acp-testing": fn_render_adp,
        "hr-ben-carrier-ageband-invoice": fn_render_ageband,
        "hr-ben-edi-834-hris-reconcile": fn_render_edi,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_travel(tid, d, u):
        ts = d.get("trips")
        if type(ts) is not list or len(ts) > 50:
            return u.inv(tid, "bad_shape")
        seen, flagged, clear = set(), [], 0
        for x in ts:
            if type(x) is not dict or set(x.keys()) != {"id", "tier", "kit", "signoff"}:
                return u.inv(tid, "bad_shape")
            i = u.str_id(x.get("id"), 40)
            t = u.int_in(x.get("tier"), 1, 4)
            if i is None or t is None or type(x.get("kit")) is not bool or type(x.get("signoff")) is not bool:
                return u.inv(tid, "bad_value")
            if i in seen:
                return u.inv(tid, "dup_id")
            seen.add(i)
            if t >= 3 and (not x["kit"] or not x["signoff"]):
                flagged.append(i)
            else:
                clear += 1
        return {"task_id": tid, "status": "valid", "flagged": flagged, "flagged_count": len(flagged), "clear_count": clear}

    def fn_render_holiday(tid, d, u):
        days = d.get("days")
        if type(days) is not list or not (1 <= len(days) <= 14):
            return u.inv(tid, "bad_shape")
        dset = set()
        for x in days:
            pd = u.parse_date(x)
            if pd is None:
                return u.inv(tid, "bad_value")
            if pd in dset:
                return u.inv(tid, "dup_id")
            dset.add(pd)
        offices = d.get("offices")
        if type(offices) is not list or not (1 <= len(offices) <= 20):
            return u.inv(tid, "bad_shape")
        mins = u.int_in(d.get("min_staff"), 0, 100000)
        if mins is None:
            return u.inv(tid, "bad_value")
        parsed, oids = [], set()
        for o in offices:
            if type(o) is not dict or set(o.keys()) != {"id", "staff", "hol", "pto"}:
                return u.inv(tid, "bad_shape")
            oid = u.str_id(o.get("id"), 40)
            st = u.int_in(o.get("staff"), 0, 100000)
            if oid is None or st is None:
                return u.inv(tid, "bad_value")
            if oid in oids:
                return u.inv(tid, "dup_id")
            oids.add(oid)
            hol, pto = o.get("hol"), o.get("pto")
            if type(hol) is not list or len(hol) > 30 or type(pto) is not dict or len(pto) > 30:
                return u.inv(tid, "bad_shape")
            hset = set()
            for h in hol:
                hd = u.parse_date(h)
                if hd is None:
                    return u.inv(tid, "bad_value")
                hset.add(hd)
            pm = {}
            for k, v in pto.items():
                kd = u.parse_date(k)
                vn = u.int_in(v, 0, 100000)
                if kd is None or vn is None:
                    return u.inv(tid, "bad_value")
                pm[kd] = vn
            parsed.append((oid, st, hset, pm))
        alerts = []
        for day in sorted(dset):
            total, dark = 0, []
            for oid, st, hset, pm in parsed:
                avail = 0 if day in hset else max(0, st - pm.get(day, 0))
                total += avail
                if avail == 0:
                    dark.append(oid)
            if total < mins or (len(parsed) > 1 and dark):
                alerts.append({"date": day.isoformat(), "total": total, "dark": dark})
        return {"task_id": tid, "status": "valid", "alerts": alerts, "alert_count": len(alerts)}

    def fn_render_dlq(tid, d, u):
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_value")
        hdr = ("eid", "emp", "cc", "hire", "term", "email")
        rows = []
        if "dlq_csv" in d:
            raw = u.parse_csv(d.get("dlq_csv"), hdr, 50)
            if raw is None:
                return u.inv(tid, "bad_csv")
            for r in raw:
                rows.append({"eid": r[0], "emp": r[1], "cc": r[2], "hire": r[3], "term": r[4], "email": r[5]})
        else:
            src = d.get("rows")
            if type(src) is not list or len(src) > 50:
                return u.inv(tid, "bad_shape")
            for r in src:
                if type(r) is not dict or set(r.keys()) != {"eid", "emp", "cc", "hire", "term", "email"}:
                    return u.inv(tid, "bad_shape")
                for k in hdr:
                    if type(r.get(k)) is not str or len(r.get(k)) > 80:
                        return u.inv(tid, "bad_value")
                rows.append(r)
        for r in rows:
            if u.str_id(r["eid"], 40) is None or u.str_id(r["emp"], 40) is None or u.str_id(r["email"], 60) is None:
                return u.inv(tid, "bad_value")
        ecount = {}
        for r in rows:
            ecount[r["email"]] = ecount.get(r["email"], 0) + 1
        counts = {"missing_cost_center": 0, "invalid_iso_date": 0, "future_term_date": 0, "duplicate_email": 0}
        out = []
        for r in rows:
            codes = []
            if r["cc"].strip() == "":
                codes.append("missing_cost_center")
            hd, td = u.parse_date(r["hire"]), u.parse_date(r["term"])
            if hd is None or td is None:
                codes.append("invalid_iso_date")
            elif td > as_of:
                codes.append("future_term_date")
            if ecount[r["email"]] > 1:
                codes.append("duplicate_email")
            for c in codes:
                counts[c] += 1
            out.append({"eid": r["eid"], "codes": codes})
        return {"task_id": tid, "status": "valid", "classifications": out, "counts": counts}

    def fn_render_hybrid(tid, d, u):
        fl = d.get("floors")
        sq = u.int_in(d.get("sqft_per_desk"), 1, 100000)
        if type(fl) is not list or not (1 <= len(fl) <= 50):
            return u.inv(tid, "bad_shape")
        if sq is None:
            return u.inv(tid, "bad_value")
        seen, out, total_surplus = set(), [], 0
        for f in fl:
            if type(f) is not dict or set(f.keys()) != {"id", "desks", "mon", "tue", "wed", "thu", "fri"}:
                return u.inv(tid, "bad_shape")
            fid = u.str_id(f.get("id"), 40)
            if fid is None:
                return u.inv(tid, "bad_value")
            if fid in seen:
                return u.inv(tid, "dup_id")
            seen.add(fid)
            vals = {}
            for k in ("desks", "mon", "tue", "wed", "thu", "fri"):
                v = u.int_in(f.get(k), 0, 1000000)
                if v is None:
                    return u.inv(tid, "bad_value")
                vals[k] = v
            if vals["desks"] < 1:
                return u.inv(tid, "bad_value")
            desks, mon, fri = vals["desks"], vals["mon"], vals["fri"]
            peak = max(vals["tue"], vals["wed"], vals["thu"])
            low = u.div_he(mon + fri, 2)
            surplus = max(0, desks - peak)
            sqft = surplus * sq
            total_surplus += sqft
            out.append({"id": fid, "peak_swipes": peak, "peak_occ_pct": u.div_he(peak * 100, desks),
                        "low_avg_swipes": low, "low_occ_pct": u.div_he(low * 100, desks),
                        "desk_ratio_x100": u.div_he(desks * 100, peak) if peak > 0 else None, "surplus_sqft": sqft})
        return {"task_id": tid, "status": "valid", "floors": out, "total_surplus_sqft": total_surplus}

    def fn_render_jobs(tid, d, u):
        hdr = ("board", "spend_cents", "apps", "qual", "hires")
        rows = []
        if "spend_csv" in d:
            raw = u.parse_csv(d.get("spend_csv"), hdr, 50)
            if raw is None:
                return u.inv(tid, "bad_csv")
            for r in raw:
                b = u.str_id(r[0], 40)
                sc = u.csv_int(r[1], 0, 1000000000)
                ap = u.csv_int(r[2], 0, 1000000)
                ql = u.csv_int(r[3], 0, 1000000)
                hi = u.csv_int(r[4], 0, 1000000)
                if b is None or sc is None or ap is None or ql is None or hi is None or ql > ap or hi > ql:
                    return u.inv(tid, "bad_value")
                rows.append((b, sc, ap, ql, hi))
        else:
            src = d.get("rows")
            if type(src) is not list or len(src) > 50:
                return u.inv(tid, "bad_shape")
            for r in src:
                if type(r) is not dict or set(r.keys()) != {"board", "spend_cents", "apps", "qual", "hires"}:
                    return u.inv(tid, "bad_shape")
                b = u.str_id(r.get("board"), 40)
                sc = u.int_in(r.get("spend_cents"), 0, 1000000000)
                ap = u.int_in(r.get("apps"), 0, 1000000)
                ql = u.int_in(r.get("qual"), 0, 1000000)
                hi = u.int_in(r.get("hires"), 0, 1000000)
                if b is None or sc is None or ap is None or ql is None or hi is None or ql > ap or hi > ql:
                    return u.inv(tid, "bad_value")
                rows.append((b, sc, ap, ql, hi))
        out, zero = [], []
        for b, sc, ap, ql, hi in rows:
            if hi == 0:
                zero.append(b)
            out.append({"board": b, "cpa_cents": u.div_he(sc, ap) if ap > 0 else None,
                        "cpq_cents": u.div_he(sc, ql) if ql > 0 else None,
                        "cph_cents": u.div_he(sc, hi) if hi > 0 else None})
        return {"task_id": tid, "status": "valid", "boards": out, "zero_hire_boards": sorted(zero)}

    RENDER_FNS = {
        "hr-biz-exec-travel-security-log": fn_render_travel,
        "hr-biz-global-holiday-bridge-opt": fn_render_holiday,
        "hr-biz-hris-api-webhook-dlq-qa": fn_render_dlq,
        "hr-biz-hybrid-badge-desk-ratio": fn_render_hybrid,
        "hr-biz-job-board-cpl-cpq-roi": fn_render_jobs,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_lsa(tid, d, u):
        e = u.str_id(d.get("employee_id"))
        if e is None:
            return u.inv(tid, "bad_employee")
        cat = d.get("category")
        if type(cat) is not str or cat not in ("wellness", "wfh", "gym", "gear"):
            return u.inv(tid, "bad_category")
        w = u.int_in(d.get("wallet_cents"), 0, 10**9)
        if w is None:
            return u.inv(tid, "bad_wallet")
        a = u.int_in(d.get("amount_cents"), 1, 10**9)
        if a is None:
            return u.inv(tid, "bad_amount")
        if a > w:
            return u.inv(tid, "exceeds_wallet")
        tax = cat == "gym" or cat == "gear"
        return {
            "task_id": tid, "status": "valid", "employee_id": e, "category": cat,
            "wallet_before_cents": w, "wallet_after_cents": w - a,
            "taxable_payroll_cents": a if tax else 0,
            "treatment": "taxable" if tax else "shielded",
        }

    def fn_render_ma(tid, d, u):
        e = u.str_id(d.get("employee_id"))
        if e is None:
            return u.inv(tid, "bad_employee")
        lv = d.get("level")
        if type(lv) is not str or lv not in ("ic3", "ic4", "mgr"):
            return u.inv(tid, "bad_level")
        pto = u.int_in(d.get("pto_hours"), 0, 5000)
        if pto is None:
            return u.inv(tid, "bad_pto")
        sd = u.parse_date(d.get("start_date"))
        ad = u.parse_date(d.get("as_of"))
        if sd is None or ad is None or ad < sd:
            return u.inv(tid, "bad_dates")
        pl = d.get("plan")
        if type(pl) is not str or pl not in ("ppo", "hdhp"):
            return u.inv(tid, "bad_plan")
        rate = u.int_in(d.get("hourly_cents"), 0, 10**7)
        if rate is None:
            return u.inv(tid, "bad_rate")
        mapped = {"ic3": "L3", "ic4": "L4", "mgr": "M1"}[lv]
        cap = {"L3": 160, "L4": 200, "M1": 240}[mapped]
        excess = pto - cap if pto > cap else 0
        gf = pl == "ppo"
        return {
            "task_id": tid, "status": "valid", "employee_id": e, "mapped_level": mapped,
            "tenure_days": (ad - sd).days, "pto_cap_hours": cap, "pto_excess_hours": excess,
            "pto_payout_cents": excess * rate, "grandfathered": gf, "plan": pl,
            "plan_delta_cents": 0 if gf else 25000,
        }

    def fn_render_meal(tid, d, u):
        inv = u.str_id(d.get("invoice_id"))
        if inv is None:
            return u.inv(tid, "bad_invoice")
        mt = d.get("meal_type")
        if type(mt) is not str or mt not in ("conv", "team", "client"):
            return u.inv(tid, "bad_type")
        amt = u.int_in(d.get("amount_cents"), 1, 10**9)
        if amt is None:
            return u.inv(tid, "bad_amount")
        att = u.int_in(d.get("attendees"), 1, 100000)
        if att is None:
            return u.inv(tid, "bad_attendees")
        full = mt == "conv"
        ded = amt if full else u.div_he(amt, 2)
        return {
            "task_id": tid, "status": "valid", "invoice_id": inv, "meal_type": mt,
            "amount_cents": amt, "attendees": att, "gl100_cents": amt if full else 0,
            "gl50_cents": 0 if full else amt, "deductible_cents": ded,
            "nondeductible_cents": amt - ded, "per_attendee_cents": u.div_he(amt, att),
        }

    def fn_render_warden(tid, d, u):
        fid = u.str_id(d.get("floor_id"))
        if fid is None:
            return u.inv(tid, "bad_floor")
        day = u.parse_date(d.get("day"))
        if day is None:
            return u.inv(tid, "bad_day")
        occ = d.get("occupied")
        if type(occ) is not bool:
            return u.inv(tid, "bad_occupied")
        ws = d.get("wardens")
        if type(ws) is not list or len(ws) > 500:
            return u.inv(tid, "bad_wardens")
        wset = set()
        for x in ws:
            sid = u.str_id(x)
            if sid is None:
                return u.inv(tid, "bad_wardens")
            wset.add(sid)
        xs = d.get("aed")
        if type(xs) is not list or len(xs) > 500:
            return u.inv(tid, "bad_aed")
        aset = set()
        for x in xs:
            sid = u.str_id(x)
            if sid is None:
                return u.inv(tid, "bad_aed")
            aset.add(sid)
        if day.weekday() >= 5:
            return u.inv(tid, "not_weekday")
        wc, ac = len(wset), len(aset)
        return {
            "task_id": tid, "status": "valid", "floor_id": fid, "day": d.get("day"),
            "occupied": occ, "warden_count": wc, "aed_count": ac,
            "covered": (not occ) or (wc >= 2 and ac >= 1),
        }

    def fn_render_ergo(tid, d, u):
        e = u.str_id(d.get("employee_id"))
        if e is None:
            return u.inv(tid, "bad_employee")
        sd = u.parse_date(d.get("start_date"))
        cd = u.parse_date(d.get("claim_date"))
        if sd is None or cd is None or cd < sd:
            return u.inv(tid, "bad_dates")
        amt = u.int_in(d.get("amount_cents"), 1, 10**9)
        if amt is None:
            return u.inv(tid, "bad_amount")
        prior = u.int_in(d.get("prior_cents_36mo"), 0, 10**9)
        if prior is None:
            return u.inv(tid, "bad_prior")
        ser = d.get("serial")
        if type(ser) is not str:
            return u.inv(tid, "bad_serial")
        if ser != "" and u.str_id(ser) is None:
            return u.inv(tid, "bad_serial")
        if (cd - sd).days <= 30:
            return u.inv(tid, "not_eligible")
        if prior + amt > 100000:
            return u.inv(tid, "over_cap")
        need_tag = amt >= 50000
        return {
            "task_id": tid, "status": "valid", "employee_id": e,
            "balance_cents": 100000 - prior - amt,
            "asset_tag_required": need_tag, "asset_tag_ok": (not need_tag) or ser != "",
        }

    RENDER_FNS = {
        "hr-biz-lsa-lifestyle-tax-split": fn_render_lsa,
        "hr-biz-ma-census-harmonization": fn_render_ma,
        "hr-biz-office-catering-meal-132": fn_render_meal,
        "hr-biz-office-emergency-warden": fn_render_warden,
        "hr-biz-onsite-ergonomic-stipend": fn_render_ergo,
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
