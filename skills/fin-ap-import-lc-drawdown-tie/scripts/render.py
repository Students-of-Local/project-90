#!/usr/bin/env python3
"""Deterministic renderer for fin-ap-import-lc-drawdown-tie."""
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
  "fin-ap-import-lc-drawdown-tie": "fin-ap-import-lc-drawdown-tie",
  "fin-ap-ofac-sdn-vendor-screen": "fin-ap-ofac-sdn-vendor-screen",
  "fin-ap-payment-run-cash-budget": "fin-ap-payment-run-cash-budget",
  "fin-ar-agency-recovery-split": "fin-ar-agency-recovery-split",
  "fin-ar-annual-uplift-renew-csv": "fin-ar-annual-uplift-renew-csv",
  "fin-ar-autopay-nacha-ppd-batch": "fin-ar-autopay-nacha-ppd-batch",
  "fin-ar-borrowing-base-ar-inelig": "fin-ar-borrowing-base-ar-inelig",
  "fin-ar-concentration-asc275-pct": "fin-ar-concentration-asc275-pct",
  "fin-ar-involuntary-churn-retry": "fin-ar-involuntary-churn-retry",
  "fin-ar-ma-escrow-holdback-claim": "fin-ar-ma-escrow-holdback-claim",
  "fin-fa-server-refresh-lease-buy": "fin-fa-server-refresh-lease-buy",
  "fin-fpa-2d-sensitivity-grid-mat": "fin-fpa-2d-sensitivity-grid-mat",
  "fin-fpa-abc-activity-costing": "fin-fpa-abc-activity-costing",
  "fin-fpa-altman-z-score-distress": "fin-fpa-altman-z-score-distress",
  "fin-fpa-apv-tax-shield-valuation": "fin-fpa-apv-tax-shield-valuation",
  "fin-fpa-cloud-finops-unit-cost": "fin-fpa-cloud-finops-unit-cost",
  "fin-fpa-constant-curr-pl-bridge": "fin-fpa-constant-curr-pl-bridge",
  "fin-fpa-construction-margin-fade": "fin-fpa-construction-margin-fade",
  "fin-fpa-consulting-util-realize": "fin-fpa-consulting-util-realize",
  "fin-fpa-cre-proforma-noi-irr": "fin-fpa-cre-proforma-noi-irr"
}
REQ_FIELDS = {
  "fin-ap-import-lc-drawdown-tie": [
    "lc_cents",
    "expiry_date",
    "ship_date",
    "partial_allowed",
    "tolerance_bp",
    "invoice_cents",
    "issue_fee_cents",
    "negotiation_fee_cents"
  ],
  "fin-ap-ofac-sdn-vendor-screen": [
    "payee_name",
    "payee_tax_id",
    "payee_country",
    "sdn_name",
    "sdn_aliases",
    "sdn_tax_id",
    "sdn_country"
  ],
  "fin-ap-payment-run-cash-budget": [
    "cash_cap_cents",
    "invoices"
  ],
  "fin-ar-agency-recovery-split": [
    "placed_cents",
    "contingency_bp"
  ],
  "fin-ar-annual-uplift-renew-csv": [
    "customer_id",
    "arr_cents",
    "cpi_bp",
    "cap_bp",
    "renewal_date",
    "notice_cutoff_date",
    "notice_received",
    "notice_date"
  ],
  "fin-ar-autopay-nacha-ppd-batch": [
    "mandates",
    "max_retry",
    "invoice_total"
  ],
  "fin-ar-borrowing-base-ar-inelig": [
    "rows"
  ],
  "fin-ar-concentration-asc275-pct": [
    "customers"
  ],
  "fin-ar-involuntary-churn-retry": [
    "attempts"
  ],
  "fin-ar-ma-escrow-holdback-claim": [
    "principal",
    "interest",
    "claims",
    "sellers"
  ],
  "fin-fa-server-refresh-lease-buy": [
    "cost_cents",
    "salvage_cents",
    "tax_rate_bps",
    "discount_rate_bps",
    "lease_payment_cents",
    "lease_months"
  ],
  "fin-fpa-2d-sensitivity-grid-mat": [
    "base_fcf_cents",
    "base_wacc_bps",
    "base_growth_bps",
    "x_wacc_bps",
    "y_growth_bps"
  ],
  "fin-fpa-abc-activity-costing": [
    "pool_setup_cents",
    "pool_order_cents",
    "total_setups",
    "total_orders",
    "sku_ids",
    "sku_setups",
    "sku_orders"
  ],
  "fin-fpa-altman-z-score-distress": [
    "wc_cents",
    "re_cents",
    "ebit_cents",
    "mkt_eq_cents",
    "book_eq_cents",
    "liab_cents",
    "assets_cents",
    "sales_cents"
  ],
  "fin-fpa-apv-tax-shield-valuation": [
    "fcff",
    "debt",
    "tv_cents",
    "tax_bps",
    "ru_bps",
    "kd_bps",
    "distress_cents"
  ],
  "fin-fpa-cloud-finops-unit-cost": [
    "month"
  ],
  "fin-fpa-constant-curr-pl-bridge": [
    "period",
    "rows"
  ],
  "fin-fpa-construction-margin-fade": [
    "quarter",
    "jobs"
  ],
  "fin-fpa-consulting-util-realize": [
    "period",
    "consultants"
  ],
  "fin-fpa-cre-proforma-noi-irr": [
    "deal",
    "rents",
    "vac",
    "opex",
    "capex",
    "price",
    "loan",
    "rate",
    "amort",
    "hold",
    "exit_cap"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-ap-import-lc-drawdown-tie": [
    "expiry_date",
    "invoice_cents",
    "issue_fee_cents",
    "lc_cents",
    "negotiation_fee_cents",
    "partial_allowed",
    "ship_date",
    "tolerance_bp"
  ],
  "fin-ap-ofac-sdn-vendor-screen": [
    "payee_country",
    "payee_name",
    "payee_tax_id",
    "sdn_aliases",
    "sdn_country",
    "sdn_name",
    "sdn_tax_id"
  ],
  "fin-ap-payment-run-cash-budget": [
    "cash_cap_cents",
    "invoices"
  ],
  "fin-ar-agency-recovery-split": [
    "contingency_bp",
    "placed_cents",
    "remittances",
    "remittances_csv"
  ],
  "fin-ar-annual-uplift-renew-csv": [
    "arr_cents",
    "cap_bp",
    "cpi_bp",
    "customer_id",
    "notice_cutoff_date",
    "notice_date",
    "notice_received",
    "renewal_date"
  ],
  "fin-ar-autopay-nacha-ppd-batch": [
    "invoice_total",
    "mandates",
    "max_retry"
  ],
  "fin-ar-borrowing-base-ar-inelig": [
    "rows"
  ],
  "fin-ar-concentration-asc275-pct": [
    "customers"
  ],
  "fin-ar-involuntary-churn-retry": [
    "attempts"
  ],
  "fin-ar-ma-escrow-holdback-claim": [
    "claims",
    "interest",
    "principal",
    "sellers"
  ],
  "fin-fa-server-refresh-lease-buy": [
    "cost_cents",
    "discount_rate_bps",
    "lease_months",
    "lease_payment_cents",
    "salvage_cents",
    "tax_rate_bps"
  ],
  "fin-fpa-2d-sensitivity-grid-mat": [
    "base_fcf_cents",
    "base_growth_bps",
    "base_wacc_bps",
    "x_wacc_bps",
    "y_growth_bps"
  ],
  "fin-fpa-abc-activity-costing": [
    "pool_order_cents",
    "pool_setup_cents",
    "sku_ids",
    "sku_orders",
    "sku_setups",
    "total_orders",
    "total_setups"
  ],
  "fin-fpa-altman-z-score-distress": [
    "assets_cents",
    "book_eq_cents",
    "ebit_cents",
    "liab_cents",
    "mkt_eq_cents",
    "re_cents",
    "sales_cents",
    "wc_cents"
  ],
  "fin-fpa-apv-tax-shield-valuation": [
    "debt",
    "distress_cents",
    "fcff",
    "kd_bps",
    "ru_bps",
    "tax_bps",
    "tv_cents"
  ],
  "fin-fpa-cloud-finops-unit-cost": [
    "month",
    "spend_csv",
    "spend_items"
  ],
  "fin-fpa-constant-curr-pl-bridge": [
    "period",
    "rows"
  ],
  "fin-fpa-construction-margin-fade": [
    "jobs",
    "quarter"
  ],
  "fin-fpa-consulting-util-realize": [
    "consultants",
    "period"
  ],
  "fin-fpa-cre-proforma-noi-irr": [
    "amort",
    "capex",
    "deal",
    "exit_cap",
    "growth",
    "hold",
    "loan",
    "opex",
    "price",
    "rate",
    "rents",
    "vac"
  ]
}.items()}
CSV_MODES = {
  "fin-ar-agency-recovery-split": [
    "remittances",
    "remittances_csv"
  ],
  "fin-fpa-cloud-finops-unit-cost": [
    "spend_items",
    "spend_csv"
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
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def render_lc(tid, d, u):
        allowed = {"lc_cents", "expiry_date", "ship_date", "partial_allowed", "tolerance_bp", "invoice_cents", "issue_fee_cents", "negotiation_fee_cents"}
        req = ("lc_cents", "expiry_date", "ship_date", "partial_allowed", "tolerance_bp", "invoice_cents", "issue_fee_cents", "negotiation_fee_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        miss = sorted(f for f in req if f not in d or d[f] is None or d[f] == "")
        if miss:
            return u.need(tid, miss)
        lc = u.int_in(d["lc_cents"], 1, 10**15)
        tol = u.int_in(d["tolerance_bp"], 0, 10000)
        inv = u.int_in(d["invoice_cents"], 1, 10**15)
        iff = u.int_in(d["issue_fee_cents"], 0, 10**15)
        nf = u.int_in(d["negotiation_fee_cents"], 0, 10**15)
        ex = u.parse_date(d["expiry_date"])
        sh = u.parse_date(d["ship_date"])
        pa = d["partial_allowed"]
        if not isinstance(pa, bool) or None in (lc, tol, inv, iff, nf, ex, sh):
            return u.inv(tid, "invalid_input")
        if sh > ex:
            return u.inv(tid, "invalid_input")
        maxd = u.div_he(lc * (10000 + tol), 10000)
        mind = u.div_he(lc * (10000 - tol), 10000)
        if inv > maxd or (not pa and inv < mind):
            return u.inv(tid, "invalid_input")
        fees = iff + nf
        dd = inv + fees
        rem = lc - dd
        if rem < 0:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "max_draw_cents": maxd, "invoice_cents": inv, "fees_cents": fees, "drawdown_cents": dd, "remaining_cents": rem}

    def render_sdn(tid, d, u):
        allowed = {"payee_name", "payee_tax_id", "payee_country", "sdn_name", "sdn_aliases", "sdn_tax_id", "sdn_country"}
        req = ("payee_name", "payee_tax_id", "payee_country", "sdn_name", "sdn_aliases", "sdn_tax_id", "sdn_country")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        miss = sorted(f for f in req if f not in d or d[f] is None or d[f] == "")
        if miss:
            return u.need(tid, miss)
        def gs(x, cap):
            return isinstance(x, str) and 1 <= len(x) <= cap and all(c.isprintable() for c in x)
        pn, pt, pc = d["payee_name"], d["payee_tax_id"], d["payee_country"]
        sn, al, st, sc = d["sdn_name"], d["sdn_aliases"], d["sdn_tax_id"], d["sdn_country"]
        if not (gs(pn, 80) and gs(pt, 40) and gs(pc, 2) and gs(sn, 80) and gs(st, 40) and gs(sc, 2)):
            return u.inv(tid, "invalid_input")
        if not (isinstance(al, list) and len(al) <= 20 and all(gs(a, 80) for a in al)):
            return u.inv(tid, "invalid_input")
        if not (pc.isalpha() and pc.isascii() and pc.isascii() and sc.isalpha() and sc.isascii() and len(pc) == 2 and len(sc) == 2):
            return u.inv(tid, "invalid_input")
        def nm(s):
            return "".join(ch for ch in s.upper() if ch.isalnum())
        pnn, snn = nm(pn), nm(sn)
        exact = pnn == snn
        alias = any(pnn == nm(a) for a in al)
        tax = nm(pt) == nm(st)
        country = pc.upper() == sc.upper()
        return {"task_id": tid, "status": "valid", "exact_name_match": exact, "alias_match": alias, "tax_match": tax, "country_match": country, "sanction_hit": exact or alias or tax}

    def render_pay(tid, d, u):
        allowed = {"cash_cap_cents", "invoices"}
        req = ("cash_cap_cents", "invoices")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        miss = sorted(f for f in req if f not in d or d[f] is None or d[f] == "")
        if miss:
            return u.need(tid, miss)
        cap = u.int_in(d["cash_cap_cents"], 1, 10**13)
        invs = d["invoices"]
        if cap is None or not isinstance(invs, list) or not (1 <= len(invs) <= 12):
            return u.inv(tid, "invalid_input")
        items = []
        seen = set()
        for it in invs:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            if any(k not in {"id", "amount_cents", "discount_cents", "late_fee_cents"} for k in it):
                return u.inv(tid, "invalid_input")
            if any(k not in it for k in ("id", "amount_cents", "discount_cents", "late_fee_cents")):
                return u.inv(tid, "invalid_input")
            iid = it["id"]
            if not (isinstance(iid, str) and 1 <= len(iid) <= 20 and all(c.isprintable() for c in iid)):
                return u.inv(tid, "invalid_input")
            amt = u.int_in(it["amount_cents"], 1, 10**12)
            dis = u.int_in(it["discount_cents"], 0, 10**12)
            late = u.int_in(it["late_fee_cents"], 0, 10**12)
            if amt is None or dis is None or late is None or dis > amt or late > amt or iid in seen:
                return u.inv(tid, "invalid_input")
            seen.add(iid)
            items.append((iid, amt, dis, late))
        n = len(items)
        best_ben, best_used, best_ids, best_dis, best_late = -1, 0, (), 0, 0
        for mask in range(1 << n):
            used = ben = ds = ls = 0
            ids = []
            over = False
            for i in range(n):
                if (mask >> i) & 1:
                    iid, amt, dis, late = items[i]
                    used += amt
                    if used > cap:
                        over = True
                        break
                    ds += dis
                    ls += late
                    ben += dis + late
                    ids.append(iid)
            if over:
                continue
            ids_t = tuple(sorted(ids))
            if ben > best_ben or (ben == best_ben and (used < best_used or (used == best_used and ids_t < best_ids))):
                best_ben, best_used, best_ids, best_dis, best_late = ben, used, ids_t, ds, ls
        return {"task_id": tid, "status": "valid", "selected_ids": list(best_ids), "total_pay_cents": best_used, "total_discount_cents": best_dis, "total_avoided_late_cents": best_late, "total_benefit_cents": best_ben, "remaining_cash_cents": cap - best_used}

    def render_agency(tid, d, u):
        allowed = {"placed_cents", "contingency_bp", "remittances", "remittances_csv"}
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        miss = sorted(f for f in ("placed_cents", "contingency_bp") if f not in d or d[f] is None or d[f] == "")
        if miss:
            return u.need(tid, miss)
        has_json = "remittances" in d and d["remittances"] not in (None, "")
        has_csv = "remittances_csv" in d and d["remittances_csv"] not in (None, "")
        if not has_json and not has_csv:
            return u.need(tid, ["remittances"])
        if has_json and has_csv:
            return u.inv(tid, "invalid_input")
        placed = u.int_in(d["placed_cents"], 1, 10**15)
        bp = u.int_in(d["contingency_bp"], 0, 10000)
        if placed is None or bp is None:
            return u.inv(tid, "invalid_input")
        rows = []
        if has_json:
            data = d["remittances"]
            if not isinstance(data, list) or not (1 <= len(data) <= 50):
                return u.inv(tid, "invalid_input")
            for it in data:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                ks = {"id", "gross_cents", "direct_pay"}
                if any(k not in ks for k in it) or any(k not in it for k in ks):
                    return u.inv(tid, "invalid_input")
                rid = it["id"]
                if not (isinstance(rid, str) and 1 <= len(rid) <= 40 and all(c.isprintable() for c in rid)):
                    return u.inv(tid, "invalid_input")
                gross = u.int_in(it["gross_cents"], 1, 10**15)
                dp = it["direct_pay"]
                if gross is None or not isinstance(dp, bool):
                    return u.inv(tid, "invalid_input")
                rows.append((rid, gross, dp))
        else:
            parsed = u.parse_csv(d["remittances_csv"], ("id", "gross_cents", "direct_pay"), 50)
            if parsed is None or not (1 <= len(parsed) <= 50):
                return u.inv(tid, "invalid_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 3:
                    return u.inv(tid, "invalid_input")
                rid = row[0]
                if not (isinstance(rid, str) and 1 <= len(rid) <= 40 and all(c.isprintable() for c in rid)):
                    return u.inv(tid, "invalid_input")
                gross = u.csv_int(row[1], 1, 10**15)
                dp = u.csv_bool(row[2])
                if gross is None or dp is None:
                    return u.inv(tid, "invalid_input")
                rows.append((rid, gross, dp))
        seen = set()
        gross_total = fee_total = agency_collected = client_direct = 0
        for rid, gross, dp in rows:
            if rid in seen:
                return u.inv(tid, "invalid_input")
            seen.add(rid)
            fee = u.div_he(gross * bp, 10000)
            gross_total += gross
            fee_total += fee
            if dp:
                agency_collected += gross
            else:
                client_direct += gross
        if gross_total > placed:
            return u.inv(tid, "invalid_input")
        remit = agency_collected - fee_total
        if remit < 0:
            return u.inv(tid, "invalid_input")
        net = gross_total - fee_total
        return {"task_id": tid, "status": "valid", "gross_cents": gross_total, "fee_cents": fee_total, "net_cents": net, "agency_collected_cents": agency_collected, "client_direct_cents": client_direct, "agency_remit_cents": remit, "trust_reconciled": remit + client_direct == net}

    def render_uplift(tid, d, u):
        allowed = {"customer_id", "arr_cents", "cpi_bp", "cap_bp", "renewal_date", "notice_cutoff_date", "notice_received", "notice_date"}
        req = ("customer_id", "arr_cents", "cpi_bp", "cap_bp", "renewal_date", "notice_cutoff_date", "notice_received", "notice_date")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        miss = sorted(f for f in req if f not in d or d[f] is None or d[f] == "")
        if miss:
            return u.need(tid, miss)
        cid = u.str_id(d["customer_id"], 40)
        arr = u.int_in(d["arr_cents"], 1, 10**15)
        cpi = u.int_in(d["cpi_bp"], 0, 10000)
        cap = u.int_in(d["cap_bp"], 0, 10000)
        rd = u.parse_date(d["renewal_date"])
        cd = u.parse_date(d["notice_cutoff_date"])
        nd = u.parse_date(d["notice_date"])
        nr = d["notice_received"]
        if not isinstance(nr, bool) or cid is None or None in (arr, cpi, cap, rd, cd, nd):
            return u.inv(tid, "invalid_input")
        if cd > rd or nd > rd:
            return u.inv(tid, "invalid_input")
        uplift = cpi if cpi < cap else cap
        auto = True
        late = False
        if nr:
            if nd <= cd:
                auto = False
            else:
                late = True
        renewal_arr = 0 if not auto else u.div_he(arr * (10000 + uplift), 10000)
        return {"task_id": tid, "status": "valid", "uplift_bp": uplift, "cpi_capped": cpi > cap, "auto_renew": auto, "late_notice": late, "renewal_arr_cents": renewal_arr}

    RENDER_FNS = {
        "fin-ap-import-lc-drawdown-tie": render_lc,
        "fin-ap-ofac-sdn-vendor-screen": render_sdn,
        "fin-ap-payment-run-cash-budget": render_pay,
        "fin-ar-agency-recovery-split": render_agency,
        "fin-ar-annual-uplift-renew-csv": render_uplift,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_nacha(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = [k for k in ("mandates", "max_retry", "invoice_total") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        mandates = d["mandates"]
        mr = u.int_in(d["max_retry"], 0, 10)
        inv = u.int_in(d["invoice_total"], 0, 10 ** 12)
        if not isinstance(mandates, list) or len(mandates) > 100 or mr is None or inv is None:
            return u.inv(tid, "bad_value")
        total = 0
        count = 0
        skipped = 0
        retried = 0
        seen = set()
        for m in mandates:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_value")
            mid = u.str_id(m.get("id"), 80)
            active = m.get("active")
            ret = u.int_in(m.get("ret"), 0, 99)
            tries = u.int_in(m.get("tries"), 0, 10)
            amt = u.int_in(m.get("amt"), 1, 10 ** 12)
            if mid is None or type(active) is not bool or ret is None or tries is None or amt is None:
                return u.inv(tid, "bad_value")
            if mid in seen:
                return u.inv(tid, "bad_value")
            seen.add(mid)
            if ret not in (0, 1, 9):
                return u.inv(tid, "bad_value")
            if not active:
                skipped += 1
                continue
            if ret != 0:
                if tries >= mr:
                    skipped += 1
                    continue
                retried += 1
            total += amt
            count += 1
        if total != inv:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "line_count": count, "total_cents": total,
                "skipped_count": skipped, "retry_count": retried}

    def fn_render_bb(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = [k for k in ("rows",) if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rows = d["rows"]
        if not isinstance(rows, list) or len(rows) > 200:
            return u.inv(tid, "bad_value")
        elig = excl = adv = ec = xc = 0
        for r in rows:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_value")
            a = u.int_in(r.get("a"), 1, 10 ** 12)
            age = u.int_in(r.get("d"), 0, 1000)
            cross = u.int_in(r.get("p"), 0, 100)
            conc = u.int_in(r.get("c"), 0, 100)
            fl = u.int_in(r.get("f"), 0, 7)
            if a is None or age is None or cross is None or conc is None or fl is None:
                return u.inv(tid, "bad_value")
            if age > 90 or cross > 50 or conc > 20 or (fl & 1) or (fl & 2) or (fl & 4):
                excl += a
                xc += 1
            else:
                elig += a
                ec += 1
                rate = 85 if age <= 60 else 80
                adv += u.div_he(a * rate, 100)
        return {"task_id": tid, "status": "valid", "eligible_cents": elig, "excluded_cents": excl,
                "advance_cents": adv, "eligible_count": ec, "excluded_count": xc}

    def fn_render_conc(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = [k for k in ("customers",) if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        custs = d["customers"]
        if not isinstance(custs, list) or len(custs) > 200:
            return u.inv(tid, "bad_value")
        ids = []
        ars = []
        revs = []
        seen = set()
        for c in custs:
            if not isinstance(c, dict):
                return u.inv(tid, "bad_value")
            cid = u.str_id(c.get("id"), 80)
            ar = u.int_in(c.get("ar"), 0, 10 ** 12)
            rev = u.int_in(c.get("rev"), 0, 10 ** 12)
            if cid is None or ar is None or rev is None:
                return u.inv(tid, "bad_value")
            if cid in seen:
                return u.inv(tid, "bad_value")
            seen.add(cid)
            ids.append(cid)
            ars.append(ar)
            revs.append(rev)
        tot_ar = sum(ars)
        tot_rev = sum(revs)
        if not ids or tot_ar == 0 or tot_rev == 0:
            return u.inv(tid, "bad_value")

        def alloc(vals, total):
            base = []
            rems = []
            for v in vals:
                q, r = divmod(100 * v, total)
                base.append(q)
                rems.append(r)
            short = 100 - sum(base)
            order = sorted(range(len(vals)), key=lambda i: (-rems[i], i))
            for i in order[:short]:
                base[i] += 1
            return base

        ar_pct = alloc(ars, tot_ar)
        rev_pct = alloc(revs, tot_rev)
        ar_rank = sorted(range(len(ars)), key=lambda i: (-ars[i], i))
        rev_rank = sorted(range(len(revs)), key=lambda i: (-revs[i], i))
        flags = 0
        for i in range(len(ids)):
            if ars[i] * 100 >= tot_ar * 10 or revs[i] * 100 >= tot_rev * 10:
                flags += 1
        return {"task_id": tid, "status": "valid", "customer_count": len(ids),
                "ar_top10_pct": sum(ar_pct[i] for i in ar_rank[:10]),
                "rev_top10_pct": sum(rev_pct[i] for i in rev_rank[:10]),
                "flag_count": flags, "ar_pct_sum": sum(ar_pct), "rev_pct_sum": sum(rev_pct)}

    def fn_render_churn(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        miss = [k for k in ("attempts",) if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        attempts = d["attempts"]
        if not isinstance(attempts, list) or len(attempts) > 200:
            return u.inv(tid, "bad_value")
        soft_t = soft_r = hard_t = hard_r = rec_cnt = 0
        windows = [0, 0, 0, 0]
        for x in attempts:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_value")
            amt = u.int_in(x.get("a"), 1, 10 ** 12)
            kind = u.int_in(x.get("k"), 0, 1)
            win = u.int_in(x.get("w"), 1, 4)
            rec = x.get("r")
            st = u.int_in(x.get("s"), 0, 1)
            if amt is None or kind is None or win is None or type(rec) is not bool or st is None:
                return u.inv(tid, "bad_value")
            if (1 if rec else 0) != st:
                return u.inv(tid, "bad_value")
            if kind == 0:
                soft_t += amt
                if rec:
                    soft_r += amt
            else:
                hard_t += amt
                if rec:
                    hard_r += amt
            if rec:
                rec_cnt += 1
                windows[win - 1] += 1
        tot = soft_t + hard_t
        if tot == 0:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid",
                "soft_total_cents": soft_t, "soft_recovered_cents": soft_r,
                "hard_total_cents": hard_t, "hard_recovered_cents": hard_r,
                "recovery_bps": u.div_he(10000 * (soft_r + hard_r), tot),
                "soft_recovery_bps": u.div_he(10000 * soft_r, soft_t) if soft_t else 0,
                "hard_recovery_bps": u.div_he(10000 * hard_r, hard_t) if hard_t else 0,
                "recovered_count": rec_cnt, "window_recovered": windows}

    def fn_render_escrow(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        need = [k for k in ("principal", "interest", "claims", "sellers") if k not in d or d[k] is None]
        if need:
            return u.need(tid, need)
        principal = u.int_in(d["principal"], 0, 10 ** 12)
        interest = u.int_in(d["interest"], 0, 10 ** 12)
        claims = d["claims"]
        sellers = d["sellers"]
        if principal is None or interest is None or not isinstance(claims, list) or not isinstance(sellers, list):
            return u.inv(tid, "bad_value")
        if len(claims) > 100 or len(sellers) > 100 or not sellers:
            return u.inv(tid, "bad_value")
        settled = pending = deducted = 0
        for c in claims:
            if not isinstance(c, dict):
                return u.inv(tid, "bad_value")
            amt = u.int_in(c.get("a"), 0, 10 ** 12)
            st = u.int_in(c.get("st"), 0, 2)
            if amt is None or st is None:
                return u.inv(tid, "bad_value")
            if st == 0:
                settled += amt
                deducted += amt
            elif st == 1:
                pending += amt
                deducted += amt
        net = principal + interest - deducted
        if net < 0:
            return u.inv(tid, "bad_value")
        weights = []
        seen = set()
        for s in sellers:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_value")
            sid = u.str_id(s.get("id"), 80)
            w = u.int_in(s.get("w"), 1, 10 ** 6)
            if sid is None or w is None:
                return u.inv(tid, "bad_value")
            if sid in seen:
                return u.inv(tid, "bad_value")
            seen.add(sid)
            weights.append(w)
        tw = sum(weights)
        payouts = []
        rems = []
        for w in weights:
            q, r = divmod(net * w, tw)
            payouts.append(q)
            rems.append(r)
        left = net - sum(payouts)
        order = sorted(range(len(weights)), key=lambda i: (-rems[i], i))
        for i in order[:left]:
            payouts[i] += 1
        return {"task_id": tid, "status": "valid", "settled_cents": settled,
                "pending_cents": pending, "deducted_cents": deducted, "net_cents": net,
                "payouts": payouts, "payout_sum": sum(payouts)}

    RENDER_FNS = {
        "fin-ar-autopay-nacha-ppd-batch": fn_render_nacha,
        "fin-ar-borrowing-base-ar-inelig": fn_render_bb,
        "fin-ar-concentration-asc275-pct": fn_render_conc,
        "fin-ar-involuntary-churn-retry": fn_render_churn,
        "fin-ar-ma-escrow-holdback-claim": fn_render_escrow,
    }
    return RENDER_FNS


def _init_b2():
    def fn_server_lease(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cost_cents", "salvage_cents", "tax_rate_bps", "discount_rate_bps", "lease_payment_cents", "lease_months")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        cost = u.int_in(d["cost_cents"], 0, 10**12)
        salvage = u.int_in(d["salvage_cents"], 0, 10**12)
        tax = u.int_in(d["tax_rate_bps"], 0, 5000)
        disc = u.int_in(d["discount_rate_bps"], 0, 3000)
        pay = u.int_in(d["lease_payment_cents"], 0, 10**12)
        months = u.int_in(d["lease_months"], 1, 120)
        if cost is None or salvage is None or tax is None or disc is None or pay is None or months is None:
            return u.inv(tid, "bad_int")
        macrs = (2000, 3200, 1920, 1152, 1152, 576)
        shield_pv = 0
        for y, rate in enumerate(macrs, 1):
            dep = u.div_he(cost * rate, 10000)
            sh = u.div_he(dep * tax, 10000)
            shield_pv += u.div_he(sh * 10000**y, (10000 + disc) ** y)
        salvage_pv = u.div_he(salvage * 10000**6, (10000 + disc) ** 6)
        purchase_pv = cost - shield_pv - salvage_pv
        mrate = u.div_he(disc, 12)
        lease_pre = 0
        for t in range(1, months + 1):
            lease_pre += u.div_he(pay * 10000**t, (10000 + mrate) ** t)
        lease_pv = u.div_he(lease_pre * (10000 - tax), 10000)
        delta = purchase_pv - lease_pv
        decision = "lease" if delta > 0 else "buy"
        return {"task_id": tid, "status": "valid", "purchase_pv_cents": purchase_pv, "lease_pv_cents": lease_pv, "npv_delta_cents": delta, "decision": decision}

    def fn_2d_grid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("base_fcf_cents", "base_wacc_bps", "base_growth_bps", "x_wacc_bps", "y_growth_bps")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        fcf = u.int_in(d["base_fcf_cents"], 0, 10**12)
        bw = u.int_in(d["base_wacc_bps"], 100, 5000)
        bg = u.int_in(d["base_growth_bps"], 0, 2000)
        xl = d["x_wacc_bps"]
        yl = d["y_growth_bps"]
        if not isinstance(xl, list) or not isinstance(yl, list) or len(xl) != 5 or len(yl) != 5:
            return u.inv(tid, "bad_shape")
        xs = []
        ys = []
        for v in xl:
            iv = u.int_in(v, 100, 5000)
            if iv is None:
                return u.inv(tid, "bad_int")
            xs.append(iv)
        for v in yl:
            iv = u.int_in(v, 0, 2000)
            if iv is None:
                return u.inv(tid, "bad_int")
            ys.append(iv)
        if fcf is None or bw is None or bg is None:
            return u.inv(tid, "bad_int")
        if xs[2] != bw or ys[2] != bg:
            return u.inv(tid, "bad_center")
        if bw <= bg:
            return u.inv(tid, "bad_spread")
        for w in xs:
            for g in ys:
                if w <= g:
                    return u.inv(tid, "bad_spread")
        base = u.div_he(fcf * 10000, bw - bg)
        grid = [[u.div_he(fcf * 10000, w - g) for g in ys] for w in xs]
        return {"task_id": tid, "status": "valid", "base_value_cents": base, "grid": grid, "center_matches": grid[2][2] == base}

    def fn_abc_cost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("pool_setup_cents", "pool_order_cents", "total_setups", "total_orders", "sku_ids", "sku_setups", "sku_orders")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        ps = u.int_in(d["pool_setup_cents"], 0, 10**12)
        po = u.int_in(d["pool_order_cents"], 0, 10**12)
        ts = u.int_in(d["total_setups"], 1, 10**9)
        to = u.int_in(d["total_orders"], 1, 10**9)
        ids = d["sku_ids"]
        sl = d["sku_setups"]
        ol = d["sku_orders"]
        if not isinstance(ids, list) or not isinstance(sl, list) or not isinstance(ol, list):
            return u.inv(tid, "bad_shape")
        n = len(ids)
        if n < 1 or n > 50 or len(sl) != n or len(ol) != n:
            return u.inv(tid, "bad_shape")
        names = []
        sus = []
        ors = []
        for v in ids:
            nv = u.str_id(v, cap=80)
            if nv is None:
                return u.inv(tid, "bad_str")
            names.append(nv)
        for v in sl:
            iv = u.int_in(v, 0, 10**9)
            if iv is None:
                return u.inv(tid, "bad_int")
            sus.append(iv)
        for v in ol:
            iv = u.int_in(v, 0, 10**9)
            if iv is None:
                return u.inv(tid, "bad_int")
            ors.append(iv)
        if ps is None or po is None or ts is None or to is None:
            return u.inv(tid, "bad_int")
        ss = sum(sus)
        so = sum(ors)
        if ss > ts or so > to or ss <= 0 or so <= 0:
            return u.inv(tid, "bad_driver")
        setup_a = []
        order_a = []
        run = 0
        for i in range(n - 1):
            a = u.div_he(ps * sus[i], ss)
            setup_a.append(a)
            run += a
        setup_a.append(ps - run)
        run = 0
        for i in range(n - 1):
            a = u.div_he(po * ors[i], so)
            order_a.append(a)
            run += a
        order_a.append(po - run)
        rows = []
        tot = 0
        for i in range(n):
            t = setup_a[i] + order_a[i]
            tot += t
            rows.append({"sku": names[i], "setup_cents": setup_a[i], "order_cents": order_a[i], "total_oh_cents": t})
        return {"task_id": tid, "status": "valid", "allocations": rows, "total_allocated_cents": tot, "balanced": tot == ps + po}

    def fn_altman_z(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("wc_cents", "re_cents", "ebit_cents", "mkt_eq_cents", "book_eq_cents", "liab_cents", "assets_cents", "sales_cents")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        wc = u.int_in(d["wc_cents"], -10**12, 10**12)
        re = u.int_in(d["re_cents"], -10**12, 10**12)
        ebit = u.int_in(d["ebit_cents"], -10**12, 10**12)
        mkt = u.int_in(d["mkt_eq_cents"], -10**12, 10**12)
        book = u.int_in(d["book_eq_cents"], -10**12, 10**12)
        liab = u.int_in(d["liab_cents"], 1, 10**12)
        assets = u.int_in(d["assets_cents"], 1, 10**12)
        sales = u.int_in(d["sales_cents"], -10**12, 10**12)
        if None in (wc, re, ebit, mkt, book, liab, assets, sales):
            return u.inv(tid, "bad_int")
        x1 = u.div_he(wc * 10000, assets)
        x2 = u.div_he(re * 10000, assets)
        x3 = u.div_he(ebit * 10000, assets)
        x4p = u.div_he(mkt * 10000, liab)
        x4b = u.div_he(book * 10000, liab)
        x5 = u.div_he(sales * 10000, assets)
        zp = u.div_he(12000 * x1 + 14000 * x2 + 33000 * x3 + 6000 * x4p + 10000 * x5, 10000)
        zq = u.div_he(7170 * x1 + 8470 * x2 + 31070 * x3 + 4200 * x4b + 9980 * x5, 10000)
        def zone(z):
            if z > 29900:
                return "safe"
            if z < 18100:
                return "distress"
            return "grey"
        return {"task_id": tid, "status": "valid", "z_public_bps": zp, "z_private_bps": zq, "zone_public": zone(zp), "zone_private": zone(zq)}

    def fn_apv_ev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("fcff", "debt", "tv_cents", "tax_bps", "ru_bps", "kd_bps", "distress_cents")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        fc = d["fcff"]
        db = d["debt"]
        if not isinstance(fc, list) or not isinstance(db, list):
            return u.inv(tid, "bad_shape")
        n = len(fc)
        if n < 1 or n > 10 or len(db) != n:
            return u.inv(tid, "bad_shape")
        fv = []
        dv = []
        for v in fc:
            iv = u.int_in(v, -10**12, 10**12)
            if iv is None:
                return u.inv(tid, "bad_int")
            fv.append(iv)
        for v in db:
            iv = u.int_in(v, 0, 10**12)
            if iv is None:
                return u.inv(tid, "bad_int")
            dv.append(iv)
        tv = u.int_in(d["tv_cents"], 0, 10**12)
        tax = u.int_in(d["tax_bps"], 0, 5000)
        ru = u.int_in(d["ru_bps"], 0, 5000)
        kd = u.int_in(d["kd_bps"], 0, 5000)
        dc = u.int_in(d["distress_cents"], 0, 10**12)
        if None in (tv, tax, ru, kd, dc):
            return u.inv(tid, "bad_int")
        ev = 0
        ts_pv = 0
        for i in range(n):
            t = i + 1
            ev += u.div_he(fv[i] * 10000**t, (10000 + ru) ** t)
            intr = u.div_he(dv[i] * kd, 10000)
            sh = u.div_he(intr * tax, 10000)
            ts_pv += u.div_he(sh * 10000**t, (10000 + kd) ** t)
        ev += u.div_he(tv * 10000**n, (10000 + ru) ** n)
        dpv = u.div_he(dc * 10000**n, (10000 + ru) ** n)
        apv = ev + ts_pv - dpv
        return {"task_id": tid, "status": "valid", "unlevered_ev_cents": ev, "pv_tax_shield_cents": ts_pv, "pv_distress_cents": dpv, "apv_ev_cents": apv}

    RENDER_FNS = {
        "fin-fa-server-refresh-lease-buy": fn_server_lease,
        "fin-fpa-2d-sensitivity-grid-mat": fn_2d_grid,
        "fin-fpa-abc-activity-costing": fn_abc_cost,
        "fin-fpa-altman-z-score-distress": fn_altman_z,
        "fin-fpa-apv-tax-shield-valuation": fn_apv_ev,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_finops(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if d.get("month") is None:
            missing.append("month")
        if d.get("spend_csv") is None and d.get("spend_items") is None:
            missing.append("spend_items")
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("month")) is None:
            return u.inv(tid, "bad_input")
        rows = []
        if d.get("spend_csv") is not None:
            raw = d.get("spend_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("tenant", "sku", "spend_cents", "api_calls", "idle_waste_cents", "reserved"), max_rows=50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 6:
                    return u.inv(tid, "bad_input")
                t = u.str_id(r[0]); s = u.str_id(r[1])
                sp = u.csv_int(r[2], 0, 10**15); ac = u.csv_int(r[3], 0, 10**15); iw = u.csv_int(r[4], 0, 10**15)
                rv = u.csv_bool(r[5])
                if t is None or s is None or sp is None or ac is None or iw is None or rv is None:
                    return u.inv(tid, "bad_input")
                rows.append((t, s, sp, ac, iw, rv))
        else:
            items = d.get("spend_items")
            if not isinstance(items, list) or len(items) == 0 or len(items) > 50:
                return u.inv(tid, "bad_input")
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                t = u.str_id(it.get("tenant")); s = u.str_id(it.get("sku"))
                sp = u.int_in(it.get("spend_cents"), 0, 10**15); ac = u.int_in(it.get("api_calls"), 0, 10**15)
                iw = u.int_in(it.get("idle_waste_cents"), 0, 10**15); rv = it.get("reserved")
                if t is None or s is None or sp is None or ac is None or iw is None or type(rv) is not bool:
                    return u.inv(tid, "bad_input")
                rows.append((t, s, sp, ac, iw, rv))
        by_s = {}; by_t = {}; total = 0; calls = 0; waste = 0
        for t, s, sp, ac, iw, rv in rows:
            by_s[s] = by_s.get(s, 0) + sp
            by_t[t] = by_t.get(t, 0) + sp
            total += sp; calls += ac
            if rv:
                waste += iw
        return {"task_id": tid, "status": "valid", "total_spend_cents": total,
                "cost_per_call_cents": u.div_he(total, calls) if calls > 0 else 0,
                "ri_waste_cents": waste,
                "sku_allocation_cents": sorted(by_s.values()),
                "tenant_allocation_cents": sorted(by_t.values())}

    def fn_render_cc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if d.get("period") is None:
            miss.append("period")
        if d.get("rows") is None:
            miss.append("rows")
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("period")) is None:
            return u.inv(tid, "bad_input")
        rows = d.get("rows")
        if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        car = cac = ccr = ccc = pr = pc = cbr = cbc = 0
        for it in rows:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            e = u.str_id(it.get("e"))
            cr = u.int_in(it.get("cr"), 0, 10**15); cc = u.int_in(it.get("cc"), 0, 10**15)
            pr0 = u.int_in(it.get("pr"), 0, 10**15); pc0 = u.int_in(it.get("pc"), 0, 10**15)
            pf = u.int_in(it.get("pf"), 1, 10**9); bf = u.int_in(it.get("bf"), 1, 10**9); af = u.int_in(it.get("af"), 1, 10**9)
            if e is None or cr is None or cc is None or pr0 is None or pc0 is None or pf is None or bf is None or af is None:
                return u.inv(tid, "bad_input")
            car += u.div_he(cr * af, 1000000); cac += u.div_he(cc * af, 1000000)
            ccr += u.div_he(cr * pf, 1000000); ccc += u.div_he(cc * pf, 1000000)
            pr += u.div_he(pr0 * pf, 1000000); pc += u.div_he(pc0 * pf, 1000000)
            cbr += u.div_he(cr * bf, 1000000); cbc += u.div_he(cc * bf, 1000000)
        gp_a = car - cac; gp_c = ccr - ccc; gp_p = pr - pc; gp_b = cbr - cbc
        return {"task_id": tid, "status": "valid", "row_count": len(rows),
                "reported_gp_cents": gp_a, "constant_currency_gp_cents": gp_c,
                "prior_gp_cents": gp_p, "budget_gp_cents": gp_b,
                "organic_gp_growth_cents": gp_c - gp_p,
                "fx_gp_impact_cents": gp_a - gp_c,
                "reported_gp_growth_cents": gp_a - gp_p,
                "budget_gp_variance_cents": gp_a - gp_b}

    def fn_render_margin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if d.get("quarter") is None:
            miss.append("quarter")
        if d.get("jobs") is None:
            miss.append("jobs")
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("quarter")) is None:
            return u.inv(tid, "bad_input")
        jobs = d.get("jobs")
        if not isinstance(jobs, list) or len(jobs) == 0 or len(jobs) > 50:
            return u.inv(tid, "bad_input")
        impact = 0; total_c = 0; total_gp = 0; details = []
        for it in jobs:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            j = u.str_id(it.get("j")); c = u.int_in(it.get("c"), 1, 10**15)
            ctd = u.int_in(it.get("ctd"), 0, 10**15); etc = u.int_in(it.get("etc"), 0, 10**15)
            pm = u.int_in(it.get("pm"), -100000, 100000)
            if j is None or c is None or ctd is None or etc is None or pm is None:
                return u.inv(tid, "bad_input")
            gp = c - (ctd + etc)
            nm = u.div_he(gp * 10000, c)
            dlt = nm - pm
            pgp = u.div_he(c * pm, 10000)
            imp = gp - pgp
            impact += imp; total_c += c; total_gp += gp
            details.append((dlt, nm, imp))
        details.sort()
        return {"task_id": tid, "status": "valid", "job_count": len(jobs),
                "total_contract_cents": total_c, "total_estimated_gp_cents": total_gp,
                "period_fade_gain_cents": impact,
                "margin_details": [{"delta_bps": a, "new_margin_bps": b, "impact_cents": c} for a, b, c in details]}

    def fn_render_util(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if d.get("period") is None:
            miss.append("period")
        if d.get("consultants") is None:
            miss.append("consultants")
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("period")) is None:
            return u.inv(tid, "bad_input")
        arr = d.get("consultants")
        if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
            return u.inv(tid, "bad_input")
        ta = tb = tamt = tcost = tstd = 0
        det = []
        for it in arr:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            n = u.str_id(it.get("n")); a = u.int_in(it.get("a"), 1, 10000)
            b = u.int_in(it.get("b"), 0, 10000); r = u.int_in(it.get("r"), 1, 10**12)
            amt = u.int_in(it.get("amt"), 0, 10**15); c = u.int_in(it.get("c"), 0, 10**15)
            if n is None or a is None or b is None or r is None or amt is None or c is None or b > a:
                return u.inv(tid, "bad_input")
            std = b * r
            ub = u.div_he(b * 10000, a)
            rb = u.div_he(amt * 10000, std) if std > 0 else 0
            er = u.div_he(amt, b) if b > 0 else 0
            gb = u.div_he((amt - c) * 10000, amt) if amt > 0 else 0
            ta += a; tb += b; tamt += amt; tcost += c; tstd += std
            det.append((ub, rb, er, gb))
        det.sort()
        oub = u.div_he(tb * 10000, ta); orb = u.div_he(tamt * 10000, tstd) if tstd > 0 else 0
        oer = u.div_he(tamt, tb) if tb > 0 else 0; ogb = u.div_he((tamt - tcost) * 10000, tamt) if tamt > 0 else 0
        return {"task_id": tid, "status": "valid", "consultant_count": len(arr),
                "available_hours": ta, "billable_hours": tb, "billed_amount_cents": tamt,
                "utilization_bps": oub, "realization_bps": orb,
                "effective_rate_cents": oer, "gross_margin_bps": ogb,
                "consultant_details": [{"utilization_bps": a, "realization_bps": b, "effective_rate_cents": c, "gross_margin_bps": d} for a, b, c, d in det]}

    def fn_render_cre(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("deal", "rents", "vac", "opex", "capex", "price", "loan", "rate", "amort", "hold", "exit_cap")
        miss = []
        for k in req:
            if d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("deal")) is None:
            return u.inv(tid, "bad_input")
        rents = d.get("rents")
        if not isinstance(rents, list) or len(rents) == 0 or len(rents) > 50:
            return u.inv(tid, "bad_input")
        pgi = 0
        for it in rents:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_input")
            un = u.str_id(it.get("u")); rr = u.int_in(it.get("r"), 0, 10**15)
            if un is None or rr is None:
                return u.inv(tid, "bad_input")
            pgi += rr
        vac = u.int_in(d.get("vac"), 0, 10000); opex = u.int_in(d.get("opex"), 0, 10**15)
        capex = u.int_in(d.get("capex"), 0, 10**15); price = u.int_in(d.get("price"), 1, 10**15)
        loan = u.int_in(d.get("loan"), 0, 10**15); rate = u.int_in(d.get("rate"), 0, 100000)
        amort = u.int_in(d.get("amort"), 1, 100); hold = u.int_in(d.get("hold"), 1, 15)
        ecap = u.int_in(d.get("exit_cap"), 1, 100000)
        growth = u.int_in(d.get("growth", 0), -10000, 100000)
        if vac is None or opex is None or capex is None or price is None or loan is None or rate is None or amort is None or hold is None or ecap is None or growth is None or loan > price:
            return u.inv(tid, "bad_input")
        egi = u.div_he(pgi * (10000 - vac), 10000)
        noi = egi - opex
        cap = u.div_he(noi * 10000, price)
        dy = u.div_he(noi * 10000, loan) if loan > 0 else 0
        prin = u.div_he(loan, amort)
        ds = u.div_he(loan * rate, 10000) + prin
        dscr = u.div_he(noi * 10000, ds) if ds > 0 else 0
        equity = price - loan
        bal = loan - prin * hold
        if bal < 0:
            bal = 0
        lev = [-equity]; unl = [-price]
        cur = noi
        for y in range(1, hold + 1):
            if y > 1:
                cur = u.div_he(cur * (10000 + growth), 10000)
            ex = u.div_he(cur * 10000, ecap) if y == hold else 0
            lc = cur - ds - capex
            uc = cur - capex
            if y == hold:
                lc += ex - bal
                uc += ex
            lev.append(lc); unl.append(uc)
        def irr(cfs):
            if len(cfs) < 2:
                return 0
            n = len(cfs) - 1
            def npv(r):
                base = 10000 + r
                tot = 0
                for i, cf in enumerate(cfs):
                    tot += cf * (10000 ** i) * (base ** (n - i))
                return tot
            lo = -9999; hi = 1000000
            vlo = npv(lo); vhi = npv(hi)
            if vlo == 0:
                return lo
            if vhi == 0:
                return hi
            if (vlo > 0) == (vhi > 0):
                return 0
            for _ in range(50):
                mid = (lo + hi) // 2
                vm = npv(mid)
                if vm == 0:
                    return mid
                if (vm > 0) == (vlo > 0):
                    lo = mid; vlo = vm
                else:
                    hi = mid
            return (lo + hi) // 2
        lirr = irr(lev); uirr = irr(unl)
        coc = u.div_he((noi - ds - capex) * 10000, equity) if equity > 0 else 0
        return {"task_id": tid, "status": "valid", "pgi_cents": pgi, "egi_cents": egi,
                "noi_cents": noi, "cap_rate_bps": cap, "debt_yield_bps": dy,
                "dscr_bps": dscr, "cash_on_cash_bps": coc,
                "levered_irr_bps": lirr, "unlevered_irr_bps": uirr}

    RENDER_FNS = {
        "fin-fpa-cloud-finops-unit-cost": fn_render_finops,
        "fin-fpa-constant-curr-pl-bridge": fn_render_cc,
        "fin-fpa-construction-margin-fade": fn_render_margin,
        "fin-fpa-consulting-util-realize": fn_render_util,
        "fin-fpa-cre-proforma-noi-irr": fn_render_cre,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
