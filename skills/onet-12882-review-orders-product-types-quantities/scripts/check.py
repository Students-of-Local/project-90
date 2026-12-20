#!/usr/bin/env python3
"""Clean-room independent verifier for onet-12882-review-orders-product-types-quantities."""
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
  "onet-12882-review-orders-product-types-quantities": "onet-12882-review-orders-product-types-quantities",
  "onet-12883-maintain-records-business-transactions-product": "onet-12883-maintain-records-business-transactions-product",
  "onet-12884-examine-test-crops-products-estimate": "onet-12884-examine-test-crops-products-estimate",
  "onet-12888-estimate-land-production-possibilities-surveying": "onet-12888-estimate-land-production-possibilities-surveying",
  "onet-15621-write-proposals-project-reports-informational": "onet-15621-write-proposals-project-reports-informational",
  "onet-15691-document-physical-supply-chain-workflows": "onet-15691-document-physical-supply-chain-workflows",
  "onet-15696-analyze-inventories-how-increase-inventory": "onet-15696-analyze-inventories-how-increase-inventory",
  "onet-15697-analyze-about-supplier-performance-procurement": "onet-15697-analyze-about-supplier-performance-procurement",
  "onet-15700-develop-coordination-supply-chain-management": "onet-15700-develop-coordination-supply-chain-management",
  "onet-15705-maintain-inventory-shipping-supplies-boxes": "onet-15705-maintain-inventory-shipping-supplies-boxes",
  "onet-15725-develop-revise-business-plans-online": "onet-15725-develop-revise-business-plans-online",
  "onet-15794-perform-direct-inventory-investigations-response": "onet-15794-perform-direct-inventory-investigations-response",
  "onet-15805-monitor-compliance-operational-safety-inventory": "onet-15805-monitor-compliance-operational-safety-inventory",
  "onet-15866-develop-specifications-equipment-tools-facility": "onet-15866-develop-specifications-equipment-tools-facility",
  "onet-15867-review-contractual-commitments-customer-specifica": "onet-15867-review-contractual-commitments-customer-specifica",
  "onet-15868-prepare-validate-documentation-automated-logistic": "onet-15868-prepare-validate-documentation-automated-logistic",
  "onet-15876-analyze-interpret-logistics-data-involving": "onet-15876-analyze-interpret-logistics-data-involving",
  "onet-15881-identify-opportunities-inventory-reductions": "onet-15881-identify-opportunities-inventory-reductions",
  "onet-15883-enter-logistics-data-databases": "onet-15883-enter-logistics-data-databases",
  "onet-15884-develop-maintain-payment-accuracy-vendor": "onet-15884-develop-maintain-payment-accuracy-vendor"
}
REQ_FIELDS = {
  "onet-12882-review-orders-product-types-quantities": [
    "orders",
    "req_qty",
    "avail_q",
    "skus_n"
  ],
  "onet-12883-maintain-records-business-transactions-product": [
    "txns",
    "matched_t",
    "sys_qty",
    "phy_qty"
  ],
  "onet-12884-examine-test-crops-products-estimate": [
    "lots",
    "grade_a",
    "moist_bps",
    "max_bps"
  ],
  "onet-12888-estimate-land-production-possibilities-surveying": [
    "acres",
    "yld_bu",
    "px_cts",
    "cost_cts"
  ],
  "onet-15621-write-proposals-project-reports-informational": [
    "docs",
    "rev_ok",
    "tech_ok",
    "sub_ok"
  ],
  "onet-15691-document-physical-supply-chain-workflows": [
    "steps",
    "doc_st",
    "mapped_s",
    "gap_cnt"
  ],
  "onet-15696-analyze-inventories-how-increase-inventory": [
    "cogs_k",
    "avg_inv_k",
    "waste_k",
    "min_trn"
  ],
  "onet-15697-analyze-about-supplier-performance-procurement": [
    "pos_tot",
    "otd_pos",
    "def_ppm",
    "max_ppm"
  ],
  "onet-15700-develop-coordination-supply-chain-management": [
    "teams",
    "aligned_t",
    "handoffs",
    "fail_ho"
  ],
  "onet-15705-maintain-inventory-shipping-supplies-boxes": [
    "boxes_u",
    "daily_b",
    "min_box",
    "order_b"
  ],
  "onet-15725-develop-revise-business-plans-online": [
    "skus",
    "rev_k",
    "cost_k",
    "min_gm"
  ],
  "onet-15794-perform-direct-inventory-investigations-response": [
    "book_u",
    "count_u",
    "tol_bps",
    "open_inv"
  ],
  "onet-15805-monitor-compliance-operational-safety-inventory": [
    "audits",
    "pass_a",
    "sec_ok",
    "open_cap"
  ],
  "onet-15866-develop-specifications-equipment-tools-facility": [
    "assets",
    "spec_ok",
    "cap_u",
    "load_u"
  ],
  "onet-15867-review-contractual-commitments-customer-specifica": [
    "clauses",
    "met_cl",
    "cust_ok",
    "pen_k"
  ],
  "onet-15868-prepare-validate-documentation-automated-logistic": [
    "edi_msgs",
    "valid_m",
    "err_m",
    "ack_m"
  ],
  "onet-15876-analyze-interpret-logistics-data-involving": [
    "fcst_u",
    "act_u",
    "fill_bps",
    "min_fill"
  ],
  "onet-15881-identify-opportunities-inventory-reductions": [
    "cur_k",
    "tgt_k",
    "hold_bps",
    "slow_k"
  ],
  "onet-15883-enter-logistics-data-databases": [
    "rows_in",
    "valid_r",
    "dup_r",
    "err_r"
  ],
  "onet-15884-develop-maintain-payment-accuracy-vendor": [
    "invs",
    "exact_p",
    "over_cts",
    "disp_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-12882-review-orders-product-types-quantities": [
    "avail_q",
    "orders",
    "req_qty",
    "skus_n"
  ],
  "onet-12883-maintain-records-business-transactions-product": [
    "matched_t",
    "phy_qty",
    "sys_qty",
    "txns"
  ],
  "onet-12884-examine-test-crops-products-estimate": [
    "grade_a",
    "lots",
    "max_bps",
    "moist_bps"
  ],
  "onet-12888-estimate-land-production-possibilities-surveying": [
    "acres",
    "cost_cts",
    "px_cts",
    "yld_bu"
  ],
  "onet-15621-write-proposals-project-reports-informational": [
    "docs",
    "rev_ok",
    "sub_ok",
    "tech_ok"
  ],
  "onet-15691-document-physical-supply-chain-workflows": [
    "doc_st",
    "gap_cnt",
    "mapped_s",
    "steps"
  ],
  "onet-15696-analyze-inventories-how-increase-inventory": [
    "avg_inv_k",
    "cogs_k",
    "min_trn",
    "waste_k"
  ],
  "onet-15697-analyze-about-supplier-performance-procurement": [
    "def_ppm",
    "max_ppm",
    "otd_pos",
    "pos_tot"
  ],
  "onet-15700-develop-coordination-supply-chain-management": [
    "aligned_t",
    "fail_ho",
    "handoffs",
    "teams"
  ],
  "onet-15705-maintain-inventory-shipping-supplies-boxes": [
    "boxes_u",
    "daily_b",
    "min_box",
    "order_b"
  ],
  "onet-15725-develop-revise-business-plans-online": [
    "cost_k",
    "min_gm",
    "rev_k",
    "skus"
  ],
  "onet-15794-perform-direct-inventory-investigations-response": [
    "book_u",
    "count_u",
    "open_inv",
    "tol_bps"
  ],
  "onet-15805-monitor-compliance-operational-safety-inventory": [
    "audits",
    "open_cap",
    "pass_a",
    "sec_ok"
  ],
  "onet-15866-develop-specifications-equipment-tools-facility": [
    "assets",
    "cap_u",
    "load_u",
    "spec_ok"
  ],
  "onet-15867-review-contractual-commitments-customer-specifica": [
    "clauses",
    "cust_ok",
    "met_cl",
    "pen_k"
  ],
  "onet-15868-prepare-validate-documentation-automated-logistic": [
    "ack_m",
    "edi_msgs",
    "err_m",
    "valid_m"
  ],
  "onet-15876-analyze-interpret-logistics-data-involving": [
    "act_u",
    "fcst_u",
    "fill_bps",
    "min_fill"
  ],
  "onet-15881-identify-opportunities-inventory-reductions": [
    "cur_k",
    "hold_bps",
    "slow_k",
    "tgt_k"
  ],
  "onet-15883-enter-logistics-data-databases": [
    "dup_r",
    "err_r",
    "rows_in",
    "valid_r"
  ],
  "onet-15884-develop-maintain-payment-accuracy-vendor": [
    "disp_cnt",
    "exact_p",
    "invs",
    "over_cts"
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

    def fn_check_orv(tid, d, u):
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
        o = u.int_in(d["orders"], 1, 50000)
        r = u.int_in(d["req_qty"], 1, 10**7)
        a = u.int_in(d["avail_q"], 0, 10**7)
        s = u.int_in(d["skus_n"], 1, 50000)
        if any(v is None for v in (o, r, a, s)):
            return u.inv(tid, "bad_input")
        gap = r - a if r > a else 0
        cap = a if a < r else r
        rate = rhe(cap * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["short_qty"] = gap
        res["fill_bps"] = rate
        res["demand_met"] = a >= r
        return res

    def fn_check_txi(tid, d, u):
        def rhe(n, q):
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
        t = u.int_in(d["txns"], 1, 100000)
        m = u.int_in(d["matched_t"], 0, 100000)
        s = u.int_in(d["sys_qty"], 0, 10**7)
        p = u.int_in(d["phy_qty"], 0, 10**7)
        if any(v is None for v in (t, m, s, p)) or m > t:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, t)
        diff = p - s
        out = {"task_id": tid, "status": "valid"}
        out["match_bps"] = rate
        out["qty_delta"] = diff
        out["books_tied"] = (m == t) and (diff == 0)
        return out

    def fn_check_crp(tid, d, u):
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
        l = u.int_in(d["lots"], 1, 50000)
        g = u.int_in(d["grade_a"], 0, 50000)
        m = u.int_in(d["moist_bps"], 0, 10000)
        x = u.int_in(d["max_bps"], 1, 10000)
        if any(v is None for v in (l, g, m, x)) or g > l:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, l)
        ex = m - x if m > x else 0
        res = {"task_id": tid, "status": "valid"}
        res["grade_a_bps"] = rate
        res["moist_over"] = ex
        res["lot_pass"] = (m <= x) and (rate >= 8000)
        return res

    def fn_check_lnd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["acres"], 1, 500000)
        y = u.int_in(d["yld_bu"], 1, 1000)
        p = u.int_in(d["px_cts"], 1, 100000)
        c = u.int_in(d["cost_cts"], 1, 10**7)
        if any(v is None for v in (a, y, p, c)):
            return u.inv(tid, "bad_input")
        bu = y * a
        margin = a * (y * p - c)
        out = {"task_id": tid, "status": "valid"}
        out["total_bu"] = bu
        out["net_cts"] = margin
        out["profitable"] = margin > 0
        return out

    def fn_check_wwp(tid, d, u):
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
        n = u.int_in(d["docs"], 1, 5000)
        r = u.int_in(d["rev_ok"], 0, 5000)
        t = u.int_in(d["tech_ok"], 0, 5000)
        s = u.int_in(d["sub_ok"], 0, 5000)
        if any(v is None for v in (n, r, t, s)) or max(r, t, s) > n:
            return u.inv(tid, "bad_input")
        sm = r + t + s
        rate = rhe(sm * 10000, 3 * n)
        miss_c = (n - r) + (n - t) + (n - s)
        res = {"task_id": tid, "status": "valid"}
        res["ready_bps"] = rate
        res["doc_gaps"] = miss_c
        res["pub_ok"] = miss_c == 0
        return res

    CHECK_FNS = {
        "onet-12882-review-orders-product-types-quantities": fn_check_orv,
        "onet-12883-maintain-records-business-transactions-product": fn_check_txi,
        "onet-12884-examine-test-crops-products-estimate": fn_check_crp,
        "onet-12888-estimate-land-production-possibilities-surveying": fn_check_lnd,
        "onet-15621-write-proposals-project-reports-informational": fn_check_wwp,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_wfl(tid, d, u):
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
        s = u.int_in(d["steps"], 1, 5000)
        dc = u.int_in(d["doc_st"], 0, 5000)
        m = u.int_in(d["mapped_s"], 0, 5000)
        g = u.int_in(d["gap_cnt"], 0, 5000)
        if any(v is None for v in (s, dc, m, g)) or dc > s or m > s:
            return u.inv(tid, "bad_input")
        rd = rhe(dc * 10000, s)
        rm = rhe(m * 10000, s)
        res = {"task_id": tid, "status": "valid"}
        res["doc_bps"] = rd
        res["map_bps"] = rm
        res["wf_clean"] = (dc == s) and (m == s) and (g == 0)
        return res

    def fn_check_itr(tid, d, u):
        def rhe(n, q):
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
        c = u.int_in(d["cogs_k"], 1, 10**8)
        i = u.int_in(d["avg_inv_k"], 1, 10**8)
        w = u.int_in(d["waste_k"], 0, 10**7)
        m = u.int_in(d["min_trn"], 1, 1000)
        if any(v is None for v in (c, i, w, m)):
            return u.inv(tid, "bad_input")
        tx = rhe(c * 10, i)
        wb = rhe(w * 10000, c)
        out = {"task_id": tid, "status": "valid"}
        out["turns_x10"] = tx
        out["waste_bps"] = wb
        out["inv_healthy"] = (tx >= 10 * m) and (wb <= 200)
        return out

    def fn_check_spf(tid, d, u):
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
        p = u.int_in(d["pos_tot"], 1, 100000)
        o = u.int_in(d["otd_pos"], 0, 100000)
        df = u.int_in(d["def_ppm"], 0, 1000000)
        m = u.int_in(d["max_ppm"], 1, 1000000)
        if any(v is None for v in (p, o, df, m)) or o > p:
            return u.inv(tid, "bad_input")
        rate = rhe(o * 10000, p)
        ex = df - m if df > m else 0
        res = {"task_id": tid, "status": "valid"}
        res["otd_bps"] = rate
        res["ppm_excess"] = ex
        res["tier1_sup"] = (rate >= 9500) and (df <= m)
        return res

    def fn_check_scc(tid, d, u):
        def rhe(n, q):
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
        t = u.int_in(d["teams"], 1, 500)
        a = u.int_in(d["aligned_t"], 0, 500)
        h = u.int_in(d["handoffs"], 1, 50000)
        f = u.int_in(d["fail_ho"], 0, 50000)
        if any(v is None for v in (t, a, h, f)) or a > t or f > h:
            return u.inv(tid, "bad_input")
        ra = rhe(a * 10000, t)
        rh = rhe((h - f) * 10000, h)
        out = {"task_id": tid, "status": "valid"}
        out["align_bps"] = ra
        out["handoff_bps"] = rh
        out["coord_ok"] = (a == t) and (f == 0)
        return out

    def fn_check_box(tid, d, u):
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
        b = u.int_in(d["boxes_u"], 0, 10**7)
        r = u.int_in(d["daily_b"], 1, 10**6)
        m = u.int_in(d["min_box"], 0, 10**7)
        o = u.int_in(d["order_b"], 0, 10**7)
        if any(v is None for v in (b, r, m, o)):
            return u.inv(tid, "bad_input")
        sm = b + o
        days = rhe(sm * 10, r)
        gap = m - sm if m > sm else 0
        res = {"task_id": tid, "status": "valid"}
        res["dos_x10"] = days
        res["short_boxes"] = gap
        res["need_restock"] = b < m
        return res

    CHECK_FNS = {
        "onet-15691-document-physical-supply-chain-workflows": fn_check_wfl,
        "onet-15696-analyze-inventories-how-increase-inventory": fn_check_itr,
        "onet-15697-analyze-about-supplier-performance-procurement": fn_check_spf,
        "onet-15700-develop-coordination-supply-chain-management": fn_check_scc,
        "onet-15705-maintain-inventory-shipping-supplies-boxes": fn_check_box,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_onl(tid, d, u):
        def rhe(n, q):
            sgn = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            r = a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
            return sgn * r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["skus"], 1, 100000)
        r = u.int_in(d["rev_k"], 1, 10**8)
        c = u.int_in(d["cost_k"], 0, 10**8)
        m = u.int_in(d["min_gm"], 0, 10000)
        if any(v is None for v in (s, r, c, m)):
            return u.inv(tid, "bad_input")
        prof = r - c
        rate = rhe(prof * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["gross_k"] = prof
        res["gm_bps"] = rate
        res["plan_viable"] = (rate >= m) and (r > c)
        return res

    def fn_check_shr(tid, d, u):
        def rhe(n, q):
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
        b = u.int_in(d["book_u"], 1, 10**7)
        c = u.int_in(d["count_u"], 0, 10**7)
        t = u.int_in(d["tol_bps"], 0, 10000)
        o = u.int_in(d["open_inv"], 0, 5000)
        if any(v is None for v in (b, c, t, o)):
            return u.inv(tid, "bad_input")
        loss = b - c if b > c else 0
        rate = rhe(loss * 10000, b)
        out = {"task_id": tid, "status": "valid"}
        out["shrink_u"] = loss
        out["shrink_bps"] = rate
        out["investigate"] = (rate > t) or (o >= 1)
        return out

    def fn_check_siv2(tid, d, u):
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
        a = u.int_in(d["audits"], 1, 5000)
        p = u.int_in(d["pass_a"], 0, 5000)
        s = u.int_in(d["sec_ok"], 0, 5000)
        o = u.int_in(d["open_cap"], 0, 5000)
        if any(v is None for v in (a, p, s, o)) or p > a or s > a:
            return u.inv(tid, "bad_input")
        rp = rhe(p * 10000, a)
        rs = rhe(s * 10000, a)
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rp
        res["sec_bps"] = rs
        res["site_ok"] = (p == a) and (s == a) and (o == 0)
        return res

    def fn_check_fac(tid, d, u):
        def rhe(n, q):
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
        a = u.int_in(d["assets"], 1, 50000)
        s = u.int_in(d["spec_ok"], 0, 50000)
        c = u.int_in(d["cap_u"], 1, 10**7)
        l = u.int_in(d["load_u"], 0, 10**7)
        if any(v is None for v in (a, s, c, l)) or s > a:
            return u.inv(tid, "bad_input")
        rs = rhe(s * 10000, a)
        ru = rhe(l * 10000, c)
        out = {"task_id": tid, "status": "valid"}
        out["spec_bps"] = rs
        out["util_bps"] = ru
        out["fac_ready"] = (s == a) and (l <= c)
        return out

    def fn_check_cmt(tid, d, u):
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
        c = u.int_in(d["clauses"], 1, 5000)
        m = u.int_in(d["met_cl"], 0, 5000)
        o = u.int_in(d["cust_ok"], 0, 5000)
        p = u.int_in(d["pen_k"], 0, 10**7)
        if any(v is None for v in (c, m, o, p)) or m > c or o > c:
            return u.inv(tid, "bad_input")
        rm = rhe(m * 10000, c)
        ro = rhe(o * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["met_bps"] = rm
        res["cust_bps"] = ro
        res["cmt_clear"] = (m == c) and (o == c) and (p == 0)
        return res

    CHECK_FNS = {
        "onet-15725-develop-revise-business-plans-online": fn_check_onl,
        "onet-15794-perform-direct-inventory-investigations-response": fn_check_shr,
        "onet-15805-monitor-compliance-operational-safety-inventory": fn_check_siv2,
        "onet-15866-develop-specifications-equipment-tools-facility": fn_check_fac,
        "onet-15867-review-contractual-commitments-customer-specifica": fn_check_cmt,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_aut(tid, d, u):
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
        m = u.int_in(d["edi_msgs"], 1, 500000)
        v = u.int_in(d["valid_m"], 0, 500000)
        e = u.int_in(d["err_m"], 0, 500000)
        a = u.int_in(d["ack_m"], 0, 500000)
        if any(x is None for x in (m, v, e, a)) or v + e != m or a > v:
            return u.inv(tid, "bad_input")
        rv = rhe(v * 10000, m)
        ra = rhe(a * 10000, m)
        res = {"task_id": tid, "status": "valid"}
        res["valid_bps"] = rv
        res["ack_bps"] = ra
        res["edi_clean"] = (e == 0) and (a == m)
        return res

    def fn_check_ldt(tid, d, u):
        def rhe(n, q):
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
        f = u.int_in(d["fcst_u"], 1, 10**7)
        a = u.int_in(d["act_u"], 1, 10**7)
        b = u.int_in(d["fill_bps"], 0, 10000)
        m = u.int_in(d["min_fill"], 1, 10000)
        if any(v is None for v in (f, a, b, m)):
            return u.inv(tid, "bad_input")
        diff = a - f if a >= f else f - a
        eb = rhe(diff * 10000, a)
        short = m - b if m > b else 0
        out = {"task_id": tid, "status": "valid"}
        out["err_bps"] = eb
        out["fill_gap"] = short
        out["plan_accurate"] = (eb <= 1000) and (b >= m)
        return out

    def fn_check_ird(tid, d, u):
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
        c = u.int_in(d["cur_k"], 1, 10**8)
        t = u.int_in(d["tgt_k"], 1, 10**8)
        h = u.int_in(d["hold_bps"], 0, 5000)
        s = u.int_in(d["slow_k"], 0, 10**8)
        if any(v is None for v in (c, t, h, s)) or s > c:
            return u.inv(tid, "bad_input")
        ov = c - t if c > t else 0
        sav = rhe(ov * h, 10000)
        res = {"task_id": tid, "status": "valid"}
        res["excess_k"] = ov
        res["save_yr_k"] = sav
        res["can_reduce"] = (ov >= 1) or (s >= 1)
        return res

    def fn_check_ldb(tid, d, u):
        def rhe(n, q):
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
        r = u.int_in(d["rows_in"], 1, 10**7)
        v = u.int_in(d["valid_r"], 0, 10**7)
        p = u.int_in(d["dup_r"], 0, 10**7)
        e = u.int_in(d["err_r"], 0, 10**7)
        if any(x is None for x in (r, v, p, e)) or v + p + e != r:
            return u.inv(tid, "bad_input")
        rate = rhe(v * 10000, r)
        bad = p + e
        out = {"task_id": tid, "status": "valid"}
        out["valid_bps"] = rate
        out["rejected_r"] = bad
        out["load_clean"] = bad == 0
        return out

    def fn_check_vpy(tid, d, u):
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
        n = u.int_in(d["invs"], 1, 100000)
        e = u.int_in(d["exact_p"], 0, 100000)
        o = u.int_in(d["over_cts"], 0, 10**10)
        dc = u.int_in(d["disp_cnt"], 0, 100000)
        if any(v is None for v in (n, e, o, dc)) or e > n or dc > n:
            return u.inv(tid, "bad_input")
        rate = rhe(e * 10000, n)
        rem = n - e
        res = {"task_id": tid, "status": "valid"}
        res["exact_bps"] = rate
        res["err_invs"] = rem
        res["ap_clean"] = (rem == 0) and (o == 0) and (dc == 0)
        return res

    CHECK_FNS = {
        "onet-15868-prepare-validate-documentation-automated-logistic": fn_check_aut,
        "onet-15876-analyze-interpret-logistics-data-involving": fn_check_ldt,
        "onet-15881-identify-opportunities-inventory-reductions": fn_check_ird,
        "onet-15883-enter-logistics-data-databases": fn_check_ldb,
        "onet-15884-develop-maintain-payment-accuracy-vendor": fn_check_vpy,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Review orders to determine product types and quantities required to meet demand": "onet-12882-review-orders-product-types-quantities",
  "Maintain records of business transactions and product inventories": "onet-12883-maintain-records-business-transactions-product",
  "Examine or test crops or products to estimate their value, determine their grade": "onet-12884-examine-test-crops-products-estimate",
  "Estimate land production possibilities, surveying property and studying factors such as crop rotation history": "onet-12888-estimate-land-production-possibilities-surveying",
  "Write proposals, project reports, informational brochures, or other documents on wastewater purification": "onet-15621-write-proposals-project-reports-informational",
  "Document physical supply chain processes": "onet-15691-document-physical-supply-chain-workflows",
  "Analyze inventories to determine how to increase inventory turns, reduce waste, or optimize customer service": "onet-15696-analyze-inventories-how-increase-inventory",
  "Analyze information about supplier performance or procurement program success": "onet-15697-analyze-about-supplier-performance-procurement",
  "Develop procedures for coordination of supply chain management with other functional areas": "onet-15700-develop-coordination-supply-chain-management",
  "Maintain inventory of shipping supplies": "onet-15705-maintain-inventory-shipping-supplies-boxes",
  "Develop or revise business plans for online business, emphasizing factors such as product line, pricing": "onet-15725-develop-revise-business-plans-online",
  "Perform or direct inventory investigations in response to shrink results outside of acceptable ranges": "onet-15794-perform-direct-inventory-investigations-response",
  "Monitor compliance to operational, safety, or inventory control procedures, including physical security standards": "onet-15805-monitor-compliance-operational-safety-inventory",
  "Develop specifications for equipment, tools, facility layouts, or material-handling systems": "onet-15866-develop-specifications-equipment-tools-facility",
  "Review contractual commitments, customer specifications": "onet-15867-review-contractual-commitments-customer-specifica",
  "Prepare or validate documentation": "onet-15868-prepare-validate-documentation-automated-logistic",
  "Analyze or interpret logistics data involving customer service, forecasting, procurement, manufacturing": "onet-15876-analyze-interpret-logistics-data-involving",
  "Identify opportunities for inventory reductions": "onet-15881-identify-opportunities-inventory-reductions",
  "Enter logistics-related data into databases": "onet-15883-enter-logistics-data-databases",
  "Develop or maintain payment systems to ensure accuracy of vendor payments": "onet-15884-develop-maintain-payment-accuracy-vendor"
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
