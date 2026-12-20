#!/usr/bin/env python3
"""Deterministic renderer for onet-18574-perform-office-duties-ordering-supplies."""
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

    def fn_render_osup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oh = u.int_in(d["on_hand"], 0, 10**6)
        pq = u.int_in(d["par_qty"], 1, 10**6)
        pk = u.int_in(d["pack_sz"], 1, 10000)
        uc = u.int_in(d["unit_cents"], 1, 10**7)
        if None in (oh, pq, pk, uc):
            return u.inv(tid, "bad_input")
        short = max(0, pq - oh)
        packs = (short + pk - 1) // pk if short > 0 else 0
        order_qty = packs * pk
        return {
            "task_id": tid,
            "status": "valid",
            "shortfall": short,
            "packs": packs,
            "order_qty": order_qty,
            "order_cents": order_qty * uc,
        }

    def fn_render_pproc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rh = u.int_in(d["reg_hrs"], 0, 168)
        oh = u.int_in(d["ot_hrs"], 0, 100)
        rc = u.int_in(d["rate_cents"], 1, 10**7)
        tb = u.int_in(d["tax_bps"], 0, 6000)
        if None in (rh, oh, rc, tb):
            return u.inv(tid, "bad_input")
        ot_pay = u.div_he(oh * rc * 3, 2)
        gross = rh * rc + ot_pay
        tax = u.div_he(gross * tb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_cents": gross,
            "tax_cents": tax,
            "net_cents": gross - tax,
        }

    def fn_render_idist(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        items = d["items_cents"]
        db = u.int_in(d["disc_bps"], 0, 5000)
        tb = u.int_in(d["tax_bps"], 0, 3000)
        if db is None or tb is None or not isinstance(items, list) or not (1 <= len(items) <= 200):
            return u.inv(tid, "bad_input")
        vals = []
        for x in items:
            xi = u.int_in(x, 0, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            vals.append(xi)
        sub = sum(vals)
        disc = u.div_he(sub * db, 10000)
        taxable = sub - disc
        tax = u.div_he(taxable * tb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "subtotal": sub,
            "discount": disc,
            "tax": tax,
            "total": taxable + tax,
        }

    def fn_render_aupd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["open_cents"], -10**11, 10**11)
        lim = u.int_in(d["limit_cents"], 0, 10**11)
        dbs = d["debits"]
        crs = d["credits"]
        if op is None or lim is None or not isinstance(dbs, list) or not isinstance(crs, list):
            return u.inv(tid, "bad_input")
        if len(dbs) > 200 or len(crs) > 200:
            return u.inv(tid, "bad_input")
        ds, cs = [], []
        for x in dbs:
            xi = u.int_in(x, 0, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            ds.append(xi)
        for x in crs:
            xi = u.int_in(x, 0, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            cs.append(xi)
        close = op + sum(ds) - sum(cs)
        return {
            "task_id": tid,
            "status": "valid",
            "close_cents": close,
            "headroom": lim - close,
            "over_limit": close > lim,
        }

    def fn_render_eaud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["trips"], 1, 10**6)
        lt = u.int_in(d["liters_trip"], 1, 10**5)
        ef = u.int_in(d["ef_g_l"], 1, 10000)
        cap = u.int_in(d["cap_kg"], 1, 10**9)
        if None in (tr, lt, ef, cap):
            return u.inv(tid, "bad_input")
        fuel = tr * lt
        co2_kg = u.div_he(fuel * ef, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "fuel_liters": fuel,
            "co2_kg": co2_kg,
            "compliant": co2_kg <= cap,
        }

    RENDER_FNS = {
        "onet-18574-perform-office-duties-ordering-supplies": fn_render_osup,
        "onet-18578-process-payroll": fn_render_pproc,
        "onet-18780-prepare-distribute-invoices-bill-clients": fn_render_idist,
        "onet-18940-maintain-update-records-client-account": fn_render_aupd,
        "onet-20002-conduct-environmental-audits-logistics-storage": fn_render_eaud,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_smod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        br = u.int_in(d["base_rev"], 1, 10**11)
        vb = u.int_in(d["vol_bps"], -5000, 10000)
        pb = u.int_in(d["price_bps"], -5000, 10000)
        fc = u.int_in(d["fixed_cost"], 0, 10**11)
        if None in (br, vb, pb, fc):
            return u.inv(tid, "bad_input")
        after_v = u.div_he(br * (10000 + vb), 10000)
        proj = u.div_he(after_v * (10000 + pb), 10000)
        margin = proj - fc
        return {
            "task_id": tid,
            "status": "valid",
            "proj_rev": proj,
            "net_margin": margin,
            "profitable": margin > 0,
        }

    def fn_render_clog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        s1 = u.int_in(d["scope1_kg"], 0, 10**9)
        s2 = u.int_in(d["scope2_kg"], 0, 10**9)
        off = u.int_in(d["offset_kg"], 0, 10**9)
        tgt = u.int_in(d["target_kg"], 0, 10**9)
        if None in (s1, s2, off, tgt):
            return u.inv(tid, "bad_input")
        gross = s1 + s2
        net = max(0, gross - off)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_kg": gross,
            "net_kg": net,
            "meets_target": net <= tgt,
        }

    def fn_render_prev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eq = u.int_in(d["eq_cents"], 0, 10**12)
        bd = u.int_in(d["bond_cents"], 0, 10**12)
        tg = u.int_in(d["tgt_eq_bps"], 0, 10000)
        bn = u.int_in(d["band_bps"], 0, 5000)
        if None in (eq, bd, tg, bn) or eq + bd == 0:
            return u.inv(tid, "bad_input")
        tot = eq + bd
        cur_bps = u.div_he(eq * 10000, tot)
        drift = cur_bps - tg
        return {
            "task_id": tid,
            "status": "valid",
            "total_cents": tot,
            "eq_bps": cur_bps,
            "drift_bps": drift,
            "rebalance": abs(drift) > bn,
        }

    def fn_render_tpay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dm = d["daily_min"]
        sm = u.int_in(d["std_min"], 60, 1440)
        rc = u.int_in(d["rate_cents"], 1, 10**7)
        if sm is None or rc is None or not isinstance(dm, list) or not (1 <= len(dm) <= 31):
            return u.inv(tid, "bad_input")
        reg_m = 0
        ot_m = 0
        for x in dm:
            xi = u.int_in(x, 0, 1440)
            if xi is None:
                return u.inv(tid, "bad_input")
            if xi > sm:
                reg_m += sm
                ot_m += xi - sm
            else:
                reg_m += xi
        pay = u.div_he((reg_m * 2 + ot_m * 3) * rc, 120)
        return {
            "task_id": tid,
            "status": "valid",
            "reg_min": reg_m,
            "ot_min": ot_m,
            "pay_cents": pay,
        }

    def fn_render_cdisb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["open_cash"], 0, 10**12)
        mc = u.int_in(d["min_cash"], 0, 10**12)
        deps = d["deposits"]
        bls = d["bills"]
        if oc is None or mc is None or not isinstance(deps, list) or not isinstance(bls, list):
            return u.inv(tid, "bad_input")
        if len(deps) > 200 or len(bls) > 200:
            return u.inv(tid, "bad_input")
        din, bout = 0, 0
        for x in deps:
            xi = u.int_in(x, 0, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            din += xi
        for x in bls:
            xi = u.int_in(x, 0, 10**10)
            if xi is None:
                return u.inv(tid, "bad_input")
            bout += xi
        end_c = oc + din - bout
        return {
            "task_id": tid,
            "status": "valid",
            "inflow": din,
            "outflow": bout,
            "end_cash": end_c,
            "below_min": end_c < mc,
        }

    RENDER_FNS = {
        "onet-20003-create-models-scenarios-predict-impact": fn_render_smod,
        "onet-20014-enter-carbon-output-environmental-impact": fn_render_clog,
        "onet-20183-review-clients-accounts-plans-regularly": fn_render_prev,
        "onet-20285-perform-payroll-functions-maintaining-timekeeping": fn_render_tpay,
        "onet-20286-collect-deposit-money-accounts-disburse": fn_render_cdisb,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_ilog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["calls"], 1, 10**6)
        rs = u.int_in(d["resolved"], 0, 10**6)
        av = u.int_in(d["avg_sec"], 1, 7200)
        sl = u.int_in(d["sla_bps"], 0, 10000)
        if None in (cl, rs, av, sl) or rs > cl:
            return u.inv(tid, "bad_input")
        res_bps = u.div_he(rs * 10000, cl)
        tot_min = (cl * av + 59) // 60
        return {
            "task_id": tid,
            "status": "valid",
            "res_bps": res_bps,
            "talk_min": tot_min,
            "sla_met": res_bps >= sl,
        }

    def fn_render_stx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shares"], 1, 10**7)
        bc = u.int_in(d["buy_cents"], 1, 10**8)
        sc = u.int_in(d["sell_cents"], 1, 10**8)
        fc = u.int_in(d["fee_cents"], 0, 10**7)
        if None in (sh, bc, sc, fc):
            return u.inv(tid, "bad_input")
        cost = sh * bc + fc
        proc = sh * sc - fc
        gain = proc - cost
        return {
            "task_id": tid,
            "status": "valid",
            "cost_basis": cost,
            "proceeds": proc,
            "net_gain": gain,
            "is_gain": gain > 0,
        }

    def fn_render_apb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        iv = u.int_in(d["inv_cents"], 1, 10**11)
        eb = u.int_in(d["early_bps"], 0, 2000)
        pe = d["paid_early"]
        if iv is None or eb is None or not isinstance(pe, bool):
            return u.inv(tid, "bad_input")
        disc = u.div_he(iv * eb, 10000) if pe else 0
        return {
            "task_id": tid,
            "status": "valid",
            "disc_cents": disc,
            "pay_cents": iv - disc,
        }

    def fn_render_cbal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["book_cents"], -10**12, 10**12)
        bn = u.int_in(d["bank_cents"], -10**12, 10**12)
        oc = u.int_in(d["out_chk"], 0, 10**11)
        tr = u.int_in(d["in_transit"], 0, 10**11)
        if None in (bk, bn, oc, tr):
            return u.inv(tid, "bad_input")
        adj_bank = bn + tr - oc
        diff = adj_bank - bk
        return {
            "task_id": tid,
            "status": "valid",
            "adj_bank": adj_bank,
            "diff_cents": diff,
            "balanced": diff == 0,
        }

    def fn_render_asch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["slot_min"], 5, 240)
        bf = u.int_in(d["buf_min"], 0, 60)
        wm = u.int_in(d["work_min"], 30, 1440)
        cl = u.int_in(d["clients"], 0, 500)
        if None in (sl, bf, wm, cl):
            return u.inv(tid, "bad_input")
        cap = (wm + bf) // (sl + bf)
        booked = min(cl, cap)
        overflow = max(0, cl - cap)
        return {
            "task_id": tid,
            "status": "valid",
            "capacity": cap,
            "booked": booked,
            "overflow": overflow,
        }

    RENDER_FNS = {
        "onet-20435-perform-office-duties-telemarketing-customer": fn_render_ilog,
        "onet-20622-document-security-transactions-purchases-sales": fn_render_stx,
        "onet-20631-complete-financial-processing-accounts-payable": fn_render_apb,
        "onet-20901-balance-cash-payroll-accounts": fn_render_cbal,
        "onet-21165-schedule-appointments-clients": fn_render_asch,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_saud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["checks"], 1, 10000)
        ps = u.int_in(d["passed"], 0, 10000)
        cf = u.int_in(d["crit_fail"], 0, 10000)
        if None in (ch, ps, cf) or ps > ch or cf > (ch - ps):
            return u.inv(tid, "bad_input")
        score = u.div_he(ps * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": ch - ps,
            "score_bps": score,
            "audit_pass": cf == 0 and score >= 9000,
        }

    def fn_render_arpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hi = u.int_in(d["high_cnt"], 0, 1000)
        md = u.int_in(d["med_cnt"], 0, 1000)
        lo = u.int_in(d["low_cnt"], 0, 1000)
        mx = u.int_in(d["max_score"], 0, 100000)
        if None in (hi, md, lo, mx):
            return u.inv(tid, "bad_input")
        risk = hi * 5 + md * 3 + lo
        return {
            "task_id": tid,
            "status": "valid",
            "findings": hi + md + lo,
            "risk_score": risk,
            "escalate": hi > 0 or risk > mx,
        }

    def fn_render_autl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        uh = u.int_in(d["used_hrs"], 0, 10**6)
        ah = u.int_in(d["avail_hrs"], 1, 10**6)
        mb = u.int_in(d["min_bps"], 0, 10000)
        if None in (uh, ah, mb) or uh > ah:
            return u.inv(tid, "bad_input")
        util = u.div_he(uh * 10000, ah)
        return {
            "task_id": tid,
            "status": "valid",
            "idle_hrs": ah - uh,
            "util_bps": util,
            "underused": util < mb,
        }

    def fn_render_cchk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        txs = d["tx_cents"]
        cap = u.int_in(d["cap_cents"], 1, 10**11)
        if cap is None or not isinstance(txs, list) or not (1 <= len(txs) <= 200):
            return u.inv(tid, "bad_input")
        vals = []
        for x in txs:
            xi = u.int_in(x, 0, 10**11)
            if xi is None:
                return u.inv(tid, "bad_input")
            vals.append(xi)
        over = [v for v in vals if v > cap]
        return {
            "task_id": tid,
            "status": "valid",
            "tx_count": len(vals),
            "flagged": len(over),
            "flagged_sum": sum(over),
            "clean": len(over) == 0,
        }

    def fn_render_sevl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["controls"], 1, 10000)
        au = u.int_in(d["auto_cnt"], 0, 10000)
        ts = u.int_in(d["tested"], 1, 10000)
        ps = u.int_in(d["pass_cnt"], 0, 10000)
        if None in (ct, au, ts, ps) or au > ct or ts > ct or ps > ts:
            return u.inv(tid, "bad_input")
        auto_bps = u.div_he(au * 10000, ct)
        eff_bps = u.div_he(ps * 10000, ts)
        return {
            "task_id": tid,
            "status": "valid",
            "auto_bps": auto_bps,
            "eff_bps": eff_bps,
            "effective": eff_bps >= 9500,
        }

    RENDER_FNS = {
        "onet-21484-conduct-security-audits-identify-potential": fn_render_saud,
        "onet-21505-prepare-detailed-reports-audit-findings": fn_render_arpt,
        "onet-21506-report-management-about-asset-utilization": fn_render_autl,
        "onet-21507-collect-analyze-data-detect-deficient": fn_render_cchk,
        "onet-21511-examine-evaluate-financial-recommending-controls": fn_render_sevl,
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
