#!/usr/bin/env python3
"""Deterministic renderer for sec-linux-grub-theme-efi."""
from __future__ import annotations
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
import sys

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

    def fn_render_grub_efi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        be = u.int_in(d["boot_ents"], 1, 500)
        op = u.int_in(d["orphans"], 0, 500)
        ef = u.int_in(d["esp_free_mb"], 0, 100000)
        if None in (be, op, ef) or op > be:
            return u.inv(tid, "bad_input")
        active = be - op
        active_bps = u.div_he(active * 10000, be)
        return {
            "task_id": tid,
            "status": "valid",
            "active_entries": active,
            "active_bps": active_bps,
            "efi_healthy": op == 0 and ef >= 100,
        }

    def fn_render_hypr_conf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["hypr_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_conf")
        mon_cnt = bad_mons = bind_cnt = dup_binds = 0
        seen_chords = set()
        for ln in lines:
            if "=" not in ln:
                return u.inv(tid, "bad_conf")
            k, v = ln.split("=", 1)
            k, v = k.strip(), v.strip()
            if k == "monitor":
                mon_cnt += 1
                parts = [p.strip() for p in v.split(",")]
                if len(parts) != 4 or not parts[0]:
                    bad_mons += 1
                    continue
                mode, pos, scale = parts[1], parts[2], parts[3]
                mode_ok = mode in ("preferred", "highres", "disable")
                if not mode_ok and "x" in mode:
                    wh = mode.split("@", 1)[0].split("x")
                    mode_ok = len(wh) == 2 and u.digits(wh[0]) and u.digits(wh[1])
                pos_parts = pos.split("x")
                pos_ok = pos == "auto" or (len(pos_parts) == 2 and all(u.digits(x) for x in pos_parts))
                sc_ok = scale == "auto" or all(("0" <= ch <= "9") or ch == "." for ch in scale) and bool(scale)
                if not (mode_ok and pos_ok and sc_ok):
                    bad_mons += 1
            elif k in ("bind", "bindm", "binde"):
                parts = [p.strip() for p in v.split(",")]
                if len(parts) < 3 or not parts[1] or not parts[2]:
                    return u.inv(tid, "bad_conf")
                bind_cnt += 1
                chord = (k, parts[0].upper(), parts[1].upper())
                if chord in seen_chords:
                    dup_binds += 1
                else:
                    seen_chords.add(chord)
            else:
                return u.inv(tid, "bad_conf")
        if bind_cnt == 0:
            return u.inv(tid, "bad_conf")
        clean = bind_cnt - dup_binds
        return {
            "task_id": tid,
            "status": "valid",
            "monitor_count": mon_cnt,
            "bad_mons": bad_mons,
            "bind_count": bind_cnt,
            "dup_binds": dup_binds,
            "clean_bps": u.div_he(clean * 10000, bind_cnt),
            "hypr_valid": dup_binds == 0 and bad_mons == 0,
        }

    def fn_render_kde_short(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["kde_ini"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines or not lines[0].startswith("sec=") or len(lines[0]) <= 4:
            return u.inv(tid, "bad_ini")
        tot = conflicts = orphans = 0
        seen_chords = set()
        for ln in lines:
            if ln.startswith("sec="):
                if len(ln) <= 4:
                    return u.inv(tid, "bad_ini")
                continue
            if "=" not in ln:
                return u.inv(tid, "bad_ini")
            act, rhs = ln.split("=", 1)
            cols = [c.strip() for c in rhs.split(",")]
            if not act.strip() or len(cols) != 3:
                return u.inv(tid, "bad_ini")
            chord, _, desc = cols
            tot += 1
            if not desc:
                orphans += 1
            if chord != "none":
                nc = chord.lower()
                if nc in seen_chords:
                    conflicts += 1
                else:
                    seen_chords.add(nc)
        if tot == 0:
            return u.inv(tid, "bad_ini")
        valid = max(0, tot - conflicts - orphans)
        return {
            "task_id": tid,
            "status": "valid",
            "chords": tot,
            "conflicts": conflicts,
            "orphan_acts": orphans,
            "valid_chords": valid,
            "valid_bps": u.div_he(valid * 10000, tot),
            "kde_shortcuts_ok": conflicts == 0 and orphans == 0,
        }

    def fn_render_scrub_cron(tid, d, u):
        if not isinstance(d, dict):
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

            sh = _cron_hour(recs["scrub"])
            th = _cron_hour(recs["trim"])
            dh = u.csv_int(recs["dur"], 1, 12)
            if sh is None or th is None or dh is None:
                return u.inv(tid, "bad_input")
            diff = abs(sh - th)
            gap = min(diff, 24 - diff)
            overlaps = gap < dh
            return {
                "task_id": tid,
                "status": "valid",
                "hour_gap": gap,
                "schedule_overlap": overlaps,
                "timers_safe": not overlaps,
            }
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sh = u.int_in(d["scrub_hr"], 0, 23)
        th = u.int_in(d["trim_hr"], 0, 23)
        dh = u.int_in(d["dur_hrs"], 1, 12)
        if None in (sh, th, dh):
            return u.inv(tid, "bad_input")
        diff = abs(sh - th)
        gap = min(diff, 24 - diff)
        overlaps = gap < dh
        return {
            "task_id": tid,
            "status": "valid",
            "hour_gap": gap,
            "schedule_overlap": overlaps,
            "timers_safe": not overlaps,
        }

    def fn_render_nix_gc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gr = u.int_in(d["gc_roots"], 1, 100000)
        sr = u.int_in(d["stale_roots"], 0, 100000)
        rg = u.int_in(d["reclaim_gb"], 0, 100000)
        if None in (gr, sr, rg) or sr > gr:
            return u.inv(tid, "bad_input")
        live = gr - sr
        stale_bps = u.div_he(sr * 10000, gr)
        return {
            "task_id": tid,
            "status": "valid",
            "live_roots": live,
            "stale_bps": stale_bps,
            "gc_recommended": sr > 0 and rg >= 5,
        }

    RENDER_FNS = {
        "sec-linux-grub-theme-efi": fn_render_grub_efi,
        "sec-linux-hyprland-conf-lint": fn_render_hypr_conf,
        "sec-linux-kde-kglobalshortcut": fn_render_kde_short,
        "sec-linux-md-btrfs-scrub-cron": fn_render_scrub_cron,
        "sec-linux-nix-store-gc-plan": fn_render_nix_gc,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "pacnew_aud": "sec-linux-pacman-pacnew-audit",
        "pci_iommu": "sec-linux-pci-iommu-groups",
        "pipewire_wp": "sec-linux-pipewire-wp-conf",
        "polkit_js": "sec-linux-polkit-rules-lint",
        "rpm_spec": "sec-linux-rpm-spec-lint",
    }

    def fn_render_pacnew_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pn = u.int_in(d["pacnews"], 1, 5000)
        sf = u.int_in(d["sec_files"], 0, 5000)
        mg = u.int_in(d["merged_n"], 0, 5000)
        if None in (pn, sf, mg) or sf > pn or mg > pn:
            return u.inv(tid, "bad_input")
        pending = pn - mg
        merged_bps = u.div_he(mg * 10000, pn)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_merges": pending,
            "merged_bps": merged_bps,
            "urgent_sec_merge": sf > 0 and pending > 0,
        }

    def fn_render_pci_iommu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        gd = u.int_in(d["gpu_devs"], 1, 16)
        pd = u.int_in(d["peer_devs"], 0, 64)
        ac = u.int_in(d["acs_ok"], 0, 1)
        if None in (gd, pd, ac):
            return u.inv(tid, "bad_input")
        grp_size = gd + pd
        isolated = pd == 0 and ac == 1
        return {
            "task_id": tid,
            "status": "valid",
            "group_members": grp_size,
            "vfio_isolated": isolated,
            "needs_acs_patch": pd > 0 and ac == 0,
        }

    def fn_render_pipewire_wp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rt = u.int_in(d["rate_hz"], 8000, 384000)
        qu = u.int_in(d["quantum"], 16, 8192)
        mq = u.int_in(d["min_quant"], 16, 8192)
        if None in (rt, qu, mq) or mq > qu:
            return u.inv(tid, "bad_input")
        lat_us = u.div_he(qu * 1000000, rt)
        pow2 = (qu & (qu - 1)) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "latency_us": lat_us,
            "quantum_pow2": pow2,
            "pipewire_ok": pow2 and lat_us <= 22000,
        }

    def fn_render_polkit_js(tid, d, u):
        if not isinstance(d, dict):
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
            rl = len(chunks)
            yg = 0
            us = 0
            for ch in chunks:
                if "addRule(" not in ch or "{" not in ch or ch.count("{") != ch.count("}"):
                    return u.inv(tid, "bad_input")
                if "Result.YES" in ch or 'return "yes"' in ch or "return 'yes'" in ch:
                    yg += 1
                scoped = ("action.id" in ch) and (("==" in ch) or ("===" in ch))
                if not scoped:
                    us += 1
            if yg > rl or us > rl:
                return u.inv(tid, "bad_input")
            risks = yg + us
            safe_est = max(0, rl - risks)
            safe_bps = u.div_he(safe_est * 10000, rl)
            return {
                "task_id": tid,
                "status": "valid",
                "polkit_risks": risks,
                "safe_bps": safe_bps,
                "polkit_hardened": risks == 0,
            }
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rl = u.int_in(d["rules"], 1, 5000)
        yg = u.int_in(d["yes_grants"], 0, 5000)
        us = u.int_in(d["unscoped"], 0, 5000)
        if None in (rl, yg, us) or yg > rl or us > rl:
            return u.inv(tid, "bad_input")
        risks = yg + us
        safe_est = max(0, rl - risks)
        safe_bps = u.div_he(safe_est * 10000, rl)
        return {
            "task_id": tid,
            "status": "valid",
            "polkit_risks": risks,
            "safe_bps": safe_bps,
            "polkit_hardened": risks == 0,
        }

    def fn_render_rpm_spec(tid, d, u):
        if not isinstance(d, dict):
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
            fn = len(files)
            up = len(excl)
            packaged = fn - up
            pkg_bps = u.div_he(packaged * 10000, fn)
            return {
                "task_id": tid,
                "status": "valid",
                "packaged_files": packaged,
                "packaged_bps": pkg_bps,
                "rpm_spec_clean": spdx_ok and up == 0,
            }
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        fn = u.int_in(d["files_n"], 1, 100000)
        sp = u.int_in(d["spdx_ok"], 0, 1)
        up = u.int_in(d["unpackaged"], 0, 100000)
        if None in (fn, sp, up) or up > fn:
            return u.inv(tid, "bad_input")
        packaged = fn - up
        pkg_bps = u.div_he(packaged * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "packaged_files": packaged,
            "packaged_bps": pkg_bps,
            "rpm_spec_clean": sp == 1 and up == 0,
        }

    RENDER_FNS = {
        "sec-linux-pacman-pacnew-audit": fn_render_pacnew_aud,
        "sec-linux-pci-iommu-groups": fn_render_pci_iommu,
        "sec-linux-pipewire-wp-conf": fn_render_pipewire_wp,
        "sec-linux-polkit-rules-lint": fn_render_polkit_js,
        "sec-linux-rpm-spec-lint": fn_render_rpm_spec,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "selinux_avc": "sec-linux-selinux-avc-triage",
        "therm_sens": "sec-linux-sensors-thermal-parse",
        "snap_aa": "sec-linux-snap-apparmor-audit",
        "zram_calc": "sec-linux-swap-zram-calc",
        "sway_lint": "sec-linux-sway-i3-config-lint",
    }

    def fn_render_selinux_avc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dn = u.int_in(d["denials"], 1, 100000)
        bf = u.int_in(d["bool_fixes"], 0, 100000)
        lf = u.int_in(d["label_fixes"], 0, 100000)
        if None in (dn, bf, lf) or bf + lf > dn:
            return u.inv(tid, "bad_input")
        custom_pol = dn - bf - lf
        triaged_bps = u.div_he((bf + lf) * 10000, dn)
        return {
            "task_id": tid,
            "status": "valid",
            "custom_policy_needed": custom_pol,
            "triaged_bps": triaged_bps,
            "avc_resolvable": custom_pol == 0,
        }

    def fn_render_therm_sens(tid, d, u):
        if not isinstance(d, dict):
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
            tc = u.int_in(found["temp_c"], 0, 150)
            cc = u.int_in(found["crit_c"], 40, 150)
            fr = u.int_in(found["fan_rpm"], 0, 20000)
            if tc is None or cc is None or fr is None:
                return u.inv(tid, "bad_input")
            margin = cc - tc
            fan_fail = tc >= 70 and fr == 0
            alarm = margin <= 10 or fan_fail
            return {
                "task_id": tid,
                "status": "valid",
                "thermal_margin_c": margin,
                "fan_stall": fan_fail,
                "thermal_alarm": alarm,
            }
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tc = u.int_in(d["temp_c"], 0, 150)
        cc = u.int_in(d["crit_c"], 40, 150)
        fr = u.int_in(d["fan_rpm"], 0, 20000)
        if None in (tc, cc, fr):
            return u.inv(tid, "bad_input")
        margin = cc - tc
        fan_fail = tc >= 70 and fr == 0
        alarm = margin <= 10 or fan_fail
        return {
            "task_id": tid,
            "status": "valid",
            "thermal_margin_c": margin,
            "fan_stall": fan_fail,
            "thermal_alarm": alarm,
        }

    def fn_render_snap_aa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pl = u.int_in(d["plugs"], 1, 5000)
        cl = u.int_in(d["classic_n"], 0, 5000)
        rp = u.int_in(d["risky_plugs"], 0, 5000)
        if None in (pl, cl, rp) or rp > pl:
            return u.inv(tid, "bad_input")
        safe_p = pl - rp
        safe_bps = u.div_he(safe_p * 10000, pl)
        return {
            "task_id": tid,
            "status": "valid",
            "confined_plugs": safe_p,
            "confined_bps": safe_bps,
            "snap_strict": cl == 0 and rp == 0,
        }

    def fn_render_zram_calc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rm = u.int_in(d["ram_gb"], 1, 2048)
        hb = u.int_in(d["hib_need"], 0, 1)
        zp = u.int_in(d["zram_pct"], 10, 100)
        if None in (rm, hb, zp):
            return u.inv(tid, "bad_input")
        zram_mb = u.div_he(rm * 1024 * zp, 100)
        disk_swap_gb = rm if hb == 1 else 0
        swappiness = 180 if hb == 0 else 60
        return {
            "task_id": tid,
            "status": "valid",
            "zram_mb": zram_mb,
            "disk_swap_gb": disk_swap_gb,
            "rec_swappiness": swappiness,
        }

    def fn_render_sway_lint(tid, d, u):
        if not isinstance(d, dict):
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
            bd = 0
            cl = 0
            br = 0
            seen = set()
            for ln in lines:
                toks = ln.split()
                if not toks:
                    continue
                d0 = toks[0]
                if d0 in ("bindsym", "bindcode"):
                    bd += 1
                    idx = 1
                    while idx < len(toks) and toks[idx].startswith("--"):
                        idx += 1
                    if idx + 1 >= len(toks):
                        br += 1
                        continue
                    sig = toks[idx].lower()
                    if sig in seen:
                        cl += 1
                    else:
                        seen.add(sig)
                elif d0 in known:
                    if len(toks) < 2:
                        br += 1
                else:
                    br += 1
            if bd == 0 or bd > 5000 or cl > bd:
                return u.inv(tid, "bad_input")
            uniq = bd - cl
            uniq_bps = u.div_he(uniq * 10000, bd)
            return {
                "task_id": tid,
                "status": "valid",
                "unique_binds": uniq,
                "unique_bps": uniq_bps,
                "wm_config_ok": cl == 0 and br == 0,
            }
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        bd = u.int_in(d["binds"], 1, 5000)
        cl = u.int_in(d["collisions"], 0, 5000)
        br = u.int_in(d["bad_rules"], 0, 5000)
        if None in (bd, cl, br) or cl > bd:
            return u.inv(tid, "bad_input")
        uniq = bd - cl
        uniq_bps = u.div_he(uniq * 10000, bd)
        return {
            "task_id": tid,
            "status": "valid",
            "unique_binds": uniq,
            "unique_bps": uniq_bps,
            "wm_config_ok": cl == 0 and br == 0,
        }

    RENDER_FNS = {
        "sec-linux-selinux-avc-triage": fn_render_selinux_avc,
        "sec-linux-sensors-thermal-parse": fn_render_therm_sens,
        "sec-linux-snap-apparmor-audit": fn_render_snap_aa,
        "sec-linux-swap-zram-calc": fn_render_zram_calc,
        "sec-linux-sway-i3-config-lint": fn_render_sway_lint,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "sd_boot": "sec-linux-systemd-boot-entry",
        "sd_user": "sec-linux-systemd-user-units",
        "tlp_aud": "sec-linux-tlp-powertop-audit",
        "udev_hw": "sec-linux-udev-hwdb-lint",
        "waybar_cfg": "sec-linux-waybar-jsonc-lint",
    }

    def fn_render_sd_boot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["entries_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_entry")
        hex_dash = set("0123456789abcdefABCDEF-")
        k_ok = u_ok = 0
        for r in recs:
            kv = {}
            for part in r.split(";"):
                eq = part.find("=")
                if eq <= 0 or not part[:eq].strip():
                    return u.inv(tid, "bad_entry")
                kv[part[:eq].strip()] = part[eq + 1:].strip()
            if not kv.get("title"):
                return u.inv(tid, "bad_entry")
            lin = kv.get("linux", "")
            if lin.startswith("/vmlinuz") and ".." not in lin:
                k_ok += 1
            opts = kv.get("options", "")
            uid_good = False
            for tok in opts.split():
                if tok.startswith("root=UUID=") or tok.startswith("root=PARTUUID="):
                    uv = tok.split("=", 2)[2]
                    if len(uv) >= 8 and all(c in hex_dash for c in uv):
                        uid_good = True
            if uid_good:
                u_ok += 1
        en = len(recs)
        bad_k = en - k_ok
        bad_u = en - u_ok
        return {
            "task_id": tid,
            "status": "valid",
            "entries": en,
            "missing_kernels": bad_k,
            "missing_uuids": bad_u,
            "boot_ok_bps": u.div_he(min(k_ok, u_ok) * 10000, en),
            "boot_ready": bad_k == 0 and bad_u == 0,
        }

    def fn_render_sd_user(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["units_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_unit")
        sec_kw = ("SECRET=", "TOKEN=", "PASSWORD=")
        gt_ok = leaks = 0
        for r in recs:
            kv = {}
            for part in r.split(";"):
                eq = part.find("=")
                if eq <= 0 or not part[:eq].strip():
                    return u.inv(tid, "bad_unit")
                kv[part[:eq].strip()] = part[eq + 1:].strip()
            if not kv.get("unit", "").endswith(".service"):
                return u.inv(tid, "bad_unit")
            if kv.get("wantedby") == "graphical-session.target":
                gt_ok += 1
            env_v = kv.get("env", "").upper()
            if any(sk in env_v for sk in sec_kw):
                leaks += 1
        un = len(recs)
        no_tgt = un - gt_ok
        return {
            "task_id": tid,
            "status": "valid",
            "units": un,
            "missing_graphical_tgt": no_tgt,
            "env_leaks": leaks,
            "target_bps": u.div_he(gt_ok * 10000, un),
            "user_units_clean": no_tgt == 0 and leaks == 0,
        }

    def fn_render_tlp_aud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["tlp_conf"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split("|"):
            s = seg.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0 or not s[:eq].strip():
                return u.inv(tid, "bad_tlp")
            kv[s[:eq].strip()] = s[eq + 1:].strip()
        st = u.csv_int(kv.get("START_CHARGE_THRESH_BAT0", ""), 20, 95)
        sp = u.csv_int(kv.get("STOP_CHARGE_THRESH_BAT0", ""), 30, 100)
        gov = kv.get("CPU_SCALING_GOVERNOR_ON_BAT", "")
        if st is None or sp is None or st >= sp or gov not in ("powersave", "schedutil", "ondemand", "performance"):
            return u.inv(tid, "bad_tlp")
        hyst = sp - st
        longevity = sp <= 85 and hyst >= 5
        gov_ok = gov in ("powersave", "schedutil")
        return {
            "task_id": tid,
            "status": "valid",
            "hysteresis_pct": hyst,
            "longevity_tuned": longevity,
            "gov_ok": gov_ok,
            "tlp_optimal": longevity and gov_ok,
        }

    def fn_render_udev_hw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["hwdb_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_hwdb")
        hex_c = set("0123456789abcdefABCDEF")
        bad_m = bad_k = 0
        for r in recs:
            sc = r.find(";")
            if sc <= 0 or not r[:sc].strip() or ";" in r[sc + 1:]:
                return u.inv(tid, "bad_hwdb")
            mod, kmap = r[:sc].strip(), r[sc + 1:].strip()
            m_ok = mod.startswith(("evdev:", "usb:", "acpi:")) and (" " not in mod)
            if not m_ok:
                bad_m += 1
            k_ok = False
            if kmap.startswith("KEYBOARD_KEY_") and "=" in kmap:
                sc, kn = kmap[13:].split("=", 1)
                if sc and all(c in hex_c for c in sc) and kn and all(("a" <= c <= "z") or ("0" <= c <= "9") or c == "_" for c in kn):
                    k_ok = True
            if not k_ok:
                bad_k += 1
        tot = len(recs)
        valid = max(0, tot - bad_m - bad_k)
        return {
            "task_id": tid,
            "status": "valid",
            "rules": tot,
            "bad_modal": bad_m,
            "bad_keys": bad_k,
            "valid_rules": valid,
            "valid_bps": u.div_he(valid * 10000, tot),
            "hwdb_clean": bad_m == 0 and bad_k == 0,
        }

    def fn_render_waybar_cfg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        mc = u.str_id(d["modules_csv"], 160)
        cs = u.str_id(d["css_selectors"], 160)
        if mc is None or cs is None:
            return u.inv(tid, "bad_input")
        mods = [x.strip() for x in mc.split(",") if x.strip()]
        sels = [x.strip() for x in cs.split(",") if x.strip()]
        if not mods or not sels or any(not s.startswith("#") or len(s) < 2 for s in sels):
            return u.inv(tid, "bad_waybar")
        mod_ids = {"#" + m.replace("/", "-") for m in mods}
        sel_set = set(sels)
        matched = len(mod_ids & sel_set)
        orphans = sorted(sel_set - mod_ids)
        unstyled = sorted(mod_ids - sel_set)
        return {
            "task_id": tid,
            "status": "valid",
            "module_count": len(mod_ids),
            "matched_selectors": matched,
            "orphan_ids": orphans,
            "unstyled_modules": unstyled,
            "coverage_bps": u.div_he(matched * 10000, len(mod_ids)),
            "waybar_clean": len(orphans) == 0 and len(unstyled) == 0,
        }

    RENDER_FNS = {
        "sec-linux-systemd-boot-entry": fn_render_sd_boot,
        "sec-linux-systemd-user-units": fn_render_sd_user,
        "sec-linux-tlp-powertop-audit": fn_render_tlp_aud,
        "sec-linux-udev-hwdb-lint": fn_render_udev_hw,
        "sec-linux-waybar-jsonc-lint": fn_render_waybar_cfg,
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
