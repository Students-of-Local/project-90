#!/usr/bin/env python3
"""Deterministic renderer for bibtex-from-crossref."""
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
  "bibtex-from-crossref": "bibtex-from-crossref",
  "marc21-bib-record": "marc21-bib-record",
  "onet-1702-compile-maintain-records-relating-circulation": "onet-1702-compile-maintain-records-relating-circulation",
  "onet-1705-verify-bibliographical-data-author-title": "onet-1705-verify-bibliographical-data-author-title",
  "onet-1707-send-out-notices-about-lost": "onet-1707-send-out-notices-about-lost",
  "onet-1717-design-posters-special-displays-promote": "onet-1717-design-posters-special-displays-promote",
  "onet-1718-compile-bibliographies-prepare-abstracts-subjects": "onet-1718-compile-bibliographies-prepare-abstracts-subjects",
  "onet-18518-compile-data-create-statistical-reports": "onet-18518-compile-data-create-statistical-reports",
  "onet-22409-review-evaluate-book-reviews-catalogs": "onet-22409-review-evaluate-book-reviews-catalogs",
  "onet-22425-develop-maintain-troubleshoot-access-aids": "onet-22425-develop-maintain-troubleshoot-access-aids",
  "std-apa7-mla9-chicago-norm": "std-apa7-mla9-chicago-norm",
  "std-codemeta-jsonld-sync": "std-codemeta-jsonld-sync",
  "std-coins-html-span-extract": "std-coins-html-span-extract",
  "std-counter-r5-usage-rollup": "std-counter-r5-usage-rollup",
  "std-csl-style-xml-validate": "std-csl-style-xml-validate",
  "std-cutter-sanborn-table-calc": "std-cutter-sanborn-table-calc",
  "std-datacite-schema45-xml-lint": "std-datacite-schema45-xml-lint",
  "std-dewey-ddc-callnumber-sort": "std-dewey-ddc-callnumber-sort",
  "std-digital-microfilm-reel-index": "std-digital-microfilm-reel-index",
  "std-dita-ditamap-ref-audit": "std-dita-ditamap-ref-audit"
}
REQ_FIELDS = {
  "bibtex-from-crossref": [
    "work_spec"
  ],
  "marc21-bib-record": [
    "records",
    "leader_ok",
    "subf_errs"
  ],
  "onet-1702-compile-maintain-records-relating-circulation": [
    "loans",
    "returned",
    "damaged"
  ],
  "onet-1705-verify-bibliographical-data-author-title": [
    "items",
    "matched",
    "ed_mismatch"
  ],
  "onet-1707-send-out-notices-about-lost": [
    "overdue",
    "notified",
    "lost_items"
  ],
  "onet-1717-design-posters-special-displays-promote": [
    "displays",
    "installed",
    "visitors"
  ],
  "onet-1718-compile-bibliographies-prepare-abstracts-subjects": [
    "sources",
    "abstracted",
    "verified"
  ],
  "onet-18518-compile-data-create-statistical-reports": [
    "visits",
    "checkouts",
    "open_days"
  ],
  "onet-22409-review-evaluate-book-reviews-catalogs": [
    "titles",
    "approved",
    "rej_cnt"
  ],
  "onet-22425-develop-maintain-troubleshoot-access-aids": [
    "guides",
    "broken_lnk",
    "updated"
  ],
  "std-apa7-mla9-chicago-norm": [
    "refs",
    "formatted",
    "style_err"
  ],
  "std-codemeta-jsonld-sync": [
    "fields",
    "synced",
    "cff_drift"
  ],
  "std-coins-html-span-extract": [
    "html_doc"
  ],
  "std-counter-r5-usage-rollup": [
    "title_sum",
    "header_tot",
    "zero_rows"
  ],
  "std-csl-style-xml-validate": [
    "csl_xml"
  ],
  "std-cutter-sanborn-table-calc": [
    "authors",
    "coded_ok",
    "collisions"
  ],
  "std-datacite-schema45-xml-lint": [
    "xml_doc"
  ],
  "std-dewey-ddc-callnumber-sort": [
    "calls",
    "in_order",
    "bad_ddc"
  ],
  "std-digital-microfilm-reel-index": [
    "issues",
    "gap_iss",
    "bad_paths"
  ],
  "std-dita-ditamap-ref-audit": [
    "ditamap_xml",
    "known_files"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "bibtex-from-crossref": [
    "work_spec"
  ],
  "marc21-bib-record": [
    "leader_ok",
    "records",
    "subf_errs"
  ],
  "onet-1702-compile-maintain-records-relating-circulation": [
    "damaged",
    "loans",
    "returned"
  ],
  "onet-1705-verify-bibliographical-data-author-title": [
    "ed_mismatch",
    "items",
    "matched"
  ],
  "onet-1707-send-out-notices-about-lost": [
    "lost_items",
    "notified",
    "overdue"
  ],
  "onet-1717-design-posters-special-displays-promote": [
    "displays",
    "installed",
    "visitors"
  ],
  "onet-1718-compile-bibliographies-prepare-abstracts-subjects": [
    "abstracted",
    "sources",
    "verified"
  ],
  "onet-18518-compile-data-create-statistical-reports": [
    "checkouts",
    "open_days",
    "visits"
  ],
  "onet-22409-review-evaluate-book-reviews-catalogs": [
    "approved",
    "rej_cnt",
    "titles"
  ],
  "onet-22425-develop-maintain-troubleshoot-access-aids": [
    "broken_lnk",
    "guides",
    "updated"
  ],
  "std-apa7-mla9-chicago-norm": [
    "formatted",
    "refs",
    "style_err"
  ],
  "std-codemeta-jsonld-sync": [
    "cff_drift",
    "fields",
    "synced"
  ],
  "std-coins-html-span-extract": [
    "html_doc"
  ],
  "std-counter-r5-usage-rollup": [
    "header_tot",
    "title_sum",
    "zero_rows"
  ],
  "std-csl-style-xml-validate": [
    "csl_xml"
  ],
  "std-cutter-sanborn-table-calc": [
    "authors",
    "coded_ok",
    "collisions"
  ],
  "std-datacite-schema45-xml-lint": [
    "xml_doc"
  ],
  "std-dewey-ddc-callnumber-sort": [
    "bad_ddc",
    "calls",
    "in_order"
  ],
  "std-digital-microfilm-reel-index": [
    "bad_paths",
    "gap_iss",
    "issues"
  ],
  "std-dita-ditamap-ref-audit": [
    "ditamap_xml",
    "known_files"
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
        "bib_xref": "bibtex-from-crossref",
        "marc_bib": "marc21-bib-record",
        "circ_rec": "onet-1702-compile-maintain-records-relating-circulation",
        "bib_ver": "onet-1705-verify-bibliographical-data-author-title",
        "ovd_not": "onet-1707-send-out-notices-about-lost",
    }

    def fn_render_bib_xref(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["work_spec"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        req_k = {"type", "doi", "year", "author", "title"}
        opt_k = {"journal", "vol", "pages"}
        if not req_k.issubset(kv) or not set(kv).issubset(req_k | opt_k):
            return u.inv(tid, "bad_input")
        tmap = {"journal-article": "article", "proceedings-article": "inproceedings", "book": "book", "posted-content": "misc"}
        if kv["type"] not in tmap:
            return u.inv(tid, "bad_input")
        doi = kv["doi"]
        if not doi.startswith("10.") or "/" not in doi:
            return u.inv(tid, "bad_input")
        pfx = doi[3:doi.find("/")]
        if len(pfx) < 4 or not u.digits(pfx) or not doi[doi.find("/") + 1:]:
            return u.inv(tid, "bad_input")
        if not u.digits(kv["year"]) or not (1450 <= int(kv["year"]) <= 2100):
            return u.inv(tid, "bad_input")
        authors = [a.strip() for a in kv["author"].split(",") if a.strip()]
        if not authors:
            return u.inv(tid, "bad_input")
        esc_n = 0

        def _ltx(s):
            nonlocal esc_n
            out_c = []
            for ch in s:
                if ch in "&%$#_":
                    out_c.append("\\" + ch)
                    esc_n += 1
                else:
                    out_c.append(ch)
            return "".join(out_c)

        first_last = "".join(c for c in authors[0].split()[-1].lower() if c.isalnum()) or "anon"
        first_word = "".join(c for c in kv["title"].split()[0].lower() if c.isalnum()) or "work"
        ckey = f"{first_last}{kv['year']}{first_word}"
        btype = tmap[kv["type"]]
        lines = [f"@{btype}{{{ckey},"]
        lines.append(f"  author = {{{_ltx(' and '.join(authors))}}},")
        lines.append(f"  title = {{{_ltx(kv['title'])}}},")
        if "journal" in kv:
            lines.append(f"  journal = {{{_ltx(kv['journal'])}}},")
        if "vol" in kv:
            lines.append(f"  volume = {{{kv['vol']}}},")
        if "pages" in kv:
            lines.append(f"  pages = {{{kv['pages']}}},")
        lines.append(f"  year = {{{kv['year']}}},")
        lines.append(f"  doi = {{{doi}}}")
        lines.append("}")
        out = {
            "task_id": tid,
            "status": "valid",
            "entry_type": btype,
            "citekey": ckey,
            "author_count": len(authors),
            "escaped_chars": esc_n,
            "bibtex_lines": lines,
        }
        return out

    def fn_render_marc_bib(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rc = u.int_in(d["records"], 1, 100000)
        lo = u.int_in(d["leader_ok"], 0, 100000)
        se = u.int_in(d["subf_errs"], 0, 100000)
        if None in (rc, lo, se) or lo > rc:
            return u.inv(tid, "bad_input")
        bad_ldr = rc - lo
        ldr_bps = u.div_he(lo * 10000, rc)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_leaders": bad_ldr,
            "leader_bps": ldr_bps,
            "marc_valid": bad_ldr == 0 and se == 0,
        }

    def fn_render_circ_rec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ln = u.int_in(d["loans"], 1, 100000)
        rt = u.int_in(d["returned"], 0, 100000)
        dm = u.int_in(d["damaged"], 0, 100000)
        if None in (ln, rt, dm) or rt > ln or dm > rt:
            return u.inv(tid, "bad_input")
        out_cnt = ln - rt
        ret_bps = u.div_he(rt * 10000, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "checked_out": out_cnt,
            "return_bps": ret_bps,
            "circ_clean": out_cnt == 0 and dm == 0,
        }

    def fn_render_bib_ver(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        it = u.int_in(d["items"], 1, 50000)
        mt = u.int_in(d["matched"], 0, 50000)
        em = u.int_in(d["ed_mismatch"], 0, 50000)
        if None in (it, mt, em) or mt + em > it:
            return u.inv(tid, "bad_input")
        unver = it - mt - em
        match_bps = u.div_he(mt * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified_items": unver,
            "match_bps": match_bps,
            "bib_verified": unver == 0 and em == 0,
        }

    def fn_render_ovd_not(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ov = u.int_in(d["overdue"], 1, 50000)
        nt = u.int_in(d["notified"], 0, 50000)
        ls = u.int_in(d["lost_items"], 0, 50000)
        if None in (ov, nt, ls) or nt > ov or ls > ov:
            return u.inv(tid, "bad_input")
        pending = ov - nt
        not_bps = u.div_he(nt * 10000, ov)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_notices": pending,
            "notified_bps": not_bps,
            "notices_complete": pending == 0,
        }

    RENDER_FNS = {
        "bibtex-from-crossref": fn_render_bib_xref,
        "marc21-bib-record": fn_render_marc_bib,
        "onet-1702-compile-maintain-records-relating-circulation": fn_render_circ_rec,
        "onet-1705-verify-bibliographical-data-author-title": fn_render_bib_ver,
        "onet-1707-send-out-notices-about-lost": fn_render_ovd_not,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "lib_disp": "onet-1717-design-posters-special-displays-promote",
        "bib_abs": "onet-1718-compile-bibliographies-prepare-abstracts-subjects",
        "lib_stat": "onet-18518-compile-data-create-statistical-reports",
        "mat_rev": "onet-22409-review-evaluate-book-reviews-catalogs",
        "acc_aid": "onet-22425-develop-maintain-troubleshoot-access-aids",
    }

    def fn_render_lib_disp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dp = u.int_in(d["displays"], 1, 500)
        ins = u.int_in(d["installed"], 0, 500)
        vs = u.int_in(d["visitors"], 0, 1000000)
        if None in (dp, ins, vs) or ins > dp:
            return u.inv(tid, "bad_input")
        pending = dp - ins
        avg_vis = 0 if ins == 0 else u.div_he(vs, ins)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_displays": pending,
            "avg_visitors": avg_vis,
            "campaign_ready": pending == 0,
        }

    def fn_render_bib_abs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sr = u.int_in(d["sources"], 1, 50000)
        ab = u.int_in(d["abstracted"], 0, 50000)
        vr = u.int_in(d["verified"], 0, 50000)
        if None in (sr, ab, vr) or ab > sr or vr > ab:
            return u.inv(tid, "bad_input")
        rem_abs = sr - ab
        ver_bps = u.div_he(vr * 10000, sr)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_abstracts": rem_abs,
            "verified_bps": ver_bps,
            "bib_complete": rem_abs == 0 and vr == sr,
        }

    def fn_render_lib_stat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        vs = u.int_in(d["visits"], 1, 10000000)
        ck = u.int_in(d["checkouts"], 0, 10000000)
        od = u.int_in(d["open_days"], 1, 366)
        if None in (vs, ck, od):
            return u.inv(tid, "bad_input")
        daily_vis = u.div_he(vs, od)
        chk_per_100 = u.div_he(ck * 100, vs)
        return {
            "task_id": tid,
            "status": "valid",
            "daily_visits": daily_vis,
            "checkouts_per_100": chk_per_100,
            "high_circulation": chk_per_100 >= 150,
        }

    def fn_render_mat_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tt = u.int_in(d["titles"], 1, 50000)
        ap = u.int_in(d["approved"], 0, 50000)
        rj = u.int_in(d["rej_cnt"], 0, 50000)
        if None in (tt, ap, rj) or ap + rj > tt:
            return u.inv(tid, "bad_input")
        pending = tt - ap - rj
        appr_bps = u.div_he(ap * 10000, tt)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_review": pending,
            "approved_bps": appr_bps,
            "review_done": pending == 0,
        }

    def fn_render_acc_aid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gd = u.int_in(d["guides"], 1, 10000)
        bl = u.int_in(d["broken_lnk"], 0, 100000)
        up = u.int_in(d["updated"], 0, 10000)
        if None in (gd, bl, up) or up > gd:
            return u.inv(tid, "bad_input")
        stale = gd - up
        fresh_bps = u.div_he(up * 10000, gd)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_guides": stale,
            "fresh_bps": fresh_bps,
            "aids_healthy": stale == 0 and bl == 0,
        }

    RENDER_FNS = {
        "onet-1717-design-posters-special-displays-promote": fn_render_lib_disp,
        "onet-1718-compile-bibliographies-prepare-abstracts-subjects": fn_render_bib_abs,
        "onet-18518-compile-data-create-statistical-reports": fn_render_lib_stat,
        "onet-22409-review-evaluate-book-reviews-catalogs": fn_render_mat_rev,
        "onet-22425-develop-maintain-troubleshoot-access-aids": fn_render_acc_aid,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "cite_norm": "std-apa7-mla9-chicago-norm",
        "codemeta_s": "std-codemeta-jsonld-sync",
        "coins_ext": "std-coins-html-span-extract",
        "counter_r5": "std-counter-r5-usage-rollup",
        "csl_xml": "std-csl-style-xml-validate",
    }

    def fn_render_cite_norm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rf = u.int_in(d["refs"], 1, 50000)
        fm = u.int_in(d["formatted"], 0, 50000)
        se = u.int_in(d["style_err"], 0, 50000)
        if None in (rf, fm, se) or fm > rf or se > rf:
            return u.inv(tid, "bad_input")
        unfmt = rf - fm
        fmt_bps = u.div_he(fm * 10000, rf)
        return {
            "task_id": tid,
            "status": "valid",
            "unformatted_refs": unfmt,
            "formatted_bps": fmt_bps,
            "citations_clean": unfmt == 0 and se == 0,
        }

    def fn_render_codemeta_s(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fl = u.int_in(d["fields"], 1, 500)
        sy = u.int_in(d["synced"], 0, 500)
        dr = u.int_in(d["cff_drift"], 0, 500)
        if None in (fl, sy, dr) or sy + dr > fl:
            return u.inv(tid, "bad_input")
        missing = fl - sy - dr
        sync_bps = u.div_he(sy * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_fields": missing,
            "sync_bps": sync_bps,
            "codemeta_synced": missing == 0 and dr == 0,
        }

    def fn_render_coins_ext(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["html_doc"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")

        def _pct_dec(s):
            out_c = []
            i, n = 0, len(s)
            hx = "0123456789abcdefABCDEF"
            while i < n:
                if s[i] == "+":
                    out_c.append(" ")
                    i += 1
                elif s[i] == "%" and i + 2 < n and s[i + 1] in hx and s[i + 2] in hx:
                    out_c.append(chr(int(s[i + 1:i + 3], 16)))
                    i += 3
                else:
                    out_c.append(s[i])
                    i += 1
            return "".join(out_c)

        gmap = {"article": "article-journal", "book": "book", "bookitem": "chapter", "proceeding": "paper-conference"}
        items = []
        span_n = 0
        miss_t = 0
        pos = 0
        while True:
            idx = raw.find("<span", pos)
            if idx < 0:
                break
            end = raw.find(">", idx)
            if end < 0:
                return u.inv(tid, "bad_input")
            tag_body = raw[idx + 5:end]
            pos = end + 1
            if "class='Z3988'" not in tag_body:
                continue
            span_n += 1
            tk = "title='"
            ti = tag_body.find(tk)
            if ti < 0:
                miss_t += 1
                continue
            te = tag_body.find("'", ti + len(tk))
            if te < 0:
                return u.inv(tid, "bad_input")
            qs = tag_body[ti + len(tk):te].replace("&amp;", "&")
            kv = {}
            for pair in qs.split("&"):
                if "=" in pair:
                    pk, pv = pair.split("=", 1)
                    kv[pk.strip()] = _pct_dec(pv.strip())
            title = kv.get("rft.atitle") or kv.get("rft.btitle") or ""
            if not title:
                miss_t += 1
                continue
            au = kv.get("rft.aulast", "")
            if kv.get("rft.aufirst"):
                au = f"{au}, {kv['rft.aufirst']}" if au else kv["rft.aufirst"]
            csl_t = gmap.get(kv.get("rft.genre", "article"), "article-journal")
            items.append({"type": csl_t, "title": title, "author": au, "date": kv.get("rft.date", "")})
        if span_n == 0:
            return u.inv(tid, "bad_input")
        out = {
            "task_id": tid,
            "status": "valid",
            "span_count": span_n,
            "parsed_count": len(items),
            "missing_title": miss_t,
            "csl_items": items,
            "coins_valid": miss_t == 0,
        }
        return out

    def fn_render_counter_r5(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ts = u.int_in(d["title_sum"], 0, 100000000)
        ht = u.int_in(d["header_tot"], 0, 100000000)
        zr = u.int_in(d["zero_rows"], 0, 100000)
        if None in (ts, ht, zr):
            return u.inv(tid, "bad_input")
        delta = ts - ht
        reconciled = delta == 0 and zr == 0
        return {
            "task_id": tid,
            "status": "valid",
            "rollup_delta": delta,
            "totals_match": delta == 0,
            "counter_valid": reconciled,
        }

    def fn_render_csl_xml(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["csl_xml"], 220)
        if raw is None or not raw.startswith("<"):
            return u.inv(tid, "bad_input")
        valid_terms = {"and", "et-al", "page", "volume", "issue", "edition", "editor", "translator", "in", "retrieved", "accessed", "ibid"}
        stack = []
        tags = []
        i, n = 0, len(raw)
        while i < n:
            if raw[i] == "<":
                j = raw.find(">", i + 1)
                if j < 0:
                    return u.inv(tid, "bad_input")
                body = raw[i + 1:j].strip()
                if not body:
                    return u.inv(tid, "bad_input")
                if body.startswith("/"):
                    ct = body[1:].strip()
                    if not stack or stack[-1] != ct:
                        return u.inv(tid, "bad_input")
                    stack.pop()
                else:
                    sc = body.endswith("/")
                    if sc:
                        body = body[:-1].strip()
                    parts = body.split()
                    tg = parts[0]
                    attrs = {}
                    for ap in parts[1:]:
                        if "=" in ap:
                            ak, av = ap.split("=", 1)
                            attrs[ak] = av.strip("'")
                    tags.append((tg, attrs, list(stack)))
                    if not sc:
                        stack.append(tg)
                i = j + 1
            else:
                j = raw.find("<", i)
                i = n if j < 0 else j
        if stack or not tags:
            return u.inv(tid, "bad_input")
        sch_err = 0
        term_err = 0
        root_t, root_a, _ = tags[0]
        if root_t != "style" or root_a.get("version") != "1.0" or root_a.get("class") not in ("in-text", "note"):
            sch_err += 1
        has_info_title = any(t == "title" and "info" in anc for t, _, anc in tags)
        has_info_id = any(t == "id" and "info" in anc for t, _, anc in tags)
        has_cit_layout = any(t == "layout" and "citation" in anc for t, _, anc in tags)
        if not has_info_title:
            sch_err += 1
        if not has_info_id:
            sch_err += 1
        if not has_cit_layout:
            sch_err += 1
        macros = {a.get("name") for t, a, _ in tags if t == "macro" and a.get("name")}
        undef_m = 0
        for t, a, _ in tags:
            if t == "text":
                if "macro" in a and a["macro"] not in macros:
                    undef_m += 1
                if "term" in a and a["term"] not in valid_terms:
                    term_err += 1
        tot_err = sch_err + term_err + undef_m
        out = {
            "task_id": tid,
            "status": "valid",
            "macro_count": len(macros),
            "schema_errors": sch_err,
            "term_errors": term_err,
            "undef_macros": undef_m,
            "total_errors": tot_err,
            "csl_valid": tot_err == 0,
        }
        return out

    RENDER_FNS = {
        "std-apa7-mla9-chicago-norm": fn_render_cite_norm,
        "std-codemeta-jsonld-sync": fn_render_codemeta_s,
        "std-coins-html-span-extract": fn_render_coins_ext,
        "std-counter-r5-usage-rollup": fn_render_counter_r5,
        "std-csl-style-xml-validate": fn_render_csl_xml,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "cutter_tbl": "std-cutter-sanborn-table-calc",
        "datacite_v": "std-datacite-schema45-xml-lint",
        "dewey_sort": "std-dewey-ddc-callnumber-sort",
        "microfilm": "std-digital-microfilm-reel-index",
        "dita_map": "std-dita-ditamap-ref-audit",
    }

    def fn_render_cutter_tbl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        au = u.int_in(d["authors"], 1, 50000)
        co = u.int_in(d["coded_ok"], 0, 50000)
        cl = u.int_in(d["collisions"], 0, 50000)
        if None in (au, co, cl) or co > au or cl > au:
            return u.inv(tid, "bad_input")
        uncoded = au - co
        code_bps = u.div_he(co * 10000, au)
        return {
            "task_id": tid,
            "status": "valid",
            "uncoded_authors": uncoded,
            "coded_bps": code_bps,
            "cutter_clean": uncoded == 0 and cl == 0,
        }

    def fn_render_datacite_v(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["xml_doc"], 220)
        if raw is None or not raw.startswith("<"):
            return u.inv(tid, "bad_input")
        stack = []
        elems = []
        i, n = 0, len(raw)
        while i < n:
            if raw[i] == "<":
                j = raw.find(">", i + 1)
                if j < 0:
                    return u.inv(tid, "bad_input")
                body = raw[i + 1:j].strip()
                if not body:
                    return u.inv(tid, "bad_input")
                if body.startswith("/"):
                    ct = body[1:].strip()
                    if not stack or stack[-1]["tag"] != ct:
                        return u.inv(tid, "bad_input")
                    stack.pop()
                else:
                    sc = body.endswith("/")
                    if sc:
                        body = body[:-1].strip()
                    ps = body.split()
                    tg = ps[0]
                    at = {}
                    for ap in ps[1:]:
                        if "=" in ap:
                            ak, av = ap.split("=", 1)
                            at[ak] = av.strip("'")
                    nd = {"tag": tg, "attrs": at, "text": ""}
                    elems.append(nd)
                    if not sc:
                        stack.append(nd)
                i = j + 1
            else:
                j = raw.find("<", i)
                if j < 0:
                    j = n
                if stack:
                    stack[-1]["text"] += raw[i:j]
                i = j
        if stack or not elems or elems[0]["tag"] != "resource":
            return u.inv(tid, "bad_input")

        def _orcid_ok(val):
            parts = val.split("-")
            if len(parts) != 4 or any(len(p) != 4 for p in parts):
                return False
            digs = "".join(parts)
            if not u.digits(digs[:15]) or digs[15] not in "0123456789X":
                return False
            tot = 0
            for ch in digs[:15]:
                tot = (tot + int(ch)) * 2
            rem = tot % 11
            res = (12 - rem) % 11
            exp = "X" if res == 10 else str(res)
            return digs[15] == exp

        def _ror_ok(val):
            s = val[16:] if val.startswith("https://ror.org/") else val
            if len(s) != 9 or s[0] != "0" or not u.digits(s[7:]):
                return False
            alf = "0123456789abcdefghjkmnpqrstvwxyz"
            return all(c in alf for c in s[:7])

        rtypes = {"Dataset", "Software", "Text", "Collection", "Model", "Workflow", "Preprint"}
        doi_ok = False
        orc_ok = orc_bad = ror_ok = ror_bad = 0
        seen_req = set()
        for el in elems:
            tg, at, tx = el["tag"], el["attrs"], el["text"].strip()
            if tg == "id" and at.get("type") == "DOI":
                sl = tx.find("/")
                if tx.startswith("10.") and sl >= 7 and u.digits(tx[3:sl]) and sl < len(tx) - 1:
                    doi_ok = True
                    seen_req.add("id")
            elif tg == "creator" and tx:
                seen_req.add("creator")
                if "orcid" in at:
                    if _orcid_ok(at["orcid"]):
                        orc_ok += 1
                    else:
                        orc_bad += 1
                if "ror" in at:
                    if _ror_ok(at["ror"]):
                        ror_ok += 1
                    else:
                        ror_bad += 1
            elif tg == "title" and tx:
                seen_req.add("title")
            elif tg == "publisher" and tx:
                seen_req.add("publisher")
            elif tg == "year" and u.digits(tx) and 1450 <= int(tx) <= 2100:
                seen_req.add("year")
            elif tg == "rtype" and tx in rtypes:
                seen_req.add("rtype")
        miss_req = len({"id", "creator", "title", "publisher", "year", "rtype"} - seen_req)
        out = {
            "task_id": tid,
            "status": "valid",
            "doi_ok": doi_ok,
            "orcid_ok": orc_ok,
            "orcid_bad": orc_bad,
            "ror_ok": ror_ok,
            "ror_bad": ror_bad,
            "missing_required": miss_req,
            "schema45_pass": doi_ok and orc_bad == 0 and ror_bad == 0 and miss_req == 0,
        }
        return out

    def fn_render_dewey_sort(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cl = u.int_in(d["calls"], 1, 100000)
        io = u.int_in(d["in_order"], 0, 100000)
        bd = u.int_in(d["bad_ddc"], 0, 100000)
        if None in (cl, io, bd) or io + bd > cl:
            return u.inv(tid, "bad_input")
        misplaced = cl - io - bd
        ord_bps = u.div_he(io * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "misplaced_calls": misplaced,
            "in_order_bps": ord_bps,
            "shelf_sorted": misplaced == 0 and bd == 0,
        }

    def fn_render_microfilm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        iss = u.int_in(d["issues"], 1, 100000)
        mi = u.int_in(d["gap_iss"], 0, 100000)
        bp = u.int_in(d["bad_paths"], 0, 100000)
        if None in (iss, mi, bp) or mi + bp > iss:
            return u.inv(tid, "bad_input")
        complete = iss - mi - bp
        comp_bps = u.div_he(complete * 10000, iss)
        return {
            "task_id": tid,
            "status": "valid",
            "complete_issues": complete,
            "complete_bps": comp_bps,
            "reel_intact": mi == 0 and bp == 0,
        }

    def fn_render_dita_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["ditamap_xml"], 210)
        kf = u.str_id(d["known_files"], 180)
        if raw is None or kf is None or not raw.startswith("<"):
            return u.inv(tid, "bad_input")
        known = {x.strip() for x in kf.split("|") if x.strip()}
        if not known:
            return u.inv(tid, "bad_input")
        stack = []
        tags = []
        i, n = 0, len(raw)
        while i < n:
            if raw[i] == "<":
                j = raw.find(">", i + 1)
                if j < 0:
                    return u.inv(tid, "bad_input")
                body = raw[i + 1:j].strip()
                if not body:
                    return u.inv(tid, "bad_input")
                if body.startswith("/"):
                    ct = body[1:].strip()
                    if not stack or stack[-1] != ct:
                        return u.inv(tid, "bad_input")
                    stack.pop()
                else:
                    sc = body.endswith("/")
                    if sc:
                        body = body[:-1].strip()
                    ps = body.split()
                    at = {}
                    for ap in ps[1:]:
                        if "=" in ap:
                            ak, av = ap.split("=", 1)
                            at[ak] = av.strip("'")
                    tags.append((ps[0], at))
                    if not sc:
                        stack.append(ps[0])
                i = j + 1
            else:
                j = raw.find("<", i)
                i = n if j < 0 else j
        if stack or not tags or tags[0][0] != "map":
            return u.inv(tid, "bad_input")
        ref_n = broken_n = bad_con = dup_n = 0
        seen_href = set()
        for tg, at in tags:
            if tg in ("topicref", "keydef", "mapref"):
                if "href" in at:
                    ref_n += 1
                    hr = at["href"]
                    if hr in seen_href:
                        dup_n += 1
                    seen_href.add(hr)
                    if at.get("scope") != "external":
                        if ".." in hr or hr not in known:
                            broken_n += 1
                if "conref" in at:
                    ref_n += 1
                    cr = at["conref"]
                    if ".." in cr or cr.find("#") <= 0 or "/" not in cr.split("#", 1)[1] or cr not in known:
                        bad_con += 1
        if ref_n == 0:
            return u.inv(tid, "bad_input")
        ok_r = max(0, ref_n - broken_n - bad_con)
        out = {
            "task_id": tid,
            "status": "valid",
            "ref_count": ref_n,
            "broken_refs": broken_n,
            "bad_conrefs": bad_con,
            "dup_refs": dup_n,
            "resolved_bps": u.div_he(ok_r * 10000, ref_n),
            "ditamap_valid": broken_n == 0 and bad_con == 0 and dup_n == 0,
        }
        return out

    RENDER_FNS = {
        "std-cutter-sanborn-table-calc": fn_render_cutter_tbl,
        "std-datacite-schema45-xml-lint": fn_render_datacite_v,
        "std-dewey-ddc-callnumber-sort": fn_render_dewey_sort,
        "std-digital-microfilm-reel-index": fn_render_microfilm,
        "std-dita-ditamap-ref-audit": fn_render_dita_map,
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
