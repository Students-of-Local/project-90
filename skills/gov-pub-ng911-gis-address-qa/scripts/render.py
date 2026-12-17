#!/usr/bin/env python3
"""Deterministic renderer for gov-pub-ng911-gis-address-qa."""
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
  "gov-pub-ng911-gis-address-qa": "gov-pub-ng911-gis-address-qa",
  "gov-pub-nims-ics-responder-cert": "gov-pub-nims-ics-responder-cert",
  "gov-pub-noise-ordinance-db-audit": "gov-pub-noise-ordinance-db-audit",
  "gov-pub-notary-commission-audit": "gov-pub-notary-commission-audit",
  "gov-pub-nslp-free-reduced-meal": "gov-pub-nslp-free-reduced-meal",
  "gov-pub-prof-license-board-renew": "gov-pub-prof-license-board-renew",
  "gov-pub-public-comment-queue-plan": "gov-pub-public-comment-queue-plan",
  "gov-pub-public-defender-fpl-gate": "gov-pub-public-defender-fpl-gate",
  "gov-pub-rec-center-pos-deposit": "gov-pub-rec-center-pos-deposit",
  "gov-pub-records-pii-redact-scan": "gov-pub-records-pii-redact-scan",
  "gov-pub-records-retention-hold": "gov-pub-records-retention-hold",
  "gov-pub-restitution-priority-pay": "gov-pub-restitution-priority-pay",
  "gov-pub-rfp-sealed-bid-tabulate": "gov-pub-rfp-sealed-bid-tabulate",
  "gov-pub-rla-ballot-sample-math": "gov-pub-rla-ballot-sample-math",
  "gov-pub-row-trench-asphalt-bond": "gov-pub-row-trench-asphalt-bond",
  "gov-pub-solar-ev-fast-permit-qa": "gov-pub-solar-ev-fast-permit-qa",
  "gov-pub-sole-source-council-gate": "gov-pub-sole-source-council-gate",
  "gov-pub-solid-waste-tipping-tie": "gov-pub-solid-waste-tipping-tie",
  "gov-pub-stormwater-eru-fee-calc": "gov-pub-stormwater-eru-fee-calc",
  "gov-pub-street-closure-event-fee": "gov-pub-street-closure-event-fee"
}
REQ_FIELDS = {
  "gov-pub-ng911-gis-address-qa": [
    "segments"
  ],
  "gov-pub-nims-ics-responder-cert": [
    "role",
    "courses"
  ],
  "gov-pub-noise-ordinance-db-audit": [
    "readings"
  ],
  "gov-pub-notary-commission-audit": [
    "as_of",
    "notaries"
  ],
  "gov-pub-nslp-free-reduced-meal": [
    "households"
  ],
  "gov-pub-prof-license-board-renew": [
    "licensees"
  ],
  "gov-pub-public-comment-queue-plan": [
    "speakers"
  ],
  "gov-pub-public-defender-fpl-gate": [
    "applicants"
  ],
  "gov-pub-rec-center-pos-deposit": [
    "shifts"
  ],
  "gov-pub-records-pii-redact-scan": [
    "files"
  ],
  "gov-pub-records-retention-hold": [
    "series",
    "close_date",
    "retention_years"
  ],
  "gov-pub-restitution-priority-pay": [
    "restitution_cents",
    "court_costs_cents",
    "surcharges_cents",
    "probation_fees_cents"
  ],
  "gov-pub-rfp-sealed-bid-tabulate": [
    "price_weight",
    "tech_weight"
  ],
  "gov-pub-rla-ballot-sample-math": [
    "winner_votes",
    "runner_up_votes",
    "total_votes",
    "alpha_bps"
  ],
  "gov-pub-row-trench-asphalt-bond": [
    "length_ft",
    "width_ft",
    "pavement_age_years",
    "restoration_rate_cents",
    "degradation_pct",
    "bond_pct"
  ],
  "gov-pub-solar-ev-fast-permit-qa": [
    "main_a",
    "busbar_a",
    "pv_a",
    "ul1741",
    "added_psf",
    "limit_psf"
  ],
  "gov-pub-sole-source-council-gate": [
    "amount_cents",
    "sole_reason",
    "conflict_ok"
  ],
  "gov-pub-solid-waste-tipping-tie": [
    "carts35",
    "carts64",
    "carts96",
    "net_lbs",
    "tip_rate_cents",
    "vendor_bill_cents"
  ],
  "gov-pub-stormwater-eru-fee-calc": [
    "eru_sqft",
    "rate_cents",
    "utility_roll_cents",
    "parcels"
  ],
  "gov-pub-street-closure-event-fee": [
    "start_date",
    "end_date",
    "lanes",
    "officers",
    "hours",
    "detail_rate_cents",
    "barricade_rate_cents",
    "noise_fee_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-pub-ng911-gis-address-qa": [
    "segments",
    "segments_csv"
  ],
  "gov-pub-nims-ics-responder-cert": [
    "courses",
    "role"
  ],
  "gov-pub-noise-ordinance-db-audit": [
    "readings",
    "readings_csv"
  ],
  "gov-pub-notary-commission-audit": [
    "as_of",
    "notaries",
    "notaries_csv"
  ],
  "gov-pub-nslp-free-reduced-meal": [
    "households",
    "households_csv"
  ],
  "gov-pub-prof-license-board-renew": [
    "licensees",
    "licensees_csv"
  ],
  "gov-pub-public-comment-queue-plan": [
    "speakers",
    "speakers_csv"
  ],
  "gov-pub-public-defender-fpl-gate": [
    "applicants",
    "applicants_csv"
  ],
  "gov-pub-rec-center-pos-deposit": [
    "shifts"
  ],
  "gov-pub-records-pii-redact-scan": [
    "files"
  ],
  "gov-pub-records-retention-hold": [
    "active_hold_series",
    "close_date",
    "retention_years",
    "series"
  ],
  "gov-pub-restitution-priority-pay": [
    "court_costs_cents",
    "probation_fees_cents",
    "receipts",
    "receipts_csv",
    "restitution_cents",
    "surcharges_cents"
  ],
  "gov-pub-rfp-sealed-bid-tabulate": [
    "bids",
    "bids_csv",
    "price_weight",
    "tech_weight"
  ],
  "gov-pub-rla-ballot-sample-math": [
    "alpha_bps",
    "runner_up_votes",
    "total_votes",
    "winner_votes"
  ],
  "gov-pub-row-trench-asphalt-bond": [
    "bond_pct",
    "degradation_pct",
    "length_ft",
    "pavement_age_years",
    "restoration_rate_cents",
    "width_ft"
  ],
  "gov-pub-solar-ev-fast-permit-qa": [
    "added_psf",
    "busbar_a",
    "limit_psf",
    "main_a",
    "pv_a",
    "ul1741"
  ],
  "gov-pub-sole-source-council-gate": [
    "amount_cents",
    "conflict_ok",
    "sole_reason"
  ],
  "gov-pub-solid-waste-tipping-tie": [
    "carts35",
    "carts64",
    "carts96",
    "net_lbs",
    "tip_rate_cents",
    "vendor_bill_cents"
  ],
  "gov-pub-stormwater-eru-fee-calc": [
    "eru_sqft",
    "parcels",
    "parcels_csv",
    "rate_cents",
    "utility_roll_cents"
  ],
  "gov-pub-street-closure-event-fee": [
    "barricade_rate_cents",
    "detail_rate_cents",
    "end_date",
    "hours",
    "lanes",
    "noise_fee_cents",
    "officers",
    "start_date"
  ]
}.items()}
CSV_MODES = {
  "gov-pub-ng911-gis-address-qa": [
    "segments",
    "segments_csv"
  ],
  "gov-pub-noise-ordinance-db-audit": [
    "readings",
    "readings_csv"
  ],
  "gov-pub-notary-commission-audit": [
    "notaries",
    "notaries_csv"
  ],
  "gov-pub-nslp-free-reduced-meal": [
    "households",
    "households_csv"
  ],
  "gov-pub-prof-license-board-renew": [
    "licensees",
    "licensees_csv"
  ],
  "gov-pub-public-comment-queue-plan": [
    "speakers",
    "speakers_csv"
  ],
  "gov-pub-public-defender-fpl-gate": [
    "applicants",
    "applicants_csv"
  ],
  "gov-pub-restitution-priority-pay": [
    "receipts",
    "receipts_csv"
  ],
  "gov-pub-rfp-sealed-bid-tabulate": [
    "bids",
    "bids_csv"
  ],
  "gov-pub-stormwater-eru-fee-calc": [
    "parcels",
    "parcels_csv"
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
    def fn_render_ng911(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_req")
        rows = []
        if "segments" in d and d["segments"] is not None:
            v = d["segments"]
            if not isinstance(v, list):
                return u.inv(tid, "bad_segments")
            for it in v:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_segments")
                side = it.get("side")
                if not isinstance(side, str) or side not in ("L", "R"):
                    return u.inv(tid, "bad_side")
                lo = u.int_in(it.get("low"), 1, 99999)
                hi = u.int_in(it.get("high"), 1, 99999)
                if lo is None or hi is None:
                    return u.inv(tid, "bad_range")
                esn = it.get("esn", "")
                msag = it.get("msag", "")
                if not isinstance(esn, str) or not isinstance(msag, str):
                    return u.inv(tid, "bad_seg")
                rows.append((side, lo, hi, esn, msag))
        elif "segments_csv" in d and d["segments_csv"] is not None:
            raw = d["segments_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(raw, ("side", "low", "high", "esn", "msag"), max_rows=50)
            if tbl is None:
                return u.inv(tid, "bad_csv")
            for r in tbl:
                side = r[0]
                if side not in ("L", "R"):
                    return u.inv(tid, "bad_side")
                lo = u.csv_int(r[1], 1, 99999)
                hi = u.csv_int(r[2], 1, 99999)
                if lo is None or hi is None:
                    return u.inv(tid, "bad_range")
                rows.append((side, lo, hi, r[3], r[4]))
        else:
            return u.need(tid, ["segments"])
        re_n = 0
        for side, lo, hi, esn, msag in rows:
            bad = lo > hi
            if side == "L":
                if lo % 2 == 0 or hi % 2 == 0:
                    bad = True
            else:
                if lo % 2 == 1 or hi % 2 == 1:
                    bad = True
            if bad:
                re_n += 1
        ov = 0
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                if rows[i][0] == rows[j][0] and rows[i][1] <= rows[j][2] and rows[j][1] <= rows[i][2]:
                    ov += 1
        orp = 0
        for row in rows:
            if row[3].strip() == "" or row[4].strip() == "":
                orp += 1
        return {"task_id": tid, "status": "valid", "range_errors": re_n, "overlaps": ov, "orphans": orp,
                "pass": re_n == 0 and ov == 0 and orp == 0}

    def fn_render_nims(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_req")
        miss_req = []
        for f in ("role", "courses"):
            if f not in d or d[f] is None:
                miss_req.append(f)
        if miss_req:
            return u.need(tid, miss_req)
        role = d["role"]
        if not isinstance(role, str) or role not in ("line", "supervisor", "eoc_command"):
            return u.inv(tid, "bad_role")
        courses = d["courses"]
        if not isinstance(courses, list):
            return u.inv(tid, "bad_courses")
        valid_ids = ("100", "200", "300", "400", "700", "800")
        for c in courses:
            if not isinstance(c, str) or c not in valid_ids:
                return u.inv(tid, "bad_course")
        have = set(courses)
        if role == "line":
            need = ("100", "200", "700", "800")
        elif role == "supervisor":
            need = ("100", "200", "300", "700", "800")
        else:
            need = ("100", "200", "300", "400", "700", "800")
        mc = 0
        for c in need:
            if c not in have:
                mc += 1
        return {"task_id": tid, "status": "valid", "role": role, "missing_count": mc, "eligible": mc == 0}

    def fn_render_noise(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_req")
        readings = []
        if "readings" in d and d["readings"] is not None:
            v = d["readings"]
            if not isinstance(v, list):
                return u.inv(tid, "bad_readings")
            for it in v:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_readings")
                z = it.get("zone")
                p = it.get("period")
                if not isinstance(z, str) or z not in ("residential", "commercial", "industrial"):
                    return u.inv(tid, "bad_zone")
                if not isinstance(p, str) or p not in ("day", "night"):
                    return u.inv(tid, "bad_period")
                lq = u.int_in(it.get("leq"), 0, 200)
                lm = u.int_in(it.get("lmax"), 0, 200)
                if lq is None or lm is None:
                    return u.inv(tid, "bad_level")
                readings.append((z, p, lq, lm))
        elif "readings_csv" in d and d["readings_csv"] is not None:
            raw = d["readings_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(raw, ("zone", "period", "leq", "lmax"), max_rows=50)
            if tbl is None:
                return u.inv(tid, "bad_csv")
            for r in tbl:
                z = r[0]
                p = r[1]
                if z not in ("residential", "commercial", "industrial"):
                    return u.inv(tid, "bad_zone")
                if p not in ("day", "night"):
                    return u.inv(tid, "bad_period")
                lq = u.csv_int(r[2], 0, 200)
                lm = u.csv_int(r[3], 0, 200)
                if lq is None or lm is None:
                    return u.inv(tid, "bad_level")
                readings.append((z, p, lq, lm))
        else:
            return u.need(tid, ["readings"])
        caps = {("residential", "day"): 65, ("residential", "night"): 55,
                ("commercial", "day"): 70, ("commercial", "night"): 60,
                ("industrial", "day"): 75, ("industrial", "night"): 70}
        le = 0
        lx = 0
        for z, p, lq, lm in readings:
            cap = caps[(z, p)]
            if lq > cap:
                le += 1
            if lm > cap:
                lx += 1
        return {"task_id": tid, "status": "valid", "count": len(readings), "leq_exceed": le,
                "lmax_exceed": lx, "pass": le == 0 and lx == 0}

    def fn_render_notary(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_req")
        missing = []
        if "as_of" not in d or d["as_of"] is None:
            missing.append("as_of")
        if not (("notaries" in d and d["notaries"] is not None) or
                ("notaries_csv" in d and d["notaries_csv"] is not None)):
            missing.append("notaries")
        if missing:
            return u.need(tid, missing)
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        recs = []
        if "notaries" in d and d["notaries"] is not None:
            v = d["notaries"]
            if not isinstance(v, list):
                return u.inv(tid, "bad_notaries")
            for it in v:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_notaries")
                ce = u.parse_date(it.get("commission_exp"))
                be = u.parse_date(it.get("bond_exp"))
                if ce is None or be is None:
                    return u.inv(tid, "bad_date")
                ron = it.get("ron")
                if not isinstance(ron, bool):
                    return u.inv(tid, "bad_ron")
                seq = u.int_in(it.get("journal_seq"), 1, 100000)
                if seq is None:
                    return u.inv(tid, "bad_seq")
                recs.append((ce, be, ron, seq))
        elif "notaries_csv" in d and d["notaries_csv"] is not None:
            raw = d["notaries_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(raw, ("name", "ce", "be", "ron", "seq"), max_rows=50)
            if tbl is None:
                return u.inv(tid, "bad_csv")
            for r in tbl:
                ce = u.parse_date(r[1])
                be = u.parse_date(r[2])
                if ce is None or be is None:
                    return u.inv(tid, "bad_date")
                ron = u.csv_bool(r[3])
                if ron is None:
                    return u.inv(tid, "bad_ron")
                seq = u.csv_int(r[4], 1, 100000)
                if seq is None:
                    return u.inv(tid, "bad_seq")
                recs.append((ce, be, ron, seq))
        else:
            return u.need(tid, ["notaries"])
        ce_n = 0
        be_n = 0
        ron_n = 0
        seqs = []
        for ce, be, ron, seq in recs:
            if ce < as_of:
                ce_n += 1
            if be < as_of:
                be_n += 1
            if ron:
                ron_n += 1
            seqs.append(seq)
        seqs.sort()
        jok = all(seqs[i] == i + 1 for i in range(len(seqs)))
        return {"task_id": tid, "status": "valid", "records": len(recs), "commission_expired": ce_n,
                "bond_expired": be_n, "ron_endorsed": ron_n, "journal_ok": jok,
                "pass": ce_n == 0 and be_n == 0 and jok}

    def fn_render_nslp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_req")
        recs = []
        if "households" in d and d["households"] is not None:
            v = d["households"]
            if not isinstance(v, list):
                return u.inv(tid, "bad_households")
            for it in v:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_households")
                size = u.int_in(it.get("size"), 1, 12)
                income = u.int_in(it.get("income"), 0, 100000000)
                if size is None or income is None:
                    return u.inv(tid, "bad_num")
                freq = it.get("freq")
                if not isinstance(freq, str) or freq not in ("weekly", "biweekly", "monthly", "annual"):
                    return u.inv(tid, "bad_freq")
                cat = it.get("cat", "none")
                if not isinstance(cat, str) or cat not in ("none", "snap", "foster"):
                    return u.inv(tid, "bad_cat")
                recs.append((size, income, freq, cat))
        elif "households_csv" in d and d["households_csv"] is not None:
            raw = d["households_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(raw, ("size", "income", "freq", "cat"), max_rows=50)
            if tbl is None:
                return u.inv(tid, "bad_csv")
            for r in tbl:
                size = u.csv_int(r[0], 1, 12)
                income = u.csv_int(r[1], 0, 100000000)
                if size is None or income is None:
                    return u.inv(tid, "bad_num")
                freq = r[2]
                if freq not in ("weekly", "biweekly", "monthly", "annual"):
                    return u.inv(tid, "bad_freq")
                cat = r[3]
                if cat not in ("none", "snap", "foster"):
                    return u.inv(tid, "bad_cat")
                recs.append((size, income, freq, cat))
        else:
            return u.need(tid, ["households"])
        mult = {"weekly": 52, "biweekly": 26, "monthly": 12, "annual": 1}
        free_n = 0
        red_n = 0
        paid_n = 0
        for size, income, freq, cat in recs:
            annual = income * mult[freq]
            fpl = 15650 + 5470 * (size - 1)
            free_cap = u.div_he(fpl * 130, 100)
            red_cap = u.div_he(fpl * 185, 100)
            if cat == "snap" or cat == "foster":
                free_n += 1
            elif annual <= free_cap:
                free_n += 1
            elif annual <= red_cap:
                red_n += 1
            else:
                paid_n += 1
        return {"task_id": tid, "status": "valid", "households": len(recs), "free_n": free_n,
                "reduced_n": red_n, "paid_n": paid_n}

    RENDER_FNS = {
        "gov-pub-ng911-gis-address-qa": fn_render_ng911,
        "gov-pub-nims-ics-responder-cert": fn_render_nims,
        "gov-pub-noise-ordinance-db-audit": fn_render_noise,
        "gov-pub-notary-commission-audit": fn_render_notary,
        "gov-pub-nslp-free-reduced-meal": fn_render_nslp,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_license(tid, d, u):
        try:
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            if d.get("licensees_csv") is not None:
                rows = u.parse_csv(d.get("licensees_csv"), ("id", "fp", "ce", "mal", "late_days", "fee"), 100)
                if rows is None or not rows or len(rows) > 100:
                    return u.inv(tid, "bad_input")
                recs = []
                for r in rows:
                    if type(r) not in (list, tuple) or len(r) != 6:
                        return u.inv(tid, "bad_input")
                    rid = u.str_id(r[0])
                    fp = u.csv_bool(r[1])
                    ce = u.csv_int(r[2], 0, 200)
                    mal = u.csv_bool(r[3])
                    ld = u.csv_int(r[4], 0, 3650)
                    fee = u.csv_int(r[5], 0, 10000000)
                    if rid is None or fp is None or ce is None or mal is None or ld is None or fee is None:
                        return u.inv(tid, "bad_input")
                    recs.append((rid, bool(fp), ce, bool(mal), ld, fee))
            elif d.get("licensees") is not None:
                arr = d.get("licensees")
                if type(arr) is not list or not (1 <= len(arr) <= 100):
                    return u.inv(tid, "bad_input")
                recs = []
                for it in arr:
                    if type(it) is not dict:
                        return u.inv(tid, "bad_input")
                    rid = u.str_id(it.get("id"))
                    fp = it.get("fp")
                    ce = u.int_in(it.get("ce"), 0, 200)
                    mal = it.get("mal")
                    ld = u.int_in(it.get("late_days"), 0, 3650)
                    fee = u.int_in(it.get("fee"), 0, 10000000)
                    if rid is None or type(fp) is not bool or ce is None or type(mal) is not bool or ld is None or fee is None:
                        return u.inv(tid, "bad_input")
                    recs.append((rid, fp, ce, mal, ld, fee))
            else:
                return u.need(tid, ["licensees"])
            items = []
            total = 0
            denied = 0
            for idx, (rid, fp, ce, mal, ld, fee) in enumerate(recs):
                ok = bool(fp) and bool(mal) and ce >= 20
                if not ok:
                    tier = "denied"
                    out_fee = 0
                    denied += 1
                elif ld == 0:
                    tier = "timely"
                    out_fee = fee
                else:
                    tier = "late"
                    out_fee = fee + u.div_he(fee, 2)
                total += out_fee
                items.append({"i": idx, "ok": ok, "tier": tier, "fee": out_fee})
            return {"task_id": tid, "status": "valid", "items": items, "total": total, "denied": denied}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_comment(tid, d, u):
        try:
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            if d.get("speakers_csv") is not None:
                rows = u.parse_csv(d.get("speakers_csv"), ("agenda", "name"), 100)
                if rows is None or not rows or len(rows) > 100:
                    return u.inv(tid, "bad_input")
                agendas = []
                for r in rows:
                    if type(r) not in (list, tuple) or len(r) != 2:
                        return u.inv(tid, "bad_input")
                    ag = u.csv_int(r[0], 1, 200)
                    nm = u.str_id(r[1])
                    if ag is None or nm is None:
                        return u.inv(tid, "bad_input")
                    agendas.append(ag)
            elif d.get("speakers") is not None:
                arr = d.get("speakers")
                if type(arr) is not list or not (1 <= len(arr) <= 100):
                    return u.inv(tid, "bad_input")
                agendas = []
                for it in arr:
                    if type(it) is not dict:
                        return u.inv(tid, "bad_input")
                    ag = u.int_in(it.get("agenda"), 1, 200)
                    nm = u.str_id(it.get("name"))
                    if ag is None or nm is None:
                        return u.inv(tid, "bad_input")
                    agendas.append(ag)
            else:
                return u.need(tid, ["speakers"])
            n = len(agendas)
            slot = 90 if n > 20 else 180
            cap = 1800
            max_slots = u.div_he(cap, slot)
            slots = n if n <= max_slots else max_slots
            assigned = []
            for k in range(slots):
                assigned.append({"order": k + 1, "agenda": agendas[k], "start": k * slot})
            return {"task_id": tid, "status": "valid", "slot_sec": slot, "assigned": assigned, "total_sec": slots * slot, "skipped": n - slots}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_fpl(tid, d, u):
        try:
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            if d.get("applicants_csv") is not None:
                rows = u.parse_csv(d.get("applicants_csv"), ("size", "income", "assets", "expanded"), 100)
                if rows is None or not rows or len(rows) > 100:
                    return u.inv(tid, "bad_input")
                recs = []
                for r in rows:
                    if type(r) not in (list, tuple) or len(r) != 4:
                        return u.inv(tid, "bad_input")
                    sz = u.csv_int(r[0], 1, 12)
                    inc = u.csv_int(r[1], 0, 10000000000)
                    ass = u.csv_int(r[2], 0, 10000000000)
                    exp = u.csv_bool(r[3])
                    if sz is None or inc is None or ass is None or exp is None:
                        return u.inv(tid, "bad_input")
                    recs.append((sz, inc, ass, bool(exp)))
            elif d.get("applicants") is not None:
                arr = d.get("applicants")
                if type(arr) is not list or not (1 <= len(arr) <= 100):
                    return u.inv(tid, "bad_input")
                recs = []
                for it in arr:
                    if type(it) is not dict:
                        return u.inv(tid, "bad_input")
                    sz = u.int_in(it.get("size"), 1, 12)
                    inc = u.int_in(it.get("income"), 0, 10000000000)
                    ass = u.int_in(it.get("assets"), 0, 10000000000)
                    exp = it.get("expanded")
                    if sz is None or inc is None or ass is None or type(exp) is not bool:
                        return u.inv(tid, "bad_input")
                    recs.append((sz, inc, ass, exp))
            else:
                return u.need(tid, ["applicants"])
            items = []
            eligible = 0
            waived = 0
            for idx, (sz, inc, ass, exp) in enumerate(recs):
                base = 1500000 + (sz - 1) * 540000
                cap = u.div_he(base * (200 if exp else 125), 100)
                limit = 300000 + (sz - 1) * 100000
                ok = inc <= cap and ass <= limit
                wv = ok and inc <= u.div_he(base * 125, 100)
                if ok:
                    eligible += 1
                if wv:
                    waived += 1
                items.append({"i": idx, "ok": ok, "waived": wv})
            return {"task_id": tid, "status": "valid", "items": items, "eligible": eligible, "waived": waived}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_pos(tid, d, u):
        try:
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            if d.get("shifts") is None:
                return u.need(tid, ["shifts"])
            arr = d.get("shifts")
            if type(arr) is not list or not (1 <= len(arr) <= 100):
                return u.inv(tid, "bad_input")
            items = []
            deposit_total = 0
            over_total = 0
            for idx, it in enumerate(arr):
                if type(it) is not dict:
                    return u.inv(tid, "bad_input")
                passes = u.int_in(it.get("passes"), 0, 1000000000)
                adm = u.int_in(it.get("admissions"), 0, 1000000000)
                rent = u.int_in(it.get("rentals"), 0, 1000000000)
                voids = u.int_in(it.get("voids"), 0, 1000000000)
                card = u.int_in(it.get("card"), 0, 1000000000)
                cash = u.int_in(it.get("cash"), 0, 1000000000)
                flt = u.int_in(it.get("float"), 0, 1000000000)
                if passes is None or adm is None or rent is None or voids is None or card is None or cash is None or flt is None:
                    return u.inv(tid, "bad_input")
                net = passes + adm + rent - voids
                if net < 0 or card > net or flt > cash:
                    return u.inv(tid, "bad_input")
                over = cash - flt - (net - card)
                dep = (cash - flt) + card
                deposit_total += dep
                over_total += over
                items.append({"i": idx, "net": net, "over": over, "deposit": dep})
            return {"task_id": tid, "status": "valid", "items": items, "deposit_total": deposit_total, "over_total": over_total}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_pii(tid, d, u):
        try:
            import re
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            if d.get("files") is None:
                return u.need(tid, ["files"])
            arr = d.get("files")
            if type(arr) is not list or not (1 <= len(arr) <= 100):
                return u.inv(tid, "bad_input")
            p_ssn = re.compile(r"(?<![0-9])[0-9]{3}-[0-9]{2}-[0-9]{4}(?![0-9])")
            p_dob = re.compile(r"(?<![0-9])(?:0[1-9]|1[0-2])/(?:0[1-9]|[12][0-9]|3[01])/(?:19|20)[0-9]{2}(?![0-9])")
            p_dl = re.compile(r"\b[A-Z][0-9]{7}\b")
            p_bank = re.compile(r"(?<![0-9])[0-9]{9,17}(?![0-9])")
            p_juv = re.compile(r"\bJUV-[0-9]{4,8}\b")
            items = []
            total = 0
            clean = 0
            for idx, it in enumerate(arr):
                if type(it) is not dict:
                    return u.inv(tid, "bad_input")
                nm = u.str_id(it.get("name"))
                tx = it.get("text")
                if nm is None or type(tx) is not str or len(tx) > 10000:
                    return u.inv(tid, "bad_input")
                c_ssn = len(p_ssn.findall(tx))
                c_dob = len(p_dob.findall(tx))
                c_dl = len(p_dl.findall(tx))
                c_bank = len(p_bank.findall(tx))
                c_juv = len(p_juv.findall(tx))
                leaks = c_ssn + c_dob + c_dl + c_bank + c_juv
                total += leaks
                if leaks == 0:
                    clean += 1
                items.append({"i": idx, "ssn": c_ssn, "dob": c_dob, "dl": c_dl, "bank": c_bank, "juv": c_juv})
            return {"task_id": tid, "status": "valid", "items": items, "leaks": total, "clean": clean}
        except Exception:
            return u.inv(tid, "bad_input")

    RENDER_FNS = {
        "gov-pub-prof-license-board-renew": fn_render_license,
        "gov-pub-public-comment-queue-plan": fn_render_comment,
        "gov-pub-public-defender-fpl-gate": fn_render_fpl,
        "gov-pub-rec-center-pos-deposit": fn_render_pos,
        "gov-pub-records-pii-redact-scan": fn_render_pii,
    }

    _LICENSE_DEV_CSV = "id,fp,ce,mal,late_days,fee\na,true,20,true,0,10000\nb,true,20,true,30,20000\nc,false,10,false,0,5000"

    _LICENSE_HEL_CSV = "id,fp,ce,mal,late_days,fee\nd,true,24,true,10,12000\ne,false,30,true,0,9000"

    _COMMENT_DEV_CSV = "agenda,name\n" + "\n".join(str(i) + ",a" for i in range(1, 22))

    _COMMENT_HEL_CSV = "agenda,name\n3,c\n4,d"

    _FPL_DEV_CSV = "size,income,assets,expanded\n1,1500000,100000,false\n2,3000000,200000,true\n1,2000000,400000,false"

    _FPL_HEL_CSV = "size,income,assets,expanded\n1,1900000,100000,true\n1,1000000,500000,false"
    return RENDER_FNS


def _init_b2():
    def render_retention_hold(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("series", "close_date", "retention_years")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        series = u.str_id(d.get("series"))
        if series is None:
            return u.inv(tid, "bad_series")
        close = u.parse_date(d.get("close_date"))
        if close is None:
            return u.inv(tid, "bad_close_date")
        years = u.int_in(d.get("retention_years"), 1, 100)
        if years is None:
            return u.inv(tid, "bad_retention_years")
        hold = d.get("active_hold_series")
        blocked = False
        if hold is not None:
            hs = u.str_id(hold)
            if hs is None:
                return u.inv(tid, "bad_hold_series")
            blocked = (hs == series)
        y = close.year + years
        m = close.month
        day = close.day
        if m == 2 and day == 29:
            try:
                datetime.date(y, 2, 29)
            except ValueError:
                day = 28
        elig = datetime.date(y, m, day)
        return {"task_id": tid, "status": "valid", "eligible_date": elig.isoformat(), "destruction_blocked": blocked}

    def render_restitution_waterfall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("restitution_cents", "court_costs_cents", "surcharges_cents", "probation_fees_cents")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        r = u.int_in(d.get("restitution_cents"), 0, 10**12)
        c = u.int_in(d.get("court_costs_cents"), 0, 10**12)
        s = u.int_in(d.get("surcharges_cents"), 0, 10**12)
        p = u.int_in(d.get("probation_fees_cents"), 0, 10**12)
        if r is None or c is None or s is None or p is None:
            return u.inv(tid, "bad_balance")
        total = 0
        receipts = d.get("receipts")
        receipts_csv = d.get("receipts_csv")
        if receipts is not None:
            if not isinstance(receipts, list):
                return u.inv(tid, "bad_receipts")
            for item in receipts:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_receipts")
                amt = u.int_in(item.get("amount_cents"), 0, 10**12)
                if amt is None:
                    return u.inv(tid, "bad_receipts")
                total += amt
        elif receipts_csv is not None:
            if not isinstance(receipts_csv, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(receipts_csv, ("receipt_id", "amount_cents"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            if len(rows) > 0 and isinstance(rows[0], (list, tuple)) and len(rows[0]) == 2 and rows[0][0] == "receipt_id" and rows[0][1] == "amount_cents":
                rows = rows[1:]
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_csv")
                if u.str_id(row[0]) is None:
                    return u.inv(tid, "bad_csv")
                amt = u.csv_int(row[1], 0, 10**12)
                if amt is None:
                    return u.inv(tid, "bad_csv")
                total += amt
        else:
            return u.need(tid, ["receipts_csv"])
        pay_r = total if total <= r else r
        rem = total - pay_r
        pay_c = rem if rem <= c else c
        rem -= pay_c
        pay_s = rem if rem <= s else s
        rem -= pay_s
        pay_p = rem if rem <= p else p
        rem -= pay_p
        return {
            "task_id": tid,
            "status": "valid",
            "total_collected_cents": total,
            "restitution_paid_cents": pay_r,
            "court_costs_paid_cents": pay_c,
            "surcharges_paid_cents": pay_s,
            "probation_fees_paid_cents": pay_p,
            "unallocated_cents": rem,
        }

    def render_rfp_tabulate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("price_weight", "tech_weight")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        pw = u.int_in(d.get("price_weight"), 0, 100)
        tw = u.int_in(d.get("tech_weight"), 0, 100)
        if pw is None or tw is None:
            return u.inv(tid, "bad_weight")
        if pw + tw != 100:
            return u.inv(tid, "weights_not_100")
        rows = []
        bids = d.get("bids")
        bids_csv = d.get("bids_csv")
        if bids is not None:
            if not isinstance(bids, list) or len(bids) == 0 or len(bids) > 50:
                return u.inv(tid, "bad_bids")
            for item in bids:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_bids")
                v = u.str_id(item.get("vendor"))
                b = u.int_in(item.get("bid_cents"), 1, 10**12)
                t = u.int_in(item.get("technical_score"), 0, 100)
                if v is None or b is None or t is None:
                    return u.inv(tid, "bad_bids")
                rows.append((v, b, t))
        elif bids_csv is not None:
            if not isinstance(bids_csv, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(bids_csv, ("vendor", "bid_cents", "technical_score"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if len(parsed) > 0 and isinstance(parsed[0], (list, tuple)) and len(parsed[0]) == 3 and parsed[0][0] == "vendor" and parsed[0][1] == "bid_cents" and parsed[0][2] == "technical_score":
                parsed = parsed[1:]
            if len(parsed) == 0:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_csv")
                v = u.str_id(row[0])
                b = u.csv_int(row[1], 1, 10**12)
                t = u.csv_int(row[2], 0, 100)
                if v is None or b is None or t is None:
                    return u.inv(tid, "bad_csv")
                rows.append((v, b, t))
        else:
            return u.need(tid, ["bids_csv"])
        lowest = min(x[1] for x in rows)
        scored = []
        for v, b, t in rows:
            price_m = u.div_he(lowest * pw * 1000, b)
            tech_m = u.div_he(t * tw * 1000, 100)
            scored.append((v, price_m + tech_m))
        scored.sort(key=lambda x: (-x[1], x[0]))
        out_scores = [{"vendor": v, "score_milli": s} for v, s in scored]
        return {
            "task_id": tid,
            "status": "valid",
            "lowest_bid_cents": lowest,
            "weight_sum": pw + tw,
            "awarded_vendor": scored[0][0],
            "scores": out_scores,
        }

    def render_rla_sample(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("winner_votes", "runner_up_votes", "total_votes", "alpha_bps")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        w = u.int_in(d.get("winner_votes"), 0, 10**12)
        r = u.int_in(d.get("runner_up_votes"), 0, 10**12)
        tot = u.int_in(d.get("total_votes"), 1, 10**12)
        ab = u.int_in(d.get("alpha_bps"), 1, 5000)
        if w is None or r is None or tot is None:
            return u.inv(tid, "bad_votes")
        if ab is None:
            return u.inv(tid, "bad_alpha")
        if w <= r:
            return u.inv(tid, "invalid_margin")
        if w + r > tot:
            return u.inv(tid, "bad_votes")
        margin = w - r
        base_num = tot - margin
        n = 0
        left = 10000
        right = ab
        while left > right:
            n += 1
            if n > 5000:
                return u.inv(tid, "sample_too_large")
            left *= base_num
            right *= tot
        return {"task_id": tid, "status": "valid", "margin_votes": margin, "sample_size_n": n}

    def render_trench_bond(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("length_ft", "width_ft", "pavement_age_years", "restoration_rate_cents", "degradation_pct", "bond_pct")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        L = u.int_in(d.get("length_ft"), 1, 100000)
        W = u.int_in(d.get("width_ft"), 1, 100000)
        age = u.int_in(d.get("pavement_age_years"), 0, 200)
        rate = u.int_in(d.get("restoration_rate_cents"), 0, 10**9)
        deg = u.int_in(d.get("degradation_pct"), 0, 1000)
        bondp = u.int_in(d.get("bond_pct"), 0, 1000)
        if L is None or W is None:
            return u.inv(tid, "bad_dimensions")
        if age is None:
            return u.inv(tid, "bad_age")
        if rate is None:
            return u.inv(tid, "bad_rate")
        if deg is None or bondp is None:
            return u.inv(tid, "bad_pct")
        area = L * W
        base = area * rate
        newly = age < 5
        surcharge = u.div_he(base * deg, 100) if newly else 0
        subtotal = base + surcharge
        bond = u.div_he(subtotal * bondp, 100)
        total = subtotal + bond
        return {
            "task_id": tid,
            "status": "valid",
            "area_sqft": area,
            "base_cost_cents": base,
            "degradation_surcharge_cents": surcharge,
            "bond_cents": bond,
            "total_fee_cents": total,
        }

    RENDER_FNS = {
        "gov-pub-records-retention-hold": render_retention_hold,
        "gov-pub-restitution-priority-pay": render_restitution_waterfall,
        "gov-pub-rfp-sealed-bid-tabulate": render_rfp_tabulate,
        "gov-pub-rla-ballot-sample-math": render_rla_sample,
        "gov-pub-row-trench-asphalt-bond": render_trench_bond,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_solar(tid, d, u):
        main = u.int_in(d.get("main_a"), 1, 400)
        bus = u.int_in(d.get("busbar_a"), 1, 1200)
        pv = u.int_in(d.get("pv_a"), 1, 400)
        psf = u.int_in(d.get("added_psf"), 0, 200)
        lim = u.int_in(d.get("limit_psf"), 1, 300)
        ul = d.get("ul1741")
        if main is None or bus is None or pv is None or psf is None or lim is None or type(ul) is not bool:
            return u.inv(tid, "bad_val")
        if main > bus:
            return u.inv(tid, "bad_val")
        total = main + pv
        allow = u.div_he(bus * 6, 5)
        nec = total * 5 <= bus * 6
        struct_ok = psf <= lim
        return {
            "task_id": tid,
            "status": "valid",
            "total_a": total,
            "allowance_a": allow,
            "nec_ok": nec,
            "ul_ok": ul,
            "struct_ok": struct_ok,
            "approved": nec and ul and struct_ok,
        }

    def fn_render_sole(tid, d, u):
        amt = u.int_in(d.get("amount_cents"), 0, 10 ** 12)
        reason = d.get("sole_reason")
        conf = d.get("conflict_ok")
        if amt is None or type(reason) is not str or reason not in ("patent", "compat", "none") or type(conf) is not bool:
            return u.inv(tid, "bad_val")
        if amt <= 1000000:
            tier = "micro"
        elif amt <= 5000000:
            tier = "quote"
        elif amt <= 10000000:
            tier = "bid"
        else:
            tier = "council"
        proof = reason in ("patent", "compat")
        if not proof:
            route = "deny"
        elif not conf:
            route = "hold"
        elif tier == "council":
            route = "vote"
        else:
            route = "approve"
        return {
            "task_id": tid,
            "status": "valid",
            "tier": tier,
            "proof_ok": proof,
            "conflict_ok": conf,
            "route": route,
        }

    def fn_render_solid(tid, d, u):
        c35 = u.int_in(d.get("carts35"), 0, 5000)
        c64 = u.int_in(d.get("carts64"), 0, 5000)
        c96 = u.int_in(d.get("carts96"), 0, 5000)
        lbs = u.int_in(d.get("net_lbs"), 0, 100000000)
        rate = u.int_in(d.get("tip_rate_cents"), 0, 100000)
        bill = u.int_in(d.get("vendor_bill_cents"), 0, 10 ** 12)
        if c35 is None or c64 is None or c96 is None or lbs is None or rate is None or bill is None:
            return u.inv(tid, "bad_val")
        carts = c35 + c64 + c96
        cart_bill = c35 * 2150 + c64 * 3200 + c96 * 4250
        tipping = u.div_he(lbs * rate, 2000)
        due = cart_bill + tipping
        return {
            "task_id": tid,
            "status": "valid",
            "total_carts": carts,
            "cart_bill_cents": cart_bill,
            "tipping_cents": tipping,
            "total_due_cents": due,
            "matches_vendor": bill == due,
        }

    def fn_render_storm(tid, d, u):
        divisor = u.int_in(d.get("eru_sqft"), 100, 1000000)
        rate = u.int_in(d.get("rate_cents"), 1, 1000000)
        roll = u.int_in(d.get("utility_roll_cents"), 0, 10 ** 12)
        if divisor is None or rate is None or roll is None:
            return u.inv(tid, "bad_val")
        rows = []
        if "parcels_csv" in d:
            raw = d.get("parcels_csv")
            parsed = u.parse_csv(raw, ("sqft", "bmp_cents"), 50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if type(row) is not list or len(row) != 2:
                    return u.inv(tid, "bad_val")
                sq = u.csv_int(row[0], 0, 10000000)
                bm = u.csv_int(row[1], 0, 100000000)
                if sq is None or bm is None:
                    return u.inv(tid, "bad_val")
                rows.append((sq, bm))
        else:
            arr = d.get("parcels")
            if type(arr) is not list or not arr or len(arr) > 50:
                return u.inv(tid, "bad_val")
            for item in arr:
                if type(item) is not dict:
                    return u.inv(tid, "bad_val")
                sq = u.int_in(item.get("sqft"), 0, 10000000)
                bm = u.int_in(item.get("bmp_cents"), 0, 100000000)
                if sq is None or bm is None:
                    return u.inv(tid, "bad_val")
                rows.append((sq, bm))
        total_sqft = 0
        total_bmp = 0
        total_eru = 0
        total_fee = 0
        for sq, bm in rows:
            erus = u.div_he(sq, divisor)
            fee = erus * rate - bm
            if fee < 0:
                fee = 0
            total_sqft += sq
            total_bmp += bm
            total_eru += erus
            total_fee += fee
        return {
            "task_id": tid,
            "status": "valid",
            "parcels": len(rows),
            "total_sqft": total_sqft,
            "total_eru": total_eru,
            "total_bmp_cents": total_bmp,
            "total_fee_cents": total_fee,
            "matches_roll": total_fee == roll,
        }

    def fn_render_street(tid, d, u):
        sd = u.parse_date(d.get("start_date"))
        ed = u.parse_date(d.get("end_date"))
        lanes = u.int_in(d.get("lanes"), 1, 4)
        officers = u.int_in(d.get("officers"), 0, 50)
        hours = u.int_in(d.get("hours"), 0, 24)
        drate = u.int_in(d.get("detail_rate_cents"), 0, 100000)
        brate = u.int_in(d.get("barricade_rate_cents"), 0, 100000)
        noise = u.int_in(d.get("noise_fee_cents"), 0, 1000000)
        if sd is None or ed is None or lanes is None or officers is None or hours is None or drate is None or brate is None or noise is None:
            return u.inv(tid, "bad_val")
        if ed < sd:
            return u.inv(tid, "bad_val")
        days = (ed - sd).days + 1
        lane_days = days * lanes
        barricades = lanes * 2
        barricade_days = barricades * days
        billed_hours = officers * (hours if hours >= 4 else 4)
        detail_cents = billed_hours * drate
        barricade_cents = barricade_days * brate
        total = detail_cents + barricade_cents + noise
        return {
            "task_id": tid,
            "status": "valid",
            "closure_days": days,
            "lane_days": lane_days,
            "barricades": barricades,
            "barricade_days": barricade_days,
            "detail_hours": billed_hours,
            "detail_cents": detail_cents,
            "barricade_cents": barricade_cents,
            "total_fee_cents": total,
        }

    RENDER_FNS = {
        "gov-pub-solar-ev-fast-permit-qa": fn_render_solar,
        "gov-pub-sole-source-council-gate": fn_render_sole,
        "gov-pub-solid-waste-tipping-tie": fn_render_solid,
        "gov-pub-stormwater-eru-fee-calc": fn_render_storm,
        "gov-pub-street-closure-event-fee": fn_render_street,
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
