#!/usr/bin/env python3
"""Independent clean-room verifier for n92-health-adm-03 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "FHIR R4 CapabilityStatement (/metadata) vs US Core & SMART requirements": "med-fhir-capabilitystatement-lint",
    "SMART on FHIR /.well-known/smart-configuration JSON & scope validator": "med-smart-wellknown-config-lint",
    "Source HL7 v2 ORU/ADT JSON vs converted FHIR R4 Bundle field-parity check": "med-hl7v2-to-fhir-r4-bundle-parity",
    "FHIR R4 Bundle duplicate Patient/Practitioner entries to lossless dedup": "med-fhir-bundle-entity-dedup-merge",
    "International Patient Summary (IPS) FHIR Bundle Composition section check": "med-fhir-composition-ips-sections",
    "C-CDA R2.1 CCD XML required templateIds & section LOINC presence audit": "med-ccda-ccd-required-sections",
    "C-CDA XML <text> ID attributes vs <originalText><reference> bijection": "med-ccda-narrative-entry-id-biject",
    "C-CDA TS/IVL_TS effectiveTime (YYYYMMDDHHMMSS-ZZZZ) to ISO-8601 & bounds": "med-ccda-effectivetime-iso8601",
    "C-CDA XML nullFlavor (UNK/NI/MSK/NA/ASKU/NASK) conformance & value check": "med-ccda-nullflavor-conformance",
    "C-CDA Discharge/Referral/Progress Note header OID & authenticator lint": "med-ccda-header-custodian-author",
    "C-CDA Medication section <substanceAdministration> dose & PIVL_TS parser": "med-ccda-med-section-pivl-extract",
    "C-CDA Results section <organizer>/<observation> LOINC & ref-range CSV": "med-ccda-lab-results-organizer-csv",
    "TEFCA QHIN / Carequality RCE directory XML/JSON OID & TLS endpoint lint": "med-tefca-qhin-directory-endpoint",
    "Multi-facility C-CDA CCD documents per patient to deduplicated timeline JSON": "med-ccda-dedup-patient-timeline",
    "C-CDA Procedures section <participantRole> UDI carrier string extractor": "med-ccda-implant-udi-device-extract",
    "Direct HISP address directory & DNS/LDAP trust-anchor certificate audit": "med-direct-smime-address-trust-lint",
    "DICOM metadata tag dump to UID syntax & Study/Series/SOP hierarchy audit": "med-dicom-uid-hierarchy-audit",
    "NCPDP D.0 EBCDIC signed-overpunch numeric dollar fields to exact cents": "med-ncpdp-d0-overpunch-signed-cents",
    "NCPDP SCRIPT v2017071 NewRx/RxChange/CancelRx/RxFill XML schema lint": "med-ncpdp-script-newrx-xml-lint",
    "X12 834 Benefit Enrollment file (INS/DTP/HD/REF*0F) to member delta CSV": "med-x12-834-benefit-enroll-parse",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "med-fhir-capabilitystatement-lint": ('fhir_ver', 'has_smart'),
    "med-smart-wellknown-config-lint": ('scopes',),
    "med-hl7v2-to-fhir-r4-bundle-parity": ('src_fields', 'fhir_fields'),
    "med-fhir-bundle-entity-dedup-merge": ('entries',),
    "med-fhir-composition-ips-sections": ('have_secs', 'req_secs'),
    "med-ccda-ccd-required-sections": ('loincs',),
    "med-ccda-narrative-entry-id-biject": ('text_ids', 'ref_ids'),
    "med-ccda-effectivetime-iso8601": ('ts_raw',),
    "med-ccda-nullflavor-conformance": ('flavor', 'has_value'),
    "med-ccda-header-custodian-author": ('oid', 'has_auth'),
    "med-ccda-med-section-pivl-extract": ('dose_mg', 'period_hr'),
    "med-ccda-lab-results-organizer-csv": ('loinc', 'val_x10'),
    "med-tefca-qhin-directory-endpoint": ('url', 'tls_ok'),
    "med-ccda-dedup-patient-timeline": ('doc_ids',),
    "med-ccda-implant-udi-device-extract": ('udi_str',),
    "med-direct-smime-address-trust-lint": ('addr', 'days_valid'),
    "med-dicom-uid-hierarchy-audit": ('uid',),
    "med-ncpdp-d0-overpunch-signed-cents": ('raw_str',),
    "med-ncpdp-script-newrx-xml-lint": ('msg_type', 'has_drug'),
    "med-x12-834-benefit-enroll-parse": ('ins_code', 'member_id'),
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
    if wf == "med-fhir-capabilitystatement-lint":
        fv, hs = f["fhir_ver"], f["has_smart"]
        if not _str_ok(fv) or type(hs) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "r4_ok": fv.strip().startswith("4.0") and hs}
    if wf == "med-smart-wellknown-config-lint":
        sc = _tok_pipe(f["scopes"])
        if not sc: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "scope_count": len(sc), "has_openid": "openid" in sc}
    if wf == "med-hl7v2-to-fhir-r4-bundle-parity":
        sf, ff = _tok_pipe(f["src_fields"]), _tok_pipe(f["fhir_fields"])
        if not sf or not ff: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_fhir": len(set(sf) - set(ff))}
    if wf == "med-fhir-bundle-entity-dedup-merge":
        es = _tok_pipe(f["entries"])
        if not es: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unique_entries": len(set(es)), "dups": len(es) - len(set(es))}
    if wf == "med-fhir-composition-ips-sections":
        hv, rq = _tok_pipe(f["have_secs"]), _tok_pipe(f["req_secs"])
        if hv is None or not rq: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_secs": len(set(rq) - set(hv))}
    if wf == "med-ccda-ccd-required-sections":
        ls = _tok_pipe(f["loincs"])
        if not ls: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "section_count": len(ls)}
    if wf == "med-ccda-narrative-entry-id-biject":
        ti, ri = _tok_pipe(f["text_ids"]), _tok_pipe(f["ref_ids"])
        if not ti or ri is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "bijection_ok": set(ti) == set(ri)}
    if wf == "med-ccda-effectivetime-iso8601":
        tr = f["ts_raw"]
        if not _str_ok(tr) or len(tr.strip()) < 8 or not _ascii_int(tr.strip()[:8]): return _fail_rec(wf)
        s = tr.strip()
        return {"task_id": wf, "status": "valid", "iso_date": f"{s[:4]}-{s[4:6]}-{s[6:8]}"}
    if wf == "med-ccda-nullflavor-conformance":
        fl, hv = f["flavor"], f["has_value"]
        if fl not in ("UNK", "NI", "MSK", "NA", "ASKU", "NASK") or type(hv) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "valid_nullflavor": not hv}
    if wf == "med-ccda-header-custodian-author":
        oi, ha = f["oid"], f["has_auth"]
        if not _str_ok(oi) or "." not in oi or type(ha) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "header_ok": ha, "oid": oi.strip()}
    if wf == "med-ccda-med-section-pivl-extract":
        dm, pr = f["dose_mg"], f["period_hr"]
        if type(dm) is not int or type(pr) is not int or dm <= 0 or pr <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "daily_mg": (dm * 24) // pr}
    if wf == "med-ccda-lab-results-organizer-csv":
        lc, vx = f["loinc"], f["val_x10"]
        if not _str_ok(lc) or "-" not in lc or type(vx) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "loinc": lc.strip(), "val_x10": vx}
    if wf == "med-tefca-qhin-directory-endpoint":
        u, tl = f["url"], f["tls_ok"]
        if not _str_ok(u) or type(tl) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "endpoint_ok": u.startswith("https://") and tl}
    if wf == "med-ccda-dedup-patient-timeline":
        ds = _tok_pipe(f["doc_ids"])
        if not ds: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unique_docs": len(set(ds))}
    if wf == "med-ccda-implant-udi-device-extract":
        u = f["udi_str"]
        if not _str_ok(u): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "udi_len": len(u.strip()), "has_di": "(01)" in u}
    if wf == "med-direct-smime-address-trust-lint":
        ad, dv = f["addr"], f["days_valid"]
        if not _str_ok(ad) or "@" not in ad or type(dv) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "trust_ok": dv > 0}
    if wf == "med-dicom-uid-hierarchy-audit":
        u = f["uid"]
        if not _str_ok(u): return _fail_rec(wf)
        s = u.strip()
        ok = len(s) <= 64 and all(("0" <= c <= "9") or c == "." for c in s) and not s.startswith(".") and not s.endswith(".")
        return {"task_id": wf, "status": "valid", "uid_valid": ok}
    if wf == "med-ncpdp-d0-overpunch-signed-cents":
        rw = f["raw_str"]
        if not _str_ok(rw) or len(rw.strip()) < 2: return _fail_rec(wf)
        s = rw.strip()
        pos = {"{": "0", "A": "1", "B": "2", "C": "3", "D": "4", "E": "5", "F": "6", "G": "7", "H": "8", "I": "9"}
        neg = {"}": "0", "J": "1", "K": "2", "L": "3", "M": "4", "N": "5", "O": "6", "P": "7", "Q": "8", "R": "9"}
        if not _ascii_int(s[:-1]): return _fail_rec(wf)
        if s[-1] in pos: return {"task_id": wf, "status": "valid", "cents": int(s[:-1] + pos[s[-1]])}
        if s[-1] in neg: return {"task_id": wf, "status": "valid", "cents": -int(s[:-1] + neg[s[-1]])}
        return _fail_rec(wf)
    if wf == "med-ncpdp-script-newrx-xml-lint":
        mt, hd = f["msg_type"], f["has_drug"]
        if mt not in ("NewRx", "RxChange", "CancelRx", "RxFill") or type(hd) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "script_ok": hd, "msg_type": mt}
    ic, mi = f["ins_code"], f["member_id"]
    if ic not in ("021", "001", "024") or not _str_ok(mi): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "action": {"021": "add", "001": "change", "024": "term"}[ic], "member_id": mi.strip()}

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
