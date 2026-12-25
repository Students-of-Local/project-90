#!/usr/bin/env python3
"""Clean-room independent verifier for sec-cis-etcd-flag-audit."""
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

    def fn_check_cis_etc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        s = d["pod_flags"]
        if not isinstance(s, str) or not s.isascii() or "\n" in s or "\r" in s or not s.strip() or len(s.strip()) > 2000:
            return u.inv(tid, "bad_input")
        m = {}
        for w in s.strip().split():
            if not w.startswith("--") or "=" not in w:
                return u.inv(tid, "bad_input")
            k, v = w[2:].split("=", 1)
            if not k or not v:
                return u.inv(tid, "bad_input")
            m[k] = v
        if not m:
            return u.inv(tid, "bad_input")
        bad = []
        for k, want in (("auto-tls", "false"), ("client-cert-auth", "true"), ("peer-auto-tls", "false"), ("peer-client-cert-auth", "true")):
            if m.get(k) != want:
                bad.append(k)
        if not (m.get("cert-file") and m.get("key-file")):
            bad.append("cert-key")
        bad = sorted(bad)
        return {"task_id": tid, "status": "valid", "flag_count": len(m), "fail_count": len(bad), "failed_checks": bad, "cis_pass": not bad}

    def fn_check_cis_api(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["api_flags"])
        fl = _parse_flags(raw) if raw is not None else None
        if fl is None:
            return u.inv(tid, "bad_input")
        bad = []
        if fl.get("anonymous-auth") != "false":
            bad.append("anonymous-auth")
        if fl.get("audit-log-path", "") == "":
            bad.append("audit-log-path")
        mset = {x.strip() for x in fl.get("authorization-mode", "").split(",") if x.strip()}
        if "RBAC" not in mset or "AlwaysAllow" in mset:
            bad.append("authorization-mode")
        if fl.get("kubelet-https") == "false":
            bad.append("kubelet-https")
        if fl.get("profiling") != "false":
            bad.append("profiling")
        return {"task_id": tid, "status": "valid", "flag_count": len(fl), "fail_count": len(bad), "failed_checks": bad, "api_pass": len(bad) == 0}

    def fn_check_cis_kbl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["kubelet_yaml"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None:
            return u.inv(tid, "bad_input")
        want = {
            "anonymous_auth": "false",
            "authorization_mode": "Webhook",
            "protectKernelDefaults": "true",
            "readOnlyPort": "0",
            "rotateCertificates": "true",
        }
        bad = sorted(k for k, v in want.items() if kv.get(k) != v)
        return {"task_id": tid, "status": "valid", "key_count": len(kv), "fail_count": len(bad), "failed_checks": bad, "kbl_pass": not bad}

    def fn_check_cis_sys(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["sysctl_dump"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None:
            return u.inv(tid, "bad_input")
        req_vals = (
            ("fs.suid_dumpable", "0"),
            ("kernel.randomize_va_space", "2"),
            ("net.ipv4.conf.all.accept_redirects", "0"),
            ("net.ipv4.ip_forward", "0"),
            ("net.ipv4.tcp_syncookies", "1"),
        )
        bad = [k for k, v in req_vals if kv.get(k) != v]
        return {"task_id": tid, "status": "valid", "param_count": len(kv), "drift_count": len(bad), "drifted_keys": bad, "sys_pass": not bad}

    def fn_check_clm_scn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["scan_log"])
        mh = u.int_in(d["max_db_hrs"], 1, 720)
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or mh is None:
            return u.inv(tid, "bad_input")
        nums = []
        for k in ("Scanned_files", "Infected_files", "Errors", "DB_age_hours"):
            v = kv.get(k, "")
            if not v or not (v.isascii() and v.isdigit()):
                return u.inv(tid, "bad_input")
            nums.append(int(v))
        sf, inf, er, age = nums
        if sf < 1 or inf > sf:
            return u.inv(tid, "bad_input")
        stale = age > mh
        return {
            "task_id": tid,
            "status": "valid",
            "scanned_files": sf,
            "infected_files": inf,
            "error_count": er,
            "db_stale": stale,
            "scan_clean": (inf == 0 and er == 0 and not stale),
        }

    CHECK_FNS = {
        ROUTES["cis_etc"]: fn_check_cis_etc,
        ROUTES["cis_api"]: fn_check_cis_api,
        ROUTES["cis_kbl"]: fn_check_cis_kbl,
        ROUTES["cis_sys"]: fn_check_cis_sys,
        ROUTES["clm_scn"]: fn_check_clm_scn,
    }
    return CHECK_FNS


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

    def fn_check_ck_prf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["set_cookies"])
        if raw is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.split("||") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        bad_names = []
        for row in rows:
            segs = [x.strip() for x in row.split(";") if x.strip()]
            if not segs or "=" not in segs[0]:
                return u.inv(tid, "bad_input")
            cname = segs[0].split("=", 1)[0].strip()
            if not cname:
                return u.inv(tid, "bad_input")
            has_sec = False
            has_dom = False
            path_val = None
            for seg in segs[1:]:
                if "=" in seg:
                    ak, av = seg.split("=", 1)
                    akl = ak.strip().lower()
                    if akl == "domain":
                        has_dom = True
                    elif akl == "path":
                        path_val = av.strip()
                elif seg.lower() == "secure":
                    has_sec = True
            if cname.startswith("__Host-") and (not has_sec or has_dom or path_val != "/"):
                bad_names.append(cname)
            elif cname.startswith("__Secure-") and not has_sec:
                bad_names.append(cname)
        bad_names.sort()
        return {"task_id": tid, "status": "valid", "cookie_count": len(rows), "violation_count": len(bad_names), "violating_cookies": bad_names, "rfc_pass": not bad_names}

    def fn_check_csp_nc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["csp_header"])
        if raw is None:
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in raw.split(";") if p.strip()]
        if not parts:
            return u.inv(tid, "bad_input")
        mp = {}
        for p in parts:
            ws = p.split()
            if len(ws) < 2:
                return u.inv(tid, "bad_input")
            mp.setdefault(ws[0].lower(), ws[1:])
        ss = mp.get("script-src", [])
        sd = "'strict-dynamic'" in ss
        uns = sorted({w for w in ss if w in ("'unsafe-inline'", "'unsafe-eval'")})
        good = 0
        bad = []
        for w in ss:
            if w.startswith("'sha256-") and w.endswith("'"):
                body = w[8:-1]
                if len(body) == 44 and _is_b64(body):
                    good += 1
                else:
                    bad.append(w)
            elif w.startswith("'nonce-") and w.endswith("'"):
                body = w[7:-1]
                if len(body) >= 16 and _is_b64(body):
                    good += 1
                else:
                    bad.append(w)
        bad.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "directive_count": len(mp),
            "has_strict_dynamic": sd,
            "valid_token_count": good,
            "bad_tokens": bad,
            "unsafe_tokens": uns,
            "csp_pass": bool(sd and not bad and not uns and good >= 1),
        }

    def fn_check_dlp_eg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["policy_rules"])
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [r.strip() for r in raw.split(";") if r.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        errs = []
        for ln in lines:
            fs = [x.strip() for x in ln.split("|")]
            if len(fs) != 4 or any(not x for x in fs):
                return u.inv(tid, "bad_input")
            rid, m, rx, ex = fs
            if "/" not in m or m == "*/*":
                errs.append(f"{rid}:mime")
            if any(p in rx for p in (".*.*", "(.+)+", "(.*)+")):
                errs.append(f"{rid}:regex")
            if ex.lower() in ("*", "all"):
                errs.append(f"{rid}:exempt")
        errs.sort()
        return {"task_id": tid, "status": "valid", "rule_count": len(lines), "issue_count": len(errs), "issues": errs, "dlp_pass": not errs}

    def fn_check_dns_ds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["zone_records"])
        nd = u.int_in(d["now_day"], 1, 100000)
        if raw is None or nd is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.split(";") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        ktags, dtags, exp, sigs = set(), set(), set(), 0
        for r in rows:
            ws = r.split()
            if len(ws) < 3 or ws[0].upper() not in ("DNSKEY", "DS", "RRSIG") or not (ws[1].isascii() and ws[1].isdigit()):
                return u.inv(tid, "bad_input")
            t = int(ws[1])
            rt = ws[0].upper()
            if rt == "DNSKEY":
                ktags.add(t)
            elif rt == "DS":
                dtags.add(t)
            else:
                if not (ws[2].isascii() and ws[2].isdigit()):
                    return u.inv(tid, "bad_input")
                sigs += 1
                if int(ws[2]) < nd + 7:
                    exp.add(t)
        miss_ds = sorted(dtags - ktags)
        exp_l = sorted(exp)
        return {"task_id": tid, "status": "valid", "rrsig_count": sigs, "unmatched_ds": miss_ds, "expiring_tags": exp_l, "dnssec_pass": bool(dtags and not miss_ds and not exp_l and sigs)}

    def fn_check_dkr_sc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["dockerfile_cmds"])
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [c.strip() for c in raw.split(";") if c.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        ops = {"FROM", "ARG", "ENV", "RUN", "COPY", "WORKDIR", "USER", "CMD", "ENTRYPOINT"}
        kws = ("SECRET", "TOKEN", "PASSWORD", "PASSWD", "API_KEY", "PRIVATE_KEY")
        sv = set()
        ps = 0
        for ln in lines:
            ws = ln.split()
            if len(ws) < 2 or ws[0].upper() not in ops:
                return u.inv(tid, "bad_input")
            op = ws[0].upper()
            body = ln[len(ws[0]):].strip()
            if op in ("ARG", "ENV"):
                lhs = body.split("=", 1)[0].split()
                if not lhs:
                    return u.inv(tid, "bad_input")
                k = lhs[0]
                if any(w in k.upper() for w in kws):
                    sv.add(k)
            elif op == "RUN" and "|" in body:
                parts = [p.strip().split() for p in body.split("|")]
                if any(parts[i + 1] and parts[i + 1][0] in ("sh", "bash", "zsh", "dash", "ash") for i in range(len(parts) - 1)):
                    ps += 1
        svl = sorted(sv)
        return {"task_id": tid, "status": "valid", "instr_count": len(lines), "secret_vars": svl, "pipe_shell_count": ps, "docker_pass": (not svl and ps == 0)}

    CHECK_FNS = {
        ROUTES["ck_prf"]: fn_check_ck_prf,
        ROUTES["csp_nc"]: fn_check_csp_nc,
        ROUTES["dlp_eg"]: fn_check_dlp_eg,
        ROUTES["dns_ds"]: fn_check_dns_ds,
        ROUTES["dkr_sc"]: fn_check_dkr_sc,
    }
    return CHECK_FNS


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

    def fn_check_env_ent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["env_lines"])
        thr = u.int_in(d["min_ent_x100"], 100, 600)
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or thr is None:
            return u.inv(tid, "bad_input")
        hits = []
        best = 0
        for k, v in kv.items():
            ex = _shannon_x100(v)
            if ex > best:
                best = ex
            if len(v) >= 12 and ex >= thr:
                hits.append(k)
        hits.sort()
        return {"task_id": tid, "status": "valid", "key_count": len(kv), "max_ent_x100": best, "flagged_keys": hits, "secret_free": not hits}

    def fn_check_env_aut(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["envoy_yaml"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None:
            return u.inv(tid, "bad_input")
        fs = [x.strip() for x in kv.get("http_filters", "").split(",") if x.strip()]
        if not fs:
            return u.inv(tid, "bad_input")
        bad = []
        if kv.get("failure_mode_allow") != "false":
            bad.append("failure_mode_allow")
        has_ext = "envoy.filters.http.ext_authz" in fs
        has_rbac = "envoy.filters.http.rbac" in fs
        if not has_ext:
            bad.append("ext_authz_missing")
        if not has_rbac:
            bad.append("rbac_missing")
        if has_ext and has_rbac and fs.index("envoy.filters.http.ext_authz") > fs.index("envoy.filters.http.rbac"):
            bad.append("filter_order")
        if kv.get("rbac_action") != "ALLOW":
            bad.append("rbac_action")
        bad.sort()
        return {"task_id": tid, "status": "valid", "filter_count": len(fs), "fail_count": len(bad), "failed_checks": bad, "fail_closed": not bad}

    def fn_check_flc_syn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["falco_yaml"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or any(k not in kv for k in ("rule", "condition", "output", "priority")):
            return u.inv(tid, "bad_input")
        mset = {x.strip() for x in kv.get("macros", "").split(",") if x.strip()}
        skip = {"and", "or", "not", "eq", "ne", "in", "contains", "startswith"}
        um = sorted({
            t for raw_t in kv["condition"].split()
            for t in (raw_t.strip("()"),)
            if t and "." not in t and t not in skip and not t.startswith("'") and not (t.isascii() and t.isdigit()) and t not in mset
        })
        of = sorted({w[1:].rstrip("),") for w in kv["output"].split() if w.startswith("%") and len(w) > 1})
        pok = kv["priority"].upper() in {"EMERGENCY", "ALERT", "CRITICAL", "ERROR", "WARNING", "NOTICE", "INFO", "DEBUG"}
        return {"task_id": tid, "status": "valid", "rule_name": kv["rule"], "undef_macros": um, "output_fields": of, "prio_ok": pok, "falco_pass": bool(not um and of and pok)}

    def fn_check_fim_drf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        rb = _clean_line(d["baseline_tree"])
        rc = _clean_line(d["current_tree"])
        b = _parse_kv_semi(rb, "=") if rb is not None else None
        c = _parse_kv_semi(rc, "=") if rc is not None else None
        if b is None or c is None:
            return u.inv(tid, "bad_input")
        for mp in (b, c):
            if any((not k.startswith("/")) or (not _is_hex64(v)) for k, v in mp.items()):
                return u.inv(tid, "bad_input")
        add = sorted(k for k in c if k not in b)
        rem = sorted(k for k in b if k not in c)
        mod = sorted(k for k in b if k in c and b[k].lower() != c[k].lower())
        tot = len(add) + len(rem) + len(mod)
        return {"task_id": tid, "status": "valid", "added_paths": add, "removed_paths": rem, "modified_paths": mod, "drift_count": tot, "fim_clean": tot == 0}

    def fn_check_gcp_iam(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["iam_policy"])
        if raw is None:
            return u.inv(tid, "bad_input")
        bs = [r.strip() for r in raw.split(";") if r.strip()]
        if not bs:
            return u.inv(tid, "bad_input")
        pr, pb = set(), set()
        for b in bs:
            if "=" not in b:
                return u.inv(tid, "bad_input")
            r, ms = b.split("=", 1)
            r = r.strip()
            mems = [x.strip() for x in ms.split(",") if x.strip()]
            if not r.startswith("roles/") or not mems:
                return u.inv(tid, "bad_input")
            if r in ("roles/owner", "roles/editor", "roles/viewer"):
                pr.add(r)
            for m in mems:
                if m in ("allUsers", "allAuthenticatedUsers"):
                    pb.add(f"{r}@{m}")
        prl, pbl = sorted(pr), sorted(pb)
        return {"task_id": tid, "status": "valid", "binding_count": len(bs), "primitive_roles": prl, "public_bindings": pbl, "iam_pass": (not prl and not pbl)}

    CHECK_FNS = {
        ROUTES["env_ent"]: fn_check_env_ent,
        ROUTES["env_aut"]: fn_check_env_aut,
        ROUTES["flc_syn"]: fn_check_flc_syn,
        ROUTES["fim_drf"]: fn_check_fim_drf,
        ROUTES["gcp_iam"]: fn_check_gcp_iam,
    }

    _H1 = "a" * 64

    _H2 = "b" * 64

    _H3 = "c" * 64

    _H4 = "d" * 64
    return CHECK_FNS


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

    def fn_check_gcs_acl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["bucket_meta"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or "name" not in kv or kv.get("uniform_access") not in ("true", "false"):
            return u.inv(tid, "bad_input")
        acls = {x.strip() for x in kv.get("acl", "none").split(",") if x.strip() and x.strip() != "none"}
        kms = kv.get("kms_key", "none")
        bad = []
        if not kms.startswith("projects/"):
            bad.append("cmek_missing")
        if acls & {"allUsers", "allAuthenticatedUsers"}:
            bad.append("public_acl")
        if kv["uniform_access"] != "true":
            bad.append("uniform_access")
        return {"task_id": tid, "status": "valid", "bucket": kv["name"], "fail_count": len(bad), "failed_checks": bad, "gcs_pass": not bad}

    def fn_check_gha_oid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["trust_spec"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or "sub" not in kv or "aud" not in kv:
            return u.inv(tid, "bad_input")
        sub, aud = kv["sub"], kv["aud"]
        bad = []
        if not sub.startswith("repo:"):
            bad.append("missing_repo_prefix")
        if ":ref:refs/heads/" not in sub and ":environment:" not in sub:
            bad.append("unpinned_ref_or_env")
        if aud == "*":
            bad.append("wildcard_aud")
        if sub == "*" or sub.endswith(":*") or ":*:" in sub:
            bad.append("wildcard_sub")
        bad.sort()
        return {"task_id": tid, "status": "valid", "fail_count": len(bad), "failed_checks": bad, "oidc_pass": not bad}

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

    def fn_check_gha_inj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["workflow_steps"])
        if raw is None:
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in raw.split(";") if x.strip()]
        if not items:
            return u.inv(tid, "bad_input")
        bad = set()
        rc = 0
        for item in items:
            if item.startswith("run="):
                rc += 1
                res = _scan_gha_exprs(item[4:])
                if res is None:
                    return u.inv(tid, "bad_input")
                bad |= set(res)
            elif not item.startswith("uses="):
                return u.inv(tid, "bad_input")
        bl = sorted(bad)
        return {"task_id": tid, "status": "valid", "step_count": len(items), "run_count": rc, "untrusted_contexts": bl, "inject_safe": not bl}

    def fn_check_gh_app(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["app_manifest"])
        uraw = _clean_line(d["used_perms"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or uraw is None or "perms" not in kv or "webhook_url" not in kv:
            return u.inv(tid, "bad_input")
        ps = {}
        for e in [x.strip() for x in kv["perms"].split(",") if x.strip()]:
            if ":" not in e:
                return u.inv(tid, "bad_input")
            k, v = e.split(":", 1)
            if not k or v not in ("read", "write", "admin"):
                return u.inv(tid, "bad_input")
            ps[k] = v
        if not ps:
            return u.inv(tid, "bad_input")
        u_set = {x.strip() for x in uraw.split(",") if x.strip()}
        un = sorted(k for k in ps if k not in u_set)
        wok = kv["webhook_url"].startswith("https://")
        return {"task_id": tid, "status": "valid", "declared_count": len(ps), "unused_perms": un, "webhook_https": wok, "app_pass": (not un and wok)}

    def fn_check_gl_ci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        gone = [k for k in REQ_FIELDS[tid] if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(REQ_FIELDS[tid]):
            return u.inv(tid, "bad_input")
        raw = _clean_line(d["gitlab_yaml"])
        kv = _parse_kv_semi(raw, "=") if raw is not None else None
        if kv is None or "image" not in kv:
            return u.inv(tid, "bad_input")
        bad = []
        if "dind" in kv.get("services", "").lower():
            bad.append("dind_service")
        if kv.get("privileged") == "true":
            bad.append("privileged_runner")
        if kv.get("masked_vars") != "true":
            bad.append("unmasked_vars")
        if kv.get("protected_vars") != "true":
            bad.append("unprotected_vars")
        bad.sort()
        return {"task_id": tid, "status": "valid", "image": kv["image"], "fail_count": len(bad), "failed_checks": bad, "runner_pass": not bad}

    CHECK_FNS = {
        ROUTES["gcs_acl"]: fn_check_gcs_acl,
        ROUTES["gha_oid"]: fn_check_gha_oid,
        ROUTES["gha_inj"]: fn_check_gha_inj,
        ROUTES["gh_app"]: fn_check_gh_app,
        ROUTES["gl_ci"]: fn_check_gl_ci,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "etcd static pod YAML to CIS mTLS & auto-tls audit": "sec-cis-etcd-flag-audit",
  "kube-apiserver pod YAML to CIS Kubernetes benchmark audit": "sec-cis-k8s-apiserver-flags",
  "KubeletConfiguration YAML to CIS node-hardening diff": "sec-cis-kubelet-conf-audit",
  "Live sysctl -a dump to CIS kernel/network hardening diff": "sec-cis-linux-sysctl-audit",
  "clamscan / clamdscan log output to infection & DB-age report": "sec-clamav-scan-summary",
  "HTTP Set-Cookie header list to __Host-/__Secure- RFC audit": "sec-cookie-prefix-flag-audit",
  "CSP header + script hashes to strict-dynamic & base64 audit": "sec-csp-nonce-hash-lint",
  "DLP egress policy table to regex, MIME & exemption audit": "sec-dlp-egress-rule-lint",
  "DNSKEY, DS & RRSIG zone output to keytag & expiry audit": "sec-dnssec-ds-rrsig-audit",
  "Dockerfile AST to ARG/ENV secret & curl-pipe-shell audit": "sec-dockerfile-secret-arg",
  "Committed config/.env files to Shannon-entropy secret scan": "sec-dotenv-secret-entropy",
  "Envoy HttpFilter YAML to ext_authz & RBAC fail-closed audit": "sec-envoy-ext-authz-audit",
  "Falco detection rules YAML to macro & output field check": "sec-falco-rule-syntax-lint",
  "AIDE/FIM baseline vs current SHA-256 tree to drift report": "sec-fim-hash-drift-audit",
  "GCP IAM policy JSON to primitive-role & public-member audit": "sec-gcp-iam-binding-audit",
  "GCP GCS bucket metadata JSON to public ACL & CMEK audit": "sec-gcs-bucket-iam-acl",
  "GitHub Actions OIDC job + AWS/GCP trust policy to sub claim audit": "sec-gha-oidc-subject-claim",
  "GitHub Actions YAML to untrusted context injection scan": "sec-gha-script-injection",
  "GitHub App manifest JSON to unused permission & webhook audit": "sec-github-app-perm-audit",
  ".gitlab-ci.yml to privileged DinD & unprotected secret audit": "sec-gitlab-ci-runner-audit"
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
