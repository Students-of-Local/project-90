#!/usr/bin/env python3
"""Clean-room independent verifier for gov-pub-ng911-gis-address-qa."""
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
    def fn_check_ng911(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_req")
        recs = []
        if "segments" in d and d["segments"] is not None:
            if not isinstance(d["segments"], list):
                return u.inv(tid, "bad_segments")
            for item in d["segments"]:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_segments")
                s = item.get("side")
                if not isinstance(s, str) or (s != "L" and s != "R"):
                    return u.inv(tid, "bad_side")
                low = u.int_in(item.get("low"), 1, 99999)
                high = u.int_in(item.get("high"), 1, 99999)
                if low is None or high is None:
                    return u.inv(tid, "bad_range")
                e = item.get("esn", "")
                m = item.get("msag", "")
                if not isinstance(e, str) or not isinstance(m, str):
                    return u.inv(tid, "bad_seg")
                recs.append([s, low, high, e, m])
        elif "segments_csv" in d and d["segments_csv"] is not None:
            raw = d["segments_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("side", "low", "high", "esn", "msag"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for row in table:
                if row[0] != "L" and row[0] != "R":
                    return u.inv(tid, "bad_side")
                low = u.csv_int(row[1], 1, 99999)
                high = u.csv_int(row[2], 1, 99999)
                if low is None or high is None:
                    return u.inv(tid, "bad_range")
                recs.append([row[0], low, high, row[3], row[4]])
        else:
            return u.need(tid, ["segments"])
        errs = 0
        for s, low, high, e, m in recs:
            if low > high:
                errs += 1
            elif s == "L" and (low % 2 == 0 or high % 2 == 0):
                errs += 1
            elif s == "R" and (low % 2 != 0 or high % 2 != 0):
                errs += 1
        overlaps = 0
        for a in range(len(recs)):
            for b in range(a + 1, len(recs)):
                if recs[a][0] == recs[b][0] and not (recs[a][2] < recs[b][1] or recs[b][2] < recs[a][1]):
                    overlaps += 1
        orphans = sum(1 for x in recs if x[3].strip() == "" or x[4].strip() == "")
        return {"task_id": tid, "status": "valid", "range_errors": errs, "overlaps": overlaps, "orphans": orphans,
                "pass": errs == 0 and overlaps == 0 and orphans == 0}

    def fn_check_nims(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_req")
        req = []
        if "role" not in d or d["role"] is None:
            req.append("role")
        if "courses" not in d or d["courses"] is None:
            req.append("courses")
        if req:
            return u.need(tid, req)
        role = d["role"]
        if not isinstance(role, str) or role not in ("line", "supervisor", "eoc_command"):
            return u.inv(tid, "bad_role")
        courses = d["courses"]
        if not isinstance(courses, list):
            return u.inv(tid, "bad_courses")
        allowed = ("100", "200", "300", "400", "700", "800")
        for c in courses:
            if not isinstance(c, str) or c not in allowed:
                return u.inv(tid, "bad_course")
        have = set(courses)
        needmap = {"line": ("100", "200", "700", "800"),
                   "supervisor": ("100", "200", "300", "700", "800"),
                   "eoc_command": ("100", "200", "300", "400", "700", "800")}
        missing = 0
        for c in needmap[role]:
            if c not in have:
                missing += 1
        return {"task_id": tid, "status": "valid", "role": role, "missing_count": missing, "eligible": missing == 0}

    def fn_check_noise(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_req")
        recs = []
        if "readings" in d and d["readings"] is not None:
            rows = d["readings"]
            if not isinstance(rows, list):
                return u.inv(tid, "bad_readings")
            for it in rows:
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
                recs.append([z, p, lq, lm])
        elif "readings_csv" in d and d["readings_csv"] is not None:
            raw = d["readings_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("zone", "period", "leq", "lmax"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for row in table:
                if row[0] not in ("residential", "commercial", "industrial"):
                    return u.inv(tid, "bad_zone")
                if row[1] not in ("day", "night"):
                    return u.inv(tid, "bad_period")
                lq = u.csv_int(row[2], 0, 200)
                lm = u.csv_int(row[3], 0, 200)
                if lq is None or lm is None:
                    return u.inv(tid, "bad_level")
                recs.append([row[0], row[1], lq, lm])
        else:
            return u.need(tid, ["readings"])
        lim = {("residential", "day"): 65, ("residential", "night"): 55,
               ("commercial", "day"): 70, ("commercial", "night"): 60,
               ("industrial", "day"): 75, ("industrial", "night"): 70}
        a = 0
        b = 0
        for z, p, lq, lm in recs:
            c = lim[(z, p)]
            a += 1 if lq > c else 0
            b += 1 if lm > c else 0
        return {"task_id": tid, "status": "valid", "count": len(recs), "leq_exceed": a,
                "lmax_exceed": b, "pass": a == 0 and b == 0}

    def fn_check_notary(tid, d, u):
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
            rows = d["notaries"]
            if not isinstance(rows, list):
                return u.inv(tid, "bad_notaries")
            for it in rows:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_notaries")
                ce = u.parse_date(it.get("commission_exp"))
                be = u.parse_date(it.get("bond_exp"))
                if ce is None or be is None:
                    return u.inv(tid, "bad_date")
                ron = it.get("ron")
                if ron is not True and ron is not False:
                    return u.inv(tid, "bad_ron")
                seq = u.int_in(it.get("journal_seq"), 1, 100000)
                if seq is None:
                    return u.inv(tid, "bad_seq")
                recs.append([ce, be, ron, seq])
        elif "notaries_csv" in d and d["notaries_csv"] is not None:
            raw = d["notaries_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("name", "ce", "be", "ron", "seq"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for row in table:
                ce = u.parse_date(row[1])
                be = u.parse_date(row[2])
                if ce is None or be is None:
                    return u.inv(tid, "bad_date")
                ron = u.csv_bool(row[3])
                if ron is None:
                    return u.inv(tid, "bad_ron")
                seq = u.csv_int(row[4], 1, 100000)
                if seq is None:
                    return u.inv(tid, "bad_seq")
                recs.append([ce, be, ron, seq])
        else:
            return u.need(tid, ["notaries"])
        ce_c = 0
        be_c = 0
        ron_c = 0
        order = []
        for ce, be, ron, seq in recs:
            ce_c += 1 if ce < as_of else 0
            be_c += 1 if be < as_of else 0
            ron_c += 1 if ron else 0
            order.append(seq)
        order.sort()
        jok = True
        for i, s in enumerate(order):
            if s != i + 1:
                jok = False
                break
        return {"task_id": tid, "status": "valid", "records": len(recs), "commission_expired": ce_c,
                "bond_expired": be_c, "ron_endorsed": ron_c, "journal_ok": jok,
                "pass": ce_c == 0 and be_c == 0 and jok}

    def fn_check_nslp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_req")
        recs = []
        if "households" in d and d["households"] is not None:
            rows = d["households"]
            if not isinstance(rows, list):
                return u.inv(tid, "bad_households")
            for it in rows:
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
                recs.append([size, income, freq, cat])
        elif "households_csv" in d and d["households_csv"] is not None:
            raw = d["households_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, ("size", "income", "freq", "cat"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for row in table:
                size = u.csv_int(row[0], 1, 12)
                income = u.csv_int(row[1], 0, 100000000)
                if size is None or income is None:
                    return u.inv(tid, "bad_num")
                freq = row[2]
                if freq not in ("weekly", "biweekly", "monthly", "annual"):
                    return u.inv(tid, "bad_freq")
                cat = row[3]
                if cat not in ("none", "snap", "foster"):
                    return u.inv(tid, "bad_cat")
                recs.append([size, income, freq, cat])
        else:
            return u.need(tid, ["households"])
        mult = {"weekly": 52, "biweekly": 26, "monthly": 12, "annual": 1}
        free_c = 0
        red_c = 0
        paid_c = 0
        for size, income, freq, cat in recs:
            yearly = income * mult[freq]
            base = 15650 + 5470 * (size - 1)
            fcap = u.div_he(base * 130, 100)
            rcap = u.div_he(base * 185, 100)
            if cat in ("snap", "foster"):
                free_c += 1
            elif yearly <= fcap:
                free_c += 1
            elif yearly <= rcap:
                red_c += 1
            else:
                paid_c += 1
        return {"task_id": tid, "status": "valid", "households": len(recs), "free_n": free_c,
                "reduced_n": red_c, "paid_n": paid_c}

    CHECK_FNS = {
        "gov-pub-ng911-gis-address-qa": fn_check_ng911,
        "gov-pub-nims-ics-responder-cert": fn_check_nims,
        "gov-pub-noise-ordinance-db-audit": fn_check_noise,
        "gov-pub-notary-commission-audit": fn_check_notary,
        "gov-pub-nslp-free-reduced-meal": fn_check_nslp,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_license(tid, d, u):
        try:
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            if d.get("licensees_csv") is not None:
                table = u.parse_csv(d.get("licensees_csv"), ("id", "fp", "ce", "mal", "late_days", "fee"), 100)
                if table is None or len(table) == 0 or len(table) > 100:
                    return u.inv(tid, "bad_input")
                records = []
                for row in table:
                    if type(row) not in (list, tuple) or len(row) != 6:
                        return u.inv(tid, "bad_input")
                    ident = u.str_id(row[0])
                    bfp = u.csv_bool(row[1])
                    hours = u.csv_int(row[2], 0, 200)
                    bmal = u.csv_bool(row[3])
                    late = u.csv_int(row[4], 0, 3650)
                    base = u.csv_int(row[5], 0, 10000000)
                    if ident is None or bfp is None or hours is None or bmal is None or late is None or base is None:
                        return u.inv(tid, "bad_input")
                    records.append((ident, bool(bfp), hours, bool(bmal), late, base))
            elif d.get("licensees") is not None:
                seq = d.get("licensees")
                if type(seq) is not list or not (1 <= len(seq) <= 100):
                    return u.inv(tid, "bad_input")
                records = []
                for entry in seq:
                    if type(entry) is not dict:
                        return u.inv(tid, "bad_input")
                    ident = u.str_id(entry.get("id"))
                    bfp = entry.get("fp")
                    hours = u.int_in(entry.get("ce"), 0, 200)
                    bmal = entry.get("mal")
                    late = u.int_in(entry.get("late_days"), 0, 3650)
                    base = u.int_in(entry.get("fee"), 0, 10000000)
                    if ident is None or type(bfp) is not bool or hours is None or type(bmal) is not bool or late is None or base is None:
                        return u.inv(tid, "bad_input")
                    records.append((ident, bfp, hours, bmal, late, base))
            else:
                return u.need(tid, ["licensees"])
            out = []
            total = 0
            denied = 0
            for idx, (ident, bfp, hours, bmal, late, base) in enumerate(records):
                good = bfp and bmal and hours >= 20
                if not good:
                    tier = "denied"
                    charged = 0
                    denied += 1
                elif late == 0:
                    tier = "timely"
                    charged = base
                else:
                    tier = "late"
                    charged = base + u.div_he(base, 2)
                total += charged
                out.append({"i": idx, "ok": good, "tier": tier, "fee": charged})
            return {"task_id": tid, "status": "valid", "items": out, "total": total, "denied": denied}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_comment(tid, d, u):
        try:
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            if d.get("speakers_csv") is not None:
                table = u.parse_csv(d.get("speakers_csv"), ("agenda", "name"), 100)
                if table is None or len(table) == 0 or len(table) > 100:
                    return u.inv(tid, "bad_input")
                order = []
                for row in table:
                    if type(row) not in (list, tuple) or len(row) != 2:
                        return u.inv(tid, "bad_input")
                    item_no = u.csv_int(row[0], 1, 200)
                    who = u.str_id(row[1])
                    if item_no is None or who is None:
                        return u.inv(tid, "bad_input")
                    order.append(item_no)
            elif d.get("speakers") is not None:
                seq = d.get("speakers")
                if type(seq) is not list or not (1 <= len(seq) <= 100):
                    return u.inv(tid, "bad_input")
                order = []
                for entry in seq:
                    if type(entry) is not dict:
                        return u.inv(tid, "bad_input")
                    item_no = u.int_in(entry.get("agenda"), 1, 200)
                    who = u.str_id(entry.get("name"))
                    if item_no is None or who is None:
                        return u.inv(tid, "bad_input")
                    order.append(item_no)
            else:
                return u.need(tid, ["speakers"])
            count = len(order)
            slot = 90 if count > 20 else 180
            cap = 1800
            allowed = u.div_he(cap, slot)
            used = count if count <= allowed else allowed
            assigned = []
            for k in range(used):
                assigned.append({"order": k + 1, "agenda": order[k], "start": k * slot})
            return {"task_id": tid, "status": "valid", "slot_sec": slot, "assigned": assigned, "total_sec": used * slot, "skipped": count - used}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_fpl(tid, d, u):
        try:
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            if d.get("applicants_csv") is not None:
                table = u.parse_csv(d.get("applicants_csv"), ("size", "income", "assets", "expanded"), 100)
                if table is None or len(table) == 0 or len(table) > 100:
                    return u.inv(tid, "bad_input")
                records = []
                for row in table:
                    if type(row) not in (list, tuple) or len(row) != 4:
                        return u.inv(tid, "bad_input")
                    size = u.csv_int(row[0], 1, 12)
                    income = u.csv_int(row[1], 0, 10000000000)
                    assets = u.csv_int(row[2], 0, 10000000000)
                    expanded = u.csv_bool(row[3])
                    if size is None or income is None or assets is None or expanded is None:
                        return u.inv(tid, "bad_input")
                    records.append((size, income, assets, bool(expanded)))
            elif d.get("applicants") is not None:
                seq = d.get("applicants")
                if type(seq) is not list or not (1 <= len(seq) <= 100):
                    return u.inv(tid, "bad_input")
                records = []
                for entry in seq:
                    if type(entry) is not dict:
                        return u.inv(tid, "bad_input")
                    size = u.int_in(entry.get("size"), 1, 12)
                    income = u.int_in(entry.get("income"), 0, 10000000000)
                    assets = u.int_in(entry.get("assets"), 0, 10000000000)
                    expanded = entry.get("expanded")
                    if size is None or income is None or assets is None or type(expanded) is not bool:
                        return u.inv(tid, "bad_input")
                    records.append((size, income, assets, expanded))
            else:
                return u.need(tid, ["applicants"])
            out = []
            eligible = 0
            waived = 0
            for idx, (size, income, assets, expanded) in enumerate(records):
                base = 1500000 + (size - 1) * 540000
                cutoff = u.div_he(base * (200 if expanded else 125), 100)
                asset_cap = 300000 + (size - 1) * 100000
                good = income <= cutoff and assets <= asset_cap
                fee_free = good and income <= u.div_he(base * 125, 100)
                if good:
                    eligible += 1
                if fee_free:
                    waived += 1
                out.append({"i": idx, "ok": good, "waived": fee_free})
            return {"task_id": tid, "status": "valid", "items": out, "eligible": eligible, "waived": waived}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_pos(tid, d, u):
        try:
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            if d.get("shifts") is None:
                return u.need(tid, ["shifts"])
            seq = d.get("shifts")
            if type(seq) is not list or not (1 <= len(seq) <= 100):
                return u.inv(tid, "bad_input")
            out = []
            deposit_total = 0
            over_total = 0
            for idx, entry in enumerate(seq):
                if type(entry) is not dict:
                    return u.inv(tid, "bad_input")
                passes = u.int_in(entry.get("passes"), 0, 1000000000)
                admission = u.int_in(entry.get("admissions"), 0, 1000000000)
                rental = u.int_in(entry.get("rentals"), 0, 1000000000)
                voided = u.int_in(entry.get("voids"), 0, 1000000000)
                card = u.int_in(entry.get("card"), 0, 1000000000)
                cash = u.int_in(entry.get("cash"), 0, 1000000000)
                float_amt = u.int_in(entry.get("float"), 0, 1000000000)
                if passes is None or admission is None or rental is None or voided is None or card is None or cash is None or float_amt is None:
                    return u.inv(tid, "bad_input")
                net = passes + admission + rental - voided
                if net < 0 or card > net or float_amt > cash:
                    return u.inv(tid, "bad_input")
                over = cash - float_amt - (net - card)
                deposit = (cash - float_amt) + card
                deposit_total += deposit
                over_total += over
                out.append({"i": idx, "net": net, "over": over, "deposit": deposit})
            return {"task_id": tid, "status": "valid", "items": out, "deposit_total": deposit_total, "over_total": over_total}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_pii(tid, d, u):
        try:
            import re
            if type(d) is not dict:
                return u.inv(tid, "bad_input")
            if d.get("files") is None:
                return u.need(tid, ["files"])
            seq = d.get("files")
            if type(seq) is not list or not (1 <= len(seq) <= 100):
                return u.inv(tid, "bad_input")
            r_ssn = re.compile(r"(?<![0-9])[0-9]{3}-[0-9]{2}-[0-9]{4}(?![0-9])")
            r_dob = re.compile(r"(?<![0-9])(?:0[1-9]|1[0-2])/(?:0[1-9]|[12][0-9]|3[01])/(?:19|20)[0-9]{2}(?![0-9])")
            r_dl = re.compile(r"\b[A-Z][0-9]{7}\b")
            r_bank = re.compile(r"(?<![0-9])[0-9]{9,17}(?![0-9])")
            r_juv = re.compile(r"\bJUV-[0-9]{4,8}\b")
            out = []
            total = 0
            clean = 0
            for idx, entry in enumerate(seq):
                if type(entry) is not dict:
                    return u.inv(tid, "bad_input")
                nm = u.str_id(entry.get("name"))
                body = entry.get("text")
                if nm is None or type(body) is not str or len(body) > 10000:
                    return u.inv(tid, "bad_input")
                c_ssn = len(r_ssn.findall(body))
                c_dob = len(r_dob.findall(body))
                c_dl = len(r_dl.findall(body))
                c_bank = len(r_bank.findall(body))
                c_juv = len(r_juv.findall(body))
                leaks = c_ssn + c_dob + c_dl + c_bank + c_juv
                total += leaks
                if leaks == 0:
                    clean += 1
                out.append({"i": idx, "ssn": c_ssn, "dob": c_dob, "dl": c_dl, "bank": c_bank, "juv": c_juv})
            return {"task_id": tid, "status": "valid", "items": out, "leaks": total, "clean": clean}
        except Exception:
            return u.inv(tid, "bad_input")

    CHECK_FNS = {
        "gov-pub-prof-license-board-renew": fn_check_license,
        "gov-pub-public-comment-queue-plan": fn_check_comment,
        "gov-pub-public-defender-fpl-gate": fn_check_fpl,
        "gov-pub-rec-center-pos-deposit": fn_check_pos,
        "gov-pub-records-pii-redact-scan": fn_check_pii,
    }

    _LICENSE_DEV_CSV = "id,fp,ce,mal,late_days,fee\na,true,20,true,0,10000\nb,true,20,true,30,20000\nc,false,10,false,0,5000"

    _LICENSE_HEL_CSV = "id,fp,ce,mal,late_days,fee\nd,true,24,true,10,12000\ne,false,30,true,0,9000"

    _COMMENT_DEV_CSV = "agenda,name\n" + "\n".join(str(i) + ",a" for i in range(1, 22))

    _COMMENT_HEL_CSV = "agenda,name\n3,c\n4,d"

    _FPL_DEV_CSV = "size,income,assets,expanded\n1,1500000,100000,false\n2,3000000,200000,true\n1,2000000,400000,false"

    _FPL_HEL_CSV = "size,income,assets,expanded\n1,1900000,100000,true\n1,1000000,500000,false"
    return CHECK_FNS


def _init_b2():
    def check_retention_hold(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("series", "close_date", "retention_years")
        miss = [f for f in fields if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        sid = u.str_id(d.get("series"))
        if sid is None:
            return u.inv(tid, "bad_series")
        dt = u.parse_date(d.get("close_date"))
        if dt is None:
            return u.inv(tid, "bad_close_date")
        yrs = u.int_in(d.get("retention_years"), 1, 100)
        if yrs is None:
            return u.inv(tid, "bad_retention_years")
        hv = d.get("active_hold_series")
        blocked = False
        if hv is not None:
            h = u.str_id(hv)
            if h is None:
                return u.inv(tid, "bad_hold_series")
            blocked = (h == sid)
        ny = dt.year + yrs
        nm = dt.month
        nd = dt.day
        if nm == 2 and nd == 29 and not (ny % 4 == 0 and (ny % 100 != 0 or ny % 400 == 0)):
            nd = 28
        ed = datetime.date(ny, nm, nd)
        return {"task_id": tid, "status": "valid", "eligible_date": ed.isoformat(), "destruction_blocked": blocked}

    def check_restitution_waterfall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        must = ("restitution_cents", "court_costs_cents", "surcharges_cents", "probation_fees_cents")
        miss = [f for f in must if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        a = u.int_in(d.get("restitution_cents"), 0, 10**12)
        b = u.int_in(d.get("court_costs_cents"), 0, 10**12)
        c = u.int_in(d.get("surcharges_cents"), 0, 10**12)
        e = u.int_in(d.get("probation_fees_cents"), 0, 10**12)
        if a is None or b is None or c is None or e is None:
            return u.inv(tid, "bad_balance")
        collected = 0
        j = d.get("receipts")
        k = d.get("receipts_csv")
        if j is not None:
            if not isinstance(j, list):
                return u.inv(tid, "bad_receipts")
            for z in j:
                if not isinstance(z, dict):
                    return u.inv(tid, "bad_receipts")
                amt = u.int_in(z.get("amount_cents"), 0, 10**12)
                if amt is None:
                    return u.inv(tid, "bad_receipts")
                collected += amt
        elif k is not None:
            if not isinstance(k, str):
                return u.inv(tid, "bad_csv")
            rr = u.parse_csv(k, ("receipt_id", "amount_cents"), max_rows=50)
            if rr is None:
                return u.inv(tid, "bad_csv")
            if len(rr) > 0 and isinstance(rr[0], (list, tuple)) and len(rr[0]) == 2 and rr[0][0] == "receipt_id" and rr[0][1] == "amount_cents":
                rr = rr[1:]
            for row in rr:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_csv")
                if u.str_id(row[0]) is None:
                    return u.inv(tid, "bad_csv")
                amt = u.csv_int(row[1], 0, 10**12)
                if amt is None:
                    return u.inv(tid, "bad_csv")
                collected += amt
        else:
            return u.need(tid, ["receipts_csv"])
        first = collected if collected <= a else a
        left = collected - first
        second = left if left <= b else b
        left -= second
        third = left if left <= c else c
        left -= third
        fourth = left if left <= e else e
        left -= fourth
        return {
            "task_id": tid,
            "status": "valid",
            "total_collected_cents": collected,
            "restitution_paid_cents": first,
            "court_costs_paid_cents": second,
            "surcharges_paid_cents": third,
            "probation_fees_paid_cents": fourth,
            "unallocated_cents": left,
        }

    def check_rfp_tabulate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        must = ("price_weight", "tech_weight")
        miss = [f for f in must if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        pw = u.int_in(d.get("price_weight"), 0, 100)
        tw = u.int_in(d.get("tech_weight"), 0, 100)
        if pw is None or tw is None:
            return u.inv(tid, "bad_weight")
        if pw + tw != 100:
            return u.inv(tid, "weights_not_100")
        records = []
        j = d.get("bids")
        k = d.get("bids_csv")
        if j is not None:
            if not isinstance(j, list) or len(j) == 0 or len(j) > 50:
                return u.inv(tid, "bad_bids")
            for item in j:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_bids")
                v = u.str_id(item.get("vendor"))
                b = u.int_in(item.get("bid_cents"), 1, 10**12)
                t = u.int_in(item.get("technical_score"), 0, 100)
                if v is None or b is None or t is None:
                    return u.inv(tid, "bad_bids")
                records.append((v, b, t))
        elif k is not None:
            if not isinstance(k, str):
                return u.inv(tid, "bad_csv")
            rr = u.parse_csv(k, ("vendor", "bid_cents", "technical_score"), max_rows=50)
            if rr is None:
                return u.inv(tid, "bad_csv")
            if len(rr) > 0 and isinstance(rr[0], (list, tuple)) and len(rr[0]) == 3 and rr[0][0] == "vendor" and rr[0][1] == "bid_cents" and rr[0][2] == "technical_score":
                rr = rr[1:]
            if len(rr) == 0:
                return u.inv(tid, "bad_csv")
            for row in rr:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_csv")
                v = u.str_id(row[0])
                b = u.csv_int(row[1], 1, 10**12)
                t = u.csv_int(row[2], 0, 100)
                if v is None or b is None or t is None:
                    return u.inv(tid, "bad_csv")
                records.append((v, b, t))
        else:
            return u.need(tid, ["bids_csv"])
        low = min(x[1] for x in records)
        ranked = []
        for v, b, t in records:
            pm = u.div_he(low * pw * 1000, b)
            tm = u.div_he(t * tw * 1000, 100)
            ranked.append((v, pm + tm))
        ranked.sort(key=lambda z: (-z[1], z[0]))
        arr = [{"vendor": v, "score_milli": s} for v, s in ranked]
        return {
            "task_id": tid,
            "status": "valid",
            "lowest_bid_cents": low,
            "weight_sum": pw + tw,
            "awarded_vendor": ranked[0][0],
            "scores": arr,
        }

    def check_rla_sample(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        must = ("winner_votes", "runner_up_votes", "total_votes", "alpha_bps")
        miss = [f for f in must if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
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
        bnum = tot - margin
        n = 0
        lhs = 10000
        rhs = ab
        while lhs > rhs:
            n += 1
            if n > 5000:
                return u.inv(tid, "sample_too_large")
            lhs *= bnum
            rhs *= tot
        return {"task_id": tid, "status": "valid", "margin_votes": margin, "sample_size_n": n}

    def check_trench_bond(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        must = ("length_ft", "width_ft", "pavement_age_years", "restoration_rate_cents", "degradation_pct", "bond_pct")
        miss = [f for f in must if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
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

    CHECK_FNS = {
        "gov-pub-records-retention-hold": check_retention_hold,
        "gov-pub-restitution-priority-pay": check_restitution_waterfall,
        "gov-pub-rfp-sealed-bid-tabulate": check_rfp_tabulate,
        "gov-pub-rla-ballot-sample-math": check_rla_sample,
        "gov-pub-row-trench-asphalt-bond": check_trench_bond,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_solar(tid, d, u):
        m = u.int_in(d.get("main_a"), 1, 400)
        b = u.int_in(d.get("busbar_a"), 1, 1200)
        p = u.int_in(d.get("pv_a"), 1, 400)
        a = u.int_in(d.get("added_psf"), 0, 200)
        l = u.int_in(d.get("limit_psf"), 1, 300)
        listed = d.get("ul1741")
        if m is None or b is None or p is None or a is None or l is None or type(listed) is not bool:
            return u.inv(tid, "bad_val")
        if m > b:
            return u.inv(tid, "bad_val")
        tot = m + p
        cap = u.div_he(b * 6, 5)
        nec_ok = tot * 5 <= b * 6
        struct_ok = a <= l
        ok = bool(nec_ok and listed and struct_ok)
        return {
            "task_id": tid,
            "status": "valid",
            "total_a": tot,
            "allowance_a": cap,
            "nec_ok": nec_ok,
            "ul_ok": listed,
            "struct_ok": struct_ok,
            "approved": ok,
        }

    def fn_check_sole(tid, d, u):
        cents = u.int_in(d.get("amount_cents"), 0, 10 ** 12)
        why = d.get("sole_reason")
        signed = d.get("conflict_ok")
        if cents is None or type(why) is not str or why not in ("patent", "compat", "none") or type(signed) is not bool:
            return u.inv(tid, "bad_val")
        if cents <= 1000000:
            band = "micro"
        elif cents <= 5000000:
            band = "quote"
        elif cents <= 10000000:
            band = "bid"
        else:
            band = "council"
        proved = why in ("patent", "compat")
        if not proved:
            path = "deny"
        elif not signed:
            path = "hold"
        elif band == "council":
            path = "vote"
        else:
            path = "approve"
        return {
            "task_id": tid,
            "status": "valid",
            "tier": band,
            "proof_ok": proved,
            "conflict_ok": signed,
            "route": path,
        }

    def fn_check_solid(tid, d, u):
        n35 = u.int_in(d.get("carts35"), 0, 5000)
        n64 = u.int_in(d.get("carts64"), 0, 5000)
        n96 = u.int_in(d.get("carts96"), 0, 5000)
        weight = u.int_in(d.get("net_lbs"), 0, 100000000)
        ton_rate = u.int_in(d.get("tip_rate_cents"), 0, 100000)
        vendor = u.int_in(d.get("vendor_bill_cents"), 0, 10 ** 12)
        if n35 is None or n64 is None or n96 is None or weight is None or ton_rate is None or vendor is None:
            return u.inv(tid, "bad_val")
        count = n35 + n64 + n96
        cart_cents = n35 * 2150 + n64 * 3200 + n96 * 4250
        dump_cents = u.div_he(weight * ton_rate, 2000)
        total = cart_cents + dump_cents
        return {
            "task_id": tid,
            "status": "valid",
            "total_carts": count,
            "cart_bill_cents": cart_cents,
            "tipping_cents": dump_cents,
            "total_due_cents": total,
            "matches_vendor": vendor == total,
        }

    def fn_check_storm(tid, d, u):
        div = u.int_in(d.get("eru_sqft"), 100, 1000000)
        unit = u.int_in(d.get("rate_cents"), 1, 1000000)
        roll = u.int_in(d.get("utility_roll_cents"), 0, 10 ** 12)
        if div is None or unit is None or roll is None:
            return u.inv(tid, "bad_val")
        records = []
        if "parcels_csv" in d:
            csv_text = d.get("parcels_csv")
            table = u.parse_csv(csv_text, ("sqft", "bmp_cents"), 50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for line in table:
                if type(line) is not list or len(line) != 2:
                    return u.inv(tid, "bad_val")
                area = u.csv_int(line[0], 0, 10000000)
                credit = u.csv_int(line[1], 0, 100000000)
                if area is None or credit is None:
                    return u.inv(tid, "bad_val")
                records.append((area, credit))
        else:
            items = d.get("parcels")
            if type(items) is not list or not items or len(items) > 50:
                return u.inv(tid, "bad_val")
            for rec in items:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_val")
                area = u.int_in(rec.get("sqft"), 0, 10000000)
                credit = u.int_in(rec.get("bmp_cents"), 0, 100000000)
                if area is None or credit is None:
                    return u.inv(tid, "bad_val")
                records.append((area, credit))
        sqft_sum = 0
        bmp_sum = 0
        eru_sum = 0
        fee_sum = 0
        for area, credit in records:
            units = u.div_he(area, div)
            charge = units * unit - credit
            if charge < 0:
                charge = 0
            sqft_sum += area
            bmp_sum += credit
            eru_sum += units
            fee_sum += charge
        return {
            "task_id": tid,
            "status": "valid",
            "parcels": len(records),
            "total_sqft": sqft_sum,
            "total_eru": eru_sum,
            "total_bmp_cents": bmp_sum,
            "total_fee_cents": fee_sum,
            "matches_roll": fee_sum == roll,
        }

    def fn_check_street(tid, d, u):
        start = u.parse_date(d.get("start_date"))
        end = u.parse_date(d.get("end_date"))
        lanes = u.int_in(d.get("lanes"), 1, 4)
        cops = u.int_in(d.get("officers"), 0, 50)
        hrs = u.int_in(d.get("hours"), 0, 24)
        ot_rate = u.int_in(d.get("detail_rate_cents"), 0, 100000)
        rail_rate = u.int_in(d.get("barricade_rate_cents"), 0, 100000)
        noise = u.int_in(d.get("noise_fee_cents"), 0, 1000000)
        if start is None or end is None or lanes is None or cops is None or hrs is None or ot_rate is None or rail_rate is None or noise is None:
            return u.inv(tid, "bad_val")
        if end < start:
            return u.inv(tid, "bad_val")
        days = (end - start).days + 1
        closed_lanes = days * lanes
        rails = lanes * 2
        rail_days = rails * days
        min_hrs = hrs if hrs >= 4 else 4
        ot_hours = cops * min_hrs
        ot_cents = ot_hours * ot_rate
        rail_cents = rail_days * rail_rate
        grand = ot_cents + rail_cents + noise
        return {
            "task_id": tid,
            "status": "valid",
            "closure_days": days,
            "lane_days": closed_lanes,
            "barricades": rails,
            "barricade_days": rail_days,
            "detail_hours": ot_hours,
            "detail_cents": ot_cents,
            "barricade_cents": rail_cents,
            "total_fee_cents": grand,
        }

    CHECK_FNS = {
        "gov-pub-solar-ev-fast-permit-qa": fn_check_solar,
        "gov-pub-sole-source-council-gate": fn_check_sole,
        "gov-pub-solid-waste-tipping-tie": fn_check_solid,
        "gov-pub-stormwater-eru-fee-calc": fn_check_storm,
        "gov-pub-street-closure-event-fee": fn_check_street,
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
