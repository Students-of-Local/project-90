#!/usr/bin/env python3
"""Independent clean-room verifier for n94-cloud-sec-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Distrobox assemble distrobox.ini to image, mount & export lint": "sec-linux-distrobox-ini-lint",
    "Desktop WireGuard client .conf to DNS leak & MTU 1420 audit": "sec-linux-wireguard-desktop",
    "~/.config/mimeapps.list to broken .desktop handler audit": "sec-linux-xdg-mimeapps-lint",
    "/etc/X11/xorg.conf.d/*.conf to InputClass & Option type lint": "sec-linux-xorg-libinput-conf",
    "macOS Wi-Fi diagnostics dump to RSSI/SNR/MCS & DFS health card": "sec-macos-airport-wifi-parse",
    "Ghostty / Alacritty terminal config to font, color & bind lint": "sec-macos-alacritty-ghostty",
    "macOS socketfilterfw dump to firewall, stealth & allow audit": "sec-macos-alf-firewall-audit",
    "tmutil listlocalsnapshots + diskutil apfs list to thin plan": "sec-macos-apfs-snapshot-plan",
    "brew info --json=v2 dump to deprecated, disabled & unsigned audit": "sec-macos-brew-cask-quarantine",
    "brew services list JSON to crashed daemon & root-plist audit": "sec-macos-brew-services-audit",
    "macOS .ips JSON crash log to exception & crashed-thread card": "sec-macos-crashreport-parse",
    "macOS diskutil apfs list dump to FileVault & container audit": "sec-macos-diskutil-raid-check",
    "macOS scutil --dns dump to split-DNS & VPN leak audit": "sec-macos-dns-scutil-audit",
    "Archive/repo file listing to .DS_Store & AppleDouble purge plan": "sec-macos-finder-dsstore-clean",
    "brew doctor & config output to Rosetta arch & symlink audit": "sec-macos-homebrew-prefix-diag",
    "karabiner.json complex_modifications to keycode & conflict lint": "sec-macos-karabiner-json-lint",
    "macOS sfltool dumpbtm output to unrecognized login-item report": "sec-macos-login-items-audit",
    "Apple .mobileconfig XML profile to UUID & PayloadType audit": "sec-macos-mdm-mobileconfig",
    "macOS /etc/newsyslog.conf to mode, size KB & interval lint": "sec-macos-newsyslog-conf-lint",
    "macOS /etc/pf.conf & anchors to rule order & lockout lint": "sec-macos-pf-anchor-lint",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "sec-linux-distrobox-ini-lint": ('section', 'image', 'exports'),
    "sec-linux-wireguard-desktop": ('allowed_ips', 'dns', 'mtu'),
    "sec-linux-xdg-mimeapps-lint": ('handlers', 'installed'),
    "sec-linux-xorg-libinput-conf": ('driver', 'touchpad', 'tap_opt'),
    "sec-macos-airport-wifi-parse": ('rssi', 'noise', 'mcs', 'dfs_ch'),
    "sec-macos-alacritty-ghostty": ('font_sz', 'hex_color', 'binds'),
    "sec-macos-alf-firewall-audit": ('fw_on', 'stealth_on', 'allow_all'),
    "sec-macos-apfs-snapshot-plan": ('snaps', 'free_gb'),
    "sec-macos-brew-cask-quarantine": ('pkg', 'deprecated', 'has_sha'),
    "sec-macos-brew-services-audit": ('svc', 'state', 'plist_owner'),
    "sec-macos-crashreport-parse": ('proc', 'exc_type', 'fault_idx'),
    "sec-macos-diskutil-raid-check": ('vol', 'fv_on', 'free_pct'),
    "sec-macos-dns-scutil-audit": ('scoped_doms', 'default_ns'),
    "sec-macos-finder-dsstore-clean": ('files_n', 'junk_bytes'),
    "sec-macos-homebrew-prefix-diag": ('prefix', 'arch', 'broken_links'),
    "sec-macos-karabiner-json-lint": ('key_codes', 'chords'),
    "sec-macos-login-items-audit": ('items', 'team_id'),
    "sec-macos-mdm-mobileconfig": ('uuids', 'payload_type'),
    "sec-macos-newsyslog-conf-lint": ('mode', 'count', 'size_kb', 'flags'),
    "sec-macos-pf-anchor-lint": ('sections', 'ssh_ok', 'lo_ok'),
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
    if wf == "sec-linux-distrobox-ini-lint":
        sec, img, exp = f["section"], f["image"], f["exports"]
        if not (_str_ok(sec) and _str_ok(img) and _str_ok(exp)):
            return _fail_rec(wf)
        bins = _tok_pipe(exp)
        if bins is None:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "section": sec.strip(), "pinned": ":" in img and not img.strip().endswith(":latest"), "export_n": len(bins)}
    if wf == "sec-linux-wireguard-desktop":
        ips, dns, mtu = f["allowed_ips"], f["dns"], f["mtu"]
        if not _str_ok(ips) or not _str_ok(dns) or type(mtu) is not int or mtu <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "mtu_ok": mtu <= 1420, "dns_leak": ("0.0.0.0/0" not in ips) and bool(dns.strip())}
    if wf == "sec-linux-xdg-mimeapps-lint":
        hs, ins = _tok_pipe(f["handlers"]), _tok_pipe(f["installed"])
        if not hs or ins is None:
            return _fail_rec(wf)
        dead_n = len(set(hs) - set(ins))
        return {"task_id": wf, "status": "valid", "dead_n": dead_n, "mime_ok": dead_n == 0}
    if wf == "sec-linux-xorg-libinput-conf":
        drv, tp, tap = f["driver"], f["touchpad"], f["tap_opt"]
        if drv not in ("libinput", "evdev", "synaptics") or type(tp) is not bool or type(tap) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "driver": drv, "touchpad_tap": tp and tap}
    if wf == "sec-macos-airport-wifi-parse":
        r, n, m, d = f["rssi"], f["noise"], f["mcs"], f["dfs_ch"]
        if any(type(v) is not int for v in (r, n, m)) or type(d) is not bool or m < 0:
            return _fail_rec(wf)
        s = r - n
        return {"task_id": wf, "status": "valid", "snr_db": s, "healthy": r >= -70 and s >= 20, "dfs_ch": d}
    if wf == "sec-macos-alacritty-ghostty":
        sz, col, bnd = f["font_sz"], f["hex_color"], _tok_pipe(f["binds"])
        if type(sz) is not int or not (6 <= sz <= 72) or not _str_ok(col) or not bnd:
            return _fail_rec(wf)
        c0 = col.strip()
        hok = len(c0) == 7 and c0.startswith("#") and all(ch in "0123456789abcdefABCDEF" for ch in c0[1:])
        return {"task_id": wf, "status": "valid", "hex_ok": hok, "dup_binds": len(bnd) - len(set(bnd))}
    if wf == "sec-macos-alf-firewall-audit":
        fw, st, aa = f["fw_on"], f["stealth_on"], f["allow_all"]
        if any(type(v) is not bool for v in (fw, st, aa)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "alf_ok": fw and st and (not aa)}
    if wf == "sec-macos-apfs-snapshot-plan":
        sn, gb = _tok_pipe(f["snaps"]), f["free_gb"]
        if not sn or type(gb) is not int or gb < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "snap_n": len(sn), "thin_n": len(sn) if gb < 20 else max(0, len(sn) - 2)}
    if wf == "sec-macos-brew-cask-quarantine":
        pk, dep, sha = f["pkg"], f["deprecated"], f["has_sha"]
        if not _str_ok(pk) or type(dep) is not bool or type(sha) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pkg": pk.strip(), "quarantine": dep or (not sha)}
    if wf == "sec-macos-brew-services-audit":
        sv, st, ow = f["svc"], f["state"], f["plist_owner"]
        if not _str_ok(sv) or st not in ("started", "stopped", "error") or ow not in ("user", "root"):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "svc": sv.strip(), "flagged": st != "started" or ow == "root"}
    if wf == "sec-macos-crashreport-parse":
        pr, ex, fi = f["proc"], f["exc_type"], f["fault_idx"]
        if not _str_ok(pr) or not _str_ok(ex) or type(fi) is not int or fi < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "proc": pr.strip(), "exc_type": ex.strip(), "fault_idx": fi}
    if wf == "sec-macos-diskutil-raid-check":
        vl, fv, fp = f["vol"], f["fv_on"], f["free_pct"]
        if not _str_ok(vl) or type(fv) is not bool or type(fp) is not int or not (0 <= fp <= 100):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "vol": vl.strip(), "fv_ok": fv, "low_space": fp < 15}
    if wf == "sec-macos-dns-scutil-audit":
        sd, ns = _tok_pipe(f["scoped_doms"]), f["default_ns"]
        if not sd or not _str_ok(ns):
            return _fail_rec(wf)
        ns0 = ns.strip()
        return {"task_id": wf, "status": "valid", "scoped_n": len(sd), "vpn_leak": ns0.startswith("192.168.") or ns0 == "8.8.8.8"}
    if wf == "sec-macos-finder-dsstore-clean":
        fn, jb = f["files_n"], f["junk_bytes"]
        if type(fn) is not int or type(jb) is not int or fn < 0 or jb < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "purge_n": fn, "purge_kb": jb // 1024}
    if wf == "sec-macos-homebrew-prefix-diag":
        pf, ar, bl = f["prefix"], f["arch"], f["broken_links"]
        if not _str_ok(pf) or ar not in ("arm64", "x86_64") or type(bl) is not int or bl < 0:
            return _fail_rec(wf)
        mm = (ar == "arm64" and "/usr/local" in pf) or (ar == "x86_64" and "/opt/homebrew" in pf)
        return {"task_id": wf, "status": "valid", "rosetta_mismatch": mm, "broken_links": bl}
    if wf == "sec-macos-karabiner-json-lint":
        kc, ch = _tok_pipe(f["key_codes"]), _tok_pipe(f["chords"])
        if not kc or not ch:
            return _fail_rec(wf)
        ok = all(x.replace("_", "").isalnum() for x in kc)
        return {"task_id": wf, "status": "valid", "keys_ok": ok, "chord_dups": len(ch) - len(set(ch))}
    if wf == "sec-macos-login-items-audit":
        it, tid = _tok_pipe(f["items"]), f["team_id"]
        if not it or not _str_ok(tid):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "item_n": len(it), "signed": tid.strip() != "unsigned"}
    if wf == "sec-macos-mdm-mobileconfig":
        us, pt = _tok_pipe(f["uuids"]), f["payload_type"]
        if not us or not _str_ok(pt):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "uuid_dups": len(us) - len(set(us)), "payload_type": pt.strip()}
    if wf == "sec-macos-newsyslog-conf-lint":
        md, ct, sz, fl = f["mode"], f["count"], f["size_kb"], f["flags"]
        if not _str_ok(md) or type(ct) is not int or type(sz) is not int or ct <= 0 or sz < 0 or not _str_ok(fl):
            return _fail_rec(wf)
        m0 = md.strip()
        ook = len(m0) == 3 and all(ch in "01234567" for ch in m0)
        return {"task_id": wf, "status": "valid", "mode_ok": ook, "compress": "J" in fl or "Z" in fl}
    if wf == "sec-macos-pf-anchor-lint":
        secs, sh, lo = _tok_pipe(f["sections"]), f["ssh_ok"], f["lo_ok"]
        if not secs or type(sh) is not bool or type(lo) is not bool:
            return _fail_rec(wf)
        rank = {"options": 0, "scrub": 1, "nat": 2, "rdr": 3, "filter": 4}
        seq = [rank.get(x, -1) for x in secs]
        return {"task_id": wf, "status": "valid", "order_ok": all(i >= 0 for i in seq) and seq == sorted(seq), "lockout_risk": not (sh and lo)}
    return _fail_rec(wf)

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
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if k in bullets:
                return None, {}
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
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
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
