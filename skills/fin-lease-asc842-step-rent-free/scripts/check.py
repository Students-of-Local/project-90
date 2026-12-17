#!/usr/bin/env python3
"""Clean-room independent verifier for fin-lease-asc842-step-rent-free."""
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
  "fin-lease-asc842-step-rent-free": "fin-lease-asc842-step-rent-free",
  "fin-lease-asc842-sublease-loss": "fin-lease-asc842-sublease-loss",
  "fin-lease-asc842-ti-allowance-net": "fin-lease-asc842-ti-allowance-net",
  "fin-lease-asc842-wavg-term-ibr": "fin-lease-asc842-wavg-term-ibr",
  "fin-lease-cpi-index-reset-diff": "fin-lease-cpi-index-reset-diff",
  "fin-tax-au-bas-g1-g11-1a-1b": "fin-tax-au-bas-g1-g11-1a-1b",
  "fin-tax-beverage-crv-excise": "fin-tax-beverage-crv-excise",
  "fin-tax-bundled-hw-saas-tax": "fin-tax-bundled-hw-saas-tax",
  "fin-tax-business-prop-rendition": "fin-tax-business-prop-rendition",
  "fin-tax-ca-daily-ot-doubletime": "fin-tax-ca-daily-ot-doubletime",
  "fin-tax-ca-gst-hst-pst-qst-itc": "fin-tax-ca-gst-hst-pst-qst-itc",
  "fin-tax-cannabis-280e-cogs-adj": "fin-tax-cannabis-280e-cogs-adj",
  "fin-tax-city-gross-receipts-bo": "fin-tax-city-gross-receipts-bo",
  "fin-tax-eu-ec-sales-list-esl": "fin-tax-eu-ec-sales-list-esl",
  "fin-tax-eu-vat-id-format-mod": "fin-tax-eu-vat-id-format-mod",
  "fin-tax-suta-state-wage-bases": "fin-tax-suta-state-wage-bases",
  "fin-tax-telecom-usf-e911-tax": "fin-tax-telecom-usf-e911-tax",
  "fin-tax-uk-pva-import-vat-tie": "fin-tax-uk-pva-import-vat-tie",
  "fin-tax-vat-bad-debt-relief": "fin-tax-vat-bad-debt-relief",
  "fin-tax-vat-margin-scheme-used": "fin-tax-vat-margin-scheme-used"
}
REQ_FIELDS = {
  "fin-lease-asc842-step-rent-free": [
    "lease_months",
    "free_months",
    "base_rent_cents",
    "annual_bump_bps"
  ],
  "fin-lease-asc842-sublease-loss": [
    "rou_carrying_cents",
    "remaining_lease_months",
    "head_monthly_cents",
    "sublease_monthly_cents",
    "sublease_months"
  ],
  "fin-lease-asc842-ti-allowance-net": [
    "initial_lease_liability_cents",
    "prepaid_rent_cents",
    "initial_direct_costs_cents",
    "lease_incentive_cents"
  ],
  "fin-lease-asc842-wavg-term-ibr": [
    "lease_class",
    "leases"
  ],
  "fin-lease-cpi-index-reset-diff": [
    "framework",
    "base_index",
    "reset_index",
    "current_monthly_rent_cents",
    "initial_liability_cents",
    "initial_rou_cents"
  ],
  "fin-tax-au-bas-g1-g11-1a-1b": [
    "g1",
    "g2",
    "g3",
    "g4",
    "g10",
    "g11",
    "w1",
    "w2",
    "t1"
  ],
  "fin-tax-beverage-crv-excise": [
    "ulg",
    "ulo",
    "ugg",
    "ugo",
    "dlg",
    "dlo",
    "dgg",
    "dgo",
    "gm",
    "gr",
    "sm",
    "sr"
  ],
  "fin-tax-bundled-hw-saas-tax": [
    "invoice_cents",
    "hardware_fmv_cents",
    "saas_fmv_cents",
    "hardware_rate_bps",
    "saas_rate_bps",
    "unbundled"
  ],
  "fin-tax-business-prop-rendition": [
    "cost_cents",
    "pct_good_bps",
    "district_rate_bps"
  ],
  "fin-tax-ca-daily-ot-doubletime": [
    "rate_cents",
    "day_minutes",
    "meal_days"
  ],
  "fin-tax-ca-gst-hst-pst-qst-itc": [
    "period",
    "province"
  ],
  "fin-tax-cannabis-280e-cogs-adj": [
    "period",
    "revenue_cents",
    "cultivation_cogs_cents",
    "purchasing_cogs_cents",
    "selling_opex_cents",
    "admin_opex_cents"
  ],
  "fin-tax-city-gross-receipts-bo": [
    "period",
    "city",
    "apportion_bp",
    "activities"
  ],
  "fin-tax-eu-ec-sales-list-esl": [
    "period",
    "sales",
    "box6_cents",
    "box8_cents"
  ],
  "fin-tax-eu-vat-id-format-mod": [
    "period",
    "vat_id"
  ],
  "fin-tax-suta-state-wage-bases": [
    "payroll"
  ],
  "fin-tax-telecom-usf-e911-tax": [
    "gross_cents",
    "lines",
    "is_voip",
    "interstate_bps",
    "usf_factor_bps",
    "state_trs_bps",
    "e911_cents"
  ],
  "fin-tax-uk-pva-import-vat-tie": [
    "declarations_csv",
    "pva_csv"
  ],
  "fin-tax-vat-bad-debt-relief": [
    "invoices_csv",
    "writeoffs_csv",
    "as_of_date"
  ],
  "fin-tax-vat-margin-scheme-used": [
    "items_csv"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-lease-asc842-step-rent-free": [
    "annual_bump_bps",
    "base_rent_cents",
    "free_months",
    "lease_months"
  ],
  "fin-lease-asc842-sublease-loss": [
    "head_monthly_cents",
    "remaining_lease_months",
    "rou_carrying_cents",
    "sublease_monthly_cents",
    "sublease_months"
  ],
  "fin-lease-asc842-ti-allowance-net": [
    "initial_direct_costs_cents",
    "initial_lease_liability_cents",
    "lease_incentive_cents",
    "prepaid_rent_cents"
  ],
  "fin-lease-asc842-wavg-term-ibr": [
    "lease_class",
    "leases"
  ],
  "fin-lease-cpi-index-reset-diff": [
    "base_index",
    "current_monthly_rent_cents",
    "framework",
    "initial_liability_cents",
    "initial_rou_cents",
    "reset_index"
  ],
  "fin-tax-au-bas-g1-g11-1a-1b": [
    "g1",
    "g10",
    "g11",
    "g2",
    "g3",
    "g4",
    "t1",
    "w1",
    "w2"
  ],
  "fin-tax-beverage-crv-excise": [
    "dgg",
    "dgo",
    "dlg",
    "dlo",
    "gm",
    "gr",
    "sm",
    "sr",
    "ugg",
    "ugo",
    "ulg",
    "ulo"
  ],
  "fin-tax-bundled-hw-saas-tax": [
    "hardware_fmv_cents",
    "hardware_rate_bps",
    "invoice_cents",
    "saas_fmv_cents",
    "saas_rate_bps",
    "unbundled"
  ],
  "fin-tax-business-prop-rendition": [
    "cost_cents",
    "district_rate_bps",
    "pct_good_bps"
  ],
  "fin-tax-ca-daily-ot-doubletime": [
    "day_minutes",
    "meal_days",
    "rate_cents"
  ],
  "fin-tax-ca-gst-hst-pst-qst-itc": [
    "lines",
    "lines_csv",
    "period",
    "province"
  ],
  "fin-tax-cannabis-280e-cogs-adj": [
    "admin_opex_cents",
    "cultivation_cogs_cents",
    "period",
    "purchasing_cogs_cents",
    "revenue_cents",
    "selling_opex_cents"
  ],
  "fin-tax-city-gross-receipts-bo": [
    "activities",
    "apportion_bp",
    "city",
    "period"
  ],
  "fin-tax-eu-ec-sales-list-esl": [
    "box6_cents",
    "box8_cents",
    "period",
    "sales"
  ],
  "fin-tax-eu-vat-id-format-mod": [
    "period",
    "vat_id"
  ],
  "fin-tax-suta-state-wage-bases": [
    "note",
    "payroll",
    "payroll_csv"
  ],
  "fin-tax-telecom-usf-e911-tax": [
    "e911_cents",
    "gross_cents",
    "interstate_bps",
    "is_voip",
    "lines",
    "note",
    "state_trs_bps",
    "usf_factor_bps"
  ],
  "fin-tax-uk-pva-import-vat-tie": [
    "declarations_csv",
    "note",
    "pva_csv"
  ],
  "fin-tax-vat-bad-debt-relief": [
    "as_of_date",
    "invoices_csv",
    "note",
    "writeoffs_csv"
  ],
  "fin-tax-vat-margin-scheme-used": [
    "items_csv",
    "note"
  ]
}.items()}
CSV_MODES = {
  "fin-tax-ca-gst-hst-pst-qst-itc": [
    "lines",
    "lines_csv"
  ],
  "fin-tax-suta-state-wage-bases": [
    "payroll",
    "payroll_csv"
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_step_rent_free(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("lease_months", "free_months", "base_rent_cents", "annual_bump_bps")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        lease_months = u.int_in(d.get("lease_months"), 1, 600)
        free_months = u.int_in(d.get("free_months"), 0, 600)
        base_rent_cents = u.int_in(d.get("base_rent_cents"), 0, 10**15)
        annual_bump_bps = u.int_in(d.get("annual_bump_bps"), 0, 10000)
        if lease_months is None:
            return u.inv(tid, "bad_lease_months")
        elif free_months is None:
            return u.inv(tid, "bad_free_months")
        elif base_rent_cents is None:
            return u.inv(tid, "bad_base_rent_cents")
        elif annual_bump_bps is None:
            return u.inv(tid, "bad_annual_bump_bps")
        elif free_months > lease_months:
            return u.inv(tid, "free_exceeds_lease")
        paid = []
        month = 1
        while month <= lease_months:
            if month > free_months:
                step = (month - 1) // 12
                paid.append(u.div_he(base_rent_cents * (10000 + annual_bump_bps * step), 10000))
            month += 1
        total = sum(paid)
        return {"task_id": tid, "status": "valid", "straight_line_monthly_cents": u.div_he(total, lease_months),
                "total_rent_cents": total, "lease_months": lease_months, "free_months": free_months}

    def fn_check_sublease_loss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("rou_carrying_cents", "remaining_lease_months", "head_monthly_cents", "sublease_monthly_cents", "sublease_months")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        rou_carrying = u.int_in(d.get("rou_carrying_cents"), 0, 10**15)
        remaining = u.int_in(d.get("remaining_lease_months"), 1, 600)
        head_rent = u.int_in(d.get("head_monthly_cents"), 0, 10**12)
        sub_rent = u.int_in(d.get("sublease_monthly_cents"), 0, 10**12)
        sub_months = u.int_in(d.get("sublease_months"), 0, 600)
        if rou_carrying is None:
            return u.inv(tid, "bad_rou_carrying_cents")
        if remaining is None:
            return u.inv(tid, "bad_remaining_lease_months")
        if head_rent is None:
            return u.inv(tid, "bad_head_monthly_cents")
        if sub_rent is None:
            return u.inv(tid, "bad_sublease_monthly_cents")
        if sub_months is None:
            return u.inv(tid, "bad_sublease_months")
        if sub_months > remaining:
            return u.inv(tid, "sublease_exceeds_head")
        unavoidable = rou_carrying + head_rent * remaining
        inflows = sub_rent * sub_months
        raw_loss = unavoidable - inflows
        loss = raw_loss if raw_loss > 0 else 0
        return {"task_id": tid, "status": "valid", "unavoidable_cost_cents": unavoidable,
                "sublease_inflows_cents": inflows, "impairment_loss_cents": loss,
                "loss_recognized": bool(loss > 0)}

    def fn_check_ti_allowance_net(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("initial_lease_liability_cents", "prepaid_rent_cents", "initial_direct_costs_cents", "lease_incentive_cents")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        liability = u.int_in(d.get("initial_lease_liability_cents"), 0, 10**15)
        prepaid = u.int_in(d.get("prepaid_rent_cents"), 0, 10**15)
        idc = u.int_in(d.get("initial_direct_costs_cents"), 0, 10**15)
        incentive = u.int_in(d.get("lease_incentive_cents"), 0, 10**15)
        if liability is None:
            return u.inv(tid, "bad_initial_lease_liability_cents")
        elif prepaid is None:
            return u.inv(tid, "bad_prepaid_rent_cents")
        elif idc is None:
            return u.inv(tid, "bad_initial_direct_costs_cents")
        elif incentive is None:
            return u.inv(tid, "bad_lease_incentive_cents")
        rou = liability + prepaid + idc - incentive
        if rou < 0:
            return u.inv(tid, "negative_rou_asset")
        return {"task_id": tid, "status": "valid", "day1_rou_asset_cents": rou,
                "lease_liability_cents": liability, "net_prepaid_and_costs_cents": prepaid + idc - incentive}

    def fn_check_wavg_term_ibr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("lease_class", "leases")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        lease_class = d.get("lease_class")
        if type(lease_class) is not str or lease_class not in ("operating", "finance"):
            return u.inv(tid, "bad_lease_class")
        rows = d.get("leases")
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_leases")
        total_liab = 0
        total_lm = 0
        total_lr = 0
        for row in rows:
            if not isinstance(row, list) or len(row) != 3:
                return u.inv(tid, "bad_lease_entry")
            l = u.int_in(row[0], 0, 10**15)
            m = u.int_in(row[1], 1, 600)
            r = u.int_in(row[2], 0, 10000)
            if l is None or m is None or r is None:
                return u.inv(tid, "bad_lease_values")
            total_liab += l
            total_lm += m * l
            total_lr += r * l
        if total_liab <= 0:
            return u.inv(tid, "zero_liability")
        return {"task_id": tid, "status": "valid", "lease_class": lease_class, "lease_count": len(rows),
                "total_liability_cents": total_liab,
                "weighted_avg_remaining_months": u.div_he(total_lm, total_liab),
                "weighted_avg_term_years_x100": u.div_he(total_lm * 100, total_liab * 12),
                "weighted_avg_ibr_bps": u.div_he(total_lr, total_liab)}

    def fn_check_cpi_reset_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("framework", "base_index", "reset_index", "current_monthly_rent_cents", "initial_liability_cents", "initial_rou_cents")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        framework = d.get("framework")
        if type(framework) is not str or framework not in ("asc842", "ifrs16"):
            return u.inv(tid, "bad_framework")
        base_index = u.int_in(d.get("base_index"), 1, 10**9)
        reset_index = u.int_in(d.get("reset_index"), 1, 10**9)
        rent = u.int_in(d.get("current_monthly_rent_cents"), 0, 10**12)
        liability = u.int_in(d.get("initial_liability_cents"), 0, 10**15)
        rou = u.int_in(d.get("initial_rou_cents"), 0, 10**15)
        if base_index is None:
            return u.inv(tid, "bad_base_index")
        elif reset_index is None:
            return u.inv(tid, "bad_reset_index")
        elif rent is None:
            return u.inv(tid, "bad_current_monthly_rent_cents")
        elif liability is None:
            return u.inv(tid, "bad_initial_liability_cents")
        elif rou is None:
            return u.inv(tid, "bad_initial_rou_cents")
        if framework == "ifrs16":
            revised = u.div_he(liability * reset_index, base_index)
            adjustment = revised - liability
            revised_rou = rou + adjustment
            if revised_rou < 0:
                return u.inv(tid, "negative_remeasured_rou")
            variable = 0
        else:
            revised = liability
            adjustment = 0
            revised_rou = rou
            variable = u.div_he(rent * (reset_index - base_index), base_index)
        return {"task_id": tid, "status": "valid", "framework": framework,
                "remeasured_liability_cents": revised, "remeasured_rou_cents": revised_rou,
                "liability_adjustment_cents": adjustment, "variable_lease_expense_cents": variable}

    CHECK_FNS = {
        "fin-lease-asc842-step-rent-free": fn_check_step_rent_free,
        "fin-lease-asc842-sublease-loss": fn_check_sublease_loss,
        "fin-lease-asc842-ti-allowance-net": fn_check_ti_allowance_net,
        "fin-lease-asc842-wavg-term-ibr": fn_check_wavg_term_ibr,
        "fin-lease-cpi-index-reset-diff": fn_check_cpi_reset_diff,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_t1(tid, d, u):
        keys = ("g1", "g2", "g3", "g4", "g10", "g11", "w1", "w2", "t1")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        missing = []
        for k in keys:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in keys:
                return u.inv(tid, "bad_field")
        g1 = u.int_in(d["g1"], 0, 10 ** 12)
        g2 = u.int_in(d["g2"], 0, 10 ** 12)
        g3 = u.int_in(d["g3"], 0, 10 ** 12)
        g4 = u.int_in(d["g4"], 0, 10 ** 12)
        g10 = u.int_in(d["g10"], 0, 10 ** 12)
        g11 = u.int_in(d["g11"], 0, 10 ** 12)
        w1 = u.int_in(d["w1"], 0, 10 ** 12)
        w2 = u.int_in(d["w2"], 0, 10 ** 12)
        t1 = u.int_in(d["t1"], 0, 10 ** 12)
        if g1 is None or g2 is None or g3 is None or g4 is None or g10 is None or g11 is None or w1 is None or w2 is None or t1 is None:
            return u.inv(tid, "bad_field")
        if g2 + g3 + g4 > g1:
            return u.inv(tid, "bad_field")
        taxable = g1 - g2 - g3 - g4
        one_a = u.div_he(taxable, 11)
        one_b = u.div_he(g10 + g11, 11)
        net = one_a - one_b
        return {"task_id": tid, "status": "valid", "g1": g1, "g2": g2, "g3": g3, "g4": g4,
                "g5": g2 + g3 + g4, "g10": g10, "g11": g11, "taxable_sales_cents": taxable,
                "one_a_cents": one_a, "one_b_cents": one_b, "net_gst_cents": net,
                "w1_cents": w1, "w2_cents": w2, "t1_cents": t1,
                "net_payable_cents": net + w2 + t1}

    def fn_check_t2(tid, d, u):
        keys = ("ulg", "ulo", "ugg", "ugo", "dlg", "dlo", "dgg", "dgo", "gm", "gr", "sm", "sr")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in keys:
                return u.inv(tid, "bad_field")
        out = {}
        for k in keys:
            v = u.int_in(d[k], 0, 10 ** 12)
            if v is None:
                return u.inv(tid, "bad_field")
            out[k] = v
        dep = out["ulg"] * out["dlg"] + out["ulo"] * out["dlo"] + out["ugg"] * out["dgg"] + out["ugo"] * out["dgo"]
        gal = u.div_he(out["gm"] * out["gr"], 1000)
        sug = u.div_he(out["sm"] * out["sr"], 1000)
        return {"task_id": tid, "status": "valid", "container_deposit_cents": dep,
                "gallonage_excise_cents": gal, "sugar_excise_cents": sug,
                "total_due_cents": dep + gal + sug}

    def fn_check_t3(tid, d, u):
        keys = ("invoice_cents", "hardware_fmv_cents", "saas_fmv_cents", "hardware_rate_bps", "saas_rate_bps", "unbundled")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in keys:
                return u.inv(tid, "bad_field")
        inv = u.int_in(d["invoice_cents"], 0, 10 ** 12)
        hw = u.int_in(d["hardware_fmv_cents"], 0, 10 ** 12)
        saas = u.int_in(d["saas_fmv_cents"], 0, 10 ** 12)
        hr = u.int_in(d["hardware_rate_bps"], 0, 10000)
        sr = u.int_in(d["saas_rate_bps"], 0, 10000)
        if inv is None or hw is None or saas is None or hr is None or sr is None:
            return u.inv(tid, "bad_field")
        ub = d["unbundled"]
        if type(ub) is not bool:
            return u.inv(tid, "bad_field")
        if ub is True:
            if hw + saas == 0:
                return u.inv(tid, "bad_field")
            hw_taxable = u.div_he(inv * hw, hw + saas)
            saas_taxable = inv - hw_taxable
            tax = u.div_he(hw_taxable * hr, 10000) + u.div_he(saas_taxable * sr, 10000)
        else:
            hw_taxable = inv
            saas_taxable = 0
            tax = u.div_he(inv * hr, 10000)
        return {"task_id": tid, "status": "valid", "taxable_hardware_cents": hw_taxable,
                "taxable_saas_cents": saas_taxable, "tax_cents": tax}

    def fn_check_t4(tid, d, u):
        keys = ("cost_cents", "pct_good_bps", "district_rate_bps")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in keys:
                return u.inv(tid, "bad_field")
        cost = u.int_in(d["cost_cents"], 0, 10 ** 12)
        pg = u.int_in(d["pct_good_bps"], 0, 10000)
        dr = u.int_in(d["district_rate_bps"], 0, 10000)
        if cost is None or pg is None or dr is None:
            return u.inv(tid, "bad_field")
        value = u.div_he(cost * pg, 10000)
        return {"task_id": tid, "status": "valid", "rendition_value_cents": value,
                "tax_due_cents": u.div_he(value * dr, 10000)}

    def fn_check_t5(tid, d, u):
        keys = ("rate_cents", "day_minutes", "meal_days")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in keys:
                return u.inv(tid, "bad_field")
        rate = u.int_in(d["rate_cents"], 0, 10 ** 9)
        meal = u.int_in(d["meal_days"], 0, 7)
        if rate is None or meal is None:
            return u.inv(tid, "bad_field")
        dm = d["day_minutes"]
        if not isinstance(dm, list) or len(dm) != 7:
            return u.inv(tid, "bad_field")
        mins = []
        for x in dm:
            v = u.int_in(x, 0, 1440)
            if v is None:
                return u.inv(tid, "bad_field")
            mins.append(v)
        seventh = all(m > 0 for m in mins)
        s_min = 0
        t_min = 0
        d_min = 0
        for idx in range(7):
            m = mins[idx]
            if idx == 6 and seventh:
                t_min += min(m, 480)
                d_min += max(0, m - 480)
            else:
                s_min += min(m, 480)
                over8 = max(0, m - 480)
                t_min += min(over8, 240)
                d_min += max(0, over8 - 240)
        if s_min > 2400:
            t_min += s_min - 2400
            s_min = 2400
        spay = u.div_he(s_min * rate, 60)
        o15 = u.div_he(t_min * rate, 40)
        o20 = u.div_he(d_min * rate, 30)
        mpay = meal * rate
        return {"task_id": tid, "status": "valid", "straight_minutes": s_min,
                "ot15_minutes": t_min, "ot20_minutes": d_min,
                "straight_pay_cents": spay, "ot15_pay_cents": o15,
                "ot20_pay_cents": o20, "meal_pay_cents": mpay,
                "total_pay_cents": spay + o15 + o20 + mpay}

    CHECK_FNS = {
        "fin-tax-au-bas-g1-g11-1a-1b": fn_check_t1,
        "fin-tax-beverage-crv-excise": fn_check_t2,
        "fin-tax-bundled-hw-saas-tax": fn_check_t3,
        "fin-tax-business-prop-rendition": fn_check_t4,
        "fin-tax-ca-daily-ot-doubletime": fn_check_t5,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_ca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("period", "province"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("period"), 40) is None:
            return u.inv(tid, "bad_period")
        table = {"ON": (1300, 0, 0), "NB": (1500, 0, 0), "NL": (1500, 0, 0), "NS": (1500, 0, 0), "PE": (1500, 0, 0),
                 "QC": (500, 9975, 0), "AB": (500, 0, 0), "NT": (500, 0, 0), "NU": (500, 0, 0), "YT": (500, 0, 0),
                 "BC": (500, 0, 700), "SK": (500, 0, 600), "MB": (500, 0, 700)}
        p = d.get("province")
        if not isinstance(p, str) or p not in table:
            return u.inv(tid, "bad_province")
        recs = []
        if d.get("lines_csv") is not None:
            raw = d.get("lines_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            got = u.parse_csv(raw, ("side", "province", "cents"), max_rows=50)
            if got is None:
                return u.inv(tid, "bad_csv")
            for row in got:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_csv_row")
                sd, pv, cs = row
                if not isinstance(sd, str) or sd.strip() not in ("S", "P") or not isinstance(pv, str) or pv.strip() not in table:
                    return u.inv(tid, "bad_csv_row")
                amt = u.csv_int(cs, 0, 100000000000)
                if amt is None:
                    return u.inv(tid, "bad_csv_row")
                recs.append((sd.strip(), pv.strip(), amt))
        elif d.get("lines") is not None:
            ls = d.get("lines")
            if not isinstance(ls, list) or len(ls) == 0 or len(ls) > 50:
                return u.inv(tid, "bad_lines")
            for row in ls:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_lines")
                sd, pv, cs = row
                if not isinstance(sd, str) or sd not in ("S", "P") or not isinstance(pv, str) or pv not in table:
                    return u.inv(tid, "bad_lines")
                amt = u.int_in(cs, 0, 100000000000)
                if amt is None:
                    return u.inv(tid, "bad_lines")
                recs.append((sd, pv, amt))
        else:
            return u.need(tid, ["lines"])
        sc = sq = sp = pc = pq = 0
        for sd, pv, amt in recs:
            cbp, qnum, pbp = table[pv]
            c = u.div_he(amt * cbp, 10000)
            q = u.div_he(amt * qnum, 100000) if qnum else 0
            ps = u.div_he(amt * pbp, 10000) if pbp else 0
            if sd == "S":
                sc += c; sq += q; sp += ps
            else:
                pc += c; pq += q
        cn = sc - pc; qn = sq - pq
        return {"task_id": tid, "status": "valid", "cra_net_cents": cn, "qc_net_cents": qn,
                "pst_cents": sp, "total_due_cents": cn + qn + sp}

    def fn_check_280e(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("period", "revenue_cents", "cultivation_cogs_cents", "purchasing_cogs_cents", "selling_opex_cents", "admin_opex_cents")
        miss = []
        for k in req:
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("period"), 40) is None:
            return u.inv(tid, "bad_period")
        nums = []
        for k in req[1:]:
            x = u.int_in(d.get(k), 0, 100000000000)
            if x is None:
                return u.inv(tid, "bad_amount")
            nums.append(x)
        rev, cult, purch, sell, adm = nums
        cogs = cult + purch
        opex = sell + adm
        base = rev - cogs if rev > cogs else 0
        return {"task_id": tid, "status": "valid", "cogs_cents": cogs, "nondeductible_opex_cents": opex,
                "taxable_base_cents": base, "tax_cents": u.div_he(base * 21, 100)}

    def fn_check_city(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("period", "city", "apportion_bp", "activities")
        miss = []
        for k in req:
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("period"), 40) is None:
            return u.inv(tid, "bad_period")
        city = d.get("city")
        if not isinstance(city, str) or city not in ("SEA", "SF"):
            return u.inv(tid, "bad_city")
        bp = u.int_in(d.get("apportion_bp"), 0, 10000)
        if bp is None:
            return u.inv(tid, "bad_apportion")
        acts = d.get("activities")
        if not isinstance(acts, list) or len(acts) == 0 or len(acts) > 50:
            return u.inv(tid, "bad_activities")
        items = []
        for el in acts:
            if not isinstance(el, (list, tuple)) or len(el) != 2:
                return u.inv(tid, "bad_activities")
            n, c = el
            if not isinstance(n, str) or len(n) < 2 or not u.digits(n[:2]):
                return u.inv(tid, "bad_activities")
            a = u.int_in(c, 0, 100000000000)
            if a is None:
                return u.inv(tid, "bad_activities")
            pre = n[:2]
            rate = 415 if pre in ("44", "45") else (215 if pre == "42" else (215 if pre in ("31", "32", "33") else 415))
            items.append((a, rate))
        gross = 0
        app = 0
        app_rows = []
        for a, rate in items:
            gross += a
            ap = u.div_he(a * bp, 10000)
            app += ap
            app_rows.append((ap, rate))
        limit = 10000000 if city == "SEA" else 200000000
        tax = 0
        if app > limit:
            for ap, rate in app_rows:
                tax += u.div_he(ap * rate, 100000)
        return {"task_id": tid, "status": "valid", "gross_cents": gross, "apportioned_cents": app, "tax_cents": tax}

    def fn_check_esl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("period", "sales", "box6_cents", "box8_cents")
        miss = []
        for k in req:
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("period"), 40) is None:
            return u.inv(tid, "bad_period")
        b6 = u.int_in(d.get("box6_cents"), 0, 100000000000)
        b8 = u.int_in(d.get("box8_cents"), 0, 100000000000)
        if b6 is None or b8 is None:
            return u.inv(tid, "bad_box")
        rows = d.get("sales")
        if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 100:
            return u.inv(tid, "bad_sales")
        eu = ("AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR", "HU", "IE", "IT",
              "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK")
        g = s = 0
        seen = []
        for el in rows:
            if not isinstance(el, (list, tuple)) or len(el) != 4:
                return u.inv(tid, "bad_sales")
            cc, vat, kind, c = el
            if not isinstance(cc, str) or cc not in eu or not isinstance(vat, str) or u.str_id(vat, 30) is None or vat == "":
                return u.inv(tid, "bad_sales")
            if not isinstance(kind, str) or kind not in ("G", "S"):
                return u.inv(tid, "bad_sales")
            a = u.int_in(c, 0, 100000000000)
            if a is None:
                return u.inv(tid, "bad_sales")
            k = cc + "|" + vat
            if k not in seen:
                seen.append(k)
            if kind == "G":
                g += a
            else:
                s += a
        if g != b6 or s != b8:
            return u.inv(tid, "box_tie_mismatch")
        return {"task_id": tid, "status": "valid", "goods_cents": g, "services_cents": s,
                "buyer_count": len(seen), "tie_ok": True}

    def fn_check_vat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("period", "vat_id"):
            v = d.get(k)
            if v is None or (isinstance(v, str) and v == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("period"), 40) is None:
            return u.inv(tid, "bad_period")
        raw = u.str_id(d.get("vat_id"), 30)
        if raw is None:
            return u.inv(tid, "bad_vat")
        val = raw.strip().upper()
        if len(val) < 4:
            return u.inv(tid, "bad_vat")
        cc = val[:2]
        nat = val[2:]
        good = False
        if cc == "DE" and len(nat) == 9 and u.digits(nat):
            prod = 10
            for ch in nat[:8]:
                x = (int(ch) + prod) % 10
                if x == 0:
                    x = 10
                prod = (x * 2) % 11
            chk = 11 - prod
            if chk == 10:
                chk = 0
            good = (str(chk) == nat[8])
        elif cc == "FR" and len(nat) == 11 and u.digits(nat):
            good = (int(nat[:2]) == (12 + 3 * (int(nat[2:]) % 97)) % 97)
        elif cc == "NL" and len(nat) == 12 and u.digits(nat[:9]) and nat[9] == "B" and u.digits(nat[10:]):
            dg = [int(c) for c in nat[:9]]
            sm = 0
            for i in range(8):
                sm += dg[i] * (9 - i)
            good = ((sm - dg[8]) % 11 == 0)
        elif cc == "ES" and len(nat) == 9:
            alb = "TRWAGMYFPDXBNJZSQVHLCKE"
            if u.digits(nat[:8]):
                good = (nat[8] == alb[int(nat[:8]) % 23])
            elif nat[0] in "XYZ" and u.digits(nat[1:8]):
                base = {"X": "0", "Y": "1", "Z": "2"}[nat[0]] + nat[1:8]
                good = (nat[8] == alb[int(base) % 23])
        elif cc == "IT" and len(nat) == 11 and u.digits(nat):
            sm = 0
            for idx in range(10):
                dg = int(nat[idx])
                if idx % 2 == 0:
                    sm += dg
                else:
                    dd = dg * 2
                    sm += dd if dd < 10 else dd - 9
            good = ((10 - sm % 10) % 10 == int(nat[10]))
        elif cc == "PL" and len(nat) == 10 and u.digits(nat):
            wts = [6, 5, 7, 2, 3, 4, 5, 6, 7]
            sm = sum(int(nat[i]) * wts[i] for i in range(9))
            rem = sm % 11
            good = (rem != 10 and rem == int(nat[9]))
        elif cc == "GB" and len(nat) == 9 and u.digits(nat):
            sm = sum(int(nat[i]) * (8 - i) for i in range(7))
            chk = (97 - (sm % 97)) % 97
            good = (int(nat[7:9]) == chk)
        if not good:
            return u.inv(tid, "bad_vat")
        return {"task_id": tid, "status": "valid", "country": cc, "zero_rated_ok": True}

    CHECK_FNS = {
        "fin-tax-ca-gst-hst-pst-qst-itc": fn_check_ca,
        "fin-tax-cannabis-280e-cogs-adj": fn_check_280e,
        "fin-tax-city-gross-receipts-bo": fn_check_city,
        "fin-tax-eu-ec-sales-list-esl": fn_check_esl,
        "fin-tax-eu-vat-id-format-mod": fn_check_vat,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_suta(tid, d, u):
        inv = lambda: u.inv(tid, "bad_input")
        if type(d) is not dict:
            return inv()
        if "payroll_csv" in d:
            rows = u.parse_csv(d.get("payroll_csv"), ("id", "state", "ytd_cents", "wages_cents", "rate_bps", "base_cents"), 50)
            if rows is None:
                return inv()
        else:
            rows = d.get("payroll")
            if type(rows) is not list or not (1 <= len(rows) <= 50):
                return inv()
            for row in rows:
                if type(row) is not list or len(row) != 6 or any(type(c) is not str for c in row):
                    return inv()
        taxable_total = 0
        tax_total = 0
        for r in rows:
            eid = u.str_id(r[0], 32)
            st = r[1]
            if eid is None or type(st) is not str or len(st) != 2 or any(not ("A" <= ch <= "Z") for ch in st):
                return inv()
            ytd = u.csv_int(r[2], 0, 10**13)
            wages = u.csv_int(r[3], 0, 10**13)
            rate = u.csv_int(r[4], 0, 10000)
            base = u.csv_int(r[5], 700000, 68500000)
            if ytd is None or wages is None or rate is None or base is None:
                return inv()
            before = ytd if ytd < base else base
            after = ytd + wages
            if after > base:
                after = base
            taxable = after - before
            if taxable < 0:
                taxable = 0
            taxable_total += taxable
            tax_total += u.div_he(taxable * rate, 10000)
        return {"task_id": tid, "status": "valid", "rows": len(rows), "taxable_cents": taxable_total, "suta_cents": tax_total}

    def fn_check_usf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        g = u.int_in(d.get("gross_cents"), 0, 10**12)
        ln = u.int_in(d.get("lines"), 1, 100000)
        v = u.int_in(d.get("is_voip"), 0, 1)
        ib = u.int_in(d.get("interstate_bps"), 0, 10000)
        uf = u.int_in(d.get("usf_factor_bps"), 0, 10000)
        tr = u.int_in(d.get("state_trs_bps"), 0, 10000)
        e9 = u.int_in(d.get("e911_cents"), 0, 1000000)
        if None in (g, ln, v, ib, uf, tr, e9):
            return u.inv(tid, "bad_input")
        if v == 1 and ib != 6490:
            return u.inv(tid, "bad_input")
        inter = u.div_he(g * ib, 10000)
        intra = g - inter
        usf = u.div_he(inter * uf, 10000)
        trs = u.div_he(intra * tr, 10000)
        e_total = ln * e9
        total = usf + trs + e_total
        return {"task_id": tid, "status": "valid", "interstate_cents": inter, "intrastate_cents": intra, "usf_cents": usf, "state_trs_cents": trs, "e911_total_cents": e_total, "total_surcharges_cents": total}

    def fn_check_pva(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        drows = u.parse_csv(d.get("declarations_csv"), ("entry_id", "goods_value_pence", "vat_pence"), 50)
        prows = u.parse_csv(d.get("pva_csv"), ("entry_id", "vat_pence"), 50)
        if drows is None or prows is None:
            return u.inv(tid, "bad_input")
        dmap = {}
        for r in drows:
            eid = u.str_id(r[0], 40)
            gv = u.csv_int(r[1], 0, 10**14)
            vv = u.csv_int(r[2], 0, 10**14)
            if eid is None or gv is None or vv is None or eid in dmap:
                return u.inv(tid, "bad_input")
            dmap[eid] = (gv, vv)
        pmap = {}
        for r in prows:
            eid = u.str_id(r[0], 40)
            vv = u.csv_int(r[1], 0, 10**14)
            if eid is None or vv is None or eid in pmap or eid not in dmap or dmap[eid][1] != vv:
                return u.inv(tid, "bad_input")
            pmap[eid] = vv
        if len(pmap) != len(dmap):
            return u.inv(tid, "bad_input")
        box1 = 0
        box7 = 0
        for eid in dmap:
            box1 += dmap[eid][1]
            box7 += dmap[eid][0]
        return {"task_id": tid, "status": "valid", "matched_entries": len(dmap), "box1_output_vat_pence": box1, "box4_input_vat_pence": box1, "box7_goods_value_pence": box7}

    def fn_check_baddebt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        asof = u.parse_date(d.get("as_of_date"))
        irows = u.parse_csv(d.get("invoices_csv"), ("id", "supply", "due", "gross", "vat_bps"), 50)
        wrows = u.parse_csv(d.get("writeoffs_csv"), ("id", "writeoff"), 50)
        if asof is None or irows is None or wrows is None:
            return u.inv(tid, "bad_input")
        imap = {}
        for r in irows:
            iid = u.str_id(r[0], 40)
            sd = u.parse_date(r[1])
            dd = u.parse_date(r[2])
            g = u.csv_int(r[3], 0, 10**14)
            vb = u.csv_int(r[4], 0, 10000)
            if iid is None or sd is None or dd is None or g is None or vb is None or iid in imap:
                return u.inv(tid, "bad_input")
            imap[iid] = (sd, dd, g, vb)
        seen = set()
        gross_total = 0
        vat_total = 0
        count = 0
        for r in wrows:
            iid = u.str_id(r[0], 40)
            wd = u.parse_date(r[1])
            if iid is None or wd is None or iid not in imap or iid in seen:
                return u.inv(tid, "bad_input")
            seen.add(iid)
            if wd > asof:
                continue
            sd, dd, g, vb = imap[iid]
            later = dd if dd > sd else sd
            mm = later.month + 6
            yy = later.year + (mm - 1) // 12
            mm = (mm - 1) % 12 + 1
            if mm == 2:
                dim = 29 if (yy % 4 == 0 and (yy % 100 != 0 or yy % 400 == 0)) else 28
            elif mm in (4, 6, 9, 11):
                dim = 30
            else:
                dim = 31
            day = later.day if later.day <= dim else dim
            cutoff = later.replace(year=yy, month=mm, day=day)
            if asof > cutoff:
                gross_total += g
                vat_total += u.div_he(g * vb, 10000 + vb)
                count += 1
        return {"task_id": tid, "status": "valid", "eligible_count": count, "written_off_gross_cents": gross_total, "vat_relief_cents": vat_total}

    def fn_check_margin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        rows = u.parse_csv(d.get("items_csv"), ("id", "purchase", "sale", "vat_bps"), 50)
        if rows is None:
            return u.inv(tid, "bad_input")
        seen = set()
        tp = 0
        ts = 0
        pos_count = 0
        nonpos_count = 0
        pos_margin = 0
        vat_total = 0
        for r in rows:
            iid = u.str_id(r[0], 40)
            pur = u.csv_int(r[1], 0, 10**14)
            sale = u.csv_int(r[2], 0, 10**14)
            vb = u.csv_int(r[3], 0, 10000)
            if iid is None or pur is None or sale is None or vb is None or iid in seen:
                return u.inv(tid, "bad_input")
            seen.add(iid)
            tp += pur
            ts += sale
            margin = sale - pur
            if margin > 0:
                pos_count += 1
                pos_margin += margin
                vat_total += u.div_he(margin * vb, 10000 + vb)
            else:
                nonpos_count += 1
        return {"task_id": tid, "status": "valid", "positive_items": pos_count, "nonpositive_items": nonpos_count, "positive_margin_cents": pos_margin, "total_purchase_cents": tp, "total_sale_cents": ts, "margin_vat_cents": vat_total}

    CHECK_FNS = {
        "fin-tax-suta-state-wage-bases": fn_check_suta,
        "fin-tax-telecom-usf-e911-tax": fn_check_usf,
        "fin-tax-uk-pva-import-vat-tie": fn_check_pva,
        "fin-tax-vat-bad-debt-relief": fn_check_baddebt,
        "fin-tax-vat-margin-scheme-used": fn_check_margin,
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
