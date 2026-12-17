#!/usr/bin/env python3
"""Deterministic renderer for med-hl7v2-vxu-immunization-cdc-lint."""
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
  "med-hl7v2-vxu-immunization-cdc-lint": "med-hl7v2-vxu-immunization-cdc-lint",
  "med-hl7v2-zsegment-local-map-eval": "med-hl7v2-zsegment-local-map-eval",
  "med-hplc-chromatogram-sst-metrics": "med-hplc-chromatogram-sst-metrics",
  "med-hpo-mondo-obo-dag-validator": "med-hpo-mondo-obo-dag-validator",
  "med-icd-o3-to-icd10cm-seer-map": "med-icd-o3-to-icd10cm-seer-map",
  "med-lab-hematology-rule-of-three": "med-lab-hematology-rule-of-three",
  "med-lab-histology-stain-inventory": "med-lab-histology-stain-inventory",
  "med-lab-iqcp-risk-mitigation-matrix": "med-lab-iqcp-risk-mitigation-matrix",
  "med-lab-linearity-amr-recovery-check": "med-lab-linearity-amr-recovery-check",
  "med-lab-lipid-friedewald-martin-calc": "med-lab-lipid-friedewald-martin-calc",
  "med-lab-lot-crossover-tea-bias-calc": "med-lab-lot-crossover-tea-bias-calc",
  "med-lab-molecular-contamination-wipe": "med-lab-molecular-contamination-wipe",
  "med-lab-newborn-screen-transit-sla": "med-lab-newborn-screen-transit-sla",
  "med-lab-osmotic-serial-dil-verify": "med-lab-osmotic-serial-dil-verify",
  "med-lab-pathology-block-slide-tie": "med-lab-pathology-block-slide-tie",
  "med-lab-phlebotomy-order-of-draw": "med-lab-phlebotomy-order-of-draw",
  "med-lab-pipette-gravimetric-cal-cv": "med-lab-pipette-gravimetric-cal-cv",
  "med-lab-poct-operator-competency": "med-lab-poct-operator-competency",
  "med-lab-proficiency-split-sample": "med-lab-proficiency-split-sample",
  "med-lab-qpcr-geomean-hk-norm": "med-lab-qpcr-geomean-hk-norm"
}
REQ_FIELDS = {
  "med-hl7v2-vxu-immunization-cdc-lint": [
    "rxa_cvx",
    "rxa_action",
    "rxa_lot",
    "rxa_exp",
    "rxa_mvx",
    "rxr_route",
    "rxr_site",
    "vis_edition",
    "gdti_barcode"
  ],
  "med-hl7v2-zsegment-local-map-eval": [
    "segment",
    "payload"
  ],
  "med-hplc-chromatogram-sst-metrics": [
    "tr1",
    "w1",
    "w05",
    "f",
    "tr2",
    "w2",
    "areas"
  ],
  "med-hpo-mondo-obo-dag-validator": [
    "id",
    "status",
    "alt_ids",
    "replaced_by",
    "edges"
  ],
  "med-icd-o3-to-icd10cm-seer-map": [
    "site",
    "histology",
    "behavior"
  ],
  "med-lab-hematology-rule-of-three": [
    "tol_pct"
  ],
  "med-lab-histology-stain-inventory": [
    "antibody",
    "lot",
    "expiry",
    "as_of",
    "control_pass",
    "completed_tests",
    "billed_tests",
    "cpt"
  ],
  "med-lab-iqcp-risk-mitigation-matrix": [
    "stages",
    "qcp_frequency",
    "signoff_date",
    "audit_year",
    "director"
  ],
  "med-lab-linearity-amr-recovery-check": [
    "stock_conc",
    "tea_pct"
  ],
  "med-lab-lipid-friedewald-martin-calc": [
    "tg_gate"
  ],
  "med-lab-lot-crossover-tea-bias-calc": [
    "old_vals",
    "new_vals",
    "tea_pct",
    "decision_levels"
  ],
  "med-lab-molecular-contamination-wipe": [
    "threshold",
    "swabs"
  ],
  "med-lab-newborn-screen-transit-sla": [
    "birth_date",
    "collection_date",
    "transit_hours",
    "state_limit_hours",
    "qns"
  ],
  "med-lab-osmotic-serial-dil-verify": [
    "initial_conc",
    "transfer_ul",
    "diluent_ul",
    "rows",
    "cols",
    "dead_ul"
  ],
  "med-lab-pathology-block-slide-tie": [
    "accession",
    "block_ids",
    "slide_ids",
    "rack_coords"
  ],
  "med-lab-phlebotomy-order-of-draw": [
    "tube_types",
    "volumes_ml"
  ],
  "med-lab-pipette-gravimetric-cal-cv": [
    "readings_ug",
    "z_ppm",
    "nominal_ul",
    "max_inaccuracy_ppm",
    "max_cv_ppm"
  ],
  "med-lab-poct-operator-competency": [
    "as_of",
    "operators"
  ],
  "med-lab-proficiency-split-sample": [
    "primary",
    "secondary",
    "max_bp"
  ],
  "med-lab-qpcr-geomean-hk-norm": [
    "housekeeping",
    "target"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-hl7v2-vxu-immunization-cdc-lint": [
    "gdti_barcode",
    "rxa_action",
    "rxa_cvx",
    "rxa_exp",
    "rxa_lot",
    "rxa_mvx",
    "rxr_route",
    "rxr_site",
    "vis_edition"
  ],
  "med-hl7v2-zsegment-local-map-eval": [
    "payload",
    "segment"
  ],
  "med-hplc-chromatogram-sst-metrics": [
    "areas",
    "f",
    "tr1",
    "tr2",
    "w05",
    "w1",
    "w2"
  ],
  "med-hpo-mondo-obo-dag-validator": [
    "alt_ids",
    "edges",
    "id",
    "replaced_by",
    "status"
  ],
  "med-icd-o3-to-icd10cm-seer-map": [
    "behavior",
    "histology",
    "site"
  ],
  "med-lab-hematology-rule-of-three": [
    "cbc_csv",
    "cbc_json",
    "tol_pct"
  ],
  "med-lab-histology-stain-inventory": [
    "antibody",
    "as_of",
    "billed_tests",
    "completed_tests",
    "control_pass",
    "cpt",
    "expiry",
    "lot"
  ],
  "med-lab-iqcp-risk-mitigation-matrix": [
    "audit_year",
    "director",
    "qcp_frequency",
    "signoff_date",
    "stages"
  ],
  "med-lab-linearity-amr-recovery-check": [
    "amr_csv",
    "amr_json",
    "stock_conc",
    "tea_pct"
  ],
  "med-lab-lipid-friedewald-martin-calc": [
    "lipid_csv",
    "lipid_json",
    "tg_gate"
  ],
  "med-lab-lot-crossover-tea-bias-calc": [
    "decision_levels",
    "new_vals",
    "old_vals",
    "tea_pct"
  ],
  "med-lab-molecular-contamination-wipe": [
    "swabs",
    "threshold"
  ],
  "med-lab-newborn-screen-transit-sla": [
    "birth_date",
    "collection_date",
    "qns",
    "state_limit_hours",
    "transit_hours"
  ],
  "med-lab-osmotic-serial-dil-verify": [
    "cols",
    "dead_ul",
    "diluent_ul",
    "initial_conc",
    "rows",
    "transfer_ul"
  ],
  "med-lab-pathology-block-slide-tie": [
    "accession",
    "block_ids",
    "rack_coords",
    "slide_ids"
  ],
  "med-lab-phlebotomy-order-of-draw": [
    "tube_types",
    "volumes_ml"
  ],
  "med-lab-pipette-gravimetric-cal-cv": [
    "max_cv_ppm",
    "max_inaccuracy_ppm",
    "nominal_ul",
    "readings_ug",
    "z_ppm"
  ],
  "med-lab-poct-operator-competency": [
    "as_of",
    "operators"
  ],
  "med-lab-proficiency-split-sample": [
    "max_bp",
    "primary",
    "secondary"
  ],
  "med-lab-qpcr-geomean-hk-norm": [
    "housekeeping",
    "target"
  ]
}.items()}
CSV_MODES = {
  "med-lab-hematology-rule-of-three": [
    "cbc_json",
    "cbc_csv"
  ],
  "med-lab-linearity-amr-recovery-check": [
    "amr_json",
    "amr_csv"
  ],
  "med-lab-lipid-friedewald-martin-calc": [
    "lipid_json",
    "lipid_csv"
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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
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
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_vxu(tid, d, u):
        req = ("rxa_cvx", "rxa_action", "rxa_lot", "rxa_exp", "rxa_mvx", "rxr_route", "rxr_site", "vis_edition", "gdti_barcode")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "invalid_payload")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        cvx = d["rxa_cvx"]
        if not isinstance(cvx, str) or not (1 <= len(cvx) <= 3) or any(c not in "0123456789" for c in cvx) or not (1 <= int(cvx) <= 999):
            return u.inv(tid, "invalid_payload")
        act = d["rxa_action"]
        if not isinstance(act, str) or act not in ("00", "01"):
            return u.inv(tid, "invalid_payload")
        if u.str_id(d["rxa_lot"], cap=40) is None:
            return u.inv(tid, "invalid_payload")
        if u.parse_date(d["rxa_exp"]) is None:
            return u.inv(tid, "invalid_payload")
        mvx = u.str_id(d["rxa_mvx"], cap=5)
        if mvx is None or not (2 <= len(mvx) <= 5) or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for c in mvx):
            return u.inv(tid, "invalid_payload")
        for key in ("rxr_route", "rxr_site"):
            val = u.str_id(d[key], cap=10)
            if val is None or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" for c in val):
                return u.inv(tid, "invalid_payload")
        if u.parse_date(d["vis_edition"]) is None:
            return u.inv(tid, "invalid_payload")
        gdti = d["gdti_barcode"]
        if not isinstance(gdti, str) or len(gdti) != 13 or any(c not in "0123456789" for c in gdti):
            return u.inv(tid, "invalid_payload")
        return {"task_id": tid, "status": "valid", "compliant": True, "checked": 9}

    def fn_render_zseg(tid, d, u):
        req = ("segment", "payload")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "invalid_payload")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        seg = d["segment"]
        pl = d["payload"]
        if not isinstance(seg, str) or seg not in ("ZPI", "ZIN", "ZEF"):
            return u.inv(tid, "invalid_payload")
        if not isinstance(pl, str) or len(pl) < 1 or len(pl) > 200:
            return u.inv(tid, "invalid_payload")
        parts = pl.split("|")
        if seg == "ZPI":
            if len(parts) != 3:
                return u.inv(tid, "invalid_payload")
            if u.str_id(parts[0], cap=40) is None or parts[1] not in ("A", "B", "C"):
                return u.inv(tid, "invalid_payload")
            p = parts[2]
            if not (1 <= len(p) <= 3) or any(c not in "0123456789" for c in p) or not (0 <= int(p) <= 999):
                return u.inv(tid, "invalid_payload")
        elif seg == "ZIN":
            if len(parts) != 2 or parts[0] not in ("I", "O") or u.parse_date(parts[1]) is None:
                return u.inv(tid, "invalid_payload")
        else:
            if len(parts) != 2:
                return u.inv(tid, "invalid_payload")
            p = parts[0]
            if not (1 <= len(p) <= 5) or any(c not in "0123456789" for c in p) or not (1 <= int(p) <= 99999):
                return u.inv(tid, "invalid_payload")
            if u.str_id(parts[1], cap=60) is None:
                return u.inv(tid, "invalid_payload")
        return {"task_id": tid, "status": "valid", "field_count": len(parts), "unmapped": 0, "schema_ok": True}

    def fn_render_hplc(tid, d, u):
        req = ("tr1", "w1", "w05", "f", "tr2", "w2", "areas")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "invalid_payload")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        tr1 = u.int_in(d["tr1"], 1, 1000000000)
        w1 = u.int_in(d["w1"], 1, 1000000000)
        w05 = u.int_in(d["w05"], 1, 1000000000)
        f = u.int_in(d["f"], 1, 1000000000)
        tr2 = u.int_in(d["tr2"], 1, 1000000000)
        w2 = u.int_in(d["w2"], 1, 1000000000)
        if tr1 is None or w1 is None or w05 is None or f is None or tr2 is None or w2 is None or tr2 <= tr1:
            return u.inv(tid, "invalid_payload")
        areas = d["areas"]
        if not isinstance(areas, (list, tuple)) or len(areas) < 3 or len(areas) > 12:
            return u.inv(tid, "invalid_payload")
        vals = []
        for x in areas:
            iv = u.int_in(x, 1, 1000000000)
            if iv is None:
                return u.inv(tid, "invalid_payload")
            vals.append(iv)
        n = len(vals)
        s1 = sum(vals)
        s2 = sum(x * x for x in vals)
        tailing_milli = u.div_he(w05 * 1000, 2 * f)
        plates = u.div_he(16 * tr1 * tr1, w1 * w1)
        resolution_milli = u.div_he(2 * (tr2 - tr1) * 1000, w1 + w2)
        rsd_ok = 2500 * n * (n * s2 - s1 * s1) <= (n - 1) * s1 * s1
        return {"task_id": tid, "status": "valid", "tailing_milli": tailing_milli, "plates": plates, "resolution_milli": resolution_milli, "rsd_ok": rsd_ok, "n_injections": n}

    def fn_render_obo(tid, d, u):
        req = ("id", "status", "alt_ids", "replaced_by", "edges")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "invalid_payload")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)

        def ok_id(s):
            if not isinstance(s, str) or len(s) > 40:
                return False
            if s.startswith("HP:"):
                p = s[3:]
                return len(p) == 7 and all(c in "0123456789" for c in p)
            if s.startswith("MONDO:"):
                p = s[6:]
                return len(p) == 7 and all(c in "0123456789" for c in p)
            if s.startswith("ORPHA:"):
                p = s[6:]
                return 1 <= len(p) <= 6 and all(c in "0123456789" for c in p)
            return False

        term = d["id"]
        if not ok_id(term):
            return u.inv(tid, "invalid_payload")
        st = d["status"]
        if not isinstance(st, str) or (st != "active" and st != "obsolete"):
            return u.inv(tid, "invalid_payload")
        alt = d["alt_ids"]
        if not isinstance(alt, list) or len(alt) > 200:
            return u.inv(tid, "invalid_payload")
        for x in alt:
            if not ok_id(x):
                return u.inv(tid, "invalid_payload")
        alt_set = set(alt)
        if len(alt_set) != len(alt):
            return u.inv(tid, "invalid_payload")
        rb = d["replaced_by"]
        if not isinstance(rb, str):
            return u.inv(tid, "invalid_payload")
        if st == "obsolete":
            if not ok_id(rb):
                return u.inv(tid, "invalid_payload")
        else:
            if rb != "":
                return u.inv(tid, "invalid_payload")
        edges = d["edges"]
        if not isinstance(edges, list) or len(edges) > 200:
            return u.inv(tid, "invalid_payload")
        pairs = []
        for e in edges:
            if not isinstance(e, str) or e.count("->") != 1:
                return u.inv(tid, "invalid_payload")
            a, b = e.split("->")
            if not ok_id(a) or not ok_id(b):
                return u.inv(tid, "invalid_payload")
            pairs.append((a, b))
        edge_set = set(pairs)
        nodes = {term}
        for a, b in edge_set:
            nodes.add(a)
            nodes.add(b)
        adj = {}
        indeg = {}
        for n in nodes:
            adj[n] = []
            indeg[n] = 0
        for a, b in edge_set:
            adj[a].append(b)
            indeg[b] += 1
        stack = [n for n in nodes if indeg[n] == 0]
        seen = 0
        while stack:
            n = stack.pop()
            seen += 1
            for m in adj[n]:
                indeg[m] -= 1
                if indeg[m] == 0:
                    stack.append(m)
        if seen != len(nodes):
            return u.inv(tid, "invalid_payload")
        return {"task_id": tid, "status": "valid", "acyclic": True, "nodes": len(nodes), "edges": len(edge_set), "alt_ids": len(alt_set)}

    def fn_render_icdo3(tid, d, u):
        req = ("site", "histology", "behavior")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "invalid_payload")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        site = d["site"]
        hist = d["histology"]
        beh = d["behavior"]
        if not isinstance(site, str) or len(site) != 4 or site[0] != "C":
            return u.inv(tid, "invalid_payload")
        sd = site[1:]
        if any(c not in "0123456789" for c in sd) or not (0 <= int(sd) <= 809):
            return u.inv(tid, "invalid_payload")
        if not isinstance(hist, str) or len(hist) != 4 or any(c not in "0123456789" for c in hist) or not (8000 <= int(hist) <= 9999):
            return u.inv(tid, "invalid_payload")
        if not isinstance(beh, str):
            return u.inv(tid, "invalid_payload")
        if beh == "2" or beh == "/2":
            b = "2"
        elif beh == "3" or beh == "/3":
            b = "3"
        elif beh == "6" or beh == "/6":
            b = "6"
        else:
            return u.inv(tid, "invalid_payload")
        code = None
        if b == "6":
            code = "C79.9"
        elif hist == "9140" and b == "3":
            code = "C46.9"
        elif site == "C509":
            if b == "3" and hist in ("8500", "8520", "8501"):
                code = "C50.919"
            elif b == "2" and (hist == "8500" or hist == "8520"):
                code = "D05.10"
        elif site == "C349":
            if b == "3" and hist in ("8140", "8070"):
                code = "C34.90"
            elif b == "2" and hist == "8140":
                code = "D02.20"
        elif site == "C180":
            if b == "3" and hist in ("8140", "8480"):
                code = "C18.9"
            elif b == "2" and hist == "8140":
                code = "D01.00"
        elif site == "C619":
            if b == "3" and hist in ("8140", "8000"):
                code = "C61"
            elif b == "2" and hist == "8140":
                code = "D07.5"
        elif site == "C421":
            if b == "3" and hist in ("8000", "8500"):
                code = "C91.00"
        if code is None:
            return u.inv(tid, "invalid_payload")
        return {"task_id": tid, "status": "valid", "icd10cm": code, "mapped": True}

    RENDER_FNS = {
        "med-hl7v2-vxu-immunization-cdc-lint": fn_render_vxu,
        "med-hl7v2-zsegment-local-map-eval": fn_render_zseg,
        "med-hplc-chromatogram-sst-metrics": fn_render_hplc,
        "med-hpo-mondo-obo-dag-validator": fn_render_obo,
        "med-icd-o3-to-icd10cm-seer-map": fn_render_icdo3,
    }

    V1 = {"rxa_cvx": "08", "rxa_action": "00", "rxa_lot": "LOT-A1", "rxa_exp": "2025-12-31", "rxa_mvx": "MSD", "rxr_route": "IM", "rxr_site": "LA", "vis_edition": "2024-08-01", "gdti_barcode": "1234567890123"}

    V1B = {"rxa_cvx": "141", "rxa_action": "01", "rxa_lot": "LOT-B7", "rxa_exp": "2026-06-30", "rxa_mvx": "PMC", "rxr_route": "SQ", "rxr_site": "RA", "vis_edition": "2025-01-10", "gdti_barcode": "9876543210987"}

    X1 = dict(V1, rxa_action="02")

    X1B = dict(V1B, vis_edition="2025-02-30")

    H1 = {"tr1": 1000, "w1": 100, "w05": 120, "f": 50, "tr2": 2200, "w2": 110, "areas": [100, 101, 99, 100, 102, 98]}

    H1B = {"tr1": 2500, "w1": 80, "w05": 96, "f": 40, "tr2": 3000, "w2": 90, "areas": [50, 51, 49, 50, 52, 48]}

    XH1 = dict(H1, w1=0)

    XH1B = dict(H1B, areas=[50, 51])

    O1 = {"id": "HP:0000001", "status": "active", "alt_ids": ["HP:0000111"], "replaced_by": "", "edges": ["HP:0000003->HP:0000001", "HP:0000002->HP:0000001"]}

    O1B = {"id": "MONDO:0000001", "status": "active", "alt_ids": ["MONDO:0000111"], "replaced_by": "", "edges": ["MONDO:0000003->MONDO:0000001"]}

    M2B = {"id": "MONDO:0000004", "status": "obsolete", "alt_ids": ["MONDO:0000005"], "replaced_by": "MONDO:0000001"}

    I1 = {"site": "C509", "histology": "8500", "behavior": "3"}

    I1B = {"site": "C509", "histology": "8520", "behavior": "3"}

    XI1 = dict(I1, behavior="9")

    XI1B = dict(I1B, site="X509")
    return RENDER_FNS


