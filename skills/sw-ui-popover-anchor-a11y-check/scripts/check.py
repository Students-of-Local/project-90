#!/usr/bin/env python3
"""Clean-room independent verifier for sw-ui-popover-anchor-a11y-check."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "sw-ui-popover-anchor-a11y-check": "sw-ui-popover-anchor-a11y-check",
  "sw-ui-postmessage-origin-check": "sw-ui-postmessage-origin-check",
  "sw-ui-print-stylesheet-audit": "sw-ui-print-stylesheet-audit",
  "sw-ui-react-list-key-lint": "sw-ui-react-list-key-lint",
  "sw-ui-react-useeffect-cleanup": "sw-ui-react-useeffect-cleanup",
  "sw-ui-robots-sitemap-consistency": "sw-ui-robots-sitemap-consistency",
  "sw-ui-rsc-client-boundary-leak": "sw-ui-rsc-client-boundary-leak",
  "sw-ui-rtl-punctuation-mirror-check": "sw-ui-rtl-punctuation-mirror-check",
  "sw-ui-security-txt-rfc9116": "sw-ui-security-txt-rfc9116",
  "sw-ui-sentry-sourcemap-parity": "sw-ui-sentry-sourcemap-parity",
  "sw-ui-spa-router-table-audit": "sw-ui-spa-router-table-audit",
  "sw-ui-sticky-overflow-breakage": "sw-ui-sticky-overflow-breakage",
  "sw-ui-storybook-a11y-addon-gate": "sw-ui-storybook-a11y-addon-gate",
  "sw-ui-svg-a11y-role-audit": "sw-ui-svg-a11y-role-audit",
  "sw-ui-svg-path-precision-budget": "sw-ui-svg-path-precision-budget",
  "sw-ui-svg-symbol-id-collision": "sw-ui-svg-symbol-id-collision",
  "sw-ui-svg-viewbox-aspect-audit": "sw-ui-svg-viewbox-aspect-audit",
  "sw-ui-sw-precache-manifest-check": "sw-ui-sw-precache-manifest-check",
  "sw-ui-tailwind-arbitrary-drift": "sw-ui-tailwind-arbitrary-drift",
  "sw-ui-tanstack-query-key-audit": "sw-ui-tanstack-query-key-audit"
}
REQ_FIELDS = {
  "sw-ui-popover-anchor-a11y-check": [
    "html_pop",
    "css_anchor"
  ],
  "sw-ui-postmessage-origin-check": [
    "js_src"
  ],
  "sw-ui-print-stylesheet-audit": [
    "css_src"
  ],
  "sw-ui-react-list-key-lint": [
    "maps",
    "miss_keys",
    "idx_keys"
  ],
  "sw-ui-react-useeffect-cleanup": [
    "effects",
    "timers",
    "cleanups"
  ],
  "sw-ui-robots-sitemap-consistency": [
    "robots_txt",
    "sitemap_urls",
    "meta_robots"
  ],
  "sw-ui-rsc-client-boundary-leak": [
    "tsx_src"
  ],
  "sw-ui-rtl-punctuation-mirror-check": [
    "rtl_strings",
    "bdi_wrapped",
    "mirror_ok"
  ],
  "sw-ui-security-txt-rfc9116": [
    "contacts",
    "expiry_days",
    "pgp_present"
  ],
  "sw-ui-sentry-sourcemap-parity": [
    "js_chunks",
    "debug_ids",
    "public_maps"
  ],
  "sw-ui-spa-router-table-audit": [
    "routes"
  ],
  "sw-ui-sticky-overflow-breakage": [
    "stickies",
    "clip_anc",
    "auto_anc"
  ],
  "sw-ui-storybook-a11y-addon-gate": [
    "states",
    "covered",
    "a11y_errs"
  ],
  "sw-ui-svg-a11y-role-audit": [
    "svg_tags"
  ],
  "sw-ui-svg-path-precision-budget": [
    "path_d",
    "max_decimals"
  ],
  "sw-ui-svg-symbol-id-collision": [
    "svg_files"
  ],
  "sw-ui-svg-viewbox-aspect-audit": [
    "icons"
  ],
  "sw-ui-sw-precache-manifest-check": [
    "dist_files",
    "hash_match",
    "stale_refs"
  ],
  "sw-ui-tailwind-arbitrary-drift": [
    "theme_tokens",
    "class_list"
  ],
  "sw-ui-tanstack-query-key-audit": [
    "ts_src"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-ui-popover-anchor-a11y-check": [
    "css_anchor",
    "html_pop"
  ],
  "sw-ui-postmessage-origin-check": [
    "js_src"
  ],
  "sw-ui-print-stylesheet-audit": [
    "css_src"
  ],
  "sw-ui-react-list-key-lint": [
    "idx_keys",
    "maps",
    "miss_keys"
  ],
  "sw-ui-react-useeffect-cleanup": [
    "cleanups",
    "effects",
    "timers"
  ],
  "sw-ui-robots-sitemap-consistency": [
    "meta_robots",
    "robots_txt",
    "sitemap_urls"
  ],
  "sw-ui-rsc-client-boundary-leak": [
    "tsx_src"
  ],
  "sw-ui-rtl-punctuation-mirror-check": [
    "bdi_wrapped",
    "mirror_ok",
    "rtl_strings"
  ],
  "sw-ui-security-txt-rfc9116": [
    "contacts",
    "expiry_days",
    "pgp_present"
  ],
  "sw-ui-sentry-sourcemap-parity": [
    "debug_ids",
    "js_chunks",
    "public_maps"
  ],
  "sw-ui-spa-router-table-audit": [
    "routes"
  ],
  "sw-ui-sticky-overflow-breakage": [
    "auto_anc",
    "clip_anc",
    "stickies"
  ],
  "sw-ui-storybook-a11y-addon-gate": [
    "a11y_errs",
    "covered",
    "states"
  ],
  "sw-ui-svg-a11y-role-audit": [
    "svg_tags"
  ],
  "sw-ui-svg-path-precision-budget": [
    "max_decimals",
    "path_d"
  ],
  "sw-ui-svg-symbol-id-collision": [
    "svg_files"
  ],
  "sw-ui-svg-viewbox-aspect-audit": [
    "icons"
  ],
  "sw-ui-sw-precache-manifest-check": [
    "dist_files",
    "hash_match",
    "stale_refs"
  ],
  "sw-ui-tailwind-arbitrary-drift": [
    "class_list",
    "theme_tokens"
  ],
  "sw-ui-tanstack-query-key-audit": [
    "ts_src"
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
    ROUTES = {
        "pop_anchor": "sw-ui-popover-anchor-a11y-check",
        "postmsg_org": "sw-ui-postmessage-origin-check",
        "print_css": "sw-ui-print-stylesheet-audit",
        "react_keys": "sw-ui-react-list-key-lint",
        "effect_cln": "sw-ui-react-useeffect-cleanup",
    }

    def fn_check_pop_anchor(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        h_raw = u.str_id(d["html_pop"], 220)
        c_raw = u.str_id(d["css_anchor"], 160)
        if h_raw is None or c_raw is None:
            return u.inv(tid, "bad_input")

        def attr_val(s, key):
            tok = key + "='"
            p = s.find(tok)
            if p < 0:
                return None
            q = s.find("'", p + len(tok))
            return None if q < 0 else s[p + len(tok):q]

        t_set = set()
        p_map = {}
        for el in h_raw.split("|"):
            t = el.strip()
            if len(t) < 3 or t[0] != "<" or t[-1] != ">":
                return u.inv(tid, "bad_input")
            trg = attr_val(t, "popovertarget")
            if trg is not None:
                if trg == "":
                    return u.inv(tid, "bad_input")
                t_set.add(trg)
            pm = attr_val(t, "popover")
            if pm is not None:
                i_v = attr_val(t, "id")
                if not i_v or pm not in ("auto", "manual"):
                    return u.inv(tid, "bad_input")
                p_map[i_v] = (pm, attr_val(t, "data-esc") == "1")
        if not p_map:
            return u.inv(tid, "bad_input")
        defs = set()
        refs = set()
        for r in c_raw.split("|"):
            rs = r.strip()
            eq = rs.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            rk, rv = rs[:eq].strip(), rs[eq + 1:].strip()
            if rk == "anchor-name" and rv[:2] == "--":
                defs.add(rv)
            elif rk == "position-anchor" and rv[:2] == "--":
                refs.add(rv)
            else:
                return u.inv(tid, "bad_input")
        ot = sorted(t_set - set(p_map))
        ut = sorted(set(p_map) - t_set)
        me = sorted(k for k, v in p_map.items() if v[0] == "manual" and not v[1])
        am = sorted(refs - defs)
        return {
            "task_id": tid,
            "status": "valid",
            "popover_count": len(p_map),
            "orphan_triggers": ot,
            "untriggered_popovers": ut,
            "manual_no_esc": me,
            "anchor_mismatch": am,
            "popover_pass": len(ot) + len(ut) + len(me) + len(am) == 0,
        }

    def fn_check_postmsg_org(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = u.str_id(d["js_src"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        stmts = [x.strip() for x in raw.split("|") if x.strip()]
        if not stmts:
            return u.inv(tid, "bad_input")
        n_send = 0
        n_wild = 0
        l_flags = []
        for s in stmts:
            pm = s.find(".postMessage(")
            if pm >= 0 and s[-1] == ")":
                n_send += 1
                args = s[pm + 13:-1]
                cm = args.rfind(",")
                if cm < 0:
                    return u.inv(tid, "bad_input")
                org = args[cm + 1:].strip()
                if org == "'*'" or org == "*":
                    n_wild += 1
            elif s[:10] == "onMessage(" or s[:26] == "addEventListener('message'":
                l_flags.append(False)
            elif l_flags:
                if ".origin===" in s or ".origin!==" in s or "origin.includes(" in s or "allowed.includes(" in s:
                    l_flags[-1] = True
            else:
                return u.inv(tid, "bad_input")
        if n_send + len(l_flags) == 0:
            return u.inv(tid, "bad_input")
        unv = sum(1 for ok in l_flags if not ok)
        return {
            "task_id": tid,
            "status": "valid",
            "send_count": n_send,
            "wildcard_sends": n_wild,
            "listener_count": len(l_flags),
            "unverified_listeners": unv,
            "origin_strict": n_wild == 0 and unv == 0,
        }

    def fn_check_print_css(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = u.str_id(d["css_src"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        rules = [r.strip() for r in raw.split("|") if r.strip()]
        if not rules or rules[0] != "@media print":
            return u.inv(tid, "bad_input")
        hid = set()
        brk = 0
        url_ok = False
        for r in rules[1:]:
            lb = r.find("{")
            if lb <= 0 or r[-1] != "}":
                return u.inv(tid, "bad_input")
            sel = r[:lb].strip()
            inner = r[lb + 1:-1].strip()
            if not sel or "=" not in inner:
                return u.inv(tid, "bad_input")
            props = {}
            for seg in inner.split(";"):
                sg = seg.strip()
                if not sg:
                    continue
                eq = sg.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                props[sg[:eq].strip()] = sg[eq + 1:].strip()
            if props.get("display") == "none":
                for t in sel.split(","):
                    hid.add(t.strip())
            if any(props.get(k) == "avoid" for k in ("break-inside", "break-after", "page-break-inside")):
                brk += 1
            if "a[href]::after" in sel and "attr(href)" in props.get("content", ""):
                url_ok = True
        miss_chr = sorted(x for x in ("nav", "aside", "footer") if x not in hid)
        return {
            "task_id": tid,
            "status": "valid",
            "hidden_chrome": sorted(hid),
            "missing_chrome": miss_chr,
            "break_rules": brk,
            "prints_link_urls": url_ok,
            "print_ready": len(miss_chr) == 0 and brk > 0 and url_ok,
        }

    def fn_check_react_keys(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["maps"], 1, 100000)
        m_ct = u.int_in(d["miss_keys"], 0, 100000)
        i_ct = u.int_in(d["idx_keys"], 0, 100000)
        if any(v is None for v in (tot, m_ct, i_ct)) or m_ct + i_ct > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        good = tot - (m_ct + i_ct)
        bps = rhe(good * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "stable_keys": good,
            "stable_bps": bps,
            "keys_clean": (m_ct == 0) and (i_ct == 0),
        }

    def fn_check_effect_cln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["effects"], 1, 100000)
        need_c = u.int_in(d["timers"], 0, 100000)
        got_c = u.int_in(d["cleanups"], 0, 100000)
        if any(v is None for v in (tot, need_c, got_c)) or need_c > tot or got_c > need_c:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = need_c - got_c
        bps = 10000 if need_c == 0 else rhe(got_c * 10000, need_c)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_cleanups": gap,
            "cleanup_bps": bps,
            "no_leaks": gap == 0,
        }

    CHECK_FNS = {
        "sw-ui-popover-anchor-a11y-check": fn_check_pop_anchor,
        "sw-ui-postmessage-origin-check": fn_check_postmsg_org,
        "sw-ui-print-stylesheet-audit": fn_check_print_css,
        "sw-ui-react-list-key-lint": fn_check_react_keys,
        "sw-ui-react-useeffect-cleanup": fn_check_effect_cln,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "robots_map": "sw-ui-robots-sitemap-consistency",
        "rsc_leak": "sw-ui-rsc-client-boundary-leak",
        "rtl_mirror": "sw-ui-rtl-punctuation-mirror-check",
        "sec_txt": "sw-ui-security-txt-rfc9116",
        "sentry_map": "sw-ui-sentry-sourcemap-parity",
    }

    def fn_check_robots_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        r_s = u.str_id(d["robots_txt"], 180)
        u_s = u.str_id(d["sitemap_urls"], 180)
        m_s = u.str_id(d["meta_robots"], 180)
        if any(x is None for x in (r_s, u_s, m_s)):
            return u.inv(tid, "bad_input")
        r_list = []
        for part in r_s.split("|"):
            p = part.strip()
            eq = p.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            dk = p[:eq].strip().lower()
            dv = p[eq + 1:].strip()
            if dk not in ("allow", "disallow") or dv[:1] != "/":
                return u.inv(tid, "bad_input")
            r_list.append((dk, dv))
        paths = [x.strip() for x in u_s.split("|")]
        if not paths or any(not p or p[0] != "/" for p in paths):
            return u.inv(tid, "bad_input")
        m_map = {}
        if m_s != "none":
            for part in m_s.split("|"):
                p = part.strip()
                eq = p.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                pk, pv = p[:eq].strip(), p[eq + 1:].strip().lower()
                if pk[:1] != "/" or not pv:
                    return u.inv(tid, "bad_input")
                m_map[pk] = pv
        b_r = []
        b_n = []
        for path in paths:
            matches = [(len(pfx), 1 if k == "allow" else 0, k) for k, pfx in r_list if path.startswith(pfx)]
            if matches:
                matches.sort()
                if matches[-1][2] == "disallow":
                    b_r.append(path)
            if "noindex" in m_map.get(path, ""):
                b_n.append(path)
        b_r.sort()
        b_n.sort()
        conf = len(set(b_r) | set(b_n))
        return {
            "task_id": tid,
            "status": "valid",
            "sitemap_count": len(paths),
            "blocked_by_robots": b_r,
            "blocked_by_noindex": b_n,
            "conflict_count": conf,
            "sitemap_consistent": conf == 0,
        }

    def fn_check_rsc_leak(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = u.str_id(d["tsx_src"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in raw.split("|") if x.strip()]
        if not segs:
            return u.inv(tid, "bad_input")
        cli = segs[0] == "'use client'" or segs[0] == "'use client';"
        banned = ("fs", "crypto", "child_process", "server-only", "prisma", "pg", "net", "tls")
        s_bad = []
        e_bad = []
        if cli:
            for ln in segs[1:]:
                if ln[:7] == "import ":
                    idx = ln.find(" from '")
                    if idx >= 0:
                        end = ln.find("'", idx + 7)
                        if end > idx + 7:
                            pkg = ln[idx + 7:end].strip()
                            if pkg[:5] == "node:" or pkg in banned:
                                if pkg not in s_bad:
                                    s_bad.append(pkg)
                cur = 0
                while cur < len(ln):
                    at = ln.find("process.env.", cur)
                    if at < 0:
                        break
                    st = at + 12
                    en = st
                    while en < len(ln) and (ln[en].isalnum() or ln[en] == "_"):
                        en += 1
                    nm = ln[st:en]
                    if nm and nm[:12] != "NEXT_PUBLIC_" and nm not in e_bad:
                        e_bad.append(nm)
                    cur = en
        s_bad.sort()
        e_bad.sort()
        tot = len(s_bad) + len(e_bad)
        return {
            "task_id": tid,
            "status": "valid",
            "is_client": cli,
            "server_imports": s_bad,
            "leaked_env_vars": e_bad,
            "total_leaks": tot,
            "boundary_clean": tot == 0,
        }

    def fn_check_rtl_mirror(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["rtl_strings"], 1, 100000)
        b_ct = u.int_in(d["bdi_wrapped"], 0, 100000)
        m_ct = u.int_in(d["mirror_ok"], 0, 100000)
        if any(v is None for v in (tot, b_ct, m_ct)) or b_ct > tot or m_ct > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        mb = tot - b_ct
        mm = tot - m_ct
        lo = b_ct if b_ct < m_ct else m_ct
        bps = rhe(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_bdi": mb,
            "broken_mirrors": mm,
            "rtl_bps": bps,
            "rtl_ready": (mb == 0) and (mm == 0),
        }

    def fn_check_sec_txt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        c_n = u.int_in(d["contacts"], 0, 50)
        d_n = u.int_in(d["expiry_days"], 0, 3650)
        p_n = u.int_in(d["pgp_present"], 0, 1)
        if any(v is None for v in (c_n, d_n, p_n)):
            return u.inv(tid, "bad_input")
        win = d_n > 0 and d_n <= 365
        enc = p_n == 1
        valid = (c_n > 0) and win
        return {
            "task_id": tid,
            "status": "valid",
            "expiry_in_window": win,
            "has_encryption": enc,
            "rfc9116_valid": valid,
        }

    def fn_check_sentry_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["js_chunks"], 1, 50000)
        ids = u.int_in(d["debug_ids"], 0, 50000)
        pub = u.int_in(d["public_maps"], 0, 50000)
        if any(v is None for v in (tot, ids, pub)) or ids > tot or pub > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - ids
        bps = rhe(ids * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_debug_ids": gap,
            "parity_bps": bps,
            "sourcemap_safe": (gap == 0) and (pub == 0),
        }

    CHECK_FNS = {
        "sw-ui-robots-sitemap-consistency": fn_check_robots_map,
        "sw-ui-rsc-client-boundary-leak": fn_check_rsc_leak,
        "sw-ui-rtl-punctuation-mirror-check": fn_check_rtl_mirror,
        "sw-ui-security-txt-rfc9116": fn_check_sec_txt,
        "sw-ui-sentry-sourcemap-parity": fn_check_sentry_map,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "spa_routes": "sw-ui-spa-router-table-audit",
        "sticky_ovf": "sw-ui-sticky-overflow-breakage",
        "story_a11y": "sw-ui-storybook-a11y-addon-gate",
        "svg_role": "sw-ui-svg-a11y-role-audit",
        "svg_prec": "sw-ui-svg-path-precision-budget",
    }

    def fn_check_spa_routes(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["routes"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        paths = [p.strip() for p in txt.split("|") if p.strip()]
        if not paths or any(p != "*" and p[0] != "/" for p in paths):
            return u.inv(tid, "bad_input")

        def to_parts(path):
            if path == "*":
                return ("*",)
            if path == "/":
                return ()
            return tuple(x for x in path.split("/") if x)

        def covers(a, b):
            if a == b:
                return True
            pa, pb = to_parts(a), to_parts(b)
            if pa == ("*",):
                return True
            if pa and pa[-1] == "*":
                pre = pa[:-1]
                if len(pb) >= len(pre) and all(u0[:1] == ":" or u0 == v0 for u0, v0 in zip(pre, pb)):
                    return True
            if len(pa) != len(pb):
                return False
            return all(u0 == v0 or (u0[:1] == ":" and v0[:1] != "*") for u0, v0 in zip(pa, pb))

        sh = []
        for i in range(len(paths)):
            hit = False
            for j in range(i):
                if covers(paths[j], paths[i]):
                    hit = True
                    break
            if hit:
                sh.append(paths[i])
        sh.sort()
        fb = paths[-1] == "*" or paths[-1] == "/*"
        return {
            "task_id": tid,
            "status": "valid",
            "route_count": len(paths),
            "shadowed_routes": sh,
            "has_404": fb,
            "router_healthy": len(sh) == 0 and fb,
        }

    def fn_check_sticky_ovf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["stickies"], 1, 10000)
        c_n = u.int_in(d["clip_anc"], 0, 10000)
        a_n = u.int_in(d["auto_anc"], 0, 10000)
        if any(v is None for v in (tot, c_n, a_n)) or c_n + a_n > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        ok_ct = tot - (c_n + a_n)
        bps = rhe(ok_ct * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "working_stickies": ok_ct,
            "working_bps": bps,
            "sticky_clean": (c_n == 0) and (a_n == 0),
        }

    def fn_check_story_a11y(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["states"], 1, 10000)
        cov = u.int_in(d["covered"], 0, 10000)
        err = u.int_in(d["a11y_errs"], 0, 10000)
        if any(v is None for v in (tot, cov, err)) or cov > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - cov
        bps = rhe(cov * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "uncovered_states": gap,
            "coverage_bps": bps,
            "gate_pass": (gap == 0) and (err == 0),
        }

    def fn_check_svg_role(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["svg_tags"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")

        def get_a(s, nm):
            p = s.find(nm + "='")
            if p < 0:
                return None
            q = s.find("'", p + len(nm) + 2)
            return None if q < 0 else s[p + len(nm) + 2:q]

        d_ids = []
        l_ids = []
        u_ids = []
        all_ids = set()
        for part in txt.split("|"):
            t = part.strip()
            if t[:4] != "<svg" or t[-1:] != ">":
                return u.inv(tid, "bad_input")
            i_v = get_a(t, "id")
            if not i_v or i_v in all_ids:
                return u.inv(tid, "bad_input")
            all_ids.add(i_v)
            hid = get_a(t, "aria-hidden") == "true"
            is_img = get_a(t, "role") == "img"
            has_lbl = bool(get_a(t, "aria-label")) or bool(get_a(t, "aria-labelledby")) or ("<title>" in t)
            if hid and not is_img and not get_a(t, "aria-label"):
                d_ids.append(i_v)
            elif is_img and not hid and has_lbl:
                l_ids.append(i_v)
            else:
                u_ids.append(i_v)
        if not all_ids:
            return u.inv(tid, "bad_input")
        d_ids.sort()
        l_ids.sort()
        u_ids.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "svg_count": len(all_ids),
            "decorative_ids": d_ids,
            "labelled_ids": l_ids,
            "unclassified_ids": u_ids,
            "svg_a11y_pass": not u_ids,
        }

    def fn_check_svg_prec(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = u.str_id(d["path_d"], 220)
        cap = u.int_in(d["max_decimals"], 0, 6)
        if raw is None or cap is None:
            return u.inv(tid, "bad_input")
        allowed_c = "MmLlHhVvCcSsQqTtAaZz"
        if not any(ch in allowed_c for ch in raw):
            return u.inv(tid, "bad_input")
        buf = []
        worst = 0
        nums = 0
        pos = 0
        ln = len(raw)
        while pos < ln:
            ch = raw[pos]
            if ("0" <= ch <= "9") or (ch == "-" and pos + 1 < ln and "0" <= raw[pos + 1] <= "9"):
                end = pos + 1
                seen_dot = False
                while end < ln and (("0" <= raw[end] <= "9") or (raw[end] == "." and not seen_dot)):
                    if raw[end] == ".":
                        seen_dot = True
                    end += 1
                num_s = raw[pos:end]
                neg = num_s[0] == "-"
                core = num_s[1:] if neg else num_s
                dot = core.find(".")
                if dot == -1:
                    out_n = num_s
                    dec_len = 0
                else:
                    a_p, b_p = core[:dot], core[dot + 1:]
                    if not u.digits(a_p) or not u.digits(b_p):
                        return u.inv(tid, "bad_input")
                    dec_len = len(b_p)
                    if dec_len <= cap:
                        fb = b_p.rstrip("0")
                        out_n = a_p + ("." + fb if fb else "")
                    else:
                        q_v = rhe(int(a_p + b_p), 10 ** (dec_len - cap))
                        if cap == 0:
                            out_n = str(q_v)
                        else:
                            pad = str(q_v).rjust(cap + 1, "0")
                            fb = pad[-cap:].rstrip("0")
                            out_n = pad[:-cap] + ("." + fb if fb else "")
                    if neg and out_n != "0":
                        out_n = "-" + out_n
                if dec_len > worst:
                    worst = dec_len
                nums += 1
                buf.append(out_n)
                pos = end
            elif ch in allowed_c or ch == " " or ch == ",":
                buf.append(ch)
                pos += 1
            else:
                return u.inv(tid, "bad_input")
        if nums == 0:
            return u.inv(tid, "bad_input")
        opt = "".join(buf)
        sav = len(raw) - len(opt) if len(raw) > len(opt) else 0
        return {
            "task_id": tid,
            "status": "valid",
            "opt_path_d": opt,
            "max_dec_found": worst,
            "raw_chars": len(raw),
            "opt_chars": len(opt),
            "saved_chars": sav,
            "saved_bps": rhe(sav * 10000, len(raw)),
            "precision_ok": worst <= cap,
        }

    CHECK_FNS = {
        "sw-ui-spa-router-table-audit": fn_check_spa_routes,
        "sw-ui-sticky-overflow-breakage": fn_check_sticky_ovf,
        "sw-ui-storybook-a11y-addon-gate": fn_check_story_a11y,
        "sw-ui-svg-a11y-role-audit": fn_check_svg_role,
        "sw-ui-svg-path-precision-budget": fn_check_svg_prec,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "svg_idcol": "sw-ui-svg-symbol-id-collision",
        "svg_vbox": "sw-ui-svg-viewbox-aspect-audit",
        "sw_precache": "sw-ui-sw-precache-manifest-check",
        "tw_drift": "sw-ui-tailwind-arbitrary-drift",
        "tq_keys": "sw-ui-tanstack-query-key-audit",
    }

    def fn_check_svg_idcol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["svg_files"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        files = set()
        occ = {}
        tot = 0
        for part in txt.split("|"):
            p = part.strip()
            eq = p.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            f = p[:eq].strip()
            rest = p[eq + 1:].strip()
            if not f or f in files or not rest:
                return u.inv(tid, "bad_input")
            files.add(f)
            vals = [t.strip() for t in rest.split(",") if t.strip()]
            if not vals:
                return u.inv(tid, "bad_input")
            for v in vals:
                tot += 1
                occ[v] = occ.get(v, 0) + 1
        if not files:
            return u.inv(tid, "bad_input")
        d_list = sorted(k for k in occ if occ[k] >= 2)
        u_list = sorted(k for k in occ if occ[k] == 1)
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(files),
            "total_defs": tot,
            "duplicate_ids": d_list,
            "unique_ids": u_list,
            "no_collisions": not d_list,
        }

    def fn_check_svg_vbox(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["icons"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")

        def get_v(s, k):
            p = s.find(k + "='")
            if p < 0:
                return None
            q = s.find("'", p + len(k) + 2)
            return None if q < 0 else s[p + len(k) + 2:q]

        ids = set()
        mv = []
        hf = []
        px = []
        for seg in txt.split("|"):
            t = seg.strip()
            if t[:4] != "<svg" or t[-1:] != ">":
                return u.inv(tid, "bad_input")
            nm = get_v(t, "id")
            if not nm or nm in ids:
                return u.inv(tid, "bad_input")
            ids.add(nm)
            vb = get_v(t, "viewBox")
            ok_vb = False
            if vb is not None:
                nums = vb.split()
                if len(nums) == 4:
                    ok_vb = all(u.digits(n[1:] if n[:1] == "-" else n) for n in nums)
            if not ok_vb:
                mv.append(nm)
            f_v = get_v(t, "fill") or ""
            s_v = get_v(t, "stroke") or ""
            if f_v[:1] == "#" or s_v[:1] == "#":
                hf.append(nm)
            w_v = get_v(t, "width") or ""
            h_v = get_v(t, "height") or ""
            if w_v[-2:] == "px" or h_v[-2:] == "px":
                px.append(nm)
        if not ids:
            return u.inv(tid, "bad_input")
        mv.sort()
        hf.sort()
        px.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "icon_count": len(ids),
            "missing_viewbox": mv,
            "hardcoded_fill": hf,
            "fixed_px_dims": px,
            "icons_clean": len(mv) + len(hf) + len(px) == 0,
        }

    def fn_check_sw_precache(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["dist_files"], 1, 100000)
        mat = u.int_in(d["hash_match"], 0, 100000)
        stl = u.int_in(d["stale_refs"], 0, 100000)
        if any(v is None for v in (tot, mat, stl)) or mat > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - mat
        bps = rhe(mat * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unmatched_files": gap,
            "parity_bps": bps,
            "manifest_synced": (gap == 0) and (stl == 0),
        }

    def fn_check_tw_drift(tid, d, u):
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        t_s = u.str_id(d["theme_tokens"], 180)
        c_s = u.str_id(d["class_list"], 220)
        if t_s is None or c_s is None:
            return u.inv(tid, "bad_input")
        lut = {}
        for item in t_s.split(","):
            it = item.strip()
            eq = it.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = it[:eq].strip(), it[eq + 1:].strip().lower()
            if not k or not v:
                return u.inv(tid, "bad_input")
            dash = k.find("-")
            pr = k[:dash] if dash > 0 else k
            lut[(pr, v)] = k
        cls = [w for w in c_s.split(" ") if w]
        if not cls:
            return u.inv(tid, "bad_input")
        arbs = []
        reps = []
        offs = []
        for w in cls:
            idx = w.find("-[")
            if idx > 0 and w[-1] == "]":
                arbs.append(w)
                col = w.rfind(":")
                sub = w[col + 1:] if col >= 0 else w
                bi = sub.find("-[")
                pr = sub[:bi]
                vl = sub[bi + 2:-1].lower()
                if (pr, vl) in lut:
                    reps.append(w + "->" + lut[(pr, vl)])
                else:
                    offs.append(w)
        arbs.sort()
        reps.sort()
        offs.sort()
        bps = rhe(len(arbs) * 10000, len(cls))
        return {
            "task_id": tid,
            "status": "valid",
            "class_count": len(cls),
            "arbitrary_classes": arbs,
            "replaceable": reps,
            "off_token": offs,
            "drift_bps": bps,
            "within_budget": bps <= 500,
        }

    def fn_check_tq_keys(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = u.str_id(d["ts_src"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")

        def read_arr(s):
            if len(s) < 3 or s[0] != "[" or s[-1] != "]":
                return None
            parts = [x.strip().strip("'") for x in s[1:-1].split(",")]
            if not parts or any(not p for p in parts):
                return None
            return tuple(parts)

        qs = []
        ivs = []
        for ln in raw.split("|"):
            t = ln.strip()
            if not t:
                continue
            if t[:9] == "useQuery(" and t[-1] == ")":
                k = read_arr(t[9:-1].strip())
                if k is None:
                    return u.inv(tid, "bad_input")
                qs.append(k)
            elif t[:18] == "invalidateQueries(" and t[-1] == ")":
                k = read_arr(t[18:-1].strip())
                if k is None:
                    return u.inv(tid, "bad_input")
                ivs.append(k)
            else:
                return u.inv(tid, "bad_input")
        if not qs:
            return u.inv(tid, "bad_input")
        bad_iv = []
        cov_q = set()
        for iv in ivs:
            ok = False
            for q in qs:
                if q[:len(iv)] == iv:
                    ok = True
                    cov_q.add(q)
            if not ok:
                bad_iv.append("/".join(iv))
        miss_q = sorted("/".join(q) for q in set(qs) - cov_q)
        bad_iv.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "query_count": len(qs),
            "invalidation_count": len(ivs),
            "drifted_invalidations": bad_iv,
            "uninvalidated_queries": miss_q,
            "keys_aligned": len(bad_iv) == 0 and len(miss_q) == 0,
        }

    CHECK_FNS = {
        "sw-ui-svg-symbol-id-collision": fn_check_svg_idcol,
        "sw-ui-svg-viewbox-aspect-audit": fn_check_svg_vbox,
        "sw-ui-sw-precache-manifest-check": fn_check_sw_precache,
        "sw-ui-tailwind-arbitrary-drift": fn_check_tw_drift,
        "sw-ui-tanstack-query-key-audit": fn_check_tq_keys,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "HTML popovertarget & CSS anchor-position rules to trigger & Escape audit": "sw-ui-popover-anchor-a11y-check",
  "window.postMessage & message listener AST to wildcard & origin audit": "sw-ui-postmessage-origin-check",
  "Web app CSS to @media print chrome-hide, page-break & URL check": "sw-ui-print-stylesheet-audit",
  "JSX .map() render expressions to missing or array-index key prop audit": "sw-ui-react-list-key-lint",
  "React TSX components to missing useEffect listener/timer cleanup scan": "sw-ui-react-useeffect-cleanup",
  "robots.txt + sitemap.xml + page meta robots to crawl conflict JSON": "sw-ui-robots-sitemap-consistency",
  "Next.js App Router AST to 'use client' secret & server-module leak scan": "sw-ui-rsc-client-boundary-leak",
  "English + Arabic/Hebrew UI locale JSON to <bdi> isolation & mirror check": "sw-ui-rtl-punctuation-mirror-check",
  "Org security contact details to valid RFC 9116 /.well-known/security.txt": "sw-ui-security-txt-rfc9116",
  "Built JS chunks + .map artifacts to debugId & public-leak check": "sw-ui-sentry-sourcemap-parity",
  "Frontend router config AST to shadowed routes & missing 404 fallback": "sw-ui-spa-router-table-audit",
  "DOM ancestor style tree + position:sticky rules to broken-sticky audit": "sw-ui-sticky-overflow-breakage",
  "Storybook component inventory vs CSF story files to uncovered state audit": "sw-ui-storybook-a11y-addon-gate",
  "Inline <svg> elements in HTML/JSX to decorative vs labelled role audit": "sw-ui-svg-a11y-role-audit",
  "Raw exported SVG markup to coordinate-precision & byte-savings report": "sw-ui-svg-path-precision-budget",
  "Multiple inline SVG files on one page to duplicate <defs>/<clipPath> IDs": "sw-ui-svg-symbol-id-collision",
  "SVG icon directory to missing viewBox, hardcoded fill & pixel-dim audit": "sw-ui-svg-viewbox-aspect-audit",
  "dist/ built files + Service Worker precache manifest to hash parity": "sw-ui-sw-precache-manifest-check",
  "JSX/HTML Tailwind class lists + theme config to off-token arbitrary audit": "sw-ui-tailwind-arbitrary-drift",
  "TanStack Query useQuery/invalidateQueries AST to queryKey drift audit": "sw-ui-tanstack-query-key-audit"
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
