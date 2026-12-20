#!/usr/bin/env python3
"""Deterministic renderer for leg-dpia-trigger-screener."""
from __future__ import annotations

class _SplitRes:
    def __init__(self, scheme: str, netloc: str, path: str, query: str, fragment: str):
        self.scheme = scheme
        self.netloc = netloc
        self.path = path
        self.query = query
        self.fragment = fragment

    @property
    def hostname(self) -> str | None:
        nl = self.netloc
        if "@" in nl:
            nl = nl.rsplit("@", 1)[1]
        if not nl:
            return None
        if nl.startswith("["):
            end = nl.find("]")
            if end == -1:
                return None
            return nl[1:end].lower()
        host = nl.split(":", 1)[0].lower()
        return host or None

    @property
    def port(self) -> int | None:
        nl = self.netloc
        if "@" in nl:
            nl = nl.rsplit("@", 1)[1]
        if nl.startswith("["):
            end = nl.find("]")
            if end == -1:
                return None
            rest = nl[end + 1:]
        else:
            if ":" not in nl:
                return None
            rest = nl[nl.find(":"):]
        if not rest.startswith(":"):
            return None
        p = rest[1:]
        if not p:
            return None
        if not p.isascii() or not p.isdigit():
            raise ValueError("bad port")
        v = int(p)
        if not (0 <= v <= 65535):
            raise ValueError("port out of range")
        return v

    @property
    def username(self) -> str | None:
        if "@" not in self.netloc:
            return None
        ui = self.netloc.rsplit("@", 1)[0]
        return ui.split(":", 1)[0]

    @property
    def password(self) -> str | None:
        if "@" not in self.netloc:
            return None
        ui = self.netloc.rsplit("@", 1)[0]
        return ui.split(":", 1)[1] if ":" in ui else None


def urlsplit(url: str) -> _SplitRes:
    if type(url) is not str:
        raise TypeError("url must be str")
    s = url
    fragment = ""
    if "#" in s:
        s, fragment = s.split("#", 1)
    query = ""
    if "?" in s:
        s, query = s.split("?", 1)
    scheme = ""
    idx = s.find(":")
    if idx > 0:
        cand = s[:idx]
        if cand[0].isalpha() and all(c.isalnum() or c in "+-." for c in cand):
            scheme = cand.lower()
            s = s[idx + 1:]
    netloc = ""
    if s.startswith("//"):
        rest = s[2:]
        slash = rest.find("/")
        if slash == -1:
            netloc, path = rest, ""
        else:
            netloc, path = rest[:slash], rest[slash:]
    else:
        path = s
    hostport = netloc.rsplit("@", 1)[1] if "@" in netloc else netloc
    if "[" in hostport or "]" in hostport:
        if not hostport.startswith("["):
            raise ValueError("Invalid IPv6 URL")
        end = hostport.find("]")
        if end == -1 or "[" in hostport[1:] or "]" in hostport[end + 1:]:
            raise ValueError("Invalid IPv6 URL")
        if end + 1 < len(hostport) and hostport[end + 1] != ":":
            raise ValueError("Invalid IPv6 URL")
    return _SplitRes(scheme, netloc, path, query, fragment)


class _PureUrlParse:
    urlsplit = staticmethod(urlsplit)


class _PureUrllib:
    parse = _PureUrlParse()


