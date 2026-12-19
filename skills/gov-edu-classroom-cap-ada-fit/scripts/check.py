#!/usr/bin/env python3
"""Clean-room independent verifier for gov-edu-classroom-cap-ada-fit."""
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
    def check_classroom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        missing = [f for f in ("sections", "rooms") if f not in d]
        if missing:
            return u.need(tid, missing)
        sec_in, room_in = d.get("sections"), d.get("rooms")
        if type(sec_in) is not list or type(room_in) is not list or not sec_in or not room_in:
            return u.inv(tid, "invalid_input")
        secs, seen_s = [], set()
        for item in sec_in:
            if type(item) is not dict:
                return u.inv(tid, "invalid_input")
            sid = u.str_id(item.get("id"), 80)
            s = u.int_in(item.get("s"), 1, 1440)
            e = u.int_in(item.get("e"), 1, 1440)
            n = u.int_in(item.get("n"), 1, 100000)
            if sid is None or s is None or e is None or n is None or s >= e or sid in seen_s:
                return u.inv(tid, "invalid_input")
            flags = []
            for k in ("ada", "av", "lab"):
                v = item.get(k)
                if type(v) is not bool:
                    return u.inv(tid, "invalid_input")
                flags.append(v)
            seen_s.add(sid)
            secs.append((sid, s, e, n, flags[0], flags[1], flags[2]))
        rooms, seen_r = [], set()
        for item in room_in:
            if type(item) is not dict:
                return u.inv(tid, "invalid_input")
            rid = u.str_id(item.get("id"), 80)
            cap = u.int_in(item.get("cap"), 1, 100000)
            if rid is None or cap is None or rid in seen_r:
                return u.inv(tid, "invalid_input")
            flags = []
            for k in ("ada", "av", "lab"):
                v = item.get(k)
                if type(v) is not bool:
                    return u.inv(tid, "invalid_input")
                flags.append(v)
            seen_r.add(rid)
            rooms.append((rid, cap, flags[0], flags[1], flags[2]))
        secs.sort(key=lambda z: z[0])
        rooms.sort(key=lambda z: z[0])
        taken = {r[0]: [] for r in rooms}
        result = []

        def place(i):
            if i == len(secs):
                return True
            sid, s, e, n, ada, av, lab = secs[i]
            for r in rooms:
                rid, cap, rada, rav, rlab = r
                if cap < n or (ada and not rada) or (av and not rav) or (lab and not rlab):
                    continue
                bad = False
                for os, oe in taken[rid]:
                    if s < oe and os < e:
                        bad = True
                        break
                if bad:
                    continue
                taken[rid].append((s, e))
                result.append({"section": sid, "room": rid})
                if place(i + 1):
                    return True
                result.pop()
                taken[rid].pop()
            return False

        if not place(0):
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "assignments": result,
                "rooms_used": len({p["room"] for p in result}),
                "checked_fields": ["sections", "rooms"]}

    def check_commencement(tid, d, u):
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
        for i in range(1, len(names)):
            if names[i - 1] >= names[i]:
                return u.inv(tid, "invalid_input")
        manifest = []
        for i, (name, cleared, res, ph) in enumerate(rows):
            if cleared is not True:
                return u.inv(tid, "invalid_input")
            if res >= 60:
                cord = "summa"
            elif res >= 45:
                cord = "magna"
            elif res >= 30:
                cord = "cum"
            else:
                cord = "none"
            manifest.append({"seat": i + 1, "name": name, "phonetic": ph, "cord": cord})
        return {"task_id": tid, "status": "valid", "manifest": manifest,
                "cord_scale": ["none", "cum", "magna", "summa"],
                "checked_fields": ["name", "cleared", "residency", "phonetic"]}

    def check_dag(tid, d, u):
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
        edges, nodes = set(), set()
        for a, b in pairs:
            edges.add((a, b))
            nodes.add(a)
            nodes.add(b)
        adj = {}
        indeg = {}
        for v in sorted(nodes):
            adj[v] = []
            indeg[v] = 0
        for a, b in sorted(edges):
            adj[a].append(b)
            indeg[b] += 1
        roots = sorted(v for v in nodes if indeg[v] == 0)
        queue = list(roots)
        order = []
        work = dict(indeg)
        while queue:
            cur = queue.pop(0)
            order.append(cur)
            for nxt in adj[cur]:
                work[nxt] -= 1
                if work[nxt] == 0:
                    queue.append(nxt)
                    queue.sort()
        if len(order) != len(nodes):
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "roots": roots, "order": order,
                "checked_fields": ["edges", "edges_csv"]}

    def check_abstract(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("abstract", "max_words", "max_chars", "labels", "blind_terms")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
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
        if len(labs) == 0:
            return u.inv(tid, "invalid_input")
        for lab in labs:
            if (lab + ":") not in text:
                return u.inv(tid, "invalid_input")
        words = len(text.split())
        chars = len(text)
        if words > mw or chars > mc:
            return u.inv(tid, "invalid_input")
        low = text.lower()
        for t in tms:
            if len(t) > 0 and t in low:
                return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "words": words, "chars": chars,
                "section_count": len(labs), "leaks": 0, "checked_fields": list(req)}

    def check_consortium(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("host_verified", "host_charges", "home_charges", "aid")
        missing = [f for f in req if f not in d]
        if missing:
            return u.need(tid, missing)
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
        tr = u.div_he(aid * hc, tot)
        return {"task_id": tid, "status": "valid", "adjusted_coa": tot,
                "transfer_cents": tr, "refund_cents": aid - tr,
                "checked_fields": list(req)}

    CHECK_FNS = {
        "gov-edu-classroom-cap-ada-fit": check_classroom,
        "gov-edu-commencement-honors-roll": check_commencement,
        "gov-edu-concept-graph-dag-check": check_dag,
        "gov-edu-conf-abstract-blind-lint": check_abstract,
        "gov-edu-consortium-aid-disburse": check_consortium,
    }
    return CHECK_FNS


def _init_b1():
    def chk_edu_defense(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in ("committee_size", "external_members", "announcement_date", "defense_date", "schedule_conflicts"):
            if k not in d or d[k] is None or d[k] == "":
                return u.need(tid, [k for k in ("committee_size", "external_members", "announcement_date", "defense_date", "schedule_conflicts") if k not in d or d[k] is None or d[k] == ""])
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

    def chk_edu_refund(tid, d, u):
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
        dates = [ts + timedelta(days=x) for x in (r100, r75, r50, r25, pf, wd)]
        labels = (("100", "100% refund cutoff"), ("75", "75% refund cutoff"), ("50", "50% refund cutoff"), ("25", "25% refund cutoff"), ("PF", "Pass/Fail election deadline"), ("W", "W withdrawal deadline"))
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//BlitzFactory//EDU//EN", "CALSCALE:GREGORIAN"]
        for (code, summary), dt in zip(labels, dates):
            lines += ["BEGIN:VEVENT", "UID:" + tid + "-" + code + "@blitz", "DTSTAMP:20260101T000000Z", "DTSTART;VALUE=DATE:" + dt.isoformat().replace("-", ""), "SUMMARY:" + summary, "END:VEVENT"]
        lines.append("END:VCALENDAR")
        return {"task_id": tid, "status": "valid", "refund_100_date": dates[0].isoformat(), "refund_75_date": dates[1].isoformat(), "refund_50_date": dates[2].isoformat(), "refund_25_date": dates[3].isoformat(), "pass_fail_date": dates[4].isoformat(), "withdraw_date": dates[5].isoformat(), "ics": "\r\n".join(lines) + "\r\n"}

    def chk_edu_dual(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        specs = (
            ("hs_credits", 0, 60),
            ("college_credits", 0, 60),
            ("max_combined", 1, 120),
            ("gpa_hundredths", 0, 400),
            ("parent_signoff", 0, 1),
            ("principal_signoff", 0, 1),
        )
        absent = [k for k, _, _ in specs if d.get(k) is None or d.get(k) == ""]
        if absent:
            return u.need(tid, absent)
        v = {}
        for k, lo, hi in specs:
            num = u.int_in(d.get(k), lo, hi)
            if num is None:
                return u.inv(tid, "bad_value")
            v[k] = num
        total_cr = v["hs_credits"] + v["college_credits"]
        if total_cr > v["max_combined"]:
            return u.inv(tid, "load_exceeded")
        if v["gpa_hundredths"] < 300:
            return u.inv(tid, "gpa_low")
        if not (v["parent_signoff"] == 1 and v["principal_signoff"] == 1):
            return u.inv(tid, "signoff_missing")
        whole, frac = divmod(v["gpa_hundredths"], 100)
        return {
            "task_id": tid,
            "status": "valid",
            "combined_credits": total_cr,
            "max_combined": v["max_combined"],
            "gpa_hundredths": v["gpa_hundredths"],
            "gpa": f"{whole}.{frac:02d}",
            "approval": "approved",
        }

    def chk_edu_ects(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        absent = [k for k in ("ratio_num", "ratio_den") if d.get(k) is None or d.get(k) == ""]
        json_src = d.get("courses")
        csv_src = d.get("courses_csv")
        use_json = json_src is not None and json_src != ""
        use_csv = csv_src is not None and csv_src != ""
        if not use_json and not use_csv:
            absent.append("courses")
        if absent:
            return u.need(tid, absent)
        num_r = u.int_in(d.get("ratio_num"), 1, 20)
        den_r = u.int_in(d.get("ratio_den"), 1, 20)
        if num_r is None or den_r is None:
            return u.inv(tid, "bad_ratio")
        pairs = []
        if use_json:
            if not isinstance(json_src, list) or not (1 <= len(json_src) <= 50):
                return u.inv(tid, "bad_rows")
            for obj in json_src:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_rows")
                ec = u.int_in(obj.get("ects"), 1, 120)
                gp = u.int_in(obj.get("grade_points"), 0, 400)
                if ec is None or gp is None:
                    return u.inv(tid, "bad_rows")
                pairs.append((ec, gp))
        else:
            if not isinstance(csv_src, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(csv_src, ("ects", "grade_points"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if not (1 <= len(parsed) <= 50):
                return u.inv(tid, "bad_rows")
            for rec in parsed:
                if not isinstance(rec, (list, tuple)) or len(rec) != 2:
                    return u.inv(tid, "bad_rows")
                ec = u.csv_int(rec[0], 1, 120)
                gp = u.csv_int(rec[1], 0, 400)
                if ec is None or gp is None:
                    return u.inv(tid, "bad_rows")
                pairs.append((ec, gp))
        us_list = [u.div_he(ec * num_r, den_r) for ec, _ in pairs]
        sum_us = sum(us_list)
        if sum_us <= 0:
            return u.inv(tid, "bad_rows")
        sum_ects = sum(ec for ec, _ in pairs)
        weighted_pts = sum(pairs[i][1] * us_list[i] for i in range(len(pairs)))
        gpa_h = u.div_he(weighted_pts, sum_us)
        whole, frac = divmod(gpa_h, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "total_ects": sum_ects,
            "total_us_credits": sum_us,
            "course_count": len(pairs),
            "gpa_hundredths": gpa_h,
            "gpa": f"{whole}.{frac:02d}",
            "audit": "mapped",
        }

    def chk_edu_par(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        absent = []
        if d.get("period") is None or d.get("period") == "":
            absent.append("period")
        json_src = d.get("efforts")
        csv_src = d.get("efforts_csv")
        use_json = json_src is not None and json_src != ""
        use_csv = csv_src is not None and csv_src != ""
        if not use_json and not use_csv:
            absent.append("efforts")
        if absent:
            return u.need(tid, absent)
        term = u.str_id(d.get("period"), cap=40)
        if term is None:
            return u.inv(tid, "bad_value")
        by_person = {}
        if use_json:
            if not isinstance(json_src, list) or not (1 <= len(json_src) <= 50):
                return u.inv(tid, "bad_rows")
            for obj in json_src:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_rows")
                who = u.str_id(obj.get("person"), cap=40)
                fed = u.int_in(obj.get("federal"), 0, 10000)
                tch = u.int_in(obj.get("teaching"), 0, 10000)
                csh = u.int_in(obj.get("cost_share"), 0, 10000)
                if None in (who, fed, tch, csh):
                    return u.inv(tid, "bad_rows")
                by_person[who] = by_person.get(who, 0) + fed + tch + csh
        else:
            if not isinstance(csv_src, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(csv_src, ("person", "federal", "teaching", "cost_share"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if not (1 <= len(parsed) <= 50):
                return u.inv(tid, "bad_rows")
            for rec in parsed:
                if not isinstance(rec, (list, tuple)) or len(rec) != 4:
                    return u.inv(tid, "bad_rows")
                who = u.str_id(rec[0], cap=40)
                fed = u.csv_int(rec[1], 0, 10000)
                tch = u.csv_int(rec[2], 0, 10000)
                csh = u.csv_int(rec[3], 0, 10000)
                if None in (who, fed, tch, csh):
                    return u.inv(tid, "bad_rows")
                by_person[who] = by_person.get(who, 0) + fed + tch + csh
        if any(total != 10000 for total in by_person.values()):
            return u.inv(tid, "fte_not_100")
        headcount = len(by_person)
        return {
            "task_id": tid,
            "status": "valid",
            "period": term,
            "people": headcount,
            "total_fte_hundredths": 10000 * headcount,
            "audit": "balanced",
        }

    CHECK_FNS = {
        "gov-edu-dissertation-defense-chk": chk_edu_defense,
        "gov-edu-drop-add-refund-ics": chk_edu_refund,
        "gov-edu-dual-enroll-load-cap": chk_edu_dual,
        "gov-edu-ects-us-credit-convert": chk_edu_ects,
        "gov-edu-effort-par-100pct-audit": chk_edu_par,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_travel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need = []
        for k in ("country", "departure_date", "screen_date", "screen_hits"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                need.append(k)
        if need:
            return u.need(tid, need)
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

    def fn_check_extra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need = []
        for k in ("base_pct", "max_pct", "bonus_cap"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                need.append(k)
        has_data = False
        if "items_csv" in d and d["items_csv"] is not None and d["items_csv"] != "":
            has_data = True
        if "items" in d and d["items"] is not None and d["items"] != "":
            has_data = True
        if not has_data:
            need.append("items_csv")
        if need:
            return u.need(tid, need)
        base = u.int_in(d.get("base_pct"), 0, 100)
        maxp = u.int_in(d.get("max_pct"), 0, 100)
        cap = u.int_in(d.get("bonus_cap"), 0, 100)
        if base is None or maxp is None or cap is None or base > maxp:
            return u.inv(tid, "invalid_input")
        total = 0
        if "items_csv" in d and d["items_csv"] is not None and d["items_csv"] != "":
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

    def fn_check_faculty(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need = []
        for k in ("contract_credits", "rate_cents"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                need.append(k)
        has_data = False
        if "roster_csv" in d and d["roster_csv"] is not None and d["roster_csv"] != "":
            has_data = True
        if "roster" in d and d["roster"] is not None and d["roster"] != "":
            has_data = True
        if not has_data:
            need.append("roster_csv")
        if need:
            return u.need(tid, need)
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

    def fn_check_fafsa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need_fields = []
        for k in ("coa_cents", "sai_cents", "efa_cents"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                need_fields.append(k)
        if need_fields:
            return u.need(tid, need_fields)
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

    def fn_check_fcoi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need = []
        for k in ("disclosure_date", "draw_date", "has_management_plan"):
            if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == ""):
                need.append(k)
        has_data = False
        if "interests_csv" in d and d["interests_csv"] is not None and d["interests_csv"] != "":
            has_data = True
        if "interests" in d and d["interests"] is not None and d["interests"] != "":
            has_data = True
        if not has_data:
            need.append("interests_csv")
        if need:
            return u.need(tid, need)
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

    CHECK_FNS = {
        "gov-edu-export-control-travel-log": fn_check_travel,
        "gov-edu-extra-credit-cap-audit": fn_check_extra,
        "gov-edu-faculty-load-overload-pay": fn_check_faculty,
        "gov-edu-fafsa-sai-coa-need-math": fn_check_fafsa,
        "gov-edu-fcoi-5k-disclosure-audit": fn_check_fcoi,
    }
    return CHECK_FNS


def _init_b3():
    T1 = "gov-edu-irb-continuing-review-ics"

    T2 = "gov-edu-isbn13-oer-booklist-qa"

    T3 = "gov-edu-jst-ace-military-credit"

    T4 = "gov-edu-kr20-cronbach-alpha"

    T5 = "gov-edu-late-grace-bank-penalty"

    def fn_check_irb(tid, d, u):
        import datetime
        if not isinstance(d, dict) or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        when = u.parse_date(d.get("as_of"))
        if when is None:
            return u.inv(tid, "bad_record")
        cols = ("id", "cat", "approved", "citi")
        records = []
        if "items_csv" in d:
            csv_text = d.get("items_csv")
            if not isinstance(csv_text, str):
                return u.inv(tid, "bad_record")
            table = u.parse_csv(csv_text, cols, max_rows=20)
            if table is None:
                return u.inv(tid, "bad_record")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_record")
                records.append({"id": row[0], "cat": row[1], "approved": row[2], "citi": row[3]})
        elif "items" in d:
            seq = d.get("items")
            if not isinstance(seq, (list, tuple)) or not seq or len(seq) > 20:
                return u.inv(tid, "bad_record")
            for obj in seq:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_record")
                records.append(obj)
        else:
            return u.need(tid, ["items_csv"])
        ids = set()
        mapper = {"46.104": "exempt", "46.110": "expedited", "46.111": "full"}
        tally = {"exempt": 0, "expedited": 0, "full": 0}
        rem60 = 0
        rem30 = 0
        ordinals = []
        for rec in records:
            rid = u.str_id(rec.get("id"))
            if rid is None or rid in ids:
                return u.inv(tid, "bad_record")
            ids.add(rid)
            code = rec.get("cat")
            if not isinstance(code, str) or code not in mapper:
                return u.inv(tid, "bad_record")
            appr = u.parse_date(rec.get("approved"))
            train = u.parse_date(rec.get("citi"))
            if appr is None or train is None or train < appr:
                return u.inv(tid, "bad_record")
            exp = appr + datetime.timedelta(days=365)
            tally[mapper[code]] += 1
            delta = (exp - when).days
            if delta <= 30:
                rem30 += 1
                ordinals.append(exp.toordinal() - 30)
            elif delta <= 60:
                rem60 += 1
                ordinals.append(exp.toordinal() - 60)
            else:
                ordinals.append(exp.toordinal())
        return {
            "task_id": tid, "status": "valid", "count": len(records),
            "exempt": tally["exempt"], "expedited": tally["expedited"],
            "full": tally["full"], "reminder_60d": rem60, "reminder_30d": rem30,
            "ics_days": ordinals,
        }

    def fn_check_isbn(tid, d, u):
        if not isinstance(d, dict) or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        if u.parse_date(d.get("as_of")) is None:
            return u.inv(tid, "bad_record")
        cols = ("isbn", "author", "edition", "oer", "price_cents")
        rows_out = []
        if "items_csv" in d:
            csv_text = d.get("items_csv")
            if not isinstance(csv_text, str):
                return u.inv(tid, "bad_record")
            table = u.parse_csv(csv_text, cols, max_rows=20)
            if table is None:
                return u.inv(tid, "bad_record")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_record")
                is_oer = u.csv_bool(row[3])
                cents = u.csv_int(row[4], 0, 1000000)
                if is_oer is None or cents is None:
                    return u.inv(tid, "bad_record")
                rows_out.append((row[0], row[1], row[2], is_oer, cents))
        elif "items" in d:
            seq = d.get("items")
            if not isinstance(seq, (list, tuple)) or not seq or len(seq) > 20:
                return u.inv(tid, "bad_record")
            for obj in seq:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_record")
                code = obj.get("isbn")
                writer = obj.get("author")
                ed = obj.get("edition")
                is_oer = obj.get("oer")
                cents = u.int_in(obj.get("price_cents"), 0, 1000000)
                if not isinstance(code, str) or type(is_oer) is not bool or cents is None:
                    return u.inv(tid, "bad_record")
                if writer is None:
                    writer = ""
                elif not isinstance(writer, str):
                    return u.inv(tid, "bad_record")
                if ed is None:
                    ed = ""
                elif not isinstance(ed, str):
                    return u.inv(tid, "bad_record")
                rows_out.append((code, writer, ed, is_oer, cents))
        else:
            return u.need(tid, ["items_csv"])
        no_author = 0
        no_edition = 0
        oer_at_zero = 0
        for code, writer, ed, is_oer, cents in rows_out:
            if len(code) != 13 or any(ch < "0" or ch > "9" for ch in code):
                return u.inv(tid, "bad_record")
            acc = 0
            for pos, ch in enumerate(code[:12]):
                val = ord(ch) - 48
                acc += val if pos % 2 == 0 else 3 * val
            check = (10 - (acc % 10)) % 10
            if ord(code[12]) - 48 != check:
                return u.inv(tid, "bad_record")
            if writer.strip() == "":
                no_author += 1
            if ed.strip() == "":
                no_edition += 1
            if is_oer != (cents == 0):
                return u.inv(tid, "bad_record")
            if is_oer:
                oer_at_zero += 1
        return {
            "task_id": tid, "status": "valid", "books": len(rows_out),
            "valid_isbn": len(rows_out), "missing_author": no_author,
            "missing_edition": no_edition, "oer_zero_price": oer_at_zero,
        }

    def fn_check_jst(tid, d, u):
        if not isinstance(d, dict) or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        if u.parse_date(d.get("as_of")) is None:
            return u.inv(tid, "bad_record")
        seq = d.get("items")
        if seq is None:
            return u.need(tid, ["items"])
        if not isinstance(seq, (list, tuple)) or not seq or len(seq) > 50:
            return u.inv(tid, "bad_record")
        ids = set()
        dups = 0
        lower = 0
        upper = 0
        for obj in seq:
            if not isinstance(obj, dict):
                return u.inv(tid, "bad_record")
            code = u.str_id(obj.get("code"))
            if code is None:
                return u.inv(tid, "bad_record")
            level = obj.get("level")
            if not isinstance(level, str) or level not in ("L", "U"):
                return u.inv(tid, "bad_record")
            ncred = u.int_in(obj.get("credits"), 0, 24)
            if ncred is None:
                return u.inv(tid, "bad_record")
            tech = obj.get("tech")
            if type(tech) is not bool:
                return u.inv(tid, "bad_record")
            if code in ids:
                dups += 1
                continue
            ids.add(code)
            if tech:
                if level == "L":
                    lower += ncred
                else:
                    upper += ncred
        return {
            "task_id": tid, "status": "valid", "courses": len(seq),
            "unique": len(ids), "duplicates": dups, "lower_credits": lower,
            "upper_credits": upper, "total_mapped": lower + upper,
        }

    def fn_check_kr20(tid, d, u):
        if not isinstance(d, dict) or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        if u.parse_date(d.get("as_of")) is None:
            return u.inv(tid, "bad_record")
        cols = ("student", "q1", "q2", "q3", "q4")
        grid = []
        if "items_csv" in d:
            csv_text = d.get("items_csv")
            if not isinstance(csv_text, str):
                return u.inv(tid, "bad_record")
            table = u.parse_csv(csv_text, cols, max_rows=50)
            if table is None:
                return u.inv(tid, "bad_record")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_record")
                if u.str_id(row[0]) is None:
                    return u.inv(tid, "bad_record")
                vals = []
                for cell in row[1:]:
                    val = u.csv_int(cell, 0, 9)
                    if val is None:
                        return u.inv(tid, "bad_record")
                    vals.append(val)
                grid.append(vals)
        elif "items" in d:
            seq = d.get("items")
            if not isinstance(seq, (list, tuple)) or not seq or len(seq) > 50:
                return u.inv(tid, "bad_record")
            for obj in seq:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_record")
                vals = []
                for col in range(1, 5):
                    val = u.int_in(obj.get("q" + str(col)), 0, 9)
                    if val is None:
                        return u.inv(tid, "bad_record")
                    vals.append(val)
                grid.append(vals)
        else:
            return u.need(tid, ["items_csv"])
        n = len(grid)
        if n < 2:
            return u.inv(tid, "bad_record")
        k = 4
        col_sum = [0] * k
        col_sq = [0] * k
        row_totals = []
        is_binary = True
        for row in grid:
            rt = 0
            for j in range(k):
                val = row[j]
                col_sum[j] += val
                col_sq[j] += val * val
                rt += val
                if val != 0 and val != 1:
                    is_binary = False
            row_totals.append(rt)
        item_num = 0
        p_num = 0
        for j in range(k):
            s = col_sum[j]
            item_num += n * col_sq[j] - s * s
            p_num += s * (n - s)
        st = sum(row_totals)
        st2 = sum(x * x for x in row_totals)
        total_num = n * st2 - st * st
        if total_num <= 0:
            return u.inv(tid, "bad_record")
        alpha_scaled = u.div_he(k * (total_num - item_num) * 1000000, (k - 1) * total_num)
        kr_scaled = u.div_he(k * (total_num - p_num) * 1000000, (k - 1) * total_num)
        return {
            "task_id": tid, "status": "valid", "students": n, "items": k,
            "binary": is_binary, "alpha_e6": alpha_scaled, "kr20_e6": kr_scaled,
            "item_var_sum_num": item_num, "total_var_num": total_num,
        }

    def fn_check_late(tid, d, u):
        if not isinstance(d, dict) or d.get("as_of") is None:
            return u.need(tid, ["as_of"])
        if u.parse_date(d.get("as_of")) is None:
            return u.inv(tid, "bad_record")
        if d.get("decay_bp") is None:
            return u.need(tid, ["decay_bp"])
        decay = u.int_in(d.get("decay_bp"), 0, 10000)
        if decay is None:
            return u.inv(tid, "bad_record")
        cols = ("student", "score", "bank_hours", "late_hours")
        rows_out = []
        if "items_csv" in d:
            csv_text = d.get("items_csv")
            if not isinstance(csv_text, str):
                return u.inv(tid, "bad_record")
            table = u.parse_csv(csv_text, cols, max_rows=50)
            if table is None:
                return u.inv(tid, "bad_record")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_record")
                if u.str_id(row[0]) is None:
                    return u.inv(tid, "bad_record")
                sc = u.csv_int(row[1], 0, 100)
                bank = u.csv_int(row[2], 0, 240)
                late = u.csv_int(row[3], 0, 2000)
                if sc is None or bank is None or late is None:
                    return u.inv(tid, "bad_record")
                rows_out.append((sc, bank, late))
        elif "items" in d:
            seq = d.get("items")
            if not isinstance(seq, (list, tuple)) or not seq or len(seq) > 50:
                return u.inv(tid, "bad_record")
            for obj in seq:
                if not isinstance(obj, dict):
                    return u.inv(tid, "bad_record")
                if u.str_id(obj.get("student")) is None:
                    return u.inv(tid, "bad_record")
                sc = u.int_in(obj.get("score"), 0, 100)
                bank = u.int_in(obj.get("bank_hours"), 0, 240)
                late = u.int_in(obj.get("late_hours"), 0, 2000)
                if sc is None or bank is None or late is None:
                    return u.inv(tid, "bad_record")
                rows_out.append((sc, bank, late))
        else:
            return u.need(tid, ["items_csv"])
        answers = []
        hit = 0
        for sc, bank, late in rows_out:
            over = late - bank
            if over <= 0:
                final = sc
            else:
                days = (over + 23) // 24
                cut = u.div_he(sc * decay * days, 10000)
                final = sc - cut
                if final < 0:
                    final = 0
                if cut > 0:
                    hit += 1
            answers.append(final)
        return {
            "task_id": tid, "status": "valid", "count": len(answers),
            "penalized": hit, "adjusted_total": sum(answers),
            "adjusted_scores": answers,
        }

    CHECK_FNS = {T1: fn_check_irb, T2: fn_check_isbn, T3: fn_check_jst, T4: fn_check_kr20, T5: fn_check_late}
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Course section requests + building room inventory to conflict-free room grid": "gov-edu-classroom-cap-ada-fit",
  "Graduating senior audit CSV to diploma name, Latin-honors cord & seat manifest": "gov-edu-commencement-honors-roll",
  "Study-guide concept dependency CSV to cycle-free topological study order JSON": "gov-edu-concept-graph-dag-check",
  "Conference abstract draft + submission rules to word/char cap & blind-leak QA": "gov-edu-conf-abstract-blind-lint",
  "Study-abroad consortium budget + home/host bills to financial-aid disbursement": "gov-edu-consortium-aid-disburse",
  "PhD/MS defense form, committee roster & notice date to grad-school clearance": "gov-edu-dissertation-defense-chk",
  "Academic term census & tuition-refund schedule (100/75/50/25%) to deadline .ics": "gov-edu-drop-add-refund-ics",
  "High-school + dual-enrollment college schedule to state max combined load audit": "gov-edu-dual-enroll-load-cap",
  "Study-abroad European ECTS transcript CSV to US semester-hour & grade mapping": "gov-edu-ects-us-credit-convert",
  "Faculty/staff Personnel Activity Report (PAR) CSV to 100% FTE & cost-share audit": "gov-edu-effort-par-100pct-audit",
  "Research international travel & foreign-collaborator log to EAR/ITAR screening": "gov-edu-export-control-travel-log",
  "Raw LMS scores + bonus items CSV to capped extra-credit ceiling reconciliation": "gov-edu-extra-credit-cap-audit",
  "Faculty teaching roster CSV (credits, enrollment, releases) to overload stipend": "gov-edu-faculty-load-overload-pay",
  "FAFSA SAI, Cost of Attendance (COA) & outside aid to federal financial need": "gov-edu-fafsa-sai-coa-need-math",
  "Investigator Significant Financial Interest (SFI) CSV to PHS $5k FCOI gate": "gov-edu-fcoi-5k-disclosure-audit",
  "IRB approved-protocol registry CSV to exempt/expedited/full category & expiry .ics": "gov-edu-irb-continuing-review-ics",
  "Department textbook adoption CSV to ISBN-13 check-digit & HEOA OER price audit": "gov-edu-isbn13-oer-booklist-qa",
  "Joint Services Transcript (JST) ACE recommendations to degree credit mapping": "gov-edu-jst-ace-military-credit",
  "Dichotomous/polytomous exam response matrix CSV to KR-20 & Cronbach alpha": "gov-edu-kr20-cronbach-alpha",
  "Assignment submission timestamps + slip-day bank policy to adjusted grade CSV": "gov-edu-late-grace-bank-penalty"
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
    lines = raw_text.rstrip("\r\n").split("\n")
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
                return ["FIX: unknown workflow slug. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow slug; match the opening Subject/Ticket/Memo/Work Request title line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or renamed bullet key, or wrong JSON type.{cnt_hint} Copy ONLY the exact bullet keys from the memo; never invent keys from the title."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY bullet from the memo verbatim."]
        return [f"FIX: extracted payload disagrees with the memo bullets.{cnt_hint} Copy every bullet key and value verbatim without inventing, dropping, renaming, or reformatting."]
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
