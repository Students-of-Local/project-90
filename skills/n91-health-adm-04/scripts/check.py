#!/usr/bin/env python3
"""Independent clean-room verifier for n91-health-adm-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Continuous glucose monitor (CGM) timestamp CSV to gap & TIR % stats": "med-cgm-wearable-csv-time-in-range",
    "SMART Scheduling Links ($bulk-publish) manifest & NDJSON slot validator": "med-smart-scheduling-links-feed",
    "Clinic pre-registration intake CSV to FHIR Patient+Coverage Bundle JSON": "med-patient-intake-csv-to-fhir",
    "Synthetic EHR CSV cohort (patients/encounters/claims) FK & date check": "med-synthea-synthetic-cohort-audit",
    "Legacy-to-target EHR migration MRN mapping table & orphan-record audit": "med-ehr-migration-mrn-crosswalk",
    "Exported cohort CSV uniqueness risk on (ZIP, DOB, Sex) & prosecutor risk": "med-hipaa-linkage-reid-risk-calc",
    "Patient demographic pairs to deterministic EMPI Fellegi-Sunter match score": "med-empi-fellegi-sunter-match-score",
    "EMPI candidate duplicate-MRN pairs to twin/household false-merge guard": "med-empi-twin-false-merge-guard",
    "SUD 42 CFR Part 2 record export consent-window & prohibition notice check": "med-42cfr-part2-consent-redisclosure",
    "De-identified C-CDA XML <text> narrative & header recordTarget PHI check": "med-ccda-deid-narrative-scrub-lint",
    "ONC g(10) FHIR API client registration vs requested SMART scopes audit": "med-ehr-api-oauth-scope-audit",
    "IHE ATNA RFC 5424 syslog AuditMessage XML schema & event-ID lint": "med-atna-syslog-rfc5424-xml-audit",
    "Patient Right-of-Access encrypted media export SHA-256 & password manifest": "med-ehr-usb-media-export-manifest",
    "Research data-request schema vs HIPAA Safe Harbor column-action manifest": "med-deid-csv-column-policy-enforcer",
    "Hospital Business Associate (BA) vendor roster vs BAA execution & SOC2": "med-hipaa-baa-vendor-inventory-audit",
    "Hospital inpatient discharges CSV to CMS HCAHPS eligible sampling frame": "med-hcahps-survey-sample-exclusions",
    "ED arrival-to-triage, bed-request-to-inpatient-admit boarding & LWBS rate": "med-ed-lwbs-boarding-time-metrics",
    "DEA Schedule II-V perpetual inventory log (open + recv - disp - waste)": "med-dea-perpetual-inventory-tieout",
    "DEA Form 41 controlled-substance destruction & waste witness balance log": "med-dea-form41-wastage-witness-log",
    "FDA drug enforcement-report recall NDC + lot list vs pharmacy inventory": "med-fda-drug-recall-lot-stock-match",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "med-cgm-wearable-csv-time-in-range": ('readings',),
    "med-smart-scheduling-links-feed": ('slot_types', 'open_slots'),
    "med-patient-intake-csv-to-fhir": ('fields_seen',),
    "med-synthea-synthetic-cohort-audit": ('patient_ids', 'enc_pids'),
    "med-ehr-migration-mrn-crosswalk": ('legacy_mrns', 'mapped_mrns'),
    "med-hipaa-linkage-reid-risk-calc": ('group_sizes',),
    "med-empi-fellegi-sunter-match-score": ('name_match', 'dob_match', 'zip_match'),
    "med-empi-twin-false-merge-guard": ('same_dob', 'same_first'),
    "med-42cfr-part2-consent-redisclosure": ('consent_days', 'has_notice'),
    "med-ccda-deid-narrative-scrub-lint": ('phi_hits', 'header_ok'),
    "med-ehr-api-oauth-scope-audit": ('allowed_sc', 'req_sc'),
    "med-atna-syslog-rfc5424-xml-audit": ('event_ids', 'has_rfc5424'),
    "med-ehr-usb-media-export-manifest": ('encrypted', 'has_sha'),
    "med-deid-csv-column-policy-enforcer": ('cols_req', 'blocked_phi'),
    "med-hipaa-baa-vendor-inventory-audit": ('vendors', 'baa_signed'),
    "med-hcahps-survey-sample-exclusions": ('age', 'los_days'),
    "med-ed-lwbs-boarding-time-metrics": ('lwbs_cnt', 'arrivals'),
    "med-dea-perpetual-inventory-tieout": ('open_q', 'recv_q', 'disp_q', 'waste_q'),
    "med-dea-form41-wastage-witness-log": ('qty_mg', 'witnesses'),
    "med-fda-drug-recall-lot-stock-match": ('recalled_lots', 'stock_lots'),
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



def v_cgm(s: str, d: dict[str, Any]) -> dict[str, Any]:
    rs = _num_pipe(d["readings"])
    if rs is None: return _fail_rec(s)
    ok = len([x for x in rs if 70 <= x <= 180])
    return {"task_id": s, "status": "valid", "tir_pct": (ok * 100) // len(rs), "count": len(rs)}

def v_slot(s: str, d: dict[str, Any]) -> dict[str, Any]:
    st, op = _tok_pipe(d["slot_types"]), d["open_slots"]
    if st is None or type(op) is not int or op < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "types": len(set(st)), "open_slots": op}

def v_int(s: str, d: dict[str, Any]) -> dict[str, Any]:
    fs = _tok_pipe(d["fields_seen"])
    if fs is None: return _fail_rec(s)
    st = set(fs)
    ms = sorted(k for k in ("dob", "member_id", "name") if k not in st)
    return {"task_id": s, "status": "valid", "missing": ms, "ready": len(ms) == 0}

def v_syn(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ps, es = _tok_pipe(d["patient_ids"]), _tok_pipe(d["enc_pids"])
    if ps is None or es is None: return _fail_rec(s)
    op = sorted(set(es).difference(ps))
    return {"task_id": s, "status": "valid", "orphans": op, "ok": len(op) == 0}

def v_mrn(s: str, d: dict[str, Any]) -> dict[str, Any]:
    lm, mm = _tok_pipe(d["legacy_mrns"]), _tok_pipe(d["mapped_mrns"])
    if lm is None or mm is None: return _fail_rec(s)
    um = sorted(set(lm).difference(mm))
    return {"task_id": s, "status": "valid", "unmapped": um, "complete": len(um) == 0}

def v_reid(s: str, d: dict[str, Any]) -> dict[str, Any]:
    gs = _num_pipe(d["group_sizes"])
    if gs is None or any(x <= 0 for x in gs): return _fail_rec(s)
    mn = min(gs)
    return {"task_id": s, "status": "valid", "k_anon": mn, "safe": (mn >= 5)}

def v_empi(s: str, d: dict[str, Any]) -> dict[str, Any]:
    nm, db, zp = d["name_match"], d["dob_match"], d["zip_match"]
    if type(nm) is not bool or type(db) is not bool or type(zp) is not bool: return _fail_rec(s)
    sc = (5 if nm else 0) + (4 if db else 0) + (2 if zp else 0)
    return {"task_id": s, "status": "valid", "score": sc, "match": (sc >= 9)}

def v_twin(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sd, sf = d["same_dob"], d["same_first"]
    if type(sd) is not bool or type(sf) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "block_merge": (sd and not sf)}

def v_42cfr(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cd, hn = d["consent_days"], d["has_notice"]
    if type(cd) is not int or type(hn) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "compliant": (cd >= 0 and hn)}

def v_ccda(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ph, ho = d["phi_hits"], d["header_ok"]
    if type(ph) is not int or ph < 0 or type(ho) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "clean": (ph == 0 and ho)}

def v_smart(s: str, d: dict[str, Any]) -> dict[str, Any]:
    al, rq = _tok_pipe(d["allowed_sc"]), _tok_pipe(d["req_sc"])
    if al is None or rq is None: return _fail_rec(s)
    bd = sorted(set(rq).difference(al))
    return {"task_id": s, "status": "valid", "denied_scopes": bd, "ok": len(bd) == 0}

def v_atna(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ei, hr = _tok_pipe(d["event_ids"]), d["has_rfc5424"]
    if ei is None or type(hr) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "event_count": len(ei), "compliant": hr}

def v_usb(s: str, d: dict[str, Any]) -> dict[str, Any]:
    en, hs = d["encrypted"], d["has_sha"]
    if type(en) is not bool or type(hs) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "ready": (en and hs)}

def v_deid(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cr, bp = _tok_pipe(d["cols_req"]), _tok_pipe(d["blocked_phi"])
    if cr is None or bp is None: return _fail_rec(s)
    ht = sorted(set(cr).intersection(bp))
    return {"task_id": s, "status": "valid", "blocked_hits": ht, "safe": len(ht) == 0}

def v_baa(s: str, d: dict[str, Any]) -> dict[str, Any]:
    vn, bs = _tok_pipe(d["vendors"]), _tok_pipe(d["baa_signed"])
    if vn is None or bs is None: return _fail_rec(s)
    ms = sorted(set(vn).difference(bs))
    return {"task_id": s, "status": "valid", "unsigned": ms, "compliant": len(ms) == 0}

def v_hc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ag, lo = d["age"], d["los_days"]
    if type(ag) is not int or type(lo) is not int or ag < 0 or lo < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "eligible": (ag >= 18 and lo >= 1)}

def v_ed(s: str, d: dict[str, Any]) -> dict[str, Any]:
    lw, ar = d["lwbs_cnt"], d["arrivals"]
    if type(lw) is not int or type(ar) is not int or ar <= 0 or lw < 0 or lw > ar: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "lwbs_bps": (lw * 10000) // ar}

def v_dea(s: str, d: dict[str, Any]) -> dict[str, Any]:
    op, rc, dp, ws = d["open_q"], d["recv_q"], d["disp_q"], d["waste_q"]
    if type(op) is not int or type(rc) is not int or type(dp) is not int or type(ws) is not int or min(op, rc, dp, ws) < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "close_q": (op + rc) - (dp + ws)}

def v_f41(s: str, d: dict[str, Any]) -> dict[str, Any]:
    qm, wt = d["qty_mg"], d["witnesses"]
    if type(qm) is not int or type(wt) is not int or qm <= 0 or wt < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "compliant": (wt >= 2)}

def v_rec(s: str, d: dict[str, Any]) -> dict[str, Any]:
    rl, sl = _tok_pipe(d["recalled_lots"]), _tok_pipe(d["stock_lots"])
    if rl is None or sl is None: return _fail_rec(s)
    ht = sorted(set(rl).intersection(sl))
    return {"task_id": s, "status": "valid", "affected_lots": ht, "quarantine": len(ht) > 0}

CHECKERS = {
    "med-cgm-wearable-csv-time-in-range": v_cgm,
    "med-smart-scheduling-links-feed": v_slot,
    "med-patient-intake-csv-to-fhir": v_int,
    "med-synthea-synthetic-cohort-audit": v_syn,
    "med-ehr-migration-mrn-crosswalk": v_mrn,
    "med-hipaa-linkage-reid-risk-calc": v_reid,
    "med-empi-fellegi-sunter-match-score": v_empi,
    "med-empi-twin-false-merge-guard": v_twin,
    "med-42cfr-part2-consent-redisclosure": v_42cfr,
    "med-ccda-deid-narrative-scrub-lint": v_ccda,
    "med-ehr-api-oauth-scope-audit": v_smart,
    "med-atna-syslog-rfc5424-xml-audit": v_atna,
    "med-ehr-usb-media-export-manifest": v_usb,
    "med-deid-csv-column-policy-enforcer": v_deid,
    "med-hipaa-baa-vendor-inventory-audit": v_baa,
    "med-hcahps-survey-sample-exclusions": v_hc,
    "med-ed-lwbs-boarding-time-metrics": v_ed,
    "med-dea-perpetual-inventory-tieout": v_dea,
    "med-dea-form41-wastage-witness-log": v_f41,
    "med-fda-drug-recall-lot-stock-match": v_rec,
}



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
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if wf is None:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
        elif s.startswith("- ") and ": " in s:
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
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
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
