#!/usr/bin/env python3
"""Clean-room independent verifier for onet-9351-estimate-measure-light-levels-distances."""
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
  "onet-9351-estimate-measure-light-levels-distances": "onet-9351-estimate-measure-light-levels-distances",
  "onet-9355-project-goals-locations-equipment-needs": "onet-9355-project-goals-locations-equipment-needs",
  "onet-9366-develop-visual-aids-charts-use": "onet-9366-develop-visual-aids-charts-use",
  "ops-docs-acronym-glossary-build": "ops-docs-acronym-glossary-build",
  "ops-docs-anchor-fragment-verify": "ops-docs-anchor-fragment-verify",
  "ops-docs-api-error-code-table": "ops-docs-api-error-code-table",
  "ops-docs-asciidoc-include-check": "ops-docs-asciidoc-include-check",
  "ops-docs-bibtex-doi-format-lint": "ops-docs-bibtex-doi-format-lint",
  "ops-docs-broken-relative-assets": "ops-docs-broken-relative-assets",
  "ops-docs-changelog-semver-order": "ops-docs-changelog-semver-order",
  "ops-docs-cli-manpage-roff-lint": "ops-docs-cli-manpage-roff-lint",
  "ops-docs-codeblock-lang-lint": "ops-docs-codeblock-lang-lint",
  "ops-docs-csl-bibliography-sort": "ops-docs-csl-bibliography-sort",
  "ops-docs-docbook-xml-xref-check": "ops-docs-docbook-xml-xref-check",
  "ops-docs-docusaurus-sidebar-qa": "ops-docs-docusaurus-sidebar-qa",
  "ops-docs-envvar-reference-sync": "ops-docs-envvar-reference-sync",
  "ops-docs-epub-css-epubcheck-qa": "ops-docs-epub-css-epubcheck-qa",
  "ops-docs-glossary-circular-def": "ops-docs-glossary-circular-def",
  "ops-docs-grant-proposal-page-cap": "ops-docs-grant-proposal-page-cap",
  "ops-docs-graphql-sdl-doc-audit": "ops-docs-graphql-sdl-doc-audit"
}
REQ_FIELDS = {
  "onet-9351-estimate-measure-light-levels-distances": [
    "lux_val",
    "min_lux",
    "dist_cm",
    "max_cm"
  ],
  "onet-9355-project-goals-locations-equipment-needs": [
    "sites",
    "kits_req",
    "kits_av",
    "crew_n"
  ],
  "onet-9366-develop-visual-aids-charts-use": [
    "charts",
    "approved",
    "series",
    "font_pt"
  ],
  "ops-docs-acronym-glossary-build": [
    "acros",
    "expanded",
    "dups",
    "orphans"
  ],
  "ops-docs-anchor-fragment-verify": [
    "doc"
  ],
  "ops-docs-api-error-code-table": [
    "codes",
    "doc_cnt",
    "undoc",
    "dup_c"
  ],
  "ops-docs-asciidoc-include-check": [
    "incs",
    "found",
    "miss_n",
    "cycles"
  ],
  "ops-docs-bibtex-doi-format-lint": [
    "bibtex"
  ],
  "ops-docs-broken-relative-assets": [
    "md_refs",
    "public_files"
  ],
  "ops-docs-changelog-semver-order": [
    "changelog"
  ],
  "ops-docs-cli-manpage-roff-lint": [
    "roff",
    "cli_help"
  ],
  "ops-docs-codeblock-lang-lint": [
    "blocks"
  ],
  "ops-docs-csl-bibliography-sort": [
    "refs",
    "sorted_r",
    "swaps",
    "dup_r"
  ],
  "ops-docs-docbook-xml-xref-check": [
    "xml"
  ],
  "ops-docs-docusaurus-sidebar-qa": [
    "sidebar_ids",
    "mdx_docs"
  ],
  "ops-docs-envvar-reference-sync": [
    "vars_n",
    "doc_n",
    "undoc_n",
    "stale_n"
  ],
  "ops-docs-epub-css-epubcheck-qa": [
    "opf_manifest",
    "spine_ids",
    "disk_files"
  ],
  "ops-docs-glossary-circular-def": [
    "entries"
  ],
  "ops-docs-grant-proposal-page-cap": [
    "pages",
    "cap_pg",
    "refs_pg",
    "figs"
  ],
  "ops-docs-graphql-sdl-doc-audit": [
    "sdl"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-9351-estimate-measure-light-levels-distances": [
    "dist_cm",
    "lux_val",
    "max_cm",
    "min_lux"
  ],
  "onet-9355-project-goals-locations-equipment-needs": [
    "crew_n",
    "kits_av",
    "kits_req",
    "sites"
  ],
  "onet-9366-develop-visual-aids-charts-use": [
    "approved",
    "charts",
    "font_pt",
    "series"
  ],
  "ops-docs-acronym-glossary-build": [
    "acros",
    "dups",
    "expanded",
    "orphans"
  ],
  "ops-docs-anchor-fragment-verify": [
    "doc"
  ],
  "ops-docs-api-error-code-table": [
    "codes",
    "doc_cnt",
    "dup_c",
    "undoc"
  ],
  "ops-docs-asciidoc-include-check": [
    "cycles",
    "found",
    "incs",
    "miss_n"
  ],
  "ops-docs-bibtex-doi-format-lint": [
    "bibtex"
  ],
  "ops-docs-broken-relative-assets": [
    "md_refs",
    "public_files"
  ],
  "ops-docs-changelog-semver-order": [
    "changelog"
  ],
  "ops-docs-cli-manpage-roff-lint": [
    "cli_help",
    "roff"
  ],
  "ops-docs-codeblock-lang-lint": [
    "blocks"
  ],
  "ops-docs-csl-bibliography-sort": [
    "dup_r",
    "refs",
    "sorted_r",
    "swaps"
  ],
  "ops-docs-docbook-xml-xref-check": [
    "xml"
  ],
  "ops-docs-docusaurus-sidebar-qa": [
    "mdx_docs",
    "sidebar_ids"
  ],
  "ops-docs-envvar-reference-sync": [
    "doc_n",
    "stale_n",
    "undoc_n",
    "vars_n"
  ],
  "ops-docs-epub-css-epubcheck-qa": [
    "disk_files",
    "opf_manifest",
    "spine_ids"
  ],
  "ops-docs-glossary-circular-def": [
    "entries"
  ],
  "ops-docs-grant-proposal-page-cap": [
    "cap_pg",
    "figs",
    "pages",
    "refs_pg"
  ],
  "ops-docs-graphql-sdl-doc-audit": [
    "sdl"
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
        "lgt_lvl": "onet-9351-estimate-measure-light-levels-distances",
        "prj_eqp": "onet-9355-project-goals-locations-equipment-needs",
        "vis_aid": "onet-9366-develop-visual-aids-charts-use",
        "acr_gls": "ops-docs-acronym-glossary-build",
        "frg_ver": "ops-docs-anchor-fragment-verify",
    }

    def fn_check_lgt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lux_val"], 1, 100000)
        ml = u.int_in(d["min_lux"], 1, 100000)
        ds = u.int_in(d["dist_cm"], 10, 50000)
        mx = u.int_in(d["max_cm"], 10, 50000)
        if any(v is None for v in (l, ml, ds, mx)):
            return u.inv(tid, "bad_input")
        dl = l - ml
        dd = mx - ds
        res = {"task_id": tid, "status": "valid"}
        res["lux_margin"] = dl
        res["dist_margin"] = dd
        res["shot_ok"] = (l >= ml) and (ds <= mx)
        return res

    def fn_check_peq(tid, d, u):
        def rhe(n, q):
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
        s = u.int_in(d["sites"], 1, 500)
        r = u.int_in(d["kits_req"], 1, 5000)
        a = u.int_in(d["kits_av"], 0, 5000)
        c = u.int_in(d["crew_n"], 1, 5000)
        if any(v is None for v in (s, r, a, c)):
            return u.inv(tid, "bad_input")
        diff = a - r
        out = {"task_id": tid, "status": "valid"}
        out["kit_gap"] = diff
        out["crew_site"] = rhe(c, s)
        out["gear_ok"] = a >= r
        return out

    def fn_check_vis(tid, d, u):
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
        c = u.int_in(d["charts"], 1, 5000)
        a = u.int_in(d["approved"], 0, 5000)
        s = u.int_in(d["series"], 1, 500)
        f = u.int_in(d["font_pt"], 6, 72)
        if any(v is None for v in (c, a, s, f)) or a > c:
            return u.inv(tid, "bad_input")
        ok_f = f >= 12
        res = {"task_id": tid, "status": "valid"}
        res["app_bps"] = rhe(a * 10000, c)
        res["legible"] = ok_f
        res["aid_ok"] = (a == c) and ok_f
        return res

    def fn_check_acr(tid, d, u):
        def rhe(n, q):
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
        a = u.int_in(d["acros"], 1, 50000)
        e = u.int_in(d["expanded"], 0, 50000)
        dp = u.int_in(d["dups"], 0, 50000)
        o = u.int_in(d["orphans"], 0, 50000)
        if any(v is None for v in (a, e, dp, o)) or e > a:
            return u.inv(tid, "bad_input")
        rem = a - e
        out = {"task_id": tid, "status": "valid"}
        out["exp_bps"] = rhe(e * 10000, a)
        out["missing"] = rem
        out["gls_ok"] = (rem == 0) and (dp == 0) and (o == 0)
        return out

    def fn_check_frg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["doc"], 240)
        if src is None:
            return u.inv(tid, "bad_doc")
        recs = [r.strip() for r in src.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_doc")
        seen = {}
        slugs = set()
        h_n = 0
        refs = []
        for r in recs:
            if r[0] == "#":
                body = r.lstrip("#").strip()
                if body:
                    h_n += 1
                    b = "".join(ch for ch in body.lower() if ch.isalnum() or ch in (" ", "-")).replace(" ", "-")
                    n = seen.get(b, 0)
                    seen[b] = n + 1
                    slugs.add(b if n == 0 else f"{b}-{n}")
            p = 0
            while True:
                a = r.find("](#", p)
                if a < 0:
                    break
                e = r.find(")", a + 3)
                if e < 0:
                    break
                tg = r[a + 3:e].strip().lower()
                if tg:
                    refs.append(tg)
                p = e + 1
        if h_n == 0:
            return u.inv(tid, "bad_doc")
        brk = sorted({x for x in refs if x not in slugs})
        dp = sorted(k for k, v in seen.items() if v > 1)
        return {
            "task_id": tid,
            "status": "valid",
            "heading_count": h_n,
            "link_count": len(refs),
            "broken_anchors": brk,
            "dup_slugs": dp,
            "frg_ok": len(brk) == 0 and len(dp) == 0,
        }

    CHECK_FNS = {
        "onet-9351-estimate-measure-light-levels-distances": fn_check_lgt,
        "onet-9355-project-goals-locations-equipment-needs": fn_check_peq,
        "onet-9366-develop-visual-aids-charts-use": fn_check_vis,
        "ops-docs-acronym-glossary-build": fn_check_acr,
        "ops-docs-anchor-fragment-verify": fn_check_frg,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "err_tbl": "ops-docs-api-error-code-table",
        "adc_inc": "ops-docs-asciidoc-include-check",
        "doi_lnt": "ops-docs-bibtex-doi-format-lint",
        "rel_ast": "ops-docs-broken-relative-assets",
        "sem_ord": "ops-docs-changelog-semver-order",
    }

    def fn_check_etb(tid, d, u):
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
        c = u.int_in(d["codes"], 1, 50000)
        dc = u.int_in(d["doc_cnt"], 0, 50000)
        un = u.int_in(d["undoc"], 0, 50000)
        dp = u.int_in(d["dup_c"], 0, 50000)
        if any(v is None for v in (c, dc, un, dp)) or dc + un != c:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["doc_bps"] = rhe(dc * 10000, c)
        res["undoc_cnt"] = un
        res["tbl_ok"] = (un == 0) and (dp == 0)
        return res

    def fn_check_adc(tid, d, u):
        def rhe(n, q):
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
        i = u.int_in(d["incs"], 1, 50000)
        f = u.int_in(d["found"], 0, 50000)
        m = u.int_in(d["miss_n"], 0, 50000)
        c = u.int_in(d["cycles"], 0, 50000)
        if any(v is None for v in (i, f, m, c)) or f + m != i:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["found_bps"] = rhe(f * 10000, i)
        out["miss_cnt"] = m
        out["inc_ok"] = (m == 0) and (c == 0)
        return out

    def fn_check_doi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        bib = d["bibtex"]
        if type(bib) is not str or not (1 <= len(bib) <= 2000):
            return u.inv(tid, "bad_input")
        for ch in bib:
            oc = ord(ch)
            if oc == 127 or (oc < 32 and ch not in ("\n", "\r", "\t")):
                return u.inv(tid, "bad_input")
        src = bib.replace("\r\n", "\n")
        if "\r" in src:
            return u.inv(tid, "bad_input")

        def is_doi_ok(val):
            if not val.startswith("10.") or "/" not in val or any(c.isspace() for c in val):
                return False
            slash = val.find("/")
            prefix_part = val[3:slash]
            suffix_part = val[slash + 1:]
            if not suffix_part:
                return False
            segs = prefix_part.split(".")
            if len(segs) == 1:
                return 4 <= len(segs[0]) <= 9 and u.digits(segs[0])
            if len(segs) == 2:
                return 4 <= len(segs[0]) <= 9 and u.digits(segs[0]) and 1 <= len(segs[1]) <= 6 and u.digits(segs[1])
            return False

        pos = 0
        end = len(src)
        recs = []
        while pos < end:
            while pos < end and src[pos].isspace():
                pos += 1
            if pos >= end:
                break
            if src[pos] != "@":
                return u.inv(tid, "bad_input")
            pos += 1
            p0 = pos
            while pos < end and (("a" <= src[pos] <= "z") or ("A" <= src[pos] <= "Z")):
                pos += 1
            if pos == p0:
                return u.inv(tid, "bad_input")
            while pos < end and src[pos].isspace():
                pos += 1
            if pos >= end or src[pos] != "{":
                return u.inv(tid, "bad_input")
            pos += 1
            cm = src.find(",", pos)
            if cm == -1:
                return u.inv(tid, "bad_input")
            key = src[pos:cm].strip()
            if not (1 <= len(key) <= 64):
                return u.inv(tid, "bad_input")
            if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_.:/-") for c in key):
                return u.inv(tid, "bad_input")
            pos = cm + 1
            fmap = {}
            done_rec = False
            while pos < end:
                while pos < end and src[pos].isspace():
                    pos += 1
                if pos < end and src[pos] == "}":
                    pos += 1
                    done_rec = True
                    break
                k0 = pos
                while pos < end and (("a" <= src[pos] <= "z") or ("A" <= src[pos] <= "Z") or ("0" <= src[pos] <= "9") or src[pos] in "_-"):
                    pos += 1
                fk = src[k0:pos].lower()
                if not fk or fk in fmap:
                    return u.inv(tid, "bad_input")
                while pos < end and src[pos].isspace():
                    pos += 1
                if pos >= end or src[pos] != "=":
                    return u.inv(tid, "bad_input")
                pos += 1
                while pos < end and src[pos].isspace():
                    pos += 1
                if pos >= end:
                    return u.inv(tid, "bad_input")
                if src[pos] == "{":
                    pos += 1
                    lvl = 1
                    v0 = pos
                    while pos < end and lvl > 0:
                        ch = src[pos]
                        if ch == "{":
                            lvl += 1
                        elif ch == "}":
                            lvl -= 1
                            if lvl == 0:
                                break
                        pos += 1
                    if lvl != 0:
                        return u.inv(tid, "bad_input")
                    fv = src[v0:pos].strip()
                    pos += 1
                elif src[pos] == '"':
                    pos += 1
                    v0 = pos
                    q_end = src.find('"', pos)
                    if q_end == -1:
                        return u.inv(tid, "bad_input")
                    fv = src[v0:q_end].strip()
                    pos = q_end + 1
                else:
                    v0 = pos
                    while pos < end and (("a" <= src[pos] <= "z") or ("A" <= src[pos] <= "Z") or ("0" <= src[pos] <= "9") or src[pos] in "_-"):
                        pos += 1
                    fv = src[v0:pos].strip()
                    if not fv:
                        return u.inv(tid, "bad_input")
                fmap[fk] = fv
                while pos < end and src[pos].isspace():
                    pos += 1
                if pos < end and src[pos] == ",":
                    pos += 1
                elif pos < end and src[pos] == "}":
                    continue
                else:
                    return u.inv(tid, "bad_input")
            if not done_rec or not fmap:
                return u.inv(tid, "bad_input")
            recs.append((key, fmap))
            if len(recs) > 12:
                return u.inv(tid, "bad_input")
        if not recs:
            return u.inv(tid, "bad_input")

        bad_url_pfxs = ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:")
        k_seen = set()
        k_dups = set()
        no_yr = set()
        pfx_bad = set()
        doi_bad = set()
        d_seen = set()
        d_dups = set()
        for key, fmap in recs:
            kl = key.lower()
            if kl in k_seen:
                k_dups.add(kl)
            k_seen.add(kl)
            y = fmap.get("year", "")
            if len(y) != 4 or u.csv_int(y, 1450, 2100) is None:
                no_yr.add(key)
            if "doi" in fmap:
                dv = fmap["doi"].strip()
                core = dv
                dl = dv.lower()
                for pf in bad_url_pfxs:
                    if dl.startswith(pf):
                        pfx_bad.add(key)
                        core = dv[len(pf):].strip()
                        break
                if not is_doi_ok(core):
                    doi_bad.add(key)
                else:
                    cl = core.lower()
                    if cl in d_seen:
                        d_dups.add(cl)
                    d_seen.add(cl)
        dk = sorted(k_dups)
        my = sorted(no_yr)
        bp = sorted(pfx_bad)
        md = sorted(doi_bad)
        dd = sorted(d_dups)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(recs),
            "duplicate_keys": dk,
            "missing_year_keys": my,
            "bad_prefix_keys": bp,
            "malformed_doi_keys": md,
            "duplicate_dois": dd,
            "doi_ok": len(dk) == 0 and len(my) == 0 and len(bp) == 0 and len(md) == 0 and len(dd) == 0,
        }

    def fn_check_ast(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        rf = d["md_refs"]
        pf = d["public_files"]
        if type(rf) is not list or len(rf) == 0 or len(rf) > 30 or type(pf) is not list or len(pf) > 50:
            return u.inv(tid, "bad_input")
        if not all(u.str_id(x, 80) is not None for x in rf) or not all(u.str_id(x, 80) is not None for x in pf):
            return u.inv(tid, "bad_input")
        exact = set(pf)
        lows = {x.lower() for x in pf}
        cm = sorted({x for x in rf if x not in exact and x.lower() in lows})
        ms = sorted({x for x in rf if x not in exact and x.lower() not in lows})
        return {
            "task_id": tid,
            "status": "valid",
            "ref_count": len(rf),
            "case_mismatches": cm,
            "missing_files": ms,
            "ast_ok": len(cm) == 0 and len(ms) == 0,
        }

    def fn_check_sem(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        md = d["changelog"]
        if type(md) is not str or not (1 <= len(md) <= 2000):
            return u.inv(tid, "bad_input")
        for ch in md:
            oc = ord(ch)
            if oc == 127 or (oc < 32 and ch not in ("\n", "\r")):
                return u.inv(tid, "bad_input")
        src = md.replace("\r\n", "\n")
        if "\r" in src:
            return u.inv(tid, "bad_input")

        def sv_key(s):
            if not s or len(s) > 64:
                return None
            dash = s.find("-")
            if dash != -1:
                c_part, pre_part = s[:dash], s[dash + 1:]
                if not pre_part:
                    return None
                for seg in pre_part.split("."):
                    if not seg or any(not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == "-") for ch in seg):
                        return None
            else:
                c_part, pre_part = s, ""
            xyz = c_part.split(".")
            if len(xyz) != 3:
                return None
            vals = []
            for p in xyz:
                if not u.digits(p) or (len(p) > 1 and p[0] == "0"):
                    return None
                iv = u.csv_int(p, 0, 999999)
                if iv is None:
                    return None
                vals.append(iv)
            return (vals[0], vals[1], vals[2], 1 if not pre_part else 0, pre_part)

        ref_links = {}
        rels = []
        for raw_line in src.split("\n"):
            line = raw_line.strip()
            if line.startswith("[") and "]: " in line:
                pos = line.find("]: ")
                name = line[1:pos].strip()
                href = line[pos + 3:].strip()
                if name and (href.startswith("https://") or href.startswith("http://")) and not any(c.isspace() for c in href):
                    ref_links[name] = href
                continue
            if line.startswith("## ["):
                rb = line.find("]", 4)
                if rb == -1:
                    return u.inv(tid, "bad_input")
                vstr = line[4:rb].strip()
                if not vstr:
                    return u.inv(tid, "bad_input")
                if vstr.lower() == "unreleased":
                    continue
                tail = line[rb + 1:].strip()
                dstr = tail[2:].strip() if tail.startswith("- ") else ""
                rels.append((vstr, dstr))
        if not (1 <= len(rels) <= 30):
            return u.inv(tid, "bad_input")

        v_list = []
        v_seen = set()
        v_dups = set()
        v_bad = set()
        d_bad = set()
        v_ooo = set()
        l_miss = set()
        last_k = None
        for vstr, dstr in rels:
            v_list.append(vstr)
            if vstr in v_seen:
                v_dups.add(vstr)
            v_seen.add(vstr)
            k = sv_key(vstr)
            if k is None:
                v_bad.add(vstr)
            else:
                if last_k is not None and k > last_k:
                    v_ooo.add(vstr)
                last_k = k
            if u.parse_date(dstr) is None:
                d_bad.add(vstr)
            if vstr not in ref_links:
                l_miss.add(vstr)

        bv = sorted(v_bad)
        dv = sorted(v_dups)
        oo = sorted(v_ooo)
        bd = sorted(d_bad)
        ml = sorted(l_miss)
        return {
            "task_id": tid,
            "status": "valid",
            "release_count": len(rels),
            "versions": v_list,
            "bad_versions": bv,
            "duplicate_versions": dv,
            "out_of_order_versions": oo,
            "bad_dates": bd,
            "missing_links": ml,
            "sem_ok": len(bv) == 0 and len(dv) == 0 and len(oo) == 0 and len(bd) == 0 and len(ml) == 0,
        }

    CHECK_FNS = {
        "ops-docs-api-error-code-table": fn_check_etb,
        "ops-docs-asciidoc-include-check": fn_check_adc,
        "ops-docs-bibtex-doi-format-lint": fn_check_doi,
        "ops-docs-broken-relative-assets": fn_check_ast,
        "ops-docs-changelog-semver-order": fn_check_sem,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "man_lnt": "ops-docs-cli-manpage-roff-lint",
        "cb_lang": "ops-docs-codeblock-lang-lint",
        "csl_srt": "ops-docs-csl-bibliography-sort",
        "dbk_xrf": "ops-docs-docbook-xml-xref-check",
        "doc_sbr": "ops-docs-docusaurus-sidebar-qa",
    }

    def fn_check_man(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        mp = d["roff"]
        hp = d["cli_help"]
        if type(mp) is not str or not (1 <= len(mp) <= 2000):
            return u.inv(tid, "bad_input")
        if type(hp) is not str or not (1 <= len(hp) <= 800):
            return u.inv(tid, "bad_input")
        for blob in (mp, hp):
            for ch in blob:
                oc = ord(ch)
                if oc == 127 or (oc < 32 and ch not in ("\n", "\r", "\t")):
                    return u.inv(tid, "bad_input")
        m_src = mp.replace("\r\n", "\n")
        h_src = hp.replace("\r\n", "\n")
        if "\r" in m_src or "\r" in h_src:
            return u.inv(tid, "bad_input")
        mlines = m_src.split("\n")

        is_man = False
        is_mdoc = False
        for line in mlines:
            if line.startswith(".TH "):
                toks = line.split()
                if len(toks) < 3 or not toks[2] or not ("1" <= toks[2][0] <= "9"):
                    return u.inv(tid, "bad_input")
                is_man = True
            elif line.startswith(".Dt "):
                toks = line.split()
                if len(toks) < 3 or not toks[2] or not ("1" <= toks[2][0] <= "9"):
                    return u.inv(tid, "bad_input")
                is_mdoc = True
        if is_man == is_mdoc:
            return u.inv(tid, "bad_input")
        fam = "man" if is_man else "mdoc"

        hdr_tok = ".SH " if fam == "man" else ".Sh "
        sec_list = []
        bodies = {}
        active = None
        w_set = set()
        for line in mlines:
            if line.endswith(" ") or line.endswith("\t"):
                w_set.add("trailing_whitespace")
            if line.startswith(hdr_tok):
                nm = line[4:].strip().strip('"').strip().upper()
                if nm:
                    sec_list.append(nm)
                    active = nm
                    bodies.setdefault(active, [])
                continue
            if active is not None:
                bodies[active].append(line)
            if fam == "man" and not line.startswith('.\\"') and not line.startswith(".TH "):
                for w in line.split():
                    tw = w.strip('[](),.:;"\'')
                    if tw.startswith("--") and len(tw) >= 3 and (("a" <= tw[2] <= "z") or ("A" <= tw[2] <= "Z")):
                        w_set.add("unescaped_minus_flag")
                    elif len(tw) == 2 and tw[0] == "-" and (("a" <= tw[1] <= "z") or ("A" <= tw[1] <= "Z")):
                        w_set.add("unescaped_minus_flag")

        req_s = ("DESCRIPTION", "NAME", "OPTIONS", "SYNOPSIS")
        miss_s = sorted(s for s in req_s if s not in set(sec_list))
        if "NAME" in bodies:
            nlns = bodies["NAME"]
            if fam == "man":
                if not any("\\-" in x for x in nlns):
                    w_set.add("missing_name_separator")
            else:
                if not any(x.startswith(".Nd ") for x in nlns):
                    w_set.add("missing_name_separator")

        def scan_flags(src_txt):
            res = set()
            idx = 0
            ln_n = len(src_txt)
            while idx < ln_n - 3:
                if src_txt[idx] == "-" and src_txt[idx + 1] == "-":
                    before_ok = (idx == 0) or not (("a" <= src_txt[idx - 1] <= "z") or ("A" <= src_txt[idx - 1] <= "Z") or ("0" <= src_txt[idx - 1] <= "9") or src_txt[idx - 1] == "-")
                    if before_ok and ("a" <= src_txt[idx + 2].lower() <= "z"):
                        k = idx + 2
                        while k < ln_n and (("a" <= src_txt[k].lower() <= "z") or ("0" <= src_txt[k] <= "9") or src_txt[k] == "-"):
                            k += 1
                        fl = src_txt[idx:k].lower()
                        if len(fl) >= 4 and not fl.endswith("-"):
                            res.add(fl)
                        idx = k
                        continue
                idx += 1
            return res

        norm_roff = "\n".join(x.replace("\\-", "-") for x in mlines if not x.startswith('.\\"'))
        r_fl = scan_flags(norm_roff)
        h_fl = scan_flags(h_src)
        undoc = sorted(h_fl - r_fl)
        stale = sorted(r_fl - h_fl)
        wlist = sorted(w_set)
        return {
            "task_id": tid,
            "status": "valid",
            "macro_set": fam,
            "section_count": len(sec_list),
            "missing_sections": miss_s,
            "undocumented_flags": undoc,
            "stale_doc_flags": stale,
            "roff_warnings": wlist,
            "man_ok": len(miss_s) == 0 and len(undoc) == 0 and len(stale) == 0 and len(wlist) == 0,
        }

    def fn_check_cbl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["blocks"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 20:
            return u.inv(tid, "bad_input")
        ok_l = {"bash", "sh", "python", "json", "yaml", "toml", "sql", "go", "rust", "ts", "js", "text"}
        no_l, bad_s = [], []
        for i, rec in enumerate(arr):
            st = u.str_id(rec, 140)
            if st is None or "|" not in st:
                return u.inv(tid, "bad_blk")
            lg, bd = st.split("|", 1)
            lg, bd = lg.strip().lower(), bd.strip()
            if not lg or lg not in ok_l:
                no_l.append(i)
                continue
            if lg == "json":
                try:
                    u.loads(bd)
                except Exception:
                    bad_s.append(i)
            elif lg in ("yaml", "toml"):
                segs = [x.strip() for x in bd.split(";") if x.strip()]
                if not segs or not all(("=" in x or ":" in x) for x in segs):
                    bad_s.append(i)
        return {
            "task_id": tid,
            "status": "valid",
            "block_count": len(arr),
            "missing_lang_idx": no_l,
            "syntax_err_idx": bad_s,
            "cb_ok": len(no_l) == 0 and len(bad_s) == 0,
        }

    def fn_check_csl(tid, d, u):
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
        r = u.int_in(d["refs"], 1, 50000)
        s = u.int_in(d["sorted_r"], 0, 50000)
        sw = u.int_in(d["swaps"], 0, 50000)
        dp = u.int_in(d["dup_r"], 0, 50000)
        if any(v is None for v in (r, s, sw, dp)) or s > r:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["sort_bps"] = rhe(s * 10000, r)
        res["unsorted"] = r - s
        res["csl_ok"] = (s == r) and (sw == 0) and (dp == 0)
        return res

    def fn_check_dbk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["xml"], 240)
        if src is None or "<" not in src or ">" not in src:
            return u.inv(tid, "bad_xml")

        def find_all(text, name):
            out, p, tok = [], 0, name + "="
            while True:
                a = text.find(tok, p)
                if a < 0:
                    return out
                vp = a + len(tok)
                if vp >= len(text) or text[vp] not in "'\"":
                    return None
                q = text[vp]
                b = text.find(q, vp + 1)
                if b < 0:
                    return None
                out.append(text[vp + 1:b].strip())
                p = b + 1

        id_l = find_all(src, "xml:id")
        rf_l = find_all(src, "linkend")
        if id_l is None or rf_l is None or (len(id_l) == 0 and len(rf_l) == 0):
            return u.inv(tid, "bad_xml")
        id_s = set(id_l)
        dp = sorted({x for x in id_s if id_l.count(x) > 1})
        dg = sorted({x for x in rf_l if x not in id_s})
        return {
            "task_id": tid,
            "status": "valid",
            "id_count": len(id_l),
            "xref_count": len(rf_l),
            "dup_ids": dp,
            "dangling_refs": dg,
            "dbk_ok": len(dp) == 0 and len(dg) == 0,
        }

    def fn_check_sbr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        sb = d["sidebar_ids"]
        md = d["mdx_docs"]
        if type(sb) is not list or len(sb) == 0 or len(sb) > 30 or type(md) is not list or len(md) == 0 or len(md) > 30:
            return u.inv(tid, "bad_input")
        if not all(u.str_id(x, 60) is not None for x in sb):
            return u.inv(tid, "bad_input")
        dset, slist = set(), []
        for item in md:
            st = u.str_id(item, 100)
            if st is None or "|" not in st:
                return u.inv(tid, "bad_doc")
            a, b = st.split("|", 1)
            a, b = a.strip(), b.strip()
            if not a or not b.startswith("/"):
                return u.inv(tid, "bad_doc")
            dset.add(a)
            slist.append(b)
        sset = set(sb)
        brk = sorted(x for x in sset if x not in dset)
        orp = sorted(x for x in dset if x not in sset)
        dp = sorted({x for x in slist if slist.count(x) > 1})
        return {
            "task_id": tid,
            "status": "valid",
            "sidebar_count": len(sb),
            "broken_ids": brk,
            "orphan_docs": orp,
            "dup_slugs": dp,
            "sbr_ok": len(brk) == 0 and len(orp) == 0 and len(dp) == 0,
        }

    CHECK_FNS = {
        "ops-docs-cli-manpage-roff-lint": fn_check_man,
        "ops-docs-codeblock-lang-lint": fn_check_cbl,
        "ops-docs-csl-bibliography-sort": fn_check_csl,
        "ops-docs-docbook-xml-xref-check": fn_check_dbk,
        "ops-docs-docusaurus-sidebar-qa": fn_check_sbr,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "env_syn": "ops-docs-envvar-reference-sync",
        "epb_qa": "ops-docs-epub-css-epubcheck-qa",
        "gls_cir": "ops-docs-glossary-circular-def",
        "grn_cap": "ops-docs-grant-proposal-page-cap",
        "gql_doc": "ops-docs-graphql-sdl-doc-audit",
    }

    def fn_check_env(tid, d, u):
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
        v = u.int_in(d["vars_n"], 1, 50000)
        dn = u.int_in(d["doc_n"], 0, 50000)
        un = u.int_in(d["undoc_n"], 0, 50000)
        s = u.int_in(d["stale_n"], 0, 50000)
        if any(x is None for x in (v, dn, un, s)) or dn + un != v:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["doc_bps"] = rhe(dn * 10000, v)
        res["undoc_cnt"] = un
        res["env_ok"] = (un == 0) and (s == 0)
        return res

    def fn_check_epb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        mf, sp, dk = d["opf_manifest"], d["spine_ids"], d["disk_files"]
        if type(mf) is not list or len(mf) == 0 or len(mf) > 30 or type(sp) is not list or len(sp) == 0 or len(sp) > 30 or type(dk) is not list or len(dk) > 40:
            return u.inv(tid, "bad_input")
        if not all(u.str_id(x, 40) is not None for x in sp) or not all(u.str_id(x, 60) is not None for x in dk):
            return u.inv(tid, "bad_input")
        mp = {}
        for item in mf:
            st = u.str_id(item, 80)
            if st is None or "|" not in st:
                return u.inv(tid, "bad_opf")
            k, v = st.split("|", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_opf")
            mp[k] = v
        hrefs = set(mp.values())
        dset = set(dk)
        miss_f = sorted(x for x in hrefs if x not in dset)
        unr_f = sorted(x for x in dset if x not in hrefs)
        bsp = sorted({x for x in sp if x not in mp})
        return {
            "task_id": tid,
            "status": "valid",
            "manifest_count": len(mp),
            "missing_files": miss_f,
            "unreferenced_files": unr_f,
            "bad_spine_ids": bsp,
            "epb_ok": len(miss_f) == 0 and len(unr_f) == 0 and len(bsp) == 0,
        }

    def fn_check_gcr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["entries"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 20:
            return u.inv(tid, "bad_input")
        g = {}
        for item in arr:
            st = u.str_id(item, 100)
            if st is None or "|" not in st:
                return u.inv(tid, "bad_gls")
            t, rs = st.split("|", 1)
            t = t.strip().lower()
            if not t or t in g:
                return u.inv(tid, "bad_gls")
            g[t] = [x.strip().lower() for x in rs.split(",") if x.strip()]
        un = sorted({r for lst in g.values() for r in lst if r not in g})
        # Floyd-Warshall reachability over defined terms
        nodes = sorted(g)
        idx_of = {nm: i for i, nm in enumerate(nodes)}
        n = len(nodes)
        reach = [[False] * n for _ in range(n)]
        for i, nm in enumerate(nodes):
            for nb in g[nm]:
                if nb in idx_of:
                    reach[i][idx_of[nb]] = True
        for k in range(n):
            for i in range(n):
                if reach[i][k]:
                    for j in range(n):
                        if reach[k][j]:
                            reach[i][j] = True
        cy = [nodes[i] for i in range(n) if reach[i][i]]
        return {
            "task_id": tid,
            "status": "valid",
            "term_count": n,
            "undefined_refs": un,
            "cyclic_terms": cy,
            "dag_ok": len(un) == 0 and len(cy) == 0,
        }

    def fn_check_grn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pages"], 1, 2000)
        c = u.int_in(d["cap_pg"], 1, 2000)
        r = u.int_in(d["refs_pg"], 0, 1000)
        f = u.int_in(d["figs"], 0, 500)
        if any(v is None for v in (p, c, r, f)) or r >= p:
            return u.inv(tid, "bad_input")
        diff = c - p
        out = {"task_id": tid, "status": "valid"}
        out["body_pg"] = p - r
        out["margin_pg"] = diff
        out["cap_ok"] = p <= c
        return out

    def fn_check_gql(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["sdl"], 240)
        if src is None:
            return u.inv(tid, "bad_sdl")
        recs = [r.strip() for r in src.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_sdl")
        ct = ""
        doc = False
        tc = fc = 0
        ut, uf, bd = [], [], []
        for r in recs:
            if r[0] == "#":
                doc = True
            elif r.startswith("type "):
                ws = r[5:].strip().split()
                if not ws:
                    return u.inv(tid, "bad_sdl")
                ct = ws[0]
                tc += 1
                if not doc:
                    ut.append(ct)
                doc = False
            elif ":" in r:
                if not ct:
                    return u.inv(tid, "bad_sdl")
                fn = r.split(":", 1)[0].strip()
                if not fn:
                    return u.inv(tid, "bad_sdl")
                fc += 1
                key = f"{ct}.{fn}"
                if not doc:
                    uf.append(key)
                if "@deprecated" in r and "reason=" not in r:
                    bd.append(key)
                doc = False
            else:
                return u.inv(tid, "bad_sdl")
        if tc == 0 or fc == 0:
            return u.inv(tid, "bad_sdl")
        ut.sort()
        uf.sort()
        bd.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "type_count": tc,
            "field_count": fc,
            "undoc_types": ut,
            "undoc_fields": uf,
            "bare_deprecations": bd,
            "sdl_ok": len(ut) == 0 and len(uf) == 0 and len(bd) == 0,
        }

    CHECK_FNS = {
        "ops-docs-envvar-reference-sync": fn_check_env,
        "ops-docs-epub-css-epubcheck-qa": fn_check_epb,
        "ops-docs-glossary-circular-def": fn_check_gcr,
        "ops-docs-grant-proposal-page-cap": fn_check_grn,
        "ops-docs-graphql-sdl-doc-audit": fn_check_gql,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Estimate or measure light levels, distances, and numbers of exposures needed, using measuring devices and formulas": "onet-9351-estimate-measure-light-levels-distances",
  "Determine project goals, locations": "onet-9355-project-goals-locations-equipment-needs",
  "Develop visual aids and charts for use in lectures or to present evidence in court": "onet-9366-develop-visual-aids-charts-use",
  "Multi-chapter docs text to sorted acronym -> first-definition glossary": "ops-docs-acronym-glossary-build",
  "Internal Markdown #heading-anchor links to broken GitHub-slug target QA": "ops-docs-anchor-fragment-verify",
  "Source error enum constants vs API reference docs to drift & gap table": "ops-docs-api-error-code-table",
  "AsciiDoc book chapters to missing include:: paths & broken xref anchors": "ops-docs-asciidoc-include-check",
  "Academic .bib file to malformed DOI, missing year & duplicate-key audit": "ops-docs-bibtex-doi-format-lint",
  "Static site Markdown + public/ tree to case-mismatch & missing file audit": "ops-docs-broken-relative-assets",
  "CHANGELOG.md release sections to SemVer order, ISO date & link check": "ops-docs-changelog-semver-order",
  "Unix manpage troff/mdoc source + CLI --help to missing-section & flag QA": "ops-docs-cli-manpage-roff-lint",
  "Markdown fenced code blocks to missing info-string & JSON/YAML syntax QA": "ops-docs-codeblock-lang-lint",
  "CSL JSON references + citation-style spec to sorted formatted bib list": "ops-docs-csl-bibliography-sort",
  "DocBook 5 XML manuscript to broken linkend IDs & duplicate xml:id audit": "ops-docs-docbook-xml-xref-check",
  "Docusaurus sidebars JSON + MDX frontmatter to broken-id & dup-slug QA": "ops-docs-docusaurus-sidebar-qa",
  ".env.example / config keys vs configuration docs to undocumented var audit": "ops-docs-envvar-reference-sync",
  "Unpacked EPUB3 XHTML + OPF + CSS to unreferenced file & spine-order QA": "ops-docs-epub-css-epubcheck-qa",
  "Technical glossary Markdown to circular-definition & undefined-ref audit": "ops-docs-glossary-circular-def",
  "Grant proposal sections + sponsor rules to word, char & page-limit QA": "ops-docs-grant-proposal-page-cap",
  "GraphQL .graphql SDL schema to missing description & deprecation audit": "ops-docs-graphql-sdl-doc-audit"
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
