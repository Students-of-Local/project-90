#!/usr/bin/env python3
"""Clean-room independent verifier for zotero-bibtex-dedupe."""
from __future__ import annotations
from datetime import date
import json
import re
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

def _wild_match(pat: str, text: str) -> bool:
    if len(pat) > 200 or len(text) > 400:
        return False
    memo: dict[tuple[int, int], bool] = {}

    def rec(pi: int, ti: int) -> bool:
        key = (pi, ti)
        if key in memo:
            return memo[key]
        if pi == len(pat):
            res = ti == len(text)
        else:
            c = pat[pi]
            if c == "*":
                if pi + 1 < len(pat) and pat[pi + 1] == "*":
                    k = pi + 2
                    while k < len(pat) and pat[k] == "*":
                        k += 1
                    res = False
                    for x in range(ti, len(text) + 1):
                        if rec(k, x):
                            res = True
                            break
                else:
                    res = rec(pi + 1, ti)
                    if not res and ti < len(text) and text[ti] != "/":
                        res = rec(pi, ti + 1)
            elif ti == len(text):
                res = False
            elif c == "?":
                res = text[ti] != "/" and rec(pi + 1, ti + 1)
            else:
                res = c == text[ti] and rec(pi + 1, ti + 1)
        memo[key] = res
        return res

    return rec(0, 0)


def _gi_rule_match(pat: str, dir_only: bool, path: str) -> bool:
    p = pat
    anchored = False
    if p.startswith("/"):
        anchored = True
        p = p[1:]
    if not p:
        return False
    parts = path.split("/")
    if not anchored and "/" not in p:
        comps = parts[:-1] if dir_only else parts
        return any(_wild_match(p, c) for c in comps)
    for k in range(1, len(parts) + 1):
        pref = "/".join(parts[:k])
        if dir_only and k == len(parts):
            continue
        if _wild_match(p, pref):
            return True
    return False
import argparse
from pathlib import Path