def _init_b1():
    def fn_render_cbc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "tol_pct" not in d or d.get("tol_pct") is None:
            missing.append("tol_pct")
        has_raw = (("cbc_json" in d and d.get("cbc_json") is not None) or
                   ("cbc_csv" in d and d.get("cbc_csv") is not None))
        if not has_raw:
            missing.append("cbc_json")
        if missing:
            return u.need(tid, sorted(missing))
        raw = d.get("cbc_json") if d.get("cbc_json") is not None else d.get("cbc_csv")
        tol = u.int_in(d.get("tol_pct"), 0, 50)
        if tol is None:
            return u.inv(tid, "bad_tolerance")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_csv")
        rows = u.parse_csv(raw, ("rbc", "hgb", "hct"), max_rows=50)
        if rows is None:
            return u.inv(tid, "bad_csv")
        if not rows:
            return u.inv(tid, "empty_csv")
        out = []
        for i, row in enumerate(rows):
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_row")
            rbc = u.csv_int(row[0], 1, 150)
            hgb = u.csv_int(row[1], 1, 300)
            hct = u.csv_int(row[2], 1, 800)
            if rbc is None or hgb is None or hct is None:
                return u.inv(tid, "bad_value")
            mcv = u.div_he(hct * 10, rbc)
            mchc = u.div_he(hgb * 100, hct)
            flags = []
            if abs(3 * rbc - hgb) * 100 > tol * hgb:
                flags.append("rule_rbc_hgb_fail")
            if abs(3 * hgb - hct) * 100 > tol * hct:
                flags.append("rule_hgb_hct_fail")
            if mcv < 60 or mcv > 120:
                flags.append("mcv_flag")
            if mchc < 30 or mchc > 38:
                flags.append("mchc_flag")
            out.append({"index": i, "mcv": mcv, "mchc": mchc, "flags": flags})
        return {"task_id": tid, "status": "valid", "row_count": len(out), "rows": out}

    def fn_render_ihc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need_keys = ("antibody", "lot", "expiry", "as_of", "control_pass",
                     "completed_tests", "billed_tests", "cpt")
        missing = [k for k in need_keys if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        antibody = u.str_id(d.get("antibody"), cap=80)
        if antibody is None:
            return u.inv(tid, "bad_antibody")
        lot = u.str_id(d.get("lot"), cap=80)
        if lot is None:
            return u.inv(tid, "bad_lot")
        cpt = u.str_id(d.get("cpt"), cap=80)
        if cpt is None:
            return u.inv(tid, "bad_cpt")
        expiry = u.parse_date(d.get("expiry"))
        if expiry is None:
            return u.inv(tid, "bad_expiry")
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        cp = d.get("control_pass")
        if not isinstance(cp, bool):
            return u.inv(tid, "bad_control_pass")
        completed = u.int_in(d.get("completed_tests"), 0, 10000)
        if completed is None:
            return u.inv(tid, "bad_completed_tests")
        billed = u.int_in(d.get("billed_tests"), 0, 10000)
        if billed is None:
            return u.inv(tid, "bad_billed_tests")
        expired = as_of > expiry
        billing_match = completed == billed
        qc_pass = cp and not expired
        flags = []
        if not cp:
            flags.append("control_fail")
        if expired:
            flags.append("lot_expired")
        if not billing_match:
            flags.append("billing_mismatch")
        return {
            "task_id": tid, "status": "valid", "qc_pass": qc_pass,
            "expired": expired, "billing_match": billing_match, "flags": flags,
        }

    def fn_render_iqcp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need_keys = ("stages", "qcp_frequency", "signoff_date", "audit_year", "director")
        missing = [k for k in need_keys if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, sorted(missing))
        raw = d.get("stages")
        if not isinstance(raw, list):
            return u.inv(tid, "bad_stages")
        if len(raw) != 5:
            return u.inv(tid, "bad_stage_coverage")
        for item in raw:
            if not isinstance(item, str):
                return u.inv(tid, "bad_stages")
        stage_set = set(raw)
        required = {"Specimen", "TestSystem", "Reagent", "Environment", "Personnel"}
        if stage_set != required:
            return u.inv(tid, "bad_stage_coverage")
        freq = d.get("qcp_frequency")
        if not isinstance(freq, str) or freq not in {"daily", "weekly", "monthly"}:
            return u.inv(tid, "bad_qcp_frequency")
        signoff = u.parse_date(d.get("signoff_date"))
        if signoff is None:
            return u.inv(tid, "bad_signoff_date")
        year = u.int_in(d.get("audit_year"), 1900, 2200)
        if year is None:
            return u.inv(tid, "bad_audit_year")
        director = u.str_id(d.get("director"), cap=80)
        if director is None:
            return u.inv(tid, "bad_director")
        signoff_ok = signoff.year == year
        flags = []
        if not signoff_ok:
            flags.append("signoff_year_mismatch")
        return {
            "task_id": tid, "status": "valid", "stage_count": len(raw),
            "stages": sorted(raw), "qcp_frequency": freq,
            "signoff_ok": signoff_ok, "flags": flags,
        }

    def fn_render_amr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("stock_conc", "tea_pct"):
            if k not in d or d.get(k) is None:
                missing.append(k)
        has_raw = (("amr_json" in d and d.get("amr_json") is not None) or
                   ("amr_csv" in d and d.get("amr_csv") is not None))
        if not has_raw:
            missing.append("amr_json")
        if missing:
            return u.need(tid, sorted(missing))
        raw = d.get("amr_json") if d.get("amr_json") is not None else d.get("amr_csv")
        stock = u.int_in(d.get("stock_conc"), 1, 1000000)
        if stock is None:
            return u.inv(tid, "bad_stock_conc")
        tea = u.int_in(d.get("tea_pct"), 0, 100)
        if tea is None:
            return u.inv(tid, "bad_tea_pct")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_csv")
        rows = u.parse_csv(raw, ("ratio_num", "ratio_den", "measured"), max_rows=50)
        if rows is None:
            return u.inv(tid, "bad_csv")
        if not rows:
            return u.inv(tid, "empty_csv")
        expected_list = []
        recoveries = []
        flags = []
        out_idx = 0
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_row")
            rn = u.csv_int(row[0], 1, 1000)
            rd = u.csv_int(row[1], 1, 1000)
            measured = u.csv_int(row[2], 0, 10000000)
            if rn is None or rd is None or measured is None:
                return u.inv(tid, "bad_value")
            expected = u.div_he(stock * rn, rd)
            if expected <= 0:
                return u.inv(tid, "bad_expected")
            recovery = u.div_he(measured * 100, expected)
            if abs(recovery - 100) > tea and "recovery_out_of_tea" not in flags:
                flags.append("recovery_out_of_tea")
            expected_list.append(expected)
            recoveries.append(recovery)
            out_idx += 1
        max_d2 = 0
        for i in range(len(recoveries) - 2):
            d2 = abs(recoveries[i + 2] - 2 * recoveries[i + 1] + recoveries[i])
            if d2 > max_d2:
                max_d2 = d2
        max_d3 = 0
        for i in range(len(recoveries) - 3):
            d3 = abs(recoveries[i + 3] - 3 * recoveries[i + 2] + 3 * recoveries[i + 1] - recoveries[i])
            if d3 > max_d3:
                max_d3 = d3
        if max_d2 > tea:
            flags.append("second_order_nonlinearity")
        if max_d3 > tea:
            flags.append("third_order_nonlinearity")
        return {
            "task_id": tid, "status": "valid", "row_count": out_idx,
            "expected": expected_list, "recoveries": recoveries,
            "max_second_diff": max_d2, "max_third_diff": max_d3,
            "linear_ok": not flags, "flags": flags,
        }

    def fn_render_lipid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "tg_gate" not in d or d.get("tg_gate") is None:
            missing.append("tg_gate")
        has_raw = (("lipid_json" in d and d.get("lipid_json") is not None) or
                   ("lipid_csv" in d and d.get("lipid_csv") is not None))
        if not has_raw:
            missing.append("lipid_json")
        if missing:
            return u.need(tid, sorted(missing))
        raw = d.get("lipid_json") if d.get("lipid_json") is not None else d.get("lipid_csv")
        gate = u.int_in(d.get("tg_gate"), 0, 1000)
        if gate is None:
            return u.inv(tid, "bad_tg_gate")
        if not isinstance(raw, str):
            return u.inv(tid, "bad_csv")
        rows = u.parse_csv(raw, ("tc", "hdl", "tg"), max_rows=50)
        if rows is None:
            return u.inv(tid, "bad_csv")
        if not rows:
            return u.inv(tid, "empty_csv")
        out = []
        for i, row in enumerate(rows):
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_row")
            tc = u.csv_int(row[0], 1, 2000)
            hdl = u.csv_int(row[1], 1, 500)
            tg = u.csv_int(row[2], 1, 5000)
            if tc is None or hdl is None or tg is None:
                return u.inv(tid, "bad_value")
            non_hdl = tc - hdl
            if non_hdl < 0:
                return u.inv(tid, "bad_non_hdl")
            suppressed = tg >= gate
            fried = None if suppressed else non_hdl - u.div_he(tg, 5)
            if tg < 100:
                factor = 4
            elif tg < 200:
                factor = 5
            elif tg < 300:
                factor = 6
            elif tg < 400:
                factor = 7
            else:
                factor = 8
            martin = non_hdl - u.div_he(tg, factor)
            flags = []
            if suppressed:
                flags.append("friedewald_suppressed")
            elif fried is not None and fried < 0:
                flags.append("friedewald_negative")
            if martin < 0:
                flags.append("martin_negative")
            out.append({
                "index": i, "non_hdl": non_hdl, "friedewald": fried,
                "martin_factor": factor, "martin_ldl": martin, "flags": flags,
            })
        return {
            "task_id": tid, "status": "valid", "tg_gate": gate,
            "row_count": len(out), "rows": out,
        }

    RENDER_FNS = {
        "med-lab-hematology-rule-of-three": fn_render_cbc,
        "med-lab-histology-stain-inventory": fn_render_ihc,
        "med-lab-iqcp-risk-mitigation-matrix": fn_render_iqcp,
        "med-lab-linearity-amr-recovery-check": fn_render_amr,
        "med-lab-lipid-friedewald-martin-calc": fn_render_lipid,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_lot(tid, d, u):
        from fractions import Fraction
        req = ("old_vals", "new_vals", "tea_pct", "decision_levels")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        def rnd(fr):
            n, q = fr.numerator, fr.denominator
            return -u.div_he(-n, q) if n < 0 else u.div_he(n, q)
        old = d["old_vals"]
        if not isinstance(old, list) or not (2 <= len(old) <= 12):
            return u.inv(tid, "bad_old_vals")
        ov = []
        for x in old:
            v = u.int_in(x, 1, 100000)
            if v is None:
                return u.inv(tid, "bad_old_vals")
            ov.append(v)
        new = d["new_vals"]
        if not isinstance(new, list) or len(new) != len(ov):
            return u.inv(tid, "bad_new_vals")
        nv = []
        for x in new:
            v = u.int_in(x, 1, 100000)
            if v is None:
                return u.inv(tid, "bad_new_vals")
            nv.append(v)
        tea = u.int_in(d["tea_pct"], 1, 100)
        if tea is None:
            return u.inv(tid, "bad_tea_pct")
        lv = d["decision_levels"]
        if not isinstance(lv, list) or not (1 <= len(lv) <= 12):
            return u.inv(tid, "bad_decision_levels")
        levels = []
        for x in lv:
            v = u.int_in(x, 1, 100000)
            if v is None:
                return u.inv(tid, "bad_decision_levels")
            levels.append(v)
        n = len(ov)
        sx, sy = sum(ov), sum(nv)
        sxx = sum(x * x for x in ov)
        sxy = sum(ov[i] * nv[i] for i in range(n))
        den = n * sxx - sx * sx
        if den == 0:
            return u.inv(tid, "zero_variance")
        slope = Fraction(n * sxy - sx * sy, den)
        intercept = Fraction(sy, n) - slope * Fraction(sx, n)
        bt = Fraction(0, 1)
        for i in range(n):
            bt += Fraction(nv[i] - ov[i], ov[i])
        mb = bt * 100 / n
        checks = []
        allok = True
        for L in levels:
            bp = (slope * L + intercept - L) * 100 / L
            ok = abs(bp) <= tea
            allok = allok and ok
            checks.append({"level": L, "bias_millipct": rnd(bp * 1000), "within_tea": ok})
        return {"task_id": tid, "status": "valid", "n": n, "mean_bias_millipct": rnd(mb * 1000),
                "slope_x1000": rnd(slope * 1000), "intercept_x1000": rnd(intercept * 1000),
                "decision_checks": checks, "all_within_tea": allok}

    def fn_render_wipe(tid, d, u):
        req = ("threshold", "swabs")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        th = u.int_in(d["threshold"], 1, 60)
        if th is None:
            return u.inv(tid, "bad_threshold")
        sw = d["swabs"]
        if not isinstance(sw, list) or not (1 <= len(sw) <= 20):
            return u.inv(tid, "bad_swabs")
        pre = post = neg = pos = 0
        failed = []
        for i, item in enumerate(sw):
            if not isinstance(item, dict):
                return u.inv(tid, "bad_swab")
            if "id" not in item or "ct" not in item or "phase" not in item or len(item) != 3:
                return u.inv(tid, "bad_swab")
            if u.str_id(item["id"], cap=40) is None:
                return u.inv(tid, "bad_id")
            ph = item["phase"]
            if not isinstance(ph, str) or ph not in ("pre", "post"):
                return u.inv(tid, "bad_phase")
            ct = item["ct"]
            if ct == "Undetermined":
                isneg = True
            else:
                c = u.int_in(ct, 1, 60)
                if c is None:
                    return u.inv(tid, "bad_ct")
                isneg = c > th
            if ph == "pre":
                pre += 1
            else:
                post += 1
            if isneg:
                neg += 1
            else:
                pos += 1
                failed.append(i)
        return {"task_id": tid, "status": "valid", "total": len(sw), "pre_count": pre, "post_count": post,
                "negative_count": neg, "positive_count": pos, "failed_indices": failed, "all_negative": pos == 0}

    def fn_render_nbs(tid, d, u):
        req = ("birth_date", "collection_date", "transit_hours", "state_limit_hours", "qns")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        birth = u.parse_date(d["birth_date"])
        if birth is None:
            return u.inv(tid, "bad_birth_date")
        coll = u.parse_date(d["collection_date"])
        if coll is None:
            return u.inv(tid, "bad_collection_date")
        transit = u.int_in(d["transit_hours"], 0, 1000)
        if transit is None:
            return u.inv(tid, "bad_transit_hours")
        limit = u.int_in(d["state_limit_hours"], 0, 1000)
        if limit is None or limit not in (24, 48):
            return u.inv(tid, "bad_state_limit")
        qns = d["qns"]
        if type(qns) is not bool:
            return u.inv(tid, "bad_qns")
        days = (coll - birth).days
        if days < 0:
            return u.inv(tid, "collection_before_birth")
        ge24 = days >= 1
        tok = transit <= limit
        return {"task_id": tid, "status": "valid", "days_after_birth": days, "collection_ge_24h": ge24,
                "transit_ok": tok, "qns": qns, "accepted": bool(ge24 and tok and not qns)}

    def fn_render_dil(tid, d, u):
        from fractions import Fraction
        req = ("initial_conc", "transfer_ul", "diluent_ul", "rows", "cols", "dead_ul")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        def rnd(fr):
            n, q = fr.numerator, fr.denominator
            return -u.div_he(-n, q) if n < 0 else u.div_he(n, q)
        init = u.int_in(d["initial_conc"], 1, 1000000)
        if init is None:
            return u.inv(tid, "bad_initial_conc")
        tr = u.int_in(d["transfer_ul"], 1, 1000)
        if tr is None:
            return u.inv(tid, "bad_transfer_ul")
        dil = u.int_in(d["diluent_ul"], 0, 1000)
        if dil is None:
            return u.inv(tid, "bad_diluent_ul")
        rows = u.int_in(d["rows"], 1, 12)
        if rows is None:
            return u.inv(tid, "bad_rows")
        cols = u.int_in(d["cols"], 1, 12)
        if cols is None:
            return u.inv(tid, "bad_cols")
        dead = u.int_in(d["dead_ul"], 0, 1000)
        if dead is None:
            return u.inv(tid, "bad_dead_ul")
        conc = Fraction(init, 1)
        factor = Fraction(tr, tr + dil)
        vals = [rnd(conc * 1000)]
        for _ in range(1, cols):
            conc *= factor
            vals.append(rnd(conc * 1000))
        grid = [list(vals) for _ in range(rows)]
        dead_ok = dil >= dead
        return {"task_id": tid, "status": "valid", "rows": rows, "cols": cols, "grid": grid,
                "dead_volume_ok": dead_ok, "all_ok": dead_ok}

    def fn_render_path(tid, d, u):
        import re
        req = ("accession", "block_ids", "slide_ids", "rack_coords")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, sorted(miss))
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        acc = u.str_id(d["accession"], cap=40)
        if acc is None or not re.fullmatch(r"[A-Z][0-9]{2}-[0-9]{5}", acc):
            return u.inv(tid, "bad_accession")
        raw_b = d["block_ids"]
        if not isinstance(raw_b, list) or not (1 <= len(raw_b) <= 30):
            return u.inv(tid, "bad_block_ids")
        blist = []
        for x in raw_b:
            s = u.str_id(x, cap=10)
            if s is None or not re.fullmatch(r"[A-Z][0-9]{1,2}", s):
                return u.inv(tid, "bad_block_id")
            blist.append(s)
        if len(set(blist)) != len(blist):
            return u.inv(tid, "dup_block")
        bset = set(blist)
        raw_s = d["slide_ids"]
        if not isinstance(raw_s, list) or not (0 <= len(raw_s) <= 60):
            return u.inv(tid, "bad_slide_ids")
        pat = re.compile(r"^([A-Z][0-9]{2}-[0-9]{5})-([A-Z][0-9]{1,2})-([1-9][0-9]?)$")
        seen = set()
        counts = {b: 0 for b in blist}
        for x in raw_s:
            s = u.str_id(x, cap=40)
            if s is None:
                return u.inv(tid, "bad_slide_id")
            m = pat.fullmatch(s)
            if m is None:
                return u.inv(tid, "bad_slide_id")
            if m.group(1) != acc:
                return u.inv(tid, "accession_mismatch")
            if m.group(2) not in bset:
                return u.inv(tid, "unknown_block")
            if s in seen:
                return u.inv(tid, "dup_slide")
            seen.add(s)
            counts[m.group(2)] += 1
        raw_r = d["rack_coords"]
        if not isinstance(raw_r, list) or len(raw_r) != len(blist):
            return u.inv(tid, "bad_rack_coords")
        rlist = []
        for x in raw_r:
            s = u.str_id(x, cap=10)
            if s is None or not re.fullmatch(r"R[0-9]{1,2}-C[0-9]{1,2}", s):
                return u.inv(tid, "bad_rack")
            rlist.append(s)
        if len(set(rlist)) != len(rlist):
            return u.inv(tid, "dup_rack")
        without = sum(1 for b in blist if counts[b] == 0)
        return {"task_id": tid, "status": "valid", "block_count": len(blist), "slide_count": len(raw_s),
                "blocks_without_slides": without, "all_blocks_stained": without == 0,
                "rack_count": len(rlist), "rack_ok": True}

    RENDER_FNS = {
        "med-lab-lot-crossover-tea-bias-calc": fn_render_lot,
        "med-lab-molecular-contamination-wipe": fn_render_wipe,
        "med-lab-newborn-screen-transit-sla": fn_render_nbs,
        "med-lab-osmotic-serial-dil-verify": fn_render_dil,
        "med-lab-pathology-block-slide-tie": fn_render_path,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_clsi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("tube_types", "volumes_ml")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        types = d["tube_types"]
        vols = d["volumes_ml"]
        if not isinstance(types, list) or not isinstance(vols, list) or not (1 <= len(types) <= 20):
            return u.inv(tid, "bad_tube_list")
        if len(types) != len(vols):
            return u.inv(tid, "tube_volume_mismatch")
        rank = {"Blood Culture": 0, "Blue": 1, "Red/SST": 2, "Green": 3, "Lavender": 4, "Gray": 5}
        chosen = {}
        for i in range(len(types)):
            t = types[i]
            if not isinstance(t, str) or t not in rank:
                return u.inv(tid, "bad_tube_type")
            v = u.int_in(vols[i], 1, 100)
            if v is None:
                return u.inv(tid, "bad_volume")
            if t not in chosen:
                chosen[t] = v
        ordered = sorted(chosen.keys(), key=lambda x: rank[x])
        total = 0
        for t in ordered:
            total += chosen[t]
        return {"task_id": tid, "status": "valid", "ordered": ordered, "total_ml": total, "tube_count": len(ordered)}

    def fn_render_pipette(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("readings_ug", "z_ppm", "nominal_ul", "max_inaccuracy_ppm", "max_cv_ppm")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        rs = d["readings_ug"]
        if not isinstance(rs, list) or not (2 <= len(rs) <= 50):
            return u.inv(tid, "bad_readings")
        vals = []
        for x in rs:
            v = u.int_in(x, 1, 10000000)
            if v is None:
                return u.inv(tid, "bad_reading_value")
            vals.append(v)
        z = u.int_in(d["z_ppm"], -100000, 100000)
        if z is None:
            return u.inv(tid, "bad_z_ppm")
        nom = u.int_in(d["nominal_ul"], 1, 100000)
        if nom is None:
            return u.inv(tid, "bad_nominal_ul")
        mi = u.int_in(d["max_inaccuracy_ppm"], 0, 1000000)
        if mi is None:
            return u.inv(tid, "bad_max_inaccuracy_ppm")
        mc = u.int_in(d["max_cv_ppm"], 0, 1000000)
        if mc is None:
            return u.inv(tid, "bad_max_cv_ppm")
        n = len(vals)
        fac = 1000000 + z
        vols = []
        total = 0
        for m in vals:
            v = u.div_he(m * fac, 1000000)
            vols.append(v)
            total += v
        mean = u.div_he(total, n)
        target = nom * 1000
        diff = mean - target
        if diff >= 0:
            inacc = u.div_he(diff * 1000000, target)
        else:
            inacc = -u.div_he((-diff) * 1000000, target)
        ss = 0
        for v in vols:
            dv = v - mean
            ss += dv * dv
        denom = (n - 1) * mean * mean
        cv = 0 if denom <= 0 else math.isqrt((ss * 1000000000000) // denom)
        ok = abs(inacc) <= mi and cv <= mc
        return {"task_id": tid, "status": "valid", "inaccuracy_ppm": inacc, "cv_ppm": cv, "within_bounds": ok}

    def fn_render_poct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("as_of", "operators")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        ops = d["operators"]
        if not isinstance(ops, list) or not (1 <= len(ops) <= 50):
            return u.inv(tid, "bad_operators")
        seen = set()
        allowed = []
        locked = []
        for op in ops:
            if not isinstance(op, dict):
                return u.inv(tid, "bad_operator")
            for k in ("id", "annual", "hired", "mid", "elems"):
                if k not in op:
                    return u.inv(tid, "bad_operator")
            bid = u.str_id(op["id"], 40)
            annual = u.parse_date(op["annual"])
            hired = u.parse_date(op["hired"])
            mid = op["mid"]
            elems = u.int_in(op["elems"], 0, 6)
            if bid is None or annual is None or hired is None or not isinstance(mid, bool) or elems is None:
                return u.inv(tid, "bad_operator")
            if bid in seen:
                return u.inv(tid, "duplicate_badge")
            seen.add(bid)
            da = (as_of - annual).days
            dh = (as_of - hired).days
            if da < 0 or dh < 0:
                return u.inv(tid, "bad_operator")
            ok = elems == 6 and da <= 365 and not (dh < 365 and not mid)
            if ok:
                allowed.append(bid)
            else:
                locked.append(bid)
        allowed.sort()
        locked.sort()
        return {"task_id": tid, "status": "valid", "allowed": allowed, "locked_out": locked}

    def fn_render_split(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("primary", "secondary", "max_bp")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        p = d["primary"]
        s = d["secondary"]
        if not isinstance(p, list) or not (1 <= len(p) <= 50):
            return u.inv(tid, "bad_primary")
        if not isinstance(s, list) or not (1 <= len(s) <= 50):
            return u.inv(tid, "bad_secondary")
        if len(p) != len(s):
            return u.inv(tid, "length_mismatch")
        pv = []
        sv = []
        for x in p:
            v = u.int_in(x, 1, 100000)
            if v is None:
                return u.inv(tid, "bad_primary")
            pv.append(v)
        for x in s:
            v = u.int_in(x, 10, 100000)
            if v is None:
                return u.inv(tid, "bad_secondary")
            sv.append(v)
        mb = u.int_in(d["max_bp"], 0, 10000)
        if mb is None:
            return u.inv(tid, "bad_max_bp")
        md = 0
        for i in range(len(pv)):
            diff = pv[i] - sv[i]
            if diff < 0:
                diff = -diff
            bp = u.div_he(diff * 10000, pv[i])
            if bp > md:
                md = bp
        ok = md <= mb
        return {"task_id": tid, "status": "valid", "max_diff_bp": md, "within_bounds": ok, "count": len(pv)}

    def fn_render_qpcr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("housekeeping", "target")
        miss = [f for f in req if f not in d]
        if miss:
            return u.need(tid, miss)
        hk = d["housekeeping"]
        tgt = d["target"]
        if not isinstance(hk, list) or not (1 <= len(hk) <= 50):
            return u.inv(tid, "bad_housekeeping")
        if not isinstance(tgt, list) or len(tgt) != len(hk):
            return u.inv(tid, "bad_target")
        rows = []
        ncols = None
        for row in hk:
            if not isinstance(row, list) or not (2 <= len(row) <= 5):
                return u.inv(tid, "bad_housekeeping")
            if ncols is None:
                ncols = len(row)
            elif len(row) != ncols:
                return u.inv(tid, "bad_housekeeping")
            vals = []
            for x in row:
                v = u.int_in(x, 1, 1000000)
                if v is None:
                    return u.inv(tid, "bad_number")
                vals.append(v)
            rows.append(vals)
        tv = []
        for x in tgt:
            v = u.int_in(x, 1, 1000000)
            if v is None:
                return u.inv(tid, "bad_number")
            tv.append(v)

        def iroot(x, n):
            if x < 2:
                return x
            lo = 0
            hi = 1
            while hi ** n <= x:
                hi *= 2
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                if mid ** n <= x:
                    lo = mid
                else:
                    hi = mid
            return lo

        gms = []
        ratios = []
        for i in range(len(rows)):
            prod = 1
            for v in rows[i]:
                prod *= v
            g = iroot(prod, len(rows[i]))
            gms.append(g)
            ratios.append(u.div_he(tv[i] * 1000000, g))
        return {"task_id": tid, "status": "valid", "geomeans": gms, "ratios_ppm": ratios}

    RENDER_FNS = {
        "med-lab-phlebotomy-order-of-draw": fn_render_clsi,
        "med-lab-pipette-gravimetric-cal-cv": fn_render_pipette,
        "med-lab-poct-operator-competency": fn_render_poct,
        "med-lab-proficiency-split-sample": fn_render_split,
        "med-lab-qpcr-geomean-hk-norm": fn_render_qpcr,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
