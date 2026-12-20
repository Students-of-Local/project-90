#!/usr/bin/env python3
"""Deterministic renderer for onet-12882-review-orders-product-types-quantities."""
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

    def fn_render_orv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders"], 1, 50000)
        rq = u.int_in(d["req_qty"], 1, 10**7)
        av = u.int_in(d["avail_q"], 0, 10**7)
        sk = u.int_in(d["skus_n"], 1, 50000)
        if None in (od, rq, av, sk):
            return u.inv(tid, "bad_input")
        short = max(0, rq - av)
        cov = u.div_he(min(av, rq) * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "short_qty": short,
            "fill_bps": cov,
            "demand_met": short == 0,
        }

    def fn_render_txi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tx = u.int_in(d["txns"], 1, 100000)
        mt = u.int_in(d["matched_t"], 0, 100000)
        sq = u.int_in(d["sys_qty"], 0, 10**7)
        pq = u.int_in(d["phy_qty"], 0, 10**7)
        if None in (tx, mt, sq, pq) or mt > tx:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mt * 10000, tx)
        var = pq - sq
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "qty_delta": var,
            "books_tied": mt == tx and var == 0,
        }

    def fn_render_crp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["lots"], 1, 50000)
        ga = u.int_in(d["grade_a"], 0, 50000)
        mb = u.int_in(d["moist_bps"], 0, 10000)
        mx = u.int_in(d["max_bps"], 1, 10000)
        if None in (lt, ga, mb, mx) or ga > lt:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ga * 10000, lt)
        ov = max(0, mb - mx)
        return {
            "task_id": tid,
            "status": "valid",
            "grade_a_bps": abps,
            "moist_over": ov,
            "lot_pass": ov == 0 and abps >= 8000,
        }

    def fn_render_lnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["acres"], 1, 500000)
        yb = u.int_in(d["yld_bu"], 1, 1000)
        px = u.int_in(d["px_cts"], 1, 100000)
        ct = u.int_in(d["cost_cts"], 1, 10**7)
        if None in (ac, yb, px, ct):
            return u.inv(tid, "bad_input")
        tot_bu = ac * yb
        rev = tot_bu * px
        net = rev - ac * ct
        return {
            "task_id": tid,
            "status": "valid",
            "total_bu": tot_bu,
            "net_cts": net,
            "profitable": net > 0,
        }

    def fn_render_wwp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs"], 1, 5000)
        ro = u.int_in(d["rev_ok"], 0, 5000)
        to = u.int_in(d["tech_ok"], 0, 5000)
        so = u.int_in(d["sub_ok"], 0, 5000)
        if None in (dc, ro, to, so) or ro > dc or to > dc or so > dc:
            return u.inv(tid, "bad_input")
        score = u.div_he((ro + to + so) * 10000, 3 * dc)
        gaps = 3 * dc - ro - to - so
        return {
            "task_id": tid,
            "status": "valid",
            "ready_bps": score,
            "doc_gaps": gaps,
            "pub_ok": gaps == 0,
        }

    RENDER_FNS = {
        "onet-12882-review-orders-product-types-quantities": fn_render_orv,
        "onet-12883-maintain-records-business-transactions-product": fn_render_txi,
        "onet-12884-examine-test-crops-products-estimate": fn_render_crp,
        "onet-12888-estimate-land-production-possibilities-surveying": fn_render_lnd,
        "onet-15621-write-proposals-project-reports-informational": fn_render_wwp,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_wfl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps"], 1, 5000)
        ds = u.int_in(d["doc_st"], 0, 5000)
        ms = u.int_in(d["mapped_s"], 0, 5000)
        gp = u.int_in(d["gap_cnt"], 0, 5000)
        if None in (st, ds, ms, gp) or ds > st or ms > st:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(ds * 10000, st)
        mbps = u.div_he(ms * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_bps": dbps,
            "map_bps": mbps,
            "wf_clean": ds == st and ms == st and gp == 0,
        }

    def fn_render_itr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cg = u.int_in(d["cogs_k"], 1, 10**8)
        ai = u.int_in(d["avg_inv_k"], 1, 10**8)
        wk = u.int_in(d["waste_k"], 0, 10**7)
        mt = u.int_in(d["min_trn"], 1, 1000)
        if None in (cg, ai, wk, mt):
            return u.inv(tid, "bad_input")
        turns_x10 = u.div_he(cg * 10, ai)
        wbps = u.div_he(wk * 10000, cg)
        return {
            "task_id": tid,
            "status": "valid",
            "turns_x10": turns_x10,
            "waste_bps": wbps,
            "inv_healthy": turns_x10 >= mt * 10 and wbps <= 200,
        }

    def fn_render_spf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pos_tot"], 1, 100000)
        op = u.int_in(d["otd_pos"], 0, 100000)
        dp = u.int_in(d["def_ppm"], 0, 1000000)
        mp = u.int_in(d["max_ppm"], 1, 1000000)
        if None in (pt, op, dp, mp) or op > pt:
            return u.inv(tid, "bad_input")
        obps = u.div_he(op * 10000, pt)
        ov = max(0, dp - mp)
        return {
            "task_id": tid,
            "status": "valid",
            "otd_bps": obps,
            "ppm_excess": ov,
            "tier1_sup": obps >= 9500 and ov == 0,
        }

    def fn_render_scc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tm = u.int_in(d["teams"], 1, 500)
        al = u.int_in(d["aligned_t"], 0, 500)
        ho = u.int_in(d["handoffs"], 1, 50000)
        fh = u.int_in(d["fail_ho"], 0, 50000)
        if None in (tm, al, ho, fh) or al > tm or fh > ho:
            return u.inv(tid, "bad_input")
        abps = u.div_he(al * 10000, tm)
        hbps = u.div_he((ho - fh) * 10000, ho)
        return {
            "task_id": tid,
            "status": "valid",
            "align_bps": abps,
            "handoff_bps": hbps,
            "coord_ok": al == tm and fh == 0,
        }

    def fn_render_box(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bx = u.int_in(d["boxes_u"], 0, 10**7)
        db = u.int_in(d["daily_b"], 1, 10**6)
        mb = u.int_in(d["min_box"], 0, 10**7)
        ob = u.int_in(d["order_b"], 0, 10**7)
        if None in (bx, db, mb, ob):
            return u.inv(tid, "bad_input")
        tot = bx + ob
        dos = u.div_he(tot * 10, db)
        short = max(0, mb - tot)
        return {
            "task_id": tid,
            "status": "valid",
            "dos_x10": dos,
            "short_boxes": short,
            "need_restock": bx < mb,
        }

    RENDER_FNS = {
        "onet-15691-document-physical-supply-chain-workflows": fn_render_wfl,
        "onet-15696-analyze-inventories-how-increase-inventory": fn_render_itr,
        "onet-15697-analyze-about-supplier-performance-procurement": fn_render_spf,
        "onet-15700-develop-coordination-supply-chain-management": fn_render_scc,
        "onet-15705-maintain-inventory-shipping-supplies-boxes": fn_render_box,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_onl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sk = u.int_in(d["skus"], 1, 100000)
        rk = u.int_in(d["rev_k"], 1, 10**8)
        ck = u.int_in(d["cost_k"], 0, 10**8)
        mg = u.int_in(d["min_gm"], 0, 10000)
        if None in (sk, rk, ck, mg):
            return u.inv(tid, "bad_input")
        gp = rk - ck
        gbps = u.div_he(gp * 10000, rk)
        return {
            "task_id": tid,
            "status": "valid",
            "gross_k": gp,
            "gm_bps": gbps,
            "plan_viable": gbps >= mg and gp > 0,
        }

    def fn_render_shr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["book_u"], 1, 10**7)
        ct = u.int_in(d["count_u"], 0, 10**7)
        tb = u.int_in(d["tol_bps"], 0, 10000)
        oi = u.int_in(d["open_inv"], 0, 5000)
        if None in (bk, ct, tb, oi):
            return u.inv(tid, "bad_input")
        shrink = max(0, bk - ct)
        sbps = u.div_he(shrink * 10000, bk)
        return {
            "task_id": tid,
            "status": "valid",
            "shrink_u": shrink,
            "shrink_bps": sbps,
            "investigate": sbps > tb or oi > 0,
        }

    def fn_render_siv2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        au = u.int_in(d["audits"], 1, 5000)
        pa = u.int_in(d["pass_a"], 0, 5000)
        so = u.int_in(d["sec_ok"], 0, 5000)
        oc = u.int_in(d["open_cap"], 0, 5000)
        if None in (au, pa, so, oc) or pa > au or so > au:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pa * 10000, au)
        sbps = u.div_he(so * 10000, au)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "sec_bps": sbps,
            "site_ok": pa == au and so == au and oc == 0,
        }

    def fn_render_fac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        as_c = u.int_in(d["assets"], 1, 50000)
        so = u.int_in(d["spec_ok"], 0, 50000)
        cu = u.int_in(d["cap_u"], 1, 10**7)
        lu = u.int_in(d["load_u"], 0, 10**7)
        if None in (as_c, so, cu, lu) or so > as_c:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, as_c)
        util = u.div_he(lu * 10000, cu)
        return {
            "task_id": tid,
            "status": "valid",
            "spec_bps": sbps,
            "util_bps": util,
            "fac_ready": so == as_c and lu <= cu,
        }

    def fn_render_cmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clauses"], 1, 5000)
        mc = u.int_in(d["met_cl"], 0, 5000)
        co = u.int_in(d["cust_ok"], 0, 5000)
        pk = u.int_in(d["pen_k"], 0, 10**7)
        if None in (cl, mc, co, pk) or mc > cl or co > cl:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mc * 10000, cl)
        cbps = u.div_he(co * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "met_bps": mbps,
            "cust_bps": cbps,
            "cmt_clear": mc == cl and co == cl and pk == 0,
        }

    RENDER_FNS = {
        "onet-15725-develop-revise-business-plans-online": fn_render_onl,
        "onet-15794-perform-direct-inventory-investigations-response": fn_render_shr,
        "onet-15805-monitor-compliance-operational-safety-inventory": fn_render_siv2,
        "onet-15866-develop-specifications-equipment-tools-facility": fn_render_fac,
        "onet-15867-review-contractual-commitments-customer-specifica": fn_render_cmt,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_aut(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        em = u.int_in(d["edi_msgs"], 1, 500000)
        vm = u.int_in(d["valid_m"], 0, 500000)
        er = u.int_in(d["err_m"], 0, 500000)
        am = u.int_in(d["ack_m"], 0, 500000)
        if None in (em, vm, er, am) or vm + er != em or am > vm:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vm * 10000, em)
        abps = u.div_he(am * 10000, em)
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bps": vbps,
            "ack_bps": abps,
            "edi_clean": er == 0 and am == em,
        }

    def fn_render_ldt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["fcst_u"], 1, 10**7)
        ac = u.int_in(d["act_u"], 1, 10**7)
        fb = u.int_in(d["fill_bps"], 0, 10000)
        mf = u.int_in(d["min_fill"], 1, 10000)
        if None in (fc, ac, fb, mf):
            return u.inv(tid, "bad_input")
        mape = u.div_he(abs(ac - fc) * 10000, ac)
        gap = max(0, mf - fb)
        return {
            "task_id": tid,
            "status": "valid",
            "err_bps": mape,
            "fill_gap": gap,
            "plan_accurate": mape <= 1000 and gap == 0,
        }

    def fn_render_ird(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ck = u.int_in(d["cur_k"], 1, 10**8)
        tk = u.int_in(d["tgt_k"], 1, 10**8)
        hb = u.int_in(d["hold_bps"], 0, 5000)
        sk = u.int_in(d["slow_k"], 0, 10**8)
        if None in (ck, tk, hb, sk) or sk > ck:
            return u.inv(tid, "bad_input")
        excess = max(0, ck - tk)
        save_k = u.div_he(excess * hb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "excess_k": excess,
            "save_yr_k": save_k,
            "can_reduce": excess > 0 or sk > 0,
        }

    def fn_render_ldb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ri = u.int_in(d["rows_in"], 1, 10**7)
        vr = u.int_in(d["valid_r"], 0, 10**7)
        dr = u.int_in(d["dup_r"], 0, 10**7)
        er = u.int_in(d["err_r"], 0, 10**7)
        if None in (ri, vr, dr, er) or vr + dr + er != ri:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, ri)
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bps": vbps,
            "rejected_r": dr + er,
            "load_clean": dr == 0 and er == 0,
        }

    def fn_render_vpy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        iv = u.int_in(d["invs"], 1, 100000)
        ep = u.int_in(d["exact_p"], 0, 100000)
        oc = u.int_in(d["over_cts"], 0, 10**10)
        dc = u.int_in(d["disp_cnt"], 0, 100000)
        if None in (iv, ep, oc, dc) or ep > iv or dc > iv:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(ep * 10000, iv)
        return {
            "task_id": tid,
            "status": "valid",
            "exact_bps": ebps,
            "err_invs": iv - ep,
            "ap_clean": ep == iv and oc == 0 and dc == 0,
        }

    RENDER_FNS = {
        "onet-15868-prepare-validate-documentation-automated-logistic": fn_render_aut,
        "onet-15876-analyze-interpret-logistics-data-involving": fn_render_ldt,
        "onet-15881-identify-opportunities-inventory-reductions": fn_render_ird,
        "onet-15883-enter-logistics-data-databases": fn_render_ldb,
        "onet-15884-develop-maintain-payment-accuracy-vendor": fn_render_vpy,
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
