#!/usr/bin/env python3
"""Deterministic renderer for n94-health-adm-01 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_send(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, rc = f["domain"], _plist(f["req_cols"])
    if dm not in ("TS", "DM", "LB", "MI") or not rc: return _inv(wf)
    return {"task_id": wf, "status": "valid", "domain": dm, "col_cnt": len(rc)}

def _r_dsmb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, fr = f["screened"], _pints(f["fail_rand"])
    if type(sc) is not int or sc < 0 or not fr or len(fr) != 2: return _inv(wf)
    return {"task_id": wf, "status": "valid", "balanced": sc == sum(fr), "delta": sc - sum(fr)}

def _r_edc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    uc, oq = f["uncoded"], f["open_qry"]
    if type(uc) is not int or type(oq) is not int or uc < 0 or oq < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "lock_ready": uc == 0 and oq == 0}

def _r_epi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = _pints(f["tp_fn"]), _pints(f["fp_tn"])
    if not a or not b or len(a) != 2 or len(b) != 2: return _inv(wf)
    tp, fn = a
    fp, tn = b
    if tp + fn == 0 or fp + tn == 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sens_pct": (tp * 100) // (tp + fn), "spec_pct": (tn * 100) // (fp + tn)}

def _r_etmf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, rq = _plist(f["present"]), _plist(f["required"])
    if not pr or not rq: return _inv(wf)
    miss = len(set(rq) - set(pr))
    return {"task_id": wf, "status": "valid", "missing_cnt": miss, "complete": miss == 0}

def _r_rbac(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rl, pf = f["role"], f["phi_fields"]
    if rl not in ("billing", "nurse", "analyst") or type(pf) is not int or pf < 0: return _inv(wf)
    lim = {"billing": 4, "nurse": 10, "analyst": 0}[rl]
    return {"task_id": wf, "status": "valid", "role": rl, "min_nec_ok": pf <= lim}

def _r_hmac(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ta, tb = _plist(f["tbl_a"]), _plist(f["tbl_b"])
    if not ta or not tb: return _inv(wf)
    return {"task_id": wf, "status": "valid", "matched": len(set(ta) & set(tb)), "parity_ok": set(ta) == set(tb)}

def _r_sh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    found, red = f["ids_found"], f["redacted"]
    if type(found) is not int or type(red) is not int or found < 0 or red < 0 or red > found: return _inv(wf)
    return {"task_id": wf, "status": "valid", "leaked_ids": found - red, "safe_harbor": found == red}

def _r_phi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    en, rm = f["env"], f["real_mrn"]
    if en not in ("dev", "staging", "prod") or type(rm) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "violation": en != "prod" and rm}

def _r_mdm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mm, b6 = f["mime"], f["b64_ok"]
    if not _ok_text(mm) or type(b6) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "mime": mm.strip().lower(), "valid_obx": b6}

def _r_mfn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, mc = f["msg_type"], f["mfe_cnt"]
    if mt not in ("M02", "M05", "M08") or type(mc) is not int or mc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "msg_type": mt, "mfe_cnt": mc}

def _r_mllp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fr, fo = f["frames"], f["framed_ok"]
    if type(fr) is not int or fr < 0 or type(fo) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "frames": fr, "mllp_ok": fo}

def _r_esc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rt, he = f["raw_txt"], f["has_esc"]
    if not _ok_text(rt) or type(he) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "has_esc": he or ("|S|" in rt), "char_len": len(rt.strip())}

def _r_nte(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pt, nc = f["parent"], f["nte_cnt"]
    if pt not in ("PID", "OBR", "OBX", "RXE") or type(nc) is not int or nc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "parent": pt, "nte_cnt": nc}

def _r_icd_f(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cd, mp = f["code"], f["match_pct"]
    if not _ok_text(cd) or type(mp) is not int or not (0 <= mp <= 100): return _inv(wf)
    return {"task_id": wf, "status": "valid", "code": cd.strip().upper(), "qa_pass": mp >= 85}

def _r_kap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag, tt = f["agree"], f["total"]
    if type(ag) is not int or type(tt) is not int or tt <= 0 or ag < 0 or ag > tt: return _inv(wf)
    return {"task_id": wf, "status": "valid", "agree_pct": (ag * 100) // tt}

def _r_ccw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dx, wy = _plist(f["dx_codes"]), f["win_yrs"]
    if not dx or type(wy) is not int or wy not in (1, 2, 3): return _inv(wf)
    return {"task_id": wf, "status": "valid", "dx_cnt": len(dx), "win_yrs": wy}

def _r_elx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, ag = _plist(f["codes"]), f["age_grp"]
    if not cs or ag not in ("u50", "50_69", "70p"): return _inv(wf)
    pts = {"u50": 0, "50_69": 2, "70p": 3}[ag]
    return {"task_id": wf, "status": "valid", "code_cnt": len(cs), "age_pts": pts}

def _r_bio(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rv, st = _plist(f["revoked"]), _plist(f["stored"])
    if not rv or not st: return _inv(wf)
    hit = len(set(rv) & set(st))
    return {"task_id": wf, "status": "valid", "pull_cnt": hit, "action_req": hit > 0}

def _r_cfu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cl, vm = f["colonies"], f["vol_ml"]
    if type(cl) is not int or type(vm) is not int or cl < 0 or vm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cfu_per_ml": cl // vm}

HANDLERS = {
    "med-cdisc-send-nonclinical-ts-lint": _r_send,
    "med-dsmb-enrollment-dropout-tie": _r_dsmb,
    "med-edc-sdtm-meddra-whodrug-sync": _r_edc,
    "med-epi-2x2-diag-metrics-wilson-ci": _r_epi,
    "med-etmf-dia-artifact-completeness": _r_etmf,
    "med-hipaa-minimum-necessary-rbac": _r_rbac,
    "med-hipaa-pseudonym-hmac-consistency": _r_hmac,
    "med-hipaa-safeharbor-18id-scan": _r_sh,
    "med-hipaa-test-to-prod-phi-scanner": _r_phi,
    "med-hl7v2-mdm-txa-base64-integrity": _r_mdm,
    "med-hl7v2-mfm-mfn-masterfile-sync": _r_mfn,
    "med-hl7v2-mllp-frame-stream-split": _r_mllp,
    "med-hl7v2-msh-escape-roundtrip-codec": _r_esc,
    "med-hl7v2-nte-parent-segment-bind": _r_nte,
    "med-icd10-code-description-fuzzy-qa": _r_icd_f,
    "med-icd10-coder-agreement-kappa": _r_kap,
    "med-icd10cm-chronic-condition-ccw": _r_ccw,
    "med-icd10cm-elixhauser-charlson-map": _r_elx,
    "med-lab-biobank-consent-withdrawal": _r_bio,
    "med-lab-bioburden-membrane-cfu-calc": _r_cfu,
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
