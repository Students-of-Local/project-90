#!/usr/bin/env python3
"""Clean-room independent verifier for sec-macos-pkgbuild-scripts."""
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

    def fn_check_pkg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        dx = d["dist_xml"]
        pi = d["postinstall"]
        if type(dx) is not str or type(pi) is not str:
            return u.inv(tid, "bad_input")
        for ch in dx + pi:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = dx.strip()
        if s[:6] != "<dist " or s[-2:] != "/>":
            return u.inv(tid, "bad_input")
        am = {}
        for seg in s[6:-2].strip().split():
            ep = seg.find("=")
            if ep <= 0:
                return u.inv(tid, "bad_input")
            k, v = seg[:ep], seg[ep + 1:]
            if len(v) < 3 or v[0] != "'" or v[-1] != "'" or k in am:
                return u.inv(tid, "bad_input")
            am[k] = v[1:-1]
        if len(am) != 3 or not {"auth", "signed", "domains"}.issubset(am):
            return u.inv(tid, "bad_input")
        if am["auth"] not in {"none", "root"} or am["signed"] not in {"true", "false"} or am["domains"] not in {"user", "local"}:
            return u.inv(tid, "bad_input")
        cmds = [x.strip() for x in pi.strip().split(";") if x.strip()]
        if len(cmds) < 1 or len(cmds) > 10:
            return u.inv(tid, "bad_input")
        nc = pc = pr = 0
        shs = {"sh", "bash", "zsh", "dash", "ash"}
        for cmd in cmds:
            lw = cmd.lower()
            dl = ("curl " in lw) or ("wget " in lw)
            if dl:
                nc += 1
            bar = lw.find("|")
            if dl and bar != -1:
                after = lw[bar + 1:].strip().split()
                if after and after[0] in shs:
                    pc += 1
            if ("sudo " in lw) or ("chmod 777" in lw) or ("chown root" in lw):
                pr += 1
        sg = am["signed"] == "true"
        rr = am["auth"] == "root"
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(cmds),
            "signed_dev": sg,
            "root_req": rr,
            "net_fetch_count": nc,
            "pipe_exec_count": pc,
            "priv_esc_count": pr,
            "pkg_safe": sg and (not rr) and (nc + pc + pr) == 0,
        }

    def fn_check_pms(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prevent_cnt"], 0, 100)
        i = u.int_in(d["idle_min"], 0, 1440)
        m = u.int_in(d["max_idle"], 1, 1440)
        if any(x is None for x in (p, i, m)):
            return u.inv(tid, "bad_input")
        blk = p >= 1
        iok = i <= m
        return {
            "task_id": tid,
            "status": "valid",
            "sleep_blocked": blk,
            "idle_ok": iok,
            "bat_ok": (not blk) and iok,
        }

    def fn_check_sbpl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["open_p"], 1, 10000)
        b = u.int_in(d["close_p"], 1, 10000)
        df = d["deny_def"]
        if a is None or b is None or not isinstance(df, bool):
            return u.inv(tid, "bad_input")
        diff = a - b
        return {
            "task_id": tid,
            "status": "valid",
            "balanced": diff == 0,
            "delta": diff,
            "profile_ok": (diff == 0) and df,
        }

    def fn_check_spctl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a, b, c = d["signed"], d["notarized"], d["hardened"]
        if not (isinstance(a, bool) and isinstance(b, bool) and isinstance(c, bool)):
            return u.inv(tid, "bad_input")
        m = 3 - int(a) - int(b) - int(c)
        return {
            "task_id": tid,
            "status": "valid",
            "gatekeeper_pass": m == 0,
            "missing_cnt": m,
        }

    def fn_check_spot(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["dirs_tot"], 1, 10000)
        b = u.int_in(d["build_dirs"], 0, 10000)
        e = u.int_in(d["excl_dirs"], 0, 10000)
        if any(x is None for x in (t, b, e)) or b > t or e > b:
            return u.inv(tid, "bad_input")
        rem = b - e
        return {
            "task_id": tid,
            "status": "valid",
            "unexcl_dirs": rem,
            "clean_index": rem == 0,
        }

    CHECK_FNS = {
        "sec-macos-pkgbuild-scripts": fn_check_pkg,
        "sec-macos-pmset-battery-audit": fn_check_pms,
        "sec-macos-sandbox-sbpl-lint": fn_check_sbpl,
        "sec-macos-spctl-notarize-parse": fn_check_spctl,
        "sec-macos-spotlight-exclude": fn_check_spot,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "tm_exc": "sec-macos-time-machine-excl",
        "utm_vm": "sec-macos-vm-utms-utm-config",
        "yabai_l": "sec-macos-yabai-skhd-lint",
        "zsh_pth": "sec-macos-zsh-path-helper",
    }

    def fn_check_tm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["total_gb"], 1, 100000)
        b = u.int_in(d["bloat_gb"], 0, 100000)
        e = u.int_in(d["excl_gb"], 0, 100000)
        if any(x is None for x in (t, b, e)) or b > t or e > b:
            return u.inv(tid, "bad_input")
        rem = b - e
        return {
            "task_id": tid,
            "status": "valid",
            "backup_gb": t - e,
            "rem_bloat_gb": rem,
            "lean_backup": rem == 0,
        }

    def fn_check_utm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        hg = u.int_in(d["host_gb"], 4, 1024)
        hc = u.int_in(d["host_cpu"], 2, 128)
        txt = d["plist_xml"]
        if hg is None or hc is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = txt.strip()
        if len(s) > 400 or s[:7] != "<plist>" or s[-8:] != "</plist>":
            return u.inv(tid, "bad_input")
        inner = s[7:-8]
        cur = 0
        f = {}
        for k in ("ram_mb", "cpu", "arch", "virtiofs", "net"):
            ot, ct = f"<{k}>", f"</{k}>"
            if not inner.startswith(ot, cur):
                return u.inv(tid, "bad_input")
            j = inner.find(ct, cur + len(ot))
            if j == -1:
                return u.inv(tid, "bad_input")
            f[k] = inner[cur + len(ot):j].strip()
            cur = j + len(ct)
        if cur != len(inner):
            return u.inv(tid, "bad_input")
        rm = u.csv_int(f["ram_mb"], 512, 524288)
        cp = u.csv_int(f["cpu"], 1, 128)
        if rm is None or cp is None or f["arch"] not in {"arm64", "x86_64"} or f["virtiofs"] not in {"off", "ro", "rw"} or f["net"] not in {"shared", "hostonly", "bridged"}:
            return u.inv(tid, "bad_input")
        r_ok = rm <= (hg * 512)
        c_ok = cp < hc
        fs_ok = f["virtiofs"] != "rw"
        return {
            "task_id": tid,
            "status": "valid",
            "ram_mb": rm,
            "vm_cpu": cp,
            "ram_ok": r_ok,
            "cpu_ok": c_ok,
            "fs_safe": fs_ok,
            "vm_safe": r_ok and c_ok and fs_ok,
        }

    def fn_check_yab(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["binds"], 1, 500)
        ub = u.int_in(d["uniq_binds"], 1, 500)
        s = d["sip_dep"]
        if b is None or ub is None or ub > b or not isinstance(s, bool):
            return u.inv(tid, "bad_input")
        dup = b - ub
        return {
            "task_id": tid,
            "status": "valid",
            "collisions": dup,
            "sip_clean": not s,
            "lint_pass": dup == 0 and not s,
        }

    def fn_check_zsh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["entries"], 1, 200)
        un = u.int_in(d["uniq_entries"], 1, 200)
        b = d["brew_first"]
        if n is None or un is None or un > n or not isinstance(b, bool):
            return u.inv(tid, "bad_input")
        dp = n - un
        return {
            "task_id": tid,
            "status": "valid",
            "dup_cnt": dp,
            "path_clean": dp == 0 and b,
        }

    CHECK_FNS = {
        "sec-macos-time-machine-excl": fn_check_tm,
        "sec-macos-vm-utms-utm-config": fn_check_utm,
        "sec-macos-yabai-skhd-lint": fn_check_yab,
        "sec-macos-zsh-path-helper": fn_check_zsh,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "ahk_v2": "sec-win-autohotkey-v2-lint",
        "bat_rp": "sec-win-batterycfg-report-parse",
        "bitlck": "sec-win-bitlocker-tpm-audit",
        "winget": "sec-win-choco-winget-diff",
        "defend": "sec-win-defender-excl-audit",
    }

    def fn_check_ahk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = d["has_req_v2"]
        c = u.int_in(d["v1_cmds"], 0, 500)
        k = u.int_in(d["dup_keys"], 0, 500)
        if not isinstance(r, bool) or c is None or k is None:
            return u.inv(tid, "bad_input")
        tot = c + k + (0 if r else 1)
        return {
            "task_id": tid,
            "status": "valid",
            "issues": tot,
            "v2_clean": tot == 0,
        }

    def fn_check_bat(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["report_xml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = txt.strip()
        if len(s) > 400 or s[:4] != "<br>" or s[-5:] != "</br>":
            return u.inv(tid, "bad_input")
        inner = s[4:-5]
        cur = 0
        f = {}
        for k in ("id", "chem", "des", "full", "cyc"):
            ot, ct = f"<{k}>", f"</{k}>"
            if not inner.startswith(ot, cur):
                return u.inv(tid, "bad_input")
            j = inner.find(ct, cur + len(ot))
            if j == -1:
                return u.inv(tid, "bad_input")
            f[k] = inner[cur + len(ot):j].strip()
            cur = j + len(ct)
        if cur != len(inner):
            return u.inv(tid, "bad_input")
        if len(f["id"]) < 1 or len(f["id"]) > 16 or not f["id"].isalnum() or f["chem"] not in {"LION", "LIP", "NIMH"}:
            return u.inv(tid, "bad_input")
        ds = u.csv_int(f["des"], 10000, 200000)
        fl = u.csv_int(f["full"], 1000, 200000)
        cy = u.csv_int(f["cyc"], 0, 5000)
        if any(x is None for x in (ds, fl, cy)) or fl > ds:
            return u.inv(tid, "bad_input")
        hb = rhe(fl * 10000, ds)
        return {
            "task_id": tid,
            "status": "valid",
            "bat_id": f["id"],
            "chem": f["chem"],
            "health_bps": hb,
            "wear_bps": 10000 - hb,
            "lost_mwh": ds - fl,
            "cycles": cy,
            "replace_soon": (hb < 8000) or (cy >= 800),
        }

    def fn_check_bitl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x, t, p = d["xts256"], d["tpm2"], d["prot_on"]
        if not (isinstance(x, bool) and isinstance(t, bool) and isinstance(p, bool)):
            return u.inv(tid, "bad_input")
        g = 3 - int(x) - int(t) - int(p)
        return {
            "task_id": tid,
            "status": "valid",
            "compliant": g == 0,
            "gaps": g,
        }

    def fn_check_wg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        def semver_ok(v):
            if not v or v == "latest":
                return False
            parts = v.split(".")
            return 2 <= len(parts) <= 4 and all(u.digits(p) for p in parts)

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        cx = d["choco_xml"]
        wm = d["winget_map"]
        if type(cx) is not str or type(wm) is not str:
            return u.inv(tid, "bad_input")
        for ch in cx + wm:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        s = cx.strip()
        if len(s) > 800 or s[:6] != "<pkgs>" or s[-7:] != "</pkgs>":
            return u.inv(tid, "bad_input")
        w_tbl = {}
        if wm.strip() != "none":
            for seg in wm.strip().split(","):
                ep = seg.find("=")
                if ep <= 0 or ep == len(seg) - 1:
                    return u.inv(tid, "bad_input")
                k, v = seg[:ep], seg[ep + 1:]
                if k in w_tbl or "." not in v:
                    return u.inv(tid, "bad_input")
                w_tbl[k] = v
        inner = s[6:-7].strip()
        if not inner:
            return u.inv(tid, "bad_input")
        i = 0
        ln = len(inner)
        seen = {}
        while i < ln:
            while i < ln and inner[i] == " ":
                i += 1
            if i >= ln:
                break
            if inner[i:i + 3] != "<p ":
                return u.inv(tid, "bad_input")
            j = inner.find("/>", i + 3)
            if j == -1:
                return u.inv(tid, "bad_input")
            am = {}
            for part in inner[i + 3:j].strip().split():
                ep = part.find("=")
                if ep <= 0:
                    return u.inv(tid, "bad_input")
                k, v = part[:ep], part[ep + 1:]
                if len(v) < 3 or v[0] != "'" or v[-1] != "'" or k in am:
                    return u.inv(tid, "bad_input")
                am[k] = v[1:-1]
            if "id" not in am or not set(am).issubset({"id", "v"}) or am["id"] in seen:
                return u.inv(tid, "bad_input")
            seen[am["id"]] = am.get("v", "")
            if len(seen) > 15:
                return u.inv(tid, "bad_input")
            i = j + 2
        if not seen:
            return u.inv(tid, "bad_input")
        mp = sum(1 for pid in seen if pid in w_tbl)
        pn = sum(1 for ver in seen.values() if semver_ok(ver))
        tot = len(seen)
        return {
            "task_id": tid,
            "status": "valid",
            "choco_count": tot,
            "mapped_count": mp,
            "unmapped_count": tot - mp,
            "pinned_count": pn,
            "map_bps": rhe(mp * 10000, tot),
            "migration_ready": (mp == tot) and (pn == tot),
        }

    def fn_check_def(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["excl_cnt"], 0, 200)
        r = u.int_in(d["root_excl"], 0, 200)
        t = d["tamper_on"]
        if e is None or r is None or r > e or not isinstance(t, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "broad_risk": r >= 1,
            "defender_ok": (r == 0) and t,
        }

    CHECK_FNS = {
        "sec-win-autohotkey-v2-lint": fn_check_ahk,
        "sec-win-batterycfg-report-parse": fn_check_bat,
        "sec-win-bitlocker-tpm-audit": fn_check_bitl,
        "sec-win-choco-winget-diff": fn_check_wg,
        "sec-win-defender-excl-audit": fn_check_def,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "dns_hst": "sec-win-hosts-dns-cache-lint",
        "ps_prof": "sec-win-powershell-profile",
        "scoop_b": "sec-win-scoop-bucket-audit",
        "uac_smb": "sec-win-smartscreen-uac-audit",
        "wt_json": "sec-win-terminal-json-lint",
    }

    def fn_check_dhst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["hosts_cnt"], 1, 50000)
        uh = u.int_in(d["uniq_hosts"], 1, 50000)
        b = u.int_in(d["bad_ips"], 0, 50000)
        if any(x is None for x in (h, uh, b)) or uh > h or b > h:
            return u.inv(tid, "bad_input")
        cf = h - uh
        return {
            "task_id": tid,
            "status": "valid",
            "conflicts": cf,
            "hosts_clean": cf == 0 and b == 0,
        }

    def fn_check_psp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        lim = u.int_in(d["max_ms"], 50, 10000)
        txt = d["ps_script"]
        if lim is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        stmts = [x.strip() for x in txt.strip().split("|") if x.strip()]
        if len(stmts) < 1 or len(stmts) > 15:
            return u.inv(tid, "bad_input")
        ix = im = hv = ot = 0
        for st in stmts:
            lw = st.lower()
            if ("iex " in lw) or ("iex(" in lw) or ("invoke-expression" in lw) or ("downloadstring(" in lw):
                ix += 1
            if lw[:14] == "import-module ":
                im += 1
            elif ("conda " in lw) or ("nvm " in lw) or ("oh-my-posh" in lw) or ("starship init" in lw) or ("pyenv " in lw):
                hv += 1
            else:
                ot += 1
        ms = 120 * im + 180 * hv + 15 * ot
        return {
            "task_id": tid,
            "status": "valid",
            "line_count": len(stmts),
            "iex_hits": ix,
            "import_count": im,
            "heavy_init_count": hv,
            "est_start_ms": ms,
            "fast_start": ms <= lim,
            "profile_ok": (ix == 0) and (ms <= lim),
        }

    def fn_check_scp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["buckets"], 1, 100)
        s = u.int_in(d["stale_bkt"], 0, 100)
        sh = u.int_in(d["broken_shim"], 0, 500)
        if any(x is None for x in (b, s, sh)) or s > b:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "active_bkt": b - s,
            "scoop_ok": s == 0 and sh == 0,
        }

    def fn_check_uac(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        lv = u.int_in(d["uac_lvl"], 0, 3)
        s1 = d["smbv1_on"]
        sm = d["smart_on"]
        if lv is None or not isinstance(s1, bool) or not isinstance(sm, bool):
            return u.inv(tid, "bad_input")
        uok = lv >= 2
        return {
            "task_id": tid,
            "status": "valid",
            "uac_ok": uok,
            "hardened": uok and (not s1) and sm,
        }

    def fn_check_wtj(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["profiles"], 1, 200)
        g = u.int_in(d["uniq_guid"], 1, 200)
        b = u.int_in(d["dup_bind"], 0, 500)
        if any(x is None for x in (p, g, b)) or g > p:
            return u.inv(tid, "bad_input")
        gd = p - g
        return {
            "task_id": tid,
            "status": "valid",
            "guid_dups": gd,
            "cfg_valid": gd == 0 and b == 0,
        }

    CHECK_FNS = {
        "sec-win-hosts-dns-cache-lint": fn_check_dhst,
        "sec-win-powershell-profile": fn_check_psp,
        "sec-win-scoop-bucket-audit": fn_check_scp,
        "sec-win-smartscreen-uac-audit": fn_check_uac,
        "sec-win-terminal-json-lint": fn_check_wtj,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "macOS .pkg Distribution XML & installer scripts to safety audit": "sec-macos-pkgbuild-scripts",
  "macOS pmset -g custom & assertions to sleep-blocker triage": "sec-macos-pmset-battery-audit",
  "macOS Seatbelt .sb profile to balanced S-expr & deny audit": "sec-macos-sandbox-sbpl-lint",
  "macOS codesign -dvvv & spctl -a output to notarization report": "sec-macos-spctl-notarize-parse",
  "macOS project directory tree to Spotlight indexing exclusion": "sec-macos-spotlight-exclude",
  "macOS project tree + tmutil isexcluded list to bloat exclude": "sec-macos-time-machine-excl",
  "UTM VM config.plist to RAM cap, VirtioFS & CPU topology lint": "sec-macos-vm-utms-utm-config",
  "macOS skhdrc & yabairc dotfiles to hotkey collision & flag lint": "sec-macos-yabai-skhd-lint",
  "/etc/paths + /etc/paths.d + ~/.zprofile to PATH order fix": "sec-macos-zsh-path-helper",
  "AutoHotkey v2 .ahk script to v1 syntax leftovers & hotkey lint": "sec-win-autohotkey-v2-lint",
  "Windows powercfg /batteryreport XML/HTML to wear & cycle card": "sec-win-batterycfg-report-parse",
  "manage-bde -status & Get-Tpm dump to XTS-AES-256 & TPM2 audit": "sec-win-bitlocker-tpm-audit",
  "Chocolatey packages.config to clean Winget manifest migration": "sec-win-choco-winget-diff",
  "Windows Defender Get-MpPreference JSON to broad-exclusion audit": "sec-win-defender-excl-audit",
  "Windows hosts file & ipconfig /displaydns to conflict audit": "sec-win-hosts-dns-cache-lint",
  "PowerShell $PROFILE script to IEX risk & startup bloat audit": "sec-win-powershell-profile",
  "Windows scoop export JSON to unmaintained bucket & shim audit": "sec-win-scoop-bucket-audit",
  "Windows Registry security export JSON to UAC & SMBv1 audit": "sec-win-smartscreen-uac-audit",
  "Windows Terminal settings.json to GUID & keybinding lint": "sec-win-terminal-json-lint"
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