KEY_TO_TASK = {
  "sec-mdadm-raid-health-parse": "sec-mdadm-raid-health-parse",
  "sec-pacemaker-corosync-audit": "sec-pacemaker-corosync-audit",
  "sec-pam-limits-conf-lint": "sec-pam-limits-conf-lint",
  "sec-pgbackrest-stanza-lint": "sec-pgbackrest-stanza-lint",
  "sec-podman-quadlet-unit": "sec-podman-quadlet-unit",
  "sec-saltstack-pillar-lint": "sec-saltstack-pillar-lint",
  "sec-samba-smbconf-audit": "sec-samba-smbconf-audit",
  "sec-xplat-wezterm-lua-lint": "sec-xplat-wezterm-lua-lint",
  "shortcuts-keybind-conflict": "shortcuts-keybind-conflict",
  "smartctl-disk-health": "smartctl-disk-health",
  "sw-git-worktree-gitignore-check": "sw-git-worktree-gitignore-check",
  "sw-git-worktree-lock-audit": "sw-git-worktree-lock-audit",
  "sw-gitignore-dead-rule-prune": "sw-gitignore-dead-rule-prune",
  "sysctl-tuning-lint": "sysctl-tuning-lint",
  "udev-rules-gen": "udev-rules-gen",
  "win-task-scheduler-xml": "win-task-scheduler-xml",
  "window-func-sql-gen": "window-func-sql-gen",
  "winget-export-clean": "winget-export-clean",
  "xdg-desktop-entry-gen": "xdg-desktop-entry-gen",
  "zotero-bibtex-dedupe": "zotero-bibtex-dedupe"
}
REQ_FIELDS = {
  "sec-mdadm-raid-health-parse": [
    "mdstat_raw",
    "mdadm_raw"
  ],
  "sec-pacemaker-corosync-audit": [
    "corosync_raw",
    "pcs_raw"
  ],
  "sec-pam-limits-conf-lint": [
    "limits_raw"
  ],
  "sec-pgbackrest-stanza-lint": [
    "conf_raw"
  ],
  "sec-podman-quadlet-unit": [
    "spec_raw"
  ],
  "sec-saltstack-pillar-lint": [
    "top_sls",
    "pillars",
    "refs"
  ],
  "sec-samba-smbconf-audit": [
    "smb_raw"
  ],
  "sec-xplat-wezterm-lua-lint": [
    "wezterm_lua"
  ],
  "shortcuts-keybind-conflict": [
    "total_keys",
    "collisions",
    "unbound_act"
  ],
  "smartctl-disk-health": [
    "temp_c",
    "wear_pct",
    "realloc_sec"
  ],
  "sw-git-worktree-gitignore-check": [
    "untracked_raw",
    "exclude_raw"
  ],
  "sw-git-worktree-lock-audit": [
    "porcelain_raw"
  ],
  "sw-gitignore-dead-rule-prune": [
    "tracked_raw",
    "gitignore_raw"
  ],
  "sysctl-tuning-lint": [
    "conf_raw"
  ],
  "udev-rules-gen": [
    "rules_n",
    "mode_oct",
    "group_set"
  ],
  "win-task-scheduler-xml": [
    "job_spec"
  ],
  "window-func-sql-gen": [
    "spec"
  ],
  "winget-export-clean": [
    "export_raw"
  ],
  "xdg-desktop-entry-gen": [
    "exec_args",
    "mime_cnt",
    "has_icon"
  ],
  "zotero-bibtex-dedupe": [
    "bib_raw"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-mdadm-raid-health-parse": [
    "mdstat_raw",
    "mdadm_raw"
  ],
  "sec-pacemaker-corosync-audit": [
    "corosync_raw",
    "pcs_raw"
  ],
  "sec-pam-limits-conf-lint": [
    "limits_raw"
  ],
  "sec-pgbackrest-stanza-lint": [
    "conf_raw"
  ],
  "sec-podman-quadlet-unit": [
    "spec_raw"
  ],
  "sec-saltstack-pillar-lint": [
    "pillars",
    "refs",
    "top_sls"
  ],
  "sec-samba-smbconf-audit": [
    "smb_raw"
  ],
  "sec-xplat-wezterm-lua-lint": [
    "wezterm_lua"
  ],
  "shortcuts-keybind-conflict": [
    "collisions",
    "total_keys",
    "unbound_act"
  ],
  "smartctl-disk-health": [
    "realloc_sec",
    "temp_c",
    "wear_pct"
  ],
  "sw-git-worktree-gitignore-check": [
    "untracked_raw",
    "exclude_raw"
  ],
  "sw-git-worktree-lock-audit": [
    "porcelain_raw"
  ],
  "sw-gitignore-dead-rule-prune": [
    "tracked_raw",
    "gitignore_raw"
  ],
  "sysctl-tuning-lint": [
    "conf_raw"
  ],
  "udev-rules-gen": [
    "group_set",
    "mode_oct",
    "rules_n"
  ],
  "win-task-scheduler-xml": [
    "job_spec"
  ],
  "window-func-sql-gen": [
    "spec"
  ],
  "winget-export-clean": [
    "export_raw"
  ],
  "xdg-desktop-entry-gen": [
    "exec_args",
    "has_icon",
    "mime_cnt"
  ],
  "zotero-bibtex-dedupe": [
    "bib_raw"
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
        "bib_dd": "zotero-bibtex-dedupe",
        "win_sq": "window-func-sql-gen",
        "wez_ln": "sec-xplat-wezterm-lua-lint",
        "key_cf": "shortcuts-keybind-conflict",
        "dsk_hl": "smartctl-disk-health",
    }

    def fn_check_bb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["bib_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        dois = set()
        used_base = {}
        out_k = []
        dups = 0
        no_yr = 0
        n_tot = 0
        for item in txt.split("|"):
            t = item.strip()
            lb = t.find("{")
            if t[:1] != "@" or lb <= 1 or t[-1:] != "}":
                return u.inv(tid, "bad_input")
            if not t[1:lb].strip():
                return u.inv(tid, "bad_input")
            inner = t[lb + 1:-1].strip()
            toks = [x.strip() for x in inner.split(",") if x.strip()]
            if len(toks) < 2:
                return u.inv(tid, "bad_input")
            mp = {}
            for pair in toks[1:]:
                eq = pair.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                mp[pair[:eq].strip().lower()] = pair[eq + 1:].strip()
            au = mp.get("author", "")
            yr = mp.get("year", "")
            di = mp.get("doi", "").lower()
            if not au:
                return u.inv(tid, "bad_input")
            n_tot += 1
            if len(yr) == 4 and u.digits(yr):
                yt = yr
            else:
                no_yr += 1
                yt = "nd"
            if di:
                if di in dois:
                    dups += 1
                    continue
                dois.add(di)
            stem = "".join(ch for ch in au if ch.isalnum()) + yt
            c = used_base.get(stem, 0)
            used_base[stem] = c + 1
            out_k.append(stem if c == 0 else stem + chr(97 + c))
        if n_tot == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "total_entries": n_tot,
            "unique_entries": len(out_k),
            "dropped_dups": dups,
            "missing_year_count": no_yr,
            "canonical_keys": out_k,
            "bib_clean": dups == 0 and no_yr == 0,
        }

    def fn_check_wn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["spec"], 200)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for part in txt.split(";"):
            p = part.strip()
            eq = p.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = p[:eq].strip(), p[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp.keys()) != {"table", "metric", "part", "order", "fn", "frame"}:
            return u.inv(tid, "bad_input")
        for col in (mp["table"], mp["metric"], mp["part"], mp["order"]):
            if not all(c.isalnum() or c == "_" for c in col):
                return u.inv(tid, "bad_input")
        if not u.digits(mp["frame"]):
            return u.inv(tid, "bad_input")
        f_n = int(mp["frame"])
        fn = mp["fn"]
        if fn in ("row_number", "rank", "dense_rank"):
            if f_n != 0:
                return u.inv(tid, "bad_input")
            q = "SELECT " + mp["part"] + ", " + mp["order"] + ", " + mp["metric"] + ", " + fn.upper() + "() OVER (PARTITION BY " + mp["part"] + " ORDER BY " + mp["order"] + " DESC) AS rn FROM " + mp["table"]
            return {
                "task_id": tid,
                "status": "valid",
                "window_fn": fn,
                "has_frame": False,
                "preceding_rows": 0,
                "sql_query": q,
                "query_ok": True,
            }
        if fn in ("rolling_sum", "rolling_avg"):
            if f_n < 1 or f_n > 365:
                return u.inv(tid, "bad_input")
            op = "SUM" if fn == "rolling_sum" else "AVG"
            pr = f_n - 1
            q = "SELECT " + mp["part"] + ", " + mp["order"] + ", " + mp["metric"] + ", " + op + "(" + mp["metric"] + ") OVER (PARTITION BY " + mp["part"] + " ORDER BY " + mp["order"] + " ROWS BETWEEN " + str(pr) + " PRECEDING AND CURRENT ROW) AS roll_val FROM " + mp["table"]
            return {
                "task_id": tid,
                "status": "valid",
                "window_fn": fn,
                "has_frame": True,
                "preceding_rows": pr,
                "sql_query": q,
                "query_ok": True,
            }
        return u.inv(tid, "bad_input")

    def fn_check_wz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = [name for name in REQ_FIELDS[tid] if d.get(name) is None]
        if absent:
            return u.need(tid, absent)
        allowed = ALLOWED_FIELDS[tid]
        stray = [name for name in d if name not in allowed]
        if stray:
            return u.inv(tid, "bad_input")
        source = u.str_id(d["wezterm_lua"], 4000)
        if source is None:
            return u.inv(tid, "bad_input")
        brace_level = 0
        active_quote = None
        escaped = False
        for symbol in source:
            if active_quote is not None:
                if escaped:
                    escaped = False
                elif symbol == "\\":
                    escaped = True
                elif symbol == active_quote:
                    active_quote = None
                continue
            if symbol == "'" or symbol == '"':
                active_quote = symbol
            elif symbol == "{":
                brace_level += 1
            elif symbol == "}":
                brace_level -= 1
                if brace_level < 0:
                    break
        if brace_level < 0 or brace_level != 0 or active_quote is not None:
            return u.inv(tid, "bad_input")
        chunks = re.findall(r"\{([^{}]*)\}", source)
        modifier_whitelist = frozenset((
            "CTRL", "SHIFT", "ALT", "SUPER", "CMD", "OPT", "META", "LEADER", "NONE",
        ))
        chord_tally = {}
        bind_count = 0
        for chunk in chunks:
            if re.search(r"\bkey\s*=", chunk) is None:
                continue
            key_hit = re.search(r"\bkey\s*=\s*(['\"])([^'\"]+)\1", chunk)
            if key_hit is None:
                return u.inv(tid, "bad_input")
            if re.search(r"\baction\s*=", chunk) is None:
                return u.inv(tid, "bad_input")
            key_text = key_hit.group(2).strip()
            if len(key_text) == 0 or len(key_text) > 20:
                return u.inv(tid, "bad_input")
            for key_ch in key_text:
                if ord(key_ch) <= 32 or ord(key_ch) == 127:
                    return u.inv(tid, "bad_input")
            mods_hit = re.search(r"\bmods\s*=\s*(['\"])([^'\"]*)\1", chunk)
            if mods_hit is not None:
                mods_text = mods_hit.group(2)
            elif re.search(r"\bmods\s*=", chunk) is not None:
                return u.inv(tid, "bad_input")
            else:
                mods_text = ""
            normalized_mods = set()
            if mods_text:
                for piece in mods_text.replace("+", "|").split("|"):
                    modifier = piece.strip().upper()
                    if modifier == "" or modifier not in modifier_whitelist:
                        return u.inv(tid, "bad_input")
                    if modifier != "NONE":
                        normalized_mods.add(modifier)
            prefix = "|".join(sorted(normalized_mods))
            chord_key = (prefix + "|" + key_text.lower()) if prefix else key_text.lower()
            bind_count += 1
            chord_tally[chord_key] = chord_tally.get(chord_key, 0) + 1
        if bind_count == 0:
            return u.inv(tid, "bad_input")
        mux_count = len(re.findall(r"\b(?:unix_domains|ssh_domains|tls_clients)\s*=", source))
        if mux_count > 50:
            return u.inv(tid, "bad_input")
        duplicate_list = sorted([ck for ck, cnt in chord_tally.items() if cnt >= 2])
        return {
            "task_id": tid,
            "status": "valid",
            "total_binds": bind_count,
            "unique_binds": len(chord_tally),
            "duplicate_chords": duplicate_list,
            "mux_domains": mux_count,
            "mux_enabled": mux_count > 0,
            "lint_clean": len(duplicate_list) == 0,
        }
    def fn_check_ky(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["total_keys"], 1, 5000)
        c = u.int_in(d["collisions"], 0, 5000)
        ub = u.int_in(d["unbound_act"], 0, 5000)
        if any(x is None for x in (t, c, ub)) or c > t:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "collision_bps": rhe(c * 10000, t),
            "conflict_free": (c == 0) and (ub == 0),
        }

    def fn_check_dk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["temp_c"], 0, 120)
        w = u.int_in(d["wear_pct"], 0, 100)
        r = u.int_in(d["realloc_sec"], 0, 100000)
        if any(x is None for x in (t, w, r)):
            return u.inv(tid, "bad_input")
        sc = 0
        if t >= 65:
            sc += 1
        if w >= 80:
            sc += 1
        if r > 0:
            sc += 2
        return {
            "task_id": tid,
            "status": "valid",
            "life_rem_pct": 100 - w,
            "risk_score": sc,
            "replace_soon": sc >= 2,
        }

    CHECK_FNS = {
        "zotero-bibtex-dedupe": fn_check_bb,
        "window-func-sql-gen": fn_check_wn,
        "sec-xplat-wezterm-lua-lint": fn_check_wz,
        "shortcuts-keybind-conflict": fn_check_ky,
        "smartctl-disk-health": fn_check_dk,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "sys_ln": "sysctl-tuning-lint",
        "udv_rl": "udev-rules-gen",
        "win_ts": "win-task-scheduler-xml",
        "wgt_cl": "winget-export-clean",
        "xdg_de": "xdg-desktop-entry-gen",
    }

    def fn_check_sy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["conf_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rngs = {
            "vm.swappiness": (0, 100),
            "net.core.somaxconn": (128, 65535),
            "net.ipv4.ip_forward": (0, 1),
            "fs.file-max": (1024, 10000000),
            "kernel.sysrq": (0, 1),
        }
        vals = {}
        dup_s = set()
        bad_s = set()
        cnt = 0
        for ln in txt.split("|"):
            t = ln.strip()
            if not t or t[0] == "#":
                continue
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k = t[:eq].strip()
            v = t[eq + 1:].strip()
            if not k or not v:
                return u.inv(tid, "bad_input")
            body = v[1:] if v[0] == "-" else v
            if not u.digits(body):
                return u.inv(tid, "bad_input")
            num = -int(body) if v[0] == "-" else int(body)
            cnt += 1
            if k in vals:
                dup_s.add(k)
            vals[k] = num
            if k in rngs:
                lo, hi = rngs[k]
                if num < lo or num > hi:
                    bad_s.add(k)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        dl = sorted(dup_s)
        bl = sorted(bad_s)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": cnt,
            "effective_keys": len(vals),
            "duplicate_keys": dl,
            "out_of_range_keys": bl,
            "sysctl_ok": len(dl) == 0 and len(bl) == 0,
        }

    def fn_check_ud(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rules_n"], 1, 500)
        m = u.int_in(d["mode_oct"], 400, 777)
        g = u.int_in(d["group_set"], 0, 500)
        if any(x is None for x in (r, m, g)) or g > r:
            return u.inv(tid, "bad_input")
        o0 = m // 100
        o1 = (m // 10) % 10
        o2 = m % 10
        if o0 > 7 or o1 > 7 or o2 > 7:
            return u.inv(tid, "bad_input")
        ww = (o2 in (2, 3, 6, 7))
        return {
            "task_id": tid,
            "status": "valid",
            "world_writable": ww,
            "group_cov_bps": rhe(g * 10000, r),
            "safe_mode": not ww,
        }

    def fn_check_wt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["job_spec"], 200)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp or "<" in v or ">" in v or "&" in v:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp.keys()) != {"name", "cmd", "args", "every_min", "timeout_min"}:
            return u.inv(tid, "bad_input")
        if not (u.digits(mp["every_min"]) and u.digits(mp["timeout_min"])):
            return u.inv(tid, "bad_input")
        e = int(mp["every_min"])
        t = int(mp["timeout_min"])
        if e < 1 or e > 1440 or t < 1 or t > 1440:
            return u.inv(tid, "bad_input")
        lines = [
            "<Task version='1.2'>",
            "<RegistrationInfo><URI>\\" + mp["name"] + "</URI></RegistrationInfo>",
            "<Triggers><TimeTrigger><Repetition><Interval>PT" + str(e) + "M</Interval></Repetition></TimeTrigger></Triggers>",
            "<Settings><ExecutionTimeLimit>PT" + str(t) + "M</ExecutionTimeLimit></Settings>",
            "<Actions><Exec><Command>" + mp["cmd"] + "</Command><Arguments>" + mp["args"] + "</Arguments></Exec></Actions>",
            "</Task>",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "runs_per_day": 1440 // e,
            "overlap_risk": t >= e,
            "xml_lines": lines,
            "xml_ok": t < e,
        }

    def fn_check_wg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["export_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        pkgs = {}
        dup_n = 0
        unp = []
        tot = 0
        for part in txt.split("|"):
            p = part.strip()
            sl = p.find("/")
            at = p.find("@", sl + 1) if sl > 0 else -1
            if sl <= 0 or at <= sl + 1:
                return u.inv(tid, "bad_input")
            sc = p[:sl].strip()
            nm = p[sl + 1:at].strip()
            vr = p[at + 1:].strip()
            if sc not in ("winget", "msstore") or not nm:
                return u.inv(tid, "bad_input")
            tot += 1
            k = sc + "/" + nm
            if k in pkgs:
                dup_n += 1
                continue
            pkgs[k] = vr
            if vr == "" or vr.lower() == "latest":
                unp.append(nm)
        if tot == 0:
            return u.inv(tid, "bad_input")
        cln = sorted(k.split("/", 1)[1] + "=" + v for k, v in pkgs.items() if v != "" and v.lower() != "latest")
        unp.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "raw_count": tot,
            "removed_dups": dup_n,
            "unpinned_ids": unp,
            "clean_packages": cln,
            "reproducible": dup_n == 0 and not unp,
        }

    def fn_check_xd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["exec_args"], 0, 50)
        m = u.int_in(d["mime_cnt"], 0, 200)
        i = u.int_in(d["has_icon"], 0, 10)
        if any(x is None for x in (a, m, i)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "total_tokens": a + 1,
            "handles_files": m != 0,
            "launcher_ready": i > 0,
        }

    CHECK_FNS = {
        "sysctl-tuning-lint": fn_check_sy,
        "udev-rules-gen": fn_check_ud,
        "win-task-scheduler-xml": fn_check_wt,
        "winget-export-clean": fn_check_wg,
        "xdg-desktop-entry-gen": fn_check_xd,
    }
    return CHECK_FNS


