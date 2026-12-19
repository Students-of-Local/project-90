#!/usr/bin/env python3
"""Clean-room independent verifier for gov-pub-park-field-permit-book."""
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
    def fn_check_park(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        js = d.get("requests"); cs = d.get("requests_csv")
        if js is not None and cs is not None:
            return u.inv(tid, "bad_shape")
        if js is None and cs is None:
            return u.need(tid, ["requests"])
        cols = ("permit_id", "field", "date", "start_min", "end_min", "lighting", "resident", "coi")
        recs = []
        if cs is not None:
            got = u.parse_csv(cs, cols, 50)
            if got is None:
                return u.inv(tid, "bad_csv")
            for r in got:
                a = u.str_id(r[0], 40); b = u.str_id(r[1], 40); c = u.parse_date(r[2])
                s = u.csv_int(r[3], 0, 1440); e = u.csv_int(r[4], 0, 1440)
                l = u.csv_bool(r[5]); res = u.csv_bool(r[6]); coi = u.csv_bool(r[7])
                if (a is None or b is None or c is None or s is None or e is None
                        or e <= s or l is None or res is None or coi is None):
                    return u.inv(tid, "bad_row")
                recs.append((a, b, c, s, e, l, res, coi))
        else:
            if type(js) is not list or len(js) < 1 or len(js) > 50:
                return u.inv(tid, "bad_rows")
            need_keys = {"permit_id", "field", "date", "start_min", "end_min", "lighting", "resident", "coi"}
            for item in js:
                if type(item) is not dict or set(item.keys()) != need_keys:
                    return u.inv(tid, "bad_row")
                a = u.str_id(item["permit_id"], 40); b = u.str_id(item["field"], 40)
                c = u.parse_date(item["date"])
                s = u.int_in(item["start_min"], 0, 1440); e = u.int_in(item["end_min"], 0, 1440)
                l = item["lighting"]; res = item["resident"]; coi = item["coi"]
                if (a is None or b is None or c is None or s is None or e is None
                        or e <= s or type(l) is not bool or type(res) is not bool or type(coi) is not bool):
                    return u.inv(tid, "bad_row")
                recs.append((a, b, c, s, e, l, res, coi))
        for rec in recs:
            if rec[7] is False:
                return u.inv(tid, "missing_coi")
        by_slot = {}
        for rec in recs:
            by_slot.setdefault((rec[1], rec[2]), []).append((rec[3], rec[4]))
        for key in by_slot:
            arr = by_slot[key]; arr.sort(); prev_end = -1000
            for s, e in arr:
                if s < prev_end + 30:
                    return u.inv(tid, "overlap")
                prev_end = e
        fee = 0
        for rec in recs:
            minutes = rec[4] - rec[3]
            hourly = 2500 if rec[6] else 4000
            fee += u.div_he(hourly * minutes, 60)
            if rec[5]:
                fee += 1000
        return {"task_id": tid, "status": "valid", "permits": len(recs), "total_fee_cents": fee,
                "conflict_free": True, "coi_verified": True}

    def fn_check_parking(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        keys = ("retail_sqft", "restaurant_sqft", "office_sqft", "bedrooms", "shared_pct")
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        a = u.int_in(d["retail_sqft"], 0, 100000000)
        b = u.int_in(d["restaurant_sqft"], 0, 100000000)
        c = u.int_in(d["office_sqft"], 0, 100000000)
        e = u.int_in(d["bedrooms"], 0, 10000)
        f = u.int_in(d["shared_pct"], 0, 100)
        if a is None or b is None or c is None or e is None or f is None:
            return u.inv(tid, "bad_int")
        stalls = ((a + 249) // 250 if a else 0)
        stalls += ((b + 99) // 100 if b else 0)
        stalls += ((c + 299) // 300 if c else 0)
        stalls += e
        pct = 25 if f > 25 else f
        cut = u.div_he(stalls * pct, 100)
        net = stalls - cut
        ada = ((net + 49) // 50) if net else 0
        return {"task_id": tid, "status": "valid", "base_stalls": stalls, "reduction_pct_applied": pct,
                "reduced_stalls": net, "ada_stalls": ada, "total_stalls_min": net + ada}

    def fn_check_pcard(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        js = d.get("txns"); cs = d.get("txns_csv")
        if js is not None and cs is not None:
            return u.inv(tid, "bad_shape")
        if js is None and cs is None:
            return u.need(tid, ["txns"])
        cols = ("cardholder", "vendor", "date", "amount_cents", "mcc")
        recs = []
        if cs is not None:
            got = u.parse_csv(cs, cols, 50)
            if got is None:
                return u.inv(tid, "bad_csv")
            for r in got:
                a = u.str_id(r[0], 60); b = u.str_id(r[1], 60); c = u.parse_date(r[2])
                e = u.csv_int(r[3], 1, 100000000); raw_mcc = r[4]
                m = raw_mcc if (len(raw_mcc) == 4 and all("0" <= x <= "9" for x in raw_mcc)) else None
                if a is None or b is None or c is None or e is None or m is None:
                    return u.inv(tid, "bad_row")
                recs.append((a, b, c, e, m))
        else:
            if type(js) is not list or len(js) < 1 or len(js) > 50:
                return u.inv(tid, "bad_rows")
            need_keys = {"cardholder", "vendor", "date", "amount_cents", "mcc"}
            for item in js:
                if type(item) is not dict or set(item.keys()) != need_keys:
                    return u.inv(tid, "bad_row")
                a = u.str_id(item["cardholder"], 60); b = u.str_id(item["vendor"], 60)
                c = u.parse_date(item["date"]); e = u.int_in(item["amount_cents"], 1, 100000000)
                mv = item["mcc"]
                m = mv if (type(mv) is str and len(mv) == 4 and all("0" <= x <= "9" for x in mv)) else None
                if a is None or b is None or c is None or e is None or m is None:
                    return u.inv(tid, "bad_row")
                recs.append((a, b, c, e, m))
        blocked = {"5947", "7995", "7273"}
        for rec in recs:
            if rec[4] in blocked:
                return u.inv(tid, "blocked_mcc")
        limit = 50000
        for rec in recs:
            if rec[3] > limit:
                return u.inv(tid, "over_limit")
        by_pair = {}
        for rec in recs:
            by_pair.setdefault((rec[0], rec[1]), []).append((rec[2], rec[3]))
        for key in by_pair:
            arr = by_pair[key]; arr.sort(); n = len(arr)
            for i in range(n):
                acc = arr[i][1]
                for j2 in range(i + 1, n):
                    if (arr[j2][0] - arr[i][0]).days > 2:
                        break
                    acc += arr[j2][1]
                    if acc > limit:
                        return u.inv(tid, "split_buy")
        weekend = 0; amt = 0
        for rec in recs:
            amt += rec[3]
            if rec[2].weekday() >= 5:
                weekend += 1
        return {"task_id": tid, "status": "valid", "txn_count": len(recs), "total_cents": amt,
                "weekend_count": weekend}

    def fn_check_sec8(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        keys = ("monthly_income_cents", "deductions_cents", "contract_rent_cents", "utility_allowance_cents")
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        a = u.int_in(d["monthly_income_cents"], 0, 1000000000)
        b = u.int_in(d["deductions_cents"], 0, 1000000000)
        c = u.int_in(d["contract_rent_cents"], 1, 100000000)
        e = u.int_in(d["utility_allowance_cents"], 0, 100000000)
        if a is None or b is None or c is None or e is None:
            return u.inv(tid, "bad_int")
        adjusted = a - b
        if adjusted < 0:
            adjusted = 0
        ttp = u.div_he(adjusted * 30, 100)
        cap40 = u.div_he(a * 40, 100)
        gross = c + e
        if gross > cap40:
            return u.inv(tid, "over_cap")
        tenant = ttp - e
        if tenant < 0:
            tenant = 0
        if tenant > c:
            return u.inv(tid, "neg_hap")
        hap = c - tenant
        return {"task_id": tid, "status": "valid", "adjusted_income_cents": adjusted, "ttp_cents": ttp,
                "cap40_cents": cap40, "gross_rent_cents": gross, "tenant_rent_cents": tenant, "hap_cents": hap}

    def fn_check_plat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        keys = ("closure_error_ft100", "row_width_ft", "utility_easement_ft", "drainage_easement_ft", "parkland_sqft", "site_sqft")
        miss = [k for k in keys if k not in d or d[k] is None]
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

    CHECK_FNS = {
        "gov-pub-park-field-permit-book": fn_check_park,
        "gov-pub-parking-zoning-min-calc": fn_check_parking,
        "gov-pub-pcard-split-purchase-qa": fn_check_pcard,
        "gov-pub-pha-sec8-payment-std": fn_check_sec8,
        "gov-pub-plat-subdivision-check": fn_check_plat,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_pole(tid, d, u):
        from datetime import timedelta
        hdr = ("pid", "att", "cap", "sp", "use", "cost", "filed", "cplx")
        want = {"pid", "att", "cap", "sp", "use", "cost", "filed", "cplx"}
        vals = []
        if "apps_csv" in d:
            table = u.parse_csv(d.get("apps_csv"), hdr, 50)
            if table is None:
                return u.inv(tid, "bad_csv")
            if len(table) == 0:
                return u.inv(tid, "bad_rows")
            for row in table:
                pid = u.str_id(row[0], 80)
                if pid is None:
                    return u.inv(tid, "bad_id")
                att = u.csv_int(row[1], 0, 10000)
                if att is None:
                    return u.inv(tid, "bad_int")
                cap = u.csv_int(row[2], 1, 10000)
                if cap is None:
                    return u.inv(tid, "bad_int")
                sp = u.csv_int(row[3], 1, 1000000)
                if sp is None:
                    return u.inv(tid, "bad_int")
                use = u.csv_int(row[4], 1, 1000000)
                if use is None:
                    return u.inv(tid, "bad_int")
                cost = u.csv_int(row[5], 0, 1000000000)
                if cost is None:
                    return u.inv(tid, "bad_int")
                filed = u.parse_date(row[6])
                if filed is None:
                    return u.inv(tid, "bad_date")
                cplx = u.csv_bool(row[7])
                if cplx is None:
                    return u.inv(tid, "bad_bool")
                vals.append((pid, att, cap, sp, use, cost, filed, cplx))
        elif "apps" in d:
            raw = d.get("apps")
            if type(raw) is not list or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "bad_rows")
            for it in raw:
                if type(it) is not dict or set(it.keys()) != want:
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
                vals.append((pid, att, cap, sp, use, cost, filed, cplx))
        else:
            return u.need(tid, ["apps"])
        results = []
        sum_fee = 0
        n_over = 0
        for pid, att, cap, sp, use, cost, filed, cplx in vals:
            fee = u.div_he(sp * cost, use)
            flag = att >= cap
            sd = filed + timedelta(days=45 if cplx else 30)
            md = filed + timedelta(days=60)
            results.append({"pid": pid, "fee": fee, "over": flag,
                            "survey_due": sd.isoformat(), "make_ready_due": md.isoformat()})
            sum_fee += fee
            n_over += 1 if flag else 0
        return {"task_id": tid, "status": "valid", "results": results,
                "total_fee_cents": sum_fee, "overloaded": n_over}

    def fn_check_pollworker(tid, d, u):
        hdr = ("sid", "role", "party", "bi")
        want = {"sid", "role", "party", "bi"}
        min_c = u.int_in(d.get("min_clerks"), 1, 100)
        if min_c is None:
            return u.inv(tid, "bad_int")
        rows = []
        if "roster_csv" in d:
            table = u.parse_csv(d.get("roster_csv"), hdr, 200)
            if table is None:
                return u.inv(tid, "bad_csv")
            if len(table) == 0:
                return u.inv(tid, "bad_rows")
            for row in table:
                sid = u.str_id(row[0], 80)
                if sid is None:
                    return u.inv(tid, "bad_id")
                role = row[1]
                if role not in ("clerk", "inspector"):
                    return u.inv(tid, "bad_role")
                party = row[2]
                if party not in ("D", "R", "O"):
                    return u.inv(tid, "bad_party")
                bi = u.csv_bool(row[3])
                if bi is None:
                    return u.inv(tid, "bad_bool")
                rows.append((sid, role, party, bi))
        elif "roster" in d:
            raw = d.get("roster")
            if type(raw) is not list or len(raw) < 1 or len(raw) > 200:
                return u.inv(tid, "bad_rows")
            for it in raw:
                if type(it) is not dict or set(it.keys()) != want:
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
                rows.append((sid, role, party, bi))
        else:
            return u.need(tid, ["roster"])
        stats = {}
        for sid, role, party, bi in rows:
            if sid not in stats:
                stats[sid] = [0, 0, 0, 0, 0]
            s = stats[sid]
            s[0 if role == "clerk" else 1] += 1
            if party == "D":
                s[2] += 1
            elif party == "R":
                s[3] += 1
            if bi:
                s[4] += 1
        sites = []
        bad_sites = []
        for sid in sorted(stats):
            c, ins, dc, rc, bc = stats[sid]
            c_ok = c >= min_c
            i_ok = ins >= 1
            b_ok = bc >= 1
            bal_ok = dc >= 1 and rc >= 1 and abs(dc - rc) <= 1
            ok = c_ok and i_ok and b_ok and bal_ok
            sites.append({"sid": sid, "clerks": c, "inspectors": ins, "d": dc, "r": rc,
                          "bilingual": bc, "clerk_ok": c_ok, "inspector_ok": i_ok,
                          "bilingual_ok": b_ok, "balanced_ok": bal_ok, "compliant": ok})
            if not ok:
                bad_sites.append(sid)
        return {"task_id": tid, "status": "valid", "sites": sites,
                "compliant_count": len(sites) - len(bad_sites),
                "noncompliant": bad_sites, "workers": len(rows)}

    def fn_check_ballot(tid, d, u):
        need_keys = {"id", "iss", "cast", "spoil", "prov", "unused", "recv"}
        raw = d.get("precincts")
        if type(raw) is not list or len(raw) < 1 or len(raw) > 50:
            return u.inv(tid, "bad_rows")
        parsed = []
        for it in raw:
            if type(it) is not dict or set(it.keys()) != need_keys:
                return u.inv(tid, "bad_row")
            pid = u.str_id(it.get("id"), 80)
            if pid is None:
                return u.inv(tid, "bad_id")
            vals = []
            for k in ("iss", "cast", "spoil", "prov", "unused", "recv"):
                v = u.int_in(it.get(k), 0, 10000000)
                if v is None:
                    return u.inv(tid, "bad_int")
                vals.append(v)
            parsed.append((pid, vals))
        out = []
        flagged = []
        for pid, vals in parsed:
            iss, cast, spoil, prov, unused, recv = vals
            comp = cast + spoil + prov + unused
            var = iss - comp
            stock_var = recv - iss
            ok = var == 0 and stock_var == 0
            out.append({"id": pid, "sum": comp, "var": var, "stock_var": stock_var, "ok": ok})
            if not ok:
                flagged.append(pid)
        return {"task_id": tid, "status": "valid", "precincts": out,
                "flagged": sorted(flagged), "all_balanced": len(flagged) == 0}

    def fn_check_wage(tid, d, u):
        hdr = ("wid", "cls", "base", "health", "pen", "hrs", "wd")
        want = {"wid", "cls", "base", "health", "pen", "hrs", "wd"}
        rows = []
        if "payroll_csv" in d:
            table = u.parse_csv(d.get("payroll_csv"), hdr, 50)
            if table is None:
                return u.inv(tid, "bad_csv")
            if len(table) == 0:
                return u.inv(tid, "bad_rows")
            for row in table:
                wid = u.str_id(row[0], 80)
                if wid is None:
                    return u.inv(tid, "bad_id")
                cls = row[1]
                if cls not in ("journey", "apprentice"):
                    return u.inv(tid, "bad_class")
                base = u.csv_int(row[2], 0, 100000000)
                if base is None:
                    return u.inv(tid, "bad_int")
                health = u.csv_int(row[3], 0, 10000000000)
                if health is None:
                    return u.inv(tid, "bad_int")
                pen = u.csv_int(row[4], 0, 10000000000)
                if pen is None:
                    return u.inv(tid, "bad_int")
                hrs = u.csv_int(row[5], 1, 100000)
                if hrs is None:
                    return u.inv(tid, "bad_int")
                wd = u.csv_int(row[6], 0, 1000000000)
                if wd is None:
                    return u.inv(tid, "bad_int")
                rows.append((wid, cls, base, health, pen, hrs, wd))
        elif "payroll" in d:
            raw = d.get("payroll")
            if type(raw) is not list or len(raw) < 1 or len(raw) > 50:
                return u.inv(tid, "bad_rows")
            for it in raw:
                if type(it) is not dict or set(it.keys()) != want:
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

    def fn_check_commservice(tid, d, u):
        hdr = ("site", "day", "hrs")
        want = {"site", "day", "hrs"}
        total_ordered = u.int_in(d.get("hours"), 1, 10000)
        if total_ordered is None:
            return u.inv(tid, "bad_int")
        due = u.parse_date(d.get("due"))
        if due is None:
            return u.inv(tid, "bad_date")
        raw_codes = d.get("codes")
        if type(raw_codes) is not list or len(raw_codes) < 1 or len(raw_codes) > 20:
            return u.inv(tid, "bad_codes")
        valid_codes = []
        for c in raw_codes:
            cid = u.str_id(c, 80)
            if cid is None:
                return u.inv(tid, "bad_id")
            valid_codes.append(cid)
        allowed_sites = set(valid_codes)
        rows = []
        if "entries_csv" in d:
            table = u.parse_csv(d.get("entries_csv"), hdr, 100)
            if table is None:
                return u.inv(tid, "bad_csv")
            if len(table) == 0:
                return u.inv(tid, "bad_rows")
            for row in table:
                site = u.str_id(row[0], 80)
                if site is None:
                    return u.inv(tid, "bad_id")
                day = u.parse_date(row[1])
                if day is None:
                    return u.inv(tid, "bad_date")
                h = u.csv_int(row[2], 0, 24)
                if h is None:
                    return u.inv(tid, "bad_int")
                if site not in allowed_sites:
                    return u.inv(tid, "bad_site")
                rows.append((site, day, h))
        elif "entries" in d:
            raw = d.get("entries")
            if type(raw) is not list or len(raw) < 1 or len(raw) > 100:
                return u.inv(tid, "bad_rows")
            for it in raw:
                if type(it) is not dict or set(it.keys()) != want:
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
                if site not in allowed_sites:
                    return u.inv(tid, "bad_site")
                rows.append((site, day, h))
        else:
            return u.need(tid, ["entries"])
        by_day = {}
        for site, day, h in rows:
            by_day[day] = by_day.get(day, 0) + h
        daily = []
        total_cred = 0
        latest_day = None
        for day in sorted(by_day):
            claimed = by_day[day]
            cred = min(claimed, 8)
            daily.append({"day": day.isoformat(), "claimed": claimed, "credited": cred})
            total_cred += cred
            latest_day = day
        remaining = total_ordered - total_cred
        if remaining < 0:
            remaining = 0
        deadline_met = latest_day <= due
        return {"task_id": tid, "status": "valid", "daily": daily,
                "credited": total_cred, "remaining": remaining,
                "latest": latest_day.isoformat(), "deadline_met": deadline_met,
                "compliant": total_cred >= total_ordered and deadline_met}

    CHECK_FNS = {
        "gov-pub-pole-attach-makeready": fn_check_pole,
        "gov-pub-pollworker-bipartisan-grid": fn_check_pollworker,
        "gov-pub-precinct-ballot-reconcile": fn_check_ballot,
        "gov-pub-prevailing-wage-fringe-qa": fn_check_wage,
        "gov-pub-probation-comm-service": fn_check_commservice,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_sunshine(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("notice_hours", "posted_date", "meeting_date", "quorum_present", "quorum_required")
        absent = [k for k in keys if k not in d]
        if absent:
            return u.need(tid, absent)
        nh = u.int_in(d.get("notice_hours"), 1, 1000)
        if nh != 48 and nh != 72:
            return u.inv(tid, "bad_input")
        start = u.parse_date(d.get("posted_date"))
        end = u.parse_date(d.get("meeting_date"))
        if start is None or end is None:
            return u.inv(tid, "bad_input")
        qp = u.int_in(d.get("quorum_present"), 0, 10000)
        qr = u.int_in(d.get("quorum_required"), 1, 10000)
        if qp is None or qr is None:
            return u.inv(tid, "bad_input")
        holidays_raw = d.get("holidays", [])
        if not isinstance(holidays_raw, list):
            return u.inv(tid, "bad_input")
        blocked = set()
        for raw in holidays_raw:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_date(raw)
            if parsed is None:
                return u.inv(tid, "bad_input")
            blocked.add(parsed)
        import datetime
        count = 0
        day = start
        while day < end:
            if day.weekday() <= 4 and day not in blocked:
                count += 1
            day = datetime.date.fromordinal(day.toordinal() + 1)
        hrs = count * 24
        qok = qp >= qr
        return {"task_id": tid, "status": "valid", "compliant": bool(hrs >= nh and qok), "notice_hours": hrs, "quorum_ok": bool(qok)}

    def fn_check_millage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "tax_year" not in d:
            missing.append("tax_year")
        if "parcels" not in d and "parcels_csv" not in d:
            missing.append("parcels")
        if missing:
            return u.need(tid, missing)
        yr = u.int_in(d.get("tax_year"), 1900, 3000)
        if yr is None:
            return u.inv(tid, "bad_input")
        parsed_rows = []
        if "parcels_csv" in d:
            text = d.get("parcels_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(text, ("parcel_id", "assessed_dollars", "homestead_exemption", "veteran_exemption", "city_mills", "county_mills", "school_mills"), 50)
            if table is None:
                return u.inv(tid, "bad_input")
            for rec in table:
                if not isinstance(rec, list) or len(rec) < 7:
                    return u.inv(tid, "bad_input")
                if u.str_id(rec[0]) is None:
                    return u.inv(tid, "bad_input")
                nums = []
                for idx in range(1, 7):
                    n = u.csv_int(rec[idx], 0, 1000000000000)
                    if n is None:
                        return u.inv(tid, "bad_input")
                    nums.append(n)
                parsed_rows.append(nums)
        else:
            items = d.get("parcels")
            if not isinstance(items, list):
                return u.inv(tid, "bad_input")
            for rec in items:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                if u.str_id(rec.get("parcel_id")) is None:
                    return u.inv(tid, "bad_input")
                nums = []
                for key in ("assessed_dollars", "homestead_exemption", "veteran_exemption", "city_mills", "county_mills", "school_mills"):
                    n = u.int_in(rec.get(key), 0, 1000000000000)
                    if n is None:
                        return u.inv(tid, "bad_input")
                    nums.append(n)
                parsed_rows.append(nums)
        cents = 0
        n_rows = 0
        for nums in parsed_rows:
            base = nums[0] - nums[1] - nums[2]
            if base < 0:
                base = 0
            rate = nums[3] + nums[4] + nums[5]
            cents += u.div_he(base * rate, 10)
            n_rows += 1
        return {"task_id": tid, "status": "valid", "parcel_count": n_rows, "total_tax_cents": cents}

    def fn_check_tif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "tif_rate_mills" not in d:
            missing.append("tif_rate_mills")
        if "parcels" not in d and "parcels_csv" not in d:
            missing.append("parcels")
        if missing:
            return u.need(tid, missing)
        rate_mills = u.int_in(d.get("tif_rate_mills"), 0, 1000000)
        if rate_mills is None:
            return u.inv(tid, "bad_input")
        pairs = []
        if "parcels_csv" in d:
            raw = d.get("parcels_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, ("parcel_id", "base_eav", "current_eav"), 50)
            if table is None:
                return u.inv(tid, "bad_input")
            for rec in table:
                if not isinstance(rec, list) or len(rec) < 3:
                    return u.inv(tid, "bad_input")
                if u.str_id(rec[0]) is None:
                    return u.inv(tid, "bad_input")
                b = u.csv_int(rec[1], 0, 1000000000000)
                c = u.csv_int(rec[2], 0, 1000000000000)
                if b is None or c is None:
                    return u.inv(tid, "bad_input")
                pairs.append((b, c))
        else:
            items = d.get("parcels")
            if not isinstance(items, list):
                return u.inv(tid, "bad_input")
            for rec in items:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                if u.str_id(rec.get("parcel_id")) is None:
                    return u.inv(tid, "bad_input")
                b = u.int_in(rec.get("base_eav"), 0, 1000000000000)
                c = u.int_in(rec.get("current_eav"), 0, 1000000000000)
                if b is None or c is None:
                    return u.inv(tid, "bad_input")
                pairs.append((b, c))
        total_inc = 0
        total_cents = 0
        for b, c in pairs:
            delta = c - b
            if delta < 0:
                delta = 0
            total_inc += delta
            total_cents += u.div_he(delta * rate_mills, 10)
        return {"task_id": tid, "status": "valid", "parcel_count": len(pairs), "total_incremental_eav": total_inc, "total_tax_cents": total_cents}

    def fn_check_hos(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "as_of_date" not in d:
            missing.append("as_of_date")
        if "cycle_cap" not in d:
            missing.append("cycle_cap")
        if "drivers" not in d and "drivers_csv" not in d:
            missing.append("drivers")
        if missing:
            return u.need(tid, missing)
        cutoff = u.parse_date(d.get("as_of_date"))
        limit = u.int_in(d.get("cycle_cap"), 1, 200)
        if cutoff is None or (limit != 60 and limit != 70):
            return u.inv(tid, "bad_input")
        entries = []
        if "drivers_csv" in d:
            raw = d.get("drivers_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, ("driver_id", "cdl_expiry", "med_expiry", "drive_hours", "off_duty_hours", "cycle_hours"), 50)
            if table is None:
                return u.inv(tid, "bad_input")
            for rec in table:
                if not isinstance(rec, list) or len(rec) < 6:
                    return u.inv(tid, "bad_input")
                if u.str_id(rec[0]) is None:
                    return u.inv(tid, "bad_input")
                cdl = u.parse_date(rec[1])
                med = u.parse_date(rec[2])
                drv = u.csv_int(rec[3], 0, 24)
                rest = u.csv_int(rec[4], 0, 24)
                cyc = u.csv_int(rec[5], 0, 200)
                if cdl is None or med is None or drv is None or rest is None or cyc is None:
                    return u.inv(tid, "bad_input")
                entries.append((cdl, med, drv, rest, cyc))
        else:
            items = d.get("drivers")
            if not isinstance(items, list):
                return u.inv(tid, "bad_input")
            for rec in items:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                if u.str_id(rec.get("driver_id")) is None:
                    return u.inv(tid, "bad_input")
                cdl = u.parse_date(rec.get("cdl_expiry"))
                med = u.parse_date(rec.get("med_expiry"))
                drv = u.int_in(rec.get("drive_hours"), 0, 24)
                rest = u.int_in(rec.get("off_duty_hours"), 0, 24)
                cyc = u.int_in(rec.get("cycle_hours"), 0, 200)
                if cdl is None or med is None or drv is None or rest is None or cyc is None:
                    return u.inv(tid, "bad_input")
                entries.append((cdl, med, drv, rest, cyc))
        good = 0
        for cdl, med, drv, rest, cyc in entries:
            if cdl >= cutoff and med >= cutoff and drv <= 10 and rest >= 8 and cyc <= limit:
                good += 1
        return {"task_id": tid, "status": "valid", "driver_count": len(entries), "compliant_count": good, "all_compliant": bool(good == len(entries))}

    def fn_check_trees(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        if "threshold_dbh" not in d:
            missing.append("threshold_dbh")
        if "fee_cents_per_inch" not in d:
            missing.append("fee_cents_per_inch")
        if "trees" not in d and "trees_csv" not in d:
            missing.append("trees")
        if missing:
            return u.need(tid, missing)
        th = u.int_in(d.get("threshold_dbh"), 1, 200)
        rate = u.int_in(d.get("fee_cents_per_inch"), 0, 100000000)
        if th is None or rate is None:
            return u.inv(tid, "bad_input")
        entries = []
        if "trees_csv" in d:
            raw = d.get("trees_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            table = u.parse_csv(raw, ("species", "dbh_tenths", "condition"), 50)
            if table is None:
                return u.inv(tid, "bad_input")
            for rec in table:
                if not isinstance(rec, list) or len(rec) < 3:
                    return u.inv(tid, "bad_input")
                if u.str_id(rec[0]) is None:
                    return u.inv(tid, "bad_input")
                dbh = u.csv_int(rec[1], 0, 2000)
                cond = rec[2]
                if dbh is None or not isinstance(cond, str) or cond not in ("good", "fair", "poor"):
                    return u.inv(tid, "bad_input")
                entries.append((dbh, cond))
        else:
            rows = d.get("trees")
            if not isinstance(rows, list):
                return u.inv(tid, "bad_input")
            for rec in rows:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_input")
                if u.str_id(rec.get("species")) is None:
                    return u.inv(tid, "bad_input")
                dbh = u.int_in(rec.get("dbh_tenths"), 0, 2000)
                cond = rec.get("condition")
                if dbh is None or not isinstance(cond, str) or cond not in ("good", "fair", "poor"):
                    return u.inv(tid, "bad_input")
                entries.append((dbh, cond))
        cutoff = th * 10
        cnt = 0
        cal = 0
        for dbh, cond in entries:
            if cond in ("good", "fair") and dbh >= cutoff:
                cnt += 1
                cal += (dbh + 9) // 10
        return {"task_id": tid, "status": "valid", "protected_count": cnt, "total_caliper_inches": cal, "total_fee_cents": cal * rate}

    CHECK_FNS = {
        "gov-pub-sunshine-agenda-posting": fn_check_sunshine,
        "gov-pub-tax-millage-levy-roll": fn_check_millage,
        "gov-pub-tif-district-eav-capture": fn_check_tif,
        "gov-pub-transit-cdl-hos-split": fn_check_hos,
        "gov-pub-tree-removal-dbh-mitig": fn_check_trees,
    }
    return CHECK_FNS


def _init_b3():
    T1 = "gov-pub-warrant-return-deadline"

    T2 = "gov-pub-wastewater-npdes-dmr"

    T3 = "gov-pub-water-ccr-epa-mcl-qa"

    T4 = "gov-pub-water-sewer-tap-impact"

    T5 = "gov-pub-zoning-300ft-abutter-list"

    def fn_check_warrant(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("id", "issued_date", "executed_date", "return_date", "inventory")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["id"], cap=80) is None:
            return u.inv(tid, "bad_input")
        it = d["inventory"]
        if not (type(it) is str and 0 < len(it.strip()) and len(it) <= 80):
            return u.inv(tid, "bad_input")
        dates = [u.parse_date(d[k]) for k in ("issued_date", "executed_date", "return_date")]
        if any(x is None for x in dates):
            return u.inv(tid, "bad_input")
        ed = (dates[1] - dates[0]).days
        rd = (dates[2] - dates[1]).days
        ok = (ed >= 0) and (ed <= 10) and (rd >= 0) and (rd <= 10)
        return {"task_id": tid, "status": "valid", "exec_days": ed, "return_days": rd, "timely": ok}

    def fn_check_npdes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("id", "lim_bod", "lim_tss", "lim_ecoli", "bod", "tss", "ecoli")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["id"], cap=80) is None:
            return u.inv(tid, "bad_input")
        lim = []
        for k in ("lim_bod", "lim_tss", "lim_ecoli"):
            v = u.int_in(d[k], 0, 100000)
            if v is None:
                return u.inv(tid, "bad_input")
            lim.append(v)
        data = []
        for k in ("bod", "tss", "ecoli"):
            a = d[k]
            if not (type(a) is list and 1 <= len(a) <= 31):
                return u.inv(tid, "bad_input")
            row = []
            for x in a:
                if type(x) is not int:
                    return u.inv(tid, "bad_input")
                v = u.int_in(x, 0, 100000)
                if v is None:
                    return u.inv(tid, "bad_input")
                row.append(v)
            data.append(row)
        bod, tss, eco = data
        b_avg = u.div_he(sum(bod), len(bod))
        t_avg = u.div_he(sum(tss), len(tss))
        n = len(eco)
        prod = 1
        for x in eco:
            prod *= x
        geo = 0
        if prod > 0:
            hi = 1
            while hi ** n <= prod:
                hi = hi * 2
            lo = 0
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if mid ** n <= prod:
                    lo = mid
                else:
                    hi = mid
            geo = lo
        bmax, tmax, emax = max(bod), max(tss), max(eco)
        return {
            "task_id": tid, "status": "valid", "bod_avg": b_avg, "tss_avg": t_avg,
            "ecoli_geo": geo, "bod_max": bmax, "tss_max": tmax, "ecoli_max": emax,
            "bod_over": (b_avg > lim[0]) or (bmax > lim[0]),
            "tss_over": (t_avg > lim[1]) or (tmax > lim[1]),
            "ecoli_over": emax > lim[2],
        }

    def fn_check_ccr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("id", "contaminant", "mcl")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d["id"], cap=80) is None or u.str_id(d["contaminant"], cap=40) is None:
            return u.inv(tid, "bad_input")
        mcl = u.int_in(d["mcl"], 0, 100000)
        if mcl is None:
            return u.inv(tid, "bad_input")
        vals = []
        if d.get("samples_csv") is not None:
            raw = d["samples_csv"]
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("v",), max_rows=50)
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 31:
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 1 or type(r[0]) is not str:
                    return u.inv(tid, "bad_input")
                v = u.csv_int(r[0], 0, 100000)
                if v is None:
                    return u.inv(tid, "bad_input")
                vals.append(v)
        elif d.get("samples") is not None:
            arr = d["samples"]
            if type(arr) is not list or len(arr) < 1 or len(arr) > 31:
                return u.inv(tid, "bad_input")
            for x in arr:
                if type(x) is not int:
                    return u.inv(tid, "bad_input")
                v = u.int_in(x, 0, 100000)
                if v is None:
                    return u.inv(tid, "bad_input")
                vals.append(v)
        else:
            return u.need(tid, ["samples", "samples_csv"])
        n = len(vals)
        s = sorted(vals)
        rank = (9 * n + 9) // 10
        rank = max(1, min(n, rank))
        p90 = s[rank - 1]
        mx = s[-1]
        return {
            "task_id": tid, "status": "valid", "min": s[0], "max": mx,
            "avg": u.div_he(sum(vals), n), "p90": p90,
            "mcl_exceed": mx > mcl, "p90_exceed": p90 > mcl,
            "tier": 1 if mx > mcl else (2 if p90 > mcl else 0),
        }

    def fn_check_tap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("id", "meter_eighths", "rate_cents")
        miss = [k for k in req if d.get(k) is None]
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

    def fn_check_zoning(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("id", "radius", "notice_date", "hearing_date", "lead_min", "rows")
        miss = [k for k in req if d.get(k) is None]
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
        if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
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
                if a == "":
                    missing_apn += 1
            addr = r.get("addr")
            if type(addr) is not str:
                return u.inv(tid, "bad_input")
            ad = addr.strip()
            if ad == "" or len(ad) > 120:
                return u.inv(tid, "bad_input")
            seen.add(ad.lower())
        lead = (hd - nd).days
        return {"task_id": tid, "status": "valid", "unique_notices": len(seen), "missing_apn": missing_apn, "lead_days": lead, "timely": lead >= lmin}

    CHECK_FNS = {T1: fn_check_warrant, T2: fn_check_npdes, T3: fn_check_ccr, T4: fn_check_tap, T5: fn_check_zoning}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Parks & rec field/pavilion permit requests CSV to conflict-free & resident fee": "gov-pub-park-field-permit-book",
  "Mixed-use development sqft/unit schedule + city parking code to stall minimum": "gov-pub-parking-zoning-min-calc",
  "Agency P-Card transactions CSV to split-purchase evasion & weekend MCC audit": "gov-pub-pcard-split-purchase-qa",
  "PHA Housing Choice Voucher family income, unit rent & utility to HAP/30%-40%": "gov-pub-pha-sec8-payment-std",
  "Preliminary/final subdivision plat submittal to ROW, easement & monument QA": "gov-pub-plat-subdivision-check",
  "Utility/broadband pole-attachment application CSV to FCC OTMR timeline & fee": "gov-pub-pole-attach-makeready",
  "Election poll-worker roster CSV + precinct staffing rules to bipartisan grid": "gov-pub-pollworker-bipartisan-grid",
  "Precinct pollbook check-ins, provisional logs & scanner tapes to ballot tie-out": "gov-pub-precinct-ballot-reconcile",
  "Certified payroll WH-347 + bona-fide fringe benefits CSV to apprentice & rate": "gov-pub-prevailing-wage-fringe-qa",
  "Probation community-service agency sign-in sheets CSV to court-ordered balance": "gov-pub-probation-comm-service",
  "Municipal board meeting timestamps & agenda notices to 48/72h Sunshine audit": "gov-pub-sunshine-agenda-posting",
  "County parcel assessed values, exemptions & district mill rates to tax roll CSV": "gov-pub-tax-millage-levy-roll",
  "TIF district parcel base-year EAV vs current EAV CSV to tax-increment capture": "gov-pub-tif-district-eav-capture",
  "Municipal bus/transit driver shifts & CDL med-card CSV to FMCSA HOS/expiry": "gov-pub-transit-cdl-hos-split",
  "Arborist site survey CSV (species, DBH inches, condition) to tree mitigation fee": "gov-pub-tree-removal-dbh-mitig",
  "Issued search warrants + execution/return timestamps to statutory 10-day QA": "gov-pub-warrant-return-deadline",
  "Wastewater plant daily BOD/TSS/ammonia lab logs to NPDES monthly DMR averages": "gov-pub-wastewater-npdes-dmr",
  "Municipal drinking-water lab sample CSV to EPA CCR min/max/avg & MCL check": "gov-pub-water-ccr-epa-mcl-qa",
  "New development meter size & fixture-unit count to water/sewer impact fees": "gov-pub-water-sewer-tap-impact",
  "Variance/CUP GIS abutter parcel buffer export to certified-mail notice & QA": "gov-pub-zoning-300ft-abutter-list"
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
    if len(st) <= 30 and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.split("\n")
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
    body = lines[2:] if len(lines) >= 2 else []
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
        return ["FIX: bad JSON."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: bad JSON."]
    if type(out) is not dict:
        return ["FIX: bad JSON."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if wf_bad not in VERIFIERS:
                return [f"FIX: unknown workflow '{wf_bad}'. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return [f"FIX: wrong workflow '{tid}'; match the Subject line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        return ["FIX: extracted fields disagree with the request memo. Check every field name, integer, boolean, list, and string value."]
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
