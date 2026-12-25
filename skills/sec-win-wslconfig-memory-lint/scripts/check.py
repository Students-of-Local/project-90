#!/usr/bin/env python3
"""Clean-room independent verifier for sec-win-wslconfig-memory-lint."""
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

    def fn_check_wsl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["host_gb"], 4, 1024)
        if h is None:
            return u.inv(tid, "bad_input")
        def _decode_ini(txt):
            if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                return None
            body = txt.strip()
            if len(body) < 1 or len(body) > 2000:
                return None
            for ch in body:
                if ord(ch) < 32 or ord(ch) == 127:
                    return None
            out = {}
            for piece in body.split(";"):
                line = piece.strip()
                pos = line.find("=")
                if not line or pos <= 0:
                    return None
                left, vv = line[:pos].strip(), line[pos + 1:].strip()
                dot = left.find(".")
                if dot <= 0 or not vv:
                    return None
                hdr = left[:dot].strip().lower()
                kk = left[dot + 1:].strip().lower()
                if not hdr or not kk or "." in kk or any(c.isspace() for c in hdr) or any(c.isspace() for c in kk):
                    return None
                if hdr not in out:
                    out[hdr] = {}
                if kk in out[hdr]:
                    return None
                out[hdr][kk] = vv
            return out if len(out) >= 1 else None
        c1 = _decode_ini(d["wslconfig_ini"])
        c2 = _decode_ini(d["wslconf_ini"])
        if c1 is None or c2 is None or "wsl2" not in c1 or "memory" not in c1["wsl2"]:
            return u.inv(tid, "bad_input")
        m_tok = c1["wsl2"]["memory"].upper()
        if len(m_tok) < 3 or not m_tok.endswith("GB") or not u.digits(m_tok[:-2]):
            return u.inv(tid, "bad_input")
        w_gb = int(m_tok[:-2])
        if w_gb < 1 or w_gb > 1024:
            return u.inv(tid, "bad_input")
        if "swap" in c1["wsl2"]:
            s_tok = c1["wsl2"]["swap"].upper()
            if len(s_tok) < 3 or not s_tok.endswith("GB") or not u.digits(s_tok[:-2]) or int(s_tok[:-2]) > 1024:
                return u.inv(tid, "bad_input")
        boot_sec = c2.get("boot", {})
        sys_v = boot_sec.get("systemd", "false").lower()
        if sys_v not in ("true", "false"):
            return u.inv(tid, "bad_input")
        s_on = sys_v == "true"
        ok = w_gb <= h // 2
        return {
            "task_id": tid,
            "status": "valid",
            "wsl_gb": w_gb,
            "ram_bps": rhe(w_gb * 10000, h),
            "systemd_on": s_on,
            "cap_ok": ok,
            "wsl_ready": ok and s_on,
        }

    def fn_check_mv3(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mv"], 2, 3)
        a = d["all_urls"]
        p = u.int_in(d["perm_cnt"], 0, 50)
        if m is None or not isinstance(a, bool) or p is None:
            return u.inv(tid, "bad_input")
        if a or m < 3:
            rk = "high"
        elif p >= 6:
            rk = "med"
        else:
            rk = "low"
        return {
            "task_id": tid,
            "status": "valid",
            "is_mv3": m == 3,
            "risk": rk,
            "least_priv": rk == "low",
        }

    def fn_check_chz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tmpls"], 1, 500)
        v = u.int_in(d["undef_vars"], 0, 500)
        g = u.int_in(d["os_guards"], 0, 500)
        if any(x is None for x in (t, v, g)) or g > t:
            return u.inv(tid, "bad_input")
        rem = t - g
        return {
            "task_id": tid,
            "status": "valid",
            "unguarded": rem,
            "tmpl_ok": v == 0 and rem == 0,
        }

    def fn_check_ram(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["slots"], 1, 16)
        us = u.int_in(d["used_slots"], 1, 16)
        g = u.int_in(d["stick_gb"], 2, 128)
        m = u.int_in(d["max_gb"], 8, 2048)
        if any(x is None for x in (s, us, g, m)) or us > s:
            return u.inv(tid, "bad_input")
        now = us * g
        fr = s - us
        hd = m - now if m > now else 0
        return {
            "task_id": tid,
            "status": "valid",
            "cur_gb": now,
            "free_slots": fr,
            "headroom_gb": hd,
            "can_add": (fr >= 1) and (hd >= g),
        }

    def fn_check_part(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["start_sec"], 1, 10**10)
        bs = u.int_in(d["sec_bytes"], 512, 4096)
        if st is None or bs not in (512, 4096):
            return u.inv(tid, "bad_input")
        b_off = st * bs
        return {
            "task_id": tid,
            "status": "valid",
            "offset_kib": b_off >> 10,
            "aligned_1mib": (b_off & 1048575) == 0,
        }

    CHECK_FNS = {
        "sec-win-wslconfig-memory-lint": fn_check_wsl,
        "sec-xplat-browser-ext-manifest": fn_check_mv3,
        "sec-xplat-chezmoi-tmpl-lint": fn_check_chz,
        "sec-xplat-desktop-ram-upgrade": fn_check_ram,
        "sec-xplat-disk-partition-align": fn_check_part,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "edid_bw": "sec-xplat-display-edid-parse",
        "espanso": "sec-xplat-espanso-yaml-lint",
        "font_dp": "sec-xplat-font-duplicate-audit",
        "git_cfg": "sec-xplat-git-config-audit",
        "ad_host": "sec-xplat-local-hosts-adblock",
    }

    def fn_check_edid(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["width"], 640, 15360)
        h = u.int_in(d["height"], 480, 8640)
        r = u.int_in(d["hz"], 24, 540)
        b = u.int_in(d["bpc"], 6, 12)
        l = u.int_in(d["link_gbps_x10"], 10, 800)
        if any(x is None for x in (w, h, r, b, l)):
            return u.inv(tid, "bad_input")
        bw = rhe(w * h * r * b * 3, 10**8)
        return {
            "task_id": tid,
            "status": "valid",
            "req_gbps_x10": bw,
            "fits_link": bw <= l,
        }

    def fn_check_esp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = d["matches_yaml"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        for ch in body:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        items = [p.strip() for p in body.split(";")]
        if len(items) < 1 or len(items) > 50:
            return u.inv(tid, "bad_input")
        seen = set()
        dup_s = set()
        emp_s = set()
        for it in items:
            if not it:
                return u.inv(tid, "bad_input")
            bits = it.split("|")
            if len(bits) != 2:
                return u.inv(tid, "bad_input")
            a, b = bits[0].strip(), bits[1].strip()
            if not a.startswith("trigger=") or not b.startswith("replace="):
                return u.inv(tid, "bad_input")
            trig = a[8:].strip()
            repl = b[8:].strip()
            if not trig or len(trig) > 40 or any(c.isspace() for c in trig):
                return u.inv(tid, "bad_input")
            if trig in seen:
                dup_s.add(trig)
            else:
                seen.add(trig)
            if len(repl) == 0:
                emp_s.add(trig)
        d_list = sorted(dup_s)
        e_list = sorted(emp_s)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(items),
            "dup_triggers": d_list,
            "empty_triggers": e_list,
            "yaml_clean": (not d_list) and (not e_list),
        }

    def fn_check_fnt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files"], 1, 10000)
        uf = u.int_in(d["uniq_face"], 1, 10000)
        s = u.int_in(d["sys_dups"], 0, 10000)
        if any(x is None for x in (f, uf, s)) or uf > f or s > (f - uf):
            return u.inv(tid, "bad_input")
        td = f - uf
        return {
            "task_id": tid,
            "status": "valid",
            "total_dups": td,
            "user_dups": td - s,
            "clean_fonts": td == 0,
        }

    def fn_check_git(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = d["gpg_sign"]
        e = d["has_email"]
        h = u.int_in(d["http_urls"], 0, 200)
        if not isinstance(g, bool) or not isinstance(e, bool) or h is None:
            return u.inv(tid, "bad_input")
        t = h == 0
        return {
            "task_id": tid,
            "status": "valid",
            "tls_clean": t,
            "git_secure": g and e and t,
        }

    def fn_check_adh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["block_cnt"], 1, 5000000)
        a = u.int_in(d["allow_cnt"], 0, 500000)
        dp = u.int_in(d["dup_cnt"], 0, 5000000)
        if any(x is None for x in (b, a, dp)) or dp >= b:
            return u.inv(tid, "bad_input")
        u_cnt = b - dp
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_blocked": u_cnt,
            "final_entries": u_cnt - a if u_cnt > a else 0,
        }

    CHECK_FNS = {
        "sec-xplat-display-edid-parse": fn_check_edid,
        "sec-xplat-espanso-yaml-lint": fn_check_esp,
        "sec-xplat-font-duplicate-audit": fn_check_fnt,
        "sec-xplat-git-config-audit": fn_check_git,
        "sec-xplat-local-hosts-adblock": fn_check_adh,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "nvim_lk": "sec-xplat-neovim-lazy-lock",
        "obs_plg": "sec-xplat-obsidian-plugin-audit",
        "bak_ver": "sec-xplat-os-backup-verify",
        "nvme_tb": "sec-xplat-raid-smart-tbw-calc",
        "ray_cmd": "sec-xplat-raycast-alfred-json",
    }

    def fn_check_nvim(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["locked"], 1, 500)
        s = u.int_in(d["spec_cnt"], 1, 500)
        b = u.int_in(d["bad_sha"], 0, 500)
        if any(x is None for x in (l, s, b)) or b > l:
            return u.inv(tid, "bad_input")
        op = l - s if l > s else 0
        ul = s - l if s > l else 0
        return {
            "task_id": tid,
            "status": "valid",
            "orphans": op,
            "unlocked": ul,
            "lock_clean": (l == s) and (b == 0),
        }

    def fn_check_obs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["enabled"], 0, 200)
        s = u.int_in(d["sync_risk"], 0, 200)
        m = u.int_in(d["max_plg"], 1, 100)
        if any(x is None for x in (e, s, m)) or s > e:
            return u.inv(tid, "bad_input")
        bl = e > m
        return {
            "task_id": tid,
            "status": "valid",
            "bloated": bl,
            "vault_clean": (not bl) and (s == 0),
        }

    def fn_check_bak(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_files"], 1, 1000)
        f = u.int_in(d["found_files"], 0, 1000)
        a = u.int_in(d["age_hrs"], 0, 10000)
        m = u.int_in(d["max_hrs"], 1, 1000)
        if any(x is None for x in (r, f, a, m)) or f > r:
            return u.inv(tid, "bad_input")
        gap = r - f
        fr = a <= m
        return {
            "task_id": tid,
            "status": "valid",
            "missing_files": gap,
            "fresh": fr,
            "backup_ok": gap == 0 and fr,
        }

    def fn_check_nvme(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        k = u.int_in(d["duw_k"], 1, 10**8)
        t = u.int_in(d["tbw_spec"], 50, 50000)
        if k is None or t is None:
            return u.inv(tid, "bad_input")
        w10 = rhe(k * 512, 100000)
        bps = rhe(w10 * 1000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "written_tb_x10": w10,
            "used_bps": bps,
            "warn_wear": bps >= 8000,
        }

    def fn_check_ray(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cmds"], 1, 500)
        o = u.int_in(d["schema_ok_cnt"], 0, 500)
        b = u.int_in(d["bad_args"], 0, 500)
        if any(x is None for x in (c, o, b)) or o > c:
            return u.inv(tid, "bad_input")
        rem = c - o
        return {
            "task_id": tid,
            "status": "valid",
            "bad_schema": rem,
            "scripts_ok": rem == 0 and b == 0,
        }

    CHECK_FNS = {
        "sec-xplat-neovim-lazy-lock": fn_check_nvim,
        "sec-xplat-obsidian-plugin-audit": fn_check_obs,
        "sec-xplat-os-backup-verify": fn_check_bak,
        "sec-xplat-raid-smart-tbw-calc": fn_check_nvme,
        "sec-xplat-raycast-alfred-json": fn_check_ray,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "stow_l": "sec-xplat-stow-symlink-audit",
        "sieve_r": "sec-xplat-thunderbird-sieve",
        "usb_pwr": "sec-xplat-usb-lsusb-power-plan",
        "vsc_ext": "sec-xplat-vscode-ext-bloat",
    }

    def fn_check_stw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pkg_files"], 1, 5000)
        c = u.int_in(d["collisions"], 0, 5000)
        b = u.int_in(d["broken_lnk"], 0, 5000)
        if any(x is None for x in (p, c, b)) or c > p:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "safe_links": p - c,
            "stow_ready": c == 0 and b == 0,
        }

    def fn_check_siv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["filters"], 1, 500)
        m = u.int_in(d["mapped"], 0, 500)
        r = u.int_in(d["regex_cnt"], 0, 500)
        if any(x is None for x in (f, m, r)) or m > f or r > m:
            return u.inv(tid, "bad_input")
        rem = f - m
        return {
            "task_id": tid,
            "status": "valid",
            "unmapped": rem,
            "needs_regex_ext": r >= 1,
            "full_export": rem == 0,
        }

    def fn_check_usb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dw = u.int_in(d["draw_ma"], 0, 10000)
        bd = u.int_in(d["budget_ma"], 100, 10000)
        u2 = u.int_in(d["usb2_devs"], 0, 32)
        if any(x is None for x in (dw, bd, u2)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "margin_ma": bd - dw,
            "power_ok": dw <= bd,
            "has_usb2_limit": u2 >= 1,
        }

    def fn_check_vsc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["ext_cnt"], 0, 300)
        m = u.int_in(d["max_ext"], 1, 200)
        t = d["telem_off"]
        if e is None or m is None or not isinstance(t, bool):
            return u.inv(tid, "bad_input")
        ov = e - m if e > m else 0
        return {
            "task_id": tid,
            "status": "valid",
            "over_cap": ov,
            "ide_clean": (ov == 0) and t,
        }

    CHECK_FNS = {
        "sec-xplat-stow-symlink-audit": fn_check_stw,
        "sec-xplat-thunderbird-sieve": fn_check_siv,
        "sec-xplat-usb-lsusb-power-plan": fn_check_usb,
        "sec-xplat-vscode-ext-bloat": fn_check_vsc,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Windows .wslconfig & /etc/wsl.conf to RAM cap & systemd lint": "sec-win-wslconfig-memory-lint",
  "Browser extension MV3 manifest.json list to permission audit": "sec-xplat-browser-ext-manifest",
  "chezmoi dotfiles repo & .tmpl files to template var & OS lint": "sec-xplat-chezmoi-tmpl-lint",
  "dmidecode -t memory dump to DIMM slot, speed & upgrade plan": "sec-xplat-desktop-ram-upgrade",
  "parted / fdisk / diskutil partition table to 1MiB align check": "sec-xplat-disk-partition-align",
  "Monitor edid-decode / xrandr dump to bandwidth & Hz check": "sec-xplat-display-edid-parse",
  "Espanso text-expander match YAML to duplicate trigger lint": "sec-xplat-espanso-yaml-lint",
  "User & system font file listing to duplicate family/weight map": "sec-xplat-font-duplicate-audit",
  "~/.gitconfig & includeIf files to GPG signing & URL lint": "sec-xplat-git-config-audit",
  "Multiple blocklist & allowlist files to clean hosts file merge": "sec-xplat-local-hosts-adblock",
  "Neovim lazy-lock.json + plugin specs to SHA & orphan audit": "sec-xplat-neovim-lazy-lock",
  "Obsidian community-plugins.json & manifests to sync & bloat": "sec-xplat-obsidian-plugin-audit",
  "Home-dir snapshot tree + critical dotfile checklist to verify": "sec-xplat-os-backup-verify",
  "NVMe Data Units Written & warranty TBW spec to endurance %": "sec-xplat-raid-smart-tbw-calc",
  "Raycast / Alfred script command headers to schema & arg lint": "sec-xplat-raycast-alfred-json",
  "GNU Stow package tree + target home listing to collision plan": "sec-xplat-stow-symlink-audit",
  "Thunderbird msgFilterRules.dat to RFC 5228 Sieve script": "sec-xplat-thunderbird-sieve",
  "lsusb -v / ioreg USB hub tree to bus mA & USB2 bottleneck": "sec-xplat-usb-lsusb-power-plan",
  "VS Code extensions list + settings.json to bloat & telemetry": "sec-xplat-vscode-ext-bloat"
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
