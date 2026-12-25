#!/usr/bin/env python3
"""Deterministic renderer for cx-partner-app-cert-gate."""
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

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50, min_rows: int = 1) -> list[list[str]] | None:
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
    if len(rows) < 1 + min_rows or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "cx-partner-app-cert-gate": "cx-partner-app-cert-gate",
  "cx-paywall-role-gate-matrix": "cx-paywall-role-gate-matrix",
  "cx-persona-survey-grounded": "cx-persona-survey-grounded",
  "cx-platform-parity-gap-audit": "cx-platform-parity-gap-audit",
  "cx-pm-weekly-digest-format": "cx-pm-weekly-digest-format",
  "experiment-srm-check": "experiment-srm-check",
  "feature-request-arr-tally": "feature-request-arr-tally",
  "interview-quote-matrix": "interview-quote-matrix",
  "northstar-metric-tree": "northstar-metric-tree",
  "prd-acceptance-criteria": "prd-acceptance-criteria"
}
REQ_FIELDS = {
  "cx-partner-app-cert-gate": [
    "app_id",
    "scopes",
    "callback_urls",
    "webhook_url",
    "uninstall_url",
    "tests_total",
    "tests_passed"
  ],
  "cx-paywall-role-gate-matrix": [
    "suite_id",
    "cases"
  ],
  "cx-persona-survey-grounded": [
    "cards",
    "respondents_csv"
  ],
  "cx-platform-parity-gap-audit": [
    "audit_id",
    "features"
  ],
  "cx-pm-weekly-digest-format": [
    "squad",
    "shipped",
    "inflight",
    "blocked",
    "metrics"
  ],
  "experiment-srm-check": [
    "control",
    "treatment",
    "expected_control_pct"
  ],
  "feature-request-arr-tally": [
    "arr"
  ],
  "interview-quote-matrix": [
    "study"
  ],
  "northstar-metric-tree": [
    "period",
    "tolerance_cents"
  ],
  "prd-acceptance-criteria": [
    "feature",
    "prd"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-partner-app-cert-gate": [
    "app_id",
    "callback_urls",
    "scopes",
    "tests_passed",
    "tests_total",
    "uninstall_url",
    "webhook_url"
  ],
  "cx-paywall-role-gate-matrix": [
    "cases",
    "suite_id"
  ],
  "cx-persona-survey-grounded": [
    "cards",
    "respondents",
    "respondents_csv"
  ],
  "cx-platform-parity-gap-audit": [
    "audit_id",
    "features"
  ],
  "cx-pm-weekly-digest-format": [
    "blocked",
    "inflight",
    "metrics",
    "shipped",
    "squad"
  ],
  "experiment-srm-check": [
    "control",
    "expected_control_pct",
    "treatment"
  ],
  "feature-request-arr-tally": [
    "arr",
    "feedback",
    "feedback_csv"
  ],
  "interview-quote-matrix": [
    "interviews",
    "interviews_csv",
    "study"
  ],
  "northstar-metric-tree": [
    "drivers",
    "drivers_csv",
    "period",
    "tolerance_cents"
  ],
  "prd-acceptance-criteria": [
    "feature",
    "prd",
    "ticket"
  ]
}.items()}
CSV_MODES = {
  "cx-persona-survey-grounded": [
    "respondents",
    "respondents_csv"
  ],
  "feature-request-arr-tally": [
    "feedback",
    "feedback_csv"
  ],
  "interview-quote-matrix": [
    "interviews",
    "interviews_csv"
  ],
  "northstar-metric-tree": [
    "drivers",
    "drivers_csv"
  ]
}
CSV_MISSING = {
  "cx-persona-survey-grounded": [
    "respondents_csv"
  ],
  "feature-request-arr-tally": [
    "feedback",
    "feedback_csv"
  ],
  "interview-quote-matrix": [
    "interviews",
    "interviews_csv"
  ],
  "northstar-metric-tree": [
    "drivers",
    "drivers_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
        has_j = jf in payload and payload[jf] is not None
        has_c = cf in payload and payload[cf] is not None
        if not has_j and not has_c:
            miss.extend(CSV_MISSING[tid])
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():

    def fn_render_app(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        app = u.str_id(d.get("app_id"), 80)
        if app is None:
            return u.inv(tid, "bad_id")
        scopes = d.get("scopes")
        allowed = ("read:profile", "read:issues", "write:issues", "read:metrics")
        if type(scopes) is not list or not scopes or len(scopes) > 8:
            return u.inv(tid, "bad_scopes")
        seen = set()
        for s in scopes:
            if type(s) is not str or s not in allowed or s in seen:
                return u.inv(tid, "bad_scopes")
            seen.add(s)

        def ok_url(v, cap):
            if type(v) is not str or len(v) < 12 or len(v) > cap or not v.startswith("https://"):
                return False
            if any(ord(c) < 33 or ord(c) > 126 for c in v):
                return False
            host = v[8:].split("/", 1)[0]
            return bool(host) and "." in host and host[0] != "." and host[-1] != "."

        cbs = d.get("callback_urls")
        if type(cbs) is not list or not cbs or len(cbs) > 5:
            return u.inv(tid, "bad_cb")
        for url in cbs:
            if not ok_url(url, 120):
                return u.inv(tid, "bad_cb")
        if not ok_url(d.get("webhook_url"), 200) or not ok_url(d.get("uninstall_url"), 200):
            return u.inv(tid, "bad_url")
        total = u.int_in(d.get("tests_total"), 1, 10000)
        passed = u.int_in(d.get("tests_passed"), 0, 10000)
        if total is None or passed is None or total != passed:
            return u.inv(tid, "tests_fail")
        return {"task_id": tid, "status": "valid", "app_id": app, "scope_count": len(scopes),
                "callback_count": len(cbs), "tests_passed": passed, "gate": "approved"}

    def fn_render_paywall(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        sid = u.str_id(d.get("suite_id"), 80)
        if sid is None:
            return u.inv(tid, "bad_id")
        cases = d.get("cases")
        if type(cases) is not list or not cases or len(cases) > 50:
            return u.inv(tid, "bad_cases")
        ranks = {"free": 0, "pro": 1, "enterprise": 2}
        mins = {"core": 0, "export": 1, "api": 1, "sso": 2, "audit": 2}
        roles = ("owner", "admin", "member", "viewer")
        allowed = blocked = leak = over = noprompt = 0
        for c in cases:
            if type(c) is not dict or set(c.keys()) != {"plan", "role", "feature", "status", "upgrade"}:
                return u.inv(tid, "bad_cases")
            plan, role, feat = c.get("plan"), c.get("role"), c.get("feature")
            status = u.int_in(c.get("status"), 0, 999)
            up = c.get("upgrade")
            if type(plan) is not str or plan not in ranks or type(role) is not str or role not in roles:
                return u.inv(tid, "bad_cases")
            if type(feat) is not str or feat not in mins or status not in (200, 403) or type(up) is not bool:
                return u.inv(tid, "bad_cases")
            ent = ranks[plan] >= mins[feat] and not (feat in ("sso", "audit") and role not in ("owner", "admin"))
            if status == 200:
                if ent:
                    allowed += 1
                    if up:
                        return u.inv(tid, "bad_prompt")
                else:
                    leak += 1
            else:
                if ent:
                    over += 1
                else:
                    blocked += 1
                    if not up:
                        noprompt += 1
        if leak:
            return u.inv(tid, "auth_leak")
        if over:
            return u.inv(tid, "over_block")
        if noprompt:
            return u.inv(tid, "no_prompt")
        return {"task_id": tid, "status": "valid", "suite_id": sid, "cases": len(cases),
                "allowed": allowed, "blocked": blocked, "verdict": "pass"}

    def fn_render_persona(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cards = d.get("cards")
        if type(cards) is not list or not cards or len(cards) > 50:
            return u.inv(tid, "bad_cards")
        ck = {"p", "s", "t", "tp", "w"}
        card_map = {}
        for c in cards:
            if type(c) is not dict or set(c.keys()) != ck:
                return u.inv(tid, "bad_cards")
            p = u.str_id(c.get("p"), 40)
            t = u.str_id(c.get("t"), 40)
            w = u.str_id(c.get("w"), 40)
            s = u.int_in(c.get("s"), 0, 100)
            tp = u.int_in(c.get("tp"), 0, 100)
            if p is None or t is None or w is None or s is None or tp is None or p in card_map:
                return u.inv(tid, "bad_cards")
            card_map[p] = (s, t, tp, w)
        parsed = []
        if "respondents_csv" in d:
            rows = u.parse_csv(d.get("respondents_csv"), ("r", "p", "t", "w", "a"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                rid = u.csv_int(row[0], 1, 999999)
                p = u.str_id(row[1], 40)
                t = u.str_id(row[2], 40)
                w = u.str_id(row[3], 40)
                a = u.csv_bool(row[4])
                if rid is None or p is None or t is None or w is None or a is None:
                    return u.inv(tid, "bad_csv")
                parsed.append((p, t, w, a))
        elif "respondents" in d:
            jr = d.get("respondents")
            if type(jr) is not list or not jr or len(jr) > 50:
                return u.inv(tid, "bad_rows")
            rk = {"r", "p", "t", "w", "a"}
            for row in jr:
                if type(row) is not dict or set(row.keys()) != rk:
                    return u.inv(tid, "bad_rows")
                rid = u.int_in(row.get("r"), 1, 999999)
                p = u.str_id(row.get("p"), 40)
                t = u.str_id(row.get("t"), 40)
                w = u.str_id(row.get("w"), 40)
                a = row.get("a")
                if rid is None or p is None or t is None or w is None or type(a) is not bool:
                    return u.inv(tid, "bad_rows")
                parsed.append((p, t, w, a))
        else:
            return u.inv(tid, "bad_shape")
        n = len(parsed)
        tot, tools, wfs = {}, {}, {}
        ai_yes = 0
        for p, t, w, a in parsed:
            tot[p] = tot.get(p, 0) + 1
            tools.setdefault(p, {})
            tools[p][t] = tools[p].get(t, 0) + 1
            wfs.setdefault(p, {})
            wfs[p][w] = wfs[p].get(w, 0) + 1
            if a:
                ai_yes += 1
        if set(card_map.keys()) != set(tot.keys()):
            return u.inv(tid, "card_mis")
        for p, cnt in tot.items():
            s, t, tp, w = card_map[p]
            if s != u.div_he(cnt * 100, n):
                return u.inv(tid, "pct_mis")
            top_tool = sorted(tools[p].items(), key=lambda kv: (-kv[1], kv[0]))[0]
            if t != top_tool[0] or tp != u.div_he(top_tool[1] * 100, cnt):
                return u.inv(tid, "pct_mis")
            top_wf = sorted(wfs[p].items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            if w != top_wf:
                return u.inv(tid, "card_mis")
        return {"task_id": tid, "status": "valid", "respondents": n, "persona_count": len(cards),
                "ai_yes": ai_yes, "math": "grounded"}

    def fn_render_parity(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        aid = u.str_id(d.get("audit_id"), 80)
        if aid is None:
            return u.inv(tid, "bad_id")
        feats = d.get("features")
        if type(feats) is not list or not feats or len(feats) > 20:
            return u.inv(tid, "bad_matrix")
        fk = {"k", "w", "i", "a", "p", "e"}
        seen = set()
        covered = gaps = 0
        for f in feats:
            if type(f) is not dict or set(f.keys()) != fk:
                return u.inv(tid, "bad_matrix")
            k = u.str_id(f.get("k"), 40)
            if k is None or k in seen:
                return u.inv(tid, "bad_matrix")
            seen.add(k)
            bits = [u.int_in(f.get(x), 0, 1) for x in ("w", "i", "a", "p", "e")]
            if any(b is None for b in bits):
                return u.inv(tid, "bad_matrix")
            w, i, a, p, e = bits
            covered += w + i + a + p
            if e == 1 and (i == 0 or a == 0 or p == 0):
                gaps += 1
        cells = len(feats) * 4
        pct = u.div_he(covered * 100, cells)
        verdict = "parity_ok" if gaps == 0 and pct == 100 else "parity_gap"
        return {"task_id": tid, "status": "valid", "audit_id": aid, "features": len(feats),
                "covered": covered, "cells": cells, "parity_pct": pct, "enterprise_gaps": gaps, "verdict": verdict}

    def fn_render_digest(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        squad = u.str_id(d.get("squad"), 80)
        if squad is None:
            return u.inv(tid, "bad_id")

        def keys_ok(seq, used):
            if type(seq) is not list or len(seq) > 50:
                return False
            for k in seq:
                if type(k) is not str or len(k) > 20 or k.count("-") != 1:
                    return False
                a, b = k.split("-")
                if not (1 <= len(a) <= 10 and 1 <= len(b) <= 10):
                    return False
                if not all(("A" <= c <= "Z") or ("0" <= c <= "9") for c in a):
                    return False
                if not all("0" <= c <= "9" for c in b):
                    return False
                if k in used:
                    return False
                used.add(k)
            return True

        used = set()
        sh, inf, blk = d.get("shipped"), d.get("inflight"), d.get("blocked")
        if not keys_ok(sh, used) or not keys_ok(inf, used) or not keys_ok(blk, used):
            return u.inv(tid, "bad_digest")
        mets = d.get("metrics")
        if type(mets) is not list or len(mets) > 30:
            return u.inv(tid, "bad_digest")
        names = set()
        net = 0
        for m in mets:
            if type(m) is not dict or set(m.keys()) != {"name", "delta"}:
                return u.inv(tid, "bad_digest")
            nm = u.str_id(m.get("name"), 40)
            dl = u.int_in(m.get("delta"), -100000, 100000)
            if nm is None or dl is None or nm in names:
                return u.inv(tid, "bad_digest")
            names.add(nm)
            net += dl
        return {"task_id": tid, "status": "valid", "squad": squad,
                "sections": ["Shipped", "In-Flight", "Blocked", "Metric Highlights"],
                "shipped": len(sh), "inflight": len(inf), "blocked": len(blk),
                "metrics": len(mets), "net_delta": net}

    RENDER_FNS = {
        "cx-partner-app-cert-gate": fn_render_app,
        "cx-paywall-role-gate-matrix": fn_render_paywall,
        "cx-persona-survey-grounded": fn_render_persona,
        "cx-platform-parity-gap-audit": fn_render_parity,
        "cx-pm-weekly-digest-format": fn_render_digest,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_srm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        req = ("control", "treatment", "expected_control_pct")
        if any(k not in req for k in d):
            return u.inv(tid, "bad_field")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        c = u.int_in(d["control"], 0, 1000000000000)
        t = u.int_in(d["treatment"], 0, 1000000000000)
        p = u.int_in(d["expected_control_pct"], 1, 99)
        if c is None or t is None or p is None:
            return u.inv(tid, "bad_field")
        total = c + t
        if total == 0:
            return u.inv(tid, "bad_field")
        ec = u.div_he(total * p, 100)
        et = total - ec
        a = 100 * c - total * p
        b = 100 * t - total * (100 - p)
        num = a * a * (100 - p) + b * b * p
        den = 100 * total * p * (100 - p)
        chi = u.div_he(num * 1000, den)
        srm = num * 1000000000000000 > den * 10827566170662733
        return {"task_id": tid, "status": "valid", "total": total, "expected_control": ec, "expected_treatment": et, "chi2_milli": chi, "srm": srm}

    def fn_render_arr(tid, d, u):
        has_j = "feedback" in d
        arr_raw = d["arr"]
        if not isinstance(arr_raw, dict):
            return u.inv(tid, "bad_field")
        arr = {}
        for k, v in arr_raw.items():
            ks, vi = u.str_id(k), u.int_in(v, 0, 1000000000000)
            if ks is None or vi is None or ks in arr:
                return u.inv(tid, "bad_field")
            arr[ks] = vi
        rows = []
        if has_j:
            fb = d["feedback"]
            if not isinstance(fb, list) or len(fb) > 50:
                return u.inv(tid, "bad_field")
            for row in fb:
                if not isinstance(row, dict) or set(row.keys()) != {"account", "theme"}:
                    return u.inv(tid, "bad_field")
                a, th = u.str_id(row["account"]), u.str_id(row["theme"])
                if a is None or th is None or a not in arr:
                    return u.inv(tid, "bad_field")
                rows.append((a, th))
        else:
            raw = d["feedback_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            rr = u.parse_csv(raw, ("account", "theme"), max_rows=50, min_rows=0)
            if rr is None:
                return u.inv(tid, "bad_field")
            for row in rr:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_field")
                a, th = u.str_id(row[0]), u.str_id(row[1])
                if a is None or th is None or a not in arr:
                    return u.inv(tid, "bad_field")
                rows.append((a, th))
        by_theme = {}
        for a, th in rows:
            by_theme.setdefault(th, set()).add(a)
        ranking = []
        for th, accts in by_theme.items():
            ranking.append({"theme": th, "arr_sum": sum(arr[a] for a in accts), "accounts": len(accts)})
        ranking.sort(key=lambda x: (-x["arr_sum"], x["theme"]))
        return {"task_id": tid, "status": "valid", "rows": len(rows), "ranking": ranking}

    def fn_render_iq(tid, d, u):
        has_j = "interviews" in d
        study = u.str_id(d["study"])
        if study is None:
            return u.inv(tid, "bad_field")
        items = []
        if has_j:
            rows = d["interviews"]
            if not isinstance(rows, list) or len(rows) > 50:
                return u.inv(tid, "bad_field")
            for row in rows:
                if not isinstance(row, dict) or set(row.keys()) != {"pid", "theme", "text", "quote", "consent"}:
                    return u.inv(tid, "bad_field")
                pid, th = u.str_id(row["pid"]), u.str_id(row["theme"])
                text, quote, cons = row["text"], row["quote"], row["consent"]
                if pid is None or th is None or type(cons) is not bool:
                    return u.inv(tid, "bad_field")
                if not isinstance(text, str) or not isinstance(quote, str) or not quote or quote not in text:
                    return u.inv(tid, "bad_field")
                items.append((pid, th, quote, cons))
        else:
            raw = d["interviews_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            rr = u.parse_csv(raw, ("pid", "theme", "text", "quote", "consent"), max_rows=50, min_rows=0)
            if rr is None:
                return u.inv(tid, "bad_field")
            for row in rr:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_field")
                pid, th = u.str_id(row[0]), u.str_id(row[1])
                text, quote, cons = row[2], row[3], u.csv_bool(row[4])
                if pid is None or th is None or cons is None:
                    return u.inv(tid, "bad_field")
                if not isinstance(text, str) or not isinstance(quote, str) or not quote or quote not in text:
                    return u.inv(tid, "bad_field")
                items.append((pid, th, quote, cons))
        kept = {}
        for pid, th, quote, cons in items:
            if cons:
                kept[(pid, th, quote)] = True
        quotes = [{"pid": pid, "theme": th, "quote": q} for pid, th, q in sorted(kept)]
        themes = {}
        for pid, th, quote in kept:
            if th not in themes:
                themes[th] = {"count": 0, "pids": set()}
            themes[th]["count"] += 1
            themes[th]["pids"].add(pid)
        tlist = []
        for th, info in themes.items():
            tlist.append({"theme": th, "count": info["count"], "participants": sorted(info["pids"])})
        tlist.sort(key=lambda x: (-x["count"], x["theme"]))
        return {"task_id": tid, "status": "valid", "study": study, "quotes": quotes, "themes": tlist}

    def fn_render_tree(tid, d, u):
        has_j = "drivers" in d
        period = u.str_id(d["period"])
        tol = u.int_in(d["tolerance_cents"], 0, 1000000000)
        if period is None or tol is None:
            return u.inv(tid, "bad_field")
        bounds = {"traffic": (0, 1000000000), "signup_bp": (0, 10000), "activation_bp": (0, 10000), "arpu_cents": (0, 1000000000), "reported_cents": (0, 1000000000000000)}
        vals = {}
        if has_j:
            drv = d["drivers"]
            if not isinstance(drv, dict) or set(drv.keys()) != set(bounds.keys()):
                return u.inv(tid, "bad_field")
            for k, (lo, hi) in bounds.items():
                v = u.int_in(drv[k], lo, hi)
                if v is None:
                    return u.inv(tid, "bad_field")
                vals[k] = v
        else:
            raw = d["drivers_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            rr = u.parse_csv(raw, ("metric", "value"), max_rows=50)
            if rr is None:
                return u.inv(tid, "bad_field")
            for row in rr:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_field")
                name = u.str_id(row[0])
                if name not in bounds or name in vals:
                    return u.inv(tid, "bad_field")
                lo, hi = bounds[name]
                v = u.csv_int(row[1], lo, hi)
                if v is None:
                    return u.inv(tid, "bad_field")
                vals[name] = v
            if set(vals.keys()) != set(bounds.keys()):
                return u.inv(tid, "bad_field")
        traffic, signup = vals["traffic"], vals["signup_bp"]
        activation, arpu, rep = vals["activation_bp"], vals["arpu_cents"], vals["reported_cents"]
        den = 100000000
        exp_num = traffic * signup * activation * arpu
        exp = u.div_he(exp_num, den)
        delta_num = abs(exp_num - rep * den)
        delta = u.div_he(delta_num, den)
        tie = delta_num <= tol * den
        return {"task_id": tid, "status": "valid", "period": period, "expected_cents": exp, "reported_cents": rep, "delta_cents": delta, "tie_out": tie}

    def fn_render_prd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        allowed = {"feature", "prd", "ticket"}
        if any(k not in allowed for k in d):
            return u.inv(tid, "bad_field")
        req = ("feature", "prd")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        feature = u.str_id(d["feature"])
        if feature is None:
            return u.inv(tid, "bad_field")
        if "ticket" in d and u.str_id(d["ticket"]) is None:
            return u.inv(tid, "bad_field")
        prd = d["prd"]
        if not isinstance(prd, str) or not prd.strip():
            return u.inv(tid, "bad_field")
        found = []
        for part in prd.split(";"):
            s = part.strip()
            if not s:
                continue
            if ":" not in s:
                return u.inv(tid, "bad_field")
            sec_raw, body = s.split(":", 1)
            sec = u.str_id(sec_raw.strip())
            parts = body.split(">")
            if sec is None or len(parts) != 3:
                return u.inv(tid, "bad_field")
            pre, trig, outcome = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if not pre or not trig or not outcome:
                return u.inv(tid, "bad_field")
            found.append((sec, pre, trig, outcome))
        if not found:
            return u.inv(tid, "bad_field")
        criteria = []
        for i, (sec, pre, trig, outcome) in enumerate(found, 1):
            criteria.append({"id": "AC-%02d" % i, "section": sec, "precondition": pre, "trigger": trig, "outcome": outcome})
        return {"task_id": tid, "status": "valid", "feature": feature, "criteria": criteria, "count": len(criteria)}

    RENDER_FNS = {
        "experiment-srm-check": fn_render_srm,
        "feature-request-arr-tally": fn_render_arr,
        "interview-quote-matrix": fn_render_iq,
        "northstar-metric-tree": fn_render_tree,
        "prd-acceptance-criteria": fn_render_prd,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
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
