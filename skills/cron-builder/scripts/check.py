#!/usr/bin/env python3
"""Clean-room independent verifier for cron-builder."""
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
import argparse
from pathlib import Path

KEY_TO_TASK = {
  "cron-builder": "cron-builder",
  "dns-record-table": "dns-record-table",
  "dockerfile-audit": "dockerfile-audit",
  "env-example-sync": "env-example-sync",
  "github-actions-matrix": "github-actions-matrix",
  "github-workflow-concurrency": "github-workflow-concurrency",
  "grafana-panel-json-lint": "grafana-panel-json-lint",
  "k8s-manifest-harden": "k8s-manifest-harden",
  "k8s-pdb-affinity-audit": "k8s-pdb-affinity-audit",
  "launchd-plist-gen": "launchd-plist-gen",
  "logrotate-conf-gen": "logrotate-conf-gen",
  "nginx-location-precedence": "nginx-location-precedence",
  "otel-span-attr-lint": "otel-span-attr-lint",
  "promql-alert-rule": "promql-alert-rule",
  "sec-acme-certbot-renew": "sec-acme-certbot-renew",
  "sec-alertmanager-route-lint": "sec-alertmanager-route-lint",
  "sec-ansible-vault-audit": "sec-ansible-vault-audit",
  "sec-apptainer-def-lint": "sec-apptainer-def-lint",
  "sec-circleci-orb-pin-audit": "sec-circleci-orb-pin-audit",
  "sec-cloudflared-tunnel-yml": "sec-cloudflared-tunnel-yml"
}
REQ_FIELDS = {
  "cron-builder": [
    "min_step",
    "hr_cnt",
    "dow_cnt",
    "max_runs"
  ],
  "dns-record-table": [
    "a_cnt",
    "cname_n",
    "txt_n",
    "min_ttl"
  ],
  "dockerfile-audit": [
    "df_raw"
  ],
  "env-example-sync": [
    "code_v",
    "ex_v",
    "leak_n",
    "extra_v"
  ],
  "github-actions-matrix": [
    "spec_raw"
  ],
  "github-workflow-concurrency": [
    "jobs_n",
    "tout_ok",
    "conc_ok",
    "max_min"
  ],
  "grafana-panel-json-lint": [
    "pnls_n",
    "no_unit",
    "bad_ds",
    "no_titl"
  ],
  "k8s-manifest-harden": [
    "dep_raw"
  ],
  "k8s-pdb-affinity-audit": [
    "deps_n",
    "pdb_ok",
    "anti_ok",
    "min_rep"
  ],
  "launchd-plist-gen": [
    "job_raw"
  ],
  "logrotate-conf-gen": [
    "rot_cnt",
    "max_mb",
    "comp_pct",
    "disk_mb"
  ],
  "nginx-location-precedence": [
    "locs_raw",
    "test_path"
  ],
  "otel-span-attr-lint": [
    "attrs_n",
    "sem_ok",
    "pii_n",
    "card_hi"
  ],
  "promql-alert-rule": [
    "slo_raw"
  ],
  "sec-acme-certbot-renew": [
    "conf_raw"
  ],
  "sec-alertmanager-route-lint": [
    "am_raw"
  ],
  "sec-ansible-vault-audit": [
    "vars_raw"
  ],
  "sec-apptainer-def-lint": [
    "secs_n",
    "req_ok",
    "unpin_n",
    "warn_n"
  ],
  "sec-circleci-orb-pin-audit": [
    "cci_raw"
  ],
  "sec-cloudflared-tunnel-yml": [
    "tun_raw"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cron-builder": [
    "dow_cnt",
    "hr_cnt",
    "max_runs",
    "min_step"
  ],
  "dns-record-table": [
    "a_cnt",
    "cname_n",
    "min_ttl",
    "txt_n"
  ],
  "dockerfile-audit": [
    "df_raw"
  ],
  "env-example-sync": [
    "code_v",
    "ex_v",
    "extra_v",
    "leak_n"
  ],
  "github-actions-matrix": [
    "spec_raw"
  ],
  "github-workflow-concurrency": [
    "conc_ok",
    "jobs_n",
    "max_min",
    "tout_ok"
  ],
  "grafana-panel-json-lint": [
    "bad_ds",
    "no_titl",
    "no_unit",
    "pnls_n"
  ],
  "k8s-manifest-harden": [
    "dep_raw"
  ],
  "k8s-pdb-affinity-audit": [
    "anti_ok",
    "deps_n",
    "min_rep",
    "pdb_ok"
  ],
  "launchd-plist-gen": [
    "job_raw"
  ],
  "logrotate-conf-gen": [
    "comp_pct",
    "disk_mb",
    "max_mb",
    "rot_cnt"
  ],
  "nginx-location-precedence": [
    "locs_raw",
    "test_path"
  ],
  "otel-span-attr-lint": [
    "attrs_n",
    "card_hi",
    "pii_n",
    "sem_ok"
  ],
  "promql-alert-rule": [
    "slo_raw"
  ],
  "sec-acme-certbot-renew": [
    "conf_raw"
  ],
  "sec-alertmanager-route-lint": [
    "am_raw"
  ],
  "sec-ansible-vault-audit": [
    "vars_raw"
  ],
  "sec-apptainer-def-lint": [
    "req_ok",
    "secs_n",
    "unpin_n",
    "warn_n"
  ],
  "sec-circleci-orb-pin-audit": [
    "cci_raw"
  ],
  "sec-cloudflared-tunnel-yml": [
    "tun_raw"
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
        "crn_bld": "cron-builder",
        "dns_tbl": "dns-record-table",
        "dkf_aud": "dockerfile-audit",
        "env_syn": "env-example-sync",
        "gha_mat": "github-actions-matrix",
    }

    def fn_check_crn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["min_step"], 1, 60)
        h = u.int_in(d["hr_cnt"], 1, 24)
        d0 = u.int_in(d["dow_cnt"], 1, 7)
        r = u.int_in(d["max_runs"], 1, 50000)
        if any(v is None for v in (m, h, d0, r)) or 60 % m != 0:
            return u.inv(tid, "bad_input")
        mph = 60 // m
        tot = d0 * h * mph
        res = {"task_id": tid, "status": "valid"}
        res["runs_hr"] = mph
        res["runs_wk"] = tot
        res["rate_ok"] = not (tot > r)
        return res

    def fn_check_dtb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["a_cnt"], 0, 5000)
        c = u.int_in(d["cname_n"], 0, 5000)
        t = u.int_in(d["txt_n"], 0, 5000)
        m = u.int_in(d["min_ttl"], 1, 86400)
        if any(v is None for v in (a, c, t, m)) or a + c + t == 0:
            return u.inv(tid, "bad_input")
        cnt = t + c + a
        out = {"task_id": tid, "status": "valid"}
        out["tot_rec"] = cnt
        out["ttl_ok"] = not (m < 60)
        out["tbl_ok"] = (cnt <= 1000) and (m >= 60)
        return out

    def fn_check_dfa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["df_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        ns = 0
        ni = 0
        usr = ""
        hc = False
        issues = set()
        known_ops = {
            "FROM", "RUN", "CMD", "LABEL", "MAINTAINER", "EXPOSE", "ENV",
            "ADD", "COPY", "ENTRYPOINT", "VOLUME", "USER", "WORKDIR", "ARG",
            "ONBUILD", "STOPSIGNAL", "HEALTHCHECK", "SHELL",
        }
        stmts = []
        for chunk in txt.split("|"):
            s = chunk.strip()
            if not s:
                continue
            tok0 = s.split(None, 1)[0].upper()
            if stmts and stmts[-1].split(None, 1)[0].upper() == "RUN" and s[0] != "#" and tok0 not in known_ops:
                stmts[-1] = stmts[-1] + " | " + s
            else:
                stmts.append(s)
        for s in stmts:
            if s[0] == "#":
                continue
            p = s.split(None, 1)
            if len(p) != 2 or not p[1].strip():
                return u.inv(tid, "bad_input")
            kw, rest = p[0].upper(), p[1].strip()
            ni += 1
            if kw == "FROM":
                ns += 1
                usr = ""
                hc = False
                im = rest.split()[0]
                im_last = im.rsplit("/", 1)[-1]
                if im_last.endswith(":latest") or (":" not in im_last and "@sha256:" not in im):
                    issues.add("unpinned_base")
            elif kw == "USER":
                usr = rest.split()[0].split(":", 1)[0].lower()
            elif kw == "HEALTHCHECK":
                hc = True
            elif kw == "ADD":
                lo = rest.lower()
                if lo.startswith("http://") or lo.startswith("https://"):
                    issues.add("remote_add_cmd")
            elif kw == "RUN":
                lo = rest.lower()
                sh_toks = ("| sh", "| bash", "| zsh", "| dash", "| ash", "|sh", "|bash", "|zsh", "|dash", "|ash")
                if ("curl " in lo or "wget " in lo) and any(x in lo for x in sh_toks):
                    issues.add("pipe_to_shell")
        if ns == 0:
            return u.inv(tid, "bad_input")
        if usr in ("", "root", "0"):
            issues.add("runs_as_root")
        if not hc:
            issues.add("missing_healthcheck")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "stage_count": ns,
            "instr_count": ni,
            "findings": out_f,
            "dkf_ok": not out_f,
        }

    def fn_check_evs(tid, d, u):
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
        c = u.int_in(d["code_v"], 1, 2000)
        e = u.int_in(d["ex_v"], 0, 2000)
        l = u.int_in(d["leak_n"], 0, 500)
        x = u.int_in(d["extra_v"], 0, 2000)
        if any(v is None for v in (c, e, l, x)) or e > c:
            return u.inv(tid, "bad_input")
        gap = c - e
        rate = rhe(10000 * e, c)
        out = {"task_id": tid, "status": "valid"}
        out["miss_var"] = gap
        out["cov_bps"] = rate
        out["sync_ok"] = (e == c) and (l == 0) and (x == 0)
        return out

    def fn_check_ghm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["spec_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for tok in txt.split(";"):
            eq = tok.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
            if not kk or not vv or kk in mp:
                return u.inv(tid, "bad_input")
            mp[kk] = vv
        if not {"os", "ver", "cmd", "max_jobs"}.issubset(mp) or not set(mp).issubset({"os", "ver", "cmd", "max_jobs", "excl"}):
            return u.inv(tid, "bad_input")
        if not u.digits(mp["max_jobs"]):
            return u.inv(tid, "bad_input")
        lim = int(mp["max_jobs"])
        if lim == 0 or lim > 500:
            return u.inv(tid, "bad_input")
        ol = [x.strip() for x in mp["os"].split(",") if x.strip()]
        vl = [x.strip() for x in mp["ver"].split(",") if x.strip()]
        if not ol or not vl:
            return u.inv(tid, "bad_input")
        ex = set()
        if "excl" in mp and mp["excl"] != "none":
            for item in mp["excl"].split(","):
                sl = item.find("/")
                if sl < 0:
                    return u.inv(tid, "bad_input")
                lhs_e, rhs_e = item[:sl].strip(), item[sl + 1:].strip()
                if not lhs_e or not rhs_e:
                    return u.inv(tid, "bad_input")
                ex.add((lhs_e, rhs_e))
        njob = sum(1 for o in ol for v in vl if (o, v) not in ex)
        if njob == 0:
            return u.inv(tid, "bad_input")
        lines = [
            "strategy:",
            "  matrix:",
            "    os: [" + ", ".join(ol) + "]",
            "    version: [" + ", ".join(vl) + "]",
            "steps: run=" + mp["cmd"],
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "os_count": len(ol),
            "ver_count": len(vl),
            "excl_count": len(ex),
            "job_count": njob,
            "yaml_lines": lines,
            "mat_ok": njob <= lim,
        }

    CHECK_FNS = {
        "cron-builder": fn_check_crn,
        "dns-record-table": fn_check_dtb,
        "dockerfile-audit": fn_check_dfa,
        "env-example-sync": fn_check_evs,
        "github-actions-matrix": fn_check_ghm,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "gha_con": "github-workflow-concurrency",
        "grf_pnl": "grafana-panel-json-lint",
        "k8s_hrd": "k8s-manifest-harden",
        "k8s_pdb": "k8s-pdb-affinity-audit",
        "lch_pls": "launchd-plist-gen",
    }

    def fn_check_ghc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        j = u.int_in(d["jobs_n"], 1, 500)
        t = u.int_in(d["tout_ok"], 0, 500)
        c = u.int_in(d["conc_ok"], 0, 500)
        m = u.int_in(d["max_min"], 1, 360)
        if any(v is None for v in (j, t, c, m)) or t > j or c > j:
            return u.inv(tid, "bad_input")
        gt = j - t
        gc = j - c
        res = {"task_id": tid, "status": "valid"}
        res["miss_to"] = gt
        res["miss_con"] = gc
        res["wf_ok"] = (t == j) and (c == j) and (m <= 60)
        return res

    def fn_check_grf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pnls_n"], 1, 500)
        u0 = u.int_in(d["no_unit"], 0, 500)
        b = u.int_in(d["bad_ds"], 0, 500)
        t = u.int_in(d["no_titl"], 0, 500)
        if any(v is None for v in (p, u0, b, t)) or u0 > p or b > p or t > p:
            return u.inv(tid, "bad_input")
        tot = t + b + u0
        out = {"task_id": tid, "status": "valid"}
        out["lint_err"] = tot
        out["ds_ok"] = not (b > 0)
        out["dash_ok"] = tot == 0
        return out

    def fn_check_k8h(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["dep_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        nc = 0
        nh = 0
        issues = set()
        pkey = set()
        for blk in txt.split("|"):
            s = blk.strip()
            if not s:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in s.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if not {"ctr", "nonroot", "rofs", "priv", "drop"}.issubset(mp) or not set(mp).issubset({"ctr", "nonroot", "rofs", "priv", "drop", "limits"}):
                return u.inv(tid, "bad_input")
            if any(mp[f] not in ("true", "false") for f in ("nonroot", "rofs", "priv")):
                return u.inv(tid, "bad_input")
            nc += 1
            bad = False
            if mp["nonroot"] != "true":
                issues.add("root_container")
                pkey.add("runAsNonRoot")
                bad = True
            if mp["rofs"] != "true":
                issues.add("writable_rootfs")
                pkey.add("readOnlyRootFilesystem")
                bad = True
            if mp["priv"] == "true":
                issues.add("privileged_container")
                pkey.add("privileged")
                bad = True
            if mp["drop"].upper() != "ALL":
                issues.add("caps_not_dropped")
                pkey.add("capabilities.drop")
                bad = True
            if mp.get("limits", "none") == "none":
                issues.add("missing_limits")
                pkey.add("resources.limits")
                bad = True
            if not bad:
                nh += 1
        if nc == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "ctr_count": nc,
            "hardened_count": nh,
            "findings": out_f,
            "patch_keys": sorted(pkey),
            "pod_safe": not out_f,
        }

    def fn_check_pdb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        d0 = u.int_in(d["deps_n"], 1, 500)
        p = u.int_in(d["pdb_ok"], 0, 500)
        a = u.int_in(d["anti_ok"], 0, 500)
        m = u.int_in(d["min_rep"], 1, 100)
        if any(v is None for v in (d0, p, a, m)) or p > d0 or a > d0:
            return u.inv(tid, "bad_input")
        gp = d0 - p
        ga = d0 - a
        out = {"task_id": tid, "status": "valid"}
        out["miss_pdb"] = gp
        out["miss_ant"] = ga
        out["ha_ok"] = (p == d0) and (a == d0) and (m >= 2)
        return out

    def fn_check_lch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["job_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for tok in txt.split(";"):
            eq = tok.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
            if not kk or not vv or kk in mp:
                return u.inv(tid, "bad_input")
            mp[kk] = vv
        if set(mp) != {"label", "prog", "interval", "throttle", "keepalive"}:
            return u.inv(tid, "bad_input")
        lb = mp["label"]
        if "." not in lb or any(not (ch.isalnum() or ch in ".-") for ch in lb):
            return u.inv(tid, "bad_input")
        argv = [x.strip() for x in mp["prog"].split(",") if x.strip()]
        if not argv or not argv[0].startswith("/") or mp["keepalive"] not in ("true", "false"):
            return u.inv(tid, "bad_input")
        if not u.digits(mp["interval"]) or not u.digits(mp["throttle"]):
            return u.inv(tid, "bad_input")
        iv, th = int(mp["interval"]), int(mp["throttle"])
        if iv < 10 or iv > 86400 or th < 1 or th > 3600:
            return u.inv(tid, "bad_input")
        q, rem = divmod(86400, iv)
        if 2 * rem > iv or (2 * rem == iv and (q & 1)):
            q += 1
        def _esc_xml(val):
            out = []
            xmap = {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;"}
            for ch in val:
                out.append(xmap.get(ch, ch))
            return "".join(out)

        ax = "".join("<string>" + _esc_xml(x) + "</string>" for x in argv)
        kx = "<true/>" if mp["keepalive"] == "true" else "<false/>"
        out_xml = "<plist version='1.0'><dict><key>Label</key><string>" + _esc_xml(lb) + "</string><key>ProgramArguments</key><array>" + ax + "</array><key>StartInterval</key><integer>" + str(iv) + "</integer><key>ThrottleInterval</key><integer>" + str(th) + "</integer><key>KeepAlive</key>" + kx + "</dict></plist>"
        return {
            "task_id": tid,
            "status": "valid",
            "label": lb,
            "arg_count": len(argv),
            "runs_day": q,
            "plist_xml": out_xml,
            "plist_ok": (th >= 10) and (iv >= th),
        }

    CHECK_FNS = {
        "github-workflow-concurrency": fn_check_ghc,
        "grafana-panel-json-lint": fn_check_grf,
        "k8s-manifest-harden": fn_check_k8h,
        "k8s-pdb-affinity-audit": fn_check_pdb,
        "launchd-plist-gen": fn_check_lch,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "log_rot": "logrotate-conf-gen",
        "ngx_loc": "nginx-location-precedence",
        "otl_atr": "otel-span-attr-lint",
        "prm_alr": "promql-alert-rule",
        "acm_ren": "sec-acme-certbot-renew",
    }

    def fn_check_lgr(tid, d, u):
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
        r = u.int_in(d["rot_cnt"], 1, 365)
        m = u.int_in(d["max_mb"], 1, 50000)
        c = u.int_in(d["comp_pct"], 10, 100)
        d0 = u.int_in(d["disk_mb"], 100, 10000000)
        if any(v is None for v in (r, m, c, d0)):
            return u.inv(tid, "bad_input")
        zip_mb = rhe(c * m, 100)
        need = m + zip_mb * (r - 1)
        res = {"task_id": tid, "status": "valid"}
        res["arch_mb"] = zip_mb
        res["max_disk"] = need
        res["fits_dsk"] = not (need > d0)
        return res

    def fn_check_ngx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["locs_raw"], 220)
        pth = u.str_id(d["test_path"], 120)
        if txt is None or pth is None or not pth.startswith("/"):
            return u.inv(tid, "bad_input")
        blks = []
        acc = []
        nest = 0
        bk = False
        for ch in txt:
            if bk:
                acc.append(ch)
                bk = False
                continue
            if ch == "\\":
                acc.append(ch)
                bk = True
                continue
            if ch in "([":
                nest += 1
                acc.append(ch)
            elif ch in ")]":
                if nest > 0:
                    nest -= 1
                acc.append(ch)
            elif ch == "|" and nest == 0 and "->" in "".join(acc):
                blks.append("".join(acc))
                acc = []
            else:
                acc.append(ch)
        if acc:
            blks.append("".join(acc))
        def _build_rpn_nfa(pattern, fold):
            L = len(pattern)
            esc_m = {"t": "\t", "n": "\n", "r": "\r"}

            def _scan_esc(idx):
                if idx >= L or "1" <= pattern[idx] <= "9":
                    raise ValueError()
                c = pattern[idx]
                return (("SH", c) if c in "dDwWsS" else ("LIT", esc_m.get(c, c))), idx + 1

            def _scan_br(idx):
                if idx >= L or pattern[idx] != "{":
                    return None, idx
                j = idx + 1
                b1 = j
                while j < L and pattern[j].isdigit():
                    j += 1
                if j == b1 or j >= L:
                    return None, idx
                lo = int(pattern[b1:j])
                if pattern[j] == "}":
                    if lo > 20:
                        raise ValueError()
                    return ("REP", (lo, lo)), j + 1
                if pattern[j] != ",":
                    return None, idx
                j += 1
                b2 = j
                while j < L and pattern[j].isdigit():
                    j += 1
                if j >= L or pattern[j] != "}":
                    return None, idx
                hi = int(pattern[b2:j]) if j > b2 else None
                if lo > 20 or (hi is not None and (hi > 20 or hi < lo)):
                    raise ValueError()
                return ("REP", (lo, hi)), j + 1

            def _scan_brk(idx):
                idx += 1
                inv = idx < L and pattern[idx] == "^"
                if inv:
                    idx += 1
                cs, sp, sh, st = set(), [], set(), True
                while idx < L:
                    c = pattern[idx]
                    if c == "]" and not st:
                        return ("CLS", (inv, frozenset(cs), tuple(sp), frozenset(sh))), idx + 1
                    st = False
                    tk, idx = _scan_esc(idx + 1) if c == "\\" else (("LIT", c), idx + 1)
                    if idx + 1 < L and pattern[idx] == "-" and pattern[idx + 1] != "]":
                        if tk[0] != "LIT":
                            raise ValueError()
                        idx += 1
                        ht, idx = _scan_esc(idx + 1) if pattern[idx] == "\\" else (("LIT", pattern[idx]), idx + 1)
                        if ht[0] != "LIT" or ord(tk[1]) > ord(ht[1]):
                            raise ValueError()
                        sp.append((tk[1], ht[1]))
                    elif tk[0] == "SH":
                        sh.add(tk[1])
                    else:
                        cs.add(tk[1].lower() if fold else tk[1])
                raise ValueError()

            raw_t, i = [], 0
            while i < L:
                c = pattern[i]
                if c == "(":
                    i += 1
                    if i < L and pattern[i] == "?":
                        if pattern[i:i + 2] == "?:":
                            i += 2
                        else:
                            raise ValueError()
                    raw_t.append(("LP", None))
                elif c == ")":
                    raw_t.append(("RP", None))
                    i += 1
                elif c == "|":
                    raw_t.append(("ALT", None))
                    i += 1
                elif c in "*+?":
                    i += 1 + (1 if i + 1 < L and pattern[i + 1] == "?" else 0)
                    raw_t.append(("Q", (c, None)))
                elif c == "{":
                    bt, ni = _scan_br(i)
                    if bt is not None:
                        i = ni + (1 if ni < L and pattern[ni] == "?" else 0)
                        raw_t.append(("Q", bt))
                    else:
                        raw_t.append(("ATOM", ("LIT", "{")))
                        i += 1
                elif c == "[":
                    ct, i = _scan_brk(i)
                    raw_t.append(("ATOM", ct))
                elif c in ".^$":
                    raw_t.append(("ATOM", ({"." : "ANY", "^": "BOL", "$": "EOL"}[c], None)))
                    i += 1
                elif c == "\\":
                    et, i = _scan_esc(i + 1)
                    raw_t.append(("ATOM", ("LIT", et[1].lower()) if (et[0] == "LIT" and fold) else et))
                else:
                    raw_t.append(("ATOM", ("LIT", c.lower() if fold else c)))
                    i += 1

            norm = []
            if not raw_t:
                norm.append(("ATOM", ("E", None)))
            else:
                for ix, tk in enumerate(raw_t):
                    kt = tk[0]
                    if (ix == 0 and kt == "ALT") or (ix > 0 and raw_t[ix - 1][0] in ("LP", "ALT") and kt in ("ALT", "RP")):
                        norm.append(("ATOM", ("E", None)))
                    if kt == "Q" and (not norm or (norm[-1][0] != "RP" and not (norm[-1][0] == "ATOM" and norm[-1][1][0] not in ("BOL", "EOL", "E")))):
                        raise ValueError()
                    norm.append(tk)
                if norm[-1][0] == "ALT":
                    norm.append(("ATOM", ("E", None)))

            cat_t = []
            for ix, tk in enumerate(norm):
                if ix > 0 and norm[ix - 1][0] in ("ATOM", "RP", "Q") and tk[0] in ("ATOM", "LP"):
                    cat_t.append(("CAT", None))
                cat_t.append(tk)

            rpn, ops, pr = [], [], {"ALT": 1, "CAT": 2}
            for tk in cat_t:
                k = tk[0]
                if k in ("ATOM", "Q"):
                    rpn.append(tk)
                elif k == "LP":
                    ops.append(tk)
                elif k == "RP":
                    while ops and ops[-1][0] != "LP":
                        rpn.append(ops.pop())
                    if not ops:
                        raise ValueError()
                    ops.pop()
                else:
                    while ops and ops[-1][0] in pr and pr[ops[-1][0]] >= pr[k]:
                        rpn.append(ops.pop())
                    ops.append(tk)
            while ops:
                tp = ops.pop()
                if tp[0] == "LP":
                    raise ValueError()
                rpn.append(tp)

            def _sh(tr, off):
                return [(u_ + off, et, vl, v_ + off) for u_, et, vl, v_ in tr]

            def _cat(fa, fb):
                na, sa, ea, ta = fa
                nb, sb, eb, tb = fb
                if na + nb > 4096:
                    raise ValueError()
                return (na + nb, sa, na + eb, ta + _sh(tb, na) + [(ea, "E", None, na + sb)])

            def _alt(fa, fb):
                na, sa, ea, ta = fa
                nb, sb, eb, tb = fb
                if 2 + na + nb > 4096:
                    raise ValueError()
                ob = 2 + na
                return (2 + na + nb, 0, 1, _sh(ta, 2) + _sh(tb, ob) + [(0, "E", None, 2 + sa), (0, "E", None, ob + sb), (2 + ea, "E", None, 1), (ob + eb, "E", None, 1)])

            def _qnt(fa, qs):
                qo, qa = qs
                if qo == "REP":
                    lo, hi = qa
                    ps = [fa for _ in range(lo)]
                    ps.extend([_qnt(fa, ("*", None))] if hi is None else [_qnt(fa, ("?", None)) for _ in range(hi - lo)])
                    if not ps:
                        return (2, 0, 1, [(0, "E", None, 1)])
                    ac = ps[0]
                    for nx in ps[1:]:
                        ac = _cat(ac, nx)
                    return ac
                na, sa, ea, ta = fa
                if 2 + na > 4096:
                    raise ValueError()
                tr = _sh(ta, 2) + [(0, "E", None, 2 + sa), (2 + ea, "E", None, 1)]
                if qo in ("*", "?"):
                    tr.append((0, "E", None, 1))
                if qo in ("*", "+"):
                    tr.append((2 + ea, "E", None, 2 + sa))
                return (2 + na, 0, 1, tr)

            fst = []
            for k, vl in rpn:
                if k == "ATOM":
                    fst.append((2, 0, 1, [(0, vl[0], vl[1], 1)]))
                elif k == "Q":
                    if not fst:
                        raise ValueError()
                    fst.append(_qnt(fst.pop(), vl))
                else:
                    if len(fst) < 2:
                        raise ValueError()
                    fb, fa = fst.pop(), fst.pop()
                    fst.append(_cat(fa, fb) if k == "CAT" else _alt(fa, fb))
            if len(fst) != 1:
                raise ValueError()
            nst, s0, e0, trs = fst[0]
            adj = [[] for _ in range(nst)]
            for u_, et, vl, v_ in trs:
                adj[u_].append((et, vl, v_))
            return (adj, s0, e0, fold)

        def _msh(code, ch):
            if code in "dD":
                return ch.isdigit() ^ (code == "D")
            if code in "wW":
                return (ch.isalnum() or ch == "_") ^ (code == "W")
            return ch.isspace() ^ (code == "S")

        def _run_rpn_nfa(mach, text):
            adj, s0, e0, fold = mach
            tl, act = len(text), set()
            for pos in range(tl + 1):
                act.add(s0)
                fr = list(act)
                while fr:
                    st = fr.pop()
                    for et, _, nx in adj[st]:
                        if (et == "E" or (et == "BOL" and pos == 0) or (et == "EOL" and pos == tl)) and nx not in act:
                            act.add(nx)
                            fr.append(nx)
                if e0 in act:
                    return True
                if pos == tl:
                    break
                ch = text[pos]
                cl, cu = (ch.lower(), ch.upper()) if fold else (ch, ch)
                na = set()
                for st in act:
                    for et, vl, nx in adj[st]:
                        if (et == "ANY" and ch != "\n") or (et == "LIT" and cl == vl) or (et == "SH" and _msh(vl, ch)):
                            na.add(nx)
                        elif et == "CLS":
                            inv, cset, spans, sset = vl
                            ok = (cl in cset) or any((lo <= ch <= hi or lo <= cl <= hi or lo <= cu <= hi) if fold else (lo <= ch <= hi) for lo, hi in spans) or any(_msh(sc, ch) for sc in sset)
                            if ok ^ inv:
                                na.add(nx)
                act = na
            return False

        rlist = []
        for blk in blks:
            s = blk.strip()
            ar = s.find("->")
            if ar <= 0:
                return u.inv(tid, "bad_input")
            lf, tg = s[:ar].strip(), s[ar + 2:].strip()
            if not lf or not tg:
                return u.inv(tid, "bad_input")
            w = lf.split()
            if len(w) == 2 and w[0] in ("=", "^~", "~", "~*"):
                mach = None
                if w[0] in ("~", "~*"):
                    try:
                        mach = _build_rpn_nfa(w[1], w[0] == "~*")
                    except ValueError:
                        return u.inv(tid, "bad_input")
                rlist.append((w[0], w[1], tg, mach))
            elif len(w) == 1 and w[0].startswith("/"):
                rlist.append(("", w[0], tg, None))
            else:
                return u.inv(tid, "bad_input")
        if not rlist:
            return u.inv(tid, "bad_input")
        kind, rule_s, target = "none", "", ""
        for m, p, t, _ in rlist:
            if m == "=" and p == pth:
                kind, rule_s, target = "exact", "= " + p, t
                break
        if kind == "none":
            pfx_hit = None
            for m, p, t, _ in rlist:
                if m in ("", "^~") and pth.startswith(p):
                    if pfx_hit is None or len(p) > len(pfx_hit[1]):
                        pfx_hit = (m, p, t)
            if pfx_hit and pfx_hit[0] == "^~":
                kind, rule_s, target = "prefer_prefix", "^~ " + pfx_hit[1], pfx_hit[2]
            else:
                for m, p, t, mach in rlist:
                    if m in ("~", "~*"):
                        hit = _run_rpn_nfa(mach, pth)
                        if hit:
                            kind, rule_s, target = "regex", m + " " + p, t
                            break
                if kind == "none" and pfx_hit:
                    kind, rule_s, target = "prefix", pfx_hit[1], pfx_hit[2]
        return {
            "task_id": tid,
            "status": "valid",
            "loc_count": len(rlist),
            "matched_kind": kind,
            "matched_rule": rule_s,
            "matched_target": target,
            "match_ok": kind != "none",
        }

    def fn_check_otl(tid, d, u):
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
        a = u.int_in(d["attrs_n"], 1, 5000)
        s = u.int_in(d["sem_ok"], 0, 5000)
        p = u.int_in(d["pii_n"], 0, 1000)
        c = u.int_in(d["card_hi"], 0, 1000)
        if any(v is None for v in (a, s, p, c)) or s > a:
            return u.inv(tid, "bad_input")
        err = a - s
        rate = rhe(10000 * s, a)
        res = {"task_id": tid, "status": "valid"}
        res["bad_sem"] = err
        res["sem_bps"] = rate
        res["otel_ok"] = (s == a) and (p == 0) and (c == 0)
        return res

    def fn_check_prq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["slo_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for tok in txt.split(";"):
            eq = tok.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
            if not kk or not vv or kk in mp:
                return u.inv(tid, "bad_input")
            mp[kk] = vv
        if set(mp) != {"alert", "metric", "slo_bps", "burn_x", "for_min", "sev"}:
            return u.inv(tid, "bad_input")
        if not all(u.digits(mp[x]) for x in ("slo_bps", "burn_x", "for_min")):
            return u.inv(tid, "bad_input")
        s_b, b_x, f_m = int(mp["slo_bps"]), int(mp["burn_x"]), int(mp["for_min"])
        if s_b < 5000 or s_b > 9999 or b_x < 1 or b_x > 100 or f_m < 1 or f_m > 1440:
            return u.inv(tid, "bad_input")
        eb = 10000 - s_b
        th = eb * b_x
        ex = mp["metric"] + " > " + str(th) + "/10000"
        lines = [
            "- alert: " + mp["alert"],
            "  expr: " + ex,
            "  for: " + str(f_m) + "m",
            "  severity: " + mp["sev"],
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "alert_name": mp["alert"],
            "budget_bps": eb,
            "thr_bps": th,
            "expr": ex,
            "yaml_lines": lines,
            "rule_ok": (f_m >= 5) and (b_x >= 2) and (mp["sev"] in ("critical", "warning", "page")),
        }

    def fn_check_acm(tid, d, u):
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
        nc = 0
        nh = 0
        lo_d = None
        issues = set()
        for blk in txt.split("|"):
            s = blk.strip()
            if not s:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in s.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if not {"cert", "auth", "days_left"}.issubset(mp) or not set(mp).issubset({"cert", "auth", "days_left", "deploy_hook"}):
                return u.inv(tid, "bad_input")
            if not u.digits(mp["days_left"]):
                return u.inv(tid, "bad_input")
            dy = int(mp["days_left"])
            if dy > 365:
                return u.inv(tid, "bad_input")
            nc += 1
            lo_d = dy if lo_d is None else min(lo_d, dy)
            if dy == 0:
                issues.add("expired_cert")
            elif dy < 15:
                issues.add("expiring_soon")
            if mp["auth"] == "standalone":
                issues.add("legacy_standalone_auth")
            dh = mp.get("deploy_hook", "none")
            if dh == "none":
                issues.add("missing_deploy_hook")
            elif not dh.startswith("/") or ".." in dh:
                issues.add("unsafe_hook_path")
            else:
                nh += 1
        if nc == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "cert_count": nc,
            "min_days_left": lo_d,
            "hook_ok_count": nh,
            "findings": out_f,
            "acme_ok": not out_f,
        }

    CHECK_FNS = {
        "logrotate-conf-gen": fn_check_lgr,
        "nginx-location-precedence": fn_check_ngx,
        "otel-span-attr-lint": fn_check_otl,
        "promql-alert-rule": fn_check_prq,
        "sec-acme-certbot-renew": fn_check_acm,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "am_rte": "sec-alertmanager-route-lint",
        "ans_vlt": "sec-ansible-vault-audit",
        "apt_def": "sec-apptainer-def-lint",
        "cci_orb": "sec-circleci-orb-pin-audit",
        "cfd_tun": "sec-cloudflared-tunnel-yml",
    }

    def fn_check_amr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["am_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = []
        for chunk in txt.split("|"):
            s = chunk.strip()
            if not s:
                continue
            if len(rows) >= 2 and rows[-1].split(";")[-1].strip().startswith("re=") and not s.startswith("rte="):
                rows[-1] = rows[-1] + "|" + s
            else:
                rows.append(s)
        if len(rows) < 2 or not rows[0].startswith("rcvs="):
            return u.inv(tid, "bad_input")
        rset = {x.strip() for x in rows[0][5:].split(",") if x.strip()}
        if not rset:
            return u.inv(tid, "bad_input")
        nr = 0
        nb = 0
        issues = set()
        for r in rows[1:]:
            mp = {}
            for tok in r.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if not {"rte", "rcv", "gw", "gi", "ri"}.issubset(mp) or not set(mp).issubset({"rte", "rcv", "gw", "gi", "ri", "re"}):
                return u.inv(tid, "bad_input")
            if not all(u.digits(mp[x]) for x in ("gw", "gi", "ri")):
                return u.inv(tid, "bad_input")
            gw, gi, ri = int(mp["gw"]), int(mp["gi"]), int(mp["ri"])
            nr += 1
            if mp["rcv"] not in rset:
                nb += 1
                issues.add("unknown_receiver")
            if gw < 10 or gw > 300 or gi < 60 or gi > 3600 or ri < 300 or ri > 86400 or ri < gi:
                issues.add("bad_timing_bounds")
            if "re" in mp:
                p = mp["re"]
                try:
                    re.compile(p)
                except re.error:
                    issues.add("bad_match_regex")
        if nr == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "receiver_count": len(rset),
            "route_count": nr,
            "bad_rcv_count": nb,
            "findings": out_f,
            "am_ok": not out_f,
        }

    def fn_check_avt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["vars_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        nv = 0
        ne = 0
        np = 0
        issues = set()
        for blk in txt.split("|"):
            s = blk.strip()
            if not s:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in s.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if set(mp) != {"file", "key", "val"}:
                return u.inv(tid, "bad_input")
            nv += 1
            klo = mp["key"].lower()
            val = mp["val"]
            sens = any(w in klo for w in ("pass", "secret", "token", "key", "pwd", "cred"))
            if val.startswith("$ANSIBLE_VAULT"):
                ne += 1
                if not val.startswith(("$ANSIBLE_VAULT:1.1", "$ANSIBLE_VAULT:1.2")):
                    issues.add("legacy_vault_fmt")
            elif sens:
                np += 1
                issues.add("unencrypted_secret")
        if nv == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "var_count": nv,
            "encrypted_count": ne,
            "plaintext_secret_count": np,
            "findings": out_f,
            "vault_ok": not out_f,
        }

    def fn_check_apt(tid, d, u):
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
        s = u.int_in(d["secs_n"], 1, 50)
        r = u.int_in(d["req_ok"], 0, 50)
        u0 = u.int_in(d["unpin_n"], 0, 100)
        w = u.int_in(d["warn_n"], 0, 200)
        if any(v is None for v in (s, r, u0, w)) or r > s:
            return u.inv(tid, "bad_input")
        gap = s - r
        rate = rhe(10000 * r, s)
        res = {"task_id": tid, "status": "valid"}
        res["miss_sec"] = gap
        res["sec_bps"] = rate
        res["def_ok"] = (r == s) and (u0 == 0)
        return res

    def fn_check_orb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["cci_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        no = 0
        ne = 0
        uo = 0
        ue = 0
        issues = set()
        for blk in txt.split("|"):
            s = blk.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = s[:eq].strip(), s[eq + 1:].strip()
            if kk == "orb":
                at = vv.find("@")
                if at <= 0:
                    return u.inv(tid, "bad_input")
                no += 1
                vs = vv[at + 1:].split(".")
                if len(vs) != 3 or any(not u.digits(x) for x in vs):
                    uo += 1
                    issues.add("unpinned_orb")
            elif kk == "exec":
                if not vv:
                    return u.inv(tid, "bad_input")
                seg_last = vv.rsplit("/", 1)[-1]
                cl = seg_last.find(":")
                if not seg_last or cl == 0:
                    return u.inv(tid, "bad_input")
                ne += 1
                tag = seg_last[cl + 1:].lower() if cl > 0 else ""
                if not tag or tag in ("latest", "current", "stable"):
                    ue += 1
                    issues.add("unpinned_executor")
            else:
                return u.inv(tid, "bad_input")
        if no + ne == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "orb_count": no,
            "exec_count": ne,
            "unpinned_orbs": uo,
            "unpinned_execs": ue,
            "findings": out_f,
            "cci_ok": not out_f,
        }

    def fn_check_cfd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["tun_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("|") if x.strip()]
        if len(rows) < 2 or not rows[0].startswith("tunnel="):
            return u.inv(tid, "bad_input")
        u_s = rows[0][7:].strip()
        ps = u_s.split("-")
        u_ok = (len(u_s) == 36) and (tuple(len(x) for x in ps) == (8, 4, 4, 4, 12)) and all(c in "0123456789abcdefABCDEF" for p in ps for c in p)
        issues = set()
        if not u_ok:
            issues.add("bad_tunnel_uuid")
        seen_h = set()
        ni = 0
        nto = 0
        catch = False
        tail = rows[1:]
        for i, r in enumerate(tail):
            if r.startswith("catch="):
                ni += 1
                if i == len(tail) - 1 and r[6:].strip():
                    catch = True
                else:
                    issues.add("misplaced_catch_all")
                continue
            mp = {}
            for tok in r.split(";"):
                eq = tok.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = tok[:eq].strip(), tok[eq + 1:].strip()
                if not kk or not vv or kk in mp:
                    return u.inv(tid, "bad_input")
                mp[kk] = vv
            if not {"host", "svc"}.issubset(mp) or not set(mp).issubset({"host", "svc", "tls"}):
                return u.inv(tid, "bad_input")
            ni += 1
            hl = mp["host"].lower()
            if hl in seen_h:
                issues.add("duplicate_hostname")
            seen_h.add(hl)
            if mp.get("tls", "on").lower() == "off":
                nto += 1
                issues.add("tls_verify_disabled")
        if not catch:
            issues.add("missing_catch_all")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "ingress_count": ni,
            "uuid_ok": u_ok,
            "has_catch_all": catch,
            "tls_off_count": nto,
            "findings": out_f,
            "tun_ok": not out_f,
        }

    CHECK_FNS = {
        "sec-alertmanager-route-lint": fn_check_amr,
        "sec-ansible-vault-audit": fn_check_avt,
        "sec-apptainer-def-lint": fn_check_apt,
        "sec-circleci-orb-pin-audit": fn_check_orb,
        "sec-cloudflared-tunnel-yml": fn_check_cfd,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Plain-English schedule to verified 5-field cron": "cron-builder",
  "Domain setup instructions to BIND/Cloudflare JSON": "dns-record-table",
  "Dockerfile lint & security checklist audit": "dockerfile-audit",
  "Code env vars to sanitized .env.example": "env-example-sync",
  "Test spec to valid GitHub Actions workflow YAML": "github-actions-matrix",
  "GitHub Actions workflows to missing timeout-minutes & concurrency audit": "github-workflow-concurrency",
  "Grafana dashboard JSON to missing-units, broken-datasource & title lint": "grafana-panel-json-lint",
  "Kubernetes Deployment YAML to hardened pod spec patch": "k8s-manifest-harden",
  "Production k8s Deployment YAMLs to missing PDB & anti-affinity report": "k8s-pdb-affinity-audit",
  "macOS background job spec to valid launchd .plist XML": "launchd-plist-gen",
  "Log retention policy to valid /etc/logrotate.d config": "logrotate-conf-gen",
  "Nginx server block + test paths to exact matched location verdict table": "nginx-location-precedence",
  "OpenTelemetry span instrumentation JSON to SemConv naming & PII audit": "otel-span-attr-lint",
  "SLO & threshold spec to valid Prometheus alert rule YAML": "promql-alert-rule",
  "Certbot /etc/letsencrypt/renewal/*.conf to hook & expiry audit": "sec-acme-certbot-renew",
  "alertmanager.yml to receiver refs, regex & timing bounds lint": "sec-alertmanager-route-lint",
  "Ansible group_vars/host_vars YAML to unencrypted secret audit": "sec-ansible-vault-audit",
  "HPC Apptainer/Singularity .def file to section & pin audit": "sec-apptainer-def-lint",
  "CircleCI .circleci/config.yml to pinned orb & executor audit": "sec-circleci-orb-pin-audit",
  "Cloudflare Tunnel config.yml to ingress catch-all & UUID lint": "sec-cloudflared-tunnel-yml"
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
