#!/usr/bin/env python3
"""Deterministic renderer for sw-mob-device-qa-matrix-cover."""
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
  "sw-mob-device-qa-matrix-cover": "sw-mob-device-qa-matrix-cover",
  "sw-mob-exif-gps-strip-check": "sw-mob-exif-gps-strip-check",
  "sw-mob-fastlane-lane-hygiene": "sw-mob-fastlane-lane-hygiene",
  "sw-mob-firebase-config-parity": "sw-mob-firebase-config-parity",
  "sw-mob-flutter-arb-l10n-audit": "sw-mob-flutter-arb-l10n-audit",
  "sw-mob-ios-dynamic-type-audit": "sw-mob-ios-dynamic-type-audit",
  "sw-mob-ios-export-compliance-check": "sw-mob-ios-export-compliance-check",
  "sw-mob-ios-keychain-access-audit": "sw-mob-ios-keychain-access-audit",
  "sw-mob-ios-live-activity-push-qa": "sw-mob-ios-live-activity-push-qa",
  "sw-mob-ios-provisioning-expiry": "sw-mob-ios-provisioning-expiry",
  "sw-mob-ios-widget-appgroup-parity": "sw-mob-ios-widget-appgroup-parity",
  "sw-mob-kmp-expect-actual-audit": "sw-mob-kmp-expect-actual-audit",
  "sw-mob-l10n-text-expansion-risk": "sw-mob-l10n-text-expansion-risk",
  "sw-mob-local-db-migration-matrix": "sw-mob-local-db-migration-matrix",
  "sw-mob-location-battery-tier-map": "sw-mob-location-battery-tier-map",
  "sw-mob-mobile-ci-image-pin-sync": "sw-mob-mobile-ci-image-pin-sync",
  "sw-mob-mobile-dark-splash-audit": "sw-mob-mobile-dark-splash-audit",
  "sw-mob-mobile-ndk-abi-strip-check": "sw-mob-mobile-ndk-abi-strip-check",
  "sw-mob-offline-sync-queue-spec": "sw-mob-offline-sync-queue-spec",
  "sw-mob-ota-binary-size-budget": "sw-mob-ota-binary-size-budget"
}
REQ_FIELDS = {
  "sw-mob-device-qa-matrix-cover": [
    "devices"
  ],
  "sw-mob-exif-gps-strip-check": [
    "dumps"
  ],
  "sw-mob-fastlane-lane-hygiene": [
    "files"
  ],
  "sw-mob-firebase-config-parity": [
    "android",
    "ios"
  ],
  "sw-mob-flutter-arb-l10n-audit": [
    "template",
    "locales"
  ],
  "sw-mob-ios-dynamic-type-audit": [
    "font_size",
    "scaling",
    "number_of_lines",
    "fixed_height"
  ],
  "sw-mob-ios-export-compliance-check": [
    "usage",
    "flag",
    "docs"
  ],
  "sw-mob-ios-keychain-access-audit": [
    "accessibility",
    "is_sensitive",
    "passcode_guard"
  ],
  "sw-mob-ios-live-activity-push-qa": [
    "content_json",
    "stale_after",
    "push_type"
  ],
  "sw-mob-ios-provisioning-expiry": [
    "exp",
    "rel",
    "ptype",
    "team",
    "eteam",
    "ents",
    "req"
  ],
  "sw-mob-ios-widget-appgroup-parity": [
    "bundle",
    "main",
    "widget",
    "share",
    "kc_main",
    "kc_widget",
    "kc_share"
  ],
  "sw-mob-kmp-expect-actual-audit": [
    "common",
    "android",
    "ios"
  ],
  "sw-mob-l10n-text-expansion-risk": [
    "source",
    "de",
    "fi",
    "ru",
    "max_chars",
    "char_px",
    "max_px"
  ],
  "sw-mob-local-db-migration-matrix": [
    "target",
    "supported",
    "edges",
    "destructive"
  ],
  "sw-mob-location-battery-tier-map": [
    "features",
    "perm",
    "accuracy"
  ],
  "sw-mob-mobile-ci-image-pin-sync": [
    "ci",
    "pin"
  ],
  "sw-mob-mobile-dark-splash-audit": [
    "ios_l",
    "ios_d",
    "and_l",
    "and_d",
    "post",
    "expect",
    "ios_r",
    "and_r"
  ],
  "sw-mob-mobile-ndk-abi-strip-check": [
    "abis",
    "req_abis",
    "ban_abis",
    "ios",
    "ios_req",
    "align_kb"
  ],
  "sw-mob-offline-sync-queue-spec": [
    "op",
    "sprev",
    "snext",
    "status",
    "strategy",
    "base_ms",
    "cap_ms",
    "max_retry"
  ],
  "sw-mob-ota-binary-size-budget": [
    "bin",
    "fw",
    "assets",
    "fonts",
    "locales",
    "budget",
    "limit"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-mob-device-qa-matrix-cover": [
    "devices",
    "devices_csv"
  ],
  "sw-mob-exif-gps-strip-check": [
    "dumps"
  ],
  "sw-mob-fastlane-lane-hygiene": [
    "ci",
    "files"
  ],
  "sw-mob-firebase-config-parity": [
    "android",
    "ios"
  ],
  "sw-mob-flutter-arb-l10n-audit": [
    "locales",
    "template"
  ],
  "sw-mob-ios-dynamic-type-audit": [
    "fixed_height",
    "font_size",
    "number_of_lines",
    "scaling"
  ],
  "sw-mob-ios-export-compliance-check": [
    "docs",
    "flag",
    "usage"
  ],
  "sw-mob-ios-keychain-access-audit": [
    "accessibility",
    "is_sensitive",
    "passcode_guard"
  ],
  "sw-mob-ios-live-activity-push-qa": [
    "content_json",
    "push_type",
    "stale_after"
  ],
  "sw-mob-ios-provisioning-expiry": [
    "ents",
    "eteam",
    "exp",
    "ptype",
    "rel",
    "req",
    "team"
  ],
  "sw-mob-ios-widget-appgroup-parity": [
    "bundle",
    "kc_main",
    "kc_share",
    "kc_widget",
    "main",
    "share",
    "widget"
  ],
  "sw-mob-kmp-expect-actual-audit": [
    "android",
    "common",
    "ios"
  ],
  "sw-mob-l10n-text-expansion-risk": [
    "char_px",
    "de",
    "fi",
    "max_chars",
    "max_px",
    "ru",
    "source"
  ],
  "sw-mob-local-db-migration-matrix": [
    "destructive",
    "edges",
    "supported",
    "target"
  ],
  "sw-mob-location-battery-tier-map": [
    "accuracy",
    "features",
    "perm"
  ],
  "sw-mob-mobile-ci-image-pin-sync": [
    "ci",
    "pin"
  ],
  "sw-mob-mobile-dark-splash-audit": [
    "and_d",
    "and_l",
    "and_r",
    "expect",
    "ios_d",
    "ios_l",
    "ios_r",
    "post"
  ],
  "sw-mob-mobile-ndk-abi-strip-check": [
    "abis",
    "align_kb",
    "ban_abis",
    "ios",
    "ios_req",
    "req_abis"
  ],
  "sw-mob-offline-sync-queue-spec": [
    "base_ms",
    "cap_ms",
    "max_retry",
    "op",
    "snext",
    "sprev",
    "status",
    "strategy"
  ],
  "sw-mob-ota-binary-size-budget": [
    "assets",
    "bin",
    "budget",
    "fonts",
    "fw",
    "limit",
    "locales"
  ]
}.items()}
CSV_MODES = {
  "sw-mob-device-qa-matrix-cover": [
    "devices",
    "devices_csv"
  ]
}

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
        return _H.need(tid, list(req))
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
    def _r_icu(msg):
        out = set()
        i = 0
        n = len(msg)
        while i < n:
            if msg[i] == "{":
                j = i + 1
                if j < n and (msg[j].isalpha() or msg[j] == "_"):
                    k = j
                    while k < n and (msg[k].isalnum() or msg[k] == "_"):
                        k += 1
                    out.add(msg[j:k])
                    i = k
                    continue
            i += 1
        return out

    def _c_icu(msg):
        out = set()
        i = 0
        n = len(msg)
        while i < n:
            if msg[i] == "{":
                j = i + 1
                if j < n and (msg[j].isalpha() or msg[j] == "_"):
                    k = j
                    while k < n and (msg[k].isalnum() or msg[k] == "_"):
                        k += 1
                    out.add(msg[j:k])
                    i = k
                    continue
            i += 1
        return out

    def render_device_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        recs = []
        if d.get("devices") is not None:
            ds = d.get("devices")
            if not isinstance(ds, list) or not ds or len(ds) > 50:
                return u.inv(tid, "bad_device")
            for x in ds:
                if not isinstance(x, dict):
                    return u.inv(tid, "bad_device")
                osv = u.str_id(x.get("os"), 16)
                ram = u.int_in(x.get("ram_mb"), 1, 65536)
                wid = u.int_in(x.get("width_px"), 100, 8192)
                form = x.get("form")
                if type(form) is not str or form not in ("phone", "foldable", "tablet"):
                    return u.inv(tid, "bad_device")
                nt = x.get("notch")
                if type(nt) is not bool:
                    return u.inv(tid, "bad_device")
                ses = u.int_in(x.get("sessions"), 0, 10**9)
                if osv is None or ram is None or wid is None or ses is None:
                    return u.inv(tid, "bad_device")
                recs.append((osv, ram, wid, form, nt, ses))
        else:
            raw = d.get("devices_csv")
            rows = u.parse_csv(raw, ("os", "ram_mb", "width_px", "form", "notch", "sessions"), 50) if isinstance(raw, str) else None
            if rows is None or not rows:
                return u.inv(tid, "bad_device")
            for r in rows:
                if not isinstance(r, list) or len(r) != 6:
                    return u.inv(tid, "bad_device")
                osv = u.str_id(r[0], 16)
                ram = u.csv_int(r[1], 1, 65536)
                wid = u.csv_int(r[2], 100, 8192)
                form = r[3]
                if form not in ("phone", "foldable", "tablet"):
                    return u.inv(tid, "bad_device")
                nt = u.csv_bool(r[4])
                ses = u.csv_int(r[5], 0, 10**9)
                if osv is None or ram is None or wid is None or nt is None or ses is None:
                    return u.inv(tid, "bad_device")
                recs.append((osv, ram, wid, form, nt, ses))
        total = sum(r[5] for r in recs)
        if total <= 0:
            return u.inv(tid, "bad_total")
        os_ses = {}
        for r in recs:
            os_ses[r[0]] = os_ses.get(r[0], 0) + r[5]
        present = set()
        if any(r[1] <= 4096 for r in recs):
            present.add("low_ram")
        if any(r[2] >= 600 or r[3] in ("foldable", "tablet") for r in recs):
            present.add("large")
        if any(r[4] for r in recs):
            present.add("notch")
        covered = set()
        axes = set()
        chosen = []
        used = set()
        while True:
            os_cov = sum(os_ses[o] for o in covered)
            if covered and axes >= present and os_cov * 10000 >= 9500 * total:
                break
            best = -1
            best_score = None
            for i, r in enumerate(recs):
                if i in used:
                    continue
                da = 0
                if "low_ram" in present and "low_ram" not in axes and r[1] <= 4096:
                    da += 1
                if "large" in present and "large" not in axes and (r[2] >= 600 or r[3] in ("foldable", "tablet")):
                    da += 1
                if "notch" in present and "notch" not in axes and r[4]:
                    da += 1
                do = os_ses[r[0]] if r[0] not in covered else 0
                score = (da, do, r[5], -i)
                if best_score is None or score > best_score:
                    best_score = score
                    best = i
            if best_score is None or best < 0:
                break
            if best_score[0] == 0 and best_score[1] == 0:
                break
            used.add(best)
            chosen.append(best)
            r = recs[best]
            covered.add(r[0])
            if r[1] <= 4096:
                axes.add("low_ram")
            if r[2] >= 600 or r[3] in ("foldable", "tablet"):
                axes.add("large")
            if r[4]:
                axes.add("notch")
        changed = True
        while changed and len(chosen) > 1:
            changed = False
            for i in list(reversed(chosen)):
                trial = [j for j in chosen if j != i]
                if not trial:
                    continue
                ta = set()
                tc = set()
                for j in trial:
                    r = recs[j]
                    tc.add(r[0])
                    if r[1] <= 4096:
                        ta.add("low_ram")
                    if r[2] >= 600 or r[3] in ("foldable", "tablet"):
                        ta.add("large")
                    if r[4]:
                        ta.add("notch")
                tos = sum(os_ses[o] for o in tc)
                if ta >= present and tos * 10000 >= 9500 * total:
                    chosen = trial
                    covered = tc
                    axes = ta
                    changed = True
        os_cov = sum(os_ses[o] for o in covered)
        bps = (os_cov * 10000) // total
        cover_ok = os_cov * 10000 >= 9500 * total
        axes_ok = axes >= present
        roster = ["D" + str(i) for i in chosen]
        return {"task_id": tid, "status": "valid", "roster": roster,
                "selected_count": len(chosen), "os_coverage_bps": bps,
                "axes_covered": sorted(axes), "cover_ok": cover_ok,
                "axes_ok": axes_ok, "ok": cover_ok and axes_ok}

    def render_exif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        dumps = d.get("dumps")
        if not isinstance(dumps, list) or not dumps or len(dumps) > 50:
            return u.inv(tid, "bad_dump")
        blocklist = ("GPSLatitude", "GPSLongitude", "Make", "Model")
        out = []
        failed = 0
        for x in dumps:
            if not isinstance(x, dict):
                return u.inv(tid, "bad_dump")
            did = u.str_id(x.get("id"), 64)
            tags = x.get("tags")
            icc = x.get("icc")
            oi = u.int_in(x.get("orient_in"), 1, 8)
            oo = u.int_in(x.get("orient_out"), 1, 8)
            if did is None or not isinstance(tags, list) or len(tags) > 64 or type(icc) is not bool or oi is None or oo is None:
                return u.inv(tid, "bad_dump")
            clean_tags = []
            for t in tags:
                ts = u.str_id(t, 64)
                if ts is None:
                    return u.inv(tid, "bad_dump")
                clean_tags.append(ts)
            exif_clean = not any(t in blocklist for t in clean_tags)
            icc_ok = icc
            orient_ok = oi == oo
            ok = exif_clean and icc_ok and orient_ok
            if not ok:
                failed += 1
            out.append({"id": did, "exif_clean": exif_clean, "icc_ok": icc_ok,
                        "orient_ok": orient_ok, "ok": ok})
        return {"task_id": tid, "status": "valid", "dumps": out,
                "failed": failed, "all_ok": failed == 0}

    def render_fastlane(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        files = d.get("files")
        ci = d.get("ci", False)
        if type(ci) is not bool:
            return u.inv(tid, "bad_value")
        if not isinstance(files, list) or not files or len(files) > 20:
            return u.inv(tid, "bad_files")
        issues = []
        keys = ("api_key", "api_token", "match_password", "app_password",
                "store_password", "play_json_key", "secret_key")
        for f in files:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_files")
            path = u.str_id(f.get("path"), 80)
            content = f.get("content")
            if path is None or not isinstance(content, str) or len(content) > 4000:
                return u.inv(tid, "bad_files")
            for ln, line in enumerate(content.split("\n"), 1):
                stripped = line.lstrip()
                low = stripped.lower()
                if stripped.startswith("#"):
                    continue
                if any(k in low for k in keys) and "env[" not in low and ('"' in line or "'" in line):
                    issues.append({"path": path, "rule": "secret", "line": ln})
                if stripped.startswith("plugin "):
                    rest = stripped[len("plugin "):]
                    if "," not in rest or not any(ch.isdigit() for ch in rest.split(",", 1)[1]):
                        issues.append({"path": path, "rule": "unpinned", "line": ln})
                if ci and "match(" in stripped and "readonly: true" not in stripped:
                    issues.append({"path": path, "rule": "match_ci", "line": ln})
                if ("deliver(" in stripped or "upload_to_app_store" in stripped or "pilot(" in stripped) and "skip_waiting_for_build_processing: true" not in stripped:
                    issues.append({"path": path, "rule": "skip_wait", "line": ln})
        return {"task_id": tid, "status": "valid", "issues": issues,
                "issue_count": len(issues), "clean": len(issues) == 0}

    def render_firebase(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        an = d.get("android")
        ios = d.get("ios")
        if not isinstance(an, dict) or not isinstance(ios, dict):
            return u.inv(tid, "bad_cfg")
        ap = u.str_id(an.get("project_id"), 80)
        ab = u.str_id(an.get("storage_bucket"), 80)
        apkg = u.str_id(an.get("package_name"), 120)
        ip = u.str_id(ios.get("project_id"), 80)
        ib = u.str_id(ios.get("storage_bucket"), 80)
        ibun = u.str_id(ios.get("bundle_id"), 120)
        if ap is None or ab is None or apkg is None or ip is None or ib is None or ibun is None:
            return u.inv(tid, "bad_cfg")
        asha = an.get("sha256")
        isha = ios.get("sha256")
        if not isinstance(asha, list) or not isinstance(isha, list) or not asha or not isha or len(asha) > 20 or len(isha) > 20:
            return u.inv(tid, "bad_cfg")
        aset = set()
        iset = set()
        hexd = "0123456789ABCDEF"
        for x in asha:
            if type(x) is not str:
                return u.inv(tid, "bad_cfg")
            s = x.upper()
            if ":" in s:
                parts = s.split(":")
                if len(parts) != 32 or any(len(p) != 2 or any(c not in hexd for c in p) for p in parts):
                    return u.inv(tid, "bad_cfg")
                s = "".join(parts)
            elif len(s) != 64 or any(c not in hexd for c in s):
                return u.inv(tid, "bad_cfg")
            aset.add(s)
        for x in isha:
            if type(x) is not str:
                return u.inv(tid, "bad_cfg")
            s = x.upper()
            if ":" in s:
                parts = s.split(":")
                if len(parts) != 32 or any(len(p) != 2 or any(c not in hexd for c in p) for p in parts):
                    return u.inv(tid, "bad_cfg")
                s = "".join(parts)
            elif len(s) != 64 or any(c not in hexd for c in s):
                return u.inv(tid, "bad_cfg")
            iset.add(s)
        mm = []
        if ap != ip:
            mm.append("project")
        if ab != ib:
            mm.append("bucket")
        if apkg != ibun:
            mm.append("app")
        if aset != iset:
            mm.append("sha")
        return {"task_id": tid, "status": "valid", "project_match": ap == ip,
                "bucket_match": ab == ib, "app_id_match": apkg == ibun,
                "sha_match": aset == iset, "mismatches": mm, "ok": len(mm) == 0}

    def render_arb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        tmpl = d.get("template")
        locs = d.get("locales")
        if not isinstance(tmpl, dict) or not isinstance(locs, dict) or len(tmpl) > 200 or len(locs) > 20:
            return u.inv(tid, "bad_arb")
        allowed_types = ("String", "int", "double", "num", "DateTime")
        errors = []
        tkeys = []
        meta = {}
        for k in sorted(tmpl.keys()):
            if not isinstance(k, str) or not k or len(k) > 80:
                return u.inv(tid, "bad_arb")
            v = tmpl[k]
            if k.startswith("@@"):
                if not isinstance(v, str):
                    return u.inv(tid, "bad_arb")
                continue
            if k.startswith("@"):
                if not isinstance(v, dict):
                    return u.inv(tid, "bad_arb")
                meta[k] = v
                continue
            if not isinstance(v, str):
                return u.inv(tid, "bad_arb")
            tkeys.append(k)
        good_names = {}
        for k in tkeys:
            m = meta.get("@" + k)
            if not isinstance(m, dict):
                errors.append({"locale": "template", "code": "no_meta", "key": k})
                good_names[k] = set()
                continue
            names = set()
            ph = m.get("placeholders")
            if ph is not None:
                if not isinstance(ph, dict):
                    return u.inv(tid, "bad_arb")
                for pn, pd in ph.items():
                    if not isinstance(pn, str) or not pn or len(pn) > 40 or not isinstance(pd, dict):
                        return u.inv(tid, "bad_arb")
                    pt = pd.get("type")
                    if type(pt) is not str or pt not in allowed_types:
                        errors.append({"locale": "template", "code": "bad_type", "key": k})
                    names.add(pn)
            good_names[k] = names
        tnames = {}
        for k in tkeys:
            tnames[k] = _r_icu(tmpl[k])
        for loc in sorted(locs.keys()):
            ld = locs[loc]
            if not isinstance(loc, str) or not loc or len(loc) > 20 or not isinstance(ld, dict):
                return u.inv(tid, "bad_arb")
            loc_keys = set()
            for k in sorted(ld.keys()):
                if not isinstance(k, str) or not k or len(k) > 80:
                    return u.inv(tid, "bad_arb")
                if k.startswith("@"):
                    continue
                if not isinstance(ld[k], str):
                    return u.inv(tid, "bad_arb")
                loc_keys.add(k)
            ts = set(tkeys)
            for k in sorted(ts - loc_keys):
                errors.append({"locale": loc, "code": "missing", "key": k})
            for k in sorted(loc_keys - ts):
                errors.append({"locale": loc, "code": "extra", "key": k})
            for k in sorted(ts & loc_keys):
                if _r_icu(ld[k]) != tnames[k]:
                    errors.append({"locale": loc, "code": "icu_diff", "key": k})
        errors.sort(key=lambda e: (e["locale"], e["key"], e["code"]))
        return {"task_id": tid, "status": "valid", "errors": errors,
                "error_count": len(errors), "ok": len(errors) == 0,
                "keys_checked": len(tkeys), "locales_checked": len(locs)}

    RENDER_FNS = {
        "sw-mob-device-qa-matrix-cover": render_device_qa,
        "sw-mob-exif-gps-strip-check": render_exif,
        "sw-mob-fastlane-lane-hygiene": render_fastlane,
        "sw-mob-firebase-config-parity": render_firebase,
        "sw-mob-flutter-arb-l10n-audit": render_arb,
    }

    _DEV_A = "aa" * 32

    _DEV_B = "bb" * 32

    _HELD_C = "cc" * 32

    _HELD_D = "dd" * 32
    return RENDER_FNS


def _init_b1():
    def render_dyn(tid, d, u):
        size = u.int_in(d.get("font_size"), 1, 300)
        if size is None: return u.inv(tid, "bad_size")
        sc = d.get("scaling")
        if type(sc) is not str or sc not in ("UIFontMetrics", "ScaledMetric", "none"):
            return u.inv(tid, "bad_scaling")
        lines = u.int_in(d.get("number_of_lines"), 0, 200)
        if lines is None: return u.inv(tid, "bad_lines")
        fh = d.get("fixed_height")
        if fh == "true": fixed = True
        elif fh == "false": fixed = False
        else: return u.inv(tid, "bad_height")
        scaled, rigid = sc != "none", lines == 1 or fixed
        if not scaled and rigid: verdict = "fail"
        elif not scaled: verdict = "warn"
        elif rigid: verdict = "rigid"
        else: verdict = "ok"
        return {"task_id": tid, "status": "valid", "size": size, "verdict": verdict,
                "scaled": scaled, "rigid": rigid}

    def render_export(tid, d, u):
        usage = d.get("usage")
        if type(usage) is not str or usage not in ("none", "https_tls", "cryptokit", "openssl"):
            return u.inv(tid, "bad_crypto")
        rf = d.get("flag")
        if rf == "true": flag = True
        elif rf == "false": flag = False
        else: return u.inv(tid, "bad_flag")
        rd = d.get("docs")
        if rd == "true": docs = True
        elif rd == "false": docs = False
        else: return u.inv(tid, "bad_docs")
        need = usage == "cryptokit" or usage == "openssl"
        if flag != need: verdict = "flag_bad"
        elif need and not docs: verdict = "doc_bad"
        else: verdict = "ok"
        return {"task_id": tid, "status": "valid", "verdict": verdict,
                "compliant": verdict == "ok", "needs_flag": need, "needs_docs": need}

    def render_keychain(tid, d, u):
        attr = d.get("accessibility")
        attrs = ("kSecAttrAccessibleAlways", "kSecAttrAccessibleAfterFirstUnlock",
                 "kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly",
                 "kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly",
                 "kSecAttrAccessibleWhenUnlocked")
        if type(attr) is not str or attr not in attrs: return u.inv(tid, "bad_attr")
        sv = d.get("is_sensitive")
        if sv == "true": sensitive = True
        elif sv == "false": sensitive = False
        else: return u.inv(tid, "bad_sens")
        gv = d.get("passcode_guard")
        if gv == "true": guard = True
        elif gv == "false": guard = False
        else: return u.inv(tid, "bad_guard")
        if attr == "kSecAttrAccessibleAlways": verdict = "deprecated"
        elif sensitive:
            strong = attr in ("kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly",
                              "kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly")
            verdict = "ok" if (strong or guard) else "weak"
        else: verdict = "ok"
        return {"task_id": tid, "status": "valid", "verdict": verdict,
                "compliant": verdict == "ok"}

    def render_live(tid, d, u):
        import json
        kind = d.get("push_type")
        if type(kind) is not str or kind != "update": return u.inv(tid, "bad_type")
        stale = u.int_in(d.get("stale_after"), 0, 1000000)
        if stale is None: return u.inv(tid, "bad_stale")
        raw = d.get("content_json")
        if type(raw) is not str: return u.inv(tid, "bad_json")
        try:
            nbytes = len(raw.encode("utf-8"))
            obj = json.loads(raw)
        except Exception:
            return u.inv(tid, "bad_json")
        if type(obj) is not dict: return u.inv(tid, "bad_json")
        ok, code = True, "ok"
        if nbytes > 4096: ok, code = False, "too_large"
        else:
            ts, ev = obj.get("timestamp"), obj.get("event")
            if type(ts) is not int or type(ev) is not int or ts < 0 or ev < 0:
                ok, code = False, "bad_fields"
            elif stale < 1 or stale > 3600:
                ok, code = False, "bad_stale"
        return {"task_id": tid, "status": "valid", "ok": ok, "code": code, "bytes": nbytes}

    def render_prov(tid, d, u):
        exp = u.parse_date(d.get("exp"))
        if exp is None: return u.inv(tid, "bad_date")
        rel = u.parse_date(d.get("rel"))
        if rel is None: return u.inv(tid, "bad_date")
        team = u.str_id(d.get("team"), cap=20)
        if team is None: return u.inv(tid, "bad_team")
        eteam = u.str_id(d.get("eteam"), cap=20)
        if eteam is None: return u.inv(tid, "bad_team")
        ptype = d.get("ptype")
        if type(ptype) is not str or ptype not in ("distribution", "ad_hoc", "development"):
            return u.inv(tid, "bad_type")
        ents, req = d.get("ents"), d.get("req")
        if type(ents) is not list or type(req) is not list or len(ents) > 64 or len(req) > 64:
            return u.inv(tid, "bad_ent")
        have = set()
        for x in ents:
            if type(x) is not str or u.str_id(x, cap=40) is None: return u.inv(tid, "bad_ent")
            have.add(x)
        want = set()
        for x in req:
            if type(x) is not str or u.str_id(x, cap=40) is None: return u.inv(tid, "bad_ent")
            want.add(x)
        days = (exp - rel).days
        if days <= 30: verdict = "exp_short"
        elif team != eteam: verdict = "team_bad"
        elif ptype != "distribution": verdict = "type_bad"
        elif not want.issubset(have): verdict = "ent_bad"
        else: verdict = "ok"
        return {"task_id": tid, "status": "valid", "verdict": verdict, "days": days,
                "ok": verdict == "ok"}

    RENDER_FNS = {
        "sw-mob-ios-dynamic-type-audit": render_dyn,
        "sw-mob-ios-export-compliance-check": render_export,
        "sw-mob-ios-keychain-access-audit": render_keychain,
        "sw-mob-ios-live-activity-push-qa": render_live,
        "sw-mob-ios-provisioning-expiry": render_prov,
    }
    return RENDER_FNS


def _init_b2():
    import datetime

    def fn_render_ios_widget_appgroup_parity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("bundle", "main", "widget", "share", "kc_main", "kc_widget", "kc_share")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)

        def sid(x, cap=120):
            if not isinstance(x, str) or not (1 <= len(x) <= cap):
                return False
            return all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._-" for c in x)

        b = d["bundle"]
        if not sid(b, 80):
            return u.inv(tid, "invalid_input")
        want = "group." + b
        gseen = None
        for k in ("main", "widget", "share"):
            v = d[k]
            if not isinstance(v, list) or not (1 <= len(v) <= 16):
                return u.inv(tid, "invalid_input")
            for x in v:
                if not sid(x) or x != want:
                    return u.inv(tid, "invalid_input")
            s = set(v)
            if len(s) != len(v):
                return u.inv(tid, "invalid_input")
            if gseen is None:
                gseen = s
            elif s != gseen:
                return u.inv(tid, "invalid_input")
        kseen = None
        for k in ("kc_main", "kc_widget", "kc_share"):
            v = d[k]
            if not isinstance(v, list) or not (1 <= len(v) <= 16):
                return u.inv(tid, "invalid_input")
            for x in v:
                if not sid(x):
                    return u.inv(tid, "invalid_input")
            s = set(v)
            if len(s) != len(v):
                return u.inv(tid, "invalid_input")
            if kseen is None:
                kseen = s
            elif s != kseen:
                return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "app_groups": len(gseen), "keychain_groups": len(kseen)}

    def fn_render_kmp_expect_actual_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("common", "android", "ios")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)

        def parse(v):
            if not isinstance(v, list) or not (1 <= len(v) <= 64):
                return None
            out = {}
            for s in v:
                if not isinstance(s, str) or not (5 <= len(s) <= 120):
                    return None
                p = s.split("|")
                if len(p) != 3:
                    return None
                n, vis, mod = p
                if not (1 <= len(n) <= 64):
                    return None
                if not (("a" <= n[0] <= "z") or ("A" <= n[0] <= "Z") or n[0] == "_"):
                    return None
                for c in n:
                    if not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c == "_"):
                        return None
                if vis not in ("public", "private", "internal", "protected"):
                    return None
                if mod not in ("suspend", "none"):
                    return None
                if n in out:
                    return None
                out[n] = (vis, mod)
            return out

        c = parse(d["common"])
        a = parse(d["android"])
        i = parse(d["ios"])
        if c is None or a is None or i is None or c != a or c != i:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "declarations": len(c), "platforms": 2}

    def fn_render_l10n_text_expansion_risk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("source", "de", "fi", "ru", "max_chars", "char_px", "max_px")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)

        def text(x):
            if not isinstance(x, str) or not (1 <= len(x) <= 300):
                return False
            return all(ord(c) >= 32 and ord(c) != 127 for c in x)

        for k in ("source", "de", "fi", "ru"):
            if not text(d[k]):
                return u.inv(tid, "invalid_input")
        max_chars = u.int_in(d["max_chars"], 1, 500)
        char_px = u.int_in(d["char_px"], 1, 100)
        max_px = u.int_in(d["max_px"], 1, 10000)
        if max_chars is None or char_px is None or max_px is None:
            return u.inv(tid, "invalid_input")
        best = 0
        for k in ("de", "fi", "ru"):
            n = len(d[k])
            if n > max_chars or n * char_px > max_px:
                return u.inv(tid, "invalid_input")
            if n > best:
                best = n
        src_len = len(d["source"])
        worst = 0
        for k in ("de", "fi", "ru"):
            ratio = u.div_he(len(d[k]) * 1000, src_len)
            if ratio > worst:
                worst = ratio
        return {"task_id": tid, "status": "valid", "max_len": best, "worst_permille": worst}

    def fn_render_local_db_migration_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("target", "supported", "edges", "destructive")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        target = u.int_in(d["target"], 2, 100)
        if target is None:
            return u.inv(tid, "invalid_input")
        sup = d["supported"]
        if not isinstance(sup, list) or not (1 <= len(sup) <= 32):
            return u.inv(tid, "invalid_input")
        sset = set()
        for x in sup:
            n = u.int_in(x, 1, target - 1)
            if n is None or n in sset:
                return u.inv(tid, "invalid_input")
            sset.add(n)
        ed = d["edges"]
        if not isinstance(ed, list) or len(ed) != target - 1:
            return u.inv(tid, "invalid_input")
        eset = set()
        for e in ed:
            if not isinstance(e, str):
                return u.inv(tid, "invalid_input")
            parts = e.split(">")
            if len(parts) != 2:
                return u.inv(tid, "invalid_input")
            p0, p1 = parts
            if not (p0.isascii() and p0.isdigit() and p1.isascii() and p1.isdigit()):
                return u.inv(tid, "invalid_input")
            if len(p0) > 3 or len(p1) > 3:
                return u.inv(tid, "invalid_input")
            a = int(p0)
            b = int(p1)
            if a < 1 or b > target or b != a + 1:
                return u.inv(tid, "invalid_input")
            if (a, b) in eset:
                return u.inv(tid, "invalid_input")
            eset.add((a, b))
        if len(eset) != target - 1:
            return u.inv(tid, "invalid_input")
        if d["destructive"] is not False:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "target": target, "edges": len(eset), "supported": len(sset)}

    def fn_render_location_battery_tier_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        req = ("features", "perm", "accuracy")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        feats = d["features"]
        if not isinstance(feats, list) or not (1 <= len(feats) <= 3):
            return u.inv(tid, "invalid_input")
        allowed = ("store_finder", "geofence", "live_workout")
        seen = set()
        for f in feats:
            if not isinstance(f, str) or f not in allowed or f in seen:
                return u.inv(tid, "invalid_input")
            seen.add(f)
        need_perm = "always" if "geofence" in seen else "when_in_use"
        need_acc = "precise" if "live_workout" in seen else "coarse"
        if not isinstance(d["perm"], str) or d["perm"] != need_perm:
            return u.inv(tid, "invalid_input")
        if not isinstance(d["accuracy"], str) or d["accuracy"] != need_acc:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "perm": need_perm, "accuracy": need_acc, "features": len(seen)}

    RENDER_FNS = {
        "sw-mob-ios-widget-appgroup-parity": fn_render_ios_widget_appgroup_parity,
        "sw-mob-kmp-expect-actual-audit": fn_render_kmp_expect_actual_audit,
        "sw-mob-l10n-text-expansion-risk": fn_render_l10n_text_expansion_risk,
        "sw-mob-local-db-migration-matrix": fn_render_local_db_migration_matrix,
        "sw-mob-location-battery-tier-map": fn_render_location_battery_tier_map,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_ci(tid, d, u):
        req = ("ci", "pin")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        maps = []
        for k in req:
            s = u.str_id(d[k], 120)
            if s is None:
                return u.inv(tid, "bad_" + k)
            m = {}
            for item in s.split(";"):
                if item.count("=") != 1:
                    return u.inv(tid, "bad_" + k)
                name, val = item.split("=", 1)
                if u.str_id(name, 20) is None or u.str_id(val, 20) is None:
                    return u.inv(tid, "bad_" + k)
                if name in m:
                    return u.inv(tid, "bad_" + k)
                m[name] = val
            if set(m.keys()) != {"xcode", "jdk", "ndk", "ruby", "node"}:
                return u.inv(tid, "bad_" + k)
            maps.append(m)
        if maps[0] != maps[1]:
            return u.inv(tid, "toolchain_drift")
        return {"task_id": tid, "status": "valid", "matched": True}

    def fn_render_dark(tid, d, u):
        req = ("ios_l", "ios_d", "and_l", "and_d", "post", "expect", "ios_r", "and_r")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        v = {}
        for k in req:
            s = u.str_id(d[k], 80)
            if s is None:
                return u.inv(tid, "bad_" + k)
            v[k] = s
        if v["ios_l"] != v["and_l"] or v["ios_d"] != v["and_d"]:
            return u.inv(tid, "color_mismatch")
        if v["post"] != v["expect"] or v["ios_r"] != v["and_r"]:
            return u.inv(tid, "theme_mismatch")
        return {"task_id": tid, "status": "valid", "parity": True}

    def fn_render_ndk(tid, d, u):
        req = ("abis", "req_abis", "ban_abis", "ios", "ios_req", "align_kb")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        lists = {}
        for k in req[:5]:
            s = u.str_id(d[k], 300)
            if s is None:
                return u.inv(tid, "bad_" + k)
            arr = []
            for tok in s.split(","):
                if u.str_id(tok, 40) is None:
                    return u.inv(tid, "bad_" + k)
                arr.append(tok)
            lists[k] = arr
        align = u.int_in(d["align_kb"], 1, 1048576)
        if align is None:
            return u.inv(tid, "bad_align_kb")
        abis = set(lists["abis"])
        req_abis = set(lists["req_abis"])
        ban_abis = set(lists["ban_abis"])
        slices = set(lists["ios"])
        req_slices = set(lists["ios_req"])
        if not req_abis.issubset(abis):
            return u.inv(tid, "missing_abi")
        if ban_abis & abis:
            return u.inv(tid, "forbidden_abi")
        if not req_slices.issubset(slices):
            return u.inv(tid, "missing_slice")
        if align < 16:
            return u.inv(tid, "misaligned")
        return {"task_id": tid, "status": "valid", "aligned_kb": align}

    def fn_render_sync(tid, d, u):
        req = ("op", "sprev", "snext", "status", "strategy", "base_ms", "cap_ms", "max_retry")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        op = u.str_id(d["op"], 80)
        if op is None:
            return u.inv(tid, "bad_op")
        parts = op.split("-")
        if len(parts) != 5 or [len(p) for p in parts] != [8, 4, 4, 4, 12]:
            return u.inv(tid, "bad_op")
        for p in parts:
            for ch in p:
                if ch not in "0123456789abcdefABCDEF":
                    return u.inv(tid, "bad_op")
        if parts[2][0].lower() != "7" or parts[3][0].lower() not in "89ab":
            return u.inv(tid, "bad_uuid_v7")
        sprev = u.int_in(d["sprev"], 0, 10 ** 12)
        snext = u.int_in(d["snext"], 0, 10 ** 12)
        status = u.int_in(d["status"], 100, 599)
        base = u.int_in(d["base_ms"], 1, 60000)
        cap = u.int_in(d["cap_ms"], 1, 60000)
        retry = u.int_in(d["max_retry"], 1, 20)
        strategy = u.str_id(d["strategy"], 40)
        for name, val in (("sprev", sprev), ("snext", snext), ("status", status),
                          ("strategy", strategy), ("base_ms", base),
                          ("cap_ms", cap), ("max_retry", retry)):
            if val is None:
                return u.inv(tid, "bad_" + name)
        if snext <= sprev:
            return u.inv(tid, "non_monotonic")
        if status != 409:
            return u.inv(tid, "bad_status")
        if strategy not in {"merge_fields", "server_wins", "client_wins"}:
            return u.inv(tid, "bad_strategy")
        if cap < base:
            return u.inv(tid, "bad_backoff_cap")
        return {"task_id": tid, "status": "valid", "backoff_cap_ms": cap}

    def fn_render_ota(tid, d, u):
        req = ("bin", "fw", "assets", "fonts", "locales", "budget", "limit")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        v = {}
        for k in req:
            n = u.int_in(d[k], 0, 10 ** 15)
            if n is None:
                return u.inv(tid, "bad_" + k)
            v[k] = n
        total = v["bin"] + v["fw"] + v["assets"] + v["fonts"] + v["locales"]
        if total > v["budget"]:
            return u.inv(tid, "over_budget")
        if total > v["limit"]:
            return u.inv(tid, "over_cellular")
        return {"task_id": tid, "status": "valid", "total_bytes": total}

    RENDER_FNS = {
        "sw-mob-mobile-ci-image-pin-sync": fn_render_ci,
        "sw-mob-mobile-dark-splash-audit": fn_render_dark,
        "sw-mob-mobile-ndk-abi-strip-check": fn_render_ndk,
        "sw-mob-offline-sync-queue-spec": fn_render_sync,
        "sw-mob-ota-binary-size-budget": fn_render_ota,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
