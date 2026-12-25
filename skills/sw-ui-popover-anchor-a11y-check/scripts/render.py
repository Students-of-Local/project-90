#!/usr/bin/env python3
"""Deterministic renderer for sw-ui-popover-anchor-a11y-check."""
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
import sys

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

    def fn_render_pop_anchor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        hp = u.str_id(d["html_pop"], 220)
        ca = u.str_id(d["css_anchor"], 160)
        if hp is None or ca is None:
            return u.inv(tid, "bad_input")

        def get_attr(tag, name):
            pat = name + "='"
            i = tag.find(pat)
            if i == -1:
                return None
            j = tag.find("'", i + len(pat))
            return tag[i + len(pat):j] if j != -1 else None

        triggers = set()
        popovers = {}
        for seg in hp.split("|"):
            s = seg.strip()
            if len(s) < 3 or not s.startswith("<") or not s.endswith(">"):
                return u.inv(tid, "bad_input")
            pt = get_attr(s, "popovertarget")
            if pt is not None:
                if not pt:
                    return u.inv(tid, "bad_input")
                triggers.add(pt)
            pv = get_attr(s, "popover")
            if pv is not None:
                pid = get_attr(s, "id")
                if not pid or pv not in ("auto", "manual"):
                    return u.inv(tid, "bad_input")
                esc = get_attr(s, "data-esc") == "1"
                popovers[pid] = (pv, esc)
        if not popovers:
            return u.inv(tid, "bad_input")
        anchor_defs = set()
        anchor_refs = set()
        for seg in ca.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if k == "anchor-name" and v.startswith("--"):
                anchor_defs.add(v)
            elif k == "position-anchor" and v.startswith("--"):
                anchor_refs.add(v)
            else:
                return u.inv(tid, "bad_input")
        orphan_tr = sorted(t for t in triggers if t not in popovers)
        untrig = sorted(p for p in popovers if p not in triggers)
        man_no_esc = sorted(p for p, (mode, esc) in popovers.items() if mode == "manual" and not esc)
        bad_anc = sorted(r for r in anchor_refs if r not in anchor_defs)
        return {
            "task_id": tid,
            "status": "valid",
            "popover_count": len(popovers),
            "orphan_triggers": orphan_tr,
            "untriggered_popovers": untrig,
            "manual_no_esc": man_no_esc,
            "anchor_mismatch": bad_anc,
            "popover_pass": (not orphan_tr) and (not untrig) and (not man_no_esc) and (not bad_anc),
        }

    def fn_render_postmsg_org(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        src = u.str_id(d["js_src"], 220)
        if src is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in src.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        sends = 0
        wilds = 0
        listeners = 0
        unverified = 0
        in_listener = False
        cur_verified = False
        for ln in lines:
            if ".postMessage(" in ln and ln.endswith(")"):
                sends += 1
                inside = ln[ln.find(".postMessage(") + len(".postMessage("):-1]
                if "," not in inside:
                    return u.inv(tid, "bad_input")
                target_org = inside.rsplit(",", 1)[1].strip()
                if target_org in ("'*'", "*"):
                    wilds += 1
            elif ln.startswith("onMessage(") or ln.startswith("addEventListener('message'"):
                if in_listener and not cur_verified:
                    unverified += 1
                listeners += 1
                in_listener = True
                cur_verified = False
            elif in_listener:
                if ".origin===" in ln or ".origin!==" in ln or "origin.includes(" in ln or "allowed.includes(" in ln:
                    cur_verified = True
            else:
                return u.inv(tid, "bad_input")
        if in_listener and not cur_verified:
            unverified += 1
        if sends + listeners == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "send_count": sends,
            "wildcard_sends": wilds,
            "listener_count": listeners,
            "unverified_listeners": unverified,
            "origin_strict": wilds == 0 and unverified == 0,
        }

    def fn_render_print_css(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        src = u.str_id(d["css_src"], 220)
        if src is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in src.split("|") if ln.strip()]
        if not lines or lines[0] != "@media print":
            return u.inv(tid, "bad_input")
        req_chrome = ("nav", "aside", "footer")
        hidden = set()
        breaks = 0
        prints_urls = False
        for ln in lines[1:]:
            if "{" not in ln or not ln.endswith("}"):
                return u.inv(tid, "bad_input")
            sel, body = ln[:-1].split("{", 1)
            sel = sel.strip()
            if not sel or "=" not in body:
                return u.inv(tid, "bad_input")
            decls = {}
            for part in body.split(";"):
                p = part.strip()
                if not p:
                    continue
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                pk, pv = p.split("=", 1)
                pk, pv = pk.strip(), pv.strip()
                if not pk:
                    return u.inv(tid, "bad_input")
                decls[pk] = pv
            if decls.get("display") == "none":
                for s in sel.split(","):
                    hidden.add(s.strip())
            if decls.get("break-inside") == "avoid" or decls.get("break-after") == "avoid" or decls.get("page-break-inside") == "avoid":
                breaks += 1
            if "a[href]::after" in sel and "attr(href)" in decls.get("content", ""):
                prints_urls = True
        miss_c = sorted(c for c in req_chrome if c not in hidden)
        return {
            "task_id": tid,
            "status": "valid",
            "hidden_chrome": sorted(hidden),
            "missing_chrome": miss_c,
            "break_rules": breaks,
            "prints_link_urls": prints_urls,
            "print_ready": (not miss_c) and breaks >= 1 and prints_urls,
        }

    def fn_render_react_keys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        mp = u.int_in(d["maps"], 1, 100000)
        mk = u.int_in(d["miss_keys"], 0, 100000)
        ik = u.int_in(d["idx_keys"], 0, 100000)
        if None in (mp, mk, ik) or mk + ik > mp:
            return u.inv(tid, "bad_input")
        stable = mp - mk - ik
        stable_bps = u.div_he(stable * 10000, mp)
        return {
            "task_id": tid,
            "status": "valid",
            "stable_keys": stable,
            "stable_bps": stable_bps,
            "keys_clean": mk == 0 and ik == 0,
        }

    def fn_render_effect_cln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ef = u.int_in(d["effects"], 1, 100000)
        tm = u.int_in(d["timers"], 0, 100000)
        cl = u.int_in(d["cleanups"], 0, 100000)
        if None in (ef, tm, cl) or tm > ef or cl > tm:
            return u.inv(tid, "bad_input")
        missing_cln = tm - cl
        cln_bps = 10000 if tm == 0 else u.div_he(cl * 10000, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_cleanups": missing_cln,
            "cleanup_bps": cln_bps,
            "no_leaks": missing_cln == 0,
        }

    RENDER_FNS = {
        "sw-ui-popover-anchor-a11y-check": fn_render_pop_anchor,
        "sw-ui-postmessage-origin-check": fn_render_postmsg_org,
        "sw-ui-print-stylesheet-audit": fn_render_print_css,
        "sw-ui-react-list-key-lint": fn_render_react_keys,
        "sw-ui-react-useeffect-cleanup": fn_render_effect_cln,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "robots_map": "sw-ui-robots-sitemap-consistency",
        "rsc_leak": "sw-ui-rsc-client-boundary-leak",
        "rtl_mirror": "sw-ui-rtl-punctuation-mirror-check",
        "sec_txt": "sw-ui-security-txt-rfc9116",
        "sentry_map": "sw-ui-sentry-sourcemap-parity",
    }

    def fn_render_robots_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rb = u.str_id(d["robots_txt"], 180)
        sm = u.str_id(d["sitemap_urls"], 180)
        mr = u.str_id(d["meta_robots"], 180)
        if None in (rb, sm, mr):
            return u.inv(tid, "bad_input")
        rules = []
        for seg in rb.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip().lower(), v.strip()
            if k not in ("allow", "disallow") or not v.startswith("/"):
                return u.inv(tid, "bad_input")
            rules.append((k, v))
        urls = []
        for seg in sm.split("|"):
            s = seg.strip()
            if not s or not s.startswith("/"):
                return u.inv(tid, "bad_input")
            urls.append(s)
        if not urls:
            return u.inv(tid, "bad_input")
        meta = {}
        if mr != "none":
            for seg in mr.split("|"):
                s = seg.strip()
                if not s or "=" not in s:
                    return u.inv(tid, "bad_input")
                p, dirv = s.split("=", 1)
                p, dirv = p.strip(), dirv.strip().lower()
                if not p.startswith("/") or not dirv:
                    return u.inv(tid, "bad_input")
                meta[p] = dirv
        blocked_rob = []
        blocked_noi = []
        for url in urls:
            best_len = -1
            best_kind = "allow"
            for kind, pfx in rules:
                if url.startswith(pfx):
                    if len(pfx) > best_len or (len(pfx) == best_len and kind == "allow"):
                        best_len = len(pfx)
                        best_kind = kind
            if best_kind == "disallow":
                blocked_rob.append(url)
            if "noindex" in meta.get(url, ""):
                blocked_noi.append(url)
        blocked_rob.sort()
        blocked_noi.sort()
        conflicts = len(set(blocked_rob) | set(blocked_noi))
        return {
            "task_id": tid,
            "status": "valid",
            "sitemap_count": len(urls),
            "blocked_by_robots": blocked_rob,
            "blocked_by_noindex": blocked_noi,
            "conflict_count": conflicts,
            "sitemap_consistent": conflicts == 0,
        }

    def fn_render_rsc_leak(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        src = u.str_id(d["tsx_src"], 220)
        if src is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in src.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        is_client = lines[0] in ("'use client'", "'use client';")
        srv_mods = {"fs", "crypto", "child_process", "server-only", "prisma", "pg", "net", "tls"}
        srv_hits = set()
        env_hits = set()
        if is_client:
            for ln in lines[1:]:
                if ln.startswith("import ") and " from '" in ln:
                    i = ln.find(" from '") + 7
                    j = ln.find("'", i)
                    if j > i:
                        mod = ln[i:j].strip()
                        if mod.startswith("node:") or mod in srv_mods:
                            srv_hits.add(mod)
                pos = 0
                while True:
                    p = ln.find("process.env.", pos)
                    if p == -1:
                        break
                    k0 = p + 12
                    k1 = k0
                    while k1 < len(ln) and (ln[k1].isalnum() or ln[k1] == "_"):
                        k1 += 1
                    var = ln[k0:k1]
                    if var and not var.startswith("NEXT_PUBLIC_"):
                        env_hits.add(var)
                    pos = k1
        s_list = sorted(srv_hits)
        e_list = sorted(env_hits)
        tot = len(s_list) + len(e_list)
        return {
            "task_id": tid,
            "status": "valid",
            "is_client": is_client,
            "server_imports": s_list,
            "leaked_env_vars": e_list,
            "total_leaks": tot,
            "boundary_clean": tot == 0,
        }

    def fn_render_rtl_mirror(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rs = u.int_in(d["rtl_strings"], 1, 100000)
        bw = u.int_in(d["bdi_wrapped"], 0, 100000)
        mo = u.int_in(d["mirror_ok"], 0, 100000)
        if None in (rs, bw, mo) or bw > rs or mo > rs:
            return u.inv(tid, "bad_input")
        miss_bdi = rs - bw
        miss_mir = rs - mo
        rtl_bps = u.div_he(min(bw, mo) * 10000, rs)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_bdi": miss_bdi,
            "broken_mirrors": miss_mir,
            "rtl_bps": rtl_bps,
            "rtl_ready": miss_bdi == 0 and miss_mir == 0,
        }

    def fn_render_sec_txt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ct = u.int_in(d["contacts"], 0, 50)
        ex = u.int_in(d["expiry_days"], 0, 3650)
        pg = u.int_in(d["pgp_present"], 0, 1)
        if None in (ct, ex, pg):
            return u.inv(tid, "bad_input")
        exp_ok = 1 <= ex <= 365
        rfc_ok = ct >= 1 and exp_ok
        return {
            "task_id": tid,
            "status": "valid",
            "expiry_in_window": exp_ok,
            "has_encryption": pg == 1,
            "rfc9116_valid": rfc_ok,
        }

    def fn_render_sentry_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        jc = u.int_in(d["js_chunks"], 1, 50000)
        di = u.int_in(d["debug_ids"], 0, 50000)
        pm = u.int_in(d["public_maps"], 0, 50000)
        if None in (jc, di, pm) or di > jc or pm > jc:
            return u.inv(tid, "bad_input")
        miss_id = jc - di
        parity_bps = u.div_he(di * 10000, jc)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_debug_ids": miss_id,
            "parity_bps": parity_bps,
            "sourcemap_safe": miss_id == 0 and pm == 0,
        }

    RENDER_FNS = {
        "sw-ui-robots-sitemap-consistency": fn_render_robots_map,
        "sw-ui-rsc-client-boundary-leak": fn_render_rsc_leak,
        "sw-ui-rtl-punctuation-mirror-check": fn_render_rtl_mirror,
        "sw-ui-security-txt-rfc9116": fn_render_sec_txt,
        "sw-ui-sentry-sourcemap-parity": fn_render_sentry_map,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "spa_routes": "sw-ui-spa-router-table-audit",
        "sticky_ovf": "sw-ui-sticky-overflow-breakage",
        "story_a11y": "sw-ui-storybook-a11y-addon-gate",
        "svg_role": "sw-ui-svg-a11y-role-audit",
        "svg_prec": "sw-ui-svg-path-precision-budget",
    }

    def fn_render_spa_routes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["routes"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        rlist = [r.strip() for r in raw.split("|") if r.strip()]
        if not rlist:
            return u.inv(tid, "bad_input")
        for r in rlist:
            if r != "*" and not r.startswith("/"):
                return u.inv(tid, "bad_input")

        def segs(p):
            if p == "*":
                return ["*"]
            if p == "/":
                return []
            return [s for s in p.strip("/").split("/") if s]

        def shadows(earlier, later):
            if earlier == later:
                return True
            ea, lb = segs(earlier), segs(later)
            if ea == ["*"]:
                return True
            if ea and ea[-1] == "*":
                pfx = ea[:-1]
                if len(lb) >= len(pfx):
                    ok = True
                    for x, y in zip(pfx, lb):
                        if not (x.startswith(":") or x == y):
                            ok = False
                            break
                    if ok:
                        return True
            if len(ea) != len(lb):
                return False
            for x, y in zip(ea, lb):
                if x == y:
                    continue
                if x.startswith(":") and not y.startswith("*"):
                    continue
                return False
            return True

        shadowed = []
        for idx, r in enumerate(rlist):
            if any(shadows(rlist[j], r) for j in range(idx)):
                shadowed.append(r)
        has_404 = rlist[-1] in ("*", "/*")
        shadowed.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "route_count": len(rlist),
            "shadowed_routes": shadowed,
            "has_404": has_404,
            "router_healthy": (not shadowed) and has_404,
        }

    def fn_render_sticky_ovf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        st = u.int_in(d["stickies"], 1, 10000)
        cl = u.int_in(d["clip_anc"], 0, 10000)
        au = u.int_in(d["auto_anc"], 0, 10000)
        if None in (st, cl, au) or cl + au > st:
            return u.inv(tid, "bad_input")
        working = st - cl - au
        work_bps = u.div_he(working * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "working_stickies": working,
            "working_bps": work_bps,
            "sticky_clean": cl == 0 and au == 0,
        }

    def fn_render_story_a11y(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        st = u.int_in(d["states"], 1, 10000)
        cv = u.int_in(d["covered"], 0, 10000)
        ae = u.int_in(d["a11y_errs"], 0, 10000)
        if None in (st, cv, ae) or cv > st:
            return u.inv(tid, "bad_input")
        uncovered = st - cv
        cov_bps = u.div_he(cv * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "uncovered_states": uncovered,
            "coverage_bps": cov_bps,
            "gate_pass": uncovered == 0 and ae == 0,
        }

    def fn_render_svg_role(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["svg_tags"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")

        def attr(tag, k):
            tok = k + "='"
            i = tag.find(tok)
            if i == -1:
                return None
            j = tag.find("'", i + len(tok))
            return tag[i + len(tok):j] if j != -1 else None

        dec = []
        lbl = []
        bad = []
        seen = set()
        for seg in raw.split("|"):
            s = seg.strip()
            if not s.startswith("<svg") or not s.endswith(">"):
                return u.inv(tid, "bad_input")
            sid = attr(s, "id")
            if not sid or sid in seen:
                return u.inv(tid, "bad_input")
            seen.add(sid)
            ah = attr(s, "aria-hidden")
            rl = attr(s, "role")
            al = attr(s, "aria-label")
            alb = attr(s, "aria-labelledby")
            has_title = "<title>" in s
            if ah == "true" and rl != "img" and not al:
                dec.append(sid)
            elif rl == "img" and ah != "true" and (bool(al) or bool(alb) or has_title):
                lbl.append(sid)
            else:
                bad.append(sid)
        if not seen:
            return u.inv(tid, "bad_input")
        dec.sort()
        lbl.sort()
        bad.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "svg_count": len(seen),
            "decorative_ids": dec,
            "labelled_ids": lbl,
            "unclassified_ids": bad,
            "svg_a11y_pass": len(bad) == 0,
        }

    def fn_render_svg_prec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pd = u.str_id(d["path_d"], 220)
        md = u.int_in(d["max_decimals"], 0, 6)
        if pd is None or md is None:
            return u.inv(tid, "bad_input")
        cmds = set("MmLlHhVvCcSsQqTtAaZz")
        if not any(c in cmds for c in pd):
            return u.inv(tid, "bad_input")

        def round_dec_str(tok, max_d):
            neg = tok.startswith("-")
            body = tok[1:] if neg else tok
            if "." not in body:
                return tok, 0
            ip, fp = body.split(".", 1)
            if not ip:
                ip = "0"
            if not u.digits(ip) or not u.digits(fp):
                return None, -1
            dec_n = len(fp)
            if dec_n <= max_d:
                cleaned_fp = fp.rstrip("0")
                res = ip + (("." + cleaned_fp) if cleaned_fp else "")
                return ("-" + res if neg and res != "0" else res), dec_n
            scale = 10 ** (dec_n - max_d)
            val = int(ip + fp)
            q = u.div_he(val, scale)
            if max_d == 0:
                res = str(q)
            else:
                s_q = str(q).rjust(max_d + 1, "0")
                ni, nf = s_q[:-max_d], s_q[-max_d:].rstrip("0")
                res = ni + (("." + nf) if nf else "")
            return ("-" + res if neg and res != "0" else res), dec_n

        out_parts = []
        max_dec = 0
        num_cnt = 0
        i = 0
        n = len(pd)
        while i < n:
            c = pd[i]
            if ("0" <= c <= "9") or (c == "-" and i + 1 < n and ("0" <= pd[i + 1] <= "9")):
                j = i + 1
                dots = 0
                while j < n and (("0" <= pd[j] <= "9") or (pd[j] == "." and dots == 0)):
                    if pd[j] == ".":
                        dots += 1
                    j += 1
                tok = pd[i:j]
                rtok, dn = round_dec_str(tok, md)
                if rtok is None:
                    return u.inv(tid, "bad_input")
                if dn > max_dec:
                    max_dec = dn
                num_cnt += 1
                out_parts.append(rtok)
                i = j
            elif c in cmds or c in " ,":
                out_parts.append(c)
                i += 1
            else:
                return u.inv(tid, "bad_input")
        if num_cnt == 0:
            return u.inv(tid, "bad_input")
        opt_d = "".join(out_parts)
        raw_c = len(pd)
        opt_c = len(opt_d)
        saved = max(0, raw_c - opt_c)
        sbps = u.div_he(saved * 10000, raw_c)
        return {
            "task_id": tid,
            "status": "valid",
            "opt_path_d": opt_d,
            "max_dec_found": max_dec,
            "raw_chars": raw_c,
            "opt_chars": opt_c,
            "saved_chars": saved,
            "saved_bps": sbps,
            "precision_ok": max_dec <= md,
        }

    RENDER_FNS = {
        "sw-ui-spa-router-table-audit": fn_render_spa_routes,
        "sw-ui-sticky-overflow-breakage": fn_render_sticky_ovf,
        "sw-ui-storybook-a11y-addon-gate": fn_render_story_a11y,
        "sw-ui-svg-a11y-role-audit": fn_render_svg_role,
        "sw-ui-svg-path-precision-budget": fn_render_svg_prec,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "svg_idcol": "sw-ui-svg-symbol-id-collision",
        "svg_vbox": "sw-ui-svg-viewbox-aspect-audit",
        "sw_precache": "sw-ui-sw-precache-manifest-check",
        "tw_drift": "sw-ui-tailwind-arbitrary-drift",
        "tq_keys": "sw-ui-tanstack-query-key-audit",
    }

    def fn_render_svg_idcol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["svg_files"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        seen_files = set()
        id_counts = {}
        total_defs = 0
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            fn, ids_s = s.split("=", 1)
            fn = fn.strip()
            if not fn or fn in seen_files:
                return u.inv(tid, "bad_input")
            seen_files.add(fn)
            ids = [x.strip() for x in ids_s.split(",") if x.strip()]
            if not ids:
                return u.inv(tid, "bad_input")
            for i_v in ids:
                total_defs += 1
                id_counts[i_v] = id_counts.get(i_v, 0) + 1
        if not seen_files:
            return u.inv(tid, "bad_input")
        dups = sorted(k for k, v in id_counts.items() if v > 1)
        uniq = sorted(k for k, v in id_counts.items() if v == 1)
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(seen_files),
            "total_defs": total_defs,
            "duplicate_ids": dups,
            "unique_ids": uniq,
            "no_collisions": len(dups) == 0,
        }

    def fn_render_svg_vbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["icons"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")

        def attr(tag, name):
            tok = name + "='"
            i = tag.find(tok)
            if i == -1:
                return None
            j = tag.find("'", i + len(tok))
            return tag[i + len(tok):j] if j != -1 else None

        seen = set()
        miss_vb = []
        hard_f = []
        px_dims = []
        for seg in raw.split("|"):
            s = seg.strip()
            if not s.startswith("<svg") or not s.endswith(">"):
                return u.inv(tid, "bad_input")
            iid = attr(s, "id")
            if not iid or iid in seen:
                return u.inv(tid, "bad_input")
            seen.add(iid)
            vb = attr(s, "viewBox")
            vb_ok = False
            if vb:
                ps = vb.split()
                if len(ps) == 4 and all(u.digits(x[1:] if x.startswith("-") else x) for x in ps):
                    vb_ok = True
            if not vb_ok:
                miss_vb.append(iid)
            fl = attr(s, "fill")
            st = attr(s, "stroke")
            if (fl and fl.startswith("#")) or (st and st.startswith("#")):
                hard_f.append(iid)
            w = attr(s, "width") or ""
            h = attr(s, "height") or ""
            if w.endswith("px") or h.endswith("px"):
                px_dims.append(iid)
        if not seen:
            return u.inv(tid, "bad_input")
        miss_vb.sort()
        hard_f.sort()
        px_dims.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "icon_count": len(seen),
            "missing_viewbox": miss_vb,
            "hardcoded_fill": hard_f,
            "fixed_px_dims": px_dims,
            "icons_clean": (not miss_vb) and (not hard_f) and (not px_dims),
        }

    def fn_render_sw_precache(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        df = u.int_in(d["dist_files"], 1, 100000)
        hm = u.int_in(d["hash_match"], 0, 100000)
        sr = u.int_in(d["stale_refs"], 0, 100000)
        if None in (df, hm, sr) or hm > df:
            return u.inv(tid, "bad_input")
        miss_hash = df - hm
        parity_bps = u.div_he(hm * 10000, df)
        return {
            "task_id": tid,
            "status": "valid",
            "unmatched_files": miss_hash,
            "parity_bps": parity_bps,
            "manifest_synced": miss_hash == 0 and sr == 0,
        }

    def fn_render_tw_drift(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tt = u.str_id(d["theme_tokens"], 180)
        cl = u.str_id(d["class_list"], 220)
        if tt is None or cl is None:
            return u.inv(tid, "bad_input")
        val_to_tok = {}
        for seg in tt.split(","):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            tk, tv = s.split("=", 1)
            tk, tv = tk.strip(), tv.strip().lower()
            if not tk or not tv:
                return u.inv(tid, "bad_input")
            dash = tk.find("-")
            pfx = tk[:dash] if dash > 0 else tk
            val_to_tok[(pfx, tv)] = tk
        classes = [c for c in cl.split(" ") if c]
        if not classes:
            return u.inv(tid, "bad_input")
        arb = []
        repl = []
        off_tok = []
        for c in classes:
            if c.find("-[") > 0 and c.endswith("]"):
                arb.append(c)
                base = c.split(":", -1)[-1] if ":" in c else c
                i = base.find("-[")
                pfx = base[:i]
                val = base[i + 2:-1].lower()
                hit = val_to_tok.get((pfx, val))
                if hit:
                    repl.append(c + "->" + hit)
                else:
                    off_tok.append(c)
        arb.sort()
        repl.sort()
        off_tok.sort()
        dbps = u.div_he(len(arb) * 10000, len(classes))
        return {
            "task_id": tid,
            "status": "valid",
            "class_count": len(classes),
            "arbitrary_classes": arb,
            "replaceable": repl,
            "off_token": off_tok,
            "drift_bps": dbps,
            "within_budget": dbps <= 500,
        }

    def fn_render_tq_keys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        src = u.str_id(d["ts_src"], 220)
        if src is None:
            return u.inv(tid, "bad_input")

        def parse_key_arr(body):
            if not body.startswith("[") or not body.endswith("]"):
                return None
            inner = body[1:-1].strip()
            if not inner:
                return None
            out = []
            for p in inner.split(","):
                ps = p.strip().strip("'")
                if not ps:
                    return None
                out.append(ps)
            return tuple(out)

        queries = []
        invals = []
        for seg in src.split("|"):
            s = seg.strip()
            if not s:
                continue
            if s.startswith("useQuery(") and s.endswith(")"):
                k = parse_key_arr(s[9:-1].strip())
                if k is None:
                    return u.inv(tid, "bad_input")
                queries.append(k)
            elif s.startswith("invalidateQueries(") and s.endswith(")"):
                k = parse_key_arr(s[18:-1].strip())
                if k is None:
                    return u.inv(tid, "bad_input")
                invals.append(k)
            else:
                return u.inv(tid, "bad_input")
        if not queries:
            return u.inv(tid, "bad_input")
        drifted = []
        matched_q = set()
        for iv in invals:
            hit = False
            for q in queries:
                if len(iv) <= len(q) and q[:len(iv)] == iv:
                    hit = True
                    matched_q.add(q)
            if not hit:
                drifted.append("/".join(iv))
        uninv = sorted("/".join(q) for q in set(queries) if q not in matched_q)
        drifted.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "query_count": len(queries),
            "invalidation_count": len(invals),
            "drifted_invalidations": drifted,
            "uninvalidated_queries": uninv,
            "keys_aligned": (not drifted) and (not uninv),
        }

    RENDER_FNS = {
        "sw-ui-svg-symbol-id-collision": fn_render_svg_idcol,
        "sw-ui-svg-viewbox-aspect-audit": fn_render_svg_vbox,
        "sw-ui-sw-precache-manifest-check": fn_render_sw_precache,
        "sw-ui-tailwind-arbitrary-drift": fn_render_tw_drift,
        "sw-ui-tanstack-query-key-audit": fn_render_tq_keys,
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
