#!/usr/bin/env python3
"""Deterministic renderer for med-ccda-schematron-error-triage."""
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
  "med-ccda-schematron-error-triage": "med-ccda-schematron-error-triage",
  "med-ccda-social-history-smoking-ext": "med-ccda-social-history-smoking-ext",
  "med-ccda-to-fhir-uscore-parity": "med-ccda-to-fhir-uscore-parity",
  "med-cdc-cdcrec-race-ethnicity-norm": "med-cdc-cdcrec-race-ethnicity-norm",
  "med-cdisc-adam-adsl-trace-audit": "med-cdisc-adam-adsl-trace-audit",
  "med-clia-10char-cert-type-check": "med-clia-10char-cert-type-check",
  "med-clinical-dw-etl-row-checksum": "med-clinical-dw-etl-row-checksum",
  "med-clinical-image-exif-strip-audit": "med-clinical-image-exif-strip-audit",
  "med-clinical-nlp-phi-offset-span-qa": "med-clinical-nlp-phi-offset-span-qa",
  "med-clinicaltrials-gov-prs-xml-lint": "med-clinicaltrials-gov-prs-xml-lint",
  "med-consort-strobe-flow-conserve": "med-consort-strobe-flow-conserve",
  "med-cpic-pgx-diplotype-activity": "med-cpic-pgx-diplotype-activity",
  "med-cql-library-elm-dependency-lint": "med-cql-library-elm-dependency-lint",
  "med-crf-visit-window-missingness": "med-crf-visit-window-missingness",
  "med-crispr-grna-pam-bed-offtarget": "med-crispr-grna-pam-bed-offtarget",
  "med-dicom-dicomdir-offset-lint": "med-dicom-dicomdir-offset-lint",
  "med-dicom-modality-tag-whitelist": "med-dicom-modality-tag-whitelist",
  "med-dicom-mwl-ris-order-align": "med-dicom-mwl-ris-order-align",
  "med-dicom-rdsr-dose-drl-threshold": "med-dicom-rdsr-dose-drl-threshold",
  "med-dicom-sup142-deid-tag-audit": "med-dicom-sup142-deid-tag-audit"
}
REQ_FIELDS = {
  "med-ccda-schematron-error-triage": [
    "errors"
  ],
  "med-ccda-social-history-smoking-ext": [
    "smoking_loinc",
    "smoking_snomed",
    "birth_sex",
    "birth_sex_oid"
  ],
  "med-ccda-to-fhir-uscore-parity": [
    "ccda",
    "fhir"
  ],
  "med-cdc-cdcrec-race-ethnicity-norm": [
    "entries"
  ],
  "med-cdisc-adam-adsl-trace-audit": [
    "adsl",
    "lb",
    "sdtm"
  ],
  "med-clia-10char-cert-type-check": [
    "clia_id",
    "cert_type"
  ],
  "med-clinical-dw-etl-row-checksum": [
    "src_rows",
    "tgt_rows",
    "src_hash",
    "tgt_hash",
    "fk_orphans",
    "drift_bp"
  ],
  "med-clinical-image-exif-strip-audit": [
    "fmt",
    "gps_tags",
    "serial_tags",
    "ts_tags",
    "xmp_tags"
  ],
  "med-clinical-nlp-phi-offset-span-qa": [
    "note_text",
    "spans"
  ],
  "med-clinicaltrials-gov-prs-xml-lint": [
    "nct_id",
    "study_type",
    "enrollment",
    "primary_completion",
    "completion",
    "eligibility",
    "outcome_measure"
  ],
  "med-consort-strobe-flow-conserve": [
    "splits"
  ],
  "med-cpic-pgx-diplotype-activity": [
    "gene",
    "diplotype"
  ],
  "med-cql-library-elm-dependency-lint": [
    "lib",
    "fhir",
    "vs",
    "manifest"
  ],
  "med-crf-visit-window-missingness": [
    "rand",
    "visits",
    "crfs"
  ],
  "med-crispr-grna-pam-bed-offtarget": [
    "seq",
    "pam",
    "chrom",
    "start",
    "end",
    "exons"
  ],
  "med-dicom-dicomdir-offset-lint": [
    "case_id",
    "records",
    "files"
  ],
  "med-dicom-modality-tag-whitelist": [
    "case_id",
    "tags"
  ],
  "med-dicom-mwl-ris-order-align": [
    "case_id",
    "worklist",
    "orders"
  ],
  "med-dicom-rdsr-dose-drl-threshold": [
    "case_id",
    "ctdivol",
    "dlp",
    "dap",
    "drl_ctdivol",
    "drl_dlp",
    "drl_dap"
  ],
  "med-dicom-sup142-deid-tag-audit": [
    "case_id",
    "patient_name",
    "patient_id",
    "birth_date",
    "institution",
    "address",
    "burned_in",
    "private_tags"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-ccda-schematron-error-triage": [
    "errors"
  ],
  "med-ccda-social-history-smoking-ext": [
    "birth_sex",
    "birth_sex_oid",
    "smoking_loinc",
    "smoking_snomed"
  ],
  "med-ccda-to-fhir-uscore-parity": [
    "ccda",
    "fhir"
  ],
  "med-cdc-cdcrec-race-ethnicity-norm": [
    "entries"
  ],
  "med-cdisc-adam-adsl-trace-audit": [
    "adsl",
    "lb",
    "sdtm"
  ],
  "med-clia-10char-cert-type-check": [
    "cert_type",
    "clia_id"
  ],
  "med-clinical-dw-etl-row-checksum": [
    "drift_bp",
    "fk_orphans",
    "src_hash",
    "src_rows",
    "tgt_hash",
    "tgt_rows"
  ],
  "med-clinical-image-exif-strip-audit": [
    "fmt",
    "gps_tags",
    "serial_tags",
    "source_id",
    "ts_tags",
    "xmp_tags"
  ],
  "med-clinical-nlp-phi-offset-span-qa": [
    "note_text",
    "spans"
  ],
  "med-clinicaltrials-gov-prs-xml-lint": [
    "completion",
    "eligibility",
    "enrollment",
    "nct_id",
    "outcome_measure",
    "primary_completion",
    "study_type"
  ],
  "med-consort-strobe-flow-conserve": [
    "splits"
  ],
  "med-cpic-pgx-diplotype-activity": [
    "diplotype",
    "gene"
  ],
  "med-cql-library-elm-dependency-lint": [
    "fhir",
    "includes",
    "lib",
    "manifest",
    "vs"
  ],
  "med-crf-visit-window-missingness": [
    "crfs",
    "rand",
    "visits"
  ],
  "med-crispr-grna-pam-bed-offtarget": [
    "chrom",
    "end",
    "exons",
    "pam",
    "seq",
    "start"
  ],
  "med-dicom-dicomdir-offset-lint": [
    "case_id",
    "files",
    "records"
  ],
  "med-dicom-modality-tag-whitelist": [
    "case_id",
    "tags"
  ],
  "med-dicom-mwl-ris-order-align": [
    "case_id",
    "orders",
    "worklist"
  ],
  "med-dicom-rdsr-dose-drl-threshold": [
    "case_id",
    "ctdivol",
    "dap",
    "dlp",
    "drl_ctdivol",
    "drl_dap",
    "drl_dlp"
  ],
  "med-dicom-sup142-deid-tag-audit": [
    "address",
    "birth_date",
    "burned_in",
    "case_id",
    "institution",
    "patient_id",
    "patient_name",
    "private_tags"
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
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_schematron(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "errors" not in d or d.get("errors") is None:
            return u.need(tid, ["errors"])
        errs = d.get("errors")
        if not isinstance(errs, list):
            return u.inv(tid, "errors_not_list")
        groups = {}
        for it in errs:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_error_item")
            ro = it.get("ro")
            sev = it.get("sev")
            xp = it.get("xp")
            tpl = it.get("tpl")
            if not all(isinstance(x, str) and x.strip() for x in (ro, sev, xp, tpl)):
                return u.inv(tid, "bad_error_field")
            if sev not in ("ERROR", "WARNING"):
                return u.inv(tid, "bad_severity")
            key = (sev, ro, xp, tpl)
            groups[key] = groups.get(key, 0) + 1
        ordered = sorted(groups.items(), key=lambda kv: (0 if kv[0][0] == "ERROR" else 1, kv[0][1], kv[0][2], kv[0][3]))
        out = [{"sev": k[0], "ro": k[1], "xp": k[2], "tpl": k[3], "count": c} for k, c in ordered]
        return {"task_id": tid, "status": "valid", "group_count": len(out), "groups": out, "total": len(errs)}

    def fn_render_smoking(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("smoking_loinc", "smoking_snomed", "birth_sex", "birth_sex_oid")
        missing = sorted([k for k in req if k not in d or d.get(k) is None])
        if missing:
            return u.need(tid, missing)
        vals = {}
        for k in req:
            v = d.get(k)
            if not isinstance(v, str) or not v.strip():
                return u.inv(tid, "bad_field")
            vals[k] = v
        snomed = {"449868002", "428041000124106", "8517006", "266919005", "77176002", "266927001", "428071000124103", "428061000124105"}
        issues = []
        if vals["smoking_loinc"] != "72166-2":
            issues.append("loinc_mismatch")
        if vals["smoking_snomed"] not in snomed:
            issues.append("snomed_mismatch")
        if vals["birth_sex"] not in ("M", "F", "UNK"):
            issues.append("birth_sex_mismatch")
        if vals["birth_sex_oid"] != "2.16.840.1.113883.6.96":
            issues.append("oid_mismatch")
        issues = sorted(issues)
        return {"task_id": tid, "status": "valid", "compliant": len(issues) == 0, "issues": issues}

    def fn_render_parity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted([k for k in ("ccda", "fhir") if k not in d or d.get(k) is None])
        if miss:
            return u.need(tid, miss)
        secs = ("Allergies", "Medications", "Problems", "Immunizations", "Observations")
        maps = {}
        for k in ("ccda", "fhir"):
            arr = d.get(k)
            if not isinstance(arr, list):
                return u.inv(tid, "bad_field")
            sm = {}
            for item in arr:
                if not isinstance(item, str) or ":" not in item:
                    return u.inv(tid, "bad_code")
                parts = item.split(":")
                if len(parts) != 2 or parts[0] not in secs or not parts[1].strip():
                    return u.inv(tid, "bad_code")
                sm.setdefault(parts[0], []).append(parts[1])
            for s in sm:
                sm[s].sort()
            maps[k] = sm
        counts = {}
        mism = []
        for s in secs:
            a = maps["ccda"].get(s, [])
            b = maps["fhir"].get(s, [])
            counts[s] = {"ccda": len(a), "fhir": len(b)}
            if a != b:
                mism.append(s)
        return {"task_id": tid, "status": "valid", "parity": len(mism) == 0, "counts": counts, "mismatches": sorted(mism)}

    def fn_render_race(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "entries" not in d or d.get("entries") is None:
            return u.need(tid, ["entries"])
        raw = d.get("entries")
        if not isinstance(raw, list):
            return u.inv(tid, "entries_not_list")
        table = {
            "white": ("2106-3", "White"),
            "black or african american": ("2054-5", "Black or African American"),
            "black": ("2054-5", "Black or African American"),
            "african american": ("2054-5", "Black or African American"),
            "asian": ("2028-9", "Asian"),
            "american indian or alaska native": ("1002-5", "American Indian or Alaska Native"),
            "native hawaiian or other pacific islander": ("2076-8", "Native Hawaiian or Other Pacific Islander"),
            "hispanic or latino": ("2135-2", "Hispanic or Latino"),
            "hispanic": ("2135-2", "Hispanic or Latino"),
            "latino": ("2135-2", "Hispanic or Latino"),
            "not hispanic or latino": ("2186-5", "Not Hispanic or Latino"),
            "not hispanic": ("2186-5", "Not Hispanic or Latino"),
        }
        norm = []
        roll = set()
        for item in raw:
            if not isinstance(item, str):
                return u.inv(tid, "bad_entry")
            key = " ".join(item.strip().lower().split())
            if key not in table:
                return u.inv(tid, "unknown_ethnicity")
            code, omb = table[key]
            norm.append({"input": item, "code": code, "omb": omb})
            roll.add(omb)
        return {"task_id": tid, "status": "valid", "count": len(norm), "multiple": len(norm) > 1, "rollup": sorted(roll), "normalized": norm}

    def fn_render_adam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = sorted([k for k in ("adsl", "lb", "sdtm") if k not in d or d.get(k) is None])
        if miss:
            return u.need(tid, miss)
        adsl = d.get("adsl")
        lb = d.get("lb")
        sdtm = d.get("sdtm")
        if not isinstance(adsl, list) or not isinstance(lb, list) or not isinstance(sdtm, list):
            return u.inv(tid, "bad_field")
        if not adsl or not lb or not sdtm:
            return u.inv(tid, "empty_dataset")
        subjects = set()
        for row in adsl:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_row")
            vals = (row.get("s"), row.get("ts"), row.get("te"), row.get("sa"), row.get("it"))
            if not all(isinstance(x, str) and x.strip() for x in vals):
                return u.inv(tid, "bad_row")
            ts = u.parse_date(vals[1])
            te = u.parse_date(vals[2])
            if ts is None or te is None or ts > te:
                return u.inv(tid, "audit_failed")
            if vals[3] not in ("Y", "N") or vals[4] not in ("Y", "N"):
                return u.inv(tid, "audit_failed")
            if vals[4] == "Y" and vals[3] != "Y":
                return u.inv(tid, "audit_failed")
            subjects.add(vals[0])
        pairs = set()
        for row in sdtm:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_row")
            dom = row.get("d")
            seq = row.get("q")
            if not isinstance(dom, str) or not dom.strip() or not isinstance(seq, int) or isinstance(seq, bool) or seq < 1 or seq > 999999:
                return u.inv(tid, "bad_row")
            pairs.add((dom, seq))
        abl = {}
        for row in lb:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_row")
            s = row.get("s")
            p = row.get("p")
            a = row.get("a")
            dom = row.get("d")
            seq = row.get("q")
            if not isinstance(s, str) or not s.strip() or not isinstance(p, str) or not p.strip() or not isinstance(dom, str) or not dom.strip():
                return u.inv(tid, "bad_row")
            if not isinstance(a, str) or a not in ("Y", "N") or not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
                return u.inv(tid, "bad_row")
            if (dom, seq) not in pairs:
                return u.inv(tid, "audit_failed")
            key = (s, p)
            abl[key] = abl.get(key, 0) + (1 if a == "Y" else 0)
        if any(v != 1 for v in abl.values()):
            return u.inv(tid, "audit_failed")
        return {"task_id": tid, "status": "valid", "subjects": len(subjects), "adsl_rows": len(adsl), "lb_rows": len(lb), "sdtm_rows": len(sdtm)}

    RENDER_FNS = {
        "med-ccda-schematron-error-triage": fn_render_schematron,
        "med-ccda-social-history-smoking-ext": fn_render_smoking,
        "med-ccda-to-fhir-uscore-parity": fn_render_parity,
        "med-cdc-cdcrec-race-ethnicity-norm": fn_render_race,
        "med-cdisc-adam-adsl-trace-audit": fn_render_adam,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_clia(tid, d, u):
        clia = d.get("clia_id")
        cert = d.get("cert_type")
        if type(clia) is not str or len(clia) != 10:
            return u.inv(tid, "bad_clia")
        body = clia[0:2] + clia[3:]
        if clia[2] != "D" or any(not ("0" <= c <= "9") for c in body):
            return u.inv(tid, "bad_clia")
        st = int(clia[0:2])
        if st < 1 or st > 53:
            return u.inv(tid, "bad_clia")
        kinds = ("Waived", "PPMP", "Compliance", "Accreditation")
        if type(cert) is not str or cert not in kinds:
            return u.inv(tid, "bad_cert")
        total = sum(ord(c) - 48 for c in body)
        if kinds[total % 4] != cert:
            return u.inv(tid, "cert_mis")
        return {"task_id": tid, "status": "valid", "clia_id": clia, "state_code": clia[0:2], "cert_type": cert}

    def fn_render_dw(tid, d, u):
        src = u.int_in(d.get("src_rows"), 0, 1000000000)
        tgt = u.int_in(d.get("tgt_rows"), 0, 1000000000)
        sh = d.get("src_hash")
        th = d.get("tgt_hash")
        fk = u.int_in(d.get("fk_orphans"), 0, 1000000000)
        dr = u.int_in(d.get("drift_bp"), 0, 10000)
        if src is None or tgt is None or fk is None or dr is None:
            return u.inv(tid, "bad_int")
        if type(sh) is not str or len(sh) != 8 or any(c not in "0123456789abcdef" for c in sh):
            return u.inv(tid, "bad_hash")
        if type(th) is not str or len(th) != 8 or any(c not in "0123456789abcdef" for c in th):
            return u.inv(tid, "bad_hash")
        if src != tgt:
            return u.inv(tid, "rows_diff")
        if sh != th:
            return u.inv(tid, "hash_diff")
        if fk != 0:
            return u.inv(tid, "fk_bad")
        if dr > 50:
            return u.inv(tid, "drift_bad")
        return {"task_id": tid, "status": "valid", "rows": src, "hash": sh, "drift_bp": dr}

    def fn_render_img(tid, d, u):
        fmt = d.get("fmt")
        if type(fmt) is not str or fmt not in ("JPEG", "TIFF"):
            return u.inv(tid, "bad_fmt")
        counts = []
        for k in ("gps_tags", "serial_tags", "ts_tags", "xmp_tags"):
            v = u.int_in(d.get(k), 0, 1000)
            if v is None:
                return u.inv(tid, "bad_tag")
            counts.append(v)
        if sum(counts) != 0:
            return u.inv(tid, "meta_left")
        return {"task_id": tid, "status": "valid", "format": fmt, "clean": True}

    def fn_render_span(tid, d, u):
        text = d.get("note_text")
        if type(text) is not str or not text or len(text) > 500:
            return u.inv(tid, "bad_note")
        spans = d.get("spans")
        if type(spans) is not list or not spans or len(spans) > 20:
            return u.inv(tid, "bad_spans")
        kinds = ("NAME", "DATE", "MRN", "SSN", "PHONE", "ZIP", "EMAIL")
        pairs = []
        covered = 0
        for item in spans:
            if type(item) is not str or len(item) > 32:
                return u.inv(tid, "bad_span")
            parts = item.split(":")
            if len(parts) != 3:
                return u.inv(tid, "bad_span")
            a, b, t = parts
            if not a or not b or len(a) > 6 or len(b) > 6:
                return u.inv(tid, "bad_span")
            if any(c < "0" or c > "9" for c in a) or any(c < "0" or c > "9" for c in b):
                return u.inv(tid, "bad_span")
            if t not in kinds:
                return u.inv(tid, "bad_span")
            s, e = int(a), int(b)
            if s < 0 or s >= e or e > len(text):
                return u.inv(tid, "span_range")
            sl = text[s:e]
            if t == "NAME":
                ok = sl == sl.strip() and any(("A" <= c <= "Z") or ("a" <= c <= "z") for c in sl) and all(("A" <= c <= "Z") or ("a" <= c <= "z") or c in " -'." for c in sl)
            elif t == "DATE":
                ok = u.parse_date(sl) is not None
            elif t == "MRN":
                ok = 6 <= len(sl) <= 10 and all("0" <= c <= "9" for c in sl)
            elif t == "SSN":
                ok = len(sl) == 11 and sl[3] == "-" and sl[6] == "-" and all("0" <= c <= "9" for c in sl[0:3] + sl[4:6] + sl[7:])
            elif t == "PHONE":
                ok = len(sl) == 12 and sl[3] == "-" and sl[7] == "-" and all("0" <= c <= "9" for c in sl[0:3] + sl[4:7] + sl[8:])
            elif t == "ZIP":
                ok = len(sl) == 5 and all("0" <= c <= "9" for c in sl)
            else:
                ok = sl.count("@") == 1 and " " not in sl and "." in sl.split("@")[1].strip(".")
            if not ok:
                return u.inv(tid, "type_mis")
            pairs.append((s, e))
            covered += e - s
        ordered = sorted(pairs)
        for i in range(1, len(ordered)):
            if ordered[i - 1][1] > ordered[i][0]:
                return u.inv(tid, "overlap")
        return {"task_id": tid, "status": "valid", "spans": len(pairs), "covered": covered}

    def fn_render_ctgov(tid, d, u):
        nct = d.get("nct_id")
        if type(nct) is not str or len(nct) != 11 or nct[0:3] != "NCT" or any(not ("0" <= c <= "9") for c in nct[3:]):
            return u.inv(tid, "bad_nct")
        stype = d.get("study_type")
        if type(stype) is not str or stype not in ("Interventional", "Observational", "Expanded Access"):
            return u.inv(tid, "bad_stype")
        enr = u.int_in(d.get("enrollment"), 0, 1000000000)
        if enr is None:
            return u.inv(tid, "bad_enroll")
        pcs = d.get("primary_completion")
        cs = d.get("completion")
        pcd = u.parse_date(pcs)
        cd = u.parse_date(cs)
        if pcd is None or cd is None:
            return u.inv(tid, "bad_date")
        elig = u.str_id(d.get("eligibility"), 120)
        out = u.str_id(d.get("outcome_measure"), 160)
        if elig is None or out is None:
            return u.inv(tid, "empty_field")
        if pcd > cd:
            return u.inv(tid, "date_order")
        return {"task_id": tid, "status": "valid", "nct_id": nct, "study_type": stype, "enrollment": enr, "primary_completion": pcs, "completion": cs}

    RENDER_FNS = {
        "med-clia-10char-cert-type-check": fn_render_clia,
        "med-clinical-dw-etl-row-checksum": fn_render_dw,
        "med-clinical-image-exif-strip-audit": fn_render_img,
        "med-clinical-nlp-phi-offset-span-qa": fn_render_span,
        "med-clinicaltrials-gov-prs-xml-lint": fn_render_ctgov,
    }
    return RENDER_FNS


def _init_b2():
    import datetime

    def fn_render_consort(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("splits",) if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        splits = d.get("splits")
        if not isinstance(splits, list) or len(splits) < 1 or len(splits) > 50:
            return u.inv(tid, "bad_input")
        seen = set()
        grand = 0
        for item in splits:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            sid = u.str_id(item.get("id"), cap=80)
            if sid is None or sid in seen:
                return u.inv(tid, "bad_input")
            seen.add(sid)
            total = u.int_in(item.get("total"), 0, 1000000000)
            if total is None:
                return u.inv(tid, "bad_input")
            parts = item.get("parts")
            if not isinstance(parts, list) or len(parts) < 1 or len(parts) > 50:
                return u.inv(tid, "bad_input")
            acc = 0
            for p in parts:
                pv = u.int_in(p, 0, 1000000000)
                if pv is None:
                    return u.inv(tid, "bad_input")
                acc += pv
            if acc != total:
                return u.inv(tid, "bad_input")
            grand += total
        return {"task_id": tid, "status": "valid", "split_count": len(splits), "grand_total": grand}

    def fn_render_cpic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("gene", "diplotype") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        gene = u.str_id(d.get("gene"), cap=20)
        tables = {
            "CYP2C19": {"*1": 2, "*2": 0, "*3": 0, "*17": 3},
            "CYP2D6": {"*1": 2, "*2": 2, "*3": 0, "*4": 0, "*5": 0, "*10": 1, "*17": 1, "*41": 1},
            "SLCO1B1": {"*1": 2, "*5": 0, "*15": 0, "*17": 0, "*14": 1},
        }
        if gene is None or gene not in tables:
            return u.inv(tid, "bad_input")
        dip = d.get("diplotype")
        if not isinstance(dip, str) or len(dip) > 40:
            return u.inv(tid, "bad_input")
        parts = dip.split("/")
        if len(parts) != 2:
            return u.inv(tid, "bad_input")
        a, b = parts[0], parts[1]
        for al in (a, b):
            if len(al) < 2 or len(al) > 10 or al[0] != "*":
                return u.inv(tid, "bad_input")
            for ch in al[1:]:
                if ch not in "0123456789":
                    return u.inv(tid, "bad_input")
        tbl = tables[gene]
        if a not in tbl or b not in tbl:
            return u.inv(tid, "bad_input")
        score = tbl[a] + tbl[b]
        if gene == "CYP2C19":
            if score <= 0:
                pheno = "Poor metabolizer"
            elif score <= 2:
                pheno = "Intermediate metabolizer"
            elif score <= 4:
                pheno = "Normal metabolizer"
            elif score == 5:
                pheno = "Rapid metabolizer"
            else:
                pheno = "Ultrarapid metabolizer"
        elif gene == "CYP2D6":
            if score <= 0:
                pheno = "Poor metabolizer"
            elif score <= 2:
                pheno = "Intermediate metabolizer"
            elif score <= 4:
                pheno = "Normal metabolizer"
            else:
                pheno = "Ultrarapid metabolizer"
        else:
            if score <= 0:
                pheno = "Poor function"
            elif score <= 2:
                pheno = "Intermediate function"
            else:
                pheno = "Normal function"
        canon = sorted([a, b])
        return {"task_id": tid, "status": "valid", "gene": gene, "diplotype": canon[0] + "/" + canon[1],
                "activity_score_num": score, "activity_score_den": 2, "phenotype": pheno}

    def fn_render_cql(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("lib", "fhir", "vs", "manifest") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        lib = u.str_id(d.get("lib"), cap=80)
        if lib is None:
            return u.inv(tid, "bad_input")
        fhir = d.get("fhir")
        if not isinstance(fhir, str) or len(fhir) < 1 or len(fhir) > 20 or ".." in fhir or fhir[0] == "." or fhir[-1] == ".":
            return u.inv(tid, "bad_input")
        for ch in fhir:
            if ch not in "0123456789.":
                return u.inv(tid, "bad_input")
        vs = d.get("vs")
        if not isinstance(vs, list) or len(vs) > 100:
            return u.inv(tid, "bad_input")
        refs = set()
        for x in vs:
            if not isinstance(x, str):
                return u.inv(tid, "bad_input")
            xid = u.str_id(x, cap=120)
            if xid is None:
                return u.inv(tid, "bad_input")
            refs.add(xid)
        manifest = d.get("manifest")
        if not isinstance(manifest, list) or len(manifest) > 200:
            return u.inv(tid, "bad_input")
        manset = set()
        for x in manifest:
            if not isinstance(x, str):
                return u.inv(tid, "bad_input")
            xid = u.str_id(x, cap=120)
            if xid is None:
                return u.inv(tid, "bad_input")
            manset.add(xid)
        includes = d.get("includes", None)
        inc_count = 0
        if includes is not None:
            if not isinstance(includes, list) or len(includes) > 50:
                return u.inv(tid, "bad_input")
            seen_alias = set()
            for it in includes:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                if u.str_id(it.get("path"), cap=80) is None:
                    return u.inv(tid, "bad_input")
                alias = u.str_id(it.get("alias"), cap=80)
                if alias is None or alias in seen_alias:
                    return u.inv(tid, "bad_input")
                seen_alias.add(alias)
            inc_count = len(includes)
        for r in refs:
            if r not in manset:
                return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "valueset_count": len(refs), "include_count": inc_count}

    def fn_render_crf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("rand", "visits", "crfs") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        rand = u.parse_date(d.get("rand"))
        if rand is None:
            return u.inv(tid, "bad_input")
        visits = d.get("visits")
        if not isinstance(visits, list) or len(visits) > 100:
            return u.inv(tid, "bad_input")
        sched = {}
        for v in visits:
            if not isinstance(v, dict):
                return u.inv(tid, "bad_input")
            vid = u.str_id(v.get("id"), cap=80)
            if vid is None or vid in sched:
                return u.inv(tid, "bad_input")
            day = u.int_in(v.get("day"), 0, 10000)
            if day is None:
                return u.inv(tid, "bad_input")
            win = u.int_in(v.get("win"), 0, 1000)
            if win is None:
                return u.inv(tid, "bad_input")
            sched[vid] = (day, win)
        crfs = d.get("crfs")
        if not isinstance(crfs, list) or len(crfs) > 200:
            return u.inv(tid, "bad_input")
        agg = {}
        ow = 0
        rv = 0
        for rec in crfs:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_input")
            site = u.str_id(rec.get("site"), cap=80)
            vid = u.str_id(rec.get("id"), cap=80)
            dt = u.parse_date(rec.get("date"))
            miss = u.int_in(rec.get("miss"), -1000000, 1000000)
            tot = u.int_in(rec.get("tot"), -1000000, 1000000)
            if site is None or vid is None or dt is None or miss is None or tot is None:
                return u.inv(tid, "bad_input")
            if vid in sched:
                day, win = sched[vid]
                diff = dt.toordinal() - (rand.toordinal() + day)
                if diff < -win or diff > win:
                    ow += 1
            else:
                rv += 1
            if tot > 0 and 0 <= miss <= tot:
                if site in agg:
                    m0, t0 = agg[site]
                    agg[site] = (m0 + miss, t0 + tot)
                else:
                    agg[site] = (miss, tot)
            else:
                rv += 1
        sites = []
        for s in sorted(agg):
            m, t = agg[s]
            sites.append({"site": s, "pct": u.div_he(m * 100, t)})
        return {"task_id": tid, "status": "valid", "out_of_window": ow, "range_violations": rv,
                "site_missing_pct": sites}

    def fn_render_crispr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("seq", "pam", "chrom", "start", "end", "exons") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        seq_raw = d.get("seq")
        if not isinstance(seq_raw, str):
            return u.inv(tid, "bad_input")
        seq = seq_raw.upper()
        if len(seq) != 20:
            return u.inv(tid, "bad_input")
        for ch in seq:
            if ch not in "ACGT":
                return u.inv(tid, "bad_input")
        pam_raw = d.get("pam")
        if not isinstance(pam_raw, str):
            return u.inv(tid, "bad_input")
        pam = pam_raw.upper()
        if len(pam) not in (3, 4):
            return u.inv(tid, "bad_input")
        for ch in pam:
            if ch not in "ACGT":
                return u.inv(tid, "bad_input")
        if len(pam) == 3:
            if pam[1] != "G" or pam[2] != "G":
                return u.inv(tid, "bad_input")
        else:
            if pam[0] != "T" or pam[1] != "T" or pam[2] != "T" or pam[3] not in "ACG":
                return u.inv(tid, "bad_input")
        chrom = u.str_id(d.get("chrom"), cap=80)
        start = u.int_in(d.get("start"), 0, 1000000000)
        end = u.int_in(d.get("end"), 0, 1000000000)
        if chrom is None or start is None or end is None or start >= end:
            return u.inv(tid, "bad_input")
        exons = d.get("exons")
        if not isinstance(exons, list) or len(exons) > 500:
            return u.inv(tid, "bad_input")
        intervals = []
        for ex in exons:
            if not isinstance(ex, list) or len(ex) != 2:
                return u.inv(tid, "bad_input")
            s = u.int_in(ex[0], 0, 1000000000)
            e = u.int_in(ex[1], 0, 1000000000)
            if s is None or e is None or s >= e:
                return u.inv(tid, "bad_input")
            intervals.append((s, e))
        intervals.sort()
        merged = []
        for s, e in intervals:
            if merged and s <= merged[-1][1]:
                if e > merged[-1][1]:
                    merged[-1] = (merged[-1][0], e)
            else:
                merged.append((s, e))
        overlap = 0
        for s, e in merged:
            lo = s if s > start else start
            hi = e if e < end else end
            if hi > lo:
                overlap += hi - lo
        gc = seq.count("G") + seq.count("C")
        return {"task_id": tid, "status": "valid", "gc_pct": gc * 5, "has_tttt": "TTTT" in seq,
                "exon_overlap_bp": overlap, "pam_len": len(pam)}

    RENDER_FNS = {
        "med-consort-strobe-flow-conserve": fn_render_consort,
        "med-cpic-pgx-diplotype-activity": fn_render_cpic,
        "med-cql-library-elm-dependency-lint": fn_render_cql,
        "med-crf-visit-window-missingness": fn_render_crf,
        "med-crispr-grna-pam-bed-offtarget": fn_render_crispr,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_dicomdir(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("case_id", "records", "files")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        cid = d.get("case_id")
        if not isinstance(cid, str) or u.str_id(cid, 80) is None:
            return u.inv(tid, "invalid_input")
        recs = d.get("records")
        files = d.get("files")
        if not isinstance(recs, list) or not isinstance(files, list):
            return u.inv(tid, "invalid_input")
        if len(recs) > 200 or len(files) > 200:
            return u.inv(tid, "invalid_input")
        rmap = {}
        offs = {}
        for r in recs:
            if not isinstance(r, dict):
                return u.inv(tid, "invalid_input")
            p, uid, off = r.get("path"), r.get("uid"), r.get("offset")
            if not isinstance(p, str) or u.str_id(p, 120) is None:
                return u.inv(tid, "invalid_input")
            if not isinstance(uid, str) or u.str_id(uid, 120) is None:
                return u.inv(tid, "invalid_input")
            if not isinstance(off, int) or isinstance(off, bool) or u.int_in(off, 0, 1000000000) is None:
                return u.inv(tid, "invalid_input")
            if p in rmap or off in offs:
                return u.inv(tid, "invalid_input")
            rmap[p] = uid
            offs[off] = 1
        fmap = {}
        for f in files:
            if not isinstance(f, dict):
                return u.inv(tid, "invalid_input")
            p, uid = f.get("path"), f.get("uid")
            if not isinstance(p, str) or u.str_id(p, 120) is None:
                return u.inv(tid, "invalid_input")
            if not isinstance(uid, str) or u.str_id(uid, 120) is None:
                return u.inv(tid, "invalid_input")
            if p in fmap:
                return u.inv(tid, "invalid_input")
            fmap[p] = uid
        orphans = 0
        mismatches = 0
        missing_refs = 0
        for p in fmap:
            if p not in rmap:
                orphans += 1
            elif fmap[p] != rmap[p]:
                mismatches += 1
        for p in rmap:
            if p not in fmap:
                missing_refs += 1
        bij = (orphans == 0 and mismatches == 0 and missing_refs == 0 and len(rmap) == len(fmap))
        return {"task_id": tid, "status": "valid", "records": len(rmap), "files": len(fmap), "orphans": orphans, "missing_refs": missing_refs, "mismatches": mismatches, "offset_ok": True, "bijection": bij}

    def fn_render_allowlist(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("case_id", "tags") if k not in d]
        if miss:
            return u.need(tid, miss)
        cid = d.get("case_id")
        if not isinstance(cid, str) or u.str_id(cid, 80) is None:
            return u.inv(tid, "invalid_input")
        tags = d.get("tags")
        if not isinstance(tags, dict) or len(tags) > 500:
            return u.inv(tid, "invalid_input")
        allowed = {"StudyDate", "PatientAge", "PatientSex", "Modality", "BodyPartExamined", "StudyDescription", "SeriesDescription", "Manufacturer", "ManufacturerModelName", "SOPClassUID", "SOPInstanceUID", "StudyInstanceUID", "SeriesInstanceUID", "SliceThickness", "PixelSpacing", "Rows", "Columns", "BitsAllocated", "BitsStored", "HighBit", "PixelRepresentation", "PhotometricInterpretation", "RescaleSlope", "RescaleIntercept", "WindowCenter", "WindowWidth", "KVP", "ExposureTime", "XRayTubeCurrent", "ConvolutionKernel", "SpacingBetweenSlices", "InstanceNumber", "SeriesNumber", "StudyID"}
        kept = 0
        stripped = 0
        year = 0
        capped = False
        for k, v in tags.items():
            if not isinstance(k, str) or not isinstance(v, str) or len(k) == 0 or len(k) > 64 or len(v) > 256:
                return u.inv(tid, "invalid_input")
            if k not in allowed:
                stripped += 1
                continue
            kept += 1
            if k == "StudyDate":
                if len(v) != 8 or not all("0" <= ch <= "9" for ch in v):
                    return u.inv(tid, "invalid_input")
                if u.parse_date(v[0:4] + "-" + v[4:6] + "-" + v[6:8]) is None:
                    return u.inv(tid, "invalid_input")
                year = int(v[0:4])
            elif k == "PatientAge":
                if len(v) != 4 or not all("0" <= ch <= "9" for ch in v[:3]) or v[3] not in ("D", "W", "M", "Y"):
                    return u.inv(tid, "invalid_input")
                n = int(v[:3])
                if v[3] == "Y" and n >= 90:
                    capped = True
                elif v[3] == "M" and n >= 1080:
                    capped = True
                elif v[3] == "W" and n >= 4680:
                    capped = True
                elif v[3] == "D" and n >= 32850:
                    capped = True
        return {"task_id": tid, "status": "valid", "kept": kept, "stripped": stripped, "study_year": year, "age_capped": capped, "compliant": True}

    def fn_render_mwl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("case_id", "worklist", "orders") if k not in d]
        if miss:
            return u.need(tid, miss)
        cid = d.get("case_id")
        if not isinstance(cid, str) or u.str_id(cid, 80) is None:
            return u.inv(tid, "invalid_input")
        wl = d.get("worklist")
        orders = d.get("orders")
        if not isinstance(wl, list) or not isinstance(orders, list):
            return u.inv(tid, "invalid_input")
        if len(wl) > 200 or len(orders) > 200:
            return u.inv(tid, "invalid_input")
        flds = ("sps_id", "accession", "rpid", "modality")
        wmap = {}
        omap = {}
        for lst, mp in ((wl, wmap), (orders, omap)):
            for item in lst:
                if not isinstance(item, dict):
                    return u.inv(tid, "invalid_input")
                vals = []
                for f in flds:
                    if f not in item:
                        return u.inv(tid, "invalid_input")
                    v = item.get(f)
                    if not isinstance(v, str) or u.str_id(v, 80) is None:
                        return u.inv(tid, "invalid_input")
                    vals.append(v)
                if vals[0] in mp:
                    return u.inv(tid, "invalid_input")
                mp[vals[0]] = vals
        ow = 0
        oo = 0
        mm = 0
        for sid, vals in wmap.items():
            if sid not in omap:
                ow += 1
            elif omap[sid][1] != vals[1] or omap[sid][2] != vals[2] or omap[sid][3] != vals[3]:
                mm += 1
        for sid in omap:
            if sid not in wmap:
                oo += 1
        return {"task_id": tid, "status": "valid", "worklist": len(wmap), "orders": len(omap), "orphaned_worklist": ow, "orphaned_orders": oo, "mismatched": mm, "aligned": (ow == 0 and oo == 0 and mm == 0 and len(wmap) == len(omap))}

    def fn_render_rdsr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        keys = ("case_id", "ctdivol", "dlp", "dap", "drl_ctdivol", "drl_dlp", "drl_dap")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
        cid = d.get("case_id")
        if not isinstance(cid, str) or u.str_id(cid, 80) is None:
            return u.inv(tid, "invalid_input")
        bounds = {"ctdivol": (0, 1000000), "dlp": (0, 10000000), "dap": (0, 10000000), "drl_ctdivol": (1, 1000000), "drl_dlp": (1, 10000000), "drl_dap": (1, 10000000)}
        vals = {}
        for k in ("ctdivol", "dlp", "dap", "drl_ctdivol", "drl_dlp", "drl_dap"):
            v = d.get(k)
            if not isinstance(v, int) or isinstance(v, bool):
                return u.inv(tid, "invalid_input")
            vv = u.int_in(v, bounds[k][0], bounds[k][1])
            if vv is None:
                return u.inv(tid, "invalid_input")
            vals[k] = vv
        ec = vals["ctdivol"] > vals["drl_ctdivol"]
        el = vals["dlp"] > vals["drl_dlp"]
        ed = vals["dap"] > vals["drl_dap"]
        return {"task_id": tid, "status": "valid", "ctdivol": vals["ctdivol"], "dlp": vals["dlp"], "dap": vals["dap"], "exceed_ctdivol": ec, "exceed_dlp": el, "exceed_dap": ed, "flagged": (ec or el or ed)}

    def fn_render_deid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        keys = ("case_id", "patient_name", "patient_id", "birth_date", "institution", "address", "burned_in", "private_tags")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
        cid = d.get("case_id")
        if not isinstance(cid, str) or u.str_id(cid, 80) is None:
            return u.inv(tid, "invalid_input")
        for k in ("patient_name", "patient_id", "birth_date", "institution", "address", "burned_in"):
            v = d.get(k)
            if not isinstance(v, str) or len(v) > 80:
                return u.inv(tid, "invalid_input")
        ptags = d.get("private_tags")
        if not isinstance(ptags, list) or len(ptags) > 200:
            return u.inv(tid, "invalid_input")
        unsafe = 0
        for item in ptags:
            if not isinstance(item, dict):
                return u.inv(tid, "invalid_input")
            g = item.get("group")
            s = item.get("safe")
            if not isinstance(g, int) or isinstance(g, bool) or u.int_in(g, 0, 65535) is None:
                return u.inv(tid, "invalid_input")
            if g < 9 or g % 2 == 0:
                return u.inv(tid, "invalid_input")
            if not isinstance(s, bool):
                return u.inv(tid, "invalid_input")
            if not s:
                unsafe += 1
        phi = 0
        for k in ("patient_name", "patient_id", "birth_date", "institution", "address"):
            if d.get(k) != "":
                phi += 1
        bok = d.get("burned_in") != "YES"
        return {"task_id": tid, "status": "valid", "phi_violations": phi, "burned_in_ok": bok, "unsafe_private": unsafe, "compliant": (phi == 0 and bok and unsafe == 0)}

    RENDER_FNS = {
        "med-dicom-dicomdir-offset-lint": fn_render_dicomdir,
        "med-dicom-modality-tag-whitelist": fn_render_allowlist,
        "med-dicom-mwl-ris-order-align": fn_render_mwl,
        "med-dicom-rdsr-dose-drl-threshold": fn_render_rdsr,
        "med-dicom-sup142-deid-tag-audit": fn_render_deid,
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