_MD_REQUIRED_FIELDS = frozenset({
    "name",
    "raid level",
    "raid devices",
    "active devices",
    "spare devices",
    "state",
})
_MD_ALLOWED_FIELDS = _MD_REQUIRED_FIELDS | frozenset({
    "array size",
    "total devices",
    "working devices",
    "failed devices",
    "uuid",
    "version",
    "creation time",
    "update time",
    "persistence",
    "intent bitmap",
    "check status",
    "consistency policy",
    "rebuild status",
    "layout",
})
_MD_STATE_TOKENS = frozenset({
    "clean",
    "active",
    "degraded",
    "recovering",
    "resyncing",
    "reshaping",
    "faulty",
    "inactive",
})


def _clean_gp_paths(raw_text: str) -> list[str] | None:
    collected: list[str] = []
    recorded: set[str] = set()
    for chunk in raw_text.split("|"):
        candidate = chunk.strip()
        if not candidate:
            continue
        if len(candidate) > 200:
            return None
        if candidate.startswith("/") or candidate.endswith("/"):
            return None
        for symbol in candidate:
            if ord(symbol) < 32 or ord(symbol) == 127:
                return None
        components = candidate.split("/")
        for part in components:
            if part in ("", ".", ".."):
                return None
        if candidate in recorded:
            return None
        recorded.add(candidate)
        collected.append(candidate)
    if len(collected) == 0 or len(collected) > 2000:
        return None
    return collected


