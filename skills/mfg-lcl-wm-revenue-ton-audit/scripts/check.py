#!/usr/bin/env python3
"""Clean-room independent verifier for mfg-lcl-wm-revenue-ton-audit."""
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
  "mfg-lcl-wm-revenue-ton-audit": "mfg-lcl-wm-revenue-ton-audit",
  "mfg-ltl-linear-foot-rule-check": "mfg-ltl-linear-foot-rule-check",
  "mfg-ltl-nmfc-pcf-density-audit": "mfg-ltl-nmfc-pcf-density-audit",
  "mfg-make-vs-buy-crossover-calc": "mfg-make-vs-buy-crossover-calc",
  "mfg-mbl-hbl-consolidation-tie": "mfg-mbl-hbl-consolidation-tie",
  "mfg-milkrun-inbound-route-plan": "mfg-milkrun-inbound-route-plan",
  "mfg-ocean-demurrage-detention": "mfg-ocean-demurrage-detention",
  "mfg-organic-allergen-aisle-qa": "mfg-organic-allergen-aisle-qa",
  "mfg-scope3-cat4-freight-co2e": "mfg-scope3-cat4-freight-co2e",
  "mfg-sds-16section-ghs-audit": "mfg-sds-16section-ghs-audit",
  "mfg-sea-waybill-negotiability-qa": "mfg-sea-waybill-negotiability-qa",
  "mfg-sec301-232-duty-stack": "mfg-sec301-232-duty-stack",
  "onet-1020-maintain-records-goods-ordered-received": "onet-1020-maintain-records-goods-ordered-received",
  "onet-1022-prepare-process-requisitions-purchase-orders": "onet-1022-prepare-process-requisitions-purchase-orders",
  "onet-1025-review-purchase-order-claims-contracts": "onet-1025-review-purchase-order-claims-contracts",
  "onet-1027-develop-implement-purchasing-contract-management": "onet-1027-develop-implement-purchasing-contract-management",
  "onet-1031-review-evaluate-approve-specifications-issuing": "onet-1031-review-evaluate-approve-specifications-issuing",
  "onet-1033-prepare-bid-awards-requiring-board": "onet-1033-prepare-bid-awards-requiring-board",
  "onet-10570-check-passenger-cargo-distributions-fuel": "onet-10570-check-passenger-cargo-distributions-fuel",
  "onet-10578-record-log-books-flight-times": "onet-10578-record-log-books-flight-times"
}
REQ_FIELDS = {
  "mfg-lcl-wm-revenue-ton-audit": [
    "wt_kg",
    "vol_m3_x100",
    "rate_cents",
    "billed_cents"
  ],
  "mfg-ltl-linear-foot-rule-check": [
    "pallets",
    "len_in",
    "max_ft",
    "stackable"
  ],
  "mfg-ltl-nmfc-pcf-density-audit": [
    "wt_lb",
    "cu_ft_x10",
    "billed_class"
  ],
  "mfg-make-vs-buy-crossover-calc": [
    "tool_cents",
    "var_cents",
    "buy_cents",
    "demand"
  ],
  "mfg-mbl-hbl-consolidation-tie": [
    "mbl_pcs",
    "hbl_pcs",
    "mbl_kg",
    "hbl_kg"
  ],
  "mfg-milkrun-inbound-route-plan": [
    "ltl_total",
    "truck_cost",
    "stops",
    "stop_cost"
  ],
  "mfg-ocean-demurrage-detention": [
    "days_held",
    "free_days",
    "tier1_days",
    "r1_cents",
    "r2_cents"
  ],
  "mfg-organic-allergen-aisle-qa": [
    "aisle_gap",
    "min_gap",
    "sanit_ok",
    "organic_above"
  ],
  "mfg-scope3-cat4-freight-co2e": [
    "kg",
    "km",
    "ef_g_tkm"
  ],
  "mfg-sds-16section-ghs-audit": [
    "sec_cnt",
    "has_ghs",
    "has_un14"
  ],
  "mfg-sea-waybill-negotiability-qa": [
    "doc_type",
    "lc_req",
    "telex_ok"
  ],
  "mfg-sec301-232-duty-stack": [
    "val_cents",
    "base_bps",
    "s301_bps",
    "s232_bps"
  ],
  "onet-1020-maintain-records-goods-ordered-received": [
    "ordered",
    "received",
    "damaged"
  ],
  "onet-1022-prepare-process-requisitions-purchase-orders": [
    "qty",
    "unit_cents",
    "auth_cap"
  ],
  "onet-1025-review-purchase-order-claims-contracts": [
    "claim_cents",
    "po_cents",
    "days_late",
    "limit_days"
  ],
  "onet-1027-develop-implement-purchasing-contract-management": [
    "spend_cents",
    "quotes_got",
    "sole_source"
  ],
  "onet-1031-review-evaluate-approve-specifications-issuing": [
    "tech_score",
    "min_tech",
    "bid_cents",
    "est_cents"
  ],
  "onet-1033-prepare-bid-awards-requiring-board": [
    "award_cents",
    "board_cap",
    "bidders",
    "quorum_ok"
  ],
  "onet-10570-check-passenger-cargo-distributions-fuel": [
    "empty_lb",
    "pax_lb",
    "cargo_lb",
    "fuel_lb",
    "mtow_lb"
  ],
  "onet-10578-record-log-books-flight-times": [
    "dist_nm",
    "time_min",
    "fuel_gal"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "mfg-lcl-wm-revenue-ton-audit": [
    "billed_cents",
    "rate_cents",
    "vol_m3_x100",
    "wt_kg"
  ],
  "mfg-ltl-linear-foot-rule-check": [
    "len_in",
    "max_ft",
    "pallets",
    "stackable"
  ],
  "mfg-ltl-nmfc-pcf-density-audit": [
    "billed_class",
    "cu_ft_x10",
    "wt_lb"
  ],
  "mfg-make-vs-buy-crossover-calc": [
    "buy_cents",
    "demand",
    "tool_cents",
    "var_cents"
  ],
  "mfg-mbl-hbl-consolidation-tie": [
    "hbl_kg",
    "hbl_pcs",
    "mbl_kg",
    "mbl_pcs"
  ],
  "mfg-milkrun-inbound-route-plan": [
    "ltl_total",
    "stop_cost",
    "stops",
    "truck_cost"
  ],
  "mfg-ocean-demurrage-detention": [
    "days_held",
    "free_days",
    "r1_cents",
    "r2_cents",
    "tier1_days"
  ],
  "mfg-organic-allergen-aisle-qa": [
    "aisle_gap",
    "min_gap",
    "organic_above",
    "sanit_ok"
  ],
  "mfg-scope3-cat4-freight-co2e": [
    "ef_g_tkm",
    "kg",
    "km"
  ],
  "mfg-sds-16section-ghs-audit": [
    "has_ghs",
    "has_un14",
    "sec_cnt"
  ],
  "mfg-sea-waybill-negotiability-qa": [
    "doc_type",
    "lc_req",
    "telex_ok"
  ],
  "mfg-sec301-232-duty-stack": [
    "base_bps",
    "s232_bps",
    "s301_bps",
    "val_cents"
  ],
  "onet-1020-maintain-records-goods-ordered-received": [
    "damaged",
    "ordered",
    "received"
  ],
  "onet-1022-prepare-process-requisitions-purchase-orders": [
    "auth_cap",
    "qty",
    "unit_cents"
  ],
  "onet-1025-review-purchase-order-claims-contracts": [
    "claim_cents",
    "days_late",
    "limit_days",
    "po_cents"
  ],
  "onet-1027-develop-implement-purchasing-contract-management": [
    "quotes_got",
    "sole_source",
    "spend_cents"
  ],
  "onet-1031-review-evaluate-approve-specifications-issuing": [
    "bid_cents",
    "est_cents",
    "min_tech",
    "tech_score"
  ],
  "onet-1033-prepare-bid-awards-requiring-board": [
    "award_cents",
    "bidders",
    "board_cap",
    "quorum_ok"
  ],
  "onet-10570-check-passenger-cargo-distributions-fuel": [
    "cargo_lb",
    "empty_lb",
    "fuel_lb",
    "mtow_lb",
    "pax_lb"
  ],
  "onet-10578-record-log-books-flight-times": [
    "dist_nm",
    "fuel_gal",
    "time_min"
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

    def fn_check_lcl(tid, d, u):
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
        w = u.int_in(d["wt_kg"], 1, 50000)
        v = u.int_in(d["vol_m3_x100"], 1, 10000)
        r = u.int_in(d["rate_cents"], 100, 1000000)
        b = u.int_in(d["billed_cents"], 0, 10**9)
        if any(x is None for x in (w, v, r, b)):
            return u.inv(tid, "bad_input")
        wt = rhe(w, 10)
        wm = wt if wt >= v else v
        ex = rhe(wm * r, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "wm_x100": wm,
            "exp_cents": ex,
            "overbilled": b > ex,
        }

    def fn_check_ltlf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pallets"], 1, 60)
        l = u.int_in(d["len_in"], 24, 96)
        m = u.int_in(d["max_ft"], 4, 53)
        s = d["stackable"]
        if any(x is None for x in (p, l, m)) or not isinstance(s, bool):
            return u.inv(tid, "bad_input")
        fl = (p // 2 + (p & 1)) if s else p
        rw = fl // 2 + (fl & 1)
        ft = (rw * l + 11) // 12
        return {
            "task_id": tid,
            "status": "valid",
            "floor_spots": fl,
            "lin_ft": ft,
            "lfr_triggered": ft > m,
        }

    def fn_check_nmfc(tid, d, u):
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
        w = u.int_in(d["wt_lb"], 1, 45000)
        c = u.int_in(d["cu_ft_x10"], 1, 50000)
        b = u.int_in(d["billed_class"], 50, 500)
        if any(x is None for x in (w, c, b)):
            return u.inv(tid, "bad_input")
        p10 = rhe(w * 100, c)
        cl = 60 if p10 >= 300 else (70 if p10 >= 150 else (92 if p10 >= 100 else (150 if p10 >= 60 else 250)))
        return {
            "task_id": tid,
            "status": "valid",
            "pcf_x10": p10,
            "calc_class": cl,
            "reclass_dispute": b > cl,
        }

    def fn_check_mkb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tool_cents"], 100, 10**10)
        v = u.int_in(d["var_cents"], 1, 10**7)
        b = u.int_in(d["buy_cents"], 1, 10**7)
        n = u.int_in(d["demand"], 1, 10**7)
        if any(x is None for x in (t, v, b, n)) or b <= v:
            return u.inv(tid, "bad_input")
        diff = b - v
        be = -(-t // diff)
        mk = t + v * n
        by = b * n
        return {
            "task_id": tid,
            "status": "valid",
            "breakeven_qty": be,
            "make_cents": mk,
            "buy_cents": by,
            "choose": "make" if mk <= by else "buy",
        }

    def fn_check_mbl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["mbl_pcs"], 1, 100000)
        b = u.int_in(d["hbl_pcs"], 1, 100000)
        c = u.int_in(d["mbl_kg"], 1, 500000)
        e = u.int_in(d["hbl_kg"], 1, 500000)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "pcs_diff": a - b,
            "kg_diff": c - e,
            "manifest_tied": (a == b) and (c == e),
        }

    CHECK_FNS = {
        "mfg-lcl-wm-revenue-ton-audit": fn_check_lcl,
        "mfg-ltl-linear-foot-rule-check": fn_check_ltlf,
        "mfg-ltl-nmfc-pcf-density-audit": fn_check_nmfc,
        "mfg-make-vs-buy-crossover-calc": fn_check_mkb,
        "mfg-mbl-hbl-consolidation-tie": fn_check_mbl,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_milk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["ltl_total"], 100, 10**9)
        tc = u.int_in(d["truck_cost"], 100, 10**9)
        st = u.int_in(d["stops"], 1, 30)
        sc = u.int_in(d["stop_cost"], 0, 1000000)
        if any(x is None for x in (lt, tc, st, sc)):
            return u.inv(tid, "bad_input")
        mk = tc + st * sc
        df = lt - mk
        return {
            "task_id": tid,
            "status": "valid",
            "milk_cost": mk,
            "savings": df,
            "use_milkrun": mk < lt,
        }

    def fn_check_dem(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["days_held"], 0, 120)
        f = u.int_in(d["free_days"], 0, 30)
        t = u.int_in(d["tier1_days"], 1, 30)
        a = u.int_in(d["r1_cents"], 100, 1000000)
        b = u.int_in(d["r2_cents"], 100, 1000000)
        if any(x is None for x in (h, f, t, a, b)):
            return u.inv(tid, "bad_input")
        ov = h - f if h > f else 0
        if ov <= t:
            fee = ov * a
        else:
            fee = t * a + (ov - t) * b
        return {
            "task_id": tid,
            "status": "valid",
            "bill_days": ov,
            "fee_cents": fee,
        }

    def fn_check_allg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["aisle_gap"], 0, 50)
        m = u.int_in(d["min_gap"], 1, 20)
        s = d["sanit_ok"]
        o = d["organic_above"]
        if g is None or m is None or not isinstance(s, bool) or not isinstance(o, bool):
            return u.inv(tid, "bad_input")
        ok = g >= m
        return {
            "task_id": tid,
            "status": "valid",
            "gap_ok": ok,
            "seg_pass": ok and s and o,
        }

    def fn_check_co2(tid, d, u):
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
        w = u.int_in(d["kg"], 1, 1000000)
        l = u.int_in(d["km"], 1, 30000)
        e = u.int_in(d["ef_g_tkm"], 1, 3000)
        if any(x is None for x in (w, l, e)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tkm": rhe(w * l, 1000),
            "co2e_kg": rhe(w * l * e, 1000000),
        }

    def fn_check_sds(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sec_cnt"], 0, 16)
        g = d["has_ghs"]
        u14 = d["has_un14"]
        if s is None or not isinstance(g, bool) or not isinstance(u14, bool):
            return u.inv(tid, "bad_input")
        rem = 16 - s
        return {
            "task_id": tid,
            "status": "valid",
            "missing_secs": rem,
            "sds_compliant": (rem == 0) and g and u14,
        }

    CHECK_FNS = {
        "mfg-milkrun-inbound-route-plan": fn_check_milk,
        "mfg-ocean-demurrage-detention": fn_check_dem,
        "mfg-organic-allergen-aisle-qa": fn_check_allg,
        "mfg-scope3-cat4-freight-co2e": fn_check_co2,
        "mfg-sds-16section-ghs-audit": fn_check_sds,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_swb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dt = d["doc_type"]
        lc = d["lc_req"]
        tx = d["telex_ok"]
        if type(dt) is not str or dt not in {"waybill", "orig_bol"} or not isinstance(lc, bool) or not isinstance(tx, bool):
            return u.inv(tid, "bad_input")
        is_bol = dt == "orig_bol"
        if not is_bol:
            rm = "direct_id"
        elif tx:
            rm = "telex_release"
        else:
            rm = "surrender_orig"
        return {
            "task_id": tid,
            "status": "valid",
            "negotiable": is_bol,
            "lc_compliant": True if (not lc or is_bol) else False,
            "release_mode": rm,
        }

    def fn_check_s301(tid, d, u):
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
        v = u.int_in(d["val_cents"], 100, 10**10)
        a = u.int_in(d["base_bps"], 0, 5000)
        b = u.int_in(d["s301_bps"], 0, 5000)
        c = u.int_in(d["s232_bps"], 0, 5000)
        if any(x is None for x in (v, a, b, c)):
            return u.inv(tid, "bad_input")
        tot = a + b + c
        return {
            "task_id": tid,
            "status": "valid",
            "stack_bps": tot,
            "duty_cents": rhe(v * tot, 10000),
        }

    def fn_check_porec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["ordered"], 1, 100000)
        r = u.int_in(d["received"], 0, 100000)
        b = u.int_in(d["damaged"], 0, 100000)
        if any(x is None for x in (o, r, b)) or b > r:
            return u.inv(tid, "bad_input")
        ok = r - b
        sh = o - ok if o > ok else 0
        return {
            "task_id": tid,
            "status": "valid",
            "good_qty": ok,
            "short_qty": sh,
            "complete": sh == 0,
        }

    def fn_check_reqpo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["qty"], 1, 100000)
        p = u.int_in(d["unit_cents"], 1, 10**8)
        c = u.int_in(d["auth_cap"], 1, 10**9)
        if any(x is None for x in (q, p, c)):
            return u.inv(tid, "bad_input")
        amt = q * p
        return {
            "task_id": tid,
            "status": "valid",
            "po_cents": amt,
            "auto_approve": amt <= c,
        }

    def fn_check_poclm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["claim_cents"], 1, 10**9)
        b = u.int_in(d["po_cents"], 1, 10**9)
        c = u.int_in(d["days_late"], 0, 365)
        e = u.int_in(d["limit_days"], 1, 365)
        if any(x is None for x in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        t = c <= e
        k = a <= b
        return {
            "task_id": tid,
            "status": "valid",
            "timely": t,
            "cap_ok": k,
            "conforms": t and k,
        }

    CHECK_FNS = {
        "mfg-sea-waybill-negotiability-qa": fn_check_swb,
        "mfg-sec301-232-duty-stack": fn_check_s301,
        "onet-1020-maintain-records-goods-ordered-received": fn_check_porec,
        "onet-1022-prepare-process-requisitions-purchase-orders": fn_check_reqpo,
        "onet-1025-review-purchase-order-claims-contracts": fn_check_poclm,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_pol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["spend_cents"], 1, 10**10)
        q = u.int_in(d["quotes_got"], 1, 20)
        sole = d["sole_source"]
        if s is None or q is None or not isinstance(sole, bool):
            return u.inv(tid, "bad_input")
        if sole or s < 1000000:
            need_q = 1
        elif s < 5000000:
            need_q = 2
        else:
            need_q = 3
        return {
            "task_id": tid,
            "status": "valid",
            "req_quotes": need_q,
            "policy_ok": q >= need_q,
        }

    def fn_check_bidsp(tid, d, u):
        def rhe(n, q):
            neg = (n < 0) ^ (q < 0)
            an, aq = abs(n), abs(q)
            a, b = divmod(an, aq)
            if 2 * b > aq or (2 * b == aq and (a & 1)):
                a += 1
            return -a if neg else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tech_score"], 0, 100)
        m = u.int_in(d["min_tech"], 1, 100)
        b = u.int_in(d["bid_cents"], 1, 10**10)
        e = u.int_in(d["est_cents"], 1, 10**10)
        if any(x is None for x in (t, m, b, e)):
            return u.inv(tid, "bad_input")
        vb = rhe((b - e) * 10000, e)
        tok = t >= m
        return {
            "task_id": tid,
            "status": "valid",
            "var_bps": vb,
            "tech_ok": tok,
            "award_ok": tok and vb <= 1000,
        }

    def fn_check_brdb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["award_cents"], 1, 10**11)
        c = u.int_in(d["board_cap"], 1, 10**11)
        n = u.int_in(d["bidders"], 1, 50)
        q = d["quorum_ok"]
        if any(x is None for x in (a, c, n)) or not isinstance(q, bool):
            return u.inv(tid, "bad_input")
        br = a >= c
        return {
            "task_id": tid,
            "status": "valid",
            "board_req": br,
            "competitive": n >= 3,
            "ready_vote": True if (not br or q) else False,
        }

    def fn_check_wbf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["empty_lb"], 500, 500000)
        p = u.int_in(d["pax_lb"], 0, 200000)
        c = u.int_in(d["cargo_lb"], 0, 300000)
        f = u.int_in(d["fuel_lb"], 100, 400000)
        m = u.int_in(d["mtow_lb"], 1000, 1000000)
        if any(x is None for x in (e, p, c, f, m)):
            return u.inv(tid, "bad_input")
        g = e + p + c + f
        return {
            "task_id": tid,
            "status": "valid",
            "gross_lb": g,
            "margin_lb": m - g,
            "within_mtow": g <= m,
        }

    def fn_check_fltl(tid, d, u):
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
        n = u.int_in(d["dist_nm"], 1, 12000)
        t = u.int_in(d["time_min"], 1, 1440)
        f = u.int_in(d["fuel_gal"], 1, 100000)
        if any(x is None for x in (n, t, f)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "gs_kt": rhe(n * 60, t),
            "gph_x10": rhe(f * 600, t),
        }

    CHECK_FNS = {
        "onet-1027-develop-implement-purchasing-contract-management": fn_check_pol,
        "onet-1031-review-evaluate-approve-specifications-issuing": fn_check_bidsp,
        "onet-1033-prepare-bid-awards-requiring-board": fn_check_brdb,
        "onet-10570-check-passenger-cargo-distributions-fuel": fn_check_wbf,
        "onet-10578-record-log-books-flight-times": fn_check_fltl,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "LCL ocean cargo dims & kg to Weight/Measure (W/M) revenue-ton invoice check": "mfg-lcl-wm-revenue-ton-audit",
  "Multi-pallet LTL tender dimensions to linear-foot & cubic-capacity fee audit": "mfg-ltl-linear-foot-rule-check",
  "Pallet dims/weights + carrier reweigh bill to PCF density & NMFC class audit": "mfg-ltl-nmfc-pcf-density-audit",
  "In-house tooling/variable costs vs supplier quotes to breakeven volume table": "mfg-make-vs-buy-crossover-calc",
  "Master BOL and House BOL manifests to piece-count and weight tie-out": "mfg-mbl-hbl-consolidation-tie",
  "Supplier pickup windows + LTL quotes to consolidated milk-run vs LTL cost": "mfg-milkrun-inbound-route-plan",
  "Container discharge, gate-out & empty-return dates to demurrage/per-diem calc": "mfg-ocean-demurrage-detention",
  "Warehouse storage log + sanitation tickets to organic/allergen segregation QA": "mfg-organic-allergen-aisle-qa",
  "Multi-leg shipment weights/modes/distances to GLEC Scope 3 tCO2e inventory": "mfg-scope3-cat4-freight-co2e",
  "Safety Data Sheet text to 16-section GHS H/P-code & Section 14 UN audit": "mfg-sds-16section-ghs-audit",
  "Ocean shipping instructions to Sea Waybill vs Original BOL release audit": "mfg-sea-waybill-negotiability-qa",
  "Import HTS lines + origin countries to Section 301/232 stacked tariff JSON": "mfg-sec301-232-duty-stack",
  "Maintain records of goods ordered and received": "onet-1020-maintain-records-goods-ordered-received",
  "Prepare and process requisitions and purchase orders for supplies and equipment": "onet-1022-prepare-process-requisitions-purchase-orders",
  "Review purchase order claims and contracts for conformance to company policy": "onet-1025-review-purchase-order-claims-contracts",
  "Develop and implement purchasing and contract management instructions, policies, and procedures": "onet-1027-develop-implement-purchasing-contract-management",
  "Review, evaluate, and approve specifications for issuing and awarding bids": "onet-1031-review-evaluate-approve-specifications-issuing",
  "Prepare bid awards requiring board approval": "onet-1033-prepare-bid-awards-requiring-board",
  "Check passenger and cargo distributions and fuel amounts to ensure that weight and balance specifications are met": "onet-10570-check-passenger-cargo-distributions-fuel",
  "Record in log books information, such as flight times, distances flown, and fuel consumption": "onet-10578-record-log-books-flight-times"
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
