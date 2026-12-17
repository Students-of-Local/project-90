#!/usr/bin/env python3
"""Deterministic renderer for fin-saas-impl-attach-serv-margin."""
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


def _r_fin_saas_impl_attach_serv_margin(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("total_deals", "attached_deals", "software_acv_cents", "onboarding_sow_cents", "delivery_cost_cents", "delivery_hours_centi")
    miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
    if miss:
        return u.need(tid, miss)
    v = {}
    for k in req:
        if type(d[k]) is not int:
            return u.inv(tid, "type")
    for k in req:
        x = d[k]
        if x < 0 or x > 10 ** 15:
            return u.inv(tid, "range")
        v[k] = x
    if v["total_deals"] <= 0 or v["software_acv_cents"] <= 0 or v["onboarding_sow_cents"] <= 0 or v["delivery_hours_centi"] <= 0:
        return u.inv(tid, "zero")
    if v["attached_deals"] > v["total_deals"]:
        return u.inv(tid, "range")
    return {
        "task_id": tid,
        "status": "valid",
        "attach_rate_bps": u.div_he(v["attached_deals"] * 10000, v["total_deals"]),
        "realization_cents_per_hour": u.div_he(v["onboarding_sow_cents"] * 100, v["delivery_hours_centi"]),
        "services_gm_bps": u.div_he((v["onboarding_sow_cents"] - v["delivery_cost_cents"]) * 10000, v["onboarding_sow_cents"]),
    }

def _r_fin_saas_kaplan_meier_survival(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    has_csv = "events_csv" in d and d.get("events_csv") not in (None, "")
    has_ev = "events" in d and d.get("events") not in (None, "")
    if not has_csv and not has_ev:
        return u.need(tid, ["events_csv"])
    rows = []
    if has_csv:
        raw = d.get("events_csv")
        if type(raw) is not str:
            return u.inv(tid, "type")
        if len(raw) > 4000:
            return u.inv(tid, "range")
        parsed = u.parse_csv(raw, ("months", "churned"))
        if parsed is None:
            return u.inv(tid, "bad_csv")
        for r in parsed:
            if not isinstance(r, (list, tuple)) or len(r) != 2:
                return u.inv(tid, "bad_csv")
            m = u.csv_int(r[0], 1, 240)
            b = u.csv_bool(r[1])
            if m is None or b is None:
                return u.inv(tid, "bad_csv")
            rows.append((m, b))
    else:
        ev = d.get("events")
        if not isinstance(ev, (list, tuple)) or len(ev) == 0 or len(ev) > 500:
            return u.inv(tid, "type")
        for it in ev:
            if isinstance(it, (list, tuple)) and len(it) == 2:
                m0, b0 = it[0], it[1]
            elif isinstance(it, dict) and "months" in it and "churned" in it:
                m0, b0 = it["months"], it["churned"]
            else:
                return u.inv(tid, "bad_event")
            if type(m0) is not int or m0 < 1 or m0 > 240 or type(b0) is not bool:
                return u.inv(tid, "bad_event")
            rows.append((m0, b0))
    if not rows:
        return u.inv(tid, "empty")
    months = sorted(set(x[0] for x in rows))
    num, den = 1, 1
    table = []
    for t in months:
        n = sum(1 for m, b in rows if m >= t)
        dd = sum(1 for m, b in rows if m == t and b)
        cc = sum(1 for m, b in rows if m == t and not b)
        if n <= 0:
            return u.inv(tid, "range")
        if dd > 0:
            num *= (n - dd)
            den *= n
        table.append([t, n, dd, cc, u.div_he(num * 1000000, den)])
    return {"task_id": tid, "status": "valid", "table": table, "final_survival_ppm": table[-1][4]}

def _r_fin_saas_logo_vs_dollar_churn(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("begin_logos", "churned_logos", "begin_mrr_cents", "churned_mrr_cents", "expansion_mrr_cents")
    miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
    if miss:
        return u.need(tid, miss)
    v = {}
    for k in req:
        if type(d[k]) is not int:
            return u.inv(tid, "type")
    for k in req:
        x = d[k]
        if x < 0 or x > 10 ** 15:
            return u.inv(tid, "range")
        v[k] = x
    if v["begin_logos"] <= 0 or v["begin_mrr_cents"] <= 0:
        return u.inv(tid, "zero")
    if v["churned_logos"] > v["begin_logos"] or v["churned_mrr_cents"] > v["begin_mrr_cents"]:
        return u.inv(tid, "range")
    bl, cl = v["begin_logos"], v["churned_logos"]
    monthly = u.div_he(cl * 10000, bl)
    annual = 10000 - u.div_he(((bl - cl) ** 12) * 10000, bl ** 12)
    gross = u.div_he(v["churned_mrr_cents"] * 10000, v["begin_mrr_cents"])
    net = u.div_he((v["churned_mrr_cents"] - v["expansion_mrr_cents"]) * 10000, v["begin_mrr_cents"])
    return {"task_id": tid, "status": "valid", "monthly_logo_churn_bps": monthly, "annualized_logo_churn_bps": annual, "gross_mrr_churn_bps": gross, "net_mrr_churn_bps": net}

def _r_fin_saas_ltv_cac_gm_payback(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("arpa_cents", "gross_margin_bps", "monthly_churn_bps", "sm_spend_cents", "new_customers")
    miss = [k for k in req if k not in d or d.get(k) is None or d.get(k) == ""]
    if miss:
        return u.need(tid, miss)
    v = {}
    for k in req:
        if type(d[k]) is not int:
            return u.inv(tid, "type")
    for k in req:
        x = d[k]
        if x < 0 or x > 10 ** 15:
            return u.inv(tid, "range")
        v[k] = x
    if v["gross_margin_bps"] > 10000:
        return u.inv(tid, "range")
    if min(v["arpa_cents"], v["gross_margin_bps"], v["monthly_churn_bps"], v["sm_spend_cents"], v["new_customers"]) <= 0:
        return u.inv(tid, "zero")
    ltv = u.div_he(v["arpa_cents"] * v["gross_margin_bps"], v["monthly_churn_bps"])
    cac = u.div_he(v["sm_spend_cents"], v["new_customers"])
    ratio = u.div_he(v["arpa_cents"] * v["gross_margin_bps"] * v["new_customers"] * 10, v["monthly_churn_bps"] * v["sm_spend_cents"])
    payback = u.div_he(v["sm_spend_cents"] * 10000 * 10, v["new_customers"] * v["arpa_cents"] * v["gross_margin_bps"])
    return {"task_id": tid, "status": "valid", "gm_ltv_cents": ltv, "cac_cents": cac, "ltv_cac_tenths": ratio, "payback_months_tenths": payback}

def _r_fin_saas_nrr_grr_trailing_12m(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    if "cohort" not in d or d.get("cohort") is None or d.get("cohort") == "":
        return u.need(tid, ["cohort"])
    rows = d.get("cohort")
    if not isinstance(rows, (list, tuple)):
        return u.inv(tid, "type")
    if len(rows) == 0 or len(rows) > 500:
        return u.inv(tid, "range")
    t12 = 0
    now = 0
    keep = 0
    count = 0
    for r in rows:
        if isinstance(r, (list, tuple)) and len(r) == 2:
            a, b = r[0], r[1]
        elif isinstance(r, dict) and "t12" in r and "now" in r:
            a, b = r["t12"], r["now"]
        else:
            return u.inv(tid, "range")
        if type(a) is not int or type(b) is not int:
            return u.inv(tid, "type")
        if a < 0 or b < 0 or a > 10 ** 15 or b > 10 ** 15:
            return u.inv(tid, "range")
        if a == 0:
            continue
        count += 1
        t12 += a
        now += b
        keep += b if b < a else a
    if count == 0 or t12 <= 0:
        return u.inv(tid, "empty")
    nrr = u.div_he(now * 10000, t12)
    grr = u.div_he(keep * 10000, t12)
    if grr > 10000:
        grr = 10000
    return {"task_id": tid, "status": "valid", "nrr_bps": nrr, "grr_bps": grr, "t12_arr_cents": t12, "current_arr_cents": now, "retained_arr_cents": keep, "cohort_count": count}

def _r_fin_saas_quick_ratio_magic_num(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_FIELD")
    ks = ("new_arr", "exp_arr", "cont_arr", "churn_arr", "sm_spend")
    miss = [k for k in ks if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip())]
    if miss:
        return u.need(tid, miss)
    vals = []
    for k in ks:
        x = u.int_in(d[k], 0, 10**15)
        if x is None:
            return u.inv(tid, "BAD_FIELD")
        vals.append(x)
    n, e, c, ch, s = vals
    qd = c + ch
    if qd == 0 or s == 0:
        return u.inv(tid, "ZERO_DENOM")
    qn = n + e
    net = qn - qd
    return {
        "task_id": tid,
        "status": "valid",
        "quick_num": qn,
        "quick_den": qd,
        "quick_ratio_bps": u.div_he(qn * 10000, qd),
        "net_new_arr": net,
        "magic_number_bps": u.div_he(net * 10000, s),
    }

def _r_fin_saas_ramped_acv_vs_arr_gaap(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_FIELD")
    ks = ("y1_arr", "y2_arr", "y3_arr")
    miss = [k for k in ks if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip())]
    if miss:
        return u.need(tid, miss)
    vals = []
    for k in ks:
        x = u.int_in(d[k], 0, 10**15)
        if x is None:
            return u.inv(tid, "BAD_FIELD")
        vals.append(x)
    y1, y2, y3 = vals
    total = y1 + y2 + y3
    return {
        "task_id": tid,
        "status": "valid",
        "tcv_cents": total * 100,
        "arr_y1_cents": y1 * 100,
        "acv_cents": u.div_he(total * 100, 3),
        "gaap_annual_cents": u.div_he(total * 100, 3),
        "gaap_monthly_cents": u.div_he(total * 100, 36),
    }

def _r_fin_saas_rep_quota_accel_payout(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_FIELD")
    ks = ("quota", "closed_acv", "spiff", "clawback")
    miss = [k for k in ks if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip())]
    if miss:
        return u.need(tid, miss)
    vals = []
    for k in ks:
        x = u.int_in(d[k], 0, 10**15)
        if x is None:
            return u.inv(tid, "BAD_FIELD")
        vals.append(x)
    q, closed, spiff, claw = vals
    if q == 0:
        return u.inv(tid, "ZERO_DENOM")
    first = min(closed, q)
    rest = closed - first
    c1 = first * 8
    c2 = min(rest * 4, q) * 3
    c3 = u.div_he(max(0, rest * 4 - q) * 15, 4)
    comm = c1 + c2 + c3
    payout = comm + spiff * 100 - claw * 100
    return {
        "task_id": tid,
        "status": "valid",
        "quota": q,
        "closed_acv": closed,
        "attainment_bps": u.div_he(closed * 10000, q),
        "commission_cents": comm,
        "total_payout_cents": payout,
    }

def _r_fin_saas_rule_of_40_bessemer(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_FIELD")
    ks = ("rev_prev", "rev_curr", "arr_prev", "arr_curr", "fcf", "ebitda")
    miss = [k for k in ks if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip())]
    if miss:
        return u.need(tid, miss)
    vals = {}
    for k in ks:
        lo, hi = (-10**15, 10**15) if k in ("fcf", "ebitda") else (0, 10**15)
        x = u.int_in(d[k], lo, hi)
        if x is None:
            return u.inv(tid, "BAD_FIELD")
        vals[k] = x
    rp, rc = vals["rev_prev"], vals["rev_curr"]
    ap, ac = vals["arr_prev"], vals["arr_curr"]
    fcf, ebitda = vals["fcf"], vals["ebitda"]
    burn = rc - ebitda
    if rp <= 0 or rc <= 0 or ap <= 0 or burn <= 0:
        return u.inv(tid, "ZERO_DENOM")
    rg = u.div_he((rc - rp) * 10000, rp)
    ag = u.div_he((ac - ap) * 10000, ap)
    fm = u.div_he(fcf * 10000, rc)
    em = u.div_he(ebitda * 10000, rc)
    return {
        "task_id": tid,
        "status": "valid",
        "rev_growth_bps": rg,
        "arr_growth_bps": ag,
        "fcf_margin_bps": fm,
        "ebitda_margin_bps": em,
        "rule40_fcf_bps": rg + fm,
        "rule40_ebitda_bps": ag + em,
        "bessemer_bps": u.div_he((ac - ap) * 10000, burn),
    }

def _r_fin_saas_segment_ndr_rollup(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "BAD_FIELD")
    ks = ("smb0", "mm0", "ent0", "smb_new", "mm_new", "ent_new", "smb_churn", "mm_churn", "ent_churn", "smb_to_ent", "ent_to_smb")
    miss = [k for k in ks if k not in d or d[k] is None or (isinstance(d[k], str) and not d[k].strip())]
    if miss:
        return u.need(tid, miss)
    vals = {}
    for k in ks:
        x = u.int_in(d[k], 0, 10**15)
        if x is None:
            return u.inv(tid, "BAD_FIELD")
        vals[k] = x
    s0, m0, e0 = vals["smb0"], vals["mm0"], vals["ent0"]
    sn, mn, en = vals["smb_new"], vals["mm_new"], vals["ent_new"]
    sc, mc, ec = vals["smb_churn"], vals["mm_churn"], vals["ent_churn"]
    se, es = vals["smb_to_ent"], vals["ent_to_smb"]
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
    te = smb_end + mm_end + ent_end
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
        "ndr_bps": u.div_he((t0 - tc) * 10000, t0),
        "migration_net": se - es,
        "sum_ok": smb_end + mm_end + ent_end == te,
    }

def _r_fin_saas_vintage_cohort_ndr(tid, d, u):
    allowed = ("arr_series_cents",)
    if not isinstance(d, dict):
        d = {}
    for k in d:
        if k not in allowed:
            return u.inv(tid, "bad_input")
    missing = [k for k in allowed if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    v = d["arr_series_cents"]
    if not isinstance(v, list) or len(v) != 6:
        return u.inv(tid, "bad_input")
    vals = []
    for x in v:
        iv = u.int_in(x, 0, 10**12)
        if iv is None:
            return u.inv(tid, "bad_input")
        vals.append(iv)
    y0 = vals[0]
    if y0 <= 0:
        return u.inv(tid, "bad_input")
    y5 = vals[5]
    net = y5 - y0
    ndr_bps = u.div_he(y5 * 10000, y0)
    yoy = [vals[i + 1] - vals[i] for i in range(5)]
    accel = yoy[4] - yoy[0]
    return {"task_id": tid, "status": "valid", "y0_arr_cents": y0, "y5_arr_cents": y5, "net_expansion_cents": net, "ndr_bps": ndr_bps, "yoy_deltas_cents": yoy, "acceleration_cents": accel}

def _r_fin_tax_1042s_treaty_withhold(tid, d, u):
    allowed = ("gross_cents", "income_code", "lob_valid", "treaty_rate_bps")
    if not isinstance(d, dict):
        d = {}
    for k in d:
        if k not in allowed:
            return u.inv(tid, "bad_input")
    missing = [k for k in allowed if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    gross = u.int_in(d["gross_cents"], 0, 10**12)
    if gross is None:
        return u.inv(tid, "bad_input")
    raw_code = d["income_code"]
    if not isinstance(raw_code, str):
        return u.inv(tid, "bad_input")
    code = u.str_id(raw_code, 8)
    if code is None or code not in ("01", "06", "12"):
        return u.inv(tid, "bad_input")
    lob = d["lob_valid"]
    if not isinstance(lob, bool):
        return u.inv(tid, "bad_input")
    rate_in = u.int_in(d["treaty_rate_bps"], 0, 3000)
    if rate_in is None:
        return u.inv(tid, "bad_input")
    rate = rate_in if lob else 3000
    wh = u.div_he(gross * rate, 10000)
    num = 1 if code == "01" else (6 if code == "06" else 12)
    return {"task_id": tid, "status": "valid", "income_code_num": num, "applied_rate_bps": rate, "withholding_cents": wh, "net_paid_cents": gross - wh}

def _r_fin_tax_1120_m1_m3_book_to_tax(tid, d, u):
    allowed = ("gaap_pretax_cents", "federal_tax_expense_cents", "meals_cents", "fines_cents", "officers_life_cents", "dep_book_cents", "dep_tax_cents")
    if not isinstance(d, dict):
        d = {}
    for k in d:
        if k not in allowed:
            return u.inv(tid, "bad_input")
    missing = [k for k in allowed if k not in d or d[k] is None]
    if missing:
        return u.need(tid, missing)
    gaap = u.int_in(d["gaap_pretax_cents"], -10**12, 10**12)
    fed = u.int_in(d["federal_tax_expense_cents"], -10**12, 10**12)
    meals = u.int_in(d["meals_cents"], 0, 10**12)
    fines = u.int_in(d["fines_cents"], 0, 10**12)
    life = u.int_in(d["officers_life_cents"], 0, 10**12)
    db = u.int_in(d["dep_book_cents"], 0, 10**12)
    dt = u.int_in(d["dep_tax_cents"], 0, 10**12)
    if gaap is None or fed is None or meals is None or fines is None or life is None or db is None or dt is None:
        return u.inv(tid, "bad_input")
    half_meals = u.div_he(meals, 2)
    perm = half_meals + fines + life
    temp = db - dt
    adj = perm + temp
    return {"task_id": tid, "status": "valid", "permanent_addbacks_cents": perm, "temporary_delta_cents": temp, "m1_adjustments_cents": adj, "taxable_income_cents": gaap + adj}

def _r_fin_tax_163j_8990_interest_cap(tid, d, u):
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
    if bii is None or bie is None or ati is None or cfi is None:
        return u.inv(tid, "bad_input")
    ati_cap = u.div_he(ati * 30, 100)
    cap = bii + ati_cap
    deductible = bie if bie < cap else cap
    disallowed = bie - deductible
    return {"task_id": tid, "status": "valid", "ati_cap_cents": ati_cap, "interest_cap_cents": cap, "deductible_current_cents": deductible, "disallowed_current_cents": disallowed, "carryforward_out_cents": cfi + disallowed, "net_interest_expense_cents": bie - bii}

def _r_fin_tax_6765_rd_credit_reg_asc(tid, d, u):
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

def _r_fin_tax_beat_8991_3pct_test(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("avg_gross_receipts", "base_erosion_payments", "modified_taxable_income")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    gr, be, mti = [u.int_in(d[k], 0, 10**15) for k in req]
    if gr is None or be is None or mti is None:
        return u.inv(tid, "invalid_value")
    gate = gr >= 500000000
    pct = u.div_he(be * 10000, gr) if gr > 0 else 0
    thresh = gr > 0 and be * 100 >= gr * 3
    applies = gate and thresh
    tax = u.div_he(mti * 10, 100) if applies else 0
    return {"task_id": tid, "status": "valid", "gross_receipts_gate_met": gate, "base_erosion_pct_bps": pct, "base_erosion_threshold_met": thresh, "beat_applicable": applies, "beat_minimum_tax": tax}

def _r_fin_tax_dst_digital_services(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("jurisdiction", "global_revenue_eur", "in_scope_revenue_eur", "local_user_share_bps")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    jur = u.str_id(d["jurisdiction"], cap=8)
    gr = u.int_in(d["global_revenue_eur"], 0, 10**15)
    sr = u.int_in(d["in_scope_revenue_eur"], 0, 10**15)
    sh = u.int_in(d["local_user_share_bps"], 0, 10000)
    if jur not in ("UK", "FR", "IT", "ES") or gr is None or sr is None or sh is None:
        return u.inv(tid, "invalid_value")
    threshold, rate = {"UK": (25000000, 200), "FR": (25000000, 300), "IT": (5500000, 300), "ES": (3000000, 300)}[jur]
    local_rev = u.div_he(sr * sh, 10000)
    global_gate = gr > 750000000
    local_gate = local_rev > threshold
    applies = global_gate and local_gate
    due = u.div_he(local_rev * rate, 10000) if applies else 0
    return {"task_id": tid, "status": "valid", "local_revenue_eur": local_rev, "global_gate_met": global_gate, "local_threshold_met": local_gate, "dst_applicable": applies, "dst_rate_bps": rate, "dst_due_eur": due}

def _r_fin_tax_fdii_8993_export_ded(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("foreign_derived_gross_income", "allocable_cogs_deductions", "qbai", "taxable_income")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    fg, ded, qbai, ti = [u.int_in(d[k], 0, 10**15) for k in req]
    if fg is None or ded is None or qbai is None or ti is None:
        return u.inv(tid, "invalid_value")
    fddei = fg - ded if fg >= ded else 0
    qbai_ret = u.div_he(qbai * 10, 100)
    dii = fddei - qbai_ret if fddei >= qbai_ret else 0
    qfdii = u.div_he(dii * (ti if ti <= fddei else fddei), fddei) if fddei > 0 else 0
    ded250 = u.div_he(qfdii * 375, 1000)
    return {"task_id": tid, "status": "valid", "fddei": fddei, "qbai_return": qbai_ret, "deemed_intangible_income": dii, "qualified_fdii": qfdii, "sec250_deduction": ded250}

def _r_fin_tax_franchise_tx_de_margin(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("tx_gross_receipts", "tx_cogs", "tx_compensation", "de_authorized_shares", "de_issued_shares", "de_total_assets")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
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

def _r_fin_tax_gilti_8992_qbai_250(tid, d, u):
    if not isinstance(d, dict):
        return u.inv(tid, "bad_payload")
    req = ("net_cfc_tested_income", "qbai", "foreign_taxes_paid")
    miss = [k for k in req if k not in d or d[k] is None]
    if miss:
        return u.need(tid, miss)
    net, qbai, ftax = [u.int_in(d[k], 0, 10**15) for k in req]
    if net is None or qbai is None or ftax is None:
        return u.inv(tid, "invalid_value")
    qbai_ret = u.div_he(qbai * 10, 100)
    ndtir = net - qbai_ret if net >= qbai_ret else 0
    ftc80 = u.div_he(ftax * 80, 100)
    sec250 = u.div_he((ndtir + ftc80) * 50, 100)
    return {"task_id": tid, "status": "valid", "qbai_return": qbai_ret, "ndtir": ndtir, "sec78_gross_up": ftc80, "sec250_deduction": sec250, "gilti_ftc_80pct": ftc80}

HANDLERS = {
    "fin-saas-impl-attach-serv-margin": _r_fin_saas_impl_attach_serv_margin,
    "fin-saas-kaplan-meier-survival": _r_fin_saas_kaplan_meier_survival,
    "fin-saas-logo-vs-dollar-churn": _r_fin_saas_logo_vs_dollar_churn,
    "fin-saas-ltv-cac-gm-payback": _r_fin_saas_ltv_cac_gm_payback,
    "fin-saas-nrr-grr-trailing-12m": _r_fin_saas_nrr_grr_trailing_12m,
    "fin-saas-quick-ratio-magic-num": _r_fin_saas_quick_ratio_magic_num,
    "fin-saas-ramped-acv-vs-arr-gaap": _r_fin_saas_ramped_acv_vs_arr_gaap,
    "fin-saas-rep-quota-accel-payout": _r_fin_saas_rep_quota_accel_payout,
    "fin-saas-rule-of-40-bessemer": _r_fin_saas_rule_of_40_bessemer,
    "fin-saas-segment-ndr-rollup": _r_fin_saas_segment_ndr_rollup,
    "fin-saas-vintage-cohort-ndr": _r_fin_saas_vintage_cohort_ndr,
    "fin-tax-1042s-treaty-withhold": _r_fin_tax_1042s_treaty_withhold,
    "fin-tax-1120-m1-m3-book-to-tax": _r_fin_tax_1120_m1_m3_book_to_tax,
    "fin-tax-163j-8990-interest-cap": _r_fin_tax_163j_8990_interest_cap,
    "fin-tax-6765-rd-credit-reg-asc": _r_fin_tax_6765_rd_credit_reg_asc,
    "fin-tax-beat-8991-3pct-test": _r_fin_tax_beat_8991_3pct_test,
    "fin-tax-dst-digital-services": _r_fin_tax_dst_digital_services,
    "fin-tax-fdii-8993-export-ded": _r_fin_tax_fdii_8993_export_ded,
    "fin-tax-franchise-tx-de-margin": _r_fin_tax_franchise_tx_de_margin,
    "fin-tax-gilti-8992-qbai-250": _r_fin_tax_gilti_8992_qbai_250,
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
