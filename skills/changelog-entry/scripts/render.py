#!/usr/bin/env python3
"""Deterministic renderer for changelog-entry."""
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

    def fn_render_chg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ad = u.int_in(d["added"], 0, 500)
        fx = u.int_in(d["fixed"], 0, 500)
        br = u.int_in(d["breaking"], 0, 100)
        if None in (ad, fx, br):
            return u.inv(tid, "bad_input")
        tot = ad + fx + br
        bump = "major" if br > 0 else ("minor" if ad > 0 else ("patch" if fx > 0 else "none"))
        return {
            "task_id": tid,
            "status": "valid",
            "entries": tot,
            "semver_bump": bump,
        }

    def fn_render_cpk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cm = u.int_in(d["commits_cnt"], 1, 200)
        cf = u.int_in(d["conflict_cnt"], 0, 200)
        od = d["ordered"]
        if None in (cm, cf) or cf > cm or type(od) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_cnt": cm - cf,
            "auto_pick": (cf == 0) and od,
        }

    def fn_render_cown(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["dirs_cnt"], 1, 2000)
        oc = u.int_in(d["owned_cnt"], 0, 2000)
        fb = d["fallback_ok"]
        if None in (dc, oc) or oc > dc or type(fb) is not bool:
            return u.inv(tid, "bad_input")
        un = dc - oc
        return {
            "task_id": tid,
            "status": "valid",
            "unowned": un,
            "owners_ok": (un == 0) and fb,
        }

    def fn_render_trl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a, b, c = d["has_coauth"], d["has_issue"], d["dco_signed"]
        if any(type(x) is not bool for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "trailer_cnt": int(a) + int(b) + int(c),
            "dco_pass": c,
        }

    def fn_render_depg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["ecosystems"], 1, 30)
        gr = u.int_in(d["grouped"], 0, 30)
        wk = d["weekly"]
        if None in (ec, gr) or gr > ec or type(wk) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "ungrouped": ec - gr,
            "low_noise": (gr == ec) and wk,
        }

    RENDER_FNS = {
        "changelog-entry": fn_render_chg,
        "cherry-pick-checklist": fn_render_cpk,
        "codeowners-map": fn_render_cown,
        "commit-trailers-sync": fn_render_trl,
        "dependabot-group-config": fn_render_depg,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "bis_scr": "git-bisect-script-gen",
        "blm_own": "git-blame-owners",
        "dco_aud": "git-dco-signoff-audit",
        "lrg_blb": "git-large-blob-audit",
        "git_att": "gitattributes-gen",
    }

    def fn_render_bis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["exit_code"], 0, 255)
        if ec is None:
            return u.inv(tid, "bad_input")
        if ec == 0:
            act = "good"
        elif ec == 125:
            act = "skip"
        elif ec > 127:
            act = "abort"
        else:
            act = "bad"
        return {
            "task_id": tid,
            "status": "valid",
            "bisect_act": act,
            "continue_run": act != "abort",
        }

    def fn_render_blm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tl = u.int_in(d["tot_lines"], 1, 10**7)
        tp = u.int_in(d["top_lines"], 1, 10**7)
        au = u.int_in(d["authors_cnt"], 1, 1000)
        if None in (tl, tp, au) or tp > tl:
            return u.inv(tid, "bad_input")
        share = u.div_he(tp * 10000, tl)
        return {
            "task_id": tid,
            "status": "valid",
            "top_bps": share,
            "sole_owner": share >= 7500,
        }

    def fn_render_dco(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["commits_cnt"], 1, 1000)
        sc = u.int_in(d["signed_cnt"], 0, 1000)
        mc = u.int_in(d["merge_cnt"], 0, 1000)
        if None in (cc, sc, mc) or sc > cc or mc > cc:
            return u.inv(tid, "bad_input")
        req_sig = cc - mc
        unsig = max(0, req_sig - sc)
        return {
            "task_id": tid,
            "status": "valid",
            "unsigned": unsig,
            "dco_ok": unsig == 0,
        }

    def fn_render_blb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["blob_kb"], 1, 10**7)
        ck = u.int_in(d["cap_kb"], 100, 10**6)
        lf = d["in_lfs"]
        if None in (bk, ck) or type(lf) is not bool:
            return u.inv(tid, "bad_input")
        over = bk > ck
        return {
            "task_id": tid,
            "status": "valid",
            "over_cap": over,
            "lfs_cand": over and (not lf),
        }

    def fn_render_att(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["ext_cnt"], 1, 500)
        bc = u.int_in(d["bin_cnt"], 0, 500)
        tc = u.int_in(d["text_cnt"], 0, 500)
        if None in (ec, bc, tc) or (bc + tc) > ec:
            return u.inv(tid, "bad_input")
        un = ec - bc - tc
        return {
            "task_id": tid,
            "status": "valid",
            "unclassified": un,
            "rules_complete": un == 0,
        }

    RENDER_FNS = {
        "git-bisect-script-gen": fn_render_bis,
        "git-blame-owners": fn_render_blm,
        "git-dco-signoff-audit": fn_render_dco,
        "git-large-blob-audit": fn_render_blb,
        "gitattributes-gen": fn_render_att,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "git_ign": "gitignore-scaffold",
        "iss_yml": "issue-template-yaml",
        "iss_trg": "issue-triage",
        "mrg_sum": "merge-conflict-summary",
        "mono_af": "monorepo-affected-map",
    }

    def fn_render_ign(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["langs_cnt"], 1, 20)
        bd = u.int_in(d["build_dirs"], 0, 50)
        er = d["has_env_rule"]
        if None in (lc, bd) or type(er) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "min_rules": lc * 3 + bd + 1,
            "secret_safe": er,
        }

    def fn_render_iyml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["intake_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in s.split(";"):
            part = seg.strip()
            if not part or "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"name", "desc", "labels", "fields"}:
            return u.inv(tid, "bad_input")
        nm = kv["name"]
        desc = kv["desc"]
        if not (1 <= len(nm) <= 32) or any(not (c.isalnum() or c in "_-") for c in nm):
            return u.inv(tid, "bad_input")
        if not (1 <= len(desc) <= 80):
            return u.inv(tid, "bad_input")
        lbls = [x.strip() for x in kv["labels"].split(",")]
        if not (1 <= len(lbls) <= 10) or len(set(lbls)) != len(lbls):
            return u.inv(tid, "bad_input")
        for lb in lbls:
            if not (1 <= len(lb) <= 24) or any(not (c.isalnum() or c in "_-") for c in lb):
                return u.inv(tid, "bad_input")
        fparts = [x.strip() for x in kv["fields"].split(",")]
        if not (1 <= len(fparts) <= 20):
            return u.inv(tid, "bad_input")
        seen_f = set()
        req_c = 0
        yl = [f"name: {nm}", f"description: {desc}", "labels: [" + ",".join(lbls) + "]"]
        for fp in fparts:
            if fp.count("@") != 1 or fp.count("/") != 1:
                return u.inv(tid, "bad_input")
            fid, rest = fp.split("@", 1)
            if "/" not in rest:
                return u.inv(tid, "bad_input")
            ftype, rq = rest.split("/", 1)
            if not (1 <= len(fid) <= 24) or fid in seen_f or any(not (c.isalnum() or c in "_-") for c in fid):
                return u.inv(tid, "bad_input")
            if ftype not in ("input", "textarea", "dropdown", "checkboxes") or rq not in ("req", "opt"):
                return u.inv(tid, "bad_input")
            seen_f.add(fid)
            if rq == "req":
                req_c += 1
            yl.append(f"- type={ftype} id={fid} req={'true' if rq == 'req' else 'false'}")
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": len(fparts),
            "req_count": req_c,
            "opt_count": len(fparts) - req_c,
            "form_valid": req_c >= 1,
            "yaml_lines": yl,
        }

    def fn_render_itrg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a, b, c = d["is_sec"], d["is_crash"], d["has_repro"]
        if any(type(x) is not bool for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        sev = "s0" if a else ("s1" if b else "s2")
        return {
            "task_id": tid,
            "status": "valid",
            "sev": sev,
            "needs_info": not c,
        }

    def fn_render_mrg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["files_cnt"], 0, 500)
        hc = u.int_in(d["hunks_cnt"], 0, 5000)
        lh = d["lock_hit"]
        if None in (fc, hc) or (fc > 0 and hc < fc) or (fc == 0 and hc > 0) or type(lh) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_merge": fc == 0,
            "regen_lock": lh,
        }

    def fn_render_mono(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["pkgs_tot"], 1, 1000)
        cp = u.int_in(d["changed_pkgs"], 0, 1000)
        dp = u.int_in(d["dep_pkgs"], 0, 1000)
        if None in (pt, cp, dp) or cp + dp > pt:
            return u.inv(tid, "bad_input")
        aff = cp + dp
        return {
            "task_id": tid,
            "status": "valid",
            "affected": aff,
            "aff_bps": u.div_he(aff * 10000, pt),
            "run_all": aff == pt,
        }

    RENDER_FNS = {
        "gitignore-scaffold": fn_render_ign,
        "issue-template-yaml": fn_render_iyml,
        "issue-triage": fn_render_itrg,
        "merge-conflict-summary": fn_render_mrg,
        "monorepo-affected-map": fn_render_mono,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "pr_desc": "pr-description",
        "pr_chk": "pr-review-checklist-gen",
        "pr_tit": "pr-title-lint",
        "pre_cmt": "precommit-config-gen",
        "rel_tag": "release-tag-notes",
    }

    def fn_render_prd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["files_chg"], 1, 5000)
        ad = u.int_in(d["adds"], 0, 100000)
        dl = u.int_in(d["dels"], 0, 100000)
        ht = d["has_tests"]
        if None in (fc, ad, dl) or type(ht) is not bool:
            return u.inv(tid, "bad_input")
        churn = ad + dl
        return {
            "task_id": tid,
            "status": "valid",
            "churn": churn,
            "under_400": churn <= 400,
            "ready": ht and (churn <= 400),
        }

    def fn_render_prck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["changed_files"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        paths = [p.strip() for p in s.split("|")]
        if not (1 <= len(paths) <= 50) or len(set(paths)) != len(paths):
            return u.inv(tid, "bad_input")
        doms = set()
        for p in paths:
            if not p or p.startswith("/") or ".." in p or " " in p or "\\" in p:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-./") for c in p):
                return u.inv(tid, "bad_input")
            pl = p.lower()
            base = pl.rsplit("/", 1)[-1]
            if pl.endswith(".sql") or "/migrations/" in pl or "/schema/" in pl or pl.startswith("migrations/") or pl.startswith("db/"):
                doms.add("sql")
            if any(k in pl for k in ("auth", "oauth", "jwt", "rbac", "login", "session", "crypto")):
                doms.add("auth")
            if base == "dockerfile" or pl.endswith(".tf") or pl.endswith(".hcl") or ((pl.endswith(".yaml") or pl.endswith(".yml")) and (pl.startswith("infra/") or pl.startswith(".github/") or pl.startswith("k8s/") or pl.startswith("helm/"))):
                doms.add("infra")
            if pl.startswith("ui/") or pl.startswith("web/") or any(pl.endswith(ext) for ext in (".tsx", ".jsx", ".vue", ".svelte", ".css", ".html")):
                doms.add("ui")
        items = []
        if "sql" in doms:
            items.extend(["sql:rollback", "sql:index", "sql:lock"])
        if "auth" in doms:
            items.extend(["auth:authn", "auth:authz", "auth:token", "auth:audit"])
        if "infra" in doms:
            items.extend(["infra:blast", "infra:secrets", "infra:rollback"])
        if "ui" in doms:
            items.extend(["ui:a11y", "ui:responsive"])
        items.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(paths),
            "domains": sorted(doms),
            "checklist": items,
            "check_items": len(items),
            "high_blast": bool(doms & {"sql", "auth", "infra"}),
        }

    def fn_render_prtt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["len_ch"], 1, 200)
        ht = d["has_type"]
        ed = d["ends_dot"]
        if lc is None or type(ht) is not bool or type(ed) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "len_ok": lc <= 72,
            "title_valid": (lc <= 72) and ht and (not ed),
        }

    def fn_render_pcmt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["repo_inv"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 2000):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in s.split(";"):
            part = seg.strip()
            if not part or "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"langs", "fast_only"}:
            return u.inv(tid, "bad_input")
        fo = u.csv_bool(kv["fast_only"])
        if fo is None:
            return u.inv(tid, "bad_input")
        catalog = {
            "python": (("ruff@v0.6.9", True), ("mypy@v1.11.2", False)),
            "rust": (("rustfmt@v1.0.0", True), ("clippy@v1.0.0", False)),
            "go": (("gofmt@v1.22.0", True), ("golangci@v1.60.0", False)),
            "ts": (("eslint@v9.9.0", True), ("tsc@v5.5.4", False)),
            "shell": (("shfmt@v3.9.0", True),),
            "yaml": (("yamllint@v1.35.1", True),),
        }
        langs = [x.strip() for x in kv["langs"].split(",")]
        if not (1 <= len(langs) <= 6) or len(set(langs)) != len(langs):
            return u.inv(tid, "bad_input")
        hooks = []
        for lg in langs:
            if lg not in catalog:
                return u.inv(tid, "bad_input")
            for hk, is_fast in catalog[lg]:
                if (not fo) or is_fast:
                    hooks.append(hk)
        hooks.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "lang_count": len(langs),
            "hook_count": len(hooks),
            "pinned_hooks": hooks,
            "fast_only": fo,
            "cfg_ok": len(hooks) > 0,
        }

    def fn_render_rtag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["prs_cnt"], 1, 1000)
        fc = u.int_in(d["feats_cnt"], 0, 1000)
        fx = u.int_in(d["fixes_cnt"], 0, 1000)
        if None in (pc, fc, fx) or (fc + fx) > pc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "other_prs": pc - fc - fx,
            "has_feats": fc > 0,
        }

    RENDER_FNS = {
        "pr-description": fn_render_prd,
        "pr-review-checklist-gen": fn_render_prck,
        "pr-title-lint": fn_render_prtt,
        "precommit-config-gen": fn_render_pcmt,
        "release-tag-notes": fn_render_rtag,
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
