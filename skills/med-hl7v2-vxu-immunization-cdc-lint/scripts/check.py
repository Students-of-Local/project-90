#!/usr/bin/env python3
"""Clean-room independent verifier for med-hl7v2-vxu-immunization-cdc-lint."""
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
    def fn_check_vxu(tid, d, u):
        req = ("rxa_cvx", "rxa_action", "rxa_lot", "rxa_exp", "rxa_mvx", "rxr_route", "rxr_site", "vis_edition", "gdti_barcode")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "invalid_payload")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        cvx = d["rxa_cvx"]
        if not isinstance(cvx, str) or len(cvx) < 1 or len(cvx) > 3:
            return u.inv(tid, "invalid_payload")
        for c in cvx:
            if c not in "0123456789":
                return u.inv(tid, "invalid_payload")
        if int(cvx) < 1 or int(cvx) > 999:
            return u.inv(tid, "invalid_payload")
        act = d["rxa_action"]
        if not isinstance(act, str) or (act != "00" and act != "01"):
            return u.inv(tid, "invalid_payload")
        if u.str_id(d["rxa_lot"], cap=40) is None:
            return u.inv(tid, "invalid_payload")
        if u.parse_date(d["rxa_exp"]) is None:
            return u.inv(tid, "invalid_payload")
        mvx = u.str_id(d["rxa_mvx"], cap=5)
        if mvx is None or len(mvx) < 2 or len(mvx) > 5:
            return u.inv(tid, "invalid_payload")
        for c in mvx:
            if c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
                return u.inv(tid, "invalid_payload")
        for key in ("rxr_route", "rxr_site"):
            val = u.str_id(d[key], cap=10)
            if val is None:
                return u.inv(tid, "invalid_payload")
            for c in val:
                if c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
                    return u.inv(tid, "invalid_payload")
        if u.parse_date(d["vis_edition"]) is None:
            return u.inv(tid, "invalid_payload")
        gdti = d["gdti_barcode"]
        if not isinstance(gdti, str) or len(gdti) != 13:
            return u.inv(tid, "invalid_payload")
        for c in gdti:
            if c not in "0123456789":
                return u.inv(tid, "invalid_payload")
        return {"task_id": tid, "status": "valid", "compliant": True, "checked": 9}

    def fn_check_zseg(tid, d, u):
        req = ("segment", "payload")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "invalid_payload")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        seg = d["segment"]
        pl = d["payload"]
        if not isinstance(seg, str) or (seg != "ZPI" and seg != "ZIN" and seg != "ZEF"):
            return u.inv(tid, "invalid_payload")
        if not isinstance(pl, str) or len(pl) < 1 or len(pl) > 200:
            return u.inv(tid, "invalid_payload")
        parts = pl.split("|")
        if seg == "ZPI":
            if len(parts) != 3 or u.str_id(parts[0], cap=40) is None:
                return u.inv(tid, "invalid_payload")
            if parts[1] != "A" and parts[1] != "B" and parts[1] != "C":
                return u.inv(tid, "invalid_payload")
            p = parts[2]
            if len(p) < 1 or len(p) > 3:
                return u.inv(tid, "invalid_payload")
            for c in p:
                if c not in "0123456789":
                    return u.inv(tid, "invalid_payload")
            if int(p) < 0 or int(p) > 999:
                return u.inv(tid, "invalid_payload")
        elif seg == "ZIN":
            if len(parts) != 2 or (parts[0] != "I" and parts[0] != "O"):
                return u.inv(tid, "invalid_payload")
            if u.parse_date(parts[1]) is None:
                return u.inv(tid, "invalid_payload")
        else:
            if len(parts) != 2:
                return u.inv(tid, "invalid_payload")
            p = parts[0]
            if len(p) < 1 or len(p) > 5:
                return u.inv(tid, "invalid_payload")
            for c in p:
                if c not in "0123456789":
                    return u.inv(tid, "invalid_payload")
            if int(p) < 1 or int(p) > 99999:
                return u.inv(tid, "invalid_payload")
            if u.str_id(parts[1], cap=60) is None:
                return u.inv(tid, "invalid_payload")
        return {"task_id": tid, "status": "valid", "field_count": len(parts), "unmapped": 0, "schema_ok": True}

    def fn_check_hplc(tid, d, u):
        req = ("tr1", "w1", "w05", "f", "tr2", "w2", "areas")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "invalid_payload")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        nums = {}
        for k in ("tr1", "w1", "w05", "f", "tr2", "w2"):
            iv = u.int_in(d[k], 1, 1000000000)
            if iv is None:
                return u.inv(tid, "invalid_payload")
            nums[k] = iv
        if nums["tr2"] <= nums["tr1"]:
            return u.inv(tid, "invalid_payload")
        areas = d["areas"]
        if not isinstance(areas, (list, tuple)):
            return u.inv(tid, "invalid_payload")
        n = len(areas)
        if n < 3 or n > 12:
            return u.inv(tid, "invalid_payload")
        s1 = 0
        s2 = 0
        for x in areas:
            iv = u.int_in(x, 1, 1000000000)
            if iv is None:
                return u.inv(tid, "invalid_payload")
            s1 += iv
            s2 += iv * iv
        tailing_milli = u.div_he(nums["w05"] * 1000, nums["f"] * 2)
        plates = u.div_he(nums["tr1"] * nums["tr1"] * 16, nums["w1"] * nums["w1"])
        resolution_milli = u.div_he((nums["tr2"] - nums["tr1"]) * 2000, nums["w1"] + nums["w2"])
        rsd_ok = 2500 * n * (n * s2 - s1 * s1) <= (n - 1) * s1 * s1
        return {"task_id": tid, "status": "valid", "tailing_milli": tailing_milli, "plates": plates, "resolution_milli": resolution_milli, "rsd_ok": rsd_ok, "n_injections": n}

    def fn_check_obo(tid, d, u):
        req = ("id", "status", "alt_ids", "replaced_by", "edges")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "invalid_payload")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)

        def valid_id(s):
            if not isinstance(s, str) or len(s) > 40:
                return False
            prefix = None
            digits = None
            if s[:3] == "HP:":
                prefix, digits = "HP", s[3:]
                if len(digits) != 7:
                    return False
            elif s[:6] == "MONDO:":
                prefix, digits = "MONDO", s[6:]
                if len(digits) != 7:
                    return False
            elif s[:6] == "ORPHA:":
                prefix, digits = "ORPHA", s[6:]
                if len(digits) < 1 or len(digits) > 6:
                    return False
            else:
                return False
            for c in digits:
                if c not in "0123456789":
                    return False
            return prefix is not None

        term = d["id"]
        if not valid_id(term):
            return u.inv(tid, "invalid_payload")
        st = d["status"]
        if not isinstance(st, str) or st not in ("active", "obsolete"):
            return u.inv(tid, "invalid_payload")
        alt = d["alt_ids"]
        if not isinstance(alt, list) or len(alt) > 200:
            return u.inv(tid, "invalid_payload")
        alt_set = set()
        for x in alt:
            if not valid_id(x):
                return u.inv(tid, "invalid_payload")
            if x in alt_set:
                return u.inv(tid, "invalid_payload")
            alt_set.add(x)
        rb = d["replaced_by"]
        if not isinstance(rb, str):
            return u.inv(tid, "invalid_payload")
        if st == "obsolete" and not valid_id(rb):
            return u.inv(tid, "invalid_payload")
        if st == "active" and rb != "":
            return u.inv(tid, "invalid_payload")
        edges = d["edges"]
        if not isinstance(edges, list) or len(edges) > 200:
            return u.inv(tid, "invalid_payload")
        edge_set = set()
        for e in edges:
            if not isinstance(e, str):
                return u.inv(tid, "invalid_payload")
            if e.count("->") != 1:
                return u.inv(tid, "invalid_payload")
            parts = e.split("->")
            if len(parts) != 2 or not valid_id(parts[0]) or not valid_id(parts[1]):
                return u.inv(tid, "invalid_payload")
            edge_set.add((parts[0], parts[1]))
        nodes = {term}
        adj = {}
        for a, b in edge_set:
            nodes.add(a)
            nodes.add(b)
        for n in nodes:
            adj[n] = []
        for a, b in edge_set:
            adj[a].append(b)
        color = {}
        for start in nodes:
            if color.get(start, 0) != 0:
                continue
            color[start] = 1
            stack = [(start, 0)]
            while stack:
                n, i = stack[-1]
                if i < len(adj[n]):
                    m = adj[n][i]
                    stack[-1] = (n, i + 1)
                    c = color.get(m, 0)
                    if c == 1:
                        return u.inv(tid, "invalid_payload")
                    if c == 0:
                        color[m] = 1
                        stack.append((m, 0))
                else:
                    color[n] = 2
                    stack.pop()
        return {"task_id": tid, "status": "valid", "acyclic": True, "nodes": len(nodes), "edges": len(edge_set), "alt_ids": len(alt_set)}

    def fn_check_icdo3(tid, d, u):
        req = ("site", "histology", "behavior")
        allowed = set(req)
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_payload")
        for k in d.keys():
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "invalid_payload")
        missing = []
        for k in req:
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        site = d["site"]
        hist = d["histology"]
        beh = d["behavior"]
        if not isinstance(site, str) or len(site) != 4 or site[0] != "C":
            return u.inv(tid, "invalid_payload")
        for c in site[1:]:
            if c not in "0123456789":
                return u.inv(tid, "invalid_payload")
        if int(site[1:]) > 809:
            return u.inv(tid, "invalid_payload")
        if not isinstance(hist, str) or len(hist) != 4:
            return u.inv(tid, "invalid_payload")
        for c in hist:
            if c not in "0123456789":
                return u.inv(tid, "invalid_payload")
        if int(hist) < 8000 or int(hist) > 9999:
            return u.inv(tid, "invalid_payload")
        if not isinstance(beh, str):
            return u.inv(tid, "invalid_payload")
        bmap = {"2": "2", "/2": "2", "3": "3", "/3": "3", "6": "6", "/6": "6"}
        if beh not in bmap:
            return u.inv(tid, "invalid_payload")
        b = bmap[beh]
        code = None
        if b == "6":
            code = "C79.9"
        elif hist == "9140" and b == "3":
            code = "C46.9"
        elif site == "C509" and b == "3" and (hist == "8500" or hist == "8520" or hist == "8501"):
            code = "C50.919"
        elif site == "C509" and b == "2" and (hist == "8500" or hist == "8520"):
            code = "D05.10"
        elif site == "C349" and b == "3" and (hist == "8140" or hist == "8070"):
            code = "C34.90"
        elif site == "C349" and b == "2" and hist == "8140":
            code = "D02.20"
        elif site == "C180" and b == "3" and (hist == "8140" or hist == "8480"):
            code = "C18.9"
        elif site == "C180" and b == "2" and hist == "8140":
            code = "D01.00"
        elif site == "C619" and b == "3" and (hist == "8140" or hist == "8000"):
            code = "C61"
        elif site == "C619" and b == "2" and hist == "8140":
            code = "D07.5"
        elif site == "C421" and b == "3" and (hist == "8000" or hist == "8500"):
            code = "C91.00"
        if code is None:
            return u.inv(tid, "invalid_payload")
        return {"task_id": tid, "status": "valid", "icd10cm": code, "mapped": True}

    CHECK_FNS = {
        "med-hl7v2-vxu-immunization-cdc-lint": fn_check_vxu,
        "med-hl7v2-zsegment-local-map-eval": fn_check_zseg,
        "med-hplc-chromatogram-sst-metrics": fn_check_hplc,
        "med-hpo-mondo-obo-dag-validator": fn_check_obo,
        "med-icd-o3-to-icd10cm-seer-map": fn_check_icdo3,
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
    return CHECK_FNS


def _init_b1():
    def fn_check_cbc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if d.get("tol_pct") is None:
            miss.append("tol_pct")
        if d.get("cbc_json") is None and d.get("cbc_csv") is None:
            miss.append("cbc_json")
        if miss:
            return u.need(tid, sorted(miss))
        csv_text = d.get("cbc_json")
        if csv_text is None:
            csv_text = d.get("cbc_csv")
        tol = u.int_in(d.get("tol_pct"), 0, 50)
        if tol is None:
            return u.inv(tid, "bad_tolerance")
        if type(csv_text) is not str:
            return u.inv(tid, "bad_csv")
        parsed = u.parse_csv(csv_text, ("rbc", "hgb", "hct"), max_rows=50)
        if parsed is None:
            return u.inv(tid, "bad_csv")
        if len(parsed) == 0:
            return u.inv(tid, "empty_csv")
        result = []
        for idx in range(len(parsed)):
            row = parsed[idx]
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_row")
            vals = []
            bounds = ((1, 150), (1, 300), (1, 800))
            for j in range(3):
                v = u.csv_int(row[j], bounds[j][0], bounds[j][1])
                if v is None:
                    return u.inv(tid, "bad_value")
                vals.append(v)
            rbc, hgb, hct = vals[0], vals[1], vals[2]
            mcv = u.div_he(10 * hct, rbc)
            mchc = u.div_he(100 * hgb, hct)
            flags = []
            if (3 * rbc - hgb) * 100 > tol * hgb or (hgb - 3 * rbc) * 100 > tol * hgb:
                flags.append("rule_rbc_hgb_fail")
            if (3 * hgb - hct) * 100 > tol * hct or (hct - 3 * hgb) * 100 > tol * hct:
                flags.append("rule_hgb_hct_fail")
            if not (60 <= mcv <= 120):
                flags.append("mcv_flag")
            if not (30 <= mchc <= 38):
                flags.append("mchc_flag")
            result.append({"index": idx, "mcv": mcv, "mchc": mchc, "flags": flags})
        return {"task_id": tid, "status": "valid", "row_count": len(result), "rows": result}

    def fn_check_ihc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("antibody", "lot", "expiry", "as_of", "control_pass",
                "completed_tests", "billed_tests", "cpt")
        absent = [k for k in keys if d.get(k) is None]
        if absent:
            return u.need(tid, sorted(absent))
        if u.str_id(d.get("antibody"), cap=80) is None:
            return u.inv(tid, "bad_antibody")
        if u.str_id(d.get("lot"), cap=80) is None:
            return u.inv(tid, "bad_lot")
        if u.str_id(d.get("cpt"), cap=80) is None:
            return u.inv(tid, "bad_cpt")
        expiry = u.parse_date(d.get("expiry"))
        if expiry is None:
            return u.inv(tid, "bad_expiry")
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        cp = d.get("control_pass")
        if type(cp) is not bool:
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

    def fn_check_iqcp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("stages", "qcp_frequency", "signoff_date", "audit_year", "director")
        absent = [k for k in keys if d.get(k) is None]
        if absent:
            return u.need(tid, sorted(absent))
        stages = d.get("stages")
        if not isinstance(stages, list):
            return u.inv(tid, "bad_stages")
        if len(stages) != 5:
            return u.inv(tid, "bad_stage_coverage")
        for s in stages:
            if not isinstance(s, str):
                return u.inv(tid, "bad_stages")
        expected_set = {"Specimen", "TestSystem", "Reagent", "Environment", "Personnel"}
        if set(stages) != expected_set:
            return u.inv(tid, "bad_stage_coverage")
        freq = d.get("qcp_frequency")
        if not isinstance(freq, str) or freq not in ("daily", "weekly", "monthly"):
            return u.inv(tid, "bad_qcp_frequency")
        signoff = u.parse_date(d.get("signoff_date"))
        if signoff is None:
            return u.inv(tid, "bad_signoff_date")
        year = u.int_in(d.get("audit_year"), 1900, 2200)
        if year is None:
            return u.inv(tid, "bad_audit_year")
        if u.str_id(d.get("director"), cap=80) is None:
            return u.inv(tid, "bad_director")
        signoff_ok = signoff.year == year
        flags = []
        if not signoff_ok:
            flags.append("signoff_year_mismatch")
        return {
            "task_id": tid, "status": "valid", "stage_count": len(stages),
            "stages": sorted(stages), "qcp_frequency": freq,
            "signoff_ok": signoff_ok, "flags": flags,
        }

    def fn_check_amr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if d.get("stock_conc") is None:
            miss.append("stock_conc")
        if d.get("tea_pct") is None:
            miss.append("tea_pct")
        if d.get("amr_json") is None and d.get("amr_csv") is None:
            miss.append("amr_json")
        if miss:
            return u.need(tid, sorted(miss))
        csv_text = d.get("amr_json")
        if csv_text is None:
            csv_text = d.get("amr_csv")
        stock = u.int_in(d.get("stock_conc"), 1, 1000000)
        if stock is None:
            return u.inv(tid, "bad_stock_conc")
        tea = u.int_in(d.get("tea_pct"), 0, 100)
        if tea is None:
            return u.inv(tid, "bad_tea_pct")
        if type(csv_text) is not str:
            return u.inv(tid, "bad_csv")
        parsed = u.parse_csv(csv_text, ("ratio_num", "ratio_den", "measured"), max_rows=50)
        if parsed is None:
            return u.inv(tid, "bad_csv")
        if len(parsed) == 0:
            return u.inv(tid, "empty_csv")
        expected_vals = []
        rec_vals = []
        for row in parsed:
            if not isinstance(row, (list, tuple)) or len(row) != 3:
                return u.inv(tid, "bad_row")
            rn = u.csv_int(row[0], 1, 1000)
            rd = u.csv_int(row[1], 1, 1000)
            meas = u.csv_int(row[2], 0, 10000000)
            if rn is None or rd is None or meas is None:
                return u.inv(tid, "bad_value")
            exp = u.div_he(stock * rn, rd)
            if exp <= 0:
                return u.inv(tid, "bad_expected")
            expected_vals.append(exp)
            rec_vals.append(u.div_he(meas * 100, exp))
        flags = []
        for r in rec_vals:
            if abs(r - 100) > tea:
                flags.append("recovery_out_of_tea")
                break
        d2max = 0
        for i in range(len(rec_vals) - 2):
            val = abs(rec_vals[i] - 2 * rec_vals[i + 1] + rec_vals[i + 2])
            if val > d2max:
                d2max = val
        d3max = 0
        for i in range(len(rec_vals) - 3):
            val = abs(rec_vals[i] - 3 * rec_vals[i + 1] + 3 * rec_vals[i + 2] - rec_vals[i + 3])
            if val > d3max:
                d3max = val
        if d2max > tea:
            flags.append("second_order_nonlinearity")
        if d3max > tea:
            flags.append("third_order_nonlinearity")
        return {
            "task_id": tid, "status": "valid", "row_count": len(rec_vals),
            "expected": expected_vals, "recoveries": rec_vals,
            "max_second_diff": d2max, "max_third_diff": d3max,
            "linear_ok": not flags, "flags": flags,
        }

    def fn_check_lipid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        if d.get("tg_gate") is None:
            miss.append("tg_gate")
        if d.get("lipid_json") is None and d.get("lipid_csv") is None:
            miss.append("lipid_json")
        if miss:
            return u.need(tid, sorted(miss))
        csv_text = d.get("lipid_json")
        if csv_text is None:
            csv_text = d.get("lipid_csv")
        gate = u.int_in(d.get("tg_gate"), 0, 1000)
        if gate is None:
            return u.inv(tid, "bad_tg_gate")
        if type(csv_text) is not str:
            return u.inv(tid, "bad_csv")
        parsed = u.parse_csv(csv_text, ("tc", "hdl", "tg"), max_rows=50)
        if parsed is None:
            return u.inv(tid, "bad_csv")
        if len(parsed) == 0:
            return u.inv(tid, "empty_csv")
        rows_out = []
        for i in range(len(parsed)):
            row = parsed[i]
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
            rows_out.append({
                "index": i, "non_hdl": non_hdl, "friedewald": fried,
                "martin_factor": factor, "martin_ldl": martin, "flags": flags,
            })
        return {
            "task_id": tid, "status": "valid", "tg_gate": gate,
            "row_count": len(rows_out), "rows": rows_out,
        }

    CHECK_FNS = {
        "med-lab-hematology-rule-of-three": fn_check_cbc,
        "med-lab-histology-stain-inventory": fn_check_ihc,
        "med-lab-iqcp-risk-mitigation-matrix": fn_check_iqcp,
        "med-lab-linearity-amr-recovery-check": fn_check_amr,
        "med-lab-lipid-friedewald-martin-calc": fn_check_lipid,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_lot(tid, d, u):
        from fractions import Fraction
        need = ("old_vals", "new_vals", "tea_pct", "decision_levels")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in need if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        for key in d.keys():
            if key not in need:
                return u.inv(tid, "unknown_field")
        def half_even(fr):
            p, q = fr.numerator, fr.denominator
            if p < 0:
                return -u.div_he(-p, q)
            return u.div_he(p, q)
        raw_old = d["old_vals"]
        if not isinstance(raw_old, list) or len(raw_old) < 2 or len(raw_old) > 12:
            return u.inv(tid, "bad_old_vals")
        xs = []
        for item in raw_old:
            iv = u.int_in(item, 1, 100000)
            if iv is None:
                return u.inv(tid, "bad_old_vals")
            xs.append(iv)
        raw_new = d["new_vals"]
        if not isinstance(raw_new, list) or len(raw_new) != len(xs):
            return u.inv(tid, "bad_new_vals")
        ys = []
        for item in raw_new:
            iv = u.int_in(item, 1, 100000)
            if iv is None:
                return u.inv(tid, "bad_new_vals")
            ys.append(iv)
        tea_v = u.int_in(d["tea_pct"], 1, 100)
        if tea_v is None:
            return u.inv(tid, "bad_tea_pct")
        raw_lv = d["decision_levels"]
        if not isinstance(raw_lv, list) or len(raw_lv) < 1 or len(raw_lv) > 12:
            return u.inv(tid, "bad_decision_levels")
        dl = []
        for item in raw_lv:
            iv = u.int_in(item, 1, 100000)
            if iv is None:
                return u.inv(tid, "bad_decision_levels")
            dl.append(iv)
        cnt = len(xs)
        sx = sy = sxx = sxy = 0
        for i in range(cnt):
            sx += xs[i]
            sy += ys[i]
            sxx += xs[i] * xs[i]
            sxy += xs[i] * ys[i]
        det = cnt * sxx - sx * sx
        if det == 0:
            return u.inv(tid, "zero_variance")
        m = Fraction(cnt * sxy - sx * sy, det)
        b = Fraction(sy, cnt) - m * Fraction(sx, cnt)
        acc = Fraction(0, 1)
        for i in range(cnt):
            acc += Fraction(ys[i] - xs[i], xs[i])
        mean_bias = acc * 100 / cnt
        out_checks = []
        all_ok = True
        for level in dl:
            bias = (m * level + b - level) * 100 / level
            ok = abs(bias) <= tea_v
            if not ok:
                all_ok = False
            out_checks.append({"level": level, "bias_millipct": half_even(bias * 1000), "within_tea": ok})
        return {"task_id": tid, "status": "valid", "n": cnt, "mean_bias_millipct": half_even(mean_bias * 1000),
                "slope_x1000": half_even(m * 1000), "intercept_x1000": half_even(b * 1000),
                "decision_checks": out_checks, "all_within_tea": all_ok}

    def fn_check_wipe(tid, d, u):
        fields = ("threshold", "swabs")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        for key in d:
            if key not in fields:
                return u.inv(tid, "unknown_field")
        limit = u.int_in(d["threshold"], 1, 60)
        if limit is None:
            return u.inv(tid, "bad_threshold")
        rows = d["swabs"]
        if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 20:
            return u.inv(tid, "bad_swabs")
        pre_n = post_n = neg_n = pos_n = 0
        bad_idx = []
        for idx, row in enumerate(rows):
            if not isinstance(row, dict) or len(row) != 3:
                return u.inv(tid, "bad_swab")
            if not all(k in row for k in ("id", "ct", "phase")):
                return u.inv(tid, "bad_swab")
            if u.str_id(row["id"], cap=40) is None:
                return u.inv(tid, "bad_id")
            phase = row["phase"]
            if not isinstance(phase, str) or phase != "pre" and phase != "post":
                return u.inv(tid, "bad_phase")
            ct_val = row["ct"]
            if ct_val == "Undetermined":
                negative = True
            else:
                ct_int = u.int_in(ct_val, 1, 60)
                if ct_int is None:
                    return u.inv(tid, "bad_ct")
                negative = ct_int > limit
            if phase == "pre":
                pre_n += 1
            else:
                post_n += 1
            if negative:
                neg_n += 1
            else:
                pos_n += 1
                bad_idx.append(idx)
        return {"task_id": tid, "status": "valid", "total": len(rows), "pre_count": pre_n, "post_count": post_n,
                "negative_count": neg_n, "positive_count": pos_n, "failed_indices": bad_idx, "all_negative": pos_n == 0}

    def fn_check_nbs(tid, d, u):
        fields = ("birth_date", "collection_date", "transit_hours", "state_limit_hours", "qns")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        for key in d:
            if key not in fields:
                return u.inv(tid, "unknown_field")
        bdate = u.parse_date(d["birth_date"])
        if bdate is None:
            return u.inv(tid, "bad_birth_date")
        cdate = u.parse_date(d["collection_date"])
        if cdate is None:
            return u.inv(tid, "bad_collection_date")
        th = u.int_in(d["transit_hours"], 0, 1000)
        if th is None:
            return u.inv(tid, "bad_transit_hours")
        lim = u.int_in(d["state_limit_hours"], 0, 1000)
        if lim is None or lim not in (24, 48):
            return u.inv(tid, "bad_state_limit")
        qns = d["qns"]
        if type(qns) is not bool:
            return u.inv(tid, "bad_qns")
        delta = (cdate - bdate).days
        if delta < 0:
            return u.inv(tid, "collection_before_birth")
        ok24 = delta >= 1
        oktrans = th <= lim
        return {"task_id": tid, "status": "valid", "days_after_birth": delta, "collection_ge_24h": ok24,
                "transit_ok": oktrans, "qns": qns, "accepted": bool(ok24 and oktrans and not qns)}

    def fn_check_dil(tid, d, u):
        from fractions import Fraction
        fields = ("initial_conc", "transfer_ul", "diluent_ul", "rows", "cols", "dead_ul")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        for key in d:
            if key not in fields:
                return u.inv(tid, "unknown_field")
        def he(fr):
            p, q = fr.numerator, fr.denominator
            if p < 0:
                return -u.div_he(-p, q)
            return u.div_he(p, q)
        c0 = u.int_in(d["initial_conc"], 1, 1000000)
        if c0 is None:
            return u.inv(tid, "bad_initial_conc")
        tv = u.int_in(d["transfer_ul"], 1, 1000)
        if tv is None:
            return u.inv(tid, "bad_transfer_ul")
        dv = u.int_in(d["diluent_ul"], 0, 1000)
        if dv is None:
            return u.inv(tid, "bad_diluent_ul")
        rv = u.int_in(d["rows"], 1, 12)
        if rv is None:
            return u.inv(tid, "bad_rows")
        cv = u.int_in(d["cols"], 1, 12)
        if cv is None:
            return u.inv(tid, "bad_cols")
        deadv = u.int_in(d["dead_ul"], 0, 1000)
        if deadv is None:
            return u.inv(tid, "bad_dead_ul")
        cur = Fraction(c0, 1)
        ratio = Fraction(tv, tv + dv)
        colvals = [he(cur * 1000)]
        for _ in range(cv - 1):
            cur = cur * ratio
            colvals.append(he(cur * 1000))
        grid = [colvals[:] for _ in range(rv)]
        okdead = dv >= deadv
        return {"task_id": tid, "status": "valid", "rows": rv, "cols": cv, "grid": grid,
                "dead_volume_ok": okdead, "all_ok": okdead}

    def fn_check_path(tid, d, u):
        import re
        fields = ("accession", "block_ids", "slide_ids", "rack_coords")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in fields if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        for key in d:
            if key not in fields:
                return u.inv(tid, "unknown_field")
        acc = u.str_id(d["accession"], cap=40)
        if acc is None or re.fullmatch(r"[A-Z][0-9]{2}-[0-9]{5}", acc) is None:
            return u.inv(tid, "bad_accession")
        rb = d["block_ids"]
        if not isinstance(rb, list) or len(rb) < 1 or len(rb) > 30:
            return u.inv(tid, "bad_block_ids")
        blocks = []
        for item in rb:
            b = u.str_id(item, cap=10)
            if b is None or re.fullmatch(r"[A-Z][0-9]{1,2}", b) is None:
                return u.inv(tid, "bad_block_id")
            blocks.append(b)
        if len(set(blocks)) != len(blocks):
            return u.inv(tid, "dup_block")
        block_set = set(blocks)
        rs = d["slide_ids"]
        if not isinstance(rs, list) or len(rs) < 0 or len(rs) > 60:
            return u.inv(tid, "bad_slide_ids")
        slide_pat = re.compile(r"^([A-Z][0-9]{2}-[0-9]{5})-([A-Z][0-9]{1,2})-([1-9][0-9]?)$")
        slide_seen = set()
        counts = {b: 0 for b in blocks}
        for item in rs:
            s = u.str_id(item, cap=40)
            if s is None:
                return u.inv(tid, "bad_slide_id")
            mt = slide_pat.fullmatch(s)
            if mt is None:
                return u.inv(tid, "bad_slide_id")
            if mt.group(1) != acc:
                return u.inv(tid, "accession_mismatch")
            if mt.group(2) not in block_set:
                return u.inv(tid, "unknown_block")
            if s in slide_seen:
                return u.inv(tid, "dup_slide")
            slide_seen.add(s)
            counts[mt.group(2)] += 1
        rr = d["rack_coords"]
        if not isinstance(rr, list) or len(rr) != len(blocks):
            return u.inv(tid, "bad_rack_coords")
        racks = []
        for item in rr:
            r = u.str_id(item, cap=10)
            if r is None or re.fullmatch(r"R[0-9]{1,2}-C[0-9]{1,2}", r) is None:
                return u.inv(tid, "bad_rack")
            racks.append(r)
        if len(set(racks)) != len(racks):
            return u.inv(tid, "dup_rack")
        empty = 0
        for b in blocks:
            if counts[b] == 0:
                empty += 1
        return {"task_id": tid, "status": "valid", "block_count": len(blocks), "slide_count": len(rs),
                "blocks_without_slides": empty, "all_blocks_stained": empty == 0,
                "rack_count": len(racks), "rack_ok": True}

    CHECK_FNS = {
        "med-lab-lot-crossover-tea-bias-calc": fn_check_lot,
        "med-lab-molecular-contamination-wipe": fn_check_wipe,
        "med-lab-newborn-screen-transit-sla": fn_check_nbs,
        "med-lab-osmotic-serial-dil-verify": fn_check_dil,
        "med-lab-pathology-block-slide-tie": fn_check_path,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_clsi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        need = [k for k in ("tube_types", "volumes_ml") if k not in d]
        if need:
            return u.need(tid, need)
        ts = d["tube_types"]
        vs = d["volumes_ml"]
        if not isinstance(ts, list) or not isinstance(vs, list) or len(ts) < 1 or len(ts) > 20:
            return u.inv(tid, "bad_tube_list")
        if len(ts) != len(vs):
            return u.inv(tid, "tube_volume_mismatch")
        order = ["Blood Culture", "Blue", "Red/SST", "Green", "Lavender", "Gray"]
        kept = {}
        for idx, t in enumerate(ts):
            if type(t) is not str or t not in order:
                return u.inv(tid, "bad_tube_type")
            vol = u.int_in(vs[idx], 1, 100)
            if vol is None:
                return u.inv(tid, "bad_volume")
            if t not in kept:
                kept[t] = vol
        ordered = [name for name in order if name in kept]
        total = sum(kept[name] for name in ordered)
        return {"task_id": tid, "status": "valid", "ordered": ordered, "total_ml": total, "tube_count": len(ordered)}

    def fn_check_pipette(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        need = [k for k in ("readings_ug", "z_ppm", "nominal_ul", "max_inaccuracy_ppm", "max_cv_ppm") if k not in d]
        if need:
            return u.need(tid, need)
        raw = d["readings_ug"]
        if not isinstance(raw, list) or len(raw) < 2 or len(raw) > 50:
            return u.inv(tid, "bad_readings")
        masses = []
        for item in raw:
            val = u.int_in(item, 1, 10000000)
            if val is None:
                return u.inv(tid, "bad_reading_value")
            masses.append(val)
        z = u.int_in(d["z_ppm"], -100000, 100000)
        if z is None:
            return u.inv(tid, "bad_z_ppm")
        nominal = u.int_in(d["nominal_ul"], 1, 100000)
        if nominal is None:
            return u.inv(tid, "bad_nominal_ul")
        lim_i = u.int_in(d["max_inaccuracy_ppm"], 0, 1000000)
        if lim_i is None:
            return u.inv(tid, "bad_max_inaccuracy_ppm")
        lim_c = u.int_in(d["max_cv_ppm"], 0, 1000000)
        if lim_c is None:
            return u.inv(tid, "bad_max_cv_ppm")
        n = len(masses)
        scale = 1000000 + z
        volumes = [u.div_he(m * scale, 1000000) for m in masses]
        total = sum(volumes)
        mean = u.div_he(total, n)
        target = nominal * 1000
        delta = mean - target
        if delta >= 0:
            inaccuracy = u.div_he(delta * 1000000, target)
        else:
            inaccuracy = -u.div_he((-delta) * 1000000, target)
        sq = 0
        for vol in volumes:
            off = vol - mean
            sq += off * off
        denom = (n - 1) * mean * mean
        cv = 0 if denom <= 0 else math.isqrt((sq * 1000000000000) // denom)
        within = abs(inaccuracy) <= lim_i and cv <= lim_c
        return {"task_id": tid, "status": "valid", "inaccuracy_ppm": inaccuracy, "cv_ppm": cv, "within_bounds": within}

    def fn_check_poct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        need = [k for k in ("as_of", "operators") if k not in d]
        if need:
            return u.need(tid, need)
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        ops = d["operators"]
        if not isinstance(ops, list) or len(ops) < 1 or len(ops) > 50:
            return u.inv(tid, "bad_operators")
        seen = set()
        allowed = []
        locked = []
        for op in ops:
            if not isinstance(op, dict):
                return u.inv(tid, "bad_operator")
            if not all(k in op for k in ("id", "annual", "hired", "mid", "elems")):
                return u.inv(tid, "bad_operator")
            badge = u.str_id(op["id"], 40)
            annual = u.parse_date(op["annual"])
            hired = u.parse_date(op["hired"])
            mid = op["mid"]
            elems = u.int_in(op["elems"], 0, 6)
            if badge is None or annual is None or hired is None or type(mid) is not bool or elems is None:
                return u.inv(tid, "bad_operator")
            if badge in seen:
                return u.inv(tid, "duplicate_badge")
            seen.add(badge)
            annual_age = (as_of - annual).days
            hire_age = (as_of - hired).days
            if annual_age < 0 or hire_age < 0:
                return u.inv(tid, "bad_operator")
            eligible = elems == 6 and annual_age <= 365 and (hire_age >= 365 or mid)
            if eligible:
                allowed.append(badge)
            else:
                locked.append(badge)
        return {"task_id": tid, "status": "valid", "allowed": sorted(allowed), "locked_out": sorted(locked)}

    def fn_check_split(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        need = [k for k in ("primary", "secondary", "max_bp") if k not in d]
        if need:
            return u.need(tid, need)
        prim = d["primary"]
        sec = d["secondary"]
        if not isinstance(prim, list) or len(prim) < 1 or len(prim) > 50:
            return u.inv(tid, "bad_primary")
        if not isinstance(sec, list) or len(sec) < 1 or len(sec) > 50:
            return u.inv(tid, "bad_secondary")
        if len(prim) != len(sec):
            return u.inv(tid, "length_mismatch")
        pvals = []
        svals = []
        for item in prim:
            val = u.int_in(item, 1, 100000)
            if val is None:
                return u.inv(tid, "bad_primary")
            pvals.append(val)
        for item in sec:
            val = u.int_in(item, 10, 100000)
            if val is None:
                return u.inv(tid, "bad_secondary")
            svals.append(val)
        limit = u.int_in(d["max_bp"], 0, 10000)
        if limit is None:
            return u.inv(tid, "bad_max_bp")
        worst = 0
        for a, b in zip(pvals, svals):
            delta = a - b
            if delta < 0:
                delta = -delta
            bp = u.div_he(delta * 10000, a)
            if bp > worst:
                worst = bp
        within = worst <= limit
        return {"task_id": tid, "status": "valid", "max_diff_bp": worst, "within_bounds": within, "count": len(pvals)}

    def fn_check_qpcr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        need = [k for k in ("housekeeping", "target") if k not in d]
        if need:
            return u.need(tid, need)
        hk = d["housekeeping"]
        tgt = d["target"]
        if not isinstance(hk, list) or len(hk) < 1 or len(hk) > 50:
            return u.inv(tid, "bad_housekeeping")
        if not isinstance(tgt, list) or len(tgt) != len(hk):
            return u.inv(tid, "bad_target")
        rows = []
        width = None
        for row in hk:
            if not isinstance(row, list) or len(row) < 2 or len(row) > 5:
                return u.inv(tid, "bad_housekeeping")
            if width is None:
                width = len(row)
            elif len(row) != width:
                return u.inv(tid, "bad_housekeeping")
            clean = []
            for item in row:
                val = u.int_in(item, 1, 1000000)
                if val is None:
                    return u.inv(tid, "bad_number")
                clean.append(val)
            rows.append(clean)
        targets = []
        for item in tgt:
            val = u.int_in(item, 1, 1000000)
            if val is None:
                return u.inv(tid, "bad_number")
            targets.append(val)

        def root_floor(value, degree):
            if value < 2:
                return value
            low = 0
            high = 1
            while high ** degree <= value:
                high *= 2
            while low + 1 < high:
                mid = (low + high) // 2
                if mid ** degree <= value:
                    low = mid
                else:
                    high = mid
            return low

        geos = []
        ratios = []
        for idx, row in enumerate(rows):
            product = 1
            for val in row:
                product *= val
            geo = root_floor(product, len(row))
            geos.append(geo)
            ratios.append(u.div_he(targets[idx] * 1000000, geo))
        return {"task_id": tid, "status": "valid", "geomeans": geos, "ratios_ppm": ratios}

    CHECK_FNS = {
        "med-lab-phlebotomy-order-of-draw": fn_check_clsi,
        "med-lab-pipette-gravimetric-cal-cv": fn_check_pipette,
        "med-lab-poct-operator-competency": fn_check_poct,
        "med-lab-proficiency-split-sample": fn_check_split,
        "med-lab-qpcr-geomean-hk-norm": fn_check_qpcr,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
