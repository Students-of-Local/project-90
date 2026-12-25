#!/usr/bin/env python3
"""Clean-room independent verifier for sec-linux-grub-theme-efi."""
from __future__ import annotations
import re
from datetime import date
import json
import math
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
  "sec-linux-grub-theme-efi": "sec-linux-grub-theme-efi",
  "sec-linux-hyprland-conf-lint": "sec-linux-hyprland-conf-lint",
  "sec-linux-kde-kglobalshortcut": "sec-linux-kde-kglobalshortcut",
  "sec-linux-md-btrfs-scrub-cron": "sec-linux-md-btrfs-scrub-cron",
  "sec-linux-nix-store-gc-plan": "sec-linux-nix-store-gc-plan",
  "sec-linux-pacman-pacnew-audit": "sec-linux-pacman-pacnew-audit",
  "sec-linux-pci-iommu-groups": "sec-linux-pci-iommu-groups",
  "sec-linux-pipewire-wp-conf": "sec-linux-pipewire-wp-conf",
  "sec-linux-polkit-rules-lint": "sec-linux-polkit-rules-lint",
  "sec-linux-rpm-spec-lint": "sec-linux-rpm-spec-lint",
  "sec-linux-selinux-avc-triage": "sec-linux-selinux-avc-triage",
  "sec-linux-sensors-thermal-parse": "sec-linux-sensors-thermal-parse",
  "sec-linux-snap-apparmor-audit": "sec-linux-snap-apparmor-audit",
  "sec-linux-swap-zram-calc": "sec-linux-swap-zram-calc",
  "sec-linux-sway-i3-config-lint": "sec-linux-sway-i3-config-lint",
  "sec-linux-systemd-boot-entry": "sec-linux-systemd-boot-entry",
  "sec-linux-systemd-user-units": "sec-linux-systemd-user-units",
  "sec-linux-tlp-powertop-audit": "sec-linux-tlp-powertop-audit",
  "sec-linux-udev-hwdb-lint": "sec-linux-udev-hwdb-lint",
  "sec-linux-waybar-jsonc-lint": "sec-linux-waybar-jsonc-lint"
}
REQ_FIELDS = {
  "sec-linux-grub-theme-efi": [
    "boot_ents",
    "orphans",
    "esp_free_mb"
  ],
  "sec-linux-hyprland-conf-lint": [
    "hypr_raw"
  ],
  "sec-linux-kde-kglobalshortcut": [
    "kde_ini"
  ],
  "sec-linux-md-btrfs-scrub-cron": [
    "scrub_hr",
    "trim_hr",
    "dur_hrs"
  ],
  "sec-linux-nix-store-gc-plan": [
    "gc_roots",
    "stale_roots",
    "reclaim_gb"
  ],
  "sec-linux-pacman-pacnew-audit": [
    "pacnews",
    "sec_files",
    "merged_n"
  ],
  "sec-linux-pci-iommu-groups": [
    "gpu_devs",
    "peer_devs",
    "acs_ok"
  ],
  "sec-linux-pipewire-wp-conf": [
    "rate_hz",
    "quantum",
    "min_quant"
  ],
  "sec-linux-polkit-rules-lint": [
    "rules",
    "yes_grants",
    "unscoped"
  ],
  "sec-linux-rpm-spec-lint": [
    "files_n",
    "spdx_ok",
    "unpackaged"
  ],
  "sec-linux-selinux-avc-triage": [
    "denials",
    "bool_fixes",
    "label_fixes"
  ],
  "sec-linux-sensors-thermal-parse": [
    "temp_c",
    "crit_c",
    "fan_rpm"
  ],
  "sec-linux-snap-apparmor-audit": [
    "plugs",
    "classic_n",
    "risky_plugs"
  ],
  "sec-linux-swap-zram-calc": [
    "ram_gb",
    "hib_need",
    "zram_pct"
  ],
  "sec-linux-sway-i3-config-lint": [
    "binds",
    "collisions",
    "bad_rules"
  ],
  "sec-linux-systemd-boot-entry": [
    "entries_raw"
  ],
  "sec-linux-systemd-user-units": [
    "units_raw"
  ],
  "sec-linux-tlp-powertop-audit": [
    "tlp_conf"
  ],
  "sec-linux-udev-hwdb-lint": [
    "hwdb_raw"
  ],
  "sec-linux-waybar-jsonc-lint": [
    "modules_csv",
    "css_selectors"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-linux-grub-theme-efi": [
    "boot_ents",
    "esp_free_mb",
    "orphans"
  ],
  "sec-linux-hyprland-conf-lint": [
    "hypr_raw"
  ],
  "sec-linux-kde-kglobalshortcut": [
    "kde_ini"
  ],
  "sec-linux-md-btrfs-scrub-cron": [
    "dur_hrs",
    "scrub_hr",
    "timers_raw",
    "trim_hr"
  ],
  "sec-linux-nix-store-gc-plan": [
    "gc_roots",
    "reclaim_gb",
    "stale_roots"
  ],
  "sec-linux-pacman-pacnew-audit": [
    "merged_n",
    "pacnews",
    "sec_files"
  ],
  "sec-linux-pci-iommu-groups": [
    "acs_ok",
    "gpu_devs",
    "peer_devs"
  ],
  "sec-linux-pipewire-wp-conf": [
    "min_quant",
    "quantum",
    "rate_hz"
  ],
  "sec-linux-polkit-rules-lint": [
    "rules",
    "rules_raw",
    "unscoped",
    "yes_grants"
  ],
  "sec-linux-rpm-spec-lint": [
    "files_n",
    "spec_raw",
    "spdx_ok",
    "unpackaged"
  ],
  "sec-linux-selinux-avc-triage": [
    "bool_fixes",
    "denials",
    "label_fixes"
  ],
  "sec-linux-sensors-thermal-parse": [
    "crit_c",
    "fan_rpm",
    "sensors_raw",
    "temp_c"
  ],
  "sec-linux-snap-apparmor-audit": [
    "classic_n",
    "plugs",
    "risky_plugs"
  ],
  "sec-linux-swap-zram-calc": [
    "hib_need",
    "ram_gb",
    "zram_pct"
  ],
  "sec-linux-sway-i3-config-lint": [
    "bad_rules",
    "binds",
    "collisions",
    "wm_raw"
  ],
  "sec-linux-systemd-boot-entry": [
    "entries_raw"
  ],
  "sec-linux-systemd-user-units": [
    "units_raw"
  ],
  "sec-linux-tlp-powertop-audit": [
    "tlp_conf"
  ],
  "sec-linux-udev-hwdb-lint": [
    "hwdb_raw"
  ],
  "sec-linux-waybar-jsonc-lint": [
    "css_selectors",
    "modules_csv"
  ]
}.items()}
CSV_MODES = {}
RAW_FIELDS = {
    "sec-linux-md-btrfs-scrub-cron": "timers_raw",
    "sec-linux-polkit-rules-lint": "rules_raw",
    "sec-linux-rpm-spec-lint": "spec_raw",
    "sec-linux-sensors-thermal-parse": "sensors_raw",
    "sec-linux-sway-i3-config-lint": "wm_raw",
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
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    raw_f = RAW_FIELDS.get(tid)
    if raw_f is not None:
        if raw_f in payload:
            if ks & set(req):
                return _H.inv(tid, "bad_shape")
            if payload[raw_f] is None:
                return _H.need(tid, [raw_f])
            return None
        miss = [k for k in req if k not in payload or payload[k] is None]
        return _H.need(tid, miss) if miss else None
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
        "grub_efi": "sec-linux-grub-theme-efi",
        "hypr_conf": "sec-linux-hyprland-conf-lint",
        "kde_short": "sec-linux-kde-kglobalshortcut",
        "scrub_cron": "sec-linux-md-btrfs-scrub-cron",
        "nix_gc": "sec-linux-nix-store-gc-plan",
    }

    def fn_check_grub_efi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["boot_ents"], 1, 500)
        orp = u.int_in(d["orphans"], 0, 500)
        sp = u.int_in(d["esp_free_mb"], 0, 100000)
        if any(v is None for v in (tot, orp, sp)) or orp > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        live = tot - orp
        bps = rhe(live * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "active_entries": live,
            "active_bps": bps,
            "efi_healthy": (orp == 0) and (sp >= 100),
        }

    def fn_check_hypr_conf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cfg = u.str_id(d["hypr_raw"], 220)
        if cfg is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in cfg.split("|") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_conf")
        mc = bm = bc = db = 0
        chords = set()
        for row in rows:
            eq = row.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_conf")
            key, val = row[:eq].strip(), row[eq + 1:].strip()
            if key == "monitor":
                mc += 1
                f = [x.strip() for x in val.split(",")]
                ok = False
                if len(f) == 4 and f[0]:
                    m_ok = f[1] in ("preferred", "highres", "disable")
                    if not m_ok and "x" in f[1]:
                        xy = f[1].split("@")[0].split("x")
                        m_ok = len(xy) == 2 and u.digits(xy[0]) and u.digits(xy[1])
                    p_ok = f[2] == "auto" or (len(f[2].split("x")) == 2 and all(u.digits(z) for z in f[2].split("x")))
                    s_ok = f[3] == "auto" or (bool(f[3]) and all(c in "0123456789." for c in f[3]))
                    ok = m_ok and p_ok and s_ok
                if not ok:
                    bm += 1
            elif key in ("bind", "bindm", "binde"):
                f = [x.strip() for x in val.split(",")]
                if len(f) < 3 or not f[1] or not f[2]:
                    return u.inv(tid, "bad_conf")
                bc += 1
                sig = key + "|" + f[0].upper() + "|" + f[1].upper()
                if sig in chords:
                    db += 1
                else:
                    chords.add(sig)
            else:
                return u.inv(tid, "bad_conf")
        if bc == 0:
            return u.inv(tid, "bad_conf")
        ok_b = bc - db
        q, r = divmod(ok_b * 10000, bc)
        bps = q + 1 if 2 * r > bc or (2 * r == bc and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "monitor_count": mc,
            "bad_mons": bm,
            "bind_count": bc,
            "dup_binds": db,
            "clean_bps": bps,
            "hypr_valid": (db == 0) and (bm == 0),
        }

    def fn_check_kde_short(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ini = u.str_id(d["kde_ini"], 220)
        if ini is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in ini.split("|") if r.strip()]
        if not rows or rows[0][:4] != "sec=" or not rows[0][4:].strip():
            return u.inv(tid, "bad_ini")
        n = cf = orp = 0
        used = set()
        for row in rows:
            if row[:4] == "sec=":
                if not row[4:].strip():
                    return u.inv(tid, "bad_ini")
                continue
            eq = row.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_ini")
            p = [x.strip() for x in row[eq + 1:].split(",")]
            if len(p) != 3:
                return u.inv(tid, "bad_ini")
            n += 1
            if p[2] == "":
                orp += 1
            if p[0] != "none":
                ch = p[0].lower()
                if ch in used:
                    cf += 1
                else:
                    used.add(ch)
        if n == 0:
            return u.inv(tid, "bad_ini")
        good = n - cf - orp
        if good < 0:
            good = 0
        q, r = divmod(good * 10000, n)
        bps = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "chords": n,
            "conflicts": cf,
            "orphan_acts": orp,
            "valid_chords": good,
            "valid_bps": bps,
            "kde_shortcuts_ok": (cf == 0) and (orp == 0),
        }

    def fn_check_scrub_cron(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if "timers_raw" in d:
            raw = u.str_id(d["timers_raw"], 300)
            if raw is None:
                return u.inv(tid, "bad_input")
            recs = {}
            for part in raw.split("|"):
                seg = part.strip()
                if not seg:
                    continue
                if "=" not in seg:
                    return u.inv(tid, "bad_input")
                k, v = seg.split("=", 1)
                k, v = k.strip(), v.strip()
                if k not in ("scrub", "trim", "dur") or k in recs or not v:
                    return u.inv(tid, "bad_input")
                recs[k] = v
            if set(recs.keys()) != {"scrub", "trim", "dur"}:
                return u.inv(tid, "bad_input")

            def _cron_hour(expr):
                fs = expr.split()
                if len(fs) != 5:
                    return None
                f0, f1, f2, f3, f4 = fs
                if f0 != "*" and not (u.digits(f0) and int(f0) <= 59):
                    return None
                if not (u.digits(f1) and int(f1) <= 23):
                    return None
                if f2 != "*" and not (u.digits(f2) and 1 <= int(f2) <= 31):
                    return None
                if f3 != "*" and not (u.digits(f3) and 1 <= int(f3) <= 12):
                    return None
                if f4 != "*" and not (u.digits(f4) and int(f4) <= 7):
                    return None
                return int(f1)

            s_h = _cron_hour(recs["scrub"])
            t_h = _cron_hour(recs["trim"])
            dur = u.csv_int(recs["dur"], 1, 12)
            if s_h is None or t_h is None or dur is None:
                return u.inv(tid, "bad_input")
            d1 = s_h - t_h if s_h >= t_h else t_h - s_h
            d2 = 24 - d1
            sep = d1 if d1 < d2 else d2
            clash = sep < dur
            return {
                "task_id": tid,
                "status": "valid",
                "hour_gap": sep,
                "schedule_overlap": clash,
                "timers_safe": not clash,
            }
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        s_h = u.int_in(d["scrub_hr"], 0, 23)
        t_h = u.int_in(d["trim_hr"], 0, 23)
        dur = u.int_in(d["dur_hrs"], 1, 12)
        if any(v is None for v in (s_h, t_h, dur)):
            return u.inv(tid, "bad_input")
        d1 = s_h - t_h if s_h >= t_h else t_h - s_h
        d2 = 24 - d1
        sep = d1 if d1 < d2 else d2
        clash = sep < dur
        return {
            "task_id": tid,
            "status": "valid",
            "hour_gap": sep,
            "schedule_overlap": clash,
            "timers_safe": not clash,
        }

    def fn_check_nix_gc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["gc_roots"], 1, 100000)
        stl = u.int_in(d["stale_roots"], 0, 100000)
        rec = u.int_in(d["reclaim_gb"], 0, 100000)
        if any(v is None for v in (tot, stl, rec)) or stl > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        kept = tot - stl
        bps = rhe(stl * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "live_roots": kept,
            "stale_bps": bps,
            "gc_recommended": (stl >= 1) and (rec >= 5),
        }

    CHECK_FNS = {
        "sec-linux-grub-theme-efi": fn_check_grub_efi,
        "sec-linux-hyprland-conf-lint": fn_check_hypr_conf,
        "sec-linux-kde-kglobalshortcut": fn_check_kde_short,
        "sec-linux-md-btrfs-scrub-cron": fn_check_scrub_cron,
        "sec-linux-nix-store-gc-plan": fn_check_nix_gc,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "pacnew_aud": "sec-linux-pacman-pacnew-audit",
        "pci_iommu": "sec-linux-pci-iommu-groups",
        "pipewire_wp": "sec-linux-pipewire-wp-conf",
        "polkit_js": "sec-linux-polkit-rules-lint",
        "rpm_spec": "sec-linux-rpm-spec-lint",
    }

    def fn_check_pacnew_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["pacnews"], 1, 5000)
        sec = u.int_in(d["sec_files"], 0, 5000)
        mrg = u.int_in(d["merged_n"], 0, 5000)
        if any(v is None for v in (tot, sec, mrg)) or sec > tot or mrg > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - mrg
        bps = rhe(mrg * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_merges": rem,
            "merged_bps": bps,
            "urgent_sec_merge": (sec >= 1) and (rem >= 1),
        }

    def fn_check_pci_iommu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        gpu = u.int_in(d["gpu_devs"], 1, 16)
        prs = u.int_in(d["peer_devs"], 0, 64)
        acs = u.int_in(d["acs_ok"], 0, 1)
        if any(v is None for v in (gpu, prs, acs)):
            return u.inv(tid, "bad_input")
        tot = gpu + prs
        iso = (prs == 0) and (acs == 1)
        patch = (prs > 0) and (acs == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "group_members": tot,
            "vfio_isolated": iso,
            "needs_acs_patch": patch,
        }

    def fn_check_pipewire_wp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        hz = u.int_in(d["rate_hz"], 8000, 384000)
        qn = u.int_in(d["quantum"], 16, 8192)
        mn = u.int_in(d["min_quant"], 16, 8192)
        if any(v is None for v in (hz, qn, mn)) or mn > qn:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        us = rhe(qn * 1000000, hz)
        p2 = (qn & (qn - 1)) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "latency_us": us,
            "quantum_pow2": p2,
            "pipewire_ok": p2 and (us <= 22000),
        }

    def fn_check_polkit_js(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if "rules_raw" in d:
            raw = u.str_id(d["rules_raw"], 1200)
            if raw is None:
                return u.inv(tid, "bad_input")
            chunks = [c.strip() for c in raw.split("|") if c.strip()]
            if not chunks or len(chunks) > 5000:
                return u.inv(tid, "bad_input")
            tot = len(chunks)
            yes_n = 0
            uns_n = 0
            for ch in chunks:
                if "addRule(" not in ch or "{" not in ch or ch.count("{") != ch.count("}"):
                    return u.inv(tid, "bad_input")
                if "Result.YES" in ch or 'return "yes"' in ch or "return 'yes'" in ch:
                    yes_n += 1
                scoped = ("action.id" in ch) and (("==" in ch) or ("===" in ch))
                if not scoped:
                    uns_n += 1
            if yes_n > tot or uns_n > tot:
                return u.inv(tid, "bad_input")
            rsk = yes_n + uns_n
            ok_n = tot - rsk if tot > rsk else 0
            bps = u.div_he(ok_n * 10000, tot)
            return {
                "task_id": tid,
                "status": "valid",
                "polkit_risks": rsk,
                "safe_bps": bps,
                "polkit_hardened": rsk == 0,
            }
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["rules"], 1, 5000)
        yes_n = u.int_in(d["yes_grants"], 0, 5000)
        uns_n = u.int_in(d["unscoped"], 0, 5000)
        if any(v is None for v in (tot, yes_n, uns_n)) or yes_n > tot or uns_n > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rsk = yes_n + uns_n
        ok_n = tot - rsk if tot > rsk else 0
        bps = rhe(ok_n * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "polkit_risks": rsk,
            "safe_bps": bps,
            "polkit_hardened": rsk == 0,
        }

    def fn_check_rpm_spec(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if "spec_raw" in d:
            raw = u.str_id(d["spec_raw"], 1600)
            if raw is None:
                return u.inv(tid, "bad_input")
            lines = [x.strip() for x in raw.split("|") if x.strip()]
            if not lines:
                return u.inv(tid, "bad_input")
            has_name = False
            has_files = False
            lic_s = None
            files = []
            excl = []
            excl_set = set()
            for ln in lines:
                if ln.startswith("Name:"):
                    if has_name:
                        return u.inv(tid, "bad_input")
                    if not ln[5:].strip():
                        return u.inv(tid, "bad_input")
                    has_name = True
                elif ln.startswith("License:"):
                    if lic_s is not None:
                        return u.inv(tid, "bad_input")
                    lic_s = ln[8:].strip()
                    if not lic_s:
                        return u.inv(tid, "bad_input")
                elif ln == "%files":
                    if has_files:
                        return u.inv(tid, "bad_input")
                    has_files = True
                elif ln.startswith("%exclude"):
                    if not has_files:
                        return u.inv(tid, "bad_input")
                    pth = ln[8:].strip()
                    if not pth.startswith("/"):
                        return u.inv(tid, "bad_input")
                    if pth in excl_set:
                        return u.inv(tid, "bad_input")
                    excl_set.add(pth)
                    excl.append(pth)
                elif ln.startswith("/"):
                    if not has_files:
                        return u.inv(tid, "bad_input")
                    files.append(ln)
                else:
                    return u.inv(tid, "bad_input")
            if lic_s is None or not has_name or not has_files or not files:
                return u.inv(tid, "bad_input")
            if len(excl) > len(files):
                return u.inv(tid, "bad_input")
            for pth in excl:
                if pth not in files:
                    return u.inv(tid, "bad_input")
            depth = 0
            for ch in lic_s:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth < 0:
                        return u.inv(tid, "bad_input")
            if depth != 0:
                return u.inv(tid, "bad_input")
            toks = lic_s.replace("(", " ( ").replace(")", " ) ").split()
            ids = 0
            bad_ids = ("unknown", "none", "noassertion", "n/a", "proprietary", "custom", "other")
            for tk in toks:
                if tk in ("(", ")") or tk in ("AND", "OR", "WITH"):
                    continue
                if tk.lower() in bad_ids:
                    continue
                okc = bool(tk)
                for ch in tk:
                    if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch in ".-+"):
                        okc = False
                        break
                if okc and (("a" <= tk[0] <= "z") or ("A" <= tk[0] <= "Z")):
                    ids += 1
            spdx_ok = ids > 0 and not any(tk.lower() in bad_ids for tk in toks)
            tot = len(files)
            unp = len(excl)
            pkg = tot - unp
            bps = u.div_he(pkg * 10000, tot)
            return {
                "task_id": tid,
                "status": "valid",
                "packaged_files": pkg,
                "packaged_bps": bps,
                "rpm_spec_clean": spdx_ok and unp == 0,
            }
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["files_n"], 1, 100000)
        lic = u.int_in(d["spdx_ok"], 0, 1)
        unp = u.int_in(d["unpackaged"], 0, 100000)
        if any(v is None for v in (tot, lic, unp)) or unp > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        pkg = tot - unp
        bps = rhe(pkg * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "packaged_files": pkg,
            "packaged_bps": bps,
            "rpm_spec_clean": (lic == 1) and (unp == 0),
        }

    CHECK_FNS = {
        "sec-linux-pacman-pacnew-audit": fn_check_pacnew_aud,
        "sec-linux-pci-iommu-groups": fn_check_pci_iommu,
        "sec-linux-pipewire-wp-conf": fn_check_pipewire_wp,
        "sec-linux-polkit-rules-lint": fn_check_polkit_js,
        "sec-linux-rpm-spec-lint": fn_check_rpm_spec,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "selinux_avc": "sec-linux-selinux-avc-triage",
        "therm_sens": "sec-linux-sensors-thermal-parse",
        "snap_aa": "sec-linux-snap-apparmor-audit",
        "zram_calc": "sec-linux-swap-zram-calc",
        "sway_lint": "sec-linux-sway-i3-config-lint",
    }

    def fn_check_selinux_avc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["denials"], 1, 100000)
        b_n = u.int_in(d["bool_fixes"], 0, 100000)
        l_n = u.int_in(d["label_fixes"], 0, 100000)
        if any(v is None for v in (tot, b_n, l_n)) or b_n + l_n > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        rem = tot - (b_n + l_n)
        bps = rhe((b_n + l_n) * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "custom_policy_needed": rem,
            "triaged_bps": bps,
            "avc_resolvable": rem == 0,
        }

    def fn_check_therm_sens(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if "sensors_raw" in d:
            raw = u.str_id(d["sensors_raw"], 2000)
            if raw is None:
                return u.inv(tid, "bad_input")
            try:
                obj = u.loads(raw)
            except Exception:
                return u.inv(tid, "bad_input")
            if type(obj) is not dict:
                return u.inv(tid, "bad_input")
            found = {}
            queue = [obj]
            qi = 0
            bad = False
            while qi < len(queue) and not bad:
                node = queue[qi]
                qi += 1
                for k, v in node.items():
                    if type(k) is not str:
                        continue
                    kl = k.lower()
                    if "crit" in kl and ("temp" in kl or kl.endswith("_crit") or kl == "crit_c"):
                        mk = "crit_c"
                    elif "temp" in kl and (kl.endswith("_input") or kl in ("temp_c", "temp")):
                        mk = "temp_c"
                    elif "fan" in kl and (kl.endswith("_input") or kl in ("fan_rpm", "fan")):
                        mk = "fan_rpm"
                    else:
                        mk = None
                    if type(v) is dict:
                        if mk is not None:
                            bad = True
                            break
                        queue.append(v)
                        continue
                    if mk is None:
                        continue
                    if type(v) is bool or (type(v) is not int and type(v) is not float):
                        bad = True
                        break
                    if type(v) is float:
                        if not math.isfinite(v) or v != v or int(v) != v:
                            bad = True
                            break
                        val = int(v)
                    else:
                        val = v
                    if mk not in found:
                        found[mk] = val
            if bad or len(found) != 3:
                return u.inv(tid, "bad_input")
            cur = u.int_in(found["temp_c"], 0, 150)
            lim = u.int_in(found["crit_c"], 40, 150)
            rpm = u.int_in(found["fan_rpm"], 0, 20000)
            if cur is None or lim is None or rpm is None:
                return u.inv(tid, "bad_input")
            mrg = lim - cur
            stl = (cur >= 70) and (rpm == 0)
            alr = (mrg <= 10) or stl
            return {
                "task_id": tid,
                "status": "valid",
                "thermal_margin_c": mrg,
                "fan_stall": stl,
                "thermal_alarm": alr,
            }
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cur = u.int_in(d["temp_c"], 0, 150)
        lim = u.int_in(d["crit_c"], 40, 150)
        rpm = u.int_in(d["fan_rpm"], 0, 20000)
        if any(v is None for v in (cur, lim, rpm)):
            return u.inv(tid, "bad_input")
        mrg = lim - cur
        stl = (cur >= 70) and (rpm == 0)
        alr = (mrg <= 10) or stl
        return {
            "task_id": tid,
            "status": "valid",
            "thermal_margin_c": mrg,
            "fan_stall": stl,
            "thermal_alarm": alr,
        }

    def fn_check_snap_aa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["plugs"], 1, 5000)
        cls = u.int_in(d["classic_n"], 0, 5000)
        rsk = u.int_in(d["risky_plugs"], 0, 5000)
        if any(v is None for v in (tot, cls, rsk)) or rsk > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        ok_p = tot - rsk
        bps = rhe(ok_p * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "confined_plugs": ok_p,
            "confined_bps": bps,
            "snap_strict": (cls == 0) and (rsk == 0),
        }

    def fn_check_zram_calc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        mem = u.int_in(d["ram_gb"], 1, 2048)
        hib = u.int_in(d["hib_need"], 0, 1)
        pct = u.int_in(d["zram_pct"], 10, 100)
        if any(v is None for v in (mem, hib, pct)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            a, b = divmod(n, q)
            if b * 2 > q or (b * 2 == q and a % 2 == 1):
                a += 1
            return a
        zmb = rhe(mem * 1024 * pct, 100)
        dsw = mem if hib == 1 else 0
        swp = 60 if hib == 1 else 180
        return {
            "task_id": tid,
            "status": "valid",
            "zram_mb": zmb,
            "disk_swap_gb": dsw,
            "rec_swappiness": swp,
        }

    def fn_check_sway_lint(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if "wm_raw" in d:
            raw = u.str_id(d["wm_raw"], 1600)
            if raw is None:
                return u.inv(tid, "bad_input")
            lines = [ln.strip() for ln in raw.split("|") if ln.strip() and not ln.strip().startswith("#")]
            if not lines:
                return u.inv(tid, "bad_input")
            known = ("set", "output", "exec", "exec_always", "for_window", "gaps", "border", "default_border",
                     "font", "workspace", "assign", "input", "floating_modifier", "focus_follows_mouse",
                     "include", "bar", "mode", "title_format", "new_window", "hide_edge_borders", "smart_gaps")
            tot = 0
            col = 0
            bad = 0
            seen = set()
            for ln in lines:
                toks = ln.split()
                if not toks:
                    continue
                d0 = toks[0]
                if d0 in ("bindsym", "bindcode"):
                    tot += 1
                    idx = 1
                    while idx < len(toks) and toks[idx].startswith("--"):
                        idx += 1
                    if idx + 1 >= len(toks):
                        bad += 1
                        continue
                    sig = toks[idx].lower()
                    if sig in seen:
                        col += 1
                    else:
                        seen.add(sig)
                elif d0 in known:
                    if len(toks) < 2:
                        bad += 1
                else:
                    bad += 1
            if tot == 0 or tot > 5000 or col > tot:
                return u.inv(tid, "bad_input")
            unq = tot - col
            bps = u.div_he(unq * 10000, tot)
            return {
                "task_id": tid,
                "status": "valid",
                "unique_binds": unq,
                "unique_bps": bps,
                "wm_config_ok": (col == 0) and (bad == 0),
            }
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tot = u.int_in(d["binds"], 1, 5000)
        col = u.int_in(d["collisions"], 0, 5000)
        bad = u.int_in(d["bad_rules"], 0, 5000)
        if any(v is None for v in (tot, col, bad)) or col > tot:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            q0, r0 = divmod(n, q)
            return q0 + (1 if (r0 * 2 > q or (r0 * 2 == q and q0 & 1)) else 0)
        unq = tot - col
        bps = rhe(unq * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "unique_binds": unq,
            "unique_bps": bps,
            "wm_config_ok": (col == 0) and (bad == 0),
        }

    CHECK_FNS = {
        "sec-linux-selinux-avc-triage": fn_check_selinux_avc,
        "sec-linux-sensors-thermal-parse": fn_check_therm_sens,
        "sec-linux-snap-apparmor-audit": fn_check_snap_aa,
        "sec-linux-swap-zram-calc": fn_check_zram_calc,
        "sec-linux-sway-i3-config-lint": fn_check_sway_lint,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "sd_boot": "sec-linux-systemd-boot-entry",
        "sd_user": "sec-linux-systemd-user-units",
        "tlp_aud": "sec-linux-tlp-powertop-audit",
        "udev_hw": "sec-linux-udev-hwdb-lint",
        "waybar_cfg": "sec-linux-waybar-jsonc-lint",
    }

    def fn_check_sd_boot(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["entries_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_entry")
        kn = un = 0
        for row in rows:
            f = {}
            for pair in row.split(";"):
                eq = pair.find("=")
                if eq <= 0 or not pair[:eq].strip():
                    return u.inv(tid, "bad_entry")
                f[pair[:eq].strip()] = pair[eq + 1:].strip()
            if not f.get("title"):
                return u.inv(tid, "bad_entry")
            lv = f.get("linux", "")
            if lv[:8] == "/vmlinuz" and ".." not in lv:
                kn += 1
            ok_u = False
            for t in f.get("options", "").split():
                if t.startswith("root=UUID=") or t.startswith("root=PARTUUID="):
                    uval = t.split("=", 2)[2]
                    if len(uval) >= 8 and all(c in "0123456789abcdefABCDEF-" for c in uval):
                        ok_u = True
            if ok_u:
                un += 1
        n = len(rows)
        lo = kn if kn < un else un
        q, r = divmod(lo * 10000, n)
        bps = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "entries": n,
            "missing_kernels": n - kn,
            "missing_uuids": n - un,
            "boot_ok_bps": bps,
            "boot_ready": (kn == n) and (un == n),
        }

    def fn_check_sd_user(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["units_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_unit")
        gn = el = 0
        for row in rows:
            f = {}
            for p in row.split(";"):
                eq = p.find("=")
                if eq <= 0 or not p[:eq].strip():
                    return u.inv(tid, "bad_unit")
                f[p[:eq].strip()] = p[eq + 1:].strip()
            if not f.get("unit", "").endswith(".service"):
                return u.inv(tid, "bad_unit")
            if f.get("wantedby") == "graphical-session.target":
                gn += 1
            ev = f.get("env", "").upper()
            if "SECRET=" in ev or "TOKEN=" in ev or "PASSWORD=" in ev:
                el += 1
        n = len(rows)
        q, r = divmod(gn * 10000, n)
        bps = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "units": n,
            "missing_graphical_tgt": n - gn,
            "env_leaks": el,
            "target_bps": bps,
            "user_units_clean": (gn == n) and (el == 0),
        }

    def fn_check_tlp_aud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cfg = u.str_id(d["tlp_conf"], 220)
        if cfg is None:
            return u.inv(tid, "bad_input")
        m = {}
        for row in cfg.split("|"):
            r = row.strip()
            if not r:
                continue
            eq = r.find("=")
            if eq <= 0 or not r[:eq].strip():
                return u.inv(tid, "bad_tlp")
            m[r[:eq].strip()] = r[eq + 1:].strip()
        lo = u.csv_int(m.get("START_CHARGE_THRESH_BAT0", ""), 20, 95)
        hi = u.csv_int(m.get("STOP_CHARGE_THRESH_BAT0", ""), 30, 100)
        gv = m.get("CPU_SCALING_GOVERNOR_ON_BAT", "")
        if lo is None or hi is None or lo >= hi or gv not in ("powersave", "schedutil", "ondemand", "performance"):
            return u.inv(tid, "bad_tlp")
        span = hi - lo
        lg = (hi <= 85) and (span >= 5)
        gok = gv == "powersave" or gv == "schedutil"
        return {
            "task_id": tid,
            "status": "valid",
            "hysteresis_pct": span,
            "longevity_tuned": lg,
            "gov_ok": gok,
            "tlp_optimal": lg and gok,
        }

    def fn_check_udev_hw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        hw = u.str_id(d["hwdb_raw"], 220)
        if hw is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in hw.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_hwdb")
        bm = bk = 0
        for row in rows:
            sc = row.find(";")
            if sc <= 0 or not row[:sc].strip() or ";" in row[sc + 1:]:
                return u.inv(tid, "bad_hwdb")
            md, km = row[:sc].strip(), row[sc + 1:].strip()
            if not ((md[:6] == "evdev:" or md[:4] == "usb:" or md[:5] == "acpi:") and (" " not in md)):
                bm += 1
            ok_k = False
            if km.startswith("KEYBOARD_KEY_") and "=" in km:
                lhs, rhs = km[13:].split("=", 1)
                if lhs and all(c in "0123456789abcdefABCDEF" for c in lhs) and rhs and all(("a" <= c <= "z") or ("0" <= c <= "9") or c == "_" for c in rhs):
                    ok_k = True
            if not ok_k:
                bk += 1
        n = len(rows)
        ok_r = n - bm - bk
        if ok_r < 0:
            ok_r = 0
        q, r = divmod(ok_r * 10000, n)
        bps = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "rules": n,
            "bad_modal": bm,
            "bad_keys": bk,
            "valid_rules": ok_r,
            "valid_bps": bps,
            "hwdb_clean": (bm == 0) and (bk == 0),
        }

    def fn_check_waybar_cfg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        mr = u.str_id(d["modules_csv"], 160)
        cr = u.str_id(d["css_selectors"], 160)
        if mr is None or cr is None:
            return u.inv(tid, "bad_input")
        ml = [m.strip() for m in mr.split(",") if m.strip()]
        cl = [s.strip() for s in cr.split(",") if s.strip()]
        if not ml or not cl or any(s[0] != "#" or len(s) < 2 for s in cl):
            return u.inv(tid, "bad_waybar")
        expected = {"#" + m.replace("/", "-") for m in ml}
        got = set(cl)
        mat = sum(1 for x in expected if x in got)
        orp = sorted(x for x in got if x not in expected)
        uns = sorted(x for x in expected if x not in got)
        n = len(expected)
        q, r = divmod(mat * 10000, n)
        bps = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "module_count": n,
            "matched_selectors": mat,
            "orphan_ids": orp,
            "unstyled_modules": uns,
            "coverage_bps": bps,
            "waybar_clean": (not orp) and (not uns),
        }

    CHECK_FNS = {
        "sec-linux-systemd-boot-entry": fn_check_sd_boot,
        "sec-linux-systemd-user-units": fn_check_sd_user,
        "sec-linux-tlp-powertop-audit": fn_check_tlp_aud,
        "sec-linux-udev-hwdb-lint": fn_check_udev_hw,
        "sec-linux-waybar-jsonc-lint": fn_check_waybar_cfg,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "efibootmgr -v & /boot/efi tree to orphan boot entry & space audit": "sec-linux-grub-theme-efi",
  "Linux hyprland.conf to monitor syntax & bind collision audit": "sec-linux-hyprland-conf-lint",
  "KDE kglobalshortcutsrc INI to chord conflict & orphan audit": "sec-linux-kde-kglobalshortcut",
  "Desktop/workstation scrub & trim timers to schedule collision": "sec-linux-md-btrfs-scrub-cron",
  "nix-store --gc --print-roots + du dump to safe GC root prune": "sec-linux-nix-store-gc-plan",
  "Arch/Fedora .pacnew/.rpmnew config diffs to security merge plan": "sec-linux-pacman-pacnew-audit",
  "lspci -nn + iommu_groups tree to VFIO passthrough isolation": "sec-linux-pci-iommu-groups",
  "PipeWire & WirePlumber SPA-JSON to quantum & rate lint": "sec-linux-pipewire-wp-conf",
  "/etc/polkit-1/rules.d/*.rules JS to scope & YES-grant audit": "sec-linux-polkit-rules-lint",
  "RPM .spec packaging file to SPDX license & %files lint": "sec-linux-rpm-spec-lint",
  "SELinux ausearch AVC denial log to context & boolean triage": "sec-linux-selinux-avc-triage",
  "lm-sensors sensors -j JSON dump to thermal & fan alarm report": "sec-linux-sensors-thermal-parse",
  "snap connections output to risky interface grant audit": "sec-linux-snap-apparmor-audit",
  "Host RAM GB + hibernate spec to zram-generator & swappiness": "sec-linux-swap-zram-calc",
  "Sway / i3 window manager config to bindsym collision & rule lint": "sec-linux-sway-i3-config-lint",
  "systemd-boot /boot/loader/entries/*.conf to kernel & UUID lint": "sec-linux-systemd-boot-entry",
  "~/.config/systemd/user/*.service to graphical target & env lint": "sec-linux-systemd-user-units",
  "Linux /etc/tlp.conf to battery charge-threshold & governor lint": "sec-linux-tlp-powertop-audit",
  "Linux /etc/udev/hwdb.d/*.hwdb to modalias & keycode lint": "sec-linux-udev-hwdb-lint",
  "Waybar config.jsonc + style.css to module & ID selector audit": "sec-linux-waybar-jsonc-lint"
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
