#!/usr/bin/env python3
"""Clean-room independent verifier for med-bloodbank-isbt128-barcode-parse."""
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

    def fn_check_bb_isbt(tid, d, u):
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
        n = u.int_in(d["units"], 1, 10**6)
        v = u.int_in(d["valid_isbt"], 0, 10**6)
        e = u.int_in(d["exp_cnt"], 0, 10**6)
        if any(x is None for x in (n, v, e)) or v > n or e > v:
            return u.inv(tid, "bad_input")
        good = v - e
        rate = rhe(10000 * good, n)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_u": good,
            "usable_bps": rate,
            "lot_ok": good == n,
        }

    def fn_check_bb_tie(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["open_u"], 0, 10**6)
        r = u.int_in(d["rcvd_u"], 0, 10**6)
        x = u.int_in(d["xfs_u"], 0, 10**6)
        w = u.int_in(d["waste_u"], 0, 10**6)
        t = u.int_in(d["ret_u"], 0, 10**6)
        c = u.int_in(d["close_u"], 0, 10**6)
        if any(v is None for v in (o, r, x, w, t, c)):
            return u.inv(tid, "bad_input")
        ins = r + o
        outs = t + w + x
        if outs > ins:
            return u.inv(tid, "bad_input")
        calc = ins - outs
        diff = c - calc
        return {
            "task_id": tid,
            "status": "valid",
            "exp_close": calc,
            "var_units": diff,
            "tied": c == calc,
        }

    def fn_check_cap_ecc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["ecc_xml"]
        if type(raw) is not str or "<ecc>" not in raw or "</ecc>" not in raw:
            return u.inv(tid, "bad_input")
        tags = _scan_xml_tags(raw)
        if tags is None:
            return u.inv(tid, "bad_input")
        rows = []
        keys = set()
        for local, attr_pairs in tags:
            if local != "q":
                continue
            am = {ak: av for ak, av in attr_pairs}
            c = am.get("ckey", "").strip()
            if not c or c in keys:
                return u.inv(tid, "bad_input")
            keys.add(c)
            r = am.get("req", "0").strip()
            if r not in ("0", "1"):
                return u.inv(tid, "bad_input")
            rows.append((c, r == "1", am.get("dep", "").strip(), am.get("ans", "").strip()))
        if not rows:
            return u.inv(tid, "bad_input")
        lookup = {c: a for c, _, _, a in rows}
        miss_r = 0
        bad_s = 0
        errs = set()
        for c, need_a, dep_s, val_a in rows:
            if dep_s:
                if "=" not in dep_s:
                    return u.inv(tid, "bad_input")
                pk, pv = dep_s.split("=", 1)
                if pk not in lookup:
                    bad_s += 1
                    errs.add("unknown_dep_ckey")
                else:
                    enabled = lookup[pk] == pv
                    if not enabled and val_a:
                        bad_s += 1
                        errs.add("answered_when_skipped")
                    elif enabled and need_a and not val_a:
                        miss_r += 1
                        errs.add("missing_required_item")
            else:
                if need_a and not val_a:
                    miss_r += 1
                    errs.add("missing_required_item")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(rows),
            "req_miss": miss_r,
            "skip_err": bad_s,
            "findings": out_e,
            "valid_ecc": len(out_e) == 0,
        }

    def fn_check_cas_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["cas_p1"], 10, 9999999)
        b = u.int_in(d["cas_p2"], 0, 99)
        c = u.int_in(d["chk_dig"], 0, 9)
        if any(v is None for v in (a, b, c)):
            return u.inv(tid, "bad_input")
        s = f"{a}{b:02d}"
        acc = sum(int(ch) * (i + 1) for i, ch in enumerate(reversed(s)))
        dig = acc % 10
        return {
            "task_id": tid,
            "status": "valid",
            "exp_dig": dig,
            "valid_cas": c == dig,
        }

    def fn_check_ccda_ct(tid, d, u):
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
        m = u.int_in(d["members"], 1, 1000)
        v = u.int_in(d["valid_npi"], 0, 1000)
        b = u.int_in(d["bad_dates"], 0, 1000)
        if any(x is None for x in (m, v, b)) or v > m or b > m:
            return u.inv(tid, "bad_input")
        miss_n = m - v
        rate = rhe(10000 * v, m)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_npi": miss_n,
            "npi_bps": rate,
            "team_ok": (miss_n + b) == 0,
        }

    CHECK_FNS = {
        "med-bloodbank-isbt128-barcode-parse": fn_check_bb_isbt,
        "med-bloodbank-unit-conservation-tie": fn_check_bb_tie,
        "med-cap-ecc-ckey-xml-skip-lint": fn_check_cap_ecc,
        "med-cas-registry-number-checksum": fn_check_cas_chk,
        "med-ccda-care-team-npi-role-check": fn_check_ccda_ct,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "fq_q30": "med-fastq-phred-q30-paired-check",
        "fda_te": "med-fda-orange-book-te-code-join",
        "fda_spl": "med-fda-spl-dailymed-xml-metadata",
        "fda_uni": "med-fda-unii-10char-registry-join",
        "fhr_aud": "med-fhir-auditevent-balp-atna-lint",
    }

    def fn_check_fq_q30(tid, d, u):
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
        a = u.int_in(d["r1_reads"], 1, 10**9)
        b = u.int_in(d["r2_reads"], 1, 10**9)
        q = u.int_in(d["q30_bases"], 0, 10**12)
        t = u.int_in(d["tot_bases"], 1, 10**12)
        if any(x is None for x in (a, b, q, t)) or q > t:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * q, t)
        eq = a - b == 0
        return {
            "task_id": tid,
            "status": "valid",
            "q30_bps": rate,
            "mate_parity": eq,
            "qc_pass": eq and (not (rate < 8500)),
        }

    def fn_check_fda_te(tid, d, u):
        def he(n, q):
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
        n = u.int_in(d["drugs"], 1, 10**6)
        a = u.int_in(d["ab_cnt"], 0, 10**6)
        b = u.int_in(d["bx_cnt"], 0, 10**6)
        if any(v is None for v in (n, a, b)) or b + a > n:
            return u.inv(tid, "bad_input")
        rem = n - (a + b)
        rate = he(10000 * a, n)
        return {
            "task_id": tid,
            "status": "valid",
            "other_cnt": rem,
            "ab_bps": rate,
            "all_sub": n - a == 0,
        }

    def fn_check_fda_spl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["spl_xml"]
        if type(raw) is not str or "<spl>" not in raw or "</spl>" not in raw:
            return u.inv(tid, "bad_input")
        tags = _scan_xml_tags(raw)
        if tags is None:
            return u.inv(tid, "bad_input")
        seen = 0
        ndc_s = ""
        rx_s = ""
        sched = "NONE"
        a_cnt = 0
        i_cnt = 0
        errs = set()
        for tag, attr_pairs in tags:
            if tag == "spl":
                continue
            seen += 1
            am = {ak: av for ak, av in attr_pairs}
            if tag == "code":
                sy = am.get("system", "").lower()
                cd = am.get("code", "").strip()
                if sy == "ndc":
                    ndc_s = cd
                elif sy == "rxcui":
                    rx_s = cd
            elif tag == "dea":
                dc = am.get("code", "").strip().upper()
                if dc in ("NONE", "CI", "CII", "CIII", "CIV", "CV"):
                    sched = dc
                else:
                    errs.add("invalid_dea")
            elif tag == "ing":
                ro = am.get("role", "").strip().upper()
                nm = am.get("name", "").strip()
                if not nm:
                    return u.inv(tid, "bad_input")
                if ro in ("ACTIB", "ACTIM", "ACTIR"):
                    a_cnt += 1
                elif ro == "IACT":
                    i_cnt += 1
                else:
                    return u.inv(tid, "bad_input")
        if seen == 0:
            return u.inv(tid, "bad_input")
        norm_ndc = ""
        if not ndc_s:
            errs.add("missing_ndc")
        else:
            ps = ndc_s.split("-")
            if len(ps) == 3 and u.digits(ps[0]) and u.digits(ps[1]) and u.digits(ps[2]):
                l0, l1, l2 = len(ps[0]), len(ps[1]), len(ps[2])
                if (l0, l1, l2) == (4, 4, 2):
                    norm_ndc = f"0{ps[0]}{ps[1]}{ps[2]}"
                elif (l0, l1, l2) == (5, 3, 2):
                    norm_ndc = f"{ps[0]}0{ps[1]}{ps[2]}"
                elif (l0, l1, l2) == (5, 4, 1):
                    norm_ndc = f"{ps[0]}{ps[1]}0{ps[2]}"
                elif (l0, l1, l2) == (5, 4, 2):
                    norm_ndc = f"{ps[0]}{ps[1]}{ps[2]}"
                else:
                    errs.add("invalid_ndc")
            else:
                errs.add("invalid_ndc")
        norm_rx = ""
        if not rx_s:
            errs.add("missing_rxcui")
        elif u.digits(rx_s) and 1 <= len(rx_s) <= 8:
            norm_rx = rx_s
        else:
            errs.add("invalid_rxcui")
        if a_cnt == 0:
            errs.add("missing_active_ingredient")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "ndc11": norm_ndc,
            "rxcui": norm_rx,
            "dea_schedule": sched,
            "active_ing": a_cnt,
            "inactive_ing": i_cnt,
            "findings": out_e,
            "spl_clean": len(out_e) == 0,
        }

    def fn_check_fda_uni(tid, d, u):
        def he(n, q):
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
        s = u.int_in(d["substances"], 1, 10**6)
        v = u.int_in(d["valid_unii"], 0, 10**6)
        k = u.int_in(d["unlinked"], 0, 10**6)
        if any(x is None for x in (s, v, k)) or v > s or k > v:
            return u.inv(tid, "bad_input")
        ok_n = v - k
        rate = he(10000 * ok_n, s)
        return {
            "task_id": tid,
            "status": "valid",
            "linked": ok_n,
            "link_bps": rate,
            "reg_clean": s - ok_n == 0,
        }

    def fn_check_fhr_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["audit_raw"]
        if type(src) is not str or not src.strip():
            return u.inv(tid, "bad_input")
        def chk_ts(s):
            if len(s) != 20 or s[10] != "T" or s[-1] != "Z" or s[4] != "-" or s[7] != "-" or s[13] != ":" or s[16] != ":":
                return False
            if not (u.digits(s[:4]) and u.digits(s[5:7]) and u.digits(s[8:10]) and u.digits(s[11:13]) and u.digits(s[14:16]) and u.digits(s[17:19])):
                return False
            yr, m, day = int(s[:4]), int(s[5:7]), int(s[8:10])
            hh, mm, ss = int(s[11:13]), int(s[14:16]), int(s[17:19])
            if m < 1 or m > 12 or hh > 23 or mm > 59 or ss > 59:
                return False
            leap = (yr % 4 == 0 and yr % 100 != 0) or (yr % 400 == 0)
            cap = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[m - 1]
            return 1 <= day <= cap
        rows = [x.strip() for x in src.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        good_n = 0
        fail_n = 0
        errs = set()
        for row in rows:
            am = {}
            for seg in row.split(";"):
                sg = seg.strip()
                if not sg:
                    continue
                ei = sg.find("=")
                if ei <= 0:
                    return u.inv(tid, "bad_input")
                am[sg[:ei].strip().lower()] = sg[ei + 1:].strip()
            if not am.get("id"):
                return u.inv(tid, "bad_input")
            bad = False
            ac = am.get("action", "").upper()
            if ac not in ("C", "R", "U", "D", "E"):
                bad = True
                errs.add("invalid_action")
            oc = am.get("outcome", "")
            if oc not in ("0", "4", "8", "12"):
                bad = True
                errs.add("invalid_outcome")
            elif oc != "0":
                fail_n += 1
                errs.add("failure_outcome")
            if not chk_ts(am.get("recorded", "")):
                bad = True
                errs.add("invalid_recorded")
            if not am.get("agent"):
                bad = True
                errs.add("missing_agent")
            if not am.get("source"):
                bad = True
                errs.add("missing_source")
            if ac in ("C", "R", "U", "D") and not am.get("entity"):
                bad = True
                errs.add("missing_entity")
            if not bad:
                good_n += 1
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": len(rows),
            "valid_events": good_n,
            "fail_outcomes": fail_n,
            "findings": out_e,
            "alert_sec": len(out_e) > 0,
        }

    CHECK_FNS = {
        "med-fastq-phred-q30-paired-check": fn_check_fq_q30,
        "med-fda-orange-book-te-code-join": fn_check_fda_te,
        "med-fda-spl-dailymed-xml-metadata": fn_check_fda_spl,
        "med-fda-unii-10char-registry-join": fn_check_fda_uni,
        "med-fhir-auditevent-balp-atna-lint": fn_check_fhr_aud,
    }
    return CHECK_FNS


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

    def fn_check_fhr_pdx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["bundle_raw"]
        if type(src) is not str or not src.strip():
            return u.inv(tid, "bad_input")
        pdex_ok = frozenset((
            "Patient", "Coverage", "ExplanationOfBenefit", "Condition",
            "Observation", "MedicationDispense", "Encounter",
            "AllergyIntolerance", "Procedure", "Immunization",
            "Organization", "Practitioner",
        ))
        rows = [s.strip() for s in src.split("|") if s.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        items = []
        idx_set = set()
        pt_set = set()
        errs = set()
        for row in rows:
            am = {}
            for seg in row.split(";"):
                sg = seg.strip()
                if not sg:
                    continue
                ei = sg.find("=")
                if ei <= 0:
                    return u.inv(tid, "bad_input")
                am[sg[:ei].strip().lower()] = sg[ei + 1:].strip()
            tp = am.get("type", "")
            idv = am.get("id", "")
            if not tp or not idv:
                return u.inv(tid, "bad_input")
            full = f"{tp}/{idv}"
            if full in idx_set:
                return u.inv(tid, "bad_input")
            idx_set.add(full)
            if tp not in pdex_ok:
                errs.add("unsupported_resource_type")
            if tp == "Patient":
                pt_set.add(full)
            items.append((tp, am.get("patient", ""), am.get("refs", "")))
        if not pt_set:
            errs.add("missing_patient")
        bad_ref = 0
        for tp, pr, rs in items:
            if tp not in ("Patient", "Organization", "Practitioner"):
                if not pr:
                    errs.add("missing_patient_ref")
                elif pr not in pt_set:
                    bad_ref += 1
                    errs.add("orphan_reference")
            if rs:
                for tk in rs.split(","):
                    t = tk.strip()
                    if t and t not in idx_set:
                        bad_ref += 1
                        errs.add("orphan_reference")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "resource_count": len(items),
            "orphan_refs": bad_ref,
            "findings": out_e,
            "bundle_ok": len(out_e) == 0,
        }

    def fn_check_fhr_dei(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["bundle_raw"]
        if type(src) is not str or not src.strip():
            return u.inv(tid, "bad_input")
        rz3 = frozenset(("036", "059", "102", "203", "556", "692", "821", "823", "830", "831", "878", "879", "884", "890", "893"))
        d_end = ("name", "telecom", "email", "phone", "ssn", "mrn", "identifier.value")
        rows = [x.strip() for x in src.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        n_leak = 0
        errs = set()
        for row in rows:
            ei = row.find("=")
            if ei <= 0:
                return u.inv(tid, "bad_input")
            k = row[:ei].strip()
            v = row[ei + 1:].strip()
            if not k:
                return u.inv(tid, "bad_input")
            kl = k.lower()
            if any(kl.endswith(suf) for suf in d_end):
                if v and v.upper() != "REDACTED":
                    n_leak += 1
                    errs.add("direct_identifier_phi")
            elif kl.endswith("birthdate") or kl.endswith("effectivedatetime"):
                if len(v) >= 10 and v[4] == "-" and v[7] == "-" and u.digits(v[:4]):
                    n_leak += 1
                    errs.add("full_date_phi")
                elif kl.endswith("birthdate") and len(v) == 4 and u.digits(v) and int(v) <= 1936:
                    n_leak += 1
                    errs.add("age_over_89_phi")
            elif kl.endswith("postalcode"):
                dg = [c for c in v if "0" <= c <= "9"]
                if len(dg) >= 5:
                    n_leak += 1
                    errs.add("full_zip_phi")
                elif len(dg) == 3 and "".join(dg) in rz3:
                    n_leak += 1
                    errs.add("restricted_zip3_phi")
            else:
                ssn_hit = False
                for j in range(max(0, len(v) - 10)):
                    s = v[j:j + 11]
                    if len(s) == 11 and s[3] == "-" and s[6] == "-" and u.digits(s[:3]) and u.digits(s[4:6]) and u.digits(s[7:]):
                        ssn_hit = True
                        break
                at_i = v.find("@")
                em_hit = at_i > 0 and "." in v[at_i + 1:]
                if ssn_hit or em_hit:
                    n_leak += 1
                    errs.add("freetext_phi_pattern")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": len(rows),
            "phi_leaks": n_leak,
            "findings": out_e,
            "safe_harbor": len(out_e) == 0,
        }

    def fn_check_fhr_dgr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["graph_raw"]
        if type(src) is not str or not src.strip():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in src.split("|") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        rpts = []
        obs_m = {}
        o_sp = []
        sp_m = {}
        uniq = set()
        for row in rows:
            segs = [s.strip() for s in row.split(";") if s.strip()]
            if not segs or "/" not in segs[0]:
                return u.inv(tid, "bad_input")
            nid = segs[0]
            if nid in uniq:
                return u.inv(tid, "bad_input")
            uniq.add(nid)
            tp, local = nid.split("/", 1)
            if not local:
                return u.inv(tid, "bad_input")
            am = {}
            for sg in segs[1:]:
                ei = sg.find("=")
                if ei <= 0:
                    return u.inv(tid, "bad_input")
                am[sg[:ei].strip().lower()] = sg[ei + 1:].strip()
            st = am.get("status", "").lower()
            if tp == "DiagnosticReport":
                if st not in ("final", "preliminary", "amended"):
                    return u.inv(tid, "bad_input")
                rl = [x.strip() for x in am.get("results", "").split(",") if x.strip()]
                sl = [x.strip() for x in am.get("specimens", "").split(",") if x.strip()]
                rpts.append((st, rl, sl))
            elif tp == "Observation":
                if st not in ("final", "preliminary", "amended"):
                    return u.inv(tid, "bad_input")
                obs_m[nid] = st
                if am.get("specimen"):
                    o_sp.append(am["specimen"])
            elif tp == "Specimen":
                if st not in ("available", "unavailable"):
                    return u.inv(tid, "bad_input")
                sp_m[nid] = st
            else:
                return u.inv(tid, "bad_input")
        if not rpts:
            return u.inv(tid, "bad_input")
        n_ref = 0
        n_dang = 0
        errs = set()
        for rst, rl, sl in rpts:
            for r in rl:
                n_ref += 1
                if r not in obs_m:
                    n_dang += 1
                    errs.add("dangling_result_ref")
                elif rst == "final" and obs_m[r] != "final":
                    errs.add("preliminary_obs_in_final_report")
            for s in sl:
                n_ref += 1
                if s not in sp_m:
                    n_dang += 1
                    errs.add("dangling_specimen_ref")
                elif sp_m[s] != "available":
                    errs.add("unavailable_specimen")
        for s in o_sp:
            n_ref += 1
            if s not in sp_m:
                n_dang += 1
                errs.add("dangling_specimen_ref")
            elif sp_m[s] != "available":
                errs.add("unavailable_specimen")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "report_count": len(rpts),
            "ref_count": n_ref,
            "dangling_refs": n_dang,
            "findings": out_e,
            "graph_ok": len(out_e) == 0,
        }

    def fn_check_fhr_doc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["doc_raw"]
        cap = u.int_in(d["max_bytes"], 1, 10000000)
        if type(src) is not str or not src.strip() or cap is None:
            return u.inv(tid, "bad_input")
        mimes = frozenset((
            "application/pdf", "text/plain", "text/xml", "application/xml",
            "image/png", "image/jpeg", "application/dicom",
        ))
        hchars = frozenset("0123456789abcdef")
        rows = [r.strip() for r in src.split("|") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        hf = 0
        ol = 0
        errs = set()
        for row in rows:
            am = {}
            for seg in row.split(";"):
                sg = seg.strip()
                if not sg:
                    continue
                ei = sg.find("=")
                if ei <= 0:
                    return u.inv(tid, "bad_input")
                am[sg[:ei].strip().lower()] = sg[ei + 1:].strip()
            if not am.get("id") or not all(k in am for k in ("mime", "sha256", "payload")):
                return u.inv(tid, "bad_input")
            dg = am["sha256"].lower()
            if len(dg) != 64 or not (set(dg) <= hchars):
                return u.inv(tid, "bad_input")
            if am["mime"].lower() not in mimes:
                errs.add("disallowed_mime")
            raw_b = am["payload"].encode("utf-8")
            if len(raw_b) > cap:
                ol += 1
                errs.add("exceeds_max_bytes")
            if hashlib.sha256(raw_b).hexdigest() != dg:
                hf += 1
                errs.add("hash_mismatch")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_count": len(rows),
            "hash_fail": hf,
            "over_limit": ol,
            "findings": out_e,
            "clean_att": len(out_e) == 0,
        }

    def fn_check_fhr_enc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["enc_raw"]
        if type(src) is not str or not src.strip():
            return u.inv(tid, "bad_input")
        def to_min(s):
            if len(s) != 17 or s[10] != "T" or s[-1] != "Z" or s[4] != "-" or s[7] != "-" or s[13] != ":":
                return None
            try:
                t = datetime.datetime(int(s[0:4]), int(s[5:7]), int(s[8:10]), int(s[11:13]), int(s[14:16]), tzinfo=datetime.timezone.utc)
                return int(t.timestamp()) // 60
            except ValueError:
                return None
        rows = [r.strip() for r in src.split("|") if r.strip()]
        main_w = None
        kids = []
        for row in rows:
            segs = [s.strip() for s in row.split(";") if s.strip()]
            if len(segs) != 3:
                return u.inv(tid, "bad_input")
            tag = segs[0]
            am = {}
            for sg in segs[1:]:
                ei = sg.find("=")
                if ei <= 0:
                    return u.inv(tid, "bad_input")
                am[sg[:ei].strip().lower()] = sg[ei + 1:].strip()
            a0 = to_min(am.get("start", ""))
            a1 = to_min(am.get("end", ""))
            if a0 is None or a1 is None:
                return u.inv(tid, "bad_input")
            if tag == "Encounter":
                if main_w is not None or a1 < a0:
                    return u.inv(tid, "bad_input")
                main_w = (a0, a1)
            elif tag.startswith("Location/") or tag.startswith("Practitioner/"):
                kids.append((a0, a1))
            else:
                return u.inv(tid, "bad_input")
        if main_w is None or not kids:
            return u.inv(tid, "bad_input")
        ms, me = main_w
        bad = 0
        errs = set()
        for ks, ke in kids:
            if ke < ks:
                bad += 1
                errs.add("inverted_sub_period")
            elif ks < ms or ke > me:
                bad += 1
                errs.add("outside_encounter_period")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "enc_mins": me - ms,
            "sub_count": len(kids),
            "breach_count": bad,
            "findings": out_e,
            "contained": len(out_e) == 0,
        }

    CHECK_FNS = {
        "med-fhir-da-vinci-pdex-payer-data": fn_check_fhr_pdx,
        "med-fhir-deid-redaction-profile": fn_check_fhr_dei,
        "med-fhir-diagnosticreport-graph": fn_check_fhr_dgr,
        "med-fhir-documentreference-binary": fn_check_fhr_doc,
        "med-fhir-encounter-period-containment": fn_check_fhr_enc,
    }
    return CHECK_FNS


