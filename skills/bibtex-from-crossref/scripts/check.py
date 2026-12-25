#!/usr/bin/env python3
"""Clean-room independent verifier for bibtex-from-crossref."""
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

    def fn_check_bib_xref(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["work_spec"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if not {"type", "doi", "year", "author", "title"}.issubset(mp) or set(mp) - {"type", "doi", "year", "author", "title", "journal", "vol", "pages"}:
            return u.inv(tid, "bad_input")
        kinds = {"journal-article": "article", "proceedings-article": "inproceedings", "book": "book", "posted-content": "misc"}
        if mp["type"] not in kinds:
            return u.inv(tid, "bad_input")
        doi = mp["doi"]
        sl = doi.find("/")
        if not doi.startswith("10.") or sl < 7 or not u.digits(doi[3:sl]) or sl == len(doi) - 1:
            return u.inv(tid, "bad_input")
        if not u.digits(mp["year"]) or int(mp["year"]) < 1450 or int(mp["year"]) > 2100:
            return u.inv(tid, "bad_input")
        auths = [a.strip() for a in mp["author"].split(",") if a.strip()]
        if not auths:
            return u.inv(tid, "bad_input")

        def esc(s):
            cnt = 0
            buf = []
            for c in s:
                if c in ("&", "%", "$", "#", "_"):
                    buf.append("\\" + c)
                    cnt += 1
                else:
                    buf.append(c)
            return "".join(buf), cnt

        a_str, c1 = esc(" and ".join(auths))
        t_str, c2 = esc(mp["title"])
        tot_esc = c1 + c2
        j_str = None
        if "journal" in mp:
            j_str, c3 = esc(mp["journal"])
            tot_esc += c3
        ln = "".join(c for c in auths[0].split()[-1].lower() if c.isalnum()) or "anon"
        fw = "".join(c for c in mp["title"].split()[0].lower() if c.isalnum()) or "work"
        key = ln + mp["year"] + fw
        bt = kinds[mp["type"]]
        bib = [f"@{bt}{{{key},", f"  author = {{{a_str}}},", f"  title = {{{t_str}}},"]
        if j_str is not None:
            bib.append(f"  journal = {{{j_str}}},")
        if "vol" in mp:
            bib.append(f"  volume = {{{mp['vol']}}},")
        if "pages" in mp:
            bib.append(f"  pages = {{{mp['pages']}}},")
        bib.append(f"  year = {{{mp['year']}}},")
        bib.append(f"  doi = {{{doi}}}")
        bib.append("}")
        return {
            "task_id": tid,
            "status": "valid",
            "entry_type": bt,
            "citekey": key,
            "author_count": len(auths),
            "escaped_chars": tot_esc,
            "bibtex_lines": bib,
        }

    def fn_check_marc_bib(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["records"], 1, 100000)
        ok_l = u.int_in(d["leader_ok"], 0, 100000)
        err_s = u.int_in(d["subf_errs"], 0, 100000)
        if any(v is None for v in (tot, ok_l, err_s)) or ok_l > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        bl = tot - ok_l
        bps = rhe(ok_l * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_leaders": bl,
            "leader_bps": bps,
            "marc_valid": (bl == 0) and (err_s == 0),
        }

    def fn_check_circ_rec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["loans"], 1, 100000)
        ret = u.int_in(d["returned"], 0, 100000)
        dmg = u.int_in(d["damaged"], 0, 100000)
        if any(v is None for v in (tot, ret, dmg)) or ret > tot or dmg > ret:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - ret
        bps = rhe(ret * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "checked_out": rem,
            "return_bps": bps,
            "circ_clean": (rem == 0) and (dmg == 0),
        }

    def fn_check_bib_ver(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["items"], 1, 50000)
        mat = u.int_in(d["matched"], 0, 50000)
        mis = u.int_in(d["ed_mismatch"], 0, 50000)
        if any(v is None for v in (tot, mat, mis)) or mat + mis > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - (mat + mis)
        bps = rhe(mat * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unverified_items": rem,
            "match_bps": bps,
            "bib_verified": (rem == 0) and (mis == 0),
        }

    def fn_check_ovd_not(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["overdue"], 1, 50000)
        snt = u.int_in(d["notified"], 0, 50000)
        lst = u.int_in(d["lost_items"], 0, 50000)
        if any(v is None for v in (tot, snt, lst)) or snt > tot or lst > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - snt
        bps = rhe(snt * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_notices": rem,
            "notified_bps": bps,
            "notices_complete": rem == 0,
        }

    CHECK_FNS = {
        "bibtex-from-crossref": fn_check_bib_xref,
        "marc21-bib-record": fn_check_marc_bib,
        "onet-1702-compile-maintain-records-relating-circulation": fn_check_circ_rec,
        "onet-1705-verify-bibliographical-data-author-title": fn_check_bib_ver,
        "onet-1707-send-out-notices-about-lost": fn_check_ovd_not,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "lib_disp": "onet-1717-design-posters-special-displays-promote",
        "bib_abs": "onet-1718-compile-bibliographies-prepare-abstracts-subjects",
        "lib_stat": "onet-18518-compile-data-create-statistical-reports",
        "mat_rev": "onet-22409-review-evaluate-book-reviews-catalogs",
        "acc_aid": "onet-22425-develop-maintain-troubleshoot-access-aids",
    }

    def fn_check_lib_disp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["displays"], 1, 500)
        up = u.int_in(d["installed"], 0, 500)
        vis = u.int_in(d["visitors"], 0, 1000000)
        if any(v is None for v in (tot, up, vis)) or up > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - up
        avg = 0 if up == 0 else rhe(vis, up)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_displays": rem,
            "avg_visitors": avg,
            "campaign_ready": rem == 0,
        }

    def fn_check_bib_abs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["sources"], 1, 50000)
        abs_n = u.int_in(d["abstracted"], 0, 50000)
        ver_n = u.int_in(d["verified"], 0, 50000)
        if any(v is None for v in (tot, abs_n, ver_n)) or abs_n > tot or ver_n > abs_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - abs_n
        bps = rhe(ver_n * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_abstracts": gap,
            "verified_bps": bps,
            "bib_complete": (gap == 0) and (ver_n == tot),
        }

    def fn_check_lib_stat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        vis = u.int_in(d["visits"], 1, 10000000)
        chk = u.int_in(d["checkouts"], 0, 10000000)
        dys = u.int_in(d["open_days"], 1, 366)
        if any(v is None for v in (vis, chk, dys)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        dv = rhe(vis, dys)
        c100 = rhe(chk * 100, vis)
        return {
            "task_id": tid,
            "status": "valid",
            "daily_visits": dv,
            "checkouts_per_100": c100,
            "high_circulation": c100 >= 150,
        }

    def fn_check_mat_rev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["titles"], 1, 50000)
        yes_n = u.int_in(d["approved"], 0, 50000)
        no_n = u.int_in(d["rej_cnt"], 0, 50000)
        if any(v is None for v in (tot, yes_n, no_n)) or yes_n + no_n > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - (yes_n + no_n)
        bps = rhe(yes_n * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_review": rem,
            "approved_bps": bps,
            "review_done": rem == 0,
        }

    def fn_check_acc_aid(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["guides"], 1, 10000)
        brk = u.int_in(d["broken_lnk"], 0, 100000)
        cur = u.int_in(d["updated"], 0, 10000)
        if any(v is None for v in (tot, brk, cur)) or cur > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        stl = tot - cur
        bps = rhe(cur * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_guides": stl,
            "fresh_bps": bps,
            "aids_healthy": (stl == 0) and (brk == 0),
        }

    CHECK_FNS = {
        "onet-1717-design-posters-special-displays-promote": fn_check_lib_disp,
        "onet-1718-compile-bibliographies-prepare-abstracts-subjects": fn_check_bib_abs,
        "onet-18518-compile-data-create-statistical-reports": fn_check_lib_stat,
        "onet-22409-review-evaluate-book-reviews-catalogs": fn_check_mat_rev,
        "onet-22425-develop-maintain-troubleshoot-access-aids": fn_check_acc_aid,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "cite_norm": "std-apa7-mla9-chicago-norm",
        "codemeta_s": "std-codemeta-jsonld-sync",
        "coins_ext": "std-coins-html-span-extract",
        "counter_r5": "std-counter-r5-usage-rollup",
        "csl_xml": "std-csl-style-xml-validate",
    }

    def fn_check_cite_norm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["refs"], 1, 50000)
        ok_f = u.int_in(d["formatted"], 0, 50000)
        err = u.int_in(d["style_err"], 0, 50000)
        if any(v is None for v in (tot, ok_f, err)) or ok_f > tot or err > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - ok_f
        bps = rhe(ok_f * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unformatted_refs": gap,
            "formatted_bps": bps,
            "citations_clean": (gap == 0) and (err == 0),
        }

    def fn_check_codemeta_s(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["fields"], 1, 500)
        mat = u.int_in(d["synced"], 0, 500)
        drf = u.int_in(d["cff_drift"], 0, 500)
        if any(v is None for v in (tot, mat, drf)) or mat + drf > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = tot - (mat + drf)
        bps = rhe(mat * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_fields": rem,
            "sync_bps": bps,
            "codemeta_synced": (rem == 0) and (drf == 0),
        }

    def fn_check_coins_ext(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        doc = u.str_id(d["html_doc"], 220)
        if doc is None:
            return u.inv(tid, "bad_input")

        def unq(s):
            buf = []
            k, ln = 0, len(s)
            while k < ln:
                ch = s[k]
                if ch == "+":
                    buf.append(" ")
                    k += 1
                elif ch == "%" and k + 2 < ln:
                    h = s[k + 1:k + 3]
                    if all(c in "0123456789abcdefABCDEF" for c in h):
                        buf.append(chr(int(h, 16)))
                        k += 3
                    else:
                        buf.append(ch)
                        k += 1
                else:
                    buf.append(ch)
                    k += 1
            return "".join(buf)

        genres = {"article": "article-journal", "book": "book", "bookitem": "chapter", "proceeding": "paper-conference"}
        csl = []
        sc = mt = 0
        cur = 0
        while cur < len(doc):
            st = doc.find("<span", cur)
            if st == -1:
                break
            gt = doc.find(">", st)
            if gt == -1:
                return u.inv(tid, "bad_input")
            attrs = doc[st + 5:gt]
            cur = gt + 1
            if "class='Z3988'" not in attrs:
                continue
            sc += 1
            p = attrs.find("title='")
            if p == -1:
                mt += 1
                continue
            q = attrs.find("'", p + 7)
            if q == -1:
                return u.inv(tid, "bad_input")
            raw_q = attrs[p + 7:q].replace("&amp;", "&")
            mp = {}
            for part in raw_q.split("&"):
                eq = part.find("=")
                if eq > 0:
                    mp[part[:eq].strip()] = unq(part[eq + 1:].strip())
            ttl = mp.get("rft.atitle") or mp.get("rft.btitle") or ""
            if not ttl:
                mt += 1
                continue
            al, af = mp.get("rft.aulast", ""), mp.get("rft.aufirst", "")
            who = f"{al}, {af}" if (al and af) else (al or af)
            csl.append({"type": genres.get(mp.get("rft.genre", "article"), "article-journal"), "title": ttl, "author": who, "date": mp.get("rft.date", "")})
        if sc == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "span_count": sc,
            "parsed_count": len(csl),
            "missing_title": mt,
            "csl_items": csl,
            "coins_valid": mt == 0,
        }

    def fn_check_counter_r5(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sum_t = u.int_in(d["title_sum"], 0, 100000000)
        hdr_t = u.int_in(d["header_tot"], 0, 100000000)
        z_cnt = u.int_in(d["zero_rows"], 0, 100000)
        if any(v is None for v in (sum_t, hdr_t, z_cnt)):
            return u.inv(tid, "bad_input")
        diff = sum_t - hdr_t
        eq_f = diff == 0
        ok = eq_f and (z_cnt == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "rollup_delta": diff,
            "totals_match": eq_f,
            "counter_valid": ok,
        }

    def fn_check_csl_xml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        xml = u.str_id(d["csl_xml"], 220)
        if xml is None or not xml.startswith("<"):
            return u.inv(tid, "bad_input")
        terms = ("and", "et-al", "page", "volume", "issue", "edition", "editor", "translator", "in", "retrieved", "accessed", "ibid")
        stk = []
        nodes = []
        p, lim = 0, len(xml)
        while p < lim:
            if xml[p] == "<":
                q = xml.find(">", p + 1)
                if q == -1:
                    return u.inv(tid, "bad_input")
                ins = xml[p + 1:q].strip()
                if not ins:
                    return u.inv(tid, "bad_input")
                if ins[0] == "/":
                    nm = ins[1:].strip()
                    if not stk or stk[-1] != nm:
                        return u.inv(tid, "bad_input")
                    stk.pop()
                else:
                    closed = ins.endswith("/")
                    if closed:
                        ins = ins[:-1].strip()
                    toks = ins.split()
                    nm = toks[0]
                    am = {}
                    for tk in toks[1:]:
                        eq = tk.find("=")
                        if eq > 0:
                            am[tk[:eq]] = tk[eq + 1:].strip("'")
                    nodes.append((nm, am, tuple(stk)))
                    if not closed:
                        stk.append(nm)
                p = q + 1
            else:
                nx = xml.find("<", p)
                p = lim if nx == -1 else nx
        if stk or not nodes:
            return u.inv(tid, "bad_input")
        se = te = um = 0
        rt, ra, _ = nodes[0]
        if rt != "style" or ra.get("version") != "1.0" or ra.get("class") not in ("in-text", "note"):
            se += 1
        if not any(t == "title" and "info" in an for t, _, an in nodes):
            se += 1
        if not any(t == "id" and "info" in an for t, _, an in nodes):
            se += 1
        if not any(t == "layout" and "citation" in an for t, _, an in nodes):
            se += 1
        defs = {a["name"] for t, a, _ in nodes if t == "macro" and "name" in a and a["name"]}
        for t, a, _ in nodes:
            if t == "text":
                if "macro" in a and a["macro"] not in defs:
                    um += 1
                if "term" in a and a["term"] not in terms:
                    te += 1
        errs = se + te + um
        return {
            "task_id": tid,
            "status": "valid",
            "macro_count": len(defs),
            "schema_errors": se,
            "term_errors": te,
            "undef_macros": um,
            "total_errors": errs,
            "csl_valid": errs == 0,
        }

    CHECK_FNS = {
        "std-apa7-mla9-chicago-norm": fn_check_cite_norm,
        "std-codemeta-jsonld-sync": fn_check_codemeta_s,
        "std-coins-html-span-extract": fn_check_coins_ext,
        "std-counter-r5-usage-rollup": fn_check_counter_r5,
        "std-csl-style-xml-validate": fn_check_csl_xml,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "cutter_tbl": "std-cutter-sanborn-table-calc",
        "datacite_v": "std-datacite-schema45-xml-lint",
        "dewey_sort": "std-dewey-ddc-callnumber-sort",
        "microfilm": "std-digital-microfilm-reel-index",
        "dita_map": "std-dita-ditamap-ref-audit",
    }

    def fn_check_cutter_tbl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["authors"], 1, 50000)
        ok_c = u.int_in(d["coded_ok"], 0, 50000)
        col = u.int_in(d["collisions"], 0, 50000)
        if any(v is None for v in (tot, ok_c, col)) or ok_c > tot or col > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - ok_c
        bps = rhe(ok_c * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "uncoded_authors": rem,
            "coded_bps": bps,
            "cutter_clean": (rem == 0) and (col == 0),
        }

    def fn_check_datacite_v(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        xml = u.str_id(d["xml_doc"], 220)
        if xml is None or not xml.startswith("<"):
            return u.inv(tid, "bad_input")
        stk = []
        nds = []
        p, lim = 0, len(xml)
        while p < lim:
            if xml[p] == "<":
                q = xml.find(">", p + 1)
                if q == -1:
                    return u.inv(tid, "bad_input")
                ins = xml[p + 1:q].strip()
                if not ins:
                    return u.inv(tid, "bad_input")
                if ins[0] == "/":
                    nm = ins[1:].strip()
                    if not stk or stk[-1][0] != nm:
                        return u.inv(tid, "bad_input")
                    stk.pop()
                else:
                    cl = ins.endswith("/")
                    if cl:
                        ins = ins[:-1].strip()
                    toks = ins.split()
                    am = {}
                    for tk in toks[1:]:
                        eq = tk.find("=")
                        if eq > 0:
                            am[tk[:eq]] = tk[eq + 1:].strip("'")
                    rec = [toks[0], am, []]
                    nds.append(rec)
                    if not cl:
                        stk.append(rec)
                p = q + 1
            else:
                nx = xml.find("<", p)
                if nx == -1:
                    nx = lim
                if stk:
                    stk[-1][2].append(xml[p:nx])
                p = nx
        if stk or not nds or nds[0][0] != "resource":
            return u.inv(tid, "bad_input")

        def chk_orcid(s):
            segs = s.split("-")
            if len(segs) != 4 or any(len(x) != 4 for x in segs):
                return False
            raw16 = "".join(segs)
            if not u.digits(raw16[:15]) or raw16[15] not in "0123456789X":
                return False
            acc = 0
            for ch in raw16[:15]:
                acc = (acc + (ord(ch) - 48)) * 2
            chk = (12 - (acc % 11)) % 11
            want = "X" if chk == 10 else chr(48 + chk)
            return raw16[15] == want

        def chk_ror(s):
            b = s[16:] if s.startswith("https://ror.org/") else s
            if len(b) != 9 or b[0] != "0" or not u.digits(b[7:]):
                return False
            return all(c in "0123456789abcdefghjkmnpqrstvwxyz" for c in b[:7])

        ok_rt = ("Dataset", "Software", "Text", "Collection", "Model", "Workflow", "Preprint")
        d_ok = False
        oo = ob = ro = rb = 0
        got = set()
        for tg, am, buf in nds:
            val = "".join(buf).strip()
            if tg == "id" and am.get("type") == "DOI":
                sl = val.find("/")
                if val.startswith("10.") and sl >= 7 and u.digits(val[3:sl]) and sl + 1 < len(val):
                    d_ok = True
                    got.add("id")
            elif tg == "creator" and val:
                got.add("creator")
                if "orcid" in am:
                    if chk_orcid(am["orcid"]):
                        oo += 1
                    else:
                        ob += 1
                if "ror" in am:
                    if chk_ror(am["ror"]):
                        ro += 1
                    else:
                        rb += 1
            elif tg == "title" and val:
                got.add("title")
            elif tg == "publisher" and val:
                got.add("publisher")
            elif tg == "year" and u.digits(val) and 1450 <= int(val) <= 2100:
                got.add("year")
            elif tg == "rtype" and val in ok_rt:
                got.add("rtype")
        mr = 6 - len(got)
        return {
            "task_id": tid,
            "status": "valid",
            "doi_ok": d_ok,
            "orcid_ok": oo,
            "orcid_bad": ob,
            "ror_ok": ro,
            "ror_bad": rb,
            "missing_required": mr,
            "schema45_pass": d_ok and ob == 0 and rb == 0 and mr == 0,
        }

    def fn_check_dewey_sort(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["calls"], 1, 100000)
        ord_n = u.int_in(d["in_order"], 0, 100000)
        bad_n = u.int_in(d["bad_ddc"], 0, 100000)
        if any(v is None for v in (tot, ord_n, bad_n)) or ord_n + bad_n > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - (ord_n + bad_n)
        bps = rhe(ord_n * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "misplaced_calls": rem,
            "in_order_bps": bps,
            "shelf_sorted": (rem == 0) and (bad_n == 0),
        }

    def fn_check_microfilm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["issues"], 1, 100000)
        mis = u.int_in(d["gap_iss"], 0, 100000)
        bad = u.int_in(d["bad_paths"], 0, 100000)
        if any(v is None for v in (tot, mis, bad)) or mis + bad > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        ok_i = tot - (mis + bad)
        bps = rhe(ok_i * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "complete_issues": ok_i,
            "complete_bps": bps,
            "reel_intact": (mis == 0) and (bad == 0),
        }

    def fn_check_dita_map(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        xml = u.str_id(d["ditamap_xml"], 210)
        inv = u.str_id(d["known_files"], 180)
        if xml is None or inv is None or not xml.startswith("<"):
            return u.inv(tid, "bad_input")
        files = {s.strip() for s in inv.split("|") if s.strip()}
        if not files:
            return u.inv(tid, "bad_input")
        stk = []
        els = []
        p, lim = 0, len(xml)
        while p < lim:
            if xml[p] == "<":
                q = xml.find(">", p + 1)
                if q == -1:
                    return u.inv(tid, "bad_input")
                ins = xml[p + 1:q].strip()
                if not ins:
                    return u.inv(tid, "bad_input")
                if ins[0] == "/":
                    nm = ins[1:].strip()
                    if not stk or stk[-1] != nm:
                        return u.inv(tid, "bad_input")
                    stk.pop()
                else:
                    cl = ins.endswith("/")
                    if cl:
                        ins = ins[:-1].strip()
                    toks = ins.split()
                    am = {}
                    for tk in toks[1:]:
                        eq = tk.find("=")
                        if eq > 0:
                            am[tk[:eq]] = tk[eq + 1:].strip("'")
                    els.append((toks[0], am))
                    if not cl:
                        stk.append(toks[0])
                p = q + 1
            else:
                nx = xml.find("<", p)
                p = lim if nx == -1 else nx
        if stk or not els or els[0][0] != "map":
            return u.inv(tid, "bad_input")
        rc = br = bc = dp = 0
        seen = set()
        for tg, am in els:
            if tg in ("topicref", "keydef", "mapref"):
                if "href" in am:
                    rc += 1
                    h = am["href"]
                    if h in seen:
                        dp += 1
                    seen.add(h)
                    if am.get("scope") != "external" and (".." in h or h not in files):
                        br += 1
                if "conref" in am:
                    rc += 1
                    c = am["conref"]
                    hp = c.find("#")
                    if ".." in c or hp <= 0 or "/" not in c[hp + 1:] or c not in files:
                        bc += 1
        if rc == 0:
            return u.inv(tid, "bad_input")
        good = rc - br - bc
        if good < 0:
            good = 0
        return {
            "task_id": tid,
            "status": "valid",
            "ref_count": rc,
            "broken_refs": br,
            "bad_conrefs": bc,
            "dup_refs": dp,
            "resolved_bps": rhe(good * 10000, rc),
            "ditamap_valid": br == 0 and bc == 0 and dp == 0,
        }

    CHECK_FNS = {
        "std-cutter-sanborn-table-calc": fn_check_cutter_tbl,
        "std-datacite-schema45-xml-lint": fn_check_datacite_v,
        "std-dewey-ddc-callnumber-sort": fn_check_dewey_sort,
        "std-digital-microfilm-reel-index": fn_check_microfilm,
        "std-dita-ditamap-ref-audit": fn_check_dita_map,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Crossref Works JSON API payload to clean LaTeX-escaped BibTeX": "bibtex-from-crossref",
  "ISO 2709 MARC21 binary/MRK leader, directory & subfield validator": "marc21-bib-record",
  "Compile and maintain records relating to circulation, materials, and equipment": "onet-1702-compile-maintain-records-relating-circulation",
  "Verify bibliographical data for materials, including author, title, publisher, publication date, and edition": "onet-1705-verify-bibliographical-data-author-title",
  "Send out notices about lost or overdue books": "onet-1707-send-out-notices-about-lost",
  "Design posters and special displays to promote use of library facilities or specific reading programs at libraries": "onet-1717-design-posters-special-displays-promote",
  "Compile bibliographies and prepare abstracts on subjects of interest to particular organizations or groups": "onet-1718-compile-bibliographies-prepare-abstracts-subjects",
  "Compile data and create statistical reports on library usage": "onet-18518-compile-data-create-statistical-reports",
  "Review and evaluate materials": "onet-22409-review-evaluate-book-reviews-catalogs",
  "Develop, maintain, and troubleshoot information access aids": "onet-22425-develop-maintain-troubleshoot-access-aids",
  "CSL-JSON bibliography formatted cleanly to APA 7, MLA 9 or Chicago": "std-apa7-mla9-chicago-norm",
  "codemeta.json v3.0 software citation JSON-LD validator & CFF sync": "std-codemeta-jsonld-sync",
  "Embedded HTML COinS (<span class='Z3988'>) metadata to CSL-JSON": "std-coins-html-span-extract",
  "COUNTER Release 5 (TR_J1/TR_B1) usage reports reconciled to totals": "std-counter-r5-usage-rollup",
  "Citation Style Language (CSL 1.0.2) .csl XML schema & term audit": "std-csl-style-xml-validate",
  "Author filing strings converted to LC Cutter & Cutter-Sanborn codes": "std-cutter-sanborn-table-calc",
  "DataCite Metadata Schema 4.5 XML validator (DOI, ORCID & ROR)": "std-datacite-schema45-xml-lint",
  "Dewey Decimal (DDC) call numbers parsed & sorted in shelf order": "std-dewey-ddc-callnumber-sort",
  "Digitized newspaper reel catalog audited for issue date gaps & paths": "std-digital-microfilm-reel-index",
  "OASIS DITA .ditamap topicref & conref link-integrity XML validator": "std-dita-ditamap-ref-audit"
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
