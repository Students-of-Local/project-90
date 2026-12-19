#!/usr/bin/env python3
"""Deterministic renderer for gov-pub-park-field-permit-book."""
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
  "gov-pub-park-field-permit-book": "gov-pub-park-field-permit-book",
  "gov-pub-parking-zoning-min-calc": "gov-pub-parking-zoning-min-calc",
  "gov-pub-pcard-split-purchase-qa": "gov-pub-pcard-split-purchase-qa",
  "gov-pub-pha-sec8-payment-std": "gov-pub-pha-sec8-payment-std",
  "gov-pub-plat-subdivision-check": "gov-pub-plat-subdivision-check",
  "gov-pub-pole-attach-makeready": "gov-pub-pole-attach-makeready",
  "gov-pub-pollworker-bipartisan-grid": "gov-pub-pollworker-bipartisan-grid",
  "gov-pub-precinct-ballot-reconcile": "gov-pub-precinct-ballot-reconcile",
  "gov-pub-prevailing-wage-fringe-qa": "gov-pub-prevailing-wage-fringe-qa",
  "gov-pub-probation-comm-service": "gov-pub-probation-comm-service",
  "gov-pub-sunshine-agenda-posting": "gov-pub-sunshine-agenda-posting",
  "gov-pub-tax-millage-levy-roll": "gov-pub-tax-millage-levy-roll",
  "gov-pub-tif-district-eav-capture": "gov-pub-tif-district-eav-capture",
  "gov-pub-transit-cdl-hos-split": "gov-pub-transit-cdl-hos-split",
  "gov-pub-tree-removal-dbh-mitig": "gov-pub-tree-removal-dbh-mitig",
  "gov-pub-warrant-return-deadline": "gov-pub-warrant-return-deadline",
  "gov-pub-wastewater-npdes-dmr": "gov-pub-wastewater-npdes-dmr",
  "gov-pub-water-ccr-epa-mcl-qa": "gov-pub-water-ccr-epa-mcl-qa",
  "gov-pub-water-sewer-tap-impact": "gov-pub-water-sewer-tap-impact",
  "gov-pub-zoning-300ft-abutter-list": "gov-pub-zoning-300ft-abutter-list"
}
REQ_FIELDS = {
  "gov-pub-park-field-permit-book": [
    "requests"
  ],
  "gov-pub-parking-zoning-min-calc": [
    "retail_sqft",
    "restaurant_sqft",
    "office_sqft",
    "bedrooms",
    "shared_pct"
  ],
  "gov-pub-pcard-split-purchase-qa": [
    "txns"
  ],
  "gov-pub-pha-sec8-payment-std": [
    "monthly_income_cents",
    "deductions_cents",
    "contract_rent_cents",
    "utility_allowance_cents"
  ],
  "gov-pub-plat-subdivision-check": [
    "closure_error_ft100",
    "row_width_ft",
    "utility_easement_ft",
    "drainage_easement_ft",
    "parkland_sqft",
    "site_sqft"
  ],
  "gov-pub-pole-attach-makeready": [
    "apps"
  ],
  "gov-pub-pollworker-bipartisan-grid": [
    "min_clerks",
    "roster"
  ],
  "gov-pub-precinct-ballot-reconcile": [
    "precincts"
  ],
  "gov-pub-prevailing-wage-fringe-qa": [
    "payroll"
  ],
  "gov-pub-probation-comm-service": [
    "hours",
    "due",
    "codes",
    "entries"
  ],
  "gov-pub-sunshine-agenda-posting": [
    "notice_hours",
    "posted_date",
    "meeting_date",
    "quorum_present",
    "quorum_required"
  ],
  "gov-pub-tax-millage-levy-roll": [
    "tax_year",
    "parcels"
  ],
  "gov-pub-tif-district-eav-capture": [
    "tif_rate_mills",
    "parcels"
  ],
  "gov-pub-transit-cdl-hos-split": [
    "as_of_date",
    "cycle_cap",
    "drivers"
  ],
  "gov-pub-tree-removal-dbh-mitig": [
    "threshold_dbh",
    "fee_cents_per_inch",
    "trees"
  ],
  "gov-pub-warrant-return-deadline": [
    "id",
    "issued_date",
    "executed_date",
    "return_date",
    "inventory"
  ],
  "gov-pub-wastewater-npdes-dmr": [
    "id",
    "lim_bod",
    "lim_tss",
    "lim_ecoli",
    "bod",
    "tss",
    "ecoli"
  ],
  "gov-pub-water-ccr-epa-mcl-qa": [
    "id",
    "contaminant",
    "mcl"
  ],
  "gov-pub-water-sewer-tap-impact": [
    "id",
    "meter_eighths",
    "rate_cents"
  ],
  "gov-pub-zoning-300ft-abutter-list": [
    "id",
    "radius",
    "notice_date",
    "hearing_date",
    "lead_min",
    "rows"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-pub-park-field-permit-book": [
    "requests",
    "requests_csv"
  ],
  "gov-pub-parking-zoning-min-calc": [
    "bedrooms",
    "office_sqft",
    "restaurant_sqft",
    "retail_sqft",
    "shared_pct"
  ],
  "gov-pub-pcard-split-purchase-qa": [
    "txns",
    "txns_csv"
  ],
  "gov-pub-pha-sec8-payment-std": [
    "contract_rent_cents",
    "deductions_cents",
    "monthly_income_cents",
    "utility_allowance_cents"
  ],
  "gov-pub-plat-subdivision-check": [
    "closure_error_ft100",
    "drainage_easement_ft",
    "parkland_sqft",
    "row_width_ft",
    "site_sqft",
    "utility_easement_ft"
  ],
  "gov-pub-pole-attach-makeready": [
    "apps",
    "apps_csv"
  ],
  "gov-pub-pollworker-bipartisan-grid": [
    "min_clerks",
    "roster",
    "roster_csv"
  ],
  "gov-pub-precinct-ballot-reconcile": [
    "precincts"
  ],
  "gov-pub-prevailing-wage-fringe-qa": [
    "payroll",
    "payroll_csv"
  ],
  "gov-pub-probation-comm-service": [
    "codes",
    "due",
    "entries",
    "entries_csv",
    "hours"
  ],
  "gov-pub-sunshine-agenda-posting": [
    "holidays",
    "meeting_date",
    "notice_hours",
    "posted_date",
    "quorum_present",
    "quorum_required"
  ],
  "gov-pub-tax-millage-levy-roll": [
    "parcels",
    "parcels_csv",
    "tax_year"
  ],
  "gov-pub-tif-district-eav-capture": [
    "parcels",
    "parcels_csv",
    "tif_rate_mills"
  ],
  "gov-pub-transit-cdl-hos-split": [
    "as_of_date",
    "cycle_cap",
    "drivers",
    "drivers_csv"
  ],
  "gov-pub-tree-removal-dbh-mitig": [
    "fee_cents_per_inch",
    "threshold_dbh",
    "trees",
    "trees_csv"
  ],
  "gov-pub-warrant-return-deadline": [
    "executed_date",
    "id",
    "inventory",
    "issued_date",
    "return_date"
  ],
  "gov-pub-wastewater-npdes-dmr": [
    "bod",
    "ecoli",
    "id",
    "lim_bod",
    "lim_ecoli",
    "lim_tss",
    "tss"
  ],
  "gov-pub-water-ccr-epa-mcl-qa": [
    "contaminant",
    "id",
    "mcl",
    "samples",
    "samples_csv"
  ],
  "gov-pub-water-sewer-tap-impact": [
    "erus",
    "id",
    "meter_eighths",
    "rate_cents"
  ],
  "gov-pub-zoning-300ft-abutter-list": [
    "hearing_date",
    "id",
    "lead_min",
    "notice_date",
    "radius",
    "rows"
  ]
}.items()}
CSV_MODES = {
  "gov-pub-park-field-permit-book": [
    "requests",
    "requests_csv"
  ],
  "gov-pub-pcard-split-purchase-qa": [
    "txns",
    "txns_csv"
  ],
  "gov-pub-pole-attach-makeready": [
    "apps",
    "apps_csv"
  ],
  "gov-pub-pollworker-bipartisan-grid": [
    "roster",
    "roster_csv"
  ],
  "gov-pub-prevailing-wage-fringe-qa": [
    "payroll",
    "payroll_csv"
  ],
  "gov-pub-probation-comm-service": [
    "entries",
    "entries_csv"
  ],
  "gov-pub-tax-millage-levy-roll": [
    "parcels",
    "parcels_csv"
  ],
  "gov-pub-tif-district-eav-capture": [
    "parcels",
    "parcels_csv"
  ],
  "gov-pub-transit-cdl-hos-split": [
    "drivers",
    "drivers_csv"
  ],
  "gov-pub-tree-removal-dbh-mitig": [
    "trees",
    "trees_csv"
  ],
  "gov-pub-water-ccr-epa-mcl-qa": [
    "samples",
    "samples_csv"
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_park(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        j = d.get("requests")
        c = d.get("requests_csv")
        if j is not None and c is not None:
            return u.inv(tid, "bad_shape")
        if j is None and c is None:
            return u.need(tid, ["requests"])
        hdr = ("permit_id", "field", "date", "start_min", "end_min", "lighting", "resident", "coi")
        rows = []
        if c is not None:
            data = u.parse_csv(c, hdr, 50)
            if data is None:
                return u.inv(tid, "bad_csv")
            for r in data:
                pid = u.str_id(r[0], 40); fld = u.str_id(r[1], 40); dt = u.parse_date(r[2])
                sm = u.csv_int(r[3], 0, 1440); em = u.csv_int(r[4], 0, 1440)
                li = u.csv_bool(r[5]); re = u.csv_bool(r[6]); co = u.csv_bool(r[7])
                if (pid is None or fld is None or dt is None or sm is None or em is None
                        or em <= sm or li is None or re is None or co is None):
                    return u.inv(tid, "bad_row")
                rows.append((pid, fld, dt, sm, em, li, re, co))
        else:
            if type(j) is not list or len(j) < 1 or len(j) > 50:
                return u.inv(tid, "bad_rows")
            keys = {"permit_id", "field", "date", "start_min", "end_min", "lighting", "resident", "coi"}
            for item in j:
                if type(item) is not dict or set(item.keys()) != keys:
                    return u.inv(tid, "bad_row")
                pid = u.str_id(item["permit_id"], 40); fld = u.str_id(item["field"], 40)
                dt = u.parse_date(item["date"])
                sm = u.int_in(item["start_min"], 0, 1440); em = u.int_in(item["end_min"], 0, 1440)
                li = item["lighting"]; re = item["resident"]; co = item["coi"]
                if (pid is None or fld is None or dt is None or sm is None or em is None
                        or em <= sm or type(li) is not bool or type(re) is not bool or type(co) is not bool):
                    return u.inv(tid, "bad_row")
                rows.append((pid, fld, dt, sm, em, li, re, co))
        for row in rows:
            if not row[7]:
                return u.inv(tid, "missing_coi")
        groups = {}
        for row in rows:
            groups.setdefault((row[1], row[2]), []).append((row[3], row[4]))
        for k in groups:
            lst = groups[k]; lst.sort(); prev = -1000
            for sm, em in lst:
                if sm < prev + 30:
                    return u.inv(tid, "overlap")
                prev = em
        total = 0
        for row in rows:
            dur = row[4] - row[3]
            rate = 2500 if row[6] else 4000
            total += u.div_he(rate * dur, 60)
            if row[5]:
                total += 1000
        return {"task_id": tid, "status": "valid", "permits": len(rows), "total_fee_cents": total,
                "conflict_free": True, "coi_verified": True}

    def fn_render_parking(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        names = ("retail_sqft", "restaurant_sqft", "office_sqft", "bedrooms", "shared_pct")
        miss = [k for k in names if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        retail = u.int_in(d["retail_sqft"], 0, 100000000)
        rest = u.int_in(d["restaurant_sqft"], 0, 100000000)
        office = u.int_in(d["office_sqft"], 0, 100000000)
        bed = u.int_in(d["bedrooms"], 0, 10000)
        shared = u.int_in(d["shared_pct"], 0, 100)
        if retail is None or rest is None or office is None or bed is None or shared is None:
            return u.inv(tid, "bad_int")
        base = ((retail + 249) // 250 if retail else 0)
        base += ((rest + 99) // 100 if rest else 0)
        base += ((office + 299) // 300 if office else 0)
        base += bed
        pct = 25 if shared > 25 else shared
        red = u.div_he(base * pct, 100)
        after = base - red
        ada = ((after + 49) // 50) if after else 0
        total = after + ada
        return {"task_id": tid, "status": "valid", "base_stalls": base, "reduction_pct_applied": pct,
                "reduced_stalls": after, "ada_stalls": ada, "total_stalls_min": total}

    def fn_render_pcard(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        j = d.get("txns"); c = d.get("txns_csv")
        if j is not None and c is not None:
            return u.inv(tid, "bad_shape")
        if j is None and c is None:
            return u.need(tid, ["txns"])
        hdr = ("cardholder", "vendor", "date", "amount_cents", "mcc")
        rows = []
        if c is not None:
            data = u.parse_csv(c, hdr, 50)
            if data is None:
                return u.inv(tid, "bad_csv")
            for r in data:
                ch = u.str_id(r[0], 60); ve = u.str_id(r[1], 60); dt = u.parse_date(r[2])
                am = u.csv_int(r[3], 1, 100000000); ms = r[4]
                mcc = ms if (len(ms) == 4 and all("0" <= x <= "9" for x in ms)) else None
                if ch is None or ve is None or dt is None or am is None or mcc is None:
                    return u.inv(tid, "bad_row")
                rows.append((ch, ve, dt, am, mcc))
        else:
            if type(j) is not list or len(j) < 1 or len(j) > 50:
                return u.inv(tid, "bad_rows")
            keys = {"cardholder", "vendor", "date", "amount_cents", "mcc"}
            for item in j:
                if type(item) is not dict or set(item.keys()) != keys:
                    return u.inv(tid, "bad_row")
                ch = u.str_id(item["cardholder"], 60); ve = u.str_id(item["vendor"], 60)
                dt = u.parse_date(item["date"]); am = u.int_in(item["amount_cents"], 1, 100000000)
                mv = item["mcc"]
                mcc = mv if (type(mv) is str and len(mv) == 4 and all("0" <= x <= "9" for x in mv)) else None
                if ch is None or ve is None or dt is None or am is None or mcc is None:
                    return u.inv(tid, "bad_row")
                rows.append((ch, ve, dt, am, mcc))
        blocked = {"5947", "7995", "7273"}
        for row in rows:
            if row[4] in blocked:
                return u.inv(tid, "blocked_mcc")
        limit = 50000
        for row in rows:
            if row[3] > limit:
                return u.inv(tid, "over_limit")
        groups = {}
        for row in rows:
            groups.setdefault((row[0], row[1]), []).append((row[2], row[3]))
        for k in groups:
            lst = groups[k]; lst.sort(); n = len(lst)
            for i in range(n):
                s = lst[i][1]
                for j2 in range(i + 1, n):
                    if (lst[j2][0] - lst[i][0]).days > 2:
                        break
                    s += lst[j2][1]
                    if s > limit:
                        return u.inv(tid, "split_buy")
        wk = 0; total = 0
        for row in rows:
            total += row[3]
            if row[2].weekday() >= 5:
                wk += 1
        return {"task_id": tid, "status": "valid", "txn_count": len(rows), "total_cents": total,
                "weekend_count": wk}

    def fn_render_sec8(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        names = ("monthly_income_cents", "deductions_cents", "contract_rent_cents", "utility_allowance_cents")
        miss = [k for k in names if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        inc = u.int_in(d["monthly_income_cents"], 0, 1000000000)
        ded = u.int_in(d["deductions_cents"], 0, 1000000000)
        rent = u.int_in(d["contract_rent_cents"], 1, 100000000)
        util = u.int_in(d["utility_allowance_cents"], 0, 100000000)
        if inc is None or ded is None or rent is None or util is None:
            return u.inv(tid, "bad_int")
        adj = inc - ded
        if adj < 0:
            adj = 0
        ttp = u.div_he(adj * 30, 100)
        cap = u.div_he(inc * 40, 100)
        gross = rent + util
        if gross > cap:
            return u.inv(tid, "over_cap")
        tenant = ttp - util
        if tenant < 0:
            tenant = 0
        if tenant > rent:
            return u.inv(tid, "neg_hap")
        hap = rent - tenant
        return {"task_id": tid, "status": "valid", "adjusted_income_cents": adj, "ttp_cents": ttp,
                "cap40_cents": cap, "gross_rent_cents": gross, "tenant_rent_cents": tenant, "hap_cents": hap}

    def fn_render_plat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        names = ("closure_error_ft100", "row_width_ft", "utility_easement_ft", "drainage_easement_ft", "parkland_sqft", "site_sqft")
        miss = [k for k in names if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ce = u.int_in(d["closure_error_ft100"], 0, 1000)
        rw = u.int_in(d["row_width_ft"], 1, 300)
        ue = u.int_in(d["utility_easement_ft"], 0, 500)
        de = u.int_in(d["drainage_easement_ft"], 0, 500)
        pk = u.int_in(d["parkland_sqft"], 0, 1000000000)
        st = u.int_in(d["site_sqft"], 1, 1000000000)
        if ce is None or rw is None or ue is None or de is None or pk is None or st is None:
            return u.inv(tid, "bad_int")
        if ce > 5:
            return u.inv(tid, "closure")
        if rw < 50:
            return u.inv(tid, "row_width")
        if ue < 10:
            return u.inv(tid, "util_esmt")
        if de < 15:
            return u.inv(tid, "drain_esmt")
        if pk * 100 < st * 5:
            return u.inv(tid, "parkland")
        ratio = u.div_he(pk * 10000, st)
        return {"task_id": tid, "status": "valid", "closure_ok": True, "row_ok": True,
                "utility_easement_ok": True, "drainage_easement_ok": True, "parkland_ratio_bp": ratio}

    RENDER_FNS = {
        "gov-pub-park-field-permit-book": fn_render_park,
        "gov-pub-parking-zoning-min-calc": fn_render_parking,
        "gov-pub-pcard-split-purchase-qa": fn_render_pcard,
        "gov-pub-pha-sec8-payment-std": fn_render_sec8,
        "gov-pub-plat-subdivision-check": fn_render_plat,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_pole(tid, d, u):
        from datetime import timedelta
        hdr = ("pid", "att", "cap", "sp", "use", "cost", "filed", "cplx")
        keys = {"pid", "att", "cap", "sp", "use", "cost", "filed", "cplx"}
        rows = []
        if "apps" in d:
            raw = d.get("apps")
            if type(raw) is not list or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_rows")
            for it in raw:
                if type(it) is not dict or set(it.keys()) != keys:
                    return u.inv(tid, "bad_row")
                pid = u.str_id(it.get("pid"), 80)
                if pid is None:
                    return u.inv(tid, "bad_id")
                att = u.int_in(it.get("att"), 0, 10000)
                if att is None:
                    return u.inv(tid, "bad_int")
                cap = u.int_in(it.get("cap"), 1, 10000)
                if cap is None:
                    return u.inv(tid, "bad_int")
                sp = u.int_in(it.get("sp"), 1, 1000000)
                if sp is None:
                    return u.inv(tid, "bad_int")
                use = u.int_in(it.get("use"), 1, 1000000)
                if use is None:
                    return u.inv(tid, "bad_int")
                cost = u.int_in(it.get("cost"), 0, 1000000000)
                if cost is None:
                    return u.inv(tid, "bad_int")
                filed = u.parse_date(it.get("filed"))
                if filed is None:
                    return u.inv(tid, "bad_date")
                cplx = it.get("cplx")
                if type(cplx) is not bool:
                    return u.inv(tid, "bad_bool")
                rows.append((pid, att, cap, sp, use, cost, filed, cplx))
        elif "apps_csv" in d:
            parsed = u.parse_csv(d.get("apps_csv"), hdr, 50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if not parsed:
                return u.inv(tid, "bad_rows")
            for r in parsed:
                pid = u.str_id(r[0], 80)
                if pid is None:
                    return u.inv(tid, "bad_id")
                att = u.csv_int(r[1], 0, 10000)
                if att is None:
                    return u.inv(tid, "bad_int")
                cap = u.csv_int(r[2], 1, 10000)
                if cap is None:
                    return u.inv(tid, "bad_int")
                sp = u.csv_int(r[3], 1, 1000000)
                if sp is None:
                    return u.inv(tid, "bad_int")
                use = u.csv_int(r[4], 1, 1000000)
                if use is None:
                    return u.inv(tid, "bad_int")
                cost = u.csv_int(r[5], 0, 1000000000)
                if cost is None:
                    return u.inv(tid, "bad_int")
                filed = u.parse_date(r[6])
                if filed is None:
                    return u.inv(tid, "bad_date")
                cplx = u.csv_bool(r[7])
                if cplx is None:
                    return u.inv(tid, "bad_bool")
                rows.append((pid, att, cap, sp, use, cost, filed, cplx))
        else:
            return u.need(tid, ["apps"])
        out = []
        total = 0
        overloaded = 0
        for pid, att, cap, sp, use, cost, filed, cplx in rows:
            fee = u.div_he(sp * cost, use)
            over = att >= cap
            survey_days = 45 if cplx else 30
            survey_due = (filed + timedelta(days=survey_days)).isoformat()
            make_ready_due = (filed + timedelta(days=60)).isoformat()
            out.append({"pid": pid, "fee": fee, "over": over,
                        "survey_due": survey_due, "make_ready_due": make_ready_due})
            total += fee
            if over:
                overloaded += 1
        return {"task_id": tid, "status": "valid", "results": out,
                "total_fee_cents": total, "overloaded": overloaded}

    def fn_render_pollworker(tid, d, u):
        hdr = ("sid", "role", "party", "bi")
        keys = {"sid", "role", "party", "bi"}
        mc = u.int_in(d.get("min_clerks"), 1, 100)
        if mc is None:
            return u.inv(tid, "bad_int")
        workers = []
        if "roster" in d:
            raw = d.get("roster")
            if type(raw) is not list or not (1 <= len(raw) <= 200):
                return u.inv(tid, "bad_rows")
            for it in raw:
                if type(it) is not dict or set(it.keys()) != keys:
                    return u.inv(tid, "bad_row")
                sid = u.str_id(it.get("sid"), 80)
                if sid is None:
                    return u.inv(tid, "bad_id")
                role = it.get("role")
                if type(role) is not str or role not in ("clerk", "inspector"):
                    return u.inv(tid, "bad_role")
                party = it.get("party")
                if type(party) is not str or party not in ("D", "R", "O"):
                    return u.inv(tid, "bad_party")
                bi = it.get("bi")
                if type(bi) is not bool:
                    return u.inv(tid, "bad_bool")
                workers.append((sid, role, party, bi))
        elif "roster_csv" in d:
            parsed = u.parse_csv(d.get("roster_csv"), hdr, 200)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if not parsed:
                return u.inv(tid, "bad_rows")
            for r in parsed:
                sid = u.str_id(r[0], 80)
                if sid is None:
                    return u.inv(tid, "bad_id")
                role = r[1]
                if role not in ("clerk", "inspector"):
                    return u.inv(tid, "bad_role")
                party = r[2]
                if party not in ("D", "R", "O"):
                    return u.inv(tid, "bad_party")
                bi = u.csv_bool(r[3])
                if bi is None:
                    return u.inv(tid, "bad_bool")
                workers.append((sid, role, party, bi))
        else:
            return u.need(tid, ["roster"])
        groups = {}
        for sid, role, party, bi in workers:
            g = groups.get(sid)
            if g is None:
                g = [0, 0, 0, 0, 0]
                groups[sid] = g
            if role == "clerk":
                g[0] += 1
            else:
                g[1] += 1
            if party == "D":
                g[2] += 1
            elif party == "R":
                g[3] += 1
            if bi:
                g[4] += 1
        sites = []
        noncompliant = []
        for sid in sorted(groups.keys()):
            c, i, dc, rc, bc = groups[sid]
            clerk_ok = c >= mc
            inspector_ok = i >= 1
            bilingual_ok = bc >= 1
            balanced_ok = dc >= 1 and rc >= 1 and abs(dc - rc) <= 1
            compliant = clerk_ok and inspector_ok and bilingual_ok and balanced_ok
            sites.append({"sid": sid, "clerks": c, "inspectors": i, "d": dc, "r": rc,
                          "bilingual": bc, "clerk_ok": clerk_ok, "inspector_ok": inspector_ok,
                          "bilingual_ok": bilingual_ok, "balanced_ok": balanced_ok,
                          "compliant": compliant})
            if not compliant:
                noncompliant.append(sid)
        return {"task_id": tid, "status": "valid", "sites": sites,
                "compliant_count": len(sites) - len(noncompliant),
                "noncompliant": noncompliant, "workers": len(workers)}

    def fn_render_ballot(tid, d, u):
        keys = {"id", "iss", "cast", "spoil", "prov", "unused", "recv"}
        raw = d.get("precincts")
        if type(raw) is not list or not (1 <= len(raw) <= 50):
            return u.inv(tid, "bad_rows")
        out = []
        flagged = []
        for it in raw:
            if type(it) is not dict or set(it.keys()) != keys:
                return u.inv(tid, "bad_row")
            pid = u.str_id(it.get("id"), 80)
            if pid is None:
                return u.inv(tid, "bad_id")
            iss = u.int_in(it.get("iss"), 0, 10000000)
            if iss is None:
                return u.inv(tid, "bad_int")
            cast = u.int_in(it.get("cast"), 0, 10000000)
            if cast is None:
                return u.inv(tid, "bad_int")
            spoil = u.int_in(it.get("spoil"), 0, 10000000)
            if spoil is None:
                return u.inv(tid, "bad_int")
            prov = u.int_in(it.get("prov"), 0, 10000000)
            if prov is None:
                return u.inv(tid, "bad_int")
            unused = u.int_in(it.get("unused"), 0, 10000000)
            if unused is None:
                return u.inv(tid, "bad_int")
            recv = u.int_in(it.get("recv"), 0, 10000000)
            if recv is None:
                return u.inv(tid, "bad_int")
            comp = cast + spoil + prov + unused
            var = iss - comp
            stock_var = recv - iss
            ok = var == 0 and stock_var == 0
            out.append({"id": pid, "sum": comp, "var": var, "stock_var": stock_var, "ok": ok})
            if not ok:
                flagged.append(pid)
        return {"task_id": tid, "status": "valid", "precincts": out,
                "flagged": sorted(flagged), "all_balanced": len(flagged) == 0}

    def fn_render_wage(tid, d, u):
        hdr = ("wid", "cls", "base", "health", "pen", "hrs", "wd")
        keys = {"wid", "cls", "base", "health", "pen", "hrs", "wd"}
        rows = []
        if "payroll" in d:
            raw = d.get("payroll")
            if type(raw) is not list or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_rows")
            for it in raw:
                if type(it) is not dict or set(it.keys()) != keys:
                    return u.inv(tid, "bad_row")
                wid = u.str_id(it.get("wid"), 80)
                if wid is None:
                    return u.inv(tid, "bad_id")
                cls = it.get("cls")
                if type(cls) is not str or cls not in ("journey", "apprentice"):
                    return u.inv(tid, "bad_class")
                base = u.int_in(it.get("base"), 0, 100000000)
                if base is None:
                    return u.inv(tid, "bad_int")
                health = u.int_in(it.get("health"), 0, 10000000000)
                if health is None:
                    return u.inv(tid, "bad_int")
                pen = u.int_in(it.get("pen"), 0, 10000000000)
                if pen is None:
                    return u.inv(tid, "bad_int")
                hrs = u.int_in(it.get("hrs"), 1, 100000)
                if hrs is None:
                    return u.inv(tid, "bad_int")
                wd = u.int_in(it.get("wd"), 0, 1000000000)
                if wd is None:
                    return u.inv(tid, "bad_int")
                rows.append((wid, cls, base, health, pen, hrs, wd))
        elif "payroll_csv" in d:
            parsed = u.parse_csv(d.get("payroll_csv"), hdr, 50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if not parsed:
                return u.inv(tid, "bad_rows")
            for r in parsed:
                wid = u.str_id(r[0], 80)
                if wid is None:
                    return u.inv(tid, "bad_id")
                cls = r[1]
                if cls not in ("journey", "apprentice"):
                    return u.inv(tid, "bad_class")
                base = u.csv_int(r[2], 0, 100000000)
                if base is None:
                    return u.inv(tid, "bad_int")
                health = u.csv_int(r[3], 0, 10000000000)
                if health is None:
                    return u.inv(tid, "bad_int")
                pen = u.csv_int(r[4], 0, 10000000000)
                if pen is None:
                    return u.inv(tid, "bad_int")
                hrs = u.csv_int(r[5], 1, 100000)
                if hrs is None:
                    return u.inv(tid, "bad_int")
                wd = u.csv_int(r[6], 0, 1000000000)
                if wd is None:
                    return u.inv(tid, "bad_int")
                rows.append((wid, cls, base, health, pen, hrs, wd))
        else:
            return u.need(tid, ["payroll"])
        out = []
        fails = []
        app_h = 0
        jour_h = 0
        for wid, cls, base, health, pen, hrs, wd in rows:
            fringe = u.div_he(health + pen, hrs)
            total = base + fringe
            ok = total >= wd
            out.append({"wid": wid, "cls": cls, "fringe": fringe, "total": total, "ok": ok})
            if not ok:
                fails.append(wid)
            if cls == "apprentice":
                app_h += hrs
            else:
                jour_h += hrs
        ratio_ok = app_h <= jour_h
        return {"task_id": tid, "status": "valid", "workers": out,
                "rate_failures": sorted(fails), "app_hours": app_h, "jour_hours": jour_h,
                "ratio_ok": ratio_ok, "all_ok": len(fails) == 0 and ratio_ok}

    def fn_render_commservice(tid, d, u):
        hdr = ("site", "day", "hrs")
        keys = {"site", "day", "hrs"}
        hours = u.int_in(d.get("hours"), 1, 10000)
        if hours is None:
            return u.inv(tid, "bad_int")
        due = u.parse_date(d.get("due"))
        if due is None:
            return u.inv(tid, "bad_date")
        codes_raw = d.get("codes")
        if type(codes_raw) is not list or not (1 <= len(codes_raw) <= 20):
            return u.inv(tid, "bad_codes")
        approved = []
        for c in codes_raw:
            cid = u.str_id(c, 80)
            if cid is None:
                return u.inv(tid, "bad_id")
            approved.append(cid)
        approved_set = set(approved)
        entries = []
        if "entries" in d:
            raw = d.get("entries")
            if type(raw) is not list or not (1 <= len(raw) <= 100):
                return u.inv(tid, "bad_rows")
            for it in raw:
                if type(it) is not dict or set(it.keys()) != keys:
                    return u.inv(tid, "bad_row")
                site = u.str_id(it.get("site"), 80)
                if site is None:
                    return u.inv(tid, "bad_id")
                day = u.parse_date(it.get("day"))
                if day is None:
                    return u.inv(tid, "bad_date")
                h = u.int_in(it.get("hrs"), 0, 24)
                if h is None:
                    return u.inv(tid, "bad_int")
                if site not in approved_set:
                    return u.inv(tid, "bad_site")
                entries.append((site, day, h))
        elif "entries_csv" in d:
            parsed = u.parse_csv(d.get("entries_csv"), hdr, 100)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if not parsed:
                return u.inv(tid, "bad_rows")
            for r in parsed:
                site = u.str_id(r[0], 80)
                if site is None:
                    return u.inv(tid, "bad_id")
                day = u.parse_date(r[1])
                if day is None:
                    return u.inv(tid, "bad_date")
                h = u.csv_int(r[2], 0, 24)
                if h is None:
                    return u.inv(tid, "bad_int")
                if site not in approved_set:
                    return u.inv(tid, "bad_site")
                entries.append((site, day, h))
        else:
            return u.need(tid, ["entries"])
        day_totals = {}
        for site, day, h in entries:
            day_totals[day] = day_totals.get(day, 0) + h
        daily = []
        credited = 0
        max_day = None
        for day in sorted(day_totals.keys()):
            claimed = day_totals[day]
            cred = 8 if claimed > 8 else claimed
            daily.append({"day": day.isoformat(), "claimed": claimed, "credited": cred})
            credited += cred
            max_day = day
        remaining = hours - credited if hours > credited else 0
        hours_complete = credited >= hours
        deadline_met = max_day <= due
        return {"task_id": tid, "status": "valid", "daily": daily,
                "credited": credited, "remaining": remaining,
                "latest": max_day.isoformat(), "deadline_met": deadline_met,
                "compliant": hours_complete and deadline_met}

    RENDER_FNS = {
        "gov-pub-pole-attach-makeready": fn_render_pole,
        "gov-pub-pollworker-bipartisan-grid": fn_render_pollworker,
        "gov-pub-precinct-ballot-reconcile": fn_render_ballot,
        "gov-pub-prevailing-wage-fringe-qa": fn_render_wage,
        "gov-pub-probation-comm-service": fn_render_commservice,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_sunshine(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = [k for k in ("notice_hours", "posted_date", "meeting_date", "quorum_present", "quorum_required") if k not in d]
        if need:
            return u.need(tid, need)
        notice = u.int_in(d.get("notice_hours"), 1, 1000)
        if notice not in (48, 72):
            return u.inv(tid, "bad_input")
        posted = u.parse_date(d.get("posted_date"))
        meeting = u.parse_date(d.get("meeting_date"))
        if posted is None or meeting is None:
            return u.inv(tid, "bad_input")
        present = u.int_in(d.get("quorum_present"), 0, 10000)
        required = u.int_in(d.get("quorum_required"), 1, 10000)
        if present is None or required is None:
            return u.inv(tid, "bad_input")
        hol = d.get("holidays", [])
        if not isinstance(hol, list):
            return u.inv(tid, "bad_input")
        hdates = set()
        for h in hol:
            if not isinstance(h, str):
                return u.inv(tid, "bad_input")
            hd = u.parse_date(h)
            if hd is None:
                return u.inv(tid, "bad_input")
            hdates.add(hd)
        import datetime
        days = 0
        cur = posted
        if meeting > posted:
            while cur < meeting:
                if cur.weekday() < 5 and cur not in hdates:
                    days += 1
                cur = datetime.date.fromordinal(cur.toordinal() + 1)
        hours = days * 24
        quorum_ok = present >= required
        compliant = hours >= notice and quorum_ok
        return {"task_id": tid, "status": "valid", "compliant": bool(compliant), "notice_hours": hours, "quorum_ok": bool(quorum_ok)}

    def fn_render_millage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        if "tax_year" not in d:
            need.append("tax_year")
        has_csv = "parcels_csv" in d
        has_list = "parcels" in d
        if not has_csv and not has_list:
            need.append("parcels")
        if need:
            return u.need(tid, need)
        year = u.int_in(d.get("tax_year"), 1900, 3000)
        if year is None:
            return u.inv(tid, "bad_input")
        rows = []
        if has_csv:
            raw = d.get("parcels_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("parcel_id", "assessed_dollars", "homestead_exemption", "veteran_exemption", "city_mills", "county_mills", "school_mills"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) < 7:
                    return u.inv(tid, "bad_input")
                pid = u.str_id(row[0])
                vals = [u.csv_int(row[i], 0, 1000000000000) for i in range(1, 7)]
                if pid is None or any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                rows.append(vals)
        else:
            arr = d.get("parcels")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                pid = u.str_id(item.get("parcel_id"))
                vals = []
                for k in ("assessed_dollars", "homestead_exemption", "veteran_exemption", "city_mills", "county_mills", "school_mills"):
                    v = u.int_in(item.get(k), 0, 1000000000000)
                    if v is None:
                        return u.inv(tid, "bad_input")
                    vals.append(v)
                if pid is None:
                    return u.inv(tid, "bad_input")
                rows.append(vals)
        total = 0
        count = 0
        for vals in rows:
            assessed, hom, vet, cm, com, sm = vals
            taxable = assessed - hom - vet
            if taxable < 0:
                taxable = 0
            total += u.div_he(taxable * (cm + com + sm), 10)
            count += 1
        return {"task_id": tid, "status": "valid", "parcel_count": count, "total_tax_cents": total}

    def fn_render_tif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        if "tif_rate_mills" not in d:
            need.append("tif_rate_mills")
        has_csv = "parcels_csv" in d
        has_list = "parcels" in d
        if not has_csv and not has_list:
            need.append("parcels")
        if need:
            return u.need(tid, need)
        mills = u.int_in(d.get("tif_rate_mills"), 0, 1000000)
        if mills is None:
            return u.inv(tid, "bad_input")
        rows = []
        if has_csv:
            raw = d.get("parcels_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("parcel_id", "base_eav", "current_eav"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) < 3:
                    return u.inv(tid, "bad_input")
                pid = u.str_id(row[0])
                base = u.csv_int(row[1], 0, 1000000000000)
                cur = u.csv_int(row[2], 0, 1000000000000)
                if pid is None or base is None or cur is None:
                    return u.inv(tid, "bad_input")
                rows.append((base, cur))
        else:
            arr = d.get("parcels")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                pid = u.str_id(item.get("parcel_id"))
                base = u.int_in(item.get("base_eav"), 0, 1000000000000)
                cur = u.int_in(item.get("current_eav"), 0, 1000000000000)
                if pid is None or base is None or cur is None:
                    return u.inv(tid, "bad_input")
                rows.append((base, cur))
        inc_total = 0
        cents = 0
        for base, cur in rows:
            inc = cur - base
            if inc < 0:
                inc = 0
            inc_total += inc
            cents += u.div_he(inc * mills, 10)
        return {"task_id": tid, "status": "valid", "parcel_count": len(rows), "total_incremental_eav": inc_total, "total_tax_cents": cents}

    def fn_render_hos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        if "as_of_date" not in d:
            need.append("as_of_date")
        if "cycle_cap" not in d:
            need.append("cycle_cap")
        has_csv = "drivers_csv" in d
        has_list = "drivers" in d
        if not has_csv and not has_list:
            need.append("drivers")
        if need:
            return u.need(tid, need)
        as_of = u.parse_date(d.get("as_of_date"))
        cap = u.int_in(d.get("cycle_cap"), 1, 200)
        if as_of is None or cap not in (60, 70):
            return u.inv(tid, "bad_input")
        rows = []
        if has_csv:
            raw = d.get("drivers_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("driver_id", "cdl_expiry", "med_expiry", "drive_hours", "off_duty_hours", "cycle_hours"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) < 6:
                    return u.inv(tid, "bad_input")
                did = u.str_id(row[0])
                cdl = u.parse_date(row[1])
                med = u.parse_date(row[2])
                drv = u.csv_int(row[3], 0, 24)
                rest = u.csv_int(row[4], 0, 24)
                cyc = u.csv_int(row[5], 0, 200)
                if did is None or cdl is None or med is None or drv is None or rest is None or cyc is None:
                    return u.inv(tid, "bad_input")
                rows.append((cdl, med, drv, rest, cyc))
        else:
            arr = d.get("drivers")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            for item in arr:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                did = u.str_id(item.get("driver_id"))
                cdl = u.parse_date(item.get("cdl_expiry"))
                med = u.parse_date(item.get("med_expiry"))
                drv = u.int_in(item.get("drive_hours"), 0, 24)
                rest = u.int_in(item.get("off_duty_hours"), 0, 24)
                cyc = u.int_in(item.get("cycle_hours"), 0, 200)
                if did is None or cdl is None or med is None or drv is None or rest is None or cyc is None:
                    return u.inv(tid, "bad_input")
                rows.append((cdl, med, drv, rest, cyc))
        ok_count = 0
        for cdl, med, drv, rest, cyc in rows:
            if cdl >= as_of and med >= as_of and drv <= 10 and rest >= 8 and cyc <= cap:
                ok_count += 1
        return {"task_id": tid, "status": "valid", "driver_count": len(rows), "compliant_count": ok_count, "all_compliant": bool(ok_count == len(rows))}

    def fn_render_trees(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        if "threshold_dbh" not in d:
            need.append("threshold_dbh")
        if "fee_cents_per_inch" not in d:
            need.append("fee_cents_per_inch")
        has_csv = "trees_csv" in d
        has_list = "trees" in d
        if not has_csv and not has_list:
            need.append("trees")
        if need:
            return u.need(tid, need)
        threshold = u.int_in(d.get("threshold_dbh"), 1, 200)
        fee = u.int_in(d.get("fee_cents_per_inch"), 0, 100000000)
        if threshold is None or fee is None:
            return u.inv(tid, "bad_input")
        rows = []
        if has_csv:
            raw = d.get("trees_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("species", "dbh_tenths", "condition"), 50)
            if parsed is None:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) < 3:
                    return u.inv(tid, "bad_input")
                sp = u.str_id(row[0])
                dbh = u.csv_int(row[1], 0, 2000)
                cond = row[2]
                if sp is None or dbh is None or not isinstance(cond, str) or cond not in ("good", "fair", "poor"):
                    return u.inv(tid, "bad_input")
                rows.append((dbh, cond))
        else:
            arr = d.get("trees")
            if not isinstance(arr, list):
                return u.inv(tid, "bad_input")
            for tree in arr:
                if not isinstance(tree, dict):
                    return u.inv(tid, "bad_input")
                if u.str_id(tree.get("species")) is None:
                    return u.inv(tid, "bad_input")
                dbh = u.int_in(tree.get("dbh_tenths"), 0, 2000)
                cond = tree.get("condition")
                if dbh is None or not isinstance(cond, str) or cond not in ("good", "fair", "poor"):
                    return u.inv(tid, "bad_input")
                rows.append((dbh, cond))
        min_tenths = threshold * 10
        protected = 0
        calipers = 0
        for dbh, cond in rows:
            if cond != "poor" and dbh >= min_tenths:
                protected += 1
                calipers += (dbh + 9) // 10
        return {"task_id": tid, "status": "valid", "protected_count": protected, "total_caliper_inches": calipers, "total_fee_cents": calipers * fee}

    RENDER_FNS = {
        "gov-pub-sunshine-agenda-posting": fn_render_sunshine,
        "gov-pub-tax-millage-levy-roll": fn_render_millage,
        "gov-pub-tif-district-eav-capture": fn_render_tif,
        "gov-pub-transit-cdl-hos-split": fn_render_hos,
        "gov-pub-tree-removal-dbh-mitig": fn_render_trees,
    }
    return RENDER_FNS


def _init_b3():
    T1 = "gov-pub-warrant-return-deadline"

    T2 = "gov-pub-wastewater-npdes-dmr"

    T3 = "gov-pub-water-ccr-epa-mcl-qa"

    T4 = "gov-pub-water-sewer-tap-impact"

    T5 = "gov-pub-zoning-300ft-abutter-list"

    def fn_render_warrant(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("id", "issued_date", "executed_date", "return_date", "inventory") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["id"], cap=80) is None:
            return u.inv(tid, "bad_input")
        it = d["inventory"]
        if type(it) is not str or not it.strip() or len(it) > 80:
            return u.inv(tid, "bad_input")
        iss = u.parse_date(d["issued_date"])
        ex = u.parse_date(d["executed_date"])
        ret = u.parse_date(d["return_date"])
        if iss is None or ex is None or ret is None:
            return u.inv(tid, "bad_input")
        ed = (ex - iss).days
        rd = (ret - ex).days
        return {"task_id": tid, "status": "valid", "exec_days": ed, "return_days": rd, "timely": 0 <= ed <= 10 and 0 <= rd <= 10}

    def fn_render_npdes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("id", "lim_bod", "lim_tss", "lim_ecoli", "bod", "tss", "ecoli") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["id"], cap=80) is None:
            return u.inv(tid, "bad_input")
        lims = []
        for k in ("lim_bod", "lim_tss", "lim_ecoli"):
            v = u.int_in(d[k], 0, 100000)
            if v is None:
                return u.inv(tid, "bad_input")
            lims.append(v)
        arrs = []
        for k in ("bod", "tss", "ecoli"):
            a = d[k]
            if type(a) is not list or not (1 <= len(a) <= 31):
                return u.inv(tid, "bad_input")
            out = []
            for x in a:
                if type(x) is not int:
                    return u.inv(tid, "bad_input")
                y = u.int_in(x, 0, 100000)
                if y is None:
                    return u.inv(tid, "bad_input")
                out.append(y)
            arrs.append(out)
        bod, tss, eco = arrs
        b_avg = u.div_he(sum(bod), len(bod))
        t_avg = u.div_he(sum(tss), len(tss))
        n = len(eco)
        prod = 1
        for x in eco:
            prod *= x
        if prod == 0:
            geo = 0
        else:
            hi = 1
            while pow(hi, n) <= prod:
                hi *= 2
            lo = 0
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                if pow(mid, n) <= prod:
                    lo = mid
                else:
                    hi = mid
            geo = lo
        bmax, tmax, emax = max(bod), max(tss), max(eco)
        return {
            "task_id": tid, "status": "valid", "bod_avg": b_avg, "tss_avg": t_avg,
            "ecoli_geo": geo, "bod_max": bmax, "tss_max": tmax, "ecoli_max": emax,
            "bod_over": b_avg > lims[0] or bmax > lims[0],
            "tss_over": t_avg > lims[1] or tmax > lims[1],
            "ecoli_over": emax > lims[2],
        }

    def fn_render_ccr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("id", "contaminant", "mcl") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["id"], cap=80) is None or u.str_id(d["contaminant"], cap=40) is None:
            return u.inv(tid, "bad_input")
        mcl = u.int_in(d["mcl"], 0, 100000)
        if mcl is None:
            return u.inv(tid, "bad_input")
        vals = []
        if "samples_csv" in d and d["samples_csv"] is not None:
            raw = d["samples_csv"]
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("v",), max_rows=50)
            if not isinstance(rows, list) or not (1 <= len(rows) <= 31):
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 1 or type(r[0]) is not str:
                    return u.inv(tid, "bad_input")
                x = u.csv_int(r[0], 0, 100000)
                if x is None:
                    return u.inv(tid, "bad_input")
                vals.append(x)
        elif "samples" in d and d["samples"] is not None:
            arr = d["samples"]
            if type(arr) is not list or not (1 <= len(arr) <= 31):
                return u.inv(tid, "bad_input")
            for x in arr:
                if type(x) is not int:
                    return u.inv(tid, "bad_input")
                y = u.int_in(x, 0, 100000)
                if y is None:
                    return u.inv(tid, "bad_input")
                vals.append(y)
        else:
            return u.need(tid, ["samples", "samples_csv"])
        n = len(vals)
        s = sorted(vals)
        rank = (9 * n + 9) // 10
        if rank < 1:
            rank = 1
        if rank > n:
            rank = n
        p90 = s[rank - 1]
        mx = s[-1]
        return {
            "task_id": tid, "status": "valid", "min": s[0], "max": mx,
            "avg": u.div_he(sum(vals), n), "p90": p90,
            "mcl_exceed": mx > mcl, "p90_exceed": p90 > mcl,
            "tier": 1 if mx > mcl else (2 if p90 > mcl else 0),
        }

    def fn_render_tap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("id", "meter_eighths", "rate_cents") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["id"], cap=80) is None:
            return u.inv(tid, "bad_input")
        m = u.int_in(d["meter_eighths"], 0, 1000)
        rate = u.int_in(d["rate_cents"], 0, 100000000)
        if m is None or rate is None:
            return u.inv(tid, "bad_input")
        tab = {5: (1, 150000), 6: (1, 175000), 8: (2, 250000), 12: (3, 350000), 16: (4, 500000), 24: (6, 750000), 32: (8, 1000000), 48: (12, 1500000)}
        if m not in tab:
            return u.inv(tid, "bad_input")
        be, tap = tab[m]
        er = be
        if d.get("erus") is not None:
            e = u.int_in(d["erus"], 1, 1000)
            if e is None:
                return u.inv(tid, "bad_input")
            er = e
        imp = er * rate
        return {"task_id": tid, "status": "valid", "erus": er, "impact_cents": imp, "tap_cents": tap, "total_cents": imp + tap}

    def fn_render_zoning(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("id", "radius", "notice_date", "hearing_date", "lead_min", "rows") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["id"], cap=80) is None:
            return u.inv(tid, "bad_input")
        rad = u.int_in(d["radius"], 0, 10000)
        lmin = u.int_in(d["lead_min"], 0, 365)
        if rad is None or lmin is None or rad not in (300, 500):
            return u.inv(tid, "bad_input")
        nd = u.parse_date(d["notice_date"])
        hd = u.parse_date(d["hearing_date"])
        if nd is None or hd is None:
            return u.inv(tid, "bad_input")
        rows = d["rows"]
        if type(rows) is not list or not (1 <= len(rows) <= 50):
            return u.inv(tid, "bad_input")
        seen = set()
        missing_apn = 0
        for r in rows:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_input")
            apn = r.get("apn")
            if apn is None:
                missing_apn += 1
            else:
                if type(apn) is not str:
                    return u.inv(tid, "bad_input")
                a = apn.strip()
                if len(a) > 80:
                    return u.inv(tid, "bad_input")
                if not a:
                    missing_apn += 1
            addr = r.get("addr")
            if type(addr) is not str:
                return u.inv(tid, "bad_input")
            ad = addr.strip()
            if not ad or len(ad) > 120:
                return u.inv(tid, "bad_input")
            seen.add(ad.lower())
        lead = (hd - nd).days
        return {"task_id": tid, "status": "valid", "unique_notices": len(seen), "missing_apn": missing_apn, "lead_days": lead, "timely": lead >= lmin}

    RENDER_FNS = {T1: fn_render_warrant, T2: fn_render_npdes, T3: fn_render_ccr, T4: fn_render_tap, T5: fn_render_zoning}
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