def _clean_gp_rules(raw_text: str) -> list[tuple[bool, bool, str, str]] | None:
    parsed: list[tuple[bool, bool, str, str]] = []
    for chunk in raw_text.split("|"):
        shown = chunk.strip()
        if not shown or shown.startswith("#"):
            continue
        negated = False
        pattern = shown
        if pattern.startswith("!"):
            negated = True
            pattern = pattern[1:].strip()
        if not pattern or pattern.startswith("!"):
            return None
        folder_only = False
        if pattern.endswith("/"):
            folder_only = True
            pattern = pattern[:-1]
        if not pattern or len(pattern) > 200:
            return None
        for symbol in pattern:
            if ord(symbol) < 32 or ord(symbol) == 127:
                return None
        parsed.append((negated, folder_only, pattern, shown))
    if len(parsed) == 0 or len(parsed) > 2000:
        return None
    return parsed


def _clean_gp_analyze(
    rules: list[tuple[bool, bool, str, str]], paths: list[str]
) -> tuple[int, int, int, int, list[str], list[str]]:
    hit_paths: list[list[str]] = []
    for _, folder_only, pattern, _ in rules:
        hits: list[str] = []
        for candidate in paths:
            if _gi_rule_match(pattern, folder_only, candidate):
                hits.append(candidate)
        hit_paths.append(hits)
    last_owner: dict[str, int] = {}
    for rule_index, hits in enumerate(hit_paths):
        for candidate in hits:
            last_owner[candidate] = rule_index
    winning = set(last_owner.values())
    dead_names: list[str] = []
    shadowed_names: list[str] = []
    live_rule_count = 0
    for rule_index, entry in enumerate(rules):
        shown = entry[3]
        if not hit_paths[rule_index]:
            dead_names.append(shown)
        else:
            live_rule_count += 1
            if rule_index not in winning:
                shadowed_names.append(shown)
    rule_total = len(rules)
    dead_count = rule_total - live_rule_count
    return rule_total, live_rule_count, dead_count, len(shadowed_names), dead_names, shadowed_names


def _clean_md_rows(raw_text: str) -> list[str]:
    cleaned: list[str] = []
    for chunk in raw_text.split("|"):
        piece = chunk.strip()
        if piece:
            cleaned.append(piece)
    return cleaned


