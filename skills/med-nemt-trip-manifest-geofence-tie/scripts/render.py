#!/usr/bin/env python3
"""Deterministic renderer for med-nemt-trip-manifest-geofence-tie."""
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
    def fn_render_nemt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        fs = ("plat", "plon", "dlat", "dlon", "ilat", "ilon", "clat", "clon", "rad", "shr", "rate", "bill")
        miss = sorted([f for f in fs if f not in d])
        if miss:
            return u.need(tid, miss)
        pl = u.int_in(d["plat"], -900000, 900000)
        pn = u.int_in(d["plon"], -1800000, 1800000)
        dl = u.int_in(d["dlat"], -900000, 900000)
        dn = u.int_in(d["dlon"], -1800000, 1800000)
        il = u.int_in(d["ilat"], -900000, 900000)
        inn = u.int_in(d["ilon"], -1800000, 1800000)
        cl = u.int_in(d["clat"], -900000, 900000)
        cn = u.int_in(d["clon"], -1800000, 1800000)
        rad = u.int_in(d["rad"], 1, 5000)
        shr = u.int_in(d["shr"], 0, 20)
        rate = u.int_in(d["rate"], 0, 100000)
        bill = u.int_in(d["bill"], 0, 10000000)
        if any(v is None for v in (pl, pn, dl, dn, il, inn, cl, cn, rad, shr, rate, bill)):
            return u.inv(tid, "bad_field")
        import math
        dx = pn - inn
        dy = pl - il
        pickup_ok = math.isqrt(dx * dx + dy * dy) * 11132 // 1000 <= rad
        dx2 = dn - cn
        dy2 = dl - cl
        dropoff_ok = math.isqrt(dx2 * dx2 + dy2 * dy2) * 11132 // 1000 <= rad
        lx = dn - pn
        ly = dl - pl
        loaded = math.isqrt(lx * lx + ly * ly) * 11132 // 1000
        expected = loaded * rate // 1609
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

    def fn_render_nhsn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        if "unit" not in d:
            return u.need(tid, ["unit"])
        if "rows_csv" not in d and "rows" not in d:
            return u.need(tid, ["rows", "rows_csv"])
        unit = u.str_id(d["unit"], 40)
        if unit is None:
            return u.inv(tid, "bad_field")
        rows = []
        if "rows_csv" in d:
            raw = d["rows_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(raw, ("d", "p", "e", "x"), max_rows=50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_field")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_field")
                dv = u.csv_int(r[0], 1, 1000000)
                pv = u.csv_int(r[1], 1, 1000000)
                ev = u.csv_int(r[2], 0, 1000000)
                xv = u.csv_int(r[3], 1, 1000000)
                if dv is None or pv is None or ev is None or xv is None:
                    return u.inv(tid, "bad_field")
                rows.append((dv, pv, ev, xv))
        else:
            raw = d["rows"]
            if not isinstance(raw, list) or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_field")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_field")
                if any(k not in item for k in ("d", "p", "e", "x")):
                    return u.inv(tid, "bad_field")
                dv = u.int_in(item["d"], 1, 1000000)
                pv = u.int_in(item["p"], 1, 1000000)
                ev = u.int_in(item["e"], 0, 1000000)
                xv = u.int_in(item["x"], 1, 1000000)
                if dv is None or pv is None or ev is None or xv is None:
                    return u.inv(tid, "bad_field")
                rows.append((dv, pv, ev, xv))
        dev = sum(r[0] for r in rows)
        pat = sum(r[1] for r in rows)
        evt = sum(r[2] for r in rows)
        exp = sum(r[3] for r in rows)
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
            "row_count": len(rows),
        }

    def fn_render_niosh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        fs = ("ndc", "grp", "cstd", "spill", "ppe")
        miss = sorted([f for f in fs if f not in d])
        if miss:
            return u.need(tid, miss)
        ndc = d["ndc"]
        if not isinstance(ndc, str):
            return u.inv(tid, "bad_field")
        key = ndc.replace("-", "")
        if len(key) != 11 or any(ch not in "0123456789" for ch in key):
            return u.inv(tid, "bad_field")
        grp = u.int_in(d["grp"], 1, 3)
        cstd = d["cstd"]
        spill = d["spill"]
        ppe = d["ppe"]
        if grp is None or not isinstance(cstd, bool) or not isinstance(spill, bool) or not isinstance(ppe, bool):
            return u.inv(tid, "bad_field")
        ref = {"00069420001": 1, "00069420002": 2, "00069420003": 3, "12345678901": 1}
        on_list = key in ref
        group_match = on_list and ref[key] == grp
        cstd_ok = cstd is True
        spill_ok = spill is True
        ppe_ok = ppe is True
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

    def fn_render_npi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        if "batch" not in d:
            return u.need(tid, ["batch"])
        if "npis_csv" not in d and "npis" not in d:
            return u.need(tid, ["npis", "npis_csv"])
        if u.str_id(d["batch"], 40) is None:
            return u.inv(tid, "bad_field")
        npis = []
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
                npis.append(row[0])
        else:
            raw = d["npis"]
            if not isinstance(raw, list) or not (1 <= len(raw) <= 50):
                return u.inv(tid, "bad_field")
            for item in raw:
                if not isinstance(item, str):
                    return u.inv(tid, "bad_field")
                npis.append(item)
        flags = []
        cds = []
        for npi in npis:
            okfmt = len(npi) == 10 and npi[0] in "12" and all(ch in "0123456789" for ch in npi)
            if not okfmt:
                flags.append(False)
                cds.append(-1)
                continue
            base = "80840" + npi[:9]
            found = -1
            for cand in range(10):
                full = base + str(cand)
                total = 0
                for i, ch in enumerate(reversed(full)):
                    val = ord(ch) - 48
                    if i % 2 == 1:
                        val *= 2
                        if val > 9:
                            val -= 9
                    total += val
                if total % 10 == 0:
                    found = cand
                    break
            cds.append(found)
            flags.append(found == ord(npi[9]) - 48)
        vc = sum(1 for f in flags if f)
        return {
            "task_id": tid,
            "status": "valid",
            "total": len(npis),
            "valid_count": vc,
            "invalid_count": len(npis) - vc,
            "all_valid": vc == len(npis),
            "valid_flags": flags,
            "check_digits": cds,
        }

    def fn_render_nppes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        fs = ("npi", "etype", "tax", "deact")
        miss = sorted([f for f in fs if f not in d])
        if miss:
            return u.need(tid, miss)
        npi = d["npi"]
        if not isinstance(npi, str) or len(npi) != 10 or npi[0] not in "12" or any(ch not in "0123456789" for ch in npi):
            return u.inv(tid, "bad_field")
        etype = u.int_in(d["etype"], 1, 2)
        tax = u.str_id(d["tax"], 20)
        deact = d["deact"]
        if etype is None or tax is None or not isinstance(deact, bool):
            return u.inv(tid, "bad_field")
        if len(tax) != 10 or tax[-1] != "X" or any(ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for ch in tax):
            return u.inv(tid, "bad_field")
        ind = {"207Q00000X", "208000000X", "363L00000X"}
        fac = {"282N00000X", "261Q00000X", "283Q00000X"}
        is_ind = tax in ind
        is_fac = tax in fac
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

    RENDER_FNS = {
        "med-nemt-trip-manifest-geofence-tie": fn_render_nemt,
        "med-nhsn-clabsi-cauti-rate-calc": fn_render_nhsn,
        "med-niosh-hd-usp800-cstd-compliance": fn_render_niosh,
        "med-npi-luhn-80840-check-digit": fn_render_npi,
        "med-npi-nppes-entity-taxonomy-tie": fn_render_nppes,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_nppes_delta(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "BAD_INPUT")
            has_csv = d.get("roster_csv") is not None
            has_json = d.get("roster") is not None
            has_nppes = d.get("nppes") is not None
            miss = []
            if not has_csv and not has_json:
                miss.append("roster")
            if not has_nppes:
                miss.append("nppes")
            if miss:
                return u.need(tid, miss)
            if has_csv and has_json:
                return u.inv(tid, "BAD_INPUT")

            def parse_rec(rec):
                if not isinstance(rec, dict):
                    return None
                for k in ("npi", "addr", "tax", "deact", "sole"):
                    if k not in rec:
                        return None
                npi = u.int_in(rec["npi"], 1000000000, 9999999999)
                addr = u.str_id(rec["addr"], cap=80)
                tax = u.str_id(rec["tax"], cap=80)
                sole = rec["sole"] if isinstance(rec["sole"], bool) else None
                if npi is None or addr is None or tax is None or sole is None:
                    return None
                dr = rec["deact"]
                if dr == "" or dr is None:
                    deact = ""
                else:
                    if not isinstance(dr, str):
                        return None
                    dt = u.parse_date(dr)
                    if dt is None:
                        return None
                    deact = dt.isoformat()
                return npi, (addr, tax, deact, sole)

            def load_list(lst):
                if not isinstance(lst, list):
                    return None
                out = {}
                for rec in lst:
                    p = parse_rec(rec)
                    if p is None or p[0] in out:
                        return None
                    out[p[0]] = p[1]
                return out

            if has_json:
                roster = load_list(d["roster"])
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
            nppes = load_list(d["nppes"])
            if nppes is None:
                return u.inv(tid, "BAD_INPUT")
            delta = []
            for npi in sorted(roster):
                r = roster[npi]
                if npi not in nppes:
                    delta.append({"npi": npi, "missing": True, "addr": False, "tax": False, "deact": False, "sole": False})
                else:
                    n = nppes[npi]
                    fl = [r[0] != n[0], r[1] != n[1], r[2] != n[2], r[3] != n[3]]
                    if any(fl):
                        delta.append({"npi": npi, "missing": False, "addr": fl[0], "tax": fl[1], "deact": fl[2], "sole": fl[3]})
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

    def fn_render_nsa_balance(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "BAD_INPUT")
            req = ("pos", "rev", "spec", "fin", "pin", "billed", "share")
            miss = [k for k in req if d.get(k) is None]
            if miss:
                return u.need(tid, miss)
            pos = u.int_in(d["pos"], 1, 99)
            rev = u.int_in(d["rev"], 0, 9999)
            spec = u.str_id(d["spec"], cap=40)
            fin = d["fin"] if isinstance(d["fin"], bool) else None
            pin = d["pin"] if isinstance(d["pin"], bool) else None
            billed = u.int_in(d["billed"], 0, 100000000000)
            share = u.int_in(d["share"], 0, 100000000000)
            specs = {
                "emergency", "anesthesiology", "radiology", "pathology", "lab",
                "neonatology", "assistant_surgeon", "hospitalist", "intensivist",
                "nurse_anesthetist", "primary_care", "cardiology", "orthopedics",
            }
            anc_specs = {
                "emergency", "anesthesiology", "radiology", "pathology", "lab",
                "neonatology", "assistant_surgeon", "hospitalist", "intensivist",
                "nurse_anesthetist",
            }
            if pos is None or rev is None or spec is None or spec not in specs or fin is None or pin is None or billed is None or share is None:
                return u.inv(tid, "BAD_INPUT")
            emergency = pos == 23 or (450 <= rev <= 459)
            ancillary = spec in anc_specs
            banned = (not pin) and (emergency or (fin and ancillary))
            illegal = max(0, billed - share) if banned else 0
            owes = (share if share < billed else billed) if banned else billed
            return {
                "task_id": tid,
                "status": "valid",
                "emergency": emergency,
                "ancillary": ancillary,
                "banned": banned,
                "illegal_balance_cents": illegal,
                "patient_owes_cents": owes,
            }
        except Exception:
            return u.inv(tid, "BAD_INPUT")

    def fn_render_gfe_math(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "BAD_INPUT")
            req = ("primary", "coprov", "fac_cents", "billed_cents")
            miss = [k for k in req if d.get(k) is None]
            if miss:
                return u.need(tid, miss)
            fac = u.int_in(d["fac_cents"], 0, 100000000000)
            billed = u.int_in(d["billed_cents"], 0, 100000000000)
            if fac is None or billed is None:
                return u.inv(tid, "BAD_INPUT")

            def sum_lines(lines):
                if not isinstance(lines, list):
                    return None
                total = 0
                for rec in lines:
                    if not isinstance(rec, dict):
                        return None
                    if "cpt" not in rec or "cents" not in rec:
                        return None
                    cpt = u.str_id(rec["cpt"], cap=20)
                    cents = u.int_in(rec["cents"], 0, 100000000000)
                    if cpt is None or cents is None:
                        return None
                    total += cents
                return total

            p = sum_lines(d["primary"])
            c = sum_lines(d["coprov"])
            if p is None or c is None:
                return u.inv(tid, "BAD_INPUT")
            total = p + c + fac
            threshold = total + 40000
            return {
                "task_id": tid,
                "status": "valid",
                "gfe_total_cents": total,
                "threshold_cents": threshold,
                "delta_cents": billed - total,
                "dispute_eligible": billed >= threshold,
            }
        except Exception:
            return u.inv(tid, "BAD_INPUT")

    def fn_render_idr_batch(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "BAD_INPUT")
            if d.get("claims") is None:
                return u.need(tid, ["claims"])
            claims = d["claims"]
            if not isinstance(claims, list):
                return u.inv(tid, "BAD_INPUT")
            import datetime

            def add_biz(dt, n):
                cur = dt
                k = 0
                one = datetime.timedelta(days=1)
                while k < n:
                    cur = cur + one
                    if cur.weekday() < 5:
                        k += 1
                return cur

            recs = []
            seen = set()
            for rec in claims:
                if not isinstance(rec, dict):
                    return u.inv(tid, "BAD_INPUT")
                if "id" not in rec or "payer" not in rec or "cpt" not in rec or "notice" not in rec:
                    return u.inv(tid, "BAD_INPUT")
                cid = u.int_in(rec["id"], 1, 1000000000)
                payer = u.int_in(rec["payer"], 1, 1000000000)
                cpt = u.int_in(rec["cpt"], 10000, 99999)
                nd = u.parse_date(rec["notice"])
                if cid is None or payer is None or cpt is None or nd is None:
                    return u.inv(tid, "BAD_INPUT")
                if cid in seen:
                    return u.inv(tid, "BAD_INPUT")
                seen.add(cid)
                recs.append((cid, payer, cpt // 100, nd))
            deadlines = []
            groups = {}
            for cid, payer, fam, nd in recs:
                dl = add_biz(nd, 30)
                deadlines.append({"id": cid, "deadline": dl.year * 10000 + dl.month * 100 + dl.day})
                key = (payer, fam)
                if key not in groups:
                    groups[key] = []
                groups[key].append((nd, cid))
            batches = []
            for key in sorted(groups):
                items = sorted(groups[key], key=lambda x: (x[0], x[1]))
                i = 0
                while i < len(items):
                    start_nd = items[i][0]
                    start_dl = add_biz(start_nd, 30)
                    ids = [items[i][1]]
                    i += 1
                    while i < len(items) and items[i][0] <= start_dl:
                        ids.append(items[i][1])
                        i += 1
                    ids.sort()
                    batches.append({
                        "payer": key[0],
                        "family": key[1],
                        "ids": ids,
                        "window_end": start_dl.year * 10000 + start_dl.month * 100 + start_dl.day,
                    })
            batches.sort(key=lambda b: (b["payer"], b["family"], b["window_end"], b["ids"]))
            deadlines.sort(key=lambda x: x["id"])
            return {
                "task_id": tid,
                "status": "valid",
                "claim_deadlines": deadlines,
                "batches": batches,
                "batch_count": len(batches),
            }
        except Exception:
            return u.inv(tid, "BAD_INPUT")

    def fn_render_qpa_median(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "BAD_INPUT")
            req = ("cpt", "msa", "spec", "bp", "contracts")
            miss = [k for k in req if d.get(k) is None]
            if miss:
                return u.need(tid, miss)
            cpt = u.str_id(d["cpt"], cap=40)
            msa = u.str_id(d["msa"], cap=40)
            spec = u.str_id(d["spec"], cap=40)
            bp = u.int_in(d["bp"], 1, 1000000)
            if cpt is None or msa is None or spec is None or bp is None:
                return u.inv(tid, "BAD_INPUT")
            contracts = d["contracts"]
            if not isinstance(contracts, list):
                return u.inv(tid, "BAD_INPUT")
            rates_by = {}
            for rec in contracts:
                if not isinstance(rec, dict):
                    return u.inv(tid, "BAD_INPUT")
                if "id" not in rec or "rate" not in rec:
                    return u.inv(tid, "BAD_INPUT")
                cid = u.str_id(rec["id"], cap=80)
                rate = u.int_in(rec["rate"], 0, 1000000000000)
                if cid is None or rate is None:
                    return u.inv(tid, "BAD_INPUT")
                if cid in rates_by:
                    if rates_by[cid] != rate:
                        return u.inv(tid, "BAD_INPUT")
                else:
                    rates_by[cid] = rate
            rates = sorted(rates_by.values())
            n = len(rates)
            if n == 0:
                return u.inv(tid, "BAD_INPUT")
            if n % 2 == 1:
                num = rates[n // 2]
                den = 1
            else:
                num = rates[n // 2 - 1] + rates[n // 2]
                den = 2
            median = u.div_he(num, den)
            adjusted = u.div_he(num * bp, den * 10000)
            return {
                "task_id": tid,
                "status": "valid",
                "rate_count": n,
                "median_cents": median,
                "cpiu_adjusted_cents": adjusted,
            }
        except Exception:
            return u.inv(tid, "BAD_INPUT")

    RENDER_FNS = {
        "med-nppes-bulk-delta-audit": fn_render_nppes_delta,
        "med-nsa-balance-bill-ban-check": fn_render_nsa_balance,
        "med-nsa-good-faith-estimate-math": fn_render_gfe_math,
        "med-nsa-idr-timeline-batch-calc": fn_render_idr_batch,
        "med-nsa-qpa-median-rate-calc": fn_render_qpa_median,
    }
    return RENDER_FNS


def _init_b2():
    def fn_chemo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("drug", "start_min", "stop_min") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("drug"), cap=80) is None:
            return u.inv(tid, "bad_drug")
        st = u.int_in(d.get("start_min"), 0, 1440)
        if st is None:
            return u.inv(tid, "bad_start")
        en = u.int_in(d.get("stop_min"), 0, 1440)
        if en is None:
            return u.inv(tid, "bad_stop")
        sv = d.get("seq_count", 0)
        if sv is None:
            sv = 0
        seq = u.int_in(sv, 0, 10)
        if seq is None:
            return u.inv(tid, "bad_seq")
        if en <= st:
            return u.inv(tid, "bad_window")
        dur = en - st
        extra = dur - 60
        add = (extra + 29) // 60 if extra > 0 else 0
        return {"task_id": tid, "status": "valid", "units_96413": 1, "units_96415": add, "units_96417": seq, "total_units": 1 + add + seq}

    def fn_mme(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("patient", "rx") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("patient"), cap=80) is None:
            return u.inv(tid, "bad_patient")
        rx = d.get("rx")
        if not isinstance(rx, list) or len(rx) < 1 or len(rx) > 20:
            return u.inv(tid, "bad_rx")
        thr = d.get("threshold_x100", 9000)
        if thr is None:
            thr = 9000
        thr = u.int_in(thr, 0, 1000000)
        if thr is None:
            return u.inv(tid, "bad_threshold")
        parsed = []
        for item in rx:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_rx")
            mg = u.int_in(item.get("mg"), 1, 100000)
            qty = u.int_in(item.get("qty"), 1, 100000)
            days = u.int_in(item.get("days"), 1, 365)
            fac = u.int_in(item.get("f"), 1, 1000)
            dt = u.parse_date(item.get("dt"))
            if mg is None or qty is None or days is None or fac is None or dt is None:
                return u.inv(tid, "bad_rx")
            parsed.append((dt, days, u.div_he(mg * qty * fac, days)))
        totals = {}
        for dt, days, daily in parsed:
            for i in range(days):
                day = dt + datetime.timedelta(days=i)
                totals[day] = totals.get(day, 0) + daily
        maxv = max(totals.values())
        over = sum(1 for v in totals.values() if v > thr)
        return {"task_id": tid, "status": "valid", "max_mme_x100": maxv, "days_over": over, "over_threshold": 1 if over > 0 else 0}

    def fn_apc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("claim", "lines") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("claim"), cap=80) is None:
            return u.inv(tid, "bad_claim")
        lines = d.get("lines")
        if not isinstance(lines, list) or len(lines) < 1 or len(lines) > 50:
            return u.inv(tid, "bad_line")
        allowed = {"J1", "Q1", "Q2", "Q3", "S", "T", "N"}
        parsed = []
        for it in lines:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_line")
            si = it.get("si")
            if not isinstance(si, str) or si not in allowed:
                return u.inv(tid, "bad_line")
            rate = u.int_in(it.get("rate"), 0, 1000000000)
            if rate is None:
                return u.inv(tid, "bad_line")
            units = it.get("units", 1)
            if units is None:
                units = 1
            units = u.int_in(units, 1, 1000)
            if units is None:
                return u.inv(tid, "bad_line")
            rank = it.get("rank", 0)
            if rank is None:
                rank = 0
            rank = u.int_in(rank, 0, 1000)
            if rank is None:
                return u.inv(tid, "bad_line")
            parsed.append((si, rate, units, rank))
        has_j1 = False
        best_rank = -1
        best_cents = 0
        for si, rate, units, rank in parsed:
            if si == "J1":
                has_j1 = True
                if rank > best_rank:
                    best_rank = rank
                    best_cents = rate * units
        if has_j1:
            return {"task_id": tid, "status": "valid", "total_cents": best_cents}
        total = 0
        tvals = []
        for si, rate, units, rank in parsed:
            if si == "S":
                total += rate * units
            elif si == "T":
                tvals.append(rate * units)
        tvals.sort(reverse=True)
        for idx, v in enumerate(tvals):
            if idx == 0:
                total += v
            else:
                total += u.div_he(v, 2)
        return {"task_id": tid, "status": "valid", "total_cents": total}

    def fn_j1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("claim", "lines") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("claim"), cap=80) is None:
            return u.inv(tid, "bad_claim")
        lines = d.get("lines")
        if not isinstance(lines, list) or len(lines) < 1 or len(lines) > 50:
            return u.inv(tid, "bad_line")
        allowed = {"J1", "F", "H", "L", "G", "N", "Q1", "Q2", "Q3", "T", "S"}
        parsed = []
        for it in lines:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_line")
            si = it.get("si")
            if not isinstance(si, str) or si not in allowed:
                return u.inv(tid, "bad_line")
            rate = u.int_in(it.get("rate"), 0, 1000000000)
            if rate is None:
                return u.inv(tid, "bad_line")
            units = it.get("units", 1)
            if units is None:
                units = 1
            units = u.int_in(units, 1, 1000)
            if units is None:
                return u.inv(tid, "bad_line")
            rank = it.get("rank", 0)
            if rank is None:
                rank = 0
            rank = u.int_in(rank, 0, 1000)
            if rank is None:
                return u.inv(tid, "bad_line")
            comp = it.get("complexity", 0)
            if comp is None:
                comp = 0
            comp = u.int_in(comp, 0, 100)
            if comp is None:
                return u.inv(tid, "bad_line")
            parsed.append((si, rate, units, rank, comp))
        found = False
        best_rank = -1
        best_cents = 0
        for si, rate, units, rank, comp in parsed:
            if si == "J1":
                found = True
                if rank > best_rank:
                    best_rank = rank
                    base = rate * units
                    best_cents = u.div_he(base * (100 + comp), 100)
        if not found:
            return u.inv(tid, "no_j1")
        kept = 0
        for si, rate, units, rank, comp in parsed:
            if si in ("F", "H", "L", "G"):
                kept += rate * units
        return {"task_id": tid, "status": "valid", "j1_cents": best_cents, "kept_cents": kept, "total_cents": best_cents + kept}

    def fn_or(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("service", "block", "cases") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        if u.str_id(d.get("service"), cap=80) is None:
            return u.inv(tid, "bad_service")
        block = u.int_in(d.get("block"), 1, 1440)
        if block is None:
            return u.inv(tid, "bad_block")
        cases = d.get("cases")
        if not isinstance(cases, list) or len(cases) < 1 or len(cases) > 50:
            return u.inv(tid, "bad_case")
        parsed = []
        for it in cases:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_case")
            room = u.str_id(it.get("room"), cap=20)
            start = u.int_in(it.get("start"), 0, 1440)
            end = u.int_in(it.get("end"), 0, 1440)
            if room is None or start is None or end is None or end <= start:
                return u.inv(tid, "bad_case")
            parsed.append((room, start, end))
        total_case = 0
        by_room = {}
        for room, start, end in parsed:
            total_case += end - start
            by_room.setdefault(room, []).append((start, end))
        turnover = 0
        for room, lst in by_room.items():
            lst.sort()
            for i in range(1, len(lst)):
                gap = lst[i][0] - lst[i - 1][1]
                if gap < 0:
                    return u.inv(tid, "bad_overlap")
                turnover += gap
        return {"task_id": tid, "status": "valid", "case_minutes": total_case, "turnover_minutes": turnover, "util_bps": u.div_he(total_case * 10000, block)}

    RENDER_FNS = {
        "med-oncology-chemo-admin-96413-tie": fn_chemo,
        "med-opioid-mme-daily-patient-sum": fn_mme,
        "med-opps-apc-status-ind-math": fn_apc,
        "med-opps-comprehensive-j1-bundle": fn_j1,
        "med-or-block-utilization-turnover": fn_or,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_ortho(tid, d, u):
        req = ("request_id", "lifetime_max_cents", "banding_pct", "months")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        if u.str_id(d["request_id"]) is None:
            return u.inv(tid, "invalid_input")
        lt = u.int_in(d["lifetime_max_cents"], 0, 100000000000)
        pct = u.int_in(d["banding_pct"], 0, 100)
        mo = u.int_in(d["months"], 1, 360)
        if lt is None or pct is None or mo is None:
            return u.inv(tid, "invalid_input")
        ini = u.div_he(lt * pct, 100)
        rem = lt - ini
        mon = u.div_he(rem, mo)
        mnt = mon * mo
        if mnt > rem:
            mnt = rem
        tot = ini + mnt
        return {"task_id": tid, "status": "valid", "initial_banding_cents": ini,
                "monthly_cents": mon, "months": mo, "total_maintenance_cents": mnt,
                "total_paid_cents": tot, "remaining_cents": lt - tot}

    def fn_render_osha(tid, d, u):
        req = ("request_id", "cases", "hours_worked")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        if u.str_id(d["request_id"]) is None:
            return u.inv(tid, "invalid_input")
        hrs = u.int_in(d["hours_worked"], 1, 1000000000)
        cs = d["cases"]
        if hrs is None or not isinstance(cs, list) or len(cs) > 50:
            return u.inv(tid, "invalid_input")
        ks = ("name", "bb", "da", "dr")
        n = pc = da = dr = dc = 0
        pidx = []
        for i, c in enumerate(cs):
            if not isinstance(c, dict):
                return u.inv(tid, "invalid_input")
            if any(k not in ks for k in c) or any(k not in c for k in ks):
                return u.inv(tid, "invalid_input")
            if u.str_id(c["name"]) is None or not isinstance(c["bb"], bool):
                return u.inv(tid, "invalid_input")
            a = u.int_in(c["da"], 0, 100000)
            r = u.int_in(c["dr"], 0, 100000)
            if a is None or r is None:
                return u.inv(tid, "invalid_input")
            n += 1
            da += a
            dr += r
            if c["bb"]:
                pc += 1
                pidx.append(i)
            if a > 0 or r > 0:
                dc += 1
        return {"task_id": tid, "status": "valid", "recordable_cases": n,
                "privacy_case_count": pc, "privacy_case_indices": pidx,
                "privacy_case_label": "Privacy Case", "days_away_total": da,
                "days_restricted_total": dr, "dart_cases": dc,
                "tcir_rate_tenths": u.div_he(n * 2000000, hrs),
                "dart_rate_tenths": u.div_he(dc * 2000000, hrs)}

    def fn_render_oxygen(tid, d, u):
        req = ("request_id", "month", "rental_cents", "contents_cents")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        if u.str_id(d["request_id"]) is None:
            return u.inv(tid, "invalid_input")
        month = u.int_in(d["month"], 1, 120)
        rent = u.int_in(d["rental_cents"], 0, 1000000000)
        cont = u.int_in(d["contents_cents"], 0, 1000000000)
        if month is None or rent is None or cont is None:
            return u.inv(tid, "invalid_input")
        billable = month <= 36
        rcharge = rent if billable else 0
        rmonths = month if month < 36 else 36
        rpaid = rent * rmonths
        cpaid = cont * month
        return {"task_id": tid, "status": "valid", "rental_billable": billable,
                "rental_charge_cents": rcharge, "contents_charge_cents": cont,
                "rental_paid_cumulative_cents": rpaid,
                "contents_paid_cumulative_cents": cpaid,
                "total_paid_cumulative_cents": rpaid + cpaid,
                "rental_cap_reached": month >= 37,
                "replacement_eligible": month >= 61}

    def fn_render_refund(tid, d, u):
        req = ("request_id", "guarantor_id", "encounters")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in req for k in d):
            return u.inv(tid, "invalid_input")
        if u.str_id(d["request_id"]) is None or u.str_id(d["guarantor_id"]) is None:
            return u.inv(tid, "invalid_input")
        es = d["encounters"]
        if not isinstance(es, list) or len(es) > 50:
            return u.inv(tid, "invalid_input")
        ks = ("eid", "bal", "open", "resp")
        cred = resp = 0
        for e in es:
            if not isinstance(e, dict):
                return u.inv(tid, "invalid_input")
            if any(k not in ks for k in e) or any(k not in e for k in ks):
                return u.inv(tid, "invalid_input")
            if u.str_id(e["eid"]) is None:
                return u.inv(tid, "invalid_input")
            if not isinstance(e["open"], bool) or not isinstance(e["resp"], bool):
                return u.inv(tid, "invalid_input")
            b = u.int_in(e["bal"], -1000000000, 1000000000)
            if b is None:
                return u.inv(tid, "invalid_input")
            if b < 0:
                cred += -b
            elif b > 0 and e["open"] and e["resp"]:
                resp += b
        applied = cred if cred < resp else resp
        refund = cred - applied
        remain = resp - applied
        return {"task_id": tid, "status": "valid", "total_credit_cents": cred,
                "total_responsibility_cents": resp, "applied_cents": applied,
                "refund_cents": refund, "remaining_responsibility_cents": remain,
                "net_balance_cents": remain - refund,
                "refund_check_batch_cents": refund,
                "zero_sum_ok": applied + refund == cred and applied + remain == resp}

    def fn_render_estimator(tid, d, u):
        req = ("request_id", "provider_id")
        allowed = ("request_id", "provider_id", "items", "items_csv")
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if any(k not in allowed for k in d):
            return u.inv(tid, "invalid_input")
        if u.str_id(d["request_id"]) is None or u.str_id(d["provider_id"]) is None:
            return u.inv(tid, "invalid_input")
        hasj = "items" in d
        hasc = "items_csv" in d
        if hasj and hasc:
            return u.inv(tid, "invalid_input")
        if not hasj and not hasc:
            return u.need(tid, ["items"])
        rows = []
        ks = ("cpt", "description", "negotiated_cents", "ancillary_cents", "in_network")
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
                if any(not isinstance(x, str) for x in row):
                    return u.inv(tid, "invalid_input")
                cpt = u.str_id(row[0], 20)
                desc = u.str_id(row[1], 200)
                neg = u.csv_int(row[2], 0, 1000000000)
                anc = u.csv_int(row[3], 0, 1000000000)
                inet = u.csv_bool(row[4])
                if cpt is None or desc is None or not desc.strip() or neg is None or anc is None or inet is None:
                    return u.inv(tid, "invalid_input")
                rows.append((neg, anc, inet))
        else:
            arr = d["items"]
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "invalid_input")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                if any(k not in ks for k in it) or any(k not in it for k in ks):
                    return u.inv(tid, "invalid_input")
                cpt = u.str_id(it["cpt"], 20)
                desc = u.str_id(it["description"], 200)
                neg = u.int_in(it["negotiated_cents"], 0, 1000000000)
                anc = u.int_in(it["ancillary_cents"], 0, 1000000000)
                inet = it["in_network"]
                if cpt is None or desc is None or not desc.strip() or neg is None or anc is None or not isinstance(inet, bool):
                    return u.inv(tid, "invalid_input")
                rows.append((neg, anc, inet))
        if not rows:
            return u.inv(tid, "invalid_input")
        tneg = sum(x[0] for x in rows)
        tanc = sum(x[1] for x in rows)
        inet_cnt = sum(1 for x in rows if x[2])
        return {"task_id": tid, "status": "valid", "item_count": len(rows),
                "total_negotiated_cents": tneg, "total_ancillary_cents": tanc,
                "total_estimated_cents": tneg + tanc, "in_network_count": inet_cnt,
                "all_descriptions_present": True}

    RENDER_FNS = {
        "med-ortho-banding-monthly-install": fn_render_ortho,
        "med-osha-300-300a-clinic-injury-log": fn_render_osha,
        "med-oxygen-e1390-36mo-cap-tracker": fn_render_oxygen,
        "med-patient-credit-refund-queue": fn_render_refund,
        "med-patient-estimator-price-list": fn_render_estimator,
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
