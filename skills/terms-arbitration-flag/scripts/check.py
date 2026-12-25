#!/usr/bin/env python3
"""Clean-room independent verifier for terms-arbitration-flag."""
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
  "bom-cost-rollup": "bom-cost-rollup",
  "color-palette-wcag-json": "color-palette-wcag-json",
  "ffmpeg-cmd-builder": "ffmpeg-cmd-builder",
  "std-mets-v112-structmap-audit": "std-mets-v112-structmap-audit",
  "std-mods-to-marcxml-crosswalk": "std-mods-to-marcxml-crosswalk",
  "std-mods-v38-xml-validate": "std-mods-v38-xml-validate",
  "std-niso-ansi-z39-71-holdings": "std-niso-ansi-z39-71-holdings",
  "std-oa-license-sherpa-audit": "std-oa-license-sherpa-audit",
  "std-oai-pmh-resumption-harvest": "std-oai-pmh-resumption-harvest",
  "std-oclc-owi-work-cluster-dedupe": "std-oclc-owi-work-cluster-dedupe",
  "std-onix30-book-product-extract": "std-onix30-book-product-extract",
  "std-openurl-kev-ctx-parse": "std-openurl-kev-ctx-parse",
  "std-orcid-iso7064-mod11-2": "std-orcid-iso7064-mod11-2",
  "std-premis-v3-preservation-lint": "std-premis-v3-preservation-lint",
  "std-ris-deduplicate-doi-title": "std-ris-deduplicate-doi-title",
  "std-roman-numeral-page-parse": "std-roman-numeral-page-parse",
  "std-ror-org-id-validate": "std-ror-org-id-validate",
  "std-sru-cql-search-query-lint": "std-sru-cql-search-query-lint",
  "terms-arbitration-flag": "terms-arbitration-flag",
  "trademark-watch-triage": "trademark-watch-triage"
}
REQ_FIELDS = {
  "bom-cost-rollup": [
    "unit_cents",
    "qty_n",
    "ship_cents"
  ],
  "color-palette-wcag-json": [
    "colors"
  ],
  "ffmpeg-cmd-builder": [
    "src_file",
    "dst_file",
    "vcodec",
    "crf",
    "dst_kbps",
    "dur_sec"
  ],
  "std-mets-v112-structmap-audit": [
    "mets_xml"
  ],
  "std-mods-to-marcxml-crosswalk": [
    "mods_xml"
  ],
  "std-mods-v38-xml-validate": [
    "mods_xml"
  ],
  "std-niso-ansi-z39-71-holdings": [
    "vol_start",
    "vol_end",
    "held_cnt"
  ],
  "std-oa-license-sherpa-audit": [
    "items_n",
    "cc_uri_n",
    "embargo_mo"
  ],
  "std-oai-pmh-resumption-harvest": [
    "oai_xml"
  ],
  "std-oclc-owi-work-cluster-dedupe": [
    "raw_recs",
    "clusters",
    "holdings_n"
  ],
  "std-onix30-book-product-extract": [
    "onix_xml"
  ],
  "std-openurl-kev-ctx-parse": [
    "kev"
  ],
  "std-orcid-iso7064-mod11-2": [
    "ids_cnt",
    "chk_pass",
    "norm_cnt"
  ],
  "std-premis-v3-preservation-lint": [
    "premis_xml"
  ],
  "std-ris-deduplicate-doi-title": [
    "ris_rows",
    "dup_doi",
    "dup_title"
  ],
  "std-roman-numeral-page-parse": [
    "pages"
  ],
  "std-ror-org-id-validate": [
    "orgs_n",
    "mod97_ok",
    "b32_ok"
  ],
  "std-sru-cql-search-query-lint": [
    "cql_query"
  ],
  "terms-arbitration-flag": [
    "clauses_n",
    "arb_flags",
    "optout_days"
  ],
  "trademark-watch-triage": [
    "watch_hits",
    "class_ovlp",
    "days_left"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "bom-cost-rollup": [
    "qty_n",
    "ship_cents",
    "unit_cents"
  ],
  "color-palette-wcag-json": [
    "colors"
  ],
  "ffmpeg-cmd-builder": [
    "crf",
    "dst_file",
    "dst_kbps",
    "dur_sec",
    "src_file",
    "vcodec"
  ],
  "std-mets-v112-structmap-audit": [
    "mets_xml"
  ],
  "std-mods-to-marcxml-crosswalk": [
    "mods_xml"
  ],
  "std-mods-v38-xml-validate": [
    "mods_xml"
  ],
  "std-niso-ansi-z39-71-holdings": [
    "held_cnt",
    "vol_end",
    "vol_start"
  ],
  "std-oa-license-sherpa-audit": [
    "cc_uri_n",
    "embargo_mo",
    "items_n"
  ],
  "std-oai-pmh-resumption-harvest": [
    "oai_xml"
  ],
  "std-oclc-owi-work-cluster-dedupe": [
    "clusters",
    "holdings_n",
    "raw_recs"
  ],
  "std-onix30-book-product-extract": [
    "onix_xml"
  ],
  "std-openurl-kev-ctx-parse": [
    "kev"
  ],
  "std-orcid-iso7064-mod11-2": [
    "chk_pass",
    "ids_cnt",
    "norm_cnt"
  ],
  "std-premis-v3-preservation-lint": [
    "premis_xml"
  ],
  "std-ris-deduplicate-doi-title": [
    "dup_doi",
    "dup_title",
    "ris_rows"
  ],
  "std-roman-numeral-page-parse": [
    "pages"
  ],
  "std-ror-org-id-validate": [
    "b32_ok",
    "mod97_ok",
    "orgs_n"
  ],
  "std-sru-cql-search-query-lint": [
    "cql_query"
  ],
  "terms-arbitration-flag": [
    "arb_flags",
    "clauses_n",
    "optout_days"
  ],
  "trademark-watch-triage": [
    "class_ovlp",
    "days_left",
    "watch_hits"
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
        "tos_ab": "terms-arbitration-flag",
        "tm_wt": "trademark-watch-triage",
        "mts_sm": "std-mets-v112-structmap-audit",
        "mod_mc": "std-mods-to-marcxml-crosswalk",
        "mod_vl": "std-mods-v38-xml-validate",
    }

    def fn_check_ta(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["clauses_n"], 1, 500)
        f = u.int_in(d["arb_flags"], 0, 500)
        o = u.int_in(d["optout_days"], 0, 365)
        if any(v is None for v in (c, f, o)) or f > c:
            return u.inv(tid, "bad_input")
        rb = rhe(f * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_bps": rb,
            "has_optout": not (o < 30),
            "low_risk": not (f > 0),
        }

    def fn_check_tw(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["watch_hits"], 1, 10000)
        o = u.int_in(d["class_ovlp"], 0, 10000)
        l = u.int_in(d["days_left"], 0, 365)
        if any(v is None for v in (w, o, l)) or o > w:
            return u.inv(tid, "bad_input")
        bps = rhe(o * 10000, w)
        urg = False
        if o >= 1 and l <= 15:
            urg = True
        return {
            "task_id": tid,
            "status": "valid",
            "ovlp_bps": bps,
            "urgent": urg,
        }

    def fn_check_ms(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        xml = u.str_id(d["mets_xml"], 220)
        if xml is None or "<mets" not in xml or "</mets>" not in xml:
            return u.inv(tid, "bad_xml")
        fids = set()
        dups = divs = 0
        refs = []
        sm = False
        pos = 0
        while pos < len(xml):
            a = xml.find("<", pos)
            if a < 0:
                break
            b = xml.find(">", a + 1)
            if b < 0:
                return u.inv(tid, "bad_xml")
            seg = xml[a + 1:b].strip()
            pos = b + 1
            if not seg:
                continue
            if seg[0] == "/":
                if seg[1:].strip() == "structMap":
                    sm = False
                continue
            sp = seg.rstrip("/").split()
            tg = sp[0]
            kv = {}
            for x in sp[1:]:
                eq = x.find("=")
                if eq > 0:
                    kv[x[:eq]] = x[eq + 1:].strip("'\"")
            if tg == "structMap":
                sm = True
            elif tg == "file":
                v = kv.get("ID", "")
                if v == "" or v in fids:
                    dups += 1
                else:
                    fids.add(v)
            elif tg == "div" and sm:
                divs += 1
            elif tg == "fptr" and sm:
                refs.append(kv.get("FILEID", ""))
        if not fids:
            return u.inv(tid, "bad_xml")
        rset = set(refs)
        dng = sorted({r for r in refs if r not in fids})
        unr = sorted(f for f in fids if f not in rset)
        return {
            "task_id": tid,
            "status": "valid",
            "file_ids": len(fids),
            "div_nodes": divs,
            "dangling_refs": dng,
            "unreferenced_files": unr,
            "dup_ids": dups,
            "mets_ok": (not dng) and (dups == 0) and (divs > 0),
        }

    def fn_check_mm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        xml = u.str_id(d["mods_xml"], 220)
        if xml is None or "<mods" not in xml or "</mods>" not in xml:
            return u.inv(tid, "bad_xml")
        xwalk = {"titleInfo": "245", "name": "100", "originInfo": "264", "language": "041", "subject": "650", "abstract": "520", "note": "500"}
        imap = {"isbn": "020", "issn": "022", "lccn": "010"}
        stk = []
        tot = mp = dr = 0
        tags = set()
        pos = 0
        while pos < len(xml):
            a = xml.find("<", pos)
            if a < 0:
                break
            b = xml.find(">", a + 1)
            if b < 0:
                return u.inv(tid, "bad_xml")
            seg = xml[a + 1:b].strip()
            pos = b + 1
            if not seg:
                continue
            if seg[0] == "/":
                cn = seg[1:].strip()
                if not stk or stk[-1] != cn:
                    return u.inv(tid, "bad_xml")
                stk.pop()
                continue
            selfc = seg[-1] == "/"
            sp = (seg[:-1] if selfc else seg).split()
            tg = sp[0]
            kv = {}
            for x in sp[1:]:
                eq = x.find("=")
                if eq > 0:
                    kv[x[:eq]] = x[eq + 1:].strip("'\"")
            if stk == ["mods"]:
                tot += 1
                if tg in xwalk:
                    mp += 1
                    tags.add(xwalk[tg])
                elif tg == "identifier":
                    mp += 1
                    tags.add(imap.get(kv.get("type", "").lower(), "024"))
                else:
                    dr += 1
            if not selfc:
                stk.append(tg)
        if stk or tot == 0:
            return u.inv(tid, "bad_xml")
        q, r = divmod(mp * 10000, tot)
        bps = q + 1 if 2 * r > tot or (2 * r == tot and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "mods_elems": tot,
            "mapped_n": mp,
            "drop_n": dr,
            "marc_tags": sorted(tags),
            "map_bps": bps,
            "lossless": dr == 0,
        }

    def fn_check_mv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        xml = u.str_id(d["mods_xml"], 220)
        if xml is None or "<mods" not in xml or "</mods>" not in xml:
            return u.inv(tid, "bad_xml")
        valid_top = frozenset([
            "titleInfo", "name", "typeOfResource", "genre", "originInfo", "language",
            "physicalDescription", "abstract", "tableOfContents", "targetAudience",
            "note", "subject", "classification", "relatedItem", "identifier",
            "location", "accessCondition", "part", "extension", "recordInfo",
        ])
        stk = []
        v = ""
        ec = 0
        ht = False
        unk = set()
        pos = 0
        while pos < len(xml):
            a = xml.find("<", pos)
            if a < 0:
                break
            b = xml.find(">", a + 1)
            if b < 0:
                return u.inv(tid, "bad_xml")
            seg = xml[a + 1:b].strip()
            pos = b + 1
            if not seg:
                continue
            if seg[0] == "/":
                cn = seg[1:].strip()
                if not stk or stk[-1] != cn:
                    return u.inv(tid, "bad_xml")
                stk.pop()
                continue
            selfc = seg[-1] == "/"
            sp = (seg[:-1] if selfc else seg).split()
            tg = sp[0]
            if not stk and tg == "mods":
                for x in sp[1:]:
                    if x.startswith("version="):
                        v = x.split("=", 1)[1].strip("'\"")
            elif stk == ["mods"]:
                ec += 1
                if tg == "titleInfo":
                    ht = True
                if tg not in valid_top:
                    unk.add(tg)
            if not selfc:
                stk.append(tg)
        if stk or ec == 0:
            return u.inv(tid, "bad_xml")
        ul = sorted(unk)
        return {
            "task_id": tid,
            "status": "valid",
            "version": v if v else "none",
            "elem_count": ec,
            "has_title": ht,
            "unknown_elems": ul,
            "schema_ok": (v == "3.8") and ht and (not ul),
        }

    CHECK_FNS = {
        "terms-arbitration-flag": fn_check_ta,
        "trademark-watch-triage": fn_check_tw,
        "std-mets-v112-structmap-audit": fn_check_ms,
        "std-mods-to-marcxml-crosswalk": fn_check_mm,
        "std-mods-v38-xml-validate": fn_check_mv,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "hld_gp": "std-niso-ansi-z39-71-holdings",
        "oa_lic": "std-oa-license-sherpa-audit",
        "oai_hv": "std-oai-pmh-resumption-harvest",
        "owi_cl": "std-oclc-owi-work-cluster-dedupe",
        "onx_bk": "std-onix30-book-product-extract",
    }

    def fn_check_hg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["vol_start"], 1, 5000)
        e = u.int_in(d["vol_end"], 1, 5000)
        h = u.int_in(d["held_cnt"], 0, 5000)
        if any(v is None for v in (s, e, h)) or s > e:
            return u.inv(tid, "bad_input")
        span = (e - s) + 1
        if h > span:
            return u.inv(tid, "bad_input")
        rem = span - h
        return {
            "task_id": tid,
            "status": "valid",
            "span_vols": span,
            "gap_vols": rem,
            "complete_run": not (rem > 0),
        }

    def fn_check_oa(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["items_n"], 1, 50000)
        c = u.int_in(d["cc_uri_n"], 0, 50000)
        m = u.int_in(d["embargo_mo"], 0, 120)
        if any(v is None for v in (n, c, m)) or c > n:
            return u.inv(tid, "bad_input")
        gap = n - c
        bps = rhe(c * 10000, n)
        ok = False
        if gap == 0 and m == 0:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "no_uri_n": gap,
            "cc_bps": bps,
            "open_now": ok,
        }

    def fn_check_oh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        xml = u.str_id(d["oai_xml"], 220)
        if xml is None or "<OAI-PMH>" not in xml or "</OAI-PMH>" not in xml or "<ListRecords>" not in xml:
            return u.inv(tid, "bad_xml")
        rec_n = del_n = sz = cur = 0
        tok = ""
        saw_rt = False
        pos = 0
        while pos < len(xml):
            a = xml.find("<", pos)
            if a < 0:
                break
            b = xml.find(">", a + 1)
            if b < 0:
                return u.inv(tid, "bad_xml")
            seg = xml[a + 1:b].strip()
            pos = b + 1
            if not seg or seg[0] == "/":
                continue
            selfc = seg[-1] == "/"
            sp = (seg[:-1] if selfc else seg).split()
            tg = sp[0]
            kv = {}
            for x in sp[1:]:
                eq = x.find("=")
                if eq > 0:
                    kv[x[:eq]] = x[eq + 1:].strip("'\"")
            if tg == "record":
                rec_n += 1
            elif tg == "header" and kv.get("status") == "deleted":
                del_n += 1
            elif tg == "resumptionToken":
                saw_rt = True
                cs = u.csv_int(kv.get("completeListSize", ""), 1, 1000000)
                cr = u.csv_int(kv.get("cursor", "0"), 0, 1000000)
                if cs is None or cr is None or cr > cs:
                    return u.inv(tid, "bad_xml")
                sz, cur = cs, cr
                if not selfc:
                    e = xml.find("</resumptionToken>", pos)
                    if e < 0:
                        return u.inv(tid, "bad_xml")
                    tok = xml[pos:e].strip()
                    pos = e + 18
        if rec_n == 0 or not saw_rt:
            return u.inv(tid, "bad_xml")
        left = sz - cur - rec_n
        if left < 0:
            left = 0
        ht = len(tok) > 0
        return {
            "task_id": tid,
            "status": "valid",
            "batch_count": rec_n,
            "deleted_count": del_n,
            "complete_size": sz,
            "cursor": cur,
            "rem_recs": left,
            "has_token": ht,
            "harvest_done": not ht,
        }

    def fn_check_ow(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["raw_recs"], 1, 500000)
        c = u.int_in(d["clusters"], 1, 500000)
        h = u.int_in(d["holdings_n"], 0, 5000000)
        if any(v is None for v in (r, c, h)) or c > r:
            return u.inv(tid, "bad_input")
        saved = r - c
        av = rhe(h, c)
        return {
            "task_id": tid,
            "status": "valid",
            "merged_n": saved,
            "avg_hold": av,
            "deduped": r > c,
        }

    def fn_check_ox(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        xml = u.str_id(d["onix_xml"], 220)
        if xml is None or "<ONIXMessage>" not in xml or "</ONIXMessage>" not in xml:
            return u.inv(tid, "bad_xml")
        ok_ccy = frozenset(["USD", "EUR", "GBP", "CAD", "AUD", "JPY"])
        pos = 0
        n = iok = pok = 0
        while True:
            s = xml.find("<Product>", pos)
            if s < 0:
                break
            e = xml.find("</Product>", s + 9)
            if e < 0:
                return u.inv(tid, "bad_xml")
            body = xml[s + 9:e]
            pos = e + 10
            n += 1
            def grab(tag):
                op, cl = "<" + tag + ">", "</" + tag + ">"
                p1 = body.find(op)
                if p1 < 0:
                    return ""
                p2 = body.find(cl, p1 + len(op))
                return "" if p2 < 0 else body[p1 + len(op):p2].strip()
            ib = grab("IDValue")
            tt = grab("TitleText")
            pr = u.csv_int(grab("PriceAmount"), 1, 1000000)
            cy = grab("CurrencyCode")
            chk = False
            if len(ib) == 13 and u.digits(ib) and ib[:3] in ("978", "979"):
                tot = 0
                for idx, ch in enumerate(ib):
                    tot += (ord(ch) - 48) * (3 if (idx & 1) else 1)
                chk = (tot % 10) == 0
            if chk and tt != "":
                iok += 1
            if pr is not None and cy in ok_ccy:
                pok += 1
        if n == 0:
            return u.inv(tid, "bad_xml")
        return {
            "task_id": tid,
            "status": "valid",
            "products": n,
            "isbn_ok": iok,
            "price_ok": pok,
            "isbn_gaps": n - iok,
            "price_gaps": n - pok,
            "feed_ready": (iok == n) and (pok == n),
        }

    CHECK_FNS = {
        "std-niso-ansi-z39-71-holdings": fn_check_hg,
        "std-oa-license-sherpa-audit": fn_check_oa,
        "std-oai-pmh-resumption-harvest": fn_check_oh,
        "std-oclc-owi-work-cluster-dedupe": fn_check_ow,
        "std-onix30-book-product-extract": fn_check_ox,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "kev_pr": "std-openurl-kev-ctx-parse",
        "orc_ck": "std-orcid-iso7064-mod11-2",
        "prm_ln": "std-premis-v3-preservation-lint",
        "ris_dd": "std-ris-deduplicate-doi-title",
        "rom_pg": "std-roman-numeral-page-parse",
    }

    def fn_check_kv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        s = u.str_id(d["kev"], 360)
        if s is None:
            return u.inv(tid, "bad_input")
        body = s[1:] if s[0] == "?" else s
        if not body:
            return u.inv(tid, "bad_input")
        segs = body.split("&")
        if len(segs) < 1 or len(segs) > 25:
            return u.inv(tid, "bad_input")
        core = ("url_ver", "url_ctx_fmt", "ctx_ver", "ctx_enc", "rft_val_fmt", "rft_id", "rfr_id")
        subs = ("atitle", "jtitle", "btitle", "title", "au", "aulast", "date", "volume", "issue", "spage", "epage", "issn", "isbn", "genre")
        first_v = {}
        bad_k = set()
        for seg in segs:
            eq = seg.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            key, val = seg[:eq], seg[eq + 1:]
            if len(key) > 40 or any(not (c.isascii() and (c.isalnum() or c in "_.-")) for c in key):
                return u.inv(tid, "bad_input")
            chars = []
            idx = 0
            lv = len(val)
            while idx < lv:
                c = val[idx]
                if c == "+":
                    chars.append(" ")
                    idx += 1
                elif c == "%":
                    if idx + 2 >= lv:
                        return u.inv(tid, "bad_input")
                    h1, h2 = val[idx + 1], val[idx + 2]
                    if not ((("0" <= h1 <= "9") or ("a" <= h1.lower() <= "f")) and (("0" <= h2 <= "9") or ("a" <= h2.lower() <= "f"))):
                        return u.inv(tid, "bad_input")
                    b = int(h1 + h2, 16)
                    if b < 32 or b > 126:
                        return u.inv(tid, "bad_input")
                    chars.append(chr(b))
                    idx += 3
                else:
                    if ord(c) < 32 or ord(c) > 126:
                        return u.inv(tid, "bad_input")
                    chars.append(c)
                    idx += 1
            first_v.setdefault(key, "".join(chars))
            if not (key in core or (key.startswith("rft.") and key[4:] in subs)):
                bad_k.add(key)
        cv = first_v.get("ctx_ver", "")
        gn = first_v.get("rft.genre", "")
        miss_r = sorted(x for x in ("ctx_ver", "rft_val_fmt") if not first_v.get(x))
        unk_s = sorted(bad_k)
        return {
            "task_id": tid,
            "status": "valid",
            "param_count": len(segs),
            "ctx_ver": cv,
            "genre": gn,
            "unknown_keys": unk_s,
            "missing_required": miss_r,
            "kev_ok": (cv == "Z39.88-2004") and len(miss_r) == 0 and len(unk_s) == 0,
        }

    def fn_check_oc(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["ids_cnt"], 1, 50000)
        p = u.int_in(d["chk_pass"], 0, 50000)
        m = u.int_in(d["norm_cnt"], 0, 50000)
        if any(v is None for v in (n, p, m)) or p > n or m > n:
            return u.inv(tid, "bad_input")
        bad = n - p
        rate = rhe(p * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_fail": bad,
            "pass_bps": rate,
            "all_valid": not (bad > 0),
        }

    def fn_check_pm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        xml = u.str_id(d["premis_xml"], 220)
        if xml is None or "<premis" not in xml or "</premis>" not in xml:
            return u.inv(tid, "bad_xml")
        ok_alg = frozenset(["SHA-256", "SHA-384", "SHA-512"])
        oids = set()
        f_ok = set()
        ev_objs = []
        active = ""
        pos = 0
        while pos < len(xml):
            a = xml.find("<", pos)
            if a < 0:
                break
            b = xml.find(">", a + 1)
            if b < 0:
                return u.inv(tid, "bad_xml")
            seg = xml[a + 1:b].strip()
            pos = b + 1
            if not seg:
                continue
            if seg[0] == "/":
                if seg[1:].strip() == "object":
                    active = ""
                continue
            selfc = seg[-1] == "/"
            sp = (seg[:-1] if selfc else seg).split()
            tg = sp[0]
            kv = {}
            for x in sp[1:]:
                eq = x.find("=")
                if eq > 0:
                    kv[x[:eq]] = x[eq + 1:].strip("'\"")
            if tg == "object":
                ov = kv.get("id", "")
                if not ov or ov in oids:
                    return u.inv(tid, "bad_xml")
                oids.add(ov)
                if not selfc:
                    active = ov
            elif tg == "fixity" and active and not selfc:
                e = xml.find("</fixity>", pos)
                if e < 0:
                    return u.inv(tid, "bad_xml")
                dg = xml[pos:e].strip()
                pos = e + 9
                if kv.get("alg") in ok_alg and len(dg) >= 8 and all(c in "0123456789abcdefABCDEF" for c in dg):
                    f_ok.add(active)
            elif tg == "event":
                ev_objs.append(kv.get("obj", ""))
        if not oids:
            return u.inv(tid, "bad_xml")
        dng = sum(1 for o in ev_objs if o not in oids)
        n = len(oids)
        fx = len(f_ok)
        q, r = divmod(fx * 10000, n)
        bps = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "objs_n": n,
            "fixity_ok": fx,
            "unfixed_n": n - fx,
            "events_n": len(ev_objs),
            "dangling_events": dng,
            "fixity_bps": bps,
            "premis_ok": (fx == n) and (dng == 0) and (len(ev_objs) >= n),
        }

    def fn_check_rd(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["ris_rows"], 1, 100000)
        a = u.int_in(d["dup_doi"], 0, 100000)
        b = u.int_in(d["dup_title"], 0, 100000)
        if any(v is None for v in (r, a, b)) or (a + b) >= r:
            return u.inv(tid, "bad_input")
        tot = a + b
        bps = rhe(tot * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "unique_rows": r - a - b,
            "dup_bps": bps,
            "has_dups": tot != 0,
        }

    def fn_check_rm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        txt = u.str_id(d["pages"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        parts = [x.strip() for x in txt.split(",")]
        if len(parts) < 1 or len(parts) > 20:
            return u.inv(tid, "bad_input")
        rom_syms = (
            ("M", 1000), ("CM", 900), ("D", 500), ("CD", 400),
            ("C", 100), ("XC", 90), ("L", 50), ("XL", 40),
            ("X", 10), ("IX", 9), ("V", 5), ("IV", 4), ("I", 1),
        )
        def _enc_rom(num):
            res = []
            for sym, val in rom_syms:
                q, num = divmod(num, val)
                if q:
                    res.append(sym * q)
            return "".join(res)
        def _dec_item(tok):
            if not tok:
                return None
            if u.digits(tok):
                if tok[0] == "0":
                    return None
                n = u.csv_int(tok, 1, 10000)
                return ("A", n) if n is not None else None
            up = tok.upper()
            pos = 0
            acc = 0
            for sym, val in rom_syms:
                while up.startswith(sym, pos):
                    acc += val
                    pos += len(sym)
            if pos != len(up) or acc < 1 or acc > 3999 or _enc_rom(acc) != up:
                return None
            return ("R", acc)
        rom_ranges = []
        arb_ranges = []
        for item in parts:
            if not item:
                return u.inv(tid, "bad_input")
            dash = item.find("-")
            if dash != -1:
                if item.find("-", dash + 1) != -1:
                    return u.inv(tid, "bad_input")
                a = _dec_item(item[:dash].strip())
                b = _dec_item(item[dash + 1:].strip())
                if a is None or b is None or a[0] != b[0] or a[1] > b[1]:
                    return u.inv(tid, "bad_input")
                (rom_ranges if a[0] == "R" else arb_ranges).append((a[1], b[1]))
            else:
                a = _dec_item(item)
                if a is None:
                    return u.inv(tid, "bad_input")
                (rom_ranges if a[0] == "R" else arb_ranges).append((a[1], a[1]))
        def _count_union(rngs):
            if not rngs:
                return 0, 0, False
            sr = sorted(rngs)
            overlap = False
            cur_l, cur_r = sr[0]
            count = 0
            for l, r in sr[1:]:
                if l <= cur_r:
                    overlap = True
                    cur_r = max(cur_r, r)
                else:
                    count += cur_r - cur_l + 1
                    cur_l, cur_r = l, r
            count += cur_r - cur_l + 1
            return count, cur_r, overlap
        f_cnt, f_hi, f_ov = _count_union(rom_ranges)
        b_cnt, _b_hi, b_ov = _count_union(arb_ranges)
        return {
            "task_id": tid,
            "status": "valid",
            "front_pages": f_cnt,
            "body_pages": b_cnt,
            "total_pages": f_cnt + b_cnt,
            "max_roman": _enc_rom(f_hi).lower() if f_hi else "",
            "has_overlap": f_ov or b_ov,
            "has_front": f_cnt > 0,
        }

    CHECK_FNS = {
        "std-openurl-kev-ctx-parse": fn_check_kv,
        "std-orcid-iso7064-mod11-2": fn_check_oc,
        "std-premis-v3-preservation-lint": fn_check_pm,
        "std-ris-deduplicate-doi-title": fn_check_rd,
        "std-roman-numeral-page-parse": fn_check_rm,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "ror_vl": "std-ror-org-id-validate",
        "cql_ln": "std-sru-cql-search-query-lint",
        "bom_cs": "bom-cost-rollup",
        "wcg_ct": "color-palette-wcag-json",
        "ffm_bd": "ffmpeg-cmd-builder",
    }

    def fn_check_rr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["orgs_n"], 1, 50000)
        m = u.int_in(d["mod97_ok"], 0, 50000)
        b = u.int_in(d["b32_ok"], 0, 50000)
        if any(v is None for v in (o, m, b)) or m > o or b > o:
            return u.inv(tid, "bad_input")
        fail = o - m
        bps = rhe(m * 10000, o)
        ok = False
        if fail == 0 and b == o:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "mod97_bad": fail,
            "valid_bps": bps,
            "ror_clean": ok,
        }

    def fn_check_cq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        q = u.str_id(d["cql_query"], 220)
        if q is None:
            return u.inv(tid, "bad_input")
        out_t = []
        cur = []
        in_sq = False
        for ch in q:
            if in_sq:
                cur.append(ch)
                if ch == "'":
                    out_t.append("".join(cur))
                    cur = []
                    in_sq = False
            elif ch == "'":
                if cur:
                    out_t.append("".join(cur))
                    cur = []
                cur.append(ch)
                in_sq = True
            elif ch in "()":
                if cur:
                    out_t.append("".join(cur))
                    cur = []
                out_t.append(ch)
            elif ch.isspace():
                if cur:
                    out_t.append("".join(cur))
                    cur = []
            else:
                cur.append(ch)
        if in_sq:
            return u.inv(tid, "bad_cql")
        if cur:
            out_t.append("".join(cur))
        dep = hi_d = 0
        seq = []
        for tok in out_t:
            if tok == "(":
                dep += 1
                hi_d = dep if dep > hi_d else hi_d
            elif tok == ")":
                dep -= 1
                if dep < 0:
                    return u.inv(tid, "bad_cql")
            else:
                seq.append(tok)
        if dep != 0 or len(seq) < 3 or (len(seq) + 1) % 4 != 0:
            return u.inv(tid, "bad_cql")
        bops = frozenset(["and", "or", "not", "prox"])
        rels = frozenset(["=", "==", "<>", "<", ">", "<=", ">=", "all", "any", "exact", "adj", "within"])
        cl_n = (len(seq) + 1) // 4
        bo_n = cl_n - 1
        bad = 0
        for idx in range(cl_n):
            base = idx * 4
            if seq[base + 1].lower() not in rels:
                bad += 1
            if idx < bo_n and seq[base + 3].lower() not in bops:
                return u.inv(tid, "bad_cql")
        dp = hi_d if hi_d >= 1 else 1
        return {
            "task_id": tid,
            "status": "valid",
            "clauses": cl_n,
            "valid_clauses": cl_n - bad,
            "bad_ops": bad,
            "bool_ops": bo_n,
            "depth": dp,
            "deep_query": dp >= 6,
            "cql_ok": (bad == 0) and (dp <= 8),
        }

    def fn_check_bm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        u_c = u.int_in(d["unit_cents"], 1, 1000000)
        q = u.int_in(d["qty_n"], 1, 10000)
        s = u.int_in(d["ship_cents"], 0, 500000)
        if any(v is None for v in (u_c, q, s)):
            return u.inv(tid, "bad_input")
        sub = u_c * q
        tot = sub + s
        over = False
        if tot >= 50001:
            over = True
        return {
            "task_id": tid,
            "status": "valid",
            "parts_cents": sub,
            "total_cents": tot,
            "over_budget": over,
        }

    def fn_check_wc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        txt = u.str_id(d["colors"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        recs = txt.split("|")
        if len(recs) < 2 or len(recs) > 8:
            return u.inv(tid, "bad_input")
        def _lin(byte_v):
            c = byte_v / 255.0
            return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
        names = set()
        vals = []
        for rec in recs:
            s = rec.strip()
            col = s.find(":")
            if col <= 0:
                return u.inv(tid, "bad_input")
            cname = s[:col].strip()
            chex = s[col + 1:].strip()
            if len(cname) < 1 or len(cname) > 24 or cname in names:
                return u.inv(tid, "bad_input")
            if any(not (c.isascii() and (c.isalnum() or c in "_-")) for c in cname):
                return u.inv(tid, "bad_input")
            if len(chex) != 7 or chex[0] != "#":
                return u.inv(tid, "bad_input")
            for h in chex[1:]:
                if not (("0" <= h <= "9") or ("a" <= h.lower() <= "f")):
                    return u.inv(tid, "bad_input")
            names.add(cname)
            lum = 0.2126 * _lin(int(chex[1:3], 16)) + 0.7152 * _lin(int(chex[3:5], 16)) + 0.0722 * _lin(int(chex[5:7], 16))
            vals.append(lum)
        ratios = []
        for i in range(len(vals)):
            for j in range(i + 1, len(vals)):
                l1, l2 = vals[i], vals[j]
                if l1 < l2:
                    l1, l2 = l2, l1
                ratios.append(int(((l1 + 0.05) / (l2 + 0.05)) * 100.0 + 1e-9))
        aa = sum(1 for r in ratios if r >= 450)
        aaa = sum(1 for r in ratios if r >= 700)
        return {
            "task_id": tid,
            "status": "valid",
            "color_count": len(vals),
            "pair_count": len(ratios),
            "aa_pass_count": aa,
            "aaa_pass_count": aaa,
            "min_ratio_x100": min(ratios),
            "max_ratio_x100": max(ratios),
            "palette_aa": aa == len(ratios),
        }

    def fn_check_ff(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        s = u.str_id(d["src_file"], 60)
        o = u.str_id(d["dst_file"], 60)
        v = u.str_id(d["vcodec"], 20)
        q_v = u.int_in(d["crf"], 0, 51)
        kb = u.int_in(d["dst_kbps"], 64, 50000)
        du = u.int_in(d["dur_sec"], 1, 86400)
        if any(x is None for x in (s, o, v, q_v, kb, du)):
            return u.inv(tid, "bad_input")
        if v not in ("libx264", "libx265", "libvpx-vp9", "copy"):
            return u.inv(tid, "bad_codec")
        for fn in (s, o):
            if fn[0] == "-" or ".." in fn or "/" in fn or "." not in fn or any(not (c.isalnum() or c in "._-") for c in fn):
                return u.inv(tid, "bad_file")
        if s == o:
            return u.inv(tid, "bad_file")
        cmd = ["ffmpeg", "-y", "-i", s, "-c:v", v] + ([] if v == "copy" else ["-crf", str(q_v), "-b:v", str(kb) + "k"]) + [o]
        return {
            "task_id": tid,
            "status": "valid",
            "argv": cmd,
            "est_kb": rhe(kb * du, 8),
            "safe_rate": kb <= 25000,
        }

    CHECK_FNS = {
        "std-ror-org-id-validate": fn_check_rr,
        "std-sru-cql-search-query-lint": fn_check_cq,
        "bom-cost-rollup": fn_check_bm,
        "color-palette-wcag-json": fn_check_wc,
        "ffmpeg-cmd-builder": fn_check_ff,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Maker parts list to cent-verified BOM JSON": "bom-cost-rollup",
  "Brand hex colors to full foreground/background WCAG contrast matrix": "color-palette-wcag-json",
  "Media transform spec to safe verified ffmpeg args": "ffmpeg-cmd-builder",
  "METS 1.12 preservation XML audited for fileSec IDREFs & structMap": "std-mets-v112-structmap-audit",
  "MODS 3.8 XML mapped via LoC crosswalk to MARCXML <record> tags": "std-mods-to-marcxml-crosswalk",
  "Library of Congress MODS 3.8 XML bibliographic validator": "std-mods-v38-xml-validate",
  "MARC21 852/853/863 & ANSI Z39.71 serial holdings gap & range parser": "std-niso-ansi-z39-71-holdings",
  "Scholarly repository items audited for CC license URI & embargo end": "std-oa-license-sherpa-audit",
  "OAI-PMH ListRecords XML batch parsed with resumptionToken tracking": "std-oai-pmh-resumption-harvest",
  "Library catalog dump grouped into FRBR work clusters & holdings sum": "std-oclc-owi-work-cluster-dedupe",
  "EDItEUR ONIX for Books 3.0 XML <Product> feed to metadata JSON": "std-onix30-book-product-extract",
  "ANSI/NISO Z39.88 OpenURL Key/Encoded-Value (KEV) link resolver": "std-openurl-kev-ctx-parse",
  "16-digit ORCID researcher ID normalizer & ISO 7064 Mod 11-2 check": "std-orcid-iso7064-mod11-2",
  "PREMIS 3.0 preservation metadata XML audit (fixity & event links)": "std-premis-v3-preservation-lint",
  "Merged .ris exports deduped by DOI, PMID or (year, author, title)": "std-ris-deduplicate-doi-title",
  "Front-matter & archival Roman numerals (i..mmmcmxcix) <-> integer": "std-roman-numeral-page-parse",
  "Research Organization Registry (ROR) ID Crockford Base32 & Mod-97": "std-ror-org-id-validate",
  "SRU / Z39.50 Contextual Query Language (CQL) AST parser & linter": "std-sru-cql-search-query-lint",
  "Consumer/SaaS Terms of Service text to clause-presence risk card": "terms-arbitration-flag",
  "USPTO/Nice class watch notices to class-overlap & deadline JSON": "trademark-watch-triage"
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
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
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
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Strip every memo bullet's surrounding double quotes: JSON string values must have NO leading/trailing quote characters and NO backslash escapes. Emit unquoted integers as JSON numbers, never quoted strings.")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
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
