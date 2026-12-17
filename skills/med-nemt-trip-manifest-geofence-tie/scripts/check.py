#!/usr/bin/env python3
"""Clean-room independent verifier for med-nemt-trip-manifest-geofence-tie."""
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
  "med-nemt-trip-manifest-geofence-tie": "med-nemt-trip-manifest-geofence-tie",
  "med-nhsn-clabsi-cauti-rate-calc": "med-nhsn-clabsi-cauti-rate-calc",
  "med-niosh-hd-usp800-cstd-compliance": "med-niosh-hd-usp800-cstd-compliance",
  "med-npi-luhn-80840-check-digit": "med-npi-luhn-80840-check-digit",
  "med-npi-nppes-entity-taxonomy-tie": "med-npi-nppes-entity-taxonomy-tie",
  "med-nppes-bulk-delta-audit": "med-nppes-bulk-delta-audit",
  "med-nsa-balance-bill-ban-check": "med-nsa-balance-bill-ban-check",
  "med-nsa-good-faith-estimate-math": "med-nsa-good-faith-estimate-math",
  "med-nsa-idr-timeline-batch-calc": "med-nsa-idr-timeline-batch-calc",
  "med-nsa-qpa-median-rate-calc": "med-nsa-qpa-median-rate-calc",
  "med-oncology-chemo-admin-96413-tie": "med-oncology-chemo-admin-96413-tie",
  "med-opioid-mme-daily-patient-sum": "med-opioid-mme-daily-patient-sum",
  "med-opps-apc-status-ind-math": "med-opps-apc-status-ind-math",
  "med-opps-comprehensive-j1-bundle": "med-opps-comprehensive-j1-bundle",
  "med-or-block-utilization-turnover": "med-or-block-utilization-turnover",
  "med-ortho-banding-monthly-install": "med-ortho-banding-monthly-install",
  "med-osha-300-300a-clinic-injury-log": "med-osha-300-300a-clinic-injury-log",
  "med-oxygen-e1390-36mo-cap-tracker": "med-oxygen-e1390-36mo-cap-tracker",
  "med-patient-credit-refund-queue": "med-patient-credit-refund-queue",
  "med-patient-estimator-price-list": "med-patient-estimator-price-list"
}
REQ_FIELDS = {
  "med-nemt-trip-manifest-geofence-tie": [
    "plat",
    "plon",
    "dlat",
    "dlon",
    "ilat",
    "ilon",
    "clat",
    "clon",
    "rad",
    "shr",
    "rate",
    "bill"
  ],
  "med-nhsn-clabsi-cauti-rate-calc": [
    "unit"
  ],
  "med-niosh-hd-usp800-cstd-compliance": [
    "ndc",
    "grp",
    "cstd",
    "spill",
    "ppe"
  ],
  "med-npi-luhn-80840-check-digit": [
    "batch"
  ],
  "med-npi-nppes-entity-taxonomy-tie": [
    "npi",
    "etype",
    "tax",
    "deact"
  ],
  "med-nppes-bulk-delta-audit": [
    "nppes"
  ],
  "med-nsa-balance-bill-ban-check": [
    "pos",
    "rev",
    "spec",
    "fin",
    "pin",
    "billed",
    "share"
  ],
  "med-nsa-good-faith-estimate-math": [
    "primary",
    "coprov",
    "fac_cents",
    "billed_cents"
  ],
  "med-nsa-idr-timeline-batch-calc": [
    "claims"
  ],
  "med-nsa-qpa-median-rate-calc": [
    "cpt",
    "msa",
    "spec",
    "bp",
    "contracts"
  ],
  "med-oncology-chemo-admin-96413-tie": [
    "drug",
    "start_min",
    "stop_min"
  ],
  "med-opioid-mme-daily-patient-sum": [
    "patient",
    "rx"
  ],
  "med-opps-apc-status-ind-math": [
    "claim",
    "lines"
  ],
  "med-opps-comprehensive-j1-bundle": [
    "claim",
    "lines"
  ],
  "med-or-block-utilization-turnover": [
    "service",
    "block",
    "cases"
  ],
  "med-ortho-banding-monthly-install": [
    "request_id",
    "lifetime_max_cents",
    "banding_pct",
    "months"
  ],
  "med-osha-300-300a-clinic-injury-log": [
    "request_id",
    "cases",
    "hours_worked"
  ],
  "med-oxygen-e1390-36mo-cap-tracker": [
    "request_id",
    "month",
    "rental_cents",
    "contents_cents"
  ],
  "med-patient-credit-refund-queue": [
    "request_id",
    "guarantor_id",
    "encounters"
  ],
  "med-patient-estimator-price-list": [
    "request_id",
    "provider_id"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-nemt-trip-manifest-geofence-tie": [
    "bill",
    "clat",
    "clon",
    "dlat",
    "dlon",
    "ilat",
    "ilon",
    "plat",
    "plon",
    "rad",
    "rate",
    "shr"
  ],
  "med-nhsn-clabsi-cauti-rate-calc": [
    "rows",
    "rows_csv",
    "unit"
  ],
  "med-niosh-hd-usp800-cstd-compliance": [
    "cstd",
    "grp",
    "ndc",
    "ppe",
    "spill"
  ],
  "med-npi-luhn-80840-check-digit": [
    "batch",
    "npis",
    "npis_csv"
  ],
  "med-npi-nppes-entity-taxonomy-tie": [
    "deact",
    "etype",
    "npi",
    "tax"
  ],
  "med-nppes-bulk-delta-audit": [
    "nppes",
    "roster",
    "roster_csv"
  ],
  "med-nsa-balance-bill-ban-check": [
    "billed",
    "fin",
    "pin",
    "pos",
    "rev",
    "share",
    "spec"
  ],
  "med-nsa-good-faith-estimate-math": [
    "billed_cents",
    "coprov",
    "fac_cents",
    "primary"
  ],
  "med-nsa-idr-timeline-batch-calc": [
    "claims"
  ],
  "med-nsa-qpa-median-rate-calc": [
    "bp",
    "contracts",
    "cpt",
    "msa",
    "spec"
  ],
  "med-oncology-chemo-admin-96413-tie": [
    "drug",
    "seq_count",
    "start_min",
    "stop_min"
  ],
  "med-opioid-mme-daily-patient-sum": [
    "patient",
    "rx",
    "threshold_x100"
  ],
  "med-opps-apc-status-ind-math": [
    "claim",
    "lines"
  ],
  "med-opps-comprehensive-j1-bundle": [
    "claim",
    "lines"
  ],
  "med-or-block-utilization-turnover": [
    "block",
    "cases",
    "service"
  ],
  "med-ortho-banding-monthly-install": [
    "banding_pct",
    "lifetime_max_cents",
    "months",
    "request_id"
  ],
  "med-osha-300-300a-clinic-injury-log": [
    "cases",
    "hours_worked",
    "request_id"
  ],
  "med-oxygen-e1390-36mo-cap-tracker": [
    "contents_cents",
    "month",
    "rental_cents",
    "request_id"
  ],
  "med-patient-credit-refund-queue": [
    "encounters",
    "guarantor_id",
    "request_id"
  ],
  "med-patient-estimator-price-list": [
    "items",
    "items_csv",
    "provider_id",
    "request_id"
  ]
}.items()}
CSV_MODES = {
  "med-nhsn-clabsi-cauti-rate-calc": [
    "rows",
    "rows_csv"
  ],
  "med-npi-luhn-80840-check-digit": [
    "npis",
    "npis_csv"
  ],
  "med-nppes-bulk-delta-audit": [
    "roster",
    "roster_csv"
  ],
  "med-patient-estimator-price-list": [
    "items",
    "items_csv"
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
    def fn_check_nemt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        keys = ("plat", "plon", "dlat", "dlon", "ilat", "ilon", "clat", "clon", "rad", "shr", "rate", "bill")
        missing = sorted([k for k in keys if k not in d])
        if missing:
            return u.need(tid, missing)
        vals = []
        for k in keys:
            if k in ("plat", "dlat", "ilat", "clat"):
                vals.append(u.int_in(d[k], -900000, 900000))
            elif k in ("plon", "dlon", "ilon", "clon"):
                vals.append(u.int_in(d[k], -1800000, 1800000))
            elif k == "rad":
                vals.append(u.int_in(d[k], 1, 5000))
            elif k == "shr":
                vals.append(u.int_in(d[k], 0, 20))
            elif k == "rate":
                vals.append(u.int_in(d[k], 0, 100000))
            else:
                vals.append(u.int_in(d[k], 0, 10000000))
        if any(v is None for v in vals):
            return u.inv(tid, "bad_field")
        plat, plon, dlat, dlon, ilat, ilon, clat, clon, rad, shr, rate, bill = vals
        import math
        q1 = (plon - ilon) ** 2 + (plat - ilat) ** 2
        q2 = (dlon - clon) ** 2 + (dlat - clat) ** 2
        q3 = (dlon - plon) ** 2 + (dlat - plat) ** 2
        pickup_ok = (math.isqrt(q1) * 11132 // 1000) <= rad
        dropoff_ok = (math.isqrt(q2) * 11132 // 1000) <= rad
        loaded = math.isqrt(q3) * 11132 // 1000
        expected = (loaded * rate) // 1609
        diff = bill - expected
        return {
            "task_id": tid,
            "status": "valid",
            "pickup_ok": pickup_ok,
            "dropoff_ok": dropoff_ok,
            "loaded_meters": loaded,
            "expected_cents": expected,
            "vendor_cents": bill,
            "diff_cents": diff,
            "reconciled": diff == 0,
            "shared_ride": shr > 0,
        }

    def fn_check_nhsn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        if "unit" not in d:
            return u.need(tid, ["unit"])
        if "rows_csv" not in d and "rows" not in d:
            return u.need(tid, ["rows", "rows_csv"])
        if u.str_id(d["unit"], 40) is None:
            return u.inv(tid, "bad_field")
        data = []
        if "rows_csv" in d:
            raw = d["rows_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(raw, ("d", "p", "e", "x"), max_rows=50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_field")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_field")
                a = u.csv_int(row[0], 1, 1000000)
                b = u.csv_int(row[1], 1, 1000000)
                c = u.csv_int(row[2], 0, 1000000)
                e = u.csv_int(row[3], 1, 1000000)
                if a is None or b is None or c is None or e is None:
                    return u.inv(tid, "bad_field")
                data.append([a, b, c, e])
        else:
            raw = d["rows"]
            if not isinstance(raw, list) or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_field")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_field")
                for k in ("d", "p", "e", "x"):
                    if k not in it:
                        return u.inv(tid, "bad_field")
                a = u.int_in(it["d"], 1, 1000000)
                b = u.int_in(it["p"], 1, 1000000)
                c = u.int_in(it["e"], 0, 1000000)
                e = u.int_in(it["x"], 1, 1000000)
                if a is None or b is None or c is None or e is None:
                    return u.inv(tid, "bad_field")
                data.append([a, b, c, e])
        dev = sum(r[0] for r in data)
        pat = sum(r[1] for r in data)
        evt = sum(r[2] for r in data)
        exp = sum(r[3] for r in data)
        return {
            "task_id": tid,
            "status": "valid",
            "device_days": dev,
            "patient_days": pat,
            "events": evt,
            "expected": exp,
            "utilization_bp": u.div_he(dev * 10000, pat),
            "rate_per_1000_x100": u.div_he(evt * 100000, dev),
            "expected_rate_x100": u.div_he(exp * 100000, dev),
            "sir_x100": u.div_he(evt * 100, exp),
            "exceeds_expected": evt > exp,
            "row_count": len(data),
        }

    def fn_check_niosh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        fs = ("ndc", "grp", "cstd", "spill", "ppe")
        miss = sorted([f for f in fs if f not in d])
        if miss:
            return u.need(tid, miss)
        raw = d["ndc"]
        if not isinstance(raw, str):
            return u.inv(tid, "bad_field")
        digits = raw.replace("-", "")
        if len(digits) != 11 or not all(ch in "0123456789" for ch in digits):
            return u.inv(tid, "bad_field")
        g = u.int_in(d["grp"], 1, 3)
        if g is None or not isinstance(d["cstd"], bool) or not isinstance(d["spill"], bool) or not isinstance(d["ppe"], bool):
            return u.inv(tid, "bad_field")
        table = {"00069420001": 1, "00069420002": 2, "00069420003": 3, "12345678901": 1}
        found = table.get(digits, 0)
        on_list = found != 0
        group_match = on_list and found == g
        cstd_ok = d["cstd"] is True
        spill_ok = d["spill"] is True
        ppe_ok = d["ppe"] is True
        return {
            "task_id": tid,
            "status": "valid",
            "on_list": on_list,
            "group_match": group_match,
            "cstd_ok": cstd_ok,
            "spill_ok": spill_ok,
            "ppe_ok": ppe_ok,
            "compliant": group_match and cstd_ok and spill_ok and ppe_ok,
        }

    def fn_check_npi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        if "batch" not in d:
            return u.need(tid, ["batch"])
        if "npis_csv" not in d and "npis" not in d:
            return u.need(tid, ["npis", "npis_csv"])
        if u.str_id(d["batch"], 40) is None:
            return u.inv(tid, "bad_field")
        vals = []
        if "npis_csv" in d:
            raw = d["npis_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(raw, ("npi",), max_rows=50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_field")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 1 or not isinstance(row[0], str):
                    return u.inv(tid, "bad_field")
                vals.append(row[0])
        else:
            raw = d["npis"]
            if not isinstance(raw, list) or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_field")
            for item in raw:
                if not isinstance(item, str):
                    return u.inv(tid, "bad_field")
                vals.append(item)
        flags = []
        cds = []
        for npi in vals:
            okfmt = len(npi) == 10 and npi[0] in "12" and all(ch in "0123456789" for ch in npi)
            if not okfmt:
                flags.append(False)
                cds.append(-1)
                continue
            base = "80840" + npi[:9]
            total = 0
            for i, ch in enumerate(reversed(base)):
                dig = ord(ch) - 48
                if i % 2 == 0:
                    dig *= 2
                    if dig > 9:
                        dig -= 9
                total += dig
            cd = (10 - total % 10) % 10
            cds.append(cd)
            flags.append(cd == ord(npi[9]) - 48)
        vc = sum(1 for f in flags if f)
        return {
            "task_id": tid,
            "status": "valid",
            "total": len(vals),
            "valid_count": vc,
            "invalid_count": len(vals) - vc,
            "all_valid": vc == len(vals),
            "valid_flags": flags,
            "check_digits": cds,
        }

    def fn_check_nppes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        keys = ("npi", "etype", "tax", "deact")
        missing = sorted([k for k in keys if k not in d])
        if missing:
            return u.need(tid, missing)
        npi = d["npi"]
        if not isinstance(npi, str):
            return u.inv(tid, "bad_field")
        if len(npi) != 10 or (npi[0] != "1" and npi[0] != "2"):
            return u.inv(tid, "bad_field")
        for ch in npi:
            if ch not in "0123456789":
                return u.inv(tid, "bad_field")
        etype = u.int_in(d["etype"], 1, 2)
        tax = u.str_id(d["tax"], 20)
        deact = d["deact"]
        if etype is None or tax is None or not isinstance(deact, bool):
            return u.inv(tid, "bad_field")
        if len(tax) != 10 or tax[9] != "X":
            return u.inv(tid, "bad_field")
        for ch in tax:
            if ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
                return u.inv(tid, "bad_field")
        individuals = ("207Q00000X", "208000000X", "363L00000X")
        facilities = ("282N00000X", "261Q00000X", "283Q00000X")
        is_ind = tax in individuals
        is_fac = tax in facilities
        pairing = (etype == 1 and is_ind) or (etype == 2 and is_fac)
        active = deact is False
        return {
            "task_id": tid,
            "status": "valid",
            "individual_taxonomy": is_ind,
            "facility_taxonomy": is_fac,
            "pairing_ok": pairing,
            "active": active,
            "eligible": pairing and active,
        }

    CHECK_FNS = {
        "med-nemt-trip-manifest-geofence-tie": fn_check_nemt,
        "med-nhsn-clabsi-cauti-rate-calc": fn_check_nhsn,
        "med-niosh-hd-usp800-cstd-compliance": fn_check_niosh,
        "med-npi-luhn-80840-check-digit": fn_check_npi,
        "med-npi-nppes-entity-taxonomy-tie": fn_check_nppes,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_nppes_delta(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "BAD_INPUT")
            csv_on = d.get("roster_csv") is not None
            json_on = d.get("roster") is not None
            nppes_on = d.get("nppes") is not None
            missing = []
            if not csv_on and not json_on:
                missing.append("roster")
            if not nppes_on:
                missing.append("nppes")
            if missing:
                return u.need(tid, missing)
            if csv_on and json_on:
                return u.inv(tid, "BAD_INPUT")

            def one_rec(rec):
                if not isinstance(rec, dict):
                    return None
                keys = ("npi", "addr", "tax", "deact", "sole")
                if any(k not in rec for k in keys):
                    return None
                npi = u.int_in(rec["npi"], 1000000000, 9999999999)
                addr = u.str_id(rec["addr"], cap=80)
                tax = u.str_id(rec["tax"], cap=80)
                sole = rec["sole"] if isinstance(rec["sole"], bool) else None
                if npi is None or addr is None or tax is None or sole is None:
                    return None
                dr = rec["deact"]
                if dr is None or dr == "":
                    deact = ""
                else:
                    if not isinstance(dr, str):
                        return None
                    dt = u.parse_date(dr)
                    if dt is None:
                        return None
                    deact = dt.isoformat()
                return npi, (addr, tax, deact, sole)

            def map_recs(lst):
                if not isinstance(lst, list):
                    return None
                out = {}
                for rec in lst:
                    v = one_rec(rec)
                    if v is None or v[0] in out:
                        return None
                    out[v[0]] = v[1]
                return out

            if json_on:
                roster = map_recs(d["roster"])
            else:
                raw = d["roster_csv"]
                if not isinstance(raw, str):
                    return u.inv(tid, "BAD_INPUT")
                rows = u.parse_csv(raw, ("npi", "addr", "tax", "deact", "sole"), max_rows=50)
                if rows is None:
                    return u.inv(tid, "BAD_INPUT")
                roster = {}
                for row in rows:
                    if not isinstance(row, list) or len(row) != 5:
                        return u.inv(tid, "BAD_INPUT")
                    npi = u.csv_int(row[0], 1000000000, 9999999999)
                    addr = u.str_id(row[1], cap=80)
                    tax = u.str_id(row[2], cap=80)
                    sole = u.csv_bool(row[4])
                    if npi is None or addr is None or tax is None or sole is None:
                        return u.inv(tid, "BAD_INPUT")
                    dr = row[3]
                    if dr == "":
                        deact = ""
                    else:
                        dt = u.parse_date(dr)
                        if dt is None:
                            return u.inv(tid, "BAD_INPUT")
                        deact = dt.isoformat()
                    if npi in roster:
                        return u.inv(tid, "BAD_INPUT")
                    roster[npi] = (addr, tax, deact, sole)
            if roster is None:
                return u.inv(tid, "BAD_INPUT")
            nppes = map_recs(d["nppes"])
            if nppes is None:
                return u.inv(tid, "BAD_INPUT")
            delta = []
            for npi in sorted(roster):
                r = roster[npi]
                if npi not in nppes:
                    delta.append({"npi": npi, "missing": True, "addr": False, "tax": False, "deact": False, "sole": False})
                else:
                    n = nppes[npi]
                    flags = [r[0] != n[0], r[1] != n[1], r[2] != n[2], r[3] != n[3]]
                    if flags[0] or flags[1] or flags[2] or flags[3]:
                        delta.append({"npi": npi, "missing": False, "addr": flags[0], "tax": flags[1], "deact": flags[2], "sole": flags[3]})
            return {
                "task_id": tid,
                "status": "valid",
                "roster_count": len(roster),
                "nppes_count": len(nppes),
                "changed_count": len(delta),
                "delta": delta,
            }
        except Exception:
            return u.inv(tid, "BAD_INPUT")

    def fn_check_nsa_balance(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "BAD_INPUT")
            req = ("pos", "rev", "spec", "fin", "pin", "billed", "share")
            missing = [k for k in req if d.get(k) is None]
            if missing:
                return u.need(tid, missing)
            pos = u.int_in(d["pos"], 1, 99)
            rev = u.int_in(d["rev"], 0, 9999)
            spec = u.str_id(d["spec"], cap=40)
            fin = d["fin"] if isinstance(d["fin"], bool) else None
            pin = d["pin"] if isinstance(d["pin"], bool) else None
            billed = u.int_in(d["billed"], 0, 100000000000)
            share = u.int_in(d["share"], 0, 100000000000)
            allowed = {
                "emergency", "anesthesiology", "radiology", "pathology", "lab",
                "neonatology", "assistant_surgeon", "hospitalist", "intensivist",
                "nurse_anesthetist", "primary_care", "cardiology", "orthopedics",
            }
            ancillary_set = {
                "emergency", "anesthesiology", "radiology", "pathology", "lab",
                "neonatology", "assistant_surgeon", "hospitalist", "intensivist",
                "nurse_anesthetist",
            }
            if pos is None or rev is None or spec is None or spec not in allowed or fin is None or pin is None or billed is None or share is None:
                return u.inv(tid, "BAD_INPUT")
            is_emergency = pos == 23 or (450 <= rev <= 459)
            is_ancillary = spec in ancillary_set
            is_banned = (pin is False) and (is_emergency or (fin is True and is_ancillary))
            illegal = max(0, billed - share) if is_banned else 0
            owes = min(billed, share) if is_banned else billed
            return {
                "task_id": tid,
                "status": "valid",
                "emergency": is_emergency,
                "ancillary": is_ancillary,
                "banned": is_banned,
                "illegal_balance_cents": illegal,
                "patient_owes_cents": owes,
            }
        except Exception:
            return u.inv(tid, "BAD_INPUT")

    def fn_check_gfe_math(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "BAD_INPUT")
            req = ("primary", "coprov", "fac_cents", "billed_cents")
            missing = [k for k in req if d.get(k) is None]
            if missing:
                return u.need(tid, missing)
            fac = u.int_in(d["fac_cents"], 0, 100000000000)
            billed = u.int_in(d["billed_cents"], 0, 100000000000)
            if fac is None or billed is None:
                return u.inv(tid, "BAD_INPUT")

            def add_list(lines):
                if not isinstance(lines, list):
                    return None
                acc = 0
                for rec in lines:
                    if not isinstance(rec, dict) or "cpt" not in rec or "cents" not in rec:
                        return None
                    cpt = u.str_id(rec["cpt"], cap=20)
                    cents = u.int_in(rec["cents"], 0, 100000000000)
                    if cpt is None or cents is None:
                        return None
                    acc = acc + cents
                return acc

            primary_total = add_list(d["primary"])
            coprov_total = add_list(d["coprov"])
            if primary_total is None or coprov_total is None:
                return u.inv(tid, "BAD_INPUT")
            gfe_total = primary_total + coprov_total + fac
            threshold = gfe_total + 40000
            return {
                "task_id": tid,
                "status": "valid",
                "gfe_total_cents": gfe_total,
                "threshold_cents": threshold,
                "delta_cents": billed - gfe_total,
                "dispute_eligible": billed >= threshold,
            }
        except Exception:
            return u.inv(tid, "BAD_INPUT")

    def fn_check_idr_batch(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "BAD_INPUT")
            if d.get("claims") is None:
                return u.need(tid, ["claims"])
            claims = d["claims"]
            if not isinstance(claims, list):
                return u.inv(tid, "BAD_INPUT")
            import datetime

            def add_business(dt, count):
                cur = dt
                got = 0
                step = datetime.timedelta(days=1)
                while got < count:
                    cur = cur + step
                    if cur.weekday() < 5:
                        got += 1
                return cur

            parsed = []
            ids_seen = set()
            for rec in claims:
                if not isinstance(rec, dict):
                    return u.inv(tid, "BAD_INPUT")
                keys = ("id", "payer", "cpt", "notice")
                if any(k not in rec for k in keys):
                    return u.inv(tid, "BAD_INPUT")
                cid = u.int_in(rec["id"], 1, 1000000000)
                payer = u.int_in(rec["payer"], 1, 1000000000)
                cpt = u.int_in(rec["cpt"], 10000, 99999)
                notice = u.parse_date(rec["notice"])
                if cid is None or payer is None or cpt is None or notice is None:
                    return u.inv(tid, "BAD_INPUT")
                if cid in ids_seen:
                    return u.inv(tid, "BAD_INPUT")
                ids_seen.add(cid)
                parsed.append((cid, payer, cpt // 100, notice))
            claim_deadlines = []
            by_group = {}
            for cid, payer, fam, notice in parsed:
                deadline = add_business(notice, 30)
                claim_deadlines.append({
                    "id": cid,
                    "deadline": deadline.year * 10000 + deadline.month * 100 + deadline.day,
                })
                by_group.setdefault((payer, fam), []).append((notice, cid))
            batches = []
            for key in sorted(by_group):
                entries = sorted(by_group[key], key=lambda e: (e[0], e[1]))
                pos = 0
                while pos < len(entries):
                    first_date = entries[pos][0]
                    window_end = add_business(first_date, 30)
                    members = [entries[pos][1]]
                    pos += 1
                    while pos < len(entries) and entries[pos][0] <= window_end:
                        members.append(entries[pos][1])
                        pos += 1
                    members.sort()
                    batches.append({
                        "payer": key[0],
                        "family": key[1],
                        "ids": members,
                        "window_end": window_end.year * 10000 + window_end.month * 100 + window_end.day,
                    })
            batches.sort(key=lambda b: (b["payer"], b["family"], b["window_end"], b["ids"]))
            claim_deadlines.sort(key=lambda x: x["id"])
            return {
                "task_id": tid,
                "status": "valid",
                "claim_deadlines": claim_deadlines,
                "batches": batches,
                "batch_count": len(batches),
            }
        except Exception:
            return u.inv(tid, "BAD_INPUT")

    def fn_check_qpa_median(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "BAD_INPUT")
            req = ("cpt", "msa", "spec", "bp", "contracts")
            missing = [k for k in req if d.get(k) is None]
            if missing:
                return u.need(tid, missing)
            cpt = u.str_id(d["cpt"], cap=40)
            msa = u.str_id(d["msa"], cap=40)
            spec = u.str_id(d["spec"], cap=40)
            bp = u.int_in(d["bp"], 1, 1000000)
            if cpt is None or msa is None or spec is None or bp is None:
                return u.inv(tid, "BAD_INPUT")
            contracts = d["contracts"]
            if not isinstance(contracts, list):
                return u.inv(tid, "BAD_INPUT")
            by_contract = {}
            for rec in contracts:
                if not isinstance(rec, dict):
                    return u.inv(tid, "BAD_INPUT")
                if "id" not in rec or "rate" not in rec:
                    return u.inv(tid, "BAD_INPUT")
                cid = u.str_id(rec["id"], cap=80)
                rate = u.int_in(rec["rate"], 0, 1000000000000)
                if cid is None or rate is None:
                    return u.inv(tid, "BAD_INPUT")
                if cid in by_contract and by_contract[cid] != rate:
                    return u.inv(tid, "BAD_INPUT")
                by_contract[cid] = rate
            ordered = sorted(by_contract.values())
            n = len(ordered)
            if n == 0:
                return u.inv(tid, "BAD_INPUT")
            if n % 2 == 1:
                top = ordered[n // 2]
                bottom = 1
            else:
                top = ordered[n // 2 - 1] + ordered[n // 2]
                bottom = 2
            return {
                "task_id": tid,
                "status": "valid",
                "rate_count": n,
                "median_cents": u.div_he(top, bottom),
                "cpiu_adjusted_cents": u.div_he(top * bp, bottom * 10000),
            }
        except Exception:
            return u.inv(tid, "BAD_INPUT")

    CHECK_FNS = {
        "med-nppes-bulk-delta-audit": fn_check_nppes_delta,
        "med-nsa-balance-bill-ban-check": fn_check_nsa_balance,
        "med-nsa-good-faith-estimate-math": fn_check_gfe_math,
        "med-nsa-idr-timeline-batch-calc": fn_check_idr_batch,
        "med-nsa-qpa-median-rate-calc": fn_check_qpa_median,
    }
    return CHECK_FNS


def _init_b2():
    def check_chemo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("drug", "start_min", "stop_min") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("drug"), cap=80) is None:
            return u.inv(tid, "bad_drug")
        a = u.int_in(d.get("start_min"), 0, 1440)
        if a is None:
            return u.inv(tid, "bad_start")
        b = u.int_in(d.get("stop_min"), 0, 1440)
        if b is None:
            return u.inv(tid, "bad_stop")
        c = d.get("seq_count", 0)
        if c is None:
            c = 0
        c = u.int_in(c, 0, 10)
        if c is None:
            return u.inv(tid, "bad_seq")
        if b <= a:
            return u.inv(tid, "bad_window")
        rem = b - a - 60
        extra_units = 0
        while rem > 30:
            extra_units += 1
            rem -= 60
        return {"task_id": tid, "status": "valid", "units_96413": 1, "units_96415": extra_units, "units_96417": c, "total_units": 1 + extra_units + c}

    def check_mme(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("patient", "rx") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("patient"), cap=80) is None:
            return u.inv(tid, "bad_patient")
        rx = d.get("rx")
        if not isinstance(rx, list) or len(rx) < 1 or len(rx) > 20:
            return u.inv(tid, "bad_rx")
        t = d.get("threshold_x100", 9000)
        if t is None:
            t = 9000
        t = u.int_in(t, 0, 1000000)
        if t is None:
            return u.inv(tid, "bad_threshold")
        rows = []
        for item in rx:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_rx")
            a = u.int_in(item.get("mg"), 1, 100000)
            b = u.int_in(item.get("qty"), 1, 100000)
            c = u.int_in(item.get("days"), 1, 365)
            e = u.int_in(item.get("f"), 1, 1000)
            g = u.parse_date(item.get("dt"))
            if a is None or b is None or c is None or e is None or g is None:
                return u.inv(tid, "bad_rx")
            rows.append((g.toordinal(), c, u.div_he(a * b * e, c)))
        acc = {}
        for base, c, m in rows:
            for off in range(c):
                k = base + off
                acc[k] = acc.get(k, 0) + m
        vals = list(acc.values())
        mx = max(vals)
        over = 0
        for v in vals:
            if v > t:
                over += 1
        return {"task_id": tid, "status": "valid", "max_mme_x100": mx, "days_over": over, "over_threshold": 1 if over > 0 else 0}

    def check_apc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("claim", "lines") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("claim"), cap=80) is None:
            return u.inv(tid, "bad_claim")
        lines = d.get("lines")
        if not isinstance(lines, list) or len(lines) < 1 or len(lines) > 50:
            return u.inv(tid, "bad_line")
        ok = {"J1", "Q1", "Q2", "Q3", "S", "T", "N"}
        rows = []
        for it in lines:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_line")
            si = it.get("si")
            if not isinstance(si, str) or si not in ok:
                return u.inv(tid, "bad_line")
            r = u.int_in(it.get("rate"), 0, 1000000000)
            if r is None:
                return u.inv(tid, "bad_line")
            q = it.get("units", 1)
            if q is None:
                q = 1
            q = u.int_in(q, 1, 1000)
            if q is None:
                return u.inv(tid, "bad_line")
            k = it.get("rank", 0)
            if k is None:
                k = 0
            k = u.int_in(k, 0, 1000)
            if k is None:
                return u.inv(tid, "bad_line")
            rows.append((si, r * q, k))
        j1 = [x for x in rows if x[0] == "J1"]
        if j1:
            top = j1[0]
            for x in j1[1:]:
                if x[2] > top[2]:
                    top = x
            return {"task_id": tid, "status": "valid", "total_cents": top[1]}
        ans = 0
        ts = []
        for si, val, k in rows:
            if si == "S":
                ans += val
            elif si == "T":
                ts.append(val)
        ts.sort(reverse=True)
        for i, val in enumerate(ts):
            ans += val if i == 0 else u.div_he(val, 2)
        return {"task_id": tid, "status": "valid", "total_cents": ans}

    def check_j1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("claim", "lines") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("claim"), cap=80) is None:
            return u.inv(tid, "bad_claim")
        lines = d.get("lines")
        if not isinstance(lines, list) or len(lines) < 1 or len(lines) > 50:
            return u.inv(tid, "bad_line")
        ok = {"J1", "F", "H", "L", "G", "N", "Q1", "Q2", "Q3", "T", "S"}
        rows = []
        for it in lines:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_line")
            si = it.get("si")
            if not isinstance(si, str) or si not in ok:
                return u.inv(tid, "bad_line")
            r = u.int_in(it.get("rate"), 0, 1000000000)
            if r is None:
                return u.inv(tid, "bad_line")
            q = it.get("units", 1)
            if q is None:
                q = 1
            q = u.int_in(q, 1, 1000)
            if q is None:
                return u.inv(tid, "bad_line")
            k = it.get("rank", 0)
            if k is None:
                k = 0
            k = u.int_in(k, 0, 1000)
            if k is None:
                return u.inv(tid, "bad_line")
            c = it.get("complexity", 0)
            if c is None:
                c = 0
            c = u.int_in(c, 0, 100)
            if c is None:
                return u.inv(tid, "bad_line")
            rows.append((si, r, q, k, c))
        j1s = [x for x in rows if x[0] == "J1"]
        if not j1s:
            return u.inv(tid, "no_j1")
        top = j1s[0]
        for x in j1s[1:]:
            if x[3] > top[3]:
                top = x
        j1c = u.div_he(top[1] * top[2] * (100 + top[4]), 100)
        kept = 0
        for si, r, q, k, c in rows:
            if si in ("F", "H", "L", "G"):
                kept += r * q
        return {"task_id": tid, "status": "valid", "j1_cents": j1c, "kept_cents": kept, "total_cents": j1c + kept}

    def check_or(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("service", "block", "cases") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if u.str_id(d.get("service"), cap=80) is None:
            return u.inv(tid, "bad_service")
        block = u.int_in(d.get("block"), 1, 1440)
        if block is None:
            return u.inv(tid, "bad_block")
        cases = d.get("cases")
        if not isinstance(cases, list) or len(cases) < 1 or len(cases) > 50:
            return u.inv(tid, "bad_case")
        rows = []
        for it in cases:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_case")
            room = u.str_id(it.get("room"), cap=20)
            start = u.int_in(it.get("start"), 0, 1440)
            end = u.int_in(it.get("end"), 0, 1440)
            if room is None or start is None or end is None or end <= start:
                return u.inv(tid, "bad_case")
            rows.append((room, start, end))
        total_case = sum(e - s for r, s, e in rows)
        ordered = sorted(rows)
        turnover = 0
        for i in range(1, len(ordered)):
            if ordered[i][0] == ordered[i - 1][0]:
                gap = ordered[i][1] - ordered[i - 1][2]
                if gap < 0:
                    return u.inv(tid, "bad_overlap")
                turnover += gap
        return {"task_id": tid, "status": "valid", "case_minutes": total_case, "turnover_minutes": turnover, "util_bps": u.div_he(total_case * 10000, block)}

    CHECK_FNS = {
        "med-oncology-chemo-admin-96413-tie": check_chemo,
        "med-opioid-mme-daily-patient-sum": check_mme,
        "med-opps-apc-status-ind-math": check_apc,
        "med-opps-comprehensive-j1-bundle": check_j1,
        "med-or-block-utilization-turnover": check_or,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_ortho(tid, d, u):
        req = ("request_id", "lifetime_max_cents", "banding_pct", "months")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "invalid_input")
        if u.str_id(d["request_id"]) is None:
            return u.inv(tid, "invalid_input")
        lt = u.int_in(d["lifetime_max_cents"], 0, 100000000000)
        pct = u.int_in(d["banding_pct"], 0, 100)
        mo = u.int_in(d["months"], 1, 360)
        if lt is None or pct is None or mo is None:
            return u.inv(tid, "invalid_input")
        initial = u.div_he(lt * pct, 100)
        remainder = lt - initial
        monthly = u.div_he(remainder, mo)
        maint = monthly * mo
        if maint > remainder:
            maint = remainder
        paid = initial + maint
        return {"task_id": tid, "status": "valid", "initial_banding_cents": initial,
                "monthly_cents": monthly, "months": mo, "total_maintenance_cents": maint,
                "total_paid_cents": paid, "remaining_cents": lt - paid}

    def fn_check_osha(tid, d, u):
        req = ("request_id", "cases", "hours_worked")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "invalid_input")
        if u.str_id(d["request_id"]) is None:
            return u.inv(tid, "invalid_input")
        hrs = u.int_in(d["hours_worked"], 1, 1000000000)
        cs = d["cases"]
        if hrs is None or not isinstance(cs, list) or len(cs) > 50:
            return u.inv(tid, "invalid_input")
        ks = ("name", "bb", "da", "dr")
        rec = 0
        priv = 0
        away = 0
        rest = 0
        dart = 0
        inds = []
        for idx in range(len(cs)):
            c = cs[idx]
            if not isinstance(c, dict):
                return u.inv(tid, "invalid_input")
            for k in c:
                if k not in ks:
                    return u.inv(tid, "invalid_input")
            for k in ks:
                if k not in c:
                    return u.inv(tid, "invalid_input")
            if u.str_id(c["name"]) is None or isinstance(c["bb"], bool) is False:
                return u.inv(tid, "invalid_input")
            a = u.int_in(c["da"], 0, 100000)
            r = u.int_in(c["dr"], 0, 100000)
            if a is None or r is None:
                return u.inv(tid, "invalid_input")
            rec += 1
            away += a
            rest += r
            if c["bb"] is True:
                priv += 1
                inds.append(idx)
            if a > 0 or r > 0:
                dart += 1
        tcir = u.div_he(rec * 2000000, hrs)
        dart_rate = u.div_he(dart * 2000000, hrs)
        return {"task_id": tid, "status": "valid", "recordable_cases": rec,
                "privacy_case_count": priv, "privacy_case_indices": inds,
                "privacy_case_label": "Privacy Case", "days_away_total": away,
                "days_restricted_total": rest, "dart_cases": dart,
                "tcir_rate_tenths": tcir, "dart_rate_tenths": dart_rate}

    def fn_check_oxygen(tid, d, u):
        req = ("request_id", "month", "rental_cents", "contents_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "invalid_input")
        if u.str_id(d["request_id"]) is None:
            return u.inv(tid, "invalid_input")
        month = u.int_in(d["month"], 1, 120)
        rent = u.int_in(d["rental_cents"], 0, 1000000000)
        cont = u.int_in(d["contents_cents"], 0, 1000000000)
        if month is None or rent is None or cont is None:
            return u.inv(tid, "invalid_input")
        billable = month <= 36
        rcharge = 0 if month >= 37 else rent
        rmonths = min(month, 36)
        rpaid = rent * rmonths
        cpaid = cont * month
        return {"task_id": tid, "status": "valid", "rental_billable": billable,
                "rental_charge_cents": rcharge, "contents_charge_cents": cont,
                "rental_paid_cumulative_cents": rpaid,
                "contents_paid_cumulative_cents": cpaid,
                "total_paid_cumulative_cents": rpaid + cpaid,
                "rental_cap_reached": month >= 37,
                "replacement_eligible": month >= 61}

    def fn_check_refund(tid, d, u):
        req = ("request_id", "guarantor_id", "encounters")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in req:
                return u.inv(tid, "invalid_input")
        if u.str_id(d["request_id"]) is None or u.str_id(d["guarantor_id"]) is None:
            return u.inv(tid, "invalid_input")
        es = d["encounters"]
        if not isinstance(es, list) or len(es) > 50:
            return u.inv(tid, "invalid_input")
        ks = ("eid", "bal", "open", "resp")
        credit_total = 0
        resp_total = 0
        for idx in range(len(es)):
            e = es[idx]
            if not isinstance(e, dict):
                return u.inv(tid, "invalid_input")
            for k in e:
                if k not in ks:
                    return u.inv(tid, "invalid_input")
            for k in ks:
                if k not in e:
                    return u.inv(tid, "invalid_input")
            if u.str_id(e["eid"]) is None:
                return u.inv(tid, "invalid_input")
            if isinstance(e["open"], bool) is False or isinstance(e["resp"], bool) is False:
                return u.inv(tid, "invalid_input")
            b = u.int_in(e["bal"], -1000000000, 1000000000)
            if b is None:
                return u.inv(tid, "invalid_input")
            if b < 0:
                credit_total += 0 - b
            elif b > 0 and e["open"] is True and e["resp"] is True:
                resp_total += b
        applied = min(credit_total, resp_total)
        refund = credit_total - applied
        remain = resp_total - applied
        return {"task_id": tid, "status": "valid", "total_credit_cents": credit_total,
                "total_responsibility_cents": resp_total, "applied_cents": applied,
                "refund_cents": refund, "remaining_responsibility_cents": remain,
                "net_balance_cents": remain - refund,
                "refund_check_batch_cents": refund,
                "zero_sum_ok": applied + refund == credit_total and applied + remain == resp_total}

    def fn_check_estimator(tid, d, u):
        req = ("request_id", "provider_id")
        allowed = ("request_id", "provider_id", "items", "items_csv")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        if u.str_id(d["request_id"]) is None or u.str_id(d["provider_id"]) is None:
            return u.inv(tid, "invalid_input")
        hasj = "items" in d
        hasc = "items_csv" in d
        if hasj and hasc:
            return u.inv(tid, "invalid_input")
        if not hasj and not hasc:
            return u.need(tid, ["items"])
        ks = ("cpt", "description", "negotiated_cents", "ancillary_cents", "in_network")
        rows = []
        if hasc:
            raw = d["items_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw, ks, 50)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 5:
                    return u.inv(tid, "invalid_input")
                for x in row:
                    if not isinstance(x, str):
                        return u.inv(tid, "invalid_input")
                cpt = u.str_id(row[0], 20)
                desc = u.str_id(row[1], 200)
                neg = u.csv_int(row[2], 0, 1000000000)
                anc = u.csv_int(row[3], 0, 1000000000)
                inet = u.csv_bool(row[4])
                if cpt is None or desc is None or desc.strip() == "" or neg is None or anc is None or inet is None:
                    return u.inv(tid, "invalid_input")
                rows.append((neg, anc, inet))
        else:
            arr = d["items"]
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "invalid_input")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                for k in it:
                    if k not in ks:
                        return u.inv(tid, "invalid_input")
                for k in ks:
                    if k not in it:
                        return u.inv(tid, "invalid_input")
                cpt = u.str_id(it["cpt"], 20)
                desc = u.str_id(it["description"], 200)
                neg = u.int_in(it["negotiated_cents"], 0, 1000000000)
                anc = u.int_in(it["ancillary_cents"], 0, 1000000000)
                inet = it["in_network"]
                if cpt is None or desc is None or desc.strip() == "" or neg is None or anc is None or isinstance(inet, bool) is False:
                    return u.inv(tid, "invalid_input")
                rows.append((neg, anc, inet))
        if len(rows) == 0:
            return u.inv(tid, "invalid_input")
        tneg = sum(r[0] for r in rows)
        tanc = sum(r[1] for r in rows)
        inet_cnt = sum(1 for r in rows if r[2] is True)
        return {"task_id": tid, "status": "valid", "item_count": len(rows),
                "total_negotiated_cents": tneg, "total_ancillary_cents": tanc,
                "total_estimated_cents": tneg + tanc, "in_network_count": inet_cnt,
                "all_descriptions_present": True}

    CHECK_FNS = {
        "med-ortho-banding-monthly-install": fn_check_ortho,
        "med-osha-300-300a-clinic-injury-log": fn_check_osha,
        "med-oxygen-e1390-36mo-cap-tracker": fn_check_oxygen,
        "med-patient-credit-refund-queue": fn_check_refund,
        "med-patient-estimator-price-list": fn_check_estimator,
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
