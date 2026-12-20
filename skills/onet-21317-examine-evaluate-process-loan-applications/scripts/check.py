#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21317-examine-evaluate-process-loan-applications."""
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
  "onet-21317-examine-evaluate-process-loan-applications": "onet-21317-examine-evaluate-process-loan-applications",
  "onet-21318-approve-reject-coordinate-approval-rejection": "onet-21318-approve-reject-coordinate-approval-rejection",
  "onet-21320-prepare-financial-regulatory-reports-required": "onet-21320-prepare-financial-regulatory-reports-required",
  "onet-21321-develop-analyze-assess-current-future": "onet-21321-develop-analyze-assess-current-future",
  "onet-21323-evaluate-financial-reporting-accounting-collectio": "onet-21323-evaluate-financial-reporting-accounting-collectio",
  "onet-21326-review-collection-reports-status-collections": "onet-21326-review-collection-reports-status-collections",
  "onet-21327-establish-custody-control-assets-records": "onet-21327-establish-custody-control-assets-records",
  "onet-21329-review-reports-securities-transactions-price": "onet-21329-review-reports-securities-transactions-price",
  "onet-21345-analyze-aspects-corporate-logistics-most": "onet-21345-analyze-aspects-corporate-logistics-most",
  "onet-21349-analyze-financial-impact-proposed-logistics": "onet-21349-analyze-financial-impact-proposed-logistics",
  "onet-21357-analyze-expenditures-financial-develop-plans": "onet-21357-analyze-expenditures-financial-develop-plans",
  "onet-21380-maintain-financial-operational-production-employm": "onet-21380-maintain-financial-operational-production-employm",
  "onet-21392-types-quantities-crops-plants-livestock": "onet-21392-types-quantities-crops-plants-livestock",
  "onet-21416-write-budgets-plan-recreational-programs": "onet-21416-write-budgets-plan-recreational-programs",
  "onet-21469-monitor-costs-incurred-project-staff": "onet-21469-monitor-costs-incurred-project-staff",
  "onet-21478-report-project-status-budget-resources": "onet-21478-report-project-status-budget-resources",
  "onet-21637-calculate-amount-debt-funds-available": "onet-21637-calculate-amount-debt-funds-available",
  "onet-21642-establish-payment-priorities-according-credit": "onet-21642-establish-payment-priorities-according-credit",
  "onet-21645-match-individuals-needs-eligibility-available": "onet-21645-match-individuals-needs-eligibility-available",
  "onet-2563-monitor-bank-vaults-cash-balances": "onet-2563-monitor-bank-vaults-cash-balances"
}
REQ_FIELDS = {
  "onet-21317-examine-evaluate-process-loan-applications": [
    "loan_amt",
    "collat",
    "fico",
    "dti_bps"
  ],
  "onet-21318-approve-reject-coordinate-approval-rejection": [
    "req_lim",
    "ebitda",
    "cur_debt",
    "max_lev_x10"
  ],
  "onet-21320-prepare-financial-regulatory-reports-required": [
    "tier1_c",
    "rwa_c",
    "min_bps"
  ],
  "onet-21321-develop-analyze-assess-current-future": [
    "rev",
    "ebitda",
    "tot_debt",
    "cash"
  ],
  "onet-21323-evaluate-financial-reporting-accounting-collectio": [
    "controls",
    "passed",
    "defic",
    "max_def"
  ],
  "onet-21326-review-collection-reports-status-collections": [
    "billed",
    "collected",
    "past_due"
  ],
  "onet-21327-establish-custody-control-assets-records": [
    "assets",
    "vaulted",
    "audited"
  ],
  "onet-21329-review-reports-securities-transactions-price": [
    "shares",
    "buy_px",
    "sell_px",
    "comm_c"
  ],
  "onet-21345-analyze-aspects-corporate-logistics-most": [
    "shipments",
    "on_time",
    "damaged",
    "frt_spend"
  ],
  "onet-21349-analyze-financial-impact-proposed-logistics": [
    "cur_ann",
    "new_ann",
    "trans_c"
  ],
  "onet-21357-analyze-expenditures-financial-develop-plans": [
    "opex_y1",
    "capex_y1",
    "rev_y1",
    "cap_bps"
  ],
  "onet-21380-maintain-financial-operational-production-employm": [
    "acres",
    "yield_ac",
    "px_unit",
    "cost_ac"
  ],
  "onet-21392-types-quantities-crops-plants-livestock": [
    "tot_ac",
    "corn_ac",
    "soy_ac",
    "corn_net",
    "soy_net"
  ],
  "onet-21416-write-budgets-plan-recreational-programs": [
    "parts",
    "fee_part",
    "staff_c",
    "eq_c"
  ],
  "onet-21469-monitor-costs-incurred-project-staff": [
    "budget",
    "hrs_used",
    "hr_rate",
    "non_lab"
  ],
  "onet-21478-report-project-status-budget-resources": [
    "plan_v",
    "earn_v",
    "act_c"
  ],
  "onet-21637-calculate-amount-debt-funds-available": [
    "debt",
    "avail_mo",
    "reserve_c"
  ],
  "onet-21642-establish-payment-priorities-according-credit": [
    "bal_a",
    "apr_a",
    "bal_b",
    "apr_b"
  ],
  "onet-21645-match-individuals-needs-eligibility-available": [
    "need_c",
    "grant_c",
    "loan_c",
    "efc_c"
  ],
  "onet-2563-monitor-bank-vaults-cash-balances": [
    "open_c",
    "dep_c",
    "wdr_c",
    "counted_c"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21317-examine-evaluate-process-loan-applications": [
    "collat",
    "dti_bps",
    "fico",
    "loan_amt"
  ],
  "onet-21318-approve-reject-coordinate-approval-rejection": [
    "cur_debt",
    "ebitda",
    "max_lev_x10",
    "req_lim"
  ],
  "onet-21320-prepare-financial-regulatory-reports-required": [
    "min_bps",
    "rwa_c",
    "tier1_c"
  ],
  "onet-21321-develop-analyze-assess-current-future": [
    "cash",
    "ebitda",
    "rev",
    "tot_debt"
  ],
  "onet-21323-evaluate-financial-reporting-accounting-collectio": [
    "controls",
    "defic",
    "max_def",
    "passed"
  ],
  "onet-21326-review-collection-reports-status-collections": [
    "billed",
    "collected",
    "past_due"
  ],
  "onet-21327-establish-custody-control-assets-records": [
    "assets",
    "audited",
    "vaulted"
  ],
  "onet-21329-review-reports-securities-transactions-price": [
    "buy_px",
    "comm_c",
    "sell_px",
    "shares"
  ],
  "onet-21345-analyze-aspects-corporate-logistics-most": [
    "damaged",
    "frt_spend",
    "on_time",
    "shipments"
  ],
  "onet-21349-analyze-financial-impact-proposed-logistics": [
    "cur_ann",
    "new_ann",
    "trans_c"
  ],
  "onet-21357-analyze-expenditures-financial-develop-plans": [
    "cap_bps",
    "capex_y1",
    "opex_y1",
    "rev_y1"
  ],
  "onet-21380-maintain-financial-operational-production-employm": [
    "acres",
    "cost_ac",
    "px_unit",
    "yield_ac"
  ],
  "onet-21392-types-quantities-crops-plants-livestock": [
    "corn_ac",
    "corn_net",
    "soy_ac",
    "soy_net",
    "tot_ac"
  ],
  "onet-21416-write-budgets-plan-recreational-programs": [
    "eq_c",
    "fee_part",
    "parts",
    "staff_c"
  ],
  "onet-21469-monitor-costs-incurred-project-staff": [
    "budget",
    "hr_rate",
    "hrs_used",
    "non_lab"
  ],
  "onet-21478-report-project-status-budget-resources": [
    "act_c",
    "earn_v",
    "plan_v"
  ],
  "onet-21637-calculate-amount-debt-funds-available": [
    "avail_mo",
    "debt",
    "reserve_c"
  ],
  "onet-21642-establish-payment-priorities-according-credit": [
    "apr_a",
    "apr_b",
    "bal_a",
    "bal_b"
  ],
  "onet-21645-match-individuals-needs-eligibility-available": [
    "efc_c",
    "grant_c",
    "loan_c",
    "need_c"
  ],
  "onet-2563-monitor-bank-vaults-cash-balances": [
    "counted_c",
    "dep_c",
    "open_c",
    "wdr_c"
  ]
}.items()}
CSV_MODES = {}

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

    def fn_check_ln_evl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["loan_amt"], 1, 10**12)
        c = u.int_in(d["collat"], 1, 10**12)
        f = u.int_in(d["fico"], 300, 850)
        t = u.int_in(d["dti_bps"], 0, 10000)
        if any(x is None for x in (l, c, f, t)):
            return u.inv(tid, "bad_input")
        rat = rhe(10000 * l, c)
        eq = c - l if c > l else 0
        ok = not (rat > 8000 or f < 660 or t > 4300)
        return {
            "task_id": tid,
            "status": "valid",
            "ltv_bps": rat,
            "equity_buf": eq,
            "eligible": ok,
        }

    def fn_check_loc_dec(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_lim"], 1, 10**12)
        e = u.int_in(d["ebitda"], 1, 10**12)
        c = u.int_in(d["cur_debt"], 0, 10**12)
        m = u.int_in(d["max_lev_x10"], 5, 200)
        if any(v is None for v in (r, e, c, m)):
            return u.inv(tid, "bad_input")
        dbt = r + c
        mult = he(10 * dbt, e)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_debt": dbt,
            "lev_x10": mult,
            "approve": not (mult > m),
        }

    def fn_check_reg_rpt(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tier1_c"], 1, 10**13)
        r = u.int_in(d["rwa_c"], 1, 10**13)
        m = u.int_in(d["min_bps"], 100, 3000)
        if any(x is None for x in (t, r, m)):
            return u.inv(tid, "bad_input")
        rat = rhe(10000 * t, r)
        head = rat - m
        return {
            "task_id": tid,
            "status": "valid",
            "cet1_bps": rat,
            "buf_bps": head,
            "compliant": head >= 0,
        }

    def fn_check_frm_sts(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            v = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sg * v
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rev"], 1, 10**13)
        e = u.int_in(d["ebitda"], 1, 10**12)
        b = u.int_in(d["tot_debt"], 0, 10**13)
        c = u.int_in(d["cash"], 0, 10**13)
        if any(v is None for v in (r, e, b, c)):
            return u.inv(tid, "bad_input")
        debt_n = b - c
        eb_m = rhe(10000 * e, r)
        lev = rhe(10 * debt_n, e)
        return {
            "task_id": tid,
            "status": "valid",
            "net_debt": debt_n,
            "mgn_bps": eb_m,
            "nd_ebitda_x10": lev,
        }

    def fn_check_rpt_ctl(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["controls"], 1, 10**5)
        p = u.int_in(d["passed"], 0, 10**5)
        f = u.int_in(d["defic"], 0, 10**5)
        m = u.int_in(d["max_def"], 0, 10**5)
        if any(x is None for x in (n, p, f, m)) or p > n:
            return u.inv(tid, "bad_input")
        miss_c = n - p
        rate = he(10000 * p, n)
        ok = (miss_c == 0) and (not (f > m))
        return {
            "task_id": tid,
            "status": "valid",
            "failed": miss_c,
            "pass_bps": rate,
            "effective": ok,
        }

    CHECK_FNS = {
        "onet-21317-examine-evaluate-process-loan-applications": fn_check_ln_evl,
        "onet-21318-approve-reject-coordinate-approval-rejection": fn_check_loc_dec,
        "onet-21320-prepare-financial-regulatory-reports-required": fn_check_reg_rpt,
        "onet-21321-develop-analyze-assess-current-future": fn_check_frm_sts,
        "onet-21323-evaluate-financial-reporting-accounting-collectio": fn_check_rpt_ctl,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_col_rpt(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["billed"], 1, 10**12)
        c = u.int_in(d["collected"], 0, 10**12)
        p = u.int_in(d["past_due"], 0, 10**12)
        if any(x is None for x in (b, c, p)) or c + p > b:
            return u.inv(tid, "bad_input")
        rem = b - c
        rc = rhe(10000 * c, b)
        rd = rhe(10000 * p, b)
        return {
            "task_id": tid,
            "status": "valid",
            "out_bal": rem,
            "coll_bps": rc,
            "delinq_bps": rd,
        }

    def fn_check_cus_ctl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["assets"], 1, 10**6)
        v = u.int_in(d["vaulted"], 0, 10**6)
        a = u.int_in(d["audited"], 0, 10**6)
        if any(x is None for x in (n, v, a)) or v > n or a > n:
            return u.inv(tid, "bad_input")
        g1 = n - v
        g2 = n - a
        return {
            "task_id": tid,
            "status": "valid",
            "unvault": g1,
            "unaudit": g2,
            "secured": (g1 + g2) == 0,
        }

    def fn_check_sec_trd(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            v = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sg * v
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["shares"], 1, 10**7)
        b = u.int_in(d["buy_px"], 1, 10**7)
        s = u.int_in(d["sell_px"], 1, 10**7)
        c = u.int_in(d["comm_c"], 0, 10**9)
        if any(x is None for x in (n, b, s, c)):
            return u.inv(tid, "bad_input")
        cost = b * n
        gross = s * n - cost
        net = gross - c
        ret = rhe(10000 * net, cost)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_pnl": gross,
            "net_pnl": net,
            "ret_bps": ret,
        }

    def fn_check_crp_log(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["shipments"], 1, 10**7)
        t = u.int_in(d["on_time"], 0, 10**7)
        m = u.int_in(d["damaged"], 0, 10**7)
        f = u.int_in(d["frt_spend"], 1, 10**12)
        if any(v is None for v in (s, t, m, f)) or t > s or m > s:
            return u.inv(tid, "bad_input")
        rate = he(10000 * t, s)
        unit = he(f, s)
        ok = not (rate < 9500 or m > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "otd_bps": rate,
            "avg_frt": unit,
            "clean_ops": ok,
        }

    def fn_check_log_imp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cur_ann"], 1, 10**12)
        n = u.int_in(d["new_ann"], 1, 10**12)
        t = u.int_in(d["trans_c"], 0, 10**11)
        if any(x is None for x in (c, n, t)):
            return u.inv(tid, "bad_input")
        diff = c - n
        net = diff - t
        return {
            "task_id": tid,
            "status": "valid",
            "ann_sav": diff,
            "yr1_net": net,
            "adopt": diff > t,
        }

    CHECK_FNS = {
        "onet-21326-review-collection-reports-status-collections": fn_check_col_rpt,
        "onet-21327-establish-custody-control-assets-records": fn_check_cus_ctl,
        "onet-21329-review-reports-securities-transactions-price": fn_check_sec_trd,
        "onet-21345-analyze-aspects-corporate-logistics-most": fn_check_crp_log,
        "onet-21349-analyze-financial-impact-proposed-logistics": fn_check_log_imp,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_exp_pln(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["opex_y1"], 0, 10**12)
        c = u.int_in(d["capex_y1"], 0, 10**12)
        r = u.int_in(d["rev_y1"], 1, 10**12)
        b = u.int_in(d["cap_bps"], 1, 10000)
        if any(x is None for x in (o, c, r, b)):
            return u.inv(tid, "bad_input")
        spend = c + o
        ratio = rhe(10000 * spend, r)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_exp": spend,
            "exp_bps": ratio,
            "within_pol": not (ratio > b),
        }

    def fn_check_frm_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["acres"], 1, 10**6)
        y = u.int_in(d["yield_ac"], 1, 10000)
        p = u.int_in(d["px_unit"], 1, 10**7)
        c = u.int_in(d["cost_ac"], 1, 10**8)
        if any(v is None for v in (a, y, p, c)):
            return u.inv(tid, "bad_input")
        qty = y * a
        inc = p * qty
        net = a * (y * p - c)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_units": qty,
            "gross_rev": inc,
            "net_farm": net,
        }

    def fn_check_crp_mix(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tot_ac"], 1, 10**6)
        c = u.int_in(d["corn_ac"], 0, 10**6)
        s = u.int_in(d["soy_ac"], 0, 10**6)
        n1 = u.int_in(d["corn_net"], 0, 10**8)
        n2 = u.int_in(d["soy_net"], 0, 10**8)
        if any(x is None for x in (t, c, s, n1, n2)) or s + c > t:
            return u.inv(tid, "bad_input")
        idle = t - (c + s)
        prof = s * n2 + c * n1
        avg = he(prof, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unplanted": idle,
            "tot_net": prof,
            "net_per_ac": avg,
        }

    def fn_check_rec_bud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["parts"], 1, 10**5)
        f = u.int_in(d["fee_part"], 0, 10**7)
        s = u.int_in(d["staff_c"], 0, 10**10)
        e = u.int_in(d["eq_c"], 0, 10**10)
        if any(v is None for v in (p, f, s, e)):
            return u.inv(tid, "bad_input")
        inc = f * p
        tot = e + s
        gap = tot - inc if tot > inc else 0
        return {
            "task_id": tid,
            "status": "valid",
            "prog_rev": inc,
            "subsidy": gap,
            "self_fund": gap == 0,
        }

    def fn_check_prj_cst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["budget"], 1, 10**11)
        h = u.int_in(d["hrs_used"], 0, 10**6)
        r = u.int_in(d["hr_rate"], 1, 10**7)
        n = u.int_in(d["non_lab"], 0, 10**11)
        if any(x is None for x in (b, h, r, n)):
            return u.inv(tid, "bad_input")
        tot = n + r * h
        left = b - tot
        return {
            "task_id": tid,
            "status": "valid",
            "spent": tot,
            "rem_bud": left,
            "over_bud": left < 0,
        }

    CHECK_FNS = {
        "onet-21357-analyze-expenditures-financial-develop-plans": fn_check_exp_pln,
        "onet-21380-maintain-financial-operational-production-employm": fn_check_frm_rec,
        "onet-21392-types-quantities-crops-plants-livestock": fn_check_crp_mix,
        "onet-21416-write-budgets-plan-recreational-programs": fn_check_rec_bud,
        "onet-21469-monitor-costs-incurred-project-staff": fn_check_prj_cst,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_prj_sts(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["plan_v"], 1, 10**12)
        e = u.int_in(d["earn_v"], 0, 10**12)
        a = u.int_in(d["act_c"], 1, 10**12)
        if any(x is None for x in (p, e, a)):
            return u.inv(tid, "bad_input")
        c_i = rhe(100 * e, a)
        s_i = rhe(100 * e, p)
        ok = not (c_i < 95 or s_i < 95)
        return {
            "task_id": tid,
            "status": "valid",
            "cpi_x100": c_i,
            "spi_x100": s_i,
            "green": ok,
        }

    def fn_check_dbt_liq(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["debt"], 1, 10**12)
        m = u.int_in(d["avail_mo"], 1, 10**10)
        r = u.int_in(d["reserve_c"], 0, 10**12)
        if any(v is None for v in (b, m, r)):
            return u.inv(tid, "bad_input")
        rem = b - r if b > r else 0
        mos = he(rem, m)
        return {
            "task_id": tid,
            "status": "valid",
            "net_debt": rem,
            "mos_pay": mos,
            "instant": rem == 0,
        }

    def fn_check_pay_pri(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b1 = u.int_in(d["bal_a"], 1, 10**11)
        r1 = u.int_in(d["apr_a"], 0, 5000)
        b2 = u.int_in(d["bal_b"], 1, 10**11)
        r2 = u.int_in(d["apr_b"], 0, 5000)
        if any(x is None for x in (b1, r1, b2, r2)):
            return u.inv(tid, "bad_input")
        tot = rhe(r1 * b1, 120000) + rhe(r2 * b2, 120000)
        gap = r1 - r2 if r1 >= r2 else r2 - r1
        return {
            "task_id": tid,
            "status": "valid",
            "tot_mo_int": tot,
            "pay_a_first": not (r1 < r2),
            "rate_gap_bps": gap,
        }

    def fn_check_aid_mch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["need_c"], 1, 10**10)
        g = u.int_in(d["grant_c"], 0, 10**10)
        l = u.int_in(d["loan_c"], 0, 10**10)
        e = u.int_in(d["efc_c"], 0, 10**10)
        if any(v is None for v in (n, g, l, e)):
            return u.inv(tid, "bad_input")
        aid = l + g
        cov = aid + e
        gap = n - cov if n > cov else 0
        return {
            "task_id": tid,
            "status": "valid",
            "tot_aid": aid,
            "unmet_need": gap,
            "fully_met": cov >= n,
        }

    def fn_check_vlt_mon(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["open_c"], 0, 10**12)
        p = u.int_in(d["dep_c"], 0, 10**12)
        w = u.int_in(d["wdr_c"], 0, 10**12)
        c = u.int_in(d["counted_c"], 0, 10**12)
        if any(x is None for x in (o, p, w, c)) or (o + p) < w:
            return u.inv(tid, "bad_input")
        book = (p + o) - w
        diff = c - book
        return {
            "task_id": tid,
            "status": "valid",
            "exp_cash": book,
            "var_cents": diff,
            "balanced": c == book,
        }

    CHECK_FNS = {
        "onet-21478-report-project-status-budget-resources": fn_check_prj_sts,
        "onet-21637-calculate-amount-debt-funds-available": fn_check_dbt_liq,
        "onet-21642-establish-payment-priorities-according-credit": fn_check_pay_pri,
        "onet-21645-match-individuals-needs-eligibility-available": fn_check_aid_mch,
        "onet-2563-monitor-bank-vaults-cash-balances": fn_check_vlt_mon,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Examine, evaluate, or process loan applications": "onet-21317-examine-evaluate-process-loan-applications",
  "Approve, reject, or coordinate the approval or rejection of lines of credit or commercial, real estate": "onet-21318-approve-reject-coordinate-approval-rejection",
  "Prepare financial or regulatory reports required by laws, regulations, or boards of directors": "onet-21320-prepare-financial-regulatory-reports-required",
  "Develop or analyze information to assess the current or future financial status of firms": "onet-21321-develop-analyze-assess-current-future",
  "Evaluate financial reporting systems, accounting or collection procedures": "onet-21323-evaluate-financial-reporting-accounting-collectio",
  "Review collection reports to determine the status of collections and the amounts of outstanding balances": "onet-21326-review-collection-reports-status-collections",
  "Establish procedures for custody or control of assets, records, loan collateral": "onet-21327-establish-custody-control-assets-records",
  "Review reports of securities transactions or price lists to analyze market conditions": "onet-21329-review-reports-securities-transactions-price",
  "Analyze all aspects of corporate logistics": "onet-21345-analyze-aspects-corporate-logistics-most",
  "Analyze the financial impact of proposed logistics changes": "onet-21349-analyze-financial-impact-proposed-logistics",
  "Analyze expenditures and other financial information to develop plans, policies": "onet-21357-analyze-expenditures-financial-develop-plans",
  "Maintain financial, operational, production, or employment records for farms or ranches": "onet-21380-maintain-financial-operational-production-employm",
  "Determine types or quantities of crops, plants, or livestock to be grown and raised": "onet-21392-types-quantities-crops-plants-livestock",
  "Write budgets to plan recreational activities or programs": "onet-21416-write-budgets-plan-recreational-programs",
  "Monitor costs incurred by project staff to identify budget issues": "onet-21469-monitor-costs-incurred-project-staff",
  "Report project status, such as budget, resources, technical issues, or customer satisfaction, to managers": "onet-21478-report-project-status-budget-resources",
  "Calculate amount of debt and funds available to plan methods of payoff and to estimate time for debt liquidation": "onet-21637-calculate-amount-debt-funds-available",
  "Establish payment priorities according to credit terms and interest rates to reduce clients' overall costs": "onet-21642-establish-payment-priorities-according-credit",
  "Match individuals' needs and eligibility with available financial aid programs to provide informed recommendations": "onet-21645-match-individuals-needs-eligibility-available",
  "Monitor bank vaults to ensure cash balances are correct": "onet-2563-monitor-bank-vaults-cash-balances"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Keep every [...] as a JSON array (even 1-element [x]), keep every quoted string as one JSON string verbatim (never unquote numeric strings or split on ; | =), and keep unquoted numbers/booleans exact."]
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
