#!/usr/bin/env python3
"""Clean-room independent verifier for sw-ui-fetch-abort-signal-audit."""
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
  "sw-ui-fetch-abort-signal-audit": "sw-ui-fetch-abort-signal-audit",
  "sw-ui-focus-outline-suppression": "sw-ui-focus-outline-suppression",
  "sw-ui-font-subset-unicode-range": "sw-ui-font-subset-unicode-range",
  "sw-ui-form-error-summary-a11y": "sw-ui-form-error-summary-a11y",
  "sw-ui-form-fieldset-autocomplete": "sw-ui-form-fieldset-autocomplete",
  "sw-ui-form-zod-html-attr-sync": "sw-ui-form-zod-html-attr-sync",
  "sw-ui-head-render-blocking-audit": "sw-ui-head-render-blocking-audit",
  "sw-ui-heading-text-seo-audit": "sw-ui-heading-text-seo-audit",
  "sw-ui-hreflang-canonical-audit": "sw-ui-hreflang-canonical-audit",
  "sw-ui-html-landmark-audit": "sw-ui-html-landmark-audit",
  "sw-ui-html-time-datetime-lint": "sw-ui-html-time-datetime-lint",
  "sw-ui-i18n-intl-hardcode-scan": "sw-ui-i18n-intl-hardcode-scan",
  "sw-ui-iframe-sandbox-audit": "sw-ui-iframe-sandbox-audit",
  "sw-ui-importmap-sri-verify": "sw-ui-importmap-sri-verify",
  "sw-ui-inline-script-csp-extract": "sw-ui-inline-script-csp-extract",
  "sw-ui-keyboard-shortcut-conflicts": "sw-ui-keyboard-shortcut-conflicts",
  "sw-ui-live-region-a11y-audit": "sw-ui-live-region-a11y-audit",
  "sw-ui-lottie-web-compat-lint": "sw-ui-lottie-web-compat-lint",
  "sw-ui-microfrontend-shared-deps": "sw-ui-microfrontend-shared-deps",
  "sw-ui-picture-source-mime-order": "sw-ui-picture-source-mime-order"
}
REQ_FIELDS = {
  "sw-ui-fetch-abort-signal-audit": [
    "effects",
    "aborted",
    "leaks"
  ],
  "sw-ui-focus-outline-suppression": [
    "rules",
    "suppressed",
    "vis_fallbacks"
  ],
  "sw-ui-font-subset-unicode-range": [
    "css_raw",
    "used_glyphs",
    "woff_kb"
  ],
  "sw-ui-form-error-summary-a11y": [
    "errors",
    "aria_bad",
    "focus_links"
  ],
  "sw-ui-form-fieldset-autocomplete": [
    "form_html"
  ],
  "sw-ui-form-zod-html-attr-sync": [
    "fields",
    "synced",
    "drifted"
  ],
  "sw-ui-head-render-blocking-audit": [
    "head_html"
  ],
  "sw-ui-heading-text-seo-audit": [
    "doc_html"
  ],
  "sw-ui-hreflang-canonical-audit": [
    "page_a",
    "page_b"
  ],
  "sw-ui-html-landmark-audit": [
    "page_html"
  ],
  "sw-ui-html-time-datetime-lint": [
    "html_raw"
  ],
  "sw-ui-i18n-intl-hardcode-scan": [
    "code_raw"
  ],
  "sw-ui-iframe-sandbox-audit": [
    "html_raw"
  ],
  "sw-ui-importmap-sri-verify": [
    "imports_raw",
    "integrity_raw"
  ],
  "sw-ui-inline-script-csp-extract": [
    "html_raw"
  ],
  "sw-ui-keyboard-shortcut-conflicts": [
    "bindings",
    "os_clash",
    "dup_chords"
  ],
  "sw-ui-live-region-a11y-audit": [
    "regions",
    "polite_ok",
    "assertive_n"
  ],
  "sw-ui-lottie-web-compat-lint": [
    "fps",
    "miss_assets",
    "expr_nodes"
  ],
  "sw-ui-microfrontend-shared-deps": [
    "remotes",
    "singletons",
    "drift_deps"
  ],
  "sw-ui-picture-source-mime-order": [
    "pictures",
    "ordered_ok",
    "alt_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-ui-fetch-abort-signal-audit": [
    "aborted",
    "effects",
    "leaks"
  ],
  "sw-ui-focus-outline-suppression": [
    "rules",
    "suppressed",
    "vis_fallbacks"
  ],
  "sw-ui-font-subset-unicode-range": [
    "css_raw",
    "used_glyphs",
    "woff_kb"
  ],
  "sw-ui-form-error-summary-a11y": [
    "aria_bad",
    "errors",
    "focus_links"
  ],
  "sw-ui-form-fieldset-autocomplete": [
    "form_html"
  ],
  "sw-ui-form-zod-html-attr-sync": [
    "drifted",
    "fields",
    "synced"
  ],
  "sw-ui-head-render-blocking-audit": [
    "head_html"
  ],
  "sw-ui-heading-text-seo-audit": [
    "doc_html"
  ],
  "sw-ui-hreflang-canonical-audit": [
    "page_a",
    "page_b"
  ],
  "sw-ui-html-landmark-audit": [
    "page_html"
  ],
  "sw-ui-html-time-datetime-lint": [
    "html_raw"
  ],
  "sw-ui-i18n-intl-hardcode-scan": [
    "code_raw"
  ],
  "sw-ui-iframe-sandbox-audit": [
    "html_raw"
  ],
  "sw-ui-importmap-sri-verify": [
    "imports_raw",
    "integrity_raw"
  ],
  "sw-ui-inline-script-csp-extract": [
    "html_raw"
  ],
  "sw-ui-keyboard-shortcut-conflicts": [
    "bindings",
    "dup_chords",
    "os_clash"
  ],
  "sw-ui-live-region-a11y-audit": [
    "assertive_n",
    "polite_ok",
    "regions"
  ],
  "sw-ui-lottie-web-compat-lint": [
    "expr_nodes",
    "fps",
    "miss_assets"
  ],
  "sw-ui-microfrontend-shared-deps": [
    "drift_deps",
    "remotes",
    "singletons"
  ],
  "sw-ui-picture-source-mime-order": [
    "alt_ok",
    "ordered_ok",
    "pictures"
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


_B64_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


def _strict_b64_bytes(dig: str) -> int | None:
    size = len(dig)
    if size < 4 or (size % 4) != 0:
        return None
    eq_cnt = 0
    while eq_cnt < 2 and dig[size - 1 - eq_cnt] == "=":
        eq_cnt += 1
    payload = dig[:size - eq_cnt]
    if not payload:
        return None
    last_val = 0
    for ch in payload:
        pos = _B64_CHARS.find(ch)
        if pos < 0:
            return None
        last_val = pos
    if eq_cnt == 1 and (last_val % 4) != 0:
        return None
    if eq_cnt == 2 and (last_val % 16) != 0:
        return None
    return (size // 4) * 3 - eq_cnt


def _tokenize_html(src: str, *, capture_script: bool = False) -> list[dict[str, Any]] | None:
    out: list[dict[str, Any]] = []
    cur = 0
    limit = len(src)
    folded = src.lower() if capture_script else ""
    while cur < limit:
        a = src.find("<", cur)
        if a == -1:
            break
        if src[a:a + 4] == "<!--":
            end_c = src.find("-->", a + 4)
            if end_c == -1:
                return None
            cur = end_c + 3
            continue
        idx = a + 1
        if idx >= limit:
            return None
        if src[idx] == "!":
            end_d = src.find(">", idx + 1)
            if end_d == -1:
                return None
            cur = end_d + 1
            continue
        if src[idx] == "/":
            end_t = src.find(">", idx + 1)
            if end_t == -1:
                return None
            cname = src[idx + 1:end_t].strip().lower()
            if not cname or any(ch.isspace() for ch in cname):
                return None
            out.append({"kind": "end", "name": cname, "self_close": False, "attrs": {}, "start": a, "end": end_t + 1})
            cur = end_t + 1
            continue
        while idx < limit and src[idx].isspace():
            idx += 1
        if idx >= limit or src[idx] == ">":
            return None
        ns = idx
        while idx < limit and not src[idx].isspace() and src[idx] not in "/>":
            idx += 1
        tname = src[ns:idx].lower()
        if not tname:
            return None
        amap: dict[str, str] = {}
        sc = False
        b = -1
        while True:
            while idx < limit and src[idx].isspace():
                idx += 1
            if idx >= limit:
                return None
            ch = src[idx]
            if ch == ">":
                b = idx
                break
            if ch == "/":
                idx += 1
                while idx < limit and src[idx].isspace():
                    idx += 1
                if idx < limit and src[idx] == ">":
                    sc = True
                    b = idx
                    break
                return None
            ks = idx
            while idx < limit and not src[idx].isspace() and src[idx] not in "=/>\"'":
                idx += 1
            if idx == ks:
                return None
            key = src[ks:idx].lower()
            while idx < limit and src[idx].isspace():
                idx += 1
            val = ""
            if idx < limit and src[idx] == "=":
                idx += 1
                while idx < limit and src[idx].isspace():
                    idx += 1
                if idx >= limit:
                    return None
                if src[idx] in ("'", '"'):
                    delim = src[idx]
                    idx += 1
                    endq = src.find(delim, idx)
                    if endq == -1:
                        return None
                    val = src[idx:endq]
                    idx = endq + 1
                else:
                    vs = idx
                    while idx < limit and not src[idx].isspace() and src[idx] != ">":
                        idx += 1
                    val = src[vs:idx]
                    if len(val) > 1 and val[-1] == "/" and idx < limit and src[idx] == ">" and val[0] != "/" and "://" not in val:
                        val = val[:-1]
                        sc = True
            amap[key] = val
        out.append({"kind": "start", "name": tname, "self_close": sc, "attrs": amap, "start": a, "end": b + 1})
        cur = b + 1
        if capture_script and tname == "script" and not sc:
            scan = cur
            end_a = -1
            end_b = -1
            while True:
                hit = folded.find("</script", scan)
                if hit == -1:
                    return None
                k = hit + 8
                while k < limit and src[k].isspace():
                    k += 1
                if k < limit and src[k] == ">":
                    end_a = hit
                    end_b = k
                    break
                scan = hit + 8
            out.append({"kind": "raw_script", "name": src[cur:end_a], "self_close": False, "attrs": {}, "start": cur, "end": end_a})
            out.append({"kind": "end", "name": "script", "self_close": False, "attrs": {}, "start": end_a, "end": end_b + 1})
            cur = end_b + 1
    return out


def _init_b0():
    ROUTES = {
        "fetch_abort": "sw-ui-fetch-abort-signal-audit",
        "focus_outline": "sw-ui-focus-outline-suppression",
        "font_subset": "sw-ui-font-subset-unicode-range",
        "form_errsum": "sw-ui-form-error-summary-a11y",
        "form_autocomp": "sw-ui-form-fieldset-autocomplete",
    }

    def fn_check_fetch_abort(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["effects"], 1, 100000)
        ok_ct = u.int_in(d["aborted"], 0, 100000)
        leak_ct = u.int_in(d["leaks"], 0, 100000)
        if any(v is None for v in (tot, ok_ct, leak_ct)) or ok_ct > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - ok_ct
        bps = rhe(ok_ct * 10000, tot)
        is_ok = (gap == 0) and (leak_ct == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_signals": gap,
            "coverage_bps": bps,
            "teardown_clean": is_ok,
        }

    def fn_check_focus_outline(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        total = u.int_in(d["rules"], 1, 100000)
        none_ct = u.int_in(d["suppressed"], 0, 100000)
        fb_ct = u.int_in(d["vis_fallbacks"], 0, 100000)
        if any(x is None for x in (total, none_ct, fb_ct)) or none_ct > total or fb_ct > none_ct:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        bad = none_ct - fb_ct
        pct = rhe((total - bad) * 10000, total)
        return {
            "task_id": tid,
            "status": "valid",
            "unsafe_rules": bad,
            "focus_safe_bps": pct,
            "a11y_pass": bad == 0,
        }

    def fn_check_font_subset(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["css_raw"]
        use_g = u.int_in(d["used_glyphs"], 1, 200000)
        sz_kb = u.int_in(d["woff_kb"], 1, 50000)
        if type(txt) is not str or not txt.strip() or use_g is None or sz_kb is None:
            return u.inv(tid, "bad_input")
        parts = [s.strip() for s in txt.split("|") if s.strip()]
        if not parts:
            return u.inv(tid, "bad_input")
        errs = set()
        total_cp = 0
        cnt = 0
        hchars = set("0123456789abcdefABCDEF")
        for item in parts:
            if not item[:10].lower() == "@font-face":
                return u.inv(tid, "bad_input")
            ob = item.find("{")
            if ob < 10 or not item.endswith("}"):
                return u.inv(tid, "bad_input")
            inner = item[ob + 1:-1].strip()
            if not inner:
                return u.inv(tid, "bad_input")
            kv = {}
            for piece in inner.split(";"):
                p = piece.strip()
                if not p:
                    continue
                ci = p.find(":")
                if ci <= 0:
                    return u.inv(tid, "bad_input")
                pk = p[:ci].strip().lower()
                pv = p[ci + 1:].strip()
                if not pk or not pv:
                    return u.inv(tid, "bad_input")
                kv[pk] = pv
            if "font-family" not in kv or "src" not in kv:
                return u.inv(tid, "bad_input")
            cnt += 1
            sv = kv["src"].lower()
            if ".woff2" not in sv and "format('woff2')" not in sv and 'format("woff2")' not in sv:
                errs.add("missing_woff2")
            disp = kv.get("font-display", "").lower().strip("'\" ")
            if disp not in ("swap", "optional", "fallback"):
                errs.add("missing_font_display")
            rng = kv.get("unicode-range", "")
            if not rng:
                errs.add("missing_unicode_range")
            else:
                for seg in rng.split(","):
                    s = seg.strip()
                    if len(s) < 3 or s[:2].upper() != "U+":
                        return u.inv(tid, "bad_input")
                    sub = s[2:]
                    if "-" in sub:
                        a, b = sub.split("-", 1)
                        if not (1 <= len(a) <= 6 and 1 <= len(b) <= 6):
                            return u.inv(tid, "bad_input")
                        if not (set(a) <= hchars and set(b) <= hchars):
                            return u.inv(tid, "bad_input")
                        ia, ib = int(a, 16), int(b, 16)
                        if ib < ia or ib > 1114111:
                            return u.inv(tid, "bad_input")
                        total_cp += ib - ia + 1
                    else:
                        if not (1 <= len(sub) <= 6) or not (set(sub) <= hchars):
                            return u.inv(tid, "bad_input")
                        iv = int(sub, 16)
                        if iv > 1114111:
                            return u.inv(tid, "bad_input")
                        total_cp += 1
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        if total_cp > 0:
            if use_g > total_cp:
                return u.inv(tid, "bad_input")
            ubps = rhe(use_g * 10000, total_cp)
            split_f = (sz_kb > 80) and (ubps < 6000)
        else:
            ubps = 0
            split_f = sz_kb > 80
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "face_count": cnt,
            "range_glyphs": total_cp,
            "used_bps": ubps,
            "needs_split": split_f,
            "findings": out_e,
            "subset_pass": (len(out_e) == 0) and (not split_f),
        }

    def fn_check_form_errsum(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        err_n = u.int_in(d["errors"], 1, 10000)
        inv_n = u.int_in(d["aria_bad"], 0, 10000)
        lnk_n = u.int_in(d["focus_links"], 0, 10000)
        if any(v is None for v in (err_n, inv_n, lnk_n)) or inv_n > err_n or lnk_n > err_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        ma = err_n - inv_n
        ml = err_n - lnk_n
        lo = inv_n if inv_n < lnk_n else lnk_n
        wbps = rhe(lo * 10000, err_n)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_aria": ma,
            "missing_links": ml,
            "wired_bps": wbps,
            "summary_valid": (ma == 0) and (ml == 0),
        }

    def fn_check_form_autocomp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        src = d["form_html"]
        if type(src) is not str:
            return u.inv(tid, "bad_input")
        items = _tokenize_html(src)
        if items is None:
            return u.inv(tid, "bad_input")
        saw_open = any(it["kind"] == "start" and it["name"] == "form" for it in items)
        saw_close = any(it["kind"] == "end" and it["name"] == "form" for it in items)
        if not (saw_open and saw_close):
            return u.inv(tid, "bad_input")
        ac_tokens = frozenset((
            "name", "honorific-prefix", "given-name", "additional-name", "family-name",
            "honorific-suffix", "nickname", "email", "username", "new-password",
            "current-password", "one-time-code", "organization-title", "organization",
            "street-address", "address-line1", "address-line2", "address-line3",
            "address-level4", "address-level3", "address-level2", "address-level1",
            "country", "country-name", "postal-code", "cc-name", "cc-given-name",
            "cc-additional-name", "cc-family-name", "cc-number", "cc-exp",
            "cc-exp-month", "cc-exp-year", "cc-csc", "cc-type",
            "transaction-currency", "transaction-amount", "language", "bday",
            "bday-day", "bday-month", "bday-year", "sex", "tel", "tel-country-code",
            "tel-national", "tel-area-code", "tel-local", "tel-local-prefix",
            "tel-local-suffix", "tel-extension", "impp", "url", "photo", "webauthn",
        ))
        stack = []
        errs = set()
        tot = 0
        ung = 0
        bac = 0
        for it in items:
            if it["kind"] == "end":
                if it["name"] == "fieldset":
                    if not stack:
                        return u.inv(tid, "bad_input")
                    if not stack.pop():
                        errs.add("missing_legend")
                continue
            nm = it["name"]
            amap = it["attrs"]
            if nm == "fieldset":
                stack.append(False)
            elif nm == "legend":
                if stack:
                    stack[-1] = True
            elif nm == "input":
                tp = amap.get("type", "text").lower()
                if tp in ("hidden", "submit", "button", "reset"):
                    continue
                tot += 1
                if not stack:
                    ung += 1
                    errs.add("ungrouped_input")
                aval = amap.get("autocomplete", "").strip().lower()
                if not aval:
                    bac += 1
                    errs.add("missing_autocomplete")
                else:
                    ws = aval.split()
                    ok_ac = (len(ws) == 1 and ws[0] in ac_tokens) or (
                        len(ws) == 2 and ws[0] in ("shipping", "billing") and ws[1] in ac_tokens
                    )
                    if not ok_ac:
                        bac += 1
                        errs.add("invalid_autocomplete")
        if stack or tot == 0:
            return u.inv(tid, "bad_input")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "input_count": tot,
            "ungrouped_inputs": ung,
            "bad_autocomplete": bac,
            "findings": out_e,
            "whatwg_ready": len(out_e) == 0,
        }

    CHECK_FNS = {
        "sw-ui-fetch-abort-signal-audit": fn_check_fetch_abort,
        "sw-ui-focus-outline-suppression": fn_check_focus_outline,
        "sw-ui-font-subset-unicode-range": fn_check_font_subset,
        "sw-ui-form-error-summary-a11y": fn_check_form_errsum,
        "sw-ui-form-fieldset-autocomplete": fn_check_form_autocomp,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "zod_sync": "sw-ui-form-zod-html-attr-sync",
        "head_block": "sw-ui-head-render-blocking-audit",
        "heading_seo": "sw-ui-heading-text-seo-audit",
        "hreflang_can": "sw-ui-hreflang-canonical-audit",
        "html_lmark": "sw-ui-html-landmark-audit",
    }

    def fn_check_zod_sync(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["fields"], 1, 10000)
        ok_ct = u.int_in(d["synced"], 0, 10000)
        bad_ct = u.int_in(d["drifted"], 0, 10000)
        if any(v is None for v in (tot, ok_ct, bad_ct)) or ok_ct + bad_ct > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - (ok_ct + bad_ct)
        bps = rhe(ok_ct * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped_fields": rem,
            "sync_bps": bps,
            "schema_in_sync": (bad_ct == 0) and (rem == 0),
        }

    def fn_check_head_block(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = d["head_html"]
        if type(raw) is not str:
            return u.inv(tid, "bad_input")
        items = _tokenize_html(raw)
        if items is None:
            return u.inv(tid, "bad_input")
        if not (any(it["kind"] == "start" and it["name"] == "head" for it in items) and any(it["kind"] == "end" and it["name"] == "head" for it in items)):
            return u.inv(tid, "bad_input")
        cnt = 0
        js_n = 0
        css_n = 0
        errs = set()
        for it in items:
            if it["kind"] != "start":
                continue
            tag = it["name"]
            amap = it["attrs"]
            if tag == "script" and "src" in amap:
                cnt += 1
                tp = amap.get("type", "").lower()
                if ("defer" not in amap) and ("async" not in amap) and (tp != "module"):
                    js_n += 1
                    errs.add("render_blocking_js")
            elif tag == "link":
                rl = amap.get("rel", "").lower()
                if rl == "stylesheet":
                    cnt += 1
                    md = amap.get("media", "all").lower()
                    if md != "print" and "disabled" not in amap:
                        css_n += 1
                elif rl == "preload":
                    cnt += 1
        if cnt == 0:
            return u.inv(tid, "bad_input")
        if css_n > 2:
            errs.add("excess_blocking_css")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        bps = rhe((js_n + css_n) * 10000, cnt)
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "asset_count": cnt,
            "blocking_js": js_n,
            "blocking_css": css_n,
            "blocking_bps": bps,
            "findings": out_e,
            "waterfall_clean": (js_n == 0) and (css_n <= 2),
        }

    def fn_check_heading_seo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = d["doc_html"]
        if type(raw) is not str:
            return u.inv(tid, "bad_input")
        items = _tokenize_html(raw)
        if not items:
            return u.inv(tid, "bad_input")
        opened = ""
        open_end = 0
        t_val = None
        d_val = None
        h1_n = 0
        errs = set()
        for it in items:
            if it["kind"] == "end":
                cn = it["name"]
                if opened == cn:
                    txt = raw[open_end:it["start"]].strip()
                    if cn == "title" and t_val is None:
                        t_val = txt
                    elif cn == "h1":
                        h1_n += 1
                        if not txt:
                            errs.add("empty_h1")
                    opened = ""
                elif cn in ("title", "h1"):
                    return u.inv(tid, "bad_input")
                continue
            tn = it["name"]
            amap = it["attrs"]
            if tn in ("title", "h1") and not it["self_close"]:
                if opened:
                    return u.inv(tid, "bad_input")
                opened = tn
                open_end = it["end"]
            elif tn == "meta":
                if amap.get("name", "").lower() == "description" and d_val is None:
                    d_val = amap.get("content", "").strip()
        if opened:
            return u.inv(tid, "bad_input")
        tl = 0 if t_val is None else len(t_val)
        dl = 0 if d_val is None else len(d_val)
        if tl == 0:
            errs.add("missing_title")
        elif tl < 30:
            errs.add("title_too_short")
        elif tl > 60:
            errs.add("title_too_long")
        if dl == 0:
            errs.add("missing_description")
        elif dl < 120:
            errs.add("desc_too_short")
        elif dl > 160:
            errs.add("desc_too_long")
        if h1_n == 0:
            errs.add("missing_h1")
        elif h1_n > 1:
            errs.add("multiple_h1")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "title_len": tl,
            "desc_len": dl,
            "h1_count": h1_n,
            "findings": out_e,
            "serp_pass": len(out_e) == 0,
        }

    def fn_check_hreflang_can(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sa, sb = d["page_a"], d["page_b"]
        if type(sa) is not str or type(sb) is not str or not sa.strip() or not sb.strip():
            return u.inv(tid, "bad_input")
        chunks = [sa.strip(), sb.strip()]
        pages = {}
        canons = {}
        for ch in chunks:
            ti = ch.find("~")
            if ti <= 4 or not ch.startswith("url="):
                return u.inv(tid, "bad_input")
            u_url = ch[4:ti].strip()
            if not u_url or u_url in pages:
                return u.inv(tid, "bad_input")
            html_s = ch[ti + 1:]
            pages[u_url] = {}
            canons[u_url] = ""
            items = _tokenize_html(html_s)
            if items is None:
                return u.inv(tid, "bad_input")
            for it in items:
                if it["kind"] != "start" or it["name"] != "link":
                    continue
                am = it["attrs"]
                r = am.get("rel", "").lower()
                h = am.get("href", "").strip()
                hl = am.get("hreflang", "").strip().lower()
                if r == "canonical":
                    canons[u_url] = h
                elif r == "alternate" and hl and h:
                    pages[u_url][hl] = h
        errs = set()
        mc = 0
        mr = 0
        for pu, alts in pages.items():
            if canons[pu] != pu:
                mc += 1
                errs.add("bad_canonical")
            if not alts:
                errs.add("missing_hreflang")
            elif pu not in set(alts.values()):
                errs.add("missing_self_hreflang")
            for _, target in alts.items():
                if target in pages and pu not in set(pages[target].values()):
                    mr += 1
                    errs.add("broken_reciprocity")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "page_count": len(pages),
            "missing_canon": mc,
            "missing_recip": mr,
            "findings": out_e,
            "i18n_seo_ok": len(out_e) == 0,
        }

    def fn_check_html_lmark(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = d["page_html"]
        if type(raw) is not str:
            return u.inv(tid, "bad_input")
        items = _tokenize_html(raw)
        if not items:
            return u.inv(tid, "bad_input")
        m_ct = 0
        n_ct = 0
        bad_nav = 0
        m_ids = set()
        anchors = []
        for it in items:
            if it["kind"] != "start":
                continue
            tn = it["name"]
            am = it["attrs"]
            rl = am.get("role", "").lower()
            if tn == "main" or rl == "main":
                m_ct += 1
                if am.get("id"):
                    m_ids.add(am["id"])
            elif tn == "nav" or rl == "navigation":
                n_ct += 1
                if not (am.get("aria-label") or am.get("aria-labelledby")):
                    bad_nav += 1
            elif tn == "a":
                hf = am.get("href", "").strip()
                if len(hf) > 1 and hf[0] == "#":
                    anchors.append(hf[1:])
        ok_skips = 0
        for tg in anchors:
            if tg in m_ids:
                ok_skips += 1
        errs = set()
        if m_ct == 0:
            errs.add("missing_main")
        elif m_ct > 1:
            errs.add("duplicate_main")
        if n_ct > 1 and bad_nav > 0:
            errs.add("unlabeled_multi_nav")
        if ok_skips == 0:
            errs.add("missing_skip_link")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "main_count": m_ct,
            "nav_count": n_ct,
            "valid_skip_links": ok_skips,
            "findings": out_e,
            "landmark_pass": len(out_e) == 0,
        }

    CHECK_FNS = {
        "sw-ui-form-zod-html-attr-sync": fn_check_zod_sync,
        "sw-ui-head-render-blocking-audit": fn_check_head_block,
        "sw-ui-heading-text-seo-audit": fn_check_heading_seo,
        "sw-ui-hreflang-canonical-audit": fn_check_hreflang_can,
        "sw-ui-html-landmark-audit": fn_check_html_lmark,
    }
    return CHECK_FNS


def _init_b2():
    import hashlib

    ROUTES = {
        "time_dt": "sw-ui-html-time-datetime-lint",
        "intl_scan": "sw-ui-i18n-intl-hardcode-scan",
        "iframe_sbx": "sw-ui-iframe-sandbox-audit",
        "import_sri": "sw-ui-importmap-sri-verify",
        "inline_csp": "sw-ui-inline-script-csp-extract",
    }

    def fn_check_time_dt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = d["html_raw"]
        if type(raw) is not str:
            return u.inv(tid, "bad_input")
        items = _tokenize_html(raw)
        if items is None:
            return u.inv(tid, "bad_input")
        def ok_dt(val):
            if not val:
                return False
            if val[0] == "P" and len(val) >= 3:
                sub = val[1:]
                t_mode = False
                digits = 0
                units = 0
                for c in sub:
                    if c == "T":
                        if t_mode or digits > 0:
                            return False
                        t_mode = True
                    elif "0" <= c <= "9":
                        digits += 1
                    elif (not t_mode and c in "YMWD" and digits > 0) or (t_mode and c in "HMS" and digits > 0):
                        digits = 0
                        units += 1
                    else:
                        return False
                return units > 0 and digits == 0
            if len(val) == 7 and val[4] == "-":
                return u.digits(val[:4]) and u.digits(val[5:]) and 1 <= int(val[5:]) <= 12
            if len(val) < 10 or val[4] != "-" or val[7] != "-":
                return False
            y_s, m_s, d_s = val[:4], val[5:7], val[8:10]
            if not (u.digits(y_s) and u.digits(m_s) and u.digits(d_s)):
                return False
            y, m, day = int(y_s), int(m_s), int(d_s)
            if m < 1 or m > 12:
                return False
            leap = (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)
            lim = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[m - 1]
            if day < 1 or day > lim:
                return False
            if len(val) == 10:
                return True
            if val[10] not in ("T", " "):
                return False
            rem = val[11:]
            if rem.endswith("Z"):
                rem = rem[:-1]
            elif len(rem) >= 6 and rem[-6] in "+-" and rem[-3] == ":":
                oh, om = rem[-5:-3], rem[-2:]
                if not (u.digits(oh) and u.digits(om)):
                    return False
                if int(oh) > 23 or int(om) > 59:
                    return False
                rem = rem[:-6]
            segs = rem.split(":")
            if len(segs) not in (2, 3):
                return False
            for sg in segs:
                if len(sg) != 2 or not u.digits(sg):
                    return False
            h_v, mi_v = int(segs[0]), int(segs[1])
            s_v = int(segs[2]) if len(segs) == 3 else 0
            return h_v <= 23 and mi_v <= 59 and s_v <= 59

        tot = 0
        ok_n = 0
        miss_n = 0
        bad_n = 0
        errs = set()
        for it in items:
            if it["kind"] != "start" or it["name"] != "time":
                continue
            tot += 1
            dv = it["attrs"].get("datetime", "").strip()
            if not dv:
                miss_n += 1
                errs.add("missing_datetime")
            elif ok_dt(dv):
                ok_n += 1
            else:
                bad_n += 1
                errs.add("malformed_datetime")
        if tot == 0:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        bps = rhe(ok_n * 10000, tot)
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "tag_count": tot,
            "valid_dt": ok_n,
            "missing_dt": miss_n,
            "malformed_dt": bad_n,
            "valid_bps": bps,
            "findings": out_e,
            "datetime_clean": len(out_e) == 0,
        }

    def fn_check_intl_scan(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        src = d["code_raw"]
        if type(src) is not str or not src.strip():
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in src.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        c_hits = 0
        d_hits = 0
        intl_n = 0
        errs = set()
        c_pats = ("'$'", '"$"', "'EUR'", '"EUR"', "'USD'", '"USD"', "'GBP'", '"GBP"', "'.toFixed(2)'", '".toFixed(2)"', ".toFixed(2)")
        d_pats = (".getMonth()", ".getDate()", "MM/DD/YYYY", "DD/MM/YYYY", "toLocaleDateString('en-US')", 'toLocaleDateString("en-US")')
        for ln in lines:
            if "=" not in ln and "(" not in ln:
                return u.inv(tid, "bad_input")
            nf = "Intl.NumberFormat" in ln
            df = "Intl.DateTimeFormat" in ln
            if nf or df:
                intl_n += 1
            if (not nf) and any(p in ln for p in c_pats):
                c_hits += 1
                errs.add("hardcoded_currency")
            if (not df) and any(p in ln for p in d_pats):
                d_hits += 1
                errs.add("hardcoded_date")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(lines),
            "hard_curr": c_hits,
            "hard_date": d_hits,
            "intl_uses": intl_n,
            "findings": out_e,
            "intl_clean": len(out_e) == 0,
        }

    def fn_check_iframe_sbx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = d["html_raw"]
        if type(raw) is not str:
            return u.inv(tid, "bad_input")
        items = _tokenize_html(raw)
        if items is None:
            return u.inv(tid, "bad_input")
        tot = 0
        no_sbx = 0
        no_ttl = 0
        esc_n = 0
        errs = set()
        for it in items:
            if it["kind"] != "start" or it["name"] != "iframe":
                continue
            tot += 1
            am = it["attrs"]
            if "sandbox" not in am:
                no_sbx += 1
                errs.add("missing_sandbox")
            else:
                sb_set = set(am["sandbox"].lower().split())
                if ("allow-scripts" in sb_set) and ("allow-same-origin" in sb_set):
                    esc_n += 1
                    errs.add("sandbox_escape_combo")
            if not am.get("title", "").strip():
                no_ttl += 1
                errs.add("missing_title")
            if am.get("loading", "").strip().lower() != "lazy":
                errs.add("missing_lazy_loading")
        if tot == 0:
            return u.inv(tid, "bad_input")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "iframe_count": tot,
            "unsandboxed": no_sbx,
            "untitled": no_ttl,
            "escape_risk": esc_n,
            "findings": out_e,
            "iframe_safe": len(out_e) == 0,
        }

    def fn_check_import_sri(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw_i, raw_s = d["imports_raw"], d["integrity_raw"]
        if type(raw_i) is not str or type(raw_s) is not str or not raw_i.strip():
            return u.inv(tid, "bad_input")
        seen_sp = {}
        url_list = []
        clash = 0
        errs = set()
        for part in raw_i.split("|"):
            p = part.strip()
            if not p:
                continue
            ei = p.find("=")
            if ei <= 0:
                return u.inv(tid, "bad_input")
            k = p[:ei].strip()
            v = p[ei + 1:].strip()
            if not k or not v:
                return u.inv(tid, "bad_input")
            if v.startswith("http://") or v.startswith("//"):
                errs.add("insecure_http_url")
            elif not (v.startswith("https://") or v.startswith("/")):
                return u.inv(tid, "bad_input")
            if k in seen_sp:
                if seen_sp[k] != v:
                    clash += 1
                    errs.add("duplicate_specifier")
            else:
                seen_sp[k] = v
            if v not in url_list:
                url_list.append(v)
        if not url_list:
            return u.inv(tid, "bad_input")
        imap = {}
        if raw_s.strip().lower() != "none":
            for part in raw_s.split("|"):
                p = part.strip()
                if not p:
                    continue
                ei = p.find("=")
                if ei <= 0:
                    return u.inv(tid, "bad_input")
                uk = p[:ei].strip()
                sv = p[ei + 1:].strip()
                if not uk or not sv:
                    return u.inv(tid, "bad_input")
                imap[uk] = sv
        exp_bytes = {"sha256": 32, "sha384": 48, "sha512": 64}
        bad_sri = 0
        for u_item in url_list:
            val = imap.get(u_item)
            if not val:
                bad_sri += 1
                errs.add("missing_sri")
                continue
            di = val.find("-")
            if di <= 0:
                bad_sri += 1
                errs.add("invalid_sri_digest")
                continue
            alg = val[:di].lower()
            dg = val[di + 1:]
            if alg not in exp_bytes:
                bad_sri += 1
                errs.add("weak_sri_algo")
            else:
                blen = _strict_b64_bytes(dg)
                if blen != exp_bytes[alg]:
                    bad_sri += 1
                    errs.add("invalid_sri_digest")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(url_list),
            "missing_sri": bad_sri,
            "conflicts": clash,
            "findings": out_e,
            "importmap_verified": len(out_e) == 0,
        }

    def fn_check_inline_csp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw = d["html_raw"]
        if type(raw) is not str:
            return u.inv(tid, "bad_input")
        items = _tokenize_html(raw, capture_script=True)
        if not items:
            return u.inv(tid, "bad_input")
        tbl = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        def to_b64(data):
            res = []
            ln = len(data)
            k = 0
            while k < ln:
                b0 = data[k]
                b1 = data[k + 1] if k + 1 < ln else 0
                b2 = data[k + 2] if k + 2 < ln else 0
                tri = (b0 << 16) | (b1 << 8) | b2
                res.append(tbl[(tri >> 18) & 63])
                res.append(tbl[(tri >> 12) & 63])
                res.append(tbl[(tri >> 6) & 63] if k + 1 < ln else "=")
                res.append(tbl[tri & 63] if k + 2 < ln else "=")
                k += 3
            return "".join(res)

        open_sc = False
        ext_sc = False
        n_sc = 0
        n_hd = 0
        h_out = []
        errs = set()
        for it in items:
            kd = it["kind"]
            if kd == "raw_script":
                txt = it["name"]
                if not ext_sc and txt.strip():
                    n_sc += 1
                    errs.add("inline_script_block")
                    h_out.append("sha256-" + to_b64(hashlib.sha256(txt.encode("utf-8")).digest()))
                continue
            if kd == "end":
                if it["name"] == "script":
                    if not open_sc:
                        return u.inv(tid, "bad_input")
                    open_sc = False
                continue
            am = it["attrs"]
            for k in am:
                if len(k) > 2 and k[:2] == "on" and k.isascii() and k[2:].isalpha():
                    n_hd += 1
                    errs.add("inline_event_handler")
            if it["name"] == "script" and not it["self_close"]:
                if open_sc:
                    return u.inv(tid, "bad_input")
                open_sc = True
                ext_sc = "src" in am
        if open_sc:
            return u.inv(tid, "bad_input")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "inline_scripts": n_sc,
            "inline_handlers": n_hd,
            "csp_hashes": h_out,
            "moves_needed": n_hd,
            "findings": out_e,
            "strict_csp_ready": len(out_e) == 0,
        }

    CHECK_FNS = {
        "sw-ui-html-time-datetime-lint": fn_check_time_dt,
        "sw-ui-i18n-intl-hardcode-scan": fn_check_intl_scan,
        "sw-ui-iframe-sandbox-audit": fn_check_iframe_sbx,
        "sw-ui-importmap-sri-verify": fn_check_import_sri,
        "sw-ui-inline-script-csp-extract": fn_check_inline_csp,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "hotkey_clash": "sw-ui-keyboard-shortcut-conflicts",
        "live_reg": "sw-ui-live-region-a11y-audit",
        "lottie_lint": "sw-ui-lottie-web-compat-lint",
        "mfe_deps": "sw-ui-microfrontend-shared-deps",
        "pic_mime": "sw-ui-picture-source-mime-order",
    }

    def fn_check_hotkey_clash(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["bindings"], 1, 10000)
        os_c = u.int_in(d["os_clash"], 0, 10000)
        dp_c = u.int_in(d["dup_chords"], 0, 10000)
        if any(v is None for v in (tot, os_c, dp_c)) or os_c > tot or dp_c > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        errs = os_c + dp_c
        good = tot - errs if tot > errs else 0
        bps = rhe(good * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_conflicts": errs,
            "clean_bps": bps,
            "shortcuts_safe": errs == 0,
        }

    def fn_check_live_reg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["regions"], 1, 5000)
        pol = u.int_in(d["polite_ok"], 0, 5000)
        asr = u.int_in(d["assertive_n"], 0, 5000)
        if any(v is None for v in (tot, pol, asr)) or pol + asr > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - (pol + asr)
        bps = rhe(pol * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unassigned_regions": rem,
            "polite_bps": bps,
            "live_audit_pass": (rem == 0) and (asr <= 2),
        }

    def fn_check_lottie_lint(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        rate = u.int_in(d["fps"], 1, 240)
        miss_a = u.int_in(d["miss_assets"], 0, 10000)
        expr_n = u.int_in(d["expr_nodes"], 0, 10000)
        if any(v is None for v in (rate, miss_a, expr_n)):
            return u.inv(tid, "bad_input")
        good_fps = rate <= 60
        blk = miss_a + expr_n + int(not good_fps)
        return {
            "task_id": tid,
            "status": "valid",
            "fps_ok": good_fps,
            "compat_blockers": blk,
            "lottie_web_safe": blk == 0,
        }

    def fn_check_mfe_deps(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        n_rem = u.int_in(d["remotes"], 1, 500)
        n_sng = u.int_in(d["singletons"], 1, 5000)
        n_drf = u.int_in(d["drift_deps"], 0, 5000)
        if any(v is None for v in (n_rem, n_sng, n_drf)) or n_drf > n_sng:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        ok_ct = n_sng - n_drf
        bps = rhe(ok_ct * 10000, n_sng)
        return {
            "task_id": tid,
            "status": "valid",
            "aligned_singletons": ok_ct,
            "align_bps": bps,
            "federation_ok": n_drf == 0,
        }

    def fn_check_pic_mime(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["pictures"], 1, 10000)
        ord_n = u.int_in(d["ordered_ok"], 0, 10000)
        alt_n = u.int_in(d["alt_ok"], 0, 10000)
        if any(v is None for v in (tot, ord_n, alt_n)) or ord_n > tot or alt_n > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        bo = tot - ord_n
        ma = tot - alt_n
        bps = rhe(ord_n * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_mime_order": bo,
            "missing_alt": ma,
            "order_bps": bps,
            "picture_pass": (bo == 0) and (ma == 0),
        }

    CHECK_FNS = {
        "sw-ui-keyboard-shortcut-conflicts": fn_check_hotkey_clash,
        "sw-ui-live-region-a11y-audit": fn_check_live_reg,
        "sw-ui-lottie-web-compat-lint": fn_check_lottie_lint,
        "sw-ui-microfrontend-shared-deps": fn_check_mfe_deps,
        "sw-ui-picture-source-mime-order": fn_check_pic_mime,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Frontend async fetch/effect code to missing AbortController teardown": "sw-ui-fetch-abort-signal-audit",
  "Stylesheet focus rules to outline:none without :focus-visible scan": "sw-ui-focus-outline-suppression",
  "CSS @font-face rules + glyph stats to unicode-range & WOFF2 split audit": "sw-ui-font-subset-unicode-range",
  "Form validation error state markup to aria-invalid & focus-link check": "sw-ui-form-error-summary-a11y",
  "Checkout/signup HTML form to fieldset grouping & WHATWG autocomplete fix": "sw-ui-form-fieldset-autocomplete",
  "Frontend Zod form schema vs JSX <input> props to constraint drift diff": "sw-ui-form-zod-html-attr-sync",
  "HTML <head> asset tags to render-blocking script & CSS waterfall audit": "sw-ui-head-render-blocking-audit",
  "HTML document <title>, meta description & H1 tags to SERP length audit": "sw-ui-heading-text-seo-audit",
  "Multi-locale HTML head tags map to bidirectional hreflang & canonical check": "sw-ui-hreflang-canonical-audit",
  "HTML page DOM to ARIA landmark uniqueness & skip-link verification": "sw-ui-html-landmark-audit",
  "HTML <time> tags to valid machine-readable datetime attribute check": "sw-ui-html-time-datetime-lint",
  "Frontend UI components AST to hardcoded currency/date format audit": "sw-ui-i18n-intl-hardcode-scan",
  "Embedded <iframe> HTML snippets to sandbox, title & lazy-loading lint": "sw-ui-iframe-sandbox-audit",
  "HTML <script type=importmap> + integrity map to SRI hash & conflict QA": "sw-ui-importmap-sri-verify",
  "HTML files with inline <script>/onclick to strict CSP SHA-256 & move plan": "sw-ui-inline-script-csp-extract",
  "Web app hotkey registry JSON to OS/browser collision & chord audit": "sw-ui-keyboard-shortcut-conflicts",
  "Toast/status/alert markup to aria-live politeness & role=status audit": "sw-ui-live-region-a11y-audit",
  "Lottie animation JSON to missing asset, expression & frame-rate lint": "sw-ui-lottie-web-compat-lint",
  "Module Federation / micro-frontend remotes JSON to singleton drift audit": "sw-ui-microfrontend-shared-deps",
  "<picture> elements to AVIF->WebP->JPEG source ordering & alt check": "sw-ui-picture-source-mime-order"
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
