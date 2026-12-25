#!/usr/bin/env python3
"""Deterministic renderer for onet-9351-estimate-measure-light-levels-distances."""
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

    def fn_render_lgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lv = u.int_in(d["lux_val"], 1, 100000)
        ml = u.int_in(d["min_lux"], 1, 100000)
        dc = u.int_in(d["dist_cm"], 10, 50000)
        mc = u.int_in(d["max_cm"], 10, 50000)
        if None in (lv, ml, dc, mc):
            return u.inv(tid, "bad_input")
        lm = lv - ml
        dm = mc - dc
        return {
            "task_id": tid,
            "status": "valid",
            "lux_margin": lm,
            "dist_margin": dm,
            "shot_ok": lm >= 0 and dm >= 0,
        }

    def fn_render_peq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sites"], 1, 500)
        kr = u.int_in(d["kits_req"], 1, 5000)
        ka = u.int_in(d["kits_av"], 0, 5000)
        cn = u.int_in(d["crew_n"], 1, 5000)
        if None in (st, kr, ka, cn):
            return u.inv(tid, "bad_input")
        kg = ka - kr
        cs = u.div_he(cn, st)
        return {
            "task_id": tid,
            "status": "valid",
            "kit_gap": kg,
            "crew_site": cs,
            "gear_ok": kg >= 0,
        }

    def fn_render_vis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["charts"], 1, 5000)
        ap = u.int_in(d["approved"], 0, 5000)
        sr = u.int_in(d["series"], 1, 500)
        fp = u.int_in(d["font_pt"], 6, 72)
        if None in (ch, ap, sr, fp) or ap > ch:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ap * 10000, ch)
        lg = fp >= 12
        return {
            "task_id": tid,
            "status": "valid",
            "app_bps": abps,
            "legible": lg,
            "aid_ok": ap == ch and lg,
        }

    def fn_render_acr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["acros"], 1, 50000)
        ex = u.int_in(d["expanded"], 0, 50000)
        dp = u.int_in(d["dups"], 0, 50000)
        op = u.int_in(d["orphans"], 0, 50000)
        if None in (ac, ex, dp, op) or ex > ac:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(ex * 10000, ac)
        ms = ac - ex
        return {
            "task_id": tid,
            "status": "valid",
            "exp_bps": ebps,
            "missing": ms,
            "gls_ok": ms == 0 and dp == 0 and op == 0,
        }

    def fn_render_frg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        doc = u.str_id(d["doc"], 240)
        if doc is None:
            return u.inv(tid, "bad_doc")
        lines = [ln.strip() for ln in doc.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_doc")
        slug_counts = {}
        valid_slugs = set()
        headings = 0
        links = []
        for ln in lines:
            if ln.startswith("#"):
                txt = ln.lstrip("#").strip()
                if not txt:
                    continue
                headings += 1
                base = "".join(c for c in txt.lower() if c.isalnum() or c in " -").replace(" ", "-")
                cnt = slug_counts.get(base, 0)
                slug_counts[base] = cnt + 1
                valid_slugs.add(base if cnt == 0 else f"{base}-{cnt}")
            pos = 0
            while True:
                i = ln.find("](#", pos)
                if i == -1:
                    break
                j = ln.find(")", i + 3)
                if j == -1:
                    break
                anc = ln[i + 3:j].strip().lower()
                if anc:
                    links.append(anc)
                pos = j + 1
        if headings == 0:
            return u.inv(tid, "bad_doc")
        broken = sorted({a for a in links if a not in valid_slugs})
        dups = sorted(k for k, v in slug_counts.items() if v > 1)
        return {
            "task_id": tid,
            "status": "valid",
            "heading_count": headings,
            "link_count": len(links),
            "broken_anchors": broken,
            "dup_slugs": dups,
            "frg_ok": not broken and not dups,
        }

    RENDER_FNS = {
        "onet-9351-estimate-measure-light-levels-distances": fn_render_lgt,
        "onet-9355-project-goals-locations-equipment-needs": fn_render_peq,
        "onet-9366-develop-visual-aids-charts-use": fn_render_vis,
        "ops-docs-acronym-glossary-build": fn_render_acr,
        "ops-docs-anchor-fragment-verify": fn_render_frg,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "err_tbl": "ops-docs-api-error-code-table",
        "adc_inc": "ops-docs-asciidoc-include-check",
        "doi_lnt": "ops-docs-bibtex-doi-format-lint",
        "rel_ast": "ops-docs-broken-relative-assets",
        "sem_ord": "ops-docs-changelog-semver-order",
    }

    def fn_render_etb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cd = u.int_in(d["codes"], 1, 50000)
        dc = u.int_in(d["doc_cnt"], 0, 50000)
        un = u.int_in(d["undoc"], 0, 50000)
        dp = u.int_in(d["dup_c"], 0, 50000)
        if None in (cd, dc, un, dp) or dc + un != cd:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dc * 10000, cd)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_bps": dbps,
            "undoc_cnt": un,
            "tbl_ok": un == 0 and dp == 0,
        }

    def fn_render_adc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["incs"], 1, 50000)
        fn = u.int_in(d["found"], 0, 50000)
        ms = u.int_in(d["miss_n"], 0, 50000)
        cy = u.int_in(d["cycles"], 0, 50000)
        if None in (ic, fn, ms, cy) or fn + ms != ic:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fn * 10000, ic)
        return {
            "task_id": tid,
            "status": "valid",
            "found_bps": fbps,
            "miss_cnt": ms,
            "inc_ok": ms == 0 and cy == 0,
        }

    def fn_render_doi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["bibtex"]
        if type(raw) is not str or not (1 <= len(raw) <= 2000):
            return u.inv(tid, "bad_input")
        if any((ord(c) < 32 and c not in ("\n", "\r", "\t")) or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        txt = raw.replace("\r\n", "\n")
        if "\r" in txt:
            return u.inv(tid, "bad_input")

        def valid_bare_doi(s):
            if not s.startswith("10.") or "/" not in s or any(c.isspace() for c in s):
                return False
            reg, suf = s.split("/", 1)
            if not suf:
                return False
            rparts = reg[3:].split(".")
            if not rparts or not (4 <= len(rparts[0]) <= 9 and u.digits(rparts[0])):
                return False
            if len(rparts) > 2:
                return False
            if len(rparts) == 2 and not (1 <= len(rparts[1]) <= 6 and u.digits(rparts[1])):
                return False
            return True

        n = len(txt)
        i = 0
        entries = []
        while i < n:
            while i < n and txt[i].isspace():
                i += 1
            if i >= n:
                break
            if txt[i] != "@":
                return u.inv(tid, "bad_input")
            i += 1
            t0 = i
            while i < n and (("a" <= txt[i] <= "z") or ("A" <= txt[i] <= "Z")):
                i += 1
            etype = txt[t0:i].lower()
            if not etype:
                return u.inv(tid, "bad_input")
            while i < n and txt[i].isspace():
                i += 1
            if i >= n or txt[i] != "{":
                return u.inv(tid, "bad_input")
            i += 1
            comma = txt.find(",", i)
            if comma == -1:
                return u.inv(tid, "bad_input")
            ckey = txt[i:comma].strip()
            if not (1 <= len(ckey) <= 64) or not all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_.:/-" for c in ckey):
                return u.inv(tid, "bad_input")
            i = comma + 1
            fields = {}
            closed = False
            while i < n:
                while i < n and txt[i].isspace():
                    i += 1
                if i < n and txt[i] == "}":
                    i += 1
                    closed = True
                    break
                f0 = i
                while i < n and (("a" <= txt[i] <= "z") or ("A" <= txt[i] <= "Z") or ("0" <= txt[i] <= "9") or txt[i] in "_-"):
                    i += 1
                fname = txt[f0:i].lower()
                if not fname or fname in fields:
                    return u.inv(tid, "bad_input")
                while i < n and txt[i].isspace():
                    i += 1
                if i >= n or txt[i] != "=":
                    return u.inv(tid, "bad_input")
                i += 1
                while i < n and txt[i].isspace():
                    i += 1
                if i >= n:
                    return u.inv(tid, "bad_input")
                if txt[i] == "{":
                    i += 1
                    depth = 1
                    v0 = i
                    while i < n and depth > 0:
                        if txt[i] == "{":
                            depth += 1
                        elif txt[i] == "}":
                            depth -= 1
                            if depth == 0:
                                break
                        i += 1
                    if depth != 0:
                        return u.inv(tid, "bad_input")
                    fval = txt[v0:i].strip()
                    i += 1
                elif txt[i] == '"':
                    i += 1
                    v0 = i
                    while i < n and txt[i] != '"':
                        i += 1
                    if i >= n:
                        return u.inv(tid, "bad_input")
                    fval = txt[v0:i].strip()
                    i += 1
                else:
                    v0 = i
                    while i < n and (("a" <= txt[i] <= "z") or ("A" <= txt[i] <= "Z") or ("0" <= txt[i] <= "9") or txt[i] in "_-"):
                        i += 1
                    fval = txt[v0:i].strip()
                    if not fval:
                        return u.inv(tid, "bad_input")
                fields[fname] = fval
                while i < n and txt[i].isspace():
                    i += 1
                if i < n and txt[i] == ",":
                    i += 1
                elif i < n and txt[i] == "}":
                    continue
                else:
                    return u.inv(tid, "bad_input")
            if not closed or not fields:
                return u.inv(tid, "bad_input")
            entries.append((ckey, fields))
            if len(entries) > 12:
                return u.inv(tid, "bad_input")
        if not entries:
            return u.inv(tid, "bad_input")

        prefixes = ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:")
        seen_keys = set()
        dup_keys = set()
        miss_year = set()
        bad_pfx = set()
        mal_doi = set()
        seen_dois = set()
        dup_dois = set()
        for ckey, flds in entries:
            kl = ckey.lower()
            if kl in seen_keys:
                dup_keys.add(kl)
            seen_keys.add(kl)
            yr_s = flds.get("year", "")
            yr_v = u.csv_int(yr_s, 1450, 2100) if len(yr_s) == 4 else None
            if yr_v is None:
                miss_year.add(ckey)
            if "doi" in flds:
                raw_d = flds["doi"].strip()
                bare = raw_d
                low_d = raw_d.lower()
                for pf in prefixes:
                    if low_d.startswith(pf):
                        bad_pfx.add(ckey)
                        bare = raw_d[len(pf):].strip()
                        break
                if not valid_bare_doi(bare):
                    mal_doi.add(ckey)
                else:
                    bl = bare.lower()
                    if bl in seen_dois:
                        dup_dois.add(bl)
                    seen_dois.add(bl)
        dk = sorted(dup_keys)
        my = sorted(miss_year)
        bp = sorted(bad_pfx)
        md = sorted(mal_doi)
        dd = sorted(dup_dois)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(entries),
            "duplicate_keys": dk,
            "missing_year_keys": my,
            "bad_prefix_keys": bp,
            "malformed_doi_keys": md,
            "duplicate_dois": dd,
            "doi_ok": not (dk or my or bp or md or dd),
        }

    def fn_render_ast(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        refs = d["md_refs"]
        pubs = d["public_files"]
        if type(refs) is not list or not refs or len(refs) > 30 or type(pubs) is not list or len(pubs) > 50:
            return u.inv(tid, "bad_input")
        if any(u.str_id(x, 80) is None for x in refs) or any(u.str_id(x, 80) is None for x in pubs):
            return u.inv(tid, "bad_input")
        pub_set = set(pubs)
        low_map = {p.lower(): p for p in pubs}
        case_mm = set()
        missing = set()
        for r in refs:
            if r in pub_set:
                continue
            if r.lower() in low_map:
                case_mm.add(r)
            else:
                missing.add(r)
        cm = sorted(case_mm)
        ms = sorted(missing)
        return {
            "task_id": tid,
            "status": "valid",
            "ref_count": len(refs),
            "case_mismatches": cm,
            "missing_files": ms,
            "ast_ok": not cm and not ms,
        }

    def fn_render_sem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["changelog"]
        if type(raw) is not str or not (1 <= len(raw) <= 2000):
            return u.inv(tid, "bad_input")
        if any((ord(c) < 32 and c not in ("\n", "\r")) or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        txt = raw.replace("\r\n", "\n")
        if "\r" in txt:
            return u.inv(tid, "bad_input")

        def parse_semver(v):
            if not v or len(v) > 64:
                return None
            if "-" in v:
                core, pre = v.split("-", 1)
                if not pre or any(not p or not all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c == "-" for c in p) for p in pre.split(".")):
                    return None
            else:
                core, pre = v, ""
            parts = core.split(".")
            if len(parts) != 3:
                return None
            nums = []
            for p in parts:
                if not u.digits(p) or (len(p) > 1 and p.startswith("0")):
                    return None
                nv = u.csv_int(p, 0, 999999)
                if nv is None:
                    return None
                nums.append(nv)
            return (nums[0], nums[1], nums[2], 1 if pre == "" else 0, pre)

        links = {}
        releases = []
        for raw_ln in txt.split("\n"):
            ln = raw_ln.strip()
            if ln.startswith("[") and "]: " in ln:
                idx = ln.find("]: ")
                lbl = ln[1:idx].strip()
                url = ln[idx + 3:].strip()
                if lbl and (url.startswith("https://") or url.startswith("http://")) and not any(c.isspace() for c in url):
                    links[lbl] = url
                continue
            if ln.startswith("## ["):
                close = ln.find("]", 4)
                if close == -1:
                    return u.inv(tid, "bad_input")
                ver = ln[4:close].strip()
                if not ver:
                    return u.inv(tid, "bad_input")
                if ver.lower() == "unreleased":
                    continue
                rest = ln[close + 1:].strip()
                dt_s = rest[2:].strip() if rest.startswith("- ") else ""
                releases.append((ver, dt_s))
        if not (1 <= len(releases) <= 30):
            return u.inv(tid, "bad_input")

        versions = []
        seen_v = set()
        dup_v = set()
        bad_v = set()
        bad_d = set()
        out_ord = set()
        miss_l = set()
        prev_key = None
        for ver, dt_s in releases:
            versions.append(ver)
            if ver in seen_v:
                dup_v.add(ver)
            seen_v.add(ver)
            skey = parse_semver(ver)
            if skey is None:
                bad_v.add(ver)
            else:
                if prev_key is not None and skey > prev_key:
                    out_ord.add(ver)
                prev_key = skey
            if u.parse_date(dt_s) is None:
                bad_d.add(ver)
            if ver not in links:
                miss_l.add(ver)

        bv = sorted(bad_v)
        dv = sorted(dup_v)
        oo = sorted(out_ord)
        bd = sorted(bad_d)
        ml = sorted(miss_l)
        return {
            "task_id": tid,
            "status": "valid",
            "release_count": len(releases),
            "versions": versions,
            "bad_versions": bv,
            "duplicate_versions": dv,
            "out_of_order_versions": oo,
            "bad_dates": bd,
            "missing_links": ml,
            "sem_ok": not (bv or dv or oo or bd or ml),
        }

    RENDER_FNS = {
        "ops-docs-api-error-code-table": fn_render_etb,
        "ops-docs-asciidoc-include-check": fn_render_adc,
        "ops-docs-bibtex-doi-format-lint": fn_render_doi,
        "ops-docs-broken-relative-assets": fn_render_ast,
        "ops-docs-changelog-semver-order": fn_render_sem,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "man_lnt": "ops-docs-cli-manpage-roff-lint",
        "cb_lang": "ops-docs-codeblock-lang-lint",
        "csl_srt": "ops-docs-csl-bibliography-sort",
        "dbk_xrf": "ops-docs-docbook-xml-xref-check",
        "doc_sbr": "ops-docs-docusaurus-sidebar-qa",
    }

    def fn_render_man(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        roff = d["roff"]
        chelp = d["cli_help"]
        if type(roff) is not str or not (1 <= len(roff) <= 2000):
            return u.inv(tid, "bad_input")
        if type(chelp) is not str or not (1 <= len(chelp) <= 800):
            return u.inv(tid, "bad_input")
        for s_in in (roff, chelp):
            if any((ord(c) < 32 and c not in ("\n", "\r", "\t")) or ord(c) == 127 for c in s_in):
                return u.inv(tid, "bad_input")
        r_txt = roff.replace("\r\n", "\n")
        h_txt = chelp.replace("\r\n", "\n")
        if "\r" in r_txt or "\r" in h_txt:
            return u.inv(tid, "bad_input")
        rlines = r_txt.split("\n")

        has_th = False
        has_dt = False
        for ln in rlines:
            if ln.startswith(".TH "):
                pts = ln.split()
                if len(pts) < 3 or not pts[2] or not ("1" <= pts[2][0] <= "9"):
                    return u.inv(tid, "bad_input")
                has_th = True
            elif ln.startswith(".Dt "):
                pts = ln.split()
                if len(pts) < 3 or not pts[2] or not ("1" <= pts[2][0] <= "9"):
                    return u.inv(tid, "bad_input")
                has_dt = True
        if has_th == has_dt:
            return u.inv(tid, "bad_input")
        mset = "man" if has_th else "mdoc"

        sec_pref = ".SH " if mset == "man" else ".Sh "
        sections = []
        sec_bodies = {}
        cur_sec = None
        warns = set()
        for ln in rlines:
            if ln.endswith(" ") or ln.endswith("\t"):
                warns.add("trailing_whitespace")
            if ln.startswith(sec_pref):
                sname = ln[4:].strip().strip('"').strip().upper()
                if sname:
                    sections.append(sname)
                    cur_sec = sname
                    sec_bodies.setdefault(cur_sec, [])
                continue
            if cur_sec is not None:
                sec_bodies[cur_sec].append(ln)
            if mset == "man" and not ln.startswith('.\\"') and not ln.startswith(".TH "):
                for tok in ln.split():
                    t = tok.strip('[](),.:;"\'')
                    if t.startswith("--") and len(t) >= 3 and (("a" <= t[2] <= "z") or ("A" <= t[2] <= "Z")):
                        warns.add("unescaped_minus_flag")
                    elif len(t) == 2 and t[0] == "-" and (("a" <= t[1] <= "z") or ("A" <= t[1] <= "Z")):
                        warns.add("unescaped_minus_flag")

        req_secs = ("DESCRIPTION", "NAME", "OPTIONS", "SYNOPSIS")
        sec_set = set(sections)
        miss_secs = sorted(s for s in req_secs if s not in sec_set)
        if "NAME" in sec_bodies:
            n_lines = sec_bodies["NAME"]
            if mset == "man":
                if not any("\\-" in nl for nl in n_lines):
                    warns.add("missing_name_separator")
            else:
                if not any(nl.startswith(".Nd ") for nl in n_lines):
                    warns.add("missing_name_separator")

        def extract_flags(text):
            found = set()
            i = 0
            n = len(text)
            while i < n - 3:
                if text[i] == "-" and text[i + 1] == "-":
                    prev_ok = (i == 0) or not (("a" <= text[i - 1] <= "z") or ("A" <= text[i - 1] <= "Z") or ("0" <= text[i - 1] <= "9") or text[i - 1] == "-")
                    if prev_ok and ("a" <= text[i + 2].lower() <= "z"):
                        j = i + 2
                        while j < n and (("a" <= text[j].lower() <= "z") or ("0" <= text[j] <= "9") or text[j] == "-"):
                            j += 1
                        cand = text[i:j].lower()
                        if len(cand) >= 4 and not cand.endswith("-"):
                            found.add(cand)
                        i = j
                        continue
                i += 1
            return found

        r_clean = "\n".join(ln.replace("\\-", "-") for ln in rlines if not ln.startswith('.\\"'))
        roff_flags = extract_flags(r_clean)
        help_flags = extract_flags(h_txt)
        undoc = sorted(help_flags - roff_flags)
        stale = sorted(roff_flags - help_flags)
        wlist = sorted(warns)
        return {
            "task_id": tid,
            "status": "valid",
            "macro_set": mset,
            "section_count": len(sections),
            "missing_sections": miss_secs,
            "undocumented_flags": undoc,
            "stale_doc_flags": stale,
            "roff_warnings": wlist,
            "man_ok": not (miss_secs or undoc or stale or wlist),
        }

    def fn_render_cbl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        blks = d["blocks"]
        if type(blks) is not list or not blks or len(blks) > 20:
            return u.inv(tid, "bad_input")
        LANGS = {"bash", "sh", "python", "json", "yaml", "toml", "sql", "go", "rust", "ts", "js", "text"}
        miss_l = []
        syn_e = []
        for idx, b in enumerate(blks):
            s = u.str_id(b, 140)
            if s is None or "|" not in s:
                return u.inv(tid, "bad_blk")
            lang, body = s.split("|", 1)
            lang, body = lang.strip().lower(), body.strip()
            if not lang or lang not in LANGS:
                miss_l.append(idx)
                continue
            if lang == "json":
                try:
                    u.loads(body)
                except Exception:
                    syn_e.append(idx)
            elif lang in ("yaml", "toml"):
                parts = [p.strip() for p in body.split(";") if p.strip()]
                if not parts or any(("=" not in p and ":" not in p) for p in parts):
                    syn_e.append(idx)
        return {
            "task_id": tid,
            "status": "valid",
            "block_count": len(blks),
            "missing_lang_idx": miss_l,
            "syntax_err_idx": syn_e,
            "cb_ok": not miss_l and not syn_e,
        }

    def fn_render_csl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rf = u.int_in(d["refs"], 1, 50000)
        sr = u.int_in(d["sorted_r"], 0, 50000)
        sw = u.int_in(d["swaps"], 0, 50000)
        dr = u.int_in(d["dup_r"], 0, 50000)
        if None in (rf, sr, sw, dr) or sr > rf:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sr * 10000, rf)
        return {
            "task_id": tid,
            "status": "valid",
            "sort_bps": sbps,
            "unsorted": rf - sr,
            "csl_ok": sr == rf and sw == 0 and dr == 0,
        }

    def fn_render_dbk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        xml = u.str_id(d["xml"], 240)
        if xml is None or "<" not in xml or ">" not in xml:
            return u.inv(tid, "bad_xml")

        def grab_attr(src, attr):
            vals = []
            pos = 0
            key = attr + "="
            while True:
                i = src.find(key, pos)
                if i == -1:
                    break
                qpos = i + len(key)
                if qpos >= len(src) or src[qpos] not in "'\"":
                    return None
                qc = src[qpos]
                endq = src.find(qc, qpos + 1)
                if endq == -1:
                    return None
                vals.append(src[qpos + 1:endq].strip())
                pos = endq + 1
            return vals

        ids = grab_attr(xml, "xml:id")
        refs = grab_attr(xml, "linkend")
        if ids is None or refs is None or (not ids and not refs):
            return u.inv(tid, "bad_xml")
        id_cnt = {}
        for x in ids:
            id_cnt[x] = id_cnt.get(x, 0) + 1
        dups = sorted(k for k, v in id_cnt.items() if v > 1)
        dang = sorted({r for r in refs if r not in id_cnt})
        return {
            "task_id": tid,
            "status": "valid",
            "id_count": len(ids),
            "xref_count": len(refs),
            "dup_ids": dups,
            "dangling_refs": dang,
            "dbk_ok": not dups and not dang,
        }

    def fn_render_sbr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        sids = d["sidebar_ids"]
        docs = d["mdx_docs"]
        if type(sids) is not list or not sids or len(sids) > 30 or type(docs) is not list or not docs or len(docs) > 30:
            return u.inv(tid, "bad_input")
        if any(u.str_id(x, 60) is None for x in sids):
            return u.inv(tid, "bad_input")
        doc_ids = set()
        slug_cnt = {}
        for rec in docs:
            s = u.str_id(rec, 100)
            if s is None or "|" not in s:
                return u.inv(tid, "bad_doc")
            did, slg = s.split("|", 1)
            did, slg = did.strip(), slg.strip()
            if not did or not slg.startswith("/"):
                return u.inv(tid, "bad_doc")
            doc_ids.add(did)
            slug_cnt[slg] = slug_cnt.get(slg, 0) + 1
        sid_set = set(sids)
        broken = sorted(sid_set - doc_ids)
        orphans = sorted(doc_ids - sid_set)
        dups = sorted(k for k, v in slug_cnt.items() if v > 1)
        return {
            "task_id": tid,
            "status": "valid",
            "sidebar_count": len(sids),
            "broken_ids": broken,
            "orphan_docs": orphans,
            "dup_slugs": dups,
            "sbr_ok": not broken and not orphans and not dups,
        }

    RENDER_FNS = {
        "ops-docs-cli-manpage-roff-lint": fn_render_man,
        "ops-docs-codeblock-lang-lint": fn_render_cbl,
        "ops-docs-csl-bibliography-sort": fn_render_csl,
        "ops-docs-docbook-xml-xref-check": fn_render_dbk,
        "ops-docs-docusaurus-sidebar-qa": fn_render_sbr,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "env_syn": "ops-docs-envvar-reference-sync",
        "epb_qa": "ops-docs-epub-css-epubcheck-qa",
        "gls_cir": "ops-docs-glossary-circular-def",
        "grn_cap": "ops-docs-grant-proposal-page-cap",
        "gql_doc": "ops-docs-graphql-sdl-doc-audit",
    }

    def fn_render_env(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vn = u.int_in(d["vars_n"], 1, 50000)
        dn = u.int_in(d["doc_n"], 0, 50000)
        un = u.int_in(d["undoc_n"], 0, 50000)
        sn = u.int_in(d["stale_n"], 0, 50000)
        if None in (vn, dn, un, sn) or dn + un != vn:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dn * 10000, vn)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_bps": dbps,
            "undoc_cnt": un,
            "env_ok": un == 0 and sn == 0,
        }

    def fn_render_epb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        man = d["opf_manifest"]
        spn = d["spine_ids"]
        dsk = d["disk_files"]
        if type(man) is not list or not man or len(man) > 30 or type(spn) is not list or not spn or len(spn) > 30 or type(dsk) is not list or len(dsk) > 40:
            return u.inv(tid, "bad_input")
        if any(u.str_id(x, 40) is None for x in spn) or any(u.str_id(x, 60) is None for x in dsk):
            return u.inv(tid, "bad_input")
        id_to_href = {}
        for rec in man:
            s = u.str_id(rec, 80)
            if s is None or "|" not in s:
                return u.inv(tid, "bad_opf")
            mid, href = s.split("|", 1)
            mid, href = mid.strip(), href.strip()
            if not mid or not href or mid in id_to_href:
                return u.inv(tid, "bad_opf")
            id_to_href[mid] = href
        man_hrefs = set(id_to_href.values())
        disk_set = set(dsk)
        missing = sorted(man_hrefs - disk_set)
        unref = sorted(disk_set - man_hrefs)
        bad_spn = sorted({x for x in spn if x not in id_to_href})
        return {
            "task_id": tid,
            "status": "valid",
            "manifest_count": len(id_to_href),
            "missing_files": missing,
            "unreferenced_files": unref,
            "bad_spine_ids": bad_spn,
            "epb_ok": not missing and not unref and not bad_spn,
        }

    def fn_render_gcr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        ents = d["entries"]
        if type(ents) is not list or not ents or len(ents) > 20:
            return u.inv(tid, "bad_input")
        adj = {}
        for e in ents:
            s = u.str_id(e, 100)
            if s is None or "|" not in s:
                return u.inv(tid, "bad_gls")
            term, rcsv = s.split("|", 1)
            term = term.strip().lower()
            if not term or term in adj:
                return u.inv(tid, "bad_gls")
            adj[term] = [r.strip().lower() for r in rcsv.split(",") if r.strip()]
        undef = sorted({r for rs in adj.values() for r in rs if r not in adj})
        # Exact cycle membership: a node is in a cycle iff it can reach itself in >= 1 step
        cyc = []
        for start in sorted(adj):
            vis = set()
            stk = [nb for nb in adj[start] if nb in adj]
            while stk:
                cur = stk.pop()
                if cur == start:
                    cyc.append(start)
                    break
                if cur not in vis:
                    vis.add(cur)
                    for nb in adj[cur]:
                        if nb in adj:
                            stk.append(nb)
        return {
            "task_id": tid,
            "status": "valid",
            "term_count": len(adj),
            "undefined_refs": undef,
            "cyclic_terms": cyc,
            "dag_ok": not undef and not cyc,
        }

    def fn_render_grn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 2000)
        cp = u.int_in(d["cap_pg"], 1, 2000)
        rp = u.int_in(d["refs_pg"], 0, 1000)
        fg = u.int_in(d["figs"], 0, 500)
        if None in (pg, cp, rp, fg) or rp >= pg:
            return u.inv(tid, "bad_input")
        bp = pg - rp
        mp = cp - pg
        return {
            "task_id": tid,
            "status": "valid",
            "body_pg": bp,
            "margin_pg": mp,
            "cap_ok": mp >= 0,
        }

    def fn_render_gql(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        sdl = u.str_id(d["sdl"], 240)
        if sdl is None:
            return u.inv(tid, "bad_sdl")
        lines = [ln.strip() for ln in sdl.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_sdl")
        cur_t = ""
        has_doc = False
        t_cnt = f_cnt = 0
        undoc_t, undoc_f, bare_dep = [], [], []
        for ln in lines:
            if ln.startswith("#"):
                has_doc = True
                continue
            if ln.startswith("type "):
                cur_t = ln[5:].strip().split()[0]
                if not cur_t:
                    return u.inv(tid, "bad_sdl")
                t_cnt += 1
                if not has_doc:
                    undoc_t.append(cur_t)
                has_doc = False
            elif ":" in ln:
                if not cur_t:
                    return u.inv(tid, "bad_sdl")
                fname = ln.split(":", 1)[0].strip()
                if not fname:
                    return u.inv(tid, "bad_sdl")
                f_cnt += 1
                fq = f"{cur_t}.{fname}"
                if not has_doc:
                    undoc_f.append(fq)
                if "@deprecated" in ln and "reason=" not in ln:
                    bare_dep.append(fq)
                has_doc = False
            else:
                return u.inv(tid, "bad_sdl")
        if t_cnt == 0 or f_cnt == 0:
            return u.inv(tid, "bad_sdl")
        undoc_t.sort()
        undoc_f.sort()
        bare_dep.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "type_count": t_cnt,
            "field_count": f_cnt,
            "undoc_types": undoc_t,
            "undoc_fields": undoc_f,
            "bare_deprecations": bare_dep,
            "sdl_ok": not undoc_t and not undoc_f and not bare_dep,
        }

    RENDER_FNS = {
        "ops-docs-envvar-reference-sync": fn_render_env,
        "ops-docs-epub-css-epubcheck-qa": fn_render_epb,
        "ops-docs-glossary-circular-def": fn_render_gcr,
        "ops-docs-grant-proposal-page-cap": fn_render_grn,
        "ops-docs-graphql-sdl-doc-audit": fn_render_gql,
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
