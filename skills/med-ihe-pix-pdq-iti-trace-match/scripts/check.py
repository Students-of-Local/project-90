#!/usr/bin/env python3
"""Clean-room independent verifier for med-ihe-pix-pdq-iti-trace-match."""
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
  "med-ihe-pix-pdq-iti-trace-match": "med-ihe-pix-pdq-iti-trace-match",
  "med-ihe-xdm-direct-zip-validator": "med-ihe-xdm-direct-zip-validator",
  "med-ihe-xdsb-ebxml-submission-lint": "med-ihe-xdsb-ebxml-submission-lint",
  "med-illumina-samplesheet-hamming": "med-illumina-samplesheet-hamming",
  "med-irb-continuing-review-cap-ics": "med-irb-continuing-review-cap-ics",
  "med-lab-stability-ich-q1a-shelf-life": "med-lab-stability-ich-q1a-shelf-life",
  "med-lab-tat-percentile-stat-routine": "med-lab-tat-percentile-stat-routine",
  "med-lab-tb-afbsmear-culture-tat": "med-lab-tb-afbsmear-culture-tat",
  "med-lab-thermometer-nist-cal-offset": "med-lab-thermometer-nist-cal-offset",
  "med-lab-toxicology-uds-lcms-reflex": "med-lab-toxicology-uds-lcms-reflex",
  "med-lims-liquid-handler-worklist": "med-lims-liquid-handler-worklist",
  "med-lis-compendium-interface-audit": "med-lis-compendium-interface-audit",
  "med-loinc-code-mod10-check-digit": "med-loinc-code-mod10-check-digit",
  "med-loinc-document-ontology-class": "med-loinc-document-ontology-class",
  "med-loinc-local-compendium-audit": "med-loinc-local-compendium-audit",
  "med-loinc-panel-hierarchy-tree-check": "med-loinc-panel-hierarchy-tree-check",
  "med-loinc-panel-order-obs-split": "med-loinc-panel-order-obs-split",
  "med-loinc-to-cpt-lab-mapping-check": "med-loinc-to-cpt-lab-mapping-check",
  "med-loinc-ucum-hl7-result-unit-audit": "med-loinc-ucum-hl7-result-unit-audit",
  "med-loinc-ucum-property-unit-check": "med-loinc-ucum-property-unit-check"
}
REQ_FIELDS = {
  "med-ihe-pix-pdq-iti-trace-match": [
    "trace_id",
    "query_ids",
    "response_ids"
  ],
  "med-ihe-xdm-direct-zip-validator": [
    "index_ok",
    "readme_ok",
    "refs",
    "files"
  ],
  "med-ihe-xdsb-ebxml-submission-lint": [
    "submission_uuid",
    "doc_uuid",
    "patient_id",
    "author",
    "class_code",
    "type_code",
    "mime_type"
  ],
  "med-illumina-samplesheet-hamming": [
    "rows"
  ],
  "med-irb-continuing-review-cap-ics": [
    "studies"
  ],
  "med-lab-stability-ich-q1a-shelf-life": [
    "lab"
  ],
  "med-lab-tat-percentile-stat-routine": [
    "lab",
    "specs"
  ],
  "med-lab-tb-afbsmear-culture-tat": [
    "lab",
    "recs"
  ],
  "med-lab-thermometer-nist-cal-offset": [
    "lab",
    "cal",
    "read",
    "r",
    "pts"
  ],
  "med-lab-toxicology-uds-lcms-reflex": [
    "lab",
    "c",
    "sg",
    "ph",
    "nit",
    "scr"
  ],
  "med-lims-liquid-handler-worklist": [
    "transfers",
    "pipette_min_uL",
    "pipette_max_uL",
    "well_capacity_uL"
  ],
  "med-lis-compendium-interface-audit": [
    "rows"
  ],
  "med-loinc-code-mod10-check-digit": [
    "code",
    "component",
    "property",
    "time",
    "system",
    "scale",
    "method"
  ],
  "med-loinc-document-ontology-class": [
    "code",
    "kind",
    "subject_domain",
    "role",
    "setting",
    "service"
  ],
  "med-loinc-local-compendium-audit": [
    "rows"
  ],
  "med-loinc-panel-hierarchy-tree-check": [
    "panel_code",
    "required_children",
    "actual_children"
  ],
  "med-loinc-panel-order-obs-split": [
    "orderable",
    "results"
  ],
  "med-loinc-to-cpt-lab-mapping-check": [
    "loinc_code",
    "scale",
    "cpt_code",
    "method"
  ],
  "med-loinc-ucum-hl7-result-unit-audit": [
    "lab_id",
    "units"
  ],
  "med-loinc-ucum-property-unit-check": [
    "property",
    "unit"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-ihe-pix-pdq-iti-trace-match": [
    "query_ids",
    "response_ids",
    "trace_id"
  ],
  "med-ihe-xdm-direct-zip-validator": [
    "files",
    "index_ok",
    "readme_ok",
    "refs"
  ],
  "med-ihe-xdsb-ebxml-submission-lint": [
    "author",
    "class_code",
    "doc_uuid",
    "mime_type",
    "patient_id",
    "submission_uuid",
    "type_code"
  ],
  "med-illumina-samplesheet-hamming": [
    "rows",
    "rows_csv"
  ],
  "med-irb-continuing-review-cap-ics": [
    "studies",
    "studies_csv"
  ],
  "med-lab-stability-ich-q1a-shelf-life": [
    "condition",
    "lab",
    "pulls",
    "pulls_csv"
  ],
  "med-lab-tat-percentile-stat-routine": [
    "lab",
    "specs"
  ],
  "med-lab-tb-afbsmear-culture-tat": [
    "lab",
    "recs"
  ],
  "med-lab-thermometer-nist-cal-offset": [
    "cal",
    "lab",
    "pts",
    "r",
    "read"
  ],
  "med-lab-toxicology-uds-lcms-reflex": [
    "c",
    "lab",
    "nit",
    "ph",
    "scr",
    "sg"
  ],
  "med-lims-liquid-handler-worklist": [
    "pipette_max_uL",
    "pipette_min_uL",
    "transfers",
    "well_capacity_uL"
  ],
  "med-lis-compendium-interface-audit": [
    "rows"
  ],
  "med-loinc-code-mod10-check-digit": [
    "code",
    "component",
    "method",
    "property",
    "scale",
    "system",
    "time"
  ],
  "med-loinc-document-ontology-class": [
    "code",
    "kind",
    "role",
    "service",
    "setting",
    "subject_domain"
  ],
  "med-loinc-local-compendium-audit": [
    "rows"
  ],
  "med-loinc-panel-hierarchy-tree-check": [
    "actual_children",
    "panel_code",
    "required_children"
  ],
  "med-loinc-panel-order-obs-split": [
    "orderable",
    "results"
  ],
  "med-loinc-to-cpt-lab-mapping-check": [
    "cpt_code",
    "loinc_code",
    "method",
    "scale"
  ],
  "med-loinc-ucum-hl7-result-unit-audit": [
    "lab_id",
    "units",
    "units_csv"
  ],
  "med-loinc-ucum-property-unit-check": [
    "property",
    "unit"
  ]
}.items()}
CSV_MODES = {
  "med-illumina-samplesheet-hamming": [
    "rows",
    "rows_csv"
  ],
  "med-irb-continuing-review-cap-ics": [
    "studies",
    "studies_csv"
  ],
  "med-lab-stability-ich-q1a-shelf-life": [
    "pulls",
    "pulls_csv"
  ],
  "med-loinc-ucum-hl7-result-unit-audit": [
    "units",
    "units_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            if payload[cf] is None or payload[cf] == "":
                miss.append(jf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def c_pix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = []
        for k in ("trace_id", "query_ids", "response_ids"):
            if k not in d or d[k] is None or d[k] == "":
                need.append(k)
        if need:
            return u.need(tid, need)
        t, q, r = d["trace_id"], d["query_ids"], d["response_ids"]
        if not isinstance(t, str) or u.str_id(t) is None:
            return u.inv(tid, "bad_value")
        if not isinstance(q, str) or not isinstance(r, str):
            return u.inv(tid, "bad_value")
        a, b = q.split(","), r.split(",")
        va, vb = set(), set()
        for x in a:
            y = x.strip()
            if y == "" or u.str_id(y) is None or y in va:
                return u.inv(tid, "bad_value")
            va.add(y)
        for x in b:
            y = x.strip()
            if y == "" or u.str_id(y) is None or y in vb:
                return u.inv(tid, "bad_value")
            vb.add(y)
        if va != vb:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "matched": len(va)}

    def c_xdm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("index_ok", "readme_ok", "refs", "files"):
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        a, b = d["index_ok"], d["readme_ok"]
        if isinstance(a, bool) or not isinstance(a, int) or isinstance(b, bool) or not isinstance(b, int):
            return u.inv(tid, "bad_value")
        a, b = u.int_in(a, 0, 1), u.int_in(b, 0, 1)
        if a is None or b is None:
            return u.inv(tid, "bad_value")
        out = []
        for fld in ("refs", "files"):
            raw = d[fld]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_value")
            table = {}
            for rec in raw.split(";"):
                cols = rec.split(",")
                if len(cols) != 3 or len(cols[1]) != 40:
                    return u.inv(tid, "bad_value")
                path = u.str_id(cols[0])
                if path is None or path in table:
                    return u.inv(tid, "bad_value")
                for ch in cols[1]:
                    if ch not in "0123456789abcdefABCDEF":
                        return u.inv(tid, "bad_value")
                size = u.csv_int(cols[2], 0, 1000000000)
                if size is None:
                    return u.inv(tid, "bad_value")
                table[path] = (cols[1].lower(), size)
            if len(table) == 0:
                return u.inv(tid, "bad_value")
            out.append(table)
        if a != 1 or b != 1:
            return u.inv(tid, "bad_value")
        for k in out[0]:
            if k not in out[1] or out[1][k] != out[0][k]:
                return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "matched": len(out[0])}

    def c_xds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("submission_uuid", "doc_uuid", "patient_id", "author", "class_code", "type_code", "mime_type")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        for k in req:
            if not isinstance(d[k], str):
                return u.inv(tid, "bad_value")
        def hex36(s):
            if len(s) != 36:
                return False
            for idx, ch in enumerate(s):
                if idx in (8, 13, 18, 23):
                    if ch != "-":
                        return False
                elif ch not in "0123456789abcdefABCDEF":
                    return False
            return True
        def oid(s):
            if len(s) == 0 or s[0] == "." or s[-1] == ".":
                return False
            for ch in s:
                if ch not in "0123456789.":
                    return False
            return True
        def cx(s):
            p = s.split("^")
            if len(p) != 4 or len(p[0]) == 0:
                return False
            z = p[3]
            if not z.startswith("&") or not z.endswith("&ISO"):
                return False
            return oid(z[1:-4])
        def xcn(s):
            p = s.split("^")
            if len(p) < 5 or p[0] == "" or p[1] == "":
                return False
            for z in p[4:]:
                if z.startswith("&") and z.endswith("&ISO") and oid(z[1:-4]):
                    return True
            return False
        def code(s):
            p = s.split("-")
            if len(p) != 2 or len(p[0]) == 0 or len(p[1]) == 0:
                return False
            for part in p:
                for ch in part:
                    if ch not in "0123456789":
                        return False
            return True
        def mime(s):
            if "/" not in s:
                return False
            a, b = s.split("/", 1)
            ok = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-."
            if a not in ("application", "text", "image", "audio", "video") or len(b) == 0:
                return False
            for ch in b:
                if ch not in ok:
                    return False
            return True
        if not hex36(d["submission_uuid"]) or not hex36(d["doc_uuid"]):
            return u.inv(tid, "bad_value")
        if not cx(d["patient_id"]) or not xcn(d["author"]):
            return u.inv(tid, "bad_value")
        if not code(d["class_code"]) or not code(d["type_code"]) or not mime(d["mime_type"]):
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "checks": 5}

    def c_sample(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        jr = d.get("rows") if "rows" in d else None
        cr = d.get("rows_csv") if "rows_csv" in d else None
        has_j = jr is not None and jr != "" and jr != []
        has_c = cr is not None and cr != ""
        if not has_j and not has_c:
            return u.need(tid, ["rows"])
        def valid_idx(s, allow_empty):
            if allow_empty and s == "":
                return True
            if len(s) < 4 or len(s) > 24 or len(s) % 2 != 0:
                return False
            for ch in s:
                if ch not in "ACGT":
                    return False
            return True
        def dist(a, b):
            if len(a) != len(b):
                return 999
            n = 0
            for x, y in zip(a, b):
                if x != y:
                    n += 1
            return n
        rows = []
        if has_j:
            if not isinstance(jr, list) or len(jr) > 50:
                return u.inv(tid, "bad_value")
            for rec in jr:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_value")
                lv = rec.get("lane")
                if isinstance(lv, bool) or not isinstance(lv, int):
                    return u.inv(tid, "bad_value")
                lane = u.int_in(lv, 1, 8)
                if lane is None:
                    return u.inv(tid, "bad_value")
                i1 = rec.get("index1")
                i2 = rec.get("index2", "")
                if i2 is None:
                    i2 = ""
                if not isinstance(i1, str) or not isinstance(i2, str):
                    return u.inv(tid, "bad_value")
                if not valid_idx(i1, False) or not valid_idx(i2, True):
                    return u.inv(tid, "bad_value")
                rows.append((lane, i1, i2))
        else:
            if not isinstance(cr, str):
                return u.inv(tid, "bad_value")
            table = u.parse_csv(cr, ("lane", "index1", "index2"), 50)
            if table is None:
                return u.inv(tid, "bad_value")
            if len(table) == 0:
                return u.need(tid, ["rows"])
            for line in table:
                if not isinstance(line, (list, tuple)) or len(line) != 3:
                    return u.inv(tid, "bad_value")
                for cell in line:
                    if not isinstance(cell, str):
                        return u.inv(tid, "bad_value")
                lane = u.csv_int(line[0], 1, 8)
                if lane is None or not valid_idx(line[1], False) or not valid_idx(line[2], True):
                    return u.inv(tid, "bad_value")
                rows.append((lane, line[1], line[2]))
        lanes = {}
        for lane, i1, i2 in rows:
            if lane not in lanes:
                lanes[lane] = []
            lanes[lane].append((i1, i2))
        md = 999
        for lane in lanes:
            g = lanes[lane]
            for x in range(len(g)):
                for y in range(x + 1, len(g)):
                    d1 = dist(g[x][0], g[y][0])
                    d2 = dist(g[x][1], g[y][1]) if len(g[x][1]) > 0 and len(g[y][1]) > 0 else 0
                    if d1 + d2 < md:
                        md = d1 + d2
        if md < 3:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "min_distance": md, "samples": len(rows)}

    def c_irb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        js = d.get("studies") if "studies" in d else None
        cs = d.get("studies_csv") if "studies_csv" in d else None
        has_j = js is not None and js != "" and js != []
        has_c = cs is not None and cs != ""
        if not has_j and not has_c:
            return u.need(tid, ["studies"])
        records = []
        if has_j:
            if not isinstance(js, list) or len(js) > 50:
                return u.inv(tid, "bad_value")
            for rec in js:
                if not isinstance(rec, dict):
                    return u.inv(tid, "bad_value")
                pid = rec.get("protocol")
                if not isinstance(pid, str) or u.str_id(pid) is None:
                    return u.inv(tid, "bad_value")
                a, b = rec.get("approved_n"), rec.get("enrolled_n")
                if isinstance(a, bool) or not isinstance(a, int) or isinstance(b, bool) or not isinstance(b, int):
                    return u.inv(tid, "bad_value")
                a, b = u.int_in(a, 1, 1000000), u.int_in(b, 0, 1000000)
                if a is None or b is None:
                    return u.inv(tid, "bad_value")
                act = rec.get("active")
                if not isinstance(act, bool):
                    return u.inv(tid, "bad_value")
                ad = rec.get("approval_date")
                if not isinstance(ad, str) or u.parse_date(ad) is None:
                    return u.inv(tid, "bad_value")
                ind = rec.get("ind_date")
                idate = None
                if ind is not None and ind != "":
                    if not isinstance(ind, str) or u.parse_date(ind) is None:
                        return u.inv(tid, "bad_value")
                    idate = u.parse_date(ind)
                if b > a:
                    return u.inv(tid, "bad_value")
                records.append((act, idate))
        else:
            if not isinstance(cs, str):
                return u.inv(tid, "bad_value")
            table = u.parse_csv(cs, ("protocol", "approved_n", "enrolled_n", "active", "approval_date", "ind_date"), 50)
            if table is None:
                return u.inv(tid, "bad_value")
            if len(table) == 0:
                return u.need(tid, ["studies"])
            for line in table:
                if not isinstance(line, (list, tuple)) or len(line) != 6:
                    return u.inv(tid, "bad_value")
                for cell in line:
                    if not isinstance(cell, str):
                        return u.inv(tid, "bad_value")
                if u.str_id(line[0]) is None:
                    return u.inv(tid, "bad_value")
                a, b = u.csv_int(line[1], 1, 1000000), u.csv_int(line[2], 0, 1000000)
                if a is None or b is None:
                    return u.inv(tid, "bad_value")
                act = u.csv_bool(line[3])
                if act is None or u.parse_date(line[4]) is None:
                    return u.inv(tid, "bad_value")
                if line[5] == "":
                    idate = None
                else:
                    idate = u.parse_date(line[5])
                    if idate is None:
                        return u.inv(tid, "bad_value")
                if b > a:
                    return u.inv(tid, "bad_value")
                records.append((act, idate))
        ev = 0
        for act, idate in records:
            if act:
                ev += 2
                if idate is not None:
                    ev += 2
        return {"task_id": tid, "status": "valid", "studies": len(records), "events": ev}

    CHECK_FNS = {
        "med-ihe-pix-pdq-iti-trace-match": c_pix,
        "med-ihe-xdm-direct-zip-validator": c_xdm,
        "med-ihe-xdsb-ebxml-submission-lint": c_xds,
        "med-illumina-samplesheet-hamming": c_sample,
        "med-irb-continuing-review-cap-ics": c_irb,
    }
    return CHECK_FNS


