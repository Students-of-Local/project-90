#!/usr/bin/env python3
"""Clean-room independent verifier for sw-jvm-slf4j-concat-fix."""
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

    def fn_check_slf4j_fix(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        code = d["code"]
        if type(code) is not str or not code.isascii() or "\n" in code or "\r" in code:
            return u.inv(tid, "bad_input")
        if not (1 <= len(code.strip()) <= 2000) or any(ord(c) < 32 or ord(c) == 127 for c in code):
            return u.inv(tid, "bad_input")

        def scan_delim(text, target):
            res = []
            start = 0
            i = 0
            n = len(text)
            par = 0
            quoted = False
            while i < n:
                c = text[i]
                if quoted:
                    if c == "\\":
                        i += 2
                        continue
                    if c == '"':
                        quoted = False
                    i += 1
                    continue
                if c == '"':
                    quoted = True
                elif c == "(":
                    par += 1
                elif c == ")":
                    par -= 1
                    if par < 0:
                        return None
                elif c == target and par == 0:
                    res.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if quoted or par != 0:
                return None
            res.append(text[start:].strip())
            return res

        def check_ident(name):
            if not name or not (name[0].isalpha() or name[0] == "_"):
                return False
            for c in name:
                if not (c.isalnum() or c == "_"):
                    return False
            return True

        def check_quoted(tok):
            if len(tok) < 2 or tok[0] != '"' or tok[-1] != '"':
                return False
            i = 1
            end = len(tok) - 1
            while i < end:
                if tok[i] == "\\":
                    if i + 1 >= end:
                        return False
                    i += 2
                elif tok[i] == '"':
                    return False
                else:
                    i += 1
            return True

        s = code.strip()
        if s.endswith(";"):
            s = s[:-1].strip()
        if not s:
            return u.inv(tid, "bad_input")
        calls = scan_delim(s, ";")
        if calls is None or not all(calls):
            return u.inv(tid, "bad_input")

        log_lvls = ("trace", "debug", "info", "warn", "error")
        n_logs = 0
        n_fixed = 0
        rebuilt = []
        for item in calls:
            idx = item.find("(")
            if idx <= 0 or not item.endswith(")"):
                return u.inv(tid, "bad_input")
            prefix = item[:idx].strip()
            if "." not in prefix:
                return u.inv(tid, "bad_input")
            obj, fn_name = prefix.rsplit(".", 1)
            obj = obj.strip()
            fn_name = fn_name.strip()
            if not check_ident(obj) or not check_ident(fn_name):
                return u.inv(tid, "bad_input")
            arg_list = scan_delim(item[idx + 1 : -1].strip(), ",")
            if arg_list is None or not arg_list or not all(arg_list):
                return u.inv(tid, "bad_input")
            if fn_name in log_lvls:
                n_logs += 1
                terms = scan_delim(arg_list[0], "+")
                if terms is None or not all(terms):
                    return u.inv(tid, "bad_input")
                lits = [t for t in terms if check_quoted(t)]
                vars_ = [t for t in terms if not check_quoted(t)]
                if len(terms) > 1 and lits and vars_:
                    msg = "".join(t[1:-1] if check_quoted(t) else "{}" for t in terms)
                    merged = [f'"{msg}"'] + vars_ + arg_list[1:]
                    rebuilt.append(f"{obj}.{fn_name}({', '.join(merged)})")
                    n_fixed += 1
                else:
                    rebuilt.append(f"{obj}.{fn_name}({', '.join(arg_list)})")
            else:
                rebuilt.append(f"{obj}.{fn_name}({', '.join(arg_list)})")

        return {
            "task_id": tid,
            "status": "valid",
            "log_calls": n_logs,
            "fixed_calls": n_fixed,
            "rewritten": "; ".join(rebuilt),
            "clean": n_fixed == 0,
        }

    def fn_check_kt_bang(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["kt_src"]
        cap = u.int_in(d["max_bang"], 0, 1000)
        if (
            type(s) is not str
            or not s.isascii()
            or "\n" in s
            or "\r" in s
            or not (1 <= len(s.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in s)
            or cap is None
        ):
            return u.inv(tid, "bad_input")

        # Independent single-pass lexer + bracket balance check
        toks = []
        opens = []
        match_open = {")": "(", "]": "[", "}": "{"}
        pos = 0
        ln = len(s)
        while pos < ln:
            ch = s[pos]
            if ch == " ":
                pos += 1
                continue
            if ch == '"':
                pos += 1
                ok_q = False
                while pos < ln:
                    if s[pos] == "\\":
                        pos += 2
                        continue
                    if s[pos] == '"':
                        ok_q = True
                        pos += 1
                        break
                    pos += 1
                if not ok_q:
                    return u.inv(tid, "bad_input")
                toks.append(("Q", ""))
                continue
            if ch.isalpha() or ch == "_":
                end = pos
                while end < ln and (s[end].isalnum() or s[end] == "_"):
                    end += 1
                toks.append(("W", s[pos:end]))
                pos = end
                continue
            if ch.isdigit():
                end = pos
                while end < ln and (s[end].isdigit() or s[end] == "_"):
                    end += 1
                toks.append(("N", s[pos:end]))
                pos = end
                continue
            if s[pos : pos + 2] == "!!":
                toks.append(("BB", "!!"))
                pos += 2
                continue
            if ch in "([{":
                opens.append(ch)
            elif ch in ")]}":
                if not opens or opens.pop() != match_open[ch]:
                    return u.inv(tid, "bad_input")
            toks.append(("S", ch))
            pos += 1
        if opens:
            return u.inv(tid, "bad_input")

        decl_words = ("fun", "val", "var", "class", "object", "interface")
        if not any(t[0] == "W" and t[1] in decl_words for t in toks):
            return u.inv(tid, "bad_input")

        java_cls = ("System", "Arrays", "Collections", "Optional", "Objects", "Integer", "Runtime", "Thread")
        bb_cnt = 0
        j_cnt = 0
        bb_names = []
        for k in range(len(toks)):
            tk, tv = toks[k]
            if tk == "BB":
                bb_cnt += 1
                j = k - 1
                if j < 0:
                    return u.inv(tid, "bad_input")
                if toks[j] == ("S", ")"):
                    lvl = 1
                    j -= 1
                    while j >= 0 and lvl > 0:
                        if toks[j] == ("S", ")"):
                            lvl += 1
                        elif toks[j] == ("S", "("):
                            lvl -= 1
                        j -= 1
                if j < 0 or toks[j][0] != "W":
                    return u.inv(tid, "bad_input")
                if toks[j][1] not in bb_names:
                    bb_names.append(toks[j][1])
            elif tk == "W" and tv in java_cls and k + 3 < len(toks):
                if toks[k + 1] == ("S", ".") and toks[k + 2][0] == "W" and toks[k + 3] == ("S", "("):
                    j_cnt += 1

        bb_names.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "bang_ops": bb_cnt,
            "plat_calls": j_cnt,
            "bang_targets": bb_names,
            "within_cap": not (bb_cnt > cap),
        }

    def fn_check_kt_dcls(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["kt_src"]
        if (
            type(src) is not str
            or not src.isascii()
            or "\n" in src
            or "\r" in src
            or not (1 <= len(src.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in src)
        ):
            return u.inv(tid, "bad_input")

        def valid_ident(w):
            return len(w) > 0 and (w[0].isalpha() or w[0] == "_") and all(ch.isalnum() or ch == "_" for ch in w)

        def cut(text, delim):
            segs = []
            i = 0
            start = 0
            n = len(text)
            dp = da = 0
            q = False
            while i < n:
                ch = text[i]
                if q:
                    if ch == "\\":
                        i += 2
                        continue
                    if ch == '"':
                        q = False
                    i += 1
                    continue
                if ch == '"':
                    q = True
                elif ch == "(":
                    dp += 1
                elif ch == ")":
                    dp -= 1
                    if dp < 0:
                        return None
                elif ch == "<":
                    da += 1
                elif ch == ">":
                    da -= 1
                    if da < 0:
                        return None
                elif ch == delim and dp == 0 and da == 0:
                    segs.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q or dp != 0 or da != 0:
                return None
            segs.append(text[start:].strip())
            return segs

        body = src.strip()
        if body.endswith(";"):
            body = body[:-1].strip()
        if not body:
            return u.inv(tid, "bad_input")
        items = cut(body, ";")
        if items is None or not all(items):
            return u.inv(tid, "bad_input")

        arrays = (
            "Array", "IntArray", "LongArray", "ByteArray", "ShortArray",
            "FloatArray", "DoubleArray", "BooleanArray", "CharArray",
        )
        vars_found = set()
        arrs_found = set()
        cls_names = set()
        for item in items:
            if not item.startswith("data class ") or not item.endswith(")"):
                return u.inv(tid, "bad_input")
            after = item[11:].strip()
            op = after.find("(")
            if op <= 0:
                return u.inv(tid, "bad_input")
            cls = after[:op].strip()
            if not valid_ident(cls) or cls in cls_names:
                return u.inv(tid, "bad_input")
            cls_names.add(cls)
            fields = cut(after[op + 1 : -1].strip(), ",")
            if fields is None or not fields or not all(fields):
                return u.inv(tid, "bad_input")
            fseen = set()
            for fspec in fields:
                if ":" not in fspec:
                    return u.inv(tid, "bad_input")
                left, right = fspec.split(":", 1)
                ws = left.strip().split()
                if len(ws) != 2 or ws[0] not in ("val", "var") or not valid_ident(ws[1]):
                    return u.inv(tid, "bad_input")
                if ws[1] in fseen:
                    return u.inv(tid, "bad_input")
                fseen.add(ws[1])
                tp = right.split("=", 1)[0].strip()
                if not tp:
                    return u.inv(tid, "bad_input")
                head_t = tp.split("<", 1)[0].rstrip("?").strip()
                if not valid_ident(head_t):
                    return u.inv(tid, "bad_input")
                key = cls + "." + ws[1]
                if ws[0] == "var":
                    vars_found.add(key)
                if head_t in arrays:
                    arrs_found.add(key)

        return {
            "task_id": tid,
            "status": "valid",
            "classes": len(cls_names),
            "var_fields": sorted(vars_found),
            "arr_fields": sorted(arrs_found),
            "pass_lint": not vars_found and not arrs_found,
        }

    def fn_check_mk_rule(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        mk = d["makefile"]
        if (
            type(mk) is not str
            or not mk.isascii()
            or "\n" in mk
            or "\r" in mk
            or not (1 <= len(mk.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in mk)
        ):
            return u.inv(tid, "bad_input")

        text = mk.strip()
        if text.endswith(";"):
            text = text[:-1].strip()
        if not text:
            return u.inv(tid, "bad_input")
        rules = [seg.strip() for seg in text.split(";")]
        if not all(rules):
            return u.inv(tid, "bad_input")

        phony_std = ("all", "clean", "test", "lint", "fmt", "check", "install", "build", "dist", "help")
        doe_seen = False
        phony_set = set()
        t_set = set()
        hazards = set()
        file_map = {}

        for rule in rules:
            pipe = rule.find("|")
            head = rule[:pipe] if pipe != -1 else rule
            cmd = rule[pipe + 1 :].strip() if pipe != -1 else ""
            colon = head.find(":")
            if colon == -1:
                return u.inv(tid, "bad_input")
            left_names = head[:colon].strip().split()
            right_deps = head[colon + 1 :].strip().split()
            if not left_names:
                return u.inv(tid, "bad_input")
            if len(left_names) == 1 and left_names[0][0] == ".":
                if left_names[0] == ".DELETE_ON_ERROR":
                    doe_seen = True
                elif left_names[0] == ".PHONY":
                    phony_set.update(right_deps)
                continue
            t_set.update(left_names)
            if cmd:
                if len(left_names) > 1:
                    hazards.update(left_names)
                for nm in left_names:
                    if "%" in nm and "$@" not in cmd:
                        hazards.add(nm)
                words = cmd.split()
                i = 0
                while i < len(words):
                    w = words[i]
                    dest = None
                    if w in (">", ">>", "-o") and i + 1 < len(words):
                        dest = words[i + 1]
                    elif len(w) > 1 and w[0] == ">" and w[:2] != ">>":
                        dest = w[1:]
                    if dest and dest != "/dev/null":
                        for nm in left_names:
                            rdest = dest.replace("$@", nm)
                            if rdest not in file_map:
                                file_map[rdest] = set()
                            file_map[rdest].add(nm)
                    i += 1

        if not t_set:
            return u.inv(tid, "bad_input")
        for owners in file_map.values():
            if len(owners) > 1:
                hazards.update(owners)

        miss_ph = sorted(t for t in t_set if t in phony_std and t not in phony_set)
        hz = sorted(hazards)
        return {
            "task_id": tid,
            "status": "valid",
            "targets": len(t_set),
            "has_delete_on_error": doe_seen,
            "unphony": miss_ph,
            "race_targets": hz,
            "safe": doe_seen and not miss_ph and not hz,
        }

    def fn_check_nix_flk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ls = d["lock_spec"]
        now_t = u.int_in(d["now_epoch"], 1500000000, 2200000000)
        lim = u.int_in(d["max_days"], 1, 3650)
        if (
            type(ls) is not str
            or not ls.isascii()
            or "\n" in ls
            or "\r" in ls
            or not (1 <= len(ls.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in ls)
            or now_t is None
            or lim is None
        ):
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in ls.strip().split(";") if p.strip()]
        if len(parts) < 2 or not parts[0].startswith("root="):
            return u.inv(tid, "bad_input")
        r_in = {}
        for item in [x.strip() for x in parts[0][5:].split(",") if x.strip()]:
            if ":" not in item:
                return u.inv(tid, "bad_input")
            k, v = item.split(":", 1)
            if not k or not v:
                return u.inv(tid, "bad_input")
            r_in[k] = v
        if not r_in:
            return u.inv(tid, "bad_input")
        hex_c = "0123456789abcdefABCDEF"
        ns = {}
        for p in parts[1:]:
            ws = p.split()
            if len(ws) < 4 or ws[0] != "node" or ws[1] == "root" or ws[1] in ns:
                return u.inv(tid, "bad_input")
            attrs = {}
            for w in ws[2:]:
                if "=" not in w:
                    return u.inv(tid, "bad_input")
                ak, av = w.split("=", 1)
                attrs[ak] = av
            rv = attrs.get("rev", "")
            ts_s = attrs.get("ts", "")
            if not (4 <= len(rv) <= 64 and all(c in hex_c for c in rv)) or not (ts_s.isascii() and ts_s.isdigit()):
                return u.inv(tid, "bad_input")
            ts = int(ts_s)
            if ts < 0 or ts > now_t:
                return u.inv(tid, "bad_input")
            sub = {}
            if "in" in attrs:
                for item in [x.strip() for x in attrs["in"].split(",") if x.strip()]:
                    if ":" not in item:
                        return u.inv(tid, "bad_input")
                    sk, sv = item.split(":", 1)
                    if not sk or not sv:
                        return u.inv(tid, "bad_input")
                    sub[sk] = sv
            ns[ws[1]] = (ts, sub)
        if any(v not in ns for v in r_in.values()):
            return u.inv(tid, "bad_input")
        stale_s, dup_s = set(), set()
        for nm, (ts, sub) in ns.items():
            if (now_t - ts) // 86400 > lim:
                stale_s.add(nm)
            for sk, sv in sub.items():
                if sv.startswith("@"):
                    continue
                if sv not in ns:
                    return u.inv(tid, "bad_input")
                if sk in r_in and sv != r_in[sk]:
                    dup_s.add(nm)
        return {
            "task_id": tid,
            "status": "valid",
            "input_nodes": len(ns),
            "stale_nodes": sorted(stale_s),
            "dup_follows": sorted(dup_s),
            "fresh": not stale_s and not dup_s,
        }

    CHECK_FNS = {
        "sw-jvm-slf4j-concat-fix": fn_check_slf4j_fix,
        "sw-kotlin-bangbang-audit": fn_check_kt_bang,
        "sw-kt-data-class-copy-audit": fn_check_kt_dcls,
        "sw-makefile-implicit-rule-audit": fn_check_mk_rule,
        "sw-nix-flake-input-freshness": fn_check_nix_flk,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "oss_lic": "sw-oss-lockfile-license-allowlist",
        "py_abc": "sw-py-abc-to-protocol-refactor",
        "py_aio": "sw-py-async-blocking-io-scan",
        "py_exc": "sw-py-bare-except-audit",
        "py_cyc": "sw-py-circular-typecheck-guard",
    }

    def fn_check_oss_lic(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l_raw = d["lock_spec"]
        a_raw = d["allow"]
        for v in (l_raw, a_raw):
            if (
                type(v) is not str
                or not v.isascii()
                or "\n" in v
                or "\r" in v
                or not (1 <= len(v.strip()) <= 2000)
                or any(ord(c) < 32 or ord(c) == 127 for c in v)
            ):
                return u.inv(tid, "bad_input")

        def good_tok(t):
            if not t:
                return False
            for c in t:
                if not (c.isalnum() or c in ".-_+"):
                    return False
            return True

        allowed = set()
        for item in a_raw.strip().split(","):
            it = item.strip()
            if not good_tok(it):
                return u.inv(tid, "bad_input")
            allowed.add(it)
        if not allowed:
            return u.inv(tid, "bad_input")

        body = l_raw.strip()
        if body.endswith(";"):
            body = body[:-1].strip()
        if not body:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in body.split(";")]
        if not all(rows):
            return u.inv(tid, "bad_input")

        copylefts = (
            "GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL-2.1", "LGPL-3.0",
            "MPL-2.0", "SSPL-1.0", "EUPL-1.2", "CC-BY-SA-4.0",
        )
        unknowns = ("UNKNOWN", "NONE", "UNLICENSED", "NOASSERTION", "PROPRIETARY")

        pvs = set()
        c_set = set()
        u_set = set()
        bad_set = set()
        for row in rows:
            eq = row.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            spec = row[:eq].strip()
            expr = row[eq + 1 :].strip()
            at = spec.rfind("@")
            if at <= 0 or not expr:
                return u.inv(tid, "bad_input")
            nm = spec[:at]
            vr = spec[at + 1 :]
            if not good_tok(nm) or not good_tok(vr):
                return u.inv(tid, "bad_input")
            if (nm, vr) in pvs:
                return u.inv(tid, "bad_input")
            pvs.add((nm, vr))

            is_or = " OR " in expr
            is_and = " AND " in expr
            if is_or and is_and:
                return u.inv(tid, "bad_input")
            if is_or:
                parts = [p.strip() for p in expr.split(" OR ")]
                if not all(good_tok(p) for p in parts):
                    return u.inv(tid, "bad_input")
                ok_flag = any(p in allowed for p in parts)
                cp_flag = all(p in copylefts for p in parts)
                uk_flag = all(p in unknowns for p in parts)
            else:
                parts = [p.strip() for p in expr.split(" AND ")] if is_and else [expr]
                if not all(good_tok(p) for p in parts):
                    return u.inv(tid, "bad_input")
                ok_flag = all(p in allowed for p in parts)
                cp_flag = any(p in copylefts for p in parts)
                uk_flag = any(p in unknowns for p in parts)

            if cp_flag:
                c_set.add(nm)
            if uk_flag:
                u_set.add(nm)
            if not ok_flag:
                bad_set.add(nm)

        return {
            "task_id": tid,
            "status": "valid",
            "pkg_count": len(pvs),
            "copyleft_pkgs": sorted(c_set),
            "unknown_pkgs": sorted(u_set),
            "disallowed_pkgs": sorted(bad_set),
            "blocked": bool(bad_set),
        }

    def fn_check_py_abc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["py_src"]
        if (
            type(src) is not str
            or not src.isascii()
            or "\n" in src
            or "\r" in src
            or not (1 <= len(src.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in src)
        ):
            return u.inv(tid, "bad_input")

        def ok_ident(w):
            return len(w) > 0 and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def cut_top(text, ch_sep):
            out = []
            i = start = 0
            n = len(text)
            st = []
            m_open = {")": "(", "]": "[", "}": "{"}
            q = None
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    st.append(c)
                elif c in ")]}":
                    if not st or st.pop() != m_open[c]:
                        return None
                elif c == ch_sep and not st:
                    out.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q is not None or st:
                return None
            out.append(text[start:].strip())
            return out

        def colon_at_zero(text):
            st = []
            m_open = {")": "(", "]": "[", "}": "{"}
            q = None
            i = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    st.append(c)
                elif c in ")]}":
                    if not st or st.pop() != m_open[c]:
                        return -1
                elif c == ":" and not st:
                    return i
                i += 1
            return -1

        chunks = cut_top(src.strip(), "|")
        if chunks is None or not all(chunks):
            return u.inv(tid, "bad_input")

        names_seen = set()
        abcs = 0
        ok_cls = []
        bad_cls = []
        emitted = []
        for ch in chunks:
            if not ch.startswith("class "):
                return u.inv(tid, "bad_input")
            col = colon_at_zero(ch)
            if col <= 6:
                return u.inv(tid, "bad_input")
            head = ch[6:col].strip()
            bdy = ch[col + 1 :].strip()
            if not bdy:
                return u.inv(tid, "bad_input")
            op = head.find("(")
            if op != -1:
                if not head.endswith(")"):
                    return u.inv(tid, "bad_input")
                cn = head[:op].strip()
                bs = cut_top(head[op + 1 : -1].strip(), ",")
                if bs is None or not all(bs):
                    return u.inv(tid, "bad_input")
            else:
                cn = head
                bs = []
            if not ok_ident(cn) or cn in names_seen:
                return u.inv(tid, "bad_input")
            names_seen.add(cn)
            items = cut_top(bdy, ";")
            if items is None or not all(items):
                return u.inv(tid, "bad_input")
            if not any(b in ("ABC", "abc.ABC") for b in bs):
                continue
            abcs += 1
            sigs = []
            has_state = False
            for it in items:
                if it.startswith("@abstractmethod "):
                    df = it[16:].strip()
                    if not df.startswith("def "):
                        return u.inv(tid, "bad_input")
                    c2 = colon_at_zero(df)
                    if c2 <= 4:
                        return u.inv(tid, "bad_input")
                    sg = df[:c2].strip()
                    mb = df[c2 + 1 :].strip()
                    lp2 = sg.find("(")
                    if lp2 <= 4 or not ok_ident(sg[4:lp2].strip()):
                        return u.inv(tid, "bad_input")
                    if mb in ("...", "pass"):
                        sigs.append(sg + ": ...")
                    else:
                        has_state = True
                elif it.startswith("def "):
                    c2 = colon_at_zero(it)
                    if c2 <= 4 or not it[c2 + 1 :].strip():
                        return u.inv(tid, "bad_input")
                    has_state = True
                else:
                    has_state = True

            if sigs and not has_state:
                ok_cls.append(cn)
                keep_b = ["Protocol"] + [b for b in bs if b not in ("ABC", "abc.ABC")]
                emitted.append(f"class {cn}({', '.join(keep_b)}): {'; '.join(sigs)}")
            else:
                bad_cls.append(cn)

        if abcs == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "abc_classes": abcs,
            "eligible": sorted(ok_cls),
            "skipped": sorted(bad_cls),
            "refactored": " | ".join(emitted),
        }

    def fn_check_py_aio(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["py_src"]
        if (
            type(src) is not str
            or not src.isascii()
            or "\n" in src
            or "\r" in src
            or not (1 <= len(src.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in src)
        ):
            return u.inv(tid, "bad_input")

        # Split functions at top-level '|' first, then scan each independently
        s = src.strip()
        segs = []
        start = 0
        st = []
        mp = {")": "(", "]": "[", "}": "{"}
        q = None
        i = 0
        n = len(s)
        while i < n:
            c = s[i]
            if q is not None:
                if c == "\\":
                    i += 2
                    continue
                if c == q:
                    q = None
                i += 1
                continue
            if c in ("'", '"'):
                q = c
            elif c in "([{":
                st.append(c)
            elif c in ")]}":
                if not st or st.pop() != mp[c]:
                    return u.inv(tid, "bad_input")
            elif c == "|" and not st:
                segs.append(s[start:i].strip())
                start = i + 1
            i += 1
        if q is not None or st:
            return u.inv(tid, "bad_input")
        segs.append(s[start:].strip())
        if not segs or not all(segs):
            return u.inv(tid, "bad_input")

        def lex(text):
            res = []
            p = 0
            ln = len(text)
            while p < ln:
                ch = text[p]
                if ch == " ":
                    p += 1
                    continue
                if ch in ("'", '"'):
                    qt = ch
                    p += 1
                    while p < ln:
                        if text[p] == "\\":
                            p += 2
                            continue
                        if text[p] == qt:
                            p += 1
                            break
                        p += 1
                    res.append(("S", ""))
                    continue
                if ch.isalpha() or ch == "_":
                    e = p
                    while e < ln and (text[e].isalnum() or text[e] == "_"):
                        e += 1
                    res.append(("W", text[p:e]))
                    p = e
                    continue
                if ch.isdigit():
                    e = p
                    while e < ln and text[e].isdigit():
                        e += 1
                    res.append(("N", text[p:e]))
                    p = e
                    continue
                res.append(("C", ch))
                p += 1
            return res

        bad2 = {
            "time.sleep", "requests.get", "requests.post", "requests.put",
            "requests.delete", "requests.request", "subprocess.run",
            "subprocess.call", "subprocess.check_output", "os.system",
            "socket.create_connection",
        }
        bad3 = {"urllib.request.urlopen"}

        a_cnt = 0
        hits = []
        fnames = set()
        for seg in segs:
            ts = lex(seg)
            if not ts:
                return u.inv(tid, "bad_input")
            async_f = ts[0] == ("W", "async")
            off = 1 if async_f else 0
            if off + 3 >= len(ts) or ts[off] != ("W", "def") or ts[off + 1][0] != "W" or ts[off + 2] != ("C", "("):
                return u.inv(tid, "bad_input")
            fn = ts[off + 1][1]
            if fn in fnames:
                return u.inv(tid, "bad_input")
            fnames.add(fn)
            lvl = 0
            col = -1
            for k in range(off + 2, len(ts)):
                if ts[k][0] == "C" and ts[k][1] in "([{":
                    lvl += 1
                elif ts[k][0] == "C" and ts[k][1] in ")]}":
                    lvl -= 1
                elif ts[k] == ("C", ":") and lvl == 0:
                    col = k
                    break
            if col == -1 or col + 1 >= len(ts):
                return u.inv(tid, "bad_input")
            if not async_f:
                continue
            a_cnt += 1
            b = ts[col + 1 :]
            k = 0
            nb = len(b)
            while k < nb:
                if (
                    k + 5 < nb
                    and b[k][0] == "W" and b[k + 1] == ("C", ".")
                    and b[k + 2][0] == "W" and b[k + 3] == ("C", ".")
                    and b[k + 4][0] == "W" and b[k + 5] == ("C", "(")
                ):
                    cname = f"{b[k][1]}.{b[k + 2][1]}.{b[k + 4][1]}"
                    if cname in bad3:
                        if k == 0 or b[k - 1] != ("W", "await"):
                            hits.append({"fn": fn, "call": cname})
                        k += 6
                        continue
                if (
                    k + 3 < nb
                    and b[k][0] == "W" and b[k + 1] == ("C", ".")
                    and b[k + 2][0] == "W" and b[k + 3] == ("C", "(")
                ):
                    cname = f"{b[k][1]}.{b[k + 2][1]}"
                    if cname in bad2:
                        if k == 0 or (b[k - 1] != ("W", "await") and b[k - 1] != ("C", ".")):
                            hits.append({"fn": fn, "call": cname})
                        k += 4
                        continue
                if k + 1 < nb and b[k] == ("W", "open") and b[k + 1] == ("C", "("):
                    if k == 0 or (b[k - 1] != ("C", ".") and b[k - 1] != ("W", "await")):
                        hits.append({"fn": fn, "call": "open"})
                    k += 2
                    continue
                k += 1

        if a_cnt == 0:
            return u.inv(tid, "bad_input")
        hits.sort(key=lambda r: (r["fn"], r["call"]))
        return {
            "task_id": tid,
            "status": "valid",
            "async_fns": a_cnt,
            "blocking_hits": len(hits),
            "offenders": hits,
            "clean": not hits,
        }

    def fn_check_py_exc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = d["py_src"]
        if (
            type(s) is not str
            or not s.isascii()
            or "\n" in s
            or "\r" in s
            or not (1 <= len(s.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in s)
        ):
            return u.inv(tid, "bad_input")

        # First split top-level '|' checking bracket/quote balance
        text = s.strip()
        parts = []
        opens = []
        match = {")": "(", "]": "[", "}": "{"}
        q = None
        start = i = 0
        n = len(text)
        while i < n:
            c = text[i]
            if q is not None:
                if c == "\\":
                    i += 2
                    continue
                if c == q:
                    q = None
                i += 1
                continue
            if c in ("'", '"'):
                q = c
            elif c in "([{":
                opens.append(c)
            elif c in ")]}":
                if not opens or opens.pop() != match[c]:
                    return u.inv(tid, "bad_input")
            elif c == "|" and not opens:
                parts.append(text[start:i].strip())
                start = i + 1
            i += 1
        if q is not None or opens:
            return u.inv(tid, "bad_input")
        parts.append(text[start:].strip())
        if not parts or not all(parts):
            return u.inv(tid, "bad_input")

        def scan_toks(blk_s):
            out = []
            p = 0
            ln = len(blk_s)
            while p < ln:
                ch = blk_s[p]
                if ch == " ":
                    p += 1
                    continue
                if ch in ("'", '"'):
                    qt = ch
                    p += 1
                    while p < ln:
                        if blk_s[p] == "\\":
                            p += 2
                            continue
                        if blk_s[p] == qt:
                            p += 1
                            break
                        p += 1
                    out.append(("S", ""))
                    continue
                if blk_s[p : p + 3] == "...":
                    out.append(("E", "..."))
                    p += 3
                    continue
                if ch.isalpha() or ch == "_":
                    e = p
                    while e < ln and (blk_s[e].isalnum() or blk_s[e] == "_"):
                        e += 1
                    out.append(("W", blk_s[p:e]))
                    p = e
                    continue
                if ch.isdigit():
                    e = p
                    while e < ln and blk_s[e].isdigit():
                        e += 1
                    out.append(("N", blk_s[p:e]))
                    p = e
                    continue
                out.append(("C", ch))
                p += 1
            return out

        b_tot = 0
        s_tot = 0
        res_find = []
        for idx, pstr in enumerate(parts):
            ts = scan_toks(pstr)
            if len(ts) < 4 or ts[0] != ("W", "try") or ts[1] != ("C", ":"):
                return u.inv(tid, "bad_input")
            marks = []
            lv = 0
            for pos in range(2, len(ts)):
                if ts[pos][0] == "C" and ts[pos][1] in "([{":
                    lv += 1
                elif ts[pos][0] == "C" and ts[pos][1] in ")]}":
                    lv -= 1
                elif lv == 0 and ts[pos][0] == "W" and ts[pos][1] in ("except", "else", "finally"):
                    marks.append((pos, ts[pos][1]))
            if not marks or marks[0][0] == 2:
                return u.inv(tid, "bad_input")
            if not any(m[1] == "except" for m in marks):
                return u.inv(tid, "bad_input")
            iss = set()
            for mi, (mpos, mkind) in enumerate(marks):
                end = marks[mi + 1][0] if mi + 1 < len(marks) else len(ts)
                sub = ts[mpos + 1 : end]
                lv2 = 0
                col = -1
                for j, tk in enumerate(sub):
                    if tk[0] == "C" and tk[1] in "([{":
                        lv2 += 1
                    elif tk[0] == "C" and tk[1] in ")]}":
                        lv2 -= 1
                    elif tk == ("C", ":") and lv2 == 0:
                        col = j
                        break
                if col == -1 or col + 1 >= len(sub):
                    return u.inv(tid, "bad_input")
                h = sub[:col]
                b = sub[col + 1 :]
                if mkind != "except":
                    if h:
                        return u.inv(tid, "bad_input")
                    continue
                if not h:
                    b_tot += 1
                    iss.add("bare")
                core = [x for x in b if x != ("C", ";")]
                if core and all(x in (("W", "pass"), ("E", "...")) for x in core):
                    s_tot += 1
                    iss.add("swallowed")
            if iss:
                res_find.append({"block": idx, "issues": sorted(iss)})

        return {
            "task_id": tid,
            "status": "valid",
            "try_blocks": len(parts),
            "bare_cnt": b_tot,
            "swallowed_cnt": s_tot,
            "findings": res_find,
            "needs_fix": bool(res_find),
        }

    def fn_check_py_cyc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            type(raw) is not str
            or not raw.isascii()
            or "\n" in raw
            or "\r" in raw
            or not (1 <= len(raw.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        def ok_id(x):
            return len(x) > 0 and (x[0].isalpha() or x[0] == "_") and all(c.isalnum() or c == "_" for c in x)

        def ok_mod(m):
            return all(ok_id(p) for p in m.split("."))

        def cut(text, sep):
            res = []
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = start = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    st.append(c)
                elif c in ")]}":
                    if not st or st.pop() != mp[c]:
                        return None
                elif c == sep and not st:
                    res.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q is not None or st:
                return None
            res.append(text[start:].strip())
            return res

        def words_of(text):
            ws = set()
            q = None
            i = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                    i += 1
                    continue
                if c.isalpha() or c == "_":
                    j = i
                    while j < n and (text[j].isalnum() or text[j] == "_"):
                        j += 1
                    ws.add(text[i:j])
                    i = j
                    continue
                i += 1
            return ws

        def top_colon(text):
            st = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    st.append(c)
                elif c in ")]}":
                    if not st or st.pop() != mp[c]:
                        return -1
                elif c == ":" and not st:
                    return i
                i += 1
            return -1

        def scan_fn(st_s, a_set, r_set):
            t = st_s[6:].strip() if st_s.startswith("async ") else st_s
            if not t.startswith("def "):
                return False
            col = top_colon(t)
            if col <= 4:
                return False
            hd = t[4:col].strip()
            bd = t[col + 1 :].strip()
            if not bd:
                return False
            lp = hd.find("(")
            if lp <= 0 or not ok_id(hd[:lp].strip()):
                return False
            dep = 0
            rp = -1
            for k in range(lp, len(hd)):
                if hd[k] == "(":
                    dep += 1
                elif hd[k] == ")":
                    dep -= 1
                    if dep == 0:
                        rp = k
                        break
            if rp == -1:
                return False
            ps = hd[lp + 1 : rp].strip()
            ret = hd[rp + 1 :].strip()
            if ret:
                if not ret.startswith("->"):
                    return False
                a_set.update(words_of(ret[2:]))
            if ps:
                plist = cut(ps, ",")
                if plist is None:
                    return False
                for p in plist:
                    if not p:
                        continue
                    eq = p.find("=")
                    left = p[:eq] if eq != -1 else p
                    if eq != -1:
                        r_set.update(words_of(p[eq + 1 :]))
                    if ":" in left:
                        a_set.update(words_of(left.split(":", 1)[1]))
            r_set.update(words_of(bd))
            return True

        lines = cut(raw.strip(), "|")
        if lines is None or len(lines) < 2 or not all(lines):
            return u.inv(tid, "bad_input")

        imported = {}
        n_imp = n_code = 0
        ann_set = set()
        rt_set = set()

        for ln in lines:
            if ln.startswith("from "):
                pos = ln.find(" import ")
                if pos <= 5:
                    return u.inv(tid, "bad_input")
                md = ln[5:pos].strip()
                if not ok_mod(md):
                    return u.inv(tid, "bad_input")
                syms = [x.strip() for x in ln[pos + 8 :].split(",")]
                if not syms or not all(ok_id(x) for x in syms):
                    return u.inv(tid, "bad_input")
                n_imp += 1
                if md == "__future__":
                    continue
                for sm in syms:
                    if md == "typing" and sm == "TYPE_CHECKING":
                        continue
                    imported[sm] = md
            elif ln.startswith("import "):
                ms = [x.strip() for x in ln[7:].split(",")]
                if not ms or not all(ok_mod(x) for x in ms):
                    return u.inv(tid, "bad_input")
                n_imp += 1
                for m in ms:
                    imported[m.split(".")[0]] = m
            elif ln.startswith("def ") or ln.startswith("async def "):
                n_code += 1
                if not scan_fn(ln, ann_set, rt_set):
                    return u.inv(tid, "bad_input")
            elif ln.startswith("class "):
                n_code += 1
                col = top_colon(ln)
                if col <= 6:
                    return u.inv(tid, "bad_input")
                hd = ln[6:col].strip()
                bd = ln[col + 1 :].strip()
                if not bd:
                    return u.inv(tid, "bad_input")
                if "(" in hd:
                    if not hd.endswith(")"):
                        return u.inv(tid, "bad_input")
                    rt_set.update(words_of(hd[hd.find("(") + 1 : -1]))
                mems = cut(bd, ";")
                if mems is None or not all(mems):
                    return u.inv(tid, "bad_input")
                for mem in mems:
                    if mem.startswith("def ") or mem.startswith("async def "):
                        if not scan_fn(mem, ann_set, rt_set):
                            return u.inv(tid, "bad_input")
                    else:
                        c2 = top_colon(mem)
                        if c2 > 0:
                            tail = mem[c2 + 1 :]
                            if "=" in tail:
                                a_p, v_p = tail.split("=", 1)
                                ann_set.update(words_of(a_p))
                                rt_set.update(words_of(v_p))
                            else:
                                ann_set.update(words_of(tail))
                        else:
                            rt_set.update(words_of(mem))
            else:
                n_code += 1
                c2 = top_colon(ln)
                if c2 > 0 and ok_id(ln[:c2].strip()):
                    tail = ln[c2 + 1 :]
                    if "=" in tail:
                        a_p, v_p = tail.split("=", 1)
                        ann_set.update(words_of(a_p))
                        rt_set.update(words_of(v_p))
                    else:
                        ann_set.update(words_of(tail))
                else:
                    rt_set.update(words_of(ln))

        if n_imp == 0 or n_code == 0 or not imported:
            return u.inv(tid, "bad_input")

        rt_list = sorted(k for k in imported if k in rt_set)
        to_list = sorted(k for k in imported if k in ann_set and k not in rt_set)
        hdr_out = ""
        if to_list:
            grouped = {}
            for k in to_list:
                grouped.setdefault(imported[k], []).append(k)
            parts_out = [f"from {m} import {', '.join(sorted(vs))}" for m, vs in sorted(grouped.items())]
            hdr_out = "from __future__ import annotations; from typing import TYPE_CHECKING; if TYPE_CHECKING: " + "; ".join(parts_out)

        return {
            "task_id": tid,
            "status": "valid",
            "type_only_syms": to_list,
            "runtime_syms": rt_list,
            "needs_guard": bool(to_list),
            "guarded_header": hdr_out,
        }

    CHECK_FNS = {
        "sw-oss-lockfile-license-allowlist": fn_check_oss_lic,
        "sw-py-abc-to-protocol-refactor": fn_check_py_abc,
        "sw-py-async-blocking-io-scan": fn_check_py_aio,
        "sw-py-bare-except-audit": fn_check_py_exc,
        "sw-py-circular-typecheck-guard": fn_check_py_cyc,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "py_ctx": "sw-py-context-manager-refactor",
        "py_dc": "sw-py-dataclasses-slots-audit",
        "py_dead": "sw-py-dead-private-fn-scan",
        "py_dep": "sw-py-deprecation-wrapper-gen",
        "py_all": "sw-py-dunder-all-sync",
    }

    def fn_check_py_ctx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["py_src"]
        if (
            type(src) is not str
            or not src.isascii()
            or "\n" in src
            or "\r" in src
            or not (1 <= len(src.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in src)
        ):
            return u.inv(tid, "bad_input")

        def ok_ident(s):
            return len(s) > 0 and (s[0].isalpha() or s[0] == "_") and all(c.isalnum() or c == "_" for c in s)

        def cut(text, sep):
            segs = []
            opens = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = start = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    opens.append(c)
                elif c in ")]}":
                    if not opens or opens.pop() != mp[c]:
                        return None
                elif c == sep and not opens:
                    segs.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q is not None or opens:
                return None
            segs.append(text[start:].strip())
            return segs

        def split_try_finally(tf):
            if not tf.startswith("try:"):
                return None
            opens = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = 4
            n = len(tf)
            while i < n:
                c = tf[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                    i += 1
                    continue
                if c in "([{":
                    opens.append(c)
                    i += 1
                    continue
                if c in ")]}":
                    if not opens or opens.pop() != mp[c]:
                        return None
                    i += 1
                    continue
                if not opens and tf[i : i + 7] == "finally":
                    prev_ok = not (tf[i - 1].isalnum() or tf[i - 1] == "_")
                    nxt_ok = (i + 7 == n) or not (tf[i + 7].isalnum() or tf[i + 7] == "_")
                    if prev_ok and nxt_ok:
                        tb = tf[4:i].strip()
                        rest = tf[i + 7 :].strip()
                        if tb and rest.startswith(":") and rest[1:].strip():
                            return tb, rest[1:].strip()
                        return None
                i += 1
            return None

        items = cut(src.strip(), "|")
        if items is None or not all(items):
            return u.inv(tid, "bad_input")

        converted = 0
        kept_with = 0
        rebuilt = []
        for it in items:
            if it.startswith("with "):
                c = it.find(":")
                if c <= 5 or not it[c + 1 :].strip():
                    return u.inv(tid, "bad_input")
                kept_with += 1
                rebuilt.append(it)
                continue
            pair = cut(it, ";")
            if pair is None or len(pair) != 2 or not pair[0] or not pair[1]:
                return u.inv(tid, "bad_input")
            init_s, tf_s = pair
            tf_res = split_try_finally(tf_s)
            if tf_res is None:
                return u.inv(tid, "bad_input")
            t_body, f_clean = tf_res
            if init_s.endswith(".acquire()"):
                lk = init_s[:-10].strip()
                if not lk or not all(ok_ident(p) for p in lk.split(".")):
                    return u.inv(tid, "bad_input")
                if f_clean != lk + ".release()":
                    return u.inv(tid, "bad_input")
                rebuilt.append(f"with {lk}: {t_body}")
                converted += 1
            elif "=" in init_s:
                v, expr = init_s.split("=", 1)
                v = v.strip()
                expr = expr.strip()
                if not ok_ident(v) or not expr.startswith("open(") or not expr.endswith(")") or not expr[5:-1].strip():
                    return u.inv(tid, "bad_input")
                if f_clean != v + ".close()":
                    return u.inv(tid, "bad_input")
                rebuilt.append(f"with {expr} as {v}: {t_body}")
                converted += 1
            else:
                return u.inv(tid, "bad_input")

        return {
            "task_id": tid,
            "status": "valid",
            "refactored_cnt": converted,
            "existing_with": kept_with,
            "rewritten": " | ".join(rebuilt),
            "all_managed": converted == 0,
        }

    def fn_check_py_dc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["py_src"]
        if (
            type(src) is not str
            or not src.isascii()
            or "\n" in src
            or "\r" in src
            or not (1 <= len(src.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in src)
        ):
            return u.inv(tid, "bad_input")

        def ok_id(w):
            return len(w) > 0 and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def cut(text, sep):
            segs = []
            opens = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = start = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    opens.append(c)
                elif c in ")]}":
                    if not opens or opens.pop() != mp[c]:
                        return None
                elif c == sep and not opens:
                    segs.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q is not None or opens:
                return None
            segs.append(text[start:].strip())
            return segs

        def scan(text):
            res = []
            p = 0
            ln = len(text)
            while p < ln:
                ch = text[p]
                if ch == " ":
                    p += 1
                    continue
                if ch in ("'", '"'):
                    qt = ch
                    p += 1
                    while p < ln:
                        if text[p] == "\\":
                            p += 2
                            continue
                        if text[p] == qt:
                            p += 1
                            break
                        p += 1
                    res.append(("S", ""))
                    continue
                if ch.isalpha() or ch == "_":
                    e = p
                    while e < ln and (text[e].isalnum() or text[e] == "_"):
                        e += 1
                    res.append(("W", text[p:e]))
                    p = e
                    continue
                if text[p : p + 2] in ("==", "!=", "<=", ">=", "+=", "-=", "*=", "/="):
                    res.append(("O", text[p : p + 2]))
                    p += 2
                    continue
                res.append(("O", ch))
                p += 1
            return res

        segs = cut(src.strip(), "|")
        if segs is None or not all(segs):
            return u.inv(tid, "bad_input")

        allowed_opts = ("slots", "frozen", "order", "eq", "kw_only", "repr", "init")
        need_slots = set()
        can_freeze = set()
        have_slots = 0
        seen = set()

        for seg in segs:
            if not seg.startswith("@dataclass"):
                return u.inv(tid, "bad_input")
            tail = seg[10:].strip()
            sl = fr = False
            if tail.startswith("("):
                lv = 0
                endp = -1
                for k, ch in enumerate(tail):
                    if ch == "(":
                        lv += 1
                    elif ch == ")":
                        lv -= 1
                        if lv == 0:
                            endp = k
                            break
                if endp == -1:
                    return u.inv(tid, "bad_input")
                inside = tail[1:endp].strip()
                if inside:
                    opts = cut(inside, ",")
                    if opts is None:
                        return u.inv(tid, "bad_input")
                    for opt in opts:
                        if "=" not in opt:
                            return u.inv(tid, "bad_input")
                        k1, v1 = opt.split("=", 1)
                        k1, v1 = k1.strip(), v1.strip()
                        if k1 not in allowed_opts or v1 not in ("True", "False"):
                            return u.inv(tid, "bad_input")
                        if k1 == "slots":
                            sl = v1 == "True"
                        elif k1 == "frozen":
                            fr = v1 == "True"
                tail = tail[endp + 1 :].strip()

            if not tail.startswith("class "):
                return u.inv(tid, "bad_input")
            col = tail.find(":")
            if col <= 6:
                return u.inv(tid, "bad_input")
            nm = tail[6:col].strip().split("(", 1)[0].strip()
            bd = tail[col + 1 :].strip()
            if not ok_id(nm) or nm in seen or not bd:
                return u.inv(tid, "bad_input")
            seen.add(nm)

            ts = scan(bd)
            uses_dict = any(t[0] == "W" and t[1] in ("__dict__", "__slots__") for t in ts)
            mut = False
            for idx in range(len(ts) - 3):
                if ts[idx] == ("W", "self") and ts[idx + 1] == ("O", ".") and ts[idx + 2][0] == "W" and ts[idx + 3][0] == "O" and ts[idx + 3][1] in ("=", "+=", "-=", "*=", "/="):
                    mut = True
                    break
                if ts[idx] == ("W", "del") and ts[idx + 1] == ("W", "self") and ts[idx + 2] == ("O", "."):
                    mut = True
                    break
            if sl:
                have_slots += 1
            elif not uses_dict:
                need_slots.add(nm)
            if not fr and not mut:
                can_freeze.add(nm)

        return {
            "task_id": tid,
            "status": "valid",
            "dc_count": len(seen),
            "add_slots": sorted(need_slots),
            "freeze_elig": sorted(can_freeze),
            "already_slotted": have_slots,
        }

    def fn_check_py_dead(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            type(raw) is not str
            or not raw.isascii()
            or "\n" in raw
            or "\r" in raw
            or not (1 <= len(raw.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        # Split at top-level '|' checking balance first
        s = raw.strip()
        parts = []
        opens = []
        mp = {")": "(", "]": "[", "}": "{"}
        q = None
        start = i = 0
        n = len(s)
        while i < n:
            c = s[i]
            if q is not None:
                if c == "\\":
                    i += 2
                    continue
                if c == q:
                    q = None
                i += 1
                continue
            if c in ("'", '"'):
                q = c
            elif c in "([{":
                opens.append(c)
            elif c in ")]}":
                if not opens or opens.pop() != mp[c]:
                    return u.inv(tid, "bad_input")
            elif c == "|" and not opens:
                parts.append(s[start:i].strip())
                start = i + 1
            i += 1
        if q is not None or opens:
            return u.inv(tid, "bad_input")
        parts.append(s[start:].strip())
        if not parts or not all(parts):
            return u.inv(tid, "bad_input")

        def lex_one(text):
            out = []
            p = 0
            ln = len(text)
            while p < ln:
                ch = text[p]
                if ch == " ":
                    p += 1
                    continue
                if ch in ("'", '"'):
                    qt = ch
                    p += 1
                    while p < ln:
                        if text[p] == "\\":
                            p += 2
                            continue
                        if text[p] == qt:
                            p += 1
                            break
                        p += 1
                    out.append(("S", ""))
                    continue
                if ch.isalpha() or ch == "_":
                    e = p
                    while e < ln and (text[e].isalnum() or text[e] == "_"):
                        e += 1
                    out.append(("W", text[p:e]))
                    p = e
                    continue
                if ch.isdigit():
                    e = p
                    while e < ln and text[e].isdigit():
                        e += 1
                    out.append(("N", text[p:e]))
                    p = e
                    continue
                out.append(("C", ch))
                p += 1
            return out

        bodies = {}
        for pstr in parts:
            ts = lex_one(pstr)
            if not ts:
                return u.inv(tid, "bad_input")
            off = 1 if ts[0] == ("W", "async") else 0
            if off + 3 >= len(ts) or ts[off] != ("W", "def") or ts[off + 1][0] != "W" or ts[off + 2] != ("C", "("):
                return u.inv(tid, "bad_input")
            nm = ts[off + 1][1]
            if nm in bodies:
                return u.inv(tid, "bad_input")
            lv = 0
            col = -1
            for k in range(off + 2, len(ts)):
                if ts[k][0] == "C" and ts[k][1] in "([{":
                    lv += 1
                elif ts[k][0] == "C" and ts[k][1] in ")]}":
                    lv -= 1
                elif ts[k] == ("C", ":") and lv == 0:
                    col = k
                    break
            if col == -1 or col + 1 >= len(ts):
                return u.inv(tid, "bad_input")
            bodies[nm] = ts[col + 1 :]

        priv_set = {f for f in bodies if f[0] == "_" and not (len(f) >= 4 and f.startswith("__") and f.endswith("__"))}
        pub_set = set(bodies) - priv_set
        edges = {f: set() for f in bodies}
        for src_fn, btoks in bodies.items():
            for k, tk in enumerate(btoks):
                if tk[0] == "W" and tk[1] in bodies and tk[1] != src_fn:
                    if k == 0 or btoks[k - 1] != ("C", "."):
                        edges[src_fn].add(tk[1])

        if pub_set:
            seen = set(pub_set)
            stk = list(pub_set)
            while stk:
                cur = stk.pop()
                for nxt in edges[cur]:
                    if nxt not in seen:
                        seen.add(nxt)
                        stk.append(nxt)
            alive = sorted(priv_set & seen)
            unused = sorted(priv_set - seen)
        else:
            called = set()
            for outs in edges.values():
                called.update(outs)
            alive = sorted(priv_set & called)
            unused = sorted(priv_set - called)

        return {
            "task_id": tid,
            "status": "valid",
            "priv_fns": len(priv_set),
            "live_priv": alive,
            "dead_priv": unused,
            "clean": not unused,
        }

    def fn_check_py_dep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o_s = d["old_sig"]
        n_s = d["new_sig"]
        v_s = d["since_ver"]
        for x in (o_s, n_s, v_s):
            if (
                type(x) is not str
                or not x.isascii()
                or "\n" in x
                or "\r" in x
                or not (1 <= len(x.strip()) <= 2000)
                or any(ord(c) < 32 or ord(c) == 127 for c in x)
            ):
                return u.inv(tid, "bad_input")

        vp = v_s.strip().split(".")
        if len(vp) not in (2, 3) or not all(u.digits(p) and int(p) <= 999 for p in vp):
            return u.inv(tid, "bad_input")

        def ok_id(w):
            return len(w) > 0 and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def cut(text, sep):
            segs = []
            opens = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = start = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    opens.append(c)
                elif c in ")]}":
                    if not opens or opens.pop() != mp[c]:
                        return None
                elif c == sep and not opens:
                    segs.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q is not None or opens:
                return None
            segs.append(text[start:].strip())
            return segs

        def decode_sig(raw_s):
            t = raw_s.strip()
            if not t.startswith("def "):
                return None
            body = t[4:].strip()
            op = body.find("(")
            if op <= 0:
                return None
            fn = body[:op].strip()
            if not ok_id(fn):
                return None
            lv = 0
            cl = -1
            q = None
            i = op
            while i < len(body):
                c = body[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c == "(":
                    lv += 1
                elif c == ")":
                    lv -= 1
                    if lv == 0:
                        cl = i
                        break
                i += 1
            if cl == -1:
                return None
            after = body[cl + 1 :].strip()
            if after and (not after.startswith("->") or not after[2:].strip()):
                return None
            inner = body[op + 1 : cl].strip()
            plist = []
            used = set()
            had_def = False
            kwo = False
            if inner:
                items = cut(inner, ",")
                if items is None or not all(items):
                    return None
                for it in items:
                    if it == "*":
                        if kwo:
                            return None
                        kwo = True
                        continue
                    eq = cut(it, "=")
                    if eq is None or len(eq) > 2:
                        return None
                    has_d = len(eq) == 2
                    if has_d and not eq[1]:
                        return None
                    if not has_d and had_def and not kwo:
                        return None
                    if has_d:
                        had_def = True
                    nm = eq[0].split(":", 1)[0].strip()
                    if not ok_id(nm) or nm in used:
                        return None
                    used.add(nm)
                    plist.append((nm, has_d))
            return fn, plist, t

        r1 = decode_sig(o_s)
        r2 = decode_sig(n_s)
        if r1 is None or r2 is None:
            return u.inv(tid, "bad_input")
        fn1, ps1, clean1 = r1
        fn2, ps2, _ = r2
        d1 = dict(ps1)
        d2 = dict(ps2)
        inc = sorted(set(d2) - set(d1))
        dec = sorted(set(d1) - set(d2))
        ok = all(d2[k] for k in inc)
        out_shim = ""
        if ok:
            args_s = ", ".join(f"{k}={k}" for k, _ in ps2 if k in d1)
            out_shim = f'@deprecated("use {fn2} (since {v_s.strip()})") {clean1}: return {fn2}({args_s})'

        return {
            "task_id": tid,
            "status": "valid",
            "old_name": fn1,
            "new_name": fn2,
            "added_params": inc,
            "removed_params": dec,
            "compat_shim": ok,
            "shim": out_shim,
        }

    def fn_check_py_all(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            type(raw) is not str
            or not raw.isascii()
            or "\n" in raw
            or "\r" in raw
            or not (1 <= len(raw.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        def ok_id(w):
            return len(w) > 0 and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def cut(text, sep):
            segs = []
            opens = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = start = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    opens.append(c)
                elif c in ")]}":
                    if not opens or opens.pop() != mp[c]:
                        return None
                elif c == sep and not opens:
                    segs.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q is not None or opens:
                return None
            segs.append(text[start:].strip())
            return segs

        body = raw.strip()
        if body.endswith(";"):
            body = body[:-1].strip()
        if not body:
            return u.inv(tid, "bad_input")
        lines = cut(body, ";")
        if lines is None or not all(lines):
            return u.inv(tid, "bad_input")

        cur_all = []
        has_all = False
        pubs = set()
        for ln in lines:
            if ln.startswith("def ") or ln.startswith("async def "):
                t = ln[10:].strip() if ln.startswith("async def ") else ln[4:].strip()
                op = t.find("(")
                cl = t.find(":")
                if op <= 0 or cl <= op or not t[cl + 1 :].strip():
                    return u.inv(tid, "bad_input")
                fn = t[:op].strip()
                if not ok_id(fn):
                    return u.inv(tid, "bad_input")
                if fn[0] != "_":
                    pubs.add(fn)
            elif ln.startswith("class "):
                t = ln[6:].strip()
                cl = t.find(":")
                if cl <= 0 or not t[cl + 1 :].strip():
                    return u.inv(tid, "bad_input")
                cn = t[:cl].split("(", 1)[0].strip()
                if not ok_id(cn):
                    return u.inv(tid, "bad_input")
                if cn[0] != "_":
                    pubs.add(cn)
            elif ln.startswith("import ") or ln.startswith("from "):
                continue
            else:
                eqs = cut(ln, "=")
                if eqs is None or len(eqs) != 2 or not eqs[0] or not eqs[1]:
                    return u.inv(tid, "bad_input")
                lhs = eqs[0].split(":", 1)[0].strip()
                rhs = eqs[1].strip()
                if not ok_id(lhs):
                    return u.inv(tid, "bad_input")
                if lhs == "__all__":
                    if has_all or not (rhs.startswith("[") and rhs.endswith("]")):
                        return u.inv(tid, "bad_input")
                    has_all = True
                    inn = rhs[1:-1].strip()
                    if inn:
                        xs = cut(inn, ",")
                        if xs is None or not all(xs):
                            return u.inv(tid, "bad_input")
                        dup = set()
                        for x in xs:
                            if len(x) < 3 or x[0] not in ("'", '"') or x[-1] != x[0]:
                                return u.inv(tid, "bad_input")
                            val = x[1:-1]
                            if not ok_id(val) or val in dup:
                                return u.inv(tid, "bad_input")
                            dup.add(val)
                            cur_all.append(val)
                elif lhs[0] != "_":
                    pubs.add(lhs)

        if not pubs:
            return u.inv(tid, "bad_input")
        want = sorted(pubs)
        add_l = sorted(set(want) - set(cur_all))
        rem_l = sorted(set(cur_all) - set(want))
        synced = has_all and (cur_all == want)
        patch_s = "__all__ = [" + ", ".join('"' + s + '"' for s in want) + "]"

        return {
            "task_id": tid,
            "status": "valid",
            "dunder_all": want,
            "added": add_l,
            "stale": rem_l,
            "in_sync": synced,
            "patch": patch_s,
        }

    CHECK_FNS = {
        "sw-py-context-manager-refactor": fn_check_py_ctx,
        "sw-py-dataclasses-slots-audit": fn_check_py_dc,
        "sw-py-dead-private-fn-scan": fn_check_py_dead,
        "sw-py-deprecation-wrapper-gen": fn_check_py_dep,
        "sw-py-dunder-all-sync": fn_check_py_all,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "py_imp": "sw-py-import-cycle-finder",
        "py_log": "sw-py-logging-fstring-to-lazy",
        "py_mut": "sw-py-mutable-default-fix",
        "py_pth": "sw-py-pathlib-ospath-migrate",
        "py_pep": "sw-py-pep585-pep604-upgrade",
    }

    def fn_check_py_imp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["pkg_src"]
        if (
            type(raw) is not str
            or not raw.isascii()
            or "\n" in raw
            or "\r" in raw
            or not (1 <= len(raw.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        def ok_id(w):
            return len(w) > 0 and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def ok_mod(m):
            return all(ok_id(p) for p in m.split("."))

        chunks = [x.strip() for x in raw.strip().split("|")]
        if len(chunks) < 2 or not all(chunks):
            return u.inv(tid, "bad_input")

        graph_raw = {}
        for ch in chunks:
            col = ch.find(":")
            if col <= 0:
                return u.inv(tid, "bad_input")
            md = ch[:col].strip()
            bd = ch[col + 1 :].strip()
            if not ok_mod(md) or md in graph_raw or not bd:
                return u.inv(tid, "bad_input")
            lines = [ln.strip() for ln in bd.split(";")]
            if not all(lines):
                return u.inv(tid, "bad_input")
            imps = []
            for ln in lines:
                if ln == "pass":
                    continue
                if ln.startswith("import "):
                    for piece in ln[7:].split(","):
                        p = piece.strip()
                        if " as " in p:
                            p, al = p.split(" as ", 1)
                            if not ok_id(al.strip()):
                                return u.inv(tid, "bad_input")
                            p = p.strip()
                        if not ok_mod(p):
                            return u.inv(tid, "bad_input")
                        imps.append(p)
                elif ln.startswith("from "):
                    pos = ln.find(" import ")
                    if pos <= 5:
                        return u.inv(tid, "bad_input")
                    base = ln[5:pos].strip()
                    if not ok_mod(base):
                        return u.inv(tid, "bad_input")
                    nms = [x.strip() for x in ln[pos + 8 :].split(",")]
                    if not nms:
                        return u.inv(tid, "bad_input")
                    for nm in nms:
                        if " as " in nm:
                            a, b = nm.split(" as ", 1)
                            if not ok_id(a.strip()) or not ok_id(b.strip()):
                                return u.inv(tid, "bad_input")
                        elif not ok_id(nm):
                            return u.inv(tid, "bad_input")
                    imps.append(base)
                else:
                    return u.inv(tid, "bad_input")
            graph_raw[md] = imps

        nodes = sorted(graph_raw)
        nset = set(nodes)
        es = set()
        for u_n, dsts in graph_raw.items():
            for dst in dsts:
                if dst in nset:
                    es.add((u_n, dst))
                else:
                    top = dst.split(".")[0]
                    if top in nset:
                        es.add((u_n, top))
        elist = sorted(es)

        # Independent reachability-based SCC check (all-pairs reachability via DFS)
        adj = {v: [] for v in nodes}
        for a, b in elist:
            adj[a].append(b)
        reach = {}
        for v in nodes:
            seen = set()
            stk = list(adj[v])
            while stk:
                x = stk.pop()
                if x not in seen:
                    seen.add(x)
                    stk.extend(adj[x])
            reach[v] = seen

        c_nodes = sorted(v for v in nodes if v in reach[v])
        c_edges = sorted((a, b) for a, b in elist if a in reach[b] and b in reach[a])

        def has_cycle(vs, edge_sub):
            # 3-color iterative DFS cycle detector
            g = {v: [] for v in vs}
            for a, b in edge_sub:
                g[a].append(b)
            state = {v: 0 for v in vs}
            for start in vs:
                if state[start] != 0:
                    continue
                stk = [(start, 0)]
                state[start] = 1
                while stk:
                    nd, idx = stk[-1]
                    if idx < len(g[nd]):
                        stk[-1] = (nd, idx + 1)
                        nb = g[nd][idx]
                        if state[nb] == 1:
                            return True
                        if state[nb] == 0:
                            state[nb] = 1
                            stk.append((nb, 0))
                    else:
                        state[nd] = 2
                        stk.pop()
            return False

        def reach_cyclic_edges(vs, edge_sub):
            g = {v: [] for v in vs}
            for a, b in edge_sub:
                g[a].append(b)
            rmap = {}
            for v in vs:
                seen_r = set()
                st_r = list(g[v])
                while st_r:
                    x = st_r.pop()
                    if x not in seen_r:
                        seen_r.add(x)
                        st_r.extend(g[x])
                rmap[v] = seen_r
            return sorted((a, b) for a, b in edge_sub if a in rmap[b] and b in rmap[a])

        def pick_scc_cut(vs, ce):
            # Cut mandatory self-loops up front
            loops = [e for e in ce if e[0] == e[1]]
            non_loops = [e for e in ce if e[0] != e[1]]
            if not non_loops or not has_cycle(vs, non_loops):
                return sorted(loops)
            if len(non_loops) <= 18:
                def search(k, idx, chosen):
                    if len(chosen) == k:
                        cset = set(chosen)
                        rem = [e for e in non_loops if e not in cset]
                        return list(chosen) if not has_cycle(vs, rem) else None
                    for i in range(idx, len(non_loops) - (k - len(chosen)) + 1):
                        chosen.append(non_loops[i])
                        res = search(k, i + 1, chosen)
                        if res is not None:
                            return res
                        chosen.pop()
                    return None
                for k in range(1, len(non_loops) + 1):
                    ans = search(k, 0, [])
                    if ans is not None:
                        return sorted(loops + ans)
                return sorted(loops + list(non_loops))
            rem = list(non_loops)
            out = list(loops)
            while True:
                cyc_rem = reach_cyclic_edges(vs, rem)
                if not cyc_rem:
                    break
                od = {}
                id_ = {}
                for a, b in cyc_rem:
                    od[a] = od.get(a, 0) + 1
                    id_[b] = id_.get(b, 0) + 1
                best = min(cyc_rem, key=lambda e: (-(id_.get(e[0], 0) * od.get(e[1], 0)), e))
                out.append(best)
                rem.remove(best)
            return sorted(out)

        # Partition cyclic nodes into independent SCCs using reachability equivalence
        scc_groups = []
        used_v = set()
        for v in c_nodes:
            if v in used_v:
                continue
            grp = sorted(w for w in c_nodes if w in reach[v] and v in reach[w])
            used_v.update(grp)
            scc_groups.append(grp)

        all_cuts = []
        for grp in scc_groups:
            gset = set(grp)
            g_edges = sorted((a, b) for a, b in c_edges if a in gset and b in gset)
            all_cuts.extend(pick_scc_cut(grp, g_edges))
        cuts = [f"{a}->{b}" for a, b in sorted(all_cuts)]
        return {
            "task_id": tid,
            "status": "valid",
            "modules": len(nodes),
            "internal_edges": len(elist),
            "cycle_nodes": c_nodes,
            "cut_edges": cuts,
            "acyclic": not cuts,
        }

    def fn_check_py_log(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            type(raw) is not str
            or not raw.isascii()
            or "\n" in raw
            or "\r" in raw
            or not (1 <= len(raw.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        def ok_id(w):
            return len(w) > 0 and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def cut(text, sep):
            segs = []
            opens = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = start = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    opens.append(c)
                elif c in ")]}":
                    if not opens or opens.pop() != mp[c]:
                        return None
                elif c == sep and not opens:
                    segs.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q is not None or opens:
                return None
            segs.append(text[start:].strip())
            return segs

        def decode_fstr(tok):
            if len(tok) < 3 or tok[0] not in ("f", "F") or tok[1] not in ("'", '"') or tok[-1] != tok[1]:
                return None
            qt = tok[1]
            body = tok[2:-1]
            out_s = []
            vars_ = []
            pos = 0
            ln = len(body)
            while pos < ln:
                ch = body[pos]
                if ch == "\\":
                    if pos + 1 >= ln:
                        return None
                    out_s.append(body[pos : pos + 2])
                    pos += 2
                elif ch == qt:
                    return None
                elif ch == "{":
                    if pos + 1 < ln and body[pos + 1] == "{":
                        out_s.append("{")
                        pos += 2
                    else:
                        end = body.find("}", pos + 1)
                        if end == -1:
                            return None
                        sub = body[pos + 1 : end].strip()
                        if not sub or "{" in sub:
                            return None
                        out_s.append("%s")
                        vars_.append(sub)
                        pos = end + 1
                elif ch == "}":
                    if pos + 1 < ln and body[pos + 1] == "}":
                        out_s.append("}")
                        pos += 2
                    else:
                        return None
                elif ch == "%":
                    out_s.append("%%")
                    pos += 1
                else:
                    out_s.append(ch)
                    pos += 1
            return qt, "".join(out_s), vars_

        s = raw.strip()
        if s.endswith(";"):
            s = s[:-1].strip()
        if not s:
            return u.inv(tid, "bad_input")
        calls = cut(s, ";")
        if calls is None or not all(calls):
            return u.inv(tid, "bad_input")

        valid_lvls = ("debug", "info", "warning", "warn", "error", "critical", "exception")
        n_log = 0
        n_fix = 0
        res = []
        for cl in calls:
            op = cl.find("(")
            if op <= 0 or not cl.endswith(")"):
                return u.inv(tid, "bad_input")
            pre = cl[:op].strip()
            if "." not in pre:
                return u.inv(tid, "bad_input")
            obj, lvl = pre.rsplit(".", 1)
            obj, lvl = obj.strip(), lvl.strip()
            if not ok_id(obj) or lvl not in valid_lvls:
                return u.inv(tid, "bad_input")
            alist = cut(cl[op + 1 : -1].strip(), ",")
            if alist is None or not alist or not all(alist):
                return u.inv(tid, "bad_input")
            n_log += 1
            first = alist[0]
            if len(first) >= 2 and first[0] in ("f", "F") and first[1] in ("'", '"'):
                df = decode_fstr(first)
                if df is None:
                    return u.inv(tid, "bad_input")
                qt, fmt_s, vals = df
                n_fix += 1
                already_ex = any(a.replace(" ", "").startswith("extra=") for a in alist[1:])
                new_args = [qt + fmt_s + qt] + vals + alist[1:]
                if vals and not already_ex:
                    ks = []
                    for v in vals:
                        if ok_id(v) and v not in ks:
                            ks.append(v)
                    if ks:
                        new_args.append("extra={" + ", ".join(f"'{k}': {k}" for k in ks) + "}")
                res.append(f"{obj}.{lvl}({', '.join(new_args)})")
            else:
                res.append(f"{obj}.{lvl}({', '.join(alist)})")

        return {
            "task_id": tid,
            "status": "valid",
            "log_calls": n_log,
            "fstr_fixed": n_fix,
            "rewritten": "; ".join(res),
            "clean": n_fix == 0,
        }

    def fn_check_py_mut(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            type(raw) is not str
            or not raw.isascii()
            or "\n" in raw
            or "\r" in raw
            or not (1 <= len(raw.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        def ok_id(w):
            return len(w) > 0 and (w[0].isalpha() or w[0] == "_") and all(c.isalnum() or c == "_" for c in w)

        def cut(text, sep):
            segs = []
            opens = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = start = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    opens.append(c)
                elif c in ")]}":
                    if not opens or opens.pop() != mp[c]:
                        return None
                elif c == sep and not opens:
                    segs.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q is not None or opens:
                return None
            segs.append(text[start:].strip())
            return segs

        def top_col(text):
            opens = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    opens.append(c)
                elif c in ")]}":
                    if not opens or opens.pop() != mp[c]:
                        return -1
                elif c == ":" and not opens:
                    return i
                i += 1
            return -1

        chunks = cut(raw.strip(), "|")
        if chunks is None or not all(chunks):
            return u.inv(tid, "bad_input")

        names = set()
        bad = []
        out_fns = []
        for ch in chunks:
            if ch.startswith("async def "):
                pre = "async def "
            elif ch.startswith("def "):
                pre = "def "
            else:
                return u.inv(tid, "bad_input")
            c0 = top_col(ch)
            if c0 <= len(pre):
                return u.inv(tid, "bad_input")
            hd = ch[len(pre) : c0].strip()
            bd = ch[c0 + 1 :].strip()
            if not bd:
                return u.inv(tid, "bad_input")
            op = hd.find("(")
            if op <= 0:
                return u.inv(tid, "bad_input")
            fn = hd[:op].strip()
            if not ok_id(fn) or fn in names:
                return u.inv(tid, "bad_input")
            names.add(fn)
            lv = 0
            cl = -1
            for k in range(op, len(hd)):
                if hd[k] == "(":
                    lv += 1
                elif hd[k] == ")":
                    lv -= 1
                    if lv == 0:
                        cl = k
                        break
            if cl == -1:
                return u.inv(tid, "bad_input")
            pbody = hd[op + 1 : cl].strip()
            ret = hd[cl + 1 :].strip()
            ps_out = []
            prep = []
            if pbody:
                pitems = cut(pbody, ",")
                if pitems is None or not all(pitems):
                    return u.inv(tid, "bad_input")
                for pit in pitems:
                    eqs = cut(pit, "=")
                    if eqs is None or len(eqs) > 2:
                        return u.inv(tid, "bad_input")
                    if len(eqs) == 2:
                        lf, dv = eqs[0].strip(), eqs[1].strip()
                        pn = lf.split(":", 1)[0].strip()
                        if not ok_id(pn) or not dv:
                            return u.inv(tid, "bad_input")
                        is_mut = (dv[0] == "[" and dv[-1] == "]") or (dv[0] == "{" and dv[-1] == "}") or dv in ("list()", "dict()", "set()")
                        if is_mut:
                            bad.append(f"{fn}.{pn}")
                            ps_out.append(f"{lf}=None")
                            prep.append(f"if {pn} is None: {pn} = {dv}")
                        else:
                            ps_out.append(pit)
                    else:
                        pn = pit.split(":", 1)[0].strip()
                        if pit != "*" and not ok_id(pn.lstrip("*")):
                            return u.inv(tid, "bad_input")
                        ps_out.append(pit)
            rt = (" " + ret) if ret else ""
            nb = ("; ".join(prep) + "; " + bd) if prep else bd
            out_fns.append(f"{pre}{fn}({', '.join(ps_out)}){rt}: {nb}")

        return {
            "task_id": tid,
            "status": "valid",
            "fn_count": len(names),
            "offenders": sorted(bad),
            "rewritten": " | ".join(out_fns),
            "safe": not bad,
        }

    def fn_check_py_pth(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            type(raw) is not str
            or not raw.isascii()
            or "\n" in raw
            or "\r" in raw
            or not (1 <= len(raw.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        def cut(text, sep):
            segs = []
            opens = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = start = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    opens.append(c)
                elif c in ")]}":
                    if not opens or opens.pop() != mp[c]:
                        return None
                elif c == sep and not opens:
                    segs.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q is not None or opens:
                return None
            segs.append(text[start:].strip())
            return segs

        def close_p(text, op):
            lv = 0
            q = None
            i = op
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c == "(":
                    lv += 1
                elif c == ")":
                    lv -= 1
                    if lv == 0:
                        return i
                i += 1
            return -1

        s = raw.strip()
        if s.endswith(";"):
            s = s[:-1].strip()
        if not s:
            return u.inv(tid, "bad_input")
        lines = cut(s, ";")
        if lines is None or not all(lines):
            return u.inv(tid, "bad_input")

        single_map = {
            "os.path.exists": lambda a: f"Path({a}).exists()",
            "os.path.isfile": lambda a: f"Path({a}).is_file()",
            "os.path.isdir": lambda a: f"Path({a}).is_dir()",
            "os.path.basename": lambda a: f"Path({a}).name",
            "os.path.dirname": lambda a: f"Path({a}).parent",
            "os.path.splitext": lambda a: f"(Path({a}).stem, Path({a}).suffix)",
        }

        mig = 0
        ex_p = 0
        out_l = []
        for ln in lines:
            buf = []
            p = 0
            n = len(ln)
            q = None
            while p < n:
                c = ln[p]
                if q is not None:
                    if c == "\\":
                        buf.append(ln[p : p + 2])
                        p += 2
                        continue
                    if c == q:
                        q = None
                    buf.append(c)
                    p += 1
                    continue
                if c in ("'", '"'):
                    q = c
                    buf.append(c)
                    p += 1
                    continue
                bnd = (p == 0) or not (ln[p - 1].isalnum() or ln[p - 1] in ("_", "."))
                if bnd and ln[p : p + 5] == "Path(":
                    ex_p += 1
                    buf.append("Path(")
                    p += 5
                    continue
                if bnd and ln[p : p + 13] == "os.path.join(":
                    cp = close_p(ln, p + 12)
                    if cp == -1:
                        return u.inv(tid, "bad_input")
                    ins = ln[p + 13 : cp].strip()
                    as_ = cut(ins, ",") if ins else []
                    if as_ is None or not as_ or not all(as_):
                        return u.inv(tid, "bad_input")
                    buf.append(f"Path({as_[0]})" if len(as_) == 1 else f"Path({as_[0]}).joinpath({', '.join(as_[1:])})")
                    mig += 1
                    p = cp + 1
                    continue
                hit_one = None
                if bnd and ln[p : p + 8] == "os.path.":
                    for k in single_map:
                        if ln.startswith(k + "(", p):
                            hit_one = k
                            break
                if hit_one is not None:
                    cp = close_p(ln, p + len(hit_one))
                    if cp == -1:
                        return u.inv(tid, "bad_input")
                    ins = ln[p + len(hit_one) + 1 : cp].strip()
                    as_ = cut(ins, ",") if ins else []
                    if as_ is None or len(as_) != 1 or not as_[0]:
                        return u.inv(tid, "bad_input")
                    buf.append(single_map[hit_one](as_[0]))
                    mig += 1
                    p = cp + 1
                    continue
                if bnd and ln[p : p + 5] == "open(":
                    cp = close_p(ln, p + 4)
                    if cp == -1:
                        return u.inv(tid, "bad_input")
                    if ln[cp + 1 : cp + 8] == ".read()":
                        ins = ln[p + 5 : cp].strip()
                        as_ = cut(ins, ",") if ins else []
                        if as_ is None or not as_ or len(as_) > 2 or not all(as_):
                            return u.inv(tid, "bad_input")
                        if len(as_) == 1 or as_[1] in ("'r'", '"r"'):
                            buf.append(f"Path({as_[0]}).read_text()")
                            mig += 1
                            p = cp + 8
                            continue
                        if as_[1] in ("'rb'", '"rb"'):
                            buf.append(f"Path({as_[0]}).read_bytes()")
                            mig += 1
                            p = cp + 8
                            continue
                buf.append(c)
                p += 1
            out_l.append("".join(buf))

        if mig == 0 and ex_p == 0:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "migrated_calls": mig,
            "existing_path": ex_p,
            "rewritten": "; ".join(out_l),
            "all_pathlib": mig == 0,
        }

    def fn_check_py_pep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = d["py_src"]
        if (
            type(raw) is not str
            or not raw.isascii()
            or "\n" in raw
            or "\r" in raw
            or not (1 <= len(raw.strip()) <= 2000)
            or any(ord(c) < 32 or ord(c) == 127 for c in raw)
        ):
            return u.inv(tid, "bad_input")

        def cut(text, sep):
            segs = []
            opens = []
            mp = {")": "(", "]": "[", "}": "{"}
            q = None
            i = start = 0
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c in "([{":
                    opens.append(c)
                elif c in ")]}":
                    if not opens or opens.pop() != mp[c]:
                        return None
                elif c == sep and not opens:
                    segs.append(text[start:i].strip())
                    start = i + 1
                i += 1
            if q is not None or opens:
                return None
            segs.append(text[start:].strip())
            return segs

        def match_br(text, ob):
            lv = 0
            q = None
            i = ob
            n = len(text)
            while i < n:
                c = text[i]
                if q is not None:
                    if c == "\\":
                        i += 2
                        continue
                    if c == q:
                        q = None
                    i += 1
                    continue
                if c in ("'", '"'):
                    q = c
                elif c == "[":
                    lv += 1
                elif c == "]":
                    lv -= 1
                    if lv == 0:
                        return i
                i += 1
            return -1

        coll = {"List": ("list", 1), "Set": ("set", 1), "FrozenSet": ("frozenset", 1), "Type": ("type", 1), "Dict": ("dict", 2), "Tuple": ("tuple", 0)}

        def transform(expr):
            res = []
            c585 = 0
            c604 = 0
            p = 0
            n = len(expr)
            q = None
            while p < n:
                c = expr[p]
                if q is not None:
                    if c == "\\":
                        res.append(expr[p : p + 2])
                        p += 2
                        continue
                    if c == q:
                        q = None
                    res.append(c)
                    p += 1
                    continue
                if c in ("'", '"'):
                    q = c
                    res.append(c)
                    p += 1
                    continue
                if (c.isalpha() or c == "_") and (p == 0 or not (expr[p - 1].isalnum() or expr[p - 1] in ("_", "."))):
                    e = p + 1
                    while e < n and (expr[e].isalnum() or expr[e] in ("_", ".")):
                        e += 1
                    name = expr[p:e]
                    base = name[7:] if name.startswith("typing.") else name
                    if e < n and expr[e] == "[" and (base in coll or base in ("Optional", "Union")):
                        cb = match_br(expr, e)
                        if cb == -1:
                            return None
                        body = expr[e + 1 : cb].strip()
                        if not body:
                            return None
                        subs = cut(body, ",")
                        if subs is None or not all(subs):
                            return None
                        t_subs = []
                        for sb in subs:
                            sub_r = transform(sb)
                            if sub_r is None:
                                return None
                            t_subs.append(sub_r[0])
                            c585 += sub_r[1]
                            c604 += sub_r[2]
                        if base == "Optional":
                            if len(t_subs) != 1:
                                return None
                            c604 += 1
                            v0 = t_subs[0]
                            res.append(v0 if (v0 == "None" or v0.endswith("| None")) else f"{v0} | None")
                        elif base == "Union":
                            if len(t_subs) < 2:
                                return None
                            c604 += 1
                            res.append(" | ".join(t_subs))
                        else:
                            lw, need_n = coll[base]
                            if need_n > 0 and len(t_subs) != need_n:
                                return None
                            c585 += 1
                            res.append(f"{lw}[{', '.join(t_subs)}]")
                        p = cb + 1
                        continue
                    res.append(name)
                    p = e
                    continue
                res.append(c)
                p += 1
            return "".join(res), c585, c604

        s = raw.strip()
        if s.endswith(";"):
            s = s[:-1].strip()
        if not s:
            return u.inv(tid, "bad_input")
        lines = cut(s, ";")
        if lines is None or not all(lines):
            return u.inv(tid, "bad_input")

        tot5 = 0
        tot6 = 0
        out = []
        for ln in lines:
            if ":" not in ln and "->" not in ln:
                return u.inv(tid, "bad_input")
            tr = transform(ln)
            if tr is None:
                return u.inv(tid, "bad_input")
            out.append(tr[0])
            tot5 += tr[1]
            tot6 += tr[2]

        return {
            "task_id": tid,
            "status": "valid",
            "pep585_cnt": tot5,
            "pep604_cnt": tot6,
            "rewritten": "; ".join(out),
            "modern": (tot5 + tot6) == 0,
        }

    CHECK_FNS = {
        "sw-py-import-cycle-finder": fn_check_py_imp,
        "sw-py-logging-fstring-to-lazy": fn_check_py_log,
        "sw-py-mutable-default-fix": fn_check_py_mut,
        "sw-py-pathlib-ospath-migrate": fn_check_py_pth,
        "sw-py-pep585-pep604-upgrade": fn_check_py_pep,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Java/Kotlin logger string-concatenation calls to parameterized {} fix": "sw-jvm-slf4j-concat-fix",
  "Kotlin source tree to !! non-null assertion & platform-type audit": "sw-kotlin-bangbang-audit",
  "Kotlin data class definitions to mutable var & exposed array-field lint": "sw-kt-data-class-copy-audit",
  "GNU Makefile targets & recipes to missing .DELETE_ON_ERROR & race audit": "sw-makefile-implicit-rule-audit",
  "flake.nix inputs + flake.lock JSON to pinned rev & follows audit": "sw-nix-flake-input-freshness",
  "npm/Cargo/uv dependency metadata to unknown & copyleft license gate": "sw-oss-lockfile-license-allowlist",
  "Pure-abstract Python ABC classes to structural typing.Protocol defs": "sw-py-abc-to-protocol-refactor",
  "Python async def AST to synchronous blocking-call offender report": "sw-py-async-blocking-io-scan",
  "Python AST try/except blocks to bare-except & swallowed-error audit": "sw-py-bare-except-audit",
  "Python type-only import cycle report to TYPE_CHECKING + annotations fix": "sw-py-circular-typecheck-guard",
  "Manual open()/lock.acquire() + try/finally blocks to Python with stmt": "sw-py-context-manager-refactor",
  "Python @dataclass definitions to slots=True & frozen=True eligibility": "sw-py-dataclasses-slots-audit",
  "Python repo call-graph AST to unreferenced private helper report": "sw-py-dead-private-fn-scan",
  "Old vs new Python function signatures to @deprecated shim module": "sw-py-deprecation-wrapper-gen",
  "Python module public AST symbols to exact sorted __all__ list": "sw-py-dunder-all-sync",
  "Python package import AST graph to minimal edge-cut cycle breaker": "sw-py-import-cycle-finder",
  "Python logger.info(f'...') AST calls to lazy %s + extra={} formatting": "sw-py-logging-fstring-to-lazy",
  "Python module AST to mutable-default-arg detection & None-guard fix": "sw-py-mutable-default-fix",
  "Legacy os.path / open() Python AST to idiomatic pathlib.Path patch": "sw-py-pathlib-ospath-migrate",
  "Legacy typing.Optional/List Python AST to PEP 585/604 syntax": "sw-py-pep585-pep604-upgrade"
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
