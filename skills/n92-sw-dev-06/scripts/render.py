#!/usr/bin/env python3
"""Deterministic renderer for n92-sw-dev-06 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sw-qa-dora-metrics-calc": ('deploys', 'incidents'),
    "sw-qa-flaky-auto-reenable-check": ('runs_csv', 'min_pass'),
    "sw-qa-test-pyramid-ratio-audit": ('unit_n', 'e2e_n'),
    "sw-qa-postmortem-action-tracker": ('states', 'overdue_n'),
    "sw-qa-staged-ring-rollout-plan": ('users_n', 'ring_pct'),
    "sw-qa-ci-runner-cost-pareto": ('mins', 'rate_milli'),
    "sw-mob-xcode-build-settings-drift": ('dbg_keys', 'rel_keys'),
    "sw-mob-ios-appclip-spec-check": ('bundle_id', 'size_mb'),
    "sw-mob-ios-storekit-sku-parity": ('skus_local', 'skus_api'),
    "sw-mob-apns-token-auth-lint": ('has_p8', 'payload_b'),
    "sw-mob-android-fg-service-audit": ('has_type', 'has_perm'),
    "sw-mob-android-sdk-level-policy": ('target_sdk', 'min_required'),
    "sw-mob-android-proguard-r8-lint": ('dtos', 'kept'),
    "sw-mob-android-aab-abi-budget": ('aab_mb',),
    "sw-mob-android-netsec-xml-audit": ('domains', 'cleartext'),
    "sw-mob-android-adaptive-icon-qa": ('icon_dp', 'safe_dp'),
    "sw-mob-android-backup-pii-audit": ('allow_backup', 'has_rules'),
    "sw-mob-android-compose-a11y-lint": ('touch_dp', 'has_desc'),
    "sw-mob-gradle-dep-sha256-verify": ('deps_n', 'verified_n'),
    "sw-mob-play-data-safety-reconcile": ('declared', 'detected'),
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



def _r_dora(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, inc = f["deploys"], f["incidents"]
    if type(dp) is not int or type(inc) is not int or dp <= 0 or inc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cfr_pct": (inc * 100) // dp}

def _r_flk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, mp = _plist(f["runs_csv"]), f["min_pass"]
    if not rs or type(mp) is not int or mp <= 0: return _inv(wf)
    if any(x not in ("P", "F") for x in rs): return _inv(wf)
    return {"task_id": wf, "status": "valid", "pass_n": sum(1 for x in rs if x == "P"), "unquarantine": all(x == "P" for x in rs) and len(rs) >= mp}

def _r_pyr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    u, e = f["unit_n"], f["e2e_n"]
    if type(u) is not int or type(e) is not int or u < 0 or e < 0 or (u + e) == 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "healthy_pyramid": u >= e * 4}

def _r_pm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, ov = _plist(f["states"]), f["overdue_n"]
    if not st or type(ov) is not int or ov < 0: return _inv(wf)
    op = sum(1 for x in st if x == "open")
    return {"task_id": wf, "status": "valid", "open_count": op, "escalate": op > 0 and ov > 0}

def _r_rng(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    un, rp = f["users_n"], f["ring_pct"]
    if type(un) is not int or type(rp) is not int or un <= 0 or rp <= 0 or rp > 100: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ring_users": max(1, (un * rp) // 100)}

def _r_ci(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mn, rm = f["mins"], f["rate_milli"]
    if type(mn) is not int or type(rm) is not int or mn < 0 or rm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cost_milli_usd": mn * rm}

def _r_xc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dk, rk = _plist(f["dbg_keys"]), _plist(f["rel_keys"])
    if not dk or not rk: return _inv(wf)
    return {"task_id": wf, "status": "valid", "drift_count": len(set(dk) ^ set(rk))}

def _r_ac(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bi, sz = f["bundle_id"], f["size_mb"]
    if not _ok_text(bi) or "." not in bi or type(sz) is not int or sz <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "clip_ok": sz <= 15, "bundle_id": bi.strip()}

def _r_sku(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lo, ap = _plist(f["skus_local"]), _plist(f["skus_api"])
    if not lo or not ap: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_api": len(set(lo) - set(ap))}

def _r_apns(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p8, pb = f["has_p8"], f["payload_b"]
    if type(p8) is not bool or type(pb) is not int or pb < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "apns_ok": p8 and pb <= 4096}

def _r_fgs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ht, hp = f["has_type"], f["has_perm"]
    if type(ht) is not bool or type(hp) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "a14_compliant": ht and hp}

def _r_sdk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts, mr = f["target_sdk"], f["min_required"]
    if type(ts) is not int or type(mr) is not int or ts <= 0 or mr <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sdk_ok": ts >= mr}

def _r_r8(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dt, kp = _plist(f["dtos"]), _plist(f["kept"])
    if not dt or kp is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_keeps": len(set(dt) - set(kp))}

def _r_aab(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mb = f["aab_mb"]
    if type(mb) is not int or mb <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "within_150mb": mb <= 150, "aab_mb": mb}

def _r_nsc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, ct = _plist(f["domains"]), f["cleartext"]
    if not ds or type(ct) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "domain_count": len(ds), "secure_cfg": not ct}

def _r_ico(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ic, sf = f["icon_dp"], f["safe_dp"]
    if type(ic) is not int or type(sf) is not int or ic <= 0 or sf <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_zone_ok": sf <= ic}

def _r_bk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ab, hr = f["allow_backup"], f["has_rules"]
    if type(ab) is not bool or type(hr) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pii_safe": (not ab) or hr}

def _r_cmp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    td, hd = f["touch_dp"], f["has_desc"]
    if type(td) is not int or td <= 0 or type(hd) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "a11y_ok": td >= 48 and hd}

def _r_grd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dn, vn = f["deps_n"], f["verified_n"]
    if type(dn) is not int or type(vn) is not int or dn <= 0 or vn < 0 or vn > dn: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unverified_n": dn - vn}

def _r_ds(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dc, dt = _plist(f["declared"]), _plist(f["detected"])
    if dc is None or not dt: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_disclosures": len(set(dt) - set(dc))}

HANDLERS = {
    "sw-qa-dora-metrics-calc": _r_dora,
    "sw-qa-flaky-auto-reenable-check": _r_flk,
    "sw-qa-test-pyramid-ratio-audit": _r_pyr,
    "sw-qa-postmortem-action-tracker": _r_pm,
    "sw-qa-staged-ring-rollout-plan": _r_rng,
    "sw-qa-ci-runner-cost-pareto": _r_ci,
    "sw-mob-xcode-build-settings-drift": _r_xc,
    "sw-mob-ios-appclip-spec-check": _r_ac,
    "sw-mob-ios-storekit-sku-parity": _r_sku,
    "sw-mob-apns-token-auth-lint": _r_apns,
    "sw-mob-android-fg-service-audit": _r_fgs,
    "sw-mob-android-sdk-level-policy": _r_sdk,
    "sw-mob-android-proguard-r8-lint": _r_r8,
    "sw-mob-android-aab-abi-budget": _r_aab,
    "sw-mob-android-netsec-xml-audit": _r_nsc,
    "sw-mob-android-adaptive-icon-qa": _r_ico,
    "sw-mob-android-backup-pii-audit": _r_bk,
    "sw-mob-android-compose-a11y-lint": _r_cmp,
    "sw-mob-gradle-dep-sha256-verify": _r_grd,
    "sw-mob-play-data-safety-reconcile": _r_ds,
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
