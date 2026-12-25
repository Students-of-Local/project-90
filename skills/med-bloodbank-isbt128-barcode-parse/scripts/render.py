#!/usr/bin/env python3
"""Deterministic renderer for med-bloodbank-isbt128-barcode-parse."""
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

def _xml_unescape(text: str) -> str:
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "&":
            semi = text.find(";", i + 1)
            if semi > i + 1:
                ent = text[i + 1:semi]
                rep: str | None = None
                if ent == "amp":
                    rep = "&"
                elif ent == "lt":
                    rep = "<"
                elif ent == "gt":
                    rep = ">"
                elif ent == "quot":
                    rep = '"'
                elif ent == "apos":
                    rep = "'"
                elif ent.startswith("#x") or ent.startswith("#X"):
                    hx = ent[2:]
                    if 0 < len(hx) <= 8 and all(c in "0123456789abcdefABCDEF" for c in hx):
                        cp = int(hx, 16)
                        if 0 <= cp <= 0x10FFFF:
                            rep = chr(cp)
                elif ent.startswith("#"):
                    dc = ent[1:]
                    if 0 < len(dc) <= 8 and all("0" <= c <= "9" for c in dc):
                        cp = int(dc)
                        if 0 <= cp <= 0x10FFFF:
                            rep = chr(cp)
                if rep is not None:
                    out.append(rep)
                    i = semi + 1
                    continue
        out.append(ch)
        i += 1
    return "".join(out)

def _scan_xml_tags(raw: str) -> list[tuple[str, list[tuple[str, str]]]] | None:
    low = raw.lower()
    if "<!doctype" in low or "<!entity" in low:
        return None
    tags: list[tuple[str, list[tuple[str, str]]]] = []
    stack: list[str] = []
    root_seen = False
    i, n = 0, len(raw)
    while i < n:
        lt = raw.find("<", i)
        if lt < 0:
            break
        if raw.startswith("<!--", lt):
            end = raw.find("-->", lt + 4)
            if end < 0:
                return None
            i = end + 3
            continue
        if raw.startswith("<![CDATA[", lt):
            end = raw.find("]]>", lt + 9)
            if end < 0:
                return None
            i = end + 3
            continue
        if raw.startswith("<?", lt):
            end = raw.find("?>", lt + 2)
            if end < 0:
                return None
            i = end + 2
            continue
        if raw.startswith("<!", lt):
            return None
        j = lt + 1
        quote = ""
        while j < n:
            ch = raw[j]
            if quote:
                if ch == quote:
                    quote = ""
            elif ch == "'" or ch == '"':
                quote = ch
            elif ch == ">":
                break
            j += 1
        if j >= n:
            return None
        s = raw[lt + 1:j].strip()
        i = j + 1
        if not s:
            return None
        if s.startswith("/"):
            cname = s[1:].strip()
            if not cname or any(c.isspace() for c in cname) or "/" in cname:
                return None
            if not stack or stack[-1] != cname.lower():
                return None
            stack.pop()
            continue
        self_close = False
        if s.endswith("/"):
            self_close = True
            s = s[:-1].strip()
            if not s:
                return None
        k = 0
        while k < len(s) and not s[k].isspace() and s[k] not in "/=":
            k += 1
        raw_name = s[:k]
        if not raw_name:
            return None
        if k < len(s) and s[k] in "/=":
            return None
        rest = s[k:]
        attrs: list[tuple[str, str]] = []
        seen: set[str] = set()
        pos, m = 0, len(rest)
        while pos < m:
            while pos < m and rest[pos].isspace():
                pos += 1
            if pos >= m:
                break
            k0 = pos
            while pos < m and not rest[pos].isspace() and rest[pos] != "=":
                if rest[pos] in "'\"<>/":
                    return None
                pos += 1
            ak = rest[k0:pos].lower()
            if not ak:
                return None
            while pos < m and rest[pos].isspace():
                pos += 1
            if pos < m and rest[pos] == "=":
                pos += 1
                while pos < m and rest[pos].isspace():
                    pos += 1
                if pos >= m:
                    return None
                if rest[pos] == "'" or rest[pos] == '"':
                    qc = rest[pos]
                    ve = rest.find(qc, pos + 1)
                    if ve < 0:
                        return None
                    av_raw = rest[pos + 1:ve]
                    pos = ve + 1
                else:
                    v0 = pos
                    while pos < m and not rest[pos].isspace():
                        pos += 1
                    av_raw = rest[v0:pos]
                av = _xml_unescape(av_raw)
            else:
                av = ""
            if ak in seen:
                return None
            seen.add(ak)
            attrs.append((ak, av))
        if not stack:
            if root_seen:
                return None
            root_seen = True
        name_low = raw_name.lower()
        if not self_close:
            stack.append(name_low)
        local = name_low.rsplit(":", 1)[-1]
        tags.append((local, attrs))
    if stack:
        return None
    return tags if tags else None

