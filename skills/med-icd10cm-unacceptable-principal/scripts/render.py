#!/usr/bin/env python3
"""Deterministic renderer for med-icd10cm-unacceptable-principal."""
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
  "med-icd10cm-unacceptable-principal": "med-icd10cm-unacceptable-principal",
  "med-icd10cm-unspecified-9-rate": "med-icd10cm-unspecified-9-rate",
  "med-icd10cm-zcode-primary-allow": "med-icd10cm-zcode-primary-allow",
  "med-icd10pcs-7char-syntax-no-io": "med-icd10pcs-7char-syntax-no-io",
  "med-icd10pcs-approach-bodypart-edit": "med-icd10pcs-approach-bodypart-edit",
  "med-icd10pcs-bilateral-multiple-check": "med-icd10pcs-bilateral-multiple-check",
  "med-icd10pcs-mce-sex-conflict": "med-icd10pcs-mce-sex-conflict",
  "med-icd10pcs-medsurg-axis-lookup": "med-icd10pcs-medsurg-axis-lookup",
  "med-icd10pcs-or-vs-nonor-drg-map": "med-icd10pcs-or-vs-nonor-drg-map",
  "med-ihs-chs-prc-rate-calc": "med-ihs-chs-prc-rate-calc",
  "med-incident-to-schedule-verify": "med-incident-to-schedule-verify",
  "med-infusion-hierarchy-sorter": "med-infusion-hierarchy-sorter",
  "med-inpatient-72hr-bundling-audit": "med-inpatient-72hr-bundling-audit",
  "med-inpatient-interim-bill-tob112": "med-inpatient-interim-bill-tob112",
  "med-inpatient-outlier-threshold": "med-inpatient-outlier-threshold",
  "med-medigap-plan-g-n-cob-calc": "med-medigap-plan-g-n-cob-calc",
  "med-medrec-three-way-rx-diff": "med-medrec-three-way-rx-diff",
  "med-mips-cpt2-g-code-completeness": "med-mips-cpt2-g-code-completeness",
  "med-msdrg-grouper-input-check": "med-msdrg-grouper-input-check",
  "med-multiple-surgery-51-100-50-calc": "med-multiple-surgery-51-100-50-calc"
}
REQ_FIELDS = {
  "med-icd10cm-unacceptable-principal": [
    "primary_dx",
    "dx_codes",
    "encounter_type"
  ],
  "med-icd10cm-unspecified-9-rate": [
    "coder",
    "dx_codes",
    "specific_available"
  ],
  "med-icd10cm-zcode-primary-allow": [
    "dx_codes",
    "encounter_setting"
  ],
  "med-icd10pcs-7char-syntax-no-io": [
    "pcs_code",
    "section"
  ],
  "med-icd10pcs-approach-bodypart-edit": [
    "pcs_code",
    "table_rows"
  ],
  "med-icd10pcs-bilateral-multiple-check": [
    "codes",
    "documented_count"
  ],
  "med-icd10pcs-mce-sex-conflict": [
    "codes",
    "sex"
  ],
  "med-icd10pcs-medsurg-axis-lookup": [
    "code"
  ],
  "med-icd10pcs-or-vs-nonor-drg-map": [
    "codes"
  ],
  "med-ihs-chs-prc-rate-calc": [
    "claim_type",
    "billed_cents",
    "mlr_cents"
  ],
  "med-incident-to-schedule-verify": [
    "est",
    "plan",
    "dos",
    "npi",
    "loc",
    "sched"
  ],
  "med-infusion-hierarchy-sorter": [
    "drugs"
  ],
  "med-inpatient-72hr-bundling-audit": [
    "tin",
    "admit",
    "outpatient"
  ],
  "med-inpatient-interim-bill-tob112": [
    "claims"
  ],
  "med-inpatient-outlier-threshold": [
    "charges",
    "ccr_num",
    "ccr_den",
    "drg_payment",
    "threshold"
  ],
  "med-medigap-plan-g-n-cob-calc": [
    "plan",
    "allowed_cents",
    "part_b_ded_remaining_cents",
    "pr_balance_cents",
    "service_type"
  ],
  "med-medrec-three-way-rx-diff": [
    "meds"
  ],
  "med-mips-cpt2-g-code-completeness": [
    "eligible_encounters",
    "submitted_codes"
  ],
  "med-msdrg-grouper-input-check": [
    "age",
    "sex",
    "discharge_status",
    "length_of_stay",
    "principal_dx",
    "secondary_dx",
    "procedures"
  ],
  "med-multiple-surgery-51-100-50-calc": [
    "procedures"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-icd10cm-unacceptable-principal": [
    "dx_codes",
    "encounter_type",
    "primary_dx"
  ],
  "med-icd10cm-unspecified-9-rate": [
    "coder",
    "dx_codes",
    "specific_available"
  ],
  "med-icd10cm-zcode-primary-allow": [
    "dx_codes",
    "encounter_setting"
  ],
  "med-icd10pcs-7char-syntax-no-io": [
    "pcs_code",
    "section"
  ],
  "med-icd10pcs-approach-bodypart-edit": [
    "pcs_code",
    "table_rows"
  ],
  "med-icd10pcs-bilateral-multiple-check": [
    "codes",
    "documented_count"
  ],
  "med-icd10pcs-mce-sex-conflict": [
    "codes",
    "sex",
    "visit_seq"
  ],
  "med-icd10pcs-medsurg-axis-lookup": [
    "code",
    "request_seq"
  ],
  "med-icd10pcs-or-vs-nonor-drg-map": [
    "codes",
    "encounter_seq"
  ],
  "med-ihs-chs-prc-rate-calc": [
    "billed_cents",
    "claim_type",
    "mlr_cents"
  ],
  "med-incident-to-schedule-verify": [
    "dos",
    "est",
    "loc",
    "npi",
    "plan",
    "sched"
  ],
  "med-infusion-hierarchy-sorter": [
    "drugs"
  ],
  "med-inpatient-72hr-bundling-audit": [
    "admit",
    "outpatient",
    "tin"
  ],
  "med-inpatient-interim-bill-tob112": [
    "claims"
  ],
  "med-inpatient-outlier-threshold": [
    "ccr_den",
    "ccr_num",
    "charges",
    "drg_payment",
    "threshold"
  ],
  "med-medigap-plan-g-n-cob-calc": [
    "allowed_cents",
    "part_b_ded_remaining_cents",
    "plan",
    "pr_balance_cents",
    "service_type"
  ],
  "med-medrec-three-way-rx-diff": [
    "meds",
    "meds_csv"
  ],
  "med-mips-cpt2-g-code-completeness": [
    "eligible_encounters",
    "submitted_codes"
  ],
  "med-msdrg-grouper-input-check": [
    "age",
    "discharge_status",
    "length_of_stay",
    "principal_dx",
    "procedures",
    "secondary_dx",
    "sex"
  ],
  "med-multiple-surgery-51-100-50-calc": [
    "procedures"
  ]
}.items()}
CSV_MODES = {
  "med-medrec-three-way-rx-diff": [
    "meds",
    "meds_csv"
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
    MCE_UNACCEPTABLE = {"R65.20", "R65.21"}

    MANIFESTATION = {"G81.90", "R13.10", "R47.01", "F02.80"}

    Z_PRINCIPAL_ONLY = {"Z00.00", "Z00.01", "Z01.00", "Z01.419", "Z23"}

    Z_SECONDARY_ONLY = {"Z79.4", "Z79.84", "Z85.3", "Z95.1", "Z99.2", "Z79.01"}

    VALID_SECTIONS = set("0123456789BCDFGHX")

    def _valid_dx(s):
        if type(s) is not str or not (3 <= len(s) <= 8):
            return False
        if not ("A" <= s[0] <= "Z") or s[0] == "U":
            return False
        if not ("0" <= s[1] <= "9"):
            return False
        if not ("0" <= s[2] <= "9" or s[2] in "AB"):
            return False
        if len(s) == 3:
            return True
        if s[3] != ".":
            return False
        if not (5 <= len(s) <= 8):
            return False
        for ch in s[4:]:
            if not ("0" <= ch <= "9" or ("A" <= ch <= "Z" and ch != "U")):
                return False
        return True

    def _valid_pcs(s):
        if type(s) is not str or len(s) != 7:
            return False
        for ch in s:
            if ch in "IO":
                return False
            if not ("0" <= ch <= "9" or "A" <= ch <= "Z"):
                return False
        return s[0] in VALID_SECTIONS

    def render_mce(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("primary_dx", "dx_codes", "encounter_type")
        missing = sorted([f for f in req if f not in d])
        if missing:
            return u.need(tid, missing)
        pdx = d["primary_dx"]
        dx = d["dx_codes"]
        enc = d["encounter_type"]
        if not _valid_dx(pdx):
            return u.inv(tid, "bad_dx")
        if not isinstance(dx, list) or not (1 <= len(dx) <= 50):
            return u.inv(tid, "bad_list")
        for c in dx:
            if not _valid_dx(c):
                return u.inv(tid, "bad_list")
        if not isinstance(enc, str) or enc not in ("inpatient", "outpatient"):
            return u.inv(tid, "bad_enc")
        if pdx not in dx:
            return u.inv(tid, "dx_mismatch")
        if enc == "inpatient":
            if pdx[0] in "VWXY":
                return u.inv(tid, "extcause")
            if pdx in MANIFESTATION:
                return u.inv(tid, "manifest")
            if pdx in MCE_UNACCEPTABLE:
                return u.inv(tid, "mce_ban")
        return {"task_id": tid, "status": "valid", "acceptable": True, "code_count": len(dx)}

    def render_unspec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("coder", "dx_codes", "specific_available")
        missing = sorted([f for f in req if f not in d])
        if missing:
            return u.need(tid, missing)
        coder = d["coder"]
        dx = d["dx_codes"]
        spec = d["specific_available"]
        if type(coder) is not str or not (1 <= len(coder) <= 40) or coder != coder.strip():
            return u.inv(tid, "bad_coder")
        for ch in coder:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_coder")
        if not isinstance(dx, list) or not (1 <= len(dx) <= 100):
            return u.inv(tid, "bad_list")
        for c in dx:
            if not _valid_dx(c):
                return u.inv(tid, "bad_list")
        if not isinstance(spec, list) or len(spec) > 100:
            return u.inv(tid, "bad_spec")
        for c in spec:
            if not _valid_dx(c):
                return u.inv(tid, "bad_spec")
        n = len(dx)
        unspec = sum(1 for c in dx if c[-1] == "9")
        spec_set = set(spec)
        hits = sum(1 for c in dx if c[-1] == "9" and c in spec_set)
        rate_bp = u.div_he(unspec * 10000, n)
        return {"task_id": tid, "status": "valid", "coder": coder, "denominator": n,
                "unspecified": unspec, "rate_bp": rate_bp, "specificity_hits": hits}

    def render_zrule(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("dx_codes", "encounter_setting")
        missing = sorted([f for f in req if f not in d])
        if missing:
            return u.need(tid, missing)
        dx = d["dx_codes"]
        setting = d["encounter_setting"]
        if not isinstance(dx, list) or not (1 <= len(dx) <= 50):
            return u.inv(tid, "bad_list")
        for c in dx:
            if not _valid_dx(c):
                return u.inv(tid, "bad_list")
        if not isinstance(setting, str) or setting not in ("inpatient", "outpatient"):
            return u.inv(tid, "bad_setting")
        for i, c in enumerate(dx):
            if c in Z_PRINCIPAL_ONLY and i > 0:
                return u.inv(tid, "z_princ")
            if c in Z_SECONDARY_ONLY and i == 0:
                return u.inv(tid, "z_sec_only")
        zc = sum(1 for c in dx if c[0] == "Z")
        return {"task_id": tid, "status": "valid", "z_count": zc, "rule_ok": True}

    def render_pcs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("pcs_code", "section")
        missing = sorted([f for f in req if f not in d])
        if missing:
            return u.need(tid, missing)
        code = d["pcs_code"]
        section = d["section"]
        if type(code) is not str or len(code) != 7:
            return u.inv(tid, "bad_pcs")
        for ch in code:
            if ch in "IO":
                return u.inv(tid, "bad_char")
            if not ("0" <= ch <= "9" or "A" <= ch <= "Z"):
                return u.inv(tid, "bad_char")
        if type(section) is not str or len(section) != 1 or section not in VALID_SECTIONS:
            return u.inv(tid, "bad_section")
        if code[0] != section:
            return u.inv(tid, "sec_diff")
        return {"task_id": tid, "status": "valid", "length": 7, "forbidden": False, "section_ok": True}

    def render_row(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("pcs_code", "table_rows")
        missing = sorted([f for f in req if f not in d])
        if missing:
            return u.need(tid, missing)
        code = d["pcs_code"]
        rows = d["table_rows"]
        if not _valid_pcs(code):
            return u.inv(tid, "bad_pcs")
        if not isinstance(rows, list) or not (1 <= len(rows) <= 200):
            return u.inv(tid, "bad_rows")
        for r in rows:
            if not _valid_pcs(r):
                return u.inv(tid, "bad_rows")
        if code not in rows:
            return u.inv(tid, "no_leaf")
        return {"task_id": tid, "status": "valid", "expanded_leaf": True, "row_count": len(rows)}

    RENDER_FNS = {
        "med-icd10cm-unacceptable-principal": render_mce,
        "med-icd10cm-unspecified-9-rate": render_unspec,
        "med-icd10cm-zcode-primary-allow": render_zrule,
        "med-icd10pcs-7char-syntax-no-io": render_pcs,
        "med-icd10pcs-approach-bodypart-edit": render_row,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_pcs_bilateral(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("codes", "documented_count") if f not in d]
        if miss:
            return u.need(tid, miss)
        dc = u.int_in(d.get("documented_count"), 0, 100)
        if dc is None:
            return u.inv(tid, "bad_documented_count")
        raw = d.get("codes")
        if not isinstance(raw, str) or not raw or len(raw) > 200:
            return u.inv(tid, "bad_codes")
        toks = raw.split(",")
        if not toks or len(toks) > 20:
            return u.inv(tid, "bad_codes")
        codes = []
        for t in toks:
            if not isinstance(t, str) or len(t) != 7:
                return u.inv(tid, "bad_code")
            for ch in t:
                if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    return u.inv(tid, "bad_code")
            codes.append(t)
        counts = {}
        for c in codes:
            counts[c] = counts.get(c, 0) + 1
        for c in counts:
            if counts[c] > 1 and dc < counts[c]:
                return u.inv(tid, "duplicate_without_count")
        groups = {}
        for c in codes:
            k = c[0:3] + c[4:7]
            bp = c[3]
            if k in groups:
                if bp not in groups[k]:
                    groups[k].append(bp)
            else:
                groups[k] = [bp]
        bil = 0
        for k in groups:
            if len(groups[k]) == 2:
                bil += 1
        if bil > 0:
            cls = "bilateral_ok"
        elif len(codes) == len(counts):
            cls = "single_site"
        else:
            cls = "duplicate_documented"
        return {"task_id": tid, "status": "valid", "code_count": len(codes), "unique_count": len(counts), "bilateral_pairs": bil, "classification": cls}

    def fn_render_pcs_mce_sex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("codes", "sex") if f not in d]
        if miss:
            return u.need(tid, miss)
        sex = d.get("sex")
        if not isinstance(sex, str) or sex not in ("M", "F"):
            return u.inv(tid, "bad_sex")
        raw = d.get("codes")
        if not isinstance(raw, str) or not raw or len(raw) > 200:
            return u.inv(tid, "bad_codes")
        toks = raw.split(",")
        if not toks or len(toks) > 20:
            return u.inv(tid, "bad_codes")
        codes = []
        for t in toks:
            if not isinstance(t, str) or len(t) != 7:
                return u.inv(tid, "bad_code")
            for ch in t:
                if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    return u.inv(tid, "bad_code")
            codes.append(t)
        conflicts = 0
        for c in codes:
            need = None
            if c[0] == "1":
                need = "F"
            elif c[0] == "0" and c[1] == "U":
                need = "F"
            elif c[0] == "0" and c[1] == "V":
                need = "M"
            if need is not None and need != sex:
                conflicts += 1
        if conflicts > 0:
            return u.inv(tid, "mce_sex_conflict")
        return {"task_id": tid, "status": "valid", "checked_count": len(codes), "conflict_count": 0, "sex": sex, "result": "no_conflict"}

    def fn_render_pcs_axis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "code" not in d:
            return u.need(tid, ["code"])
        code = d.get("code")
        if not isinstance(code, str) or len(code) != 7:
            return u.inv(tid, "bad_code")
        for ch in code:
            if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                return u.inv(tid, "bad_code")
        section = {"0": "Medical and Surgical"}
        body = {"B": "Respiratory System", "U": "Female Reproductive System", "V": "Male Reproductive System", "H": "Skin and Breast", "D": "Gastrointestinal System", "T": "Urinary System", "X": "Anatomical Regions, Upper Extremities"}
        root = {"0": "Alteration", "1": "Bypass", "2": "Change", "3": "Control", "4": "Creation", "5": "Destruction", "6": "Detachment", "7": "Dilation", "8": "Division", "9": "Drainage", "B": "Excision", "C": "Extirpation", "D": "Extraction", "F": "Fragmentation", "G": "Fusion", "H": "Insertion", "J": "Inspection", "K": "Map", "L": "Occlusion", "M": "Reattachment", "N": "Release", "P": "Removal", "Q": "Repair", "R": "Replacement", "S": "Reposition", "T": "Resection", "U": "Supplement", "V": "Restriction", "W": "Revision", "X": "Transfer", "Y": "Transplantation"}
        approach = {"0": "Open", "3": "Percutaneous", "4": "Percutaneous Endoscopic", "7": "Via Natural or Artificial Opening", "8": "Via Natural or Artificial Opening Endoscopic", "9": "Via Natural or Artificial Opening Endoscopic with Percutaneous Endoscopic Assistance", "X": "External"}
        device = {"0": "Drainage Device", "1": "Radioactive Element", "2": "Monitoring Device", "3": "Infusion Device", "4": "Internal Fixation Device", "5": "External Fixation Device", "6": "Intraluminal Device", "7": "Autologous Tissue Substitute", "8": "Zooplastic Tissue", "9": "Other Device", "Z": "No Device"}
        qualifier = {"0": "No Qualifier", "X": "Diagnostic", "Z": "No Qualifier"}
        if code[0] not in section:
            return u.inv(tid, "unsupported_section")
        if code[1] not in body or code[2] not in root or code[4] not in approach or code[5] not in device or code[6] not in qualifier:
            return u.inv(tid, "unknown_axis")
        return {"task_id": tid, "status": "valid", "code": code, "section": section[code[0]], "body_system": body[code[1]], "root_operation": root[code[2]], "body_part": "Body Part " + code[3], "approach": approach[code[4]], "device": device[code[5]], "qualifier": qualifier[code[6]]}

    def fn_render_pcs_or_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "codes" not in d:
            return u.need(tid, ["codes"])
        raw = d.get("codes")
        if not isinstance(raw, str) or not raw or len(raw) > 200:
            return u.inv(tid, "bad_codes")
        toks = raw.split(",")
        if not toks or len(toks) > 20:
            return u.inv(tid, "bad_codes")
        codes = []
        for t in toks:
            if not isinstance(t, str) or len(t) != 7:
                return u.inv(tid, "bad_code")
            for ch in t:
                if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    return u.inv(tid, "bad_code")
            codes.append(t)
        out = []
        orc = 0
        nonc = 0
        anc = 0
        for c in codes:
            ap = c[4]
            if ap in ("0", "4"):
                cls = "OR"
                orc += 1
            elif ap in ("3", "7", "8", "9"):
                cls = "Non-OR Significant"
                nonc += 1
            elif ap in ("X", "F"):
                cls = "Ancillary"
                anc += 1
            else:
                return u.inv(tid, "unsupported_approach")
            out.append({"code": c, "class": cls})
        return {"task_id": tid, "status": "valid", "code_count": len(codes), "or_count": orc, "non_or_significant_count": nonc, "ancillary_count": anc, "classifications": out}

    def fn_render_ihs_mlr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [f for f in ("claim_type", "billed_cents", "mlr_cents") if f not in d]
        if miss:
            return u.need(tid, miss)
        ct = d.get("claim_type")
        if not isinstance(ct, str) or ct not in ("inpatient", "outpatient"):
            return u.inv(tid, "bad_claim_type")
        billed = u.int_in(d.get("billed_cents"), 0, 1000000000000)
        if billed is None:
            return u.inv(tid, "bad_billed_cents")
        mlr = u.int_in(d.get("mlr_cents"), 0, 1000000000000)
        if mlr is None:
            return u.inv(tid, "bad_mlr_cents")
        if mlr < billed:
            payable = mlr
            basis = "MLR"
        elif billed < mlr:
            payable = billed
            basis = "Billed"
        else:
            payable = billed
            basis = "Equal"
        return {"task_id": tid, "status": "valid", "claim_type": ct, "billed_cents": billed, "mlr_cents": mlr, "payable_cents": payable, "price_basis": basis}

    RENDER_FNS = {
        "med-icd10pcs-bilateral-multiple-check": fn_render_pcs_bilateral,
        "med-icd10pcs-mce-sex-conflict": fn_render_pcs_mce_sex,
        "med-icd10pcs-medsurg-axis-lookup": fn_render_pcs_axis,
        "med-icd10pcs-or-vs-nonor-drg-map": fn_render_pcs_or_map,
        "med-ihs-chs-prc-rate-calc": fn_render_ihs_mlr,
    }
    return RENDER_FNS


def _init_b2():
    import datetime

    def fn_render_incident(tid, d, u):
        import datetime, re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("est", "plan", "dos", "npi", "loc", "sched")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        est = d["est"]
        if type(est) is not bool:
            return u.inv(tid, "bad_est")
        plan = u.parse_date(d["plan"])
        if plan is None:
            return u.inv(tid, "bad_plan")
        ts_re = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2})T([01][0-9]|2[0-3]):([0-5][0-9])$")
        def parse_ts(v):
            if not isinstance(v, str):
                return None
            m = ts_re.match(v)
            if not m:
                return None
            dt = u.parse_date(m.group(1))
            if dt is None:
                return None
            return v, dt
        dos = parse_ts(d["dos"])
        if dos is None:
            return u.inv(tid, "bad_dos")
        npi = u.str_id(d["npi"])
        if npi is None:
            return u.inv(tid, "bad_npi")
        loc = u.str_id(d["loc"])
        if loc is None:
            return u.inv(tid, "bad_loc")
        sched = d["sched"]
        if not isinstance(sched, list):
            return u.inv(tid, "bad_sched")
        matched = False
        for item in sched:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_sched")
            if any(k not in item or item[k] is None for k in ("n", "l", "s", "e")):
                return u.inv(tid, "bad_sched")
            sn, sl = u.str_id(item["n"]), u.str_id(item["l"])
            sp, ep = parse_ts(item["s"]), parse_ts(item["e"])
            if sn is None or sl is None or sp is None or ep is None or sp[0] > ep[0]:
                return u.inv(tid, "bad_sched")
            if sn == npi and sl == loc and sp[0] <= dos[0] <= ep[0]:
                matched = True
        established = est is True
        plan_linked = plan <= dos[1]
        ok = bool(established and plan_linked and matched)
        return {"task_id": tid, "status": "valid", "established": established,
                "plan_linked": plan_linked, "scheduled": matched, "ok": ok}

    def fn_render_infusion(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "drugs" not in d or d["drugs"] is None:
            return u.need(tid, ["drugs"])
        drugs = d["drugs"]
        if not isinstance(drugs, list):
            return u.inv(tid, "bad_drugs")
        ts_re = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2})T([01][0-9]|2[0-3]):([0-5][0-9])$")
        def parse_ts(v):
            if not isinstance(v, str):
                return None
            m = ts_re.match(v)
            if not m:
                return None
            dt = u.parse_date(m.group(1))
            if dt is None:
                return None
            return dt.toordinal() * 1440 + int(m.group(2)) * 60 + int(m.group(3))
        rank = {"chemo": 3, "therapeutic": 2, "hydration": 1}
        parsed = []
        for item in drugs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_drugs")
            if any(k not in item or item[k] is None for k in ("c", "d", "s", "e")):
                return u.inv(tid, "bad_drugs")
            c = item["c"]
            if not isinstance(c, str) or c not in rank:
                return u.inv(tid, "bad_cat")
            name = u.str_id(item["d"])
            if name is None:
                return u.inv(tid, "bad_drug")
            s, e = parse_ts(item["s"]), parse_ts(item["e"])
            if s is None or e is None or e <= s:
                return u.inv(tid, "bad_time")
            parsed.append({"c": c, "d": name, "s": s, "e": e, "dur": e - s})
        parsed.sort(key=lambda x: (-rank[x["c"]], -x["dur"], x["s"], x["d"]))
        init = {"chemo": "96413", "therapeutic": "96365", "hydration": "96360"}
        seq = {"chemo": "96415", "therapeutic": "96367", "hydration": "96361"}
        conc = {"chemo": "96417", "therapeutic": "96368", "hydration": "96361"}
        addhr = {"chemo": "96415", "therapeutic": "96366", "hydration": "96361"}
        order, codes, minutes, total = [], [], [], 0
        for i, cur in enumerate(parsed):
            if i == 0:
                code = init[cur["c"]]
            else:
                overlap = any(p["s"] < cur["e"] and cur["s"] < p["e"] for p in parsed[:i])
                if overlap:
                    code = conc[cur["c"]]
                elif cur["dur"] > 60:
                    code = addhr[cur["c"]]
                else:
                    code = seq[cur["c"]]
            order.append(cur["d"])
            codes.append(code)
            minutes.append(cur["dur"])
            total += cur["dur"]
        return {"task_id": tid, "status": "valid", "order": order, "codes": codes,
                "minutes": minutes, "total_minutes": total}

    def fn_render_72h(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("tin", "admit", "outpatient")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        tin = u.str_id(d["tin"])
        if tin is None:
            return u.inv(tid, "bad_tin")
        admit = u.parse_date(d["admit"])
        if admit is None:
            return u.inv(tid, "bad_admit")
        outs = d["outpatient"]
        if not isinstance(outs, list):
            return u.inv(tid, "bad_outpatient")
        lower = admit - datetime.timedelta(days=3)
        matched = []
        for item in outs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_outpatient")
            if any(k not in item or item[k] is None for k in ("tin", "own", "date", "svc")):
                return u.inv(tid, "bad_outpatient")
            itin = u.str_id(item["tin"])
            own = item["own"]
            if itin is None or type(own) is not bool:
                return u.inv(tid, "bad_outpatient")
            dt = u.parse_date(item["date"])
            if dt is None:
                return u.inv(tid, "bad_outpatient")
            svc = item["svc"]
            if not isinstance(svc, str) or svc not in ("diagnostic", "related"):
                return u.inv(tid, "bad_svc")
            if itin == tin and own is True and lower <= dt < admit:
                matched.append((dt.isoformat(), svc))
        matched.sort()
        return {"task_id": tid, "status": "valid", "count": len(matched),
                "matched": [a + ":" + b for a, b in matched]}

    def fn_render_interim(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "claims" not in d or d["claims"] is None:
            return u.need(tid, ["claims"])
        claims = d["claims"]
        if not isinstance(claims, list) or len(claims) == 0:
            return u.inv(tid, "bad_claims")
        rows = []
        for item in claims:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_claims")
            if any(k not in item or item[k] is None for k in ("t", "f", "h", "d", "c", "m")):
                return u.inv(tid, "bad_claims")
            t = item["t"]
            if not isinstance(t, str) or t not in ("0112", "0113", "0114"):
                return u.inv(tid, "bad_tob")
            f, h = u.parse_date(item["f"]), u.parse_date(item["h"])
            if f is None or h is None or h < f:
                return u.inv(tid, "bad_date")
            drg = item["d"]
            if type(drg) is not bool:
                return u.inv(tid, "bad_drg")
            chg = u.int_in(item["c"], 0, 10 ** 12)
            cum = u.int_in(item["m"], 0, 10 ** 12)
            if chg is None or cum is None:
                return u.inv(tid, "bad_amount")
            rows.append({"t": t, "f": f, "h": h, "d": drg, "c": chg, "m": cum})
        contiguous = True
        for i in range(1, len(rows)):
            if rows[i]["f"] != rows[i - 1]["h"] + datetime.timedelta(days=1):
                contiguous = False
        tob_ok = rows[-1]["t"] == "0114" and all(r["t"] in ("0112", "0113") for r in rows[:-1])
        drg_ok = all((r["t"] == "0114" and r["d"] is False) or
                     (r["t"] in ("0112", "0113") and r["d"] is True) for r in rows)
        running = 0
        tie = True
        for r in rows:
            running += r["c"]
            if r["m"] != running:
                tie = False
        ok = bool(contiguous and tob_ok and drg_ok and tie)
        return {"task_id": tid, "status": "valid", "contiguous": contiguous, "tob_ok": tob_ok,
                "drg_ok": drg_ok, "charges_tie": tie, "cumulative": running, "ok": ok}

    def fn_render_outlier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("charges", "ccr_num", "ccr_den", "drg_payment", "threshold")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        charges = u.int_in(d["charges"], 0, 10 ** 15)
        ccr_num = u.int_in(d["ccr_num"], 0, 10 ** 9)
        ccr_den = u.int_in(d["ccr_den"], 1, 10 ** 9)
        drg_pay = u.int_in(d["drg_payment"], 0, 10 ** 15)
        threshold = u.int_in(d["threshold"], 0, 10 ** 15)
        if None in (charges, ccr_num, ccr_den, drg_pay, threshold):
            return u.inv(tid, "bad_int")
        cost = u.div_he(charges * ccr_num, ccr_den)
        base = drg_pay + threshold
        outlier = cost > base
        if outlier:
            pay = drg_pay + u.div_he((cost - base) * 80, 100)
        else:
            pay = drg_pay
        return {"task_id": tid, "status": "valid", "cost": cost, "base": base,
                "outlier": outlier, "payment": pay}

    RENDER_FNS = {
        "med-incident-to-schedule-verify": fn_render_incident,
        "med-infusion-hierarchy-sorter": fn_render_infusion,
        "med-inpatient-72hr-bundling-audit": fn_render_72h,
        "med-inpatient-interim-bill-tob112": fn_render_interim,
        "med-inpatient-outlier-threshold": fn_render_outlier,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_medigap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("plan", "allowed_cents", "part_b_ded_remaining_cents", "pr_balance_cents", "service_type")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        plan = u.str_id(d.get("plan"))
        if plan not in ("F", "G", "N"):
            return u.inv(tid, "invalid_plan")
        allowed = u.int_in(d.get("allowed_cents"), 0, 10**9)
        if allowed is None:
            return u.inv(tid, "invalid_allowed_cents")
        ded = u.int_in(d.get("part_b_ded_remaining_cents"), 0, 10**9)
        if ded is None:
            return u.inv(tid, "invalid_part_b_ded")
        pr = u.int_in(d.get("pr_balance_cents"), 0, 10**9)
        if pr is None:
            return u.inv(tid, "invalid_pr_balance")
        st = u.str_id(d.get("service_type"))
        if st not in ("office", "er", "other"):
            return u.inv(tid, "invalid_service_type")
        ded_applied = allowed if allowed < ded else ded
        coins = u.div_he((allowed - ded_applied) * 20, 100)
        if plan == "F":
            benefit = ded_applied + coins
        elif plan == "G":
            benefit = coins
        else:
            copay = 2000 if st == "office" else (5000 if st == "er" else 0)
            benefit = coins - copay
            if benefit < 0:
                benefit = 0
        payment = benefit if benefit < pr else pr
        return {
            "task_id": tid,
            "status": "valid",
            "plan": plan,
            "medigap_payment_cents": payment,
            "benefit_cents": benefit,
            "patient_residual_cents": pr - payment,
        }

    def fn_render_medrec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        if d.get("meds") is None and d.get("meds_csv") is None:
            return u.need(tid, ["meds", "meds_csv"])
        home = {}
        admit = {}
        discharge = {}
        if d.get("meds") is not None:
            rows = d.get("meds")
            if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "invalid_meds")
            parsed = []
            for item in rows:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_med_item")
                phase = u.str_id(item.get("phase"))
                rxcui = u.str_id(item.get("rxcui"))
                strength = u.str_id(item.get("strength"))
                dose = u.int_in(item.get("dose"), 0, 10**7)
                if phase not in ("home", "admit", "discharge"):
                    return u.inv(tid, "invalid_phase")
                if rxcui is None:
                    return u.inv(tid, "invalid_rxcui")
                if strength is None:
                    return u.inv(tid, "invalid_strength")
                if dose is None:
                    return u.inv(tid, "invalid_dose")
                parsed.append((phase, rxcui, strength, dose))
        else:
            raw = d.get("meds_csv")
            rows = u.parse_csv(raw, ("phase", "rxcui", "strength", "dose"), max_rows=50)
            if rows is None or len(rows) == 0:
                return u.inv(tid, "invalid_csv")
            parsed = []
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "invalid_csv_row")
                phase = u.str_id(row[0])
                rxcui = u.str_id(row[1])
                strength = u.str_id(row[2])
                dose = u.csv_int(row[3], 0, 10**7)
                if phase not in ("home", "admit", "discharge"):
                    return u.inv(tid, "invalid_phase")
                if rxcui is None:
                    return u.inv(tid, "invalid_rxcui")
                if strength is None:
                    return u.inv(tid, "invalid_strength")
                if dose is None:
                    return u.inv(tid, "invalid_dose")
                parsed.append((phase, rxcui, strength, dose))
        for phase, rxcui, strength, dose in parsed:
            target = home if phase == "home" else (admit if phase == "admit" else discharge)
            key = (rxcui, strength)
            target[key] = target.get(key, 0) + dose
        keys = sorted(set(home.keys()) | set(admit.keys()) | set(discharge.keys()))
        unchanged = []
        dose_changed = []
        added = []
        discontinued = []
        for key in keys:
            h = home.get(key)
            a = admit.get(key)
            s = discharge.get(key)
            out = {
                "rxcui": key[0],
                "strength": key[1],
                "home_dose": h,
                "admit_dose": a,
                "discharge_dose": s,
            }
            if h is not None and s is not None:
                if h == s and (a is None or a == h):
                    unchanged.append(out)
                else:
                    dose_changed.append(out)
            elif h is None and (s is not None or a is not None):
                added.append(out)
            elif h is not None and s is None:
                discontinued.append(out)
        return {
            "task_id": tid,
            "status": "valid",
            "unchanged": unchanged,
            "dose_changed": dose_changed,
            "added": added,
            "discontinued": discontinued,
            "counts": {
                "unchanged": len(unchanged),
                "dose_changed": len(dose_changed),
                "added": len(added),
                "discontinued": len(discontinued),
            },
        }

    def fn_render_mips(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("eligible_encounters", "submitted_codes")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        encs = d.get("eligible_encounters")
        if not isinstance(encs, list) or len(encs) == 0 or len(encs) > 100:
            return u.inv(tid, "invalid_eligible_encounters")
        ids = set()
        for enc in encs:
            if not isinstance(enc, dict):
                return u.inv(tid, "invalid_encounter_item")
            eid = u.str_id(enc.get("id"))
            cpt = u.str_id(enc.get("cpt"))
            icd = u.str_id(enc.get("icd"))
            if eid is None:
                return u.inv(tid, "invalid_encounter_id")
            if eid in ids:
                return u.inv(tid, "duplicate_encounter_id")
            if cpt is None or len(cpt) != 5 or not u.digits(cpt):
                return u.inv(tid, "invalid_cpt")
            if icd is None or len(icd) < 3 or not (("A" <= icd[0] <= "Z") or ("a" <= icd[0] <= "z")) or not u.digits(icd[1]):
                return u.inv(tid, "invalid_icd")
            ids.add(eid)
        subs = d.get("submitted_codes")
        if not isinstance(subs, list) or len(subs) > 100:
            return u.inv(tid, "invalid_submitted_codes")
        matched = set()
        for sub in subs:
            if not isinstance(sub, dict):
                return u.inv(tid, "invalid_submitted_item")
            eid = u.str_id(sub.get("encounter"))
            code = u.str_id(sub.get("code"))
            if eid is None or eid not in ids:
                return u.inv(tid, "unknown_encounter")
            ok_code = False
            if code is not None and len(code) == 5:
                if code[4] == "F" and u.digits(code[:4]):
                    if 1 <= int(code[:4]) <= 9007:
                        ok_code = True
                elif code[0] == "G" and u.digits(code[1:]):
                    ok_code = True
            if not ok_code:
                return u.inv(tid, "invalid_numerator_code")
            matched.add(eid)
        denom = len(ids)
        num = len(matched)
        gap = denom - num
        pct_bp = u.div_he(num * 10000, denom)
        missing_ids = sorted([eid for eid in ids if eid not in matched])
        return {
            "task_id": tid,
            "status": "valid",
            "denominator_count": denom,
            "matched_count": num,
            "gap_count": gap,
            "compliance_pct_bp": pct_bp,
            "missing_encounters": missing_ids,
        }

    def fn_render_drg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        req = ("age", "sex", "discharge_status", "length_of_stay", "principal_dx", "secondary_dx", "procedures")
        missing = sorted([k for k in req if k not in d or d[k] is None])
        if missing:
            return u.need(tid, missing)
        age = u.int_in(d.get("age"), 0, 130)
        if age is None:
            return u.inv(tid, "invalid_age")
        sex = u.str_id(d.get("sex"))
        if sex not in ("M", "F"):
            return u.inv(tid, "invalid_sex")
        status = u.str_id(d.get("discharge_status"))
        if status not in ("home", "snf", "expired"):
            return u.inv(tid, "invalid_discharge_status")
        los = u.int_in(d.get("length_of_stay"), 0, 365)
        if los is None:
            return u.inv(tid, "invalid_length_of_stay")
        def ok_dx(code):
            if not isinstance(code, str) or len(code) < 3 or len(code) > 8 or code != u.str_id(code):
                return False
            if "." in code:
                if code.count(".") != 1 or code.index(".") != 3 or len(code) == 4:
                    return False
                base = code[:3] + code[4:]
            else:
                base = code
            if len(base) < 3 or len(base) > 7:
                return False
            if not ("A" <= base[0] <= "Z") or not ("0" <= base[1] <= "9"):
                return False
            for ch in base[2:]:
                if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                    return False
            return True
        def ok_pcs(code):
            if not isinstance(code, str) or len(code) != 7 or code != u.str_id(code):
                return False
            for ch in code:
                if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                    return False
            return True
        pdx = u.str_id(d.get("principal_dx"))
        if not ok_dx(pdx):
            return u.inv(tid, "invalid_principal_dx")
        sec = d.get("secondary_dx")
        if not isinstance(sec, list) or len(sec) > 100:
            return u.inv(tid, "invalid_secondary_dx")
        for code in sec:
            if not ok_dx(code):
                return u.inv(tid, "invalid_secondary_dx")
        procs = d.get("procedures")
        if not isinstance(procs, list) or len(procs) > 100:
            return u.inv(tid, "invalid_procedures")
        for code in procs:
            if not ok_pcs(code):
                return u.inv(tid, "invalid_procedures")
        if len(sec) == 0 and len(procs) == 0:
            return u.inv(tid, "missing_secondary_or_procedure")
        return {
            "task_id": tid,
            "status": "valid",
            "grouper_ready": True,
            "secondary_dx_count": len(sec),
            "procedure_count": len(procs),
        }

    def fn_render_mod51(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        if "procedures" not in d or d["procedures"] is None:
            return u.need(tid, ["procedures"])
        procs = d.get("procedures")
        if not isinstance(procs, list) or len(procs) == 0 or len(procs) > 100:
            return u.inv(tid, "invalid_procedures")
        eligible = []
        for idx, item in enumerate(procs):
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_procedure_item")
            cpt = u.str_id(item.get("cpt"))
            fee = u.int_in(item.get("fee_cents"), 0, 10**9)
            exempt = item.get("mod51_exempt")
            if cpt is None or len(cpt) != 5 or not u.digits(cpt):
                return u.inv(tid, "invalid_cpt")
            if fee is None:
                return u.inv(tid, "invalid_fee_cents")
            if not isinstance(exempt, bool):
                return u.inv(tid, "invalid_mod51_exempt")
            if not exempt:
                eligible.append((cpt, fee, idx))
        if len(eligible) == 0:
            return u.inv(tid, "no_eligible_procedures")
        eligible.sort(key=lambda x: (-x[1], x[0], x[2]))
        lines = []
        total = 0
        for rank, (cpt, fee, _idx) in enumerate(eligible, start=1):
            paid = fee if rank == 1 else u.div_he(fee * 50, 100)
            total += paid
            lines.append({"rank": rank, "cpt": cpt, "fee_cents": fee, "paid_cents": paid})
        return {
            "task_id": tid,
            "status": "valid",
            "eligible_count": len(eligible),
            "total_paid_cents": total,
            "lines": lines,
        }

    RENDER_FNS = {
        "med-medigap-plan-g-n-cob-calc": fn_render_medigap,
        "med-medrec-three-way-rx-diff": fn_render_medrec,
        "med-mips-cpt2-g-code-completeness": fn_render_mips,
        "med-msdrg-grouper-input-check": fn_render_drg,
        "med-multiple-surgery-51-100-50-calc": fn_render_mod51,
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
