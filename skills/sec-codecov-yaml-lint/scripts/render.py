#!/usr/bin/env python3
"""Deterministic renderer for sec-codecov-yaml-lint."""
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
  "sec-codecov-yaml-lint": "sec-codecov-yaml-lint",
  "sec-compose-env-interpolation": "sec-compose-env-interpolation",
  "sec-consul-acl-hcl-lint": "sec-consul-acl-hcl-lint",
  "sec-containerd-config-toml": "sec-containerd-config-toml",
  "sec-dagger-ci-pipeline-lint": "sec-dagger-ci-pipeline-lint",
  "sec-df-inode-exhaust-audit": "sec-df-inode-exhaust-audit",
  "sec-docker-daemon-json-lint": "sec-docker-daemon-json-lint",
  "sec-docker-registry-gc-plan": "sec-docker-registry-gc-plan",
  "sec-dockerfile-layer-cache": "sec-dockerfile-layer-cache",
  "sec-dockerfile-multistage": "sec-dockerfile-multistage",
  "sec-dockerignore-coverage": "sec-dockerignore-coverage",
  "sec-gha-reusable-workflow": "sec-gha-reusable-workflow",
  "sec-gitlab-ci-dag-needs": "sec-gitlab-ci-dag-needs",
  "sec-goreleaser-yaml-lint": "sec-goreleaser-yaml-lint",
  "sec-grub-kernel-cmdline": "sec-grub-kernel-cmdline",
  "sec-haproxy-sticktable-calc": "sec-haproxy-sticktable-calc",
  "sec-linux-oom-score-plan": "sec-linux-oom-score-plan",
  "sec-loki-logql-alert-lint": "sec-loki-logql-alert-lint",
  "sec-lsof-fd-leak-triage": "sec-lsof-fd-leak-triage",
  "sec-lvm-lvextend-plan": "sec-lvm-lvextend-plan"
}
REQ_FIELDS = {
  "sec-codecov-yaml-lint": [
    "codecov_yml"
  ],
  "sec-compose-env-interpolation": [
    "compose_spec",
    "env_file"
  ],
  "sec-consul-acl-hcl-lint": [
    "hcl_policy"
  ],
  "sec-containerd-config-toml": [
    "toml_cfg"
  ],
  "sec-dagger-ci-pipeline-lint": [
    "pipeline_spec"
  ],
  "sec-df-inode-exhaust-audit": [
    "blk_tot",
    "blk_use",
    "ino_tot",
    "ino_use"
  ],
  "sec-docker-daemon-json-lint": [
    "daemon_json"
  ],
  "sec-docker-registry-gc-plan": [
    "tags_n",
    "keep_n",
    "avg_mb",
    "min_d"
  ],
  "sec-dockerfile-layer-cache": [
    "dockerfile"
  ],
  "sec-dockerfile-multistage": [
    "dockerfile",
    "runtime_base"
  ],
  "sec-dockerignore-coverage": [
    "repo_mb",
    "ctx_mb",
    "sec_lk",
    "git_lk"
  ],
  "sec-gha-reusable-workflow": [
    "req_in",
    "pass_in",
    "req_sec",
    "pass_sec"
  ],
  "sec-gitlab-ci-dag-needs": [
    "ci_spec"
  ],
  "sec-goreleaser-yaml-lint": [
    "goreleaser_yml"
  ],
  "sec-grub-kernel-cmdline": [
    "grub_cmdline"
  ],
  "sec-haproxy-sticktable-calc": [
    "table_line",
    "peak_ip_rps",
    "ram_budget_mb"
  ],
  "sec-linux-oom-score-plan": [
    "svc_table"
  ],
  "sec-loki-logql-alert-lint": [
    "rules_raw"
  ],
  "sec-lsof-fd-leak-triage": [
    "open_fd",
    "lim_fd",
    "del_ino",
    "sock_cw"
  ],
  "sec-lvm-lvextend-plan": [
    "vg_free",
    "req_ext",
    "ext_mb",
    "res_ext"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-codecov-yaml-lint": [
    "codecov_yml"
  ],
  "sec-compose-env-interpolation": [
    "compose_spec",
    "env_file"
  ],
  "sec-consul-acl-hcl-lint": [
    "hcl_policy"
  ],
  "sec-containerd-config-toml": [
    "toml_cfg"
  ],
  "sec-dagger-ci-pipeline-lint": [
    "pipeline_spec"
  ],
  "sec-df-inode-exhaust-audit": [
    "blk_tot",
    "blk_use",
    "ino_tot",
    "ino_use"
  ],
  "sec-docker-daemon-json-lint": [
    "daemon_json"
  ],
  "sec-docker-registry-gc-plan": [
    "avg_mb",
    "keep_n",
    "min_d",
    "tags_n"
  ],
  "sec-dockerfile-layer-cache": [
    "dockerfile"
  ],
  "sec-dockerfile-multistage": [
    "dockerfile",
    "runtime_base"
  ],
  "sec-dockerignore-coverage": [
    "ctx_mb",
    "git_lk",
    "repo_mb",
    "sec_lk"
  ],
  "sec-gha-reusable-workflow": [
    "pass_in",
    "pass_sec",
    "req_in",
    "req_sec"
  ],
  "sec-gitlab-ci-dag-needs": [
    "ci_spec"
  ],
  "sec-goreleaser-yaml-lint": [
    "goreleaser_yml"
  ],
  "sec-grub-kernel-cmdline": [
    "grub_cmdline"
  ],
  "sec-haproxy-sticktable-calc": [
    "peak_ip_rps",
    "ram_budget_mb",
    "table_line"
  ],
  "sec-linux-oom-score-plan": [
    "svc_table"
  ],
  "sec-loki-logql-alert-lint": [
    "rules_raw"
  ],
  "sec-lsof-fd-leak-triage": [
    "del_ino",
    "lim_fd",
    "open_fd",
    "sock_cw"
  ],
  "sec-lvm-lvextend-plan": [
    "ext_mb",
    "req_ext",
    "res_ext",
    "vg_free"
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
        "ccv_yml": "sec-codecov-yaml-lint",
        "cmp_env": "sec-compose-env-interpolation",
        "csl_acl": "sec-consul-acl-hcl-lint",
        "ctd_cfg": "sec-containerd-config-toml",
        "dgr_pip": "sec-dagger-ci-pipeline-lint",
    }

    def fn_render_ccv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["codecov_yml"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split("|"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_yaml")
            k, v = s.split("=", 1)
            k = k.strip()
            if not k:
                return u.inv(tid, "bad_yaml")
            kv[k] = v.strip()
        for rk in ("target", "threshold", "coverage", "ignore"):
            if rk not in kv:
                return u.inv(tid, "bad_yaml")
        def _pct_bps(s, lo, hi):
            if not s.endswith("%"):
                return None
            v = u.csv_int(s[:-1], lo, hi)
            return None if v is None else v * 100
        tb = _pct_bps(kv["target"], 10, 100)
        hb = _pct_bps(kv["threshold"], 0, 20)
        cb = _pct_bps(kv["coverage"], 0, 100)
        if None in (tb, hb, cb):
            return u.inv(tid, "bad_yaml")
        igns = [x.strip() for x in kv["ignore"].split(",") if x.strip()]
        if not igns:
            return u.inv(tid, "bad_yaml")
        wild_ign = sum(1 for g in igns if g in ("*", "**", "**/*"))
        flr = max(0, tb - hb)
        mg = cb - flr
        return {
            "task_id": tid,
            "status": "valid",
            "floor_bps": flr,
            "marg_bps": mg,
            "ign_n": len(igns),
            "wild_ign": wild_ign,
            "cov_pass": mg >= 0 and hb <= 500 and wild_ign == 0,
        }

    def fn_render_cen(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cs = u.str_id(d["compose_spec"], 220)
        ef = u.str_id(d["env_file"], 220)
        if cs is None or ef is None:
            return u.inv(tid, "bad_input")
        env_map = {}
        for line in ef.split("|"):
            ln = line.strip()
            if not ln:
                continue
            if "=" not in ln:
                return u.inv(tid, "bad_env")
            ek, ev = ln.split("=", 1)
            ek = ek.strip()
            if not ek:
                return u.inv(tid, "bad_env")
            env_map[ek] = ev.strip()
        refs = 0
        def_n = 0
        resolved_n = 0
        unresolved_n = 0
        unres = set()
        sec_lits = set()
        sec_words = ("SECRET", "PASSWORD", "TOKEN", "API_KEY")
        entries = [x.strip() for x in cs.split("|") if x.strip()]
        if not entries:
            return u.inv(tid, "bad_compose")
        for ent in entries:
            parts = ent.split(";", 1)
            if len(parts) != 2 or "=" not in parts[1]:
                return u.inv(tid, "bad_compose")
            svc = parts[0].strip()
            k, v = parts[1].split("=", 1)
            k, v = k.strip(), v.strip()
            if not svc or not k:
                return u.inv(tid, "bad_compose")
            has_ref = False
            i = 0
            while True:
                a = v.find("${", i)
                if a == -1:
                    break
                b = v.find("}", a + 2)
                if b == -1:
                    return u.inv(tid, "bad_compose")
                expr = v[a + 2:b]
                i = b + 1
                has_ref = True
                refs += 1
                if ":-" in expr:
                    vn = expr.split(":-", 1)[0].strip()
                    def_n += 1
                    if not vn:
                        return u.inv(tid, "bad_compose")
                    resolved_n += 1
                else:
                    vn = expr.strip()
                    if not vn:
                        return u.inv(tid, "bad_compose")
                    if vn not in env_map or env_map[vn] == "":
                        unres.add(vn)
                        unresolved_n += 1
                    else:
                        resolved_n += 1
            if not has_ref and v and any(sw in k.upper() for sw in sec_words):
                sec_lits.add(k)
        ul = sorted(unres)
        sl = sorted(sec_lits)
        bps = 10000 if refs == 0 else u.div_he(max(0, resolved_n) * 10000, refs)
        return {
            "task_id": tid,
            "status": "valid",
            "refs_n": refs,
            "def_n": def_n,
            "unresolved_vars": ul,
            "secret_literals": sl,
            "res_bps": bps,
            "env_ok": unresolved_n == 0 and len(sl) == 0,
        }

    def fn_render_csl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["hcl_policy"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if len(recs) < 2:
            return u.inv(tid, "bad_hcl")
        def_pol = None
        rules_n = 0
        wild_w = 0
        valid_res = {"key_prefix", "service", "service_prefix", "node", "agent"}
        valid_pol = {"read", "write", "deny", "list"}
        for r in recs:
            if r.startswith("default="):
                dp = r.split("=", 1)[1].strip()
                if dp not in ("deny", "allow") or def_pol is not None:
                    return u.inv(tid, "bad_hcl")
                def_pol = dp
                continue
            parts = [p.strip() for p in r.split(";")]
            if len(parts) != 2 or "=" not in parts[0] or not parts[1].startswith("policy="):
                return u.inv(tid, "bad_hcl")
            rkind, rscope = parts[0].split("=", 1)
            rkind, rscope = rkind.strip(), rscope.strip()
            pol = parts[1].split("=", 1)[1].strip()
            if rkind not in valid_res or pol not in valid_pol:
                return u.inv(tid, "bad_hcl")
            rules_n += 1
            if pol == "write" and rscope in ("*", ""):
                wild_w += 1
        if def_pol is None or rules_n == 0:
            return u.inv(tid, "bad_hcl")
        scoped = rules_n - wild_w
        sb = u.div_he(scoped * 10000, rules_n)
        deny_d = def_pol == "deny"
        return {
            "task_id": tid,
            "status": "valid",
            "rules_n": rules_n,
            "scoped_n": scoped,
            "wild_w": wild_w,
            "deny_default": deny_d,
            "scope_bps": sb,
            "acl_ok": wild_w == 0 and deny_d,
        }

    def fn_render_ctd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["toml_cfg"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        ver = None
        syscg = None
        mirrors = []
        for seg in raw.split("|"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_toml")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if k == "version":
                ver = u.csv_int(v, 1, 3)
                if ver is None:
                    return u.inv(tid, "bad_toml")
            elif k == "SystemdCgroup":
                syscg = u.csv_bool(v)
                if syscg is None:
                    return u.inv(tid, "bad_toml")
            elif k == "mirror":
                if not (v.startswith("https://") or v.startswith("http://")):
                    return u.inv(tid, "bad_toml")
                mirrors.append(v)
            else:
                return u.inv(tid, "bad_toml")
        if ver is None or syscg is None or not mirrors:
            return u.inv(tid, "bad_toml")
        insec = sorted(m for m in mirrors if not m.startswith("https://"))
        mn = len(mirrors)
        tb = u.div_he((mn - len(insec)) * 10000, mn)
        return {
            "task_id": tid,
            "status": "valid",
            "version": ver,
            "systemd_cgroup": syscg,
            "mir_n": mn,
            "insec_mirrors": insec,
            "tls_bps": tb,
            "ctd_ok": len(insec) == 0 and syscg and ver >= 2,
        }

    def fn_render_dgr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["pipeline_spec"], 1600)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = raw.split("|")
        if not (1 <= len(recs) <= 20):
            return u.inv(tid, "bad_spec")
        def _ok_id(s):
            return 1 <= len(s) <= 32 and s.isascii() and all(c.islower() or ("0" <= c <= "9") or c in "_-" for c in s)
        def _ok_key(s):
            return 1 <= len(s) <= 48 and s.isascii() and all(c.isalnum() or c == "_" for c in s)
        def _ok_path(p):
            return 1 <= len(p) <= 80 and p.startswith("/") and ".." not in p and all(c.isascii() and not c.isspace() for c in p)
        sens_words = ("SECRET", "TOKEN", "PASSWORD", "API_KEY", "PRIVATE_KEY")
        steps = set()
        ops = []
        for rec in recs:
            parts = [p.strip() for p in rec.split(":")]
            kind = parts[0]
            if kind == "step" and len(parts) == 2:
                sn = parts[1]
                if not _ok_id(sn) or sn in steps:
                    return u.inv(tid, "bad_spec")
                steps.add(sn)
            elif kind in ("secret_mount", "env_secret", "env_plain", "cache"):
                ops.append(parts)
            else:
                return u.inv(tid, "bad_spec")
        if not steps:
            return u.inv(tid, "bad_spec")
        sec_m = 0
        env_s = 0
        cache_n = 0
        cache_paths = set()
        dup_cache = False
        for parts in ops:
            kind = parts[0]
            if kind == "secret_mount" and len(parts) == 4:
                st, ky, pt = parts[1], parts[2], parts[3]
                if st not in steps or not _ok_key(ky) or not _ok_path(pt):
                    return u.inv(tid, "bad_spec")
                sec_m += 1
            elif kind == "env_secret" and len(parts) == 3:
                st, ky = parts[1], parts[2]
                if st not in steps or not _ok_key(ky):
                    return u.inv(tid, "bad_spec")
                env_s += 1
            elif kind == "env_plain" and len(parts) == 3 and "=" in parts[2]:
                st = parts[1]
                ky, val = parts[2].split("=", 1)
                ky, val = ky.strip(), val.strip()
                if st not in steps or not _ok_key(ky) or not val:
                    return u.inv(tid, "bad_spec")
                ku = ky.upper()
                if any(w in ku for w in sens_words):
                    env_s += 1
            elif kind == "cache" and len(parts) == 4:
                st, vn, pt = parts[1], parts[2], parts[3]
                if st not in steps or not _ok_id(vn) or not _ok_path(pt):
                    return u.inv(tid, "bad_spec")
                cache_n += 1
                if (st, pt) in cache_paths:
                    dup_cache = True
                cache_paths.add((st, pt))
            else:
                return u.inv(tid, "bad_spec")
        findings = []
        if env_s > 0:
            findings.append("env_sec")
        if cache_n == 0:
            findings.append("no_cache")
        if dup_cache:
            findings.append("dup_cache")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "step_count": len(steps),
            "mounted_secrets": sec_m,
            "env_secrets": env_s,
            "cache_volumes": cache_n,
            "findings": findings,
            "dag_ok": len(findings) == 0,
        }

    RENDER_FNS = {
        "sec-codecov-yaml-lint": fn_render_ccv,
        "sec-compose-env-interpolation": fn_render_cen,
        "sec-consul-acl-hcl-lint": fn_render_csl,
        "sec-containerd-config-toml": fn_render_ctd,
        "sec-dagger-ci-pipeline-lint": fn_render_dgr,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "df_ino": "sec-df-inode-exhaust-audit",
        "dkr_dmn": "sec-docker-daemon-json-lint",
        "reg_gcp": "sec-docker-registry-gc-plan",
        "dkf_csh": "sec-dockerfile-layer-cache",
        "dkf_mst": "sec-dockerfile-multistage",
    }

    def fn_render_dfi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["blk_tot"], 100, 100000000)
        bu = u.int_in(d["blk_use"], 0, 100000000)
        it = u.int_in(d["ino_tot"], 100, 100000000)
        iu = u.int_in(d["ino_use"], 0, 100000000)
        if None in (bt, bu, it, iu) or bu > bt or iu > it:
            return u.inv(tid, "bad_input")
        bb = u.div_he(bu * 10000, bt)
        ib = u.div_he(iu * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "blk_bps": bb,
            "ino_bps": ib,
            "alert": bb >= 8500 or ib >= 8500,
        }

    def fn_render_dkd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["daemon_json"], 2000)
        if raw is None:
            return u.inv(tid, "bad_input")
        try:
            cfg = u.loads(raw)
        except Exception:
            return u.inv(tid, "bad_json")
        if type(cfg) is not dict or not cfg:
            return u.inv(tid, "bad_json")
        findings = []
        drv = cfg.get("log-driver", "json-file")
        if type(drv) is not str:
            return u.inv(tid, "bad_json")
        if drv not in ("json-file", "local", "journald", "syslog"):
            findings.append("bad_drv")
        lopts = cfg.get("log-opts")
        log_cap = 0
        if lopts is not None:
            if type(lopts) is not dict:
                return u.inv(tid, "bad_json")
            ms_s = lopts.get("max-size")
            mf_s = lopts.get("max-file")
            sz_mb = None
            if ms_s is not None:
                if type(ms_s) is not str or len(ms_s) < 2 or len(ms_s) > 12:
                    return u.inv(tid, "bad_json")
                unit = ms_s[-1].lower()
                num_s = ms_s[:-1]
                if unit not in ("k", "m", "g") or not u.digits(num_s):
                    return u.inv(tid, "bad_json")
                nv = int(num_s)
                if not (1 <= nv <= 1048576):
                    return u.inv(tid, "bad_json")
                sz_mb = ((nv + 1023) // 1024) if unit == "k" else (nv if unit == "m" else nv * 1024)
            mf_v = None
            if mf_s is not None:
                if type(mf_s) is not str or not u.digits(mf_s) or len(mf_s) > 4:
                    return u.inv(tid, "bad_json")
                mf_v = int(mf_s)
                if not (1 <= mf_v <= 100):
                    return u.inv(tid, "bad_json")
            if sz_mb is not None and mf_v is not None:
                log_cap = sz_mb * mf_v
        if log_cap == 0:
            findings.append("no_logcap")
        elif log_cap > 500:
            findings.append("over_500m")
        lr = cfg.get("live-restore")
        if lr is not None and type(lr) is not bool:
            return u.inv(tid, "bad_json")
        live_r = (lr is True)
        if not live_r:
            findings.append("no_liver")
        bip = cfg.get("bip")
        bip_ok = False
        if bip is None:
            findings.append("no_bip")
        else:
            if type(bip) is not str or "/" not in bip or bip.count("/") != 1:
                return u.inv(tid, "bad_json")
            ip_s, pfx_s = bip.split("/", 1)
            octs = ip_s.split(".")
            if len(octs) != 4 or not u.digits(pfx_s) or len(pfx_s) > 2:
                return u.inv(tid, "bad_json")
            if any((not u.digits(o) or len(o) > 3 or (len(o) > 1 and o[0] == "0") or int(o) > 255) for o in octs):
                return u.inv(tid, "bad_json")
            pfx = int(pfx_s)
            if not (0 <= pfx <= 32):
                return u.inv(tid, "bad_json")
            o0, o1 = int(octs[0]), int(octs[1])
            priv = (o0 == 10) or (o0 == 172 and 16 <= o1 <= 31) or (o0 == 192 and o1 == 168)
            if priv and 16 <= pfx <= 28:
                bip_ok = True
            else:
                findings.append("bad_bip")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "log_cap_mb": log_cap,
            "live_restore": live_r,
            "bip_valid": bip_ok,
            "findings": findings,
            "dmn_ok": len(findings) == 0,
        }

    def fn_render_rgc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tags_n"], 1, 50000)
        kn = u.int_in(d["keep_n"], 1, 50000)
        am = u.int_in(d["avg_mb"], 1, 50000)
        md = u.int_in(d["min_d"], 1, 365)
        if None in (tn, kn, am, md):
            return u.inv(tid, "bad_input")
        prn = max(0, tn - kn)
        rec_mb = prn * am
        return {
            "task_id": tid,
            "status": "valid",
            "prune_n": prn,
            "recl_mb": rec_mb,
            "has_gc": prn > 0,
        }

    def fn_render_dlc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["dockerfile"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines or not lines[0].upper().startswith("FROM "):
            return u.inv(tid, "bad_dockerfile")
        copy_all_idx = -1
        dep_run_idx = -1
        apt_upd_idx = -1
        apt_inst_idx = -1
        dep_markers = ("pip install", "npm ci", "npm install", "go mod", "cargo fetch")
        for idx, ln in enumerate(lines):
            up = ln.upper()
            lo = ln.lower()
            if (up.startswith("COPY . ") or up.startswith("ADD . ")) and copy_all_idx == -1:
                copy_all_idx = idx
            if up.startswith("RUN ") and any(m in lo for m in dep_markers):
                dep_run_idx = idx
            if up.startswith("RUN ") and "apt-get update" in lo and "apt-get install" not in lo:
                apt_upd_idx = idx
            if up.startswith("RUN ") and "apt-get install" in lo and "apt-get update" not in lo:
                apt_inst_idx = idx
        findings = []
        if copy_all_idx != -1 and dep_run_idx != -1 and copy_all_idx < dep_run_idx:
            findings.append("copy_before_deps")
        if apt_upd_idx != -1 and apt_inst_idx != -1 and apt_upd_idx < apt_inst_idx:
            findings.append("split_apt_update")
        opt_order = list(range(len(lines)))
        if "copy_before_deps" in findings:
            mv_i = opt_order.pop(copy_all_idx)
            opt_order.insert(dep_run_idx, mv_i)
        return {
            "task_id": tid,
            "status": "valid",
            "step_count": len(lines),
            "findings": sorted(findings),
            "optimized_order": opt_order,
            "cache_ok": len(findings) == 0,
        }

    def fn_render_dms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["dockerfile"], 220)
        rbase = u.str_id(d["runtime_base"], 80)
        if raw is None or rbase is None or " " in rbase:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines or not lines[0].upper().startswith("FROM "):
            return u.inv(tid, "bad_dockerfile")
        from_lines = [ln for ln in lines if ln.upper().startswith("FROM ")]
        stages = len(from_lines)
        base_img = from_lines[0].split()[1]
        if stages >= 2:
            return {
                "task_id": tid,
                "status": "valid",
                "orig_stages": stages,
                "new_stages": stages,
                "builder_base": base_img,
                "added_from": "",
                "copy_from_cmd": "",
                "patched_step_count": len(lines),
                "ms_ok": True,
            }
        return {
            "task_id": tid,
            "status": "valid",
            "orig_stages": 1,
            "new_stages": 2,
            "builder_base": base_img,
            "added_from": f"FROM {rbase}",
            "copy_from_cmd": "COPY --from=builder /app /app",
            "patched_step_count": len(lines) + 2,
            "ms_ok": True,
        }

    RENDER_FNS = {
        "sec-df-inode-exhaust-audit": fn_render_dfi,
        "sec-docker-daemon-json-lint": fn_render_dkd,
        "sec-docker-registry-gc-plan": fn_render_rgc,
        "sec-dockerfile-layer-cache": fn_render_dlc,
        "sec-dockerfile-multistage": fn_render_dms,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "dkr_ign": "sec-dockerignore-coverage",
        "gha_reu": "sec-gha-reusable-workflow",
        "gl_dag": "sec-gitlab-ci-dag-needs",
        "gor_yml": "sec-goreleaser-yaml-lint",
        "grb_cmd": "sec-grub-kernel-cmdline",
    }

    def fn_render_dig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rm = u.int_in(d["repo_mb"], 1, 100000)
        cm = u.int_in(d["ctx_mb"], 1, 100000)
        sl = u.int_in(d["sec_lk"], 0, 1000)
        gl = u.int_in(d["git_lk"], 0, 100)
        if None in (rm, cm, sl, gl) or cm > rm:
            return u.inv(tid, "bad_input")
        sav = rm - cm
        sb = u.div_he(sav * 10000, rm)
        return {
            "task_id": tid,
            "status": "valid",
            "ign_mb": sav,
            "ign_bps": sb,
            "ctx_safe": sl == 0 and gl == 0,
        }

    def fn_render_ghr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ri = u.int_in(d["req_in"], 1, 200)
        pi = u.int_in(d["pass_in"], 0, 200)
        rs = u.int_in(d["req_sec"], 0, 200)
        ps = u.int_in(d["pass_sec"], 0, 200)
        if None in (ri, pi, rs, ps) or pi > ri or ps > rs:
            return u.inv(tid, "bad_input")
        mi = ri - pi
        ms = rs - ps
        return {
            "task_id": tid,
            "status": "valid",
            "miss_in": mi,
            "miss_sec": ms,
            "par_ok": mi == 0 and ms == 0,
        }

    def fn_render_gld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["ci_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if len(recs) < 2 or not recs[0].startswith("stages="):
            return u.inv(tid, "bad_ci")
        stages = [s.strip() for s in recs[0].split("=", 1)[1].split(",") if s.strip()]
        if not stages:
            return u.inv(tid, "bad_ci")
        stage_set = set(stages)
        jobs = {}
        for r in recs[1:]:
            kv = {}
            for pair in r.split(";"):
                if "=" not in pair:
                    return u.inv(tid, "bad_ci")
                k, v = pair.split("=", 1)
                k = k.strip()
                if not k:
                    return u.inv(tid, "bad_ci")
                kv[k] = v.strip()
            jname = kv.get("job", "")
            st = kv.get("stage", "")
            if not jname or jname in jobs or not st:
                return u.inv(tid, "bad_ci")
            needs = [n.strip() for n in kv.get("needs", "").split(",") if n.strip()]
            jobs[jname] = (st, needs)
        if not jobs:
            return u.inv(tid, "bad_ci")
        bad_stage = sorted(j for j, (st, _) in jobs.items() if st not in stage_set)
        miss_needs = sorted({n for _, (_, ns) in jobs.items() for n in ns if n not in jobs})
        indeg = {j: 0 for j in jobs}
        adj = {j: [] for j in jobs}
        edges = 0
        for j, (_, ns) in jobs.items():
            for n in ns:
                if n in jobs:
                    adj[n].append(j)
                    indeg[j] += 1
                    edges += 1
        q = [j for j, deg in indeg.items() if deg == 0]
        visited = 0
        while q:
            cur = q.pop()
            visited += 1
            for nxt in adj[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    q.append(nxt)
        cyc_jobs = sorted(j for j, deg in indeg.items() if deg > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "job_count": len(jobs),
            "edge_count": edges,
            "cycle_jobs": cyc_jobs,
            "missing_needs": miss_needs,
            "bad_stage_jobs": bad_stage,
            "dag_ok": len(cyc_jobs) == 0 and len(miss_needs) == 0 and len(bad_stage) == 0,
        }

    def fn_render_gor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["goreleaser_yml"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split("|"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_yaml")
            k, v = s.split("=", 1)
            k = k.strip()
            if not k:
                return u.inv(tid, "bad_yaml")
            kv[k] = v.strip()
        if not all(k in kv for k in ("goos", "goarch", "checksum", "ldflags")):
            return u.inv(tid, "bad_yaml")
        valid_os = {"linux", "darwin", "windows"}
        valid_ar = {"amd64", "arm64", "386"}
        oses = sorted({x.strip() for x in kv["goos"].split(",") if x.strip()})
        archs = sorted({x.strip() for x in kv["goarch"].split(",") if x.strip()})
        if not oses or not archs or any(x not in valid_os for x in oses) or any(x not in valid_ar for x in archs):
            return u.inv(tid, "bad_yaml")
        chk = kv["checksum"]
        if chk not in ("sha256", "sha512", "md5", "none"):
            return u.inv(tid, "bad_yaml")
        ld_toks = set(kv["ldflags"].split())
        bins = len(oses) * len(archs)
        chk_ok = chk in ("sha256", "sha512")
        ld_ok = ("-s" in ld_toks) and ("-w" in ld_toks)
        return {
            "task_id": tid,
            "status": "valid",
            "bin_cnt": bins,
            "chk_ok": chk_ok,
            "ld_ok": ld_ok,
            "rel_ok": chk_ok and ld_ok and bins >= 2,
        }

    def fn_render_grb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["grub_cmdline"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        toks = [t for t in raw.split() if t]
        if not toks:
            return u.inv(tid, "bad_cmdline")
        bad_mit_toks = {"mitigations=off", "nospectre_v1", "nospectre_v2", "nopti", "mds=off"}
        counts = {}
        mit_off = []
        iommu = False
        for t in toks:
            if any(c in t for c in (";", "|", "`", "$")):
                return u.inv(tid, "bad_cmdline")
            key = t.split("=", 1)[0]
            counts[key] = counts.get(key, 0) + 1
            if t in bad_mit_toks:
                mit_off.append(t)
            if t in ("intel_iommu=on", "amd_iommu=on"):
                iommu = True
        dups = sorted(k for k, c in counts.items() if c > 1)
        mit_l = sorted(set(mit_off))
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_prm": len(counts),
            "dup_params": dups,
            "mit_off": mit_l,
            "iommu_on": iommu,
            "grub_ok": len(dups) == 0 and len(mit_l) == 0,
        }

    RENDER_FNS = {
        "sec-dockerignore-coverage": fn_render_dig,
        "sec-gha-reusable-workflow": fn_render_ghr,
        "sec-gitlab-ci-dag-needs": fn_render_gld,
        "sec-goreleaser-yaml-lint": fn_render_gor,
        "sec-grub-kernel-cmdline": fn_render_grb,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "hap_stk": "sec-haproxy-sticktable-calc",
        "oom_pln": "sec-linux-oom-score-plan",
        "lok_lql": "sec-loki-logql-alert-lint",
        "fd_leak": "sec-lsof-fd-leak-triage",
        "lvm_ext": "sec-lvm-lvextend-plan",
    }

    def fn_render_hap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tl = u.str_id(d["table_line"], 400)
        rps = u.int_in(d["peak_ip_rps"], 1, 1000000)
        rm = u.int_in(d["ram_budget_mb"], 1, 500000)
        if None in (tl, rps, rm):
            return u.inv(tid, "bad_input")
        toks = tl.split()
        if len(toks) != 9 or toks[0] != "stick-table":
            return u.inv(tid, "bad_cfg")
        clauses = {}
        for idx in range(1, 9, 2):
            ck, cv = toks[idx], toks[idx + 1]
            if ck in clauses:
                return u.inv(tid, "bad_cfg")
            clauses[ck] = cv
        if set(clauses.keys()) != {"type", "size", "expire", "store"}:
            return u.inv(tid, "bad_cfg")
        key_sz = {"ip": 4, "ipv6": 16, "integer": 4, "string": 32}
        if clauses["type"] not in key_sz:
            return u.inv(tid, "bad_cfg")
        sz_s = clauses["size"].lower()
        if sz_s.endswith("k") and u.digits(sz_s[:-1]) and len(sz_s) <= 8:
            cfg_ent = int(sz_s[:-1]) * 1024
        elif sz_s.endswith("m") and u.digits(sz_s[:-1]) and len(sz_s) <= 5:
            cfg_ent = int(sz_s[:-1]) * 1048576
        elif u.digits(sz_s) and len(sz_s) <= 9:
            cfg_ent = int(sz_s)
        else:
            return u.inv(tid, "bad_cfg")
        if not (1 <= cfg_ent <= 50000000):
            return u.inv(tid, "bad_cfg")
        ex_s = clauses["expire"].lower()
        if len(ex_s) < 2 or ex_s[-1] not in ("s", "m", "h", "d") or not u.digits(ex_s[:-1]) or len(ex_s) > 8:
            return u.inv(tid, "bad_cfg")
        ex_mult = {"s": 1, "m": 60, "h": 3600, "d": 86400}[ex_s[-1]]
        exp_sec = int(ex_s[:-1]) * ex_mult
        if not (1 <= exp_sec <= 604800):
            return u.inv(tid, "bad_cfg")
        fixed_st = {
            "conn_cnt": 4, "conn_cur": 4, "http_req_cnt": 4, "http_err_cnt": 4,
            "gpc0": 4, "gpc1": 4, "bytes_in_cnt": 8, "bytes_out_cnt": 8,
            "server_id": 4, "server_key": 8,
        }
        rate_st = {"conn_rate", "http_req_rate", "http_err_rate"}
        seen_st = set()
        st_bytes = 0
        for item in clauses["store"].split(","):
            if not item:
                return u.inv(tid, "bad_cfg")
            if "(" in item:
                if not item.endswith(")"):
                    return u.inv(tid, "bad_cfg")
                nm, win = item[:-1].split("(", 1)
                if nm not in rate_st or nm in seen_st or len(win) < 2 or win[-1].lower() not in ("s", "m", "h") or not u.digits(win[:-1]) or int(win[:-1]) < 1:
                    return u.inv(tid, "bad_cfg")
                seen_st.add(nm)
                st_bytes += 12
            else:
                if item not in fixed_st or item in seen_st:
                    return u.inv(tid, "bad_cfg")
                seen_st.add(item)
                st_bytes += fixed_st[item]
        ent_b = 56 + key_sz[clauses["type"]] + st_bytes
        need_ent = rps * exp_sec
        tbl_mb = u.div_he(cfg_ent * ent_b, 1048576)
        sz_ok = cfg_ent >= need_ent
        rm_ok = tbl_mb <= rm
        return {
            "task_id": tid,
            "status": "valid",
            "entry_bytes": ent_b,
            "expire_sec": exp_sec,
            "config_entries": cfg_ent,
            "needed_entries": need_ent,
            "table_mb": tbl_mb,
            "size_ok": sz_ok,
            "ram_ok": rm_ok,
            "calc_ok": sz_ok and rm_ok,
        }

    def fn_render_oom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["svc_table"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        targets = {"critical": -900, "core": -500, "app": 0, "batch": 500}
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_table")
        seen = set()
        dropins = []
        changed = 0
        unprot_c = 0
        for r in recs:
            cols = [c.strip() for c in r.split(";")]
            if len(cols) != 3:
                return u.inv(tid, "bad_table")
            unit, tier, cur_s = cols
            cur = u.csv_int(cur_s, -1000, 1000)
            if not unit or unit in seen or tier not in targets or cur is None:
                return u.inv(tid, "bad_table")
            seen.add(unit)
            tgt = targets[tier]
            if cur != tgt:
                changed += 1
            if tier == "critical" and cur > -500:
                unprot_c += 1
            dropins.append(f"{unit}.service.d/oom.conf=OOMScoreAdjust={tgt}")
        return {
            "task_id": tid,
            "status": "valid",
            "svc_count": len(seen),
            "changed_cnt": changed,
            "unprot_crit": unprot_c,
            "dropins": dropins,
            "oom_ok": changed == 0 and unprot_c == 0,
        }

    def fn_render_lok(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["rules_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_rule")
        sel_ok = 0
        prs_ok = 0
        sev_ok = 0
        parsers = ("~json", "~logfmt", "~pattern", "~regexp")
        for r in recs:
            cols = [c.strip() for c in r.split(";")]
            if len(cols) != 3 or not cols[0] or not cols[1] or not cols[2]:
                return u.inv(tid, "bad_rule")
            _, expr, sev = cols
            lb = expr.find("{")
            rb = expr.find("}", lb + 1) if lb != -1 else -1
            if lb == 0 and rb > 1 and "=" in expr[1:rb]:
                sel_ok += 1
            if any(p in expr for p in parsers):
                prs_ok += 1
            if sev in ("critical", "warning", "info"):
                sev_ok += 1
        rn = len(recs)
        errs = (rn - sel_ok) + (rn - prs_ok) + (rn - sev_ok)
        sb = u.div_he(sel_ok * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "rules_n": rn,
            "sel_ok": sel_ok,
            "prs_ok": prs_ok,
            "sev_ok": sev_ok,
            "lint_err": errs,
            "sel_bps": sb,
            "loki_ok": errs == 0,
        }

    def fn_render_fdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        of = u.int_in(d["open_fd"], 1, 1000000)
        lf = u.int_in(d["lim_fd"], 64, 10000000)
        di = u.int_in(d["del_ino"], 0, 100000)
        sc = u.int_in(d["sock_cw"], 0, 100000)
        if None in (of, lf, di, sc):
            return u.inv(tid, "bad_input")
        ub = u.div_he(of * 10000, lf)
        rem = max(0, lf - of)
        return {
            "task_id": tid,
            "status": "valid",
            "fd_bps": ub,
            "fd_rem": rem,
            "leak_flag": ub >= 8000 or di > 0 or sc > 100,
        }

    def fn_render_lvm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vf = u.int_in(d["vg_free"], 0, 10000000)
        re = u.int_in(d["req_ext"], 1, 10000000)
        em = u.int_in(d["ext_mb"], 1, 1024)
        rs = u.int_in(d["res_ext"], 0, 100000)
        if None in (vf, re, em, rs):
            return u.inv(tid, "bad_input")
        avl = max(0, vf - rs)
        add_mb = re * em
        return {
            "task_id": tid,
            "status": "valid",
            "avail_ext": avl,
            "add_mb": add_mb,
            "ext_ok": re <= avl,
        }

    RENDER_FNS = {
        "sec-haproxy-sticktable-calc": fn_render_hap,
        "sec-linux-oom-score-plan": fn_render_oom,
        "sec-loki-logql-alert-lint": fn_render_lok,
        "sec-lsof-fd-leak-triage": fn_render_fdl,
        "sec-lvm-lvextend-plan": fn_render_lvm,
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
