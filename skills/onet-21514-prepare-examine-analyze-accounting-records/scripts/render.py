#!/usr/bin/env python3
"""Deterministic renderer for onet-21514-prepare-examine-analyze-accounting-records."""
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

    def fn_render_arec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["assets"], 0, 10**13)
        l = u.int_in(d["liabs"], 0, 10**13)
        e = u.int_in(d["equity"], -10**13, 10**13)
        if None in (a, l, e):
            return u.inv(tid, "bad_input")
        diff = a - (l + e)
        return {
            "task_id": tid,
            "status": "valid",
            "rhs_total": l + e,
            "imbalance": diff,
            "balanced": diff == 0,
        }

    def fn_render_aje(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prepaid"], 1, 10**11)
        mo = u.int_in(d["months"], 1, 120)
        um = u.int_in(d["used_mo"], 0, 120)
        if None in (pr, mo, um) or um > mo:
            return u.inv(tid, "bad_input")
        exp = u.div_he(pr * um, mo)
        return {
            "task_id": tid,
            "status": "valid",
            "expense": exp,
            "remaining": pr - exp,
            "fully_used": um == mo,
        }

    def fn_render_rdif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gl = u.int_in(d["gl_cents"], -10**12, 10**12)
        sb = u.int_in(d["sub_cents"], -10**12, 10**12)
        tl = u.int_in(d["tol_cents"], 0, 10**9)
        if None in (gl, sb, tl):
            return u.inv(tid, "bad_input")
        var = gl - sb
        return {
            "task_id": tid,
            "status": "valid",
            "variance": var,
            "abs_var": abs(var),
            "within_tol": abs(var) <= tl,
        }

    def fn_render_cmap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        num = u.int_in(d["acct_num"], 1000, 5999)
        amt = u.int_in(d["amt_cents"], 1, 10**11)
        if None in (num, amt):
            return u.inv(tid, "bad_input")
        cls_map = {1: "asset", 2: "liability", 3: "equity", 4: "revenue", 5: "expense"}
        cls = cls_map[num // 1000]
        norm_dr = cls in ("asset", "expense")
        return {
            "task_id": tid,
            "status": "valid",
            "acct_class": cls,
            "normal_side": "debit" if norm_dr else "credit",
            "amt_cents": amt,
        }

    def fn_render_iled(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bq = u.int_in(d["book_qty"], 0, 10**7)
        cq = u.int_in(d["cnt_qty"], 0, 10**7)
        uc = u.int_in(d["unit_cents"], 1, 10**7)
        if None in (bq, cq, uc):
            return u.inv(tid, "bad_input")
        dq = cq - bq
        return {
            "task_id": tid,
            "status": "valid",
            "qty_diff": dq,
            "adj_cents": dq * uc,
            "shrinkage": dq < 0,
        }

    RENDER_FNS = {
        "onet-21514-prepare-examine-analyze-accounting-records": fn_render_arec,
        "onet-21515-prepare-adjusting-journal-entries": fn_render_aje,
        "onet-21516-review-accounts-discrepancies-reconcile-differenc": fn_render_rdif,
        "onet-21517-establish-tables-accounts-assign-entries": fn_render_cmap,
        "onet-21518-examine-inventory-verify-journal-ledger": fn_render_iled,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_otrd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rv = u.int_in(d["rev_cents"], 1, 10**12)
        cg = u.int_in(d["cogs_cents"], 0, 10**12)
        ox = u.int_in(d["opex_cents"], 0, 10**12)
        if None in (rv, cg, ox):
            return u.inv(tid, "bad_input")
        gp = rv - cg
        ebit = gp - ox
        return {
            "task_id": tid,
            "status": "valid",
            "gross_profit": gp,
            "ebit": ebit,
            "gm_bps": u.div_he(gp * 10000, rv),
            "om_bps": u.div_he(ebit * 10000, rv),
        }

    def fn_render_frpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ca = u.int_in(d["cur_ast"], 0, 10**12)
        cl = u.int_in(d["cur_lia"], 1, 10**12)
        mx = u.int_in(d["min_x100"], 1, 10000)
        if None in (ca, cl, mx):
            return u.inv(tid, "bad_input")
        ratio = u.div_he(ca * 100, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "work_cap": ca - cl,
            "ratio_x100": ratio,
            "liquid": ratio >= mx,
        }

    def fn_render_rsys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs"], 1, 10**7)
        ix = u.int_in(d["indexed"], 0, 10**7)
        dp = u.int_in(d["dup_cnt"], 0, 10**7)
        if None in (dc, ix, dp) or ix > dc or dp > dc:
            return u.inv(tid, "bad_input")
        cov = u.div_he(ix * 10000, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "unindexed": dc - ix,
            "unique_docs": dc - dp,
            "cov_bps": cov,
            "ready": cov >= 9800 and dp == 0,
        }

    def fn_render_tevl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        inc = u.int_in(d["income"], 0, 10**12)
        ded = u.int_in(d["deduct"], 0, 10**12)
        rb = u.int_in(d["rate_bps"], 0, 6000)
        cr = u.int_in(d["credits"], 0, 10**12)
        if None in (inc, ded, rb, cr):
            return u.inv(tid, "bad_input")
        taxable = max(0, inc - ded)
        raw_tax = u.div_he(taxable * rb, 10000)
        owed = max(0, raw_tax - cr)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable": taxable,
            "raw_tax": raw_tax,
            "tax_owed": owed,
        }

    def fn_render_uiau(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ws = d["wages"]
        cw = u.int_in(d["cap_wage"], 1, 10**10)
        ub = u.int_in(d["ui_bps"], 0, 2000)
        if cw is None or ub is None or not isinstance(ws, list) or not (1 <= len(ws) <= 200):
            return u.inv(tid, "bad_input")
        tax_w = 0
        for x in ws:
            xi = u.int_in(x, 0, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            tax_w += min(xi, cw)
        prem = u.div_he(tax_w * ub, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "emp_cnt": len(ws),
            "taxable_wages": tax_w,
            "ui_premium": prem,
        }

    RENDER_FNS = {
        "onet-21519-analyze-business-operations-trends-costs": fn_render_otrd,
        "onet-21520-report-management-regarding-finances-establishmen": fn_render_frpt,
        "onet-21521-develop-implement-modify-document-recordkeeping": fn_render_rsys,
        "onet-21522-evaluate-taxpayer-finances-tax-liability": fn_render_tevl,
        "onet-21524-audit-payroll-personnel-records-unemployment": fn_render_uiau,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_tpa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rp = u.int_in(d["reported"], 0, 10**12)
        vr = u.int_in(d["verified"], 0, 10**12)
        pb = u.int_in(d["pen_bps"], 0, 5000)
        if None in (rp, vr, pb):
            return u.inv(tid, "bad_input")
        under = max(0, vr - rp)
        pen = u.div_he(under * pb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "under_amt": under,
            "penalty": pen,
            "total_adj": under + pen,
        }

    def fn_render_tret(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        td = u.int_in(d["tax_due"], 0, 10**12)
        wh = u.int_in(d["withheld"], 0, 10**12)
        ep = u.int_in(d["est_paid"], 0, 10**12)
        if None in (td, wh, ep):
            return u.inv(tid, "bad_input")
        paid = wh + ep
        bal = td - paid
        return {
            "task_id": tid,
            "status": "valid",
            "total_paid": paid,
            "balance": bal,
            "is_refund": bal < 0,
        }

    def fn_render_pimp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cases"], 1, 100000)
        ps = u.int_in(d["passed"], 0, 100000)
        bl = u.int_in(d["blockers"], 0, 100000)
        if None in (cs, ps, bl) or ps > cs or bl > (cs - ps):
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ps * 10000, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": cs - ps,
            "pass_bps": pbps,
            "go_live": bl == 0 and pbps >= 9500,
        }

    def fn_render_bvar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["budget"], 1, 10**12)
        ac = u.int_in(d["actual"], 0, 10**12)
        wb = u.int_in(d["warn_bps"], 0, 10000)
        if None in (bg, ac, wb):
            return u.inv(tid, "bad_input")
        over = ac - bg
        vbps = u.div_he(over * 10000, bg)
        return {
            "task_id": tid,
            "status": "valid",
            "variance": over,
            "var_bps": vbps,
            "over_warn": vbps > wb,
        }

    def fn_render_arpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        be = u.int_in(d["beg_eq"], -10**13, 10**13)
        ni = u.int_in(d["net_inc"], -10**13, 10**13)
        dv = u.int_in(d["dividends"], 0, 10**13)
        ee = u.int_in(d["end_eq"], -10**13, 10**13)
        if None in (be, ni, dv, ee):
            return u.inv(tid, "bad_input")
        calc = be + ni - dv
        gap = ee - calc
        return {
            "task_id": tid,
            "status": "valid",
            "calc_end_eq": calc,
            "tie_diff": gap,
            "tied_out": gap == 0,
        }

    RENDER_FNS = {
        "onet-21525-review-taxpayer-accounts-conduct-audits": fn_render_tpa,
        "onet-21526-compute-taxes-owed-prepare-tax": fn_render_tret,
        "onet-21530-conduct-pre-implementation-audits-programs": fn_render_pimp,
        "onet-21531-develop-maintain-analyze-budgets-preparing": fn_render_bvar,
        "onet-21532-prepare-analyze-verify-annual-reports": fn_render_arpt,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_ipay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        po = u.int_in(d["po_cents"], 0, 10**11)
        iv = u.int_in(d["inv_cents"], 0, 10**11)
        rc = u.int_in(d["rcvd_cents"], 0, 10**11)
        tl = u.int_in(d["tol_cents"], 0, 10**9)
        if None in (po, iv, rc, tl):
            return u.inv(tid, "bad_input")
        spread = max(po, iv, rc) - min(po, iv, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "spread": spread,
            "matched": spread <= tl,
            "pay_cents": iv if spread <= tl else 0,
        }

    def fn_render_mast(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["assets"], 0, 10**13)
        l = u.int_in(d["liabs"], 0, 10**13)
        sh = u.int_in(d["shares"], 1, 10**9)
        if None in (a, l, sh):
            return u.inv(tid, "bad_input")
        nw = a - l
        return {
            "task_id": tid,
            "status": "valid",
            "net_worth": nw,
            "bv_per_sh": u.div_he(nw, sh),
            "solvent": nw >= 0,
        }

    def fn_render_pval(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["repl_cents"], 0, 10**12)
        ag = u.int_in(d["age_yrs"], 0, 200)
        lf = u.int_in(d["life_yrs"], 1, 200)
        lc = u.int_in(d["land_cents"], 0, 10**12)
        if None in (rc, ag, lf, lc):
            return u.inv(tid, "bad_input")
        eff_age = min(ag, lf)
        depr = u.div_he(rc * eff_age, lf)
        bldg = rc - depr
        return {
            "task_id": tid,
            "status": "valid",
            "depr_cents": depr,
            "bldg_val": bldg,
            "total_val": bldg + lc,
        }

    def fn_render_ptax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        av = u.int_in(d["assessed"], 0, 10**12)
        mx = u.int_in(d["mill_x10"], 0, 2000)
        hs = u.int_in(d["homestead"], 0, 10**12)
        if None in (av, mx, hs):
            return u.inv(tid, "bad_input")
        taxable = max(0, av - hs)
        bill = u.div_he(taxable * mx, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_val": taxable,
            "tax_bill": bill,
        }

    def fn_render_pex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["total_sqft"], 1, 10**8)
        es = u.int_in(d["exempt_sqft"], 0, 10**8)
        tc = u.int_in(d["tax_cents"], 0, 10**12)
        if None in (ts, es, tc) or es > ts:
            return u.inv(tid, "bad_input")
        tax_sq = ts - es
        ex_bps = u.div_he(es * 10000, ts)
        net_tax = u.div_he(tc * tax_sq, ts)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_sqft": tax_sq,
            "exempt_bps": ex_bps,
            "net_tax": net_tax,
        }

    RENDER_FNS = {
        "onet-21533-process-invoices-payment": fn_render_ipay,
        "onet-21534-review-data-about-material-assets": fn_render_mast,
        "onet-21549-compute-final-estimation-property-values": fn_render_pval,
        "onet-21575-calculate-tax-bills-properties-multiplying": fn_render_ptax,
        "onet-21578-taxability-properties-methods-field-inspection": fn_render_pex,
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