def _init_b3():
    import hashlib

    ROUTES = {
        "fhr_xht": "med-fhir-narrative-div-xhtml-lint",
        "fhr_obs": "med-fhir-observation-ucum-absent",
        "fhr_opo": "med-fhir-operationoutcome-triage",
        "fhr_prv": "med-fhir-provenance-signature-verify",
        "fhr_qst": "med-fhir-questionnaire-enablewhen",
    }

    def fn_check_fhr_xht(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["xhtml_raw"]
        if type(raw) is not str:
            return u.inv(tid, "bad_input")
        rlo = raw.lower()
        if "<div" not in rlo or "</div>" not in rlo:
            return u.inv(tid, "bad_input")
        tags = _scan_xml_tags(raw)
        if tags is None:
            return u.inv(tid, "bad_input")
        bad_t = frozenset(("script", "iframe", "object", "embed", "style", "link", "form"))
        seen_t = len(tags)
        s_n = 0
        e_n = 0
        got_div = False
        ns_ok = False
        errs = set()
        for tn, attr_pairs in tags:
            if tn == "div" and not got_div:
                got_div = True
                for k, v in attr_pairs:
                    if k == "xmlns" and v.strip() == "http://www.w3.org/1999/xhtml":
                        ns_ok = True
            if tn in bad_t:
                s_n += 1
                errs.add("disallowed_tag")
            for k, v in attr_pairs:
                lk = k.rsplit(":", 1)[-1]
                if len(lk) > 2 and lk.startswith("on"):
                    e_n += 1
                    errs.add("event_handler_attr")
                elif lk in ("href", "src"):
                    clean = "".join(c for c in v if ord(c) > 32).lower()
                    if clean.startswith("javascript:"):
                        e_n += 1
                        errs.add("javascript_uri")
        if not got_div:
            return u.inv(tid, "bad_input")
        if not ns_ok:
            errs.add("missing_xhtml_ns")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "tag_count": seen_t,
            "script_hits": s_n,
            "evt_hits": e_n,
            "findings": out_e,
            "xhtml_safe": len(out_e) == 0,
        }

    def fn_check_fhr_obs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["obs_raw"]
        if type(src) is not str or not src.strip():
            return u.inv(tid, "bad_input")
        u_set = frozenset((
            "mm[Hg]", "/min", "Cel", "[degF]", "kg", "cm",
            "mg/dL", "mmol/L", "g/dL", "%", "U/L", "mL/min", "10*3/uL",
        ))
        d_set = frozenset((
            "unknown", "asked-unknown", "temp-unknown", "not-asked",
            "asked-declined", "masked", "not-applicable", "unsupported",
            "as-text", "error", "not-a-number", "negative-infinity",
            "positive-infinity", "not-performed", "not-permitted",
        ))
        rows = [r.strip() for r in src.split("|") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        bu = 0
        bs = 0
        errs = set()
        for row in rows:
            am = {}
            for seg in row.split(";"):
                sg = seg.strip()
                if not sg:
                    continue
                ei = sg.find("=")
                if ei <= 0:
                    return u.inv(tid, "bad_input")
                am[sg[:ei].strip().lower()] = sg[ei + 1:].strip()
            if not am.get("id") or am.get("status", "").lower() not in ("final", "preliminary", "amended"):
                return u.inv(tid, "bad_input")
            v_s = am.get("val", "")
            a_s = am.get("absent", "")
            if v_s and a_s:
                bs += 1
                errs.add("both_value_and_absent")
            elif (not v_s) and (not a_s):
                errs.add("missing_value_and_absent")
            if v_s:
                try:
                    float(v_s)
                except ValueError:
                    return u.inv(tid, "bad_input")
                if am.get("sys", "").lower() not in ("http://unitsofmeasure.org", "ucum"):
                    bu += 1
                    errs.add("non_ucum_system")
                if am.get("unit", "") not in u_set:
                    bu += 1
                    errs.add("invalid_ucum_unit")
            if a_s and a_s.lower() not in d_set:
                errs.add("invalid_absent_reason")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "obs_count": len(rows),
            "bad_ucum": bu,
            "both_set": bs,
            "findings": out_e,
            "obs_ok": len(out_e) == 0,
        }

    def fn_check_fhr_opo(tid, d, u):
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
        src = d["outcome_raw"]
        if type(src) is not str or not src.strip():
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in src.split("|") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        n_f = 0
        n_e = 0
        n_w = 0
        errs = set()
        for row in rows:
            am = {}
            for seg in row.split(";"):
                sg = seg.strip()
                if not sg:
                    continue
                ei = sg.find("=")
                if ei <= 0:
                    return u.inv(tid, "bad_input")
                am[sg[:ei].strip().lower()] = sg[ei + 1:].strip()
            sv = am.get("sev", "").lower()
            cd = am.get("code", "")
            if sv not in ("fatal", "error", "warning", "information") or not cd:
                return u.inv(tid, "bad_input")
            if not am.get("path"):
                errs.add("missing_issue_path")
            if sv == "fatal":
                n_f += 1
                errs.add("has_fatal")
            elif sv == "error":
                n_e += 1
                errs.add("has_error")
            elif sv == "warning":
                n_w += 1
        hard = n_f + n_e
        rate = rhe(hard * 10000, len(rows))
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "issue_count": len(rows),
            "fatal_c": n_f,
            "err_c": n_e,
            "warn_c": n_w,
            "blocking": hard,
            "block_bps": rate,
            "findings": out_e,
            "ingest_ok": len(out_e) == 0,
        }

    def fn_check_fhr_prv(tid, d, u):
        def he(n, q):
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
        src = d["prov_raw"]
        if type(src) is not str or not src.strip():
            return u.inv(tid, "bad_input")
        ok_alg = frozenset(("RS256", "RS384", "ES256", "ES384", "PS256"))
        burl = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        hset = frozenset("0123456789abcdef")
        rows = [r.strip() for r in src.split("|") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        good = 0
        errs = set()
        for row in rows:
            am = {}
            for seg in row.split(";"):
                sg = seg.strip()
                if not sg:
                    continue
                ei = sg.find("=")
                if ei <= 0:
                    return u.inv(tid, "bad_input")
                am[sg[:ei].strip().lower()] = sg[ei + 1:].strip()
            if not am.get("id") or not all(k in am for k in ("alg", "jws", "sha256", "payload")):
                return u.inv(tid, "bad_input")
            dg = am["sha256"].lower()
            if len(dg) != 64 or not (set(dg) <= hset):
                return u.inv(tid, "bad_input")
            ok = True
            if am["alg"] not in ok_alg:
                ok = False
                errs.add("weak_or_banned_alg")
            ps = am["jws"].split(".")
            if len(ps) != 3 or len(ps[0]) == 0 or len(ps[1]) != 0 or len(ps[2]) == 0 or not (set(ps[0]) <= burl and set(ps[2]) <= burl):
                ok = False
                errs.add("invalid_detached_jws")
            if hashlib.sha256(am["payload"].encode("utf-8")).hexdigest() != dg:
                ok = False
                errs.add("digest_mismatch")
            if ok:
                good += 1
        rate = he(good * 10000, len(rows))
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "sig_count": len(rows),
            "verified": good,
            "ver_bps": rate,
            "findings": out_e,
            "all_valid": len(out_e) == 0,
        }

    def fn_check_fhr_qst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw_q, raw_r = d["q_raw"], d["r_raw"]
        if type(raw_q) is not str or type(raw_r) is not str or not raw_q.strip():
            return u.inv(tid, "bad_input")
        defs = []
        known = set()
        for row in [r.strip() for r in raw_q.split("|") if r.strip()]:
            am = {}
            for seg in row.split(";"):
                sg = seg.strip()
                if not sg:
                    continue
                ei = sg.find("=")
                if ei <= 0:
                    return u.inv(tid, "bad_input")
                am[sg[:ei].strip().lower()] = sg[ei + 1:].strip()
            lid = am.get("linkid", "")
            rv = am.get("req", "0")
            if not lid or lid in known or rv not in ("0", "1"):
                return u.inv(tid, "bad_input")
            known.add(lid)
            defs.append((lid, rv == "1", am.get("ew", "")))
        if not defs:
            return u.inv(tid, "bad_input")
        ans_m = {}
        bad_l = 0
        bad_c = 0
        errs = set()
        if raw_r.strip().lower() != "none":
            for row in [r.strip() for r in raw_r.split("|") if r.strip()]:
                am = {}
                for seg in row.split(";"):
                    sg = seg.strip()
                    if not sg:
                        continue
                    ei = sg.find("=")
                    if ei <= 0:
                        return u.inv(tid, "bad_input")
                    am[sg[:ei].strip().lower()] = sg[ei + 1:].strip()
                lid = am.get("linkid", "")
                val = am.get("ans", "")
                if not lid:
                    return u.inv(tid, "bad_input")
                if lid not in known:
                    bad_l += 1
                    errs.add("unknown_response_linkid")
                elif lid in ans_m:
                    bad_l += 1
                    errs.add("duplicate_response_linkid")
                else:
                    ans_m[lid] = val
        for lid, need, cond in defs:
            got = ans_m.get(lid, "")
            if cond:
                ci = cond.find("=")
                if ci <= 0:
                    return u.inv(tid, "bad_input")
                sk, sv = cond[:ci], cond[ci + 1:]
                if sk not in known:
                    bad_c += 1
                    errs.add("unknown_enablewhen_source")
                else:
                    on = ans_m.get(sk, "") == sv
                    if not on and got:
                        bad_c += 1
                        errs.add("answered_disabled_item")
                    elif on and need and not got:
                        bad_c += 1
                        errs.add("missing_required_answer")
            elif need and not got:
                bad_c += 1
                errs.add("missing_required_answer")
        out_e = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(defs),
            "bad_link": bad_l,
            "cond_err": bad_c,
            "findings": out_e,
            "form_ok": len(out_e) == 0,
        }

    CHECK_FNS = {
        "med-fhir-narrative-div-xhtml-lint": fn_check_fhr_xht,
        "med-fhir-observation-ucum-absent": fn_check_fhr_obs,
        "med-fhir-operationoutcome-triage": fn_check_fhr_opo,
        "med-fhir-provenance-signature-verify": fn_check_fhr_prv,
        "med-fhir-questionnaire-enablewhen": fn_check_fhr_qst,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Blood-bank ISBT 128 barcode strings (=, =%, &), >) to component/ABO/exp": "med-bloodbank-isbt128-barcode-parse",
  "Blood-bank inventory ledger (received - transfused - wasted - returned)": "med-bloodbank-unit-conservation-tie",
  "CAP electronic Cancer Checklist (eCC) CKey XML response & skip-logic lint": "med-cap-ecc-ckey-xml-skip-lint",
  "Pharmacy/toxicology chemical CAS Registry Number check-digit validator": "med-cas-registry-number-checksum",
  "C-CDA Care Team organizer member NPI, NUCC taxonomy & participation dates": "med-ccda-care-team-npi-role-check",
  "Paired-end FASTQ R1/R2 files to Phred+33/64 check, Q20/Q30 & mate parity": "med-fastq-phred-q30-paired-check",
  "Pharmacy generic substitution table vs FDA Orange Book TE-code (AB/AP/BX)": "med-fda-orange-book-te-code-join",
  "FDA DailyMed SPL XML product label to NDC, RXCUI, DEA schedule & ingredients": "med-fda-spl-dailymed-xml-metadata",
  "FDA UNII 10-character alphanumeric substance ID validator & SPL linkage": "med-fda-unii-10char-registry-join",
  "FHIR R4 AuditEvent BALP/ATNA security-log schema & outcome validator": "med-fhir-auditevent-balp-atna-lint",
  "Da Vinci PDex Patient-Access FHIR Bundle claims/clinical resource check": "med-fhir-da-vinci-pdex-payer-data",
  "FHIR R4 Patient/Observation Bundle after de-id vs Safe Harbor scrub lint": "med-fhir-deid-redaction-profile",
  "FHIR R4 DiagnosticReport + Observation + Specimen reference graph audit": "med-fhir-diagnosticreport-graph",
  "FHIR R4 DocumentReference + Binary attachment hash & MIME size validator": "med-fhir-documentreference-binary",
  "FHIR R4 Encounter + Location + Practitioner period containment validator": "med-fhir-encounter-period-containment",
  "FHIR DomainResource text.div XHTML safety & script/event-handler scrub": "med-fhir-narrative-div-xhtml-lint",
  "FHIR R4 Observation vital/lab JSON UCUM & dataAbsentReason exclusivity": "med-fhir-observation-ucum-absent",
  "FHIR OperationOutcome batch ingestion error JSON to severity/path table": "med-fhir-operationoutcome-triage",
  "FHIR R4 Provenance.signature JWS detached payload digest integrity audit": "med-fhir-provenance-signature-verify",
  "FHIR R4 Questionnaire + QuestionnaireResponse linkId & enableWhen audit": "med-fhir-questionnaire-enablewhen"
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
