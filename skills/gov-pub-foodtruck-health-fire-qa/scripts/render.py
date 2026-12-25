#!/usr/bin/env python3
"""Deterministic renderer for gov-pub-foodtruck-health-fire-qa."""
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
    def fn_render_foodtruck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("as_of", "commissary_exp", "food_manager_exp", "propane_check_exp", "hood_cert_exp", "hood_rating")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        a = u.parse_date(d["as_of"])
        c = u.parse_date(d["commissary_exp"])
        f = u.parse_date(d["food_manager_exp"])
        p = u.parse_date(d["propane_check_exp"])
        h = u.parse_date(d["hood_cert_exp"])
        if a is None or c is None or f is None or p is None or h is None:
            return u.inv(tid, "bad_date")
        hr = u.str_id(d["hood_rating"], 20)
        if hr not in ("UL-300", "other"):
            return u.inv(tid, "bad_enum")
        c_ok = c >= a
        f_ok = f >= a
        p_ok = p >= a
        h_ok = h >= a
        hood_ok = hr == "UL-300"
        expired = 0
        if not c_ok:
            expired += 1
        if not f_ok:
            expired += 1
        if not p_ok:
            expired += 1
        if not h_ok:
            expired += 1
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": c_ok and f_ok and p_ok and h_ok and hood_ok,
            "hood_ok": hood_ok,
            "commissary_ok": c_ok,
            "food_manager_ok": f_ok,
            "propane_ok": p_ok,
            "hood_cert_ok": h_ok,
            "expired_count": expired,
        }

    def fn_render_gasb34(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("year", "tags")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        has_json = "assets" in d and d["assets"] is not None
        has_csv = "assets_csv" in d and d["assets_csv"] is not None
        if not has_json and not has_csv:
            return u.need(tid, ["assets"])
        year = u.int_in(d["year"], 1990, 2100)
        if year is None:
            return u.inv(tid, "bad_int")
        tags = d["tags"]
        if not isinstance(tags, list) or len(tags) > 100:
            return u.inv(tid, "bad_tags")
        scan = set()
        for t in tags:
            sid = u.str_id(t, 40)
            if sid is None:
                return u.inv(tid, "bad_tags")
            scan.add(sid)
        classes = ("land", "cip", "equip", "bldg", "veh")
        pending = []
        if has_json:
            arr = d["assets"]
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
                return u.inv(tid, "bad_asset")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_asset")
                tag = u.str_id(it.get("tag"), 40)
                cls = u.str_id(it.get("cls"), 10)
                cost = u.int_in(it.get("cost"), 0, 10**12)
                salv = u.int_in(it.get("salv"), 0, 10**12)
                life = u.int_in(it.get("life"), 1, 100)
                active = it.get("active")
                if tag is None or cls not in classes or cost is None or salv is None or life is None or not isinstance(active, bool):
                    return u.inv(tid, "bad_asset")
                if salv > cost:
                    return u.inv(tid, "bad_asset")
                pending.append((tag, cls, cost, salv, life, active))
        else:
            raw = d["assets_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("tag", "cls", "cost", "salv", "life", "active"), max_rows=50)
            if not rows:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 6:
                    return u.inv(tid, "bad_csv")
                if not isinstance(row[0], str) or not isinstance(row[1], str) or not isinstance(row[5], str):
                    return u.inv(tid, "bad_csv")
                tag = u.str_id(row[0].strip(), 40)
                cls = u.str_id(row[1].strip(), 10)
                cost = u.csv_int(row[2], 0, 10**12)
                salv = u.csv_int(row[3], 0, 10**12)
                life = u.csv_int(row[4], 1, 100)
                active = u.csv_bool(row[5].strip())
                if tag is None or cls not in classes or cost is None or salv is None or life is None or active is None:
                    return u.inv(tid, "bad_csv")
                if salv > cost:
                    return u.inv(tid, "bad_csv")
                pending.append((tag, cls, cost, salv, life, active))
        total_annual = 0
        total_nbv = 0
        nbv_ok = True
        asset_tags = set()
        for tag, cls, cost, salv, life, active in pending:
            if tag in asset_tags:
                return u.inv(tid, "bad_asset" if has_json else "bad_csv")
            asset_tags.add(tag)
            if cls in ("land", "cip") or not active:
                annual = 0
                nbv = cost
            else:
                annual = u.div_he(cost - salv, life)
                nbv = cost - annual
                if nbv < salv:
                    nbv_ok = False
            total_annual += annual
            total_nbv += nbv
        missing = len(asset_tags - scan)
        extra = len(scan - asset_tags)
        tags_ok = missing == 0 and extra == 0
        return {
            "task_id": tid,
            "status": "valid",
            "total_annual_dep_cents": total_annual,
            "total_nbv_cents": total_nbv,
            "missing_tag_count": missing,
            "extra_tag_count": extra,
            "tags_ok": tags_ok,
            "nbv_ok": nbv_ok,
            "compliant": tags_ok and nbv_ok,
        }

    def fn_render_gsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("days", "nights", "lodge_rate", "lodge_cap", "mie_rate", "meals_b", "meals_l", "meals_d")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        days = u.int_in(d["days"], 1, 60)
        nights = u.int_in(d["nights"], 0, 60)
        lrate = u.int_in(d["lodge_rate"], 0, 10**7)
        lcap = u.int_in(d["lodge_cap"], 0, 10**7)
        mie = u.int_in(d["mie_rate"], 0, 10**5)
        mb = u.int_in(d["meals_b"], 0, 60)
        ml = u.int_in(d["meals_l"], 0, 60)
        md = u.int_in(d["meals_d"], 0, 60)
        if days is None or nights is None or lrate is None or lcap is None or mie is None or mb is None or ml is None or md is None:
            return u.inv(tid, "bad_int")
        if mb > days or ml > days or md > days:
            return u.inv(tid, "bad_meals")
        lodging = (lrate if lrate < lcap else lcap) * nights
        day75 = u.div_he(mie * 3, 4)
        if days == 1:
            base = day75
        else:
            base = 2 * day75 + (days - 2) * mie
        ded = mb * u.div_he(mie * 20, 100) + ml * u.div_he(mie * 30, 100) + md * u.div_he(mie * 35, 100)
        allowed = base - ded
        capped = False
        if allowed < 0:
            allowed = 0
            capped = True
        return {
            "task_id": tid,
            "status": "valid",
            "lodging_allowed_cents": lodging,
            "mie_allowed_cents": allowed,
            "total_reimbursement_cents": lodging + allowed,
            "lodging_capped": lrate > lcap,
            "meal_deduction_capped": capped,
        }

    def fn_render_cutfill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cut", "fill", "swell", "cap", "rate", "min_bond")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cut = u.int_in(d["cut"], 0, 10**6)
        fill = u.int_in(d["fill"], 0, 10**6)
        swell = u.int_in(d["swell"], 0, 100)
        cap = u.int_in(d["cap"], 1, 100)
        rate = u.int_in(d["rate"], 0, 10**6)
        min_bond = u.int_in(d["min_bond"], 0, 10**9)
        if cut is None or fill is None or swell is None or cap is None or rate is None or min_bond is None:
            return u.inv(tid, "bad_int")
        net = u.div_he(cut * (100 + swell), 100) - fill
        ab = -net if net < 0 else net
        loads = (ab + cap - 1) // cap if ab else 0
        bond = ab * rate
        if bond < min_bond:
            bond = min_bond
        return {
            "task_id": tid,
            "status": "valid",
            "net_export_cy": net,
            "is_export": net >= 0,
            "truckloads": loads,
            "bond_cents": bond,
        }

    def fn_render_ibc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("rooms", "egress", "width")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rooms = d["rooms"]
        if not isinstance(rooms, list) or len(rooms) < 1 or len(rooms) > 50:
            return u.inv(tid, "bad_room")
        total = 0
        for rm in rooms:
            if not isinstance(rm, dict):
                return u.inv(tid, "bad_room")
            area = u.int_in(rm.get("area"), 1, 1000000)
            factor = u.int_in(rm.get("factor"), 1, 1000)
            if area is None or factor is None or factor not in (7, 15, 50, 100):
                return u.inv(tid, "bad_room")
            total += (area + factor - 1) // factor
        egress = u.str_id(d["egress"], 10)
        if egress not in ("stair", "level"):
            return u.inv(tid, "bad_enum")
        width = u.int_in(d["width"], 0, 1000000)
        if width is None:
            return u.inv(tid, "bad_int")
        per = 20 if egress == "stair" else 15
        required = total * per
        return {
            "task_id": tid,
            "status": "valid",
            "total_occupant_load": total,
            "required_egress_width_hundredths_in": required,
            "egress_ok": width >= required,
        }

    RENDER_FNS = {
        "gov-pub-foodtruck-health-fire-qa": fn_render_foodtruck,
        "gov-pub-gasb34-asset-deprec-tie": fn_render_gasb34,
        "gov-pub-gov-travel-gsa-voucher": fn_render_gsa,
        "gov-pub-grading-cutfill-haul-qa": fn_render_cutfill,
        "gov-pub-ibc-occupancy-load-calc": fn_render_ibc,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_icap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        need_fields = (
            "pool_cents", "enterprise_headcount", "enterprise_pcs", "enterprise_ap",
            "grant_headcount", "grant_pcs", "grant_ap",
        )
        miss = [f for f in need_fields if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        pool = u.int_in(d["pool_cents"], 0, 10 ** 15)
        eh = u.int_in(d["enterprise_headcount"], 0, 10 ** 9)
        ep = u.int_in(d["enterprise_pcs"], 0, 10 ** 9)
        ea = u.int_in(d["enterprise_ap"], 0, 10 ** 9)
        gh = u.int_in(d["grant_headcount"], 0, 10 ** 9)
        gp = u.int_in(d["grant_pcs"], 0, 10 ** 9)
        ga = u.int_in(d["grant_ap"], 0, 10 ** 9)
        if pool is None or eh is None or ep is None or ea is None:
            return u.inv(tid, "value")
        if gh is None or gp is None or ga is None:
            return u.inv(tid, "value")
        ew = eh + ep + ea
        gw = gh + gp + ga
        tw = ew + gw
        if tw <= 0:
            return u.inv(tid, "value")
        ent = u.div_he(pool * ew, tw)
        grant = pool - ent
        return {
            "task_id": tid, "status": "valid", "pool_cents": pool,
            "enterprise_weight": ew, "grant_weight": gw, "total_weight": tw,
            "enterprise_cents": ent, "grant_cents": grant,
        }

    def fn_render_initiative(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        miss = [f for f in ("required_signatures", "raw_signatures")
                if f not in d or d[f] is None]
        has_csv = "samples_csv" in d and d["samples_csv"] is not None
        has_json = "samples" in d and d["samples"] is not None
        if not has_csv and not has_json:
            miss.append("samples_csv")
        if miss:
            return u.need(tid, miss)
        req = u.int_in(d["required_signatures"], 1, 10 ** 12)
        raw = u.int_in(d["raw_signatures"], 0, 10 ** 12)
        if req is None or raw is None:
            return u.inv(tid, "value")
        parsed = []
        if has_csv:
            text = d["samples_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "csv")
            rows = u.parse_csv(text, ("valid", "duplicate"), max_rows=50)
            if rows is None:
                return u.inv(tid, "csv")
            if len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "csv")
                v = u.csv_bool(row[0])
                dup = u.csv_bool(row[1])
                if v is None or dup is None:
                    return u.inv(tid, "csv")
                parsed.append((v, dup))
        else:
            items = d["samples"]
            if not isinstance(items, list) or len(items) == 0 or len(items) > 50:
                return u.inv(tid, "samples")
            for item in items:
                if not isinstance(item, dict):
                    return u.inv(tid, "samples")
                if "valid" not in item or "duplicate" not in item:
                    return u.inv(tid, "samples")
                v = item["valid"]
                dup = item["duplicate"]
                if not isinstance(v, bool) or not isinstance(dup, bool):
                    return u.inv(tid, "samples")
                parsed.append((v, dup))
        n = len(parsed)
        valid_count = 0
        dup_count = 0
        for pair in parsed:
            if pair[0]:
                valid_count += 1
            if pair[1]:
                dup_count += 1
        valid_bp = u.div_he(valid_count * 10000, n)
        dup_bp = u.div_he((n - dup_count) * 10000, n)
        projected = u.div_he(raw * valid_count * (n - dup_count), n * n)
        threshold = u.div_he(req * 110, 100)
        return {
            "task_id": tid, "status": "valid", "sample_count": n,
            "valid_count": valid_count, "duplicate_count": dup_count,
            "valid_pct_bp": valid_bp, "duplicate_factor_bp": dup_bp,
            "projected_valid": projected, "margin": projected - req,
            "threshold_110": threshold, "pass_95": valid_bp >= 9500,
            "pass_110": projected >= threshold,
        }

    def fn_render_inmate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        miss = [f for f in ("opening_cents", "deposit_cents", "garnish_bps", "purchase_cents")
                if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        opening = u.int_in(d["opening_cents"], 0, 10 ** 15)
        dep = u.int_in(d["deposit_cents"], 0, 10 ** 15)
        bps = u.int_in(d["garnish_bps"], 0, 10000)
        purchase = u.int_in(d["purchase_cents"], 0, 10 ** 15)
        if opening is None or dep is None or bps is None or purchase is None:
            return u.inv(tid, "value")
        garnish = u.div_he(dep * bps, 10000)
        net_dep = dep - garnish
        available = opening + net_dep
        if purchase > available:
            return u.inv(tid, "insufficient")
        return {
            "task_id": tid, "status": "valid", "opening_cents": opening,
            "deposit_cents": dep, "garnish_cents": garnish,
            "net_deposit_cents": net_dep, "available_cents": available,
            "purchase_cents": purchase, "closing_cents": available - purchase,
        }

    def fn_render_ite(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        miss = [f for f in ("units", "rate_am_milli", "rate_pm_milli", "passby_bps", "internal_bps")
                if f not in d or d[f] is None]
        if miss:
            return u.need(tid, miss)
        units = u.int_in(d["units"], 0, 10 ** 9)
        ram = u.int_in(d["rate_am_milli"], 0, 10 ** 9)
        rpm = u.int_in(d["rate_pm_milli"], 0, 10 ** 9)
        pb = u.int_in(d["passby_bps"], 0, 10000)
        ic = u.int_in(d["internal_bps"], 0, 10000)
        if units is None or ram is None or rpm is None or pb is None or ic is None:
            return u.inv(tid, "value")
        gross_am = u.div_he(units * ram, 1000)
        gross_pm = u.div_he(units * rpm, 1000)
        pb_use = 1000 if pb > 1000 else pb
        ic_use = 2000 if ic > 2000 else ic
        cut = pb_use + ic_use
        if cut > 10000:
            cut = 10000
        net_am = u.div_he(gross_am * (10000 - cut), 10000)
        net_pm = u.div_he(gross_pm * (10000 - cut), 10000)
        return {
            "task_id": tid, "status": "valid", "units": units,
            "gross_am": gross_am, "gross_pm": gross_pm,
            "passby_applied_bps": pb_use, "internal_applied_bps": ic_use,
            "net_am": net_am, "net_pm": net_pm,
            "tia_required": net_am >= 100 or net_pm >= 100,
        }

    def fn_render_jury(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload")
        miss = []
        if "mileage_cents_per_mile" not in d or d["mileage_cents_per_mile"] is None:
            miss.append("mileage_cents_per_mile")
        has_csv = "jurors_csv" in d and d["jurors_csv"] is not None
        has_json = "jurors" in d and d["jurors"] is not None
        if not has_csv and not has_json:
            miss.append("jurors_csv")
        if miss:
            return u.need(tid, miss)
        rate = u.int_in(d["mileage_cents_per_mile"], 0, 1000)
        if rate is None:
            return u.inv(tid, "value")
        records = []
        if has_csv:
            text = d["jurors_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "csv")
            rows = u.parse_csv(text, ("juror_id", "day", "waived", "miles"), max_rows=50)
            if rows is None or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "csv")
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "csv")
                jid = u.str_id(row[0], 80)
                day = u.csv_int(row[1], 1, 60)
                waived = u.csv_bool(row[2])
                miles = u.csv_int(row[3], 0, 100000)
                if jid is None or day is None or waived is None or miles is None:
                    return u.inv(tid, "csv")
                records.append((day, waived, miles))
        else:
            items = d["jurors"]
            if not isinstance(items, list) or len(items) == 0 or len(items) > 50:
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
                records.append((day, waived, miles))
        waived_count = 0
        paid_count = 0
        stipend_total = 0
        mileage_total = 0
        for rec in records:
            day, waived, miles = rec
            mileage_total += miles * rate
            if waived:
                waived_count += 1
            else:
                paid_count += 1
                stipend_total += 2500 if day == 1 else 5000
        return {
            "task_id": tid, "status": "valid", "juror_count": len(records),
            "waived_count": waived_count, "paid_count": paid_count,
            "stipend_total_cents": stipend_total,
            "mileage_total_cents": mileage_total,
            "check_total_cents": stipend_total + mileage_total,
        }

    RENDER_FNS = {
        "gov-pub-icap-central-chargeback": fn_render_icap,
        "gov-pub-initiative-sample-verify": fn_render_initiative,
        "gov-pub-inmate-commissary-trust": fn_render_inmate,
        "gov-pub-ite-traffic-trip-gen": fn_render_ite,
        "gov-pub-jury-pool-stipend-tieout": fn_render_jury,
    }
    return RENDER_FNS


def _init_b2():
    def render_rule144(tid, d, u):
        if "volume_csv" in d:
            rows = u.parse_csv(d.get("volume_csv"), ("week", "volume"), 4)
            if rows is None or len(rows) != 4:
                return u.inv(tid, "bad_csv")
            vols = []
            for r in rows:
                if u.str_id(r[0], 12) is None:
                    return u.inv(tid, "bad_csv")
                v = u.csv_int(r[1], 0, 10**12)
                if v is None:
                    return u.inv(tid, "bad_csv")
                vols.append(v)
        else:
            raw = d.get("weekly_volumes")
            if type(raw) is not list or len(raw) != 4:
                return u.inv(tid, "bad_inputs")
            vols = []
            for x in raw:
                v = u.int_in(x, 0, 10**12)
                if v is None:
                    return u.inv(tid, "bad_inputs")
                vols.append(v)
        out = u.int_in(d.get("outstanding_shares"), 1, 10**12)
        prop = u.int_in(d.get("proposed_shares"), 0, 10**12)
        prior = u.int_in(d.get("prior_3mo_sales"), 0, 10**12)
        if out is None or prop is None or prior is None:
            return u.inv(tid, "bad_inputs")
        one = u.div_he(out, 100)
        adtv = u.div_he(sum(vols), 4)
        base = one if one >= adtv else adtv
        avail = base - prior
        return {"task_id": tid, "status": "valid", "one_pct_cap": one, "adtv_cap": adtv,
                "base_cap": base, "prior_3mo_sales": prior, "available_shares": avail,
                "proposed_shares": prop, "compliant": prop <= avail}

    def render_formd(tid, d, u):
        from datetime import timedelta
        fsd = u.parse_date(d.get("first_sale_date"))
        if fsd is None:
            return u.inv(tid, "bad_inputs")
        if "investors_csv" in d:
            rows = u.parse_csv(d.get("investors_csv"), ("state", "accredited", "amount_cents"), 50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_csv")
            recs = []
            for r in rows:
                st = r[0]
                if len(st) != 2 or any(not ("A" <= c <= "Z") for c in st):
                    return u.inv(tid, "bad_csv")
                acc = u.csv_bool(r[1])
                amt = u.csv_int(r[2], 0, 10**13)
                if acc is None or amt is None:
                    return u.inv(tid, "bad_csv")
                recs.append((st, acc, amt))
        else:
            raw = d.get("investors")
            if type(raw) is not list or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_inputs")
            recs = []
            for it in raw:
                if type(it) is not dict:
                    return u.inv(tid, "bad_inputs")
                st = u.str_id(it.get("state"), 2)
                acc = it.get("accredited")
                amt = u.int_in(it.get("amount_cents"), 0, 10**13)
                if st is None or len(st) != 2 or any(not ("A" <= c <= "Z") for c in st) or type(acc) is not bool or amt is None:
                    return u.inv(tid, "bad_inputs")
                recs.append((st, acc, amt))
        groups = {}
        for st, acc, amt in recs:
            g = groups.get(st, [0, 0, 0, 0])
            if acc:
                g[0] += 1
                g[2] += amt
            else:
                g[1] += 1
                g[3] += amt
            groups[st] = g
        out = []
        for st in sorted(groups.keys()):
            g = groups[st]
            out.append({"state": st, "accredited_count": g[0], "non_accredited_count": g[1],
                        "accredited_cents": g[2], "non_accredited_cents": g[3]})
        try:
            ann = fsd.replace(year=fsd.year + 1)
        except ValueError:
            ann = fsd.replace(year=fsd.year + 1, day=28)
        return {"task_id": tid, "status": "valid", "first_sale_date": fsd.isoformat(),
                "state_groups": out, "initial_notice_due": (fsd + timedelta(days=15)).isoformat(),
                "annual_amendment_due": (ann + timedelta(days=15)).isoformat()}

    def render_cmrt(tid, d, u):
        if "cmrt_csv" in d:
            rows = u.parse_csv(d.get("cmrt_csv"), ("supplier", "metal", "smelter_id", "origin"), 50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_csv")
            err = "bad_csv"
            recs = [(r[0], r[1], r[2], r[3]) for r in rows]
        else:
            raw = d.get("cmrt_rows")
            if type(raw) is not list or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_inputs")
            err = "bad_inputs"
            recs = []
            for it in raw:
                if type(it) is not dict:
                    return u.inv(tid, "bad_inputs")
                vals = []
                for k in ("supplier", "metal", "smelter_id", "origin"):
                    if k not in it:
                        return u.inv(tid, "bad_inputs")
                    vals.append(it[k])
                recs.append(tuple(vals))
        suppliers = set()
        metals = {"Tin": 0, "Tantalum": 0, "Tungsten": 0, "Gold": 0}
        bad_sids = set()
        missing = 0
        for sup, met, sid, org in recs:
            sup_v = u.str_id(sup, 80)
            if sup_v is None:
                return u.inv(tid, err)
            if type(met) is not str or met not in metals:
                return u.inv(tid, "bad_metal")
            sid_v = u.str_id(sid, 80)
            if sid_v is None:
                return u.inv(tid, err)
            if type(org) is not str:
                return u.inv(tid, err)
            if org != "" and (len(org) != 2 or any(not ("A" <= c <= "Z") for c in org)):
                return u.inv(tid, "bad_origin")
            if not (len(sid_v) == 9 and sid_v[:3] == "CID" and all("0" <= c <= "9" for c in sid_v[3:])):
                bad_sids.add(sid_v)
            if org == "":
                missing += 1
            suppliers.add(sup_v)
            metals[met] += 1
        return {"task_id": tid, "status": "valid", "total_rows": len(recs),
                "suppliers": sorted(suppliers), "metal_counts": metals,
                "invalid_smelter_ids": sorted(bad_sids), "smelter_ids_valid": len(bad_sids) == 0,
                "missing_origin_count": missing, "origins_complete": missing == 0}

    def render_rega(tid, d, u):
        tier = u.int_in(d.get("tier"), 1, 2)
        off = u.parse_date(d.get("offering_date"))
        if tier is None or off is None:
            return u.inv(tid, "bad_inputs")
        if "sales_csv" in d:
            rows = u.parse_csv(d.get("sales_csv"), ("sale_date", "amount_cents", "holder_amount_cents", "na_income_cents", "na_investment_cents"), 50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_csv")
            recs = []
            for r in rows:
                sd = u.parse_date(r[0])
                am = u.csv_int(r[1], 0, 10**12)
                hd = u.csv_int(r[2], 0, 10**12)
                inc = u.csv_int(r[3], 0, 10**12)
                inv = u.csv_int(r[4], 0, 10**12)
                if sd is None or am is None or hd is None or inc is None or inv is None:
                    return u.inv(tid, "bad_csv")
                recs.append((sd, am, hd, inc, inv))
        else:
            raw = d.get("sales")
            if type(raw) is not list or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_inputs")
            recs = []
            for it in raw:
                if type(it) is not dict:
                    return u.inv(tid, "bad_inputs")
                sd = u.parse_date(it.get("sale_date"))
                am = u.int_in(it.get("amount_cents"), 0, 10**12)
                hd = u.int_in(it.get("holder_amount_cents"), 0, 10**12)
                inc = u.int_in(it.get("na_income_cents"), 0, 10**12)
                inv = u.int_in(it.get("na_investment_cents"), 0, 10**12)
                if sd is None or am is None or hd is None or inc is None or inv is None:
                    return u.inv(tid, "bad_inputs")
                recs.append((sd, am, hd, inc, inv))
        rolling = 0
        holder = 0
        na_ok = True
        for sd, am, hd, inc, inv in recs:
            diff = (off - sd).days
            if 0 <= diff <= 365:
                rolling += am
                holder += hd
            if inv > u.div_he(inc, 10):
                na_ok = False
        ceiling = 2000000000 if tier == 1 else 7500000000
        total = rolling + holder
        cap_ok = total <= ceiling
        return {"task_id": tid, "status": "valid", "tier": tier, "rolling_12mo_sales_cents": rolling,
                "selling_securityholder_cents": holder, "total_cents": total, "ceiling_cents": ceiling,
                "tier_cap_ok": cap_ok, "na_income_cap_ok": na_ok, "compliant": cap_ok and na_ok}

    def render_sf425(tid, d, u):
        rep_cash = u.int_in(d.get("reported_cash_cents"), -10**15, 10**15)
        rep_out = u.int_in(d.get("reported_outlays_cents"), 0, 10**15)
        if rep_cash is None or rep_out is None:
            return u.inv(tid, "bad_inputs")
        if "ledger_csv" in d:
            rows = u.parse_csv(d.get("ledger_csv"), ("line", "receipts_cents", "disbursements_cents", "federal_share_cents", "recipient_share_cents"), 15)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "bad_csv")
            recs = []
            for r in rows:
                rc = u.csv_int(r[1], 0, 10**15)
                dc = u.csv_int(r[2], 0, 10**15)
                fc = u.csv_int(r[3], 0, 10**15)
                pc = u.csv_int(r[4], 0, 10**15)
                if rc is None or dc is None or fc is None or pc is None:
                    return u.inv(tid, "bad_csv")
                recs.append((r[0], rc, dc, fc, pc))
        else:
            raw = d.get("ledger")
            if type(raw) is not list or len(raw) == 0 or len(raw) > 15:
                return u.inv(tid, "bad_inputs")
            recs = []
            for it in raw:
                if type(it) is not dict:
                    return u.inv(tid, "bad_inputs")
                rc = u.int_in(it.get("receipts_cents"), 0, 10**15)
                dc = u.int_in(it.get("disbursements_cents"), 0, 10**15)
                fc = u.int_in(it.get("federal_share_cents"), 0, 10**15)
                pc = u.int_in(it.get("recipient_share_cents"), 0, 10**15)
                if rc is None or dc is None or fc is None or pc is None:
                    return u.inv(tid, "bad_inputs")
                recs.append((it.get("line"), rc, dc, fc, pc))
        seen = set()
        tr = td = tf = tp = 0
        for ln, rc, dc, fc, pc in recs:
            if type(ln) is not str or len(ln) != 3 or ln[:2] != "10" or not ("a" <= ln[2] <= "o"):
                return u.inv(tid, "bad_line")
            if ln in seen:
                return u.inv(tid, "bad_line")
            seen.add(ln)
            tr += rc
            td += dc
            tf += fc
            tp += pc
        cash = tr - td
        outlays = tf + tp
        cash_ok = cash == rep_cash
        out_ok = outlays == rep_out
        return {"task_id": tid, "status": "valid", "line_count": len(recs),
                "cash_receipts_cents": tr, "cash_disbursements_cents": td,
                "computed_cash_cents": cash, "reported_cash_cents": rep_cash,
                "cash_tieout": cash_ok, "federal_share_cents": tf,
                "recipient_share_cents": tp, "computed_outlays_cents": outlays,
                "reported_outlays_cents": rep_out, "outlays_tieout": out_ok,
                "reconciled": cash_ok and out_ok}

    RENDER_FNS = {
        "leg-sec-form-144-volume-cap": render_rule144,
        "leg-sec-form-d-blue-sky-amend": render_formd,
        "leg-sec-form-sd-cmrt-rollup": render_cmrt,
        "leg-sec-reg-a-tier-cap-audit": render_rega,
        "leg-sf425-federal-cash-tieout": render_sf425,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_title_commitment(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        v = d.get("commitment_text")
        if v is None or (isinstance(v, str) and not v.strip()):
            return u.need(tid, ["commitment_text"])
        if not isinstance(v, str) or len(v) > 20000:
            return u.inv(tid, "bad_value")
        segs = [s.strip() for s in re.split(r"[;\r\n]+", v) if s.strip()]
        if not segs:
            return u.inv(tid, "bad_value")
        liens = []
        taxes = []
        corps = []
        easements = []
        for seg in segs:
            m = re.match(r"^(LIEN|TAX|CORP|EASEMENT)\s*:\s*(.+)$", seg, re.I)
            if m is None:
                return u.inv(tid, "bad_value")
            kind = m.group(1).upper()
            rest = m.group(2).strip()
            bp = re.search(r"book\s+(\d{1,9})\s+page\s+(\d{1,9})", rest, re.I)
            book = None
            page = None
            desc = rest
            if bp is not None:
                book = int(bp.group(1))
                page = int(bp.group(2))
                if book < 1 or page < 1:
                    return u.inv(tid, "bad_value")
                desc = (rest[:bp.start()] + rest[bp.end():]).strip(" ()")
            if not desc:
                return u.inv(tid, "bad_value")
            item = {"desc": desc, "book": book, "page": page}
            if kind == "LIEN":
                liens.append(item)
            elif kind == "TAX":
                taxes.append(item)
            elif kind == "CORP":
                corps.append(item)
            else:
                if book is None or page is None:
                    return u.inv(tid, "bad_value")
                easements.append(item)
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

    def fn_render_title_simultaneous(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("purchase_price_cents", "loan_amount_cents", "simultaneous_discount_pct", "endorsement_fee_cents", "rate_card")
        miss = []
        for k in keys:
            if k not in d:
                miss.append(k)
            else:
                x = d.get(k)
                if x is None or (isinstance(x, str) and x.strip() == ""):
                    miss.append(k)
        if miss:
            return u.need(tid, miss)
        pp = u.int_in(d.get("purchase_price_cents"), 0, 100000000000000)
        la = u.int_in(d.get("loan_amount_cents"), 0, 100000000000000)
        disc = u.int_in(d.get("simultaneous_discount_pct"), 0, 100)
        end = u.int_in(d.get("endorsement_fee_cents"), 0, 100000000000000)
        card = d.get("rate_card")
        if pp is None or la is None or disc is None or end is None or la > pp:
            return u.inv(tid, "bad_value")
        if not isinstance(card, str) or len(card) > 500:
            return u.inv(tid, "bad_value")
        tiers = []
        prev = 0
        ents = card.split(";")
        for i, e in enumerate(ents):
            p = e.strip().split(":")
            if len(p) != 2:
                return u.inv(tid, "bad_value")
            ls = p[0].strip()
            rs = p[1].strip()
            if not (rs.isascii() and rs.isdigit()) or len(rs) > 6:
                return u.inv(tid, "bad_value")
            rate = int(rs)
            if rate < 0 or rate > 100000:
                return u.inv(tid, "bad_value")
            if ls == "*":
                if i != len(ents) - 1:
                    return u.inv(tid, "bad_value")
                tiers.append((None, rate))
            else:
                if not (ls.isascii() and ls.isdigit()) or len(ls) > 15:
                    return u.inv(tid, "bad_value")
                lim = int(ls)
                if lim <= prev:
                    return u.inv(tid, "bad_value")
                prev = lim
                tiers.append((lim, rate))
        if not tiers or tiers[-1][0] is not None:
            return u.inv(tid, "bad_value")

        def stepped(cov):
            rem = cov
            base = 0
            num = 0
            for lim, rate in tiers:
                if lim is None:
                    num += rem * rate
                    rem = 0
                    break
                cap = lim - base
                w = rem if rem < cap else cap
                num += w * rate
                rem -= w
                base = lim
                if rem == 0:
                    break
            return u.div_he(num, 100000)

        owner = stepped(pp)
        full = stepped(la)
        disc_c = u.div_he(full * disc, 100)
        sim = full - disc_c
        total = owner + sim + end
        return {
            "task_id": tid,
            "status": "valid",
            "owner_policy_cents": owner,
            "lender_policy_full_cents": full,
            "simultaneous_discount_cents": disc_c,
            "lender_policy_simultaneous_cents": sim,
            "endorsement_fee_cents": end,
            "total_title_fee_cents": total,
        }

    def fn_render_transfer_tax(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("consideration", "mortgage", "st_rate", "co_rate", "mtg_rate", "mansion", "rec_page", "pages", "check")
        miss = []
        for k in keys:
            if k not in d:
                miss.append(k)
            else:
                x = d.get(k)
                if x is None or (isinstance(x, str) and x.strip() == ""):
                    miss.append(k)
        if miss:
            return u.need(tid, miss)
        cons = u.int_in(d.get("consideration"), 0, 100000000000000)
        mort = u.int_in(d.get("mortgage"), 0, 100000000000000)
        st = u.int_in(d.get("st_rate"), 0, 100000)
        co = u.int_in(d.get("co_rate"), 0, 100000)
        mtg = u.int_in(d.get("mtg_rate"), 0, 100000)
        recp = u.int_in(d.get("rec_page"), 0, 100000)
        pages = u.int_in(d.get("pages"), 1, 1000000)
        check = u.int_in(d.get("check"), 0, 1000000000000)
        tiers_s = d.get("mansion")
        if cons is None or mort is None or st is None or co is None or mtg is None or recp is None or pages is None or check is None:
            return u.inv(tid, "bad_value")
        if not isinstance(tiers_s, str) or len(tiers_s) > 500:
            return u.inv(tid, "bad_value")
        tiers = []
        prev = 0
        ents = tiers_s.split(";")
        for i, e in enumerate(ents):
            p = e.strip().split(":")
            if len(p) != 2:
                return u.inv(tid, "bad_value")
            ls = p[0].strip()
            rs = p[1].strip()
            if not (rs.isascii() and rs.isdigit()) or len(rs) > 6:
                return u.inv(tid, "bad_value")
            rate = int(rs)
            if rate < 0 or rate > 100000:
                return u.inv(tid, "bad_value")
            if ls == "*":
                if i != len(ents) - 1:
                    return u.inv(tid, "bad_value")
                tiers.append((None, rate))
            else:
                if not (ls.isascii() and ls.isdigit()) or len(ls) > 15:
                    return u.inv(tid, "bad_value")
                lim = int(ls)
                if lim <= prev:
                    return u.inv(tid, "bad_value")
                prev = lim
                tiers.append((lim, rate))
        if not tiers or tiers[-1][0] is not None:
            return u.inv(tid, "bad_value")

        def mansion_fee(cov):
            rem = cov
            base = 0
            num = 0
            for lim, rate in tiers:
                if lim is None:
                    num += rem * rate
                    rem = 0
                    break
                cap = lim - base
                w = rem if rem < cap else cap
                num += w * rate
                rem -= w
                base = lim
                if rem == 0:
                    break
            return u.div_he(num, 100000)

        state_fee = u.div_he(cons * st, 100000)
        county_fee = u.div_he(cons * co, 100000)
        mansion_cents = mansion_fee(cons)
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

    def fn_render_trid_tolerance(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("le_zero", "cd_zero", "le_ten", "cd_ten", "le_unlim", "cd_unlim")
        miss = []
        for k in keys:
            if k not in d:
                miss.append(k)
            else:
                x = d.get(k)
                if x is None or (isinstance(x, str) and x.strip() == ""):
                    miss.append(k)
        if miss:
            return u.need(tid, miss)
        le_zero = u.int_in(d.get("le_zero"), 0, 100000000000000)
        cd_zero = u.int_in(d.get("cd_zero"), 0, 100000000000000)
        le_ten = u.int_in(d.get("le_ten"), 0, 100000000000000)
        cd_ten = u.int_in(d.get("cd_ten"), 0, 100000000000000)
        le_unlim = u.int_in(d.get("le_unlim"), 0, 100000000000000)
        cd_unlim = u.int_in(d.get("cd_unlim"), 0, 100000000000000)
        if le_zero is None or cd_zero is None or le_ten is None or cd_ten is None or le_unlim is None or cd_unlim is None:
            return u.inv(tid, "bad_value")
        zero_cure = cd_zero - le_zero
        if zero_cure < 0:
            zero_cure = 0
        ten_limit = le_ten + u.div_he(le_ten * 10, 100)
        ten_breach = cd_ten - ten_limit
        if ten_breach < 0:
            ten_breach = 0
        ten_inc = cd_ten - le_ten
        if ten_inc < 0:
            ten_inc = 0
        unlim_inc = cd_unlim - le_unlim
        if unlim_inc < 0:
            unlim_inc = 0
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

    def fn_render_trust_reconcile(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        keys = ("bank", "od_checks", "transit", "gl", "owner", "tenant")
        miss = []
        for k in keys:
            if k not in d:
                miss.append(k)
            else:
                x = d.get(k)
                if x is None or (isinstance(x, str) and x.strip() == ""):
                    miss.append(k)
        if miss:
            return u.need(tid, miss)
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
        if sub > adjusted:
            shortfall = sub - adjusted
        if sub > gl and sub - gl > shortfall:
            shortfall = sub - gl
        commingling = 0
        if adjusted > sub:
            commingling = adjusted - sub
        if gl > sub and gl - sub > commingling:
            commingling = gl - sub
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

    RENDER_FNS = {
        "gov-re-title-commitment-sched-b": fn_render_title_commitment,
        "gov-re-title-simultaneous-issue": fn_render_title_simultaneous,
        "gov-re-transfer-tax-recording": fn_render_transfer_tax,
        "gov-re-trid-le-cd-tolerance": fn_render_trid_tolerance,
        "gov-re-trust-3way-reconcile": fn_render_trust_reconcile,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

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
