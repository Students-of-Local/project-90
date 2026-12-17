#!/usr/bin/env python3
"""Clean-room independent verifier for sw-mob-device-qa-matrix-cover."""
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

    def check_device_qa(tid, d, u):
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

    def check_exif(tid, d, u):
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

    def check_fastlane(tid, d, u):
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

    def check_firebase(tid, d, u):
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

    def check_arb(tid, d, u):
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
            tnames[k] = _c_icu(tmpl[k])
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
                if _c_icu(ld[k]) != tnames[k]:
                    errors.append({"locale": loc, "code": "icu_diff", "key": k})
        errors.sort(key=lambda e: (e["locale"], e["key"], e["code"]))
        return {"task_id": tid, "status": "valid", "errors": errors,
                "error_count": len(errors), "ok": len(errors) == 0,
                "keys_checked": len(tkeys), "locales_checked": len(locs)}

    CHECK_FNS = {
        "sw-mob-device-qa-matrix-cover": check_device_qa,
        "sw-mob-exif-gps-strip-check": check_exif,
        "sw-mob-fastlane-lane-hygiene": check_fastlane,
        "sw-mob-firebase-config-parity": check_firebase,
        "sw-mob-flutter-arb-l10n-audit": check_arb,
    }

    _DEV_A = "aa" * 32

    _DEV_B = "bb" * 32

    _HELD_C = "cc" * 32

    _HELD_D = "dd" * 32
    return CHECK_FNS


def _init_b1():
    def check_dyn(tid, d, u):
        size = u.int_in(d.get("font_size"), 1, 300)
        if size is None: return u.inv(tid, "bad_size")
        sc = d.get("scaling")
        if type(sc) is not str or (sc != "UIFontMetrics" and sc != "ScaledMetric" and sc != "none"):
            return u.inv(tid, "bad_scaling")
        n = u.int_in(d.get("number_of_lines"), 0, 200)
        if n is None: return u.inv(tid, "bad_lines")
        fh = d.get("fixed_height")
        if type(fh) is not str or (fh != "true" and fh != "false"):
            return u.inv(tid, "bad_height")
        scaled = sc != "none"
        rigid = bool(n == 1 or fh == "true")
        if not scaled: verdict = "fail" if rigid else "warn"
        elif rigid: verdict = "rigid"
        else: verdict = "ok"
        return {"task_id": tid, "status": "valid", "size": size, "verdict": verdict,
                "scaled": scaled, "rigid": rigid}

    def check_export(tid, d, u):
        usage = d.get("usage")
        if type(usage) is not str or usage not in ("none", "https_tls", "cryptokit", "openssl"):
            return u.inv(tid, "bad_crypto")
        pf = d.get("flag")
        if type(pf) is not str or pf not in ("true", "false"): return u.inv(tid, "bad_flag")
        pd = d.get("docs")
        if type(pd) is not str or pd not in ("true", "false"): return u.inv(tid, "bad_docs")
        flag, docs = pf == "true", pd == "true"
        custom = usage in ("cryptokit", "openssl")
        if flag != custom: verdict = "flag_bad"
        elif custom and not docs: verdict = "doc_bad"
        else: verdict = "ok"
        return {"task_id": tid, "status": "valid", "verdict": verdict,
                "compliant": verdict == "ok", "needs_flag": custom, "needs_docs": custom}

    def check_keychain(tid, d, u):
        attr = d.get("accessibility")
        allowed = {
            "kSecAttrAccessibleAlways", "kSecAttrAccessibleAfterFirstUnlock",
            "kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly",
            "kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly",
            "kSecAttrAccessibleWhenUnlocked",
        }
        if type(attr) is not str or attr not in allowed: return u.inv(tid, "bad_attr")
        sv = d.get("is_sensitive")
        if type(sv) is not str or sv not in ("true", "false"): return u.inv(tid, "bad_sens")
        gv = d.get("passcode_guard")
        if type(gv) is not str or gv not in ("true", "false"): return u.inv(tid, "bad_guard")
        sensitive, guard = sv == "true", gv == "true"
        if attr == "kSecAttrAccessibleAlways": verdict = "deprecated"
        elif sensitive:
            strong = attr in ("kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly",
                              "kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly")
            verdict = "ok" if (strong or guard) else "weak"
        else: verdict = "ok"
        return {"task_id": tid, "status": "valid", "verdict": verdict,
                "compliant": verdict == "ok"}

    def check_live(tid, d, u):
        import json
        kind = d.get("push_type")
        if type(kind) is not str or kind != "update": return u.inv(tid, "bad_type")
        stale = u.int_in(d.get("stale_after"), 0, 1000000)
        if stale is None: return u.inv(tid, "bad_stale")
        raw = d.get("content_json")
        if type(raw) is not str: return u.inv(tid, "bad_json")
        try:
            nbytes = len(raw.encode("utf-8"))
        except Exception:
            return u.inv(tid, "bad_json")
        try:
            obj = json.loads(raw)
        except Exception:
            return u.inv(tid, "bad_json")
        if type(obj) is not dict: return u.inv(tid, "bad_json")
        if nbytes > 4096: ok, code = False, "too_large"
        else:
            ts, ev = obj.get("timestamp"), obj.get("event")
            if type(ts) is not int or type(ev) is not int or ts < 0 or ev < 0:
                ok, code = False, "bad_fields"
            elif stale < 1 or stale > 3600:
                ok, code = False, "bad_stale"
            else:
                ok, code = True, "ok"
        return {"task_id": tid, "status": "valid", "ok": ok, "code": code, "bytes": nbytes}

    def check_prov(tid, d, u):
        exp = u.parse_date(d.get("exp"))
        rel = u.parse_date(d.get("rel"))
        if exp is None or rel is None: return u.inv(tid, "bad_date")
        team = u.str_id(d.get("team"), cap=20)
        eteam = u.str_id(d.get("eteam"), cap=20)
        if team is None or eteam is None: return u.inv(tid, "bad_team")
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
        elif not want <= have: verdict = "ent_bad"
        else: verdict = "ok"
        return {"task_id": tid, "status": "valid", "verdict": verdict, "days": days,
                "ok": verdict == "ok"}

    CHECK_FNS = {
        "sw-mob-ios-dynamic-type-audit": check_dyn,
        "sw-mob-ios-export-compliance-check": check_export,
        "sw-mob-ios-keychain-access-audit": check_keychain,
        "sw-mob-ios-live-activity-push-qa": check_live,
        "sw-mob-ios-provisioning-expiry": check_prov,
    }
    return CHECK_FNS


