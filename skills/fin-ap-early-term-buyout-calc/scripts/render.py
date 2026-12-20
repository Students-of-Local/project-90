#!/usr/bin/env python3
"""Deterministic renderer for fin-ap-early-term-buyout-calc."""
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
  "fin-ap-early-term-buyout-calc": "fin-ap-early-term-buyout-calc",
  "fin-ap-lease-cam-trueup-audit": "fin-ap-lease-cam-trueup-audit",
  "fin-ap-ledes-legal-bill-audit": "fin-ap-ledes-legal-bill-audit",
  "fin-ap-ltl-reweigh-nmfc-dispute": "fin-ap-ltl-reweigh-nmfc-dispute",
  "fin-ap-subledger-gl-tieout": "fin-ap-subledger-gl-tieout",
  "fin-ap-tne-vat-reclaim-split": "fin-ap-tne-vat-reclaim-split",
  "fin-ap-vendor-sla-penalty-memo": "fin-ap-vendor-sla-penalty-memo",
  "fin-ap-vmi-bin-replenish-bill": "fin-ap-vmi-bin-replenish-bill",
  "fin-ar-ach-r01-r09-retry-fee": "fin-ar-ach-r01-r09-retry-fee",
  "fin-ar-annual-prepay-discount-je": "fin-ar-annual-prepay-discount-je",
  "fin-ar-bad-debt-sales-tax-rec": "fin-ar-bad-debt-sales-tax-rec",
  "fin-gl-aro-asc410-accretion": "fin-gl-aro-asc410-accretion",
  "fin-gl-asc740-tax-prov-etr": "fin-gl-asc740-tax-prov-etr",
  "fin-gl-audit-tb-leadsheet-map": "fin-gl-audit-tb-leadsheet-map",
  "fin-gl-bill-ramp-ap-clearing": "fin-gl-bill-ramp-ap-clearing",
  "onet-5296-review-filed-tax-returns-whether": "onet-5296-review-filed-tax-returns-whether",
  "onet-5297-review-selected-tax-returns-nature": "onet-5297-review-selected-tax-returns-nature",
  "onet-5298-enter-tax-return-computers-processing": "onet-5298-enter-tax-return-computers-processing",
  "onet-5299-examine-accounting-records-whether-accounting": "onet-5299-examine-accounting-records-whether-accounting",
  "onet-5302-check-tax-forms-verify-names": "onet-5302-check-tax-forms-verify-names"
}
REQ_FIELDS = {
  "fin-ap-early-term-buyout-calc": [
    "monthly_cents",
    "rem_months",
    "buyout_bps"
  ],
  "fin-ap-lease-cam-trueup-audit": [
    "pool_cents",
    "prorata_bps",
    "billed_cents",
    "cap_cents"
  ],
  "fin-ap-ledes-legal-bill-audit": [
    "billed_cents",
    "cap_cents",
    "bad_codes"
  ],
  "fin-ap-ltl-reweigh-nmfc-dispute": [
    "billed_lbs",
    "master_lbs",
    "rate_cents"
  ],
  "fin-ap-subledger-gl-tieout": [
    "vouchers_cents",
    "grni_cents",
    "gl_cents"
  ],
  "fin-ap-tne-vat-reclaim-split": [
    "gross_cents",
    "vat_bps",
    "reclaim_bps"
  ],
  "fin-ap-vendor-sla-penalty-memo": [
    "inv_cents",
    "otif_bps",
    "sla_bps"
  ],
  "fin-ap-vmi-bin-replenish-bill": [
    "on_hand",
    "max_qty",
    "unit_cents"
  ],
  "fin-ar-ach-r01-r09-retry-fee": [
    "ret_cnt",
    "req_fee",
    "cap_fee"
  ],
  "fin-ar-annual-prepay-discount-je": [
    "monthly_cents",
    "disc_bps"
  ],
  "fin-ar-bad-debt-sales-tax-rec": [
    "writeoff_cents",
    "tax_bps",
    "allow_bps"
  ],
  "fin-gl-aro-asc410-accretion": [
    "open_cents",
    "rate_bps",
    "months_cnt"
  ],
  "fin-gl-asc740-tax-prov-etr": [
    "pretax_cents",
    "perm_cents",
    "stat_bps"
  ],
  "fin-gl-audit-tb-leadsheet-map": [
    "unadj_cents",
    "dr_cents",
    "cr_cents"
  ],
  "fin-gl-bill-ramp-ap-clearing": [
    "ach_cents",
    "void_cents",
    "cleared_cents"
  ],
  "onet-5296-review-filed-tax-returns-whether": [
    "claimed_cents",
    "allowed_cents",
    "doc_gaps"
  ],
  "onet-5297-review-selected-tax-returns-nature": [
    "returns_cnt",
    "high_risk",
    "onsite_audits"
  ],
  "onet-5298-enter-tax-return-computers-processing": [
    "forms_cnt",
    "entered_cnt",
    "err_items"
  ],
  "onet-5299-examine-accounting-records-whether-accounting": [
    "ledgers",
    "gaap_ok",
    "exceptions"
  ],
  "onet-5302-check-tax-forms-verify-names": [
    "forms_cnt",
    "tin_ok",
    "name_mism"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-ap-early-term-buyout-calc": [
    "buyout_bps",
    "monthly_cents",
    "rem_months"
  ],
  "fin-ap-lease-cam-trueup-audit": [
    "billed_cents",
    "cap_cents",
    "pool_cents",
    "prorata_bps"
  ],
  "fin-ap-ledes-legal-bill-audit": [
    "bad_codes",
    "billed_cents",
    "cap_cents"
  ],
  "fin-ap-ltl-reweigh-nmfc-dispute": [
    "billed_lbs",
    "master_lbs",
    "rate_cents"
  ],
  "fin-ap-subledger-gl-tieout": [
    "gl_cents",
    "grni_cents",
    "vouchers_cents"
  ],
  "fin-ap-tne-vat-reclaim-split": [
    "gross_cents",
    "reclaim_bps",
    "vat_bps"
  ],
  "fin-ap-vendor-sla-penalty-memo": [
    "inv_cents",
    "otif_bps",
    "sla_bps"
  ],
  "fin-ap-vmi-bin-replenish-bill": [
    "max_qty",
    "on_hand",
    "unit_cents"
  ],
  "fin-ar-ach-r01-r09-retry-fee": [
    "cap_fee",
    "req_fee",
    "ret_cnt"
  ],
  "fin-ar-annual-prepay-discount-je": [
    "disc_bps",
    "monthly_cents"
  ],
  "fin-ar-bad-debt-sales-tax-rec": [
    "allow_bps",
    "tax_bps",
    "writeoff_cents"
  ],
  "fin-gl-aro-asc410-accretion": [
    "months_cnt",
    "open_cents",
    "rate_bps"
  ],
  "fin-gl-asc740-tax-prov-etr": [
    "perm_cents",
    "pretax_cents",
    "stat_bps"
  ],
  "fin-gl-audit-tb-leadsheet-map": [
    "cr_cents",
    "dr_cents",
    "unadj_cents"
  ],
  "fin-gl-bill-ramp-ap-clearing": [
    "ach_cents",
    "cleared_cents",
    "void_cents"
  ],
  "onet-5296-review-filed-tax-returns-whether": [
    "allowed_cents",
    "claimed_cents",
    "doc_gaps"
  ],
  "onet-5297-review-selected-tax-returns-nature": [
    "high_risk",
    "onsite_audits",
    "returns_cnt"
  ],
  "onet-5298-enter-tax-return-computers-processing": [
    "entered_cnt",
    "err_items",
    "forms_cnt"
  ],
  "onet-5299-examine-accounting-records-whether-accounting": [
    "exceptions",
    "gaap_ok",
    "ledgers"
  ],
  "onet-5302-check-tax-forms-verify-names": [
    "forms_cnt",
    "name_mism",
    "tin_ok"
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

    def fn_render_ap_buyout(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mc = u.int_in(d["monthly_cents"], 1, 100000000)
        rm = u.int_in(d["rem_months"], 1, 240)
        bb = u.int_in(d["buyout_bps"], 0, 10000)
        if None in (mc, rm, bb):
            return u.inv(tid, "bad_input")
        commit = mc * rm
        buyout = u.div_he(commit * bb, 10000)
        savings = commit - buyout
        return {
            "task_id": tid,
            "status": "valid",
            "rem_commit_cents": commit,
            "buyout_cents": buyout,
            "savings_cents": savings,
            "has_savings": savings > 0,
        }

    def fn_render_cam_trueup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pl = u.int_in(d["pool_cents"], 1, 1000000000)
        pr = u.int_in(d["prorata_bps"], 1, 10000)
        bl = u.int_in(d["billed_cents"], 0, 1000000000)
        cp = u.int_in(d["cap_cents"], 1, 1000000000)
        if None in (pl, pr, bl, cp):
            return u.inv(tid, "bad_input")
        share = u.div_he(pl * pr, 10000)
        allowed = min(share, cp)
        overbill = bl - allowed
        return {
            "task_id": tid,
            "status": "valid",
            "share_cents": share,
            "allowed_cents": allowed,
            "overbill_cents": overbill,
            "dispute_due": overbill > 0,
        }

    def fn_render_ledes_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bl = u.int_in(d["billed_cents"], 1, 1000000000)
        cp = u.int_in(d["cap_cents"], 1, 1000000000)
        bc = u.int_in(d["bad_codes"], 0, 5000)
        if None in (bl, cp, bc):
            return u.inv(tid, "bad_input")
        over = max(0, bl - cp)
        net_pay = bl - over
        util_bps = u.div_he(bl * 10000, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "over_cap_cents": over,
            "net_pay_cents": net_pay,
            "cap_util_bps": util_bps,
            "bill_clean": over == 0 and bc == 0,
        }

    def fn_render_ltl_reweigh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bl = u.int_in(d["billed_lbs"], 1, 100000)
        ml = u.int_in(d["master_lbs"], 1, 100000)
        rc = u.int_in(d["rate_cents"], 1, 100000)
        if None in (bl, ml, rc):
            return u.inv(tid, "bad_input")
        excess = bl - ml
        disp_c = max(0, excess) * rc
        var_bps = u.div_he(excess * 10000, ml)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_lbs": excess,
            "dispute_cents": disp_c,
            "variance_bps": var_bps,
            "file_dispute": excess > 0,
        }

    def fn_render_ap_gl_tie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        vc = u.int_in(d["vouchers_cents"], 0, 1000000000)
        gc = u.int_in(d["grni_cents"], 0, 1000000000)
        gl = u.int_in(d["gl_cents"], 0, 2000000000)
        if None in (vc, gc, gl):
            return u.inv(tid, "bad_input")
        sub = vc + gc
        diff = sub - gl
        return {
            "task_id": tid,
            "status": "valid",
            "subledger_cents": sub,
            "diff_cents": diff,
            "tied_out": diff == 0,
        }

    RENDER_FNS = {
        "fin-ap-early-term-buyout-calc": fn_render_ap_buyout,
        "fin-ap-lease-cam-trueup-audit": fn_render_cam_trueup,
        "fin-ap-ledes-legal-bill-audit": fn_render_ledes_audit,
        "fin-ap-ltl-reweigh-nmfc-dispute": fn_render_ltl_reweigh,
        "fin-ap-subledger-gl-tieout": fn_render_ap_gl_tie,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_tne_vat_split(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gc = u.int_in(d["gross_cents"], 1, 100000000)
        vb = u.int_in(d["vat_bps"], 0, 3000)
        rb = u.int_in(d["reclaim_bps"], 0, 10000)
        if None in (gc, vb, rb):
            return u.inv(tid, "bad_input")
        vat = u.div_he(gc * vb, 10000 + vb)
        reclaim = u.div_he(vat * rb, 10000)
        nonrec = vat - reclaim
        net_exp = gc - reclaim
        return {
            "task_id": tid,
            "status": "valid",
            "vat_cents": vat,
            "reclaim_cents": reclaim,
            "nonrec_cents": nonrec,
            "net_exp_cents": net_exp,
        }

    def fn_render_sla_penalty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ic = u.int_in(d["inv_cents"], 1, 1000000000)
        ob = u.int_in(d["otif_bps"], 0, 10000)
        sb = u.int_in(d["sla_bps"], 5000, 10000)
        if None in (ic, ob, sb):
            return u.inv(tid, "bad_input")
        short = max(0, sb - ob)
        pen_bps = 0 if short == 0 else (200 if short <= 500 else 500)
        deduct = u.div_he(ic * pen_bps, 10000)
        net_pay = ic - deduct
        return {
            "task_id": tid,
            "status": "valid",
            "shortfall_bps": short,
            "deduct_cents": deduct,
            "net_pay_cents": net_pay,
            "penalty_hit": deduct > 0,
        }

    def fn_render_vmi_replen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        oh = u.int_in(d["on_hand"], 0, 100000)
        mq = u.int_in(d["max_qty"], 1, 100000)
        uc = u.int_in(d["unit_cents"], 1, 1000000)
        if None in (oh, mq, uc) or oh > mq:
            return u.inv(tid, "bad_input")
        order_q = mq - oh
        bill = order_q * uc
        fill_bps = u.div_he(oh * 10000, mq)
        return {
            "task_id": tid,
            "status": "valid",
            "order_qty": order_q,
            "bill_cents": bill,
            "fill_bps": fill_bps,
            "needs_refill": order_q > 0,
        }

    def fn_render_ach_nsf_fee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rc = u.int_in(d["ret_cnt"], 1, 5000)
        rf = u.int_in(d["req_fee"], 0, 50000)
        cf = u.int_in(d["cap_fee"], 0, 50000)
        if None in (rc, rf, cf):
            return u.inv(tid, "bad_input")
        allowed = min(rf, cf)
        tot = rc * allowed
        return {
            "task_id": tid,
            "status": "valid",
            "allowed_fee_cents": allowed,
            "total_fee_cents": tot,
            "fee_capped": rf > cf,
        }

    def fn_render_prepay_disc_je(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mc = u.int_in(d["monthly_cents"], 1, 100000000)
        db = u.int_in(d["disc_bps"], 0, 5000)
        if None in (mc, db):
            return u.inv(tid, "bad_input")
        annual = mc * 12
        disc = u.div_he(annual * db, 10000)
        cash = annual - disc
        recog = u.div_he(cash, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "list_annual_cents": annual,
            "disc_cents": disc,
            "cash_cents": cash,
            "monthly_recog_cents": recog,
        }

    RENDER_FNS = {
        "fin-ap-tne-vat-reclaim-split": fn_render_tne_vat_split,
        "fin-ap-vendor-sla-penalty-memo": fn_render_sla_penalty,
        "fin-ap-vmi-bin-replenish-bill": fn_render_vmi_replen,
        "fin-ar-ach-r01-r09-retry-fee": fn_render_ach_nsf_fee,
        "fin-ar-annual-prepay-discount-je": fn_render_prepay_disc_je,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_bad_debt_tax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        wc = u.int_in(d["writeoff_cents"], 1, 1000000000)
        tb = u.int_in(d["tax_bps"], 0, 2000)
        ab = u.int_in(d["allow_bps"], 0, 10000)
        if None in (wc, tb, ab):
            return u.inv(tid, "bad_input")
        tax_paid = u.div_he(wc * tb, 10000 + tb)
        recov = u.div_he(tax_paid * ab, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_paid_cents": tax_paid,
            "recovery_cents": recov,
            "has_recovery": recov > 0,
        }

    def fn_render_aro_accrete(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ao = u.int_in(d["open_cents"], 1, 10000000000)
        rb = u.int_in(d["rate_bps"], 1, 3000)
        mc = u.int_in(d["months_cnt"], 1, 12)
        if None in (ao, rb, mc):
            return u.inv(tid, "bad_input")
        ann_acc = u.div_he(ao * rb, 10000)
        per_acc = u.div_he(ann_acc * mc, 12)
        close = ao + per_acc
        return {
            "task_id": tid,
            "status": "valid",
            "annual_accrete_cents": ann_acc,
            "period_accrete_cents": per_acc,
            "aro_close_cents": close,
        }

    def fn_render_asc740_etr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pt = u.int_in(d["pretax_cents"], 1, 10000000000)
        pd = u.int_in(d["perm_cents"], -1000000000, 1000000000)
        sb = u.int_in(d["stat_bps"], 1, 5000)
        if None in (pt, pd, sb):
            return u.inv(tid, "bad_input")
        base = pt + pd
        prov = u.div_he(base * sb, 10000)
        etr_bps = u.div_he(prov * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_base_cents": base,
            "prov_cents": prov,
            "etr_bps": etr_bps,
            "etr_above_stat": etr_bps > sb,
        }

    def fn_render_tb_leadsheet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ua = u.int_in(d["unadj_cents"], -10000000000, 10000000000)
        dr = u.int_in(d["dr_cents"], 0, 10000000000)
        cr = u.int_in(d["cr_cents"], 0, 10000000000)
        if None in (ua, dr, cr):
            return u.inv(tid, "bad_input")
        net_aje = dr - cr
        adj = ua + net_aje
        return {
            "task_id": tid,
            "status": "valid",
            "net_aje_cents": net_aje,
            "adj_bal_cents": adj,
            "has_aje": net_aje != 0,
        }

    def fn_render_ap_clearing(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ap = u.int_in(d["ach_cents"], 0, 10000000000)
        vc = u.int_in(d["void_cents"], 0, 10000000000)
        cl = u.int_in(d["cleared_cents"], 0, 10000000000)
        if None in (ap, vc, cl) or vc > ap:
            return u.inv(tid, "bad_input")
        net_fund = ap - vc
        bal = net_fund - cl
        return {
            "task_id": tid,
            "status": "valid",
            "net_funding_cents": net_fund,
            "clearing_bal_cents": bal,
            "clearing_zero": bal == 0,
        }

    RENDER_FNS = {
        "fin-ar-bad-debt-sales-tax-rec": fn_render_bad_debt_tax,
        "fin-gl-aro-asc410-accretion": fn_render_aro_accrete,
        "fin-gl-asc740-tax-prov-etr": fn_render_asc740_etr,
        "fin-gl-audit-tb-leadsheet-map": fn_render_tb_leadsheet,
        "fin-gl-bill-ramp-ap-clearing": fn_render_ap_clearing,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_tax_cred_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cl = u.int_in(d["claimed_cents"], 1, 1000000000)
        al = u.int_in(d["allowed_cents"], 0, 1000000000)
        dg = u.int_in(d["doc_gaps"], 0, 5000)
        if None in (cl, al, dg) or al > cl:
            return u.inv(tid, "bad_input")
        disal = cl - al
        alw_bps = u.div_he(al * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "disallowed_cents": disal,
            "allowed_bps": alw_bps,
            "return_clean": disal == 0 and dg == 0,
        }

    def fn_render_tax_audit_scope(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rc = u.int_in(d["returns_cnt"], 1, 100000)
        hr = u.int_in(d["high_risk"], 0, 100000)
        fa = u.int_in(d["onsite_audits"], 0, 100000)
        if None in (rc, hr, fa) or hr > rc or fa > hr:
            return u.inv(tid, "bad_input")
        desk = hr - fa
        risk_bps = u.div_he(hr * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "desk_audits": desk,
            "risk_bps": risk_bps,
            "needs_field": fa > 0,
        }

    def fn_render_tax_data_entry(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fc = u.int_in(d["forms_cnt"], 1, 100000)
        ec = u.int_in(d["entered_cnt"], 0, 100000)
        ei = u.int_in(d["err_items"], 0, 100000)
        if None in (fc, ec, ei) or ec > fc:
            return u.inv(tid, "bad_input")
        pend = fc - ec
        done_bps = u.div_he(ec * 10000, fc)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_forms": pend,
            "done_bps": done_bps,
            "batch_clean": pend == 0 and ei == 0,
        }

    def fn_render_acct_meth_exam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lg = u.int_in(d["ledgers"], 1, 5000)
        gp = u.int_in(d["gaap_ok"], 0, 5000)
        ex = u.int_in(d["exceptions"], 0, 5000)
        if None in (lg, gp, ex) or gp > lg or ex > lg:
            return u.inv(tid, "bad_input")
        non_g = lg - gp
        gaap_bps = u.div_he(gp * 10000, lg)
        return {
            "task_id": tid,
            "status": "valid",
            "non_gaap": non_g,
            "gaap_bps": gaap_bps,
            "opinion_clean": non_g == 0 and ex == 0,
        }

    def fn_render_tax_tin_verify(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fc = u.int_in(d["forms_cnt"], 1, 100000)
        tk = u.int_in(d["tin_ok"], 0, 100000)
        nm = u.int_in(d["name_mism"], 0, 100000)
        if None in (fc, tk, nm) or tk > fc or nm > fc:
            return u.inv(tid, "bad_input")
        bad_t = fc - tk
        tin_bps = u.div_he(tk * 10000, fc)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_tin": bad_t,
            "tin_bps": tin_bps,
            "forms_clear": bad_t == 0 and nm == 0,
        }

    RENDER_FNS = {
        "onet-5296-review-filed-tax-returns-whether": fn_render_tax_cred_rev,
        "onet-5297-review-selected-tax-returns-nature": fn_render_tax_audit_scope,
        "onet-5298-enter-tax-return-computers-processing": fn_render_tax_data_entry,
        "onet-5299-examine-accounting-records-whether-accounting": fn_render_acct_meth_exam,
        "onet-5302-check-tax-forms-verify-names": fn_render_tax_tin_verify,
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
