#!/usr/bin/env python3
"""Clean-room independent verifier for gov-pub-foodtruck-health-fire-qa."""
from __future__ import annotations
import re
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
  "gov-pub-foodtruck-health-fire-qa": "gov-pub-foodtruck-health-fire-qa",
  "gov-pub-gasb34-asset-deprec-tie": "gov-pub-gasb34-asset-deprec-tie",
  "gov-pub-gov-travel-gsa-voucher": "gov-pub-gov-travel-gsa-voucher",
  "gov-pub-grading-cutfill-haul-qa": "gov-pub-grading-cutfill-haul-qa",
  "gov-pub-ibc-occupancy-load-calc": "gov-pub-ibc-occupancy-load-calc",
  "gov-pub-icap-central-chargeback": "gov-pub-icap-central-chargeback",
  "gov-pub-initiative-sample-verify": "gov-pub-initiative-sample-verify",
  "gov-pub-inmate-commissary-trust": "gov-pub-inmate-commissary-trust",
  "gov-pub-ite-traffic-trip-gen": "gov-pub-ite-traffic-trip-gen",
  "gov-pub-jury-pool-stipend-tieout": "gov-pub-jury-pool-stipend-tieout",
  "gov-re-title-commitment-sched-b": "gov-re-title-commitment-sched-b",
  "gov-re-title-simultaneous-issue": "gov-re-title-simultaneous-issue",
  "gov-re-transfer-tax-recording": "gov-re-transfer-tax-recording",
  "gov-re-trid-le-cd-tolerance": "gov-re-trid-le-cd-tolerance",
  "gov-re-trust-3way-reconcile": "gov-re-trust-3way-reconcile",
  "leg-sec-form-144-volume-cap": "leg-sec-form-144-volume-cap",
  "leg-sec-form-d-blue-sky-amend": "leg-sec-form-d-blue-sky-amend",
  "leg-sec-form-sd-cmrt-rollup": "leg-sec-form-sd-cmrt-rollup",
  "leg-sec-reg-a-tier-cap-audit": "leg-sec-reg-a-tier-cap-audit",
  "leg-sf425-federal-cash-tieout": "leg-sf425-federal-cash-tieout"
}
REQ_FIELDS = {
  "gov-pub-foodtruck-health-fire-qa": [
    "as_of",
    "commissary_exp",
    "food_manager_exp",
    "propane_check_exp",
    "hood_cert_exp",
    "hood_rating"
  ],
  "gov-pub-gasb34-asset-deprec-tie": [
    "year",
    "tags"
  ],
  "gov-pub-gov-travel-gsa-voucher": [
    "days",
    "nights",
    "lodge_rate",
    "lodge_cap",
    "mie_rate",
    "meals_b",
    "meals_l",
    "meals_d"
  ],
  "gov-pub-grading-cutfill-haul-qa": [
    "cut",
    "fill",
    "swell",
    "cap",
    "rate",
    "min_bond"
  ],
  "gov-pub-ibc-occupancy-load-calc": [
    "rooms",
    "egress",
    "width"
  ],
  "gov-pub-icap-central-chargeback": [
    "pool_cents",
    "enterprise_headcount",
    "enterprise_pcs",
    "enterprise_ap",
    "grant_headcount",
    "grant_pcs",
    "grant_ap"
  ],
  "gov-pub-initiative-sample-verify": [
    "required_signatures",
    "raw_signatures"
  ],
  "gov-pub-inmate-commissary-trust": [
    "opening_cents",
    "deposit_cents",
    "garnish_bps",
    "purchase_cents"
  ],
  "gov-pub-ite-traffic-trip-gen": [
    "units",
    "rate_am_milli",
    "rate_pm_milli",
    "passby_bps",
    "internal_bps"
  ],
  "gov-pub-jury-pool-stipend-tieout": [
    "mileage_cents_per_mile"
  ],
  "gov-re-title-commitment-sched-b": [
    "commitment_text"
  ],
  "gov-re-title-simultaneous-issue": [
    "purchase_price_cents",
    "loan_amount_cents",
    "simultaneous_discount_pct",
    "endorsement_fee_cents",
    "rate_card"
  ],
  "gov-re-transfer-tax-recording": [
    "consideration",
    "mortgage",
    "st_rate",
    "co_rate",
    "mtg_rate",
    "mansion",
    "rec_page",
    "pages",
    "check"
  ],
  "gov-re-trid-le-cd-tolerance": [
    "le_zero",
    "cd_zero",
    "le_ten",
    "cd_ten",
    "le_unlim",
    "cd_unlim"
  ],
  "gov-re-trust-3way-reconcile": [
    "bank",
    "od_checks",
    "transit",
    "gl",
    "owner",
    "tenant"
  ],
  "leg-sec-form-144-volume-cap": [
    "outstanding_shares",
    "proposed_shares",
    "prior_3mo_sales",
    "weekly_volumes"
  ],
  "leg-sec-form-d-blue-sky-amend": [
    "first_sale_date",
    "investors"
  ],
  "leg-sec-form-sd-cmrt-rollup": [
    "cmrt_rows"
  ],
  "leg-sec-reg-a-tier-cap-audit": [
    "tier",
    "offering_date",
    "sales"
  ],
  "leg-sf425-federal-cash-tieout": [
    "reported_cash_cents",
    "reported_outlays_cents",
    "ledger"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-pub-foodtruck-health-fire-qa": [
    "as_of",
    "commissary_exp",
    "food_manager_exp",
    "hood_cert_exp",
    "hood_rating",
    "propane_check_exp"
  ],
  "gov-pub-gasb34-asset-deprec-tie": [
    "assets",
    "assets_csv",
    "tags",
    "year"
  ],
  "gov-pub-gov-travel-gsa-voucher": [
    "days",
    "lodge_cap",
    "lodge_rate",
    "meals_b",
    "meals_d",
    "meals_l",
    "mie_rate",
    "nights"
  ],
  "gov-pub-grading-cutfill-haul-qa": [
    "cap",
    "cut",
    "fill",
    "min_bond",
    "rate",
    "swell"
  ],
  "gov-pub-ibc-occupancy-load-calc": [
    "egress",
    "rooms",
    "width"
  ],
  "gov-pub-icap-central-chargeback": [
    "enterprise_ap",
    "enterprise_headcount",
    "enterprise_pcs",
    "grant_ap",
    "grant_headcount",
    "grant_pcs",
    "pool_cents"
  ],
  "gov-pub-initiative-sample-verify": [
    "raw_signatures",
    "required_signatures",
    "samples",
    "samples_csv"
  ],
  "gov-pub-inmate-commissary-trust": [
    "deposit_cents",
    "garnish_bps",
    "opening_cents",
    "purchase_cents"
  ],
  "gov-pub-ite-traffic-trip-gen": [
    "internal_bps",
    "passby_bps",
    "rate_am_milli",
    "rate_pm_milli",
    "units"
  ],
  "gov-pub-jury-pool-stipend-tieout": [
    "jurors",
    "jurors_csv",
    "mileage_cents_per_mile"
  ],
  "gov-re-title-commitment-sched-b": [
    "commitment_text"
  ],
  "gov-re-title-simultaneous-issue": [
    "endorsement_fee_cents",
    "loan_amount_cents",
    "purchase_price_cents",
    "rate_card",
    "simultaneous_discount_pct"
  ],
  "gov-re-transfer-tax-recording": [
    "check",
    "co_rate",
    "consideration",
    "mansion",
    "mortgage",
    "mtg_rate",
    "pages",
    "rec_page",
    "st_rate"
  ],
  "gov-re-trid-le-cd-tolerance": [
    "cd_ten",
    "cd_unlim",
    "cd_zero",
    "le_ten",
    "le_unlim",
    "le_zero"
  ],
  "gov-re-trust-3way-reconcile": [
    "bank",
    "gl",
    "od_checks",
    "owner",
    "tenant",
    "transit"
  ],
  "leg-sec-form-144-volume-cap": [
    "outstanding_shares",
    "prior_3mo_sales",
    "proposed_shares",
    "volume_csv",
    "weekly_volumes"
  ],
  "leg-sec-form-d-blue-sky-amend": [
    "first_sale_date",
    "investors",
    "investors_csv"
  ],
  "leg-sec-form-sd-cmrt-rollup": [
    "cmrt_csv",
    "cmrt_rows"
  ],
  "leg-sec-reg-a-tier-cap-audit": [
    "offering_date",
    "sales",
    "sales_csv",
    "tier"
  ],
  "leg-sf425-federal-cash-tieout": [
    "ledger",
    "ledger_csv",
    "reported_cash_cents",
    "reported_outlays_cents"
  ]
}.items()}
CSV_MODES = {
  "gov-pub-gasb34-asset-deprec-tie": [
    "assets",
    "assets_csv"
  ],
  "gov-pub-initiative-sample-verify": [
    "samples",
    "samples_csv"
  ],
  "gov-pub-jury-pool-stipend-tieout": [
    "jurors",
    "jurors_csv"
  ],
  "leg-sec-form-144-volume-cap": [
    "weekly_volumes",
    "volume_csv"
  ],
  "leg-sec-form-d-blue-sky-amend": [
    "investors",
    "investors_csv"
  ],
  "leg-sec-form-sd-cmrt-rollup": [
    "cmrt_rows",
    "cmrt_csv"
  ],
  "leg-sec-reg-a-tier-cap-audit": [
    "sales",
    "sales_csv"
  ],
  "leg-sf425-federal-cash-tieout": [
    "ledger",
    "ledger_csv"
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
        return _check_envelope(tid, {})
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


def _init_b0():
    def fn_check_foodtruck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("as_of", "commissary_exp", "food_manager_exp", "propane_check_exp", "hood_cert_exp", "hood_rating")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        asof = u.parse_date(d["as_of"])
        comm = u.parse_date(d["commissary_exp"])
        mgr = u.parse_date(d["food_manager_exp"])
        prop = u.parse_date(d["propane_check_exp"])
        hood = u.parse_date(d["hood_cert_exp"])
        if asof is None or comm is None or mgr is None or prop is None or hood is None:
            return u.inv(tid, "bad_date")
        rating = u.str_id(d["hood_rating"], 20)
        if rating not in ("UL-300", "other"):
            return u.inv(tid, "bad_enum")
        ok_c = comm >= asof
        ok_m = mgr >= asof
        ok_p = prop >= asof
        ok_h = hood >= asof
        ok_hood = rating == "UL-300"
        count = 0
        for flag in (ok_c, ok_m, ok_p, ok_h):
            if not flag:
                count += 1
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": ok_c and ok_m and ok_p and ok_h and ok_hood,
            "hood_ok": ok_hood,
            "commissary_ok": ok_c,
            "food_manager_ok": ok_m,
            "propane_ok": ok_p,
            "hood_cert_ok": ok_h,
            "expired_count": count,
        }

    def fn_check_gasb34(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("year", "tags")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        json_mode = "assets" in d and d["assets"] is not None
        csv_mode = "assets_csv" in d and d["assets_csv"] is not None
        if not json_mode and not csv_mode:
            return u.need(tid, ["assets"])
        fy = u.int_in(d["year"], 1990, 2100)
        if fy is None:
            return u.inv(tid, "bad_int")
        raw_tags = d["tags"]
        if not isinstance(raw_tags, list) or len(raw_tags) > 100:
            return u.inv(tid, "bad_tags")
        scanned = set()
        for val in raw_tags:
            clean = u.str_id(val, 40)
            if clean is None:
                return u.inv(tid, "bad_tags")
            scanned.add(clean)
        valid_classes = ("land", "cip", "equip", "bldg", "veh")
        records = []
        if json_mode:
            items = d["assets"]
            if not isinstance(items, list) or len(items) < 1 or len(items) > 50:
                return u.inv(tid, "bad_asset")
            for item in items:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_asset")
                t_id = u.str_id(item.get("tag"), 40)
                klass = u.str_id(item.get("cls"), 10)
                cst = u.int_in(item.get("cost"), 0, 10**12)
                slv = u.int_in(item.get("salv"), 0, 10**12)
                yrs = u.int_in(item.get("life"), 1, 100)
                act = item.get("active")
                if t_id is None or klass not in valid_classes or cst is None or slv is None or yrs is None or not isinstance(act, bool):
                    return u.inv(tid, "bad_asset")
                if slv > cst:
                    return u.inv(tid, "bad_asset")
                records.append((t_id, klass, cst, slv, yrs, act))
        else:
            blob = d["assets_csv"]
            if not isinstance(blob, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(blob, ("tag", "cls", "cost", "salv", "life", "active"), max_rows=50)
            if not table:
                return u.inv(tid, "bad_csv")
            for parts in table:
                if not isinstance(parts, (list, tuple)) or len(parts) != 6:
                    return u.inv(tid, "bad_csv")
                if not isinstance(parts[0], str) or not isinstance(parts[1], str) or not isinstance(parts[5], str):
                    return u.inv(tid, "bad_csv")
                t_id = u.str_id(parts[0].strip(), 40)
                klass = u.str_id(parts[1].strip(), 10)
                cst = u.csv_int(parts[2], 0, 10**12)
                slv = u.csv_int(parts[3], 0, 10**12)
                yrs = u.csv_int(parts[4], 1, 100)
                act = u.csv_bool(parts[5].strip())
                if t_id is None or klass not in valid_classes or cst is None or slv is None or yrs is None or act is None:
                    return u.inv(tid, "bad_csv")
                if slv > cst:
                    return u.inv(tid, "bad_csv")
                records.append((t_id, klass, cst, slv, yrs, act))
        annual_sum = 0
        nbv_sum = 0
        floor_ok = True
        seen_tags = set()
        for t_id, klass, cst, slv, yrs, act in records:
            if t_id in seen_tags:
                return u.inv(tid, "bad_asset" if json_mode else "bad_csv")
            seen_tags.add(t_id)
            if klass in ("land", "cip") or not act:
                dep = 0
                book = cst
            else:
                dep = u.div_he(cst - slv, yrs)
                book = cst - dep
                if book < slv:
                    floor_ok = False
            annual_sum += dep
            nbv_sum += book
        absent = len(seen_tags - scanned)
        unexpected = len(scanned - seen_tags)
        tags_match = absent == 0 and unexpected == 0
        return {
            "task_id": tid,
            "status": "valid",
            "total_annual_dep_cents": annual_sum,
            "total_nbv_cents": nbv_sum,
            "missing_tag_count": absent,
            "extra_tag_count": unexpected,
            "tags_ok": tags_match,
            "nbv_ok": floor_ok,
            "compliant": tags_match and floor_ok,
        }

    def fn_check_gsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("days", "nights", "lodge_rate", "lodge_cap", "mie_rate", "meals_b", "meals_l", "meals_d")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        tdays = u.int_in(d["days"], 1, 60)
        lnights = u.int_in(d["nights"], 0, 60)
        rate = u.int_in(d["lodge_rate"], 0, 10**7)
        cap = u.int_in(d["lodge_cap"], 0, 10**7)
        mie_rate = u.int_in(d["mie_rate"], 0, 10**5)
        bk = u.int_in(d["meals_b"], 0, 60)
        lu = u.int_in(d["meals_l"], 0, 60)
        dn = u.int_in(d["meals_d"], 0, 60)
        if tdays is None or lnights is None or rate is None or cap is None or mie_rate is None or bk is None or lu is None or dn is None:
            return u.inv(tid, "bad_int")
        if bk > tdays or lu > tdays or dn > tdays:
            return u.inv(tid, "bad_meals")
        lodge_allowed = (rate if rate < cap else cap) * lnights
        partial = u.div_he(mie_rate * 3, 4)
        if tdays == 1:
            mie_base = partial
        else:
            mie_base = 2 * partial + (tdays - 2) * mie_rate
        b_ded = u.div_he(mie_rate * 20, 100)
        l_ded = u.div_he(mie_rate * 30, 100)
        d_ded = u.div_he(mie_rate * 35, 100)
        deductions = bk * b_ded + lu * l_ded + dn * d_ded
        mie_allowed = mie_base - deductions
        hit_floor = False
        if mie_allowed < 0:
            mie_allowed = 0
            hit_floor = True
        return {
            "task_id": tid,
            "status": "valid",
            "lodging_allowed_cents": lodge_allowed,
            "mie_allowed_cents": mie_allowed,
            "total_reimbursement_cents": lodge_allowed + mie_allowed,
            "lodging_capped": rate > cap,
            "meal_deduction_capped": hit_floor,
        }

    def fn_check_cutfill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("cut", "fill", "swell", "cap", "rate", "min_bond")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        cut_cy = u.int_in(d["cut"], 0, 10**6)
        fill_cy = u.int_in(d["fill"], 0, 10**6)
        swell_pct = u.int_in(d["swell"], 0, 100)
        truck_cap = u.int_in(d["cap"], 1, 100)
        bond_rate = u.int_in(d["rate"], 0, 10**6)
        floor = u.int_in(d["min_bond"], 0, 10**9)
        if cut_cy is None or fill_cy is None or swell_pct is None or truck_cap is None or bond_rate is None or floor is None:
            return u.inv(tid, "bad_int")
        loose = u.div_he(cut_cy * (100 + swell_pct), 100)
        net_cy = loose - fill_cy
        mag = -net_cy if net_cy < 0 else net_cy
        trips = (mag + truck_cap - 1) // truck_cap if mag else 0
        surety = mag * bond_rate
        if surety < floor:
            surety = floor
        return {
            "task_id": tid,
            "status": "valid",
            "net_export_cy": net_cy,
            "is_export": net_cy >= 0,
            "truckloads": trips,
            "bond_cents": surety,
        }

    def fn_check_ibc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        required = ("rooms", "egress", "width")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        space_list = d["rooms"]
        if not isinstance(space_list, list) or len(space_list) < 1 or len(space_list) > 50:
            return u.inv(tid, "bad_room")
        occupants = 0
        for space in space_list:
            if not isinstance(space, dict):
                return u.inv(tid, "bad_room")
            area = u.int_in(space.get("area"), 1, 1000000)
            factor = u.int_in(space.get("factor"), 1, 1000)
            if area is None or factor is None or factor not in (7, 15, 50, 100):
                return u.inv(tid, "bad_room")
            occupants += (area + factor - 1) // factor
        etype = u.str_id(d["egress"], 10)
        if etype not in ("stair", "level"):
            return u.inv(tid, "bad_enum")
        width = u.int_in(d["width"], 0, 1000000)
        if width is None:
            return u.inv(tid, "bad_int")
        factor_hundredths = 20 if etype == "stair" else 15
        need_width = occupants * factor_hundredths
        return {
            "task_id": tid,
            "status": "valid",
            "total_occupant_load": occupants,
            "required_egress_width_hundredths_in": need_width,
            "egress_ok": width >= need_width,
        }

    CHECK_FNS = {
        "gov-pub-foodtruck-health-fire-qa": fn_check_foodtruck,
        "gov-pub-gasb34-asset-deprec-tie": fn_check_gasb34,
        "gov-pub-gov-travel-gsa-voucher": fn_check_gsa,
        "gov-pub-grading-cutfill-haul-qa": fn_check_cutfill,
        "gov-pub-ibc-occupancy-load-calc": fn_check_ibc,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_icap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        keys = (
            "pool_cents", "enterprise_headcount", "enterprise_pcs", "enterprise_ap",
            "grant_headcount", "grant_pcs", "grant_ap",
        )
        missing = []
        for k in keys:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        vals = []
        caps = (10 ** 15, 10 ** 9, 10 ** 9, 10 ** 9, 10 ** 9, 10 ** 9, 10 ** 9)
        for idx, k in enumerate(keys):
            vals.append(u.int_in(d[k], 0, caps[idx]))
        if any(v is None for v in vals):
            return u.inv(tid, "value")
        pool, eh, ep, ea, gh, gp, ga = vals
        ew = eh + ep + ea
        gw = gh + gp + ga
        total = ew + gw
        if total == 0:
            return u.inv(tid, "value")
        enterprise = u.div_he(pool * ew, total)
        return {
            "task_id": tid, "status": "valid", "pool_cents": pool,
            "enterprise_weight": ew, "grant_weight": gw, "total_weight": total,
            "enterprise_cents": enterprise, "grant_cents": pool - enterprise,
        }

    def fn_check_initiative(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        missing = []
        for k in ("required_signatures", "raw_signatures"):
            if k not in d or d.get(k) is None:
                missing.append(k)
        csv_present = d.get("samples_csv") is not None
        json_present = d.get("samples") is not None
        if not csv_present and not json_present:
            missing.append("samples_csv")
        if missing:
            return u.need(tid, missing)
        req = u.int_in(d["required_signatures"], 1, 10 ** 12)
        raw = u.int_in(d["raw_signatures"], 0, 10 ** 12)
        if req is None or raw is None:
            return u.inv(tid, "value")
        vc = 0
        dc = 0
        count = 0
        if csv_present:
            text = d["samples_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "csv")
            table = u.parse_csv(text, ("valid", "duplicate"), max_rows=50)
            if table is None or len(table) < 1 or len(table) > 50:
                return u.inv(tid, "csv")
            count = len(table)
            for row in table:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "csv")
                bv = u.csv_bool(row[0])
                bd = u.csv_bool(row[1])
                if bv is None or bd is None:
                    return u.inv(tid, "csv")
                if bv:
                    vc += 1
                if bd:
                    dc += 1
        else:
            items = d["samples"]
            if not isinstance(items, list) or len(items) < 1 or len(items) > 50:
                return u.inv(tid, "samples")
            count = len(items)
            for item in items:
                if not isinstance(item, dict) or "valid" not in item or "duplicate" not in item:
                    return u.inv(tid, "samples")
                bv = item["valid"]
                bd = item["duplicate"]
                if type(bv) is not bool or type(bd) is not bool:
                    return u.inv(tid, "samples")
                if bv:
                    vc += 1
                if bd:
                    dc += 1
        vbp = u.div_he(vc * 10000, count)
        dbp = u.div_he((count - dc) * 10000, count)
        proj = u.div_he(raw * vc * (count - dc), count * count)
        lim = u.div_he(req * 110, 100)
        return {
            "task_id": tid, "status": "valid", "sample_count": count,
            "valid_count": vc, "duplicate_count": dc,
            "valid_pct_bp": vbp, "duplicate_factor_bp": dbp,
            "projected_valid": proj, "margin": proj - req,
            "threshold_110": lim, "pass_95": vbp >= 9500,
            "pass_110": proj >= lim,
        }

    def fn_check_inmate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        keys = ("opening_cents", "deposit_cents", "garnish_bps", "purchase_cents")
        missing = []
        for k in keys:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        opening = u.int_in(d["opening_cents"], 0, 10 ** 15)
        dep = u.int_in(d["deposit_cents"], 0, 10 ** 15)
        bps = u.int_in(d["garnish_bps"], 0, 10000)
        purchase = u.int_in(d["purchase_cents"], 0, 10 ** 15)
        if opening is None or dep is None or bps is None or purchase is None:
            return u.inv(tid, "value")
        garn = u.div_he(dep * bps, 10000)
        net = dep - garn
        avail = opening + net
        if purchase > avail:
            return u.inv(tid, "insufficient")
        return {
            "task_id": tid, "status": "valid", "opening_cents": opening,
            "deposit_cents": dep, "garnish_cents": garn,
            "net_deposit_cents": net, "available_cents": avail,
            "purchase_cents": purchase, "closing_cents": avail - purchase,
        }

    def fn_check_ite(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        keys = ("units", "rate_am_milli", "rate_pm_milli", "passby_bps", "internal_bps")
        missing = []
        for k in keys:
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        units = u.int_in(d["units"], 0, 10 ** 9)
        ram = u.int_in(d["rate_am_milli"], 0, 10 ** 9)
        rpm = u.int_in(d["rate_pm_milli"], 0, 10 ** 9)
        pb = u.int_in(d["passby_bps"], 0, 10000)
        ic = u.int_in(d["internal_bps"], 0, 10000)
        if units is None or ram is None or rpm is None or pb is None or ic is None:
            return u.inv(tid, "value")
        gam = u.div_he(units * ram, 1000)
        gpm = u.div_he(units * rpm, 1000)
        use_pb = min(pb, 1000)
        use_ic = min(ic, 2000)
        total_cut = min(use_pb + use_ic, 10000)
        nam = u.div_he(gam * (10000 - total_cut), 10000)
        npm = u.div_he(gpm * (10000 - total_cut), 10000)
        return {
            "task_id": tid, "status": "valid", "units": units,
            "gross_am": gam, "gross_pm": gpm,
            "passby_applied_bps": use_pb, "internal_applied_bps": use_ic,
            "net_am": nam, "net_pm": npm,
            "tia_required": nam >= 100 or npm >= 100,
        }

    def fn_check_jury(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        missing = []
        if d.get("mileage_cents_per_mile") is None:
            missing.append("mileage_cents_per_mile")
        csv_present = d.get("jurors_csv") is not None
        json_present = d.get("jurors") is not None
        if not csv_present and not json_present:
            missing.append("jurors_csv")
        if missing:
            return u.need(tid, missing)
        rate = u.int_in(d["mileage_cents_per_mile"], 0, 1000)
        if rate is None:
            return u.inv(tid, "value")
        rows_data = []
        if csv_present:
            text = d["jurors_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "csv")
            table = u.parse_csv(text, ("juror_id", "day", "waived", "miles"), max_rows=50)
            if table is None or len(table) < 1 or len(table) > 50:
                return u.inv(tid, "csv")
            for row in table:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "csv")
                jid = u.str_id(row[0], 80)
                day = u.csv_int(row[1], 1, 60)
                waived = u.csv_bool(row[2])
                miles = u.csv_int(row[3], 0, 100000)
                if jid is None or day is None or waived is None or miles is None:
                    return u.inv(tid, "csv")
                rows_data.append((day, waived, miles))
        else:
            items = d["jurors"]
            if not isinstance(items, list) or len(items) < 1 or len(items) > 50:
                return u.inv(tid, "jurors")
            for item in items:
                if not isinstance(item, dict):
                    return u.inv(tid, "jurors")
                for k in ("juror_id", "day", "waived", "miles"):
                    if k not in item:
                        return u.inv(tid, "jurors")
                jid = u.str_id(item["juror_id"], 80)
                day = u.int_in(item["day"], 1, 60)
                waived = item["waived"]
                miles = u.int_in(item["miles"], 0, 100000)
                if jid is None or day is None or miles is None or type(waived) is not bool:
                    return u.inv(tid, "jurors")
                rows_data.append((day, waived, miles))
        wc = 0
        pc = 0
        stip = 0
        mile = 0
        for day, waived, miles in rows_data:
            mile += miles * rate
            if waived:
                wc += 1
            else:
                pc += 1
                stip += 2500 if day == 1 else 5000
        return {
            "task_id": tid, "status": "valid", "juror_count": len(rows_data),
            "waived_count": wc, "paid_count": pc,
            "stipend_total_cents": stip,
            "mileage_total_cents": mile,
            "check_total_cents": stip + mile,
        }

    CHECK_FNS = {
        "gov-pub-icap-central-chargeback": fn_check_icap,
        "gov-pub-initiative-sample-verify": fn_check_initiative,
        "gov-pub-inmate-commissary-trust": fn_check_inmate,
        "gov-pub-ite-traffic-trip-gen": fn_check_ite,
        "gov-pub-jury-pool-stipend-tieout": fn_check_jury,
    }
    return CHECK_FNS


def _init_b2():
    def check_rule144(tid, d, u):
        total_vol = 0
        if "volume_csv" in d:
            parsed = u.parse_csv(d.get("volume_csv"), ("week", "volume"), 4)
            if parsed is None or len(parsed) != 4:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                w = u.str_id(row[0], 12)
                num = u.csv_int(row[1], 0, 10**12)
                if w is None or num is None:
                    return u.inv(tid, "bad_csv")
                total_vol += num
        else:
            arr = d.get("weekly_volumes")
            if type(arr) is not list or len(arr) != 4:
                return u.inv(tid, "bad_inputs")
            for item in arr:
                num = u.int_in(item, 0, 10**12)
                if num is None:
                    return u.inv(tid, "bad_inputs")
                total_vol += num
        shares = u.int_in(d.get("outstanding_shares"), 1, 10**12)
        sell = u.int_in(d.get("proposed_shares"), 0, 10**12)
        sold = u.int_in(d.get("prior_3mo_sales"), 0, 10**12)
        if shares is None or sell is None or sold is None:
            return u.inv(tid, "bad_inputs")
        pct_cap = u.div_he(shares, 100)
        avg_cap = u.div_he(total_vol, 4)
        limit = pct_cap if pct_cap >= avg_cap else avg_cap
        left = limit - sold
        return {"task_id": tid, "status": "valid", "one_pct_cap": pct_cap, "adtv_cap": avg_cap,
                "base_cap": limit, "prior_3mo_sales": sold, "available_shares": left,
                "proposed_shares": sell, "compliant": sell <= left}

    def check_formd(tid, d, u):
        from datetime import timedelta
        sale_day = u.parse_date(d.get("first_sale_date"))
        if sale_day is None:
            return u.inv(tid, "bad_inputs")
        entries = []
        if "investors_csv" in d:
            parsed = u.parse_csv(d.get("investors_csv"), ("state", "accredited", "amount_cents"), 50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                code = row[0]
                if len(code) != 2 or any(not ("A" <= c <= "Z") for c in code):
                    return u.inv(tid, "bad_csv")
                ok = u.csv_bool(row[1])
                cents = u.csv_int(row[2], 0, 10**13)
                if ok is None or cents is None:
                    return u.inv(tid, "bad_csv")
                entries.append((code, ok, cents))
        else:
            arr = d.get("investors")
            if type(arr) is not list or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_inputs")
            for obj in arr:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_inputs")
                code = u.str_id(obj.get("state"), 2)
                ok = obj.get("accredited")
                cents = u.int_in(obj.get("amount_cents"), 0, 10**13)
                if code is None or len(code) != 2 or any(not ("A" <= c <= "Z") for c in code) or type(ok) is not bool or cents is None:
                    return u.inv(tid, "bad_inputs")
                entries.append((code, ok, cents))
        by_state = {}
        for code, ok, cents in entries:
            agg = by_state.get(code, [0, 0, 0, 0])
            if ok:
                agg[0] = agg[0] + 1
                agg[2] = agg[2] + cents
            else:
                agg[1] = agg[1] + 1
                agg[3] = agg[3] + cents
            by_state[code] = agg
        groups = []
        for code in sorted(by_state.keys()):
            agg = by_state[code]
            groups.append({"state": code, "accredited_count": agg[0], "non_accredited_count": agg[1],
                           "accredited_cents": agg[2], "non_accredited_cents": agg[3]})
        try:
            one_year = sale_day.replace(year=sale_day.year + 1)
        except ValueError:
            one_year = sale_day.replace(year=sale_day.year + 1, day=28)
        return {"task_id": tid, "status": "valid", "first_sale_date": sale_day.isoformat(),
                "state_groups": groups, "initial_notice_due": (sale_day + timedelta(days=15)).isoformat(),
                "annual_amendment_due": (one_year + timedelta(days=15)).isoformat()}

    def check_cmrt(tid, d, u):
        if "cmrt_csv" in d:
            parsed = u.parse_csv(d.get("cmrt_csv"), ("supplier", "metal", "smelter_id", "origin"), 50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            errcode = "bad_csv"
            entries = [(row[0], row[1], row[2], row[3]) for row in parsed]
        else:
            arr = d.get("cmrt_rows")
            if type(arr) is not list or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_inputs")
            errcode = "bad_inputs"
            entries = []
            for obj in arr:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_inputs")
                vals = []
                for key in ("supplier", "metal", "smelter_id", "origin"):
                    if key not in obj:
                        return u.inv(tid, "bad_inputs")
                    vals.append(obj[key])
                entries.append(tuple(vals))
        supp_set = set()
        counts = {"Tin": 0, "Tantalum": 0, "Tungsten": 0, "Gold": 0}
        bad = set()
        miss = 0
        for supplier, metal, smelter, origin in entries:
            sname = u.str_id(supplier, 80)
            if sname is None:
                return u.inv(tid, errcode)
            if type(metal) is not str or metal not in counts:
                return u.inv(tid, "bad_metal")
            sid = u.str_id(smelter, 80)
            if sid is None:
                return u.inv(tid, errcode)
            if type(origin) is not str:
                return u.inv(tid, errcode)
            if origin != "" and (len(origin) != 2 or any(not ("A" <= c <= "Z") for c in origin)):
                return u.inv(tid, "bad_origin")
            if not (len(sid) == 9 and sid[:3] == "CID" and all("0" <= c <= "9" for c in sid[3:])):
                bad.add(sid)
            if origin == "":
                miss += 1
            supp_set.add(sname)
            counts[metal] += 1
        return {"task_id": tid, "status": "valid", "total_rows": len(entries),
                "suppliers": sorted(supp_set), "metal_counts": counts,
                "invalid_smelter_ids": sorted(bad), "smelter_ids_valid": len(bad) == 0,
                "missing_origin_count": miss, "origins_complete": miss == 0}

    def check_rega(tid, d, u):
        tier = u.int_in(d.get("tier"), 1, 2)
        when = u.parse_date(d.get("offering_date"))
        if tier is None or when is None:
            return u.inv(tid, "bad_inputs")
        if "sales_csv" in d:
            parsed = u.parse_csv(d.get("sales_csv"), ("sale_date", "amount_cents", "holder_amount_cents", "na_income_cents", "na_investment_cents"), 50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            entries = []
            for row in parsed:
                sd = u.parse_date(row[0])
                am = u.csv_int(row[1], 0, 10**12)
                hd = u.csv_int(row[2], 0, 10**12)
                inc = u.csv_int(row[3], 0, 10**12)
                inv = u.csv_int(row[4], 0, 10**12)
                if sd is None or am is None or hd is None or inc is None or inv is None:
                    return u.inv(tid, "bad_csv")
                entries.append((sd, am, hd, inc, inv))
        else:
            arr = d.get("sales")
            if type(arr) is not list or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_inputs")
            entries = []
            for obj in arr:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_inputs")
                sd = u.parse_date(obj.get("sale_date"))
                am = u.int_in(obj.get("amount_cents"), 0, 10**12)
                hd = u.int_in(obj.get("holder_amount_cents"), 0, 10**12)
                inc = u.int_in(obj.get("na_income_cents"), 0, 10**12)
                inv = u.int_in(obj.get("na_investment_cents"), 0, 10**12)
                if sd is None or am is None or hd is None or inc is None or inv is None:
                    return u.inv(tid, "bad_inputs")
                entries.append((sd, am, hd, inc, inv))
        sales_sum = 0
        holder_sum = 0
        na_ok = True
        for sd, am, hd, inc, inv in entries:
            age = (when - sd).days
            if 0 <= age <= 365:
                sales_sum += am
                holder_sum += hd
            if inv > u.div_he(inc, 10):
                na_ok = False
        ceiling = 2000000000 if tier == 1 else 7500000000
        total = sales_sum + holder_sum
        cap_ok = total <= ceiling
        return {"task_id": tid, "status": "valid", "tier": tier, "rolling_12mo_sales_cents": sales_sum,
                "selling_securityholder_cents": holder_sum, "total_cents": total, "ceiling_cents": ceiling,
                "tier_cap_ok": cap_ok, "na_income_cap_ok": na_ok, "compliant": cap_ok and na_ok}

    def check_sf425(tid, d, u):
        rep_cash = u.int_in(d.get("reported_cash_cents"), -10**15, 10**15)
        rep_out = u.int_in(d.get("reported_outlays_cents"), 0, 10**15)
        if rep_cash is None or rep_out is None:
            return u.inv(tid, "bad_inputs")
        if "ledger_csv" in d:
            parsed = u.parse_csv(d.get("ledger_csv"), ("line", "receipts_cents", "disbursements_cents", "federal_share_cents", "recipient_share_cents"), 15)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            entries = []
            for row in parsed:
                rc = u.csv_int(row[1], 0, 10**15)
                dc = u.csv_int(row[2], 0, 10**15)
                fc = u.csv_int(row[3], 0, 10**15)
                pc = u.csv_int(row[4], 0, 10**15)
                if rc is None or dc is None or fc is None or pc is None:
                    return u.inv(tid, "bad_csv")
                entries.append((row[0], rc, dc, fc, pc))
        else:
            arr = d.get("ledger")
            if type(arr) is not list or len(arr) == 0 or len(arr) > 15:
                return u.inv(tid, "bad_inputs")
            entries = []
            for obj in arr:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_inputs")
                rc = u.int_in(obj.get("receipts_cents"), 0, 10**15)
                dc = u.int_in(obj.get("disbursements_cents"), 0, 10**15)
                fc = u.int_in(obj.get("federal_share_cents"), 0, 10**15)
                pc = u.int_in(obj.get("recipient_share_cents"), 0, 10**15)
                if rc is None or dc is None or fc is None or pc is None:
                    return u.inv(tid, "bad_inputs")
                entries.append((obj.get("line"), rc, dc, fc, pc))
        seen_lines = set()
        tr = td = tf = tp = 0
        for ln, rc, dc, fc, pc in entries:
            if type(ln) is not str or len(ln) != 3 or ln[:2] != "10" or not ("a" <= ln[2] <= "o"):
                return u.inv(tid, "bad_line")
            if ln in seen_lines:
                return u.inv(tid, "bad_line")
            seen_lines.add(ln)
            tr += rc
            td += dc
            tf += fc
            tp += pc
        cash = tr - td
        outlays = tf + tp
        cash_ok = cash == rep_cash
        out_ok = outlays == rep_out
        return {"task_id": tid, "status": "valid", "line_count": len(entries),
                "cash_receipts_cents": tr, "cash_disbursements_cents": td,
                "computed_cash_cents": cash, "reported_cash_cents": rep_cash,
                "cash_tieout": cash_ok, "federal_share_cents": tf,
                "recipient_share_cents": tp, "computed_outlays_cents": outlays,
                "reported_outlays_cents": rep_out, "outlays_tieout": out_ok,
                "reconciled": cash_ok and out_ok}

    CHECK_FNS = {
        "leg-sec-form-144-volume-cap": check_rule144,
        "leg-sec-form-d-blue-sky-amend": check_formd,
        "leg-sec-form-sd-cmrt-rollup": check_cmrt,
        "leg-sec-reg-a-tier-cap-audit": check_rega,
        "leg-sf425-federal-cash-tieout": check_sf425,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_title_commitment(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        v = d.get("commitment_text")
        if v is None or (isinstance(v, str) and not v.strip()):
            return u.need(tid, ["commitment_text"])
        if not isinstance(v, str) or len(v) > 20000:
            return u.inv(tid, "bad_value")
        raw_parts = re.split(r"[;\r\n]+", v)
        liens = []
        taxes = []
        corps = []
        easements = []
        seen = 0
        for raw in raw_parts:
            seg = raw.strip()
            if seg == "":
                continue
            seen += 1
            m = re.match(r"^(LIEN|TAX|CORP|EASEMENT)\s*:\s*(.+)$", seg, re.I)
            if m is None:
                return u.inv(tid, "bad_value")
            kind = m.group(1).upper()
            rest = m.group(2).strip()
            bm = re.search(r"book\s+(\d{1,9})\s+page\s+(\d{1,9})", rest, re.I)
            book = None
            page = None
            desc = rest
            if bm is not None:
                book = int(bm.group(1))
                page = int(bm.group(2))
                if book < 1 or page < 1:
                    return u.inv(tid, "bad_value")
                desc = (rest[:bm.start()] + rest[bm.end():]).strip(" ()")
            if desc == "":
                return u.inv(tid, "bad_value")
            rec = {"desc": desc, "book": book, "page": page}
            if kind == "LIEN":
                liens.append(rec)
            elif kind == "TAX":
                taxes.append(rec)
            elif kind == "CORP":
                corps.append(rec)
            else:
                if book is None or page is None:
                    return u.inv(tid, "bad_value")
                easements.append(rec)
        if seen == 0:
            return u.inv(tid, "bad_value")
        total = len(liens) + len(taxes) + len(corps) + len(easements)
        return {
            "task_id": tid,
            "status": "valid",
            "unreleased_liens": liens,
            "tax_items": taxes,
            "corporate_authority_docs": corps,
            "easements": easements,
            "total_items": total,
        }

    def fn_check_title_simultaneous(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("purchase_price_cents", "loan_amount_cents", "simultaneous_discount_pct", "endorsement_fee_cents", "rate_card")
        missing = []
        for k in keys:
            if k not in d:
                missing.append(k)
            else:
                x = d.get(k)
                if x is None or (isinstance(x, str) and x.strip() == ""):
                    missing.append(k)
        if missing:
            return u.need(tid, missing)
        pp = u.int_in(d.get("purchase_price_cents"), 0, 100000000000000)
        la = u.int_in(d.get("loan_amount_cents"), 0, 100000000000000)
        disc = u.int_in(d.get("simultaneous_discount_pct"), 0, 100)
        end = u.int_in(d.get("endorsement_fee_cents"), 0, 100000000000000)
        card = d.get("rate_card")
        if not (isinstance(card, str) and len(card) <= 500):
            return u.inv(tid, "bad_value")
        if pp is None or la is None or disc is None or end is None or la > pp:
            return u.inv(tid, "bad_value")
        bands = []
        prev = 0
        entries = card.split(";")
        for idx in range(len(entries)):
            parts = entries[idx].strip().split(":")
            if len(parts) != 2:
                return u.inv(tid, "bad_value")
            left = parts[0].strip()
            right = parts[1].strip()
            if len(right) == 0 or len(right) > 6 or not (right.isascii() and right.isdigit()):
                return u.inv(tid, "bad_value")
            r = int(right)
            if r < 0 or r > 100000:
                return u.inv(tid, "bad_value")
            if left == "*":
                if idx != len(entries) - 1:
                    return u.inv(tid, "bad_value")
                bands.append((None, r))
            else:
                if len(left) == 0 or len(left) > 15 or not (left.isascii() and left.isdigit()):
                    return u.inv(tid, "bad_value")
                lim = int(left)
                if lim <= prev:
                    return u.inv(tid, "bad_value")
                prev = lim
                bands.append((lim, r))
        if len(bands) == 0 or bands[-1][0] is not None:
            return u.inv(tid, "bad_value")

        def premium(amount):
            left = amount
            low = 0
            total_num = 0
            for hi, r in bands:
                if hi is None:
                    total_num += left * r
                    left = 0
                    break
                width = hi - low
                take = left if left < width else width
                total_num += take * r
                left -= take
                low = hi
                if left == 0:
                    break
            return u.div_he(total_num, 100000)

        owner = premium(pp)
        full = premium(la)
        discount = u.div_he(full * disc, 100)
        sim = full - discount
        total = owner + sim + end
        return {
            "task_id": tid,
            "status": "valid",
            "owner_policy_cents": owner,
            "lender_policy_full_cents": full,
            "simultaneous_discount_cents": discount,
            "lender_policy_simultaneous_cents": sim,
            "endorsement_fee_cents": end,
            "total_title_fee_cents": total,
        }

    def fn_check_transfer_tax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("consideration", "mortgage", "st_rate", "co_rate", "mtg_rate", "mansion", "rec_page", "pages", "check")
        missing = []
        for k in keys:
            if k not in d:
                missing.append(k)
            else:
                x = d.get(k)
                if x is None or (isinstance(x, str) and x.strip() == ""):
                    missing.append(k)
        if missing:
            return u.need(tid, missing)
        cons = u.int_in(d.get("consideration"), 0, 100000000000000)
        mort = u.int_in(d.get("mortgage"), 0, 100000000000000)
        st = u.int_in(d.get("st_rate"), 0, 100000)
        co = u.int_in(d.get("co_rate"), 0, 100000)
        mtg = u.int_in(d.get("mtg_rate"), 0, 100000)
        recp = u.int_in(d.get("rec_page"), 0, 100000)
        pages = u.int_in(d.get("pages"), 1, 1000000)
        check = u.int_in(d.get("check"), 0, 1000000000000)
        tiers_s = d.get("mansion")
        if not isinstance(tiers_s, str) or len(tiers_s) > 500:
            return u.inv(tid, "bad_value")
        if cons is None or mort is None or st is None or co is None or mtg is None or recp is None or pages is None or check is None:
            return u.inv(tid, "bad_value")
        bands = []
        prev = 0
        entries = tiers_s.split(";")
        for idx in range(len(entries)):
            parts = entries[idx].strip().split(":")
            if len(parts) != 2:
                return u.inv(tid, "bad_value")
            left = parts[0].strip()
            right = parts[1].strip()
            if len(right) == 0 or len(right) > 6 or not (right.isascii() and right.isdigit()):
                return u.inv(tid, "bad_value")
            r = int(right)
            if r < 0 or r > 100000:
                return u.inv(tid, "bad_value")
            if left == "*":
                if idx != len(entries) - 1:
                    return u.inv(tid, "bad_value")
                bands.append((None, r))
            else:
                if len(left) == 0 or len(left) > 15 or not (left.isascii() and left.isdigit()):
                    return u.inv(tid, "bad_value")
                lim = int(left)
                if lim <= prev:
                    return u.inv(tid, "bad_value")
                prev = lim
                bands.append((lim, r))
        if len(bands) == 0 or bands[-1][0] is not None:
            return u.inv(tid, "bad_value")

        def tier_fee(amount):
            left = amount
            low = 0
            total_num = 0
            for hi, r in bands:
                if hi is None:
                    total_num += left * r
                    left = 0
                    break
                width = hi - low
                take = left if left < width else width
                total_num += take * r
                left -= take
                low = hi
                if left == 0:
                    break
            return u.div_he(total_num, 100000)

        state_fee = u.div_he(cons * st, 100000)
        county_fee = u.div_he(cons * co, 100000)
        mansion_cents = tier_fee(cons)
        mortgage_cents = u.div_he(mort * mtg, 100000)
        rec_cents = recp * pages
        total = state_fee + county_fee + mansion_cents + mortgage_cents + rec_cents
        return {
            "task_id": tid,
            "status": "valid",
            "state_deed_fee_cents": state_fee,
            "county_deed_fee_cents": county_fee,
            "mansion_tax_cents": mansion_cents,
            "mortgage_tax_cents": mortgage_cents,
            "recording_fee_cents": rec_cents,
            "total_fee_cents": total,
            "check_cents": check,
            "check_matches": total == check,
            "difference_cents": total - check,
        }

    def fn_check_trid_tolerance(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("le_zero", "cd_zero", "le_ten", "cd_ten", "le_unlim", "cd_unlim")
        missing = []
        for k in keys:
            if k not in d:
                missing.append(k)
            else:
                x = d.get(k)
                if x is None or (isinstance(x, str) and x.strip() == ""):
                    missing.append(k)
        if missing:
            return u.need(tid, missing)
        le_zero = u.int_in(d.get("le_zero"), 0, 100000000000000)
        cd_zero = u.int_in(d.get("cd_zero"), 0, 100000000000000)
        le_ten = u.int_in(d.get("le_ten"), 0, 100000000000000)
        cd_ten = u.int_in(d.get("cd_ten"), 0, 100000000000000)
        le_unlim = u.int_in(d.get("le_unlim"), 0, 100000000000000)
        cd_unlim = u.int_in(d.get("cd_unlim"), 0, 100000000000000)
        if le_zero is None or cd_zero is None or le_ten is None or cd_ten is None or le_unlim is None or cd_unlim is None:
            return u.inv(tid, "bad_value")
        zero_cure = 0
        if cd_zero > le_zero:
            zero_cure = cd_zero - le_zero
        ten_limit = le_ten + u.div_he(le_ten * 10, 100)
        ten_breach = 0
        if cd_ten > ten_limit:
            ten_breach = cd_ten - ten_limit
        ten_inc = 0
        if cd_ten > le_ten:
            ten_inc = cd_ten - le_ten
        unlim_inc = 0
        if cd_unlim > le_unlim:
            unlim_inc = cd_unlim - le_unlim
        total = zero_cure + ten_breach
        return {
            "task_id": tid,
            "status": "valid",
            "zero_tolerance_cure_cents": zero_cure,
            "ten_pct_limit_cents": ten_limit,
            "ten_pct_breach_cents": ten_breach,
            "ten_pct_increase_cents": ten_inc,
            "unlimited_increase_cents": unlim_inc,
            "total_cure_cents": total,
            "cure_required": total > 0,
        }

    def fn_check_trust_reconcile(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("bank", "od_checks", "transit", "gl", "owner", "tenant")
        missing = []
        for k in keys:
            if k not in d:
                missing.append(k)
            else:
                x = d.get(k)
                if x is None or (isinstance(x, str) and x.strip() == ""):
                    missing.append(k)
        if missing:
            return u.need(tid, missing)
        bank = u.int_in(d.get("bank"), 0, 100000000000000)
        ods = u.int_in(d.get("od_checks"), 0, 100000000000000)
        transit = u.int_in(d.get("transit"), 0, 100000000000000)
        gl = u.int_in(d.get("gl"), 0, 100000000000000)
        owner = u.int_in(d.get("owner"), 0, 100000000000000)
        tenant = u.int_in(d.get("tenant"), 0, 100000000000000)
        if bank is None or ods is None or transit is None or gl is None or owner is None or tenant is None:
            return u.inv(tid, "bad_value")
        adjusted = bank - ods + transit
        sub = owner + tenant
        diff = gl - adjusted
        shortfall = 0
        for x in (adjusted, gl):
            if sub > x:
                dlt = sub - x
                if dlt > shortfall:
                    shortfall = dlt
        commingling = 0
        for x in (adjusted, gl):
            if x > sub:
                dlt = x - sub
                if dlt > commingling:
                    commingling = dlt
        return {
            "task_id": tid,
            "status": "valid",
            "adjusted_bank_cents": adjusted,
            "trust_subledger_total_cents": sub,
            "gl_cash_cents": gl,
            "bank_gl_difference_cents": diff,
            "shortfall_cents": shortfall,
            "commingling_cents": commingling,
            "reconciled": adjusted == gl and gl == sub,
        }

    CHECK_FNS = {
        "gov-re-title-commitment-sched-b": fn_check_title_commitment,
        "gov-re-title-simultaneous-issue": fn_check_title_simultaneous,
        "gov-re-transfer-tax-recording": fn_check_transfer_tax,
        "gov-re-trid-le-cd-tolerance": fn_check_trid_tolerance,
        "gov-re-trust-3way-reconcile": fn_check_trust_reconcile,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Mobile food-vendor permit packet to commissary, health-score & UL-300 gate": "gov-pub-foodtruck-health-fire-qa",
  "Municipal fixed-asset & infrastructure CSV to GASB 34 depreciation & tag tie": "gov-pub-gasb34-asset-deprec-tie",
  "Government employee travel voucher + GSA CONUS table to compliant reimbursement": "gov-pub-gov-travel-gsa-voucher",
  "Grading permit earthwork cut/fill cubic yards + truck cap to haul-route bond": "gov-pub-grading-cutfill-haul-qa",
  "Floor-plan room areas & IBC occupancy uses to max posted occupant-load table": "gov-pub-ibc-occupancy-load-calc",
  "City IT/HR/Finance central-service cost pool + metrics to ICAP department split": "gov-pub-icap-central-chargeback",
  "Ballot-initiative random-sample verification CSV to projected valid % & margin": "gov-pub-initiative-sample-verify",
  "Detention commissary orders, deposits & court-garnishments to inmate trust tie": "gov-pub-inmate-commissary-trust",
  "Proposed site land-use sqft/units + ITE trip rates to AM/PM peak trip table": "gov-pub-ite-traffic-trip-gen",
  "Jury-service attendance & round-trip miles CSV to juror per-diem & mileage pay": "gov-pub-jury-pool-stipend-tieout",
  "Title commitment Schedule B-I & B-II text to requirement & exception checklist JSON": "gov-re-title-commitment-sched-b",
  "Purchase price, loan amount & rate card to owner/lender simultaneous title fee": "gov-re-title-simultaneous-issue",
  "Deed consideration, mortgage amount & county fee table to transfer/recording fees": "gov-re-transfer-tax-recording",
  "Loan Estimate vs Closing Disclosure fee lines to TRID 0%/10% tolerance cure audit": "gov-re-trid-le-cd-tolerance",
  "Property management trust bank statement, book GL & tenant deposit ledger 3-way tie": "gov-re-trust-3way-reconcile",
  "Affiliate proposed Rule 144 share sale + 4-week volume CSV to 1%/ADTV cap": "leg-sec-form-144-volume-cap",
  "Venture round closing investors CSV by state to Form D annual & Blue Sky": "leg-sec-form-d-blue-sky-amend",
  "Supplier Conflict Minerals CMRT CSVs to SEC Form SD 3TG smelter parity": "leg-sec-form-sd-cmrt-rollup",
  "SEC Regulation A Form 1-A/1-K offering CSV to Tier 1 $20M / Tier 2 $75M": "leg-sec-reg-a-tier-cap-audit",
  "Grant general-ledger cash & obligation CSV to Form SF-425 line tie-out": "leg-sf425-federal-cash-tieout"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
