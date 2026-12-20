#!/usr/bin/env python3
"""Clean-room independent verifier for leg-dpia-trigger-screener."""
from __future__ import annotations
import re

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
    return _SplitRes(scheme, netloc, path, query, fragment)


def urlparse(url: str) -> _SplitRes:
    return urlsplit(url)


def unquote_to_bytes(s: str | bytes) -> bytes:
    raw = s.encode("utf-8") if isinstance(s, str) else bytes(s)
    out = bytearray()
    i, n = 0, len(raw)
    hex_b = b"0123456789abcdefABCDEF"
    while i < n:
        if raw[i] == 37 and i + 2 < n and raw[i + 1] in hex_b and raw[i + 2] in hex_b:
            out.append(int(raw[i + 1:i + 3], 16))
            i += 3
        else:
            out.append(raw[i])
            i += 1
    return bytes(out)


class _PureUrlParse:
    urlsplit = staticmethod(urlsplit)
    urlparse = staticmethod(urlparse)
    unquote_to_bytes = staticmethod(unquote_to_bytes)


class _PureUrllib:
    parse = _PureUrlParse()


urllib = _PureUrllib()
up = _PureUrlParse()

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
  ],
  "leg-i9-timeliness-doclist-qa": [
    "rows",
    "rows_csv"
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
    def fn_check_dpia(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        names = ["profiling", "sensitive_data", "large_scale", "vulnerable_subjects", "new_tech"]
        miss = sorted([k for k in names if k not in d or d.get(k) is None])
        if miss:
            return u.need(tid, miss)
        flags = []
        for k in names:
            v = d[k]
            if v is not True and v is not False:
                return u.inv(tid, "bad_input")
            flags.append(v)
        triggered = [names[i] for i in range(len(names)) if flags[i]]
        count = sum(1 for v in flags if v)
        return {"task_id": tid, "status": "valid", "trigger_count": count,
                "dpia_required": count >= 2, "triggered": triggered}

    def fn_check_dup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ["main_text", "schedule_text"]
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        for f in fields:
            if not isinstance(d[f], str):
                return u.inv(tid, "bad_input")
        buckets = {}
        for f in fields:
            for raw in d[f].split(";"):
                s = raw.strip()
                if not s:
                    continue
                pos = s.find(":")
                if pos < 0:
                    return u.inv(tid, "bad_input")
                term, body = s[:pos].strip(), s[pos + 1:].strip()
                if not term or not body:
                    return u.inv(tid, "bad_input")
                if term not in buckets:
                    buckets[term] = []
                if body not in buckets[term]:
                    buckets[term].append(body)
        conflicts = []
        for term in sorted(buckets.keys()):
            if len(buckets[term]) > 1:
                conflicts.append({"term": term, "definitions": buckets[term]})
        return {"task_id": tid, "status": "valid", "conflict_count": len(conflicts), "conflicts": conflicts}

    def fn_check_edisc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_fields = ["matter", "docs"]
        miss = [f for f in need_fields if f not in d or d[f] is None]
        if miss:
            return u.need(tid, sorted(miss))
        if u.str_id(d["matter"]) is None:
            return u.inv(tid, "bad_input")
        docs = d["docs"]
        if not isinstance(docs, list) or len(docs) == 0 or len(docs) > 50:
            return u.inv(tid, "bad_input")

        def cut(s):
            n = len(s)
            j = n
            while j > 0 and s[j - 1] >= "0" and s[j - 1] <= "9":
                j -= 1
            if j == n:
                return None
            return s[:j], int(s[j:])

        rows = []
        for doc in docs:
            if not isinstance(doc, dict):
                return u.inv(tid, "bad_input")
            got = {}
            for k in ("b", "e", "ba", "ea", "p", "c"):
                if k not in doc or u.str_id(doc[k]) is None:
                    return u.inv(tid, "bad_input")
                got[k] = doc[k]
            nums = {}
            for k in ("b", "e", "ba", "ea"):
                nums[k] = cut(got[k])
                if nums[k] is None:
                    return u.inv(tid, "bad_input")
            rows.append((got["ba"], got["ea"], nums["b"], nums["e"], nums["ba"], nums["ea"], got["p"], got["c"]))
        families = {}
        for r in rows:
            families.setdefault(r[0], []).append(r)
        problems = []
        for key in sorted(families.keys()):
            fam = families[key]
            ea_val = fam[0][1]
            if len([r for r in fam if r[1] != ea_val]) > 0:
                problems.append({"code": "root_mismatch", "ba": key})
            first_pc = (fam[0][6], fam[0][7])
            if len([r for r in fam if (r[6], r[7]) != first_pc]) > 0:
                problems.append({"code": "status_mismatch", "ba": key})
            fam_sorted = sorted(fam, key=lambda r: (r[2][0], r[2][1]))
            ba_cut, ea_cut = cut(key), cut(ea_val)
            if ba_cut is None or ea_cut is None or fam_sorted[0][2] != ba_cut or fam_sorted[-1][3] != ea_cut:
                problems.append({"code": "root_mismatch", "ba": key})
            prev = None
            for r in fam_sorted:
                if prev is not None:
                    if prev[3][0] != r[2][0] or prev[3][1] + 1 != r[2][1]:
                        problems.append({"code": "gap", "ba": key})
                        break
                prev = r
        return {"task_id": tid, "status": "valid", "ok": len(problems) == 0, "doc_count": len(docs),
                "issue_count": len(problems), "issues": problems}

    def fn_check_edrm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        csv_present = "rows_csv" in d and d["rows_csv"] is not None
        json_present = "rows" in d and d["rows"] is not None
        if not csv_present and not json_present:
            return u.need(tid, ["rows_csv"])
        cols = ("beg", "end", "batt", "eatt", "cust", "sent", "hash", "conf", "seq", "ocr")
        csv_source = False
        if csv_present:
            text = d["rows_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(text, cols, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_input")
            csv_source = True
        else:
            rows = d["rows"]
            if not isinstance(rows, list):
                return u.inv(tid, "bad_input")
        if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "bad_input")
        pairs = []
        hexchars = "0123456789abcdefABCDEF"
        for row in rows:
            if csv_source:
                if not isinstance(row, list) or len(row) != 10:
                    return u.inv(tid, "bad_input")
                if u.csv_int(row[8], 1, 1000000) is None or u.csv_bool(row[9]) is None:
                    return u.inv(tid, "bad_input")
                cells = row[:8]
            else:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                cells = []
                for c in cols:
                    if c not in row or row[c] is None:
                        return u.inv(tid, "bad_input")
                for c in cols[:8]:
                    if not isinstance(row[c], str):
                        return u.inv(tid, "bad_input")
                    cells.append(row[c])
                if u.int_in(row["seq"], 1, 1000000) is None or type(row["ocr"]) is not bool:
                    return u.inv(tid, "bad_input")
            for i in range(5):
                if not isinstance(cells[i], str) or not cells[i].strip():
                    return u.inv(tid, "bad_input")
            stamp = cells[5]
            if not isinstance(stamp, str) or len(stamp) != 20 or stamp[10] != "T" or stamp[19] != "Z":
                return u.inv(tid, "bad_input")
            if u.parse_date(stamp[:10]) is None or stamp[13] != ":" or stamp[16] != ":":
                return u.inv(tid, "bad_input")
            for idx in (11, 12, 14, 15, 17, 18):
                if stamp[idx] < "0" or stamp[idx] > "9":
                    return u.inv(tid, "bad_input")
            if int(stamp[11:13]) > 23 or int(stamp[14:16]) > 59 or int(stamp[17:19]) > 59:
                return u.inv(tid, "bad_input")
            digest = cells[6]
            if not isinstance(digest, str) or len(digest) not in (32, 64):
                return u.inv(tid, "bad_input")
            for ch in digest:
                if ch not in hexchars:
                    return u.inv(tid, "bad_input")
            if cells[7] not in ("public", "confidential", "restricted", "privileged"):
                return u.inv(tid, "bad_input")
            key = (cells[0], cells[1])
            if key in pairs:
                return u.inv(tid, "bad_input")
            pairs.append(key)
        return {"task_id": tid, "status": "valid", "row_count": len(rows), "ok": True}

    def fn_check_chrono(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ["exec_date", "eff_date", "svc_start", "bill_start", "end_date", "term_months"]
        miss = sorted([f for f in fields if f not in d or d.get(f) is None])
        if miss:
            return u.need(tid, miss)
        parsed = []
        for f in fields[:5]:
            val = u.parse_date(d[f])
            if val is None:
                return u.inv(tid, "bad_input")
            parsed.append(val)
        months_claimed = u.int_in(d["term_months"], 1, 600)
        if months_claimed is None:
            return u.inv(tid, "bad_input")
        e0, e1, e2, e3, e4 = parsed
        ordered = e0 <= e1 and e1 <= e2 and e2 <= e3 and e3 < e4
        months_calc = (e4.year - e1.year) * 12 + (e4.month - e1.month)
        consistent = months_calc == months_claimed
        return {"task_id": tid, "status": "valid", "chrono_ok": ordered, "term_ok": consistent,
                "ok": ordered and consistent, "term_months_actual": months_calc}

    CHECK_FNS = {
        "leg-dpia-trigger-screener": fn_check_dpia,
        "leg-duplicate-definition-lint": fn_check_dup,
        "leg-ediscovery-family-integrity": fn_check_edisc,
        "leg-edrm-metadata-overlay-qa": fn_check_edrm,
        "leg-effective-term-chrono-lint": fn_check_chrono,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_fre502d(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "E_BAD_PAYLOAD")
        missing = []
        for k in ("clawback_ids", "volumes"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        raw_ids = d["clawback_ids"]
        raw_vols = d["volumes"]
        if type(raw_ids) is not list or type(raw_vols) is not list:
            return u.inv(tid, "E_BAD_TYPE")
        if len(raw_ids) < 1 or len(raw_vols) < 1 or len(raw_ids) > 100 or len(raw_vols) > 50:
            return u.inv(tid, "E_BAD_VALUE")
        norm_ids = []
        for item in raw_ids:
            if type(item) is not str:
                return u.inv(tid, "E_BAD_TYPE")
            nid = u.str_id(item, 40)
            if nid is None:
                return u.inv(tid, "E_BAD_VALUE")
            norm_ids.append(nid)
        norm_ids_set = set(norm_ids)
        if len(norm_ids_set) != len(norm_ids):
            return u.inv(tid, "E_DUP_BATES")
        vol_rows = []
        vol_seen = []
        for vol in raw_vols:
            if type(vol) is not dict:
                return u.inv(tid, "E_BAD_TYPE")
            rid = vol.get("id")
            lo = vol.get("start")
            hi = vol.get("end")
            if type(rid) is not str or type(lo) is not str or type(hi) is not str:
                return u.inv(tid, "E_BAD_TYPE")
            rid2 = u.str_id(rid, 40)
            lo2 = u.str_id(lo, 40)
            hi2 = u.str_id(hi, 40)
            if rid2 is None or lo2 is None or hi2 is None:
                return u.inv(tid, "E_BAD_VALUE")
            if lo2 > hi2:
                return u.inv(tid, "E_BAD_VOLUME")
            vol_seen.append(rid2)
            vol_rows.append((lo2, hi2, rid2))
        if len(set(vol_seen)) != len(vol_seen):
            return u.inv(tid, "E_BAD_VOLUME")
        used = set()
        for bid in norm_ids:
            found = [vr[2] for vr in vol_rows if vr[0] <= bid <= vr[1]]
            if len(found) != 1:
                return u.inv(tid, "E_VOLUME_BIJECTION")
            used.add(found[0])
        return {
            "task_id": tid,
            "status": "valid",
            "clawed_count": len(norm_ids),
            "matched_volume_count": len(used),
            "slip_sheet_count": len(norm_ids),
            "privilege_log_delta": len(norm_ids),
        }

    def fn_check_garnishment(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "E_BAD_PAYLOAD")
        csv_ok = "rows_csv" in d and d.get("rows_csv") is not None
        json_ok = "rows" in d and d.get("rows") is not None
        if not csv_ok and not json_ok:
            return u.need(tid, ["rows"])
        vals = []
        if csv_ok:
            text = d.get("rows_csv")
            if type(text) is not str:
                return u.inv(tid, "E_BAD_TYPE")
            try:
                rows = u.parse_csv(text, ("disp", "minw"), max_rows=50)
            except Exception:
                return u.inv(tid, "E_BAD_VALUE")
            if rows is None or type(rows) is not list or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "E_BAD_VALUE")
            for row in rows:
                if type(row) is not list or len(row) != 2:
                    return u.inv(tid, "E_BAD_VALUE")
                x = u.csv_int(row[0], 0, 100000000000)
                y = u.csv_int(row[1], 0, 100000000000)
                if x is None or y is None:
                    return u.inv(tid, "E_BAD_VALUE")
                vals.append((x, y))
        else:
            rows = d.get("rows")
            if type(rows) is not list:
                return u.inv(tid, "E_BAD_TYPE")
            if len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "E_BAD_VALUE")
            for rec in rows:
                if type(rec) is not dict:
                    return u.inv(tid, "E_BAD_TYPE")
                x = u.int_in(rec.get("disp"), 0, 100000000000)
                y = u.int_in(rec.get("minw"), 0, 100000000000)
                if x is None or y is None:
                    return u.inv(tid, "E_BAD_VALUE")
                vals.append((x, y))
        total = 0
        peak = 0
        for x, y in vals:
            quarter = u.div_he(x * 25, 100)
            excess = x - y
            if excess < 0:
                excess = 0
            take = quarter if quarter < excess else excess
            if take < 0:
                take = 0
            total += take
            if take > peak:
                peak = take
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": len(vals),
            "total_withheld_cents": total,
            "max_withheld_cents": peak,
            "rule": "ccpa_25pct_30x",
        }

    def fn_check_gdpr22(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "E_BAD_PAYLOAD")
        if d.get("log") is None:
            return u.need(tid, ["log"])
        sla_val = d.get("sla_days") if ("sla_days" in d and d.get("sla_days") is not None) else 30
        sla_ok_limit = u.int_in(sla_val, 1, 180)
        if sla_ok_limit is None:
            return u.inv(tid, "E_BAD_VALUE")
        entries = d.get("log")
        if type(entries) is not list:
            return u.inv(tid, "E_BAD_TYPE")
        if len(entries) < 1 or len(entries) > 50:
            return u.inv(tid, "E_BAD_VALUE")
        ids = []
        n_appeal = 0
        n_notice = 0
        n_sla = 0
        for rec in entries:
            if type(rec) is not dict:
                return u.inv(tid, "E_BAD_TYPE")
            rid = rec.get("id")
            if type(rid) is not str:
                return u.inv(tid, "E_BAD_TYPE")
            rid2 = u.str_id(rid, 40)
            if rid2 is None:
                return u.inv(tid, "E_BAD_VALUE")
            notice = rec.get("notice")
            appeal = rec.get("appeal")
            qual = rec.get("qualified")
            if type(notice) is not bool or type(appeal) is not bool or type(qual) is not bool:
                return u.inv(tid, "E_BAD_TYPE")
            rev = rec.get("reviewer", "")
            if type(rev) is not str or len(rev) > 80:
                return u.inv(tid, "E_BAD_TYPE")
            days = u.int_in(rec.get("days"), 0, 365)
            if days is None:
                return u.inv(tid, "E_BAD_VALUE")
            if notice is False:
                return u.inv(tid, "E_NO_LOGIC_NOTICE")
            if appeal is True:
                if u.str_id(rev, 80) is None or qual is False:
                    return u.inv(tid, "E_APPEAL_ASSIGN")
                n_appeal += 1
                if days > sla_ok_limit:
                    return u.inv(tid, "E_SLA_BREACH")
                n_sla += 1
            n_notice += 1
            ids.append(rid2)
        if len(set(ids)) != len(ids):
            return u.inv(tid, "E_DUP_ID")
        return {
            "task_id": tid,
            "status": "valid",
            "decision_count": len(ids),
            "appeal_count": n_appeal,
            "notice_count": n_notice,
            "sla_met_count": n_sla,
        }

    def fn_check_dpo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "E_BAD_PAYLOAD")
        missing = []
        for f in ("role", "level", "top", "it", "mkt", "hr", "contact"):
            if f not in d or d.get(f) is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        role_in = d.get("role")
        contact_in = d.get("contact")
        if type(role_in) is not str or type(contact_in) is not str:
            return u.inv(tid, "E_BAD_TYPE")
        role_ok = u.str_id(role_in, 80)
        contact_ok = u.str_id(contact_in, 120)
        if role_ok is None or contact_ok is None:
            return u.inv(tid, "E_BAD_VALUE")
        lvl = u.int_in(d.get("level"), 1, 20)
        top_lvl = u.int_in(d.get("top"), 1, 20)
        if lvl is None or top_lvl is None:
            return u.inv(tid, "E_BAD_VALUE")
        flags = [d.get("it"), d.get("mkt"), d.get("hr")]
        for flag in flags:
            if type(flag) is not bool:
                return u.inv(tid, "E_BAD_TYPE")
        if flags[0] or flags[1] or flags[2]:
            return u.inv(tid, "E_ROLE_CONFLICT")
        if lvl != top_lvl:
            return u.inv(tid, "E_REPORTING_LEVEL")
        return {
            "task_id": tid,
            "status": "valid",
            "conflict_count": 0,
            "top_level": top_lvl,
            "independent": 1,
        }

    def fn_check_glba(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "E_BAD_PAYLOAD")
        missing = []
        for f in ("risk", "vendors", "testing", "reco"):
            if f not in d or d.get(f) is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        annual = d.get("annual", True)
        if type(annual) is not bool:
            return u.inv(tid, "E_BAD_TYPE")
        if annual is False:
            return u.inv(tid, "E_NOT_ANNUAL")
        count = 0
        for f in ("risk", "vendors", "testing", "reco"):
            val = d.get(f)
            if type(val) is not str:
                return u.inv(tid, "E_BAD_TYPE")
            if len(val.strip()) < 1 or len(val.strip()) > 200:
                return u.inv(tid, "E_BAD_VALUE")
            count += 1
        return {
            "task_id": tid,
            "status": "valid",
            "section_count": count,
            "annual_report": 1,
            "grounded_sections": 4,
        }

    CHECK_FNS = {
        "leg-fre502d-clawback-packet": fn_check_fre502d,
        "leg-garnishment-ccpa-25pct-cap": fn_check_garnishment,
        "leg-gdpr-art22-adms-appeal-log": fn_check_gdpr22,
        "leg-gdpr-dpo-conflict-check": fn_check_dpo,
        "leg-glba-safeguards-board-rpt": fn_check_glba,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_venue(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        law_map = {"DE": "Delaware", "NY": "New York", "CA": "California", "TX": "Texas", "WA": "Washington"}
        code = u.str_id(d.get("state"), 2)
        if code is None or code not in law_map:
            return u.inv(tid, "bad_state")
        kind = d.get("forum_type")
        if not (kind == "court" or kind == "arbitration"):
            return u.inv(tid, "bad_forum")
        court_name = u.str_id(d.get("forum"), 80)
        seat_city = u.str_id(d.get("seat"), 80)
        if court_name is None or seat_city is None:
            return u.inv(tid, "bad_text")
        jwv = d.get("jury_waiver")
        fsv = d.get("fee_shifting")
        if type(jwv) is not bool or type(fsv) is not bool:
            return u.inv(tid, "bad_bool")
        ref = u.str_id(d.get("section_ref"), 20)
        digit_ok = False
        if ref is not None:
            for ch in ref:
                if "0" <= ch <= "9":
                    digit_ok = True
                    break
        if ref is None or not digit_ok:
            return u.inv(tid, "bad_section")
        rule_val = d.get("rules")
        if rule_val is None:
            rule_out = "FRCP" if kind == "court" else "AAA"
        else:
            rule_out = u.str_id(rule_val, 20)
            if rule_out is None:
                return u.inv(tid, "bad_rules")
            if kind == "court" and rule_out != "FRCP":
                return u.inv(tid, "bad_rules")
            if kind == "arbitration" and rule_out != "AAA" and rule_out != "JAMS" and rule_out != "ICDR":
                return u.inv(tid, "bad_rules")
        return {"task_id": tid, "status": "valid", "governing_law": law_map[code], "jurisdiction": code,
                "forum_type": kind, "forum": court_name, "rules": rule_out, "seat": seat_city,
                "jury_waiver": jwv, "fee_shifting": fsv, "exclusive": True, "section_ref": ref}

    def fn_check_h1b(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        ow = u.int_in(d.get("offered"), 1, 10000000)
        pw = u.int_in(d.get("prevailing"), 1, 10000000)
        if ow is None or pw is None:
            return u.inv(tid, "bad_wage")
        fdt = u.parse_date(d.get("filed"))
        sdt = u.parse_date(d.get("notice_start"))
        edt = u.parse_date(d.get("notice_end"))
        if fdt is None or sdt is None or edt is None:
            return u.inv(tid, "bad_date")
        biz_days = 0
        if sdt <= edt:
            span = edt.toordinal() - sdt.toordinal() + 1
            biz_days = (span // 7) * 5
            rem = span % 7
            wd0 = sdt.weekday()
            k = 0
            while k < rem:
                if (wd0 + k) % 7 < 5:
                    biz_days += 1
                k += 1
        ok_notice = (sdt <= edt and sdt <= fdt and edt <= fdt
                     and (fdt.toordinal() - sdt.toordinal()) <= 30 and biz_days >= 10)
        recs = []
        if "paf_csv" in d:
            table = u.parse_csv(d.get("paf_csv"), ("item", "present", "days"), max_rows=20)
            if table is None or len(table) == 0:
                return u.inv(tid, "bad_paf")
            for row in table:
                label = u.str_id(row[0], 40)
                present = u.csv_bool(row[1])
                late = u.csv_int(row[2], 0, 5)
                if label is None or present is None or late is None:
                    return u.inv(tid, "bad_paf")
                recs.append((label, present, late))
        elif "paf_rows" in d:
            raw_list = d.get("paf_rows")
            if type(raw_list) is not list or len(raw_list) < 1 or len(raw_list) > 20:
                return u.inv(tid, "bad_paf")
            for item in raw_list:
                if type(item) is not dict:
                    return u.inv(tid, "bad_paf")
                label = u.str_id(item.get("item"), 40)
                present = item.get("present")
                late = u.int_in(item.get("days"), 0, 5)
                if label is None or type(present) is not bool or late is None:
                    return u.inv(tid, "bad_paf")
                recs.append((label, present, late))
        else:
            return u.inv(tid, "bad_shape")
        labels = set()
        for label, present, late in recs:
            if label in labels:
                return u.inv(tid, "bad_paf")
            labels.add(label)
        paf_good = True
        for _, present, late in recs:
            if not present or late > 1:
                paf_good = False
                break
        wage_good = ow >= pw
        return {"task_id": tid, "status": "valid", "wage_ok": wage_good, "wage_gap": ow - pw,
                "notice_biz_days": biz_days, "notice_ok": ok_notice, "paf_ok": paf_good,
                "paf_rows": len(recs), "compliant": wage_good and ok_notice and paf_good}

    def fn_check_hipaa_acct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        asof = u.parse_date(d.get("as_of"))
        if asof is None:
            return u.inv(tid, "bad_date")
        enum = ("tpo", "judicial", "enforcement", "oversight", "research", "public", "abuse", "other")
        recs = []
        if "disclosures_csv" in d:
            rows_in = u.parse_csv(d.get("disclosures_csv"), ("date", "recipient", "purpose", "tpo"), max_rows=50)
            if rows_in is None:
                return u.inv(tid, "bad_csv")
            for row in rows_in:
                date_v = u.parse_date(row[0])
                rec_v = u.str_id(row[1], 80)
                pur_v = row[2]
                tpo_v = u.csv_bool(row[3])
                if date_v is None or rec_v is None or pur_v not in enum or tpo_v is None:
                    return u.inv(tid, "bad_row")
                recs.append((date_v, rec_v, pur_v, tpo_v))
        elif "disclosures" in d:
            raw = d.get("disclosures")
            if type(raw) is not list or len(raw) > 50:
                return u.inv(tid, "bad_row")
            for item in raw:
                if type(item) is not dict:
                    return u.inv(tid, "bad_row")
                date_v = u.parse_date(item.get("date"))
                rec_v = u.str_id(item.get("recipient"), 80)
                pur_v = item.get("purpose")
                tpo_v = item.get("tpo")
                if date_v is None or rec_v is None or pur_v not in enum or type(tpo_v) is not bool:
                    return u.inv(tid, "bad_row")
                recs.append((date_v, rec_v, pur_v, tpo_v))
        else:
            return u.inv(tid, "bad_shape")
        y = asof.year - 6
        try:
            start = asof.replace(year=y)
        except ValueError:
            start = asof.replace(year=y, day=28)
        tpo_n = out_n = 0
        kept = []
        for date_v, rec_v, pur_v, tpo_v in recs:
            if tpo_v or pur_v == "tpo":
                tpo_n += 1
            elif date_v < start or date_v > asof:
                out_n += 1
            else:
                kept.append((date_v, rec_v, pur_v))
        kept.sort(key=lambda t: (t[0].toordinal(), t[1], t[2]))
        final = []
        for date_v, rec_v, pur_v in kept:
            final.append({"date": date_v.isoformat(), "recipient": rec_v, "purpose": pur_v})
        return {"task_id": tid, "status": "valid", "as_of": asof.isoformat(),
                "window_start": start.isoformat(), "total_rows": len(recs),
                "excluded_tpo": tpo_n, "outside_window": out_n, "counted": len(final),
                "disclosures": final}

    def fn_check_hipaa_breach(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        incident = u.parse_date(d.get("incident_date"))
        discovery = u.parse_date(d.get("discovery_date"))
        if incident is None or discovery is None:
            return u.inv(tid, "bad_date")
        if discovery < incident:
            return u.inv(tid, "bad_dates")
        res = u.int_in(d.get("residents"), 0, 100000000)
        if res is None:
            return u.inv(tid, "bad_count")
        enc = d.get("encrypted")
        if type(enc) is not bool:
            return u.inv(tid, "bad_bool")
        f1 = d.get("f_phi")
        f2 = d.get("f_actor")
        f3 = d.get("f_acquired")
        f4 = d.get("f_mitigated")
        if not (f1 == "low" or f1 == "medium" or f1 == "high"):
            return u.inv(tid, "bad_factor")
        if not (f2 == "low" or f2 == "medium" or f2 == "high"):
            return u.inv(tid, "bad_factor")
        if not (f3 == "no" or f3 == "possible" or f3 == "yes"):
            return u.inv(tid, "bad_factor")
        if not (f4 == "full" or f4 == "partial" or f4 == "none"):
            return u.inv(tid, "bad_factor")
        score_map = {"low": 0, "medium": 1, "high": 2}
        acq_map = {"no": 0, "possible": 1, "yes": 2}
        mit_map = {"full": 2, "partial": 1, "none": 0}
        points = score_map[f1] + score_map[f2] + acq_map[f3] - mit_map[f4]
        if points >= 3:
            level = "high"
        elif points >= 1:
            level = "medium"
        else:
            level = "low"
        safe_harbor = enc is True
        need_notice = (enc is False) and level != "low"
        due_date = discovery.__class__.fromordinal(discovery.toordinal() + 60)
        due_text = due_date.isoformat()
        media_needed = res > 500
        ymd = due_text[0:4] + due_text[5:7] + due_text[8:10]
        calendar = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nSUMMARY:HIPAA 60d notice due\r\n"
                    "DTSTART;VALUE=DATE:" + ymd + "\r\nEND:VEVENT\r\nEND:VCALENDAR")
        return {"task_id": tid, "status": "valid", "risk_score": points, "risk_level": level,
                "safe_harbor": safe_harbor, "breach_notice": need_notice,
                "factors": {"phi": f1, "actor": f2, "acquired": f3, "mitigated": f4},
                "hhs_due": due_text, "media_required": media_needed,
                "media_due": due_text if media_needed else None, "due_ics": calendar}

    def fn_check_holdback(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        total = u.int_in(d.get("contract_cents"), 1, 1000000000)
        if total is None:
            return u.inv(tid, "bad_amount")
        items = d.get("milestones")
        if type(items) is not list or len(items) < 1 or len(items) > 20:
            return u.inv(tid, "bad_ms")
        parsed = []
        used = set()
        for obj in items:
            if type(obj) is not dict:
                return u.inv(tid, "bad_ms")
            nm = u.str_id(obj.get("name"), 40)
            pct = u.int_in(obj.get("pct"), 0, 100)
            hb = u.int_in(obj.get("holdback"), 0, 100)
            so = obj.get("signed_off")
            if nm is None or pct is None or hb is None or type(so) is not bool:
                return u.inv(tid, "bad_ms")
            if nm in used:
                return u.inv(tid, "bad_ms")
            used.add(nm)
            parsed.append((nm, pct, hb, so))
        pct_sum = 0
        for _, pct, _, _ in parsed:
            pct_sum += pct
        if pct_sum != 100:
            return u.inv(tid, "bad_total")
        bases = []
        rems = []
        base_total = 0
        for _, pct, _, _ in parsed:
            q = (total * pct) // 100
            r = (total * pct) % 100
            bases.append(q)
            rems.append(r)
            base_total += q
        extra = total - base_total
        idxs = sorted(range(len(parsed)), key=lambda k: (-rems[k], k))
        bonus = [0] * len(parsed)
        for k in idxs[:extra]:
            bonus[k] = 1
        rows_out = []
        sum_hb = sum_rel = sum_now = sum_pend = 0
        for k, (nm, pct, hb, so) in enumerate(parsed):
            amount = bases[k] + bonus[k]
            held = u.div_he(amount * hb, 100)
            releasable = amount - held
            now = releasable if so else 0
            pending = 0 if so else releasable
            sum_hb += held
            sum_rel += releasable
            sum_now += now
            sum_pend += pending
            rows_out.append({"name": nm, "pct": pct, "holdback_pct": hb, "signed_off": so,
                             "amount_cents": amount, "holdback_cents": held, "release_cents": releasable,
                             "release_now_cents": now, "pending_cents": pending})
        all_signed = True
        for _, _, _, so in parsed:
            if not so:
                all_signed = False
                break
        return {"task_id": tid, "status": "valid", "contract_cents": total, "pct_total": 100,
                "milestone_cents": total, "holdback_cents": sum_hb, "release_cents": sum_rel,
                "release_now_cents": sum_now, "pending_cents": sum_pend,
                "all_signed_off": all_signed, "milestones": rows_out}

    CHECK_FNS = {
        "leg-governing-law-venue-card": fn_check_venue,
        "leg-h1b-paf-wage-posting-qa": fn_check_h1b,
        "leg-hipaa-accounting-disclose": fn_check_hipaa_acct,
        "leg-hipaa-breach-4factor-score": fn_check_hipaa_breach,
        "leg-holdback-release-mapper": fn_check_holdback,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_hr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        keys = ("categories", "retention_days", "automated_rights", "non_sale")
        missing = []
        for k in keys:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        cats = d.get("categories")
        if type(cats) is not list or not (1 <= len(cats) <= 10):
            return u.inv(tid, "bad_input")
        allowed = ("applicant", "employee", "health", "biometric", "location")
        for c in cats:
            if type(c) is not str or c not in allowed:
                return u.inv(tid, "bad_input")
        ret = u.int_in(d.get("retention_days"), 0, 3650)
        if ret is None:
            return u.inv(tid, "bad_input")
        auto = d.get("automated_rights")
        non = d.get("non_sale")
        if type(auto) is not bool or type(non) is not bool:
            return u.inv(tid, "bad_input")
        comp = bool(ret > 0 and auto and non)
        return {"task_id": tid, "status": "valid", "category_count": len(cats),
                "retention_days": ret, "automated_rights": auto, "non_sale": non, "compliant": comp}

    def fn_check_i9(tid, d, u):
        import datetime
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if "mode" not in d:
            return u.need(tid, ["mode"])
        mode = d.get("mode")
        if type(mode) is not str or mode not in ("json", "csv"):
            return u.inv(tid, "bad_input")
        recs = []
        if mode == "csv":
            if "rows_csv" not in d:
                return u.need(tid, ["rows_csv"])
            raw = d.get("rows_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, ("e", "h", "s1", "s2", "a", "b", "c"), max_rows=50)
            if type(rows) is not list or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for row in rows:
                if type(row) is not list or len(row) != 7:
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
            if "rows" not in d:
                return u.need(tid, ["rows"])
            rows = d.get("rows")
            if type(rows) is not list or len(rows) == 0:
                return u.inv(tid, "bad_input")
            for row in rows:
                if type(row) is not dict:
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
                if type(a) is not bool or type(b) is not bool or type(c) is not bool:
                    return u.inv(tid, "bad_input")
                recs.append((h, s1, s2, a, b, c))
        s1_ok = True
        s2_ok = True
        docs_ok = True
        for h, s1, s2, a, b, c in recs:
            if s1 > h:
                s1_ok = False
            day = h
            work = 0
            while work < 3:
                day = day + datetime.timedelta(days=1)
                if day.weekday() < 5:
                    work += 1
            if s2 > day:
                s2_ok = False
            if not (a or (b and c)):
                docs_ok = False
        comp = bool(s1_ok and s2_ok and docs_ok)
        return {"task_id": tid, "status": "valid", "records": len(recs),
                "s1_ok": s1_ok, "s2_ok": s2_ok, "docs_ok": docs_ok, "compliant": comp}

    def fn_check_urls(tid, d, u):
        pass
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("domain", "urls"):
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        dom = u.str_id(d.get("domain"), cap=80)
        if dom is None or " " in dom or "." not in dom:
            return u.inv(tid, "bad_input")
        dom = dom.lower()
        urls = d.get("urls")
        if type(urls) is not list or not (1 <= len(urls) <= 20):
            return u.inv(tid, "bad_input")
        scheme_ok = True
        domain_ok = True
        nongen = True
        noplace = True
        for x in urls:
            if type(x) is not str or len(x) > 512:
                return u.inv(tid, "bad_input")
            try:
                p = urllib.parse.urlsplit(x)
            except ValueError:
                p = None
            if p is None:
                scheme_ok = domain_ok = nongen = noplace = False
                continue
            if p.scheme != "https":
                scheme_ok = False
            host = (p.hostname or "").lower()
            if host != dom and not host.endswith("." + dom):
                domain_ok = False
            path = p.path or ""
            if path == "" or path == "/":
                nongen = False
            low = x.lower()
            if ("example." in low or "placeholder" in low or "yourdomain" in low
                    or host == "localhost" or host == "127.0.0.1"):
                noplace = False
        comp = bool(scheme_ok and domain_ok and nongen and noplace)
        return {"task_id": tid, "status": "valid", "url_count": len(urls),
                "scheme_ok": scheme_ok, "domain_ok": domain_ok, "nongeneric": nongen,
                "no_placeholder": noplace, "compliant": comp}

    def fn_check_ind(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("roster", "agreements"):
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        roster = d.get("roster")
        ags = d.get("agreements")
        if type(roster) is not list or not (1 <= len(roster) <= 50):
            return u.inv(tid, "bad_input")
        ros = []
        for r in roster:
            v = u.str_id(r, cap=40)
            if v is None:
                return u.inv(tid, "bad_input")
            ros.append(v)
        if type(ags) is not list or not (1 <= len(ags) <= 50):
            return u.inv(tid, "bad_input")
        signers = []
        advs = []
        coc_ok = True
        terms_ok = True
        adv_ok = True
        for a in ags:
            if type(a) is not dict:
                return u.inv(tid, "bad_input")
            s = u.str_id(a.get("s"), cap=40)
            if s is None:
                return u.inv(tid, "bad_input")
            adv = u.int_in(a.get("adv"), 1, 365)
            if adv is None:
                return u.inv(tid, "bad_input")
            coc = a.get("coc")
            terms = a.get("terms")
            if type(coc) is not bool or type(terms) is not bool:
                return u.inv(tid, "bad_input")
            signers.append(s)
            advs.append(adv)
            if adv != 20 and adv != 30:
                adv_ok = False
            if coc is False:
                coc_ok = False
            if terms is False:
                terms_ok = False
        bij = bool(len(signers) == len(ros) and len(set(signers)) == len(signers)
                   and set(signers) == set(ros))
        parity = all(v == advs[0] for v in advs)
        comp = bool(bij and adv_ok and parity and coc_ok and terms_ok)
        return {"task_id": tid, "status": "valid", "roster_count": len(ros),
                "bijection": bij, "timeframe_ok": adv_ok, "parity_ok": parity,
                "coc_ok": coc_ok, "terms_ok": terms_ok, "compliant": comp}

    def fn_check_indem(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = ("dir", "trig", "notice", "ctrl", "consent", "mitig")
        miss = []
        for k in req:
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        direction = d.get("dir")
        trig = d.get("trig")
        ctrl = d.get("ctrl")
        if type(direction) is not str or direction not in ("mutual", "one_way"):
            return u.inv(tid, "bad_input")
        if type(trig) is not str or trig not in ("third_party_claim", "ip_infringement"):
            return u.inv(tid, "bad_input")
        if type(ctrl) is not str or ctrl not in ("indemnifier", "indemnified"):
            return u.inv(tid, "bad_input")
        notice = d.get("notice")
        consent = d.get("consent")
        if type(notice) is not bool or type(consent) is not bool:
            return u.inv(tid, "bad_input")
        mitig = d.get("mitig")
        if type(mitig) is not list or not (1 <= len(mitig) <= 10):
            return u.inv(tid, "bad_input")
        allowed = ("procure", "modify", "replace", "cease")
        for m in mitig:
            if type(m) is not str or m not in allowed:
                return u.inv(tid, "bad_input")
        comp = bool(notice and consent)
        return {"task_id": tid, "status": "valid", "mutual": direction == "mutual",
                "trigger_ip": trig == "ip_infringement", "notice_ok": notice,
                "control_indemnifier": ctrl == "indemnifier", "consent_ok": consent,
                "mitigation_count": len(mitig), "compliant": comp}

    CHECK_FNS = {
        "leg-hr-employee-privacy-audit": fn_check_hr,
        "leg-i9-timeliness-doclist-qa": fn_check_i9,
        "leg-incorporated-policy-urls": fn_check_urls,
        "leg-indemnification-parity-qa": fn_check_ind,
        "leg-indemnity-defense-matrix": fn_check_indem,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Product feature spec JSON to GDPR Art. 35 DPIA mandatory-trigger report": "leg-dpia-trigger-screener",
  "Master agreement + schedule text to conflicting dual-definition JSON": "leg-duplicate-definition-lint",
  "Document production table with BegAttach/EndAttach to family split audit": "leg-ediscovery-family-integrity",
  "EDRM production load-file CSV to required metadata field & hash audit": "leg-edrm-metadata-overlay-qa",
  "Contract date clauses to execution, effective & billing chrono audit JSON": "leg-effective-term-chrono-lint",
  "Inadvertently produced Bates list + metadata to FRE 502(d) clawback log": "leg-fre502d-clawback-packet",
  "Employee disposable earnings + writ CSV to CCPA 25% / 30x-min-wage cap": "leg-garnishment-ccpa-25pct-cap",
  "Automated credit/hiring decision log to GDPR Art. 22 human-review audit": "leg-gdpr-art22-adms-appeal-log",
  "DPO role & org-chart reporting JSON to GDPR Art. 38(3)/(6) independence": "leg-gdpr-dpo-conflict-check",
  "GLBA Qualified Individual report draft to 16 CFR 314.4(i) checklist": "leg-glba-safeguards-board-rpt",
  "Dispute resolution clause text to law, venue, arbitration & fee JSON": "leg-governing-law-venue-card",
  "H-1B Public Access File CSV + ETA-9035 to prevailing-wage & 10d audit": "leg-h1b-paf-wage-posting-qa",
  "EHR disclosure log CSV to 45 CFR 164.528 6-year Accounting report": "leg-hipaa-accounting-disclose",
  "HIPAA security incident facts JSON to 4-factor risk assessment & 60d .ics": "leg-hipaa-breach-4factor-score",
  "Implementation contract holdback clause to milestone release & cent JSON": "leg-holdback-release-mapper",
  "Workplace monitoring & HR privacy notice to CPRA/GDPR employee elements": "leg-hr-employee-privacy-audit",
  "Employee Form I-9 audit CSV to Section 1/2 timing & List A/B/C audit": "leg-i9-timeliness-doclist-qa",
  "Contract text external URLs + link inventory to dead/unversioned JSON": "leg-incorporated-policy-urls",
  "Director & Officer indemnification agreements vs charter/bylaws to parity": "leg-indemnification-parity-qa",
  "Indemnification section text to trigger, notice, control & remedy JSON": "leg-indemnity-defense-matrix"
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
                return ["FIX: unknown workflow slug. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow slug; match the opening Subject/Ticket/Memo/Work Request title line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or renamed bullet key, or wrong JSON type.{cnt_hint} Copy ONLY the exact bullet keys from the memo; never invent keys from the title."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY bullet from the memo verbatim."]
        return [f"FIX: extracted payload disagrees with the memo bullets.{cnt_hint} Copy every bullet key and value verbatim without inventing, dropping, renaming, or reformatting."]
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
