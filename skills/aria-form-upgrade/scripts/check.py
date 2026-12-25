#!/usr/bin/env python3
"""Clean-room independent verifier for aria-form-upgrade."""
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
  "aria-form-upgrade": "aria-form-upgrade",
  "cargo-workspace-dep-audit": "cargo-workspace-dep-audit",
  "cli-argparse-scaffold": "cli-argparse-scaffold",
  "config-migrate": "config-migrate",
  "curl-to-http-client": "curl-to-http-client",
  "dead-imports-audit": "dead-imports-audit",
  "dockerignore-from-tree": "dockerignore-from-tree",
  "docstring-sync": "docstring-sync",
  "editorconfig-from-repo": "editorconfig-from-repo",
  "enum-exhaustive-switch": "enum-exhaustive-switch",
  "env-var-schema-gen": "env-var-schema-gen",
  "error-code-catalog": "error-code-catalog",
  "error-trace-normalize": "error-trace-normalize",
  "eslint-prettier-conflict": "eslint-prettier-conflict",
  "go-mod-replace-audit": "go-mod-replace-audit",
  "graphql-schema-from-json": "graphql-schema-from-json",
  "html-table-to-semantic": "html-table-to-semantic",
  "http-status-map": "http-status-map",
  "i18n-locale-diff": "i18n-locale-diff",
  "jq-filter-synth": "jq-filter-synth"
}
REQ_FIELDS = {
  "aria-form-upgrade": [
    "form_html"
  ],
  "cargo-workspace-dep-audit": [
    "workspace_deps",
    "member_deps"
  ],
  "cli-argparse-scaffold": [
    "subcmds",
    "typed_fl",
    "help_ok",
    "pos_args"
  ],
  "config-migrate": [
    "src_fmt",
    "dst_fmt",
    "config_raw"
  ],
  "curl-to-http-client": [
    "curl_cmd",
    "target"
  ],
  "dead-imports-audit": [
    "source_lines"
  ],
  "dockerignore-from-tree": [
    "tree_files",
    "copy_paths"
  ],
  "docstring-sync": [
    "funcs",
    "params_tot",
    "doc_match",
    "ret_match"
  ],
  "editorconfig-from-repo": [
    "lang_spec"
  ],
  "enum-exhaustive-switch": [
    "variants",
    "handled",
    "wild_arms",
    "dup_arms"
  ],
  "env-var-schema-gen": [
    "vars_tot",
    "typed_ok",
    "req_vars",
    "def_vars"
  ],
  "error-code-catalog": [
    "codes",
    "dup_codes",
    "doc_codes",
    "http_map"
  ],
  "error-trace-normalize": [
    "lang",
    "trace_raw"
  ],
  "eslint-prettier-conflict": [
    "esl_rules",
    "prt_rules",
    "conflicts",
    "auto_fix"
  ],
  "go-mod-replace-audit": [
    "mods",
    "local_rep",
    "retracts",
    "go_minor"
  ],
  "graphql-schema-from-json": [
    "payload_json",
    "root_type"
  ],
  "html-table-to-semantic": [
    "div_html",
    "caption"
  ],
  "http-status-map": [
    "cases_raw",
    "problem_base"
  ],
  "i18n-locale-diff": [
    "base_json",
    "target_json"
  ],
  "jq-filter-synth": [
    "examples_json",
    "filter_expr",
    "max_ops"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "aria-form-upgrade": [
    "form_html"
  ],
  "cargo-workspace-dep-audit": [
    "member_deps",
    "workspace_deps"
  ],
  "cli-argparse-scaffold": [
    "help_ok",
    "pos_args",
    "subcmds",
    "typed_fl"
  ],
  "config-migrate": [
    "config_raw",
    "dst_fmt",
    "src_fmt"
  ],
  "curl-to-http-client": [
    "curl_cmd",
    "target"
  ],
  "dead-imports-audit": [
    "source_lines"
  ],
  "dockerignore-from-tree": [
    "copy_paths",
    "tree_files"
  ],
  "docstring-sync": [
    "doc_match",
    "funcs",
    "params_tot",
    "ret_match"
  ],
  "editorconfig-from-repo": [
    "lang_spec"
  ],
  "enum-exhaustive-switch": [
    "dup_arms",
    "handled",
    "variants",
    "wild_arms"
  ],
  "env-var-schema-gen": [
    "def_vars",
    "req_vars",
    "typed_ok",
    "vars_tot"
  ],
  "error-code-catalog": [
    "codes",
    "doc_codes",
    "dup_codes",
    "http_map"
  ],
  "error-trace-normalize": [
    "lang",
    "trace_raw"
  ],
  "eslint-prettier-conflict": [
    "auto_fix",
    "conflicts",
    "esl_rules",
    "prt_rules"
  ],
  "go-mod-replace-audit": [
    "go_minor",
    "local_rep",
    "mods",
    "retracts"
  ],
  "graphql-schema-from-json": [
    "payload_json",
    "root_type"
  ],
  "html-table-to-semantic": [
    "caption",
    "div_html"
  ],
  "http-status-map": [
    "cases_raw",
    "problem_base"
  ],
  "i18n-locale-diff": [
    "base_json",
    "target_json"
  ],
  "jq-filter-synth": [
    "examples_json",
    "filter_expr",
    "max_ops"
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
        "ari_frm": "aria-form-upgrade",
        "crg_dep": "cargo-workspace-dep-audit",
        "cli_arg": "cli-argparse-scaffold",
        "cfg_mig": "config-migrate",
        "crl_htp": "curl-to-http-client",
    }

    def fn_check_ari(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        html = u.str_id(d["form_html"], 220)
        if html is None or "<form" not in html or "</form>" not in html:
            return u.inv(tid, "bad_html")
        fors = set()
        ctrls = []
        pos = 0
        while pos < len(html):
            a = html.find("<", pos)
            if a < 0:
                break
            b = html.find(">", a + 1)
            if b < 0:
                return u.inv(tid, "bad_html")
            seg = html[a + 1:b].strip()
            pos = b + 1
            if not seg or seg[0] == "/":
                continue
            sp = seg.rstrip("/").split()
            nm = sp[0].lower()
            kv = {}
            fl = set()
            for item in sp[1:]:
                eq = item.find("=")
                if eq > 0:
                    kv[item[:eq].lower()] = item[eq + 1:].strip("'\"")
                else:
                    fl.add(item.lower())
            if nm == "label" and kv.get("for"):
                fors.add(kv["for"])
            elif nm in ("input", "select", "textarea"):
                ctrls.append((kv, fl))
        if not ctrls:
            return u.inv(tid, "bad_html")
        lab = rq = miss_ar = 0
        for kv, fl in ctrls:
            if (kv.get("id") in fors) or bool(kv.get("aria-label")):
                lab += 1
            if "required" in fl or kv.get("required") == "true":
                rq += 1
                if kv.get("aria-required") != "true":
                    miss_ar += 1
        n = len(ctrls)
        q, r = divmod(lab * 10000, n)
        rate = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "input_count": n,
            "labeled_count": lab,
            "unlabeled_count": n - lab,
            "req_count": rq,
            "added_aria_req": miss_ar,
            "label_bps": rate,
            "a11y_pass": (lab == n) and (miss_ar == 0),
        }

    def fn_check_crg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        wr = u.str_id(d["workspace_deps"], 140)
        mr = u.str_id(d["member_deps"], 220)
        if wr is None or mr is None:
            return u.inv(tid, "bad_input")
        root = {}
        for p in wr.split(","):
            s = p.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_cargo")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in root:
                return u.inv(tid, "bad_cargo")
            root[k] = v
        if not root:
            return u.inv(tid, "bad_cargo")
        n = wi = sp = 0
        dr = set()
        for row in mr.split("|"):
            r = row.strip()
            if not r:
                continue
            if r.count(";") != 1:
                return u.inv(tid, "bad_cargo")
            sc = r.find(";")
            if sc <= 0 or "=" not in r[sc + 1:]:
                return u.inv(tid, "bad_cargo")
            dep, ver = r[sc + 1:].split("=", 1)
            dep, ver = dep.strip(), ver.strip()
            if not dep or not ver:
                return u.inv(tid, "bad_cargo")
            n += 1
            if ver == "workspace":
                if dep not in root:
                    return u.inv(tid, "bad_cargo")
                wi += 1
            elif dep in root:
                if ver == root[dep]:
                    sp += 1
                else:
                    dr.add(dep)
        if n == 0:
            return u.inv(tid, "bad_cargo")
        dl = sorted(dr)
        q, r = divmod(wi * 10000, n)
        rate = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "total_deps": n,
            "ws_inherited": wi,
            "same_pinned": sp,
            "drifted_crates": dl,
            "inherit_bps": rate,
            "ws_clean": (wi == n) and (not dl),
        }

    def fn_check_cli(tid, d, u):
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
        s = u.int_in(d["subcmds"], 1, 500)
        t = u.int_in(d["typed_fl"], 0, 5000)
        h = u.int_in(d["help_ok"], 0, 500)
        p = u.int_in(d["pos_args"], 0, 2000)
        if any(v is None for v in (s, t, h, p)) or h > s:
            return u.inv(tid, "bad_input")
        rate = rhe(h * 10000, s)
        sm = t + p
        res = {"task_id": tid, "status": "valid"}
        res["help_bps"] = rate
        res["total_args"] = sm
        res["cli_ready"] = (h == s) and (sm >= s)
        return res

    def fn_check_cfg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sfmt = u.str_id(d["src_fmt"], 12)
        dfmt = u.str_id(d["dst_fmt"], 12)
        cfg = u.str_id(d["config_raw"], 220)
        ok_f = frozenset(["env", "toml", "yaml", "json"])
        if sfmt not in ok_f or dfmt not in ok_f or sfmt == dfmt or cfg is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in cfg.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_config")
        keys = set()
        ni = nb = ns = 0
        lines = []
        for row in rows:
            eq = row.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_config")
            k = row[:eq].strip()
            v = row[eq + 1:].strip()
            if not k or not v or k.lower() in keys:
                return u.inv(tid, "bad_config")
            keys.add(k.lower())
            tk = k.upper() if dfmt == "env" else k.lower()
            iv = u.csv_int(v, -10**9, 10**9)
            if v == "true" or v == "false":
                nb += 1
                rv = v
            elif iv is not None:
                ni += 1
                rv = str(iv)
            else:
                ns += 1
                rv = ("'" + v + "'") if dfmt == "toml" else v
            if dfmt == "toml":
                lines.append(tk + " = " + rv)
            elif dfmt == "yaml":
                lines.append(tk + ": " + rv)
            elif dfmt == "json":
                jv = (v == "true") if (v == "true" or v == "false") else (iv if iv is not None else v)
                lines.append(json.dumps(tk) + ": " + json.dumps(jv))
            else:
                lines.append(tk + "=" + rv)
        return {
            "task_id": tid,
            "status": "valid",
            "key_count": len(keys),
            "typed_ints": ni,
            "typed_bools": nb,
            "typed_strs": ns,
            "converted_lines": lines,
            "lossless": True,
        }

    def fn_check_crl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        command = u.str_id(d["curl_cmd"], 400)
        client = u.str_id(d["target"], 8)
        if command is None or client not in ("python", "js"):
            return u.inv(tid, "bad_input")
        words = []
        buf = []
        has_buf = False
        qchar = ""
        p = 0
        clen = len(command)
        unterminated = False
        while p < clen:
            ch = command[p]
            if qchar != "":
                if ch == qchar:
                    qchar = ""
                    p += 1
                elif qchar == '"' and ch == "\\" and p + 1 < clen:
                    buf.append(command[p + 1])
                    p += 2
                else:
                    buf.append(ch)
                    p += 1
                continue
            if ch == " ":
                if has_buf or buf:
                    words.append("".join(buf))
                    buf = []
                    has_buf = False
                p += 1
            elif ch == "'" or ch == '"':
                qchar = ch
                has_buf = True
                p += 1
            elif ch == "\\" and p + 1 < clen:
                buf.append(command[p + 1])
                has_buf = True
                p += 2
            else:
                buf.append(ch)
                has_buf = True
                p += 1
        if qchar != "":
            unterminated = True
        if has_buf or buf:
            words.append("".join(buf))
        if unterminated or not words or words[0] != "curl":
            return u.inv(tid, "bad_curl")
        verb = ""
        hdrs = []
        hset = set()
        body = False
        tmo = 30
        tries = 0
        endpoint = ""
        idx = 1
        while idx < len(words):
            w = words[idx]
            if w == "-X" or w == "--request":
                if idx + 1 >= len(words):
                    return u.inv(tid, "bad_curl")
                verb = words[idx + 1].upper()
                if verb not in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"):
                    return u.inv(tid, "bad_curl")
                idx += 2
            elif w == "-H" or w == "--header":
                if idx + 1 >= len(words):
                    return u.inv(tid, "bad_curl")
                raw_h = words[idx + 1]
                pos = raw_h.find(":")
                if pos < 0:
                    return u.inv(tid, "bad_curl")
                hn = raw_h[:pos].strip()
                hvv = raw_h[pos + 1:].strip()
                if not hn or not hvv or len(hn) > 40 or len(hvv) > 120:
                    return u.inv(tid, "bad_curl")
                okn = True
                for c in hn:
                    if not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c == "-"):
                        okn = False
                        break
                if not okn or hn.lower() in hset:
                    return u.inv(tid, "bad_curl")
                hset.add(hn.lower())
                hdrs.append((hn, hvv))
                idx += 2
            elif w in ("-d", "--data", "--data-raw", "--data-binary"):
                if idx + 1 >= len(words):
                    return u.inv(tid, "bad_curl")
                payload = words[idx + 1]
                if not payload or len(payload) > 200:
                    return u.inv(tid, "bad_curl")
                body = True
                idx += 2
            elif w == "--max-time" or w == "-m":
                if idx + 1 >= len(words):
                    return u.inv(tid, "bad_curl")
                val = u.csv_int(words[idx + 1], 1, 3600)
                if val is None:
                    return u.inv(tid, "bad_curl")
                tmo = val
                idx += 2
            elif w == "--retry":
                if idx + 1 >= len(words):
                    return u.inv(tid, "bad_curl")
                val = u.csv_int(words[idx + 1], 0, 20)
                if val is None:
                    return u.inv(tid, "bad_curl")
                tries = val
                idx += 2
            elif w in ("-s", "--silent", "-L", "--location", "-k", "--insecure", "-i", "--include", "-v", "--verbose", "-f", "--fail", "--compressed"):
                idx += 1
            elif w.startswith("-"):
                return u.inv(tid, "bad_curl")
            else:
                if endpoint:
                    return u.inv(tid, "bad_curl")
                endpoint = w
                idx += 1
        if not endpoint or len(endpoint) > 200:
            return u.inv(tid, "bad_curl")
        if not endpoint.startswith("http://") and not endpoint.startswith("https://"):
            return u.inv(tid, "bad_curl")
        if " " in endpoint:
            return u.inv(tid, "bad_curl")
        if not verb:
            verb = "POST" if body else "GET"
        mapping = {}
        for hn, hvv in hdrs:
            mapping[hn] = hvv
        hjson = json.dumps(mapping, separators=(",", ":"), sort_keys=True)
        if client == "python":
            snip = "urllib.request.Request(" + json.dumps(endpoint) + ",method=" + json.dumps(verb) + ",headers=" + hjson + ")"
        else:
            snip = "fetch(" + json.dumps(endpoint) + ",{method:" + json.dumps(verb) + ",headers=" + hjson + "})"
        worst = tmo * (tries + 1)
        return {
            "task_id": tid,
            "status": "valid",
            "method": verb,
            "url": endpoint,
            "target": client,
            "header_count": len(hdrs),
            "has_body": body,
            "timeout_s": tmo,
            "retries": tries,
            "worst_sec": worst,
            "client_ok": worst <= 120,
            "snippet": snip,
        }

    CHECK_FNS = {
        "aria-form-upgrade": fn_check_ari,
        "cargo-workspace-dep-audit": fn_check_crg,
        "cli-argparse-scaffold": fn_check_cli,
        "config-migrate": fn_check_cfg,
        "curl-to-http-client": fn_check_crl,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "ded_imp": "dead-imports-audit",
        "dkr_ign": "dockerignore-from-tree",
        "doc_snc": "docstring-sync",
        "edc_rep": "editorconfig-from-repo",
        "enm_swt": "enum-exhaustive-switch",
    }

    def fn_check_dim(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        src = u.str_id(d["source_lines"], 220)
        if src is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in src.split("|") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_source")
        imps = []
        se = set()
        ex = set()
        used = set()
        for r in rows:
            se_flag = "# side-effect" in r
            stmt = r[:r.find("#")].strip() if "#" in r else r
            if not stmt:
                continue
            if stmt.startswith("import "):
                t = stmt[7:].strip()
                name = t.split(" as ")[-1].strip().split(".")[0]
                if not name:
                    return u.inv(tid, "bad_source")
                imps.append(name)
                if se_flag:
                    se.add(name)
            elif stmt.startswith("from ") and " import " in stmt:
                for chunk in stmt[stmt.find(" import ") + 8:].split(","):
                    name = chunk.strip().split(" as ")[-1].strip()
                    if not name:
                        return u.inv(tid, "bad_source")
                    imps.append(name)
                    if se_flag:
                        se.add(name)
            elif stmt.startswith("__all__="):
                for tok in stmt[8:].strip("[] ").split(","):
                    nm = tok.strip("'\" ")
                    if nm:
                        ex.add(nm)
            else:
                buf = ""
                for c in stmt + " ":
                    if c.isalnum() or c == "_":
                        buf += c
                    elif buf:
                        used.add(buf)
                        buf = ""
        if not imps:
            return u.inv(tid, "bad_source")
        rm = set()
        rx = sn = 0
        for nm in imps:
            if nm in used:
                continue
            if nm in ex:
                rx += 1
            elif nm in se:
                sn += 1
            else:
                rm.add(nm)
        rl = sorted(rm)
        n = len(imps)
        q, r = divmod(len(rl) * 10000, n)
        rate = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "import_count": n,
            "removable_names": rl,
            "reexported_count": rx,
            "side_effect_count": sn,
            "remove_bps": rate,
            "clean_file": not rl,
        }

    def fn_check_dkr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tr = u.str_id(d["tree_files"], 220)
        cr = u.str_id(d["copy_paths"], 120)
        if tr is None or cr is None:
            return u.inv(tid, "bad_input")
        fls = [x.strip() for x in tr.split(",") if x.strip()]
        cps = [x.strip() for x in cr.split(",") if x.strip()]
        if not fls or not cps or any(".." in x for x in fls + cps):
            return u.inv(tid, "bad_tree")
        kept_fls = []
        ign_fls = []
        for p in fls:
            hit = False
            for c in cps:
                if p == c or (c[-1] == "/" and p.startswith(c)):
                    hit = True
                    break
            if hit:
                kept_fls.append(p)
            else:
                ign_fls.append(p)
        kp = len(kept_fls)
        ig = len(ign_fls)
        pats = set()
        for p in ign_fls:
            sl = p.find("/")
            if sl >= 0:
                top = p[:sl + 1]
                pats.add(top if not any(k.startswith(top) for k in kept_fls) else p)
            else:
                pats.add(p)
        n = len(fls)
        q, r = divmod(ig * 10000, n)
        rate = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "files_tot": n,
            "kept_count": kp,
            "ign_count": ig,
            "ignore_patterns": sorted(pats),
            "ignore_bps": rate,
            "minimal_ctx": kp > 0,
        }

    def fn_check_doc(tid, d, u):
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
        f = u.int_in(d["funcs"], 1, 50000)
        p = u.int_in(d["params_tot"], 1, 200000)
        m = u.int_in(d["doc_match"], 0, 200000)
        r = u.int_in(d["ret_match"], 0, 50000)
        if any(v is None for v in (f, p, m, r)) or m > p or r > f:
            return u.inv(tid, "bad_input")
        rp = rhe(m * 10000, p)
        rr = rhe(r * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["param_bps"] = rp
        res["ret_bps"] = rr
        res["in_sync"] = (m == p) and (r == f)
        return res

    def fn_check_edc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sp = u.str_id(d["lang_spec"], 220)
        if sp is None:
            return u.inv(tid, "bad_input")
        exts_ok = frozenset(["py", "ts", "js", "rs", "go", "md", "yml", "c", "cpp"])
        rows = [x.strip() for x in sp.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_spec")
        used = set()
        hdrs = []
        tabs = False
        mcap = 0
        ok = True
        for row in rows:
            p = [c.strip() for c in row.split(";")]
            if len(p) != 4:
                return u.inv(tid, "bad_spec")
            ex, sty = p[0], p[1]
            sz = u.csv_int(p[2], 1, 8)
            ml = u.csv_int(p[3], 40, 200)
            if ex not in exts_ok or ex in used or sty not in ("space", "tab") or sz is None or ml is None:
                return u.inv(tid, "bad_spec")
            used.add(ex)
            if sty == "tab":
                tabs = True
            if ml > mcap:
                mcap = ml
            if (sz != 2 and sz != 4) or ml > 120:
                ok = False
            hdrs.append("[*." + ex + "]")
        return {
            "task_id": tid,
            "status": "valid",
            "lang_count": len(used),
            "sections": sorted(hdrs),
            "uses_tabs": tabs,
            "max_line_cap": mcap,
            "cfg_clean": ok,
        }

    def fn_check_enm(tid, d, u):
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
        v = u.int_in(d["variants"], 1, 5000)
        h = u.int_in(d["handled"], 0, 5000)
        w = u.int_in(d["wild_arms"], 0, 500)
        x = u.int_in(d["dup_arms"], 0, 5000)
        if any(k is None for k in (v, h, w, x)) or h > v:
            return u.inv(tid, "bad_input")
        gap = v - h
        rate = rhe(h * 10000, v)
        res = {"task_id": tid, "status": "valid"}
        res["missing_vars"] = gap
        res["handled_bps"] = rate
        res["exhaustive"] = (gap == 0) and (w == 0) and (x == 0)
        return res

    CHECK_FNS = {
        "dead-imports-audit": fn_check_dim,
        "dockerignore-from-tree": fn_check_dkr,
        "docstring-sync": fn_check_doc,
        "editorconfig-from-repo": fn_check_edc,
        "enum-exhaustive-switch": fn_check_enm,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "env_sch": "env-var-schema-gen",
        "err_cat": "error-code-catalog",
        "err_trc": "error-trace-normalize",
        "esl_prt": "eslint-prettier-conflict",
        "gom_rpl": "go-mod-replace-audit",
    }

    def fn_check_env(tid, d, u):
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
        v = u.int_in(d["vars_tot"], 1, 10000)
        t = u.int_in(d["typed_ok"], 0, 10000)
        r = u.int_in(d["req_vars"], 0, 10000)
        df = u.int_in(d["def_vars"], 0, 10000)
        if any(x is None for x in (v, t, r, df)) or t > v or r + df > v:
            return u.inv(tid, "bad_input")
        rate = rhe(t * 10000, v)
        rem = v - (r + df)
        res = {"task_id": tid, "status": "valid"}
        res["typed_bps"] = rate
        res["undef_opt"] = rem
        res["schema_ok"] = (t == v) and (rem == 0)
        return res

    def fn_check_eca(tid, d, u):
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
        c = u.int_in(d["codes"], 1, 50000)
        p = u.int_in(d["dup_codes"], 0, 50000)
        dc = u.int_in(d["doc_codes"], 0, 50000)
        h = u.int_in(d["http_map"], 0, 50000)
        if any(v is None for v in (c, p, dc, h)) or max(p, dc, h) > c:
            return u.inv(tid, "bad_input")
        rd = rhe(dc * 10000, c)
        rh = rhe(h * 10000, c)
        out = {"task_id": tid, "status": "valid"}
        out["doc_bps"] = rd
        out["http_bps"] = rh
        out["catalog_ok"] = (p == 0) and (dc == c) and (h == c)
        return out

    def fn_check_etr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        lg = u.str_id(d["lang"], 12)
        tr = u.str_id(d["trace_raw"], 220)
        if lg not in ("python", "js", "rust", "go") or tr is None:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in tr.split("|") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_trace")
        lnos = []
        af = lf = 0
        for row in rows:
            at = row.find("@")
            if at <= 0:
                return u.inv(tid, "bad_trace")
            rest = row[at + 1:]
            cl = rest.rfind(":")
            if cl <= 0:
                return u.inv(tid, "bad_trace")
            fp = rest[:cl].strip()
            ln = u.csv_int(rest[cl + 1:].strip(), 1, 1000000)
            if not fp or ln is None:
                return u.inv(tid, "bad_trace")
            lnos.append(ln)
            if ("site-packages/" in fp) or ("node_modules/" in fp) or ("vendor/" in fp) or ("/usr/" in fp) or ("std/" in fp):
                lf += 1
            else:
                af += 1
        n = len(lnos)
        q, r = divmod(af * 10000, n)
        rate = q + 1 if 2 * r > n or (2 * r == n and (q & 1)) else q
        return {
            "task_id": tid,
            "status": "valid",
            "lang": lg,
            "frame_count": n,
            "app_frames": af,
            "lib_frames": lf,
            "line_numbers": lnos,
            "app_bps": rate,
            "norm_ok": af > 0,
        }

    def fn_check_esl(tid, d, u):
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
        e = u.int_in(d["esl_rules"], 1, 5000)
        p = u.int_in(d["prt_rules"], 1, 500)
        c = u.int_in(d["conflicts"], 0, 500)
        a = u.int_in(d["auto_fix"], 0, 500)
        if any(v is None for v in (e, p, c, a)) or c > p or a > c:
            return u.inv(tid, "bad_input")
        rem = c - a
        rate = rhe(c * 10000, e)
        out = {"task_id": tid, "status": "valid"}
        out["manual_fix"] = rem
        out["conflict_bps"] = rate
        out["clean_lint"] = c == 0
        return out

    def fn_check_gom(tid, d, u):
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
        m = u.int_in(d["mods"], 1, 10000)
        l = u.int_in(d["local_rep"], 0, 10000)
        r = u.int_in(d["retracts"], 0, 10000)
        g = u.int_in(d["go_minor"], 16, 40)
        if any(v is None for v in (m, l, r, g)) or l > m or r > m:
            return u.inv(tid, "bad_input")
        rate = rhe(l * 10000, m)
        tot = l + r
        res = {"task_id": tid, "status": "valid"}
        res["local_bps"] = rate
        res["total_flags"] = tot
        res["mod_clean"] = (l == 0) and (g >= 22)
        return res

    CHECK_FNS = {
        "env-var-schema-gen": fn_check_env,
        "error-code-catalog": fn_check_eca,
        "error-trace-normalize": fn_check_etr,
        "eslint-prettier-conflict": fn_check_esl,
        "go-mod-replace-audit": fn_check_gom,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "gql_sch": "graphql-schema-from-json",
        "htm_tbl": "html-table-to-semantic",
        "htp_sts": "http-status-map",
        "i18_dif": "i18n-locale-diff",
        "jq_syn": "jq-filter-synth",
    }

    def fn_check_gsj(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        body_raw = u.str_id(d["payload_json"], 600)
        name_raw = u.str_id(d["root_type"], 40)
        if body_raw is None or name_raw is None:
            return u.inv(tid, "bad_input")
        first = name_raw[0]
        if not (("A" <= first <= "Z") or ("a" <= first <= "z") or first == "_"):
            return u.inv(tid, "bad_input")
        for ch in name_raw[1:]:
            if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_"):
                return u.inv(tid, "bad_input")
        try:
            parsed = u.loads(body_raw)
        except Exception:
            return u.inv(tid, "bad_json")
        if type(parsed) is dict:
            rows = [parsed]
        elif type(parsed) is list and len(parsed) > 0 and all(type(x) is dict for x in parsed):
            rows = parsed
        else:
            return u.inv(tid, "bad_json")
        if len(rows) > 20:
            return u.inv(tid, "bad_json")
        taken = {name_raw}
        reg = {}
        counter = [0]

        def key_ok(k):
            if type(k) is not str or len(k) == 0 or len(k) > 40:
                return False
            k0 = k[0]
            if not (("A" <= k0 <= "Z") or ("a" <= k0 <= "z") or k0 == "_"):
                return False
            for ch in k[1:]:
                if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_"):
                    return False
            return True

        def camel(k):
            chunks = []
            acc = ""
            for ch in k:
                if ch == "_":
                    if acc:
                        chunks.append(acc)
                        acc = ""
                else:
                    acc += ch
            if acc:
                chunks.append(acc)
            joined = ""
            for piece in chunks:
                joined += piece[0].upper() + piece[1:]
            return joined if joined else "Nested"

        def alloc(base):
            cand = base
            num = 2
            while cand in taken or cand in reg:
                cand = base + str(num)
                num += 1
            taken.add(cand)
            return cand

        def type_str(desc, nn):
            if desc[0] == "scalar":
                base_s = desc[1]
            elif desc[0] == "list":
                base_s = "[" + type_str(desc[1], False) + "]"
            else:
                base_s = desc[1]
            return base_s + ("!" if nn else "")

        def infer(values, label, lvl):
            if lvl > 6:
                raise ValueError("depth")
            nonnull = [x for x in values if x is not None]
            if not nonnull:
                return ("scalar", "String")
            if all(type(x) is dict for x in nonnull):
                names = sorted({kk for x in nonnull for kk in x})
                if not names:
                    return ("scalar", "String")
                out_fields = []
                for kk in names:
                    if not key_ok(kk):
                        raise ValueError("key")
                    everywhere = all(kk in x for x in nonnull)
                    got = [x[kk] for x in nonnull if kk in x]
                    req_flag = everywhere and all(y is not None for y in got)
                    if len(out_fields) >= 40 or counter[0] >= 64:
                        raise ValueError("fields")
                    counter[0] += 1
                    child = infer([y for y in got if y is not None], camel(kk), lvl + 1)
                    out_fields.append((kk, child, req_flag))
                tlabel = label if lvl == 0 else alloc(label)
                reg[tlabel] = out_fields
                return ("object", tlabel)
            if all(type(x) is list for x in nonnull):
                gathered = []
                for x in nonnull:
                    for y in x:
                        gathered.append(y)
                elem = infer(gathered, label + "Item", lvl + 1)
                return ("list", elem)
            seen_types = set()
            for x in nonnull:
                if type(x) is bool:
                    seen_types.add("Boolean")
                elif type(x) is int:
                    seen_types.add("Int")
                elif type(x) is float:
                    if x != x or x > 1e308 or x < -1e308:
                        raise ValueError("float")
                    seen_types.add("Float")
                elif type(x) is str:
                    seen_types.add("String")
                else:
                    seen_types.add("String")
            if len(seen_types) == 1:
                return ("scalar", next(iter(seen_types)))
            if seen_types == {"Int", "Float"}:
                return ("scalar", "Float")
            return ("scalar", "String")

        try:
            infer(rows, name_raw, 0)
        except ValueError:
            return u.inv(tid, "bad_json")
        if name_raw not in reg:
            return u.inv(tid, "bad_json")
        top = reg[name_raw]
        total = len(top)
        if total == 0:
            return u.inv(tid, "bad_json")
        req_n = 0
        list_n = 0
        for fname, fdesc, fnn in top:
            if fnn:
                req_n += 1
            if fdesc[0] == "list":
                list_n += 1
        others = sorted(nm for nm in reg if nm != name_raw)
        block = []
        for tn in [name_raw] + others:
            block.append("type " + tn + " {")
            for fname, fdesc, fnn in reg[tn]:
                block.append("  " + fname + ": " + type_str(fdesc, fnn))
            block.append("}")
        sdl_text = "\n".join(block)
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": total,
            "non_null": req_n,
            "list_f": list_n,
            "nullable_f": total - req_n,
            "nested_t": len(others),
            "non_null_bps": u.div_he(req_n * 10000, total),
            "root_type": name_raw,
            "sdl": sdl_text,
            "schema_ok": True,
        }

    def fn_check_tbl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        html = u.str_id(d["div_html"], 220)
        cp = u.str_id(d["caption"], 60)
        if html is None or cp is None or "<div class='table'>" not in html:
            return u.inv(tid, "bad_html")
        chunks = html.split("<div class='row")
        if len(chunks) < 3:
            return u.inv(tid, "bad_html")
        h_cnt = 0
        b_rows = 0
        for ch in chunks[1:]:
            e = ch.find(">")
            if e < 0:
                return u.inv(tid, "bad_html")
            is_h = "header" in ch[:e]
            cs = ch[e + 1:].split("<div class='cell'>")
            if len(cs) < 2:
                return u.inv(tid, "bad_html")
            cnt = 0
            for cell in cs[1:]:
                if "</div>" not in cell:
                    return u.inv(tid, "bad_html")
                cnt += 1
            if is_h:
                if h_cnt != 0:
                    return u.inv(tid, "bad_html")
                h_cnt = cnt
            else:
                if h_cnt == 0 or cnt != h_cnt:
                    return u.inv(tid, "bad_html")
                b_rows += 1
        if h_cnt == 0 or b_rows == 0:
            return u.inv(tid, "bad_html")
        return {
            "task_id": tid,
            "status": "valid",
            "col_count": h_cnt,
            "body_rows": b_rows,
            "th_count": h_cnt,
            "scope_col_count": h_cnt,
            "has_caption": len(cp) > 0,
            "semantic_ok": True,
        }

    def fn_check_hst2(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        case_raw = u.str_id(d["cases_raw"], 400)
        base_raw = u.str_id(d["problem_base"], 120)
        if case_raw is None or base_raw is None:
            return u.inv(tid, "bad_input")
        if base_raw.startswith("https://"):
            host_part = base_raw[8:]
        elif base_raw.startswith("http://"):
            host_part = base_raw[7:]
        else:
            host_part = ""
        if not host_part or not host_part.strip("/"):
            return u.inv(tid, "bad_input")
        for ch in base_raw:
            if ord(ch) < 33 or ord(ch) > 126:
                return u.inv(tid, "bad_input")
        table = {
            "validation": 400,
            "bad_request": 400,
            "unauthorized": 401,
            "unauthenticated": 401,
            "forbidden": 403,
            "not_found": 404,
            "method_not_allowed": 405,
            "conflict": 409,
            "already_exists": 409,
            "gone": 410,
            "precondition_failed": 412,
            "payload_too_large": 413,
            "unsupported_media": 415,
            "unsupported_media_type": 415,
            "unprocessable": 422,
            "rate_limited": 429,
            "too_many_requests": 429,
            "internal": 500,
            "internal_error": 500,
            "not_implemented": 501,
            "bad_gateway": 502,
            "unavailable": 503,
            "service_unavailable": 503,
            "timeout": 504,
            "gateway_timeout": 504,
        }
        pieces = [x.strip() for x in case_raw.split("|") if x.strip()]
        if not pieces:
            return u.inv(tid, "bad_cases")
        used_names = set()
        four = 0
        five = 0
        missing_map = 0
        codes = set()
        mlist = []
        types_set = set()
        prefix = base_raw.rstrip("/")
        for piece in pieces:
            cut = piece.find(":")
            if cut < 0:
                return u.inv(tid, "bad_cases")
            label = piece[:cut].strip()
            kind = piece[cut + 1:].strip().lower()
            if not label or not kind or len(label) > 40 or len(kind) > 30:
                return u.inv(tid, "bad_cases")
            for ch in label:
                if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == "_" or ch == "-"):
                    return u.inv(tid, "bad_cases")
            for ch in kind:
                if not (("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_" or ch == "-"):
                    return u.inv(tid, "bad_cases")
            if label in used_names:
                return u.inv(tid, "bad_cases")
            used_names.add(label)
            if kind in table:
                code = table[kind]
                if 400 <= code <= 499:
                    four += 1
                else:
                    five += 1
                codes.add(code)
                mlist.append(label + ":" + str(code))
                types_set.add(prefix + "/" + kind)
            else:
                missing_map += 1
                mlist.append(label + ":unmapped")
        total = len(pieces)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cases": total,
            "map_4xx": four,
            "map_5xx": five,
            "unmapped": missing_map,
            "problem_bps": u.div_he((four + five) * 10000, total),
            "rfc9110_ok": missing_map == 0 and (four + five) == total,
            "statuses": sorted(codes),
            "mapping": sorted(mlist),
            "problem_types": sorted(types_set),
        }

    def fn_check_i18(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        base_text = u.str_id(d["base_json"], 600)
        target_text = u.str_id(d["target_json"], 600)
        if base_text is None or target_text is None:
            return u.inv(tid, "bad_input")

        def check_finite(v, lvl):
            if lvl > 6:
                raise ValueError("depth")
            if type(v) is float:
                if v != v or v > 1e308 or v < -1e308:
                    raise ValueError("float")
            elif type(v) is list:
                if len(v) > 60:
                    raise ValueError("len")
                for el in v:
                    check_finite(el, lvl + 1)
            elif type(v) is dict:
                if len(v) > 60:
                    raise ValueError("len")
                for el in v.values():
                    check_finite(el, lvl + 1)
            return True

        def flat_dict(root):
            result = {}
            todo = [("", root, 0)]
            while todo:
                prefix, node, lvl = todo.pop()
                if lvl > 6:
                    raise ValueError("depth")
                if type(node) is not dict:
                    if not prefix:
                        raise ValueError("root")
                    if prefix in result:
                        raise ValueError("dup")
                    result[prefix] = node
                    if len(result) > 120:
                        raise ValueError("len")
                    continue
                for key in node:
                    if type(key) is not str or not key or len(key) > 40 or "." in key:
                        raise ValueError("key")
                    for ch in key:
                        if ord(ch) < 33 or ord(ch) > 126:
                            raise ValueError("key")
                    joined = key if not prefix else prefix + "." + key
                    child = node[key]
                    if type(child) is dict:
                        todo.append((joined, child, lvl + 1))
                    else:
                        if joined in result:
                            raise ValueError("dup")
                        result[joined] = child
                        if len(result) > 120:
                            raise ValueError("len")
            return result

        try:
            base_obj = u.loads(base_text)
            target_obj = u.loads(target_text)
        except Exception:
            return u.inv(tid, "bad_json")
        if type(base_obj) is not dict or type(target_obj) is not dict:
            return u.inv(tid, "bad_json")
        try:
            check_finite(base_obj, 0)
            check_finite(target_obj, 0)
            base_flat = flat_dict(base_obj)
            target_flat = flat_dict(target_obj)
        except ValueError:
            return u.inv(tid, "bad_json")
        if not base_flat:
            return u.inv(tid, "bad_json")
        base_set = set(base_flat.keys())
        target_set = set(target_flat.keys())
        miss_list = sorted(base_set - target_set)
        extra_list = sorted(target_set - base_set)
        common = len(base_set & target_set)
        return {
            "task_id": tid,
            "status": "valid",
            "base_total": len(base_set),
            "target_total": len(target_set),
            "matched_k": common,
            "missing_k": len(miss_list),
            "extra_k": len(extra_list),
            "cov_bps": u.div_he(common * 10000, len(base_set)),
            "parity_ok": len(miss_list) == 0 and len(extra_list) == 0,
            "missing_keys": miss_list,
            "extra_keys": extra_list,
        }

    def fn_check_jqs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        ex_text = u.str_id(d["examples_json"], 800)
        flt_text = u.str_id(d["filter_expr"], 120)
        cap_ops = u.int_in(d["max_ops"], 1, 20)
        if ex_text is None or flt_text is None or cap_ops is None:
            return u.inv(tid, "bad_input")

        def check_finite(v, lvl):
            if lvl > 8:
                raise ValueError("depth")
            if type(v) is float:
                if v != v or v > 1e308 or v < -1e308:
                    raise ValueError("float")
            elif type(v) is list:
                if len(v) > 100:
                    raise ValueError("len")
                for el in v:
                    check_finite(el, lvl + 1)
            elif type(v) is dict:
                if len(v) > 100:
                    raise ValueError("len")
                for el in v.values():
                    check_finite(el, lvl + 1)
            return True

        try:
            samples = u.loads(ex_text)
        except Exception:
            return u.inv(tid, "bad_examples")
        if type(samples) is not list or len(samples) == 0 or len(samples) > 40:
            return u.inv(tid, "bad_examples")
        for row in samples:
            if type(row) is not dict or set(row.keys()) != {"input", "output"}:
                return u.inv(tid, "bad_examples")
        try:
            check_finite(samples, 0)
        except ValueError:
            return u.inv(tid, "bad_examples")

        funcs = {"length", "keys", "type", "reverse", "sort", "unique", "first", "last"}
        raw_steps = [piece.strip() for piece in flt_text.split("|")]
        if not raw_steps or any(not piece for piece in raw_steps):
            return u.inv(tid, "bad_filter")
        plan = []
        norm_list = []
        for piece in raw_steps:
            if piece in funcs:
                plan.append(("call", piece))
                norm_list.append(piece)
                continue
            if not piece or piece[0] != ".":
                return u.inv(tid, "bad_filter")
            ops = []
            pos = 1
            plen = len(piece)
            if plen == 1:
                plan.append(("path", []))
                norm_list.append(".")
                continue
            while pos < plen:
                cc = piece[pos]
                if cc == "[":
                    end = piece.find("]", pos + 1)
                    if end < 0:
                        return u.inv(tid, "bad_filter")
                    ix = u.csv_int(piece[pos + 1:end], 0, 1000)
                    if ix is None:
                        return u.inv(tid, "bad_filter")
                    ops.append(("idx", ix))
                    pos = end + 1
                else:
                    if not (("a" <= cc <= "z") or ("A" <= cc <= "Z") or cc == "_"):
                        return u.inv(tid, "bad_filter")
                    stop = pos + 1
                    while stop < plen and (("a" <= piece[stop] <= "z") or ("A" <= piece[stop] <= "Z") or ("0" <= piece[stop] <= "9") or piece[stop] == "_"):
                        stop += 1
                    fld = piece[pos:stop]
                    if len(fld) > 30:
                        return u.inv(tid, "bad_filter")
                    ops.append(("fld", fld))
                    pos = stop
                if pos < plen:
                    if piece[pos] == ".":
                        pos += 1
                        if pos >= plen:
                            return u.inv(tid, "bad_filter")
                    elif piece[pos] == "[":
                        pass
                    else:
                        return u.inv(tid, "bad_filter")
            plan.append(("path", ops))
            canonical = "."
            for opk, opv in ops:
                if opk == "fld":
                    if canonical == ".":
                        canonical = "." + opv
                    else:
                        canonical = canonical + "." + opv
                else:
                    canonical = canonical + "[" + str(opv) + "]"
            norm_list.append(canonical)
        normalized = " | ".join(norm_list)

        def run_step(step, value):
            if step[0] == "path":
                cur = value
                for opk, opv in step[1]:
                    if opk == "fld":
                        if type(cur) is not dict or opv not in cur:
                            return (False, None)
                        cur = cur[opv]
                    else:
                        if type(cur) is not list or opv >= len(cur):
                            return (False, None)
                        cur = cur[opv]
                return (True, cur)
            fn_name = step[1]
            if fn_name == "length":
                if type(value) is str or type(value) is list or type(value) is dict:
                    return (True, len(value))
                return (False, None)
            if fn_name == "keys":
                if type(value) is dict:
                    return (True, sorted(value.keys()))
                if type(value) is list:
                    return (True, list(range(len(value))))
                return (False, None)
            if fn_name == "type":
                if value is None:
                    return (True, "null")
                if type(value) is bool:
                    return (True, "boolean")
                if type(value) is int or type(value) is float:
                    return (True, "number")
                if type(value) is str:
                    return (True, "string")
                if type(value) is list:
                    return (True, "array")
                if type(value) is dict:
                    return (True, "object")
                return (False, None)
            if fn_name == "reverse":
                if type(value) is list:
                    return (True, list(reversed(value)))
                if type(value) is str:
                    return (True, value[::-1])
                return (False, None)
            if fn_name == "first":
                if (type(value) is list or type(value) is str) and len(value) > 0:
                    return (True, value[0])
                return (False, None)
            if fn_name == "last":
                if (type(value) is list or type(value) is str) and len(value) > 0:
                    return (True, value[-1])
                return (False, None)
            if fn_name == "sort":
                if type(value) is not list:
                    return (False, None)
                try:
                    return (True, sorted(value))
                except TypeError:
                    return (False, None)
            if fn_name == "unique":
                if type(value) is not list:
                    return (False, None)
                try:
                    ordered = sorted(value)
                except TypeError:
                    return (False, None)
                dedup = []
                for item in ordered:
                    if not dedup or not u.eq(dedup[-1], item):
                        dedup.append(item)
                return (True, dedup)
            return (False, None)

        failed = []
        for n, row in enumerate(samples):
            cur = row["input"]
            ok = True
            for step in plan:
                ok, cur = run_step(step, cur)
                if not ok:
                    break
            if not ok or not u.eq(cur, row["output"]):
                failed.append(n)
        total_ex = len(samples)
        passed = total_ex - len(failed)
        step_count = len(plan)
        excess = step_count - cap_ops if step_count > cap_ops else 0
        return {
            "task_id": tid,
            "status": "valid",
            "examples": total_ex,
            "pass_ex": passed,
            "pass_bps": u.div_he(passed * 10000, total_ex),
            "pipe_ops": step_count,
            "ops_excess": excess,
            "verified": passed == total_ex and excess == 0,
            "failed_indices": failed,
            "filter_norm": normalized,
        }

    CHECK_FNS = {
        "graphql-schema-from-json": fn_check_gsj,
        "html-table-to-semantic": fn_check_tbl,
        "http-status-map": fn_check_hst2,
        "i18n-locale-diff": fn_check_i18,
        "jq-filter-synth": fn_check_jqs,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Raw HTML form snippet to accessible ARIA-labeled HTML": "aria-form-upgrade",
  "Rust workspace Cargo.toml files to version-drift & workspace-inherit diff": "cargo-workspace-dep-audit",
  "CLI command spec to stdlib Python argparse parser module": "cli-argparse-scaffold",
  "Lossless JSON/YAML/TOML/.env config conversion": "config-migrate",
  "Raw curl command to Python urllib/httpx or JS fetch snippet": "curl-to-http-client",
  "Source file AST to safe unused-import removal patch": "dead-imports-audit",
  "Project file tree + Dockerfile COPY lines to minimal .dockerignore": "dockerignore-from-tree",
  "Sync docstrings to function signatures": "docstring-sync",
  "Repo language & style inventory to clean .editorconfig INI file": "editorconfig-from-repo",
  "Enum definition + switch/match snippet to missing-variant audit": "enum-exhaustive-switch",
  ".env.example spec to typed config loader & validation schema": "env-var-schema-gen",
  "Extract API error codes to structured table": "error-code-catalog",
  "Multi-line Python/JS/Rust/Go stack trace to structured JSON frame list": "error-trace-normalize",
  "ESLint + Prettier configs to conflicting formatting-rule audit JSON": "eslint-prettier-conflict",
  "go.mod files across repos to local-replace, retract & Go-version audit": "go-mod-replace-audit",
  "Sample API JSON payloads to valid GraphQL SDL schema": "graphql-schema-from-json",
  "Div-soup table markup to semantic accessible HTML table": "html-table-to-semantic",
  "Domain error cases to RFC 9110 HTTP status & problem+json": "http-status-map",
  "Base & target locale JSON files to missing/extra key report": "i18n-locale-diff",
  "JSON input/output examples to verified jq filter": "jq-filter-synth"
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
                return ["FIX: unknown workflow."]
            return ["FIX: bad JSON payload."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_obj_arr = False
            has_escaped = False
            has_text = False
            has_delimited = False
            has_plain = False

            def _scan_value(_v: Any) -> None:
                nonlocal has_obj_arr, has_escaped, has_text, has_delimited, has_plain
                if isinstance(_v, list):
                    if any(isinstance(_x, dict) for _x in _v):
                        has_obj_arr = True
                    for _x in _v:
                        _scan_value(_x)
                elif isinstance(_v, dict):
                    for _x in _v.values():
                        _scan_value(_x)
                elif isinstance(_v, str):
                    if _v:
                        has_text = True
                    if "\n" in _v or "\t" in _v or '"' in _v or "\\" in _v:
                        has_escaped = True
                    if _v.startswith("[") and _v.endswith("]"):
                        if "{" in _v:
                            has_obj_arr = True
                    if any(_c in _v for _c in "|;=") or len(_v) >= 24:
                        has_delimited = True
                    if _v and _v[0] not in '{["' and _v not in ("true", "false", "null") and not _digits(_v.lstrip("-")):
                        has_plain = True

            _scan_value(raw_pay)
            if has_obj_arr:
                hints.append("Keep every {...} item inside [...] together as one intact value; never split its names apart.")
            if has_text:
                hints.append("Outer quotation marks around a bullet value delimit it only: emit the inner characters with one pair of quotes, never doubled and never kept inside.")
            if has_delimited:
                hints.append("For a delimited quoted value, use only the inner characters and keep separators inside that one text value.")
            if has_escaped:
                hints.append("Keep \\n, \\t and \\\" exactly as written, with one backslash and no doubled backslash.")
            if has_plain:
                hints.append("Copy unquoted plain bullets exactly as written, keeping code-like characters such as parentheses unchanged.")
        hints.append("Reply with compact one-line braces and no prose or fences.")
        return [" ".join(hints)]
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
