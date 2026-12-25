#!/usr/bin/env python3
"""Deterministic renderer for sec-cis-etcd-flag-audit."""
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
  "sec-cis-etcd-flag-audit": "sec-cis-etcd-flag-audit",
  "sec-cis-k8s-apiserver-flags": "sec-cis-k8s-apiserver-flags",
  "sec-cis-kubelet-conf-audit": "sec-cis-kubelet-conf-audit",
  "sec-cis-linux-sysctl-audit": "sec-cis-linux-sysctl-audit",
  "sec-clamav-scan-summary": "sec-clamav-scan-summary",
  "sec-cookie-prefix-flag-audit": "sec-cookie-prefix-flag-audit",
  "sec-csp-nonce-hash-lint": "sec-csp-nonce-hash-lint",
  "sec-dlp-egress-rule-lint": "sec-dlp-egress-rule-lint",
  "sec-dnssec-ds-rrsig-audit": "sec-dnssec-ds-rrsig-audit",
  "sec-dockerfile-secret-arg": "sec-dockerfile-secret-arg",
  "sec-dotenv-secret-entropy": "sec-dotenv-secret-entropy",
  "sec-envoy-ext-authz-audit": "sec-envoy-ext-authz-audit",
  "sec-falco-rule-syntax-lint": "sec-falco-rule-syntax-lint",
  "sec-fim-hash-drift-audit": "sec-fim-hash-drift-audit",
  "sec-gcp-iam-binding-audit": "sec-gcp-iam-binding-audit",
  "sec-gcs-bucket-iam-acl": "sec-gcs-bucket-iam-acl",
  "sec-gha-oidc-subject-claim": "sec-gha-oidc-subject-claim",
  "sec-gha-script-injection": "sec-gha-script-injection",
  "sec-github-app-perm-audit": "sec-github-app-perm-audit",
  "sec-gitlab-ci-runner-audit": "sec-gitlab-ci-runner-audit"
}
REQ_FIELDS = {
  "sec-cis-etcd-flag-audit": [
    "pod_flags"
  ],
  "sec-cis-k8s-apiserver-flags": [
    "api_flags"
  ],
  "sec-cis-kubelet-conf-audit": [
    "kubelet_yaml"
  ],
  "sec-cis-linux-sysctl-audit": [
    "sysctl_dump"
  ],
  "sec-clamav-scan-summary": [
    "scan_log",
    "max_db_hrs"
  ],
  "sec-cookie-prefix-flag-audit": [
    "set_cookies"
  ],
  "sec-csp-nonce-hash-lint": [
    "csp_header"
  ],
  "sec-dlp-egress-rule-lint": [
    "policy_rules"
  ],
  "sec-dnssec-ds-rrsig-audit": [
    "zone_records",
    "now_day"
  ],
  "sec-dockerfile-secret-arg": [
    "dockerfile_cmds"
  ],
  "sec-dotenv-secret-entropy": [
    "env_lines",
    "min_ent_x100"
  ],
  "sec-envoy-ext-authz-audit": [
    "envoy_yaml"
  ],
  "sec-falco-rule-syntax-lint": [
    "falco_yaml"
  ],
  "sec-fim-hash-drift-audit": [
    "baseline_tree",
    "current_tree"
  ],
  "sec-gcp-iam-binding-audit": [
    "iam_policy"
  ],
  "sec-gcs-bucket-iam-acl": [
    "bucket_meta"
  ],
  "sec-gha-oidc-subject-claim": [
    "trust_spec"
  ],
  "sec-gha-script-injection": [
    "workflow_steps"
  ],
  "sec-github-app-perm-audit": [
    "app_manifest",
    "used_perms"
  ],
  "sec-gitlab-ci-runner-audit": [
    "gitlab_yaml"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-cis-etcd-flag-audit": [
    "pod_flags"
  ],
  "sec-cis-k8s-apiserver-flags": [
    "api_flags"
  ],
  "sec-cis-kubelet-conf-audit": [
    "kubelet_yaml"
  ],
  "sec-cis-linux-sysctl-audit": [
    "sysctl_dump"
  ],
  "sec-clamav-scan-summary": [
    "max_db_hrs",
    "scan_log"
  ],
  "sec-cookie-prefix-flag-audit": [
    "set_cookies"
  ],
  "sec-csp-nonce-hash-lint": [
    "csp_header"
  ],
  "sec-dlp-egress-rule-lint": [
    "policy_rules"
  ],
  "sec-dnssec-ds-rrsig-audit": [
    "now_day",
    "zone_records"
  ],
  "sec-dockerfile-secret-arg": [
    "dockerfile_cmds"
  ],
  "sec-dotenv-secret-entropy": [
    "env_lines",
    "min_ent_x100"
  ],
  "sec-envoy-ext-authz-audit": [
    "envoy_yaml"
  ],
  "sec-falco-rule-syntax-lint": [
    "falco_yaml"
  ],
  "sec-fim-hash-drift-audit": [
    "baseline_tree",
    "current_tree"
  ],
  "sec-gcp-iam-binding-audit": [
    "iam_policy"
  ],
  "sec-gcs-bucket-iam-acl": [
    "bucket_meta"
  ],
  "sec-gha-oidc-subject-claim": [
    "trust_spec"
  ],
  "sec-gha-script-injection": [
    "workflow_steps"
  ],
  "sec-github-app-perm-audit": [
    "app_manifest",
    "used_perms"
  ],
  "sec-gitlab-ci-runner-audit": [
    "gitlab_yaml"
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
        "cis_etc": "sec-cis-etcd-flag-audit",
        "cis_api": "sec-cis-k8s-apiserver-flags",
        "cis_kbl": "sec-cis-kubelet-conf-audit",
        "cis_sys": "sec-cis-linux-sysctl-audit",
        "clm_scn": "sec-clamav-scan-summary",
    }

    def _clean_line(v, max_len=2000):
        if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
            return None
        s = v.strip()
        if not s or len(s) > max_len:
            return None
        return s

    def _parse_flags(s):
        toks = s.split()
        if not toks:
            return None
        out = {}
        for tok in toks:
            if not tok.startswith("--") or "=" not in tok:
                return None
            k, val = tok[2:].split("=", 1)
            if not k or not val:
                return None
            out[k] = val
        return out

    def _parse_kv_semi(s, sep):
        parts = [p.strip() for p in s.split(";") if p.strip()]
        if not parts:
            return None
        out = {}
        for p in parts:
            if sep not in p:
                return None
            k, val = p.split(sep, 1)
            k, val = k.strip(), val.strip()
            if not k or not val:
                return None
            out[k] = val
        return out

    def fn_render_cis_etc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["pod_flags"])
        if raw is None:
            return u.inv(tid, "bad_input")
        fl = _parse_flags(raw)
        if fl is None:
            return u.inv(tid, "bad_input")
        fails = []
        if fl.get("client-cert-auth") != "true":
            fails.append("client-cert-auth")
        if fl.get("auto-tls") != "false":
            fails.append("auto-tls")
        if fl.get("peer-client-cert-auth") != "true":
            fails.append("peer-client-cert-auth")
        if fl.get("peer-auto-tls") != "false":
            fails.append("peer-auto-tls")
        if not fl.get("cert-file") or not fl.get("key-file"):
            fails.append("cert-key")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "flag_count": len(fl),
            "fail_count": len(fails),
            "failed_checks": fails,
            "cis_pass": len(fails) == 0,
        }

    def fn_render_cis_api(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["api_flags"])
        if raw is None:
            return u.inv(tid, "bad_input")
        fl = _parse_flags(raw)
        if fl is None:
            return u.inv(tid, "bad_input")
        fails = []
        if fl.get("anonymous-auth") != "false":
            fails.append("anonymous-auth")
        if fl.get("profiling") != "false":
            fails.append("profiling")
        if not fl.get("audit-log-path"):
            fails.append("audit-log-path")
        am = fl.get("authorization-mode", "")
        modes = [x.strip() for x in am.split(",") if x.strip()]
        if "AlwaysAllow" in modes or "RBAC" not in modes:
            fails.append("authorization-mode")
        if fl.get("kubelet-https") == "false":
            fails.append("kubelet-https")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "flag_count": len(fl),
            "fail_count": len(fails),
            "failed_checks": fails,
            "api_pass": len(fails) == 0,
        }

    def fn_render_cis_kbl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["kubelet_yaml"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None:
            return u.inv(tid, "bad_input")
        fails = []
        if kv.get("anonymous_auth") != "false":
            fails.append("anonymous_auth")
        if kv.get("authorization_mode") != "Webhook":
            fails.append("authorization_mode")
        if kv.get("readOnlyPort") != "0":
            fails.append("readOnlyPort")
        if kv.get("protectKernelDefaults") != "true":
            fails.append("protectKernelDefaults")
        if kv.get("rotateCertificates") != "true":
            fails.append("rotateCertificates")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "key_count": len(kv),
            "fail_count": len(fails),
            "failed_checks": fails,
            "kbl_pass": len(fails) == 0,
        }

    def fn_render_cis_sys(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["sysctl_dump"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None:
            return u.inv(tid, "bad_input")
        expected = {
            "kernel.randomize_va_space": "2",
            "net.ipv4.ip_forward": "0",
            "net.ipv4.conf.all.accept_redirects": "0",
            "net.ipv4.tcp_syncookies": "1",
            "fs.suid_dumpable": "0",
        }
        drift = sorted(k for k, v in expected.items() if kv.get(k) != v)
        return {
            "task_id": tid,
            "status": "valid",
            "param_count": len(kv),
            "drift_count": len(drift),
            "drifted_keys": drift,
            "sys_pass": len(drift) == 0,
        }

    def fn_render_clm_scn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["scan_log"])
        mh = u.int_in(d["max_db_hrs"], 1, 720)
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or mh is None:
            return u.inv(tid, "bad_input")
        need_keys = ("Scanned_files", "Infected_files", "Errors", "DB_age_hours")
        vals = {}
        for k in need_keys:
            if k not in kv or not (kv[k].isascii() and kv[k].isdigit()):
                return u.inv(tid, "bad_input")
            vals[k] = int(kv[k])
        if vals["Scanned_files"] < 1 or vals["Infected_files"] > vals["Scanned_files"]:
            return u.inv(tid, "bad_input")
        stale = vals["DB_age_hours"] > mh
        clean = vals["Infected_files"] == 0 and vals["Errors"] == 0 and not stale
        return {
            "task_id": tid,
            "status": "valid",
            "scanned_files": vals["Scanned_files"],
            "infected_files": vals["Infected_files"],
            "error_count": vals["Errors"],
            "db_stale": stale,
            "scan_clean": clean,
        }

    RENDER_FNS = {
        ROUTES["cis_etc"]: fn_render_cis_etc,
        ROUTES["cis_api"]: fn_render_cis_api,
        ROUTES["cis_kbl"]: fn_render_cis_kbl,
        ROUTES["cis_sys"]: fn_render_cis_sys,
        ROUTES["clm_scn"]: fn_render_clm_scn,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ck_prf": "sec-cookie-prefix-flag-audit",
        "csp_nc": "sec-csp-nonce-hash-lint",
        "dlp_eg": "sec-dlp-egress-rule-lint",
        "dns_ds": "sec-dnssec-ds-rrsig-audit",
        "dkr_sc": "sec-dockerfile-secret-arg",
    }

    def _clean_line(v, max_len=2000):
        if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
            return None
        s = v.strip()
        if not s or len(s) > max_len:
            return None
        return s

    def _is_b64(tok):
        if not tok or len(tok) % 4 != 0:
            return False
        allowed = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=-_"
        return all(c in allowed for c in tok)

    def fn_render_ck_prf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["set_cookies"])
        if raw is None:
            return u.inv(tid, "bad_input")
        entries = [x.strip() for x in raw.split("||") if x.strip()]
        if not entries:
            return u.inv(tid, "bad_input")
        viol = []
        for item in entries:
            parts = [p.strip() for p in item.split(";") if p.strip()]
            if not parts or "=" not in parts[0]:
                return u.inv(tid, "bad_input")
            name = parts[0].split("=", 1)[0].strip()
            if not name:
                return u.inv(tid, "bad_input")
            attrs = {}
            flags = set()
            for a in parts[1:]:
                if "=" in a:
                    ak, av = a.split("=", 1)
                    attrs[ak.strip().lower()] = av.strip()
                else:
                    flags.add(a.lower())
            bad = False
            if name.startswith("__Host-"):
                if "secure" not in flags or "domain" in attrs or attrs.get("path") != "/":
                    bad = True
            elif name.startswith("__Secure-"):
                if "secure" not in flags:
                    bad = True
            if bad:
                viol.append(name)
        viol.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "cookie_count": len(entries),
            "violation_count": len(viol),
            "violating_cookies": viol,
            "rfc_pass": len(viol) == 0,
        }

    def fn_render_csp_nc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["csp_header"])
        if raw is None:
            return u.inv(tid, "bad_input")
        dirs = [p.strip() for p in raw.split(";") if p.strip()]
        if not dirs:
            return u.inv(tid, "bad_input")
        dmap = {}
        for item in dirs:
            toks = item.split()
            if len(toks) < 2:
                return u.inv(tid, "bad_input")
            dmap.setdefault(toks[0].lower(), toks[1:])
        sc = dmap.get("script-src", [])
        has_sd = "'strict-dynamic'" in sc
        unsafe_hits = sorted(x for x in ("'unsafe-eval'", "'unsafe-inline'") if x in sc)
        bad_hashes = []
        valid_hashes = 0
        for tok in sc:
            if tok.startswith("'sha256-") and tok.endswith("'"):
                b64 = tok[8:-1]
                if len(b64) == 44 and _is_b64(b64):
                    valid_hashes += 1
                else:
                    bad_hashes.append(tok)
            elif tok.startswith("'nonce-") and tok.endswith("'"):
                b64 = tok[7:-1]
                if len(b64) >= 16 and _is_b64(b64):
                    valid_hashes += 1
                else:
                    bad_hashes.append(tok)
        bad_hashes.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "directive_count": len(dmap),
            "has_strict_dynamic": has_sd,
            "valid_token_count": valid_hashes,
            "bad_tokens": bad_hashes,
            "unsafe_tokens": unsafe_hits,
            "csp_pass": has_sd and len(bad_hashes) == 0 and len(unsafe_hits) == 0 and valid_hashes >= 1,
        }

    def fn_render_dlp_eg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["policy_rules"])
        if raw is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split(";") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        issues = []
        for r in rows:
            cols = [c.strip() for c in r.split("|")]
            if len(cols) != 4 or not cols[0] or not cols[1] or not cols[2] or not cols[3]:
                return u.inv(tid, "bad_input")
            rid, mime, pat, exempt = cols
            if "/" not in mime or mime == "*/*":
                issues.append(rid + ":mime")
            if ".*.*" in pat or "(.+)+" in pat or "(.*)+" in pat:
                issues.append(rid + ":regex")
            if exempt == "*" or exempt.lower() == "all":
                issues.append(rid + ":exempt")
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(rows),
            "issue_count": len(issues),
            "issues": issues,
            "dlp_pass": len(issues) == 0,
        }

    def fn_render_dns_ds(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["zone_records"])
        nd = u.int_in(d["now_day"], 1, 100000)
        if raw is None or nd is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split(";") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_input")
        dnskeys = set()
        ds_tags = set()
        expiring = []
        rrsig_cnt = 0
        for r in recs:
            toks = r.split()
            if len(toks) < 3:
                return u.inv(tid, "bad_input")
            rtype = toks[0].upper()
            if rtype not in ("DNSKEY", "DS", "RRSIG"):
                return u.inv(tid, "bad_input")
            if not (toks[1].isascii() and toks[1].isdigit()):
                return u.inv(tid, "bad_input")
            tag = int(toks[1])
            if rtype == "DNSKEY":
                dnskeys.add(tag)
            elif rtype == "DS":
                ds_tags.add(tag)
            else:
                if not (toks[2].isascii() and toks[2].isdigit()):
                    return u.inv(tid, "bad_input")
                rrsig_cnt += 1
                exp_day = int(toks[2])
                if exp_day - nd < 7:
                    expiring.append(tag)
        unmatched_ds = sorted(ds_tags - dnskeys)
        expiring = sorted(set(expiring))
        return {
            "task_id": tid,
            "status": "valid",
            "rrsig_count": rrsig_cnt,
            "unmatched_ds": unmatched_ds,
            "expiring_tags": expiring,
            "dnssec_pass": len(ds_tags) > 0 and len(unmatched_ds) == 0 and len(expiring) == 0 and rrsig_cnt > 0,
        }

    def fn_render_dkr_sc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["dockerfile_cmds"])
        if raw is None:
            return u.inv(tid, "bad_input")
        cmds = [c.strip() for c in raw.split(";") if c.strip()]
        if not cmds:
            return u.inv(tid, "bad_input")
        valid_ops = {"FROM", "ARG", "ENV", "RUN", "COPY", "WORKDIR", "USER", "CMD", "ENTRYPOINT"}
        sec_words = ("SECRET", "TOKEN", "PASSWORD", "PASSWD", "API_KEY", "PRIVATE_KEY")
        secret_vars = []
        pipe_shell_cnt = 0
        for c in cmds:
            toks = c.split()
            if len(toks) < 2 or toks[0].upper() not in valid_ops:
                return u.inv(tid, "bad_input")
            op = toks[0].upper()
            rest = c[len(toks[0]):].strip()
            if op in ("ARG", "ENV"):
                lhs = rest.split("=", 1)[0].split()
                if not lhs:
                    return u.inv(tid, "bad_input")
                vname = lhs[0].strip()
                vu = vname.upper()
                if any(w in vu for w in sec_words):
                    secret_vars.append(vname)
            elif op == "RUN":
                if "|" in rest:
                    segs = [seg.strip().split() for seg in rest.split("|")]
                    for idx in range(len(segs) - 1):
                        if segs[idx + 1] and segs[idx + 1][0] in ("sh", "bash", "zsh", "dash", "ash"):
                            pipe_shell_cnt += 1
                            break
        secret_vars = sorted(set(secret_vars))
        return {
            "task_id": tid,
            "status": "valid",
            "instr_count": len(cmds),
            "secret_vars": secret_vars,
            "pipe_shell_count": pipe_shell_cnt,
            "docker_pass": len(secret_vars) == 0 and pipe_shell_cnt == 0,
        }

    RENDER_FNS = {
        ROUTES["ck_prf"]: fn_render_ck_prf,
        ROUTES["csp_nc"]: fn_render_csp_nc,
        ROUTES["dlp_eg"]: fn_render_dlp_eg,
        ROUTES["dns_ds"]: fn_render_dns_ds,
        ROUTES["dkr_sc"]: fn_render_dkr_sc,
    }
    return RENDER_FNS


