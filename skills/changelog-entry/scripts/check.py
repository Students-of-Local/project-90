#!/usr/bin/env python3
"""Clean-room independent verifier for changelog-entry."""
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
  "changelog-entry": "changelog-entry",
  "cherry-pick-checklist": "cherry-pick-checklist",
  "codeowners-map": "codeowners-map",
  "commit-trailers-sync": "commit-trailers-sync",
  "dependabot-group-config": "dependabot-group-config",
  "git-bisect-script-gen": "git-bisect-script-gen",
  "git-blame-owners": "git-blame-owners",
  "git-dco-signoff-audit": "git-dco-signoff-audit",
  "git-large-blob-audit": "git-large-blob-audit",
  "gitattributes-gen": "gitattributes-gen",
  "gitignore-scaffold": "gitignore-scaffold",
  "issue-template-yaml": "issue-template-yaml",
  "issue-triage": "issue-triage",
  "merge-conflict-summary": "merge-conflict-summary",
  "monorepo-affected-map": "monorepo-affected-map",
  "pr-description": "pr-description",
  "pr-review-checklist-gen": "pr-review-checklist-gen",
  "pr-title-lint": "pr-title-lint",
  "precommit-config-gen": "precommit-config-gen",
  "release-tag-notes": "release-tag-notes"
}
REQ_FIELDS = {
  "changelog-entry": [
    "added",
    "fixed",
    "breaking"
  ],
  "cherry-pick-checklist": [
    "commits_cnt",
    "conflict_cnt",
    "ordered"
  ],
  "codeowners-map": [
    "dirs_cnt",
    "owned_cnt",
    "fallback_ok"
  ],
  "commit-trailers-sync": [
    "has_coauth",
    "has_issue",
    "dco_signed"
  ],
  "dependabot-group-config": [
    "ecosystems",
    "grouped",
    "weekly"
  ],
  "git-bisect-script-gen": [
    "exit_code"
  ],
  "git-blame-owners": [
    "tot_lines",
    "top_lines",
    "authors_cnt"
  ],
  "git-dco-signoff-audit": [
    "commits_cnt",
    "signed_cnt",
    "merge_cnt"
  ],
  "git-large-blob-audit": [
    "blob_kb",
    "cap_kb",
    "in_lfs"
  ],
  "gitattributes-gen": [
    "ext_cnt",
    "bin_cnt",
    "text_cnt"
  ],
  "gitignore-scaffold": [
    "langs_cnt",
    "build_dirs",
    "has_env_rule"
  ],
  "issue-template-yaml": [
    "intake_spec"
  ],
  "issue-triage": [
    "is_sec",
    "is_crash",
    "has_repro"
  ],
  "merge-conflict-summary": [
    "files_cnt",
    "hunks_cnt",
    "lock_hit"
  ],
  "monorepo-affected-map": [
    "pkgs_tot",
    "changed_pkgs",
    "dep_pkgs"
  ],
  "pr-description": [
    "files_chg",
    "adds",
    "dels",
    "has_tests"
  ],
  "pr-review-checklist-gen": [
    "changed_files"
  ],
  "pr-title-lint": [
    "len_ch",
    "has_type",
    "ends_dot"
  ],
  "precommit-config-gen": [
    "repo_inv"
  ],
  "release-tag-notes": [
    "prs_cnt",
    "feats_cnt",
    "fixes_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "changelog-entry": [
    "added",
    "breaking",
    "fixed"
  ],
  "cherry-pick-checklist": [
    "commits_cnt",
    "conflict_cnt",
    "ordered"
  ],
  "codeowners-map": [
    "dirs_cnt",
    "fallback_ok",
    "owned_cnt"
  ],
  "commit-trailers-sync": [
    "dco_signed",
    "has_coauth",
    "has_issue"
  ],
  "dependabot-group-config": [
    "ecosystems",
    "grouped",
    "weekly"
  ],
  "git-bisect-script-gen": [
    "exit_code"
  ],
  "git-blame-owners": [
    "authors_cnt",
    "top_lines",
    "tot_lines"
  ],
  "git-dco-signoff-audit": [
    "commits_cnt",
    "merge_cnt",
    "signed_cnt"
  ],
  "git-large-blob-audit": [
    "blob_kb",
    "cap_kb",
    "in_lfs"
  ],
  "gitattributes-gen": [
    "bin_cnt",
    "ext_cnt",
    "text_cnt"
  ],
  "gitignore-scaffold": [
    "build_dirs",
    "has_env_rule",
    "langs_cnt"
  ],
  "issue-template-yaml": [
    "intake_spec"
  ],
  "issue-triage": [
    "has_repro",
    "is_crash",
    "is_sec"
  ],
  "merge-conflict-summary": [
    "files_cnt",
    "hunks_cnt",
    "lock_hit"
  ],
  "monorepo-affected-map": [
    "changed_pkgs",
    "dep_pkgs",
    "pkgs_tot"
  ],
  "pr-description": [
    "adds",
    "dels",
    "files_chg",
    "has_tests"
  ],
  "pr-review-checklist-gen": [
    "changed_files"
  ],
  "pr-title-lint": [
    "ends_dot",
    "has_type",
    "len_ch"
  ],
  "precommit-config-gen": [
    "repo_inv"
  ],
  "release-tag-notes": [
    "feats_cnt",
    "fixes_cnt",
    "prs_cnt"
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
        "chg_ent": "changelog-entry",
        "chr_pik": "cherry-pick-checklist",
        "cown_mp": "codeowners-map",
        "trl_syn": "commit-trailers-sync",
        "dep_grp": "dependabot-group-config",
    }

    def fn_check_chg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["added"], 0, 500)
        f = u.int_in(d["fixed"], 0, 500)
        b = u.int_in(d["breaking"], 0, 100)
        if any(x is None for x in (a, f, b)):
            return u.inv(tid, "bad_input")
        if b >= 1:
            bm = "major"
        elif a >= 1:
            bm = "minor"
        elif f >= 1:
            bm = "patch"
        else:
            bm = "none"
        return {
            "task_id": tid,
            "status": "valid",
            "entries": a + f + b,
            "semver_bump": bm,
        }

    def fn_check_cpk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["commits_cnt"], 1, 200)
        f = u.int_in(d["conflict_cnt"], 0, 200)
        o = d["ordered"]
        if c is None or f is None or f > c or not isinstance(o, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_cnt": c - f,
            "auto_pick": f == 0 and o,
        }

    def fn_check_cown(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dl = u.int_in(d["dirs_cnt"], 1, 2000)
        o = u.int_in(d["owned_cnt"], 0, 2000)
        f = d["fallback_ok"]
        if dl is None or o is None or o > dl or not isinstance(f, bool):
            return u.inv(tid, "bad_input")
        gap = dl - o
        return {
            "task_id": tid,
            "status": "valid",
            "unowned": gap,
            "owners_ok": gap == 0 and f,
        }

    def fn_check_trl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x, y, z = d["has_coauth"], d["has_issue"], d["dco_signed"]
        if not (isinstance(x, bool) and isinstance(y, bool) and isinstance(z, bool)):
            return u.inv(tid, "bad_input")
        cnt = (1 if x else 0) + (1 if y else 0) + (1 if z else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "trailer_cnt": cnt,
            "dco_pass": z,
        }

    def fn_check_depg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["ecosystems"], 1, 30)
        g = u.int_in(d["grouped"], 0, 30)
        w = d["weekly"]
        if e is None or g is None or g > e or not isinstance(w, bool):
            return u.inv(tid, "bad_input")
        rem = e - g
        return {
            "task_id": tid,
            "status": "valid",
            "ungrouped": rem,
            "low_noise": rem == 0 and w,
        }

    CHECK_FNS = {
        "changelog-entry": fn_check_chg,
        "cherry-pick-checklist": fn_check_cpk,
        "codeowners-map": fn_check_cown,
        "commit-trailers-sync": fn_check_trl,
        "dependabot-group-config": fn_check_depg,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "bis_scr": "git-bisect-script-gen",
        "blm_own": "git-blame-owners",
        "dco_aud": "git-dco-signoff-audit",
        "lrg_blb": "git-large-blob-audit",
        "git_att": "gitattributes-gen",
    }

    def fn_check_bis(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["exit_code"], 0, 255)
        if c is None:
            return u.inv(tid, "bad_input")
        a = "good" if c == 0 else ("skip" if c == 125 else ("abort" if c >= 128 else "bad"))
        return {
            "task_id": tid,
            "status": "valid",
            "bisect_act": a,
            "continue_run": c <= 127,
        }

    def fn_check_blm(tid, d, u):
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
        t = u.int_in(d["tot_lines"], 1, 10**7)
        p = u.int_in(d["top_lines"], 1, 10**7)
        a = u.int_in(d["authors_cnt"], 1, 1000)
        if any(x is None for x in (t, p, a)) or p > t:
            return u.inv(tid, "bad_input")
        sh = rhe(p * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "top_bps": sh,
            "sole_owner": sh >= 7500,
        }

    def fn_check_dco(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["commits_cnt"], 1, 1000)
        s = u.int_in(d["signed_cnt"], 0, 1000)
        m = u.int_in(d["merge_cnt"], 0, 1000)
        if any(x is None for x in (c, s, m)) or s > c or m > c:
            return u.inv(tid, "bad_input")
        need_s = c - m
        un = need_s - s if need_s > s else 0
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned": un,
            "dco_ok": un == 0,
        }

    def fn_check_blb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["blob_kb"], 1, 10**7)
        c = u.int_in(d["cap_kb"], 100, 10**6)
        l = d["in_lfs"]
        if b is None or c is None or not isinstance(l, bool):
            return u.inv(tid, "bad_input")
        ov = b > c
        return {
            "task_id": tid,
            "status": "valid",
            "over_cap": ov,
            "lfs_cand": ov and (not l),
        }

    def fn_check_att(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["ext_cnt"], 1, 500)
        b = u.int_in(d["bin_cnt"], 0, 500)
        t = u.int_in(d["text_cnt"], 0, 500)
        if any(x is None for x in (e, b, t)) or (b + t) > e:
            return u.inv(tid, "bad_input")
        rem = e - (b + t)
        return {
            "task_id": tid,
            "status": "valid",
            "unclassified": rem,
            "rules_complete": rem == 0,
        }

    CHECK_FNS = {
        "git-bisect-script-gen": fn_check_bis,
        "git-blame-owners": fn_check_blm,
        "git-dco-signoff-audit": fn_check_dco,
        "git-large-blob-audit": fn_check_blb,
        "gitattributes-gen": fn_check_att,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "git_ign": "gitignore-scaffold",
        "iss_yml": "issue-template-yaml",
        "iss_trg": "issue-triage",
        "mrg_sum": "merge-conflict-summary",
        "mono_af": "monorepo-affected-map",
    }

    def fn_check_ign(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["langs_cnt"], 1, 20)
        b = u.int_in(d["build_dirs"], 0, 50)
        e = d["has_env_rule"]
        if l is None or b is None or not isinstance(e, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "min_rules": 3 * l + b + 1,
            "secret_safe": e,
        }

    def fn_check_iyml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["intake_spec"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in body.split(";"):
            it = seg.strip()
            ep = it.find("=")
            if ep <= 0:
                return u.inv(tid, "bad_input")
            k = it[:ep].strip()
            v = it[ep + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if len(mp) != 4 or not all(k in mp for k in ("name", "desc", "labels", "fields")):
            return u.inv(tid, "bad_input")
        nm = mp["name"]
        ds = mp["desc"]
        if len(nm) < 1 or len(nm) > 32 or len(ds) < 1 or len(ds) > 80:
            return u.inv(tid, "bad_input")
        for c in nm:
            if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                return u.inv(tid, "bad_input")
        lbs = [x.strip() for x in mp["labels"].split(",")]
        if len(lbs) < 1 or len(lbs) > 10 or len(set(lbs)) != len(lbs):
            return u.inv(tid, "bad_input")
        for lb in lbs:
            if len(lb) < 1 or len(lb) > 24:
                return u.inv(tid, "bad_input")
            for c in lb:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                    return u.inv(tid, "bad_input")
        fs = [x.strip() for x in mp["fields"].split(",")]
        if len(fs) < 1 or len(fs) > 20:
            return u.inv(tid, "bad_input")
        ids = set()
        rn = 0
        lines = ["name: " + nm, "description: " + ds, "labels: [" + ",".join(lbs) + "]"]
        for tok in fs:
            ai = tok.find("@")
            si = tok.find("/")
            if ai <= 0 or si <= ai + 1 or tok.find("@", ai + 1) != -1 or tok.find("/", si + 1) != -1:
                return u.inv(tid, "bad_input")
            fid = tok[:ai]
            ft = tok[ai + 1:si]
            rq = tok[si + 1:]
            if len(fid) > 24 or fid in ids or ft not in {"input", "textarea", "dropdown", "checkboxes"} or rq not in {"req", "opt"}:
                return u.inv(tid, "bad_input")
            for c in fid:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-"):
                    return u.inv(tid, "bad_input")
            ids.add(fid)
            if rq == "req":
                rn += 1
            lines.append("- type=" + ft + " id=" + fid + " req=" + ("true" if rq == "req" else "false"))
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": len(fs),
            "req_count": rn,
            "opt_count": len(fs) - rn,
            "form_valid": rn > 0,
            "yaml_lines": lines,
        }

    def fn_check_itrg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s, cr, rp = d["is_sec"], d["is_crash"], d["has_repro"]
        if not (isinstance(s, bool) and isinstance(cr, bool) and isinstance(rp, bool)):
            return u.inv(tid, "bad_input")
        sv = "s0" if s else ("s1" if cr else "s2")
        return {
            "task_id": tid,
            "status": "valid",
            "sev": sv,
            "needs_info": not rp,
        }

    def fn_check_mrg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files_cnt"], 0, 500)
        h = u.int_in(d["hunks_cnt"], 0, 5000)
        l = d["lock_hit"]
        if f is None or h is None or not isinstance(l, bool):
            return u.inv(tid, "bad_input")
        if (f == 0 and h != 0) or (f > 0 and h < f):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_merge": f == 0,
            "regen_lock": l,
        }

    def fn_check_mono(tid, d, u):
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
        t = u.int_in(d["pkgs_tot"], 1, 1000)
        c = u.int_in(d["changed_pkgs"], 0, 1000)
        dp = u.int_in(d["dep_pkgs"], 0, 1000)
        if any(x is None for x in (t, c, dp)) or (c + dp) > t:
            return u.inv(tid, "bad_input")
        af = c + dp
        return {
            "task_id": tid,
            "status": "valid",
            "affected": af,
            "aff_bps": rhe(af * 10000, t),
            "run_all": af == t,
        }

    CHECK_FNS = {
        "gitignore-scaffold": fn_check_ign,
        "issue-template-yaml": fn_check_iyml,
        "issue-triage": fn_check_itrg,
        "merge-conflict-summary": fn_check_mrg,
        "monorepo-affected-map": fn_check_mono,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "pr_desc": "pr-description",
        "pr_chk": "pr-review-checklist-gen",
        "pr_tit": "pr-title-lint",
        "pre_cmt": "precommit-config-gen",
        "rel_tag": "release-tag-notes",
    }

    def fn_check_prd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files_chg"], 1, 5000)
        a = u.int_in(d["adds"], 0, 100000)
        dl = u.int_in(d["dels"], 0, 100000)
        t = d["has_tests"]
        if any(x is None for x in (f, a, dl)) or not isinstance(t, bool):
            return u.inv(tid, "bad_input")
        ch = a + dl
        sm = ch <= 400
        return {
            "task_id": tid,
            "status": "valid",
            "churn": ch,
            "under_400": sm,
            "ready": t and sm,
        }

    def fn_check_prck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["changed_files"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        ps = [x.strip() for x in body.split("|")]
        if len(ps) < 1 or len(ps) > 50 or len(set(ps)) != len(ps):
            return u.inv(tid, "bad_input")
        hits = set()
        for path in ps:
            if not path or path[0] == "/" or ".." in path or " " in path or "\\" in path:
                return u.inv(tid, "bad_input")
            for c in path:
                if not (("0" <= c <= "9") or ("A" <= c <= "Z") or ("a" <= c <= "z") or c in "_-./"):
                    return u.inv(tid, "bad_input")
            lp = path.lower()
            seg = lp.split("/")[-1]
            if lp[-4:] == ".sql" or "/migrations/" in lp or "/schema/" in lp or lp[:11] == "migrations/" or lp[:3] == "db/":
                hits.add("sql")
            for kw in ("auth", "oauth", "jwt", "rbac", "login", "session", "crypto"):
                if lp.find(kw) != -1:
                    hits.add("auth")
                    break
            if seg == "dockerfile" or lp[-3:] == ".tf" or lp[-4:] == ".hcl":
                hits.add("infra")
            elif (lp[-5:] == ".yaml" or lp[-4:] == ".yml") and (lp[:6] == "infra/" or lp[:8] == ".github/" or lp[:4] == "k8s/" or lp[:5] == "helm/"):
                hits.add("infra")
            if lp[:3] == "ui/" or lp[:4] == "web/" or lp[-4:] in {".tsx", ".jsx", ".vue", ".css"} or lp[-7:] == ".svelte" or lp[-5:] == ".html":
                hits.add("ui")
        cmap = {
            "sql": ("sql:rollback", "sql:index", "sql:lock"),
            "auth": ("auth:authn", "auth:authz", "auth:token", "auth:audit"),
            "infra": ("infra:blast", "infra:secrets", "infra:rollback"),
            "ui": ("ui:a11y", "ui:responsive"),
        }
        chk = []
        for dm in hits:
            for it in cmap[dm]:
                chk.append(it)
        chk.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(ps),
            "domains": sorted(hits),
            "checklist": chk,
            "check_items": len(chk),
            "high_blast": ("sql" in hits) or ("auth" in hits) or ("infra" in hits),
        }

    def fn_check_prtt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["len_ch"], 1, 200)
        t, e = d["has_type"], d["ends_dot"]
        if l is None or not isinstance(t, bool) or not isinstance(e, bool):
            return u.inv(tid, "bad_input")
        ok = l <= 72
        return {
            "task_id": tid,
            "status": "valid",
            "len_ok": ok,
            "title_valid": ok and t and (not e),
        }

    def fn_check_pcmt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["repo_inv"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in body.split(";"):
            it = seg.strip()
            ep = it.find("=")
            if ep <= 0:
                return u.inv(tid, "bad_input")
            k = it[:ep].strip()
            v = it[ep + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if len(mp) != 2 or "langs" not in mp or "fast_only" not in mp:
            return u.inv(tid, "bad_input")
        fast = u.csv_bool(mp["fast_only"])
        if fast is None:
            return u.inv(tid, "bad_input")
        fast_map = {
            "python": ["ruff@v0.6.9"],
            "rust": ["rustfmt@v1.0.0"],
            "go": ["gofmt@v1.22.0"],
            "ts": ["eslint@v9.9.0"],
            "shell": ["shfmt@v3.9.0"],
            "yaml": ["yamllint@v1.35.1"],
        }
        slow_map = {
            "python": ["mypy@v1.11.2"],
            "rust": ["clippy@v1.0.0"],
            "go": ["golangci@v1.60.0"],
            "ts": ["tsc@v5.5.4"],
            "shell": [],
            "yaml": [],
        }
        ls = [x.strip() for x in mp["langs"].split(",")]
        if len(ls) < 1 or len(ls) > 6 or len(set(ls)) != len(ls):
            return u.inv(tid, "bad_input")
        out_h = []
        for lg in ls:
            if lg not in fast_map:
                return u.inv(tid, "bad_input")
            out_h.extend(fast_map[lg])
            if not fast:
                out_h.extend(slow_map[lg])
        out_h.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "lang_count": len(ls),
            "hook_count": len(out_h),
            "pinned_hooks": out_h,
            "fast_only": fast,
            "cfg_ok": len(out_h) >= 1,
        }

    def fn_check_rtag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prs_cnt"], 1, 1000)
        f = u.int_in(d["feats_cnt"], 0, 1000)
        x = u.int_in(d["fixes_cnt"], 0, 1000)
        if any(v is None for v in (p, f, x)) or (f + x) > p:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "other_prs": p - (f + x),
            "has_feats": f >= 1,
        }

    CHECK_FNS = {
        "pr-description": fn_check_prd,
        "pr-review-checklist-gen": fn_check_prck,
        "pr-title-lint": fn_check_prtt,
        "precommit-config-gen": fn_check_pcmt,
        "release-tag-notes": fn_check_rtag,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Keep-a-Changelog release notes from commits": "changelog-entry",
  "Backport commit set to ordered cherry-pick plan": "cherry-pick-checklist",
  "CODEOWNERS rules from directory ownership spec": "codeowners-map",
  "PR metadata to RFC-style git commit trailers": "commit-trailers-sync",
  "Ecosystem list to valid .github/dependabot.yml config": "dependabot-group-config",
  "Good/bad test command & exit-code spec to safe git-bisect run script": "git-bisect-script-gen",
  "Git shortlog & path stats to subsystem ownership JSON": "git-blame-owners",
  "PR commit range metadata to missing Signed-off-by DCO audit JSON": "git-dco-signoff-audit",
  "git rev-list --objects size dump to large-binary & LFS candidate report": "git-large-blob-audit",
  "Repo file extensions to clean .gitattributes rules": "gitattributes-gen",
  "Minimal .gitignore from project tree": "gitignore-scaffold",
  "Intake requirements to valid GitHub Issue Form YAML": "issue-template-yaml",
  "GitHub issue triage, labels & severity": "issue-triage",
  "Structured summary of git merge conflict markers": "merge-conflict-summary",
  "Changed file list + workspace graph to affected packages": "monorepo-affected-map",
  "Structured PR description from diff & commits": "pr-description",
  "Changed file paths (SQL/auth/UI/infra) to targeted PR review checklist": "pr-review-checklist-gen",
  "PR title & branch slug to policy-compliant PR title": "pr-title-lint",
  "Repo language inventory to pinned .pre-commit-config.yaml": "precommit-config-gen",
  "GitHub Release body from tag diff": "release-tag-notes"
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
