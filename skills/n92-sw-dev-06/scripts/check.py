#!/usr/bin/env python3
"""Independent clean-room verifier for n92-sw-dev-06 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Deploys CSV + incidents CSV to exact DORA 4-metric engineering scorecard": "sw-qa-dora-metrics-calc",
    "Quarantined test history CSV (N recent main runs) to unquarantine list": "sw-qa-flaky-auto-reenable-check",
    "Test suite inventory CSV (tier, count, total seconds) to pyramid audit": "sw-qa-test-pyramid-ratio-audit",
    "Postmortem action-item CSV + ticket states to overdue P0/P1 audit": "sw-qa-postmortem-action-tracker",
    "Org tenant/user roster CSV + ring % rules to staged rollout ring map": "sw-qa-staged-ring-rollout-plan",
    "GitHub Actions workflow billing minutes CSV to job cost & waste Pareto": "sw-qa-ci-runner-cost-pareto",
    "Xcode .pbxproj / project.yml Debug vs Release build settings to drift JSON": "sw-mob-xcode-build-settings-drift",
    "iOS App Clip Info.plist, entitlements & size report to Apple spec audit": "sw-mob-ios-appclip-spec-check",
    "Products.storekit JSON + backend IAP catalog CSV to SKU & tier parity": "sw-mob-ios-storekit-sku-parity",
    "APNs provider config + push payload JSON to topic, .p8 & silent-push lint": "sw-mob-apns-token-auth-lint",
    "AndroidManifest.xml foreground services to Android 14+ type & perm audit": "sw-mob-android-fg-service-audit",
    "Android build.gradle/libs.versions.toml to Play targetSdk deadline audit": "sw-mob-android-sdk-level-policy",
    "proguard-rules.pro + Kotlin/Java DTO classes to missing keep-rule audit": "sw-mob-android-proguard-r8-lint",
    "bundletool .aab size dump to ABI split, asset bloat & 150MB limit QA": "sw-mob-android-aab-abi-budget",
    "Android network_security_config.xml to cleartext & debug-CA leak audit": "sw-mob-android-netsec-xml-audit",
    "Android mipmap-anydpi-v26 adaptive-icon XML + PNG bounds to safe-zone QA": "sw-mob-android-adaptive-icon-qa",
    "AndroidManifest allowBackup + data_extraction_rules.xml to PII leak check": "sw-mob-android-backup-pii-audit",
    "Jetpack Compose / Android XML views to contentDescription & 48dp lint": "sw-mob-android-compose-a11y-lint",
    "Resolved Gradle artifact digests CSV to verification-metadata.xml": "sw-mob-gradle-dep-sha256-verify",
    "Play Data Safety CSV vs mobile SDK/permission scan to missing disclosure": "sw-mob-play-data-safety-reconcile",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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
    if wf == "sw-qa-dora-metrics-calc":
        dp, inc = f["deploys"], f["incidents"]
        if type(dp) is not int or type(inc) is not int or dp <= 0 or inc < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cfr_pct": (inc * 100) // dp}
    if wf == "sw-qa-flaky-auto-reenable-check":
        rs, mp = _tok_pipe(f["runs_csv"]), f["min_pass"]
        if not rs or type(mp) is not int or mp <= 0 or any(x not in ("P", "F") for x in rs): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pass_n": sum(1 for x in rs if x == "P"), "unquarantine": all(x == "P" for x in rs) and len(rs) >= mp}
    if wf == "sw-qa-test-pyramid-ratio-audit":
        u, e = f["unit_n"], f["e2e_n"]
        if type(u) is not int or type(e) is not int or u < 0 or e < 0 or (u + e) == 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "healthy_pyramid": u >= e * 4}
    if wf == "sw-qa-postmortem-action-tracker":
        st, ov = _tok_pipe(f["states"]), f["overdue_n"]
        if not st or type(ov) is not int or ov < 0: return _fail_rec(wf)
        op = sum(1 for x in st if x == "open")
        return {"task_id": wf, "status": "valid", "open_count": op, "escalate": op > 0 and ov > 0}
    if wf == "sw-qa-staged-ring-rollout-plan":
        un, rp = f["users_n"], f["ring_pct"]
        if type(un) is not int or type(rp) is not int or un <= 0 or rp <= 0 or rp > 100: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ring_users": max(1, (un * rp) // 100)}
    if wf == "sw-qa-ci-runner-cost-pareto":
        mn, rm = f["mins"], f["rate_milli"]
        if type(mn) is not int or type(rm) is not int or mn < 0 or rm <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cost_milli_usd": mn * rm}
    if wf == "sw-mob-xcode-build-settings-drift":
        dk, rk = _tok_pipe(f["dbg_keys"]), _tok_pipe(f["rel_keys"])
        if not dk or not rk: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "drift_count": len(set(dk) ^ set(rk))}
    if wf == "sw-mob-ios-appclip-spec-check":
        bi, sz = f["bundle_id"], f["size_mb"]
        if not _str_ok(bi) or "." not in bi or type(sz) is not int or sz <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "clip_ok": sz <= 15, "bundle_id": bi.strip()}
    if wf == "sw-mob-ios-storekit-sku-parity":
        lo, ap = _tok_pipe(f["skus_local"]), _tok_pipe(f["skus_api"])
        if not lo or not ap: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_api": len(set(lo) - set(ap))}
    if wf == "sw-mob-apns-token-auth-lint":
        p8, pb = f["has_p8"], f["payload_b"]
        if type(p8) is not bool or type(pb) is not int or pb < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "apns_ok": p8 and pb <= 4096}
    if wf == "sw-mob-android-fg-service-audit":
        ht, hp = f["has_type"], f["has_perm"]
        if type(ht) is not bool or type(hp) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "a14_compliant": ht and hp}
    if wf == "sw-mob-android-sdk-level-policy":
        ts, mr = f["target_sdk"], f["min_required"]
        if type(ts) is not int or type(mr) is not int or ts <= 0 or mr <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sdk_ok": ts >= mr}
    if wf == "sw-mob-android-proguard-r8-lint":
        dt, kp = _tok_pipe(f["dtos"]), _tok_pipe(f["kept"])
        if not dt or kp is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_keeps": len(set(dt) - set(kp))}
    if wf == "sw-mob-android-aab-abi-budget":
        mb = f["aab_mb"]
        if type(mb) is not int or mb <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "within_150mb": mb <= 150, "aab_mb": mb}
    if wf == "sw-mob-android-netsec-xml-audit":
        ds, ct = _tok_pipe(f["domains"]), f["cleartext"]
        if not ds or type(ct) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "domain_count": len(ds), "secure_cfg": not ct}
    if wf == "sw-mob-android-adaptive-icon-qa":
        ic, sf = f["icon_dp"], f["safe_dp"]
        if type(ic) is not int or type(sf) is not int or ic <= 0 or sf <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "safe_zone_ok": sf <= ic}
    if wf == "sw-mob-android-backup-pii-audit":
        ab, hr = f["allow_backup"], f["has_rules"]
        if type(ab) is not bool or type(hr) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pii_safe": (not ab) or hr}
    if wf == "sw-mob-android-compose-a11y-lint":
        td, hd = f["touch_dp"], f["has_desc"]
        if type(td) is not int or td <= 0 or type(hd) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "a11y_ok": td >= 48 and hd}
    if wf == "sw-mob-gradle-dep-sha256-verify":
        dn, vn = f["deps_n"], f["verified_n"]
        if type(dn) is not int or type(vn) is not int or dn <= 0 or vn < 0 or vn > dn: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unverified_n": dn - vn}
    dc, dt = _tok_pipe(f["declared"]), _tok_pipe(f["detected"])
    if dc is None or not dt: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "missing_disclosures": len(set(dt) - set(dc))}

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
