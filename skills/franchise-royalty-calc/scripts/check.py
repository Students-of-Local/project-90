#!/usr/bin/env python3
"""Clean-room independent verifier for franchise-royalty-calc."""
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

    def fn_check_franchise(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        for k in ("royalty_bp", "ad_fund_bp"):
            if k not in d or d.get(k) is None:
                return u.need(tid, sorted(kk for kk in ("royalty_bp", "ad_fund_bp") if kk not in d or d.get(kk) is None))
        r_bp = u.int_in(d.get("royalty_bp"), 0, 10000)
        a_bp = u.int_in(d.get("ad_fund_bp"), 0, 10000)
        if r_bp is None or a_bp is None:
            return u.inv(tid, "bad_rate")
        use_csv = d.get("sales_csv") is not None
        use_rows = d.get("rows") is not None
        if not use_csv and not use_rows:
            return u.need(tid, ["rows_or_sales_csv"])
        hdr = ("location", "gross_sales_cents", "sales_tax_cents", "gift_card_cents")
        parsed = []
        if use_csv:
            raw = d.get("sales_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "bad_csv_rows")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_csv_row")
                if [x.strip() if isinstance(x, str) else x for x in r] == list(hdr):
                    continue
                if not isinstance(r[0], str) or r[0].strip() == "":
                    return u.inv(tid, "bad_location")
                g = u.csv_int(r[1], 0, 10 ** 12)
                tx = u.csv_int(r[2], 0, 10 ** 12)
                gc = u.csv_int(r[3], 0, 10 ** 12)
                if g is None or tx is None or gc is None:
                    return u.inv(tid, "bad_csv_int")
                parsed.append((r[0].strip(), g, tx, gc))
            if len(parsed) == 0:
                return u.inv(tid, "bad_csv_rows")
        else:
            rows = d.get("rows")
            if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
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

    def fn_check_freelance(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("milestones", "expenses_cents", "contingency_bp", "deposit_bp")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        ms = d.get("milestones")
        if not isinstance(ms, list) or len(ms) == 0 or len(ms) > 50:
            return u.inv(tid, "bad_milestones")
        exp = u.int_in(d.get("expenses_cents"), 0, 10 ** 12)
        cbp = u.int_in(d.get("contingency_bp"), 0, 10000)
        dbp = u.int_in(d.get("deposit_bp"), 0, 10000)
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
            labor = labor + lc
        subtotal = labor + exp
        cont = u.div_he(subtotal * cbp, 10000)
        total = subtotal + cont
        deposit = u.div_he(total * dbp, 10000)
        return {"task_id": tid, "status": "valid", "milestones": out, "labor_cents": labor,
                "expenses_cents": exp, "subtotal_cents": subtotal, "contingency_cents": cont,
                "total_cents": total, "deposit_cents": deposit, "balance_cents": total - deposit}

    def fn_check_401k_comp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        for k in ("plan_included_codes", "plan_excluded_codes", "payroll_earn_codes"):
            if k not in d or d.get(k) is None:
                return u.need(tid, sorted(kk for kk in ("plan_included_codes", "plan_excluded_codes", "payroll_earn_codes")
                                          if kk not in d or d.get(kk) is None))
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
                inc_cents = inc_cents + amt
            else:
                exc_cents = exc_cents + amt
            if matchable and not expected:
                bad_inc.append(code)
            if expected and not matchable:
                bad_exc.append(code)
        return {"task_id": tid, "status": "valid", "included_cents": inc_cents, "excluded_cents": exc_cents,
                "improperly_included": bad_inc, "improperly_excluded": bad_exc,
                "error_count": len(bad_inc) + len(bad_exc)}

    def fn_check_401k_late(tid, d, u):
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
        if not isinstance(entries, list) or len(entries) == 0 or len(entries) > 500:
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
                    lag = lag + 1
            late = lag > threshold
            excess = lag - threshold if late else 0
            if late:
                late_count = late_count + 1
                late_cents = late_cents + amt
                lost_days = lost_days + excess
            out.append({"check_date": cd.isoformat(), "wire_date": wd.isoformat(), "amount_cents": amt,
                        "business_days_lag": lag, "late": late, "lost_earnings_days": excess})
        return {"task_id": tid, "status": "valid", "plan_type": plan, "entries": out,
                "late_count": late_count, "late_cents": late_cents, "total_lost_earnings_days": lost_days}

    def fn_check_aca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("ein", "ale_group_eins", "entities")
        missing = sorted(k for k in req if k not in d or d.get(k) is None)
        if missing:
            return u.need(tid, missing)
        ein = u.str_id(d.get("ein"))
        if ein is None:
            return u.inv(tid, "bad_ein")
        ag = d.get("ale_group_eins")
        ents = d.get("entities")
        if not isinstance(ag, list) or not isinstance(ents, list) or len(ents) == 0 or len(ents) > 100:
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
                p3f[i] = p3f[i] + fv
                p3t[i] = p3t[i] + tv
            combined = combined + max(vals_t)
        return {"task_id": tid, "status": "valid", "part3_full_time_monthly": p3f,
                "part3_total_monthly": p3t, "combined_1095c_forms": combined,
                "efile_required": combined >= 10, "part4_ale_group_eins": sorted(all_eins)}

    CHECK_FNS = {
        "franchise-royalty-calc": fn_check_franchise,
        "freelance-project-quote": fn_check_freelance,
        "hr-401k-compensation-def-audit": fn_check_401k_comp,
        "hr-401k-late-remittance-calc": fn_check_401k_late,
        "hr-aca-1094c-agg-ale-efile": fn_check_aca,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_headcount(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        fields = ("department", "entity", "start", "hires", "transfers_in", "terms", "transfers_out", "end")
        missing = []
        for f in fields:
            x = d.get(f)
            if x is None or (isinstance(x, str) and x.strip() == ""):
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        dept = u.str_id(d.get("department"))
        legal = u.str_id(d.get("entity"))
        if dept is None or legal is None:
            return u.inv(tid, "hc_id")
        nums = {}
        for f in fields[2:]:
            x = u.int_in(d.get(f), 0, 100000000)
            if x is None:
                return u.inv(tid, "hc_int")
            nums[f] = x
        net = nums["start"] + nums["hires"] + nums["transfers_in"] - nums["terms"] - nums["transfers_out"] - nums["end"]
        if net != 0:
            return u.inv(tid, "hc_delta")
        return {"task_id": tid, "status": "valid", "department": dept, "entity": legal,
                "start_hc": nums["start"], "end_hc": nums["end"], "delta": 0}

    def fn_check_rbac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        r = d.get("review_id")
        if r is None or (isinstance(r, str) and r.strip() == ""):
            return u.need(tid, ["review_id"])
        if u.str_id(r) is None:
            return u.inv(tid, "rbac_review")
        j = d.get("roles")
        c = d.get("roles_csv")
        jok = j is not None and not (isinstance(j, str) and j.strip() == "")
        cok = c is not None and not (isinstance(c, str) and c.strip() == "")
        if not jok and not cok:
            return u.need(tid, ["roles"])
        if cok:
            if not isinstance(c, str):
                return u.inv(tid, "rbac_csv")
            table = u.parse_csv(c, ("user", "role", "dept", "perm", "scope_dept"), max_rows=50)
            if table is None:
                return u.inv(tid, "rbac_csv")
        else:
            if not isinstance(j, list) or len(j) > 50:
                return u.inv(tid, "rbac_roles")
            table = j
        flagged = []
        for item in table:
            if isinstance(item, dict):
                vals = [item.get("user"), item.get("role"), item.get("dept"), item.get("perm"), item.get("scope_dept")]
            elif isinstance(item, (list, tuple)) and len(item) == 5:
                vals = list(item)
            else:
                return u.inv(tid, "rbac_row")
            out = []
            for v in vals:
                if not isinstance(v, str):
                    return u.inv(tid, "rbac_row")
                s = u.str_id(v)
                if s is None:
                    return u.inv(tid, "rbac_row")
                out.append(s)
            usr, rol, dep, prm, scp = out
            if rol != "payroll" and rol != "hr":
                excess = prm in ("ssn", "bank", "medical") or (prm == "salary" and scp != dep)
                if excess:
                    flagged.append(usr + ":" + prm)
        flagged = sorted(flagged)
        return {"task_id": tid, "status": "valid", "checked": len(table), "flag_count": len(flagged),
                "flags": flagged, "compliant": len(flagged) == 0}

    def fn_check_adp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        people = d.get("employees")
        if people is None:
            return u.need(tid, ["employees"])
        if not isinstance(people, list):
            return u.inv(tid, "adp_emp")
        if len(people) == 0:
            return u.need(tid, ["employees"])
        if len(people) > 50:
            return u.inv(tid, "adp_emp")
        hsd = hsc = nsd = nsc = hn = nn = 0
        for person in people:
            if not isinstance(person, dict):
                return u.inv(tid, "adp_row")
            pid = u.str_id(person.get("id"))
            high = person.get("hce")
            def_pct = u.int_in(person.get("deferral_bps"), 0, 10000)
            con_pct = u.int_in(person.get("contrib_bps"), 0, 10000)
            if pid is None or not isinstance(high, bool) or def_pct is None or con_pct is None:
                return u.inv(tid, "adp_row")
            if high:
                hsd += def_pct
                hsc += con_pct
                hn += 1
            else:
                nsd += def_pct
                nsc += con_pct
                nn += 1
        if hn == 0 or nn == 0:
            return u.inv(tid, "adp_group")
        hadp = u.div_he(hsd, hn)
        nadp = u.div_he(nsd, nn)
        hacp = u.div_he(hsc, hn)
        nacp = u.div_he(nsc, nn)
        dcap = max(u.div_he(nadp * 125, 100), nadp + 200)
        ccap = max(u.div_he(nacp * 125, 100), nacp + 200)
        dp = hadp <= dcap
        cp = hacp <= ccap
        return {"task_id": tid, "status": "valid", "hce_adp_bps": hadp, "nhce_adp_bps": nadp,
                "adp_max_bps": dcap, "adp_pass": dp, "hce_acp_bps": hacp, "nhce_acp_bps": nacp,
                "acp_max_bps": ccap, "acp_pass": cp, "both_pass": dp and cp}

    def fn_check_ageband(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        required = ("effective_date", "employees", "bill_cents")
        gaps = []
        for name in required:
            x = d.get(name)
            if x is None or (isinstance(x, str) and x.strip() == ""):
                gaps.append(name)
        if gaps:
            return u.need(tid, gaps)
        asof = u.parse_date(d.get("effective_date"))
        if asof is None:
            return u.inv(tid, "age_date")
        members = d.get("employees")
        if not isinstance(members, list):
            return u.inv(tid, "age_employees")
        if len(members) == 0:
            return u.need(tid, ["employees"])
        if len(members) > 50:
            return u.inv(tid, "age_employees")
        billed = u.int_in(d.get("bill_cents"), 0, 1000000000000)
        if billed is None:
            return u.inv(tid, "age_bill")
        cents = 0
        for member in members:
            if not isinstance(member, dict):
                return u.inv(tid, "age_row")
            mid = u.str_id(member.get("id"))
            dob = u.parse_date(member.get("birth_date"))
            units = u.int_in(member.get("coverage_k"), 0, 100000)
            if mid is None:
                return u.inv(tid, "age_emp")
            if dob is None:
                return u.inv(tid, "age_date")
            if units is None:
                return u.inv(tid, "age_cov")
            years = asof.year - dob.year - ((asof.month, asof.day) < (dob.month, dob.day))
            if years < 0 or years > 120:
                return u.inv(tid, "age_date")
            if years < 30:
                c = 10
            elif years < 40:
                c = 15
            elif years < 50:
                c = 25
            elif years < 60:
                c = 40
            elif years < 70:
                c = 65
            else:
                c = 100
            cents += units * c
        if cents != billed:
            return u.inv(tid, "invoice_mismatch")
        return {"task_id": tid, "status": "valid", "total_cents": cents, "bill_cents": billed,
                "delta_cents": 0, "matched": True, "employee_count": len(members)}

    def fn_check_edi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        gaps = []
        if d.get("hris") is None:
            gaps.append("hris")
        if d.get("edi") is None:
            gaps.append("edi")
        if gaps:
            return u.need(tid, gaps)
        hris = d.get("hris")
        edi = d.get("edi")
        if not isinstance(hris, list) or not isinstance(edi, list):
            return u.inv(tid, "edi_list")
        if len(hris) == 0:
            return u.need(tid, ["hris"])
        if len(edi) == 0:
            return u.need(tid, ["edi"])
        if len(hris) > 50 or len(edi) > 50:
            return u.inv(tid, "edi_list")
        h_st = {}
        h_pr = {}
        h_new = {}
        for person in hris:
            if not isinstance(person, dict):
                return u.inv(tid, "edi_row")
            key = u.str_id(person.get("id"))
            stat = person.get("status")
            amt = u.int_in(person.get("prem"), 0, 1000000000000)
            isnew = person.get("new")
            if key is None or stat not in ("active", "terminated") or amt is None or not isinstance(isnew, bool):
                return u.inv(tid, "edi_row")
            if key in h_st:
                return u.inv(tid, "edi_dup")
            h_st[key] = stat
            h_pr[key] = amt
            h_new[key] = isnew
        e_act = {}
        for person in edi:
            if not isinstance(person, dict):
                return u.inv(tid, "edi_row")
            key = u.str_id(person.get("id"))
            stat = person.get("status")
            amt = u.int_in(person.get("prem"), 0, 1000000000000)
            if key is None or stat not in ("active", "terminated") or amt is None:
                return u.inv(tid, "edi_row")
            if key in e_act:
                return u.inv(tid, "edi_dup")
            if stat == "active":
                e_act[key] = amt
        ghosts = sorted([k for k in e_act if k in h_st and h_st[k] == "terminated"])
        missing = sorted([k for k in h_st if h_st[k] == "active" and h_new[k] and k not in e_act])
        g_cents = sum(e_act[k] for k in ghosts)
        m_cents = sum(h_pr[k] for k in missing)
        return {"task_id": tid, "status": "valid", "ghost_ids": ghosts, "missing_ids": missing,
                "ghost_exp_cents": g_cents, "missing_exp_cents": m_cents, "ghost_count": len(ghosts),
                "missing_count": len(missing)}

    CHECK_FNS = {
        "hr-analytics-headcount-walk": fn_check_headcount,
        "hr-analytics-hris-pii-rbac-audit": fn_check_rbac,
        "hr-ben-401k-adp-acp-testing": fn_check_adp,
        "hr-ben-carrier-ageband-invoice": fn_check_ageband,
        "hr-ben-edi-834-hris-reconcile": fn_check_edi,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_travel(tid, d, u):
        trip_list = d.get("trips")
        if type(trip_list) is not list or len(trip_list) > 50:
            return u.inv(tid, "bad_shape")
        req_keys = frozenset(("id", "tier", "kit", "signoff"))
        seen_ids = set()
        flagged_ids = []
        ok_count = 0
        for rec in trip_list:
            if type(rec) is not dict or rec.keys() != req_keys:
                return u.inv(tid, "bad_shape")
            trip_id = u.str_id(rec["id"], 40)
            risk_tier = u.int_in(rec["tier"], 1, 4)
            has_kit = rec["kit"]
            has_sign = rec["signoff"]
            if trip_id is None or risk_tier is None or type(has_kit) is not bool or type(has_sign) is not bool:
                return u.inv(tid, "bad_value")
            if trip_id in seen_ids:
                return u.inv(tid, "dup_id")
            seen_ids.add(trip_id)
            if risk_tier >= 3 and not (has_kit and has_sign):
                flagged_ids.append(trip_id)
            else:
                ok_count += 1
        return {
            "task_id": tid,
            "status": "valid",
            "flagged": flagged_ids,
            "flagged_count": len(flagged_ids),
            "clear_count": ok_count,
        }

    def fn_check_holiday(tid, d, u):
        raw_days = d.get("days")
        if type(raw_days) is not list or not (1 <= len(raw_days) <= 14):
            return u.inv(tid, "bad_shape")
        target_days = set()
        for entry in raw_days:
            dt_val = u.parse_date(entry)
            if dt_val is None:
                return u.inv(tid, "bad_value")
            if dt_val in target_days:
                return u.inv(tid, "dup_id")
            target_days.add(dt_val)
        raw_offices = d.get("offices")
        if type(raw_offices) is not list or not (1 <= len(raw_offices) <= 20):
            return u.inv(tid, "bad_shape")
        floor_staff = u.int_in(d.get("min_staff"), 0, 100000)
        if floor_staff is None:
            return u.inv(tid, "bad_value")
        office_keys = frozenset(("id", "staff", "hol", "pto"))
        sites = []
        seen_sites = set()
        for site in raw_offices:
            if type(site) is not dict or site.keys() != office_keys:
                return u.inv(tid, "bad_shape")
            sid_txt = u.str_id(site["id"], 40)
            headcount = u.int_in(site["staff"], 0, 100000)
            if sid_txt is None or headcount is None:
                return u.inv(tid, "bad_value")
            if sid_txt in seen_sites:
                return u.inv(tid, "dup_id")
            seen_sites.add(sid_txt)
            hol_list, pto_map = site["hol"], site["pto"]
            if type(hol_list) is not list or len(hol_list) > 30 or type(pto_map) is not dict or len(pto_map) > 30:
                return u.inv(tid, "bad_shape")
            closed_dates = set()
            for hd_s in hol_list:
                hd_v = u.parse_date(hd_s)
                if hd_v is None:
                    return u.inv(tid, "bad_value")
                closed_dates.add(hd_v)
            leave_by_day = {}
            for k_s, cnt_raw in pto_map.items():
                k_dt = u.parse_date(k_s)
                cnt_v = u.int_in(cnt_raw, 0, 100000)
                if k_dt is None or cnt_v is None:
                    return u.inv(tid, "bad_value")
                leave_by_day[k_dt] = cnt_v
            sites.append((sid_txt, headcount, closed_dates, leave_by_day))
        multi_site = len(sites) > 1
        findings = []
        for cur_day in sorted(target_days):
            on_duty = 0
            dark_sites = []
            for sid_txt, headcount, closed_dates, leave_by_day in sites:
                present = 0 if cur_day in closed_dates else max(0, headcount - leave_by_day.get(cur_day, 0))
                on_duty += present
                if present == 0:
                    dark_sites.append(sid_txt)
            if on_duty < floor_staff or (multi_site and dark_sites):
                findings.append({"date": cur_day.isoformat(), "total": on_duty, "dark": dark_sites})
        return {"task_id": tid, "status": "valid", "alerts": findings, "alert_count": len(findings)}

    def fn_check_dlq(tid, d, u):
        ref_dt = u.parse_date(d.get("as_of"))
        if ref_dt is None:
            return u.inv(tid, "bad_value")
        cols = ("eid", "emp", "cc", "hire", "term", "email")
        col_set = frozenset(cols)
        items = []
        if "dlq_csv" in d:
            table = u.parse_csv(d.get("dlq_csv"), cols, 50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for cells in table:
                items.append(dict(zip(cols, cells)))
        else:
            raw_rows = d.get("rows")
            if type(raw_rows) is not list or len(raw_rows) > 50:
                return u.inv(tid, "bad_shape")
            for obj in raw_rows:
                if type(obj) is not dict or obj.keys() != col_set:
                    return u.inv(tid, "bad_shape")
                if any(type(obj[k]) is not str or len(obj[k]) > 80 for k in cols):
                    return u.inv(tid, "bad_value")
                items.append(obj)
        email_freq = {}
        for rec in items:
            if u.str_id(rec["eid"], 40) is None or u.str_id(rec["emp"], 40) is None or u.str_id(rec["email"], 60) is None:
                return u.inv(tid, "bad_value")
            email_freq[rec["email"]] = email_freq.get(rec["email"], 0) + 1
        summary = {"missing_cost_center": 0, "invalid_iso_date": 0, "future_term_date": 0, "duplicate_email": 0}
        classified = []
        for rec in items:
            tags = []
            if not rec["cc"].strip():
                tags.append("missing_cost_center")
            dt_hire = u.parse_date(rec["hire"])
            dt_term = u.parse_date(rec["term"])
            if dt_hire is None or dt_term is None:
                tags.append("invalid_iso_date")
            elif dt_term > ref_dt:
                tags.append("future_term_date")
            if email_freq[rec["email"]] > 1:
                tags.append("duplicate_email")
            for tag in tags:
                summary[tag] += 1
            classified.append({"eid": rec["eid"], "codes": tags})
        return {"task_id": tid, "status": "valid", "classifications": classified, "counts": summary}

    def fn_check_hybrid(tid, d, u):
        floor_arr = d.get("floors")
        area_per = u.int_in(d.get("sqft_per_desk"), 1, 100000)
        if type(floor_arr) is not list or not (1 <= len(floor_arr) <= 50):
            return u.inv(tid, "bad_shape")
        if area_per is None:
            return u.inv(tid, "bad_value")
        req_keys = frozenset(("id", "desks", "mon", "tue", "wed", "thu", "fri"))
        seen_fl = set()
        results = []
        surplus_area_sum = 0
        for obj in floor_arr:
            if type(obj) is not dict or obj.keys() != req_keys:
                return u.inv(tid, "bad_shape")
            fl_id = u.str_id(obj["id"], 40)
            if fl_id is None:
                return u.inv(tid, "bad_value")
            if fl_id in seen_fl:
                return u.inv(tid, "dup_id")
            seen_fl.add(fl_id)
            nums = {}
            for k in ("desks", "mon", "tue", "wed", "thu", "fri"):
                nv = u.int_in(obj[k], 0, 1000000)
                if nv is None:
                    return u.inv(tid, "bad_value")
                nums[k] = nv
            desks = nums["desks"]
            if desks < 1:
                return u.inv(tid, "bad_value")
            mid_peak = max(nums["tue"], nums["wed"], nums["thu"])
            edge_avg = u.div_he(nums["mon"] + nums["fri"], 2)
            extra_desks = desks - mid_peak if desks > mid_peak else 0
            extra_sf = extra_desks * area_per
            surplus_area_sum += extra_sf
            results.append({
                "id": fl_id,
                "peak_swipes": mid_peak,
                "peak_occ_pct": u.div_he(mid_peak * 100, desks),
                "low_avg_swipes": edge_avg,
                "low_occ_pct": u.div_he(edge_avg * 100, desks),
                "desk_ratio_x100": u.div_he(desks * 100, mid_peak) if mid_peak > 0 else None,
                "surplus_sqft": extra_sf,
            })
        return {"task_id": tid, "status": "valid", "floors": results, "total_surplus_sqft": surplus_area_sum}

    def fn_check_jobs(tid, d, u):
        cols = ("board", "spend_cents", "apps", "qual", "hires")
        col_set = frozenset(cols)
        parsed = []
        if "spend_csv" in d:
            table = u.parse_csv(d.get("spend_csv"), cols, 50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for cells in table:
                name = u.str_id(cells[0], 40)
                spend_c = u.csv_int(cells[1], 0, 1000000000)
                n_app = u.csv_int(cells[2], 0, 1000000)
                n_qual = u.csv_int(cells[3], 0, 1000000)
                n_hire = u.csv_int(cells[4], 0, 1000000)
                if None in (name, spend_c, n_app, n_qual, n_hire) or n_qual > n_app or n_hire > n_qual:
                    return u.inv(tid, "bad_value")
                parsed.append((name, spend_c, n_app, n_qual, n_hire))
        else:
            raw_rows = d.get("rows")
            if type(raw_rows) is not list or len(raw_rows) > 50:
                return u.inv(tid, "bad_shape")
            for obj in raw_rows:
                if type(obj) is not dict or obj.keys() != col_set:
                    return u.inv(tid, "bad_shape")
                name = u.str_id(obj["board"], 40)
                spend_c = u.int_in(obj["spend_cents"], 0, 1000000000)
                n_app = u.int_in(obj["apps"], 0, 1000000)
                n_qual = u.int_in(obj["qual"], 0, 1000000)
                n_hire = u.int_in(obj["hires"], 0, 1000000)
                if None in (name, spend_c, n_app, n_qual, n_hire) or n_qual > n_app or n_hire > n_qual:
                    return u.inv(tid, "bad_value")
                parsed.append((name, spend_c, n_app, n_qual, n_hire))
        board_rows = []
        no_hire = []
        for name, spend_c, n_app, n_qual, n_hire in parsed:
            if n_hire == 0:
                no_hire.append(name)
            board_rows.append({
                "board": name,
                "cpa_cents": u.div_he(spend_c, n_app) if n_app else None,
                "cpq_cents": u.div_he(spend_c, n_qual) if n_qual else None,
                "cph_cents": u.div_he(spend_c, n_hire) if n_hire else None,
            })
        return {"task_id": tid, "status": "valid", "boards": board_rows, "zero_hire_boards": sorted(no_hire)}

    CHECK_FNS = {
        "hr-biz-exec-travel-security-log": fn_check_travel,
        "hr-biz-global-holiday-bridge-opt": fn_check_holiday,
        "hr-biz-hris-api-webhook-dlq-qa": fn_check_dlq,
        "hr-biz-hybrid-badge-desk-ratio": fn_check_hybrid,
        "hr-biz-job-board-cpl-cpq-roi": fn_check_jobs,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_lsa(tid, d, u):
        emp = u.str_id(d.get("employee_id"))
        if emp is None:
            return u.inv(tid, "bad_employee")
        c = d.get("category")
        if type(c) is not str or c not in {"wellness", "wfh", "gym", "gear"}:
            return u.inv(tid, "bad_category")
        wallet = u.int_in(d.get("wallet_cents"), 0, 10**9)
        if wallet is None:
            return u.inv(tid, "bad_wallet")
        amt = u.int_in(d.get("amount_cents"), 1, 10**9)
        if amt is None:
            return u.inv(tid, "bad_amount")
        if amt > wallet:
            return u.inv(tid, "exceeds_wallet")
        taxable = c in ("gym", "gear")
        return {
            "task_id": tid, "status": "valid", "employee_id": emp, "category": c,
            "wallet_before_cents": wallet, "wallet_after_cents": wallet - amt,
            "taxable_payroll_cents": amt if taxable else 0,
            "treatment": "taxable" if taxable else "shielded",
        }

    def fn_check_ma(tid, d, u):
        emp = u.str_id(d.get("employee_id"))
        if emp is None:
            return u.inv(tid, "bad_employee")
        level = d.get("level")
        if type(level) is not str or level not in {"ic3", "ic4", "mgr"}:
            return u.inv(tid, "bad_level")
        pto = u.int_in(d.get("pto_hours"), 0, 5000)
        if pto is None:
            return u.inv(tid, "bad_pto")
        start = u.parse_date(d.get("start_date"))
        asof = u.parse_date(d.get("as_of"))
        if start is None or asof is None or asof < start:
            return u.inv(tid, "bad_dates")
        plan = d.get("plan")
        if type(plan) is not str or plan not in {"ppo", "hdhp"}:
            return u.inv(tid, "bad_plan")
        rate = u.int_in(d.get("hourly_cents"), 0, 10**7)
        if rate is None:
            return u.inv(tid, "bad_rate")
        gmap = {"ic3": ("L3", 160), "ic4": ("L4", 200), "mgr": ("M1", 240)}
        mapped, cap = gmap[level]
        excess = max(0, pto - cap)
        gf = plan == "ppo"
        return {
            "task_id": tid, "status": "valid", "employee_id": emp, "mapped_level": mapped,
            "tenure_days": (asof - start).days, "pto_cap_hours": cap, "pto_excess_hours": excess,
            "pto_payout_cents": excess * rate, "grandfathered": gf, "plan": plan,
            "plan_delta_cents": 0 if gf else 25000,
        }

    def fn_check_meal(tid, d, u):
        invoice = u.str_id(d.get("invoice_id"))
        if invoice is None:
            return u.inv(tid, "bad_invoice")
        mtype = d.get("meal_type")
        if type(mtype) is not str or mtype not in {"conv", "team", "client"}:
            return u.inv(tid, "bad_type")
        amt = u.int_in(d.get("amount_cents"), 1, 10**9)
        if amt is None:
            return u.inv(tid, "bad_amount")
        att = u.int_in(d.get("attendees"), 1, 100000)
        if att is None:
            return u.inv(tid, "bad_attendees")
        full = mtype == "conv"
        ded = amt if full else u.div_he(amt, 2)
        return {
            "task_id": tid, "status": "valid", "invoice_id": invoice, "meal_type": mtype,
            "amount_cents": amt, "attendees": att, "gl100_cents": amt if full else 0,
            "gl50_cents": 0 if full else amt, "deductible_cents": ded,
            "nondeductible_cents": amt - ded, "per_attendee_cents": u.div_he(amt, att),
        }

    def fn_check_warden(tid, d, u):
        floor = u.str_id(d.get("floor_id"))
        if floor is None:
            return u.inv(tid, "bad_floor")
        day = u.parse_date(d.get("day"))
        if day is None:
            return u.inv(tid, "bad_day")
        occ = d.get("occupied")
        if type(occ) is not bool:
            return u.inv(tid, "bad_occupied")
        wardens = d.get("wardens")
        if type(wardens) is not list or len(wardens) > 500:
            return u.inv(tid, "bad_wardens")
        wset = set()
        for item in wardens:
            sid = u.str_id(item)
            if sid is None:
                return u.inv(tid, "bad_wardens")
            wset.add(sid)
        aed = d.get("aed")
        if type(aed) is not list or len(aed) > 500:
            return u.inv(tid, "bad_aed")
        aset = set()
        for item in aed:
            sid = u.str_id(item)
            if sid is None:
                return u.inv(tid, "bad_aed")
            aset.add(sid)
        if day.weekday() >= 5:
            return u.inv(tid, "not_weekday")
        wc, ac = len(wset), len(aset)
        return {
            "task_id": tid, "status": "valid", "floor_id": floor, "day": d.get("day"),
            "occupied": occ, "warden_count": wc, "aed_count": ac,
            "covered": (not occ) or (wc >= 2 and ac >= 1),
        }

    def fn_check_ergo(tid, d, u):
        emp = u.str_id(d.get("employee_id"))
        if emp is None:
            return u.inv(tid, "bad_employee")
        start = u.parse_date(d.get("start_date"))
        claim = u.parse_date(d.get("claim_date"))
        if start is None or claim is None or claim < start:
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
        if (claim - start).days <= 30:
            return u.inv(tid, "not_eligible")
        if prior + amt > 100000:
            return u.inv(tid, "over_cap")
        need_tag = amt >= 50000
        return {
            "task_id": tid, "status": "valid", "employee_id": emp,
            "balance_cents": 100000 - prior - amt,
            "asset_tag_required": need_tag, "asset_tag_ok": (not need_tag) or ser != "",
        }

    CHECK_FNS = {
        "hr-biz-lsa-lifestyle-tax-split": fn_check_lsa,
        "hr-biz-ma-census-harmonization": fn_check_ma,
        "hr-biz-office-catering-meal-132": fn_check_meal,
        "hr-biz-office-emergency-warden": fn_check_warden,
        "hr-biz-onsite-ergonomic-stipend": fn_check_ergo,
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
