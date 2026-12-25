#!/usr/bin/env python3
"""Clean-room independent verifier for sec-codecov-yaml-lint."""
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

    def fn_check_ccv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["codecov_yml"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        cfg = {}
        for item in txt.split("|"):
            p = item.strip()
            if not p:
                continue
            eq = p.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_yaml")
            k = p[:eq].strip()
            if not k:
                return u.inv(tid, "bad_yaml")
            cfg[k] = p[eq + 1:].strip()
        if not all(k in cfg for k in ("target", "threshold", "coverage", "ignore")):
            return u.inv(tid, "bad_yaml")
        t_s, h_s, c_s = cfg["target"], cfg["threshold"], cfg["coverage"]
        if not (t_s.endswith("%") and h_s.endswith("%") and c_s.endswith("%")):
            return u.inv(tid, "bad_yaml")
        t = u.csv_int(t_s[:-1], 10, 100)
        h = u.csv_int(h_s[:-1], 0, 20)
        c = u.csv_int(c_s[:-1], 0, 100)
        if any(v is None for v in (t, h, c)):
            return u.inv(tid, "bad_yaml")
        globs = [g.strip() for g in cfg["ignore"].split(",") if g.strip()]
        if not globs:
            return u.inv(tid, "bad_yaml")
        wi = sum(1 for g in globs if g in ("*", "**", "**/*"))
        tb, hb, cb = t * 100, h * 100, c * 100
        min_b = tb - hb if tb > hb else 0
        diff = cb - min_b
        return {
            "task_id": tid,
            "status": "valid",
            "floor_bps": min_b,
            "marg_bps": diff,
            "ign_n": len(globs),
            "wild_ign": wi,
            "cov_pass": (cb >= min_b) and (hb <= 500) and (wi == 0),
        }

    def fn_check_cen(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cmp_s = u.str_id(d["compose_spec"], 220)
        env_s = u.str_id(d["env_file"], 220)
        if cmp_s is None or env_s is None:
            return u.inv(tid, "bad_input")
        env = {}
        for seg in env_s.split("|"):
            s = seg.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_env")
            ek = s[:eq].strip()
            if not ek:
                return u.inv(tid, "bad_env")
            env[ek] = s[eq + 1:].strip()
        rows = [r.strip() for r in cmp_s.split("|") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_compose")
        rn = dn = 0
        resolved_n = 0
        unresolved_n = 0
        miss_v = set()
        hard_s = set()
        for row in rows:
            sc = row.find(";")
            if sc <= 0:
                return u.inv(tid, "bad_compose")
            if not row[:sc].strip():
                return u.inv(tid, "bad_compose")
            assign = row[sc + 1:]
            eq = assign.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_compose")
            key = assign[:eq].strip()
            if not key:
                return u.inv(tid, "bad_compose")
            val = assign[eq + 1:].strip()
            pos = 0
            seen_interp = False
            while pos < len(val):
                s = val.find("${", pos)
                if s < 0:
                    break
                e = val.find("}", s + 2)
                if e < 0:
                    return u.inv(tid, "bad_compose")
                body = val[s + 2:e]
                seen_interp = True
                rn += 1
                if ":-" in body:
                    nm = body[:body.find(":-")].strip()
                    if not nm:
                        return u.inv(tid, "bad_compose")
                    dn += 1
                    resolved_n += 1
                else:
                    nm = body.strip()
                    if not nm:
                        return u.inv(tid, "bad_compose")
                    if not env.get(nm):
                        miss_v.add(nm)
                        unresolved_n += 1
                    else:
                        resolved_n += 1
                pos = e + 1
            ku = key.upper()
            if (not seen_interp) and val and ("SECRET" in ku or "PASSWORD" in ku or "TOKEN" in ku or "API_KEY" in ku):
                hard_s.add(key)
        ul = sorted(miss_v)
        sl = sorted(hard_s)
        rate = 10000 if rn == 0 else u.div_he(max(0, resolved_n) * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "refs_n": rn,
            "def_n": dn,
            "unresolved_vars": ul,
            "secret_literals": sl,
            "res_bps": rate,
            "env_ok": unresolved_n == 0 and (not sl),
        }

    def fn_check_csl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        hcl = u.str_id(d["hcl_policy"], 220)
        if hcl is None:
            return u.inv(tid, "bad_input")
        lines = [x.strip() for x in hcl.split("|") if x.strip()]
        if len(lines) < 2:
            return u.inv(tid, "bad_hcl")
        dpol = ""
        rn = ww = 0
        res_ok = frozenset(["key_prefix", "service", "service_prefix", "node", "agent"])
        pol_ok = frozenset(["read", "write", "deny", "list"])
        for ln in lines:
            if ln.startswith("default="):
                v = ln[8:].strip()
                if dpol or v not in ("deny", "allow"):
                    return u.inv(tid, "bad_hcl")
                dpol = v
            else:
                p = ln.split(";")
                if len(p) != 2 or "=" not in p[0] or not p[1].strip().startswith("policy="):
                    return u.inv(tid, "bad_hcl")
                rk, rs = p[0].split("=", 1)
                rk, rs = rk.strip(), rs.strip()
                pv = p[1].strip()[7:].strip()
                if rk not in res_ok or pv not in pol_ok:
                    return u.inv(tid, "bad_hcl")
                rn += 1
                if pv == "write" and (rs == "*" or rs == ""):
                    ww += 1
        if not dpol or rn == 0:
            return u.inv(tid, "bad_hcl")
        safe = rn - ww
        q, r = divmod(safe * 10000, rn)
        rate = q + 1 if 2 * r > rn or (2 * r == rn and (q & 1)) else q
        dd = dpol == "deny"
        return {
            "task_id": tid,
            "status": "valid",
            "rules_n": rn,
            "scoped_n": safe,
            "wild_w": ww,
            "deny_default": dd,
            "scope_bps": rate,
            "acl_ok": (ww == 0) and dd,
        }

    def fn_check_ctd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cfg = u.str_id(d["toml_cfg"], 220)
        if cfg is None:
            return u.inv(tid, "bad_input")
        vno = None
        cg = None
        mirs = []
        for ln in cfg.split("|"):
            s = ln.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_toml")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if k == "version":
                vno = u.csv_int(v, 1, 3)
                if vno is None:
                    return u.inv(tid, "bad_toml")
            elif k == "SystemdCgroup":
                cg = u.csv_bool(v)
                if cg is None:
                    return u.inv(tid, "bad_toml")
            elif k == "mirror":
                if not (v.startswith("https://") or v.startswith("http://")):
                    return u.inv(tid, "bad_toml")
                mirs.append(v)
            else:
                return u.inv(tid, "bad_toml")
        if vno is None or cg is None or not mirs:
            return u.inv(tid, "bad_toml")
        bad = sorted(x for x in mirs if x.startswith("http://"))
        n = len(mirs)
        q, r = divmod((n - len(bad)) * 10000, n)
        rate = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "version": vno,
            "systemd_cgroup": cg,
            "mir_n": n,
            "insec_mirrors": bad,
            "tls_bps": rate,
            "ctd_ok": (not bad) and cg and (vno >= 2),
        }

    def fn_check_dgr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        ps = u.str_id(d["pipeline_spec"], 1600)
        if ps is None:
            return u.inv(tid, "bad_input")
        rows = ps.split("|")
        if len(rows) < 1 or len(rows) > 20:
            return u.inv(tid, "bad_spec")
        def ok_slug(s):
            if not s or len(s) > 32:
                return False
            for ch in s:
                if not ch.isascii() or not (ch.islower() or ("0" <= ch <= "9") or ch in "_-"):
                    return False
            return True
        def ok_envk(s):
            if not s or len(s) > 48:
                return False
            for ch in s:
                if not ch.isascii() or not (ch.isalnum() or ch == "_"):
                    return False
            return True
        def ok_abs(p):
            if not p or len(p) > 80 or p[0] != "/" or ".." in p:
                return False
            for ch in p:
                if not ch.isascii() or ch.isspace():
                    return False
            return True
        step_set = set()
        rest = []
        for row in rows:
            cols = [x.strip() for x in row.split(":")]
            tag = cols[0]
            if tag == "step" and len(cols) == 2:
                nm = cols[1]
                if not ok_slug(nm) or nm in step_set:
                    return u.inv(tid, "bad_spec")
                step_set.add(nm)
            elif tag in ("secret_mount", "env_secret", "env_plain", "cache"):
                rest.append(cols)
            else:
                return u.inv(tid, "bad_spec")
        if not step_set:
            return u.inv(tid, "bad_spec")
        n_mnt = 0
        n_env = 0
        n_cch = 0
        c_seen = set()
        has_dup_c = False
        sec_sub = ("SECRET", "TOKEN", "PASSWORD", "API_KEY", "PRIVATE_KEY")
        for cols in rest:
            tag = cols[0]
            if tag == "secret_mount" and len(cols) == 4:
                if cols[1] not in step_set or not ok_envk(cols[2]) or not ok_abs(cols[3]):
                    return u.inv(tid, "bad_spec")
                n_mnt += 1
            elif tag == "env_secret" and len(cols) == 3:
                if cols[1] not in step_set or not ok_envk(cols[2]):
                    return u.inv(tid, "bad_spec")
                n_env += 1
            elif tag == "env_plain" and len(cols) == 3:
                eq = cols[2].find("=")
                if eq <= 0 or cols[1] not in step_set:
                    return u.inv(tid, "bad_spec")
                ek, ev = cols[2][:eq].strip(), cols[2][eq + 1:].strip()
                if not ok_envk(ek) or not ev:
                    return u.inv(tid, "bad_spec")
                upk = ek.upper()
                if any(w in upk for w in sec_sub):
                    n_env += 1
            elif tag == "cache" and len(cols) == 4:
                if cols[1] not in step_set or not ok_slug(cols[2]) or not ok_abs(cols[3]):
                    return u.inv(tid, "bad_spec")
                n_cch += 1
                pair = (cols[1], cols[3])
                if pair in c_seen:
                    has_dup_c = True
                c_seen.add(pair)
            else:
                return u.inv(tid, "bad_spec")
        errs = []
        if n_env > 0:
            errs.append("env_sec")
        if n_cch == 0:
            errs.append("no_cache")
        if has_dup_c:
            errs.append("dup_cache")
        errs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "step_count": len(step_set),
            "mounted_secrets": n_mnt,
            "env_secrets": n_env,
            "cache_volumes": n_cch,
            "findings": errs,
            "dag_ok": not errs,
        }

    CHECK_FNS = {
        "sec-codecov-yaml-lint": fn_check_ccv,
        "sec-compose-env-interpolation": fn_check_cen,
        "sec-consul-acl-hcl-lint": fn_check_csl,
        "sec-containerd-config-toml": fn_check_ctd,
        "sec-dagger-ci-pipeline-lint": fn_check_dgr,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "df_ino": "sec-df-inode-exhaust-audit",
        "dkr_dmn": "sec-docker-daemon-json-lint",
        "reg_gcp": "sec-docker-registry-gc-plan",
        "dkf_csh": "sec-dockerfile-layer-cache",
        "dkf_mst": "sec-dockerfile-multistage",
    }

    def fn_check_dfi(tid, d, u):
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
        b = u.int_in(d["blk_tot"], 100, 100000000)
        u0 = u.int_in(d["blk_use"], 0, 100000000)
        i = u.int_in(d["ino_tot"], 100, 100000000)
        k = u.int_in(d["ino_use"], 0, 100000000)
        if any(v is None for v in (b, u0, i, k)) or u0 > b or k > i:
            return u.inv(tid, "bad_input")
        br = rhe(10000 * u0, b)
        ir = rhe(10000 * k, i)
        res = {"task_id": tid, "status": "valid"}
        res["blk_bps"] = br
        res["ino_bps"] = ir
        res["alert"] = (br >= 8500) or (ir >= 8500)
        return res

    def fn_check_dkd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        j_s = u.str_id(d["daemon_json"], 2000)
        if j_s is None:
            return u.inv(tid, "bad_input")
        try:
            doc = u.loads(j_s)
        except Exception:
            return u.inv(tid, "bad_json")
        if not isinstance(doc, dict) or len(doc) == 0:
            return u.inv(tid, "bad_json")
        errs = set()
        ld = doc.get("log-driver", "json-file")
        if not isinstance(ld, str):
            return u.inv(tid, "bad_json")
        if ld not in ("json-file", "local", "journald", "syslog"):
            errs.add("bad_drv")
        cap_mb = 0
        if "log-opts" in doc and doc["log-opts"] is not None:
            lo = doc["log-opts"]
            if not isinstance(lo, dict):
                return u.inv(tid, "bad_json")
            mb_each = None
            if "max-size" in lo and lo["max-size"] is not None:
                ms = lo["max-size"]
                if not isinstance(ms, str) or len(ms) < 2 or len(ms) > 12:
                    return u.inv(tid, "bad_json")
                un = ms[-1].lower()
                dg = ms[:-1]
                if un not in ("k", "m", "g") or not u.digits(dg):
                    return u.inv(tid, "bad_json")
                q = int(dg)
                if q < 1 or q > 1048576:
                    return u.inv(tid, "bad_json")
                if un == "k":
                    mb_each = (q + 1023) // 1024
                elif un == "m":
                    mb_each = q
                else:
                    mb_each = q * 1024
            cnt_f = None
            if "max-file" in lo and lo["max-file"] is not None:
                mf = lo["max-file"]
                if not isinstance(mf, str) or not u.digits(mf) or len(mf) > 4:
                    return u.inv(tid, "bad_json")
                cnt_f = int(mf)
                if cnt_f < 1 or cnt_f > 100:
                    return u.inv(tid, "bad_json")
            if mb_each is not None and cnt_f is not None:
                cap_mb = mb_each * cnt_f
        if cap_mb == 0:
            errs.add("no_logcap")
        elif cap_mb > 500:
            errs.add("over_500m")
        if "live-restore" in doc and doc["live-restore"] is not None:
            if type(doc["live-restore"]) is not bool:
                return u.inv(tid, "bad_json")
        lr_ok = doc.get("live-restore") is True
        if not lr_ok:
            errs.add("no_liver")
        bip_v = doc.get("bip")
        bip_good = False
        if bip_v is None:
            errs.add("no_bip")
        else:
            if not isinstance(bip_v, str) or bip_v.count("/") != 1:
                return u.inv(tid, "bad_json")
            addr, mask_s = bip_v.split("/", 1)
            quads = addr.split(".")
            if len(quads) != 4 or not u.digits(mask_s) or len(mask_s) > 2:
                return u.inv(tid, "bad_json")
            nums = []
            for q_s in quads:
                if not u.digits(q_s) or len(q_s) > 3 or (len(q_s) > 1 and q_s[0] == "0"):
                    return u.inv(tid, "bad_json")
                qv = int(q_s)
                if qv > 255:
                    return u.inv(tid, "bad_json")
                nums.append(qv)
            mask = int(mask_s)
            if mask > 32:
                return u.inv(tid, "bad_json")
            is_priv = (nums[0] == 10) or (nums[0] == 172 and 16 <= nums[1] <= 31) or (nums[0] == 192 and nums[1] == 168)
            if is_priv and 16 <= mask <= 28:
                bip_good = True
            else:
                errs.add("bad_bip")
        out_f = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "log_cap_mb": cap_mb,
            "live_restore": lr_ok,
            "bip_valid": bip_good,
            "findings": out_f,
            "dmn_ok": not out_f,
        }

    def fn_check_rgc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tags_n"], 1, 50000)
        k = u.int_in(d["keep_n"], 1, 50000)
        a = u.int_in(d["avg_mb"], 1, 50000)
        m = u.int_in(d["min_d"], 1, 365)
        if any(v is None for v in (t, k, a, m)):
            return u.inv(tid, "bad_input")
        del_n = t - k if t > k else 0
        freed = a * del_n
        res = {"task_id": tid, "status": "valid"}
        res["prune_n"] = del_n
        res["recl_mb"] = freed
        res["has_gc"] = t > k
        return res

    def fn_check_dlc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        df = u.str_id(d["dockerfile"], 220)
        if df is None:
            return u.inv(tid, "bad_input")
        insts = [x.strip() for x in df.split("|") if x.strip()]
        if not insts or not insts[0].upper().startswith("FROM "):
            return u.inv(tid, "bad_dockerfile")
        c_pos = d_pos = au_pos = ai_pos = -1
        for i, ins in enumerate(insts):
            u_ins = ins.upper()
            l_ins = ins.lower()
            if c_pos < 0 and (u_ins.startswith("COPY . ") or u_ins.startswith("ADD . ")):
                c_pos = i
            if u_ins.startswith("RUN "):
                if any(k in l_ins for k in ("pip install", "npm ci", "npm install", "go mod", "cargo fetch")):
                    d_pos = i
                if "apt-get update" in l_ins and "apt-get install" not in l_ins:
                    au_pos = i
                if "apt-get install" in l_ins and "apt-get update" not in l_ins:
                    ai_pos = i
        fnd = []
        if 0 <= c_pos < d_pos:
            fnd.append("copy_before_deps")
        if 0 <= au_pos < ai_pos:
            fnd.append("split_apt_update")
        reord = list(range(len(insts)))
        if "copy_before_deps" in fnd:
            reord = reord[:c_pos] + reord[c_pos + 1:d_pos + 1] + [c_pos] + reord[d_pos + 1:]
        return {
            "task_id": tid,
            "status": "valid",
            "step_count": len(insts),
            "findings": sorted(fnd),
            "optimized_order": reord,
            "cache_ok": not fnd,
        }

    def fn_check_dms(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        df = u.str_id(d["dockerfile"], 220)
        rb = u.str_id(d["runtime_base"], 80)
        if df is None or rb is None or " " in rb:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in df.split("|") if r.strip()]
        if not rows or not rows[0].upper().startswith("FROM "):
            return u.inv(tid, "bad_dockerfile")
        st = sum(1 for r in rows if r.upper().startswith("FROM "))
        b_img = rows[0].split()[1]
        if st > 1:
            return {
                "task_id": tid,
                "status": "valid",
                "orig_stages": st,
                "new_stages": st,
                "builder_base": b_img,
                "added_from": "",
                "copy_from_cmd": "",
                "patched_step_count": len(rows),
                "ms_ok": True,
            }
        return {
            "task_id": tid,
            "status": "valid",
            "orig_stages": 1,
            "new_stages": 2,
            "builder_base": b_img,
            "added_from": "FROM " + rb,
            "copy_from_cmd": "COPY --from=builder /app /app",
            "patched_step_count": len(rows) + 2,
            "ms_ok": True,
        }

    CHECK_FNS = {
        "sec-df-inode-exhaust-audit": fn_check_dfi,
        "sec-docker-daemon-json-lint": fn_check_dkd,
        "sec-docker-registry-gc-plan": fn_check_rgc,
        "sec-dockerfile-layer-cache": fn_check_dlc,
        "sec-dockerfile-multistage": fn_check_dms,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "dkr_ign": "sec-dockerignore-coverage",
        "gha_reu": "sec-gha-reusable-workflow",
        "gl_dag": "sec-gitlab-ci-dag-needs",
        "gor_yml": "sec-goreleaser-yaml-lint",
        "grb_cmd": "sec-grub-kernel-cmdline",
    }

    def fn_check_dig(tid, d, u):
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
        r = u.int_in(d["repo_mb"], 1, 100000)
        c = u.int_in(d["ctx_mb"], 1, 100000)
        s = u.int_in(d["sec_lk"], 0, 1000)
        g = u.int_in(d["git_lk"], 0, 100)
        if any(v is None for v in (r, c, s, g)) or c > r:
            return u.inv(tid, "bad_input")
        cut = r - c
        rate = rhe(10000 * cut, r)
        res = {"task_id": tid, "status": "valid"}
        res["ign_mb"] = cut
        res["ign_bps"] = rate
        res["ctx_safe"] = (s == 0) and (g == 0)
        return res

    def fn_check_ghr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_in"], 1, 200)
        p = u.int_in(d["pass_in"], 0, 200)
        s = u.int_in(d["req_sec"], 0, 200)
        k = u.int_in(d["pass_sec"], 0, 200)
        if any(v is None for v in (r, p, s, k)) or p > r or k > s:
            return u.inv(tid, "bad_input")
        gi = r - p
        gs = s - k
        out = {"task_id": tid, "status": "valid"}
        out["miss_in"] = gi
        out["miss_sec"] = gs
        out["par_ok"] = (p == r) and (k == s)
        return out

    def fn_check_gld(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        spec = u.str_id(d["ci_spec"], 220)
        if spec is None:
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in spec.split("|") if p.strip()]
        if len(parts) < 2 or not parts[0].startswith("stages="):
            return u.inv(tid, "bad_ci")
        st_set = {x.strip() for x in parts[0][7:].split(",") if x.strip()}
        if not st_set:
            return u.inv(tid, "bad_ci")
        jmap = {}
        for row in parts[1:]:
            f = {}
            for kv in row.split(";"):
                eq = kv.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_ci")
                fk = kv[:eq].strip()
                if not fk:
                    return u.inv(tid, "bad_ci")
                f[fk] = kv[eq + 1:].strip()
            jn = f.get("job", "")
            js = f.get("stage", "")
            if not jn or jn in jmap or not js:
                return u.inv(tid, "bad_ci")
            nd = [x.strip() for x in f.get("needs", "").split(",") if x.strip()]
            jmap[jn] = (js, nd)
        if not jmap:
            return u.inv(tid, "bad_ci")
        bad_st = sorted(j for j, (s, _) in jmap.items() if s not in st_set)
        unk_nd = sorted({n for _, ns in jmap.values() for n in ns if n not in jmap})
        # Iterative peel of nodes with zero incoming dependencies
        rem = {j: [n for n in ns if n in jmap] for j, (_, ns) in jmap.items()}
        edge_n = sum(len(v) for v in rem.values())
        changed = True
        while changed:
            changed = False
            done = [j for j, ns in rem.items() if not ns]
            if done:
                changed = True
                dset = set(done)
                for j in done:
                    del rem[j]
                for j in rem:
                    rem[j] = [n for n in rem[j] if n not in dset]
        cyc = sorted(rem.keys())
        return {
            "task_id": tid,
            "status": "valid",
            "job_count": len(jmap),
            "edge_count": edge_n,
            "cycle_jobs": cyc,
            "missing_needs": unk_nd,
            "bad_stage_jobs": bad_st,
            "dag_ok": (not cyc) and (not unk_nd) and (not bad_st),
        }

    def fn_check_gor(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["goreleaser_yml"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        cfg = {}
        for ln in txt.split("|"):
            s = ln.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_yaml")
            k = s[:eq].strip()
            if not k:
                return u.inv(tid, "bad_yaml")
            cfg[k] = s[eq + 1:].strip()
        if any(k not in cfg for k in ("goos", "goarch", "checksum", "ldflags")):
            return u.inv(tid, "bad_yaml")
        os_l = {x.strip() for x in cfg["goos"].split(",") if x.strip()}
        ar_l = {x.strip() for x in cfg["goarch"].split(",") if x.strip()}
        if not os_l or not ar_l or not os_l.issubset({"linux", "darwin", "windows"}) or not ar_l.issubset({"amd64", "arm64", "386"}):
            return u.inv(tid, "bad_yaml")
        ck = cfg["checksum"]
        if ck not in ("sha256", "sha512", "md5", "none"):
            return u.inv(tid, "bad_yaml")
        flags = cfg["ldflags"].split()
        tot = len(os_l) * len(ar_l)
        cok = ck in ("sha256", "sha512")
        lok = ("-s" in flags) and ("-w" in flags)
        return {
            "task_id": tid,
            "status": "valid",
            "bin_cnt": tot,
            "chk_ok": cok,
            "ld_ok": lok,
            "rel_ok": cok and lok and (tot >= 2),
        }

    def fn_check_grb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        cmd = u.str_id(d["grub_cmdline"], 220)
        if cmd is None:
            return u.inv(tid, "bad_input")
        args = cmd.split()
        if not args:
            return u.inv(tid, "bad_cmdline")
        dis = frozenset(["mitigations=off", "nospectre_v1", "nospectre_v2", "nopti", "mds=off"])
        seen = set()
        dups = set()
        mits = set()
        iom = False
        for a in args:
            for ch in ";|`$":
                if ch in a:
                    return u.inv(tid, "bad_cmdline")
            k = a[:a.find("=")] if "=" in a else a
            if k in seen:
                dups.add(k)
            seen.add(k)
            if a in dis:
                mits.add(a)
            if a == "intel_iommu=on" or a == "amd_iommu=on":
                iom = True
        dl = sorted(dups)
        ml = sorted(mits)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_prm": len(seen),
            "dup_params": dl,
            "mit_off": ml,
            "iommu_on": iom,
            "grub_ok": (not dl) and (not ml),
        }

    CHECK_FNS = {
        "sec-dockerignore-coverage": fn_check_dig,
        "sec-gha-reusable-workflow": fn_check_ghr,
        "sec-gitlab-ci-dag-needs": fn_check_gld,
        "sec-goreleaser-yaml-lint": fn_check_gor,
        "sec-grub-kernel-cmdline": fn_check_grb,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "hap_stk": "sec-haproxy-sticktable-calc",
        "oom_pln": "sec-linux-oom-score-plan",
        "lok_lql": "sec-loki-logql-alert-lint",
        "fd_leak": "sec-lsof-fd-leak-triage",
        "lvm_ext": "sec-lvm-lvextend-plan",
    }

    def fn_check_hap(tid, d, u):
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
        line = u.str_id(d["table_line"], 400)
        rate = u.int_in(d["peak_ip_rps"], 1, 1000000)
        bud = u.int_in(d["ram_budget_mb"], 1, 500000)
        if line is None or rate is None or bud is None:
            return u.inv(tid, "bad_input")
        ws = line.split()
        if len(ws) != 9 or ws[0] != "stick-table":
            return u.inv(tid, "bad_cfg")
        kv = {}
        for i in (1, 3, 5, 7):
            k_i, v_i = ws[i], ws[i + 1]
            if k_i in kv:
                return u.inv(tid, "bad_cfg")
            kv[k_i] = v_i
        if frozenset(kv.keys()) != frozenset(("type", "size", "expire", "store")):
            return u.inv(tid, "bad_cfg")
        t_bytes = {"ip": 4, "ipv6": 16, "integer": 4, "string": 32}.get(kv["type"])
        if t_bytes is None:
            return u.inv(tid, "bad_cfg")
        sz_tok = kv["size"].lower()
        if sz_tok[-1] == "k" and len(sz_tok) <= 8 and u.digits(sz_tok[:-1]):
            cap_ent = int(sz_tok[:-1]) * 1024
        elif sz_tok[-1] == "m" and len(sz_tok) <= 5 and u.digits(sz_tok[:-1]):
            cap_ent = int(sz_tok[:-1]) * 1048576
        elif len(sz_tok) <= 9 and u.digits(sz_tok):
            cap_ent = int(sz_tok)
        else:
            return u.inv(tid, "bad_cfg")
        if cap_ent < 1 or cap_ent > 50000000:
            return u.inv(tid, "bad_cfg")
        ex_tok = kv["expire"].lower()
        if len(ex_tok) < 2 or len(ex_tok) > 8 or ex_tok[-1] not in ("s", "m", "h", "d") or not u.digits(ex_tok[:-1]):
            return u.inv(tid, "bad_cfg")
        sec = int(ex_tok[:-1]) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[ex_tok[-1]]
        if sec < 1 or sec > 604800:
            return u.inv(tid, "bad_cfg")
        st_fix = {
            "conn_cnt": 4, "conn_cur": 4, "http_req_cnt": 4, "http_err_cnt": 4,
            "gpc0": 4, "gpc1": 4, "bytes_in_cnt": 8, "bytes_out_cnt": 8,
            "server_id": 4, "server_key": 8,
        }
        st_rt = frozenset(("conn_rate", "http_req_rate", "http_err_rate"))
        used_st = set()
        extra_b = 0
        for col in kv["store"].split(","):
            if not col:
                return u.inv(tid, "bad_cfg")
            lp = col.find("(")
            if lp != -1:
                if not col.endswith(")"):
                    return u.inv(tid, "bad_cfg")
                base = col[:lp]
                arg = col[lp + 1:-1]
                if base not in st_rt or base in used_st or len(arg) < 2 or arg[-1].lower() not in ("s", "m", "h") or not u.digits(arg[:-1]) or int(arg[:-1]) == 0:
                    return u.inv(tid, "bad_cfg")
                used_st.add(base)
                extra_b += 12
            else:
                if col not in st_fix or col in used_st:
                    return u.inv(tid, "bad_cfg")
                used_st.add(col)
                extra_b += st_fix[col]
        per_e = 56 + t_bytes + extra_b
        req_ent = rate * sec
        mb_use = rhe(cap_ent * per_e, 1048576)
        ok_sz = cap_ent >= req_ent
        ok_rm = mb_use <= bud
        return {
            "task_id": tid,
            "status": "valid",
            "entry_bytes": per_e,
            "expire_sec": sec,
            "config_entries": cap_ent,
            "needed_entries": req_ent,
            "table_mb": mb_use,
            "size_ok": ok_sz,
            "ram_ok": ok_rm,
            "calc_ok": ok_sz and ok_rm,
        }

    def fn_check_oom(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tbl = u.str_id(d["svc_table"], 220)
        if tbl is None:
            return u.inv(tid, "bad_input")
        tmap = {"critical": -900, "core": -500, "app": 0, "batch": 500}
        rows = [x.strip() for x in tbl.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_table")
        units = set()
        out = []
        chg = unp = 0
        for row in rows:
            p = row.split(";")
            if len(p) != 3:
                return u.inv(tid, "bad_table")
            un, tr, cs = p[0].strip(), p[1].strip(), p[2].strip()
            cv = u.csv_int(cs, -1000, 1000)
            if not un or un in units or tr not in tmap or cv is None:
                return u.inv(tid, "bad_table")
            units.add(un)
            want = tmap[tr]
            if cv != want:
                chg += 1
            if tr == "critical" and cv > -500:
                unp += 1
            out.append(un + ".service.d/oom.conf=OOMScoreAdjust=" + str(want))
        return {
            "task_id": tid,
            "status": "valid",
            "svc_count": len(units),
            "changed_cnt": chg,
            "unprot_crit": unp,
            "dropins": out,
            "oom_ok": chg == 0 and unp == 0,
        }

    def fn_check_lok(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["rules_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_rule")
        so = po = vo = 0
        sevs = frozenset(["critical", "warning", "info"])
        for row in rows:
            p = [c.strip() for c in row.split(";")]
            if len(p) != 3 or not all(p):
                return u.inv(tid, "bad_rule")
            ex, sv = p[1], p[2]
            if ex.startswith("{") and "}" in ex:
                inner = ex[1:ex.find("}")]
                if "=" in inner:
                    so += 1
            if "~json" in ex or "~logfmt" in ex or "~pattern" in ex or "~regexp" in ex:
                po += 1
            if sv in sevs:
                vo += 1
        n = len(rows)
        bad = 3 * n - (so + po + vo)
        q, r = divmod(so * 10000, n)
        rate = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "rules_n": n,
            "sel_ok": so,
            "prs_ok": po,
            "sev_ok": vo,
            "lint_err": bad,
            "sel_bps": rate,
            "loki_ok": bad == 0,
        }

    def fn_check_fdl(tid, d, u):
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
        o = u.int_in(d["open_fd"], 1, 1000000)
        l = u.int_in(d["lim_fd"], 64, 10000000)
        d0 = u.int_in(d["del_ino"], 0, 100000)
        s = u.int_in(d["sock_cw"], 0, 100000)
        if any(v is None for v in (o, l, d0, s)):
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * o, l)
        free = l - o if l > o else 0
        out = {"task_id": tid, "status": "valid"}
        out["fd_bps"] = rate
        out["fd_rem"] = free
        out["leak_flag"] = (rate >= 8000) or (d0 > 0) or (s > 100)
        return out

    def fn_check_lvm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vg_free"], 0, 10000000)
        r = u.int_in(d["req_ext"], 1, 10000000)
        e = u.int_in(d["ext_mb"], 1, 1024)
        s = u.int_in(d["res_ext"], 0, 100000)
        if any(v is None for v in (v, r, e, s)):
            return u.inv(tid, "bad_input")
        usable = v - s if v > s else 0
        gain_mb = e * r
        res = {"task_id": tid, "status": "valid"}
        res["avail_ext"] = usable
        res["add_mb"] = gain_mb
        res["ext_ok"] = not (r > usable)
        return res

    CHECK_FNS = {
        "sec-haproxy-sticktable-calc": fn_check_hap,
        "sec-linux-oom-score-plan": fn_check_oom,
        "sec-loki-logql-alert-lint": fn_check_lok,
        "sec-lsof-fd-leak-triage": fn_check_fdl,
        "sec-lvm-lvextend-plan": fn_check_lvm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "codecov.yml to target bounds, threshold & ignore path lint": "sec-codecov-yaml-lint",
  "docker-compose.yml + .env files to variable resolution audit": "sec-compose-env-interpolation",
  "HashiCorp Consul ACL HCL policy to deny-default & scope check": "sec-consul-acl-hcl-lint",
  "containerd config.toml to SystemdCgroup & registry mirror lint": "sec-containerd-config-toml",
  "Dagger pipeline config to secret mount & cache-volume audit": "sec-dagger-ci-pipeline-lint",
  "df -kP & df -iP tables to block & inode exhaustion alert JSON": "sec-df-inode-exhaust-audit",
  "/etc/docker/daemon.json to log cap, live-restore & BIP lint": "sec-docker-daemon-json-lint",
  "Container registry tag & manifest JSON to dry-run prune list": "sec-docker-registry-gc-plan",
  "Dockerfile instruction order to layer-cache optimization diff": "sec-dockerfile-layer-cache",
  "Single-stage Dockerfile to minimal multi-stage builder patch": "sec-dockerfile-multistage",
  "Repo file tree + .dockerignore to build-context leak audit": "sec-dockerignore-coverage",
  "GitHub reusable workflow_call & callers to input/secret parity": "sec-gha-reusable-workflow",
  ".gitlab-ci.yml stages & needs DAG to cycle & orphan-job lint": "sec-gitlab-ci-dag-needs",
  ".goreleaser.yml to arch matrix, checksums & ldflags lint": "sec-goreleaser-yaml-lint",
  "/etc/default/grub to duplicate kernel param & mitigation lint": "sec-grub-kernel-cmdline",
  "Peak IP rate + retention spec to HAProxy stick-table RAM math": "sec-haproxy-sticktable-calc",
  "Host systemd service table to tiered OOMScoreAdjust drop-ins": "sec-linux-oom-score-plan",
  "Loki ruler YAML to LogQL selector, parser & severity lint": "sec-loki-logql-alert-lint",
  "lsof & /proc/limits dump to FD-leak & deleted-inode report": "sec-lsof-fd-leak-triage",
  "LVM pvs/vgs/lvs output + resize goal to safe extent plan": "sec-lvm-lvextend-plan"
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
