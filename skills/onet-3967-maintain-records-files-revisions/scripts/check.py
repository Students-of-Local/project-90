#!/usr/bin/env python3
"""Clean-room independent verifier for onet-3967-maintain-records-files-revisions."""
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
  "onet-3967-maintain-records-files-revisions": "onet-3967-maintain-records-files-revisions",
  "onet-3978-review-manufacturer-trade-catalogs-drawings": "onet-3978-review-manufacturer-trade-catalogs-drawings",
  "onet-6888-create-basic-designs-drawings-illustrations": "onet-6888-create-basic-designs-drawings-illustrations",
  "onet-6896-prepare-sketches-ideas-detailed-drawings": "onet-6896-prepare-sketches-ideas-detailed-drawings",
  "onet-6902-evaluate-feasibility-design-ideas-factors": "onet-6902-evaluate-feasibility-design-ideas-factors",
  "onet-7663-monitor-review-programming-schedules-met": "onet-7663-monitor-review-programming-schedules-met",
  "onet-7665-check-completed-program-logs-accuracy": "onet-7665-check-completed-program-logs-accuracy",
  "onet-7673-monitor-network-transmissions-advisories-concernin": "onet-7673-monitor-network-transmissions-advisories-concernin",
  "onet-7674-develop-promotions-current-programs-specials": "onet-7674-develop-promotions-current-programs-specials",
  "onet-7676-develop-ideas-programs-features-station": "onet-7676-develop-ideas-programs-features-station",
  "onet-7678-review-about-programs-schedules-accuracy": "onet-7678-review-about-programs-schedules-accuracy",
  "onet-7679-read-news-read-record-public": "onet-7679-read-news-read-record-public",
  "onet-8655-record-verbatim-proceedings-courts-legislative": "onet-8655-record-verbatim-proceedings-courts-legislative",
  "onet-8661-record-depositions-proceedings-attorneys": "onet-8661-record-depositions-proceedings-attorneys",
  "onet-9286-prepare-rough-drafts-scale-working": "onet-9286-prepare-rough-drafts-scale-working",
  "onet-9288-estimate-set-exhibit-costs-construction": "onet-9288-estimate-set-exhibit-costs-construction",
  "onet-9293-submit-plans-approval-adapt-plans": "onet-9293-submit-plans-approval-adapt-plans",
  "onet-9294-prepare-preliminary-renderings-proposed-exhibits": "onet-9294-prepare-preliminary-renderings-proposed-exhibits",
  "onet-9330-check-translations-technical-terms-terminology": "onet-9330-check-translations-technical-terms-terminology",
  "onet-9331-read-written-legal-documents-scientific": "onet-9331-read-written-legal-documents-scientific"
}
REQ_FIELDS = {
  "onet-3967-maintain-records-files-revisions": [
    "files",
    "current",
    "revs",
    "orphans"
  ],
  "onet-3978-review-manufacturer-trade-catalogs-drawings": [
    "cats",
    "checked",
    "parts",
    "obsol"
  ],
  "onet-6888-create-basic-designs-drawings-illustrations": [
    "plates",
    "done",
    "revs",
    "hrs_tot"
  ],
  "onet-6896-prepare-sketches-ideas-detailed-drawings": [
    "concepts",
    "detailed",
    "approved",
    "hrs_rem"
  ],
  "onet-6902-evaluate-feasibility-design-ideas-factors": [
    "est_usd",
    "cap_usd",
    "risk_pts",
    "max_risk"
  ],
  "onet-7663-monitor-review-programming-schedules-met": [
    "slots",
    "on_time",
    "late_cnt",
    "avg_slip"
  ],
  "onet-7665-check-completed-program-logs-accuracy": [
    "entries",
    "matched",
    "gaps",
    "dup_cnt"
  ],
  "onet-7673-monitor-network-transmissions-advisories-concernin": [
    "feeds",
    "up_cnt",
    "alerts",
    "lat_ms"
  ],
  "onet-7674-develop-promotions-current-programs-specials": [
    "spots",
    "aired",
    "reach_k",
    "goal_k"
  ],
  "onet-7676-develop-ideas-programs-features-station": [
    "pitches",
    "picked",
    "bud_k",
    "cap_k"
  ],
  "onet-7678-review-about-programs-schedules-accuracy": [
    "blocks",
    "verified",
    "conflicts",
    "over_s"
  ],
  "onet-7679-read-news-read-record-public": [
    "words",
    "wpm",
    "slot_s",
    "retakes"
  ],
  "onet-8655-record-verbatim-proceedings-courts-legislative": [
    "words",
    "errors",
    "pages",
    "mins"
  ],
  "onet-8661-record-depositions-proceedings-attorneys": [
    "pages",
    "exh_cnt",
    "tagged",
    "hrs_due"
  ],
  "onet-9286-prepare-rough-drafts-scale-working": [
    "real_mm",
    "scale_r",
    "sheet_mm",
    "views"
  ],
  "onet-9288-estimate-set-exhibit-costs-construction": [
    "build_u",
    "rig_u",
    "ship_u",
    "bud_u"
  ],
  "onet-9293-submit-plans-approval-adapt-plans": [
    "plans",
    "approved",
    "revs",
    "open_cmt"
  ],
  "onet-9294-prepare-preliminary-renderings-proposed-exhibits": [
    "views",
    "rendered",
    "dpi",
    "min_dpi"
  ],
  "onet-9330-check-translations-technical-terms-terminology": [
    "terms",
    "matched",
    "mismat",
    "langs"
  ],
  "onet-9331-read-written-legal-documents-scientific": [
    "pages",
    "reviewed",
    "flags",
    "hrs_rem"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-3967-maintain-records-files-revisions": [
    "current",
    "files",
    "orphans",
    "revs"
  ],
  "onet-3978-review-manufacturer-trade-catalogs-drawings": [
    "cats",
    "checked",
    "obsol",
    "parts"
  ],
  "onet-6888-create-basic-designs-drawings-illustrations": [
    "done",
    "hrs_tot",
    "plates",
    "revs"
  ],
  "onet-6896-prepare-sketches-ideas-detailed-drawings": [
    "approved",
    "concepts",
    "detailed",
    "hrs_rem"
  ],
  "onet-6902-evaluate-feasibility-design-ideas-factors": [
    "cap_usd",
    "est_usd",
    "max_risk",
    "risk_pts"
  ],
  "onet-7663-monitor-review-programming-schedules-met": [
    "avg_slip",
    "late_cnt",
    "on_time",
    "slots"
  ],
  "onet-7665-check-completed-program-logs-accuracy": [
    "dup_cnt",
    "entries",
    "gaps",
    "matched"
  ],
  "onet-7673-monitor-network-transmissions-advisories-concernin": [
    "alerts",
    "feeds",
    "lat_ms",
    "up_cnt"
  ],
  "onet-7674-develop-promotions-current-programs-specials": [
    "aired",
    "goal_k",
    "reach_k",
    "spots"
  ],
  "onet-7676-develop-ideas-programs-features-station": [
    "bud_k",
    "cap_k",
    "picked",
    "pitches"
  ],
  "onet-7678-review-about-programs-schedules-accuracy": [
    "blocks",
    "conflicts",
    "over_s",
    "verified"
  ],
  "onet-7679-read-news-read-record-public": [
    "retakes",
    "slot_s",
    "words",
    "wpm"
  ],
  "onet-8655-record-verbatim-proceedings-courts-legislative": [
    "errors",
    "mins",
    "pages",
    "words"
  ],
  "onet-8661-record-depositions-proceedings-attorneys": [
    "exh_cnt",
    "hrs_due",
    "pages",
    "tagged"
  ],
  "onet-9286-prepare-rough-drafts-scale-working": [
    "real_mm",
    "scale_r",
    "sheet_mm",
    "views"
  ],
  "onet-9288-estimate-set-exhibit-costs-construction": [
    "bud_u",
    "build_u",
    "rig_u",
    "ship_u"
  ],
  "onet-9293-submit-plans-approval-adapt-plans": [
    "approved",
    "open_cmt",
    "plans",
    "revs"
  ],
  "onet-9294-prepare-preliminary-renderings-proposed-exhibits": [
    "dpi",
    "min_dpi",
    "rendered",
    "views"
  ],
  "onet-9330-check-translations-technical-terms-terminology": [
    "langs",
    "matched",
    "mismat",
    "terms"
  ],
  "onet-9331-read-written-legal-documents-scientific": [
    "flags",
    "hrs_rem",
    "pages",
    "reviewed"
  ]
}.items()}
CSV_MODES = {}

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

    def fn_check_rrv(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files"], 1, 50000)
        c = u.int_in(d["current"], 0, 50000)
        r = u.int_in(d["revs"], 0, 100000)
        o = u.int_in(d["orphans"], 0, 50000)
        if any(v is None for v in (f, c, r, o)) or c > f:
            return u.inv(tid, "bad_input")
        rem = f - c
        res = {"task_id": tid, "status": "valid"}
        res["cur_bps"] = rhe(c * 10000, f)
        res["stale_cnt"] = rem
        res["archive_ok"] = (rem == 0) and (o == 0)
        return res

    def fn_check_tct(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cats"], 1, 5000)
        k = u.int_in(d["checked"], 0, 5000)
        p = u.int_in(d["parts"], 1, 100000)
        o = u.int_in(d["obsol"], 0, 100000)
        if any(v is None for v in (c, k, p, o)) or k > c or o > p:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["check_bps"] = rhe(k * 10000, c)
        out["act_parts"] = p - o
        out["up_to_date"] = (k == c) and (o == 0)
        return out

    def fn_check_dil(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["plates"], 1, 5000)
        dn = u.int_in(d["done"], 0, 5000)
        r = u.int_in(d["revs"], 0, 50000)
        h = u.int_in(d["hrs_tot"], 1, 100000)
        if any(v is None for v in (p, dn, r, h)) or dn > p:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["done_bps"] = rhe(dn * 10000, p)
        res["hrs_x10"] = rhe(h * 10, p)
        res["all_done"] = dn == p
        return res

    def fn_check_sdt(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["concepts"], 1, 5000)
        dt = u.int_in(d["detailed"], 0, 5000)
        a = u.int_in(d["approved"], 0, 5000)
        h = u.int_in(d["hrs_rem"], 0, 50000)
        if any(v is None for v in (c, dt, a, h)) or dt > c or a > dt:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["det_bps"] = rhe(dt * 10000, c)
        out["app_bps"] = rhe(a * 10000, c)
        out["ready"] = a == c
        return out

    def fn_check_dfe(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["est_usd"], 100, 10**8)
        c = u.int_in(d["cap_usd"], 100, 10**8)
        r = u.int_in(d["risk_pts"], 0, 1000)
        m = u.int_in(d["max_risk"], 1, 1000)
        if any(v is None for v in (e, c, r, m)):
            return u.inv(tid, "bad_input")
        dc = c - e
        dr = m - r
        res = {"task_id": tid, "status": "valid"}
        res["cost_margin"] = dc
        res["risk_margin"] = dr
        res["feasible"] = (c >= e) and (r <= m)
        return res

    CHECK_FNS = {
        "onet-3967-maintain-records-files-revisions": fn_check_rrv,
        "onet-3978-review-manufacturer-trade-catalogs-drawings": fn_check_tct,
        "onet-6888-create-basic-designs-drawings-illustrations": fn_check_dil,
        "onet-6896-prepare-sketches-ideas-detailed-drawings": fn_check_sdt,
        "onet-6902-evaluate-feasibility-design-ideas-factors": fn_check_dfe,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_psc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["slots"], 1, 5000)
        o = u.int_in(d["on_time"], 0, 5000)
        l = u.int_in(d["late_cnt"], 0, 5000)
        a = u.int_in(d["avg_slip"], 0, 3600)
        if any(v is None for v in (s, o, l, a)) or o + l != s:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["ontime_bps"] = rhe(o * 10000, s)
        res["late_cnt"] = l
        res["sched_ok"] = (l == 0) and (a <= 15)
        return res

    def fn_check_plg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["entries"], 1, 50000)
        m = u.int_in(d["matched"], 0, 50000)
        g = u.int_in(d["gaps"], 0, 50000)
        dp = u.int_in(d["dup_cnt"], 0, 50000)
        if any(v is None for v in (e, m, g, dp)) or m > e:
            return u.inv(tid, "bad_input")
        rem = e - m
        out = {"task_id": tid, "status": "valid"}
        out["match_bps"] = rhe(m * 10000, e)
        out["unmatched"] = rem
        out["log_clean"] = (rem == 0) and (g == 0) and (dp == 0)
        return out

    def fn_check_nad(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["feeds"], 1, 5000)
        up = u.int_in(d["up_cnt"], 0, 5000)
        a = u.int_in(d["alerts"], 0, 5000)
        l = u.int_in(d["lat_ms"], 1, 50000)
        if any(v is None for v in (f, up, a, l)) or up > f:
            return u.inv(tid, "bad_input")
        off = f - up
        res = {"task_id": tid, "status": "valid"}
        res["up_bps"] = rhe(up * 10000, f)
        res["down_cnt"] = off
        res["net_ok"] = (off == 0) and (a == 0)
        return res

    def fn_check_prd(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["spots"], 1, 5000)
        a = u.int_in(d["aired"], 0, 5000)
        r = u.int_in(d["reach_k"], 0, 500000)
        g = u.int_in(d["goal_k"], 1, 500000)
        if any(v is None for v in (s, a, r, g)) or a > s:
            return u.inv(tid, "bad_input")
        diff = r - g
        out = {"task_id": tid, "status": "valid"}
        out["air_bps"] = rhe(a * 10000, s)
        out["reach_gap"] = diff
        out["promo_ok"] = (a == s) and (r >= g)
        return out

    def fn_check_sfe(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pitches"], 1, 5000)
        k = u.int_in(d["picked"], 0, 5000)
        b = u.int_in(d["bud_k"], 1, 500000)
        c = u.int_in(d["cap_k"], 1, 500000)
        if any(v is None for v in (p, k, b, c)) or k > p:
            return u.inv(tid, "bad_input")
        rem = c - b
        res = {"task_id": tid, "status": "valid"}
        res["pick_bps"] = rhe(k * 10000, p)
        res["bud_margin"] = rem
        res["slate_ok"] = (k > 0) and (b <= c)
        return res

    CHECK_FNS = {
        "onet-7663-monitor-review-programming-schedules-met": fn_check_psc,
        "onet-7665-check-completed-program-logs-accuracy": fn_check_plg,
        "onet-7673-monitor-network-transmissions-advisories-concernin": fn_check_nad,
        "onet-7674-develop-promotions-current-programs-specials": fn_check_prd,
        "onet-7676-develop-ideas-programs-features-station": fn_check_sfe,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_sac(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["blocks"], 1, 5000)
        v = u.int_in(d["verified"], 0, 5000)
        c = u.int_in(d["conflicts"], 0, 5000)
        o = u.int_in(d["over_s"], 0, 50000)
        if any(x is None for x in (b, v, c, o)) or v > b:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["ver_bps"] = rhe(v * 10000, b)
        res["unver_cnt"] = b - v
        res["sched_clean"] = (v == b) and (c == 0) and (o == 0)
        return res

    def fn_check_nrd(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["words"], 10, 50000)
        p = u.int_in(d["wpm"], 60, 300)
        s = u.int_in(d["slot_s"], 10, 14400)
        r = u.int_in(d["retakes"], 0, 500)
        if any(v is None for v in (w, p, s, r)):
            return u.inv(tid, "bad_input")
        dur = rhe(w * 60, p)
        diff = s - dur
        out = {"task_id": tid, "status": "valid"}
        out["read_sec"] = dur
        out["margin_sec"] = diff
        out["air_ready"] = (s >= dur) and (r == 0)
        return out

    def fn_check_vrb(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["words"], 100, 500000)
        e = u.int_in(d["errors"], 0, 50000)
        p = u.int_in(d["pages"], 1, 5000)
        m = u.int_in(d["mins"], 1, 1440)
        if any(v is None for v in (w, e, p, m)) or e > w:
            return u.inv(tid, "bad_input")
        rate = rhe((w - e) * 10000, w)
        res = {"task_id": tid, "status": "valid"}
        res["acc_bps"] = rate
        res["wpm"] = rhe(w, m)
        res["cert_ok"] = rate >= 9850
        return res

    def fn_check_dep(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pages"], 1, 5000)
        e = u.int_in(d["exh_cnt"], 1, 5000)
        t = u.int_in(d["tagged"], 0, 5000)
        h = u.int_in(d["hrs_due"], -500, 5000)
        if any(v is None for v in (p, e, t, h)) or t > e:
            return u.inv(tid, "bad_input")
        rem = e - t
        out = {"task_id": tid, "status": "valid"}
        out["tag_bps"] = rhe(t * 10000, e)
        out["untagged"] = rem
        out["deliver_ok"] = (rem == 0) and (h >= 0)
        return out

    def fn_check_sdf(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["real_mm"], 100, 10**7)
        k = u.int_in(d["scale_r"], 1, 1000)
        s = u.int_in(d["sheet_mm"], 50, 5000)
        v = u.int_in(d["views"], 1, 64)
        if any(x is None for x in (r, k, s, v)):
            return u.inv(tid, "bad_input")
        dw = rhe(r, k)
        rem = s - dw
        res = {"task_id": tid, "status": "valid"}
        res["draw_mm"] = dw
        res["margin_mm"] = rem
        res["fits_sheet"] = dw <= s
        return res

    CHECK_FNS = {
        "onet-7678-review-about-programs-schedules-accuracy": fn_check_sac,
        "onet-7679-read-news-read-record-public": fn_check_nrd,
        "onet-8655-record-verbatim-proceedings-courts-legislative": fn_check_vrb,
        "onet-8661-record-depositions-proceedings-attorneys": fn_check_dep,
        "onet-9286-prepare-rough-drafts-scale-working": fn_check_sdf,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_exc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["build_u"], 100, 10**7)
        r = u.int_in(d["rig_u"], 0, 10**7)
        s = u.int_in(d["ship_u"], 0, 10**7)
        g = u.int_in(d["bud_u"], 100, 2 * 10**7)
        if any(v is None for v in (b, r, s, g)):
            return u.inv(tid, "bad_input")
        sm = s + r + b
        diff = g - sm
        res = {"task_id": tid, "status": "valid"}
        res["total_usd"] = sm
        res["var_usd"] = diff
        res["in_budget"] = g >= sm
        return res

    def fn_check_psb(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["plans"], 1, 5000)
        a = u.int_in(d["approved"], 0, 5000)
        r = u.int_in(d["revs"], 0, 50000)
        o = u.int_in(d["open_cmt"], 0, 50000)
        if any(v is None for v in (p, a, r, o)) or a > p:
            return u.inv(tid, "bad_input")
        left = p - a
        out = {"task_id": tid, "status": "valid"}
        out["app_bps"] = rhe(a * 10000, p)
        out["rem_plans"] = left
        out["cleared"] = (left == 0) and (o == 0)
        return out

    def fn_check_exr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["views"], 1, 500)
        r = u.int_in(d["rendered"], 0, 500)
        dp = u.int_in(d["dpi"], 72, 2400)
        m = u.int_in(d["min_dpi"], 72, 2400)
        if any(x is None for x in (v, r, dp, m)) or r > v:
            return u.inv(tid, "bad_input")
        ok_d = dp >= m
        res = {"task_id": tid, "status": "valid"}
        res["rnd_bps"] = rhe(r * 10000, v)
        res["dpi_ok"] = ok_d
        res["deck_ok"] = (r == v) and ok_d
        return res

    def fn_check_trm(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["terms"], 1, 50000)
        m = u.int_in(d["matched"], 0, 50000)
        x = u.int_in(d["mismat"], 0, 50000)
        l = u.int_in(d["langs"], 1, 100)
        if any(v is None for v in (t, m, x, l)) or m + x != t:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["match_bps"] = rhe(m * 10000, t)
        out["mismat_cnt"] = x
        out["term_ok"] = x == 0
        return out

    def fn_check_lsc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pages"], 1, 50000)
        r = u.int_in(d["reviewed"], 0, 50000)
        f = u.int_in(d["flags"], 0, 50000)
        h = u.int_in(d["hrs_rem"], 0, 5000)
        if any(v is None for v in (p, r, f, h)) or r > p:
            return u.inv(tid, "bad_input")
        left = p - r
        res = {"task_id": tid, "status": "valid"}
        res["rev_bps"] = rhe(r * 10000, p)
        res["rem_pages"] = left
        res["clear_ok"] = (left == 0) and (f == 0)
        return res

    CHECK_FNS = {
        "onet-9288-estimate-set-exhibit-costs-construction": fn_check_exc,
        "onet-9293-submit-plans-approval-adapt-plans": fn_check_psb,
        "onet-9294-prepare-preliminary-renderings-proposed-exhibits": fn_check_exr,
        "onet-9330-check-translations-technical-terms-terminology": fn_check_trm,
        "onet-9331-read-written-legal-documents-scientific": fn_check_lsc,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Maintain records and files of work and revisions": "onet-3967-maintain-records-files-revisions",
  "Review manufacturer's and trade catalogs, drawings and other data relative to operation, maintenance": "onet-3978-review-manufacturer-trade-catalogs-drawings",
  "Create basic designs, drawings, and illustrations for product labels, cartons, direct mail, or television": "onet-6888-create-basic-designs-drawings-illustrations",
  "Prepare sketches of ideas, detailed drawings, illustrations, artwork, or blueprints": "onet-6896-prepare-sketches-ideas-detailed-drawings",
  "Evaluate feasibility of design ideas": "onet-6902-evaluate-feasibility-design-ideas-factors",
  "Monitor and review programming to ensure that schedules are met, guidelines are adhered to": "onet-7663-monitor-review-programming-schedules-met",
  "Check completed program logs for accuracy and conformance": "onet-7665-check-completed-program-logs-accuracy",
  "Monitor network transmissions for advisories concerning daily program schedules, program content, special feeds": "onet-7673-monitor-network-transmissions-advisories-concernin",
  "Develop promotions for current programs and specials": "onet-7674-develop-promotions-current-programs-specials",
  "Develop ideas for programs and features that a station could produce": "onet-7676-develop-ideas-programs-features-station",
  "Review information about programs and schedules to ensure accuracy and provide such information": "onet-7678-review-about-programs-schedules-accuracy",
  "Read news, read or record public service and promotional announcements, or perform other on-air duties": "onet-7679-read-news-read-record-public",
  "Record verbatim proceedings of courts, legislative assemblies, committee meetings, and other proceedings": "onet-8655-record-verbatim-proceedings-courts-legislative",
  "Record depositions and other proceedings for attorneys": "onet-8661-record-depositions-proceedings-attorneys",
  "Prepare rough drafts and scale working drawings of sets": "onet-9286-prepare-rough-drafts-scale-working",
  "Estimate set- or exhibit-related costs, including materials, construction, and rental of props or locations": "onet-9288-estimate-set-exhibit-costs-construction",
  "Submit plans for approval, and adapt plans to serve intended purposes": "onet-9293-submit-plans-approval-adapt-plans",
  "Prepare preliminary renderings of proposed exhibits": "onet-9294-prepare-preliminary-renderings-proposed-exhibits",
  "Check translations of technical terms and terminology": "onet-9330-check-translations-technical-terms-terminology",
  "Read written materials, such as legal documents, scientific works, or news reports": "onet-9331-read-written-legal-documents-scientific"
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
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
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
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
