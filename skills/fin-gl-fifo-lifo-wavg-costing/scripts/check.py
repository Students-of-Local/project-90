#!/usr/bin/env python3
"""Clean-room independent verifier for fin-gl-fifo-lifo-wavg-costing."""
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
  "fin-gl-fifo-lifo-wavg-costing": "fin-gl-fifo-lifo-wavg-costing",
  "fin-gl-flux-materiality-thresh": "fin-gl-flux-materiality-thresh",
  "fin-gl-ibnr-lag-triangle-accrual": "fin-gl-ibnr-lag-triangle-accrual",
  "fin-gl-indirect-cashflow-bridge": "fin-gl-indirect-cashflow-bridge",
  "fin-gl-interco-due-to-from-elim": "fin-gl-interco-due-to-from-elim",
  "fin-gl-square-pos-tip-gift-je": "fin-gl-square-pos-tip-gift-je",
  "fin-gl-stablecoin-usdc-1to1-tie": "fin-gl-stablecoin-usdc-1to1-tie",
  "fin-gl-stale-bank-recon-escalate": "fin-gl-stale-bank-recon-escalate",
  "fin-gl-std-cost-variance-decomp": "fin-gl-std-cost-variance-decomp",
  "fin-gl-stock-split-cash-in-lieu": "fin-gl-stock-split-cash-in-lieu",
  "fin-lease-asc842-operating-sched": "fin-lease-asc842-operating-sched",
  "fin-lease-asc842-prepaid-no-dup": "fin-lease-asc842-prepaid-no-dup",
  "fin-lease-asc842-re-tax-ins-var": "fin-lease-asc842-re-tax-ins-var",
  "fin-lease-asc842-rfr-vs-ibr-audit": "fin-lease-asc842-rfr-vs-ibr-audit",
  "fin-lease-asc842-rou-impair-360": "fin-lease-asc842-rou-impair-360",
  "fin-lease-asc842-rvg-shortfall": "fin-lease-asc842-rvg-shortfall",
  "fin-lease-asc842-rvg-vs-bpo-base": "fin-lease-asc842-rvg-vs-bpo-base",
  "fin-lease-asc842-sale-lease-fail": "fin-lease-asc842-sale-lease-fail",
  "fin-lease-asc842-scf-supplement": "fin-lease-asc842-scf-supplement",
  "fin-lease-asc842-shortterm-exempt": "fin-lease-asc842-shortterm-exempt"
}
REQ_FIELDS = {
  "fin-gl-fifo-lifo-wavg-costing": [
    "begin_qty",
    "begin_unit_cost",
    "txns"
  ],
  "fin-gl-flux-materiality-thresh": [
    "period",
    "rows",
    "abs_thresh",
    "pct_thresh_bps"
  ],
  "fin-gl-ibnr-lag-triangle-accrual": [
    "triangle",
    "paid_to_date",
    "prior_ibnr"
  ],
  "fin-gl-indirect-cashflow-bridge": [
    "cash_b",
    "cash_e",
    "ar_b",
    "ar_e",
    "inv_b",
    "inv_e",
    "ap_b",
    "ap_e",
    "ni",
    "da",
    "sbc",
    "capex",
    "debt_in",
    "debt_out",
    "eq_in",
    "div"
  ],
  "fin-gl-interco-due-to-from-elim": [
    "entities",
    "rows"
  ],
  "fin-gl-square-pos-tip-gift-je": [
    "business_date"
  ],
  "fin-gl-stablecoin-usdc-1to1-tie": [
    "date",
    "wire_cents",
    "m_usdc_cents",
    "r_usdc_cents",
    "m_pyusd_cents",
    "r_pyusd_cents",
    "w_usdc_cents",
    "w_pyusd_cents",
    "fee_cents"
  ],
  "fin-gl-stale-bank-recon-escalate": [
    "close_date",
    "items"
  ],
  "fin-gl-std-cost-variance-decomp": [
    "lot_id",
    "std_qty",
    "act_qty",
    "std_price_c",
    "act_price_c",
    "std_hours",
    "act_hours",
    "std_rate_c",
    "act_rate_c"
  ],
  "fin-gl-stock-split-cash-in-lieu": [
    "record_date",
    "split_num",
    "split_den",
    "price_c",
    "par_c",
    "holders"
  ],
  "fin-lease-asc842-operating-sched": [
    "entity_id",
    "payments_csv",
    "ibr_bp"
  ],
  "fin-lease-asc842-prepaid-no-dup": [
    "entity_id",
    "prepaid_cents",
    "remaining_payments_csv",
    "ibr_bp"
  ],
  "fin-lease-asc842-re-tax-ins-var": [
    "entity_id",
    "payments_csv",
    "ibr_bp"
  ],
  "fin-lease-asc842-rfr-vs-ibr-audit": [
    "entity_id",
    "leases_csv"
  ],
  "fin-lease-asc842-rou-impair-360": [
    "entity_id",
    "payments_csv",
    "carrying_value_cents",
    "impairment_cents",
    "ibr_bp"
  ],
  "fin-lease-asc842-rvg-shortfall": [
    "fair_value",
    "pv_payments",
    "max_rvg",
    "expected_rvg"
  ],
  "fin-lease-asc842-rvg-vs-bpo-base": [
    "bpo_certain",
    "lease_term_months",
    "economic_life_months",
    "rou_cost",
    "rvg_included"
  ],
  "fin-lease-asc842-sale-lease-fail": [
    "proceeds",
    "asset_carrying_amount",
    "annual_rate_bps",
    "monthly_payment"
  ],
  "fin-lease-asc842-scf-supplement": [
    "operating_lease_payment",
    "finance_principal_paid",
    "finance_interest_paid",
    "rou_additions"
  ],
  "fin-lease-asc842-shortterm-exempt": [
    "base_term_months",
    "renewal_months",
    "renewal_certain",
    "purchase_option"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-gl-fifo-lifo-wavg-costing": [
    "begin_qty",
    "begin_unit_cost",
    "txns"
  ],
  "fin-gl-flux-materiality-thresh": [
    "abs_thresh",
    "pct_thresh_bps",
    "period",
    "rows"
  ],
  "fin-gl-ibnr-lag-triangle-accrual": [
    "paid_to_date",
    "prior_ibnr",
    "triangle"
  ],
  "fin-gl-indirect-cashflow-bridge": [
    "ap_b",
    "ap_e",
    "ar_b",
    "ar_e",
    "capex",
    "cash_b",
    "cash_e",
    "da",
    "debt_in",
    "debt_out",
    "div",
    "eq_in",
    "inv_b",
    "inv_e",
    "ni",
    "sbc"
  ],
  "fin-gl-interco-due-to-from-elim": [
    "entities",
    "rows"
  ],
  "fin-gl-square-pos-tip-gift-je": [
    "business_date",
    "pos_csv",
    "pos_rows"
  ],
  "fin-gl-stablecoin-usdc-1to1-tie": [
    "date",
    "fee_cents",
    "m_pyusd_cents",
    "m_usdc_cents",
    "r_pyusd_cents",
    "r_usdc_cents",
    "w_pyusd_cents",
    "w_usdc_cents",
    "wire_cents"
  ],
  "fin-gl-stale-bank-recon-escalate": [
    "close_date",
    "items"
  ],
  "fin-gl-std-cost-variance-decomp": [
    "act_hours",
    "act_price_c",
    "act_qty",
    "act_rate_c",
    "lot_id",
    "std_hours",
    "std_price_c",
    "std_qty",
    "std_rate_c"
  ],
  "fin-gl-stock-split-cash-in-lieu": [
    "holders",
    "par_c",
    "price_c",
    "record_date",
    "split_den",
    "split_num"
  ],
  "fin-lease-asc842-operating-sched": [
    "entity_id",
    "ibr_bp",
    "payments_csv"
  ],
  "fin-lease-asc842-prepaid-no-dup": [
    "entity_id",
    "ibr_bp",
    "prepaid_cents",
    "remaining_payments_csv"
  ],
  "fin-lease-asc842-re-tax-ins-var": [
    "entity_id",
    "ibr_bp",
    "payments_csv"
  ],
  "fin-lease-asc842-rfr-vs-ibr-audit": [
    "entity_id",
    "leases_csv"
  ],
  "fin-lease-asc842-rou-impair-360": [
    "carrying_value_cents",
    "entity_id",
    "ibr_bp",
    "impairment_cents",
    "payments_csv"
  ],
  "fin-lease-asc842-rvg-shortfall": [
    "expected_rvg",
    "fair_value",
    "max_rvg",
    "pv_payments"
  ],
  "fin-lease-asc842-rvg-vs-bpo-base": [
    "bpo_certain",
    "economic_life_months",
    "lease_term_months",
    "rou_cost",
    "rvg_included"
  ],
  "fin-lease-asc842-sale-lease-fail": [
    "annual_rate_bps",
    "asset_carrying_amount",
    "monthly_payment",
    "proceeds"
  ],
  "fin-lease-asc842-scf-supplement": [
    "finance_interest_paid",
    "finance_principal_paid",
    "operating_lease_payment",
    "rou_additions"
  ],
  "fin-lease-asc842-shortterm-exempt": [
    "base_term_months",
    "purchase_option",
    "renewal_certain",
    "renewal_months"
  ]
}.items()}
CSV_MODES = {
  "fin-gl-square-pos-tip-gift-je": [
    "pos_rows",
    "pos_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_inv_cost(tid, d, u):
        begin_qty = u.int_in(d.get("begin_qty"), 0, 1000000)
        begin_unit = u.int_in(d.get("begin_unit_cost"), 0, 1000000000)
        if begin_qty is None or begin_unit is None:
            return u.inv(tid, "bad_val")
        events = d.get("txns")
        if type(events) is not list or len(events) < 1 or len(events) > 200:
            return u.inv(tid, "bad_val")
        f_layers = []
        l_layers = []
        p_layers = []
        if begin_qty > 0:
            f_layers = [[begin_qty, begin_unit]]
            l_layers = [[begin_qty, begin_unit]]
            p_layers = [[begin_qty, begin_unit]]
        stock = begin_qty
        bought = 0
        sold_qty = 0
        f_cogs = 0
        l_cogs = 0
        w_cogs = 0
        w_qty = begin_qty
        w_cost = begin_qty * begin_unit
        for ev in events:
            if type(ev) is not list or len(ev) != 3:
                return u.inv(tid, "bad_val")
            side = ev[0]
            q = u.int_in(ev[1], 1, 1000000)
            c = u.int_in(ev[2], 0, 1000000000)
            if (side != "buy" and side != "sell") or q is None or c is None:
                return u.inv(tid, "bad_val")
            if side == "buy":
                bought += q * c
                stock += q
                f_layers.append([q, c])
                l_layers.append([q, c])
                p_layers.append([q, c])
                w_qty += q
                w_cost += q * c
            else:
                if q > stock:
                    return u.inv(tid, "bad_val")
                stock -= q
                sold_qty += q
                need = q
                while need > 0:
                    q0, c0 = f_layers[0]
                    take = min(need, q0)
                    f_cogs += take * c0
                    f_layers[0][0] = q0 - take
                    if f_layers[0][0] == 0:
                        del f_layers[0]
                    need -= take
                need = q
                while need > 0:
                    q0, c0 = l_layers[-1]
                    take = min(need, q0)
                    l_cogs += take * c0
                    l_layers[-1][0] = q0 - take
                    if l_layers[-1][0] == 0:
                        l_layers.pop()
                    need -= take
                cw = u.div_he(w_cost * q, w_qty)
                w_cogs += cw
                w_cost -= cw
                w_qty -= q
        p_cogs = 0
        if sold_qty > 0:
            tmp = [[q, c] for q, c in p_layers]
            need = sold_qty
            while need > 0:
                q0, c0 = tmp[-1]
                take = min(need, q0)
                p_cogs += take * c0
                tmp[-1][0] = q0 - take
                if tmp[-1][0] == 0:
                    tmp.pop()
                need -= take
        beg_cost = begin_qty * begin_unit
        total = beg_cost + bought
        end_f = total - f_cogs
        end_l = total - l_cogs
        end_w = total - w_cogs
        proof = (
            total == f_cogs + end_f
            and total == l_cogs + end_l
            and total == p_cogs + (total - p_cogs)
            and total == w_cogs + end_w
        )
        return {
            "task_id": tid,
            "status": "valid",
            "fifo_cogs": f_cogs,
            "lifo_cogs": l_cogs,
            "lifo_periodic_cogs": p_cogs,
            "wavg_cogs": w_cogs,
            "ending_fifo": end_f,
            "ending_lifo": end_l,
            "ending_wavg": end_w,
            "purchases": bought,
            "conserved": proof,
        }

    def fn_check_flux_mat(tid, d, u):
        basis = d.get("period")
        if not (basis == "MoM" or basis == "QoQ" or basis == "YoY"):
            return u.inv(tid, "bad_val")
        data = d.get("rows")
        if type(data) is not list or len(data) < 1 or len(data) > 100:
            return u.inv(tid, "bad_val")
        t_abs = u.int_in(d.get("abs_thresh"), 0, 1000000000000)
        t_pct = u.int_in(d.get("pct_thresh_bps"), 0, 100000000)
        if t_abs is None or t_pct is None:
            return u.inv(tid, "bad_val")
        out_lines = []
        hit_accounts = []
        for item in data:
            if type(item) is not list or len(item) != 4:
                return u.inv(tid, "bad_val")
            name = u.str_id(item[0])
            kind = item[1]
            if name is None or (kind != "BS" and kind != "IS"):
                return u.inv(tid, "bad_val")
            old = u.int_in(item[2], -1000000000000, 1000000000000)
            new = u.int_in(item[3], -1000000000000, 1000000000000)
            if old is None or new is None:
                return u.inv(tid, "bad_val")
            change = new - old
            mag = abs(change)
            if old == 0:
                pct = None
                pct_ok = change != 0
            else:
                pct = u.div_he(change * 10000, abs(old))
                pct_ok = mag * 10000 >= t_pct * abs(old)
            breach = bool(mag >= t_abs and pct_ok)
            if breach:
                hit_accounts.append(name)
            out_lines.append({
                "acct": name,
                "fs": kind,
                "delta": change,
                "pct_bps": pct,
                "flag": breach,
            })
        hit_accounts.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "lines": out_lines,
            "flagged": hit_accounts,
            "flagged_count": len(hit_accounts),
        }

    def fn_check_ibnr_acc(tid, d, u):
        tri = d.get("triangle")
        if type(tri) is not list or len(tri) < 1 or len(tri) > 8:
            return u.inv(tid, "bad_val")
        paid = u.int_in(d.get("paid_to_date"), 0, 1000000000000000)
        prior = u.int_in(d.get("prior_ibnr"), -1000000000000000, 1000000000000000)
        if paid is None or prior is None:
            return u.inv(tid, "bad_val")
        rows = []
        max_cols = 0
        for raw in tri:
            if type(raw) is not list or len(raw) < 1 or len(raw) > 8:
                return u.inv(tid, "bad_val")
            vals = []
            for x in raw:
                v = u.int_in(x, 0, 1000000000000)
                if v is None:
                    return u.inv(tid, "bad_val")
                vals.append(v)
            if len(vals) > max_cols:
                max_cols = len(vals)
            rows.append(vals)
        fac = []
        for col in range(max_cols - 1):
            a = 0
            b = 0
            for vals in rows:
                if len(vals) > col + 1:
                    a += vals[col]
                    b += vals[col + 1]
            if a == 0:
                if b != 0:
                    return u.inv(tid, "bad_val")
                fac.append(1000000)
            else:
                fac.append(u.div_he(b * 1000000, a))
        total_ult = 0
        for vals in rows:
            pos = len(vals) - 1
            projected = vals[pos]
            for col in range(pos, max_cols - 1):
                projected = u.div_he(projected * fac[col], 1000000)
            total_ult += projected
        reserve = total_ult - paid
        return {
            "task_id": tid,
            "status": "valid",
            "factors_ppm": fac,
            "ultimate": total_ult,
            "paid_to_date": paid,
            "ibnr": reserve,
            "prior_ibnr": prior,
            "accrual_je": reserve - prior,
            "balanced": total_ult - paid - reserve == 0,
        }

    def fn_check_scf_bridge(tid, d, u):
        vals = []
        for k in (
            "cash_b", "cash_e", "ar_b", "ar_e", "inv_b", "inv_e", "ap_b", "ap_e",
            "ni", "da", "sbc", "capex", "debt_in", "debt_out", "eq_in", "div",
        ):
            x = u.int_in(d.get(k), -1000000000000000, 1000000000000000)
            if x is None:
                return u.inv(tid, "bad_val")
            vals.append(x)
        (cash_b, cash_e, ar_b, ar_e, inv_b, inv_e, ap_b, ap_e,
         ni, da, sbc, capex, debt_in, debt_out, eq_in, div) = vals
        op = ni + da + sbc - (ar_e - ar_b) - (inv_e - inv_b) + (ap_e - ap_b)
        inv = -capex
        fin = debt_in - debt_out + eq_in - div
        change = op + inv + fin
        cash_delta = cash_e - cash_b
        return {
            "task_id": tid,
            "status": "valid",
            "cfo": op,
            "cfi": inv,
            "cff": fin,
            "net_change": change,
            "delta_cash": cash_delta,
            "tied": change == cash_delta,
        }

    def fn_check_interco_elim(tid, d, u):
        ents = d.get("entities")
        rows = d.get("rows")
        if type(ents) is not list or len(ents) < 2 or len(ents) > 5:
            return u.inv(tid, "bad_val")
        known = set()
        for e in ents:
            sid = u.str_id(e)
            if sid is None or sid in known:
                return u.inv(tid, "bad_val")
            known.add(sid)
        if type(rows) is not list or len(rows) < 1 or len(rows) > 30:
            return u.inv(tid, "bad_val")
        records = {}
        pairs = set()
        for row in rows:
            if type(row) is not list or len(row) != 6:
                return u.inv(tid, "bad_val")
            src = u.str_id(row[0])
            dst = u.str_id(row[1])
            if src is None or dst is None or src not in known or dst not in known or src == dst:
                return u.inv(tid, "bad_val")
            nums = []
            for cell in row[2:]:
                val = u.int_in(cell, -1000000000000000, 1000000000000000)
                if val is None:
                    return u.inv(tid, "bad_val")
                nums.append(val)
            pair = (src, dst)
            if pair in records:
                return u.inv(tid, "bad_val")
            records[pair] = nums
            pairs.add((src, dst) if src < dst else (dst, src))
        jes = []
        diffs = []
        bad = []
        deb = 0
        cred = 0
        zero = [0, 0, 0, 0]
        for lo, hi in sorted(pairs):
            ab = records.get((lo, hi), zero)
            ba = records.get((hi, lo), zero)
            delta1 = ab[0] - ba[1]
            delta2 = ab[1] - ba[0]
            delta3 = ab[2] - ba[3]
            delta4 = ba[2] - ab[3]
            if delta1 != 0 or delta2 != 0 or delta3 != 0 or delta4 != 0:
                name = lo + "|" + hi
                bad.append(name)
                diffs.append([name, delta1, delta2, delta3, delta4])
            rec_ab = records.get((lo, hi), zero)
            rec_ba = records.get((hi, lo), zero)
            jes.append(["DT:" + hi + "->" + lo, "DF:" + lo + "->" + hi, rec_ab[0]])
            jes.append(["DT:" + lo + "->" + hi, "DF:" + hi + "->" + lo, rec_ba[0]])
            jes.append(["ICREV:" + lo + "->" + hi, "ICCOGS:" + hi + "->" + lo, rec_ab[2]])
            jes.append(["ICREV:" + hi + "->" + lo, "ICCOGS:" + lo + "->" + hi, rec_ba[2]])
            total = rec_ab[0] + rec_ba[0] + rec_ab[2] + rec_ba[2]
            deb += total
            cred += total
        return {
            "task_id": tid,
            "status": "valid",
            "elim_jes": jes,
            "diffs": diffs,
            "out_of_balance": bad,
            "total_debits": deb,
            "total_credits": cred,
            "plug": deb - cred,
            "balanced": deb == cred,
        }

    CHECK_FNS = {
        "fin-gl-fifo-lifo-wavg-costing": fn_check_inv_cost,
        "fin-gl-flux-materiality-thresh": fn_check_flux_mat,
        "fin-gl-ibnr-lag-triangle-accrual": fn_check_ibnr_acc,
        "fin-gl-indirect-cashflow-bridge": fn_check_scf_bridge,
        "fin-gl-interco-due-to-from-elim": fn_check_interco_elim,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_pos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        absent = []
        if "business_date" not in d or d.get("business_date") is None:
            absent.append("business_date")
        if absent:
            return u.need(tid, absent)
        bd = u.parse_date(d.get("business_date"))
        if bd is None:
            return u.inv(tid, "bad_date")
        data = None
        if "pos_rows" in d and d["pos_rows"] is not None:
            if not isinstance(d["pos_rows"], list):
                return u.inv(tid, "bad_rows")
            data = []
            for rec in d["pos_rows"]:
                if not isinstance(rec, list) or len(rec) != 8:
                    return u.inv(tid, "bad_row")
                if not isinstance(rec[0], str):
                    return u.inv(tid, "bad_date")
                dt = u.parse_date(rec[0])
                if dt is None:
                    return u.inv(tid, "bad_date")
                if dt != bd:
                    return u.inv(tid, "date_mismatch")
                nums = []
                for j in (1, 2, 3, 4, 5, 6):
                    iv = u.int_in(rec[j], 0, 10 ** 12)
                    if iv is None:
                        return u.inv(tid, "bad_int")
                    nums.append(iv)
                if not isinstance(rec[7], bool):
                    return u.inv(tid, "bad_bool")
                if rec[7] is not True:
                    return u.inv(tid, "unposted_row")
                data.append(nums)
        elif "pos_csv" in d and d["pos_csv"] is not None:
            if not isinstance(d["pos_csv"], str):
                return u.inv(tid, "bad_csv")
            header = (
                "business_date", "gross_sales_cents", "sales_tax_cents", "tips_cents",
                "gift_card_cents", "fees_cents", "deposit_cents", "posted",
            )
            table = u.parse_csv(d["pos_csv"], header, max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            data = []
            for rec in table:
                if not isinstance(rec, list) or len(rec) != 8:
                    return u.inv(tid, "bad_row")
                if not isinstance(rec[0], str):
                    return u.inv(tid, "bad_date")
                dt = u.parse_date(rec[0])
                if dt is None:
                    return u.inv(tid, "bad_date")
                if dt != bd:
                    return u.inv(tid, "date_mismatch")
                nums = []
                for j in (1, 2, 3, 4, 5, 6):
                    cell = rec[j]
                    if not isinstance(cell, str):
                        return u.inv(tid, "bad_int")
                    iv = u.csv_int(cell, 0, 10 ** 12)
                    if iv is None:
                        return u.inv(tid, "bad_int")
                    nums.append(iv)
                if not isinstance(rec[7], str):
                    return u.inv(tid, "bad_bool")
                flag = u.csv_bool(rec[7])
                if flag is None:
                    return u.inv(tid, "bad_bool")
                if flag is not True:
                    return u.inv(tid, "unposted_row")
                data.append(nums)
        else:
            return u.need(tid, ["pos_rows"])
        if len(data) == 0:
            return u.need(tid, ["pos_rows"])
        gs = ts = tp = gc = fc = dp = 0
        for rec in data:
            gs += rec[0]
            ts += rec[1]
            tp += rec[2]
            gc += rec[3]
            fc += rec[4]
            dp += rec[5]
        if dp != gs + ts + tp - gc - fc:
            return u.inv(tid, "deposit_mismatch")
        dr = dp + fc + gc
        cr = gs + ts + tp
        if dr != cr:
            return u.inv(tid, "unbalanced")
        return {
            "task_id": tid, "status": "valid", "business_date": bd.isoformat(),
            "totals": {
                "gross_sales_cents": gs, "sales_tax_cents": ts, "tips_cents": tp,
                "gift_card_cents": gc, "fees_cents": fc, "deposit_cents": dp,
            },
            "journal_entries": [
                {"account": "Cash Clearing", "debit_cents": dp, "credit_cents": 0},
                {"account": "Processing Fees Expense", "debit_cents": fc, "credit_cents": 0},
                {"account": "Gift Card Liability", "debit_cents": gc, "credit_cents": 0},
                {"account": "Sales Revenue", "debit_cents": 0, "credit_cents": gs},
                {"account": "Sales Tax Payable", "debit_cents": 0, "credit_cents": ts},
                {"account": "Tips Payable", "debit_cents": 0, "credit_cents": tp},
            ],
            "total_debits_cents": dr, "total_credits_cents": cr, "balanced": True,
        }

    def fn_check_stable(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        fields = (
            "date", "wire_cents", "m_usdc_cents", "r_usdc_cents",
            "m_pyusd_cents", "r_pyusd_cents", "w_usdc_cents", "w_pyusd_cents", "fee_cents",
        )
        miss = []
        for f in fields:
            if f not in d or d.get(f) is None:
                miss.append(f)
        if miss:
            return u.need(tid, miss)
        dt = u.parse_date(d.get("date"))
        if dt is None:
            return u.inv(tid, "bad_date")
        g = {}
        for f in fields[1:]:
            v = u.int_in(d.get(f), 0, 10 ** 15)
            if v is None:
                return u.inv(tid, "bad_int")
            g[f] = v
        minted = g["m_usdc_cents"] + g["m_pyusd_cents"]
        redeemed = g["r_usdc_cents"] + g["r_pyusd_cents"]
        net = minted - redeemed
        wallet = g["w_usdc_cents"] + g["w_pyusd_cents"]
        if net < 0:
            return u.inv(tid, "negative_issuance")
        if wallet != net:
            return u.inv(tid, "wallet_mismatch")
        if g["wire_cents"] - g["fee_cents"] != net:
            return u.inv(tid, "par_mismatch")
        entries = [
            {"account": "USDC Custody Wallet", "debit_cents": g["w_usdc_cents"], "credit_cents": 0},
            {"account": "PYUSD Custody Wallet", "debit_cents": g["w_pyusd_cents"], "credit_cents": 0},
            {"account": "Stablecoin Fee Expense", "debit_cents": g["fee_cents"], "credit_cents": 0},
            {"account": "Bank Cash", "debit_cents": 0, "credit_cents": g["wire_cents"]},
        ]
        return {
            "task_id": tid, "status": "valid", "date": dt.isoformat(),
            "wire_cents": g["wire_cents"], "m_usdc_cents": g["m_usdc_cents"],
            "r_usdc_cents": g["r_usdc_cents"], "m_pyusd_cents": g["m_pyusd_cents"],
            "r_pyusd_cents": g["r_pyusd_cents"], "w_usdc_cents": g["w_usdc_cents"],
            "w_pyusd_cents": g["w_pyusd_cents"], "fee_cents": g["fee_cents"],
            "net_issuance_cents": net, "par_redemption_ratio": "1:1", "journal_entries": entries,
            "total_debits_cents": g["wire_cents"], "total_credits_cents": g["wire_cents"],
            "balanced": True,
        }

    def fn_check_recon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need = []
        if "close_date" not in d or d.get("close_date") is None:
            need.append("close_date")
        if "items" not in d or d.get("items") is None:
            need.append("items")
        if need:
            return u.need(tid, need)
        cd = u.parse_date(d.get("close_date"))
        if cd is None:
            return u.inv(tid, "bad_date")
        if not isinstance(d.get("items"), list):
            return u.inv(tid, "bad_items")
        ids = set()
        oc = rc = c0 = c1 = c2 = 0
        stale_rows = []
        for row in d["items"]:
            if not isinstance(row, list) or len(row) != 4:
                return u.inv(tid, "bad_item")
            iid = u.str_id(row[0])
            if iid is None:
                return u.inv(tid, "bad_item_id")
            if iid in ids:
                return u.inv(tid, "duplicate_item")
            ids.add(iid)
            if not isinstance(row[1], str):
                return u.inv(tid, "bad_date")
            od = u.parse_date(row[1])
            if od is None:
                return u.inv(tid, "bad_date")
            amt = u.int_in(row[2], 0, 10 ** 15)
            if amt is None:
                return u.inv(tid, "bad_int")
            st = row[3]
            if not isinstance(st, str) or (st != "open" and st != "resolved"):
                return u.inv(tid, "bad_status")
            days = (cd - od).days
            if days < 0:
                return u.inv(tid, "future_date")
            if st == "resolved":
                rc += 1
            else:
                oc += 1
                if days <= 30:
                    c0 += amt
                elif days <= 60:
                    c1 += amt
                else:
                    c2 += amt
                    stale_rows.append({
                        "item_id": iid, "opened_date": od.isoformat(),
                        "age_days": days, "amount_cents": amt,
                    })
        stale_rows.sort(key=lambda x: x["item_id"])
        return {
            "task_id": tid, "status": "valid", "close_date": cd.isoformat(),
            "open_count": oc, "resolved_count": rc, "stale_count": len(stale_rows),
            "aging_sums": {
                "0_30_cents": c0, "31_60_cents": c1,
                "over_60_cents": c2, "total_open_cents": c0 + c1 + c2,
            },
            "flagged_items": stale_rows, "escalation_required": len(stale_rows) > 0,
        }

    def fn_check_variance(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need = ()
        all_fields = (
            "lot_id", "std_qty", "act_qty", "std_price_c", "act_price_c",
            "std_hours", "act_hours", "std_rate_c", "act_rate_c",
        )
        miss = [f for f in all_fields if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        lot = u.str_id(d.get("lot_id"))
        if lot is None:
            return u.inv(tid, "bad_lot_id")
        n = {}
        for f in all_fields[1:]:
            v = u.int_in(d.get(f), 0, 10 ** 12)
            if v is None:
                return u.inv(tid, "bad_int")
            n[f] = v
        ppv = (n["act_price_c"] - n["std_price_c"]) * n["act_qty"]
        usage = (n["act_qty"] - n["std_qty"]) * n["std_price_c"]
        rate_v = (n["act_rate_c"] - n["std_rate_c"]) * n["act_hours"]
        eff = (n["act_hours"] - n["std_hours"]) * n["std_rate_c"]
        total_var = ppv + usage + rate_v + eff
        actual = n["act_qty"] * n["act_price_c"] + n["act_hours"] * n["act_rate_c"]
        std = n["std_qty"] * n["std_price_c"] + n["std_hours"] * n["std_rate_c"]
        if total_var != actual - std:
            return u.inv(tid, "variance_proof_failed")
        je = [{"account": "Work in Process Inventory", "debit_cents": std, "credit_cents": 0}]
        dr = std
        cr = actual
        for acct, val in (
            ("Purchase Price Variance", ppv), ("Material Usage Variance", usage),
            ("Labor Rate Variance", rate_v), ("Labor Efficiency Variance", eff),
        ):
            if val >= 0:
                je.append({"account": acct, "debit_cents": val, "credit_cents": 0})
                dr += val
            else:
                je.append({"account": acct, "debit_cents": 0, "credit_cents": -val})
                cr += -val
        je.append({"account": "Accounts Payable and Payroll Clearing", "debit_cents": 0, "credit_cents": actual})
        if dr != cr:
            return u.inv(tid, "unbalanced")
        return {
            "task_id": tid, "status": "valid", "lot_id": lot,
            "standard_total_cents": std, "actual_total_cents": actual,
            "variances": {
                "purchase_price_variance_cents": ppv,
                "material_usage_variance_cents": usage,
                "labor_rate_variance_cents": rate_v,
                "labor_efficiency_variance_cents": eff,
            },
            "total_variance_cents": total_var, "journal_entries": je,
            "total_debits_cents": dr, "total_credits_cents": cr, "balanced": True,
        }

    def fn_check_split(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        fields = ("record_date", "split_num", "split_den", "price_c", "par_c", "holders")
        miss = [f for f in fields if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        rd = u.parse_date(d.get("record_date"))
        if rd is None:
            return u.inv(tid, "bad_date")
        num = u.int_in(d.get("split_num"), 1, 10 ** 9)
        den = u.int_in(d.get("split_den"), 1, 10 ** 9)
        price = u.int_in(d.get("price_c"), 0, 10 ** 15)
        par = u.int_in(d.get("par_c"), 0, 10 ** 15)
        if num is None or den is None or price is None or par is None:
            return u.inv(tid, "bad_int")
        hs = d.get("holders")
        if not isinstance(hs, list) or len(hs) == 0:
            return u.inv(tid, "bad_holders")
        ids = set()
        ledger = []
        pre_total = 0
        post_total = 0
        rem_total = 0
        cil_total = 0
        for h in hs:
            if not isinstance(h, list) or len(h) != 2:
                return u.inv(tid, "bad_holder")
            hid = u.str_id(h[0])
            if hid is None:
                return u.inv(tid, "bad_holder_id")
            if hid in ids:
                return u.inv(tid, "duplicate_holder")
            ids.add(hid)
            shares = u.int_in(h[1], 0, 10 ** 15)
            if shares is None:
                return u.inv(tid, "bad_int")
            prod = shares * num
            whole = prod // den
            rem = prod % den
            cil = u.div_he(price * rem, den)
            pre_total += shares
            post_total += whole
            rem_total += rem
            cil_total += cil
            ledger.append({
                "holder_id": hid, "pre_shares": shares, "post_shares": whole,
                "remainder_units": rem, "cash_in_lieu_cents": cil,
            })
        if post_total * den + rem_total != pre_total * num:
            return u.inv(tid, "share_proof_failed")
        ledger.sort(key=lambda x: x["holder_id"])
        new_par = u.div_he(par * den, num)
        return {
            "task_id": tid, "status": "valid", "record_date": rd.isoformat(),
            "split_num": num, "split_den": den, "price_c": price,
            "old_par_cents": par, "new_par_cents": new_par,
            "total_pre_shares": pre_total, "total_post_shares": post_total,
            "fractional_remainder_sum": rem_total, "cash_in_lieu_cents": cil_total,
            "share_proof_ok": True, "holders": ledger,
        }

    CHECK_FNS = {
        "fin-gl-square-pos-tip-gift-je": fn_check_pos,
        "fin-gl-stablecoin-usdc-1to1-tie": fn_check_stable,
        "fin-gl-stale-bank-recon-escalate": fn_check_recon,
        "fin-gl-std-cost-variance-decomp": fn_check_variance,
        "fin-gl-stock-split-cash-in-lieu": fn_check_split,
    }

    def _pos_csv_held():
        h = "business_date,gross_sales_cents,sales_tax_cents,tips_cents,gift_card_cents,fees_cents,deposit_cents,posted"
        return h + "\n2026-04-02,120000,8700,1800,2500,350,127650,true\n"
    return CHECK_FNS


def _init_b2():
    def c1(tid, d, u):
        dd = d if isinstance(d, dict) else {}
        fields = ("entity_id", "payments_csv", "ibr_bp")
        gone = [f for f in fields if dd.get(f) is None]
        if gone:
            return u.need(tid, gone)
        if u.str_id(dd.get("entity_id")) is None:
            return u.inv(tid, "invalid_input")
        ib = u.int_in(dd.get("ibr_bp"), 0, 100000)
        raw = dd.get("payments_csv")
        if ib is None or not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("year", "payment"), max_rows=50)
        if not rows:
            return u.inv(tid, "invalid_input")
        vals = []
        for row in rows:
            if not isinstance(row, list) or len(row) != 2:
                return u.inv(tid, "invalid_input")
            yr = u.csv_int(row[0], 1, 100)
            pay = u.csv_int(row[1], 0, 1000000000000)
            if yr is None or pay is None or yr != len(vals) + 1:
                return u.inv(tid, "invalid_input")
            vals.append(pay)
        m = len(vals)
        bal = []
        for t in range(m + 1):
            acc = 0
            for j in range(t, m):
                k = j - t + 1
                acc += u.div_he(vals[j] * (10000 ** k), (10000 + ib) ** k)
            bal.append(acc)
        tot = sum(vals)
        slc = u.div_he(tot, m)
        out = []
        rb = bal[0]
        for t in range(1, m + 1):
            start = bal[t - 1]
            end = bal[t]
            pc = start - end
            ic = vals[t - 1] - pc
            ac = rb if t == m else slc - ic
            nr = rb - ac
            out.append({"year": t, "payment_cents": vals[t - 1], "interest_cents": ic,
                        "principal_cents": pc, "ending_liability_cents": end,
                        "rou_amortization_cents": ac, "ending_rou_cents": nr})
            rb = nr
        return {"task_id": tid, "status": "valid", "day1_pv_liability_cents": bal[0],
                "total_payments_cents": tot, "straight_line_cost_cents": slc,
                "schedule": out, "ending_liability_cents": bal[m],
                "ending_rou_cents": rb, "ties_zero": bal[m] == 0 and rb == 0}

    def c2(tid, d, u):
        dd = d if isinstance(d, dict) else {}
        fields = ("entity_id", "prepaid_cents", "remaining_payments_csv", "ibr_bp")
        gone = [f for f in fields if dd.get(f) is None]
        if gone:
            return u.need(tid, gone)
        if u.str_id(dd.get("entity_id")) is None:
            return u.inv(tid, "invalid_input")
        pre = u.int_in(dd.get("prepaid_cents"), 0, 1000000000000)
        ib = u.int_in(dd.get("ibr_bp"), 0, 100000)
        raw = dd.get("remaining_payments_csv")
        if pre is None or ib is None or not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("year", "payment"), max_rows=50)
        if not rows:
            return u.inv(tid, "invalid_input")
        vals = []
        for row in rows:
            if not isinstance(row, list) or len(row) != 2:
                return u.inv(tid, "invalid_input")
            yr = u.csv_int(row[0], 1, 100)
            pay = u.csv_int(row[1], 0, 1000000000000)
            if yr is None or pay is None or yr != len(vals) + 1:
                return u.inv(tid, "invalid_input")
            vals.append(pay)
        pv = 0
        for j, pay in enumerate(vals):
            k = j + 1
            pv += u.div_he(pay * (10000 ** k), (10000 + ib) ** k)
        rou = pv + pre
        return {"task_id": tid, "status": "valid", "day1_liability_cents": pv,
                "prepaid_cents": pre, "day1_rou_cents": rou,
                "prepaid_in_liability_cents": 0, "tie_delta_cents": rou - pv - pre,
                "total_future_payments_cents": sum(vals), "ending_liability_cents": 0,
                "tie_zero": rou - pv - pre == 0}

    def c3(tid, d, u):
        dd = d if isinstance(d, dict) else {}
        fields = ("entity_id", "payments_csv", "ibr_bp")
        gone = [f for f in fields if dd.get(f) is None]
        if gone:
            return u.need(tid, gone)
        if u.str_id(dd.get("entity_id")) is None:
            return u.inv(tid, "invalid_input")
        ib = u.int_in(dd.get("ibr_bp"), 0, 100000)
        raw = dd.get("payments_csv")
        if ib is None or not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("year", "payment", "tax", "insurance"), max_rows=50)
        if not rows:
            return u.inv(tid, "invalid_input")
        fx = []
        vr = []
        gr = []
        for idx, row in enumerate(rows):
            if not isinstance(row, list) or len(row) != 4:
                return u.inv(tid, "invalid_input")
            yr = u.csv_int(row[0], 1, 100)
            pay = u.csv_int(row[1], 0, 1000000000000)
            tax = u.csv_int(row[2], 0, 1000000000000)
            ins = u.csv_int(row[3], 0, 1000000000000)
            if None in (yr, pay, tax, ins) or yr != idx + 1 or tax + ins > pay:
                return u.inv(tid, "invalid_input")
            vv = tax + ins
            fx.append(pay - vv)
            vr.append(vv)
            gr.append(pay)
        pf = 0
        pv_ex = 0
        for j in range(len(fx)):
            k = j + 1
            den = (10000 + ib) ** k
            pf += u.div_he(fx[j] * (10000 ** k), den)
            pv_ex += u.div_he(vr[j] * (10000 ** k), den)
        pg = pf + pv_ex
        return {"task_id": tid, "status": "valid",
                "fixed_payments_total_cents": sum(fx),
                "variable_excluded_total_cents": sum(vr),
                "gross_payments_total_cents": sum(gr),
                "day1_pv_liability_cents": pf, "excluded_pv_cents": pv_ex,
                "gross_pv_cents": pg, "tie_delta_cents": pg - pf - pv_ex,
                "tie_zero": True}

    def c4(tid, d, u):
        dd = d if isinstance(d, dict) else {}
        fields = ("entity_id", "leases_csv")
        gone = [f for f in fields if dd.get(f) is None]
        if gone:
            return u.need(tid, gone)
        if u.str_id(dd.get("entity_id")) is None:
            return u.inv(tid, "invalid_input")
        raw = dd.get("leases_csv")
        if not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("lease_id", "asset_class", "election", "ibr_bp", "rfr_bp", "payment_cents", "term_years"), max_rows=50)
        if not rows:
            return u.inv(tid, "invalid_input")
        def pvcalc(pay, term, rate):
            tot = 0
            for k in range(1, term + 1):
                tot += u.div_he(pay * (10000 ** k), (10000 + rate) ** k)
            return tot
        by_class = {}
        items = []
        sum_e = 0
        sum_d = 0
        for row in rows:
            if not isinstance(row, list) or len(row) != 7:
                return u.inv(tid, "invalid_input")
            lid = u.str_id(row[0])
            cls = u.str_id(row[1])
            el = row[2] if isinstance(row[2], str) else None
            ib = u.csv_int(row[3], 0, 100000)
            rf = u.csv_int(row[4], 0, 100000)
            pay = u.csv_int(row[5], 0, 1000000000000)
            term = u.csv_int(row[6], 1, 50)
            if el not in ("rfr", "ibr") or None in (lid, cls, ib, rf, pay, term):
                return u.inv(tid, "invalid_input")
            if el == "rfr":
                chosen, other = rf, ib
            else:
                chosen, other = ib, rf
            pe = pvcalc(pay, term, chosen)
            pa = pvcalc(pay, term, other)
            dlt = pa - pe
            items.append({"lease_id": lid, "asset_class": cls, "election": el,
                          "pv_elected_cents": pe, "pv_alt_cents": pa, "pv_delta_cents": dlt})
            sum_e += pe
            sum_d += dlt
            if cls in by_class:
                by_class[cls].add(el)
            else:
                by_class[cls] = set([el])
        bad = sorted([c for c, s in by_class.items() if len(s) > 1])
        return {"task_id": tid, "status": "valid", "leases": items,
                "mismatched_classes": bad, "class_policy_consistent": len(bad) == 0,
                "mismatch_count": len(bad), "total_pv_elected_cents": sum_e,
                "total_pv_delta_cents": sum_d}

    def c5(tid, d, u):
        dd = d if isinstance(d, dict) else {}
        fields = ("entity_id", "payments_csv", "carrying_value_cents", "impairment_cents", "ibr_bp")
        gone = [f for f in fields if dd.get(f) is None]
        if gone:
            return u.need(tid, gone)
        if u.str_id(dd.get("entity_id")) is None:
            return u.inv(tid, "invalid_input")
        carry = u.int_in(dd.get("carrying_value_cents"), 0, 100000000000000)
        ib = u.int_in(dd.get("ibr_bp"), 0, 100000)
        raw = dd.get("payments_csv")
        if carry is None or ib is None or not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        imp = u.int_in(dd.get("impairment_cents"), 0, carry)
        if imp is None:
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("year", "payment"), max_rows=50)
        if not rows:
            return u.inv(tid, "invalid_input")
        vals = []
        for row in rows:
            if not isinstance(row, list) or len(row) != 2:
                return u.inv(tid, "invalid_input")
            yr = u.csv_int(row[0], 1, 100)
            pay = u.csv_int(row[1], 0, 1000000000000)
            if yr is None or pay is None or yr != len(vals) + 1:
                return u.inv(tid, "invalid_input")
            vals.append(pay)
        m = len(vals)
        bal = []
        for t in range(m + 1):
            acc = 0
            for j in range(t, m):
                k = j - t + 1
                acc += u.div_he(vals[j] * (10000 ** k), (10000 + ib) ** k)
            bal.append(acc)
        post = carry - imp
        step = u.div_he(post, m)
        out = []
        rb = post
        for t in range(1, m + 1):
            start = bal[t - 1]
            end = bal[t]
            pc = start - end
            ic = vals[t - 1] - pc
            ac = rb if t == m else step
            nr = rb - ac
            out.append({"year": t, "liability_begin_cents": start, "interest_cents": ic,
                        "payment_cents": vals[t - 1], "principal_cents": pc,
                        "ending_liability_cents": end, "rou_begin_cents": rb,
                        "rou_amortization_cents": ac, "ending_rou_cents": nr})
            rb = nr
        return {"task_id": tid, "status": "valid", "carrying_value_cents": carry,
                "impairment_cents": imp, "post_impairment_rou_cents": post,
                "day1_liability_cents": bal[0], "schedule": out,
                "ending_liability_cents": bal[m], "ending_rou_cents": rb,
                "ties_zero": bal[m] == 0 and rb == 0}

    CHECK_FNS = {
        "fin-lease-asc842-operating-sched": c1,
        "fin-lease-asc842-prepaid-no-dup": c2,
        "fin-lease-asc842-re-tax-ins-var": c3,
        "fin-lease-asc842-rfr-vs-ibr-audit": c4,
        "fin-lease-asc842-rou-impair-360": c5,
    }
    return CHECK_FNS


def _init_b3():
    def chk_rvg_shortfall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        names = ("fair_value", "pv_payments", "max_rvg", "expected_rvg")
        miss = []
        for k in names:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        fv = u.int_in(d.get("fair_value"), 1, 10**15)
        pv = u.int_in(d.get("pv_payments"), 0, 10**15)
        mx = u.int_in(d.get("max_rvg"), 0, 10**15)
        ex = u.int_in(d.get("expected_rvg"), 0, 10**15)
        if fv is None or pv is None or mx is None or ex is None or ex > mx:
            return u.inv(tid, "bad_value")
        return {
            "task_id": tid,
            "status": "valid",
            "day1_liability": pv + ex,
            "finance_lease": (pv + mx) * 100 >= fv * 90,
            "rvg_in_liability": ex,
            "rvg_in_classification_test": mx,
        }

    def chk_rvg_vs_bpo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        names = ("bpo_certain", "lease_term_months", "economic_life_months", "rou_cost", "rvg_included")
        miss = []
        for k in names:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        bpo = d.get("bpo_certain")
        if type(bpo) is not bool:
            return u.inv(tid, "bad_value")
        lt = u.int_in(d.get("lease_term_months"), 1, 600)
        el = u.int_in(d.get("economic_life_months"), 1, 1200)
        rc = u.int_in(d.get("rou_cost"), 0, 10**15)
        rv = u.int_in(d.get("rvg_included"), 0, 10**15)
        if lt is None or el is None or rc is None or rv is None or rv > rc:
            return u.inv(tid, "bad_value")
        horizon = el if bpo else lt
        rvg_liab = 0 if bpo else rv
        base = rc - rv if bpo else rc
        return {
            "task_id": tid,
            "status": "valid",
            "bpo_certain": bpo,
            "depreciation_horizon_months": horizon,
            "rvg_in_liability": rvg_liab,
            "depreciable_base": base,
            "monthly_depreciation": u.div_he(base, horizon),
        }

    def chk_failed_sale_leaseback(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        names = ("proceeds", "asset_carrying_amount", "annual_rate_bps", "monthly_payment")
        miss = []
        for k in names:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        pr = u.int_in(d.get("proceeds"), 0, 10**15)
        ac = u.int_in(d.get("asset_carrying_amount"), 0, 10**15)
        rt = u.int_in(d.get("annual_rate_bps"), 0, 10000)
        mp = u.int_in(d.get("monthly_payment"), 0, 10**15)
        if pr is None or ac is None or rt is None or mp is None:
            return u.inv(tid, "bad_value")
        interest = u.div_he(pr * rt, 120000)
        if mp < interest:
            return u.inv(tid, "bad_value")
        principal = mp - interest
        if principal > pr:
            return u.inv(tid, "bad_value")
        return {
            "task_id": tid,
            "status": "valid",
            "asset_on_balance_sheet": ac,
            "financing_liability_day1": pr,
            "month1_interest": interest,
            "month1_principal": principal,
            "financing_liability_end": pr - principal,
        }

    def chk_scf_supplement(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        names = ("operating_lease_payment", "finance_principal_paid", "finance_interest_paid", "rou_additions")
        miss = []
        for k in names:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        op = u.int_in(d.get("operating_lease_payment"), 0, 10**15)
        fp = u.int_in(d.get("finance_principal_paid"), 0, 10**15)
        fi = u.int_in(d.get("finance_interest_paid"), 0, 10**15)
        ra = u.int_in(d.get("rou_additions"), 0, 10**15)
        if op is None or fp is None or fi is None or ra is None:
            return u.inv(tid, "bad_value")
        return {
            "task_id": tid,
            "status": "valid",
            "operating_cash_outflow": op,
            "financing_cash_outflow": fp,
            "interest_cash_outflow": fi,
            "noncash_rou_additions": ra,
            "total_cash_outflow": op + fp + fi,
        }

    def chk_shortterm_exempt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        names = ("base_term_months", "renewal_months", "renewal_certain", "purchase_option")
        miss = []
        for k in names:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        bt = u.int_in(d.get("base_term_months"), 1, 600)
        rm = u.int_in(d.get("renewal_months"), 1, 600)
        rn = d.get("renewal_certain")
        po = d.get("purchase_option")
        if bt is None or rm is None or type(rn) is not bool or type(po) is not bool:
            return u.inv(tid, "bad_value")
        eff = bt + (rm if rn else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "effective_term_months": eff,
            "short_term_exempt": eff <= 12 and not po,
            "purchase_option_present": po,
        }

    CHECK_FNS = {
        "fin-lease-asc842-rvg-shortfall": chk_rvg_shortfall,
        "fin-lease-asc842-rvg-vs-bpo-base": chk_rvg_vs_bpo,
        "fin-lease-asc842-sale-lease-fail": chk_failed_sale_leaseback,
        "fin-lease-asc842-scf-supplement": chk_scf_supplement,
        "fin-lease-asc842-shortterm-exempt": chk_shortterm_exempt,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Inventory receipt & issue log to FIFO, periodic/perpetual LIFO & WAVG COGS": "fin-gl-fifo-lifo-wavg-costing",
  "Prior vs current period TB + $/% materiality rules to required flux queue": "fin-gl-flux-materiality-thresh",
  "Self-insured medical/WC paid claims triangle to monthly IBNR accrual JE": "fin-gl-ibnr-lag-triangle-accrual",
  "Comparative BS + IS + non-cash & capex notes to indirect SCF (CFO/CFI/CFF)": "fin-gl-indirect-cashflow-bridge",
  "Multi-entity trial balances + IC matrix to reciprocal elimination & diffs": "fin-gl-interco-due-to-from-elim",
  "Square POS settlement CSV (sales, tax, tips, gift cards) to closing JE": "fin-gl-square-pos-tip-gift-je",
  "Corporate bank wire vs USDC/PYUSD mint-redeem ledger to 1:1 cash equiv": "fin-gl-stablecoin-usdc-1to1-tie",
  "Unreconciled bank-vs-book open items across 3 closes to stale escalation": "fin-gl-stale-bank-recon-escalate",
  "BOM standard vs actual qty/price & labor hours/rate to PPV & efficiency JE": "fin-gl-std-cost-variance-decomp",
  "Shareholder cap ledger + split/reverse-split ratio to fractional cash-in-lieu": "fin-gl-stock-split-cash-in-lieu",
  "Operating lease payment stream, escalations & IBR to ROU/liability sched": "fin-lease-asc842-operating-sched",
  "Advance lease rent paid pre-commencement to Day-1 ROU without double-cnt": "fin-lease-asc842-prepaid-no-dup",
  "Gross vs triple-net real estate tax & insurance pass-throughs to var cost": "fin-lease-asc842-re-tax-ins-var",
  "Lease subledger schedules to risk-free-rate vs IBR policy-election audit": "fin-lease-asc842-rfr-vs-ibr-audit",
  "Impaired operating lease ROU carrying value to post-impairment amort": "fin-lease-asc842-rou-impair-360",
  "Equipment residual value guarantee max vs expected value to PV inclusion": "fin-lease-asc842-rvg-shortfall",
  "Lease residual guarantee vs reasonably-certain BPO to ROU dep life & base": "fin-lease-asc842-rvg-vs-bpo-base",
  "Failed sale-leaseback with fixed repurchase option to financing liab": "fin-lease-asc842-sale-lease-fail",
  "Operating vs finance lease cash/interest/ROU movements to SCF footnote": "fin-lease-asc842-scf-supplement",
  "Short-term equipment rentals (<=12m + renewal opts) to exemption audit": "fin-lease-asc842-shortterm-exempt"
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