urllib = _PureUrllib()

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
  "leg-dpia-trigger-screener": "leg-dpia-trigger-screener",
  "leg-duplicate-definition-lint": "leg-duplicate-definition-lint",
  "leg-ediscovery-family-integrity": "leg-ediscovery-family-integrity",
  "leg-edrm-metadata-overlay-qa": "leg-edrm-metadata-overlay-qa",
  "leg-effective-term-chrono-lint": "leg-effective-term-chrono-lint",
  "leg-fre502d-clawback-packet": "leg-fre502d-clawback-packet",
  "leg-garnishment-ccpa-25pct-cap": "leg-garnishment-ccpa-25pct-cap",
  "leg-gdpr-art22-adms-appeal-log": "leg-gdpr-art22-adms-appeal-log",
  "leg-gdpr-dpo-conflict-check": "leg-gdpr-dpo-conflict-check",
  "leg-glba-safeguards-board-rpt": "leg-glba-safeguards-board-rpt",
  "leg-governing-law-venue-card": "leg-governing-law-venue-card",
  "leg-h1b-paf-wage-posting-qa": "leg-h1b-paf-wage-posting-qa",
  "leg-hipaa-accounting-disclose": "leg-hipaa-accounting-disclose",
  "leg-hipaa-breach-4factor-score": "leg-hipaa-breach-4factor-score",
  "leg-holdback-release-mapper": "leg-holdback-release-mapper",
  "leg-hr-employee-privacy-audit": "leg-hr-employee-privacy-audit",
  "leg-i9-timeliness-doclist-qa": "leg-i9-timeliness-doclist-qa",
  "leg-incorporated-policy-urls": "leg-incorporated-policy-urls",
  "leg-indemnification-parity-qa": "leg-indemnification-parity-qa",
  "leg-indemnity-defense-matrix": "leg-indemnity-defense-matrix"
}
REQ_FIELDS = {
  "leg-dpia-trigger-screener": [
    "profiling",
    "sensitive_data",
    "large_scale",
    "vulnerable_subjects",
    "new_tech"
  ],
  "leg-duplicate-definition-lint": [
    "main_text",
    "schedule_text"
  ],
  "leg-ediscovery-family-integrity": [
    "matter",
    "docs"
  ],
  "leg-edrm-metadata-overlay-qa": [
    "rows_csv"
  ],
  "leg-effective-term-chrono-lint": [
    "exec_date",
    "eff_date",
    "svc_start",
    "bill_start",
    "end_date",
    "term_months"
  ],
  "leg-fre502d-clawback-packet": [
    "clawback_ids",
    "volumes"
  ],
  "leg-garnishment-ccpa-25pct-cap": [
    "rows"
  ],
  "leg-gdpr-art22-adms-appeal-log": [
    "log"
  ],
  "leg-gdpr-dpo-conflict-check": [
    "role",
    "level",
    "top",
    "it",
    "mkt",
    "hr",
    "contact"
  ],
  "leg-glba-safeguards-board-rpt": [
    "risk",
    "vendors",
    "testing",
    "reco"
  ],
  "leg-governing-law-venue-card": [
    "state",
    "forum_type",
    "forum",
    "seat",
    "jury_waiver",
    "fee_shifting",
    "section_ref"
  ],
  "leg-h1b-paf-wage-posting-qa": [
    "offered",
    "prevailing",
    "filed",
    "notice_start",
    "notice_end",
    "paf_rows"
  ],
  "leg-hipaa-accounting-disclose": [
    "as_of",
    "disclosures"
  ],
  "leg-hipaa-breach-4factor-score": [
    "incident_date",
    "discovery_date",
    "residents",
    "encrypted",
    "f_phi",
    "f_actor",
    "f_acquired",
    "f_mitigated"
  ],
  "leg-holdback-release-mapper": [
    "contract_cents",
    "milestones"
  ],
  "leg-hr-employee-privacy-audit": [
    "categories",
    "retention_days",
    "automated_rights",
    "non_sale"
  ],
  "leg-i9-timeliness-doclist-qa": [
    "mode"
  ],
  "leg-incorporated-policy-urls": [
    "domain",
    "urls"
  ],
  "leg-indemnification-parity-qa": [
    "roster",
    "agreements"
  ],
  "leg-indemnity-defense-matrix": [
    "dir",
    "trig",
    "notice",
    "ctrl",
    "consent",
    "mitig"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-dpia-trigger-screener": [
    "large_scale",
    "new_tech",
    "profiling",
    "sensitive_data",
    "vulnerable_subjects"
  ],
  "leg-duplicate-definition-lint": [
    "main_text",
    "schedule_text"
  ],
  "leg-ediscovery-family-integrity": [
    "docs",
    "matter"
  ],
  "leg-edrm-metadata-overlay-qa": [
    "rows",
    "rows_csv"
  ],
  "leg-effective-term-chrono-lint": [
    "bill_start",
    "eff_date",
    "end_date",
    "exec_date",
    "svc_start",
    "term_months"
  ],
  "leg-fre502d-clawback-packet": [
    "clawback_ids",
    "volumes"
  ],
  "leg-garnishment-ccpa-25pct-cap": [
    "rows",
    "rows_csv"
  ],
  "leg-gdpr-art22-adms-appeal-log": [
    "log",
    "sla_days"
  ],
  "leg-gdpr-dpo-conflict-check": [
    "contact",
    "hr",
    "it",
    "level",
    "mkt",
    "role",
    "top"
  ],
  "leg-glba-safeguards-board-rpt": [
    "annual",
    "reco",
    "risk",
    "testing",
    "vendors"
  ],
  "leg-governing-law-venue-card": [
    "fee_shifting",
    "forum",
    "forum_type",
    "jury_waiver",
    "rules",
    "seat",
    "section_ref",
    "state"
  ],
  "leg-h1b-paf-wage-posting-qa": [
    "filed",
    "notice_end",
    "notice_start",
    "offered",
    "paf_csv",
    "paf_rows",
    "prevailing"
  ],
  "leg-hipaa-accounting-disclose": [
    "as_of",
    "disclosures",
    "disclosures_csv"
  ],
  "leg-hipaa-breach-4factor-score": [
    "discovery_date",
    "encrypted",
    "f_acquired",
    "f_actor",
    "f_mitigated",
    "f_phi",
    "incident_date",
    "residents"
  ],
  "leg-holdback-release-mapper": [
    "contract_cents",
    "milestones"
  ],
  "leg-hr-employee-privacy-audit": [
    "automated_rights",
    "categories",
    "non_sale",
    "retention_days"
  ],
  "leg-i9-timeliness-doclist-qa": [
    "mode",
    "rows",
    "rows_csv"
  ],
  "leg-incorporated-policy-urls": [
    "domain",
    "urls"
  ],
  "leg-indemnification-parity-qa": [
    "agreements",
    "note",
    "roster"
  ],
  "leg-indemnity-defense-matrix": [
    "consent",
    "ctrl",
    "dir",
    "mitig",
    "note",
    "notice",
    "trig"
  ]
}.items()}
CSV_MODES = {
  "leg-edrm-metadata-overlay-qa": [
    "rows",
    "rows_csv"
  ],
  "leg-garnishment-ccpa-25pct-cap": [
    "rows",
    "rows_csv"
  ],
  "leg-h1b-paf-wage-posting-qa": [
    "paf_rows",
    "paf_csv"
  ],
  "leg-hipaa-accounting-disclose": [
    "disclosures",
    "disclosures_csv"
  ]
}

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
    def fn_render_dpia(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("profiling", "sensitive_data", "large_scale", "vulnerable_subjects", "new_tech")
        missing = [k for k in keys if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        for k in keys:
            if type(d[k]) is not bool:
                return u.inv(tid, "bad_input")
        trig = [k for k in keys if d[k]]
        n = len(trig)
        return {"task_id": tid, "status": "valid", "trigger_count": n,
                "dpia_required": n >= 2, "triggered": trig}

    def fn_render_dup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("main_text", "schedule_text")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        for k in req:
            if not isinstance(d[k], str):
                return u.inv(tid, "bad_input")
        entries = []
        for k in req:
            for seg in d[k].split(";"):
                seg = seg.strip()
                if not seg:
                    continue
                if ":" not in seg:
                    return u.inv(tid, "bad_input")
                term, body = seg.split(":", 1)
                term, body = term.strip(), body.strip()
                if not term or not body:
                    return u.inv(tid, "bad_input")
                entries.append((term, body))
        terms = []
        for term, _ in entries:
            if term not in terms:
                terms.append(term)
        conflicts = []
        for term in sorted(terms):
            defs = []
            for t, body in entries:
                if t == term and body not in defs:
                    defs.append(body)
            if len(defs) > 1:
                conflicts.append({"term": term, "definitions": defs})
        return {"task_id": tid, "status": "valid", "conflict_count": len(conflicts), "conflicts": conflicts}

    def fn_render_edisc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("matter", "docs")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        if u.str_id(d["matter"]) is None:
            return u.inv(tid, "bad_input")
        docs = d["docs"]
        if not isinstance(docs, list) or not docs or len(docs) > 50:
            return u.inv(tid, "bad_input")

        def split_bates(s):
            i = len(s)
            while i > 0 and "0" <= s[i - 1] <= "9":
                i -= 1
            if i == len(s):
                return None
            return s[:i], int(s[i:])

        parsed = []
        for item in docs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            vals = []
            for k in ("b", "e", "ba", "ea", "p", "c"):
                if k not in item or u.str_id(item[k]) is None:
                    return u.inv(tid, "bad_input")
                vals.append(item[k])
            pb, pe, pba, pea = split_bates(vals[0]), split_bates(vals[1]), split_bates(vals[2]), split_bates(vals[3])
            if pb is None or pe is None or pba is None or pea is None:
                return u.inv(tid, "bad_input")
            parsed.append((vals[0], vals[1], vals[2], vals[3], pb, pe, pba, pea, vals[4], vals[5]))
        fams = {}
        for row in parsed:
            fams.setdefault(row[2], []).append(row)
        issues = []
        for ba_key in sorted(fams.keys()):
            group = fams[ba_key]
            ea0, p0, c0 = group[0][3], group[0][8], group[0][9]
            ea_varies = any(r[3] != ea0 for r in group)
            ordered = sorted(group, key=lambda r: (r[4][0], r[4][1]))
            ba_parts, ea_parts = split_bates(ba_key), split_bates(ea0)
            bounds_bad = (ba_parts is None or ea_parts is None or ordered[0][4] != ba_parts or ordered[-1][5] != ea_parts)
            if ea_varies or bounds_bad:
                issues.append({"code": "root_mismatch", "ba": ba_key})
            if any(r[8] != p0 or r[9] != c0 for r in group):
                issues.append({"code": "status_mismatch", "ba": ba_key})
            for i in range(1, len(ordered)):
                prev_epre, prev_enum = ordered[i - 1][5]
                cur_bpre, cur_bnum = ordered[i][4]
                if prev_epre != cur_bpre or prev_enum + 1 != cur_bnum:
                    issues.append({"code": "gap", "ba": ba_key})
                    break
        return {"task_id": tid, "status": "valid", "ok": not issues, "doc_count": len(docs),
                "issue_count": len(issues), "issues": issues}

    def fn_render_edrm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        has_csv = "rows_csv" in d and d["rows_csv"] is not None
        has_json = "rows" in d and d["rows"] is not None
        if not has_csv and not has_json:
            return u.need(tid, ["rows_csv"])
        H = ("beg", "end", "batt", "eatt", "cust", "sent", "hash", "conf", "seq", "ocr")
        if has_csv:
            raw = d["rows_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, H, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_input")
            csv_mode = True
        else:
            rows = d["rows"]
            if not isinstance(rows, list):
                return u.inv(tid, "bad_input")
            csv_mode = False
        if not isinstance(rows, list) or not rows or len(rows) > 50:
            return u.inv(tid, "bad_input")
        seen = []
        hexchars = "0123456789abcdefABCDEF"
        for row in rows:
            if csv_mode:
                if not isinstance(row, list) or len(row) != len(H):
                    return u.inv(tid, "bad_input")
                if u.csv_int(row[8], 1, 1000000) is None:
                    return u.inv(tid, "bad_input")
                if u.csv_bool(row[9]) is None:
                    return u.inv(tid, "bad_input")
                vals = row[:8]
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                for k in H:
                    if k not in row or row[k] is None:
                        return u.inv(tid, "bad_input")
                vals = []
                for k in H[:8]:
                    if not isinstance(row[k], str):
                        return u.inv(tid, "bad_input")
                    vals.append(row[k])
                if u.int_in(row["seq"], 1, 1000000) is None:
                    return u.inv(tid, "bad_input")
                if type(row["ocr"]) is not bool:
                    return u.inv(tid, "bad_input")
            for i in range(5):
                if not isinstance(vals[i], str) or not vals[i].strip():
                    return u.inv(tid, "bad_input")
            sent = vals[5]
            if not isinstance(sent, str) or len(sent) != 20 or sent[10] != "T" or sent[19] != "Z":
                return u.inv(tid, "bad_input")
            if u.parse_date(sent[:10]) is None or sent[13] != ":" or sent[16] != ":":
                return u.inv(tid, "bad_input")
            for idx in (11, 12, 14, 15, 17, 18):
                if not ("0" <= sent[idx] <= "9"):
                    return u.inv(tid, "bad_input")
            if int(sent[11:13]) > 23 or int(sent[14:16]) > 59 or int(sent[17:19]) > 59:
                return u.inv(tid, "bad_input")
            hv = vals[6]
            if not isinstance(hv, str) or len(hv) not in (32, 64):
                return u.inv(tid, "bad_input")
            for ch in hv:
                if ch not in hexchars:
                    return u.inv(tid, "bad_input")
            if vals[7] not in ("public", "confidential", "restricted", "privileged"):
                return u.inv(tid, "bad_input")
            pair = (vals[0], vals[1])
            if pair in seen:
                return u.inv(tid, "bad_input")
            seen.append(pair)
        return {"task_id": tid, "status": "valid", "row_count": len(rows), "ok": True}

    def fn_render_chrono(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("exec_date", "eff_date", "svc_start", "bill_start", "end_date", "term_months")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        dates = []
        for k in req[:5]:
            dt = u.parse_date(d[k])
            if dt is None:
                return u.inv(tid, "bad_input")
            dates.append(dt)
        term = u.int_in(d["term_months"], 1, 600)
        if term is None:
            return u.inv(tid, "bad_input")
        exec_d, eff_d, svc_d, bill_d, end_d = dates
        chrono = exec_d <= eff_d <= svc_d <= bill_d < end_d
        actual = (end_d.year - eff_d.year) * 12 + (end_d.month - eff_d.month)
        term_ok = actual == term
        return {"task_id": tid, "status": "valid", "chrono_ok": chrono, "term_ok": term_ok,
                "ok": chrono and term_ok, "term_months_actual": actual}

    RENDER_FNS = {
        "leg-dpia-trigger-screener": fn_render_dpia,
        "leg-duplicate-definition-lint": fn_render_dup,
        "leg-ediscovery-family-integrity": fn_render_edisc,
        "leg-edrm-metadata-overlay-qa": fn_render_edrm,
        "leg-effective-term-chrono-lint": fn_render_chrono,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_fre502d(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD_PAYLOAD")
        miss = []
        if d.get("clawback_ids") is None:
            miss.append("clawback_ids")
        if d.get("volumes") is None:
            miss.append("volumes")
        if miss:
            return u.need(tid, miss)
        ids = d.get("clawback_ids")
        vols = d.get("volumes")
        if not isinstance(ids, list) or not isinstance(vols, list):
            return u.inv(tid, "E_BAD_TYPE")
        if not ids or not vols or len(ids) > 100 or len(vols) > 50:
            return u.inv(tid, "E_BAD_VALUE")
        clean = []
        for x in ids:
            if not isinstance(x, str):
                return u.inv(tid, "E_BAD_TYPE")
            y = u.str_id(x, 40)
            if y is None:
                return u.inv(tid, "E_BAD_VALUE")
            clean.append(y)
        if len(set(clean)) != len(clean):
            return u.inv(tid, "E_DUP_BATES")
        ranges = []
        vids = []
        for v in vols:
            if not isinstance(v, dict):
                return u.inv(tid, "E_BAD_TYPE")
            vid = v.get("id")
            a = v.get("start")
            b = v.get("end")
            if not isinstance(vid, str) or not isinstance(a, str) or not isinstance(b, str):
                return u.inv(tid, "E_BAD_TYPE")
            vid2 = u.str_id(vid, 40)
            a2 = u.str_id(a, 40)
            b2 = u.str_id(b, 40)
            if vid2 is None or a2 is None or b2 is None:
                return u.inv(tid, "E_BAD_VALUE")
            if a2 > b2:
                return u.inv(tid, "E_BAD_VOLUME")
            vids.append(vid2)
            ranges.append((a2, b2, vid2))
        if len(set(vids)) != len(vids):
            return u.inv(tid, "E_BAD_VOLUME")
        matched = set()
        for cid in clean:
            hits = []
            for a2, b2, vid2 in ranges:
                if a2 <= cid <= b2:
                    hits.append(vid2)
            if len(hits) != 1:
                return u.inv(tid, "E_VOLUME_BIJECTION")
            matched.add(hits[0])
        return {
            "task_id": tid,
            "status": "valid",
            "clawed_count": len(clean),
            "matched_volume_count": len(matched),
            "slip_sheet_count": len(clean),
            "privilege_log_delta": len(clean),
        }

    def fn_render_garnishment(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD_PAYLOAD")
        has_json = "rows" in d and d.get("rows") is not None
        has_csv = "rows_csv" in d and d.get("rows_csv") is not None
        if not has_json and not has_csv:
            return u.need(tid, ["rows"])
        pairs = []
        if has_csv:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "E_BAD_TYPE")
            try:
                parsed = u.parse_csv(raw, ("disp", "minw"), max_rows=50)
            except Exception:
                return u.inv(tid, "E_BAD_VALUE")
            if parsed is None or not isinstance(parsed, list) or not parsed or len(parsed) > 50:
                return u.inv(tid, "E_BAD_VALUE")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 2:
                    return u.inv(tid, "E_BAD_VALUE")
                a = u.csv_int(row[0], 0, 100000000000)
                b = u.csv_int(row[1], 0, 100000000000)
                if a is None or b is None:
                    return u.inv(tid, "E_BAD_VALUE")
                pairs.append((a, b))
        else:
            rv = d.get("rows")
            if not isinstance(rv, list):
                return u.inv(tid, "E_BAD_TYPE")
            if not rv or len(rv) > 50:
                return u.inv(tid, "E_BAD_VALUE")
            for item in rv:
                if not isinstance(item, dict):
                    return u.inv(tid, "E_BAD_TYPE")
                a = u.int_in(item.get("disp"), 0, 100000000000)
                b = u.int_in(item.get("minw"), 0, 100000000000)
                if a is None or b is None:
                    return u.inv(tid, "E_BAD_VALUE")
                pairs.append((a, b))
        total = 0
        max_wh = 0
        for a, b in pairs:
            c1 = u.div_he(a * 25, 100)
            c2 = a - b
            if c2 < 0:
                c2 = 0
            wh = c1 if c1 < c2 else c2
            if wh < 0:
                wh = 0
            total += wh
            if wh > max_wh:
                max_wh = wh
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": len(pairs),
            "total_withheld_cents": total,
            "max_withheld_cents": max_wh,
            "rule": "ccpa_25pct_30x",
        }

    def fn_render_gdpr22(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD_PAYLOAD")
        if d.get("log") is None:
            return u.need(tid, ["log"])
        sla_raw = d.get("sla_days") if "sla_days" in d and d.get("sla_days") is not None else 30
        sla = u.int_in(sla_raw, 1, 180)
        if sla is None:
            return u.inv(tid, "E_BAD_VALUE")
        log = d.get("log")
        if not isinstance(log, list):
            return u.inv(tid, "E_BAD_TYPE")
        if not log or len(log) > 50:
            return u.inv(tid, "E_BAD_VALUE")
        seen = []
        appeals = 0
        delivered = 0
        sla_ok = 0
        for item in log:
            if not isinstance(item, dict):
                return u.inv(tid, "E_BAD_TYPE")
            iv = item.get("id")
            if not isinstance(iv, str):
                return u.inv(tid, "E_BAD_TYPE")
            iid = u.str_id(iv, 40)
            if iid is None:
                return u.inv(tid, "E_BAD_VALUE")
            notice = item.get("notice")
            appeal = item.get("appeal")
            qual = item.get("qualified")
            if not isinstance(notice, bool) or not isinstance(appeal, bool) or not isinstance(qual, bool):
                return u.inv(tid, "E_BAD_TYPE")
            rev = item.get("reviewer", "")
            if not isinstance(rev, str) or len(rev) > 80:
                return u.inv(tid, "E_BAD_TYPE")
            days = u.int_in(item.get("days"), 0, 365)
            if days is None:
                return u.inv(tid, "E_BAD_VALUE")
            if not notice:
                return u.inv(tid, "E_NO_LOGIC_NOTICE")
            if appeal:
                if u.str_id(rev, 80) is None or not qual:
                    return u.inv(tid, "E_APPEAL_ASSIGN")
                appeals += 1
                if days > sla:
                    return u.inv(tid, "E_SLA_BREACH")
                sla_ok += 1
            delivered += 1
            seen.append(iid)
        if len(set(seen)) != len(seen):
            return u.inv(tid, "E_DUP_ID")
        return {
            "task_id": tid,
            "status": "valid",
            "decision_count": len(seen),
            "appeal_count": appeals,
            "notice_count": delivered,
            "sla_met_count": sla_ok,
        }

    def fn_render_dpo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD_PAYLOAD")
        req = ("role", "level", "top", "it", "mkt", "hr", "contact")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        role_raw = d.get("role")
        contact_raw = d.get("contact")
        if not isinstance(role_raw, str) or not isinstance(contact_raw, str):
            return u.inv(tid, "E_BAD_TYPE")
        role = u.str_id(role_raw, 80)
        contact = u.str_id(contact_raw, 120)
        if role is None or contact is None:
            return u.inv(tid, "E_BAD_VALUE")
        level = u.int_in(d.get("level"), 1, 20)
        top = u.int_in(d.get("top"), 1, 20)
        if level is None or top is None:
            return u.inv(tid, "E_BAD_VALUE")
        it_v = d.get("it")
        mkt_v = d.get("mkt")
        hr_v = d.get("hr")
        if not isinstance(it_v, bool) or not isinstance(mkt_v, bool) or not isinstance(hr_v, bool):
            return u.inv(tid, "E_BAD_TYPE")
        conflicts = 0
        if it_v:
            conflicts += 1
        if mkt_v:
            conflicts += 1
        if hr_v:
            conflicts += 1
        if conflicts > 0:
            return u.inv(tid, "E_ROLE_CONFLICT")
        if level != top:
            return u.inv(tid, "E_REPORTING_LEVEL")
        return {
            "task_id": tid,
            "status": "valid",
            "conflict_count": 0,
            "top_level": top,
            "independent": 1,
        }

    def fn_render_glba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_BAD_PAYLOAD")
        req = ("risk", "vendors", "testing", "reco")
        miss = []
        for k in req:
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        annual = d.get("annual", True)
        if not isinstance(annual, bool):
            return u.inv(tid, "E_BAD_TYPE")
        if not annual:
            return u.inv(tid, "E_NOT_ANNUAL")
        count = 0
        for k in req:
            v = d.get(k)
            if not isinstance(v, str):
                return u.inv(tid, "E_BAD_TYPE")
            s = v.strip()
            if len(s) < 1 or len(s) > 200:
                return u.inv(tid, "E_BAD_VALUE")
            count += 1
        return {
            "task_id": tid,
            "status": "valid",
            "section_count": count,
            "annual_report": 1,
            "grounded_sections": 4,
        }

    RENDER_FNS = {
        "leg-fre502d-clawback-packet": fn_render_fre502d,
        "leg-garnishment-ccpa-25pct-cap": fn_render_garnishment,
        "leg-gdpr-art22-adms-appeal-log": fn_render_gdpr22,
        "leg-gdpr-dpo-conflict-check": fn_render_dpo,
        "leg-glba-safeguards-board-rpt": fn_render_glba,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_venue(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        states = {"DE": "Delaware", "NY": "New York", "CA": "California", "TX": "Texas", "WA": "Washington"}
        st = u.str_id(d.get("state"), 2)
        if st is None or st not in states:
            return u.inv(tid, "bad_state")
        ft = d.get("forum_type")
        if ft not in ("court", "arbitration"):
            return u.inv(tid, "bad_forum")
        forum = u.str_id(d.get("forum"), 80)
        seat = u.str_id(d.get("seat"), 80)
        if forum is None or seat is None:
            return u.inv(tid, "bad_text")
        jw, fs = d.get("jury_waiver"), d.get("fee_shifting")
        if type(jw) is not bool or type(fs) is not bool:
            return u.inv(tid, "bad_bool")
        sec = u.str_id(d.get("section_ref"), 20)
        if sec is None or not any("0" <= c <= "9" for c in sec):
            return u.inv(tid, "bad_section")
        rin = d.get("rules")
        if rin is None:
            rules = "FRCP" if ft == "court" else "AAA"
        else:
            rules = u.str_id(rin, 20)
            if rules is None:
                return u.inv(tid, "bad_rules")
            if ft == "court" and rules != "FRCP":
                return u.inv(tid, "bad_rules")
            if ft == "arbitration" and rules not in ("AAA", "JAMS", "ICDR"):
                return u.inv(tid, "bad_rules")
        return {"task_id": tid, "status": "valid", "governing_law": states[st], "jurisdiction": st,
                "forum_type": ft, "forum": forum, "rules": rules, "seat": seat, "jury_waiver": jw,
                "fee_shifting": fs, "exclusive": True, "section_ref": sec}

    def fn_render_h1b(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        offer = u.int_in(d.get("offered"), 1, 10000000)
        prev = u.int_in(d.get("prevailing"), 1, 10000000)
        if offer is None or prev is None:
            return u.inv(tid, "bad_wage")
        filed = u.parse_date(d.get("filed"))
        ns = u.parse_date(d.get("notice_start"))
        ne = u.parse_date(d.get("notice_end"))
        if filed is None or ns is None or ne is None:
            return u.inv(tid, "bad_date")
        biz = 0
        if ns <= ne:
            days = ne.toordinal() - ns.toordinal() + 1
            biz = (days // 7) * 5
            ws = ns.weekday()
            for i in range(days % 7):
                if (ws + i) % 7 < 5:
                    biz += 1
        notice_ok = (ns <= ne and ns <= filed and ne <= filed
                     and (filed.toordinal() - ns.toordinal()) <= 30 and biz >= 10)
        rows = []
        if "paf_csv" in d:
            parsed = u.parse_csv(d.get("paf_csv"), ("item", "present", "days"), max_rows=20)
            if parsed is None or not parsed:
                return u.inv(tid, "bad_paf")
            for r in parsed:
                it = u.str_id(r[0], 40)
                ok = u.csv_bool(r[1])
                dy = u.csv_int(r[2], 0, 5)
                if it is None or ok is None or dy is None:
                    return u.inv(tid, "bad_paf")
                rows.append((it, ok, dy))
        elif "paf_rows" in d:
            arr = d.get("paf_rows")
            if type(arr) is not list or len(arr) < 1 or len(arr) > 20:
                return u.inv(tid, "bad_paf")
            for obj in arr:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_paf")
                it = u.str_id(obj.get("item"), 40)
                ok = obj.get("present")
                dy = u.int_in(obj.get("days"), 0, 5)
                if it is None or type(ok) is not bool or dy is None:
                    return u.inv(tid, "bad_paf")
                rows.append((it, ok, dy))
        else:
            return u.inv(tid, "bad_shape")
        seen = set()
        for it, ok, dy in rows:
            if it in seen:
                return u.inv(tid, "bad_paf")
            seen.add(it)
        paf_ok = all((ok and dy <= 1) for _, ok, dy in rows)
        wage_ok = offer >= prev
        return {"task_id": tid, "status": "valid", "wage_ok": wage_ok, "wage_gap": offer - prev,
                "notice_biz_days": biz, "notice_ok": notice_ok, "paf_ok": paf_ok,
                "paf_rows": len(rows), "compliant": wage_ok and notice_ok and paf_ok}

    def fn_render_hipaa_acct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        asof = u.parse_date(d.get("as_of"))
        if asof is None:
            return u.inv(tid, "bad_date")
        purposes = ("tpo", "judicial", "enforcement", "oversight", "research", "public", "abuse", "other")
        recs = []
        if "disclosures_csv" in d:
            parsed = u.parse_csv(d.get("disclosures_csv"), ("date", "recipient", "purpose", "tpo"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                dt = u.parse_date(r[0])
                rc = u.str_id(r[1], 80)
                pu = r[2]
                tp = u.csv_bool(r[3])
                if dt is None or rc is None or pu not in purposes or tp is None:
                    return u.inv(tid, "bad_row")
                recs.append((dt, rc, pu, tp))
        elif "disclosures" in d:
            arr = d.get("disclosures")
            if type(arr) is not list or len(arr) > 50:
                return u.inv(tid, "bad_row")
            for obj in arr:
                if type(obj) is not dict:
                    return u.inv(tid, "bad_row")
                dt = u.parse_date(obj.get("date"))
                rc = u.str_id(obj.get("recipient"), 80)
                pu = obj.get("purpose")
                tp = obj.get("tpo")
                if dt is None or rc is None or pu not in purposes or type(tp) is not bool:
                    return u.inv(tid, "bad_row")
                recs.append((dt, rc, pu, tp))
        else:
            return u.inv(tid, "bad_shape")
        try:
            cutoff = asof.replace(year=asof.year - 6)
        except ValueError:
            cutoff = asof.replace(year=asof.year - 6, day=28)
        excluded = outside = 0
        kept = []
        for dt, rc, pu, tp in recs:
            if tp or pu == "tpo":
                excluded += 1
            elif dt < cutoff or dt > asof:
                outside += 1
            else:
                kept.append((dt, rc, pu))
        kept.sort(key=lambda x: (x[0].toordinal(), x[1], x[2]))
        rows = [{"date": x[0].isoformat(), "recipient": x[1], "purpose": x[2]} for x in kept]
        return {"task_id": tid, "status": "valid", "as_of": asof.isoformat(),
                "window_start": cutoff.isoformat(), "total_rows": len(recs),
                "excluded_tpo": excluded, "outside_window": outside, "counted": len(rows),
                "disclosures": rows}

    def fn_render_hipaa_breach(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        inc = u.parse_date(d.get("incident_date"))
        disc = u.parse_date(d.get("discovery_date"))
        if inc is None or disc is None:
            return u.inv(tid, "bad_date")
        if disc < inc:
            return u.inv(tid, "bad_dates")
        residents = u.int_in(d.get("residents"), 0, 100000000)
        if residents is None:
            return u.inv(tid, "bad_count")
        enc = d.get("encrypted")
        if type(enc) is not bool:
            return u.inv(tid, "bad_bool")
        phi = d.get("f_phi")
        actor = d.get("f_actor")
        acq = d.get("f_acquired")
        mit = d.get("f_mitigated")
        if phi not in ("low", "medium", "high") or actor not in ("low", "medium", "high"):
            return u.inv(tid, "bad_factor")
        if acq not in ("no", "possible", "yes") or mit not in ("full", "partial", "none"):
            return u.inv(tid, "bad_factor")
        lvl = {"low": 0, "medium": 1, "high": 2}
        aq = {"no": 0, "possible": 1, "yes": 2}
        mt = {"full": 2, "partial": 1, "none": 0}
        score = lvl[phi] + lvl[actor] + aq[acq] - mt[mit]
        risk = "high" if score >= 3 else ("medium" if score >= 1 else "low")
        safe = enc
        breach = (not enc) and risk != "low"
        due = disc.__class__.fromordinal(disc.toordinal() + 60)
        due_s = due.isoformat()
        media_req = residents > 500
        compact = due_s.replace("-", "")
        ics = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nSUMMARY:HIPAA 60d notice due\r\n"
               "DTSTART;VALUE=DATE:" + compact + "\r\nEND:VEVENT\r\nEND:VCALENDAR")
        return {"task_id": tid, "status": "valid", "risk_score": score, "risk_level": risk,
                "safe_harbor": safe, "breach_notice": breach,
                "factors": {"phi": phi, "actor": actor, "acquired": acq, "mitigated": mit},
                "hhs_due": due_s, "media_required": media_req,
                "media_due": due_s if media_req else None, "due_ics": ics}

    def fn_render_holdback(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        cc = u.int_in(d.get("contract_cents"), 1, 1000000000)
        if cc is None:
            return u.inv(tid, "bad_amount")
        arr = d.get("milestones")
        if type(arr) is not list or len(arr) < 1 or len(arr) > 20:
            return u.inv(tid, "bad_ms")
        ms = []
        names = set()
        for obj in arr:
            if type(obj) is not dict:
                return u.inv(tid, "bad_ms")
            nm = u.str_id(obj.get("name"), 40)
            pct = u.int_in(obj.get("pct"), 0, 100)
            hb = u.int_in(obj.get("holdback"), 0, 100)
            so = obj.get("signed_off")
            if nm is None or pct is None or hb is None or type(so) is not bool:
                return u.inv(tid, "bad_ms")
            if nm in names:
                return u.inv(tid, "bad_ms")
            names.add(nm)
            ms.append((nm, pct, hb, so))
        if sum(x[1] for x in ms) != 100:
            return u.inv(tid, "bad_total")
        parts = []
        base_sum = 0
        for nm, pct, hb, so in ms:
            num = cc * pct
            b = num // 100
            parts.append((b, num % 100))
            base_sum += b
        left = cc - base_sum
        order = sorted(range(len(ms)), key=lambda i: (-parts[i][1], i))
        add = [0] * len(ms)
        for i in order[:left]:
            add[i] = 1
        out = []
        t_hb = t_rel = t_now = t_pend = 0
        for i, (nm, pct, hb, so) in enumerate(ms):
            amt = parts[i][0] + add[i]
            hb_amt = u.div_he(amt * hb, 100)
            rel = amt - hb_amt
            now = rel if so else 0
            pend = 0 if so else rel
            t_hb += hb_amt
            t_rel += rel
            t_now += now
            t_pend += pend
            out.append({"name": nm, "pct": pct, "holdback_pct": hb, "signed_off": so,
                        "amount_cents": amt, "holdback_cents": hb_amt, "release_cents": rel,
                        "release_now_cents": now, "pending_cents": pend})
        return {"task_id": tid, "status": "valid", "contract_cents": cc, "pct_total": 100,
                "milestone_cents": cc, "holdback_cents": t_hb, "release_cents": t_rel,
                "release_now_cents": t_now, "pending_cents": t_pend,
                "all_signed_off": all(x[3] for x in ms), "milestones": out}

    RENDER_FNS = {
        "leg-governing-law-venue-card": fn_render_venue,
        "leg-h1b-paf-wage-posting-qa": fn_render_h1b,
        "leg-hipaa-accounting-disclose": fn_render_hipaa_acct,
        "leg-hipaa-breach-4factor-score": fn_render_hipaa_breach,
        "leg-holdback-release-mapper": fn_render_holdback,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_hr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("categories", "retention_days", "automated_rights", "non_sale")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        cats = d["categories"]
        if not isinstance(cats, list) or len(cats) < 1 or len(cats) > 10:
            return u.inv(tid, "bad_input")
        allowed = ("applicant", "employee", "health", "biometric", "location")
        for c in cats:
            if not isinstance(c, str) or c not in allowed:
                return u.inv(tid, "bad_input")
        ret = u.int_in(d["retention_days"], 0, 3650)
        if ret is None:
            return u.inv(tid, "bad_input")
        auto = d["automated_rights"]
        non = d["non_sale"]
        if not isinstance(auto, bool) or not isinstance(non, bool):
            return u.inv(tid, "bad_input")
        comp = bool(len(cats) > 0 and ret > 0 and auto and non)
        return {"task_id": tid, "status": "valid", "category_count": len(cats),
                "retention_days": ret, "automated_rights": auto, "non_sale": non, "compliant": comp}

    def fn_render_i9(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "mode" not in d:
            return u.need(tid, ["mode"])
        mode = d["mode"]
        if not isinstance(mode, str) or mode not in ("json", "csv"):
            return u.inv(tid, "bad_input")
        recs = []
        if mode == "csv":
            if "rows" in d and d["rows"] is not None:
                return u.inv(tid, "bad_shape")
            if "rows_csv" not in d or d["rows_csv"] is None:
                return u.need(tid, ["rows_csv"])
            raw = d["rows_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("e", "h", "s1", "s2", "a", "b", "c"), max_rows=50)
            if not isinstance(rows, list) or len(rows) < 1:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, list) or len(row) != 7:
                    return u.inv(tid, "bad_input")
                e = u.csv_int(row[0], 1, 999999)
                h = u.parse_date(row[1])
                s1 = u.parse_date(row[2])
                s2 = u.parse_date(row[3])
                a = u.csv_bool(row[4])
                b = u.csv_bool(row[5])
                c = u.csv_bool(row[6])
                if e is None or h is None or s1 is None or s2 is None or a is None or b is None or c is None:
                    return u.inv(tid, "bad_input")
                recs.append((h, s1, s2, a, b, c))
        else:
            if "rows_csv" in d and d["rows_csv"] is not None:
                return u.inv(tid, "bad_shape")
            if "rows" not in d or d["rows"] is None:
                return u.need(tid, ["rows"])
            rows = d["rows"]
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for row in rows:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                e = u.int_in(row.get("e"), 1, 999999)
                h = u.parse_date(row.get("h"))
                s1 = u.parse_date(row.get("s1"))
                s2 = u.parse_date(row.get("s2"))
                a = row.get("a")
                b = row.get("b")
                c = row.get("c")
                if e is None or h is None or s1 is None or s2 is None:
                    return u.inv(tid, "bad_input")
                if not isinstance(a, bool) or not isinstance(b, bool) or not isinstance(c, bool):
                    return u.inv(tid, "bad_input")
                recs.append((h, s1, s2, a, b, c))
        s1_ok = True
        s2_ok = True
        docs_ok = True
        for h, s1, s2, a, b, c in recs:
            if not (s1 <= h):
                s1_ok = False
            cur = h
            cnt = 0
            while cnt < 3:
                cur = cur + datetime.timedelta(days=1)
                if cur.weekday() < 5:
                    cnt += 1
            if not (s2 <= cur):
                s2_ok = False
            if not (a or (b and c)):
                docs_ok = False
        comp = bool(s1_ok and s2_ok and docs_ok)
        return {"task_id": tid, "status": "valid", "records": len(recs),
                "s1_ok": s1_ok, "s2_ok": s2_ok, "docs_ok": docs_ok, "compliant": comp}

    def fn_render_urls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("domain", "urls") if k not in d]
        if miss:
            return u.need(tid, miss)
        dom = u.str_id(d["domain"], cap=80)
        if dom is None or " " in dom or "." not in dom:
            return u.inv(tid, "bad_input")
        dom = dom.lower()
        urls = d["urls"]
        if not isinstance(urls, list) or len(urls) < 1 or len(urls) > 20:
            return u.inv(tid, "bad_input")
        scheme_ok = True
        domain_ok = True
        nongen = True
        noplace = True
        for x in urls:
            if not isinstance(x, str) or len(x) > 512:
                return u.inv(tid, "bad_input")
            try:
                p = urllib.parse.urlsplit(x)
            except ValueError:
                p = None
            if p is None:
                scheme_ok = False
                domain_ok = False
                nongen = False
                noplace = False
                continue
            if p.scheme != "https":
                scheme_ok = False
            host = (p.hostname or "").lower()
            if not (host == dom or host.endswith("." + dom)):
                domain_ok = False
            path = p.path or ""
            if path in ("", "/"):
                nongen = False
            low = x.lower()
            if ("example." in low or "placeholder" in low or "yourdomain" in low
                    or host in ("localhost", "127.0.0.1")):
                noplace = False
        comp = bool(scheme_ok and domain_ok and nongen and noplace)
        return {"task_id": tid, "status": "valid", "url_count": len(urls),
                "scheme_ok": scheme_ok, "domain_ok": domain_ok, "nongeneric": nongen,
                "no_placeholder": noplace, "compliant": comp}

    def fn_render_ind(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("roster", "agreements") if k not in d]
        if miss:
            return u.need(tid, miss)
        roster = d["roster"]
        ags = d["agreements"]
        if not isinstance(roster, list) or not (1 <= len(roster) <= 50):
            return u.inv(tid, "bad_input")
        ros = []
        for r in roster:
            v = u.str_id(r, cap=40)
            if v is None:
                return u.inv(tid, "bad_input")
            ros.append(v)
        if not isinstance(ags, list) or not (1 <= len(ags) <= 50):
            return u.inv(tid, "bad_input")
        signers = []
        advs = []
        coc_ok = True
        terms_ok = True
        adv_ok = True
        for a in ags:
            if not isinstance(a, dict):
                return u.inv(tid, "bad_input")
            s = u.str_id(a.get("s"), cap=40)
            if s is None:
                return u.inv(tid, "bad_input")
            adv = u.int_in(a.get("adv"), 1, 365)
            if adv is None:
                return u.inv(tid, "bad_input")
            coc = a.get("coc")
            terms = a.get("terms")
            if not isinstance(coc, bool) or not isinstance(terms, bool):
                return u.inv(tid, "bad_input")
            signers.append(s)
            advs.append(adv)
            if adv not in (20, 30):
                adv_ok = False
            if not coc:
                coc_ok = False
            if not terms:
                terms_ok = False
        bij = bool(len(signers) == len(ros) and len(set(signers)) == len(signers)
                   and set(signers) == set(ros))
        parity = all(x == advs[0] for x in advs)
        comp = bool(bij and adv_ok and parity and coc_ok and terms_ok)
        return {"task_id": tid, "status": "valid", "roster_count": len(ros),
                "bijection": bij, "timeframe_ok": adv_ok, "parity_ok": parity,
                "coc_ok": coc_ok, "terms_ok": terms_ok, "compliant": comp}

    def fn_render_indem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("dir", "trig", "notice", "ctrl", "consent", "mitig")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        direction = d["dir"]
        trig = d["trig"]
        ctrl = d["ctrl"]
        if not isinstance(direction, str) or direction not in ("mutual", "one_way"):
            return u.inv(tid, "bad_input")
        if not isinstance(trig, str) or trig not in ("third_party_claim", "ip_infringement"):
            return u.inv(tid, "bad_input")
        if not isinstance(ctrl, str) or ctrl not in ("indemnifier", "indemnified"):
            return u.inv(tid, "bad_input")
        notice = d["notice"]
        consent = d["consent"]
        if not isinstance(notice, bool) or not isinstance(consent, bool):
            return u.inv(tid, "bad_input")
        mitig = d["mitig"]
        if not isinstance(mitig, list) or not (1 <= len(mitig) <= 10):
            return u.inv(tid, "bad_input")
        allowed = ("procure", "modify", "replace", "cease")
        for m in mitig:
            if not isinstance(m, str) or m not in allowed:
                return u.inv(tid, "bad_input")
        comp = bool(notice and consent and len(mitig) >= 1)
        return {"task_id": tid, "status": "valid", "mutual": direction == "mutual",
                "trigger_ip": trig == "ip_infringement", "notice_ok": notice,
                "control_indemnifier": ctrl == "indemnifier", "consent_ok": consent,
                "mitigation_count": len(mitig), "compliant": comp}

    RENDER_FNS = {
        "leg-hr-employee-privacy-audit": fn_render_hr,
        "leg-i9-timeliness-doclist-qa": fn_render_i9,
        "leg-incorporated-policy-urls": fn_render_urls,
        "leg-indemnification-parity-qa": fn_render_ind,
        "leg-indemnity-defense-matrix": fn_render_indem,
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
