#!/usr/bin/env python3
"""Clean-room independent verifier for sw-mob-ios-bg-modes-audit."""
from __future__ import annotations
import re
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

    def fn_check_ios_bg_modes(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        xml = u.str_id(d["plist_xml"], 210)
        calls = u.str_id(d["api_calls"], 160)
        if xml is None or calls is None or not xml.startswith("<"):
            return u.inv(tid, "bad_input")
        decl = set()
        i = 0
        while i < len(xml):
            a = xml.find("<string>", i)
            if a == -1:
                break
            b = xml.find("</string>", a + 8)
            if b == -1:
                return u.inv(tid, "bad_input")
            m = xml[a + 8:b].strip()
            if not m:
                return u.inv(tid, "bad_input")
            decl.add(m)
            i = b + 9
        if not decl:
            return u.inv(tid, "bad_input")
        mp = {
            "AVAudioSession": "audio", "AVPlayer": "audio",
            "CLLocationManager": "location",
            "PKPushRegistry": "voip", "CXProvider": "voip",
            "BGAppRefreshTask": "fetch", "BGProcessingTask": "processing",
            "CBCentralManager": "bluetooth-central",
            "UNUserNotificationCenter": "remote-notification",
        }
        known = set(mp.values())
        need = set()
        for c in calls.split("|"):
            c = c.strip()
            if not c:
                return u.inv(tid, "bad_input")
            if c in mp:
                need.add(mp[c])
        unk = len(decl - known)
        unu = len((decl & known) - need)
        und = len(need - decl)
        hit = len(decl & need)
        return {
            "task_id": tid,
            "status": "valid",
            "declared_count": len(decl),
            "unused_count": unu,
            "undeclared_count": und,
            "unknown_count": unk,
            "used_bps": rhe(hit * 10000, len(decl)),
            "review_safe": (unu + und + unk) == 0,
        }

    def fn_check_carplay_ent(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        imp = u.str_id(d["code_imports"], 120)
        xml = u.str_id(d["ent_plist"], 210)
        if imp is None or xml is None or not xml.startswith("<"):
            return u.inv(tid, "bad_input")
        fws = {
            "CarPlay": "com.apple.developer.carplay",
            "HealthKit": "com.apple.developer.healthkit",
            "SiriKit": "com.apple.developer.siri",
            "HomeKit": "com.apple.developer.homekit",
            "CoreNFC": "com.apple.developer.nfc",
        }
        us = set()
        for x in imp.split("|"):
            x = x.strip()
            if x not in fws:
                return u.inv(tid, "bad_input")
            us.add(x)
        active = []
        i = 0
        while i < len(xml):
            a = xml.find("<key>", i)
            if a == -1:
                break
            b = xml.find("</key>", a + 5)
            if b == -1:
                return u.inv(tid, "bad_input")
            ky = xml[a + 5:b].strip()
            tail = xml[b + 6:].lstrip()
            if tail.startswith("<true/>"):
                active.append(ky)
            elif not tail.startswith("<false/>"):
                return u.inv(tid, "bad_input")
            i = b + 6
        if not active:
            return u.inv(tid, "bad_input")
        granted = {fw for fw, pf in fws.items() if any(k == pf or k.startswith(pf + "-") for k in active)}
        ok_n = len(us & granted)
        ms = len(us - granted)
        ex = len(granted - us)
        return {
            "task_id": tid,
            "status": "valid",
            "used_count": len(us),
            "entitled_ok": ok_n,
            "missing_count": ms,
            "extra_count": ex,
            "entitle_bps": rhe(ok_n * 10000, len(us)),
            "ent_pass": (ms == 0) and (ex == 0),
        }

    def fn_check_ios_dep_floor(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        a = u.int_in(d["xcode_ver"], 120, 260)
        b = u.int_in(d["pod_ver"], 120, 260)
        c = u.int_in(d["spm_ver"], 120, 260)
        if any(v is None for v in (a, b, c)):
            return u.inv(tid, "bad_input")
        def bounds3(x, y, z):
            mn = x
            if y < mn:
                mn = y
            if z < mn:
                mn = z
            mx = x
            if y > mx:
                mx = y
            if z > mx:
                mx = z
            return mn, mx
        low, high = bounds3(a, b, c)
        gap = high - low
        return {
            "task_id": tid,
            "status": "valid",
            "min_ver": low,
            "max_ver": high,
            "drift_span": gap,
            "aligned": low == high,
        }

    def fn_check_dsym_uuid(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["slices"], 1, 500)
        hit = u.int_in(d["uuid_match"], 0, 500)
        no_d = u.int_in(d["miss_dsym"], 0, 500)
        if any(x is None for x in (tot, hit, no_d)) or (hit + no_d) > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        bad = tot - (hit + no_d)
        bps = rhe(hit * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "mismatched_uuid": bad,
            "match_bps": bps,
            "sym_ready": (no_d == 0) and (bad == 0),
        }

    def fn_check_sdk_xcpriv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["manifests_raw"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        tr = False
        dm_set = set()
        rs_set = set()
        raw_r = 0
        cnt = 0
        for item in txt.split("|"):
            ps = [x.strip() for x in item.split(";")]
            if len(ps) < 2 or not ps[0]:
                return u.inv(tid, "bad_input")
            mp = {}
            for x in ps[1:]:
                eq = x.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = x[:eq].strip(), x[eq + 1:].strip()
                if k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if set(mp) - {"track", "api", "dom"} or mp.get("track") not in ("0", "1"):
                return u.inv(tid, "bad_input")
            cnt += 1
            if mp["track"] == "1":
                tr = True
            if mp.get("dom"):
                for h in mp["dom"].split(","):
                    h = h.strip().lower()
                    if not h or "." not in h:
                        return u.inv(tid, "bad_input")
                    dm_set.add(h)
            if mp.get("api"):
                for cd in mp["api"].split(","):
                    cd = cd.strip().upper()
                    if len(cd) != 6 or cd[4] != "." or any(c not in "0123456789ABCDEF" for c in cd[:4]) or not ("0" <= cd[5] <= "9"):
                        return u.inv(tid, "bad_input")
                    raw_r += 1
                    rs_set.add(cd)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "manifest_count": cnt,
            "tracking_enabled": tr,
            "merged_domains": sorted(dm_set),
            "merged_reasons": sorted(rs_set),
            "dup_reasons_removed": raw_r - len(rs_set),
            "merge_clean": True,
        }

    CHECK_FNS = {
        "sw-mob-ios-bg-modes-audit": fn_check_ios_bg_modes,
        "sw-mob-ios-carplay-siri-entitlement": fn_check_carplay_ent,
        "sw-mob-ios-deployment-target-floor": fn_check_ios_dep_floor,
        "sw-mob-ios-dsym-uuid-match": fn_check_dsym_uuid,
        "sw-mob-ios-sdk-xcprivacy-merge": fn_check_sdk_xcpriv,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "skad_lint": "sw-mob-ios-skadnetwork-ids-lint",
        "aasa_cache": "sw-mob-ios-universal-link-cache-qa",
        "url_schemes": "sw-mob-ios-url-schemes-audit",
        "play_sku_par": "sw-mob-play-billing-sku-parity",
        "pod_spm_dup": "sw-mob-podfile-spm-dup-audit",
    }

    def fn_check_skad_lint(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        xml = u.str_id(d["plist_xml"], 220)
        if xml is None or not xml.startswith("<"):
            return u.inv(tid, "bad_input")
        vals = []
        i = 0
        while i < len(xml):
            a = xml.find("<string>", i)
            if a == -1:
                break
            b = xml.find("</string>", a + 8)
            if b == -1:
                return u.inv(tid, "bad_input")
            v = xml[a + 8:b].strip()
            if not v:
                return u.inv(tid, "bad_input")
            vals.append(v)
            i = b + 9
        if not vals:
            return u.inv(tid, "bad_input")
        unq = set()
        dp = bf = up = 0
        for x in vals:
            lx = x.lower()
            if x != lx:
                up += 1
            if lx in unq:
                dp += 1
            unq.add(lx)
            if len(lx) > 50 or not lx.endswith(".skadnetwork") or len(lx[:-12]) != 10 or not lx[:-12].isalnum():
                bf += 1
        ok = len(vals) - dp - bf - up
        if ok < 0:
            ok = 0
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(vals),
            "unique_ids": len(unq),
            "dup_count": dp,
            "bad_format_count": bf,
            "uppercase_count": up,
            "clean_bps": rhe(ok * 10000, len(vals)),
            "skad_pass": (dp == 0) and (bf == 0) and (up == 0),
        }

    def fn_check_aasa_cache(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sz = u.int_in(d["aasa_bytes"], 1, 500000)
        hops = u.int_in(d["redirects"], 0, 50)
        ttl = u.int_in(d["age_sec"], 0, 31536000)
        if any(x is None for x in (sz, hops, ttl)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        ov = sz - 131072 if sz > 131072 else 0
        ubps = rhe(sz * 10000, 131072)
        return {
            "task_id": tid,
            "status": "valid",
            "over_bytes": ov,
            "util_bps": ubps,
            "aasa_ready": (ov == 0) and (hops == 0) and (ttl > 299),
        }

    def fn_check_url_schemes(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["plist_spec"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if k in mp or k not in ("bundle", "query"):
                return u.inv(tid, "bad_input")
            mp[k] = [t.strip() for t in v.split(",") if t.strip()]
        if set(mp) != {"bundle", "query"}:
            return u.inv(tid, "bad_input")
        bad = fb = dp = 0
        reserved = ("http", "https", "mailto", "tel", "sms", "file")
        bs = set()
        for x in mp["bundle"]:
            lx = x.lower()
            if lx in bs:
                dp += 1
            bs.add(lx)
            if not lx or not ("a" <= lx[0] <= "z") or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "+.-") for c in lx):
                bad += 1
            if lx in reserved:
                fb += 1
        qs = set()
        for x in mp["query"]:
            lx = x.lower()
            if lx in qs:
                dp += 1
            qs.add(lx)
            if not lx or not ("a" <= lx[0] <= "z") or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "+.-") for c in lx):
                bad += 1
        ov = len(mp["query"]) - 50 if len(mp["query"]) > 50 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "bundle_count": len(mp["bundle"]),
            "query_count": len(mp["query"]),
            "dup_count": dp,
            "bad_scheme_count": bad,
            "forbidden_bundle_count": fb,
            "over_50_cap": ov,
            "scheme_pass": (dp + bad + fb + ov) == 0,
        }

    def fn_check_play_sku_par(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["skus"], 1, 5000)
        hit = u.int_in(d["matched_sku"], 0, 5000)
        drf = u.int_in(d["price_drift"], 0, 5000)
        if any(x is None for x in (tot, hit, drf)) or hit > tot or drf > hit:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - hit
        bps = rhe(hit * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_skus": gap,
            "match_bps": bps,
            "sku_pass": (gap == 0) and (drf == 0),
        }

    def fn_check_pod_spm_dup(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pods = u.int_in(d["pod_pkgs"], 1, 2000)
        spms = u.int_in(d["spm_pkgs"], 1, 2000)
        dups = u.int_in(d["dup_pkgs"], 0, 2000)
        if any(v is None for v in (pods, spms, dups)):
            return u.inv(tid, "bad_input")
        cap = pods if pods < spms else spms
        if dups > cap:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        unq = pods + spms - dups
        bps = rhe(dups * 10000, unq)
        return {
            "task_id": tid,
            "status": "valid",
            "unique_pkgs": unq,
            "dup_bps": bps,
            "graph_clean": dups == 0,
        }

    CHECK_FNS = {
        "sw-mob-ios-skadnetwork-ids-lint": fn_check_skad_lint,
        "sw-mob-ios-universal-link-cache-qa": fn_check_aasa_cache,
        "sw-mob-ios-url-schemes-audit": fn_check_url_schemes,
        "sw-mob-play-billing-sku-parity": fn_check_play_sku_par,
        "sw-mob-podfile-spm-dup-audit": fn_check_pod_spm_dup,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "push_lockey": "sw-mob-push-loc-key-parity",
        "push_prune": "sw-mob-push-token-staleness-prune",
        "keychain_rst": "sw-mob-reinstall-keychain-reset",
        "rel_train": "sw-mob-release-train-calendar",
        "rc_def_lint": "sw-mob-remote-config-default-lint",
    }

    def fn_check_push_lockey(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["loc_keys"], 1, 5000)
        i_n = u.int_in(d["ios_ok"], 0, 5000)
        a_n = u.int_in(d["and_ok"], 0, 5000)
        if any(v is None for v in (tot, i_n, a_n)) or i_n > tot or a_n > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gi = tot - i_n
        ga = tot - a_n
        lo = i_n if i_n < a_n else a_n
        bps = rhe(lo * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_ios": gi,
            "miss_android": ga,
            "parity_bps": bps,
            "push_l10n_ok": (gi == 0) and (ga == 0),
        }

    def fn_check_push_prune(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["tokens"], 1, 10000000)
        dead = u.int_in(d["unreg_cnt"], 0, 10000000)
        rm = u.int_in(d["pruned_cnt"], 0, 10000000)
        if any(x is None for x in (tot, dead, rm)) or dead > tot or rm > dead:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        rem = dead - rm
        live = tot - dead
        bps = rhe(dead * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_left": rem,
            "active_tokens": live,
            "unreg_bps": bps,
            "prune_done": rem == 0,
        }

    def fn_check_keychain_rst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["kc_items"], 1, 500)
        clr = u.int_in(d["wiped_cnt"], 0, 500)
        old = u.int_in(d["stale_tok"], 0, 500)
        if any(v is None for v in (tot, clr, old)) or clr > tot or old > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - clr
        bps = rhe(clr * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "leftover_items": rem,
            "wipe_bps": bps,
            "reset_clean": (rem == 0) and (old == 0),
        }

    def fn_check_rel_train(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cyc = u.int_in(d["cadence_days"], 7, 90)
        rev = u.int_in(d["review_days"], 1, 30)
        tst = u.int_in(d["qa_days"], 1, 30)
        if any(x is None for x in (cyc, rev, tst)):
            return u.inv(tid, "bad_input")
        buf = rev + tst
        if buf > cyc:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        build = cyc - buf
        bps = rhe(buf * 10000, cyc)
        return {
            "task_id": tid,
            "status": "valid",
            "dev_days": build,
            "buffer_bps": bps,
            "train_viable": build > 4,
        }

    def fn_check_rc_def_lint(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["flags"], 1, 5000)
        ok = u.int_in(d["defaulted"], 0, 5000)
        bad = u.int_in(d["null_risks"], 0, 5000)
        if any(v is None for v in (tot, ok, bad)) or ok > tot or bad > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        gap = tot - ok
        bps = rhe(ok * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_defaults": gap,
            "default_bps": bps,
            "rc_safe": (gap == 0) and (bad == 0),
        }

    CHECK_FNS = {
        "sw-mob-push-loc-key-parity": fn_check_push_lockey,
        "sw-mob-push-token-staleness-prune": fn_check_push_prune,
        "sw-mob-reinstall-keychain-reset": fn_check_keychain_rst,
        "sw-mob-release-train-calendar": fn_check_rel_train,
        "sw-mob-remote-config-default-lint": fn_check_rc_def_lint,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "nutr_label": "sw-mob-store-privacy-nutrition-label",
        "sub_fsm": "sw-mob-sub-grace-billing-fsm",
        "swiftui_prev": "sw-mob-swiftui-preview-build-audit",
        "fold_break": "sw-mob-tablet-foldable-breakpoint",
        "sdk_sunset": "sw-mob-thirdparty-sdk-sunset-plan",
    }

    def fn_check_nutr_label(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["sdk_types"], 1, 500)
        ok = u.int_in(d["disclosed"], 0, 500)
        bad = u.int_in(d["undeclared"], 0, 500)
        if any(v is None for v in (tot, ok, bad)) or (ok + bad) > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - (ok + bad)
        bps = rhe(ok * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped_types": rem,
            "disclosed_bps": bps,
            "label_pass": (bad == 0) and (rem == 0),
        }

    def fn_check_sub_fsm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["events"], 1, 50000)
        ok = u.int_in(d["entitled_ok"], 0, 50000)
        err = u.int_in(d["bad_hops"], 0, 50000)
        if any(x is None for x in (tot, ok, err)) or ok > tot or err > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        gap = tot - ok
        good = tot - err
        bps = rhe(good * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "missed_events": gap,
            "fsm_bps": bps,
            "fsm_pass": (err == 0) and (gap == 0),
        }

    def fn_check_swiftui_prev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["previews"], 1, 5000)
        ok = u.int_in(d["pure_prev"], 0, 5000)
        net = u.int_in(d["net_calls"], 0, 5000)
        if any(v is None for v in (tot, ok, net)) or ok > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        bad = tot - ok
        bps = rhe(ok * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "impure_previews": bad,
            "pure_bps": bps,
            "preview_clean": (bad == 0) and (net == 0),
        }

    def fn_check_fold_break(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        w_dp = u.int_in(d["width_dp"], 320, 1200)
        cols = u.int_in(d["cols_cnt"], 1, 12)
        fold = u.int_in(d["hinge_dp"], 0, 120)
        if any(x is None for x in (w_dp, cols, fold)) or fold >= w_dp:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        net_w = w_dp - fold
        per_c = rhe(net_w, cols)
        return {
            "task_id": tid,
            "status": "valid",
            "usable_dp": net_w,
            "col_dp": per_c,
            "expanded_class": w_dp > 839,
            "col_readable": per_c > 159,
        }

    def fn_check_sdk_sunset(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["sdks"], 1, 1000)
        old = u.int_in(d["eol_sdks"], 0, 1000)
        done = u.int_in(d["upgraded"], 0, 1000)
        if any(v is None for v in (tot, old, done)) or old > tot or done > old:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        left = old - done
        bps = rhe(old * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_eol": left,
            "eol_bps": bps,
            "sunset_clear": left == 0,
        }

    CHECK_FNS = {
        "sw-mob-store-privacy-nutrition-label": fn_check_nutr_label,
        "sw-mob-sub-grace-billing-fsm": fn_check_sub_fsm,
        "sw-mob-swiftui-preview-build-audit": fn_check_swiftui_prev,
        "sw-mob-tablet-foldable-breakpoint": fn_check_fold_break,
        "sw-mob-thirdparty-sdk-sunset-plan": fn_check_sdk_sunset,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "iOS Info.plist UIBackgroundModes + code API calls to App Review risk check": "sw-mob-ios-bg-modes-audit",
  "iOS CarPlay/HealthKit/SiriKit usage code vs entitlements to audit JSON": "sw-mob-ios-carplay-siri-entitlement",
  "Xcode target + Podfile + Package.swift to iOS min-version drift audit": "sw-mob-ios-deployment-target-floor",
  "dwarfdump --uuid outputs vs .ipa binary slice UUIDs to symbolication check": "sw-mob-ios-dsym-uuid-match",
  "App + third-party SDK PrivacyInfo.xcprivacy files to merged app manifest": "sw-mob-ios-sdk-xcprivacy-merge",
  "iOS Info.plist SKAdNetworkItems array to duplicate & 50-char ID lint": "sw-mob-ios-skadnetwork-ids-lint",
  "AASA JSON + HTTP headers + CDN redirects to Apple CDN fetch readiness QA": "sw-mob-ios-universal-link-cache-qa",
  "iOS Info.plist CFBundleURLTypes & LSApplicationQueriesSchemes to audit": "sw-mob-ios-url-schemes-audit",
  "Google Play Billing product export JSON vs backend catalog to offer parity": "sw-mob-play-billing-sku-parity",
  "Podfile.lock + Package.resolved to duplicate native SDK & version drift": "sw-mob-podfile-spm-dup-audit",
  "Backend push loc-key/loc-args map vs iOS/Android string tables to audit": "sw-mob-push-loc-key-parity",
  "APNs/FCM delivery feedback logs JSONL to Unregistered token prune list": "sw-mob-push-token-staleness-prune",
  "iOS Keychain vs UserDefaults auth state spec to post-reinstall wipe plan": "sw-mob-reinstall-keychain-reset",
  "Biweekly mobile train spec + store review buffers to cutover schedule": "sw-mob-release-train-calendar",
  "Firebase/Statsig mobile remote-config defaults vs schema to null-crash lint": "sw-mob-remote-config-default-lint",
  "iOS App Privacy JSON + SDK data inventory to Apple nutrition-label audit": "sw-mob-store-privacy-nutrition-label",
  "App Store / Play subscription webhook events to entitlement FSM tests": "sw-mob-sub-grace-billing-fsm",
  "SwiftUI #Preview blocks to network/singleton dependency & crash audit": "sw-mob-swiftui-preview-build-audit",
  "Mobile layout specs across 320dp..1200dp widths to size-class & fold QA": "sw-mob-tablet-foldable-breakpoint",
  "Mobile Podfile/Gradle SDK versions + vendor EOL table to upgrade queue": "sw-mob-thirdparty-sdk-sunset-plan"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
