#!/usr/bin/env python3
"""Deterministic renderer for onet-5303-examine-analyze-tax-assets-liabilities."""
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
import sys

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

    def fn_render_tax_equity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        as_ = u.int_in(d["assets_usd"], 0, 100000000)
        lb = u.int_in(d["liab_usd"], 0, 100000000)
        td = u.int_in(d["tax_due"], 1, 100000000)
        if None in (as_, lb, td):
            return u.inv(tid, "bad_input")
        net_eq = as_ - lb
        cov_bps = u.div_he(max(0, net_eq) * 10000, td)
        solvent = net_eq >= td
        return {
            "task_id": tid,
            "status": "valid",
            "net_equity_usd": net_eq,
            "tax_cov_bps": cov_bps,
            "can_pay_full": solvent,
        }

    def fn_render_oic_settle(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        db = u.int_in(d["debt_usd"], 100, 100000000)
        rc = u.int_in(d["rcp_usd"], 0, 100000000)
        of = u.int_in(d["offer_usd"], 0, 100000000)
        if None in (db, rc, of):
            return u.inv(tid, "bad_input")
        haircut = max(0, db - of)
        recov_bps = u.div_he(of * 10000, db)
        accept = of >= rc
        return {
            "task_id": tid,
            "status": "valid",
            "haircut_usd": haircut,
            "recovery_bps": recov_bps,
            "offer_viable": accept,
        }

    def fn_render_seize_brief(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ex = u.int_in(d["exhibits"], 1, 10000)
        tg = u.int_in(d["tagged"], 0, 10000)
        sl = u.int_in(d["sealed"], 0, 10000)
        if None in (ex, tg, sl) or tg > ex or sl > ex:
            return u.inv(tid, "bad_input")
        untagged = ex - tg
        unsealed = ex - sl
        chain_bps = u.div_he(min(tg, sl) * 10000, ex)
        return {
            "task_id": tid,
            "status": "valid",
            "untagged": untagged,
            "unsealed": unsealed,
            "chain_bps": chain_bps,
            "court_ready": untagged == 0 and unsealed == 0,
        }

    def fn_render_bal_income(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rv = u.int_in(d["rev_usd"], 1, 1000000000)
        ox = u.int_in(d["opex_usd"], 0, 1000000000)
        as_ = u.int_in(d["assets_usd"], 1, 1000000000)
        lb = u.int_in(d["liab_usd"], 0, 1000000000)
        if None in (rv, ox, as_, lb):
            return u.inv(tid, "bad_input")
        op_inc = rv - ox
        margin_bps = u.div_he(op_inc * 10000, rv)
        equity = as_ - lb
        lev_bps = u.div_he(lb * 10000, as_)
        return {
            "task_id": tid,
            "status": "valid",
            "op_income_usd": op_inc,
            "op_margin_bps": margin_bps,
            "equity_usd": equity,
            "debt_asset_bps": lev_bps,
        }

    def fn_render_audit_scope(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ct = u.int_in(d["controls"], 1, 10000)
        ts = u.int_in(d["tested"], 0, 10000)
        df = u.int_in(d["defects"], 0, 10000)
        if None in (ct, ts, df) or ts > ct or df > ts:
            return u.inv(tid, "bad_input")
        scope_bps = u.div_he(ts * 10000, ct)
        pass_n = ts - df
        eff_bps = u.div_he(pass_n * 10000, ts) if ts > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "untested": ct - ts,
            "scope_bps": scope_bps,
            "effective_bps": eff_bps,
            "scope_adequate": scope_bps >= 9000 and df == 0,
        }

    RENDER_FNS = {
        "onet-5303-examine-analyze-tax-assets-liabilities": fn_render_tax_equity,
        "onet-5305-methods-debt-settlement-offers-compromise": fn_render_oic_settle,
        "onet-5307-prepare-briefs-assist-searching-seizing": fn_render_seize_brief,
        "onet-7320-review-balance-sheets-operating-income": fn_render_bal_income,
        "onet-7321-review-audit-reports-internal-external": fn_render_audit_scope,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_tax_owed(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tl = u.int_in(d["tax_liab"], 0, 100000000)
        wh = u.int_in(d["withheld"], 0, 100000000)
        ep = u.int_in(d["est_paid"], 0, 100000000)
        cr = u.int_in(d["credits"], 0, 100000000)
        if None in (tl, wh, ep, cr):
            return u.inv(tid, "bad_input")
        tot_paid = wh + ep + cr
        net_due = tl - tot_paid
        refund = max(0, -net_due)
        return {
            "task_id": tid,
            "status": "valid",
            "total_credits_usd": tot_paid,
            "balance_due_usd": max(0, net_due),
            "refund_usd": refund,
            "overpaid": net_due < 0,
        }

    def fn_render_tax_return(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gr = u.int_in(d["gross_usd"], 1, 100000000)
        sd = u.int_in(d["std_ded"], 0, 500000)
        id_ = u.int_in(d["item_ded"], 0, 10000000)
        if None in (gr, sd, id_):
            return u.inv(tid, "bad_input")
        ded = max(sd, id_)
        taxable = max(0, gr - ded)
        use_item = id_ > sd
        return {
            "task_id": tid,
            "status": "valid",
            "deduction_usd": ded,
            "taxable_usd": taxable,
            "itemize": use_item,
        }

    def fn_render_fin_forms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        w2 = u.int_in(d["w2_cnt"], 0, 50)
        k1 = u.int_in(d["k1_cnt"], 0, 50)
        sc = u.int_in(d["sched_c"], 0, 20)
        dk = u.int_in(d["docs_ok"], 0, 120)
        if None in (w2, k1, sc, dk) or w2 + k1 + sc == 0 or dk > w2 + k1 + sc:
            return u.inv(tid, "bad_input")
        forms_req = w2 + k1 + sc
        miss_docs = forms_req - dk
        ready_bps = u.div_he(dk * 10000, forms_req)
        return {
            "task_id": tid,
            "status": "valid",
            "forms_needed": forms_req,
            "missing_docs": miss_docs,
            "ready_bps": ready_bps,
            "packet_ready": miss_docs == 0,
        }

    def fn_render_prep_fee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bs = u.int_in(d["base_usd"], 50, 5000)
        fn = u.int_in(d["forms_n"], 1, 50)
        pf = u.int_in(d["per_form"], 10, 500)
        pm = u.int_in(d["prep_mins"], 15, 1200)
        if None in (bs, fn, pf, pm):
            return u.inv(tid, "bad_input")
        form_fee = fn * pf
        time_fee = u.div_he(pm * 120, 60)
        tot_fee = bs + form_fee + time_fee
        return {
            "task_id": tid,
            "status": "valid",
            "form_fee_usd": form_fee,
            "time_fee_usd": time_fee,
            "total_fee_usd": tot_fee,
        }

    def fn_render_form_totals(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sa = u.int_in(d["sub_a"], 0, 100000000)
        sb = u.int_in(d["sub_b"], 0, 100000000)
        sc = u.int_in(d["sub_c"], 0, 100000000)
        rp = u.int_in(d["reported"], 0, 300000000)
        if None in (sa, sb, sc, rp):
            return u.inv(tid, "bad_input")
        calc = sa + sb + sc
        diff = rp - calc
        ties = diff == 0
        return {
            "task_id": tid,
            "status": "valid",
            "computed_total": calc,
            "footing_diff": diff,
            "totals_tie": ties,
        }

    RENDER_FNS = {
        "onet-7358-compute-taxes-owed-overpaid-adding": fn_render_tax_owed,
        "onet-7359-prepare-assist-preparing-simple-complex": fn_render_tax_return,
        "onet-7362-review-financial-records-income-statements": fn_render_fin_forms,
        "onet-7365-calculate-form-preparation-fees-according": fn_render_prep_fee,
        "onet-7366-check-data-input-verify-totals": fn_render_form_totals,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_proof_admin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pg = u.int_in(d["pages"], 1, 5000)
        ty = u.int_in(d["typos"], 0, 50000)
        fx = u.int_in(d["fixed"], 0, 50000)
        if None in (pg, ty, fx) or fx > ty:
            return u.inv(tid, "bad_input")
        open_t = ty - fx
        per_pg = u.div_he(ty * 100, pg)
        clean = open_t == 0
        return {
            "task_id": tid,
            "status": "valid",
            "open_typos": open_t,
            "typos_per_pg_x100": per_pg,
            "proof_clean": clean,
        }

    def fn_render_book_coll(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ar = u.int_in(d["ar_cents"], 1, 1000000000)
        cl = u.int_in(d["coll_cents"], 0, 1000000000)
        cr = u.int_in(d["cred_cents"], 0, 1000000000)
        if None in (ar, cl, cr) or cl + cr > ar:
            return u.inv(tid, "bad_input")
        open_ar = ar - cl - cr
        coll_bps = u.div_he(cl * 10000, ar)
        return {
            "task_id": tid,
            "status": "valid",
            "open_ar_cents": open_ar,
            "collected_bps": coll_bps,
            "ar_settled": open_ar == 0,
        }

    def fn_render_mail_batch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pk = u.int_in(d["packets"], 1, 50000)
        ml = u.int_in(d["mailed"], 0, 50000)
        pc = u.int_in(d["post_cents"], 1, 5000)
        if None in (pk, ml, pc) or ml > pk:
            return u.inv(tid, "bad_input")
        pending = pk - ml
        spent_c = ml * pc
        rem_c = pending * pc
        return {
            "task_id": tid,
            "status": "valid",
            "pending_packets": pending,
            "postage_spent_cents": spent_c,
            "postage_rem_cents": rem_c,
            "batch_done": pending == 0,
        }

    def fn_render_prod_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bt = u.int_in(d["batches"], 1, 50000)
        vr = u.int_in(d["verified"], 0, 50000)
        mm = u.int_in(d["mismatches"], 0, 50000)
        if None in (bt, vr, mm) or vr > bt or mm > vr:
            return u.inv(tid, "bad_input")
        unrev = bt - vr
        acc_bps = u.div_he((vr - mm) * 10000, vr) if vr > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "unreviewed": unrev,
            "accuracy_bps": acc_bps,
            "log_clean": unrev == 0 and mm == 0,
        }

    def fn_render_cust_inv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        qt = u.int_in(d["qty"], 1, 100000)
        uc = u.int_in(d["unit_c"], 1, 10000000)
        tb = u.int_in(d["tax_bps"], 0, 2000)
        pc = u.int_in(d["paid_c"], 0, 1000000000)
        if None in (qt, uc, tb, pc):
            return u.inv(tid, "bad_input")
        sub = qt * uc
        tax = u.div_he(sub * tb, 10000)
        due = sub + tax
        bal = due - pc
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal_cents": sub,
            "tax_cents": tax,
            "invoice_cents": due,
            "balance_cents": bal,
            "paid_in_full": bal <= 0,
        }

    RENDER_FNS = {
        "onet-746-perform-administrative-support-tasks-proofreading": fn_render_proof_admin,
        "onet-787-perform-bookkeeping-duties-credits-collections": fn_render_book_coll,
        "onet-829-complete-mail-bills-contracts-policies": fn_render_mail_batch,
        "onet-9710-review-records-reports-pertaining-production": fn_render_prod_rec,
        "onet-9751-prepare-customer-invoices-accept-payment": fn_render_cust_inv,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_src_complete(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rc = u.int_in(d["records"], 1, 200000)
        cp = u.int_in(d["complete"], 0, 200000)
        bf = u.int_in(d["bad_fmt"], 0, 200000)
        if None in (rc, cp, bf) or cp > rc or bf > rc:
            return u.inv(tid, "bad_input")
        incomp = rc - cp
        comp_bps = u.div_he(cp * 10000, rc)
        err_bps = u.div_he(bf * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "incomplete": incomp,
            "complete_bps": comp_bps,
            "error_bps": err_bps,
            "source_ready": incomp == 0 and bf == 0,
        }

    def fn_render_survey_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rs = u.int_in(d["responses"], 1, 200000)
        ol = u.int_in(d["outliers"], 0, 200000)
        sk = u.int_in(d["skips"], 0, 200000)
        if None in (rs, ol, sk) or ol + sk > rs:
            return u.inv(tid, "bad_input")
        usable = rs - ol - sk
        usable_bps = u.div_he(usable * 10000, rs)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_responses": usable,
            "usable_bps": usable_bps,
            "sample_usable": usable_bps >= 8500,
        }

    def fn_render_wool_clip(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gk = u.int_in(d["greasy_kg"], 1, 500000)
        yb = u.int_in(d["yield_bps"], 2000, 9500)
        mc = u.int_in(d["micron_x10"], 120, 400)
        cc = u.int_in(d["clean_c"], 100, 50000)
        if None in (gk, yb, mc, cc):
            return u.inv(tid, "bad_input")
        clean_kg = u.div_he(gk * yb, 10000)
        lot_cents = clean_kg * cc
        fine_wool = mc <= 195
        return {
            "task_id": tid,
            "status": "valid",
            "clean_kg": clean_kg,
            "lot_value_cents": lot_cents,
            "superfine_grade": fine_wool,
        }

    def fn_render_wps_gate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        eh = u.int_in(d["elapsed_h"], 0, 10000)
        rh = u.int_in(d["rei_h"], 4, 240)
        ph = u.int_in(d["phi_h"], 12, 2400)
        if None in (eh, rh, ph):
            return u.inv(tid, "bad_input")
        rei_wait = max(0, rh - eh)
        phi_wait = max(0, ph - eh)
        reentry_ok = rei_wait == 0
        harvest_ok = phi_wait == 0
        return {
            "task_id": tid,
            "status": "valid",
            "rei_wait_h": rei_wait,
            "phi_wait_h": phi_wait,
            "reentry_open": reentry_ok,
            "harvest_open": harvest_ok,
        }

    def fn_render_farm_advise(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pl = u.int_in(d["plots"], 1, 5000)
        sm = u.int_in(d["sampled"], 0, 5000)
        df = u.int_in(d["defic"], 0, 5000)
        if None in (pl, sm, df) or sm > pl or df > sm:
            return u.inv(tid, "bad_input")
        cov_bps = u.div_he(sm * 10000, pl)
        def_bps = u.div_he(df * 10000, sm) if sm > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "unsampled_plots": pl - sm,
            "sample_cov_bps": cov_bps,
            "deficit_bps": def_bps,
            "action_needed": df > 0,
        }

    RENDER_FNS = {
        "onet-9792-check-source-data-verify-completeness": fn_render_src_complete,
        "onet-9799-check-survey-responses-errors-use": fn_render_survey_qa,
        "mfg-wool-clip-micron-clean-yield": fn_render_wool_clip,
        "mfg-wps-rei-phi-harvest-gate": fn_render_wps_gate,
        "onet-14851-write-reports-findings-recommendations-advise": fn_render_farm_advise,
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
