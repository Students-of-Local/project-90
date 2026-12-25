#!/usr/bin/env python3
"""Deterministic renderer for sw-mob-ios-bg-modes-audit."""
from __future__ import annotations
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)

def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path
import sys

KEY_TO_TASK = {
  "sw-mob-ios-bg-modes-audit": "sw-mob-ios-bg-modes-audit",
  "sw-mob-ios-carplay-siri-entitlement": "sw-mob-ios-carplay-siri-entitlement",
  "sw-mob-ios-deployment-target-floor": "sw-mob-ios-deployment-target-floor",
  "sw-mob-ios-dsym-uuid-match": "sw-mob-ios-dsym-uuid-match",
  "sw-mob-ios-sdk-xcprivacy-merge": "sw-mob-ios-sdk-xcprivacy-merge",
  "sw-mob-ios-skadnetwork-ids-lint": "sw-mob-ios-skadnetwork-ids-lint",
  "sw-mob-ios-universal-link-cache-qa": "sw-mob-ios-universal-link-cache-qa",
  "sw-mob-ios-url-schemes-audit": "sw-mob-ios-url-schemes-audit",
  "sw-mob-play-billing-sku-parity": "sw-mob-play-billing-sku-parity",
  "sw-mob-podfile-spm-dup-audit": "sw-mob-podfile-spm-dup-audit",
  "sw-mob-push-loc-key-parity": "sw-mob-push-loc-key-parity",
  "sw-mob-push-token-staleness-prune": "sw-mob-push-token-staleness-prune",
  "sw-mob-reinstall-keychain-reset": "sw-mob-reinstall-keychain-reset",
  "sw-mob-release-train-calendar": "sw-mob-release-train-calendar",
  "sw-mob-remote-config-default-lint": "sw-mob-remote-config-default-lint",
  "sw-mob-store-privacy-nutrition-label": "sw-mob-store-privacy-nutrition-label",
  "sw-mob-sub-grace-billing-fsm": "sw-mob-sub-grace-billing-fsm",
  "sw-mob-swiftui-preview-build-audit": "sw-mob-swiftui-preview-build-audit",
  "sw-mob-tablet-foldable-breakpoint": "sw-mob-tablet-foldable-breakpoint",
  "sw-mob-thirdparty-sdk-sunset-plan": "sw-mob-thirdparty-sdk-sunset-plan"
}
REQ_FIELDS = {
  "sw-mob-ios-bg-modes-audit": [
    "plist_xml",
    "api_calls"
  ],
  "sw-mob-ios-carplay-siri-entitlement": [
    "code_imports",
    "ent_plist"
  ],
  "sw-mob-ios-deployment-target-floor": [
    "xcode_ver",
    "pod_ver",
    "spm_ver"
  ],
  "sw-mob-ios-dsym-uuid-match": [
    "slices",
    "uuid_match",
    "miss_dsym"
  ],
  "sw-mob-ios-sdk-xcprivacy-merge": [
    "manifests_raw"
  ],
  "sw-mob-ios-skadnetwork-ids-lint": [
    "plist_xml"
  ],
  "sw-mob-ios-universal-link-cache-qa": [
    "aasa_bytes",
    "redirects",
    "age_sec"
  ],
  "sw-mob-ios-url-schemes-audit": [
    "plist_spec"
  ],
  "sw-mob-play-billing-sku-parity": [
    "skus",
    "matched_sku",
    "price_drift"
  ],
  "sw-mob-podfile-spm-dup-audit": [
    "pod_pkgs",
    "spm_pkgs",
    "dup_pkgs"
  ],
  "sw-mob-push-loc-key-parity": [
    "loc_keys",
    "ios_ok",
    "and_ok"
  ],
  "sw-mob-push-token-staleness-prune": [
    "tokens",
    "unreg_cnt",
    "pruned_cnt"
  ],
  "sw-mob-reinstall-keychain-reset": [
    "kc_items",
    "wiped_cnt",
    "stale_tok"
  ],
  "sw-mob-release-train-calendar": [
    "cadence_days",
    "review_days",
    "qa_days"
  ],
  "sw-mob-remote-config-default-lint": [
    "flags",
    "defaulted",
    "null_risks"
  ],
  "sw-mob-store-privacy-nutrition-label": [
    "sdk_types",
    "disclosed",
    "undeclared"
  ],
  "sw-mob-sub-grace-billing-fsm": [
    "events",
    "entitled_ok",
    "bad_hops"
  ],
  "sw-mob-swiftui-preview-build-audit": [
    "previews",
    "pure_prev",
    "net_calls"
  ],
  "sw-mob-tablet-foldable-breakpoint": [
    "width_dp",
    "cols_cnt",
    "hinge_dp"
  ],
  "sw-mob-thirdparty-sdk-sunset-plan": [
    "sdks",
    "eol_sdks",
    "upgraded"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-mob-ios-bg-modes-audit": [
    "api_calls",
    "plist_xml"
  ],
  "sw-mob-ios-carplay-siri-entitlement": [
    "code_imports",
    "ent_plist"
  ],
  "sw-mob-ios-deployment-target-floor": [
    "pod_ver",
    "spm_ver",
    "xcode_ver"
  ],
  "sw-mob-ios-dsym-uuid-match": [
    "miss_dsym",
    "slices",
    "uuid_match"
  ],
  "sw-mob-ios-sdk-xcprivacy-merge": [
    "manifests_raw"
  ],
  "sw-mob-ios-skadnetwork-ids-lint": [
    "plist_xml"
  ],
  "sw-mob-ios-universal-link-cache-qa": [
    "aasa_bytes",
    "age_sec",
    "redirects"
  ],
  "sw-mob-ios-url-schemes-audit": [
    "plist_spec"
  ],
  "sw-mob-play-billing-sku-parity": [
    "matched_sku",
    "price_drift",
    "skus"
  ],
  "sw-mob-podfile-spm-dup-audit": [
    "dup_pkgs",
    "pod_pkgs",
    "spm_pkgs"
  ],
  "sw-mob-push-loc-key-parity": [
    "and_ok",
    "ios_ok",
    "loc_keys"
  ],
  "sw-mob-push-token-staleness-prune": [
    "pruned_cnt",
    "tokens",
    "unreg_cnt"
  ],
  "sw-mob-reinstall-keychain-reset": [
    "kc_items",
    "stale_tok",
    "wiped_cnt"
  ],
  "sw-mob-release-train-calendar": [
    "cadence_days",
    "qa_days",
    "review_days"
  ],
  "sw-mob-remote-config-default-lint": [
    "defaulted",
    "flags",
    "null_risks"
  ],
  "sw-mob-store-privacy-nutrition-label": [
    "disclosed",
    "sdk_types",
    "undeclared"
  ],
  "sw-mob-sub-grace-billing-fsm": [
    "bad_hops",
    "entitled_ok",
    "events"
  ],
  "sw-mob-swiftui-preview-build-audit": [
    "net_calls",
    "previews",
    "pure_prev"
  ],
  "sw-mob-tablet-foldable-breakpoint": [
    "cols_cnt",
    "hinge_dp",
    "width_dp"
  ],
  "sw-mob-thirdparty-sdk-sunset-plan": [
    "eol_sdks",
    "sdks",
    "upgraded"
  ]
}.items()}
CSV_MODES = {}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    ROUTES = {
        "ios_bg_modes": "sw-mob-ios-bg-modes-audit",
        "carplay_ent": "sw-mob-ios-carplay-siri-entitlement",
        "ios_dep_floor": "sw-mob-ios-deployment-target-floor",
        "dsym_uuid": "sw-mob-ios-dsym-uuid-match",
        "sdk_xcpriv": "sw-mob-ios-sdk-xcprivacy-merge",
    }

    def fn_render_ios_bg_modes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        px = u.str_id(d["plist_xml"], 210)
        ac = u.str_id(d["api_calls"], 160)
        if px is None or ac is None or not px.startswith("<"):
            return u.inv(tid, "bad_input")
        modes = []
        pos = 0
        while True:
            s = px.find("<string>", pos)
            if s < 0:
                break
            e = px.find("</string>", s + 8)
            if e < 0:
                return u.inv(tid, "bad_input")
            val = px[s + 8:e].strip()
            if not val:
                return u.inv(tid, "bad_input")
            modes.append(val)
            pos = e + 9
        if not modes:
            return u.inv(tid, "bad_input")
        api_to_mode = {
            "AVAudioSession": "audio", "AVPlayer": "audio",
            "CLLocationManager": "location",
            "PKPushRegistry": "voip", "CXProvider": "voip",
            "BGAppRefreshTask": "fetch", "BGProcessingTask": "processing",
            "CBCentralManager": "bluetooth-central",
            "UNUserNotificationCenter": "remote-notification",
        }
        valid_modes = set(api_to_mode.values())
        used = set()
        for tok in ac.split("|"):
            t = tok.strip()
            if not t:
                return u.inv(tid, "bad_input")
            if t in api_to_mode:
                used.add(api_to_mode[t])
        decl = set(modes)
        unknown = sorted(decl - valid_modes)
        unused = sorted((decl & valid_modes) - used)
        undecl = sorted(used - decl)
        matched = len(decl & used)
        out = {
            "task_id": tid,
            "status": "valid",
            "declared_count": len(decl),
            "unused_count": len(unused),
            "undeclared_count": len(undecl),
            "unknown_count": len(unknown),
            "used_bps": u.div_he(matched * 10000, len(decl)),
            "review_safe": len(unused) == 0 and len(undecl) == 0 and len(unknown) == 0,
        }
        return out

    def fn_render_carplay_ent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ci = u.str_id(d["code_imports"], 120)
        ep = u.str_id(d["ent_plist"], 210)
        if ci is None or ep is None or not ep.startswith("<"):
            return u.inv(tid, "bad_input")
        fw_map = {
            "CarPlay": "com.apple.developer.carplay",
            "HealthKit": "com.apple.developer.healthkit",
            "SiriKit": "com.apple.developer.siri",
            "HomeKit": "com.apple.developer.homekit",
            "CoreNFC": "com.apple.developer.nfc",
        }
        used = set()
        for tok in ci.split("|"):
            t = tok.strip()
            if t not in fw_map:
                return u.inv(tid, "bad_input")
            used.add(t)
        ent_keys = []
        pos = 0
        while True:
            s = ep.find("<key>", pos)
            if s < 0:
                break
            e = ep.find("</key>", s + 5)
            if e < 0:
                return u.inv(tid, "bad_input")
            k = ep[s + 5:e].strip()
            nxt = ep[e + 6:].lstrip()
            if nxt.startswith("<true/>"):
                ent_keys.append(k)
            elif not nxt.startswith("<false/>"):
                return u.inv(tid, "bad_input")
            pos = e + 6
        if not ent_keys:
            return u.inv(tid, "bad_input")
        ent_fws = set()
        for ek in ent_keys:
            for fw, pfx in fw_map.items():
                if ek == pfx or ek.startswith(pfx + "-"):
                    ent_fws.add(fw)
        miss_e = sorted(used - ent_fws)
        extra_e = sorted(ent_fws - used)
        ok_e = len(used & ent_fws)
        out = {
            "task_id": tid,
            "status": "valid",
            "used_count": len(used),
            "entitled_ok": ok_e,
            "missing_count": len(miss_e),
            "extra_count": len(extra_e),
            "entitle_bps": u.div_he(ok_e * 10000, len(used)),
            "ent_pass": len(miss_e) == 0 and len(extra_e) == 0,
        }
        return out

    def fn_render_ios_dep_floor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        xv = u.int_in(d["xcode_ver"], 120, 260)
        pv = u.int_in(d["pod_ver"], 120, 260)
        sv = u.int_in(d["spm_ver"], 120, 260)
        if None in (xv, pv, sv):
            return u.inv(tid, "bad_input")
        lo = min(xv, pv, sv)
        hi = max(xv, pv, sv)
        span = hi - lo
        return {
            "task_id": tid,
            "status": "valid",
            "min_ver": lo,
            "max_ver": hi,
            "drift_span": span,
            "aligned": span == 0,
        }

    def fn_render_dsym_uuid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sl = u.int_in(d["slices"], 1, 500)
        um = u.int_in(d["uuid_match"], 0, 500)
        md = u.int_in(d["miss_dsym"], 0, 500)
        if None in (sl, um, md) or um + md > sl:
            return u.inv(tid, "bad_input")
        mism = sl - um - md
        match_bps = u.div_he(um * 10000, sl)
        return {
            "task_id": tid,
            "status": "valid",
            "mismatched_uuid": mism,
            "match_bps": match_bps,
            "sym_ready": md == 0 and mism == 0,
        }

    def fn_render_sdk_xcpriv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["manifests_raw"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        hx = "0123456789ABCDEF"
        track = False
        doms = set()
        reasons = set()
        tot_r = 0
        mcnt = 0
        for blk in raw.split("|"):
            segs = [s.strip() for s in blk.split(";")]
            if len(segs) < 2 or not segs[0]:
                return u.inv(tid, "bad_input")
            kv = {}
            for seg in segs[1:]:
                if "=" not in seg:
                    return u.inv(tid, "bad_input")
                k, v = seg.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if not set(kv).issubset({"track", "api", "dom"}) or kv.get("track") not in ("0", "1"):
                return u.inv(tid, "bad_input")
            mcnt += 1
            if kv["track"] == "1":
                track = True
            if kv.get("dom"):
                for dm in kv["dom"].split(","):
                    dm = dm.strip().lower()
                    if not dm or "." not in dm:
                        return u.inv(tid, "bad_input")
                    doms.add(dm)
            if kv.get("api"):
                for rc in kv["api"].split(","):
                    rc = rc.strip().upper()
                    if len(rc) != 6 or rc[4] != "." or any(c not in hx for c in rc[:4]) or not u.digits(rc[5:]):
                        return u.inv(tid, "bad_input")
                    tot_r += 1
                    reasons.add(rc)
        if mcnt == 0:
            return u.inv(tid, "bad_input")
        out = {
            "task_id": tid,
            "status": "valid",
            "manifest_count": mcnt,
            "tracking_enabled": track,
            "merged_domains": sorted(doms),
            "merged_reasons": sorted(reasons),
            "dup_reasons_removed": tot_r - len(reasons),
            "merge_clean": True,
        }
        return out

    RENDER_FNS = {
        "sw-mob-ios-bg-modes-audit": fn_render_ios_bg_modes,
        "sw-mob-ios-carplay-siri-entitlement": fn_render_carplay_ent,
        "sw-mob-ios-deployment-target-floor": fn_render_ios_dep_floor,
        "sw-mob-ios-dsym-uuid-match": fn_render_dsym_uuid,
        "sw-mob-ios-sdk-xcprivacy-merge": fn_render_sdk_xcpriv,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "skad_lint": "sw-mob-ios-skadnetwork-ids-lint",
        "aasa_cache": "sw-mob-ios-universal-link-cache-qa",
        "url_schemes": "sw-mob-ios-url-schemes-audit",
        "play_sku_par": "sw-mob-play-billing-sku-parity",
        "pod_spm_dup": "sw-mob-podfile-spm-dup-audit",
    }

    def fn_render_skad_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        px = u.str_id(d["plist_xml"], 220)
        if px is None or not px.startswith("<"):
            return u.inv(tid, "bad_input")
        ids = []
        pos = 0
        while True:
            s = px.find("<string>", pos)
            if s < 0:
                break
            e = px.find("</string>", s + 8)
            if e < 0:
                return u.inv(tid, "bad_input")
            val = px[s + 8:e].strip()
            if not val:
                return u.inv(tid, "bad_input")
            ids.append(val)
            pos = e + 9
        if not ids:
            return u.inv(tid, "bad_input")
        seen = set()
        dups = bad_fmt = upper_n = 0
        for sid in ids:
            low = sid.lower()
            if sid != low:
                upper_n += 1
            if low in seen:
                dups += 1
            seen.add(low)
            if len(low) > 50 or not low.endswith(".skadnetwork"):
                bad_fmt += 1
            else:
                pfx = low[:-12]
                if len(pfx) != 10 or not pfx.isalnum():
                    bad_fmt += 1
        clean = max(0, len(ids) - dups - bad_fmt - upper_n)
        out = {
            "task_id": tid,
            "status": "valid",
            "item_count": len(ids),
            "unique_ids": len(seen),
            "dup_count": dups,
            "bad_format_count": bad_fmt,
            "uppercase_count": upper_n,
            "clean_bps": u.div_he(clean * 10000, len(ids)),
            "skad_pass": dups == 0 and bad_fmt == 0 and upper_n == 0,
        }
        return out

    def fn_render_aasa_cache(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ab = u.int_in(d["aasa_bytes"], 1, 500000)
        rd = u.int_in(d["redirects"], 0, 50)
        ma = u.int_in(d["age_sec"], 0, 31536000)
        if None in (ab, rd, ma):
            return u.inv(tid, "bad_input")
        over = max(0, ab - 131072)
        util_bps = u.div_he(ab * 10000, 131072)
        return {
            "task_id": tid,
            "status": "valid",
            "over_bytes": over,
            "util_bps": util_bps,
            "aasa_ready": over == 0 and rd == 0 and ma >= 300,
        }

    def fn_render_url_schemes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["plist_spec"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if k in kv or k not in ("bundle", "query"):
                return u.inv(tid, "bad_input")
            kv[k] = [x.strip() for x in v.split(",") if x.strip()]
        if set(kv) != {"bundle", "query"}:
            return u.inv(tid, "bad_input")

        def _rfc_scheme(s):
            if not s or not ("a" <= s[0] <= "z"):
                return False
            return all(("a" <= c <= "z") or ("0" <= c <= "9") or c in "+.-" for c in s)

        forb = {"http", "https", "mailto", "tel", "sms", "file"}
        b_list, q_list = kv["bundle"], kv["query"]
        bad_s = 0
        forb_b = 0
        dup_n = 0
        b_seen = set()
        for s in b_list:
            sl = s.lower()
            if sl in b_seen:
                dup_n += 1
            b_seen.add(sl)
            if not _rfc_scheme(sl):
                bad_s += 1
            if sl in forb:
                forb_b += 1
        q_seen = set()
        for s in q_list:
            sl = s.lower()
            if sl in q_seen:
                dup_n += 1
            q_seen.add(sl)
            if not _rfc_scheme(sl):
                bad_s += 1
        over_50 = max(0, len(q_list) - 50)
        out = {
            "task_id": tid,
            "status": "valid",
            "bundle_count": len(b_list),
            "query_count": len(q_list),
            "dup_count": dup_n,
            "bad_scheme_count": bad_s,
            "forbidden_bundle_count": forb_b,
            "over_50_cap": over_50,
            "scheme_pass": dup_n == 0 and bad_s == 0 and forb_b == 0 and over_50 == 0,
        }
        return out

    def fn_render_play_sku_par(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sk = u.int_in(d["skus"], 1, 5000)
        ms = u.int_in(d["matched_sku"], 0, 5000)
        pd = u.int_in(d["price_drift"], 0, 5000)
        if None in (sk, ms, pd) or ms > sk or pd > ms:
            return u.inv(tid, "bad_input")
        miss_s = sk - ms
        match_bps = u.div_he(ms * 10000, sk)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_skus": miss_s,
            "match_bps": match_bps,
            "sku_pass": miss_s == 0 and pd == 0,
        }

    def fn_render_pod_spm_dup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pp = u.int_in(d["pod_pkgs"], 1, 2000)
        sp = u.int_in(d["spm_pkgs"], 1, 2000)
        dp = u.int_in(d["dup_pkgs"], 0, 2000)
        if None in (pp, sp, dp) or dp > min(pp, sp):
            return u.inv(tid, "bad_input")
        uniq = pp + sp - dp
        dup_bps = u.div_he(dp * 10000, uniq)
        return {
            "task_id": tid,
            "status": "valid",
            "unique_pkgs": uniq,
            "dup_bps": dup_bps,
            "graph_clean": dp == 0,
        }

    RENDER_FNS = {
        "sw-mob-ios-skadnetwork-ids-lint": fn_render_skad_lint,
        "sw-mob-ios-universal-link-cache-qa": fn_render_aasa_cache,
        "sw-mob-ios-url-schemes-audit": fn_render_url_schemes,
        "sw-mob-play-billing-sku-parity": fn_render_play_sku_par,
        "sw-mob-podfile-spm-dup-audit": fn_render_pod_spm_dup,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "push_lockey": "sw-mob-push-loc-key-parity",
        "push_prune": "sw-mob-push-token-staleness-prune",
        "keychain_rst": "sw-mob-reinstall-keychain-reset",
        "rel_train": "sw-mob-release-train-calendar",
        "rc_def_lint": "sw-mob-remote-config-default-lint",
    }

    def fn_render_push_lockey(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lk = u.int_in(d["loc_keys"], 1, 5000)
        io = u.int_in(d["ios_ok"], 0, 5000)
        ao = u.int_in(d["and_ok"], 0, 5000)
        if None in (lk, io, ao) or io > lk or ao > lk:
            return u.inv(tid, "bad_input")
        mi = lk - io
        ma = lk - ao
        par_bps = u.div_he(min(io, ao) * 10000, lk)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_ios": mi,
            "miss_android": ma,
            "parity_bps": par_bps,
            "push_l10n_ok": mi == 0 and ma == 0,
        }

    def fn_render_push_prune(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tk = u.int_in(d["tokens"], 1, 10000000)
        ur = u.int_in(d["unreg_cnt"], 0, 10000000)
        pr = u.int_in(d["pruned_cnt"], 0, 10000000)
        if None in (tk, ur, pr) or ur > tk or pr > ur:
            return u.inv(tid, "bad_input")
        left = ur - pr
        active = tk - ur
        ur_bps = u.div_he(ur * 10000, tk)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_left": left,
            "active_tokens": active,
            "unreg_bps": ur_bps,
            "prune_done": left == 0,
        }

    def fn_render_keychain_rst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        kc = u.int_in(d["kc_items"], 1, 500)
        wp = u.int_in(d["wiped_cnt"], 0, 500)
        st = u.int_in(d["stale_tok"], 0, 500)
        if None in (kc, wp, st) or wp > kc or st > kc:
            return u.inv(tid, "bad_input")
        left = kc - wp
        wipe_bps = u.div_he(wp * 10000, kc)
        return {
            "task_id": tid,
            "status": "valid",
            "leftover_items": left,
            "wipe_bps": wipe_bps,
            "reset_clean": left == 0 and st == 0,
        }

    def fn_render_rel_train(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cd = u.int_in(d["cadence_days"], 7, 90)
        rd = u.int_in(d["review_days"], 1, 30)
        qd = u.int_in(d["qa_days"], 1, 30)
        if None in (cd, rd, qd) or rd + qd > cd:
            return u.inv(tid, "bad_input")
        dev_d = cd - rd - qd
        buf_bps = u.div_he((rd + qd) * 10000, cd)
        return {
            "task_id": tid,
            "status": "valid",
            "dev_days": dev_d,
            "buffer_bps": buf_bps,
            "train_viable": dev_d >= 5,
        }

    def fn_render_rc_def_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        fl = u.int_in(d["flags"], 1, 5000)
        df = u.int_in(d["defaulted"], 0, 5000)
        nr = u.int_in(d["null_risks"], 0, 5000)
        if None in (fl, df, nr) or df > fl or nr > fl:
            return u.inv(tid, "bad_input")
        miss_d = fl - df
        def_bps = u.div_he(df * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_defaults": miss_d,
            "default_bps": def_bps,
            "rc_safe": miss_d == 0 and nr == 0,
        }

    RENDER_FNS = {
        "sw-mob-push-loc-key-parity": fn_render_push_lockey,
        "sw-mob-push-token-staleness-prune": fn_render_push_prune,
        "sw-mob-reinstall-keychain-reset": fn_render_keychain_rst,
        "sw-mob-release-train-calendar": fn_render_rel_train,
        "sw-mob-remote-config-default-lint": fn_render_rc_def_lint,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "nutr_label": "sw-mob-store-privacy-nutrition-label",
        "sub_fsm": "sw-mob-sub-grace-billing-fsm",
        "swiftui_prev": "sw-mob-swiftui-preview-build-audit",
        "fold_break": "sw-mob-tablet-foldable-breakpoint",
        "sdk_sunset": "sw-mob-thirdparty-sdk-sunset-plan",
    }

    def fn_render_nutr_label(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        st = u.int_in(d["sdk_types"], 1, 500)
        ds = u.int_in(d["disclosed"], 0, 500)
        ud = u.int_in(d["undeclared"], 0, 500)
        if None in (st, ds, ud) or ds + ud > st:
            return u.inv(tid, "bad_input")
        unmap = st - ds - ud
        disc_bps = u.div_he(ds * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped_types": unmap,
            "disclosed_bps": disc_bps,
            "label_pass": ud == 0 and unmap == 0,
        }

    def fn_render_sub_fsm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ev = u.int_in(d["events"], 1, 50000)
        eo = u.int_in(d["entitled_ok"], 0, 50000)
        bh = u.int_in(d["bad_hops"], 0, 50000)
        if None in (ev, eo, bh) or eo > ev or bh > ev:
            return u.inv(tid, "bad_input")
        miss_e = ev - eo
        fsm_bps = u.div_he((ev - bh) * 10000, ev)
        return {
            "task_id": tid,
            "status": "valid",
            "missed_events": miss_e,
            "fsm_bps": fsm_bps,
            "fsm_pass": bh == 0 and miss_e == 0,
        }

    def fn_render_swiftui_prev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pr = u.int_in(d["previews"], 1, 5000)
        pu = u.int_in(d["pure_prev"], 0, 5000)
        nt = u.int_in(d["net_calls"], 0, 5000)
        if None in (pr, pu, nt) or pu > pr:
            return u.inv(tid, "bad_input")
        impure = pr - pu
        pure_bps = u.div_he(pu * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "impure_previews": impure,
            "pure_bps": pure_bps,
            "preview_clean": impure == 0 and nt == 0,
        }

    def fn_render_fold_break(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        wd = u.int_in(d["width_dp"], 320, 1200)
        cl = u.int_in(d["cols_cnt"], 1, 12)
        hg = u.int_in(d["hinge_dp"], 0, 120)
        if None in (wd, cl, hg) or hg >= wd:
            return u.inv(tid, "bad_input")
        usable = wd - hg
        col_dp = u.div_he(usable, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_dp": usable,
            "col_dp": col_dp,
            "expanded_class": wd >= 840,
            "col_readable": col_dp >= 160,
        }

    def fn_render_sdk_sunset(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sd = u.int_in(d["sdks"], 1, 1000)
        eo = u.int_in(d["eol_sdks"], 0, 1000)
        up = u.int_in(d["upgraded"], 0, 1000)
        if None in (sd, eo, up) or eo > sd or up > eo:
            return u.inv(tid, "bad_input")
        rem = eo - up
        eol_bps = u.div_he(eo * 10000, sd)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_eol": rem,
            "eol_bps": eol_bps,
            "sunset_clear": rem == 0,
        }

    RENDER_FNS = {
        "sw-mob-store-privacy-nutrition-label": fn_render_nutr_label,
        "sw-mob-sub-grace-billing-fsm": fn_render_sub_fsm,
        "sw-mob-swiftui-preview-build-audit": fn_render_swiftui_prev,
        "sw-mob-tablet-foldable-breakpoint": fn_render_fold_break,
        "sw-mob-thirdparty-sdk-sunset-plan": fn_render_sdk_sunset,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
