#!/usr/bin/env python3
"""Independent clean-room verifier for n90-health-adm-03 (zero AST duplicates with render.py)."""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX: dict[str, str] = {
    'CDC CVX vaccine + MVX manufacturer + VIS edition-date registry crosswalk': 'med-cvx-mvx-vis-vaccine-crosswalk',
    'Cancer registry ICD-O-3 topography (Cxx.x) + morphology (xxxx/x) edits': 'med-icdo3-topography-morphology-edit',
    'RxNorm SCD/SBD + NDC list to CDC opioid MME conversion factor lookup CSV': 'med-rxnorm-opioid-mme-table-join',
    'Patient active med RXCUI list vs AGS Beers / STOPP tabular lookup flag': 'med-rxnorm-beers-stoop-drug-flag',
    'EHR allergy text/code dump to RxNorm / UNII / SNOMED substance separation': 'med-snomed-allergy-substance-class',
    'Pharmacy free-text/semi-structured Sig to NCPDP structured Sig XML/JSON': 'med-ncpdp-structured-sig-json',
    'Public-health ELR RCTC reportable-condition LOINC/SNOMED trigger matcher': 'med-elr-reportable-loinc-snomed-map',
    'Radiology local exam catalog to LOINC/RadLex Playbook RPID & modality map': 'med-radlex-rid-dicom-modality-map',
    'Dental charting FDI two-digit (11-48/51-85) to Universal (1-32/A-T) map': 'med-dental-fdi-to-universal-tooth',
    'EHR patient preferred-language list to strict IETF BCP-47 / ISO 639-2': 'med-bcp47-iso639-language-norm',
    'CMS eCQM annual specification ValueSet OID manifest vs VSAC release diff': 'med-ecqm-hqmf-valueset-oid-audit',
    'SNOMED CT RF2 Full/Delta files by effectiveTime cutoff to clean Snapshot': 'med-snomed-rf2-delta-to-snapshot',
    'EHR medication order-set RXCUIs vs NLM RXNATOMARCHIVE retired/remapped log': 'med-rxnorm-rxcui-merge-retire-audit',
    'EHR SmartSet / order-set JSON embedded ICD-10/CPT/NDC deprecation scan': 'med-ehr-order-set-deprecated-codes',
    'Historical encounter volume vs annual FY MS-DRG / CY CPT grouper diff': 'med-drg-icd-cpt-annual-fy-cy-impact',
    'Lab specimen+analyte LOINC attributes to SNOMED CT observable crosswalk': 'med-snomed-loinc-postcoord-mapping',
    'Medication allergy ingredient RXCUI vs structured drug-class table check': 'med-allergy-cross-sensitivity-table',
    'Drug-drug interaction pair list vs explicit PDDI severity lookup table': 'med-drug-interaction-ddi-table-join',
    'Medical transcription header metadata (MRN, DocType, Dict/Sign TS) SLA check': 'med-dictation-transcription-sla-audit',
    'Behavioral-health EHR DSM-5/DSM-5-TR identifiers to valid ICD-10-CM F-code': 'med-dsm5-to-icd10cm-fcode-crosswalk',
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "med-cvx-mvx-vis-vaccine-crosswalk": ("cvx", "mvx"),
    "med-icdo3-topography-morphology-edit": ("topography", "morphology"),
    "med-rxnorm-opioid-mme-table-join": ("daily_mg", "factor"),
    "med-rxnorm-beers-stoop-drug-flag": ("meds", "flagged"),
    "med-snomed-allergy-substance-class": ("substance", "code_system"),
    "med-ncpdp-structured-sig-json": ("dose_mg", "per_day"),
    "med-elr-reportable-loinc-snomed-map": ("codes", "triggers"),
    "med-radlex-rid-dicom-modality-map": ("modality", "rpid"),
    "med-dental-fdi-to-universal-tooth": ("fdi",),
    "med-bcp47-iso639-language-norm": ("lang_tag",),
    "med-ecqm-hqmf-valueset-oid-audit": ("manifest_oids", "release_oids"),
    "med-snomed-rf2-delta-to-snapshot": ("effective_date", "cutoff_date"),
    "med-rxnorm-rxcui-merge-retire-audit": ("active", "retired"),
    "med-ehr-order-set-deprecated-codes": ("total_codes", "deprecated_codes"),
    "med-drg-icd-cpt-annual-fy-cy-impact": ("old_cases", "new_cases"),
    "med-snomed-loinc-postcoord-mapping": ("specimen", "analyte"),
    "med-allergy-cross-sensitivity-table": ("allergy_class", "order_class"),
    "med-drug-interaction-ddi-table-join": ("severity",),
    "med-dictation-transcription-sla-audit": ("elapsed_hours", "sla_hours"),
    "med-dsm5-to-icd10cm-fcode-crosswalk": ("icd_code",),
}

