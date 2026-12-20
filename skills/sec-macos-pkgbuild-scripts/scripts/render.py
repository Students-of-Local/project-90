#!/usr/bin/env python3
"""Deterministic renderer for sec-macos-pkgbuild-scripts."""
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
  "sec-macos-pkgbuild-scripts": "sec-macos-pkgbuild-scripts",
  "sec-macos-pmset-battery-audit": "sec-macos-pmset-battery-audit",
  "sec-macos-sandbox-sbpl-lint": "sec-macos-sandbox-sbpl-lint",
  "sec-macos-spctl-notarize-parse": "sec-macos-spctl-notarize-parse",
  "sec-macos-spotlight-exclude": "sec-macos-spotlight-exclude",
  "sec-macos-time-machine-excl": "sec-macos-time-machine-excl",
  "sec-macos-vm-utms-utm-config": "sec-macos-vm-utms-utm-config",
  "sec-macos-yabai-skhd-lint": "sec-macos-yabai-skhd-lint",
  "sec-macos-zsh-path-helper": "sec-macos-zsh-path-helper",
  "sec-win-autohotkey-v2-lint": "sec-win-autohotkey-v2-lint",
  "sec-win-batterycfg-report-parse": "sec-win-batterycfg-report-parse",
  "sec-win-bitlocker-tpm-audit": "sec-win-bitlocker-tpm-audit",
  "sec-win-choco-winget-diff": "sec-win-choco-winget-diff",
  "sec-win-defender-excl-audit": "sec-win-defender-excl-audit",
  "sec-win-hosts-dns-cache-lint": "sec-win-hosts-dns-cache-lint",
  "sec-win-powershell-profile": "sec-win-powershell-profile",
  "sec-win-scoop-bucket-audit": "sec-win-scoop-bucket-audit",
  "sec-win-smartscreen-uac-audit": "sec-win-smartscreen-uac-audit",
  "sec-win-terminal-json-lint": "sec-win-terminal-json-lint"
}
REQ_FIELDS = {
  "sec-macos-pkgbuild-scripts": [
    "dist_xml",
    "postinstall"
  ],
  "sec-macos-pmset-battery-audit": [
    "prevent_cnt",
    "idle_min",
    "max_idle"
  ],
  "sec-macos-sandbox-sbpl-lint": [
    "open_p",
    "close_p",
    "deny_def"
  ],
  "sec-macos-spctl-notarize-parse": [
    "signed",
    "notarized",
    "hardened"
  ],
  "sec-macos-spotlight-exclude": [
    "dirs_tot",
    "build_dirs",
    "excl_dirs"
  ],
  "sec-macos-time-machine-excl": [
    "total_gb",
    "bloat_gb",
    "excl_gb"
  ],
  "sec-macos-vm-utms-utm-config": [
    "plist_xml",
    "host_gb",
    "host_cpu"
  ],
  "sec-macos-yabai-skhd-lint": [
    "binds",
    "uniq_binds",
    "sip_dep"
  ],
  "sec-macos-zsh-path-helper": [
    "entries",
    "uniq_entries",
    "brew_first"
  ],
  "sec-win-autohotkey-v2-lint": [
    "has_req_v2",
    "v1_cmds",
    "dup_keys"
  ],
  "sec-win-batterycfg-report-parse": [
    "report_xml"
  ],
  "sec-win-bitlocker-tpm-audit": [
    "xts256",
    "tpm2",
    "prot_on"
  ],
  "sec-win-choco-winget-diff": [
    "choco_xml",
    "winget_map"
  ],
  "sec-win-defender-excl-audit": [
    "excl_cnt",
    "root_excl",
    "tamper_on"
  ],
  "sec-win-hosts-dns-cache-lint": [
    "hosts_cnt",
    "uniq_hosts",
    "bad_ips"
  ],
  "sec-win-powershell-profile": [
    "ps_script",
    "max_ms"
  ],
  "sec-win-scoop-bucket-audit": [
    "buckets",
    "stale_bkt",
    "broken_shim"
  ],
  "sec-win-smartscreen-uac-audit": [
    "uac_lvl",
    "smbv1_on",
    "smart_on"
  ],
  "sec-win-terminal-json-lint": [
    "profiles",
    "uniq_guid",
    "dup_bind"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-macos-pkgbuild-scripts": [
    "dist_xml",
    "postinstall"
  ],
  "sec-macos-pmset-battery-audit": [
    "idle_min",
    "max_idle",
    "prevent_cnt"
  ],
  "sec-macos-sandbox-sbpl-lint": [
    "close_p",
    "deny_def",
    "open_p"
  ],
  "sec-macos-spctl-notarize-parse": [
    "hardened",
    "notarized",
    "signed"
  ],
  "sec-macos-spotlight-exclude": [
    "build_dirs",
    "dirs_tot",
    "excl_dirs"
  ],
  "sec-macos-time-machine-excl": [
    "bloat_gb",
    "excl_gb",
    "total_gb"
  ],
  "sec-macos-vm-utms-utm-config": [
    "host_cpu",
    "host_gb",
    "plist_xml"
  ],
  "sec-macos-yabai-skhd-lint": [
    "binds",
    "sip_dep",
    "uniq_binds"
  ],
  "sec-macos-zsh-path-helper": [
    "brew_first",
    "entries",
    "uniq_entries"
  ],
  "sec-win-autohotkey-v2-lint": [
    "dup_keys",
    "has_req_v2",
    "v1_cmds"
  ],
  "sec-win-batterycfg-report-parse": [
    "report_xml"
  ],
  "sec-win-bitlocker-tpm-audit": [
    "prot_on",
    "tpm2",
    "xts256"
  ],
  "sec-win-choco-winget-diff": [
    "choco_xml",
    "winget_map"
  ],
  "sec-win-defender-excl-audit": [
    "excl_cnt",
    "root_excl",
    "tamper_on"
  ],
  "sec-win-hosts-dns-cache-lint": [
    "bad_ips",
    "hosts_cnt",
    "uniq_hosts"
  ],
  "sec-win-powershell-profile": [
    "max_ms",
    "ps_script"
  ],
  "sec-win-scoop-bucket-audit": [
    "broken_shim",
    "buckets",
    "stale_bkt"
  ],
  "sec-win-smartscreen-uac-audit": [
    "smart_on",
    "smbv1_on",
    "uac_lvl"
  ],
  "sec-win-terminal-json-lint": [
    "dup_bind",
    "profiles",
    "uniq_guid"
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
        "pkg_aud": "sec-macos-pkgbuild-scripts",
        "pmset_q": "sec-macos-pmset-battery-audit",
        "sbpl_ln": "sec-macos-sandbox-sbpl-lint",
        "spctl_q": "sec-macos-spctl-notarize-parse",
        "spot_ex": "sec-macos-spotlight-exclude",
    }

    def fn_render_pkg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        dx = d["dist_xml"]
        pi = d["postinstall"]
        if type(dx) is not str or type(pi) is not str or not dx.isascii() or not pi.isascii():
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in dx + pi):
            return u.inv(tid, "bad_input")
        s = dx.strip()
        if not (s.startswith("<dist ") and s.endswith("/>")):
            return u.inv(tid, "bad_input")
        kv = {}
        for tok in s[6:-2].strip().split():
            if "=" not in tok:
                return u.inv(tid, "bad_input")
            ak, av = tok.split("=", 1)
            if len(av) < 3 or av[0] != "'" or av[-1] != "'" or ak in kv:
                return u.inv(tid, "bad_input")
            kv[ak] = av[1:-1]
        if set(kv.keys()) != {"auth", "signed", "domains"}:
            return u.inv(tid, "bad_input")
        if kv["auth"] not in ("none", "root") or kv["signed"] not in ("true", "false") or kv["domains"] not in ("user", "local"):
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in pi.strip().split(";") if ln.strip()]
        if not (1 <= len(lines) <= 10):
            return u.inv(tid, "bad_input")
        net_c = pipe_c = priv_c = 0
        shells = ("sh", "bash", "zsh", "dash", "ash")
        for ln in lines:
            low = ln.lower()
            has_net = ("curl " in low) or ("wget " in low)
            if has_net:
                net_c += 1
            if has_net and "|" in low:
                rhs = low.split("|", 1)[1].strip().split()
                if rhs and rhs[0] in shells:
                    pipe_c += 1
            if ("sudo " in low) or ("chmod 777" in low) or ("chown root" in low):
                priv_c += 1
        signed = kv["signed"] == "true"
        root_req = kv["auth"] == "root"
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(lines),
            "signed_dev": signed,
            "root_req": root_req,
            "net_fetch_count": net_c,
            "pipe_exec_count": pipe_c,
            "priv_esc_count": priv_c,
            "pkg_safe": signed and (not root_req) and net_c == 0 and pipe_c == 0 and priv_c == 0,
        }

    def fn_render_pms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["prevent_cnt"], 0, 100)
        im = u.int_in(d["idle_min"], 0, 1440)
        mx = u.int_in(d["max_idle"], 1, 1440)
        if None in (pc, im, mx):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "sleep_blocked": pc > 0,
            "idle_ok": im <= mx,
            "bat_ok": (pc == 0) and (im <= mx),
        }

    def fn_render_sbpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["open_p"], 1, 10000)
        cp = u.int_in(d["close_p"], 1, 10000)
        dd = d["deny_def"]
        if None in (op, cp) or type(dd) is not bool:
            return u.inv(tid, "bad_input")
        bal = op == cp
        return {
            "task_id": tid,
            "status": "valid",
            "balanced": bal,
            "delta": op - cp,
            "profile_ok": bal and dd,
        }

    def fn_render_spctl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sg = d["signed"]
        nt = d["notarized"]
        hr = d["hardened"]
        if any(type(x) is not bool for x in (sg, nt, hr)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "gatekeeper_pass": sg and nt and hr,
            "missing_cnt": (0 if sg else 1) + (0 if nt else 1) + (0 if hr else 1),
        }

    def fn_render_spot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["dirs_tot"], 1, 10000)
        bd = u.int_in(d["build_dirs"], 0, 10000)
        ex = u.int_in(d["excl_dirs"], 0, 10000)
        if None in (dt, bd, ex) or bd > dt or ex > bd:
            return u.inv(tid, "bad_input")
        unexcl = bd - ex
        return {
            "task_id": tid,
            "status": "valid",
            "unexcl_dirs": unexcl,
            "clean_index": unexcl == 0,
        }

    RENDER_FNS = {
        "sec-macos-pkgbuild-scripts": fn_render_pkg,
        "sec-macos-pmset-battery-audit": fn_render_pms,
        "sec-macos-sandbox-sbpl-lint": fn_render_sbpl,
        "sec-macos-spctl-notarize-parse": fn_render_spctl,
        "sec-macos-spotlight-exclude": fn_render_spot,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "tm_exc": "sec-macos-time-machine-excl",
        "utm_vm": "sec-macos-vm-utms-utm-config",
        "yabai_l": "sec-macos-yabai-skhd-lint",
        "zsh_pth": "sec-macos-zsh-path-helper",
    }

    def fn_render_tm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tg = u.int_in(d["total_gb"], 1, 100000)
        bg = u.int_in(d["bloat_gb"], 0, 100000)
        eg = u.int_in(d["excl_gb"], 0, 100000)
        if None in (tg, bg, eg) or bg > tg or eg > bg:
            return u.inv(tid, "bad_input")
        net_gb = tg - eg
        rem_bloat = bg - eg
        return {
            "task_id": tid,
            "status": "valid",
            "backup_gb": net_gb,
            "rem_bloat_gb": rem_bloat,
            "lean_backup": rem_bloat == 0,
        }

    def fn_render_utm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["plist_xml"]
        hg = u.int_in(d["host_gb"], 4, 1024)
        hc = u.int_in(d["host_cpu"], 2, 128)
        if None in (hg, hc) or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (len(s) <= 400 and s.startswith("<plist>") and s.endswith("</plist>")):
            return u.inv(tid, "bad_input")
        body = s[7:-8]
        tags = ("ram_mb", "cpu", "arch", "virtiofs", "net")
        vals = {}
        pos = 0
        for tg in tags:
            op, cl = "<" + tg + ">", "</" + tg + ">"
            i1 = body.find(op, pos)
            i2 = body.find(cl, pos)
            if i1 != pos or i2 == -1:
                return u.inv(tid, "bad_input")
            vals[tg] = body[i1 + len(op):i2].strip()
            pos = i2 + len(cl)
        if pos != len(body):
            return u.inv(tid, "bad_input")
        rmb = u.csv_int(vals["ram_mb"], 512, 524288)
        vc = u.csv_int(vals["cpu"], 1, 128)
        if None in (rmb, vc) or vals["arch"] not in ("arm64", "x86_64") or vals["virtiofs"] not in ("off", "ro", "rw") or vals["net"] not in ("shared", "hostonly", "bridged"):
            return u.inv(tid, "bad_input")
        ram_ok = rmb * 2 <= hg * 1024
        cpu_ok = vc <= hc - 1
        fs_safe = vals["virtiofs"] != "rw"
        return {
            "task_id": tid,
            "status": "valid",
            "ram_mb": rmb,
            "vm_cpu": vc,
            "ram_ok": ram_ok,
            "cpu_ok": cpu_ok,
            "fs_safe": fs_safe,
            "vm_safe": ram_ok and cpu_ok and fs_safe,
        }

    def fn_render_yab(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["binds"], 1, 500)
        ub = u.int_in(d["uniq_binds"], 1, 500)
        sd = d["sip_dep"]
        if None in (bd, ub) or ub > bd or type(sd) is not bool:
            return u.inv(tid, "bad_input")
        col = bd - ub
        return {
            "task_id": tid,
            "status": "valid",
            "collisions": col,
            "sip_clean": not sd,
            "lint_pass": (col == 0) and (not sd),
        }

    def fn_render_zsh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entries"], 1, 200)
        ue = u.int_in(d["uniq_entries"], 1, 200)
        bf = d["brew_first"]
        if None in (en, ue) or ue > en or type(bf) is not bool:
            return u.inv(tid, "bad_input")
        dups = en - ue
        return {
            "task_id": tid,
            "status": "valid",
            "dup_cnt": dups,
            "path_clean": (dups == 0) and bf,
        }

    RENDER_FNS = {
        "sec-macos-time-machine-excl": fn_render_tm,
        "sec-macos-vm-utms-utm-config": fn_render_utm,
        "sec-macos-yabai-skhd-lint": fn_render_yab,
        "sec-macos-zsh-path-helper": fn_render_zsh,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "ahk_v2": "sec-win-autohotkey-v2-lint",
        "bat_rp": "sec-win-batterycfg-report-parse",
        "bitlck": "sec-win-bitlocker-tpm-audit",
        "winget": "sec-win-choco-winget-diff",
        "defend": "sec-win-defender-excl-audit",
    }

    def fn_render_ahk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        v2 = d["has_req_v2"]
        v1 = u.int_in(d["v1_cmds"], 0, 500)
        dk = u.int_in(d["dup_keys"], 0, 500)
        if type(v2) is not bool or None in (v1, dk):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "issues": v1 + dk + (0 if v2 else 1),
            "v2_clean": v2 and (v1 == 0) and (dk == 0),
        }

    def fn_render_bat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["report_xml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (len(s) <= 400 and s.startswith("<br>") and s.endswith("</br>")):
            return u.inv(tid, "bad_input")
        body = s[4:-5]
        vals = {}
        pos = 0
        for tg in ("id", "chem", "des", "full", "cyc"):
            op, cl = "<" + tg + ">", "</" + tg + ">"
            i1 = body.find(op, pos)
            i2 = body.find(cl, pos)
            if i1 != pos or i2 == -1:
                return u.inv(tid, "bad_input")
            vals[tg] = body[i1 + len(op):i2].strip()
            pos = i2 + len(cl)
        if pos != len(body):
            return u.inv(tid, "bad_input")
        if not (1 <= len(vals["id"]) <= 16) or not vals["id"].isalnum() or vals["chem"] not in ("LION", "LIP", "NIMH"):
            return u.inv(tid, "bad_input")
        ds = u.csv_int(vals["des"], 10000, 200000)
        fl = u.csv_int(vals["full"], 1000, 200000)
        cy = u.csv_int(vals["cyc"], 0, 5000)
        if None in (ds, fl, cy) or fl > ds:
            return u.inv(tid, "bad_input")
        hb = u.div_he(fl * 10000, ds)
        return {
            "task_id": tid,
            "status": "valid",
            "bat_id": vals["id"],
            "chem": vals["chem"],
            "health_bps": hb,
            "wear_bps": 10000 - hb,
            "lost_mwh": ds - fl,
            "cycles": cy,
            "replace_soon": hb < 8000 or cy >= 800,
        }

    def fn_render_bitl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a, b, c = d["xts256"], d["tpm2"], d["prot_on"]
        if any(type(x) is not bool for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": a and b and c,
            "gaps": (0 if a else 1) + (0 if b else 1) + (0 if c else 1),
        }

    def fn_render_wg(tid, d, u):
        def is_pinned(ver):
            if not ver or ver == "latest":
                return False
            ps = ver.split(".")
            return 2 <= len(ps) <= 4 and all(u.digits(p) for p in ps)

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cx = d["choco_xml"]
        wm = d["winget_map"]
        if type(cx) is not str or type(wm) is not str or not cx.isascii() or not wm.isascii():
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in cx + wm):
            return u.inv(tid, "bad_input")
        s = cx.strip()
        if not (len(s) <= 800 and s.startswith("<pkgs>") and s.endswith("</pkgs>")):
            return u.inv(tid, "bad_input")
        wmap = {}
        if wm.strip() != "none":
            for seg in wm.strip().split(","):
                if "=" not in seg:
                    return u.inv(tid, "bad_input")
                ak, av = seg.split("=", 1)
                if not ak or not av or ak in wmap or "." not in av:
                    return u.inv(tid, "bad_input")
                wmap[ak] = av
        body = s[6:-7].strip()
        if not body:
            return u.inv(tid, "bad_input")
        pos = 0
        pkgs = {}
        while pos < len(body):
            while pos < len(body) and body[pos] == " ":
                pos += 1
            if pos >= len(body):
                break
            if not body.startswith("<p ", pos):
                return u.inv(tid, "bad_input")
            end = body.find("/>", pos + 3)
            if end == -1:
                return u.inv(tid, "bad_input")
            kv = {}
            for tok in body[pos + 3:end].strip().split():
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if len(av) < 3 or av[0] != "'" or av[-1] != "'" or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av[1:-1]
            if "id" not in kv or not set(kv.keys()).issubset({"id", "v"}) or kv["id"] in pkgs:
                return u.inv(tid, "bad_input")
            pkgs[kv["id"]] = kv.get("v", "")
            if len(pkgs) > 15:
                return u.inv(tid, "bad_input")
            pos = end + 2
        if not pkgs:
            return u.inv(tid, "bad_input")
        mapped = sum(1 for k in pkgs if k in wmap)
        pinned = sum(1 for v in pkgs.values() if is_pinned(v))
        unm = len(pkgs) - mapped
        return {
            "task_id": tid,
            "status": "valid",
            "choco_count": len(pkgs),
            "mapped_count": mapped,
            "unmapped_count": unm,
            "pinned_count": pinned,
            "map_bps": u.div_he(mapped * 10000, len(pkgs)),
            "migration_ready": unm == 0 and pinned == len(pkgs),
        }

    def fn_render_def(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["excl_cnt"], 0, 200)
        re = u.int_in(d["root_excl"], 0, 200)
        tp = d["tamper_on"]
        if None in (ec, re) or re > ec or type(tp) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "broad_risk": re > 0,
            "defender_ok": (re == 0) and tp,
        }

    RENDER_FNS = {
        "sec-win-autohotkey-v2-lint": fn_render_ahk,
        "sec-win-batterycfg-report-parse": fn_render_bat,
        "sec-win-bitlocker-tpm-audit": fn_render_bitl,
        "sec-win-choco-winget-diff": fn_render_wg,
        "sec-win-defender-excl-audit": fn_render_def,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "dns_hst": "sec-win-hosts-dns-cache-lint",
        "ps_prof": "sec-win-powershell-profile",
        "scoop_b": "sec-win-scoop-bucket-audit",
        "uac_smb": "sec-win-smartscreen-uac-audit",
        "wt_json": "sec-win-terminal-json-lint",
    }

    def fn_render_dhst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hc = u.int_in(d["hosts_cnt"], 1, 50000)
        uh = u.int_in(d["uniq_hosts"], 1, 50000)
        bi = u.int_in(d["bad_ips"], 0, 50000)
        if None in (hc, uh, bi) or uh > hc or bi > hc:
            return u.inv(tid, "bad_input")
        dups = hc - uh
        return {
            "task_id": tid,
            "status": "valid",
            "conflicts": dups,
            "hosts_clean": (dups == 0) and (bi == 0),
        }

    def fn_render_psp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["ps_script"]
        mm = u.int_in(d["max_ms"], 50, 10000)
        if mm is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.strip().split("|") if ln.strip()]
        if not (1 <= len(lines) <= 15):
            return u.inv(tid, "bad_input")
        iex = imp = heavy = other = 0
        heavy_toks = ("conda ", "nvm ", "oh-my-posh", "starship init", "pyenv ")
        iex_toks = ("iex ", "iex(", "invoke-expression", "downloadstring(")
        for ln in lines:
            low = ln.lower()
            if any(t in low for t in iex_toks):
                iex += 1
            if low.startswith("import-module "):
                imp += 1
            elif any(t in low for t in heavy_toks):
                heavy += 1
            else:
                other += 1
        est = imp * 120 + heavy * 180 + other * 15
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(lines),
            "iex_hits": iex,
            "import_count": imp,
            "heavy_init_count": heavy,
            "est_start_ms": est,
            "fast_start": est <= mm,
            "profile_ok": iex == 0 and est <= mm,
        }

    def fn_render_scp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["buckets"], 1, 100)
        sb = u.int_in(d["stale_bkt"], 0, 100)
        bs = u.int_in(d["broken_shim"], 0, 500)
        if None in (bk, sb, bs) or sb > bk:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "active_bkt": bk - sb,
            "scoop_ok": (sb == 0) and (bs == 0),
        }

    def fn_render_uac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ul = u.int_in(d["uac_lvl"], 0, 3)
        sm = d["smbv1_on"]
        ss = d["smart_on"]
        if ul is None or type(sm) is not bool or type(ss) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "uac_ok": ul >= 2,
            "hardened": (ul >= 2) and (not sm) and ss,
        }

    def fn_render_wtj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["profiles"], 1, 200)
        ug = u.int_in(d["uniq_guid"], 1, 200)
        db = u.int_in(d["dup_bind"], 0, 500)
        if None in (pr, ug, db) or ug > pr:
            return u.inv(tid, "bad_input")
        g_dup = pr - ug
        return {
            "task_id": tid,
            "status": "valid",
            "guid_dups": g_dup,
            "cfg_valid": (g_dup == 0) and (db == 0),
        }

    RENDER_FNS = {
        "sec-win-hosts-dns-cache-lint": fn_render_dhst,
        "sec-win-powershell-profile": fn_render_psp,
        "sec-win-scoop-bucket-audit": fn_render_scp,
        "sec-win-smartscreen-uac-audit": fn_render_uac,
        "sec-win-terminal-json-lint": fn_render_wtj,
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
