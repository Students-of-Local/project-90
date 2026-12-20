#!/usr/bin/env python3
"""Deterministic renderer for mfg-lcl-wm-revenue-ton-audit."""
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

    def fn_render_lcl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kg = u.int_in(d["wt_kg"], 1, 50000)
        vm = u.int_in(d["vol_m3_x100"], 1, 10000)
        rt = u.int_in(d["rate_cents"], 100, 1000000)
        bl = u.int_in(d["billed_cents"], 0, 10**9)
        if None in (kg, vm, rt, bl):
            return u.inv(tid, "bad_input")
        wt_rt_x100 = u.div_he(kg * 100, 1000)
        wm_x100 = max(wt_rt_x100, vm)
        exp = u.div_he(wm_x100 * rt, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "wm_x100": wm_x100,
            "exp_cents": exp,
            "overbilled": bl > exp,
        }

    def fn_render_ltlf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pl = u.int_in(d["pallets"], 1, 60)
        ln = u.int_in(d["len_in"], 24, 96)
        mf = u.int_in(d["max_ft"], 4, 53)
        st = d["stackable"]
        if None in (pl, ln, mf) or type(st) is not bool:
            return u.inv(tid, "bad_input")
        spots = (pl + 1) // 2 if st else pl
        rows = (spots + 1) // 2
        lin_ft = (rows * ln + 11) // 12
        return {
            "task_id": tid,
            "status": "valid",
            "floor_spots": spots,
            "lin_ft": lin_ft,
            "lfr_triggered": lin_ft > mf,
        }

    def fn_render_nmfc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wt = u.int_in(d["wt_lb"], 1, 45000)
        cf = u.int_in(d["cu_ft_x10"], 1, 50000)
        bc = u.int_in(d["billed_class"], 50, 500)
        if None in (wt, cf, bc):
            return u.inv(tid, "bad_input")
        pcf_x10 = u.div_he(wt * 100, cf)
        if pcf_x10 >= 300:
            cls = 60
        elif pcf_x10 >= 150:
            cls = 70
        elif pcf_x10 >= 100:
            cls = 92
        elif pcf_x10 >= 60:
            cls = 150
        else:
            cls = 250
        return {
            "task_id": tid,
            "status": "valid",
            "pcf_x10": pcf_x10,
            "calc_class": cls,
            "reclass_dispute": bc > cls,
        }

    def fn_render_mkb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tl = u.int_in(d["tool_cents"], 100, 10**10)
        vr = u.int_in(d["var_cents"], 1, 10**7)
        by = u.int_in(d["buy_cents"], 1, 10**7)
        dm = u.int_in(d["demand"], 1, 10**7)
        if None in (tl, vr, by, dm) or by <= vr:
            return u.inv(tid, "bad_input")
        be_qty = (tl + (by - vr) - 1) // (by - vr)
        return {
            "task_id": tid,
            "status": "valid",
            "breakeven_qty": be_qty,
            "make_cents": tl + vr * dm,
            "buy_cents": by * dm,
            "choose": "make" if dm >= be_qty else "buy",
        }

    def fn_render_mbl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mp = u.int_in(d["mbl_pcs"], 1, 100000)
        hp = u.int_in(d["hbl_pcs"], 1, 100000)
        mk = u.int_in(d["mbl_kg"], 1, 500000)
        hk = u.int_in(d["hbl_kg"], 1, 500000)
        if None in (mp, hp, mk, hk):
            return u.inv(tid, "bad_input")
        pd = mp - hp
        kd = mk - hk
        return {
            "task_id": tid,
            "status": "valid",
            "pcs_diff": pd,
            "kg_diff": kd,
            "manifest_tied": pd == 0 and kd == 0,
        }

    RENDER_FNS = {
        "mfg-lcl-wm-revenue-ton-audit": fn_render_lcl,
        "mfg-ltl-linear-foot-rule-check": fn_render_ltlf,
        "mfg-ltl-nmfc-pcf-density-audit": fn_render_nmfc,
        "mfg-make-vs-buy-crossover-calc": fn_render_mkb,
        "mfg-mbl-hbl-consolidation-tie": fn_render_mbl,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_milk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["ltl_total"], 100, 10**9)
        tc = u.int_in(d["truck_cost"], 100, 10**9)
        st = u.int_in(d["stops"], 1, 30)
        sc = u.int_in(d["stop_cost"], 0, 1000000)
        if None in (lt, tc, st, sc):
            return u.inv(tid, "bad_input")
        milk = tc + st * sc
        sav = lt - milk
        return {
            "task_id": tid,
            "status": "valid",
            "milk_cost": milk,
            "savings": sav,
            "use_milkrun": sav > 0,
        }

    def fn_render_dem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dh = u.int_in(d["days_held"], 0, 120)
        fd = u.int_in(d["free_days"], 0, 30)
        t1 = u.int_in(d["tier1_days"], 1, 30)
        r1 = u.int_in(d["r1_cents"], 100, 1000000)
        r2 = u.int_in(d["r2_cents"], 100, 1000000)
        if None in (dh, fd, t1, r1, r2):
            return u.inv(tid, "bad_input")
        bill = max(0, dh - fd)
        d1 = min(bill, t1)
        d2 = max(0, bill - t1)
        return {
            "task_id": tid,
            "status": "valid",
            "bill_days": bill,
            "fee_cents": d1 * r1 + d2 * r2,
        }

    def fn_render_allg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ag = u.int_in(d["aisle_gap"], 0, 50)
        mg = u.int_in(d["min_gap"], 1, 20)
        sn = d["sanit_ok"]
        oa = d["organic_above"]
        if None in (ag, mg) or type(sn) is not bool or type(oa) is not bool:
            return u.inv(tid, "bad_input")
        gap_ok = ag >= mg
        return {
            "task_id": tid,
            "status": "valid",
            "gap_ok": gap_ok,
            "seg_pass": gap_ok and sn and oa,
        }

    def fn_render_co2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kg = u.int_in(d["kg"], 1, 1000000)
        km = u.int_in(d["km"], 1, 30000)
        ef = u.int_in(d["ef_g_tkm"], 1, 3000)
        if None in (kg, km, ef):
            return u.inv(tid, "bad_input")
        tkm = u.div_he(kg * km, 1000)
        co2_kg = u.div_he(kg * km * ef, 1000000)
        return {
            "task_id": tid,
            "status": "valid",
            "tkm": tkm,
            "co2e_kg": co2_kg,
        }

    def fn_render_sds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["sec_cnt"], 0, 16)
        gh = d["has_ghs"]
        un = d["has_un14"]
        if sc is None or type(gh) is not bool or type(un) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "missing_secs": 16 - sc,
            "sds_compliant": (sc == 16) and gh and un,
        }

    RENDER_FNS = {
        "mfg-milkrun-inbound-route-plan": fn_render_milk,
        "mfg-ocean-demurrage-detention": fn_render_dem,
        "mfg-organic-allergen-aisle-qa": fn_render_allg,
        "mfg-scope3-cat4-freight-co2e": fn_render_co2,
        "mfg-sds-16section-ghs-audit": fn_render_sds,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_swb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = d["doc_type"]
        lc = d["lc_req"]
        tx = d["telex_ok"]
        if not isinstance(dt, str) or dt not in ("waybill", "orig_bol") or type(lc) is not bool or type(tx) is not bool:
            return u.inv(tid, "bad_input")
        neg = dt == "orig_bol"
        lc_ok = (not lc) or neg
        release = "direct_id" if dt == "waybill" else ("telex_release" if tx else "surrender_orig")
        return {
            "task_id": tid,
            "status": "valid",
            "negotiable": neg,
            "lc_compliant": lc_ok,
            "release_mode": release,
        }

    def fn_render_s301(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vc = u.int_in(d["val_cents"], 100, 10**10)
        b0 = u.int_in(d["base_bps"], 0, 5000)
        b1 = u.int_in(d["s301_bps"], 0, 5000)
        b2 = u.int_in(d["s232_bps"], 0, 5000)
        if None in (vc, b0, b1, b2):
            return u.inv(tid, "bad_input")
        stack_bps = b0 + b1 + b2
        duty = u.div_he(vc * stack_bps, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "stack_bps": stack_bps,
            "duty_cents": duty,
        }

    def fn_render_porec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["ordered"], 1, 100000)
        rc = u.int_in(d["received"], 0, 100000)
        dm = u.int_in(d["damaged"], 0, 100000)
        if None in (od, rc, dm) or dm > rc:
            return u.inv(tid, "bad_input")
        good = rc - dm
        short = max(0, od - good)
        return {
            "task_id": tid,
            "status": "valid",
            "good_qty": good,
            "short_qty": short,
            "complete": short == 0,
        }

    def fn_render_reqpo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qy = u.int_in(d["qty"], 1, 100000)
        uc = u.int_in(d["unit_cents"], 1, 10**8)
        ac = u.int_in(d["auth_cap"], 1, 10**9)
        if None in (qy, uc, ac):
            return u.inv(tid, "bad_input")
        tot = qy * uc
        return {
            "task_id": tid,
            "status": "valid",
            "po_cents": tot,
            "auto_approve": tot <= ac,
        }

    def fn_render_poclm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["claim_cents"], 1, 10**9)
        po = u.int_in(d["po_cents"], 1, 10**9)
        dl = u.int_in(d["days_late"], 0, 365)
        ld = u.int_in(d["limit_days"], 1, 365)
        if None in (cl, po, dl, ld):
            return u.inv(tid, "bad_input")
        timely = dl <= ld
        cap_ok = cl <= po
        return {
            "task_id": tid,
            "status": "valid",
            "timely": timely,
            "cap_ok": cap_ok,
            "conforms": timely and cap_ok,
        }

    RENDER_FNS = {
        "mfg-sea-waybill-negotiability-qa": fn_render_swb,
        "mfg-sec301-232-duty-stack": fn_render_s301,
        "onet-1020-maintain-records-goods-ordered-received": fn_render_porec,
        "onet-1022-prepare-process-requisitions-purchase-orders": fn_render_reqpo,
        "onet-1025-review-purchase-order-claims-contracts": fn_render_poclm,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_pol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["spend_cents"], 1, 10**10)
        qg = u.int_in(d["quotes_got"], 1, 20)
        ss = d["sole_source"]
        if None in (sp, qg) or type(ss) is not bool:
            return u.inv(tid, "bad_input")
        req_q = 1 if ss else (3 if sp >= 5000000 else (2 if sp >= 1000000 else 1))
        return {
            "task_id": tid,
            "status": "valid",
            "req_quotes": req_q,
            "policy_ok": qg >= req_q,
        }

    def fn_render_bidsp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["tech_score"], 0, 100)
        mt = u.int_in(d["min_tech"], 1, 100)
        bc = u.int_in(d["bid_cents"], 1, 10**10)
        ec = u.int_in(d["est_cents"], 1, 10**10)
        if None in (ts, mt, bc, ec):
            return u.inv(tid, "bad_input")
        var_bps = u.div_he((bc - ec) * 10000, ec)
        return {
            "task_id": tid,
            "status": "valid",
            "var_bps": var_bps,
            "tech_ok": ts >= mt,
            "award_ok": (ts >= mt) and (var_bps <= 1000),
        }

    def fn_render_brdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        aw = u.int_in(d["award_cents"], 1, 10**11)
        bc = u.int_in(d["board_cap"], 1, 10**11)
        bd = u.int_in(d["bidders"], 1, 50)
        qr = d["quorum_ok"]
        if None in (aw, bc, bd) or type(qr) is not bool:
            return u.inv(tid, "bad_input")
        need_brd = aw >= bc
        return {
            "task_id": tid,
            "status": "valid",
            "board_req": need_brd,
            "competitive": bd >= 3,
            "ready_vote": (not need_brd) or qr,
        }

    def fn_render_wbf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        em = u.int_in(d["empty_lb"], 500, 500000)
        px = u.int_in(d["pax_lb"], 0, 200000)
        cg = u.int_in(d["cargo_lb"], 0, 300000)
        fl = u.int_in(d["fuel_lb"], 100, 400000)
        mt = u.int_in(d["mtow_lb"], 1000, 1000000)
        if None in (em, px, cg, fl, mt):
            return u.inv(tid, "bad_input")
        gross = em + px + cg + fl
        return {
            "task_id": tid,
            "status": "valid",
            "gross_lb": gross,
            "margin_lb": mt - gross,
            "within_mtow": gross <= mt,
        }

    def fn_render_fltl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nm = u.int_in(d["dist_nm"], 1, 12000)
        tm = u.int_in(d["time_min"], 1, 1440)
        fg = u.int_in(d["fuel_gal"], 1, 100000)
        if None in (nm, tm, fg):
            return u.inv(tid, "bad_input")
        gs_kt = u.div_he(nm * 60, tm)
        gph_x10 = u.div_he(fg * 600, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "gs_kt": gs_kt,
            "gph_x10": gph_x10,
        }

    RENDER_FNS = {
        "onet-1027-develop-implement-purchasing-contract-management": fn_render_pol,
        "onet-1031-review-evaluate-approve-specifications-issuing": fn_render_bidsp,
        "onet-1033-prepare-bid-awards-requiring-board": fn_render_brdb,
        "onet-10570-check-passenger-cargo-distributions-fuel": fn_render_wbf,
        "onet-10578-record-log-books-flight-times": fn_render_fltl,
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
