#!/usr/bin/env python3
"""Deterministic renderer for med-fhir-conceptmap-translate-check."""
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
import sys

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

    def fn_render_conceptmap(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            missing = []
            for k in ("elements",):
                if k not in d:
                    missing.append(k)
                else:
                    v = d.get(k)
                    if v is None or v == "" or v == [] or v == {}:
                        missing.append(k)
            if missing:
                return u.need(tid, sorted(missing))
            elems = d.get("elements")
            if not isinstance(elems, list):
                return u.inv(tid, "invalid_input")
            allowed = ("equivalent", "relatedto", "wider", "narrower", "unmatched")
            cmap = {}
            n_map = 0
            for e in elems:
                if not isinstance(e, dict):
                    return u.inv(tid, "invalid_input")
                code = u.str_id(e.get("code"))
                if code is None:
                    return u.inv(tid, "invalid_input")
                eq = e.get("equivalence")
                if not isinstance(eq, str) or eq not in allowed:
                    return u.inv(tid, "bad_equiv")
                tg = e.get("targets")
                if not isinstance(tg, list):
                    return u.inv(tid, "invalid_input")
                if len(tg) == 0:
                    if eq != "unmatched":
                        return u.inv(tid, "invalid_input")
                else:
                    if eq == "unmatched":
                        return u.inv(tid, "invalid_input")
                    for x in tg:
                        if u.str_id(x) is None:
                            return u.inv(tid, "invalid_input")
                amb = e.get("ambiguous", False)
                if not isinstance(amb, bool):
                    return u.inv(tid, "invalid_input")
                if len(tg) > 1 and not amb:
                    return u.inv(tid, "ambiguous_unflagged")
                cmap[code] = [x for x in tg if isinstance(x, str)]
                n_map += len(tg)
            tr = d.get("translations", [])
            if tr is None:
                tr = []
            if not isinstance(tr, list):
                return u.inv(tid, "invalid_input")
            for t in tr:
                if not isinstance(t, dict):
                    return u.inv(tid, "invalid_input")
                c = u.str_id(t.get("code"))
                x = u.str_id(t.get("target"))
                if c is None or x is None:
                    return u.inv(tid, "invalid_input")
                if c not in cmap or x not in cmap[c]:
                    return u.inv(tid, "translation_miss")
            return {"task_id": tid, "status": "valid", "elements": len(elems), "mappings": n_map, "translations": len(tr)}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_render_condition_allergy(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            missing = []
            for k in ("conditions", "allergies"):
                if k not in d:
                    missing.append(k)
                else:
                    v = d.get(k)
                    if v is None or v == "" or v == [] or v == {}:
                        missing.append(k)
            if missing:
                return u.need(tid, sorted(missing))
            conds = d.get("conditions")
            algs = d.get("allergies")
            if not isinstance(conds, list) or not isinstance(algs, list):
                return u.inv(tid, "invalid_input")
            cstat = ("active", "recurrence", "relapse", "inactive", "remission", "resolved")
            for c in conds:
                if not isinstance(c, dict):
                    return u.inv(tid, "invalid_input")
                cs = c.get("clinicalStatus")
                if not isinstance(cs, str) or cs not in cstat:
                    return u.inv(tid, "bad_condition")
                ab = c.get("abatement")
                if not isinstance(ab, bool):
                    return u.inv(tid, "invalid_input")
                if ab and cs not in ("inactive", "remission", "resolved"):
                    return u.inv(tid, "abatement_mismatch")
                on = u.parse_date(c.get("onset"))
                rd = u.parse_date(c.get("recordedDate"))
                if on is None or rd is None:
                    return u.inv(tid, "bad_date")
                if on > rd:
                    return u.inv(tid, "onset_after_recorded")
            vstat = ("unconfirmed", "confirmed", "refuted", "entered-in-error")
            for a in algs:
                if not isinstance(a, dict):
                    return u.inv(tid, "invalid_input")
                vs = a.get("verificationStatus")
                if not isinstance(vs, str) or vs not in vstat:
                    return u.inv(tid, "bad_allergy")
                cs = a.get("clinicalStatus")
                if vs == "entered-in-error":
                    if cs is not None and cs != "":
                        return u.inv(tid, "allergy_invariant")
                else:
                    if not isinstance(cs, str) or cs not in ("active", "inactive", "resolved"):
                        return u.inv(tid, "bad_allergy")
            return {"task_id": tid, "status": "valid", "conditions": len(conds), "allergies": len(algs)}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_render_consent_prov(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            missing = []
            for k in ("consents", "provenances"):
                if k not in d:
                    missing.append(k)
                else:
                    v = d.get(k)
                    if v is None or v == "" or v == [] or v == {}:
                        missing.append(k)
            if missing:
                return u.need(tid, sorted(missing))
            cons = d.get("consents")
            provs = d.get("provenances")
            if not isinstance(cons, list) or not isinstance(provs, list):
                return u.inv(tid, "invalid_input")
            stats = ("draft", "proposed", "active", "rejected", "inactive", "entered-in-error")
            ids = []
            for c in cons:
                if not isinstance(c, dict):
                    return u.inv(tid, "invalid_input")
                cid = u.str_id(c.get("id"))
                if cid is None:
                    return u.inv(tid, "invalid_input")
                st = c.get("status")
                if not isinstance(st, str) or st not in stats:
                    return u.inv(tid, "bad_consent")
                sc = u.str_id(c.get("scope"))
                cat = u.str_id(c.get("category"))
                if sc is None or cat is None:
                    return u.inv(tid, "invalid_input")
                sd = u.parse_date(c.get("start"))
                ed = u.parse_date(c.get("end"))
                if sd is None or ed is None:
                    return u.inv(tid, "bad_date")
                if sd > ed:
                    return u.inv(tid, "bad_period")
                ids.append(cid)
            roles = ("author", "enterer", "verifier", "attester", "custodian", "assembler")
            for p in provs:
                if not isinstance(p, dict):
                    return u.inv(tid, "invalid_input")
                tg = p.get("target")
                if not isinstance(tg, str):
                    return u.inv(tid, "invalid_input")
                rk = tg[8:] if tg.startswith("Consent/") else tg
                if u.str_id(rk) is None:
                    return u.inv(tid, "invalid_input")
                if rk not in ids:
                    return u.inv(tid, "unresolved_target")
                ts = p.get("recorded")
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
                rl = p.get("role")
                if not isinstance(rl, str) or rl not in roles:
                    return u.inv(tid, "bad_role")
            return {"task_id": tid, "status": "valid", "consents": len(cons), "provenances": len(provs)}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_render_coverage_elig(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            missing = []
            for k in ("coverage", "response"):
                if k not in d:
                    missing.append(k)
                else:
                    v = d.get(k)
                    if v is None or v == "" or v == [] or v == {}:
                        missing.append(k)
            if missing:
                return u.need(tid, sorted(missing))
            cov = d.get("coverage")
            resp = d.get("response")
            if not isinstance(cov, dict) or not isinstance(resp, dict):
                return u.inv(tid, "invalid_input")
            if u.str_id(cov.get("subscriberId")) is None:
                return u.inv(tid, "invalid_input")
            pay = cov.get("payor")
            if not isinstance(pay, str) or "/" not in pay:
                return u.inv(tid, "bad_payor")
            pref, pid = pay.split("/", 1)
            if pref not in ("Organization", "Patient") or u.str_id(pid) is None:
                return u.inv(tid, "bad_payor")
            sd = u.parse_date(cov.get("start"))
            ed = u.parse_date(cov.get("end"))
            if sd is None or ed is None:
                return u.inv(tid, "bad_date")
            if sd > ed:
                return u.inv(tid, "bad_period")
            cls = cov.get("classes")
            if not isinstance(cls, list) or not cls:
                return u.inv(tid, "bad_class")
            seen = []
            for c in cls:
                if not isinstance(c, dict):
                    return u.inv(tid, "invalid_input")
                ct = c.get("type")
                if not isinstance(ct, str) or ct not in ("group", "plan"):
                    return u.inv(tid, "bad_class")
                if u.str_id(c.get("value")) is None:
                    return u.inv(tid, "bad_class")
                if ct in seen:
                    return u.inv(tid, "bad_class")
                seen.append(ct)
            if "group" not in seen or "plan" not in seen:
                return u.inv(tid, "bad_class")
            items = resp.get("items")
            if not isinstance(items, list):
                return u.inv(tid, "invalid_input")
            cats = ("medical", "dental", "vision", "pharmacy")
            total = 0
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "invalid_input")
                cat = it.get("category")
                if not isinstance(cat, str) or cat not in cats:
                    return u.inv(tid, "bad_benefit")
                ben = u.int_in(it.get("benefit"), 0, 1000000000)
                if ben is None:
                    return u.inv(tid, "bad_benefit")
                total += ben
            return {"task_id": tid, "status": "valid", "items": len(items), "total": total}
        except Exception:
            return u.inv(tid, "invalid_input")

    def fn_render_pas_parity(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "invalid_input")
            missing = []
            for k in ("claim", "x278"):
                if k not in d:
                    missing.append(k)
                else:
                    v = d.get(k)
                    if v is None or v == "" or v == [] or v == {}:
                        missing.append(k)
            if missing:
                return u.need(tid, sorted(missing))
            claim = d.get("claim")
            x = d.get("x278")
            if not isinstance(claim, dict) or not isinstance(x, dict):
                return u.inv(tid, "invalid_input")
            if claim.get("use") != "preauthorization":
                return u.inv(tid, "bad_use")
            code = claim.get("code")
            if not isinstance(code, str) or len(code) != 5:
                return u.inv(tid, "bad_code")
            if code.isascii() and code.isdigit():
                pass
            elif code[0].isascii() and code[0].isalpha() and code[0].isupper() and (code[1:].isascii() and code[1:].isdigit()):
                pass
            else:
                return u.inv(tid, "bad_code")
            info = claim.get("info")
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
            tot = u.int_in(claim.get("total"), 0, 1000000000)
            if tot is None:
                return u.inv(tid, "bad_total")
            xc = x.get("code")
            xt = u.int_in(x.get("total"), 0, 1000000000)
            xr = x.get("refs")
            if not isinstance(xc, str) or xt is None or not isinstance(xr, list):
                return u.inv(tid, "invalid_input")
            if xc != code or xt != tot:
                return u.inv(tid, "parity_mismatch")
            xrefs = []
            for r in xr:
                if not isinstance(r, str):
                    return u.inv(tid, "invalid_input")
                xrefs.append(r)
            if sorted(refs) != sorted(xrefs):
                return u.inv(tid, "parity_mismatch")
            return {"task_id": tid, "status": "valid", "refs": len(refs), "total": tot}
        except Exception:
            return u.inv(tid, "invalid_input")

    RENDER_FNS = {
        "med-fhir-conceptmap-translate-check": fn_render_conceptmap,
        "med-fhir-condition-allergy-invariant": fn_render_condition_allergy,
        "med-fhir-consent-provenance-audit": fn_render_consent_prov,
        "med-fhir-coverage-eligibility-map": fn_render_coverage_elig,
        "med-fhir-da-vinci-crd-dtr-pas-check": fn_render_pas_parity,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ext_url": "med-fhir-extension-url-canonical",
        "patient_leak": "med-fhir-graph-patient-everything",
        "imm_profile": "med-fhir-immunization-cdc-profile",
        "deqm_tie": "med-fhir-measure-report-deqm-tie",
        "medreq_dosage": "med-fhir-medicationrequest-dosage",
    }

    def fn_ext(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        for k in d:
            if k not in ("extensions",):
                return u.inv(tid, "BAD_FIELD")
        if "extensions" not in d or d.get("extensions") is None:
            return u.need(tid, ["extensions"])
        exts = d["extensions"]
        if not isinstance(exts, list) or len(exts) == 0 or len(exts) > 50:
            return u.inv(tid, "BAD_EXT")
        prim = {
            "valueString": "str",
            "valueCode": "str",
            "valueUri": "str",
            "valueBoolean": "bool",
            "valueInteger": "int",
            "valueDecimal": "num",
            "valueDate": "str",
            "valueDateTime": "str",
        }
        for item in exts:
            if not isinstance(item, dict):
                return u.inv(tid, "BAD_EXT")
            url = item.get("url")
            if not isinstance(url, str) or len(url) == 0 or len(url) > 200:
                return u.inv(tid, "BAD_URL")
            if not (url.startswith("http://") or url.startswith("https://") or url.startswith("urn:")):
                return u.inv(tid, "BAD_URL")
            for ch in url:
                if ch.isspace():
                    return u.inv(tid, "BAD_URL")
            has_sub = "extension" in item and item.get("extension") is not None
            sub = item.get("extension")
            if has_sub:
                if not isinstance(sub, list) or len(sub) == 0:
                    return u.inv(tid, "BAD_SUBEXT")
                for se in sub:
                    if not isinstance(se, dict):
                        return u.inv(tid, "BAD_SUBEXT")
            valkeys = []
            for k in item:
                if isinstance(k, str) and k.startswith("value"):
                    valkeys.append(k)
            if len(valkeys) > 1:
                return u.inv(tid, "XOR")
            if has_sub and len(valkeys) > 0:
                return u.inv(tid, "XOR")
            if not has_sub and len(valkeys) == 0:
                return u.inv(tid, "XOR")
            if len(valkeys) == 1:
                vk = valkeys[0]
                if vk not in prim:
                    return u.inv(tid, "BAD_VALUE")
                vv = item.get(vk)
                kind = prim[vk]
                if kind == "str":
                    if not isinstance(vv, str) or len(vv) == 0 or len(vv) > 200:
                        return u.inv(tid, "BAD_VALUE")
                elif kind == "bool":
                    if type(vv) is not bool:
                        return u.inv(tid, "BAD_VALUE")
                elif kind == "int":
                    if u.int_in(vv, -1000000000, 1000000000) is None:
                        return u.inv(tid, "BAD_VALUE")
                else:
                    if type(vv) is int:
                        if vv < -1000000000 or vv > 1000000000:
                            return u.inv(tid, "BAD_VALUE")
                    elif isinstance(vv, str):
                        if len(vv) == 0 or len(vv) > 40:
                            return u.inv(tid, "BAD_VALUE")
                    else:
                        return u.inv(tid, "BAD_VALUE")
        return {"task_id": tid, "status": "valid", "count": len(exts)}

    def fn_pat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        for k in d:
            if k not in ("patient", "entries"):
                return u.inv(tid, "BAD_FIELD")
        missing = []
        for f in ("patient", "entries"):
            if f not in d or d.get(f) is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        pid = u.str_id(d["patient"])
        if pid is None:
            return u.inv(tid, "BAD_PATIENT")
        entries = d["entries"]
        if not isinstance(entries, list) or len(entries) > 500:
            return u.inv(tid, "BAD_ENTRIES")
        for e in entries:
            if not isinstance(e, dict):
                return u.inv(tid, "BAD_ENTRY")
            ep = u.str_id(e.get("patient"))
            if ep is None:
                return u.inv(tid, "BAD_ENTRY")
            if ep != pid:
                return u.inv(tid, "LEAK")
        return {"task_id": tid, "status": "valid", "count": len(entries)}

    def fn_imm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        allowed = ("status", "cvx", "occurrence", "birth", "lot", "expiration", "primary_source")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "BAD_FIELD")
        missing = []
        for f in allowed:
            if f not in d or d.get(f) is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        status = d["status"]
        if not isinstance(status, str) or status not in ("completed", "entered-in-error", "not-done"):
            return u.inv(tid, "BAD_STATUS")
        cvx = d["cvx"]
        if not isinstance(cvx, str) or len(cvx) == 0 or len(cvx) > 4:
            return u.inv(tid, "BAD_CVX")
        for ch in cvx:
            if ch < "0" or ch > "9":
                return u.inv(tid, "BAD_CVX")
        occ = u.parse_date(d["occurrence"])
        birth = u.parse_date(d["birth"])
        if occ is None or birth is None:
            return u.inv(tid, "BAD_DATE")
        if occ < birth:
            return u.inv(tid, "DATE_ORDER")
        lot = d["lot"]
        if not isinstance(lot, str) or len(lot) == 0 or len(lot) > 80:
            return u.inv(tid, "BAD_LOT")
        exp = d["expiration"]
        if not isinstance(exp, str):
            return u.inv(tid, "BAD_EXP")
        if u.parse_date(exp) is None:
            return u.inv(tid, "BAD_EXP")
        if type(d["primary_source"]) is not bool:
            return u.inv(tid, "BAD_BOOL")
        return {"task_id": tid, "status": "valid"}

    def fn_deqm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        allowed = ("populations", "measure_score_ppm")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "BAD_FIELD")
        missing = [f for f in allowed if f not in d or d.get(f) is None]
        if missing:
            return u.need(tid, missing)
        pops = d["populations"]
        score = u.int_in(d["measure_score_ppm"], 0, 1000000000)
        if not isinstance(pops, list) or len(pops) != 4 or score is None:
            return u.inv(tid, "BAD_POP")
        counts = {}
        valid_codes = ("initial-population", "denominator", "denominator-exclusion", "numerator")
        for row in pops:
            if not isinstance(row, dict):
                return u.inv(tid, "BAD_POP")
            code = row.get("code")
            cnt = u.int_in(row.get("count"), 0, 1000000000)
            if not isinstance(code, str) or code not in valid_codes or code in counts or cnt is None:
                return u.inv(tid, "BAD_POP")
            counts[code] = cnt
        initial = counts["initial-population"]
        den = counts["denominator"]
        excl = counts["denominator-exclusion"]
        num = counts["numerator"]
        if not (num <= den <= initial):
            return u.inv(tid, "POP_MATH")
        if excl > den:
            return u.inv(tid, "EXCL_MATH")
        eff = den - excl
        if num > eff:
            return u.inv(tid, "EXCL_MATH")
        expected = 0 if eff == 0 else u.div_he(num * 1000000, eff)
        if score != expected:
            return u.inv(tid, "SCORE_MISMATCH")
        return {"task_id": tid, "status": "valid", "effective": eff, "score_ppm": expected}

    def fn_med(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_INPUT")
        allowed = ("intent", "status", "rxnorm", "timing_start", "timing_end", "dispense")
        for k in d:
            if k not in allowed:
                return u.inv(tid, "BAD_FIELD")
        missing = []
        for f in allowed:
            if f not in d or d.get(f) is None:
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        intent = d["intent"]
        if not isinstance(intent, str) or intent not in ("proposal", "plan", "order", "original-order", "reflex-order", "filler-order", "instance-order", "option"):
            return u.inv(tid, "BAD_INTENT")
        status = d["status"]
        if not isinstance(status, str) or status not in ("active", "on-hold", "cancelled", "completed", "entered-in-error", "stopped", "draft", "unknown"):
            return u.inv(tid, "BAD_STATUS")
        rx = d["rxnorm"]
        if not isinstance(rx, str) or len(rx) == 0 or len(rx) > 8:
            return u.inv(tid, "BAD_RXNORM")
        for ch in rx:
            if ch < "0" or ch > "9":
                return u.inv(tid, "BAD_RXNORM")
        start = u.int_in(d["timing_start"], 0, 1000000000)
        end = u.int_in(d["timing_end"], 0, 1000000000)
        disp = u.int_in(d["dispense"], 1, 1000000000)
        if start is None or end is None or disp is None:
            return u.inv(tid, "BAD_INT")
        if not (start < end):
            return u.inv(tid, "TIMING")
        return {"task_id": tid, "status": "valid", "duration": end - start}

    RENDER_FNS = {
        "med-fhir-extension-url-canonical": fn_ext,
        "med-fhir-graph-patient-everything": fn_pat,
        "med-fhir-immunization-cdc-profile": fn_imm,
        "med-fhir-measure-report-deqm-tie": fn_deqm,
        "med-fhir-medicationrequest-dosage": fn_med,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "orm_order_control": "med-hl7v2-orm-oml-order-control",
        "obx_typed_norm": "med-hl7v2-oru-obx-typed-normalize",
        "oru_flat_csv": "med-hl7v2-oru-to-flat-obx-csv",
        "pid3_cx_auth": "med-hl7v2-pid3-cx-assigning-auth",
        "pipe_trunc_diff": "med-hl7v2-pipe-truncation-diff",
    }

    def fn_render_orm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("order_control", "placer_order_number", "filler_order_number", "obr_code", "specimen")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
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
            ok = len(ob) == 5 and all("0" <= c <= "9" for c in ob)
        elif len(ps) == 2:
            a, b = ps
            ok = 1 <= len(a) <= 7 and all("0" <= c <= "9" for c in a) and len(b) == 1 and "0" <= b <= "9"
        if not ok:
            return u.inv(tid, "BAD_OBR_CODE")
        sp = u.str_id(d["specimen"], 80)
        if sp is None:
            return u.inv(tid, "BAD_SPECIMEN")
        return {"task_id": tid, "status": "valid", "order_control": oc, "placer_order_number": pl, "filler_order_number": fl, "obr_code": ob, "specimen": sp}

    def fn_render_obx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("value_type", "value", "units", "ref_range", "flag")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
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

        def canon_num(t):
            if not isinstance(t, str):
                return None
            t = t.strip()
            if not t:
                return None
            neg = False
            if t[0] == "-":
                neg = True
                t = t[1:]
            elif t[0] == "+":
                t = t[1:]
            if not t:
                return None
            if "." in t:
                if t.count(".") != 1:
                    return None
                ip, fp = t.split(".")
            else:
                ip, fp = t, None
            if not ip or not all("0" <= c <= "9" for c in ip):
                return None
            if fp is not None and (not fp or not all("0" <= c <= "9" for c in fp)):
                return None
            ip = ip.lstrip("0") or "0"
            out = ("-" if neg else "") + ip
            if fp is not None:
                out += "." + fp
            return out

        if vt == "NM":
            norm = canon_num(s)
            if norm is None:
                return u.inv(tid, "BAD_VALUE")
        elif vt == "SN":
            if s.startswith("<="):
                op, rest = "<=", s[2:]
            elif s.startswith(">="):
                op, rest = ">=", s[2:]
            elif s[0] in "<>=":
                op, rest = s[0], s[1:]
            else:
                return u.inv(tid, "BAD_VALUE")
            num = canon_num(rest)
            if num is None:
                return u.inv(tid, "BAD_VALUE")
            norm = op + num
        elif vt in ("CE", "CWE"):
            cs = s.split("^")
            if len(cs) > 6 or not cs[0].strip():
                return u.inv(tid, "BAD_VALUE")
            norm = s
        else:
            norm = s
        return {"task_id": tid, "status": "valid", "value_type": vt, "normalized": norm, "units": units, "ref_range": rr, "flag": flag, "abnormal": flag != "N"}

    def fn_render_flat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("msh10", "mrn")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
        if miss:
            return u.need(tid, miss)
        msh = u.str_id(d["msh10"], 80)
        if msh is None:
            return u.inv(tid, "BAD_MSH10")
        mrn = u.str_id(d["mrn"], 80)
        if mrn is None:
            return u.inv(tid, "BAD_MRN")
        if "obx" in d and d.get("obx") is not None:
            raw_rows = d["obx"]
            if not isinstance(raw_rows, list):
                return u.inv(tid, "BAD_OBX")
            rows = []
            for row in raw_rows:
                if not isinstance(row, list) or len(row) != 7:
                    return u.inv(tid, "BAD_OBX")
                if not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "BAD_OBX")
                rows.append(row)
        elif "obx_csv" in d and d.get("obx_csv") is not None:
            raw = d["obx_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "BAD_CSV")
            rows = u.parse_csv(raw, ("seq", "obr_code", "loinc", "value", "unit", "ref_range", "abnormal"), 50)
            if not isinstance(rows, list):
                return u.inv(tid, "BAD_CSV")
            for row in rows:
                if not isinstance(row, list) or len(row) != 7 or not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "BAD_CSV")
        else:
            return u.need(tid, ["obx"])
        if len(rows) == 0 or len(rows) > 50:
            return u.inv(tid, "BAD_OBX_COUNT")
        out = []
        for idx, row in enumerate(rows):
            seq = u.csv_int(row[0], 1, 50)
            if seq is None or seq != idx + 1:
                return u.inv(tid, "BAD_SEQ")
            ab = u.csv_bool(row[6])
            if ab is None:
                return u.inv(tid, "BAD_ABNORMAL")
            obr = row[1]
            ps = obr.split("-")
            ok = False
            if len(ps) == 1:
                ok = len(obr) == 5 and all("0" <= c <= "9" for c in obr)
            elif len(ps) == 2:
                a, b = ps
                ok = 1 <= len(a) <= 7 and all("0" <= c <= "9" for c in a) and len(b) == 1 and "0" <= b <= "9"
            if not ok:
                return u.inv(tid, "BAD_OBR_CODE")
            loinc = row[2]
            lp = loinc.split("-")
            if not (len(lp) == 2 and 1 <= len(lp[0]) <= 7 and all("0" <= c <= "9" for c in lp[0]) and len(lp[1]) == 1 and "0" <= lp[1] <= "9"):
                return u.inv(tid, "BAD_LOINC")
            val = row[3]
            if val == "" or len(val) > 200:
                return u.inv(tid, "BAD_VALUE")
            unit = row[4]
            ref = row[5]
            if len(unit) > 80 or len(ref) > 80:
                return u.inv(tid, "BAD_TEXT_CELL")
            out.append({"seq": seq, "obr_code": obr, "loinc": loinc, "value": val, "unit": unit, "ref_range": ref, "abnormal": ab})
        return {"task_id": tid, "status": "valid", "msh10": msh, "mrn": mrn, "count": len(out), "rows": out}

    def fn_render_pid3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        if "pid3" not in d or d["pid3"] is None or (isinstance(d["pid3"], str) and d["pid3"] == ""):
            return u.need(tid, ["pid3"])
        p = d["pid3"]
        if not isinstance(p, str) or len(p) > 500:
            return u.inv(tid, "BAD_PID3")

        def oid_ok(x):
            if not isinstance(x, str) or len(x) == 0 or len(x) > 64:
                return False
            ps = x.split(".")
            if len(ps) < 2:
                return False
            for q in ps:
                if len(q) == 0:
                    return False
                for ch in q:
                    if ch < "0" or ch > "9":
                        return False
                if len(q) > 1 and q[0] == "0":
                    return False
            if ps[0] not in ("0", "1", "2"):
                return False
            if ps[0] in ("0", "1") and int(ps[1]) > 39:
                return False
            return True

        reps = p.split("~")
        ids = []
        groups = {"MR": [], "SS": [], "DL": [], "PI": []}
        for rep in reps:
            if rep == "":
                return u.inv(tid, "BAD_REPEAT")
            cs = rep.split("^")
            if len(cs) != 5:
                return u.inv(tid, "BAD_COMPONENT")
            idc, cd, scheme, auth, tc = cs
            if idc == "" or len(idc) > 80:
                return u.inv(tid, "BAD_ID")
            if cd != "" and (len(cd) > 2 or not all("0" <= ch <= "9" for ch in cd)):
                return u.inv(tid, "BAD_CHECK_DIGIT")
            if len(scheme) > 40:
                return u.inv(tid, "BAD_SCHEME")
            if not oid_ok(auth):
                return u.inv(tid, "BAD_OID")
            if tc not in ("MR", "SS", "DL", "PI"):
                return u.inv(tid, "BAD_TYPE")
            ids.append({"id": idc, "check_digit": cd, "scheme": scheme, "authority": auth, "type": tc})
            groups[tc].append(idc)
        return {"task_id": tid, "status": "valid", "identifiers": ids, "groups": groups, "count": len(ids)}

    def fn_render_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PAYLOAD")
        req = ("before", "after")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k] == "")]
        if miss:
            return u.need(tid, miss)

        def parse_msg(m):
            if not isinstance(m, str) or m == "":
                return None
            t = m.replace("\r\n", "\r").replace("\n", "\r")
            lines = [ln for ln in t.split("\r") if ln != ""]
            if not lines or not lines[0].startswith("MSH|"):
                return None
            out = {}
            for ln in lines:
                parts = ln.split("|")
                seg = parts[0]
                if seg in ("PID", "OBX", "NTE"):
                    if seg not in out:
                        out[seg] = []
                    out[seg].append(parts[1:])
            return out

        bs = parse_msg(d["before"])
        as_ = parse_msg(d["after"])
        if bs is None or as_ is None:
            return u.inv(tid, "BAD_MESSAGE")
        diffs = []
        truncated = False
        dropped = False
        for seg in ("PID", "OBX", "NTE"):
            bl = bs.get(seg, [])
            al = as_.get(seg, [])
            for i in range(len(bl)):
                bf = bl[i]
                if i >= len(al):
                    diffs.append({"segment": seg, "occurrence": i + 1, "field": "SEGMENT", "before": "present", "after": "missing"})
                    truncated = True
                    continue
                af = al[i]
                for j in range(len(bf)):
                    bv = bf[j]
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

    RENDER_FNS = {
        "med-hl7v2-orm-oml-order-control": fn_render_orm,
        "med-hl7v2-oru-obx-typed-normalize": fn_render_obx,
        "med-hl7v2-oru-to-flat-obx-csv": fn_render_flat,
        "med-hl7v2-pid3-cx-assigning-auth": fn_render_pid3,
        "med-hl7v2-pipe-truncation-diff": fn_render_diff,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "elisa_cutoff": "med-lab-elisa-cutoff-index-flag",
        "lal_ppc": "med-lab-endotoxin-lal-ppc-recovery",
        "ep17_lob": "med-lab-ep17-lob-lod-loq-calc",
        "ep5_anova": "med-lab-ep5-precision-cv-anova",
        "freezer_low": "med-lab-freezer-ultralow-excursion",
    }

    def fn_render_elisa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("mode", "sample_od", "offset_milli")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        mode = d.get("mode")
        if not isinstance(mode, str) or mode not in ("nc_plus_const", "calibrator_mean"):
            return u.inv(tid, "invalid_input")
        sample = u.int_in(d.get("sample_od"), 0, 1000000)
        offset = u.int_in(d.get("offset_milli"), 0, 1000000)
        if sample is None or offset is None:
            return u.inv(tid, "invalid_input")
        raw_csv = d.get("od_values_csv")
        vals = []
        if raw_csv is not None:
            if not isinstance(raw_csv, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw_csv, ("od_milli",), max_rows=50)
            if rows is None or not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 1:
                    return u.inv(tid, "invalid_input")
                x = u.csv_int(row[0], 0, 1000000)
                if x is None:
                    return u.inv(tid, "invalid_input")
                vals.append(x)
        else:
            raw = d.get("od_values")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "invalid_input")
            for x in raw:
                y = u.int_in(x, 0, 1000000)
                if y is None:
                    return u.inv(tid, "invalid_input")
                vals.append(y)
        total = 0
        for x in vals:
            total += x
        mean = u.div_he(total, len(vals))
        cutoff = mean + offset if mode == "nc_plus_const" else mean
        if cutoff <= 0:
            return u.inv(tid, "invalid_input")
        idx = u.div_he(sample * 1000, cutoff)
        if idx >= 1000:
            flag = "Reactive"
        elif idx >= 800:
            flag = "Equivocal"
        else:
            flag = "Non-Reactive"
        return {"task_id": tid, "status": "valid", "cutoff_milli": cutoff, "index_permille": idx, "flag": flag}

    def fn_render_lal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("sample_eu_milli", "ppc_expected_milli", "dilution", "mvd")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        sample = u.int_in(d.get("sample_eu_milli"), 0, 100000000)
        expected = u.int_in(d.get("ppc_expected_milli"), 1, 100000000)
        dilution = u.int_in(d.get("dilution"), 1, 1000000)
        mvd = u.int_in(d.get("mvd"), 1, 1000000)
        if sample is None or expected is None or dilution is None or mvd is None:
            return u.inv(tid, "invalid_input")
        vals = []
        raw_csv = d.get("ppc_wells_csv")
        if raw_csv is not None:
            if not isinstance(raw_csv, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw_csv, ("eu_milli",), max_rows=50)
            if rows is None or not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 1:
                    return u.inv(tid, "invalid_input")
                x = u.csv_int(row[0], 0, 100000000)
                if x is None:
                    return u.inv(tid, "invalid_input")
                vals.append(x)
        else:
            raw = d.get("ppc_wells")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "invalid_input")
            for x in raw:
                y = u.int_in(x, 0, 100000000)
                if y is None:
                    return u.inv(tid, "invalid_input")
                vals.append(y)
        total = 0
        for x in vals:
            total += x
        mean = u.div_he(total, len(vals))
        recovery = u.div_he(mean * 1000, expected)
        ppc_ok = 500 <= recovery <= 2000
        return {"task_id": tid, "status": "valid", "mean_ppc_eu_milli": mean, "recovery_permille": recovery, "ppc_valid": ppc_ok, "mvd_ok": dilution <= mvd}

    def fn_render_ep17(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("blank_reps", "low_reps", "target_cv_permille")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        target = u.int_in(d.get("target_cv_permille"), 1, 10000)
        if target is None:
            return u.inv(tid, "invalid_input")
        groups = []
        for key in ("blank_reps", "low_reps"):
            seq = d.get(key)
            if not isinstance(seq, list) or not (2 <= len(seq) <= 100):
                return u.inv(tid, "invalid_input")
            arr = []
            for x in seq:
                y = u.int_in(x, 0, 100000000)
                if y is None:
                    return u.inv(tid, "invalid_input")
                arr.append(y)
            groups.append(arr)
        res = []
        for arr in groups:
            n = len(arr)
            s = 0
            q = 0
            for x in arr:
                s += x
                q += x * x
            num = n * q - s * s
            if num < 0:
                num = 0
            sd = math.isqrt(u.div_he(num * 1000000, n * (n - 1)))
            res.append((s, n, sd))
        sb, nb, sdb = res[0]
        ss, ns, sds = res[1]
        lob = u.div_he(sb, nb) + u.div_he(1645 * sdb, 1000000)
        lod = lob + u.div_he(1645 * sds, 1000000)
        loq = max(lod, u.div_he(sds, target))
        return {"task_id": tid, "status": "valid", "lob_milli": lob, "lod_milli": lod, "loq_milli": loq, "blank_sd_micro": sdb, "low_sd_micro": sds}

    def fn_render_ep5(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("run_matrix", "claim_cv_permille")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        claim = u.int_in(d.get("claim_cv_permille"), 1, 10000)
        if claim is None:
            return u.inv(tid, "invalid_input")
        mat = d.get("run_matrix")
        if not isinstance(mat, list) or not (2 <= len(mat) <= 10):
            return u.inv(tid, "invalid_input")
        rows = []
        width = None
        for row in mat:
            if not isinstance(row, list) or not (2 <= len(row) <= 20):
                return u.inv(tid, "invalid_input")
            if width is None:
                width = len(row)
            elif len(row) != width:
                return u.inv(tid, "invalid_input")
            vals = []
            for x in row:
                y = u.int_in(x, 0, 1000000)
                if y is None:
                    return u.inv(tid, "invalid_input")
                vals.append(y)
            rows.append(vals)
        k = len(rows)
        n = width
        total = 0
        q = 0
        sum_sq_day = 0
        for vals in rows:
            s = 0
            for x in vals:
                total += x
                q += x * x
                s += x
            sum_sq_day += s * s
        mean = u.div_he(total, k * n)
        if mean <= 0:
            return u.inv(tid, "invalid_input")
        w_num = n * q - sum_sq_day
        b_num = k * sum_sq_day - total * total
        if w_num < 0:
            w_num = 0
        if b_num < 0:
            b_num = 0
        var_w = u.div_he(w_num * 1000000, n * k * (n - 1))
        ms_b = u.div_he(b_num * 1000000, k * n * (k - 1))
        diff = ms_b - var_w
        if diff < 0:
            diff = 0
        var_b = u.div_he(diff, n)
        var_t = var_w + var_b
        sd_w = math.isqrt(var_w)
        sd_t = math.isqrt(var_t)
        cv_w = u.div_he(sd_w, mean)
        cv_t = u.div_he(sd_t, mean)
        return {"task_id": tid, "status": "valid", "repeatability_sd_micro": sd_w, "repeatability_cv_permille": cv_w, "total_sd_micro": sd_t, "total_cv_permille": cv_t, "meets_claim": cv_t <= claim}

    def fn_render_freezer(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("unit_id", "interval_minutes", "cap_signed")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        uid = u.str_id(d.get("unit_id"))
        interval = u.int_in(d.get("interval_minutes"), 1, 1440)
        signed = d.get("cap_signed")
        if uid is None or interval is None or not isinstance(signed, bool):
            return u.inv(tid, "invalid_input")
        temps = []
        doors = []
        raw_csv = d.get("readings_csv")
        if raw_csv is not None:
            if not isinstance(raw_csv, str):
                return u.inv(tid, "invalid_input")
            rows = u.parse_csv(raw_csv, ("temp_centi", "door_open"), max_rows=50)
            if rows is None or not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "invalid_input")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "invalid_input")
                t = u.csv_int(row[0], -30000, 10000)
                b = u.csv_bool(row[1])
                if t is None or b is None:
                    return u.inv(tid, "invalid_input")
                temps.append(t)
                doors.append(b)
        else:
            raw = d.get("readings")
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "invalid_input")
            for x in raw:
                t = u.int_in(x, -30000, 10000)
                if t is None:
                    return u.inv(tid, "invalid_input")
                temps.append(t)
                doors.append(False)
        total = 0
        mn = temps[0]
        mx = temps[0]
        for t in temps:
            total += t
            if t < mn:
                mn = t
            if t > mx:
                mx = t
        mean = u.div_he(total, len(temps))
        exc_count = 0
        spikes = 0
        for i in range(len(temps)):
            if temps[i] > -7000:
                exc_count += 1
            if doors[i] or temps[i] > -4000:
                spikes += 1
        alarm = mx > -7000
        return {"task_id": tid, "status": "valid", "min_centi": mn, "max_centi": mx, "mean_centi": mean, "excursion_minutes": exc_count * interval, "door_spikes": spikes, "alarm": alarm, "cap_ok": signed and not alarm}

    RENDER_FNS = {
        "med-lab-elisa-cutoff-index-flag": fn_render_elisa,
        "med-lab-endotoxin-lal-ppc-recovery": fn_render_lal,
        "med-lab-ep17-lob-lod-loq-calc": fn_render_ep17,
        "med-lab-ep5-precision-cv-anova": fn_render_ep5,
        "med-lab-freezer-ultralow-excursion": fn_render_freezer,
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
