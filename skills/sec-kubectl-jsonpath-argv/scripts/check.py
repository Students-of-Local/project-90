#!/usr/bin/env python3
"""Clean-room independent verifier for sec-kubectl-jsonpath-argv."""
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
  "sec-kubectl-jsonpath-argv": "sec-kubectl-jsonpath-argv",
  "sec-kubectl-top-ratio-parse": "sec-kubectl-top-ratio-parse",
  "sec-log-grep-zgrep-pipeline": "sec-log-grep-zgrep-pipeline",
  "sec-lvm-zfs-cli-dryrun": "sec-lvm-zfs-cli-dryrun",
  "sec-makefile-dep-graph-lint": "sec-makefile-dep-graph-lint",
  "sec-meson-build-options-lint": "sec-meson-build-options-lint",
  "sec-mtr-traceroute-parse": "sec-mtr-traceroute-parse",
  "sec-nmap-safe-discovery-argv": "sec-nmap-safe-discovery-argv",
  "sec-nushell-table-pipeline": "sec-nushell-table-pipeline",
  "sec-openssl-sclient-verify": "sec-openssl-sclient-verify",
  "sec-pandoc-cli-convert-argv": "sec-pandoc-cli-convert-argv",
  "sec-parallel-xargs-safe-argv": "sec-parallel-xargs-safe-argv",
  "sec-perl-oneliner-regex": "sec-perl-oneliner-regex",
  "sec-pg-dump-restore-argv": "sec-pg-dump-restore-argv",
  "sec-posix-sh-checkbashisms": "sec-posix-sh-checkbashisms",
  "sec-pre-commit-hook-bash": "sec-pre-commit-hook-bash",
  "sec-ps-top-rss-rollup": "sec-ps-top-rss-rollup",
  "sec-rclone-bisync-check-argv": "sec-rclone-bisync-check-argv",
  "sec-screen-tmux-session-plan": "sec-screen-tmux-session-plan",
  "sec-sed-bsd-gnu-portability": "sec-sed-bsd-gnu-portability"
}
REQ_FIELDS = {
  "sec-kubectl-jsonpath-argv": [
    "qrys_n",
    "ro_ok",
    "ns_ok",
    "jp_ok"
  ],
  "sec-kubectl-top-ratio-parse": [
    "top_spec"
  ],
  "sec-log-grep-zgrep-pipeline": [
    "segs_n",
    "ord_n",
    "gap_n",
    "cor_n"
  ],
  "sec-lvm-zfs-cli-dryrun": [
    "used_gb",
    "snap_gb",
    "pool_gb",
    "vols_n"
  ],
  "sec-makefile-dep-graph-lint": [
    "makefile_src"
  ],
  "sec-meson-build-options-lint": [
    "opts_n",
    "type_ok",
    "hash_ok",
    "wrap_ok"
  ],
  "sec-mtr-traceroute-parse": [
    "hops_n",
    "ok_hops",
    "loss_n",
    "spk_n"
  ],
  "sec-nmap-safe-discovery-argv": [
    "hosts_n",
    "ports_n",
    "cap_prb",
    "rate_ps"
  ],
  "sec-nushell-table-pipeline": [
    "cols_n",
    "typ_ok",
    "flt_ok",
    "srt_ok"
  ],
  "sec-openssl-sclient-verify": [
    "nbf_d",
    "naf_d",
    "now_d",
    "warn_d"
  ],
  "sec-pandoc-cli-convert-argv": [
    "docs_n",
    "meta_ok",
    "fmt_ok",
    "safe_ok"
  ],
  "sec-parallel-xargs-safe-argv": [
    "jobs_n",
    "slot_mb",
    "base_mb",
    "ram_mb"
  ],
  "sec-perl-oneliner-regex": [
    "blks_n",
    "hit_n",
    "esc_bad",
    "ovf_n"
  ],
  "sec-pg-dump-restore-argv": [
    "tbls_n",
    "sch_ok",
    "own_ok",
    "tx_ok"
  ],
  "sec-posix-sh-checkbashisms": [
    "lines_n",
    "posix_n",
    "bsh_n",
    "arr_n"
  ],
  "sec-pre-commit-hook-bash": [
    "stgd_n",
    "null_ok",
    "lint_ok",
    "exit_ok"
  ],
  "sec-ps-top-rss-rollup": [
    "app_mb",
    "buf_mb",
    "lim_mb",
    "procs_n"
  ],
  "sec-rclone-bisync-check-argv": [
    "objs_n",
    "eq_n",
    "drift_n",
    "del_n"
  ],
  "sec-screen-tmux-session-plan": [
    "panes_n",
    "cmd_ok",
    "dir_ok",
    "log_ok"
  ],
  "sec-sed-bsd-gnu-portability": [
    "sh_src"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-kubectl-jsonpath-argv": [
    "jp_ok",
    "ns_ok",
    "qrys_n",
    "ro_ok"
  ],
  "sec-kubectl-top-ratio-parse": [
    "top_spec"
  ],
  "sec-log-grep-zgrep-pipeline": [
    "cor_n",
    "gap_n",
    "ord_n",
    "segs_n"
  ],
  "sec-lvm-zfs-cli-dryrun": [
    "pool_gb",
    "snap_gb",
    "used_gb",
    "vols_n"
  ],
  "sec-makefile-dep-graph-lint": [
    "makefile_src"
  ],
  "sec-meson-build-options-lint": [
    "hash_ok",
    "opts_n",
    "type_ok",
    "wrap_ok"
  ],
  "sec-mtr-traceroute-parse": [
    "hops_n",
    "loss_n",
    "ok_hops",
    "spk_n"
  ],
  "sec-nmap-safe-discovery-argv": [
    "cap_prb",
    "hosts_n",
    "ports_n",
    "rate_ps"
  ],
  "sec-nushell-table-pipeline": [
    "cols_n",
    "flt_ok",
    "srt_ok",
    "typ_ok"
  ],
  "sec-openssl-sclient-verify": [
    "naf_d",
    "nbf_d",
    "now_d",
    "warn_d"
  ],
  "sec-pandoc-cli-convert-argv": [
    "docs_n",
    "fmt_ok",
    "meta_ok",
    "safe_ok"
  ],
  "sec-parallel-xargs-safe-argv": [
    "base_mb",
    "jobs_n",
    "ram_mb",
    "slot_mb"
  ],
  "sec-perl-oneliner-regex": [
    "blks_n",
    "esc_bad",
    "hit_n",
    "ovf_n"
  ],
  "sec-pg-dump-restore-argv": [
    "own_ok",
    "sch_ok",
    "tbls_n",
    "tx_ok"
  ],
  "sec-posix-sh-checkbashisms": [
    "arr_n",
    "bsh_n",
    "lines_n",
    "posix_n"
  ],
  "sec-pre-commit-hook-bash": [
    "exit_ok",
    "lint_ok",
    "null_ok",
    "stgd_n"
  ],
  "sec-ps-top-rss-rollup": [
    "app_mb",
    "buf_mb",
    "lim_mb",
    "procs_n"
  ],
  "sec-rclone-bisync-check-argv": [
    "del_n",
    "drift_n",
    "eq_n",
    "objs_n"
  ],
  "sec-screen-tmux-session-plan": [
    "cmd_ok",
    "dir_ok",
    "log_ok",
    "panes_n"
  ],
  "sec-sed-bsd-gnu-portability": [
    "sh_src"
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
        "kct_jpt": "sec-kubectl-jsonpath-argv",
        "kct_top": "sec-kubectl-top-ratio-parse",
        "log_zgr": "sec-log-grep-zgrep-pipeline",
        "lvm_zfs": "sec-lvm-zfs-cli-dryrun",
        "mkf_dep": "sec-makefile-dep-graph-lint",
    }

    def fn_check_kct_jpt(tid, d, u):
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
        v0 = u.int_in(d["qrys_n"], 1, 5000)
        v1 = u.int_in(d["ro_ok"], 0, 5000)
        v2 = u.int_in(d["ns_ok"], 0, 5000)
        v3 = u.int_in(d["jp_ok"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or max(v1, v2, v3) > v0:
            return u.inv(tid, "bad_input")
        tot = 3 * v0 - (v1 + v2 + v3)
        rt = rhe(v1 * 10000, v0)
        res = {"task_id": tid, "status": "valid"}
        res["kct_gap"] = tot
        res["ro_bps"] = rt
        res["kct_ok"] = not (tot >= 1)
        return res

    def fn_check_kct_top(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["top_spec"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        recs = body.split("|")
        if len(recs) < 1 or len(recs) > 30:
            return u.inv(tid, "bad_input")
        pods = set()
        tc = tlc = tm = tlm = 0
        over = []
        for raw_r in recs:
            r = raw_r.strip()
            ai = r.find("@")
            if ai <= 0 or r.find("@", ai + 1) != -1:
                return u.inv(tid, "bad_input")
            pn = r[:ai]
            if len(pn) > 32 or pn in pods:
                return u.inv(tid, "bad_input")
            for c in pn:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                    return u.inv(tid, "bad_input")
            mp = {}
            for item in r[ai + 1:].split(","):
                ep = item.find("=")
                if ep <= 0:
                    return u.inv(tid, "bad_input")
                k = item[:ep].strip()
                v = item[ep + 1:].strip()
                if not k or not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if len(mp) != 2 or "cpu" not in mp or "mem" not in mp:
                return u.inv(tid, "bad_input")
            c_p = mp["cpu"].split("/")
            m_p = mp["mem"].split("/")
            if len(c_p) != 2 or len(m_p) != 2:
                return u.inv(tid, "bad_input")
            if c_p[0][-1:] != "m" or c_p[1][-1:] != "m" or m_p[0][-2:] != "Mi" or m_p[1][-2:] != "Mi":
                return u.inv(tid, "bad_input")
            cu = u.csv_int(c_p[0][:-1], 0, 1000000)
            cl = u.csv_int(c_p[1][:-1], 1, 1000000)
            mu = u.csv_int(m_p[0][:-2], 0, 1048576)
            ml = u.csv_int(m_p[1][:-2], 1, 1048576)
            if any(x is None for x in (cu, cl, mu, ml)):
                return u.inv(tid, "bad_input")
            pods.add(pn)
            tc += cu
            tlc += cl
            tm += mu
            tlm += ml
            if rhe(cu * 10000, cl) >= 8000 or rhe(mu * 10000, ml) >= 8000:
                over.append(pn)
        return {
            "task_id": tid,
            "status": "valid",
            "pod_count": len(recs),
            "cpu_util_bps": rhe(tc * 10000, tlc),
            "mem_util_bps": rhe(tm * 10000, tlm),
            "hot_pods": sorted(over),
            "cap_ok": (tc <= tlc) and (tm <= tlm) and (not over),
        }

    def fn_check_log_zgr(tid, d, u):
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
        v0 = u.int_in(d["segs_n"], 1, 50000)
        v1 = u.int_in(d["ord_n"], 0, 50000)
        v2 = u.int_in(d["gap_n"], 0, 50000)
        v3 = u.int_in(d["cor_n"], 0, 50000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["unord_n"] = df
        out["ord_bps"] = pc
        out["pipe_ok"] = (df + v2 + v3) == 0
        return out

    def fn_check_lvm_zfs(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["used_gb"], 1, 1000000)
        v1 = u.int_in(d["snap_gb"], 0, 500000)
        v2 = u.int_in(d["pool_gb"], 1, 1000000)
        v3 = u.int_in(d["vols_n"], 1, 5000)
        if any(x is None for x in (v0, v1, v2, v3)):
            return u.inv(tid, "bad_input")
        tt = v1 + v0
        rt = rhe(tt * 10000, v2)
        ex = tt - v2 if tt > v2 else 0
        res = {"task_id": tid, "status": "valid"}
        res["tot_gb"] = tt
        res["pool_bps"] = rt
        res["over_gb"] = ex
        res["pool_ok"] = v2 >= tt
        return res

    def fn_check_mkf_dep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["makefile_src"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        lines = [x.strip() for x in body.split(";") if x.strip()]
        if len(lines) < 1 or len(lines) > 30:
            return u.inv(tid, "bad_input")
        del_on_err = False
        adj = {}
        spc_bad = []
        for ln in lines:
            ci = ln.find(":")
            if ci <= 0:
                return u.inv(tid, "bad_input")
            name = ln[:ci].strip()
            if len(name) < 1 or len(name) > 32:
                return u.inv(tid, "bad_input")
            for c in name:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-./"):
                    return u.inv(tid, "bad_input")
            if name == ".DELETE_ON_ERROR":
                del_on_err = True
                continue
            if name in adj:
                return u.inv(tid, "bad_input")
            rest = ln[ci + 1:]
            pi = rest.find("|")
            if pi != -1:
                dpart = rest[:pi]
                rpart = rest[pi + 1:].strip()
                if rpart[:4] == "SPC ":
                    spc_bad.append(name)
                elif rpart[:4] != "TAB ":
                    return u.inv(tid, "bad_input")
            else:
                dpart = rest
            ds = dpart.strip().split()
            for dep in ds:
                for c in dep:
                    if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-./"):
                        return u.inv(tid, "bad_input")
            adj[name] = ds
        if not adj:
            return u.inv(tid, "bad_input")
        in_cyc = []
        for node in sorted(adj):
            seen = set()
            frontier = list(adj[node])
            hit = False
            while frontier:
                cur = frontier.pop(0)
                if cur not in adj:
                    continue
                if cur == node:
                    hit = True
                    break
                if cur not in seen:
                    seen.add(cur)
                    frontier.extend(adj[cur])
            if hit:
                in_cyc.append(node)
        return {
            "task_id": tid,
            "status": "valid",
            "target_count": len(adj),
            "has_delete_on_error": del_on_err,
            "bad_tab_targets": sorted(spc_bad),
            "cycle_targets": in_cyc,
            "make_ok": del_on_err and (not spc_bad) and (not in_cyc),
        }

    CHECK_FNS = {
        "sec-kubectl-jsonpath-argv": fn_check_kct_jpt,
        "sec-kubectl-top-ratio-parse": fn_check_kct_top,
        "sec-log-grep-zgrep-pipeline": fn_check_log_zgr,
        "sec-lvm-zfs-cli-dryrun": fn_check_lvm_zfs,
        "sec-makefile-dep-graph-lint": fn_check_mkf_dep,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "msn_opt": "sec-meson-build-options-lint",
        "mtr_hop": "sec-mtr-traceroute-parse",
        "nmp_dsc": "sec-nmap-safe-discovery-argv",
        "nsh_tbl": "sec-nushell-table-pipeline",
        "ssl_scl": "sec-openssl-sclient-verify",
    }

    def fn_check_msn_opt(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["opts_n"], 1, 5000)
        v1 = u.int_in(d["type_ok"], 0, 5000)
        v2 = u.int_in(d["hash_ok"], 0, 5000)
        v3 = u.int_in(d["wrap_ok"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or max(v1, v2, v3) > v0:
            return u.inv(tid, "bad_input")
        tot = 3 * v0 - (v1 + v2 + v3)
        rt = rhe(v1 * 10000, v0)
        res = {"task_id": tid, "status": "valid"}
        res["opt_gap"] = tot
        res["type_bps"] = rt
        res["meson_ok"] = not (tot >= 1)
        return res

    def fn_check_mtr_hop(tid, d, u):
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
        v0 = u.int_in(d["hops_n"], 1, 255)
        v1 = u.int_in(d["ok_hops"], 0, 255)
        v2 = u.int_in(d["loss_n"], 0, 255)
        v3 = u.int_in(d["spk_n"], 0, 255)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["bad_hops"] = df
        out["hop_bps"] = pc
        out["path_ok"] = (df + v2 + v3) == 0
        return out

    def fn_check_nmp_dsc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["hosts_n"], 1, 65536)
        v1 = u.int_in(d["ports_n"], 1, 65535)
        v2 = u.int_in(d["cap_prb"], 1, 1000000)
        v3 = u.int_in(d["rate_ps"], 1, 10000)
        if any(x is None for x in (v0, v1, v2, v3)):
            return u.inv(tid, "bad_input")
        tt = v1 + v0
        rt = rhe(tt * 10000, v2)
        ex = tt - v2 if tt > v2 else 0
        res = {"task_id": tid, "status": "valid"}
        res["sum_hp"] = tt
        res["use_bps"] = rt
        res["over_hp"] = ex
        res["scan_ok"] = v2 >= tt
        return res

    def fn_check_nsh_tbl(tid, d, u):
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
        v0 = u.int_in(d["cols_n"], 1, 2000)
        v1 = u.int_in(d["typ_ok"], 0, 2000)
        v2 = u.int_in(d["flt_ok"], 0, 2000)
        v3 = u.int_in(d["srt_ok"], 0, 2000)
        if any(x is None for x in (v0, v1, v2, v3)) or max(v1, v2, v3) > v0:
            return u.inv(tid, "bad_input")
        tot = 3 * v0 - (v1 + v2 + v3)
        rt = rhe(v1 * 10000, v0)
        res = {"task_id": tid, "status": "valid"}
        res["tbl_gap"] = tot
        res["typ_bps"] = rt
        res["nu_ok"] = not (tot >= 1)
        return res

    def fn_check_ssl_scl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["nbf_d"], 1000, 100000)
        v1 = u.int_in(d["naf_d"], 1000, 100000)
        v2 = u.int_in(d["now_d"], 1000, 100000)
        v3 = u.int_in(d["warn_d"], 0, 365)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 < v0:
            return u.inv(tid, "bad_input")
        lf = v1 - v0
        lm = v1 + v3
        lt = lm - v2 if lm > v2 else 0
        dd = v2 > lm
        out = {"task_id": tid, "status": "valid"}
        out["life_d"] = lf
        out["rem_d"] = lt
        out["expired"] = dd
        out["tls_ok"] = (not dd) and not (v0 > v2 + v3)
        return out

    CHECK_FNS = {
        "sec-meson-build-options-lint": fn_check_msn_opt,
        "sec-mtr-traceroute-parse": fn_check_mtr_hop,
        "sec-nmap-safe-discovery-argv": fn_check_nmp_dsc,
        "sec-nushell-table-pipeline": fn_check_nsh_tbl,
        "sec-openssl-sclient-verify": fn_check_ssl_scl,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "pnd_cnv": "sec-pandoc-cli-convert-argv",
        "xrg_par": "sec-parallel-xargs-safe-argv",
        "prl_rgx": "sec-perl-oneliner-regex",
        "pgd_rst": "sec-pg-dump-restore-argv",
        "sh_bsh": "sec-posix-sh-checkbashisms",
    }

    def fn_check_pnd_cnv(tid, d, u):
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
        v0 = u.int_in(d["docs_n"], 1, 5000)
        v1 = u.int_in(d["meta_ok"], 0, 5000)
        v2 = u.int_in(d["fmt_ok"], 0, 5000)
        v3 = u.int_in(d["safe_ok"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or max(v1, v2, v3) > v0:
            return u.inv(tid, "bad_input")
        tot = 3 * v0 - (v1 + v2 + v3)
        rt = rhe(v1 * 10000, v0)
        res = {"task_id": tid, "status": "valid"}
        res["doc_gap"] = tot
        res["meta_bps"] = rt
        res["pnd_ok"] = not (tot >= 1)
        return res

    def fn_check_xrg_par(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["jobs_n"], 1, 512)
        v1 = u.int_in(d["slot_mb"], 1, 65536)
        v2 = u.int_in(d["base_mb"], 0, 65536)
        v3 = u.int_in(d["ram_mb"], 64, 1048576)
        if any(x is None for x in (v0, v1, v2, v3)):
            return u.inv(tid, "bad_input")
        rw = v2 + v1 * v0
        sc = rw
        df = v3 - sc
        res = {"task_id": tid, "status": "valid"}
        res["need_mb"] = sc
        res["free_mb"] = df
        res["mem_ok"] = v3 >= sc
        return res

    def fn_check_prl_rgx(tid, d, u):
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
        v0 = u.int_in(d["blks_n"], 1, 10000)
        v1 = u.int_in(d["hit_n"], 0, 10000)
        v2 = u.int_in(d["esc_bad"], 0, 5000)
        v3 = u.int_in(d["ovf_n"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["miss_n"] = df
        out["hit_bps"] = pc
        out["prl_ok"] = (df + v2 + v3) == 0
        return out

    def fn_check_pgd_rst(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["tbls_n"], 1, 5000)
        v1 = u.int_in(d["sch_ok"], 0, 5000)
        v2 = u.int_in(d["own_ok"], 0, 5000)
        v3 = u.int_in(d["tx_ok"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or max(v1, v2, v3) > v0:
            return u.inv(tid, "bad_input")
        tot = 3 * v0 - (v1 + v2 + v3)
        rt = rhe(v1 * 10000, v0)
        res = {"task_id": tid, "status": "valid"}
        res["pg_gap"] = tot
        res["sch_bps"] = rt
        res["pg_ok"] = not (tot >= 1)
        return res

    def fn_check_sh_bsh(tid, d, u):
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
        v0 = u.int_in(d["lines_n"], 1, 50000)
        v1 = u.int_in(d["posix_n"], 0, 50000)
        v2 = u.int_in(d["bsh_n"], 0, 10000)
        v3 = u.int_in(d["arr_n"], 0, 10000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["nonp_n"] = df
        out["posix_bps"] = pc
        out["sh_ok"] = (df + v2 + v3) == 0
        return out

    CHECK_FNS = {
        "sec-pandoc-cli-convert-argv": fn_check_pnd_cnv,
        "sec-parallel-xargs-safe-argv": fn_check_xrg_par,
        "sec-perl-oneliner-regex": fn_check_prl_rgx,
        "sec-pg-dump-restore-argv": fn_check_pgd_rst,
        "sec-posix-sh-checkbashisms": fn_check_sh_bsh,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "pch_bsh": "sec-pre-commit-hook-bash",
        "ps_rss": "sec-ps-top-rss-rollup",
        "rcl_bsy": "sec-rclone-bisync-check-argv",
        "tmx_pln": "sec-screen-tmux-session-plan",
        "sed_prt": "sec-sed-bsd-gnu-portability",
    }

    def fn_check_pch_bsh(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["stgd_n"], 1, 5000)
        v1 = u.int_in(d["null_ok"], 0, 5000)
        v2 = u.int_in(d["lint_ok"], 0, 5000)
        v3 = u.int_in(d["exit_ok"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or max(v1, v2, v3) > v0:
            return u.inv(tid, "bad_input")
        tot = 3 * v0 - (v1 + v2 + v3)
        rt = rhe(v1 * 10000, v0)
        res = {"task_id": tid, "status": "valid"}
        res["hook_gap"] = tot
        res["null_bps"] = rt
        res["hook_ok"] = not (tot >= 1)
        return res

    def fn_check_ps_rss(tid, d, u):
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
        v0 = u.int_in(d["app_mb"], 1, 1048576)
        v1 = u.int_in(d["buf_mb"], 0, 524288)
        v2 = u.int_in(d["lim_mb"], 1, 1048576)
        v3 = u.int_in(d["procs_n"], 1, 50000)
        if any(x is None for x in (v0, v1, v2, v3)):
            return u.inv(tid, "bad_input")
        tt = v1 + v0
        rt = rhe(tt * 10000, v2)
        ex = tt - v2 if tt > v2 else 0
        res = {"task_id": tid, "status": "valid"}
        res["tot_mb"] = tt
        res["rss_bps"] = rt
        res["over_mb"] = ex
        res["rss_ok"] = v2 >= tt
        return res

    def fn_check_rcl_bsy(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["objs_n"], 1, 500000)
        v1 = u.int_in(d["eq_n"], 0, 500000)
        v2 = u.int_in(d["drift_n"], 0, 500000)
        v3 = u.int_in(d["del_n"], 0, 500000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["diff_n"] = df
        out["eq_bps"] = pc
        out["sync_ok"] = (df + v2 + v3) == 0
        return out

    def fn_check_tmx_pln(tid, d, u):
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
        v0 = u.int_in(d["panes_n"], 1, 500)
        v1 = u.int_in(d["cmd_ok"], 0, 500)
        v2 = u.int_in(d["dir_ok"], 0, 500)
        v3 = u.int_in(d["log_ok"], 0, 500)
        if any(x is None for x in (v0, v1, v2, v3)) or max(v1, v2, v3) > v0:
            return u.inv(tid, "bad_input")
        tot = 3 * v0 - (v1 + v2 + v3)
        rt = rhe(v1 * 10000, v0)
        res = {"task_id": tid, "status": "valid"}
        res["pln_gap"] = tot
        res["cmd_bps"] = rt
        res["tmux_ok"] = not (tot >= 1)
        return res

    def fn_check_sed_prt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["sh_src"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000 or (body.count("'") & 1) == 1:
            return u.inv(tid, "bad_input")
        stmts = [x.strip() for x in body.split(";") if x.strip()]
        if len(stmts) < 1 or len(stmts) > 20:
            return u.inv(tid, "bad_input")
        cnt = 0
        fset = set()
        out_cmds = []
        for st in stmts:
            rew = st
            sp = rew.find(" ")
            prog = rew[:sp] if sp != -1 else rew
            if prog == "sed":
                if rew.find(" -i ") != -1:
                    rew = rew.replace(" -i ", " -i.bak ")
                    cnt += 1
                    fset.add("sed_inplace")
                if rew.find(" -r ") != -1:
                    rew = rew.replace(" -r ", " -E ")
                    cnt += 1
                    fset.add("sed_r_flag")
            elif prog == "grep" and rew.find(" -P ") != -1:
                rew = rew.replace(" -P ", " -E ")
                cnt += 1
                fset.add("grep_pcre")
            elif prog == "date" and rew.find(" -d ") != -1:
                cnt += 1
                fset.add("date_gnu_d")
            elif prog == "readlink" and rew.find(" -f ") != -1:
                cnt += 1
                fset.add("readlink_f")
            out_cmds.append(rew)
        return {
            "task_id": tid,
            "status": "valid",
            "cmd_count": len(stmts),
            "gnu_hits": cnt,
            "findings": sorted(fset),
            "portable_src": "; ".join(out_cmds),
            "sed_ok": cnt == 0,
        }

    CHECK_FNS = {
        "sec-pre-commit-hook-bash": fn_check_pch_bsh,
        "sec-ps-top-rss-rollup": fn_check_ps_rss,
        "sec-rclone-bisync-check-argv": fn_check_rcl_bsy,
        "sec-screen-tmux-session-plan": fn_check_tmx_pln,
        "sec-sed-bsd-gnu-portability": fn_check_sed_prt,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Kubernetes cluster query to read-only kubectl jsonpath command": "sec-kubectl-jsonpath-argv",
  "kubectl top pods + limits YAML to CPU/Mem utilization ratio": "sec-kubectl-top-ratio-parse",
  "Rotated .log/.gz/.zst file tree to chronological search pipeline": "sec-log-grep-zgrep-pipeline",
  "Volume snapshot & trim inspection spec to read-only CLI script": "sec-lvm-zfs-cli-dryrun",
  "GNU Makefile to tab check, .DELETE_ON_ERROR & cycle audit": "sec-makefile-dep-graph-lint",
  "meson.options & subprojects/*.wrap to option & hash lint": "sec-meson-build-options-lint",
  "mtr --json / traceroute dump to hop-loss & latency spike JSON": "sec-mtr-traceroute-parse",
  "Authorized CIDR port check spec to bounded read-only nmap argv": "sec-nmap-safe-discovery-argv",
  "Structured table transform spec to verified Nushell pipeline": "sec-nushell-table-pipeline",
  "TLS handshake debug target to openssl s_client verification cmd": "sec-openssl-sclient-verify",
  "Document conversion spec to safe pandoc argv & metadata flags": "sec-pandoc-cli-convert-argv",
  "Batch file-op spec to null-safe xargs -0 / GNU parallel argv": "sec-parallel-xargs-safe-argv",
  "Multi-line block text transform to verified perl -0777 -pe cmd": "sec-perl-oneliner-regex",
  "Postgres dump/restore spec to safe pg_dump & pg_restore argv": "sec-pg-dump-restore-argv",
  "#!/bin/sh script to bashism detection & POSIX dash rewrite": "sec-posix-sh-checkbashisms",
  "Staged-file linter spec to null-safe git pre-commit hook": "sec-pre-commit-hook-bash",
  "ps aux / ps -eo output to per-binary & user RSS MiB rollup": "sec-ps-top-rss-rollup",
  "Cloud/local sync verify spec to dry-run rclone check/sync argv": "sec-rclone-bisync-check-argv",
  "Background worker command list to idempotent tmux launcher": "sec-screen-tmux-session-plan",
  "GNU-specific shell script to macOS BSD & Linux portable patch": "sec-sed-bsd-gnu-portability"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
