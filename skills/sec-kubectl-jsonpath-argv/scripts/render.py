#!/usr/bin/env python3
"""Deterministic renderer for sec-kubectl-jsonpath-argv."""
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

    def fn_render_kct_jpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["qrys_n"], 1, 5000)
        a1 = u.int_in(d["ro_ok"], 0, 5000)
        a2 = u.int_in(d["ns_ok"], 0, 5000)
        a3 = u.int_in(d["jp_ok"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0 or a2 > a0 or a3 > a0:
            return u.inv(tid, "bad_input")
        gp = (a0 - a1) + (a0 - a2) + (a0 - a3)
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "kct_gap": gp,
            "ro_bps": bp,
            "kct_ok": gp == 0,
        }

    def fn_render_kct_top(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["top_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in s.split("|")]
        if not (1 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        seen = set()
        sum_cu = sum_cl = sum_mu = sum_ml = 0
        hot = []
        for row in rows:
            if row.count("@") != 1:
                return u.inv(tid, "bad_input")
            pod, rest = row.split("@", 1)
            if not (1 <= len(pod) <= 32) or pod in seen or any(not (c.isalnum() or c in "_-") for c in pod):
                return u.inv(tid, "bad_input")
            kv = {}
            for part in rest.split(","):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"cpu", "mem"}:
                return u.inv(tid, "bad_input")
            if kv["cpu"].count("/") != 1 or kv["mem"].count("/") != 1:
                return u.inv(tid, "bad_input")
            cu_s, cl_s = kv["cpu"].split("/", 1)
            mu_s, ml_s = kv["mem"].split("/", 1)
            if not (cu_s.endswith("m") and cl_s.endswith("m") and mu_s.endswith("Mi") and ml_s.endswith("Mi")):
                return u.inv(tid, "bad_input")
            cu = u.csv_int(cu_s[:-1], 0, 1000000)
            cl = u.csv_int(cl_s[:-1], 1, 1000000)
            mu = u.csv_int(mu_s[:-2], 0, 1048576)
            ml = u.csv_int(ml_s[:-2], 1, 1048576)
            if None in (cu, cl, mu, ml):
                return u.inv(tid, "bad_input")
            seen.add(pod)
            sum_cu += cu
            sum_cl += cl
            sum_mu += mu
            sum_ml += ml
            if u.div_he(cu * 10000, cl) >= 8000 or u.div_he(mu * 10000, ml) >= 8000:
                hot.append(pod)
        hot.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "pod_count": len(rows),
            "cpu_util_bps": u.div_he(sum_cu * 10000, sum_cl),
            "mem_util_bps": u.div_he(sum_mu * 10000, sum_ml),
            "hot_pods": hot,
            "cap_ok": sum_cu <= sum_cl and sum_mu <= sum_ml and len(hot) == 0,
        }

    def fn_render_log_zgr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["segs_n"], 1, 50000)
        a1 = u.int_in(d["ord_n"], 0, 50000)
        a2 = u.int_in(d["gap_n"], 0, 50000)
        a3 = u.int_in(d["cor_n"], 0, 50000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "unord_n": rm,
            "ord_bps": bp,
            "pipe_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    def fn_render_lvm_zfs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["used_gb"], 1, 1000000)
        a1 = u.int_in(d["snap_gb"], 0, 500000)
        a2 = u.int_in(d["pool_gb"], 1, 1000000)
        a3 = u.int_in(d["vols_n"], 1, 5000)
        if None in (a0, a1, a2, a3):
            return u.inv(tid, "bad_input")
        sm = a0 + a1
        ub = u.div_he(sm * 10000, a2)
        ov = max(0, sm - a2)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_gb": sm,
            "pool_bps": ub,
            "over_gb": ov,
            "pool_ok": ov == 0,
        }

    def fn_render_mkf_dep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["makefile_src"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        rules = [r.strip() for r in s.split(";") if r.strip()]
        if not (1 <= len(rules) <= 30):
            return u.inv(tid, "bad_input")
        has_del = False
        graph = {}
        bad_tabs = []
        for rl in rules:
            if ":" not in rl:
                return u.inv(tid, "bad_input")
            tgt, rhs = rl.split(":", 1)
            tgt = tgt.strip()
            if not (1 <= len(tgt) <= 32) or any(not (c.isalnum() or c in "_-./") for c in tgt):
                return u.inv(tid, "bad_input")
            if tgt == ".DELETE_ON_ERROR":
                has_del = True
                continue
            if tgt in graph:
                return u.inv(tid, "bad_input")
            if "|" in rhs:
                dep_s, rec_s = rhs.split("|", 1)
                rec_s = rec_s.strip()
                if rec_s.startswith("TAB "):
                    pass
                elif rec_s.startswith("SPC "):
                    bad_tabs.append(tgt)
                else:
                    return u.inv(tid, "bad_input")
            else:
                dep_s = rhs
            deps = [x for x in dep_s.strip().split() if x]
            for dp in deps:
                if any(not (c.isalnum() or c in "_-./") for c in dp):
                    return u.inv(tid, "bad_input")
            graph[tgt] = deps
        if not graph:
            return u.inv(tid, "bad_input")
        cyc = []
        for start in sorted(graph):
            vis = set()
            q = [nb for nb in graph[start] if nb in graph]
            while q:
                cur = q.pop()
                if cur == start:
                    cyc.append(start)
                    break
                if cur not in vis:
                    vis.add(cur)
                    for nxt in graph[cur]:
                        if nxt in graph and nxt not in vis:
                            q.append(nxt)
        bad_tabs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "target_count": len(graph),
            "has_delete_on_error": has_del,
            "bad_tab_targets": bad_tabs,
            "cycle_targets": cyc,
            "make_ok": has_del and len(bad_tabs) == 0 and len(cyc) == 0,
        }

    RENDER_FNS = {
        "sec-kubectl-jsonpath-argv": fn_render_kct_jpt,
        "sec-kubectl-top-ratio-parse": fn_render_kct_top,
        "sec-log-grep-zgrep-pipeline": fn_render_log_zgr,
        "sec-lvm-zfs-cli-dryrun": fn_render_lvm_zfs,
        "sec-makefile-dep-graph-lint": fn_render_mkf_dep,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "msn_opt": "sec-meson-build-options-lint",
        "mtr_hop": "sec-mtr-traceroute-parse",
        "nmp_dsc": "sec-nmap-safe-discovery-argv",
        "nsh_tbl": "sec-nushell-table-pipeline",
        "ssl_scl": "sec-openssl-sclient-verify",
    }

    def fn_render_msn_opt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["opts_n"], 1, 5000)
        a1 = u.int_in(d["type_ok"], 0, 5000)
        a2 = u.int_in(d["hash_ok"], 0, 5000)
        a3 = u.int_in(d["wrap_ok"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0 or a2 > a0 or a3 > a0:
            return u.inv(tid, "bad_input")
        gp = (a0 - a1) + (a0 - a2) + (a0 - a3)
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "opt_gap": gp,
            "type_bps": bp,
            "meson_ok": gp == 0,
        }

    def fn_render_mtr_hop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["hops_n"], 1, 255)
        a1 = u.int_in(d["ok_hops"], 0, 255)
        a2 = u.int_in(d["loss_n"], 0, 255)
        a3 = u.int_in(d["spk_n"], 0, 255)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_hops": rm,
            "hop_bps": bp,
            "path_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    def fn_render_nmp_dsc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["hosts_n"], 1, 65536)
        a1 = u.int_in(d["ports_n"], 1, 65535)
        a2 = u.int_in(d["cap_prb"], 1, 1000000)
        a3 = u.int_in(d["rate_ps"], 1, 10000)
        if None in (a0, a1, a2, a3):
            return u.inv(tid, "bad_input")
        sm = a0 + a1
        ub = u.div_he(sm * 10000, a2)
        ov = max(0, sm - a2)
        return {
            "task_id": tid,
            "status": "valid",
            "sum_hp": sm,
            "use_bps": ub,
            "over_hp": ov,
            "scan_ok": ov == 0,
        }

    def fn_render_nsh_tbl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["cols_n"], 1, 2000)
        a1 = u.int_in(d["typ_ok"], 0, 2000)
        a2 = u.int_in(d["flt_ok"], 0, 2000)
        a3 = u.int_in(d["srt_ok"], 0, 2000)
        if None in (a0, a1, a2, a3) or a1 > a0 or a2 > a0 or a3 > a0:
            return u.inv(tid, "bad_input")
        gp = (a0 - a1) + (a0 - a2) + (a0 - a3)
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "tbl_gap": gp,
            "typ_bps": bp,
            "nu_ok": gp == 0,
        }

    def fn_render_ssl_scl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["nbf_d"], 1000, 100000)
        a1 = u.int_in(d["naf_d"], 1000, 100000)
        a2 = u.int_in(d["now_d"], 1000, 100000)
        a3 = u.int_in(d["warn_d"], 0, 365)
        if None in (a0, a1, a2, a3) or a1 < a0:
            return u.inv(tid, "bad_input")
        sp = a1 - a0
        rm = max(0, a1 + a3 - a2)
        ex = a2 > a1 + a3
        return {
            "task_id": tid,
            "status": "valid",
            "life_d": sp,
            "rem_d": rm,
            "expired": ex,
            "tls_ok": (not ex) and (a0 <= a2 + a3),
        }

    RENDER_FNS = {
        "sec-meson-build-options-lint": fn_render_msn_opt,
        "sec-mtr-traceroute-parse": fn_render_mtr_hop,
        "sec-nmap-safe-discovery-argv": fn_render_nmp_dsc,
        "sec-nushell-table-pipeline": fn_render_nsh_tbl,
        "sec-openssl-sclient-verify": fn_render_ssl_scl,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "pnd_cnv": "sec-pandoc-cli-convert-argv",
        "xrg_par": "sec-parallel-xargs-safe-argv",
        "prl_rgx": "sec-perl-oneliner-regex",
        "pgd_rst": "sec-pg-dump-restore-argv",
        "sh_bsh": "sec-posix-sh-checkbashisms",
    }

    def fn_render_pnd_cnv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["docs_n"], 1, 5000)
        a1 = u.int_in(d["meta_ok"], 0, 5000)
        a2 = u.int_in(d["fmt_ok"], 0, 5000)
        a3 = u.int_in(d["safe_ok"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0 or a2 > a0 or a3 > a0:
            return u.inv(tid, "bad_input")
        gp = (a0 - a1) + (a0 - a2) + (a0 - a3)
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_gap": gp,
            "meta_bps": bp,
            "pnd_ok": gp == 0,
        }

    def fn_render_xrg_par(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["jobs_n"], 1, 512)
        a1 = u.int_in(d["slot_mb"], 1, 65536)
        a2 = u.int_in(d["base_mb"], 0, 65536)
        a3 = u.int_in(d["ram_mb"], 64, 1048576)
        if None in (a0, a1, a2, a3):
            return u.inv(tid, "bad_input")
        tt = a0 * a1 + a2
        mg = a3 - tt
        return {
            "task_id": tid,
            "status": "valid",
            "need_mb": tt,
            "free_mb": mg,
            "mem_ok": mg >= 0,
        }

    def fn_render_prl_rgx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["blks_n"], 1, 10000)
        a1 = u.int_in(d["hit_n"], 0, 10000)
        a2 = u.int_in(d["esc_bad"], 0, 5000)
        a3 = u.int_in(d["ovf_n"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_n": rm,
            "hit_bps": bp,
            "prl_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    def fn_render_pgd_rst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["tbls_n"], 1, 5000)
        a1 = u.int_in(d["sch_ok"], 0, 5000)
        a2 = u.int_in(d["own_ok"], 0, 5000)
        a3 = u.int_in(d["tx_ok"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0 or a2 > a0 or a3 > a0:
            return u.inv(tid, "bad_input")
        gp = (a0 - a1) + (a0 - a2) + (a0 - a3)
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "pg_gap": gp,
            "sch_bps": bp,
            "pg_ok": gp == 0,
        }

    def fn_render_sh_bsh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["lines_n"], 1, 50000)
        a1 = u.int_in(d["posix_n"], 0, 50000)
        a2 = u.int_in(d["bsh_n"], 0, 10000)
        a3 = u.int_in(d["arr_n"], 0, 10000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "nonp_n": rm,
            "posix_bps": bp,
            "sh_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    RENDER_FNS = {
        "sec-pandoc-cli-convert-argv": fn_render_pnd_cnv,
        "sec-parallel-xargs-safe-argv": fn_render_xrg_par,
        "sec-perl-oneliner-regex": fn_render_prl_rgx,
        "sec-pg-dump-restore-argv": fn_render_pgd_rst,
        "sec-posix-sh-checkbashisms": fn_render_sh_bsh,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "pch_bsh": "sec-pre-commit-hook-bash",
        "ps_rss": "sec-ps-top-rss-rollup",
        "rcl_bsy": "sec-rclone-bisync-check-argv",
        "tmx_pln": "sec-screen-tmux-session-plan",
        "sed_prt": "sec-sed-bsd-gnu-portability",
    }

    def fn_render_pch_bsh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["stgd_n"], 1, 5000)
        a1 = u.int_in(d["null_ok"], 0, 5000)
        a2 = u.int_in(d["lint_ok"], 0, 5000)
        a3 = u.int_in(d["exit_ok"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0 or a2 > a0 or a3 > a0:
            return u.inv(tid, "bad_input")
        gp = (a0 - a1) + (a0 - a2) + (a0 - a3)
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "hook_gap": gp,
            "null_bps": bp,
            "hook_ok": gp == 0,
        }

    def fn_render_ps_rss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["app_mb"], 1, 1048576)
        a1 = u.int_in(d["buf_mb"], 0, 524288)
        a2 = u.int_in(d["lim_mb"], 1, 1048576)
        a3 = u.int_in(d["procs_n"], 1, 50000)
        if None in (a0, a1, a2, a3):
            return u.inv(tid, "bad_input")
        sm = a0 + a1
        ub = u.div_he(sm * 10000, a2)
        ov = max(0, sm - a2)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_mb": sm,
            "rss_bps": ub,
            "over_mb": ov,
            "rss_ok": ov == 0,
        }

    def fn_render_rcl_bsy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["objs_n"], 1, 500000)
        a1 = u.int_in(d["eq_n"], 0, 500000)
        a2 = u.int_in(d["drift_n"], 0, 500000)
        a3 = u.int_in(d["del_n"], 0, 500000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "diff_n": rm,
            "eq_bps": bp,
            "sync_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    def fn_render_tmx_pln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["panes_n"], 1, 500)
        a1 = u.int_in(d["cmd_ok"], 0, 500)
        a2 = u.int_in(d["dir_ok"], 0, 500)
        a3 = u.int_in(d["log_ok"], 0, 500)
        if None in (a0, a1, a2, a3) or a1 > a0 or a2 > a0 or a3 > a0:
            return u.inv(tid, "bad_input")
        gp = (a0 - a1) + (a0 - a2) + (a0 - a3)
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "pln_gap": gp,
            "cmd_bps": bp,
            "tmux_ok": gp == 0,
        }

    def fn_render_sed_prt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["sh_src"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000) or s.count("'") % 2 != 0:
            return u.inv(tid, "bad_input")
        cmds = [c.strip() for c in s.split(";") if c.strip()]
        if not (1 <= len(cmds) <= 20):
            return u.inv(tid, "bad_input")
        hits = 0
        tags = set()
        patched = []
        for cmd in cmds:
            cur = cmd
            if cur.startswith("sed "):
                if " -i " in cur:
                    cur = cur.replace(" -i ", " -i.bak ")
                    hits += 1
                    tags.add("sed_inplace")
                if " -r " in cur:
                    cur = cur.replace(" -r ", " -E ")
                    hits += 1
                    tags.add("sed_r_flag")
            elif cur.startswith("grep ") and " -P " in cur:
                cur = cur.replace(" -P ", " -E ")
                hits += 1
                tags.add("grep_pcre")
            elif cur.startswith("date ") and " -d " in cur:
                hits += 1
                tags.add("date_gnu_d")
            elif cur.startswith("readlink ") and " -f " in cur:
                hits += 1
                tags.add("readlink_f")
            patched.append(cur)
        return {
            "task_id": tid,
            "status": "valid",
            "cmd_count": len(cmds),
            "gnu_hits": hits,
            "findings": sorted(tags),
            "portable_src": "; ".join(patched),
            "sed_ok": hits == 0,
        }

    RENDER_FNS = {
        "sec-pre-commit-hook-bash": fn_render_pch_bsh,
        "sec-ps-top-rss-rollup": fn_render_ps_rss,
        "sec-rclone-bisync-check-argv": fn_render_rcl_bsy,
        "sec-screen-tmux-session-plan": fn_render_tmx_pln,
        "sec-sed-bsd-gnu-portability": fn_render_sed_prt,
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
