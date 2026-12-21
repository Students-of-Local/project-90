#!/usr/bin/env python3
"""Deterministic renderer for fin-gl-fifo-lifo-wavg-costing."""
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
    def fn_render_inv_cost(tid, d, u):
        bq = u.int_in(d.get("begin_qty"), 0, 1000000)
        bc = u.int_in(d.get("begin_unit_cost"), 0, 1000000000)
        if bq is None or bc is None:
            return u.inv(tid, "bad_val")
        txns = d.get("txns")
        if type(txns) is not list or not (1 <= len(txns) <= 200):
            return u.inv(tid, "bad_val")
        fifo_layers = [[bq, bc]] if bq > 0 else []
        lifo_layers = [[bq, bc]] if bq > 0 else []
        all_layers = [[bq, bc]] if bq > 0 else []
        purchases = 0
        onhand = bq
        sold = 0
        fifo_cogs = 0
        lifo_cogs = 0
        wavg_cogs = 0
        wq = bq
        wc = bq * bc
        for t in txns:
            if type(t) is not list or len(t) != 3:
                return u.inv(tid, "bad_val")
            kind = t[0]
            qty = u.int_in(t[1], 1, 1000000)
            cost = u.int_in(t[2], 0, 1000000000)
            if (kind != "buy" and kind != "sell") or qty is None or cost is None:
                return u.inv(tid, "bad_val")
            if kind == "buy":
                purchases += qty * cost
                onhand += qty
                fifo_layers.append([qty, cost])
                lifo_layers.append([qty, cost])
                all_layers.append([qty, cost])
                wq += qty
                wc += qty * cost
            else:
                if qty > onhand:
                    return u.inv(tid, "bad_val")
                onhand -= qty
                sold += qty
                rem = qty
                while rem > 0:
                    lay = fifo_layers[0]
                    take = lay[0] if lay[0] < rem else rem
                    fifo_cogs += take * lay[1]
                    lay[0] -= take
                    if lay[0] == 0:
                        fifo_layers.pop(0)
                    rem -= take
                rem = qty
                while rem > 0:
                    lay = lifo_layers[-1]
                    take = lay[0] if lay[0] < rem else rem
                    lifo_cogs += take * lay[1]
                    lay[0] -= take
                    if lay[0] == 0:
                        lifo_layers.pop()
                    rem -= take
                cogs_w = u.div_he(wc * qty, wq)
                wavg_cogs += cogs_w
                wc -= cogs_w
                wq -= qty
        periodic_cogs = 0
        if sold > 0:
            pl = [[q, c] for q, c in all_layers]
            rem = sold
            while rem > 0:
                lay = pl[-1]
                take = lay[0] if lay[0] < rem else rem
                periodic_cogs += take * lay[1]
                lay[0] -= take
                if lay[0] == 0:
                    pl.pop()
                rem -= take
        begin = bq * bc
        available = begin + purchases
        ending_fifo = available - fifo_cogs
        ending_lifo = available - lifo_cogs
        ending_wavg = available - wavg_cogs
        conserved = (
            begin + purchases == fifo_cogs + ending_fifo
            and begin + purchases == lifo_cogs + ending_lifo
            and begin + purchases == periodic_cogs + (available - periodic_cogs)
            and begin + purchases == wavg_cogs + ending_wavg
        )
        return {
            "task_id": tid,
            "status": "valid",
            "fifo_cogs": fifo_cogs,
            "lifo_cogs": lifo_cogs,
            "lifo_periodic_cogs": periodic_cogs,
            "wavg_cogs": wavg_cogs,
            "ending_fifo": ending_fifo,
            "ending_lifo": ending_lifo,
            "ending_wavg": ending_wavg,
            "purchases": purchases,
            "conserved": conserved,
        }

    def fn_render_flux_mat(tid, d, u):
        period = d.get("period")
        if period != "MoM" and period != "QoQ" and period != "YoY":
            return u.inv(tid, "bad_val")
        rows = d.get("rows")
        if type(rows) is not list or not (1 <= len(rows) <= 100):
            return u.inv(tid, "bad_val")
        abs_thresh = u.int_in(d.get("abs_thresh"), 0, 1000000000000)
        pct_thresh = u.int_in(d.get("pct_thresh_bps"), 0, 100000000)
        if abs_thresh is None or pct_thresh is None:
            return u.inv(tid, "bad_val")
        lines = []
        flagged = []
        for row in rows:
            if type(row) is not list or len(row) != 4:
                return u.inv(tid, "bad_val")
            acct = u.str_id(row[0])
            fs = row[1]
            if acct is None or (fs != "BS" and fs != "IS"):
                return u.inv(tid, "bad_val")
            prior = u.int_in(row[2], -1000000000000, 1000000000000)
            curr = u.int_in(row[3], -1000000000000, 1000000000000)
            if prior is None or curr is None:
                return u.inv(tid, "bad_val")
            delta = curr - prior
            abs_delta = delta if delta >= 0 else -delta
            if prior == 0:
                pct_bps = None
                pct_hit = delta != 0
            else:
                abs_prior = prior if prior >= 0 else -prior
                pct_bps = u.div_he(delta * 10000, abs_prior)
                pct_hit = abs_delta * 10000 >= pct_thresh * abs_prior
            flag = bool(abs_delta >= abs_thresh and pct_hit)
            if flag:
                flagged.append(acct)
            lines.append({
                "acct": acct,
                "fs": fs,
                "delta": delta,
                "pct_bps": pct_bps,
                "flag": flag,
            })
        flagged.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "lines": lines,
            "flagged": flagged,
            "flagged_count": len(flagged),
        }

    def fn_render_ibnr_acc(tid, d, u):
        tri = d.get("triangle")
        if type(tri) is not list or not (1 <= len(tri) <= 8):
            return u.inv(tid, "bad_val")
        paid = u.int_in(d.get("paid_to_date"), 0, 1000000000000000)
        prior = u.int_in(d.get("prior_ibnr"), -1000000000000000, 1000000000000000)
        if paid is None or prior is None:
            return u.inv(tid, "bad_val")
        clean = []
        width = 0
        for row in tri:
            if type(row) is not list or not (1 <= len(row) <= 8):
                return u.inv(tid, "bad_val")
            vals = []
            for x in row:
                v = u.int_in(x, 0, 1000000000000)
                if v is None:
                    return u.inv(tid, "bad_val")
                vals.append(v)
            if len(vals) > width:
                width = len(vals)
            clean.append(vals)
        factors = []
        for j in range(width - 1):
            cur_sum = 0
            next_sum = 0
            for row in clean:
                if len(row) > j + 1:
                    cur_sum += row[j]
                    next_sum += row[j + 1]
            if cur_sum == 0:
                if next_sum != 0:
                    return u.inv(tid, "bad_val")
                f = 1000000
            else:
                f = u.div_he(next_sum * 1000000, cur_sum)
            factors.append(f)
        ultimate = 0
        for row in clean:
            idx = len(row) - 1
            val = row[idx]
            for j in range(idx, width - 1):
                val = u.div_he(val * factors[j], 1000000)
            ultimate += val
        ibnr = ultimate - paid
        accrual = ibnr - prior
        return {
            "task_id": tid,
            "status": "valid",
            "factors_ppm": factors,
            "ultimate": ultimate,
            "paid_to_date": paid,
            "ibnr": ibnr,
            "prior_ibnr": prior,
            "accrual_je": accrual,
            "balanced": ultimate - paid - ibnr == 0,
        }

    def fn_render_scf_bridge(tid, d, u):
        keys = (
            "cash_b", "cash_e", "ar_b", "ar_e", "inv_b", "inv_e", "ap_b", "ap_e",
            "ni", "da", "sbc", "capex", "debt_in", "debt_out", "eq_in", "div",
        )
        v = {}
        for k in keys:
            x = u.int_in(d.get(k), -1000000000000000, 1000000000000000)
            if x is None:
                return u.inv(tid, "bad_val")
            v[k] = x
        cfo = (
            v["ni"] + v["da"] + v["sbc"]
            - (v["ar_e"] - v["ar_b"])
            - (v["inv_e"] - v["inv_b"])
            + (v["ap_e"] - v["ap_b"])
        )
        cfi = -v["capex"]
        cff = v["debt_in"] - v["debt_out"] + v["eq_in"] - v["div"]
        net_change = cfo + cfi + cff
        delta_cash = v["cash_e"] - v["cash_b"]
        return {
            "task_id": tid,
            "status": "valid",
            "cfo": cfo,
            "cfi": cfi,
            "cff": cff,
            "net_change": net_change,
            "delta_cash": delta_cash,
            "tied": net_change == delta_cash,
        }

    def fn_render_interco_elim(tid, d, u):
        ents = d.get("entities")
        rows = d.get("rows")
        if type(ents) is not list or not (2 <= len(ents) <= 5):
            return u.inv(tid, "bad_val")
        ent_set = set()
        for e in ents:
            s = u.str_id(e)
            if s is None or s in ent_set:
                return u.inv(tid, "bad_val")
            ent_set.add(s)
        if type(rows) is not list or not (1 <= len(rows) <= 30):
            return u.inv(tid, "bad_val")
        book = {}
        pair_set = set()
        for row in rows:
            if type(row) is not list or len(row) != 6:
                return u.inv(tid, "bad_val")
            a = u.str_id(row[0])
            b = u.str_id(row[1])
            if a is None or b is None or a not in ent_set or b not in ent_set or a == b:
                return u.inv(tid, "bad_val")
            amts = []
            for x in row[2:]:
                v = u.int_in(x, -1000000000000000, 1000000000000000)
                if v is None:
                    return u.inv(tid, "bad_val")
                amts.append(v)
            key = (a, b)
            if key in book:
                return u.inv(tid, "bad_val")
            book[key] = tuple(amts)
            pair_set.add((a, b) if a < b else (b, a))
        jes = []
        diffs = []
        oob = []
        debits = 0
        credits = 0
        for a, b in sorted(pair_set):
            df_ab, dt_ab, rev_ab, cogs_ab = book.get((a, b), (0, 0, 0, 0))
            df_ba, dt_ba, rev_ba, cogs_ba = book.get((b, a), (0, 0, 0, 0))
            d1 = df_ab - dt_ba
            d2 = dt_ab - df_ba
            d3 = rev_ab - cogs_ba
            d4 = rev_ba - cogs_ab
            if d1 or d2 or d3 or d4:
                pid = a + "|" + b
                oob.append(pid)
                diffs.append([pid, d1, d2, d3, d4])
            entries = (
                ("DT:" + b + "->" + a, "DF:" + a + "->" + b, df_ab),
                ("DT:" + a + "->" + b, "DF:" + b + "->" + a, df_ba),
                ("ICREV:" + a + "->" + b, "ICCOGS:" + b + "->" + a, rev_ab),
                ("ICREV:" + b + "->" + a, "ICCOGS:" + a + "->" + b, rev_ba),
            )
            for deb, cred, amt in entries:
                jes.append([deb, cred, amt])
                debits += amt
                credits += amt
        return {
            "task_id": tid,
            "status": "valid",
            "elim_jes": jes,
            "diffs": diffs,
            "out_of_balance": oob,
            "total_debits": debits,
            "total_credits": credits,
            "plug": debits - credits,
            "balanced": debits == credits,
        }

    RENDER_FNS = {
        "fin-gl-fifo-lifo-wavg-costing": fn_render_inv_cost,
        "fin-gl-flux-materiality-thresh": fn_render_flux_mat,
        "fin-gl-ibnr-lag-triangle-accrual": fn_render_ibnr_acc,
        "fin-gl-indirect-cashflow-bridge": fn_render_scf_bridge,
        "fin-gl-interco-due-to-from-elim": fn_render_interco_elim,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_pos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [f for f in ("business_date",) if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        bdate = u.parse_date(d.get("business_date"))
        if bdate is None:
            return u.inv(tid, "bad_date")
        rows = None
        if "pos_rows" in d and d.get("pos_rows") is not None:
            raw_rows = d.get("pos_rows")
            if not isinstance(raw_rows, list):
                return u.inv(tid, "bad_rows")
            rows = []
            for row in raw_rows:
                if not isinstance(row, list) or len(row) != 8:
                    return u.inv(tid, "bad_row")
                if not isinstance(row[0], str):
                    return u.inv(tid, "bad_date")
                rd = u.parse_date(row[0])
                if rd is None:
                    return u.inv(tid, "bad_date")
                if rd != bdate:
                    return u.inv(tid, "date_mismatch")
                vals = []
                for idx in (1, 2, 3, 4, 5, 6):
                    v = u.int_in(row[idx], 0, 10 ** 12)
                    if v is None:
                        return u.inv(tid, "bad_int")
                    vals.append(v)
                if not isinstance(row[7], bool):
                    return u.inv(tid, "bad_bool")
                if not row[7]:
                    return u.inv(tid, "unposted_row")
                rows.append(vals)
        elif "pos_csv" in d and d.get("pos_csv") is not None:
            raw = d.get("pos_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            hdr = (
                "business_date", "gross_sales_cents", "sales_tax_cents", "tips_cents",
                "gift_card_cents", "fees_cents", "deposit_cents", "posted",
            )
            parsed = u.parse_csv(raw, hdr, max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            rows = []
            for row in parsed:
                if not isinstance(row, list) or len(row) != 8:
                    return u.inv(tid, "bad_row")
                if not isinstance(row[0], str):
                    return u.inv(tid, "bad_date")
                rd = u.parse_date(row[0])
                if rd is None:
                    return u.inv(tid, "bad_date")
                if rd != bdate:
                    return u.inv(tid, "date_mismatch")
                vals = []
                for idx in (1, 2, 3, 4, 5, 6):
                    cell = row[idx]
                    if not isinstance(cell, str):
                        return u.inv(tid, "bad_int")
                    v = u.csv_int(cell, 0, 10 ** 12)
                    if v is None:
                        return u.inv(tid, "bad_int")
                    vals.append(v)
                if not isinstance(row[7], str):
                    return u.inv(tid, "bad_bool")
                posted = u.csv_bool(row[7])
                if posted is None:
                    return u.inv(tid, "bad_bool")
                if not posted:
                    return u.inv(tid, "unposted_row")
                rows.append(vals)
        else:
            return u.need(tid, ["pos_rows"])
        if not rows:
            return u.need(tid, ["pos_rows"])
        sums = [0, 0, 0, 0, 0, 0]
        for r in rows:
            for i in range(6):
                sums[i] += r[i]
        gross, tax, tips, gift, fees, deposit = sums
        expected = gross + tax + tips - gift - fees
        if deposit != expected:
            return u.inv(tid, "deposit_mismatch")
        debits = deposit + fees + gift
        credits = gross + tax + tips
        if debits != credits:
            return u.inv(tid, "unbalanced")
        je = [
            {"account": "Cash Clearing", "debit_cents": deposit, "credit_cents": 0},
            {"account": "Processing Fees Expense", "debit_cents": fees, "credit_cents": 0},
            {"account": "Gift Card Liability", "debit_cents": gift, "credit_cents": 0},
            {"account": "Sales Revenue", "debit_cents": 0, "credit_cents": gross},
            {"account": "Sales Tax Payable", "debit_cents": 0, "credit_cents": tax},
            {"account": "Tips Payable", "debit_cents": 0, "credit_cents": tips},
        ]
        return {
            "task_id": tid, "status": "valid", "business_date": bdate.isoformat(),
            "totals": {
                "gross_sales_cents": gross, "sales_tax_cents": tax, "tips_cents": tips,
                "gift_card_cents": gift, "fees_cents": fees, "deposit_cents": deposit,
            },
            "journal_entries": je,
            "total_debits_cents": debits, "total_credits_cents": credits, "balanced": True,
        }

    def fn_render_stable(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = (
            "date", "wire_cents", "m_usdc_cents", "r_usdc_cents",
            "m_pyusd_cents", "r_pyusd_cents", "w_usdc_cents", "w_pyusd_cents", "fee_cents",
        )
        missing = [f for f in req if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        dt = u.parse_date(d.get("date"))
        if dt is None:
            return u.inv(tid, "bad_date")
        vals = {}
        for f in ("wire_cents", "m_usdc_cents", "r_usdc_cents", "m_pyusd_cents",
                  "r_pyusd_cents", "w_usdc_cents", "w_pyusd_cents", "fee_cents"):
            v = u.int_in(d.get(f), 0, 10 ** 15)
            if v is None:
                return u.inv(tid, "bad_int")
            vals[f] = v
        wire = vals["wire_cents"]
        mus = vals["m_usdc_cents"]
        rus = vals["r_usdc_cents"]
        mpy = vals["m_pyusd_cents"]
        rpy = vals["r_pyusd_cents"]
        wus = vals["w_usdc_cents"]
        wpy = vals["w_pyusd_cents"]
        fee = vals["fee_cents"]
        minted = mus + mpy
        redeemed = rus + rpy
        net = minted - redeemed
        wallet = wus + wpy
        if net < 0:
            return u.inv(tid, "negative_issuance")
        if wallet != net:
            return u.inv(tid, "wallet_mismatch")
        if wire - fee != net:
            return u.inv(tid, "par_mismatch")
        je = [
            {"account": "USDC Custody Wallet", "debit_cents": wus, "credit_cents": 0},
            {"account": "PYUSD Custody Wallet", "debit_cents": wpy, "credit_cents": 0},
            {"account": "Stablecoin Fee Expense", "debit_cents": fee, "credit_cents": 0},
            {"account": "Bank Cash", "debit_cents": 0, "credit_cents": wire},
        ]
        return {
            "task_id": tid, "status": "valid", "date": dt.isoformat(),
            "wire_cents": wire, "m_usdc_cents": mus, "r_usdc_cents": rus,
            "m_pyusd_cents": mpy, "r_pyusd_cents": rpy, "w_usdc_cents": wus,
            "w_pyusd_cents": wpy, "fee_cents": fee, "net_issuance_cents": net,
            "par_redemption_ratio": "1:1", "journal_entries": je,
            "total_debits_cents": wire, "total_credits_cents": wire, "balanced": True,
        }

    def fn_render_recon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [f for f in ("close_date", "items") if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        cd = u.parse_date(d.get("close_date"))
        if cd is None:
            return u.inv(tid, "bad_date")
        items = d.get("items")
        if not isinstance(items, list):
            return u.inv(tid, "bad_items")
        seen = set()
        open_count = 0
        resolved_count = 0
        b0 = b31 = b61 = 0
        flagged = []
        for item in items:
            if not isinstance(item, list) or len(item) != 4:
                return u.inv(tid, "bad_item")
            iid = u.str_id(item[0])
            if iid is None:
                return u.inv(tid, "bad_item_id")
            if iid in seen:
                return u.inv(tid, "duplicate_item")
            seen.add(iid)
            if not isinstance(item[1], str):
                return u.inv(tid, "bad_date")
            od = u.parse_date(item[1])
            if od is None:
                return u.inv(tid, "bad_date")
            amt = u.int_in(item[2], 0, 10 ** 15)
            if amt is None:
                return u.inv(tid, "bad_int")
            st = item[3]
            if not isinstance(st, str) or (st != "open" and st != "resolved"):
                return u.inv(tid, "bad_status")
            age = (cd - od).days
            if age < 0:
                return u.inv(tid, "future_date")
            if st == "resolved":
                resolved_count += 1
            else:
                open_count += 1
                if age <= 30:
                    b0 += amt
                elif age <= 60:
                    b31 += amt
                else:
                    b61 += amt
                    flagged.append({
                        "item_id": iid, "opened_date": od.isoformat(),
                        "age_days": age, "amount_cents": amt,
                    })
        flagged.sort(key=lambda x: x["item_id"])
        return {
            "task_id": tid, "status": "valid", "close_date": cd.isoformat(),
            "open_count": open_count, "resolved_count": resolved_count,
            "stale_count": len(flagged),
            "aging_sums": {
                "0_30_cents": b0, "31_60_cents": b31,
                "over_60_cents": b61, "total_open_cents": b0 + b31 + b61,
            },
            "flagged_items": flagged, "escalation_required": len(flagged) > 0,
        }

    def fn_render_variance(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = (
            "lot_id", "std_qty", "act_qty", "std_price_c", "act_price_c",
            "std_hours", "act_hours", "std_rate_c", "act_rate_c",
        )
        missing = [f for f in req if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        lot = u.str_id(d.get("lot_id"))
        if lot is None:
            return u.inv(tid, "bad_lot_id")
        vals = {}
        for f in req[1:]:
            v = u.int_in(d.get(f), 0, 10 ** 12)
            if v is None:
                return u.inv(tid, "bad_int")
            vals[f] = v
        sq = vals["std_qty"]
        aq = vals["act_qty"]
        sp = vals["std_price_c"]
        ap = vals["act_price_c"]
        sh = vals["std_hours"]
        ah = vals["act_hours"]
        sr = vals["std_rate_c"]
        ar = vals["act_rate_c"]
        ppv = (ap - sp) * aq
        usage = (aq - sq) * sp
        rate_v = (ar - sr) * ah
        eff = (ah - sh) * sr
        total_var = ppv + usage + rate_v + eff
        actual = aq * ap + ah * ar
        std = sq * sp + sh * sr
        if total_var != actual - std:
            return u.inv(tid, "variance_proof_failed")
        entries = [{"account": "Work in Process Inventory", "debit_cents": std, "credit_cents": 0}]
        dr = std
        cr = actual
        for name, v in (
            ("Purchase Price Variance", ppv), ("Material Usage Variance", usage),
            ("Labor Rate Variance", rate_v), ("Labor Efficiency Variance", eff),
        ):
            if v >= 0:
                entries.append({"account": name, "debit_cents": v, "credit_cents": 0})
                dr += v
            else:
                entries.append({"account": name, "debit_cents": 0, "credit_cents": -v})
                cr += -v
        entries.append({"account": "Accounts Payable and Payroll Clearing", "debit_cents": 0, "credit_cents": actual})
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
            "total_variance_cents": total_var, "journal_entries": entries,
            "total_debits_cents": dr, "total_credits_cents": cr, "balanced": True,
        }

    def fn_render_split(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("record_date", "split_num", "split_den", "price_c", "par_c", "holders")
        missing = [f for f in req if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        rd = u.parse_date(d.get("record_date"))
        if rd is None:
            return u.inv(tid, "bad_date")
        num = u.int_in(d.get("split_num"), 1, 10 ** 9)
        den = u.int_in(d.get("split_den"), 1, 10 ** 9)
        price = u.int_in(d.get("price_c"), 0, 10 ** 15)
        par = u.int_in(d.get("par_c"), 0, 10 ** 15)
        if num is None or den is None or price is None or par is None:
            return u.inv(tid, "bad_int")
        holders = d.get("holders")
        if not isinstance(holders, list) or len(holders) == 0:
            return u.inv(tid, "bad_holders")
        seen = set()
        rows = []
        total_pre = 0
        total_post = 0
        sum_rem = 0
        total_cil = 0
        for h in holders:
            if not isinstance(h, list) or len(h) != 2:
                return u.inv(tid, "bad_holder")
            hid = u.str_id(h[0])
            if hid is None:
                return u.inv(tid, "bad_holder_id")
            if hid in seen:
                return u.inv(tid, "duplicate_holder")
            seen.add(hid)
            sh = u.int_in(h[1], 0, 10 ** 15)
            if sh is None:
                return u.inv(tid, "bad_int")
            product = sh * num
            whole = product // den
            rem = product % den
            cil = u.div_he(price * rem, den)
            total_pre += sh
            total_post += whole
            sum_rem += rem
            total_cil += cil
            rows.append({
                "holder_id": hid, "pre_shares": sh, "post_shares": whole,
                "remainder_units": rem, "cash_in_lieu_cents": cil,
            })
        if total_post * den + sum_rem != total_pre * num:
            return u.inv(tid, "share_proof_failed")
        rows.sort(key=lambda x: x["holder_id"])
        new_par = u.div_he(par * den, num)
        return {
            "task_id": tid, "status": "valid", "record_date": rd.isoformat(),
            "split_num": num, "split_den": den, "price_c": price,
            "old_par_cents": par, "new_par_cents": new_par,
            "total_pre_shares": total_pre, "total_post_shares": total_post,
            "fractional_remainder_sum": sum_rem, "cash_in_lieu_cents": total_cil,
            "share_proof_ok": True, "holders": rows,
        }

    RENDER_FNS = {
        "fin-gl-square-pos-tip-gift-je": fn_render_pos,
        "fin-gl-stablecoin-usdc-1to1-tie": fn_render_stable,
        "fin-gl-stale-bank-recon-escalate": fn_render_recon,
        "fin-gl-std-cost-variance-decomp": fn_render_variance,
        "fin-gl-stock-split-cash-in-lieu": fn_render_split,
    }

    def _pos_csv_held():
        h = "business_date,gross_sales_cents,sales_tax_cents,tips_cents,gift_card_cents,fees_cents,deposit_cents,posted"
        return h + "\n2026-04-02,120000,8700,1800,2500,350,127650,true\n"
    return RENDER_FNS


def _init_b2():
    def r1(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("entity_id", "payments_csv", "ibr_bp")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("entity_id")) is None:
            return u.inv(tid, "invalid_input")
        ibr = u.int_in(d.get("ibr_bp"), 0, 100000)
        raw = d.get("payments_csv")
        if ibr is None or not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("year", "payment"), max_rows=50)
        if not rows:
            return u.inv(tid, "invalid_input")
        pays = []
        for r in rows:
            if not isinstance(r, list) or len(r) != 2:
                return u.inv(tid, "invalid_input")
            y = u.csv_int(r[0], 1, 100)
            p = u.csv_int(r[1], 0, 1000000000000)
            if y is None or p is None or y != len(pays) + 1:
                return u.inv(tid, "invalid_input")
            pays.append(p)
        n = len(pays)
        bals = []
        for t in range(n + 1):
            s = 0
            for j in range(t, n):
                k = j + 1 - t
                s += u.div_he(pays[j] * (10000 ** k), (10000 + ibr) ** k)
            bals.append(s)
        total = sum(pays)
        sl = u.div_he(total, n)
        sched = []
        rou = bals[0]
        for t in range(1, n + 1):
            b0 = bals[t - 1]
            b1 = bals[t]
            prin = b0 - b1
            intr = pays[t - 1] - prin
            am = rou if t == n else sl - intr
            rend = rou - am
            sched.append({"year": t, "payment_cents": pays[t - 1], "interest_cents": intr,
                          "principal_cents": prin, "ending_liability_cents": b1,
                          "rou_amortization_cents": am, "ending_rou_cents": rend})
            rou = rend
        return {"task_id": tid, "status": "valid", "day1_pv_liability_cents": bals[0],
                "total_payments_cents": total, "straight_line_cost_cents": sl,
                "schedule": sched, "ending_liability_cents": bals[n],
                "ending_rou_cents": rou, "ties_zero": bals[n] == 0 and rou == 0}

    def r2(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("entity_id", "prepaid_cents", "remaining_payments_csv", "ibr_bp")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("entity_id")) is None:
            return u.inv(tid, "invalid_input")
        pre = u.int_in(d.get("prepaid_cents"), 0, 1000000000000)
        ibr = u.int_in(d.get("ibr_bp"), 0, 100000)
        raw = d.get("remaining_payments_csv")
        if pre is None or ibr is None or not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("year", "payment"), max_rows=50)
        if not rows:
            return u.inv(tid, "invalid_input")
        pays = []
        for r in rows:
            if not isinstance(r, list) or len(r) != 2:
                return u.inv(tid, "invalid_input")
            y = u.csv_int(r[0], 1, 100)
            p = u.csv_int(r[1], 0, 1000000000000)
            if y is None or p is None or y != len(pays) + 1:
                return u.inv(tid, "invalid_input")
            pays.append(p)
        pv = 0
        for j in range(len(pays)):
            k = j + 1
            pv += u.div_he(pays[j] * (10000 ** k), (10000 + ibr) ** k)
        rou = pv + pre
        return {"task_id": tid, "status": "valid", "day1_liability_cents": pv,
                "prepaid_cents": pre, "day1_rou_cents": rou,
                "prepaid_in_liability_cents": 0, "tie_delta_cents": rou - pv - pre,
                "total_future_payments_cents": sum(pays), "ending_liability_cents": 0,
                "tie_zero": rou - pv - pre == 0}

    def r3(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("entity_id", "payments_csv", "ibr_bp")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("entity_id")) is None:
            return u.inv(tid, "invalid_input")
        ibr = u.int_in(d.get("ibr_bp"), 0, 100000)
        raw = d.get("payments_csv")
        if ibr is None or not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("year", "payment", "tax", "insurance"), max_rows=50)
        if not rows:
            return u.inv(tid, "invalid_input")
        fixed = []
        var = []
        gross = []
        for i, r in enumerate(rows):
            if not isinstance(r, list) or len(r) != 4:
                return u.inv(tid, "invalid_input")
            y = u.csv_int(r[0], 1, 100)
            pay = u.csv_int(r[1], 0, 1000000000000)
            tax = u.csv_int(r[2], 0, 1000000000000)
            ins = u.csv_int(r[3], 0, 1000000000000)
            if None in (y, pay, tax, ins) or y != i + 1 or tax + ins > pay:
                return u.inv(tid, "invalid_input")
            v = tax + ins
            fixed.append(pay - v)
            var.append(v)
            gross.append(pay)
        pv_fixed = 0
        pv_var = 0
        for j in range(len(fixed)):
            k = j + 1
            den = (10000 + ibr) ** k
            pv_fixed += u.div_he(fixed[j] * (10000 ** k), den)
            pv_var += u.div_he(var[j] * (10000 ** k), den)
        pv_gross = pv_fixed + pv_var
        return {"task_id": tid, "status": "valid",
                "fixed_payments_total_cents": sum(fixed),
                "variable_excluded_total_cents": sum(var),
                "gross_payments_total_cents": sum(gross),
                "day1_pv_liability_cents": pv_fixed,
                "excluded_pv_cents": pv_var, "gross_pv_cents": pv_gross,
                "tie_delta_cents": pv_gross - pv_fixed - pv_var, "tie_zero": True}

    def r4(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("entity_id", "leases_csv")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("entity_id")) is None:
            return u.inv(tid, "invalid_input")
        raw = d.get("leases_csv")
        if not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("lease_id", "asset_class", "election", "ibr_bp", "rfr_bp", "payment_cents", "term_years"), max_rows=50)
        if not rows:
            return u.inv(tid, "invalid_input")
        def pv(pay, term, rate):
            s = 0
            for k in range(1, term + 1):
                s += u.div_he(pay * (10000 ** k), (10000 + rate) ** k)
            return s
        classes = {}
        leases = []
        total_e = 0
        total_d = 0
        for r in rows:
            if not isinstance(r, list) or len(r) != 7:
                return u.inv(tid, "invalid_input")
            lid = u.str_id(r[0])
            cls = u.str_id(r[1])
            el = r[2] if isinstance(r[2], str) else None
            ib = u.csv_int(r[3], 0, 100000)
            rf = u.csv_int(r[4], 0, 100000)
            pay = u.csv_int(r[5], 0, 1000000000000)
            term = u.csv_int(r[6], 1, 50)
            if el not in ("rfr", "ibr") or None in (lid, cls, ib, rf, pay, term):
                return u.inv(tid, "invalid_input")
            er, ar = (rf, ib) if el == "rfr" else (ib, rf)
            pe = pv(pay, term, er)
            pa = pv(pay, term, ar)
            delta = pa - pe
            leases.append({"lease_id": lid, "asset_class": cls, "election": el,
                           "pv_elected_cents": pe, "pv_alt_cents": pa, "pv_delta_cents": delta})
            total_e += pe
            total_d += delta
            if cls not in classes:
                classes[cls] = set()
            classes[cls].add(el)
        mism = sorted([c for c, s in classes.items() if len(s) > 1])
        return {"task_id": tid, "status": "valid", "leases": leases,
                "mismatched_classes": mism, "class_policy_consistent": len(mism) == 0,
                "mismatch_count": len(mism), "total_pv_elected_cents": total_e,
                "total_pv_delta_cents": total_d}

    def r5(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        req = ("entity_id", "payments_csv", "carrying_value_cents", "impairment_cents", "ibr_bp")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("entity_id")) is None:
            return u.inv(tid, "invalid_input")
        carry = u.int_in(d.get("carrying_value_cents"), 0, 100000000000000)
        ibr = u.int_in(d.get("ibr_bp"), 0, 100000)
        raw = d.get("payments_csv")
        if carry is None or ibr is None or not isinstance(raw, str):
            return u.inv(tid, "invalid_input")
        imp = u.int_in(d.get("impairment_cents"), 0, carry)
        if imp is None:
            return u.inv(tid, "invalid_input")
        rows = u.parse_csv(raw, ("year", "payment"), max_rows=50)
        if not rows:
            return u.inv(tid, "invalid_input")
        pays = []
        for r in rows:
            if not isinstance(r, list) or len(r) != 2:
                return u.inv(tid, "invalid_input")
            y = u.csv_int(r[0], 1, 100)
            p = u.csv_int(r[1], 0, 1000000000000)
            if y is None or p is None or y != len(pays) + 1:
                return u.inv(tid, "invalid_input")
            pays.append(p)
        n = len(pays)
        bals = []
        for t in range(n + 1):
            s = 0
            for j in range(t, n):
                k = j + 1 - t
                s += u.div_he(pays[j] * (10000 ** k), (10000 + ibr) ** k)
            bals.append(s)
        post = carry - imp
        per = u.div_he(post, n)
        sched = []
        rou = post
        for t in range(1, n + 1):
            b0 = bals[t - 1]
            b1 = bals[t]
            prin = b0 - b1
            intr = pays[t - 1] - prin
            am = rou if t == n else per
            rend = rou - am
            sched.append({"year": t, "liability_begin_cents": b0, "interest_cents": intr,
                          "payment_cents": pays[t - 1], "principal_cents": prin,
                          "ending_liability_cents": b1, "rou_begin_cents": rou,
                          "rou_amortization_cents": am, "ending_rou_cents": rend})
            rou = rend
        return {"task_id": tid, "status": "valid", "carrying_value_cents": carry,
                "impairment_cents": imp, "post_impairment_rou_cents": post,
                "day1_liability_cents": bals[0], "schedule": sched,
                "ending_liability_cents": bals[n], "ending_rou_cents": rou,
                "ties_zero": bals[n] == 0 and rou == 0}

    RENDER_FNS = {
        "fin-lease-asc842-operating-sched": r1,
        "fin-lease-asc842-prepaid-no-dup": r2,
        "fin-lease-asc842-re-tax-ins-var": r3,
        "fin-lease-asc842-rfr-vs-ibr-audit": r4,
        "fin-lease-asc842-rou-impair-360": r5,
    }
    return RENDER_FNS


def _init_b3():
    def fn_rvg_shortfall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("fair_value", "pv_payments", "max_rvg", "expected_rvg")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        fv = u.int_in(d.get("fair_value"), 1, 10**15)
        pv = u.int_in(d.get("pv_payments"), 0, 10**15)
        mx = u.int_in(d.get("max_rvg"), 0, 10**15)
        ex = u.int_in(d.get("expected_rvg"), 0, 10**15)
        if fv is None or pv is None or mx is None or ex is None:
            return u.inv(tid, "bad_value")
        if ex > mx:
            return u.inv(tid, "bad_value")
        fin = (pv + mx) * 100 >= fv * 90
        return {
            "task_id": tid,
            "status": "valid",
            "day1_liability": pv + ex,
            "finance_lease": fin,
            "rvg_in_liability": ex,
            "rvg_in_classification_test": mx,
        }

    def fn_rvg_vs_bpo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("bpo_certain", "lease_term_months", "economic_life_months", "rou_cost", "rvg_included")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        bpo = d.get("bpo_certain")
        if type(bpo) is not bool:
            return u.inv(tid, "bad_value")
        lt = u.int_in(d.get("lease_term_months"), 1, 600)
        el = u.int_in(d.get("economic_life_months"), 1, 1200)
        rc = u.int_in(d.get("rou_cost"), 0, 10**15)
        rv = u.int_in(d.get("rvg_included"), 0, 10**15)
        if lt is None or el is None or rc is None or rv is None:
            return u.inv(tid, "bad_value")
        if rv > rc:
            return u.inv(tid, "bad_value")
        if bpo:
            horizon = el
            rvg_liab = 0
            base = rc - rv
        else:
            horizon = lt
            rvg_liab = rv
            base = rc
        mdep = u.div_he(base, horizon)
        return {
            "task_id": tid,
            "status": "valid",
            "bpo_certain": bpo,
            "depreciation_horizon_months": horizon,
            "rvg_in_liability": rvg_liab,
            "depreciable_base": base,
            "monthly_depreciation": mdep,
        }

    def fn_failed_sale_leaseback(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("proceeds", "asset_carrying_amount", "annual_rate_bps", "monthly_payment")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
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

    def fn_scf_supplement(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("operating_lease_payment", "finance_principal_paid", "finance_interest_paid", "rou_additions")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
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

    def fn_shortterm_exempt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("base_term_months", "renewal_months", "renewal_certain", "purchase_option")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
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

    RENDER_FNS = {
        "fin-lease-asc842-rvg-shortfall": fn_rvg_shortfall,
        "fin-lease-asc842-rvg-vs-bpo-base": fn_rvg_vs_bpo,
        "fin-lease-asc842-sale-lease-fail": fn_failed_sale_leaseback,
        "fin-lease-asc842-scf-supplement": fn_scf_supplement,
        "fin-lease-asc842-shortterm-exempt": fn_shortterm_exempt,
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
