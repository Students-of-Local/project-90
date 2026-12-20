#!/usr/bin/env python3
"""Clean-room independent verifier for onet-5303-examine-analyze-tax-assets-liabilities."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "mfg-wool-clip-micron-clean-yield": "mfg-wool-clip-micron-clean-yield",
  "mfg-wps-rei-phi-harvest-gate": "mfg-wps-rei-phi-harvest-gate",
  "onet-14851-write-reports-findings-recommendations-advise": "onet-14851-write-reports-findings-recommendations-advise",
  "onet-5303-examine-analyze-tax-assets-liabilities": "onet-5303-examine-analyze-tax-assets-liabilities",
  "onet-5305-methods-debt-settlement-offers-compromise": "onet-5305-methods-debt-settlement-offers-compromise",
  "onet-5307-prepare-briefs-assist-searching-seizing": "onet-5307-prepare-briefs-assist-searching-seizing",
  "onet-7320-review-balance-sheets-operating-income": "onet-7320-review-balance-sheets-operating-income",
  "onet-7321-review-audit-reports-internal-external": "onet-7321-review-audit-reports-internal-external",
  "onet-7358-compute-taxes-owed-overpaid-adding": "onet-7358-compute-taxes-owed-overpaid-adding",
  "onet-7359-prepare-assist-preparing-simple-complex": "onet-7359-prepare-assist-preparing-simple-complex",
  "onet-7362-review-financial-records-income-statements": "onet-7362-review-financial-records-income-statements",
  "onet-7365-calculate-form-preparation-fees-according": "onet-7365-calculate-form-preparation-fees-according",
  "onet-7366-check-data-input-verify-totals": "onet-7366-check-data-input-verify-totals",
  "onet-746-perform-administrative-support-tasks-proofreading": "onet-746-perform-administrative-support-tasks-proofreading",
  "onet-787-perform-bookkeeping-duties-credits-collections": "onet-787-perform-bookkeeping-duties-credits-collections",
  "onet-829-complete-mail-bills-contracts-policies": "onet-829-complete-mail-bills-contracts-policies",
  "onet-9710-review-records-reports-pertaining-production": "onet-9710-review-records-reports-pertaining-production",
  "onet-9751-prepare-customer-invoices-accept-payment": "onet-9751-prepare-customer-invoices-accept-payment",
  "onet-9792-check-source-data-verify-completeness": "onet-9792-check-source-data-verify-completeness",
  "onet-9799-check-survey-responses-errors-use": "onet-9799-check-survey-responses-errors-use"
}
REQ_FIELDS = {
  "mfg-wool-clip-micron-clean-yield": [
    "greasy_kg",
    "yield_bps",
    "micron_x10",
    "clean_c"
  ],
  "mfg-wps-rei-phi-harvest-gate": [
    "elapsed_h",
    "rei_h",
    "phi_h"
  ],
  "onet-14851-write-reports-findings-recommendations-advise": [
    "plots",
    "sampled",
    "defic"
  ],
  "onet-5303-examine-analyze-tax-assets-liabilities": [
    "assets_usd",
    "liab_usd",
    "tax_due"
  ],
  "onet-5305-methods-debt-settlement-offers-compromise": [
    "debt_usd",
    "rcp_usd",
    "offer_usd"
  ],
  "onet-5307-prepare-briefs-assist-searching-seizing": [
    "exhibits",
    "tagged",
    "sealed"
  ],
  "onet-7320-review-balance-sheets-operating-income": [
    "rev_usd",
    "opex_usd",
    "assets_usd",
    "liab_usd"
  ],
  "onet-7321-review-audit-reports-internal-external": [
    "controls",
    "tested",
    "defects"
  ],
  "onet-7358-compute-taxes-owed-overpaid-adding": [
    "tax_liab",
    "withheld",
    "est_paid",
    "credits"
  ],
  "onet-7359-prepare-assist-preparing-simple-complex": [
    "gross_usd",
    "std_ded",
    "item_ded"
  ],
  "onet-7362-review-financial-records-income-statements": [
    "w2_cnt",
    "k1_cnt",
    "sched_c",
    "docs_ok"
  ],
  "onet-7365-calculate-form-preparation-fees-according": [
    "base_usd",
    "forms_n",
    "per_form",
    "prep_mins"
  ],
  "onet-7366-check-data-input-verify-totals": [
    "sub_a",
    "sub_b",
    "sub_c",
    "reported"
  ],
  "onet-746-perform-administrative-support-tasks-proofreading": [
    "pages",
    "typos",
    "fixed"
  ],
  "onet-787-perform-bookkeeping-duties-credits-collections": [
    "ar_cents",
    "coll_cents",
    "cred_cents"
  ],
  "onet-829-complete-mail-bills-contracts-policies": [
    "packets",
    "mailed",
    "post_cents"
  ],
  "onet-9710-review-records-reports-pertaining-production": [
    "batches",
    "verified",
    "mismatches"
  ],
  "onet-9751-prepare-customer-invoices-accept-payment": [
    "qty",
    "unit_c",
    "tax_bps",
    "paid_c"
  ],
  "onet-9792-check-source-data-verify-completeness": [
    "records",
    "complete",
    "bad_fmt"
  ],
  "onet-9799-check-survey-responses-errors-use": [
    "responses",
    "outliers",
    "skips"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-wool-clip-micron-clean-yield": [
    "clean_c",
    "greasy_kg",
    "micron_x10",
    "yield_bps"
  ],
  "mfg-wps-rei-phi-harvest-gate": [
    "elapsed_h",
    "phi_h",
    "rei_h"
  ],
  "onet-14851-write-reports-findings-recommendations-advise": [
    "defic",
    "plots",
    "sampled"
  ],
  "onet-5303-examine-analyze-tax-assets-liabilities": [
    "assets_usd",
    "liab_usd",
    "tax_due"
  ],
  "onet-5305-methods-debt-settlement-offers-compromise": [
    "debt_usd",
    "offer_usd",
    "rcp_usd"
  ],
  "onet-5307-prepare-briefs-assist-searching-seizing": [
    "exhibits",
    "sealed",
    "tagged"
  ],
  "onet-7320-review-balance-sheets-operating-income": [
    "assets_usd",
    "liab_usd",
    "opex_usd",
    "rev_usd"
  ],
  "onet-7321-review-audit-reports-internal-external": [
    "controls",
    "defects",
    "tested"
  ],
  "onet-7358-compute-taxes-owed-overpaid-adding": [
    "credits",
    "est_paid",
    "tax_liab",
    "withheld"
  ],
  "onet-7359-prepare-assist-preparing-simple-complex": [
    "gross_usd",
    "item_ded",
    "std_ded"
  ],
  "onet-7362-review-financial-records-income-statements": [
    "docs_ok",
    "k1_cnt",
    "sched_c",
    "w2_cnt"
  ],
  "onet-7365-calculate-form-preparation-fees-according": [
    "base_usd",
    "forms_n",
    "per_form",
    "prep_mins"
  ],
  "onet-7366-check-data-input-verify-totals": [
    "reported",
    "sub_a",
    "sub_b",
    "sub_c"
  ],
  "onet-746-perform-administrative-support-tasks-proofreading": [
    "fixed",
    "pages",
    "typos"
  ],
  "onet-787-perform-bookkeeping-duties-credits-collections": [
    "ar_cents",
    "coll_cents",
    "cred_cents"
  ],
  "onet-829-complete-mail-bills-contracts-policies": [
    "mailed",
    "packets",
    "post_cents"
  ],
  "onet-9710-review-records-reports-pertaining-production": [
    "batches",
    "mismatches",
    "verified"
  ],
  "onet-9751-prepare-customer-invoices-accept-payment": [
    "paid_c",
    "qty",
    "tax_bps",
    "unit_c"
  ],
  "onet-9792-check-source-data-verify-completeness": [
    "bad_fmt",
    "complete",
    "records"
  ],
  "onet-9799-check-survey-responses-errors-use": [
    "outliers",
    "responses",
    "skips"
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

    def fn_check_tax_equity(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ast_u = u.int_in(d["assets_usd"], 0, 100000000)
        lib_u = u.int_in(d["liab_usd"], 0, 100000000)
        due_u = u.int_in(d["tax_due"], 1, 100000000)
        if any(v is None for v in (ast_u, lib_u, due_u)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        eq = ast_u - lib_u
        pos = eq if eq > 0 else 0
        cbps = rhe(pos * 10000, due_u)
        ok_p = eq >= due_u
        return {
            "task_id": tid,
            "status": "valid",
            "net_equity_usd": eq,
            "tax_cov_bps": cbps,
            "can_pay_full": ok_p,
        }

    def fn_check_oic_settle(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        owe_u = u.int_in(d["debt_usd"], 100, 100000000)
        rcp_u = u.int_in(d["rcp_usd"], 0, 100000000)
        off_u = u.int_in(d["offer_usd"], 0, 100000000)
        if any(v is None for v in (owe_u, rcp_u, off_u)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        cut = owe_u - off_u if owe_u > off_u else 0
        rbps = rhe(off_u * 10000, owe_u)
        ok_o = off_u >= rcp_u
        return {
            "task_id": tid,
            "status": "valid",
            "haircut_usd": cut,
            "recovery_bps": rbps,
            "offer_viable": ok_o,
        }

    def fn_check_seize_brief(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        exh_n = u.int_in(d["exhibits"], 1, 10000)
        tag_n = u.int_in(d["tagged"], 0, 10000)
        sea_n = u.int_in(d["sealed"], 0, 10000)
        if any(v is None for v in (exh_n, tag_n, sea_n)) or tag_n > exh_n or sea_n > exh_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        ut = exh_n - tag_n
        us = exh_n - sea_n
        lo = tag_n if tag_n <= sea_n else sea_n
        cbps = rhe(lo * 10000, exh_n)
        ready = (ut == 0) and (us == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "untagged": ut,
            "unsealed": us,
            "chain_bps": cbps,
            "court_ready": ready,
        }

    def fn_check_bal_income(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rev_u = u.int_in(d["rev_usd"], 1, 1000000000)
        exp_u = u.int_in(d["opex_usd"], 0, 1000000000)
        ast_u = u.int_in(d["assets_usd"], 1, 1000000000)
        lib_u = u.int_in(d["liab_usd"], 0, 1000000000)
        if any(v is None for v in (rev_u, exp_u, ast_u, lib_u)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        inc = rev_u - exp_u
        mbps = rhe(inc * 10000, rev_u)
        eq = ast_u - lib_u
        dbps = rhe(lib_u * 10000, ast_u)
        return {
            "task_id": tid,
            "status": "valid",
            "op_income_usd": inc,
            "op_margin_bps": mbps,
            "equity_usd": eq,
            "debt_asset_bps": dbps,
        }

    def fn_check_audit_scope(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ctl_n = u.int_in(d["controls"], 1, 10000)
        tst_n = u.int_in(d["tested"], 0, 10000)
        def_n = u.int_in(d["defects"], 0, 10000)
        if any(v is None for v in (ctl_n, tst_n, def_n)) or tst_n > ctl_n or def_n > tst_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        rem = ctl_n - tst_n
        sbps = rhe(tst_n * 10000, ctl_n)
        ok_c = tst_n - def_n
        ebps = rhe(ok_c * 10000, tst_n) if tst_n > 0 else 0
        adeq = (sbps >= 9000) and (def_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "untested": rem,
            "scope_bps": sbps,
            "effective_bps": ebps,
            "scope_adequate": adeq,
        }

    CHECK_FNS = {
        "onet-5303-examine-analyze-tax-assets-liabilities": fn_check_tax_equity,
        "onet-5305-methods-debt-settlement-offers-compromise": fn_check_oic_settle,
        "onet-5307-prepare-briefs-assist-searching-seizing": fn_check_seize_brief,
        "onet-7320-review-balance-sheets-operating-income": fn_check_bal_income,
        "onet-7321-review-audit-reports-internal-external": fn_check_audit_scope,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_tax_owed(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        lib_u = u.int_in(d["tax_liab"], 0, 100000000)
        wth_u = u.int_in(d["withheld"], 0, 100000000)
        est_u = u.int_in(d["est_paid"], 0, 100000000)
        crd_u = u.int_in(d["credits"], 0, 100000000)
        if any(v is None for v in (lib_u, wth_u, est_u, crd_u)):
            return u.inv(tid, "bad_input")
        paid = wth_u + est_u + crd_u
        diff = lib_u - paid
        due = diff if diff > 0 else 0
        ref = -diff if diff < 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "total_credits_usd": paid,
            "balance_due_usd": due,
            "refund_usd": ref,
            "overpaid": diff < 0,
        }

    def fn_check_tax_return(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        inc_u = u.int_in(d["gross_usd"], 1, 100000000)
        std_u = u.int_in(d["std_ded"], 0, 500000)
        itm_u = u.int_in(d["item_ded"], 0, 10000000)
        if any(v is None for v in (inc_u, std_u, itm_u)):
            return u.inv(tid, "bad_input")
        chosen = itm_u if itm_u > std_u else std_u
        ti = inc_u - chosen if inc_u > chosen else 0
        is_itm = itm_u > std_u
        return {
            "task_id": tid,
            "status": "valid",
            "deduction_usd": chosen,
            "taxable_usd": ti,
            "itemize": is_itm,
        }

    def fn_check_fin_forms(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        w2_n = u.int_in(d["w2_cnt"], 0, 50)
        k1_n = u.int_in(d["k1_cnt"], 0, 50)
        sc_n = u.int_in(d["sched_c"], 0, 20)
        ok_n = u.int_in(d["docs_ok"], 0, 120)
        if any(v is None for v in (w2_n, k1_n, sc_n, ok_n)) or (w2_n + k1_n + sc_n) < 1 or ok_n > (w2_n + k1_n + sc_n):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        tot = w2_n + k1_n + sc_n
        gap = tot - ok_n
        rbps = rhe(ok_n * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "forms_needed": tot,
            "missing_docs": gap,
            "ready_bps": rbps,
            "packet_ready": gap == 0,
        }

    def fn_check_prep_fee(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bas_u = u.int_in(d["base_usd"], 50, 5000)
        frm_n = u.int_in(d["forms_n"], 1, 50)
        f_u = u.int_in(d["per_form"], 10, 500)
        min_n = u.int_in(d["prep_mins"], 15, 1200)
        if any(v is None for v in (bas_u, frm_n, f_u, min_n)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        ff = frm_n * f_u
        tf = rhe(min_n * 120, 60)
        grand = bas_u + ff + tf
        return {
            "task_id": tid,
            "status": "valid",
            "form_fee_usd": ff,
            "time_fee_usd": tf,
            "total_fee_usd": grand,
        }

    def fn_check_form_totals(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        a_c = u.int_in(d["sub_a"], 0, 100000000)
        b_c = u.int_in(d["sub_b"], 0, 100000000)
        c_c = u.int_in(d["sub_c"], 0, 100000000)
        rep_c = u.int_in(d["reported"], 0, 300000000)
        if any(v is None for v in (a_c, b_c, c_c, rep_c)):
            return u.inv(tid, "bad_input")
        sum_v = a_c + b_c + c_c
        err = rep_c - sum_v
        ok_t = err == 0
        return {
            "task_id": tid,
            "status": "valid",
            "computed_total": sum_v,
            "footing_diff": err,
            "totals_tie": ok_t,
        }

    CHECK_FNS = {
        "onet-7358-compute-taxes-owed-overpaid-adding": fn_check_tax_owed,
        "onet-7359-prepare-assist-preparing-simple-complex": fn_check_tax_return,
        "onet-7362-review-financial-records-income-statements": fn_check_fin_forms,
        "onet-7365-calculate-form-preparation-fees-according": fn_check_prep_fee,
        "onet-7366-check-data-input-verify-totals": fn_check_form_totals,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_proof_admin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pg_n = u.int_in(d["pages"], 1, 5000)
        typ_n = u.int_in(d["typos"], 0, 50000)
        fix_n = u.int_in(d["fixed"], 0, 50000)
        if any(v is None for v in (pg_n, typ_n, fix_n)) or fix_n > typ_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        rem = typ_n - fix_n
        rate = rhe(typ_n * 100, pg_n)
        ok_p = rem == 0
        return {
            "task_id": tid,
            "status": "valid",
            "open_typos": rem,
            "typos_per_pg_x100": rate,
            "proof_clean": ok_p,
        }

    def fn_check_book_coll(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ar_c = u.int_in(d["ar_cents"], 1, 1000000000)
        col_c = u.int_in(d["coll_cents"], 0, 1000000000)
        crd_c = u.int_in(d["cred_cents"], 0, 1000000000)
        if any(v is None for v in (ar_c, col_c, crd_c)) or (col_c + crd_c) > ar_c:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        bal = ar_c - (col_c + crd_c)
        cbps = rhe(col_c * 10000, ar_c)
        return {
            "task_id": tid,
            "status": "valid",
            "open_ar_cents": bal,
            "collected_bps": cbps,
            "ar_settled": bal == 0,
        }

    def fn_check_mail_batch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pkt_n = u.int_in(d["packets"], 1, 50000)
        snd_n = u.int_in(d["mailed"], 0, 50000)
        pst_c = u.int_in(d["post_cents"], 1, 5000)
        if any(v is None for v in (pkt_n, snd_n, pst_c)) or snd_n > pkt_n:
            return u.inv(tid, "bad_input")
        left = pkt_n - snd_n
        paid = snd_n * pst_c
        need = left * pst_c
        return {
            "task_id": tid,
            "status": "valid",
            "pending_packets": left,
            "postage_spent_cents": paid,
            "postage_rem_cents": need,
            "batch_done": left == 0,
        }

    def fn_check_prod_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bat_n = u.int_in(d["batches"], 1, 50000)
        ver_n = u.int_in(d["verified"], 0, 50000)
        mis_n = u.int_in(d["mismatches"], 0, 50000)
        if any(v is None for v in (bat_n, ver_n, mis_n)) or ver_n > bat_n or mis_n > ver_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        left = bat_n - ver_n
        good = ver_n - mis_n
        abps = rhe(good * 10000, ver_n) if ver_n > 0 else 0
        ok_l = (left == 0) and (mis_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "unreviewed": left,
            "accuracy_bps": abps,
            "log_clean": ok_l,
        }

    def fn_check_cust_inv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt_q = u.int_in(d["qty"], 1, 100000)
        px_c = u.int_in(d["unit_c"], 1, 10000000)
        tx_b = u.int_in(d["tax_bps"], 0, 2000)
        pay_c = u.int_in(d["paid_c"], 0, 1000000000)
        if any(v is None for v in (cnt_q, px_c, tx_b, pay_c)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        net = cnt_q * px_c
        tx = rhe(net * tx_b, 10000)
        tot = net + tx
        rem = tot - pay_c
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal_cents": net,
            "tax_cents": tx,
            "invoice_cents": tot,
            "balance_cents": rem,
            "paid_in_full": rem <= 0,
        }

    CHECK_FNS = {
        "onet-746-perform-administrative-support-tasks-proofreading": fn_check_proof_admin,
        "onet-787-perform-bookkeeping-duties-credits-collections": fn_check_book_coll,
        "onet-829-complete-mail-bills-contracts-policies": fn_check_mail_batch,
        "onet-9710-review-records-reports-pertaining-production": fn_check_prod_rec,
        "onet-9751-prepare-customer-invoices-accept-payment": fn_check_cust_inv,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_src_complete(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rec_n = u.int_in(d["records"], 1, 200000)
        cmp_n = u.int_in(d["complete"], 0, 200000)
        err_n = u.int_in(d["bad_fmt"], 0, 200000)
        if any(v is None for v in (rec_n, cmp_n, err_n)) or cmp_n > rec_n or err_n > rec_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        gap = rec_n - cmp_n
        cbps = rhe(cmp_n * 10000, rec_n)
        ebps = rhe(err_n * 10000, rec_n)
        ok_s = (gap == 0) and (err_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "incomplete": gap,
            "complete_bps": cbps,
            "error_bps": ebps,
            "source_ready": ok_s,
        }

    def fn_check_survey_qa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rsp_n = u.int_in(d["responses"], 1, 200000)
        out_n = u.int_in(d["outliers"], 0, 200000)
        skp_n = u.int_in(d["skips"], 0, 200000)
        if any(v is None for v in (rsp_n, out_n, skp_n)) or (out_n + skp_n) > rsp_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        good = rsp_n - (out_n + skp_n)
        ubps = rhe(good * 10000, rsp_n)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_responses": good,
            "usable_bps": ubps,
            "sample_usable": ubps >= 8500,
        }

    def fn_check_wool_clip(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        grs_k = u.int_in(d["greasy_kg"], 1, 500000)
        yld_b = u.int_in(d["yield_bps"], 2000, 9500)
        mic_x = u.int_in(d["micron_x10"], 120, 400)
        px_c = u.int_in(d["clean_c"], 100, 50000)
        if any(v is None for v in (grs_k, yld_b, mic_x, px_c)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        cln = rhe(grs_k * yld_b, 10000)
        val = cln * px_c
        is_fine = mic_x <= 195
        return {
            "task_id": tid,
            "status": "valid",
            "clean_kg": cln,
            "lot_value_cents": val,
            "superfine_grade": is_fine,
        }

    def fn_check_wps_gate(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        el_h = u.int_in(d["elapsed_h"], 0, 10000)
        rei_n = u.int_in(d["rei_h"], 4, 240)
        phi_n = u.int_in(d["phi_h"], 12, 2400)
        if any(v is None for v in (el_h, rei_n, phi_n)):
            return u.inv(tid, "bad_input")
        rw = rei_n - el_h if rei_n > el_h else 0
        pw = phi_n - el_h if phi_n > el_h else 0
        r_ok = rw == 0
        h_ok = pw == 0
        return {
            "task_id": tid,
            "status": "valid",
            "rei_wait_h": rw,
            "phi_wait_h": pw,
            "reentry_open": r_ok,
            "harvest_open": h_ok,
        }

    def fn_check_farm_advise(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        plt_n = u.int_in(d["plots"], 1, 5000)
        smp_n = u.int_in(d["sampled"], 0, 5000)
        def_n = u.int_in(d["defic"], 0, 5000)
        if any(v is None for v in (plt_n, smp_n, def_n)) or smp_n > plt_n or def_n > smp_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        rem = plt_n - smp_n
        cbps = rhe(smp_n * 10000, plt_n)
        dbps = rhe(def_n * 10000, smp_n) if smp_n > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "unsampled_plots": rem,
            "sample_cov_bps": cbps,
            "deficit_bps": dbps,
            "action_needed": def_n >= 1,
        }

    CHECK_FNS = {
        "onet-9792-check-source-data-verify-completeness": fn_check_src_complete,
        "onet-9799-check-survey-responses-errors-use": fn_check_survey_qa,
        "mfg-wool-clip-micron-clean-yield": fn_check_wool_clip,
        "mfg-wps-rei-phi-harvest-gate": fn_check_wps_gate,
        "onet-14851-write-reports-findings-recommendations-advise": fn_check_farm_advise,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Shearing clip bale weights + core-test yield % & micron class to clean lot $": "mfg-wool-clip-micron-clean-yield",
  "Spray application timestamps + EPA REI/PHI hours to field re-entry & harvest": "mfg-wps-rei-phi-harvest-gate",
  "Write reports of findings and recommendations and advise farmers, growers": "onet-14851-write-reports-findings-recommendations-advise",
  "Examine and analyze tax assets and liabilities to determine resolution of delinquent tax problems": "onet-5303-examine-analyze-tax-assets-liabilities",
  "Determine appropriate methods of debt settlement": "onet-5305-methods-debt-settlement-offers-compromise",
  "Prepare briefs and assist in searching and seizing records to prepare charges and documentation for court cases": "onet-5307-prepare-briefs-assist-searching-seizing",
  "Review balance sheets, operating income and expense accounts": "onet-7320-review-balance-sheets-operating-income",
  "Review audit reports of internal and external auditors to monitor adequacy of scope of reports or": "onet-7321-review-audit-reports-internal-external",
  "Compute taxes owed or overpaid": "onet-7358-compute-taxes-owed-overpaid-adding",
  "Prepare or assist in preparing simple to complex tax returns for individuals or small businesses": "onet-7359-prepare-assist-preparing-simple-complex",
  "Review financial records, such as income statements and documentation of expenditures to determine forms needed": "onet-7362-review-financial-records-income-statements",
  "Calculate form preparation fees according to return complexity and processing time required": "onet-7365-calculate-form-preparation-fees-according",
  "Check data input or verify totals on forms prepared by others to detect errors in arithmetic, data entry": "onet-7366-check-data-input-verify-totals",
  "Perform administrative support tasks": "onet-746-perform-administrative-support-tasks-proofreading",
  "Perform bookkeeping duties": "onet-787-perform-bookkeeping-duties-credits-collections",
  "Complete and mail bills, contracts, policies, invoices, or checks": "onet-829-complete-mail-bills-contracts-policies",
  "Review records or reports pertaining to activities such as production, payroll, or shipping to verify details": "onet-9710-review-records-reports-pertaining-production",
  "Prepare customer invoices and accept payment": "onet-9751-prepare-customer-invoices-accept-payment",
  "Check source data to verify completeness and accuracy": "onet-9792-check-source-data-verify-completeness",
  "Check survey responses for errors": "onet-9799-check-survey-responses-errors-use"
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