def _init_b1():
    def check_stability(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if not ("lab" in d):
            return u.need(tid, ["lab"])
        lab_ok = u.str_id(d.get("lab"))
        if lab_ok is None:
            return u.inv(tid, "invalid_input")
        if "condition" in d:
            if u.str_id(d.get("condition")) is None:
                return u.inv(tid, "invalid_input")
        parsed_rows = []
        if "pulls_csv" in d:
            csv_text = d.get("pulls_csv")
            if not isinstance(csv_text, str):
                return u.inv(tid, "invalid_input")
            table = u.parse_csv(csv_text, ("month", "potency", "impurity", "moisture"), max_rows=50)
            if table is None:
                return u.inv(tid, "invalid_input")
            for line in table:
                if not isinstance(line, (list, tuple)) or len(line) != 4:
                    return u.inv(tid, "invalid_input")
                a0 = u.csv_int(line[0], 0, 120)
                a1 = u.csv_int(line[1], 0, 20000)
                a2 = u.csv_int(line[2], 0, 20000)
                a3 = u.csv_int(line[3], 0, 20000)
                if a0 is None or a1 is None or a2 is None or a3 is None:
                    return u.inv(tid, "invalid_input")
                parsed_rows.append([a0, a1, a2, a3])
        elif "pulls" in d:
            arr = d.get("pulls")
            if not isinstance(arr, list):
                return u.inv(tid, "invalid_input")
            for entry in arr:
                if not isinstance(entry, dict):
                    return u.inv(tid, "invalid_input")
                if not ("m" in entry and "p" in entry and "i" in entry and "w" in entry):
                    return u.inv(tid, "invalid_input")
                a0 = u.int_in(entry.get("m"), 0, 120)
                a1 = u.int_in(entry.get("p"), 0, 20000)
                a2 = u.int_in(entry.get("i"), 0, 20000)
                a3 = u.int_in(entry.get("w"), 0, 20000)
                if a0 is None or a1 is None or a2 is None or a3 is None:
                    return u.inv(tid, "invalid_input")
                parsed_rows.append([a0, a1, a2, a3])
        else:
            return u.need(tid, ["pulls"])
        cnt = len(parsed_rows)
        if cnt < 2 or cnt > 50:
            return u.inv(tid, "invalid_input")
        sum_x = 0
        sum_y = 0
        sum_xx = 0
        sum_xy = 0
        low_p = None
        bad = 0
        for r in parsed_rows:
            x = r[0]
            y = r[1]
            imp = r[2]
            moi = r[3]
            sum_x += x
            sum_y += y
            sum_xx += x * x
            sum_xy += x * y
            if low_p is None or y < low_p:
                low_p = y
            if y < 9500 or imp > 300 or moi > 500:
                bad += 1
        div = cnt * sum_xx - sum_x * sum_x
        if div <= 0:
            return u.inv(tid, "invalid_input")
        slope_val = u.div_he(cnt * sum_xy - sum_x * sum_y, div)
        return {
            "task_id": tid,
            "status": "valid",
            "n": cnt,
            "fail_rows": bad,
            "within_spec": bad == 0,
            "potency_min": low_p,
            "potency_slope": slope_val,
        }

    def check_tat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if not ("lab" in d):
            return u.need(tid, ["lab"])
        if u.str_id(d.get("lab")) is None:
            return u.inv(tid, "invalid_input")
        if not ("specs" in d):
            return u.need(tid, ["specs"])
        rows = d.get("specs")
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "invalid_input")
        list_c = []
        list_r = []
        good = 0
        total_n = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            if not ("a" in row and "p" in row and "c" in row and "r" in row):
                return u.inv(tid, "invalid_input")
            av = row.get("a")
            pv = row.get("p")
            if not isinstance(av, str) or av not in ("C", "H"):
                return u.inv(tid, "invalid_input")
            if not isinstance(pv, str) or pv not in ("S", "R"):
                return u.inv(tid, "invalid_input")
            cv = u.int_in(row.get("c"), 0, 10000)
            rv = u.int_in(row.get("r"), 0, 10000)
            if cv is None or rv is None:
                return u.inv(tid, "invalid_input")
            list_c.append(cv)
            list_r.append(rv)
            if cv + rv < (60 if pv == "S" else 240):
                good += 1
            total_n += 1
        pct_val = u.div_he(100 * good, total_n)
        cs = sorted(list_c)
        rs = sorted(list_r)
        k50 = (50 * total_n + 99) // 100 - 1
        k90 = (90 * total_n + 99) // 100 - 1
        k95 = (95 * total_n + 99) // 100 - 1
        return {
            "task_id": tid,
            "status": "valid",
            "n": total_n,
            "on_time_pct": pct_val,
            "cr_p50": cs[k50],
            "cr_p90": cs[k90],
            "cr_p95": cs[k95],
            "rv_p50": rs[k50],
            "rv_p90": rs[k90],
            "rv_p95": rs[k95],
        }

    def check_tb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if not ("lab" in d):
            return u.need(tid, ["lab"])
        if u.str_id(d.get("lab")) is None:
            return u.inv(tid, "invalid_input")
        if not ("recs" in d):
            return u.need(tid, ["recs"])
        rows = d.get("recs")
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "invalid_input")
        cnt = 0
        sf = 0
        cf = 0
        em = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            if not ("s" in row and "w" in row and "e" in row):
                return u.inv(tid, "invalid_input")
            sh = u.int_in(row.get("s"), 0, 1000)
            ww = u.int_in(row.get("w"), 0, 52)
            ev = row.get("e")
            if sh is None or ww is None or not isinstance(ev, bool):
                return u.inv(tid, "invalid_input")
            if sh > 24:
                sf += 1
            if ww > 8:
                cf += 1
            if ev is False:
                em += 1
            cnt += 1
        return {
            "task_id": tid,
            "status": "valid",
            "n": cnt,
            "smear_fail": sf,
            "culture_fail": cf,
            "elr_missing": em,
            "all_ok": sf == 0 and cf == 0 and em == 0,
        }

    def check_therm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if not ("lab" in d):
            return u.need(tid, ["lab"])
        if u.str_id(d.get("lab")) is None:
            return u.inv(tid, "invalid_input")
        missing = []
        if "cal" not in d:
            missing.append("cal")
        if "read" not in d:
            missing.append("read")
        if "r" not in d:
            missing.append("r")
        if "pts" not in d:
            missing.append("pts")
        if missing:
            return u.need(tid, missing)
        cal_d = u.parse_date(d.get("cal"))
        read_d = u.parse_date(d.get("read"))
        if cal_d is None or read_d is None or read_d < cal_d:
            return u.inv(tid, "invalid_input")
        reading = u.int_in(d.get("r"), -200000, 200000)
        if reading is None:
            return u.inv(tid, "invalid_input")
        raw_pts = d.get("pts")
        if not isinstance(raw_pts, list) or len(raw_pts) < 2 or len(raw_pts) > 20:
            return u.inv(tid, "invalid_input")
        table = []
        for pt in raw_pts:
            if not isinstance(pt, dict):
                return u.inv(tid, "invalid_input")
            if not ("t" in pt and "o" in pt):
                return u.inv(tid, "invalid_input")
            tv = u.int_in(pt.get("t"), -200000, 200000)
            ov = u.int_in(pt.get("o"), -20000, 20000)
            if tv is None or ov is None:
                return u.inv(tid, "invalid_input")
            table.append((tv, ov))
        table.sort()
        for k in range(1, len(table)):
            if table[k][0] == table[k - 1][0]:
                return u.inv(tid, "invalid_input")
        offset = table[-1][1]
        if reading <= table[0][0]:
            offset = table[0][1]
        elif reading < table[-1][0]:
            for k in range(len(table) - 1):
                lo_t = table[k][0]
                hi_t = table[k + 1][0]
                if reading <= hi_t and reading >= lo_t:
                    delta_o = table[k + 1][1] - table[k][1]
                    offset = table[k][1] + u.div_he(delta_o * (reading - lo_t), hi_t - lo_t)
                    break
        return {
            "task_id": tid,
            "status": "valid",
            "offset_mc": offset,
            "corrected_mc": reading + offset,
            "expired": (read_d - cal_d).days > 365,
        }

    def check_uds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if not ("lab" in d):
            return u.need(tid, ["lab"])
        if u.str_id(d.get("lab")) is None:
            return u.inv(tid, "invalid_input")
        missing = []
        if "c" not in d:
            missing.append("c")
        if "sg" not in d:
            missing.append("sg")
        if "ph" not in d:
            missing.append("ph")
        if "nit" not in d:
            missing.append("nit")
        if "scr" not in d:
            missing.append("scr")
        if missing:
            return u.need(tid, missing)
        creat = u.int_in(d.get("c"), 0, 1000)
        spec_grav = u.int_in(d.get("sg"), 900, 1100)
        ph_val = u.int_in(d.get("ph"), 300, 1000)
        nitrite = d.get("nit")
        if creat is None or spec_grav is None or ph_val is None or not isinstance(nitrite, bool):
            return u.inv(tid, "invalid_input")
        screens = d.get("scr")
        if not isinstance(screens, list) or len(screens) < 1 or len(screens) > 50:
            return u.inv(tid, "invalid_input")
        ok_ia = 0
        bad_ia = 0
        missed_ia = 0
        for row in screens:
            if not isinstance(row, dict):
                return u.inv(tid, "invalid_input")
            if not ("d" in row and "ia" in row and "q" in row and "cut" in row):
                return u.inv(tid, "invalid_input")
            if u.str_id(row.get("d")) is None:
                return u.inv(tid, "invalid_input")
            ia_flag = row.get("ia")
            if not isinstance(ia_flag, bool):
                return u.inv(tid, "invalid_input")
            quant = u.int_in(row.get("q"), 0, 10000000)
            cutoff = u.int_in(row.get("cut"), 1, 10000000)
            if quant is None or cutoff is None:
                return u.inv(tid, "invalid_input")
            if ia_flag is True:
                if quant >= cutoff:
                    ok_ia += 1
                else:
                    bad_ia += 1
            else:
                if quant >= cutoff:
                    missed_ia += 1
        valid_specimen = creat >= 20 and 1003 <= spec_grav <= 1030 and 450 <= ph_val <= 800 and nitrite is False
        return {
            "task_id": tid,
            "status": "valid",
            "svt_ok": valid_specimen,
            "confirmed": ok_ia,
            "unconfirmed": bad_ia,
            "missed": missed_ia,
            "all_match": bad_ia == 0 and missed_ia == 0,
        }

    CHECK_FNS = {
        "med-lab-stability-ich-q1a-shelf-life": check_stability,
        "med-lab-tat-percentile-stat-routine": check_tat,
        "med-lab-tb-afbsmear-culture-tat": check_tb,
        "med-lab-thermometer-nist-cal-offset": check_therm,
        "med-lab-toxicology-uds-lcms-reflex": check_uds,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_liquid(tid, d, u):
        lo = u.int_in(d.get("pipette_min_uL"), 1, 10000)
        hi = u.int_in(d.get("pipette_max_uL"), 1, 10000)
        cap = u.int_in(d.get("well_capacity_uL"), 1, 100000)
        tr = d.get("transfers")
        if lo is None or hi is None or cap is None or lo > hi:
            return u.inv(tid, "bad_limit")
        if type(tr) is not list or not (1 <= len(tr) <= 50):
            return u.inv(tid, "bad_rows")
        keyset = {"src_rack", "src_well", "dst_rack", "dst_well", "vol_uL", "diluent_uL"}
        used = set()
        dest = {}
        recs = []
        grand = 0
        for rec in tr:
            if type(rec) is not dict or len(rec) != 6 or not all(k in keyset for k in rec.keys()):
                return u.inv(tid, "bad_row")
            sr = u.str_id(rec.get("src_rack"), 40)
            sw = u.str_id(rec.get("src_well"), 40)
            dr = u.str_id(rec.get("dst_rack"), 40)
            dw = u.str_id(rec.get("dst_well"), 40)
            if sr is None or sw is None or dr is None or dw is None:
                return u.inv(tid, "bad_id")
            if any(ord(c) < 32 for c in sr + sw + dr + dw) or any(c in sr + sw + dr + dw for c in ',"\r\n'):
                return u.inv(tid, "bad_id")
            v = u.int_in(rec.get("vol_uL"), -1000000, 1000000)
            x = u.int_in(rec.get("diluent_uL"), -1000000, 1000000)
            if v is None or x is None:
                return u.inv(tid, "bad_vol")
            if v < lo or v > hi:
                return u.inv(tid, "vol_range")
            if x < 0:
                return u.inv(tid, "bad_vol")
            if x > 0 and (x < lo or x > hi):
                return u.inv(tid, "vol_range")
            src = (sr, sw)
            if src in used:
                return u.inv(tid, "dup_src")
            used.add(src)
            dst = (dr, dw)
            s = dest.get(dst, 0) + v + x
            if s > cap:
                return u.inv(tid, "well_cap")
            dest[dst] = s
            grand += v + x
            recs.append((dr, dw, sr, sw, v, x))
        recs.sort()
        header = "src_rack,src_well,dst_rack,dst_well,vol_uL,diluent_uL"
        body = [header] + [",".join((sr, sw, dr, dw, str(v), str(x))) for dr, dw, sr, sw, v, x in recs]
        return {"task_id": tid, "status": "valid", "rows": len(recs), "total_uL": grand, "worklist_csv": "\n".join(body)}

    def fn_check_comp(tid, d, u):
        rows = d.get("rows")
        if type(rows) is not list or not (1 <= len(rows) <= 50):
            return u.inv(tid, "bad_rows")
        keys = {"local_code", "specimen", "container", "cpt", "loinc", "stability_hours"}
        mapping = {"serum": ("SST",), "plasma": ("EDTA", "HEPARIN", "CITRATE"),
                   "whole_blood": ("EDTA", "CITRATE"), "urine": ("URINE",)}
        codes = set()
        for row in rows:
            if type(row) is not dict or len(row) != 6 or not all(k in keys for k in row.keys()):
                return u.inv(tid, "bad_row")
            lc = u.str_id(row.get("local_code"), 40)
            if lc is None:
                return u.inv(tid, "bad_code")
            if lc in codes:
                return u.inv(tid, "dup_code")
            codes.add(lc)
            cpt = row.get("cpt")
            if type(cpt) is not str or len(cpt) != 5 or cpt[0] != "8":
                return u.inv(tid, "bad_cpt")
            if not ("0" <= cpt[1] <= "9" and "0" <= cpt[2] <= "9" and "0" <= cpt[3] <= "9" and "0" <= cpt[4] <= "9"):
                return u.inv(tid, "bad_cpt")
            code = row.get("loinc")
            if type(code) is not str or not (3 <= len(code) <= 7) or code[-2] != "-":
                return u.inv(tid, "bad_loinc")
            stem = code[:-2]
            last = code[-1]
            if not (1 <= len(stem) <= 5) or not all("0" <= c <= "9" for c in stem) or not ("0" <= last <= "9"):
                return u.inv(tid, "bad_loinc")
            tot = 0
            for i in range(len(stem)):
                dg = ord(stem[len(stem) - 1 - i]) - 48
                if i % 2 == 0:
                    dg *= 2
                    if dg > 9:
                        dg -= 9
                tot += dg
            if (10 - (tot % 10)) % 10 != ord(last) - 48:
                return u.inv(tid, "bad_loinc")
            spec = row.get("specimen")
            if type(spec) is not str or spec not in mapping:
                return u.inv(tid, "bad_spec")
            cont = row.get("container")
            if type(cont) is not str or cont not in mapping[spec]:
                return u.inv(tid, "bad_cont")
            if u.int_in(row.get("stability_hours"), 1, 720) is None:
                return u.inv(tid, "bad_stab")
        return {"task_id": tid, "status": "valid", "rows": len(rows)}

    def fn_check_loinc(tid, d, u):
        code = d.get("code")
        if type(code) is not str or not (3 <= len(code) <= 7) or code[-2] != "-":
            return u.inv(tid, "bad_code")
        stem = code[:-2]
        last = code[-1]
        if not (1 <= len(stem) <= 5) or not all("0" <= c <= "9" for c in stem) or not ("0" <= last <= "9"):
            return u.inv(tid, "bad_code")
        total = 0
        for i in range(len(stem)):
            dg = ord(stem[len(stem) - 1 - i]) - 48
            if i % 2 == 0:
                dg *= 2
                if dg > 9:
                    dg -= 9
            total += dg
        cd = (10 - (total % 10)) % 10
        if cd != ord(last) - 48:
            return u.inv(tid, "bad_chk")
        vals = []
        for k in ("component", "property", "time", "system", "scale", "method"):
            v = u.str_id(d.get(k), 80)
            if v is None:
                return u.inv(tid, "bad_axis")
            vals.append(v)
        props = {"MCnc", "SCnc", "ACnc", "CCnc", "NCnc", "Mass", "NCnt", "Prct", "Qn", "Ord", "Nom",
                 "Find", "Imp", "Ratio", "Time", "Vol", "Len", "Temp", "Pres", "Vel", "Type", "Num",
                 "Cnt", "Nar", "Doc", "Fcn", "Prid", "Inv", "MRat", "Catalog"}
        scales = {"Qn", "Ord", "Nom", "Doc", "Nar", "Text", "Set", "Mul", "Time", "Type", "Num"}
        if vals[1] not in props:
            return u.inv(tid, "bad_prop")
        if vals[4] not in scales:
            return u.inv(tid, "bad_scale")
        return {"task_id": tid, "status": "valid", "code": code, "check_digit": cd, "axis_count": 6}

    def fn_check_doc(tid, d, u):
        code = d.get("code")
        if type(code) is not str or not (3 <= len(code) <= 7) or code[-2] != "-":
            return u.inv(tid, "bad_code")
        stem = code[:-2]
        last = code[-1]
        if not (1 <= len(stem) <= 5) or not all("0" <= c <= "9" for c in stem) or not ("0" <= last <= "9"):
            return u.inv(tid, "bad_code")
        total = 0
        for i in range(len(stem)):
            dg = ord(stem[len(stem) - 1 - i]) - 48
            if i % 2 == 0:
                dg *= 2
                if dg > 9:
                    dg -= 9
            total += dg
        if (10 - (total % 10)) % 10 != ord(last) - 48:
            return u.inv(tid, "bad_chk")
        kind = u.str_id(d.get("kind"), 80)
        subj = u.str_id(d.get("subject_domain"), 80)
        role = u.str_id(d.get("role"), 80)
        sett = u.str_id(d.get("setting"), 80)
        svc = u.str_id(d.get("service"), 80)
        if kind is None or subj is None or role is None or sett is None or svc is None:
            return u.inv(tid, "bad_axis")
        kinds = {"Clinical Note", "Consult Note", "Progress Note", "Discharge Summary", "Procedure Note",
                 "Imaging Study", "Laboratory Report", "History and Physical", "Operative Note",
                 "Diagnostic Study Report"}
        subjs = {"Cardiology", "Dermatology", "Emergency Medicine", "Family Medicine", "Gastroenterology",
                 "General Medicine", "Hematology", "Infectious Disease", "Neurology", "Obstetrics",
                 "Oncology", "Orthopedics", "Pediatrics", "Psychiatry", "Radiology", "Surgery", "Urology",
                 "Pathology"}
        roles = {"Attending", "Consulting", "Resident", "Intern", "Nurse", "Technician", "Patient",
                 "Interpreter", "Primary Care Physician", "Referring Physician"}
        settings = {"Inpatient", "Outpatient", "Emergency Department", "Intensive Care Unit",
                    "Operating Room", "Laboratory", "Home", "Telehealth", "Radiology", "Pharmacy"}
        svcs = {"Medicine", "Surgery", "Pediatrics", "Obstetrics and Gynecology", "Psychiatry",
                "Emergency", "Radiology", "Pathology", "Anesthesiology", "Family Medicine", "Neurology",
                "Cardiology"}
        if kind not in kinds:
            return u.inv(tid, "bad_kind")
        if subj not in subjs:
            return u.inv(tid, "bad_subj")
        if role not in roles:
            return u.inv(tid, "bad_role")
        if sett not in settings:
            return u.inv(tid, "bad_set")
        if svc not in svcs:
            return u.inv(tid, "bad_svc")
        return {"task_id": tid, "status": "valid", "code": code, "axes_checked": 5}

    def fn_check_local(tid, d, u):
        rows = d.get("rows")
        if type(rows) is not list or not (1 <= len(rows) <= 50):
            return u.inv(tid, "bad_rows")
        keys = {"local_code", "specimen", "result_type", "loinc_system", "loinc_scale", "deprecated"}
        specs = {"urine", "blood", "serum", "plasma"}
        types = {"numeric", "ordinal", "text"}
        scales = {"Qn", "Ord", "Nom"}
        syss = {"Serum", "Plasma", "Urine", "Whole blood"}
        for row in rows:
            if type(row) is not dict or len(row) != 6 or not all(k in keys for k in row.keys()):
                return u.inv(tid, "bad_row")
            if u.str_id(row.get("local_code"), 40) is None:
                return u.inv(tid, "bad_code")
            spec = row.get("specimen")
            if type(spec) is not str or spec not in specs:
                return u.inv(tid, "bad_spec")
            rt = row.get("result_type")
            if type(rt) is not str or rt not in types:
                return u.inv(tid, "bad_type")
            sc = row.get("loinc_scale")
            if type(sc) is not str or sc not in scales:
                return u.inv(tid, "bad_scale")
            sy = row.get("loinc_system")
            if type(sy) is not str or sy not in syss:
                return u.inv(tid, "bad_sys")
            dep = row.get("deprecated")
            if type(dep) is not bool:
                return u.inv(tid, "bad_dep")
            if rt == "numeric" and sc in ("Ord", "Nom"):
                return u.inv(tid, "bad_scale")
            if spec == "urine" and sy in ("Serum", "Plasma"):
                return u.inv(tid, "bad_sys")
            if dep:
                return u.inv(tid, "deprecated")
        return {"task_id": tid, "status": "valid", "rows": len(rows)}

    CHECK_FNS = {
        "med-lims-liquid-handler-worklist": fn_check_liquid,
        "med-lis-compendium-interface-audit": fn_check_comp,
        "med-loinc-code-mod10-check-digit": fn_check_loinc,
        "med-loinc-document-ontology-class": fn_check_doc,
        "med-loinc-local-compendium-audit": fn_check_local,
    }
    return CHECK_FNS


def _init_b3():
    ALLOWED_FIELDS["med-loinc-ucum-hl7-result-unit-audit"].add("units_csv")

    def fn_check_panel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_TYPE")
        order = ("panel_code", "required_children", "actual_children")
        lacking = []
        for key in order:
            if key not in d or d[key] is None or d[key] == "":
                lacking.append(key)
        if lacking:
            return u.need(tid, lacking)
        for key in order:
            if not isinstance(d[key], str):
                return u.inv(tid, "E_TYPE")

        def valid_code(text):
            text = text.strip()
            if len(text) < 3 or len(text) > 10 or text.count("-") != 1:
                return False
            a, b = text.split("-")
            if len(a) < 1 or len(a) > 7 or len(b) != 1:
                return False
            if any(ch < "0" or ch > "9" for ch in a):
                return False
            return "0" <= b <= "9"

        if not valid_code(d["panel_code"]):
            return u.inv(tid, "E_LOINC")
        for key in ("required_children", "actual_children"):
            for item in d[key].split(","):
                if not item.strip() or not valid_code(item):
                    return u.inv(tid, "E_LOINC")
        need_set = {x.strip() for x in d["required_children"].split(",")}
        have_set = {x.strip() for x in d["actual_children"].split(",")}
        gaps = need_set - have_set
        extras = have_set - need_set
        return {
            "task_id": tid,
            "status": "valid",
            "required_count": len(need_set),
            "actual_count": len(have_set),
            "missing_count": len(gaps),
            "orphan_count": len(extras),
            "complete": len(gaps) == 0 and len(extras) == 0,
        }

    def fn_check_order_obs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_TYPE")
        keys = ("orderable", "results")
        missing = [k for k in keys if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        for k in keys:
            if not isinstance(d[k], str):
                return u.inv(tid, "E_TYPE")

        def loinc_ok(s):
            s = s.strip()
            if len(s) < 3 or len(s) > 10 or s.count("-") != 1:
                return False
            p, q = s.split("-")
            if not (1 <= len(p) <= 7) or len(q) != 1:
                return False
            return all("0" <= ch <= "9" for ch in p) and "0" <= q <= "9"

        def roles_of(s):
            out = []
            for cell in s.split(","):
                bits = cell.strip().split("|")
                if len(bits) != 2:
                    return None
                code, role = bits[0].strip(), bits[1].strip()
                if role not in ("Order", "Observation", "Both"):
                    return None
                if not loinc_ok(code):
                    return None
                out.append(role)
            return out

        a = roles_of(d["orderable"])
        b = roles_of(d["results"])
        if a is None or b is None:
            return u.inv(tid, "E_ROLE")
        bad_ord = 0
        for role in a:
            if role == "Observation":
                bad_ord += 1
        bad_res = 0
        for role in b:
            if role == "Order":
                bad_res += 1
        return {
            "task_id": tid,
            "status": "valid",
            "orderable_count": len(a),
            "result_count": len(b),
            "order_violations": bad_ord,
            "result_violations": bad_res,
            "ok": bad_ord == 0 and bad_res == 0,
        }

    def fn_check_cpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_TYPE")
        keys = ("loinc_code", "scale", "cpt_code", "method")
        missing = [k for k in keys if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        for k in keys:
            if not isinstance(d[k], str):
                return u.inv(tid, "E_TYPE")

        def code_ok(s):
            s = s.strip()
            if len(s) < 3 or len(s) > 10 or s.count("-") != 1:
                return False
            a, b = s.split("-")
            if len(a) < 1 or len(a) > 7 or len(b) != 1:
                return False
            return all("0" <= ch <= "9" for ch in a) and "0" <= b <= "9"

        if not code_ok(d["loinc_code"]):
            return u.inv(tid, "E_LOINC")
        cpt = d["cpt_code"].strip()
        if len(cpt) != 5 or any(ch < "0" or ch > "9" for ch in cpt):
            return u.inv(tid, "E_CPT")
        scale = d["scale"].strip()
        if scale not in ("Qn", "Ord", "Nom"):
            return u.inv(tid, "E_SCALE")
        method = d["method"].strip()
        if method not in ("immunoassay", "lc_ms_ms", "qualitative"):
            return u.inv(tid, "E_METHOD")
        is_qn = scale == "Qn"
        if is_qn:
            ok = method == "immunoassay" or method == "lc_ms_ms"
        else:
            ok = method == "qualitative"
        return {
            "task_id": tid,
            "status": "valid",
            "compatible": ok,
            "quantitative": is_qn,
        }

    def fn_check_ucum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_TYPE")
        lacking = []
        if "lab_id" not in d or d["lab_id"] is None or d["lab_id"] == "":
            lacking.append("lab_id")
        json_ok = "units" in d and d["units"] is not None and d["units"] != ""
        csv_ok = "units_csv" in d and d["units_csv"] is not None and d["units_csv"] != ""
        if not json_ok and not csv_ok:
            lacking.append("units")
        if lacking:
            return u.need(tid, lacking)
        lab = d["lab_id"]
        if not isinstance(lab, str):
            return u.inv(tid, "E_TYPE")
        if len(lab) > 80:
            return u.inv(tid, "E_ID")

        def normalize(s):
            t = s.strip()
            if t in ("uL", "ul", "µL", "μL", "mcL", "mcl"):
                return "uL"
            if t in ("K/uL", "k/uL", "K/ul", "k/ul"):
                return "10*3/uL"
            if t == "mg%":
                return "mg/dL"
            if t in ("mEq/L", "meq/L", "MEQ/L", "mEq/l"):
                return "meq/L"
            if t in ("g/dL", "g/dl", "G/DL"):
                return "g/dL"
            if t in ("IU/L", "iu/L", "iu/l", "IU/l"):
                return "[IU]/L"
            return None

        out_list = []
        if json_ok:
            values = d["units"]
            if not isinstance(values, list) or len(values) > 50:
                return u.inv(tid, "E_TYPE")
            for item in values:
                if not isinstance(item, str):
                    return u.inv(tid, "E_TYPE")
                mapped = normalize(item)
                if mapped is None:
                    return u.inv(tid, "E_BAD_UNIT")
                out_list.append(mapped)
        else:
            text = d["units_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "E_TYPE")
            table = u.parse_csv(text, ("unit", "value"), max_rows=50)
            if table is None:
                return u.inv(tid, "E_CSV")
            for line in table:
                if not isinstance(line, (list, tuple)) or len(line) != 2:
                    return u.inv(tid, "E_CSV")
                if not isinstance(line[0], str):
                    return u.inv(tid, "E_TYPE")
                if u.csv_int(line[1], -1000000000, 1000000000) is None:
                    return u.inv(tid, "E_BAD_VALUE")
                mapped = normalize(line[0])
                if mapped is None:
                    return u.inv(tid, "E_BAD_UNIT")
                out_list.append(mapped)
        return {
            "task_id": tid,
            "status": "valid",
            "count": len(out_list),
            "canonical": out_list,
        }

    def fn_check_prop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_TYPE")
        keys = ("property", "unit")
        missing = [k for k in keys if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        for k in keys:
            if not isinstance(d[k], str):
                return u.inv(tid, "E_TYPE")
        prop = d["property"].strip()
        unit = d["unit"].strip()
        if prop == "MCnc":
            group = ("mg/dL", "g/dL", "mg/L", "ug/mL", "mg/mL")
        elif prop == "SCnc":
            group = ("mmol/L", "mol/L", "umol/L", "meq/L")
        elif prop == "NCnc":
            group = ("10*3/uL", "10*6/uL", "/uL")
        elif prop == "Entitic":
            group = ("%", "fL", "pg")
        else:
            return u.inv(tid, "E_PROP")
        universe = (
            "mg/dL", "g/dL", "mg/L", "ug/mL", "mg/mL",
            "mmol/L", "mol/L", "umol/L", "meq/L",
            "10*3/uL", "10*6/uL", "/uL", "%", "fL", "pg",
        )
        if unit not in universe:
            return u.inv(tid, "E_UNIT")
        matches = unit in group
        return {
            "task_id": tid,
            "status": "valid",
            "compatible": matches,
            "mismatch": matches is False,
        }

    CHECK_FNS = {
        "med-loinc-panel-hierarchy-tree-check": fn_check_panel,
        "med-loinc-panel-order-obs-split": fn_check_order_obs,
        "med-loinc-to-cpt-lab-mapping-check": fn_check_cpt,
        "med-loinc-ucum-hl7-result-unit-audit": fn_check_ucum,
        "med-loinc-ucum-property-unit-check": fn_check_prop,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "IHE PIXm/PDQm & PIX/PDQ HL7/FHIR query-response trace audit table": "med-ihe-pix-pdq-iti-trace-match",
  "Direct Secure Messaging / IHE XDM ZIP package METADATA.XML & hash audit": "med-ihe-xdm-direct-zip-validator",
  "IHE XDS.b ProvideAndRegister ebXML submission-set & UUID/OID audit": "med-ihe-xdsb-ebxml-submission-lint",
  "Illumina SampleSheet.csv (v1/v2) index-barcode Hamming-distance collision": "med-illumina-samplesheet-hamming",
  "Active IRB study registry CSV to continuing-review .ics & enrollment cap": "med-irb-continuing-review-cap-ics",
  "ICH Q1A stability timepoint assay CSV (0/3/6/12/24m) to trend & spec check": "med-lab-stability-ich-q1a-shelf-life",
  "LIS specimen accession-receive-verify log to p50/p90/p95 TAT & % on-time": "med-lab-tat-percentile-stat-routine",
  "Mycobacteriology AFB smear 24h & TB PCR/culture reporting SLA audit": "med-lab-tb-afbsmear-culture-tat",
  "Lab NIST-traceable thermometer calibration certificate offset adjustment": "med-lab-thermometer-nist-cal-offset",
  "Urine drug screen immunoassay positives vs LC-MS/MS confirmatory & SVT": "med-lab-toxicology-uds-lcms-reflex",
  "Sample pooling/normalization spec to Hamilton/Tecan/Opentrons worklist": "med-lims-liquid-handler-worklist",
  "Hospital LIS test compendium table (Code/CPT/LOINC/Container/Temp) lint": "med-lis-compendium-interface-audit",
  "LOINC code ([0-9]{1,5}-[0-9]) Luhn/Mod-10 check-digit & 6-part axis lint": "med-loinc-code-mod10-check-digit",
  "Clinical document header codes to LOINC Document Ontology 5-axis table": "med-loinc-document-ontology-class",
  "Hospital LIS local test compendium vs LOINC System/Scale/Property check": "med-loinc-local-compendium-audit",
  "LOINC PanelAndForms hierarchy tree vs lab battery child-test completeness": "med-loinc-panel-hierarchy-tree-check",
  "LOINC Order-Only vs Observation-Only vs Both classification audit for EHR": "med-loinc-panel-order-obs-split",
  "LIS lab test catalog LOINC-to-CPT billing map consistency & unit audit": "med-loinc-to-cpt-lab-mapping-check",
  "Inbound HL7 OBX-6 / FHIR Observation units CSV to valid UCUM canonical": "med-loinc-ucum-hl7-result-unit-audit",
  "LOINC observation Property (MCnc/SCnc/NCnc/Entitic) vs UCUM unit check": "med-loinc-ucum-property-unit-check"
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
