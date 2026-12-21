#!/usr/bin/env python3
"""Deterministic renderer for cron-builder."""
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
import sys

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

    def fn_render_crn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ms = u.int_in(d["min_step"], 1, 60)
        hc = u.int_in(d["hr_cnt"], 1, 24)
        dw = u.int_in(d["dow_cnt"], 1, 7)
        mr = u.int_in(d["max_runs"], 1, 50000)
        if None in (ms, hc, dw, mr) or 60 % ms != 0:
            return u.inv(tid, "bad_input")
        per_h = 60 // ms
        wk = per_h * hc * dw
        return {
            "task_id": tid,
            "status": "valid",
            "runs_hr": per_h,
            "runs_wk": wk,
            "rate_ok": wk <= mr,
        }

    def fn_render_dtb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ac = u.int_in(d["a_cnt"], 0, 5000)
        cn = u.int_in(d["cname_n"], 0, 5000)
        tn = u.int_in(d["txt_n"], 0, 5000)
        mt = u.int_in(d["min_ttl"], 1, 86400)
        if None in (ac, cn, tn, mt) or ac + cn + tn == 0:
            return u.inv(tid, "bad_input")
        tot = ac + cn + tn
        return {
            "task_id": tid,
            "status": "valid",
            "tot_rec": tot,
            "ttl_ok": mt >= 60,
            "tbl_ok": tot <= 1000 and mt >= 60,
        }

    def fn_render_dfa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["df_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        stages = 0
        icnt = 0
        last_user = ""
        has_hc = False
        finds = set()
        shells = ("| sh", "| bash", "| zsh", "| dash", "| ash", "|sh", "|bash", "|zsh", "|dash", "|ash")
        df_ops = frozenset({
            "FROM", "RUN", "CMD", "LABEL", "MAINTAINER", "EXPOSE", "ENV",
            "ADD", "COPY", "ENTRYPOINT", "VOLUME", "USER", "WORKDIR", "ARG",
            "ONBUILD", "STOPSIGNAL", "HEALTHCHECK", "SHELL",
        })
        df_lines = []
        for seg in raw.split("|"):
            ln = seg.strip()
            if not ln:
                continue
            head = ln.split(None, 1)[0].upper()
            if df_lines and df_lines[-1].split(None, 1)[0].upper() == "RUN" and not ln.startswith("#") and head not in df_ops:
                df_lines[-1] = df_lines[-1] + " | " + ln
            else:
                df_lines.append(ln)
        for ln in df_lines:
            if ln.startswith("#"):
                continue
            toks = ln.split(None, 1)
            op = toks[0].upper()
            arg = toks[1].strip() if len(toks) > 1 else ""
            if not arg:
                return u.inv(tid, "bad_input")
            icnt += 1
            if op == "FROM":
                stages += 1
                last_user = ""
                has_hc = False
                img = arg.split()[0]
                img_tail = img.rsplit("/", 1)[-1]
                if img_tail.endswith(":latest") or (":" not in img_tail and "@sha256:" not in img):
                    finds.add("unpinned_base")
            elif op == "USER":
                last_user = arg.split()[0].split(":", 1)[0].lower()
            elif op == "HEALTHCHECK":
                has_hc = True
            elif op == "ADD":
                if arg.lower().startswith(("http://", "https://")):
                    finds.add("remote_add_cmd")
            elif op == "RUN":
                lo = arg.lower()
                if ("curl " in lo or "wget " in lo) and any(sh in lo for sh in shells):
                    finds.add("pipe_to_shell")
        if stages == 0:
            return u.inv(tid, "bad_input")
        if not last_user or last_user in ("root", "0"):
            finds.add("runs_as_root")
        if not has_hc:
            finds.add("missing_healthcheck")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "stage_count": stages,
            "instr_count": icnt,
            "findings": flist,
            "dkf_ok": len(flist) == 0,
        }

    def fn_render_evs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cv = u.int_in(d["code_v"], 1, 2000)
        ev = u.int_in(d["ex_v"], 0, 2000)
        lk = u.int_in(d["leak_n"], 0, 500)
        xv = u.int_in(d["extra_v"], 0, 2000)
        if None in (cv, ev, lk, xv) or ev > cv:
            return u.inv(tid, "bad_input")
        ms = cv - ev
        cb = u.div_he(ev * 10000, cv)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_var": ms,
            "cov_bps": cb,
            "sync_ok": ms == 0 and lk == 0 and xv == 0,
        }

    def fn_render_ghm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["spec_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            s = seg.strip()
            if "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if not {"os", "ver", "cmd", "max_jobs"}.issubset(kv) or not set(kv).issubset({"os", "ver", "cmd", "max_jobs", "excl"}):
            return u.inv(tid, "bad_input")
        if not u.digits(kv["max_jobs"]):
            return u.inv(tid, "bad_input")
        mj = int(kv["max_jobs"])
        if mj < 1 or mj > 500:
            return u.inv(tid, "bad_input")
        oses = [x.strip() for x in kv["os"].split(",") if x.strip()]
        vers = [x.strip() for x in kv["ver"].split(",") if x.strip()]
        if not oses or not vers:
            return u.inv(tid, "bad_input")
        excls = set()
        if "excl" in kv and kv["excl"] != "none":
            for p in kv["excl"].split(","):
                if "/" not in p:
                    return u.inv(tid, "bad_input")
                a, b = p.split("/", 1)
                a, b = a.strip(), b.strip()
                if not a or not b:
                    return u.inv(tid, "bad_input")
                excls.add((a, b))
        jobs = [(o, v) for o in oses for v in vers if (o, v) not in excls]
        if not jobs:
            return u.inv(tid, "bad_input")
        yl = [
            "strategy:",
            "  matrix:",
            f"    os: [{', '.join(oses)}]",
            f"    version: [{', '.join(vers)}]",
            f"steps: run={kv['cmd']}",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "os_count": len(oses),
            "ver_count": len(vers),
            "excl_count": len(excls),
            "job_count": len(jobs),
            "yaml_lines": yl,
            "mat_ok": len(jobs) <= mj,
        }

    RENDER_FNS = {
        "cron-builder": fn_render_crn,
        "dns-record-table": fn_render_dtb,
        "dockerfile-audit": fn_render_dfa,
        "env-example-sync": fn_render_evs,
        "github-actions-matrix": fn_render_ghm,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "gha_con": "github-workflow-concurrency",
        "grf_pnl": "grafana-panel-json-lint",
        "k8s_hrd": "k8s-manifest-harden",
        "k8s_pdb": "k8s-pdb-affinity-audit",
        "lch_pls": "launchd-plist-gen",
    }

    def fn_render_ghc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jn = u.int_in(d["jobs_n"], 1, 500)
        to = u.int_in(d["tout_ok"], 0, 500)
        co = u.int_in(d["conc_ok"], 0, 500)
        mm = u.int_in(d["max_min"], 1, 360)
        if None in (jn, to, co, mm) or to > jn or co > jn:
            return u.inv(tid, "bad_input")
        mt = jn - to
        mc = jn - co
        return {
            "task_id": tid,
            "status": "valid",
            "miss_to": mt,
            "miss_con": mc,
            "wf_ok": mt == 0 and mc == 0 and mm <= 60,
        }

    def fn_render_grf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["pnls_n"], 1, 500)
        nu = u.int_in(d["no_unit"], 0, 500)
        bd = u.int_in(d["bad_ds"], 0, 500)
        nt = u.int_in(d["no_titl"], 0, 500)
        if None in (pn, nu, bd, nt) or nu > pn or bd > pn or nt > pn:
            return u.inv(tid, "bad_input")
        errs = nu + bd + nt
        return {
            "task_id": tid,
            "status": "valid",
            "lint_err": errs,
            "ds_ok": bd == 0,
            "dash_ok": errs == 0,
        }

    def fn_render_k8h(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["dep_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        ccnt = 0
        hard = 0
        finds = set()
        patches = set()
        for rec in raw.split("|"):
            s = rec.strip()
            if not s:
                return u.inv(tid, "bad_input")
            kv = {}
            for part in s.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if not {"ctr", "nonroot", "rofs", "priv", "drop"}.issubset(kv) or not set(kv).issubset({"ctr", "nonroot", "rofs", "priv", "drop", "limits"}):
                return u.inv(tid, "bad_input")
            for b in ("nonroot", "rofs", "priv"):
                if kv[b] not in ("true", "false"):
                    return u.inv(tid, "bad_input")
            ccnt += 1
            ok_c = True
            if kv["nonroot"] != "true":
                finds.add("root_container")
                patches.add("runAsNonRoot")
                ok_c = False
            if kv["rofs"] != "true":
                finds.add("writable_rootfs")
                patches.add("readOnlyRootFilesystem")
                ok_c = False
            if kv["priv"] == "true":
                finds.add("privileged_container")
                patches.add("privileged")
                ok_c = False
            if kv["drop"].upper() != "ALL":
                finds.add("caps_not_dropped")
                patches.add("capabilities.drop")
                ok_c = False
            if kv.get("limits", "none") == "none":
                finds.add("missing_limits")
                patches.add("resources.limits")
                ok_c = False
            if ok_c:
                hard += 1
        if ccnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "ctr_count": ccnt,
            "hardened_count": hard,
            "findings": flist,
            "patch_keys": sorted(patches),
            "pod_safe": len(flist) == 0,
        }

    def fn_render_pdb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dn = u.int_in(d["deps_n"], 1, 500)
        po = u.int_in(d["pdb_ok"], 0, 500)
        ao = u.int_in(d["anti_ok"], 0, 500)
        mr = u.int_in(d["min_rep"], 1, 100)
        if None in (dn, po, ao, mr) or po > dn or ao > dn:
            return u.inv(tid, "bad_input")
        mp = dn - po
        ma = dn - ao
        return {
            "task_id": tid,
            "status": "valid",
            "miss_pdb": mp,
            "miss_ant": ma,
            "ha_ok": mp == 0 and ma == 0 and mr >= 2,
        }

    def fn_render_lch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["job_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for part in raw.split(";"):
            if "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"label", "prog", "interval", "throttle", "keepalive"}:
            return u.inv(tid, "bad_input")
        lbl = kv["label"]
        if "." not in lbl or any(not (c.isalnum() or c in ".-") for c in lbl):
            return u.inv(tid, "bad_input")
        args = [a.strip() for a in kv["prog"].split(",") if a.strip()]
        if not args or not args[0].startswith("/"):
            return u.inv(tid, "bad_input")
        if not (u.digits(kv["interval"]) and u.digits(kv["throttle"])) or kv["keepalive"] not in ("true", "false"):
            return u.inv(tid, "bad_input")
        iv = int(kv["interval"])
        th = int(kv["throttle"])
        if not (10 <= iv <= 86400 and 1 <= th <= 3600):
            return u.inv(tid, "bad_input")
        def _xml_esc(s):
            return (
                s.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace('"', "&quot;")
                .replace("'", "&apos;")
            )

        arg_xml = "".join(f"<string>{_xml_esc(a)}</string>" for a in args)
        ka_xml = "<true/>" if kv["keepalive"] == "true" else "<false/>"
        xml = f"<plist version='1.0'><dict><key>Label</key><string>{_xml_esc(lbl)}</string><key>ProgramArguments</key><array>{arg_xml}</array><key>StartInterval</key><integer>{iv}</integer><key>ThrottleInterval</key><integer>{th}</integer><key>KeepAlive</key>{ka_xml}</dict></plist>"
        return {
            "task_id": tid,
            "status": "valid",
            "label": lbl,
            "arg_count": len(args),
            "runs_day": u.div_he(86400, iv),
            "plist_xml": xml,
            "plist_ok": th >= 10 and iv >= th,
        }

    RENDER_FNS = {
        "github-workflow-concurrency": fn_render_ghc,
        "grafana-panel-json-lint": fn_render_grf,
        "k8s-manifest-harden": fn_render_k8h,
        "k8s-pdb-affinity-audit": fn_render_pdb,
        "launchd-plist-gen": fn_render_lch,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "log_rot": "logrotate-conf-gen",
        "ngx_loc": "nginx-location-precedence",
        "otl_atr": "otel-span-attr-lint",
        "prm_alr": "promql-alert-rule",
        "acm_ren": "sec-acme-certbot-renew",
    }

    def fn_render_lgr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rot_cnt"], 1, 365)
        mm = u.int_in(d["max_mb"], 1, 50000)
        cp = u.int_in(d["comp_pct"], 10, 100)
        dm = u.int_in(d["disk_mb"], 100, 10000000)
        if None in (rc, mm, cp, dm):
            return u.inv(tid, "bad_input")
        comp_mb = u.div_he(mm * cp, 100)
        tot = mm + (rc - 1) * comp_mb
        return {
            "task_id": tid,
            "status": "valid",
            "arch_mb": comp_mb,
            "max_disk": tot,
            "fits_dsk": tot <= dm,
        }

    def fn_render_ngx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["locs_raw"], 220)
        tpath = u.str_id(d["test_path"], 120)
        if raw is None or tpath is None or not tpath.startswith("/"):
            return u.inv(tid, "bad_input")
        segs = []
        buf = []
        depth = 0
        esc = False
        for ch in raw:
            if esc:
                buf.append(ch)
                esc = False
                continue
            if ch == "\\":
                buf.append(ch)
                esc = True
                continue
            if ch in "([":
                depth += 1
                buf.append(ch)
            elif ch in ")]":
                if depth > 0:
                    depth -= 1
                buf.append(ch)
            elif ch == "|" and depth == 0 and "->" in "".join(buf):
                segs.append("".join(buf))
                buf = []
            else:
                buf.append(ch)
        if buf:
            segs.append("".join(buf))
        def _compile_nfa(pat, ci):
            n, pos = len(pat), [0]
            emap = {"t": "\t", "n": "\n", "r": "\r"}

            def _esc():
                if pos[0] >= n:
                    raise ValueError()
                ch = pat[pos[0]]
                pos[0] += 1
                if "1" <= ch <= "9":
                    raise ValueError()
                return ("sh", ch) if ch in "dDwWsS" else ("lit", emap.get(ch, ch))

            def _brace():
                if pos[0] >= n or pat[pos[0]] != "{":
                    return None
                k = pos[0] + 1
                a = k
                while k < n and pat[k].isdigit():
                    k += 1
                if k == a or k >= n:
                    return None
                lo = int(pat[a:k])
                if pat[k] == "}":
                    if lo > 20:
                        raise ValueError()
                    pos[0] = k + 1
                    return (lo, lo)
                if pat[k] != ",":
                    return None
                k += 1
                b = k
                while k < n and pat[k].isdigit():
                    k += 1
                if k >= n or pat[k] != "}":
                    return None
                hi = int(pat[b:k]) if k > b else None
                if lo > 20 or (hi is not None and (hi > 20 or hi < lo)):
                    raise ValueError()
                pos[0] = k + 1
                return (lo, hi)

            def _cls():
                pos[0] += 1
                neg = pos[0] < n and pat[pos[0]] == "^"
                if neg:
                    pos[0] += 1
                lits, rngs, shs, first = [], [], [], True
                while pos[0] < n:
                    ch = pat[pos[0]]
                    if ch == "]" and not first:
                        pos[0] += 1
                        return ("cls", neg, tuple(lits), tuple(rngs), tuple(shs))
                    first = False
                    pos[0] += 1
                    it = _esc() if ch == "\\" else ("lit", ch)
                    if pos[0] + 1 < n and pat[pos[0]] == "-" and pat[pos[0] + 1] != "]":
                        if it[0] != "lit":
                            raise ValueError()
                        pos[0] += 1
                        nc = pat[pos[0]]
                        pos[0] += 1
                        hi = _esc() if nc == "\\" else ("lit", nc)
                        if hi[0] != "lit" or ord(it[1]) > ord(hi[1]):
                            raise ValueError()
                        rngs.append((it[1], hi[1]))
                    elif it[0] == "sh":
                        shs.append(it[1])
                    else:
                        lits.append(it[1])
                raise ValueError()

            def _atom():
                ch = pat[pos[0]]
                if ch in "*+?":
                    raise ValueError()
                if ch == "{":
                    if _brace() is not None:
                        raise ValueError()
                    pos[0] += 1
                    return ("lit", "{")
                if ch == "(":
                    pos[0] += 1
                    if pos[0] < n and pat[pos[0]] == "?":
                        if pat[pos[0]:pos[0] + 2] == "?:":
                            pos[0] += 2
                        else:
                            raise ValueError()
                    sub = _alt()
                    if pos[0] >= n or pat[pos[0]] != ")":
                        raise ValueError()
                    pos[0] += 1
                    return sub
                if ch == "[":
                    return _cls()
                pos[0] += 1
                if ch == ".":
                    return ("any",)
                if ch == "^":
                    return ("bol",)
                if ch == "$":
                    return ("eol",)
                return _esc() if ch == "\\" else ("lit", ch)

            def _quant():
                nd = _atom()
                if pos[0] < n and pat[pos[0]] in "*+?{":
                    q = pat[pos[0]] if pat[pos[0]] in "*+?" else _brace()
                    if isinstance(q, str):
                        pos[0] += 1
                    if q is not None:
                        if nd[0] in ("bol", "eol"):
                            raise ValueError()
                        if pos[0] < n and pat[pos[0]] == "?":
                            pos[0] += 1
                        if pos[0] < n and (pat[pos[0]] in "*+?" or (pat[pos[0]] == "{" and _brace() is not None)):
                            raise ValueError()
                        nd = (q, nd) if isinstance(q, str) else ("rep", nd, q[0], q[1])
                return nd

            def _seq():
                its = []
                while pos[0] < n and pat[pos[0]] not in "|)":
                    its.append(_quant())
                cur = its[0] if its else ("eps",)
                for it in its[1:]:
                    cur = ("cat", cur, it)
                return cur

            def _alt():
                lf = _seq()
                while pos[0] < n and pat[pos[0]] == "|":
                    pos[0] += 1
                    lf = ("alt", lf, _seq())
                return lf

            root = _alt()
            if pos[0] != n:
                raise ValueError()
            nodes = []

            def _add(op, arg=None, o1=-1, o2=-1):
                if len(nodes) >= 2048:
                    raise ValueError()
                nodes.append([op, arg, o1, o2])
                return len(nodes) - 1

            def _patch(pl, t):
                for s, sl in pl:
                    nodes[s][sl] = t

            def _emit(nd):
                k = nd[0]
                if k in ("eps", "bol", "eol", "any"):
                    s = _add(k)
                    return (s, [(s, 2)])
                if k in ("lit", "sh"):
                    s = _add(k, nd[1].lower() if (k == "lit" and ci) else nd[1])
                    return (s, [(s, 2)])
                if k == "cls":
                    s = _add("cls", nd[1:])
                    return (s, [(s, 2)])
                if k == "cat":
                    s1, p1 = _emit(nd[1])
                    s2, p2 = _emit(nd[2])
                    _patch(p1, s2)
                    return (s1, p2)
                if k == "alt":
                    s1, p1 = _emit(nd[1])
                    s2, p2 = _emit(nd[2])
                    sp = _add("split", None, s1, s2)
                    return (sp, p1 + p2)
                if k == "?":
                    s1, p1 = _emit(nd[1])
                    sp = _add("split", None, s1, -1)
                    return (sp, p1 + [(sp, 3)])
                if k in ("*", "+"):
                    s1, p1 = _emit(nd[1])
                    sp = _add("split", None, s1, -1)
                    _patch(p1, sp)
                    return (sp if k == "*" else s1, [(sp, 3)])
                sub, lo, hi = nd[1], nd[2], nd[3]
                fs = [_emit(sub) for _ in range(lo)]
                fs.extend([_emit(("*", sub))] if hi is None else [_emit(("?", sub)) for _ in range(hi - lo)])
                if not fs:
                    return _emit(("eps",))
                st, po = fs[0]
                for ns, np_ in fs[1:]:
                    _patch(po, ns)
                    po = np_
                return (st, po)

            s0, outs = _emit(root)
            _patch(outs, _add("match"))
            return (nodes, s0, ci)

        def _sh_hit(code, ch):
            if code in "dD":
                return ch.isdigit() ^ (code == "D")
            if code in "wW":
                return (ch.isalnum() or ch == "_") ^ (code == "W")
            return ch.isspace() ^ (code == "S")

        def _cls_hit(spec, ch, ci):
            neg, lits, rngs, shs = spec
            cl, cu = (ch.lower(), ch.upper()) if ci else (ch, ch)
            hit = any((cl == x.lower()) if ci else (ch == x) for x in lits)
            if not hit:
                hit = any((lo <= ch <= hi or lo <= cl <= hi or lo <= cu <= hi) if ci else (lo <= ch <= hi) for lo, hi in rngs)
            if not hit:
                hit = any(_sh_hit(sh, ch) for sh in shs)
            return hit ^ neg

        def _nfa_search(comp, path):
            nodes, s0, ci = comp
            plen = len(path)
            seen = [-1] * len(nodes)
            gen, cur = 0, []
            for idx in range(plen + 1):
                gen += 1
                stk, closed = cur + [s0], []
                while stk:
                    s = stk.pop()
                    if s < 0 or seen[s] == gen:
                        continue
                    seen[s] = gen
                    op, arg, o1, o2 = nodes[s]
                    if op == "match":
                        return True
                    if op == "eps" or (op == "bol" and idx == 0) or (op == "eol" and idx == plen):
                        stk.append(o1)
                    elif op == "split":
                        stk.extend((o2, o1))
                    elif op not in ("bol", "eol"):
                        closed.append(s)
                if idx == plen:
                    break
                ch = path[idx]
                chl = ch.lower() if ci else ch
                nxt = []
                for s in closed:
                    op, arg, o1, _ = nodes[s]
                    if (op == "any" and ch != "\n") or (op == "lit" and chl == arg) or (op == "sh" and _sh_hit(arg, ch)) or (op == "cls" and _cls_hit(arg, ch, ci)):
                        nxt.append(o1)
                cur = nxt
            return False

        rules = []
        for seg in segs:
            s = seg.strip()
            if "->" not in s:
                return u.inv(tid, "bad_input")
            lhs, tgt = s.split("->", 1)
            lhs, tgt = lhs.strip(), tgt.strip()
            if not lhs or not tgt:
                return u.inv(tid, "bad_input")
            toks = lhs.split()
            if len(toks) == 2 and toks[0] in ("=", "^~", "~", "~*"):
                comp = None
                if toks[0] in ("~", "~*"):
                    try:
                        comp = _compile_nfa(toks[1], toks[0] == "~*")
                    except ValueError:
                        return u.inv(tid, "bad_input")
                rules.append((toks[0], toks[1], tgt, comp))
            elif len(toks) == 1 and toks[0].startswith("/"):
                rules.append(("", toks[0], tgt, None))
            else:
                return u.inv(tid, "bad_input")
        if not rules:
            return u.inv(tid, "bad_input")

        matched = ("none", "", "")
        for mod, pat, tgt, _ in rules:
            if mod == "=" and tpath == pat:
                matched = ("exact", f"= {pat}", tgt)
                break
        if matched[0] == "none":
            best_pfx = None
            for mod, pat, tgt, _ in rules:
                if mod in ("", "^~") and tpath.startswith(pat):
                    if best_pfx is None or len(pat) > len(best_pfx[1]):
                        best_pfx = (mod, pat, tgt)
            if best_pfx is not None and best_pfx[0] == "^~":
                matched = ("prefer_prefix", f"^~ {best_pfx[1]}", best_pfx[2])
            else:
                for mod, pat, tgt, comp in rules:
                    if mod in ("~", "~*") and _nfa_search(comp, tpath):
                        matched = ("regex", f"{mod} {pat}", tgt)
                        break
                if matched[0] == "none" and best_pfx is not None:
                    matched = ("prefix", best_pfx[1], best_pfx[2])
        return {
            "task_id": tid,
            "status": "valid",
            "loc_count": len(rules),
            "matched_kind": matched[0],
            "matched_rule": matched[1],
            "matched_target": matched[2],
            "match_ok": matched[0] != "none",
        }

    def fn_render_otl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        an = u.int_in(d["attrs_n"], 1, 5000)
        so = u.int_in(d["sem_ok"], 0, 5000)
        pn = u.int_in(d["pii_n"], 0, 1000)
        ch = u.int_in(d["card_hi"], 0, 1000)
        if None in (an, so, pn, ch) or so > an:
            return u.inv(tid, "bad_input")
        bad = an - so
        sb = u.div_he(so * 10000, an)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_sem": bad,
            "sem_bps": sb,
            "otel_ok": bad == 0 and pn == 0 and ch == 0,
        }

    def fn_render_prq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["slo_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for part in raw.split(";"):
            if "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"alert", "metric", "slo_bps", "burn_x", "for_min", "sev"}:
            return u.inv(tid, "bad_input")
        if not (u.digits(kv["slo_bps"]) and u.digits(kv["burn_x"]) and u.digits(kv["for_min"])):
            return u.inv(tid, "bad_input")
        sb = int(kv["slo_bps"])
        bx = int(kv["burn_x"])
        fm = int(kv["for_min"])
        if not (5000 <= sb <= 9999 and 1 <= bx <= 100 and 1 <= fm <= 1440):
            return u.inv(tid, "bad_input")
        bud = 10000 - sb
        thr = bud * bx
        expr = f"{kv['metric']} > {thr}/10000"
        yl = [
            f"- alert: {kv['alert']}",
            f"  expr: {expr}",
            f"  for: {fm}m",
            f"  severity: {kv['sev']}",
        ]
        return {
            "task_id": tid,
            "status": "valid",
            "alert_name": kv["alert"],
            "budget_bps": bud,
            "thr_bps": thr,
            "expr": expr,
            "yaml_lines": yl,
            "rule_ok": fm >= 5 and bx >= 2 and kv["sev"] in ("critical", "warning", "page"),
        }

    def fn_render_acm(tid, d, u):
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
        ccnt = 0
        hok = 0
        min_d = None
        finds = set()
        for rec in raw.split("|"):
            s = rec.strip()
            if not s:
                return u.inv(tid, "bad_input")
            kv = {}
            for part in s.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if not {"cert", "auth", "days_left"}.issubset(kv) or not set(kv).issubset({"cert", "auth", "days_left", "deploy_hook"}):
                return u.inv(tid, "bad_input")
            if not u.digits(kv["days_left"]):
                return u.inv(tid, "bad_input")
            dl = int(kv["days_left"])
            if dl > 365:
                return u.inv(tid, "bad_input")
            ccnt += 1
            if min_d is None or dl < min_d:
                min_d = dl
            if dl == 0:
                finds.add("expired_cert")
            elif dl < 15:
                finds.add("expiring_soon")
            if kv["auth"] == "standalone":
                finds.add("legacy_standalone_auth")
            hk = kv.get("deploy_hook", "none")
            if hk == "none":
                finds.add("missing_deploy_hook")
            elif not hk.startswith("/") or ".." in hk:
                finds.add("unsafe_hook_path")
            else:
                hok += 1
        if ccnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "cert_count": ccnt,
            "min_days_left": min_d,
            "hook_ok_count": hok,
            "findings": flist,
            "acme_ok": len(flist) == 0,
        }

    RENDER_FNS = {
        "logrotate-conf-gen": fn_render_lgr,
        "nginx-location-precedence": fn_render_ngx,
        "otel-span-attr-lint": fn_render_otl,
        "promql-alert-rule": fn_render_prq,
        "sec-acme-certbot-renew": fn_render_acm,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "am_rte": "sec-alertmanager-route-lint",
        "ans_vlt": "sec-ansible-vault-audit",
        "apt_def": "sec-apptainer-def-lint",
        "cci_orb": "sec-circleci-orb-pin-audit",
        "cfd_tun": "sec-cloudflared-tunnel-yml",
    }

    def fn_render_amr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["am_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = []
        for part in raw.split("|"):
            p = part.strip()
            if not p:
                continue
            if len(segs) >= 2 and segs[-1].split(";")[-1].strip().startswith("re=") and not p.startswith("rte="):
                segs[-1] = segs[-1] + "|" + p
            else:
                segs.append(p)
        if len(segs) < 2 or not segs[0].startswith("rcvs="):
            return u.inv(tid, "bad_input")
        rcvs = {r.strip() for r in segs[0][5:].split(",") if r.strip()}
        if not rcvs:
            return u.inv(tid, "bad_input")
        rcnt = 0
        bad_r = 0
        finds = set()
        for seg in segs[1:]:
            kv = {}
            for part in seg.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if not {"rte", "rcv", "gw", "gi", "ri"}.issubset(kv) or not set(kv).issubset({"rte", "rcv", "gw", "gi", "ri", "re"}):
                return u.inv(tid, "bad_input")
            if not (u.digits(kv["gw"]) and u.digits(kv["gi"]) and u.digits(kv["ri"])):
                return u.inv(tid, "bad_input")
            gw, gi, ri = int(kv["gw"]), int(kv["gi"]), int(kv["ri"])
            rcnt += 1
            if kv["rcv"] not in rcvs:
                bad_r += 1
                finds.add("unknown_receiver")
            if not (10 <= gw <= 300 and 60 <= gi <= 3600 and 300 <= ri <= 86400 and ri >= gi):
                finds.add("bad_timing_bounds")
            if "re" in kv:
                rx = kv["re"]
                try:
                    re.compile(rx)
                except re.error:
                    finds.add("bad_match_regex")
        if rcnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "receiver_count": len(rcvs),
            "route_count": rcnt,
            "bad_rcv_count": bad_r,
            "findings": flist,
            "am_ok": len(flist) == 0,
        }

    def fn_render_avt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["vars_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        sec_toks = ("pass", "secret", "token", "key", "pwd", "cred")
        vcnt = 0
        enc_n = 0
        plain_n = 0
        finds = set()
        for rec in raw.split("|"):
            s = rec.strip()
            if not s:
                return u.inv(tid, "bad_input")
            kv = {}
            for part in s.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv) != {"file", "key", "val"}:
                return u.inv(tid, "bad_input")
            vcnt += 1
            kl = kv["key"].lower()
            vl = kv["val"]
            is_sec = any(t in kl for t in sec_toks)
            if vl.startswith("$ANSIBLE_VAULT"):
                enc_n += 1
                if not (vl.startswith("$ANSIBLE_VAULT:1.1") or vl.startswith("$ANSIBLE_VAULT:1.2")):
                    finds.add("legacy_vault_fmt")
            elif is_sec:
                plain_n += 1
                finds.add("unencrypted_secret")
        if vcnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "var_count": vcnt,
            "encrypted_count": enc_n,
            "plaintext_secret_count": plain_n,
            "findings": flist,
            "vault_ok": len(flist) == 0,
        }

    def fn_render_apt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["secs_n"], 1, 50)
        ro = u.int_in(d["req_ok"], 0, 50)
        un = u.int_in(d["unpin_n"], 0, 100)
        wn = u.int_in(d["warn_n"], 0, 200)
        if None in (sn, ro, un, wn) or ro > sn:
            return u.inv(tid, "bad_input")
        ms = sn - ro
        sb = u.div_he(ro * 10000, sn)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_sec": ms,
            "sec_bps": sb,
            "def_ok": ms == 0 and un == 0,
        }

    def fn_render_orb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["cci_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        ocnt = 0
        ecnt = 0
        u_orb = 0
        u_exec = 0
        finds = set()
        for seg in raw.split("|"):
            s = seg.strip()
            if "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if k == "orb":
                at = v.find("@")
                if at <= 0:
                    return u.inv(tid, "bad_input")
                ocnt += 1
                ver = v[at + 1:]
                parts = ver.split(".")
                if len(parts) != 3 or not all(u.digits(p) for p in parts):
                    u_orb += 1
                    finds.add("unpinned_orb")
            elif k == "exec":
                if not v:
                    return u.inv(tid, "bad_input")
                tail = v.rsplit("/", 1)[-1]
                cl = tail.find(":")
                if not tail or cl == 0:
                    return u.inv(tid, "bad_input")
                ecnt += 1
                tag = tail[cl + 1:].lower() if cl > 0 else ""
                if not tag or tag in ("latest", "current", "stable"):
                    u_exec += 1
                    finds.add("unpinned_executor")
            else:
                return u.inv(tid, "bad_input")
        if ocnt + ecnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "orb_count": ocnt,
            "exec_count": ecnt,
            "unpinned_orbs": u_orb,
            "unpinned_execs": u_exec,
            "findings": flist,
            "cci_ok": len(flist) == 0,
        }

    def fn_render_cfd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["tun_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = [s.strip() for s in raw.split("|") if s.strip()]
        if len(segs) < 2 or not segs[0].startswith("tunnel="):
            return u.inv(tid, "bad_input")
        uid = segs[0][7:].strip()
        hx = "0123456789abcdefABCDEF"
        uparts = uid.split("-")
        uuid_ok = len(uid) == 36 and [len(p) for p in uparts] == [8, 4, 4, 4, 12] and all(all(c in hx for c in p) for p in uparts)
        finds = set()
        if not uuid_ok:
            finds.add("bad_tunnel_uuid")
        hosts = set()
        ing_n = 0
        tls_off = 0
        has_catch = False
        for idx, seg in enumerate(segs[1:]):
            if seg.startswith("catch="):
                ing_n += 1
                if idx == len(segs) - 2 and seg[6:].strip():
                    has_catch = True
                else:
                    finds.add("misplaced_catch_all")
                continue
            kv = {}
            for part in seg.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if not {"host", "svc"}.issubset(kv) or not set(kv).issubset({"host", "svc", "tls"}):
                return u.inv(tid, "bad_input")
            ing_n += 1
            h = kv["host"].lower()
            if h in hosts:
                finds.add("duplicate_hostname")
            hosts.add(h)
            if kv.get("tls", "on").lower() == "off":
                tls_off += 1
                finds.add("tls_verify_disabled")
        if not has_catch:
            finds.add("missing_catch_all")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "ingress_count": ing_n,
            "uuid_ok": uuid_ok,
            "has_catch_all": has_catch,
            "tls_off_count": tls_off,
            "findings": flist,
            "tun_ok": len(flist) == 0,
        }

    RENDER_FNS = {
        "sec-alertmanager-route-lint": fn_render_amr,
        "sec-ansible-vault-audit": fn_render_avt,
        "sec-apptainer-def-lint": fn_render_apt,
        "sec-circleci-orb-pin-audit": fn_render_orb,
        "sec-cloudflared-tunnel-yml": fn_render_cfd,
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
