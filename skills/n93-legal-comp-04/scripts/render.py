#!/usr/bin/env python3
"""Deterministic renderer for n93-legal-comp-04 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "leg-mdm-endpoint-posture-audit": ('devices', 'compliant'),
    "leg-secrets-rotation-cadence": ('secret_id', 'age_days'),
    "leg-dc-visitor-badge-reconcile": ('swipes', 'approved'),
    "leg-bia-critical-tier-audit": ('rto_hrs', 'max_hrs'),
    "leg-crisis-contact-roster-fresh": ('roster_id', 'age_days'),
    "leg-cyber-maturity-rollup": ('score_a', 'score_b'),
    "leg-email-dmarc-bimi-audit": ('dmarc_pol', 'has_bimi'),
    "leg-saas-sso-local-bypass": ('app_name', 'sso_only'),
    "leg-sam-license-trueup-audit": ('installed', 'licensed'),
    "leg-itad-serial-custody-audit": ('assets', 'certs'),
    "leg-firewall-rule-expiry-audit": ('rule_id', 'days_left'),
    "leg-soc2-incident-postmortem": ('sev', 'days_taken'),
    "leg-zero-trust-device-posture": ('logins', 'managed'),
    "leg-data-clean-room-reid-audit": ('min_k', 'req_k'),
    "leg-bipa-biometric-policy-lint": ('elements_n', 'has_consent'),
    "leg-legal-hold-purge-conflict": ('held', 'purge_q'),
    "leg-omb-m0322-sorn-pia-audit": ('has_pia', 'has_sorn'),
    "leg-osha-300a-trir-dart-calc": ('cases', 'hours_k'),
    "leg-ada-508-vpat-conformance": ('criteria_n', 'pass_n'),
    "leg-pay-to-play-20645-audit": ('amt_usd', 'limit_usd'),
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



def _r_mdm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dv, cp = f["devices"], f["compliant"]
    if type(dv) is not int or type(cp) is not int or dv <= 0 or cp < 0 or cp > dv: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pct_compliant": (cp * 100) // dv}

def _r_sec(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sid, ag = f["secret_id"], f["age_days"]
    if not _ok_text(sid) or type(ag) is not int or ag < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "secret_id": sid.strip(), "overdue": ag > 90}

def _r_bdg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sw, ap = _plist(f["swipes"]), _plist(f["approved"])
    if not sw or ap is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unescorted": len(set(sw) - set(ap))}

def _r_bia(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    r, m = f["rto_hrs"], f["max_hrs"]
    if type(r) is not int or type(m) is not int or r < 0 or m <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "rto_ok": r <= m}

def _r_crs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rid, ag = f["roster_id"], f["age_days"]
    if not _ok_text(rid) or type(ag) is not int or ag < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "roster_id": rid.strip(), "stale": ag > 90}

def _r_cyb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["score_a"], f["score_b"]
    if type(a) is not int or type(b) is not int or not (0 <= a <= 5) or not (0 <= b <= 5): return _inv(wf)
    return {"task_id": wf, "status": "valid", "avg_x10": (a + b) * 5}

def _r_dm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, bm = f["dmarc_pol"], f["has_bimi"]
    if dp not in ("none", "quarantine", "reject") or type(bm) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "strict_ok": dp == "reject" and bm}

def _r_sso(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    an, so = f["app_name"], f["sso_only"]
    if not _ok_text(an) or type(so) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "app_name": an.strip(), "bypass_risk": not so}

def _r_sam(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ins, lic = f["installed"], f["licensed"]
    if type(ins) is not int or type(lic) is not int or ins < 0 or lic < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "shortfall": max(0, ins - lic)}

def _r_itd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    as_, ct = _plist(f["assets"]), _plist(f["certs"])
    if not as_ or ct is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_certs": len(set(as_) - set(ct))}

def _r_fw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rid, dl = f["rule_id"], f["days_left"]
    if not _ok_text(rid) or type(dl) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "rule_id": rid.strip(), "expired": dl < 0}

def _r_soc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sv, dy = f["sev"], f["days_taken"]
    if sv not in ("P1", "P2") or type(dy) is not int or dy < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sla_ok": dy <= 5}

def _r_zt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lg, mg = _plist(f["logins"]), _plist(f["managed"])
    if not lg or mg is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unmanaged_n": len(set(lg) - set(mg))}

def _r_dcr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mk, rk = f["min_k"], f["req_k"]
    if type(mk) is not int or type(rk) is not int or mk < 0 or rk <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "k_ok": mk >= rk}

def _r_bp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    en, hc = f["elements_n"], f["has_consent"]
    if type(en) is not int or en < 0 or type(hc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "bipa_ok": en >= 5 and hc}

def _r_lh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hd, pq = _plist(f["held"]), _plist(f["purge_q"])
    if not hd or pq is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "conflict_count": len(set(hd) & set(pq))}

def _r_omb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p, s = f["has_pia"], f["has_sorn"]
    if type(p) is not bool or type(s) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "omb_ok": p and s}

def _r_osh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, hk = f["cases"], f["hours_k"]
    if type(cs) is not int or type(hk) is not int or cs < 0 or hk <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "trir_x100": (cs * 20000) // hk}

def _r_vp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cn, pn = f["criteria_n"], f["pass_n"]
    if type(cn) is not int or type(pn) is not int or cn <= 0 or pn < 0 or pn > cn: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pass_pct": (pn * 100) // cn}

def _r_p2p(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    am, lm = f["amt_usd"], f["limit_usd"]
    if type(am) is not int or type(lm) is not int or am < 0 or lm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "violation": am > lm}

HANDLERS = {
    "leg-mdm-endpoint-posture-audit": _r_mdm,
    "leg-secrets-rotation-cadence": _r_sec,
    "leg-dc-visitor-badge-reconcile": _r_bdg,
    "leg-bia-critical-tier-audit": _r_bia,
    "leg-crisis-contact-roster-fresh": _r_crs,
    "leg-cyber-maturity-rollup": _r_cyb,
    "leg-email-dmarc-bimi-audit": _r_dm,
    "leg-saas-sso-local-bypass": _r_sso,
    "leg-sam-license-trueup-audit": _r_sam,
    "leg-itad-serial-custody-audit": _r_itd,
    "leg-firewall-rule-expiry-audit": _r_fw,
    "leg-soc2-incident-postmortem": _r_soc,
    "leg-zero-trust-device-posture": _r_zt,
    "leg-data-clean-room-reid-audit": _r_dcr,
    "leg-bipa-biometric-policy-lint": _r_bp,
    "leg-legal-hold-purge-conflict": _r_lh,
    "leg-omb-m0322-sorn-pia-audit": _r_omb,
    "leg-osha-300a-trir-dart-calc": _r_osh,
    "leg-ada-508-vpat-conformance": _r_vp,
    "leg-pay-to-play-20645-audit": _r_p2p,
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
