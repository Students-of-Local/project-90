#!/usr/bin/env python3
"""Deterministic renderer for fin-tax-final-paycheck-pto-laws."""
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
  "fin-tax-final-paycheck-pto-laws": "fin-tax-final-paycheck-pto-laws",
  "fin-tax-flsa-weighted-avg-ot": "fin-tax-flsa-weighted-avg-ot",
  "fin-tax-form-720-excise-pcori": "fin-tax-form-720-excise-pcori",
  "fin-tax-form-940-futa-credit-red": "fin-tax-form-940-futa-credit-red",
  "fin-tax-form-941-sched-b-tie": "fin-tax-form-941-sched-b-tie",
  "fin-tax-garnishment-ccpa-caps": "fin-tax-garnishment-ccpa-caps",
  "fin-tax-gtl-sec79-table1-w2": "fin-tax-gtl-sec79-table1-w2",
  "fin-tax-india-gstr1-2b-3b-itc": "fin-tax-india-gstr1-2b-3b-itc",
  "fin-tax-lodging-occupancy-str": "fin-tax-lodging-occupancy-str",
  "fin-tax-multistate-w2-box15-17": "fin-tax-multistate-w2-box15-17",
  "fin-tax-naupa-unclaimed-report": "fin-tax-naupa-unclaimed-report",
  "fin-tax-nexus-crossing-date": "fin-tax-nexus-crossing-date",
  "fin-tax-ny-mctmt-zone-payroll": "fin-tax-ny-mctmt-zone-payroll",
  "fin-tax-ohio-rita-cca-reciprocity": "fin-tax-ohio-rita-cca-reciprocity",
  "fin-tax-pa-act32-psd-eit-lst": "fin-tax-pa-act32-psd-eit-lst",
  "fin-tax-scorp-2pct-health-w2": "fin-tax-scorp-2pct-health-w2",
  "fin-tax-sg-nz-gst-f5-return": "fin-tax-sg-nz-gst-f5-return",
  "fin-tax-state-1099k-thresholds": "fin-tax-state-1099k-thresholds",
  "fin-tax-state-pfml-wage-splits": "fin-tax-state-pfml-wage-splits",
  "fin-tax-supplemental-22pct-37pct": "fin-tax-supplemental-22pct-37pct"
}
REQ_FIELDS = {
  "fin-tax-final-paycheck-pto-laws": [
    "state",
    "hours_worked",
    "hourly_rate_cents",
    "pto_hours",
    "pto_policy",
    "tax_rate_bps"
  ],
  "fin-tax-flsa-weighted-avg-ot": [
    "hours_a",
    "rate_a_cents",
    "hours_b",
    "rate_b_cents",
    "bonus_cents"
  ],
  "fin-tax-form-720-excise-pcori": [
    "gasoline_gallons",
    "diesel_gallons",
    "heavy_trucks",
    "truck_sale_cents",
    "covered_lives"
  ],
  "fin-tax-form-940-futa-credit-red": [
    "state",
    "wages"
  ],
  "fin-tax-form-941-sched-b-tie": [
    "wages_cents",
    "fed_wh_cents",
    "oasdi_wages_cents",
    "medicare_wages_cents",
    "addl_medicare_wages_cents",
    "deposits"
  ],
  "fin-tax-garnishment-ccpa-caps": [
    "gross",
    "tax",
    "cap",
    "support",
    "creditor",
    "levy",
    "exempt"
  ],
  "fin-tax-gtl-sec79-table1-w2": [
    "coverage",
    "age",
    "months",
    "contrib"
  ],
  "fin-tax-india-gstr1-2b-3b-itc": [
    "taxable",
    "rate",
    "sup",
    "pos",
    "reg",
    "g2b"
  ],
  "fin-tax-lodging-occupancy-str": [
    "rate",
    "nights",
    "clean",
    "pet",
    "s_bp",
    "c_bp",
    "t_bp",
    "clean_tax",
    "pet_tax"
  ],
  "fin-tax-multistate-w2-box15-17": [
    "wages",
    "home",
    "work",
    "days_home",
    "days_work",
    "threshold",
    "recip"
  ],
  "fin-tax-naupa-unclaimed-report": [
    "property_type",
    "owner_ssn_last4",
    "owner_zip",
    "dormancy_date",
    "trigger_date",
    "amount_cents",
    "reported_total_cents"
  ],
  "fin-tax-nexus-crossing-date": [
    "state",
    "thr",
    "txn"
  ],
  "fin-tax-ny-mctmt-zone-payroll": [
    "quarter",
    "year",
    "zone",
    "payroll_cents"
  ],
  "fin-tax-ohio-rita-cca-reciprocity": [
    "work_rate_bps",
    "resident_rate_bps",
    "credit_percent",
    "credit_cap_bps",
    "wages_cents"
  ],
  "fin-tax-pa-act32-psd-eit-lst": [
    "work_psd",
    "resident_psd",
    "work_eit_bps",
    "resident_eit_bps",
    "wages_cents",
    "pay_periods",
    "annual_wages_cents"
  ],
  "fin-tax-scorp-2pct-health-w2": [
    "wages_c",
    "health_c",
    "hsa_c"
  ],
  "fin-tax-sg-nz-gst-f5-return": [
    "s1",
    "s2",
    "s3",
    "p1",
    "p2",
    "p3",
    "rc",
    "tr",
    "rb"
  ],
  "fin-tax-state-1099k-thresholds": [
    "payout_c",
    "txns",
    "state"
  ],
  "fin-tax-state-pfml-wage-splits": [
    "state",
    "wages_c",
    "ytd_c",
    "emps"
  ],
  "fin-tax-supplemental-22pct-37pct": [
    "supp_c",
    "ytd_supp_c",
    "reg_c"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "fin-tax-final-paycheck-pto-laws": [
    "hourly_rate_cents",
    "hours_worked",
    "pto_hours",
    "pto_policy",
    "state",
    "tax_rate_bps"
  ],
  "fin-tax-flsa-weighted-avg-ot": [
    "bonus_cents",
    "hours_a",
    "hours_b",
    "rate_a_cents",
    "rate_b_cents"
  ],
  "fin-tax-form-720-excise-pcori": [
    "covered_lives",
    "diesel_gallons",
    "gasoline_gallons",
    "heavy_trucks",
    "truck_sale_cents"
  ],
  "fin-tax-form-940-futa-credit-red": [
    "state",
    "wages"
  ],
  "fin-tax-form-941-sched-b-tie": [
    "addl_medicare_wages_cents",
    "deposits",
    "fed_wh_cents",
    "medicare_wages_cents",
    "oasdi_wages_cents",
    "wages_cents"
  ],
  "fin-tax-garnishment-ccpa-caps": [
    "cap",
    "creditor",
    "exempt",
    "gross",
    "levy",
    "support",
    "tax"
  ],
  "fin-tax-gtl-sec79-table1-w2": [
    "age",
    "contrib",
    "coverage",
    "months"
  ],
  "fin-tax-india-gstr1-2b-3b-itc": [
    "g2b",
    "pos",
    "rate",
    "reg",
    "sup",
    "taxable"
  ],
  "fin-tax-lodging-occupancy-str": [
    "c_bp",
    "clean",
    "clean_tax",
    "nights",
    "pet",
    "pet_tax",
    "rate",
    "s_bp",
    "t_bp"
  ],
  "fin-tax-multistate-w2-box15-17": [
    "days_home",
    "days_work",
    "home",
    "recip",
    "threshold",
    "wages",
    "work"
  ],
  "fin-tax-naupa-unclaimed-report": [
    "amount_cents",
    "dormancy_date",
    "owner_ssn_last4",
    "owner_zip",
    "property_type",
    "reported_total_cents",
    "trigger_date"
  ],
  "fin-tax-nexus-crossing-date": [
    "invoices",
    "invoices_csv",
    "state",
    "thr",
    "txn"
  ],
  "fin-tax-ny-mctmt-zone-payroll": [
    "payroll_cents",
    "quarter",
    "year",
    "zone"
  ],
  "fin-tax-ohio-rita-cca-reciprocity": [
    "credit_cap_bps",
    "credit_percent",
    "resident_rate_bps",
    "wages_cents",
    "work_rate_bps"
  ],
  "fin-tax-pa-act32-psd-eit-lst": [
    "annual_wages_cents",
    "pay_periods",
    "resident_eit_bps",
    "resident_psd",
    "wages_cents",
    "work_eit_bps",
    "work_psd"
  ],
  "fin-tax-scorp-2pct-health-w2": [
    "health_c",
    "hsa_c",
    "wages_c"
  ],
  "fin-tax-sg-nz-gst-f5-return": [
    "p1",
    "p2",
    "p3",
    "rb",
    "rc",
    "s1",
    "s2",
    "s3",
    "tr"
  ],
  "fin-tax-state-1099k-thresholds": [
    "payout_c",
    "state",
    "txns"
  ],
  "fin-tax-state-pfml-wage-splits": [
    "emps",
    "state",
    "wages_c",
    "ytd_c"
  ],
  "fin-tax-supplemental-22pct-37pct": [
    "reg_c",
    "supp_c",
    "ytd_supp_c"
  ]
}.items()}
CSV_MODES = {
  "fin-tax-nexus-crossing-date": [
    "invoices",
    "invoices_csv"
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


def _init_b0():
    def fn_render_pto(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("state", "hours_worked", "hourly_rate_cents", "pto_hours", "pto_policy", "tax_rate_bps")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        st = u.str_id(d.get("state"), cap=2)
        if st is None or st not in ("CA", "CO", "IL", "MA", "MT", "NE", "ND", "WI", "TX"):
            return u.inv(tid, "invalid_input")
        hrs = u.int_in(d.get("hours_worked"), 0, 1000)
        rate = u.int_in(d.get("hourly_rate_cents"), 0, 100000000)
        pto = u.int_in(d.get("pto_hours"), 0, 1000)
        pol = u.str_id(d.get("pto_policy"), cap=7)
        tbps = u.int_in(d.get("tax_rate_bps"), 0, 10000)
        if hrs is None or rate is None or pto is None or pol is None or tbps is None:
            return u.inv(tid, "invalid_input")
        if pol not in ("payout", "forfeit"):
            return u.inv(tid, "invalid_input")
        mandated = st in ("CA", "CO", "IL", "MA", "MT", "NE", "ND", "WI")
        reg_h = hrs if hrs < 40 else 40
        ot_h = hrs - reg_h
        reg_pay = reg_h * rate
        ot_pay = u.div_he(rate * ot_h * 3, 2)
        paid_pto = pto if (mandated or pol == "payout") else 0
        pto_cents = paid_pto * rate
        gross = reg_pay + ot_pay + pto_cents
        tax = u.div_he(gross * tbps, 10000)
        return {"task_id": tid, "status": "valid", "state": st, "pto_mandated": mandated,
                "pto_paid_hours": paid_pto, "gross_pay_cents": gross,
                "tax_withheld_cents": tax, "net_pay_cents": gross - tax}

    def fn_render_flsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("hours_a", "rate_a_cents", "hours_b", "rate_b_cents", "bonus_cents")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        ha = u.int_in(d.get("hours_a"), 0, 168)
        ra = u.int_in(d.get("rate_a_cents"), 0, 10000000)
        hb = u.int_in(d.get("hours_b"), 0, 168)
        rb = u.int_in(d.get("rate_b_cents"), 0, 10000000)
        bonus = u.int_in(d.get("bonus_cents"), 0, 1000000000)
        if ha is None or ra is None or hb is None or rb is None or bonus is None:
            return u.inv(tid, "invalid_input")
        total = ha + hb
        if total == 0:
            return u.inv(tid, "invalid_input")
        straight = ha * ra + hb * rb
        pool = straight + bonus
        reg_rate = u.div_he(pool, total)
        ot_h = total - 40 if total > 40 else 0
        premium = u.div_he(pool * ot_h, 2 * total)
        return {"task_id": tid, "status": "valid", "total_hours": total, "overtime_hours": ot_h,
                "straight_cents": straight, "regular_rate_cents": reg_rate,
                "ot_premium_cents": premium, "total_gross_cents": straight + bonus + premium}

    def fn_render_720(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("gasoline_gallons", "diesel_gallons", "heavy_trucks", "truck_sale_cents", "covered_lives")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        gas = u.int_in(d.get("gasoline_gallons"), 0, 1000000000)
        die = u.int_in(d.get("diesel_gallons"), 0, 1000000000)
        trk = u.int_in(d.get("heavy_trucks"), 0, 100000)
        sale = u.int_in(d.get("truck_sale_cents"), 0, 100000000000)
        lives = u.int_in(d.get("covered_lives"), 0, 100000000)
        if gas is None or die is None or trk is None or sale is None or lives is None:
            return u.inv(tid, "invalid_input")
        gtax = u.div_he(gas * 184, 10)
        dtax = u.div_he(die * 244, 10)
        use = trk * 55000
        truck = u.div_he(sale * 12, 100)
        pcori = lives * 347
        total = gtax + dtax + use + truck + pcori
        return {"task_id": tid, "status": "valid", "gasoline_tax_cents": gtax,
                "diesel_tax_cents": dtax, "heavy_truck_use_tax_cents": use,
                "retail_truck_excise_cents": truck, "pcori_fee_cents": pcori,
                "total_form_720_cents": total}

    def fn_render_940(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("state", "wages")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        st = u.str_id(d.get("state"), cap=2)
        if st is None or st not in ("CA", "NY", "VI", "TX"):
            return u.inv(tid, "invalid_input")
        raw = d.get("wages")
        if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
            return u.inv(tid, "invalid_input")
        capped = 0
        count = 0
        for w in raw:
            v = u.int_in(w, 0, 100000000000)
            if v is None:
                return u.inv(tid, "invalid_input")
            capped += v if v < 700000 else 700000
            count += 1
        addon = 60 if st in ("CA", "NY") else (360 if st == "VI" else 0)
        net = 60 + addon
        tax = u.div_he(capped * net, 10000)
        return {"task_id": tid, "status": "valid", "state": st, "employee_count": count,
                "capped_wages_cents": capped, "credit_reduction_bps": addon,
                "net_rate_bps": net, "futac_cents": tax}

    def fn_render_941(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("wages_cents", "fed_wh_cents", "oasdi_wages_cents", "medicare_wages_cents", "addl_medicare_wages_cents", "deposits")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        wages = u.int_in(d.get("wages_cents"), 0, 100000000000000)
        fed = u.int_in(d.get("fed_wh_cents"), 0, 100000000000000)
        oas = u.int_in(d.get("oasdi_wages_cents"), 0, 100000000000000)
        med = u.int_in(d.get("medicare_wages_cents"), 0, 100000000000000)
        addl = u.int_in(d.get("addl_medicare_wages_cents"), 0, 100000000000000)
        deps = d.get("deposits")
        if wages is None or fed is None or oas is None or med is None or addl is None:
            return u.inv(tid, "invalid_input")
        if not isinstance(deps, list) or len(deps) == 0 or len(deps) > 31:
            return u.inv(tid, "invalid_input")
        dep_sum = 0
        for x in deps:
            v = u.int_in(x, 0, 100000000000000)
            if v is None:
                return u.inv(tid, "invalid_input")
            dep_sum += v
        oas_taxable = oas if oas < 16860000 else 16860000
        oas_tax = u.div_he(oas_taxable * 124, 1000)
        med_tax = u.div_he(med * 29, 1000)
        addl_tax = u.div_he(addl * 9, 1000)
        total = fed + oas_tax + med_tax + addl_tax
        if dep_sum != total:
            return u.inv(tid, "sched_b_mismatch")
        return {"task_id": tid, "status": "valid", "line2_wages_cents": wages,
                "line3_fed_wh_cents": fed, "line5a_oasdi_cents": oas_tax,
                "line5c_medicare_cents": med_tax, "line5d_addl_medicare_cents": addl_tax,
                "line12_total_cents": total, "schedule_b_deposits_cents": dep_sum, "tied": True}

    RENDER_FNS = {
        "fin-tax-final-paycheck-pto-laws": fn_render_pto,
        "fin-tax-flsa-weighted-avg-ot": fn_render_flsa,
        "fin-tax-form-720-excise-pcori": fn_render_720,
        "fin-tax-form-940-futa-credit-red": fn_render_940,
        "fin-tax-form-941-sched-b-tie": fn_render_941,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_ccpa(tid, d, u):
        req = ("gross", "tax", "cap", "support", "creditor", "levy", "exempt")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        gross = u.int_in(d.get("gross"), 0, 10**12)
        tax = u.int_in(d.get("tax"), 0, 10**12)
        cap = u.int_in(d.get("cap"), 0, 100)
        support = u.int_in(d.get("support"), 0, 10**12)
        creditor = u.int_in(d.get("creditor"), 0, 10**12)
        levy = u.int_in(d.get("levy"), 0, 10**12)
        exempt = u.int_in(d.get("exempt"), 0, 10**12)
        if None in (gross, tax, cap, support, creditor, levy, exempt):
            return u.inv(tid, "bad_input")
        if cap not in (50, 55, 60, 65) or tax > gross:
            return u.inv(tid, "bad_input")
        disp = gross - tax
        sup_cap = u.div_he(disp * cap, 100)
        sup_w = support if support < sup_cap else sup_cap
        cred_cap = u.div_he(disp * 25, 100)
        room = disp - sup_w
        if cred_cap > room:
            cred_cap = room
        if cred_cap < 0:
            cred_cap = 0
        cred_w = creditor if creditor < cred_cap else cred_cap
        levy_cap = disp - exempt - sup_w - cred_w
        if levy_cap < 0:
            levy_cap = 0
        levy_w = levy if levy < levy_cap else levy_cap
        total_w = sup_w + cred_w + levy_w
        return {
            "task_id": tid, "status": "valid",
            "disposable": disp, "support_w": sup_w, "creditor_w": cred_w,
            "levy_w": levy_w, "total_w": total_w, "remaining": disp - total_w,
        }

    def fn_render_gtl(tid, d, u):
        req = ("coverage", "age", "months", "contrib")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        coverage = u.int_in(d.get("coverage"), 0, 10**9)
        age = u.int_in(d.get("age"), 0, 120)
        months = u.int_in(d.get("months"), 1, 12)
        contrib = u.int_in(d.get("contrib"), 0, 10**12)
        if None in (coverage, age, months, contrib):
            return u.inv(tid, "bad_input")
        excess = coverage - 50000
        if excess < 0:
            excess = 0
        blocks = excess // 1000
        if age < 25:
            rate = 5
        elif age < 30:
            rate = 6
        elif age < 35:
            rate = 8
        elif age < 40:
            rate = 9
        elif age < 45:
            rate = 10
        elif age < 50:
            rate = 15
        elif age < 55:
            rate = 23
        elif age < 60:
            rate = 43
        elif age < 65:
            rate = 66
        elif age < 70:
            rate = 127
        else:
            rate = 206
        monthly = blocks * rate
        annual = monthly * months
        imputed = annual - contrib
        if imputed < 0:
            imputed = 0
        return {
            "task_id": tid, "status": "valid",
            "excess": excess, "blocks": blocks, "rate_cents": rate,
            "monthly": monthly, "annual": annual, "imputed": imputed,
        }

    def fn_render_gst(tid, d, u):
        req = ("taxable", "rate", "sup", "pos", "reg", "g2b")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        taxable = u.int_in(d.get("taxable"), 0, 10**15)
        rate = u.int_in(d.get("rate"), 0, 100)
        sup = u.int_in(d.get("sup"), 1, 99)
        pos = u.int_in(d.get("pos"), 1, 99)
        reg = u.int_in(d.get("reg"), 0, 10**15)
        g2b = u.int_in(d.get("g2b"), 0, 10**15)
        if None in (taxable, rate, sup, pos, reg, g2b):
            return u.inv(tid, "bad_input")
        if rate not in (0, 5, 12, 18, 28):
            return u.inv(tid, "bad_input")
        tax = u.div_he(taxable * rate, 100)
        if sup == pos:
            cgst = u.div_he(tax, 2)
            sgst = tax - cgst
            igst = 0
        else:
            cgst = 0
            sgst = 0
            igst = tax
        elig = min(reg, g2b, tax)
        if elig < 0:
            elig = 0
        risk = reg - elig
        if risk < 0:
            risk = 0
        return {
            "task_id": tid, "status": "valid",
            "cgst": cgst, "sgst": sgst, "igst": igst, "tax_total": tax,
            "eligible_itc": elig, "itc_at_risk": risk,
        }

    def fn_render_lodging(tid, d, u):
        req = ("rate", "nights", "clean", "pet", "s_bp", "c_bp", "t_bp", "clean_tax", "pet_tax")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        rate = u.int_in(d.get("rate"), 0, 10**12)
        nights = u.int_in(d.get("nights"), 1, 10000)
        clean = u.int_in(d.get("clean"), 0, 10**12)
        pet = u.int_in(d.get("pet"), 0, 10**12)
        s_bp = u.int_in(d.get("s_bp"), 0, 10000)
        c_bp = u.int_in(d.get("c_bp"), 0, 10000)
        t_bp = u.int_in(d.get("t_bp"), 0, 10000)
        ctax = u.int_in(d.get("clean_tax"), 0, 1)
        ptax = u.int_in(d.get("pet_tax"), 0, 1)
        if None in (rate, nights, clean, pet, s_bp, c_bp, t_bp, ctax, ptax):
            return u.inv(tid, "bad_input")
        lt = nights > 30
        lodging_base = 0 if lt else rate * nights
        fee_base = (clean if ctax == 1 else 0) + (pet if ptax == 1 else 0)
        base = lodging_base + fee_base
        st = u.div_he(base * s_bp, 10000)
        ct = u.div_he(base * c_bp, 10000)
        dt = u.div_he(base * t_bp, 10000)
        return {
            "task_id": tid, "status": "valid",
            "lodging_taxable": lodging_base, "fee_taxable": fee_base,
            "taxable_base": base, "long_term_exempt": 1 if lt else 0,
            "state_tax": st, "county_tax": ct, "city_tax": dt,
            "total_tax": st + ct + dt,
        }

    def fn_render_multistate(tid, d, u):
        req = ("wages", "home", "work", "days_home", "days_work", "threshold", "recip")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, sorted(missing))
        wages = u.int_in(d.get("wages"), 0, 10**15)
        home = u.int_in(d.get("home"), 1, 99)
        work = u.int_in(d.get("work"), 1, 99)
        dh = u.int_in(d.get("days_home"), 0, 3660)
        dw = u.int_in(d.get("days_work"), 0, 3660)
        thr = u.int_in(d.get("threshold"), 0, 3660)
        recip = u.int_in(d.get("recip"), 0, 1)
        if None in (wages, home, work, dh, dw, thr, recip):
            return u.inv(tid, "bad_input")
        total_days = dh + dw
        if total_days <= 0:
            return u.inv(tid, "bad_input")
        rap = 0
        tap = 0
        if home == work:
            resident = wages
            other = 0
        elif recip == 1:
            resident = wages
            other = 0
            rap = 1
        elif dw <= thr:
            resident = wages
            other = 0
            tap = 1
        else:
            other = u.div_he(wages * dw, total_days)
            resident = wages - other
        return {
            "task_id": tid, "status": "valid",
            "total_days": total_days, "resident_wages": resident,
            "work_wages": other, "reciprocity_applied": rap,
            "threshold_applied": tap, "total_wages": wages,
        }

    RENDER_FNS = {
        "fin-tax-garnishment-ccpa-caps": fn_render_ccpa,
        "fin-tax-gtl-sec79-table1-w2": fn_render_gtl,
        "fin-tax-india-gstr1-2b-3b-itc": fn_render_gst,
        "fin-tax-lodging-occupancy-str": fn_render_lodging,
        "fin-tax-multistate-w2-box15-17": fn_render_multistate,
    }
    return RENDER_FNS


def _init_b2():
    def render_naupa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("property_type", "owner_ssn_last4", "owner_zip", "dormancy_date", "trigger_date", "amount_cents", "reported_total_cents")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        codes = {"cash": "AC01", "checks": "CK01", "gift_card": "GC01"}
        pt = d["property_type"]
        if not isinstance(pt, str) or pt not in codes:
            return u.inv(tid, "BAD_PROPERTY_TYPE")
        ssn = u.int_in(d["owner_ssn_last4"], 0, 9999)
        if ssn is None:
            return u.inv(tid, "BAD_SSN")
        zp = u.int_in(d["owner_zip"], 501, 99999)
        if zp is None:
            return u.inv(tid, "BAD_ZIP")
        dd = u.parse_date(d["dormancy_date"])
        if dd is None:
            return u.inv(tid, "BAD_DORMANCY_DATE")
        td = u.parse_date(d["trigger_date"])
        if td is None or td < dd:
            return u.inv(tid, "BAD_TRIGGER_DATE")
        amt = u.int_in(d["amount_cents"], 1, 10**12)
        if amt is None:
            return u.inv(tid, "BAD_AMOUNT")
        tot = u.int_in(d["reported_total_cents"], 0, 10**12)
        if tot is None:
            return u.inv(tid, "BAD_TOTAL")
        if amt != tot:
            return u.inv(tid, "RECON_MISMATCH")
        return {"task_id": tid, "status": "valid", "naupa_code": codes[pt], "owner_ssn_last4": ssn,
                "owner_zip": zp, "dormancy_date": dd.isoformat(), "trigger_date": td.isoformat(),
                "amount_cents": amt, "reported_total_cents": tot}

    def render_nexus(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("state", "thr", "txn")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        state = u.str_id(d["state"], 80)
        if state is None or len(state) != 2 or any(ch < "A" or ch > "Z" for ch in state):
            return u.inv(tid, "BAD_STATE")
        thr = u.int_in(d["thr"], 1, 10**12)
        if thr is None:
            return u.inv(tid, "BAD_THRESHOLD")
        txn = u.int_in(d["txn"], 1, 10**6)
        if txn is None:
            return u.inv(tid, "BAD_TXN_THRESHOLD")
        csv_present = "invoices_csv" in d and d["invoices_csv"] is not None
        json_present = "invoices" in d and d["invoices"] is not None
        if not csv_present and not json_present:
            return u.need(tid, ["invoices"])
        rows = []
        if csv_present:
            raw = d["invoices_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            parsed = u.parse_csv(raw, ("date", "gross_cents", "retail_cents", "is_retail"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "BAD_CSV")
            if len(parsed) > 0 and isinstance(parsed[0], list) and len(parsed[0]) == 4 and parsed[0][0] == "date" and parsed[0][1] == "gross_cents":
                parsed = parsed[1:]
            if len(parsed) == 0:
                return u.inv(tid, "BAD_CSV")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "BAD_CSV")
                dt = u.parse_date(row[0])
                g = u.csv_int(row[1], 0, 10**12)
                r = u.csv_int(row[2], 0, 10**12)
                b = u.csv_bool(row[3])
                if dt is None or g is None or r is None or b is None:
                    return u.inv(tid, "BAD_CSV")
                rows.append((dt, g, r, b))
        else:
            inv = d["invoices"]
            if not isinstance(inv, list) or len(inv) == 0:
                return u.inv(tid, "BAD_INVOICES")
            for it in inv:
                if not isinstance(it, dict):
                    return u.inv(tid, "BAD_INVOICES")
                dt = u.parse_date(it.get("d"))
                g = u.int_in(it.get("g"), 0, 10**12)
                r = u.int_in(it.get("r"), 0, 10**12)
                b = it.get("ir")
                if dt is None or g is None or r is None or not isinstance(b, bool):
                    return u.inv(tid, "BAD_INVOICES")
                rows.append((dt, g, r, b))
        rows.sort(key=lambda x: x[0])
        crossing = None
        peak_retail = 0
        peak_txn = 0
        crossed_sales = False
        crossed_txns = False
        for i in range(len(rows)):
            cur = rows[i][0]
            co = cur.toordinal()
            s = 0
            c = 0
            for j in range(len(rows)):
                dtj, gj, rj, bj = rows[j]
                if 0 <= co - dtj.toordinal() <= 365:
                    c += 1
                    if bj:
                        s += rj
            if s > peak_retail:
                peak_retail = s
            if c > peak_txn:
                peak_txn = c
            if crossing is None and (s >= thr or c >= txn):
                crossing = cur
                crossed_sales = s >= thr
                crossed_txns = c >= txn
        return {"task_id": tid, "status": "valid", "state": state,
                "crossing_date": crossing.isoformat() if crossing is not None else None,
                "nexus": crossing is not None, "crossed_sales": crossed_sales, "crossed_txns": crossed_txns,
                "peak_retail_cents": peak_retail, "peak_txn_count": peak_txn}

    def render_ny(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("quarter", "year", "zone", "payroll_cents")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        q = d["quarter"]
        if not isinstance(q, str) or q not in ("Q1", "Q2", "Q3", "Q4"):
            return u.inv(tid, "BAD_QUARTER")
        yr = u.int_in(d["year"], 2000, 2100)
        if yr is None:
            return u.inv(tid, "BAD_YEAR")
        z = d["zone"]
        if not isinstance(z, str) or z not in ("zone1", "zone2"):
            return u.inv(tid, "BAD_ZONE")
        pay = u.int_in(d["payroll_cents"], 0, 10**12)
        if pay is None:
            return u.inv(tid, "BAD_PAYROLL")
        floor = 31250000
        rate = 60 if z == "zone1" else 34
        if pay <= floor:
            taxable = 0
            tax = 0
        else:
            taxable = pay
            tax = u.div_he(pay * rate, 10000)
        return {"task_id": tid, "status": "valid", "quarter": q, "year": yr, "zone": z,
                "rate_bps": rate, "payroll_cents": pay, "floor_cents": floor,
                "taxable_cents": taxable, "tax_cents": tax}

    def render_ohio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("work_rate_bps", "resident_rate_bps", "credit_percent", "credit_cap_bps", "wages_cents")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        wr = u.int_in(d["work_rate_bps"], 0, 1000)
        if wr is None:
            return u.inv(tid, "BAD_WORK_RATE")
        rr = u.int_in(d["resident_rate_bps"], 0, 1000)
        if rr is None:
            return u.inv(tid, "BAD_RESIDENT_RATE")
        cp = u.int_in(d["credit_percent"], 0, 100)
        if cp is None:
            return u.inv(tid, "BAD_CREDIT_PERCENT")
        cc = u.int_in(d["credit_cap_bps"], 0, 1000)
        if cc is None:
            return u.inv(tid, "BAD_CREDIT_CAP")
        wages = u.int_in(d["wages_cents"], 0, 10**12)
        if wages is None:
            return u.inv(tid, "BAD_WAGES")
        work_tax = u.div_he(wages * wr, 10000)
        res_tax = u.div_he(wages * rr, 10000)
        cap_tax = u.div_he(wages * cc, 10000)
        pct_tax = u.div_he(work_tax * cp, 100)
        credit = min(res_tax, work_tax, cap_tax, pct_tax)
        balance = res_tax - credit
        return {"task_id": tid, "status": "valid", "work_rate_bps": wr, "resident_rate_bps": rr,
                "credit_percent": cp, "credit_cap_bps": cc, "wages_cents": wages,
                "work_tax_cents": work_tax, "resident_tax_cents": res_tax,
                "credit_cents": credit, "balance_due_cents": balance}

    def render_pa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("work_psd", "resident_psd", "work_eit_bps", "resident_eit_bps", "wages_cents", "pay_periods", "annual_wages_cents")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        wp = u.str_id(d["work_psd"], 80)
        if wp is None or len(wp) != 6 or any(ch < "0" or ch > "9" for ch in wp):
            return u.inv(tid, "BAD_WORK_PSD")
        rp = u.str_id(d["resident_psd"], 80)
        if rp is None or len(rp) != 6 or any(ch < "0" or ch > "9" for ch in rp):
            return u.inv(tid, "BAD_RESIDENT_PSD")
        we = u.int_in(d["work_eit_bps"], 0, 1000)
        if we is None:
            return u.inv(tid, "BAD_WORK_EIT")
        re = u.int_in(d["resident_eit_bps"], 0, 1000)
        if re is None:
            return u.inv(tid, "BAD_RESIDENT_EIT")
        wages = u.int_in(d["wages_cents"], 0, 10**12)
        if wages is None:
            return u.inv(tid, "BAD_WAGES")
        pp = u.int_in(d["pay_periods"], 1, 52)
        if pp is None:
            return u.inv(tid, "BAD_PAY_PERIODS")
        aw = u.int_in(d["annual_wages_cents"], 0, 10**12)
        if aw is None:
            return u.inv(tid, "BAD_ANNUAL_WAGES")
        work_eit = u.div_he(wages * we, 10000)
        res_eit = u.div_he(wages * re, 10000)
        greater = work_eit if work_eit >= res_eit else res_eit
        balance = greater - work_eit
        lst_annual = 0 if aw <= 1560000 else 5200
        lst_period = u.div_he(lst_annual, pp)
        return {"task_id": tid, "status": "valid", "work_psd": wp, "resident_psd": rp,
                "work_eit_bps": we, "resident_eit_bps": re, "wages_cents": wages,
                "work_eit_cents": work_eit, "resident_eit_cents": res_eit,
                "greater_eit_cents": greater, "balance_due_cents": balance,
                "lst_annual_cents": lst_annual, "lst_per_period_cents": lst_period}

    RENDER_FNS = {
        "fin-tax-naupa-unclaimed-report": render_naupa,
        "fin-tax-nexus-crossing-date": render_nexus,
        "fin-tax-ny-mctmt-zone-payroll": render_ny,
        "fin-tax-ohio-rita-cca-reciprocity": render_ohio,
        "fin-tax-pa-act32-psd-eit-lst": render_pa,
    }
    return RENDER_FNS


def _init_b3():
    def r_scorp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        req = ("wages_c", "health_c", "hsa_c")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vals = []
        for k in req:
            v = d.get(k)
            if isinstance(v, bool) or not isinstance(v, int):
                return u.inv(tid, "invalid_field")
            x = u.int_in(v, 0, 10**13)
            if x is None:
                return u.inv(tid, "invalid_field")
            vals.append(x)
        w, h, s = vals
        return {
            "task_id": tid, "status": "valid", "box1_c": w + h + s,
            "box3_c": w, "box5_c": w, "box14_c": h + s,
            "futa_c": w, "excl_fica_c": h + s,
        }

    def r_gst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        req = ("s1", "s2", "s3", "p1", "p2", "p3", "rc", "tr", "rb")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vals = []
        for k in req:
            v = d.get(k)
            if isinstance(v, bool) or not isinstance(v, int):
                return u.inv(tid, "invalid_field")
            hi = 10000 if k == "rb" else 10**13
            x = u.int_in(v, 0, hi)
            if x is None:
                return u.inv(tid, "invalid_field")
            vals.append(x)
        s1, s2, s3, p1, p2, p3, rc, tr, rb = vals
        b4 = s1 + s2 + s3
        b8 = p1 + p2 + p3
        output = u.div_he((s1 + rc) * rb, 10000) - tr
        inp = u.div_he(p1 * rb, 10000)
        net = output - inp
        return {
            "task_id": tid, "status": "valid",
            "box1_c": s1, "box2_c": s2, "box3_c": s3, "box4_c": b4,
            "box5_c": p1, "box6_c": p2, "box7_c": p3, "box8_c": b8,
            "output_c": output, "input_c": inp, "net_c": net,
        }

    def r_1099(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        req = ("payout_c", "txns", "state")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pv = d.get("payout_c")
        tv = d.get("txns")
        sv = d.get("state")
        if isinstance(pv, bool) or not isinstance(pv, int):
            return u.inv(tid, "invalid_field")
        if isinstance(tv, bool) or not isinstance(tv, int):
            return u.inv(tid, "invalid_field")
        if not isinstance(sv, str):
            return u.inv(tid, "invalid_field")
        p = u.int_in(pv, 0, 10**13)
        t = u.int_in(tv, 0, 1000000)
        st = u.str_id(sv, cap=8)
        if p is None or t is None or st is None:
            return u.inv(tid, "invalid_field")
        if st in ("MA", "VT", "MD", "VA"):
            th, mt = 60000, 0
        elif st in ("IL", "NJ"):
            th, mt = 100000, 4
        else:
            return u.inv(tid, "invalid_field")
        return {
            "task_id": tid, "status": "valid", "threshold_c": th,
            "min_txns": mt, "triggered": bool(p >= th and t >= mt),
        }

    def r_pfml(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        req = ("state", "wages_c", "ytd_c", "emps")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sv = d.get("state")
        wv = d.get("wages_c")
        yv = d.get("ytd_c")
        ev = d.get("emps")
        if not isinstance(sv, str):
            return u.inv(tid, "invalid_field")
        for v in (wv, yv, ev):
            if isinstance(v, bool) or not isinstance(v, int):
                return u.inv(tid, "invalid_field")
        st = u.str_id(sv, cap=8)
        w = u.int_in(wv, 0, 10**13)
        ytd = u.int_in(yv, 0, 10**13)
        emps = u.int_in(ev, 0, 1000000)
        if st is None or w is None or ytd is None or emps is None:
            return u.inv(tid, "invalid_field")
        if st == "NY":
            ee, er, cap, wl = 3880, 0, 35000000, 0
        elif st == "CA":
            ee, er, cap, wl = 11000, 0, 10**13, 0
        elif st == "MA":
            ee, er, cap, wl = 4600, 4200, 17624200, 25
        elif st == "WA":
            ee, er, cap, wl = 6400, 2500, 16800000, 0
        elif st == "NJ":
            ee, er, cap, wl = 1450, 1000, 16170000, 50
        elif st == "CO":
            ee, er, cap, wl = 4500, 4500, 16860000, 25
        else:
            return u.inv(tid, "invalid_field")
        rem = cap - ytd
        if rem < 0:
            rem = 0
        taxable = w if w < rem else rem
        waived = bool(wl > 0 and emps < wl)
        ee_tax = u.div_he(taxable * ee, 1000000)
        er_tax = 0 if waived else u.div_he(taxable * er, 1000000)
        orem = 16860000 - ytd
        if orem < 0:
            orem = 0
        obase = w if w < orem else orem
        oasdi = u.div_he(obase * 62000, 1000000)
        return {
            "task_id": tid, "status": "valid", "taxable_c": taxable,
            "ee_c": ee_tax, "er_c": er_tax, "er_waived": waived,
            "oasdi_c": oasdi, "total_ee_c": ee_tax + oasdi, "total_er_c": er_tax,
        }

    def r_supp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        req = ("supp_c", "ytd_supp_c", "reg_c")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vals = []
        for k in req:
            v = d.get(k)
            if isinstance(v, bool) or not isinstance(v, int):
                return u.inv(tid, "invalid_field")
            x = u.int_in(v, 0, 10**13)
            if x is None:
                return u.inv(tid, "invalid_field")
            vals.append(x)
        supp, ytd, reg = vals
        rem = 100000000 - ytd
        if rem < 0:
            rem = 0
        b22 = supp if supp < rem else rem
        b37 = supp - b22
        flat = u.div_he(b22 * 220000, 1000000) + u.div_he(b37 * 370000, 1000000)
        edges = (1192500, 4847500, 10335000, 19730000, 25052500, 62635000)
        rates = (100000, 120000, 220000, 240000, 320000, 350000)
        def atax(x):
            tax = 0
            lo = 0
            for i in range(6):
                hi = edges[i]
                if x > lo:
                    top = x if x < hi else hi
                    if top > lo:
                        tax += u.div_he((top - lo) * rates[i], 1000000)
                lo = hi
            if x > 62635000:
                tax += u.div_he((x - 62635000) * 370000, 1000000)
            return tax
        agg = atax(reg + supp) - atax(reg)
        return {
            "task_id": tid, "status": "valid", "base22_c": b22, "base37_c": b37,
            "flat_c": flat, "agg_c": agg, "diff_c": flat - agg,
            "ytd_total_c": ytd + supp,
        }

    RENDER_FNS = {
        "fin-tax-scorp-2pct-health-w2": r_scorp,
        "fin-tax-sg-nz-gst-f5-return": r_gst,
        "fin-tax-state-1099k-thresholds": r_1099,
        "fin-tax-state-pfml-wage-splits": r_pfml,
        "fin-tax-supplemental-22pct-37pct": r_supp,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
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
