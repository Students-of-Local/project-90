#!/usr/bin/env python3
"""Clean-room independent verifier for med-fhir-conceptmap-translate-check."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "med-fhir-conceptmap-translate-check": "med-fhir-conceptmap-translate-check",
  "med-fhir-condition-allergy-invariant": "med-fhir-condition-allergy-invariant",
  "med-fhir-consent-provenance-audit": "med-fhir-consent-provenance-audit",
  "med-fhir-coverage-eligibility-map": "med-fhir-coverage-eligibility-map",
  "med-fhir-da-vinci-crd-dtr-pas-check": "med-fhir-da-vinci-crd-dtr-pas-check",
  "med-fhir-extension-url-canonical": "med-fhir-extension-url-canonical",
  "med-fhir-graph-patient-everything": "med-fhir-graph-patient-everything",
  "med-fhir-immunization-cdc-profile": "med-fhir-immunization-cdc-profile",
  "med-fhir-measure-report-deqm-tie": "med-fhir-measure-report-deqm-tie",
  "med-fhir-medicationrequest-dosage": "med-fhir-medicationrequest-dosage",
  "med-hl7v2-orm-oml-order-control": "med-hl7v2-orm-oml-order-control",
  "med-hl7v2-oru-obx-typed-normalize": "med-hl7v2-oru-obx-typed-normalize",
  "med-hl7v2-oru-to-flat-obx-csv": "med-hl7v2-oru-to-flat-obx-csv",
  "med-hl7v2-pid3-cx-assigning-auth": "med-hl7v2-pid3-cx-assigning-auth",
  "med-hl7v2-pipe-truncation-diff": "med-hl7v2-pipe-truncation-diff",
  "med-lab-elisa-cutoff-index-flag": "med-lab-elisa-cutoff-index-flag",
  "med-lab-endotoxin-lal-ppc-recovery": "med-lab-endotoxin-lal-ppc-recovery",
  "med-lab-ep17-lob-lod-loq-calc": "med-lab-ep17-lob-lod-loq-calc",
  "med-lab-ep5-precision-cv-anova": "med-lab-ep5-precision-cv-anova",
  "med-lab-freezer-ultralow-excursion": "med-lab-freezer-ultralow-excursion"
}
REQ_FIELDS = {
  "med-fhir-conceptmap-translate-check": [
    "elements"
  ],
  "med-fhir-condition-allergy-invariant": [
    "conditions",
    "allergies"
  ],
  "med-fhir-consent-provenance-audit": [
    "consents",
    "provenances"
  ],
  "med-fhir-coverage-eligibility-map": [
    "coverage",
    "response"
  ],
  "med-fhir-da-vinci-crd-dtr-pas-check": [
    "claim",
    "x278"
  ],
  "med-fhir-extension-url-canonical": [
    "extensions"
  ],
  "med-fhir-graph-patient-everything": [
    "patient",
    "entries"
  ],
  "med-fhir-immunization-cdc-profile": [
    "status",
    "cvx",
    "occurrence",
    "birth",
    "lot",
    "expiration",
    "primary_source"
  ],
  "med-fhir-measure-report-deqm-tie": [
    "populations",
    "measure_score_ppm"
  ],
  "med-fhir-medicationrequest-dosage": [
    "intent",
    "status",
    "rxnorm",
    "timing_start",
    "timing_end",
    "dispense"
  ],
  "med-hl7v2-orm-oml-order-control": [
    "order_control",
    "placer_order_number",
    "filler_order_number",
    "obr_code",
    "specimen"
  ],
  "med-hl7v2-oru-obx-typed-normalize": [
    "value_type",
    "value",
    "units",
    "ref_range",
    "flag"
  ],
  "med-hl7v2-oru-to-flat-obx-csv": [
    "msh10",
    "mrn"
  ],
  "med-hl7v2-pid3-cx-assigning-auth": [
    "pid3"
  ],
  "med-hl7v2-pipe-truncation-diff": [
    "before",
    "after"
  ],
  "med-lab-elisa-cutoff-index-flag": [
    "mode",
    "sample_od",
    "offset_milli"
  ],
  "med-lab-endotoxin-lal-ppc-recovery": [
    "sample_eu_milli",
    "ppc_expected_milli",
    "dilution",
    "mvd"
  ],
  "med-lab-ep17-lob-lod-loq-calc": [
    "blank_reps",
    "low_reps",
    "target_cv_permille"
  ],
  "med-lab-ep5-precision-cv-anova": [
    "run_matrix",
    "claim_cv_permille"
  ],
  "med-lab-freezer-ultralow-excursion": [
    "unit_id",
    "interval_minutes",
    "cap_signed"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-fhir-conceptmap-translate-check": [
    "elements",
    "translations"
  ],
  "med-fhir-condition-allergy-invariant": [
    "allergies",
    "conditions"
  ],
  "med-fhir-consent-provenance-audit": [
    "consents",
    "provenances"
  ],
  "med-fhir-coverage-eligibility-map": [
    "coverage",
    "response"
  ],
  "med-fhir-da-vinci-crd-dtr-pas-check": [
    "claim",
    "x278"
  ],
  "med-fhir-extension-url-canonical": [
    "extensions"
  ],
  "med-fhir-graph-patient-everything": [
    "entries",
    "patient"
  ],
  "med-fhir-immunization-cdc-profile": [
    "birth",
    "cvx",
    "expiration",
    "lot",
    "occurrence",
    "primary_source",
    "status"
  ],
  "med-fhir-measure-report-deqm-tie": [
    "measure_score_ppm",
    "populations"
  ],
  "med-fhir-medicationrequest-dosage": [
    "dispense",
    "intent",
    "rxnorm",
    "status",
    "timing_end",
    "timing_start"
  ],
  "med-hl7v2-orm-oml-order-control": [
    "filler_order_number",
    "obr_code",
    "order_control",
    "placer_order_number",
    "specimen"
  ],
  "med-hl7v2-oru-obx-typed-normalize": [
    "flag",
    "ref_range",
    "units",
    "value",
    "value_type"
  ],
  "med-hl7v2-oru-to-flat-obx-csv": [
    "mrn",
    "msh10",
    "obx",
    "obx_csv"
  ],
  "med-hl7v2-pid3-cx-assigning-auth": [
    "pid3"
  ],
  "med-hl7v2-pipe-truncation-diff": [
    "after",
    "before"
  ],
  "med-lab-elisa-cutoff-index-flag": [
    "mode",
    "od_values",
    "od_values_csv",
    "offset_milli",
    "sample_od"
  ],
  "med-lab-endotoxin-lal-ppc-recovery": [
    "dilution",
    "mvd",
    "ppc_expected_milli",
    "ppc_wells",
    "ppc_wells_csv",
    "sample_eu_milli"
  ],
  "med-lab-ep17-lob-lod-loq-calc": [
    "blank_reps",
    "low_reps",
    "target_cv_permille"
  ],
  "med-lab-ep5-precision-cv-anova": [
    "claim_cv_permille",
    "run_matrix"
  ],
  "med-lab-freezer-ultralow-excursion": [
    "cap_signed",
    "interval_minutes",
    "readings",
    "readings_csv",
    "unit_id"
  ]
}.items()}
CSV_MODES = {
  "med-hl7v2-oru-to-flat-obx-csv": [
    "obx",
    "obx_csv"
  ],
  "med-lab-elisa-cutoff-index-flag": [
    "od_values",
    "od_values_csv"
  ],
  "med-lab-endotoxin-lal-ppc-recovery": [
    "ppc_wells",
    "ppc_wells_csv"
  ],
  "med-lab-freezer-ultralow-excursion": [
    "readings",
    "readings_csv"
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
    ROUTES = {
        "conceptmap_translate_check": "med-fhir-conceptmap-translate-check",
        "condition_allergy_invariant": "med-fhir-condition-allergy-invariant",
        "consent_provenance_audit": "med-fhir-consent-provenance-audit",
        "coverage_eligibility_map": "med-fhir-coverage-eligibility-map",
        "davinci_pas_claim_parity": "med-fhir-da-vinci-crd-dtr-pas-check",
    }

    def fn_check_conceptmap(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            miss = []
            req = ("elements",)
            for f in req:
                if f not in d:
                    miss.append(f)
                else:
                    val = d.get(f)
                    if val is None or val == "" or val == [] or val == {}:
                        miss.append(f)
            if miss:
                return u.need(tid, sorted(miss))
            el = d.get("elements")
            if not isinstance(el, list):
                return u.inv(tid, "invalid_input")
            eqs = ("equivalent", "relatedto", "wider", "narrower", "unmatched")
            table = {}
            mcount = 0
            for row in el:
                if not isinstance(row, dict):
                    return u.inv(tid, "invalid_input")
                cid = u.str_id(row.get("code"))
                if cid is None:
                    return u.inv(tid, "invalid_input")
                eq = row.get("equivalence")
                if not isinstance(eq, str) or eq not in eqs:
                    return u.inv(tid, "bad_equiv")
                targets = row.get("targets")
                if not isinstance(targets, list):
                    return u.inv(tid, "invalid_input")
                if len(targets) == 0:
                    if eq != "unmatched":
                        return u.inv(tid, "invalid_input")
                else:
                    if eq == "unmatched":
                        return u.inv(tid, "invalid_input")
                    for t in targets:
                        if u.str_id(t) is None:
                            return u.inv(tid, "invalid_input")
                flag = row.get("ambiguous", False)
                if not isinstance(flag, bool):
                    return u.inv(tid, "invalid_input")
                if len(targets) > 1 and not flag:
                    return u.inv(tid, "ambiguous_unflagged")
                table[cid] = [t for t in targets if isinstance(t, str)]
                mcount += len(targets)
            trs = d.get("translations", [])
            if trs is None:
                trs = []
            if not isinstance(trs, list):
                return u.inv(tid, "invalid_input")
            for t in trs:
                if not isinstance(t, dict):
                    return u.inv(tid, "invalid_input")
                cid = u.str_id(t.get("code"))
                tgt = u.str_id(t.get("target"))
                if cid is None or tgt is None:
                    return u.inv(tid, "invalid_input")
                if cid not in table or tgt not in table[cid]:
                    return u.inv(tid, "translation_miss")
            return {"task_id": tid, "status": "valid", "elements": len(el), "mappings": mcount, "translations": len(trs)}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_check_condition_allergy(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            miss = []
            req = ("conditions", "allergies")
            for f in req:
                if f not in d:
                    miss.append(f)
                else:
                    val = d.get(f)
                    if val is None or val == "" or val == [] or val == {}:
                        miss.append(f)
            if miss:
                return u.need(tid, sorted(miss))
            cs_list = d.get("conditions")
            al_list = d.get("allergies")
            if not isinstance(cs_list, list) or not isinstance(al_list, list):
                return u.inv(tid, "invalid_input")
            cs_ok = ("active", "recurrence", "relapse", "inactive", "remission", "resolved")
            for row in cs_list:
                if not isinstance(row, dict):
                    return u.inv(tid, "invalid_input")
                cs = row.get("clinicalStatus")
                if not isinstance(cs, str) or cs not in cs_ok:
                    return u.inv(tid, "bad_condition")
                ab = row.get("abatement")
                if not isinstance(ab, bool):
                    return u.inv(tid, "invalid_input")
                if ab and cs not in ("inactive", "remission", "resolved"):
                    return u.inv(tid, "abatement_mismatch")
                onset = u.parse_date(row.get("onset"))
                rec = u.parse_date(row.get("recordedDate"))
                if onset is None or rec is None:
                    return u.inv(tid, "bad_date")
                if onset > rec:
                    return u.inv(tid, "onset_after_recorded")
            al_ok = ("unconfirmed", "confirmed", "refuted", "entered-in-error")
            for row in al_list:
                if not isinstance(row, dict):
                    return u.inv(tid, "invalid_input")
                vs = row.get("verificationStatus")
                if not isinstance(vs, str) or vs not in al_ok:
                    return u.inv(tid, "bad_allergy")
                cs = row.get("clinicalStatus")
                if vs == "entered-in-error":
                    if cs is not None and cs != "":
                        return u.inv(tid, "allergy_invariant")
                else:
                    if not isinstance(cs, str) or cs not in ("active", "inactive", "resolved"):
                        return u.inv(tid, "bad_allergy")
            return {"task_id": tid, "status": "valid", "conditions": len(cs_list), "allergies": len(al_list)}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_check_consent_prov(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            miss = []
            req = ("consents", "provenances")
            for f in req:
                if f not in d:
                    miss.append(f)
                else:
                    val = d.get(f)
                    if val is None or val == "" or val == [] or val == {}:
                        miss.append(f)
            if miss:
                return u.need(tid, sorted(miss))
            cs_list = d.get("consents")
            pr_list = d.get("provenances")
            if not isinstance(cs_list, list) or not isinstance(pr_list, list):
                return u.inv(tid, "invalid_input")
            ok_stat = ("draft", "proposed", "active", "rejected", "inactive", "entered-in-error")
            id_list = []
            for row in cs_list:
                if not isinstance(row, dict):
                    return u.inv(tid, "invalid_input")
                cid = u.str_id(row.get("id"))
                if cid is None:
                    return u.inv(tid, "invalid_input")
                st = row.get("status")
                if not isinstance(st, str) or st not in ok_stat:
                    return u.inv(tid, "bad_consent")
                sc = u.str_id(row.get("scope"))
                cat = u.str_id(row.get("category"))
                if sc is None or cat is None:
                    return u.inv(tid, "invalid_input")
                start = u.parse_date(row.get("start"))
                end = u.parse_date(row.get("end"))
                if start is None or end is None:
                    return u.inv(tid, "bad_date")
                if start > end:
                    return u.inv(tid, "bad_period")
                id_list.append(cid)
            ok_role = ("author", "enterer", "verifier", "attester", "custodian", "assembler")
            for row in pr_list:
                if not isinstance(row, dict):
                    return u.inv(tid, "invalid_input")
                tgt = row.get("target")
                if not isinstance(tgt, str):
                    return u.inv(tid, "invalid_input")
                key = tgt[8:] if tgt.startswith("Consent/") else tgt
                if u.str_id(key) is None:
                    return u.inv(tid, "invalid_input")
                if key not in id_list:
                    return u.inv(tid, "unresolved_target")
                ts = row.get("recorded")
                if not isinstance(ts, str) or len(ts) != 20 or ts[10] != "T" or ts[19] != "Z":
                    return u.inv(tid, "bad_instant")
                if u.parse_date(ts[:10]) is None:
                    return u.inv(tid, "bad_instant")
                tm = ts[11:19]
                if len(tm) != 8 or tm[2] != ":" or tm[5] != ":":
                    return u.inv(tid, "bad_instant")
                if not ((tm[0:2].isascii() and tm[0:2].isdigit()) and (tm[3:5].isascii() and tm[3:5].isdigit()) and (tm[6:8].isascii() and tm[6:8].isdigit())):
                    return u.inv(tid, "bad_instant")
                if int(tm[0:2]) > 23 or int(tm[3:5]) > 59 or int(tm[6:8]) > 59:
                    return u.inv(tid, "bad_instant")
                rl = row.get("role")
                if not isinstance(rl, str) or rl not in ok_role:
                    return u.inv(tid, "bad_role")
            return {"task_id": tid, "status": "valid", "consents": len(cs_list), "provenances": len(pr_list)}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_check_coverage_elig(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            miss = []
            req = ("coverage", "response")
            for f in req:
                if f not in d:
                    miss.append(f)
                else:
                    val = d.get(f)
                    if val is None or val == "" or val == [] or val == {}:
                        miss.append(f)
            if miss:
                return u.need(tid, sorted(miss))
            cv = d.get("coverage")
            rs = d.get("response")
            if not isinstance(cv, dict) or not isinstance(rs, dict):
                return u.inv(tid, "invalid_input")
            if u.str_id(cv.get("subscriberId")) is None:
                return u.inv(tid, "invalid_input")
            pay = cv.get("payor")
            if not isinstance(pay, str) or "/" not in pay:
                return u.inv(tid, "bad_payor")
            pref, pid = pay.split("/", 1)
            if pref not in ("Organization", "Patient") or u.str_id(pid) is None:
                return u.inv(tid, "bad_payor")
            start = u.parse_date(cv.get("start"))
            end = u.parse_date(cv.get("end"))
            if start is None or end is None:
                return u.inv(tid, "bad_date")
            if start > end:
                return u.inv(tid, "bad_period")
            slices = cv.get("classes")
            if not isinstance(slices, list) or not slices:
                return u.inv(tid, "bad_class")
            seen = []
            for sl in slices:
                if not isinstance(sl, dict):
                    return u.inv(tid, "invalid_input")
                st = sl.get("type")
                if not isinstance(st, str) or st not in ("group", "plan"):
                    return u.inv(tid, "bad_class")
                if u.str_id(sl.get("value")) is None:
                    return u.inv(tid, "bad_class")
                if st in seen:
                    return u.inv(tid, "bad_class")
                seen.append(st)
            if "group" not in seen or "plan" not in seen:
                return u.inv(tid, "bad_class")
            items = rs.get("items")
            if not isinstance(items, list):
                return u.inv(tid, "invalid_input")
            ok_cat = ("medical", "dental", "vision", "pharmacy")
            total = 0
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                cat = it.get("category")
                if not isinstance(cat, str) or cat not in ok_cat:
                    return u.inv(tid, "bad_benefit")
                ben = u.int_in(it.get("benefit"), 0, 1000000000)
                if ben is None:
                    return u.inv(tid, "bad_benefit")
                total += ben
            return {"task_id": tid, "status": "valid", "items": len(items), "total": total}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_check_pas_parity(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            miss = []
            req = ("claim", "x278")
            for f in req:
                if f not in d:
                    miss.append(f)
                else:
                    val = d.get(f)
                    if val is None or val == "" or val == [] or val == {}:
                        miss.append(f)
            if miss:
                return u.need(tid, sorted(miss))
            cl = d.get("claim")
            xr = d.get("x278")
            if not isinstance(cl, dict) or not isinstance(xr, dict):
                return u.inv(tid, "invalid_input")
            if cl.get("use") != "preauthorization":
                return u.inv(tid, "bad_use")
            code = cl.get("code")
            if not isinstance(code, str) or len(code) != 5:
                return u.inv(tid, "bad_code")
            if code.isascii() and code.isdigit():
                pass
            elif code[0].isascii() and code[0].isalpha() and code[0].isupper() and (code[1:].isascii() and code[1:].isdigit()):
                pass
            else:
                return u.inv(tid, "bad_code")
            info = cl.get("info")
            if not isinstance(info, list) or not info:
                return u.inv(tid, "bad_support")
            refs = []
            for r in info:
                if not isinstance(r, str) or "/" not in r:
                    return u.inv(tid, "bad_support")
                pref, rid = r.split("/", 1)
                if pref not in ("QuestionnaireResponse", "DocumentReference") or u.str_id(rid) is None:
                    return u.inv(tid, "bad_support")
                refs.append(r)
            tot = u.int_in(cl.get("total"), 0, 1000000000)
            if tot is None:
                return u.inv(tid, "bad_total")
            xcode = xr.get("code")
            xtot = u.int_in(xr.get("total"), 0, 1000000000)
            xrefs = xr.get("refs")
            if not isinstance(xcode, str) or xtot is None or not isinstance(xrefs, list):
                return u.inv(tid, "invalid_input")
            if xcode != code or xtot != tot:
                return u.inv(tid, "parity_mismatch")
            got = []
            for r in xrefs:
                if not isinstance(r, str):
                    return u.inv(tid, "invalid_input")
                got.append(r)
            if sorted(refs) != sorted(got):
                return u.inv(tid, "parity_mismatch")
            return {"task_id": tid, "status": "valid", "refs": len(refs), "total": tot}
        except Exception:
            return u.inv(tid, "invalid_input")

    CHECK_FNS = {
        "med-fhir-conceptmap-translate-check": fn_check_conceptmap,
        "med-fhir-condition-allergy-invariant": fn_check_condition_allergy,
        "med-fhir-consent-provenance-audit": fn_check_consent_prov,
        "med-fhir-coverage-eligibility-map": fn_check_coverage_elig,
        "med-fhir-da-vinci-crd-dtr-pas-check": fn_check_pas_parity,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "ext_url": "med-fhir-extension-url-canonical",
        "patient_leak": "med-fhir-graph-patient-everything",
        "imm_profile": "med-fhir-immunization-cdc-profile",
        "deqm_tie": "med-fhir-measure-report-deqm-tie",
        "medreq_dosage": "med-fhir-medicationrequest-dosage",
    }

    def chk_ext(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        for k in d:
            if k != "extensions":
                return u.inv(tid, "BAD_FIELD")
        if "extensions" not in d or d.get("extensions") is None:
            return u.need(tid, ["extensions"])
        arr = d["extensions"]
        if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 50:
            return u.inv(tid, "BAD_EXT")
        types = ("valueString", "valueCode", "valueUri", "valueBoolean", "valueInteger", "valueDecimal", "valueDate", "valueDateTime")
        for o in arr:
            if not isinstance(o, dict):
                return u.inv(tid, "BAD_EXT")
            url = o.get("url")
            if not isinstance(url, str) or not url or len(url) > 200 or any(c.isspace() for c in url):
                return u.inv(tid, "BAD_URL")
            if url[:7] != "http://" and url[:8] != "https://" and url[:4] != "urn:":
                return u.inv(tid, "BAD_URL")
            sub_on = "extension" in o and o.get("extension") is not None
            if sub_on:
                sub = o.get("extension")
                if not isinstance(sub, list) or len(sub) == 0:
                    return u.inv(tid, "BAD_SUBEXT")
                for x in sub:
                    if not isinstance(x, dict):
                        return u.inv(tid, "BAD_SUBEXT")
            vks = [k for k in o if isinstance(k, str) and k[:5] == "value"]
            if len(vks) > 1 or (sub_on and len(vks) > 0) or (not sub_on and len(vks) == 0):
                return u.inv(tid, "XOR")
            if len(vks) == 1:
                key = vks[0]
                if key not in types:
                    return u.inv(tid, "BAD_VALUE")
                val = o.get(key)
                if key == "valueBoolean":
                    if type(val) is not bool:
                        return u.inv(tid, "BAD_VALUE")
                elif key == "valueInteger":
                    if u.int_in(val, -1000000000, 1000000000) is None:
                        return u.inv(tid, "BAD_VALUE")
                elif key == "valueDecimal":
                    if type(val) is int:
                        if abs(val) > 1000000000:
                            return u.inv(tid, "BAD_VALUE")
                    elif not isinstance(val, str) or not val or len(val) > 40:
                        return u.inv(tid, "BAD_VALUE")
                else:
                    if not isinstance(val, str) or not val or len(val) > 200:
                        return u.inv(tid, "BAD_VALUE")
        return {"task_id": tid, "status": "valid", "count": len(arr)}

    def chk_pat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        for k in d:
            if k not in ("patient", "entries"):
                return u.inv(tid, "BAD_FIELD")
        miss = [f for f in ("patient", "entries") if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        target = u.str_id(d["patient"])
        if target is None:
            return u.inv(tid, "BAD_PATIENT")
        rows = d["entries"]
        if not isinstance(rows, list) or len(rows) > 500:
            return u.inv(tid, "BAD_ENTRIES")
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "BAD_ENTRY")
            owner = u.str_id(row.get("patient"))
            if owner is None:
                return u.inv(tid, "BAD_ENTRY")
            if owner != target:
                return u.inv(tid, "LEAK")
        return {"task_id": tid, "status": "valid", "count": len(rows)}

    def chk_imm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        need = ("status", "cvx", "occurrence", "birth", "lot", "expiration", "primary_source")
        for k in d:
            if k not in need:
                return u.inv(tid, "BAD_FIELD")
        miss = [f for f in need if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        st = d["status"]
        if not isinstance(st, str) or st not in ("completed", "entered-in-error", "not-done"):
            return u.inv(tid, "BAD_STATUS")
        cvx = d["cvx"]
        if not isinstance(cvx, str) or len(cvx) < 1 or len(cvx) > 4 or not all("0" <= c <= "9" for c in cvx):
            return u.inv(tid, "BAD_CVX")
        o = u.parse_date(d["occurrence"])
        b = u.parse_date(d["birth"])
        if o is None or b is None:
            return u.inv(tid, "BAD_DATE")
        if o < b:
            return u.inv(tid, "DATE_ORDER")
        lot = d["lot"]
        if not isinstance(lot, str) or len(lot) < 1 or len(lot) > 80:
            return u.inv(tid, "BAD_LOT")
        e = d["expiration"]
        if not isinstance(e, str) or u.parse_date(e) is None:
            return u.inv(tid, "BAD_EXP")
        if type(d["primary_source"]) is not bool:
            return u.inv(tid, "BAD_BOOL")
        return {"task_id": tid, "status": "valid"}

    def chk_deqm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        need = ("populations", "measure_score_ppm")
        for k in d:
            if k not in need:
                return u.inv(tid, "BAD_FIELD")
        miss = [f for f in need if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        rows = d["populations"]
        sc = u.int_in(d["measure_score_ppm"], 0, 1000000000)
        if not isinstance(rows, list) or len(rows) != 4 or sc is None:
            return u.inv(tid, "BAD_POP")
        mp = {}
        for item in rows:
            if not isinstance(item, dict):
                return u.inv(tid, "BAD_POP")
            c = item.get("code")
            v = u.int_in(item.get("count"), 0, 1000000000)
            if c not in ("initial-population", "denominator", "denominator-exclusion", "numerator") or c in mp or v is None:
                return u.inv(tid, "BAD_POP")
            mp[c] = v
        i, de, ex, nu = mp["initial-population"], mp["denominator"], mp["denominator-exclusion"], mp["numerator"]
        if nu > de or de > i:
            return u.inv(tid, "POP_MATH")
        if ex > de or nu > de - ex:
            return u.inv(tid, "EXCL_MATH")
        eff = de - ex
        exp_score = 0 if eff == 0 else u.div_he(nu * 1000000, eff)
        if sc != exp_score:
            return u.inv(tid, "SCORE_MISMATCH")
        return {"task_id": tid, "status": "valid", "effective": eff, "score_ppm": exp_score}

    def chk_med(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        need = ("intent", "status", "rxnorm", "timing_start", "timing_end", "dispense")
        for k in d:
            if k not in need:
                return u.inv(tid, "BAD_FIELD")
        miss = [f for f in need if f not in d or d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        it = d["intent"]
        if not isinstance(it, str) or it not in ("proposal", "plan", "order", "original-order", "reflex-order", "filler-order", "instance-order", "option"):
            return u.inv(tid, "BAD_INTENT")
        st = d["status"]
        if not isinstance(st, str) or st not in ("active", "on-hold", "cancelled", "completed", "entered-in-error", "stopped", "draft", "unknown"):
            return u.inv(tid, "BAD_STATUS")
        rx = d["rxnorm"]
        if not isinstance(rx, str) or len(rx) < 1 or len(rx) > 8 or not all("0" <= c <= "9" for c in rx):
            return u.inv(tid, "BAD_RXNORM")
        a = u.int_in(d["timing_start"], 0, 1000000000)
        b = u.int_in(d["timing_end"], 0, 1000000000)
        q = u.int_in(d["dispense"], 1, 1000000000)
        if a is None or b is None or q is None:
            return u.inv(tid, "BAD_INT")
        if a >= b:
            return u.inv(tid, "TIMING")
        return {"task_id": tid, "status": "valid", "duration": b - a}

    CHECK_FNS = {
        "med-fhir-extension-url-canonical": chk_ext,
        "med-fhir-graph-patient-everything": chk_pat,
        "med-fhir-immunization-cdc-profile": chk_imm,
        "med-fhir-measure-report-deqm-tie": chk_deqm,
        "med-fhir-medicationrequest-dosage": chk_med,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "orm_order_control": "med-hl7v2-orm-oml-order-control",
        "obx_typed_norm": "med-hl7v2-oru-obx-typed-normalize",
        "oru_flat_csv": "med-hl7v2-oru-to-flat-obx-csv",
        "pid3_cx_auth": "med-hl7v2-pid3-cx-assigning-auth",
        "pipe_trunc_diff": "med-hl7v2-pipe-truncation-diff",
    }

    def fn_check_orm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("order_control", "placer_order_number", "filler_order_number", "obr_code", "specimen")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
            elif isinstance(d[k], str) and d[k] == "":
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        oc = d["order_control"]
        if not isinstance(oc, str) or oc not in ("NW", "CA", "DC", "SC", "XO"):
            return u.inv(tid, "BAD_ORDER_CONTROL")
        pl = u.str_id(d["placer_order_number"], 80)
        if pl is None:
            return u.inv(tid, "BAD_PLACER")
        fl = u.str_id(d["filler_order_number"], 80)
        if fl is None:
            return u.inv(tid, "BAD_FILLER")
        ob = d["obr_code"]
        if not isinstance(ob, str):
            return u.inv(tid, "BAD_OBR_CODE")
        ps = ob.split("-")
        ok = False
        if len(ps) == 1:
            ok = len(ob) == 5 and all("0" <= ch <= "9" for ch in ob)
        elif len(ps) == 2:
            a, b = ps
            ok = 1 <= len(a) <= 7 and all("0" <= ch <= "9" for ch in a) and len(b) == 1 and "0" <= b <= "9"
        if not ok:
            return u.inv(tid, "BAD_OBR_CODE")
        sp = u.str_id(d["specimen"], 80)
        if sp is None:
            return u.inv(tid, "BAD_SPECIMEN")
        return {"task_id": tid, "status": "valid", "order_control": oc, "placer_order_number": pl, "filler_order_number": fl, "obr_code": ob, "specimen": sp}

    def fn_check_obx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("value_type", "value", "units", "ref_range", "flag")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
            elif isinstance(d[k], str) and d[k] == "":
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        vt = d["value_type"]
        if not isinstance(vt, str) or vt not in ("NM", "SN", "CE", "CWE", "TX"):
            return u.inv(tid, "BAD_TYPE")
        if not isinstance(d["value"], str):
            return u.inv(tid, "BAD_VALUE")
        s = d["value"].strip()
        if not s or len(s) > 200:
            return u.inv(tid, "BAD_VALUE")
        units = d["units"]
        if not isinstance(units, str) or len(units) > 80:
            return u.inv(tid, "BAD_UNITS")
        rr = d["ref_range"]
        if not isinstance(rr, str) or len(rr) > 80:
            return u.inv(tid, "BAD_REF_RANGE")
        flag = d["flag"]
        if not isinstance(flag, str) or flag not in ("N", "A", "AA", "H", "L", "HH", "LL", "<", ">"):
            return u.inv(tid, "BAD_FLAG")

        def canon_num2(t):
            if not isinstance(t, str):
                return None
            t = t.strip()
            if t == "":
                return None
            neg = t.startswith("-")
            if t[:1] in ("-", "+"):
                t = t[1:]
            if t == "":
                return None
            if t.count(".") > 1:
                return None
            if "." in t:
                ip, fp = t.split(".")
                if fp == "" or not all("0" <= c <= "9" for c in fp):
                    return None
            else:
                ip, fp = t, None
            if ip == "" or not all("0" <= c <= "9" for c in ip):
                return None
            ip = ip.lstrip("0") or "0"
            res = ("-" if neg else "") + ip
            if fp is not None:
                res = res + "." + fp
            return res

        if vt == "NM":
            norm = canon_num2(s)
            if norm is None:
                return u.inv(tid, "BAD_VALUE")
        elif vt == "SN":
            if s.startswith("<=") or s.startswith(">="):
                op, rest = s[:2], s[2:]
            elif s[:1] in ("<", ">", "="):
                op, rest = s[:1], s[1:]
            else:
                return u.inv(tid, "BAD_VALUE")
            num = canon_num2(rest)
            if num is None:
                return u.inv(tid, "BAD_VALUE")
            norm = op + num
        elif vt == "CE" or vt == "CWE":
            cs = s.split("^")
            if len(cs) > 6 or cs[0].strip() == "":
                return u.inv(tid, "BAD_VALUE")
            norm = s
        else:
            norm = s
        return {"task_id": tid, "status": "valid", "value_type": vt, "normalized": norm, "units": units, "ref_range": rr, "flag": flag, "abnormal": flag != "N"}

    def fn_check_flat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("msh10", "mrn")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
            elif isinstance(d[k], str) and d[k] == "":
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        msh = u.str_id(d["msh10"], 80)
        if msh is None:
            return u.inv(tid, "BAD_MSH10")
        mrn = u.str_id(d["mrn"], 80)
        if mrn is None:
            return u.inv(tid, "BAD_MRN")
        if "obx" in d and d.get("obx") is not None:
            src = d["obx"]
            if not isinstance(src, list):
                return u.inv(tid, "BAD_OBX")
            rows = []
            for r in src:
                if not isinstance(r, list) or len(r) != 7 or not all(isinstance(x, str) for x in r):
                    return u.inv(tid, "BAD_OBX")
                rows.append(r)
        elif "obx_csv" in d and d.get("obx_csv") is not None:
            src = d["obx_csv"]
            if not isinstance(src, str):
                return u.inv(tid, "BAD_CSV")
            rows = u.parse_csv(src, ("seq", "obr_code", "loinc", "value", "unit", "ref_range", "abnormal"), 50)
            if not isinstance(rows, list):
                return u.inv(tid, "BAD_CSV")
            for r in rows:
                if not isinstance(r, list) or len(r) != 7 or not all(isinstance(x, str) for x in r):
                    return u.inv(tid, "BAD_CSV")
        else:
            return u.need(tid, ["obx"])
        if len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "BAD_OBX_COUNT")
        out = []
        for i, r in enumerate(rows):
            seq = u.csv_int(r[0], 1, 50)
            if seq is None or seq != i + 1:
                return u.inv(tid, "BAD_SEQ")
            ab = u.csv_bool(r[6])
            if ab is None:
                return u.inv(tid, "BAD_ABNORMAL")
            obr = r[1]
            op = obr.split("-")
            good = False
            if len(op) == 1:
                good = len(obr) == 5 and all("0" <= ch <= "9" for ch in obr)
            elif len(op) == 2:
                a, b = op
                good = 1 <= len(a) <= 7 and all("0" <= ch <= "9" for ch in a) and len(b) == 1 and "0" <= b <= "9"
            if not good:
                return u.inv(tid, "BAD_OBR_CODE")
            loinc = r[2]
            lp = loinc.split("-")
            if not (len(lp) == 2 and 1 <= len(lp[0]) <= 7 and all("0" <= ch <= "9" for ch in lp[0]) and len(lp[1]) == 1 and "0" <= lp[1] <= "9"):
                return u.inv(tid, "BAD_LOINC")
            val = r[3]
            if val == "" or len(val) > 200:
                return u.inv(tid, "BAD_VALUE")
            unit = r[4]
            ref = r[5]
            if len(unit) > 80 or len(ref) > 80:
                return u.inv(tid, "BAD_TEXT_CELL")
            out.append({"seq": seq, "obr_code": obr, "loinc": loinc, "value": val, "unit": unit, "ref_range": ref, "abnormal": ab})
        return {"task_id": tid, "status": "valid", "msh10": msh, "mrn": mrn, "count": len(out), "rows": out}

    def fn_check_pid3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        if "pid3" not in d or d["pid3"] is None:
            return u.need(tid, ["pid3"])
        p = d["pid3"]
        if isinstance(p, str) and p == "":
            return u.need(tid, ["pid3"])
        if not isinstance(p, str) or len(p) > 500:
            return u.inv(tid, "BAD_PID3")

        def oid_ok2(x):
            if not isinstance(x, str) or x == "" or len(x) > 64:
                return False
            ps = x.split(".")
            if len(ps) < 2:
                return False
            for q in ps:
                if q == "":
                    return False
                if any(ch < "0" or ch > "9" for ch in q):
                    return False
                if len(q) > 1 and q[0] == "0":
                    return False
            if ps[0] not in ("0", "1", "2"):
                return False
            if ps[0] in ("0", "1") and int(ps[1]) > 39:
                return False
            return True

        ids = []
        groups = {"MR": [], "SS": [], "DL": [], "PI": []}
        for rep in p.split("~"):
            if rep == "":
                return u.inv(tid, "BAD_REPEAT")
            cs = rep.split("^")
            if len(cs) != 5:
                return u.inv(tid, "BAD_COMPONENT")
            idc, cd, scheme, auth, tc = cs
            if idc == "" or len(idc) > 80:
                return u.inv(tid, "BAD_ID")
            if cd != "" and (len(cd) > 2 or any(ch < "0" or ch > "9" for ch in cd)):
                return u.inv(tid, "BAD_CHECK_DIGIT")
            if len(scheme) > 40:
                return u.inv(tid, "BAD_SCHEME")
            if not oid_ok2(auth):
                return u.inv(tid, "BAD_OID")
            if tc not in ("MR", "SS", "DL", "PI"):
                return u.inv(tid, "BAD_TYPE")
            ids.append({"id": idc, "check_digit": cd, "scheme": scheme, "authority": auth, "type": tc})
            groups[tc].append(idc)
        return {"task_id": tid, "status": "valid", "identifiers": ids, "groups": groups, "count": len(ids)}

    def fn_check_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("before", "after")
        miss = []
        for k in req:
            if k not in d or d[k] is None:
                miss.append(k)
            elif isinstance(d[k], str) and d[k] == "":
                miss.append(k)
        if miss:
            return u.need(tid, miss)

        def parse_msg2(m):
            if not isinstance(m, str) or m == "":
                return None
            t = m.replace("\r\n", "\r").replace("\n", "\r")
            lines = []
            for ln in t.split("\r"):
                if ln != "":
                    lines.append(ln)
            if len(lines) == 0 or not lines[0].startswith("MSH|"):
                return None
            out = {}
            for ln in lines:
                parts = ln.split("|")
                seg = parts[0]
                if seg in ("PID", "OBX", "NTE"):
                    out.setdefault(seg, []).append(parts[1:])
            return out

        bs = parse_msg2(d["before"])
        as_ = parse_msg2(d["after"])
        if bs is None or as_ is None:
            return u.inv(tid, "BAD_MESSAGE")
        diffs = []
        truncated = False
        dropped = False
        for seg in ("PID", "OBX", "NTE"):
            bl = bs.get(seg, [])
            al = as_.get(seg, [])
            for i, bf in enumerate(bl):
                if i >= len(al):
                    diffs.append({"segment": seg, "occurrence": i + 1, "field": "SEGMENT", "before": "present", "after": "missing"})
                    truncated = True
                    continue
                af = al[i]
                for j, bv in enumerate(bf):
                    av = af[j] if j < len(af) else ""
                    if av == bv:
                        continue
                    rb = len(bv.split("~")) if bv != "" else 0
                    ra = len(av.split("~")) if av != "" else 0
                    lost_rep = (bv.count("~") > 0) and (rb > ra)
                    lost_len = (j >= len(af)) or (len(av) < len(bv))
                    if lost_rep or lost_len:
                        diffs.append({"segment": seg, "occurrence": i + 1, "field": j + 1, "before": bv, "after": av})
                        truncated = True
                        if lost_rep:
                            dropped = True
        return {"task_id": tid, "status": "valid", "truncated": truncated, "dropped_repeats": dropped, "diffs": diffs}

    CHECK_FNS = {
        "med-hl7v2-orm-oml-order-control": fn_check_orm,
        "med-hl7v2-oru-obx-typed-normalize": fn_check_obx,
        "med-hl7v2-oru-to-flat-obx-csv": fn_check_flat,
        "med-hl7v2-pid3-cx-assigning-auth": fn_check_pid3,
        "med-hl7v2-pipe-truncation-diff": fn_check_diff,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "elisa_cutoff": "med-lab-elisa-cutoff-index-flag",
        "lal_ppc": "med-lab-endotoxin-lal-ppc-recovery",
        "ep17_lob": "med-lab-ep17-lob-lod-loq-calc",
        "ep5_anova": "med-lab-ep5-precision-cv-anova",
        "freezer_low": "med-lab-freezer-ultralow-excursion",
    }

    def fn_check_elisa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need_keys = ("mode", "sample_od", "offset_milli")
        absent = [k for k in need_keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        kind = d.get("mode")
        if kind != "nc_plus_const" and kind != "calibrator_mean":
            return u.inv(tid, "invalid_input")
        if not isinstance(kind, str):
            return u.inv(tid, "invalid_input")
        s_od = u.int_in(d.get("sample_od"), 0, 1000000)
        off = u.int_in(d.get("offset_milli"), 0, 1000000)
        if s_od is None or off is None:
            return u.inv(tid, "invalid_input")
        values = []
        if d.get("od_values_csv") is not None:
            raw = d.get("od_values_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            table = u.parse_csv(raw, ("od_milli",), max_rows=50)
            if table is None or not isinstance(table, list) or not (1 <= len(table) <= 50):
                return u.inv(tid, "invalid_input")
            for line in table:
                if not isinstance(line, (list, tuple)) or len(line) != 1:
                    return u.inv(tid, "invalid_input")
                val = u.csv_int(line[0], 0, 1000000)
                if val is None:
                    return u.inv(tid, "invalid_input")
                values.append(val)
        else:
            seq = d.get("od_values")
            if not isinstance(seq, list) or not (1 <= len(seq) <= 50):
                return u.inv(tid, "invalid_input")
            for item in seq:
                val = u.int_in(item, 0, 1000000)
                if val is None:
                    return u.inv(tid, "invalid_input")
                values.append(val)
        acc = 0
        for val in values:
            acc += val
        avg = u.div_he(acc, len(values))
        cut = avg + off if kind == "nc_plus_const" else avg
        if cut <= 0:
            return u.inv(tid, "invalid_input")
        ratio = u.div_he(s_od * 1000, cut)
        if ratio >= 1000:
            label = "Reactive"
        elif ratio >= 800:
            label = "Equivocal"
        else:
            label = "Non-Reactive"
        return {"task_id": tid, "status": "valid", "cutoff_milli": cut, "index_permille": ratio, "flag": label}

    def fn_check_lal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need_keys = ("sample_eu_milli", "ppc_expected_milli", "dilution", "mvd")
        absent = [k for k in need_keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        samp = u.int_in(d.get("sample_eu_milli"), 0, 100000000)
        expc = u.int_in(d.get("ppc_expected_milli"), 1, 100000000)
        dil = u.int_in(d.get("dilution"), 1, 1000000)
        mvd = u.int_in(d.get("mvd"), 1, 1000000)
        if samp is None or expc is None or dil is None or mvd is None:
            return u.inv(tid, "invalid_input")
        wells = []
        raw = d.get("ppc_wells_csv")
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            table = u.parse_csv(raw, ("eu_milli",), max_rows=50)
            if table is None or not isinstance(table, list) or not (1 <= len(table) <= 50):
                return u.inv(tid, "invalid_input")
            for line in table:
                if not isinstance(line, (list, tuple)) or len(line) != 1:
                    return u.inv(tid, "invalid_input")
                val = u.csv_int(line[0], 0, 100000000)
                if val is None:
                    return u.inv(tid, "invalid_input")
                wells.append(val)
        else:
            seq = d.get("ppc_wells")
            if not isinstance(seq, list) or not (1 <= len(seq) <= 50):
                return u.inv(tid, "invalid_input")
            for item in seq:
                val = u.int_in(item, 0, 100000000)
                if val is None:
                    return u.inv(tid, "invalid_input")
                wells.append(val)
        acc = 0
        for val in wells:
            acc += val
        avg = u.div_he(acc, len(wells))
        rec = u.div_he(avg * 1000, expc)
        return {"task_id": tid, "status": "valid", "mean_ppc_eu_milli": avg, "recovery_permille": rec, "ppc_valid": 500 <= rec <= 2000, "mvd_ok": dil <= mvd}

    def fn_check_ep17(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need_keys = ("blank_reps", "low_reps", "target_cv_permille")
        absent = [k for k in need_keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        target = u.int_in(d.get("target_cv_permille"), 1, 10000)
        if target is None:
            return u.inv(tid, "invalid_input")
        blank = d.get("blank_reps")
        low = d.get("low_reps")
        if not isinstance(blank, list) or not (2 <= len(blank) <= 100):
            return u.inv(tid, "invalid_input")
        if not isinstance(low, list) or not (2 <= len(low) <= 100):
            return u.inv(tid, "invalid_input")
        bvals = []
        for item in blank:
            val = u.int_in(item, 0, 100000000)
            if val is None:
                return u.inv(tid, "invalid_input")
            bvals.append(val)
        lvals = []
        for item in low:
            val = u.int_in(item, 0, 100000000)
            if val is None:
                return u.inv(tid, "invalid_input")
            lvals.append(val)
        nb = len(bvals)
        sb = 0
        qb = 0
        for val in bvals:
            sb += val
            qb += val * val
        nbl = nb * qb - sb * sb
        if nbl < 0:
            nbl = 0
        sdb = math.isqrt(u.div_he(nbl * 1000000, nb * (nb - 1)))
        nl = len(lvals)
        sl = 0
        ql = 0
        for val in lvals:
            sl += val
            ql += val * val
        nll = nl * ql - sl * sl
        if nll < 0:
            nll = 0
        sdl = math.isqrt(u.div_he(nll * 1000000, nl * (nl - 1)))
        lob = u.div_he(sb, nb) + u.div_he(1645 * sdb, 1000000)
        lod = lob + u.div_he(1645 * sdl, 1000000)
        loq = max(lod, u.div_he(sdl, target))
        return {"task_id": tid, "status": "valid", "lob_milli": lob, "lod_milli": lod, "loq_milli": loq, "blank_sd_micro": sdb, "low_sd_micro": sdl}

    def fn_check_ep5(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need_keys = ("run_matrix", "claim_cv_permille")
        absent = [k for k in need_keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        claim = u.int_in(d.get("claim_cv_permille"), 1, 10000)
        if claim is None:
            return u.inv(tid, "invalid_input")
        mat = d.get("run_matrix")
        if not isinstance(mat, list) or not (2 <= len(mat) <= 10):
            return u.inv(tid, "invalid_input")
        data = []
        n = None
        for row in mat:
            if not isinstance(row, list) or not (2 <= len(row) <= 20):
                return u.inv(tid, "invalid_input")
            if n is None:
                n = len(row)
            elif len(row) != n:
                return u.inv(tid, "invalid_input")
            vals = []
            for x in row:
                y = u.int_in(x, 0, 1000000)
                if y is None:
                    return u.inv(tid, "invalid_input")
                vals.append(y)
            data.append(vals)
        k = len(data)
        total = 0
        sq = 0
        day_sq = 0
        for vals in data:
            s = 0
            for x in vals:
                total += x
                sq += x * x
                s += x
            day_sq += s * s
        mean = u.div_he(total, k * n)
        if mean <= 0:
            return u.inv(tid, "invalid_input")
        wn = n * sq - day_sq
        bn = k * day_sq - total * total
        if wn < 0:
            wn = 0
        if bn < 0:
            bn = 0
        vw = u.div_he(wn * 1000000, n * k * (n - 1))
        mb = u.div_he(bn * 1000000, k * n * (k - 1))
        delta = mb - vw
        if delta < 0:
            delta = 0
        vb = u.div_he(delta, n)
        vt = vw + vb
        s_w = math.isqrt(vw)
        s_t = math.isqrt(vt)
        c_w = u.div_he(s_w, mean)
        c_t = u.div_he(s_t, mean)
        return {"task_id": tid, "status": "valid", "repeatability_sd_micro": s_w, "repeatability_cv_permille": c_w, "total_sd_micro": s_t, "total_cv_permille": c_t, "meets_claim": c_t <= claim}

    def fn_check_freezer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        need_keys = ("unit_id", "interval_minutes", "cap_signed")
        absent = [k for k in need_keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, absent)
        uid = u.str_id(d.get("unit_id"))
        interval = u.int_in(d.get("interval_minutes"), 1, 1440)
        signed = d.get("cap_signed")
        if uid is None or interval is None or not isinstance(signed, bool):
            return u.inv(tid, "invalid_input")
        temps = []
        doors = []
        raw = d.get("readings_csv")
        if raw is not None:
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            table = u.parse_csv(raw, ("temp_centi", "door_open"), max_rows=50)
            if table is None or not isinstance(table, list) or not (1 <= len(table) <= 50):
                return u.inv(tid, "invalid_input")
            for line in table:
                if not isinstance(line, (list, tuple)) or len(line) != 2:
                    return u.inv(tid, "invalid_input")
                t = u.csv_int(line[0], -30000, 10000)
                b = u.csv_bool(line[1])
                if t is None or b is None:
                    return u.inv(tid, "invalid_input")
                temps.append(t)
                doors.append(b)
        else:
            seq = d.get("readings")
            if not isinstance(seq, list) or not (1 <= len(seq) <= 50):
                return u.inv(tid, "invalid_input")
            for item in seq:
                t = u.int_in(item, -30000, 10000)
                if t is None:
                    return u.inv(tid, "invalid_input")
                temps.append(t)
                doors.append(False)
        acc = 0
        lo = temps[0]
        hi = temps[0]
        for t in temps:
            acc += t
            if t < lo:
                lo = t
            if t > hi:
                hi = t
        avg = u.div_he(acc, len(temps))
        minutes = 0
        spikes = 0
        for i in range(len(temps)):
            if temps[i] > -7000:
                minutes += interval
            if doors[i] or temps[i] > -4000:
                spikes += 1
        alarm = hi > -7000
        return {"task_id": tid, "status": "valid", "min_centi": lo, "max_centi": hi, "mean_centi": avg, "excursion_minutes": minutes, "door_spikes": spikes, "alarm": alarm, "cap_ok": signed and not alarm}

    CHECK_FNS = {
        "med-lab-elisa-cutoff-index-flag": fn_check_elisa,
        "med-lab-endotoxin-lal-ppc-recovery": fn_check_lal,
        "med-lab-ep17-lob-lod-loq-calc": fn_check_ep17,
        "med-lab-ep5-precision-cv-anova": fn_check_ep5,
        "med-lab-freezer-ultralow-excursion": fn_check_freezer,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "FHIR R4 ConceptMap group/element equivalence mapping table coverage audit": "med-fhir-conceptmap-translate-check",
  "FHIR R4 Condition + AllergyIntolerance US Core status-invariant validator": "med-fhir-condition-allergy-invariant",
  "FHIR R4 Consent & Provenance target-reference, agent & timestamp audit": "med-fhir-consent-provenance-audit",
  "FHIR R4 Coverage & CoverageEligibilityResponse to 271 benefit matrix": "med-fhir-coverage-eligibility-map",
  "Da Vinci PAS $submit prior-auth FHIR Claim/Bundle vs X12 278 parity": "med-fhir-da-vinci-crd-dtr-pas-check",
  "FHIR resource JSON custom/standard extension URL & value[x] type lint": "med-fhir-extension-url-canonical",
  "FHIR Patient/$everything Bundle orphan-resource & compartment leak scanner": "med-fhir-graph-patient-everything",
  "FHIR R4 Immunization resource US Core CVX/MVX/lot/expiration validator": "med-fhir-immunization-cdc-profile",
  "FHIR DEQM MeasureReport JSON population counts (IP/Denom/Excl/Numer) tie": "med-fhir-measure-report-deqm-tie",
  "FHIR R4 MedicationRequest + Dispense + Admin RxNorm & dosage timing lint": "med-fhir-medicationrequest-dosage",
  "HL7 v2 ORM^O01 / OML^O21 lab order ORC-1 control & placer-filler sync": "med-hl7v2-orm-oml-order-control",
  "HL7 v2 ORU^R01 OBX typed values (NM/SN/CE/CWE/TX) & abnormal flag JSON": "med-hl7v2-oru-obx-typed-normalize",
  "HL7 v2 ORU^R01 message stream to flat patient-order-observation CSV": "med-hl7v2-oru-to-flat-obx-csv",
  "HL7 v2 PID-3 repeating CX identifier list disambiguator & OID check": "med-hl7v2-pid3-cx-assigning-auth",
  "HL7 v2 message interface transform input vs output field-loss detector": "med-hl7v2-pipe-truncation-diff",
  "Qualitative/semiquantitative ELISA assay OD CSV to S/CO index & equivocal": "med-lab-elisa-cutoff-index-flag",
  "LAL kinetic bacterial-endotoxin assay CSV to EU/mL & 50-200% PPC spike": "med-lab-endotoxin-lal-ppc-recovery",
  "CLSI EP17 blank & low-concentration replicate matrix to LoB, LoD & LoQ": "med-lab-ep17-lob-lod-loq-calc",
  "CLSI EP5/EP15 5x5 replicate precision matrix to within-run & total CV%": "med-lab-ep5-precision-cv-anova",
  "Ultra-low -80C freezer & LN2 sensor CSV to min/max/mean & alarm duration": "med-lab-freezer-ultralow-excursion"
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
        return ["FIX: wrong workflow for this heading. Re-read the title and pick the right row."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY minified one-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY minified one-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as one JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve one \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep one pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        if isinstance(raw_input, str):
            _quoted_memo = False
            _plain_memo = False
            for _ln in raw_input.replace("\r\n", "\n").split("\n"):
                if _ln.startswith("- ") and ": " in _ln:
                    _k, _v = _ln[2:].split(": ", 1)
                    _v = _v.strip()
                    if len(_v) >= 2 and _v.startswith('"') and _v.endswith('"'):
                        _quoted_memo = True
                    elif _v not in ("true", "false", "null") and not _v.startswith(("[", "{")) and not (("0" <= _v[:1] <= "9") or (_v.startswith("-") and "0" <= _v[1:2] <= "9")):
                        _plain_memo = True
            if _quoted_memo:
                hints.append('Memo bullets wrapped in double quotes (e.g. - key: "12345") must become ONE bare JSON string (e.g. "key":"12345"); NEVER include escaped quotes or backslashes.')
            if _plain_memo:
                hints.append('Plain unquoted words in the memo stay JSON strings; only literal true/false/null become booleans/null.')
        hints.append("Start your reply with '{' and end with '}'. Minified one-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
