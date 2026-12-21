#!/usr/bin/env python3
"""Deterministic renderer for alt-text-captions."""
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
  "alt-text-captions": "alt-text-captions",
  "api-changelog-breakdowns": "api-changelog-breakdowns",
  "bibtex-from-citation": "bibtex-from-citation",
  "book-index-terms-extract": "book-index-terms-extract",
  "changelog-rss-xml": "changelog-rss-xml",
  "doc-code-snippet-sync": "doc-code-snippet-sync",
  "faq-from-docs": "faq-from-docs",
  "glossary-extract": "glossary-extract",
  "markdown-frontmatter-fix": "markdown-frontmatter-fix",
  "markdown-link-audit": "markdown-link-audit",
  "markdown-toc-gen": "markdown-toc-gen",
  "onet-11002-develop-project-budgets-approval-estimating": "onet-11002-develop-project-budgets-approval-estimating",
  "onet-11005-create-prepare-sketches-model-drawings": "onet-11005-create-prepare-sketches-model-drawings",
  "onet-11009-trace-drawings-onto-clear-acetate": "onet-11009-trace-drawings-onto-clear-acetate",
  "onet-11019-maintain-talent-files-include-performers": "onet-11019-maintain-talent-files-include-performers",
  "onet-13026-prices-styles": "onet-13026-prices-styles",
  "onet-15229-research-new-software-design-concepts": "onet-15229-research-new-software-design-concepts",
  "onet-1734-estimate-material-requirements-costs-present": "onet-1734-estimate-material-requirements-costs-present",
  "onet-1777-read-copy-proof-detect-correct": "onet-1777-read-copy-proof-detect-correct",
  "onet-1780-verify-facts-dates-statistics-standard": "onet-1780-verify-facts-dates-statistics-standard"
}
REQ_FIELDS = {
  "alt-text-captions": [
    "imgs",
    "labeled",
    "over_len",
    "max_ch"
  ],
  "api-changelog-breakdowns": [
    "v1_raw",
    "v2_raw"
  ],
  "bibtex-from-citation": [
    "cit_raw"
  ],
  "book-index-terms-extract": [
    "pages",
    "terms",
    "xrefs",
    "orphans"
  ],
  "changelog-rss-xml": [
    "md_raw",
    "site_url"
  ],
  "doc-code-snippet-sync": [
    "docs_raw",
    "help_flags"
  ],
  "faq-from-docs": [
    "q_cnt",
    "answered",
    "avg_w",
    "max_w"
  ],
  "glossary-extract": [
    "terms",
    "defined",
    "dups",
    "cycles"
  ],
  "markdown-frontmatter-fix": [
    "fm_raw"
  ],
  "markdown-link-audit": [
    "md_raw"
  ],
  "markdown-toc-gen": [
    "md_raw"
  ],
  "onet-11002-develop-project-budgets-approval-estimating": [
    "lab_usd",
    "mat_usd",
    "cont_pct",
    "cap_usd"
  ],
  "onet-11005-create-prepare-sketches-model-drawings": [
    "sketches",
    "approved",
    "rev_cnt",
    "hrs_used"
  ],
  "onet-11009-trace-drawings-onto-clear-acetate": [
    "sheets",
    "traced",
    "smudges",
    "align_um"
  ],
  "onet-11019-maintain-talent-files-include-performers": [
    "profiles",
    "active",
    "expired",
    "upd_days"
  ],
  "onet-13026-prices-styles": [
    "styles",
    "priced",
    "avg_usd",
    "cap_usd"
  ],
  "onet-15229-research-new-software-design-concepts": [
    "papers",
    "protos",
    "passed",
    "hrs_rnd"
  ],
  "onet-1734-estimate-material-requirements-costs-present": [
    "qty",
    "unit_c",
    "waste_pct",
    "bud_usd"
  ],
  "onet-1777-read-copy-proof-detect-correct": [
    "words",
    "errs",
    "fixed",
    "pages"
  ],
  "onet-1780-verify-facts-dates-statistics-standard": [
    "claims",
    "verified",
    "disputed",
    "sources"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "alt-text-captions": [
    "imgs",
    "labeled",
    "max_ch",
    "over_len"
  ],
  "api-changelog-breakdowns": [
    "v1_raw",
    "v2_raw"
  ],
  "bibtex-from-citation": [
    "cit_raw"
  ],
  "book-index-terms-extract": [
    "orphans",
    "pages",
    "terms",
    "xrefs"
  ],
  "changelog-rss-xml": [
    "md_raw",
    "site_url"
  ],
  "doc-code-snippet-sync": [
    "docs_raw",
    "help_flags"
  ],
  "faq-from-docs": [
    "answered",
    "avg_w",
    "max_w",
    "q_cnt"
  ],
  "glossary-extract": [
    "cycles",
    "defined",
    "dups",
    "terms"
  ],
  "markdown-frontmatter-fix": [
    "fm_raw"
  ],
  "markdown-link-audit": [
    "md_raw"
  ],
  "markdown-toc-gen": [
    "md_raw"
  ],
  "onet-11002-develop-project-budgets-approval-estimating": [
    "cap_usd",
    "cont_pct",
    "lab_usd",
    "mat_usd"
  ],
  "onet-11005-create-prepare-sketches-model-drawings": [
    "approved",
    "hrs_used",
    "rev_cnt",
    "sketches"
  ],
  "onet-11009-trace-drawings-onto-clear-acetate": [
    "align_um",
    "sheets",
    "smudges",
    "traced"
  ],
  "onet-11019-maintain-talent-files-include-performers": [
    "active",
    "expired",
    "profiles",
    "upd_days"
  ],
  "onet-13026-prices-styles": [
    "avg_usd",
    "cap_usd",
    "priced",
    "styles"
  ],
  "onet-15229-research-new-software-design-concepts": [
    "hrs_rnd",
    "papers",
    "passed",
    "protos"
  ],
  "onet-1734-estimate-material-requirements-costs-present": [
    "bud_usd",
    "qty",
    "unit_c",
    "waste_pct"
  ],
  "onet-1777-read-copy-proof-detect-correct": [
    "errs",
    "fixed",
    "pages",
    "words"
  ],
  "onet-1780-verify-facts-dates-statistics-standard": [
    "claims",
    "disputed",
    "sources",
    "verified"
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
        "alt_cap": "alt-text-captions",
        "api_chg": "api-changelog-breakdowns",
        "bib_cit": "bibtex-from-citation",
        "bk_idx": "book-index-terms-extract",
        "rss_xml": "changelog-rss-xml",
    }

    def fn_render_alt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        im = u.int_in(d["imgs"], 1, 50000)
        lb = u.int_in(d["labeled"], 0, 50000)
        ol = u.int_in(d["over_len"], 0, 50000)
        mc = u.int_in(d["max_ch"], 20, 500)
        if None in (im, lb, ol, mc) or lb > im:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(lb * 10000, im)
        ms = im - lb
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": cbps,
            "unlabeled": ms,
            "a11y_ok": ms == 0 and ol == 0,
        }

    def fn_render_api(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        v1_s = u.str_id(d["v1_raw"], 220)
        v2_s = u.str_id(d["v2_raw"], 220)
        if v1_s is None or v2_s is None:
            return u.inv(tid, "bad_input")
        methods = {"GET", "POST", "PUT", "PATCH", "DELETE"}

        def _parse(raw):
            ops = {}
            for rec in raw.split("|"):
                s = rec.strip()
                if not s:
                    return None
                parts = [p.strip() for p in s.split(";")]
                hd = parts[0].split()
                if len(hd) != 2 or hd[0] not in methods or not hd[1].startswith("/"):
                    return None
                key = hd[0] + " " + hd[1]
                if key in ops:
                    return None
                req_f = set()
                depr = False
                for p in parts[1:]:
                    if "=" not in p:
                        return None
                    k, v = p.split("=", 1)
                    k, v = k.strip(), v.strip()
                    if k == "req":
                        if v and v != "none":
                            req_f = {x.strip() for x in v.split(",") if x.strip()}
                    elif k == "depr":
                        if v not in ("true", "false"):
                            return None
                        depr = v == "true"
                    else:
                        return None
                ops[key] = (req_f, depr)
            return ops if ops else None

        o1 = _parse(v1_s)
        o2 = _parse(v2_s)
        if o1 is None or o2 is None:
            return u.inv(tid, "bad_input")
        added = sorted(k for k in o2 if k not in o1)
        removed = sorted(k for k in o1 if k not in o2)
        new_req = sorted(k for k in o1 if k in o2 and bool(o2[k][0] - o1[k][0]))
        depr_n = sum(1 for _, (_, dp) in o2.items() if dp)
        brk = len(removed) + len(new_req)
        return {
            "task_id": tid,
            "status": "valid",
            "added_count": len(added),
            "removed_count": len(removed),
            "new_req_count": len(new_req),
            "deprecated_count": depr_n,
            "breaking_count": brk,
            "major_req": brk > 0,
        }

    def fn_render_bib(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["cit_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for part in raw.split(";"):
            s = part.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if not {"type", "author", "title", "venue", "year"}.issubset(kv) or not set(kv).issubset({"type", "author", "title", "venue", "year", "pages"}):
            return u.inv(tid, "bad_input")
        et = kv["type"]
        vfield = {"article": "journal", "inproceedings": "booktitle", "book": "publisher"}.get(et)
        if vfield is None:
            return u.inv(tid, "bad_input")
        ys = kv["year"]
        if len(ys) != 4 or not u.digits(ys) or not (1900 <= int(ys) <= 2100):
            return u.inv(tid, "bad_input")
        yr = int(ys)
        authors = [a.strip() for a in kv["author"].split(" and ") if a.strip()]
        if not authors:
            return u.inv(tid, "bad_input")
        parts = authors[0].split(",")[0].split()
        if not parts:
            return u.inv(tid, "bad_input")
        first_a = parts[-1]
        sur = "".join(c for c in first_a.lower() if c.isalnum())
        tword = ""
        for w in kv["title"].split():
            cl = "".join(c for c in w.lower() if c.isalnum())
            if cl:
                tword = cl
                break
        if not sur or not tword:
            return u.inv(tid, "bad_input")
        ck = f"{sur}{yr}{tword}"
        fields = [f"author={{{kv['author']}}}", f"title={{{kv['title']}}}", f"{vfield}={{{kv['venue']}}}", f"year={{{yr}}}"]
        if "pages" in kv:
            fields.append(f"pages={{{kv['pages']}}}")
        bib = f"@{et}{{{ck}, " + ", ".join(fields) + "}"
        return {
            "task_id": tid,
            "status": "valid",
            "citekey": ck,
            "entry_type": et,
            "author_count": len(authors),
            "year": yr,
            "bibtex_str": bib,
            "bib_ok": True,
        }

    def fn_render_bix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 10000)
        tm = u.int_in(d["terms"], 1, 200000)
        xr = u.int_in(d["xrefs"], 0, 50000)
        op = u.int_in(d["orphans"], 0, 50000)
        if None in (pg, tm, xr, op):
            return u.inv(tid, "bad_input")
        tp = u.div_he(tm * 100, pg)
        return {
            "task_id": tid,
            "status": "valid",
            "terms_x100": tp,
            "xref_cnt": xr,
            "idx_ok": op == 0 and tm >= pg,
        }

    def fn_render_rss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["md_raw"], 220)
        surl = u.str_id(d["site_url"], 120)
        if raw is None or surl is None or not surl.startswith("https://") or " " in surl:
            return u.inv(tid, "bad_input")

        def _esc(s):
            return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        rels = []
        cur = None
        for seg in raw.split("|"):
            ln = seg.strip()
            if not ln:
                continue
            if ln.startswith("## ["):
                rb = ln.find("]")
                if rb <= 4 or " - " not in ln[rb:]:
                    return u.inv(tid, "bad_input")
                ver = ln[4:rb].strip()
                dt_s = ln[rb + 1:].split(" - ", 1)[1].strip()
                if not ver or u.parse_date(dt_s) is None:
                    return u.inv(tid, "bad_input")
                cur = [ver, dt_s, []]
                rels.append(cur)
            elif ln.startswith("- ") and cur is not None:
                cur[2].append(ln[2:].strip())
            else:
                return u.inv(tid, "bad_input")
        if not rels:
            return u.inv(tid, "bad_input")
        items_xml = []
        tot_b = 0
        for ver, dt_s, bullets in rels:
            tot_b += len(bullets)
            desc = _esc("; ".join(bullets)) if bullets else "Release"
            items_xml.append(f"<item><title>{_esc(ver)}</title><pubDate>{dt_s}</pubDate><description>{desc}</description></item>")
        rss = f"<rss version='2.0'><channel><link>{_esc(surl)}</link>" + "".join(items_xml) + "</channel></rss>"
        return {
            "task_id": tid,
            "status": "valid",
            "release_count": len(rels),
            "bullet_count": tot_b,
            "latest_ver": rels[0][0],
            "rss_xml": rss,
            "feed_ok": len(rels) > 0 and tot_b > 0,
        }

    RENDER_FNS = {
        "alt-text-captions": fn_render_alt,
        "api-changelog-breakdowns": fn_render_api,
        "bibtex-from-citation": fn_render_bib,
        "book-index-terms-extract": fn_render_bix,
        "changelog-rss-xml": fn_render_rss,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "snp_syn": "doc-code-snippet-sync",
        "faq_doc": "faq-from-docs",
        "gls_ext": "glossary-extract",
        "md_fm": "markdown-frontmatter-fix",
        "md_lnk": "markdown-link-audit",
    }

    def fn_render_snp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        draw = u.str_id(d["docs_raw"], 220)
        hraw = u.str_id(d["help_flags"], 220)
        if draw is None or hraw is None:
            return u.inv(tid, "bad_input")
        hflags = {x.strip() for x in hraw.split(",") if x.strip().startswith("-")}
        if not hflags:
            return u.inv(tid, "bad_input")
        dflags = set()
        scnt = 0
        for ln in draw.split("|"):
            s = ln.strip()
            if not s:
                continue
            scnt += 1
            for tok in s.split():
                if tok.startswith("--") and len(tok) > 2:
                    dflags.add(tok.split("=", 1)[0])
                elif tok.startswith("-") and len(tok) == 2 and tok[1].isalpha():
                    dflags.add(tok)
        if scnt == 0:
            return u.inv(tid, "bad_input")
        drifted = sorted(dflags - hflags)
        valid_n = len(dflags & hflags)
        unused = sorted(hflags - dflags)
        return {
            "task_id": tid,
            "status": "valid",
            "snippet_count": scnt,
            "doc_flag_count": len(dflags),
            "valid_flag_count": valid_n,
            "drifted_flags": drifted,
            "unused_flags": unused,
            "docs_ok": len(drifted) == 0,
        }

    def fn_render_faq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qc = u.int_in(d["q_cnt"], 1, 5000)
        an = u.int_in(d["answered"], 0, 5000)
        aw = u.int_in(d["avg_w"], 5, 2000)
        mw = u.int_in(d["max_w"], 10, 2000)
        if None in (qc, an, aw, mw) or an > qc:
            return u.inv(tid, "bad_input")
        abps = u.div_he(an * 10000, qc)
        cn = aw <= mw
        return {
            "task_id": tid,
            "status": "valid",
            "ans_bps": abps,
            "concise": cn,
            "faq_ready": an == qc and cn,
        }

    def fn_render_gls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tm = u.int_in(d["terms"], 1, 50000)
        df = u.int_in(d["defined"], 0, 50000)
        dp = u.int_in(d["dups"], 0, 50000)
        cy = u.int_in(d["cycles"], 0, 50000)
        if None in (tm, df, dp, cy) or df > tm:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(df * 10000, tm)
        un = tm - df
        return {
            "task_id": tid,
            "status": "valid",
            "def_bps": dbps,
            "undef": un,
            "gls_clean": un == 0 and dp == 0 and cy == 0,
        }

    def fn_render_mfm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["fm_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        finds = set()
        if len(lines) < 3 or lines[0] != "---" or lines[-1] != "---":
            finds.add("missing_fence")
            body = [ln for ln in lines if ln != "---"]
        else:
            body = lines[1:-1]
        kv = {}
        for ln in body:
            sep = "=" if "=" in ln else (":" if ":" in ln else "")
            if not sep:
                return u.inv(tid, "bad_input")
            k, v = ln.split(sep, 1)
            k, v = k.strip().lower(), v.strip()
            if not k or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if not kv.get("title"):
            finds.add("missing_title")
        dt_v = kv.get("date", "")
        if not dt_v:
            finds.add("missing_date")
        elif u.parse_date(dt_v) is None:
            finds.add("bad_date")
        sl_v = kv.get("slug", "")
        if not sl_v:
            finds.add("missing_slug")
        elif any(not (c.islower() or c.isdigit() or c == "-") for c in sl_v):
            finds.add("bad_slug")
        src_t = kv.get("title") or sl_v or "untitled"
        fslug = "-".join("".join(c for c in w.lower() if c.isalnum()) for w in src_t.split() if any(c.isalnum() for c in w)) or "untitled"
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": len(kv),
            "fixed_slug": fslug,
            "findings": flist,
            "fm_ok": len(flist) == 0,
        }

    def fn_render_mlk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["md_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lcnt = 0
        ext_n = 0
        rel_n = 0
        anc_n = 0
        brk_n = 0
        finds = set()
        i = 0
        n = len(raw)
        while i < n:
            lb = raw.find("[", i)
            if lb < 0:
                break
            rb = raw.find("]", lb + 1)
            if rb < 0 or rb + 1 >= n or raw[rb + 1] != "(":
                i = lb + 1
                continue
            rp = raw.find(")", rb + 2)
            if rp < 0:
                return u.inv(tid, "bad_input")
            url = raw[rb + 2:rp].strip()
            lcnt += 1
            low = url.lower()
            if not url or " " in url or low.startswith("javascript:"):
                brk_n += 1
                finds.add("broken_or_unsafe")
            elif low.startswith("https://"):
                ext_n += 1
            elif low.startswith("http://"):
                ext_n += 1
                finds.add("insecure_http")
            elif url.startswith("#"):
                anc_n += 1
            elif low.startswith("mailto:"):
                ext_n += 1
            else:
                rel_n += 1
            i = rp + 1
        if lcnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "link_count": lcnt,
            "external_count": ext_n,
            "relative_count": rel_n,
            "anchor_count": anc_n,
            "broken_count": brk_n,
            "findings": flist,
            "links_clean": brk_n == 0 and len(flist) == 0,
        }

    RENDER_FNS = {
        "doc-code-snippet-sync": fn_render_snp,
        "faq-from-docs": fn_render_faq,
        "glossary-extract": fn_render_gls,
        "markdown-frontmatter-fix": fn_render_mfm,
        "markdown-link-audit": fn_render_mlk,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "md_toc": "markdown-toc-gen",
        "prj_bud": "onet-11002-develop-project-budgets-approval-estimating",
        "skt_mod": "onet-11005-create-prepare-sketches-model-drawings",
        "trc_ace": "onet-11009-trace-drawings-onto-clear-acetate",
        "tal_fil": "onet-11019-maintain-talent-files-include-performers",
    }

    def fn_render_toc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["md_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        seen = {}
        anchors = []
        max_l = 0
        dups = 0
        for seg in raw.split("|"):
            ln = seg.strip()
            if not ln.startswith("#"):
                continue
            lvl = 0
            while lvl < len(ln) and ln[lvl] == "#":
                lvl += 1
            if lvl > 6 or lvl >= len(ln) or ln[lvl] != " ":
                return u.inv(tid, "bad_input")
            title = ln[lvl:].strip()
            if not title:
                return u.inv(tid, "bad_input")
            if lvl > max_l:
                max_l = lvl
            slug = "".join(c for c in title.lower() if c.isalnum() or c in " -").replace(" ", "-")
            while "--" in slug:
                slug = slug.replace("--", "-")
            slug = slug.strip("-") or "sec"
            cnt = seen.get(slug, 0)
            seen[slug] = cnt + 1
            if cnt > 0:
                dups += 1
                anc = f"#{slug}-{cnt}"
            else:
                anc = f"#{slug}"
            anchors.append(anc)
        if not anchors:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "heading_count": len(anchors),
            "max_level": max_l,
            "dup_count": dups,
            "anchors": anchors,
            "toc_ok": max_l <= 4,
        }

    def fn_render_pbd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lb = u.int_in(d["lab_usd"], 1, 10**7)
        mt = u.int_in(d["mat_usd"], 0, 10**7)
        cp = u.int_in(d["cont_pct"], 0, 50)
        cu = u.int_in(d["cap_usd"], 1, 2 * 10**7)
        if None in (lb, mt, cp, cu):
            return u.inv(tid, "bad_input")
        sub = lb + mt
        tot = sub + u.div_he(sub * cp, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "sub_usd": sub,
            "total_usd": tot,
            "under_cap": tot <= cu,
        }

    def fn_render_skm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sk = u.int_in(d["sketches"], 1, 5000)
        ap = u.int_in(d["approved"], 0, 5000)
        rc = u.int_in(d["rev_cnt"], 0, 50000)
        hu = u.int_in(d["hrs_used"], 1, 100000)
        if None in (sk, ap, rc, hu) or ap > sk:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ap * 10000, sk)
        hp = u.div_he(hu * 10, sk)
        return {
            "task_id": tid,
            "status": "valid",
            "app_bps": abps,
            "hrs_x10": hp,
            "all_ok": ap == sk,
        }

    def fn_render_ace(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["sheets"], 1, 5000)
        tr = u.int_in(d["traced"], 0, 5000)
        sm = u.int_in(d["smudges"], 0, 5000)
        al = u.int_in(d["align_um"], 0, 5000)
        if None in (sh, tr, sm, al) or tr > sh:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tr * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "trace_bps": tbps,
            "rem_sheets": sh - tr,
            "ace_clean": sm == 0 and al <= 250,
        }

    def fn_render_tal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["profiles"], 1, 50000)
        ac = u.int_in(d["active"], 0, 50000)
        ex = u.int_in(d["expired"], 0, 50000)
        ud = u.int_in(d["upd_days"], 0, 3650)
        if None in (pr, ac, ex, ud) or ac + ex > pr:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ac * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "active_bps": abps,
            "expired_cnt": ex,
            "roster_fresh": ex == 0 and ud <= 30,
        }

    RENDER_FNS = {
        "markdown-toc-gen": fn_render_toc,
        "onet-11002-develop-project-budgets-approval-estimating": fn_render_pbd,
        "onet-11005-create-prepare-sketches-model-drawings": fn_render_skm,
        "onet-11009-trace-drawings-onto-clear-acetate": fn_render_ace,
        "onet-11019-maintain-talent-files-include-performers": fn_render_tal,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "prc_sty": "onet-13026-prices-styles",
        "sw_rnd": "onet-15229-research-new-software-design-concepts",
        "mat_est": "onet-1734-estimate-material-requirements-costs-present",
        "cpy_prf": "onet-1777-read-copy-proof-detect-correct",
        "fct_ver": "onet-1780-verify-facts-dates-statistics-standard",
    }

    def fn_render_pst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["styles"], 1, 10000)
        pr = u.int_in(d["priced"], 0, 10000)
        au = u.int_in(d["avg_usd"], 1, 100000)
        cu = u.int_in(d["cap_usd"], 1, 100000)
        if None in (st, pr, au, cu) or pr > st:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pr * 10000, st)
        df = cu - au
        return {
            "task_id": tid,
            "status": "valid",
            "price_bps": pbps,
            "cap_margin": df,
            "catalog_ok": pr == st and df >= 0,
        }

    def fn_render_srn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pp = u.int_in(d["papers"], 1, 5000)
        pt = u.int_in(d["protos"], 1, 5000)
        ps = u.int_in(d["passed"], 0, 5000)
        hr = u.int_in(d["hrs_rnd"], 1, 100000)
        if None in (pp, pt, ps, hr) or ps > pt:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ps * 10000, pt)
        hp = u.div_he(hr, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "hrs_proto": hp,
            "viable": pbps >= 5000,
        }

    def fn_render_mes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qt = u.int_in(d["qty"], 1, 100000)
        uc = u.int_in(d["unit_c"], 1, 10000)
        wp = u.int_in(d["waste_pct"], 0, 50)
        bu = u.int_in(d["bud_usd"], 1, 10**8)
        if None in (qt, uc, wp, bu):
            return u.inv(tid, "bad_input")
        nt = qt * uc
        gc = nt + u.div_he(nt * wp, 100)
        return {
            "task_id": tid,
            "status": "valid",
            "net_usd": nt,
            "gross_usd": gc,
            "in_budget": gc <= bu,
        }

    def fn_render_cpf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wd = u.int_in(d["words"], 100, 10**6)
        er = u.int_in(d["errs"], 0, 50000)
        fx = u.int_in(d["fixed"], 0, 50000)
        pg = u.int_in(d["pages"], 1, 5000)
        if None in (wd, er, fx, pg) or fx > er:
            return u.inv(tid, "bad_input")
        oe = er - fx
        ek = u.div_he(er * 1000, wd)
        return {
            "task_id": tid,
            "status": "valid",
            "open_errs": oe,
            "errs_per_k": ek,
            "copy_clean": oe == 0,
        }

    def fn_render_fvr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["claims"], 1, 50000)
        vr = u.int_in(d["verified"], 0, 50000)
        ds = u.int_in(d["disputed"], 0, 50000)
        sc = u.int_in(d["sources"], 1, 50000)
        if None in (cl, vr, ds, sc) or vr + ds > cl:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "unver_cnt": cl - vr,
            "pub_ok": ds == 0 and vr == cl,
        }

    RENDER_FNS = {
        "onet-13026-prices-styles": fn_render_pst,
        "onet-15229-research-new-software-design-concepts": fn_render_srn,
        "onet-1734-estimate-material-requirements-costs-present": fn_render_mes,
        "onet-1777-read-copy-proof-detect-correct": fn_render_cpf,
        "onet-1780-verify-facts-dates-statistics-standard": fn_render_fvr,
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
