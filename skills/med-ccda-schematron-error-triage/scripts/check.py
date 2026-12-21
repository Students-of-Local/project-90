#!/usr/bin/env python3
"""Clean-room independent verifier for med-ccda-schematron-error-triage."""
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
    def fn_check_schematron(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if d.get("errors") is None:
            return u.need(tid, ["errors"])
        items = d.get("errors")
        if type(items) is not list:
            return u.inv(tid, "errors_not_list")
        tally = {}
        for row in items:
            if type(row) is not dict:
                return u.inv(tid, "bad_error_item")
            vals = (row.get("ro"), row.get("sev"), row.get("xp"), row.get("tpl"))
            if any(type(x) is not str or not x.strip() for x in vals):
                return u.inv(tid, "bad_error_field")
            if vals[1] != "ERROR" and vals[1] != "WARNING":
                return u.inv(tid, "bad_severity")
            k = (vals[1], vals[0], vals[2], vals[3])
            tally[k] = tally.get(k, 0) + 1
        keys = sorted(tally, key=lambda t: (0 if t[0] == "ERROR" else 1, t[1], t[2], t[3]))
        groups = [{"sev": t[0], "ro": t[1], "xp": t[2], "tpl": t[3], "count": tally[t]} for t in keys]
        return {"task_id": tid, "status": "valid", "group_count": len(groups), "groups": groups, "total": len(items)}

    def fn_check_smoking(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        req = ("smoking_loinc", "smoking_snomed", "birth_sex", "birth_sex_oid")
        miss = sorted(k for k in req if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        for k in req:
            if type(d.get(k)) is not str or len(d.get(k).strip()) == 0:
                return u.inv(tid, "bad_field")
        snomed = {"449868002", "428041000124106", "8517006", "266919005", "77176002", "266927001", "428071000124103", "428061000124105"}
        bad = []
        if d.get("smoking_loinc") != "72166-2":
            bad.append("loinc_mismatch")
        if d.get("smoking_snomed") not in snomed:
            bad.append("snomed_mismatch")
        if d.get("birth_sex") not in {"M", "F", "UNK"}:
            bad.append("birth_sex_mismatch")
        if d.get("birth_sex_oid") != "2.16.840.1.113883.6.96":
            bad.append("oid_mismatch")
        bad.sort()
        return {"task_id": tid, "status": "valid", "compliant": len(bad) == 0, "issues": bad}

    def fn_check_parity(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("ccda", "fhir") if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        secs = ("Allergies", "Medications", "Problems", "Immunizations", "Observations")
        src = {}
        dst = {}
        for side, target in (("ccda", src), ("fhir", dst)):
            arr = d.get(side)
            if type(arr) is not list:
                return u.inv(tid, "bad_field")
            for entry in arr:
                if type(entry) is not str:
                    return u.inv(tid, "bad_code")
                bits = entry.split(":")
                if len(bits) != 2 or bits[0] not in secs or len(bits[1].strip()) == 0:
                    return u.inv(tid, "bad_code")
                target[bits[0]] = target.get(bits[0], []) + [bits[1]]
        mismatches = []
        counts = {}
        for s in secs:
            a = sorted(src.get(s, []))
            b = sorted(dst.get(s, []))
            counts[s] = {"ccda": len(a), "fhir": len(b)}
            if a != b:
                mismatches.append(s)
        mismatches.sort()
        return {"task_id": tid, "status": "valid", "parity": len(mismatches) == 0, "counts": counts, "mismatches": mismatches}

    def fn_check_race(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if d.get("entries") is None:
            return u.need(tid, ["entries"])
        raw = d.get("entries")
        if type(raw) is not list:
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
        normalized = []
        rollup = set()
        for entry in raw:
            if type(entry) is not str:
                return u.inv(tid, "bad_entry")
            k = " ".join(entry.strip().lower().split())
            if k not in table:
                return u.inv(tid, "unknown_ethnicity")
            code, omb = table[k]
            normalized.append({"input": entry, "code": code, "omb": omb})
            rollup.add(omb)
        return {"task_id": tid, "status": "valid", "count": len(normalized), "multiple": len(normalized) > 1, "rollup": sorted(rollup), "normalized": normalized}

    def fn_check_adam(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        miss = sorted(k for k in ("adsl", "lb", "sdtm") if d.get(k) is None)
        if miss:
            return u.need(tid, miss)
        if type(d.get("adsl")) is not list or type(d.get("lb")) is not list or type(d.get("sdtm")) is not list:
            return u.inv(tid, "bad_field")
        adsl = d.get("adsl")
        lb = d.get("lb")
        sdtm = d.get("sdtm")
        if len(adsl) == 0 or len(lb) == 0 or len(sdtm) == 0:
            return u.inv(tid, "empty_dataset")
        subj = set()
        for row in adsl:
            if type(row) is not dict:
                return u.inv(tid, "bad_row")
            vals = (row.get("s"), row.get("ts"), row.get("te"), row.get("sa"), row.get("it"))
            if any(type(x) is not str or len(x.strip()) == 0 for x in vals):
                return u.inv(tid, "bad_row")
            start = u.parse_date(vals[1])
            end = u.parse_date(vals[2])
            if start is None or end is None or start > end:
                return u.inv(tid, "audit_failed")
            if vals[3] not in ("Y", "N") or vals[4] not in ("Y", "N"):
                return u.inv(tid, "audit_failed")
            if vals[4] == "Y" and vals[3] == "N":
                return u.inv(tid, "audit_failed")
            subj.add(vals[0])
        back = set()
        for row in sdtm:
            if type(row) is not dict:
                return u.inv(tid, "bad_row")
            dom = row.get("d")
            seq = row.get("q")
            if type(dom) is not str or len(dom.strip()) == 0 or type(seq) is not int or seq < 1 or seq > 999999:
                return u.inv(tid, "bad_row")
            back.add((dom, seq))
        seen = {}
        for row in lb:
            if type(row) is not dict:
                return u.inv(tid, "bad_row")
            s, p, a, dom, seq = row.get("s"), row.get("p"), row.get("a"), row.get("d"), row.get("q")
            if type(s) is not str or len(s.strip()) == 0 or type(p) is not str or len(p.strip()) == 0 or type(dom) is not str or len(dom.strip()) == 0:
                return u.inv(tid, "bad_row")
            if type(a) is not str or a not in ("Y", "N") or type(seq) is not int or seq < 1:
                return u.inv(tid, "bad_row")
            if (dom, seq) not in back:
                return u.inv(tid, "audit_failed")
            seen[(s, p)] = seen.get((s, p), 0) + (1 if a == "Y" else 0)
        for k in seen:
            if seen[k] != 1:
                return u.inv(tid, "audit_failed")
        return {"task_id": tid, "status": "valid", "subjects": len(subj), "adsl_rows": len(adsl), "lb_rows": len(lb), "sdtm_rows": len(sdtm)}

    CHECK_FNS = {
        "med-ccda-schematron-error-triage": fn_check_schematron,
        "med-ccda-social-history-smoking-ext": fn_check_smoking,
        "med-ccda-to-fhir-uscore-parity": fn_check_parity,
        "med-cdc-cdcrec-race-ethnicity-norm": fn_check_race,
        "med-cdisc-adam-adsl-trace-audit": fn_check_adam,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_clia(tid, d, u):
        cid = d.get("clia_id")
        ctype = d.get("cert_type")
        if type(cid) is not str or len(cid) != 10:
            return u.inv(tid, "bad_clia")
        if cid[2] != "D":
            return u.inv(tid, "bad_clia")
        nums = cid[0:2] + cid[3:]
        for ch in nums:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_clia")
        scree = int(cid[0:2])
        if scree == 0 or scree > 53:
            return u.inv(tid, "bad_clia")
        allowed = ("Waived", "PPMP", "Compliance", "Accreditation")
        if type(ctype) is not str or ctype not in allowed:
            return u.inv(tid, "bad_cert")
        s = 0
        for ch in nums:
            s += ord(ch) - 48
        if allowed[s % 4] != ctype:
            return u.inv(tid, "cert_mis")
        return {"task_id": tid, "status": "valid", "clia_id": cid, "state_code": cid[:2], "cert_type": ctype}

    def fn_check_dw(tid, d, u):
        a = u.int_in(d.get("src_rows"), 0, 1000000000)
        b = u.int_in(d.get("tgt_rows"), 0, 1000000000)
        f = u.int_in(d.get("fk_orphans"), 0, 1000000000)
        r = u.int_in(d.get("drift_bp"), 0, 10000)
        if a is None or b is None or f is None or r is None:
            return u.inv(tid, "bad_int")
        h1 = d.get("src_hash")
        h2 = d.get("tgt_hash")
        for h in (h1, h2):
            if type(h) is not str or len(h) != 8:
                return u.inv(tid, "bad_hash")
            for ch in h:
                if not (("0" <= ch <= "9") or ("a" <= ch <= "f")):
                    return u.inv(tid, "bad_hash")
        if a != b:
            return u.inv(tid, "rows_diff")
        if h1 != h2:
            return u.inv(tid, "hash_diff")
        if f != 0:
            return u.inv(tid, "fk_bad")
        if r > 50:
            return u.inv(tid, "drift_bad")
        return {"task_id": tid, "status": "valid", "rows": a, "hash": h1, "drift_bp": r}

    def fn_check_img(tid, d, u):
        kind = d.get("fmt")
        if type(kind) is not str or kind not in ("JPEG", "TIFF"):
            return u.inv(tid, "bad_fmt")
        tot = 0
        for name in ("gps_tags", "serial_tags", "ts_tags", "xmp_tags"):
            n = u.int_in(d.get(name), 0, 1000)
            if n is None:
                return u.inv(tid, "bad_tag")
            tot += n
        if tot != 0:
            return u.inv(tid, "meta_left")
        return {"task_id": tid, "status": "valid", "format": kind, "clean": True}

    def fn_check_span(tid, d, u):
        note = d.get("note_text")
        if type(note) is not str or len(note) == 0 or len(note) > 500:
            return u.inv(tid, "bad_note")
        ann = d.get("spans")
        if type(ann) is not list or len(ann) == 0 or len(ann) > 20:
            return u.inv(tid, "bad_spans")
        labels = ("NAME", "DATE", "MRN", "SSN", "PHONE", "ZIP", "EMAIL")
        segs = []
        chars = 0
        for entry in ann:
            if type(entry) is not str or len(entry) > 32:
                return u.inv(tid, "bad_span")
            trio = entry.split(":")
            if len(trio) != 3:
                return u.inv(tid, "bad_span")
            sa, sb, lab = trio
            if not sa or not sb or len(sa) > 6 or len(sb) > 6:
                return u.inv(tid, "bad_span")
            for ch in sa + sb:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_span")
            if lab not in labels:
                return u.inv(tid, "bad_span")
            lo, hi = int(sa), int(sb)
            if lo < 0 or lo >= hi or hi > len(note):
                return u.inv(tid, "span_range")
            piece = note[lo:hi]
            if lab == "NAME":
                match = piece == piece.strip() and any(("A" <= c <= "Z") or ("a" <= c <= "z") for c in piece) and all(("A" <= c <= "Z") or ("a" <= c <= "z") or c in " -'." for c in piece)
            elif lab == "DATE":
                match = u.parse_date(piece) is not None
            elif lab == "MRN":
                match = 6 <= len(piece) <= 10 and all("0" <= c <= "9" for c in piece)
            elif lab == "SSN":
                match = len(piece) == 11 and piece[3] == "-" and piece[6] == "-" and all("0" <= c <= "9" for c in piece[0:3] + piece[4:6] + piece[7:])
            elif lab == "PHONE":
                match = len(piece) == 12 and piece[3] == "-" and piece[7] == "-" and all("0" <= c <= "9" for c in piece[0:3] + piece[4:7] + piece[8:])
            elif lab == "ZIP":
                match = len(piece) == 5 and all("0" <= c <= "9" for c in piece)
            else:
                match = piece.count("@") == 1 and " " not in piece and "." in piece.split("@")[1].strip(".")
            if not match:
                return u.inv(tid, "type_mis")
            segs.append((lo, hi))
            chars += hi - lo
        segs.sort()
        prev = -1
        for lo, hi in segs:
            if prev > lo:
                return u.inv(tid, "overlap")
            prev = hi
        return {"task_id": tid, "status": "valid", "spans": len(segs), "covered": chars}

    def fn_check_ctgov(tid, d, u):
        reg = d.get("nct_id")
        if type(reg) is not str or len(reg) != 11 or reg[0:3] != "NCT":
            return u.inv(tid, "bad_nct")
        for ch in reg[3:]:
            if ch < "0" or ch > "9":
                return u.inv(tid, "bad_nct")
        mode = d.get("study_type")
        if type(mode) is not str or mode not in ("Interventional", "Observational", "Expanded Access"):
            return u.inv(tid, "bad_stype")
        num = u.int_in(d.get("enrollment"), 0, 1000000000)
        if num is None:
            return u.inv(tid, "bad_enroll")
        first_s = d.get("primary_completion")
        last_s = d.get("completion")
        first_d = u.parse_date(first_s)
        last_d = u.parse_date(last_s)
        if first_d is None or last_d is None:
            return u.inv(tid, "bad_date")
        if u.str_id(d.get("eligibility"), 120) is None or u.str_id(d.get("outcome_measure"), 160) is None:
            return u.inv(tid, "empty_field")
        if first_d > last_d:
            return u.inv(tid, "date_order")
        return {"task_id": tid, "status": "valid", "nct_id": reg, "study_type": mode, "enrollment": num, "primary_completion": first_s, "completion": last_s}

    CHECK_FNS = {
        "med-clia-10char-cert-type-check": fn_check_clia,
        "med-clinical-dw-etl-row-checksum": fn_check_dw,
        "med-clinical-image-exif-strip-audit": fn_check_img,
        "med-clinical-nlp-phi-offset-span-qa": fn_check_span,
        "med-clinicaltrials-gov-prs-xml-lint": fn_check_ctgov,
    }
    return CHECK_FNS


def _init_b2():
    import datetime

    def fn_check_consort(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        sp_src = d.get("splits")
        if sp_src is None:
            return u.need(tid, ["splits"])
        if type(sp_src) is not list or not (1 <= len(sp_src) <= 50):
            return u.inv(tid, "bad_input")
        ids_seen: set[str] = set()
        totals: list[int] = []
        for rec in sp_src:
            if type(rec) is not dict:
                return u.inv(tid, "bad_input")
            sp_id = u.str_id(rec.get("id"), cap=80)
            tot_v = u.int_in(rec.get("total"), 0, 10**9)
            pts = rec.get("parts")
            if sp_id is None or sp_id in ids_seen or tot_v is None or type(pts) is not list or not (1 <= len(pts) <= 50):
                return u.inv(tid, "bad_input")
            p_vals = [u.int_in(p, 0, 10**9) for p in pts]
            if any(v is None for v in p_vals) or sum(p_vals) != tot_v:
                return u.inv(tid, "bad_input")
            ids_seen.add(sp_id)
            totals.append(tot_v)
        return {"task_id": tid, "status": "valid", "split_count": len(totals), "grand_total": sum(totals)}

    def fn_check_cpic(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("gene", "diplotype") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        g_name = u.str_id(d["gene"], cap=20)
        allele_scores = {
            "CYP2C19": {"*1": 2, "*2": 0, "*3": 0, "*17": 3},
            "CYP2D6": {"*1": 2, "*2": 2, "*3": 0, "*4": 0, "*5": 0, "*10": 1, "*17": 1, "*41": 1},
            "SLCO1B1": {"*1": 2, "*5": 0, "*15": 0, "*17": 0, "*14": 1},
        }
        if g_name not in allele_scores:
            return u.inv(tid, "bad_input")
        dip_s = d["diplotype"]
        if type(dip_s) is not str or len(dip_s) > 40:
            return u.inv(tid, "bad_input")
        pair = dip_s.split("/")
        if len(pair) != 2:
            return u.inv(tid, "bad_input")
        a1, a2 = pair
        for tok in (a1, a2):
            if not (2 <= len(tok) <= 10) or tok[0] != "*" or not u.digits(tok[1:]):
                return u.inv(tid, "bad_input")
        amap = allele_scores[g_name]
        if a1 not in amap or a2 not in amap:
            return u.inv(tid, "bad_input")
        sc = amap[a1] + amap[a2]
        if g_name == "CYP2C19":
            label = "Poor metabolizer" if sc <= 0 else ("Intermediate metabolizer" if sc <= 2 else ("Normal metabolizer" if sc <= 4 else ("Rapid metabolizer" if sc == 5 else "Ultrarapid metabolizer")))
        elif g_name == "CYP2D6":
            label = "Poor metabolizer" if sc <= 0 else ("Intermediate metabolizer" if sc <= 2 else ("Normal metabolizer" if sc <= 4 else "Ultrarapid metabolizer"))
        else:
            label = "Poor function" if sc <= 0 else ("Intermediate function" if sc <= 2 else "Normal function")
        lo_a, hi_a = sorted((a1, a2))
        return {
            "task_id": tid, "status": "valid", "gene": g_name, "diplotype": f"{lo_a}/{hi_a}",
            "activity_score_num": sc, "activity_score_den": 2, "phenotype": label,
        }

    def fn_check_cql(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("lib", "fhir", "vs", "manifest") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        if u.str_id(d["lib"], cap=80) is None:
            return u.inv(tid, "bad_input")
        f_ver = d["fhir"]
        if type(f_ver) is not str or not (1 <= len(f_ver) <= 20) or ".." in f_ver or f_ver.startswith(".") or f_ver.endswith(".") or any(ch not in "0123456789." for ch in f_ver):
            return u.inv(tid, "bad_input")
        vs_raw, man_raw = d["vs"], d["manifest"]
        if type(vs_raw) is not list or len(vs_raw) > 100 or type(man_raw) is not list or len(man_raw) > 200:
            return u.inv(tid, "bad_input")
        vs_set, man_set = set(), set()
        for src_list, dst_set in ((vs_raw, vs_set), (man_raw, man_set)):
            for x in src_list:
                xv = u.str_id(x, cap=120) if type(x) is str else None
                if xv is None:
                    return u.inv(tid, "bad_input")
                dst_set.add(xv)
        inc_raw = d.get("includes")
        n_inc = 0
        if inc_raw is not None:
            if type(inc_raw) is not list or len(inc_raw) > 50:
                return u.inv(tid, "bad_input")
            aliases = set()
            for rec in inc_raw:
                if type(rec) is not dict or u.str_id(rec.get("path"), cap=80) is None:
                    return u.inv(tid, "bad_input")
                al = u.str_id(rec.get("alias"), cap=80)
                if al is None or al in aliases:
                    return u.inv(tid, "bad_input")
                aliases.add(al)
            n_inc = len(inc_raw)
        if not vs_set.issubset(man_set):
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "valueset_count": len(vs_set), "include_count": n_inc}

    def fn_check_crf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("rand", "visits", "crfs") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        r_dt = u.parse_date(d["rand"])
        v_raw, c_raw = d["visits"], d["crfs"]
        if r_dt is None or type(v_raw) is not list or len(v_raw) > 100 or type(c_raw) is not list or len(c_raw) > 200:
            return u.inv(tid, "bad_input")
        v_map: dict[str, tuple[int, int]] = {}
        for rec in v_raw:
            if type(rec) is not dict:
                return u.inv(tid, "bad_input")
            vid = u.str_id(rec.get("id"), cap=80)
            dy, wn = u.int_in(rec.get("day"), 0, 10000), u.int_in(rec.get("win"), 0, 1000)
            if vid is None or vid in v_map or dy is None or wn is None:
                return u.inv(tid, "bad_input")
            v_map[vid] = (dy, wn)
        by_site: dict[str, list[int]] = {}
        oow_cnt = 0
        rng_cnt = 0
        r_ord = r_dt.toordinal()
        for rec in c_raw:
            if type(rec) is not dict:
                return u.inv(tid, "bad_input")
            st = u.str_id(rec.get("site"), cap=80)
            vid = u.str_id(rec.get("id"), cap=80)
            dt_v = u.parse_date(rec.get("date"))
            ms = u.int_in(rec.get("miss"), -1000000, 1000000)
            tt = u.int_in(rec.get("tot"), -1000000, 1000000)
            if any(x is None for x in (st, vid, dt_v, ms, tt)):
                return u.inv(tid, "bad_input")
            if vid in v_map:
                dy, wn = v_map[vid]
                if abs(dt_v.toordinal() - (r_ord + dy)) > wn:
                    oow_cnt += 1
            else:
                rng_cnt += 1
            if tt > 0 and 0 <= ms <= tt:
                acc = by_site.setdefault(st, [0, 0])
                acc[0] += ms
                acc[1] += tt
            else:
                rng_cnt += 1
        site_rows = [{"site": s, "pct": u.div_he(by_site[s][0] * 100, by_site[s][1])} for s in sorted(by_site)]
        return {"task_id": tid, "status": "valid", "out_of_window": oow_cnt, "range_violations": rng_cnt, "site_missing_pct": site_rows}

    def fn_check_crispr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        lacking = [k for k in ("seq", "pam", "chrom", "start", "end", "exons") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        s_raw, p_raw = d["seq"], d["pam"]
        if type(s_raw) is not str or type(p_raw) is not str:
            return u.inv(tid, "bad_input")
        s_up, p_up = s_raw.upper(), p_raw.upper()
        if len(s_up) != 20 or any(c not in "ACGT" for c in s_up):
            return u.inv(tid, "bad_input")
        if len(p_up) not in (3, 4) or any(c not in "ACGT" for c in p_up):
            return u.inv(tid, "bad_input")
        if (len(p_up) == 3 and p_up[1:] != "GG") or (len(p_up) == 4 and (p_up[:3] != "TTT" or p_up[3] not in "ACG")):
            return u.inv(tid, "bad_input")
        ch_id = u.str_id(d["chrom"], cap=80)
        st_pos, en_pos = u.int_in(d["start"], 0, 10**9), u.int_in(d["end"], 0, 10**9)
        ex_raw = d["exons"]
        if ch_id is None or st_pos is None or en_pos is None or st_pos >= en_pos or type(ex_raw) is not list or len(ex_raw) > 500:
            return u.inv(tid, "bad_input")
        spans = []
        for ex in ex_raw:
            if type(ex) is not list or len(ex) != 2:
                return u.inv(tid, "bad_input")
            a, b = u.int_in(ex[0], 0, 10**9), u.int_in(ex[1], 0, 10**9)
            if a is None or b is None or a >= b:
                return u.inv(tid, "bad_input")
            spans.append((a, b))
        spans.sort()
        unioned: list[list[int]] = []
        for a, b in spans:
            if unioned and a <= unioned[-1][1]:
                unioned[-1][1] = max(unioned[-1][1], b)
            else:
                unioned.append([a, b])
        ov_bp = sum(max(0, min(b, en_pos) - max(a, st_pos)) for a, b in unioned)
        gc_cnt = sum(1 for c in s_up if c in "GC")
        return {"task_id": tid, "status": "valid", "gc_pct": gc_cnt * 5, "has_tttt": "TTTT" in s_up, "exon_overlap_bp": ov_bp, "pam_len": len(p_up)}

    CHECK_FNS = {
        "med-consort-strobe-flow-conserve": fn_check_consort,
        "med-cpic-pgx-diplotype-activity": fn_check_cpic,
        "med-cql-library-elm-dependency-lint": fn_check_cql,
        "med-crf-visit-window-missingness": fn_check_crf,
        "med-crispr-grna-pam-bed-offtarget": fn_check_crispr,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_dicomdir(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        needed = ("case_id", "records", "files")
        absent = []
        for k in needed:
            if k not in d:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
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
            p = r.get("path")
            uid = r.get("uid")
            off = r.get("offset")
            if not isinstance(p, str) or u.str_id(p, 120) is None:
                return u.inv(tid, "invalid_input")
            if not isinstance(uid, str) or u.str_id(uid, 120) is None:
                return u.inv(tid, "invalid_input")
            if not isinstance(off, int) or isinstance(off, bool) or u.int_in(off, 0, 1000000000) is None:
                return u.inv(tid, "invalid_input")
            if p in rmap or off in offs:
                return u.inv(tid, "invalid_input")
            rmap[p] = uid
            offs[off] = 0
        fmap = {}
        for f in files:
            if not isinstance(f, dict):
                return u.inv(tid, "invalid_input")
            p = f.get("path")
            uid = f.get("uid")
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
        for p, uid in fmap.items():
            if p not in rmap:
                orphans += 1
            elif rmap[p] != uid:
                mismatches += 1
        for p in rmap:
            if p not in fmap:
                missing_refs += 1
        return {"task_id": tid, "status": "valid", "records": len(rmap), "files": len(fmap), "orphans": orphans, "missing_refs": missing_refs, "mismatches": mismatches, "offset_ok": True, "bijection": (orphans == 0 and mismatches == 0 and missing_refs == 0 and len(rmap) == len(fmap))}

    def fn_check_allowlist(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        needed = ("case_id", "tags")
        absent = [k for k in needed if k not in d]
        if absent:
            return u.need(tid, absent)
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
            if not isinstance(k, str) or not isinstance(v, str):
                return u.inv(tid, "invalid_input")
            if len(k) < 1 or len(k) > 64 or len(v) > 256:
                return u.inv(tid, "invalid_input")
            if k in allowed:
                kept += 1
                if k == "StudyDate":
                    if len(v) != 8 or not all("0" <= c <= "9" for c in v):
                        return u.inv(tid, "invalid_input")
                    if u.parse_date(v[0:4] + "-" + v[4:6] + "-" + v[6:8]) is None:
                        return u.inv(tid, "invalid_input")
                    year = int(v[0:4])
                elif k == "PatientAge":
                    if len(v) != 4 or not all("0" <= c <= "9" for c in v[:3]) or v[3] not in ("D", "W", "M", "Y"):
                        return u.inv(tid, "invalid_input")
                    n = int(v[:3])
                    if (v[3] == "Y" and n >= 90) or (v[3] == "M" and n >= 1080) or (v[3] == "W" and n >= 4680) or (v[3] == "D" and n >= 32850):
                        capped = True
            else:
                stripped += 1
        return {"task_id": tid, "status": "valid", "kept": kept, "stripped": stripped, "study_year": year, "age_capped": capped, "compliant": True}

    def fn_check_mwl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        needed = ("case_id", "worklist", "orders")
        absent = [k for k in needed if k not in d]
        if absent:
            return u.need(tid, absent)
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
        for item in wl:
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
            if vals[0] in wmap:
                return u.inv(tid, "invalid_input")
            wmap[vals[0]] = vals
        for item in orders:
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
            if vals[0] in omap:
                return u.inv(tid, "invalid_input")
            omap[vals[0]] = vals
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

    def fn_check_rdsr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        needed = ("case_id", "ctdivol", "dlp", "dap", "drl_ctdivol", "drl_dlp", "drl_dap")
        absent = [k for k in needed if k not in d]
        if absent:
            return u.need(tid, absent)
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

    def fn_check_deid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        needed = ("case_id", "patient_name", "patient_id", "birth_date", "institution", "address", "burned_in", "private_tags")
        absent = [k for k in needed if k not in d]
        if absent:
            return u.need(tid, absent)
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
            if g < 9 or g % 2 == 0 or not isinstance(s, bool):
                return u.inv(tid, "invalid_input")
            if not s:
                unsafe += 1
        phi = 0
        for k in ("patient_name", "patient_id", "birth_date", "institution", "address"):
            if d.get(k) != "":
                phi += 1
        bok = d.get("burned_in") != "YES"
        return {"task_id": tid, "status": "valid", "phi_violations": phi, "burned_in_ok": bok, "unsafe_private": unsafe, "compliant": (phi == 0 and bok and unsafe == 0)}

    CHECK_FNS = {
        "med-dicom-dicomdir-offset-lint": fn_check_dicomdir,
        "med-dicom-modality-tag-whitelist": fn_check_allowlist,
        "med-dicom-mwl-ris-order-align": fn_check_mwl,
        "med-dicom-rdsr-dose-drl-threshold": fn_check_rdsr,
        "med-dicom-sup142-deid-tag-audit": fn_check_deid,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "ONC SITE / C-CDA validator XML/JSON error report to grouped fix summary": "med-ccda-schematron-error-triage",
  "C-CDA Social History smoking-status SNOMED & birth-sex observation audit": "med-ccda-social-history-smoking-ext",
  "C-CDA XML clinical document vs converted FHIR R4 Bundle count parity": "med-ccda-to-fhir-uscore-parity",
  "Patient demographic race/ethnicity strings to OMB & CDC CDCREC OID table": "med-cdc-cdcrec-race-ethnicity-norm",
  "CDISC ADaM ADSL/ADAE/ADLB dataset traceability (SRCDOM/SRCSEQ/ABLFL)": "med-cdisc-adam-adsl-trace-audit",
  "10-char CLIA certificate ID ([0-9]{2}D[0-9]{7}) state & cert-type check": "med-clia-10char-cert-type-check",
  "Clinical data warehouse nightly EHR-to-analytics ETL reconciliation audit": "med-clinical-dw-etl-row-checksum",
  "Clinical/research photography JPEG/TIFF metadata EXIF/GPS/XMP scrub audit": "med-clinical-image-exif-strip-audit",
  "De-identification annotation spans (start, end, PHI_type) vs note text QA": "med-clinical-nlp-phi-offset-span-qa",
  "ClinicalTrials.gov PRS protocol XML/JSON completeness & NCT date check": "med-clinicaltrials-gov-prs-xml-lint",
  "CONSORT / PRISMA / STROBE participant flow-diagram box numbers balance": "med-consort-strobe-flow-conserve",
  "Pharmacogenomics (PGx) star-allele diplotype TSV to CPIC activity score": "med-cpic-pgx-diplotype-activity",
  "Clinical Quality Language (CQL) header library/using/valueset reference lint": "med-cql-library-elm-dependency-lint",
  "Clinical trial subject CRF export to visit-window (+/- days) & missingness": "med-crf-visit-window-missingness",
  "CRISPR gRNA spacer table to PAM motif (NGG/TTTV), GC% & BED exon overlap": "med-crispr-grna-pam-bed-offtarget",
  "Portable media DICOMDIR directory-record tree & referenced file audit": "med-dicom-dicomdir-offset-lint",
  "DICOM JSON export vs research-repository public-tag allowlist filter": "med-dicom-modality-tag-whitelist",
  "DICOM Modality Worklist (MWL) queue vs RIS scheduled radiology orders": "med-dicom-mwl-ris-order-align",
  "DICOM Radiation Dose Structured Report (RDSR) CTDIvol/DLP DRL flagger": "med-dicom-rdsr-dose-drl-threshold",
  "DICOM PS3.15 / Supp 142 de-identified header dump PHI & private-tag audit": "med-dicom-sup142-deid-tag-audit"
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
