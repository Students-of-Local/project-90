#!/usr/bin/env python3
"""Deterministic renderer for apt-pin-preferences-gen."""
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
  "apt-pin-preferences-gen": "apt-pin-preferences-gen",
  "brewfile-bundle-audit": "brewfile-bundle-audit",
  "fontconfig-alias-xml": "fontconfig-alias-xml",
  "fstab-entry-validate": "fstab-entry-validate",
  "hosts-file-dedupe-lint": "hosts-file-dedupe-lint",
  "laptop-battery-health": "laptop-battery-health",
  "macos-defaults-audit": "macos-defaults-audit",
  "printer-cups-ppd-audit": "printer-cups-ppd-audit",
  "sec-linux-apparmor-profile": "sec-linux-apparmor-profile",
  "sec-linux-backlight-acpi-log": "sec-linux-backlight-acpi-log",
  "sec-linux-bluetooth-mainconf": "sec-linux-bluetooth-mainconf",
  "sec-linux-coredumpctl-triage": "sec-linux-coredumpctl-triage",
  "sec-linux-crypttab-luks-lint": "sec-linux-crypttab-luks-lint",
  "sec-linux-cups-printers-conf": "sec-linux-cups-printers-conf",
  "sec-linux-debian-control-lint": "sec-linux-debian-control-lint",
  "sec-linux-ethtool-wol-audit": "sec-linux-ethtool-wol-audit",
  "sec-linux-fcitx-ibus-env": "sec-linux-fcitx-ibus-env",
  "sec-linux-flatpak-perm-audit": "sec-linux-flatpak-perm-audit",
  "sec-linux-fwupd-uefi-audit": "sec-linux-fwupd-uefi-audit",
  "sec-linux-gnome-dconf-diff": "sec-linux-gnome-dconf-diff"
}
REQ_FIELDS = {
  "apt-pin-preferences-gen": [
    "pin_spec"
  ],
  "brewfile-bundle-audit": [
    "pkgs_raw"
  ],
  "fontconfig-alias-xml": [
    "alias_spec"
  ],
  "fstab-entry-validate": [
    "blkid_spec",
    "mount_spec"
  ],
  "hosts-file-dedupe-lint": [
    "hosts_raw"
  ],
  "laptop-battery-health": [
    "design_mah",
    "full_mah",
    "cycles"
  ],
  "macos-defaults-audit": [
    "script_raw"
  ],
  "printer-cups-ppd-audit": [
    "queues_raw"
  ],
  "sec-linux-apparmor-profile": [
    "profile_raw"
  ],
  "sec-linux-backlight-acpi-log": [
    "dmesg_raw"
  ],
  "sec-linux-bluetooth-mainconf": [
    "mainconf_spec"
  ],
  "sec-linux-coredumpctl-triage": [
    "dumps_raw"
  ],
  "sec-linux-crypttab-luks-lint": [
    "vols_raw"
  ],
  "sec-linux-cups-printers-conf": [
    "cupsd_spec"
  ],
  "sec-linux-debian-control-lint": [
    "ctrl_raw"
  ],
  "sec-linux-ethtool-wol-audit": [
    "nics_raw"
  ],
  "sec-linux-fcitx-ibus-env": [
    "env_raw"
  ],
  "sec-linux-flatpak-perm-audit": [
    "apps_raw"
  ],
  "sec-linux-fwupd-uefi-audit": [
    "fw_raw",
    "esp_free_mb"
  ],
  "sec-linux-gnome-dconf-diff": [
    "before_raw",
    "after_raw"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "apt-pin-preferences-gen": [
    "pin_spec"
  ],
  "brewfile-bundle-audit": [
    "pkgs_raw"
  ],
  "fontconfig-alias-xml": [
    "alias_spec"
  ],
  "fstab-entry-validate": [
    "blkid_spec",
    "mount_spec"
  ],
  "hosts-file-dedupe-lint": [
    "hosts_raw"
  ],
  "laptop-battery-health": [
    "cycles",
    "design_mah",
    "full_mah"
  ],
  "macos-defaults-audit": [
    "script_raw"
  ],
  "printer-cups-ppd-audit": [
    "queues_raw"
  ],
  "sec-linux-apparmor-profile": [
    "profile_raw"
  ],
  "sec-linux-backlight-acpi-log": [
    "dmesg_raw"
  ],
  "sec-linux-bluetooth-mainconf": [
    "mainconf_spec"
  ],
  "sec-linux-coredumpctl-triage": [
    "dumps_raw"
  ],
  "sec-linux-crypttab-luks-lint": [
    "vols_raw"
  ],
  "sec-linux-cups-printers-conf": [
    "cupsd_spec"
  ],
  "sec-linux-debian-control-lint": [
    "ctrl_raw"
  ],
  "sec-linux-ethtool-wol-audit": [
    "nics_raw"
  ],
  "sec-linux-fcitx-ibus-env": [
    "env_raw"
  ],
  "sec-linux-flatpak-perm-audit": [
    "apps_raw"
  ],
  "sec-linux-fwupd-uefi-audit": [
    "esp_free_mb",
    "fw_raw"
  ],
  "sec-linux-gnome-dconf-diff": [
    "after_raw",
    "before_raw"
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
        "apt_pin": "apt-pin-preferences-gen",
        "brew_audit": "brewfile-bundle-audit",
        "font_alias": "fontconfig-alias-xml",
        "fstab_val": "fstab-entry-validate",
        "hosts_lint": "hosts-file-dedupe-lint",
    }

    def fn_render_apt_pin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["pin_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = []
        rcnt = 0
        downgrades = 0
        for rec in raw.split("|"):
            parts = [x.strip() for x in rec.split(";")]
            if len(parts) != 3 or not parts[0] or not parts[1]:
                return u.inv(tid, "bad_input")
            pkg, pin, ps = parts
            neg = ps.startswith("-")
            body = ps[1:] if neg else ps
            if not u.digits(body):
                return u.inv(tid, "bad_input")
            prio = -int(body) if neg else int(body)
            if not (-1000 <= prio <= 2000):
                return u.inv(tid, "bad_input")
            if prio > 1000:
                downgrades += 1
            rcnt += 1
            lines.extend([f"Package: {pkg}", f"Pin: {pin}", f"Pin-Priority: {prio}"])
        if rcnt == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": rcnt,
            "downgrade_rules": downgrades,
            "allows_downgrade": downgrades > 0,
            "prefs_lines": lines,
            "pin_safe": downgrades == 0,
        }
    def fn_render_brew_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["pkgs_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        taps, brews, casks = [], [], []
        unpin = 0
        for rec in raw.split("|"):
            parts = [x.strip() for x in rec.split(";")]
            if len(parts) != 3 or parts[0] not in ("tap", "brew", "cask") or not parts[1] or not parts[2]:
                return u.inv(tid, "bad_input")
            kind, nm, ver = parts
            if any(c in nm for c in '"\n\r '):
                return u.inv(tid, "bad_input")
            if kind == "tap":
                taps.append(f'tap "{nm}"')
            elif kind == "brew":
                if ver.lower() == "none":
                    unpin += 1
                    brews.append(f'brew "{nm}"')
                else:
                    brews.append(f'brew "{nm}" # {ver}')
            else:
                if ver.lower() == "none":
                    unpin += 1
                    casks.append(f'cask "{nm}"')
                else:
                    casks.append(f'cask "{nm}" # {ver}')
        if not (taps or brews or casks):
            return u.inv(tid, "bad_input")
        lines = sorted(taps) + sorted(brews) + sorted(casks)
        return {
            "task_id": tid,
            "status": "valid",
            "formula_count": len(brews),
            "cask_count": len(casks),
            "unpinned_count": unpin,
            "brewfile_lines": lines,
            "bundle_clean": unpin == 0,
        }
    def fn_render_font_alias(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["alias_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        valid_gen = ("serif", "sans-serif", "monospace")
        seen = set()
        parts_xml = []
        tot_fb = 0
        for seg in raw.split("|"):
            eq = seg.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            gen, fams_s = seg[:eq], seg[eq + 1:]
            gen = gen.strip().lower()
            if gen not in valid_gen:
                return u.inv(tid, "bad_generic")
            if gen in seen:
                return u.inv(tid, "dup_generic")
            seen.add(gen)
            fams = [f.strip() for f in fams_s.split(",") if f.strip()]
            if not fams:
                return u.inv(tid, "bad_spec")
            for f in fams:
                if any(ch in f for ch in "<>&\"'"):
                    return u.inv(tid, "bad_spec")
            tot_fb += len(fams)
            pref = "".join(f"<family>{f}</family>" for f in fams)
            parts_xml.append(f"<alias><family>{gen}</family><prefer>{pref}</prefer></alias>")
        xml = "<fontconfig>" + "".join(parts_xml) + "</fontconfig>"
        return {
            "task_id": tid,
            "status": "valid",
            "alias_count": len(parts_xml),
            "total_fallbacks": tot_fb,
            "has_all_generics": len(seen) == 3,
            "xml": xml,
        }

    def fn_render_fstab_val(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bs = u.str_id(d["blkid_spec"], 220)
        ms = u.str_id(d["mount_spec"], 220)
        if None in (bs, ms):
            return u.inv(tid, "bad_input")
        hexch = set("0123456789abcdefABCDEF")
        def _ok_uuid(s):
            parts = s.split("-")
            return [len(p) for p in parts] in ([8, 4, 4, 4, 12], [4, 4]) and all(c in hexch for p in parts for c in p)
        valid_fs = {"ext4", "xfs", "btrfs", "vfat", "swap", "ntfs"}
        devs = {}
        for row in bs.split("|"):
            ps = [x.strip() for x in row.split(",")]
            if len(ps) != 3:
                return u.inv(tid, "bad_spec")
            dev, uu, fs = ps
            if not dev.startswith("/dev/") or fs not in valid_fs:
                return u.inv(tid, "bad_spec")
            if not _ok_uuid(uu):
                return u.inv(tid, "bad_uuid")
            devs[dev] = (uu.lower(), fs)
        lines = []
        seen_m = set()
        miss_nf = []
        for row in ms.split("|"):
            ps = [x.strip() for x in row.split("@")]
            if len(ps) != 3:
                return u.inv(tid, "bad_spec")
            dev, mnt, opts = ps
            if dev not in devs:
                return u.inv(tid, "unknown_dev")
            if not mnt or any(ch.isspace() for ch in mnt) or (mnt != "none" and not mnt.startswith("/")) or not opts:
                return u.inv(tid, "bad_spec")
            if mnt != "none" and mnt in seen_m:
                return u.inv(tid, "dup_mount")
            seen_m.add(mnt)
            uu, fs = devs[dev]
            opt_list = [o.strip() for o in opts.split(",") if o.strip()]
            if not opt_list or any(ch.isspace() for o in opt_list for ch in o):
                return u.inv(tid, "bad_spec")
            if mnt not in ("/", "/boot", "/boot/efi", "none") and fs != "swap" and "nofail" not in opt_list:
                miss_nf.append(mnt)
            if fs in ("swap", "btrfs") or "nofail" in opt_list:
                pno = 0
            elif mnt == "/":
                pno = 1
            else:
                pno = 2
            lines.append(f"UUID={uu} {mnt} {fs} {','.join(opt_list)} 0 {pno}")
        miss_nf.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "fstab_lines": lines,
            "line_count": len(lines),
            "nonroot_missing_nofail": miss_nf,
            "fstab_safe": len(miss_nf) == 0,
        }

    def fn_render_hosts_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["hosts_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        def _ok_ipv4(ip):
            ps = ip.split(".")
            if len(ps) != 4:
                return False
            for p in ps:
                if not u.digits(p) or (len(p) > 1 and p[0] == "0") or int(p) > 255:
                    return False
            return True
        def _ok_host(h):
            if not h or len(h) > 253:
                return False
            for lbl in h.split("."):
                if not (1 <= len(lbl) <= 63) or lbl[0] == "-" or lbl[-1] == "-":
                    return False
                if any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in lbl):
                    return False
            return True
        seen = set()
        dups = 0
        bads = 0
        ecnt = 0
        clean = []
        for rec in raw.split("|"):
            toks = rec.strip().split()
            if len(toks) < 2 or not _ok_ipv4(toks[0]):
                return u.inv(tid, "bad_input")
            ip = toks[0]
            kept = []
            for raw_h in toks[1:]:
                h = raw_h.lower()
                ecnt += 1
                if not _ok_host(h):
                    bads += 1
                elif h in seen:
                    dups += 1
                else:
                    seen.add(h)
                    kept.append(h)
            if kept:
                clean.append(ip + " " + " ".join(kept))
        if ecnt == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": ecnt,
            "dup_count": dups,
            "bad_labels": bads,
            "clean_lines": clean,
            "hosts_clean": dups == 0 and bads == 0,
        }
    RENDER_FNS = {
        "apt-pin-preferences-gen": fn_render_apt_pin,
        "brewfile-bundle-audit": fn_render_brew_audit,
        "fontconfig-alias-xml": fn_render_font_alias,
        "fstab-entry-validate": fn_render_fstab_val,
        "hosts-file-dedupe-lint": fn_render_hosts_lint,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "batt_hlth": "laptop-battery-health",
        "mac_defs": "macos-defaults-audit",
        "cups_ppd": "printer-cups-ppd-audit",
        "aa_prof": "sec-linux-apparmor-profile",
        "acpi_log": "sec-linux-backlight-acpi-log",
    }

    def fn_render_batt_hlth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ds = u.int_in(d["design_mah"], 500, 30000)
        fl = u.int_in(d["full_mah"], 1, 35000)
        cy = u.int_in(d["cycles"], 0, 10000)
        if None in (ds, fl, cy):
            return u.inv(tid, "bad_input")
        hlth_bps = min(10000, u.div_he(fl * 10000, ds))
        wear_bps = 10000 - hlth_bps
        replace = hlth_bps < 8000 or cy >= 1000
        return {
            "task_id": tid,
            "status": "valid",
            "health_bps": hlth_bps,
            "wear_bps": wear_bps,
            "service_battery": replace,
        }

    def fn_render_mac_defs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["script_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        vtypes = {"bool", "int", "float", "string"}
        deprec = {"com.apple.dashboard", "com.apple.ScreenSaver"}
        wcnt = 0
        terrs = 0
        dcnt = 0
        finds = set()
        for rec in raw.split("|"):
            ps = [x.strip() for x in rec.split(";")]
            if len(ps) != 4 or not ps[0] or not ps[1] or not ps[2] or not ps[3]:
                return u.inv(tid, "bad_input")
            dom, key, tp, val = ps
            wcnt += 1
            if dom in deprec:
                dcnt += 1
                finds.add("deprecated_domain")
            if tp not in vtypes:
                terrs += 1
                finds.add("bad_type")
            elif tp == "bool" and val.lower() not in ("true", "false"):
                terrs += 1
                finds.add("bad_value")
            elif tp == "int":
                vb = val[1:] if val.startswith("-") else val
                if not u.digits(vb):
                    terrs += 1
                    finds.add("bad_value")
            elif tp == "float":
                vb = val[1:] if val.startswith("-") else val
                fp = vb.split(".")
                if len(fp) > 2 or any(not u.digits(x) for x in fp):
                    terrs += 1
                    finds.add("bad_value")
        if wcnt == 0:
            return u.inv(tid, "bad_input")
        fl = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "write_count": wcnt,
            "type_errors": terrs,
            "deprecated_count": dcnt,
            "findings": fl,
            "script_clean": len(fl) == 0,
        }
    def fn_render_cups_ppd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["queues_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        qcnt = 0
        mdup = 0
        unenc = 0
        finds = set()
        for rec in raw.split("|"):
            ps = [x.strip() for x in rec.split(";")]
            if len(ps) != 4 or not ps[0] or not ps[1] or ps[2] not in ("on", "off") or ps[3] not in ("letter", "a4", "legal"):
                return u.inv(tid, "bad_input")
            qcnt += 1
            if ps[2] != "on":
                mdup += 1
                finds.add("duplex_disabled")
            if not ps[1].lower().startswith("ipps://"):
                unenc += 1
                finds.add("unencrypted_uri")
        if qcnt == 0:
            return u.inv(tid, "bad_input")
        fl = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "queue_count": qcnt,
            "missing_duplex": mdup,
            "unencrypted_queues": unenc,
            "findings": fl,
            "cups_hardened": len(fl) == 0,
        }
    def fn_render_aa_prof(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["profile_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        ok_p = set("rwaxmklipuc")
        rcnt = 0
        bglobs = 0
        finds = set()
        for rec in raw.split("|"):
            ps = [x.strip() for x in rec.split(";")]
            if len(ps) != 2 or not ps[0].startswith("/") or not ps[1]:
                return u.inv(tid, "bad_input")
            pth, perm = ps
            rcnt += 1
            if any(c not in ok_p for c in perm):
                finds.add("bad_perm")
            if ("/**" in pth or pth == "/*") and ("w" in perm or "x" in perm):
                bglobs += 1
                finds.add("broad_write_glob")
            if pth.startswith(("/etc/", "/bin/")) and "w" in perm:
                finds.add("system_dir_write")
        if rcnt == 0:
            return u.inv(tid, "bad_input")
        fl = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": rcnt,
            "broad_globs": bglobs,
            "findings": fl,
            "profile_enforcible": len(fl) == 0,
        }
    def fn_render_acpi_log(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["dmesg_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lcnt = 0
        aerr = 0
        throt = 0
        peak = 0
        for rec in raw.split("|"):
            ps = [x.strip() for x in rec.split(";")]
            if len(ps) != 3 or ps[0] not in ("acpi", "thermal", "backlight") or ps[1] not in ("info", "warn", "err", "throttle") or not u.digits(ps[2]):
                return u.inv(tid, "bad_input")
            tc = int(ps[2])
            if tc > 130:
                return u.inv(tid, "bad_input")
            lcnt += 1
            if ps[0] == "acpi" and ps[1] == "err":
                aerr += 1
            if ps[1] == "throttle":
                throt += 1
            if tc > peak:
                peak = tc
        if lcnt == 0:
            return u.inv(tid, "bad_input")
        crit = peak >= 95
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": lcnt,
            "acpi_errs": aerr,
            "throttles": throt,
            "peak_c": peak,
            "thermal_critical": crit,
            "acpi_healthy": aerr == 0 and throt == 0 and not crit,
        }
    RENDER_FNS = {
        "laptop-battery-health": fn_render_batt_hlth,
        "macos-defaults-audit": fn_render_mac_defs,
        "printer-cups-ppd-audit": fn_render_cups_ppd,
        "sec-linux-apparmor-profile": fn_render_aa_prof,
        "sec-linux-backlight-acpi-log": fn_render_acpi_log,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "bt_main": "sec-linux-bluetooth-mainconf",
        "core_tri": "sec-linux-coredumpctl-triage",
        "luks_lint": "sec-linux-crypttab-luks-lint",
        "cups_acl": "sec-linux-cups-printers-conf",
        "deb_ctrl": "sec-linux-debian-control-lint",
    }

    def fn_render_bt_main(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["mainconf_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        secs = {}
        cur = None
        for ln in raw.split("|"):
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("[") and s.endswith("]") and len(s) > 2:
                cur = s[1:-1].strip()
                if not cur:
                    return u.inv(tid, "bad_ini")
                secs.setdefault(cur, {})
            elif "=" in s and cur is not None:
                k, v = s.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v:
                    return u.inv(tid, "bad_ini")
                secs[cur][k] = v
            else:
                return u.inv(tid, "bad_ini")
        if not secs:
            return u.inv(tid, "bad_ini")
        gen = secs.get("General", {})
        pol = secs.get("Policy", {})
        priv = gen.get("Privacy", "off").lower()
        cmode = gen.get("ControllerMode", "dual").lower()
        if cmode not in ("dual", "bredr", "le"):
            return u.inv(tid, "bad_mode")
        finds = []
        if priv not in ("device", "network/on"):
            finds.append("privacy_off")
        dt_s = gen.get("DiscoverableTimeout")
        if dt_s is None:
            finds.append("discov_unbounded")
        else:
            dt_v = u.csv_int(dt_s, 0, 86400)
            if dt_v is None:
                return u.inv(tid, "bad_timeout")
            if dt_v == 0 or dt_v > 180:
                finds.append("discov_unbounded")
        pt_s = gen.get("PairableTimeout")
        if pt_s is None:
            finds.append("pair_unbounded")
        else:
            pt_v = u.csv_int(pt_s, 0, 86400)
            if pt_v is None:
                return u.inv(tid, "bad_timeout")
            if pt_v == 0 or pt_v > 180:
                finds.append("pair_unbounded")
        if pol.get("AutoEnable", "false").lower() == "true":
            finds.append("auto_enable_on")
        finds.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "sections_count": len(secs),
            "privacy_mode": priv,
            "controller_mode": cmode,
            "findings": finds,
            "bluez_hardened": len(finds) == 0,
        }

    def fn_render_core_tri(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["dumps_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        counts = {}
        tot_mb = 0
        dcnt = 0
        for rec in raw.split("|"):
            ps = [x.strip() for x in rec.split(";")]
            if len(ps) != 3 or not ps[0] or not ps[1] or not u.digits(ps[2]):
                return u.inv(tid, "bad_input")
            mb = int(ps[2])
            if not (1 <= mb <= 50000):
                return u.inv(tid, "bad_input")
            counts[ps[0]] = counts.get(ps[0], 0) + 1
            tot_mb += mb
            dcnt += 1
        if dcnt == 0:
            return u.inv(tid, "bad_input")
        recur = sorted(b for b, c in counts.items() if c >= 2)
        return {
            "task_id": tid,
            "status": "valid",
            "dump_count": dcnt,
            "unique_bins": len(counts),
            "recurring_bins": recur,
            "total_mb": tot_mb,
            "avg_dump_mb": u.div_he(tot_mb, dcnt),
            "storage_alert": tot_mb >= 2048,
        }
    def fn_render_luks_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["vols_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        vcnt = 0
        mu = 0
        na = 0
        finds = set()
        for rec in raw.split("|"):
            ps = [x.strip() for x in rec.split(";")]
            if len(ps) != 4 or not ps[0] or not ps[1] or ps[2] not in ("argon2id", "argon2i", "pbkdf2") or not ps[3]:
                return u.inv(tid, "bad_input")
            vcnt += 1
            if not ps[1].startswith("UUID="):
                mu += 1
                finds.add("non_uuid_source")
            if ps[2] != "argon2id":
                na += 1
                finds.add("weak_kdf")
            opts = {o.strip() for o in ps[3].split(",") if o.strip()}
            if "luks" not in opts:
                finds.add("missing_luks_opt")
        if vcnt == 0:
            return u.inv(tid, "bad_input")
        fl = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "vol_count": vcnt,
            "missing_uuid": mu,
            "non_argon2id": na,
            "findings": fl,
            "luks_hardened": len(fl) == 0,
        }
    def fn_render_cups_acl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["cupsd_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        listeners = []
        exposed = []
        browsing = False
        locs = {}
        cur_loc = None
        for ln in raw.split("|"):
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("<Location ") and s.endswith(">"):
                if cur_loc is not None:
                    return u.inv(tid, "bad_syntax")
                cur_loc = s[10:-1].strip()
                if not cur_loc:
                    return u.inv(tid, "bad_syntax")
                locs.setdefault(cur_loc, [])
            elif s == "</Location>":
                if cur_loc is None:
                    return u.inv(tid, "bad_syntax")
                cur_loc = None
            elif cur_loc is not None:
                locs[cur_loc].append(s)
            else:
                ps = s.split(None, 1)
                if len(ps) != 2:
                    return u.inv(tid, "bad_syntax")
                cmd, arg = ps[0].lower(), ps[1].strip()
                if cmd == "listen":
                    listeners.append(arg)
                    if not (arg.startswith("localhost:") or arg.startswith("127.0.0.1:") or arg.startswith("[::1]:") or arg.startswith("/")):
                        exposed.append(arg)
                elif cmd == "port":
                    listeners.append("*:" + arg)
                    exposed.append("*:" + arg)
                elif cmd == "browsing":
                    if arg.lower() == "on":
                        browsing = True
                    elif arg.lower() != "off":
                        return u.inv(tid, "bad_syntax")
        if cur_loc is not None or not listeners:
            return u.inv(tid, "bad_syntax")
        finds = []
        if exposed:
            finds.append("exposed_listener")
        if browsing:
            finds.append("browsing_enabled")
        admin_ok = False
        if "/admin" not in locs:
            finds.append("missing_admin_acl")
        else:
            has_req = False
            allow_all = False
            for dl in locs["/admin"]:
                low = dl.lower()
                if low.startswith("require "):
                    has_req = True
                if low in ("allow all", "allow from all"):
                    allow_all = True
            if not has_req:
                finds.append("admin_no_auth")
            if allow_all:
                finds.append("admin_allow_all")
            admin_ok = has_req and not allow_all
        finds.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "listener_count": len(listeners),
            "exposed_listeners": sorted(exposed),
            "browsing_on": browsing,
            "admin_auth_ok": admin_ok,
            "findings": finds,
            "cupsd_safe": len(finds) == 0,
        }

    def fn_render_deb_ctrl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["ctrl_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        dep5 = {"MIT", "Apache-2.0", "GPL-2+", "GPL-3+", "BSD-3-Clause", "ISC"}
        scnt = 0
        dgaps = 0
        perrs = 0
        finds = set()
        for rec in raw.split("|"):
            ps = [x.strip() for x in rec.split(";")]
            if len(ps) != 4 or not ps[0] or not ps[1] or not ps[2] or not ps[3]:
                return u.inv(tid, "bad_input")
            vs = ps[3].split(".")
            if len(vs) != 3 or any(not u.digits(x) for x in vs):
                return u.inv(tid, "bad_input")
            sv = (int(vs[0]), int(vs[1]), int(vs[2]))
            scnt += 1
            if ps[2] not in dep5:
                dgaps += 1
                finds.add("non_dep5_license")
            if sv < (4, 6, 0):
                perrs += 1
                finds.add("outdated_standards_ver")
        if scnt == 0:
            return u.inv(tid, "bad_input")
        fl = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "stanza_count": scnt,
            "dep5_gaps": dgaps,
            "policy_errs": perrs,
            "findings": fl,
            "debian_clean": len(fl) == 0,
        }
    RENDER_FNS = {
        "sec-linux-bluetooth-mainconf": fn_render_bt_main,
        "sec-linux-coredumpctl-triage": fn_render_core_tri,
        "sec-linux-crypttab-luks-lint": fn_render_luks_lint,
        "sec-linux-cups-printers-conf": fn_render_cups_acl,
        "sec-linux-debian-control-lint": fn_render_deb_ctrl,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "eth_wol": "sec-linux-ethtool-wol-audit",
        "ime_env": "sec-linux-fcitx-ibus-env",
        "fp_perm": "sec-linux-flatpak-perm-audit",
        "fwupd_efi": "sec-linux-fwupd-uefi-audit",
        "dconf_diff": "sec-linux-gnome-dconf-diff",
    }

    def fn_render_eth_wol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["nics_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        ncnt = 0
        wol_on = 0
        off_ok = 0
        finds = set()
        for rec in raw.split("|"):
            ps = [x.strip() for x in rec.split(";")]
            if len(ps) != 4 or not ps[0] or ps[1] not in ("d", "g", "p", "u", "m", "b") or ps[2] not in ("on", "off") or ps[3] not in ("on", "off"):
                return u.inv(tid, "bad_input")
            ncnt += 1
            if ps[1] != "d":
                wol_on += 1
                finds.add("wol_enabled")
            if ps[2] == "on" and ps[3] == "on":
                off_ok += 1
            else:
                finds.add("offload_disabled")
        if ncnt == 0:
            return u.inv(tid, "bad_input")
        fl = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "nic_count": ncnt,
            "wol_enabled_nics": wol_on,
            "offload_ok_count": off_ok,
            "findings": fl,
            "nic_hardened": len(fl) == 0,
        }
    def fn_render_ime_env(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["env_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        ime_keys = {"GTK_IM_MODULE", "QT_IM_MODULE", "XMODIFIERS"}
        vcnt = 0
        ime_n = 0
        has_fcitx = False
        has_ibus = False
        for rec in raw.split("|"):
            if "=" not in rec:
                return u.inv(tid, "bad_input")
            k, v = rec.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v:
                return u.inv(tid, "bad_input")
            vcnt += 1
            if k in ime_keys:
                ime_n += 1
                vl = v.lower()
                if "fcitx" in vl:
                    has_fcitx = True
                if "ibus" in vl:
                    has_ibus = True
        if vcnt == 0:
            return u.inv(tid, "bad_input")
        dual = has_fcitx and has_ibus
        finds = ["dual_ime_conflict"] if dual else []
        return {
            "task_id": tid,
            "status": "valid",
            "var_count": vcnt,
            "ime_var_count": ime_n,
            "dual_ime_conflict": dual,
            "findings": finds,
            "ime_clean": not dual,
        }
    def fn_render_fp_perm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["apps_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        risky_map = {"filesystem=host": "host_fs", "socket=x11": "x11_socket", "device=all": "all_devices"}
        acnt = 0
        risky_apps = []
        finds = set()
        for rec in raw.split("|"):
            ps = [x.strip() for x in rec.split(";")]
            if len(ps) != 2 or not ps[0] or not ps[1]:
                return u.inv(tid, "bad_input")
            app, pstr = ps
            acnt += 1
            hit = False
            for tok in [t.strip().lower() for t in pstr.split(",") if t.strip()]:
                if tok in risky_map:
                    finds.add(risky_map[tok])
                    hit = True
            if hit:
                risky_apps.append(app)
        if acnt == 0:
            return u.inv(tid, "bad_input")
        fl = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "app_count": acnt,
            "risky_apps": sorted(set(risky_apps)),
            "findings": fl,
            "sandbox_tight": len(fl) == 0,
        }
    def fn_render_fwupd_efi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["fw_raw"], 220)
        efree = u.int_in(d["esp_free_mb"], 0, 100000)
        if raw is None or efree is None:
            return u.inv(tid, "bad_input")
        ucnt = 0
        crits = 0
        need = 0
        for rec in raw.split("|"):
            ps = [x.strip() for x in rec.split(";")]
            if len(ps) != 3 or not ps[0] or ps[1] not in ("low", "medium", "high", "critical") or not u.digits(ps[2]):
                return u.inv(tid, "bad_input")
            mb = int(ps[2])
            if not (1 <= mb <= 4096):
                return u.inv(tid, "bad_input")
            ucnt += 1
            need += mb
            if ps[1] == "critical":
                crits += 1
        if ucnt == 0:
            return u.inv(tid, "bad_input")
        head = efree - need
        return {
            "task_id": tid,
            "status": "valid",
            "update_count": ucnt,
            "crit_updates": crits,
            "esp_need_mb": need,
            "esp_headroom_mb": head,
            "can_stage_updates": head >= 32,
            "needs_urgent_flash": crits > 0,
        }
    def fn_render_dconf_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        braw = u.str_id(d["before_raw"], 220)
        araw = u.str_id(d["after_raw"], 220)
        if braw is None or araw is None:
            return u.inv(tid, "bad_input")
        def _parse_kv(s):
            out = {}
            for seg in s.split("|"):
                if "=" not in seg:
                    return None
                k, v = seg.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k.startswith("/") or not v or k in out:
                    return None
                out[k] = v
            return out if out else None
        bm = _parse_kv(braw)
        am = _parse_kv(araw)
        if bm is None or am is None:
            return u.inv(tid, "bad_input")
        lines = []
        add_n = 0
        rem_n = 0
        chg_n = 0
        for k in sorted(set(bm) | set(am)):
            if k not in bm:
                add_n += 1
                lines.append(f"+ {k}={am[k]}")
            elif k not in am:
                rem_n += 1
                lines.append(f"- {k}={bm[k]}")
            elif bm[k] != am[k]:
                chg_n += 1
                lines.append(f"~ {k}={bm[k]}->{am[k]}")
        return {
            "task_id": tid,
            "status": "valid",
            "added_count": add_n,
            "removed_count": rem_n,
            "changed_count": chg_n,
            "diff_lines": lines,
            "diff_reproducible": len(lines) > 0,
        }
    RENDER_FNS = {
        "sec-linux-ethtool-wol-audit": fn_render_eth_wol,
        "sec-linux-fcitx-ibus-env": fn_render_ime_env,
        "sec-linux-flatpak-perm-audit": fn_render_fp_perm,
        "sec-linux-fwupd-uefi-audit": fn_render_fwupd_efi,
        "sec-linux-gnome-dconf-diff": fn_render_dconf_diff,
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
