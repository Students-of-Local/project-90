#!/usr/bin/env python3
"""Deterministic renderer for med-ihe-pix-pdq-iti-trace-match."""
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
    def r_pix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("trace_id", "query_ids", "response_ids") if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        if not isinstance(d["trace_id"], str) or u.str_id(d["trace_id"]) is None:
            return u.inv(tid, "bad_value")
        if not isinstance(d["query_ids"], str) or not isinstance(d["response_ids"], str):
            return u.inv(tid, "bad_value")
        qs = [x.strip() for x in d["query_ids"].split(",")]
        rs = [x.strip() for x in d["response_ids"].split(",")]
        if any(x == "" or u.str_id(x) is None for x in qs + rs):
            return u.inv(tid, "bad_value")
        if len(set(qs)) != len(qs) or len(set(rs)) != len(rs) or set(qs) != set(rs):
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "matched": len(qs)}

    def r_xdm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("index_ok", "readme_ok", "refs", "files") if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        iok, rok = d["index_ok"], d["readme_ok"]
        if isinstance(iok, bool) or not isinstance(iok, int) or isinstance(rok, bool) or not isinstance(rok, int):
            return u.inv(tid, "bad_value")
        iok, rok = u.int_in(iok, 0, 1), u.int_in(rok, 0, 1)
        if iok is None or rok is None:
            return u.inv(tid, "bad_value")
        maps = []
        for fld in ("refs", "files"):
            s = d[fld]
            if not isinstance(s, str):
                return u.inv(tid, "bad_value")
            m = {}
            for ent in s.split(";"):
                p = ent.split(",")
                if len(p) != 3:
                    return u.inv(tid, "bad_value")
                path = u.str_id(p[0])
                if path is None or len(p[1]) != 40:
                    return u.inv(tid, "bad_value")
                for ch in p[1]:
                    if ch not in "0123456789abcdefABCDEF":
                        return u.inv(tid, "bad_value")
                sz = u.csv_int(p[2], 0, 1000000000)
                if sz is None or path in m:
                    return u.inv(tid, "bad_value")
                m[path] = (p[1].lower(), sz)
            if not m:
                return u.inv(tid, "bad_value")
            maps.append(m)
        if iok != 1 or rok != 1:
            return u.inv(tid, "bad_value")
        refs, files = maps
        for k, v in refs.items():
            if files.get(k) != v:
                return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "matched": len(refs)}

    def r_xds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("submission_uuid", "doc_uuid", "patient_id", "author", "class_code", "type_code", "mime_type")
        miss = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        for k in req:
            if not isinstance(d[k], str):
                return u.inv(tid, "bad_value")
        def uuid_ok(s):
            if len(s) != 36:
                return False
            for i, ch in enumerate(s):
                if i in (8, 13, 18, 23):
                    if ch != "-":
                        return False
                elif ch not in "0123456789abcdefABCDEF":
                    return False
            return True
        def oid_ok(o):
            if not o or o[0] == "." or o[-1] == ".":
                return False
            return all(ch in "0123456789." for ch in o)
        def cx_ok(s):
            t = s.split("^")
            if len(t) != 4 or t[0] == "":
                return False
            z = t[3]
            return z.startswith("&") and z.endswith("&ISO") and oid_ok(z[1:-4])
        def xcn_ok(s):
            t = s.split("^")
            if len(t) < 5 or t[0] == "" or t[1] == "":
                return False
            return any(x.startswith("&") and x.endswith("&ISO") and oid_ok(x[1:-4]) for x in t[4:])
        def code_ok(s):
            p = s.split("-")
            return len(p) == 2 and p[0] != "" and p[1] != "" and all(ch in "0123456789" for x in p for ch in x)
        def mime_ok(s):
            if "/" not in s:
                return False
            a, b = s.split("/", 1)
            allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-."
            return a in ("application", "text", "image", "audio", "video") and b != "" and all(ch in allowed for ch in b)
        if not uuid_ok(d["submission_uuid"]) or not uuid_ok(d["doc_uuid"]):
            return u.inv(tid, "bad_value")
        if not cx_ok(d["patient_id"]) or not xcn_ok(d["author"]):
            return u.inv(tid, "bad_value")
        if not code_ok(d["class_code"]) or not code_ok(d["type_code"]) or not mime_ok(d["mime_type"]):
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "checks": 5}

    def r_sample(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        raw_rows = d.get("rows") if "rows" in d else None
        raw_csv = d.get("rows_csv") if "rows_csv" in d else None
        rows_present = raw_rows is not None and raw_rows != "" and raw_rows != []
        csv_present = raw_csv is not None and raw_csv != ""
        if not rows_present and not csv_present:
            return u.need(tid, ["rows"])
        def idx_ok(s, empty_ok):
            if empty_ok and s == "":
                return True
            if len(s) < 4 or len(s) > 24 or len(s) % 2 != 0:
                return False
            return all(ch in "ACGT" for ch in s)
        def ham(a, b):
            if len(a) != len(b):
                return 999
            return sum(1 for x, y in zip(a, b) if x != y)
        samples = []
        if rows_present:
            if not isinstance(raw_rows, list) or len(raw_rows) > 50:
                return u.inv(tid, "bad_value")
            for it in raw_rows:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_value")
                lv = it.get("lane")
                if isinstance(lv, bool) or not isinstance(lv, int):
                    return u.inv(tid, "bad_value")
                lane = u.int_in(lv, 1, 8)
                if lane is None:
                    return u.inv(tid, "bad_value")
                i1 = it.get("index1")
                i2 = it.get("index2", "")
                if i2 is None:
                    i2 = ""
                if not isinstance(i1, str) or not isinstance(i2, str):
                    return u.inv(tid, "bad_value")
                if not idx_ok(i1, False) or not idx_ok(i2, True):
                    return u.inv(tid, "bad_value")
                samples.append((lane, i1, i2))
        else:
            if not isinstance(raw_csv, str):
                return u.inv(tid, "bad_value")
            parsed = u.parse_csv(raw_csv, ("lane", "index1", "index2"), 50)
            if parsed is None:
                return u.inv(tid, "bad_value")
            if len(parsed) == 0:
                return u.need(tid, ["rows"])
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_value")
                if not all(isinstance(x, str) for x in row):
                    return u.inv(tid, "bad_value")
                lane = u.csv_int(row[0], 1, 8)
                if lane is None or not idx_ok(row[1], False) or not idx_ok(row[2], True):
                    return u.inv(tid, "bad_value")
                samples.append((lane, row[1], row[2]))
        by_lane = {}
        for lane, i1, i2 in samples:
            by_lane.setdefault(lane, []).append((i1, i2))
        min_d = 999
        for lane in by_lane:
            group = by_lane[lane]
            for a in range(len(group)):
                for b in range(a + 1, len(group)):
                    d1 = ham(group[a][0], group[b][0])
                    d2 = ham(group[a][1], group[b][1]) if group[a][1] and group[b][1] else 0
                    if d1 + d2 < min_d:
                        min_d = d1 + d2
        if min_d < 3:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "min_distance": min_d, "samples": len(samples)}

    def r_irb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        raw_s = d.get("studies") if "studies" in d else None
        raw_c = d.get("studies_csv") if "studies_csv" in d else None
        sp = raw_s is not None and raw_s != "" and raw_s != []
        cp = raw_c is not None and raw_c != ""
        if not sp and not cp:
            return u.need(tid, ["studies"])
        entries = []
        if sp:
            if not isinstance(raw_s, list) or len(raw_s) > 50:
                return u.inv(tid, "bad_value")
            for it in raw_s:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_value")
                protocol = it.get("protocol")
                if not isinstance(protocol, str) or u.str_id(protocol) is None:
                    return u.inv(tid, "bad_value")
                ap, en = it.get("approved_n"), it.get("enrolled_n")
                if isinstance(ap, bool) or not isinstance(ap, int) or isinstance(en, bool) or not isinstance(en, int):
                    return u.inv(tid, "bad_value")
                ap, en = u.int_in(ap, 1, 1000000), u.int_in(en, 0, 1000000)
                if ap is None or en is None:
                    return u.inv(tid, "bad_value")
                active = it.get("active")
                if not isinstance(active, bool):
                    return u.inv(tid, "bad_value")
                ad = it.get("approval_date")
                if not isinstance(ad, str) or u.parse_date(ad) is None:
                    return u.inv(tid, "bad_value")
                ind = it.get("ind_date")
                if ind is None or ind == "":
                    idate = None
                elif not isinstance(ind, str) or u.parse_date(ind) is None:
                    return u.inv(tid, "bad_value")
                else:
                    idate = u.parse_date(ind)
                if en > ap:
                    return u.inv(tid, "bad_value")
                entries.append((active, idate))
        else:
            if not isinstance(raw_c, str):
                return u.inv(tid, "bad_value")
            parsed = u.parse_csv(raw_c, ("protocol", "approved_n", "enrolled_n", "active", "approval_date", "ind_date"), 50)
            if parsed is None:
                return u.inv(tid, "bad_value")
            if len(parsed) == 0:
                return u.need(tid, ["studies"])
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 6:
                    return u.inv(tid, "bad_value")
                if not all(isinstance(x, str) for x in row):
                    return u.inv(tid, "bad_value")
                if u.str_id(row[0]) is None:
                    return u.inv(tid, "bad_value")
                ap, en = u.csv_int(row[1], 1, 1000000), u.csv_int(row[2], 0, 1000000)
                if ap is None or en is None:
                    return u.inv(tid, "bad_value")
                active = u.csv_bool(row[3])
                if active is None or u.parse_date(row[4]) is None:
                    return u.inv(tid, "bad_value")
                if row[5] == "":
                    idate = None
                else:
                    idate = u.parse_date(row[5])
                    if idate is None:
                        return u.inv(tid, "bad_value")
                if en > ap:
                    return u.inv(tid, "bad_value")
                entries.append((active, idate))
        events = sum((2 if a else 0) + (2 if (a and i is not None) else 0) for a, i in entries)
        return {"task_id": tid, "status": "valid", "studies": len(entries), "events": events}

    RENDER_FNS = {
        "med-ihe-pix-pdq-iti-trace-match": r_pix,
        "med-ihe-xdm-direct-zip-validator": r_xdm,
        "med-ihe-xdsb-ebxml-submission-lint": r_xds,
        "med-illumina-samplesheet-hamming": r_sample,
        "med-irb-continuing-review-cap-ics": r_irb,
    }
    return RENDER_FNS


