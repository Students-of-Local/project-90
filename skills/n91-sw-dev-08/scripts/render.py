#!/usr/bin/env python3
"""Deterministic renderer for n91-sw-dev-08 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sw-mob-flutter-pubspec-wasm-audit": ('plugins', 'locked'),
    "sw-mob-rn-expo-manifest-sync": ('expo_ks', 'native_ks'),
    "sw-mob-rn-hermes-sourcemap-check": ('bundle_ver', 'map_ver'),
    "sw-mob-crash-deobfuscate-verify": ('frames', 'mapped'),
    "sw-mob-cold-start-trace-budget": ('tti_ms', 'budget_ms'),
    "sw-mob-deeplink-route-table-test": ('routes', 'test_route'),
    "sw-mob-store-metadata-aso-lint": ('title_len', 'subtitle_len'),
    "sw-mob-app-review-notes-check": ('gated_feats', 'notes_seen'),
    "sw-mob-staged-rollout-halt-gate": ('crash_bps', 'max_bps'),
    "sw-mob-force-update-version-matrix": ('majors', 'min_major'),
    "sw-mob-webview-bridge-security": ('allow_file', 'origins'),
    "sw-mob-cert-pinning-spki-audit": ('pin_days',),
    "sw-mob-analytics-idfa-consent-gate": ('consented', 'idfa_sent'),
    "sw-mob-wearable-datalayer-contract": ('phone_ks', 'watch_ks'),
    "sw-mob-android-shortcut-xml-audit": ('targets', 'activities'),
    "sw-mob-biometric-invalid-on-enroll": ('invalidate', 'has_key'),
    "sw-mob-battery-wakelock-budget": ('hold_secs', 'cap_secs'),
    "sw-mob-android-apksigner-audit": ('schemes', 'days_left'),
    "sw-mob-qr-deeplink-sanitizer": ('uri_scheme',),
    "sw-mob-ios-asset-colorset-audit": ('light_ids', 'dark_ids'),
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



def _r_flut(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pl, lk = _plist(f["plugins"]), _plist(f["locked"])
    if pl is None or lk is None: return _inv(wf)
    miss = sorted(set(pl) - set(lk))
    return {"task_id": wf, "status": "valid", "unlocked": miss, "ok": not miss}

def _r_expo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ek, nk = _plist(f["expo_ks"]), _plist(f["native_ks"])
    if ek is None or nk is None: return _inv(wf)
    dr = sorted(set(ek) ^ set(nk))
    return {"task_id": wf, "status": "valid", "drift": dr, "in_sync": not dr}

def _r_herm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bv, mv = f["bundle_ver"], f["map_ver"]
    if not _ok_text(bv) or not _ok_text(mv): return _inv(wf)
    return {"task_id": wf, "status": "valid", "match": bv == mv}

def _r_r8(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fr, mp = f["frames"], f["mapped"]
    if type(fr) is not int or type(mp) is not int or fr <= 0 or mp < 0 or mp > fr: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unmapped": fr - mp, "pct": (mp * 100) // fr}

def _r_tti(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tt, bd = f["tti_ms"], f["budget_ms"]
    if type(tt) is not int or type(bd) is not int or tt < 0 or bd <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "in_budget": tt <= bd, "over_ms": max(0, tt - bd)}

def _r_dl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rt, tr = _plist(f["routes"]), f["test_route"]
    if rt is None or not _ok_text(tr): return _inv(wf)
    return {"task_id": wf, "status": "valid", "matched": tr in set(rt)}

def _r_aso(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tl, sl = f["title_len"], f["subtitle_len"]
    if type(tl) is not int or type(sl) is not int or tl < 0 or sl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ok": (tl <= 30 and sl <= 30)}

def _r_rev(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gf, ns = _plist(f["gated_feats"]), _plist(f["notes_seen"])
    if gf is None or ns is None: return _inv(wf)
    miss = sorted(set(gf) - set(ns))
    return {"task_id": wf, "status": "valid", "missing_notes": miss, "ready": not miss}

def _r_roll(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cb, mb = f["crash_bps"], f["max_bps"]
    if type(cb) is not int or type(mb) is not int or cb < 0 or mb <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "action": "halt" if cb > mb else "resume"}

def _r_fupd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mj, mm = _pints(f["majors"]), f["min_major"]
    if mj is None or type(mm) is not int or mm < 0: return _inv(wf)
    old = sum(1 for x in mj if x < mm)
    return {"task_id": wf, "status": "valid", "deprecated_count": old}

def _r_wv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    af, og = f["allow_file"], _plist(f["origins"])
    if type(af) is not bool or og is None: return _inv(wf)
    safe = (not af) and all(o.startswith("https://") for o in og)
    return {"task_id": wf, "status": "valid", "secure": safe}

def _r_pin(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pd = _pints(f["pin_days"])
    if pd is None: return _inv(wf)
    ok = sum(1 for d in pd if d >= 30)
    return {"task_id": wf, "status": "valid", "healthy_pins": ok, "lockout_risk": ok < 2}

def _r_idfa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, sn = f["consented"], f["idfa_sent"]
    if type(cs) is not bool or type(sn) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "leak": (sn and not cs)}

def _r_wear(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pk, wk = _plist(f["phone_ks"]), _plist(f["watch_ks"])
    if pk is None or wk is None: return _inv(wf)
    dr = sorted(set(pk) ^ set(wk))
    return {"task_id": wf, "status": "valid", "drift": dr, "synced": not dr}

def _r_sc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, ac = _plist(f["targets"]), _plist(f["activities"])
    if tg is None or ac is None: return _inv(wf)
    miss = sorted(set(tg) - set(ac))
    return {"task_id": wf, "status": "valid", "missing_activities": miss, "ok": not miss}

def _r_bio(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    iv, hk = f["invalidate"], f["has_key"]
    if type(iv) is not bool or type(hk) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "compliant": (iv and hk)}

def _r_bat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, cs = _pints(f["hold_secs"]), f["cap_secs"]
    if hs is None or type(cs) is not int or cs <= 0: return _inv(wf)
    off = sum(1 for h in hs if h > cs)
    return {"task_id": wf, "status": "valid", "offenders": off, "ok": off == 0}

def _r_apk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, dl = _plist(f["schemes"]), f["days_left"]
    if sc is None or type(dl) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "has_v2": "v2" in sc, "cert_ok": dl >= 30}

def _r_qr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us = f["uri_scheme"]
    if not _ok_text(us): return _inv(wf)
    ok = us.lower() in ("https", "myapp")
    return {"task_id": wf, "status": "valid", "allowed": ok}

def _r_xc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    li, dk = _plist(f["light_ids"]), _plist(f["dark_ids"])
    if li is None or dk is None: return _inv(wf)
    miss = sorted(set(li) - set(dk))
    return {"task_id": wf, "status": "valid", "missing_dark": miss, "complete": not miss}

HANDLERS = {
    "sw-mob-flutter-pubspec-wasm-audit": _r_flut,
    "sw-mob-rn-expo-manifest-sync": _r_expo,
    "sw-mob-rn-hermes-sourcemap-check": _r_herm,
    "sw-mob-crash-deobfuscate-verify": _r_r8,
    "sw-mob-cold-start-trace-budget": _r_tti,
    "sw-mob-deeplink-route-table-test": _r_dl,
    "sw-mob-store-metadata-aso-lint": _r_aso,
    "sw-mob-app-review-notes-check": _r_rev,
    "sw-mob-staged-rollout-halt-gate": _r_roll,
    "sw-mob-force-update-version-matrix": _r_fupd,
    "sw-mob-webview-bridge-security": _r_wv,
    "sw-mob-cert-pinning-spki-audit": _r_pin,
    "sw-mob-analytics-idfa-consent-gate": _r_idfa,
    "sw-mob-wearable-datalayer-contract": _r_wear,
    "sw-mob-android-shortcut-xml-audit": _r_sc,
    "sw-mob-biometric-invalid-on-enroll": _r_bio,
    "sw-mob-battery-wakelock-budget": _r_bat,
    "sw-mob-android-apksigner-audit": _r_apk,
    "sw-mob-qr-deeplink-sanitizer": _r_qr,
    "sw-mob-ios-asset-colorset-audit": _r_xc,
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
