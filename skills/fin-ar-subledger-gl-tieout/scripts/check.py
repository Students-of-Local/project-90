#!/usr/bin/env python3
"""Clean-room independent verifier for fin-ar-subledger-gl-tieout."""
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


def _c_fin_ar_subledger_gl_tieout(tid, d, u):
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

def _c_fin_ar_submeter_utility_rebill(tid, d, u):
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

def _c_fin_ar_subrogation_recovery_tie(tid, d, u):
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

def _c_fin_ar_trade_promo_gross_to_net(tid, d, u):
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

def _c_fin_ar_ubl_peppol_bis3_audit(tid, d, u):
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

def _c_fin_fa_1031_like_kind_boot(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    names = ("relinquished_basis", "mortgage_relieved", "cash_received", "replacement_fmv")
    absent = [n for n in names if n not in d]
    if absent:
        return u.need(tid, absent)
    clean = {}
    for n in names:
        y = u.int_in(d[n], 0, 10**15)
        if y is None:
            return u.inv(tid, "bad_field")
        clean[n] = y
    assumed = 0
    costs = 0
    if "mortgage_assumed" in d:
        assumed = u.int_in(d["mortgage_assumed"], 0, 10**15)
        if assumed is None:
            return u.inv(tid, "bad_field")
    if "selling_costs" in d:
        costs = u.int_in(d["selling_costs"], 0, 10**15)
        if costs is None:
            return u.inv(tid, "bad_field")
    gain = clean["replacement_fmv"] + clean["cash_received"] + clean["mortgage_relieved"] - assumed - costs - clean["relinquished_basis"]
    boot = max(0, clean["cash_received"] + max(0, clean["mortgage_relieved"] - assumed) - costs)
    recognized = max(0, min(gain, boot))
    deferred = gain - recognized
    return {"task_id": tid, "status": "valid", "realized_gain": gain, "net_boot": boot,
            "recognized_gain": recognized, "deferred_gain": deferred,
            "new_basis": clean["replacement_fmv"] - deferred}

def _c_fin_fa_asc360_impairment_test(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    req = ("carrying_nbv", "undiscounted_cf", "fair_value", "asset_nbvs")
    lacking = [k for k in req if k not in d]
    if lacking:
        return u.need(tid, lacking)
    c = u.int_in(d["carrying_nbv"], 0, 10**15)
    ucf = u.int_in(d["undiscounted_cf"], 0, 10**15)
    fv = u.int_in(d["fair_value"], 0, 10**15)
    if c is None or ucf is None or fv is None:
        return u.inv(tid, "bad_field")
    raw = d["asset_nbvs"]
    if not isinstance(raw, list) or not raw:
        return u.inv(tid, "bad_field")
    parts = []
    for e in raw:
        z = u.int_in(e, 0, 10**15)
        if z is None:
            return u.inv(tid, "bad_field")
        parts.append(z)
    if c <= 0 or sum(parts) != c:
        return u.inv(tid, "bad_field")
    step1 = c > ucf
    if step1:
        down = max(0, c - fv)
        alloc = [u.div_he(p * down, c) for p in parts]
        alloc[-1] += down - sum(alloc)
    else:
        down = 0
        alloc = [0 for _ in parts]
    return {"task_id": tid, "status": "valid", "impaired": step1, "carrying_nbv": c,
            "undiscounted_cf": ucf, "fair_value": fv, "write_down": down,
            "allocations": alloc, "post_nbv": c - down, "asset_count": len(parts)}

def _c_fin_fa_asc985_20_sw_royalty_cap(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    req = ("pre_hours", "post_hours", "rate_cents", "current_revenue", "total_revenue", "useful_life_years", "nrv")
    gone = [k for k in req if k not in d]
    if gone:
        return u.need(tid, gone)
    m = {}
    for k in req:
        z = u.int_in(d[k], 0, 10**15)
        if z is None:
            return u.inv(tid, "bad_field")
        m[k] = z
    if m["total_revenue"] == 0 or m["current_revenue"] > m["total_revenue"] or m["useful_life_years"] == 0:
        return u.inv(tid, "bad_field")
    cost = m["post_hours"] * m["rate_cents"]
    pre = m["pre_hours"] * m["rate_cents"]
    ratio = u.div_he(cost * m["current_revenue"], m["total_revenue"])
    straight = u.div_he(cost, m["useful_life_years"])
    amort = max(ratio, straight)
    leftover = cost - amort
    write = max(0, leftover - m["nrv"])
    return {"task_id": tid, "status": "valid", "expensed_pre_feasibility": pre,
            "capitalized_cost": cost, "revenue_ratio_amort": ratio,
            "straight_line_amort": straight, "amortization": amort,
            "unamortized_cost": leftover, "nrv_impairment": write,
            "adjusted_nbv": leftover - write}

def _c_fin_fa_barcode_physical_recon(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    missing = []
    if "scanned_tags" not in d:
        missing.append("scanned_tags")
    if "assets" not in d and "assets_csv" not in d:
        missing.append("assets")
    if missing:
        return u.need(tid, missing)
    tags = d["scanned_tags"]
    if not isinstance(tags, list):
        return u.inv(tid, "bad_field")
    seen_tags = []
    for item in tags:
        if not isinstance(item, str):
            return u.inv(tid, "bad_field")
        val = u.str_id(item, cap=80)
        if val is None:
            return u.inv(tid, "bad_field")
        seen_tags.append(val)
    reg = []
    if "assets" in d:
        src = d["assets"]
        if not isinstance(src, list):
            return u.inv(tid, "bad_field")
        for rec in src:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_field")
            if "asset_id" not in rec or "nbv_cents" not in rec or "active" not in rec:
                return u.inv(tid, "bad_field")
            rid = u.str_id(rec["asset_id"], cap=80)
            nbv = u.int_in(rec["nbv_cents"], 0, 10**15)
            flag = rec["active"]
            if rid is None or nbv is None or not isinstance(flag, bool):
                return u.inv(tid, "bad_field")
            reg.append((rid, nbv, flag))
    else:
        text = d["assets_csv"]
        if not isinstance(text, str):
            return u.inv(tid, "bad_field")
        table = u.parse_csv(text, ("asset_id", "nbv_cents", "active"), max_rows=50)
        if table is None:
            return u.inv(tid, "bad_field")
        if table and isinstance(table[0], list) and [str(x).strip().lower() for x in table[0]] == ["asset_id", "nbv_cents", "active"]:
            table = table[1:]
        for line in table:
            if not isinstance(line, list) or len(line) != 3:
                return u.inv(tid, "bad_field")
            rid = u.str_id(line[0], cap=80)
            nbv = u.csv_int(line[1], 0, 10**15)
            flag = u.csv_bool(line[2])
            if rid is None or nbv is None or flag is None:
                return u.inv(tid, "bad_field")
            reg.append((rid, nbv, flag))
    tag_set = set(seen_tags)
    ids = set(r[0] for r in reg)
    ghosts = sorted(r[0] for r in reg if r[2] and r[0] not in tag_set)
    ghost_sum = sum(r[1] for r in reg if r[2] and r[0] not in tag_set)
    outside = sorted(t for t in tag_set if t not in ids)
    freq = {}
    for t in seen_tags:
        freq[t] = freq.get(t, 0) + 1
    repeats = sorted(t for t in freq if freq[t] > 1)
    return {"task_id": tid, "status": "valid", "matched_count": len(tag_set & ids),
            "register_count": len(reg), "scanned_count": len(seen_tags),
            "ghost_assets": ghosts, "ghost_nbv": ghost_sum,
            "untagged_assets": outside, "duplicate_scans": repeats}

def _c_fin_fa_book_tax_dep_m1_sched(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_field")
    req = ("tax_rate_pct", "assets")
    lacking = [k for k in req if k not in d]
    if lacking:
        return u.need(tid, lacking)
    pct = u.int_in(d["tax_rate_pct"], 0, 100)
    if pct is None:
        return u.inv(tid, "bad_field")
    items = d["assets"]
    if not isinstance(items, list) or not items:
        return u.inv(tid, "bad_field")
    annual = 0
    temp = 0
    for rec in items:
        if not isinstance(rec, dict):
            return u.inv(tid, "bad_field")
        for k in ("book_nbv", "tax_basis", "book_dep", "tax_dep"):
            if k not in rec:
                return u.inv(tid, "bad_field")
        a = u.int_in(rec["book_nbv"], 0, 10**15)
        b = u.int_in(rec["tax_basis"], 0, 10**15)
        c = u.int_in(rec["book_dep"], 0, 10**15)
        e = u.int_in(rec["tax_dep"], 0, 10**15)
        if a is None or b is None or c is None or e is None:
            return u.inv(tid, "bad_field")
        annual += c - e
        temp += a - b
    amount = temp * pct
    tax = u.div_he(amount, 100) if amount >= 0 else -u.div_he(-amount, 100)
    return {"task_id": tid, "status": "valid", "tax_rate_pct": pct, "asset_count": len(items),
            "m1_adjustment": annual, "cumulative_temp_diff": temp,
            "ending_dtl": tax if tax > 0 else 0,
            "ending_dta": -tax if tax < 0 else 0}

def _c_fin_fa_cip_cap_interest_835(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    names = ("open", "spend", "mon", "period", "loan", "rate", "pool", "grate", "actual")
    missing = [n for n in names if n not in d]
    if missing:
        return u.need(tid, missing)
    for n in d:
        if n not in {"open", "spend", "mon", "period", "loan", "rate", "pool", "grate", "actual"}:
            return u.inv(tid, "bad_input")
    lim = 1000000000000
    opening = u.int_in(d["open"], 0, lim)
    spend = u.int_in(d["spend"], 0, lim)
    mon = u.int_in(d["mon"], 1, 12)
    period = u.int_in(d["period"], 1, 12)
    loan = u.int_in(d["loan"], 0, lim)
    rate = u.int_in(d["rate"], 0, 10000)
    pool = u.int_in(d["pool"], 0, lim)
    grate = u.int_in(d["grate"], 0, 10000)
    actual = u.int_in(d["actual"], 0, lim)
    if None in (opening, spend, mon, period, loan, rate, pool, grate, actual) or mon > period:
        return u.inv(tid, "bad_input")
    weighted = opening + u.div_he(spend * (period - mon + 1), period)
    spec_base = min(weighted, loan)
    spec_int = u.div_he(spec_base * rate, 10000)
    gen_int = u.div_he((weighted - spec_base) * grate, 10000)
    avoidable = spec_int + gen_int
    cap = min(avoidable, actual)
    return {"task_id": tid, "status": "valid", "waae": weighted, "spec_int": spec_int, "gen_int": gen_int, "avoidable": avoidable, "capitalized": cap}

def _c_fin_fa_disposal_gain_loss_je(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    names = ("cost", "salv", "life", "buy", "sell", "proc")
    missing = [n for n in names if n not in d]
    if missing:
        return u.need(tid, missing)
    for n in d:
        if n not in {"cost", "salv", "life", "buy", "sell", "proc"}:
            return u.inv(tid, "bad_input")
    lim = 1000000000000
    cost = u.int_in(d["cost"], 0, lim)
    salv = u.int_in(d["salv"], 0, lim)
    life = u.int_in(d["life"], 1, 100)
    proc = u.int_in(d["proc"], 0, lim)
    if None in (cost, salv, life, proc) or salv > cost:
        return u.inv(tid, "bad_input")
    buy = u.parse_date(d["buy"])
    sell = u.parse_date(d["sell"])
    if buy is None or sell is None or sell < buy:
        return u.inv(tid, "bad_input")
    life_days = life * 365
    days = (sell - buy).days
    if days > life_days:
        days = life_days
    accum = u.div_he((cost - salv) * days, life_days)
    nbv = cost - accum
    gain = proc - nbv
    return {"task_id": tid, "status": "valid", "accum": accum, "nbv": nbv, "gain_loss": gain, "balanced": proc + accum == cost + gain}

def _c_fin_fa_group_composite_dep(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    names = ("pcost", "psalv", "adep", "acc", "rcost", "rsalv", "proc")
    missing = [n for n in names if n not in d]
    if missing:
        return u.need(tid, missing)
    for n in d:
        if n not in {"pcost", "psalv", "adep", "acc", "rcost", "rsalv", "proc"}:
            return u.inv(tid, "bad_input")
    lim = 1000000000000
    pcost = u.int_in(d["pcost"], 1, lim)
    psalv = u.int_in(d["psalv"], 0, lim)
    adep = u.int_in(d["adep"], 1, lim)
    acc = u.int_in(d["acc"], 0, lim)
    rcost = u.int_in(d["rcost"], 0, lim)
    rsalv = u.int_in(d["rsalv"], 0, lim)
    proc = u.int_in(d["proc"], 0, lim)
    if None in (pcost, psalv, adep, acc, rcost, rsalv, proc) or psalv >= pcost or rsalv > rcost or proc > rcost:
        return u.inv(tid, "bad_input")
    base = pcost - psalv
    charge = rcost - proc
    after = acc - charge
    if after < 0:
        return u.inv(tid, "bad_input")
    return {"task_id": tid, "status": "valid", "composite_life": u.div_he(base, adep), "composite_rate_bps": u.div_he(adep * 10000, pcost), "retire_net_cost": rcost - rsalv, "retire_charge": charge, "accum_after": after, "gain_loss": 0}

def _c_fin_fa_ias16_component_dep(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    names = ("total", "struct", "roof", "hvac", "s_life", "r_life", "h_life", "months", "repl", "new_life")
    missing = [n for n in names if n not in d]
    if missing:
        return u.need(tid, missing)
    for n in d:
        if n not in {"total", "struct", "roof", "hvac", "s_life", "r_life", "h_life", "months", "repl", "new_life"}:
            return u.inv(tid, "bad_input")
    lim = 1000000000000
    total = u.int_in(d["total"], 0, lim)
    struct = u.int_in(d["struct"], 0, lim)
    roof = u.int_in(d["roof"], 0, lim)
    hvac = u.int_in(d["hvac"], 0, lim)
    s_life = u.int_in(d["s_life"], 1, 1200)
    r_life = u.int_in(d["r_life"], 1, 1200)
    h_life = u.int_in(d["h_life"], 1, 1200)
    months = u.int_in(d["months"], 0, 12000)
    repl = u.int_in(d["repl"], 0, lim)
    new_life = u.int_in(d["new_life"], 1, 1200)
    if None in (total, struct, roof, hvac, s_life, r_life, h_life, months, repl, new_life) or struct + roof + hvac != total:
        return u.inv(tid, "bad_input")
    s_dep = u.div_he(struct * min(months, s_life), s_life)
    r_dep = u.div_he(roof * min(months, r_life), r_life)
    h_dep = u.div_he(hvac * min(months, h_life), h_life)
    s_nbv = struct - s_dep
    r_nbv = roof - r_dep
    h_nbv = hvac - h_dep
    return {"task_id": tid, "status": "valid", "struct_nbv": s_nbv, "old_roof_nbv": r_nbv, "hvac_nbv": h_nbv, "derecog_loss": r_nbv, "carrying_after": s_nbv + h_nbv + repl, "new_roof_dep": u.div_he(repl, new_life)}

def _c_fin_fa_ias16_reval_surplus_oci(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    names = ("ca", "fv", "prior")
    missing = [n for n in names if n not in d]
    if missing:
        return u.need(tid, missing)
    for n in d:
        if n not in {"ca", "fv", "prior", "xdep"}:
            return u.inv(tid, "bad_input")
    lim = 1000000000000
    ca = u.int_in(d["ca"], 0, lim)
    fv = u.int_in(d["fv"], 0, lim)
    prior = u.int_in(d["prior"], -lim, lim)
    xdep = u.int_in(d.get("xdep", 0), 0, lim)
    if None in (ca, fv, prior, xdep):
        return u.inv(tid, "bad_input")
    diff = fv - ca
    if diff < 0:
        loss = -diff
        oci_debit = min(loss, prior) if prior > 0 else 0
        pnl = -(loss - oci_debit)
        oci = -oci_debit
    else:
        pnl = min(diff, -prior) if prior < 0 else 0
        oci = diff - pnl
    new_bal = prior + diff
    if xdep > max(new_bal, 0):
        return u.inv(tid, "bad_input")
    return {"task_id": tid, "status": "valid", "delta": diff, "pnl": pnl, "oci": oci, "new_bal": new_bal, "transfer": xdep, "surplus_after": new_bal - xdep, "balanced": pnl + oci == diff}

def _c_fin_fa_ias38_rd_dev_cap_6crit(tid, d, u):
    hi = 1000000000000000
    rc = u.int_in(d.get("research_cents"), 0, hi)
    dc = u.int_in(d.get("dev_cents"), 0, hi)
    gs = [d.get(k) for k in ("g_tech", "g_intent", "g_use_sell", "g_probable", "g_resources", "g_measure")]
    if rc is None or dc is None or any(type(g) is not bool for g in gs):
        return u.inv(tid, "bad_value")
    ok = all(gs)
    de = 0 if ok else dc
    da = dc if ok else 0
    return {"task_id": tid, "status": "valid", "research_expense_cents": rc, "dev_asset_cents": da,
            "dev_expense_cents": de, "all_gates_met": ok, "total_expense_cents": rc + de}

def _c_fin_fa_idle_vs_held_for_sale(tid, d, u):
    hi = 1000000000000000
    st = u.str_id(d.get("status"), 20)
    cost = u.int_in(d.get("cost_cents"), 0, hi)
    acc = u.int_in(d.get("accum_dep_cents"), 0, hi)
    pd = u.int_in(d.get("period_dep_cents"), 0, hi)
    fv = u.int_in(d.get("fvlcts_cents"), 0, hi)
    if st not in ("idle", "held_for_sale") or st is None or cost is None or acc is None or pd is None or fv is None or acc > cost:
        return u.inv(tid, "bad_value")
    carry = cost - acc
    if st == "held_for_sale":
        wd = max(0, carry - fv)
        vals = (carry, 0, wd, carry - wd, False)
    else:
        dep = min(pd, carry)
        vals = (carry, dep, 0, carry - dep, True)
    return {"task_id": tid, "status": "valid", "carrying_before_cents": vals[0], "dep_expense_cents": vals[1],
            "writedown_cents": vals[2], "ending_carrying_cents": vals[3], "dep_continues": vals[4]}

def _c_fin_fa_intangible_asc350_amort(tid, d, u):
    hi = 1000000000000000
    kind = u.str_id(d.get("kind"), 20)
    method = u.str_id(d.get("method"), 20)
    cost = u.int_in(d.get("cost_cents"), 0, hi)
    life = u.int_in(d.get("life_years"), 0, 50)
    yr = u.int_in(d.get("year"), 1, 50)
    if kind is None or method is None or cost is None or life is None or yr is None:
        return u.inv(tid, "bad_value")
    if kind not in ("customer_list", "patent", "trademark") or method not in ("straight_line", "attrition"):
        return u.inv(tid, "bad_value")
    if kind == "trademark":
        return {"task_id": tid, "status": "valid", "amortization_cents": 0, "carrying_cents": cost, "indefinite_lived": True}
    if life == 0 or yr > life:
        return u.inv(tid, "bad_value")
    if method == "straight_line":
        c2 = u.div_he(cost * yr, life)
        p2 = u.div_he(cost * (yr - 1), life)
    else:
        den = life * (life + 1) // 2
        n1 = sum(life - i + 1 for i in range(1, yr + 1))
        n0 = sum(life - i + 1 for i in range(1, yr))
        c2 = u.div_he(cost * n1, den)
        p2 = u.div_he(cost * n0, den)
    return {"task_id": tid, "status": "valid", "amortization_cents": c2 - p2,
            "carrying_cents": cost - c2, "indefinite_lived": False}

def _c_fin_fa_leasehold_imp_life_cap(tid, d, u):
    hi = 1000000000000000
    cost = u.int_in(d.get("cost_cents"), 0, hi)
    useful = u.int_in(d.get("useful_life_months"), 1, 1200)
    base = u.int_in(d.get("base_lease_months"), 0, 1200)
    ren = u.int_in(d.get("renewal_months"), 0, 1200)
    elapsed = u.int_in(d.get("months_elapsed"), 0, 1200)
    certain = d.get("renewal_certain")
    if cost is None or useful is None or base is None or ren is None or elapsed is None or type(certain) is not bool:
        return u.inv(tid, "bad_value")
    remain = base + (ren if certain else 0)
    if not remain:
        return u.inv(tid, "bad_value")
    amort = min(useful, remain)
    eff = min(elapsed, amort)
    cum = u.div_he(cost * eff, amort)
    return {"task_id": tid, "status": "valid", "amort_months": amort, "monthly_amort_cents": u.div_he(cost, amort),
            "cumulative_amort_cents": cum, "carrying_cents": cost - cum}

def _c_fin_fa_macrs_gds_ads_schedule(tid, d, u):
    hi = 1000000000000000
    cls = u.str_id(d.get("asset_class"), 8)
    sys = u.str_id(d.get("system"), 8)
    cost = u.int_in(d.get("cost_cents"), 0, hi)
    q4 = u.int_in(d.get("q4_additions_cents"), 0, hi)
    total = u.int_in(d.get("total_additions_cents"), 0, hi)
    pdate = u.parse_date(d.get("placed_date"))
    if cls is None or sys is None or cost is None or q4 is None or total is None or pdate is None:
        return u.inv(tid, "bad_value")
    if cls not in ("3", "5", "7", "15", "27.5", "39") or sys not in ("GDS", "ADS") or q4 > total:
        return u.inv(tid, "bad_value")
    if cls == "27.5":
        ln, ld = (30, 1) if sys == "ADS" else (55, 2)
    elif cls == "39":
        ln, ld = (40, 1) if sys == "ADS" else (39, 1)
    else:
        ln, ld = int(cls), 1
    if cls == "27.5" or cls == "39":
        rn = 25 - 2 * pdate.month
        rd = (24 * ln) // ld
        mq, mm = False, True
    else:
        mq = (total != 0 and q4 * 5 > total * 2)
        mm = False
        if mq:
            q = (pdate.month - 1) // 3 + 1
            if sys == "GDS" and cls == "15":
                rn, rd = 3 * (9 - 2 * q), 240
            elif sys == "GDS":
                rn, rd = 9 - 2 * q, 4 * ln
            else:
                rn, rd = 9 - 2 * q, 8 * ln
        else:
            if sys == "GDS":
                rn, rd = (1, 20) if cls == "15" else (1, ln)
            else:
                rn, rd = 1, 2 * ln
    return {"task_id": tid, "status": "valid", "depreciation_cents": u.div_he(cost * rn, rd),
            "mid_quarter_applied": mq, "mid_month_applied": mm}

VERIFIERS = {
    "fin-ar-subledger-gl-tieout": _c_fin_ar_subledger_gl_tieout,
    "fin-ar-submeter-utility-rebill": _c_fin_ar_submeter_utility_rebill,
    "fin-ar-subrogation-recovery-tie": _c_fin_ar_subrogation_recovery_tie,
    "fin-ar-trade-promo-gross-to-net": _c_fin_ar_trade_promo_gross_to_net,
    "fin-ar-ubl-peppol-bis3-audit": _c_fin_ar_ubl_peppol_bis3_audit,
    "fin-fa-1031-like-kind-boot": _c_fin_fa_1031_like_kind_boot,
    "fin-fa-asc360-impairment-test": _c_fin_fa_asc360_impairment_test,
    "fin-fa-asc985-20-sw-royalty-cap": _c_fin_fa_asc985_20_sw_royalty_cap,
    "fin-fa-barcode-physical-recon": _c_fin_fa_barcode_physical_recon,
    "fin-fa-book-tax-dep-m1-sched": _c_fin_fa_book_tax_dep_m1_sched,
    "fin-fa-cip-cap-interest-835": _c_fin_fa_cip_cap_interest_835,
    "fin-fa-disposal-gain-loss-je": _c_fin_fa_disposal_gain_loss_je,
    "fin-fa-group-composite-dep": _c_fin_fa_group_composite_dep,
    "fin-fa-ias16-component-dep": _c_fin_fa_ias16_component_dep,
    "fin-fa-ias16-reval-surplus-oci": _c_fin_fa_ias16_reval_surplus_oci,
    "fin-fa-ias38-rd-dev-cap-6crit": _c_fin_fa_ias38_rd_dev_cap_6crit,
    "fin-fa-idle-vs-held-for-sale": _c_fin_fa_idle_vs_held_for_sale,
    "fin-fa-intangible-asc350-amort": _c_fin_fa_intangible_asc350_amort,
    "fin-fa-leasehold-imp-life-cap": _c_fin_fa_leasehold_imp_life_cap,
    "fin-fa-macrs-gds-ads-schedule": _c_fin_fa_macrs_gds_ads_schedule,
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
