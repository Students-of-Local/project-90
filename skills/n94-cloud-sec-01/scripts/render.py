#!/usr/bin/env python3
"""Deterministic renderer for n94-cloud-sec-01 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_dbox(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sec, img, exp = f["section"], f["image"], f["exports"]
    if not _ok_text(sec) or not _ok_text(img) or not _ok_text(exp):
        return _inv(wf)
    pinned = ":" in img and not img.strip().endswith(":latest")
    bins = _plist(exp)
    if bins is None:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "section": sec.strip(), "pinned": pinned, "export_n": len(bins)}

def _r_wg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ips, dns, mtu = f["allowed_ips"], f["dns"], f["mtu"]
    if not _ok_text(ips) or not _ok_text(dns) or type(mtu) is not int or mtu <= 0:
        return _inv(wf)
    split = "0.0.0.0/0" not in ips
    return {"task_id": wf, "status": "valid", "mtu_ok": mtu <= 1420, "dns_leak": split and bool(dns.strip())}

def _r_mime(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, ins = _plist(f["handlers"]), _plist(f["installed"])
    if not hs or ins is None:
        return _inv(wf)
    dead = sorted(set(hs) - set(ins))
    return {"task_id": wf, "status": "valid", "dead_n": len(dead), "mime_ok": len(dead) == 0}

def _r_xorg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    drv, tp, tap = f["driver"], f["touchpad"], f["tap_opt"]
    if drv not in ("libinput", "evdev", "synaptics") or type(tp) is not bool or type(tap) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "driver": drv, "touchpad_tap": tp and tap}

def _r_wifi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    r, n, m, d = f["rssi"], f["noise"], f["mcs"], f["dfs_ch"]
    if any(type(x) is not int for x in (r, n, m)) or type(d) is not bool or m < 0:
        return _inv(wf)
    snr = r - n
    return {"task_id": wf, "status": "valid", "snr_db": snr, "healthy": r >= -70 and snr >= 20, "dfs_ch": d}

def _r_term(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sz, col, bnd = f["font_sz"], f["hex_color"], _plist(f["binds"])
    if type(sz) is not int or sz < 6 or sz > 72 or not _ok_text(col) or not bnd:
        return _inv(wf)
    cs = col.strip()
    hex_ok = len(cs) == 7 and cs[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in cs[1:])
    dup_b = len(bnd) - len(set(bnd))
    return {"task_id": wf, "status": "valid", "hex_ok": hex_ok, "dup_binds": dup_b}

def _r_alf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fw, st, aa = f["fw_on"], f["stealth_on"], f["allow_all"]
    if any(type(x) is not bool for x in (fw, st, aa)):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "alf_ok": fw and st and (not aa)}

def _r_apfs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, gb = _plist(f["snaps"]), f["free_gb"]
    if not sn or type(gb) is not int or gb < 0:
        return _inv(wf)
    thin = len(sn) if gb < 20 else max(0, len(sn) - 2)
    return {"task_id": wf, "status": "valid", "snap_n": len(sn), "thin_n": thin}

def _r_cask(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pk, dep, sha = f["pkg"], f["deprecated"], f["has_sha"]
    if not _ok_text(pk) or type(dep) is not bool or type(sha) is not bool:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "pkg": pk.strip(), "quarantine": dep or (not sha)}

def _r_bsvc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sv, st, ow = f["svc"], f["state"], f["plist_owner"]
    if not _ok_text(sv) or st not in ("started", "stopped", "error") or ow not in ("user", "root"):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "svc": sv.strip(), "flagged": st != "started" or ow == "root"}

def _r_ips(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, ex, fi = f["proc"], f["exc_type"], f["fault_idx"]
    if not _ok_text(pr) or not _ok_text(ex) or type(fi) is not int or fi < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "proc": pr.strip(), "exc_type": ex.strip(), "fault_idx": fi}

def _r_fv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vl, fv, fp = f["vol"], f["fv_on"], f["free_pct"]
    if not _ok_text(vl) or type(fv) is not bool or type(fp) is not int or not (0 <= fp <= 100):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "vol": vl.strip(), "fv_ok": fv, "low_space": fp < 15}

def _r_dns(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sd, ns = _plist(f["scoped_doms"]), f["default_ns"]
    if not sd or not _ok_text(ns):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "scoped_n": len(sd), "vpn_leak": ns.strip().startswith("192.168.") or ns.strip() == "8.8.8.8"}

def _r_dss(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn, jb = f["files_n"], f["junk_bytes"]
    if type(fn) is not int or type(jb) is not int or fn < 0 or jb < 0:
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "purge_n": fn, "purge_kb": jb // 1024}

def _r_brew(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pf, ar, bl = f["prefix"], f["arch"], f["broken_links"]
    if not _ok_text(pf) or ar not in ("arm64", "x86_64") or type(bl) is not int or bl < 0:
        return _inv(wf)
    mismatch = (ar == "arm64" and "/usr/local" in pf) or (ar == "x86_64" and "/opt/homebrew" in pf)
    return {"task_id": wf, "status": "valid", "rosetta_mismatch": mismatch, "broken_links": bl}

def _r_kar(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kc, ch = _plist(f["key_codes"]), _plist(f["chords"])
    if not kc or not ch:
        return _inv(wf)
    valid = all(c.replace("_", "").isalnum() for c in kc)
    return {"task_id": wf, "status": "valid", "keys_ok": valid, "chord_dups": len(ch) - len(set(ch))}

def _r_btm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    it, tid = _plist(f["items"]), f["team_id"]
    if not it or not _ok_text(tid):
        return _inv(wf)
    signed = tid.strip() != "unsigned"
    return {"task_id": wf, "status": "valid", "item_n": len(it), "signed": signed}

def _r_mdm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us, pt = _plist(f["uuids"]), f["payload_type"]
    if not us or not _ok_text(pt):
        return _inv(wf)
    return {"task_id": wf, "status": "valid", "uuid_dups": len(us) - len(set(us)), "payload_type": pt.strip()}

def _r_nsl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    md, ct, sz, fl = f["mode"], f["count"], f["size_kb"], f["flags"]
    if not _ok_text(md) or type(ct) is not int or type(sz) is not int or ct <= 0 or sz < 0 or not _ok_text(fl):
        return _inv(wf)
    oct_ok = len(md.strip()) == 3 and all(c in "01234567" for c in md.strip())
    return {"task_id": wf, "status": "valid", "mode_ok": oct_ok, "compress": "J" in fl or "Z" in fl}

def _r_pf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    secs, sh, lo = _plist(f["sections"]), f["ssh_ok"], f["lo_ok"]
    if not secs or type(sh) is not bool or type(lo) is not bool:
        return _inv(wf)
    order = {"options": 0, "scrub": 1, "nat": 2, "rdr": 3, "filter": 4}
    idxs = [order.get(s, -1) for s in secs]
    ord_ok = all(i >= 0 for i in idxs) and idxs == sorted(idxs)
    return {"task_id": wf, "status": "valid", "order_ok": ord_ok, "lockout_risk": not (sh and lo)}

HANDLERS = {
    "sec-linux-distrobox-ini-lint": _r_dbox,
    "sec-linux-wireguard-desktop": _r_wg,
    "sec-linux-xdg-mimeapps-lint": _r_mime,
    "sec-linux-xorg-libinput-conf": _r_xorg,
    "sec-macos-airport-wifi-parse": _r_wifi,
    "sec-macos-alacritty-ghostty": _r_term,
    "sec-macos-alf-firewall-audit": _r_alf,
    "sec-macos-apfs-snapshot-plan": _r_apfs,
    "sec-macos-brew-cask-quarantine": _r_cask,
    "sec-macos-brew-services-audit": _r_bsvc,
    "sec-macos-crashreport-parse": _r_ips,
    "sec-macos-diskutil-raid-check": _r_fv,
    "sec-macos-dns-scutil-audit": _r_dns,
    "sec-macos-finder-dsstore-clean": _r_dss,
    "sec-macos-homebrew-prefix-diag": _r_brew,
    "sec-macos-karabiner-json-lint": _r_kar,
    "sec-macos-login-items-audit": _r_btm,
    "sec-macos-mdm-mobileconfig": _r_mdm,
    "sec-macos-newsyslog-conf-lint": _r_nsl,
    "sec-macos-pf-anchor-lint": _r_pf,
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
