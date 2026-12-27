#!/usr/bin/env python3
"""Independent clean-room verifier for n94-health-adm-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "FDA SEND nonclinical animal toxicology TS/DM/LB/MI domain schema check": "med-cdisc-send-nonclinical-ts-lint",
    "DSMB safety/enrollment table counts (screened = screen_fail + randomized)": "med-dsmb-enrollment-dropout-tie",
    "Clinical trial database lock pre-check: uncoded AE/CM terms & query zero": "med-edc-sdtm-meddra-whodrug-sync",
    "Diagnostic validation 2x2 table (TP/FP/FN/TN) to Sens/Spec/PPV/NPV/OR": "med-epi-2x2-diag-metrics-wilson-ci",
    "eTMF Trial Master File DIA Reference Model index vs required artifact check": "med-etmf-dia-artifact-completeness",
    "EHR/warehouse RBAC role-permission matrix vs Minimum Necessary field policy": "med-hipaa-minimum-necessary-rbac",
    "De-identified multi-table cohort HMAC-SHA256 research-ID consistency check": "med-hipaa-pseudonym-hmac-consistency",
    "Clinical notes/JSON export vs HIPAA Safe Harbor 18-identifier redaction": "med-hipaa-safeharbor-18id-scan",
    "Staging/dev HL7 & FHIR fixtures to real-PHI / non-synthetic identifier scan": "med-hipaa-test-to-prod-phi-scanner",
    "HL7 v2 MDM^T02/T04 document TXA metadata & Base64 OBX-5 MIME validator": "med-hl7v2-mdm-txa-base64-integrity",
    "HL7 v2 MFN^M02/M05/M08 master-file MFI/MFE staff/location/charge sync": "med-hl7v2-mfm-mfn-masterfile-sync",
    "Raw HL7 v2 MLLP TCP stream (0x0B..0x1C 0x0D) to verified message bundle": "med-hl7v2-mllp-frame-stream-split",
    "HL7 v2 delimiter extraction & escape-sequence (\\F\\S\\T\\R\\E\\) codec": "med-hl7v2-msh-escape-roundtrip-codec",
    "HL7 v2 NTE comment segments to parent PID/OBR/OBX/RXE index binder": "med-hl7v2-nte-parent-segment-bind",
    "EHR problem-list custom display text vs official CMS ICD-10-CM descriptor": "med-icd10-code-description-fuzzy-qa",
    "Dual-coder ICD-10-CM/PCS chart audit batch to exact-match & Cohen kappa": "med-icd10-coder-agreement-kappa",
    "Medicare claims diagnosis/time-window batch to CMS CCW 27-condition flags": "med-icd10cm-chronic-condition-ccw",
    "Patient ICD-10-CM claim history to deterministic Charlson/Elixhauser flags": "med-icd10cm-elixhauser-charlson-map",
    "Biobank donor consent-revocation feed vs stored freezer-box tube manifest": "med-lab-biobank-consent-withdrawal",
    "USP <61> microbial enumeration membrane-filtration counts to CFU/g or mL": "med-lab-bioburden-membrane-cfu-calc",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "med-cdisc-send-nonclinical-ts-lint": ('domain', 'req_cols'),
    "med-dsmb-enrollment-dropout-tie": ('screened', 'fail_rand'),
    "med-edc-sdtm-meddra-whodrug-sync": ('uncoded', 'open_qry'),
    "med-epi-2x2-diag-metrics-wilson-ci": ('tp_fn', 'fp_tn'),
    "med-etmf-dia-artifact-completeness": ('present', 'required'),
    "med-hipaa-minimum-necessary-rbac": ('role', 'phi_fields'),
    "med-hipaa-pseudonym-hmac-consistency": ('tbl_a', 'tbl_b'),
    "med-hipaa-safeharbor-18id-scan": ('ids_found', 'redacted'),
    "med-hipaa-test-to-prod-phi-scanner": ('env', 'real_mrn'),
    "med-hl7v2-mdm-txa-base64-integrity": ('mime', 'b64_ok'),
    "med-hl7v2-mfm-mfn-masterfile-sync": ('msg_type', 'mfe_cnt'),
    "med-hl7v2-mllp-frame-stream-split": ('frames', 'framed_ok'),
    "med-hl7v2-msh-escape-roundtrip-codec": ('raw_txt', 'has_esc'),
    "med-hl7v2-nte-parent-segment-bind": ('parent', 'nte_cnt'),
    "med-icd10-code-description-fuzzy-qa": ('code', 'match_pct'),
    "med-icd10-coder-agreement-kappa": ('agree', 'total'),
    "med-icd10cm-chronic-condition-ccw": ('dx_codes', 'win_yrs'),
    "med-icd10cm-elixhauser-charlson-map": ('codes', 'age_grp'),
    "med-lab-biobank-consent-withdrawal": ('revoked', 'stored'),
    "med-lab-bioburden-membrane-cfu-calc": ('colonies', 'vol_ml'),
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



def _expected(slug: str, data: dict[str, Any]) -> dict[str, Any]:
    if slug == "med-cdisc-send-nonclinical-ts-lint":
        dm, rc = data["domain"], _tok_pipe(data["req_cols"])
        if dm not in {"TS", "DM", "LB", "MI"} or not rc: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "domain": dm, "col_cnt": len(rc)}
    if slug == "med-dsmb-enrollment-dropout-tie":
        sc, fr = data["screened"], _num_pipe(data["fail_rand"])
        if type(sc) is not int or sc < 0 or not fr or len(fr) != 2: return _fail_rec(slug)
        tot = fr[0] + fr[1]
        return {"task_id": slug, "status": "valid", "balanced": sc == tot, "delta": sc - tot}
    if slug == "med-edc-sdtm-meddra-whodrug-sync":
        uc, oq = data["uncoded"], data["open_qry"]
        if type(uc) is not int or type(oq) is not int or uc < 0 or oq < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "lock_ready": (uc == 0) and (oq == 0)}
    if slug == "med-epi-2x2-diag-metrics-wilson-ci":
        a, b = _num_pipe(data["tp_fn"]), _num_pipe(data["fp_tn"])
        if not a or not b or len(a) != 2 or len(b) != 2: return _fail_rec(slug)
        if (a[0] + a[1]) == 0 or (b[0] + b[1]) == 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "sens_pct": (a[0] * 100) // (a[0] + a[1]), "spec_pct": (b[1] * 100) // (b[0] + b[1])}
    if slug == "med-etmf-dia-artifact-completeness":
        pr, rq = _tok_pipe(data["present"]), _tok_pipe(data["required"])
        if not pr or not rq: return _fail_rec(slug)
        m = len(set(rq) - set(pr))
        return {"task_id": slug, "status": "valid", "missing_cnt": m, "complete": m == 0}
    if slug == "med-hipaa-minimum-necessary-rbac":
        rl, pf = data["role"], data["phi_fields"]
        if rl not in {"billing", "nurse", "analyst"} or type(pf) is not int or pf < 0: return _fail_rec(slug)
        cap = 4 if rl == "billing" else (10 if rl == "nurse" else 0)
        return {"task_id": slug, "status": "valid", "role": rl, "min_nec_ok": pf <= cap}
    if slug == "med-hipaa-pseudonym-hmac-consistency":
        ta, tb = _tok_pipe(data["tbl_a"]), _tok_pipe(data["tbl_b"])
        if not ta or not tb: return _fail_rec(slug)
        sa, sb = set(ta), set(tb)
        return {"task_id": slug, "status": "valid", "matched": len(sa & sb), "parity_ok": sa == sb}
    if slug == "med-hipaa-safeharbor-18id-scan":
        found, red = data["ids_found"], data["redacted"]
        if type(found) is not int or type(red) is not int or found < 0 or red < 0 or red > found: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "leaked_ids": found - red, "safe_harbor": found == red}
    if slug == "med-hipaa-test-to-prod-phi-scanner":
        en, rm = data["env"], data["real_mrn"]
        if en not in {"dev", "staging", "prod"} or type(rm) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "violation": (en != "prod") and rm}
    if slug == "med-hl7v2-mdm-txa-base64-integrity":
        mm, b6 = data["mime"], data["b64_ok"]
        if not _str_ok(mm) or type(b6) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "mime": mm.strip().lower(), "valid_obx": b6}
    if slug == "med-hl7v2-mfm-mfn-masterfile-sync":
        mt, mc = data["msg_type"], data["mfe_cnt"]
        if mt not in {"M02", "M05", "M08"} or type(mc) is not int or mc < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "msg_type": mt, "mfe_cnt": mc}
    if slug == "med-hl7v2-mllp-frame-stream-split":
        fr, fo = data["frames"], data["framed_ok"]
        if type(fr) is not int or fr < 0 or type(fo) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "frames": fr, "mllp_ok": fo}
    if slug == "med-hl7v2-msh-escape-roundtrip-codec":
        rt, he = data["raw_txt"], data["has_esc"]
        if not _str_ok(rt) or type(he) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "has_esc": he or ("|S|" in rt), "char_len": len(rt.strip())}
    if slug == "med-hl7v2-nte-parent-segment-bind":
        pt, nc = data["parent"], data["nte_cnt"]
        if pt not in {"PID", "OBR", "OBX", "RXE"} or type(nc) is not int or nc < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "parent": pt, "nte_cnt": nc}
    if slug == "med-icd10-code-description-fuzzy-qa":
        cd, mp = data["code"], data["match_pct"]
        if not _str_ok(cd) or type(mp) is not int or mp < 0 or mp > 100: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "code": cd.strip().upper(), "qa_pass": mp >= 85}
    if slug == "med-icd10-coder-agreement-kappa":
        ag, tt = data["agree"], data["total"]
        if type(ag) is not int or type(tt) is not int or tt < 1 or ag < 0 or ag > tt: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "agree_pct": (ag * 100) // tt}
    if slug == "med-icd10cm-chronic-condition-ccw":
        dx, wy = _tok_pipe(data["dx_codes"]), data["win_yrs"]
        if not dx or type(wy) is not int or wy not in {1, 2, 3}: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "dx_cnt": len(dx), "win_yrs": wy}
    if slug == "med-icd10cm-elixhauser-charlson-map":
        cs, ag = _tok_pipe(data["codes"]), data["age_grp"]
        if not cs or ag not in {"u50", "50_69", "70p"}: return _fail_rec(slug)
        ap = 0 if ag == "u50" else (2 if ag == "50_69" else 3)
        return {"task_id": slug, "status": "valid", "code_cnt": len(cs), "age_pts": ap}
    if slug == "med-lab-biobank-consent-withdrawal":
        rv, st = _tok_pipe(data["revoked"]), _tok_pipe(data["stored"])
        if not rv or not st: return _fail_rec(slug)
        h = len(set(rv) & set(st))
        return {"task_id": slug, "status": "valid", "pull_cnt": h, "action_req": h > 0}
    if slug == "med-lab-bioburden-membrane-cfu-calc":
        cl, vm = data["colonies"], data["vol_ml"]
        if type(cl) is not int or type(vm) is not int or cl < 0 or vm < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "cfu_per_ml": cl // vm}
    return _fail_rec(slug)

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
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if k in bullets:
                return None, {}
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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so DELETE every key and return fields as an empty object {}."]
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction for bullet key(s): [{pkeys}]. Copy EVERY character inside quotes verbatim (preserve '|' pipe separators, exact codes/letters, and exact order; do NOT replace '|' with ',' or space, do NOT add inner quotes or [...]). Unquoted ints/bools have no quotes."]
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
