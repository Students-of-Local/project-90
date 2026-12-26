#!/usr/bin/env python3
"""Deterministic renderer for n93-health-adm-02 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_sn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, ic = f["snomed"], f["icd10"]
    if not _ok_text(sn) or not _ok_text(ic): return _inv(wf)
    return {"task_id": wf, "status": "valid", "snomed": sn.strip(), "icd10": ic.strip().upper()}

def _r_om(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    c, v = f["concepts"], f["valid_n"]
    if type(c) is not int or type(v) is not int or c <= 0 or v < 0 or v > c: return _inv(wf)
    return {"task_id": wf, "status": "valid", "invalid_n": c - v}

def _r_nh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    d, n = f["ddd_x10"], f["days_n"]
    if type(d) is not int or type(n) is not int or d < 0 or n <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "rate_x10": d // n}

def _r_uc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v, u = f["val_x10"], f["unit"]
    if type(v) is not int or v < 0 or u not in ("mg/dL", "mmol/L", "g/L"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "val_x10": v, "unit": u}

def _r_sc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, k = f["code_str"], f["kind"]
    if not _ok_text(cs) or k not in ("ICD", "CPT", "LOINC", "NDC"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "code_str": cs.strip(), "kind": k}

def _r_icf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, q = f["domain"], f["qual"]
    if dm not in ("b", "s", "d", "e") or type(q) is not int or not (0 <= q <= 4): return _inv(wf)
    return {"task_id": wf, "status": "valid", "domain": dm, "qual": q}

def _r_mrt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rx, ck = f["rxcui"], f["class_kind"]
    if not _ok_text(rx) or ck not in ("MoA", "PE", "EPC"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "rxcui": rx.strip(), "class_kind": ck}

def _r_cpt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pid, cnt = f["proc_id"], f["cpt_cnt"]
    if not _ok_text(pid) or type(cnt) is not int or cnt < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "proc_id": pid.strip(), "has_map": cnt > 0}

def _r_ndc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    q, bu = f["qty"], f["base_unit"]
    if type(q) is not int or q <= 0 or bu not in ("mL", "g", "EA", "IU"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "qty": q, "base_unit": bu}

def _r_tm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dr, fl = f["drug"], f["flagged"]
    if not _ok_text(dr) or type(fl) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "drug": dr.strip(), "flagged": fl}

def _r_dr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rt, mx = f["rate_x10"], f["max_x10"]
    if type(rt) is not int or type(mx) is not int or rt < 0 or mx <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "in_range": rt <= mx}

def _r_ref(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mb, ac = _plist(f["members"]), _plist(f["active"])
    if not mb or ac is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "inactive_n": len(set(mb) - set(ac))}

def _r_atc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rx, at = f["rxcui"], f["atc_code"]
    if not _ok_text(rx) or not _ok_text(at): return _inv(wf)
    return {"task_id": wf, "status": "valid", "rxcui": rx.strip(), "atc_code": at.strip().upper()}

def _r_cs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v1, v2 = _plist(f["v1_codes"]), _plist(f["v2_codes"])
    if not v1 or not v2: return _inv(wf)
    return {"task_id": wf, "status": "valid", "added_n": len(set(v2) - set(v1))}

def _r_siu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["slot_a"], f["slot_b"]
    if not _ok_text(a) or not _ok_text(b): return _inv(wf)
    return {"task_id": wf, "status": "valid", "collision": a.strip() == b.strip()}

def _r_qbp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    q, m = f["qpd_id"], f["msa_id"]
    if not _ok_text(q) or not _ok_text(m): return _inv(wf)
    return {"task_id": wf, "status": "valid", "matched": q.strip() == m.strip()}

def _r_rde(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sg, ok = _plist(f["segs"]), f["ok_flag"]
    if not sg or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "seg_count": len(sg), "ok_flag": ok}

def _r_ts(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tr, tz = f["ts_raw"], f["tz_off"]
    if not _ok_text(tr) or not _ok_text(tz): return _inv(wf)
    return {"task_id": wf, "status": "valid", "ts_raw": tr.strip(), "tz_off": tz.strip()}

def _r_eob(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    b, p = f["billed_c"], f["paid_c"]
    if type(b) is not int or type(p) is not int or b < 0 or p < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "patient_c": max(0, b - p)}

def _r_blk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn, er = f["files_n"], f["errors_n"]
    if type(fn) is not int or type(er) is not int or fn <= 0 or er < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "export_ok": er == 0}

HANDLERS = {
    "med-snomed-to-icd10-rf2-map-eval": _r_sn,
    "med-omop-cdm-vocab-integrity-audit": _r_om,
    "med-nhsn-au-ar-cda-antimicrobial": _r_nh,
    "med-ucum-lab-ref-range-unit-unify": _r_uc,
    "med-messy-spreadsheet-code-scrubber": _r_sc,
    "med-icf-who-functioning-qualifier": _r_icf,
    "med-rxnorm-med-rt-mechanism-map": _r_mrt,
    "med-snomed-to-cpt-procedure-crosswalk": _r_cpt,
    "med-ndc-package-size-unit-norm": _r_ndc,
    "med-rxnorm-tallman-lettering-lint": _r_tm,
    "med-ucum-dose-rate-unit-validate": _r_dr,
    "med-snomed-refset-tsv-membership": _r_ref,
    "med-rxnorm-formulary-class-va-atc": _r_atc,
    "med-terminology-fhir-cs-diff-report": _r_cs,
    "med-hl7v2-siu-appointment-collision": _r_siu,
    "med-hl7v2-qbp-q11-rsp-k11-match": _r_qbp,
    "med-hl7v2-rde-ras-pharmacy-parse": _r_rde,
    "med-hl7v2-ts-timezone-iso8601-norm": _r_ts,
    "med-fhir-carin-bb-eob-reconcile": _r_eob,
    "med-fhir-bulk-ndjson-export-audit": _r_blk,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