import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "med-bloodbank-isbt128-barcode-parse": "med-bloodbank-isbt128-barcode-parse",
  "med-bloodbank-unit-conservation-tie": "med-bloodbank-unit-conservation-tie",
  "med-cap-ecc-ckey-xml-skip-lint": "med-cap-ecc-ckey-xml-skip-lint",
  "med-cas-registry-number-checksum": "med-cas-registry-number-checksum",
  "med-ccda-care-team-npi-role-check": "med-ccda-care-team-npi-role-check",
  "med-fastq-phred-q30-paired-check": "med-fastq-phred-q30-paired-check",
  "med-fda-orange-book-te-code-join": "med-fda-orange-book-te-code-join",
  "med-fda-spl-dailymed-xml-metadata": "med-fda-spl-dailymed-xml-metadata",
  "med-fda-unii-10char-registry-join": "med-fda-unii-10char-registry-join",
  "med-fhir-auditevent-balp-atna-lint": "med-fhir-auditevent-balp-atna-lint",
  "med-fhir-da-vinci-pdex-payer-data": "med-fhir-da-vinci-pdex-payer-data",
  "med-fhir-deid-redaction-profile": "med-fhir-deid-redaction-profile",
  "med-fhir-diagnosticreport-graph": "med-fhir-diagnosticreport-graph",
  "med-fhir-documentreference-binary": "med-fhir-documentreference-binary",
  "med-fhir-encounter-period-containment": "med-fhir-encounter-period-containment",
  "med-fhir-narrative-div-xhtml-lint": "med-fhir-narrative-div-xhtml-lint",
  "med-fhir-observation-ucum-absent": "med-fhir-observation-ucum-absent",
  "med-fhir-operationoutcome-triage": "med-fhir-operationoutcome-triage",
  "med-fhir-provenance-signature-verify": "med-fhir-provenance-signature-verify",
  "med-fhir-questionnaire-enablewhen": "med-fhir-questionnaire-enablewhen"
}
REQ_FIELDS = {
  "med-bloodbank-isbt128-barcode-parse": [
    "units",
    "valid_isbt",
    "exp_cnt"
  ],
  "med-bloodbank-unit-conservation-tie": [
    "open_u",
    "rcvd_u",
    "xfs_u",
    "waste_u",
    "ret_u",
    "close_u"
  ],
  "med-cap-ecc-ckey-xml-skip-lint": [
    "ecc_xml"
  ],
  "med-cas-registry-number-checksum": [
    "cas_p1",
    "cas_p2",
    "chk_dig"
  ],
  "med-ccda-care-team-npi-role-check": [
    "members",
    "valid_npi",
    "bad_dates"
  ],
  "med-fastq-phred-q30-paired-check": [
    "r1_reads",
    "r2_reads",
    "q30_bases",
    "tot_bases"
  ],
  "med-fda-orange-book-te-code-join": [
    "drugs",
    "ab_cnt",
    "bx_cnt"
  ],
  "med-fda-spl-dailymed-xml-metadata": [
    "spl_xml"
  ],
  "med-fda-unii-10char-registry-join": [
    "substances",
    "valid_unii",
    "unlinked"
  ],
  "med-fhir-auditevent-balp-atna-lint": [
    "audit_raw"
  ],
  "med-fhir-da-vinci-pdex-payer-data": [
    "bundle_raw"
  ],
  "med-fhir-deid-redaction-profile": [
    "bundle_raw"
  ],
  "med-fhir-diagnosticreport-graph": [
    "graph_raw"
  ],
  "med-fhir-documentreference-binary": [
    "doc_raw",
    "max_bytes"
  ],
  "med-fhir-encounter-period-containment": [
    "enc_raw"
  ],
  "med-fhir-narrative-div-xhtml-lint": [
    "xhtml_raw"
  ],
  "med-fhir-observation-ucum-absent": [
    "obs_raw"
  ],
  "med-fhir-operationoutcome-triage": [
    "outcome_raw"
  ],
  "med-fhir-provenance-signature-verify": [
    "prov_raw"
  ],
  "med-fhir-questionnaire-enablewhen": [
    "q_raw",
    "r_raw"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-bloodbank-isbt128-barcode-parse": [
    "exp_cnt",
    "units",
    "valid_isbt"
  ],
  "med-bloodbank-unit-conservation-tie": [
    "close_u",
    "open_u",
    "rcvd_u",
    "ret_u",
    "waste_u",
    "xfs_u"
  ],
  "med-cap-ecc-ckey-xml-skip-lint": [
    "ecc_xml"
  ],
  "med-cas-registry-number-checksum": [
    "cas_p1",
    "cas_p2",
    "chk_dig"
  ],
  "med-ccda-care-team-npi-role-check": [
    "bad_dates",
    "members",
    "valid_npi"
  ],
  "med-fastq-phred-q30-paired-check": [
    "q30_bases",
    "r1_reads",
    "r2_reads",
    "tot_bases"
  ],
  "med-fda-orange-book-te-code-join": [
    "ab_cnt",
    "bx_cnt",
    "drugs"
  ],
  "med-fda-spl-dailymed-xml-metadata": [
    "spl_xml"
  ],
  "med-fda-unii-10char-registry-join": [
    "substances",
    "unlinked",
    "valid_unii"
  ],
  "med-fhir-auditevent-balp-atna-lint": [
    "audit_raw"
  ],
  "med-fhir-da-vinci-pdex-payer-data": [
    "bundle_raw"
  ],
  "med-fhir-deid-redaction-profile": [
    "bundle_raw"
  ],
  "med-fhir-diagnosticreport-graph": [
    "graph_raw"
  ],
  "med-fhir-documentreference-binary": [
    "doc_raw",
    "max_bytes"
  ],
  "med-fhir-encounter-period-containment": [
    "enc_raw"
  ],
  "med-fhir-narrative-div-xhtml-lint": [
    "xhtml_raw"
  ],
  "med-fhir-observation-ucum-absent": [
    "obs_raw"
  ],
  "med-fhir-operationoutcome-triage": [
    "outcome_raw"
  ],
  "med-fhir-provenance-signature-verify": [
    "prov_raw"
  ],
  "med-fhir-questionnaire-enablewhen": [
    "q_raw",
    "r_raw"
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
        "bb_isbt": "med-bloodbank-isbt128-barcode-parse",
        "bb_tie": "med-bloodbank-unit-conservation-tie",
        "cap_ecc": "med-cap-ecc-ckey-xml-skip-lint",
        "cas_chk": "med-cas-registry-number-checksum",
        "ccda_ct": "med-ccda-care-team-npi-role-check",
    }

    def fn_render_bb_isbt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 10**6)
        vi = u.int_in(d["valid_isbt"], 0, 10**6)
        ex = u.int_in(d["exp_cnt"], 0, 10**6)
        if None in (un, vi, ex) or vi > un or ex > vi:
            return u.inv(tid, "bad_input")
        use = vi - ex
        ub = u.div_he(use * 10000, un)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_u": use,
            "usable_bps": ub,
            "lot_ok": vi == un and ex == 0,
        }

    def fn_render_bb_tie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["open_u"], 0, 10**6)
        rc = u.int_in(d["rcvd_u"], 0, 10**6)
        xf = u.int_in(d["xfs_u"], 0, 10**6)
        ws = u.int_in(d["waste_u"], 0, 10**6)
        rt = u.int_in(d["ret_u"], 0, 10**6)
        cl = u.int_in(d["close_u"], 0, 10**6)
        if None in (op, rc, xf, ws, rt, cl):
            return u.inv(tid, "bad_input")
        exp = op + rc - xf - ws - rt
        if exp < 0:
            return u.inv(tid, "bad_input")
        df = cl - exp
        return {
            "task_id": tid,
            "status": "valid",
            "exp_close": exp,
            "var_units": df,
            "tied": df == 0,
        }

    def fn_render_cap_ecc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        xml = d["ecc_xml"]
        if not isinstance(xml, str) or "<ecc>" not in xml or "</ecc>" not in xml:
            return u.inv(tid, "bad_input")
        tags = _scan_xml_tags(xml)
        if tags is None:
            return u.inv(tid, "bad_input")
        items = []
        seen = set()
        for local, attr_pairs in tags:
            if local != "q":
                continue
            attrs = {ak: av for ak, av in attr_pairs}
            ck = attrs.get("ckey", "").strip()
            if not ck or ck in seen:
                return u.inv(tid, "bad_input")
            seen.add(ck)
            rq = attrs.get("req", "0").strip()
            if rq not in ("0", "1"):
                return u.inv(tid, "bad_input")
            items.append((ck, rq == "1", attrs.get("dep", "").strip(), attrs.get("ans", "").strip()))
        if not items:
            return u.inv(tid, "bad_input")
        ans_map = {ck: ans for ck, _, _, ans in items}
        rm = 0
        se = 0
        issues = set()
        for ck, is_req, dep, ans in items:
            if dep:
                if "=" not in dep:
                    return u.inv(tid, "bad_input")
                p_ck, exp_v = dep.split("=", 1)
                if p_ck not in ans_map:
                    se += 1
                    issues.add("unknown_dep_ckey")
                else:
                    active = ans_map[p_ck] == exp_v
                    if (not active) and ans:
                        se += 1
                        issues.add("answered_when_skipped")
                    elif active and is_req and not ans:
                        rm += 1
                        issues.add("missing_required_item")
            else:
                if is_req and not ans:
                    rm += 1
                    issues.add("missing_required_item")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(items),
            "req_miss": rm,
            "skip_err": se,
            "findings": flist,
            "valid_ecc": not flist,
        }

    def fn_render_cas_chk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        p1 = u.int_in(d["cas_p1"], 10, 9999999)
        p2 = u.int_in(d["cas_p2"], 0, 99)
        cd = u.int_in(d["chk_dig"], 0, 9)
        if None in (p1, p2, cd):
            return u.inv(tid, "bad_input")
        num = p1 * 100 + p2
        tot = 0
        wt = 1
        while num > 0:
            tot += (num % 10) * wt
            num //= 10
            wt += 1
        exp = tot % 10
        return {
            "task_id": tid,
            "status": "valid",
            "exp_dig": exp,
            "valid_cas": exp == cd,
        }

    def fn_render_ccda_ct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mb = u.int_in(d["members"], 1, 1000)
        vn = u.int_in(d["valid_npi"], 0, 1000)
        bd = u.int_in(d["bad_dates"], 0, 1000)
        if None in (mb, vn, bd) or vn > mb or bd > mb:
            return u.inv(tid, "bad_input")
        nb = u.div_he(vn * 10000, mb)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_npi": mb - vn,
            "npi_bps": nb,
            "team_ok": vn == mb and bd == 0,
        }

    RENDER_FNS = {
        "med-bloodbank-isbt128-barcode-parse": fn_render_bb_isbt,
        "med-bloodbank-unit-conservation-tie": fn_render_bb_tie,
        "med-cap-ecc-ckey-xml-skip-lint": fn_render_cap_ecc,
        "med-cas-registry-number-checksum": fn_render_cas_chk,
        "med-ccda-care-team-npi-role-check": fn_render_ccda_ct,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "fq_q30": "med-fastq-phred-q30-paired-check",
        "fda_te": "med-fda-orange-book-te-code-join",
        "fda_spl": "med-fda-spl-dailymed-xml-metadata",
        "fda_uni": "med-fda-unii-10char-registry-join",
        "fhr_aud": "med-fhir-auditevent-balp-atna-lint",
    }

    def fn_render_fq_q30(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        r1 = u.int_in(d["r1_reads"], 1, 10**9)
        r2 = u.int_in(d["r2_reads"], 1, 10**9)
        q3 = u.int_in(d["q30_bases"], 0, 10**12)
        tb = u.int_in(d["tot_bases"], 1, 10**12)
        if None in (r1, r2, q3, tb) or q3 > tb:
            return u.inv(tid, "bad_input")
        qb = u.div_he(q3 * 10000, tb)
        mp = r1 == r2
        return {
            "task_id": tid,
            "status": "valid",
            "q30_bps": qb,
            "mate_parity": mp,
            "qc_pass": mp and qb >= 8500,
        }

    def fn_render_fda_te(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["drugs"], 1, 10**6)
        ab = u.int_in(d["ab_cnt"], 0, 10**6)
        bx = u.int_in(d["bx_cnt"], 0, 10**6)
        if None in (dr, ab, bx) or ab + bx > dr:
            return u.inv(tid, "bad_input")
        sub = u.div_he(ab * 10000, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "other_cnt": dr - ab - bx,
            "ab_bps": sub,
            "all_sub": ab == dr,
        }

    def fn_render_fda_spl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        xml = d["spl_xml"]
        if not isinstance(xml, str) or "<spl>" not in xml or "</spl>" not in xml:
            return u.inv(tid, "bad_input")
        tags = _scan_xml_tags(xml)
        if tags is None:
            return u.inv(tid, "bad_input")
        child_cnt = 0
        ndc_raw = ""
        rxcui_raw = ""
        dea = "NONE"
        act_n = 0
        inact_n = 0
        issues = set()
        for tn, attr_pairs in tags:
            if tn == "spl":
                continue
            child_cnt += 1
            attrs = {ak: av for ak, av in attr_pairs}
            if tn == "code":
                sys_v = attrs.get("system", "").lower()
                cv = attrs.get("code", "").strip()
                if sys_v == "ndc":
                    ndc_raw = cv
                elif sys_v == "rxcui":
                    rxcui_raw = cv
            elif tn == "dea":
                dv = attrs.get("code", "").strip().upper()
                if dv in ("NONE", "CI", "CII", "CIII", "CIV", "CV"):
                    dea = dv
                else:
                    issues.add("invalid_dea")
            elif tn == "ing":
                rl = attrs.get("role", "").strip().upper()
                nm = attrs.get("name", "").strip()
                if not nm:
                    return u.inv(tid, "bad_input")
                if rl in ("ACTIB", "ACTIM", "ACTIR"):
                    act_n += 1
                elif rl == "IACT":
                    inact_n += 1
                else:
                    return u.inv(tid, "bad_input")
        if child_cnt == 0:
            return u.inv(tid, "bad_input")
        ndc11 = ""
        if not ndc_raw:
            issues.add("missing_ndc")
        else:
            segs = ndc_raw.split("-")
            if len(segs) == 3 and all(u.digits(s) for s in segs):
                lens = tuple(len(s) for s in segs)
                if lens == (4, 4, 2):
                    ndc11 = "0" + segs[0] + segs[1] + segs[2]
                elif lens == (5, 3, 2):
                    ndc11 = segs[0] + "0" + segs[1] + segs[2]
                elif lens == (5, 4, 1):
                    ndc11 = segs[0] + segs[1] + "0" + segs[2]
                elif lens == (5, 4, 2):
                    ndc11 = segs[0] + segs[1] + segs[2]
                else:
                    issues.add("invalid_ndc")
            else:
                issues.add("invalid_ndc")
        rxcui = ""
        if not rxcui_raw:
            issues.add("missing_rxcui")
        elif u.digits(rxcui_raw) and 1 <= len(rxcui_raw) <= 8:
            rxcui = rxcui_raw
        else:
            issues.add("invalid_rxcui")
        if act_n == 0:
            issues.add("missing_active_ingredient")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "ndc11": ndc11,
            "rxcui": rxcui,
            "dea_schedule": dea,
            "active_ing": act_n,
            "inactive_ing": inact_n,
            "findings": flist,
            "spl_clean": not flist,
        }

    def fn_render_fda_uni(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sb = u.int_in(d["substances"], 1, 10**6)
        vu = u.int_in(d["valid_unii"], 0, 10**6)
        ul = u.int_in(d["unlinked"], 0, 10**6)
        if None in (sb, vu, ul) or vu > sb or ul > vu:
            return u.inv(tid, "bad_input")
        lk = vu - ul
        lb = u.div_he(lk * 10000, sb)
        return {
            "task_id": tid,
            "status": "valid",
            "linked": lk,
            "link_bps": lb,
            "reg_clean": lk == sb,
        }

    def fn_render_fhr_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["audit_raw"]
        if not isinstance(raw, str) or not raw.strip():
            return u.inv(tid, "bad_input")
        def ok_iso(ts):
            if len(ts) != 20 or ts[4] != "-" or ts[7] != "-" or ts[10] != "T" or ts[13] != ":" or ts[16] != ":" or ts[19] != "Z":
                return False
            nums = (ts[0:4], ts[5:7], ts[8:10], ts[11:13], ts[14:16], ts[17:19])
            if not all(u.digits(x) for x in nums):
                return False
            y, mo, dy, hh, mm, ss = (int(x) for x in nums)
            if not (1 <= mo <= 12 and 0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59):
                return False
            mdays = [31, 29 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
            return 1 <= dy <= mdays[mo - 1]
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_input")
        ok_ev = 0
        fail_out = 0
        issues = set()
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                p = part.strip()
                if not p:
                    continue
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip().lower()] = v.strip()
            if not kv.get("id"):
                return u.inv(tid, "bad_input")
            ev_bad = False
            act = kv.get("action", "").upper()
            if act not in ("C", "R", "U", "D", "E"):
                ev_bad = True
                issues.add("invalid_action")
            out_c = kv.get("outcome", "")
            if out_c not in ("0", "4", "8", "12"):
                ev_bad = True
                issues.add("invalid_outcome")
            elif out_c != "0":
                fail_out += 1
                issues.add("failure_outcome")
            if not ok_iso(kv.get("recorded", "")):
                ev_bad = True
                issues.add("invalid_recorded")
            if not kv.get("agent"):
                ev_bad = True
                issues.add("missing_agent")
            if not kv.get("source"):
                ev_bad = True
                issues.add("missing_source")
            if act in ("C", "R", "U", "D") and not kv.get("entity"):
                ev_bad = True
                issues.add("missing_entity")
            if not ev_bad:
                ok_ev += 1
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": len(recs),
            "valid_events": ok_ev,
            "fail_outcomes": fail_out,
            "findings": flist,
            "alert_sec": bool(flist),
        }

    RENDER_FNS = {
        "med-fastq-phred-q30-paired-check": fn_render_fq_q30,
        "med-fda-orange-book-te-code-join": fn_render_fda_te,
        "med-fda-spl-dailymed-xml-metadata": fn_render_fda_spl,
        "med-fda-unii-10char-registry-join": fn_render_fda_uni,
        "med-fhir-auditevent-balp-atna-lint": fn_render_fhr_aud,
    }
    return RENDER_FNS