def _init_b1():
    def render_stability(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "lab" not in d:
            return u.need(tid, ["lab"])
        if u.str_id(d.get("lab")) is None:
            return u.inv(tid, "invalid_input")
        if "condition" in d and u.str_id(d.get("condition")) is None:
            return u.inv(tid, "invalid_input")
        rows = []
        if "pulls_csv" in d:
            raw = d.get("pulls_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            got = u.parse_csv(raw, ("month", "potency", "impurity", "moisture"), max_rows=50)
            if got is None:
                return u.inv(tid, "invalid_input")
            for row in got:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "invalid_input")
                m = u.csv_int(row[0], 0, 120)
                p = u.csv_int(row[1], 0, 20000)
                i = u.csv_int(row[2], 0, 20000)
                w = u.csv_int(row[3], 0, 20000)
                if m is None or p is None or i is None or w is None:
                    return u.inv(tid, "invalid_input")
                rows.append((m, p, i, w))
        elif "pulls" in d:
            got = d.get("pulls")
            if not isinstance(got, list):
                return u.inv(tid, "invalid_input")
            for item in got:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                if "m" not in item or "p" not in item or "i" not in item or "w" not in item:
                    return u.inv(tid, "invalid_input")
                m = u.int_in(item.get("m"), 0, 120)
                p = u.int_in(item.get("p"), 0, 20000)
                i = u.int_in(item.get("i"), 0, 20000)
                w = u.int_in(item.get("w"), 0, 20000)
                if m is None or p is None or i is None or w is None:
                    return u.inv(tid, "invalid_input")
                rows.append((m, p, i, w))
        else:
            return u.need(tid, ["pulls"])
        n = len(rows)
        if n < 2 or n > 50:
            return u.inv(tid, "invalid_input")
        sx = sy = sxy = sx2 = 0
        pmin = 20001
        fails = 0
        for m, p, i, w in rows:
            sx += m
            sy += p
            sxy += m * p
            sx2 += m * m
            if p < pmin:
                pmin = p
            if p < 9500 or i > 300 or w > 500:
                fails += 1
        den = n * sx2 - sx * sx
        if den <= 0:
            return u.inv(tid, "invalid_input")
        slope = u.div_he(n * sxy - sx * sy, den)
        return {
            "task_id": tid,
            "status": "valid",
            "n": n,
            "fail_rows": fails,
            "within_spec": fails == 0,
            "potency_min": pmin,
            "potency_slope": slope,
        }

    def render_tat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "lab" not in d:
            return u.need(tid, ["lab"])
        if u.str_id(d.get("lab")) is None:
            return u.inv(tid, "invalid_input")
        if "specs" not in d:
            return u.need(tid, ["specs"])
        specs = d.get("specs")
        if not isinstance(specs, list) or len(specs) == 0 or len(specs) > 50:
            return u.inv(tid, "invalid_input")
        crs = []
        rvs = []
        on_time = 0
        n = 0
        for rec in specs:
            if not isinstance(rec, dict):
                return u.inv(tid, "invalid_input")
            if "a" not in rec or "p" not in rec or "c" not in rec or "r" not in rec:
                return u.inv(tid, "invalid_input")
            assay = rec.get("a")
            prio = rec.get("p")
            if not isinstance(assay, str) or (assay != "C" and assay != "H"):
                return u.inv(tid, "invalid_input")
            if not isinstance(prio, str) or (prio != "S" and prio != "R"):
                return u.inv(tid, "invalid_input")
            c = u.int_in(rec.get("c"), 0, 10000)
            r = u.int_in(rec.get("r"), 0, 10000)
            if c is None or r is None:
                return u.inv(tid, "invalid_input")
            crs.append(c)
            rvs.append(r)
            total = c + r
            limit = 60 if prio == "S" else 240
            if total < limit:
                on_time += 1
            n += 1
        pct = u.div_he(100 * on_time, n)
        sc = sorted(crs)
        sr = sorted(rvs)
        i50 = (50 * n + 99) // 100 - 1
        i90 = (90 * n + 99) // 100 - 1
        i95 = (95 * n + 99) // 100 - 1
        return {
            "task_id": tid,
            "status": "valid",
            "n": n,
            "on_time_pct": pct,
            "cr_p50": sc[i50],
            "cr_p90": sc[i90],
            "cr_p95": sc[i95],
            "rv_p50": sr[i50],
            "rv_p90": sr[i90],
            "rv_p95": sr[i95],
        }

    def render_tb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "lab" not in d:
            return u.need(tid, ["lab"])
        if u.str_id(d.get("lab")) is None:
            return u.inv(tid, "invalid_input")
        if "recs" not in d:
            return u.need(tid, ["recs"])
        recs = d.get("recs")
        if not isinstance(recs, list) or len(recs) == 0 or len(recs) > 50:
            return u.inv(tid, "invalid_input")
        n = 0
        smear_fail = 0
        culture_fail = 0
        elr_missing = 0
        for rec in recs:
            if not isinstance(rec, dict):
                return u.inv(tid, "invalid_input")
            if "s" not in rec or "w" not in rec or "e" not in rec:
                return u.inv(tid, "invalid_input")
            s = u.int_in(rec.get("s"), 0, 1000)
            w = u.int_in(rec.get("w"), 0, 52)
            e = rec.get("e")
            if s is None or w is None or not isinstance(e, bool):
                return u.inv(tid, "invalid_input")
            if s > 24:
                smear_fail += 1
            if w > 8:
                culture_fail += 1
            if not e:
                elr_missing += 1
            n += 1
        return {
            "task_id": tid,
            "status": "valid",
            "n": n,
            "smear_fail": smear_fail,
            "culture_fail": culture_fail,
            "elr_missing": elr_missing,
            "all_ok": smear_fail == 0 and culture_fail == 0 and elr_missing == 0,
        }

    def render_therm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "lab" not in d:
            return u.need(tid, ["lab"])
        if u.str_id(d.get("lab")) is None:
            return u.inv(tid, "invalid_input")
        need = []
        for key in ("cal", "read", "r", "pts"):
            if key not in d:
                need.append(key)
        if need:
            return u.need(tid, need)
        cal = u.parse_date(d.get("cal"))
        read = u.parse_date(d.get("read"))
        if cal is None or read is None:
            return u.inv(tid, "invalid_input")
        if read < cal:
            return u.inv(tid, "invalid_input")
        r = u.int_in(d.get("r"), -200000, 200000)
        if r is None:
            return u.inv(tid, "invalid_input")
        pts = d.get("pts")
        if not isinstance(pts, list) or len(pts) < 2 or len(pts) > 20:
            return u.inv(tid, "invalid_input")
        pairs = []
        for item in pts:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            if "t" not in item or "o" not in item:
                return u.inv(tid, "invalid_input")
            t = u.int_in(item.get("t"), -200000, 200000)
            o = u.int_in(item.get("o"), -20000, 20000)
            if t is None or o is None:
                return u.inv(tid, "invalid_input")
            pairs.append((t, o))
        pairs = sorted(pairs)
        for k in range(1, len(pairs)):
            if pairs[k][0] == pairs[k - 1][0]:
                return u.inv(tid, "invalid_input")
        if r <= pairs[0][0]:
            off = pairs[0][1]
        elif r >= pairs[-1][0]:
            off = pairs[-1][1]
        else:
            off = 0
            for k in range(len(pairs) - 1):
                t1, o1 = pairs[k]
                t2, o2 = pairs[k + 1]
                if t1 <= r <= t2:
                    off = o1 + u.div_he((o2 - o1) * (r - t1), t2 - t1)
                    break
        expired = (read - cal).days > 365
        return {
            "task_id": tid,
            "status": "valid",
            "offset_mc": off,
            "corrected_mc": r + off,
            "expired": expired,
        }

    def render_uds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "lab" not in d:
            return u.need(tid, ["lab"])
        if u.str_id(d.get("lab")) is None:
            return u.inv(tid, "invalid_input")
        need = []
        for key in ("c", "sg", "ph", "nit", "scr"):
            if key not in d:
                need.append(key)
        if need:
            return u.need(tid, need)
        c = u.int_in(d.get("c"), 0, 1000)
        sg = u.int_in(d.get("sg"), 900, 1100)
        ph = u.int_in(d.get("ph"), 300, 1000)
        nit = d.get("nit")
        if c is None or sg is None or ph is None or not isinstance(nit, bool):
            return u.inv(tid, "invalid_input")
        scr = d.get("scr")
        if not isinstance(scr, list) or len(scr) == 0 or len(scr) > 50:
            return u.inv(tid, "invalid_input")
        confirmed = 0
        unconfirmed = 0
        missed = 0
        for item in scr:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            if "d" not in item or "ia" not in item or "q" not in item or "cut" not in item:
                return u.inv(tid, "invalid_input")
            if u.str_id(item.get("d")) is None:
                return u.inv(tid, "invalid_input")
            ia = item.get("ia")
            if not isinstance(ia, bool):
                return u.inv(tid, "invalid_input")
            q = u.int_in(item.get("q"), 0, 10000000)
            cut = u.int_in(item.get("cut"), 1, 10000000)
            if q is None or cut is None:
                return u.inv(tid, "invalid_input")
            if ia:
                if q >= cut:
                    confirmed += 1
                else:
                    unconfirmed += 1
            elif q >= cut:
                missed += 1
        svt_ok = c >= 20 and 1003 <= sg <= 1030 and 450 <= ph <= 800 and not nit
        return {
            "task_id": tid,
            "status": "valid",
            "svt_ok": svt_ok,
            "confirmed": confirmed,
            "unconfirmed": unconfirmed,
            "missed": missed,
            "all_match": unconfirmed == 0 and missed == 0,
        }

    RENDER_FNS = {
        "med-lab-stability-ich-q1a-shelf-life": render_stability,
        "med-lab-tat-percentile-stat-routine": render_tat,
        "med-lab-tb-afbsmear-culture-tat": render_tb,
        "med-lab-thermometer-nist-cal-offset": render_therm,
        "med-lab-toxicology-uds-lcms-reflex": render_uds,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_liquid(tid, d, u):
        pmin = u.int_in(d.get("pipette_min_uL"), 1, 10000)
        pmax = u.int_in(d.get("pipette_max_uL"), 1, 10000)
        cap = u.int_in(d.get("well_capacity_uL"), 1, 100000)
        tr = d.get("transfers")
        if pmin is None or pmax is None or cap is None or pmin > pmax:
            return u.inv(tid, "bad_limit")
        if type(tr) is not list or len(tr) < 1 or len(tr) > 50:
            return u.inv(tid, "bad_rows")
        need_keys = {"src_rack", "src_well", "dst_rack", "dst_well", "vol_uL", "diluent_uL"}
        seen_src = set()
        dst_tot = {}
        out = []
        total = 0
        for item in tr:
            if type(item) is not dict or len(item) != 6 or set(item.keys()) != need_keys:
                return u.inv(tid, "bad_row")
            sr = u.str_id(item.get("src_rack"), 40)
            sw = u.str_id(item.get("src_well"), 40)
            dr = u.str_id(item.get("dst_rack"), 40)
            dw = u.str_id(item.get("dst_well"), 40)
            if sr is None or sw is None or dr is None or dw is None:
                return u.inv(tid, "bad_id")
            for z in (sr, sw, dr, dw):
                if "," in z or '"' in z or "\r" in z or "\n" in z:
                    return u.inv(tid, "bad_id")
            vol = u.int_in(item.get("vol_uL"), -1000000, 1000000)
            dil = u.int_in(item.get("diluent_uL"), -1000000, 1000000)
            if vol is None or dil is None:
                return u.inv(tid, "bad_vol")
            if vol < pmin or vol > pmax:
                return u.inv(tid, "vol_range")
            if dil < 0:
                return u.inv(tid, "bad_vol")
            if dil > 0 and (dil < pmin or dil > pmax):
                return u.inv(tid, "vol_range")
            sk = (sr, sw)
            if sk in seen_src:
                return u.inv(tid, "dup_src")
            seen_src.add(sk)
            dk = (dr, dw)
            nv = dst_tot.get(dk, 0) + vol + dil
            if nv > cap:
                return u.inv(tid, "well_cap")
            dst_tot[dk] = nv
            total += vol + dil
            out.append((dr, dw, sr, sw, vol, dil))
        out.sort()
        lines = ["src_rack,src_well,dst_rack,dst_well,vol_uL,diluent_uL"]
        for dr, dw, sr, sw, vol, dil in out:
            lines.append(sr + "," + sw + "," + dr + "," + dw + "," + str(vol) + "," + str(dil))
        return {"task_id": tid, "status": "valid", "rows": len(out), "total_uL": total, "worklist_csv": "\n".join(lines)}

    def fn_render_comp(tid, d, u):
        rows = d.get("rows")
        if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_rows")
        rk = {"local_code", "specimen", "container", "cpt", "loinc", "stability_hours"}
        compat = {"serum": {"SST"}, "plasma": {"EDTA", "HEPARIN", "CITRATE"},
                  "whole_blood": {"EDTA", "CITRATE"}, "urine": {"URINE"}}
        seen = set()
        for row in rows:
            if type(row) is not dict or len(row) != 6 or set(row.keys()) != rk:
                return u.inv(tid, "bad_row")
            lc = u.str_id(row.get("local_code"), 40)
            if lc is None:
                return u.inv(tid, "bad_code")
            if lc in seen:
                return u.inv(tid, "dup_code")
            seen.add(lc)
            cpt = row.get("cpt")
            if type(cpt) is not str or len(cpt) != 5 or cpt[0] != "8" or not all("0" <= c <= "9" for c in cpt):
                return u.inv(tid, "bad_cpt")
            code = row.get("loinc")
            if type(code) is not str or len(code) < 3 or len(code) > 7 or code[-2] != "-":
                return u.inv(tid, "bad_loinc")
            stem, ch = code[:-2], code[-1]
            if len(stem) < 1 or len(stem) > 5 or not all("0" <= c <= "9" for c in stem) or not ("0" <= ch <= "9"):
                return u.inv(tid, "bad_loinc")
            acc = 0
            pos = 0
            for c in reversed(stem):
                v = ord(c) - 48
                if pos == 0:
                    v += v
                    if v > 9:
                        v -= 9
                acc += v
                pos = 1 - pos
            if (10 - acc % 10) % 10 != ord(ch) - 48:
                return u.inv(tid, "bad_loinc")
            spec = row.get("specimen")
            if type(spec) is not str or spec not in compat:
                return u.inv(tid, "bad_spec")
            cont = row.get("container")
            if type(cont) is not str or cont not in compat[spec]:
                return u.inv(tid, "bad_cont")
            if u.int_in(row.get("stability_hours"), 1, 720) is None:
                return u.inv(tid, "bad_stab")
        return {"task_id": tid, "status": "valid", "rows": len(rows)}

    def fn_render_loinc(tid, d, u):
        code = d.get("code")
        if type(code) is not str or len(code) < 3 or len(code) > 7 or code[-2] != "-":
            return u.inv(tid, "bad_code")
        stem, ch = code[:-2], code[-1]
        if len(stem) < 1 or len(stem) > 5 or not all("0" <= c <= "9" for c in stem) or not ("0" <= ch <= "9"):
            return u.inv(tid, "bad_code")
        acc = 0
        pos = 0
        for c in reversed(stem):
            v = ord(c) - 48
            if pos == 0:
                v += v
                if v > 9:
                    v -= 9
            acc += v
            pos = 1 - pos
        want = (10 - acc % 10) % 10
        if want != ord(ch) - 48:
            return u.inv(tid, "bad_chk")
        comp = u.str_id(d.get("component"), 80)
        prop = u.str_id(d.get("property"), 80)
        tm = u.str_id(d.get("time"), 80)
        sysv = u.str_id(d.get("system"), 80)
        scale = u.str_id(d.get("scale"), 80)
        meth = u.str_id(d.get("method"), 80)
        if comp is None or prop is None or tm is None or sysv is None or scale is None or meth is None:
            return u.inv(tid, "bad_axis")
        props = {"MCnc", "SCnc", "ACnc", "CCnc", "NCnc", "Mass", "NCnt", "Prct", "Qn", "Ord", "Nom",
                 "Find", "Imp", "Ratio", "Time", "Vol", "Len", "Temp", "Pres", "Vel", "Type", "Num",
                 "Cnt", "Nar", "Doc", "Fcn", "Prid", "Inv", "MRat", "Catalog"}
        scales = {"Qn", "Ord", "Nom", "Doc", "Nar", "Text", "Set", "Mul", "Time", "Type", "Num"}
        if prop not in props:
            return u.inv(tid, "bad_prop")
        if scale not in scales:
            return u.inv(tid, "bad_scale")
        return {"task_id": tid, "status": "valid", "code": code, "check_digit": want, "axis_count": 6}

    def fn_render_doc(tid, d, u):
        code = d.get("code")
        if type(code) is not str or len(code) < 3 or len(code) > 7 or code[-2] != "-":
            return u.inv(tid, "bad_code")
        stem, ch = code[:-2], code[-1]
        if len(stem) < 1 or len(stem) > 5 or not all("0" <= c <= "9" for c in stem) or not ("0" <= ch <= "9"):
            return u.inv(tid, "bad_code")
        acc = 0
        pos = 0
        for c in reversed(stem):
            v = ord(c) - 48
            if pos == 0:
                v += v
                if v > 9:
                    v -= 9
            acc += v
            pos = 1 - pos
        if (10 - acc % 10) % 10 != ord(ch) - 48:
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

    def fn_render_local(tid, d, u):
        rows = d.get("rows")
        if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_rows")
        rk = {"local_code", "specimen", "result_type", "loinc_system", "loinc_scale", "deprecated"}
        specs = {"urine", "blood", "serum", "plasma"}
        types = {"numeric", "ordinal", "text"}
        scales = {"Qn", "Ord", "Nom"}
        syss = {"Serum", "Plasma", "Urine", "Whole blood"}
        for row in rows:
            if type(row) is not dict or len(row) != 6 or set(row.keys()) != rk:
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

    RENDER_FNS = {
        "med-lims-liquid-handler-worklist": fn_render_liquid,
        "med-lis-compendium-interface-audit": fn_render_comp,
        "med-loinc-code-mod10-check-digit": fn_render_loinc,
        "med-loinc-document-ontology-class": fn_render_doc,
        "med-loinc-local-compendium-audit": fn_render_local,
    }
    return RENDER_FNS


def _init_b3():
    ALLOWED_FIELDS["med-loinc-ucum-hl7-result-unit-audit"].add("units_csv")

    def fn_render_panel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_TYPE")
        fields = ("panel_code", "required_children", "actual_children")
        miss = [k for k in fields if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        for k in fields:
            if not isinstance(d[k], str):
                return u.inv(tid, "E_TYPE")

        def is_code(s):
            s = s.strip()
            if len(s) < 3 or len(s) > 10 or s.count("-") != 1:
                return False
            left, right = s.split("-")
            if not (1 <= len(left) <= 7) or len(right) != 1:
                return False
            if any(c < "0" or c > "9" for c in left):
                return False
            return "0" <= right <= "9"

        if not is_code(d["panel_code"]):
            return u.inv(tid, "E_LOINC")
        for k in ("required_children", "actual_children"):
            for tok in d[k].split(","):
                if not tok.strip() or not is_code(tok):
                    return u.inv(tid, "E_LOINC")
        req = {t.strip() for t in d["required_children"].split(",")}
        act = {t.strip() for t in d["actual_children"].split(",")}
        missing = req - act
        orphans = act - req
        return {
            "task_id": tid,
            "status": "valid",
            "required_count": len(req),
            "actual_count": len(act),
            "missing_count": len(missing),
            "orphan_count": len(orphans),
            "complete": not missing and not orphans,
        }

    def fn_render_order_obs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_TYPE")
        fields = ("orderable", "results")
        miss = [k for k in fields if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        for k in fields:
            if not isinstance(d[k], str):
                return u.inv(tid, "E_TYPE")

        def is_code(s):
            s = s.strip()
            if len(s) < 3 or len(s) > 10 or s.count("-") != 1:
                return False
            left, right = s.split("-")
            if not (1 <= len(left) <= 7) or len(right) != 1:
                return False
            return all("0" <= c <= "9" for c in left) and "0" <= right <= "9"

        def parse(s):
            roles = []
            for tok in s.split(","):
                parts = tok.strip().split("|")
                if len(parts) != 2:
                    return None
                code, role = parts[0].strip(), parts[1].strip()
                if role not in ("Order", "Observation", "Both") or not is_code(code):
                    return None
                roles.append(role)
            return roles

        ord_roles = parse(d["orderable"])
        res_roles = parse(d["results"])
        if ord_roles is None or res_roles is None:
            return u.inv(tid, "E_ROLE")
        ov = sum(1 for r in ord_roles if r == "Observation")
        rv = sum(1 for r in res_roles if r == "Order")
        return {
            "task_id": tid,
            "status": "valid",
            "orderable_count": len(ord_roles),
            "result_count": len(res_roles),
            "order_violations": ov,
            "result_violations": rv,
            "ok": ov == 0 and rv == 0,
        }

    def fn_render_cpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_TYPE")
        fields = ("loinc_code", "scale", "cpt_code", "method")
        miss = [k for k in fields if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        for k in fields:
            if not isinstance(d[k], str):
                return u.inv(tid, "E_TYPE")

        def is_code(s):
            s = s.strip()
            if len(s) < 3 or len(s) > 10 or s.count("-") != 1:
                return False
            left, right = s.split("-")
            if not (1 <= len(left) <= 7) or len(right) != 1:
                return False
            return all("0" <= c <= "9" for c in left) and "0" <= right <= "9"

        if not is_code(d["loinc_code"]):
            return u.inv(tid, "E_LOINC")
        cpt = d["cpt_code"].strip()
        if len(cpt) != 5 or any(c < "0" or c > "9" for c in cpt):
            return u.inv(tid, "E_CPT")
        scale = d["scale"].strip()
        if scale not in ("Qn", "Ord", "Nom"):
            return u.inv(tid, "E_SCALE")
        method = d["method"].strip()
        if method not in ("immunoassay", "lc_ms_ms", "qualitative"):
            return u.inv(tid, "E_METHOD")
        compat = method in ("immunoassay", "lc_ms_ms") if scale == "Qn" else method == "qualitative"
        return {
            "task_id": tid,
            "status": "valid",
            "compatible": compat,
            "quantitative": scale == "Qn",
        }

    def fn_render_ucum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_TYPE")
        miss = []
        if "lab_id" not in d or d["lab_id"] is None or d["lab_id"] == "":
            miss.append("lab_id")
        has_json = "units" in d and d["units"] is not None and d["units"] != ""
        has_csv = "units_csv" in d and d["units_csv"] is not None and d["units_csv"] != ""
        if not has_json and not has_csv:
            miss.append("units")
        if miss:
            return u.need(tid, miss)
        if not isinstance(d["lab_id"], str):
            return u.inv(tid, "E_TYPE")
        if len(d["lab_id"]) > 80:
            return u.inv(tid, "E_ID")

        def canon(x):
            t = x.strip()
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

        canon_list = []
        if has_json:
            arr = d["units"]
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "E_TYPE")
            for el in arr:
                if not isinstance(el, str):
                    return u.inv(tid, "E_TYPE")
                c = canon(el)
                if c is None:
                    return u.inv(tid, "E_BAD_UNIT")
                canon_list.append(c)
        else:
            raw = d["units_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "E_TYPE")
            rows = u.parse_csv(raw, ("unit", "value"), max_rows=50)
            if rows is None:
                return u.inv(tid, "E_CSV")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "E_CSV")
                if not isinstance(row[0], str):
                    return u.inv(tid, "E_TYPE")
                if u.csv_int(row[1], -1000000000, 1000000000) is None:
                    return u.inv(tid, "E_BAD_VALUE")
                c = canon(row[0])
                if c is None:
                    return u.inv(tid, "E_BAD_UNIT")
                canon_list.append(c)
        return {
            "task_id": tid,
            "status": "valid",
            "count": len(canon_list),
            "canonical": canon_list,
        }

    def fn_render_prop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "E_TYPE")
        fields = ("property", "unit")
        miss = [k for k in fields if k not in d or d[k] is None or d[k] == ""]
        if miss:
            return u.need(tid, miss)
        for k in fields:
            if not isinstance(d[k], str):
                return u.inv(tid, "E_TYPE")
        prop = d["property"].strip()
        unit = d["unit"].strip()
        if prop == "MCnc":
            allowed = ("mg/dL", "g/dL", "mg/L", "ug/mL", "mg/mL")
        elif prop == "SCnc":
            allowed = ("mmol/L", "mol/L", "umol/L", "meq/L")
        elif prop == "NCnc":
            allowed = ("10*3/uL", "10*6/uL", "/uL")
        elif prop == "Entitic":
            allowed = ("%", "fL", "pg")
        else:
            return u.inv(tid, "E_PROP")
        known = unit in (
            "mg/dL", "g/dL", "mg/L", "ug/mL", "mg/mL",
            "mmol/L", "mol/L", "umol/L", "meq/L",
            "10*3/uL", "10*6/uL", "/uL", "%", "fL", "pg",
        )
        if not known:
            return u.inv(tid, "E_UNIT")
        ok = unit in allowed
        return {
            "task_id": tid,
            "status": "valid",
            "compatible": ok,
            "mismatch": not ok,
        }

    RENDER_FNS = {
        "med-loinc-panel-hierarchy-tree-check": fn_render_panel,
        "med-loinc-panel-order-obs-split": fn_render_order_obs,
        "med-loinc-to-cpt-lab-mapping-check": fn_render_cpt,
        "med-loinc-ucum-hl7-result-unit-audit": fn_render_ucum,
        "med-loinc-ucum-property-unit-check": fn_render_prop,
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
