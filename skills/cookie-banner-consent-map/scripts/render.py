#!/usr/bin/env python3
"""Deterministic renderer for cookie-banner-consent-map."""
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

    def fn_render_ck_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["scripts"], 1, 1000)
        gt = u.int_in(d["gated"], 0, 1000)
        es = u.int_in(d["ess_cnt"], 0, 1000)
        if None in (sc, gt, es) or gt + es > sc:
            return u.inv(tid, "bad_input")
        ug = sc - gt - es
        return {
            "task_id": tid,
            "status": "valid",
            "ungated": ug,
            "cov_bps": u.div_he((gt + es) * 10000, sc),
            "strict_ok": ug == 0,
        }

    def fn_render_css_spc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["css_txt"]
        mi = u.int_in(d["max_imp"], 0, 1000)
        if mi is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rules = [r.strip() for r in raw.strip().split("|") if r.strip()]
        if not (1 <= len(rules) <= 15):
            return u.inv(tid, "bad_input")
        imp_c = hi_c = max_sc = 0
        for rule in rules:
            lb = rule.find("{")
            rb = rule.rfind("}")
            if lb <= 0 or rb != len(rule) - 1:
                return u.inv(tid, "bad_input")
            sel = rule[:lb].strip()
            decls = rule[lb + 1:rb].strip()
            if not sel or not decls:
                return u.inv(tid, "bad_input")
            ids = cls = elm = 0
            for tok in sel.replace(">", " ").replace("+", " ").replace("~", " ").split():
                if tok == "*":
                    continue
                if tok.startswith("#"):
                    ids += 1
                elif tok.startswith(".") or tok.startswith("[") or tok.startswith(":"):
                    cls += 1
                else:
                    elm += 1
                    ids += tok.count("#")
                    cls += tok.count(".")
            sc = ids * 100 + cls * 10 + elm
            if sc > max_sc:
                max_sc = sc
            if ids >= 2 or sc >= 120:
                hi_c += 1
            for decl in decls.split(";"):
                dl = decl.strip()
                if not dl:
                    continue
                if ":" not in dl:
                    return u.inv(tid, "bad_input")
                if "!important" in dl.lower():
                    imp_c += 1
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(rules),
            "imp_count": imp_c,
            "hi_spec_count": hi_c,
            "max_spec_score": max_sc,
            "within_cap": imp_c <= mi and hi_c == 0,
        }

    def fn_render_css_tok(tid, d, u):
        def val_ok(tp, val):
            if tp == "color":
                return val.startswith("#") and len(val) in (4, 7) and all(c in "0123456789abcdefABCDEF" for c in val[1:])
            if tp == "dim":
                if val == "0":
                    return True
                for unit in ("rem", "px", "em", "%"):
                    if val.endswith(unit):
                        num = val[:-len(unit)]
                        return u.csv_int(num, 0, 10000) is not None
                return False
            if tp == "num":
                return u.csv_int(val, 0, 10000) is not None
            return False

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["tokens_kv"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.strip().split("|") if r.strip()]
        if not (1 <= len(rows) <= 20):
            return u.inv(tid, "bad_input")
        seen = set()
        ok_n = bad_n = dup_n = 0
        for row in rows:
            if "=" not in row:
                return u.inv(tid, "bad_input")
            nm, rest = row.split("=", 1)
            if "~" not in rest:
                return u.inv(tid, "bad_input")
            tp, val = rest.split("~", 1)
            nm, tp, val = nm.strip(), tp.strip(), val.strip()
            if not nm or tp not in ("color", "dim", "num") or not val:
                return u.inv(tid, "bad_input")
            css_var = "--" + nm.replace(".", "-").lower()
            if css_var in seen:
                dup_n += 1
            seen.add(css_var)
            if val_ok(tp, val):
                ok_n += 1
            else:
                bad_n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "token_count": len(rows),
            "valid_count": ok_n,
            "invalid_count": bad_n,
            "dup_count": dup_n,
            "valid_bps": u.div_he(ok_n * 10000, len(rows)),
            "clean_tok": bad_n == 0 and dup_n == 0,
        }

    def fn_render_eml_css(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["email_html"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (5 <= len(s) <= 800) or "<" not in s or ">" not in s:
            return u.inv(tid, "bad_input")
        low = s.lower()
        st_blk = low.count("<style")
        inlined = low.count("style='")
        tables = low.count("<table")
        bad_pats = ("display:flex", "display:grid", "position:fixed", "position:sticky", "box-shadow", "clip-path")
        bad_p = sum(low.count(p) for p in bad_pats)
        return {
            "task_id": tid,
            "status": "valid",
            "style_blocks": st_blk,
            "inlined_count": inlined,
            "table_count": tables,
            "bad_prop_count": bad_p,
            "mail_ready": st_blk == 0 and bad_p == 0 and inlined >= 1,
        }

    def fn_render_fav_tag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["asset_list"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        files = [f.strip().lower() for f in raw.strip().split("|") if f.strip()]
        if not (1 <= len(files) <= 15) or len(set(files)) != len(files):
            return u.inv(tid, "bad_input")
        if any("." not in f or " " in f for f in files):
            return u.inv(tid, "bad_input")
        has_ico = any(f.endswith(".ico") for f in files)
        has_svg = any(f.endswith(".svg") for f in files)
        has_app = any("apple-touch-icon" in f and f.endswith(".png") for f in files)
        has_192 = any("192" in f and f.endswith(".png") for f in files)
        has_512 = any("512" in f and f.endswith(".png") for f in files)
        png_c = sum(1 for f in files if f.endswith(".png"))
        tags = (1 if has_ico else 0) + (1 if has_svg else 0) + (1 if has_app else 0) + (1 if (has_192 and has_512) else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "asset_count": len(files),
            "png_count": png_c,
            "has_ico": has_ico,
            "has_svg": has_svg,
            "has_apple_180": has_app,
            "head_tag_count": tags,
            "modern_set": has_ico and has_svg and has_app and has_192 and has_512,
        }

    RENDER_FNS = {
        "cookie-banner-consent-map": fn_render_ck_map,
        "css-specificity-audit": fn_render_css_spc,
        "css-tokens-from-figma": fn_render_css_tok,
        "email-html-inline-audit": fn_render_eml_css,
        "favicon-head-tags-gen": fn_render_fav_tag,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "hdg_out": "html-heading-outline-lint",
        "icu_msg": "i18n-icu-message-lint",
        "kbd_foc": "keyboard-focus-audit",
        "lh_bud": "lighthouse-budget-audit",
        "cod_evl": "onet-14700-evaluate-code-valid-properly-structured",
    }

    def fn_render_hdg_out(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["doc_html"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (5 <= len(s) <= 800) or "<" not in s or ">" not in s:
            return u.inv(tid, "bad_input")
        low = s.lower()
        levels = []
        pos = 0
        while pos < len(low):
            lt = low.find("<", pos)
            if lt == -1:
                break
            gt = low.find(">", lt + 1)
            if gt == -1:
                return u.inv(tid, "bad_input")
            tag = low[lt + 1:gt].strip()
            if len(tag) >= 2 and tag[0] == "h" and tag[1] in "123456" and (len(tag) == 2 or tag[2] == " "):
                lvl = int(tag[1])
                if f"</h{lvl}>" not in low[gt + 1:]:
                    return u.inv(tid, "bad_input")
                levels.append(lvl)
            pos = gt + 1
        if not levels:
            return u.inv(tid, "bad_input")
        h1_c = sum(1 for lv in levels if lv == 1)
        skips = sum(1 for i in range(1, len(levels)) if levels[i] > levels[i - 1] + 1)
        lm_tags = ("<header", "<nav", "<main", "<aside", "<footer")
        lm_c = sum(low.count(t) for t in lm_tags)
        has_main = low.count("<main") == 1
        return {
            "task_id": tid,
            "status": "valid",
            "heading_count": len(levels),
            "h1_count": h1_c,
            "skip_count": skips,
            "landmark_count": lm_c,
            "has_main": has_main,
            "outline_ok": h1_c == 1 and skips == 0 and has_main and lm_c >= 1,
        }

    def fn_render_icu_msg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ms = u.int_in(d["msgs"], 1, 10**6)
        be = u.int_in(d["brace_err"], 0, 10**6)
        pe = u.int_in(d["plur_err"], 0, 10**6)
        if None in (ms, be, pe) or be + pe > ms:
            return u.inv(tid, "bad_input")
        er = be + pe
        return {
            "task_id": tid,
            "status": "valid",
            "err_cnt": er,
            "clean_bps": u.div_he((ms - er) * 10000, ms),
            "icu_ok": er == 0,
        }

    def fn_render_kbd_foc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["ui_html"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (5 <= len(s) <= 800) or "<" not in s or ">" not in s:
            return u.inv(tid, "bad_input")
        low = s.lower()
        native = {"button", "a", "input", "select", "textarea"}
        ctrls = pos_tab = bad_div = traps = 0
        pos = 0
        while pos < len(low):
            lt = low.find("<", pos)
            if lt == -1:
                break
            gt = low.find(">", lt + 1)
            if gt == -1:
                return u.inv(tid, "bad_input")
            inner = low[lt + 1:gt].strip()
            if inner and not inner.startswith("/"):
                inner_clean = inner[:-1].strip() if inner.endswith("/") else inner
                parts = inner_clean.split()
                tname = parts[0]
                attrs = {}
                for tok in parts[1:]:
                    if "=" in tok:
                        ak, av = tok.split("=", 1)
                        if len(av) >= 2 and av[0] == "'" and av[-1] == "'":
                            attrs[ak] = av[1:-1]
                is_ctrl = (tname in native) or ("tabindex" in attrs) or ("onclick" in attrs)
                if is_ctrl:
                    ctrls += 1
                    if "tabindex" in attrs:
                        tv = u.csv_int(attrs["tabindex"], -1, 1000)
                        if tv is None:
                            return u.inv(tid, "bad_input")
                        if tv > 0:
                            pos_tab += 1
                        if tv >= 50:
                            traps += 1
                    if tname in ("div", "span") and "onclick" in attrs:
                        if attrs.get("tabindex") != "0" or "onkeydown" not in attrs:
                            bad_div += 1
                    if "onblur" in attrs and "focus()" in attrs["onblur"]:
                        traps += 1
            pos = gt + 1
        if ctrls == 0:
            return u.inv(tid, "bad_input")
        iss = pos_tab + bad_div + traps
        return {
            "task_id": tid,
            "status": "valid",
            "control_count": ctrls,
            "pos_tabindex": pos_tab,
            "div_click_no_key": bad_div,
            "trap_count": traps,
            "issues": iss,
            "kbd_safe": iss == 0,
        }

    def fn_render_lh_bud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ps = u.int_in(d["perf_sc"], 0, 100)
        mp = u.int_in(d["min_perf"], 1, 100)
        lc = u.int_in(d["lcp_ms"], 100, 60000)
        ml = u.int_in(d["max_lcp"], 100, 60000)
        if None in (ps, mp, lc, ml):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "perf_margin": ps - mp,
            "lcp_over_ms": max(0, lc - ml),
            "budget_pass": ps >= mp and lc <= ml,
        }

    def fn_render_cod_evl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["files"], 1, 10**6)
        lo = u.int_in(d["lint_ok"], 0, 10**6)
        to = u.int_in(d["type_ok"], 0, 10**6)
        if None in (fl, lo, to) or lo > fl or to > fl:
            return u.inv(tid, "bad_input")
        cln = min(lo, to)
        return {
            "task_id": tid,
            "status": "valid",
            "clean_files": cln,
            "clean_bps": u.div_he(cln * 10000, fl),
            "ship_ok": lo == fl and to == fl,
        }

    RENDER_FNS = {
        "html-heading-outline-lint": fn_render_hdg_out,
        "i18n-icu-message-lint": fn_render_icu_msg,
        "keyboard-focus-audit": fn_render_kbd_foc,
        "lighthouse-budget-audit": fn_render_lh_bud,
        "onet-14700-evaluate-code-valid-properly-structured": fn_render_cod_evl,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "web_cod": "onet-14707-write-supporting-code-web-applications",
        "tst_pln": "onet-14726-document-test-plans-testing-test",
        "web_prf": "onet-14745-develop-web-site-performance-metrics",
        "cfg_doc": "onet-14747-document-installation-configuration-allow-mainten",
        "chg_doc": "onet-14753-document-application-web-site-changes",
    }

    def fn_render_web_cod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ep = u.int_in(d["endpoints"], 1, 10**5)
        ts = u.int_in(d["tested"], 0, 10**5)
        cb = u.int_in(d["cov_bps"], 0, 10000)
        if None in (ep, ts, cb) or ts > ep:
            return u.inv(tid, "bad_input")
        tb = u.div_he(ts * 10000, ep)
        return {
            "task_id": tid,
            "status": "valid",
            "untested": ep - ts,
            "test_bps": tb,
            "ready_rel": ts == ep and cb >= 8000,
        }

    def fn_render_tst_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cases"], 1, 10**6)
        ps = u.int_in(d["passed"], 0, 10**6)
        fl = u.int_in(d["failed"], 0, 10**6)
        if None in (cs, ps, fl) or ps + fl > cs:
            return u.inv(tid, "bad_input")
        sk = cs - ps - fl
        pb = u.div_he(ps * 10000, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "skipped": sk,
            "pass_bps": pb,
            "green_run": fl == 0 and sk == 0,
        }

    def fn_render_web_prf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["ttfb_ms"], 1, 30000)
        ip = u.int_in(d["inp_ms"], 1, 10000)
        cl = u.int_in(d["cls_x1000"], 0, 5000)
        if None in (tb, ip, cl):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "ttfb_good": tb <= 800,
            "inp_good": ip <= 200,
            "cwv_pass": tb <= 800 and ip <= 200 and cl <= 100,
        }

    def fn_render_cfg_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps"], 1, 1000)
        vf = u.int_in(d["verified"], 0, 1000)
        ev = u.int_in(d["env_vars"], 0, 1000)
        if None in (st, vf, ev) or vf > st:
            return u.inv(tid, "bad_input")
        vb = u.div_he(vf * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified": st - vf,
            "ver_bps": vb,
            "repeatable": vf == st,
        }

    def fn_render_chg_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["changes"], 1, 10**5)
        lg = u.int_in(d["logged"], 0, 10**5)
        ap = u.int_in(d["approved"], 0, 10**5)
        if None in (ch, lg, ap) or lg > ch or ap > ch:
            return u.inv(tid, "bad_input")
        lb = u.div_he(lg * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged": ch - lg,
            "log_bps": lb,
            "audit_ready": lg == ch and ap == ch,
        }

    RENDER_FNS = {
        "onet-14707-write-supporting-code-web-applications": fn_render_web_cod,
        "onet-14726-document-test-plans-testing-test": fn_render_tst_pln,
        "onet-14745-develop-web-site-performance-metrics": fn_render_web_prf,
        "onet-14747-document-installation-configuration-allow-mainten": fn_render_cfg_doc,
        "onet-14753-document-application-web-site-changes": fn_render_chg_doc,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "sty_gde": "onet-14759-develop-document-style-guidelines-web",
        "log_chk": "onet-14761-check-analyze-operating-application-log",
        "pkg_tst": "onet-14765-test-new-software-packages-use",
        "dms_cfg": "onet-16240-develop-configure-document-management-features",
        "tst_rtn": "onet-21698-develop-validate-document-test-routines",
    }

    def fn_render_sty_gde(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 10**5)
        cm = u.int_in(d["compliant"], 0, 10**5)
        be = u.int_in(d["brand_err"], 0, 10**5)
        if None in (pg, cm, be) or cm > pg:
            return u.inv(tid, "bad_input")
        cb = u.div_he(cm * 10000, pg)
        return {
            "task_id": tid,
            "status": "valid",
            "non_comp": pg - cm,
            "comp_bps": cb,
            "brand_ok": cm == pg and be == 0,
        }

    def fn_render_log_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs"], 1, 10**9)
        e5 = u.int_in(d["err_5xx"], 0, 10**9)
        mb = u.int_in(d["max_bps"], 1, 5000)
        if None in (rq, e5, mb) or e5 > rq:
            return u.inv(tid, "bad_input")
        eb = u.div_he(e5 * 10000, rq)
        return {
            "task_id": tid,
            "status": "valid",
            "err_bps": eb,
            "ok_reqs": rq - e5,
            "slo_ok": eb <= mb,
        }

    def fn_render_pkg_tst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["checks"], 1, 10**5)
        ps = u.int_in(d["passed"], 0, 10**5)
        cv = u.int_in(d["cve_cnt"], 0, 10000)
        if None in (ch, ps, cv) or ps > ch:
            return u.inv(tid, "bad_input")
        pb = u.div_he(ps * 10000, ch)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": ch - ps,
            "pass_bps": pb,
            "adopt_ok": ps == ch and cv == 0,
        }

    def fn_render_dms_cfg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["docs"], 1, 10**7)
        ix = u.int_in(d["indexed"], 0, 10**7)
        ao = u.int_in(d["acl_ok"], 0, 10**7)
        if None in (dc, ix, ao) or ix > dc or ao > dc:
            return u.inv(tid, "bad_input")
        rdy = min(ix, ao)
        return {
            "task_id": tid,
            "status": "valid",
            "ready_docs": rdy,
            "ready_bps": u.div_he(rdy * 10000, dc),
            "dms_ok": rdy == dc,
        }

    def fn_render_tst_rtn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["routines"], 1, 10**5)
        vl = u.int_in(d["validated"], 0, 10**5)
        so = u.int_in(d["sched_ok"], 0, 10**5)
        if None in (rt, vl, so) or vl > rt or so > rt:
            return u.inv(tid, "bad_input")
        ok_r = min(vl, so)
        return {
            "task_id": tid,
            "status": "valid",
            "ready_rtn": ok_r,
            "ready_bps": u.div_he(ok_r * 10000, rt),
            "sched_ready": ok_r == rt,
        }

    RENDER_FNS = {
        "onet-14759-develop-document-style-guidelines-web": fn_render_sty_gde,
        "onet-14761-check-analyze-operating-application-log": fn_render_log_chk,
        "onet-14765-test-new-software-packages-use": fn_render_pkg_tst,
        "onet-16240-develop-configure-document-management-features": fn_render_dms_cfg,
        "onet-21698-develop-validate-document-test-routines": fn_render_tst_rtn,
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
