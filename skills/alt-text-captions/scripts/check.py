#!/usr/bin/env python3
"""Clean-room independent verifier for alt-text-captions."""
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

    def fn_check_alt(tid, d, u):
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
        i = u.int_in(d["imgs"], 1, 50000)
        l = u.int_in(d["labeled"], 0, 50000)
        o = u.int_in(d["over_len"], 0, 50000)
        m = u.int_in(d["max_ch"], 20, 500)
        if any(v is None for v in (i, l, o, m)) or l > i:
            return u.inv(tid, "bad_input")
        rem = i - l
        res = {"task_id": tid, "status": "valid"}
        res["cov_bps"] = rhe(l * 10000, i)
        res["unlabeled"] = rem
        res["a11y_ok"] = (rem == 0) and (o == 0)
        return res

    def fn_check_api(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s1 = u.str_id(d["v1_raw"], 220)
        s2 = u.str_id(d["v2_raw"], 220)
        if s1 is None or s2 is None:
            return u.inv(tid, "bad_input")
        allow_m = ("GET", "POST", "PUT", "PATCH", "DELETE")

        def _read(txt):
            mp = {}
            for row in txt.split("|"):
                r = row.strip()
                if not r:
                    return None
                segs = [x.strip() for x in r.split(";")]
                tok = segs[0].split()
                if len(tok) != 2 or tok[0] not in allow_m or not tok[1].startswith("/"):
                    return None
                ep = tok[0] + " " + tok[1]
                if ep in mp:
                    return None
                rf = set()
                dp = False
                for seg in segs[1:]:
                    eq = seg.find("=")
                    if eq <= 0:
                        return None
                    kk, vv = seg[:eq].strip(), seg[eq + 1:].strip()
                    if kk == "req":
                        if vv and vv != "none":
                            rf = {z.strip() for z in vv.split(",") if z.strip()}
                    elif kk == "depr":
                        if vv not in ("true", "false"):
                            return None
                        dp = vv == "true"
                    else:
                        return None
                mp[ep] = (rf, dp)
            return mp if mp else None

        m1 = _read(s1)
        m2 = _read(s2)
        if m1 is None or m2 is None:
            return u.inv(tid, "bad_input")
        n_add = len(set(m2) - set(m1))
        n_rem = len(set(m1) - set(m2))
        n_nr = sum(1 for k in (set(m1) & set(m2)) if len(m2[k][0] - m1[k][0]) > 0)
        n_dp = sum(1 for v in m2.values() if v[1])
        nb = n_rem + n_nr
        return {
            "task_id": tid,
            "status": "valid",
            "added_count": n_add,
            "removed_count": n_rem,
            "new_req_count": n_nr,
            "deprecated_count": n_dp,
            "breaking_count": nb,
            "major_req": nb >= 1,
        }

    def fn_check_bib(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["cit_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = s[:eq].strip(), s[eq + 1:].strip()
            if not kk or not vv or kk in mp:
                return u.inv(tid, "bad_input")
            mp[kk] = vv
        if not {"type", "author", "title", "venue", "year"}.issubset(mp) or not set(mp).issubset({"type", "author", "title", "venue", "year", "pages"}):
            return u.inv(tid, "bad_input")
        tmap = {"article": "journal", "inproceedings": "booktitle", "book": "publisher"}
        if mp["type"] not in tmap or len(mp["year"]) != 4 or not u.digits(mp["year"]):
            return u.inv(tid, "bad_input")
        y = int(mp["year"])
        if y < 1900 or y > 2100:
            return u.inv(tid, "bad_input")
        alist = [x.strip() for x in mp["author"].split(" and ") if x.strip()]
        if not alist:
            return u.inv(tid, "bad_input")
        head_toks = alist[0].split(",")[0].split()
        if not head_toks:
            return u.inv(tid, "bad_input")
        fa = head_toks[-1]
        ln = "".join(ch for ch in fa.lower() if ch.isalnum())
        tw = ""
        for w in mp["title"].split():
            cand = "".join(ch for ch in w.lower() if ch.isalnum())
            if cand:
                tw = cand
                break
        if not ln or not tw:
            return u.inv(tid, "bad_input")
        key = ln + str(y) + tw
        vf = tmap[mp["type"]]
        flds = ["author={" + mp["author"] + "}", "title={" + mp["title"] + "}", vf + "={" + mp["venue"] + "}", "year={" + str(y) + "}"]
        if "pages" in mp:
            flds.append("pages={" + mp["pages"] + "}")
        out_s = "@" + mp["type"] + "{" + key + ", " + ", ".join(flds) + "}"
        return {
            "task_id": tid,
            "status": "valid",
            "citekey": key,
            "entry_type": mp["type"],
            "author_count": len(alist),
            "year": y,
            "bibtex_str": out_s,
            "bib_ok": True,
        }

    def fn_check_bix(tid, d, u):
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
        p = u.int_in(d["pages"], 1, 10000)
        t = u.int_in(d["terms"], 1, 200000)
        x = u.int_in(d["xrefs"], 0, 50000)
        o = u.int_in(d["orphans"], 0, 50000)
        if any(v is None for v in (p, t, x, o)):
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["terms_x100"] = rhe(t * 100, p)
        out["xref_cnt"] = x
        out["idx_ok"] = (o == 0) and (t >= p)
        return out

    def fn_check_rss(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["md_raw"], 220)
        url = u.str_id(d["site_url"], 120)
        if txt is None or url is None or not url.startswith("https://") or " " in url:
            return u.inv(tid, "bad_input")

        def _x(v):
            return v.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        groups = []
        active = None
        for chunk in txt.split("|"):
            s = chunk.strip()
            if not s:
                continue
            if s.startswith("## ["):
                cl = s.find("]")
                dash = s.find(" - ", cl)
                if cl <= 4 or dash < 0:
                    return u.inv(tid, "bad_input")
                v = s[4:cl].strip()
                dt = s[dash + 3:].strip()
                if not v or u.parse_date(dt) is None:
                    return u.inv(tid, "bad_input")
                active = (v, dt, [])
                groups.append(active)
            elif s.startswith("- ") and active is not None:
                active[2].append(s[2:].strip())
            else:
                return u.inv(tid, "bad_input")
        if not groups:
            return u.inv(tid, "bad_input")
        nb = 0
        parts = []
        for v, dt, bl in groups:
            nb += len(bl)
            body = _x("; ".join(bl)) if bl else "Release"
            parts.append("<item><title>" + _x(v) + "</title><pubDate>" + dt + "</pubDate><description>" + body + "</description></item>")
        xml = "<rss version='2.0'><channel><link>" + _x(url) + "</link>" + "".join(parts) + "</channel></rss>"
        return {
            "task_id": tid,
            "status": "valid",
            "release_count": len(groups),
            "bullet_count": nb,
            "latest_ver": groups[0][0],
            "rss_xml": xml,
            "feed_ok": nb >= 1,
        }

    CHECK_FNS = {
        "alt-text-captions": fn_check_alt,
        "api-changelog-breakdowns": fn_check_api,
        "bibtex-from-citation": fn_check_bib,
        "book-index-terms-extract": fn_check_bix,
        "changelog-rss-xml": fn_check_rss,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "snp_syn": "doc-code-snippet-sync",
        "faq_doc": "faq-from-docs",
        "gls_ext": "glossary-extract",
        "md_fm": "markdown-frontmatter-fix",
        "md_lnk": "markdown-link-audit",
    }

    def fn_check_snp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dt = u.str_id(d["docs_raw"], 220)
        ht = u.str_id(d["help_flags"], 220)
        if dt is None or ht is None:
            return u.inv(tid, "bad_input")
        valid_s = {f.strip() for f in ht.split(",") if f.strip().startswith("-")}
        if not valid_s:
            return u.inv(tid, "bad_input")
        found = set()
        ns = 0
        for seg in dt.split("|"):
            ln = seg.strip()
            if not ln:
                continue
            ns += 1
            for w in ln.split():
                if w.startswith("--") and len(w) >= 3:
                    eq = w.find("=")
                    found.add(w[:eq] if eq > 0 else w)
                elif len(w) == 2 and w[0] == "-" and w[1].isalpha():
                    found.add(w)
        if ns == 0:
            return u.inv(tid, "bad_input")
        bad = sorted(f for f in found if f not in valid_s)
        un = sorted(f for f in valid_s if f not in found)
        return {
            "task_id": tid,
            "status": "valid",
            "snippet_count": ns,
            "doc_flag_count": len(found),
            "valid_flag_count": len(found) - len(bad),
            "drifted_flags": bad,
            "unused_flags": un,
            "docs_ok": not bad,
        }

    def fn_check_faq(tid, d, u):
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
        q = u.int_in(d["q_cnt"], 1, 5000)
        a = u.int_in(d["answered"], 0, 5000)
        w = u.int_in(d["avg_w"], 5, 2000)
        m = u.int_in(d["max_w"], 10, 2000)
        if any(v is None for v in (q, a, w, m)) or a > q:
            return u.inv(tid, "bad_input")
        ok_w = w <= m
        out = {"task_id": tid, "status": "valid"}
        out["ans_bps"] = rhe(a * 10000, q)
        out["concise"] = ok_w
        out["faq_ready"] = (a == q) and ok_w
        return out

    def fn_check_gls(tid, d, u):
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
        t = u.int_in(d["terms"], 1, 50000)
        df = u.int_in(d["defined"], 0, 50000)
        dp = u.int_in(d["dups"], 0, 50000)
        c = u.int_in(d["cycles"], 0, 50000)
        if any(v is None for v in (t, df, dp, c)) or df > t:
            return u.inv(tid, "bad_input")
        rem = t - df
        res = {"task_id": tid, "status": "valid"}
        res["def_bps"] = rhe(df * 10000, t)
        res["undef"] = rem
        res["gls_clean"] = (rem == 0) and (dp == 0) and (c == 0)
        return res

    def fn_check_mfm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["fm_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        issues = set()
        if len(rows) >= 3 and rows[0] == "---" and rows[-1] == "---":
            mid = rows[1:-1]
        else:
            issues.add("missing_fence")
            mid = [r for r in rows if r != "---"]
        mp = {}
        for r in mid:
            idx = r.find("=")
            if idx < 0:
                idx = r.find(":")
            if idx <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = r[:idx].strip().lower(), r[idx + 1:].strip()
            if not kk or kk in mp:
                return u.inv(tid, "bad_input")
            mp[kk] = vv
        if not mp.get("title"):
            issues.add("missing_title")
        dv = mp.get("date", "")
        if not dv:
            issues.add("missing_date")
        elif u.parse_date(dv) is None:
            issues.add("bad_date")
        sv = mp.get("slug", "")
        if not sv:
            issues.add("missing_slug")
        elif any(not (ch.islower() or ch.isdigit() or ch == "-") for ch in sv):
            issues.add("bad_slug")
        base = mp.get("title") or sv or "untitled"
        parts = []
        for w in base.split():
            cl = "".join(ch for ch in w.lower() if ch.isalnum())
            if cl:
                parts.append(cl)
        slug_out = "-".join(parts) if parts else "untitled"
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": len(mp),
            "fixed_slug": slug_out,
            "findings": out_f,
            "fm_ok": not out_f,
        }

    def fn_check_mlk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["md_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        nl = 0
        ne = 0
        nr = 0
        na = 0
        nb = 0
        issues = set()
        pos = 0
        lim = len(txt)
        while pos < lim:
            p1 = txt.find("[", pos)
            if p1 == -1:
                break
            p2 = txt.find("]", p1 + 1)
            if p2 == -1 or p2 + 1 >= lim or txt[p2 + 1] != "(":
                pos = p1 + 1
                continue
            p3 = txt.find(")", p2 + 2)
            if p3 == -1:
                return u.inv(tid, "bad_input")
            u_str = txt[p2 + 2:p3].strip()
            nl += 1
            lo = u_str.lower()
            if not u_str or " " in u_str or lo.startswith("javascript:"):
                nb += 1
                issues.add("broken_or_unsafe")
            elif lo.startswith("https://") or lo.startswith("mailto:"):
                ne += 1
            elif lo.startswith("http://"):
                ne += 1
                issues.add("insecure_http")
            elif u_str.startswith("#"):
                na += 1
            else:
                nr += 1
            pos = p3 + 1
        if nl == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "link_count": nl,
            "external_count": ne,
            "relative_count": nr,
            "anchor_count": na,
            "broken_count": nb,
            "findings": out_f,
            "links_clean": (nb == 0) and not out_f,
        }

    CHECK_FNS = {
        "doc-code-snippet-sync": fn_check_snp,
        "faq-from-docs": fn_check_faq,
        "glossary-extract": fn_check_gls,
        "markdown-frontmatter-fix": fn_check_mfm,
        "markdown-link-audit": fn_check_mlk,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "md_toc": "markdown-toc-gen",
        "prj_bud": "onet-11002-develop-project-budgets-approval-estimating",
        "skt_mod": "onet-11005-create-prepare-sketches-model-drawings",
        "trc_ace": "onet-11009-trace-drawings-onto-clear-acetate",
        "tal_fil": "onet-11019-maintain-talent-files-include-performers",
    }

    def fn_check_toc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["md_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        counts = {}
        out_a = []
        deep = 0
        ndup = 0
        for chunk in txt.split("|"):
            s = chunk.strip()
            if not s or s[0] != "#":
                continue
            k = len(s) - len(s.lstrip("#"))
            if k > 6 or k >= len(s) or s[k] != " ":
                return u.inv(tid, "bad_input")
            hdr = s[k + 1:].strip()
            if not hdr:
                return u.inv(tid, "bad_input")
            if k > deep:
                deep = k
            raw_sl = "".join(ch for ch in hdr.lower() if ch.isalnum() or ch == " " or ch == "-").replace(" ", "-")
            while "--" in raw_sl:
                raw_sl = raw_sl.replace("--", "-")
            base = raw_sl.strip("-") or "sec"
            n = counts.get(base, 0)
            counts[base] = n + 1
            if n == 0:
                out_a.append("#" + base)
            else:
                ndup += 1
                out_a.append("#" + base + "-" + str(n))
        if not out_a:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "heading_count": len(out_a),
            "max_level": deep,
            "dup_count": ndup,
            "anchors": out_a,
            "toc_ok": deep <= 4,
        }

    def fn_check_pbd(tid, d, u):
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
        l = u.int_in(d["lab_usd"], 1, 10**7)
        m = u.int_in(d["mat_usd"], 0, 10**7)
        p = u.int_in(d["cont_pct"], 0, 50)
        c = u.int_in(d["cap_usd"], 1, 2 * 10**7)
        if any(v is None for v in (l, m, p, c)):
            return u.inv(tid, "bad_input")
        sm = m + l
        gr = sm + rhe(sm * p, 100)
        out = {"task_id": tid, "status": "valid"}
        out["sub_usd"] = sm
        out["total_usd"] = gr
        out["under_cap"] = c >= gr
        return out

    def fn_check_skm(tid, d, u):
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
        s = u.int_in(d["sketches"], 1, 5000)
        a = u.int_in(d["approved"], 0, 5000)
        r = u.int_in(d["rev_cnt"], 0, 50000)
        h = u.int_in(d["hrs_used"], 1, 100000)
        if any(v is None for v in (s, a, r, h)) or a > s:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["app_bps"] = rhe(a * 10000, s)
        res["hrs_x10"] = rhe(h * 10, s)
        res["all_ok"] = a == s
        return res

    def fn_check_ace(tid, d, u):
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
        s = u.int_in(d["sheets"], 1, 5000)
        t = u.int_in(d["traced"], 0, 5000)
        m = u.int_in(d["smudges"], 0, 5000)
        a = u.int_in(d["align_um"], 0, 5000)
        if any(v is None for v in (s, t, m, a)) or t > s:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["trace_bps"] = rhe(t * 10000, s)
        out["rem_sheets"] = s - t
        out["ace_clean"] = (m == 0) and (a <= 250)
        return out

    def fn_check_tal(tid, d, u):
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
        p = u.int_in(d["profiles"], 1, 50000)
        a = u.int_in(d["active"], 0, 50000)
        e = u.int_in(d["expired"], 0, 50000)
        dy = u.int_in(d["upd_days"], 0, 3650)
        if any(v is None for v in (p, a, e, dy)) or a + e > p:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["active_bps"] = rhe(a * 10000, p)
        res["expired_cnt"] = e
        res["roster_fresh"] = (e == 0) and (dy <= 30)
        return res

    CHECK_FNS = {
        "markdown-toc-gen": fn_check_toc,
        "onet-11002-develop-project-budgets-approval-estimating": fn_check_pbd,
        "onet-11005-create-prepare-sketches-model-drawings": fn_check_skm,
        "onet-11009-trace-drawings-onto-clear-acetate": fn_check_ace,
        "onet-11019-maintain-talent-files-include-performers": fn_check_tal,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "prc_sty": "onet-13026-prices-styles",
        "sw_rnd": "onet-15229-research-new-software-design-concepts",
        "mat_est": "onet-1734-estimate-material-requirements-costs-present",
        "cpy_prf": "onet-1777-read-copy-proof-detect-correct",
        "fct_ver": "onet-1780-verify-facts-dates-statistics-standard",
    }

    def fn_check_pst(tid, d, u):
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
        s = u.int_in(d["styles"], 1, 10000)
        p = u.int_in(d["priced"], 0, 10000)
        a = u.int_in(d["avg_usd"], 1, 100000)
        c = u.int_in(d["cap_usd"], 1, 100000)
        if any(v is None for v in (s, p, a, c)) or p > s:
            return u.inv(tid, "bad_input")
        rem = c - a
        res = {"task_id": tid, "status": "valid"}
        res["price_bps"] = rhe(p * 10000, s)
        res["cap_margin"] = rem
        res["catalog_ok"] = (p == s) and (c >= a)
        return res

    def fn_check_srn(tid, d, u):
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
        pa = u.int_in(d["papers"], 1, 5000)
        pt = u.int_in(d["protos"], 1, 5000)
        ps = u.int_in(d["passed"], 0, 5000)
        h = u.int_in(d["hrs_rnd"], 1, 100000)
        if any(v is None for v in (pa, pt, ps, h)) or ps > pt:
            return u.inv(tid, "bad_input")
        rate = rhe(ps * 10000, pt)
        out = {"task_id": tid, "status": "valid"}
        out["pass_bps"] = rate
        out["hrs_proto"] = rhe(h, pt)
        out["viable"] = rate >= 5000
        return out

    def fn_check_mes(tid, d, u):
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
        q = u.int_in(d["qty"], 1, 100000)
        c = u.int_in(d["unit_c"], 1, 10000)
        w = u.int_in(d["waste_pct"], 0, 50)
        b = u.int_in(d["bud_usd"], 1, 10**8)
        if any(v is None for v in (q, c, w, b)):
            return u.inv(tid, "bad_input")
        net = c * q
        tot = net + rhe(net * w, 100)
        res = {"task_id": tid, "status": "valid"}
        res["net_usd"] = net
        res["gross_usd"] = tot
        res["in_budget"] = b >= tot
        return res

    def fn_check_cpf(tid, d, u):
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
        w = u.int_in(d["words"], 100, 10**6)
        e = u.int_in(d["errs"], 0, 50000)
        f = u.int_in(d["fixed"], 0, 50000)
        p = u.int_in(d["pages"], 1, 5000)
        if any(v is None for v in (w, e, f, p)) or f > e:
            return u.inv(tid, "bad_input")
        left = e - f
        out = {"task_id": tid, "status": "valid"}
        out["open_errs"] = left
        out["errs_per_k"] = rhe(e * 1000, w)
        out["copy_clean"] = left == 0
        return out

    def fn_check_fvr(tid, d, u):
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
        c = u.int_in(d["claims"], 1, 50000)
        v = u.int_in(d["verified"], 0, 50000)
        x = u.int_in(d["disputed"], 0, 50000)
        s = u.int_in(d["sources"], 1, 50000)
        if any(val is None for val in (c, v, x, s)) or v + x > c:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["ver_bps"] = rhe(v * 10000, c)
        res["unver_cnt"] = c - v
        res["pub_ok"] = (x == 0) and (v == c)
        return res

    CHECK_FNS = {
        "onet-13026-prices-styles": fn_check_pst,
        "onet-15229-research-new-software-design-concepts": fn_check_srn,
        "onet-1734-estimate-material-requirements-costs-present": fn_check_mes,
        "onet-1777-read-copy-proof-detect-correct": fn_check_cpf,
        "onet-1780-verify-facts-dates-statistics-standard": fn_check_fvr,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Figure metadata to concise accessible alt text": "alt-text-captions",
  "OpenAPI v1 vs v2 diff to migration guide & breaking-change table": "api-changelog-breakdowns",
  "Plain citation text to valid BibTeX entry": "bibtex-from-citation",
  "Chapter text + page markers to alphabetical back-of-book index": "book-index-terms-extract",
  "Keep-a-Changelog Markdown to valid RSS 2.0 / Atom XML feed": "changelog-rss-xml",
  "Markdown docs + CLI --help output to drifted flag & snippet report": "doc-code-snippet-sync",
  "Technical doc to source-grounded FAQ": "faq-from-docs",
  "Document to alphabetical grounded glossary": "glossary-extract",
  "Blog/docs Markdown batch to schema-valid YAML frontmatter patch": "markdown-frontmatter-fix",
  "Extract and classify all links in Markdown": "markdown-link-audit",
  "Markdown document to GitHub-anchor TOC": "markdown-toc-gen",
  "Develop project budgets for approval, estimating time lines and material costs": "onet-11002-develop-project-budgets-approval-estimating",
  "Create and prepare sketches and model drawings of cartoon characters, providing details from memory, live models": "onet-11005-create-prepare-sketches-model-drawings",
  "Trace drawings onto clear acetate for painting or coloring, or trace them with ink to make final copies": "onet-11009-trace-drawings-onto-clear-acetate",
  "Maintain talent files that include information such as performers' specialties, past performances, and availability": "onet-11019-maintain-talent-files-include-performers",
  "Determine prices for styles": "onet-13026-prices-styles",
  "Research new software or design concepts": "onet-15229-research-new-software-design-concepts",
  "Estimate material requirements and costs, and present design to client for approval": "onet-1734-estimate-material-requirements-costs-present",
  "Read copy or proof to detect and correct errors in spelling, punctuation, and syntax": "onet-1777-read-copy-proof-detect-correct",
  "Verify facts, dates, and statistics, using standard reference sources": "onet-1780-verify-facts-dates-statistics-standard"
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
