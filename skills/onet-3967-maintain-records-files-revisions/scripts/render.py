#!/usr/bin/env python3
"""Deterministic renderer for onet-3967-maintain-records-files-revisions."""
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

    def fn_render_rrv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["files"], 1, 50000)
        cr = u.int_in(d["current"], 0, 50000)
        rv = u.int_in(d["revs"], 0, 100000)
        op = u.int_in(d["orphans"], 0, 50000)
        if None in (fl, cr, rv, op) or cr > fl:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cr * 10000, fl)
        st = fl - cr
        return {
            "task_id": tid,
            "status": "valid",
            "cur_bps": cbps,
            "stale_cnt": st,
            "archive_ok": st == 0 and op == 0,
        }

    def fn_render_tct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cats"], 1, 5000)
        ck = u.int_in(d["checked"], 0, 5000)
        pt = u.int_in(d["parts"], 1, 100000)
        ob = u.int_in(d["obsol"], 0, 100000)
        if None in (ct, ck, pt, ob) or ck > ct or ob > pt:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ck * 10000, ct)
        ap = pt - ob
        return {
            "task_id": tid,
            "status": "valid",
            "check_bps": cbps,
            "act_parts": ap,
            "up_to_date": ck == ct and ob == 0,
        }

    def fn_render_dil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pl = u.int_in(d["plates"], 1, 5000)
        dn = u.int_in(d["done"], 0, 5000)
        rv = u.int_in(d["revs"], 0, 50000)
        ht = u.int_in(d["hrs_tot"], 1, 100000)
        if None in (pl, dn, rv, ht) or dn > pl:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dn * 10000, pl)
        hx = u.div_he(ht * 10, pl)
        return {
            "task_id": tid,
            "status": "valid",
            "done_bps": dbps,
            "hrs_x10": hx,
            "all_done": dn == pl,
        }

    def fn_render_sdt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["concepts"], 1, 5000)
        dt = u.int_in(d["detailed"], 0, 5000)
        ap = u.int_in(d["approved"], 0, 5000)
        hr = u.int_in(d["hrs_rem"], 0, 50000)
        if None in (cn, dt, ap, hr) or dt > cn or ap > dt:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dt * 10000, cn)
        abps = u.div_he(ap * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "det_bps": dbps,
            "app_bps": abps,
            "ready": ap == cn,
        }

    def fn_render_dfe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eu = u.int_in(d["est_usd"], 100, 10**8)
        cu = u.int_in(d["cap_usd"], 100, 10**8)
        rp = u.int_in(d["risk_pts"], 0, 1000)
        mr = u.int_in(d["max_risk"], 1, 1000)
        if None in (eu, cu, rp, mr):
            return u.inv(tid, "bad_input")
        cm = cu - eu
        rm = mr - rp
        return {
            "task_id": tid,
            "status": "valid",
            "cost_margin": cm,
            "risk_margin": rm,
            "feasible": cm >= 0 and rm >= 0,
        }

    RENDER_FNS = {
        "onet-3967-maintain-records-files-revisions": fn_render_rrv,
        "onet-3978-review-manufacturer-trade-catalogs-drawings": fn_render_tct,
        "onet-6888-create-basic-designs-drawings-illustrations": fn_render_dil,
        "onet-6896-prepare-sketches-ideas-detailed-drawings": fn_render_sdt,
        "onet-6902-evaluate-feasibility-design-ideas-factors": fn_render_dfe,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_psc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["slots"], 1, 5000)
        ot = u.int_in(d["on_time"], 0, 5000)
        lc = u.int_in(d["late_cnt"], 0, 5000)
        av = u.int_in(d["avg_slip"], 0, 3600)
        if None in (sl, ot, lc, av) or ot + lc != sl:
            return u.inv(tid, "bad_input")
        obps = u.div_he(ot * 10000, sl)
        return {
            "task_id": tid,
            "status": "valid",
            "ontime_bps": obps,
            "late_cnt": lc,
            "sched_ok": lc == 0 and av <= 15,
        }

    def fn_render_plg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entries"], 1, 50000)
        mt = u.int_in(d["matched"], 0, 50000)
        gp = u.int_in(d["gaps"], 0, 50000)
        dp = u.int_in(d["dup_cnt"], 0, 50000)
        if None in (en, mt, gp, dp) or mt > en:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mt * 10000, en)
        un = en - mt
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "unmatched": un,
            "log_clean": un == 0 and gp == 0 and dp == 0,
        }

    def fn_render_nad(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fd = u.int_in(d["feeds"], 1, 5000)
        up = u.int_in(d["up_cnt"], 0, 5000)
        al = u.int_in(d["alerts"], 0, 5000)
        lm = u.int_in(d["lat_ms"], 1, 50000)
        if None in (fd, up, al, lm) or up > fd:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(up * 10000, fd)
        dn = fd - up
        return {
            "task_id": tid,
            "status": "valid",
            "up_bps": ubps,
            "down_cnt": dn,
            "net_ok": dn == 0 and al == 0,
        }

    def fn_render_prd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["spots"], 1, 5000)
        ar = u.int_in(d["aired"], 0, 5000)
        rk = u.int_in(d["reach_k"], 0, 500000)
        gk = u.int_in(d["goal_k"], 1, 500000)
        if None in (sp, ar, rk, gk) or ar > sp:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ar * 10000, sp)
        rg = rk - gk
        return {
            "task_id": tid,
            "status": "valid",
            "air_bps": abps,
            "reach_gap": rg,
            "promo_ok": ar == sp and rg >= 0,
        }

    def fn_render_sfe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pitches"], 1, 5000)
        pk = u.int_in(d["picked"], 0, 5000)
        bk = u.int_in(d["bud_k"], 1, 500000)
        ck = u.int_in(d["cap_k"], 1, 500000)
        if None in (pt, pk, bk, ck) or pk > pt:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pk * 10000, pt)
        bm = ck - bk
        return {
            "task_id": tid,
            "status": "valid",
            "pick_bps": pbps,
            "bud_margin": bm,
            "slate_ok": pk >= 1 and bm >= 0,
        }

    RENDER_FNS = {
        "onet-7663-monitor-review-programming-schedules-met": fn_render_psc,
        "onet-7665-check-completed-program-logs-accuracy": fn_render_plg,
        "onet-7673-monitor-network-transmissions-advisories-concernin": fn_render_nad,
        "onet-7674-develop-promotions-current-programs-specials": fn_render_prd,
        "onet-7676-develop-ideas-programs-features-station": fn_render_sfe,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_sac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["blocks"], 1, 5000)
        vr = u.int_in(d["verified"], 0, 5000)
        cf = u.int_in(d["conflicts"], 0, 5000)
        os = u.int_in(d["over_s"], 0, 50000)
        if None in (bl, vr, cf, os) or vr > bl:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, bl)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "unver_cnt": bl - vr,
            "sched_clean": vr == bl and cf == 0 and os == 0,
        }

    def fn_render_nrd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wd = u.int_in(d["words"], 10, 50000)
        wp = u.int_in(d["wpm"], 60, 300)
        ss = u.int_in(d["slot_s"], 10, 14400)
        rt = u.int_in(d["retakes"], 0, 500)
        if None in (wd, wp, ss, rt):
            return u.inv(tid, "bad_input")
        rs = u.div_he(wd * 60, wp)
        mg = ss - rs
        return {
            "task_id": tid,
            "status": "valid",
            "read_sec": rs,
            "margin_sec": mg,
            "air_ready": mg >= 0 and rt == 0,
        }

    def fn_render_vrb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wd = u.int_in(d["words"], 100, 500000)
        er = u.int_in(d["errors"], 0, 50000)
        pg = u.int_in(d["pages"], 1, 5000)
        mn = u.int_in(d["mins"], 1, 1440)
        if None in (wd, er, pg, mn) or er > wd:
            return u.inv(tid, "bad_input")
        abps = u.div_he((wd - er) * 10000, wd)
        wp = u.div_he(wd, mn)
        return {
            "task_id": tid,
            "status": "valid",
            "acc_bps": abps,
            "wpm": wp,
            "cert_ok": abps >= 9850,
        }

    def fn_render_dep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 5000)
        ex = u.int_in(d["exh_cnt"], 1, 5000)
        tg = u.int_in(d["tagged"], 0, 5000)
        hd = u.int_in(d["hrs_due"], -500, 5000)
        if None in (pg, ex, tg, hd) or tg > ex:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tg * 10000, ex)
        un = ex - tg
        return {
            "task_id": tid,
            "status": "valid",
            "tag_bps": tbps,
            "untagged": un,
            "deliver_ok": un == 0 and hd >= 0,
        }

    def fn_render_sdf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["real_mm"], 100, 10**7)
        sr = u.int_in(d["scale_r"], 1, 1000)
        sm = u.int_in(d["sheet_mm"], 50, 5000)
        vw = u.int_in(d["views"], 1, 64)
        if None in (rm, sr, sm, vw):
            return u.inv(tid, "bad_input")
        dm = u.div_he(rm, sr)
        mg = sm - dm
        return {
            "task_id": tid,
            "status": "valid",
            "draw_mm": dm,
            "margin_mm": mg,
            "fits_sheet": mg >= 0,
        }

    RENDER_FNS = {
        "onet-7678-review-about-programs-schedules-accuracy": fn_render_sac,
        "onet-7679-read-news-read-record-public": fn_render_nrd,
        "onet-8655-record-verbatim-proceedings-courts-legislative": fn_render_vrb,
        "onet-8661-record-depositions-proceedings-attorneys": fn_render_dep,
        "onet-9286-prepare-rough-drafts-scale-working": fn_render_sdf,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_exc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bu = u.int_in(d["build_u"], 100, 10**7)
        ru = u.int_in(d["rig_u"], 0, 10**7)
        su = u.int_in(d["ship_u"], 0, 10**7)
        bg = u.int_in(d["bud_u"], 100, 2 * 10**7)
        if None in (bu, ru, su, bg):
            return u.inv(tid, "bad_input")
        tu = bu + ru + su
        vu = bg - tu
        return {
            "task_id": tid,
            "status": "valid",
            "total_usd": tu,
            "var_usd": vu,
            "in_budget": vu >= 0,
        }

    def fn_render_psb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pl = u.int_in(d["plans"], 1, 5000)
        ap = u.int_in(d["approved"], 0, 5000)
        rv = u.int_in(d["revs"], 0, 50000)
        oc = u.int_in(d["open_cmt"], 0, 50000)
        if None in (pl, ap, rv, oc) or ap > pl:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ap * 10000, pl)
        rm = pl - ap
        return {
            "task_id": tid,
            "status": "valid",
            "app_bps": abps,
            "rem_plans": rm,
            "cleared": rm == 0 and oc == 0,
        }

    def fn_render_exr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vw = u.int_in(d["views"], 1, 500)
        rn = u.int_in(d["rendered"], 0, 500)
        dp = u.int_in(d["dpi"], 72, 2400)
        md = u.int_in(d["min_dpi"], 72, 2400)
        if None in (vw, rn, dp, md) or rn > vw:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rn * 10000, vw)
        do = dp >= md
        return {
            "task_id": tid,
            "status": "valid",
            "rnd_bps": rbps,
            "dpi_ok": do,
            "deck_ok": rn == vw and do,
        }

    def fn_render_trm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tm = u.int_in(d["terms"], 1, 50000)
        mt = u.int_in(d["matched"], 0, 50000)
        mm = u.int_in(d["mismat"], 0, 50000)
        lg = u.int_in(d["langs"], 1, 100)
        if None in (tm, mt, mm, lg) or mt + mm != tm:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mt * 10000, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "mismat_cnt": mm,
            "term_ok": mm == 0,
        }

    def fn_render_lsc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 50000)
        rv = u.int_in(d["reviewed"], 0, 50000)
        fl = u.int_in(d["flags"], 0, 50000)
        hr = u.int_in(d["hrs_rem"], 0, 5000)
        if None in (pg, rv, fl, hr) or rv > pg:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rv * 10000, pg)
        rm = pg - rv
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rbps,
            "rem_pages": rm,
            "clear_ok": rm == 0 and fl == 0,
        }

    RENDER_FNS = {
        "onet-9288-estimate-set-exhibit-costs-construction": fn_render_exc,
        "onet-9293-submit-plans-approval-adapt-plans": fn_render_psb,
        "onet-9294-prepare-preliminary-renderings-proposed-exhibits": fn_render_exr,
        "onet-9330-check-translations-technical-terms-terminology": fn_render_trm,
        "onet-9331-read-written-legal-documents-scientific": fn_render_lsc,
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
