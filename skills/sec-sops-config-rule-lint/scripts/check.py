#!/usr/bin/env python3
"""Clean-room independent verifier for sec-sops-config-rule-lint."""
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

    def fn_check_sop(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        rt = u.str_id(d["rules_raw"], 220)
        ft = u.str_id(d["files_raw"], 220)
        if rt is None or ft is None:
            return u.inv(tid, "bad_input")
        rlist = []
        blocks = []
        cur_b = []
        pdep = 0
        for ch in rt:
            if ch == "(":
                pdep += 1
                cur_b.append(ch)
            elif ch == ")":
                pdep = pdep - 1 if pdep > 0 else 0
                cur_b.append(ch)
            elif ch == "|" and pdep == 0:
                blocks.append("".join(cur_b))
                cur_b = []
            else:
                cur_b.append(ch)
        blocks.append("".join(cur_b))
        for blk in blocks:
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
            if "path" not in mp or not set(mp).issubset({"path", "age", "kms", "pgp", "gcp_kms", "enc"}):
                return u.inv(tid, "bad_input")
            rlist.append(mp)
        flist_in = [x.strip() for x in ft.split(",") if x.strip()]
        if not rlist or not flist_in:
            return u.inv(tid, "bad_input")

        def _m(p, s):
            g = p.replace(".*", "*")
            if g.startswith("^"):
                g = g[1:]
            if g.endswith("$"):
                g = g[:-1]
            segs = g.split("*")
            if len(segs) == 1:
                return s == g
            head, tail = segs[0], segs[-1]
            if not (s.startswith(head) and s.endswith(tail)) or len(head) + len(tail) > len(s):
                return False
            cur = len(head)
            lim = len(s) - len(tail)
            for m in segs[1:-1]:
                if m:
                    j = s.find(m, cur, lim)
                    if j == -1:
                        return False
                    cur = j + len(m)
            return True

        issues = set()
        kset = {"age", "kms", "pgp", "gcp_kms"}
        for r in rlist:
            if not (set(r) & kset):
                issues.add("missing_key")
            if r["path"] in (".*", "*", "^.*$"):
                issues.add("overbroad_path_regex")
            if r.get("enc") in (".*", "*", "^.*$"):
                issues.add("weak_enc_regex")
        miss_f = []
        hit = 0
        for f in flist_in:
            if any((set(r) & kset) and _m(r["path"], f) for r in rlist):
                hit += 1
            else:
                miss_f.append(f)
        if miss_f:
            issues.add("uncovered_file")
        miss_f.sort()
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(rlist),
            "file_count": len(flist_in),
            "covered_count": hit,
            "uncovered_files": miss_f,
            "findings": out_f,
            "lint_pass": not out_f,
        }

    def fn_check_sri(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["html_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.split("|") if x.strip()]
        if not items:
            return u.inv(tid, "bad_input")
        ncdn = 0
        nsri = 0
        ninl = 0
        issues = set()
        for seg in items:
            gt = seg.find(">")
            if not seg.startswith("<") or gt <= 1:
                return u.inv(tid, "bad_input")
            inner = seg[1:gt].strip()
            if inner.endswith("/"):
                inner = inner[:-1].strip()
            parts = inner.split()
            if not parts or parts[0].lower() not in ("script", "link"):
                return u.inv(tid, "bad_input")
            tag = parts[0].lower()
            amap = {}
            for p in parts[1:]:
                eq = p.find("=")
                if eq > 0:
                    val = p[eq + 1:]
                    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                        val = val[1:-1]
                    amap[p[:eq].lower()] = val
                else:
                    amap[p.lower()] = ""
            href = ""
            if tag == "script":
                if "src" not in amap:
                    ninl += 1
                    issues.add("inline_script")
                    continue
                href = amap["src"]
            else:
                if amap.get("rel", "").lower() != "stylesheet" or "href" not in amap:
                    continue
                href = amap["href"]
            if href.startswith(("'", '"')) or href.endswith(("'", '"')):
                return u.inv(tid, "bad_input")
            if not href.startswith(("https://", "http://", "//")):
                continue
            ncdn += 1
            if href.startswith("http://"):
                issues.add("insecure_cdn_http")
            ig = amap.get("integrity", "")
            if not ig:
                issues.add("missing_sri")
            elif any(ig.startswith(pf) and len(ig) >= len(pf) + 8 for pf in ("sha256-", "sha384-", "sha512-")):
                nsri += 1
            else:
                issues.add("weak_or_bad_sri")
            if amap.get("crossorigin", "").lower() not in ("anonymous", "use-credentials"):
                issues.add("missing_crossorigin")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "cdn_count": ncdn,
            "sri_ok_count": nsri,
            "inline_count": ninl,
            "findings": out_f,
            "sri_pass": not out_f,
        }

    def fn_check_sca(tid, d, u):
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
        c = u.int_in(d["certs"], 1, 50000)
        h = u.int_in(d["ttl_hrs"], 1, 8760)
        m = u.int_in(d["max_ttl"], 1, 8760)
        w = u.int_in(d["wild_prin"], 0, 50000)
        if any(v is None for v in (c, h, m, w)) or w > c:
            return u.inv(tid, "bad_input")
        ov = h - m if h > m else 0
        rate = rhe(w * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["ttl_excess"] = ov
        res["wild_bps"] = rate
        res["ca_pass"] = (h <= m) and (w == 0)
        return res

    def fn_check_ssr(tid, d, u):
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
        e = u.int_in(d["entries"], 1, 50000)
        i = u.int_in(d["imds_hits"], 0, 50000)
        r = u.int_in(d["rfc1918"], 0, 50000)
        w = u.int_in(d["wild_dom"], 0, 50000)
        if any(v is None for v in (e, i, r, w)) or i + r > e or w > e:
            return u.inv(tid, "bad_input")
        tot = i + r + w
        ok_e = e - (i + r)
        rate = rhe(ok_e * 10000, e)
        out = {"task_id": tid, "status": "valid"}
        out["risk_hits"] = tot
        out["safe_bps"] = rate
        out["egress_safe"] = tot == 0
        return out

    def fn_check_sud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["sudoers_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        esc_bins = ("/bin/sh", "/bin/bash", "/usr/bin/vim", "/usr/bin/vi", "/usr/bin/less", "/usr/bin/python3", "/usr/bin/env", "/usr/bin/find")
        nrule = 0
        nnp = 0
        nwc = 0
        issues = set()
        for seg in txt.split("|"):
            ln = seg.strip()
            if not ln or ln[0] == "#" or ln.startswith("Defaults "):
                continue
            sp = ln.split(None, 1)
            if len(sp) < 2:
                return u.inv(tid, "bad_input")
            body = sp[1].strip()
            pos = body.find("=")
            if pos <= 0:
                return u.inv(tid, "bad_input")
            aft = body[pos + 1:].strip()
            ra = "root"
            if aft.startswith("("):
                rp = aft.find(")")
                if rp <= 1:
                    return u.inv(tid, "bad_input")
                ra = aft[1:rp].strip()
                aft = aft[rp + 1:].strip()
            if not aft:
                return u.inv(tid, "bad_input")
            nrule += 1
            sudo_tags = ("NOPASSWD:", "PASSWD:", "NOEXEC:", "EXEC:", "SETENV:", "NOSETENV:")
            rule_np = False
            for item in aft.split(","):
                cm = item.strip()
                if not cm:
                    return u.inv(tid, "bad_input")
                while True:
                    hit_t = None
                    for stg in sudo_tags:
                        if cm.startswith(stg):
                            hit_t = stg
                            break
                    if hit_t is None:
                        break
                    if hit_t == "NOPASSWD:":
                        rule_np = True
                    cm = cm[len(hit_t):].strip()
                if not cm:
                    return u.inv(tid, "bad_input")
                binp = cm.split()[0]
                if binp == "ALL":
                    if "ALL" in ra or "root" in ra:
                        issues.add("root_all_rule")
                else:
                    if not binp.startswith("/"):
                        issues.add("relative_cmd_path")
                    if "*" in cm or "?" in cm:
                        nwc += 1
                        issues.add("wildcard_binary")
                    if binp in esc_bins:
                        issues.add("shell_escape_bin")
            if rule_np:
                nnp += 1
                issues.add("nopasswd_rule")
        if nrule == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": nrule,
            "nopasswd_count": nnp,
            "wildcard_count": nwc,
            "findings": out_f,
            "sudo_clean": not out_f,
        }

    CHECK_FNS = {
        "sec-sops-config-rule-lint": fn_check_sop,
        "sec-sri-script-tag-audit": fn_check_sri,
        "sec-ssh-ca-principals-lint": fn_check_sca,
        "sec-ssrf-egress-allowlist": fn_check_ssr,
        "sec-sudoers-visudo-audit": fn_check_sud,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "tfs_wav": "sec-terraform-tfsec-waiver",
        "tls_chn": "sec-tls-pkcs12-chain-verify",
        "dmk_rpt": "sec-tls-rpt-dmarc-audit",
        "vlt_hcl": "sec-vault-hcl-policy-audit",
        "vlt_ttl": "sec-vault-lease-ttl-audit",
    }

    def fn_check_tfs(tid, d, u):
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
        f = u.int_in(d["findings"], 1, 100000)
        w = u.int_in(d["waived"], 0, 100000)
        e = u.int_in(d["exp_waiv"], 0, 100000)
        c = u.int_in(d["crit_open"], 0, 100000)
        if any(v is None for v in (f, w, e, c)) or w > f or e > w or c > f:
            return u.inv(tid, "bad_input")
        live = w - e
        rem = f - live
        rate = rhe(live * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["active_waiv"] = live
        res["unwaived"] = rem
        res["waiv_bps"] = rate
        res["gate_pass"] = (e == 0) and (c == 0)
        return res

    def fn_check_chn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ref_d = u.parse_date(d["today"])
        txt = u.str_id(d["certs"], 220)
        if ref_d is None or txt is None:
            return u.inv(tid, "bad_input")
        allowed_ku = ("digitalSignature", "keyEncipherment", "keyCertSign", "cRLSign")
        parsed = []
        cns = set()
        cas = set()
        leaf_n = 0
        for rec in txt.split("|"):
            ps = rec.strip().split(";")
            if len(ps) != 5:
                return u.inv(tid, "bad_input")
            rl, cn, issuer, ku_raw, exp_raw = (x.strip() for x in ps)
            exp_d = u.parse_date(exp_raw)
            if rl not in ("leaf", "intermediate", "root") or not cn or not issuer or cn in cns or exp_d is None:
                return u.inv(tid, "bad_input")
            ku_toks = [t.strip() for t in ku_raw.split(",") if t.strip()]
            if not ku_toks or any(t not in allowed_ku for t in ku_toks):
                return u.inv(tid, "bad_input")
            cns.add(cn)
            if rl == "leaf":
                leaf_n += 1
            else:
                cas.add(cn)
            parsed.append((rl, cn, issuer, ku_toks, (exp_d - ref_d).days))
        if leaf_n == 0:
            return u.inv(tid, "bad_input")
        bad_ku = []
        bad_chain = []
        soon = []
        lo_days = parsed[0][4]
        for rl, cn, issuer, ku_toks, dleft in parsed:
            if dleft < lo_days:
                lo_days = dleft
            if rl == "leaf":
                if "digitalSignature" not in ku_toks:
                    bad_ku.append(cn)
                if issuer not in cas:
                    bad_chain.append(cn)
            else:
                if "keyCertSign" not in ku_toks:
                    bad_ku.append(cn)
                if rl == "intermediate" and issuer not in cas:
                    bad_chain.append(cn)
            if dleft < 30:
                soon.append(cn)
        bad_ku.sort()
        bad_chain.sort()
        soon.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "cert_count": len(parsed),
            "ku_failures": bad_ku,
            "broken_links": bad_chain,
            "expiring_soon": soon,
            "min_days_left": lo_days,
            "chain_pass": not (bad_ku or bad_chain or soon),
        }

    def fn_check_dmk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dtxt = u.str_id(d["dmarc_txt"], 220)
        ttxt = u.str_id(d["tlsrpt_txt"], 220)
        if dtxt is None or ttxt is None:
            return u.inv(tid, "bad_input")

        def _tags(s):
            out = {}
            for tok in s.split(";"):
                t = tok.strip()
                if not t:
                    continue
                eq = t.find("=")
                if eq <= 0:
                    return None
                kk, vv = t[:eq].strip().lower(), t[eq + 1:].strip()
                if not kk or not vv or kk in out:
                    return None
                out[kk] = vv
            return out

        dmap = _tags(dtxt)
        tmap = _tags(ttxt)
        if not dmap or not tmap or dmap.get("v") != "DMARC1" or tmap.get("v") != "TLSRPTv1":
            return u.inv(tid, "bad_input")
        p = dmap.get("p", "")
        if p not in ("none", "quarantine", "reject"):
            return u.inv(tid, "bad_input")
        ps = dmap.get("pct", "100")
        if not u.digits(ps):
            return u.inv(tid, "bad_input")
        pv = int(ps)
        if pv > 100:
            return u.inv(tid, "bad_input")
        issues = []
        if p == "none":
            issues.append("weak_dmarc_policy")
        if pv < 100:
            issues.append("partial_pct")
        dr = [a.strip() for a in dmap.get("rua", "").split(",") if a.strip().startswith("mailto:") and "@" in a]
        tr = [a.strip() for a in tmap.get("rua", "").split(",") if (a.strip().startswith("mailto:") and "@" in a) or a.strip().startswith("https://")]
        if not dr:
            issues.append("missing_dmarc_rua")
        if not tr:
            issues.append("missing_tlsrpt_rua")
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "dmarc_policy": p,
            "dmarc_pct": pv,
            "dmarc_rua_count": len(dr),
            "tlsrpt_rua_count": len(tr),
            "findings": issues,
            "dmarc_pass": not issues,
        }

    def fn_check_vhc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["hcl_raw"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        allow_c = ("create", "read", "update", "patch", "delete", "list", "sudo", "deny")
        npth = 0
        nsud = 0
        nwld = 0
        issues = set()
        for seg in txt.split("|"):
            s = seg.strip()
            if not (s.startswith("path '") and s.endswith("}")):
                return u.inv(tid, "bad_input")
            endq = s.find("'", 6)
            ob = s.find("{", endq + 1)
            if endq <= 6 or ob < 0 or s[endq + 1:ob].strip():
                return u.inv(tid, "bad_input")
            path_v = s[6:endq]
            body = s[ob + 1:-1].strip()
            if "{" in body or "}" in body:
                return u.inv(tid, "bad_input")
            if not body.startswith("capabilities") or "=" not in body:
                return u.inv(tid, "bad_input")
            lbr = body.find("[")
            rbr = body.find("]", lbr + 1)
            if lbr < 0 or rbr < 0 or body[rbr + 1:].strip():
                return u.inv(tid, "bad_input")
            hdr = body[:lbr].strip()
            eqp = hdr.find("=")
            if eqp < 0 or hdr[:eqp].strip() != "capabilities" or hdr[eqp + 1:].strip():
                return u.inv(tid, "bad_input")
            clist = [x.strip().strip("'") for x in body[lbr + 1:rbr].split(",") if x.strip()]
            if not clist or any(x not in allow_c for x in clist):
                return u.inv(tid, "bad_input")
            npth += 1
            if "sudo" in clist:
                nsud += 1
                issues.add("sudo_capability")
            if "*" in path_v or "+" in path_v:
                nwld += 1
                issues.add("wildcard_path")
            if path_v in ("*", "sys/*", "auth/*"):
                issues.add("root_wildcard")
            if "*" in path_v and "delete" in clist:
                issues.add("broad_delete")
        if npth == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "path_count": npth,
            "sudo_count": nsud,
            "wildcard_count": nwld,
            "findings": out_f,
            "policy_ok": not out_f,
        }

    def fn_check_vtl(tid, d, u):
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
        m = u.int_in(d["mounts"], 1, 5000)
        l = u.int_in(d["lease_hrs"], 1, 8760)
        x = u.int_in(d["max_hrs"], 1, 8760)
        a = u.int_in(d["audit_on"], 0, 5000)
        if any(v is None for v in (m, l, x, a)) or a > m:
            return u.inv(tid, "bad_input")
        ex = l - x if l > x else 0
        rate = rhe(a * 10000, m)
        res = {"task_id": tid, "status": "valid"}
        res["ttl_excess"] = ex
        res["audit_bps"] = rate
        res["vault_ok"] = (l <= x) and (a == m)
        return res

    CHECK_FNS = {
        "sec-terraform-tfsec-waiver": fn_check_tfs,
        "sec-tls-pkcs12-chain-verify": fn_check_chn,
        "sec-tls-rpt-dmarc-audit": fn_check_dmk,
        "sec-vault-hcl-policy-audit": fn_check_vhc,
        "sec-vault-lease-ttl-audit": fn_check_vtl,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "waf_fp": "sec-waf-rule-false-pos",
        "wsm_cap": "sec-wasm-wasi-cap-audit",
        "whk_rpl": "sec-webhook-replay-guard",
        "xml_xxe": "sec-xml-xxe-parser-audit",
        "yar_syn": "sec-yara-rule-syntax-check",
    }

    def fn_check_waf(tid, d, u):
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
        a = u.int_in(d["alerts"], 1, 10**7)
        f = u.int_in(d["fp_cnt"], 0, 10**7)
        t = u.int_in(d["tuned_r"], 0, 50000)
        b = u.int_in(d["block_cnt"], 0, 10**7)
        if any(v is None for v in (a, f, t, b)) or f > a or b > a:
            return u.inv(tid, "bad_input")
        real = a - f
        rate = rhe(f * 10000, a)
        res = {"task_id": tid, "status": "valid"}
        res["true_alerts"] = real
        res["fp_bps"] = rate
        res["needs_tuning"] = rate > 500
        return res

    def fn_check_wsm(tid, d, u):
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
        m = u.int_in(d["mods"], 1, 5000)
        p = u.int_in(d["preopen_d"], 0, 50000)
        n = u.int_in(d["net_caps"], 0, 50000)
        x = u.int_in(d["max_caps"], 0, 50000)
        if any(v is None for v in (m, p, n, x)):
            return u.inv(tid, "bad_input")
        sm = p + n
        ov = sm - x if sm > x else 0
        per = rhe(sm * 100, m)
        out = {"task_id": tid, "status": "valid"}
        out["total_caps"] = sm
        out["excess_caps"] = ov
        out["caps_x100"] = per
        out["sandbox_ok"] = sm <= x
        return out

    def fn_check_whk(tid, d, u):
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
        h = u.int_in(d["hooks"], 1, 10000)
        w = u.int_in(d["win_sec"], 1, 86400)
        m = u.int_in(d["max_win"], 1, 86400)
        c = u.int_in(d["ct_cmp"], 0, 10000)
        if any(v is None for v in (h, w, m, c)) or c > h:
            return u.inv(tid, "bad_input")
        ex = w - m if w > m else 0
        rate = rhe(c * 10000, h)
        res = {"task_id": tid, "status": "valid"}
        res["win_excess"] = ex
        res["ct_bps"] = rate
        res["guard_pass"] = (w <= m) and (c == h)
        return res

    def fn_check_xml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        lg = u.str_id(d["lang"], 16)
        txt = u.str_id(d["code_raw"], 220)
        if lg not in ("python", "java", "go") or txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        blob = "\n".join(rows)
        lo = blob.lower()
        issues = []
        if lg == "python":
            if ("xml.etree" in blob or "xml.dom" in blob or "xml.sax" in blob or "xml.parsers" in blob) and "defusedxml" not in blob:
                issues.append("stdlib_xml_unhardened")
            if "lxml" in lo and "resolve_entities=false" not in lo:
                issues.append("lxml_resolve_entities")
            if "load_dtd=true" in lo:
                issues.append("dtd_enabled")
            fix = "none" if not issues else "use defusedxml or resolve_entities=False,load_dtd=False"
        elif lg == "java":
            def _extract_val(line_l, token):
                k = line_l.find(token)
                if k < 0:
                    return None
                aft = line_l[k + len(token):]
                sp = aft.find(",")
                if sp < 0:
                    sp = aft.find("=")
                if sp < 0:
                    return None
                arg = aft[sp + 1:]
                cp = arg.find(")")
                if cp >= 0:
                    arg = arg[:cp]
                return arg.strip().rstrip(";").strip()

            dt_safe = False
            ex_safe = False
            for row in rows:
                rl = row.lower()
                for key in ("disallow-doctype-decl", "disallow_doctype"):
                    if key in rl:
                        dt_safe = _extract_val(rl, key) in ("true", "boolean.true")
                if "external-general-entities" in rl:
                    ex_safe = _extract_val(rl, "external-general-entities") in ("false", "boolean.false")
                if "access_external_dtd" in rl:
                    ex_safe = _extract_val(rl, "access_external_dtd") in ('""', "''", "false", "boolean.false")
            if not dt_safe:
                issues.append("missing_disallow_doctype")
            if not ex_safe:
                issues.append("external_entities_open")
            if "setxincludeaware(true)" in lo:
                issues.append("xinclude_open")
            fix = "none" if not issues else "setFeature(disallow-doctype-decl,true);setXIncludeAware(false)"
        else:
            bad_ent = False
            for row in rows:
                for chunk in row.split(";"):
                    cl = chunk.lower()
                    ep = cl.find(".entity")
                    if ep < 0:
                        continue
                    rem = cl[ep + 7:].strip()
                    if rem.startswith("=") and not rem.startswith("=="):
                        val_r = rem[1:].strip()
                        if "//" in val_r:
                            val_r = val_r.split("//", 1)[0].strip()
                        if val_r != "nil":
                            bad_ent = True
                    elif not rem.startswith(("==", "!=")) and "=" in rem:
                        bad_ent = True
            if bad_ent:
                issues.append("custom_entity_map")
            if "strict = false" in lo or "strict=false" in lo:
                issues.append("non_strict_xml")
            fix = "none" if not issues else "keep Decoder.Strict=true and Entity=nil"
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "lang": lg,
            "line_count": len(rows),
            "findings": issues,
            "safe_diff": fix,
            "xxe_safe": not issues,
        }

    def fn_check_yar(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["rules_src"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        valid_m = ("nocase", "wide", "ascii", "fullword", "xor", "base64", "private")
        rnames = set()
        dups = set()
        bm = set()
        ur = set()
        total = 0
        for entry in txt.split("|"):
            ps = entry.strip().split(";")
            if len(ps) != 3:
                return u.inv(tid, "bad_input")
            rn, defs_s, refs_s = ps[0].strip(), ps[1].strip(), ps[2].strip()
            if not rn or not (rn[0].isalpha() or rn[0] == "_") or any(not (c.isalnum() or c == "_") for c in rn):
                return u.inv(tid, "bad_input")
            if rn in rnames:
                dups.add(rn)
            rnames.add(rn)
            total += 1
            defs = set()
            for tok in defs_s.split(","):
                t = tok.strip()
                cl = t.find(":")
                if cl < 0:
                    return u.inv(tid, "bad_input")
                sn, ms = t[:cl].strip(), t[cl + 1:].strip()
                if len(sn) < 2 or sn[0] != "$" or any(not (c.isalnum() or c == "_") for c in sn[1:]) or not ms:
                    return u.inv(tid, "bad_input")
                defs.add(sn)
                if ms != "none":
                    parts = [x.strip() for x in ms.split("+") if x.strip()]
                    if not parts:
                        return u.inv(tid, "bad_input")
                    if any(x not in valid_m for x in parts) or ("xor" in parts and "base64" in parts):
                        bm.add(f"{rn}:{sn}")
            if not defs:
                return u.inv(tid, "bad_input")
            for tok in refs_s.split(","):
                rt = tok.strip()
                if len(rt) < 2 or rt[0] != "$" or any(not (c.isalnum() or c == "_") for c in rt[1:]):
                    return u.inv(tid, "bad_input")
                if rt not in defs:
                    ur.add(f"{rn}:{rt}")
        if total == 0:
            return u.inv(tid, "bad_input")
        d_l = sorted(dups)
        m_l = sorted(bm)
        u_l = sorted(ur)
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": total,
            "dup_rules": d_l,
            "bad_modifiers": m_l,
            "undef_refs": u_l,
            "syntax_ok": not (d_l or m_l or u_l),
        }

    CHECK_FNS = {
        "sec-waf-rule-false-pos": fn_check_waf,
        "sec-wasm-wasi-cap-audit": fn_check_wsm,
        "sec-webhook-replay-guard": fn_check_whk,
        "sec-xml-xxe-parser-audit": fn_check_xml,
        "sec-yara-rule-syntax-check": fn_check_yar,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "zt_dev": "sec-zero-trust-device-posture",
        "sec_fpt": "secret-fp-triage",
        "sql_snk": "sql-injection-sink-scan",
        "ssh_hrd": "sshd-config-harden",
        "tls_cph": "tls-cipher-audit",
    }

    def fn_check_ztd(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["devices"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        hosts = set()
        e_miss = []
        d_miss = []
        p_miss = []
        n = 0
        for item in txt.split("|"):
            ps = item.strip().split(";")
            if len(ps) != 4:
                return u.inv(tid, "bad_input")
            h, f_edr, f_enc, p_s = (x.strip() for x in ps)
            age = u.csv_int(p_s, 0, 365)
            if not h or h in hosts or f_edr not in ("0", "1") or f_enc not in ("0", "1") or age is None:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-.") for c in h):
                return u.inv(tid, "bad_input")
            hosts.add(h)
            n += 1
            if f_edr != "1":
                e_miss.append(h)
            if f_enc != "1":
                d_miss.append(h)
            if age >= 15:
                p_miss.append(h)
        if n < 1:
            return u.inv(tid, "bad_input")
        e_miss.sort()
        d_miss.sort()
        p_miss.sort()
        ok_checks = (n * 3) - (len(e_miss) + len(d_miss) + len(p_miss))
        return {
            "task_id": tid,
            "status": "valid",
            "device_count": n,
            "no_edr": e_miss,
            "unencrypted": d_miss,
            "stale_patch": p_miss,
            "posture_bps": rhe(ok_checks * 10000, n * 3),
            "zt_ready": not (e_miss or d_miss or p_miss),
        }

    def fn_check_fpt(tid, d, u):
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
        h = u.int_in(d["hits"], 1, 100000)
        t = u.int_in(d["true_pos"], 0, 100000)
        f = u.int_in(d["test_fix"], 0, 100000)
        r = u.int_in(d["rev_done"], 0, 100000)
        if any(v is None for v in (h, t, f, r)) or t + f > h or r > t:
            return u.inv(tid, "bad_input")
        rem = t - r
        rate = rhe(t * 10000, h)
        out = {"task_id": tid, "status": "valid"}
        out["pending_rev"] = rem
        out["tp_bps"] = rate
        out["all_revoked"] = rem == 0
        return out

    def fn_check_sql(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        lg = u.str_id(d["lang"], 16)
        txt = u.str_id(d["code_raw"], 220)
        if lg not in ("python", "js") or txt is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        nq = 0
        np = 0
        ns = 0
        issues = set()
        def _fstr_hit(lo_s):
            for tag in ("f'", 'f"', "fr'", 'fr"', "rf'", 'rf"'):
                at = 0
                while True:
                    j = lo_s.find(tag, at)
                    if j < 0:
                        break
                    if j == 0 or not (lo_s[j - 1].isalnum() or lo_s[j - 1] == "_"):
                        return True
                    at = j + 1
            return False

        def _split_call_args(stmt, lo_s):
            pos = None
            for sk in ("execute(", "executemany(", "query(", "raw("):
                k = lo_s.find(sk)
                if k >= 0:
                    p = k + len(sk)
                    if pos is None or p < pos:
                        pos = p
            if pos is None:
                return []
            res_a = []
            acc = []
            qt = None
            bs = False
            dp = 0
            for ch in stmt[pos:]:
                if qt is not None:
                    acc.append(ch)
                    if bs:
                        bs = False
                    elif ch == "\\":
                        bs = True
                    elif ch == qt:
                        qt = None
                else:
                    if ch in ("'", '"', "`"):
                        qt = ch
                        acc.append(ch)
                    elif ch in "([{":
                        dp += 1
                        acc.append(ch)
                    elif ch in ")]}":
                        if dp == 0 and ch == ")":
                            break
                        dp = dp - 1 if dp > 0 else 0
                        acc.append(ch)
                    elif ch == "," and dp == 0:
                        res_a.append("".join(acc).strip())
                        acc = []
                    else:
                        acc.append(ch)
            rem = "".join(acc).strip()
            if rem or res_a:
                res_a.append(rem)
            return res_a

        def _unquoted(expr):
            kept = []
            qt = None
            bs = False
            for ch in expr:
                if qt is not None:
                    if bs:
                        bs = False
                    elif ch == "\\":
                        bs = True
                    elif ch == qt:
                        qt = None
                else:
                    if ch in ("'", '"', "`"):
                        qt = ch
                    else:
                        kept.append(ch)
            return "".join(kept)

        def _named_param(expr):
            br = 0
            for idx, ch in enumerate(expr):
                if ch == "{":
                    br += 1
                elif ch == "}":
                    br = br - 1 if br > 0 else 0
                elif ch == ":" and br == 0 and idx + 1 < len(expr) and (expr[idx + 1].isalpha() or expr[idx + 1] == "_"):
                    return True
            return False

        for r in rows:
            lo = r.lower()
            if not ("execute(" in lo or "executemany(" in lo or "query(" in lo or "raw(" in lo):
                continue
            nq += 1
            cargs = _split_call_args(r, lo)
            first_a = cargs[0] if cargs else r
            unq0 = _unquoted(first_a)
            flagged = False
            if _fstr_hit(lo) or ("`" in r and "${" in r):
                issues.add("fstring_sql")
                flagged = True
            has_qt = ("'" in first_a) or ('"' in first_a)
            if (any(p in r for p in ("' +", '" +', "+ '", '+ "')) or (has_qt and "+" in unq0)) and any(k in lo for k in ("select ", "insert ", "update ", "delete ")):
                issues.add("concat_sql")
                flagged = True
            if ".format(" in lo or "' %" in r or '" %' in r or (has_qt and "%" in unq0):
                issues.add("format_sql")
                flagged = True
            if flagged:
                ns += 1
            elif len(cargs) >= 2 and cargs[1] and (("?" in first_a or "%s" in first_a or "$1" in first_a) or _named_param(first_a)):
                np += 1
            else:
                ns += 1
                issues.add("unparameterized_sql")
        if nq == 0:
            return u.inv(tid, "bad_input")
        out_f = sorted(issues)
        return {
            "task_id": tid,
            "status": "valid",
            "query_count": nq,
            "param_count": np,
            "sink_count": ns,
            "findings": out_f,
            "fix_hint": "none" if ns == 0 else "use_bound_params",
            "sqli_safe": ns == 0,
        }

    def fn_check_shd(tid, d, u):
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
        h = u.int_in(d["hosts"], 1, 50000)
        r = u.int_in(d["root_off"], 0, 50000)
        p = u.int_in(d["pw_off"], 0, 50000)
        m = u.int_in(d["max_auth"], 1, 20)
        if any(v is None for v in (h, r, p, m)) or r > h or p > h:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, h)
        rp = rhe(p * 10000, h)
        out = {"task_id": tid, "status": "valid"}
        out["root_off_bps"] = rr
        out["pw_off_bps"] = rp
        out["cis_ssh"] = (r == h) and (p == h) and (m <= 4)
        return out

    def fn_check_cph(tid, d, u):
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
        s = u.int_in(d["suites"], 1, 200)
        m = u.int_in(d["moz_ok"], 0, 200)
        w = u.int_in(d["weak_cbc"], 0, 200)
        v = u.int_in(d["min_ver"], 10, 15)
        if any(x is None for x in (s, m, w, v)) or m > s or w > s:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, s)
        rem = s - m
        res = {"task_id": tid, "status": "valid"}
        res["moz_bps"] = rate
        res["non_moz"] = rem
        res["tls_pass"] = (rem == 0) and (w == 0) and (v >= 12)
        return res

    CHECK_FNS = {
        "sec-zero-trust-device-posture": fn_check_ztd,
        "secret-fp-triage": fn_check_fpt,
        "sql-injection-sink-scan": fn_check_sql,
        "sshd-config-harden": fn_check_shd,
        "tls-cipher-audit": fn_check_cph,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  ".sops.yaml creation rules to key-coverage & regex audit": "sec-sops-config-rule-lint",
  "HTML document external CDN tags to missing SRI hash audit": "sec-sri-script-tag-audit",
  "OpenSSH CA principals & cert metadata to expiry & option audit": "sec-ssh-ca-principals-lint",
  "Outbound URL/proxy allowlist to IMDS & RFC1918 SSRF audit": "sec-ssrf-egress-allowlist",
  "Linux /etc/sudoers dump to NOPASSWD & wildcard binary audit": "sec-sudoers-visudo-audit",
  "Trivy/Checkov IaC JSON + waiver file to expired-ignore audit": "sec-terraform-tfsec-waiver",
  "X.509 leaf & intermediate metadata to keyUsage & chain audit": "sec-tls-pkcs12-chain-verify",
  "TLSRPT & DMARC DNS TXT records to rua URI & pct=100 audit": "sec-tls-rpt-dmarc-audit",
  "HashiCorp Vault ACL HCL policy to sudo & wildcard path audit": "sec-vault-hcl-policy-audit",
  "Vault auth & secret mount JSON to lease TTL & audit check": "sec-vault-lease-ttl-audit",
  "WAF alert JSON logs to false-positive URI & rule-tuning map": "sec-waf-rule-false-pos",
  "WASI runtime manifest JSON to preopen & network cap audit": "sec-wasm-wasi-cap-audit",
  "Webhook verifier spec to replay window & constant-time check": "sec-webhook-replay-guard",
  "Python/Java/Go XML parser snippet to XXE disablement diff": "sec-xml-xxe-parser-audit",
  "YARA rule source to string-ref & modifier syntax audit": "sec-yara-rule-syntax-check",
  "MDM endpoint inventory JSON to zero-trust posture scorecard": "sec-zero-trust-device-posture",
  "Secret-scanner hits to true-positive vs test-fixture triage": "secret-fp-triage",
  "Python/JS DB snippet to string-interpolated SQL query flag & parameterized fix": "sql-injection-sink-scan",
  "Raw /etc/ssh/sshd_config to hardened CIS diff & checklist": "sshd-config-harden",
  "Web server TLS config to Mozilla Intermediate compliance diff": "tls-cipher-audit"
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
