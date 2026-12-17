#!/usr/bin/env python3
"""Clean-room independent verifier for fin-tax-final-paycheck-pto-laws."""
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
    def fn_check_pto(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_input")
        req = ["state", "hours_worked", "hourly_rate_cents", "pto_hours", "pto_policy", "tax_rate_bps"]
        miss = []
        for k in req:
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        for k in d.keys():
            if k not in req:
                return u.inv(tid, "invalid_input")
        st = u.str_id(d["state"], 2)
        pol = u.str_id(d["pto_policy"], 7)
        hrs = u.int_in(d["hours_worked"], 0, 1000)
        rate = u.int_in(d["hourly_rate_cents"], 0, 100000000)
        pto = u.int_in(d["pto_hours"], 0, 1000)
        tbps = u.int_in(d["tax_rate_bps"], 0, 10000)
        if st not in ("CA", "CO", "IL", "MA", "MT", "NE", "ND", "WI", "TX") or st is None:
            return u.inv(tid, "invalid_input")
        if pol not in ("payout", "forfeit") or pol is None:
            return u.inv(tid, "invalid_input")
        if hrs is None or rate is None or pto is None or tbps is None:
            return u.inv(tid, "invalid_input")
        mandated = st in ("CA", "CO", "IL", "MA", "MT", "NE", "ND", "WI")
        reg_h = 40 if hrs > 40 else hrs
        ot_h = hrs - reg_h
        gross = reg_h * rate + u.div_he(rate * ot_h * 3, 2)
        paid_pto = pto if mandated else (pto if pol == "payout" else 0)
        gross = gross + paid_pto * rate
        tax = u.div_he(gross * tbps, 10000)
        return {"task_id": tid, "status": "valid", "state": st, "pto_mandated": mandated,
                "pto_paid_hours": paid_pto, "gross_pay_cents": gross,
                "tax_withheld_cents": tax, "net_pay_cents": gross - tax}

    def fn_check_flsa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_input")
        req = ["hours_a", "rate_a_cents", "hours_b", "rate_b_cents", "bonus_cents"]
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if len(d) != len(req) or any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        ha = u.int_in(d["hours_a"], 0, 168)
        ra = u.int_in(d["rate_a_cents"], 0, 10000000)
        hb = u.int_in(d["hours_b"], 0, 168)
        rb = u.int_in(d["rate_b_cents"], 0, 10000000)
        bonus = u.int_in(d["bonus_cents"], 0, 1000000000)
        if None in (ha, ra, hb, rb, bonus):
            return u.inv(tid, "invalid_input")
        total = ha + hb
        if total <= 0:
            return u.inv(tid, "invalid_input")
        straight = ha * ra + hb * rb
        pool = straight + bonus
        ot_h = total - 40 if total > 40 else 0
        return {"task_id": tid, "status": "valid", "total_hours": total, "overtime_hours": ot_h,
                "straight_cents": straight, "regular_rate_cents": u.div_he(pool, total),
                "ot_premium_cents": u.div_he(pool * ot_h, total * 2),
                "total_gross_cents": straight + bonus + u.div_he(pool * ot_h, total * 2)}

    def fn_check_720(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_input")
        req = ["gasoline_gallons", "diesel_gallons", "heavy_trucks", "truck_sale_cents", "covered_lives"]
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        gas = u.int_in(d["gasoline_gallons"], 0, 1000000000)
        die = u.int_in(d["diesel_gallons"], 0, 1000000000)
        trk = u.int_in(d["heavy_trucks"], 0, 100000)
        sale = u.int_in(d["truck_sale_cents"], 0, 100000000000)
        lives = u.int_in(d["covered_lives"], 0, 100000000)
        if gas is None or die is None or trk is None or sale is None or lives is None:
            return u.inv(tid, "invalid_input")
        gtax = u.div_he(gas * 184, 10)
        dtax = u.div_he(die * 244, 10)
        use = trk * 55000
        truck = u.div_he(sale * 12, 100)
        pcori = lives * 347
        return {"task_id": tid, "status": "valid", "gasoline_tax_cents": gtax,
                "diesel_tax_cents": dtax, "heavy_truck_use_tax_cents": use,
                "retail_truck_excise_cents": truck, "pcori_fee_cents": pcori,
                "total_form_720_cents": gtax + dtax + use + truck + pcori}

    def fn_check_940(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_input")
        req = ["state", "wages"]
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if len(d) != 2 or "state" not in d or "wages" not in d:
            return u.inv(tid, "invalid_input")
        st = u.str_id(d["state"], 2)
        if st is None or st not in ("CA", "NY", "VI", "TX"):
            return u.inv(tid, "invalid_input")
        raw = d["wages"]
        if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
            return u.inv(tid, "invalid_input")
        capped = 0
        for w in raw:
            v = u.int_in(w, 0, 100000000000)
            if v is None:
                return u.inv(tid, "invalid_input")
            capped += 700000 if v > 700000 else v
        addon = 0
        if st == "CA" or st == "NY":
            addon = 60
        elif st == "VI":
            addon = 360
        net = 60 + addon
        return {"task_id": tid, "status": "valid", "state": st, "employee_count": len(raw),
                "capped_wages_cents": capped, "credit_reduction_bps": addon,
                "net_rate_bps": net, "futac_cents": u.div_he(capped * net, 10000)}

    def fn_check_941(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "invalid_input")
        req = ["wages_cents", "fed_wh_cents", "oasdi_wages_cents", "medicare_wages_cents", "addl_medicare_wages_cents", "deposits"]
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        wages = u.int_in(d["wages_cents"], 0, 100000000000000)
        fed = u.int_in(d["fed_wh_cents"], 0, 100000000000000)
        oas = u.int_in(d["oasdi_wages_cents"], 0, 100000000000000)
        med = u.int_in(d["medicare_wages_cents"], 0, 100000000000000)
        addl = u.int_in(d["addl_medicare_wages_cents"], 0, 100000000000000)
        deps = d["deposits"]
        if None in (wages, fed, oas, med, addl):
            return u.inv(tid, "invalid_input")
        if not isinstance(deps, list) or len(deps) == 0 or len(deps) > 31:
            return u.inv(tid, "invalid_input")
        dep_sum = 0
        for x in deps:
            v = u.int_in(x, 0, 100000000000000)
            if v is None:
                return u.inv(tid, "invalid_input")
            dep_sum += v
        oas_tax = u.div_he((oas if oas < 16860000 else 16860000) * 124, 1000)
        med_tax = u.div_he(med * 29, 1000)
        addl_tax = u.div_he(addl * 9, 1000)
        total = fed + oas_tax + med_tax + addl_tax
        if dep_sum != total:
            return u.inv(tid, "sched_b_mismatch")
        return {"task_id": tid, "status": "valid", "line2_wages_cents": wages,
                "line3_fed_wh_cents": fed, "line5a_oasdi_cents": oas_tax,
                "line5c_medicare_cents": med_tax, "line5d_addl_medicare_cents": addl_tax,
                "line12_total_cents": total, "schedule_b_deposits_cents": dep_sum, "tied": True}

    CHECK_FNS = {
        "fin-tax-final-paycheck-pto-laws": fn_check_pto,
        "fin-tax-flsa-weighted-avg-ot": fn_check_flsa,
        "fin-tax-form-720-excise-pcori": fn_check_720,
        "fin-tax-form-940-futa-credit-red": fn_check_940,
        "fin-tax-form-941-sched-b-tie": fn_check_941,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_ccpa(tid, d, u):
        fields = ("gross", "tax", "cap", "support", "creditor", "levy", "exempt")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = sorted([f for f in fields if f not in d])
        if absent:
            return u.need(tid, absent)
        g = u.int_in(d.get("gross"), 0, 10**12)
        t = u.int_in(d.get("tax"), 0, 10**12)
        c = u.int_in(d.get("cap"), 0, 100)
        s = u.int_in(d.get("support"), 0, 10**12)
        r = u.int_in(d.get("creditor"), 0, 10**12)
        l = u.int_in(d.get("levy"), 0, 10**12)
        e = u.int_in(d.get("exempt"), 0, 10**12)
        if g is None or t is None or c is None or s is None or r is None or l is None or e is None:
            return u.inv(tid, "bad_input")
        if c not in (50, 55, 60, 65) or t > g:
            return u.inv(tid, "bad_input")
        dis = g - t
        sc = u.div_he(dis * c, 100)
        sw = min(s, sc)
        cc = u.div_he(dis * 25, 100)
        left = dis - sw
        if cc > left:
            cc = left
        if cc < 0:
            cc = 0
        cw = min(r, cc)
        lc = dis - e - sw - cw
        if lc < 0:
            lc = 0
        lw = min(l, lc)
        tw = sw + cw + lw
        return {
            "task_id": tid, "status": "valid",
            "disposable": dis, "support_w": sw, "creditor_w": cw,
            "levy_w": lw, "total_w": tw, "remaining": dis - tw,
        }

    def fn_check_gtl(tid, d, u):
        req = ("coverage", "age", "months", "contrib")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = sorted([f for f in req if f not in d])
        if absent:
            return u.need(tid, absent)
        cov = u.int_in(d.get("coverage"), 0, 10**9)
        age = u.int_in(d.get("age"), 0, 120)
        mon = u.int_in(d.get("months"), 1, 12)
        con = u.int_in(d.get("contrib"), 0, 10**12)
        if cov is None or age is None or mon is None or con is None:
            return u.inv(tid, "bad_input")
        over = cov - 50000
        if over < 0:
            over = 0
        units = over // 1000
        bands = ((25, 5), (30, 6), (35, 8), (40, 9), (45, 10), (50, 15),
                 (55, 23), (60, 43), (65, 66), (70, 127), (121, 206))
        rc = 206
        for upper, rv in bands:
            if age < upper:
                rc = rv
                break
        mcost = units * rc
        acost = mcost * mon
        imp = acost - con
        if imp < 0:
            imp = 0
        return {
            "task_id": tid, "status": "valid",
            "excess": over, "blocks": units, "rate_cents": rc,
            "monthly": mcost, "annual": acost, "imputed": imp,
        }

    def fn_check_gst(tid, d, u):
        req = ("taxable", "rate", "sup", "pos", "reg", "g2b")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = sorted([f for f in req if f not in d])
        if absent:
            return u.need(tid, absent)
        tv = u.int_in(d.get("taxable"), 0, 10**15)
        rt = u.int_in(d.get("rate"), 0, 100)
        sp = u.int_in(d.get("sup"), 1, 99)
        ps = u.int_in(d.get("pos"), 1, 99)
        rg = u.int_in(d.get("reg"), 0, 10**15)
        gb = u.int_in(d.get("g2b"), 0, 10**15)
        if tv is None or rt is None or sp is None or ps is None or rg is None or gb is None:
            return u.inv(tid, "bad_input")
        if rt not in (0, 5, 12, 18, 28):
            return u.inv(tid, "bad_input")
        tt = u.div_he(tv * rt, 100)
        c1 = 0
        s1 = 0
        i1 = 0
        if sp == ps:
            c1 = u.div_he(tt, 2)
            s1 = tt - c1
        else:
            i1 = tt
        el = min(rg, gb, tt)
        if el < 0:
            el = 0
        rk = rg - el
        if rk < 0:
            rk = 0
        return {
            "task_id": tid, "status": "valid",
            "cgst": c1, "sgst": s1, "igst": i1, "tax_total": tt,
            "eligible_itc": el, "itc_at_risk": rk,
        }

    def fn_check_lodging(tid, d, u):
        req = ("rate", "nights", "clean", "pet", "s_bp", "c_bp", "t_bp", "clean_tax", "pet_tax")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = sorted([f for f in req if f not in d])
        if absent:
            return u.need(tid, absent)
        rt = u.int_in(d.get("rate"), 0, 10**12)
        ni = u.int_in(d.get("nights"), 1, 10000)
        cl = u.int_in(d.get("clean"), 0, 10**12)
        pe = u.int_in(d.get("pet"), 0, 10**12)
        sb = u.int_in(d.get("s_bp"), 0, 10000)
        cb = u.int_in(d.get("c_bp"), 0, 10000)
        tb = u.int_in(d.get("t_bp"), 0, 10000)
        ct = u.int_in(d.get("clean_tax"), 0, 1)
        pt = u.int_in(d.get("pet_tax"), 0, 1)
        if None in (rt, ni, cl, pe, sb, cb, tb, ct, pt):
            return u.inv(tid, "bad_input")
        exempt = ni > 30
        lb = 0 if exempt else rt * ni
        fb = (cl if ct == 1 else 0) + (pe if pt == 1 else 0)
        bs = lb + fb
        s1 = u.div_he(bs * sb, 10000)
        c1 = u.div_he(bs * cb, 10000)
        t1 = u.div_he(bs * tb, 10000)
        return {
            "task_id": tid, "status": "valid",
            "lodging_taxable": lb, "fee_taxable": fb,
            "taxable_base": bs, "long_term_exempt": 1 if exempt else 0,
            "state_tax": s1, "county_tax": c1, "city_tax": t1,
            "total_tax": s1 + c1 + t1,
        }

    def fn_check_multistate(tid, d, u):
        req = ("wages", "home", "work", "days_home", "days_work", "threshold", "recip")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = sorted([f for f in req if f not in d])
        if absent:
            return u.need(tid, absent)
        wg = u.int_in(d.get("wages"), 0, 10**15)
        hm = u.int_in(d.get("home"), 1, 99)
        wk = u.int_in(d.get("work"), 1, 99)
        dh = u.int_in(d.get("days_home"), 0, 3660)
        dw = u.int_in(d.get("days_work"), 0, 3660)
        th = u.int_in(d.get("threshold"), 0, 3660)
        rc = u.int_in(d.get("recip"), 0, 1)
        if wg is None or hm is None or wk is None or dh is None or dw is None or th is None or rc is None:
            return u.inv(tid, "bad_input")
        td = dh + dw
        if td <= 0:
            return u.inv(tid, "bad_input")
        ra = 0
        ta = 0
        if hm == wk:
            res = wg
            oth = 0
        elif rc == 1:
            res = wg
            oth = 0
            ra = 1
        elif dw <= th:
            res = wg
            oth = 0
            ta = 1
        else:
            oth = u.div_he(wg * dw, td)
            res = wg - oth
        return {
            "task_id": tid, "status": "valid",
            "total_days": td, "resident_wages": res,
            "work_wages": oth, "reciprocity_applied": ra,
            "threshold_applied": ta, "total_wages": wg,
        }

    CHECK_FNS = {
        "fin-tax-garnishment-ccpa-caps": fn_check_ccpa,
        "fin-tax-gtl-sec79-table1-w2": fn_check_gtl,
        "fin-tax-india-gstr1-2b-3b-itc": fn_check_gst,
        "fin-tax-lodging-occupancy-str": fn_check_lodging,
        "fin-tax-multistate-w2-box15-17": fn_check_multistate,
    }
    return CHECK_FNS


def _init_b2():
    def check_naupa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        fields = ("property_type", "owner_ssn_last4", "owner_zip", "dormancy_date", "trigger_date", "amount_cents", "reported_total_cents")
        gone = []
        for k in fields:
            if k not in d or d[k] is None:
                gone.append(k)
        if gone:
            return u.need(tid, gone)
        table = {"cash": "AC01", "checks": "CK01", "gift_card": "GC01"}
        kind = d["property_type"]
        if not isinstance(kind, str) or kind not in table:
            return u.inv(tid, "BAD_PROPERTY_TYPE")
        last4 = u.int_in(d["owner_ssn_last4"], 0, 9999)
        if last4 is None:
            return u.inv(tid, "BAD_SSN")
        zipc = u.int_in(d["owner_zip"], 501, 99999)
        if zipc is None:
            return u.inv(tid, "BAD_ZIP")
        dorm = u.parse_date(d["dormancy_date"])
        if dorm is None:
            return u.inv(tid, "BAD_DORMANCY_DATE")
        trig = u.parse_date(d["trigger_date"])
        if trig is None or trig < dorm:
            return u.inv(tid, "BAD_TRIGGER_DATE")
        cents = u.int_in(d["amount_cents"], 1, 10**12)
        if cents is None:
            return u.inv(tid, "BAD_AMOUNT")
        total = u.int_in(d["reported_total_cents"], 0, 10**12)
        if total is None:
            return u.inv(tid, "BAD_TOTAL")
        if cents != total:
            return u.inv(tid, "RECON_MISMATCH")
        return {"task_id": tid, "status": "valid", "naupa_code": table[kind], "owner_ssn_last4": last4,
                "owner_zip": zipc, "dormancy_date": dorm.isoformat(), "trigger_date": trig.isoformat(),
                "amount_cents": cents, "reported_total_cents": total}

    def check_nexus(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        needed = ("state", "thr", "txn")
        absent = []
        for k in needed:
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        st = u.str_id(d["state"], 80)
        if st is None or len(st) != 2 or any(ch < "A" or ch > "Z" for ch in st):
            return u.inv(tid, "BAD_STATE")
        threshold = u.int_in(d["thr"], 1, 10**12)
        if threshold is None:
            return u.inv(tid, "BAD_THRESHOLD")
        txthr = u.int_in(d["txn"], 1, 10**6)
        if txthr is None:
            return u.inv(tid, "BAD_TXN_THRESHOLD")
        has_csv = "invoices_csv" in d and d["invoices_csv"] is not None
        has_json = "invoices" in d and d["invoices"] is not None
        if not has_csv and not has_json:
            return u.need(tid, ["invoices"])
        data = []
        if has_csv:
            raw = d["invoices_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            got = u.parse_csv(raw, ("date", "gross_cents", "retail_cents", "is_retail"), max_rows=50)
            if got is None:
                return u.inv(tid, "BAD_CSV")
            if len(got) > 0 and isinstance(got[0], list) and len(got[0]) == 4 and got[0][0] == "date" and got[0][1] == "gross_cents":
                got = got[1:]
            if len(got) == 0:
                return u.inv(tid, "BAD_CSV")
            for row in got:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "BAD_CSV")
                day = u.parse_date(row[0])
                gross = u.csv_int(row[1], 0, 10**12)
                retail = u.csv_int(row[2], 0, 10**12)
                flag = u.csv_bool(row[3])
                if day is None or gross is None or retail is None or flag is None:
                    return u.inv(tid, "BAD_CSV")
                data.append((day, gross, retail, flag))
        else:
            arr = d["invoices"]
            if not isinstance(arr, list) or len(arr) == 0:
                return u.inv(tid, "BAD_INVOICES")
            for obj in arr:
                if not isinstance(obj, dict):
                    return u.inv(tid, "BAD_INVOICES")
                day = u.parse_date(obj.get("d"))
                gross = u.int_in(obj.get("g"), 0, 10**12)
                retail = u.int_in(obj.get("r"), 0, 10**12)
                flag = obj.get("ir")
                if day is None or gross is None or retail is None or not isinstance(flag, bool):
                    return u.inv(tid, "BAD_INVOICES")
                data.append((day, gross, retail, flag))
        data.sort(key=lambda y: y[0])
        hit = None
        best_retail = 0
        best_txn = 0
        did_sales = False
        did_txns = False
        for i in range(len(data)):
            today = data[i][0]
            base = today.toordinal()
            rsum = 0
            cnt = 0
            for j in range(len(data)):
                dj, gj, rj, fj = data[j]
                if 0 <= base - dj.toordinal() <= 365:
                    cnt += 1
                    if fj:
                        rsum += rj
            if rsum > best_retail:
                best_retail = rsum
            if cnt > best_txn:
                best_txn = cnt
            if hit is None and (rsum >= threshold or cnt >= txthr):
                hit = today
                did_sales = rsum >= threshold
                did_txns = cnt >= txthr
        return {"task_id": tid, "status": "valid", "state": st,
                "crossing_date": hit.isoformat() if hit is not None else None,
                "nexus": hit is not None, "crossed_sales": did_sales, "crossed_txns": did_txns,
                "peak_retail_cents": best_retail, "peak_txn_count": best_txn}

    def check_ny(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        want = ("quarter", "year", "zone", "payroll_cents")
        lacking = []
        for k in want:
            if k not in d or d[k] is None:
                lacking.append(k)
        if lacking:
            return u.need(tid, lacking)
        qtr = d["quarter"]
        if not isinstance(qtr, str) or qtr not in ("Q1", "Q2", "Q3", "Q4"):
            return u.inv(tid, "BAD_QUARTER")
        year = u.int_in(d["year"], 2000, 2100)
        if year is None:
            return u.inv(tid, "BAD_YEAR")
        zn = d["zone"]
        if not isinstance(zn, str) or zn not in ("zone1", "zone2"):
            return u.inv(tid, "BAD_ZONE")
        payroll = u.int_in(d["payroll_cents"], 0, 10**12)
        if payroll is None:
            return u.inv(tid, "BAD_PAYROLL")
        base = 31250000
        bps = 60 if zn == "zone1" else 34
        if payroll <= base:
            taxable = 0
            owed = 0
        else:
            taxable = payroll
            owed = u.div_he(payroll * bps, 10000)
        return {"task_id": tid, "status": "valid", "quarter": qtr, "year": year, "zone": zn,
                "rate_bps": bps, "payroll_cents": payroll, "floor_cents": base,
                "taxable_cents": taxable, "tax_cents": owed}

    def check_ohio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        want = ("work_rate_bps", "resident_rate_bps", "credit_percent", "credit_cap_bps", "wages_cents")
        lacking = []
        for k in want:
            if k not in d or d[k] is None:
                lacking.append(k)
        if lacking:
            return u.need(tid, lacking)
        wrate = u.int_in(d["work_rate_bps"], 0, 1000)
        if wrate is None:
            return u.inv(tid, "BAD_WORK_RATE")
        rrate = u.int_in(d["resident_rate_bps"], 0, 1000)
        if rrate is None:
            return u.inv(tid, "BAD_RESIDENT_RATE")
        pct = u.int_in(d["credit_percent"], 0, 100)
        if pct is None:
            return u.inv(tid, "BAD_CREDIT_PERCENT")
        cap = u.int_in(d["credit_cap_bps"], 0, 1000)
        if cap is None:
            return u.inv(tid, "BAD_CREDIT_CAP")
        pay = u.int_in(d["wages_cents"], 0, 10**12)
        if pay is None:
            return u.inv(tid, "BAD_WAGES")
        wtax = u.div_he(pay * wrate, 10000)
        rtax = u.div_he(pay * rrate, 10000)
        captax = u.div_he(pay * cap, 10000)
        pcttax = u.div_he(wtax * pct, 100)
        cr = min(rtax, wtax, captax, pcttax)
        due = rtax - cr
        return {"task_id": tid, "status": "valid", "work_rate_bps": wrate, "resident_rate_bps": rrate,
                "credit_percent": pct, "credit_cap_bps": cap, "wages_cents": pay,
                "work_tax_cents": wtax, "resident_tax_cents": rtax,
                "credit_cents": cr, "balance_due_cents": due}

    def check_pa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        want = ("work_psd", "resident_psd", "work_eit_bps", "resident_eit_bps", "wages_cents", "pay_periods", "annual_wages_cents")
        lacking = []
        for k in want:
            if k not in d or d[k] is None:
                lacking.append(k)
        if lacking:
            return u.need(tid, lacking)
        wpsd = u.str_id(d["work_psd"], 80)
        if wpsd is None or len(wpsd) != 6 or any(ch < "0" or ch > "9" for ch in wpsd):
            return u.inv(tid, "BAD_WORK_PSD")
        rpsd = u.str_id(d["resident_psd"], 80)
        if rpsd is None or len(rpsd) != 6 or any(ch < "0" or ch > "9" for ch in rpsd):
            return u.inv(tid, "BAD_RESIDENT_PSD")
        weit = u.int_in(d["work_eit_bps"], 0, 1000)
        if weit is None:
            return u.inv(tid, "BAD_WORK_EIT")
        reit = u.int_in(d["resident_eit_bps"], 0, 1000)
        if reit is None:
            return u.inv(tid, "BAD_RESIDENT_EIT")
        pay = u.int_in(d["wages_cents"], 0, 10**12)
        if pay is None:
            return u.inv(tid, "BAD_WAGES")
        periods = u.int_in(d["pay_periods"], 1, 52)
        if periods is None:
            return u.inv(tid, "BAD_PAY_PERIODS")
        annual = u.int_in(d["annual_wages_cents"], 0, 10**12)
        if annual is None:
            return u.inv(tid, "BAD_ANNUAL_WAGES")
        wtax = u.div_he(pay * weit, 10000)
        rtax = u.div_he(pay * reit, 10000)
        higher = wtax if wtax >= rtax else rtax
        due = higher - wtax
        year_lst = 0 if annual <= 1560000 else 5200
        period_lst = u.div_he(year_lst, periods)
        return {"task_id": tid, "status": "valid", "work_psd": wpsd, "resident_psd": rpsd,
                "work_eit_bps": weit, "resident_eit_bps": reit, "wages_cents": pay,
                "work_eit_cents": wtax, "resident_eit_cents": rtax,
                "greater_eit_cents": higher, "balance_due_cents": due,
                "lst_annual_cents": year_lst, "lst_per_period_cents": period_lst}

    CHECK_FNS = {
        "fin-tax-naupa-unclaimed-report": check_naupa,
        "fin-tax-nexus-crossing-date": check_nexus,
        "fin-tax-ny-mctmt-zone-payroll": check_ny,
        "fin-tax-ohio-rita-cca-reciprocity": check_ohio,
        "fin-tax-pa-act32-psd-eit-lst": check_pa,
    }
    return CHECK_FNS


def _init_b3():
    def c_scorp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        keys = ("wages_c", "health_c", "hsa_c")
        missing = [k for k in keys if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        nums = []
        for k in keys:
            raw = d.get(k)
            if type(raw) is bool or not isinstance(raw, int):
                return u.inv(tid, "invalid_field")
            val = u.int_in(raw, 0, 10**13)
            if val is None:
                return u.inv(tid, "invalid_field")
            nums.append(val)
        w, h, s = nums
        return {
            "task_id": tid, "status": "valid", "box1_c": w + h + s,
            "box3_c": w, "box5_c": w, "box14_c": h + s,
            "futa_c": w, "excl_fica_c": h + s,
        }

    def c_gst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        keys = ("s1", "s2", "s3", "p1", "p2", "p3", "rc", "tr", "rb")
        missing = [k for k in keys if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        nums = []
        for k in keys:
            raw = d.get(k)
            if type(raw) is bool or not isinstance(raw, int):
                return u.inv(tid, "invalid_field")
            limit = 10000 if k == "rb" else 10**13
            val = u.int_in(raw, 0, limit)
            if val is None:
                return u.inv(tid, "invalid_field")
            nums.append(val)
        s1, s2, s3, p1, p2, p3, rc, tr, rb = nums
        output_tax = u.div_he((s1 + rc) * rb, 10000) - tr
        input_tax = u.div_he(p1 * rb, 10000)
        return {
            "task_id": tid, "status": "valid",
            "box1_c": s1, "box2_c": s2, "box3_c": s3, "box4_c": s1 + s2 + s3,
            "box5_c": p1, "box6_c": p2, "box7_c": p3, "box8_c": p1 + p2 + p3,
            "output_c": output_tax, "input_c": input_tax, "net_c": output_tax - input_tax,
        }

    def c_1099(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        keys = ("payout_c", "txns", "state")
        missing = [k for k in keys if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        payout_raw = d.get("payout_c")
        txns_raw = d.get("txns")
        state_raw = d.get("state")
        if type(payout_raw) is bool or not isinstance(payout_raw, int):
            return u.inv(tid, "invalid_field")
        if type(txns_raw) is bool or not isinstance(txns_raw, int):
            return u.inv(tid, "invalid_field")
        if not isinstance(state_raw, str):
            return u.inv(tid, "invalid_field")
        payout = u.int_in(payout_raw, 0, 10**13)
        txns = u.int_in(txns_raw, 0, 1000000)
        state = u.str_id(state_raw, cap=8)
        if payout is None or txns is None or state is None:
            return u.inv(tid, "invalid_field")
        table = {
            "MA": (60000, 0), "VT": (60000, 0), "MD": (60000, 0), "VA": (60000, 0),
            "IL": (100000, 4), "NJ": (100000, 4),
        }
        if state not in table:
            return u.inv(tid, "invalid_field")
        threshold, min_txns = table[state]
        return {
            "task_id": tid, "status": "valid", "threshold_c": threshold,
            "min_txns": min_txns, "triggered": bool(payout >= threshold and txns >= min_txns),
        }

    def c_pfml(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        keys = ("state", "wages_c", "ytd_c", "emps")
        missing = [k for k in keys if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        state_raw = d.get("state")
        wages_raw = d.get("wages_c")
        ytd_raw = d.get("ytd_c")
        emps_raw = d.get("emps")
        if not isinstance(state_raw, str):
            return u.inv(tid, "invalid_field")
        if type(wages_raw) is bool or not isinstance(wages_raw, int):
            return u.inv(tid, "invalid_field")
        if type(ytd_raw) is bool or not isinstance(ytd_raw, int):
            return u.inv(tid, "invalid_field")
        if type(emps_raw) is bool or not isinstance(emps_raw, int):
            return u.inv(tid, "invalid_field")
        state = u.str_id(state_raw, cap=8)
        wages = u.int_in(wages_raw, 0, 10**13)
        ytd = u.int_in(ytd_raw, 0, 10**13)
        emps = u.int_in(emps_raw, 0, 1000000)
        if state is None or wages is None or ytd is None or emps is None:
            return u.inv(tid, "invalid_field")
        table = {
            "NY": (3880, 0, 35000000, 0), "CA": (11000, 0, 10**13, 0),
            "MA": (4600, 4200, 17624200, 25), "WA": (6400, 2500, 16800000, 0),
            "NJ": (1450, 1000, 16170000, 50), "CO": (4500, 4500, 16860000, 25),
        }
        if state not in table:
            return u.inv(tid, "invalid_field")
        ee_ppm, er_ppm, cap_c, waiver_lt = table[state]
        room = cap_c - ytd
        taxable = wages if wages < room else (room if room > 0 else 0)
        waived = bool(waiver_lt > 0 and emps < waiver_lt)
        ee_tax = u.div_he(taxable * ee_ppm, 1000000)
        er_tax = 0 if waived else u.div_he(taxable * er_ppm, 1000000)
        oroom = 16860000 - ytd
        oasdi_base = wages if wages < oroom else (oroom if oroom > 0 else 0)
        oasdi = u.div_he(oasdi_base * 62000, 1000000)
        return {
            "task_id": tid, "status": "valid", "taxable_c": taxable,
            "ee_c": ee_tax, "er_c": er_tax, "er_waived": waived,
            "oasdi_c": oasdi, "total_ee_c": ee_tax + oasdi, "total_er_c": er_tax,
        }

    def c_supp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_field")
        keys = ("supp_c", "ytd_supp_c", "reg_c")
        missing = [k for k in keys if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        nums = []
        for k in keys:
            raw = d.get(k)
            if type(raw) is bool or not isinstance(raw, int):
                return u.inv(tid, "invalid_field")
            val = u.int_in(raw, 0, 10**13)
            if val is None:
                return u.inv(tid, "invalid_field")
            nums.append(val)
        supp, ytd, reg = nums
        room = 100000000 - ytd
        if room < 0:
            room = 0
        base22 = supp if supp < room else room
        base37 = supp - base22
        flat = u.div_he(base22 * 220000, 1000000) + u.div_he(base37 * 370000, 1000000)
        bounds = (1192500, 4847500, 10335000, 19730000, 25052500, 62635000)
        perms = (100000, 120000, 220000, 240000, 320000, 350000)
        def annual_tax(amount):
            total = 0
            lower = 0
            for upper, rate in zip(bounds, perms):
                if amount > lower:
                    slice_top = amount if amount < upper else upper
                    if slice_top > lower:
                        total += u.div_he((slice_top - lower) * rate, 1000000)
                lower = upper
            if amount > 62635000:
                total += u.div_he((amount - 62635000) * 370000, 1000000)
            return total
        aggregate = annual_tax(reg + supp) - annual_tax(reg)
        return {
            "task_id": tid, "status": "valid", "base22_c": base22, "base37_c": base37,
            "flat_c": flat, "agg_c": aggregate, "diff_c": flat - aggregate,
            "ytd_total_c": ytd + supp,
        }

    CHECK_FNS = {
        "fin-tax-scorp-2pct-health-w2": c_scorp,
        "fin-tax-sg-nz-gst-f5-return": c_gst,
        "fin-tax-state-1099k-thresholds": c_1099,
        "fin-tax-state-pfml-wage-splits": c_pfml,
        "fin-tax-supplemental-22pct-37pct": c_supp,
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
