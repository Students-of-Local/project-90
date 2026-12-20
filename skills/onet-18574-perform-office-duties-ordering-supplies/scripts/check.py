#!/usr/bin/env python3
"""Clean-room independent verifier for onet-18574-perform-office-duties-ordering-supplies."""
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
  "onet-18574-perform-office-duties-ordering-supplies": "onet-18574-perform-office-duties-ordering-supplies",
  "onet-18578-process-payroll": "onet-18578-process-payroll",
  "onet-18780-prepare-distribute-invoices-bill-clients": "onet-18780-prepare-distribute-invoices-bill-clients",
  "onet-18940-maintain-update-records-client-account": "onet-18940-maintain-update-records-client-account",
  "onet-20002-conduct-environmental-audits-logistics-storage": "onet-20002-conduct-environmental-audits-logistics-storage",
  "onet-20003-create-models-scenarios-predict-impact": "onet-20003-create-models-scenarios-predict-impact",
  "onet-20014-enter-carbon-output-environmental-impact": "onet-20014-enter-carbon-output-environmental-impact",
  "onet-20183-review-clients-accounts-plans-regularly": "onet-20183-review-clients-accounts-plans-regularly",
  "onet-20285-perform-payroll-functions-maintaining-timekeeping": "onet-20285-perform-payroll-functions-maintaining-timekeeping",
  "onet-20286-collect-deposit-money-accounts-disburse": "onet-20286-collect-deposit-money-accounts-disburse",
  "onet-20435-perform-office-duties-telemarketing-customer": "onet-20435-perform-office-duties-telemarketing-customer",
  "onet-20622-document-security-transactions-purchases-sales": "onet-20622-document-security-transactions-purchases-sales",
  "onet-20631-complete-financial-processing-accounts-payable": "onet-20631-complete-financial-processing-accounts-payable",
  "onet-20901-balance-cash-payroll-accounts": "onet-20901-balance-cash-payroll-accounts",
  "onet-21165-schedule-appointments-clients": "onet-21165-schedule-appointments-clients",
  "onet-21484-conduct-security-audits-identify-potential": "onet-21484-conduct-security-audits-identify-potential",
  "onet-21505-prepare-detailed-reports-audit-findings": "onet-21505-prepare-detailed-reports-audit-findings",
  "onet-21506-report-management-about-asset-utilization": "onet-21506-report-management-about-asset-utilization",
  "onet-21507-collect-analyze-data-detect-deficient": "onet-21507-collect-analyze-data-detect-deficient",
  "onet-21511-examine-evaluate-financial-recommending-controls": "onet-21511-examine-evaluate-financial-recommending-controls"
}
REQ_FIELDS = {
  "onet-18574-perform-office-duties-ordering-supplies": [
    "on_hand",
    "par_qty",
    "pack_sz",
    "unit_cents"
  ],
  "onet-18578-process-payroll": [
    "reg_hrs",
    "ot_hrs",
    "rate_cents",
    "tax_bps"
  ],
  "onet-18780-prepare-distribute-invoices-bill-clients": [
    "items_cents",
    "disc_bps",
    "tax_bps"
  ],
  "onet-18940-maintain-update-records-client-account": [
    "open_cents",
    "debits",
    "credits",
    "limit_cents"
  ],
  "onet-20002-conduct-environmental-audits-logistics-storage": [
    "trips",
    "liters_trip",
    "ef_g_l",
    "cap_kg"
  ],
  "onet-20003-create-models-scenarios-predict-impact": [
    "base_rev",
    "vol_bps",
    "price_bps",
    "fixed_cost"
  ],
  "onet-20014-enter-carbon-output-environmental-impact": [
    "scope1_kg",
    "scope2_kg",
    "offset_kg",
    "target_kg"
  ],
  "onet-20183-review-clients-accounts-plans-regularly": [
    "eq_cents",
    "bond_cents",
    "tgt_eq_bps",
    "band_bps"
  ],
  "onet-20285-perform-payroll-functions-maintaining-timekeeping": [
    "daily_min",
    "std_min",
    "rate_cents"
  ],
  "onet-20286-collect-deposit-money-accounts-disburse": [
    "open_cash",
    "deposits",
    "bills",
    "min_cash"
  ],
  "onet-20435-perform-office-duties-telemarketing-customer": [
    "calls",
    "resolved",
    "avg_sec",
    "sla_bps"
  ],
  "onet-20622-document-security-transactions-purchases-sales": [
    "shares",
    "buy_cents",
    "sell_cents",
    "fee_cents"
  ],
  "onet-20631-complete-financial-processing-accounts-payable": [
    "inv_cents",
    "early_bps",
    "paid_early"
  ],
  "onet-20901-balance-cash-payroll-accounts": [
    "book_cents",
    "bank_cents",
    "out_chk",
    "in_transit"
  ],
  "onet-21165-schedule-appointments-clients": [
    "slot_min",
    "buf_min",
    "work_min",
    "clients"
  ],
  "onet-21484-conduct-security-audits-identify-potential": [
    "checks",
    "passed",
    "crit_fail"
  ],
  "onet-21505-prepare-detailed-reports-audit-findings": [
    "high_cnt",
    "med_cnt",
    "low_cnt",
    "max_score"
  ],
  "onet-21506-report-management-about-asset-utilization": [
    "used_hrs",
    "avail_hrs",
    "min_bps"
  ],
  "onet-21507-collect-analyze-data-detect-deficient": [
    "tx_cents",
    "cap_cents"
  ],
  "onet-21511-examine-evaluate-financial-recommending-controls": [
    "controls",
    "auto_cnt",
    "tested",
    "pass_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-18574-perform-office-duties-ordering-supplies": [
    "on_hand",
    "pack_sz",
    "par_qty",
    "unit_cents"
  ],
  "onet-18578-process-payroll": [
    "ot_hrs",
    "rate_cents",
    "reg_hrs",
    "tax_bps"
  ],
  "onet-18780-prepare-distribute-invoices-bill-clients": [
    "disc_bps",
    "items_cents",
    "tax_bps"
  ],
  "onet-18940-maintain-update-records-client-account": [
    "credits",
    "debits",
    "limit_cents",
    "open_cents"
  ],
  "onet-20002-conduct-environmental-audits-logistics-storage": [
    "cap_kg",
    "ef_g_l",
    "liters_trip",
    "trips"
  ],
  "onet-20003-create-models-scenarios-predict-impact": [
    "base_rev",
    "fixed_cost",
    "price_bps",
    "vol_bps"
  ],
  "onet-20014-enter-carbon-output-environmental-impact": [
    "offset_kg",
    "scope1_kg",
    "scope2_kg",
    "target_kg"
  ],
  "onet-20183-review-clients-accounts-plans-regularly": [
    "band_bps",
    "bond_cents",
    "eq_cents",
    "tgt_eq_bps"
  ],
  "onet-20285-perform-payroll-functions-maintaining-timekeeping": [
    "daily_min",
    "rate_cents",
    "std_min"
  ],
  "onet-20286-collect-deposit-money-accounts-disburse": [
    "bills",
    "deposits",
    "min_cash",
    "open_cash"
  ],
  "onet-20435-perform-office-duties-telemarketing-customer": [
    "avg_sec",
    "calls",
    "resolved",
    "sla_bps"
  ],
  "onet-20622-document-security-transactions-purchases-sales": [
    "buy_cents",
    "fee_cents",
    "sell_cents",
    "shares"
  ],
  "onet-20631-complete-financial-processing-accounts-payable": [
    "early_bps",
    "inv_cents",
    "paid_early"
  ],
  "onet-20901-balance-cash-payroll-accounts": [
    "bank_cents",
    "book_cents",
    "in_transit",
    "out_chk"
  ],
  "onet-21165-schedule-appointments-clients": [
    "buf_min",
    "clients",
    "slot_min",
    "work_min"
  ],
  "onet-21484-conduct-security-audits-identify-potential": [
    "checks",
    "crit_fail",
    "passed"
  ],
  "onet-21505-prepare-detailed-reports-audit-findings": [
    "high_cnt",
    "low_cnt",
    "max_score",
    "med_cnt"
  ],
  "onet-21506-report-management-about-asset-utilization": [
    "avail_hrs",
    "min_bps",
    "used_hrs"
  ],
  "onet-21507-collect-analyze-data-detect-deficient": [
    "cap_cents",
    "tx_cents"
  ],
  "onet-21511-examine-evaluate-financial-recommending-controls": [
    "auto_cnt",
    "controls",
    "pass_cnt",
    "tested"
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

    def fn_check_osup(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["on_hand"], 0, 10**6)
        p = u.int_in(d["par_qty"], 1, 10**6)
        s = u.int_in(d["pack_sz"], 1, 10000)
        c = u.int_in(d["unit_cents"], 1, 10**7)
        if any(x is None for x in (h, p, s, c)):
            return u.inv(tid, "bad_input")
        need = p - h if p > h else 0
        q, rem = divmod(need, s)
        num_packs = q + (1 if rem else 0)
        qty = num_packs * s
        return {
            "task_id": tid,
            "status": "valid",
            "shortfall": need,
            "packs": num_packs,
            "order_qty": qty,
            "order_cents": qty * c,
        }

    def fn_check_pproc(tid, d, u):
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
        r = u.int_in(d["reg_hrs"], 0, 168)
        o = u.int_in(d["ot_hrs"], 0, 100)
        rt = u.int_in(d["rate_cents"], 1, 10**7)
        tx = u.int_in(d["tax_bps"], 0, 6000)
        if any(v is None for v in (r, o, rt, tx)):
            return u.inv(tid, "bad_input")
        base = r * rt
        extra = rhe(o * rt * 3, 2)
        tot = base + extra
        withheld = rhe(tot * tx, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_cents": tot,
            "tax_cents": withheld,
            "net_cents": tot - withheld,
        }

    def fn_check_idist(tid, d, u):
        def half_even(n, q):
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
        seq = d["items_cents"]
        disc_b = u.int_in(d["disc_bps"], 0, 5000)
        tax_b = u.int_in(d["tax_bps"], 0, 3000)
        if disc_b is None or tax_b is None or type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        acc = 0
        for elem in seq:
            v = u.int_in(elem, 0, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            acc += v
        off = half_even(acc * disc_b, 10000)
        after = acc - off
        tx = half_even(after * tax_b, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal": acc,
            "discount": off,
            "tax": tx,
            "total": after + tx,
        }

    def fn_check_aupd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        bal = u.int_in(d["open_cents"], -10**11, 10**11)
        cap = u.int_in(d["limit_cents"], 0, 10**11)
        dlist = d["debits"]
        clist = d["credits"]
        if bal is None or cap is None or type(dlist) is not list or type(clist) is not list:
            return u.inv(tid, "bad_input")
        if len(dlist) > 200 or len(clist) > 200:
            return u.inv(tid, "bad_input")
        for item in dlist:
            v = u.int_in(item, 0, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            bal += v
        for item in clist:
            v = u.int_in(item, 0, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            bal -= v
        return {
            "task_id": tid,
            "status": "valid",
            "close_cents": bal,
            "headroom": cap - bal,
            "over_limit": bal > cap,
        }

    def fn_check_eaud(tid, d, u):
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
        n_tr = u.int_in(d["trips"], 1, 10**6)
        per = u.int_in(d["liters_trip"], 1, 10**5)
        fac = u.int_in(d["ef_g_l"], 1, 10000)
        lim = u.int_in(d["cap_kg"], 1, 10**9)
        if any(x is None for x in (n_tr, per, fac, lim)):
            return u.inv(tid, "bad_input")
        liters = n_tr * per
        kg = rhe(liters * fac, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "fuel_liters": liters,
            "co2_kg": kg,
            "compliant": kg <= lim,
        }

    CHECK_FNS = {
        "onet-18574-perform-office-duties-ordering-supplies": fn_check_osup,
        "onet-18578-process-payroll": fn_check_pproc,
        "onet-18780-prepare-distribute-invoices-bill-clients": fn_check_idist,
        "onet-18940-maintain-update-records-client-account": fn_check_aupd,
        "onet-20002-conduct-environmental-audits-logistics-storage": fn_check_eaud,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_smod(tid, d, u):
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
        rev = u.int_in(d["base_rev"], 1, 10**11)
        v = u.int_in(d["vol_bps"], -5000, 10000)
        p = u.int_in(d["price_bps"], -5000, 10000)
        cost = u.int_in(d["fixed_cost"], 0, 10**11)
        if any(x is None for x in (rev, v, p, cost)):
            return u.inv(tid, "bad_input")
        step1 = rhe(rev * (10000 + v), 10000)
        step2 = rhe(step1 * (10000 + p), 10000)
        net = step2 - cost
        return {
            "task_id": tid,
            "status": "valid",
            "proj_rev": step2,
            "net_margin": net,
            "profitable": net > 0,
        }

    def fn_check_clog(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["scope1_kg"], 0, 10**9)
        b = u.int_in(d["scope2_kg"], 0, 10**9)
        c = u.int_in(d["offset_kg"], 0, 10**9)
        t = u.int_in(d["target_kg"], 0, 10**9)
        if any(v is None for v in (a, b, c, t)):
            return u.inv(tid, "bad_input")
        tot = a + b
        rem = tot - c if tot > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "gross_kg": tot,
            "net_kg": rem,
            "meets_target": rem <= t,
        }

    def fn_check_prev(tid, d, u):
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
        e = u.int_in(d["eq_cents"], 0, 10**12)
        b = u.int_in(d["bond_cents"], 0, 10**12)
        t = u.int_in(d["tgt_eq_bps"], 0, 10000)
        tol = u.int_in(d["band_bps"], 0, 5000)
        if any(v is None for v in (e, b, t, tol)) or e + b <= 0:
            return u.inv(tid, "bad_input")
        nav = e + b
        wt = he(e * 10000, nav)
        delta = wt - t
        need_rb = delta > tol or delta < -tol
        return {
            "task_id": tid,
            "status": "valid",
            "total_cents": nav,
            "eq_bps": wt,
            "drift_bps": delta,
            "rebalance": need_rb,
        }

    def fn_check_tpay(tid, d, u):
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
        days = d["daily_min"]
        cap = u.int_in(d["std_min"], 60, 1440)
        rate = u.int_in(d["rate_cents"], 1, 10**7)
        if cap is None or rate is None or type(days) is not list or len(days) < 1 or len(days) > 31:
            return u.inv(tid, "bad_input")
        r_tot = 0
        o_tot = 0
        for item in days:
            m = u.int_in(item, 0, 1440)
            if m is None:
                return u.inv(tid, "bad_input")
            r_part = cap if m > cap else m
            o_part = m - r_part
            r_tot += r_part
            o_tot += o_part
        wages = rhe((2 * r_tot + 3 * o_tot) * rate, 120)
        return {
            "task_id": tid,
            "status": "valid",
            "reg_min": r_tot,
            "ot_min": o_tot,
            "pay_cents": wages,
        }

    def fn_check_cdisb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        start = u.int_in(d["open_cash"], 0, 10**12)
        floor = u.int_in(d["min_cash"], 0, 10**12)
        ins = d["deposits"]
        outs = d["bills"]
        if start is None or floor is None or type(ins) is not list or type(outs) is not list:
            return u.inv(tid, "bad_input")
        if len(ins) > 200 or len(outs) > 200:
            return u.inv(tid, "bad_input")
        s_in = []
        for item in ins:
            v = u.int_in(item, 0, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            s_in.append(v)
        s_out = []
        for item in outs:
            v = u.int_in(item, 0, 10**10)
            if v is None:
                return u.inv(tid, "bad_input")
            s_out.append(v)
        ti = sum(s_in)
        to = sum(s_out)
        close = start + ti - to
        return {
            "task_id": tid,
            "status": "valid",
            "inflow": ti,
            "outflow": to,
            "end_cash": close,
            "below_min": close < floor,
        }

    CHECK_FNS = {
        "onet-20003-create-models-scenarios-predict-impact": fn_check_smod,
        "onet-20014-enter-carbon-output-environmental-impact": fn_check_clog,
        "onet-20183-review-clients-accounts-plans-regularly": fn_check_prev,
        "onet-20285-perform-payroll-functions-maintaining-timekeeping": fn_check_tpay,
        "onet-20286-collect-deposit-money-accounts-disburse": fn_check_cdisb,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_ilog(tid, d, u):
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
        c = u.int_in(d["calls"], 1, 10**6)
        r = u.int_in(d["resolved"], 0, 10**6)
        s = u.int_in(d["avg_sec"], 1, 7200)
        g = u.int_in(d["sla_bps"], 0, 10000)
        if any(x is None for x in (c, r, s, g)) or r > c:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, c)
        q, rem = divmod(c * s, 60)
        mins = q + (1 if rem else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "res_bps": rate,
            "talk_min": mins,
            "sla_met": rate >= g,
        }

    def fn_check_stx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["shares"], 1, 10**7)
        b = u.int_in(d["buy_cents"], 1, 10**8)
        s = u.int_in(d["sell_cents"], 1, 10**8)
        f = u.int_in(d["fee_cents"], 0, 10**7)
        if any(v is None for v in (n, b, s, f)):
            return u.inv(tid, "bad_input")
        cb = n * b + f
        pr = n * s - f
        pnl = (s - b) * n - 2 * f
        return {
            "task_id": tid,
            "status": "valid",
            "cost_basis": cb,
            "proceeds": pr,
            "net_gain": pnl,
            "is_gain": pnl > 0,
        }

    def fn_check_apb(tid, d, u):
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
        amt = u.int_in(d["inv_cents"], 1, 10**11)
        bps = u.int_in(d["early_bps"], 0, 2000)
        flag = d["paid_early"]
        if amt is None or bps is None or type(flag) is not bool:
            return u.inv(tid, "bad_input")
        sav = he(amt * bps, 10000) if flag else 0
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cents": sav,
            "pay_cents": amt - sav,
        }

    def fn_check_cbal(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["book_cents"], -10**12, 10**12)
        b = u.int_in(d["bank_cents"], -10**12, 10**12)
        c = u.int_in(d["out_chk"], 0, 10**11)
        t = u.int_in(d["in_transit"], 0, 10**11)
        if any(x is None for x in (a, b, c, t)):
            return u.inv(tid, "bad_input")
        recon = b - c + t
        gap = recon - a
        return {
            "task_id": tid,
            "status": "valid",
            "adj_bank": recon,
            "diff_cents": gap,
            "balanced": gap == 0,
        }

    def fn_check_asch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["slot_min"], 5, 240)
        b = u.int_in(d["buf_min"], 0, 60)
        w = u.int_in(d["work_min"], 30, 1440)
        c = u.int_in(d["clients"], 0, 500)
        if any(v is None for v in (s, b, w, c)):
            return u.inv(tid, "bad_input")
        # Count slots iteratively: first takes s, each subsequent takes s + b
        slots = 0
        used = 0
        while True:
            step = s if slots == 0 else s + b
            if used + step <= w:
                used += step
                slots += 1
            else:
                break
        fit = c if c <= slots else slots
        wait = c - fit
        return {
            "task_id": tid,
            "status": "valid",
            "capacity": slots,
            "booked": fit,
            "overflow": wait,
        }

    CHECK_FNS = {
        "onet-20435-perform-office-duties-telemarketing-customer": fn_check_ilog,
        "onet-20622-document-security-transactions-purchases-sales": fn_check_stx,
        "onet-20631-complete-financial-processing-accounts-payable": fn_check_apb,
        "onet-20901-balance-cash-payroll-accounts": fn_check_cbal,
        "onet-21165-schedule-appointments-clients": fn_check_asch,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_saud(tid, d, u):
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
        tot = u.int_in(d["checks"], 1, 10000)
        ok = u.int_in(d["passed"], 0, 10000)
        crit = u.int_in(d["crit_fail"], 0, 10000)
        if any(v is None for v in (tot, ok, crit)) or ok > tot or crit > tot - ok:
            return u.inv(tid, "bad_input")
        bad = tot - ok
        bps = rhe(ok * 10000, tot)
        passed = (crit == 0) and (bps >= 9000)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": bad,
            "score_bps": bps,
            "audit_pass": passed,
        }

    def fn_check_arpt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["high_cnt"], 0, 1000)
        m = u.int_in(d["med_cnt"], 0, 1000)
        l = u.int_in(d["low_cnt"], 0, 1000)
        cap = u.int_in(d["max_score"], 0, 100000)
        if any(x is None for x in (h, m, l, cap)):
            return u.inv(tid, "bad_input")
        cnt = h + m + l
        pts = 5 * h + 3 * m + 1 * l
        flag = True if (h >= 1 or pts > cap) else False
        return {
            "task_id": tid,
            "status": "valid",
            "findings": cnt,
            "risk_score": pts,
            "escalate": flag,
        }

    def fn_check_autl(tid, d, u):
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
        u_h = u.int_in(d["used_hrs"], 0, 10**6)
        a_h = u.int_in(d["avail_hrs"], 1, 10**6)
        floor = u.int_in(d["min_bps"], 0, 10000)
        if any(v is None for v in (u_h, a_h, floor)) or u_h > a_h:
            return u.inv(tid, "bad_input")
        ratio = he(u_h * 10000, a_h)
        return {
            "task_id": tid,
            "status": "valid",
            "idle_hrs": a_h - u_h,
            "util_bps": ratio,
            "underused": ratio < floor,
        }

    def fn_check_cchk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        seq = d["tx_cents"]
        lim = u.int_in(d["cap_cents"], 1, 10**11)
        if lim is None or type(seq) is not list or len(seq) < 1 or len(seq) > 200:
            return u.inv(tid, "bad_input")
        n_bad = 0
        s_bad = 0
        for item in seq:
            v = u.int_in(item, 0, 10**11)
            if v is None:
                return u.inv(tid, "bad_input")
            if v > lim:
                n_bad += 1
                s_bad += v
        return {
            "task_id": tid,
            "status": "valid",
            "tx_count": len(seq),
            "flagged": n_bad,
            "flagged_sum": s_bad,
            "clean": n_bad == 0,
        }

    def fn_check_sevl(tid, d, u):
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
        c = u.int_in(d["controls"], 1, 10000)
        a = u.int_in(d["auto_cnt"], 0, 10000)
        t = u.int_in(d["tested"], 1, 10000)
        p = u.int_in(d["pass_cnt"], 0, 10000)
        if any(v is None for v in (c, a, t, p)) or a > c or t > c or p > t:
            return u.inv(tid, "bad_input")
        ab = rhe(a * 10000, c)
        eb = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "auto_bps": ab,
            "eff_bps": eb,
            "effective": eb >= 9500,
        }

    CHECK_FNS = {
        "onet-21484-conduct-security-audits-identify-potential": fn_check_saud,
        "onet-21505-prepare-detailed-reports-audit-findings": fn_check_arpt,
        "onet-21506-report-management-about-asset-utilization": fn_check_autl,
        "onet-21507-collect-analyze-data-detect-deficient": fn_check_cchk,
        "onet-21511-examine-evaluate-financial-recommending-controls": fn_check_sevl,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Perform general office duties": "onet-18574-perform-office-duties-ordering-supplies",
  "Process payroll information": "onet-18578-process-payroll",
  "Prepare and distribute invoices to bill clients or pay account expenses": "onet-18780-prepare-distribute-invoices-bill-clients",
  "Maintain or update records of client account activity": "onet-18940-maintain-update-records-client-account",
  "Conduct environmental audits for logistics activities, such as storage, distribution, or transportation": "onet-20002-conduct-environmental-audits-logistics-storage",
  "Create models or scenarios to predict the impact of changing circumstances": "onet-20003-create-models-scenarios-predict-impact",
  "Enter carbon-output or environmental-impact data into spreadsheets or environmental management or auditing": "onet-20014-enter-carbon-output-environmental-impact",
  "Review clients' accounts and plans regularly to determine whether life changes, economic changes": "onet-20183-review-clients-accounts-plans-regularly",
  "Perform payroll functions, such as maintaining timekeeping information and processing and submitting payroll": "onet-20285-perform-payroll-functions-maintaining-timekeeping",
  "Collect and deposit money into accounts, disburse funds from cash accounts to pay bills or invoices": "onet-20286-collect-deposit-money-accounts-disburse",
  "Perform office duties, such as telemarketing or customer service inquiries, maintaining staff records": "onet-20435-perform-office-duties-telemarketing-customer",
  "Document security transactions": "onet-20622-document-security-transactions-purchases-sales",
  "Complete general financial activities": "onet-20631-complete-financial-processing-accounts-payable",
  "Balance cash and payroll accounts": "onet-20901-balance-cash-payroll-accounts",
  "Schedule appointments with clients": "onet-21165-schedule-appointments-clients",
  "Conduct security audits to identify potential vulnerabilities related to physical security or staff safety": "onet-21484-conduct-security-audits-identify-potential",
  "Prepare detailed reports on audit findings": "onet-21505-prepare-detailed-reports-audit-findings",
  "Report to management about asset utilization and audit results": "onet-21506-report-management-about-asset-utilization",
  "Collect and analyze data to detect deficient controls, duplicated effort, extravagance, fraud": "onet-21507-collect-analyze-data-detect-deficient",
  "Examine and evaluate financial and information systems": "onet-21511-examine-evaluate-financial-recommending-controls"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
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
