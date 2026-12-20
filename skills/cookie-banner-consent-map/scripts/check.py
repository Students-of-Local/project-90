#!/usr/bin/env python3
"""Clean-room independent verifier for cookie-banner-consent-map."""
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
  "cookie-banner-consent-map": "cookie-banner-consent-map",
  "css-specificity-audit": "css-specificity-audit",
  "css-tokens-from-figma": "css-tokens-from-figma",
  "email-html-inline-audit": "email-html-inline-audit",
  "favicon-head-tags-gen": "favicon-head-tags-gen",
  "html-heading-outline-lint": "html-heading-outline-lint",
  "i18n-icu-message-lint": "i18n-icu-message-lint",
  "keyboard-focus-audit": "keyboard-focus-audit",
  "lighthouse-budget-audit": "lighthouse-budget-audit",
  "onet-14700-evaluate-code-valid-properly-structured": "onet-14700-evaluate-code-valid-properly-structured",
  "onet-14707-write-supporting-code-web-applications": "onet-14707-write-supporting-code-web-applications",
  "onet-14726-document-test-plans-testing-test": "onet-14726-document-test-plans-testing-test",
  "onet-14745-develop-web-site-performance-metrics": "onet-14745-develop-web-site-performance-metrics",
  "onet-14747-document-installation-configuration-allow-mainten": "onet-14747-document-installation-configuration-allow-mainten",
  "onet-14753-document-application-web-site-changes": "onet-14753-document-application-web-site-changes",
  "onet-14759-develop-document-style-guidelines-web": "onet-14759-develop-document-style-guidelines-web",
  "onet-14761-check-analyze-operating-application-log": "onet-14761-check-analyze-operating-application-log",
  "onet-14765-test-new-software-packages-use": "onet-14765-test-new-software-packages-use",
  "onet-16240-develop-configure-document-management-features": "onet-16240-develop-configure-document-management-features",
  "onet-21698-develop-validate-document-test-routines": "onet-21698-develop-validate-document-test-routines"
}
REQ_FIELDS = {
  "cookie-banner-consent-map": [
    "scripts",
    "gated",
    "ess_cnt"
  ],
  "css-specificity-audit": [
    "css_txt",
    "max_imp"
  ],
  "css-tokens-from-figma": [
    "tokens_kv"
  ],
  "email-html-inline-audit": [
    "email_html"
  ],
  "favicon-head-tags-gen": [
    "asset_list"
  ],
  "html-heading-outline-lint": [
    "doc_html"
  ],
  "i18n-icu-message-lint": [
    "msgs",
    "brace_err",
    "plur_err"
  ],
  "keyboard-focus-audit": [
    "ui_html"
  ],
  "lighthouse-budget-audit": [
    "perf_sc",
    "min_perf",
    "lcp_ms",
    "max_lcp"
  ],
  "onet-14700-evaluate-code-valid-properly-structured": [
    "files",
    "lint_ok",
    "type_ok"
  ],
  "onet-14707-write-supporting-code-web-applications": [
    "endpoints",
    "tested",
    "cov_bps"
  ],
  "onet-14726-document-test-plans-testing-test": [
    "cases",
    "passed",
    "failed"
  ],
  "onet-14745-develop-web-site-performance-metrics": [
    "ttfb_ms",
    "inp_ms",
    "cls_x1000"
  ],
  "onet-14747-document-installation-configuration-allow-mainten": [
    "steps",
    "verified",
    "env_vars"
  ],
  "onet-14753-document-application-web-site-changes": [
    "changes",
    "logged",
    "approved"
  ],
  "onet-14759-develop-document-style-guidelines-web": [
    "pages",
    "compliant",
    "brand_err"
  ],
  "onet-14761-check-analyze-operating-application-log": [
    "reqs",
    "err_5xx",
    "max_bps"
  ],
  "onet-14765-test-new-software-packages-use": [
    "checks",
    "passed",
    "cve_cnt"
  ],
  "onet-16240-develop-configure-document-management-features": [
    "docs",
    "indexed",
    "acl_ok"
  ],
  "onet-21698-develop-validate-document-test-routines": [
    "routines",
    "validated",
    "sched_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cookie-banner-consent-map": [
    "ess_cnt",
    "gated",
    "scripts"
  ],
  "css-specificity-audit": [
    "css_txt",
    "max_imp"
  ],
  "css-tokens-from-figma": [
    "tokens_kv"
  ],
  "email-html-inline-audit": [
    "email_html"
  ],
  "favicon-head-tags-gen": [
    "asset_list"
  ],
  "html-heading-outline-lint": [
    "doc_html"
  ],
  "i18n-icu-message-lint": [
    "brace_err",
    "msgs",
    "plur_err"
  ],
  "keyboard-focus-audit": [
    "ui_html"
  ],
  "lighthouse-budget-audit": [
    "lcp_ms",
    "max_lcp",
    "min_perf",
    "perf_sc"
  ],
  "onet-14700-evaluate-code-valid-properly-structured": [
    "files",
    "lint_ok",
    "type_ok"
  ],
  "onet-14707-write-supporting-code-web-applications": [
    "cov_bps",
    "endpoints",
    "tested"
  ],
  "onet-14726-document-test-plans-testing-test": [
    "cases",
    "failed",
    "passed"
  ],
  "onet-14745-develop-web-site-performance-metrics": [
    "cls_x1000",
    "inp_ms",
    "ttfb_ms"
  ],
  "onet-14747-document-installation-configuration-allow-mainten": [
    "env_vars",
    "steps",
    "verified"
  ],
  "onet-14753-document-application-web-site-changes": [
    "approved",
    "changes",
    "logged"
  ],
  "onet-14759-develop-document-style-guidelines-web": [
    "brand_err",
    "compliant",
    "pages"
  ],
  "onet-14761-check-analyze-operating-application-log": [
    "err_5xx",
    "max_bps",
    "reqs"
  ],
  "onet-14765-test-new-software-packages-use": [
    "checks",
    "cve_cnt",
    "passed"
  ],
  "onet-16240-develop-configure-document-management-features": [
    "acl_ok",
    "docs",
    "indexed"
  ],
  "onet-21698-develop-validate-document-test-routines": [
    "routines",
    "sched_ok",
    "validated"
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
        "ck_map": "cookie-banner-consent-map",
        "css_spc": "css-specificity-audit",
        "css_tok": "css-tokens-from-figma",
        "eml_css": "email-html-inline-audit",
        "fav_tag": "favicon-head-tags-gen",
    }

    def fn_check_ck_map(tid, d, u):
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
        n = u.int_in(d["scripts"], 1, 1000)
        g = u.int_in(d["gated"], 0, 1000)
        e = u.int_in(d["ess_cnt"], 0, 1000)
        if any(x is None for x in (n, g, e)) or e + g > n:
            return u.inv(tid, "bad_input")
        cov = e + g
        leak = n - cov
        rate = rhe(10000 * cov, n)
        return {
            "task_id": tid,
            "status": "valid",
            "ungated": leak,
            "cov_bps": rate,
            "strict_ok": leak <= 0,
        }

    def fn_check_css_spc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        cap = u.int_in(d["max_imp"], 0, 1000)
        txt = d["css_txt"]
        if cap is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        items = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(items) < 1 or len(items) > 15:
            return u.inv(tid, "bad_input")
        ic = hc = peak = 0
        for it in items:
            a = it.find("{")
            b = it.rfind("}")
            if a <= 0 or b != len(it) - 1:
                return u.inv(tid, "bad_input")
            sel = it[:a].strip()
            body = it[a + 1:b].strip()
            if not sel or not body:
                return u.inv(tid, "bad_input")
            c_id = c_cl = c_el = 0
            norm = sel
            for sep in (">", "+", "~"):
                norm = norm.replace(sep, " ")
            for tk in norm.split():
                if tk == "*":
                    continue
                if tk[0] == "#":
                    c_id += 1
                elif tk[0] in ".[:" :
                    c_cl += 1
                else:
                    c_el += 1
                    c_id += tk.count("#")
                    c_cl += tk.count(".")
            score = 100 * c_id + 10 * c_cl + c_el
            if score > peak:
                peak = score
            if c_id >= 2 or score >= 120:
                hc += 1
            for st in body.split(";"):
                s0 = st.strip()
                if not s0:
                    continue
                if ":" not in s0:
                    return u.inv(tid, "bad_input")
                if "!important" in s0.lower():
                    ic += 1
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(items),
            "imp_count": ic,
            "hi_spec_count": hc,
            "max_spec_score": peak,
            "within_cap": (ic <= cap) and (hc == 0),
        }

    def fn_check_css_tok(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        def check_v(k, v):
            if k == "color":
                return len(v) in {4, 7} and v[0] == "#" and set(v[1:]).issubset(set("0123456789abcdefABCDEF"))
            if k == "dim":
                if v == "0":
                    return True
                for suf in ("rem", "px", "em", "%"):
                    if v.endswith(suf):
                        return u.csv_int(v[:-len(suf)], 0, 10000) is not None
                return False
            return u.csv_int(v, 0, 10000) is not None

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["tokens_kv"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        recs = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(recs) < 1 or len(recs) > 20:
            return u.inv(tid, "bad_input")
        names = set()
        vn = bn = dn = 0
        for rec in recs:
            ep = rec.find("=")
            tp_i = rec.find("~", ep + 1)
            if ep <= 0 or tp_i <= ep + 1 or tp_i == len(rec) - 1:
                return u.inv(tid, "bad_input")
            nm = rec[:ep].strip()
            kt = rec[ep + 1:tp_i].strip()
            vl = rec[tp_i + 1:].strip()
            if not nm or kt not in {"color", "dim", "num"} or not vl:
                return u.inv(tid, "bad_input")
            cn = "--" + nm.replace(".", "-").lower()
            if cn in names:
                dn += 1
            names.add(cn)
            if check_v(kt, vl):
                vn += 1
            else:
                bn += 1
        return {
            "task_id": tid,
            "status": "valid",
            "token_count": len(recs),
            "valid_count": vn,
            "invalid_count": bn,
            "dup_count": dn,
            "valid_bps": rhe(vn * 10000, len(recs)),
            "clean_tok": (bn + dn) == 0,
        }

    def fn_check_eml_css(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["email_html"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = txt.strip()
        if len(s) < 5 or len(s) > 800 or "<" not in s or ">" not in s:
            return u.inv(tid, "bad_input")
        lw = s.lower()
        sb = lw.count("<style")
        il = lw.count("style='")
        tb = lw.count("<table")
        bp = 0
        for kw in ("display:flex", "display:grid", "position:fixed", "position:sticky", "box-shadow", "clip-path"):
            bp += lw.count(kw)
        return {
            "task_id": tid,
            "status": "valid",
            "style_blocks": sb,
            "inlined_count": il,
            "table_count": tb,
            "bad_prop_count": bp,
            "mail_ready": (sb == 0) and (bp == 0) and (il > 0),
        }

    def fn_check_fav_tag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["asset_list"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        fs = [x.strip().lower() for x in txt.strip().split("|") if x.strip()]
        if len(fs) < 1 or len(fs) > 15 or len(set(fs)) != len(fs):
            return u.inv(tid, "bad_input")
        for fn in fs:
            if "." not in fn or " " in fn:
                return u.inv(tid, "bad_input")
        ico = svg = app = p192 = p512 = False
        pc = 0
        for fn in fs:
            if fn.endswith(".ico"):
                ico = True
            elif fn.endswith(".svg"):
                svg = True
            elif fn.endswith(".png"):
                pc += 1
                if "apple-touch-icon" in fn:
                    app = True
                if "192" in fn:
                    p192 = True
                if "512" in fn:
                    p512 = True
        ht = int(ico) + int(svg) + int(app) + int(p192 and p512)
        return {
            "task_id": tid,
            "status": "valid",
            "asset_count": len(fs),
            "png_count": pc,
            "has_ico": ico,
            "has_svg": svg,
            "has_apple_180": app,
            "head_tag_count": ht,
            "modern_set": ico and svg and app and p192 and p512,
        }

    CHECK_FNS = {
        "cookie-banner-consent-map": fn_check_ck_map,
        "css-specificity-audit": fn_check_css_spc,
        "css-tokens-from-figma": fn_check_css_tok,
        "email-html-inline-audit": fn_check_eml_css,
        "favicon-head-tags-gen": fn_check_fav_tag,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "hdg_out": "html-heading-outline-lint",
        "icu_msg": "i18n-icu-message-lint",
        "kbd_foc": "keyboard-focus-audit",
        "lh_bud": "lighthouse-budget-audit",
        "cod_evl": "onet-14700-evaluate-code-valid-properly-structured",
    }

    def fn_check_hdg_out(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["doc_html"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = txt.strip()
        if len(s) < 5 or len(s) > 800 or "<" not in s or ">" not in s:
            return u.inv(tid, "bad_input")
        lw = s.lower()
        hdgs = []
        i = 0
        while i < len(lw):
            a = lw.find("<", i)
            if a == -1:
                break
            b = lw.find(">", a + 1)
            if b == -1:
                return u.inv(tid, "bad_input")
            tk = lw[a + 1:b].strip()
            if len(tk) >= 2 and tk[0] == "h" and "1" <= tk[1] <= "6" and (len(tk) == 2 or tk[2] == " "):
                n = ord(tk[1]) - 48
                if lw.find("</h" + tk[1] + ">", b + 1) == -1:
                    return u.inv(tid, "bad_input")
                hdgs.append(n)
            i = b + 1
        if not hdgs:
            return u.inv(tid, "bad_input")
        h1 = sum(1 for x in hdgs if x == 1)
        sk = 0
        for j in range(1, len(hdgs)):
            if hdgs[j] - hdgs[j - 1] > 1:
                sk += 1
        lm = lw.count("<header") + lw.count("<nav") + lw.count("<main") + lw.count("<aside") + lw.count("<footer")
        hm = lw.count("<main") == 1
        return {
            "task_id": tid,
            "status": "valid",
            "heading_count": len(hdgs),
            "h1_count": h1,
            "skip_count": sk,
            "landmark_count": lm,
            "has_main": hm,
            "outline_ok": (h1 == 1) and (sk == 0) and hm and (lm > 0),
        }

    def fn_check_icu_msg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["msgs"], 1, 10**6)
        b = u.int_in(d["brace_err"], 0, 10**6)
        p = u.int_in(d["plur_err"], 0, 10**6)
        if any(v is None for v in (m, b, p)) or p + b > m:
            return u.inv(tid, "bad_input")
        bad = p + b
        rate = rhe(10000 * (m - bad), m)
        return {
            "task_id": tid,
            "status": "valid",
            "err_cnt": bad,
            "clean_bps": rate,
            "icu_ok": bad <= 0,
        }

    def fn_check_kbd_foc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["ui_html"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = txt.strip()
        if len(s) < 5 or len(s) > 800 or "<" not in s or ">" not in s:
            return u.inv(tid, "bad_input")
        lw = s.lower()
        nat = {"button", "a", "input", "select", "textarea"}
        cn = pt = bd = tr = 0
        i = 0
        while i < len(lw):
            a = lw.find("<", i)
            if a == -1:
                break
            b = lw.find(">", a + 1)
            if b == -1:
                return u.inv(tid, "bad_input")
            seg = lw[a + 1:b].strip()
            if seg and seg[0] != "/":
                if seg[-1] == "/":
                    seg = seg[:-1].strip()
                toks = seg.split()
                tg = toks[0]
                am = {}
                for tk in toks[1:]:
                    ep = tk.find("=")
                    if ep > 0:
                        k, v = tk[:ep], tk[ep + 1:]
                        if len(v) >= 2 and v[0] == "'" and v[-1] == "'":
                            am[k] = v[1:-1]
                if (tg in nat) or ("tabindex" in am) or ("onclick" in am):
                    cn += 1
                    if "tabindex" in am:
                        val = u.csv_int(am["tabindex"], -1, 1000)
                        if val is None:
                            return u.inv(tid, "bad_input")
                        if val > 0:
                            pt += 1
                        if val >= 50:
                            tr += 1
                    if tg in {"div", "span"} and "onclick" in am:
                        if am.get("tabindex") != "0" or "onkeydown" not in am:
                            bd += 1
                    if "focus()" in am.get("onblur", ""):
                        tr += 1
            i = b + 1
        if cn == 0:
            return u.inv(tid, "bad_input")
        tot = pt + bd + tr
        return {
            "task_id": tid,
            "status": "valid",
            "control_count": cn,
            "pos_tabindex": pt,
            "div_click_no_key": bd,
            "trap_count": tr,
            "issues": tot,
            "kbd_safe": tot == 0,
        }

    def fn_check_lh_bud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["perf_sc"], 0, 100)
        m = u.int_in(d["min_perf"], 1, 100)
        l = u.int_in(d["lcp_ms"], 100, 60000)
        k = u.int_in(d["max_lcp"], 100, 60000)
        if any(v is None for v in (p, m, l, k)):
            return u.inv(tid, "bad_input")
        pm = p - m
        ov = l - k if l > k else 0
        return {
            "task_id": tid,
            "status": "valid",
            "perf_margin": pm,
            "lcp_over_ms": ov,
            "budget_pass": (pm >= 0) and (ov == 0),
        }

    def fn_check_cod_evl(tid, d, u):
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
        n = u.int_in(d["files"], 1, 10**6)
        l = u.int_in(d["lint_ok"], 0, 10**6)
        t = u.int_in(d["type_ok"], 0, 10**6)
        if any(x is None for x in (n, l, t)) or l > n or t > n:
            return u.inv(tid, "bad_input")
        low = l if l < t else t
        rate = rhe(10000 * low, n)
        return {
            "task_id": tid,
            "status": "valid",
            "clean_files": low,
            "clean_bps": rate,
            "ship_ok": low == n,
        }

    CHECK_FNS = {
        "html-heading-outline-lint": fn_check_hdg_out,
        "i18n-icu-message-lint": fn_check_icu_msg,
        "keyboard-focus-audit": fn_check_kbd_foc,
        "lighthouse-budget-audit": fn_check_lh_bud,
        "onet-14700-evaluate-code-valid-properly-structured": fn_check_cod_evl,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "web_cod": "onet-14707-write-supporting-code-web-applications",
        "tst_pln": "onet-14726-document-test-plans-testing-test",
        "web_prf": "onet-14745-develop-web-site-performance-metrics",
        "cfg_doc": "onet-14747-document-installation-configuration-allow-mainten",
        "chg_doc": "onet-14753-document-application-web-site-changes",
    }

    def fn_check_web_cod(tid, d, u):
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
        e = u.int_in(d["endpoints"], 1, 10**5)
        t = u.int_in(d["tested"], 0, 10**5)
        c = u.int_in(d["cov_bps"], 0, 10000)
        if any(x is None for x in (e, t, c)) or t > e:
            return u.inv(tid, "bad_input")
        rem = e - t
        rate = rhe(10000 * t, e)
        ok = (rem == 0) and (not (c < 8000))
        return {
            "task_id": tid,
            "status": "valid",
            "untested": rem,
            "test_bps": rate,
            "ready_rel": ok,
        }

    def fn_check_tst_pln(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["cases"], 1, 10**6)
        p = u.int_in(d["passed"], 0, 10**6)
        f = u.int_in(d["failed"], 0, 10**6)
        if any(v is None for v in (n, p, f)) or f + p > n:
            return u.inv(tid, "bad_input")
        rem = n - (p + f)
        rate = he(10000 * p, n)
        return {
            "task_id": tid,
            "status": "valid",
            "skipped": rem,
            "pass_bps": rate,
            "green_run": (f + rem) == 0,
        }

    def fn_check_web_prf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["ttfb_ms"], 1, 30000)
        i = u.int_in(d["inp_ms"], 1, 10000)
        c = u.int_in(d["cls_x1000"], 0, 5000)
        if any(x is None for x in (t, i, c)):
            return u.inv(tid, "bad_input")
        a = not (t > 800)
        b = not (i > 200)
        ok = a and b and (not (c > 100))
        return {
            "task_id": tid,
            "status": "valid",
            "ttfb_good": a,
            "inp_good": b,
            "cwv_pass": ok,
        }

    def fn_check_cfg_doc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["steps"], 1, 1000)
        v = u.int_in(d["verified"], 0, 1000)
        e = u.int_in(d["env_vars"], 0, 1000)
        if any(x is None for x in (s, v, e)) or v > s:
            return u.inv(tid, "bad_input")
        rem = s - v
        rate = rhe(10000 * v, s)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified": rem,
            "ver_bps": rate,
            "repeatable": rem <= 0,
        }

    def fn_check_chg_doc(tid, d, u):
        def he(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["changes"], 1, 10**5)
        l = u.int_in(d["logged"], 0, 10**5)
        a = u.int_in(d["approved"], 0, 10**5)
        if any(x is None for x in (n, l, a)) or l > n or a > n:
            return u.inv(tid, "bad_input")
        gap = n - l
        rate = he(10000 * l, n)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged": gap,
            "log_bps": rate,
            "audit_ready": (gap + (n - a)) == 0,
        }

    CHECK_FNS = {
        "onet-14707-write-supporting-code-web-applications": fn_check_web_cod,
        "onet-14726-document-test-plans-testing-test": fn_check_tst_pln,
        "onet-14745-develop-web-site-performance-metrics": fn_check_web_prf,
        "onet-14747-document-installation-configuration-allow-mainten": fn_check_cfg_doc,
        "onet-14753-document-application-web-site-changes": fn_check_chg_doc,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "sty_gde": "onet-14759-develop-document-style-guidelines-web",
        "log_chk": "onet-14761-check-analyze-operating-application-log",
        "pkg_tst": "onet-14765-test-new-software-packages-use",
        "dms_cfg": "onet-16240-develop-configure-document-management-features",
        "tst_rtn": "onet-21698-develop-validate-document-test-routines",
    }

    def fn_check_sty_gde(tid, d, u):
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
        p = u.int_in(d["pages"], 1, 10**5)
        c = u.int_in(d["compliant"], 0, 10**5)
        b = u.int_in(d["brand_err"], 0, 10**5)
        if any(x is None for x in (p, c, b)) or c > p:
            return u.inv(tid, "bad_input")
        gap = p - c
        rate = rhe(10000 * c, p)
        return {
            "task_id": tid,
            "status": "valid",
            "non_comp": gap,
            "comp_bps": rate,
            "brand_ok": (gap + b) == 0,
        }

    def fn_check_log_chk(tid, d, u):
        def he(n, q):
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
        r = u.int_in(d["reqs"], 1, 10**9)
        e = u.int_in(d["err_5xx"], 0, 10**9)
        m = u.int_in(d["max_bps"], 1, 5000)
        if any(v is None for v in (r, e, m)) or e > r:
            return u.inv(tid, "bad_input")
        rate = he(10000 * e, r)
        good = r - e
        return {
            "task_id": tid,
            "status": "valid",
            "err_bps": rate,
            "ok_reqs": good,
            "slo_ok": not (rate > m),
        }

    def fn_check_pkg_tst(tid, d, u):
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
        n = u.int_in(d["checks"], 1, 10**5)
        p = u.int_in(d["passed"], 0, 10**5)
        c = u.int_in(d["cve_cnt"], 0, 10000)
        if any(x is None for x in (n, p, c)) or p > n:
            return u.inv(tid, "bad_input")
        bad = n - p
        rate = rhe(10000 * p, n)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": bad,
            "pass_bps": rate,
            "adopt_ok": (bad + c) == 0,
        }

    def fn_check_dms_cfg(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["docs"], 1, 10**7)
        i = u.int_in(d["indexed"], 0, 10**7)
        a = u.int_in(d["acl_ok"], 0, 10**7)
        if any(v is None for v in (n, i, a)) or i > n or a > n:
            return u.inv(tid, "bad_input")
        ok_d = i if i < a else a
        rate = he(10000 * ok_d, n)
        return {
            "task_id": tid,
            "status": "valid",
            "ready_docs": ok_d,
            "ready_bps": rate,
            "dms_ok": n - ok_d == 0,
        }

    def fn_check_tst_rtn(tid, d, u):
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
        n = u.int_in(d["routines"], 1, 10**5)
        v = u.int_in(d["validated"], 0, 10**5)
        s = u.int_in(d["sched_ok"], 0, 10**5)
        if any(x is None for x in (n, v, s)) or v > n or s > n:
            return u.inv(tid, "bad_input")
        low = v if v < s else s
        rate = rhe(10000 * low, n)
        return {
            "task_id": tid,
            "status": "valid",
            "ready_rtn": low,
            "ready_bps": rate,
            "sched_ready": n - low == 0,
        }

    CHECK_FNS = {
        "onet-14759-develop-document-style-guidelines-web": fn_check_sty_gde,
        "onet-14761-check-analyze-operating-application-log": fn_check_log_chk,
        "onet-14765-test-new-software-packages-use": fn_check_pkg_tst,
        "onet-16240-develop-configure-document-management-features": fn_check_dms_cfg,
        "onet-21698-develop-validate-document-test-routines": fn_check_tst_rtn,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Third-party script list to strict consent-category gating config": "cookie-banner-consent-map",
  "Stylesheet CSS to !important & high-specificity selector report": "css-specificity-audit",
  "Design-token JSON to validated CSS custom properties": "css-tokens-from-figma",
  "HTML email template to Outlook/Gmail CSS compatibility checklist": "email-html-inline-audit",
  "Generated icon asset list to minimal modern HTML <head> icon tags": "favicon-head-tags-gen",
  "HTML document to H1-H6 hierarchy & landmark accessibility audit": "html-heading-outline-lint",
  "ICU MessageFormat translation strings to brace & plural syntax audit": "i18n-icu-message-lint",
  "Interactive HTML snippet to tabindex & keyboard-trap audit JSON": "keyboard-focus-audit",
  "Lighthouse JSON report + budgets to pass/fail perf regression card": "lighthouse-budget-audit",
  "Evaluate code to ensure that it is valid, is properly structured, meets industry standards": "onet-14700-evaluate-code-valid-properly-structured",
  "Write supporting code for Web applications or Web sites": "onet-14707-write-supporting-code-web-applications",
  "Document test plans, testing procedures, or test results": "onet-14726-document-test-plans-testing-test",
  "Develop Web site performance metrics": "onet-14745-develop-web-site-performance-metrics",
  "Document installation or configuration procedures to allow maintenance and repetition": "onet-14747-document-installation-configuration-allow-mainten",
  "Document application and Web site changes or change procedures": "onet-14753-document-application-web-site-changes",
  "Develop or document style guidelines for Web site content": "onet-14759-develop-document-style-guidelines-web",
  "Check and analyze operating system or application log files regularly to verify proper system performance": "onet-14761-check-analyze-operating-application-log",
  "Test new software packages for use in Web operations or other applications": "onet-14765-test-new-software-packages-use",
  "Develop or configure document management system features": "onet-16240-develop-configure-document-management-features",
  "Develop, validate, and document test routines and schedules": "onet-21698-develop-validate-document-test-routines"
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
