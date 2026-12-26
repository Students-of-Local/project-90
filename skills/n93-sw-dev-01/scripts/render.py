#!/usr/bin/env python3
"""Deterministic renderer for n93-sw-dev-01."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import Any


def _is_int(v: Any) -> bool:
    return type(v) is int

def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _is_str(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _has_ctrl(v)

def _bad(tid: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": "bad_input"}

def _miss(tid: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

def _as_int(s: str) -> int | None:
    if not s:
        return None
    neg = s[0] == "-"
    body = s[1:] if neg else s
    if not body or not all("0" <= c <= "9" for c in body):
        return None
    return -int(body) if neg else int(body)

def _list(raw: str) -> list[str] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    return parts

def _rows(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [p.strip() for p in raw.split("|")]
    if not parts or any(not p for p in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _has_cycle(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    color: dict[str, int] = {}
    for start in nodes:
        if color.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        color[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = color.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    color[v] = 1
                    stack.append((v, 0))
            else:
                color[u] = 2
                stack.pop()
    return False


def _c_bisect(f: dict[str, Any]) -> dict[str, Any]:
    commits, lo, hi = f["commit_cnt"], f["good_idx"], f["bad_idx"]
    if not (_is_int(commits) and commits >= 2 and _is_int(lo) and _is_int(hi) and 0 <= lo < hi < commits): return _bad("sw-git-bisect-dag-midpoint")
    return {"task_id": "sw-git-bisect-dag-midpoint", "status": "valid", "mid_idx": (lo + hi) // 2, "remaining": hi - lo - 1}

def _c_codeowners(f: dict[str, Any]) -> dict[str, Any]:
    files_n, owned_n, shadow_n = f["file_cnt"], f["owned_cnt"], f["shadowed_cnt"]
    if not (_is_int(files_n) and files_n >= 0 and _is_int(owned_n) and 0 <= owned_n <= files_n and _is_int(shadow_n) and shadow_n >= 0): return _bad("sw-git-codeowners-shadow-audit")
    return {"task_id": "sw-git-codeowners-shadow-audit", "status": "valid", "unowned": files_n - owned_n, "has_shadow": shadow_n > 0}

def _c_stack(f: dict[str, Any]) -> dict[str, Any]:
    edges = f["edges"]
    if not _is_str(edges): return _bad("sw-git-stacked-pr-rebase-order")
    rs = _rows(edges, ":", 2)
    if rs is None: return _bad("sw-git-stacked-pr-rebase-order")
    cyc = _has_cycle(rs)
    return {"task_id": "sw-git-stacked-pr-rebase-order", "status": "valid", "has_cycle": cyc, "edge_cnt": len(rs)}

def _c_subtree(f: dict[str, Any]) -> dict[str, Any]:
    prefixes = f["prefixes"]
    if not _is_str(prefixes): return _bad("sw-git-subtree-split-plan")
    ps = _list(prefixes)
    if ps is None: return _bad("sw-git-subtree-split-plan")
    return {"task_id": "sw-git-subtree-split-plan", "status": "valid", "split_cnt": len(ps), "first": ps[0]}

def _c_lfs(f: dict[str, Any]) -> dict[str, Any]:
    tracked, lfs_ok = f["binary_cnt"], f["lfs_cnt"]
    if not (_is_int(tracked) and tracked >= 0 and _is_int(lfs_ok) and 0 <= lfs_ok <= tracked): return _bad("sw-git-lfs-drift-audit")
    return {"task_id": "sw-git-lfs-drift-audit", "status": "valid", "drift_cnt": tracked - lfs_ok, "clean": tracked == lfs_ok}

def _c_lefthook(f: dict[str, Any]) -> dict[str, Any]:
    jobs, parallel = f["job_cnt"], f["parallel"]
    if not (_is_int(jobs) and jobs >= 1 and type(parallel) is bool): return _bad("sw-git-hooks-lefthook-gen")
    return {"task_id": "sw-git-hooks-lefthook-gen", "status": "valid", "job_cnt": jobs, "parallel": parallel}

def _c_commitmsg(f: dict[str, Any]) -> dict[str, Any]:
    hdr = f["commit_subj"]
    if not _is_str(hdr): return _bad("sw-git-commit-msg-hook-test")
    ok = ":" in hdr and hdr.split(":", 1)[0].split("(", 1)[0] in ("feat", "fix", "docs", "chore", "refactor", "test") and len(hdr) <= 72
    return {"task_id": "sw-git-commit-msg-hook-test", "status": "valid", "valid_msg": ok, "length": len(hdr)}

def _c_sparse(f: dict[str, Any]) -> dict[str, Any]:
    svc, deps = f["service"], f["dep_cnt"]
    if not (_is_str(svc) and _is_int(deps) and deps >= 0): return _bad("sw-git-sparse-checkout-cone")
    return {"task_id": "sw-git-sparse-checkout-cone", "status": "valid", "cone_paths": 1 + deps, "service": svc}

def _c_changeset(f: dict[str, Any]) -> dict[str, Any]:
    bumps = f["bumps"]
    if not _is_str(bumps): return _bad("sw-git-changesets-semver-rollup")
    bs = _list(bumps)
    if bs is None: return _bad("sw-git-changesets-semver-rollup")
    rank = {"patch": 1, "minor": 2, "major": 3}
    top = "patch"
    for b in bs:
        bl = b.lower()
        if bl not in rank: return _bad("sw-git-changesets-semver-rollup")
        if rank[bl] > rank[top]: top = bl
    return {"task_id": "sw-git-changesets-semver-rollup", "status": "valid", "rollup_bump": top}

def _c_patch(f: dict[str, Any]) -> dict[str, Any]:
    patches, max_lines = f["patch_cnt"], f["max_lines"]
    if not (_is_int(patches) and patches >= 1 and _is_int(max_lines) and max_lines >= 0): return _bad("sw-git-format-patch-verify")
    return {"task_id": "sw-git-format-patch-verify", "status": "valid", "over_limit": max_lines > 400, "patch_cnt": patches}

def _c_mergeq(f: dict[str, Any]) -> dict[str, Any]:
    pr_a, pr_b = f["files_a"], f["files_b"]
    if not (_is_str(pr_a) and _is_str(pr_b)): return _bad("sw-git-merge-queue-conflict-check")
    la, lb = _list(pr_a), _list(pr_b)
    if la is None or lb is None: return _bad("sw-git-merge-queue-conflict-check")
    ov = len(set(la) & set(lb))
    return {"task_id": "sw-git-merge-queue-conflict-check", "status": "valid", "overlap": ov, "parallel_safe": ov == 0}

def _c_gpg(f: dict[str, Any]) -> dict[str, Any]:
    commits, signed = f["commit_cnt"], f["signed_cnt"]
    if not (_is_int(commits) and commits >= 1 and _is_int(signed) and 0 <= signed <= commits): return _bad("sw-git-gpg-sig-audit")
    return {"task_id": "sw-git-gpg-sig-audit", "status": "valid", "unsigned": commits - signed, "all_signed": signed == commits}

def _c_ruleset(f: dict[str, Any]) -> dict[str, Any]:
    wf_jobs, req_jobs = f["wf_jobs"], f["req_jobs"]
    if not (_is_str(wf_jobs) and _is_str(req_jobs)): return _bad("sw-git-github-ruleset-drift")
    lw, lr = _list(wf_jobs), _list(req_jobs)
    if lw is None or lr is None: return _bad("sw-git-github-ruleset-drift")
    stale = sorted(set(lr) - set(lw))
    return {"task_id": "sw-git-github-ruleset-drift", "status": "valid", "stale_cnt": len(stale), "in_sync": len(stale) == 0}

def _c_sha256(f: dict[str, Any]) -> dict[str, Any]:
    artifacts, digests = f["artifact_cnt"], f["digest_cnt"]
    if not (_is_int(artifacts) and artifacts >= 1 and _is_int(digests) and digests >= 0): return _bad("sw-git-release-sha256-manifest")
    return {"task_id": "sw-git-release-sha256-manifest", "status": "valid", "complete": digests == artifacts, "missing": max(0, artifacts - digests)}

def _c_spdxhdr(f: dict[str, Any]) -> dict[str, Any]:
    total, tagged = f["src_cnt"], f["tagged_cnt"]
    if not (_is_int(total) and total >= 0 and _is_int(tagged) and 0 <= tagged <= total): return _bad("sw-git-spdx-header-audit")
    return {"task_id": "sw-git-spdx-header-audit", "status": "valid", "missing_cnt": total - tagged, "compliant": total == tagged}

def _c_stale(f: dict[str, Any]) -> dict[str, Any]:
    age_days, merged = f["age_days"], f["is_merged"]
    if not (_is_int(age_days) and age_days >= 0 and type(merged) is bool): return _bad("sw-git-stale-branch-cleanup")
    return {"task_id": "sw-git-stale-branch-cleanup", "status": "valid", "safe_prune": merged and age_days >= 14, "age_days": age_days}

def _c_changelog(f: dict[str, Any]) -> dict[str, Any]:
    sections, dated = f["section_cnt"], f["dated_cnt"]
    if not (_is_int(sections) and sections >= 0 and _is_int(dated) and 0 <= dated <= sections): return _bad("sw-git-changelog-order-lint")
    return {"task_id": "sw-git-changelog-order-lint", "status": "valid", "undated": sections - dated, "valid_log": sections == dated}

def _c_scope(f: dict[str, Any]) -> dict[str, Any]:
    scope, allowed = f["scope"], f["allowed"]
    if not (_is_str(scope) and _is_str(allowed)): return _bad("sw-git-conv-scope-lint")
    la = _list(allowed)
    if la is None: return _bad("sw-git-conv-scope-lint")
    return {"task_id": "sw-git-conv-scope-lint", "status": "valid", "ok": scope in la, "scope": scope}

def _c_forks(f: dict[str, Any]) -> dict[str, Any]:
    ahead, behind = f["ahead"], f["behind"]
    if not (_is_int(ahead) and ahead >= 0 and _is_int(behind) and behind >= 0): return _bad("sw-git-fork-sync-plan")
    act = "none" if (ahead == 0 and behind == 0) else ("ff_only" if ahead == 0 else ("push_only" if behind == 0 else "rebase"))
    return {"task_id": "sw-git-fork-sync-plan", "status": "valid", "action": act}

def _c_diffchk(f: dict[str, Any]) -> dict[str, Any]:
    ws_hits, conflict_hits = f["ws_hits"], f["conflict_hits"]
    if not (_is_int(ws_hits) and ws_hits >= 0 and _is_int(conflict_hits) and conflict_hits >= 0): return _bad("sw-git-diff-check-gate")
    return {"task_id": "sw-git-diff-check-gate", "status": "valid", "gate_pass": ws_hits == 0 and conflict_hits == 0, "issues": ws_hits + conflict_hits}


SPECS = {
    "sw-git-bisect-dag-midpoint": (("bad_idx", "commit_cnt", "good_idx"), _c_bisect),
    "sw-git-codeowners-shadow-audit": (("file_cnt", "owned_cnt", "shadowed_cnt"), _c_codeowners),
    "sw-git-stacked-pr-rebase-order": (("edges",), _c_stack),
    "sw-git-subtree-split-plan": (("prefixes",), _c_subtree),
    "sw-git-lfs-drift-audit": (("binary_cnt", "lfs_cnt"), _c_lfs),
    "sw-git-hooks-lefthook-gen": (("job_cnt", "parallel"), _c_lefthook),
    "sw-git-commit-msg-hook-test": (("commit_subj",), _c_commitmsg),
    "sw-git-sparse-checkout-cone": (("dep_cnt", "service"), _c_sparse),
    "sw-git-changesets-semver-rollup": (("bumps",), _c_changeset),
    "sw-git-format-patch-verify": (("max_lines", "patch_cnt"), _c_patch),
    "sw-git-merge-queue-conflict-check": (("files_a", "files_b"), _c_mergeq),
    "sw-git-gpg-sig-audit": (("commit_cnt", "signed_cnt"), _c_gpg),
    "sw-git-github-ruleset-drift": (("req_jobs", "wf_jobs"), _c_ruleset),
    "sw-git-release-sha256-manifest": (("artifact_cnt", "digest_cnt"), _c_sha256),
    "sw-git-spdx-header-audit": (("src_cnt", "tagged_cnt"), _c_spdxhdr),
    "sw-git-stale-branch-cleanup": (("age_days", "is_merged"), _c_stale),
    "sw-git-changelog-order-lint": (("dated_cnt", "section_cnt"), _c_changelog),
    "sw-git-conv-scope-lint": (("allowed", "scope"), _c_scope),
    "sw-git-fork-sync-plan": (("ahead", "behind"), _c_forks),
    "sw-git-diff-check-gate": (("conflict_hits", "ws_hits"), _c_diffchk),
}

def _compute(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in SPECS:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = SPECS[wf]
    for k in fields:
        if k not in req:
            return _bad(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(fields)


def render_output(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_payload"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in SPECS:
        return {"task_id": str(wf) if wf is not None else "unknown", "status": "invalid", "error": "unknown_workflow"}
    if type(fields) is not dict:
        return _bad(wf)
    return _compute(wf, fields)

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--input" in args:
        idx = args.index("--input")
        if idx + 1 >= len(args):
            print("FIX: missing --input path", file=sys.stderr)
            return 1
        raw = Path(args[idx + 1]).read_text(encoding="utf-8")
    else:
        raw = sys.stdin.read()
    raw = raw.strip()
    if not raw:
        print("FIX: empty input", file=sys.stderr)
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON", file=sys.stderr)
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object", file=sys.stderr)
        return 1
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
