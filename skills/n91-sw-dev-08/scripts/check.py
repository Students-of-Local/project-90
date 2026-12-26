#!/usr/bin/env python3
"""Independent clean-room verifier for n91-sw-dev-08 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Flutter pubspec.yaml + pubspec.lock to Dart constraint & plugin audit": "sw-mob-flutter-pubspec-wasm-audit",
    "Expo app.config JSON vs native Info.plist/AndroidManifest to drift diff": "sw-mob-rn-expo-manifest-sync",
    "React Native Hermes bytecode bundle + composed sourcemap to trace verify": "sw-mob-rn-hermes-sourcemap-check",
    "R8 mapping.txt / ProGuard + obfuscated stack traces to symbolicated JSON": "sw-mob-crash-deobfuscate-verify",
    "Mobile launch trace spans CSV to main-thread blocking & TTI budget QA": "sw-mob-cold-start-trace-budget",
    "iOS/Android deep-link route registry + URLs to match & fallback vectors": "sw-mob-deeplink-route-table-test",
    "App Store Connect & Play Store metadata JSON to char-cap & policy lint": "sw-mob-store-metadata-aso-lint",
    "App Review submission packet + gated features to readiness checklist": "sw-mob-app-review-notes-check",
    "Phased release day-by-day crash telemetry to halt/resume/accelerate JSON": "sw-mob-staged-rollout-halt-gate",
    "Active app versions telemetry + min_supported_version to deprecation impact": "sw-mob-force-update-version-matrix",
    "WKWebView/Android WebView config + @JavascriptInterface to XSS/origin audit": "sw-mob-webview-bridge-security",
    "Mobile SPKI SHA-256 pin list + TLS cert expiry CSV to lockout-risk audit": "sw-mob-cert-pinning-spki-audit",
    "Mobile tracking calls + ATT/GDPR state map to pre-consent IDFA leak scan": "sw-mob-analytics-idfa-consent-gate",
    "Phone + watchOS/WearOS message payloads to WatchConnectivity schema diff": "sw-mob-wearable-datalayer-contract",
    "Android res/xml/shortcuts.xml + Manifest activities to intent audit": "sw-mob-android-shortcut-xml-audit",
    "iOS LAContext / Android BiometricPrompt config to key-invalidation audit": "sw-mob-biometric-invalid-on-enroll",
    "Android Battery Historian / iOS MetricKit JSON to wake-lock offender table": "sw-mob-battery-wakelock-budget",
    "apksigner verify --verbose metadata to v2/v3/v4 scheme & cert-expiry QA": "sw-mob-android-apksigner-audit",
    "Mobile QR/NFC scanned URI payloads to scheme-allowlist & redirect guard": "sw-mob-qr-deeplink-sanitizer",
    "Xcode .xcassets Contents.json tree to missing dark-mode & vector audit": "sw-mob-ios-asset-colorset-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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



def v_flut(s: str, d: dict[str, Any]) -> dict[str, Any]:
    pl, lk = _tok_pipe(d["plugins"]), _tok_pipe(d["locked"])
    if pl is None or lk is None: return _fail_rec(s)
    ms = sorted(set(pl).difference(lk))
    return {"task_id": s, "status": "valid", "unlocked": ms, "ok": len(ms) == 0}

def v_expo(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ek, nk = _tok_pipe(d["expo_ks"]), _tok_pipe(d["native_ks"])
    if ek is None or nk is None: return _fail_rec(s)
    df = sorted(set(ek).symmetric_difference(nk))
    return {"task_id": s, "status": "valid", "drift": df, "in_sync": len(df) == 0}

def v_herm(s: str, d: dict[str, Any]) -> dict[str, Any]:
    bv, mv = d["bundle_ver"], d["map_ver"]
    if not _str_ok(bv) or not _str_ok(mv): return _fail_rec(s)
    return {"task_id": s, "status": "valid", "match": (bv == mv)}

def v_r8(s: str, d: dict[str, Any]) -> dict[str, Any]:
    fr, mp = d["frames"], d["mapped"]
    if type(fr) is not int or type(mp) is not int or fr <= 0 or mp < 0 or mp > fr: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "unmapped": fr - mp, "pct": (mp * 100) // fr}

def v_tti(s: str, d: dict[str, Any]) -> dict[str, Any]:
    tt, bd = d["tti_ms"], d["budget_ms"]
    if type(tt) is not int or type(bd) is not int or tt < 0 or bd <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "in_budget": tt <= bd, "over_ms": (tt - bd if tt > bd else 0)}

def v_dl(s: str, d: dict[str, Any]) -> dict[str, Any]:
    rt, tr = _tok_pipe(d["routes"]), d["test_route"]
    if rt is None or not _str_ok(tr): return _fail_rec(s)
    return {"task_id": s, "status": "valid", "matched": (tr in rt)}

def v_aso(s: str, d: dict[str, Any]) -> dict[str, Any]:
    tl, sl = d["title_len"], d["subtitle_len"]
    if type(tl) is not int or type(sl) is not int or tl < 0 or sl < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "ok": (tl <= 30 and sl <= 30)}

def v_rev(s: str, d: dict[str, Any]) -> dict[str, Any]:
    gf, ns = _tok_pipe(d["gated_feats"]), _tok_pipe(d["notes_seen"])
    if gf is None or ns is None: return _fail_rec(s)
    ms = sorted(set(gf).difference(ns))
    return {"task_id": s, "status": "valid", "missing_notes": ms, "ready": len(ms) == 0}

def v_roll(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cb, mb = d["crash_bps"], d["max_bps"]
    if type(cb) is not int or type(mb) is not int or cb < 0 or mb <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "action": ("halt" if cb > mb else "resume")}

def v_fupd(s: str, d: dict[str, Any]) -> dict[str, Any]:
    mj, mm = _num_pipe(d["majors"]), d["min_major"]
    if mj is None or type(mm) is not int or mm < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "deprecated_count": len([x for x in mj if x < mm])}

def v_wv(s: str, d: dict[str, Any]) -> dict[str, Any]:
    af, og = d["allow_file"], _tok_pipe(d["origins"])
    if type(af) is not bool or og is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "secure": ((not af) and all(o.startswith("https://") for o in og))}

def v_pin(s: str, d: dict[str, Any]) -> dict[str, Any]:
    pd = _num_pipe(d["pin_days"])
    if pd is None: return _fail_rec(s)
    hk = len([x for x in pd if x >= 30])
    return {"task_id": s, "status": "valid", "healthy_pins": hk, "lockout_risk": (hk < 2)}

def v_idfa(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cs, sn = d["consented"], d["idfa_sent"]
    if type(cs) is not bool or type(sn) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "leak": (sn and not cs)}

def v_wear(s: str, d: dict[str, Any]) -> dict[str, Any]:
    pk, wk = _tok_pipe(d["phone_ks"]), _tok_pipe(d["watch_ks"])
    if pk is None or wk is None: return _fail_rec(s)
    df = sorted(set(pk).symmetric_difference(wk))
    return {"task_id": s, "status": "valid", "drift": df, "synced": len(df) == 0}

def v_sc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    tg, ac = _tok_pipe(d["targets"]), _tok_pipe(d["activities"])
    if tg is None or ac is None: return _fail_rec(s)
    ms = sorted(set(tg).difference(ac))
    return {"task_id": s, "status": "valid", "missing_activities": ms, "ok": len(ms) == 0}

def v_bio(s: str, d: dict[str, Any]) -> dict[str, Any]:
    iv, hk = d["invalidate"], d["has_key"]
    if type(iv) is not bool or type(hk) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "compliant": (iv and hk)}

def v_bat(s: str, d: dict[str, Any]) -> dict[str, Any]:
    hs, cs = _num_pipe(d["hold_secs"]), d["cap_secs"]
    if hs is None or type(cs) is not int or cs <= 0: return _fail_rec(s)
    of = len([x for x in hs if x > cs])
    return {"task_id": s, "status": "valid", "offenders": of, "ok": (of == 0)}

def v_apk(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sc, dl = _tok_pipe(d["schemes"]), d["days_left"]
    if sc is None or type(dl) is not int: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "has_v2": ("v2" in sc), "cert_ok": (dl >= 30)}

def v_qr(s: str, d: dict[str, Any]) -> dict[str, Any]:
    us = d["uri_scheme"]
    if not _str_ok(us): return _fail_rec(s)
    return {"task_id": s, "status": "valid", "allowed": (us.lower() in ("https", "myapp"))}

def v_xc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    li, dk = _tok_pipe(d["light_ids"]), _tok_pipe(d["dark_ids"])
    if li is None or dk is None: return _fail_rec(s)
    ms = sorted(set(li).difference(dk))
    return {"task_id": s, "status": "valid", "missing_dark": ms, "complete": len(ms) == 0}

CHECKERS = {
    "sw-mob-flutter-pubspec-wasm-audit": v_flut,
    "sw-mob-rn-expo-manifest-sync": v_expo,
    "sw-mob-rn-hermes-sourcemap-check": v_herm,
    "sw-mob-crash-deobfuscate-verify": v_r8,
    "sw-mob-cold-start-trace-budget": v_tti,
    "sw-mob-deeplink-route-table-test": v_dl,
    "sw-mob-store-metadata-aso-lint": v_aso,
    "sw-mob-app-review-notes-check": v_rev,
    "sw-mob-staged-rollout-halt-gate": v_roll,
    "sw-mob-force-update-version-matrix": v_fupd,
    "sw-mob-webview-bridge-security": v_wv,
    "sw-mob-cert-pinning-spki-audit": v_pin,
    "sw-mob-analytics-idfa-consent-gate": v_idfa,
    "sw-mob-wearable-datalayer-contract": v_wear,
    "sw-mob-android-shortcut-xml-audit": v_sc,
    "sw-mob-biometric-invalid-on-enroll": v_bio,
    "sw-mob-battery-wakelock-budget": v_bat,
    "sw-mob-android-apksigner-audit": v_apk,
    "sw-mob-qr-deeplink-sanitizer": v_qr,
    "sw-mob-ios-asset-colorset-audit": v_xc,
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
