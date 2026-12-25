#!/usr/bin/env python3
"""Deterministic renderer for terms-arbitration-flag."""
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

    def fn_render_ta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["clauses_n"], 1, 500)
        af = u.int_in(d["arb_flags"], 0, 500)
        od = u.int_in(d["optout_days"], 0, 365)
        if None in (cn, af, od) or af > cn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "risk_bps": u.div_he(af * 10000, cn),
            "has_optout": od >= 30,
            "low_risk": af == 0,
        }

    def fn_render_tw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wh = u.int_in(d["watch_hits"], 1, 10000)
        co = u.int_in(d["class_ovlp"], 0, 10000)
        dl = u.int_in(d["days_left"], 0, 365)
        if None in (wh, co, dl) or co > wh:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "ovlp_bps": u.div_he(co * 10000, wh),
            "urgent": co > 0 and dl <= 15,
        }

    def fn_render_ms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["mets_xml"], 220)
        if raw is None or "<mets" not in raw or "</mets>" not in raw:
            return u.inv(tid, "bad_xml")
        file_ids = set()
        dup_ids = 0
        fptrs = []
        div_nodes = 0
        in_struct = False
        i = 0
        n = len(raw)
        while i < n:
            lt = raw.find("<", i)
            if lt == -1:
                break
            gt = raw.find(">", lt + 1)
            if gt == -1:
                return u.inv(tid, "bad_xml")
            body = raw[lt + 1:gt].strip()
            i = gt + 1
            if not body:
                continue
            if body.startswith("/"):
                if body[1:].strip() == "structMap":
                    in_struct = False
                continue
            toks = body.rstrip("/").split()
            nm = toks[0]
            attrs = {}
            for t in toks[1:]:
                if "=" in t:
                    k, v = t.split("=", 1)
                    attrs[k] = v.strip("'\"")
            if nm == "structMap":
                in_struct = True
            elif nm == "file":
                fid = attrs.get("ID", "")
                if not fid or fid in file_ids:
                    dup_ids += 1
                else:
                    file_ids.add(fid)
            elif nm == "div" and in_struct:
                div_nodes += 1
            elif nm == "fptr" and in_struct:
                fptrs.append(attrs.get("FILEID", ""))
        if not file_ids:
            return u.inv(tid, "bad_xml")
        dangling = sorted({r for r in fptrs if not r or r not in file_ids})
        unref = sorted(f for f in file_ids if f not in set(fptrs))
        return {
            "task_id": tid,
            "status": "valid",
            "file_ids": len(file_ids),
            "div_nodes": div_nodes,
            "dangling_refs": dangling,
            "unreferenced_files": unref,
            "dup_ids": dup_ids,
            "mets_ok": len(dangling) == 0 and dup_ids == 0 and div_nodes >= 1,
        }

    def fn_render_mm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["mods_xml"], 220)
        if raw is None or "<mods" not in raw or "</mods>" not in raw:
            return u.inv(tid, "bad_xml")
        direct = {"titleInfo": "245", "name": "100", "originInfo": "264", "language": "041", "subject": "650", "abstract": "520", "note": "500"}
        id_map = {"isbn": "020", "issn": "022", "lccn": "010"}
        stack = []
        elems = mapped = dropped = 0
        marc = set()
        i = 0
        n = len(raw)
        while i < n:
            lt = raw.find("<", i)
            if lt == -1:
                break
            gt = raw.find(">", lt + 1)
            if gt == -1:
                return u.inv(tid, "bad_xml")
            body = raw[lt + 1:gt].strip()
            i = gt + 1
            if not body:
                continue
            if body.startswith("/"):
                cn = body[1:].strip()
                if not stack or stack[-1] != cn:
                    return u.inv(tid, "bad_xml")
                stack.pop()
                continue
            sc = body.endswith("/")
            toks = body.rstrip("/").split()
            nm = toks[0]
            attrs = {}
            for t in toks[1:]:
                if "=" in t:
                    k, v = t.split("=", 1)
                    attrs[k] = v.strip("'\"")
            if len(stack) == 1 and stack[0] == "mods":
                elems += 1
                if nm in direct:
                    mapped += 1
                    marc.add(direct[nm])
                elif nm == "identifier":
                    mapped += 1
                    marc.add(id_map.get(attrs.get("type", "").lower(), "024"))
                else:
                    dropped += 1
            if not sc:
                stack.append(nm)
        if stack or elems == 0:
            return u.inv(tid, "bad_xml")
        return {
            "task_id": tid,
            "status": "valid",
            "mods_elems": elems,
            "mapped_n": mapped,
            "drop_n": dropped,
            "marc_tags": sorted(marc),
            "map_bps": u.div_he(mapped * 10000, elems),
            "lossless": dropped == 0,
        }

    def fn_render_mv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["mods_xml"], 220)
        if raw is None or "<mods" not in raw or "</mods>" not in raw:
            return u.inv(tid, "bad_xml")
        allowed_top = {
            "titleInfo", "name", "typeOfResource", "genre", "originInfo", "language",
            "physicalDescription", "abstract", "tableOfContents", "targetAudience",
            "note", "subject", "classification", "relatedItem", "identifier",
            "location", "accessCondition", "part", "extension", "recordInfo",
        }
        stack = []
        ver = ""
        elems = 0
        has_title = False
        unknown = set()
        i = 0
        n = len(raw)
        while i < n:
            lt = raw.find("<", i)
            if lt == -1:
                break
            gt = raw.find(">", lt + 1)
            if gt == -1:
                return u.inv(tid, "bad_xml")
            body = raw[lt + 1:gt].strip()
            i = gt + 1
            if not body:
                continue
            if body.startswith("/"):
                cn = body[1:].strip()
                if not stack or stack[-1] != cn:
                    return u.inv(tid, "bad_xml")
                stack.pop()
                continue
            sc = body.endswith("/")
            toks = body.rstrip("/").split()
            nm = toks[0]
            if nm == "mods" and not stack:
                for t in toks[1:]:
                    if t.startswith("version="):
                        ver = t[8:].strip("'\"")
            elif stack == ["mods"]:
                elems += 1
                if nm == "titleInfo":
                    has_title = True
                if nm not in allowed_top:
                    unknown.add(nm)
            if not sc:
                stack.append(nm)
        if stack or elems == 0:
            return u.inv(tid, "bad_xml")
        ul = sorted(unknown)
        ver_ok = ver == "3.8"
        return {
            "task_id": tid,
            "status": "valid",
            "version": ver or "none",
            "elem_count": elems,
            "has_title": has_title,
            "unknown_elems": ul,
            "schema_ok": ver_ok and has_title and len(ul) == 0,
        }

    RENDER_FNS = {
        "terms-arbitration-flag": fn_render_ta,
        "trademark-watch-triage": fn_render_tw,
        "std-mets-v112-structmap-audit": fn_render_ms,
        "std-mods-to-marcxml-crosswalk": fn_render_mm,
        "std-mods-v38-xml-validate": fn_render_mv,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "hld_gp": "std-niso-ansi-z39-71-holdings",
        "oa_lic": "std-oa-license-sherpa-audit",
        "oai_hv": "std-oai-pmh-resumption-harvest",
        "owi_cl": "std-oclc-owi-work-cluster-dedupe",
        "onx_bk": "std-onix30-book-product-extract",
    }

    def fn_render_hg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = u.int_in(d["vol_start"], 1, 5000)
        ve = u.int_in(d["vol_end"], 1, 5000)
        hc = u.int_in(d["held_cnt"], 0, 5000)
        if None in (vs, ve, hc) or ve < vs or hc > (ve - vs + 1):
            return u.inv(tid, "bad_input")
        sp = ve - vs + 1
        gp = sp - hc
        return {
            "task_id": tid,
            "status": "valid",
            "span_vols": sp,
            "gap_vols": gp,
            "complete_run": gp == 0,
        }

    def fn_render_oa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items_n"], 1, 50000)
        cc = u.int_in(d["cc_uri_n"], 0, 50000)
        em = u.int_in(d["embargo_mo"], 0, 120)
        if None in (it, cc, em) or cc > it:
            return u.inv(tid, "bad_input")
        nu = it - cc
        return {
            "task_id": tid,
            "status": "valid",
            "no_uri_n": nu,
            "cc_bps": u.div_he(cc * 10000, it),
            "open_now": nu == 0 and em == 0,
        }

    def fn_render_oh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["oai_xml"], 220)
        if raw is None or "<OAI-PMH>" not in raw or "</OAI-PMH>" not in raw or "<ListRecords>" not in raw:
            return u.inv(tid, "bad_xml")
        batch = deleted = 0
        comp_sz = cursor = 0
        token = ""
        has_rt = False
        i = 0
        n = len(raw)
        while i < n:
            lt = raw.find("<", i)
            if lt == -1:
                break
            gt = raw.find(">", lt + 1)
            if gt == -1:
                return u.inv(tid, "bad_xml")
            body = raw[lt + 1:gt].strip()
            i = gt + 1
            if not body or body.startswith("/"):
                continue
            sc = body.endswith("/")
            toks = body.rstrip("/").split()
            nm = toks[0]
            attrs = {}
            for t in toks[1:]:
                if "=" in t:
                    k, v = t.split("=", 1)
                    attrs[k] = v.strip("'\"")
            if nm == "record":
                batch += 1
            elif nm == "header" and attrs.get("status") == "deleted":
                deleted += 1
            elif nm == "resumptionToken":
                has_rt = True
                cs = u.csv_int(attrs.get("completeListSize", ""), 1, 1000000)
                cr = u.csv_int(attrs.get("cursor", "0"), 0, 1000000)
                if cs is None or cr is None or cr > cs:
                    return u.inv(tid, "bad_xml")
                comp_sz, cursor = cs, cr
                if not sc:
                    end = raw.find("</resumptionToken>", i)
                    if end == -1:
                        return u.inv(tid, "bad_xml")
                    token = raw[i:end].strip()
                    i = end + len("</resumptionToken>")
        if batch == 0 or not has_rt:
            return u.inv(tid, "bad_xml")
        rem = max(0, comp_sz - (cursor + batch))
        return {
            "task_id": tid,
            "status": "valid",
            "batch_count": batch,
            "deleted_count": deleted,
            "complete_size": comp_sz,
            "cursor": cursor,
            "rem_recs": rem,
            "has_token": bool(token),
            "harvest_done": not bool(token),
        }

    def fn_render_ow(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rr = u.int_in(d["raw_recs"], 1, 500000)
        cl = u.int_in(d["clusters"], 1, 500000)
        hn = u.int_in(d["holdings_n"], 0, 5000000)
        if None in (rr, cl, hn) or cl > rr:
            return u.inv(tid, "bad_input")
        mg = rr - cl
        return {
            "task_id": tid,
            "status": "valid",
            "merged_n": mg,
            "avg_hold": u.div_he(hn, cl),
            "deduped": mg > 0,
        }

    def fn_render_ox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["onix_xml"], 220)
        if raw is None or "<ONIXMessage>" not in raw or "</ONIXMessage>" not in raw:
            return u.inv(tid, "bad_xml")
        def _isbn13_ok(s):
            if len(s) != 13 or not u.digits(s) or not (s.startswith("978") or s.startswith("979")):
                return False
            sm = sum(int(s[i]) * (1 if i % 2 == 0 else 3) for i in range(13))
            return sm % 10 == 0
        def _tag_val(chunk, t):
            a = chunk.find(f"<{t}>")
            b = chunk.find(f"</{t}>", a + len(t) + 2) if a != -1 else -1
            return chunk[a + len(t) + 2:b].strip() if b != -1 else ""
        currs = {"USD", "EUR", "GBP", "CAD", "AUD", "JPY"}
        parts = raw.split("<Product>")
        if len(parts) < 2:
            return u.inv(tid, "bad_xml")
        prods = isbn_ok = price_ok = 0
        for seg in parts[1:]:
            end = seg.find("</Product>")
            if end == -1:
                return u.inv(tid, "bad_xml")
            blk = seg[:end]
            prods += 1
            isbn = _tag_val(blk, "IDValue")
            ttl = _tag_val(blk, "TitleText")
            prc = u.csv_int(_tag_val(blk, "PriceAmount"), 1, 1000000)
            ccy = _tag_val(blk, "CurrencyCode")
            if _isbn13_ok(isbn) and bool(ttl):
                isbn_ok += 1
            if prc is not None and ccy in currs:
                price_ok += 1
        return {
            "task_id": tid,
            "status": "valid",
            "products": prods,
            "isbn_ok": isbn_ok,
            "price_ok": price_ok,
            "isbn_gaps": prods - isbn_ok,
            "price_gaps": prods - price_ok,
            "feed_ready": isbn_ok == prods and price_ok == prods,
        }

    RENDER_FNS = {
        "std-niso-ansi-z39-71-holdings": fn_render_hg,
        "std-oa-license-sherpa-audit": fn_render_oa,
        "std-oai-pmh-resumption-harvest": fn_render_oh,
        "std-oclc-owi-work-cluster-dedupe": fn_render_ow,
        "std-onix30-book-product-extract": fn_render_ox,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "kev_pr": "std-openurl-kev-ctx-parse",
        "orc_ck": "std-orcid-iso7064-mod11-2",
        "prm_ln": "std-premis-v3-preservation-lint",
        "ris_dd": "std-ris-deduplicate-doi-title",
        "rom_pg": "std-roman-numeral-page-parse",
    }

    def fn_render_kv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["kev"], 360)
        if raw is None:
            return u.inv(tid, "bad_input")
        qs = raw[1:] if raw.startswith("?") else raw
        if not qs:
            return u.inv(tid, "bad_input")
        pairs = qs.split("&")
        if not (1 <= len(pairs) <= 25):
            return u.inv(tid, "bad_input")
        hex_ch = "0123456789abcdefABCDEF"
        core_k = {"url_ver", "url_ctx_fmt", "ctx_ver", "ctx_enc", "rft_val_fmt", "rft_id", "rfr_id"}
        rft_sub = {"atitle", "jtitle", "btitle", "title", "au", "aulast", "date", "volume", "issue", "spage", "epage", "issn", "isbn", "genre"}
        vals = {}
        unk = set()
        for pair in pairs:
            if "=" not in pair:
                return u.inv(tid, "bad_input")
            k, v = pair.split("=", 1)
            if not (1 <= len(k) <= 40) or not all(c.isascii() and (c.isalnum() or c in "_.-") for c in k):
                return u.inv(tid, "bad_input")
            buf = []
            i = 0
            n = len(v)
            while i < n:
                ch = v[i]
                if ch == "+":
                    buf.append(" ")
                    i += 1
                elif ch == "%":
                    if i + 2 >= n or v[i + 1] not in hex_ch or v[i + 2] not in hex_ch:
                        return u.inv(tid, "bad_input")
                    code = int(v[i + 1:i + 3], 16)
                    if not (32 <= code <= 126):
                        return u.inv(tid, "bad_input")
                    buf.append(chr(code))
                    i += 3
                else:
                    if not (32 <= ord(ch) <= 126):
                        return u.inv(tid, "bad_input")
                    buf.append(ch)
                    i += 1
            dec = "".join(buf)
            if k not in vals:
                vals[k] = dec
            is_known = (k in core_k) or (k.startswith("rft.") and k[4:] in rft_sub)
            if not is_known:
                unk.add(k)
        ctx_ver = vals.get("ctx_ver", "")
        genre = vals.get("rft.genre", "")
        miss_req = sorted(rk for rk in ("ctx_ver", "rft_val_fmt") if not vals.get(rk))
        unk_l = sorted(unk)
        return {
            "task_id": tid,
            "status": "valid",
            "param_count": len(pairs),
            "ctx_ver": ctx_ver,
            "genre": genre,
            "unknown_keys": unk_l,
            "missing_required": miss_req,
            "kev_ok": ctx_ver == "Z39.88-2004" and not miss_req and not unk_l,
        }

    def fn_render_oc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["ids_cnt"], 1, 50000)
        cp = u.int_in(d["chk_pass"], 0, 50000)
        nm = u.int_in(d["norm_cnt"], 0, 50000)
        if None in (ic, cp, nm) or cp > ic or nm > ic:
            return u.inv(tid, "bad_input")
        cf = ic - cp
        return {
            "task_id": tid,
            "status": "valid",
            "chk_fail": cf,
            "pass_bps": u.div_he(cp * 10000, ic),
            "all_valid": cf == 0,
        }

    def fn_render_pm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["premis_xml"], 220)
        if raw is None or "<premis" not in raw or "</premis>" not in raw:
            return u.inv(tid, "bad_xml")
        strong_algs = {"SHA-256", "SHA-384", "SHA-512"}
        hex_c = set("0123456789abcdefABCDEF")
        objs = set()
        fixed_objs = set()
        events = []
        cur_obj = ""
        i = 0
        n = len(raw)
        while i < n:
            lt = raw.find("<", i)
            if lt == -1:
                break
            gt = raw.find(">", lt + 1)
            if gt == -1:
                return u.inv(tid, "bad_xml")
            body = raw[lt + 1:gt].strip()
            i = gt + 1
            if not body:
                continue
            if body.startswith("/"):
                if body[1:].strip() == "object":
                    cur_obj = ""
                continue
            sc = body.endswith("/")
            toks = body.rstrip("/").split()
            nm = toks[0]
            attrs = {}
            for t in toks[1:]:
                if "=" in t:
                    k, v = t.split("=", 1)
                    attrs[k] = v.strip("'\"")
            if nm == "object":
                oid = attrs.get("id", "")
                if not oid or oid in objs:
                    return u.inv(tid, "bad_xml")
                objs.add(oid)
                if not sc:
                    cur_obj = oid
            elif nm == "fixity" and cur_obj and not sc:
                end = raw.find("</fixity>", i)
                if end == -1:
                    return u.inv(tid, "bad_xml")
                dig = raw[i:end].strip()
                i = end + 9
                if attrs.get("alg", "") in strong_algs and len(dig) >= 8 and all(c in hex_c for c in dig):
                    fixed_objs.add(cur_obj)
            elif nm == "event":
                events.append(attrs.get("obj", ""))
        if not objs:
            return u.inv(tid, "bad_xml")
        dangling = sum(1 for o in events if o not in objs)
        ob = len(objs)
        fx = len(fixed_objs)
        return {
            "task_id": tid,
            "status": "valid",
            "objs_n": ob,
            "fixity_ok": fx,
            "unfixed_n": ob - fx,
            "events_n": len(events),
            "dangling_events": dangling,
            "fixity_bps": u.div_he(fx * 10000, ob),
            "premis_ok": fx == ob and dangling == 0 and len(events) >= ob,
        }

    def fn_render_rd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rr = u.int_in(d["ris_rows"], 1, 100000)
        dd = u.int_in(d["dup_doi"], 0, 100000)
        dt = u.int_in(d["dup_title"], 0, 100000)
        if None in (rr, dd, dt) or (dd + dt) >= rr:
            return u.inv(tid, "bad_input")
        dups = dd + dt
        return {
            "task_id": tid,
            "status": "valid",
            "unique_rows": rr - dups,
            "dup_bps": u.div_he(dups * 10000, rr),
            "has_dups": dups > 0,
        }

    def fn_render_rm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["pages"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        toks = [t.strip() for t in raw.split(",")]
        if not (1 <= len(toks) <= 20):
            return u.inv(tid, "bad_input")
        rm_tbl = (
            (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
            (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
            (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
        )
        rm_val = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
        def _to_roman(n):
            out = []
            for v, sym in rm_tbl:
                while n >= v:
                    out.append(sym)
                    n -= v
            return "".join(out)
        def _parse_atom(s):
            if not s:
                return None
            if u.digits(s):
                if s.startswith("0"):
                    return None
                v = u.csv_int(s, 1, 10000)
                return ("a", v) if v is not None else None
            up = s.upper()
            if not all(c in rm_val for c in up):
                return None
            tot = 0
            i = 0
            while i < len(up):
                v1 = rm_val[up[i]]
                if i + 1 < len(up) and rm_val[up[i + 1]] > v1:
                    tot += rm_val[up[i + 1]] - v1
                    i += 2
                else:
                    tot += v1
                    i += 1
            if not (1 <= tot <= 3999) or _to_roman(tot) != up:
                return None
            return ("r", tot)
        r_ivs = []
        a_ivs = []
        for t in toks:
            if not t:
                return u.inv(tid, "bad_input")
            if "-" in t:
                parts = t.split("-")
                if len(parts) != 2:
                    return u.inv(tid, "bad_input")
                p1 = _parse_atom(parts[0].strip())
                p2 = _parse_atom(parts[1].strip())
                if p1 is None or p2 is None or p1[0] != p2[0] or p1[1] > p2[1]:
                    return u.inv(tid, "bad_input")
                (r_ivs if p1[0] == "r" else a_ivs).append((p1[1], p2[1]))
            else:
                p1 = _parse_atom(t)
                if p1 is None:
                    return u.inv(tid, "bad_input")
                (r_ivs if p1[0] == "r" else a_ivs).append((p1[1], p1[1]))
        def _merge(ivs):
            if not ivs:
                return 0, 0, False
            ivs.sort()
            ov = False
            lo, hi = ivs[0]
            tot = 0
            mx = hi
            for a, b in ivs[1:]:
                if a <= hi:
                    ov = True
                    if b > hi:
                        hi = b
                else:
                    tot += hi - lo + 1
                    lo, hi = a, b
                if hi > mx:
                    mx = hi
            tot += hi - lo + 1
            return tot, mx, ov
        fp, r_max, r_ov = _merge(r_ivs)
        bp, _a_max, a_ov = _merge(a_ivs)
        return {
            "task_id": tid,
            "status": "valid",
            "front_pages": fp,
            "body_pages": bp,
            "total_pages": fp + bp,
            "max_roman": _to_roman(r_max).lower() if r_max > 0 else "",
            "has_overlap": r_ov or a_ov,
            "has_front": fp > 0,
        }

    RENDER_FNS = {
        "std-openurl-kev-ctx-parse": fn_render_kv,
        "std-orcid-iso7064-mod11-2": fn_render_oc,
        "std-premis-v3-preservation-lint": fn_render_pm,
        "std-ris-deduplicate-doi-title": fn_render_rd,
        "std-roman-numeral-page-parse": fn_render_rm,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "ror_vl": "std-ror-org-id-validate",
        "cql_ln": "std-sru-cql-search-query-lint",
        "bom_cs": "bom-cost-rollup",
        "wcg_ct": "color-palette-wcag-json",
        "ffm_bd": "ffmpeg-cmd-builder",
    }

    def fn_render_rr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        og = u.int_in(d["orgs_n"], 1, 50000)
        m9 = u.int_in(d["mod97_ok"], 0, 50000)
        b3 = u.int_in(d["b32_ok"], 0, 50000)
        if None in (og, m9, b3) or m9 > og or b3 > og:
            return u.inv(tid, "bad_input")
        bd = og - m9
        return {
            "task_id": tid,
            "status": "valid",
            "mod97_bad": bd,
            "valid_bps": u.div_he(m9 * 10000, og),
            "ror_clean": bd == 0 and b3 == og,
        }

    def fn_render_cq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["cql_query"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        toks = []
        i, n = 0, len(raw)
        while i < n:
            ch = raw[i]
            if ch.isspace():
                i += 1
            elif ch in "()":
                toks.append(ch)
                i += 1
            elif ch == "'":
                end = raw.find("'", i + 1)
                if end == -1:
                    return u.inv(tid, "bad_cql")
                toks.append(raw[i:end + 1])
                i = end + 1
            else:
                j = i
                while j < n and not raw[j].isspace() and raw[j] not in "()'":
                    j += 1
                toks.append(raw[i:j])
                i = j
        if not toks:
            return u.inv(tid, "bad_cql")
        depth = max_d = 0
        flat = []
        for t in toks:
            if t == "(":
                depth += 1
                if depth > max_d:
                    max_d = depth
            elif t == ")":
                depth -= 1
                if depth < 0:
                    return u.inv(tid, "bad_cql")
            else:
                flat.append(t)
        if depth != 0 or not flat:
            return u.inv(tid, "bad_cql")
        bool_set = {"and", "or", "not", "prox"}
        rel_set = {"=", "==", "<>", "<", ">", "<=", ">=", "all", "any", "exact", "adj", "within"}
        segments = [[]]
        bool_ops = 0
        for t in flat:
            if t.lower() in bool_set and len(segments[-1]) == 3:
                bool_ops += 1
                segments.append([])
            else:
                segments[-1].append(t)
        if any(len(s) != 3 for s in segments):
            return u.inv(tid, "bad_cql")
        bad_ops = sum(1 for s in segments if s[1].lower() not in rel_set)
        clauses = len(segments)
        eff_d = max(1, max_d)
        return {
            "task_id": tid,
            "status": "valid",
            "clauses": clauses,
            "valid_clauses": clauses - bad_ops,
            "bad_ops": bad_ops,
            "bool_ops": bool_ops,
            "depth": eff_d,
            "deep_query": eff_d > 5,
            "cql_ok": bad_ops == 0 and eff_d <= 8,
        }

    def fn_render_bm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        uc = u.int_in(d["unit_cents"], 1, 1000000)
        qn = u.int_in(d["qty_n"], 1, 10000)
        sc = u.int_in(d["ship_cents"], 0, 500000)
        if None in (uc, qn, sc):
            return u.inv(tid, "bad_input")
        pc = uc * qn
        tc = pc + sc
        return {
            "task_id": tid,
            "status": "valid",
            "parts_cents": pc,
            "total_cents": tc,
            "over_budget": tc > 50000,
        }

    def fn_render_wc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["colors"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = raw.split("|")
        if not (2 <= len(segs) <= 8):
            return u.inv(tid, "bad_input")
        hex_ch = "0123456789abcdefABCDEF"
        seen = set()
        lums = []
        for seg in segs:
            part = seg.strip()
            if ":" not in part:
                return u.inv(tid, "bad_input")
            nm, hx = part.split(":", 1)
            nm = nm.strip()
            hx = hx.strip()
            if not (1 <= len(nm) <= 24) or nm in seen:
                return u.inv(tid, "bad_input")
            if not all(c.isascii() and (c.isalnum() or c in "_-") for c in nm):
                return u.inv(tid, "bad_input")
            if len(hx) != 7 or hx[0] != "#" or not all(c in hex_ch for c in hx[1:]):
                return u.inv(tid, "bad_input")
            seen.add(nm)
            r = int(hx[1:3], 16) / 255.0
            g = int(hx[3:5], 16) / 255.0
            b = int(hx[5:7], 16) / 255.0
            lr = r / 12.92 if r <= 0.04045 else ((r + 0.055) / 1.055) ** 2.4
            lg = g / 12.92 if g <= 0.04045 else ((g + 0.055) / 1.055) ** 2.4
            lb = b / 12.92 if b <= 0.04045 else ((b + 0.055) / 1.055) ** 2.4
            lums.append(0.2126 * lr + 0.7152 * lg + 0.0722 * lb)
        n = len(lums)
        pairs_n = 0
        aa_n = 0
        aaa_n = 0
        min_r = 2100
        max_r = 100
        for i in range(n):
            for j in range(i + 1, n):
                hi = lums[i] if lums[i] >= lums[j] else lums[j]
                lo = lums[j] if lums[i] >= lums[j] else lums[i]
                rx = int(((hi + 0.05) / (lo + 0.05)) * 100.0 + 1e-9)
                pairs_n += 1
                if rx >= 450:
                    aa_n += 1
                if rx >= 700:
                    aaa_n += 1
                if rx < min_r:
                    min_r = rx
                if rx > max_r:
                    max_r = rx
        return {
            "task_id": tid,
            "status": "valid",
            "color_count": n,
            "pair_count": pairs_n,
            "aa_pass_count": aa_n,
            "aaa_pass_count": aaa_n,
            "min_ratio_x100": min_r,
            "max_ratio_x100": max_r,
            "palette_aa": aa_n == pairs_n,
        }

    def fn_render_ff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sf = u.str_id(d["src_file"], 60)
        df = u.str_id(d["dst_file"], 60)
        vc = u.str_id(d["vcodec"], 20)
        crf = u.int_in(d["crf"], 0, 51)
        dk = u.int_in(d["dst_kbps"], 64, 50000)
        ds = u.int_in(d["dur_sec"], 1, 86400)
        if None in (sf, df, vc, crf, dk, ds):
            return u.inv(tid, "bad_input")
        if vc not in ("libx264", "libx265", "libvpx-vp9", "copy"):
            return u.inv(tid, "bad_codec")
        def _safe_fn(f):
            if f.startswith("-") or ".." in f or "/" in f:
                return False
            return all(c.isalnum() or c in "._-" for c in f) and "." in f
        if not (_safe_fn(sf) and _safe_fn(df)) or sf == df:
            return u.inv(tid, "bad_file")
        argv = ["ffmpeg", "-y", "-i", sf, "-c:v", vc]
        if vc != "copy":
            argv.extend(["-crf", str(crf), "-b:v", f"{dk}k"])
        argv.append(df)
        kb = u.div_he(dk * ds, 8)
        return {
            "task_id": tid,
            "status": "valid",
            "argv": argv,
            "est_kb": kb,
            "safe_rate": dk <= 25000,
        }

    RENDER_FNS = {
        "std-ror-org-id-validate": fn_render_rr,
        "std-sru-cql-search-query-lint": fn_render_cq,
        "bom-cost-rollup": fn_render_bm,
        "color-palette-wcag-json": fn_render_wc,
        "ffmpeg-cmd-builder": fn_render_ff,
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
