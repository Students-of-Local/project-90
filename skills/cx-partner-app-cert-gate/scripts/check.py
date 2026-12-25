#!/usr/bin/env python3
"""Clean-room independent verifier for cx-partner-app-cert-gate."""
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

    def fn_check_app(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        app_id = u.str_id(d.get("app_id"), 80)
        if app_id is None:
            return u.inv(tid, "bad_id")
        sc = d.get("scopes")
        valid_sc = ("read:profile", "read:issues", "write:issues", "read:metrics")
        if not isinstance(sc, list) or type(sc) is not list or len(sc) == 0 or len(sc) > 8:
            return u.inv(tid, "bad_scopes")
        uniq = set()
        for item in sc:
            if type(item) is not str or item not in valid_sc or item in uniq:
                return u.inv(tid, "bad_scopes")
            uniq.add(item)

        def url_good(val, limit):
            if type(val) is not str or len(val) < 12 or len(val) > limit:
                return False
            if not val.startswith("https://"):
                return False
            for ch in val:
                if ord(ch) < 33 or ord(ch) > 126:
                    return False
            host = val[8:].split("/", 1)[0]
            if not host or "." not in host or host.startswith(".") or host.endswith("."):
                return False
            return True

        cbs = d.get("callback_urls")
        if type(cbs) is not list or len(cbs) == 0 or len(cbs) > 5:
            return u.inv(tid, "bad_cb")
        for cb in cbs:
            if not url_good(cb, 120):
                return u.inv(tid, "bad_cb")
        if not url_good(d.get("webhook_url"), 200):
            return u.inv(tid, "bad_url")
        if not url_good(d.get("uninstall_url"), 200):
            return u.inv(tid, "bad_url")
        tt = u.int_in(d.get("tests_total"), 1, 10000)
        tp = u.int_in(d.get("tests_passed"), 0, 10000)
        if tt is None or tp is None or tt != tp:
            return u.inv(tid, "tests_fail")
        return {"task_id": tid, "status": "valid", "app_id": app_id, "scope_count": len(sc),
                "callback_count": len(cbs), "tests_passed": tp, "gate": "approved"}

    def fn_check_paywall(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        sid = u.str_id(d.get("suite_id"), 80)
        if sid is None:
            return u.inv(tid, "bad_id")
        cases = d.get("cases")
        if type(cases) is not list or len(cases) == 0 or len(cases) > 50:
            return u.inv(tid, "bad_cases")
        rank_map = {"free": 0, "pro": 1, "enterprise": 2}
        feat_map = {"core": 0, "export": 1, "api": 1, "sso": 2, "audit": 2}
        role_set = {"owner", "admin", "member", "viewer"}
        keys_needed = {"plan", "role", "feature", "status", "upgrade"}
        allowed = blocked = 0
        bad_leak = bad_over = bad_prompt = 0
        for row in cases:
            if type(row) is not dict or set(row.keys()) != keys_needed:
                return u.inv(tid, "bad_cases")
            plan, role, feature = row.get("plan"), row.get("role"), row.get("feature")
            st = u.int_in(row.get("status"), 0, 999)
            up = row.get("upgrade")
            if type(plan) is not str or plan not in rank_map or type(role) is not str or role not in role_set:
                return u.inv(tid, "bad_cases")
            if type(feature) is not str or feature not in feat_map or st not in (200, 403) or type(up) is not bool:
                return u.inv(tid, "bad_cases")
            entitled = rank_map[plan] >= feat_map[feature]
            if feature in ("sso", "audit") and role not in ("owner", "admin"):
                entitled = False
            if st == 200:
                if entitled:
                    allowed += 1
                    if up:
                        return u.inv(tid, "bad_prompt")
                else:
                    bad_leak += 1
            else:
                if entitled:
                    bad_over += 1
                else:
                    blocked += 1
                    if not up:
                        bad_prompt += 1
        if bad_leak:
            return u.inv(tid, "auth_leak")
        if bad_over:
            return u.inv(tid, "over_block")
        if bad_prompt:
            return u.inv(tid, "no_prompt")
        return {"task_id": tid, "status": "valid", "suite_id": sid, "cases": len(cases),
                "allowed": allowed, "blocked": blocked, "verdict": "pass"}

    def fn_check_persona(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cards = d.get("cards")
        if type(cards) is not list or len(cards) == 0 or len(cards) > 50:
            return u.inv(tid, "bad_cards")
        card_keys = {"p", "s", "t", "tp", "w"}
        summary = {}
        for card in cards:
            if type(card) is not dict or set(card.keys()) != card_keys:
                return u.inv(tid, "bad_cards")
            p = u.str_id(card.get("p"), 40)
            t = u.str_id(card.get("t"), 40)
            w = u.str_id(card.get("w"), 40)
            s = u.int_in(card.get("s"), 0, 100)
            tp = u.int_in(card.get("tp"), 0, 100)
            if p is None or t is None or w is None or s is None or tp is None or p in summary:
                return u.inv(tid, "bad_cards")
            summary[p] = (s, t, tp, w)
        records = []
        if "respondents_csv" in d:
            raw = d.get("respondents_csv")
            parsed = u.parse_csv(raw, ("r", "p", "t", "w", "a"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for line in parsed:
                rid = u.csv_int(line[0], 1, 999999)
                p = u.str_id(line[1], 40)
                t = u.str_id(line[2], 40)
                w = u.str_id(line[3], 40)
                a = u.csv_bool(line[4])
                if rid is None or p is None or t is None or w is None or a is None:
                    return u.inv(tid, "bad_csv")
                records.append((p, t, w, a))
        elif "respondents" in d:
            arr = d.get("respondents")
            if type(arr) is not list or len(arr) == 0 or len(arr) > 50:
                return u.inv(tid, "bad_rows")
            row_keys = {"r", "p", "t", "w", "a"}
            for row in arr:
                if type(row) is not dict or set(row.keys()) != row_keys:
                    return u.inv(tid, "bad_rows")
                rid = u.int_in(row.get("r"), 1, 999999)
                p = u.str_id(row.get("p"), 40)
                t = u.str_id(row.get("t"), 40)
                w = u.str_id(row.get("w"), 40)
                a = row.get("a")
                if rid is None or p is None or t is None or w is None or type(a) is not bool:
                    return u.inv(tid, "bad_rows")
                records.append((p, t, w, a))
        else:
            return u.inv(tid, "bad_shape")
        total = len(records)
        counts, tool_counts, wf_counts = {}, {}, {}
        ai_yes = 0
        for p, t, w, a in records:
            counts[p] = counts.get(p, 0) + 1
            tool_counts.setdefault(p, {})
            tool_counts[p][t] = tool_counts[p].get(t, 0) + 1
            wf_counts.setdefault(p, {})
            wf_counts[p][w] = wf_counts[p].get(w, 0) + 1
            if a is True:
                ai_yes += 1
        if set(summary) != set(counts):
            return u.inv(tid, "card_mis")
        for p, cnt in counts.items():
            s, t, tp, w = summary[p]
            if s != u.div_he(cnt * 100, total):
                return u.inv(tid, "pct_mis")
            best_tool = sorted(tool_counts[p].items(), key=lambda kv: (-kv[1], kv[0]))[0]
            if t != best_tool[0] or tp != u.div_he(best_tool[1] * 100, cnt):
                return u.inv(tid, "pct_mis")
            best_wf = sorted(wf_counts[p].items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            if w != best_wf:
                return u.inv(tid, "card_mis")
        return {"task_id": tid, "status": "valid", "respondents": total, "persona_count": len(cards),
                "ai_yes": ai_yes, "math": "grounded"}

    def fn_check_parity(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        aid = u.str_id(d.get("audit_id"), 80)
        if aid is None:
            return u.inv(tid, "bad_id")
        feats = d.get("features")
        if type(feats) is not list or len(feats) == 0 or len(feats) > 20:
            return u.inv(tid, "bad_matrix")
        keys = {"k", "w", "i", "a", "p", "e"}
        names = set()
        covered = gaps = 0
        for row in feats:
            if type(row) is not dict or set(row.keys()) != keys:
                return u.inv(tid, "bad_matrix")
            name = u.str_id(row.get("k"), 40)
            if name is None or name in names:
                return u.inv(tid, "bad_matrix")
            names.add(name)
            w = u.int_in(row.get("w"), 0, 1)
            i = u.int_in(row.get("i"), 0, 1)
            a = u.int_in(row.get("a"), 0, 1)
            p = u.int_in(row.get("p"), 0, 1)
            e = u.int_in(row.get("e"), 0, 1)
            if w is None or i is None or a is None or p is None or e is None:
                return u.inv(tid, "bad_matrix")
            covered += w + i + a + p
            if e == 1 and (i != 1 or a != 1 or p != 1):
                gaps += 1
        cells = len(feats) * 4
        pct = u.div_he(covered * 100, cells)
        verdict = "parity_ok" if gaps == 0 and pct == 100 else "parity_gap"
        return {"task_id": tid, "status": "valid", "audit_id": aid, "features": len(feats),
                "covered": covered, "cells": cells, "parity_pct": pct, "enterprise_gaps": gaps, "verdict": verdict}

    def fn_check_digest(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        squad = u.str_id(d.get("squad"), 80)
        if squad is None:
            return u.inv(tid, "bad_id")

        def validate_keys(arr, seen):
            if type(arr) is not list or len(arr) > 50:
                return False
            for key in arr:
                if type(key) is not str or len(key) > 20 or key.count("-") != 1:
                    return False
                left, right = key.split("-")
                if not left or not right or len(left) > 10 or len(right) > 10:
                    return False
                for ch in left:
                    if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                        return False
                for ch in right:
                    if not ("0" <= ch <= "9"):
                        return False
                if key in seen:
                    return False
                seen.add(key)
            return True

        seen = set()
        sh, inf, blk = d.get("shipped"), d.get("inflight"), d.get("blocked")
        if not validate_keys(sh, seen) or not validate_keys(inf, seen) or not validate_keys(blk, seen):
            return u.inv(tid, "bad_digest")
        mets = d.get("metrics")
        if type(mets) is not list or len(mets) > 30:
            return u.inv(tid, "bad_digest")
        seen_names = set()
        net = 0
        for m in mets:
            if type(m) is not dict or set(m.keys()) != {"name", "delta"}:
                return u.inv(tid, "bad_digest")
            nm = u.str_id(m.get("name"), 40)
            dl = u.int_in(m.get("delta"), -100000, 100000)
            if nm is None or dl is None or nm in seen_names:
                return u.inv(tid, "bad_digest")
            seen_names.add(nm)
            net += dl
        return {"task_id": tid, "status": "valid", "squad": squad,
                "sections": ["Shipped", "In-Flight", "Blocked", "Metric Highlights"],
                "shipped": len(sh), "inflight": len(inf), "blocked": len(blk),
                "metrics": len(mets), "net_delta": net}

    CHECK_FNS = {
        "cx-partner-app-cert-gate": fn_check_app,
        "cx-paywall-role-gate-matrix": fn_check_paywall,
        "cx-persona-survey-grounded": fn_check_persona,
        "cx-platform-parity-gap-audit": fn_check_parity,
        "cx-pm-weekly-digest-format": fn_check_digest,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_srm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        fields = ("control", "treatment", "expected_control_pct")
        for key in d:
            if key not in fields:
                return u.inv(tid, "bad_field")
        gone = [f for f in fields if f not in d]
        if gone:
            return u.need(tid, gone)
        x = u.int_in(d["control"], 0, 1000000000000)
        y = u.int_in(d["treatment"], 0, 1000000000000)
        q = u.int_in(d["expected_control_pct"], 1, 99)
        if x is None or y is None or q is None:
            return u.inv(tid, "bad_field")
        n = x + y
        if n == 0:
            return u.inv(tid, "bad_field")
        e1 = u.div_he(n * q, 100)
        e2 = n - e1
        r1 = 100 * x - n * q
        r2 = 100 * y - n * (100 - q)
        top = r1 * r1 * (100 - q) + r2 * r2 * q
        bot = 100 * n * q * (100 - q)
        chi = u.div_he(top * 1000, bot)
        flag = top * 1000000000000000 > bot * 10827566170662733
        return {"task_id": tid, "status": "valid", "total": n, "expected_control": e1, "expected_treatment": e2, "chi2_milli": chi, "srm": flag}

    def fn_check_arr(tid, d, u):
        jf = "feedback" in d
        raw_arr = d["arr"]
        if not isinstance(raw_arr, dict):
            return u.inv(tid, "bad_field")
        values = {}
        for k, v in raw_arr.items():
            kid = u.str_id(k)
            amt = u.int_in(v, 0, 1000000000000)
            if kid is None or amt is None or kid in values:
                return u.inv(tid, "bad_field")
            values[kid] = amt
        pairs = []
        if jf:
            fb = d["feedback"]
            if not isinstance(fb, list) or len(fb) > 50:
                return u.inv(tid, "bad_field")
            for row in fb:
                if not isinstance(row, dict) or set(row.keys()) != {"account", "theme"}:
                    return u.inv(tid, "bad_field")
                ac = u.str_id(row["account"])
                th = u.str_id(row["theme"])
                if ac is None or th is None or ac not in values:
                    return u.inv(tid, "bad_field")
                pairs.append((ac, th))
        else:
            raw = d["feedback_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(raw, ("account", "theme"), max_rows=50, min_rows=0)
            if parsed is None:
                return u.inv(tid, "bad_field")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_field")
                ac = u.str_id(row[0])
                th = u.str_id(row[1])
                if ac is None or th is None or ac not in values:
                    return u.inv(tid, "bad_field")
                pairs.append((ac, th))
        groups = {}
        for ac, th in pairs:
            groups.setdefault(th, set()).add(ac)
        ranked = []
        for th, accts in groups.items():
            ranked.append({"theme": th, "arr_sum": sum(values[a] for a in accts), "accounts": len(accts)})
        ranked.sort(key=lambda r: (-r["arr_sum"], r["theme"]))
        return {"task_id": tid, "status": "valid", "rows": len(pairs), "ranking": ranked}

    def fn_check_iq(tid, d, u):
        jf = "interviews" in d
        study = u.str_id(d["study"])
        if study is None:
            return u.inv(tid, "bad_field")
        parsed_items = []
        if jf:
            rows = d["interviews"]
            if not isinstance(rows, list) or len(rows) > 50:
                return u.inv(tid, "bad_field")
            for row in rows:
                if not isinstance(row, dict) or set(row.keys()) != {"pid", "theme", "text", "quote", "consent"}:
                    return u.inv(tid, "bad_field")
                pid = u.str_id(row["pid"])
                th = u.str_id(row["theme"])
                text = row["text"]
                quote = row["quote"]
                cons = row["consent"]
                if pid is None or th is None or type(cons) is not bool:
                    return u.inv(tid, "bad_field")
                if not isinstance(text, str) or not isinstance(quote, str) or len(quote) == 0 or quote not in text:
                    return u.inv(tid, "bad_field")
                parsed_items.append((pid, th, quote, cons))
        else:
            raw = d["interviews_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(raw, ("pid", "theme", "text", "quote", "consent"), max_rows=50, min_rows=0)
            if parsed is None:
                return u.inv(tid, "bad_field")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_field")
                pid = u.str_id(row[0])
                th = u.str_id(row[1])
                text = row[2]
                quote = row[3]
                cons = u.csv_bool(row[4])
                if pid is None or th is None or cons is None:
                    return u.inv(tid, "bad_field")
                if not isinstance(text, str) or not isinstance(quote, str) or len(quote) == 0 or quote not in text:
                    return u.inv(tid, "bad_field")
                parsed_items.append((pid, th, quote, cons))
        unique = {}
        for pid, th, quote, cons in parsed_items:
            if cons:
                unique[(pid, th, quote)] = True
        quotes = []
        for pid, th, quote in sorted(unique):
            quotes.append({"pid": pid, "theme": th, "quote": quote})
        by_theme = {}
        for pid, th, quote in unique:
            if th not in by_theme:
                by_theme[th] = {"count": 0, "pids": set()}
            by_theme[th]["count"] += 1
            by_theme[th]["pids"].add(pid)
        themes = []
        for th, info in by_theme.items():
            themes.append({"theme": th, "count": info["count"], "participants": sorted(info["pids"])})
        themes.sort(key=lambda x: (-x["count"], x["theme"]))
        return {"task_id": tid, "status": "valid", "study": study, "quotes": quotes, "themes": themes}

    def fn_check_tree(tid, d, u):
        jf = "drivers" in d
        period = u.str_id(d["period"])
        tol = u.int_in(d["tolerance_cents"], 0, 1000000000)
        if period is None or tol is None:
            return u.inv(tid, "bad_field")
        limits = {"traffic": (0, 1000000000), "signup_bp": (0, 10000), "activation_bp": (0, 10000), "arpu_cents": (0, 1000000000), "reported_cents": (0, 1000000000000000)}
        vals = {}
        if jf:
            drv = d["drivers"]
            if not isinstance(drv, dict) or set(drv.keys()) != set(limits.keys()):
                return u.inv(tid, "bad_field")
            for metric, (lo, hi) in limits.items():
                v = u.int_in(drv[metric], lo, hi)
                if v is None:
                    return u.inv(tid, "bad_field")
                vals[metric] = v
        else:
            raw = d["drivers_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            parsed = u.parse_csv(raw, ("metric", "value"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_field")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_field")
                metric = u.str_id(row[0])
                if metric not in limits or metric in vals:
                    return u.inv(tid, "bad_field")
                lo, hi = limits[metric]
                v = u.csv_int(row[1], lo, hi)
                if v is None:
                    return u.inv(tid, "bad_field")
                vals[metric] = v
            if set(vals.keys()) != set(limits.keys()):
                return u.inv(tid, "bad_field")
        den = 100000000
        top = vals["traffic"] * vals["signup_bp"] * vals["activation_bp"] * vals["arpu_cents"]
        expected = u.div_he(top, den)
        reported = vals["reported_cents"]
        diff_num = abs(top - reported * den)
        diff = u.div_he(diff_num, den)
        within = diff_num <= tol * den
        return {"task_id": tid, "status": "valid", "period": period, "expected_cents": expected, "reported_cents": reported, "delta_cents": diff, "tie_out": within}

    def fn_check_prd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_field")
        keys = {"feature", "prd", "ticket"}
        for k in d:
            if k not in keys:
                return u.inv(tid, "bad_field")
        gone = [f for f in ("feature", "prd") if f not in d]
        if gone:
            return u.need(tid, gone)
        feature = u.str_id(d["feature"])
        if feature is None:
            return u.inv(tid, "bad_field")
        if "ticket" in d and u.str_id(d["ticket"]) is None:
            return u.inv(tid, "bad_field")
        prd = d["prd"]
        if not isinstance(prd, str) or not prd.strip():
            return u.inv(tid, "bad_field")
        rows = []
        for chunk in prd.split(";"):
            line = chunk.strip()
            if not line:
                continue
            if ":" not in line:
                return u.inv(tid, "bad_field")
            left, right = line.split(":", 1)
            sec = u.str_id(left.strip())
            seg = right.split(">")
            if sec is None or len(seg) != 3:
                return u.inv(tid, "bad_field")
            pre, trig, outcome = seg[0].strip(), seg[1].strip(), seg[2].strip()
            if not pre or not trig or not outcome:
                return u.inv(tid, "bad_field")
            rows.append((sec, pre, trig, outcome))
        if not rows:
            return u.inv(tid, "bad_field")
        criteria = []
        for idx in range(len(rows)):
            sec, pre, trig, outcome = rows[idx]
            criteria.append({"id": "AC-%02d" % (idx + 1), "section": sec, "precondition": pre, "trigger": trig, "outcome": outcome})
        return {"task_id": tid, "status": "valid", "feature": feature, "criteria": criteria, "count": len(criteria)}

    CHECK_FNS = {
        "experiment-srm-check": fn_check_srm,
        "feature-request-arr-tally": fn_check_arr,
        "interview-quote-matrix": fn_check_iq,
        "northstar-metric-tree": fn_check_tree,
        "prd-acceptance-criteria": fn_check_prd,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Third-party integration app submission manifest to OAuth/webhook/test QA gate": "cx-partner-app-cert-gate",
  "Plan-tier x Feature-gate QA fixture suite to unauthorized 200 leak & block QA": "cx-paywall-role-gate-matrix",
  "User-persona summary cards + user-survey CSV to frequency-grounded stats QA": "cx-persona-survey-grounded",
  "Feature availability matrix across Web/iOS/Android/API to parity-gap score": "cx-platform-parity-gap-audit",
  "Squad Jira sprint ships, slip alerts & metric table to executive PM digest": "cx-pm-weekly-digest-format",
  "A/B assignment counts + expected split to Sample Ratio Mismatch chi2": "experiment-srm-check",
  "Customer feedback CSV + account ARR to deduplicated ARR-weighted ranking": "feature-request-arr-tally",
  "User-research transcripts to theme-frequency & verbatim-quote CSV": "interview-quote-matrix",
  "Input driver metrics CSV to multiplicative KPI tree exact reconciliation": "northstar-metric-tree",
  "Feature PRD prose to numbered testable acceptance-criteria JSON": "prd-acceptance-criteria"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