IN_RX = re.compile(r"^-?[0-9]+$")
TP_RX = re.compile(r"^C[0-9]{2}\.[0-9]$")
MP_RX = re.compile(r"^[0-9]{4}/[0-9]$")
LG_RX = re.compile(r"^[a-z]{2,3}(-[A-Z]{2})?$")
FD_MAP = {
    "18": "1", "17": "2", "16": "3", "15": "4", "14": "5", "13": "6", "12": "7", "11": "8",
    "21": "9", "22": "10", "23": "11", "24": "12", "25": "13", "26": "14", "27": "15", "28": "16",
}


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _txt_ok(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in v)


def _pipe(v: Any) -> list[str] | None:
    if not _txt_ok(v):
        return None
    out = [p.strip() for p in v.split("|") if p.strip()]
    return out or None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                slug = TITLE_INDEX.get(s[len(tag):].strip())
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = (v == "true")
            elif v == "null":
                kv[k] = None
            elif IN_RX.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return slug, kv


def _bad_res(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in NEED_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = NEED_KEYS[wf]
    for k in f:
        if k not in req:
            return _bad_res(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "med-cvx-mvx-vis-vaccine-crosswalk":
        c, m = f["cvx"], f["mvx"]
        return _bad_res(wf) if (type(c) is not int or c <= 0 or not _txt_ok(m)) else {"cvx": c, "mvx": m.strip().upper(), "status": "valid", "task_id": wf}
    if wf == "med-icdo3-topography-morphology-edit":
        t, m = f["topography"], f["morphology"]
        if not _txt_ok(t) or not _txt_ok(m):
            return _bad_res(wf)
        mk = bool(MP_RX.fullmatch(m.strip()))
        return {"behavior": m.strip()[-1] if mk else "bad", "status": "valid", "task_id": wf, "valid": bool(TP_RX.fullmatch(t.strip().upper())) and mk}
    if wf == "med-rxnorm-opioid-mme-table-join":
        d, fc = f["daily_mg"], f["factor"]
        return _bad_res(wf) if (type(d) is not int or d < 0 or type(fc) is not int or fc <= 0) else {"high_risk": (d * fc) >= 50, "mme_daily": d * fc, "status": "valid", "task_id": wf}
    if wf == "med-rxnorm-beers-stoop-drug-flag":
        md, fl = _pipe(f["meds"]), _pipe(f["flagged"])
        if md is None or fl is None:
            return _bad_res(wf)
        hs = sorted(set(md) & set(fl))
        return {"hit_count": len(hs), "hits": hs, "status": "valid", "task_id": wf}
    if wf == "med-snomed-allergy-substance-class":
        sb, cs = f["substance"], f["code_system"]
        if not _txt_ok(sb) or not _txt_ok(cs) or cs.strip().upper() not in ("RXNORM", "UNII", "SNOMED"):
            return _bad_res(wf)
        return {"status": "valid", "substance": sb.strip().lower(), "system": cs.strip().upper(), "task_id": wf}
    if wf == "med-ncpdp-structured-sig-json":
        ds, fr = f["dose_mg"], f["per_day"]
        return _bad_res(wf) if (type(ds) is not int or ds <= 0 or type(fr) is not int or fr <= 0) else {"daily_mg": ds * fr, "per_day": fr, "status": "valid", "task_id": wf}
    if wf == "med-elr-reportable-loinc-snomed-map":
        cd, tr = _pipe(f["codes"]), _pipe(f["triggers"])
        if cd is None or tr is None:
            return _bad_res(wf)
        mc = len(set(cd) & set(tr))
        return {"match_count": mc, "reportable": mc > 0, "status": "valid", "task_id": wf}
    if wf == "med-radlex-rid-dicom-modality-map":
        md, rp = f["modality"], f["rpid"]
        if not _txt_ok(md) or not _txt_ok(rp) or md.strip().upper() not in ("CT", "MR", "XR", "US", "NM"):
            return _bad_res(wf)
        return {"mapped": rp.strip().upper().startswith("RPID"), "modality": md.strip().upper(), "status": "valid", "task_id": wf}
    if wf == "med-dental-fdi-to-universal-tooth":
        fd = f["fdi"]
        if not _txt_ok(fd) or fd.strip() not in FD_MAP:
            return _bad_res(wf)
        return {"fdi": fd.strip(), "status": "valid", "task_id": wf, "universal": FD_MAP[fd.strip()]}
    if wf == "med-bcp47-iso639-language-norm":
        tg = f["lang_tag"]
        if not _txt_ok(tg):
            return _bad_res(wf)
        ps = tg.strip().split("-")
        nm = ps[0].lower() + ("-" + ps[1].upper() if len(ps) == 2 else "")
        return {"normalized": nm, "status": "valid", "task_id": wf, "valid": bool(LG_RX.fullmatch(nm))}
    if wf == "med-ecqm-hqmf-valueset-oid-audit":
        mn, rl = _pipe(f["manifest_oids"]), _pipe(f["release_oids"])
        if mn is None or rl is None:
            return _bad_res(wf)
        mc = len(set(mn) - set(rl))
        return {"in_sync": mc == 0, "missing_count": mc, "status": "valid", "task_id": wf}
    if wf == "med-snomed-rf2-delta-to-snapshot":
        ef, ct = f["effective_date"], f["cutoff_date"]
        return _bad_res(wf) if (type(ef) is not int or type(ct) is not int or ef < 19000101 or ct < 19000101) else {"include": ef <= ct, "status": "valid", "task_id": wf}
    if wf == "med-rxnorm-rxcui-merge-retire-audit":
        ac, rt = _pipe(f["active"]), _pipe(f["retired"])
        if ac is None or rt is None:
            return _bad_res(wf)
        rh = len(set(ac) & set(rt))
        return {"clean": rh == 0, "retired_hits": rh, "status": "valid", "task_id": wf}
    if wf == "med-ehr-order-set-deprecated-codes":
        tt, dp = f["total_codes"], f["deprecated_codes"]
        if type(tt) is not int or tt <= 0 or type(dp) is not int or not (0 <= dp <= tt):
            return _bad_res(wf)
        return {"active_codes": tt - dp, "clean": dp == 0, "status": "valid", "task_id": wf}
    if wf == "med-drg-icd-cpt-annual-fy-cy-impact":
        oc, nc = f["old_cases"], f["new_cases"]
        return _bad_res(wf) if (type(oc) is not int or oc < 0 or type(nc) is not int or nc < 0) else {"delta": nc - oc, "increased": nc > oc, "status": "valid", "task_id": wf}
    if wf == "med-snomed-loinc-postcoord-mapping":
        sp, an = f["specimen"], f["analyte"]
        return _bad_res(wf) if (not _txt_ok(sp) or not _txt_ok(an)) else {"key": f"{sp.strip().lower()}:{an.strip().lower()}", "status": "valid", "task_id": wf}
    if wf == "med-allergy-cross-sensitivity-table":
        ac, oc = f["allergy_class"], f["order_class"]
        return _bad_res(wf) if (not _txt_ok(ac) or not _txt_ok(oc)) else {"conflict": ac.strip().lower() == oc.strip().lower(), "status": "valid", "task_id": wf}
    if wf == "med-drug-interaction-ddi-table-join":
        sv = f["severity"]
        if not _txt_ok(sv) or sv.strip().lower() not in ("none", "minor", "moderate", "major"):
            return _bad_res(wf)
        sl = sv.strip().lower()
        return {"alert": sl in ("moderate", "major"), "severity": sl, "status": "valid", "task_id": wf}
    if wf == "med-dictation-transcription-sla-audit":
        el, sl = f["elapsed_hours"], f["sla_hours"]
        return _bad_res(wf) if (type(el) is not int or el < 0 or type(sl) is not int or sl <= 0) else {"met_sla": el <= sl, "overdue_hours": max(0, el - sl), "status": "valid", "task_id": wf}
    if wf == "med-dsm5-to-icd10cm-fcode-crosswalk":
        cd = f["icd_code"]
        if not _txt_ok(cd):
            return _bad_res(wf)
        cu = cd.strip().upper()
        return {"code": cu, "status": "valid", "task_id": wf, "valid_fcode": bool(re.fullmatch(r"F[0-9]{2}(\.[0-9]{1,2})?", cu))}
    return _bad_res(wf, "bad_shape")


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
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes, one pair of quotes only)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                return [f"FIX: fields must contain ONLY the input bullet key(s): [{pkeys}]. Omit all other keys; never emit empty strings or guessed values."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: rendered output disagrees with input bullet key(s): [{pkeys}]. Copy each listed bullet verbatim with exact JSON types (quoted -> ONE pair of JSON quotes only, unquoted digits -> bare number, true/false -> boolean)."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        return [] if _eq_strict(_compute(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]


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
