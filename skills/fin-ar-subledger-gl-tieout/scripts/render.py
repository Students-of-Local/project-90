#!/usr/bin/env python3
"""Deterministic renderer for fin-ar-subledger-gl-tieout."""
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
  "fin-ar-subledger-gl-tieout": "fin-ar-subledger-gl-tieout",
  "fin-ar-submeter-utility-rebill": "fin-ar-submeter-utility-rebill",
  "fin-ar-subrogation-recovery-tie": "fin-ar-subrogation-recovery-tie",
  "fin-ar-trade-promo-gross-to-net": "fin-ar-trade-promo-gross-to-net",
  "fin-ar-ubl-peppol-bis3-audit": "fin-ar-ubl-peppol-bis3-audit",
  "fin-fa-1031-like-kind-boot": "fin-fa-1031-like-kind-boot",
  "fin-fa-asc360-impairment-test": "fin-fa-asc360-impairment-test",
  "fin-fa-asc985-20-sw-royalty-cap": "fin-fa-asc985-20-sw-royalty-cap",
  "fin-fa-barcode-physical-recon": "fin-fa-barcode-physical-recon",
  "fin-fa-book-tax-dep-m1-sched": "fin-fa-book-tax-dep-m1-sched",
  "fin-fa-cip-cap-interest-835": "fin-fa-cip-cap-interest-835",
  "fin-fa-disposal-gain-loss-je": "fin-fa-disposal-gain-loss-je",
  "fin-fa-group-composite-dep": "fin-fa-group-composite-dep",
  "fin-fa-ias16-component-dep": "fin-fa-ias16-component-dep",
  "fin-fa-ias16-reval-surplus-oci": "fin-fa-ias16-reval-surplus-oci",
  "fin-fa-ias38-rd-dev-cap-6crit": "fin-fa-ias38-rd-dev-cap-6crit",
  "fin-fa-idle-vs-held-for-sale": "fin-fa-idle-vs-held-for-sale",
  "fin-fa-intangible-asc350-amort": "fin-fa-intangible-asc350-amort",
  "fin-fa-leasehold-imp-life-cap": "fin-fa-leasehold-imp-life-cap",
  "fin-fa-macrs-gds-ads-schedule": "fin-fa-macrs-gds-ads-schedule"
}
REQ_FIELDS = {
  "fin-ar-subledger-gl-tieout": [
    "open_ar_cents",
    "unapplied_cash_cents",
    "unbilled_cents",
    "gl_1200_cents"
  ],
  "fin-ar-submeter-utility-rebill": [
    "master_bill_cents",
    "admin_fee_bps",
    "meters"
  ],
  "fin-ar-subrogation-recovery-tie": [
    "insurer_paid_cents",
    "deductible_cents",
    "recovery_cents",
    "recovery_ledger_cents"
  ],
  "fin-ar-trade-promo-gross-to-net": [
    "gross_shipments_cents",
    "off_invoice_bps",
    "scan_back_bps",
    "slotting_cents",
    "billback_cents"
  ],
  "fin-ar-ubl-peppol-bis3-audit": [
    "lines",
    "allowances_cents",
    "charges_cents",
    "payable_cents"
  ],
  "fin-fa-1031-like-kind-boot": [
    "relinquished_basis",
    "mortgage_relieved",
    "cash_received",
    "replacement_fmv"
  ],
  "fin-fa-asc360-impairment-test": [
    "carrying_nbv",
    "undiscounted_cf",
    "fair_value",
    "asset_nbvs"
  ],
  "fin-fa-asc985-20-sw-royalty-cap": [
    "pre_hours",
    "post_hours",
    "rate_cents",
    "current_revenue",
    "total_revenue",
    "useful_life_years",
    "nrv"
  ],
  "fin-fa-barcode-physical-recon": [
    "scanned_tags",
    "assets"
  ],
  "fin-fa-book-tax-dep-m1-sched": [
    "tax_rate_pct",
    "assets"
  ],
  "fin-fa-cip-cap-interest-835": [
    "open",
    "spend",
    "mon",
    "period",
    "loan",
    "rate",
    "pool",
    "grate",
    "actual"
  ],
  "fin-fa-disposal-gain-loss-je": [
    "cost",
    "salv",
    "life",
    "buy",
    "sell",
    "proc"
  ],
  "fin-fa-group-composite-dep": [
    "pcost",
    "psalv",
    "adep",
    "acc",
    "rcost",
    "rsalv",
    "proc"
  ],
  "fin-fa-ias16-component-dep": [
    "total",
    "struct",
    "roof",
    "hvac",
    "s_life",
    "r_life",
    "h_life",
    "months",
    "repl",
    "new_life"
  ],
  "fin-fa-ias16-reval-surplus-oci": [
    "ca",
    "fv",
    "prior"
  ],
  "fin-fa-ias38-rd-dev-cap-6crit": [
    "research_cents",
    "dev_cents",
    "g_tech",
    "g_intent",
    "g_use_sell",
    "g_probable",
    "g_resources",
    "g_measure"
  ],
  "fin-fa-idle-vs-held-for-sale": [
    "status",
    "cost_cents",
    "accum_dep_cents",
    "period_dep_cents",
    "fvlcts_cents"
  ],
  "fin-fa-intangible-asc350-amort": [
    "kind",
    "method",
    "cost_cents",
    "life_years",
    "year"
  ],
  "fin-fa-leasehold-imp-life-cap": [
    "cost_cents",
    "useful_life_months",
    "base_lease_months",
    "renewal_months",
    "renewal_certain",
    "months_elapsed"
  ],
  "fin-fa-macrs-gds-ads-schedule": [
    "asset_class",
    "system",
    "cost_cents",
    "placed_date",
    "q4_additions_cents",
    "total_additions_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-ar-subledger-gl-tieout": [
    "fx_reval_cents",
    "gl_1200_cents",
    "manual_jes_cents",
    "open_ar_cents",
    "unapplied_cash_cents",
    "unbilled_cents"
  ],
  "fin-ar-submeter-utility-rebill": [
    "admin_fee_bps",
    "master_bill_cents",
    "meters",
    "meters_csv"
  ],
  "fin-ar-subrogation-recovery-tie": [
    "deductible_cents",
    "insurer_paid_cents",
    "recovery_cents",
    "recovery_ledger_cents"
  ],
  "fin-ar-trade-promo-gross-to-net": [
    "billback_cents",
    "gross_shipments_cents",
    "off_invoice_bps",
    "scan_back_bps",
    "slotting_cents"
  ],
  "fin-ar-ubl-peppol-bis3-audit": [
    "allowance_vat_bps",
    "allowances_cents",
    "charge_vat_bps",
    "charges_cents",
    "lines",
    "payable_cents"
  ],
  "fin-fa-1031-like-kind-boot": [
    "cash_received",
    "mortgage_assumed",
    "mortgage_relieved",
    "relinquished_basis",
    "replacement_fmv",
    "selling_costs"
  ],
  "fin-fa-asc360-impairment-test": [
    "asset_nbvs",
    "carrying_nbv",
    "fair_value",
    "undiscounted_cf"
  ],
  "fin-fa-asc985-20-sw-royalty-cap": [
    "current_revenue",
    "nrv",
    "post_hours",
    "pre_hours",
    "rate_cents",
    "total_revenue",
    "useful_life_years"
  ],
  "fin-fa-barcode-physical-recon": [
    "assets",
    "assets_csv",
    "scanned_tags"
  ],
  "fin-fa-book-tax-dep-m1-sched": [
    "assets",
    "tax_rate_pct"
  ],
  "fin-fa-cip-cap-interest-835": [
    "actual",
    "grate",
    "loan",
    "mon",
    "open",
    "period",
    "pool",
    "rate",
    "spend"
  ],
  "fin-fa-disposal-gain-loss-je": [
    "buy",
    "cost",
    "life",
    "proc",
    "salv",
    "sell"
  ],
  "fin-fa-group-composite-dep": [
    "acc",
    "adep",
    "pcost",
    "proc",
    "psalv",
    "rcost",
    "rsalv"
  ],
  "fin-fa-ias16-component-dep": [
    "h_life",
    "hvac",
    "months",
    "new_life",
    "r_life",
    "repl",
    "roof",
    "s_life",
    "struct",
    "total"
  ],
  "fin-fa-ias16-reval-surplus-oci": [
    "ca",
    "fv",
    "prior",
    "xdep"
  ],
  "fin-fa-ias38-rd-dev-cap-6crit": [
    "dev_cents",
    "g_intent",
    "g_measure",
    "g_probable",
    "g_resources",
    "g_tech",
    "g_use_sell",
    "research_cents"
  ],
  "fin-fa-idle-vs-held-for-sale": [
    "accum_dep_cents",
    "cost_cents",
    "fvlcts_cents",
    "period_dep_cents",
    "status"
  ],
  "fin-fa-intangible-asc350-amort": [
    "cost_cents",
    "kind",
    "life_years",
    "method",
    "year"
  ],
  "fin-fa-leasehold-imp-life-cap": [
    "base_lease_months",
    "cost_cents",
    "months_elapsed",
    "renewal_certain",
    "renewal_months",
    "useful_life_months"
  ],
  "fin-fa-macrs-gds-ads-schedule": [
    "asset_class",
    "cost_cents",
    "placed_date",
    "q4_additions_cents",
    "system",
    "total_additions_cents"
  ]
}.items()}
CSV_MODES = {
  "fin-ar-submeter-utility-rebill": [
    "meters",
    "meters_csv"
  ],
  "fin-fa-barcode-physical-recon": [
    "assets",
    "assets_csv"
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
        miss = [k for k in req if k != jf and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _r_fin_ar_subledger_gl_tieout(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("open_ar_cents", "unapplied_cash_cents", "unbilled_cents", "gl_1200_cents")
    miss = [k for k in req if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    oa = u.int_in(d.get("open_ar_cents"), 0, 10**14)
    uc = u.int_in(d.get("unapplied_cash_cents"), 0, 10**14)
    ub = u.int_in(d.get("unbilled_cents"), 0, 10**14)
    gl = u.int_in(d.get("gl_1200_cents"), -10**14, 10**14)
    if oa is None or uc is None or ub is None or gl is None:
        return u.inv(tid, "bad_value")
    mj = 0
    fx = 0
    if d.get("manual_jes_cents") is not None:
        mj = u.int_in(d.get("manual_jes_cents"), -10**14, 10**14)
        if mj is None:
            return u.inv(tid, "bad_value")
    if d.get("fx_reval_cents") is not None:
        fx = u.int_in(d.get("fx_reval_cents"), -10**14, 10**14)
        if fx is None:
            return u.inv(tid, "bad_value")
    bridge = oa - uc + ub
    exp = bridge + mj + fx
    var = gl - exp
    return {"task_id": tid, "status": "valid", "open_ar_cents": oa, "unapplied_cash_cents": uc,
            "unbilled_cents": ub, "subledger_bridge_cents": bridge, "manual_jes_cents": mj,
            "fx_reval_cents": fx, "expected_gl_cents": exp, "gl_1200_cents": gl,
            "variance_cents": var, "tied": var == 0}

def _r_fin_ar_submeter_utility_rebill(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    miss = [k for k in ("master_bill_cents", "admin_fee_bps") if k not in d or d.get(k) is None]
    if d.get("meters") is None and d.get("meters_csv") is None:
        miss.append("meters")
    if miss:
        return u.need(tid, miss)
    mb = u.int_in(d.get("master_bill_cents"), 0, 10**14)
    ap = u.int_in(d.get("admin_fee_bps"), 0, 10000)
    if mb is None or ap is None:
        return u.inv(tid, "bad_value")
    recs = []
    if d.get("meters") is not None:
        ms = d.get("meters")
        if not isinstance(ms, list) or not ms or len(ms) > 50:
            return u.inv(tid, "bad_usage")
        for m in ms:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_usage")
            mid = u.str_id(m.get("meter_id"))
            pv = u.int_in(m.get("prev"), 0, 10**12)
            cv = u.int_in(m.get("curr"), 0, 10**12)
            if mid is None or pv is None or cv is None or cv < pv:
                return u.inv(tid, "bad_usage")
            recs.append((mid, cv - pv))
    else:
        raw = d.get("meters_csv")
        rows = u.parse_csv(raw, ("meter_id", "prev", "curr"), 50) if isinstance(raw, str) else None
        if rows is None or not rows:
            return u.inv(tid, "bad_usage")
        for r in rows:
            if not isinstance(r, list) or len(r) != 3:
                return u.inv(tid, "bad_usage")
            mid = u.str_id(r[0])
            pv = u.csv_int(r[1], 0, 10**12)
            cv = u.csv_int(r[2], 0, 10**12)
            if mid is None or pv is None or cv is None or cv < pv:
                return u.inv(tid, "bad_usage")
            recs.append((mid, cv - pv))
    total = sum(x[1] for x in recs)
    if total <= 0:
        return u.inv(tid, "bad_usage")
    allocs = []
    sbase = 0
    sfee = 0
    sreb = 0
    for mid, delta in recs:
        base = u.div_he(mb * delta, total)
        fee = u.div_he(base * ap, 10000)
        due = base + fee
        sbase += base
        sfee += fee
        sreb += due
        allocs.append({"meter_id": mid, "delta_usage": delta, "base_cents": base, "admin_fee_cents": fee, "rebill_cents": due})
    common = mb - sbase
    return {"task_id": tid, "status": "valid", "meter_count": len(allocs), "total_usage": total,
            "master_bill_cents": mb, "admin_fee_bps": ap, "allocations": allocs,
            "sum_base_cents": sbase, "admin_fee_total_cents": sfee,
            "sum_tenant_rebills_cents": sreb, "common_area_cents": common,
            "tied": (sbase + common == mb) and (sbase + sfee == sreb)}

def _r_fin_ar_subrogation_recovery_tie(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("insurer_paid_cents", "deductible_cents", "recovery_cents", "recovery_ledger_cents")
    miss = [k for k in req if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    ins = u.int_in(d.get("insurer_paid_cents"), 0, 10**14)
    ded = u.int_in(d.get("deductible_cents"), 0, 10**14)
    rec = u.int_in(d.get("recovery_cents"), 0, 10**14)
    led = u.int_in(d.get("recovery_ledger_cents"), 0, 10**14)
    if ins is None or ded is None or rec is None or led is None:
        return u.inv(tid, "bad_value")
    loss = ins + ded
    if loss <= 0 or rec > loss:
        return u.inv(tid, "bad_value")
    ins_r = u.div_he(rec * ins, loss)
    ded_r = rec - ins_r
    var = led - rec
    return {"task_id": tid, "status": "valid", "insurer_paid_cents": ins, "deductible_cents": ded,
            "total_loss_cents": loss, "recovery_cents": rec, "insurer_recovery_cents": ins_r,
            "insured_recovery_cents": ded_r, "recovery_ledger_cents": led,
            "ledger_variance_cents": var, "tied": var == 0}

def _r_fin_ar_trade_promo_gross_to_net(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("gross_shipments_cents", "off_invoice_bps", "scan_back_bps", "slotting_cents", "billback_cents")
    miss = [k for k in req if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    g = u.int_in(d.get("gross_shipments_cents"), 0, 10**14)
    off_b = u.int_in(d.get("off_invoice_bps"), 0, 10000)
    scan_b = u.int_in(d.get("scan_back_bps"), 0, 10000)
    slot = u.int_in(d.get("slotting_cents"), 0, 10**14)
    bill = u.int_in(d.get("billback_cents"), 0, 10**14)
    if g is None or off_b is None or scan_b is None or slot is None or bill is None:
        return u.inv(tid, "bad_value")
    off = u.div_he(g * off_b, 10000)
    scan = u.div_he(g * scan_b, 10000)
    net = g - off - scan - slot - bill
    if net < 0:
        return u.inv(tid, "bad_value")
    ded = off + scan + slot + bill
    return {"task_id": tid, "status": "valid", "gross_shipments_cents": g,
            "off_invoice_discount_cents": off, "scan_back_cents": scan,
            "slotting_cents": slot, "billback_cents": bill, "total_deductions_cents": ded,
            "net_sales_cents": net, "tied": g - ded == net}

def _r_fin_ar_ubl_peppol_bis3_audit(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("lines", "allowances_cents", "charges_cents", "payable_cents")
    miss = [k for k in req if k not in d or d.get(k) is None]
    if miss:
        return u.need(tid, miss)
    lines = d.get("lines")
    al = u.int_in(d.get("allowances_cents"), 0, 10**14)
    ch = u.int_in(d.get("charges_cents"), 0, 10**14)
    pay = u.int_in(d.get("payable_cents"), 0, 10**14)
    if not isinstance(lines, list) or not lines or len(lines) > 50 or al is None or ch is None or pay is None:
        return u.inv(tid, "bad_line")
    bt106 = 0
    cats = {}
    for ln in lines:
        if not isinstance(ln, dict):
            return u.inv(tid, "bad_line")
        net = u.int_in(ln.get("line_net_cents"), 0, 10**14)
        rate = u.int_in(ln.get("vat_bps"), 0, 10000)
        if net is None or rate is None:
            return u.inv(tid, "bad_line")
        bt106 += net
        cats[rate] = cats.get(rate, 0) + net
    bt109 = bt106 - al + ch
    if bt109 < 0:
        return u.inv(tid, "bad_line")
    if al > 0:
        if "allowance_vat_bps" in d and d["allowance_vat_bps"] is not None:
            al_rate = u.int_in(d["allowance_vat_bps"], 0, 10000)
            if al_rate is None:
                return u.inv(tid, "bad_line")
        elif len(cats) == 1:
            al_rate = next(iter(cats))
        else:
            return u.need(tid, ["allowance_vat_bps"])
        cats[al_rate] = cats.get(al_rate, 0) - al
    if ch > 0:
        if "charge_vat_bps" in d and d["charge_vat_bps"] is not None:
            ch_rate = u.int_in(d["charge_vat_bps"], 0, 10000)
            if ch_rate is None:
                return u.inv(tid, "bad_line")
        elif len(cats) == 1:
            ch_rate = next(iter(cats))
        else:
            return u.need(tid, ["charge_vat_bps"])
        cats[ch_rate] = cats.get(ch_rate, 0) + ch
    if any(v < 0 for v in cats.values()):
        return u.inv(tid, "bad_line")
    bd = []
    bt110 = 0
    for rate in sorted(cats):
        tax = u.div_he(cats[rate] * rate, 10000)
        bt110 += tax
        bd.append({"vat_bps": rate, "taxable_cents": cats[rate], "vat_cents": tax})
    bt112 = bt109 + bt110
    var = pay - bt112
    return {"task_id": tid, "status": "valid", "bt106_cents": bt106, "allowances_cents": al,
            "charges_cents": ch, "bt109_cents": bt109, "vat_breakdown": bd,
            "bt110_cents": bt110, "bt112_cents": bt112, "payable_cents": pay,
            "variance_cents": var, "tied": var == 0}

def _r_fin_fa_1031_like_kind_boot(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    req = ("relinquished_basis", "mortgage_relieved", "cash_received", "replacement_fmv")
    miss = [k for k in req if k not in d]
    if miss:
        return u.need(tid, miss)
    v = {}
    for k in req:
        x = u.int_in(d[k], 0, 10**15)
        if x is None:
            return u.inv(tid, "bad_field")
        v[k] = x
    ma = 0
    sc = 0
    if "mortgage_assumed" in d:
        ma = u.int_in(d["mortgage_assumed"], 0, 10**15)
        if ma is None:
            return u.inv(tid, "bad_field")
    if "selling_costs" in d:
        sc = u.int_in(d["selling_costs"], 0, 10**15)
        if sc is None:
            return u.inv(tid, "bad_field")
    realized = v["replacement_fmv"] + v["cash_received"] + v["mortgage_relieved"] - ma - sc - v["relinquished_basis"]
    net_debt_relief = v["mortgage_relieved"] - ma
    if net_debt_relief < 0:
        net_debt_relief = 0
    boot = v["cash_received"] + net_debt_relief - sc
    if boot < 0:
        boot = 0
    rec = realized if realized < boot else boot
    if rec < 0:
        rec = 0
    deferred = realized - rec
    return {"task_id": tid, "status": "valid", "realized_gain": realized, "net_boot": boot,
            "recognized_gain": rec, "deferred_gain": deferred,
            "new_basis": v["replacement_fmv"] - deferred}

def _r_fin_fa_asc360_impairment_test(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    req = ("carrying_nbv", "undiscounted_cf", "fair_value", "asset_nbvs")
    miss = [k for k in req if k not in d]
    if miss:
        return u.need(tid, miss)
    nbv = u.int_in(d["carrying_nbv"], 0, 10**15)
    cf = u.int_in(d["undiscounted_cf"], 0, 10**15)
    fv = u.int_in(d["fair_value"], 0, 10**15)
    if nbv is None or cf is None or fv is None:
        return u.inv(tid, "bad_field")
    arr = d["asset_nbvs"]
    if not isinstance(arr, list) or len(arr) == 0:
        return u.inv(tid, "bad_field")
    vals = []
    for item in arr:
        x = u.int_in(item, 0, 10**15)
        if x is None:
            return u.inv(tid, "bad_field")
        vals.append(x)
    if nbv <= 0 or sum(vals) != nbv:
        return u.inv(tid, "bad_field")
    if nbv > cf:
        impaired = True
        wd = nbv - fv
        if wd < 0:
            wd = 0
        allocs = [u.div_he(x * wd, nbv) for x in vals]
        allocs[-1] += wd - sum(allocs)
    else:
        impaired = False
        wd = 0
        allocs = [0] * len(vals)
    return {"task_id": tid, "status": "valid", "impaired": impaired, "carrying_nbv": nbv,
            "undiscounted_cf": cf, "fair_value": fv, "write_down": wd,
            "allocations": allocs, "post_nbv": nbv - wd, "asset_count": len(vals)}

def _r_fin_fa_asc985_20_sw_royalty_cap(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    req = ("pre_hours", "post_hours", "rate_cents", "current_revenue", "total_revenue", "useful_life_years", "nrv")
    miss = [k for k in req if k not in d]
    if miss:
        return u.need(tid, miss)
    v = {}
    for k in req:
        x = u.int_in(d[k], 0, 10**15)
        if x is None:
            return u.inv(tid, "bad_field")
        v[k] = x
    if v["total_revenue"] == 0 or v["current_revenue"] > v["total_revenue"] or v["useful_life_years"] < 1:
        return u.inv(tid, "bad_field")
    cap = v["post_hours"] * v["rate_cents"]
    pre_exp = v["pre_hours"] * v["rate_cents"]
    rev_am = u.div_he(cap * v["current_revenue"], v["total_revenue"])
    sl_am = u.div_he(cap, v["useful_life_years"])
    amort = rev_am if rev_am > sl_am else sl_am
    unamort = cap - amort
    imp = unamort - v["nrv"]
    if imp < 0:
        imp = 0
    return {"task_id": tid, "status": "valid", "expensed_pre_feasibility": pre_exp,
            "capitalized_cost": cap, "revenue_ratio_amort": rev_am,
            "straight_line_amort": sl_am, "amortization": amort,
            "unamortized_cost": unamort, "nrv_impairment": imp,
            "adjusted_nbv": unamort - imp}

def _r_fin_fa_barcode_physical_recon(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    miss = []
    if "scanned_tags" not in d:
        miss.append("scanned_tags")
    if "assets" not in d and "assets_csv" not in d:
        miss.append("assets")
    if miss:
        return u.need(tid, miss)
    scans = d["scanned_tags"]
    if not isinstance(scans, list):
        return u.inv(tid, "bad_field")
    scanned = []
    for t in scans:
        if not isinstance(t, str):
            return u.inv(tid, "bad_field")
        s = u.str_id(t, cap=80)
        if s is None:
            return u.inv(tid, "bad_field")
        scanned.append(s)
    assets = []
    if "assets" in d:
        arr = d["assets"]
        if not isinstance(arr, list):
            return u.inv(tid, "bad_field")
        for row in arr:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_field")
            if "asset_id" not in row or "nbv_cents" not in row or "active" not in row:
                return u.inv(tid, "bad_field")
            aid = u.str_id(row["asset_id"], cap=80)
            nbv = u.int_in(row["nbv_cents"], 0, 10**15)
            act = row["active"]
            if aid is None or nbv is None or not isinstance(act, bool):
                return u.inv(tid, "bad_field")
            assets.append((aid, nbv, act))
    else:
        raw = d["assets_csv"]
        if not isinstance(raw, str):
            return u.inv(tid, "bad_field")
        rows = u.parse_csv(raw, ("asset_id", "nbv_cents", "active"), max_rows=50)
        if rows is None:
            return u.inv(tid, "bad_field")
        if rows and isinstance(rows[0], list) and [str(c).strip().lower() for c in rows[0]] == ["asset_id", "nbv_cents", "active"]:
            rows = rows[1:]
        for row in rows:
            if not isinstance(row, list) or len(row) != 3:
                return u.inv(tid, "bad_field")
            aid = u.str_id(row[0], cap=80)
            nbv = u.csv_int(row[1], 0, 10**15)
            act = u.csv_bool(row[2])
            if aid is None or nbv is None or act is None:
                return u.inv(tid, "bad_field")
            assets.append((aid, nbv, act))
    scan_set = set(scanned)
    reg_ids = set(a[0] for a in assets)
    ghost = sorted(a[0] for a in assets if a[2] and a[0] not in scan_set)
    ghost_nbv = sum(a[1] for a in assets if a[2] and a[0] not in scan_set)
    untagged = sorted(t for t in scan_set if t not in reg_ids)
    counts = {}
    for t in scanned:
        counts[t] = counts.get(t, 0) + 1
    dups = sorted(k for k in counts if counts[k] > 1)
    return {"task_id": tid, "status": "valid", "matched_count": len(scan_set & reg_ids),
            "register_count": len(assets), "scanned_count": len(scanned),
            "ghost_assets": ghost, "ghost_nbv": ghost_nbv,
            "untagged_assets": untagged, "duplicate_scans": dups}

def _r_fin_fa_book_tax_dep_m1_sched(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    req = ("tax_rate_pct", "assets")
    miss = [k for k in req if k not in d]
    if miss:
        return u.need(tid, miss)
    rate = u.int_in(d["tax_rate_pct"], 0, 100)
    if rate is None:
        return u.inv(tid, "bad_field")
    arr = d["assets"]
    if not isinstance(arr, list) or len(arr) == 0:
        return u.inv(tid, "bad_field")
    m1 = 0
    cum = 0
    for row in arr:
        if not isinstance(row, dict):
            return u.inv(tid, "bad_field")
        for k in ("book_nbv", "tax_basis", "book_dep", "tax_dep"):
            if k not in row:
                return u.inv(tid, "bad_field")
        bn = u.int_in(row["book_nbv"], 0, 10**15)
        tb = u.int_in(row["tax_basis"], 0, 10**15)
        bd = u.int_in(row["book_dep"], 0, 10**15)
        td = u.int_in(row["tax_dep"], 0, 10**15)
        if bn is None or tb is None or bd is None or td is None:
            return u.inv(tid, "bad_field")
        m1 += bd - td
        cum += bn - tb
    prod = cum * rate
    deferred = u.div_he(prod, 100) if prod >= 0 else -u.div_he(-prod, 100)
    return {"task_id": tid, "status": "valid", "tax_rate_pct": rate, "asset_count": len(arr),
            "m1_adjustment": m1, "cumulative_temp_diff": cum,
            "ending_dtl": deferred if deferred > 0 else 0,
            "ending_dta": -deferred if deferred < 0 else 0}

def _r_fin_fa_cip_cap_interest_835(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = ("open", "spend", "mon", "period", "loan", "rate", "pool", "grate", "actual")
    miss = [k for k in req if k not in d]
    if miss:
        return u.need(tid, miss)
    if any(k not in {"open", "spend", "mon", "period", "loan", "rate", "pool", "grate", "actual"} for k in d):
        return u.inv(tid, "bad_input")
    lim = 1000000000000
    vals = []
    for k, lo, hi in (("open", 0, lim), ("spend", 0, lim), ("mon", 1, 12), ("period", 1, 12), ("loan", 0, lim), ("rate", 0, 10000), ("pool", 0, lim), ("grate", 0, 10000), ("actual", 0, lim)):
        v = u.int_in(d[k], lo, hi)
        if v is None:
            return u.inv(tid, "bad_input")
        vals.append(v)
    opening, spend, mon, period, loan, rate, pool, grate, actual = vals
    if mon > period:
        return u.inv(tid, "bad_input")
    waae = opening + u.div_he(spend * (period - mon + 1), period)
    spec_base = waae if waae < loan else loan
    spec_int = u.div_he(spec_base * rate, 10000)
    remaining = waae - spec_base
    gen_int = u.div_he(remaining * grate, 10000)
    avoidable = spec_int + gen_int
    capitalized = avoidable if avoidable < actual else actual
    return {"task_id": tid, "status": "valid", "waae": waae, "spec_int": spec_int, "gen_int": gen_int, "avoidable": avoidable, "capitalized": capitalized}

def _r_fin_fa_disposal_gain_loss_je(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = ("cost", "salv", "life", "buy", "sell", "proc")
    miss = [k for k in req if k not in d]
    if miss:
        return u.need(tid, miss)
    if any(k not in {"cost", "salv", "life", "buy", "sell", "proc"} for k in d):
        return u.inv(tid, "bad_input")
    lim = 1000000000000
    cost = u.int_in(d["cost"], 0, lim)
    salv = u.int_in(d["salv"], 0, lim)
    life = u.int_in(d["life"], 1, 100)
    proc = u.int_in(d["proc"], 0, lim)
    if cost is None or salv is None or life is None or proc is None or salv > cost:
        return u.inv(tid, "bad_input")
    buy = u.parse_date(d["buy"])
    sell = u.parse_date(d["sell"])
    if buy is None or sell is None or sell < buy:
        return u.inv(tid, "bad_input")
    elapsed = (sell - buy).days
    life_days = life * 365
    used = elapsed if elapsed < life_days else life_days
    accum = u.div_he((cost - salv) * used, life_days)
    nbv = cost - accum
    gain = proc - nbv
    return {"task_id": tid, "status": "valid", "accum": accum, "nbv": nbv, "gain_loss": gain, "balanced": proc + accum == cost + gain}

def _r_fin_fa_group_composite_dep(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = ("pcost", "psalv", "adep", "acc", "rcost", "rsalv", "proc")
    miss = [k for k in req if k not in d]
    if miss:
        return u.need(tid, miss)
    if any(k not in {"pcost", "psalv", "adep", "acc", "rcost", "rsalv", "proc"} for k in d):
        return u.inv(tid, "bad_input")
    lim = 1000000000000
    vals = []
    for k, lo, hi in (("pcost", 1, lim), ("psalv", 0, lim), ("adep", 1, lim), ("acc", 0, lim), ("rcost", 0, lim), ("rsalv", 0, lim), ("proc", 0, lim)):
        v = u.int_in(d[k], lo, hi)
        if v is None:
            return u.inv(tid, "bad_input")
        vals.append(v)
    pcost, psalv, adep, acc, rcost, rsalv, proc = vals
    if psalv >= pcost or rsalv > rcost or proc > rcost:
        return u.inv(tid, "bad_input")
    base = pcost - psalv
    life = u.div_he(base, adep)
    rate_bps = u.div_he(adep * 10000, pcost)
    retire_net = rcost - rsalv
    charge = rcost - proc
    accum_after = acc - charge
    if accum_after < 0:
        return u.inv(tid, "bad_input")
    return {"task_id": tid, "status": "valid", "composite_life": life, "composite_rate_bps": rate_bps, "retire_net_cost": retire_net, "retire_charge": charge, "accum_after": accum_after, "gain_loss": 0}

def _r_fin_fa_ias16_component_dep(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = ("total", "struct", "roof", "hvac", "s_life", "r_life", "h_life", "months", "repl", "new_life")
    miss = [k for k in req if k not in d]
    if miss:
        return u.need(tid, miss)
    if any(k not in {"total", "struct", "roof", "hvac", "s_life", "r_life", "h_life", "months", "repl", "new_life"} for k in d):
        return u.inv(tid, "bad_input")
    lim = 1000000000000
    vals = []
    for k, lo, hi in (("total", 0, lim), ("struct", 0, lim), ("roof", 0, lim), ("hvac", 0, lim), ("s_life", 1, 1200), ("r_life", 1, 1200), ("h_life", 1, 1200), ("months", 0, 12000), ("repl", 0, lim), ("new_life", 1, 1200)):
        v = u.int_in(d[k], lo, hi)
        if v is None:
            return u.inv(tid, "bad_input")
        vals.append(v)
    total, struct, roof, hvac, s_life, r_life, h_life, months, repl, new_life = vals
    if struct + roof + hvac != total:
        return u.inv(tid, "bad_input")
    s_used = months if months < s_life else s_life
    r_used = months if months < r_life else r_life
    h_used = months if months < h_life else h_life
    s_nbv = struct - u.div_he(struct * s_used, s_life)
    r_nbv = roof - u.div_he(roof * r_used, r_life)
    h_nbv = hvac - u.div_he(hvac * h_used, h_life)
    carry = s_nbv + h_nbv + repl
    return {"task_id": tid, "status": "valid", "struct_nbv": s_nbv, "old_roof_nbv": r_nbv, "hvac_nbv": h_nbv, "derecog_loss": r_nbv, "carrying_after": carry, "new_roof_dep": u.div_he(repl, new_life)}

def _r_fin_fa_ias16_reval_surplus_oci(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = ("ca", "fv", "prior")
    miss = [k for k in req if k not in d]
    if miss:
        return u.need(tid, miss)
    if any(k not in {"ca", "fv", "prior", "xdep"} for k in d):
        return u.inv(tid, "bad_input")
    lim = 1000000000000
    ca = u.int_in(d["ca"], 0, lim)
    fv = u.int_in(d["fv"], 0, lim)
    prior = u.int_in(d["prior"], -lim, lim)
    if "xdep" in d:
        xdep = u.int_in(d["xdep"], 0, lim)
    else:
        xdep = 0
    if ca is None or fv is None or prior is None or xdep is None:
        return u.inv(tid, "bad_input")
    delta = fv - ca
    if delta >= 0:
        pnl = -prior if prior < 0 and -prior < delta else (delta if prior < 0 else 0)
        oci = delta - pnl
    else:
        loss = -delta
        oci_debit = prior if 0 < prior < loss else (loss if prior > 0 else 0)
        pnl = -(loss - oci_debit)
        oci = -oci_debit
    new_bal = prior + delta
    floor_bal = new_bal if new_bal > 0 else 0
    if xdep > floor_bal:
        return u.inv(tid, "bad_input")
    return {"task_id": tid, "status": "valid", "delta": delta, "pnl": pnl, "oci": oci, "new_bal": new_bal, "transfer": xdep, "surplus_after": new_bal - xdep, "balanced": pnl + oci == delta}

def _r_fin_fa_ias38_rd_dev_cap_6crit(tid, d, u):
    hi = 1000000000000000
    rc = u.int_in(d.get("research_cents"), 0, hi)
    dc = u.int_in(d.get("dev_cents"), 0, hi)
    if rc is None or dc is None:
        return u.inv(tid, "bad_value")
    ok = True
    for k in ("g_tech", "g_intent", "g_use_sell", "g_probable", "g_resources", "g_measure"):
        v = d.get(k)
        if type(v) is not bool:
            return u.inv(tid, "bad_value")
        if not v:
            ok = False
    da, de = (dc, 0) if ok else (0, dc)
    return {"task_id": tid, "status": "valid", "research_expense_cents": rc, "dev_asset_cents": da,
            "dev_expense_cents": de, "all_gates_met": ok, "total_expense_cents": rc + de}

def _r_fin_fa_idle_vs_held_for_sale(tid, d, u):
    hi = 1000000000000000
    st = u.str_id(d.get("status"), 20)
    cost = u.int_in(d.get("cost_cents"), 0, hi)
    acc = u.int_in(d.get("accum_dep_cents"), 0, hi)
    pd = u.int_in(d.get("period_dep_cents"), 0, hi)
    fv = u.int_in(d.get("fvlcts_cents"), 0, hi)
    if st is None or st not in ("idle", "held_for_sale") or None in (cost, acc, pd, fv) or acc > cost:
        return u.inv(tid, "bad_value")
    carry = cost - acc
    if st == "idle":
        dep = pd if pd < carry else carry
        wd = 0
        cont = True
    else:
        dep = 0
        wd = carry - fv if fv < carry else 0
        cont = False
    return {"task_id": tid, "status": "valid", "carrying_before_cents": carry, "dep_expense_cents": dep,
            "writedown_cents": wd, "ending_carrying_cents": carry - dep - wd, "dep_continues": cont}

def _r_fin_fa_intangible_asc350_amort(tid, d, u):
    hi = 1000000000000000
    kind = u.str_id(d.get("kind"), 20)
    method = u.str_id(d.get("method"), 20)
    cost = u.int_in(d.get("cost_cents"), 0, hi)
    life = u.int_in(d.get("life_years"), 0, 50)
    yr = u.int_in(d.get("year"), 1, 50)
    if kind not in ("customer_list", "patent", "trademark") or method not in ("straight_line", "attrition") or None in (kind, method, cost, life, yr):
        return u.inv(tid, "bad_value")
    if kind == "trademark":
        return {"task_id": tid, "status": "valid", "amortization_cents": 0, "carrying_cents": cost, "indefinite_lived": True}
    if life < 1 or yr > life:
        return u.inv(tid, "bad_value")
    if method == "straight_line":
        cum = u.div_he(cost * yr, life)
        prev = u.div_he(cost * (yr - 1), life)
    else:
        den = life * (life + 1) // 2
        cum = u.div_he(cost * (yr * (2 * life - yr + 1) // 2), den)
        p = yr - 1
        prev = u.div_he(cost * (p * (2 * life - p + 1) // 2), den)
    return {"task_id": tid, "status": "valid", "amortization_cents": cum - prev,
            "carrying_cents": cost - cum, "indefinite_lived": False}

def _r_fin_fa_leasehold_imp_life_cap(tid, d, u):
    hi = 1000000000000000
    cost = u.int_in(d.get("cost_cents"), 0, hi)
    useful = u.int_in(d.get("useful_life_months"), 1, 1200)
    base = u.int_in(d.get("base_lease_months"), 0, 1200)
    ren = u.int_in(d.get("renewal_months"), 0, 1200)
    elapsed = u.int_in(d.get("months_elapsed"), 0, 1200)
    certain = d.get("renewal_certain")
    if None in (cost, useful, base, ren, elapsed) or type(certain) is not bool:
        return u.inv(tid, "bad_value")
    remain = base + (ren if certain else 0)
    if remain <= 0:
        return u.inv(tid, "bad_value")
    amort = useful if useful < remain else remain
    eff = elapsed if elapsed < amort else amort
    monthly = u.div_he(cost, amort)
    cum = u.div_he(cost * eff, amort)
    return {"task_id": tid, "status": "valid", "amort_months": amort, "monthly_amort_cents": monthly,
            "cumulative_amort_cents": cum, "carrying_cents": cost - cum}

def _r_fin_fa_macrs_gds_ads_schedule(tid, d, u):
    hi = 1000000000000000
    cls = u.str_id(d.get("asset_class"), 8)
    sys = u.str_id(d.get("system"), 8)
    cost = u.int_in(d.get("cost_cents"), 0, hi)
    q4 = u.int_in(d.get("q4_additions_cents"), 0, hi)
    total = u.int_in(d.get("total_additions_cents"), 0, hi)
    pdate = u.parse_date(d.get("placed_date"))
    if cls not in ("3", "5", "7", "15", "27.5", "39") or sys not in ("GDS", "ADS") or None in (cls, sys, cost, q4, total, pdate) or q4 > total:
        return u.inv(tid, "bad_value")
    if cls == "27.5":
        ln, ld = (30, 1) if sys == "ADS" else (55, 2)
    elif cls == "39":
        ln, ld = (40, 1) if sys == "ADS" else (39, 1)
    else:
        ln, ld = int(cls), 1
    m = pdate.month
    if cls in ("27.5", "39"):
        rn = 25 - 2 * m
        rd = (24 * ln) // ld
        mq, mm = False, True
    else:
        mq = total > 0 and q4 * 5 > total * 2
        mm = False
        if mq:
            q = (m - 1) // 3 + 1
            if sys == "GDS":
                if cls == "15":
                    rn, rd = 3 * (9 - 2 * q), 240
                else:
                    rn, rd = 9 - 2 * q, 4 * ln
            else:
                rn, rd = 9 - 2 * q, 8 * ln
        else:
            if sys == "GDS":
                rn, rd = (1, 20) if cls == "15" else (1, ln)
            else:
                rn, rd = 1, 2 * ln
    dep = u.div_he(cost * rn, rd)
    return {"task_id": tid, "status": "valid", "depreciation_cents": dep,
            "mid_quarter_applied": mq, "mid_month_applied": mm}

HANDLERS = {
    "fin-ar-subledger-gl-tieout": _r_fin_ar_subledger_gl_tieout,
    "fin-ar-submeter-utility-rebill": _r_fin_ar_submeter_utility_rebill,
    "fin-ar-subrogation-recovery-tie": _r_fin_ar_subrogation_recovery_tie,
    "fin-ar-trade-promo-gross-to-net": _r_fin_ar_trade_promo_gross_to_net,
    "fin-ar-ubl-peppol-bis3-audit": _r_fin_ar_ubl_peppol_bis3_audit,
    "fin-fa-1031-like-kind-boot": _r_fin_fa_1031_like_kind_boot,
    "fin-fa-asc360-impairment-test": _r_fin_fa_asc360_impairment_test,
    "fin-fa-asc985-20-sw-royalty-cap": _r_fin_fa_asc985_20_sw_royalty_cap,
    "fin-fa-barcode-physical-recon": _r_fin_fa_barcode_physical_recon,
    "fin-fa-book-tax-dep-m1-sched": _r_fin_fa_book_tax_dep_m1_sched,
    "fin-fa-cip-cap-interest-835": _r_fin_fa_cip_cap_interest_835,
    "fin-fa-disposal-gain-loss-je": _r_fin_fa_disposal_gain_loss_je,
    "fin-fa-group-composite-dep": _r_fin_fa_group_composite_dep,
    "fin-fa-ias16-component-dep": _r_fin_fa_ias16_component_dep,
    "fin-fa-ias16-reval-surplus-oci": _r_fin_fa_ias16_reval_surplus_oci,
    "fin-fa-ias38-rd-dev-cap-6crit": _r_fin_fa_ias38_rd_dev_cap_6crit,
    "fin-fa-idle-vs-held-for-sale": _r_fin_fa_idle_vs_held_for_sale,
    "fin-fa-intangible-asc350-amort": _r_fin_fa_intangible_asc350_amort,
    "fin-fa-leasehold-imp-life-cap": _r_fin_fa_leasehold_imp_life_cap,
    "fin-fa-macrs-gds-ads-schedule": _r_fin_fa_macrs_gds_ads_schedule,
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
