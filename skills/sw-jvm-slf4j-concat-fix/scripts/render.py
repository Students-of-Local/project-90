#!/usr/bin/env python3
"""Deterministic renderer for sw-jvm-slf4j-concat-fix."""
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
  "sw-jvm-slf4j-concat-fix": "sw-jvm-slf4j-concat-fix",
  "sw-kotlin-bangbang-audit": "sw-kotlin-bangbang-audit",
  "sw-kt-data-class-copy-audit": "sw-kt-data-class-copy-audit",
  "sw-makefile-implicit-rule-audit": "sw-makefile-implicit-rule-audit",
  "sw-nix-flake-input-freshness": "sw-nix-flake-input-freshness",
  "sw-oss-lockfile-license-allowlist": "sw-oss-lockfile-license-allowlist",
  "sw-py-abc-to-protocol-refactor": "sw-py-abc-to-protocol-refactor",
  "sw-py-async-blocking-io-scan": "sw-py-async-blocking-io-scan",
  "sw-py-bare-except-audit": "sw-py-bare-except-audit",
  "sw-py-circular-typecheck-guard": "sw-py-circular-typecheck-guard",
  "sw-py-context-manager-refactor": "sw-py-context-manager-refactor",
  "sw-py-dataclasses-slots-audit": "sw-py-dataclasses-slots-audit",
  "sw-py-dead-private-fn-scan": "sw-py-dead-private-fn-scan",
  "sw-py-deprecation-wrapper-gen": "sw-py-deprecation-wrapper-gen",
  "sw-py-dunder-all-sync": "sw-py-dunder-all-sync",
  "sw-py-import-cycle-finder": "sw-py-import-cycle-finder",
  "sw-py-logging-fstring-to-lazy": "sw-py-logging-fstring-to-lazy",
  "sw-py-mutable-default-fix": "sw-py-mutable-default-fix",
  "sw-py-pathlib-ospath-migrate": "sw-py-pathlib-ospath-migrate",
  "sw-py-pep585-pep604-upgrade": "sw-py-pep585-pep604-upgrade"
}
REQ_FIELDS = {
  "sw-jvm-slf4j-concat-fix": [
    "code"
  ],
  "sw-kotlin-bangbang-audit": [
    "kt_src",
    "max_bang"
  ],
  "sw-kt-data-class-copy-audit": [
    "kt_src"
  ],
  "sw-makefile-implicit-rule-audit": [
    "makefile"
  ],
  "sw-nix-flake-input-freshness": [
    "lock_spec",
    "now_epoch",
    "max_days"
  ],
  "sw-oss-lockfile-license-allowlist": [
    "lock_spec",
    "allow"
  ],
  "sw-py-abc-to-protocol-refactor": [
    "py_src"
  ],
  "sw-py-async-blocking-io-scan": [
    "py_src"
  ],
  "sw-py-bare-except-audit": [
    "py_src"
  ],
  "sw-py-circular-typecheck-guard": [
    "py_src"
  ],
  "sw-py-context-manager-refactor": [
    "py_src"
  ],
  "sw-py-dataclasses-slots-audit": [
    "py_src"
  ],
  "sw-py-dead-private-fn-scan": [
    "py_src"
  ],
  "sw-py-deprecation-wrapper-gen": [
    "old_sig",
    "new_sig",
    "since_ver"
  ],
  "sw-py-dunder-all-sync": [
    "py_src"
  ],
  "sw-py-import-cycle-finder": [
    "pkg_src"
  ],
  "sw-py-logging-fstring-to-lazy": [
    "py_src"
  ],
  "sw-py-mutable-default-fix": [
    "py_src"
  ],
  "sw-py-pathlib-ospath-migrate": [
    "py_src"
  ],
  "sw-py-pep585-pep604-upgrade": [
    "py_src"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-jvm-slf4j-concat-fix": [
    "code"
  ],
  "sw-kotlin-bangbang-audit": [
    "kt_src",
    "max_bang"
  ],
  "sw-kt-data-class-copy-audit": [
    "kt_src"
  ],
  "sw-makefile-implicit-rule-audit": [
    "makefile"
  ],
  "sw-nix-flake-input-freshness": [
    "lock_spec",
    "max_days",
    "now_epoch"
  ],
  "sw-oss-lockfile-license-allowlist": [
    "allow",
    "lock_spec"
  ],
  "sw-py-abc-to-protocol-refactor": [
    "py_src"
  ],
  "sw-py-async-blocking-io-scan": [
    "py_src"
  ],
  "sw-py-bare-except-audit": [
    "py_src"
  ],
  "sw-py-circular-typecheck-guard": [
    "py_src"
  ],
  "sw-py-context-manager-refactor": [
    "py_src"
  ],
  "sw-py-dataclasses-slots-audit": [
    "py_src"
  ],
  "sw-py-dead-private-fn-scan": [
    "py_src"
  ],
  "sw-py-deprecation-wrapper-gen": [
    "new_sig",
    "old_sig",
    "since_ver"
  ],
  "sw-py-dunder-all-sync": [
    "py_src"
  ],
  "sw-py-import-cycle-finder": [
    "pkg_src"
  ],
  "sw-py-logging-fstring-to-lazy": [
    "py_src"
  ],
  "sw-py-mutable-default-fix": [
    "py_src"
  ],
  "sw-py-pathlib-ospath-migrate": [
    "py_src"
  ],
  "sw-py-pep585-pep604-upgrade": [
    "py_src"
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
        "slf4j_fix": "sw-jvm-slf4j-concat-fix",
        "kt_bang": "sw-kotlin-bangbang-audit",
        "kt_dcls": "sw-kt-data-class-copy-audit",
        "mk_rule": "sw-makefile-implicit-rule-audit",
        "nix_flk": "sw-nix-flake-input-freshness",
    }

    def fn_render_slf4j_fix(tid, d, u):
        def ok_str(s):
            return (
                isinstance(s, str)
                and s.isascii()
                and 1 <= len(s.strip()) <= 2000
                and "\n" not in s
                and "\r" not in s
                and all(32 <= ord(c) <= 126 for c in s)
            )

        def is_ident(t):
            return bool(t) and (t[0].isalpha() or t[0] == "_") and all(c.isalnum() or c == "_" for c in t)

        def split_top(txt, sep):
            parts = []
            buf = []
            depth = 0
            in_q = False
            esc = False
            for ch in txt:
                if in_q:
                    buf.append(ch)
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == '"':
                        in_q = False
                else:
                    if ch == '"':
                        in_q = True
                        buf.append(ch)
                    elif ch == "(":
                        depth += 1
                        buf.append(ch)
                    elif ch == ")":
                        depth -= 1
                        if depth < 0:
                            return None
                        buf.append(ch)
                    elif ch == sep and depth == 0:
                        parts.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(ch)
            if in_q or depth != 0:
                return None
            parts.append("".join(buf).strip())
            return parts

        def is_str_lit(expr):
            if len(expr) < 2 or expr[0] != '"' or expr[-1] != '"':
                return False
            esc = False
            for i in range(1, len(expr) - 1):
                ch = expr[i]
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    return False
            return not esc

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["code"]
        if not ok_str(raw):
            return u.inv(tid, "bad_input")
        src = raw.strip()
        if src.endswith(";"):
            src = src[:-1].strip()
        if not src:
            return u.inv(tid, "bad_input")
        stmts = split_top(src, ";")
        if stmts is None or any(not st for st in stmts):
            return u.inv(tid, "bad_input")

        levels = {"trace", "debug", "info", "warn", "error"}
        log_calls = 0
        fixed_calls = 0
        out_stmts = []

        for st in stmts:
            lp = st.find("(")
            if lp <= 0 or not st.endswith(")"):
                return u.inv(tid, "bad_input")
            head = st[:lp].strip()
            dot = head.rfind(".")
            if dot <= 0:
                return u.inv(tid, "bad_input")
            recv = head[:dot].strip()
            meth = head[dot + 1 :].strip()
            if not (is_ident(recv) and is_ident(meth)):
                return u.inv(tid, "bad_input")
            body = st[lp + 1 : -1].strip()
            args = split_top(body, ",")
            if args is None or not args or any(not a for a in args):
                return u.inv(tid, "bad_input")
            if meth in levels:
                log_calls += 1
                parts = split_top(args[0], "+")
                if parts is None or any(not p for p in parts):
                    return u.inv(tid, "bad_input")
                has_lit = any(is_str_lit(p) for p in parts)
                has_expr = any(not is_str_lit(p) for p in parts)
                if len(parts) >= 2 and has_lit and has_expr:
                    fmt_chunks = []
                    extra_args = []
                    for p in parts:
                        if is_str_lit(p):
                            fmt_chunks.append(p[1:-1])
                        else:
                            fmt_chunks.append("{}")
                            extra_args.append(p)
                    all_args = ['"' + "".join(fmt_chunks) + '"'] + extra_args + args[1:]
                    out_stmts.append(f"{recv}.{meth}(" + ", ".join(all_args) + ")")
                    fixed_calls += 1
                else:
                    out_stmts.append(f"{recv}.{meth}(" + ", ".join(args) + ")")
            else:
                out_stmts.append(f"{recv}.{meth}(" + ", ".join(args) + ")")

        return {
            "task_id": tid,
            "status": "valid",
            "log_calls": log_calls,
            "fixed_calls": fixed_calls,
            "rewritten": "; ".join(out_stmts),
            "clean": fixed_calls == 0,
        }

    def fn_render_kt_bang(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        src = d["kt_src"]
        mb = u.int_in(d["max_bang"], 0, 1000)
        if (
            not isinstance(src, str)
            or not src.isascii()
            or not (1 <= len(src.strip()) <= 2000)
            or "\n" in src
            or "\r" in src
            or any(ord(c) < 32 or ord(c) == 127 for c in src)
            or mb is None
        ):
            return u.inv(tid, "bad_input")

        # Tokenize Kotlin source while verifying balanced delimiters and strings
        tokens = []
        stack = []
        pairs = {")": "(", "}": "{", "]": "["}
        i = 0
        n = len(src)
        while i < n:
            c = src[i]
            if c == " ":
                i += 1
            elif c == '"':
                i += 1
                esc = False
                closed = False
                while i < n:
                    ch = src[i]
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == '"':
                        closed = True
                        i += 1
                        break
                    i += 1
                if not closed:
                    return u.inv(tid, "bad_input")
                tokens.append(("STR", '""'))
            elif c.isalpha() or c == "_":
                j = i + 1
                while j < n and (src[j].isalnum() or src[j] == "_"):
                    j += 1
                tokens.append(("ID", src[i:j]))
                i = j
            elif c.isdigit():
                j = i + 1
                while j < n and (src[j].isdigit() or src[j] == "_"):
                    j += 1
                tokens.append(("NUM", src[i:j]))
                i = j
            elif c == "!" and i + 1 < n and src[i + 1] == "!":
                tokens.append(("BANG", "!!"))
                i += 2
            elif c in "({[":
                stack.append(c)
                tokens.append(("PUNC", c))
                i += 1
            elif c in ")}]":
                if not stack or stack[-1] != pairs[c]:
                    return u.inv(tid, "bad_input")
                stack.pop()
                tokens.append(("PUNC", c))
                i += 1
            else:
                tokens.append(("PUNC", c))
                i += 1
        if stack:
            return u.inv(tid, "bad_input")

        kt_kw = {"fun", "val", "var", "class", "object", "interface"}
        if not any(k == "ID" and v in kt_kw for k, v in tokens):
            return u.inv(tid, "bad_input")

        plat_recvs = {"System", "Arrays", "Collections", "Optional", "Objects", "Integer", "Runtime", "Thread"}
        bang_ops = 0
        targets = set()
        plat_calls = 0

        for idx, (kind, val) in enumerate(tokens):
            if kind == "BANG":
                bang_ops += 1
                p = idx - 1
                if p < 0:
                    return u.inv(tid, "bad_input")
                if tokens[p] == ("PUNC", ")"):
                    depth = 1
                    p -= 1
                    while p >= 0 and depth > 0:
                        if tokens[p] == ("PUNC", ")"):
                            depth += 1
                        elif tokens[p] == ("PUNC", "("):
                            depth -= 1
                        p -= 1
                if p >= 0 and tokens[p][0] == "ID":
                    targets.add(tokens[p][1])
                else:
                    return u.inv(tid, "bad_input")
            elif (
                kind == "ID"
                and val in plat_recvs
                and idx + 3 < len(tokens)
                and tokens[idx + 1] == ("PUNC", ".")
                and tokens[idx + 2][0] == "ID"
                and tokens[idx + 3] == ("PUNC", "(")
            ):
                plat_calls += 1

        return {
            "task_id": tid,
            "status": "valid",
            "bang_ops": bang_ops,
            "plat_calls": plat_calls,
            "bang_targets": sorted(targets),
            "within_cap": bang_ops <= mb,
        }

    def fn_render_kt_dcls(tid, d, u):
        def is_id(t):
            return bool(t) and (t[0].isalpha() or t[0] == "_") and all(c.isalnum() or c == "_" for c in t)

        def split_lvl(txt, sep):
            out = []
            buf = []
            p_dep = 0
            a_dep = 0
            in_q = False
            esc = False
            for c in txt:
                if in_q:
                    buf.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == '"':
                        in_q = False
                else:
                    if c == '"':
                        in_q = True
                        buf.append(c)
                    elif c == "(":
                        p_dep += 1
                        buf.append(c)
                    elif c == ")":
                        p_dep -= 1
                        if p_dep < 0:
                            return None
                        buf.append(c)
                    elif c == "<":
                        a_dep += 1
                        buf.append(c)
                    elif c == ">":
                        a_dep -= 1
                        if a_dep < 0:
                            return None
                        buf.append(c)
                    elif c == sep and p_dep == 0 and a_dep == 0:
                        out.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(c)
            if in_q or p_dep != 0 or a_dep != 0:
                return None
            out.append("".join(buf).strip())
            return out

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["kt_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        src = raw.strip()
        if src.endswith(";"):
            src = src[:-1].strip()
        if not src:
            return u.inv(tid, "bad_input")
        decls = split_lvl(src, ";")
        if decls is None or any(not x for x in decls):
            return u.inv(tid, "bad_input")

        arr_types = {
            "Array", "IntArray", "LongArray", "ByteArray", "ShortArray",
            "FloatArray", "DoubleArray", "BooleanArray", "CharArray",
        }
        var_fields = []
        arr_fields = []
        seen_cls = set()

        for decl in decls:
            if not decl.startswith("data class ") or not decl.endswith(")"):
                return u.inv(tid, "bad_input")
            rest = decl[len("data class ") :].strip()
            lp = rest.find("(")
            if lp <= 0:
                return u.inv(tid, "bad_input")
            cname = rest[:lp].strip()
            if not is_id(cname) or cname in seen_cls:
                return u.inv(tid, "bad_input")
            seen_cls.add(cname)
            pbody = rest[lp + 1 : -1].strip()
            params = split_lvl(pbody, ",")
            if params is None or not params or any(not p for p in params):
                return u.inv(tid, "bad_input")
            seen_f = set()
            for prm in params:
                if ":" not in prm:
                    return u.inv(tid, "bad_input")
                lhs, rhs = prm.split(":", 1)
                ltoks = lhs.strip().split()
                if len(ltoks) != 2 or ltoks[0] not in ("val", "var") or not is_id(ltoks[1]):
                    return u.inv(tid, "bad_input")
                mod, fname = ltoks
                if fname in seen_f:
                    return u.inv(tid, "bad_input")
                seen_f.add(fname)
                tspec = rhs.split("=", 1)[0].strip()
                if not tspec:
                    return u.inv(tid, "bad_input")
                base_t = tspec.split("<", 1)[0].rstrip("?").strip()
                if not is_id(base_t):
                    return u.inv(tid, "bad_input")
                tag = f"{cname}.{fname}"
                if mod == "var":
                    var_fields.append(tag)
                if base_t in arr_types:
                    arr_fields.append(tag)

        var_fields.sort()
        arr_fields.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "classes": len(decls),
            "var_fields": var_fields,
            "arr_fields": arr_fields,
            "pass_lint": len(var_fields) == 0 and len(arr_fields) == 0,
        }

    def fn_render_mk_rule(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["makefile"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        src = raw.strip()
        if src.endswith(";"):
            src = src[:-1].strip()
        if not src:
            return u.inv(tid, "bad_input")
        clauses = [c.strip() for c in src.split(";")]
        if any(not c for c in clauses):
            return u.inv(tid, "bad_input")

        common_phony = {"all", "clean", "test", "lint", "fmt", "check", "install", "build", "dist", "help"}
        has_doe = False
        declared_phony = set()
        normal_targets = []
        race_targets = set()
        out_writers = {}

        for cl in clauses:
            if "|" in cl:
                hdr, rec = cl.split("|", 1)
            else:
                hdr, rec = cl, ""
            if ":" not in hdr:
                return u.inv(tid, "bad_input")
            lhs, deps = hdr.split(":", 1)
            tlist = lhs.strip().split()
            if not tlist:
                return u.inv(tid, "bad_input")
            if len(tlist) == 1 and tlist[0].startswith("."):
                sp = tlist[0]
                if sp == ".DELETE_ON_ERROR":
                    has_doe = True
                elif sp == ".PHONY":
                    for p in deps.strip().split():
                        declared_phony.add(p)
                continue
            for t in tlist:
                if t not in normal_targets:
                    normal_targets.append(t)
            rec_s = rec.strip()
            if len(tlist) > 1 and rec_s:
                for t in tlist:
                    race_targets.add(t)
            for t in tlist:
                if "%" in t and rec_s and "$@" not in rec_s:
                    race_targets.add(t)
            if rec_s:
                rtoks = rec_s.split()
                for idx, tok in enumerate(rtoks):
                    out_f = None
                    if tok in (">", ">>", "-o") and idx + 1 < len(rtoks):
                        out_f = rtoks[idx + 1]
                    elif tok.startswith(">") and len(tok) > 1 and not tok.startswith(">>"):
                        out_f = tok[1:]
                    if out_f and out_f != "/dev/null":
                        for t in tlist:
                            out_writers.setdefault(out_f.replace("$@", t), set()).add(t)

        if not normal_targets:
            return u.inv(tid, "bad_input")
        for writers in out_writers.values():
            if len(writers) >= 2:
                race_targets.update(writers)

        unphony = sorted(t for t in normal_targets if t in common_phony and t not in declared_phony)
        races = sorted(race_targets)
        return {
            "task_id": tid,
            "status": "valid",
            "targets": len(normal_targets),
            "has_delete_on_error": has_doe,
            "unphony": unphony,
            "race_targets": races,
            "safe": has_doe and len(unphony) == 0 and len(races) == 0,
        }

    def fn_render_nix_flk(tid, d, u):
        def is_hex(s):
            return isinstance(s, str) and 4 <= len(s) <= 64 and all(c in "0123456789abcdefABCDEF" for c in s)

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["lock_spec"]
        now_ep = u.int_in(d["now_epoch"], 1500000000, 2200000000)
        md = u.int_in(d["max_days"], 1, 3650)
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
            or now_ep is None
            or md is None
        ):
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if len(segs) < 2 or not segs[0].startswith("root="):
            return u.inv(tid, "bad_input")
        root_inp = {}
        for pair in [x.strip() for x in segs[0][5:].split(",") if x.strip()]:
            if ":" not in pair:
                return u.inv(tid, "bad_input")
            k, v = pair.split(":", 1)
            if not k or not v:
                return u.inv(tid, "bad_input")
            root_inp[k] = v
        if not root_inp:
            return u.inv(tid, "bad_input")
        nodes = {}
        for seg in segs[1:]:
            toks = seg.split()
            if len(toks) < 4 or toks[0] != "node":
                return u.inv(tid, "bad_input")
            nm = toks[1]
            if nm == "root" or nm in nodes:
                return u.inv(tid, "bad_input")
            kv = {}
            for t in toks[2:]:
                if "=" not in t:
                    return u.inv(tid, "bad_input")
                tk, tv = t.split("=", 1)
                kv[tk] = tv
            rev = kv.get("rev", "")
            ts_s = kv.get("ts", "")
            if not is_hex(rev) or not (ts_s.isascii() and ts_s.isdigit()):
                return u.inv(tid, "bad_input")
            ts = int(ts_s)
            if ts < 0 or ts > now_ep:
                return u.inv(tid, "bad_input")
            in_map = {}
            if "in" in kv:
                for pair in [x.strip() for x in kv["in"].split(",") if x.strip()]:
                    if ":" not in pair:
                        return u.inv(tid, "bad_input")
                    ik, iv = pair.split(":", 1)
                    if not ik or not iv:
                        return u.inv(tid, "bad_input")
                    in_map[ik] = iv
            nodes[nm] = (rev, ts, in_map)
        if any(v not in nodes for v in root_inp.values()):
            return u.inv(tid, "bad_input")
        stale = []
        dups = []
        for nm, (rev, ts, in_map) in nodes.items():
            if (now_ep - ts) // 86400 > md:
                stale.append(nm)
            has_dup = False
            for ik, iv in in_map.items():
                if iv.startswith("@"):
                    continue
                if iv not in nodes:
                    return u.inv(tid, "bad_input")
                if ik in root_inp and iv != root_inp[ik]:
                    has_dup = True
            if has_dup:
                dups.append(nm)
        stale.sort()
        dups.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "input_nodes": len(nodes),
            "stale_nodes": stale,
            "dup_follows": dups,
            "fresh": len(stale) == 0 and len(dups) == 0,
        }

    RENDER_FNS = {
        "sw-jvm-slf4j-concat-fix": fn_render_slf4j_fix,
        "sw-kotlin-bangbang-audit": fn_render_kt_bang,
        "sw-kt-data-class-copy-audit": fn_render_kt_dcls,
        "sw-makefile-implicit-rule-audit": fn_render_mk_rule,
        "sw-nix-flake-input-freshness": fn_render_nix_flk,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "oss_lic": "sw-oss-lockfile-license-allowlist",
        "py_abc": "sw-py-abc-to-protocol-refactor",
        "py_aio": "sw-py-async-blocking-io-scan",
        "py_exc": "sw-py-bare-except-audit",
        "py_cyc": "sw-py-circular-typecheck-guard",
    }

    def fn_render_oss_lic(tid, d, u):
        def ok_ascii(s):
            return (
                isinstance(s, str)
                and s.isascii()
                and 1 <= len(s.strip()) <= 2000
                and "\n" not in s
                and "\r" not in s
                and all(32 <= ord(c) <= 126 for c in s)
            )

        def ok_tok(s):
            return bool(s) and all(c.isalnum() or c in ".-_+" for c in s)

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw_lock = d["lock_spec"]
        raw_allow = d["allow"]
        if not ok_ascii(raw_lock) or not ok_ascii(raw_allow):
            return u.inv(tid, "bad_input")

        allow_parts = [x.strip() for x in raw_allow.strip().split(",")]
        if not allow_parts or any(not ok_tok(x) for x in allow_parts):
            return u.inv(tid, "bad_input")
        allow_set = set(allow_parts)

        ls = raw_lock.strip()
        if ls.endswith(";"):
            ls = ls[:-1].strip()
        if not ls:
            return u.inv(tid, "bad_input")
        entries = [e.strip() for e in ls.split(";")]
        if any(not e for e in entries):
            return u.inv(tid, "bad_input")

        copyleft_set = {
            "GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL-2.1", "LGPL-3.0",
            "MPL-2.0", "SSPL-1.0", "EUPL-1.2", "CC-BY-SA-4.0",
        }
        unk_set = {"UNKNOWN", "NONE", "UNLICENSED", "NOASSERTION", "PROPRIETARY"}

        seen_pv = set()
        copyleft_pkgs = []
        unk_pkgs = []
        disallowed = []

        for ent in entries:
            if "=" not in ent:
                return u.inv(tid, "bad_input")
            lhs, lic_expr = ent.split("=", 1)
            lhs = lhs.strip()
            lic_expr = lic_expr.strip()
            if "@" not in lhs or not lic_expr:
                return u.inv(tid, "bad_input")
            pname, pver = lhs.rsplit("@", 1)
            if not ok_tok(pname) or not ok_tok(pver):
                return u.inv(tid, "bad_input")
            pv = f"{pname}@{pver}"
            if pv in seen_pv:
                return u.inv(tid, "bad_input")
            seen_pv.add(pv)

            has_or = " OR " in lic_expr
            has_and = " AND " in lic_expr
            if has_or and has_and:
                return u.inv(tid, "bad_input")
            if has_or:
                branches = [b.strip() for b in lic_expr.split(" OR ")]
                if any(not ok_tok(b) for b in branches):
                    return u.inv(tid, "bad_input")
                is_allowed = any(b in allow_set for b in branches)
                is_copy = all(b in copyleft_set for b in branches)
                is_unk = all(b in unk_set for b in branches)
            else:
                branches = [b.strip() for b in lic_expr.split(" AND ")] if has_and else [lic_expr]
                if any(not ok_tok(b) for b in branches):
                    return u.inv(tid, "bad_input")
                is_allowed = all(b in allow_set for b in branches)
                is_copy = any(b in copyleft_set for b in branches)
                is_unk = any(b in unk_set for b in branches)

            if is_copy:
                copyleft_pkgs.append(pname)
            if is_unk:
                unk_pkgs.append(pname)
            if not is_allowed:
                disallowed.append(pname)

        return {
            "task_id": tid,
            "status": "valid",
            "pkg_count": len(entries),
            "copyleft_pkgs": sorted(set(copyleft_pkgs)),
            "unknown_pkgs": sorted(set(unk_pkgs)),
            "disallowed_pkgs": sorted(set(disallowed)),
            "blocked": len(disallowed) > 0,
        }

    def fn_render_py_abc(tid, d, u):
        def is_id(s):
            return bool(s) and (s[0].isalpha() or s[0] == "_") and all(c.isalnum() or c == "_" for c in s)

        def split_top(s, sep):
            parts = []
            buf = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for ch in s:
                if q is not None:
                    buf.append(ch)
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == q:
                        q = None
                else:
                    if ch in ("'", '"'):
                        q = ch
                        buf.append(ch)
                    elif ch in "([{":
                        st.append(ch)
                        buf.append(ch)
                    elif ch in ")]}":
                        if not st or st.pop() != mp[ch]:
                            return None
                        buf.append(ch)
                    elif ch == sep and not st:
                        parts.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(ch)
            if q is not None or st:
                return None
            parts.append("".join(buf).strip())
            return parts

        def find_top_colon(s):
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for idx, ch in enumerate(s):
                if q is not None:
                    if esc:
                        esc = False
                    elif ch == "\\":
                        esc = True
                    elif ch == q:
                        q = None
                else:
                    if ch in ("'", '"'):
                        q = ch
                    elif ch in "([{":
                        st.append(ch)
                    elif ch in ")]}":
                        if not st or st.pop() != mp[ch]:
                            return -1
                    elif ch == ":" and not st:
                        return idx
            return -1

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        blocks = split_top(raw.strip(), "|")
        if blocks is None or not blocks or any(not b for b in blocks):
            return u.inv(tid, "bad_input")

        seen_cls = set()
        abc_cnt = 0
        eligible = []
        skipped = []
        protos = []

        for blk in blocks:
            if not blk.startswith("class "):
                return u.inv(tid, "bad_input")
            cpos = find_top_colon(blk)
            if cpos <= 6:
                return u.inv(tid, "bad_input")
            hdr = blk[6:cpos].strip()
            body = blk[cpos + 1 :].strip()
            if not body:
                return u.inv(tid, "bad_input")
            if "(" in hdr:
                if not hdr.endswith(")"):
                    return u.inv(tid, "bad_input")
                lp = hdr.find("(")
                cname = hdr[:lp].strip()
                bases_raw = split_top(hdr[lp + 1 : -1].strip(), ",")
                if bases_raw is None or any(not b for b in bases_raw):
                    return u.inv(tid, "bad_input")
                bases = bases_raw
            else:
                cname = hdr
                bases = []
            if not is_id(cname) or cname in seen_cls:
                return u.inv(tid, "bad_input")
            seen_cls.add(cname)

            members = split_top(body, ";")
            if members is None or not members or any(not m for m in members):
                return u.inv(tid, "bad_input")

            is_abc = any(b in ("ABC", "abc.ABC") for b in bases)
            if not is_abc:
                continue
            abc_cnt += 1

            abs_sigs = []
            stateful = False
            for mem in members:
                if mem.startswith("@abstractmethod "):
                    rest = mem[len("@abstractmethod ") :].strip()
                    if not rest.startswith("def "):
                        return u.inv(tid, "bad_input")
                    mc = find_top_colon(rest)
                    if mc <= 4:
                        return u.inv(tid, "bad_input")
                    sig = rest[:mc].strip()
                    mbody = rest[mc + 1 :].strip()
                    if "(" not in sig or not sig.split("(")[0][4:].strip() or not is_id(sig.split("(")[0][4:].strip()):
                        return u.inv(tid, "bad_input")
                    if mbody in ("...", "pass"):
                        abs_sigs.append(f"{sig}: ...")
                    else:
                        stateful = True
                elif mem.startswith("def "):
                    mc = find_top_colon(mem)
                    if mc <= 4 or not mem[mc + 1 :].strip():
                        return u.inv(tid, "bad_input")
                    stateful = True
                else:
                    stateful = True

            if abs_sigs and not stateful:
                eligible.append(cname)
                other_bases = [b for b in bases if b not in ("ABC", "abc.ABC")]
                new_bases = ["Protocol"] + other_bases
                protos.append(f"class {cname}({', '.join(new_bases)}): " + "; ".join(abs_sigs))
            else:
                skipped.append(cname)

        if abc_cnt == 0:
            return u.inv(tid, "bad_input")
        eligible.sort()
        skipped.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "abc_classes": abc_cnt,
            "eligible": eligible,
            "skipped": skipped,
            "refactored": " | ".join(protos),
        }

    def fn_render_py_aio(tid, d, u):
        def is_id(s):
            return bool(s) and (s[0].isalpha() or s[0] == "_") and all(c.isalnum() or c == "_" for c in s)

        def tokenize(s):
            toks = []
            stack = []
            pairs = {")": "(", "]": "[", "}": "{"}
            i = 0
            n = len(s)
            while i < n:
                c = s[i]
                if c == " ":
                    i += 1
                elif c in ("'", '"'):
                    q = c
                    i += 1
                    esc = False
                    closed = False
                    while i < n:
                        ch = s[i]
                        if esc:
                            esc = False
                        elif ch == "\\":
                            esc = True
                        elif ch == q:
                            closed = True
                            i += 1
                            break
                        i += 1
                    if not closed:
                        return None
                    toks.append(("STR", ""))
                elif c.isalpha() or c == "_":
                    j = i + 1
                    while j < n and (s[j].isalnum() or s[j] == "_"):
                        j += 1
                    toks.append(("ID", s[i:j]))
                    i = j
                elif c.isdigit():
                    j = i + 1
                    while j < n and s[j].isdigit():
                        j += 1
                    toks.append(("NUM", s[i:j]))
                    i = j
                elif c in "([{":
                    stack.append(c)
                    toks.append(("P", c))
                    i += 1
                elif c in ")]}":
                    if not stack or stack.pop() != pairs[c]:
                        return None
                    toks.append(("P", c))
                    i += 1
                else:
                    toks.append(("P", c))
                    i += 1
            if stack:
                return None
            return toks

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        all_toks = tokenize(raw.strip())
        if all_toks is None or not all_toks:
            return u.inv(tid, "bad_input")

        # Split top-level functions by '|' at depth 0
        fn_toks_list = []
        cur = []
        depth = 0
        for tk in all_toks:
            if tk[0] == "P" and tk[1] in "([{":
                depth += 1
                cur.append(tk)
            elif tk[0] == "P" and tk[1] in ")]}":
                depth -= 1
                cur.append(tk)
            elif tk == ("P", "|") and depth == 0:
                if not cur:
                    return u.inv(tid, "bad_input")
                fn_toks_list.append(cur)
                cur = []
            else:
                cur.append(tk)
        if not cur:
            return u.inv(tid, "bad_input")
        fn_toks_list.append(cur)

        blocking_2 = {
            ("time", "sleep"),
            ("requests", "get"),
            ("requests", "post"),
            ("requests", "put"),
            ("requests", "delete"),
            ("requests", "request"),
            ("subprocess", "run"),
            ("subprocess", "call"),
            ("subprocess", "check_output"),
            ("os", "system"),
            ("socket", "create_connection"),
        }
        blocking_3 = {("urllib", "request", "urlopen")}

        async_cnt = 0
        offenders = []
        seen_fns = set()

        for ftoks in fn_toks_list:
            is_async = False
            idx = 0
            if ftoks[0] == ("ID", "async"):
                is_async = True
                idx = 1
            if idx + 3 >= len(ftoks) or ftoks[idx] != ("ID", "def"):
                return u.inv(tid, "bad_input")
            if ftoks[idx + 1][0] != "ID" or not is_id(ftoks[idx + 1][1]):
                return u.inv(tid, "bad_input")
            fname = ftoks[idx + 1][1]
            if fname in seen_fns:
                return u.inv(tid, "bad_input")
            seen_fns.add(fname)
            if ftoks[idx + 2] != ("P", "("):
                return u.inv(tid, "bad_input")
            # Find header colon at depth 0
            dep = 0
            col = -1
            for k in range(idx + 2, len(ftoks)):
                if ftoks[k][0] == "P" and ftoks[k][1] in "([{":
                    dep += 1
                elif ftoks[k][0] == "P" and ftoks[k][1] in ")]}":
                    dep -= 1
                elif ftoks[k] == ("P", ":") and dep == 0:
                    col = k
                    break
            if col == -1 or col + 1 >= len(ftoks):
                return u.inv(tid, "bad_input")
            if not is_async:
                continue
            async_cnt += 1
            body = ftoks[col + 1 :]
            m = len(body)
            j = 0
            while j < m:
                if (
                    j + 5 < m
                    and body[j][0] == "ID"
                    and body[j + 1] == ("P", ".")
                    and body[j + 2][0] == "ID"
                    and body[j + 3] == ("P", ".")
                    and body[j + 4][0] == "ID"
                    and body[j + 5] == ("P", "(")
                    and (body[j][1], body[j + 2][1], body[j + 4][1]) in blocking_3
                ):
                    if j == 0 or body[j - 1] != ("ID", "await"):
                        offenders.append({"fn": fname, "call": f"{body[j][1]}.{body[j + 2][1]}.{body[j + 4][1]}"})
                    j += 6
                    continue
                if (
                    j + 3 < m
                    and body[j][0] == "ID"
                    and body[j + 1] == ("P", ".")
                    and body[j + 2][0] == "ID"
                    and body[j + 3] == ("P", "(")
                    and (body[j][1], body[j + 2][1]) in blocking_2
                ):
                    if j == 0 or (body[j - 1] != ("ID", "await") and body[j - 1] != ("P", ".")):
                        offenders.append({"fn": fname, "call": f"{body[j][1]}.{body[j + 2][1]}"})
                    j += 4
                    continue
                if j + 1 < m and body[j] == ("ID", "open") and body[j + 1] == ("P", "("):
                    if j == 0 or (body[j - 1] != ("P", ".") and body[j - 1] != ("ID", "await")):
                        offenders.append({"fn": fname, "call": "open"})
                    j += 2
                    continue
                j += 1

        if async_cnt == 0:
            return u.inv(tid, "bad_input")
        offenders.sort(key=lambda x: (x["fn"], x["call"]))
        return {
            "task_id": tid,
            "status": "valid",
            "async_fns": async_cnt,
            "blocking_hits": len(offenders),
            "offenders": offenders,
            "clean": len(offenders) == 0,
        }

    def fn_render_py_exc(tid, d, u):
        def tokenize(s):
            toks = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            i = 0
            n = len(s)
            while i < n:
                c = s[i]
                if c == " ":
                    i += 1
                elif c in ("'", '"'):
                    q = c
                    i += 1
                    esc = False
                    closed = False
                    while i < n:
                        ch = s[i]
                        if esc:
                            esc = False
                        elif ch == "\\":
                            esc = True
                        elif ch == q:
                            closed = True
                            i += 1
                            break
                        i += 1
                    if not closed:
                        return None
                    toks.append(("STR", ""))
                elif s[i : i + 3] == "...":
                    toks.append(("ELL", "..."))
                    i += 3
                elif c.isalpha() or c == "_":
                    j = i + 1
                    while j < n and (s[j].isalnum() or s[j] == "_"):
                        j += 1
                    toks.append(("ID", s[i:j]))
                    i = j
                elif c.isdigit():
                    j = i + 1
                    while j < n and s[j].isdigit():
                        j += 1
                    toks.append(("NUM", s[i:j]))
                    i = j
                elif c in "([{":
                    st.append(c)
                    toks.append(("P", c))
                    i += 1
                elif c in ")]}":
                    if not st or st.pop() != mp[c]:
                        return None
                    toks.append(("P", c))
                    i += 1
                else:
                    toks.append(("P", c))
                    i += 1
            if st:
                return None
            return toks

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        toks = tokenize(raw.strip())
        if toks is None or not toks:
            return u.inv(tid, "bad_input")

        # Split blocks on depth-0 '|'
        blocks = []
        cur = []
        dep = 0
        for tk in toks:
            if tk[0] == "P" and tk[1] in "([{":
                dep += 1
                cur.append(tk)
            elif tk[0] == "P" and tk[1] in ")]}":
                dep -= 1
                cur.append(tk)
            elif tk == ("P", "|") and dep == 0:
                if not cur:
                    return u.inv(tid, "bad_input")
                blocks.append(cur)
                cur = []
            else:
                cur.append(tk)
        if not cur:
            return u.inv(tid, "bad_input")
        blocks.append(cur)

        bare_cnt = 0
        swallow_cnt = 0
        findings = []

        for b_idx, blk in enumerate(blocks):
            if len(blk) < 4 or blk[0] != ("ID", "try") or blk[1] != ("P", ":"):
                return u.inv(tid, "bad_input")
            # Find clause boundaries at depth 0: except / else / finally
            clauses = []
            k = 2
            n = len(blk)
            d0 = 0
            c_start = 2
            c_kind = "try"
            while k < n:
                tk = blk[k]
                if tk[0] == "P" and tk[1] in "([{":
                    d0 += 1
                elif tk[0] == "P" and tk[1] in ")]}":
                    d0 -= 1
                elif d0 == 0 and tk[0] == "ID" and tk[1] in ("except", "else", "finally"):
                    clauses.append((c_kind, blk[c_start:k]))
                    c_kind = tk[1]
                    c_start = k + 1
                k += 1
            clauses.append((c_kind, blk[c_start:]))

            if not clauses[0][1]:
                return u.inv(tid, "bad_input")
            exc_clauses = [c for c in clauses[1:] if c[0] == "except"]
            if not exc_clauses:
                return u.inv(tid, "bad_input")

            blk_issues = set()
            for kind, seg in clauses[1:]:
                # Find header colon at depth 0
                d1 = 0
                col = -1
                for j, tk in enumerate(seg):
                    if tk[0] == "P" and tk[1] in "([{":
                        d1 += 1
                    elif tk[0] == "P" and tk[1] in ")]}":
                        d1 -= 1
                    elif tk == ("P", ":") and d1 == 0:
                        col = j
                        break
                if col == -1 or col + 1 >= len(seg):
                    return u.inv(tid, "bad_input")
                hdr = seg[:col]
                bdy = seg[col + 1 :]
                if kind in ("else", "finally"):
                    if hdr:
                        return u.inv(tid, "bad_input")
                    continue
                if not hdr:
                    bare_cnt += 1
                    blk_issues.add("bare")
                # Check if handler body is purely pass / ... (ignoring ';')
                stmts = [t for t in bdy if t != ("P", ";")]
                if stmts and all(t in (("ID", "pass"), ("ELL", "...")) for t in stmts):
                    swallow_cnt += 1
                    blk_issues.add("swallowed")

            if blk_issues:
                findings.append({"block": b_idx, "issues": sorted(blk_issues)})

        return {
            "task_id": tid,
            "status": "valid",
            "try_blocks": len(blocks),
            "bare_cnt": bare_cnt,
            "swallowed_cnt": swallow_cnt,
            "findings": findings,
            "needs_fix": len(findings) > 0,
        }

    def fn_render_py_cyc(tid, d, u):
        def is_id(w):
            return bool(w) and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def is_mod(m):
            ps = m.split(".")
            return bool(ps) and all(is_id(p) for p in ps)

        def split_top(s, sep):
            out = []
            buf = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for c in s:
                if q is not None:
                    buf.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                else:
                    if c in ("'", '"'):
                        q = c
                        buf.append(c)
                    elif c in "([{":
                        st.append(c)
                        buf.append(c)
                    elif c in ")]}":
                        if not st or st.pop() != mp[c]:
                            return None
                        buf.append(c)
                    elif c == sep and not st:
                        out.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(c)
            if q is not None or st:
                return None
            out.append("".join(buf).strip())
            return out

        def extract_ids(expr):
            ids = set()
            i = 0
            n = len(expr)
            q = None
            esc = False
            while i < n:
                c = expr[i]
                if q is not None:
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                    i += 1
                elif c in ("'", '"'):
                    q = c
                    i += 1
                elif c.isalpha() or c == "_":
                    j = i + 1
                    while j < n and (expr[j].isalnum() or expr[j] == "_"):
                        j += 1
                    ids.add(expr[i:j])
                    i = j
                else:
                    i += 1
            return ids

        def find_colon0(s):
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for idx, c in enumerate(s):
                if q is not None:
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                elif c in ("'", '"'):
                    q = c
                elif c in "([{":
                    st.append(c)
                elif c in ")]}":
                    if not st or st.pop() != mp[c]:
                        return -1
                elif c == ":" and not st:
                    return idx
            return -1

        def parse_def_stmt(stmt, ann_ids, rt_ids):
            s = stmt[6:].strip() if stmt.startswith("async ") else stmt
            if not s.startswith("def "):
                return False
            col = find_colon0(s)
            if col <= 4:
                return False
            hdr = s[4:col].strip()
            body = s[col + 1 :].strip()
            if not body:
                return False
            lp = hdr.find("(")
            if lp <= 0:
                return False
            fn = hdr[:lp].strip()
            if not is_id(fn):
                return False
            # Find matching ')'
            dep = 0
            rp = -1
            for i in range(lp, len(hdr)):
                if hdr[i] == "(":
                    dep += 1
                elif hdr[i] == ")":
                    dep -= 1
                    if dep == 0:
                        rp = i
                        break
            if rp == -1:
                return False
            pstr = hdr[lp + 1 : rp].strip()
            tail = hdr[rp + 1 :].strip()
            if tail:
                if not tail.startswith("->"):
                    return False
                ann_ids.update(extract_ids(tail[2:].strip()))
            if pstr:
                params = split_top(pstr, ",")
                if params is None:
                    return False
                for prm in params:
                    if not prm:
                        continue
                    if "=" in prm:
                        lhs, dval = prm.split("=", 1)
                        rt_ids.update(extract_ids(dval))
                    else:
                        lhs = prm
                    if ":" in lhs:
                        _, ann = lhs.split(":", 1)
                        ann_ids.update(extract_ids(ann))
            rt_ids.update(extract_ids(body))
            return True

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        stmts = split_top(raw.strip(), "|")
        if stmts is None or len(stmts) < 2 or any(not s for s in stmts):
            return u.inv(tid, "bad_input")

        sym_to_mod = {}
        imp_cnt = 0
        code_cnt = 0
        ann_ids = set()
        rt_ids = set()

        for st in stmts:
            if st.startswith("from "):
                pos = st.find(" import ")
                if pos <= 5:
                    return u.inv(tid, "bad_input")
                mod_part, names_part = st[5:pos], st[pos + 8:]
                mod = mod_part.strip()
                if not is_mod(mod):
                    return u.inv(tid, "bad_input")
                names = [x.strip() for x in names_part.split(",")]
                if not names or any(not is_id(x) for x in names):
                    return u.inv(tid, "bad_input")
                imp_cnt += 1
                if mod == "__future__":
                    continue
                for nm in names:
                    if mod == "typing" and nm == "TYPE_CHECKING":
                        continue
                    sym_to_mod[nm] = mod
            elif st.startswith("import "):
                mods = [x.strip() for x in st[7:].split(",")]
                if not mods or any(not is_mod(m) for m in mods):
                    return u.inv(tid, "bad_input")
                imp_cnt += 1
                for m in mods:
                    sym_to_mod[m.split(".")[0]] = m
            elif st.startswith("def ") or st.startswith("async def "):
                code_cnt += 1
                if not parse_def_stmt(st, ann_ids, rt_ids):
                    return u.inv(tid, "bad_input")
            elif st.startswith("class "):
                code_cnt += 1
                col = find_colon0(st)
                if col <= 6:
                    return u.inv(tid, "bad_input")
                chdr = st[6:col].strip()
                cbdy = st[col + 1 :].strip()
                if not cbdy:
                    return u.inv(tid, "bad_input")
                if "(" in chdr:
                    if not chdr.endswith(")"):
                        return u.inv(tid, "bad_input")
                    rt_ids.update(extract_ids(chdr[chdr.find("(") + 1 : -1]))
                sub = split_top(cbdy, ";")
                if sub is None or any(not x for x in sub):
                    return u.inv(tid, "bad_input")
                for m in sub:
                    if m.startswith("def ") or m.startswith("async def "):
                        if not parse_def_stmt(m, ann_ids, rt_ids):
                            return u.inv(tid, "bad_input")
                    else:
                        mc = find_colon0(m)
                        if mc > 0:
                            rest = m[mc + 1 :].strip()
                            if "=" in rest:
                                an, vl = rest.split("=", 1)
                                ann_ids.update(extract_ids(an))
                                rt_ids.update(extract_ids(vl))
                            else:
                                ann_ids.update(extract_ids(rest))
                        else:
                            rt_ids.update(extract_ids(m))
            else:
                code_cnt += 1
                mc = find_colon0(st)
                if mc > 0 and is_id(st[:mc].strip()):
                    rest = st[mc + 1 :].strip()
                    if "=" in rest:
                        an, vl = rest.split("=", 1)
                        ann_ids.update(extract_ids(an))
                        rt_ids.update(extract_ids(vl))
                    else:
                        ann_ids.update(extract_ids(rest))
                else:
                    rt_ids.update(extract_ids(st))

        if imp_cnt == 0 or code_cnt == 0 or not sym_to_mod:
            return u.inv(tid, "bad_input")

        rt_syms = sorted(s for s in sym_to_mod if s in rt_ids)
        to_syms = sorted(s for s in sym_to_mod if s in ann_ids and s not in rt_ids)

        guard = ""
        if to_syms:
            by_mod = {}
            for s in to_syms:
                by_mod.setdefault(sym_to_mod[s], []).append(s)
            imp_clauses = [f"from {m} import {', '.join(sorted(ss))}" for m, ss in sorted(by_mod.items())]
            guard = "from __future__ import annotations; from typing import TYPE_CHECKING; if TYPE_CHECKING: " + "; ".join(imp_clauses)

        return {
            "task_id": tid,
            "status": "valid",
            "type_only_syms": to_syms,
            "runtime_syms": rt_syms,
            "needs_guard": len(to_syms) > 0,
            "guarded_header": guard,
        }

    RENDER_FNS = {
        "sw-oss-lockfile-license-allowlist": fn_render_oss_lic,
        "sw-py-abc-to-protocol-refactor": fn_render_py_abc,
        "sw-py-async-blocking-io-scan": fn_render_py_aio,
        "sw-py-bare-except-audit": fn_render_py_exc,
        "sw-py-circular-typecheck-guard": fn_render_py_cyc,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "py_ctx": "sw-py-context-manager-refactor",
        "py_dc": "sw-py-dataclasses-slots-audit",
        "py_dead": "sw-py-dead-private-fn-scan",
        "py_dep": "sw-py-deprecation-wrapper-gen",
        "py_all": "sw-py-dunder-all-sync",
    }

    def fn_render_py_ctx(tid, d, u):
        def is_id(w):
            return bool(w) and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def split_top(s, sep):
            out = []
            buf = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for c in s:
                if q is not None:
                    buf.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                else:
                    if c in ("'", '"'):
                        q = c
                        buf.append(c)
                    elif c in "([{":
                        st.append(c)
                        buf.append(c)
                    elif c in ")]}":
                        if not st or st.pop() != mp[c]:
                            return None
                        buf.append(c)
                    elif c == sep and not st:
                        out.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(c)
            if q is not None or st:
                return None
            out.append("".join(buf).strip())
            return out

        def find_kw_top(s, kw):
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            i = 0
            n = len(s)
            klen = len(kw)
            while i < n:
                c = s[i]
                if q is not None:
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                    i += 1
                    continue
                if c in "([{":
                    st.append(c)
                    i += 1
                    continue
                if c in ")]}":
                    if not st or st.pop() != mp[c]:
                        return -1
                    i += 1
                    continue
                if not st and s[i : i + klen] == kw:
                    before_ok = (i == 0) or not (s[i - 1].isalnum() or s[i - 1] == "_")
                    after_ok = (i + klen == n) or not (s[i + klen].isalnum() or s[i + klen] == "_")
                    if before_ok and after_ok:
                        return i
                i += 1
            return -1

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        blocks = split_top(raw.strip(), "|")
        if blocks is None or not blocks or any(not b for b in blocks):
            return u.inv(tid, "bad_input")

        ref_cnt = 0
        with_cnt = 0
        out_blocks = []

        for blk in blocks:
            if blk.startswith("with "):
                col = blk.find(":")
                if col <= 5 or not blk[col + 1 :].strip():
                    return u.inv(tid, "bad_input")
                with_cnt += 1
                out_blocks.append(blk)
                continue
            semi = split_top(blk, ";")
            if semi is None or len(semi) != 2 or not semi[0] or not semi[1]:
                return u.inv(tid, "bad_input")
            setup, tf = semi
            if not tf.startswith("try:"):
                return u.inv(tid, "bad_input")
            fin_pos = find_kw_top(tf, "finally")
            if fin_pos <= 4:
                return u.inv(tid, "bad_input")
            try_body = tf[4:fin_pos].strip()
            fin_tail = tf[fin_pos + 7 :].strip()
            if not try_body or not fin_tail.startswith(":"):
                return u.inv(tid, "bad_input")
            cleanup = fin_tail[1:].strip()
            if not cleanup:
                return u.inv(tid, "bad_input")

            if "=" in setup and not setup.endswith(".acquire()"):
                lhs, rhs = setup.split("=", 1)
                var = lhs.strip()
                call = rhs.strip()
                if not is_id(var) or not call.startswith("open(") or not call.endswith(")"):
                    return u.inv(tid, "bad_input")
                if not call[5:-1].strip():
                    return u.inv(tid, "bad_input")
                if cleanup != f"{var}.close()":
                    return u.inv(tid, "bad_input")
                out_blocks.append(f"with {call} as {var}: {try_body}")
                ref_cnt += 1
            elif setup.endswith(".acquire()"):
                obj = setup[: -len(".acquire()")].strip()
                if not obj or not all(is_id(p) for p in obj.split(".")):
                    return u.inv(tid, "bad_input")
                if cleanup != f"{obj}.release()":
                    return u.inv(tid, "bad_input")
                out_blocks.append(f"with {obj}: {try_body}")
                ref_cnt += 1
            else:
                return u.inv(tid, "bad_input")

        return {
            "task_id": tid,
            "status": "valid",
            "refactored_cnt": ref_cnt,
            "existing_with": with_cnt,
            "rewritten": " | ".join(out_blocks),
            "all_managed": ref_cnt == 0,
        }

    def fn_render_py_dc(tid, d, u):
        def is_id(w):
            return bool(w) and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def split_top(s, sep):
            out = []
            buf = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for c in s:
                if q is not None:
                    buf.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                else:
                    if c in ("'", '"'):
                        q = c
                        buf.append(c)
                    elif c in "([{":
                        st.append(c)
                        buf.append(c)
                    elif c in ")]}":
                        if not st or st.pop() != mp[c]:
                            return None
                        buf.append(c)
                    elif c == sep and not st:
                        out.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(c)
            if q is not None or st:
                return None
            out.append("".join(buf).strip())
            return out

        def lex(s):
            toks = []
            i = 0
            n = len(s)
            while i < n:
                c = s[i]
                if c == " ":
                    i += 1
                elif c in ("'", '"'):
                    q = c
                    i += 1
                    esc = False
                    while i < n:
                        if esc:
                            esc = False
                        elif s[i] == "\\":
                            esc = True
                        elif s[i] == q:
                            i += 1
                            break
                        i += 1
                    toks.append(("STR", ""))
                elif c.isalpha() or c == "_":
                    j = i + 1
                    while j < n and (s[j].isalnum() or s[j] == "_"):
                        j += 1
                    toks.append(("ID", s[i:j]))
                    i = j
                elif s[i : i + 2] in ("==", "!=", "<=", ">=", "+=", "-=", "*=", "/="):
                    toks.append(("OP", s[i : i + 2]))
                    i += 2
                else:
                    toks.append(("OP", c))
                    i += 1
            return toks

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        blocks = split_top(raw.strip(), "|")
        if blocks is None or not blocks or any(not b for b in blocks):
            return u.inv(tid, "bad_input")

        valid_kw = {"slots", "frozen", "order", "eq", "kw_only", "repr", "init"}
        add_slots = []
        freeze_elig = []
        slotted_cnt = 0
        seen_cls = set()

        for blk in blocks:
            if not blk.startswith("@dataclass"):
                return u.inv(tid, "bad_input")
            rest = blk[len("@dataclass") :].strip()
            is_slots = False
            is_frozen = False
            if rest.startswith("("):
                dep = 0
                rp = -1
                for i, c in enumerate(rest):
                    if c == "(":
                        dep += 1
                    elif c == ")":
                        dep -= 1
                        if dep == 0:
                            rp = i
                            break
                if rp == -1:
                    return u.inv(tid, "bad_input")
                kw_str = rest[1:rp].strip()
                if kw_str:
                    kws = split_top(kw_str, ",")
                    if kws is None:
                        return u.inv(tid, "bad_input")
                    for kw in kws:
                        if "=" not in kw:
                            return u.inv(tid, "bad_input")
                        kk, kv = kw.split("=", 1)
                        kk, kv = kk.strip(), kv.strip()
                        if kk not in valid_kw or kv not in ("True", "False"):
                            return u.inv(tid, "bad_input")
                        if kk == "slots":
                            is_slots = kv == "True"
                        elif kk == "frozen":
                            is_frozen = kv == "True"
                rest = rest[rp + 1 :].strip()

            if not rest.startswith("class "):
                return u.inv(tid, "bad_input")
            cpos = rest.find(":")
            if cpos <= 6:
                return u.inv(tid, "bad_input")
            hdr = rest[6:cpos].strip()
            body = rest[cpos + 1 :].strip()
            if not body:
                return u.inv(tid, "bad_input")
            cname = hdr.split("(", 1)[0].strip()
            if not is_id(cname) or cname in seen_cls:
                return u.inv(tid, "bad_input")
            seen_cls.add(cname)

            toks = lex(body)
            has_dict_ref = any(t == ("ID", "__dict__") or t == ("ID", "__slots__") for t in toks)
            mutates_self = False
            m = len(toks)
            for i in range(m):
                if (
                    i + 3 < m
                    and toks[i] == ("ID", "self")
                    and toks[i + 1] == ("OP", ".")
                    and toks[i + 2][0] == "ID"
                    and toks[i + 3][0] == "OP"
                    and toks[i + 3][1] in ("=", "+=", "-=", "*=", "/=")
                ):
                    mutates_self = True
                    break
                if (
                    i + 3 < m
                    and toks[i] == ("ID", "del")
                    and toks[i + 1] == ("ID", "self")
                    and toks[i + 2] == ("OP", ".")
                ):
                    mutates_self = True
                    break

            if is_slots:
                slotted_cnt += 1
            elif not has_dict_ref:
                add_slots.append(cname)
            if not is_frozen and not mutates_self:
                freeze_elig.append(cname)

        add_slots.sort()
        freeze_elig.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "dc_count": len(blocks),
            "add_slots": add_slots,
            "freeze_elig": freeze_elig,
            "already_slotted": slotted_cnt,
        }

    def fn_render_py_dead(tid, d, u):
        def is_id(w):
            return bool(w) and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def tokenize(s):
            toks = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            i = 0
            n = len(s)
            while i < n:
                c = s[i]
                if c == " ":
                    i += 1
                elif c in ("'", '"'):
                    q = c
                    i += 1
                    esc = False
                    closed = False
                    while i < n:
                        if esc:
                            esc = False
                        elif s[i] == "\\":
                            esc = True
                        elif s[i] == q:
                            closed = True
                            i += 1
                            break
                        i += 1
                    if not closed:
                        return None
                    toks.append(("STR", ""))
                elif c.isalpha() or c == "_":
                    j = i + 1
                    while j < n and (s[j].isalnum() or s[j] == "_"):
                        j += 1
                    toks.append(("ID", s[i:j]))
                    i = j
                elif c.isdigit():
                    j = i + 1
                    while j < n and s[j].isdigit():
                        j += 1
                    toks.append(("NUM", s[i:j]))
                    i = j
                elif c in "([{":
                    st.append(c)
                    toks.append(("P", c))
                    i += 1
                elif c in ")]}":
                    if not st or st.pop() != mp[c]:
                        return None
                    toks.append(("P", c))
                    i += 1
                else:
                    toks.append(("P", c))
                    i += 1
            if st:
                return None
            return toks

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        toks = tokenize(raw.strip())
        if toks is None or not toks:
            return u.inv(tid, "bad_input")

        fn_chunks = []
        cur = []
        dep = 0
        for tk in toks:
            if tk[0] == "P" and tk[1] in "([{":
                dep += 1
                cur.append(tk)
            elif tk[0] == "P" and tk[1] in ")]}":
                dep -= 1
                cur.append(tk)
            elif tk == ("P", "|") and dep == 0:
                if not cur:
                    return u.inv(tid, "bad_input")
                fn_chunks.append(cur)
                cur = []
            else:
                cur.append(tk)
        if not cur:
            return u.inv(tid, "bad_input")
        fn_chunks.append(cur)

        fn_bodies = {}
        for chunk in fn_chunks:
            off = 1 if chunk[0] == ("ID", "async") else 0
            if off + 3 >= len(chunk) or chunk[off] != ("ID", "def") or chunk[off + 1][0] != "ID" or chunk[off + 2] != ("P", "("):
                return u.inv(tid, "bad_input")
            fname = chunk[off + 1][1]
            if not is_id(fname) or fname in fn_bodies:
                return u.inv(tid, "bad_input")
            lv = 0
            col = -1
            for k in range(off + 2, len(chunk)):
                if chunk[k][0] == "P" and chunk[k][1] in "([{":
                    lv += 1
                elif chunk[k][0] == "P" and chunk[k][1] in ")]}":
                    lv -= 1
                elif chunk[k] == ("P", ":") and lv == 0:
                    col = k
                    break
            if col == -1 or col + 1 >= len(chunk):
                return u.inv(tid, "bad_input")
            fn_bodies[fname] = chunk[col + 1 :]

        all_fns = set(fn_bodies.keys())
        privs = sorted(f for f in all_fns if f.startswith("_") and not (len(f) >= 4 and f.startswith("__") and f.endswith("__")))
        roots = [f for f in all_fns if f not in privs]

        adj = {f: set() for f in all_fns}
        for caller, body in fn_bodies.items():
            for i, tk in enumerate(body):
                if tk[0] == "ID" and tk[1] in all_fns and tk[1] != caller:
                    if i == 0 or body[i - 1] != ("P", "."):
                        adj[caller].add(tk[1])

        if roots:
            visited = set(roots)
            queue = list(roots)
            while queue:
                u_fn = queue.pop(0)
                for v_fn in adj[u_fn]:
                    if v_fn not in visited:
                        visited.add(v_fn)
                        queue.append(v_fn)
            live = sorted(f for f in privs if f in visited)
            dead = sorted(f for f in privs if f not in visited)
        else:
            referenced = set()
            for caller, outs in adj.items():
                referenced.update(outs)
            live = sorted(f for f in privs if f in referenced)
            dead = sorted(f for f in privs if f not in referenced)

        return {
            "task_id": tid,
            "status": "valid",
            "priv_fns": len(privs),
            "live_priv": live,
            "dead_priv": dead,
            "clean": len(dead) == 0,
        }

    def fn_render_py_dep(tid, d, u):
        def ok_ascii(s):
            return (
                isinstance(s, str)
                and s.isascii()
                and 1 <= len(s.strip()) <= 2000
                and "\n" not in s
                and "\r" not in s
                and all(32 <= ord(c) <= 126 for c in s)
            )

        def is_id(w):
            return bool(w) and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def split_top(s, sep):
            out = []
            buf = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for c in s:
                if q is not None:
                    buf.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                else:
                    if c in ("'", '"'):
                        q = c
                        buf.append(c)
                    elif c in "([{":
                        st.append(c)
                        buf.append(c)
                    elif c in ")]}":
                        if not st or st.pop() != mp[c]:
                            return None
                        buf.append(c)
                    elif c == sep and not st:
                        out.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(c)
            if q is not None or st:
                return None
            out.append("".join(buf).strip())
            return out

        def parse_sig(sig):
            s = sig.strip()
            if not s.startswith("def "):
                return None
            rest = s[4:].strip()
            lp = rest.find("(")
            if lp <= 0:
                return None
            fname = rest[:lp].strip()
            if not is_id(fname):
                return None
            dep = 0
            rp = -1
            q = None
            esc = False
            for i in range(lp, len(rest)):
                c = rest[i]
                if q is not None:
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                elif c in ("'", '"'):
                    q = c
                elif c == "(":
                    dep += 1
                elif c == ")":
                    dep -= 1
                    if dep == 0:
                        rp = i
                        break
            if rp == -1:
                return None
            tail = rest[rp + 1 :].strip()
            if tail and not tail.startswith("->"):
                return None
            if tail and not tail[2:].strip():
                return None
            pstr = rest[lp + 1 : rp].strip()
            params = []
            seen = set()
            saw_default = False
            kw_only = False
            if pstr:
                parts = split_top(pstr, ",")
                if parts is None or any(not p for p in parts):
                    return None
                for p in parts:
                    if p == "*":
                        if kw_only:
                            return None
                        kw_only = True
                        continue
                    eq_parts = split_top(p, "=")
                    if eq_parts is None or len(eq_parts) > 2:
                        return None
                    has_def = len(eq_parts) == 2
                    if has_def and not eq_parts[1]:
                        return None
                    if not has_def and saw_default and not kw_only:
                        return None
                    if has_def:
                        saw_default = True
                    lhs = eq_parts[0]
                    pname = lhs.split(":", 1)[0].strip()
                    if not is_id(pname) or pname in seen:
                        return None
                    seen.add(pname)
                    params.append((pname, has_def))
            return fname, params, s

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        osig = d["old_sig"]
        nsig = d["new_sig"]
        sver = d["since_ver"]
        if not (ok_ascii(osig) and ok_ascii(nsig) and ok_ascii(sver)):
            return u.inv(tid, "bad_input")

        vparts = sver.strip().split(".")
        if len(vparts) not in (2, 3) or any(not u.digits(vp) or int(vp) > 999 for vp in vparts):
            return u.inv(tid, "bad_input")
        ver_clean = sver.strip()

        old_p = parse_sig(osig)
        new_p = parse_sig(nsig)
        if old_p is None or new_p is None:
            return u.inv(tid, "bad_input")
        oname, oparams, oclean = old_p
        nname, nparams, _ = new_p

        old_map = {k: v for k, v in oparams}
        new_map = {k: v for k, v in nparams}
        added = sorted(k for k in new_map if k not in old_map)
        removed = sorted(k for k in old_map if k not in new_map)
        compat = all(new_map[k] for k in added)

        shim = ""
        if compat:
            fwd = [f"{k}={k}" for k, _ in nparams if k in old_map]
            shim = f'@deprecated("use {nname} (since {ver_clean})") {oclean}: return {nname}({", ".join(fwd)})'

        return {
            "task_id": tid,
            "status": "valid",
            "old_name": oname,
            "new_name": nname,
            "added_params": added,
            "removed_params": removed,
            "compat_shim": compat,
            "shim": shim,
        }

    def fn_render_py_all(tid, d, u):
        def is_id(w):
            return bool(w) and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def split_top(s, sep):
            out = []
            buf = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for c in s:
                if q is not None:
                    buf.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                else:
                    if c in ("'", '"'):
                        q = c
                        buf.append(c)
                    elif c in "([{":
                        st.append(c)
                        buf.append(c)
                    elif c in ")]}":
                        if not st or st.pop() != mp[c]:
                            return None
                        buf.append(c)
                    elif c == sep and not st:
                        out.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(c)
            if q is not None or st:
                return None
            out.append("".join(buf).strip())
            return out

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        src = raw.strip()
        if src.endswith(";"):
            src = src[:-1].strip()
        if not src:
            return u.inv(tid, "bad_input")
        stmts = split_top(src, ";")
        if stmts is None or any(not s for s in stmts):
            return u.inv(tid, "bad_input")

        existing_all = []
        saw_all = False
        pub_syms = set()

        for st in stmts:
            if st.startswith("async def ") or st.startswith("def "):
                rest = st[10:].strip() if st.startswith("async def ") else st[4:].strip()
                lp = rest.find("(")
                col = rest.find(":")
                if lp <= 0 or col <= lp or not rest[col + 1 :].strip():
                    return u.inv(tid, "bad_input")
                nm = rest[:lp].strip()
                if not is_id(nm):
                    return u.inv(tid, "bad_input")
                if not nm.startswith("_"):
                    pub_syms.add(nm)
            elif st.startswith("class "):
                rest = st[6:].strip()
                col = rest.find(":")
                if col <= 0 or not rest[col + 1 :].strip():
                    return u.inv(tid, "bad_input")
                nm = rest[:col].split("(", 1)[0].strip()
                if not is_id(nm):
                    return u.inv(tid, "bad_input")
                if not nm.startswith("_"):
                    pub_syms.add(nm)
            elif st.startswith("import ") or st.startswith("from "):
                continue
            else:
                eq_parts = split_top(st, "=")
                if eq_parts is None or len(eq_parts) != 2 or not eq_parts[0] or not eq_parts[1]:
                    return u.inv(tid, "bad_input")
                target = eq_parts[0].split(":", 1)[0].strip()
                rhs = eq_parts[1].strip()
                if not is_id(target):
                    return u.inv(tid, "bad_input")
                if target == "__all__":
                    if saw_all:
                        return u.inv(tid, "bad_input")
                    saw_all = True
                    if not (rhs.startswith("[") and rhs.endswith("]")):
                        return u.inv(tid, "bad_input")
                    inner = rhs[1:-1].strip()
                    if inner:
                        elems = split_top(inner, ",")
                        if elems is None or any(not e for e in elems):
                            return u.inv(tid, "bad_input")
                        seen_e = set()
                        for e in elems:
                            if len(e) < 3 or e[0] not in ("'", '"') or e[-1] != e[0]:
                                return u.inv(tid, "bad_input")
                            sym = e[1:-1]
                            if not is_id(sym) or sym in seen_e:
                                return u.inv(tid, "bad_input")
                            seen_e.add(sym)
                            existing_all.append(sym)
                elif not target.startswith("_"):
                    pub_syms.add(target)

        if not pub_syms:
            return u.inv(tid, "bad_input")
        dunder_all = sorted(pub_syms)
        added = sorted(s for s in dunder_all if s not in existing_all)
        stale = sorted(s for s in existing_all if s not in dunder_all)
        in_sync = saw_all and (existing_all == dunder_all)
        patch = "__all__ = [" + ", ".join(f'"{s}"' for s in dunder_all) + "]"

        return {
            "task_id": tid,
            "status": "valid",
            "dunder_all": dunder_all,
            "added": added,
            "stale": stale,
            "in_sync": in_sync,
            "patch": patch,
        }

    RENDER_FNS = {
        "sw-py-context-manager-refactor": fn_render_py_ctx,
        "sw-py-dataclasses-slots-audit": fn_render_py_dc,
        "sw-py-dead-private-fn-scan": fn_render_py_dead,
        "sw-py-deprecation-wrapper-gen": fn_render_py_dep,
        "sw-py-dunder-all-sync": fn_render_py_all,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "py_imp": "sw-py-import-cycle-finder",
        "py_log": "sw-py-logging-fstring-to-lazy",
        "py_mut": "sw-py-mutable-default-fix",
        "py_pth": "sw-py-pathlib-ospath-migrate",
        "py_pep": "sw-py-pep585-pep604-upgrade",
    }

    def fn_render_py_imp(tid, d, u):
        def is_id(w):
            return bool(w) and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def is_mod(m):
            ps = m.split(".")
            return bool(ps) and all(is_id(p) for p in ps)

        def is_dag(nodes, edge_list):
            indeg = {v: 0 for v in nodes}
            adj = {v: [] for v in nodes}
            for a, b in edge_list:
                adj[a].append(b)
                indeg[b] += 1
            q = [v for v in nodes if indeg[v] == 0]
            seen = 0
            while q:
                cur = q.pop()
                seen += 1
                for nxt in adj[cur]:
                    indeg[nxt] -= 1
                    if indeg[nxt] == 0:
                        q.append(nxt)
            return seen == len(nodes)

        def gen_combos(items, k, start=0, acc=None):
            if acc is None:
                acc = []
            if len(acc) == k:
                yield tuple(acc)
                return
            for i in range(start, len(items) - (k - len(acc)) + 1):
                acc.append(items[i])
                yield from gen_combos(items, k, i + 1, acc)
                acc.pop()

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["pkg_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        entries = [e.strip() for e in raw.strip().split("|")]
        if len(entries) < 2 or any(not e for e in entries):
            return u.inv(tid, "bad_input")

        mod_imports = {}
        for ent in entries:
            if ":" not in ent:
                return u.inv(tid, "bad_input")
            mname, body = ent.split(":", 1)
            mname = mname.strip()
            body = body.strip()
            if not is_mod(mname) or mname in mod_imports or not body:
                return u.inv(tid, "bad_input")
            stmts = [s.strip() for s in body.split(";")]
            if any(not s for s in stmts):
                return u.inv(tid, "bad_input")
            targets = []
            for st in stmts:
                if st == "pass":
                    continue
                if st.startswith("import "):
                    for item in st[7:].split(","):
                        part = item.strip()
                        if " as " in part:
                            part, alias = part.split(" as ", 1)
                            if not is_id(alias.strip()):
                                return u.inv(tid, "bad_input")
                            part = part.strip()
                        if not is_mod(part):
                            return u.inv(tid, "bad_input")
                        targets.append(part)
                elif st.startswith("from "):
                    pos = st.find(" import ")
                    if pos <= 5:
                        return u.inv(tid, "bad_input")
                    mpart, npart = st[5:pos], st[pos + 8:]
                    mpart = mpart.strip()
                    if not is_mod(mpart):
                        return u.inv(tid, "bad_input")
                    names = [x.strip() for x in npart.split(",")]
                    if not names:
                        return u.inv(tid, "bad_input")
                    for nm in names:
                        if " as " in nm:
                            n0, a0 = nm.split(" as ", 1)
                            if not is_id(n0.strip()) or not is_id(a0.strip()):
                                return u.inv(tid, "bad_input")
                        elif not is_id(nm):
                            return u.inv(tid, "bad_input")
                    targets.append(mpart)
                else:
                    return u.inv(tid, "bad_input")
            mod_imports[mname] = targets

        mods = sorted(mod_imports.keys())
        mod_set = set(mods)
        edges = set()
        for src_m, tgts in mod_imports.items():
            for tg in tgts:
                if tg in mod_set:
                    edges.add((src_m, tg))
                elif tg.split(".")[0] in mod_set:
                    edges.add((src_m, tg.split(".")[0]))
        edge_list = sorted(edges)

        # Kosaraju SCC
        adj = {m: [] for m in mods}
        radj = {m: [] for m in mods}
        for a, b in edge_list:
            adj[a].append(b)
            radj[b].append(a)

        visited = set()
        order = []
        for m in mods:
            if m in visited:
                continue
            stk = [(m, 0)]
            visited.add(m)
            while stk:
                node, idx = stk[-1]
                if idx < len(adj[node]):
                    stk[-1] = (node, idx + 1)
                    nxt = adj[node][idx]
                    if nxt not in visited:
                        visited.add(nxt)
                        stk.append((nxt, 0))
                else:
                    stk.pop()
                    order.append(node)

        seen2 = set()
        sccs = []
        for m in reversed(order):
            if m in seen2:
                continue
            comp = []
            stk = [m]
            seen2.add(m)
            while stk:
                cur = stk.pop()
                comp.append(cur)
                for nxt in radj[cur]:
                    if nxt not in seen2:
                        seen2.add(nxt)
                        stk.append(nxt)
            sccs.append(comp)

        def kosaraju_cyclic_edges(vs, es_sub):
            g_f = {v: [] for v in vs}
            g_r = {v: [] for v in vs}
            e_set = set(es_sub)
            for a, b in es_sub:
                g_f[a].append(b)
                g_r[b].append(a)
            vis = set()
            ord_l = []
            for v in vs:
                if v in vis:
                    continue
                st_k = [(v, 0)]
                vis.add(v)
                while st_k:
                    nd, ix = st_k[-1]
                    if ix < len(g_f[nd]):
                        st_k[-1] = (nd, ix + 1)
                        nx = g_f[nd][ix]
                        if nx not in vis:
                            vis.add(nx)
                            st_k.append((nx, 0))
                    else:
                        st_k.pop()
                        ord_l.append(nd)
            s2 = set()
            nid = {}
            c_nodes_sub = set()
            cid = 0
            for v in reversed(ord_l):
                if v in s2:
                    continue
                comp_sub = []
                st_k = [v]
                s2.add(v)
                while st_k:
                    cr = st_k.pop()
                    comp_sub.append(cr)
                    for nx in g_r[cr]:
                        if nx not in s2:
                            s2.add(nx)
                            st_k.append(nx)
                for x in comp_sub:
                    nid[x] = cid
                if len(comp_sub) > 1 or (len(comp_sub) == 1 and (comp_sub[0], comp_sub[0]) in e_set):
                    c_nodes_sub.update(comp_sub)
                cid += 1
            return sorted((a, b) for a, b in es_sub if a in c_nodes_sub and b in c_nodes_sub and nid[a] == nid[b])

        node_scc = {}
        cyc_nodes = set()
        cyc_sccs = []
        for ci, comp in enumerate(sccs):
            for v in comp:
                node_scc[v] = ci
            if len(comp) > 1 or (len(comp) == 1 and (comp[0], comp[0]) in edges):
                cyc_nodes.update(comp)
                cyc_sccs.append(sorted(comp))

        cyc_node_list = sorted(cyc_nodes)

        cut = []
        for comp_nodes in cyc_sccs:
            cset = set(comp_nodes)
            comp_edges = sorted((a, b) for a, b in edge_list if a in cset and b in cset)
            # Mandatory self-loops must always be cut
            self_loops = [e for e in comp_edges if e[0] == e[1]]
            cut.extend(self_loops)
            rem_edges = [e for e in comp_edges if e[0] != e[1]]
            if not rem_edges or is_dag(comp_nodes, rem_edges):
                continue
            if len(rem_edges) <= 18:
                found = None
                for k in range(1, len(rem_edges) + 1):
                    for comb in gen_combos(rem_edges, k):
                        comb_set = set(comb)
                        rem = [e for e in rem_edges if e not in comb_set]
                        if is_dag(comp_nodes, rem):
                            found = list(comb)
                            break
                    if found is not None:
                        break
                cut.extend(found if found is not None else list(rem_edges))
            else:
                rem = list(rem_edges)
                while True:
                    cyc_rem = kosaraju_cyclic_edges(comp_nodes, rem)
                    if not cyc_rem:
                        break
                    out_d = {}
                    in_d = {}
                    for a, b in cyc_rem:
                        out_d[a] = out_d.get(a, 0) + 1
                        in_d[b] = in_d.get(b, 0) + 1
                    best = min(cyc_rem, key=lambda e: (-(in_d.get(e[0], 0) * out_d.get(e[1], 0)), e))
                    cut.append(best)
                    rem.remove(best)
        cut.sort()

        cut_strs = [f"{a}->{b}" for a, b in sorted(cut)]
        return {
            "task_id": tid,
            "status": "valid",
            "modules": len(mods),
            "internal_edges": len(edge_list),
            "cycle_nodes": cyc_node_list,
            "cut_edges": cut_strs,
            "acyclic": len(cut_strs) == 0,
        }

    def fn_render_py_log(tid, d, u):
        def is_id(w):
            return bool(w) and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def split_top(s, sep):
            out = []
            buf = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for c in s:
                if q is not None:
                    buf.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                else:
                    if c in ("'", '"'):
                        q = c
                        buf.append(c)
                    elif c in "([{":
                        st.append(c)
                        buf.append(c)
                    elif c in ")]}":
                        if not st or st.pop() != mp[c]:
                            return None
                        buf.append(c)
                    elif c == sep and not st:
                        out.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(c)
            if q is not None or st:
                return None
            out.append("".join(buf).strip())
            return out

        def parse_fstring(arg):
            if len(arg) < 3 or arg[0] not in ("f", "F") or arg[1] not in ("'", '"') or arg[-1] != arg[1]:
                return None
            q = arg[1]
            inner = arg[2:-1]
            fmt = []
            exprs = []
            i = 0
            n = len(inner)
            while i < n:
                c = inner[i]
                if c == "\\":
                    if i + 1 >= n:
                        return None
                    fmt.append(inner[i : i + 2])
                    i += 2
                elif c == q:
                    return None
                elif c == "{":
                    if i + 1 < n and inner[i + 1] == "{":
                        fmt.append("{")
                        i += 2
                    else:
                        j = i + 1
                        dep = 1
                        while j < n and dep > 0:
                            if inner[j] == "{":
                                dep += 1
                            elif inner[j] == "}":
                                dep -= 1
                            j += 1
                        if dep != 0:
                            return None
                        ex = inner[i + 1 : j - 1].strip()
                        if not ex or "{" in ex or "}" in ex:
                            return None
                        fmt.append("%s")
                        exprs.append(ex)
                        i = j
                elif c == "}":
                    if i + 1 < n and inner[i + 1] == "}":
                        fmt.append("}")
                        i += 2
                    else:
                        return None
                elif c == "%":
                    fmt.append("%%")
                    i += 1
                else:
                    fmt.append(c)
                    i += 1
            return q, "".join(fmt), exprs

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        src = raw.strip()
        if src.endswith(";"):
            src = src[:-1].strip()
        if not src:
            return u.inv(tid, "bad_input")
        stmts = split_top(src, ";")
        if stmts is None or any(not s for s in stmts):
            return u.inv(tid, "bad_input")

        lvls = {"debug", "info", "warning", "warn", "error", "critical", "exception"}
        log_calls = 0
        fstr_fixed = 0
        out = []

        for st in stmts:
            lp = st.find("(")
            if lp <= 0 or not st.endswith(")"):
                return u.inv(tid, "bad_input")
            head = st[:lp].strip()
            if "." not in head:
                return u.inv(tid, "bad_input")
            recv, meth = head.rsplit(".", 1)
            recv, meth = recv.strip(), meth.strip()
            if not (is_id(recv) and is_id(meth)) or meth not in lvls:
                return u.inv(tid, "bad_input")
            args = split_top(st[lp + 1 : -1].strip(), ",")
            if args is None or not args or any(not a for a in args):
                return u.inv(tid, "bad_input")
            log_calls += 1
            a0 = args[0]
            if len(a0) >= 2 and a0[0] in ("f", "F") and a0[1] in ("'", '"'):
                parsed = parse_fstring(a0)
                if parsed is None:
                    return u.inv(tid, "bad_input")
                q, fmt, exprs = parsed
                fstr_fixed += 1
                has_extra = any(a.replace(" ", "").startswith("extra=") for a in args[1:])
                rebuilt_args = [f"{q}{fmt}{q}"] + exprs + args[1:]
                if exprs and not has_extra:
                    seen_k = []
                    for ex in exprs:
                        if is_id(ex) and ex not in seen_k:
                            seen_k.append(ex)
                    if seen_k:
                        ex_str = "extra={" + ", ".join(f"'{k}': {k}" for k in seen_k) + "}"
                        rebuilt_args.append(ex_str)
                out.append(f"{recv}.{meth}(" + ", ".join(rebuilt_args) + ")")
            else:
                out.append(f"{recv}.{meth}(" + ", ".join(args) + ")")

        return {
            "task_id": tid,
            "status": "valid",
            "log_calls": log_calls,
            "fstr_fixed": fstr_fixed,
            "rewritten": "; ".join(out),
            "clean": fstr_fixed == 0,
        }

    def fn_render_py_mut(tid, d, u):
        def is_id(w):
            return bool(w) and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def split_top(s, sep):
            out = []
            buf = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for c in s:
                if q is not None:
                    buf.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                else:
                    if c in ("'", '"'):
                        q = c
                        buf.append(c)
                    elif c in "([{":
                        st.append(c)
                        buf.append(c)
                    elif c in ")]}":
                        if not st or st.pop() != mp[c]:
                            return None
                        buf.append(c)
                    elif c == sep and not st:
                        out.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(c)
            if q is not None or st:
                return None
            out.append("".join(buf).strip())
            return out

        def find_colon0(s):
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for idx, c in enumerate(s):
                if q is not None:
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                elif c in ("'", '"'):
                    q = c
                elif c in "([{":
                    st.append(c)
                elif c in ")]}":
                    if not st or st.pop() != mp[c]:
                        return -1
                elif c == ":" and not st:
                    return idx
            return -1

        def is_mut_default(val):
            v = val.strip()
            if (v.startswith("[") and v.endswith("]")) or (v.startswith("{") and v.endswith("}")):
                return True
            return v in ("list()", "dict()", "set()")

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        fns = split_top(raw.strip(), "|")
        if fns is None or not fns or any(not f for f in fns):
            return u.inv(tid, "bad_input")

        seen_fns = set()
        offenders = []
        rewritten = []

        for fstr in fns:
            prefix = "async def " if fstr.startswith("async def ") else ("def " if fstr.startswith("def ") else None)
            if prefix is None:
                return u.inv(tid, "bad_input")
            col = find_colon0(fstr)
            if col <= len(prefix):
                return u.inv(tid, "bad_input")
            hdr = fstr[len(prefix) : col].strip()
            body = fstr[col + 1 :].strip()
            if not body:
                return u.inv(tid, "bad_input")
            lp = hdr.find("(")
            if lp <= 0:
                return u.inv(tid, "bad_input")
            fname = hdr[:lp].strip()
            if not is_id(fname) or fname in seen_fns:
                return u.inv(tid, "bad_input")
            seen_fns.add(fname)
            dep = 0
            rp = -1
            for i in range(lp, len(hdr)):
                if hdr[i] == "(":
                    dep += 1
                elif hdr[i] == ")":
                    dep -= 1
                    if dep == 0:
                        rp = i
                        break
            if rp == -1:
                return u.inv(tid, "bad_input")
            pstr = hdr[lp + 1 : rp].strip()
            ret_tail = hdr[rp + 1 :].strip()
            new_params = []
            guards = []
            if pstr:
                plist = split_top(pstr, ",")
                if plist is None or any(not p for p in plist):
                    return u.inv(tid, "bad_input")
                for prm in plist:
                    eq_p = split_top(prm, "=")
                    if eq_p is None or len(eq_p) > 2:
                        return u.inv(tid, "bad_input")
                    if len(eq_p) == 2:
                        lhs, dval = eq_p[0].strip(), eq_p[1].strip()
                        pname = lhs.split(":", 1)[0].strip()
                        if not is_id(pname) or not dval:
                            return u.inv(tid, "bad_input")
                        if is_mut_default(dval):
                            offenders.append(f"{fname}.{pname}")
                            new_params.append(f"{lhs}=None")
                            guards.append(f"if {pname} is None: {pname} = {dval}")
                        else:
                            new_params.append(prm)
                    else:
                        pname = prm.split(":", 1)[0].strip()
                        if prm != "*" and not is_id(pname.lstrip("*")):
                            return u.inv(tid, "bad_input")
                        new_params.append(prm)
            ret_part = f" {ret_tail}" if ret_tail else ""
            new_body = "; ".join(guards + [body]) if guards else body
            rewritten.append(f"{prefix}{fname}({', '.join(new_params)}){ret_part}: {new_body}")

        offenders.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "fn_count": len(fns),
            "offenders": offenders,
            "rewritten": " | ".join(rewritten),
            "safe": len(offenders) == 0,
        }

    def fn_render_py_pth(tid, d, u):
        def split_top(s, sep):
            out = []
            buf = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for c in s:
                if q is not None:
                    buf.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                else:
                    if c in ("'", '"'):
                        q = c
                        buf.append(c)
                    elif c in "([{":
                        st.append(c)
                        buf.append(c)
                    elif c in ")]}":
                        if not st or st.pop() != mp[c]:
                            return None
                        buf.append(c)
                    elif c == sep and not st:
                        out.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(c)
            if q is not None or st:
                return None
            out.append("".join(buf).strip())
            return out

        def match_paren(s, lp):
            dep = 0
            q = None
            esc = False
            for i in range(lp, len(s)):
                c = s[i]
                if q is not None:
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                elif c in ("'", '"'):
                    q = c
                elif c == "(":
                    dep += 1
                elif c == ")":
                    dep -= 1
                    if dep == 0:
                        return i
            return -1

        def rewrite_stmt(stmt):
            # Scan outside string literals for os.path.*( and open(...).read() and count Path(
            out = []
            i = 0
            n = len(stmt)
            migrated = 0
            existing_p = 0
            q = None
            esc = False
            os_rules = {
                "os.path.join": ("join", None),
                "os.path.exists": ("1", "Path({a}).exists()"),
                "os.path.isfile": ("1", "Path({a}).is_file()"),
                "os.path.isdir": ("1", "Path({a}).is_dir()"),
                "os.path.basename": ("1", "Path({a}).name"),
                "os.path.dirname": ("1", "Path({a}).parent"),
                "os.path.splitext": ("1", "(Path({a}).stem, Path({a}).suffix)"),
            }
            while i < n:
                c = stmt[i]
                if q is not None:
                    out.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                    out.append(c)
                    i += 1
                    continue
                prev_ok = (i == 0) or not (stmt[i - 1].isalnum() or stmt[i - 1] in ("_", "."))
                if prev_ok and stmt[i : i + 5] == "Path(":
                    existing_p += 1
                    out.append("Path(")
                    i += 5
                    continue
                if prev_ok and stmt[i : i + 8] == "os.path.":
                    matched = None
                    for key in os_rules:
                        if stmt.startswith(key + "(", i):
                            matched = key
                            break
                    if matched is not None:
                        lp = i + len(matched)
                        rp = match_paren(stmt, lp)
                        if rp == -1:
                            return None
                        raw_args = stmt[lp + 1 : rp].strip()
                        args = split_top(raw_args, ",") if raw_args else []
                        if args is None or not args or any(not a for a in args):
                            return None
                        kind, tmpl = os_rules[matched]
                        if kind == "join":
                            if len(args) == 1:
                                out.append(f"Path({args[0]})")
                            else:
                                out.append(f"Path({args[0]}).joinpath({', '.join(args[1:])})")
                        else:
                            if len(args) != 1:
                                return None
                            out.append(tmpl.format(a=args[0]))
                        migrated += 1
                        i = rp + 1
                        continue
                if prev_ok and stmt.startswith("open(", i):
                    lp = i + 4
                    rp = match_paren(stmt, lp)
                    if rp == -1:
                        return None
                    if stmt.startswith(".read()", rp + 1):
                        raw_args = stmt[lp + 1 : rp].strip()
                        args = split_top(raw_args, ",") if raw_args else []
                        if args is None or not args or len(args) > 2 or any(not a for a in args):
                            return None
                        if len(args) == 1:
                            out.append(f"Path({args[0]}).read_text()")
                            migrated += 1
                            i = rp + 8
                            continue
                        mode = args[1]
                        if mode in ("'r'", '"r"'):
                            out.append(f"Path({args[0]}).read_text()")
                            migrated += 1
                            i = rp + 8
                            continue
                        if mode in ("'rb'", '"rb"'):
                            out.append(f"Path({args[0]}).read_bytes()")
                            migrated += 1
                            i = rp + 8
                            continue
                out.append(c)
                i += 1
            return "".join(out), migrated, existing_p

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        src = raw.strip()
        if src.endswith(";"):
            src = src[:-1].strip()
        if not src:
            return u.inv(tid, "bad_input")
        stmts = split_top(src, ";")
        if stmts is None or any(not s for s in stmts):
            return u.inv(tid, "bad_input")

        tot_mig = 0
        tot_ex = 0
        out_stmts = []
        for st in stmts:
            res = rewrite_stmt(st)
            if res is None:
                return u.inv(tid, "bad_input")
            rw, mc, ec = res
            tot_mig += mc
            tot_ex += ec
            out_stmts.append(rw)

        if tot_mig == 0 and tot_ex == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "migrated_calls": tot_mig,
            "existing_path": tot_ex,
            "rewritten": "; ".join(out_stmts),
            "all_pathlib": tot_mig == 0,
        }

    def fn_render_py_pep(tid, d, u):
        def split_top(s, sep):
            out = []
            buf = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            esc = False
            for c in s:
                if q is not None:
                    buf.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                else:
                    if c in ("'", '"'):
                        q = c
                        buf.append(c)
                    elif c in "([{":
                        st.append(c)
                        buf.append(c)
                    elif c in ")]}":
                        if not st or st.pop() != mp[c]:
                            return None
                        buf.append(c)
                    elif c == sep and not st:
                        out.append("".join(buf).strip())
                        buf = []
                    else:
                        buf.append(c)
            if q is not None or st:
                return None
            out.append("".join(buf).strip())
            return out

        def find_close_br(s, lb):
            dep = 0
            q = None
            esc = False
            for i in range(lb, len(s)):
                c = s[i]
                if q is not None:
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                elif c in ("'", '"'):
                    q = c
                elif c == "[":
                    dep += 1
                elif c == "]":
                    dep -= 1
                    if dep == 0:
                        return i
            return -1

        pep585_map = {
            "List": ("list", 1),
            "Set": ("set", 1),
            "FrozenSet": ("frozenset", 1),
            "Type": ("type", 1),
            "Dict": ("dict", 2),
            "Tuple": ("tuple", 0),
        }
        counts = [0, 0]

        def upgrade(text):
            out = []
            i = 0
            n = len(text)
            q = None
            esc = False
            while i < n:
                c = text[i]
                if q is not None:
                    out.append(c)
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                    out.append(c)
                    i += 1
                    continue
                if (c.isalpha() or c == "_") and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] in ("_", "."))):
                    j = i + 1
                    while j < n and (text[j].isalnum() or text[j] in ("_", ".")):
                        j += 1
                    tok = text[i:j]
                    short = tok[7:] if tok.startswith("typing.") else tok
                    if j < n and text[j] == "[" and (short in pep585_map or short in ("Optional", "Union")):
                        rb = find_close_br(text, j)
                        if rb == -1:
                            return None
                        inner = text[j + 1 : rb].strip()
                        if not inner:
                            return None
                        args = split_top(inner, ",")
                        if args is None or any(not a for a in args):
                            return None
                        upg_args = []
                        for a in args:
                            ua = upgrade(a)
                            if ua is None:
                                return None
                            upg_args.append(ua)
                        if short == "Optional":
                            if len(upg_args) != 1:
                                return None
                            counts[1] += 1
                            t0 = upg_args[0]
                            out.append(t0 if (t0 == "None" or t0.endswith("| None")) else f"{t0} | None")
                        elif short == "Union":
                            if len(upg_args) < 2:
                                return None
                            counts[1] += 1
                            out.append(" | ".join(upg_args))
                        else:
                            new_nm, arity = pep585_map[short]
                            if arity > 0 and len(upg_args) != arity:
                                return None
                            counts[0] += 1
                            out.append(f"{new_nm}[{', '.join(upg_args)}]")
                        i = rb + 1
                        continue
                    out.append(tok)
                    i = j
                    continue
                out.append(c)
                i += 1
            return "".join(out)

        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            not isinstance(raw, str)
            or not raw.isascii()
            or not (1 <= len(raw.strip()) <= 2000)
            or "\n" in raw
            or "\r" in raw
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        src = raw.strip()
        if src.endswith(";"):
            src = src[:-1].strip()
        if not src:
            return u.inv(tid, "bad_input")
        stmts = split_top(src, ";")
        if stmts is None or any(not s for s in stmts):
            return u.inv(tid, "bad_input")

        out_stmts = []
        for st in stmts:
            if ":" not in st and "->" not in st:
                return u.inv(tid, "bad_input")
            rw = upgrade(st)
            if rw is None:
                return u.inv(tid, "bad_input")
            out_stmts.append(rw)

        return {
            "task_id": tid,
            "status": "valid",
            "pep585_cnt": counts[0],
            "pep604_cnt": counts[1],
            "rewritten": "; ".join(out_stmts),
            "modern": (counts[0] + counts[1]) == 0,
        }

    RENDER_FNS = {
        "sw-py-import-cycle-finder": fn_render_py_imp,
        "sw-py-logging-fstring-to-lazy": fn_render_py_log,
        "sw-py-mutable-default-fix": fn_render_py_mut,
        "sw-py-pathlib-ospath-migrate": fn_render_py_pth,
        "sw-py-pep585-pep604-upgrade": fn_render_py_pep,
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
