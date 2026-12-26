#!/usr/bin/env python3
"""Independent clean-room verifier for n93-health-adm-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "SNOMED CT to ICD-10-CM NLM RF2 extended map deterministic rule evaluator": "med-snomed-to-icd10-rf2-map-eval",
    "OMOP CDM CONCEPT / CONCEPT_RELATIONSHIP / CONCEPT_ANCESTOR CSV audit": "med-omop-cdm-vocab-integrity-audit",
    "CDC NHSN Antimicrobial Use (AU) & Resistance (AR) CDA/CSV format audit": "med-nhsn-au-ar-cda-antimicrobial",
    "Multi-lab biomarker CSV with mixed units (mg/dL, mmol/L, g/L) to SI/US": "med-ucum-lab-ref-range-unit-unify",
    "Unstructured clinic CSV/Excel code column to typed ICD/CPT/LOINC/NDC JSON": "med-messy-spreadsheet-code-scrubber",
    "Rehab assessment WHO ICF (b/s/d/e) code & 0-4 qualifier syntax validator": "med-icf-who-functioning-qualifier",
    "VA/NLM MED-RT XML medication concepts to MoA / PE / EPC class rollup": "med-rxnorm-med-rt-mechanism-map",
    "EHR surgical/procedure log SNOMED CT codes to candidate CPT crosswalk audit": "med-snomed-to-cpt-procedure-crosswalk",
    "FDA NDC package CSV to normalized base-unit quantity (mL/g/EA/IU) table": "med-ndc-package-size-unit-norm",
    "Hospital pharmacy formulary drug-name list to ISMP Tall Man lettering lint": "med-rxnorm-tallman-lettering-lint",
    "Infusion pump drug library CSV dosing-rate UCUM syntax & range check": "med-ucum-dose-rate-unit-validate",
    "SNOMED CT RF2 Simple/Extended Reference Set TSV membership & active audit": "med-snomed-refset-tsv-membership",
    "Hospital P&T drug formulary RXCUI list to VA Drug Class & ATC level rollup": "med-rxnorm-formulary-class-va-atc",
    "FHIR CodeSystem JSON v1 vs v2 release diff to ConceptMap migration table": "med-terminology-fhir-cs-diff-report",
    "HL7 v2 SIU^S12..S26 scheduling SCH/AIG/AIL/AIP slot & overlap detector": "med-hl7v2-siu-appointment-collision",
    "HL7 v2 QBP^Q11 immunization query & RSP^K11 response QPD/MSA correlator": "med-hl7v2-qbp-q11-rsp-k11-match",
    "HL7 v2 RDE^O11 / RAS^O17 pharmacy order/admin RXE/RXR/RXC/RXA parser": "med-hl7v2-rde-ras-pharmacy-parse",
    "HL7 v2 TS timestamps (YYYYMMDDHHMMSS.ssss+/-ZZZZ) to strict ISO-8601": "med-hl7v2-ts-timezone-iso8601-norm",
    "FHIR R4 CARIN BlueButton ExplanationOfBenefit cent & slice reconciliation": "med-fhir-carin-bb-eob-reconcile",
    "Bulk FHIR ($export) manifest JSON + NDJSON files cross-resource integrity": "med-fhir-bulk-ndjson-export-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "med-snomed-to-icd10-rf2-map-eval": ('snomed', 'icd10'),
    "med-omop-cdm-vocab-integrity-audit": ('concepts', 'valid_n'),
    "med-nhsn-au-ar-cda-antimicrobial": ('ddd_x10', 'days_n'),
    "med-ucum-lab-ref-range-unit-unify": ('val_x10', 'unit'),
    "med-messy-spreadsheet-code-scrubber": ('code_str', 'kind'),
    "med-icf-who-functioning-qualifier": ('domain', 'qual'),
    "med-rxnorm-med-rt-mechanism-map": ('rxcui', 'class_kind'),
    "med-snomed-to-cpt-procedure-crosswalk": ('proc_id', 'cpt_cnt'),
    "med-ndc-package-size-unit-norm": ('qty', 'base_unit'),
    "med-rxnorm-tallman-lettering-lint": ('drug', 'flagged'),
    "med-ucum-dose-rate-unit-validate": ('rate_x10', 'max_x10'),
    "med-snomed-refset-tsv-membership": ('members', 'active'),
    "med-rxnorm-formulary-class-va-atc": ('rxcui', 'atc_code'),
    "med-terminology-fhir-cs-diff-report": ('v1_codes', 'v2_codes'),
    "med-hl7v2-siu-appointment-collision": ('slot_a', 'slot_b'),
    "med-hl7v2-qbp-q11-rsp-k11-match": ('qpd_id', 'msa_id'),
    "med-hl7v2-rde-ras-pharmacy-parse": ('segs', 'ok_flag'),
    "med-hl7v2-ts-timezone-iso8601-norm": ('ts_raw', 'tz_off'),
    "med-fhir-carin-bb-eob-reconcile": ('billed_c', 'paid_c'),
    "med-fhir-bulk-ndjson-export-audit": ('files_n', 'errors_n'),
}


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_int(tok: str, signed: bool = False) -> bool:
    if not tok:
        return False
    seg = tok[1:] if (signed and tok[0] == "-") else tok
    return len(seg) > 0 and all("0" <= c <= "9" for c in seg)


def _str_ok(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in val)


def _tok_pipe(val: Any) -> list[str] | None:
    if not _str_ok(val):
        return None
    arr = [p.strip() for p in val.split("|")]
    return arr if all(arr) else None


def _num_pipe(val: Any, signed: bool = False) -> list[int] | None:
    arr = _tok_pipe(val)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        if not _ascii_int(p, signed):
            return None
        res.append(int(p))
    return res


def _fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def _pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "med-snomed-to-icd10-rf2-map-eval":
        sn, ic = f["snomed"], f["icd10"]
        if not _str_ok(sn) or not _str_ok(ic): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "snomed": sn.strip(), "icd10": ic.strip().upper()}
    if wf == "med-omop-cdm-vocab-integrity-audit":
        c, v = f["concepts"], f["valid_n"]
        if type(c) is not int or type(v) is not int or c <= 0 or v < 0 or v > c: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "invalid_n": c - v}
    if wf == "med-nhsn-au-ar-cda-antimicrobial":
        d, n = f["ddd_x10"], f["days_n"]
        if type(d) is not int or type(n) is not int or d < 0 or n <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rate_x10": d // n}
    if wf == "med-ucum-lab-ref-range-unit-unify":
        v, u = f["val_x10"], f["unit"]
        if type(v) is not int or v < 0 or u not in ("mg/dL", "mmol/L", "g/L"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "val_x10": v, "unit": u}
    if wf == "med-messy-spreadsheet-code-scrubber":
        cs, k = f["code_str"], f["kind"]
        if not _str_ok(cs) or k not in ("ICD", "CPT", "LOINC", "NDC"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "code_str": cs.strip(), "kind": k}
    if wf == "med-icf-who-functioning-qualifier":
        dm, q = f["domain"], f["qual"]
        if dm not in ("b", "s", "d", "e") or type(q) is not int or not (0 <= q <= 4): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "domain": dm, "qual": q}
    if wf == "med-rxnorm-med-rt-mechanism-map":
        rx, ck = f["rxcui"], f["class_kind"]
        if not _str_ok(rx) or ck not in ("MoA", "PE", "EPC"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rxcui": rx.strip(), "class_kind": ck}
    if wf == "med-snomed-to-cpt-procedure-crosswalk":
        pid, cnt = f["proc_id"], f["cpt_cnt"]
        if not _str_ok(pid) or type(cnt) is not int or cnt < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "proc_id": pid.strip(), "has_map": cnt > 0}
    if wf == "med-ndc-package-size-unit-norm":
        q, bu = f["qty"], f["base_unit"]
        if type(q) is not int or q <= 0 or bu not in ("mL", "g", "EA", "IU"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "qty": q, "base_unit": bu}
    if wf == "med-rxnorm-tallman-lettering-lint":
        dr, fl = f["drug"], f["flagged"]
        if not _str_ok(dr) or type(fl) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "drug": dr.strip(), "flagged": fl}
    if wf == "med-ucum-dose-rate-unit-validate":
        rt, mx = f["rate_x10"], f["max_x10"]
        if type(rt) is not int or type(mx) is not int or rt < 0 or mx <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "in_range": rt <= mx}
    if wf == "med-snomed-refset-tsv-membership":
        mb, ac = _tok_pipe(f["members"]), _tok_pipe(f["active"])
        if not mb or ac is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "inactive_n": len(set(mb) - set(ac))}
    if wf == "med-rxnorm-formulary-class-va-atc":
        rx, at = f["rxcui"], f["atc_code"]
        if not _str_ok(rx) or not _str_ok(at): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rxcui": rx.strip(), "atc_code": at.strip().upper()}
    if wf == "med-terminology-fhir-cs-diff-report":
        v1, v2 = _tok_pipe(f["v1_codes"]), _tok_pipe(f["v2_codes"])
        if not v1 or not v2: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "added_n": len(set(v2) - set(v1))}
    if wf == "med-hl7v2-siu-appointment-collision":
        a, b = f["slot_a"], f["slot_b"]
        if not _str_ok(a) or not _str_ok(b): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "collision": a.strip() == b.strip()}
    if wf == "med-hl7v2-qbp-q11-rsp-k11-match":
        q, m = f["qpd_id"], f["msa_id"]
        if not _str_ok(q) or not _str_ok(m): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "matched": q.strip() == m.strip()}
    if wf == "med-hl7v2-rde-ras-pharmacy-parse":
        sg, ok = _tok_pipe(f["segs"]), f["ok_flag"]
        if not sg or type(ok) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "seg_count": len(sg), "ok_flag": ok}
    if wf == "med-hl7v2-ts-timezone-iso8601-norm":
        tr, tz = f["ts_raw"], f["tz_off"]
        if not _str_ok(tr) or not _str_ok(tz): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ts_raw": tr.strip(), "tz_off": tz.strip()}
    if wf == "med-fhir-carin-bb-eob-reconcile":
        b, p = f["billed_c"], f["paid_c"]
        if type(b) is not int or type(p) is not int or b < 0 or p < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "patient_c": max(0, b - p)}
    if wf == "med-fhir-bulk-ndjson-export-audit":
        fn, er = f["files_n"], f["errors_n"]
        if type(fn) is not int or type(er) is not int or fn <= 0 or er < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "export_ok": er == 0}
    return _fail_rec(wf)

CHECKERS = {k: _expected for k in REQ_SCHEMA}



def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return _fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return _pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if not header_seen:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    header_seen = True
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
            continue
        if s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif _ascii_int(rv, signed=True):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _typed_pkeys(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    return ", ".join(
        f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}"
        for pk in sorted(bullets.keys())
    )


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    pkeys = _typed_pkeys(bullets)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None or slug != wf_exp:
            return ["FIX: workflow must match the memo Subject row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: include explicit input bullet key {k}. Emit ONLY: [{pkeys}]."]
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the memo Subject row."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
        return []
    return ['FIX: output exactly {"workflow":"<slug>","fields":{...}}.']


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
