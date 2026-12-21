#!/usr/bin/env python3
"""Clean-room independent verifier for apt-pin-preferences-gen."""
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

    def fn_check_apt_pin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["pin_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        out_l = []
        n_r = 0
        n_dg = 0
        for blk in txt.split("|"):
            cols = [c.strip() for c in blk.split(";")]
            if len(cols) != 3 or not cols[0] or not cols[1]:
                return u.inv(tid, "bad_input")
            sgn = -1 if cols[2].startswith("-") else 1
            num_s = cols[2][1:] if sgn == -1 else cols[2]
            if not u.digits(num_s):
                return u.inv(tid, "bad_input")
            pr = sgn * int(num_s)
            if pr < -1000 or pr > 2000:
                return u.inv(tid, "bad_input")
            if pr > 1000:
                n_dg += 1
            n_r += 1
            out_l.append("Package: " + cols[0])
            out_l.append("Pin: " + cols[1])
            out_l.append("Pin-Priority: " + str(pr))
        if n_r == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": n_r,
            "downgrade_rules": n_dg,
            "allows_downgrade": n_dg > 0,
            "prefs_lines": out_l,
            "pin_safe": n_dg == 0,
        }
    def fn_check_brew_audit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["pkgs_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        buckets = {"tap": [], "brew": [], "cask": []}
        n_un = 0
        for row in txt.split("|"):
            ps = [x.strip() for x in row.split(";")]
            if len(ps) != 3 or ps[0] not in buckets or not ps[1] or not ps[2]:
                return u.inv(tid, "bad_input")
            if any(ch in ps[1] for ch in '"\n\r '):
                return u.inv(tid, "bad_input")
            k_i, nm, vr = ps
            if k_i == "tap":
                buckets["tap"].append('tap "' + nm + '"')
            else:
                if vr.lower() == "none":
                    n_un += 1
                    buckets[k_i].append(k_i + ' "' + nm + '"')
                else:
                    buckets[k_i].append(k_i + ' "' + nm + '" # ' + vr)
        if not (buckets["tap"] or buckets["brew"] or buckets["cask"]):
            return u.inv(tid, "bad_input")
        bf = sorted(buckets["tap"]) + sorted(buckets["brew"]) + sorted(buckets["cask"])
        return {
            "task_id": tid,
            "status": "valid",
            "formula_count": len(buckets["brew"]),
            "cask_count": len(buckets["cask"]),
            "unpinned_count": n_un,
            "brewfile_lines": bf,
            "bundle_clean": n_un == 0,
        }
    def fn_check_font_alias(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        spec = u.str_id(d["alias_spec"], 220)
        if spec is None:
            return u.inv(tid, "bad_input")
        allowed_g = {"serif", "sans-serif", "monospace"}
        done_g = []
        blocks = []
        fb_n = 0
        for item in spec.split("|"):
            eq = item.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            g = item[:eq].strip().lower()
            if g not in allowed_g:
                return u.inv(tid, "bad_generic")
            if g in done_g:
                return u.inv(tid, "dup_generic")
            done_g.append(g)
            lst = [x.strip() for x in item[eq + 1:].split(",") if x.strip()]
            if not lst:
                return u.inv(tid, "bad_spec")
            for nm in lst:
                if "<" in nm or ">" in nm or "&" in nm or '"' in nm or "'" in nm:
                    return u.inv(tid, "bad_spec")
            fb_n += len(lst)
            inner = ""
            for nm in lst:
                inner += "<family>" + nm + "</family>"
            blocks.append("<alias><family>" + g + "</family><prefer>" + inner + "</prefer></alias>")
        return {
            "task_id": tid,
            "status": "valid",
            "alias_count": len(blocks),
            "total_fallbacks": fb_n,
            "has_all_generics": set(done_g) == allowed_g,
            "xml": "<fontconfig>" + "".join(blocks) + "</fontconfig>",
        }

    def fn_check_fstab_val(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        b_txt = u.str_id(d["blkid_spec"], 220)
        m_txt = u.str_id(d["mount_spec"], 220)
        if b_txt is None or m_txt is None:
            return u.inv(tid, "bad_input")
        def is_hex(s):
            return bool(s) and all(("0" <= c <= "9" or "a" <= c <= "f" or "A" <= c <= "F") for c in s)
        def valid_uuid(s):
            gp = s.split("-")
            if [len(x) for x in gp] == [8, 4, 4, 4, 12]:
                return all(is_hex(x) for x in gp)
            if [len(x) for x in gp] == [4, 4]:
                return all(is_hex(x) for x in gp)
            return False
        fs_ok = ("ext4", "xfs", "btrfs", "vfat", "swap", "ntfs")
        blkid = {}
        for seg in b_txt.split("|"):
            cols = [c.strip() for c in seg.split(",")]
            if len(cols) != 3:
                return u.inv(tid, "bad_spec")
            dv, uid, fst = cols
            if not dv.startswith("/dev/") or fst not in fs_ok:
                return u.inv(tid, "bad_spec")
            if not valid_uuid(uid):
                return u.inv(tid, "bad_uuid")
            blkid[dv] = (uid.lower(), fst)
        out = []
        used_mp = set()
        no_nf = []
        for seg in m_txt.split("|"):
            cols = [c.strip() for c in seg.split("@")]
            if len(cols) != 3:
                return u.inv(tid, "bad_spec")
            dv, mp, op = cols
            if dv not in blkid:
                return u.inv(tid, "unknown_dev")
            if not mp or any(ch.isspace() for ch in mp) or (mp != "none" and not mp.startswith("/")) or not op:
                return u.inv(tid, "bad_spec")
            if mp != "none":
                if mp in used_mp:
                    return u.inv(tid, "dup_mount")
                used_mp.add(mp)
            uid, fst = blkid[dv]
            olist = [x.strip() for x in op.split(",") if x.strip()]
            if not olist or any(ch.isspace() for o in olist for ch in o):
                return u.inv(tid, "bad_spec")
            if mp not in ("/", "/boot", "/boot/efi", "none") and fst != "swap" and "nofail" not in olist:
                no_nf.append(mp)
            passno = 0 if (fst in ("swap", "btrfs") or "nofail" in olist) else (1 if mp == "/" else 2)
            out.append("UUID=" + uid + " " + mp + " " + fst + " " + ",".join(olist) + " 0 " + str(passno))
        no_nf.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "fstab_lines": out,
            "line_count": len(out),
            "nonroot_missing_nofail": no_nf,
            "fstab_safe": len(no_nf) == 0,
        }

    def fn_check_hosts_lint(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["hosts_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        def ip_ok(addr):
            octs = addr.split(".")
            return len(octs) == 4 and all(u.digits(o) and (len(o) == 1 or o[0] != "0") and int(o) <= 255 for o in octs)
        def lbl_ok(host):
            if not host or len(host) > 253:
                return False
            for part in host.split("."):
                if not (1 <= len(part) <= 63) or part.startswith("-") or part.endswith("-"):
                    return False
                if not all(("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "-" for ch in part):
                    return False
            return True
        used = set()
        n_dup = 0
        n_bad = 0
        n_tot = 0
        out_l = []
        for row in txt.split("|"):
            w = row.strip().split()
            if len(w) < 2 or not ip_ok(w[0]):
                return u.inv(tid, "bad_input")
            ok_names = []
            for h_raw in w[1:]:
                hn = h_raw.lower()
                n_tot += 1
                if not lbl_ok(hn):
                    n_bad += 1
                elif hn in used:
                    n_dup += 1
                else:
                    used.add(hn)
                    ok_names.append(hn)
            if ok_names:
                out_l.append(" ".join([w[0]] + ok_names))
        if n_tot == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": n_tot,
            "dup_count": n_dup,
            "bad_labels": n_bad,
            "clean_lines": out_l,
            "hosts_clean": (n_dup == 0) and (n_bad == 0),
        }
    CHECK_FNS = {
        "apt-pin-preferences-gen": fn_check_apt_pin,
        "brewfile-bundle-audit": fn_check_brew_audit,
        "fontconfig-alias-xml": fn_check_font_alias,
        "fstab-entry-validate": fn_check_fstab_val,
        "hosts-file-dedupe-lint": fn_check_hosts_lint,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "batt_hlth": "laptop-battery-health",
        "mac_defs": "macos-defaults-audit",
        "cups_ppd": "printer-cups-ppd-audit",
        "aa_prof": "sec-linux-apparmor-profile",
        "acpi_log": "sec-linux-backlight-acpi-log",
    }

    def fn_check_batt_hlth(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        des = u.int_in(d["design_mah"], 500, 30000)
        cur = u.int_in(d["full_mah"], 1, 35000)
        cyc = u.int_in(d["cycles"], 0, 10000)
        if any(v is None for v in (des, cur, cyc)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        raw_h = rhe(cur * 10000, des)
        h_bps = 10000 if raw_h > 10000 else raw_h
        w_bps = 10000 - h_bps
        srv = (h_bps < 8000) or (cyc >= 1000)
        return {
            "task_id": tid,
            "status": "valid",
            "health_bps": h_bps,
            "wear_bps": w_bps,
            "service_battery": srv,
        }

    def fn_check_mac_defs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["script_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        ok_t = ("bool", "int", "float", "string")
        old_doms = ("com.apple.dashboard", "com.apple.ScreenSaver")
        n_w = 0
        n_te = 0
        n_dp = 0
        iss = set()
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 4 or any(not x for x in cols):
                return u.inv(tid, "bad_input")
            dm, ky, tp, vl = cols
            n_w += 1
            if dm in old_doms:
                n_dp += 1
                iss.add("deprecated_domain")
            if tp not in ok_t:
                n_te += 1
                iss.add("bad_type")
            elif tp == "bool":
                if vl.lower() not in ("true", "false"):
                    n_te += 1
                    iss.add("bad_value")
            elif tp == "int":
                s_i = vl[1:] if vl[0] == "-" else vl
                if not u.digits(s_i):
                    n_te += 1
                    iss.add("bad_value")
            elif tp == "float":
                s_f = vl[1:] if vl[0] == "-" else vl
                halves = s_f.split(".")
                if len(halves) > 2 or not all(u.digits(h) for h in halves):
                    n_te += 1
                    iss.add("bad_value")
        if n_w == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(iss)
        return {
            "task_id": tid,
            "status": "valid",
            "write_count": n_w,
            "type_errors": n_te,
            "deprecated_count": n_dp,
            "findings": out_f,
            "script_clean": not out_f,
        }
    def fn_check_cups_ppd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["queues_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        n_q = 0
        no_d = 0
        no_t = 0
        iss = set()
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 4 or not cols[0] or not cols[1] or cols[2] not in ("on", "off") or cols[3] not in ("letter", "a4", "legal"):
                return u.inv(tid, "bad_input")
            n_q += 1
            if cols[2] == "off":
                no_d += 1
                iss.add("duplex_disabled")
            if not cols[1].lower().startswith("ipps://"):
                no_t += 1
                iss.add("unencrypted_uri")
        if n_q == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(iss)
        return {
            "task_id": tid,
            "status": "valid",
            "queue_count": n_q,
            "missing_duplex": no_d,
            "unencrypted_queues": no_t,
            "findings": out_f,
            "cups_hardened": not out_f,
        }
    def fn_check_aa_prof(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["profile_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        valid_ch = "rwaxmklipuc"
        n_r = 0
        n_bg = 0
        iss = set()
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 2 or not cols[0].startswith("/") or not cols[1]:
                return u.inv(tid, "bad_input")
            n_r += 1
            if any(ch not in valid_ch for ch in cols[1]):
                iss.add("bad_perm")
            if ("/**" in cols[0] or cols[0] == "/*") and ("w" in cols[1] or "x" in cols[1]):
                n_bg += 1
                iss.add("broad_write_glob")
            if (cols[0].startswith("/etc/") or cols[0].startswith("/bin/")) and "w" in cols[1]:
                iss.add("system_dir_write")
        if n_r == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(iss)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": n_r,
            "broad_globs": n_bg,
            "findings": out_f,
            "profile_enforcible": not out_f,
        }
    def fn_check_acpi_log(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["dmesg_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        n_l = 0
        n_ae = 0
        n_th = 0
        hi_c = 0
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 3 or cols[0] not in ("acpi", "thermal", "backlight") or cols[1] not in ("info", "warn", "err", "throttle") or not u.digits(cols[2]):
                return u.inv(tid, "bad_input")
            t_v = int(cols[2])
            if t_v > 130:
                return u.inv(tid, "bad_input")
            n_l += 1
            if cols[0] == "acpi" and cols[1] == "err":
                n_ae += 1
            if cols[1] == "throttle":
                n_th += 1
            if t_v > hi_c:
                hi_c = t_v
        if n_l == 0:
            return u.inv(tid, "bad_input")
        hot = hi_c >= 95
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": n_l,
            "acpi_errs": n_ae,
            "throttles": n_th,
            "peak_c": hi_c,
            "thermal_critical": hot,
            "acpi_healthy": (n_ae == 0) and (n_th == 0) and (not hot),
        }
    CHECK_FNS = {
        "laptop-battery-health": fn_check_batt_hlth,
        "macos-defaults-audit": fn_check_mac_defs,
        "printer-cups-ppd-audit": fn_check_cups_ppd,
        "sec-linux-apparmor-profile": fn_check_aa_prof,
        "sec-linux-backlight-acpi-log": fn_check_acpi_log,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "bt_main": "sec-linux-bluetooth-mainconf",
        "core_tri": "sec-linux-coredumpctl-triage",
        "luks_lint": "sec-linux-crypttab-luks-lint",
        "cups_acl": "sec-linux-cups-printers-conf",
        "deb_ctrl": "sec-linux-debian-control-lint",
    }

    def fn_check_bt_main(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["mainconf_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        cfg = {}
        sec = ""
        for row in txt.split("|"):
            r = row.strip()
            if not r or r[0] == "#":
                continue
            if r[0] == "[" and r[-1] == "]" and len(r) > 2:
                sec = r[1:-1].strip()
                if not sec:
                    return u.inv(tid, "bad_ini")
                if sec not in cfg:
                    cfg[sec] = {}
            else:
                eq = r.find("=")
                if not sec or eq <= 0:
                    return u.inv(tid, "bad_ini")
                key = r[:eq].strip()
                val = r[eq + 1:].strip()
                if not key or not val:
                    return u.inv(tid, "bad_ini")
                cfg[sec][key] = val
        if not cfg:
            return u.inv(tid, "bad_ini")
        g = cfg.get("General", {})
        p = cfg.get("Policy", {})
        pm = g.get("Privacy", "off").lower()
        cm = g.get("ControllerMode", "dual").lower()
        if cm not in {"dual", "bredr", "le"}:
            return u.inv(tid, "bad_mode")
        issues = []
        if pm not in {"device", "network/on"}:
            issues.append("privacy_off")
        if "DiscoverableTimeout" not in g:
            issues.append("discov_unbounded")
        else:
            dv = u.csv_int(g["DiscoverableTimeout"], 0, 86400)
            if dv is None:
                return u.inv(tid, "bad_timeout")
            if dv < 1 or dv > 180:
                issues.append("discov_unbounded")
        if "PairableTimeout" not in g:
            issues.append("pair_unbounded")
        else:
            pv = u.csv_int(g["PairableTimeout"], 0, 86400)
            if pv is None:
                return u.inv(tid, "bad_timeout")
            if pv < 1 or pv > 180:
                issues.append("pair_unbounded")
        if p.get("AutoEnable", "false").lower() == "true":
            issues.append("auto_enable_on")
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "sections_count": len(cfg),
            "privacy_mode": pm,
            "controller_mode": cm,
            "findings": issues,
            "bluez_hardened": not issues,
        }

    def fn_check_core_tri(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["dumps_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        freq = {}
        mb_sum = 0
        n_d = 0
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 3 or not cols[0] or not cols[1] or not u.digits(cols[2]):
                return u.inv(tid, "bad_input")
            sz = int(cols[2])
            if sz < 1 or sz > 50000:
                return u.inv(tid, "bad_input")
            freq[cols[0]] = freq.get(cols[0], 0) + 1
            mb_sum += sz
            n_d += 1
        if n_d == 0:
            return u.inv(tid, "bad_input")
        q, r = divmod(mb_sum, n_d)
        avg_mb = q + 1 if 2 * r > n_d or (2 * r == n_d and (q & 1)) else q
        rep_bins = sorted(k for k in freq if freq[k] >= 2)
        return {
            "task_id": tid,
            "status": "valid",
            "dump_count": n_d,
            "unique_bins": len(freq),
            "recurring_bins": rep_bins,
            "total_mb": mb_sum,
            "avg_dump_mb": avg_mb,
            "storage_alert": mb_sum >= 2048,
        }
    def fn_check_luks_lint(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["vols_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        n_v = 0
        n_mu = 0
        n_na = 0
        iss = set()
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 4 or not cols[0] or not cols[1] or cols[2] not in ("argon2id", "argon2i", "pbkdf2") or not cols[3]:
                return u.inv(tid, "bad_input")
            n_v += 1
            if not cols[1].startswith("UUID="):
                n_mu += 1
                iss.add("non_uuid_source")
            if cols[2] != "argon2id":
                n_na += 1
                iss.add("weak_kdf")
            olist = [o.strip() for o in cols[3].split(",") if o.strip()]
            if "luks" not in olist:
                iss.add("missing_luks_opt")
        if n_v == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(iss)
        return {
            "task_id": tid,
            "status": "valid",
            "vol_count": n_v,
            "missing_uuid": n_mu,
            "non_argon2id": n_na,
            "findings": out_f,
            "luks_hardened": not out_f,
        }
    def fn_check_cups_acl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["cupsd_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        lst = []
        exp = []
        brw = False
        blocks = {}
        in_loc = None
        for row in txt.split("|"):
            line = row.strip()
            if not line or line[0] == "#":
                continue
            if line.startswith("<Location ") and line.endswith(">"):
                if in_loc is not None:
                    return u.inv(tid, "bad_syntax")
                path = line[len("<Location "):-1].strip()
                if not path:
                    return u.inv(tid, "bad_syntax")
                in_loc = path
                blocks.setdefault(path, [])
            elif line == "</Location>":
                if in_loc is None:
                    return u.inv(tid, "bad_syntax")
                in_loc = None
            elif in_loc is not None:
                blocks[in_loc].append(line)
            else:
                toks = line.split(None, 1)
                if len(toks) != 2:
                    return u.inv(tid, "bad_syntax")
                op, val = toks[0].lower(), toks[1].strip()
                if op == "listen":
                    lst.append(val)
                    is_loc = val.startswith(("localhost:", "127.0.0.1:", "[::1]:", "/"))
                    if not is_loc:
                        exp.append(val)
                elif op == "port":
                    lst.append("*:" + val)
                    exp.append("*:" + val)
                elif op == "browsing":
                    if val.lower() == "on":
                        brw = True
                    elif val.lower() != "off":
                        return u.inv(tid, "bad_syntax")
        if in_loc is not None or len(lst) == 0:
            return u.inv(tid, "bad_syntax")
        errs = []
        if len(exp) > 0:
            errs.append("exposed_listener")
        if brw:
            errs.append("browsing_enabled")
        adm = False
        if "/admin" not in blocks:
            errs.append("missing_admin_acl")
        else:
            req_ok = any(x.lower().startswith("require ") for x in blocks["/admin"])
            open_all = any(x.lower() in ("allow all", "allow from all") for x in blocks["/admin"])
            if not req_ok:
                errs.append("admin_no_auth")
            if open_all:
                errs.append("admin_allow_all")
            adm = req_ok and (not open_all)
        errs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "listener_count": len(lst),
            "exposed_listeners": sorted(exp),
            "browsing_on": brw,
            "admin_auth_ok": adm,
            "findings": errs,
            "cupsd_safe": len(errs) == 0,
        }

    def fn_check_deb_ctrl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["ctrl_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        ok_lic = ("MIT", "Apache-2.0", "GPL-2+", "GPL-3+", "BSD-3-Clause", "ISC")
        n_s = 0
        n_dg = 0
        n_pe = 0
        iss = set()
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 4 or any(not x for x in cols):
                return u.inv(tid, "bad_input")
            vp = cols[3].split(".")
            if len(vp) != 3 or not all(u.digits(x) for x in vp):
                return u.inv(tid, "bad_input")
            ver_t = (int(vp[0]), int(vp[1]), int(vp[2]))
            n_s += 1
            if cols[2] not in ok_lic:
                n_dg += 1
                iss.add("non_dep5_license")
            if ver_t < (4, 6, 0):
                n_pe += 1
                iss.add("outdated_standards_ver")
        if n_s == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(iss)
        return {
            "task_id": tid,
            "status": "valid",
            "stanza_count": n_s,
            "dep5_gaps": n_dg,
            "policy_errs": n_pe,
            "findings": out_f,
            "debian_clean": not out_f,
        }
    CHECK_FNS = {
        "sec-linux-bluetooth-mainconf": fn_check_bt_main,
        "sec-linux-coredumpctl-triage": fn_check_core_tri,
        "sec-linux-crypttab-luks-lint": fn_check_luks_lint,
        "sec-linux-cups-printers-conf": fn_check_cups_acl,
        "sec-linux-debian-control-lint": fn_check_deb_ctrl,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "eth_wol": "sec-linux-ethtool-wol-audit",
        "ime_env": "sec-linux-fcitx-ibus-env",
        "fp_perm": "sec-linux-flatpak-perm-audit",
        "fwupd_efi": "sec-linux-fwupd-uefi-audit",
        "dconf_diff": "sec-linux-gnome-dconf-diff",
    }

    def fn_check_eth_wol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["nics_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        n_c = 0
        n_w = 0
        n_o = 0
        iss = set()
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 4 or not cols[0] or cols[1] not in ("d", "g", "p", "u", "m", "b") or cols[2] not in ("on", "off") or cols[3] not in ("on", "off"):
                return u.inv(tid, "bad_input")
            n_c += 1
            if cols[1] != "d":
                n_w += 1
                iss.add("wol_enabled")
            if cols[2] == "on" and cols[3] == "on":
                n_o += 1
            else:
                iss.add("offload_disabled")
        if n_c == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(iss)
        return {
            "task_id": tid,
            "status": "valid",
            "nic_count": n_c,
            "wol_enabled_nics": n_w,
            "offload_ok_count": n_o,
            "findings": out_f,
            "nic_hardened": not out_f,
        }
    def fn_check_ime_env(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["env_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        watch = ("GTK_IM_MODULE", "QT_IM_MODULE", "XMODIFIERS")
        n_v = 0
        n_im = 0
        fc = False
        ib = False
        for row in txt.split("|"):
            eq = row.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = row[:eq].strip(), row[eq + 1:].strip()
            if not kk or not vv:
                return u.inv(tid, "bad_input")
            n_v += 1
            if kk in watch:
                n_im += 1
                lo = vv.lower()
                if "fcitx" in lo:
                    fc = True
                if "ibus" in lo:
                    ib = True
        if n_v == 0:
            return u.inv(tid, "bad_input")
        both = fc and ib
        return {
            "task_id": tid,
            "status": "valid",
            "var_count": n_v,
            "ime_var_count": n_im,
            "dual_ime_conflict": both,
            "findings": ["dual_ime_conflict"] if both else [],
            "ime_clean": not both,
        }
    def fn_check_fp_perm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["apps_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        bad_toks = {"filesystem=host": "host_fs", "socket=x11": "x11_socket", "device=all": "all_devices"}
        n_a = 0
        bad_apps = set()
        iss = set()
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 2 or not cols[0] or not cols[1]:
                return u.inv(tid, "bad_input")
            n_a += 1
            for tk in cols[1].split(","):
                t = tk.strip().lower()
                if t in bad_toks:
                    iss.add(bad_toks[t])
                    bad_apps.add(cols[0])
        if n_a == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(iss)
        return {
            "task_id": tid,
            "status": "valid",
            "app_count": n_a,
            "risky_apps": sorted(bad_apps),
            "findings": out_f,
            "sandbox_tight": not out_f,
        }
    def fn_check_fwupd_efi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["fw_raw"], 220)
        free_mb = u.int_in(d["esp_free_mb"], 0, 100000)
        if txt is None or free_mb is None:
            return u.inv(tid, "bad_input")
        n_u = 0
        n_c = 0
        req_mb = 0
        for row in txt.split("|"):
            cols = [x.strip() for x in row.split(";")]
            if len(cols) != 3 or not cols[0] or cols[1] not in ("low", "medium", "high", "critical") or not u.digits(cols[2]):
                return u.inv(tid, "bad_input")
            sz = int(cols[2])
            if sz < 1 or sz > 4096:
                return u.inv(tid, "bad_input")
            n_u += 1
            req_mb += sz
            if cols[1] == "critical":
                n_c += 1
        if n_u == 0:
            return u.inv(tid, "bad_input")
        rem = free_mb - req_mb
        return {
            "task_id": tid,
            "status": "valid",
            "update_count": n_u,
            "crit_updates": n_c,
            "esp_need_mb": req_mb,
            "esp_headroom_mb": rem,
            "can_stage_updates": rem >= 32,
            "needs_urgent_flash": n_c > 0,
        }
    def fn_check_dconf_diff(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        bt = u.str_id(d["before_raw"], 220)
        at = u.str_id(d["after_raw"], 220)
        if bt is None or at is None:
            return u.inv(tid, "bad_input")
        def load_map(raw_s):
            mp = {}
            for row in raw_s.split("|"):
                eq = row.find("=")
                if eq <= 0:
                    return None
                kk, vv = row[:eq].strip(), row[eq + 1:].strip()
                if not kk.startswith("/") or not vv or kk in mp:
                    return None
                mp[kk] = vv
            return mp if mp else None
        m0 = load_map(bt)
        m1 = load_map(at)
        if m0 is None or m1 is None:
            return u.inv(tid, "bad_input")
        diffs = []
        n_add = 0
        n_rem = 0
        n_chg = 0
        for key in sorted(set(m0) | set(m1)):
            if key not in m0:
                n_add += 1
                diffs.append("+ " + key + "=" + m1[key])
            elif key not in m1:
                n_rem += 1
                diffs.append("- " + key + "=" + m0[key])
            elif m0[key] != m1[key]:
                n_chg += 1
                diffs.append("~ " + key + "=" + m0[key] + "->" + m1[key])
        return {
            "task_id": tid,
            "status": "valid",
            "added_count": n_add,
            "removed_count": n_rem,
            "changed_count": n_chg,
            "diff_lines": diffs,
            "diff_reproducible": len(diffs) > 0,
        }
    CHECK_FNS = {
        "sec-linux-ethtool-wol-audit": fn_check_eth_wol,
        "sec-linux-fcitx-ibus-env": fn_check_ime_env,
        "sec-linux-flatpak-perm-audit": fn_check_fp_perm,
        "sec-linux-fwupd-uefi-audit": fn_check_fwupd_efi,
        "sec-linux-gnome-dconf-diff": fn_check_dconf_diff,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Debian/Ubuntu repo pinning rules to valid /etc/apt/preferences.d file": "apt-pin-preferences-gen",
  "Installed brew formulae/casks to categorized, comment-annotated Brewfile": "brewfile-bundle-audit",
  "Linux serif/sans/mono font fallback list to valid fonts.conf XML": "fontconfig-alias-xml",
  "blkid/lsblk output + mount spec to UUID-safe /etc/fstab lines": "fstab-entry-validate",
  "Messy /etc/hosts file to deduplicated, RFC-1123-valid hosts file": "hosts-file-dedupe-lint",
  "system_profiler/upower battery report to cycle & wear-pct JSON": "laptop-battery-health",
  "macOS dotfiles defaults-write script to domain/type/value lint": "macos-defaults-audit",
  "lpoptions/CUPS printer queue dump to default duplex/paper/IPP audit": "printer-cups-ppd-audit",
  "Linux AppArmor profile to syntax, abstraction & glob audit": "sec-linux-apparmor-profile",
  "Kernel ACPI & thermal dmesg dump to throttle & BIOS error card": "sec-linux-backlight-acpi-log",
  "BlueZ /etc/bluetooth/main.conf to privacy & mode lint": "sec-linux-bluetooth-mainconf",
  "coredumpctl list --json dump to recurring crash & size card": "sec-linux-coredumpctl-triage",
  "/etc/crypttab + cryptsetup luksDump to UUID & Argon2id audit": "sec-linux-crypttab-luks-lint",
  "CUPS /etc/cups/cupsd.conf to localhost & admin ACL audit": "sec-linux-cups-printers-conf",
  "Debian debian/control & copyright to DEP-5 & policy lint": "sec-linux-debian-control-lint",
  "Desktop NIC ethtool settings to Wake-on-LAN & offload audit": "sec-linux-ethtool-wol-audit",
  "Wayland/X11 session env to Fcitx5/IBus IME conflict audit": "sec-linux-fcitx-ibus-env",
  "flatpak info --show-permissions dump to sandbox permission audit": "sec-linux-flatpak-perm-audit",
  "fwupdmgr get-updates --json to critical firmware & ESP audit": "sec-linux-fwupd-uefi-audit",
  "GNOME dconf dump before/after to clean reproducible settings": "sec-linux-gnome-dconf-diff"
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
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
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