def _clean_md_mdstat(raw_text: str) -> tuple[str, str, str, int, int, str] | None:
    rows = _clean_md_rows(raw_text)
    if len(rows) < 2:
        return None
    header = rows[0]
    counters = rows[1:]
    for item in counters:
        if ":" in item:
            return None
    colon_at = header.find(":")
    if colon_at < 0:
        return None
    array_name = header[:colon_at].strip()
    tail = header[colon_at + 1:]
    if len(array_name) == 0 or len(array_name) > 32:
        return None
    if not array_name.startswith("md"):
        return None
    for symbol in array_name:
        lower_ok = "a" <= symbol <= "z"
        digit_ok = "0" <= symbol <= "9"
        if not (lower_ok or digit_ok or symbol == "_" or symbol == "-"):
            return None
    words = tail.split()
    if len(words) < 2:
        return None
    state_word = None
    level_word = None
    device_count = 0
    for word in words:
        lowered = word.lower()
        if lowered == "active" or lowered == "inactive":
            if state_word is not None:
                return None
            state_word = lowered
        elif lowered.startswith("raid") or lowered in ("linear", "multipath"):
            if level_word is not None:
                return None
            if len(lowered) > 12 or not lowered.isascii():
                return None
            if lowered.startswith("raid") and not _digits(lowered[4:]):
                return None
            level_word = lowered
        elif word.startswith("(") and word.endswith(")"):
            continue
        elif "[" in word and "]" in word:
            device_count += 1
        else:
            return None
    if state_word is None or level_word is None or device_count < 1:
        return None
    status_blob = " ".join(counters).replace("]", "] ")
    declared_total = None
    declared_active = None
    disk_mask = None
    for raw_token in status_blob.split():
        token = raw_token.strip()
        if token.startswith("[") and token.endswith("]"):
            core = token[1:-1]
            if "/" in core and len(core) <= 9:
                left, _, right = core.partition("/")
                if not _digits(left) or not _digits(right):
                    return None
                if declared_total is not None:
                    return None
                declared_total = int(left)
                declared_active = int(right)
            elif len(core) > 0 and len(core) <= 64 and all(sym in ("U", "_") for sym in core):
                if disk_mask is not None:
                    return None
                disk_mask = core
    if declared_total is None or declared_total < 1:
        return None
    if declared_active is None or declared_active < 0 or declared_active > declared_total:
        return None
    if disk_mask is None:
        return None
    if len(disk_mask) != declared_total or disk_mask.count("U") != declared_active:
        return None
    if state_word == "inactive" and declared_active != 0:
        return None
    return array_name, state_word, level_word, declared_total, declared_active, disk_mask


def _clean_md_detail(raw_text: str) -> dict[str, str] | None:
    rows = _clean_md_rows(raw_text)
    parsed: dict[str, str] = {}
    for row in rows:
        colon_at = row.find(":")
        if colon_at < 0:
            return None
        key = row[:colon_at].strip().lower()
        value = row[colon_at + 1:].strip()
        if not key or not value or key in parsed or len(value) > 120:
            return None
        parsed[key] = value
    return parsed


def _clean_md_verify(
    array_name: str,
    state_word: str,
    level_word: str,
    stat_total: int,
    stat_active: int,
    detail: dict[str, str] | None,
) -> tuple[int, int, int, int] | None:
    if detail is None:
        return None
    present_keys = set(detail.keys())
    if not _MD_REQUIRED_FIELDS.issubset(present_keys):
        return None
    if not present_keys.issubset(_MD_ALLOWED_FIELDS):
        return None
    if detail["name"].lower() != array_name.lower():
        return None
    if detail["raid level"].lower() != level_word:
        return None
    numeric_keys = ("raid devices", "active devices", "spare devices")
    for field_name in numeric_keys:
        if not _digits(detail[field_name]):
            return None
    raid_count = int(detail["raid devices"])
    active_count = int(detail["active devices"])
    spare_count = int(detail["spare devices"])
    if raid_count < 1 or raid_count > 64:
        return None
    if active_count > raid_count or spare_count > 32:
        return None
    if raid_count != stat_total or active_count != stat_active:
        return None
    if "total devices" in detail:
        total_text = detail["total devices"]
        if not _digits(total_text) or int(total_text) != raid_count + spare_count:
            return None
    state_parts = [part.strip() for part in detail["state"].lower().split(",") if part.strip()]
    if len(state_parts) == 0:
        return None
    for part in state_parts:
        if part not in _MD_STATE_TOKENS:
            return None
    flagged = False
    for part in state_parts:
        if part == "degraded" or part == "faulty" or part == "inactive":
            flagged = True
            break
    absent_count = raid_count - active_count
    if flagged != (absent_count > 0):
        return None
    return raid_count, active_count, spare_count, absent_count


