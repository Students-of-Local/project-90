#!/usr/bin/env python3
"""Deterministic renderer for aria-form-upgrade."""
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

    def fn_render_ari(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["form_html"], 220)
        if raw is None or "<form" not in raw or "</form>" not in raw:
            return u.inv(tid, "bad_html")
        label_fors = set()
        controls = []
        i = 0
        n = len(raw)
        while i < n:
            lt = raw.find("<", i)
            if lt == -1:
                break
            gt = raw.find(">", lt + 1)
            if gt == -1:
                return u.inv(tid, "bad_html")
            body = raw[lt + 1:gt].strip()
            i = gt + 1
            if not body or body.startswith("/"):
                continue
            toks = body.rstrip("/").split()
            tname = toks[0].lower()
            attrs = {}
            flags = set()
            for t in toks[1:]:
                if "=" in t:
                    ak, av = t.split("=", 1)
                    attrs[ak.lower()] = av.strip("'\"")
                else:
                    flags.add(t.lower())
            if tname == "label" and attrs.get("for"):
                label_fors.add(attrs["for"])
            elif tname in ("input", "select", "textarea"):
                controls.append((attrs, flags))
        if not controls:
            return u.inv(tid, "bad_html")
        labeled = 0
        req_cnt = 0
        add_aria_req = 0
        for attrs, flags in controls:
            cid = attrs.get("id", "")
            if (cid and cid in label_fors) or attrs.get("aria-label"):
                labeled += 1
            if "required" in flags or attrs.get("required") == "true":
                req_cnt += 1
                if attrs.get("aria-required") != "true":
                    add_aria_req += 1
        tot = len(controls)
        unlab = tot - labeled
        lbps = u.div_he(labeled * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "input_count": tot,
            "labeled_count": labeled,
            "unlabeled_count": unlab,
            "req_count": req_cnt,
            "added_aria_req": add_aria_req,
            "label_bps": lbps,
            "a11y_pass": unlab == 0 and add_aria_req == 0,
        }

    def fn_render_crg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ws_raw = u.str_id(d["workspace_deps"], 140)
        mb_raw = u.str_id(d["member_deps"], 220)
        if ws_raw is None or mb_raw is None:
            return u.inv(tid, "bad_input")
        ws = {}
        for seg in ws_raw.split(","):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_cargo")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in ws:
                return u.inv(tid, "bad_cargo")
            ws[k] = v
        if not ws:
            return u.inv(tid, "bad_cargo")
        tot = inh = same_pin = 0
        drifted = set()
        for rec in mb_raw.split("|"):
            r = rec.strip()
            if not r:
                continue
            parts = r.split(";")
            if len(parts) != 2 or not parts[0].strip() or "=" not in parts[1]:
                return u.inv(tid, "bad_cargo")
            cr, ver = parts[1].split("=", 1)
            cr, ver = cr.strip(), ver.strip()
            if not cr or not ver:
                return u.inv(tid, "bad_cargo")
            tot += 1
            if ver == "workspace":
                if cr not in ws:
                    return u.inv(tid, "bad_cargo")
                inh += 1
            elif cr in ws:
                if ver == ws[cr]:
                    same_pin += 1
                else:
                    drifted.add(cr)
        if tot == 0:
            return u.inv(tid, "bad_cargo")
        dl = sorted(drifted)
        wbps = u.div_he(inh * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_deps": tot,
            "ws_inherited": inh,
            "same_pinned": same_pin,
            "drifted_crates": dl,
            "inherit_bps": wbps,
            "ws_clean": inh == tot and len(dl) == 0,
        }

    def fn_render_cli(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["subcmds"], 1, 500)
        tf = u.int_in(d["typed_fl"], 0, 5000)
        ho = u.int_in(d["help_ok"], 0, 500)
        pa = u.int_in(d["pos_args"], 0, 2000)
        if None in (sc, tf, ho, pa) or ho > sc:
            return u.inv(tid, "bad_input")
        hbps = u.div_he(ho * 10000, sc)
        tot_opts = tf + pa
        return {
            "task_id": tid,
            "status": "valid",
            "help_bps": hbps,
            "total_args": tot_opts,
            "cli_ready": ho == sc and tot_opts >= sc,
        }

    def fn_render_cfg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sf = u.str_id(d["src_fmt"], 12)
        df = u.str_id(d["dst_fmt"], 12)
        raw = u.str_id(d["config_raw"], 220)
        fmts = {"env", "toml", "yaml", "json"}
        if sf not in fmts or df not in fmts or sf == df or raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_config")
        seen = set()
        ints = bools = strs = 0
        out_lines = []
        for r in recs:
            if "=" not in r:
                return u.inv(tid, "bad_config")
            k, v = r.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k.lower() in seen:
                return u.inv(tid, "bad_config")
            seen.add(k.lower())
            nk = k.upper() if df == "env" else k.lower()
            if v in ("true", "false"):
                bools += 1
                fv = v
            elif u.csv_int(v, -10**9, 10**9) is not None:
                ints += 1
                fv = str(u.csv_int(v, -10**9, 10**9))
            else:
                strs += 1
                fv = f"'{v}'" if df == "toml" else v
            if df == "env":
                out_lines.append(f"{nk}={fv}")
            elif df == "toml":
                out_lines.append(f"{nk} = {fv}")
            elif df == "yaml":
                out_lines.append(f"{nk}: {fv}")
            elif df == "json":
                jv = (v == "true") if v in ("true", "false") else (u.csv_int(v, -10**9, 10**9) if u.csv_int(v, -10**9, 10**9) is not None else v)
                out_lines.append(f"{json.dumps(nk)}: {json.dumps(jv)}")
            else:
                out_lines.append(f"{nk}={fv}")
        return {
            "task_id": tid,
            "status": "valid",
            "key_count": len(seen),
            "typed_ints": ints,
            "typed_bools": bools,
            "typed_strs": strs,
            "converted_lines": out_lines,
            "lossless": True,
        }

    def fn_render_crl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cmd = u.str_id(d["curl_cmd"], 400)
        tgt = u.str_id(d["target"], 8)
        if cmd is None or tgt not in ("python", "js"):
            return u.inv(tid, "bad_input")
        toks = []
        cur = []
        opened = False
        quote = ""
        i = 0
        n = len(cmd)
        bad = False
        while i < n:
            c = cmd[i]
            if quote:
                if c == quote:
                    quote = ""
                    i += 1
                elif quote == '"' and c == "\\" and i + 1 < n:
                    cur.append(cmd[i + 1])
                    i += 2
                else:
                    cur.append(c)
                    i += 1
            elif c == " ":
                if opened or cur:
                    toks.append("".join(cur))
                    cur = []
                    opened = False
                i += 1
            elif c == "'" or c == '"':
                quote = c
                opened = True
                i += 1
            elif c == "\\" and i + 1 < n:
                cur.append(cmd[i + 1])
                opened = True
                i += 2
            else:
                cur.append(c)
                opened = True
                i += 1
        if quote:
            bad = True
        if opened or cur:
            toks.append("".join(cur))
        if bad or not toks or toks[0] != "curl":
            return u.inv(tid, "bad_curl")
        method = ""
        headers = []
        seen_h = set()
        has_body = False
        timeout_s = 30
        retries = 0
        url = ""
        j = 1
        while j < len(toks):
            t = toks[j]
            if t in ("-X", "--request"):
                if j + 1 >= len(toks):
                    return u.inv(tid, "bad_curl")
                method = toks[j + 1].upper()
                if method not in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"):
                    return u.inv(tid, "bad_curl")
                j += 2
            elif t in ("-H", "--header"):
                if j + 1 >= len(toks):
                    return u.inv(tid, "bad_curl")
                hv = toks[j + 1]
                if ":" not in hv:
                    return u.inv(tid, "bad_curl")
                hk_raw, hval = hv.split(":", 1)
                hk = hk_raw.strip()
                hval = hval.strip()
                if not hk or not hval or len(hk) > 40 or len(hval) > 120:
                    return u.inv(tid, "bad_curl")
                for ch in hk:
                    if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == "-"):
                        return u.inv(tid, "bad_curl")
                if hk.lower() in seen_h:
                    return u.inv(tid, "bad_curl")
                seen_h.add(hk.lower())
                headers.append((hk, hval))
                j += 2
            elif t in ("-d", "--data", "--data-raw", "--data-binary"):
                if j + 1 >= len(toks):
                    return u.inv(tid, "bad_curl")
                body_val = toks[j + 1]
                if not body_val or len(body_val) > 200:
                    return u.inv(tid, "bad_curl")
                has_body = True
                j += 2
            elif t in ("--max-time", "-m"):
                if j + 1 >= len(toks):
                    return u.inv(tid, "bad_curl")
                tv = u.csv_int(toks[j + 1], 1, 3600)
                if tv is None:
                    return u.inv(tid, "bad_curl")
                timeout_s = tv
                j += 2
            elif t == "--retry":
                if j + 1 >= len(toks):
                    return u.inv(tid, "bad_curl")
                rv = u.csv_int(toks[j + 1], 0, 20)
                if rv is None:
                    return u.inv(tid, "bad_curl")
                retries = rv
                j += 2
            elif t in ("-s", "--silent", "-L", "--location", "-k", "--insecure", "-i", "--include", "-v", "--verbose", "-f", "--fail", "--compressed"):
                j += 1
            elif t.startswith("-"):
                return u.inv(tid, "bad_curl")
            else:
                if url:
                    return u.inv(tid, "bad_curl")
                url = t
                j += 1
        if not url or not (url.startswith("http://") or url.startswith("https://")) or len(url) > 200:
            return u.inv(tid, "bad_curl")
        if " " in url:
            return u.inv(tid, "bad_curl")
        if not method:
            method = "POST" if has_body else "GET"
        hdr_map = {}
        for hk, hval in headers:
            hdr_map[hk] = hval
        hdr_json = json.dumps(hdr_map, separators=(",", ":"), sort_keys=True)
        if tgt == "python":
            snippet = "urllib.request.Request(" + json.dumps(url) + ",method=" + json.dumps(method) + ",headers=" + hdr_json + ")"
        else:
            snippet = "fetch(" + json.dumps(url) + ",{method:" + json.dumps(method) + ",headers=" + hdr_json + "})"
        worst_s = timeout_s * (retries + 1)
        return {
            "task_id": tid,
            "status": "valid",
            "method": method,
            "url": url,
            "target": tgt,
            "header_count": len(headers),
            "has_body": has_body,
            "timeout_s": timeout_s,
            "retries": retries,
            "worst_sec": worst_s,
            "client_ok": worst_s <= 120,
            "snippet": snippet,
        }

    RENDER_FNS = {
        "aria-form-upgrade": fn_render_ari,
        "cargo-workspace-dep-audit": fn_render_crg,
        "cli-argparse-scaffold": fn_render_cli,
        "config-migrate": fn_render_cfg,
        "curl-to-http-client": fn_render_crl,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ded_imp": "dead-imports-audit",
        "dkr_ign": "dockerignore-from-tree",
        "doc_snc": "docstring-sync",
        "edc_rep": "editorconfig-from-repo",
        "enm_swt": "enum-exhaustive-switch",
    }

    def fn_render_dim(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["source_lines"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_source")
        imports = []
        side_effs = set()
        exports = set()
        body_toks = set()
        for ln in lines:
            is_se = "# side-effect" in ln
            code = ln.split("#", 1)[0].strip()
            if not code:
                continue
            if code.startswith("import "):
                rest = code[7:].strip()
                parts = rest.split(" as ")
                sym = parts[-1].strip().split(".")[0]
                if not sym:
                    return u.inv(tid, "bad_source")
                imports.append(sym)
                if is_se:
                    side_effs.add(sym)
            elif code.startswith("from ") and " import " in code:
                rhs = code.split(" import ", 1)[1]
                for item in rhs.split(","):
                    p = item.strip().split(" as ")
                    sym = p[-1].strip()
                    if not sym:
                        return u.inv(tid, "bad_source")
                    imports.append(sym)
                    if is_se:
                        side_effs.add(sym)
            elif code.startswith("__all__="):
                inner = code.split("=", 1)[1].strip("[] ")
                for item in inner.split(","):
                    nm = item.strip("'\" ")
                    if nm:
                        exports.add(nm)
            else:
                cur = []
                for ch in code:
                    if ch.isalnum() or ch == "_":
                        cur.append(ch)
                    elif cur:
                        body_toks.add("".join(cur))
                        cur = []
                if cur:
                    body_toks.add("".join(cur))
        if not imports:
            return u.inv(tid, "bad_source")
        removable = []
        reexp_n = 0
        se_n = 0
        for sym in imports:
            if sym in body_toks:
                continue
            if sym in exports:
                reexp_n += 1
            elif sym in side_effs:
                se_n += 1
            else:
                removable.append(sym)
        rem_sorted = sorted(set(removable))
        rbps = u.div_he(len(rem_sorted) * 10000, len(imports))
        return {
            "task_id": tid,
            "status": "valid",
            "import_count": len(imports),
            "removable_names": rem_sorted,
            "reexported_count": reexp_n,
            "side_effect_count": se_n,
            "remove_bps": rbps,
            "clean_file": len(rem_sorted) == 0,
        }

    def fn_render_dkr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        tf_raw = u.str_id(d["tree_files"], 220)
        cp_raw = u.str_id(d["copy_paths"], 120)
        if tf_raw is None or cp_raw is None:
            return u.inv(tid, "bad_input")
        files = [f.strip() for f in tf_raw.split(",") if f.strip()]
        copies = [c.strip() for c in cp_raw.split(",") if c.strip()]
        if not files or not copies or any(".." in f for f in files) or any(".." in c for c in copies):
            return u.inv(tid, "bad_tree")
        kept = []
        ignored = []
        for f in files:
            needed = any(f == c or (c.endswith("/") and f.startswith(c)) for c in copies)
            if needed:
                kept.append(f)
            else:
                ignored.append(f)
        ignored_roots = set()
        for f in ignored:
            if "/" in f:
                top = f.split("/", 1)[0] + "/"
                ignored_roots.add(top if not any(k.startswith(top) for k in kept) else f)
            else:
                ignored_roots.add(f)
        ign_cnt = len(ignored)
        ibps = u.div_he(ign_cnt * 10000, len(files))
        return {
            "task_id": tid,
            "status": "valid",
            "files_tot": len(files),
            "kept_count": len(kept),
            "ign_count": ign_cnt,
            "ignore_patterns": sorted(ignored_roots),
            "ignore_bps": ibps,
            "minimal_ctx": len(kept) > 0,
        }

    def fn_render_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["funcs"], 1, 50000)
        pt = u.int_in(d["params_tot"], 1, 200000)
        dm = u.int_in(d["doc_match"], 0, 200000)
        rm = u.int_in(d["ret_match"], 0, 50000)
        if None in (fn, pt, dm, rm) or dm > pt or rm > fn:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(dm * 10000, pt)
        rbps = u.div_he(rm * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "param_bps": pbps,
            "ret_bps": rbps,
            "in_sync": dm == pt and rm == fn,
        }

    def fn_render_edc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["lang_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        valid_ext = {"py", "ts", "js", "rs", "go", "md", "yml", "c", "cpp"}
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_spec")
        seen = set()
        sections = []
        uses_tabs = False
        max_cap = 0
        clean = True
        for r in recs:
            cols = [c.strip() for c in r.split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_spec")
            ext, st, sz_s, ml_s = cols
            sz = u.csv_int(sz_s, 1, 8)
            ml = u.csv_int(ml_s, 40, 200)
            if ext not in valid_ext or ext in seen or st not in ("space", "tab") or sz is None or ml is None:
                return u.inv(tid, "bad_spec")
            seen.add(ext)
            if st == "tab":
                uses_tabs = True
            if ml > max_cap:
                max_cap = ml
            if sz not in (2, 4) or ml > 120:
                clean = False
            sections.append(f"[*.{ext}]")
        return {
            "task_id": tid,
            "status": "valid",
            "lang_count": len(seen),
            "sections": sorted(sections),
            "uses_tabs": uses_tabs,
            "max_line_cap": max_cap,
            "cfg_clean": clean,
        }

    def fn_render_enm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vr = u.int_in(d["variants"], 1, 5000)
        hd = u.int_in(d["handled"], 0, 5000)
        wa = u.int_in(d["wild_arms"], 0, 500)
        da = u.int_in(d["dup_arms"], 0, 5000)
        if None in (vr, hd, wa, da) or hd > vr:
            return u.inv(tid, "bad_input")
        miss_v = vr - hd
        hbps = u.div_he(hd * 10000, vr)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_vars": miss_v,
            "handled_bps": hbps,
            "exhaustive": miss_v == 0 and wa == 0 and da == 0,
        }

    RENDER_FNS = {
        "dead-imports-audit": fn_render_dim,
        "dockerignore-from-tree": fn_render_dkr,
        "docstring-sync": fn_render_doc,
        "editorconfig-from-repo": fn_render_edc,
        "enum-exhaustive-switch": fn_render_enm,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "env_sch": "env-var-schema-gen",
        "err_cat": "error-code-catalog",
        "err_trc": "error-trace-normalize",
        "esl_prt": "eslint-prettier-conflict",
        "gom_rpl": "go-mod-replace-audit",
    }

    def fn_render_env(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vt = u.int_in(d["vars_tot"], 1, 10000)
        to = u.int_in(d["typed_ok"], 0, 10000)
        rv = u.int_in(d["req_vars"], 0, 10000)
        dv = u.int_in(d["def_vars"], 0, 10000)
        if None in (vt, to, rv, dv) or to > vt or rv + dv > vt:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(to * 10000, vt)
        opt_no_def = vt - rv - dv
        return {
            "task_id": tid,
            "status": "valid",
            "typed_bps": tbps,
            "undef_opt": opt_no_def,
            "schema_ok": to == vt and opt_no_def == 0,
        }

    def fn_render_eca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cd = u.int_in(d["codes"], 1, 50000)
        dp = u.int_in(d["dup_codes"], 0, 50000)
        dc = u.int_in(d["doc_codes"], 0, 50000)
        hm = u.int_in(d["http_map"], 0, 50000)
        if None in (cd, dp, dc, hm) or dp > cd or dc > cd or hm > cd:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dc * 10000, cd)
        hbps = u.div_he(hm * 10000, cd)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_bps": dbps,
            "http_bps": hbps,
            "catalog_ok": dp == 0 and dc == cd and hm == cd,
        }

    def fn_render_etr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        lang = u.str_id(d["lang"], 12)
        raw = u.str_id(d["trace_raw"], 220)
        if lang not in ("python", "js", "rust", "go") or raw is None:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_trace")
        lib_tags = ("site-packages/", "node_modules/", "vendor/", "/usr/", "std/")
        lines = []
        app_n = lib_n = 0
        for r in recs:
            if "@" not in r:
                return u.inv(tid, "bad_trace")
            fn_name, loc = r.split("@", 1)
            fn_name = fn_name.strip()
            if ":" not in loc:
                return u.inv(tid, "bad_trace")
            fpath, lstr = loc.rsplit(":", 1)
            fpath = fpath.strip()
            lno = u.csv_int(lstr.strip(), 1, 1000000)
            if not fn_name or not fpath or lno is None:
                return u.inv(tid, "bad_trace")
            lines.append(lno)
            if any(m in fpath for m in lib_tags):
                lib_n += 1
            else:
                app_n += 1
        tot = len(lines)
        return {
            "task_id": tid,
            "status": "valid",
            "lang": lang,
            "frame_count": tot,
            "app_frames": app_n,
            "lib_frames": lib_n,
            "line_numbers": lines,
            "app_bps": u.div_he(app_n * 10000, tot),
            "norm_ok": app_n >= 1,
        }

    def fn_render_esl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        er = u.int_in(d["esl_rules"], 1, 5000)
        pr = u.int_in(d["prt_rules"], 1, 500)
        cf = u.int_in(d["conflicts"], 0, 500)
        af = u.int_in(d["auto_fix"], 0, 500)
        if None in (er, pr, cf, af) or cf > pr or af > cf:
            return u.inv(tid, "bad_input")
        manual = cf - af
        cbps = u.div_he(cf * 10000, er)
        return {
            "task_id": tid,
            "status": "valid",
            "manual_fix": manual,
            "conflict_bps": cbps,
            "clean_lint": cf == 0,
        }

    def fn_render_gom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["mods"], 1, 10000)
        lr = u.int_in(d["local_rep"], 0, 10000)
        rt = u.int_in(d["retracts"], 0, 10000)
        gm = u.int_in(d["go_minor"], 16, 40)
        if None in (md, lr, rt, gm) or lr > md or rt > md:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lr * 10000, md)
        return {
            "task_id": tid,
            "status": "valid",
            "local_bps": lbps,
            "total_flags": lr + rt,
            "mod_clean": lr == 0 and gm >= 22,
        }

    RENDER_FNS = {
        "env-var-schema-gen": fn_render_env,
        "error-code-catalog": fn_render_eca,
        "error-trace-normalize": fn_render_etr,
        "eslint-prettier-conflict": fn_render_esl,
        "go-mod-replace-audit": fn_render_gom,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "gql_sch": "graphql-schema-from-json",
        "htm_tbl": "html-table-to-semantic",
        "htp_sts": "http-status-map",
        "i18_dif": "i18n-locale-diff",
        "jq_syn": "jq-filter-synth",
    }

    def fn_render_gsj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["payload_json"], 600)
        rt = u.str_id(d["root_type"], 40)
        if raw is None or rt is None:
            return u.inv(tid, "bad_input")
        if not (("A" <= rt[0] <= "Z") or ("a" <= rt[0] <= "z") or rt[0] == "_"):
            return u.inv(tid, "bad_input")
        for ch in rt[1:]:
            if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_"):
                return u.inv(tid, "bad_input")
        try:
            data = u.loads(raw)
        except Exception:
            return u.inv(tid, "bad_json")
        if type(data) is dict:
            samples = [data]
        elif type(data) is list and data and all(type(x) is dict for x in data):
            samples = data
        else:
            return u.inv(tid, "bad_json")
        if len(samples) > 20:
            return u.inv(tid, "bad_json")
        used_names = {rt}
        registry = {}
        total_fields = [0]

        def valid_key(k):
            if type(k) is not str or not k or len(k) > 40:
                return False
            c0 = k[0]
            if not (("A" <= c0 <= "Z") or ("a" <= c0 <= "z") or c0 == "_"):
                return False
            for ch in k[1:]:
                if not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_"):
                    return False
            return True

        def pascal(k):
            parts = []
            cur = ""
            for ch in k:
                if ch == "_":
                    if cur:
                        parts.append(cur)
                        cur = ""
                else:
                    cur += ch
            if cur:
                parts.append(cur)
            out = ""
            for part in parts:
                out += part[0].upper() + part[1:]
            return out or "Nested"

        def unique_type(base):
            cand = base
            idx = 1
            while cand in used_names or cand in registry:
                idx += 1
                cand = base + str(idx)
            used_names.add(cand)
            return cand

        def render_t(desc, nn):
            kind = desc[0]
            if kind == "scalar":
                s = desc[1]
            elif kind == "list":
                s = "[" + render_t(desc[1], False) + "]"
            else:
                s = desc[1]
            return s + ("!" if nn else "")

        def infer_many(vals, hint, depth):
            if depth > 6:
                raise ValueError("depth")
            nn_vals = [v for v in vals if v is not None]
            if not nn_vals:
                return ("scalar", "String")
            if all(type(v) is dict for v in nn_vals):
                keys = sorted({k for v in nn_vals for k in v})
                if not keys:
                    return ("scalar", "String")
                fields = []
                for k in keys:
                    if not valid_key(k):
                        raise ValueError("key")
                    present = all(k in v for v in nn_vals)
                    fvals = [v[k] for v in nn_vals if k in v]
                    fn = present and all(x is not None for x in fvals)
                    if len(fields) >= 40 or total_fields[0] >= 64:
                        raise ValueError("fields")
                    total_fields[0] += 1
                    sub = infer_many([x for x in fvals if x is not None], pascal(k), depth + 1)
                    fields.append((k, sub, fn))
                if depth == 0:
                    tname = hint
                else:
                    tname = unique_type(hint)
                registry[tname] = fields
                return ("object", tname)
            if all(type(v) is list for v in nn_vals):
                flat = []
                for v in nn_vals:
                    for x in v:
                        flat.append(x)
                elem = infer_many(flat, hint + "Item", depth + 1)
                return ("list", elem)
            kinds = set()
            for v in nn_vals:
                if type(v) is bool:
                    kinds.add("Boolean")
                elif type(v) is int:
                    kinds.add("Int")
                elif type(v) is float:
                    if v != v or v > 1e308 or v < -1e308:
                        raise ValueError("float")
                    kinds.add("Float")
                elif type(v) is str:
                    kinds.add("String")
                else:
                    kinds.add("String")
            if len(kinds) == 1:
                return ("scalar", next(iter(kinds)))
            if kinds == {"Int", "Float"}:
                return ("scalar", "Float")
            return ("scalar", "String")

        try:
            infer_many(samples, rt, 0)
        except ValueError:
            return u.inv(tid, "bad_json")
        if rt not in registry:
            return u.inv(tid, "bad_json")
        root_fields = registry[rt]
        fc = len(root_fields)
        if fc == 0:
            return u.inv(tid, "bad_json")
        nn = 0
        lf = 0
        for fname, fdesc, fnn in root_fields:
            if fnn:
                nn += 1
            if fdesc[0] == "list":
                lf += 1
        nested_names = sorted(k for k in registry if k != rt)
        lines = []
        for tn in [rt] + nested_names:
            lines.append("type " + tn + " {")
            for fname, fdesc, fnn in registry[tn]:
                lines.append("  " + fname + ": " + render_t(fdesc, fnn))
            lines.append("}")
        sdl = "\n".join(lines)
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": fc,
            "non_null": nn,
            "list_f": lf,
            "nullable_f": fc - nn,
            "nested_t": len(nested_names),
            "non_null_bps": u.div_he(nn * 10000, fc),
            "root_type": rt,
            "sdl": sdl,
            "schema_ok": True,
        }

    def fn_render_tbl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["div_html"], 220)
        cap = u.str_id(d["caption"], 60)
        if raw is None or cap is None or "<div class='table'>" not in raw:
            return u.inv(tid, "bad_html")
        # Split rows by <div class='row
        parts = raw.split("<div class='row")
        if len(parts) < 3:
            return u.inv(tid, "bad_html")
        hdr_cols = []
        body_rows = 0
        for seg in parts[1:]:
            gt = seg.find(">")
            if gt == -1:
                return u.inv(tid, "bad_html")
            rcls = seg[:gt]
            cells = []
            pos = gt + 1
            while True:
                cstart = seg.find("<div class='cell'>", pos)
                if cstart == -1:
                    break
                cend = seg.find("</div>", cstart + 18)
                if cend == -1 or "<div class='cell'>" in seg[cstart + 18:cend]:
                    return u.inv(tid, "bad_html")
                cells.append(seg[cstart + 18:cend].strip())
                pos = cend + 6
            if not cells:
                return u.inv(tid, "bad_html")
            if "header" in rcls:
                if hdr_cols:
                    return u.inv(tid, "bad_html")
                hdr_cols = cells
            else:
                if not hdr_cols or len(cells) != len(hdr_cols):
                    return u.inv(tid, "bad_html")
                body_rows += 1
        if not hdr_cols or body_rows == 0:
            return u.inv(tid, "bad_html")
        cols = len(hdr_cols)
        return {
            "task_id": tid,
            "status": "valid",
            "col_count": cols,
            "body_rows": body_rows,
            "th_count": cols,
            "scope_col_count": cols,
            "has_caption": bool(cap),
            "semantic_ok": True,
        }

    def fn_render_hst2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["cases_raw"], 400)
        base = u.str_id(d["problem_base"], 120)
        if raw is None or base is None:
            return u.inv(tid, "bad_input")
        if base.startswith("https://"):
            rest = base[8:]
        elif base.startswith("http://"):
            rest = base[7:]
        else:
            rest = ""
        if not rest or not rest.strip("/"):
            return u.inv(tid, "bad_input")
        for ch in base:
            if ord(ch) < 33 or ord(ch) > 126:
                return u.inv(tid, "bad_input")
        status_map = {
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
        segs = [s.strip() for s in raw.split("|") if s.strip()]
        if not segs:
            return u.inv(tid, "bad_cases")
        seen_names = set()
        m4 = 0
        m5 = 0
        unm = 0
        stat_set = set()
        mapping = []
        pt_set = set()
        bclean = base.rstrip("/")
        for seg in segs:
            if ":" not in seg:
                return u.inv(tid, "bad_cases")
            name, cat = seg.split(":", 1)
            name = name.strip()
            cat = cat.strip().lower()
            if not name or not cat or len(name) > 40 or len(cat) > 30:
                return u.inv(tid, "bad_cases")
            for ch in name:
                if not (("a" <= ch <= "z") or ("A" <= ch <= "Z") or ("0" <= ch <= "9") or ch == "_" or ch == "-"):
                    return u.inv(tid, "bad_cases")
            for ch in cat:
                if not (("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_" or ch == "-"):
                    return u.inv(tid, "bad_cases")
            if name in seen_names:
                return u.inv(tid, "bad_cases")
            seen_names.add(name)
            if cat in status_map:
                st = status_map[cat]
                if 400 <= st <= 499:
                    m4 += 1
                else:
                    m5 += 1
                stat_set.add(st)
                mapping.append(name + ":" + str(st))
                pt_set.add(bclean + "/" + cat)
            else:
                unm += 1
                mapping.append(name + ":unmapped")
        tot = len(segs)
        prob_bps = u.div_he((m4 + m5) * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_cases": tot,
            "map_4xx": m4,
            "map_5xx": m5,
            "unmapped": unm,
            "problem_bps": prob_bps,
            "rfc9110_ok": unm == 0 and (m4 + m5) == tot,
            "statuses": sorted(stat_set),
            "mapping": sorted(mapping),
            "problem_types": sorted(pt_set),
        }

    def fn_render_i18(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        braw = u.str_id(d["base_json"], 600)
        traw = u.str_id(d["target_json"], 600)
        if braw is None or traw is None:
            return u.inv(tid, "bad_input")

        def finite(v, depth):
            if depth > 6:
                raise ValueError("depth")
            if type(v) is float:
                if v != v or v > 1e308 or v < -1e308:
                    raise ValueError("float")
            elif type(v) is list:
                if len(v) > 60:
                    raise ValueError("len")
                for x in v:
                    finite(x, depth + 1)
            elif type(v) is dict:
                if len(v) > 60:
                    raise ValueError("len")
                for x in v.values():
                    finite(x, depth + 1)
            return True

        def flatten(obj):
            out = {}
            stack = [("", obj, 0)]
            while stack:
                prefix, cur, depth = stack.pop()
                if depth > 6:
                    raise ValueError("depth")
                if type(cur) is not dict:
                    if not prefix:
                        raise ValueError("root")
                    if prefix in out:
                        raise ValueError("dup")
                    out[prefix] = cur
                    if len(out) > 120:
                        raise ValueError("len")
                    continue
                for k in cur:
                    if type(k) is not str or not k or len(k) > 40 or "." in k:
                        raise ValueError("key")
                    for ch in k:
                        if ord(ch) < 33 or ord(ch) > 126:
                            raise ValueError("key")
                    nxt = k if not prefix else prefix + "." + k
                    val = cur[k]
                    if type(val) is dict:
                        stack.append((nxt, val, depth + 1))
                    else:
                        if nxt in out:
                            raise ValueError("dup")
                        out[nxt] = val
                        if len(out) > 120:
                            raise ValueError("len")
            return out

        try:
            bo = u.loads(braw)
            to = u.loads(traw)
        except Exception:
            return u.inv(tid, "bad_json")
        if type(bo) is not dict or type(to) is not dict:
            return u.inv(tid, "bad_json")
        try:
            finite(bo, 0)
            finite(to, 0)
            bflat = flatten(bo)
            tflat = flatten(to)
        except ValueError:
            return u.inv(tid, "bad_json")
        if not bflat:
            return u.inv(tid, "bad_json")
        bkeys = set(bflat.keys())
        tkeys = set(tflat.keys())
        missing_l = sorted(bkeys - tkeys)
        extra_l = sorted(tkeys - bkeys)
        matched = len(bkeys & tkeys)
        cov = u.div_he(matched * 10000, len(bkeys))
        return {
            "task_id": tid,
            "status": "valid",
            "base_total": len(bkeys),
            "target_total": len(tkeys),
            "matched_k": matched,
            "missing_k": len(missing_l),
            "extra_k": len(extra_l),
            "cov_bps": cov,
            "parity_ok": len(missing_l) == 0 and len(extra_l) == 0,
            "missing_keys": missing_l,
            "extra_keys": extra_l,
        }

    def fn_render_jqs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        eraw = u.str_id(d["examples_json"], 800)
        fexpr = u.str_id(d["filter_expr"], 120)
        mo = u.int_in(d["max_ops"], 1, 20)
        if eraw is None or fexpr is None or mo is None:
            return u.inv(tid, "bad_input")

        def finite(v, depth):
            if depth > 8:
                raise ValueError("depth")
            if type(v) is float:
                if v != v or v > 1e308 or v < -1e308:
                    raise ValueError("float")
            elif type(v) is list:
                if len(v) > 100:
                    raise ValueError("len")
                for x in v:
                    finite(x, depth + 1)
            elif type(v) is dict:
                if len(v) > 100:
                    raise ValueError("len")
                for x in v.values():
                    finite(x, depth + 1)
            return True

        try:
            ex = u.loads(eraw)
        except Exception:
            return u.inv(tid, "bad_examples")
        if type(ex) is not list or not ex or len(ex) > 40:
            return u.inv(tid, "bad_examples")
        for item in ex:
            if type(item) is not dict or set(item.keys()) != {"input", "output"}:
                return u.inv(tid, "bad_examples")
        try:
            finite(ex, 0)
        except ValueError:
            return u.inv(tid, "bad_examples")

        builtins = {"length", "keys", "type", "reverse", "sort", "unique", "first", "last"}
        stages_raw = [s.strip() for s in fexpr.split("|")]
        if not stages_raw or any(not s for s in stages_raw):
            return u.inv(tid, "bad_filter")
        parsed = []
        norm_parts = []
        for st in stages_raw:
            if st in builtins:
                parsed.append(("b", st))
                norm_parts.append(st)
                continue
            if not st or st[0] != ".":
                return u.inv(tid, "bad_filter")
            segs = []
            i = 1
            m = len(st)
            if m == 1:
                parsed.append(("p", []))
                norm_parts.append(".")
                continue
            while i < m:
                c = st[i]
                if c == "[":
                    close = st.find("]", i + 1)
                    if close < 0:
                        return u.inv(tid, "bad_filter")
                    idx = u.csv_int(st[i + 1:close], 0, 1000)
                    if idx is None:
                        return u.inv(tid, "bad_filter")
                    segs.append(("i", idx))
                    i = close + 1
                else:
                    if not (("a" <= c <= "z") or ("A" <= c <= "Z") or c == "_"):
                        return u.inv(tid, "bad_filter")
                    j = i + 1
                    while j < m and (("a" <= st[j] <= "z") or ("A" <= st[j] <= "Z") or ("0" <= st[j] <= "9") or st[j] == "_"):
                        j += 1
                    nm = st[i:j]
                    if len(nm) > 30:
                        return u.inv(tid, "bad_filter")
                    segs.append(("f", nm))
                    i = j
                if i < m:
                    if st[i] == ".":
                        i += 1
                        if i >= m:
                            return u.inv(tid, "bad_filter")
                    elif st[i] == "[":
                        pass
                    else:
                        return u.inv(tid, "bad_filter")
            parsed.append(("p", segs))
            nstr = "."
            for sk, sv in segs:
                if sk == "f":
                    if nstr == ".":
                        nstr = "." + sv
                    else:
                        nstr = nstr + "." + sv
                else:
                    nstr = nstr + "[" + str(sv) + "]"
            norm_parts.append(nstr)
        filter_norm = " | ".join(norm_parts)

        def apply_stage(stage, val):
            if stage[0] == "p":
                cur = val
                for sk, sv in stage[1]:
                    if sk == "f":
                        if type(cur) is not dict or sv not in cur:
                            return (False, None)
                        cur = cur[sv]
                    else:
                        if type(cur) is not list or sv >= len(cur):
                            return (False, None)
                        cur = cur[sv]
                return (True, cur)
            bname = stage[1]
            if bname == "length":
                if type(val) is str or type(val) is list or type(val) is dict:
                    return (True, len(val))
                return (False, None)
            if bname == "keys":
                if type(val) is dict:
                    return (True, sorted(val.keys()))
                if type(val) is list:
                    return (True, list(range(len(val))))
                return (False, None)
            if bname == "type":
                if val is None:
                    return (True, "null")
                if type(val) is bool:
                    return (True, "boolean")
                if type(val) is int or type(val) is float:
                    return (True, "number")
                if type(val) is str:
                    return (True, "string")
                if type(val) is list:
                    return (True, "array")
                if type(val) is dict:
                    return (True, "object")
                return (False, None)
            if bname == "reverse":
                if type(val) is list:
                    return (True, list(reversed(val)))
                if type(val) is str:
                    return (True, val[::-1])
                return (False, None)
            if bname == "first":
                if (type(val) is list or type(val) is str) and len(val) > 0:
                    return (True, val[0])
                return (False, None)
            if bname == "last":
                if (type(val) is list or type(val) is str) and len(val) > 0:
                    return (True, val[-1])
                return (False, None)
            if bname == "sort":
                if type(val) is not list:
                    return (False, None)
                try:
                    return (True, sorted(val))
                except TypeError:
                    return (False, None)
            if bname == "unique":
                if type(val) is not list:
                    return (False, None)
                try:
                    srt = sorted(val)
                except TypeError:
                    return (False, None)
                out = []
                for x in srt:
                    if not out or not u.eq(out[-1], x):
                        out.append(x)
                return (True, out)
            return (False, None)

        failed = []
        for ei, item in enumerate(ex):
            ok = True
            cur = item["input"]
            for stage in parsed:
                ok, cur = apply_stage(stage, cur)
                if not ok:
                    break
            if not ok or not u.eq(cur, item["output"]):
                failed.append(ei)
        n_ex = len(ex)
        n_pass = n_ex - len(failed)
        pipe_ops = len(parsed)
        excess = pipe_ops - mo if pipe_ops > mo else 0
        return {
            "task_id": tid,
            "status": "valid",
            "examples": n_ex,
            "pass_ex": n_pass,
            "pass_bps": u.div_he(n_pass * 10000, n_ex),
            "pipe_ops": pipe_ops,
            "ops_excess": excess,
            "verified": n_pass == n_ex and excess == 0,
            "failed_indices": failed,
            "filter_norm": filter_norm,
        }

    RENDER_FNS = {
        "graphql-schema-from-json": fn_render_gsj,
        "html-table-to-semantic": fn_render_tbl,
        "http-status-map": fn_render_hst2,
        "i18n-locale-diff": fn_render_i18,
        "jq-filter-synth": fn_render_jqs,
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
