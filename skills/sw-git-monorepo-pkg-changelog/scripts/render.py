#!/usr/bin/env python3
"""Deterministic renderer for sw-git-monorepo-pkg-changelog."""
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

    def fn_render_pchg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["pkgs_cnt"], 1, 500)
        tp = u.int_in(d["touched_pkgs"], 0, 500)
        cc = u.int_in(d["commits_cnt"], 0, 5000)
        if None in (pk, tp, cc) or tp > pk:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "untouched": pk - tp,
            "changelogs_due": tp,
            "has_updates": tp > 0 and cc > 0,
        }

    def fn_render_tpfx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["pkgs_cnt"], 1, 500)
        tg = u.int_in(d["tagged_pkgs"], 0, 500)
        bp = u.int_in(d["bad_pfx"], 0, 500)
        if None in (pk, tg, bp) or tg > pk:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "untagged": pk - tg,
            "tags_clean": (tg == pk) and (bp == 0),
        }

    def fn_render_ntc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["deps"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        attrib_lics = {"Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause", "MPL-2.0"}
        seen = {}
        for r in rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 4 or not ps[0] or not ps[1] or not ps[2]:
                return u.inv(tid, "bad_input")
            seen[(ps[0], ps[1])] = (ps[2], ps[3])
        entries = []
        miss_copy = 0
        for (pkg, ver), (lic, cpy) in sorted(seen.items()):
            if lic in attrib_lics:
                if not cpy:
                    miss_copy += 1
                entries.append(f"{pkg} {ver} ({lic}) - {cpy or 'MISSING'}")
        res = {
            "task_id": tid,
            "status": "valid",
            "deps_n": len(seen),
            "notice_entries": len(entries),
            "miss_copy_n": miss_copy,
            "notice_complete": miss_copy == 0,
            "notice_text": "\n".join(entries),
        }
        return res

    def fn_render_hot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["files_cnt"], 1, 100000)
        hf = u.int_in(d["hot_files"], 0, 100000)
        mc = u.int_in(d["max_churn"], 0, 1000000)
        if None in (fc, hf, mc) or hf > fc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "hot_bps": u.div_he(hf * 10000, fc),
            "refactor_alert": (hf >= 5) or (mc >= 2000),
        }

    def fn_render_oct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["commits_cnt"], 1, 100000)
        oc = u.int_in(d["octopus_cnt"], 0, 100000)
        rc = u.int_in(d["roots_cnt"], 1, 100)
        if None in (cc, oc, rc) or oc + rc > cc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "has_octopus": oc > 0,
            "multi_root": rc > 1,
            "simple_dag": (oc == 0) and (rc == 1),
        }

    RENDER_FNS = {
        "sw-git-monorepo-pkg-changelog": fn_render_pchg,
        "sw-git-monorepo-tag-prefix": fn_render_tpfx,
        "sw-git-notice-attribution-gen": fn_render_ntc,
        "sw-git-numstat-hotspot-matrix": fn_render_hot,
        "sw-git-octopus-merge-audit": fn_render_oct,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "pat_off": "sw-git-patch-apply-offset-audit",
        "pat_pii": "sw-git-patch-pii-redact",
        "pr_amrg": "sw-git-pr-auto-merge-gate",
        "pr_bin": "sw-git-pr-binary-lockfile-split",
        "pr_bkp": "sw-git-pr-cherrypick-label-sync",
    }

    def fn_render_poff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        t_raw = d["target_lines"]
        h_raw = d["hunks"]
        for s in (t_raw, h_raw):
            if type(s) is not str or not s.isascii() or "\n" in s or "\r" in s or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
        tlines = [x.strip() for x in t_raw.split("|") if x.strip()]
        hlist = [x.strip() for x in h_raw.strip().split(";") if x.strip()]
        if not (1 <= len(tlines) <= 50) or not (1 <= len(hlist) <= 20):
            return u.inv(tid, "bad_input")
        max_off = 0
        fuzz_n = 0
        unmatched = 0
        n_t = len(tlines)
        for h in hlist:
            ps = h.split("|")
            if len(ps) != 2 or not u.digits(ps[0].strip()):
                return u.inv(tid, "bad_input")
            exp_pos = int(ps[0].strip()) - 1
            seq = [x.strip() for x in ps[1].split(",") if x.strip()]
            if exp_pos < 0 or not seq:
                return u.inv(tid, "bad_input")
            m = len(seq)
            exact_pos = []
            for idx in range(0, n_t - m + 1):
                if tlines[idx:idx + m] == seq:
                    exact_pos.append(idx)
            if exact_pos:
                best = min(exact_pos, key=lambda p: (abs(p - exp_pos), p))
                off = abs(best - exp_pos)
                if off > max_off:
                    max_off = off
            elif m >= 3:
                inner = seq[1:-1]
                im = len(inner)
                fpos = []
                for idx in range(1, n_t - im):
                    if tlines[idx:idx + im] == inner:
                        fpos.append(idx - 1)
                if fpos:
                    best = min(fpos, key=lambda p: (abs(p - exp_pos), p))
                    off = abs(best - exp_pos)
                    if off > max_off:
                        max_off = off
                    fuzz_n += 1
                else:
                    unmatched += 1
            else:
                unmatched += 1
        res = {
            "task_id": tid,
            "status": "valid",
            "hunks_n": len(hlist),
            "max_off": max_off,
            "fuzz_n": fuzz_n,
            "unmatched_n": unmatched,
            "exact_apply": max_off == 0 and fuzz_n == 0 and unmatched == 0,
            "safe_apply": fuzz_n == 0 and unmatched == 0 and max_off <= 50,
        }
        return res

    def fn_render_ppii(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["patch_lines"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        lines = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(lines) <= 30):
            return u.inv(tid, "bad_input")
        int_tlds = (".internal", ".corp", ".local", ".lan", ".intranet")
        email_hits = 0
        host_hits = 0
        scrubbed = []
        for ln in lines:
            toks = ln.split(" ")
            ntoks = []
            for tok in toks:
                low = tok.lower().strip("<>()[]'\",")
                if "@" in low and any(low.endswith(s) for s in int_tlds):
                    email_hits += 1
                    ntoks.append("<REDACTED_EMAIL>")
                elif any(s in low for s in int_tlds) or "10." in low or "192.168." in low:
                    # verify host/ip hit cleanly
                    is_hit = any(low.endswith(s) or (s + "/") in low or (s + ":") in low for s in int_tlds)
                    if not is_hit:
                        for cand in low.replace("/", " ").replace(":", " ").replace("=", " ").split():
                            ps = cand.split(".")
                            if len(ps) == 4 and all(u.digits(x) and int(x) <= 255 for x in ps):
                                if ps[0] == "10" or (ps[0] == "192" and ps[1] == "168"):
                                    is_hit = True
                                    break
                    if is_hit:
                        host_hits += 1
                        ntoks.append("<REDACTED_HOST>")
                    else:
                        ntoks.append(tok)
                else:
                    ntoks.append(tok)
            scrubbed.append(" ".join(ntoks))
        tot = email_hits + host_hits
        res = {
            "task_id": tid,
            "status": "valid",
            "lines_n": len(lines),
            "email_hits": email_hits,
            "host_hits": host_hits,
            "pii_hits": tot,
            "pub_safe": tot == 0,
            "scrubbed_patch": "; ".join(scrubbed),
        }
        return res

    def fn_render_amrg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cg = d["ci_green"]
        ap = u.int_in(d["approvals"], 0, 20)
        ma = u.int_in(d["min_app"], 0, 20)
        hc = d["has_conflict"]
        if type(cg) is not bool or None in (ap, ma) or type(hc) is not bool:
            return u.inv(tid, "bad_input")
        go = cg and (ap >= ma) and (not hc)
        return {
            "task_id": tid,
            "status": "valid",
            "auto_merge": go,
            "need_approvals": max(0, ma - ap),
        }

    def fn_render_pbin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tl = u.int_in(d["total_lines"], 1, 1000000)
        ll = u.int_in(d["lock_lines"], 0, 1000000)
        bf = u.int_in(d["bin_files"], 0, 500)
        if None in (tl, ll, bf) or ll > tl:
            return u.inv(tid, "bad_input")
        code = tl - ll
        return {
            "task_id": tid,
            "status": "valid",
            "code_lines": code,
            "code_bps": u.div_he(code * 10000, tl),
            "has_binary": bf > 0,
        }

    def fn_render_bkp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lp = u.int_in(d["labeled_prs"], 1, 2000)
        bp = u.int_in(d["backported_prs"], 0, 2000)
        if None in (lp, bp) or bp > lp:
            return u.inv(tid, "bad_input")
        pend = lp - bp
        return {
            "task_id": tid,
            "status": "valid",
            "pending_prs": pend,
            "synced": pend == 0,
        }

    RENDER_FNS = {
        "sw-git-patch-apply-offset-audit": fn_render_poff,
        "sw-git-patch-pii-redact": fn_render_ppii,
        "sw-git-pr-auto-merge-gate": fn_render_amrg,
        "sw-git-pr-binary-lockfile-split": fn_render_pbin,
        "sw-git-pr-cherrypick-label-sync": fn_render_bkp,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "pr_rev": "sw-git-pr-revert-chain",
        "pr_cmt": "sw-git-pr-review-comment-triage",
        "pr_asg": "sw-git-pr-reviewer-assign",
        "pr_rsk": "sw-git-pr-risk-router",
        "pr_tpl": "sw-git-pr-template-check",
    }

    def fn_render_prev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["commits_cnt"], 1, 200)
        dp = u.int_in(d["dep_prs"], 0, 50)
        cr = d["clean_rev"]
        if None in (cc, dp) or type(cr) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "revert_steps": cc + dp,
            "safe_auto": cr and (dp == 0),
        }

    def fn_render_pcmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["threads_cnt"], 0, 500)
        bk = u.int_in(d["blockers"], 0, 500)
        nt = u.int_in(d["nits"], 0, 500)
        rs = u.int_in(d["resolved"], 0, 500)
        if None in (tc, bk, nt, rs) or (bk + nt) > tc or rs > tc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "open_threads": tc - rs,
            "merge_blocked": bk > 0,
        }

    def fn_render_pasg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cc = u.int_in(d["cand_cnt"], 1, 100)
        oc = u.int_in(d["ooo_cnt"], 0, 100)
        rq = u.int_in(d["req_revs"], 1, 10)
        if None in (cc, oc, rq) or oc > cc:
            return u.inv(tid, "bad_input")
        avail = cc - oc
        return {
            "task_id": tid,
            "status": "valid",
            "avail_revs": avail,
            "assign_ok": avail >= rq,
        }

    def fn_render_prsk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dl = u.int_in(d["diff_lines"], 1, 50000)
        hb = d["high_blast"]
        if dl is None or type(hb) is not bool:
            return u.inv(tid, "bad_input")
        tier = 3 if (hb or dl > 400) else (2 if dl > 100 else 1)
        return {
            "task_id": tid,
            "status": "valid",
            "review_tier": tier,
            "auto_ok": tier == 1,
        }

    def fn_render_ptpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        rh_raw = d["req_headings"]
        bd_raw = d["pr_body"]
        for s in (rh_raw, bd_raw):
            if type(s) is not str or not s.isascii() or "\n" in s or "\r" in s or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
        reqs = [x.strip() for x in rh_raw.split("|") if x.strip()]
        lines = [x.strip() for x in bd_raw.split("|") if x.strip()]
        if not (1 <= len(reqs) <= 15) or len(set(reqs)) != len(reqs) or not (1 <= len(lines) <= 40):
            return u.inv(tid, "bad_input")
        secs = {}
        cur = None
        chk = 0
        unchk = 0
        for ln in lines:
            if ln.startswith("#"):
                cur = ln.lstrip("#").strip()
                secs.setdefault(cur, [])
            else:
                if ln.startswith("- [x]") or ln.startswith("- [X]"):
                    chk += 1
                elif ln.startswith("- [ ]"):
                    unchk += 1
                if cur is not None:
                    secs[cur].append(ln)
        missing = []
        empty = []
        placeholders = {"tbd", "todo", "n/a", "none", "..."}
        for h in reqs:
            if h not in secs:
                missing.append(h)
            else:
                meaningful = [x for x in secs[h] if x.lower() not in placeholders]
                if not meaningful:
                    empty.append(h)
        res = {
            "task_id": tid,
            "status": "valid",
            "req_n": len(reqs),
            "present_n": len(reqs) - len(missing),
            "missing_headings": missing,
            "empty_headings": empty,
            "checked_boxes": chk,
            "unchecked_boxes": unchk,
            "tpl_pass": len(missing) == 0 and len(empty) == 0 and unchk == 0,
        }
        return res

    RENDER_FNS = {
        "sw-git-pr-revert-chain": fn_render_prev,
        "sw-git-pr-review-comment-triage": fn_render_pcmt,
        "sw-git-pr-reviewer-assign": fn_render_pasg,
        "sw-git-pr-risk-router": fn_render_prsk,
        "sw-git-pr-template-check": fn_render_ptpl,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "pre_psh": "sw-git-prepush-branch-guard",
        "rng_dif": "sw-git-range-diff-map",
        "reb_ont": "sw-git-rebase-onto-range-calc",
        "rfl_rec": "sw-git-reflog-recover-pick",
        "rel_div": "sw-git-release-branch-diverged-check",
    }

    def fn_render_ppsh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr, fp, dl = d["protected"], d["force_push"], d["del_ref"]
        if any(type(x) is not bool for x in (pr, fp, dl)):
            return u.inv(tid, "bad_input")
        blk = pr and (fp or dl)
        return {
            "task_id": tid,
            "status": "valid",
            "block_push": blk,
            "allow_push": not blk,
        }

    def fn_render_rdif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        def parse_series(raw):
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return None
            if any(ord(c) < 32 or ord(c) == 127 for c in raw):
                return None
            rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
            if not (1 <= len(rows) <= 20):
                return None
            out = []
            seen_sha = set()
            for r in rows:
                ps = [p.strip() for p in r.split("|")]
                if len(ps) != 3 or not all(ps) or ps[0] in seen_sha:
                    return None
                seen_sha.add(ps[0])
                out.append((ps[0], ps[1], ps[2]))
            return out
        old_s = parse_series(d["old_series"])
        new_s = parse_series(d["new_series"])
        if old_s is None or new_s is None:
            return u.inv(tid, "bad_input")
        used_new = set()
        exact_n = 0
        mod_n = 0
        unmatched_old = []
        for i, (_, pid, subj) in enumerate(old_s):
            hit = None
            for j, (_, npid, _) in enumerate(new_s):
                if j not in used_new and npid == pid:
                    hit = j
                    break
            if hit is not None:
                used_new.add(hit)
                exact_n += 1
            else:
                unmatched_old.append((i, subj))
        dropped = 0
        for _, subj in unmatched_old:
            hit = None
            for j, (_, _, nsubj) in enumerate(new_s):
                if j not in used_new and nsubj == subj:
                    hit = j
                    break
            if hit is not None:
                used_new.add(hit)
                mod_n += 1
            else:
                dropped += 1
        added = len(new_s) - len(used_new)
        res = {
            "task_id": tid,
            "status": "valid",
            "old_n": len(old_s),
            "new_n": len(new_s),
            "exact_n": exact_n,
            "modified_n": mod_n,
            "dropped_n": dropped,
            "added_n": added,
            "parity": mod_n == 0 and dropped == 0 and added == 0,
        }
        return res

    def fn_render_rebo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["feat_cnt"], 1, 500)
        dc = u.int_in(d["drop_cnt"], 0, 500)
        ce = u.int_in(d["conflict_est"], 0, 500)
        if None in (fc, dc, ce) or dc > fc:
            return u.inv(tid, "bad_input")
        replay = fc - dc
        return {
            "task_id": tid,
            "status": "valid",
            "replay_cnt": replay,
            "clean_rebase": ce == 0,
        }

    def fn_render_rfl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ec = u.int_in(d["entries_cnt"], 1, 5000)
        mc = u.int_in(d["match_cnt"], 0, 5000)
        dk = d["dangling_ok"]
        if None in (ec, mc) or mc > ec or type(dk) is not bool:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "recoverable": (mc >= 1) and dk,
            "ambiguous": mc > 1,
        }

    def fn_render_rdiv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ro = u.int_in(d["rel_only"], 0, 500)
        hc = u.int_in(d["hotfix_cnt"], 0, 500)
        pc = u.int_in(d["ported_cnt"], 0, 500)
        if None in (ro, hc, pc) or hc > ro or pc > hc:
            return u.inv(tid, "bad_input")
        unp = hc - pc
        return {
            "task_id": tid,
            "status": "valid",
            "unported_hotfix": unp,
            "forward_synced": unp == 0,
        }

    RENDER_FNS = {
        "sw-git-prepush-branch-guard": fn_render_ppsh,
        "sw-git-range-diff-map": fn_render_rdif,
        "sw-git-rebase-onto-range-calc": fn_render_rebo,
        "sw-git-reflog-recover-pick": fn_render_rfl,
        "sw-git-release-branch-diverged-check": fn_render_rdiv,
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
