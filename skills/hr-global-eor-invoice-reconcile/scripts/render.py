#!/usr/bin/env python3
"""Deterministic renderer for hr-global-eor-invoice-reconcile."""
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
    def render_eor_invoice(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("gross", "ss_bp", "allow", "fx_num", "fx_den", "fee", "invoice")
        if any(k not in req for k in d):
            return u.inv(tid, "unknown_field")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        gross = u.int_in(d["gross"], 0, 10**15)
        ss_bp = u.int_in(d["ss_bp"], 0, 10000)
        allow = u.int_in(d["allow"], 0, 10**15)
        fx_num = u.int_in(d["fx_num"], 1, 10**12)
        fx_den = u.int_in(d["fx_den"], 1, 10**12)
        fee = u.int_in(d["fee"], 0, 10**15)
        invoice = u.int_in(d["invoice"], 0, 10**18)
        if gross is None or ss_bp is None or allow is None or fx_num is None or fx_den is None or fee is None or invoice is None:
            return u.inv(tid, "invalid_field")
        ss = u.div_he(gross * ss_bp, 10000)
        local = gross + ss + allow
        expected = u.div_he(local * fx_num, fx_den) + fee
        delta = invoice - expected
        return {
            "task_id": tid,
            "status": "valid",
            "ss_minor": ss,
            "local_total_minor": local,
            "expected_usd_minor": expected,
            "delta_minor": delta,
            "tie_out": delta == 0,
        }

    def render_equity_mobile(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("grant", "vest", "income", "days")
        if any(k not in req for k in d):
            return u.inv(tid, "unknown_field")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        gd = u.parse_date(d["grant"])
        vd = u.parse_date(d["vest"])
        income = u.int_in(d["income"], 0, 10**15)
        if gd is None or vd is None or income is None or vd < gd or (vd - gd).days > 3650:
            return u.inv(tid, "invalid_field")
        daylist = d["days"]
        if not isinstance(daylist, list) or not daylist or len(daylist) > 50:
            return u.inv(tid, "invalid_field")
        agg = {}
        for item in daylist:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_field")
            if any(k not in ("c", "s", "d", "r") for k in item):
                return u.inv(tid, "invalid_field")
            if any(k not in item or item[k] is None for k in ("c", "s", "d", "r")):
                return u.inv(tid, "invalid_field")
            c = u.str_id(item["c"], cap=40)
            s = u.str_id(item["s"], cap=40)
            dd = u.int_in(item["d"], 0, 4000)
            rr = u.int_in(item["r"], 0, 10000)
            if c is None or s is None or dd is None or rr is None:
                return u.inv(tid, "invalid_field")
            key = (c, s)
            if key in agg:
                return u.inv(tid, "invalid_field")
            agg[key] = (dd, rr)
        total = 0
        for dd, rr in agg.values():
            total += dd
        if total <= 0:
            return u.inv(tid, "invalid_field")
        keys = sorted(agg.keys())
        bases = {}
        rems = {}
        for k in keys:
            dd, rr = agg[k]
            q, rem = divmod(income * dd, total)
            bases[k] = q
            rems[k] = rem
        leftover = income - sum(bases.values())
        order = sorted(keys, key=lambda x: (-rems[x], x[0], x[1]))
        for k in order[:leftover]:
            bases[k] += 1
        allocs = []
        total_wh = 0
        for k in keys:
            dd, rr = agg[k]
            al = bases[k]
            wh = u.div_he(al * rr, 10000)
            total_wh += wh
            allocs.append({
                "country": k[0],
                "state": k[1],
                "days": dd,
                "allocated_minor": al,
                "withholding_minor": wh,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "total_days": total,
            "total_withholding_minor": total_wh,
            "allocations": allocs,
        }

    def render_holiday(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("country", "region", "date", "hours", "rate")
        if any(k not in req for k in d):
            return u.inv(tid, "unknown_field")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        country = u.str_id(d["country"], cap=40)
        region = u.str_id(d["region"], cap=40)
        day = u.parse_date(d["date"])
        hours = u.int_in(d["hours"], 0, 744)
        rate = u.int_in(d["rate"], 0, 10**9)
        if country is None or region is None or day is None or hours is None or rate is None:
            return u.inv(tid, "invalid_field")
        tables = {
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
        key = (country, region)
        if key not in tables:
            return u.inv(tid, "invalid_field")
        code = tables[key].get(day.isoformat(), "NONE")
        mult = 20000 if code != "NONE" else 10000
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

    def render_eor_vs_entity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("country", "employees", "months", "signs")
        if any(k not in req for k in d):
            return u.inv(tid, "unknown_field")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        country = u.str_id(d["country"], cap=40)
        employees = u.int_in(d["employees"], 0, 1000000)
        months = u.int_in(d["months"], 0, 1200)
        signs = d["signs"]
        if country is None or country not in ("DE", "FR", "UK", "CA", "US") or employees is None or months is None or not isinstance(signs, bool):
            return u.inv(tid, "invalid_field")
        aug = country == "DE" and months > 18
        pe = signs
        triggers = []
        if aug:
            triggers.append("AUG_18_MONTH_CAP")
        if pe:
            triggers.append("SIGNING_AUTHORITY_PE_RISK")
        if employees > 5:
            triggers.append("HEADCOUNT_ENTITY_THRESHOLD")
        entity = employees > 5 or aug or pe
        return {
            "task_id": tid,
            "status": "valid",
            "country": country,
            "eor_allowed": not aug,
            "pe_risk": pe,
            "entity_recommended": entity,
            "triggers": triggers,
        }

    def render_shadow_days(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = ("tax_year", "home_country", "log", "log_csv")
        if any(k not in allowed for k in d):
            return u.inv(tid, "unknown_field")
        missing = []
        if "tax_year" not in d or d["tax_year"] is None:
            missing.append("tax_year")
        if "home_country" not in d or d["home_country"] is None:
            missing.append("home_country")
        has_log = "log" in d and d["log"] is not None
        has_csv = "log_csv" in d and d["log_csv"] is not None
        if not has_log and not has_csv:
            missing.append("log")
        if missing:
            return u.need(tid, missing)
        tax_year = u.int_in(d["tax_year"], 2000, 2100)
        home_country = u.str_id(d["home_country"], cap=40)
        if tax_year is None or home_country is None:
            return u.inv(tid, "invalid_field")
        entries = []
        if has_log and has_csv:
            return u.inv(tid, "invalid_field")
        if has_csv:
            raw = d["log_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_field")
            rows = u.parse_csv(raw, ("date", "country", "days", "travel"), max_rows=50)
            if rows is None or not rows:
                return u.inv(tid, "invalid_field")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "invalid_field")
                dt = u.parse_date(row[0])
                country = u.str_id(row[1], cap=40)
                days = u.csv_int(row[2], 0, 366)
                travel = u.csv_bool(row[3])
                if dt is None or country is None or days is None or travel is None:
                    return u.inv(tid, "invalid_field")
                entries.append((dt, country, days, travel))
        else:
            log = d["log"]
            if not isinstance(log, list) or not log or len(log) > 50:
                return u.inv(tid, "invalid_field")
            for item in log:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_field")
                if any(k not in ("date", "country", "days", "travel") for k in item):
                    return u.inv(tid, "invalid_field")
                if any(k not in item or item[k] is None for k in ("date", "country", "days", "travel")):
                    return u.inv(tid, "invalid_field")
                dt = u.parse_date(item["date"])
                country = u.str_id(item["country"], cap=40)
                days = u.int_in(item["days"], 0, 366)
                travel = item["travel"]
                if dt is None or country is None or days is None or not isinstance(travel, bool):
                    return u.inv(tid, "invalid_field")
                entries.append((dt, country, days, travel))
        by_country = {}
        for dt, country, days, travel in entries:
            if not travel:
                continue
            by_country.setdefault(country, []).append((dt.toordinal(), dt.year, days))
        out_rows = []
        for country in sorted(by_country.keys()):
            items = by_country[country]
            calendar_days = sum(dd for _, yr, dd in items if yr == tax_year)
            ordered = sorted(items, key=lambda x: x[0])
            rolling_max = 0
            for i in range(len(ordered)):
                end = ordered[i][0]
                window = 0
                for j in range(i + 1):
                    if end - ordered[j][0] < 365:
                        window += ordered[j][2]
                if window > rolling_max:
                    rolling_max = window
            peak = max(calendar_days, rolling_max)
            flags = []
            if peak > 30:
                flags.append("OVER_30")
            if peak > 60:
                flags.append("OVER_60")
            if peak > 90:
                flags.append("OVER_90")
            if peak > 183:
                flags.append("OVER_183")
            out_rows.append({
                "country": country,
                "calendar_year_days": calendar_days,
                "rolling_12m_max_days": rolling_max,
                "flags": flags,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "tax_year": tax_year,
            "home_country": home_country,
            "countries": out_rows,
        }

    RENDER_FNS = {
        "hr-global-eor-invoice-reconcile": render_eor_invoice,
        "hr-global-equity-mobile-sourcing": render_equity_mobile,
        "hr-global-public-holiday-calendar": render_holiday,
        "hr-global-remote-eor-vs-entity": render_eor_vs_entity,
        "hr-global-shadow-payroll-days": render_shadow_days,
    }
    return RENDER_FNS


def _init_b1():
    def render_ir35(tid, d, u):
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
        if cest == "inside" or (not sub) or (not mut) or score >= 6:
            st = "sds_timely" if days <= 30 else "sds_late"
            return {"task_id": tid, "status": "valid", "engagement_id": eng, "verdict": "inside_scope", "inside_ir35": True, "sds_required": True, "paye_flag": True, "sds_status": st}
        return {"task_id": tid, "status": "valid", "engagement_id": eng, "verdict": "outside_scope", "inside_ir35": False, "sds_required": False, "paye_flag": False, "sds_status": "sds_not_required"}

    def render_jd(tid, d, u):
        pid, wt, text = u.str_id(d.get("posting_id")), d.get("worker_type"), d.get("text")
        if pid is None:
            return u.inv(tid, "bad_id")
        if type(wt) is not str or wt not in ("contractor", "employee"):
            return u.inv(tid, "bad_type")
        if type(text) is not str or not text or len(text) > 4000:
            return u.inv(tid, "bad_text")
        cues = ("mandatory 9-5 hours", "company uniform", "reports to manager", "benefits")
        found, lines = [], []
        for idx, line in enumerate(text.splitlines()):
            low = line.lower()
            for cue in cues:
                if cue in low:
                    found.append(cue)
                    lines.append(idx + 1)
        matched, hit = sorted(set(found)), sorted(set(lines))
        flagged = wt == "contractor" and bool(matched)
        return {"task_id": tid, "status": "valid", "posting_id": pid, "worker_type": wt, "flagged": flagged, "cue_count": len(matched), "matched_cues": matched, "matched_lines": hit, "finding": "control_cue_misclassification" if flagged else "clean_posting"}

    def render_submit(tid, d, u):
        cid, a1, a2 = u.str_id(d.get("candidate_id")), u.str_id(d.get("a1_id")), u.str_id(d.get("a2_id"))
        if cid is None or a1 is None or a2 is None:
            return u.inv(tid, "bad_id")
        win = u.int_in(d.get("window_months"), 1, 24)
        if win is None:
            return u.inv(tid, "bad_window")
        dd, d1, d2, sd = u.parse_date(d.get("direct_date")), u.parse_date(d.get("a1_date")), u.parse_date(d.get("a2_date")), u.parse_date(d.get("start_date"))
        if dd is None or d1 is None or d2 is None or sd is None:
            return u.inv(tid, "bad_date")
        cands = sorted([(dd, 0, "direct"), (d1, 1, a1), (d2, 1, a2)], key=lambda x: (x[0], x[1], x[2]))
        earliest, rank, winner = cands[0]
        m = earliest.month - 1 + win
        y = earliest.year + m // 12
        m = m % 12 + 1
        leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
        mdays = [31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        day = earliest.day if earliest.day <= mdays[m - 1] else mdays[m - 1]
        cutoff = type(earliest)(y, m, day)
        return {"task_id": tid, "status": "valid", "candidate_id": cid, "winner": winner, "winner_source": "direct" if rank == 0 else "agency", "earliest_date": earliest.isoformat(), "window_end": cutoff.isoformat(), "fee_eligible": earliest <= sd <= cutoff}

    def render_travel(tid, d, u):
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
        hotel = nights * (hrate if hrate < hcap else hcap)
        cap = (air if cls == "economy" else 0) + hotel + (meals if meals < mcap else mcap)
        payout = cap if cap < rcpt else rcpt
        return {"task_id": tid, "status": "valid", "claim_id": cid, "travel_class": cls, "class_ok": cls == "economy", "payout_cents": payout, "policy_cap_cents": cap, "receipt_total_cents": rcpt, "over_cap_cents": rcpt - payout, "disallowed_cents": rcpt - payout}

    def render_mvr(tid, d, u):
        did, pts, major = u.str_id(d.get("did")), d.get("pts"), d.get("major")
        if did is None:
            return u.inv(tid, "bad_id")
        if type(pts) is not list or len(pts) > 10:
            return u.inv(tid, "bad_points")
        total = 0
        for x in pts:
            if type(x) is not int or x < 0 or x > 20:
                return u.inv(tid, "bad_points")
            total += x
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

    RENDER_FNS = {
        "hr-global-uk-ir35-offpayroll": render_ir35,
        "hr-jd-contractor-vs-ft-phrasing": render_jd,
        "hr-loop-agency-submit-dedupe": render_submit,
        "hr-loop-travel-reimburse-audit": render_travel,
        "hr-mvr-point-threshold-audit": render_mvr,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_doa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("requester", "approver", "amount", "approver_limit", "approver_active", "org_edges")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        q = u.str_id(d["requester"])
        a = u.str_id(d["approver"])
        if q is None or a is None:
            return u.inv(tid, "bad_id")
        amt = u.int_in(d["amount"], 0, 10**9)
        lim = u.int_in(d["approver_limit"], 0, 10**9)
        if amt is None or lim is None:
            return u.inv(tid, "bad_amount")
        act = d["approver_active"]
        if not isinstance(act, bool):
            return u.inv(tid, "bad_active")
        edges = d["org_edges"]
        if not isinstance(edges, list) or len(edges) == 0:
            return u.inv(tid, "bad_edges")
        parent = {}
        for e in edges:
            if not isinstance(e, str) or e.count(">") != 1:
                return u.inv(tid, "bad_edges")
            p = e.split(">")
            m = u.str_id(p[0])
            r = u.str_id(p[1])
            if m is None or r is None or m == r:
                return u.inv(tid, "bad_edges")
            if r in parent and parent[r] != m:
                return u.inv(tid, "bad_edges")
            parent[r] = m
        for start in parent:
            seen = set()
            c = start
            while c in parent:
                if c in seen:
                    return u.inv(tid, "cycle")
                seen.add(c)
                c = parent[c]
        anc = set()
        c = q
        while c in parent:
            c = parent[c]
            anc.add(c)
        if a == q or a not in anc:
            return u.inv(tid, "not_ancestor")
        if not act:
            return u.inv(tid, "inactive_approver")
        if amt > lim:
            return u.inv(tid, "over_limit")
        return {"task_id": tid, "status": "valid", "approver": a, "amount": amt, "limit": lim, "active": True}

    def fn_render_hris(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if "erp" not in d or d["erp"] is None:
            miss.append("erp")
        has_json = "employees" in d and d["employees"] is not None
        has_csv = "employees_csv" in d and d["employees_csv"] is not None
        if not has_json and not has_csv:
            miss.append("employees")
        if miss:
            return u.need(tid, miss)
        erp = d["erp"]
        if not isinstance(erp, list) or len(erp) == 0:
            return u.inv(tid, "bad_erp")
        chart = set()
        for code in erp:
            if not isinstance(code, str):
                return u.inv(tid, "bad_erp")
            parts = code.split("|")
            if len(parts) != 3:
                return u.inv(tid, "bad_erp")
            c0 = u.str_id(parts[0])
            c1 = u.str_id(parts[1])
            c2 = u.str_id(parts[2])
            if c0 is None or c1 is None or c2 is None:
                return u.inv(tid, "bad_erp")
            chart.add((c0, c1, c2))
        rows = []
        if has_csv:
            raw = d["employees_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("emp_id", "cost_center", "entity", "dept", "active"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_row")
                eid = u.str_id(row[0])
                cc = u.str_id(row[1])
                ent = u.str_id(row[2])
                dep = u.str_id(row[3])
                act = u.csv_bool(row[4])
                if eid is None or cc is None or ent is None or dep is None or act is None:
                    return u.inv(tid, "bad_row")
                rows.append((eid, cc, ent, dep, act))
        else:
            emp = d["employees"]
            if not isinstance(emp, list) or len(emp) == 0:
                return u.inv(tid, "bad_row")
            for row in emp:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_row")
                eid = u.str_id(row[0])
                cc = u.str_id(row[1])
                ent = u.str_id(row[2])
                dep = u.str_id(row[3])
                act = row[4]
                if eid is None or cc is None or ent is None or dep is None or not isinstance(act, bool):
                    return u.inv(tid, "bad_row")
                rows.append((eid, cc, ent, dep, act))
        seen = set()
        validated = 0
        skipped = 0
        for eid, cc, ent, dep, act in rows:
            if eid in seen:
                return u.inv(tid, "duplicate_emp")
            seen.add(eid)
            if not act:
                skipped += 1
                continue
            if (cc, ent, dep) not in chart:
                return u.inv(tid, "unmapped_code")
            validated += 1
        return {"task_id": tid, "status": "valid", "validated": validated, "skipped": skipped, "mapped": validated}

    def fn_render_layer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        has_json = "tree" in d and d["tree"] is not None
        has_csv = "tree_csv" in d and d["tree_csv"] is not None
        if not has_json and not has_csv:
            return u.need(tid, ["tree"])
        rows = []
        if has_csv:
            raw = d["tree_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("emp_id", "manager_id", "org"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_row")
                eid = u.csv_int(row[0], 1, 10**9)
                mid = u.csv_int(row[1], 0, 10**9)
                org = u.str_id(row[2])
                if eid is None or mid is None or org is None:
                    return u.inv(tid, "bad_row")
                rows.append((eid, mid, org))
        else:
            tree = d["tree"]
            if not isinstance(tree, list) or len(tree) == 0:
                return u.inv(tid, "bad_row")
            for row in tree:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_row")
                eid = u.int_in(row[0], 1, 10**9)
                mid = u.int_in(row[1], 0, 10**9)
                org = u.str_id(row[2])
                if eid is None or mid is None or org is None:
                    return u.inv(tid, "bad_row")
                rows.append((eid, mid, org))
        if len(rows) == 0:
            return u.inv(tid, "bad_row")
        mgr_of = {}
        roots = []
        for eid, mid, org in rows:
            if eid in mgr_of:
                return u.inv(tid, "duplicate_emp")
            mgr_of[eid] = mid
            if mid == 0:
                roots.append(eid)
        if len(roots) != 1:
            return u.inv(tid, "bad_root")
        for eid, mid in mgr_of.items():
            if mid != 0 and mid not in mgr_of:
                return u.inv(tid, "bad_manager")
        for start in mgr_of:
            seen = set()
            c = start
            while c != 0:
                if c in seen:
                    return u.inv(tid, "cycle")
                seen.add(c)
                c = mgr_of[c]
        children = {eid: [] for eid in mgr_of}
        for eid, mid in mgr_of.items():
            if mid != 0:
                children[mid].append(eid)
        root = roots[0]
        depths = {root: 0}
        stack = [root]
        while stack:
            node = stack.pop()
            for ch in children[node]:
                depths[ch] = depths[node] + 1
                stack.append(ch)
        if len(depths) != len(mgr_of):
            return u.inv(tid, "cycle")
        n = len(mgr_of)
        total = sum(depths.values())
        maxd = max(depths.values())
        managers = 0
        single = 0
        for eid in children:
            k = len(children[eid])
            if k > 0:
                managers += 1
            if k == 1:
                single += 1
        ics = n - managers
        return {"task_id": tid, "status": "valid", "max_depth": maxd, "mean_depth": u.div_he(total, n), "managers": managers, "ics": ics, "single_report_mgrs": single}

    def fn_render_remote(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("hub_lat", "hub_lon", "employees") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        hlat = u.int_in(d["hub_lat"], -90000000, 90000000)
        hlon = u.int_in(d["hub_lon"], -180000000, 180000000)
        if hlat is None or hlon is None:
            return u.inv(tid, "bad_coord")
        emps = d["employees"]
        if not isinstance(emps, list) or len(emps) == 0:
            return u.inv(tid, "bad_emp")
        import math
        S = 10**9
        PI_S = 3141592653
        rows = []
        seen = set()
        for row in emps:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_emp")
            eid = u.str_id(row[0])
            lat = u.int_in(row[1], -90000000, 90000000)
            lon = u.int_in(row[2], -180000000, 180000000)
            if eid is None or lat is None or lon is None:
                return u.inv(tid, "bad_emp")
            if eid in seen:
                return u.inv(tid, "bad_emp")
            seen.add(eid)
            rows.append((eid, lat, lon))
        hub = 0
        hybrid = 0
        remote = 0
        for eid, lat, lon in rows:
            dlat = lat - hlat
            if dlat < 0:
                dlat = -dlat
            dlon = lon - hlon
            if dlon < 0:
                dlon = -dlon
            rlat = u.div_he(dlat * PI_S, 180000000)
            rlon = u.div_he(dlon * PI_S, 180000000)
            x = u.div_he(rlat * 39587613, 10000)
            y0 = u.div_he(rlon * 39587613, 10000)
            mlat = u.div_he(lat + hlat, 2)
            if mlat < 0:
                mlat = -mlat
            xr = u.div_he(mlat * PI_S, 180000000)
            term = S
            cosv = S
            sign = -1
            for k in range(1, 9):
                term = u.div_he(term * xr * xr, S * S * (2 * k - 1) * (2 * k))
                cosv = cosv + sign * term
                sign = -sign
            y = u.div_he(y0 * cosv, S)
            dist = math.isqrt(x * x + y * y)
            if dist < 35 * S:
                hub += 1
            elif dist <= 60 * S:
                hybrid += 1
            else:
                remote += 1
        total = len(rows)
        return {"task_id": tid, "status": "valid", "hub": hub, "hybrid": hybrid, "remote": remote, "total": total, "parity": hub + hybrid + remote == total}

    def fn_render_seat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("approved", "employee_positions", "req_positions") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        approved = d["approved"]
        emps = d["employee_positions"]
        reqs = d["req_positions"]
        if not isinstance(approved, list) or not isinstance(emps, list) or not isinstance(reqs, list):
            return u.inv(tid, "bad_list")
        aset = set()
        for p in approved:
            pid = u.str_id(p)
            if pid is None:
                return u.inv(tid, "bad_id")
            if pid in aset:
                return u.inv(tid, "duplicate_approved")
            aset.add(pid)
        seats = []
        for p in emps:
            pid = u.str_id(p)
            if pid is None:
                return u.inv(tid, "bad_id")
            seats.append(pid)
        for p in reqs:
            pid = u.str_id(p)
            if pid is None:
                return u.inv(tid, "bad_id")
            seats.append(pid)
        used = set()
        for pid in seats:
            if pid in used:
                return u.inv(tid, "duplicate_seat")
            used.add(pid)
            if pid not in aset:
                return u.inv(tid, "ghost_seat")
        return {"task_id": tid, "status": "valid", "approved": len(aset), "seats": len(seats), "employees": len(emps), "reqs": len(reqs), "unused": len(aset) - len(seats)}

    RENDER_FNS = {
        "hr-org-approval-doa-matrix-qa": fn_render_doa,
        "hr-org-hris-erp-costcenter-sync": fn_render_hris,
        "hr-org-layer-depth-compression": fn_render_layer,
        "hr-org-remote-vs-hub-density": fn_render_remote,
        "hr-org-seat-position-budget-tie": fn_render_seat,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_sui(tid, d, u):
        st = u.str_id(d.get("state"), 2)
        if st is None or len(st) != 2 or any(not ("A" <= c <= "Z") for c in st): return u.inv(tid, "bad_state")
        nd = u.parse_date(d.get("notice_date")); sd = u.parse_date(d.get("sep_date")); cd = u.parse_date(d.get("clm_sep")); pd = u.parse_date(d.get("prot_date"))
        if nd is None or sd is None or cd is None or pd is None: return u.inv(tid, "bad_date")
        nw = u.int_in(d.get("not_wage"), 0, 10**12); hw = u.int_in(d.get("hris_wage"), 0, 10**12)
        if nw is None or hw is None: return u.inv(tid, "bad_wage")
        mc = d.get("misconduct"); vol = d.get("voluntary"); qp = d.get("quit_proof")
        if type(mc) is not bool or type(vol) is not bool or type(qp) is not bool: return u.inv(tid, "bad_bool")
        ddl = type(nd).fromordinal(nd.toordinal() + 10); timely = nd.toordinal() <= pd.toordinal() <= nd.toordinal() + 10
        sep_ok = sd == cd; wd = nw - hw; basis = "misconduct" if mc else ("voluntary" if vol and qp else "none")
        return {"task_id": tid, "status": "valid", "deadline": ddl.isoformat(), "timely": timely, "sep_ok": sep_ok, "wage_diff": wd, "wage_ok": wd == 0, "basis": basis, "recommend": timely and sep_ok and wd == 0 and basis != "none"}

    def fn_render_warn(tid, d, u):
        st = u.str_id(d.get("state"), 2)
        if st is None or len(st) != 2 or any(not ("A" <= c <= "Z") for c in st): return u.inv(tid, "bad_state")
        tot = u.int_in(d.get("total_ee"), 0, 10**7); aff = u.int_in(d.get("affected_ee"), 0, 10**7)
        if tot is None or aff is None or aff > tot: return u.inv(tid, "bad_count")
        ld = u.parse_date(d.get("lay_date")); nd = u.parse_date(d.get("notice_date"))
        if ld is None or nd is None or ld.toordinal() < nd.toordinal(): return u.inv(tid, "bad_date")
        wp = u.int_in(d.get("weekly_pay"), 0, 10**10)
        if wp is None: return u.inv(tid, "bad_pay")
        ten = u.int_in(d.get("tenure_yrs"), 0, 80)
        if ten is None: return u.inv(tid, "bad_year")
        notice_days = ld.toordinal() - nd.toordinal(); fed = tot >= 100 and aff >= 50; st_trig = False; st_days = 0; nj = False
        if st == "CA":
            if tot >= 75 and aff >= 50: st_trig = True; st_days = 60
        elif st == "NY":
            if tot >= 50 and aff >= 25: st_trig = True; st_days = 90
        elif st == "NJ":
            if tot >= 50 and aff >= 25: st_trig = True; st_days = 90; nj = True
        elif st == "IL":
            if tot >= 75 and aff >= 50: st_trig = True; st_days = 60
        trig = fed or st_trig; req = max(60 if fed else 0, st_days) if trig else 0; short = max(0, req - notice_days)
        back = u.div_he(aff * wp * short, 7) if short > 0 else 0; sev = aff * ten * wp if (nj and st_trig and ten > 0) else 0
        return {"task_id": tid, "status": "valid", "trigger": trig, "req_days": req, "short_days": short, "backpay": back, "sev_cents": sev, "notice_ok": notice_days >= req}

    def fn_render_fica(tid, d, u):
        succ = d.get("successor")
        if type(succ) is not bool: return u.inv(tid, "bad_bool")
        pr = u.int_in(d.get("prior_wages"), 0, 10**12); nw = u.int_in(d.get("new_wages"), 0, 10**12); cap = u.int_in(d.get("cap_cents"), 1, 10**12)
        if pr is None or nw is None or cap is None: return u.inv(tid, "bad_wage")
        eff = min(pr, cap) if succ else 0; room = cap - eff
        if room < 0: room = 0
        tax_new = min(nw, room); tax_emp = u.div_he(tax_new * 62, 1000)
        return {"task_id": tid, "status": "valid", "taxable_new": tax_new, "tax_emp": tax_emp, "tax_both": tax_emp * 2, "credit": bool(succ and pr > 0), "cap_hit": eff + nw >= cap}

    def fn_render_941(tid, d, u):
        hdr = ("emp", "gross", "fit", "ss_wage", "ss_tax", "med_wage", "med_tax", "tips", "cobra", "active")
        ds = u.str_id(d.get("dep_sched"), 20)
        if ds is None or ds not in ("monthly", "semiweekly"): return u.inv(tid, "bad_sched")
        lb = u.int_in(d.get("lookback"), 0, 10**13); q = u.int_in(d.get("qtr"), 1, 4); yr = u.int_in(d.get("year"), 2000, 2100)
        if lb is None: return u.inv(tid, "bad_look")
        if q is None or yr is None: return u.inv(tid, "bad_period")
        rows = []
        if "rows_csv" in d:
            raw = u.parse_csv(d.get("rows_csv"), hdr, 50)
            if raw is None: return u.inv(tid, "bad_rows")
            for r in raw:
                e = u.str_id(r[0], 40); vals = [u.csv_int(r[i], 0, 10**12) for i in range(1, 9)]; act = u.csv_bool(r[9])
                if e is None or act is None or any(v is None for v in vals): return u.inv(tid, "bad_rows")
                rows.append((vals, act))
        else:
            jr = d.get("rows")
            if type(jr) is not list or not (1 <= len(jr) <= 50): return u.inv(tid, "bad_rows")
            for r in jr:
                if type(r) is not list or len(r) != 10: return u.inv(tid, "bad_rows")
                e = u.str_id(r[0], 40); vals = [u.int_in(r[i], 0, 10**12) for i in range(1, 9)]; act = r[9]
                if e is None or type(act) is not bool or any(v is None for v in vals): return u.inv(tid, "bad_rows")
                rows.append((vals, act))
        totals = [0] * 8; active = 0
        for vals, act in rows:
            if not act: continue
            active += 1
            for i in range(8): totals[i] += vals[i]
        if active == 0: return u.inv(tid, "no_rows")
        gross, fit, ssw, sst, medw, medt, tips, cobra = totals
        ss_ok = sst == u.div_he((ssw + tips) * 62, 1000); med_ok = medt == u.div_he((medw + tips) * 145, 10000)
        sched_ok = (lb >= 5000000) == (ds == "semiweekly"); total_tax = fit + 2 * (sst + medt) - cobra
        return {"task_id": tid, "status": "valid", "gross": gross, "fit": fit, "ss_wage": ssw, "ss_tax": sst, "med_wage": medw, "med_tax": medt, "tips": tips, "cobra": cobra, "total_tax": total_tax, "ss_ok": ss_ok, "med_ok": med_ok, "sched_ok": sched_ok, "tie_ok": ss_ok and med_ok and sched_ok}

    def fn_render_futa(tid, d, u):
        st = u.str_id(d.get("state"), 2)
        if st is None or len(st) != 2 or any(not ("A" <= c <= "Z") for c in st): return u.inv(tid, "bad_state")
        wg = d.get("wages")
        if type(wg) is not list or not (1 <= len(wg) <= 500): return u.inv(tid, "bad_wages")
        taxable = 0
        for x in wg:
            v = u.int_in(x, 0, 10**12)
            if v is None: return u.inv(tid, "bad_wages")
            taxable += v if v < 700000 else 700000
        tl = d.get("timely")
        if type(tl) is not bool: return u.inv(tid, "bad_bool")
        bps = {"CA": 90, "NY": 60, "IL": 30, "NJ": 30, "CT": 60}.get(st, 0)
        gross = u.div_he(taxable * 600, 10000); credit = u.div_he(taxable * 540, 10000) if tl else 0; sur = u.div_he(taxable * bps, 10000)
        return {"task_id": tid, "status": "valid", "taxable": taxable, "gross_tax": gross, "credit": credit, "surcharge": sur, "net_tax": gross - credit + sur}

    RENDER_FNS = {
        "hr-sep-sui-protest-reason-audit": fn_render_sui,
        "hr-sep-warn-act-60-90-notice": fn_render_warn,
        "hr-tax-fica-rehire-successor": fn_render_fica,
        "hr-tax-form-941-tieout": fn_render_941,
        "hr-tax-futa-credit-reduction": fn_render_futa,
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
