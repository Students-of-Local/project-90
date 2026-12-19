#!/usr/bin/env python3
"""Deterministic renderer for gov-edu-classroom-cap-ada-fit."""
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
  "gov-edu-classroom-cap-ada-fit": "gov-edu-classroom-cap-ada-fit",
  "gov-edu-commencement-honors-roll": "gov-edu-commencement-honors-roll",
  "gov-edu-concept-graph-dag-check": "gov-edu-concept-graph-dag-check",
  "gov-edu-conf-abstract-blind-lint": "gov-edu-conf-abstract-blind-lint",
  "gov-edu-consortium-aid-disburse": "gov-edu-consortium-aid-disburse",
  "gov-edu-dissertation-defense-chk": "gov-edu-dissertation-defense-chk",
  "gov-edu-drop-add-refund-ics": "gov-edu-drop-add-refund-ics",
  "gov-edu-dual-enroll-load-cap": "gov-edu-dual-enroll-load-cap",
  "gov-edu-ects-us-credit-convert": "gov-edu-ects-us-credit-convert",
  "gov-edu-effort-par-100pct-audit": "gov-edu-effort-par-100pct-audit",
  "gov-edu-export-control-travel-log": "gov-edu-export-control-travel-log",
  "gov-edu-extra-credit-cap-audit": "gov-edu-extra-credit-cap-audit",
  "gov-edu-faculty-load-overload-pay": "gov-edu-faculty-load-overload-pay",
  "gov-edu-fafsa-sai-coa-need-math": "gov-edu-fafsa-sai-coa-need-math",
  "gov-edu-fcoi-5k-disclosure-audit": "gov-edu-fcoi-5k-disclosure-audit",
  "gov-edu-irb-continuing-review-ics": "gov-edu-irb-continuing-review-ics",
  "gov-edu-isbn13-oer-booklist-qa": "gov-edu-isbn13-oer-booklist-qa",
  "gov-edu-jst-ace-military-credit": "gov-edu-jst-ace-military-credit",
  "gov-edu-kr20-cronbach-alpha": "gov-edu-kr20-cronbach-alpha",
  "gov-edu-late-grace-bank-penalty": "gov-edu-late-grace-bank-penalty"
}
REQ_FIELDS = {
  "gov-edu-classroom-cap-ada-fit": [
    "sections",
    "rooms"
  ],
  "gov-edu-commencement-honors-roll": [
    "students"
  ],
  "gov-edu-concept-graph-dag-check": [
    "edges"
  ],
  "gov-edu-conf-abstract-blind-lint": [
    "abstract",
    "max_words",
    "max_chars",
    "labels",
    "blind_terms"
  ],
  "gov-edu-consortium-aid-disburse": [
    "host_verified",
    "host_charges",
    "home_charges",
    "aid"
  ],
  "gov-edu-dissertation-defense-chk": [
    "committee_size",
    "external_members",
    "announcement_date",
    "defense_date",
    "schedule_conflicts"
  ],
  "gov-edu-drop-add-refund-ics": [
    "term_start",
    "r100",
    "r75",
    "r50",
    "r25",
    "pf_day",
    "w_day"
  ],
  "gov-edu-dual-enroll-load-cap": [
    "hs_credits",
    "college_credits",
    "max_combined",
    "gpa_hundredths",
    "parent_signoff",
    "principal_signoff"
  ],
  "gov-edu-ects-us-credit-convert": [
    "ratio_num",
    "ratio_den"
  ],
  "gov-edu-effort-par-100pct-audit": [
    "period"
  ],
  "gov-edu-export-control-travel-log": [
    "country",
    "departure_date",
    "screen_date",
    "screen_hits"
  ],
  "gov-edu-extra-credit-cap-audit": [
    "base_pct",
    "max_pct",
    "bonus_cap"
  ],
  "gov-edu-faculty-load-overload-pay": [
    "contract_credits",
    "rate_cents"
  ],
  "gov-edu-fafsa-sai-coa-need-math": [
    "coa_cents",
    "sai_cents",
    "efa_cents"
  ],
  "gov-edu-fcoi-5k-disclosure-audit": [
    "disclosure_date",
    "draw_date",
    "has_management_plan"
  ],
  "gov-edu-irb-continuing-review-ics": [
    "as_of"
  ],
  "gov-edu-isbn13-oer-booklist-qa": [
    "as_of"
  ],
  "gov-edu-jst-ace-military-credit": [
    "as_of"
  ],
  "gov-edu-kr20-cronbach-alpha": [
    "as_of"
  ],
  "gov-edu-late-grace-bank-penalty": [
    "as_of"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-edu-classroom-cap-ada-fit": [
    "rooms",
    "sections"
  ],
  "gov-edu-commencement-honors-roll": [
    "students",
    "students_csv"
  ],
  "gov-edu-concept-graph-dag-check": [
    "edges",
    "edges_csv"
  ],
  "gov-edu-conf-abstract-blind-lint": [
    "abstract",
    "blind_terms",
    "labels",
    "max_chars",
    "max_words"
  ],
  "gov-edu-consortium-aid-disburse": [
    "aid",
    "home_charges",
    "host_charges",
    "host_verified"
  ],
  "gov-edu-dissertation-defense-chk": [
    "announcement_date",
    "committee_size",
    "defense_date",
    "external_members",
    "schedule_conflicts"
  ],
  "gov-edu-drop-add-refund-ics": [
    "pf_day",
    "r100",
    "r25",
    "r50",
    "r75",
    "term_start",
    "w_day"
  ],
  "gov-edu-dual-enroll-load-cap": [
    "college_credits",
    "gpa_hundredths",
    "hs_credits",
    "max_combined",
    "parent_signoff",
    "principal_signoff"
  ],
  "gov-edu-ects-us-credit-convert": [
    "courses",
    "courses_csv",
    "ratio_den",
    "ratio_num"
  ],
  "gov-edu-effort-par-100pct-audit": [
    "efforts",
    "efforts_csv",
    "period"
  ],
  "gov-edu-export-control-travel-log": [
    "country",
    "departure_date",
    "screen_date",
    "screen_hits"
  ],
  "gov-edu-extra-credit-cap-audit": [
    "base_pct",
    "bonus_cap",
    "items",
    "items_csv",
    "max_pct"
  ],
  "gov-edu-faculty-load-overload-pay": [
    "contract_credits",
    "rate_cents",
    "roster",
    "roster_csv"
  ],
  "gov-edu-fafsa-sai-coa-need-math": [
    "coa_cents",
    "efa_cents",
    "sai_cents"
  ],
  "gov-edu-fcoi-5k-disclosure-audit": [
    "disclosure_date",
    "draw_date",
    "has_management_plan",
    "interests",
    "interests_csv"
  ],
  "gov-edu-irb-continuing-review-ics": [
    "as_of",
    "items",
    "items_csv"
  ],
  "gov-edu-isbn13-oer-booklist-qa": [
    "as_of",
    "items",
    "items_csv"
  ],
  "gov-edu-jst-ace-military-credit": [
    "as_of",
    "items"
  ],
  "gov-edu-kr20-cronbach-alpha": [
    "as_of",
    "items",
    "items_csv"
  ],
  "gov-edu-late-grace-bank-penalty": [
    "as_of",
    "decay_bp",
    "items",
    "items_csv"
  ]
}.items()}
CSV_MODES = {
  "gov-edu-commencement-honors-roll": [
    "students",
    "students_csv"
  ],
  "gov-edu-concept-graph-dag-check": [
    "edges",
    "edges_csv"
  ],
  "gov-edu-ects-us-credit-convert": [
    "courses",
    "courses_csv"
  ],
  "gov-edu-effort-par-100pct-audit": [
    "efforts",
    "efforts_csv"
  ],
  "gov-edu-extra-credit-cap-audit": [
    "items",
    "items_csv"
  ],
  "gov-edu-faculty-load-overload-pay": [
    "roster",
    "roster_csv"
  ],
  "gov-edu-fcoi-5k-disclosure-audit": [
    "interests",
    "interests_csv"
  ],
  "gov-edu-irb-continuing-review-ics": [
    "items",
    "items_csv"
  ],
  "gov-edu-isbn13-oer-booklist-qa": [
    "items",
    "items_csv"
  ],
  "gov-edu-kr20-cronbach-alpha": [
    "items",
    "items_csv"
  ],
  "gov-edu-late-grace-bank-penalty": [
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
    def render_classroom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [f for f in ("sections", "rooms") if f not in d]
        if miss:
            return u.need(tid, miss)
        sl, rl = d.get("sections"), d.get("rooms")
        if type(sl) is not list or type(rl) is not list or not sl or not rl:
            return u.inv(tid, "invalid_input")
        secs, sids = [], set()
        for x in sl:
            if type(x) is not dict:
                return u.inv(tid, "invalid_input")
            sid = u.str_id(x.get("id"), 80)
            s = u.int_in(x.get("s"), 1, 1440)
            e = u.int_in(x.get("e"), 1, 1440)
            n = u.int_in(x.get("n"), 1, 100000)
            if sid is None or s is None or e is None or n is None or s >= e or sid in sids:
                return u.inv(tid, "invalid_input")
            flags = []
            for k in ("ada", "av", "lab"):
                v = x.get(k)
                if type(v) is not bool:
                    return u.inv(tid, "invalid_input")
                flags.append(v)
            sids.add(sid)
            secs.append((sid, s, e, n, flags[0], flags[1], flags[2]))
        rooms, rids = [], set()
        for x in rl:
            if type(x) is not dict:
                return u.inv(tid, "invalid_input")
            rid = u.str_id(x.get("id"), 80)
            cap = u.int_in(x.get("cap"), 1, 100000)
            if rid is None or cap is None or rid in rids:
                return u.inv(tid, "invalid_input")
            flags = []
            for k in ("ada", "av", "lab"):
                v = x.get(k)
                if type(v) is not bool:
                    return u.inv(tid, "invalid_input")
                flags.append(v)
            rids.add(rid)
            rooms.append((rid, cap, flags[0], flags[1], flags[2]))
        secs.sort(key=lambda z: z[0])
        rooms.sort(key=lambda z: z[0])
        used = {r[0]: [] for r in rooms}
        picks = []

        def solve(i):
            if i == len(secs):
                return True
            sid, s, e, n, ada, av, lab = secs[i]
            for r in rooms:
                rid, cap, rada, rav, rlab = r
                if cap < n or (ada and not rada) or (av and not rav) or (lab and not rlab):
                    continue
                clash = False
                for os, oe in used[rid]:
                    if s < oe and os < e:
                        clash = True
                        break
                if clash:
                    continue
                used[rid].append((s, e))
                picks.append({"section": sid, "room": rid})
                if solve(i + 1):
                    return True
                picks.pop()
                used[rid].pop()
            return False

        if not solve(0):
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "assignments": picks,
                "rooms_used": len({p["room"] for p in picks}),
                "checked_fields": ["sections", "rooms"]}

    def render_commencement(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "students" not in d and "students_csv" not in d:
            return u.need(tid, ["students"])
        rows = []
        if "students" in d:
            raw = d.get("students")
            if type(raw) is not list or not raw:
                return u.inv(tid, "invalid_input")
            for x in raw:
                if type(x) is not dict:
                    return u.inv(tid, "invalid_input")
                name = u.str_id(x.get("name"), 80)
                cleared = x.get("cleared")
                res = u.int_in(x.get("residency"), 0, 300)
                ph = u.str_id(x.get("phonetic"), 80)
                if name is None or type(cleared) is not bool or res is None or ph is None:
                    return u.inv(tid, "invalid_input")
                rows.append((name, cleared, res, ph))
        else:
            raw = d.get("students_csv")
            if type(raw) is not str:
                return u.inv(tid, "invalid_input")
            rr = u.parse_csv(raw, ("name", "cleared", "residency", "phonetic"), max_rows=50)
            if rr is None or not rr:
                return u.inv(tid, "invalid_input")
            for r in rr:
                if type(r) is not list or len(r) != 4:
                    return u.inv(tid, "invalid_input")
                name = u.str_id(r[0], 80)
                cleared = u.csv_bool(r[1])
                res = u.csv_int(r[2], 0, 300)
                ph = u.str_id(r[3], 80)
                if name is None or cleared is None or res is None or ph is None:
                    return u.inv(tid, "invalid_input")
                rows.append((name, cleared, res, ph))
        names = [r[0] for r in rows]
        for i in range(len(names) - 1):
            if names[i] >= names[i + 1]:
                return u.inv(tid, "invalid_input")
        manifest = []
        for i, (name, cleared, res, ph) in enumerate(rows):
            if not cleared:
                return u.inv(tid, "invalid_input")
            cord = "summa" if res >= 60 else "magna" if res >= 45 else "cum" if res >= 30 else "none"
            manifest.append({"seat": i + 1, "name": name, "phonetic": ph, "cord": cord})
        return {"task_id": tid, "status": "valid", "manifest": manifest,
                "cord_scale": ["none", "cum", "magna", "summa"],
                "checked_fields": ["name", "cleared", "residency", "phonetic"]}

    def render_dag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "edges" not in d and "edges_csv" not in d:
            return u.need(tid, ["edges"])
        pairs = []
        if "edges" in d:
            el = d.get("edges")
            if type(el) is not list or not el:
                return u.inv(tid, "invalid_input")
            for x in el:
                if type(x) is not dict:
                    return u.inv(tid, "invalid_input")
                a = u.str_id(x.get("from"), 80)
                b = u.str_id(x.get("to"), 80)
                if a is None or b is None:
                    return u.inv(tid, "invalid_input")
                pairs.append((a, b))
        else:
            raw = d.get("edges_csv")
            if type(raw) is not str:
                return u.inv(tid, "invalid_input")
            rr = u.parse_csv(raw, ("from", "to"), max_rows=100)
            if rr is None or not rr:
                return u.inv(tid, "invalid_input")
            for r in rr:
                if type(r) is not list or len(r) != 2:
                    return u.inv(tid, "invalid_input")
                a = u.str_id(r[0], 80)
                b = u.str_id(r[1], 80)
                if a is None or b is None:
                    return u.inv(tid, "invalid_input")
                pairs.append((a, b))
        nodes, edges = set(), set()
        for a, b in pairs:
            edges.add((a, b))
            nodes.add(a)
            nodes.add(b)
        adj = {v: [] for v in sorted(nodes)}
        indeg = {v: 0 for v in sorted(nodes)}
        for a, b in sorted(edges):
            adj[a].append(b)
            indeg[b] += 1
        roots = sorted(v for v in nodes if indeg[v] == 0)
        avail = list(roots)
        order = []
        rem = dict(indeg)
        while avail:
            x = avail.pop(0)
            order.append(x)
            for y in adj[x]:
                rem[y] -= 1
                if rem[y] == 0:
                    avail.append(y)
                    avail.sort()
        if len(order) != len(nodes):
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "roots": roots, "order": order,
                "checked_fields": ["edges", "edges_csv"]}

    def render_abstract(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("abstract", "max_words", "max_chars", "labels", "blind_terms")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        text = d.get("abstract")
        if type(text) is not str or not text:
            return u.inv(tid, "invalid_input")
        mw = u.int_in(d.get("max_words"), 1, 100000)
        mc = u.int_in(d.get("max_chars"), 1, 100000)
        labels = d.get("labels")
        terms = d.get("blind_terms")
        if mw is None or mc is None or type(labels) is not list or type(terms) is not list:
            return u.inv(tid, "invalid_input")
        labs, tms = [], []
        for x in labels:
            s = u.str_id(x, 80)
            if s is None:
                return u.inv(tid, "invalid_input")
            labs.append(s)
        for x in terms:
            s = u.str_id(x, 80)
            if s is None:
                return u.inv(tid, "invalid_input")
            tms.append(s.lower())
        if not labs:
            return u.inv(tid, "invalid_input")
        for lab in labs:
            if lab + ":" not in text:
                return u.inv(tid, "invalid_input")
        words = len(text.split())
        chars = len(text)
        if words > mw or chars > mc:
            return u.inv(tid, "invalid_input")
        low = text.lower()
        for t in tms:
            if t and t in low:
                return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "words": words, "chars": chars,
                "section_count": len(labs), "leaks": 0, "checked_fields": list(req)}

    def render_consortium(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("host_verified", "host_charges", "home_charges", "aid")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        hv = d.get("host_verified")
        if type(hv) is not bool:
            return u.inv(tid, "invalid_input")
        hc = u.int_in(d.get("host_charges"), 0, 1000000000)
        mc = u.int_in(d.get("home_charges"), 0, 1000000000)
        aid = u.int_in(d.get("aid"), 0, 1000000000)
        if hc is None or mc is None or aid is None or hv is not True:
            return u.inv(tid, "invalid_input")
        tot = hc + mc
        if tot <= 0:
            return u.inv(tid, "invalid_input")
        transfer = u.div_he(aid * hc, tot)
        return {"task_id": tid, "status": "valid", "adjusted_coa": tot,
                "transfer_cents": transfer, "refund_cents": aid - transfer,
                "checked_fields": list(req)}

    RENDER_FNS = {
        "gov-edu-classroom-cap-ada-fit": render_classroom,
        "gov-edu-commencement-honors-roll": render_commencement,
        "gov-edu-concept-graph-dag-check": render_dag,
        "gov-edu-conf-abstract-blind-lint": render_abstract,
        "gov-edu-consortium-aid-disburse": render_consortium,
    }
    return RENDER_FNS


def _init_b1():
    def rnd_edu_defense(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("committee_size", "external_members", "announcement_date", "defense_date", "schedule_conflicts")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        cs = u.int_in(d.get("committee_size"), 1, 50)
        em = u.int_in(d.get("external_members"), 0, 50)
        sc = u.int_in(d.get("schedule_conflicts"), 0, 50)
        ad = u.parse_date(d.get("announcement_date"))
        dd = u.parse_date(d.get("defense_date"))
        if cs is None or em is None or sc is None or ad is None or dd is None:
            return u.inv(tid, "bad_value")
        if cs < 3:
            return u.inv(tid, "committee_too_small")
        if em < 1 or em > cs:
            return u.inv(tid, "external_missing")
        nd = (dd - ad).days
        if nd < 14:
            return u.inv(tid, "notice_short")
        if sc != 0:
            return u.inv(tid, "schedule_conflict")
        return {"task_id": tid, "status": "valid", "committee_size": cs, "external_members": em, "notice_days": nd, "schedule_conflicts": sc, "clearance": "cleared"}

    def rnd_edu_refund(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("term_start", "r100", "r75", "r50", "r25", "pf_day", "w_day")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        ts = u.parse_date(d.get("term_start"))
        vals = [u.int_in(d.get(k), 0, 366) for k in ("r100", "r75", "r50", "r25", "pf_day", "w_day")]
        if ts is None or any(v is None for v in vals):
            return u.inv(tid, "bad_value")
        r100, r75, r50, r25, pf, wd = vals
        if not (r100 < r75 < r50 < r25 <= pf <= wd):
            return u.inv(tid, "refund_order")
        from datetime import timedelta
        d100 = ts + timedelta(days=r100)
        d75 = ts + timedelta(days=r75)
        d50 = ts + timedelta(days=r50)
        d25 = ts + timedelta(days=r25)
        dpf = ts + timedelta(days=pf)
        dwd = ts + timedelta(days=wd)
        ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//BlitzFactory//EDU//EN", "CALSCALE:GREGORIAN"]
        for code, dt, summary in (("100", d100, "100% refund cutoff"), ("75", d75, "75% refund cutoff"), ("50", d50, "50% refund cutoff"), ("25", d25, "25% refund cutoff"), ("PF", dpf, "Pass/Fail election deadline"), ("W", dwd, "W withdrawal deadline")):
            ics.extend(["BEGIN:VEVENT", "UID:" + tid + "-" + code + "@blitz", "DTSTAMP:20260101T000000Z", "DTSTART;VALUE=DATE:" + dt.isoformat().replace("-", ""), "SUMMARY:" + summary, "END:VEVENT"])
        ics.append("END:VCALENDAR")
        return {"task_id": tid, "status": "valid", "refund_100_date": d100.isoformat(), "refund_75_date": d75.isoformat(), "refund_50_date": d50.isoformat(), "refund_25_date": d25.isoformat(), "pass_fail_date": dpf.isoformat(), "withdraw_date": dwd.isoformat(), "ics": "\r\n".join(ics) + "\r\n"}

    def rnd_edu_dual(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("hs_credits", "college_credits", "max_combined", "gpa_hundredths", "parent_signoff", "principal_signoff")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        hs = u.int_in(d.get("hs_credits"), 0, 60)
        cc = u.int_in(d.get("college_credits"), 0, 60)
        mc = u.int_in(d.get("max_combined"), 1, 120)
        gp = u.int_in(d.get("gpa_hundredths"), 0, 400)
        ps = u.int_in(d.get("parent_signoff"), 0, 1)
        pr = u.int_in(d.get("principal_signoff"), 0, 1)
        if hs is None or cc is None or mc is None or gp is None or ps is None or pr is None:
            return u.inv(tid, "bad_value")
        comb = hs + cc
        if comb > mc:
            return u.inv(tid, "load_exceeded")
        if gp < 300:
            return u.inv(tid, "gpa_low")
        if ps != 1 or pr != 1:
            return u.inv(tid, "signoff_missing")
        return {"task_id": tid, "status": "valid", "combined_credits": comb, "max_combined": mc, "gpa_hundredths": gp, "gpa": str(gp // 100) + "." + str(gp % 100).zfill(2), "approval": "approved"}

    def rnd_edu_ects(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("ratio_num", "ratio_den") if k not in d or d[k] is None or d[k] == ""]
        has_j = "courses" in d and d["courses"] is not None and d["courses"] != ""
        has_c = "courses_csv" in d and d["courses_csv"] is not None and d["courses_csv"] != ""
        if not has_j and not has_c:
            miss.append("courses")
        if miss:
            return u.need(tid, miss)
        rn = u.int_in(d.get("ratio_num"), 1, 20)
        rd = u.int_in(d.get("ratio_den"), 1, 20)
        if rn is None or rd is None:
            return u.inv(tid, "bad_ratio")
        rows = []
        if has_j:
            raw = d.get("courses")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_rows")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_rows")
                e = u.int_in(it.get("ects"), 1, 120)
                g = u.int_in(it.get("grade_points"), 0, 400)
                if e is None or g is None:
                    return u.inv(tid, "bad_rows")
                rows.append((e, g))
        else:
            raw = d.get("courses_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            pr = u.parse_csv(raw, ("ects", "grade_points"), max_rows=50)
            if pr is None:
                return u.inv(tid, "bad_csv")
            if len(pr) == 0 or len(pr) > 50:
                return u.inv(tid, "bad_rows")
            for row in pr:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_rows")
                e = u.csv_int(row[0], 1, 120)
                g = u.csv_int(row[1], 0, 400)
                if e is None or g is None:
                    return u.inv(tid, "bad_rows")
                rows.append((e, g))
        total_ects = 0
        total_us = 0
        weighted = 0
        for e, g in rows:
            total_ects += e
            us = u.div_he(e * rn, rd)
            total_us += us
            weighted += g * us
        if total_us <= 0:
            return u.inv(tid, "bad_rows")
        gpa = u.div_he(weighted, total_us)
        return {"task_id": tid, "status": "valid", "total_ects": total_ects, "total_us_credits": total_us, "course_count": len(rows), "gpa_hundredths": gpa, "gpa": str(gpa // 100) + "." + str(gpa % 100).zfill(2), "audit": "mapped"}

    def rnd_edu_par(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if "period" not in d or d["period"] is None or d["period"] == "":
            miss.append("period")
        has_j = "efforts" in d and d["efforts"] is not None and d["efforts"] != ""
        has_c = "efforts_csv" in d and d["efforts_csv"] is not None and d["efforts_csv"] != ""
        if not has_j and not has_c:
            miss.append("efforts")
        if miss:
            return u.need(tid, miss)
        period = u.str_id(d.get("period"), cap=40)
        if period is None:
            return u.inv(tid, "bad_value")
        rows = []
        if has_j:
            raw = d.get("efforts")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_rows")
            for it in raw:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_rows")
                p = u.str_id(it.get("person"), cap=40)
                f = u.int_in(it.get("federal"), 0, 10000)
                t = u.int_in(it.get("teaching"), 0, 10000)
                c = u.int_in(it.get("cost_share"), 0, 10000)
                if p is None or f is None or t is None or c is None:
                    return u.inv(tid, "bad_rows")
                rows.append((p, f, t, c))
        else:
            raw = d.get("efforts_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            pr = u.parse_csv(raw, ("person", "federal", "teaching", "cost_share"), max_rows=50)
            if pr is None:
                return u.inv(tid, "bad_csv")
            if len(pr) == 0 or len(pr) > 50:
                return u.inv(tid, "bad_rows")
            for row in pr:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_rows")
                p = u.str_id(row[0], cap=40)
                f = u.csv_int(row[1], 0, 10000)
                t = u.csv_int(row[2], 0, 10000)
                c = u.csv_int(row[3], 0, 10000)
                if p is None or f is None or t is None or c is None:
                    return u.inv(tid, "bad_rows")
                rows.append((p, f, t, c))
        sums = {}
        for p, f, t, c in rows:
            sums[p] = sums.get(p, 0) + f + t + c
        for p in sums:
            if sums[p] != 10000:
                return u.inv(tid, "fte_not_100")
        return {"task_id": tid, "status": "valid", "period": period, "people": len(sums), "total_fte_hundredths": 10000 * len(sums), "audit": "balanced"}

    RENDER_FNS = {
        "gov-edu-dissertation-defense-chk": rnd_edu_defense,
        "gov-edu-drop-add-refund-ics": rnd_edu_refund,
        "gov-edu-dual-enroll-load-cap": rnd_edu_dual,
        "gov-edu-ects-us-credit-convert": rnd_edu_ects,
        "gov-edu-effort-par-100pct-audit": rnd_edu_par,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_travel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("country", "departure_date", "screen_date", "screen_hits"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        c = d.get("country")
        if not isinstance(c, str):
            return u.inv(tid, "invalid_input")
        cid = u.str_id(c)
        if cid is None:
            return u.inv(tid, "invalid_input")
        depv = d.get("departure_date")
        scrv = d.get("screen_date")
        if not isinstance(depv, str) or not isinstance(scrv, str):
            return u.inv(tid, "invalid_input")
        dep = u.parse_date(depv)
        scr = u.parse_date(scrv)
        if dep is None or scr is None:
            return u.inv(tid, "invalid_input")
        hits = u.int_in(d.get("screen_hits"), 0, 100)
        if hits is None:
            return u.inv(tid, "invalid_input")
        code = cid.upper()
        sanctioned = code in ("IR", "KP", "SY", "CU", "RU", "BY")
        screening_ok = (hits == 0) and (scr <= dep)
        loaner_required = sanctioned
        cleared = (not sanctioned) and screening_ok
        return {"task_id": tid, "status": "valid", "sanctioned": sanctioned, "screening_ok": screening_ok, "loaner_required": loaner_required, "cleared": cleared}

    def fn_render_extra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("base_pct", "max_pct", "bonus_cap"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                miss.append(k)
        has_data = False
        if "items_csv" in d and d["items_csv"] is not None and d["items_csv"] != "":
            has_data = True
        if "items" in d and d["items"] is not None and d["items"] != "":
            has_data = True
        if not has_data:
            miss.append("items_csv")
        if miss:
            return u.need(tid, miss)
        base = u.int_in(d.get("base_pct"), 0, 100)
        maxp = u.int_in(d.get("max_pct"), 0, 100)
        cap = u.int_in(d.get("bonus_cap"), 0, 100)
        if base is None or maxp is None or cap is None or base > maxp:
            return u.inv(tid, "invalid_input")
        total = 0
        use_csv = "items_csv" in d and d["items_csv"] is not None and d["items_csv"] != ""
        if use_csv:
            raw = d["items_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("points", "verified"), 50)
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "invalid_input")
                if not isinstance(row[0], str) or not isinstance(row[1], str):
                    return u.inv(tid, "invalid_input")
                pts = u.csv_int(row[0], 0, 100)
                ver = u.csv_bool(row[1])
                if pts is None or ver is None:
                    return u.inv(tid, "invalid_input")
                if ver:
                    total += pts
        else:
            items = d.get("items")
            if not isinstance(items, list) or len(items) == 0:
                return u.inv(tid, "invalid_input")
            for item in items:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                if "points" not in item or "verified" not in item:
                    return u.inv(tid, "invalid_input")
                pv = item.get("points")
                vv = item.get("verified")
                if type(pv) is int:
                    pts = u.int_in(pv, 0, 100)
                elif isinstance(pv, str):
                    pts = u.csv_int(pv, 0, 100)
                else:
                    pts = None
                if type(vv) is bool:
                    ver = vv
                elif isinstance(vv, str):
                    ver = u.csv_bool(vv)
                else:
                    ver = None
                if pts is None or ver is None:
                    return u.inv(tid, "invalid_input")
                if ver:
                    total += pts
        applied = total if total < cap else cap
        final = base + applied
        if final > maxp:
            final = maxp
        return {"task_id": tid, "status": "valid", "bonus_applied": applied, "final_pct": final}

    def fn_render_faculty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("contract_credits", "rate_cents"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                miss.append(k)
        has_data = False
        if "roster_csv" in d and d["roster_csv"] is not None and d["roster_csv"] != "":
            has_data = True
        if "roster" in d and d["roster"] is not None and d["roster"] != "":
            has_data = True
        if not has_data:
            miss.append("roster_csv")
        if miss:
            return u.need(tid, miss)
        contract = u.int_in(d.get("contract_credits"), 0, 30)
        rate = u.int_in(d.get("rate_cents"), 0, 1000000)
        if contract is None or rate is None:
            return u.inv(tid, "invalid_input")
        taught = 0
        released = 0
        enrollment = 0
        if "roster_csv" in d and d["roster_csv"] is not None and d["roster_csv"] != "":
            raw = d["roster_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("credits", "enrollment", "release"), 50)
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "invalid_input")
                if not isinstance(row[0], str) or not isinstance(row[1], str) or not isinstance(row[2], str):
                    return u.inv(tid, "invalid_input")
                cr = u.csv_int(row[0], 0, 30)
                enr = u.csv_int(row[1], 0, 10000)
                rel = u.csv_bool(row[2])
                if cr is None or enr is None or rel is None:
                    return u.inv(tid, "invalid_input")
                enrollment += enr
                if rel:
                    released += cr
                else:
                    taught += cr
        else:
            roster = d.get("roster")
            if not isinstance(roster, list) or len(roster) == 0:
                return u.inv(tid, "invalid_input")
            for item in roster:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                if "credits" not in item or "enrollment" not in item or "release" not in item:
                    return u.inv(tid, "invalid_input")
                cv = item.get("credits")
                ev = item.get("enrollment")
                rv = item.get("release")
                if type(cv) is int:
                    cr = u.int_in(cv, 0, 30)
                elif isinstance(cv, str):
                    cr = u.csv_int(cv, 0, 30)
                else:
                    cr = None
                if type(ev) is int:
                    enr = u.int_in(ev, 0, 10000)
                elif isinstance(ev, str):
                    enr = u.csv_int(ev, 0, 10000)
                else:
                    enr = None
                if type(rv) is bool:
                    rel = rv
                elif isinstance(rv, str):
                    rel = u.csv_bool(rv)
                else:
                    rel = None
                if cr is None or enr is None or rel is None:
                    return u.inv(tid, "invalid_input")
                enrollment += enr
                if rel:
                    released += cr
                else:
                    taught += cr
        overload = taught - contract
        if overload < 0:
            overload = 0
        pay = overload * rate
        return {"task_id": tid, "status": "valid", "taught_credits": taught, "release_credits": released, "overload_credits": overload, "pay_cents": pay, "total_enrollment": enrollment}

    def fn_render_fafsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("coa_cents", "sai_cents", "efa_cents"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        coa = u.int_in(d.get("coa_cents"), 0, 100000000)
        sai = u.int_in(d.get("sai_cents"), -100000000, 100000000)
        efa = u.int_in(d.get("efa_cents"), 0, 100000000)
        if coa is None or sai is None or efa is None:
            return u.inv(tid, "invalid_input")
        sai_pos = sai if sai > 0 else 0
        base_need = coa - sai_pos
        if base_need < 0:
            base_need = 0
        need = base_need - efa
        if need < 0:
            need = 0
        return {"task_id": tid, "status": "valid", "need_before_efa_cents": base_need, "financial_need_cents": need}

    def fn_render_fcoi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = []
        for k in ("disclosure_date", "draw_date", "has_management_plan"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                miss.append(k)
        has_data = False
        if "interests_csv" in d and d["interests_csv"] is not None and d["interests_csv"] != "":
            has_data = True
        if "interests" in d and d["interests"] is not None and d["interests"] != "":
            has_data = True
        if not has_data:
            miss.append("interests_csv")
        if miss:
            return u.need(tid, miss)
        discv = d.get("disclosure_date")
        drawv = d.get("draw_date")
        if not isinstance(discv, str) or not isinstance(drawv, str):
            return u.inv(tid, "invalid_input")
        disc = u.parse_date(discv)
        draw = u.parse_date(drawv)
        if disc is None or draw is None:
            return u.inv(tid, "invalid_input")
        mp = d.get("has_management_plan")
        if type(mp) is bool:
            plan = mp
        elif isinstance(mp, str):
            plan = u.csv_bool(mp)
            if plan is None:
                return u.inv(tid, "invalid_input")
        else:
            return u.inv(tid, "invalid_input")
        equity = 0
        income = 0
        max_bps = 0
        if "interests_csv" in d and d["interests_csv"] is not None and d["interests_csv"] != "":
            raw = d["interests_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw, ("equity_cents", "income_cents", "ownership_bps"), 50)
            if not isinstance(rows, list) or len(rows) == 0:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "invalid_input")
                if not isinstance(row[0], str) or not isinstance(row[1], str) or not isinstance(row[2], str):
                    return u.inv(tid, "invalid_input")
                eq = u.csv_int(row[0], 0, 100000000)
                inc = u.csv_int(row[1], 0, 100000000)
                bps = u.csv_int(row[2], 0, 10000)
                if eq is None or inc is None or bps is None:
                    return u.inv(tid, "invalid_input")
                equity += eq
                income += inc
                if bps > max_bps:
                    max_bps = bps
        else:
            interests = d.get("interests")
            if not isinstance(interests, list) or len(interests) == 0:
                return u.inv(tid, "invalid_input")
            for item in interests:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                if "equity_cents" not in item or "income_cents" not in item or "ownership_bps" not in item:
                    return u.inv(tid, "invalid_input")
                ev = item.get("equity_cents")
                iv = item.get("income_cents")
                bv = item.get("ownership_bps")
                if type(ev) is int:
                    eq = u.int_in(ev, 0, 100000000)
                elif isinstance(ev, str):
                    eq = u.csv_int(ev, 0, 100000000)
                else:
                    eq = None
                if type(iv) is int:
                    inc = u.int_in(iv, 0, 100000000)
                elif isinstance(iv, str):
                    inc = u.csv_int(iv, 0, 100000000)
                else:
                    inc = None
                if type(bv) is int:
                    bps = u.int_in(bv, 0, 10000)
                elif isinstance(bv, str):
                    bps = u.csv_int(bv, 0, 10000)
                else:
                    bps = None
                if eq is None or inc is None or bps is None:
                    return u.inv(tid, "invalid_input")
                equity += eq
                income += inc
                if bps > max_bps:
                    max_bps = bps
        flagged = (equity >= 500000) or (income >= 500000) or (max_bps > 500)
        delta = (draw - disc).days
        current = delta >= 0 and delta < 365
        mgmt_ok = (not flagged) or plan
        cleared = current and mgmt_ok
        return {"task_id": tid, "status": "valid", "disclosure_current": current, "fcoi_flagged": flagged, "management_ok": mgmt_ok, "cleared": cleared}

    RENDER_FNS = {
        "gov-edu-export-control-travel-log": fn_render_travel,
        "gov-edu-extra-credit-cap-audit": fn_render_extra,
        "gov-edu-faculty-load-overload-pay": fn_render_faculty,
        "gov-edu-fafsa-sai-coa-need-math": fn_render_fafsa,
        "gov-edu-fcoi-5k-disclosure-audit": fn_render_fcoi,
    }
    return RENDER_FNS


def _init_b3():
    T1 = "gov-edu-irb-continuing-review-ics"

    T2 = "gov-edu-isbn13-oer-booklist-qa"

    T3 = "gov-edu-jst-ace-military-credit"

    T4 = "gov-edu-kr20-cronbach-alpha"

    T5 = "gov-edu-late-grace-bank-penalty"

    def fn_render_irb(tid, d, u):
        import datetime
        if not isinstance(d, dict) or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_record")
        header = ("id", "cat", "approved", "citi")
        raw = []
        if "items_csv" in d:
            text = d.get("items_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_record")
            rows = u.parse_csv(text, header, max_rows=20)
            if rows is None:
                return u.inv(tid, "bad_record")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_record")
                raw.append({"id": r[0], "cat": r[1], "approved": r[2], "citi": r[3]})
        elif "items" in d:
            items = d.get("items")
            if not isinstance(items, (list, tuple)) or not items or len(items) > 20:
                return u.inv(tid, "bad_record")
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_record")
                raw.append(it)
        else:
            return u.need(tid, ["items_csv"])
        seen = set()
        cat_map = {"46.104": "exempt", "46.110": "expedited", "46.111": "full"}
        counts = {"exempt": 0, "expedited": 0, "full": 0}
        r60 = 0
        r30 = 0
        ics_days = []
        for it in raw:
            pid = u.str_id(it.get("id"))
            if pid is None or pid in seen:
                return u.inv(tid, "bad_record")
            seen.add(pid)
            cat = it.get("cat")
            if not isinstance(cat, str) or cat not in cat_map:
                return u.inv(tid, "bad_record")
            approved = u.parse_date(it.get("approved"))
            citi = u.parse_date(it.get("citi"))
            if approved is None or citi is None or citi < approved:
                return u.inv(tid, "bad_record")
            expiry = approved + datetime.timedelta(days=365)
            counts[cat_map[cat]] += 1
            diff = (expiry - as_of).days
            if diff <= 30:
                r30 += 1
                ics_days.append(expiry.toordinal() - 30)
            elif diff <= 60:
                r60 += 1
                ics_days.append(expiry.toordinal() - 60)
            else:
                ics_days.append(expiry.toordinal())
        return {
            "task_id": tid, "status": "valid", "count": len(raw),
            "exempt": counts["exempt"], "expedited": counts["expedited"],
            "full": counts["full"], "reminder_60d": r60, "reminder_30d": r30,
            "ics_days": ics_days,
        }

    def fn_render_isbn(tid, d, u):
        if not isinstance(d, dict) or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        if u.parse_date(d.get("as_of")) is None:
            return u.inv(tid, "bad_record")
        header = ("isbn", "author", "edition", "oer", "price_cents")
        recs = []
        if "items_csv" in d:
            text = d.get("items_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_record")
            rows = u.parse_csv(text, header, max_rows=20)
            if rows is None:
                return u.inv(tid, "bad_record")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_record")
                oer = u.csv_bool(r[3])
                price = u.csv_int(r[4], 0, 1000000)
                if oer is None or price is None:
                    return u.inv(tid, "bad_record")
                recs.append((r[0], r[1], r[2], oer, price))
        elif "items" in d:
            items = d.get("items")
            if not isinstance(items, (list, tuple)) or not items or len(items) > 20:
                return u.inv(tid, "bad_record")
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_record")
                isbn = it.get("isbn")
                author = it.get("author")
                edition = it.get("edition")
                oer = it.get("oer")
                price = u.int_in(it.get("price_cents"), 0, 1000000)
                if not isinstance(isbn, str) or type(oer) is not bool or price is None:
                    return u.inv(tid, "bad_record")
                if author is None:
                    author = ""
                elif not isinstance(author, str):
                    return u.inv(tid, "bad_record")
                if edition is None:
                    edition = ""
                elif not isinstance(edition, str):
                    return u.inv(tid, "bad_record")
                recs.append((isbn, author, edition, oer, price))
        else:
            return u.need(tid, ["items_csv"])
        miss_author = 0
        miss_edition = 0
        oer_zero = 0
        for isbn, author, edition, oer, price in recs:
            if len(isbn) != 13 or any(c < "0" or c > "9" for c in isbn):
                return u.inv(tid, "bad_record")
            total = 0
            for idx, ch in enumerate(isbn[:12]):
                dg = ord(ch) - 48
                total += dg if idx % 2 == 0 else 3 * dg
            expected = (10 - (total % 10)) % 10
            if ord(isbn[12]) - 48 != expected:
                return u.inv(tid, "bad_record")
            if author.strip() == "":
                miss_author += 1
            if edition.strip() == "":
                miss_edition += 1
            if oer != (price == 0):
                return u.inv(tid, "bad_record")
            if oer:
                oer_zero += 1
        return {
            "task_id": tid, "status": "valid", "books": len(recs),
            "valid_isbn": len(recs), "missing_author": miss_author,
            "missing_edition": miss_edition, "oer_zero_price": oer_zero,
        }

    def fn_render_jst(tid, d, u):
        if not isinstance(d, dict) or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        if u.parse_date(d.get("as_of")) is None:
            return u.inv(tid, "bad_record")
        items = d.get("items")
        if items is None:
            return u.need(tid, ["items"])
        if not isinstance(items, (list, tuple)) or not items or len(items) > 50:
            return u.inv(tid, "bad_record")
        seen = set()
        dups = 0
        lower = 0
        upper = 0
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_record")
            code = u.str_id(it.get("code"))
            if code is None:
                return u.inv(tid, "bad_record")
            level = it.get("level")
            if not isinstance(level, str) or level not in ("L", "U"):
                return u.inv(tid, "bad_record")
            cred = u.int_in(it.get("credits"), 0, 24)
            if cred is None:
                return u.inv(tid, "bad_record")
            tech = it.get("tech")
            if type(tech) is not bool:
                return u.inv(tid, "bad_record")
            if code in seen:
                dups += 1
                continue
            seen.add(code)
            if tech:
                if level == "L":
                    lower += cred
                else:
                    upper += cred
        return {
            "task_id": tid, "status": "valid", "courses": len(items),
            "unique": len(seen), "duplicates": dups, "lower_credits": lower,
            "upper_credits": upper, "total_mapped": lower + upper,
        }

    def fn_render_kr20(tid, d, u):
        if not isinstance(d, dict) or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        if u.parse_date(d.get("as_of")) is None:
            return u.inv(tid, "bad_record")
        header = ("student", "q1", "q2", "q3", "q4")
        matrix = []
        if "items_csv" in d:
            text = d.get("items_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_record")
            rows = u.parse_csv(text, header, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_record")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_record")
                if u.str_id(r[0]) is None:
                    return u.inv(tid, "bad_record")
                vals = []
                for cell in r[1:]:
                    v = u.csv_int(cell, 0, 9)
                    if v is None:
                        return u.inv(tid, "bad_record")
                    vals.append(v)
                matrix.append(vals)
        elif "items" in d:
            items = d.get("items")
            if not isinstance(items, (list, tuple)) or not items or len(items) > 50:
                return u.inv(tid, "bad_record")
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_record")
                vals = []
                for j in range(1, 5):
                    v = u.int_in(it.get("q" + str(j)), 0, 9)
                    if v is None:
                        return u.inv(tid, "bad_record")
                    vals.append(v)
                matrix.append(vals)
        else:
            return u.need(tid, ["items_csv"])
        n = len(matrix)
        if n < 2:
            return u.inv(tid, "bad_record")
        k = 4
        sums = [0] * k
        sumsq = [0] * k
        totals = []
        binary = True
        for row in matrix:
            tsum = 0
            for j in range(k):
                v = row[j]
                sums[j] += v
                sumsq[j] += v * v
                tsum += v
                if v != 0 and v != 1:
                    binary = False
            totals.append(tsum)
        a_num = 0
        c_num = 0
        for j in range(k):
            sx = sums[j]
            a_num += n * sumsq[j] - sx * sx
            c_num += sx * (n - sx)
        sum_t = sum(totals)
        sum_t2 = sum(t * t for t in totals)
        b_num = n * sum_t2 - sum_t * sum_t
        if b_num <= 0:
            return u.inv(tid, "bad_record")
        alpha_e6 = u.div_he(k * (b_num - a_num) * 1000000, (k - 1) * b_num)
        kr_e6 = u.div_he(k * (b_num - c_num) * 1000000, (k - 1) * b_num)
        return {
            "task_id": tid, "status": "valid", "students": n, "items": k,
            "binary": binary, "alpha_e6": alpha_e6, "kr20_e6": kr_e6,
            "item_var_sum_num": a_num, "total_var_num": b_num,
        }

    def fn_render_late(tid, d, u):
        if not isinstance(d, dict) or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        if u.parse_date(d.get("as_of")) is None:
            return u.inv(tid, "bad_record")
        if d.get("decay_bp") is None:
            return u.need(tid, ["decay_bp"])
        decay = u.int_in(d.get("decay_bp"), 0, 10000)
        if decay is None:
            return u.inv(tid, "bad_record")
        header = ("student", "score", "bank_hours", "late_hours")
        recs = []
        if "items_csv" in d:
            text = d.get("items_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_record")
            rows = u.parse_csv(text, header, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_record")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_record")
                if u.str_id(r[0]) is None:
                    return u.inv(tid, "bad_record")
                sc = u.csv_int(r[1], 0, 100)
                bh = u.csv_int(r[2], 0, 240)
                lh = u.csv_int(r[3], 0, 2000)
                if sc is None or bh is None or lh is None:
                    return u.inv(tid, "bad_record")
                recs.append((sc, bh, lh))
        elif "items" in d:
            items = d.get("items")
            if not isinstance(items, (list, tuple)) or not items or len(items) > 50:
                return u.inv(tid, "bad_record")
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_record")
                if u.str_id(it.get("student")) is None:
                    return u.inv(tid, "bad_record")
                sc = u.int_in(it.get("score"), 0, 100)
                bh = u.int_in(it.get("bank_hours"), 0, 240)
                lh = u.int_in(it.get("late_hours"), 0, 2000)
                if sc is None or bh is None or lh is None:
                    return u.inv(tid, "bad_record")
                recs.append((sc, bh, lh))
        else:
            return u.need(tid, ["items_csv"])
        adjusted = []
        penalized = 0
        for sc, bh, lh in recs:
            excess = lh - bh
            if excess <= 0:
                adj = sc
            else:
                days = (excess + 23) // 24
                penalty = u.div_he(sc * decay * days, 10000)
                adj = sc - penalty
                if adj < 0:
                    adj = 0
                if penalty > 0:
                    penalized += 1
            adjusted.append(adj)
        return {
            "task_id": tid, "status": "valid", "count": len(adjusted),
            "penalized": penalized, "adjusted_total": sum(adjusted),
            "adjusted_scores": adjusted,
        }

    RENDER_FNS = {T1: fn_render_irb, T2: fn_render_isbn, T3: fn_render_jst, T4: fn_render_kr20, T5: fn_render_late}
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
