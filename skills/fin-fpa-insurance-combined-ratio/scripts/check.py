#!/usr/bin/env python3
"""Clean-room independent verifier for fin-fpa-insurance-combined-ratio."""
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
  "fin_fpa_store_4wall": "fin-fpa-store-4wall-ebitda-sss",
  "fin_fpa_vendor_roi": "fin-fpa-vendor-consolidation-roi",
  "fin_fpa_zbb_budget": "fin-fpa-zbb-dept-cost-budget",
  "fin_gl_ach_nacha": "fin-gl-ach-nacha-return-rate",
  "fin_gl_asc830_cta": "fin-gl-asc830-cta-translation",
  "insurance_combined_ratio": "fin-fpa-insurance-combined-ratio",
  "liquidity_solvency_suite": "fin-fpa-liquidity-solvency-suite",
  "loaded_payroll_cap_model": "fin-fpa-loaded-payroll-cap-model",
  "make_vs_buy_relevant": "fin-fpa-make-vs-buy-relevant",
  "marketing_mer_ncac_cap": "fin-fpa-marketing-mer-ncac-cap",
  "mc_runway": "fin-fpa-seeded-mc-cash-runway",
  "pharma_gtn": "fin-fpa-pharma-gtn-waterfall",
  "piotroski_fscore": "fin-fpa-piotroski-fscore-9binary",
  "pricing_elasticity": "fin-fpa-pricing-tier-elasticity",
  "pvm_walk": "fin-fpa-pvm-price-volume-mix",
  "revolver_sizing": "fin-fpa-revolver-seasonal-sizing",
  "sales_capacity": "fin-fpa-sales-capacity-hire-plan",
  "solar_irr": "fin-fpa-solar-ppa-project-irr",
  "stepdown": "fin-fpa-shared-services-stepdown",
  "ytd_landing": "fin-fpa-rolling-12m-ytd-landing"
}
REQ_FIELDS = {
  "fin-fpa-insurance-combined-ratio": [
    "gross_ep",
    "ceded_ep",
    "losses",
    "lae",
    "uw_exp"
  ],
  "fin-fpa-liquidity-solvency-suite": [
    "ca",
    "inv",
    "cash",
    "cl",
    "debt",
    "equity",
    "ebitda",
    "interest"
  ],
  "fin-fpa-loaded-payroll-cap-model": [
    "sal",
    "start",
    "end",
    "pfi",
    "fcap",
    "pfu",
    "fucap",
    "mbp",
    "med"
  ],
  "fin-fpa-make-vs-buy-relevant": [
    "ivar",
    "afixed",
    "sunk",
    "vol",
    "sprice",
    "tooling"
  ],
  "fin-fpa-marketing-mer-ncac-cap": [
    "ad_spend",
    "total_rev",
    "new_rev",
    "new_cust",
    "gm_bp"
  ],
  "fin-fpa-pharma-gtn-waterfall": [
    "gross_wac",
    "medicaid_rebate",
    "rebate_340b",
    "pbm_rebate",
    "copay_assistance",
    "wholesaler_fees"
  ],
  "fin-fpa-piotroski-fscore-9binary": [
    "ni1",
    "ni0",
    "ta1",
    "ta0",
    "cfo1",
    "ltd1",
    "ltd0",
    "ca1",
    "ca0",
    "cl1",
    "cl0",
    "sh1",
    "sh0",
    "gp1",
    "gp0",
    "rev1",
    "rev0"
  ],
  "fin-fpa-pricing-tier-elasticity": [
    "subs",
    "price_old",
    "price_new",
    "churn_bps",
    "downgrade_bps",
    "downgrade_price"
  ],
  "fin-fpa-pvm-price-volume-mix": [
    "rows"
  ],
  "fin-fpa-revolver-seasonal-sizing": [
    "nwc_k",
    "min_cash_k"
  ],
  "fin-fpa-rolling-12m-ytd-landing": [
    "closed_m",
    "ytd_actual",
    "open_fc",
    "fy_plan"
  ],
  "fin-fpa-sales-capacity-hire-plan": [
    "target_bk",
    "quota_ae",
    "ramp_m",
    "attrition_bps",
    "existing_aes"
  ],
  "fin-fpa-seeded-mc-cash-runway": [
    "seed",
    "start_cash",
    "burn",
    "growth_bps",
    "vol_bps",
    "paths",
    "horizon"
  ],
  "fin-fpa-shared-services-stepdown": [
    "it_c",
    "hr_c",
    "fac_c",
    "it_hr_bps",
    "it_fac_bps",
    "hr_fac_bps",
    "fac_o1_bps"
  ],
  "fin-fpa-solar-ppa-project-irr": [
    "cap_kw",
    "yield_kwh",
    "ppa_cents",
    "esc_bps",
    "om_cents",
    "capex_cents",
    "itc_bps",
    "basis_bps",
    "tax_bps"
  ],
  "fin-fpa-store-4wall-ebitda-sss": [
    "stores"
  ],
  "fin-fpa-vendor-consolidation-roi": [
    "contracts",
    "bundle_quote_monthly",
    "migration_cost",
    "discount_bps"
  ],
  "fin-fpa-zbb-dept-cost-budget": [
    "as_of",
    "contracts",
    "hires",
    "travel_requested",
    "travel_cap"
  ],
  "fin-gl-ach-nacha-return-rate": [
    "total_debits",
    "returns"
  ],
  "fin-gl-asc830-cta-translation": [
    "assets",
    "liabilities",
    "equity",
    "revenue",
    "expenses",
    "avg_rate",
    "spot_rate"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-fpa-insurance-combined-ratio": [
    "ceded_ep",
    "gross_ep",
    "lae",
    "losses",
    "uw_exp"
  ],
  "fin-fpa-liquidity-solvency-suite": [
    "ca",
    "cash",
    "cl",
    "debt",
    "ebitda",
    "equity",
    "interest",
    "inv"
  ],
  "fin-fpa-loaded-payroll-cap-model": [
    "end",
    "fcap",
    "fucap",
    "mbp",
    "med",
    "pfi",
    "pfu",
    "sal",
    "start"
  ],
  "fin-fpa-make-vs-buy-relevant": [
    "afixed",
    "ivar",
    "sprice",
    "sunk",
    "tooling",
    "vol"
  ],
  "fin-fpa-marketing-mer-ncac-cap": [
    "ad_spend",
    "gm_bp",
    "new_cust",
    "new_rev",
    "total_rev"
  ],
  "fin-fpa-pharma-gtn-waterfall": [
    "copay_assistance",
    "gross_wac",
    "medicaid_rebate",
    "pbm_rebate",
    "rebate_340b",
    "wholesaler_fees"
  ],
  "fin-fpa-piotroski-fscore-9binary": [
    "ca0",
    "ca1",
    "cfo1",
    "cl0",
    "cl1",
    "gp0",
    "gp1",
    "ltd0",
    "ltd1",
    "ni0",
    "ni1",
    "rev0",
    "rev1",
    "sh0",
    "sh1",
    "ta0",
    "ta1"
  ],
  "fin-fpa-pricing-tier-elasticity": [
    "churn_bps",
    "downgrade_bps",
    "downgrade_price",
    "price_new",
    "price_old",
    "subs"
  ],
  "fin-fpa-pvm-price-volume-mix": [
    "rows",
    "rows_csv"
  ],
  "fin-fpa-revolver-seasonal-sizing": [
    "min_cash_k",
    "nwc_k"
  ],
  "fin-fpa-rolling-12m-ytd-landing": [
    "closed_m",
    "fy_plan",
    "open_fc",
    "ytd_actual"
  ],
  "fin-fpa-sales-capacity-hire-plan": [
    "attrition_bps",
    "existing_aes",
    "quota_ae",
    "ramp_m",
    "target_bk"
  ],
  "fin-fpa-seeded-mc-cash-runway": [
    "burn",
    "growth_bps",
    "horizon",
    "paths",
    "seed",
    "start_cash",
    "vol_bps"
  ],
  "fin-fpa-shared-services-stepdown": [
    "fac_c",
    "fac_o1_bps",
    "hr_c",
    "hr_fac_bps",
    "it_c",
    "it_fac_bps",
    "it_hr_bps"
  ],
  "fin-fpa-solar-ppa-project-irr": [
    "basis_bps",
    "cap_kw",
    "capex_cents",
    "esc_bps",
    "itc_bps",
    "om_cents",
    "ppa_cents",
    "tax_bps",
    "yield_kwh"
  ],
  "fin-fpa-store-4wall-ebitda-sss": [
    "stores"
  ],
  "fin-fpa-vendor-consolidation-roi": [
    "bundle_quote_monthly",
    "contracts",
    "discount_bps",
    "migration_cost"
  ],
  "fin-fpa-zbb-dept-cost-budget": [
    "as_of",
    "contracts",
    "hires",
    "travel_cap",
    "travel_requested"
  ],
  "fin-gl-ach-nacha-return-rate": [
    "returns",
    "total_debits"
  ],
  "fin-gl-asc830-cta-translation": [
    "assets",
    "avg_rate",
    "equity",
    "expenses",
    "liabilities",
    "revenue",
    "spot_rate"
  ]
}.items()}
CSV_MODES = {
  "fin-fpa-pvm-price-volume-mix": [
    "rows",
    "rows_csv"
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


def _c_fin_fpa_insurance_combined_ratio(tid, d, u):
    req = ("gross_ep", "ceded_ep", "losses", "lae", "uw_exp")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    for k in d:
        if not isinstance(k, str):
            return u.inv(tid, "bad_key")
        if k not in req:
            return u.inv(tid, "unknown_field")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    g = u.int_in(d["gross_ep"], 0, 10 ** 15)
    c = u.int_in(d["ceded_ep"], 0, 10 ** 15)
    lo = u.int_in(d["losses"], 0, 10 ** 15)
    la = u.int_in(d["lae"], 0, 10 ** 15)
    ex = u.int_in(d["uw_exp"], 0, 10 ** 15)
    if None in (g, c, lo, la, ex):
        return u.inv(tid, "bad_int")
    nep = g - c
    if nep <= 0:
        return u.inv(tid, "nonpositive_net_earned")
    lrp = u.div_he(lo * 10000, nep)
    lap = u.div_he(la * 10000, nep)
    erp = u.div_he(ex * 10000, nep)
    tot = lo + la + ex
    crp = u.div_he(tot * 10000, nep)
    return {"task_id": tid, "status": "valid", "net_earned_premium": nep,
            "loss_ratio_bp": lrp, "lae_ratio_bp": lap, "expense_ratio_bp": erp,
            "combined_ratio_bp": crp, "underwriting_profit": nep - tot}

def _c_fin_fpa_liquidity_solvency_suite(tid, d, u):
    req = ("ca", "inv", "cash", "cl", "debt", "equity", "ebitda", "interest")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    for k in d:
        if not isinstance(k, str):
            return u.inv(tid, "bad_key")
        if k not in req:
            return u.inv(tid, "unknown_field")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    g = {}
    for k in req:
        x = u.int_in(d[k], 0, 10 ** 15)
        if x is None:
            return u.inv(tid, "bad_int")
        g[k] = x
    if min(g["cl"], g["equity"], g["ebitda"], g["interest"]) <= 0:
        return u.inv(tid, "nonpositive_denominator")
    qn = g["ca"] - g["inv"]
    nd = g["debt"] - g["cash"]
    qbp = u.div_he(qn * 10000, g["cl"]) if qn >= 0 else -u.div_he(-qn * 10000, g["cl"])
    ndbp = u.div_he(nd * 10000, g["ebitda"]) if nd >= 0 else -u.div_he(-nd * 10000, g["ebitda"])
    out = {"task_id": tid, "status": "valid"}
    out["current_ratio_bp"] = u.div_he(g["ca"] * 10000, g["cl"])
    out["quick_ratio_bp"] = qbp
    out["cash_ratio_bp"] = u.div_he(g["cash"] * 10000, g["cl"])
    out["debt_to_equity_bp"] = u.div_he(g["debt"] * 10000, g["equity"])
    out["net_debt"] = nd
    out["net_debt_to_ebitda_bp"] = ndbp
    out["times_interest_earned_bp"] = u.div_he(g["ebitda"] * 10000, g["interest"])
    return out

def _c_fin_fpa_loaded_payroll_cap_model(tid, d, u):
    req = ("sal", "start", "end", "pfi", "fcap", "pfu", "fucap", "mbp", "med")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    for k in d:
        if not isinstance(k, str):
            return u.inv(tid, "bad_key")
        if k not in req:
            return u.inv(tid, "unknown_field")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    g = {}
    for k in req:
        if k in ("start", "end"):
            continue
        g[k] = u.int_in(d[k], 0, 10000 if k == "mbp" else 10 ** 15)
        if g[k] is None:
            return u.inv(tid, "bad_int")
    sd = u.parse_date(d["start"])
    ed = u.parse_date(d["end"])
    if sd is None or ed is None:
        return u.inv(tid, "bad_date")
    if ed < sd:
        return u.inv(tid, "bad_date_range")
    months = (ed.year - sd.year) * 12 + (ed.month - sd.month) + 1
    if months > 120:
        return u.inv(tid, "range_too_long")
    co, cf = g["pfi"], g["pfu"]
    gross = oas = futa = mat = medtot = 0
    ocap = fcap_m = 0
    yy, mm = sd.year, sd.month
    for i in range(1, months + 1):
        mpay = u.div_he(g["sal"], 12)
        po = g["fcap"] - co
        pf = g["fucap"] - cf
        txo = max(0, min(mpay, po))
        txf = max(0, min(mpay, pf))
        co += mpay
        cf += mpay
        oas += u.div_he(txo * 620, 10000)
        futa += u.div_he(txf * 600, 10000)
        mat += u.div_he(mpay * g["mbp"], 10000)
        gross += mpay
        medtot += g["med"]
        if ocap == 0 and co >= g["fcap"]:
            ocap = i
        if fcap_m == 0 and cf >= g["fucap"]:
            fcap_m = i
        mm += 1
        if mm == 13:
            mm = 1
            yy += 1
            co = 0
            cf = 0
    return {"task_id": tid, "status": "valid", "months": months,
            "gross_cents": gross, "oasdi_cents": oas, "futa_cents": futa,
            "match_cents": mat, "medical_cents": medtot,
            "total_cost_cents": gross + oas + futa + mat + medtot,
            "oasdi_cap_month": ocap, "futa_cap_month": fcap_m}

def _c_fin_fpa_make_vs_buy_relevant(tid, d, u):
    req = ("ivar", "afixed", "sunk", "vol", "sprice", "tooling")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    for k in d:
        if not isinstance(k, str):
            return u.inv(tid, "bad_key")
        if k not in req:
            return u.inv(tid, "unknown_field")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    g = {}
    for k in req:
        x = u.int_in(d[k], 0, 10 ** 15)
        if x is None:
            return u.inv(tid, "bad_int")
        g[k] = x
    if g["sprice"] <= g["ivar"]:
        return u.inv(tid, "no_positive_crossover")
    mc = g["ivar"] * g["vol"] + g["afixed"]
    bc = g["sprice"] * g["vol"] + g["tooling"]
    nu = g["afixed"] - g["tooling"]
    de = g["sprice"] - g["ivar"]
    cv = u.div_he(nu, de) if nu >= 0 else -u.div_he(-nu, de)
    return {"task_id": tid, "status": "valid", "make_cost": mc, "buy_cost": bc,
            "savings": bc - mc, "crossover_units": cv,
            "make_cheaper": mc <= bc, "sunk_excluded": g["sunk"]}

def _c_fin_fpa_marketing_mer_ncac_cap(tid, d, u):
    req = ("ad_spend", "total_rev", "new_rev", "new_cust", "gm_bp")
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    for k in d:
        if not isinstance(k, str):
            return u.inv(tid, "bad_key")
        if k not in req:
            return u.inv(tid, "unknown_field")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    g = {}
    for k in req:
        x = u.int_in(d[k], 0, 10000 if k == "gm_bp" else 10 ** 15)
        if x is None:
            return u.inv(tid, "bad_int")
        g[k] = x
    if g["ad_spend"] <= 0 or g["new_cust"] <= 0:
        return u.inv(tid, "nonpositive_denominator")
    contrib = u.div_he(g["new_rev"] * g["gm_bp"], 10000)
    return {"task_id": tid, "status": "valid",
            "mer_bp": u.div_he(g["total_rev"] * 10000, g["ad_spend"]),
            "ncac_cents": u.div_he(g["ad_spend"], g["new_cust"]),
            "new_customer_gm_cents": contrib,
            "breakeven_cap_cents": contrib,
            "per_new_customer_cap_cents": u.div_he(contrib, g["new_cust"]),
            "headroom_cents": contrib - g["ad_spend"],
            "first_order_ok": g["ad_spend"] <= contrib}

def _c_fin_fpa_pharma_gtn_waterfall(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    names = (
        "gross_wac", "medicaid_rebate", "rebate_340b",
        "pbm_rebate", "copay_assistance", "wholesaler_fees",
    )
    missing = [n for n in names if d.get(n) is None]
    if missing:
        return u.need(tid, missing)
    gross = u.int_in(d.get("gross_wac"), 0, 10**12)
    med = u.int_in(d.get("medicaid_rebate"), 0, 10**12)
    r340 = u.int_in(d.get("rebate_340b"), 0, 10**12)
    pbm = u.int_in(d.get("pbm_rebate"), 0, 10**12)
    copay = u.int_in(d.get("copay_assistance"), 0, 10**12)
    whole = u.int_in(d.get("wholesaler_fees"), 0, 10**12)
    if gross is None or med is None or r340 is None or pbm is None or copay is None or whole is None:
        return u.inv(tid, "bad_input")
    total = med + r340 + pbm + copay + whole
    if total > gross:
        return u.inv(tid, "bad_input")
    return {
        "task_id": tid,
        "status": "valid",
        "gross_wac": gross,
        "total_deductions": total,
        "net_revenue": gross - total,
    }

def _c_fin_fpa_piotroski_fscore_9binary(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = (
        "ni1", "ni0", "ta1", "ta0", "cfo1", "ltd1", "ltd0",
        "ca1", "ca0", "cl1", "cl0", "sh1", "sh0", "gp1", "gp0", "rev1", "rev0",
    )
    missing = [f for f in req if f not in d or d.get(f) is None]
    if missing:
        return u.need(tid, missing)
    vals = {}
    for f in req:
        if f in ("ni1", "ni0", "cfo1", "gp1", "gp0"):
            r = (-10**12, 10**12)
        elif f in ("ltd1", "ltd0", "ca1", "ca0"):
            r = (0, 10**12)
        else:
            r = (1, 10**12)
        v = u.int_in(d.get(f), r[0], r[1])
        if v is None:
            return u.inv(tid, "bad_input")
        vals[f] = v
    ni1 = vals["ni1"]
    ni0 = vals["ni0"]
    ta1 = vals["ta1"]
    ta0 = vals["ta0"]
    cfo1 = vals["cfo1"]
    ltd1 = vals["ltd1"]
    ltd0 = vals["ltd0"]
    ca1 = vals["ca1"]
    ca0 = vals["ca0"]
    cl1 = vals["cl1"]
    cl0 = vals["cl0"]
    sh1 = vals["sh1"]
    sh0 = vals["sh0"]
    gp1 = vals["gp1"]
    gp0 = vals["gp0"]
    rev1 = vals["rev1"]
    rev0 = vals["rev0"]
    signals = {
        "roa_positive": bool(ni1 > 0),
        "cfo_positive": bool(cfo1 > 0),
        "roa_delta": bool(ni1 * ta0 > ni0 * ta1),
        "accruals": bool(cfo1 > ni1),
        "leverage_delta": bool(ltd1 * ta0 < ltd0 * ta1),
        "current_ratio_delta": bool(ca1 * cl0 > ca0 * cl1),
        "no_dilution": bool(sh1 <= sh0),
        "gross_margin_delta": bool(gp1 * rev0 > gp0 * rev1),
        "turnover_delta": bool(rev1 * ta0 > rev0 * ta1),
    }
    score = sum(1 for v in signals.values() if v)
    return {"task_id": tid, "status": "valid", "f_score": score, "tests": signals}

def _c_fin_fpa_pricing_tier_elasticity(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = (
        "subs", "price_old", "price_new",
        "churn_bps", "downgrade_bps", "downgrade_price",
    )
    missing = [f for f in req if f not in d or d.get(f) is None]
    if missing:
        return u.need(tid, missing)
    subs = u.int_in(d.get("subs"), 1, 10**9)
    p_old = u.int_in(d.get("price_old"), 0, 10**12)
    p_new = u.int_in(d.get("price_new"), 0, 10**12)
    churn = u.int_in(d.get("churn_bps"), 0, 10000)
    down = u.int_in(d.get("downgrade_bps"), 0, 10000)
    dprice = u.int_in(d.get("downgrade_price"), 0, 10**12)
    if (subs is None or p_old is None or p_new is None or
            churn is None or down is None or dprice is None):
        return u.inv(tid, "bad_input")
    old_arr = subs * p_old
    retained = subs - u.div_he(subs * churn, 10000)
    downgraded = u.div_he(retained * down, 10000)
    stable = retained - downgraded
    new_arr = stable * p_new + downgraded * dprice
    tol = 0
    low = 0
    high = 10000
    while low <= high:
        mid = (low + high) // 2
        r = subs - u.div_he(subs * mid, 10000)
        dg = u.div_he(r * down, 10000)
        st = r - dg
        trial = st * p_new + dg * dprice
        if trial >= old_arr:
            tol = mid
            low = mid + 1
        else:
            high = mid - 1
    return {
        "task_id": tid,
        "status": "valid",
        "retained_subs": retained,
        "downgraded_subs": downgraded,
        "stable_subs": stable,
        "current_arr": old_arr,
        "projected_arr": new_arr,
        "net_arr_delta": new_arr - old_arr,
        "breakeven_churn_bps": tol,
    }

def _c_fin_fpa_pvm_price_volume_mix(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    rows = []
    csv_val = d.get("rows_csv")
    if csv_val is not None:
        if not isinstance(csv_val, str):
            return u.inv(tid, "bad_input")
        parsed = u.parse_csv(csv_val, ("sku", "u0", "p0", "u1", "p1"), max_rows=50)
        if not parsed:
            return u.inv(tid, "bad_input")
        for row in parsed:
            if not isinstance(row, list) or len(row) != 5:
                return u.inv(tid, "bad_input")
            sku = u.str_id(row[0], 40)
            u0 = u.csv_int(row[1], 0, 10**9)
            p0 = u.csv_int(row[2], 0, 10**12)
            u1 = u.csv_int(row[3], 0, 10**9)
            p1 = u.csv_int(row[4], 0, 10**12)
            if sku is None or u0 is None or p0 is None or u1 is None or p1 is None:
                return u.inv(tid, "bad_input")
            rows.append((sku, u0, p0, u1, p1))
    else:
        raw = d.get("rows")
        if raw is None:
            return u.need(tid, ["rows"])
        if not isinstance(raw, list) or not raw or len(raw) > 50:
            return u.inv(tid, "bad_input")
        for row in raw:
            if isinstance(row, list):
                if len(row) != 5:
                    return u.inv(tid, "bad_input")
                vals = row
            elif isinstance(row, dict):
                vals = [row.get("sku"), row.get("u0"), row.get("p0"), row.get("u1"), row.get("p1")]
            else:
                return u.inv(tid, "bad_input")
            sku = u.str_id(vals[0], 40)
            u0 = u.int_in(vals[1], 0, 10**9)
            p0 = u.int_in(vals[2], 0, 10**12)
            u1 = u.int_in(vals[3], 0, 10**9)
            p1 = u.int_in(vals[4], 0, 10**12)
            if sku is None or u0 is None or p0 is None or u1 is None or p1 is None:
                return u.inv(tid, "bad_input")
            rows.append((sku, u0, p0, u1, p1))
    seen = set()
    for r in rows:
        if r[0] in seen:
            return u.inv(tid, "bad_input")
        seen.add(r[0])
    r0 = 0
    r1 = 0
    tot0 = 0
    tot1 = 0
    q = 0
    for sku, u0, p0, u1, p1 in rows:
        r0 += u0 * p0
        r1 += u1 * p1
        tot0 += u0
        tot1 += u1
        q += u1 * p0
    if tot0 <= 0 or tot1 <= 0:
        return u.inv(tid, "bad_input")
    u1p0 = u.div_he(tot1 * r0, tot0)
    vol = u1p0 - r0
    mix = q - u1p0
    price = r1 - q
    delta = r1 - r0
    return {
        "task_id": tid,
        "status": "valid",
        "prior_revenue": r0,
        "current_revenue": r1,
        "revenue_delta": delta,
        "volume_effect": vol,
        "price_effect": price,
        "mix_effect": mix,
        "identity_holds": vol + price + mix == delta,
    }

def _c_fin_fpa_revolver_seasonal_sizing(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_input")
    req = ("nwc_k", "min_cash_k")
    missing = [f for f in req if f not in d or d.get(f) is None]
    if missing:
        return u.need(tid, missing)
    nwc_raw = d.get("nwc_k")
    if not isinstance(nwc_raw, list) or len(nwc_raw) != 24:
        return u.inv(tid, "bad_input")
    vals = []
    for v in nwc_raw:
        iv = u.int_in(v, -10**12, 10**12)
        if iv is None:
            return u.inv(tid, "bad_input")
        vals.append(iv)
    cash = u.int_in(d.get("min_cash_k"), 0, 10**12)
    if cash is None:
        return u.inv(tid, "bad_input")
    peak = max(vals)
    trough = min(vals)
    swing = peak - trough
    return {
        "task_id": tid,
        "status": "valid",
        "months": 24,
        "peak_nwc": peak,
        "trough_nwc": trough,
        "seasonal_swing": swing,
        "min_cash_cushion": cash,
        "facility_size": swing + cash,
    }

def _c_fin_fpa_rolling_12m_ytd_landing(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("closed_m", "ytd_actual", "open_fc", "fy_plan")
    miss = [f for f in req if f not in d or d[f] is None]
    if miss:
        return u.need(tid, miss)
    cm = u.int_in(d["closed_m"], 0, 12)
    if cm is None:
        return u.inv(tid, "bad_closed_m")
    ya = u.int_in(d["ytd_actual"], -100000000000000, 100000000000000)
    if ya is None:
        return u.inv(tid, "bad_ytd_actual")
    of = u.int_in(d["open_fc"], -100000000000000, 100000000000000)
    if of is None:
        return u.inv(tid, "bad_open_fc")
    fp = u.int_in(d["fy_plan"], 1, 100000000000000)
    if fp is None:
        return u.inv(tid, "bad_fy_plan")
    rem = 12 - cm
    fc = ya + rem * of
    var = fc - fp
    bps = u.div_he(var * 10000, fp)
    return {"task_id": tid, "status": "valid", "remaining_months": rem, "fy_forecast": fc, "variance": var, "variance_bps": bps}

def _c_fin_fpa_sales_capacity_hire_plan(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("target_bk", "quota_ae", "ramp_m", "attrition_bps", "existing_aes")
    miss = [f for f in req if f not in d or d[f] is None]
    if miss:
        return u.need(tid, miss)
    tb = u.int_in(d["target_bk"], 0, 1000000000000)
    if tb is None:
        return u.inv(tid, "bad_target_bk")
    qa = u.int_in(d["quota_ae"], 1, 1000000000000)
    if qa is None:
        return u.inv(tid, "bad_quota_ae")
    rm = u.int_in(d["ramp_m"], 1, 6)
    if rm is None:
        return u.inv(tid, "bad_ramp_m")
    at = u.int_in(d["attrition_bps"], 0, 10000)
    if at is None:
        return u.inv(tid, "bad_attrition_bps")
    ex = u.int_in(d["existing_aes"], 0, 1000000)
    if ex is None:
        return u.inv(tid, "bad_existing_aes")
    units = (tb + qa - 1) // qa
    net = units - ex
    if net < 0:
        net = 0
    ret = 10000 - at
    if net > 0 and ret <= 0:
        return u.inv(tid, "attrition_blocks_capacity")
    gross = 0 if net == 0 else (net * 10000 + ret - 1) // ret
    ramped = (gross * 2 * rm + rm) // (rm + 1)
    monthly = (ramped + 2) // 3
    return {"task_id": tid, "status": "valid", "required_units": units, "net_new_units": net, "gross_hires": gross, "ramped_hires": ramped, "monthly_hires": monthly}

def _c_fin_fpa_seeded_mc_cash_runway(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("seed", "start_cash", "burn", "growth_bps", "vol_bps", "paths", "horizon")
    miss = [f for f in req if f not in d or d[f] is None]
    if miss:
        return u.need(tid, miss)
    seed = u.int_in(d["seed"], 0, 9223372036854775807)
    if seed is None:
        return u.inv(tid, "bad_seed")
    cash0 = u.int_in(d["start_cash"], 0, 1000000000000000)
    if cash0 is None:
        return u.inv(tid, "bad_start_cash")
    burn = u.int_in(d["burn"], 1, 1000000000000000)
    if burn is None:
        return u.inv(tid, "bad_burn")
    gm = u.int_in(d["growth_bps"], -10000, 10000)
    if gm is None:
        return u.inv(tid, "bad_growth_bps")
    vol = u.int_in(d["vol_bps"], 0, 10000)
    if vol is None:
        return u.inv(tid, "bad_vol_bps")
    paths = u.int_in(d["paths"], 1, 100)
    if paths is None:
        return u.inv(tid, "bad_paths")
    horizon = u.int_in(d["horizon"], 1, 60)
    if horizon is None:
        return u.inv(tid, "bad_horizon")
    mask = (1 << 64) - 1
    a = 6364136223846793005
    c = 1442695040888963407
    inc = 2685821657736338717
    arr = []
    depleted = 0
    for p in range(paths):
        x = (seed + (p + 1) * inc) & mask
        cash = cash0
        b = burn
        runway = horizon
        dep = False
        for m in range(1, horizon + 1):
            s = 0
            for _ in range(12):
                x = (x * a + c) & mask
                s += (x >> 33) % 1001
            z = s - 6000
            g = gm + u.div_he(z * vol, 1000)
            cash -= b
            if cash <= 0:
                runway = m
                dep = True
                break
            b = u.div_he(b * (10000 + g), 10000)
            if b < 1:
                b = 1
        if dep:
            depleted += 1
        arr.append(runway)
    arr.sort()
    n = paths
    i10 = (10 * n + 99) // 100 - 1
    i50 = (50 * n + 99) // 100 - 1
    i90 = (90 * n + 99) // 100 - 1
    if i10 < 0:
        i10 = 0
    if i50 < 0:
        i50 = 0
    if i90 < 0:
        i90 = 0
    if i10 >= n:
        i10 = n - 1
    if i50 >= n:
        i50 = n - 1
    if i90 >= n:
        i90 = n - 1
    zero = u.div_he(depleted * 10000, paths)
    return {"task_id": tid, "status": "valid", "p10": arr[i10], "p50": arr[i50], "p90": arr[i90], "zero_prob_bps": zero, "depleted_paths": depleted}

def _c_fin_fpa_shared_services_stepdown(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("it_c", "hr_c", "fac_c", "it_hr_bps", "it_fac_bps", "hr_fac_bps", "fac_o1_bps")
    miss = [f for f in req if f not in d or d[f] is None]
    if miss:
        return u.need(tid, miss)
    itc = u.int_in(d["it_c"], 0, 100000000000000)
    if itc is None:
        return u.inv(tid, "bad_it_c")
    hrc = u.int_in(d["hr_c"], 0, 100000000000000)
    if hrc is None:
        return u.inv(tid, "bad_hr_c")
    fac = u.int_in(d["fac_c"], 0, 100000000000000)
    if fac is None:
        return u.inv(tid, "bad_fac_c")
    ih = u.int_in(d["it_hr_bps"], 0, 10000)
    if ih is None:
        return u.inv(tid, "bad_it_hr_bps")
    iff = u.int_in(d["it_fac_bps"], 0, 10000)
    if iff is None:
        return u.inv(tid, "bad_it_fac_bps")
    hf = u.int_in(d["hr_fac_bps"], 0, 10000)
    if hf is None:
        return u.inv(tid, "bad_hr_fac_bps")
    fo = u.int_in(d["fac_o1_bps"], 0, 10000)
    if fo is None:
        return u.inv(tid, "bad_fac_o1_bps")
    if ih + iff > 10000:
        return u.inv(tid, "bad_it_split")
    it_hr = u.div_he(itc * ih, 10000)
    it_fac = u.div_he(itc * iff, 10000)
    it_ops = itc - it_hr - it_fac
    hr_total = hrc + it_hr
    hr_fac = u.div_he(hr_total * hf, 10000)
    hr_ops = hr_total - hr_fac
    fac_total = fac + it_fac + hr_fac
    fac_o1 = u.div_he(fac_total * fo, 10000)
    fac_o2 = fac_total - fac_o1
    ops1 = it_ops + hr_ops + fac_o1
    ops2 = fac_o2
    total = itc + hrc + fac
    return {"task_id": tid, "status": "valid", "it_to_hr": it_hr, "it_to_fac": it_fac, "it_to_ops": it_ops, "hr_to_fac": hr_fac, "hr_to_ops": hr_ops, "fac_to_o1": fac_o1, "fac_to_o2": fac_o2, "ops1_total": ops1, "ops2_total": ops2, "total_allocated": ops1 + ops2, "total_overhead": total}

def _c_fin_fpa_solar_ppa_project_irr(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("cap_kw", "yield_kwh", "ppa_cents", "esc_bps", "om_cents", "capex_cents", "itc_bps", "basis_bps", "tax_bps")
    miss = [f for f in req if f not in d or d[f] is None]
    if miss:
        return u.need(tid, miss)
    cap = u.int_in(d["cap_kw"], 1, 1000000000)
    if cap is None:
        return u.inv(tid, "bad_cap_kw")
    yk = u.int_in(d["yield_kwh"], 1, 1000000)
    if yk is None:
        return u.inv(tid, "bad_yield_kwh")
    ppa = u.int_in(d["ppa_cents"], 1, 1000000)
    if ppa is None:
        return u.inv(tid, "bad_ppa_cents")
    esc = u.int_in(d["esc_bps"], 0, 2000)
    if esc is None:
        return u.inv(tid, "bad_esc_bps")
    om = u.int_in(d["om_cents"], 0, 100000000000000)
    if om is None:
        return u.inv(tid, "bad_om_cents")
    capex = u.int_in(d["capex_cents"], 1, 100000000000000)
    if capex is None:
        return u.inv(tid, "bad_capex_cents")
    itc_bps = u.int_in(d["itc_bps"], 0, 10000)
    if itc_bps is None:
        return u.inv(tid, "bad_itc_bps")
    basis_bps = u.int_in(d["basis_bps"], 0, 10000)
    if basis_bps is None:
        return u.inv(tid, "bad_basis_bps")
    tax_bps = u.int_in(d["tax_bps"], 0, 10000)
    if tax_bps is None:
        return u.inv(tid, "bad_tax_bps")
    itc = u.div_he(capex * itc_bps, 10000)
    basis = u.div_he(capex * basis_bps, 10000)
    macrs = (2000, 3200, 1920, 1152, 1152, 576)
    annual = cap * yk
    price = ppa
    cf = [-capex]
    total_kwh = 0
    total_rev = 0
    total_tax = 0
    p_num = price
    p_den = 1
    for t in range(1, 26):
        prod = u.div_he(annual * (10000 - 50 * (t - 1)), 10000)
        rev = u.div_he(prod * p_num, p_den)
        total_kwh += prod
        total_rev += rev
        dep = u.div_he(basis * (macrs[t - 1] if t <= 6 else 0), 10000)
        taxable = rev - om - dep
        tax = u.div_he(taxable * tax_bps, 10000) if taxable > 0 else 0
        total_tax += tax
        net = rev - om - tax
        if t == 1:
            net += itc
        cf.append(net)
        p_num *= 10000 + esc
        p_den *= 10000
    def npv(r):
        tot = 0
        for t in range(26):
            tot += cf[t] * pow(10000, t) * pow(10000 + r, 25 - t)
        return tot
    lo = -9900
    hi = 50000
    if npv(lo) < 0:
        irr = lo
    elif npv(hi) >= 0:
        irr = hi
    else:
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if npv(mid) >= 0:
                lo = mid
            else:
                hi = mid
        irr = lo
    return {"task_id": tid, "status": "valid", "irr_bps": irr, "total_kwh": total_kwh, "total_revenue_cents": total_rev, "total_tax_cents": total_tax, "itc_cents": itc, "basis_cents": basis, "operating_cf_cents": sum(cf[1:])}

def _c_fin_fpa_store_4wall_ebitda_sss(tid, d, u):
    if not isinstance(d, dict): return u.inv(tid, "bad_input")
    if d.get("stores") is None: return u.need(tid, ["stores"])
    rows = d["stores"]
    if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 200: return u.inv(tid, "bad_input")
    fields = ("months_open", "sales", "prior_sales", "cogs", "labor", "rent", "promo")
    ebitda = cur = pri = mature = 0
    for row in rows:
        if not isinstance(row, dict): return u.inv(tid, "bad_input")
        parsed = {}
        for name in fields:
            if row.get(name) is None: return u.inv(tid, "bad_input")
            val = u.int_in(row[name], 0, 10**12)
            if val is None: return u.inv(tid, "bad_input")
            parsed[name] = val
        ebitda += parsed["sales"] - (parsed["cogs"] + parsed["labor"] + parsed["rent"] + parsed["promo"])
        if parsed["months_open"] > 12:
            mature += 1; cur += parsed["sales"]; pri += parsed["prior_sales"]
    if mature == 0 or pri <= 0: return u.inv(tid, "bad_input")
    return {"task_id": tid, "status": "valid", "total_4wall_ebitda_cents": ebitda, "comp_store_count": mature, "sss_growth_bps": u.div_he((cur - pri) * 10000, pri), "comp_sales_cents": cur, "comp_prior_sales_cents": pri}

def _c_fin_fpa_vendor_consolidation_roi(tid, d, u):
    if not isinstance(d, dict): return u.inv(tid, "bad_input")
    missing = [k for k in ("contracts", "bundle_quote_monthly", "migration_cost", "discount_bps") if d.get(k) is None]
    if missing: return u.need(tid, missing)
    contracts = d["contracts"]
    if not isinstance(contracts, list) or len(contracts) == 0 or len(contracts) > 200: return u.inv(tid, "bad_input")
    total = 0; counts = {}
    for c in contracts:
        if not isinstance(c, dict): return u.inv(tid, "bad_input")
        if c.get("vendor") is None or c.get("monthly") is None: return u.inv(tid, "bad_input")
        vendor = u.str_id(c["vendor"]); monthly = u.int_in(c["monthly"], 0, 10**12)
        if vendor is None or monthly is None: return u.inv(tid, "bad_input")
        total += monthly; counts[vendor] = counts.get(vendor, 0) + 1
    quote = u.int_in(d["bundle_quote_monthly"], 0, 10**12)
    migration = u.int_in(d["migration_cost"], 0, 10**12)
    disc = u.int_in(d["discount_bps"], 0, 10000)
    if quote is None or migration is None or disc is None: return u.inv(tid, "bad_input")
    saving = total - quote
    if saving <= 0: return u.inv(tid, "bad_input")
    duplicates = 0
    for k in counts:
        if counts[k] > 1: duplicates += 1
    payback = 0 if migration == 0 else (migration + saving - 1) // saving
    pv_scaled = saving * 10000; npv = -migration
    for _ in range(36):
        pv_scaled = u.div_he(pv_scaled * 10000, 10000 + disc)
        npv += u.div_he(pv_scaled, 10000)
    return {"task_id": tid, "status": "valid", "total_monthly_spend_cents": total, "monthly_savings_cents": saving, "annual_savings_cents": saving * 12, "payback_month": payback, "npv_3yr_cents": npv, "duplicate_vendor_count": duplicates}

def _c_fin_fpa_zbb_dept_cost_budget(tid, d, u):
    if not isinstance(d, dict): return u.inv(tid, "bad_input")
    missing = [k for k in ("as_of", "contracts", "hires", "travel_requested", "travel_cap") if d.get(k) is None]
    if missing: return u.need(tid, missing)
    as_of = u.parse_date(d["as_of"])
    if as_of is None: return u.inv(tid, "bad_input")
    contracts = d["contracts"]
    if not isinstance(contracts, list) or len(contracts) > 200: return u.inv(tid, "bad_input")
    contract_total = 0
    for c in contracts:
        if not isinstance(c, dict): return u.inv(tid, "bad_input")
        for key in ("vendor", "monthly", "start", "end"):
            if c.get(key) is None: return u.inv(tid, "bad_input")
        vendor = u.str_id(c["vendor"]); monthly = u.int_in(c["monthly"], 0, 10**12)
        start = u.parse_date(c["start"]); end = u.parse_date(c["end"])
        if vendor is None or monthly is None or start is None or end is None or end < start: return u.inv(tid, "bad_input")
        if start <= as_of <= end: contract_total += monthly
    hires = d["hires"]
    if not isinstance(hires, list) or len(hires) > 200: return u.inv(tid, "bad_input")
    hire_total = 0
    for h in hires:
        if not isinstance(h, dict): return u.inv(tid, "bad_input")
        for key in ("role", "monthly", "start"):
            if h.get(key) is None: return u.inv(tid, "bad_input")
        role = u.str_id(h["role"]); monthly = u.int_in(h["monthly"], 0, 10**12)
        start = u.parse_date(h["start"])
        if role is None or monthly is None or start is None: return u.inv(tid, "bad_input")
        if start <= as_of: hire_total += monthly
    requested = u.int_in(d["travel_requested"], 0, 10**12)
    cap = u.int_in(d["travel_cap"], 0, 10**12)
    if requested is None or cap is None: return u.inv(tid, "bad_input")
    travel = requested if requested < cap else cap
    return {"task_id": tid, "status": "valid", "contract_cents": contract_total, "hire_cents": hire_total, "travel_cents": travel, "total_budget_cents": contract_total + hire_total + travel}

def _c_fin_gl_ach_nacha_return_rate(tid, d, u):
    if not isinstance(d, dict): return u.inv(tid, "bad_input")
    missing = [k for k in ("total_debits", "returns") if d.get(k) is None]
    if missing: return u.need(tid, missing)
    total = u.int_in(d["total_debits"], 1, 10**15)
    if total is None: return u.inv(tid, "bad_input")
    rows = d["returns"]
    if not isinstance(rows, list) or len(rows) > 200: return u.inv(tid, "bad_input")
    unauthorized = administrative = overall = 0
    unauth_codes = ("R05", "R07", "R10", "R11", "R29")
    admin_codes = ("R02", "R03", "R04")
    for row in rows:
        if not isinstance(row, dict): return u.inv(tid, "bad_input")
        if row.get("code") is None or row.get("count") is None: return u.inv(tid, "bad_input")
        code = u.str_id(row["code"]); count = u.int_in(row["count"], 0, 10**15)
        if code is None or count is None: return u.inv(tid, "bad_input")
        overall += count
        if code in unauth_codes: unauthorized += count
        elif code in admin_codes: administrative += count
    return {"task_id": tid, "status": "valid", "unauthorized_returns": unauthorized, "administrative_returns": administrative, "overall_returns": overall, "unauthorized_bps": u.div_he(unauthorized * 10000, total), "administrative_bps": u.div_he(administrative * 10000, total), "overall_bps": u.div_he(overall * 10000, total), "unauthorized_breach": 1 if unauthorized * 10000 > 50 * total else 0, "administrative_breach": 1 if administrative * 10000 > 300 * total else 0, "overall_breach": 1 if overall * 10000 > 1500 * total else 0}

def _c_fin_gl_asc830_cta_translation(tid, d, u):
    if not isinstance(d, dict): return u.inv(tid, "bad_input")
    missing = [k for k in ("assets", "liabilities", "equity", "revenue", "expenses", "avg_rate", "spot_rate") if d.get(k) is None]
    if missing: return u.need(tid, missing)
    assets = u.int_in(d["assets"], 0, 10**15); liabilities = u.int_in(d["liabilities"], 0, 10**15)
    revenue = u.int_in(d["revenue"], 0, 10**15); expenses = u.int_in(d["expenses"], 0, 10**15)
    avg = u.int_in(d["avg_rate"], 1, 10**9); spot = u.int_in(d["spot_rate"], 1, 10**9)
    if assets is None or liabilities is None or revenue is None or expenses is None or avg is None or spot is None: return u.inv(tid, "bad_input")
    equity_items = d["equity"]
    if not isinstance(equity_items, list) or len(equity_items) > 100: return u.inv(tid, "bad_input")
    equity_usd = 0
    for item in equity_items:
        if not isinstance(item, dict): return u.inv(tid, "bad_input")
        if item.get("amount") is None or item.get("rate") is None: return u.inv(tid, "bad_input")
        amount = u.int_in(item["amount"], 0, 10**15); rate = u.int_in(item["rate"], 1, 10**9)
        if amount is None or rate is None: return u.inv(tid, "bad_input")
        equity_usd += u.div_he(amount * rate, 1000000)
    assets_usd = u.div_he(assets * spot, 1000000)
    liabilities_usd = u.div_he(liabilities * spot, 1000000)
    net_income = u.div_he(revenue * avg, 1000000) - u.div_he(expenses * avg, 1000000)
    cta = assets_usd - liabilities_usd - equity_usd - net_income
    return {"task_id": tid, "status": "valid", "assets_usd_cents": assets_usd, "liabilities_usd_cents": liabilities_usd, "equity_usd_cents": equity_usd, "net_income_usd_cents": net_income, "cta_usd_cents": cta, "balance_check_cents": assets_usd - liabilities_usd - equity_usd - net_income - cta}

VERIFIERS = {
    "fin-fpa-insurance-combined-ratio": _c_fin_fpa_insurance_combined_ratio,
    "fin-fpa-liquidity-solvency-suite": _c_fin_fpa_liquidity_solvency_suite,
    "fin-fpa-loaded-payroll-cap-model": _c_fin_fpa_loaded_payroll_cap_model,
    "fin-fpa-make-vs-buy-relevant": _c_fin_fpa_make_vs_buy_relevant,
    "fin-fpa-marketing-mer-ncac-cap": _c_fin_fpa_marketing_mer_ncac_cap,
    "fin-fpa-pharma-gtn-waterfall": _c_fin_fpa_pharma_gtn_waterfall,
    "fin-fpa-piotroski-fscore-9binary": _c_fin_fpa_piotroski_fscore_9binary,
    "fin-fpa-pricing-tier-elasticity": _c_fin_fpa_pricing_tier_elasticity,
    "fin-fpa-pvm-price-volume-mix": _c_fin_fpa_pvm_price_volume_mix,
    "fin-fpa-revolver-seasonal-sizing": _c_fin_fpa_revolver_seasonal_sizing,
    "fin-fpa-rolling-12m-ytd-landing": _c_fin_fpa_rolling_12m_ytd_landing,
    "fin-fpa-sales-capacity-hire-plan": _c_fin_fpa_sales_capacity_hire_plan,
    "fin-fpa-seeded-mc-cash-runway": _c_fin_fpa_seeded_mc_cash_runway,
    "fin-fpa-shared-services-stepdown": _c_fin_fpa_shared_services_stepdown,
    "fin-fpa-solar-ppa-project-irr": _c_fin_fpa_solar_ppa_project_irr,
    "fin-fpa-store-4wall-ebitda-sss": _c_fin_fpa_store_4wall_ebitda_sss,
    "fin-fpa-vendor-consolidation-roi": _c_fin_fpa_vendor_consolidation_roi,
    "fin-fpa-zbb-dept-cost-budget": _c_fin_fpa_zbb_dept_cost_budget,
    "fin-gl-ach-nacha-return-rate": _c_fin_gl_ach_nacha_return_rate,
    "fin-gl-asc830-cta-translation": _c_fin_gl_asc830_cta_translation,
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
