#!/usr/bin/env python3
"""Clean-room independent verifier for fin-ap-import-lc-drawdown-tie."""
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
    def check_lc(tid, d, u):
        fields = {"lc_cents", "expiry_date", "ship_date", "partial_allowed", "tolerance_bp", "invoice_cents", "issue_fee_cents", "negotiation_fee_cents"}
        required = ("lc_cents", "expiry_date", "ship_date", "partial_allowed", "tolerance_bp", "invoice_cents", "issue_fee_cents", "negotiation_fee_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        for k in d:
            if k not in fields:
                return u.inv(tid, "invalid_input")
        missing = sorted(f for f in required if f not in d or d[f] is None or d[f] == "")
        if missing:
            return u.need(tid, missing)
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
        drawdown = inv + fees
        rem = lc - drawdown
        if rem < 0:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "max_draw_cents": maxd, "invoice_cents": inv, "fees_cents": fees, "drawdown_cents": drawdown, "remaining_cents": rem}

    def check_sdn(tid, d, u):
        allowed = {"payee_name", "payee_tax_id", "payee_country", "sdn_name", "sdn_aliases", "sdn_tax_id", "sdn_country"}
        req = ("payee_name", "payee_tax_id", "payee_country", "sdn_name", "sdn_aliases", "sdn_tax_id", "sdn_country")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        missing = sorted(f for f in req if f not in d or d[f] is None or d[f] == "")
        if missing:
            return u.need(tid, missing)
        def valid_str(x, cap):
            if not isinstance(x, str) or len(x) < 1 or len(x) > cap:
                return False
            return all(c.isprintable() for c in x)
        pn, pt, pc = d["payee_name"], d["payee_tax_id"], d["payee_country"]
        sn, al, st, sc = d["sdn_name"], d["sdn_aliases"], d["sdn_tax_id"], d["sdn_country"]
        if not (valid_str(pn, 80) and valid_str(pt, 40) and valid_str(pc, 2) and valid_str(sn, 80) and valid_str(st, 40) and valid_str(sc, 2)):
            return u.inv(tid, "invalid_input")
        if not isinstance(al, list) or len(al) > 20:
            return u.inv(tid, "invalid_input")
        for a in al:
            if not valid_str(a, 80):
                return u.inv(tid, "invalid_input")
        if len(pc) != 2 or len(sc) != 2 or not all(("A" <= ch.upper() <= "Z") for ch in pc + sc):
            return u.inv(tid, "invalid_input")
        def norm(s):
            return "".join(ch for ch in s.upper() if ch.isalnum())
        exact = norm(pn) == norm(sn)
        alias = False
        for a in al:
            if norm(a) == norm(pn):
                alias = True
                break
        tax = norm(pt) == norm(st)
        country = pc.upper() == sc.upper()
        return {"task_id": tid, "status": "valid", "exact_name_match": exact, "alias_match": alias, "tax_match": tax, "country_match": country, "sanction_hit": exact or alias or tax}

    def check_pay(tid, d, u):
        import itertools
        allowed = {"cash_cap_cents", "invoices"}
        req = ("cash_cap_cents", "invoices")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        missing = sorted(f for f in req if f not in d or d[f] is None or d[f] == "")
        if missing:
            return u.need(tid, missing)
        cap = u.int_in(d["cash_cap_cents"], 1, 10**13)
        invs = d["invoices"]
        if cap is None or not isinstance(invs, list) or not (1 <= len(invs) <= 12):
            return u.inv(tid, "invalid_input")
        rows = []
        seen = set()
        for it in invs:
            if not isinstance(it, dict):
                return u.inv(tid, "invalid_input")
            keys = {"id", "amount_cents", "discount_cents", "late_fee_cents"}
            if any(k not in keys for k in it) or any(k not in it for k in keys):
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
            rows.append((iid, amt, dis, late))
        best = None
        n = len(rows)
        for r in range(n + 1):
            for comb in itertools.combinations(range(n), r):
                used = ds = ls = 0
                ids = []
                for idx in comb:
                    iid, amt, dis, late = rows[idx]
                    used += amt
                    ds += dis
                    ls += late
                    ids.append(iid)
                if used > cap:
                    continue
                ben = ds + ls
                ids_t = tuple(sorted(ids))
                if best is None or ben > best[0] or (ben == best[0] and (used < best[1] or (used == best[1] and ids_t < best[2]))):
                    best = (ben, used, ids_t, ds, ls)
        if best is None:
            return u.inv(tid, "invalid_input")
        ben, used, ids_t, ds, ls = best
        return {"task_id": tid, "status": "valid", "selected_ids": list(ids_t), "total_pay_cents": used, "total_discount_cents": ds, "total_avoided_late_cents": ls, "total_benefit_cents": ben, "remaining_cash_cents": cap - used}

    def check_agency(tid, d, u):
        allowed = {"placed_cents", "contingency_bp", "remittances", "remittances_csv"}
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        missing = sorted(f for f in ("placed_cents", "contingency_bp") if f not in d or d[f] is None or d[f] == "")
        if missing:
            return u.need(tid, missing)
        hj = "remittances" in d and d["remittances"] not in (None, "")
        hc = "remittances_csv" in d and d["remittances_csv"] not in (None, "")
        if not hj and not hc:
            return u.need(tid, ["remittances"])
        if hj and hc:
            return u.inv(tid, "invalid_input")
        placed = u.int_in(d["placed_cents"], 1, 10**15)
        bp = u.int_in(d["contingency_bp"], 0, 10000)
        if placed is None or bp is None:
            return u.inv(tid, "invalid_input")
        rows = []
        if hj:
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

    def check_uplift(tid, d, u):
        allowed = {"customer_id", "arr_cents", "cpi_bp", "cap_bp", "renewal_date", "notice_cutoff_date", "notice_received", "notice_date"}
        req = ("customer_id", "arr_cents", "cpi_bp", "cap_bp", "renewal_date", "notice_cutoff_date", "notice_received", "notice_date")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        missing = sorted(f for f in req if f not in d or d[f] is None or d[f] == "")
        if missing:
            return u.need(tid, missing)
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
        uplift = min(cpi, cap)
        auto = True
        late = False
        if nr:
            if nd <= cd:
                auto = False
            else:
                late = True
        if auto:
            renewal_arr = u.div_he(arr * (10000 + uplift), 10000)
        else:
            renewal_arr = 0
        return {"task_id": tid, "status": "valid", "uplift_bp": uplift, "cpi_capped": cpi > cap, "auto_renew": auto, "late_notice": late, "renewal_arr_cents": renewal_arr}

    CHECK_FNS = {
        "fin-ap-import-lc-drawdown-tie": check_lc,
        "fin-ap-ofac-sdn-vendor-screen": check_sdn,
        "fin-ap-payment-run-cash-budget": check_pay,
        "fin-ar-agency-recovery-split": check_agency,
        "fin-ar-annual-uplift-renew-csv": check_uplift,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_nacha(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        need = []
        for k in ("mandates", "max_retry", "invoice_total"):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        if not isinstance(d["mandates"], list) or len(d["mandates"]) > 100:
            return u.inv(tid, "bad_value")
        mr = u.int_in(d["max_retry"], 0, 10)
        inv = u.int_in(d["invoice_total"], 0, 10 ** 12)
        if mr is None or inv is None:
            return u.inv(tid, "bad_value")
        seen = set()
        tot = cnt = skp = rty = 0
        for item in d["mandates"]:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_value")
            i = u.str_id(item.get("id"), 80)
            b = item.get("active")
            rc = u.int_in(item.get("ret"), 0, 99)
            tr = u.int_in(item.get("tries"), 0, 10)
            am = u.int_in(item.get("amt"), 1, 10 ** 12)
            if i is None or type(b) is not bool or rc is None or tr is None or am is None:
                return u.inv(tid, "bad_value")
            if i in seen:
                return u.inv(tid, "bad_value")
            seen.add(i)
            if rc not in (0, 1, 9):
                return u.inv(tid, "bad_value")
            if b is False:
                skp += 1
            elif rc == 0:
                tot += am
                cnt += 1
            elif tr < mr:
                tot += am
                cnt += 1
                rty += 1
            else:
                skp += 1
        if tot != inv:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "line_count": cnt, "total_cents": tot,
                "skipped_count": skp, "retry_count": rty}

    def fn_check_bb(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        need = []
        for k in ("rows",):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        if not isinstance(d["rows"], list) or len(d["rows"]) > 200:
            return u.inv(tid, "bad_value")
        out = [0, 0, 0, 0, 0]
        for row in d["rows"]:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_value")
            amt = u.int_in(row.get("a"), 1, 10 ** 12)
            days = u.int_in(row.get("d"), 0, 1000)
            xp = u.int_in(row.get("p"), 0, 100)
            cp = u.int_in(row.get("c"), 0, 100)
            bits = u.int_in(row.get("f"), 0, 7)
            if amt is None or days is None or xp is None or cp is None or bits is None:
                return u.inv(tid, "bad_value")
            bad = days > 90 or xp > 50 or cp > 20 or bool(bits & 7)
            if bad:
                out[1] += amt
                out[4] += 1
            else:
                out[0] += amt
                out[3] += 1
                pct = 85 if days <= 60 else 80
                out[2] += u.div_he(amt * pct, 100)
        return {"task_id": tid, "status": "valid", "eligible_cents": out[0], "excluded_cents": out[1],
                "advance_cents": out[2], "eligible_count": out[3], "excluded_count": out[4]}

    def fn_check_conc(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        need = []
        for k in ("customers",):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        if not isinstance(d["customers"], list) or len(d["customers"]) > 200:
            return u.inv(tid, "bad_value")
        seen = set()
        ar_vals = []
        rev_vals = []
        for entry in d["customers"]:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_value")
            key = u.str_id(entry.get("id"), 80)
            av = u.int_in(entry.get("ar"), 0, 10 ** 12)
            rv = u.int_in(entry.get("rev"), 0, 10 ** 12)
            if key is None or av is None or rv is None:
                return u.inv(tid, "bad_value")
            if key in seen:
                return u.inv(tid, "bad_value")
            seen.add(key)
            ar_vals.append(av)
            rev_vals.append(rv)
        n = len(ar_vals)
        sum_ar = sum(ar_vals)
        sum_rev = sum(rev_vals)
        if n == 0 or sum_ar == 0 or sum_rev == 0:
            return u.inv(tid, "bad_value")

        def shares(vals, total):
            parts = [0] * len(vals)
            fracs = [0] * len(vals)
            for idx in range(len(vals)):
                q, r = divmod(vals[idx] * 100, total)
                parts[idx] = q
                fracs[idx] = r
            left = 100 - sum(parts)
            ranked = sorted(range(len(vals)), key=lambda j: (0 - fracs[j], j))
            for t in range(left):
                parts[ranked[t]] += 1
            return parts

        ar_share = shares(ar_vals, sum_ar)
        rev_share = shares(rev_vals, sum_rev)
        ar_order = sorted(range(n), key=lambda j: (0 - ar_vals[j], j))
        rev_order = sorted(range(n), key=lambda j: (0 - rev_vals[j], j))
        flag = 0
        for idx in range(n):
            if ar_vals[idx] * 100 >= sum_ar * 10 or rev_vals[idx] * 100 >= sum_rev * 10:
                flag += 1
        return {"task_id": tid, "status": "valid", "customer_count": n,
                "ar_top10_pct": sum(ar_share[j] for j in ar_order[:10]),
                "rev_top10_pct": sum(rev_share[j] for j in rev_order[:10]),
                "flag_count": flag, "ar_pct_sum": sum(ar_share), "rev_pct_sum": sum(rev_share)}

    def fn_check_churn(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        need = []
        for k in ("attempts",):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        if not isinstance(d["attempts"], list) or len(d["attempts"]) > 200:
            return u.inv(tid, "bad_value")
        buckets = {"st": 0, "sr": 0, "ht": 0, "hr": 0, "rc": 0}
        wrec = [0, 0, 0, 0]
        for item in d["attempts"]:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_value")
            a = u.int_in(item.get("a"), 1, 10 ** 12)
            k = u.int_in(item.get("k"), 0, 1)
            w = u.int_in(item.get("w"), 1, 4)
            r = item.get("r")
            s = u.int_in(item.get("s"), 0, 1)
            if a is None or k is None or w is None or type(r) is not bool or s is None:
                return u.inv(tid, "bad_value")
            if s != (1 if r else 0):
                return u.inv(tid, "bad_value")
            key = "s" if k == 0 else "h"
            buckets[key + "t"] += a
            if r:
                buckets[key + "r"] += a
                buckets["rc"] += 1
                wrec[w - 1] += 1
        all_t = buckets["st"] + buckets["ht"]
        if all_t == 0:
            return u.inv(tid, "bad_value")
        all_r = buckets["sr"] + buckets["hr"]
        return {"task_id": tid, "status": "valid",
                "soft_total_cents": buckets["st"], "soft_recovered_cents": buckets["sr"],
                "hard_total_cents": buckets["ht"], "hard_recovered_cents": buckets["hr"],
                "recovery_bps": u.div_he(all_r * 10000, all_t),
                "soft_recovery_bps": u.div_he(buckets["sr"] * 10000, buckets["st"]) if buckets["st"] else 0,
                "hard_recovery_bps": u.div_he(buckets["hr"] * 10000, buckets["ht"]) if buckets["ht"] else 0,
                "recovered_count": buckets["rc"], "window_recovered": wrec}

    def fn_check_escrow(tid, d, u):
        if not isinstance(d, dict):
            d = {}
        need = []
        for k in ("principal", "interest", "claims", "sellers"):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        if not isinstance(d["claims"], list) or not isinstance(d["sellers"], list):
            return u.inv(tid, "bad_value")
        if len(d["claims"]) > 100 or len(d["sellers"]) > 100 or len(d["sellers"]) == 0:
            return u.inv(tid, "bad_value")
        p = u.int_in(d["principal"], 0, 10 ** 12)
        it = u.int_in(d["interest"], 0, 10 ** 12)
        if p is None or it is None:
            return u.inv(tid, "bad_value")
        st_sum = 0
        pend_sum = 0
        for cl in d["claims"]:
            if not isinstance(cl, dict):
                return u.inv(tid, "bad_value")
            a = u.int_in(cl.get("a"), 0, 10 ** 12)
            st = u.int_in(cl.get("st"), 0, 2)
            if a is None or st is None:
                return u.inv(tid, "bad_value")
            if st == 0:
                st_sum += a
                pend_sum += 0
            elif st == 1:
                pend_sum += a
        ded = st_sum + pend_sum
        net = p + it - ded
        if net < 0:
            return u.inv(tid, "bad_value")
        keys = set()
        ws = []
        for se in d["sellers"]:
            if not isinstance(se, dict):
                return u.inv(tid, "bad_value")
            sid = u.str_id(se.get("id"), 80)
            w = u.int_in(se.get("w"), 1, 10 ** 6)
            if sid is None or w is None:
                return u.inv(tid, "bad_value")
            if sid in keys:
                return u.inv(tid, "bad_value")
            keys.add(sid)
            ws.append(w)
        total_w = sum(ws)
        out = [0] * len(ws)
        frac = [0] * len(ws)
        for i in range(len(ws)):
            q, r = divmod(net * ws[i], total_w)
            out[i] = q
            frac[i] = r
        remain = net - sum(out)
        ordered = sorted(range(len(ws)), key=lambda j: (0 - frac[j], j))
        for i in range(remain):
            out[ordered[i]] += 1
        return {"task_id": tid, "status": "valid", "settled_cents": st_sum,
                "pending_cents": pend_sum, "deducted_cents": ded, "net_cents": net,
                "payouts": out, "payout_sum": sum(out)}

    CHECK_FNS = {
        "fin-ar-autopay-nacha-ppd-batch": fn_check_nacha,
        "fin-ar-borrowing-base-ar-inelig": fn_check_bb,
        "fin-ar-concentration-asc275-pct": fn_check_conc,
        "fin-ar-involuntary-churn-retry": fn_check_churn,
        "fin-ar-ma-escrow-holdback-claim": fn_check_escrow,
    }
    return CHECK_FNS


def _init_b2():
    def chk_server_lease(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cost_cents", "salvage_cents", "tax_rate_bps", "discount_rate_bps", "lease_payment_cents", "lease_months")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cost = u.int_in(d["cost_cents"], 0, 10**12)
        salvage = u.int_in(d["salvage_cents"], 0, 10**12)
        tax = u.int_in(d["tax_rate_bps"], 0, 5000)
        disc = u.int_in(d["discount_rate_bps"], 0, 3000)
        pay = u.int_in(d["lease_payment_cents"], 0, 10**12)
        months = u.int_in(d["lease_months"], 1, 120)
        if None in (cost, salvage, tax, disc, pay, months):
            return u.inv(tid, "bad_int")
        rates = (2000, 3200, 1920, 1152, 1152, 576)
        pv_sh = 0
        for y in range(1, 7):
            dep = u.div_he(cost * rates[y - 1], 10000)
            tv = u.div_he(dep * tax, 10000)
            pv_sh += u.div_he(tv * 10000**y, (10000 + disc) ** y)
        pv_sal = u.div_he(salvage * 10000**6, (10000 + disc) ** 6)
        buy_pv = cost - pv_sh - pv_sal
        mr = u.div_he(disc, 12)
        lsum = 0
        for t in range(1, months + 1):
            lsum += u.div_he(pay * 10000**t, (10000 + mr) ** t)
        lease_pv = u.div_he(lsum * (10000 - tax), 10000)
        diff = buy_pv - lease_pv
        return {"task_id": tid, "status": "valid", "purchase_pv_cents": buy_pv, "lease_pv_cents": lease_pv, "npv_delta_cents": diff, "decision": "lease" if diff > 0 else "buy"}

    def chk_2d_grid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("base_fcf_cents", "base_wacc_bps", "base_growth_bps", "x_wacc_bps", "y_growth_bps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        fcf = u.int_in(d["base_fcf_cents"], 0, 10**12)
        bw = u.int_in(d["base_wacc_bps"], 100, 5000)
        bg = u.int_in(d["base_growth_bps"], 0, 2000)
        xl = d["x_wacc_bps"]
        yl = d["y_growth_bps"]
        if type(xl) is not list or type(yl) is not list or len(xl) != 5 or len(yl) != 5:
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
        grid = []
        for w in xs:
            row = []
            for g in ys:
                row.append(u.div_he(fcf * 10000, w - g))
            grid.append(row)
        return {"task_id": tid, "status": "valid", "base_value_cents": base, "grid": grid, "center_matches": grid[2][2] == base}

    def chk_abc_cost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("pool_setup_cents", "pool_order_cents", "total_setups", "total_orders", "sku_ids", "sku_setups", "sku_orders")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ps = u.int_in(d["pool_setup_cents"], 0, 10**12)
        po = u.int_in(d["pool_order_cents"], 0, 10**12)
        ts = u.int_in(d["total_setups"], 1, 10**9)
        to = u.int_in(d["total_orders"], 1, 10**9)
        ids = d["sku_ids"]
        sl = d["sku_setups"]
        ol = d["sku_orders"]
        if type(ids) is not list or type(sl) is not list or type(ol) is not list:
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
        if None in (ps, po, ts, to):
            return u.inv(tid, "bad_int")
        ss = sum(sus)
        so = sum(ors)
        if ss > ts or so > to or ss <= 0 or so <= 0:
            return u.inv(tid, "bad_driver")
        sa = [0] * n
        oa = [0] * n
        acc = 0
        for i in range(n - 1):
            sa[i] = u.div_he(ps * sus[i], ss)
            acc += sa[i]
        sa[n - 1] = ps - acc
        acc = 0
        for i in range(n - 1):
            oa[i] = u.div_he(po * ors[i], so)
            acc += oa[i]
        oa[n - 1] = po - acc
        rows = []
        tot = 0
        for i in range(n):
            t = sa[i] + oa[i]
            tot += t
            rows.append({"sku": names[i], "setup_cents": sa[i], "order_cents": oa[i], "total_oh_cents": t})
        return {"task_id": tid, "status": "valid", "allocations": rows, "total_allocated_cents": tot, "balanced": tot == ps + po}

    def chk_altman_z(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("wc_cents", "re_cents", "ebit_cents", "mkt_eq_cents", "book_eq_cents", "liab_cents", "assets_cents", "sales_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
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
        if zp > 29900:
            zpu = "safe"
        elif zp < 18100:
            zpu = "distress"
        else:
            zpu = "grey"
        if zq > 29900:
            zqu = "safe"
        elif zq < 18100:
            zqu = "distress"
        else:
            zqu = "grey"
        return {"task_id": tid, "status": "valid", "z_public_bps": zp, "z_private_bps": zq, "zone_public": zpu, "zone_private": zqu}

    def chk_apv_ev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("fcff", "debt", "tv_cents", "tax_bps", "ru_bps", "kd_bps", "distress_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        fc = d["fcff"]
        db = d["debt"]
        if type(fc) is not list or type(db) is not list:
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
        pvts = 0
        for i in range(n):
            t = i + 1
            ev += u.div_he(fv[i] * 10000**t, (10000 + ru) ** t)
            interest = u.div_he(dv[i] * kd, 10000)
            shield = u.div_he(interest * tax, 10000)
            pvts += u.div_he(shield * 10000**t, (10000 + kd) ** t)
        ev += u.div_he(tv * 10000**n, (10000 + ru) ** n)
        pvd = u.div_he(dc * 10000**n, (10000 + ru) ** n)
        return {"task_id": tid, "status": "valid", "unlevered_ev_cents": ev, "pv_tax_shield_cents": pvts, "pv_distress_cents": pvd, "apv_ev_cents": ev + pvts - pvd}

    CHECK_FNS = {
        "fin-fa-server-refresh-lease-buy": chk_server_lease,
        "fin-fpa-2d-sensitivity-grid-mat": chk_2d_grid,
        "fin-fpa-abc-activity-costing": chk_abc_cost,
        "fin-fpa-altman-z-score-distress": chk_altman_z,
        "fin-fpa-apv-tax-shield-valuation": chk_apv_ev,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_finops(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        if d.get("month") is None:
            miss.append("month")
        if d.get("spend_csv") is None and d.get("spend_items") is None:
            miss.append("spend_items")
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("month")) is None:
            return u.inv(tid, "bad_input")
        recs = []
        if d.get("spend_csv") is not None:
            csv = d.get("spend_csv")
            if not isinstance(csv, str):
                return u.inv(tid, "bad_input")
            grid = u.parse_csv(csv, ("tenant", "sku", "spend_cents", "api_calls", "idle_waste_cents", "reserved"), max_rows=50)
            if grid is None or len(grid) == 0:
                return u.inv(tid, "bad_input")
            for row in grid:
                if not isinstance(row, list) or len(row) != 6:
                    return u.inv(tid, "bad_input")
                t = u.str_id(row[0]); s = u.str_id(row[1])
                sp = u.csv_int(row[2], 0, 10**15); ac = u.csv_int(row[3], 0, 10**15); iw = u.csv_int(row[4], 0, 10**15)
                rv = u.csv_bool(row[5])
                if t is None or s is None or sp is None or ac is None or iw is None or rv is None:
                    return u.inv(tid, "bad_input")
                recs.append((t, s, sp, ac, iw, rv))
        else:
            arr = d.get("spend_items")
            if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_input")
            for obj in arr:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_input")
                t = u.str_id(obj.get("tenant")); s = u.str_id(obj.get("sku"))
                sp = u.int_in(obj.get("spend_cents"), 0, 10**15); ac = u.int_in(obj.get("api_calls"), 0, 10**15)
                iw = u.int_in(obj.get("idle_waste_cents"), 0, 10**15); rv = obj.get("reserved")
                if t is None or s is None or sp is None or ac is None or iw is None or type(rv) is not bool:
                    return u.inv(tid, "bad_input")
                recs.append((t, s, sp, ac, iw, rv))
        sk = {}; tn = {}; tot = 0; cnt = 0; rw = 0
        for t, s, sp, ac, iw, rv in recs:
            sk[s] = sk.get(s, 0) + sp
            tn[t] = tn.get(t, 0) + sp
            tot += sp; cnt += ac
            if rv:
                rw += iw
        return {"task_id": tid, "status": "valid", "total_spend_cents": tot,
                "cost_per_call_cents": u.div_he(tot, cnt) if cnt > 0 else 0,
                "ri_waste_cents": rw,
                "sku_allocation_cents": sorted(sk.values()),
                "tenant_allocation_cents": sorted(tn.values())}

    def fn_check_cc(tid, d, u):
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
        arr = d.get("rows")
        if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
            return u.inv(tid, "bad_input")
        a_r = a_c = p_r = p_c = y_r = y_c = b_r = b_c = 0
        for obj in arr:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_input")
            e = u.str_id(obj.get("e"))
            cr = u.int_in(obj.get("cr"), 0, 10**15); cc = u.int_in(obj.get("cc"), 0, 10**15)
            pr = u.int_in(obj.get("pr"), 0, 10**15); pc = u.int_in(obj.get("pc"), 0, 10**15)
            pf = u.int_in(obj.get("pf"), 1, 10**9); bf = u.int_in(obj.get("bf"), 1, 10**9); af = u.int_in(obj.get("af"), 1, 10**9)
            if e is None or cr is None or cc is None or pr is None or pc is None or pf is None or bf is None or af is None:
                return u.inv(tid, "bad_input")
            a_r += u.div_he(cr * af, 1000000); a_c += u.div_he(cc * af, 1000000)
            p_r += u.div_he(cr * pf, 1000000); p_c += u.div_he(cc * pf, 1000000)
            y_r += u.div_he(pr * pf, 1000000); y_c += u.div_he(pc * pf, 1000000)
            b_r += u.div_he(cr * bf, 1000000); b_c += u.div_he(cc * bf, 1000000)
        ga = a_r - a_c; gc = p_r - p_c; gy = y_r - y_c; gb = b_r - b_c
        return {"task_id": tid, "status": "valid", "row_count": len(arr),
                "reported_gp_cents": ga, "constant_currency_gp_cents": gc,
                "prior_gp_cents": gy, "budget_gp_cents": gb,
                "organic_gp_growth_cents": gc - gy,
                "fx_gp_impact_cents": ga - gc,
                "reported_gp_growth_cents": ga - gy,
                "budget_gp_variance_cents": ga - gb}

    def fn_check_margin(tid, d, u):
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
        arr = d.get("jobs")
        if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
            return u.inv(tid, "bad_input")
        imp_tot = 0; c_tot = 0; gp_tot = 0; rows = []
        for obj in arr:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_input")
            j = u.str_id(obj.get("j")); c = u.int_in(obj.get("c"), 1, 10**15)
            ctd = u.int_in(obj.get("ctd"), 0, 10**15); etc = u.int_in(obj.get("etc"), 0, 10**15)
            pm = u.int_in(obj.get("pm"), -100000, 100000)
            if j is None or c is None or ctd is None or etc is None or pm is None:
                return u.inv(tid, "bad_input")
            gp = c - ctd - etc
            nm = u.div_he(gp * 10000, c)
            dlt = nm - pm
            pgp = u.div_he(c * pm, 10000)
            imp = gp - pgp
            imp_tot += imp; c_tot += c; gp_tot += gp
            rows.append((dlt, nm, imp))
        rows.sort()
        return {"task_id": tid, "status": "valid", "job_count": len(arr),
                "total_contract_cents": c_tot, "total_estimated_gp_cents": gp_tot,
                "period_fade_gain_cents": imp_tot,
                "margin_details": [{"delta_bps": a, "new_margin_bps": b, "impact_cents": c} for a, b, c in rows]}

    def fn_check_util(tid, d, u):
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
        sa = sb = samt = scost = sstd = 0
        rows = []
        for obj in arr:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_input")
            n = u.str_id(obj.get("n")); a = u.int_in(obj.get("a"), 1, 10000)
            b = u.int_in(obj.get("b"), 0, 10000); r = u.int_in(obj.get("r"), 1, 10**12)
            amt = u.int_in(obj.get("amt"), 0, 10**15); c = u.int_in(obj.get("c"), 0, 10**15)
            if n is None or a is None or b is None or r is None or amt is None or c is None or b > a:
                return u.inv(tid, "bad_input")
            std = b * r
            ub = u.div_he(b * 10000, a)
            rb = u.div_he(amt * 10000, std) if std > 0 else 0
            er = u.div_he(amt, b) if b > 0 else 0
            gb = u.div_he((amt - c) * 10000, amt) if amt > 0 else 0
            sa += a; sb += b; samt += amt; scost += c; sstd += std
            rows.append((ub, rb, er, gb))
        rows.sort()
        oub = u.div_he(sb * 10000, sa); orb = u.div_he(samt * 10000, sstd) if sstd > 0 else 0
        oer = u.div_he(samt, sb) if sb > 0 else 0; ogb = u.div_he((samt - scost) * 10000, samt) if samt > 0 else 0
        return {"task_id": tid, "status": "valid", "consultant_count": len(arr),
                "available_hours": sa, "billable_hours": sb, "billed_amount_cents": samt,
                "utilization_bps": oub, "realization_bps": orb,
                "effective_rate_cents": oer, "gross_margin_bps": ogb,
                "consultant_details": [{"utilization_bps": a, "realization_bps": b, "effective_rate_cents": c, "gross_margin_bps": d} for a, b, c, d in rows]}

    def fn_check_cre(tid, d, u):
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
        arr = d.get("rents")
        if not isinstance(arr, list) or len(arr) == 0 or len(arr) > 50:
            return u.inv(tid, "bad_input")
        pgi = 0
        for obj in arr:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_input")
            un = u.str_id(obj.get("u")); rr = u.int_in(obj.get("r"), 0, 10**15)
            if un is None or rr is None:
                return u.inv(tid, "bad_input")
            pgi += rr
        vac = u.int_in(d.get("vac"), 0, 10000); opex = u.int_in(d.get("opex"), 0, 10**15)
        capex = u.int_in(d.get("capex"), 0, 10**15); price = u.int_in(d.get("price"), 1, 10**15)
        loan = u.int_in(d.get("loan"), 0, 10**15); rate = u.int_in(d.get("rate"), 0, 100000)
        amort = u.int_in(d.get("amort"), 1, 100); hold = u.int_in(d.get("hold"), 1, 15)
        ecap = u.int_in(d.get("exit_cap"), 1, 100000); growth = u.int_in(d.get("growth", 0), -10000, 100000)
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

    CHECK_FNS = {
        "fin-fpa-cloud-finops-unit-cost": fn_check_finops,
        "fin-fpa-constant-curr-pl-bridge": fn_check_cc,
        "fin-fpa-construction-margin-fade": fn_check_margin,
        "fin-fpa-consulting-util-realize": fn_check_util,
        "fin-fpa-cre-proforma-noi-irr": fn_check_cre,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
