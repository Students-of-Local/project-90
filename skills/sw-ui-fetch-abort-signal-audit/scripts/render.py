#!/usr/bin/env python3
"""Deterministic renderer for sw-ui-fetch-abort-signal-audit."""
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


_B64_INDEX = {c: idx for idx, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")}


def _b64_decoded_len(text: str) -> int | None:
    n = len(text)
    if n == 0 or (n & 3) != 0:
        return None
    if text.endswith("=="):
        pad = 2
    elif text.endswith("="):
        pad = 1
    else:
        pad = 0
    core = text[:n - pad] if pad else text
    if not core:
        return None
    for ch in core:
        if ch not in _B64_INDEX:
            return None
    if pad == 1 and (_B64_INDEX[core[-1]] & 3) != 0:
        return None
    if pad == 2 and (_B64_INDEX[core[-1]] & 15) != 0:
        return None
    return (n // 4) * 3 - pad


def _scan_html_tags(html: str, *, raw_script: bool = False) -> list[tuple[str, str, bool, dict[str, str], int, int]] | None:
    tokens: list[tuple[str, str, bool, dict[str, str], int, int]] = []
    i = 0
    n = len(html)
    low_html = html.lower() if raw_script else ""
    while i < n:
        lt = html.find("<", i)
        if lt < 0:
            break
        if html.startswith("<!--", lt):
            ce = html.find("-->", lt + 4)
            if ce < 0:
                return None
            i = ce + 3
            continue
        pos = lt + 1
        if pos >= n:
            return None
        if html[pos] == "!":
            gt = html.find(">", pos + 1)
            if gt < 0:
                return None
            i = gt + 1
            continue
        if html[pos] == "/":
            gt = html.find(">", pos + 1)
            if gt < 0:
                return None
            cn = html[pos + 1:gt].strip().lower()
            if not cn or any(c.isspace() for c in cn):
                return None
            tokens.append(("close", cn, False, {}, lt, gt + 1))
            i = gt + 1
            continue
        while pos < n and html[pos].isspace():
            pos += 1
        if pos >= n or html[pos] == ">":
            return None
        t0 = pos
        while pos < n and not html[pos].isspace() and html[pos] not in "/>":
            pos += 1
        tn = html[t0:pos].lower()
        if not tn:
            return None
        attrs: dict[str, str] = {}
        self_c = False
        gt = -1
        while True:
            while pos < n and html[pos].isspace():
                pos += 1
            if pos >= n:
                return None
            if html[pos] == ">":
                gt = pos
                break
            if html[pos] == "/":
                pos += 1
                while pos < n and html[pos].isspace():
                    pos += 1
                if pos < n and html[pos] == ">":
                    self_c = True
                    gt = pos
                    break
                return None
            k0 = pos
            while pos < n and not html[pos].isspace() and html[pos] not in "=/>\"'":
                pos += 1
            if pos == k0:
                return None
            ak = html[k0:pos].lower()
            while pos < n and html[pos].isspace():
                pos += 1
            if pos < n and html[pos] == "=":
                pos += 1
                while pos < n and html[pos].isspace():
                    pos += 1
                if pos >= n:
                    return None
                if html[pos] in ("'", '"'):
                    q = html[pos]
                    pos += 1
                    v0 = pos
                    ve = html.find(q, pos)
                    if ve < 0:
                        return None
                    av = html[v0:ve]
                    pos = ve + 1
                else:
                    v0 = pos
                    while pos < n and not html[pos].isspace() and html[pos] != ">":
                        pos += 1
                    av = html[v0:pos]
                    if len(av) > 1 and av.endswith("/") and pos < n and html[pos] == ">" and not av.startswith("/") and "://" not in av:
                        av = av[:-1]
                        self_c = True
            else:
                av = ""
            attrs[ak] = av
        tokens.append(("open", tn, self_c, attrs, lt, gt + 1))
        i = gt + 1
        if raw_script and tn == "script" and not self_c:
            search_from = i
            close_lt = -1
            close_gt = -1
            while True:
                p = low_html.find("</script", search_from)
                if p < 0:
                    return None
                q = p + 8
                while q < n and html[q].isspace():
                    q += 1
                if q < n and html[q] == ">":
                    close_lt = p
                    close_gt = q
                    break
                search_from = p + 8
            tokens.append(("script_body", html[i:close_lt], False, {}, i, close_lt))
            tokens.append(("close", "script", False, {}, close_lt, close_gt + 1))
            i = close_gt + 1
    return tokens


def _init_b0():
    ROUTES = {
        "fetch_abort": "sw-ui-fetch-abort-signal-audit",
        "focus_outline": "sw-ui-focus-outline-suppression",
        "font_subset": "sw-ui-font-subset-unicode-range",
        "form_errsum": "sw-ui-form-error-summary-a11y",
        "form_autocomp": "sw-ui-form-fieldset-autocomplete",
    }

    def fn_render_fetch_abort(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ef = u.int_in(d["effects"], 1, 100000)
        ab = u.int_in(d["aborted"], 0, 100000)
        lk = u.int_in(d["leaks"], 0, 100000)
        if None in (ef, ab, lk) or ab > ef:
            return u.inv(tid, "bad_input")
        missing_sig = ef - ab
        cov_bps = u.div_he(ab * 10000, ef)
        clean = missing_sig == 0 and lk == 0
        return {
            "task_id": tid,
            "status": "valid",
            "missing_signals": missing_sig,
            "coverage_bps": cov_bps,
            "teardown_clean": clean,
        }

    def fn_render_focus_outline(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rl = u.int_in(d["rules"], 1, 100000)
        sp = u.int_in(d["suppressed"], 0, 100000)
        vf = u.int_in(d["vis_fallbacks"], 0, 100000)
        if None in (rl, sp, vf) or sp > rl or vf > sp:
            return u.inv(tid, "bad_input")
        exposed = sp - vf
        safe_bps = u.div_he((rl - exposed) * 10000, rl)
        return {
            "task_id": tid,
            "status": "valid",
            "unsafe_rules": exposed,
            "focus_safe_bps": safe_bps,
            "a11y_pass": exposed == 0,
        }

    def fn_render_font_subset(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["css_raw"]
        ug = u.int_in(d["used_glyphs"], 1, 200000)
        kb = u.int_in(d["woff_kb"], 1, 50000)
        if not isinstance(raw, str) or not raw.strip() or ug is None or kb is None:
            return u.inv(tid, "bad_input")
        faces = [x.strip() for x in raw.split("|") if x.strip()]
        if not faces:
            return u.inv(tid, "bad_input")
        issues = set()
        covered = 0
        f_cnt = 0
        for blk in faces:
            lo = blk.lower()
            if not lo.startswith("@font-face") or "{" not in blk or not blk.endswith("}"):
                return u.inv(tid, "bad_input")
            body = blk[blk.find("{") + 1:-1].strip()
            if not body:
                return u.inv(tid, "bad_input")
            props = {}
            for decl in body.split(";"):
                decl = decl.strip()
                if not decl:
                    continue
                if ":" not in decl:
                    return u.inv(tid, "bad_input")
                k, v = decl.split(":", 1)
                k = k.strip().lower()
                v = v.strip()
                if not k or not v:
                    return u.inv(tid, "bad_input")
                props[k] = v
            if "font-family" not in props or "src" not in props:
                return u.inv(tid, "bad_input")
            f_cnt += 1
            src_lo = props["src"].lower()
            if ".woff2" not in src_lo and "format('woff2')" not in src_lo and 'format("woff2")' not in src_lo:
                issues.add("missing_woff2")
            fd = props.get("font-display", "").lower().strip("'\" ")
            if fd not in ("swap", "optional", "fallback"):
                issues.add("missing_font_display")
            ur = props.get("unicode-range", "")
            if not ur:
                issues.add("missing_unicode_range")
            else:
                for tok in ur.split(","):
                    t = tok.strip().upper()
                    if not t.startswith("U+"):
                        return u.inv(tid, "bad_input")
                    hexp = t[2:]
                    if "-" in hexp:
                        p1, p2 = hexp.split("-", 1)
                        if not (1 <= len(p1) <= 6 and 1 <= len(p2) <= 6):
                            return u.inv(tid, "bad_input")
                        if any(c not in "0123456789ABCDEF" for c in p1 + p2):
                            return u.inv(tid, "bad_input")
                        s_cp, e_cp = int(p1, 16), int(p2, 16)
                        if e_cp < s_cp or e_cp > 0x10FFFF:
                            return u.inv(tid, "bad_input")
                        covered += (e_cp - s_cp + 1)
                    else:
                        if not (1 <= len(hexp) <= 6) or any(c not in "0123456789ABCDEF" for c in hexp):
                            return u.inv(tid, "bad_input")
                        cp = int(hexp, 16)
                        if cp > 0x10FFFF:
                            return u.inv(tid, "bad_input")
                        covered += 1
        if covered > 0:
            if ug > covered:
                return u.inv(tid, "bad_input")
            used_bps = u.div_he(ug * 10000, covered)
            needs_split = kb > 80 and used_bps < 6000
        else:
            used_bps = 0
            needs_split = kb > 80
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "face_count": f_cnt,
            "range_glyphs": covered,
            "used_bps": used_bps,
            "needs_split": needs_split,
            "findings": flist,
            "subset_pass": (not flist) and (not needs_split),
        }

    def fn_render_form_errsum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        er = u.int_in(d["errors"], 1, 10000)
        ab = u.int_in(d["aria_bad"], 0, 10000)
        fl = u.int_in(d["focus_links"], 0, 10000)
        if None in (er, ab, fl) or ab > er or fl > er:
            return u.inv(tid, "bad_input")
        miss_aria = er - ab
        miss_link = er - fl
        wired_bps = u.div_he(min(ab, fl) * 10000, er)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_aria": miss_aria,
            "missing_links": miss_link,
            "wired_bps": wired_bps,
            "summary_valid": miss_aria == 0 and miss_link == 0,
        }

    def fn_render_form_autocomp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        html = d["form_html"]
        if not isinstance(html, str):
            return u.inv(tid, "bad_input")
        toks = _scan_html_tags(html)
        if toks is None:
            return u.inv(tid, "bad_input")
        has_open_form = any(k == "open" and tn == "form" for k, tn, _, _, _, _ in toks)
        has_close_form = any(k == "close" and tn == "form" for k, tn, _, _, _, _ in toks)
        if not (has_open_form and has_close_form):
            return u.inv(tid, "bad_input")
        valid_ac = {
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
        }
        fs_depth = 0
        fs_leg = []
        inp_cnt = 0
        ungrouped = 0
        bad_ac = 0
        issues = set()
        for kind, tn, _, attrs, _, _ in toks:
            if kind == "close":
                if tn == "fieldset":
                    if fs_depth <= 0:
                        return u.inv(tid, "bad_input")
                    fs_depth -= 1
                    if not fs_leg.pop():
                        issues.add("missing_legend")
                continue
            if tn == "fieldset":
                fs_depth += 1
                fs_leg.append(False)
            elif tn == "legend" and fs_leg:
                fs_leg[-1] = True
            elif tn == "input":
                itype = attrs.get("type", "text").lower()
                if itype in ("hidden", "submit", "button", "reset"):
                    continue
                inp_cnt += 1
                if fs_depth == 0:
                    ungrouped += 1
                    issues.add("ungrouped_input")
                ac = attrs.get("autocomplete", "").strip().lower()
                if not ac:
                    bad_ac += 1
                    issues.add("missing_autocomplete")
                else:
                    toks_ac = ac.split()
                    if len(toks_ac) == 1:
                        if toks_ac[0] not in valid_ac:
                            bad_ac += 1
                            issues.add("invalid_autocomplete")
                    elif len(toks_ac) == 2:
                        if toks_ac[0] not in ("shipping", "billing") or toks_ac[1] not in valid_ac:
                            bad_ac += 1
                            issues.add("invalid_autocomplete")
                    else:
                        bad_ac += 1
                        issues.add("invalid_autocomplete")
        if fs_depth != 0 or inp_cnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "input_count": inp_cnt,
            "ungrouped_inputs": ungrouped,
            "bad_autocomplete": bad_ac,
            "findings": flist,
            "whatwg_ready": not flist,
        }

    RENDER_FNS = {
        "sw-ui-fetch-abort-signal-audit": fn_render_fetch_abort,
        "sw-ui-focus-outline-suppression": fn_render_focus_outline,
        "sw-ui-font-subset-unicode-range": fn_render_font_subset,
        "sw-ui-form-error-summary-a11y": fn_render_form_errsum,
        "sw-ui-form-fieldset-autocomplete": fn_render_form_autocomp,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "zod_sync": "sw-ui-form-zod-html-attr-sync",
        "head_block": "sw-ui-head-render-blocking-audit",
        "heading_seo": "sw-ui-heading-text-seo-audit",
        "hreflang_can": "sw-ui-hreflang-canonical-audit",
        "html_lmark": "sw-ui-html-landmark-audit",
    }

    def fn_render_zod_sync(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fl = u.int_in(d["fields"], 1, 10000)
        sy = u.int_in(d["synced"], 0, 10000)
        dr = u.int_in(d["drifted"], 0, 10000)
        if None in (fl, sy, dr) or sy + dr > fl:
            return u.inv(tid, "bad_input")
        unmapped = fl - sy - dr
        sync_bps = u.div_he(sy * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped_fields": unmapped,
            "sync_bps": sync_bps,
            "schema_in_sync": dr == 0 and unmapped == 0,
        }

    def fn_render_head_block(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        html = d["head_html"]
        if not isinstance(html, str):
            return u.inv(tid, "bad_input")
        toks = _scan_html_tags(html)
        if toks is None:
            return u.inv(tid, "bad_input")
        has_open_head = any(k == "open" and tn == "head" for k, tn, _, _, _, _ in toks)
        has_close_head = any(k == "close" and tn == "head" for k, tn, _, _, _, _ in toks)
        if not (has_open_head and has_close_head):
            return u.inv(tid, "bad_input")
        assets = 0
        bjs = 0
        bcs = 0
        issues = set()
        for kind, tn, _, attrs, _, _ in toks:
            if kind != "open":
                continue
            if tn == "script" and "src" in attrs:
                assets += 1
                stype = attrs.get("type", "").lower()
                if "defer" not in attrs and "async" not in attrs and stype != "module":
                    bjs += 1
                    issues.add("render_blocking_js")
            elif tn == "link":
                rel = attrs.get("rel", "").lower()
                if rel == "stylesheet":
                    assets += 1
                    med = attrs.get("media", "all").lower()
                    if med != "print" and "disabled" not in attrs:
                        bcs += 1
                elif rel == "preload":
                    assets += 1
        if assets == 0:
            return u.inv(tid, "bad_input")
        if bcs > 2:
            issues.add("excess_blocking_css")
        tot_blk = bjs + bcs
        blk_bps = u.div_he(tot_blk * 10000, assets)
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "asset_count": assets,
            "blocking_js": bjs,
            "blocking_css": bcs,
            "blocking_bps": blk_bps,
            "findings": flist,
            "waterfall_clean": (bjs == 0) and (bcs <= 2),
        }

    def fn_render_heading_seo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        html = d["doc_html"]
        if not isinstance(html, str):
            return u.inv(tid, "bad_input")
        toks = _scan_html_tags(html)
        if not toks:
            return u.inv(tid, "bad_input")
        title_txt = None
        desc_txt = None
        h1_cnt = 0
        in_tag = None
        buf_start = 0
        issues = set()
        for kind, tn, self_c, attrs, start_i, end_i in toks:
            if kind == "close":
                if in_tag == tn:
                    inner = html[buf_start:start_i].strip()
                    if tn == "title" and title_txt is None:
                        title_txt = inner
                    elif tn == "h1":
                        h1_cnt += 1
                        if not inner:
                            issues.add("empty_h1")
                    in_tag = None
                elif tn in ("title", "h1"):
                    return u.inv(tid, "bad_input")
                continue
            if tn in ("title", "h1") and not self_c:
                if in_tag is not None:
                    return u.inv(tid, "bad_input")
                in_tag = tn
                buf_start = end_i
            elif tn == "meta":
                if attrs.get("name", "").lower() == "description" and desc_txt is None:
                    desc_txt = attrs.get("content", "").strip()
        if in_tag is not None:
            return u.inv(tid, "bad_input")
        t_len = len(title_txt) if title_txt is not None else 0
        d_len = len(desc_txt) if desc_txt is not None else 0
        if t_len == 0:
            issues.add("missing_title")
        elif t_len < 30:
            issues.add("title_too_short")
        elif t_len > 60:
            issues.add("title_too_long")
        if d_len == 0:
            issues.add("missing_description")
        elif d_len < 120:
            issues.add("desc_too_short")
        elif d_len > 160:
            issues.add("desc_too_long")
        if h1_cnt == 0:
            issues.add("missing_h1")
        elif h1_cnt > 1:
            issues.add("multiple_h1")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "title_len": t_len,
            "desc_len": d_len,
            "h1_count": h1_cnt,
            "findings": flist,
            "serp_pass": not flist,
        }

    def fn_render_hreflang_can(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pa, pb = d["page_a"], d["page_b"]
        if not isinstance(pa, str) or not isinstance(pb, str) or not pa.strip() or not pb.strip():
            return u.inv(tid, "bad_input")
        recs = [pa.strip(), pb.strip()]
        canon_map = {}
        alt_map = {}
        order = []
        for rec in recs:
            if "~" not in rec:
                return u.inv(tid, "bad_input")
            head_p, tags_s = rec.split("~", 1)
            if not head_p.startswith("url="):
                return u.inv(tid, "bad_input")
            purl = head_p[4:].strip()
            if not purl or purl in alt_map:
                return u.inv(tid, "bad_input")
            order.append(purl)
            canon_map[purl] = ""
            alt_map[purl] = {}
            toks = _scan_html_tags(tags_s)
            if toks is None:
                return u.inv(tid, "bad_input")
            for kind, tn, _, attrs, _, _ in toks:
                if kind != "open" or tn != "link":
                    continue
                rel = attrs.get("rel", "").lower()
                href = attrs.get("href", "").strip()
                hl = attrs.get("hreflang", "").strip().lower()
                if rel == "canonical":
                    canon_map[purl] = href
                elif rel == "alternate" and hl and href:
                    alt_map[purl][hl] = href
        issues = set()
        miss_c = 0
        miss_r = 0
        for purl in order:
            if canon_map[purl] != purl:
                miss_c += 1
                issues.add("bad_canonical")
            alts = alt_map[purl]
            if not alts:
                issues.add("missing_hreflang")
            elif purl not in alts.values():
                issues.add("missing_self_hreflang")
            for hl, tgt in alts.items():
                if tgt in alt_map and purl not in alt_map[tgt].values():
                    miss_r += 1
                    issues.add("broken_reciprocity")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "page_count": len(order),
            "missing_canon": miss_c,
            "missing_recip": miss_r,
            "findings": flist,
            "i18n_seo_ok": not flist,
        }

    def fn_render_html_lmark(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        html = d["page_html"]
        if not isinstance(html, str):
            return u.inv(tid, "bad_input")
        toks = _scan_html_tags(html)
        if not toks:
            return u.inv(tid, "bad_input")
        main_cnt = 0
        nav_cnt = 0
        unlabeled_nav = 0
        main_ids = set()
        skip_targets = []
        for kind, tn, _, attrs, _, _ in toks:
            if kind != "open":
                continue
            role = attrs.get("role", "").lower()
            if tn == "main" or role == "main":
                main_cnt += 1
                if attrs.get("id"):
                    main_ids.add(attrs["id"])
            elif tn == "nav" or role == "navigation":
                nav_cnt += 1
                if not attrs.get("aria-label") and not attrs.get("aria-labelledby"):
                    unlabeled_nav += 1
            elif tn == "a":
                href = attrs.get("href", "").strip()
                if href.startswith("#") and len(href) > 1:
                    skip_targets.append(href[1:])
        valid_skips = sum(1 for t in skip_targets if t in main_ids)
        issues = set()
        if main_cnt == 0:
            issues.add("missing_main")
        elif main_cnt > 1:
            issues.add("duplicate_main")
        if nav_cnt > 1 and unlabeled_nav > 0:
            issues.add("unlabeled_multi_nav")
        if valid_skips == 0:
            issues.add("missing_skip_link")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "main_count": main_cnt,
            "nav_count": nav_cnt,
            "valid_skip_links": valid_skips,
            "findings": flist,
            "landmark_pass": not flist,
        }

    RENDER_FNS = {
        "sw-ui-form-zod-html-attr-sync": fn_render_zod_sync,
        "sw-ui-head-render-blocking-audit": fn_render_head_block,
        "sw-ui-heading-text-seo-audit": fn_render_heading_seo,
        "sw-ui-hreflang-canonical-audit": fn_render_hreflang_can,
        "sw-ui-html-landmark-audit": fn_render_html_lmark,
    }
    return RENDER_FNS


def _init_b2():
    import hashlib

    ROUTES = {
        "time_dt": "sw-ui-html-time-datetime-lint",
        "intl_scan": "sw-ui-i18n-intl-hardcode-scan",
        "iframe_sbx": "sw-ui-iframe-sandbox-audit",
        "import_sri": "sw-ui-importmap-sri-verify",
        "inline_csp": "sw-ui-inline-script-csp-extract",
    }

    def fn_render_time_dt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        html = d["html_raw"]
        if not isinstance(html, str):
            return u.inv(tid, "bad_input")
        toks = _scan_html_tags(html)
        if toks is None:
            return u.inv(tid, "bad_input")
        def is_valid_dt(s):
            if not s:
                return False
            if s.startswith("P") and len(s) >= 3:
                body = s[1:]
                in_t = False
                num = ""
                seen = 0
                for ch in body:
                    if ch == "T":
                        if in_t or num:
                            return False
                        in_t = True
                    elif "0" <= ch <= "9":
                        num += ch
                    elif ch in ("Y", "M", "W", "D") and not in_t and num:
                        num = ""
                        seen += 1
                    elif ch in ("H", "M", "S") and in_t and num:
                        num = ""
                        seen += 1
                    else:
                        return False
                return seen > 0 and not num
            if len(s) == 7 and s[4] == "-" and u.digits(s[:4]) and u.digits(s[5:7]):
                return 1 <= int(s[5:7]) <= 12
            date_p = s[:10]
            if len(date_p) < 10 or date_p[4] != "-" or date_p[7] != "-":
                return False
            if not (u.digits(date_p[:4]) and u.digits(date_p[5:7]) and u.digits(date_p[8:10])):
                return False
            yr, mo, dy = int(date_p[:4]), int(date_p[5:7]), int(date_p[8:10])
            if not (1 <= mo <= 12):
                return False
            mdays = [31, 29 if (yr % 4 == 0 and (yr % 100 != 0 or yr % 400 == 0)) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
            if not (1 <= dy <= mdays[mo - 1]):
                return False
            if len(s) == 10:
                return True
            if s[10] not in ("T", " "):
                return False
            rest = s[11:]
            if rest.endswith("Z"):
                rest = rest[:-1]
            elif len(rest) >= 6 and rest[-6] in ("+", "-") and rest[-3] == ":":
                tz_h, tz_m = rest[-5:-3], rest[-2:]
                if not (u.digits(tz_h) and u.digits(tz_m)):
                    return False
                if not (0 <= int(tz_h) <= 23 and 0 <= int(tz_m) <= 59):
                    return False
                rest = rest[:-6]
            tp = rest.split(":")
            if len(tp) not in (2, 3):
                return False
            if not all(len(x) == 2 and u.digits(x) for x in tp):
                return False
            hh, mm = int(tp[0]), int(tp[1])
            ss = int(tp[2]) if len(tp) == 3 else 0
            return 0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59

        tags = 0
        vd = 0
        md = 0
        bd = 0
        issues = set()
        for kind, tn, _, attrs, _, _ in toks:
            if kind != "open" or tn != "time":
                continue
            tags += 1
            dt_val = attrs.get("datetime", "").strip()
            if not dt_val:
                md += 1
                issues.add("missing_datetime")
            elif is_valid_dt(dt_val):
                vd += 1
            else:
                bd += 1
                issues.add("malformed_datetime")
        if tags == 0:
            return u.inv(tid, "bad_input")
        valid_bps = u.div_he(vd * 10000, tags)
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "tag_count": tags,
            "valid_dt": vd,
            "missing_dt": md,
            "malformed_dt": bd,
            "valid_bps": valid_bps,
            "findings": flist,
            "datetime_clean": not flist,
        }

    def fn_render_intl_scan(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["code_raw"]
        if not isinstance(raw, str) or not raw.strip():
            return u.inv(tid, "bad_input")
        stmts = [s.strip() for s in raw.split("|") if s.strip()]
        if not stmts:
            return u.inv(tid, "bad_input")
        hc = 0
        hd = 0
        iu = 0
        issues = set()
        curr_syms = ("'$'", '"$"', "'EUR'", '"EUR"', "'USD'", '"USD"', "'GBP'", '"GBP"', "'.toFixed(2)'", '".toFixed(2)"', ".toFixed(2)")
        date_toks = (".getMonth()", ".getDate()", "MM/DD/YYYY", "DD/MM/YYYY", "toLocaleDateString('en-US')", 'toLocaleDateString("en-US")')
        for st in stmts:
            if "=" not in st and "(" not in st:
                return u.inv(tid, "bad_input")
            has_intl_num = "Intl.NumberFormat" in st
            has_intl_dt = "Intl.DateTimeFormat" in st
            if has_intl_num or has_intl_dt:
                iu += 1
            if not has_intl_num and any(tok in st for tok in curr_syms):
                hc += 1
                issues.add("hardcoded_currency")
            if not has_intl_dt and any(tok in st for tok in date_toks):
                hd += 1
                issues.add("hardcoded_date")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "stmt_count": len(stmts),
            "hard_curr": hc,
            "hard_date": hd,
            "intl_uses": iu,
            "findings": flist,
            "intl_clean": not flist,
        }

    def fn_render_iframe_sbx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        html = d["html_raw"]
        if not isinstance(html, str):
            return u.inv(tid, "bad_input")
        toks = _scan_html_tags(html)
        if toks is None:
            return u.inv(tid, "bad_input")
        cnt = 0
        us = 0
        ut = 0
        er = 0
        issues = set()
        for kind, tn, _, attrs, _, _ in toks:
            if kind != "open" or tn != "iframe":
                continue
            cnt += 1
            if "sandbox" not in attrs:
                us += 1
                issues.add("missing_sandbox")
            else:
                stoks = set(attrs["sandbox"].lower().split())
                if "allow-scripts" in stoks and "allow-same-origin" in stoks:
                    er += 1
                    issues.add("sandbox_escape_combo")
            if not attrs.get("title", "").strip():
                ut += 1
                issues.add("missing_title")
            if attrs.get("loading", "").strip().lower() != "lazy":
                issues.add("missing_lazy_loading")
        if cnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "iframe_count": cnt,
            "unsandboxed": us,
            "untitled": ut,
            "escape_risk": er,
            "findings": flist,
            "iframe_safe": not flist,
        }

    def fn_render_import_sri(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        imp_s, int_s = d["imports_raw"], d["integrity_raw"]
        if not isinstance(imp_s, str) or not isinstance(int_s, str) or not imp_s.strip():
            return u.inv(tid, "bad_input")
        spec_map = {}
        conflicts = 0
        issues = set()
        urls = []
        for rec in [x.strip() for x in imp_s.split("|") if x.strip()]:
            if "=" not in rec:
                return u.inv(tid, "bad_input")
            sp, url = rec.split("=", 1)
            sp, url = sp.strip(), url.strip()
            if not sp or not url:
                return u.inv(tid, "bad_input")
            if url.startswith("http://") or url.startswith("//"):
                issues.add("insecure_http_url")
            elif not (url.startswith("https://") or url.startswith("/")):
                return u.inv(tid, "bad_input")
            if sp in spec_map:
                if spec_map[sp] != url:
                    conflicts += 1
                    issues.add("duplicate_specifier")
            else:
                spec_map[sp] = url
            if url not in urls:
                urls.append(url)
        if not urls:
            return u.inv(tid, "bad_input")
        sri_map = {}
        if int_s.strip().lower() != "none":
            for rec in [x.strip() for x in int_s.split("|") if x.strip()]:
                if "=" not in rec:
                    return u.inv(tid, "bad_input")
                u_k, h_v = rec.split("=", 1)
                u_k, h_v = u_k.strip(), h_v.strip()
                if not u_k or not h_v:
                    return u.inv(tid, "bad_input")
                sri_map[u_k] = h_v
        want_bytes = {"sha256": 32, "sha384": 48, "sha512": 64}
        miss_sri = 0
        for url in urls:
            hv = sri_map.get(url, "")
            if not hv:
                miss_sri += 1
                issues.add("missing_sri")
                continue
            if "-" not in hv:
                miss_sri += 1
                issues.add("invalid_sri_digest")
                continue
            algo, dig = hv.split("-", 1)
            algo = algo.lower()
            if algo not in want_bytes:
                miss_sri += 1
                issues.add("weak_sri_algo")
            else:
                dlen = _b64_decoded_len(dig)
                if dlen != want_bytes[algo]:
                    miss_sri += 1
                    issues.add("invalid_sri_digest")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(urls),
            "missing_sri": miss_sri,
            "conflicts": conflicts,
            "findings": flist,
            "importmap_verified": not flist,
        }

    def fn_render_inline_csp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        html = d["html_raw"]
        if not isinstance(html, str):
            return u.inv(tid, "bad_input")
        toks = _scan_html_tags(html, raw_script=True)
        if not toks:
            return u.inv(tid, "bad_input")
        alph = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        def b64_enc(bs):
            out = []
            for idx in range(0, len(bs), 3):
                chunk = bs[idx:idx + 3]
                pad = 3 - len(chunk)
                val = 0
                for b in chunk:
                    val = (val << 8) | b
                val <<= pad * 8
                for sh in (18, 12, 6, 0):
                    out.append(alph[(val >> sh) & 63])
                if pad:
                    out[-pad:] = ["="] * pad
            return "".join(out)

        in_script = False
        sc_has_src = False
        inline_sc = 0
        inline_hd = 0
        hashes = []
        issues = set()
        for kind, tn, self_c, attrs, _, _ in toks:
            if kind == "script_body":
                if not sc_has_src and tn.strip():
                    inline_sc += 1
                    issues.add("inline_script_block")
                    dig = hashlib.sha256(tn.encode("utf-8")).digest()
                    hashes.append("sha256-" + b64_enc(dig))
                continue
            if kind == "close":
                if tn == "script":
                    if not in_script:
                        return u.inv(tid, "bad_input")
                    in_script = False
                continue
            for ak in attrs:
                if ak.startswith("on") and len(ak) > 2 and ak.isascii() and ak[2:].isalpha():
                    inline_hd += 1
                    issues.add("inline_event_handler")
            if tn == "script" and not self_c:
                if in_script:
                    return u.inv(tid, "bad_input")
                in_script = True
                sc_has_src = "src" in attrs
        if in_script:
            return u.inv(tid, "bad_input")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "inline_scripts": inline_sc,
            "inline_handlers": inline_hd,
            "csp_hashes": hashes,
            "moves_needed": inline_hd,
            "findings": flist,
            "strict_csp_ready": not flist,
        }

    RENDER_FNS = {
        "sw-ui-html-time-datetime-lint": fn_render_time_dt,
        "sw-ui-i18n-intl-hardcode-scan": fn_render_intl_scan,
        "sw-ui-iframe-sandbox-audit": fn_render_iframe_sbx,
        "sw-ui-importmap-sri-verify": fn_render_import_sri,
        "sw-ui-inline-script-csp-extract": fn_render_inline_csp,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "hotkey_clash": "sw-ui-keyboard-shortcut-conflicts",
        "live_reg": "sw-ui-live-region-a11y-audit",
        "lottie_lint": "sw-ui-lottie-web-compat-lint",
        "mfe_deps": "sw-ui-microfrontend-shared-deps",
        "pic_mime": "sw-ui-picture-source-mime-order",
    }

    def fn_render_hotkey_clash(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bd = u.int_in(d["bindings"], 1, 10000)
        oc = u.int_in(d["os_clash"], 0, 10000)
        dc = u.int_in(d["dup_chords"], 0, 10000)
        if None in (bd, oc, dc) or oc > bd or dc > bd:
            return u.inv(tid, "bad_input")
        tot_err = oc + dc
        clean_est = max(0, bd - tot_err)
        clean_bps = u.div_he(clean_est * 10000, bd)
        return {
            "task_id": tid,
            "status": "valid",
            "total_conflicts": tot_err,
            "clean_bps": clean_bps,
            "shortcuts_safe": tot_err == 0,
        }

    def fn_render_live_reg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rg = u.int_in(d["regions"], 1, 5000)
        po = u.int_in(d["polite_ok"], 0, 5000)
        an = u.int_in(d["assertive_n"], 0, 5000)
        if None in (rg, po, an) or po + an > rg:
            return u.inv(tid, "bad_input")
        unassigned = rg - po - an
        polite_bps = u.div_he(po * 10000, rg)
        return {
            "task_id": tid,
            "status": "valid",
            "unassigned_regions": unassigned,
            "polite_bps": polite_bps,
            "live_audit_pass": unassigned == 0 and an <= 2,
        }

    def fn_render_lottie_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fp = u.int_in(d["fps"], 1, 240)
        ma = u.int_in(d["miss_assets"], 0, 10000)
        ex = u.int_in(d["expr_nodes"], 0, 10000)
        if None in (fp, ma, ex):
            return u.inv(tid, "bad_input")
        fps_ok = fp <= 60
        blockers = ma + ex + (0 if fps_ok else 1)
        return {
            "task_id": tid,
            "status": "valid",
            "fps_ok": fps_ok,
            "compat_blockers": blockers,
            "lottie_web_safe": blockers == 0,
        }

    def fn_render_mfe_deps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rm = u.int_in(d["remotes"], 1, 500)
        sg = u.int_in(d["singletons"], 1, 5000)
        dr = u.int_in(d["drift_deps"], 0, 5000)
        if None in (rm, sg, dr) or dr > sg:
            return u.inv(tid, "bad_input")
        aligned = sg - dr
        align_bps = u.div_he(aligned * 10000, sg)
        return {
            "task_id": tid,
            "status": "valid",
            "aligned_singletons": aligned,
            "align_bps": align_bps,
            "federation_ok": dr == 0,
        }

    def fn_render_pic_mime(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pc = u.int_in(d["pictures"], 1, 10000)
        od = u.int_in(d["ordered_ok"], 0, 10000)
        al = u.int_in(d["alt_ok"], 0, 10000)
        if None in (pc, od, al) or od > pc or al > pc:
            return u.inv(tid, "bad_input")
        bad_order = pc - od
        miss_alt = pc - al
        order_bps = u.div_he(od * 10000, pc)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_mime_order": bad_order,
            "missing_alt": miss_alt,
            "order_bps": order_bps,
            "picture_pass": bad_order == 0 and miss_alt == 0,
        }

    RENDER_FNS = {
        "sw-ui-keyboard-shortcut-conflicts": fn_render_hotkey_clash,
        "sw-ui-live-region-a11y-audit": fn_render_live_reg,
        "sw-ui-lottie-web-compat-lint": fn_render_lottie_lint,
        "sw-ui-microfrontend-shared-deps": fn_render_mfe_deps,
        "sw-ui-picture-source-mime-order": fn_render_pic_mime,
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
