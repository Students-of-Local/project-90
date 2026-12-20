#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21514-prepare-examine-analyze-accounting-records."""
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
  "onet-21514-prepare-examine-analyze-accounting-records": "onet-21514-prepare-examine-analyze-accounting-records",
  "onet-21515-prepare-adjusting-journal-entries": "onet-21515-prepare-adjusting-journal-entries",
  "onet-21516-review-accounts-discrepancies-reconcile-differenc": "onet-21516-review-accounts-discrepancies-reconcile-differenc",
  "onet-21517-establish-tables-accounts-assign-entries": "onet-21517-establish-tables-accounts-assign-entries",
  "onet-21518-examine-inventory-verify-journal-ledger": "onet-21518-examine-inventory-verify-journal-ledger",
  "onet-21519-analyze-business-operations-trends-costs": "onet-21519-analyze-business-operations-trends-costs",
  "onet-21520-report-management-regarding-finances-establishmen": "onet-21520-report-management-regarding-finances-establishmen",
  "onet-21521-develop-implement-modify-document-recordkeeping": "onet-21521-develop-implement-modify-document-recordkeeping",
  "onet-21522-evaluate-taxpayer-finances-tax-liability": "onet-21522-evaluate-taxpayer-finances-tax-liability",
  "onet-21524-audit-payroll-personnel-records-unemployment": "onet-21524-audit-payroll-personnel-records-unemployment",
  "onet-21525-review-taxpayer-accounts-conduct-audits": "onet-21525-review-taxpayer-accounts-conduct-audits",
  "onet-21526-compute-taxes-owed-prepare-tax": "onet-21526-compute-taxes-owed-prepare-tax",
  "onet-21530-conduct-pre-implementation-audits-programs": "onet-21530-conduct-pre-implementation-audits-programs",
  "onet-21531-develop-maintain-analyze-budgets-preparing": "onet-21531-develop-maintain-analyze-budgets-preparing",
  "onet-21532-prepare-analyze-verify-annual-reports": "onet-21532-prepare-analyze-verify-annual-reports",
  "onet-21533-process-invoices-payment": "onet-21533-process-invoices-payment",
  "onet-21534-review-data-about-material-assets": "onet-21534-review-data-about-material-assets",
  "onet-21549-compute-final-estimation-property-values": "onet-21549-compute-final-estimation-property-values",
  "onet-21575-calculate-tax-bills-properties-multiplying": "onet-21575-calculate-tax-bills-properties-multiplying",
  "onet-21578-taxability-properties-methods-field-inspection": "onet-21578-taxability-properties-methods-field-inspection"
}
REQ_FIELDS = {
  "onet-21514-prepare-examine-analyze-accounting-records": [
    "assets",
    "liabs",
    "equity"
  ],
  "onet-21515-prepare-adjusting-journal-entries": [
    "prepaid",
    "months",
    "used_mo"
  ],
  "onet-21516-review-accounts-discrepancies-reconcile-differenc": [
    "gl_cents",
    "sub_cents",
    "tol_cents"
  ],
  "onet-21517-establish-tables-accounts-assign-entries": [
    "acct_num",
    "amt_cents"
  ],
  "onet-21518-examine-inventory-verify-journal-ledger": [
    "book_qty",
    "cnt_qty",
    "unit_cents"
  ],
  "onet-21519-analyze-business-operations-trends-costs": [
    "rev_cents",
    "cogs_cents",
    "opex_cents"
  ],
  "onet-21520-report-management-regarding-finances-establishmen": [
    "cur_ast",
    "cur_lia",
    "min_x100"
  ],
  "onet-21521-develop-implement-modify-document-recordkeeping": [
    "docs",
    "indexed",
    "dup_cnt"
  ],
  "onet-21522-evaluate-taxpayer-finances-tax-liability": [
    "income",
    "deduct",
    "rate_bps",
    "credits"
  ],
  "onet-21524-audit-payroll-personnel-records-unemployment": [
    "wages",
    "cap_wage",
    "ui_bps"
  ],
  "onet-21525-review-taxpayer-accounts-conduct-audits": [
    "reported",
    "verified",
    "pen_bps"
  ],
  "onet-21526-compute-taxes-owed-prepare-tax": [
    "tax_due",
    "withheld",
    "est_paid"
  ],
  "onet-21530-conduct-pre-implementation-audits-programs": [
    "cases",
    "passed",
    "blockers"
  ],
  "onet-21531-develop-maintain-analyze-budgets-preparing": [
    "budget",
    "actual",
    "warn_bps"
  ],
  "onet-21532-prepare-analyze-verify-annual-reports": [
    "beg_eq",
    "net_inc",
    "dividends",
    "end_eq"
  ],
  "onet-21533-process-invoices-payment": [
    "po_cents",
    "inv_cents",
    "rcvd_cents",
    "tol_cents"
  ],
  "onet-21534-review-data-about-material-assets": [
    "assets",
    "liabs",
    "shares"
  ],
  "onet-21549-compute-final-estimation-property-values": [
    "repl_cents",
    "age_yrs",
    "life_yrs",
    "land_cents"
  ],
  "onet-21575-calculate-tax-bills-properties-multiplying": [
    "assessed",
    "mill_x10",
    "homestead"
  ],
  "onet-21578-taxability-properties-methods-field-inspection": [
    "total_sqft",
    "exempt_sqft",
    "tax_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21514-prepare-examine-analyze-accounting-records": [
    "assets",
    "equity",
    "liabs"
  ],
  "onet-21515-prepare-adjusting-journal-entries": [
    "months",
    "prepaid",
    "used_mo"
  ],
  "onet-21516-review-accounts-discrepancies-reconcile-differenc": [
    "gl_cents",
    "sub_cents",
    "tol_cents"
  ],
  "onet-21517-establish-tables-accounts-assign-entries": [
    "acct_num",
    "amt_cents"
  ],
  "onet-21518-examine-inventory-verify-journal-ledger": [
    "book_qty",
    "cnt_qty",
    "unit_cents"
  ],
  "onet-21519-analyze-business-operations-trends-costs": [
    "cogs_cents",
    "opex_cents",
    "rev_cents"
  ],
  "onet-21520-report-management-regarding-finances-establishmen": [
    "cur_ast",
    "cur_lia",
    "min_x100"
  ],
  "onet-21521-develop-implement-modify-document-recordkeeping": [
    "docs",
    "dup_cnt",
    "indexed"
  ],
  "onet-21522-evaluate-taxpayer-finances-tax-liability": [
    "credits",
    "deduct",
    "income",
    "rate_bps"
  ],
  "onet-21524-audit-payroll-personnel-records-unemployment": [
    "cap_wage",
    "ui_bps",
    "wages"
  ],
  "onet-21525-review-taxpayer-accounts-conduct-audits": [
    "pen_bps",
    "reported",
    "verified"
  ],
  "onet-21526-compute-taxes-owed-prepare-tax": [
    "est_paid",
    "tax_due",
    "withheld"
  ],
  "onet-21530-conduct-pre-implementation-audits-programs": [
    "blockers",
    "cases",
    "passed"
  ],
  "onet-21531-develop-maintain-analyze-budgets-preparing": [
    "actual",
    "budget",
    "warn_bps"
  ],
  "onet-21532-prepare-analyze-verify-annual-reports": [
    "beg_eq",
    "dividends",
    "end_eq",
    "net_inc"
  ],
  "onet-21533-process-invoices-payment": [
    "inv_cents",
    "po_cents",
    "rcvd_cents",
    "tol_cents"
  ],
  "onet-21534-review-data-about-material-assets": [
    "assets",
    "liabs",
    "shares"
  ],
  "onet-21549-compute-final-estimation-property-values": [
    "age_yrs",
    "land_cents",
    "life_yrs",
    "repl_cents"
  ],
  "onet-21575-calculate-tax-bills-properties-multiplying": [
    "assessed",
    "homestead",
    "mill_x10"
  ],
  "onet-21578-taxability-properties-methods-field-inspection": [
    "exempt_sqft",
    "tax_cents",
    "total_sqft"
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

    def fn_check_arec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ast = u.int_in(d["assets"], 0, 10**13)
        lia = u.int_in(d["liabs"], 0, 10**13)
        eq = u.int_in(d["equity"], -10**13, 10**13)
        if any(v is None for v in (ast, lia, eq)):
            return u.inv(tid, "bad_input")
        rhs = lia + eq
        gap = ast - rhs
        return {
            "task_id": tid,
            "status": "valid",
            "rhs_total": rhs,
            "imbalance": gap,
            "balanced": gap == 0,
        }

    def fn_check_aje(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        tot = u.int_in(d["prepaid"], 1, 10**11)
        term = u.int_in(d["months"], 1, 120)
        elap = u.int_in(d["used_mo"], 0, 120)
        if any(x is None for x in (tot, term, elap)) or elap > term:
            return u.inv(tid, "bad_input")
        rec = rhe(tot * elap, term)
        return {
            "task_id": tid,
            "status": "valid",
            "expense": rec,
            "remaining": tot - rec,
            "fully_used": elap == term,
        }

    def fn_check_rdif(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gl_cents"], -10**12, 10**12)
        s = u.int_in(d["sub_cents"], -10**12, 10**12)
        t = u.int_in(d["tol_cents"], 0, 10**9)
        if any(v is None for v in (g, s, t)):
            return u.inv(tid, "bad_input")
        delta = g - s
        mag = -delta if delta < 0 else delta
        return {
            "task_id": tid,
            "status": "valid",
            "variance": delta,
            "abs_var": mag,
            "within_tol": mag <= t,
        }

    def fn_check_cmap(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        code = u.int_in(d["acct_num"], 1000, 5999)
        val = u.int_in(d["amt_cents"], 1, 10**11)
        if code is None or val is None:
            return u.inv(tid, "bad_input")
        if code < 2000:
            bucket, side = "asset", "debit"
        elif code < 3000:
            bucket, side = "liability", "credit"
        elif code < 4000:
            bucket, side = "equity", "credit"
        elif code < 5000:
            bucket, side = "revenue", "credit"
        else:
            bucket, side = "expense", "debit"
        return {
            "task_id": tid,
            "status": "valid",
            "acct_class": bucket,
            "normal_side": side,
            "amt_cents": val,
        }

    def fn_check_iled(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["book_qty"], 0, 10**7)
        c = u.int_in(d["cnt_qty"], 0, 10**7)
        p = u.int_in(d["unit_cents"], 1, 10**7)
        if any(v is None for v in (b, c, p)):
            return u.inv(tid, "bad_input")
        diff = c - b
        val = c * p - b * p
        return {
            "task_id": tid,
            "status": "valid",
            "qty_diff": diff,
            "adj_cents": val,
            "shrinkage": c < b,
        }

    CHECK_FNS = {
        "onet-21514-prepare-examine-analyze-accounting-records": fn_check_arec,
        "onet-21515-prepare-adjusting-journal-entries": fn_check_aje,
        "onet-21516-review-accounts-discrepancies-reconcile-differenc": fn_check_rdif,
        "onet-21517-establish-tables-accounts-assign-entries": fn_check_cmap,
        "onet-21518-examine-inventory-verify-journal-ledger": fn_check_iled,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_otrd(tid, d, u):
        def rhe(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rev_cents"], 1, 10**12)
        c = u.int_in(d["cogs_cents"], 0, 10**12)
        o = u.int_in(d["opex_cents"], 0, 10**12)
        if any(x is None for x in (r, c, o)):
            return u.inv(tid, "bad_input")
        g = r - c
        op = r - c - o
        return {
            "task_id": tid,
            "status": "valid",
            "gross_profit": g,
            "ebit": op,
            "gm_bps": rhe(g * 10000, r),
            "om_bps": rhe(op * 10000, r),
        }

    def fn_check_frpt(tid, d, u):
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
        a = u.int_in(d["cur_ast"], 0, 10**12)
        l = u.int_in(d["cur_lia"], 1, 10**12)
        m = u.int_in(d["min_x100"], 1, 10000)
        if any(v is None for v in (a, l, m)):
            return u.inv(tid, "bad_input")
        cr = he(a * 100, l)
        return {
            "task_id": tid,
            "status": "valid",
            "work_cap": a - l,
            "ratio_x100": cr,
            "liquid": cr >= m,
        }

    def fn_check_rsys(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["docs"], 1, 10**7)
        i = u.int_in(d["indexed"], 0, 10**7)
        du = u.int_in(d["dup_cnt"], 0, 10**7)
        if any(x is None for x in (n, i, du)) or i > n or du > n:
            return u.inv(tid, "bad_input")
        bps = rhe(i * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "unindexed": n - i,
            "unique_docs": n - du,
            "cov_bps": bps,
            "ready": bps >= 9800 and du == 0,
        }

    def fn_check_tevl(tid, d, u):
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
        y = u.int_in(d["income"], 0, 10**12)
        dd = u.int_in(d["deduct"], 0, 10**12)
        rt = u.int_in(d["rate_bps"], 0, 6000)
        c = u.int_in(d["credits"], 0, 10**12)
        if any(v is None for v in (y, dd, rt, c)):
            return u.inv(tid, "bad_input")
        base = y - dd if y > dd else 0
        gross = he(base * rt, 10000)
        net = gross - c if gross > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "taxable": base,
            "raw_tax": gross,
            "tax_owed": net,
        }

    def fn_check_uiau(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        seq = d["wages"]
        cap = u.int_in(d["cap_wage"], 1, 10**10)
        rate = u.int_in(d["ui_bps"], 0, 2000)
        if cap is None or rate is None or type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        capped = []
        for item in seq:
            v = u.int_in(item, 0, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            capped.append(cap if v > cap else v)
        tw = sum(capped)
        due = rhe(tw * rate, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "emp_cnt": len(capped),
            "taxable_wages": tw,
            "ui_premium": due,
        }

    CHECK_FNS = {
        "onet-21519-analyze-business-operations-trends-costs": fn_check_otrd,
        "onet-21520-report-management-regarding-finances-establishmen": fn_check_frpt,
        "onet-21521-develop-implement-modify-document-recordkeeping": fn_check_rsys,
        "onet-21522-evaluate-taxpayer-finances-tax-liability": fn_check_tevl,
        "onet-21524-audit-payroll-personnel-records-unemployment": fn_check_uiau,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_tpa(tid, d, u):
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
        r = u.int_in(d["reported"], 0, 10**12)
        v = u.int_in(d["verified"], 0, 10**12)
        p = u.int_in(d["pen_bps"], 0, 5000)
        if any(x is None for x in (r, v, p)):
            return u.inv(tid, "bad_input")
        short = v - r if v > r else 0
        fine = rhe(short * p, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "under_amt": short,
            "penalty": fine,
            "total_adj": short + fine,
        }

    def fn_check_tret(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        due = u.int_in(d["tax_due"], 0, 10**12)
        w = u.int_in(d["withheld"], 0, 10**12)
        e = u.int_in(d["est_paid"], 0, 10**12)
        if any(v is None for v in (due, w, e)):
            return u.inv(tid, "bad_input")
        remitted = w + e
        net = due - remitted
        return {
            "task_id": tid,
            "status": "valid",
            "total_paid": remitted,
            "balance": net,
            "is_refund": remitted > due,
        }

    def fn_check_pimp(tid, d, u):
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
        n = u.int_in(d["cases"], 1, 100000)
        ok = u.int_in(d["passed"], 0, 100000)
        blk = u.int_in(d["blockers"], 0, 100000)
        if any(x is None for x in (n, ok, blk)) or ok > n or blk > n - ok:
            return u.inv(tid, "bad_input")
        rate = he(ok * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": n - ok,
            "pass_bps": rate,
            "go_live": (blk == 0) and (rate >= 9500),
        }

    def fn_check_bvar(tid, d, u):
        def rhe(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["budget"], 1, 10**12)
        a = u.int_in(d["actual"], 0, 10**12)
        w = u.int_in(d["warn_bps"], 0, 10000)
        if any(v is None for v in (b, a, w)):
            return u.inv(tid, "bad_input")
        diff = a - b
        pct = rhe(diff * 10000, b)
        return {
            "task_id": tid,
            "status": "valid",
            "variance": diff,
            "var_bps": pct,
            "over_warn": pct > w,
        }

    def fn_check_arpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["beg_eq"], -10**13, 10**13)
        n = u.int_in(d["net_inc"], -10**13, 10**13)
        dv = u.int_in(d["dividends"], 0, 10**13)
        e = u.int_in(d["end_eq"], -10**13, 10**13)
        if any(x is None for x in (b, n, dv, e)):
            return u.inv(tid, "bad_input")
        roll = b + n - dv
        delta = e - roll
        return {
            "task_id": tid,
            "status": "valid",
            "calc_end_eq": roll,
            "tie_diff": delta,
            "tied_out": roll == e,
        }

    CHECK_FNS = {
        "onet-21525-review-taxpayer-accounts-conduct-audits": fn_check_tpa,
        "onet-21526-compute-taxes-owed-prepare-tax": fn_check_tret,
        "onet-21530-conduct-pre-implementation-audits-programs": fn_check_pimp,
        "onet-21531-develop-maintain-analyze-budgets-preparing": fn_check_bvar,
        "onet-21532-prepare-analyze-verify-annual-reports": fn_check_arpt,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_ipay(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["po_cents"], 0, 10**11)
        b = u.int_in(d["inv_cents"], 0, 10**11)
        c = u.int_in(d["rcvd_cents"], 0, 10**11)
        t = u.int_in(d["tol_cents"], 0, 10**9)
        if any(v is None for v in (a, b, c, t)):
            return u.inv(tid, "bad_input")
        hi = a if a >= b and a >= c else (b if b >= c else c)
        lo = a if a <= b and a <= c else (b if b <= c else c)
        sp = hi - lo
        ok = sp <= t
        return {
            "task_id": tid,
            "status": "valid",
            "spread": sp,
            "matched": ok,
            "pay_cents": b if ok else 0,
        }

    def fn_check_mast(tid, d, u):
        def rhe(n, q):
            if n >= 0:
                a, b = divmod(n, q)
                return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            a, b = divmod(-n, q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return -r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ast = u.int_in(d["assets"], 0, 10**13)
        lia = u.int_in(d["liabs"], 0, 10**13)
        cnt = u.int_in(d["shares"], 1, 10**9)
        if any(x is None for x in (ast, lia, cnt)):
            return u.inv(tid, "bad_input")
        eq = ast - lia
        return {
            "task_id": tid,
            "status": "valid",
            "net_worth": eq,
            "bv_per_sh": rhe(eq, cnt),
            "solvent": ast >= lia,
        }

    def fn_check_pval(tid, d, u):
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
        r = u.int_in(d["repl_cents"], 0, 10**12)
        a = u.int_in(d["age_yrs"], 0, 200)
        l = u.int_in(d["life_yrs"], 1, 200)
        ld = u.int_in(d["land_cents"], 0, 10**12)
        if any(v is None for v in (r, a, l, ld)):
            return u.inv(tid, "bad_input")
        yr = l if a > l else a
        dep = he(r * yr, l)
        imp = r - dep
        return {
            "task_id": tid,
            "status": "valid",
            "depr_cents": dep,
            "bldg_val": imp,
            "total_val": imp + ld,
        }

    def fn_check_ptax(tid, d, u):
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
        v = u.int_in(d["assessed"], 0, 10**12)
        m = u.int_in(d["mill_x10"], 0, 2000)
        h = u.int_in(d["homestead"], 0, 10**12)
        if any(x is None for x in (v, m, h)):
            return u.inv(tid, "bad_input")
        net_v = v - h if v > h else 0
        due = rhe(net_v * m, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_val": net_v,
            "tax_bill": due,
        }

    def fn_check_pex(tid, d, u):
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
        tot = u.int_in(d["total_sqft"], 1, 10**8)
        ex = u.int_in(d["exempt_sqft"], 0, 10**8)
        tx = u.int_in(d["tax_cents"], 0, 10**12)
        if any(v is None for v in (tot, ex, tx)) or ex > tot:
            return u.inv(tid, "bad_input")
        rem = tot - ex
        bps = he(ex * 10000, tot)
        owed = he(tx * rem, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_sqft": rem,
            "exempt_bps": bps,
            "net_tax": owed,
        }

    CHECK_FNS = {
        "onet-21533-process-invoices-payment": fn_check_ipay,
        "onet-21534-review-data-about-material-assets": fn_check_mast,
        "onet-21549-compute-final-estimation-property-values": fn_check_pval,
        "onet-21575-calculate-tax-bills-properties-multiplying": fn_check_ptax,
        "onet-21578-taxability-properties-methods-field-inspection": fn_check_pex,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare, examine, or analyze accounting records, financial statements": "onet-21514-prepare-examine-analyze-accounting-records",
  "Prepare adjusting journal entries": "onet-21515-prepare-adjusting-journal-entries",
  "Review accounts for discrepancies and reconcile differences": "onet-21516-review-accounts-discrepancies-reconcile-differenc",
  "Establish tables of accounts and assign entries to proper accounts": "onet-21517-establish-tables-accounts-assign-entries",
  "Examine inventory to verify journal and ledger entries": "onet-21518-examine-inventory-verify-journal-ledger",
  "Analyze business operations, trends, costs, revenues, financial commitments": "onet-21519-analyze-business-operations-trends-costs",
  "Report to management regarding the finances of establishment": "onet-21520-report-management-regarding-finances-establishmen",
  "Develop, implement, modify, and document recordkeeping and accounting systems": "onet-21521-develop-implement-modify-document-recordkeeping",
  "Evaluate taxpayer finances to determine tax liability": "onet-21522-evaluate-taxpayer-finances-tax-liability",
  "Audit payroll and personnel records to determine unemployment insurance premiums, workers' compensation coverage": "onet-21524-audit-payroll-personnel-records-unemployment",
  "Review taxpayer accounts, and conduct audits on-site, by correspondence, or by summoning taxpayer to office": "onet-21525-review-taxpayer-accounts-conduct-audits",
  "Compute taxes owed and prepare tax returns, ensuring compliance with payment, reporting, or other tax requirements": "onet-21526-compute-taxes-owed-prepare-tax",
  "Conduct pre-implementation audits to determine if systems and programs under development will work as planned": "onet-21530-conduct-pre-implementation-audits-programs",
  "Develop, maintain, or analyze budgets, preparing periodic reports that compare budgeted costs to actual costs": "onet-21531-develop-maintain-analyze-budgets-preparing",
  "Prepare, analyze, or verify annual reports, financial statements, and other records": "onet-21532-prepare-analyze-verify-annual-reports",
  "Process invoices for payment": "onet-21533-process-invoices-payment",
  "Review data about material assets, net worth, liabilities, capital stock, surplus, income, or expenditures": "onet-21534-review-data-about-material-assets",
  "Compute final estimation of property values, taking into account such factors as depreciation, replacement costs": "onet-21549-compute-final-estimation-property-values",
  "Calculate tax bills for properties by multiplying assessed values by jurisdiction tax rates": "onet-21575-calculate-tax-bills-properties-multiplying",
  "Determine taxability of properties": "onet-21578-taxability-properties-methods-field-inspection"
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
