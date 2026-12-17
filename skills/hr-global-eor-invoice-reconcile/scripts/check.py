#!/usr/bin/env python3
"""Clean-room independent verifier for hr-global-eor-invoice-reconcile."""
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
  "hr-global-eor-invoice-reconcile": "hr-global-eor-invoice-reconcile",
  "hr-global-equity-mobile-sourcing": "hr-global-equity-mobile-sourcing",
  "hr-global-public-holiday-calendar": "hr-global-public-holiday-calendar",
  "hr-global-remote-eor-vs-entity": "hr-global-remote-eor-vs-entity",
  "hr-global-shadow-payroll-days": "hr-global-shadow-payroll-days",
  "hr-global-uk-ir35-offpayroll": "hr-global-uk-ir35-offpayroll",
  "hr-jd-contractor-vs-ft-phrasing": "hr-jd-contractor-vs-ft-phrasing",
  "hr-loop-agency-submit-dedupe": "hr-loop-agency-submit-dedupe",
  "hr-loop-travel-reimburse-audit": "hr-loop-travel-reimburse-audit",
  "hr-mvr-point-threshold-audit": "hr-mvr-point-threshold-audit",
  "hr-org-approval-doa-matrix-qa": "hr-org-approval-doa-matrix-qa",
  "hr-org-hris-erp-costcenter-sync": "hr-org-hris-erp-costcenter-sync",
  "hr-org-layer-depth-compression": "hr-org-layer-depth-compression",
  "hr-org-remote-vs-hub-density": "hr-org-remote-vs-hub-density",
  "hr-org-seat-position-budget-tie": "hr-org-seat-position-budget-tie",
  "hr-sep-sui-protest-reason-audit": "hr-sep-sui-protest-reason-audit",
  "hr-sep-warn-act-60-90-notice": "hr-sep-warn-act-60-90-notice",
  "hr-tax-fica-rehire-successor": "hr-tax-fica-rehire-successor",
  "hr-tax-form-941-tieout": "hr-tax-form-941-tieout",
  "hr-tax-futa-credit-reduction": "hr-tax-futa-credit-reduction"
}
REQ_FIELDS = {
  "hr-global-eor-invoice-reconcile": [
    "gross",
    "ss_bp",
    "allow",
    "fx_num",
    "fx_den",
    "fee",
    "invoice"
  ],
  "hr-global-equity-mobile-sourcing": [
    "grant",
    "vest",
    "income",
    "days"
  ],
  "hr-global-public-holiday-calendar": [
    "country",
    "region",
    "date",
    "hours",
    "rate"
  ],
  "hr-global-remote-eor-vs-entity": [
    "country",
    "employees",
    "months",
    "signs"
  ],
  "hr-global-shadow-payroll-days": [
    "tax_year",
    "home_country",
    "log"
  ],
  "hr-global-uk-ir35-offpayroll": [
    "engagement_id",
    "cest_outcome",
    "substitution_ok",
    "control_score",
    "mutuality_ok",
    "sds_days"
  ],
  "hr-jd-contractor-vs-ft-phrasing": [
    "posting_id",
    "worker_type",
    "text"
  ],
  "hr-loop-agency-submit-dedupe": [
    "candidate_id",
    "direct_date",
    "a1_id",
    "a1_date",
    "a2_id",
    "a2_date",
    "start_date",
    "window_months"
  ],
  "hr-loop-travel-reimburse-audit": [
    "cid",
    "cls",
    "air",
    "nights",
    "hrate",
    "hcap",
    "meals",
    "mcap",
    "rcpt"
  ],
  "hr-mvr-point-threshold-audit": [
    "did",
    "pts",
    "major",
    "lic",
    "req",
    "med",
    "asof"
  ],
  "hr-org-approval-doa-matrix-qa": [
    "requester",
    "approver",
    "amount",
    "approver_limit",
    "approver_active",
    "org_edges"
  ],
  "hr-org-hris-erp-costcenter-sync": [
    "erp",
    "employees"
  ],
  "hr-org-layer-depth-compression": [
    "tree"
  ],
  "hr-org-remote-vs-hub-density": [
    "hub_lat",
    "hub_lon",
    "employees"
  ],
  "hr-org-seat-position-budget-tie": [
    "approved",
    "employee_positions",
    "req_positions"
  ],
  "hr-sep-sui-protest-reason-audit": [
    "state",
    "notice_date",
    "sep_date",
    "clm_sep",
    "not_wage",
    "hris_wage",
    "misconduct",
    "voluntary",
    "quit_proof",
    "prot_date"
  ],
  "hr-sep-warn-act-60-90-notice": [
    "state",
    "total_ee",
    "affected_ee",
    "lay_date",
    "notice_date",
    "weekly_pay",
    "tenure_yrs"
  ],
  "hr-tax-fica-rehire-successor": [
    "successor",
    "prior_wages",
    "new_wages",
    "cap_cents"
  ],
  "hr-tax-form-941-tieout": [
    "rows",
    "dep_sched",
    "lookback",
    "qtr",
    "year"
  ],
  "hr-tax-futa-credit-reduction": [
    "state",
    "wages",
    "timely"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-global-eor-invoice-reconcile": [
    "allow",
    "fee",
    "fx_den",
    "fx_num",
    "gross",
    "invoice",
    "ss_bp"
  ],
  "hr-global-equity-mobile-sourcing": [
    "days",
    "grant",
    "income",
    "vest"
  ],
  "hr-global-public-holiday-calendar": [
    "country",
    "date",
    "hours",
    "rate",
    "region"
  ],
  "hr-global-remote-eor-vs-entity": [
    "country",
    "employees",
    "months",
    "signs"
  ],
  "hr-global-shadow-payroll-days": [
    "home_country",
    "log",
    "log_csv",
    "tax_year"
  ],
  "hr-global-uk-ir35-offpayroll": [
    "cest_outcome",
    "control_score",
    "engagement_id",
    "mutuality_ok",
    "sds_days",
    "substitution_ok"
  ],
  "hr-jd-contractor-vs-ft-phrasing": [
    "posting_id",
    "text",
    "worker_type"
  ],
  "hr-loop-agency-submit-dedupe": [
    "a1_date",
    "a1_id",
    "a2_date",
    "a2_id",
    "candidate_id",
    "direct_date",
    "start_date",
    "window_months"
  ],
  "hr-loop-travel-reimburse-audit": [
    "air",
    "cid",
    "cls",
    "hcap",
    "hrate",
    "mcap",
    "meals",
    "nights",
    "rcpt"
  ],
  "hr-mvr-point-threshold-audit": [
    "asof",
    "did",
    "lic",
    "major",
    "med",
    "pts",
    "req"
  ],
  "hr-org-approval-doa-matrix-qa": [
    "amount",
    "approver",
    "approver_active",
    "approver_limit",
    "org_edges",
    "requester"
  ],
  "hr-org-hris-erp-costcenter-sync": [
    "employees",
    "employees_csv",
    "erp"
  ],
  "hr-org-layer-depth-compression": [
    "tree",
    "tree_csv"
  ],
  "hr-org-remote-vs-hub-density": [
    "employees",
    "hub_lat",
    "hub_lon"
  ],
  "hr-org-seat-position-budget-tie": [
    "approved",
    "employee_positions",
    "req_positions"
  ],
  "hr-sep-sui-protest-reason-audit": [
    "clm_sep",
    "hris_wage",
    "misconduct",
    "not_wage",
    "notice_date",
    "prot_date",
    "quit_proof",
    "sep_date",
    "state",
    "voluntary"
  ],
  "hr-sep-warn-act-60-90-notice": [
    "affected_ee",
    "lay_date",
    "notice_date",
    "state",
    "tenure_yrs",
    "total_ee",
    "weekly_pay"
  ],
  "hr-tax-fica-rehire-successor": [
    "cap_cents",
    "new_wages",
    "prior_wages",
    "successor"
  ],
  "hr-tax-form-941-tieout": [
    "dep_sched",
    "lookback",
    "qtr",
    "rows",
    "rows_csv",
    "year"
  ],
  "hr-tax-futa-credit-reduction": [
    "state",
    "timely",
    "wages"
  ]
}.items()}
CSV_MODES = {
  "hr-global-shadow-payroll-days": [
    "log",
    "log_csv"
  ],
  "hr-org-hris-erp-costcenter-sync": [
    "employees",
    "employees_csv"
  ],
  "hr-org-layer-depth-compression": [
    "tree",
    "tree_csv"
  ],
  "hr-tax-form-941-tieout": [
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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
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
    def check_eor_invoice(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("gross", "ss_bp", "allow", "fx_num", "fx_den", "fee", "invoice")
        for key in d.keys():
            if key not in fields:
                return u.inv(tid, "unknown_field")
        absent = []
        for f in fields:
            if f not in d or d[f] is None:
                absent.append(f)
        if absent:
            return u.need(tid, absent)
        bounds = {
            "gross": (0, 10**15),
            "ss_bp": (0, 10000),
            "allow": (0, 10**15),
            "fx_num": (1, 10**12),
            "fx_den": (1, 10**12),
            "fee": (0, 10**15),
            "invoice": (0, 10**18),
        }
        vals = {}
        for key, (lo, hi) in bounds.items():
            val = u.int_in(d[key], lo, hi)
            if val is None:
                return u.inv(tid, "invalid_field")
            vals[key] = val
        ss_part = u.div_he(vals["gross"] * vals["ss_bp"], 10000)
        local_part = vals["gross"] + ss_part + vals["allow"]
        usd_total = u.div_he(local_part * vals["fx_num"], vals["fx_den"]) + vals["fee"]
        diff = vals["invoice"] - usd_total
        return {
            "task_id": tid,
            "status": "valid",
            "ss_minor": ss_part,
            "local_total_minor": local_part,
            "expected_usd_minor": usd_total,
            "delta_minor": diff,
            "tie_out": diff == 0,
        }

    def check_equity_mobile(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("grant", "vest", "income", "days")
        for key in d.keys():
            if key not in req:
                return u.inv(tid, "unknown_field")
        missing = []
        for f in req:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        grant = u.parse_date(d["grant"])
        vest = u.parse_date(d["vest"])
        income = u.int_in(d["income"], 0, 10**15)
        if grant is None or vest is None or income is None or vest < grant or (vest - grant).days > 3650:
            return u.inv(tid, "invalid_field")
        entries = d["days"]
        if not isinstance(entries, list) or len(entries) == 0 or len(entries) > 50:
            return u.inv(tid, "invalid_field")
        table = {}
        for entry in entries:
            if not isinstance(entry, dict):
                return u.inv(tid, "invalid_field")
            for key in entry.keys():
                if key not in ("c", "s", "d", "r"):
                    return u.inv(tid, "invalid_field")
            for key in ("c", "s", "d", "r"):
                if key not in entry or entry[key] is None:
                    return u.inv(tid, "invalid_field")
            country = u.str_id(entry["c"], cap=40)
            state = u.str_id(entry["s"], cap=40)
            days = u.int_in(entry["d"], 0, 4000)
            rate = u.int_in(entry["r"], 0, 10000)
            if country is None or state is None or days is None or rate is None:
                return u.inv(tid, "invalid_field")
            ident = (country, state)
            if ident in table:
                return u.inv(tid, "invalid_field")
            table[ident] = (days, rate)
        total_days = sum(v[0] for v in table.values())
        if total_days <= 0:
            return u.inv(tid, "invalid_field")
        idents = sorted(table.keys())
        shares = {}
        residues = {}
        for ident in idents:
            dd, rr = table[ident]
            q, rem = divmod(income * dd, total_days)
            shares[ident] = q
            residues[ident] = rem
        extra = income - sum(shares.values())
        ranked = sorted(idents, key=lambda x: (-residues[x], x[0], x[1]))
        for ident in ranked[:extra]:
            shares[ident] += 1
        rows = []
        withholding_sum = 0
        for ident in idents:
            dd, rr = table[ident]
            allocated = shares[ident]
            withheld = u.div_he(allocated * rr, 10000)
            withholding_sum += withheld
            rows.append({
                "country": ident[0],
                "state": ident[1],
                "days": dd,
                "allocated_minor": allocated,
                "withholding_minor": withheld,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "total_days": total_days,
            "total_withholding_minor": withholding_sum,
            "allocations": rows,
        }

    def check_holiday(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("country", "region", "date", "hours", "rate")
        for key in d.keys():
            if key not in req:
                return u.inv(tid, "unknown_field")
        missing = []
        for f in req:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        country = u.str_id(d["country"], cap=40)
        region = u.str_id(d["region"], cap=40)
        day = u.parse_date(d["date"])
        hours = u.int_in(d["hours"], 0, 744)
        rate = u.int_in(d["rate"], 0, 10**9)
        if country is None or region is None or day is None or hours is None or rate is None:
            return u.inv(tid, "invalid_field")
        calendar = {
            ("DE", "BY"): {
                "2026-01-01": "NEW_YEAR", "2026-01-06": "EPIPHANY", "2026-05-01": "LABOUR_DAY",
                "2026-10-03": "UNITY_DAY", "2026-11-01": "ALL_SAINTS", "2026-12-25": "CHRISTMAS_1",
                "2026-12-26": "CHRISTMAS_2",
            },
            ("DE", "BE"): {
                "2026-01-01": "NEW_YEAR", "2026-03-08": "WOMENS_DAY", "2026-05-01": "LABOUR_DAY",
                "2026-10-03": "UNITY_DAY", "2026-12-25": "CHRISTMAS_1", "2026-12-26": "CHRISTMAS_2",
            },
            ("CA", "QC"): {
                "2026-01-01": "NEW_YEAR", "2026-04-03": "GOOD_FRIDAY", "2026-05-18": "PATRIOTS_DAY",
                "2026-06-24": "ST_JEAN_BAPTISTE", "2026-07-01": "CANADA_DAY", "2026-09-07": "LABOUR_DAY",
                "2026-10-12": "THANKSGIVING", "2026-12-25": "CHRISTMAS_1",
            },
            ("CA", "ON"): {
                "2026-01-01": "NEW_YEAR", "2026-02-16": "FAMILY_DAY", "2026-04-03": "GOOD_FRIDAY",
                "2026-05-18": "VICTORIA_DAY", "2026-07-01": "CANADA_DAY", "2026-09-07": "LABOUR_DAY",
                "2026-10-12": "THANKSGIVING", "2026-12-25": "CHRISTMAS_1", "2026-12-26": "CHRISTMAS_2",
            },
        }
        if (country, region) not in calendar:
            return u.inv(tid, "invalid_field")
        code = calendar[(country, region)].get(day.isoformat(), "NONE")
        is_holiday = code != "NONE"
        mult = 20000 if is_holiday else 10000
        pay = u.div_he(hours * rate * mult, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "country": country,
            "region": region,
            "holiday_code": code,
            "multiplier_bp": mult,
            "pay_minor": pay,
        }

    def check_eor_vs_entity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("country", "employees", "months", "signs")
        for key in d.keys():
            if key not in req:
                return u.inv(tid, "unknown_field")
        missing = []
        for f in req:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        country = u.str_id(d["country"], cap=40)
        employees = u.int_in(d["employees"], 0, 1000000)
        months = u.int_in(d["months"], 0, 1200)
        signs = d["signs"]
        if country is None or country not in ("DE", "FR", "UK", "CA", "US") or employees is None or months is None or type(signs) is not bool:
            return u.inv(tid, "invalid_field")
        cap_hit = country == "DE" and months > 18
        pe_risk = signs is True
        triggers = []
        if cap_hit:
            triggers.append("AUG_18_MONTH_CAP")
        if pe_risk:
            triggers.append("SIGNING_AUTHORITY_PE_RISK")
        if employees > 5:
            triggers.append("HEADCOUNT_ENTITY_THRESHOLD")
        needs_entity = cap_hit or pe_risk or employees > 5
        return {
            "task_id": tid,
            "status": "valid",
            "country": country,
            "eor_allowed": not cap_hit,
            "pe_risk": pe_risk,
            "entity_recommended": needs_entity,
            "triggers": triggers,
        }

    def check_shadow_days(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("tax_year", "home_country", "log", "log_csv")
        for key in d.keys():
            if key not in fields:
                return u.inv(tid, "unknown_field")
        absent = []
        if "tax_year" not in d or d["tax_year"] is None:
            absent.append("tax_year")
        if "home_country" not in d or d["home_country"] is None:
            absent.append("home_country")
        log_present = "log" in d and d["log"] is not None
        csv_present = "log_csv" in d and d["log_csv"] is not None
        if not log_present and not csv_present:
            absent.append("log")
        if absent:
            return u.need(tid, absent)
        tax_year = u.int_in(d["tax_year"], 2000, 2100)
        home_country = u.str_id(d["home_country"], cap=40)
        if tax_year is None or home_country is None or (log_present and csv_present):
            return u.inv(tid, "invalid_field")
        parsed = []
        if csv_present:
            raw = d["log_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_field")
            table = u.parse_csv(raw, ("date", "country", "days", "travel"), max_rows=50)
            if table is None or len(table) == 0:
                return u.inv(tid, "invalid_field")
            for row in table:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "invalid_field")
                dt = u.parse_date(row[0])
                country = u.str_id(row[1], cap=40)
                days = u.csv_int(row[2], 0, 366)
                travel = u.csv_bool(row[3])
                if dt is None or country is None or days is None or travel is None:
                    return u.inv(tid, "invalid_field")
                parsed.append((dt, country, days, travel))
        else:
            log = d["log"]
            if not isinstance(log, list) or len(log) == 0 or len(log) > 50:
                return u.inv(tid, "invalid_field")
            for item in log:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_field")
                for key in item.keys():
                    if key not in ("date", "country", "days", "travel"):
                        return u.inv(tid, "invalid_field")
                for key in ("date", "country", "days", "travel"):
                    if key not in item or item[key] is None:
                        return u.inv(tid, "invalid_field")
                dt = u.parse_date(item["date"])
                country = u.str_id(item["country"], cap=40)
                days = u.int_in(item["days"], 0, 366)
                travel = item["travel"]
                if dt is None or country is None or days is None or type(travel) is not bool:
                    return u.inv(tid, "invalid_field")
                parsed.append((dt, country, days, travel))
        grouped = {}
        for dt, country, days, travel in parsed:
            if not travel:
                continue
            grouped.setdefault(country, []).append((dt.toordinal(), dt.year, days))
        countries = []
        for country in sorted(grouped.keys()):
            items = grouped[country]
            year_total = sum(dd for _, yr, dd in items if yr == tax_year)
            ordered = sorted(items, key=lambda x: x[0])
            best = 0
            for i in range(len(ordered)):
                end = ordered[i][0]
                acc = 0
                for j in range(i + 1):
                    if end - ordered[j][0] < 365:
                        acc += ordered[j][2]
                if acc > best:
                    best = acc
            peak = year_total if year_total > best else best
            flags = []
            if peak > 30:
                flags.append("OVER_30")
            if peak > 60:
                flags.append("OVER_60")
            if peak > 90:
                flags.append("OVER_90")
            if peak > 183:
                flags.append("OVER_183")
            countries.append({
                "country": country,
                "calendar_year_days": year_total,
                "rolling_12m_max_days": best,
                "flags": flags,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "tax_year": tax_year,
            "home_country": home_country,
            "countries": countries,
        }

    CHECK_FNS = {
        "hr-global-eor-invoice-reconcile": check_eor_invoice,
        "hr-global-equity-mobile-sourcing": check_equity_mobile,
        "hr-global-public-holiday-calendar": check_holiday,
        "hr-global-remote-eor-vs-entity": check_eor_vs_entity,
        "hr-global-shadow-payroll-days": check_shadow_days,
    }
    return CHECK_FNS


def _init_b1():
    def check_ir35(tid, d, u):
        eng = u.str_id(d.get("engagement_id"))
        cest = d.get("cest_outcome")
        if eng is None:
            return u.inv(tid, "bad_id")
        if type(cest) is not str or cest not in ("inside", "outside"):
            return u.inv(tid, "bad_enum")
        sub, mut = d.get("substitution_ok"), d.get("mutuality_ok")
        if type(sub) is not bool or type(mut) is not bool:
            return u.inv(tid, "bad_bool")
        score = u.int_in(d.get("control_score"), 0, 10)
        days = u.int_in(d.get("sds_days"), 0, 400)
        if score is None:
            return u.inv(tid, "bad_score")
        if days is None:
            return u.inv(tid, "bad_days")
        inside = cest == "inside" or (not sub) or (not mut) or score >= 6
        if not inside:
            return {"task_id": tid, "status": "valid", "engagement_id": eng, "verdict": "outside_scope", "inside_ir35": False, "sds_required": False, "paye_flag": False, "sds_status": "sds_not_required"}
        st = "sds_timely" if days <= 30 else "sds_late"
        return {"task_id": tid, "status": "valid", "engagement_id": eng, "verdict": "inside_scope", "inside_ir35": True, "sds_required": True, "paye_flag": True, "sds_status": st}

    def check_jd(tid, d, u):
        pid, wt, text = u.str_id(d.get("posting_id")), d.get("worker_type"), d.get("text")
        if pid is None:
            return u.inv(tid, "bad_id")
        if type(wt) is not str or wt not in ("contractor", "employee"):
            return u.inv(tid, "bad_type")
        if type(text) is not str or not text or len(text) > 4000:
            return u.inv(tid, "bad_text")
        cues = ("mandatory 9-5 hours", "company uniform", "reports to manager", "benefits")
        seen_cue, seen_line = {}, {}
        for ln, line in enumerate(text.splitlines(), 1):
            low = line.lower()
            for cue in cues:
                if cue in low:
                    seen_cue[cue] = 1
                    seen_line[ln] = 1
        matched, hit = sorted(seen_cue), sorted(seen_line)
        flagged = wt == "contractor" and len(matched) > 0
        return {"task_id": tid, "status": "valid", "posting_id": pid, "worker_type": wt, "flagged": flagged, "cue_count": len(matched), "matched_cues": matched, "matched_lines": hit, "finding": "control_cue_misclassification" if flagged else "clean_posting"}

    def check_submit(tid, d, u):
        cid, a1, a2 = u.str_id(d.get("candidate_id")), u.str_id(d.get("a1_id")), u.str_id(d.get("a2_id"))
        if cid is None or a1 is None or a2 is None:
            return u.inv(tid, "bad_id")
        win = u.int_in(d.get("window_months"), 1, 24)
        if win is None:
            return u.inv(tid, "bad_window")
        dd, d1, d2, sd = u.parse_date(d.get("direct_date")), u.parse_date(d.get("a1_date")), u.parse_date(d.get("a2_date")), u.parse_date(d.get("start_date"))
        if dd is None or d1 is None or d2 is None or sd is None:
            return u.inv(tid, "bad_date")
        rows = sorted([(dd.toordinal(), 0, "direct"), (d1.toordinal(), 1, a1), (d2.toordinal(), 1, a2)])
        ord0, rank, winner = rows[0]
        earliest = type(sd).fromordinal(ord0)
        total_m = earliest.year * 12 + (earliest.month - 1) + win
        y, m = total_m // 12, total_m % 12 + 1
        leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
        mdays = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        dom = earliest.day if earliest.day <= mdays[m - 1] else mdays[m - 1]
        cutoff = type(earliest)(y, m, dom)
        return {"task_id": tid, "status": "valid", "candidate_id": cid, "winner": winner, "winner_source": "direct" if rank == 0 else "agency", "earliest_date": earliest.isoformat(), "window_end": cutoff.isoformat(), "fee_eligible": earliest <= sd and sd <= cutoff}

    def check_travel(tid, d, u):
        cid, cls = u.str_id(d.get("cid")), d.get("cls")
        if cid is None:
            return u.inv(tid, "bad_id")
        if type(cls) is not str or cls not in ("economy", "business", "first"):
            return u.inv(tid, "bad_class")
        air, nights, hrate = u.int_in(d.get("air"), 0, 10000000), u.int_in(d.get("nights"), 0, 60), u.int_in(d.get("hrate"), 0, 1000000)
        hcap, meals, mcap = u.int_in(d.get("hcap"), 0, 1000000), u.int_in(d.get("meals"), 0, 1000000), u.int_in(d.get("mcap"), 0, 1000000)
        rcpt = u.int_in(d.get("rcpt"), 0, 20000000)
        if None in (air, nights, hrate, hcap, meals, mcap, rcpt):
            return u.inv(tid, "bad_num")
        per_night = hrate if hrate <= hcap else hcap
        per_meal = meals if meals <= mcap else mcap
        policy = (air if cls == "economy" else 0) + per_night * nights + per_meal
        reimb = rcpt if rcpt <= policy else policy
        return {"task_id": tid, "status": "valid", "claim_id": cid, "travel_class": cls, "class_ok": cls == "economy", "payout_cents": reimb, "policy_cap_cents": policy, "receipt_total_cents": rcpt, "over_cap_cents": rcpt - reimb, "disallowed_cents": rcpt - reimb}

    def check_mvr(tid, d, u):
        did, pts, major = u.str_id(d.get("did")), d.get("pts"), d.get("major")
        if did is None:
            return u.inv(tid, "bad_id")
        if type(pts) is not list or len(pts) > 10:
            return u.inv(tid, "bad_points")
        vals = []
        pos = 0
        while pos < len(pts):
            x = pts[pos]
            if type(x) is not int or x < 0 or x > 20:
                return u.inv(tid, "bad_points")
            vals.append(x)
            pos += 1
        total = sum(vals)
        if type(major) is not str or major not in ("none", "dui", "suspended"):
            return u.inv(tid, "bad_major")
        lic, req = d.get("lic"), d.get("req")
        if type(lic) is not str or type(req) is not str or lic not in ("A", "B", "C", "D") or req not in ("A", "B", "C", "D"):
            return u.inv(tid, "bad_class")
        med, asof = u.parse_date(d.get("med")), u.parse_date(d.get("asof"))
        if med is None or asof is None:
            return u.inv(tid, "bad_date")
        tier = "low" if total <= 5 else ("medium" if total <= 11 else "high")
        disq, cls_ok, med_ok = major != "none", lic == req, med >= asof
        return {"task_id": tid, "status": "valid", "driver_id": did, "points_3yr": total, "risk_tier": tier, "major_disqualifier": major, "major_disq": disq, "class_ok": cls_ok, "medical_valid": med_ok, "hold": bool(disq or not cls_ok or not med_ok or total >= 12)}

    CHECK_FNS = {
        "hr-global-uk-ir35-offpayroll": check_ir35,
        "hr-jd-contractor-vs-ft-phrasing": check_jd,
        "hr-loop-agency-submit-dedupe": check_submit,
        "hr-loop-travel-reimburse-audit": check_travel,
        "hr-mvr-point-threshold-audit": check_mvr,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_doa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need_keys = ("requester", "approver", "amount", "approver_limit", "approver_active", "org_edges")
        missing = []
        for k in need_keys:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        req_id = u.str_id(d["requester"])
        app_id = u.str_id(d["approver"])
        if req_id is None or app_id is None:
            return u.inv(tid, "bad_id")
        amount = u.int_in(d["amount"], 0, 10**9)
        limit = u.int_in(d["approver_limit"], 0, 10**9)
        if amount is None or limit is None:
            return u.inv(tid, "bad_amount")
        active = d["approver_active"]
        if not isinstance(active, bool):
            return u.inv(tid, "bad_active")
        edge_list = d["org_edges"]
        if not isinstance(edge_list, list) or len(edge_list) == 0:
            return u.inv(tid, "bad_edges")
        up = {}
        for item in edge_list:
            if not isinstance(item, str) or item.count(">") != 1:
                return u.inv(tid, "bad_edges")
            pieces = item.split(">")
            mgr = u.str_id(pieces[0])
            rep = u.str_id(pieces[1])
            if mgr is None or rep is None or mgr == rep:
                return u.inv(tid, "bad_edges")
            if rep in up and up[rep] != mgr:
                return u.inv(tid, "bad_edges")
            up[rep] = mgr
        for node in up:
            visited = set()
            cur = node
            while cur in up:
                if cur in visited:
                    return u.inv(tid, "cycle")
                visited.add(cur)
                cur = up[cur]
        ancestors = set()
        cur = req_id
        while cur in up:
            cur = up[cur]
            ancestors.add(cur)
        if app_id == req_id or app_id not in ancestors:
            return u.inv(tid, "not_ancestor")
        if active is False:
            return u.inv(tid, "inactive_approver")
        if amount > limit:
            return u.inv(tid, "over_limit")
        return {"task_id": tid, "status": "valid", "approver": app_id, "amount": amount, "limit": limit, "active": True}

    def fn_check_hris(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "erp" not in d or d["erp"] is None:
            missing.append("erp")
        json_ok = "employees" in d and d["employees"] is not None
        csv_ok = "employees_csv" in d and d["employees_csv"] is not None
        if not json_ok and not csv_ok:
            missing.append("employees")
        if missing:
            return u.need(tid, missing)
        erp_codes = d["erp"]
        if not isinstance(erp_codes, list) or len(erp_codes) == 0:
            return u.inv(tid, "bad_erp")
        allowed = set()
        for raw_code in erp_codes:
            if not isinstance(raw_code, str):
                return u.inv(tid, "bad_erp")
            cols = raw_code.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_erp")
            a = u.str_id(cols[0])
            b = u.str_id(cols[1])
            c = u.str_id(cols[2])
            if a is None or b is None or c is None:
                return u.inv(tid, "bad_erp")
            allowed.add((a, b, c))
        records = []
        if csv_ok:
            csv_text = d["employees_csv"]
            if not isinstance(csv_text, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(csv_text, ("emp_id", "cost_center", "entity", "dept", "active"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for rec in table:
                if not isinstance(rec, (list, tuple)) or len(rec) != 5:
                    return u.inv(tid, "bad_row")
                wi = u.str_id(rec[0])
                wc = u.str_id(rec[1])
                we = u.str_id(rec[2])
                wd = u.str_id(rec[3])
                wa = u.csv_bool(rec[4])
                if wi is None or wc is None or we is None or wd is None or wa is None:
                    return u.inv(tid, "bad_row")
                records.append((wi, wc, we, wd, wa))
        else:
            emp_list = d["employees"]
            if not isinstance(emp_list, list) or len(emp_list) == 0:
                return u.inv(tid, "bad_row")
            for rec in emp_list:
                if not isinstance(rec, (list, tuple)) or len(rec) != 5:
                    return u.inv(tid, "bad_row")
                wi = u.str_id(rec[0])
                wc = u.str_id(rec[1])
                we = u.str_id(rec[2])
                wd = u.str_id(rec[3])
                wa = rec[4]
                if wi is None or wc is None or we is None or wd is None or not isinstance(wa, bool):
                    return u.inv(tid, "bad_row")
                records.append((wi, wc, we, wd, wa))
        ids = set()
        ok = 0
        skip = 0
        for wi, wc, we, wd, wa in records:
            if wi in ids:
                return u.inv(tid, "duplicate_emp")
            ids.add(wi)
            if wa is False:
                skip += 1
                continue
            if (wc, we, wd) not in allowed:
                return u.inv(tid, "unmapped_code")
            ok += 1
        return {"task_id": tid, "status": "valid", "validated": ok, "skipped": skip, "mapped": ok}

    def fn_check_layer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        json_ok = "tree" in d and d["tree"] is not None
        csv_ok = "tree_csv" in d and d["tree_csv"] is not None
        if not json_ok and not csv_ok:
            return u.need(tid, ["tree"])
        nodes = []
        if csv_ok:
            text = d["tree_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(text, ("emp_id", "manager_id", "org"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for rec in table:
                if not isinstance(rec, (list, tuple)) or len(rec) != 3:
                    return u.inv(tid, "bad_row")
                e = u.csv_int(rec[0], 1, 10**9)
                m = u.csv_int(rec[1], 0, 10**9)
                o = u.str_id(rec[2])
                if e is None or m is None or o is None:
                    return u.inv(tid, "bad_row")
                nodes.append((e, m, o))
        else:
            tree = d["tree"]
            if not isinstance(tree, list) or len(tree) == 0:
                return u.inv(tid, "bad_row")
            for rec in tree:
                if not isinstance(rec, (list, tuple)) or len(rec) != 3:
                    return u.inv(tid, "bad_row")
                e = u.int_in(rec[0], 1, 10**9)
                m = u.int_in(rec[1], 0, 10**9)
                o = u.str_id(rec[2])
                if e is None or m is None or o is None:
                    return u.inv(tid, "bad_row")
                nodes.append((e, m, o))
        if len(nodes) == 0:
            return u.inv(tid, "bad_row")
        parent = {}
        root_ids = []
        for e, m, o in nodes:
            if e in parent:
                return u.inv(tid, "duplicate_emp")
            parent[e] = m
            if m == 0:
                root_ids.append(e)
        if len(root_ids) != 1:
            return u.inv(tid, "bad_root")
        for e in parent:
            m = parent[e]
            if m != 0 and m not in parent:
                return u.inv(tid, "bad_manager")
        for node in parent:
            walked = set()
            cur = node
            while cur != 0:
                if cur in walked:
                    return u.inv(tid, "cycle")
                walked.add(cur)
                cur = parent[cur]
        kids = {}
        for e in parent:
            kids[e] = []
        for e in parent:
            m = parent[e]
            if m != 0:
                kids[m].append(e)
        start = root_ids[0]
        level = {start: 0}
        todo = [start]
        while len(todo) > 0:
            cur = todo.pop()
            for ch in kids[cur]:
                level[ch] = level[cur] + 1
                todo.append(ch)
        if len(level) != len(parent):
            return u.inv(tid, "cycle")
        count = len(parent)
        depth_sum = sum(level.values())
        deepest = max(level.values())
        mgrs = 0
        singles = 0
        for e in kids:
            cnt = len(kids[e])
            if cnt > 0:
                mgrs += 1
            if cnt == 1:
                singles += 1
        ic_count = count - mgrs
        return {"task_id": tid, "status": "valid", "max_depth": deepest, "mean_depth": u.div_he(depth_sum, count), "managers": mgrs, "ics": ic_count, "single_report_mgrs": singles}

    def fn_check_remote(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("hub_lat", "hub_lon", "employees"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        hlat = u.int_in(d["hub_lat"], -90000000, 90000000)
        hlon = u.int_in(d["hub_lon"], -180000000, 180000000)
        if hlat is None or hlon is None:
            return u.inv(tid, "bad_coord")
        emp_list = d["employees"]
        if not isinstance(emp_list, list) or len(emp_list) == 0:
            return u.inv(tid, "bad_emp")
        import math
        scale = 10**9
        pi_s = 3141592653
        records = []
        ids = set()
        for rec in emp_list:
            if not isinstance(rec, (list, tuple)) or len(rec) != 3:
                return u.inv(tid, "bad_emp")
            eid = u.str_id(rec[0])
            lat = u.int_in(rec[1], -90000000, 90000000)
            lon = u.int_in(rec[2], -180000000, 180000000)
            if eid is None or lat is None or lon is None:
                return u.inv(tid, "bad_emp")
            if eid in ids:
                return u.inv(tid, "bad_emp")
            ids.add(eid)
            records.append((eid, lat, lon))
        n_hub = 0
        n_hyb = 0
        n_rem = 0
        for eid, lat, lon in records:
            dlat = abs(lat - hlat)
            dlon = abs(lon - hlon)
            rad_lat = u.div_he(dlat * pi_s, 180000000)
            rad_lon = u.div_he(dlon * pi_s, 180000000)
            north = u.div_he(rad_lat * 39587613, 10000)
            east0 = u.div_he(rad_lon * 39587613, 10000)
            mean_lat = abs(u.div_he(lat + hlat, 2))
            rad_mean = u.div_he(mean_lat * pi_s, 180000000)
            mag = scale
            cosine = scale
            sgn = -1
            for idx in range(1, 9):
                mag = u.div_he(mag * rad_mean * rad_mean, scale * scale * (2 * idx - 1) * (2 * idx))
                cosine = cosine + sgn * mag
                sgn = -sgn
            east = u.div_he(east0 * cosine, scale)
            dist = math.isqrt(north * north + east * east)
            if dist < 35 * scale:
                n_hub += 1
            elif dist <= 60 * scale:
                n_hyb += 1
            else:
                n_rem += 1
        total = len(records)
        return {"task_id": tid, "status": "valid", "hub": n_hub, "hybrid": n_hyb, "remote": n_rem, "total": total, "parity": n_hub + n_hyb + n_rem == total}

    def fn_check_seat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("approved", "employee_positions", "req_positions"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        approved = d["approved"]
        emps = d["employee_positions"]
        reqs = d["req_positions"]
        if not isinstance(approved, list) or not isinstance(emps, list) or not isinstance(reqs, list):
            return u.inv(tid, "bad_list")
        budget = set()
        for item in approved:
            pid = u.str_id(item)
            if pid is None:
                return u.inv(tid, "bad_id")
            if pid in budget:
                return u.inv(tid, "duplicate_approved")
            budget.add(pid)
        occupied = []
        for item in emps:
            pid = u.str_id(item)
            if pid is None:
                return u.inv(tid, "bad_id")
            occupied.append(pid)
        for item in reqs:
            pid = u.str_id(item)
            if pid is None:
                return u.inv(tid, "bad_id")
            occupied.append(pid)
        matched = set()
        for pid in occupied:
            if pid in matched:
                return u.inv(tid, "duplicate_seat")
            matched.add(pid)
            if pid not in budget:
                return u.inv(tid, "ghost_seat")
        return {"task_id": tid, "status": "valid", "approved": len(budget), "seats": len(occupied), "employees": len(emps), "reqs": len(reqs), "unused": len(budget) - len(occupied)}

    CHECK_FNS = {
        "hr-org-approval-doa-matrix-qa": fn_check_doa,
        "hr-org-hris-erp-costcenter-sync": fn_check_hris,
        "hr-org-layer-depth-compression": fn_check_layer,
        "hr-org-remote-vs-hub-density": fn_check_remote,
        "hr-org-seat-position-budget-tie": fn_check_seat,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_sui(tid, d, u):
        import datetime as dt_mod
        code = u.str_id(d.get("state"), 2)
        if code is None or len(code) != 2 or not all("A" <= ch <= "Z" for ch in code):
            return u.inv(tid, "bad_state")
        dt_not = u.parse_date(d.get("notice_date"))
        dt_sep = u.parse_date(d.get("sep_date"))
        dt_clm = u.parse_date(d.get("clm_sep"))
        dt_prt = u.parse_date(d.get("prot_date"))
        if None in (dt_not, dt_sep, dt_clm, dt_prt):
            return u.inv(tid, "bad_date")
        not_w = u.int_in(d.get("not_wage"), 0, 10 ** 12)
        hris_w = u.int_in(d.get("hris_wage"), 0, 10 ** 12)
        if not_w is None or hris_w is None:
            return u.inv(tid, "bad_wage")
        is_mc = d.get("misconduct")
        is_vol = d.get("voluntary")
        has_qp = d.get("quit_proof")
        if any(type(flag) is not bool for flag in (is_mc, is_vol, has_qp)):
            return u.inv(tid, "bad_bool")
        due_dt = dt_not + dt_mod.timedelta(days=10)
        in_window = dt_not <= dt_prt <= due_dt
        same_sep = dt_sep == dt_clm
        wage_gap = not_w - hris_w
        if is_mc:
            reason = "misconduct"
        elif is_vol and has_qp:
            reason = "voluntary"
        else:
            reason = "none"
        return {
            "task_id": tid,
            "status": "valid",
            "deadline": due_dt.isoformat(),
            "timely": in_window,
            "sep_ok": same_sep,
            "wage_diff": wage_gap,
            "wage_ok": wage_gap == 0,
            "basis": reason,
            "recommend": in_window and same_sep and wage_gap == 0 and reason != "none",
        }

    def fn_check_warn(tid, d, u):
        code = u.str_id(d.get("state"), 2)
        if code is None or len(code) != 2 or not all("A" <= ch <= "Z" for ch in code):
            return u.inv(tid, "bad_state")
        headcount = u.int_in(d.get("total_ee"), 0, 10 ** 7)
        impacted = u.int_in(d.get("affected_ee"), 0, 10 ** 7)
        if headcount is None or impacted is None or impacted > headcount:
            return u.inv(tid, "bad_count")
        lay_dt = u.parse_date(d.get("lay_date"))
        not_dt = u.parse_date(d.get("notice_date"))
        if lay_dt is None or not_dt is None or lay_dt < not_dt:
            return u.inv(tid, "bad_date")
        wk_pay = u.int_in(d.get("weekly_pay"), 0, 10 ** 10)
        if wk_pay is None:
            return u.inv(tid, "bad_pay")
        years = u.int_in(d.get("tenure_yrs"), 0, 80)
        if years is None:
            return u.inv(tid, "bad_year")
        given_days = (lay_dt - not_dt).days
        fed_hit = headcount >= 100 and impacted >= 50
        state_rules = {
            "CA": (75, 50, 60, False),
            "NY": (50, 25, 90, False),
            "NJ": (50, 25, 90, True),
            "IL": (75, 50, 60, False),
        }
        st_hit = False
        st_req = 0
        has_nj_sev = False
        if code in state_rules:
            min_tot, min_aff, req_d, nj_flag = state_rules[code]
            if headcount >= min_tot and impacted >= min_aff:
                st_hit = True
                st_req = req_d
                has_nj_sev = nj_flag
        triggered = fed_hit or st_hit
        req_days = max(60 if fed_hit else 0, st_req) if triggered else 0
        shortfall = req_days - given_days if req_days > given_days else 0
        backpay_c = u.div_he(impacted * wk_pay * shortfall, 7) if shortfall else 0
        sev_c = impacted * years * wk_pay if (has_nj_sev and st_hit and years > 0) else 0
        return {
            "task_id": tid,
            "status": "valid",
            "trigger": triggered,
            "req_days": req_days,
            "short_days": shortfall,
            "backpay": backpay_c,
            "sev_cents": sev_c,
            "notice_ok": given_days >= req_days,
        }

    def fn_check_fica(tid, d, u):
        is_succ = d.get("successor")
        if type(is_succ) is not bool:
            return u.inv(tid, "bad_bool")
        prior_w = u.int_in(d.get("prior_wages"), 0, 10 ** 12)
        new_w = u.int_in(d.get("new_wages"), 0, 10 ** 12)
        wage_cap = u.int_in(d.get("cap_cents"), 1, 10 ** 12)
        if None in (prior_w, new_w, wage_cap):
            return u.inv(tid, "bad_wage")
        credited = min(prior_w, wage_cap) if is_succ else 0
        remaining = max(0, wage_cap - credited)
        subj_wages = min(new_w, remaining)
        ee_tax = u.div_he(subj_wages * 62, 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_new": subj_wages,
            "tax_emp": ee_tax,
            "tax_both": ee_tax + ee_tax,
            "credit": bool(is_succ and prior_w > 0),
            "cap_hit": credited + new_w >= wage_cap,
        }

    def fn_check_941(tid, d, u):
        cols = ("emp", "gross", "fit", "ss_wage", "ss_tax", "med_wage", "med_tax", "tips", "cobra", "active")
        sched = u.str_id(d.get("dep_sched"), 20)
        if sched not in {"monthly", "semiweekly"}:
            return u.inv(tid, "bad_sched")
        lookback = u.int_in(d.get("lookback"), 0, 10 ** 13)
        quarter = u.int_in(d.get("qtr"), 1, 4)
        yr = u.int_in(d.get("year"), 2000, 2100)
        if lookback is None:
            return u.inv(tid, "bad_look")
        if quarter is None or yr is None:
            return u.inv(tid, "bad_period")
        records = []
        if "rows_csv" in d:
            table = u.parse_csv(d.get("rows_csv"), cols, 50)
            if table is None:
                return u.inv(tid, "bad_rows")
            for cells in table:
                emp = u.str_id(cells[0], 40)
                nums = [u.csv_int(cells[idx], 0, 10 ** 12) for idx in range(1, 9)]
                is_act = u.csv_bool(cells[9])
                if emp is None or is_act is None or any(n is None for n in nums):
                    return u.inv(tid, "bad_rows")
                records.append((nums, is_act))
        else:
            raw_list = d.get("rows")
            if type(raw_list) is not list or not (1 <= len(raw_list) <= 50):
                return u.inv(tid, "bad_rows")
            for item in raw_list:
                if type(item) is not list or len(item) != 10:
                    return u.inv(tid, "bad_rows")
                emp = u.str_id(item[0], 40)
                nums = [u.int_in(item[idx], 0, 10 ** 12) for idx in range(1, 9)]
                is_act = item[9]
                if emp is None or type(is_act) is not bool or any(n is None for n in nums):
                    return u.inv(tid, "bad_rows")
                records.append((nums, is_act))
        active_recs = [nums for nums, is_act in records if is_act]
        if not active_recs:
            return u.inv(tid, "no_rows")
        sums = [sum(rec[idx] for rec in active_recs) for idx in range(8)]
        gross_c, fit_c, ssw_c, sst_c, medw_c, medt_c, tips_c, cobra_c = sums
        ss_match = sst_c == u.div_he((ssw_c + tips_c) * 62, 1000)
        med_match = medt_c == u.div_he((medw_c + tips_c) * 145, 10000)
        sched_match = (lookback >= 5000000) == (sched == "semiweekly")
        net_941 = fit_c + 2 * (sst_c + medt_c) - cobra_c
        return {
            "task_id": tid,
            "status": "valid",
            "gross": gross_c,
            "fit": fit_c,
            "ss_wage": ssw_c,
            "ss_tax": sst_c,
            "med_wage": medw_c,
            "med_tax": medt_c,
            "tips": tips_c,
            "cobra": cobra_c,
            "total_tax": net_941,
            "ss_ok": ss_match,
            "med_ok": med_match,
            "sched_ok": sched_match,
            "tie_ok": ss_match and med_match and sched_match,
        }

    def fn_check_futa(tid, d, u):
        code = u.str_id(d.get("state"), 2)
        if code is None or len(code) != 2 or not all("A" <= ch <= "Z" for ch in code):
            return u.inv(tid, "bad_state")
        wage_list = d.get("wages")
        if type(wage_list) is not list or not (1 <= len(wage_list) <= 500):
            return u.inv(tid, "bad_wages")
        futa_base = 0
        for item in wage_list:
            amt = u.int_in(item, 0, 10 ** 12)
            if amt is None:
                return u.inv(tid, "bad_wages")
            futa_base += min(amt, 700000)
        on_time = d.get("timely")
        if type(on_time) is not bool:
            return u.inv(tid, "bad_bool")
        reduction_bps = {"CA": 90, "NY": 60, "IL": 30, "NJ": 30, "CT": 60}.get(code, 0)
        gross_futa = u.div_he(futa_base * 600, 10000)
        credit_futa = u.div_he(futa_base * 540, 10000) if on_time else 0
        surcharge_futa = u.div_he(futa_base * reduction_bps, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable": futa_base,
            "gross_tax": gross_futa,
            "credit": credit_futa,
            "surcharge": surcharge_futa,
            "net_tax": gross_futa - credit_futa + surcharge_futa,
        }

    CHECK_FNS = {
        "hr-sep-sui-protest-reason-audit": fn_check_sui,
        "hr-sep-warn-act-60-90-notice": fn_check_warn,
        "hr-tax-fica-rehire-successor": fn_check_fica,
        "hr-tax-form-941-tieout": fn_check_941,
        "hr-tax-futa-credit-reduction": fn_check_futa,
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