def _init_b2():
    import datetime

    import hashlib

    ROUTES = {
        "fhr_pdx": "med-fhir-da-vinci-pdex-payer-data",
        "fhr_dei": "med-fhir-deid-redaction-profile",
        "fhr_dgr": "med-fhir-diagnosticreport-graph",
        "fhr_doc": "med-fhir-documentreference-binary",
        "fhr_enc": "med-fhir-encounter-period-containment",
    }

    def fn_render_fhr_pdx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["bundle_raw"]
        if not isinstance(raw, str) or not raw.strip():
            return u.inv(tid, "bad_input")
        allowed_types = {
            "Patient", "Coverage", "ExplanationOfBenefit", "Condition",
            "Observation", "MedicationDispense", "Encounter",
            "AllergyIntolerance", "Procedure", "Immunization",
            "Organization", "Practitioner",
        }
        recs = [x.strip() for x in raw.split("|") if x.strip()]
        if not recs:
            return u.inv(tid, "bad_input")
        parsed = []
        known = set()
        patients = set()
        issues = set()
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                p = part.strip()
                if not p:
                    continue
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip().lower()] = v.strip()
            rt = kv.get("type", "")
            rid = kv.get("id", "")
            if not rt or not rid:
                return u.inv(tid, "bad_input")
            key = rt + "/" + rid
            if key in known:
                return u.inv(tid, "bad_input")
            known.add(key)
            if rt not in allowed_types:
                issues.add("unsupported_resource_type")
            if rt == "Patient":
                patients.add(key)
            parsed.append((rt, key, kv.get("patient", ""), kv.get("refs", "")))
        if not patients:
            issues.add("missing_patient")
        orph = 0
        for rt, _, pref, refs_s in parsed:
            if rt not in ("Patient", "Organization", "Practitioner"):
                if not pref:
                    issues.add("missing_patient_ref")
                elif pref not in patients:
                    orph += 1
                    issues.add("orphan_reference")
            if refs_s:
                for rf in [x.strip() for x in refs_s.split(",") if x.strip()]:
                    if rf not in known:
                        orph += 1
                        issues.add("orphan_reference")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "resource_count": len(parsed),
            "orphan_refs": orph,
            "findings": flist,
            "bundle_ok": not flist,
        }

    def fn_render_fhr_dei(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["bundle_raw"]
        if not isinstance(raw, str) or not raw.strip():
            return u.inv(tid, "bad_input")
        bad_z3 = {"036", "059", "102", "203", "556", "692", "821", "823", "830", "831", "878", "879", "884", "890", "893"}
        direct_keys = ("name", "telecom", "email", "phone", "ssn", "mrn", "identifier.value")
        pairs = [x.strip() for x in raw.split("|") if x.strip()]
        if not pairs:
            return u.inv(tid, "bad_input")
        leaks = 0
        issues = set()
        for p in pairs:
            if "=" not in p:
                return u.inv(tid, "bad_input")
            path, val = p.split("=", 1)
            path, val = path.strip(), val.strip()
            if not path:
                return u.inv(tid, "bad_input")
            plo = path.lower()
            if any(plo.endswith(dk) for dk in direct_keys):
                if val and val.upper() != "REDACTED":
                    leaks += 1
                    issues.add("direct_identifier_phi")
            elif plo.endswith("birthdate") or plo.endswith("effectivedatetime"):
                if len(val) >= 10 and val[4] == "-" and val[7] == "-" and u.digits(val[:4]):
                    leaks += 1
                    issues.add("full_date_phi")
                elif plo.endswith("birthdate") and len(val) == 4 and u.digits(val) and int(val) <= 1936:
                    leaks += 1
                    issues.add("age_over_89_phi")
            elif plo.endswith("postalcode"):
                digits = "".join(c for c in val if "0" <= c <= "9")
                if len(digits) >= 5:
                    leaks += 1
                    issues.add("full_zip_phi")
                elif len(digits) == 3 and digits in bad_z3:
                    leaks += 1
                    issues.add("restricted_zip3_phi")
            else:
                has_ssn = False
                for idx in range(len(val) - 10):
                    seg = val[idx:idx + 11]
                    if seg[3] == "-" and seg[6] == "-" and u.digits(seg[:3] + seg[4:6] + seg[7:]):
                        has_ssn = True
                        break
                has_email = "@" in val and "." in val.split("@", 1)[1]
                if has_ssn or has_email:
                    leaks += 1
                    issues.add("freetext_phi_pattern")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": len(pairs),
            "phi_leaks": leaks,
            "findings": flist,
            "safe_harbor": not flist,
        }

    def fn_render_fhr_dgr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["graph_raw"]
        if not isinstance(raw, str) or not raw.strip():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in raw.split("|") if x.strip()]
        if not recs:
            return u.inv(tid, "bad_input")
        reports = []
        obs_status = {}
        obs_spec = []
        spec_status = {}
        seen = set()
        for rec in recs:
            parts = [p.strip() for p in rec.split(";") if p.strip()]
            if not parts or "/" not in parts[0]:
                return u.inv(tid, "bad_input")
            head = parts[0]
            if head in seen:
                return u.inv(tid, "bad_input")
            seen.add(head)
            rtype, rid = head.split("/", 1)
            if not rid:
                return u.inv(tid, "bad_input")
            kv = {}
            for p in parts[1:]:
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip().lower()] = v.strip()
            st = kv.get("status", "").lower()
            if rtype == "DiagnosticReport":
                if st not in ("final", "preliminary", "amended"):
                    return u.inv(tid, "bad_input")
                res = [x.strip() for x in kv.get("results", "").split(",") if x.strip()]
                sps = [x.strip() for x in kv.get("specimens", "").split(",") if x.strip()]
                reports.append((head, st, res, sps))
            elif rtype == "Observation":
                if st not in ("final", "preliminary", "amended"):
                    return u.inv(tid, "bad_input")
                obs_status[head] = st
                if kv.get("specimen"):
                    obs_spec.append(kv["specimen"])
            elif rtype == "Specimen":
                if st not in ("available", "unavailable"):
                    return u.inv(tid, "bad_input")
                spec_status[head] = st
            else:
                return u.inv(tid, "bad_input")
        if not reports:
            return u.inv(tid, "bad_input")
        total_refs = 0
        dang = 0
        issues = set()
        for _, rst, res, sps in reports:
            for r in res:
                total_refs += 1
                if r not in obs_status:
                    dang += 1
                    issues.add("dangling_result_ref")
                elif rst == "final" and obs_status[r] != "final":
                    issues.add("preliminary_obs_in_final_report")
            for s in sps:
                total_refs += 1
                if s not in spec_status:
                    dang += 1
                    issues.add("dangling_specimen_ref")
                elif spec_status[s] != "available":
                    issues.add("unavailable_specimen")
        for s in obs_spec:
            total_refs += 1
            if s not in spec_status:
                dang += 1
                issues.add("dangling_specimen_ref")
            elif spec_status[s] != "available":
                issues.add("unavailable_specimen")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "report_count": len(reports),
            "ref_count": total_refs,
            "dangling_refs": dang,
            "findings": flist,
            "graph_ok": not flist,
        }

    def fn_render_fhr_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["doc_raw"]
        lim = u.int_in(d["max_bytes"], 1, 10000000)
        if not isinstance(raw, str) or not raw.strip() or lim is None:
            return u.inv(tid, "bad_input")
        ok_mimes = {
            "application/pdf", "text/plain", "text/xml", "application/xml",
            "image/png", "image/jpeg", "application/dicom",
        }
        recs = [x.strip() for x in raw.split("|") if x.strip()]
        if not recs:
            return u.inv(tid, "bad_input")
        h_fail = 0
        over = 0
        issues = set()
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                p = part.strip()
                if not p:
                    continue
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip().lower()] = v.strip()
            if not kv.get("id") or "mime" not in kv or "sha256" not in kv or "payload" not in kv:
                return u.inv(tid, "bad_input")
            sh = kv["sha256"].lower()
            if len(sh) != 64 or any(c not in "0123456789abcdef" for c in sh):
                return u.inv(tid, "bad_input")
            if kv["mime"].lower() not in ok_mimes:
                issues.add("disallowed_mime")
            pb = kv["payload"].encode("utf-8")
            if len(pb) > lim:
                over += 1
                issues.add("exceeds_max_bytes")
            if hashlib.sha256(pb).hexdigest() != sh:
                h_fail += 1
                issues.add("hash_mismatch")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_count": len(recs),
            "hash_fail": h_fail,
            "over_limit": over,
            "findings": flist,
            "clean_att": not flist,
        }

    def fn_render_fhr_enc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["enc_raw"]
        if not isinstance(raw, str) or not raw.strip():
            return u.inv(tid, "bad_input")
        def parse_m(ts):
            if len(ts) != 17 or ts[4] != "-" or ts[7] != "-" or ts[10] != "T" or ts[13] != ":" or ts[16] != "Z":
                return None
            try:
                dt = datetime.datetime(int(ts[:4]), int(ts[5:7]), int(ts[8:10]), int(ts[11:13]), int(ts[14:16]), tzinfo=datetime.timezone.utc)
                return int(dt.timestamp()) // 60
            except ValueError:
                return None
        recs = [x.strip() for x in raw.split("|") if x.strip()]
        enc_p = None
        subs = []
        for rec in recs:
            parts = [p.strip() for p in rec.split(";") if p.strip()]
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            kind = parts[0]
            kv = {}
            for p in parts[1:]:
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip().lower()] = v.strip()
            s_m = parse_m(kv.get("start", ""))
            e_m = parse_m(kv.get("end", ""))
            if s_m is None or e_m is None:
                return u.inv(tid, "bad_input")
            if kind == "Encounter":
                if enc_p is not None or e_m < s_m:
                    return u.inv(tid, "bad_input")
                enc_p = (s_m, e_m)
            elif kind.startswith("Location/") or kind.startswith("Practitioner/"):
                subs.append((s_m, e_m))
            else:
                return u.inv(tid, "bad_input")
        if enc_p is None or not subs:
            return u.inv(tid, "bad_input")
        es, ee = enc_p
        breach = 0
        issues = set()
        for ss, se in subs:
            if se < ss:
                breach += 1
                issues.add("inverted_sub_period")
            elif ss < es or se > ee:
                breach += 1
                issues.add("outside_encounter_period")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "enc_mins": ee - es,
            "sub_count": len(subs),
            "breach_count": breach,
            "findings": flist,
            "contained": not flist,
        }

    RENDER_FNS = {
        "med-fhir-da-vinci-pdex-payer-data": fn_render_fhr_pdx,
        "med-fhir-deid-redaction-profile": fn_render_fhr_dei,
        "med-fhir-diagnosticreport-graph": fn_render_fhr_dgr,
        "med-fhir-documentreference-binary": fn_render_fhr_doc,
        "med-fhir-encounter-period-containment": fn_render_fhr_enc,
    }
    return RENDER_FNS


