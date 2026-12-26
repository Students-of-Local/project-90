#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-health-adm-03 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

DG_RE = re.compile(r"^[0-9]+$")
TOPO_RE = re.compile(r"^C[0-9]{2}\.[0-9]$")
MORPH_RE = re.compile(r"^[0-9]{4}/[0-9]$")
BCP_RE = re.compile(r"^[a-z]{2,3}(-[A-Z]{2})?$")
FDI_TO_UNIV = {
    "18": "1", "17": "2", "16": "3", "15": "4", "14": "5", "13": "6", "12": "7", "11": "8",
    "21": "9", "22": "10", "23": "11", "24": "12", "25": "13", "26": "14", "27": "15", "28": "16",
}


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}


def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _split_p(v: Any) -> list[str] | None:
    if not _ok_s(v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return ps if ps else None


def _r_cvx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cv, mv = f.get("cvx"), f.get("mvx")
    if type(cv) is not int or cv <= 0 or not _ok_s(mv):
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "cvx": cv, "mvx": mv.strip().upper()}


def _r_icdo3(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp, mp = f.get("topography"), f.get("morphology")
    if not _ok_s(tp) or not _ok_s(mp):
        return _bad(wf)
    t_ok = bool(TOPO_RE.fullmatch(tp.strip().upper()))
    m_ok = bool(MORPH_RE.fullmatch(mp.strip()))
    return {"task_id": wf, "status": "valid", "valid": t_ok and m_ok, "behavior": mp.strip()[-1] if m_ok else "bad"}


def _r_mme(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mg, fac = f.get("daily_mg"), f.get("factor")
    if type(mg) is not int or mg < 0 or type(fac) is not int or fac <= 0:
        return _bad(wf)
    mme = mg * fac
    return {"task_id": wf, "status": "valid", "mme_daily": mme, "high_risk": mme >= 50}


def _r_beers(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    meds, flag = _split_p(f.get("meds")), _split_p(f.get("flagged"))
    if meds is None or flag is None:
        return _bad(wf)
    hits = sorted(set(meds) & set(flag))
    return {"task_id": wf, "status": "valid", "hit_count": len(hits), "hits": hits}


def _r_allergy(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sub, cls = f.get("substance"), f.get("code_system")
    if not _ok_s(sub) or not _ok_s(cls):
        return _bad(wf)
    cs = cls.strip().upper()
    if cs not in ("RXNORM", "UNII", "SNOMED"):
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "substance": sub.strip().lower(), "system": cs}


def _r_sig(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dose, freq = f.get("dose_mg"), f.get("per_day")
    if type(dose) is not int or dose <= 0 or type(freq) is not int or freq <= 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "daily_mg": dose * freq, "per_day": freq}


def _r_elr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    codes, trig = _split_p(f.get("codes")), _split_p(f.get("triggers"))
    if codes is None or trig is None:
        return _bad(wf)
    matched = sorted(set(codes) & set(trig))
    return {"task_id": wf, "status": "valid", "reportable": len(matched) > 0, "match_count": len(matched)}


def _r_radlex(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mod, rpid = f.get("modality"), f.get("rpid")
    if not _ok_s(mod) or not _ok_s(rpid):
        return _bad(wf)
    md = mod.strip().upper()
    if md not in ("CT", "MR", "XR", "US", "NM"):
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "modality": md, "mapped": rpid.strip().upper().startswith("RPID")}


def _r_dental(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fdi = f.get("fdi")
    if not _ok_s(fdi):
        return _bad(wf)
    uv = FDI_TO_UNIV.get(fdi.strip())
    if uv is None:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "fdi": fdi.strip(), "universal": uv}


def _r_bcp47(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tag = f.get("lang_tag")
    if not _ok_s(tag):
        return _bad(wf)
    parts = tag.strip().split("-")
    norm = parts[0].lower() + ("-" + parts[1].upper() if len(parts) == 2 else "")
    ok = bool(BCP_RE.fullmatch(norm))
    return {"task_id": wf, "status": "valid", "normalized": norm, "valid": ok}


def _r_ecqm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    man, rel = _split_p(f.get("manifest_oids")), _split_p(f.get("release_oids"))
    if man is None or rel is None:
        return _bad(wf)
    ms = sorted(set(man) - set(rel))
    return {"task_id": wf, "status": "valid", "missing_count": len(ms), "in_sync": not ms}


def _r_rf2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    eff, cut = f.get("effective_date"), f.get("cutoff_date")
    if type(eff) is not int or type(cut) is not int or eff < 19000101 or cut < 19000101:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "include": eff <= cut}


def _r_rxcui_ret(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    act, ret = _split_p(f.get("active")), _split_p(f.get("retired"))
    if act is None or ret is None:
        return _bad(wf)
    hits = sorted(set(act) & set(ret))
    return {"task_id": wf, "status": "valid", "retired_hits": len(hits), "clean": not hits}


def _r_smartset(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tot, dep = f.get("total_codes"), f.get("deprecated_codes")
    if type(tot) is not int or tot <= 0 or type(dep) is not int or dep < 0 or dep > tot:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "active_codes": tot - dep, "clean": dep == 0}


def _r_drg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    old_w, new_w = f.get("old_cases"), f.get("new_cases")
    if type(old_w) is not int or old_w < 0 or type(new_w) is not int or new_w < 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "delta": new_w - old_w, "increased": new_w > old_w}


def _r_loinc_map(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, an = f.get("specimen"), f.get("analyte")
    if not _ok_s(sp) or not _ok_s(an):
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "key": f"{sp.strip().lower()}:{an.strip().lower()}"}


def _r_cross(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, oc = f.get("allergy_class"), f.get("order_class")
    if not _ok_s(ac) or not _ok_s(oc):
        return _bad(wf)
    hit = ac.strip().lower() == oc.strip().lower()
    return {"task_id": wf, "status": "valid", "conflict": hit}


def _r_ddi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sev = f.get("severity")
    if not _ok_s(sev):
        return _bad(wf)
    sv = sev.strip().lower()
    if sv not in ("none", "minor", "moderate", "major"):
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "severity": sv, "alert": sv in ("moderate", "major")}


def _r_dictation(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    el, sla = f.get("elapsed_hours"), f.get("sla_hours")
    if type(el) is not int or el < 0 or type(sla) is not int or sla <= 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "met_sla": el <= sla, "overdue_hours": max(0, el - sla)}


def _r_dsm5(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    code = f.get("icd_code")
    if not _ok_s(code):
        return _bad(wf)
    cd = code.strip().upper()
    ok = bool(re.fullmatch(r"F[0-9]{2}(\.[0-9]{1,2})?", cd))
    return {"task_id": wf, "status": "valid", "code": cd, "valid_fcode": ok}


REQUIRED: dict[str, list[str]] = {
    "med-cvx-mvx-vis-vaccine-crosswalk": ["cvx", "mvx"],
    "med-icdo3-topography-morphology-edit": ["topography", "morphology"],
    "med-rxnorm-opioid-mme-table-join": ["daily_mg", "factor"],
    "med-rxnorm-beers-stoop-drug-flag": ["meds", "flagged"],
    "med-snomed-allergy-substance-class": ["substance", "code_system"],
    "med-ncpdp-structured-sig-json": ["dose_mg", "per_day"],
    "med-elr-reportable-loinc-snomed-map": ["codes", "triggers"],
    "med-radlex-rid-dicom-modality-map": ["modality", "rpid"],
    "med-dental-fdi-to-universal-tooth": ["fdi"],
    "med-bcp47-iso639-language-norm": ["lang_tag"],
    "med-ecqm-hqmf-valueset-oid-audit": ["manifest_oids", "release_oids"],
    "med-snomed-rf2-delta-to-snapshot": ["effective_date", "cutoff_date"],
    "med-rxnorm-rxcui-merge-retire-audit": ["active", "retired"],
    "med-ehr-order-set-deprecated-codes": ["total_codes", "deprecated_codes"],
    "med-drg-icd-cpt-annual-fy-cy-impact": ["old_cases", "new_cases"],
    "med-snomed-loinc-postcoord-mapping": ["specimen", "analyte"],
    "med-allergy-cross-sensitivity-table": ["allergy_class", "order_class"],
    "med-drug-interaction-ddi-table-join": ["severity"],
    "med-dictation-transcription-sla-audit": ["elapsed_hours", "sla_hours"],
    "med-dsm5-to-icd10cm-fcode-crosswalk": ["icd_code"],
}

HANDLERS = {
    "med-cvx-mvx-vis-vaccine-crosswalk": _r_cvx,
    "med-icdo3-topography-morphology-edit": _r_icdo3,
    "med-rxnorm-opioid-mme-table-join": _r_mme,
    "med-rxnorm-beers-stoop-drug-flag": _r_beers,
    "med-snomed-allergy-substance-class": _r_allergy,
    "med-ncpdp-structured-sig-json": _r_sig,
    "med-elr-reportable-loinc-snomed-map": _r_elr,
    "med-radlex-rid-dicom-modality-map": _r_radlex,
    "med-dental-fdi-to-universal-tooth": _r_dental,
    "med-bcp47-iso639-language-norm": _r_bcp47,
    "med-ecqm-hqmf-valueset-oid-audit": _r_ecqm,
    "med-snomed-rf2-delta-to-snapshot": _r_rf2,
    "med-rxnorm-rxcui-merge-retire-audit": _r_rxcui_ret,
    "med-ehr-order-set-deprecated-codes": _r_smartset,
    "med-drg-icd-cpt-annual-fy-cy-impact": _r_drg,
    "med-snomed-loinc-postcoord-mapping": _r_loinc_map,
    "med-allergy-cross-sensitivity-table": _r_cross,
    "med-drug-interaction-ddi-table-join": _r_ddi,
    "med-dictation-transcription-sla-audit": _r_dictation,
    "med-dsm5-to-icd10cm-fcode-crosswalk": _r_dsm5,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    raw = open(args[1], "r", encoding="utf-8").read() if (len(args) >= 2 and args[0] == "--input") else sys.stdin.read()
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
    print(json.dumps(render_payload(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
