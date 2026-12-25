#!/usr/bin/env python3
"""Deterministic renderer for zotero-bibtex-dedupe."""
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
import sys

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

    def fn_render_bb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["bib_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        seen_doi = set()
        base_counts = {}
        keys = []
        dropped = 0
        miss_yr = 0
        total = 0
        for seg in raw.split("|"):
            s = seg.strip()
            if not s.startswith("@") or "{" not in s or not s.endswith("}"):
                return u.inv(tid, "bad_input")
            lb = s.find("{")
            etype = s[1:lb].strip().lower()
            body = s[lb + 1:-1].strip()
            if not etype or "," not in body:
                return u.inv(tid, "bad_input")
            parts = [p.strip() for p in body.split(",") if p.strip()]
            if len(parts) < 2:
                return u.inv(tid, "bad_input")
            fields = {}
            for kv in parts[1:]:
                if "=" not in kv:
                    return u.inv(tid, "bad_input")
                k, v = kv.split("=", 1)
                fields[k.strip().lower()] = v.strip()
            author = fields.get("author", "")
            year = fields.get("year", "")
            doi = fields.get("doi", "").lower()
            if not author:
                return u.inv(tid, "bad_input")
            total += 1
            if not year or not u.digits(year) or len(year) != 4:
                miss_yr += 1
                yr_tok = "nd"
            else:
                yr_tok = year
            if doi and doi in seen_doi:
                dropped += 1
                continue
            if doi:
                seen_doi.add(doi)
            base = "".join(c for c in author if c.isalnum()) + yr_tok
            cnt = base_counts.get(base, 0)
            base_counts[base] = cnt + 1
            ckey = base if cnt == 0 else base + chr(ord("a") + cnt)
            keys.append(ckey)
        if total == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "total_entries": total,
            "unique_entries": len(keys),
            "dropped_dups": dropped,
            "missing_year_count": miss_yr,
            "canonical_keys": keys,
            "bib_clean": dropped == 0 and miss_yr == 0,
        }

    def fn_render_wn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["spec"], 200)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"table", "metric", "part", "order", "fn", "frame"}:
            return u.inv(tid, "bad_input")
        tbl, met, prt, ord_c, wfn, fr_s = kv["table"], kv["metric"], kv["part"], kv["order"], kv["fn"], kv["frame"]
        for ident in (tbl, met, prt, ord_c):
            if any(not (c.isalnum() or c == "_") for c in ident):
                return u.inv(tid, "bad_input")
        if not u.digits(fr_s):
            return u.inv(tid, "bad_input")
        fr = int(fr_s)
        if wfn in ("row_number", "rank", "dense_rank"):
            if fr != 0:
                return u.inv(tid, "bad_input")
            sql = f"SELECT {prt}, {ord_c}, {met}, {wfn.upper()}() OVER (PARTITION BY {prt} ORDER BY {ord_c} DESC) AS rn FROM {tbl}"
            has_fr = False
            prec = 0
        elif wfn in ("rolling_sum", "rolling_avg"):
            if not (1 <= fr <= 365):
                return u.inv(tid, "bad_input")
            agg = "SUM" if wfn == "rolling_sum" else "AVG"
            prec = fr - 1
            sql = f"SELECT {prt}, {ord_c}, {met}, {agg}({met}) OVER (PARTITION BY {prt} ORDER BY {ord_c} ROWS BETWEEN {prec} PRECEDING AND CURRENT ROW) AS roll_val FROM {tbl}"
            has_fr = True
        else:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "window_fn": wfn,
            "has_frame": has_fr,
            "preceding_rows": prec,
            "sql_query": sql,
            "query_ok": True,
        }

    def fn_render_wz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["wezterm_lua"], 4000)
        if raw is None:
            return u.inv(tid, "bad_input")
        depth = 0
        quote = ""
        esc = False
        for ch in raw:
            if quote:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == quote:
                    quote = ""
            else:
                if ch in ("'", '"'):
                    quote = ch
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth < 0:
                        return u.inv(tid, "bad_input")
        if depth != 0 or quote != "":
            return u.inv(tid, "bad_input")
        blocks = re.findall(r"\{([^{}]*)\}", raw)
        seen = {}
        dup = set()
        total = 0
        allowed_mods = {"CTRL", "SHIFT", "ALT", "SUPER", "CMD", "OPT", "META", "LEADER", "NONE"}
        for blk in blocks:
            if not re.search(r"\bkey\s*=", blk):
                continue
            km = re.search(r"\bkey\s*=\s*(['\"])([^'\"]+)\1", blk)
            if km is None:
                return u.inv(tid, "bad_input")
            if not re.search(r"\baction\s*=", blk):
                return u.inv(tid, "bad_input")
            key = km.group(2).strip()
            if not key or len(key) > 20 or any(ord(c) <= 32 or ord(c) == 127 for c in key):
                return u.inv(tid, "bad_input")
            mm = re.search(r"\bmods\s*=\s*(['\"])([^'\"]*)\1", blk)
            if mm is None:
                if re.search(r"\bmods\s*=", blk):
                    return u.inv(tid, "bad_input")
                mods_s = ""
            else:
                mods_s = mm.group(2)
            mod_list = []
            if mods_s:
                for tok in mods_s.replace("+", "|").split("|"):
                    t = tok.strip().upper()
                    if not t or t not in allowed_mods:
                        return u.inv(tid, "bad_input")
                    if t != "NONE" and t not in mod_list:
                        mod_list.append(t)
            mod_list.sort()
            chord = (("|".join(mod_list) + "|" + key.lower()) if mod_list else key.lower())
            total += 1
            seen[chord] = seen.get(chord, 0) + 1
            if seen[chord] == 2:
                dup.add(chord)
        if total == 0:
            return u.inv(tid, "bad_input")
        mux_n = len(re.findall(r"\b(?:unix_domains|ssh_domains|tls_clients)\s*=", raw))
        if mux_n > 50:
            return u.inv(tid, "bad_input")
        unique = total - sum(c - 1 for c in seen.values() if c > 1)
        return {
            "task_id": tid,
            "status": "valid",
            "total_binds": total,
            "unique_binds": unique,
            "duplicate_chords": sorted(dup),
            "mux_domains": mux_n,
            "mux_enabled": mux_n > 0,
            "lint_clean": len(dup) == 0,
        }
    def fn_render_ky(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tk = u.int_in(d["total_keys"], 1, 5000)
        cl = u.int_in(d["collisions"], 0, 5000)
        ub = u.int_in(d["unbound_act"], 0, 5000)
        if None in (tk, cl, ub) or cl > tk:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "collision_bps": u.div_he(cl * 10000, tk),
            "conflict_free": cl == 0 and ub == 0,
        }

    def fn_render_dk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["temp_c"], 0, 120)
        wp = u.int_in(d["wear_pct"], 0, 100)
        rs = u.int_in(d["realloc_sec"], 0, 100000)
        if None in (tc, wp, rs):
            return u.inv(tid, "bad_input")
        risk = (1 if tc >= 65 else 0) + (1 if wp >= 80 else 0) + (2 if rs > 0 else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "life_rem_pct": 100 - wp,
            "risk_score": risk,
            "replace_soon": risk >= 2,
        }

    RENDER_FNS = {
        "zotero-bibtex-dedupe": fn_render_bb,
        "window-func-sql-gen": fn_render_wn,
        "sec-xplat-wezterm-lua-lint": fn_render_wz,
        "shortcuts-keybind-conflict": fn_render_ky,
        "smartctl-disk-health": fn_render_dk,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "sys_ln": "sysctl-tuning-lint",
        "udv_rl": "udev-rules-gen",
        "win_ts": "win-task-scheduler-xml",
        "wgt_cl": "winget-export-clean",
        "xdg_de": "xdg-desktop-entry-gen",
    }

    def fn_render_sy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["conf_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        bounds = {
            "vm.swappiness": (0, 100),
            "net.core.somaxconn": (128, 65535),
            "net.ipv4.ip_forward": (0, 1),
            "fs.file-max": (1024, 10000000),
            "kernel.sysrq": (0, 1),
        }
        seen = {}
        dups = set()
        oor = set()
        entries = 0
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or s.startswith("#"):
                continue
            if "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            body = v[1:] if v.startswith("-") else v
            if not k or not v or not body or not u.digits(body):
                return u.inv(tid, "bad_input")
            iv = int(v)
            entries += 1
            if k in seen:
                dups.add(k)
            seen[k] = iv
            if k in bounds:
                lo, hi = bounds[k]
                if not (lo <= iv <= hi):
                    oor.add(k)
        if entries == 0:
            return u.inv(tid, "bad_input")
        dup_l = sorted(dups)
        oor_l = sorted(oor)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": entries,
            "effective_keys": len(seen),
            "duplicate_keys": dup_l,
            "out_of_range_keys": oor_l,
            "sysctl_ok": (not dup_l) and (not oor_l),
        }

    def fn_render_ud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rules_n"], 1, 500)
        mo = u.int_in(d["mode_oct"], 400, 777)
        gs = u.int_in(d["group_set"], 0, 500)
        if None in (rn, mo, gs) or gs > rn:
            return u.inv(tid, "bad_input")
        d1, d2, d3 = (mo // 100), (mo // 10) % 10, mo % 10
        if d1 > 7 or d2 > 7 or d3 > 7:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "world_writable": (d3 & 2) != 0,
            "group_cov_bps": u.div_he(gs * 10000, rn),
            "safe_mode": (d3 & 2) == 0,
        }

    def fn_render_wt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["job_spec"], 200)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv or any(c in v for c in "<>&"):
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"name", "cmd", "args", "every_min", "timeout_min"}:
            return u.inv(tid, "bad_input")
        if not u.digits(kv["every_min"]) or not u.digits(kv["timeout_min"]):
            return u.inv(tid, "bad_input")
        ev = int(kv["every_min"])
        tm = int(kv["timeout_min"])
        if not (1 <= ev <= 1440) or not (1 <= tm <= 1440):
            return u.inv(tid, "bad_input")
        xml = [
            "<Task version='1.2'>",
            f"<RegistrationInfo><URI>\\{kv['name']}</URI></RegistrationInfo>",
            f"<Triggers><TimeTrigger><Repetition><Interval>PT{ev}M</Interval></Repetition></TimeTrigger></Triggers>",
            f"<Settings><ExecutionTimeLimit>PT{tm}M</ExecutionTimeLimit></Settings>",
            f"<Actions><Exec><Command>{kv['cmd']}</Command><Arguments>{kv['args']}</Arguments></Exec></Actions>",
            "</Task>",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "runs_per_day": 1440 // ev,
            "overlap_risk": tm >= ev,
            "xml_lines": xml,
            "xml_ok": tm < ev,
        }

    def fn_render_wg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["export_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        seen = {}
        dups = 0
        unpinned = []
        raw_cnt = 0
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or "/" not in s or "@" not in s:
                return u.inv(tid, "bad_input")
            src, rest = s.split("/", 1)
            if "@" not in rest:
                return u.inv(tid, "bad_input")
            pid, ver = rest.split("@", 1)
            src, pid, ver = src.strip(), pid.strip(), ver.strip()
            if src not in ("winget", "msstore") or not pid:
                return u.inv(tid, "bad_input")
            raw_cnt += 1
            key = src + "/" + pid
            if key in seen:
                dups += 1
                continue
            seen[key] = ver
            if not ver or ver.lower() == "latest":
                unpinned.append(pid)
        if raw_cnt == 0:
            return u.inv(tid, "bad_input")
        clean = sorted(k.split("/", 1)[1] + "=" + v for k, v in seen.items() if v and v.lower() != "latest")
        unpinned.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "raw_count": raw_cnt,
            "removed_dups": dups,
            "unpinned_ids": unpinned,
            "clean_packages": clean,
            "reproducible": dups == 0 and len(unpinned) == 0,
        }

    def fn_render_xd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ea = u.int_in(d["exec_args"], 0, 50)
        mc = u.int_in(d["mime_cnt"], 0, 200)
        hi = u.int_in(d["has_icon"], 0, 10)
        if None in (ea, mc, hi):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "total_tokens": 1 + ea,
            "handles_files": mc > 0,
            "launcher_ready": hi >= 1,
        }

    RENDER_FNS = {
        "sysctl-tuning-lint": fn_render_sy,
        "udev-rules-gen": fn_render_ud,
        "win-task-scheduler-xml": fn_render_wt,
        "winget-export-clean": fn_render_wg,
        "xdg-desktop-entry-gen": fn_render_xd,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "wt_ig": "sw-git-worktree-gitignore-check",
        "wt_lk": "sw-git-worktree-lock-audit",
        "ig_pr": "sw-gitignore-dead-rule-prune",
        "md_rd": "sec-mdadm-raid-health-parse",
        "pc_cr": "sec-pacemaker-corosync-audit",
    }

    def fn_render_gi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        untracked_raw = u.str_id(d["untracked_raw"], 4000)
        exclude_raw = u.str_id(d["exclude_raw"], 4000)
        if untracked_raw is None or exclude_raw is None:
            return u.inv(tid, "bad_input")
        paths = []
        seen_p = set()
        for seg in untracked_raw.split("|"):
            p = seg.strip()
            if not p:
                continue
            if len(p) > 200 or p.startswith("/") or p.endswith("/"):
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in p):
                return u.inv(tid, "bad_input")
            if any(x in ("", ".", "..") for x in p.split("/")):
                return u.inv(tid, "bad_input")
            if p in seen_p:
                return u.inv(tid, "bad_input")
            seen_p.add(p)
            paths.append(p)
        if not paths or len(paths) > 500:
            return u.inv(tid, "bad_input")
        rules = []
        for seg in exclude_raw.split("|"):
            s = seg.strip()
            if not s or s.startswith("#"):
                continue
            neg = False
            if s.startswith("!"):
                neg = True
                s = s[1:].strip()
            if not s or s.startswith("!"):
                return u.inv(tid, "bad_input")
            dir_only = False
            if s.endswith("/"):
                dir_only = True
                s = s[:-1]
            if not s or len(s) > 200 or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
            rules.append((neg, dir_only, s, seg.strip()))
        if len(rules) > 500:
            return u.inv(tid, "bad_input")
        ignored_n = 0
        leaked = []
        for p in paths:
            ign = False
            for neg, dir_only, pat, _orig in rules:
                if _gi_rule_match(pat, dir_only, p):
                    ign = not neg
            if ign:
                ignored_n += 1
            else:
                leaked.append(p)
        leaked.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "total_untracked": len(paths),
            "ignored_n": ignored_n,
            "leaked_n": len(leaked),
            "leaked_files": leaked,
            "leak_free": len(leaked) == 0,
        }
    def fn_render_wl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["porcelain_raw"], 8000)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [s.strip() for s in raw.split("|")]
        blocks = []
        cur = None
        for ln in lines:
            if not ln:
                if cur is not None:
                    blocks.append(cur)
                    cur = None
                continue
            if ln.startswith("worktree "):
                if cur is not None:
                    blocks.append(cur)
                wp = ln[9:].strip()
                if not wp or len(wp) > 200 or any(ord(c) < 32 or ord(c) == 127 for c in wp):
                    return u.inv(tid, "bad_input")
                cur = {"path": wp, "head": "", "branch": "", "detached": False, "locked": False, "prunable": False}
            elif cur is None:
                return u.inv(tid, "bad_input")
            elif ln.startswith("HEAD "):
                if cur["head"]:
                    return u.inv(tid, "bad_input")
                h = ln[5:].strip()
                if len(h) not in (40, 64) or any(c not in "0123456789abcdef" for c in h):
                    return u.inv(tid, "bad_input")
                cur["head"] = h
            elif ln.startswith("branch "):
                if cur["branch"] or cur["detached"]:
                    return u.inv(tid, "bad_input")
                br = ln[7:].strip()
                if not br.startswith("refs/heads/") or len(br) <= 11 or len(br) > 200:
                    return u.inv(tid, "bad_input")
                if any(ord(c) < 32 or ord(c) == 127 or c == " " for c in br):
                    return u.inv(tid, "bad_input")
                cur["branch"] = br
            elif ln == "detached" or ln.startswith("detached "):
                if cur["detached"] or cur["branch"]:
                    return u.inv(tid, "bad_input")
                cur["detached"] = True
            elif ln == "locked" or ln.startswith("locked "):
                if cur["locked"]:
                    return u.inv(tid, "bad_input")
                cur["locked"] = True
            elif ln == "prunable" or ln.startswith("prunable "):
                if cur["prunable"]:
                    return u.inv(tid, "bad_input")
                cur["prunable"] = True
            elif ln == "bare":
                pass
            else:
                return u.inv(tid, "bad_input")
        if cur is not None:
            blocks.append(cur)
        if not blocks:
            return u.inv(tid, "bad_input")
        seen_paths = set()
        locked_paths = []
        prunable_paths = []
        locked_branches = []
        for b in blocks:
            if b["path"] in seen_paths:
                return u.inv(tid, "bad_input")
            seen_paths.add(b["path"])
            if not b["head"] or (not b["branch"] and not b["detached"]):
                return u.inv(tid, "bad_input")
            if b["branch"] and b["detached"]:
                return u.inv(tid, "bad_input")
            if b["locked"]:
                locked_paths.append(b["path"])
                locked_branches.append(b["branch"] if b["branch"] else "detached")
            if b["prunable"]:
                prunable_paths.append(b["path"])
        n = len(blocks)
        lk = len(locked_paths)
        pr = len(prunable_paths)
        return {
            "task_id": tid,
            "status": "valid",
            "worktrees": n,
            "locked_wt": lk,
            "prunable_wt": pr,
            "unlocked_wt": n - lk,
            "active_wt": n - pr,
            "needs_prune": pr > 0,
            "locked_paths": sorted(locked_paths),
            "prunable_paths": sorted(prunable_paths),
            "locked_branches": sorted(locked_branches),
        }
    def fn_render_gp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tracked_raw = u.str_id(d["tracked_raw"], 8000)
        gitignore_raw = u.str_id(d["gitignore_raw"], 8000)
        if tracked_raw is None or gitignore_raw is None:
            return u.inv(tid, "bad_input")
        paths = []
        seen_p = set()
        for seg in tracked_raw.split("|"):
            p = seg.strip()
            if not p:
                continue
            if len(p) > 200 or p.startswith("/") or p.endswith("/"):
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in p):
                return u.inv(tid, "bad_input")
            if any(x in ("", ".", "..") for x in p.split("/")):
                return u.inv(tid, "bad_input")
            if p in seen_p:
                return u.inv(tid, "bad_input")
            seen_p.add(p)
            paths.append(p)
        if not paths or len(paths) > 2000:
            return u.inv(tid, "bad_input")
        rules = []
        for seg in gitignore_raw.split("|"):
            s = seg.strip()
            if not s or s.startswith("#"):
                continue
            neg = False
            if s.startswith("!"):
                neg = True
                s = s[1:].strip()
            if not s or s.startswith("!"):
                return u.inv(tid, "bad_input")
            dir_only = False
            if s.endswith("/"):
                dir_only = True
                s = s[:-1]
            if not s or len(s) > 200 or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
            rules.append((neg, dir_only, s, seg.strip()))
        if not rules or len(rules) > 2000:
            return u.inv(tid, "bad_input")
        matches = []
        for neg, dir_only, pat, orig in rules:
            mset = []
            for p in paths:
                if _gi_rule_match(pat, dir_only, p):
                    mset.append(p)
            matches.append(mset)
        owner = {}
        for idx in range(len(rules)):
            for p in matches[idx]:
                owner[p] = idx
        effective = set(owner.values())
        matched_r = 0
        shadowed_r = 0
        dead_list = []
        shadowed_list = []
        for idx, rule in enumerate(rules):
            orig = rule[3]
            if not matches[idx]:
                dead_list.append(orig)
            else:
                matched_r += 1
                if idx not in effective:
                    shadowed_r += 1
                    shadowed_list.append(orig)
        tot = len(rules)
        dead = tot - matched_r
        prunable = dead + shadowed_r
        return {
            "task_id": tid,
            "status": "valid",
            "rules_tot": tot,
            "matched_r": matched_r,
            "shadowed_r": shadowed_r,
            "dead_rules": dead,
            "prunable_tot": prunable,
            "matched_bps": u.div_he(matched_r * 10000, tot),
            "dead_globs": sorted(dead_list),
            "shadowed_globs": sorted(shadowed_list),
        }
    def fn_render_md(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ms_raw = u.str_id(d["mdstat_raw"], 4000)
        md_raw = u.str_id(d["mdadm_raw"], 2000)
        if ms_raw is None or md_raw is None:
            return u.inv(tid, "bad_input")
        lines = [s.strip() for s in ms_raw.split("|")]
        lines = [s for s in lines if s]
        if len(lines) < 2:
            return u.inv(tid, "bad_input")
        if any(":" in ln for ln in lines[1:]):
            return u.inv(tid, "bad_input")
        if ":" not in lines[0]:
            return u.inv(tid, "bad_input")
        name_s, rest_s = lines[0].split(":", 1)
        md_name = name_s.strip()
        if not md_name or len(md_name) > 32 or not md_name.startswith("md"):
            return u.inv(tid, "bad_input")
        if any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-") for c in md_name):
            return u.inv(tid, "bad_input")
        toks = rest_s.split()
        if len(toks) < 2:
            return u.inv(tid, "bad_input")
        state_tok = ""
        level = ""
        dev_n = 0
        for tok in toks:
            low = tok.lower()
            if low in ("active", "inactive"):
                if state_tok:
                    return u.inv(tid, "bad_input")
                state_tok = low
            elif low.startswith("raid") or low in ("linear", "multipath"):
                if level or len(low) > 12 or not low.isascii():
                    return u.inv(tid, "bad_input")
                if low.startswith("raid") and not u.digits(low[4:]):
                    return u.inv(tid, "bad_input")
                level = low
            elif tok.startswith("(") and tok.endswith(")"):
                pass
            elif "[" in tok and "]" in tok:
                dev_n += 1
            else:
                return u.inv(tid, "bad_input")
        if not state_tok or not level or dev_n < 1:
            return u.inv(tid, "bad_input")
        st_text = " ".join(lines[1:]).replace("]", "] ")
        br_tot = -1
        br_act = -1
        mask = ""
        for part in st_text.split():
            p = part.strip()
            if p.startswith("[") and p.endswith("]"):
                inner = p[1:-1]
                if "/" in inner and len(inner) <= 9:
                    a_s, b_s = inner.split("/", 1)
                    if not (u.digits(a_s) and u.digits(b_s)):
                        return u.inv(tid, "bad_input")
                    if br_tot != -1:
                        return u.inv(tid, "bad_input")
                    br_tot, br_act = int(a_s), int(b_s)
                elif inner and len(inner) <= 64 and all(c in "U_" for c in inner):
                    if mask:
                        return u.inv(tid, "bad_input")
                    mask = inner
        if br_tot < 1 or br_act < 0 or br_act > br_tot or not mask:
            return u.inv(tid, "bad_input")
        if len(mask) != br_tot or mask.count("U") != br_act:
            return u.inv(tid, "bad_input")
        if state_tok == "inactive" and br_act != 0:
            return u.inv(tid, "bad_input")
        dlines = [s.strip() for s in md_raw.split("|")]
        dlines = [s for s in dlines if s]
        info = {}
        for ln in dlines:
            if ":" not in ln:
                return u.inv(tid, "bad_input")
            k_s, v_s = ln.split(":", 1)
            k = k_s.strip().lower()
            v = v_s.strip()
            if not k or not v or k in info or len(v) > 120:
                return u.inv(tid, "bad_input")
            info[k] = v
        req_k = {"name", "raid level", "raid devices", "active devices", "spare devices", "state"}
        allowed_k = req_k | {"array size", "total devices", "working devices", "failed devices", "uuid", "version", "creation time", "update time", "persistence", "intent bitmap", "check status", "consistency policy", "rebuild status", "layout"}
        if not req_k.issubset(set(info.keys())) or not set(info.keys()).issubset(allowed_k):
            return u.inv(tid, "bad_input")
        if info["name"].lower() != md_name.lower():
            return u.inv(tid, "bad_input")
        if info["raid level"].lower() != level:
            return u.inv(tid, "bad_input")
        for fk in ("raid devices", "active devices", "spare devices"):
            if not u.digits(info[fk]):
                return u.inv(tid, "bad_input")
        rd = int(info["raid devices"])
        ad = int(info["active devices"])
        sp = int(info["spare devices"])
        if rd < 1 or rd > 64 or ad > rd or sp > 32:
            return u.inv(tid, "bad_input")
        if rd != br_tot or ad != br_act:
            return u.inv(tid, "bad_input")
        if "total devices" in info:
            if not u.digits(info["total devices"]) or int(info["total devices"]) != rd + sp:
                return u.inv(tid, "bad_input")
        st_parts = [p.strip() for p in info["state"].lower().split(",") if p.strip()]
        allowed_st = {"clean", "active", "degraded", "recovering", "resyncing", "reshaping", "faulty", "inactive"}
        if not st_parts or any(p not in allowed_st for p in st_parts):
            return u.inv(tid, "bad_input")
        state_deg = any(p in ("degraded", "faulty", "inactive") for p in st_parts)
        missing = rd - ad
        if state_deg != (missing > 0):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "md_name": md_name,
            "raid_level": level,
            "raid_disks": rd,
            "active_disks": ad,
            "spare_disks": sp,
            "missing_disks": missing,
            "degraded": missing > 0,
            "can_rebuild": missing > 0 and sp >= missing,
            "md_ok": missing == 0,
        }
    def fn_render_pc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.str_id(d["corosync_raw"], 180)
        pr = u.str_id(d["pcs_raw"], 180)
        if cr is None or pr is None:
            return u.inv(tid, "bad_input")
        nodes = {}
        two_node = 0
        for seg in cr.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if k == "node":
                if "," not in v:
                    return u.inv(tid, "bad_input")
                nm, vt = v.split(",", 1)
                nm, vt = nm.strip(), vt.strip()
                if not nm or nm in nodes or not u.digits(vt):
                    return u.inv(tid, "bad_input")
                iv = int(vt)
                if not (1 <= iv <= 10):
                    return u.inv(tid, "bad_input")
                nodes[nm] = iv
            elif k == "two_node" and v in ("0", "1"):
                two_node = int(v)
            else:
                return u.inv(tid, "bad_input")
        if len(nodes) < 2:
            return u.inv(tid, "bad_input")
        pcs = {}
        for seg in pr.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            pcs[k.strip()] = v.strip()
        if set(pcs) != {"online", "stonith", "fencing_devs"}:
            return u.inv(tid, "bad_input")
        if pcs["stonith"] not in ("true", "false"):
            return u.inv(tid, "bad_input")
        online = [x.strip() for x in pcs["online"].split(",") if x.strip()]
        if any(x not in nodes for x in online):
            return u.inv(tid, "bad_input")
        fdevs = [x.strip() for x in pcs["fencing_devs"].split(",") if x.strip() and x.strip() != "none"]
        tot_v = sum(nodes.values())
        on_v = sum(nodes[x] for x in set(online))
        q_need = 1 if (two_node == 1 and len(nodes) == 2) else (tot_v // 2 + 1)
        has_q = on_v >= q_need
        f_ok = pcs["stonith"] == "true" and len(fdevs) >= 1
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": len(nodes),
            "online_votes": on_v,
            "quorum_needed": q_need,
            "has_quorum": has_q,
            "fencing_ok": f_ok,
            "cluster_healthy": has_q and f_ok,
        }

    RENDER_FNS = {
        "sw-git-worktree-gitignore-check": fn_render_gi,
        "sw-git-worktree-lock-audit": fn_render_wl,
        "sw-gitignore-dead-rule-prune": fn_render_gp,
        "sec-mdadm-raid-health-parse": fn_render_md,
        "sec-pacemaker-corosync-audit": fn_render_pc,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "pam_lm": "sec-pam-limits-conf-lint",
        "pgb_st": "sec-pgbackrest-stanza-lint",
        "pdm_qu": "sec-podman-quadlet-unit",
        "slt_pl": "sec-saltstack-pillar-lint",
        "smb_au": "sec-samba-smbconf-audit",
    }

    def fn_render_pm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["limits_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        pairs = {}
        rule_cnt = 0
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split()
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            dom, ltype, item, val = parts
            if ltype not in ("soft", "hard", "-"):
                return u.inv(tid, "bad_input")
            if val == "unlimited":
                iv = -1
            elif u.digits(val):
                iv = int(val)
            else:
                return u.inv(tid, "bad_input")
            rule_cnt += 1
            key = dom + "." + item
            rec = pairs.setdefault(key, {})
            if ltype == "-":
                rec["soft"] = iv
                rec["hard"] = iv
            else:
                rec[ltype] = iv
        if rule_cnt == 0:
            return u.inv(tid, "bad_input")
        bad_order = []
        miss_hard = []
        for k, rec in pairs.items():
            if "soft" in rec and "hard" not in rec:
                miss_hard.append(k)
            elif "soft" in rec and "hard" in rec:
                sv, hv = rec["soft"], rec["hard"]
                if hv != -1 and (sv == -1 or sv > hv):
                    bad_order.append(k)
        bad_order.sort()
        miss_hard.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": rule_cnt,
            "pair_count": len(pairs),
            "soft_gt_hard": bad_order,
            "missing_hard": miss_hard,
            "limits_ok": (not bad_order) and (not miss_hard),
        }

    def fn_render_pg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["conf_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        stanza = ""
        kv = {}
        for seg in raw.split("|"):
            s = seg.strip()
            if not s:
                continue
            if s.startswith("stanza="):
                stanza = s[7:].strip()
                if not stanza:
                    return u.inv(tid, "bad_input")
            elif s.startswith("[") and s.endswith("]"):
                stanza = s[1:-1].strip()
                if not stanza:
                    return u.inv(tid, "bad_input")
            elif "=" in s and stanza:
                k, v = s.split("=", 1)
                kv[k.strip()] = v.strip()
            else:
                return u.inv(tid, "bad_input")
        if not stanza or "repo1-retention-full" not in kv:
            return u.inv(tid, "bad_input")
        rf_s = kv["repo1-retention-full"]
        rd_s = kv.get("repo1-retention-diff", "0")
        if not u.digits(rf_s) or not u.digits(rd_s):
            return u.inv(tid, "bad_input")
        rf, rd = int(rf_s), int(rd_s)
        cipher = kv.get("repo1-cipher-type", "none").lower()
        enc_ok = cipher == "aes-256-cbc"
        ret_ok = rf >= 2
        return {
            "task_id": tid,
            "status": "valid",
            "stanza": stanza,
            "cipher": cipher,
            "ret_full": rf,
            "ret_diff": rd,
            "encrypted_strong": enc_ok,
            "policy_ok": enc_ok and ret_ok,
        }

    def fn_render_pd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["spec_raw"], 200)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"name", "image", "port", "user", "readonly"}:
            return u.inv(tid, "bad_input")
        if kv["readonly"] not in ("0", "1") or not u.digits(kv["user"]):
            return u.inv(tid, "bad_input")
        img = kv["image"]
        pinned = (":" in img) and (not img.endswith(":latest"))
        nonroot = int(kv["user"]) > 0
        ro = kv["readonly"] == "1"
        ini = [
            "[Unit]",
            "Description=" + kv["name"],
            "[Container]",
            "Image=" + img,
            "PublishPort=" + kv["port"],
            "User=" + kv["user"],
            "ReadOnly=" + ("true" if ro else "false"),
            "[Install]",
            "WantedBy=default.target",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "unit_name": kv["name"] + ".container",
            "pinned_image": pinned,
            "nonroot": nonroot,
            "ini_lines": ini,
            "quadlet_ok": pinned and nonroot and ro,
        }

    def fn_render_sl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.str_id(d["top_sls"], 160)
        pl = u.str_id(d["pillars"], 180)
        rf = u.str_id(d["refs"], 180)
        if None in (ts, pl, rf):
            return u.inv(tid, "bad_input")
        top_mods = set()
        for seg in ts.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            tgt, ms = s.split("=", 1)
            if not tgt.strip() or not ms.strip():
                return u.inv(tid, "bad_input")
            for m in ms.split(","):
                if m.strip():
                    top_mods.add(m.strip())
        pil_mods = {}
        all_keys = set()
        for seg in pl.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            m, ks = s.split("=", 1)
            m = m.strip()
            if not m or not ks.strip():
                return u.inv(tid, "bad_input")
            kset = {x.strip() for x in ks.split(",") if x.strip()}
            pil_mods[m] = kset
            all_keys |= kset
        ref_list = [x.strip() for x in rf.split("|") if x.strip()]
        if not top_mods or not pil_mods or not ref_list:
            return u.inv(tid, "bad_input")
        miss_mods = sorted(m for m in top_mods if m not in pil_mods)
        undef = sorted(set(r for r in ref_list if r not in all_keys))
        return {
            "task_id": tid,
            "status": "valid",
            "module_count": len(pil_mods),
            "ref_count": len(ref_list),
            "missing_modules": miss_mods,
            "undef_refs": undef,
            "pillar_clean": (not miss_mods) and (not undef),
        }

    def fn_render_sm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["smb_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        cur = ""
        sections = {}
        for seg in raw.split("|"):
            s = seg.strip()
            if not s:
                continue
            if s.startswith("section="):
                cur = s[8:].strip()
                if not cur:
                    return u.inv(tid, "bad_input")
                sections.setdefault(cur, {})
            elif s.startswith("[") and s.endswith("]"):
                cur = s[1:-1].strip()
                if not cur:
                    return u.inv(tid, "bad_input")
                sections.setdefault(cur, {})
            elif "=" in s and cur:
                k, v = s.split("=", 1)
                sections[cur][k.strip().lower()] = v.strip()
            else:
                return u.inv(tid, "bad_input")
        if "global" not in sections:
            return u.inv(tid, "bad_input")
        glob = sections["global"]
        min_p = glob.get("server min protocol", "NT1").upper()
        enc = glob.get("smb encrypt", "off").lower()
        shares = [nm for nm in sections if nm != "global"]
        if not shares:
            return u.inv(tid, "bad_input")
        guest_sh = []
        for sh in shares:
            sc = sections[sh]
            if sc.get("guest ok", "no").lower() == "yes" or sc.get("public", "no").lower() == "yes":
                guest_sh.append(sh)
        guest_sh.sort()
        smb3 = min_p.startswith("SMB3")
        enc_ok = enc in ("required", "desired", "mandatory")
        return {
            "task_id": tid,
            "status": "valid",
            "min_protocol": min_p,
            "share_count": len(shares),
            "guest_shares": guest_sh,
            "smb3_only": smb3,
            "hardened": smb3 and enc_ok and len(guest_sh) == 0,
        }

    RENDER_FNS = {
        "sec-pam-limits-conf-lint": fn_render_pm,
        "sec-pgbackrest-stanza-lint": fn_render_pg,
        "sec-podman-quadlet-unit": fn_render_pd,
        "sec-saltstack-pillar-lint": fn_render_sl,
        "sec-samba-smbconf-audit": fn_render_sm,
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