def _init_b2():
    import math

    ROUTES = {
        "env_ent": "sec-dotenv-secret-entropy",
        "env_aut": "sec-envoy-ext-authz-audit",
        "flc_syn": "sec-falco-rule-syntax-lint",
        "fim_drf": "sec-fim-hash-drift-audit",
        "gcp_iam": "sec-gcp-iam-binding-audit",
    }

    def _clean_line(v, max_len=2000):
        if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
            return None
        s = v.strip()
        if not s or len(s) > max_len:
            return None
        return s

    def _parse_kv_semi(s, sep="="):
        parts = [p.strip() for p in s.split(";") if p.strip()]
        if not parts:
            return None
        out = {}
        for p in parts:
            if sep not in p:
                return None
            k, val = p.split(sep, 1)
            k, val = k.strip(), val.strip()
            if not k or not val:
                return None
            out[k] = val
        return out

    def _shannon_x100(val):
        n = len(val)
        if n == 0:
            return 0
        counts = {}
        for c in val:
            counts[c] = counts.get(c, 0) + 1
        ent = 0.0
        for cnt in counts.values():
            p = cnt / n
            ent -= p * math.log2(p)
        return int(round(ent * 100))

    def _is_hex64(h):
        if len(h) != 64:
            return False
        return all(c in "0123456789abcdefABCDEF" for c in h)

    def fn_render_env_ent(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["env_lines"])
        thr = u.int_in(d["min_ent_x100"], 100, 600)
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or thr is None:
            return u.inv(tid, "bad_input")
        flagged = []
        max_e = 0
        for k, val in kv.items():
            e = _shannon_x100(val)
            if e > max_e:
                max_e = e
            if len(val) >= 12 and e >= thr:
                flagged.append(k)
        flagged.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "key_count": len(kv),
            "max_ent_x100": max_e,
            "flagged_keys": flagged,
            "secret_free": len(flagged) == 0,
        }

    def fn_render_env_aut(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["envoy_yaml"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None:
            return u.inv(tid, "bad_input")
        filters = [x.strip() for x in kv.get("http_filters", "").split(",") if x.strip()]
        if not filters:
            return u.inv(tid, "bad_input")
        fails = []
        if kv.get("failure_mode_allow") != "false":
            fails.append("failure_mode_allow")
        if "envoy.filters.http.ext_authz" not in filters:
            fails.append("ext_authz_missing")
        if "envoy.filters.http.rbac" not in filters:
            fails.append("rbac_missing")
        elif "envoy.filters.http.ext_authz" in filters:
            if filters.index("envoy.filters.http.ext_authz") > filters.index("envoy.filters.http.rbac"):
                fails.append("filter_order")
        if kv.get("rbac_action") != "ALLOW":
            fails.append("rbac_action")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "filter_count": len(filters),
            "fail_count": len(fails),
            "failed_checks": fails,
            "fail_closed": len(fails) == 0,
        }

    def fn_render_flc_syn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["falco_yaml"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None:
            return u.inv(tid, "bad_input")
        if "rule" not in kv or "condition" not in kv or "output" not in kv or "priority" not in kv:
            return u.inv(tid, "bad_input")
        macros = {x.strip() for x in kv.get("macros", "").split(",") if x.strip()}
        cond_toks = [x.strip("()") for x in kv["condition"].split() if x.strip("()")]
        ops = {"and", "or", "not", "eq", "ne", "in", "contains", "startswith"}
        undef_macros = []
        for tok in cond_toks:
            if "." not in tok and tok not in ops and not tok.startswith("'") and not (tok.isascii() and tok.isdigit()):
                if tok not in macros:
                    undef_macros.append(tok)
        out_fields = []
        for tok in kv["output"].split():
            if tok.startswith("%") and len(tok) > 1:
                out_fields.append(tok[1:].rstrip("),"))
        valid_prios = {"EMERGENCY", "ALERT", "CRITICAL", "ERROR", "WARNING", "NOTICE", "INFO", "DEBUG"}
        prio_ok = kv["priority"].upper() in valid_prios
        undef_macros = sorted(set(undef_macros))
        out_fields = sorted(set(out_fields))
        return {
            "task_id": tid,
            "status": "valid",
            "rule_name": kv["rule"],
            "undef_macros": undef_macros,
            "output_fields": out_fields,
            "prio_ok": prio_ok,
            "falco_pass": len(undef_macros) == 0 and len(out_fields) >= 1 and prio_ok,
        }

    def fn_render_fim_drf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rb = _clean_line(d["baseline_tree"])
        rc = _clean_line(d["current_tree"])
        base = _parse_kv_semi(rb, "=") if rb is not None else None
        curr = _parse_kv_semi(rc, "=") if rc is not None else None
        if base is None or curr is None:
            return u.inv(tid, "bad_input")
        for mp in (base, curr):
            for p, h in mp.items():
                if not p.startswith("/") or not _is_hex64(h):
                    return u.inv(tid, "bad_input")
        added = sorted(set(curr) - set(base))
        removed = sorted(set(base) - set(curr))
        modified = sorted(k for k in set(base) & set(curr) if base[k].lower() != curr[k].lower())
        return {
            "task_id": tid,
            "status": "valid",
            "added_paths": added,
            "removed_paths": removed,
            "modified_paths": modified,
            "drift_count": len(added) + len(removed) + len(modified),
            "fim_clean": len(added) == 0 and len(removed) == 0 and len(modified) == 0,
        }

    def fn_render_gcp_iam(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["iam_policy"])
        if raw is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split(";") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        prim_roles = {"roles/owner", "roles/editor", "roles/viewer"}
        pub_members = {"allUsers", "allAuthenticatedUsers"}
        prim_hits = []
        pub_hits = []
        for r in rows:
            if "=" not in r:
                return u.inv(tid, "bad_input")
            role, mem_s = r.split("=", 1)
            role = role.strip()
            mems = [m.strip() for m in mem_s.split(",") if m.strip()]
            if not role.startswith("roles/") or not mems:
                return u.inv(tid, "bad_input")
            if role in prim_roles:
                prim_hits.append(role)
            for m in mems:
                if m in pub_members:
                    pub_hits.append(role + "@" + m)
        prim_hits = sorted(set(prim_hits))
        pub_hits = sorted(set(pub_hits))
        return {
            "task_id": tid,
            "status": "valid",
            "binding_count": len(rows),
            "primitive_roles": prim_hits,
            "public_bindings": pub_hits,
            "iam_pass": len(prim_hits) == 0 and len(pub_hits) == 0,
        }

    RENDER_FNS = {
        ROUTES["env_ent"]: fn_render_env_ent,
        ROUTES["env_aut"]: fn_render_env_aut,
        ROUTES["flc_syn"]: fn_render_flc_syn,
        ROUTES["fim_drf"]: fn_render_fim_drf,
        ROUTES["gcp_iam"]: fn_render_gcp_iam,
    }

    _H1 = "a" * 64

    _H2 = "b" * 64

    _H3 = "c" * 64

    _H4 = "d" * 64
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "gcs_acl": "sec-gcs-bucket-iam-acl",
        "gha_oid": "sec-gha-oidc-subject-claim",
        "gha_inj": "sec-gha-script-injection",
        "gh_app": "sec-github-app-perm-audit",
        "gl_ci": "sec-gitlab-ci-runner-audit",
    }

    def _clean_line(v, max_len=2000):
        if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
            return None
        s = v.strip()
        if not s or len(s) > max_len:
            return None
        return s

    def _parse_kv_semi(s, sep="="):
        parts = [p.strip() for p in s.split(";") if p.strip()]
        if not parts:
            return None
        out = {}
        for p in parts:
            if sep not in p:
                return None
            k, val = p.split(sep, 1)
            k, val = k.strip(), val.strip()
            if not k or not val:
                return None
            out[k] = val
        return out

    def fn_render_gcs_acl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["bucket_meta"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or "name" not in kv or kv.get("uniform_access") not in ("true", "false"):
            return u.inv(tid, "bad_input")
        acls = [x.strip() for x in kv.get("acl", "none").split(",") if x.strip() and x.strip() != "none"]
        kms = kv.get("kms_key", "none")
        fails = []
        if any(a in ("allUsers", "allAuthenticatedUsers") for a in acls):
            fails.append("public_acl")
        if kv["uniform_access"] != "true":
            fails.append("uniform_access")
        if not kms.startswith("projects/"):
            fails.append("cmek_missing")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "bucket": kv["name"],
            "fail_count": len(fails),
            "failed_checks": fails,
            "gcs_pass": len(fails) == 0,
        }

    def fn_render_gha_oid(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["trust_spec"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or "sub" not in kv or "aud" not in kv:
            return u.inv(tid, "bad_input")
        sub = kv["sub"]
        aud = kv["aud"]
        fails = []
        if not sub.startswith("repo:"):
            fails.append("missing_repo_prefix")
        if sub.endswith(":*") or sub == "*" or ":*:" in sub:
            fails.append("wildcard_sub")
        if ":ref:refs/heads/" not in sub and ":environment:" not in sub:
            fails.append("unpinned_ref_or_env")
        if aud == "*" or not aud:
            fails.append("wildcard_aud")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "fail_count": len(fails),
            "failed_checks": fails,
            "oidc_pass": len(fails) == 0,
        }

    def _scan_gha_exprs(step_text):
        untrusted_prefixes = (
            "github.event.issue.title",
            "github.event.issue.body",
            "github.event.pull_request.title",
            "github.event.pull_request.body",
            "github.event.comment.body",
            "github.head_ref",
        )
        hits = []
        i = 0
        n = len(step_text)
        while i < n:
            s = step_text.find("${{", i)
            if s == -1:
                break
            e = step_text.find("}}", s + 3)
            if e == -1:
                return None
            expr = step_text[s + 3:e].strip()
            for pref in untrusted_prefixes:
                if pref in expr:
                    hits.append(pref)
            i = e + 2
        return sorted(set(hits))

    def fn_render_gha_inj(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["workflow_steps"])
        if raw is None:
            return u.inv(tid, "bad_input")
        steps = [x.strip() for x in raw.split(";") if x.strip()]
        if not steps:
            return u.inv(tid, "bad_input")
        all_hits = set()
        run_cnt = 0
        for st in steps:
            if not (st.startswith("run=") or st.startswith("uses=")):
                return u.inv(tid, "bad_input")
            if st.startswith("run="):
                run_cnt += 1
                found = _scan_gha_exprs(st[4:])
                if found is None:
                    return u.inv(tid, "bad_input")
                all_hits.update(found)
        hl = sorted(all_hits)
        return {
            "task_id": tid,
            "status": "valid",
            "step_count": len(steps),
            "run_count": run_cnt,
            "untrusted_contexts": hl,
            "inject_safe": len(hl) == 0,
        }

    def fn_render_gh_app(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["app_manifest"])
        uraw = _clean_line(d["used_perms"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or uraw is None or "perms" not in kv or "webhook_url" not in kv:
            return u.inv(tid, "bad_input")
        perms = {}
        for entry in [x.strip() for x in kv["perms"].split(",") if x.strip()]:
            if ":" not in entry:
                return u.inv(tid, "bad_input")
            pk, pv = entry.split(":", 1)
            if not pk or pv not in ("read", "write", "admin"):
                return u.inv(tid, "bad_input")
            perms[pk] = pv
        if not perms:
            return u.inv(tid, "bad_input")
        used = {x.strip() for x in uraw.split(",") if x.strip()}
        unused = sorted(set(perms) - used)
        wh_ok = kv["webhook_url"].startswith("https://")
        return {
            "task_id": tid,
            "status": "valid",
            "declared_count": len(perms),
            "unused_perms": unused,
            "webhook_https": wh_ok,
            "app_pass": len(unused) == 0 and wh_ok,
        }

    def fn_render_gl_ci(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["gitlab_yaml"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or "image" not in kv:
            return u.inv(tid, "bad_input")
        fails = []
        if kv.get("privileged") == "true":
            fails.append("privileged_runner")
        if "dind" in kv.get("services", "").lower():
            fails.append("dind_service")
        if kv.get("protected_vars") != "true":
            fails.append("unprotected_vars")
        if kv.get("masked_vars") != "true":
            fails.append("unmasked_vars")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "image": kv["image"],
            "fail_count": len(fails),
            "failed_checks": fails,
            "runner_pass": len(fails) == 0,
        }

    RENDER_FNS = {
        ROUTES["gcs_acl"]: fn_render_gcs_acl,
        ROUTES["gha_oid"]: fn_render_gha_oid,
        ROUTES["gha_inj"]: fn_render_gha_inj,
        ROUTES["gh_app"]: fn_render_gh_app,
        ROUTES["gl_ci"]: fn_render_gl_ci,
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
