#!/usr/bin/env python3
"""Deterministic renderer for sec-sops-config-rule-lint."""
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
  "sec-sops-config-rule-lint": "sec-sops-config-rule-lint",
  "sec-sri-script-tag-audit": "sec-sri-script-tag-audit",
  "sec-ssh-ca-principals-lint": "sec-ssh-ca-principals-lint",
  "sec-ssrf-egress-allowlist": "sec-ssrf-egress-allowlist",
  "sec-sudoers-visudo-audit": "sec-sudoers-visudo-audit",
  "sec-terraform-tfsec-waiver": "sec-terraform-tfsec-waiver",
  "sec-tls-pkcs12-chain-verify": "sec-tls-pkcs12-chain-verify",
  "sec-tls-rpt-dmarc-audit": "sec-tls-rpt-dmarc-audit",
  "sec-vault-hcl-policy-audit": "sec-vault-hcl-policy-audit",
  "sec-vault-lease-ttl-audit": "sec-vault-lease-ttl-audit",
  "sec-waf-rule-false-pos": "sec-waf-rule-false-pos",
  "sec-wasm-wasi-cap-audit": "sec-wasm-wasi-cap-audit",
  "sec-webhook-replay-guard": "sec-webhook-replay-guard",
  "sec-xml-xxe-parser-audit": "sec-xml-xxe-parser-audit",
  "sec-yara-rule-syntax-check": "sec-yara-rule-syntax-check",
  "sec-zero-trust-device-posture": "sec-zero-trust-device-posture",
  "secret-fp-triage": "secret-fp-triage",
  "sql-injection-sink-scan": "sql-injection-sink-scan",
  "sshd-config-harden": "sshd-config-harden",
  "tls-cipher-audit": "tls-cipher-audit"
}
REQ_FIELDS = {
  "sec-sops-config-rule-lint": [
    "rules_raw",
    "files_raw"
  ],
  "sec-sri-script-tag-audit": [
    "html_raw"
  ],
  "sec-ssh-ca-principals-lint": [
    "certs",
    "ttl_hrs",
    "max_ttl",
    "wild_prin"
  ],
  "sec-ssrf-egress-allowlist": [
    "entries",
    "imds_hits",
    "rfc1918",
    "wild_dom"
  ],
  "sec-sudoers-visudo-audit": [
    "sudoers_raw"
  ],
  "sec-terraform-tfsec-waiver": [
    "findings",
    "waived",
    "exp_waiv",
    "crit_open"
  ],
  "sec-tls-pkcs12-chain-verify": [
    "today",
    "certs"
  ],
  "sec-tls-rpt-dmarc-audit": [
    "dmarc_txt",
    "tlsrpt_txt"
  ],
  "sec-vault-hcl-policy-audit": [
    "hcl_raw"
  ],
  "sec-vault-lease-ttl-audit": [
    "mounts",
    "lease_hrs",
    "max_hrs",
    "audit_on"
  ],
  "sec-waf-rule-false-pos": [
    "alerts",
    "fp_cnt",
    "tuned_r",
    "block_cnt"
  ],
  "sec-wasm-wasi-cap-audit": [
    "mods",
    "preopen_d",
    "net_caps",
    "max_caps"
  ],
  "sec-webhook-replay-guard": [
    "hooks",
    "win_sec",
    "max_win",
    "ct_cmp"
  ],
  "sec-xml-xxe-parser-audit": [
    "lang",
    "code_raw"
  ],
  "sec-yara-rule-syntax-check": [
    "rules_src"
  ],
  "sec-zero-trust-device-posture": [
    "devices"
  ],
  "secret-fp-triage": [
    "hits",
    "true_pos",
    "test_fix",
    "rev_done"
  ],
  "sql-injection-sink-scan": [
    "lang",
    "code_raw"
  ],
  "sshd-config-harden": [
    "hosts",
    "root_off",
    "pw_off",
    "max_auth"
  ],
  "tls-cipher-audit": [
    "suites",
    "moz_ok",
    "weak_cbc",
    "min_ver"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-sops-config-rule-lint": [
    "files_raw",
    "rules_raw"
  ],
  "sec-sri-script-tag-audit": [
    "html_raw"
  ],
  "sec-ssh-ca-principals-lint": [
    "certs",
    "max_ttl",
    "ttl_hrs",
    "wild_prin"
  ],
  "sec-ssrf-egress-allowlist": [
    "entries",
    "imds_hits",
    "rfc1918",
    "wild_dom"
  ],
  "sec-sudoers-visudo-audit": [
    "sudoers_raw"
  ],
  "sec-terraform-tfsec-waiver": [
    "crit_open",
    "exp_waiv",
    "findings",
    "waived"
  ],
  "sec-tls-pkcs12-chain-verify": [
    "certs",
    "today"
  ],
  "sec-tls-rpt-dmarc-audit": [
    "dmarc_txt",
    "tlsrpt_txt"
  ],
  "sec-vault-hcl-policy-audit": [
    "hcl_raw"
  ],
  "sec-vault-lease-ttl-audit": [
    "audit_on",
    "lease_hrs",
    "max_hrs",
    "mounts"
  ],
  "sec-waf-rule-false-pos": [
    "alerts",
    "block_cnt",
    "fp_cnt",
    "tuned_r"
  ],
  "sec-wasm-wasi-cap-audit": [
    "max_caps",
    "mods",
    "net_caps",
    "preopen_d"
  ],
  "sec-webhook-replay-guard": [
    "ct_cmp",
    "hooks",
    "max_win",
    "win_sec"
  ],
  "sec-xml-xxe-parser-audit": [
    "code_raw",
    "lang"
  ],
  "sec-yara-rule-syntax-check": [
    "rules_src"
  ],
  "sec-zero-trust-device-posture": [
    "devices"
  ],
  "secret-fp-triage": [
    "hits",
    "rev_done",
    "test_fix",
    "true_pos"
  ],
  "sql-injection-sink-scan": [
    "code_raw",
    "lang"
  ],
  "sshd-config-harden": [
    "hosts",
    "max_auth",
    "pw_off",
    "root_off"
  ],
  "tls-cipher-audit": [
    "min_ver",
    "moz_ok",
    "suites",
    "weak_cbc"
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
        "sop_lnt": "sec-sops-config-rule-lint",
        "sri_tag": "sec-sri-script-tag-audit",
        "ssh_ca": "sec-ssh-ca-principals-lint",
        "ssr_egr": "sec-ssrf-egress-allowlist",
        "sud_aud": "sec-sudoers-visudo-audit",
    }

    def fn_render_sop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rraw = u.str_id(d["rules_raw"], 220)
        fraw = u.str_id(d["files_raw"], 220)
        if rraw is None or fraw is None:
            return u.inv(tid, "bad_input")
        rules = []
        raw_recs = []
        rbuf = []
        rdepth = 0
        for ch in rraw:
            if ch == "(":
                rdepth += 1
                rbuf.append(ch)
            elif ch == ")":
                if rdepth > 0:
                    rdepth -= 1
                rbuf.append(ch)
            elif ch == "|" and rdepth == 0:
                raw_recs.append("".join(rbuf))
                rbuf = []
            else:
                rbuf.append(ch)
        raw_recs.append("".join(rbuf))
        for rec in raw_recs:
            rec = rec.strip()
            if not rec:
                return u.inv(tid, "bad_input")
            kv = {}
            for part in rec.split(";"):
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if "path" not in kv or not set(kv).issubset({"path", "age", "kms", "pgp", "gcp_kms", "enc"}):
                return u.inv(tid, "bad_input")
            rules.append(kv)
        files = [f.strip() for f in fraw.split(",") if f.strip()]
        if not rules or not files:
            return u.inv(tid, "bad_input")

        def _glob_match(pat, path):
            norm = pat.replace(".*", "*")
            if norm.startswith("^"):
                norm = norm[1:]
            if norm.endswith("$"):
                norm = norm[:-1]
            parts = norm.split("*")
            if len(parts) == 1:
                return path == norm
            if not path.startswith(parts[0]) or not path.endswith(parts[-1]):
                return False
            pos = len(parts[0])
            end = len(path) - len(parts[-1])
            if pos > end:
                return False
            for mid in parts[1:-1]:
                if not mid:
                    continue
                idx = path.find(mid, pos, end)
                if idx < 0:
                    return False
                pos = idx + len(mid)
            return True

        finds = set()
        key_names = ("age", "kms", "pgp", "gcp_kms")
        for r in rules:
            if not any(k in r for k in key_names):
                finds.add("missing_key")
            if r["path"] in (".*", "*", "^.*$"):
                finds.add("overbroad_path_regex")
            if "enc" in r and r["enc"] in (".*", "*", "^.*$"):
                finds.add("weak_enc_regex")
        uncov = []
        cov = 0
        for fp in files:
            matched = False
            for r in rules:
                if any(k in r for k in key_names) and _glob_match(r["path"], fp):
                    matched = True
                    break
            if matched:
                cov += 1
            else:
                uncov.append(fp)
        if uncov:
            finds.add("uncovered_file")
        uncov.sort()
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(rules),
            "file_count": len(files),
            "covered_count": cov,
            "uncovered_files": uncov,
            "findings": flist,
            "lint_pass": len(flist) == 0,
        }

    def fn_render_sri(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["html_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        cdn_n = 0
        sri_n = 0
        inl_n = 0
        finds = set()
        tags = [t.strip() for t in raw.split("|") if t.strip()]
        if not tags:
            return u.inv(tid, "bad_input")
        for tg in tags:
            if not tg.startswith("<") or ">" not in tg:
                return u.inv(tid, "bad_input")
            head = tg[1:tg.find(">")].strip()
            if head.endswith("/"):
                head = head[:-1].strip()
            toks = head.split()
            if not toks:
                return u.inv(tid, "bad_input")
            tname = toks[0].lower()
            if tname not in ("script", "link"):
                return u.inv(tid, "bad_input")
            attrs = {}
            for tok in toks[1:]:
                if "=" in tok:
                    ak, av = tok.split("=", 1)
                    if len(av) >= 2 and av[0] == av[-1] and av[0] in ("'", '"'):
                        av = av[1:-1]
                    attrs[ak.lower()] = av
                else:
                    attrs[tok.lower()] = ""
            url = ""
            if tname == "script":
                if "src" not in attrs:
                    inl_n += 1
                    finds.add("inline_script")
                    continue
                url = attrs["src"]
            elif tname == "link":
                if attrs.get("rel", "").lower() != "stylesheet" or "href" not in attrs:
                    continue
                url = attrs["href"]
            if url.startswith(("'", '"')) or url.endswith(("'", '"')):
                return u.inv(tid, "bad_input")
            is_ext = url.startswith("https://") or url.startswith("http://") or url.startswith("//")
            if not is_ext:
                continue
            cdn_n += 1
            if url.startswith("http://"):
                finds.add("insecure_cdn_http")
            integ = attrs.get("integrity", "")
            good_sri = False
            for alg in ("sha256-", "sha384-", "sha512-"):
                if integ.startswith(alg) and len(integ) >= len(alg) + 8:
                    good_sri = True
                    break
            if not integ:
                finds.add("missing_sri")
            elif not good_sri:
                finds.add("weak_or_bad_sri")
            else:
                sri_n += 1
            co = attrs.get("crossorigin", "").lower()
            if co not in ("anonymous", "use-credentials"):
                finds.add("missing_crossorigin")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "cdn_count": cdn_n,
            "sri_ok_count": sri_n,
            "inline_count": inl_n,
            "findings": flist,
            "sri_pass": len(flist) == 0,
        }

    def fn_render_sca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["certs"], 1, 50000)
        th = u.int_in(d["ttl_hrs"], 1, 8760)
        mt = u.int_in(d["max_ttl"], 1, 8760)
        wp = u.int_in(d["wild_prin"], 0, 50000)
        if None in (ct, th, mt, wp) or wp > ct:
            return u.inv(tid, "bad_input")
        over = max(0, th - mt)
        wbps = u.div_he(wp * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "ttl_excess": over,
            "wild_bps": wbps,
            "ca_pass": over == 0 and wp == 0,
        }

    def fn_render_ssr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["entries"], 1, 50000)
        im = u.int_in(d["imds_hits"], 0, 50000)
        rf = u.int_in(d["rfc1918"], 0, 50000)
        wd = u.int_in(d["wild_dom"], 0, 50000)
        if None in (en, im, rf, wd) or im + rf > en or wd > en:
            return u.inv(tid, "bad_input")
        bad = im + rf + wd
        safe = max(0, en - im - rf)
        sbps = u.div_he(safe * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_hits": bad,
            "safe_bps": sbps,
            "egress_safe": bad == 0,
        }

    def fn_render_sud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["sudoers_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        gtfo = {"/bin/sh", "/bin/bash", "/usr/bin/vim", "/usr/bin/vi", "/usr/bin/less", "/usr/bin/python3", "/usr/bin/env", "/usr/bin/find"}
        rcnt = 0
        np_n = 0
        wc_n = 0
        finds = set()
        for line in raw.split("|"):
            s = line.strip()
            if not s or s.startswith("#") or s.startswith("Defaults "):
                continue
            toks = s.split(None, 1)
            if len(toks) != 2 or "=" not in toks[1]:
                return u.inv(tid, "bad_input")
            rest = toks[1].strip()
            eq = rest.find("=")
            host_p = rest[:eq].strip()
            rhs = rest[eq + 1:].strip()
            if not host_p or not rhs:
                return u.inv(tid, "bad_input")
            runas = "root"
            if rhs.startswith("("):
                cl = rhs.find(")")
                if cl <= 1:
                    return u.inv(tid, "bad_input")
                runas = rhs[1:cl].strip()
                rhs = rhs[cl + 1:].strip()
            if not rhs:
                return u.inv(tid, "bad_input")
            rcnt += 1
            cmd_tags = ("NOPASSWD:", "PASSWD:", "NOEXEC:", "EXEC:", "SETENV:", "NOSETENV:")
            has_np = False
            for cmd in rhs.split(","):
                c = cmd.strip()
                if not c:
                    return u.inv(tid, "bad_input")
                while True:
                    mtag = None
                    for tg in cmd_tags:
                        if c.startswith(tg):
                            mtag = tg
                            break
                    if mtag is None:
                        break
                    if mtag == "NOPASSWD:":
                        has_np = True
                    c = c[len(mtag):].strip()
                if not c:
                    return u.inv(tid, "bad_input")
                exe = c.split()[0]
                if exe == "ALL":
                    if "ALL" in runas or "root" in runas:
                        finds.add("root_all_rule")
                else:
                    if not exe.startswith("/"):
                        finds.add("relative_cmd_path")
                    if "*" in c or "?" in c:
                        wc_n += 1
                        finds.add("wildcard_binary")
                    if exe in gtfo:
                        finds.add("shell_escape_bin")
            if has_np:
                np_n += 1
                finds.add("nopasswd_rule")
        if rcnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": rcnt,
            "nopasswd_count": np_n,
            "wildcard_count": wc_n,
            "findings": flist,
            "sudo_clean": len(flist) == 0,
        }

    RENDER_FNS = {
        "sec-sops-config-rule-lint": fn_render_sop,
        "sec-sri-script-tag-audit": fn_render_sri,
        "sec-ssh-ca-principals-lint": fn_render_sca,
        "sec-ssrf-egress-allowlist": fn_render_ssr,
        "sec-sudoers-visudo-audit": fn_render_sud,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "tfs_wav": "sec-terraform-tfsec-waiver",
        "tls_chn": "sec-tls-pkcs12-chain-verify",
        "dmk_rpt": "sec-tls-rpt-dmarc-audit",
        "vlt_hcl": "sec-vault-hcl-policy-audit",
        "vlt_ttl": "sec-vault-lease-ttl-audit",
    }

    def fn_render_tfs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["findings"], 1, 100000)
        wv = u.int_in(d["waived"], 0, 100000)
        ew = u.int_in(d["exp_waiv"], 0, 100000)
        co = u.int_in(d["crit_open"], 0, 100000)
        if None in (fn, wv, ew, co) or wv > fn or ew > wv or co > fn:
            return u.inv(tid, "bad_input")
        act_w = wv - ew
        unw = fn - act_w
        wbps = u.div_he(act_w * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "active_waiv": act_w,
            "unwaived": unw,
            "waiv_bps": wbps,
            "gate_pass": ew == 0 and co == 0,
        }

    def fn_render_chn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        td = u.parse_date(d["today"])
        raw = u.str_id(d["certs"], 220)
        if td is None or raw is None:
            return u.inv(tid, "bad_input")
        valid_ku = {"digitalSignature", "keyEncipherment", "keyCertSign", "cRLSign"}
        rows = []
        seen_cn = set()
        ca_cns = set()
        has_leaf = False
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 5:
                return u.inv(tid, "bad_input")
            role, cn, iss, ku_s, na_s = cols
            if role not in ("leaf", "intermediate", "root") or not cn or not iss or cn in seen_cn:
                return u.inv(tid, "bad_input")
            na = u.parse_date(na_s)
            if na is None:
                return u.inv(tid, "bad_input")
            kus = [k.strip() for k in ku_s.split(",") if k.strip()]
            if not kus or any(k not in valid_ku for k in kus):
                return u.inv(tid, "bad_input")
            seen_cn.add(cn)
            if role == "leaf":
                has_leaf = True
            else:
                ca_cns.add(cn)
            rows.append((role, cn, iss, set(kus), na))
        if not rows or not has_leaf:
            return u.inv(tid, "bad_input")
        ku_fail = []
        broken = []
        exp_soon = []
        min_d = None
        for role, cn, iss, kuset, na in rows:
            if role == "leaf" and "digitalSignature" not in kuset:
                ku_fail.append(cn)
            if role in ("intermediate", "root") and "keyCertSign" not in kuset:
                ku_fail.append(cn)
            if role in ("leaf", "intermediate") and iss not in ca_cns:
                broken.append(cn)
            dl = (na - td).days
            if min_d is None or dl < min_d:
                min_d = dl
            if dl < 30:
                exp_soon.append(cn)
        ku_fail.sort()
        broken.sort()
        exp_soon.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "cert_count": len(rows),
            "ku_failures": ku_fail,
            "broken_links": broken,
            "expiring_soon": exp_soon,
            "min_days_left": min_d,
            "chain_pass": (not ku_fail) and (not broken) and (not exp_soon),
        }

    def fn_render_dmk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dm_raw = u.str_id(d["dmarc_txt"], 220)
        tl_raw = u.str_id(d["tlsrpt_txt"], 220)
        if dm_raw is None or tl_raw is None:
            return u.inv(tid, "bad_input")
        dm = {}
        for seg in dm_raw.split(";"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip().lower(), v.strip()
            if not k or not v or k in dm:
                return u.inv(tid, "bad_input")
            dm[k] = v
        tl = {}
        for seg in tl_raw.split(";"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip().lower(), v.strip()
            if not k or not v or k in tl:
                return u.inv(tid, "bad_input")
            tl[k] = v
        if dm.get("v") != "DMARC1" or tl.get("v") != "TLSRPTv1":
            return u.inv(tid, "bad_input")
        pol = dm.get("p", "")
        if pol not in ("none", "quarantine", "reject"):
            return u.inv(tid, "bad_input")
        pct_s = dm.get("pct", "100")
        if not u.digits(pct_s) or not (0 <= int(pct_s) <= 100):
            return u.inv(tid, "bad_input")
        pct = int(pct_s)
        finds = []
        if pol == "none":
            finds.append("weak_dmarc_policy")
        if pct < 100:
            finds.append("partial_pct")
        drua = [x.strip() for x in dm.get("rua", "").split(",") if x.strip().startswith("mailto:") and "@" in x]
        if not drua:
            finds.append("missing_dmarc_rua")
        trua = [x.strip() for x in tl.get("rua", "").split(",") if (x.strip().startswith("mailto:") and "@" in x) or x.strip().startswith("https://")]
        if not trua:
            finds.append("missing_tlsrpt_rua")
        finds.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "dmarc_policy": pol,
            "dmarc_pct": pct,
            "dmarc_rua_count": len(drua),
            "tlsrpt_rua_count": len(trua),
            "findings": finds,
            "dmarc_pass": len(finds) == 0,
        }

    def fn_render_vhc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["hcl_raw"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        valid_caps = {"create", "read", "update", "patch", "delete", "list", "sudo", "deny"}
        pcnt = 0
        sudo_n = 0
        wild_n = 0
        finds = set()
        for blk in raw.split("|"):
            s = blk.strip()
            if not s:
                return u.inv(tid, "bad_input")
            if not s.startswith("path '") or "{" not in s or not s.endswith("}"):
                return u.inv(tid, "bad_input")
            q2 = s.find("'", 6)
            if q2 <= 6:
                return u.inv(tid, "bad_input")
            pth = s[6:q2]
            lb = s.find("{", q2)
            if lb < 0 or s[q2 + 1:lb].strip():
                return u.inv(tid, "bad_input")
            inner = s[lb + 1:-1].strip()
            if "{" in inner or "}" in inner:
                return u.inv(tid, "bad_input")
            if not inner.startswith("capabilities") or "=" not in inner or "[" not in inner or "]" not in inner:
                return u.inv(tid, "bad_input")
            b1 = inner.find("[")
            b2 = inner.find("]", b1)
            if b2 < 0 or inner[b2 + 1:].strip():
                return u.inv(tid, "bad_input")
            lhs = inner[:b1].strip()
            if "=" not in lhs:
                return u.inv(tid, "bad_input")
            lk, lv = lhs.split("=", 1)
            if lk.strip() != "capabilities" or lv.strip():
                return u.inv(tid, "bad_input")
            caps = [c.strip().strip("'") for c in inner[b1 + 1:b2].split(",") if c.strip()]
            if not caps or any(c not in valid_caps for c in caps):
                return u.inv(tid, "bad_input")
            pcnt += 1
            cset = set(caps)
            if "sudo" in cset:
                sudo_n += 1
                finds.add("sudo_capability")
            has_w = ("*" in pth) or ("+" in pth)
            if has_w:
                wild_n += 1
                finds.add("wildcard_path")
            if pth in ("*", "sys/*", "auth/*"):
                finds.add("root_wildcard")
            if "*" in pth and "delete" in cset:
                finds.add("broad_delete")
        if pcnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "path_count": pcnt,
            "sudo_count": sudo_n,
            "wildcard_count": wild_n,
            "findings": flist,
            "policy_ok": len(flist) == 0,
        }

    def fn_render_vtl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["mounts"], 1, 5000)
        lh = u.int_in(d["lease_hrs"], 1, 8760)
        mh = u.int_in(d["max_hrs"], 1, 8760)
        ao = u.int_in(d["audit_on"], 0, 5000)
        if None in (mt, lh, mh, ao) or ao > mt:
            return u.inv(tid, "bad_input")
        ov = max(0, lh - mh)
        abps = u.div_he(ao * 10000, mt)
        return {
            "task_id": tid,
            "status": "valid",
            "ttl_excess": ov,
            "audit_bps": abps,
            "vault_ok": ov == 0 and ao == mt,
        }

    RENDER_FNS = {
        "sec-terraform-tfsec-waiver": fn_render_tfs,
        "sec-tls-pkcs12-chain-verify": fn_render_chn,
        "sec-tls-rpt-dmarc-audit": fn_render_dmk,
        "sec-vault-hcl-policy-audit": fn_render_vhc,
        "sec-vault-lease-ttl-audit": fn_render_vtl,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "waf_fp": "sec-waf-rule-false-pos",
        "wsm_cap": "sec-wasm-wasi-cap-audit",
        "whk_rpl": "sec-webhook-replay-guard",
        "xml_xxe": "sec-xml-xxe-parser-audit",
        "yar_syn": "sec-yara-rule-syntax-check",
    }

    def fn_render_waf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        al = u.int_in(d["alerts"], 1, 10**7)
        fp = u.int_in(d["fp_cnt"], 0, 10**7)
        tr = u.int_in(d["tuned_r"], 0, 50000)
        bc = u.int_in(d["block_cnt"], 0, 10**7)
        if None in (al, fp, tr, bc) or fp > al or bc > al:
            return u.inv(tid, "bad_input")
        tp = al - fp
        fbps = u.div_he(fp * 10000, al)
        return {
            "task_id": tid,
            "status": "valid",
            "true_alerts": tp,
            "fp_bps": fbps,
            "needs_tuning": fbps > 500,
        }

    def fn_render_wsm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["mods"], 1, 5000)
        pd = u.int_in(d["preopen_d"], 0, 50000)
        nc_ = u.int_in(d["net_caps"], 0, 50000)
        mc = u.int_in(d["max_caps"], 0, 50000)
        if None in (md, pd, nc_, mc):
            return u.inv(tid, "bad_input")
        tot = pd + nc_
        ex = max(0, tot - mc)
        avg = u.div_he(tot * 100, md)
        return {
            "task_id": tid,
            "status": "valid",
            "total_caps": tot,
            "excess_caps": ex,
            "caps_x100": avg,
            "sandbox_ok": ex == 0,
        }

    def fn_render_whk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hk = u.int_in(d["hooks"], 1, 10000)
        ws = u.int_in(d["win_sec"], 1, 86400)
        mw = u.int_in(d["max_win"], 1, 86400)
        ct = u.int_in(d["ct_cmp"], 0, 10000)
        if None in (hk, ws, mw, ct) or ct > hk:
            return u.inv(tid, "bad_input")
        ov = max(0, ws - mw)
        cbps = u.div_he(ct * 10000, hk)
        return {
            "task_id": tid,
            "status": "valid",
            "win_excess": ov,
            "ct_bps": cbps,
            "guard_pass": ov == 0 and ct == hk,
        }

    def fn_render_xml(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lang = u.str_id(d["lang"], 16)
        raw = u.str_id(d["code_raw"], 220)
        if lang not in ("python", "java", "go") or raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        joined = "\n".join(lines)
        low = joined.lower()
        finds = []
        if lang == "python":
            if any(t in joined for t in ("xml.etree", "xml.dom", "xml.sax", "xml.parsers")) and "defusedxml" not in joined:
                finds.append("stdlib_xml_unhardened")
            if "lxml" in low and "resolve_entities=false" not in low:
                finds.append("lxml_resolve_entities")
            if "load_dtd=true" in low:
                finds.append("dtd_enabled")
            diff = "none" if not finds else "use defusedxml or resolve_entities=False,load_dtd=False"
        elif lang == "java":
            def _jval(ll, key):
                pos = ll.find(key)
                if pos < 0:
                    return None
                rest = ll[pos + len(key):]
                sep = rest.find(",")
                if sep < 0:
                    sep = rest.find("=")
                if sep < 0:
                    return None
                tail = rest[sep + 1:]
                rp = tail.find(")")
                if rp >= 0:
                    tail = tail[:rp]
                return tail.strip().rstrip(";").strip()

            doctype_ok = False
            ext_ok = False
            for ln in lines:
                ll = ln.lower()
                for dk in ("disallow-doctype-decl", "disallow_doctype"):
                    if dk in ll:
                        v = _jval(ll, dk)
                        doctype_ok = v in ("true", "boolean.true")
                if "external-general-entities" in ll:
                    v = _jval(ll, "external-general-entities")
                    ext_ok = v in ("false", "boolean.false")
                if "access_external_dtd" in ll:
                    v = _jval(ll, "access_external_dtd")
                    ext_ok = v in ('""', "''", "false", "boolean.false")
            if not doctype_ok:
                finds.append("missing_disallow_doctype")
            if not ext_ok:
                finds.append("external_entities_open")
            if "setxincludeaware(true)" in low:
                finds.append("xinclude_open")
            diff = "none" if not finds else "setFeature(disallow-doctype-decl,true);setXIncludeAware(false)"
        else:
            custom_ent = False
            for ln in lines:
                for st in ln.split(";"):
                    sl = st.lower()
                    idx = sl.find(".entity")
                    if idx < 0:
                        continue
                    aft = sl[idx + len(".entity"):].strip()
                    if aft.startswith("=") and not aft.startswith("=="):
                        rhs_v = aft[1:].strip()
                        if "//" in rhs_v:
                            rhs_v = rhs_v.split("//", 1)[0].strip()
                        if rhs_v != "nil":
                            custom_ent = True
                    elif not aft.startswith(("==", "!=")) and "=" in aft:
                        custom_ent = True
            if custom_ent:
                finds.append("custom_entity_map")
            if "strict = false" in low or "strict=false" in low:
                finds.append("non_strict_xml")
            diff = "none" if not finds else "keep Decoder.Strict=true and Entity=nil"
        finds.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "lang": lang,
            "line_count": len(lines),
            "findings": finds,
            "safe_diff": diff,
            "xxe_safe": len(finds) == 0,
        }

    def fn_render_yar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["rules_src"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        ok_mods = {"nocase", "wide", "ascii", "fullword", "xor", "base64", "private"}
        seen_rules = set()
        dup_rules = set()
        bad_mods = set()
        undef = set()
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            rname, s_csv, c_csv = cols
            if not rname or not (rname[0].isalpha() or rname[0] == "_") or not all(ch.isalnum() or ch == "_" for ch in rname):
                return u.inv(tid, "bad_input")
            if rname in seen_rules:
                dup_rules.add(rname)
            seen_rules.add(rname)
            cnt += 1
            defined = set()
            for item in s_csv.split(","):
                it = item.strip()
                if not it or ":" not in it:
                    return u.inv(tid, "bad_input")
                sid_t, mod_s = it.split(":", 1)
                sid_t, mod_s = sid_t.strip(), mod_s.strip()
                if len(sid_t) < 2 or sid_t[0] != "$" or not all(ch.isalnum() or ch == "_" for ch in sid_t[1:]):
                    return u.inv(tid, "bad_input")
                defined.add(sid_t)
                if mod_s != "none":
                    mlist = [m.strip() for m in mod_s.split("+") if m.strip()]
                    if not mlist:
                        return u.inv(tid, "bad_input")
                    mset = set(mlist)
                    if any(m not in ok_mods for m in mset) or ("xor" in mset and "base64" in mset):
                        bad_mods.add(rname + ":" + sid_t)
            if not defined:
                return u.inv(tid, "bad_input")
            for ref in c_csv.split(","):
                rf = ref.strip()
                if len(rf) < 2 or rf[0] != "$" or not all(ch.isalnum() or ch == "_" for ch in rf[1:]):
                    return u.inv(tid, "bad_input")
                if rf not in defined:
                    undef.add(rname + ":" + rf)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        dups = sorted(dup_rules)
        bmods = sorted(bad_mods)
        urefs = sorted(undef)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": cnt,
            "dup_rules": dups,
            "bad_modifiers": bmods,
            "undef_refs": urefs,
            "syntax_ok": (not dups) and (not bmods) and (not urefs),
        }

    RENDER_FNS = {
        "sec-waf-rule-false-pos": fn_render_waf,
        "sec-wasm-wasi-cap-audit": fn_render_wsm,
        "sec-webhook-replay-guard": fn_render_whk,
        "sec-xml-xxe-parser-audit": fn_render_xml,
        "sec-yara-rule-syntax-check": fn_render_yar,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "zt_dev": "sec-zero-trust-device-posture",
        "sec_fpt": "secret-fp-triage",
        "sql_snk": "sql-injection-sink-scan",
        "ssh_hrd": "sshd-config-harden",
        "tls_cph": "tls-cipher-audit",
    }

    def fn_render_ztd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["devices"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        seen = set()
        no_edr = []
        unenc = []
        stale = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            host, edr, enc, age_s = cols
            if not host or host in seen or not all(ch.isalnum() or ch in "_-." for ch in host):
                return u.inv(tid, "bad_input")
            if edr not in ("0", "1") or enc not in ("0", "1"):
                return u.inv(tid, "bad_input")
            age = u.csv_int(age_s, 0, 365)
            if age is None:
                return u.inv(tid, "bad_input")
            seen.add(host)
            cnt += 1
            if edr == "0":
                no_edr.append(host)
            if enc == "0":
                unenc.append(host)
            if age > 14:
                stale.append(host)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        no_edr.sort()
        unenc.sort()
        stale.sort()
        passed = 3 * cnt - len(no_edr) - len(unenc) - len(stale)
        return {
            "task_id": tid,
            "status": "valid",
            "device_count": cnt,
            "no_edr": no_edr,
            "unencrypted": unenc,
            "stale_patch": stale,
            "posture_bps": u.div_he(passed * 10000, 3 * cnt),
            "zt_ready": (not no_edr) and (not unenc) and (not stale),
        }

    def fn_render_fpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ht = u.int_in(d["hits"], 1, 100000)
        tp = u.int_in(d["true_pos"], 0, 100000)
        tf = u.int_in(d["test_fix"], 0, 100000)
        rv = u.int_in(d["rev_done"], 0, 100000)
        if None in (ht, tp, tf, rv) or tp + tf > ht or rv > tp:
            return u.inv(tid, "bad_input")
        pend = tp - rv
        tbps = u.div_he(tp * 10000, ht)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_rev": pend,
            "tp_bps": tbps,
            "all_revoked": pend == 0,
        }

    def fn_render_sql(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lang = u.str_id(d["lang"], 16)
        raw = u.str_id(d["code_raw"], 220)
        if lang not in ("python", "js") or raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_input")
        qcnt = 0
        pcnt = 0
        scnt = 0
        finds = set()
        sinks = ("execute(", "executemany(", "query(", "raw(")
        def _has_fstr(s_low):
            for pref in ("f'", 'f"', "fr'", 'fr"', "rf'", 'rf"'):
                start = 0
                while True:
                    i = s_low.find(pref, start)
                    if i < 0:
                        break
                    if i == 0 or not (s_low[i - 1].isalnum() or s_low[i - 1] == "_"):
                        return True
                    start = i + 1
            return False

        def _sink_args(line, line_low):
            best = None
            for sk in sinks:
                idx = line_low.find(sk)
                if idx >= 0:
                    pos = idx + len(sk)
                    if best is None or pos < best:
                        best = pos
            if best is None:
                return []
            args = []
            buf = []
            q = None
            esc = False
            depth = 0
            for ch in line[best:]:
                if q is not None:
                    buf.append(ch)
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == q:
                        q = None
                else:
                    if ch in ("'", '"', "`"):
                        q = ch
                        buf.append(ch)
                    elif ch in "([{":
                        depth += 1
                        buf.append(ch)
                    elif ch in ")]}":
                        if depth == 0 and ch == ")":
                            break
                        if depth > 0:
                            depth -= 1
                        buf.append(ch)
                    elif ch == "," and depth == 0:
                        args.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(ch)
            tail = "".join(buf).strip()
            if tail or args:
                args.append(tail)
            return args

        def _outside_quotes(expr):
            out = []
            q = None
            esc = False
            for ch in expr:
                if q is not None:
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == q:
                        q = None
                else:
                    if ch in ("'", '"', "`"):
                        q = ch
                    else:
                        out.append(ch)
            return "".join(out)

        def _has_named_ph(expr):
            in_brace = 0
            for i, ch in enumerate(expr):
                if ch == "{":
                    in_brace += 1
                elif ch == "}":
                    if in_brace > 0:
                        in_brace -= 1
                elif ch == ":" and in_brace == 0 and i + 1 < len(expr) and (expr[i + 1].isalpha() or expr[i + 1] == "_"):
                    return True
            return False

        for ln in lines:
            low = ln.lower()
            if not any(s in low for s in sinks):
                continue
            qcnt += 1
            sargs = _sink_args(ln, low)
            arg0 = sargs[0] if sargs else ln
            out0 = _outside_quotes(arg0)
            bad = False
            if _has_fstr(low) or ("`" in ln and "${" in ln):
                finds.add("fstring_sql")
                bad = True
            has_q = ("'" in arg0) or ('"' in arg0)
            if (any(p in ln for p in ("' +", '" +', "+ '", '+ "')) or (has_q and "+" in out0)) and any(kw in low for kw in ("select ", "insert ", "update ", "delete ")):
                finds.add("concat_sql")
                bad = True
            if ".format(" in low or "' %" in ln or '" %' in ln or (has_q and "%" in out0):
                finds.add("format_sql")
                bad = True
            if bad:
                scnt += 1
            elif len(sargs) >= 2 and sargs[1] and (any(ph in arg0 for ph in ("?", "%s", "$1")) or _has_named_ph(arg0)):
                pcnt += 1
            else:
                scnt += 1
                finds.add("unparameterized_sql")
        if qcnt == 0:
            return u.inv(tid, "bad_input")
        flist = sorted(finds)
        return {
            "task_id": tid,
            "status": "valid",
            "query_count": qcnt,
            "param_count": pcnt,
            "sink_count": scnt,
            "findings": flist,
            "fix_hint": "none" if scnt == 0 else "use_bound_params",
            "sqli_safe": scnt == 0,
        }

    def fn_render_shd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hs = u.int_in(d["hosts"], 1, 50000)
        ro = u.int_in(d["root_off"], 0, 50000)
        po = u.int_in(d["pw_off"], 0, 50000)
        ma = u.int_in(d["max_auth"], 1, 20)
        if None in (hs, ro, po, ma) or ro > hs or po > hs:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, hs)
        pbps = u.div_he(po * 10000, hs)
        return {
            "task_id": tid,
            "status": "valid",
            "root_off_bps": rbps,
            "pw_off_bps": pbps,
            "cis_ssh": ro == hs and po == hs and ma <= 4,
        }

    def fn_render_cph(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["suites"], 1, 200)
        mo = u.int_in(d["moz_ok"], 0, 200)
        wc = u.int_in(d["weak_cbc"], 0, 200)
        mv = u.int_in(d["min_ver"], 10, 15)
        if None in (st, mo, wc, mv) or mo > st or wc > st:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mo * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "moz_bps": mbps,
            "non_moz": st - mo,
            "tls_pass": mo == st and wc == 0 and mv >= 12,
        }

    RENDER_FNS = {
        "sec-zero-trust-device-posture": fn_render_ztd,
        "secret-fp-triage": fn_render_fpt,
        "sql-injection-sink-scan": fn_render_sql,
        "sshd-config-harden": fn_render_shd,
        "tls-cipher-audit": fn_render_cph,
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
