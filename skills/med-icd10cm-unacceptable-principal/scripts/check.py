#!/usr/bin/env python3
"""Clean-room independent verifier for med-icd10cm-unacceptable-principal."""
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

    def check_mce(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        needed = ("primary_dx", "dx_codes", "encounter_type")
        absent = sorted([f for f in needed if f not in d])
        if absent:
            return u.need(tid, absent)
        primary = d["primary_dx"]
        codes = d["dx_codes"]
        encounter = d["encounter_type"]
        if not _valid_dx(primary):
            return u.inv(tid, "bad_dx")
        if not isinstance(codes, list) or not (1 <= len(codes) <= 50):
            return u.inv(tid, "bad_list")
        for item in codes:
            if not _valid_dx(item):
                return u.inv(tid, "bad_list")
        if not isinstance(encounter, str) or encounter not in {"inpatient", "outpatient"}:
            return u.inv(tid, "bad_enc")
        if primary not in codes:
            return u.inv(tid, "dx_mismatch")
        if encounter == "inpatient":
            if primary[0] in {"V", "W", "X", "Y"}:
                return u.inv(tid, "extcause")
            if primary in MANIFESTATION:
                return u.inv(tid, "manifest")
            if primary in MCE_UNACCEPTABLE:
                return u.inv(tid, "mce_ban")
        return {"task_id": tid, "status": "valid", "acceptable": True, "code_count": len(codes)}

    def check_unspec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("coder", "dx_codes", "specific_available")
        absent = sorted([f for f in fields if f not in d])
        if absent:
            return u.need(tid, absent)
        coder = d["coder"]
        codes = d["dx_codes"]
        specific = d["specific_available"]
        if type(coder) is not str or not (1 <= len(coder) <= 40) or coder != coder.strip():
            return u.inv(tid, "bad_coder")
        for ch in coder:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_coder")
        if not isinstance(codes, list) or not (1 <= len(codes) <= 100):
            return u.inv(tid, "bad_list")
        for item in codes:
            if not _valid_dx(item):
                return u.inv(tid, "bad_list")
        if not isinstance(specific, list) or len(specific) > 100:
            return u.inv(tid, "bad_spec")
        for item in specific:
            if not _valid_dx(item):
                return u.inv(tid, "bad_spec")
        total = len(codes)
        unspec_count = 0
        for c in codes:
            if c[-1] == "9":
                unspec_count += 1
        specific_set = set(specific)
        hit_count = 0
        for c in codes:
            if c[-1] == "9" and c in specific_set:
                hit_count += 1
        bp = u.div_he(unspec_count * 10000, total)
        return {"task_id": tid, "status": "valid", "coder": coder, "denominator": total,
                "unspecified": unspec_count, "rate_bp": bp, "specificity_hits": hit_count}

    def check_zrule(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        needed = ("dx_codes", "encounter_setting")
        absent = sorted([f for f in needed if f not in d])
        if absent:
            return u.need(tid, absent)
        codes = d["dx_codes"]
        setting = d["encounter_setting"]
        if not isinstance(codes, list) or not (1 <= len(codes) <= 50):
            return u.inv(tid, "bad_list")
        for item in codes:
            if not _valid_dx(item):
                return u.inv(tid, "bad_list")
        if not isinstance(setting, str) or setting not in {"inpatient", "outpatient"}:
            return u.inv(tid, "bad_setting")
        for idx in range(len(codes)):
            c = codes[idx]
            if c in Z_PRINCIPAL_ONLY and idx > 0:
                return u.inv(tid, "z_princ")
            if c in Z_SECONDARY_ONLY and idx == 0:
                return u.inv(tid, "z_sec_only")
        z_count = sum(1 for c in codes if c.startswith("Z"))
        return {"task_id": tid, "status": "valid", "z_count": z_count, "rule_ok": True}

    def check_pcs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        fields = ("pcs_code", "section")
        absent = sorted([f for f in fields if f not in d])
        if absent:
            return u.need(tid, absent)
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

    def check_row(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        needed = ("pcs_code", "table_rows")
        absent = sorted([f for f in needed if f not in d])
        if absent:
            return u.need(tid, absent)
        code = d["pcs_code"]
        rows = d["table_rows"]
        if not _valid_pcs(code):
            return u.inv(tid, "bad_pcs")
        if not isinstance(rows, list) or not (1 <= len(rows) <= 200):
            return u.inv(tid, "bad_rows")
        for row in rows:
            if not _valid_pcs(row):
                return u.inv(tid, "bad_rows")
        if code not in rows:
            return u.inv(tid, "no_leaf")
        return {"task_id": tid, "status": "valid", "expanded_leaf": True, "row_count": len(rows)}

    CHECK_FNS = {
        "med-icd10cm-unacceptable-principal": check_mce,
        "med-icd10cm-unspecified-9-rate": check_unspec,
        "med-icd10cm-zcode-primary-allow": check_zrule,
        "med-icd10pcs-7char-syntax-no-io": check_pcs,
        "med-icd10pcs-approach-bodypart-edit": check_row,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_pcs_bilateral(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("codes", "documented_count") if f not in d]
        if missing:
            return u.need(tid, missing)
        documented = u.int_in(d.get("documented_count"), 0, 100)
        if documented is None:
            return u.inv(tid, "bad_documented_count")
        raw = d.get("codes")
        if not isinstance(raw, str) or len(raw) == 0 or len(raw) > 200:
            return u.inv(tid, "bad_codes")
        parts = raw.split(",")
        if len(parts) < 1 or len(parts) > 20:
            return u.inv(tid, "bad_codes")
        parsed = []
        for p in parts:
            if not isinstance(p, str) or len(p) != 7:
                return u.inv(tid, "bad_code")
            good = True
            for ch in p:
                if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    good = False
                    break
            if not good:
                return u.inv(tid, "bad_code")
            parsed.append(p)
        freq = {}
        for c in parsed:
            if c in freq:
                freq[c] += 1
            else:
                freq[c] = 1
        for c in freq:
            if freq[c] > 1 and documented < freq[c]:
                return u.inv(tid, "duplicate_without_count")
        buckets = {}
        for c in parsed:
            k = c[0:3] + c[4:7]
            bp = c[3]
            if k not in buckets:
                buckets[k] = [bp]
            elif bp not in buckets[k]:
                buckets[k].append(bp)
        pairs = 0
        for k in buckets:
            if len(buckets[k]) == 2:
                pairs += 1
        if pairs > 0:
            classification = "bilateral_ok"
        elif len(parsed) == len(freq):
            classification = "single_site"
        else:
            classification = "duplicate_documented"
        return {"task_id": tid, "status": "valid", "code_count": len(parsed), "unique_count": len(freq), "bilateral_pairs": pairs, "classification": classification}

    def fn_check_pcs_mce_sex(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("codes", "sex") if f not in d]
        if missing:
            return u.need(tid, missing)
        sex = d.get("sex")
        if not isinstance(sex, str) or sex not in ("M", "F"):
            return u.inv(tid, "bad_sex")
        raw = d.get("codes")
        if not isinstance(raw, str) or len(raw) == 0 or len(raw) > 200:
            return u.inv(tid, "bad_codes")
        parts = raw.split(",")
        if len(parts) < 1 or len(parts) > 20:
            return u.inv(tid, "bad_codes")
        parsed = []
        for p in parts:
            if not isinstance(p, str) or len(p) != 7:
                return u.inv(tid, "bad_code")
            for ch in p:
                if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    return u.inv(tid, "bad_code")
            parsed.append(p)
        bad = 0
        for c in parsed:
            required = None
            if c[0] == "1":
                required = "F"
            elif c[0] == "0" and c[1] == "U":
                required = "F"
            elif c[0] == "0" and c[1] == "V":
                required = "M"
            if required is not None and required != sex:
                bad += 1
        if bad > 0:
            return u.inv(tid, "mce_sex_conflict")
        return {"task_id": tid, "status": "valid", "checked_count": len(parsed), "conflict_count": 0, "sex": sex, "result": "no_conflict"}

    def fn_check_pcs_axis(tid, d, u):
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
        sec_map = {"0": "Medical and Surgical"}
        sys_map = {"B": "Respiratory System", "U": "Female Reproductive System", "V": "Male Reproductive System", "H": "Skin and Breast", "D": "Gastrointestinal System", "T": "Urinary System", "X": "Anatomical Regions, Upper Extremities"}
        op_map = {"0": "Alteration", "1": "Bypass", "2": "Change", "3": "Control", "4": "Creation", "5": "Destruction", "6": "Detachment", "7": "Dilation", "8": "Division", "9": "Drainage", "B": "Excision", "C": "Extirpation", "D": "Extraction", "F": "Fragmentation", "G": "Fusion", "H": "Insertion", "J": "Inspection", "K": "Map", "L": "Occlusion", "M": "Reattachment", "N": "Release", "P": "Removal", "Q": "Repair", "R": "Replacement", "S": "Reposition", "T": "Resection", "U": "Supplement", "V": "Restriction", "W": "Revision", "X": "Transfer", "Y": "Transplantation"}
        app_map = {"0": "Open", "3": "Percutaneous", "4": "Percutaneous Endoscopic", "7": "Via Natural or Artificial Opening", "8": "Via Natural or Artificial Opening Endoscopic", "9": "Via Natural or Artificial Opening Endoscopic with Percutaneous Endoscopic Assistance", "X": "External"}
        dev_map = {"0": "Drainage Device", "1": "Radioactive Element", "2": "Monitoring Device", "3": "Infusion Device", "4": "Internal Fixation Device", "5": "External Fixation Device", "6": "Intraluminal Device", "7": "Autologous Tissue Substitute", "8": "Zooplastic Tissue", "9": "Other Device", "Z": "No Device"}
        qual_map = {"0": "No Qualifier", "X": "Diagnostic", "Z": "No Qualifier"}
        if code[0] not in sec_map:
            return u.inv(tid, "unsupported_section")
        if code[1] not in sys_map or code[2] not in op_map or code[4] not in app_map or code[5] not in dev_map or code[6] not in qual_map:
            return u.inv(tid, "unknown_axis")
        return {"task_id": tid, "status": "valid", "code": code, "section": sec_map[code[0]], "body_system": sys_map[code[1]], "root_operation": op_map[code[2]], "body_part": "Body Part " + code[3], "approach": app_map[code[4]], "device": dev_map[code[5]], "qualifier": qual_map[code[6]]}

    def fn_check_pcs_or_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "codes" not in d:
            return u.need(tid, ["codes"])
        raw = d.get("codes")
        if not isinstance(raw, str) or len(raw) == 0 or len(raw) > 200:
            return u.inv(tid, "bad_codes")
        parts = raw.split(",")
        if len(parts) < 1 or len(parts) > 20:
            return u.inv(tid, "bad_codes")
        parsed = []
        for p in parts:
            if not isinstance(p, str) or len(p) != 7:
                return u.inv(tid, "bad_code")
            for ch in p:
                if not (("A" <= ch <= "Z") or ("0" <= ch <= "9")):
                    return u.inv(tid, "bad_code")
            parsed.append(p)
        rows = []
        count_or = 0
        count_non = 0
        count_anc = 0
        for c in parsed:
            ap = c[4]
            if ap in ("0", "4"):
                kind = "OR"
                count_or += 1
            elif ap in ("3", "7", "8", "9"):
                kind = "Non-OR Significant"
                count_non += 1
            elif ap in ("X", "F"):
                kind = "Ancillary"
                count_anc += 1
            else:
                return u.inv(tid, "unsupported_approach")
            rows.append({"code": c, "class": kind})
        return {"task_id": tid, "status": "valid", "code_count": len(parsed), "or_count": count_or, "non_or_significant_count": count_non, "ancillary_count": count_anc, "classifications": rows}

    def fn_check_ihs_mlr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("claim_type", "billed_cents", "mlr_cents") if f not in d]
        if missing:
            return u.need(tid, missing)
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

    CHECK_FNS = {
        "med-icd10pcs-bilateral-multiple-check": fn_check_pcs_bilateral,
        "med-icd10pcs-mce-sex-conflict": fn_check_pcs_mce_sex,
        "med-icd10pcs-medsurg-axis-lookup": fn_check_pcs_axis,
        "med-icd10pcs-or-vs-nonor-drg-map": fn_check_pcs_or_map,
        "med-ihs-chs-prc-rate-calc": fn_check_ihs_mlr,
    }
    return CHECK_FNS


def _init_b2():
    import datetime

    def fn_check_incident(tid, d, u):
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
        pat = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2})T([01][0-9]|2[0-3]):([0-5][0-9])$")
        def ts(v):
            if not isinstance(v, str):
                return None
            m = pat.match(v)
            if m is None:
                return None
            dd = u.parse_date(m.group(1))
            if dd is None:
                return None
            return (v, dd)
        dos = ts(d["dos"])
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
            for k in ("n", "l", "s", "e"):
                if k not in item or item[k] is None:
                    return u.inv(tid, "bad_sched")
            sn, sl = u.str_id(item["n"]), u.str_id(item["l"])
            sp, ep = ts(item["s"]), ts(item["e"])
            if sn is None or sl is None or sp is None or ep is None or sp[0] > ep[0]:
                return u.inv(tid, "bad_sched")
            if sn == npi and sl == loc and sp[0] <= dos[0] <= ep[0]:
                matched = True
        established = est is True
        plan_linked = plan <= dos[1]
        ok = bool(established and plan_linked and matched)
        return {"task_id": tid, "status": "valid", "established": established,
                "plan_linked": plan_linked, "scheduled": matched, "ok": ok}

    def fn_check_infusion(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "drugs" not in d or d["drugs"] is None:
            return u.need(tid, ["drugs"])
        drugs = d["drugs"]
        if not isinstance(drugs, list):
            return u.inv(tid, "bad_drugs")
        pat = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2})T([01][0-9]|2[0-3]):([0-5][0-9])$")
        def mins(v):
            if not isinstance(v, str):
                return None
            m = pat.match(v)
            if m is None:
                return None
            dd = u.parse_date(m.group(1))
            if dd is None:
                return None
            return dd.toordinal() * 1440 + int(m.group(2)) * 60 + int(m.group(3))
        rank = {"chemo": 3, "therapeutic": 2, "hydration": 1}
        rows = []
        for item in drugs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_drugs")
            for k in ("c", "d", "s", "e"):
                if k not in item or item[k] is None:
                    return u.inv(tid, "bad_drugs")
            c = item["c"]
            if not isinstance(c, str) or c not in ("chemo", "therapeutic", "hydration"):
                return u.inv(tid, "bad_cat")
            name = u.str_id(item["d"])
            if name is None:
                return u.inv(tid, "bad_drug")
            s, e = mins(item["s"]), mins(item["e"])
            if s is None or e is None or e <= s:
                return u.inv(tid, "bad_time")
            rows.append({"c": c, "d": name, "s": s, "e": e, "dur": e - s})
        rows.sort(key=lambda x: (-rank[x["c"]], -x["dur"], x["s"], x["d"]))
        initial = {"chemo": "96413", "therapeutic": "96365", "hydration": "96360"}
        sequential = {"chemo": "96415", "therapeutic": "96367", "hydration": "96361"}
        concurrent = {"chemo": "96417", "therapeutic": "96368", "hydration": "96361"}
        additional = {"chemo": "96415", "therapeutic": "96366", "hydration": "96361"}
        order, codes, minutes, total = [], [], [], 0
        for i, cur in enumerate(rows):
            if i == 0:
                code = initial[cur["c"]]
            else:
                hit = False
                for p in rows[:i]:
                    if p["s"] < cur["e"] and cur["s"] < p["e"]:
                        hit = True
                        break
                if hit:
                    code = concurrent[cur["c"]]
                elif cur["dur"] > 60:
                    code = additional[cur["c"]]
                else:
                    code = sequential[cur["c"]]
            order.append(cur["d"])
            codes.append(code)
            minutes.append(cur["dur"])
            total += cur["dur"]
        return {"task_id": tid, "status": "valid", "order": order, "codes": codes,
                "minutes": minutes, "total_minutes": total}

    def fn_check_72h(tid, d, u):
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
        low = admit - datetime.timedelta(days=3)
        matched = []
        for item in outs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_outpatient")
            for k in ("tin", "own", "date", "svc"):
                if k not in item or item[k] is None:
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
            if itin == tin and own is True and low <= dt < admit:
                matched.append((dt.isoformat(), svc))
        matched.sort()
        return {"task_id": tid, "status": "valid", "count": len(matched),
                "matched": [a + ":" + b for a, b in matched]}

    def fn_check_interim(tid, d, u):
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
            for k in ("t", "f", "h", "d", "c", "m"):
                if k not in item or item[k] is None:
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
        total = 0
        tie = True
        for r in rows:
            total += r["c"]
            if r["m"] != total:
                tie = False
        ok = bool(contiguous and tob_ok and drg_ok and tie)
        return {"task_id": tid, "status": "valid", "contiguous": contiguous, "tob_ok": tob_ok,
                "drg_ok": drg_ok, "charges_tie": tie, "cumulative": total, "ok": ok}

    def fn_check_outlier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("charges", "ccr_num", "ccr_den", "drg_payment", "threshold")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        vals = []
        for key, lo, hi in (("charges", 0, 10 ** 15), ("ccr_num", 0, 10 ** 9),
                            ("ccr_den", 1, 10 ** 9), ("drg_payment", 0, 10 ** 15),
                            ("threshold", 0, 10 ** 15)):
            v = u.int_in(d[key], lo, hi)
            if v is None:
                return u.inv(tid, "bad_int")
            vals.append(v)
        charges, ccr_num, ccr_den, drg_pay, threshold = vals
        cost = u.div_he(charges * ccr_num, ccr_den)
        base = drg_pay + threshold
        outlier = cost > base
        if outlier:
            pay = drg_pay + u.div_he((cost - base) * 80, 100)
        else:
            pay = drg_pay
        return {"task_id": tid, "status": "valid", "cost": cost, "base": base,
                "outlier": outlier, "payment": pay}

    CHECK_FNS = {
        "med-incident-to-schedule-verify": fn_check_incident,
        "med-infusion-hierarchy-sorter": fn_check_infusion,
        "med-inpatient-72hr-bundling-audit": fn_check_72h,
        "med-inpatient-interim-bill-tob112": fn_check_interim,
        "med-inpatient-outlier-threshold": fn_check_outlier,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_medigap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        need_keys = ["plan", "allowed_cents", "part_b_ded_remaining_cents", "pr_balance_cents", "service_type"]
        miss = []
        for k in need_keys:
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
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
        ded_used = min(allowed, ded)
        twenty = u.div_he((allowed - ded_used) * 20, 100)
        if plan == "F":
            benefit = twenty + ded_used
        elif plan == "G":
            benefit = twenty
        else:
            cut = 2000 if st == "office" else (5000 if st == "er" else 0)
            benefit = twenty - cut if twenty > cut else 0
        payment = min(benefit, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "plan": plan,
            "medigap_payment_cents": payment,
            "benefit_cents": benefit,
            "patient_residual_cents": pr - payment,
        }

    def fn_check_medrec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        have_json = d.get("meds") is not None
        have_csv = d.get("meds_csv") is not None
        if not have_json and not have_csv:
            return u.need(tid, ["meds", "meds_csv"])
        maps = {"home": {}, "admit": {}, "discharge": {}}
        recs = []
        if have_json:
            raw_rows = d.get("meds")
            if not isinstance(raw_rows, list) or len(raw_rows) == 0 or len(raw_rows) > 50:
                return u.inv(tid, "invalid_meds")
            for it in raw_rows:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_med_item")
                ph = u.str_id(it.get("phase"))
                rx = u.str_id(it.get("rxcui"))
                stg = u.str_id(it.get("strength"))
                ds = u.int_in(it.get("dose"), 0, 10**7)
                if ph not in ("home", "admit", "discharge"):
                    return u.inv(tid, "invalid_phase")
                if rx is None:
                    return u.inv(tid, "invalid_rxcui")
                if stg is None:
                    return u.inv(tid, "invalid_strength")
                if ds is None:
                    return u.inv(tid, "invalid_dose")
                recs.append((ph, rx, stg, ds))
        else:
            csv_rows = u.parse_csv(d.get("meds_csv"), ("phase", "rxcui", "strength", "dose"), max_rows=50)
            if csv_rows is None or len(csv_rows) == 0:
                return u.inv(tid, "invalid_csv")
            for r in csv_rows:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "invalid_csv_row")
                ph = u.str_id(r[0])
                rx = u.str_id(r[1])
                stg = u.str_id(r[2])
                ds = u.csv_int(r[3], 0, 10**7)
                if ph not in ("home", "admit", "discharge"):
                    return u.inv(tid, "invalid_phase")
                if rx is None:
                    return u.inv(tid, "invalid_rxcui")
                if stg is None:
                    return u.inv(tid, "invalid_strength")
                if ds is None:
                    return u.inv(tid, "invalid_dose")
                recs.append((ph, rx, stg, ds))
        for ph, rx, stg, ds in recs:
            k = (rx, stg)
            m = maps[ph]
            m[k] = m.get(k, 0) + ds
        all_keys = sorted(set(maps["home"]) | set(maps["admit"]) | set(maps["discharge"]))
        groups = {"unchanged": [], "dose_changed": [], "added": [], "discontinued": []}
        for k in all_keys:
            h = maps["home"].get(k)
            a = maps["admit"].get(k)
            s = maps["discharge"].get(k)
            row = {"rxcui": k[0], "strength": k[1], "home_dose": h, "admit_dose": a, "discharge_dose": s}
            if h is not None and s is not None:
                if h == s and (a is None or a == h):
                    groups["unchanged"].append(row)
                else:
                    groups["dose_changed"].append(row)
            elif h is None and (s is not None or a is not None):
                groups["added"].append(row)
            elif h is not None and s is None:
                groups["discontinued"].append(row)
        return {
            "task_id": tid,
            "status": "valid",
            "unchanged": groups["unchanged"],
            "dose_changed": groups["dose_changed"],
            "added": groups["added"],
            "discontinued": groups["discontinued"],
            "counts": {name: len(groups[name]) for name in ("unchanged", "dose_changed", "added", "discontinued")},
        }

    def fn_check_mips(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        miss = []
        for k in ("eligible_encounters", "submitted_codes"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, sorted(miss))
        encs = d.get("eligible_encounters")
        if not isinstance(encs, list) or len(encs) == 0 or len(encs) > 100:
            return u.inv(tid, "invalid_eligible_encounters")
        id_list = []
        for enc in encs:
            if not isinstance(enc, dict):
                return u.inv(tid, "invalid_encounter_item")
            eid = u.str_id(enc.get("id"))
            cpt = u.str_id(enc.get("cpt"))
            icd = u.str_id(enc.get("icd"))
            if eid is None:
                return u.inv(tid, "invalid_encounter_id")
            if eid in id_list:
                return u.inv(tid, "duplicate_encounter_id")
            if cpt is None or len(cpt) != 5 or not u.digits(cpt):
                return u.inv(tid, "invalid_cpt")
            if icd is None or len(icd) < 3 or not (("A" <= icd[0] <= "Z") or ("a" <= icd[0] <= "z")) or not u.digits(icd[1]):
                return u.inv(tid, "invalid_icd")
            id_list.append(eid)
        id_set = set(id_list)
        subs = d.get("submitted_codes")
        if not isinstance(subs, list) or len(subs) > 100:
            return u.inv(tid, "invalid_submitted_codes")
        covered = set()
        for sub in subs:
            if not isinstance(sub, dict):
                return u.inv(tid, "invalid_submitted_item")
            eid = u.str_id(sub.get("encounter"))
            code = u.str_id(sub.get("code"))
            if eid is None or eid not in id_set:
                return u.inv(tid, "unknown_encounter")
            valid = False
            if code is not None and len(code) == 5:
                if code.endswith("F") and u.digits(code[:4]) and 1 <= int(code[:4]) <= 9007:
                    valid = True
                if code[0] == "G" and u.digits(code[1:]):
                    valid = True
            if not valid:
                return u.inv(tid, "invalid_numerator_code")
            covered.add(eid)
        denom = len(id_set)
        num = len(covered)
        return {
            "task_id": tid,
            "status": "valid",
            "denominator_count": denom,
            "matched_count": num,
            "gap_count": denom - num,
            "compliance_pct_bp": u.div_he(num * 10000, denom),
            "missing_encounters": sorted([eid for eid in id_set if eid not in covered]),
        }

    def fn_check_drg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        need = ("age", "sex", "discharge_status", "length_of_stay", "principal_dx", "secondary_dx", "procedures")
        miss = sorted([k for k in need if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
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
        pdx = u.str_id(d.get("principal_dx"))
        if not isinstance(pdx, str) or len(pdx) < 3 or len(pdx) > 8:
            return u.inv(tid, "invalid_principal_dx")
        if "." in pdx:
            if pdx.count(".") != 1 or pdx.index(".") != 3 or len(pdx) == 4:
                return u.inv(tid, "invalid_principal_dx")
            pbase = pdx[:3] + pdx[4:]
        else:
            pbase = pdx
        if len(pbase) < 3 or len(pbase) > 7 or not ("A" <= pbase[0] <= "Z") or not ("0" <= pbase[1] <= "9"):
            return u.inv(tid, "invalid_principal_dx")
        for ch in pbase[2:]:
            if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                return u.inv(tid, "invalid_principal_dx")
        sec = d.get("secondary_dx")
        if not isinstance(sec, list) or len(sec) > 100:
            return u.inv(tid, "invalid_secondary_dx")
        for code in sec:
            if not isinstance(code, str) or len(code) < 3 or len(code) > 8 or code != u.str_id(code):
                return u.inv(tid, "invalid_secondary_dx")
            if "." in code:
                if code.count(".") != 1 or code.index(".") != 3 or len(code) == 4:
                    return u.inv(tid, "invalid_secondary_dx")
                b = code[:3] + code[4:]
            else:
                b = code
            if len(b) < 3 or len(b) > 7 or not ("A" <= b[0] <= "Z") or not ("0" <= b[1] <= "9"):
                return u.inv(tid, "invalid_secondary_dx")
            for ch in b[2:]:
                if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                    return u.inv(tid, "invalid_secondary_dx")
        procs = d.get("procedures")
        if not isinstance(procs, list) or len(procs) > 100:
            return u.inv(tid, "invalid_procedures")
        for code in procs:
            if not isinstance(code, str) or len(code) != 7 or code != u.str_id(code):
                return u.inv(tid, "invalid_procedures")
            for ch in code:
                if not (("0" <= ch <= "9") or ("A" <= ch <= "Z")):
                    return u.inv(tid, "invalid_procedures")
        if len(sec) + len(procs) == 0:
            return u.inv(tid, "missing_secondary_or_procedure")
        return {
            "task_id": tid,
            "status": "valid",
            "grouper_ready": True,
            "secondary_dx_count": len(sec),
            "procedure_count": len(procs),
        }

    def fn_check_mod51(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        if "procedures" not in d or d["procedures"] is None:
            return u.need(tid, ["procedures"])
        procs = d.get("procedures")
        if not isinstance(procs, list) or len(procs) == 0 or len(procs) > 100:
            return u.inv(tid, "invalid_procedures")
        rows = []
        for n, item in enumerate(procs):
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_procedure_item")
            cpt = u.str_id(item.get("cpt"))
            fee = u.int_in(item.get("fee_cents"), 0, 10**9)
            ex = item.get("mod51_exempt")
            if cpt is None or len(cpt) != 5 or not u.digits(cpt):
                return u.inv(tid, "invalid_cpt")
            if fee is None:
                return u.inv(tid, "invalid_fee_cents")
            if not isinstance(ex, bool):
                return u.inv(tid, "invalid_mod51_exempt")
            if ex is False:
                rows.append((cpt, fee, n))
        if not rows:
            return u.inv(tid, "no_eligible_procedures")
        rows.sort(key=lambda t: (-t[1], t[0], t[2]))
        out = []
        grand = 0
        pos = 1
        for cpt, fee, _n in rows:
            amount = fee if pos == 1 else u.div_he(fee * 50, 100)
            grand += amount
            out.append({"rank": pos, "cpt": cpt, "fee_cents": fee, "paid_cents": amount})
            pos += 1
        return {
            "task_id": tid,
            "status": "valid",
            "eligible_count": len(rows),
            "total_paid_cents": grand,
            "lines": out,
        }

    CHECK_FNS = {
        "med-medigap-plan-g-n-cob-calc": fn_check_medigap,
        "med-medrec-three-way-rx-diff": fn_check_medrec,
        "med-mips-cpt2-g-code-completeness": fn_check_mips,
        "med-msdrg-grouper-input-check": fn_check_drg,
        "med-multiple-surgery-51-100-50-calc": fn_check_mod51,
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
