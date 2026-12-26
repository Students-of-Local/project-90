#!/usr/bin/env python3
"""Deterministic renderer for n92-health-adm-03 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_cap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fv, hs = f["fhir_ver"], f["has_smart"]
    if not _ok_text(fv) or type(hs) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "r4_ok": fv.strip().startswith("4.0") and hs}

def _r_smt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc = _plist(f["scopes"])
    if not sc: return _inv(wf)
    return {"task_id": wf, "status": "valid", "scope_count": len(sc), "has_openid": "openid" in sc}

def _r_par(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sf, ff = _plist(f["src_fields"]), _plist(f["fhir_fields"])
    if not sf or not ff: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_fhir": len(set(sf) - set(ff))}

def _r_ded(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    es = _plist(f["entries"])
    if not es: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unique_entries": len(set(es)), "dups": len(es) - len(set(es))}

def _r_ips(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hv, rq = _plist(f["have_secs"]), _plist(f["req_secs"])
    if hv is None or not rq: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_secs": len(set(rq) - set(hv))}

def _r_ccd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ls = _plist(f["loincs"])
    if not ls: return _inv(wf)
    return {"task_id": wf, "status": "valid", "section_count": len(ls)}

def _r_bij(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ti, ri = _plist(f["text_ids"]), _plist(f["ref_ids"])
    if not ti or ri is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "bijection_ok": set(ti) == set(ri)}

def _r_ts(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tr = f["ts_raw"]
    if not _ok_text(tr) or len(tr.strip()) < 8 or not _is_digits(tr.strip()[:8]): return _inv(wf)
    s = tr.strip()
    return {"task_id": wf, "status": "valid", "iso_date": f"{s[:4]}-{s[4:6]}-{s[6:8]}"}

def _r_nf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fl, hv = f["flavor"], f["has_value"]
    if fl not in ("UNK", "NI", "MSK", "NA", "ASKU", "NASK") or type(hv) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "valid_nullflavor": not hv}

def _r_oid(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    oi, ha = f["oid"], f["has_auth"]
    if not _ok_text(oi) or "." not in oi or type(ha) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "header_ok": ha, "oid": oi.strip()}

def _r_piv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, pr = f["dose_mg"], f["period_hr"]
    if type(dm) is not int or type(pr) is not int or dm <= 0 or pr <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "daily_mg": (dm * 24) // pr}

def _r_lab(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lc, vx = f["loinc"], f["val_x10"]
    if not _ok_text(lc) or "-" not in lc or type(vx) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "loinc": lc.strip(), "val_x10": vx}

def _r_tef(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    u, tl = f["url"], f["tls_ok"]
    if not _ok_text(u) or type(tl) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "endpoint_ok": u.startswith("https://") and tl}

def _r_tl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = _plist(f["doc_ids"])
    if not ds: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unique_docs": len(set(ds))}

def _r_udi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    u = f["udi_str"]
    if not _ok_text(u): return _inv(wf)
    return {"task_id": wf, "status": "valid", "udi_len": len(u.strip()), "has_di": "(01)" in u}

def _r_dir(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ad, dv = f["addr"], f["days_valid"]
    if not _ok_text(ad) or "@" not in ad or type(dv) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "trust_ok": dv > 0}

def _r_dcm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    u = f["uid"]
    if not _ok_text(u): return _inv(wf)
    s = u.strip()
    ok = len(s) <= 64 and all(("0" <= c <= "9") or c == "." for c in s) and not s.startswith(".") and not s.endswith(".")
    return {"task_id": wf, "status": "valid", "uid_valid": ok}

def _r_ncp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rw = f["raw_str"]
    if not _ok_text(rw) or len(rw.strip()) < 2: return _inv(wf)
    s = rw.strip()
    pos = {"{": "0", "A": "1", "B": "2", "C": "3", "D": "4", "E": "5", "F": "6", "G": "7", "H": "8", "I": "9"}
    neg = {"}": "0", "J": "1", "K": "2", "L": "3", "M": "4", "N": "5", "O": "6", "P": "7", "Q": "8", "R": "9"}
    last = s[-1]
    body = s[:-1]
    if not _is_digits(body): return _inv(wf)
    if last in pos: return {"task_id": wf, "status": "valid", "cents": int(body + pos[last])}
    if last in neg: return {"task_id": wf, "status": "valid", "cents": -int(body + neg[last])}
    return _inv(wf)

def _r_rx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mt, hd = f["msg_type"], f["has_drug"]
    if mt not in ("NewRx", "RxChange", "CancelRx", "RxFill") or type(hd) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "script_ok": hd, "msg_type": mt}

def _r_834(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ic, mi = f["ins_code"], f["member_id"]
    if ic not in ("021", "001", "024") or not _ok_text(mi): return _inv(wf)
    act = {"021": "add", "001": "change", "024": "term"}[ic]
    return {"task_id": wf, "status": "valid", "action": act, "member_id": mi.strip()}

HANDLERS = {
    "med-fhir-capabilitystatement-lint": _r_cap,
    "med-smart-wellknown-config-lint": _r_smt,
    "med-hl7v2-to-fhir-r4-bundle-parity": _r_par,
    "med-fhir-bundle-entity-dedup-merge": _r_ded,
    "med-fhir-composition-ips-sections": _r_ips,
    "med-ccda-ccd-required-sections": _r_ccd,
    "med-ccda-narrative-entry-id-biject": _r_bij,
    "med-ccda-effectivetime-iso8601": _r_ts,
    "med-ccda-nullflavor-conformance": _r_nf,
    "med-ccda-header-custodian-author": _r_oid,
    "med-ccda-med-section-pivl-extract": _r_piv,
    "med-ccda-lab-results-organizer-csv": _r_lab,
    "med-tefca-qhin-directory-endpoint": _r_tef,
    "med-ccda-dedup-patient-timeline": _r_tl,
    "med-ccda-implant-udi-device-extract": _r_udi,
    "med-direct-smime-address-trust-lint": _r_dir,
    "med-dicom-uid-hierarchy-audit": _r_dcm,
    "med-ncpdp-d0-overpunch-signed-cents": _r_ncp,
    "med-ncpdp-script-newrx-xml-lint": _r_rx,
    "med-x12-834-benefit-enroll-parse": _r_834,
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
