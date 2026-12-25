#!/usr/bin/env python3
"""Deterministic renderer for sec-win-wslconfig-memory-lint."""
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
  "sec-win-wslconfig-memory-lint": "sec-win-wslconfig-memory-lint",
  "sec-xplat-browser-ext-manifest": "sec-xplat-browser-ext-manifest",
  "sec-xplat-chezmoi-tmpl-lint": "sec-xplat-chezmoi-tmpl-lint",
  "sec-xplat-desktop-ram-upgrade": "sec-xplat-desktop-ram-upgrade",
  "sec-xplat-disk-partition-align": "sec-xplat-disk-partition-align",
  "sec-xplat-display-edid-parse": "sec-xplat-display-edid-parse",
  "sec-xplat-espanso-yaml-lint": "sec-xplat-espanso-yaml-lint",
  "sec-xplat-font-duplicate-audit": "sec-xplat-font-duplicate-audit",
  "sec-xplat-git-config-audit": "sec-xplat-git-config-audit",
  "sec-xplat-local-hosts-adblock": "sec-xplat-local-hosts-adblock",
  "sec-xplat-neovim-lazy-lock": "sec-xplat-neovim-lazy-lock",
  "sec-xplat-obsidian-plugin-audit": "sec-xplat-obsidian-plugin-audit",
  "sec-xplat-os-backup-verify": "sec-xplat-os-backup-verify",
  "sec-xplat-raid-smart-tbw-calc": "sec-xplat-raid-smart-tbw-calc",
  "sec-xplat-raycast-alfred-json": "sec-xplat-raycast-alfred-json",
  "sec-xplat-stow-symlink-audit": "sec-xplat-stow-symlink-audit",
  "sec-xplat-thunderbird-sieve": "sec-xplat-thunderbird-sieve",
  "sec-xplat-usb-lsusb-power-plan": "sec-xplat-usb-lsusb-power-plan",
  "sec-xplat-vscode-ext-bloat": "sec-xplat-vscode-ext-bloat"
}
REQ_FIELDS = {
  "sec-win-wslconfig-memory-lint": [
    "host_gb",
    "wslconfig_ini",
    "wslconf_ini"
  ],
  "sec-xplat-browser-ext-manifest": [
    "mv",
    "all_urls",
    "perm_cnt"
  ],
  "sec-xplat-chezmoi-tmpl-lint": [
    "tmpls",
    "undef_vars",
    "os_guards"
  ],
  "sec-xplat-desktop-ram-upgrade": [
    "slots",
    "used_slots",
    "stick_gb",
    "max_gb"
  ],
  "sec-xplat-disk-partition-align": [
    "start_sec",
    "sec_bytes"
  ],
  "sec-xplat-display-edid-parse": [
    "width",
    "height",
    "hz",
    "bpc",
    "link_gbps_x10"
  ],
  "sec-xplat-espanso-yaml-lint": [
    "matches_yaml"
  ],
  "sec-xplat-font-duplicate-audit": [
    "files",
    "uniq_face",
    "sys_dups"
  ],
  "sec-xplat-git-config-audit": [
    "gpg_sign",
    "has_email",
    "http_urls"
  ],
  "sec-xplat-local-hosts-adblock": [
    "block_cnt",
    "allow_cnt",
    "dup_cnt"
  ],
  "sec-xplat-neovim-lazy-lock": [
    "locked",
    "spec_cnt",
    "bad_sha"
  ],
  "sec-xplat-obsidian-plugin-audit": [
    "enabled",
    "sync_risk",
    "max_plg"
  ],
  "sec-xplat-os-backup-verify": [
    "req_files",
    "found_files",
    "age_hrs",
    "max_hrs"
  ],
  "sec-xplat-raid-smart-tbw-calc": [
    "duw_k",
    "tbw_spec"
  ],
  "sec-xplat-raycast-alfred-json": [
    "cmds",
    "schema_ok_cnt",
    "bad_args"
  ],
  "sec-xplat-stow-symlink-audit": [
    "pkg_files",
    "collisions",
    "broken_lnk"
  ],
  "sec-xplat-thunderbird-sieve": [
    "filters",
    "mapped",
    "regex_cnt"
  ],
  "sec-xplat-usb-lsusb-power-plan": [
    "draw_ma",
    "budget_ma",
    "usb2_devs"
  ],
  "sec-xplat-vscode-ext-bloat": [
    "ext_cnt",
    "max_ext",
    "telem_off"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-win-wslconfig-memory-lint": [
    "host_gb",
    "wslconf_ini",
    "wslconfig_ini"
  ],
  "sec-xplat-browser-ext-manifest": [
    "all_urls",
    "mv",
    "perm_cnt"
  ],
  "sec-xplat-chezmoi-tmpl-lint": [
    "os_guards",
    "tmpls",
    "undef_vars"
  ],
  "sec-xplat-desktop-ram-upgrade": [
    "max_gb",
    "slots",
    "stick_gb",
    "used_slots"
  ],
  "sec-xplat-disk-partition-align": [
    "sec_bytes",
    "start_sec"
  ],
  "sec-xplat-display-edid-parse": [
    "bpc",
    "height",
    "hz",
    "link_gbps_x10",
    "width"
  ],
  "sec-xplat-espanso-yaml-lint": [
    "matches_yaml"
  ],
  "sec-xplat-font-duplicate-audit": [
    "files",
    "sys_dups",
    "uniq_face"
  ],
  "sec-xplat-git-config-audit": [
    "gpg_sign",
    "has_email",
    "http_urls"
  ],
  "sec-xplat-local-hosts-adblock": [
    "allow_cnt",
    "block_cnt",
    "dup_cnt"
  ],
  "sec-xplat-neovim-lazy-lock": [
    "bad_sha",
    "locked",
    "spec_cnt"
  ],
  "sec-xplat-obsidian-plugin-audit": [
    "enabled",
    "max_plg",
    "sync_risk"
  ],
  "sec-xplat-os-backup-verify": [
    "age_hrs",
    "found_files",
    "max_hrs",
    "req_files"
  ],
  "sec-xplat-raid-smart-tbw-calc": [
    "duw_k",
    "tbw_spec"
  ],
  "sec-xplat-raycast-alfred-json": [
    "bad_args",
    "cmds",
    "schema_ok_cnt"
  ],
  "sec-xplat-stow-symlink-audit": [
    "broken_lnk",
    "collisions",
    "pkg_files"
  ],
  "sec-xplat-thunderbird-sieve": [
    "filters",
    "mapped",
    "regex_cnt"
  ],
  "sec-xplat-usb-lsusb-power-plan": [
    "budget_ma",
    "draw_ma",
    "usb2_devs"
  ],
  "sec-xplat-vscode-ext-bloat": [
    "ext_cnt",
    "max_ext",
    "telem_off"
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
        "wsl_mem": "sec-win-wslconfig-memory-lint",
        "mv3_ext": "sec-xplat-browser-ext-manifest",
        "chezmoi": "sec-xplat-chezmoi-tmpl-lint",
        "ram_upg": "sec-xplat-desktop-ram-upgrade",
        "part_al": "sec-xplat-disk-partition-align",
    }

    def fn_render_wsl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hg = u.int_in(d["host_gb"], 4, 1024)
        if hg is None:
            return u.inv(tid, "bad_input")
        def _parse_ini(raw):
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return None
            s = raw.strip()
            if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return None
            cfg = {}
            for seg in s.split(";"):
                tok = seg.strip()
                if not tok or "=" not in tok:
                    return None
                lhs, v = tok.split("=", 1)
                lhs, v = lhs.strip(), v.strip()
                if "." not in lhs or not v:
                    return None
                sec, k = lhs.split(".", 1)
                sec, k = sec.strip().lower(), k.strip().lower()
                if not sec or not k or "." in k or any(c.isspace() for c in sec) or any(c.isspace() for c in k):
                    return None
                bucket = cfg.setdefault(sec, {})
                if k in bucket:
                    return None
                bucket[k] = v
            return cfg if cfg else None
        wcfg = _parse_ini(d["wslconfig_ini"])
        wcnf = _parse_ini(d["wslconf_ini"])
        if wcfg is None or wcnf is None or "wsl2" not in wcfg or "memory" not in wcfg["wsl2"]:
            return u.inv(tid, "bad_input")
        mem_s = wcfg["wsl2"]["memory"].upper()
        if not mem_s.endswith("GB") or not u.digits(mem_s[:-2]):
            return u.inv(tid, "bad_input")
        wg = int(mem_s[:-2])
        if not (1 <= wg <= 1024):
            return u.inv(tid, "bad_input")
        if "swap" in wcfg["wsl2"]:
            sw_s = wcfg["wsl2"]["swap"].upper()
            if not sw_s.endswith("GB") or not u.digits(sw_s[:-2]) or int(sw_s[:-2]) > 1024:
                return u.inv(tid, "bad_input")
        sd_raw = wcnf.get("boot", {}).get("systemd", "false").lower()
        if sd_raw not in ("true", "false"):
            return u.inv(tid, "bad_input")
        sd = sd_raw == "true"
        pct_bps = u.div_he(wg * 10000, hg)
        cap_ok = wg * 2 <= hg
        return {
            "task_id": tid,
            "status": "valid",
            "wsl_gb": wg,
            "ram_bps": pct_bps,
            "systemd_on": sd,
            "cap_ok": cap_ok,
            "wsl_ready": cap_ok and sd,
        }

    def fn_render_mv3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mv = u.int_in(d["mv"], 2, 3)
        au = d["all_urls"]
        pc = u.int_in(d["perm_cnt"], 0, 50)
        if mv is None or type(au) is not bool or pc is None:
            return u.inv(tid, "bad_input")
        risk = "high" if (au or mv == 2) else ("med" if pc > 5 else "low")
        return {
            "task_id": tid,
            "status": "valid",
            "is_mv3": mv == 3,
            "risk": risk,
            "least_priv": (mv == 3) and (not au) and (pc <= 5),
        }

    def fn_render_chz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tm = u.int_in(d["tmpls"], 1, 500)
        uv = u.int_in(d["undef_vars"], 0, 500)
        og = u.int_in(d["os_guards"], 0, 500)
        if None in (tm, uv, og) or og > tm:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unguarded": tm - og,
            "tmpl_ok": (uv == 0) and (og == tm),
        }

    def fn_render_ram(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sl = u.int_in(d["slots"], 1, 16)
        us = u.int_in(d["used_slots"], 1, 16)
        sg = u.int_in(d["stick_gb"], 2, 128)
        mg = u.int_in(d["max_gb"], 8, 2048)
        if None in (sl, us, sg, mg) or us > sl:
            return u.inv(tid, "bad_input")
        cur = us * sg
        free_sl = sl - us
        headroom = max(0, mg - cur)
        return {
            "task_id": tid,
            "status": "valid",
            "cur_gb": cur,
            "free_slots": free_sl,
            "headroom_gb": headroom,
            "can_add": free_sl > 0 and headroom >= sg,
        }

    def fn_render_part(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ss = u.int_in(d["start_sec"], 1, 10**10)
        sb = u.int_in(d["sec_bytes"], 512, 4096)
        if None in (ss, sb) or sb not in (512, 4096):
            return u.inv(tid, "bad_input")
        off = ss * sb
        rem = off % 1048576
        return {
            "task_id": tid,
            "status": "valid",
            "offset_kib": off // 1024,
            "aligned_1mib": rem == 0,
        }

    RENDER_FNS = {
        "sec-win-wslconfig-memory-lint": fn_render_wsl,
        "sec-xplat-browser-ext-manifest": fn_render_mv3,
        "sec-xplat-chezmoi-tmpl-lint": fn_render_chz,
        "sec-xplat-desktop-ram-upgrade": fn_render_ram,
        "sec-xplat-disk-partition-align": fn_render_part,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "edid_bw": "sec-xplat-display-edid-parse",
        "espanso": "sec-xplat-espanso-yaml-lint",
        "font_dp": "sec-xplat-font-duplicate-audit",
        "git_cfg": "sec-xplat-git-config-audit",
        "ad_host": "sec-xplat-local-hosts-adblock",
    }

    def fn_render_edid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["width"], 640, 15360)
        h = u.int_in(d["height"], 480, 8640)
        hz = u.int_in(d["hz"], 24, 540)
        bpc = u.int_in(d["bpc"], 6, 12)
        lk = u.int_in(d["link_gbps_x10"], 10, 800)
        if None in (w, h, hz, bpc, lk):
            return u.inv(tid, "bad_input")
        req_gbps_x10 = u.div_he(w * h * hz * bpc * 3, 100000000)
        return {
            "task_id": tid,
            "status": "valid",
            "req_gbps_x10": req_gbps_x10,
            "fits_link": req_gbps_x10 <= lk,
        }

    def fn_render_esp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["matches_yaml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in s.split(";")]
        if not (1 <= len(segs) <= 50):
            return u.inv(tid, "bad_input")
        counts = {}
        empty_set = set()
        for seg in segs:
            if not seg:
                return u.inv(tid, "bad_input")
            cols = seg.split("|")
            if len(cols) != 2:
                return u.inv(tid, "bad_input")
            t_part, r_part = cols[0].strip(), cols[1].strip()
            if not t_part.startswith("trigger=") or not r_part.startswith("replace="):
                return u.inv(tid, "bad_input")
            tr = t_part[8:].strip()
            rp = r_part[8:].strip()
            if not tr or len(tr) > 40 or any(c.isspace() for c in tr):
                return u.inv(tid, "bad_input")
            counts[tr] = counts.get(tr, 0) + 1
            if not rp:
                empty_set.add(tr)
        dups = sorted(k for k, v in counts.items() if v > 1)
        empts = sorted(empty_set)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(segs),
            "dup_triggers": dups,
            "empty_triggers": empts,
            "yaml_clean": len(dups) == 0 and len(empts) == 0,
        }

    def fn_render_fnt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["files"], 1, 10000)
        uf = u.int_in(d["uniq_face"], 1, 10000)
        sd = u.int_in(d["sys_dups"], 0, 10000)
        if None in (fl, uf, sd) or uf > fl or sd > fl - uf:
            return u.inv(tid, "bad_input")
        tot_dups = fl - uf
        return {
            "task_id": tid,
            "status": "valid",
            "total_dups": tot_dups,
            "user_dups": tot_dups - sd,
            "clean_fonts": tot_dups == 0,
        }

    def fn_render_git(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gp = d["gpg_sign"]
        em = d["has_email"]
        hu = u.int_in(d["http_urls"], 0, 200)
        if type(gp) is not bool or type(em) is not bool or hu is None:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tls_clean": hu == 0,
            "git_secure": gp and em and (hu == 0),
        }

    def fn_render_adh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["block_cnt"], 1, 5000000)
        ac = u.int_in(d["allow_cnt"], 0, 500000)
        dc = u.int_in(d["dup_cnt"], 0, 5000000)
        if None in (bc, ac, dc) or dc >= bc:
            return u.inv(tid, "bad_input")
        uniq = bc - dc
        net = max(0, uniq - ac)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_blocked": uniq,
            "final_entries": net,
        }

    RENDER_FNS = {
        "sec-xplat-display-edid-parse": fn_render_edid,
        "sec-xplat-espanso-yaml-lint": fn_render_esp,
        "sec-xplat-font-duplicate-audit": fn_render_fnt,
        "sec-xplat-git-config-audit": fn_render_git,
        "sec-xplat-local-hosts-adblock": fn_render_adh,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "nvim_lk": "sec-xplat-neovim-lazy-lock",
        "obs_plg": "sec-xplat-obsidian-plugin-audit",
        "bak_ver": "sec-xplat-os-backup-verify",
        "nvme_tb": "sec-xplat-raid-smart-tbw-calc",
        "ray_cmd": "sec-xplat-raycast-alfred-json",
    }

    def fn_render_nvim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lk = u.int_in(d["locked"], 1, 500)
        sc = u.int_in(d["spec_cnt"], 1, 500)
        bs = u.int_in(d["bad_sha"], 0, 500)
        if None in (lk, sc, bs) or bs > lk:
            return u.inv(tid, "bad_input")
        orphans = max(0, lk - sc)
        missing_lk = max(0, sc - lk)
        return {
            "task_id": tid,
            "status": "valid",
            "orphans": orphans,
            "unlocked": missing_lk,
            "lock_clean": (orphans == 0) and (missing_lk == 0) and (bs == 0),
        }

    def fn_render_obs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["enabled"], 0, 200)
        sr = u.int_in(d["sync_risk"], 0, 200)
        mp = u.int_in(d["max_plg"], 1, 100)
        if None in (en, sr, mp) or sr > en:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "bloated": en > mp,
            "vault_clean": (en <= mp) and (sr == 0),
        }

    def fn_render_bak(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rf = u.int_in(d["req_files"], 1, 1000)
        ff = u.int_in(d["found_files"], 0, 1000)
        ag = u.int_in(d["age_hrs"], 0, 10000)
        mx = u.int_in(d["max_hrs"], 1, 1000)
        if None in (rf, ff, ag, mx) or ff > rf:
            return u.inv(tid, "bad_input")
        miss_f = rf - ff
        fresh = ag <= mx
        return {
            "task_id": tid,
            "status": "valid",
            "missing_files": miss_f,
            "fresh": fresh,
            "backup_ok": (miss_f == 0) and fresh,
        }

    def fn_render_nvme(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        # 1 Data Unit Written = 512,000 bytes; duw_k = thousands of DUW -> TB = duw_k * 512000000 / 10^12 = duw_k * 512 / 1000000
        dk = u.int_in(d["duw_k"], 1, 10**8)
        ts = u.int_in(d["tbw_spec"], 50, 50000)
        if None in (dk, ts):
            return u.inv(tid, "bad_input")
        tb_x10 = u.div_he(dk * 512, 100000)
        used_bps = u.div_he(tb_x10 * 1000, ts)
        return {
            "task_id": tid,
            "status": "valid",
            "written_tb_x10": tb_x10,
            "used_bps": used_bps,
            "warn_wear": used_bps >= 8000,
        }

    def fn_render_ray(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cm = u.int_in(d["cmds"], 1, 500)
        ok = u.int_in(d["schema_ok_cnt"], 0, 500)
        ba = u.int_in(d["bad_args"], 0, 500)
        if None in (cm, ok, ba) or ok > cm:
            return u.inv(tid, "bad_input")
        bad_s = cm - ok
        return {
            "task_id": tid,
            "status": "valid",
            "bad_schema": bad_s,
            "scripts_ok": (bad_s == 0) and (ba == 0),
        }

    RENDER_FNS = {
        "sec-xplat-neovim-lazy-lock": fn_render_nvim,
        "sec-xplat-obsidian-plugin-audit": fn_render_obs,
        "sec-xplat-os-backup-verify": fn_render_bak,
        "sec-xplat-raid-smart-tbw-calc": fn_render_nvme,
        "sec-xplat-raycast-alfred-json": fn_render_ray,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "stow_l": "sec-xplat-stow-symlink-audit",
        "sieve_r": "sec-xplat-thunderbird-sieve",
        "usb_pwr": "sec-xplat-usb-lsusb-power-plan",
        "vsc_ext": "sec-xplat-vscode-ext-bloat",
    }

    def fn_render_stw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pf = u.int_in(d["pkg_files"], 1, 5000)
        cl = u.int_in(d["collisions"], 0, 5000)
        bl = u.int_in(d["broken_lnk"], 0, 5000)
        if None in (pf, cl, bl) or cl > pf:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "safe_links": pf - cl,
            "stow_ready": (cl == 0) and (bl == 0),
        }

    def fn_render_siv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["filters"], 1, 500)
        mp = u.int_in(d["mapped"], 0, 500)
        rx = u.int_in(d["regex_cnt"], 0, 500)
        if None in (fl, mp, rx) or mp > fl or rx > mp:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped": fl - mp,
            "needs_regex_ext": rx > 0,
            "full_export": mp == fl,
        }

    def fn_render_usb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["draw_ma"], 0, 10000)
        bg = u.int_in(d["budget_ma"], 100, 10000)
        u2 = u.int_in(d["usb2_devs"], 0, 32)
        if None in (dr, bg, u2):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "margin_ma": bg - dr,
            "power_ok": dr <= bg,
            "has_usb2_limit": u2 > 0,
        }

    def fn_render_vsc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["ext_cnt"], 0, 300)
        me = u.int_in(d["max_ext"], 1, 200)
        tf = d["telem_off"]
        if None in (ec, me) or type(tf) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "over_cap": max(0, ec - me),
            "ide_clean": (ec <= me) and tf,
        }

    RENDER_FNS = {
        "sec-xplat-stow-symlink-audit": fn_render_stw,
        "sec-xplat-thunderbird-sieve": fn_render_siv,
        "sec-xplat-usb-lsusb-power-plan": fn_render_usb,
        "sec-xplat-vscode-ext-bloat": fn_render_vsc,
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
