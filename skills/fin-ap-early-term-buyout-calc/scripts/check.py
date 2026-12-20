#!/usr/bin/env python3
"""Clean-room independent verifier for fin-ap-early-term-buyout-calc."""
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

    def fn_check_ap_buyout(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        m_c = u.int_in(d["monthly_cents"], 1, 100000000)
        mos = u.int_in(d["rem_months"], 1, 240)
        pct = u.int_in(d["buyout_bps"], 0, 10000)
        if any(v is None for v in (m_c, mos, pct)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        tot = m_c * mos
        exit_c = rhe(tot * pct, 10000)
        saved = tot - exit_c
        return {
            "task_id": tid,
            "status": "valid",
            "rem_commit_cents": tot,
            "buyout_cents": exit_c,
            "savings_cents": saved,
            "has_savings": saved >= 1,
        }

    def fn_check_cam_trueup(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["pool_cents"], 1, 1000000000)
        rat = u.int_in(d["prorata_bps"], 1, 10000)
        inv = u.int_in(d["billed_cents"], 0, 1000000000)
        lim = u.int_in(d["cap_cents"], 1, 1000000000)
        if any(x is None for x in (tot, rat, inv, lim)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        raw_sh = rhe(tot * rat, 10000)
        due = raw_sh if raw_sh <= lim else lim
        diff = inv - due
        return {
            "task_id": tid,
            "status": "valid",
            "share_cents": raw_sh,
            "allowed_cents": due,
            "overbill_cents": diff,
            "dispute_due": inv > due,
        }

    def fn_check_ledes_audit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        inv = u.int_in(d["billed_cents"], 1, 1000000000)
        lim = u.int_in(d["cap_cents"], 1, 1000000000)
        err = u.int_in(d["bad_codes"], 0, 5000)
        if any(v is None for v in (inv, lim, err)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ov = inv - lim if inv > lim else 0
        pay = inv if inv <= lim else lim
        ubps = rhe(inv * 10000, lim)
        return {
            "task_id": tid,
            "status": "valid",
            "over_cap_cents": ov,
            "net_pay_cents": pay,
            "cap_util_bps": ubps,
            "bill_clean": (ov == 0) and (err == 0),
        }

    def fn_check_ltl_reweigh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        car_w = u.int_in(d["billed_lbs"], 1, 100000)
        sku_w = u.int_in(d["master_lbs"], 1, 100000)
        px = u.int_in(d["rate_cents"], 1, 100000)
        if any(x is None for x in (car_w, sku_w, px)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            an = -n if neg else n
            q0, r0 = divmod(an, q)
            if r0 * 2 > q or (r0 * 2 == q and q0 % 2 == 1):
                q0 += 1
            return -q0 if neg else q0
        diff = car_w - sku_w
        claim = (diff * px) if diff > 0 else 0
        vbps = rhe(diff * 10000, sku_w)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_lbs": diff,
            "dispute_cents": claim,
            "variance_bps": vbps,
            "file_dispute": diff >= 1,
        }

    def fn_check_ap_gl_tie(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ap_v = u.int_in(d["vouchers_cents"], 0, 1000000000)
        gr_v = u.int_in(d["grni_cents"], 0, 1000000000)
        ctrl = u.int_in(d["gl_cents"], 0, 2000000000)
        if any(v is None for v in (ap_v, gr_v, ctrl)):
            return u.inv(tid, "bad_input")
        def tie_calc(a, b, c):
            s = a + b
            return s, s - c
        tot_sub, delta = tie_calc(ap_v, gr_v, ctrl)
        return {
            "task_id": tid,
            "status": "valid",
            "subledger_cents": tot_sub,
            "diff_cents": delta,
            "tied_out": tot_sub == ctrl,
        }

    CHECK_FNS = {
        "fin-ap-early-term-buyout-calc": fn_check_ap_buyout,
        "fin-ap-lease-cam-trueup-audit": fn_check_cam_trueup,
        "fin-ap-ledes-legal-bill-audit": fn_check_ledes_audit,
        "fin-ap-ltl-reweigh-nmfc-dispute": fn_check_ltl_reweigh,
        "fin-ap-subledger-gl-tieout": fn_check_ap_gl_tie,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_tne_vat_split(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["gross_cents"], 1, 100000000)
        rate = u.int_in(d["vat_bps"], 0, 3000)
        elig = u.int_in(d["reclaim_bps"], 0, 10000)
        if any(v is None for v in (tot, rate, elig)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        v_amt = rhe(tot * rate, 10000 + rate)
        rec = rhe(v_amt * elig, 10000)
        nrec = v_amt - rec
        exp = tot - rec
        return {
            "task_id": tid,
            "status": "valid",
            "vat_cents": v_amt,
            "reclaim_cents": rec,
            "nonrec_cents": nrec,
            "net_exp_cents": exp,
        }

    def fn_check_sla_penalty(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        inv = u.int_in(d["inv_cents"], 1, 1000000000)
        act = u.int_in(d["otif_bps"], 0, 10000)
        tgt = u.int_in(d["sla_bps"], 5000, 10000)
        if any(x is None for x in (inv, act, tgt)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tgt - act if tgt > act else 0
        if gap == 0:
            tier = 0
        elif gap < 501:
            tier = 200
        else:
            tier = 500
        pen = rhe(inv * tier, 10000)
        rem = inv - pen
        return {
            "task_id": tid,
            "status": "valid",
            "shortfall_bps": gap,
            "deduct_cents": pen,
            "net_pay_cents": rem,
            "penalty_hit": pen >= 1,
        }

    def fn_check_vmi_replen(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cur = u.int_in(d["on_hand"], 0, 100000)
        cap = u.int_in(d["max_qty"], 1, 100000)
        px = u.int_in(d["unit_cents"], 1, 1000000)
        if any(v is None for v in (cur, cap, px)) or cur > cap:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        add_q = cap - cur
        amt = add_q * px
        fbps = rhe(cur * 10000, cap)
        return {
            "task_id": tid,
            "status": "valid",
            "order_qty": add_q,
            "bill_cents": amt,
            "fill_bps": fbps,
            "needs_refill": add_q >= 1,
        }

    def fn_check_ach_nsf_fee(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cnt = u.int_in(d["ret_cnt"], 1, 5000)
        ask = u.int_in(d["req_fee"], 0, 50000)
        lim = u.int_in(d["cap_fee"], 0, 50000)
        if any(x is None for x in (cnt, ask, lim)):
            return u.inv(tid, "bad_input")
        def cap_fee(a, b):
            if a > b:
                return b, True
            return a, False
        unit_f, was_cap = cap_fee(ask, lim)
        return {
            "task_id": tid,
            "status": "valid",
            "allowed_fee_cents": unit_f,
            "total_fee_cents": cnt * unit_f,
            "fee_capped": was_cap,
        }

    def fn_check_prepay_disc_je(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        mo = u.int_in(d["monthly_cents"], 1, 100000000)
        off = u.int_in(d["disc_bps"], 0, 5000)
        if any(v is None for v in (mo, off)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gross = mo * 12
        cut = rhe(gross * off, 10000)
        net = gross - cut
        m_rev = rhe(net, 12)
        return {
            "task_id": tid,
            "status": "valid",
            "list_annual_cents": gross,
            "disc_cents": cut,
            "cash_cents": net,
            "monthly_recog_cents": m_rev,
        }

    CHECK_FNS = {
        "fin-ap-tne-vat-reclaim-split": fn_check_tne_vat_split,
        "fin-ap-vendor-sla-penalty-memo": fn_check_sla_penalty,
        "fin-ap-vmi-bin-replenish-bill": fn_check_vmi_replen,
        "fin-ar-ach-r01-r09-retry-fee": fn_check_ach_nsf_fee,
        "fin-ar-annual-prepay-discount-je": fn_check_prepay_disc_je,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_bad_debt_tax(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        wo = u.int_in(d["writeoff_cents"], 1, 1000000000)
        rate = u.int_in(d["tax_bps"], 0, 2000)
        alw = u.int_in(d["allow_bps"], 0, 10000)
        if any(v is None for v in (wo, rate, alw)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        paid = rhe(wo * rate, 10000 + rate)
        rec = rhe(paid * alw, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_paid_cents": paid,
            "recovery_cents": rec,
            "has_recovery": rec >= 1,
        }

    def fn_check_aro_accrete(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        beg = u.int_in(d["open_cents"], 1, 10000000000)
        car = u.int_in(d["rate_bps"], 1, 3000)
        mos = u.int_in(d["months_cnt"], 1, 12)
        if any(x is None for x in (beg, car, mos)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        yr_a = rhe(beg * car, 10000)
        p_a = rhe(yr_a * mos, 12)
        end = beg + p_a
        return {
            "task_id": tid,
            "status": "valid",
            "annual_accrete_cents": yr_a,
            "period_accrete_cents": p_a,
            "aro_close_cents": end,
        }

    def fn_check_asc740_etr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ebt = u.int_in(d["pretax_cents"], 1, 10000000000)
        m1 = u.int_in(d["perm_cents"], -1000000000, 1000000000)
        rate = u.int_in(d["stat_bps"], 1, 5000)
        if any(v is None for v in (ebt, m1, rate)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            an = -n if neg else n
            q0, r0 = divmod(an, q)
            if r0 * 2 > q or (r0 * 2 == q and q0 % 2 == 1):
                q0 += 1
            return -q0 if neg else q0
        taxable = ebt + m1
        tax_exp = rhe(taxable * rate, 10000)
        eff_bps = rhe(tax_exp * 10000, ebt)
        return {
            "task_id": tid,
            "status": "valid",
            "tax_base_cents": taxable,
            "prov_cents": tax_exp,
            "etr_bps": eff_bps,
            "etr_above_stat": eff_bps > rate,
        }

    def fn_check_tb_leadsheet(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        beg = u.int_in(d["unadj_cents"], -10000000000, 10000000000)
        deb = u.int_in(d["dr_cents"], 0, 10000000000)
        crd = u.int_in(d["cr_cents"], 0, 10000000000)
        if any(x is None for x in (beg, deb, crd)):
            return u.inv(tid, "bad_input")
        def roll(b, dr_v, cr_v):
            dlt = dr_v - cr_v
            return dlt, b + dlt
        delta, fin = roll(beg, deb, crd)
        return {
            "task_id": tid,
            "status": "valid",
            "net_aje_cents": delta,
            "adj_bal_cents": fin,
            "has_aje": deb != crd,
        }

    def fn_check_ap_clearing(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pulls = u.int_in(d["ach_cents"], 0, 10000000000)
        voids = u.int_in(d["void_cents"], 0, 10000000000)
        bills = u.int_in(d["cleared_cents"], 0, 10000000000)
        if any(v is None for v in (pulls, voids, bills)) or voids > pulls:
            return u.inv(tid, "bad_input")
        def calc_clr(p, v, b):
            nf = p - v
            return nf, nf - b
        net_f, rem = calc_clr(pulls, voids, bills)
        return {
            "task_id": tid,
            "status": "valid",
            "net_funding_cents": net_f,
            "clearing_bal_cents": rem,
            "clearing_zero": net_f == bills,
        }

    CHECK_FNS = {
        "fin-ar-bad-debt-sales-tax-rec": fn_check_bad_debt_tax,
        "fin-gl-aro-asc410-accretion": fn_check_aro_accrete,
        "fin-gl-asc740-tax-prov-etr": fn_check_asc740_etr,
        "fin-gl-audit-tb-leadsheet-map": fn_check_tb_leadsheet,
        "fin-gl-bill-ramp-ap-clearing": fn_check_ap_clearing,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_tax_cred_rev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ask = u.int_in(d["claimed_cents"], 1, 1000000000)
        ok = u.int_in(d["allowed_cents"], 0, 1000000000)
        gaps = u.int_in(d["doc_gaps"], 0, 5000)
        if any(v is None for v in (ask, ok, gaps)) or ok > ask:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        cut = ask - ok
        bps = rhe(ok * 10000, ask)
        return {
            "task_id": tid,
            "status": "valid",
            "disallowed_cents": cut,
            "allowed_bps": bps,
            "return_clean": (cut == 0) and (gaps == 0),
        }

    def fn_check_tax_audit_scope(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["returns_cnt"], 1, 100000)
        rsk = u.int_in(d["high_risk"], 0, 100000)
        fld = u.int_in(d["onsite_audits"], 0, 100000)
        if any(x is None for x in (tot, rsk, fld)) or rsk > tot or fld > rsk:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        ofc = rsk - fld
        bps = rhe(rsk * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "desk_audits": ofc,
            "risk_bps": bps,
            "needs_field": fld >= 1,
        }

    def fn_check_tax_data_entry(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["forms_cnt"], 1, 100000)
        keyed = u.int_in(d["entered_cnt"], 0, 100000)
        errs = u.int_in(d["err_items"], 0, 100000)
        if any(v is None for v in (tot, keyed, errs)) or keyed > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - keyed
        bps = rhe(keyed * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_forms": rem,
            "done_bps": bps,
            "batch_clean": (rem == 0) and (errs == 0),
        }

    def fn_check_acct_meth_exam(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["ledgers"], 1, 5000)
        ok = u.int_in(d["gaap_ok"], 0, 5000)
        exc = u.int_in(d["exceptions"], 0, 5000)
        if any(x is None for x in (tot, ok, exc)) or ok > tot or exc > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        bad = tot - ok
        bps = rhe(ok * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "non_gaap": bad,
            "gaap_bps": bps,
            "opinion_clean": (bad == 0) and (exc == 0),
        }

    def fn_check_tax_tin_verify(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["forms_cnt"], 1, 100000)
        ok = u.int_in(d["tin_ok"], 0, 100000)
        bad_n = u.int_in(d["name_mism"], 0, 100000)
        if any(v is None for v in (tot, ok, bad_n)) or ok > tot or bad_n > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - ok
        bps = rhe(ok * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_tin": gap,
            "tin_bps": bps,
            "forms_clear": (gap == 0) and (bad_n == 0),
        }

    CHECK_FNS = {
        "onet-5296-review-filed-tax-returns-whether": fn_check_tax_cred_rev,
        "onet-5297-review-selected-tax-returns-nature": fn_check_tax_audit_scope,
        "onet-5298-enter-tax-return-computers-processing": fn_check_tax_data_entry,
        "onet-5299-examine-accounting-records-whether-accounting": fn_check_acct_meth_exam,
        "onet-5302-check-tax-forms-verify-names": fn_check_tax_tin_verify,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Cancelled vendor contract + remaining term months + buyout % to exit accrual": "fin-ap-early-term-buyout-calc",
  "Landlord annual NNN CAM reconciliation vs lease pro-rata % & cap to audit JSON": "fin-ap-lease-cam-trueup-audit",
  "Law firm LEDES 1998B billing file + engagement rates to UTBMS & cap audit": "fin-ap-ledes-legal-bill-audit",
  "Carrier LTL reweigh/reclass invoice vs master SKU weights to dispute JSON": "fin-ap-ltl-reweigh-nmfc-dispute",
  "Unpaid vendor vouchers & GRNI vs GL 2000 payables control reconciliation": "fin-ap-subledger-gl-tieout",
  "EU/UK employee T&E receipt ledger to reclaimable VAT vs non-recoverable split": "fin-ap-tne-vat-reclaim-split",
  "Supplier OTIF/defect scorecard + SLA penalty tiers to AP deduction memo JSON": "fin-ap-vendor-sla-penalty-memo",
  "Vendor-Managed Inventory (VMI) bin scans + contract min/max to AP bill": "fin-ap-vmi-bin-replenish-bill",
  "NACHA ACH return codes (R01/R09) + state fee caps to retry & NSF fee ledger": "fin-ar-ach-r01-r09-retry-fee",
  "Annual vs monthly quote + upfront pay discount % to cash & deferred rev JE": "fin-ar-annual-prepay-discount-je",
  "Written-off taxed customer invoices + state bad-debt tax rules to tax recovery": "fin-ar-bad-debt-sales-tax-rec",
  "Site decommissioning cost + credit-adjusted rate to ARO PV & accretion JE": "fin-gl-aro-asc410-accretion",
  "Pretax GAAP income + perm/temp M-1 diffs + rates to ASC 740 provision & ETR": "fin-gl-asc740-tax-prov-etr",
  "Unadjusted TB + audit grouping map + PBC/AJE entries to audit lead sheets": "fin-gl-audit-tb-leadsheet-map",
  "Bill.com/Ramp AP clearing account vs ACH pulls & voided-check credits tie": "fin-gl-bill-ramp-ap-clearing",
  "Review filed tax returns to determine whether claimed tax credits and deductions are allowed by law": "onet-5296-review-filed-tax-returns-whether",
  "Review selected tax returns to determine the nature and extent of audits to be performed on them": "onet-5297-review-selected-tax-returns-nature",
  "Enter tax return information into computers for processing": "onet-5298-enter-tax-return-computers-processing",
  "Examine accounting systems and records to determine whether accounting methods used were appropriate and": "onet-5299-examine-accounting-records-whether-accounting",
  "Check tax forms to verify that names and taxpayer identification numbers are correct": "onet-5302-check-tax-forms-verify-names"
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
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