def _init_b2():
    import datetime

    def fn_check_ios_widget_appgroup_parity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        fields = ("bundle", "main", "widget", "share", "kc_main", "kc_widget", "kc_share")
        missing = []
        for f in fields:
            if f not in d:
                missing.append(f)
        if missing:
            return u.need(tid, missing)

        def valid_id(s, cap):
            if not isinstance(s, str) or len(s) < 1 or len(s) > cap:
                return False
            for c in s:
                if not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._-"):
                    return False
            return True

        bundle = d["bundle"]
        if not valid_id(bundle, 80):
            return u.inv(tid, "invalid_input")
        group_id = "group." + bundle
        group_ref = None
        for key in ("main", "widget", "share"):
            arr = d[key]
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 16:
                return u.inv(tid, "invalid_input")
            for item in arr:
                if not valid_id(item, 120) or item != group_id:
                    return u.inv(tid, "invalid_input")
            uniq = set(arr)
            if len(uniq) != len(arr):
                return u.inv(tid, "invalid_input")
            if group_ref is None:
                group_ref = uniq
            elif group_ref != uniq:
                return u.inv(tid, "invalid_input")
        kc_ref = None
        for key in ("kc_main", "kc_widget", "kc_share"):
            arr = d[key]
            if not isinstance(arr, list) or len(arr) < 1 or len(arr) > 16:
                return u.inv(tid, "invalid_input")
            for item in arr:
                if not valid_id(item, 120):
                    return u.inv(tid, "invalid_input")
            uniq = set(arr)
            if len(uniq) != len(arr):
                return u.inv(tid, "invalid_input")
            if kc_ref is None:
                kc_ref = uniq
            elif kc_ref != uniq:
                return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "app_groups": len(group_ref), "keychain_groups": len(kc_ref)}

    def fn_check_kmp_expect_actual_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        fields = ("common", "android", "ios")
        missing = [f for f in fields if f not in d]
        if missing:
            return u.need(tid, missing)

        def parse_list(items):
            if not isinstance(items, list) or len(items) < 1 or len(items) > 64:
                return None
            table = {}
            for raw in items:
                if not isinstance(raw, str) or len(raw) < 5 or len(raw) > 120:
                    return None
                pieces = raw.split("|")
                if len(pieces) != 3:
                    return None
                name, vis, mod = pieces
                if len(name) < 1 or len(name) > 64:
                    return None
                first = name[0]
                if not (("a" <= first <= "z") or ("A" <= first <= "Z") or first == "_"):
                    return None
                for ch in name:
                    if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == "_"):
                        return None
                if vis != "public" and vis != "private" and vis != "internal" and vis != "protected":
                    return None
                if mod != "suspend" and mod != "none":
                    return None
                if name in table:
                    return None
                table[name] = (vis, mod)
            return table

        common = parse_list(d["common"])
        android = parse_list(d["android"])
        ios = parse_list(d["ios"])
        if common is None or android is None or ios is None:
            return u.inv(tid, "invalid_input")
        if common != android or common != ios:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "declarations": len(common), "platforms": 2}

    def fn_check_l10n_text_expansion_risk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        keys = ("source", "de", "fi", "ru", "max_chars", "char_px", "max_px")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)

        def good_text(s):
            if not isinstance(s, str) or len(s) < 1 or len(s) > 300:
                return False
            for c in s:
                cp = ord(c)
                if cp < 32 or cp == 127:
                    return False
            return True

        for k in ("source", "de", "fi", "ru"):
            if not good_text(d[k]):
                return u.inv(tid, "invalid_input")
        mc = u.int_in(d["max_chars"], 1, 500)
        cp = u.int_in(d["char_px"], 1, 100)
        mp = u.int_in(d["max_px"], 1, 10000)
        if mc is None or cp is None or mp is None:
            return u.inv(tid, "invalid_input")
        lens = []
        for k in ("de", "fi", "ru"):
            n = len(d[k])
            if n > mc or n * cp > mp:
                return u.inv(tid, "invalid_input")
            lens.append(n)
        src = len(d["source"])
        ratios = []
        for n in lens:
            ratios.append(u.div_he(n * 1000, src))
        return {"task_id": tid, "status": "valid", "max_len": max(lens), "worst_permille": max(ratios)}

    def fn_check_local_db_migration_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        fields = ("target", "supported", "edges", "destructive")
        missing = [f for f in fields if f not in d]
        if missing:
            return u.need(tid, missing)
        target = u.int_in(d["target"], 2, 100)
        if target is None:
            return u.inv(tid, "invalid_input")
        supported = d["supported"]
        if not isinstance(supported, list) or len(supported) < 1 or len(supported) > 32:
            return u.inv(tid, "invalid_input")
        sset = set()
        for item in supported:
            val = u.int_in(item, 1, target - 1)
            if val is None or val in sset:
                return u.inv(tid, "invalid_input")
            sset.add(val)
        edges = d["edges"]
        if not isinstance(edges, list) or len(edges) != target - 1:
            return u.inv(tid, "invalid_input")
        seen = set()
        for edge in edges:
            if not isinstance(edge, str):
                return u.inv(tid, "invalid_input")
            chunks = edge.split(">")
            if len(chunks) != 2:
                return u.inv(tid, "invalid_input")
            left, right = chunks
            if not left.isascii() or not left.isdigit() or not right.isascii() or not right.isdigit():
                return u.inv(tid, "invalid_input")
            if len(left) > 3 or len(right) > 3:
                return u.inv(tid, "invalid_input")
            lo = int(left)
            hi = int(right)
            if lo < 1 or hi > target or hi != lo + 1:
                return u.inv(tid, "invalid_input")
            pair = (lo, hi)
            if pair in seen:
                return u.inv(tid, "invalid_input")
            seen.add(pair)
        if len(seen) != target - 1:
            return u.inv(tid, "invalid_input")
        if d["destructive"] is not False:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "target": target, "edges": len(seen), "supported": len(sset)}

    def fn_check_location_battery_tier_map(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        keys = ("features", "perm", "accuracy")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        feats = d["features"]
        if not isinstance(feats, list) or len(feats) < 1 or len(feats) > 3:
            return u.inv(tid, "invalid_input")
        seen = set()
        for item in feats:
            if not isinstance(item, str):
                return u.inv(tid, "invalid_input")
            if item != "store_finder" and item != "geofence" and item != "live_workout":
                return u.inv(tid, "invalid_input")
            if item in seen:
                return u.inv(tid, "invalid_input")
            seen.add(item)
        has_geo = "geofence" in seen
        has_work = "live_workout" in seen
        expected_perm = "always" if has_geo else "when_in_use"
        expected_acc = "precise" if has_work else "coarse"
        p = d["perm"]
        a = d["accuracy"]
        if not isinstance(p, str) or p != expected_perm:
            return u.inv(tid, "invalid_input")
        if not isinstance(a, str) or a != expected_acc:
            return u.inv(tid, "invalid_input")
        return {"task_id": tid, "status": "valid", "perm": expected_perm, "accuracy": expected_acc, "features": len(seen)}

    CHECK_FNS = {
        "sw-mob-ios-widget-appgroup-parity": fn_check_ios_widget_appgroup_parity,
        "sw-mob-kmp-expect-actual-audit": fn_check_kmp_expect_actual_audit,
        "sw-mob-l10n-text-expansion-risk": fn_check_l10n_text_expansion_risk,
        "sw-mob-local-db-migration-matrix": fn_check_local_db_migration_matrix,
        "sw-mob-location-battery-tier-map": fn_check_location_battery_tier_map,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_ci(tid, d, u):
        req = ("ci", "pin")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in req:
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        parsed = []
        for k in req:
            raw = u.str_id(d[k], 120)
            if raw is None:
                return u.inv(tid, "bad_" + k)
            cur = {}
            pieces = raw.split(";")
            for piece in pieces:
                eq = piece.find("=")
                if eq < 0 or eq != piece.rfind("="):
                    return u.inv(tid, "bad_" + k)
                name = piece[:eq]
                val = piece[eq + 1:]
                if u.str_id(name, 20) is None or u.str_id(val, 20) is None:
                    return u.inv(tid, "bad_" + k)
                if name in cur:
                    return u.inv(tid, "bad_" + k)
                cur[name] = val
            keys = set(cur.keys())
            if keys != {"xcode", "jdk", "ndk", "ruby", "node"}:
                return u.inv(tid, "bad_" + k)
            parsed.append(cur)
        if parsed[0] != parsed[1]:
            return u.inv(tid, "toolchain_drift")
        return {"task_id": tid, "status": "valid", "matched": True}

    def fn_check_dark(tid, d, u):
        req = ("ios_l", "ios_d", "and_l", "and_d", "post", "expect", "ios_r", "and_r")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in req if k not in d]
        if absent:
            return u.need(tid, absent)
        vals = {}
        for k in req:
            val = u.str_id(d[k], 80)
            if val is None:
                return u.inv(tid, "bad_" + k)
            vals[k] = val
        pairs_ok = (
            vals["ios_l"] == vals["and_l"]
            and vals["ios_d"] == vals["and_d"]
            and vals["post"] == vals["expect"]
            and vals["ios_r"] == vals["and_r"]
        )
        if not pairs_ok:
            if vals["ios_l"] != vals["and_l"] or vals["ios_d"] != vals["and_d"]:
                return u.inv(tid, "color_mismatch")
            return u.inv(tid, "theme_mismatch")
        return {"task_id": tid, "status": "valid", "parity": True}

    def fn_check_ndk(tid, d, u):
        req = ("abis", "req_abis", "ban_abis", "ios", "ios_req", "align_kb")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        parsed = {}
        for k in req[:5]:
            raw = u.str_id(d[k], 300)
            if raw is None:
                return u.inv(tid, "bad_" + k)
            items = []
            for part in raw.split(","):
                if u.str_id(part, 40) is None:
                    return u.inv(tid, "bad_" + k)
                items.append(part)
            parsed[k] = items
        align = u.int_in(d["align_kb"], 1, 1048576)
        if align is None:
            return u.inv(tid, "bad_align_kb")
        have = set(parsed["abis"])
        need = set(parsed["req_abis"])
        banned = set(parsed["ban_abis"])
        if not need.issubset(have):
            return u.inv(tid, "missing_abi")
        if have & banned:
            return u.inv(tid, "forbidden_abi")
        if not set(parsed["ios_req"]).issubset(set(parsed["ios"])):
            return u.inv(tid, "missing_slice")
        if align < 16:
            return u.inv(tid, "misaligned")
        return {"task_id": tid, "status": "valid", "aligned_kb": align}

    def fn_check_sync(tid, d, u):
        req = ("op", "sprev", "snext", "status", "strategy", "base_ms", "cap_ms", "max_retry")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        absent = [k for k in req if k not in d]
        if absent:
            return u.need(tid, absent)
        op = u.str_id(d["op"], 80)
        if op is None:
            return u.inv(tid, "bad_op")
        groups = op.split("-")
        if len(groups) != 5:
            return u.inv(tid, "bad_op")
        if [len(g) for g in groups] != [8, 4, 4, 4, 12]:
            return u.inv(tid, "bad_op")
        for g in groups:
            for ch in g:
                if ch not in "0123456789abcdefABCDEF":
                    return u.inv(tid, "bad_op")
        if groups[2][0].lower() != "7":
            return u.inv(tid, "bad_uuid_v7")
        if groups[3][0].lower() not in "89ab":
            return u.inv(tid, "bad_uuid_v7")
        sprev = u.int_in(d["sprev"], 0, 10 ** 12)
        snext = u.int_in(d["snext"], 0, 10 ** 12)
        status = u.int_in(d["status"], 100, 599)
        base = u.int_in(d["base_ms"], 1, 60000)
        cap = u.int_in(d["cap_ms"], 1, 60000)
        retry = u.int_in(d["max_retry"], 1, 20)
        strategy = u.str_id(d["strategy"], 40)
        if sprev is None:
            return u.inv(tid, "bad_sprev")
        if snext is None:
            return u.inv(tid, "bad_snext")
        if status is None:
            return u.inv(tid, "bad_status")
        if strategy is None:
            return u.inv(tid, "bad_strategy")
        if base is None:
            return u.inv(tid, "bad_base_ms")
        if cap is None:
            return u.inv(tid, "bad_cap_ms")
        if retry is None:
            return u.inv(tid, "bad_max_retry")
        if snext <= sprev:
            return u.inv(tid, "non_monotonic")
        if status != 409:
            return u.inv(tid, "bad_status")
        if strategy not in {"merge_fields", "server_wins", "client_wins"}:
            return u.inv(tid, "bad_strategy")
        if cap < base:
            return u.inv(tid, "bad_backoff_cap")
        return {"task_id": tid, "status": "valid", "backoff_cap_ms": cap}

    def fn_check_ota(tid, d, u):
        req = ("bin", "fw", "assets", "fonts", "locales", "budget", "limit")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        nums = {}
        for k in req:
            val = u.int_in(d[k], 0, 10 ** 15)
            if val is None:
                return u.inv(tid, "bad_" + k)
            nums[k] = val
        total = nums["locales"] + nums["fonts"] + nums["assets"] + nums["fw"] + nums["bin"]
        if total > nums["budget"]:
            return u.inv(tid, "over_budget")
        if total > nums["limit"]:
            return u.inv(tid, "over_cellular")
        return {"task_id": tid, "status": "valid", "total_bytes": total}

    CHECK_FNS = {
        "sw-mob-mobile-ci-image-pin-sync": fn_check_ci,
        "sw-mob-mobile-dark-splash-audit": fn_check_dark,
        "sw-mob-mobile-ndk-abi-strip-check": fn_check_ndk,
        "sw-mob-offline-sync-queue-spec": fn_check_sync,
        "sw-mob-ota-binary-size-budget": fn_check_ota,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "handler" in out and "input" in out:
            return ["FIX: renderer rejected envelope. Set handler to the exact top-level key in the user JSON and copy the user input object unchanged into input."]
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