def _init_b2():
    ROUTES = {
        "wt_ig": "sw-git-worktree-gitignore-check",
        "wt_lk": "sw-git-worktree-lock-audit",
        "ig_pr": "sw-gitignore-dead-rule-prune",
        "md_rd": "sec-mdadm-raid-health-parse",
        "pc_cr": "sec-pacemaker-corosync-audit",
    }

    def fn_check_gi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        needed = [field for field in REQ_FIELDS[tid] if field not in d or d[field] is None]
        if needed:
            return u.need(tid, needed)
        permitted = set(ALLOWED_FIELDS[tid])
        if set(d) - permitted:
            return u.inv(tid, "bad_input")
        untracked_text = u.str_id(d["untracked_raw"], 4000)
        exclude_text = u.str_id(d["exclude_raw"], 4000)
        if untracked_text is None or exclude_text is None:
            return u.inv(tid, "bad_input")
        candidates = []
        occupied = set()
        for raw_entry in untracked_text.split("|"):
            relpath = raw_entry.strip()
            if relpath == "":
                continue
            if len(relpath) > 200 or relpath[:1] == "/" or relpath[-1:] == "/":
                return u.inv(tid, "bad_input")
            for rch in relpath:
                if ord(rch) < 32 or ord(rch) == 127:
                    return u.inv(tid, "bad_input")
            for part in relpath.split("/"):
                if part == "" or part == "." or part == "..":
                    return u.inv(tid, "bad_input")
            if relpath in occupied:
                return u.inv(tid, "bad_input")
            occupied.add(relpath)
            candidates.append(relpath)
        if len(candidates) == 0 or len(candidates) > 500:
            return u.inv(tid, "bad_input")
        parsed_rules = []
        for raw_rule in exclude_text.split("|"):
            rule = raw_rule.strip()
            if rule == "" or rule[:1] == "#":
                continue
            negated = False
            if rule[:1] == "!":
                negated = True
                rule = rule[1:].strip()
            if rule == "" or rule[:1] == "!":
                return u.inv(tid, "bad_input")
            directory_only = False
            if rule[-1:] == "/":
                directory_only = True
                rule = rule[:-1]
            if rule == "" or len(rule) > 200:
                return u.inv(tid, "bad_input")
            for rch in rule:
                if ord(rch) < 32 or ord(rch) == 127:
                    return u.inv(tid, "bad_input")
            parsed_rules.append((negated, directory_only, rule))
        if len(parsed_rules) > 500:
            return u.inv(tid, "bad_input")
        suppressed = []
        exposed = []
        for relpath in candidates:
            ignored_state = False
            for negated, directory_only, pattern in parsed_rules:
                if _gi_rule_match(pattern, directory_only, relpath):
                    ignored_state = not negated
            if ignored_state:
                suppressed.append(relpath)
            else:
                exposed.append(relpath)
        exposed.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "total_untracked": len(candidates),
            "ignored_n": len(suppressed),
            "leaked_n": len(exposed),
            "leaked_files": exposed,
            "leak_free": len(exposed) == 0,
        }
    def fn_check_wl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        absent = [name for name in REQ_FIELDS[tid] if name not in d or d[name] is None]
        if absent:
            return u.need(tid, absent)
        allowed = set(ALLOWED_FIELDS[tid])
        for present in d:
            if present not in allowed:
                return u.inv(tid, "bad_input")
        porcelain = u.str_id(d["porcelain_raw"], 8000)
        if porcelain is None:
            return u.inv(tid, "bad_input")
        parsed = []
        current = None
        for piece in porcelain.split("|"):
            item = piece.strip()
            if item == "":
                if current is not None:
                    parsed.append(current)
                    current = None
                continue
            if item.startswith("worktree "):
                if current is not None:
                    parsed.append(current)
                location = item[len("worktree "):].strip()
                if location == "" or len(location) > 200:
                    return u.inv(tid, "bad_input")
                for lch in location:
                    if ord(lch) < 32 or ord(lch) == 127:
                        return u.inv(tid, "bad_input")
                current = {"p": location, "h": "", "b": "", "det": False, "lk": False, "pr": False}
                continue
            if current is None:
                return u.inv(tid, "bad_input")
            if item.startswith("HEAD "):
                if current["h"]:
                    return u.inv(tid, "bad_input")
                oid = item[len("HEAD "):].strip()
                if len(oid) not in (40, 64):
                    return u.inv(tid, "bad_input")
                for hch in oid:
                    if hch not in "0123456789abcdef":
                        return u.inv(tid, "bad_input")
                current["h"] = oid
            elif item.startswith("branch "):
                if current["b"] or current["det"]:
                    return u.inv(tid, "bad_input")
                refname = item[len("branch "):].strip()
                if refname[:11] != "refs/heads/" or len(refname) <= 11 or len(refname) > 200:
                    return u.inv(tid, "bad_input")
                for bch in refname:
                    if ord(bch) < 32 or ord(bch) == 127 or bch == " ":
                        return u.inv(tid, "bad_input")
                current["b"] = refname
            elif item == "detached" or item.startswith("detached "):
                if current["det"] or current["b"]:
                    return u.inv(tid, "bad_input")
                current["det"] = True
            elif item == "locked" or item.startswith("locked "):
                if current["lk"]:
                    return u.inv(tid, "bad_input")
                current["lk"] = True
            elif item == "prunable" or item.startswith("prunable "):
                if current["pr"]:
                    return u.inv(tid, "bad_input")
                current["pr"] = True
            elif item == "bare":
                continue
            else:
                return u.inv(tid, "bad_input")
        if current is not None:
            parsed.append(current)
        if len(parsed) == 0:
            return u.inv(tid, "bad_input")
        known = set()
        locked_paths = []
        locked_branches = []
        prunable_paths = []
        for record in parsed:
            wt_path = record["p"]
            if wt_path in known:
                return u.inv(tid, "bad_input")
            known.add(wt_path)
            if record["h"] == "" or (record["b"] == "" and not record["det"]):
                return u.inv(tid, "bad_input")
            if record["b"] != "" and record["det"]:
                return u.inv(tid, "bad_input")
            if record["lk"]:
                locked_paths.append(wt_path)
                locked_branches.append(record["b"] or "detached")
            if record["pr"]:
                prunable_paths.append(wt_path)
        total_wt = len(parsed)
        locked_n = len(locked_paths)
        prunable_n = len(prunable_paths)
        return {
            "task_id": tid,
            "status": "valid",
            "worktrees": total_wt,
            "locked_wt": locked_n,
            "prunable_wt": prunable_n,
            "unlocked_wt": total_wt - locked_n,
            "active_wt": total_wt - prunable_n,
            "needs_prune": prunable_n > 0,
            "locked_paths": sorted(locked_paths),
            "prunable_paths": sorted(prunable_paths),
            "locked_branches": sorted(locked_branches),
        }
    def fn_check_gp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        required = REQ_FIELDS[tid]
        absent = [field for field in required if d.get(field) is None]
        if absent:
            return u.need(tid, absent)
        permitted = ALLOWED_FIELDS[tid]
        for field in d.keys():
            if field not in permitted:
                return u.inv(tid, "bad_input")
        tracked_text = u.str_id(d["tracked_raw"], 8000)
        ignore_text = u.str_id(d["gitignore_raw"], 8000)
        if tracked_text is None or ignore_text is None:
            return u.inv(tid, "bad_input")
        tracked = _clean_gp_paths(tracked_text)
        if tracked is None:
            return u.inv(tid, "bad_input")
        rules = _clean_gp_rules(ignore_text)
        if rules is None:
            return u.inv(tid, "bad_input")
        totals = _clean_gp_analyze(rules, tracked)
        rule_total, live_count, dead_count, shadowed_count, dead_names, shadowed_names = totals
        prunable_count = dead_count + shadowed_count
        return {
            "task_id": tid,
            "status": "valid",
            "rules_tot": rule_total,
            "matched_r": live_count,
            "shadowed_r": shadowed_count,
            "dead_rules": dead_count,
            "prunable_tot": prunable_count,
            "matched_bps": u.div_he(live_count * 10000, rule_total),
            "dead_globs": sorted(dead_names),
            "shadowed_globs": sorted(shadowed_names),
        }
    def fn_check_md(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required_names = REQ_FIELDS[tid]
        absent_names = [name for name in required_names if name not in d or d[name] is None]
        if absent_names:
            return u.need(tid, absent_names)
        allowed_names = ALLOWED_FIELDS[tid]
        for supplied in d.keys():
            if supplied not in allowed_names:
                return u.inv(tid, "bad_input")
        mdstat_text = u.str_id(d["mdstat_raw"], 4000)
        mdadm_text = u.str_id(d["mdadm_raw"], 2000)
        if mdstat_text is None or mdadm_text is None:
            return u.inv(tid, "bad_input")
        parsed_stat = _clean_md_mdstat(mdstat_text)
        if parsed_stat is None:
            return u.inv(tid, "bad_input")
        array_name, state_word, level_word, stat_total, stat_active, _mask = parsed_stat
        detail = _clean_md_detail(mdadm_text)
        verified = _clean_md_verify(
            array_name, state_word, level_word, stat_total, stat_active, detail
        )
        if verified is None:
            return u.inv(tid, "bad_input")
        raid_disks, active_disks, spare_disks, absent_disks = verified
        return {
            "task_id": tid,
            "status": "valid",
            "md_name": array_name,
            "raid_level": level_word,
            "raid_disks": raid_disks,
            "active_disks": active_disks,
            "spare_disks": spare_disks,
            "missing_disks": absent_disks,
            "degraded": absent_disks > 0,
            "can_rebuild": absent_disks > 0 and spare_disks >= absent_disks,
            "md_ok": absent_disks == 0,
        }
    def fn_check_pc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c_s = u.str_id(d["corosync_raw"], 180)
        p_s = u.str_id(d["pcs_raw"], 180)
        if c_s is None or p_s is None:
            return u.inv(tid, "bad_input")
        votes = {}
        tn = 0
        for item in c_s.split("|"):
            t = item.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if k == "node":
                cm = v.find(",")
                if cm <= 0:
                    return u.inv(tid, "bad_input")
                nd, vs = v[:cm].strip(), v[cm + 1:].strip()
                if not nd or nd in votes or not u.digits(vs):
                    return u.inv(tid, "bad_input")
                vn = int(vs)
                if vn < 1 or vn > 10:
                    return u.inv(tid, "bad_input")
                votes[nd] = vn
            elif k == "two_node" and v in ("0", "1"):
                tn = int(v)
            else:
                return u.inv(tid, "bad_input")
        if len(votes) < 2:
            return u.inv(tid, "bad_input")
        pm = {}
        for item in p_s.split("|"):
            t = item.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            pm[t[:eq].strip()] = t[eq + 1:].strip()
        if set(pm.keys()) != {"online", "stonith", "fencing_devs"}:
            return u.inv(tid, "bad_input")
        if pm["stonith"] not in ("true", "false"):
            return u.inv(tid, "bad_input")
        on_set = set()
        for o in pm["online"].split(","):
            os_ = o.strip()
            if os_:
                if os_ not in votes:
                    return u.inv(tid, "bad_input")
                on_set.add(os_)
        devs = [f.strip() for f in pm["fencing_devs"].split(",") if f.strip() and f.strip() != "none"]
        tot = sum(votes.values())
        ov = sum(votes[n] for n in on_set)
        qn = 1 if (tn == 1 and len(votes) == 2) else (tot // 2 + 1)
        hq = ov >= qn
        fo = (pm["stonith"] == "true") and (len(devs) > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": len(votes),
            "online_votes": ov,
            "quorum_needed": qn,
            "has_quorum": hq,
            "fencing_ok": fo,
            "cluster_healthy": hq and fo,
        }

    CHECK_FNS = {
        "sw-git-worktree-gitignore-check": fn_check_gi,
        "sw-git-worktree-lock-audit": fn_check_wl,
        "sw-gitignore-dead-rule-prune": fn_check_gp,
        "sec-mdadm-raid-health-parse": fn_check_md,
        "sec-pacemaker-corosync-audit": fn_check_pc,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "pam_lm": "sec-pam-limits-conf-lint",
        "pgb_st": "sec-pgbackrest-stanza-lint",
        "pdm_qu": "sec-podman-quadlet-unit",
        "slt_pl": "sec-saltstack-pillar-lint",
        "smb_au": "sec-samba-smbconf-audit",
    }

    def fn_check_pm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["limits_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        soft_m = {}
        hard_m = {}
        keys = set()
        n_rules = 0
        for ln in txt.split("|"):
            t = ln.strip()
            if not t or t[0] == "#":
                continue
            toks = t.split()
            if len(toks) != 4:
                return u.inv(tid, "bad_input")
            dm, tp, it, vs = toks[0], toks[1], toks[2], toks[3]
            if tp not in ("soft", "hard", "-"):
                return u.inv(tid, "bad_input")
            if vs == "unlimited":
                v = -1
            elif u.digits(vs):
                v = int(vs)
            else:
                return u.inv(tid, "bad_input")
            n_rules += 1
            ky = dm + "." + it
            keys.add(ky)
            if tp in ("soft", "-"):
                soft_m[ky] = v
            if tp in ("hard", "-"):
                hard_m[ky] = v
        if n_rules == 0:
            return u.inv(tid, "bad_input")
        gt = []
        mh = []
        for ky in sorted(keys):
            if ky in soft_m and ky not in hard_m:
                mh.append(ky)
            elif ky in soft_m and ky in hard_m:
                s_v, h_v = soft_m[ky], hard_m[ky]
                if h_v != -1 and (s_v == -1 or s_v > h_v):
                    gt.append(ky)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": n_rules,
            "pair_count": len(keys),
            "soft_gt_hard": gt,
            "missing_hard": mh,
            "limits_ok": len(gt) == 0 and len(mh) == 0,
        }

    def fn_check_pg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["conf_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        sec = ""
        cfg = {}
        for part in txt.split("|"):
            p = part.strip()
            if not p:
                continue
            if p[:7] == "stanza=":
                sec = p[7:].strip()
                if not sec:
                    return u.inv(tid, "bad_input")
            elif p[0] == "[" and p[-1] == "]":
                sec = p[1:-1].strip()
                if not sec:
                    return u.inv(tid, "bad_input")
            elif sec:
                eq = p.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                cfg[p[:eq].strip()] = p[eq + 1:].strip()
            else:
                return u.inv(tid, "bad_input")
        if not sec or "repo1-retention-full" not in cfg:
            return u.inv(tid, "bad_input")
        f_s = cfg["repo1-retention-full"]
        d_s = cfg.get("repo1-retention-diff", "0")
        if not (u.digits(f_s) and u.digits(d_s)):
            return u.inv(tid, "bad_input")
        rf, rd = int(f_s), int(d_s)
        cp = cfg.get("repo1-cipher-type", "none").lower()
        strong = cp == "aes-256-cbc"
        return {
            "task_id": tid,
            "status": "valid",
            "stanza": sec,
            "cipher": cp,
            "ret_full": rf,
            "ret_diff": rd,
            "encrypted_strong": strong,
            "policy_ok": strong and rf >= 2,
        }

    def fn_check_pd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["spec_raw"], 200)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for item in txt.split(";"):
            t = item.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp.keys()) != {"name", "image", "port", "user", "readonly"}:
            return u.inv(tid, "bad_input")
        if mp["readonly"] not in ("0", "1") or not u.digits(mp["user"]):
            return u.inv(tid, "bad_input")
        im = mp["image"]
        pin = (":" in im) and (im[-7:] != ":latest")
        nr = int(mp["user"]) != 0
        r_o = mp["readonly"] == "1"
        lines = [
            "[Unit]",
            "Description=" + mp["name"],
            "[Container]",
            "Image=" + im,
            "PublishPort=" + mp["port"],
            "User=" + mp["user"],
            "ReadOnly=" + ("true" if r_o else "false"),
            "[Install]",
            "WantedBy=default.target",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "unit_name": mp["name"] + ".container",
            "pinned_image": pin,
            "nonroot": nr,
            "ini_lines": lines,
            "quadlet_ok": pin and nr and r_o,
        }

    def fn_check_sl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t_s = u.str_id(d["top_sls"], 160)
        p_s = u.str_id(d["pillars"], 180)
        r_s = u.str_id(d["refs"], 180)
        if any(x is None for x in (t_s, p_s, r_s)):
            return u.inv(tid, "bad_input")
        req_m = set()
        for seg in t_s.split("|"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0 or not s[eq + 1:].strip():
                return u.inv(tid, "bad_input")
            for m in s[eq + 1:].split(","):
                if m.strip():
                    req_m.add(m.strip())
        def_m = set()
        def_k = set()
        for seg in p_s.split("|"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0 or not s[eq + 1:].strip():
                return u.inv(tid, "bad_input")
            def_m.add(s[:eq].strip())
            for k in s[eq + 1:].split(","):
                if k.strip():
                    def_k.add(k.strip())
        r_all = [x.strip() for x in r_s.split("|") if x.strip()]
        if not req_m or not def_m or not r_all:
            return u.inv(tid, "bad_input")
        mm = sorted(req_m - def_m)
        ur = sorted(set(r_all) - def_k)
        return {
            "task_id": tid,
            "status": "valid",
            "module_count": len(def_m),
            "ref_count": len(r_all),
            "missing_modules": mm,
            "undef_refs": ur,
            "pillar_clean": len(mm) == 0 and len(ur) == 0,
        }

    def fn_check_sm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["smb_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        sec = ""
        data = {}
        for ln in txt.split("|"):
            t = ln.strip()
            if not t:
                continue
            if t[:8] == "section=":
                sec = t[8:].strip()
                if not sec:
                    return u.inv(tid, "bad_input")
                if sec not in data:
                    data[sec] = {}
            elif t[0] == "[" and t[-1] == "]":
                sec = t[1:-1].strip()
                if not sec:
                    return u.inv(tid, "bad_input")
                if sec not in data:
                    data[sec] = {}
            elif sec:
                eq = t.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                data[sec][t[:eq].strip().lower()] = t[eq + 1:].strip()
            else:
                return u.inv(tid, "bad_input")
        if "global" not in data:
            return u.inv(tid, "bad_input")
        g = data["global"]
        mp = g.get("server min protocol", "NT1").upper()
        en = g.get("smb encrypt", "off").lower()
        sh_names = [k for k in data if k != "global"]
        if not sh_names:
            return u.inv(tid, "bad_input")
        g_list = sorted(
            k for k in sh_names
            if data[k].get("guest ok", "no").lower() == "yes" or data[k].get("public", "no").lower() == "yes"
        )
        is3 = mp[:4] == "SMB3"
        e_ok = en in ("required", "desired", "mandatory")
        return {
            "task_id": tid,
            "status": "valid",
            "min_protocol": mp,
            "share_count": len(sh_names),
            "guest_shares": g_list,
            "smb3_only": is3,
            "hardened": is3 and e_ok and not g_list,
        }

    CHECK_FNS = {
        "sec-pam-limits-conf-lint": fn_check_pm,
        "sec-pgbackrest-stanza-lint": fn_check_pg,
        "sec-podman-quadlet-unit": fn_check_pd,
        "sec-saltstack-pillar-lint": fn_check_sl,
        "sec-samba-smbconf-audit": fn_check_sm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "/proc/mdstat & mdadm --detail dump to degraded-array report": "sec-mdadm-raid-health-parse",
  "corosync.conf & pcs config to quorum & STONITH fencing audit": "sec-pacemaker-corosync-audit",
  "/etc/security/limits.d/*.conf to soft <= hard ulimit audit": "sec-pam-limits-conf-lint",
  "pgBackRest /etc/pgbackrest.conf to cipher & retention audit": "sec-pgbackrest-stanza-lint",
  "Container runtime spec to valid Podman Quadlet .container INI": "sec-podman-quadlet-unit",
  "SaltStack top.sls + pillar YAML to template & ref audit": "sec-saltstack-pillar-lint",
  "Samba /etc/samba/smb.conf to SMB3 & guest-disable audit": "sec-samba-smbconf-audit",
  "WezTerm wezterm.lua config to keybind & multiplexer lint": "sec-xplat-wezterm-lua-lint",
  "VS Code/Neovim/WM keybindings JSON to chord-collision audit": "shortcuts-keybind-conflict",
  "smartctl -j NVMe/SATA JSON dump to drive-failure risk scorecard": "smartctl-disk-health",
  "Local worktree paths & .git/info/exclude to untracked artifact leak scan": "sw-git-worktree-gitignore-check",
  "git worktree list --porcelain dump to prunable & branch-lock report": "sw-git-worktree-lock-audit",
  "Repo tracked-file tree + .gitignore to shadowed & dead-glob report": "sw-gitignore-dead-rule-prune",
  "Linux /etc/sysctl.d config to duplicate-key & safe-range audit": "sysctl-tuning-lint",
  "USB VID/PID & permission spec to valid Linux /etc/udev/rules.d file": "udev-rules-gen",
  "Windows recurring job spec to valid Task Scheduler 1.2 XML": "win-task-scheduler-xml",
  "Ranking/rolling-window question to verified SQL window query": "window-func-sql-gen",
  "Windows winget export JSON to minimal reproducible package manifest": "winget-export-clean",
  "Linux app metadata to valid FreeDesktop .desktop entry file": "xdg-desktop-entry-gen",
  "BibTeX/Zotero library to deduplicated AuthorYear citation keys": "zotero-bibtex-dedupe"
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