def _init_b3():
    import hashlib

    ROUTES = {
        "fhr_xht": "med-fhir-narrative-div-xhtml-lint",
        "fhr_obs": "med-fhir-observation-ucum-absent",
        "fhr_opo": "med-fhir-operationoutcome-triage",
        "fhr_prv": "med-fhir-provenance-signature-verify",
        "fhr_qst": "med-fhir-questionnaire-enablewhen",
    }

    def fn_render_fhr_xht(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        xhtml = d["xhtml_raw"]
        if not isinstance(xhtml, str) or "<div" not in xhtml.lower() or "</div>" not in xhtml.lower():
            return u.inv(tid, "bad_input")
        tags = _scan_xml_tags(xhtml)
        if tags is None:
            return u.inv(tid, "bad_input")
        banned_tags = {"script", "iframe", "object", "embed", "style", "link", "form"}
        tag_cnt = len(tags)
        sh = 0
        eh = 0
        has_ns = False
        first_div = False
        issues = set()
        for tn, attr_pairs in tags:
            if tn == "div" and not first_div:
                first_div = True
                for ak, av in attr_pairs:
                    if ak == "xmlns" and av.strip() == "http://www.w3.org/1999/xhtml":
                        has_ns = True
            if tn in banned_tags:
                sh += 1
                issues.add("disallowed_tag")
            for ak, av in attr_pairs:
                local_ak = ak.rsplit(":", 1)[-1]
                if local_ak.startswith("on") and len(local_ak) > 2:
                    eh += 1
                    issues.add("event_handler_attr")
                elif local_ak in ("href", "src"):
                    clean = "".join(c for c in av if ord(c) > 32).lower()
                    if clean.startswith("javascript:"):
                        eh += 1
                        issues.add("javascript_uri")
        if not first_div:
            return u.inv(tid, "bad_input")
        if not has_ns:
            issues.add("missing_xhtml_ns")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "tag_count": tag_cnt,
            "script_hits": sh,
            "evt_hits": eh,
            "findings": flist,
            "xhtml_safe": not flist,
        }

    def fn_render_fhr_obs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["obs_raw"]
        if not isinstance(raw, str) or not raw.strip():
            return u.inv(tid, "bad_input")
        ucum_units = {
            "mm[Hg]", "/min", "Cel", "[degF]", "kg", "cm",
            "mg/dL", "mmol/L", "g/dL", "%", "U/L", "mL/min", "10*3/uL",
        }
        dar_codes = {
            "unknown", "asked-unknown", "temp-unknown", "not-asked",
            "asked-declined", "masked", "not-applicable", "unsupported",
            "as-text", "error", "not-a-number", "negative-infinity",
            "positive-infinity", "not-performed", "not-permitted",
        }
        recs = [x.strip() for x in raw.split("|") if x.strip()]
        if not recs:
            return u.inv(tid, "bad_input")
        bad_u = 0
        both = 0
        issues = set()
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                p = part.strip()
                if not p:
                    continue
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip().lower()] = v.strip()
            if not kv.get("id") or kv.get("status", "").lower() not in ("final", "preliminary", "amended"):
                return u.inv(tid, "bad_input")
            val = kv.get("val", "")
            ab = kv.get("absent", "")
            if val and ab:
                both += 1
                issues.add("both_value_and_absent")
            elif not val and not ab:
                issues.add("missing_value_and_absent")
            if val:
                try:
                    float(val)
                except ValueError:
                    return u.inv(tid, "bad_input")
                sys_v = kv.get("sys", "").lower()
                if sys_v not in ("http://unitsofmeasure.org", "ucum"):
                    bad_u += 1
                    issues.add("non_ucum_system")
                if kv.get("unit", "") not in ucum_units:
                    bad_u += 1
                    issues.add("invalid_ucum_unit")
            if ab and ab.lower() not in dar_codes:
                issues.add("invalid_absent_reason")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "obs_count": len(recs),
            "bad_ucum": bad_u,
            "both_set": both,
            "findings": flist,
            "obs_ok": not flist,
        }

    def fn_render_fhr_opo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["outcome_raw"]
        if not isinstance(raw, str) or not raw.strip():
            return u.inv(tid, "bad_input")
        recs = [x.strip() for x in raw.split("|") if x.strip()]
        if not recs:
            return u.inv(tid, "bad_input")
        fc = 0
        ec = 0
        wc = 0
        issues = set()
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                p = part.strip()
                if not p:
                    continue
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip().lower()] = v.strip()
            sev = kv.get("sev", "").lower()
            code = kv.get("code", "")
            if sev not in ("fatal", "error", "warning", "information") or not code:
                return u.inv(tid, "bad_input")
            if not kv.get("path"):
                issues.add("missing_issue_path")
            if sev == "fatal":
                fc += 1
                issues.add("has_fatal")
            elif sev == "error":
                ec += 1
                issues.add("has_error")
            elif sev == "warning":
                wc += 1
        blk = fc + ec
        bps = u.div_he(blk * 10000, len(recs))
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "issue_count": len(recs),
            "fatal_c": fc,
            "err_c": ec,
            "warn_c": wc,
            "blocking": blk,
            "block_bps": bps,
            "findings": flist,
            "ingest_ok": not flist,
        }

    def fn_render_fhr_prv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["prov_raw"]
        if not isinstance(raw, str) or not raw.strip():
            return u.inv(tid, "bad_input")
        strong_algs = {"RS256", "RS384", "ES256", "ES384", "PS256"}
        b64u = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        recs = [x.strip() for x in raw.split("|") if x.strip()]
        if not recs:
            return u.inv(tid, "bad_input")
        ok_n = 0
        issues = set()
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                p = part.strip()
                if not p:
                    continue
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip().lower()] = v.strip()
            if not kv.get("id") or not all(k in kv for k in ("alg", "jws", "sha256", "payload")):
                return u.inv(tid, "bad_input")
            sh = kv["sha256"].lower()
            if len(sh) != 64 or any(c not in "0123456789abcdef" for c in sh):
                return u.inv(tid, "bad_input")
            rec_ok = True
            if kv["alg"] not in strong_algs:
                rec_ok = False
                issues.add("weak_or_banned_alg")
            jparts = kv["jws"].split(".")
            if len(jparts) != 3 or not jparts[0] or jparts[1] != "" or not jparts[2]:
                rec_ok = False
                issues.add("invalid_detached_jws")
            elif not (set(jparts[0]) <= b64u and set(jparts[2]) <= b64u):
                rec_ok = False
                issues.add("invalid_detached_jws")
            calc = hashlib.sha256(kv["payload"].encode("utf-8")).hexdigest()
            if calc != sh:
                rec_ok = False
                issues.add("digest_mismatch")
            if rec_ok:
                ok_n += 1
        bps = u.div_he(ok_n * 10000, len(recs))
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "sig_count": len(recs),
            "verified": ok_n,
            "ver_bps": bps,
            "findings": flist,
            "all_valid": not flist,
        }

    def fn_render_fhr_qst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qs, rs = d["q_raw"], d["r_raw"]
        if not isinstance(qs, str) or not isinstance(rs, str) or not qs.strip():
            return u.inv(tid, "bad_input")
        q_items = []
        q_ids = set()
        for rec in [x.strip() for x in qs.split("|") if x.strip()]:
            kv = {}
            for part in rec.split(";"):
                p = part.strip()
                if not p:
                    continue
                if "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                kv[k.strip().lower()] = v.strip()
            lid = kv.get("linkid", "")
            rq = kv.get("req", "0")
            if not lid or lid in q_ids or rq not in ("0", "1"):
                return u.inv(tid, "bad_input")
            q_ids.add(lid)
            q_items.append((lid, rq == "1", kv.get("ew", "")))
        if not q_items:
            return u.inv(tid, "bad_input")
        resp = {}
        bl = 0
        ce = 0
        issues = set()
        if rs.strip().lower() != "none":
            for rec in [x.strip() for x in rs.split("|") if x.strip()]:
                kv = {}
                for part in rec.split(";"):
                    p = part.strip()
                    if not p:
                        continue
                    if "=" not in p:
                        return u.inv(tid, "bad_input")
                    k, v = p.split("=", 1)
                    kv[k.strip().lower()] = v.strip()
                lid = kv.get("linkid", "")
                ans = kv.get("ans", "")
                if not lid:
                    return u.inv(tid, "bad_input")
                if lid not in q_ids:
                    bl += 1
                    issues.add("unknown_response_linkid")
                elif lid in resp:
                    bl += 1
                    issues.add("duplicate_response_linkid")
                else:
                    resp[lid] = ans
        for lid, is_req, ew in q_items:
            ans = resp.get(lid, "")
            if ew:
                if "=" not in ew:
                    return u.inv(tid, "bad_input")
                src_id, exp_v = ew.split("=", 1)
                if src_id not in q_ids:
                    ce += 1
                    issues.add("unknown_enablewhen_source")
                else:
                    enabled = resp.get(src_id, "") == exp_v
                    if (not enabled) and ans:
                        ce += 1
                        issues.add("answered_disabled_item")
                    elif enabled and is_req and not ans:
                        ce += 1
                        issues.add("missing_required_answer")
            else:
                if is_req and not ans:
                    ce += 1
                    issues.add("missing_required_answer")
        flist = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(q_items),
            "bad_link": bl,
            "cond_err": ce,
            "findings": flist,
            "form_ok": not flist,
        }

    RENDER_FNS = {
        "med-fhir-narrative-div-xhtml-lint": fn_render_fhr_xht,
        "med-fhir-observation-ucum-absent": fn_render_fhr_obs,
        "med-fhir-operationoutcome-triage": fn_render_fhr_opo,
        "med-fhir-provenance-signature-verify": fn_render_fhr_prv,
        "med-fhir-questionnaire-enablewhen": fn_render_fhr_qst,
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
