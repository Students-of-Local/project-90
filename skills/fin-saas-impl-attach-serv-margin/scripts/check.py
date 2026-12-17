#!/usr/bin/env python3
"""Clean-room independent verifier for fin-saas-impl-attach-serv-margin."""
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
  "beat_8991": "fin-tax-beat-8991-3pct-test",
  "dst_digital": "fin-tax-dst-digital-services",
  "fdii_8993": "fin-tax-fdii-8993-export-ded",
  "franchise_tx_de": "fin-tax-franchise-tx-de-margin",
  "gilti_8992": "fin-tax-gilti-8992-qbai-250",
  "impl_attach_gm": "fin-saas-impl-attach-serv-margin",
  "km_survival": "fin-saas-kaplan-meier-survival",
  "logo_dollar_churn": "fin-saas-logo-vs-dollar-churn",
  "ltv_cac_payback": "fin-saas-ltv-cac-gm-payback",
  "m1_book_to_tax": "fin-tax-1120-m1-m3-book-to-tax",
  "nrr_grr_cohort": "fin-saas-nrr-grr-trailing-12m",
  "quick_ratio": "fin-saas-quick-ratio-magic-num",
  "ramped_acv": "fin-saas-ramped-acv-vs-arr-gaap",
  "rd_6765_reg_asc": "fin-tax-6765-rd-credit-reg-asc",
  "rep_quota": "fin-saas-rep-quota-accel-payout",
  "rule_of_40": "fin-saas-rule-of-40-bessemer",
  "sec163j_interest_cap": "fin-tax-163j-8990-interest-cap",
  "segment_ndr": "fin-saas-segment-ndr-rollup",
  "treaty_1042s_withhold": "fin-tax-1042s-treaty-withhold",
  "vintage_cohort_ndr": "fin-saas-vintage-cohort-ndr"
}
REQ_FIELDS = {
  "fin-saas-impl-attach-serv-margin": [
    "total_deals",
    "attached_deals",
    "software_acv_cents",
    "onboarding_sow_cents",
    "delivery_cost_cents",
    "delivery_hours_centi"
  ],
  "fin-saas-kaplan-meier-survival": [
    "events_csv"
  ],
  "fin-saas-logo-vs-dollar-churn": [
    "begin_logos",
    "churned_logos",
    "begin_mrr_cents",
    "churned_mrr_cents",
    "expansion_mrr_cents"
  ],
  "fin-saas-ltv-cac-gm-payback": [
    "arpa_cents",
    "gross_margin_bps",
    "monthly_churn_bps",
    "sm_spend_cents",
    "new_customers"
  ],
  "fin-saas-nrr-grr-trailing-12m": [
    "cohort"
  ],
  "fin-saas-quick-ratio-magic-num": [
    "new_arr",
    "exp_arr",
    "cont_arr",
    "churn_arr",
    "sm_spend"
  ],
  "fin-saas-ramped-acv-vs-arr-gaap": [
    "y1_arr",
    "y2_arr",
    "y3_arr"
  ],
  "fin-saas-rep-quota-accel-payout": [
    "quota",
    "closed_acv",
    "spiff",
    "clawback"
  ],
  "fin-saas-rule-of-40-bessemer": [
    "rev_prev",
    "rev_curr",
    "arr_prev",
    "arr_curr",
    "fcf",
    "ebitda"
  ],
  "fin-saas-segment-ndr-rollup": [
    "smb0",
    "mm0",
    "ent0",
    "smb_new",
    "mm_new",
    "ent_new",
    "smb_churn",
    "mm_churn",
    "ent_churn",
    "smb_to_ent",
    "ent_to_smb"
  ],
  "fin-saas-vintage-cohort-ndr": [
    "arr_series_cents"
  ],
  "fin-tax-1042s-treaty-withhold": [
    "gross_cents",
    "income_code",
    "lob_valid",
    "treaty_rate_bps"
  ],
  "fin-tax-1120-m1-m3-book-to-tax": [
    "gaap_pretax_cents",
    "federal_tax_expense_cents",
    "meals_cents",
    "fines_cents",
    "officers_life_cents",
    "dep_book_cents",
    "dep_tax_cents"
  ],
  "fin-tax-163j-8990-interest-cap": [
    "business_interest_income_cents",
    "business_interest_expense_cents",
    "ati_cents",
    "carryforward_in_cents"
  ],
  "fin-tax-6765-rd-credit-reg-asc": [
    "qualified_wages_cents",
    "qualified_supplies_cents",
    "contractor_research_cents",
    "prior_qre_avg_cents"
  ],
  "fin-tax-beat-8991-3pct-test": [
    "avg_gross_receipts",
    "base_erosion_payments",
    "modified_taxable_income"
  ],
  "fin-tax-dst-digital-services": [
    "jurisdiction",
    "global_revenue_eur",
    "in_scope_revenue_eur",
    "local_user_share_bps"
  ],
  "fin-tax-fdii-8993-export-ded": [
    "foreign_derived_gross_income",
    "allocable_cogs_deductions",
    "qbai",
    "taxable_income"
  ],
  "fin-tax-franchise-tx-de-margin": [
    "tx_gross_receipts",
    "tx_cogs",
    "tx_compensation",
    "de_authorized_shares",
    "de_issued_shares",
    "de_total_assets"
  ],
  "fin-tax-gilti-8992-qbai-250": [
    "net_cfc_tested_income",
    "qbai",
    "foreign_taxes_paid"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-saas-impl-attach-serv-margin": [
    "attached_deals",
    "delivery_cost_cents",
    "delivery_hours_centi",
    "onboarding_sow_cents",
    "software_acv_cents",
    "total_deals"
  ],
  "fin-saas-kaplan-meier-survival": [
    "events",
    "events_csv"
  ],
  "fin-saas-logo-vs-dollar-churn": [
    "begin_logos",
    "begin_mrr_cents",
    "churned_logos",
    "churned_mrr_cents",
    "expansion_mrr_cents"
  ],
  "fin-saas-ltv-cac-gm-payback": [
    "arpa_cents",
    "gross_margin_bps",
    "monthly_churn_bps",
    "new_customers",
    "sm_spend_cents"
  ],
  "fin-saas-nrr-grr-trailing-12m": [
    "cohort"
  ],
  "fin-saas-quick-ratio-magic-num": [
    "churn_arr",
    "cont_arr",
    "exp_arr",
    "new_arr",
    "sm_spend"
  ],
  "fin-saas-ramped-acv-vs-arr-gaap": [
    "y1_arr",
    "y2_arr",
    "y3_arr"
  ],
  "fin-saas-rep-quota-accel-payout": [
    "clawback",
    "closed_acv",
    "quota",
    "spiff"
  ],
  "fin-saas-rule-of-40-bessemer": [
    "arr_curr",
    "arr_prev",
    "ebitda",
    "fcf",
    "rev_curr",
    "rev_prev"
  ],
  "fin-saas-segment-ndr-rollup": [
    "ent0",
    "ent_churn",
    "ent_new",
    "ent_to_smb",
    "mm0",
    "mm_churn",
    "mm_new",
    "smb0",
    "smb_churn",
    "smb_new",
    "smb_to_ent"
  ],
  "fin-saas-vintage-cohort-ndr": [
    "arr_series_cents"
  ],
  "fin-tax-1042s-treaty-withhold": [
    "gross_cents",
    "income_code",
    "lob_valid",
    "treaty_rate_bps"
  ],
  "fin-tax-1120-m1-m3-book-to-tax": [
    "dep_book_cents",
    "dep_tax_cents",
    "federal_tax_expense_cents",
    "fines_cents",
    "gaap_pretax_cents",
    "meals_cents",
    "officers_life_cents"
  ],
  "fin-tax-163j-8990-interest-cap": [
    "ati_cents",
    "business_interest_expense_cents",
    "business_interest_income_cents",
    "carryforward_in_cents"
  ],
  "fin-tax-6765-rd-credit-reg-asc": [
    "contractor_research_cents",
    "prior_qre_avg_cents",
    "qualified_supplies_cents",
    "qualified_wages_cents"
  ],
  "fin-tax-beat-8991-3pct-test": [
    "avg_gross_receipts",
    "base_erosion_payments",
    "modified_taxable_income"
  ],
  "fin-tax-dst-digital-services": [
    "global_revenue_eur",
    "in_scope_revenue_eur",
    "jurisdiction",
    "local_user_share_bps"
  ],
  "fin-tax-fdii-8993-export-ded": [
    "allocable_cogs_deductions",
    "foreign_derived_gross_income",
    "qbai",
    "taxable_income"
  ],
  "fin-tax-franchise-tx-de-margin": [
    "de_authorized_shares",
    "de_issued_shares",
    "de_total_assets",
    "tx_cogs",
    "tx_compensation",
    "tx_gross_receipts"
  ],
  "fin-tax-gilti-8992-qbai-250": [
    "foreign_taxes_paid",
    "net_cfc_tested_income",
    "qbai"
  ]
}.items()}
CSV_MODES = {
  "fin-saas-kaplan-meier-survival": [
    "events",
    "events_csv"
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
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _c_fin_saas_impl_attach_serv_margin(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    names = ("delivery_hours_centi", "delivery_cost_cents", "onboarding_sow_cents", "software_acv_cents", "attached_deals", "total_deals")
    missing = []
    for k in names:
        if k not in d or d.get(k) is None or d.get(k) == "":
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    vals = {}
    for k in names:
        if type(d[k]) is not int:
            return u.inv(tid, "type")
    for k in names:
        z = d[k]
        if z < 0 or z > 10 ** 15:
            return u.inv(tid, "range")
        vals[k] = z
    if min(vals["total_deals"], vals["software_acv_cents"], vals["onboarding_sow_cents"], vals["delivery_hours_centi"]) <= 0:
        return u.inv(tid, "zero")
    if vals["attached_deals"] > vals["total_deals"]:
        return u.inv(tid, "range")
    a = u.div_he(vals["attached_deals"] * 10000, vals["total_deals"])
    r = u.div_he(vals["onboarding_sow_cents"] * 100, vals["delivery_hours_centi"])
    g = u.div_he((vals["onboarding_sow_cents"] - vals["delivery_cost_cents"]) * 10000, vals["onboarding_sow_cents"])
    return {"task_id": tid, "status": "valid", "attach_rate_bps": a, "realization_cents_per_hour": r, "services_gm_bps": g}

def _c_fin_saas_kaplan_meier_survival(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    csv_ok = "events_csv" in d and d.get("events_csv") not in (None, "")
    json_ok = "events" in d and d.get("events") not in (None, "")
    if not csv_ok and not json_ok:
        return u.need(tid, ["events_csv"])
    recs = []
    if csv_ok:
        raw = d.get("events_csv")
        if type(raw) is not str:
            return u.inv(tid, "type")
        if len(raw) > 4000:
            return u.inv(tid, "range")
        rows = u.parse_csv(raw, ("months", "churned"))
        if rows is None:
            return u.inv(tid, "bad_csv")
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 2:
                return u.inv(tid, "bad_csv")
            mm = u.csv_int(row[0], 1, 240)
            bb = u.csv_bool(row[1])
            if mm is None or bb is None:
                return u.inv(tid, "bad_csv")
            recs.append((mm, bb))
    else:
        ev = d.get("events")
        if not isinstance(ev, (list, tuple)) or len(ev) == 0 or len(ev) > 500:
            return u.inv(tid, "type")
        for item in ev:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                mt, bt = item[0], item[1]
            elif isinstance(item, dict) and "months" in item and "churned" in item:
                mt, bt = item["months"], item["churned"]
            else:
                return u.inv(tid, "bad_event")
            if type(mt) is not int or mt < 1 or mt > 240 or type(bt) is not bool:
                return u.inv(tid, "bad_event")
            recs.append((mt, bt))
    if not recs:
        return u.inv(tid, "empty")
    uniq = sorted(set(r[0] for r in recs))
    numer, denom = 1, 1
    out = []
    for tt in uniq:
        risk = 0
        evc = 0
        cen = 0
        for mm, bb in recs:
            if mm >= tt:
                risk += 1
            if mm == tt:
                if bb:
                    evc += 1
                else:
                    cen += 1
        if risk <= 0:
            return u.inv(tid, "range")
        if evc > 0:
            numer *= (risk - evc)
            denom *= risk
        out.append([tt, risk, evc, cen, u.div_he(numer * 1000000, denom)])
    return {"task_id": tid, "status": "valid", "table": out, "final_survival_ppm": out[-1][4]}

def _c_fin_saas_logo_vs_dollar_churn(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    keys = ("expansion_mrr_cents", "churned_mrr_cents", "begin_mrr_cents", "churned_logos", "begin_logos")
    absent = []
    for k in keys:
        if k not in d or d.get(k) is None or d.get(k) == "":
            absent.append(k)
    if absent:
        return u.need(tid, absent)
    vals = {}
    for k in keys:
        if type(d[k]) is not int:
            return u.inv(tid, "type")
    for k in keys:
        z = d[k]
        if z < 0 or z > 10 ** 15:
            return u.inv(tid, "range")
        vals[k] = z
    if vals["begin_logos"] <= 0 or vals["begin_mrr_cents"] <= 0:
        return u.inv(tid, "zero")
    if vals["churned_logos"] > vals["begin_logos"] or vals["churned_mrr_cents"] > vals["begin_mrr_cents"]:
        return u.inv(tid, "range")
    b, c = vals["begin_logos"], vals["churned_logos"]
    m = u.div_he(c * 10000, b)
    a = 10000 - u.div_he(((b - c) ** 12) * 10000, b ** 12)
    gr = u.div_he(vals["churned_mrr_cents"] * 10000, vals["begin_mrr_cents"])
    ne = u.div_he((vals["churned_mrr_cents"] - vals["expansion_mrr_cents"]) * 10000, vals["begin_mrr_cents"])
    return {"task_id": tid, "status": "valid", "monthly_logo_churn_bps": m, "annualized_logo_churn_bps": a, "gross_mrr_churn_bps": gr, "net_mrr_churn_bps": ne}

def _c_fin_saas_ltv_cac_gm_payback(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    names = ("new_customers", "sm_spend_cents", "monthly_churn_bps", "gross_margin_bps", "arpa_cents")
    missing = []
    for k in names:
        if k not in d or d.get(k) is None or d.get(k) == "":
            missing.append(k)
    if missing:
        return u.need(tid, missing)
    vals = {}
    for k in names:
        if type(d[k]) is not int:
            return u.inv(tid, "type")
    for k in names:
        z = d[k]
        if z < 0 or z > 10 ** 15:
            return u.inv(tid, "range")
        vals[k] = z
    if vals["gross_margin_bps"] > 10000:
        return u.inv(tid, "range")
    for k in names:
        if vals[k] <= 0:
            return u.inv(tid, "zero")
    ltv = u.div_he(vals["arpa_cents"] * vals["gross_margin_bps"], vals["monthly_churn_bps"])
    cac = u.div_he(vals["sm_spend_cents"], vals["new_customers"])
    ratio = u.div_he(vals["arpa_cents"] * vals["gross_margin_bps"] * vals["new_customers"] * 10, vals["monthly_churn_bps"] * vals["sm_spend_cents"])
    payback = u.div_he(vals["sm_spend_cents"] * 10000 * 10, vals["new_customers"] * vals["arpa_cents"] * vals["gross_margin_bps"])
    return {"task_id": tid, "status": "valid", "gm_ltv_cents": ltv, "cac_cents": cac, "ltv_cac_tenths": ratio, "payback_months_tenths": payback}

def _c_fin_saas_nrr_grr_trailing_12m(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    if "cohort" not in d or d.get("cohort") is None or d.get("cohort") == "":
        return u.need(tid, ["cohort"])
    rows = d.get("cohort")
    if not isinstance(rows, (list, tuple)):
        return u.inv(tid, "type")
    if len(rows) == 0 or len(rows) > 500:
        return u.inv(tid, "range")
    start = 0
    cur = 0
    retained = 0
    n = 0
    for item in rows:
        if isinstance(item, (list, tuple)) and len(item) == 2:
            x, y = item[0], item[1]
        elif isinstance(item, dict) and "t12" in item and "now" in item:
            x, y = item["t12"], item["now"]
        else:
            return u.inv(tid, "range")
        if type(x) is not int or type(y) is not int:
            return u.inv(tid, "type")
        if x < 0 or y < 0 or x > 10 ** 15 or y > 10 ** 15:
            return u.inv(tid, "range")
        if x == 0:
            continue
        n += 1
        start += x
        cur += y
        retained += (y if y < x else x)
    if n == 0 or start <= 0:
        return u.inv(tid, "empty")
    net = u.div_he(cur * 10000, start)
    gross = u.div_he(retained * 10000, start)
    if gross > 10000:
        gross = 10000
    return {"task_id": tid, "status": "valid", "nrr_bps": net, "grr_bps": gross, "t12_arr_cents": start, "current_arr_cents": cur, "retained_arr_cents": retained, "cohort_count": n}

def _c_fin_saas_quick_ratio_magic_num(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_FIELD")
    need = ["new_arr", "exp_arr", "cont_arr", "churn_arr", "sm_spend"]
    absent = []
    for k in need:
        if k not in d or d[k] is None or (isinstance(d[k], str) and len(d[k].strip()) == 0):
            absent.append(k)
    if absent:
        return u.need(tid, absent)
    out = {}
    for k, lo, hi in (("new_arr", 0, 10**15), ("exp_arr", 0, 10**15), ("cont_arr", 0, 10**15), ("churn_arr", 0, 10**15), ("sm_spend", 0, 10**15)):
        v = u.int_in(d[k], lo, hi)
        if v is None:
            return u.inv(tid, "BAD_FIELD")
        out[k] = v
    qn = out["new_arr"] + out["exp_arr"]
    qd = out["cont_arr"] + out["churn_arr"]
    if qn is None or qd == 0 or out["sm_spend"] == 0:
        return u.inv(tid, "ZERO_DENOM")
    net = qn - qd
    return {
        "task_id": tid,
        "status": "valid",
        "quick_num": qn,
        "quick_den": qd,
        "quick_ratio_bps": u.div_he(qn * 10000, qd),
        "net_new_arr": net,
        "magic_number_bps": u.div_he(net * 10000, out["sm_spend"]),
    }

def _c_fin_saas_ramped_acv_vs_arr_gaap(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_FIELD")
    absent = []
    for k in ("y1_arr", "y2_arr", "y3_arr"):
        if k not in d or d[k] is None or (isinstance(d[k], str) and len(d[k].strip()) == 0):
            absent.append(k)
    if absent:
        return u.need(tid, absent)
    a = u.int_in(d["y1_arr"], 0, 10**15)
    b = u.int_in(d["y2_arr"], 0, 10**15)
    c = u.int_in(d["y3_arr"], 0, 10**15)
    if a is None or b is None or c is None:
        return u.inv(tid, "BAD_FIELD")
    total = a + b + c
    return {
        "task_id": tid,
        "status": "valid",
        "tcv_cents": 100 * total,
        "arr_y1_cents": 100 * a,
        "acv_cents": u.div_he(100 * total, 3),
        "gaap_annual_cents": u.div_he(100 * total, 3),
        "gaap_monthly_cents": u.div_he(100 * total, 36),
    }

def _c_fin_saas_rep_quota_accel_payout(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_FIELD")
    absent = []
    for k in ("quota", "closed_acv", "spiff", "clawback"):
        if k not in d or d[k] is None or (isinstance(d[k], str) and len(d[k].strip()) == 0):
            absent.append(k)
    if absent:
        return u.need(tid, absent)
    q = u.int_in(d["quota"], 0, 10**15)
    closed = u.int_in(d["closed_acv"], 0, 10**15)
    spiff = u.int_in(d["spiff"], 0, 10**15)
    claw = u.int_in(d["clawback"], 0, 10**15)
    if q is None or closed is None or spiff is None or claw is None:
        return u.inv(tid, "BAD_FIELD")
    if q == 0:
        return u.inv(tid, "ZERO_DENOM")
    first = min(closed, q)
    c1 = first * 8
    c2 = 0
    if closed > q:
        c2 = min(4 * (closed - q), q) * 3
    c3 = u.div_he(max(0, 4 * closed - 5 * q) * 15, 4)
    comm = c1 + c2 + c3
    payout = comm + 100 * spiff - 100 * claw
    return {
        "task_id": tid,
        "status": "valid",
        "quota": q,
        "closed_acv": closed,
        "attainment_bps": u.div_he(closed * 10000, q),
        "commission_cents": comm,
        "total_payout_cents": payout,
    }

def _c_fin_saas_rule_of_40_bessemer(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_FIELD")
    absent = []
    for k in ("rev_prev", "rev_curr", "arr_prev", "arr_curr", "fcf", "ebitda"):
        if k not in d or d[k] is None or (isinstance(d[k], str) and len(d[k].strip()) == 0):
            absent.append(k)
    if absent:
        return u.need(tid, absent)
    rp = u.int_in(d["rev_prev"], 0, 10**15)
    rc = u.int_in(d["rev_curr"], 0, 10**15)
    ap = u.int_in(d["arr_prev"], 0, 10**15)
    ac = u.int_in(d["arr_curr"], 0, 10**15)
    fcf = u.int_in(d["fcf"], -10**15, 10**15)
    ebitda = u.int_in(d["ebitda"], -10**15, 10**15)
    if rp is None or rc is None or ap is None or ac is None or fcf is None or ebitda is None:
        return u.inv(tid, "BAD_FIELD")
    burn = rc - ebitda
    if rp <= 0 or rc <= 0 or ap <= 0 or burn <= 0:
        return u.inv(tid, "ZERO_DENOM")
    rev_g = u.div_he(10000 * (rc - rp), rp)
    arr_g = u.div_he(10000 * (ac - ap), ap)
    fcf_m = u.div_he(10000 * fcf, rc)
    ebitda_m = u.div_he(10000 * ebitda, rc)
    return {
        "task_id": tid,
        "status": "valid",
        "rev_growth_bps": rev_g,
        "arr_growth_bps": arr_g,
        "fcf_margin_bps": fcf_m,
        "ebitda_margin_bps": ebitda_m,
        "rule40_fcf_bps": rev_g + fcf_m,
        "rule40_ebitda_bps": arr_g + ebitda_m,
        "bessemer_bps": u.div_he(10000 * (ac - ap), burn),
    }

def _c_fin_saas_segment_ndr_rollup(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_FIELD")
    absent = []
    for k in ("smb0", "mm0", "ent0", "smb_new", "mm_new", "ent_new", "smb_churn", "mm_churn", "ent_churn", "smb_to_ent", "ent_to_smb"):
        if k not in d or d[k] is None or (isinstance(d[k], str) and len(d[k].strip()) == 0):
            absent.append(k)
    if absent:
        return u.need(tid, absent)
    out = {}
    for k in ("smb0", "mm0", "ent0", "smb_new", "mm_new", "ent_new", "smb_churn", "mm_churn", "ent_churn", "smb_to_ent", "ent_to_smb"):
        x = u.int_in(d[k], 0, 10**15)
        if x is None:
            return u.inv(tid, "BAD_FIELD")
        out[k] = x
    s0, m0, e0 = out["smb0"], out["mm0"], out["ent0"]
    sn, mn, en = out["smb_new"], out["mm_new"], out["ent_new"]
    sc, mc, ec = out["smb_churn"], out["mm_churn"], out["ent_churn"]
    se, es = out["smb_to_ent"], out["ent_to_smb"]
    smb_end = s0 + sn - sc - se + es
    mm_end = m0 + mn - mc
    ent_end = e0 + en - ec + se - es
    if smb_end < 0 or mm_end < 0 or ent_end < 0:
        return u.inv(tid, "BAD_FIELD")
    t0 = s0 + m0 + e0
    if t0 <= 0:
        return u.inv(tid, "ZERO_DENOM")
    tn = sn + mn + en
    tc = sc + mc + ec
    te = t0 + tn - tc
    summed = smb_end + mm_end + ent_end
    return {
        "task_id": tid,
        "status": "valid",
        "smb_end": smb_end,
        "mm_end": mm_end,
        "ent_end": ent_end,
        "total_start": t0,
        "total_new": tn,
        "total_churn": tc,
        "total_end": te,
        "ndr_bps": u.div_he(10000 * (t0 - tc), t0),
        "migration_net": se - es,
        "sum_ok": summed == te,
    }

def _c_fin_saas_vintage_cohort_ndr(tid, d, u):
    allowed = ("arr_series_cents",)
    if not isinstance(d, dict):
        d = {}
    for k in d:
        if k not in allowed:
            return u.inv(tid, "bad_input")
    missing = [k for k in allowed if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    arr = d["arr_series_cents"]
    if not isinstance(arr, list) or len(arr) != 6:
        return u.inv(tid, "bad_input")
    out = []
    for item in arr:
        n = u.int_in(item, 0, 10**12)
        if n is None:
            return u.inv(tid, "bad_input")
        out.append(n)
    base = out[0]
    if base <= 0:
        return u.inv(tid, "bad_input")
    end = out[5]
    delta = end - base
    yoy = []
    for i in range(5):
        yoy.append(out[i + 1] - out[i])
    return {"task_id": tid, "status": "valid", "y0_arr_cents": base, "y5_arr_cents": end, "net_expansion_cents": delta, "ndr_bps": u.div_he(end * 10000, base), "yoy_deltas_cents": yoy, "acceleration_cents": yoy[-1] - yoy[0]}

def _c_fin_tax_1042s_treaty_withhold(tid, d, u):
    allowed = ("gross_cents", "income_code", "lob_valid", "treaty_rate_bps")
    if not isinstance(d, dict):
        d = {}
    for k in d:
        if k not in allowed:
            return u.inv(tid, "bad_input")
    missing = [k for k in allowed if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    g = u.int_in(d["gross_cents"], 0, 10**12)
    if g is None:
        return u.inv(tid, "bad_input")
    raw = d["income_code"]
    if not isinstance(raw, str):
        return u.inv(tid, "bad_input")
    c = u.str_id(raw, 8)
    if c is None or c not in ("01", "06", "12"):
        return u.inv(tid, "bad_input")
    lob = d["lob_valid"]
    if not isinstance(lob, bool):
        return u.inv(tid, "bad_input")
    r_in = u.int_in(d["treaty_rate_bps"], 0, 3000)
    if r_in is None:
        return u.inv(tid, "bad_input")
    r = r_in if lob else 3000
    wh = u.div_he(g * r, 10000)
    num = 12 if c == "12" else (6 if c == "06" else 1)
    return {"task_id": tid, "status": "valid", "income_code_num": num, "applied_rate_bps": r, "withholding_cents": wh, "net_paid_cents": g - wh}

def _c_fin_tax_1120_m1_m3_book_to_tax(tid, d, u):
    allowed = ("gaap_pretax_cents", "federal_tax_expense_cents", "meals_cents", "fines_cents", "officers_life_cents", "dep_book_cents", "dep_tax_cents")
    if not isinstance(d, dict):
        d = {}
    for k in d:
        if k not in allowed:
            return u.inv(tid, "bad_input")
    missing = [k for k in allowed if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    vals = []
    for k, lo in (("gaap_pretax_cents", -10**12), ("federal_tax_expense_cents", -10**12), ("meals_cents", 0), ("fines_cents", 0), ("officers_life_cents", 0), ("dep_book_cents", 0), ("dep_tax_cents", 0)):
        x = u.int_in(d[k], lo, 10**12)
        if x is None:
            return u.inv(tid, "bad_input")
        vals.append(x)
    gaap, fed, meals, fines, life, db, dt = vals
    perm = u.div_he(meals, 2) + fines + life
    temp = db - dt
    adj = perm + temp
    return {"task_id": tid, "status": "valid", "permanent_addbacks_cents": perm, "temporary_delta_cents": temp, "m1_adjustments_cents": adj, "taxable_income_cents": gaap + adj}

def _c_fin_tax_163j_8990_interest_cap(tid, d, u):
    allowed = ("business_interest_income_cents", "business_interest_expense_cents", "ati_cents", "carryforward_in_cents")
    if not isinstance(d, dict):
        d = {}
    for k in d:
        if k not in allowed:
            return u.inv(tid, "bad_input")
    missing = [k for k in allowed if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    bii = u.int_in(d["business_interest_income_cents"], 0, 10**12)
    bie = u.int_in(d["business_interest_expense_cents"], 0, 10**12)
    ati = u.int_in(d["ati_cents"], 0, 10**12)
    cfi = u.int_in(d["carryforward_in_cents"], 0, 10**12)
    if None in (bii, bie, ati, cfi):
        return u.inv(tid, "bad_input")
    thirty = u.div_he(ati * 30, 100)
    cap = bii + thirty
    ded = bie if bie < cap else cap
    dis = bie - ded
    return {"task_id": tid, "status": "valid", "ati_cap_cents": thirty, "interest_cap_cents": cap, "deductible_current_cents": ded, "disallowed_current_cents": dis, "carryforward_out_cents": cfi + dis, "net_interest_expense_cents": bie - bii}

def _c_fin_tax_6765_rd_credit_reg_asc(tid, d, u):
    allowed = ("qualified_wages_cents", "qualified_supplies_cents", "contractor_research_cents", "prior_qre_avg_cents")
    if not isinstance(d, dict):
        d = {}
    for k in d:
        if k not in allowed:
            return u.inv(tid, "bad_input")
    missing = [k for k in allowed if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    wages = u.int_in(d["qualified_wages_cents"], 0, 10**12)
    supplies = u.int_in(d["qualified_supplies_cents"], 0, 10**12)
    contract = u.int_in(d["contractor_research_cents"], 0, 10**12)
    prior = u.int_in(d["prior_qre_avg_cents"], 0, 10**12)
    if wages is None or supplies is None or contract is None or prior is None:
        return u.inv(tid, "bad_input")
    cq = u.div_he(contract * 65, 100)
    qre = wages + supplies + cq
    reg = u.div_he(qre * 20, 100)
    base = u.div_he(prior * 50, 100)
    asc = u.div_he(max(0, qre - base) * 14, 100)
    return {"task_id": tid, "status": "valid", "qre_cents": qre, "contractor_qre_cents": cq, "regular_credit_cents": reg, "asc_base_cents": base, "asc_credit_cents": asc, "regular_reduced_cents": u.div_he(reg * 79, 100), "asc_reduced_cents": u.div_he(asc * 79, 100)}

def _c_fin_tax_beat_8991_3pct_test(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    fields = ("avg_gross_receipts", "base_erosion_payments", "modified_taxable_income")
    missing = [f for f in fields if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    vals = [u.int_in(d[f], 0, 10**15) for f in fields]
    if any(x is None for x in vals):
        return u.inv(tid, "invalid_value")
    gr, be, mti = vals
    gate = gr >= 500000000
    pct = u.div_he(be * 10000, gr) if gr > 0 else 0
    threshold = gr > 0 and be * 100 >= gr * 3
    applicable = gate and threshold
    beat_tax = u.div_he(mti * 10, 100) if applicable else 0
    return {"task_id": tid, "status": "valid", "gross_receipts_gate_met": gate, "base_erosion_pct_bps": pct, "base_erosion_threshold_met": threshold, "beat_applicable": applicable, "beat_minimum_tax": beat_tax}

def _c_fin_tax_dst_digital_services(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    fields = ("jurisdiction", "global_revenue_eur", "in_scope_revenue_eur", "local_user_share_bps")
    missing = [f for f in fields if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    jur = u.str_id(d["jurisdiction"], cap=8)
    gr = u.int_in(d["global_revenue_eur"], 0, 10**15)
    sr = u.int_in(d["in_scope_revenue_eur"], 0, 10**15)
    sh = u.int_in(d["local_user_share_bps"], 0, 10000)
    if jur not in ("UK", "FR", "IT", "ES") or gr is None or sr is None or sh is None:
        return u.inv(tid, "invalid_value")
    if jur == "UK":
        threshold, rate = 25000000, 200
    elif jur == "FR":
        threshold, rate = 25000000, 300
    elif jur == "IT":
        threshold, rate = 5500000, 300
    else:
        threshold, rate = 3000000, 300
    local_rev = u.div_he(sr * sh, 10000)
    global_gate = gr > 750000000
    local_gate = local_rev > threshold
    applies = global_gate and local_gate
    due = u.div_he(local_rev * rate, 10000) if applies else 0
    return {"task_id": tid, "status": "valid", "local_revenue_eur": local_rev, "global_gate_met": global_gate, "local_threshold_met": local_gate, "dst_applicable": applies, "dst_rate_bps": rate, "dst_due_eur": due}

def _c_fin_tax_fdii_8993_export_ded(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    fields = ("foreign_derived_gross_income", "allocable_cogs_deductions", "qbai", "taxable_income")
    missing = [f for f in fields if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    vals = [u.int_in(d[f], 0, 10**15) for f in fields]
    if any(x is None for x in vals):
        return u.inv(tid, "invalid_value")
    fg, ded, qbai, ti = vals
    fddei = max(0, fg - ded)
    qbai_return = u.div_he(qbai * 10, 100)
    dii = max(0, fddei - qbai_return)
    qfdii = u.div_he(dii * min(ti, fddei), fddei) if fddei > 0 else 0
    sec250 = u.div_he(qfdii * 375, 1000)
    return {"task_id": tid, "status": "valid", "fddei": fddei, "qbai_return": qbai_return, "deemed_intangible_income": dii, "qualified_fdii": qfdii, "sec250_deduction": sec250}

def _c_fin_tax_franchise_tx_de_margin(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    fields = ("tx_gross_receipts", "tx_cogs", "tx_compensation", "de_authorized_shares", "de_issued_shares", "de_total_assets")
    missing = [f for f in fields if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    g = u.int_in(d["tx_gross_receipts"], 0, 10**15)
    c = u.int_in(d["tx_cogs"], 0, 10**15)
    p = u.int_in(d["tx_compensation"], 0, 10**15)
    a = u.int_in(d["de_authorized_shares"], 1, 10**12)
    i = u.int_in(d["de_issued_shares"], 1, 10**12)
    t = u.int_in(d["de_total_assets"], 0, 10**15)
    if any(x is None for x in (g, c, p, a, i, t)):
        return u.inv(tid, "invalid_value")
    opt1 = u.div_he(g * 70, 100)
    opt2 = g - c if g >= c else 0
    opt3 = g - p if g >= p else 0
    opt4 = g - 1000000 if g >= 1000000 else 0
    margin = min(opt1, opt2, opt3, opt4)
    tx_tax = u.div_he(margin * 375, 100000)
    auth_tax = 175 if a <= 5000 else (250 if a <= 10000 else 250 + ((a - 10000 + 9999) // 10000) * 85)
    if auth_tax > 200000:
        auth_tax = 200000
    apvc = u.div_he(t * a, i)
    assumed = ((apvc + 999999) // 1000000) * 250
    if assumed < 400:
        assumed = 400
    if assumed > 200000:
        assumed = 200000
    de_tax = min(auth_tax, assumed)
    return {"task_id": tid, "status": "valid", "tx_taxable_margin": margin, "tx_margin_tax": tx_tax, "de_authorized_shares_tax": auth_tax, "de_assumed_par_value_capital": apvc, "de_assumed_par_tax": assumed, "de_franchise_tax": de_tax}

def _c_fin_tax_gilti_8992_qbai_250(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    fields = ("net_cfc_tested_income", "qbai", "foreign_taxes_paid")
    missing = [f for f in fields if f not in d or d[f] is None]
    if missing:
        return u.need(tid, missing)
    vals = [u.int_in(d[f], 0, 10**15) for f in fields]
    if any(x is None for x in vals):
        return u.inv(tid, "invalid_value")
    net, qbai, ftax = vals
    qbai_return = u.div_he(qbai * 10, 100)
    ndtir = max(0, net - qbai_return)
    ftc80 = u.div_he(ftax * 80, 100)
    sec250 = u.div_he((ndtir + ftc80) * 50, 100)
    return {"task_id": tid, "status": "valid", "qbai_return": qbai_return, "ndtir": ndtir, "sec78_gross_up": ftc80, "sec250_deduction": sec250, "gilti_ftc_80pct": ftc80}

VERIFIERS = {
    "fin-saas-impl-attach-serv-margin": _c_fin_saas_impl_attach_serv_margin,
    "fin-saas-kaplan-meier-survival": _c_fin_saas_kaplan_meier_survival,
    "fin-saas-logo-vs-dollar-churn": _c_fin_saas_logo_vs_dollar_churn,
    "fin-saas-ltv-cac-gm-payback": _c_fin_saas_ltv_cac_gm_payback,
    "fin-saas-nrr-grr-trailing-12m": _c_fin_saas_nrr_grr_trailing_12m,
    "fin-saas-quick-ratio-magic-num": _c_fin_saas_quick_ratio_magic_num,
    "fin-saas-ramped-acv-vs-arr-gaap": _c_fin_saas_ramped_acv_vs_arr_gaap,
    "fin-saas-rep-quota-accel-payout": _c_fin_saas_rep_quota_accel_payout,
    "fin-saas-rule-of-40-bessemer": _c_fin_saas_rule_of_40_bessemer,
    "fin-saas-segment-ndr-rollup": _c_fin_saas_segment_ndr_rollup,
    "fin-saas-vintage-cohort-ndr": _c_fin_saas_vintage_cohort_ndr,
    "fin-tax-1042s-treaty-withhold": _c_fin_tax_1042s_treaty_withhold,
    "fin-tax-1120-m1-m3-book-to-tax": _c_fin_tax_1120_m1_m3_book_to_tax,
    "fin-tax-163j-8990-interest-cap": _c_fin_tax_163j_8990_interest_cap,
    "fin-tax-6765-rd-credit-reg-asc": _c_fin_tax_6765_rd_credit_reg_asc,
    "fin-tax-beat-8991-3pct-test": _c_fin_tax_beat_8991_3pct_test,
    "fin-tax-dst-digital-services": _c_fin_tax_dst_digital_services,
    "fin-tax-fdii-8993-export-ded": _c_fin_tax_fdii_8993_export_ded,
    "fin-tax-franchise-tx-de-margin": _c_fin_tax_franchise_tx_de_margin,
    "fin-tax-gilti-8992-qbai-250": _c_fin_tax_gilti_8992_qbai_250,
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
