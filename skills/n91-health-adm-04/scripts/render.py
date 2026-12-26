#!/usr/bin/env python3
"""Deterministic renderer for n91-health-adm-04 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_cgm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _pints(f["readings"])
    if rs is None: return _inv(wf)
    in_r = sum(1 for x in rs if 70 <= x <= 180)
    return {"task_id": wf, "status": "valid", "tir_pct": (in_r * 100) // len(rs), "count": len(rs)}

def _r_slot(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, op = _plist(f["slot_types"]), f["open_slots"]
    if st is None or type(op) is not int or op < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "types": len(set(st)), "open_slots": op}

def _r_int(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fs = _plist(f["fields_seen"])
    if fs is None: return _inv(wf)
    req = {"name", "dob", "member_id"}
    miss = sorted(req - set(fs))
    return {"task_id": wf, "status": "valid", "missing": miss, "ready": not miss}

def _r_syn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, es = _plist(f["patient_ids"]), _plist(f["enc_pids"])
    if ps is None or es is None: return _inv(wf)
    orp = sorted(set(es) - set(ps))
    return {"task_id": wf, "status": "valid", "orphans": orp, "ok": not orp}

def _r_mrn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lm, mm = _plist(f["legacy_mrns"]), _plist(f["mapped_mrns"])
    if lm is None or mm is None: return _inv(wf)
    unm = sorted(set(lm) - set(mm))
    return {"task_id": wf, "status": "valid", "unmapped": unm, "complete": not unm}

def _r_reid(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gs = _pints(f["group_sizes"])
    if gs is None or any(x <= 0 for x in gs): return _inv(wf)
    k = min(gs)
    return {"task_id": wf, "status": "valid", "k_anon": k, "safe": k >= 5}

def _r_empi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nm, db, zp = f["name_match"], f["dob_match"], f["zip_match"]
    if type(nm) is not bool or type(db) is not bool or type(zp) is not bool: return _inv(wf)
    sc = (5 if nm else 0) + (4 if db else 0) + (2 if zp else 0)
    return {"task_id": wf, "status": "valid", "score": sc, "match": sc >= 9}

def _r_twin(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sd, sf = f["same_dob"], f["same_first"]
    if type(sd) is not bool or type(sf) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "block_merge": (sd and not sf)}

def _r_42cfr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cd, hn = f["consent_days"], f["has_notice"]
    if type(cd) is not int or type(hn) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "compliant": (cd >= 0 and hn)}

def _r_ccda(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ph, ho = f["phi_hits"], f["header_ok"]
    if type(ph) is not int or ph < 0 or type(ho) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "clean": (ph == 0 and ho)}

def _r_smart(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    al, rq = _plist(f["allowed_sc"]), _plist(f["req_sc"])
    if al is None or rq is None: return _inv(wf)
    bad = sorted(set(rq) - set(al))
    return {"task_id": wf, "status": "valid", "denied_scopes": bad, "ok": not bad}

def _r_atna(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ei, hr = _plist(f["event_ids"]), f["has_rfc5424"]
    if ei is None or type(hr) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "event_count": len(ei), "compliant": hr}

def _r_usb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    en, hs = f["encrypted"], f["has_sha"]
    if type(en) is not bool or type(hs) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ready": (en and hs)}

def _r_deid(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cr, bp = _plist(f["cols_req"]), _plist(f["blocked_phi"])
    if cr is None or bp is None: return _inv(wf)
    leak = sorted(set(cr) & set(bp))
    return {"task_id": wf, "status": "valid", "blocked_hits": leak, "safe": not leak}

def _r_baa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vn, bs = _plist(f["vendors"]), _plist(f["baa_signed"])
    if vn is None or bs is None: return _inv(wf)
    miss = sorted(set(vn) - set(bs))
    return {"task_id": wf, "status": "valid", "unsigned": miss, "compliant": not miss}

def _r_hc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag, lo = f["age"], f["los_days"]
    if type(ag) is not int or type(lo) is not int or ag < 0 or lo < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "eligible": (ag >= 18 and lo >= 1)}

def _r_ed(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lw, ar = f["lwbs_cnt"], f["arrivals"]
    if type(lw) is not int or type(ar) is not int or ar <= 0 or lw < 0 or lw > ar: return _inv(wf)
    return {"task_id": wf, "status": "valid", "lwbs_bps": (lw * 10000) // ar}

def _r_dea(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op, rc, dp, ws = f["open_q"], f["recv_q"], f["disp_q"], f["waste_q"]
    if any(type(x) is not int or x < 0 for x in (op, rc, dp, ws)): return _inv(wf)
    return {"task_id": wf, "status": "valid", "close_q": op + rc - dp - ws}

def _r_f41(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    qm, wt = f["qty_mg"], f["witnesses"]
    if type(qm) is not int or type(wt) is not int or qm <= 0 or wt < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "compliant": wt >= 2}

def _r_rec(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rl, sl = _plist(f["recalled_lots"]), _plist(f["stock_lots"])
    if rl is None or sl is None: return _inv(wf)
    hits = sorted(set(rl) & set(sl))
    return {"task_id": wf, "status": "valid", "affected_lots": hits, "quarantine": bool(hits)}

HANDLERS = {
    "med-cgm-wearable-csv-time-in-range": _r_cgm,
    "med-smart-scheduling-links-feed": _r_slot,
    "med-patient-intake-csv-to-fhir": _r_int,
    "med-synthea-synthetic-cohort-audit": _r_syn,
    "med-ehr-migration-mrn-crosswalk": _r_mrn,
    "med-hipaa-linkage-reid-risk-calc": _r_reid,
    "med-empi-fellegi-sunter-match-score": _r_empi,
    "med-empi-twin-false-merge-guard": _r_twin,
    "med-42cfr-part2-consent-redisclosure": _r_42cfr,
    "med-ccda-deid-narrative-scrub-lint": _r_ccda,
    "med-ehr-api-oauth-scope-audit": _r_smart,
    "med-atna-syslog-rfc5424-xml-audit": _r_atna,
    "med-ehr-usb-media-export-manifest": _r_usb,
    "med-deid-csv-column-policy-enforcer": _r_deid,
    "med-hipaa-baa-vendor-inventory-audit": _r_baa,
    "med-hcahps-survey-sample-exclusions": _r_hc,
    "med-ed-lwbs-boarding-time-metrics": _r_ed,
    "med-dea-perpetual-inventory-tieout": _r_dea,
    "med-dea-form41-wastage-witness-log": _r_f41,
    "med-fda-drug-recall-lot-stock-match": _r_rec,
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
