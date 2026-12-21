#!/usr/bin/env python3
"""Clean-room independent verifier for sw-git-monorepo-pkg-changelog."""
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
  "sw-git-monorepo-pkg-changelog": "sw-git-monorepo-pkg-changelog",
  "sw-git-monorepo-tag-prefix": "sw-git-monorepo-tag-prefix",
  "sw-git-notice-attribution-gen": "sw-git-notice-attribution-gen",
  "sw-git-numstat-hotspot-matrix": "sw-git-numstat-hotspot-matrix",
  "sw-git-octopus-merge-audit": "sw-git-octopus-merge-audit",
  "sw-git-patch-apply-offset-audit": "sw-git-patch-apply-offset-audit",
  "sw-git-patch-pii-redact": "sw-git-patch-pii-redact",
  "sw-git-pr-auto-merge-gate": "sw-git-pr-auto-merge-gate",
  "sw-git-pr-binary-lockfile-split": "sw-git-pr-binary-lockfile-split",
  "sw-git-pr-cherrypick-label-sync": "sw-git-pr-cherrypick-label-sync",
  "sw-git-pr-revert-chain": "sw-git-pr-revert-chain",
  "sw-git-pr-review-comment-triage": "sw-git-pr-review-comment-triage",
  "sw-git-pr-reviewer-assign": "sw-git-pr-reviewer-assign",
  "sw-git-pr-risk-router": "sw-git-pr-risk-router",
  "sw-git-pr-template-check": "sw-git-pr-template-check",
  "sw-git-prepush-branch-guard": "sw-git-prepush-branch-guard",
  "sw-git-range-diff-map": "sw-git-range-diff-map",
  "sw-git-rebase-onto-range-calc": "sw-git-rebase-onto-range-calc",
  "sw-git-reflog-recover-pick": "sw-git-reflog-recover-pick",
  "sw-git-release-branch-diverged-check": "sw-git-release-branch-diverged-check"
}
REQ_FIELDS = {
  "sw-git-monorepo-pkg-changelog": [
    "pkgs_cnt",
    "touched_pkgs",
    "commits_cnt"
  ],
  "sw-git-monorepo-tag-prefix": [
    "pkgs_cnt",
    "tagged_pkgs",
    "bad_pfx"
  ],
  "sw-git-notice-attribution-gen": [
    "deps"
  ],
  "sw-git-numstat-hotspot-matrix": [
    "files_cnt",
    "hot_files",
    "max_churn"
  ],
  "sw-git-octopus-merge-audit": [
    "commits_cnt",
    "octopus_cnt",
    "roots_cnt"
  ],
  "sw-git-patch-apply-offset-audit": [
    "target_lines",
    "hunks"
  ],
  "sw-git-patch-pii-redact": [
    "patch_lines"
  ],
  "sw-git-pr-auto-merge-gate": [
    "ci_green",
    "approvals",
    "min_app",
    "has_conflict"
  ],
  "sw-git-pr-binary-lockfile-split": [
    "total_lines",
    "lock_lines",
    "bin_files"
  ],
  "sw-git-pr-cherrypick-label-sync": [
    "labeled_prs",
    "backported_prs"
  ],
  "sw-git-pr-revert-chain": [
    "commits_cnt",
    "dep_prs",
    "clean_rev"
  ],
  "sw-git-pr-review-comment-triage": [
    "threads_cnt",
    "blockers",
    "nits",
    "resolved"
  ],
  "sw-git-pr-reviewer-assign": [
    "cand_cnt",
    "ooo_cnt",
    "req_revs"
  ],
  "sw-git-pr-risk-router": [
    "diff_lines",
    "high_blast"
  ],
  "sw-git-pr-template-check": [
    "req_headings",
    "pr_body"
  ],
  "sw-git-prepush-branch-guard": [
    "protected",
    "force_push",
    "del_ref"
  ],
  "sw-git-range-diff-map": [
    "old_series",
    "new_series"
  ],
  "sw-git-rebase-onto-range-calc": [
    "feat_cnt",
    "drop_cnt",
    "conflict_est"
  ],
  "sw-git-reflog-recover-pick": [
    "entries_cnt",
    "match_cnt",
    "dangling_ok"
  ],
  "sw-git-release-branch-diverged-check": [
    "rel_only",
    "hotfix_cnt",
    "ported_cnt"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-git-monorepo-pkg-changelog": [
    "commits_cnt",
    "pkgs_cnt",
    "touched_pkgs"
  ],
  "sw-git-monorepo-tag-prefix": [
    "bad_pfx",
    "pkgs_cnt",
    "tagged_pkgs"
  ],
  "sw-git-notice-attribution-gen": [
    "deps"
  ],
  "sw-git-numstat-hotspot-matrix": [
    "files_cnt",
    "hot_files",
    "max_churn"
  ],
  "sw-git-octopus-merge-audit": [
    "commits_cnt",
    "octopus_cnt",
    "roots_cnt"
  ],
  "sw-git-patch-apply-offset-audit": [
    "hunks",
    "target_lines"
  ],
  "sw-git-patch-pii-redact": [
    "patch_lines"
  ],
  "sw-git-pr-auto-merge-gate": [
    "approvals",
    "ci_green",
    "has_conflict",
    "min_app"
  ],
  "sw-git-pr-binary-lockfile-split": [
    "bin_files",
    "lock_lines",
    "total_lines"
  ],
  "sw-git-pr-cherrypick-label-sync": [
    "backported_prs",
    "labeled_prs"
  ],
  "sw-git-pr-revert-chain": [
    "clean_rev",
    "commits_cnt",
    "dep_prs"
  ],
  "sw-git-pr-review-comment-triage": [
    "blockers",
    "nits",
    "resolved",
    "threads_cnt"
  ],
  "sw-git-pr-reviewer-assign": [
    "cand_cnt",
    "ooo_cnt",
    "req_revs"
  ],
  "sw-git-pr-risk-router": [
    "diff_lines",
    "high_blast"
  ],
  "sw-git-pr-template-check": [
    "pr_body",
    "req_headings"
  ],
  "sw-git-prepush-branch-guard": [
    "del_ref",
    "force_push",
    "protected"
  ],
  "sw-git-range-diff-map": [
    "new_series",
    "old_series"
  ],
  "sw-git-rebase-onto-range-calc": [
    "conflict_est",
    "drop_cnt",
    "feat_cnt"
  ],
  "sw-git-reflog-recover-pick": [
    "dangling_ok",
    "entries_cnt",
    "match_cnt"
  ],
  "sw-git-release-branch-diverged-check": [
    "hotfix_cnt",
    "ported_cnt",
    "rel_only"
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
        "pkg_chg": "sw-git-monorepo-pkg-changelog",
        "tag_pfx": "sw-git-monorepo-tag-prefix",
        "ntc_gen": "sw-git-notice-attribution-gen",
        "hot_mat": "sw-git-numstat-hotspot-matrix",
        "oct_mrg": "sw-git-octopus-merge-audit",
    }

    def fn_check_pchg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pkgs_cnt"], 1, 500)
        t = u.int_in(d["touched_pkgs"], 0, 500)
        c = u.int_in(d["commits_cnt"], 0, 5000)
        if any(x is None for x in (p, t, c)) or t > p:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "untouched": p - t,
            "changelogs_due": t,
            "has_updates": (t >= 1) and (c >= 1),
        }

    def fn_check_tpfx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pkgs_cnt"], 1, 500)
        t = u.int_in(d["tagged_pkgs"], 0, 500)
        b = u.int_in(d["bad_pfx"], 0, 500)
        if any(x is None for x in (p, t, b)) or t > p:
            return u.inv(tid, "bad_input")
        rem = p - t
        return {
            "task_id": tid,
            "status": "valid",
            "untagged": rem,
            "tags_clean": rem == 0 and b == 0,
        }

    def fn_check_ntc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["deps"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        recs = [x.strip() for x in txt.strip().split(";") if x.strip()]
        if len(recs) < 1 or len(recs) > 30:
            return u.inv(tid, "bad_input")
        req_lic = ("Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause", "MPL-2.0")
        pkgs = {}
        for rec in recs:
            cols = [c.strip() for c in rec.split("|")]
            if len(cols) != 4 or not cols[0] or not cols[1] or not cols[2]:
                return u.inv(tid, "bad_input")
            pkgs[(cols[0], cols[1])] = (cols[2], cols[3])
        lines = []
        mc = 0
        for k in sorted(pkgs.keys()):
            lic, cp = pkgs[k]
            if lic in req_lic:
                if not cp:
                    mc += 1
                lines.append(k[0] + " " + k[1] + " (" + lic + ") - " + (cp if cp else "MISSING"))
        out = {
            "task_id": tid,
            "status": "valid",
            "deps_n": len(pkgs),
            "notice_entries": len(lines),
            "miss_copy_n": mc,
            "notice_complete": mc == 0,
            "notice_text": "\n".join(lines),
        }
        return out

    def fn_check_hot(tid, d, u):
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
        f = u.int_in(d["files_cnt"], 1, 100000)
        h = u.int_in(d["hot_files"], 0, 100000)
        m = u.int_in(d["max_churn"], 0, 1000000)
        if any(x is None for x in (f, h, m)) or h > f:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "hot_bps": rhe(h * 10000, f),
            "refactor_alert": (h > 4) or (m >= 2000),
        }

    def fn_check_oct(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["commits_cnt"], 1, 100000)
        o = u.int_in(d["octopus_cnt"], 0, 100000)
        r = u.int_in(d["roots_cnt"], 1, 100)
        if any(x is None for x in (c, o, r)) or (o + r) > c:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "has_octopus": o >= 1,
            "multi_root": r >= 2,
            "simple_dag": (o == 0) and (r == 1),
        }

    CHECK_FNS = {
        "sw-git-monorepo-pkg-changelog": fn_check_pchg,
        "sw-git-monorepo-tag-prefix": fn_check_tpfx,
        "sw-git-notice-attribution-gen": fn_check_ntc,
        "sw-git-numstat-hotspot-matrix": fn_check_hot,
        "sw-git-octopus-merge-audit": fn_check_oct,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "pat_off": "sw-git-patch-apply-offset-audit",
        "pat_pii": "sw-git-patch-pii-redact",
        "pr_amrg": "sw-git-pr-auto-merge-gate",
        "pr_bin": "sw-git-pr-binary-lockfile-split",
        "pr_bkp": "sw-git-pr-cherrypick-label-sync",
    }

    def fn_check_poff(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        tr = d["target_lines"]
        hr = d["hunks"]
        for s in (tr, hr):
            if type(s) is not str:
                return u.inv(tid, "bad_input")
            for ch in s:
                if ord(ch) < 32 or ord(ch) >= 127:
                    return u.inv(tid, "bad_input")
        tgt = [x.strip() for x in tr.split("|") if x.strip()]
        hks = [x.strip() for x in hr.strip().split(";") if x.strip()]
        if len(tgt) < 1 or len(tgt) > 50 or len(hks) < 1 or len(hks) > 20:
            return u.inv(tid, "bad_input")
        mo = 0
        fz = 0
        un = 0
        for hk in hks:
            p = hk.find("|")
            if p == -1 or hk.count("|") != 1:
                return u.inv(tid, "bad_input")
            s_idx = hk[:p].strip()
            if not u.digits(s_idx) or int(s_idx) < 1:
                return u.inv(tid, "bad_input")
            want = int(s_idx) - 1
            pat = [x.strip() for x in hk[p + 1:].split(",") if x.strip()]
            if not pat:
                return u.inv(tid, "bad_input")
            k = len(pat)
            hits = [i for i in range(len(tgt) - k + 1) if tgt[i:i + k] == pat]
            if hits:
                best = min(abs(i - want) for i in hits)
                mo = max(mo, best)
            elif k >= 3:
                mid = pat[1:-1]
                mk = len(mid)
                fhits = [i - 1 for i in range(1, len(tgt) - mk) if tgt[i:i + mk] == mid]
                if fhits:
                    mo = max(mo, min(abs(i - want) for i in fhits))
                    fz += 1
                else:
                    un += 1
            else:
                un += 1
        out = {
            "task_id": tid,
            "status": "valid",
            "hunks_n": len(hks),
            "max_off": mo,
            "fuzz_n": fz,
            "unmatched_n": un,
            "exact_apply": (mo == 0) and (fz == 0) and (un == 0),
            "safe_apply": (fz == 0) and (un == 0) and (mo <= 50),
        }
        return out

    def fn_check_ppii(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["patch_lines"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.strip().split(";") if x.strip()]
        if len(rows) < 1 or len(rows) > 30:
            return u.inv(tid, "bad_input")
        sufs = (".internal", ".corp", ".local", ".lan", ".intranet")
        eh = 0
        hh = 0
        out_rows = []
        for r in rows:
            words = r.split(" ")
            new_w = []
            for w in words:
                cl = w.lower().strip("<>()[]'\",")
                if "@" in cl and any(cl.endswith(sf) for sf in sufs):
                    eh += 1
                    new_w.append("<REDACTED_EMAIL>")
                    continue
                hit = any(cl.endswith(sf) or (sf + "/") in cl or (sf + ":") in cl for sf in sufs)
                if not hit:
                    for seg in cl.replace("/", " ").replace(":", " ").replace("=", " ").split():
                        octs = seg.split(".")
                        if len(octs) == 4 and all(u.digits(o) and int(o) <= 255 for o in octs):
                            if octs[0] == "10" or (octs[0] == "192" and octs[1] == "168"):
                                hit = True
                                break
                if hit:
                    hh += 1
                    new_w.append("<REDACTED_HOST>")
                else:
                    new_w.append(w)
            out_rows.append(" ".join(new_w))
        tot = eh + hh
        out = {
            "task_id": tid,
            "status": "valid",
            "lines_n": len(rows),
            "email_hits": eh,
            "host_hits": hh,
            "pii_hits": tot,
            "pub_safe": tot == 0,
            "scrubbed_patch": "; ".join(out_rows),
        }
        return out

    def fn_check_amrg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = d["ci_green"]
        a = u.int_in(d["approvals"], 0, 20)
        m = u.int_in(d["min_app"], 0, 20)
        cf = d["has_conflict"]
        if not isinstance(g, bool) or a is None or m is None or not isinstance(cf, bool):
            return u.inv(tid, "bad_input")
        rem = m - a if m > a else 0
        return {
            "task_id": tid,
            "status": "valid",
            "auto_merge": g and (rem == 0) and (not cf),
            "need_approvals": rem,
        }

    def fn_check_pbin(tid, d, u):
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
        t = u.int_in(d["total_lines"], 1, 1000000)
        l = u.int_in(d["lock_lines"], 0, 1000000)
        b = u.int_in(d["bin_files"], 0, 500)
        if any(x is None for x in (t, l, b)) or l > t:
            return u.inv(tid, "bad_input")
        cd = t - l
        return {
            "task_id": tid,
            "status": "valid",
            "code_lines": cd,
            "code_bps": rhe(cd * 10000, t),
            "has_binary": b >= 1,
        }

    def fn_check_bkp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["labeled_prs"], 1, 2000)
        b = u.int_in(d["backported_prs"], 0, 2000)
        if l is None or b is None or b > l:
            return u.inv(tid, "bad_input")
        rem = l - b
        return {
            "task_id": tid,
            "status": "valid",
            "pending_prs": rem,
            "synced": rem == 0,
        }

    CHECK_FNS = {
        "sw-git-patch-apply-offset-audit": fn_check_poff,
        "sw-git-patch-pii-redact": fn_check_ppii,
        "sw-git-pr-auto-merge-gate": fn_check_amrg,
        "sw-git-pr-binary-lockfile-split": fn_check_pbin,
        "sw-git-pr-cherrypick-label-sync": fn_check_bkp,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "pr_rev": "sw-git-pr-revert-chain",
        "pr_cmt": "sw-git-pr-review-comment-triage",
        "pr_asg": "sw-git-pr-reviewer-assign",
        "pr_rsk": "sw-git-pr-risk-router",
        "pr_tpl": "sw-git-pr-template-check",
    }

    def fn_check_prev(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["commits_cnt"], 1, 200)
        p = u.int_in(d["dep_prs"], 0, 50)
        r = d["clean_rev"]
        if c is None or p is None or not isinstance(r, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "revert_steps": c + p,
            "safe_auto": r and p == 0,
        }

    def fn_check_pcmt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["threads_cnt"], 0, 500)
        b = u.int_in(d["blockers"], 0, 500)
        n = u.int_in(d["nits"], 0, 500)
        r = u.int_in(d["resolved"], 0, 500)
        if any(x is None for x in (t, b, n, r)) or (b + n) > t or r > t:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "open_threads": t - r,
            "merge_blocked": b >= 1,
        }

    def fn_check_pasg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cand_cnt"], 1, 100)
        o = u.int_in(d["ooo_cnt"], 0, 100)
        r = u.int_in(d["req_revs"], 1, 10)
        if any(x is None for x in (c, o, r)) or o > c:
            return u.inv(tid, "bad_input")
        av = c - o
        return {
            "task_id": tid,
            "status": "valid",
            "avail_revs": av,
            "assign_ok": av >= r,
        }

    def fn_check_prsk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["diff_lines"], 1, 50000)
        h = d["high_blast"]
        if l is None or not isinstance(h, bool):
            return u.inv(tid, "bad_input")
        t = 3 if (h or l >= 401) else (2 if l >= 101 else 1)
        return {
            "task_id": tid,
            "status": "valid",
            "review_tier": t,
            "auto_ok": t == 1,
        }

    def fn_check_ptpl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        rh = d["req_headings"]
        bd = d["pr_body"]
        for s in (rh, bd):
            if type(s) is not str:
                return u.inv(tid, "bad_input")
            for ch in s:
                if ord(ch) < 32 or ord(ch) >= 127:
                    return u.inv(tid, "bad_input")
        wanted = [x.strip() for x in rh.split("|") if x.strip()]
        lns = [x.strip() for x in bd.split("|") if x.strip()]
        if len(wanted) < 1 or len(wanted) > 15 or len(set(wanted)) != len(wanted) or len(lns) < 1 or len(lns) > 40:
            return u.inv(tid, "bad_input")
        blocks = {}
        head = None
        done_b = 0
        open_b = 0
        for ln in lns:
            if ln[0] == "#":
                head = ln.lstrip("#").strip()
                if head not in blocks:
                    blocks[head] = []
            else:
                low = ln.lower()
                if low.startswith("- [x]"):
                    done_b += 1
                elif low.startswith("- [ ]"):
                    open_b += 1
                if head is not None:
                    blocks[head].append(ln)
        miss_h = []
        emp_h = []
        phs = ("tbd", "todo", "n/a", "none", "...")
        for w in wanted:
            if w not in blocks:
                miss_h.append(w)
            elif not any(x.lower() not in phs for x in blocks[w]):
                emp_h.append(w)
        out = {
            "task_id": tid,
            "status": "valid",
            "req_n": len(wanted),
            "present_n": len(wanted) - len(miss_h),
            "missing_headings": miss_h,
            "empty_headings": emp_h,
            "checked_boxes": done_b,
            "unchecked_boxes": open_b,
            "tpl_pass": (not miss_h) and (not emp_h) and (open_b == 0),
        }
        return out

    CHECK_FNS = {
        "sw-git-pr-revert-chain": fn_check_prev,
        "sw-git-pr-review-comment-triage": fn_check_pcmt,
        "sw-git-pr-reviewer-assign": fn_check_pasg,
        "sw-git-pr-risk-router": fn_check_prsk,
        "sw-git-pr-template-check": fn_check_ptpl,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "pre_psh": "sw-git-prepush-branch-guard",
        "rng_dif": "sw-git-range-diff-map",
        "reb_ont": "sw-git-rebase-onto-range-calc",
        "rfl_rec": "sw-git-reflog-recover-pick",
        "rel_div": "sw-git-release-branch-diverged-check",
    }

    def fn_check_ppsh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p, f, dl = d["protected"], d["force_push"], d["del_ref"]
        if not (isinstance(p, bool) and isinstance(f, bool) and isinstance(dl, bool)):
            return u.inv(tid, "bad_input")
        ok = (not p) or ((not f) and (not dl))
        return {
            "task_id": tid,
            "status": "valid",
            "block_push": not ok,
            "allow_push": ok,
        }

    def fn_check_rdif(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        def load_ser(txt):
            if type(txt) is not str:
                return None
            for ch in txt:
                if ord(ch) < 32 or ord(ch) >= 127:
                    return None
            recs = [x.strip() for x in txt.strip().split(";") if x.strip()]
            if len(recs) < 1 or len(recs) > 20:
                return None
            res = []
            shas = set()
            for rec in recs:
                cs = [c.strip() for c in rec.split("|")]
                if len(cs) != 3 or not cs[0] or not cs[1] or not cs[2] or cs[0] in shas:
                    return None
                shas.add(cs[0])
                res.append(tuple(cs))
            return res
        os_ = load_ser(d["old_series"])
        ns_ = load_ser(d["new_series"])
        if os_ is None or ns_ is None:
            return u.inv(tid, "bad_input")
        taken = [False] * len(ns_)
        eq_n = 0
        rem_o = []
        for _, pid, sub in os_:
            found = -1
            for j in range(len(ns_)):
                if not taken[j] and ns_[j][1] == pid:
                    found = j
                    break
            if found != -1:
                taken[found] = True
                eq_n += 1
            else:
                rem_o.append(sub)
        chg_n = 0
        drp_n = 0
        for sub in rem_o:
            found = -1
            for j in range(len(ns_)):
                if not taken[j] and ns_[j][2] == sub:
                    found = j
                    break
            if found != -1:
                taken[found] = True
                chg_n += 1
            else:
                drp_n += 1
        add_n = sum(1 for t in taken if not t)
        out = {
            "task_id": tid,
            "status": "valid",
            "old_n": len(os_),
            "new_n": len(ns_),
            "exact_n": eq_n,
            "modified_n": chg_n,
            "dropped_n": drp_n,
            "added_n": add_n,
            "parity": (chg_n == 0) and (drp_n == 0) and (add_n == 0),
        }
        return out

    def fn_check_rebo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["feat_cnt"], 1, 500)
        dl = u.int_in(d["drop_cnt"], 0, 500)
        c = u.int_in(d["conflict_est"], 0, 500)
        if any(x is None for x in (f, dl, c)) or dl > f:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "replay_cnt": f - dl,
            "clean_rebase": c == 0,
        }

    def fn_check_rfl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["entries_cnt"], 1, 5000)
        m = u.int_in(d["match_cnt"], 0, 5000)
        dk = d["dangling_ok"]
        if e is None or m is None or m > e or not isinstance(dk, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "recoverable": (m > 0) and dk,
            "ambiguous": m >= 2,
        }

    def fn_check_rdiv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rel_only"], 0, 500)
        h = u.int_in(d["hotfix_cnt"], 0, 500)
        p = u.int_in(d["ported_cnt"], 0, 500)
        if any(x is None for x in (r, h, p)) or h > r or p > h:
            return u.inv(tid, "bad_input")
        rem = h - p
        return {
            "task_id": tid,
            "status": "valid",
            "unported_hotfix": rem,
            "forward_synced": rem == 0,
        }

    CHECK_FNS = {
        "sw-git-prepush-branch-guard": fn_check_ppsh,
        "sw-git-range-diff-map": fn_check_rdif,
        "sw-git-rebase-onto-range-calc": fn_check_rebo,
        "sw-git-reflog-recover-pick": fn_check_rfl,
        "sw-git-release-branch-diverged-check": fn_check_rdiv,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Monorepo commit paths + package dirs to per-package changelog diff": "sw-git-monorepo-pkg-changelog",
  "Multi-package monorepo tag list to per-package latest SemVer table": "sw-git-monorepo-tag-prefix",
  "Lockfile dependency licenses + copyright strings to clean NOTICE file": "sw-git-notice-attribution-gen",
  "git log --numstat history dump to file churn & coupling hotspot JSON": "sw-git-numstat-hotspot-matrix",
  "git rev-list --parents history to octopus & root-commit topology JSON": "sw-git-octopus-merge-audit",
  "Patch file + target source lines to hunk offset & fuzz-match table": "sw-git-patch-apply-offset-audit",
  "Public git patch series to internal email/hostname scrubbing check": "sw-git-patch-pii-redact",
  "PR check statuses, reviews & conflict flags to auto-merge verdict JSON": "sw-git-pr-auto-merge-gate",
  "PR numstat diff to hand-authored code vs lockfile/binary churn breakdown": "sw-git-pr-binary-lockfile-split",
  "Backport labels on merged PRs vs release branches to pending backport list": "sw-git-pr-cherrypick-label-sync",
  "Merged PR commit list + target feature to safe reverse-order revert plan": "sw-git-pr-revert-chain",
  "PR inline review threads JSON to unresolved blocker vs nit checklist": "sw-git-pr-review-comment-triage",
  "Changed files + CODEOWNERS + OOO calendar to balanced reviewer pick": "sw-git-pr-reviewer-assign",
  "PR diff stat & touched paths to automated review-tier routing JSON": "sw-git-pr-risk-router",
  "PR body Markdown + required template headings to completion audit JSON": "sw-git-pr-template-check",
  "Pre-push hook stdin ref updates + protected rules to block/allow JSON": "sw-git-prepush-branch-guard",
  "Two git branch patch series to matched commit range-diff JSON": "sw-git-range-diff-map",
  "Old base SHA, new base SHA & feature commits to rebase --onto script": "sw-git-rebase-onto-range-calc",
  "git reflog dump + lost file/message clues to candidate recovery SHA list": "sw-git-reflog-recover-pick",
  "Release branch vs main commit lists to unmerged hotfix forward-port list": "sw-git-release-branch-diverged-check"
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
