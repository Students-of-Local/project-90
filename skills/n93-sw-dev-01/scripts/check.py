#!/usr/bin/env python3
"""Independent checker for n93-sw-dev-01."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'git commit dag + good/bad/skip refs to optimal bisect step commit': 'sw-git-bisect-dag-midpoint', 'codeowners rules + file inventory to shadowed & unowned-path audit': 'sw-git-codeowners-shadow-audit', 'stacked pr branch graph + base refs to topological rebase sequence': 'sw-git-stacked-pr-rebase-order', 'monorepo prefix paths + commit log to git subtree split manifest': 'sw-git-subtree-split-plan', '.gitattributes lfs globs + git ls-files to un-lfs binary drift json': 'sw-git-lfs-drift-audit', 'repo linters & staged file globs to valid lefthook.yml hook config': 'sw-git-hooks-lefthook-gen', 'commit-message regex policy to passing & failing hook test fixtures': 'sw-git-commit-msg-hook-test', 'target monorepo service + dep closure to sparse-checkout cone paths': 'sw-git-sparse-checkout-cone', 'pending .changeset/*.md files + package graph to semver bump matrix': 'sw-git-changesets-semver-rollup', 'mbox / git format-patch series to header, diffstat & line-count audit': 'sw-git-format-patch-verify', 'queued pr modified-file sets to parallel-safe batch partition plan': 'sw-git-merge-queue-conflict-check', 'git log --show-signature output to unsigned & untrusted commit report': 'sw-git-gpg-sig-audit', 'workflow yaml job names vs branch-protection json to stale-check diff': 'sw-git-github-ruleset-drift', 'release binary archive inventory + digests to signed sha256sums pack': 'sw-git-release-sha256-manifest', 'repo source file list + header snippets to missing spdx-license report': 'sw-git-spdx-header-audit', 'git for-each-ref branch dump + merged prs to safe branch-prune plan': 'sw-git-stale-branch-cleanup', 'changelog.md text to keep-a-changelog date, heading & semver lint': 'sw-git-changelog-order-lint', 'recent commit log + allowed scopes list to non-conforming scope report': 'sw-git-conv-scope-lint', 'fork vs upstream git rev-list ahead/behind log to safe sync runbook': 'sw-git-fork-sync-plan', 'unified git diff text to trailing-whitespace & conflict-marker audit': 'sw-git-diff-check-gate'}
_HEAD_RX = re.compile(r"^(?:(?:Subject|Ticket|Work Request):\s*|Memo\s*-\s*)(.+?)\s*$", re.IGNORECASE)
_BUL_RX = re.compile(r"^-\s*([a-z][a-z0-9_]*):\s*(.*?)\s*$")
_INT_RX = re.compile(r"^-?[0-9]+$")


def _ok_i(v: Any) -> bool:
    return type(v) is int

def _ctrl_hit(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _ctrl_hit(v)

def _err(tid: str) -> dict[str, Any]:
    out = {"status": "invalid", "error": "bad_input", "task_id": tid}
    return out

def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    out = {"missing": sorted(missing), "status": "needs_more_data", "task_id": tid}
    return out

def _to_int(s: str) -> int | None:
    neg = s.startswith("-")
    dg = s[1:] if neg else s
    if len(dg) == 0:
        return None
    for ch in dg:
        if ch < "0" or ch > "9":
            return None
    val = int(dg)
    return -val if neg else val

def _items(raw: str) -> list[str] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    return parts

def _tbl(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _cycle_found(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    st: dict[str, int] = {}
    for start in nodes:
        if st.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        st[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = st.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    st[v] = 1
                    stack.append((v, 0))
            else:
                st[u] = 2
                stack.pop()
    return False


def _v_bisect(f: dict[str, Any]) -> dict[str, Any]:
    commits, lo, hi = f["commit_cnt"], f["good_idx"], f["bad_idx"]
    if not bool(_ok_i(commits) and commits >= 2 and _ok_i(lo) and _ok_i(hi) and 0 <= lo < hi < commits): return _err("sw-git-bisect-dag-midpoint")
    return {"task_id": "sw-git-bisect-dag-midpoint", "status": "valid", "mid_idx": (lo + hi) // 2, "remaining": hi - lo - 1}

def _v_codeowners(f: dict[str, Any]) -> dict[str, Any]:
    files_n, owned_n, shadow_n = f["file_cnt"], f["owned_cnt"], f["shadowed_cnt"]
    if not bool(_ok_i(files_n) and files_n >= 0 and _ok_i(owned_n) and 0 <= owned_n <= files_n and _ok_i(shadow_n) and shadow_n >= 0): return _err("sw-git-codeowners-shadow-audit")
    return {"task_id": "sw-git-codeowners-shadow-audit", "status": "valid", "unowned": files_n - owned_n, "has_shadow": shadow_n > 0}

def _v_stack(f: dict[str, Any]) -> dict[str, Any]:
    edges = f["edges"]
    if not _ok_s(edges): return _err("sw-git-stacked-pr-rebase-order")
    rs = _tbl(edges, ":", 2)
    if rs is None: return _err("sw-git-stacked-pr-rebase-order")
    cyc = _cycle_found(rs)
    return {"task_id": "sw-git-stacked-pr-rebase-order", "status": "valid", "has_cycle": cyc, "edge_cnt": len(rs)}

def _v_subtree(f: dict[str, Any]) -> dict[str, Any]:
    prefixes = f["prefixes"]
    if not _ok_s(prefixes): return _err("sw-git-subtree-split-plan")
    ps = _items(prefixes)
    if ps is None: return _err("sw-git-subtree-split-plan")
    return {"task_id": "sw-git-subtree-split-plan", "status": "valid", "split_cnt": len(ps), "first": ps[0]}

def _v_lfs(f: dict[str, Any]) -> dict[str, Any]:
    tracked, lfs_ok = f["binary_cnt"], f["lfs_cnt"]
    if not bool(_ok_i(tracked) and tracked >= 0 and _ok_i(lfs_ok) and 0 <= lfs_ok <= tracked): return _err("sw-git-lfs-drift-audit")
    return {"task_id": "sw-git-lfs-drift-audit", "status": "valid", "drift_cnt": tracked - lfs_ok, "clean": tracked == lfs_ok}

def _v_lefthook(f: dict[str, Any]) -> dict[str, Any]:
    jobs, parallel = f["job_cnt"], f["parallel"]
    if not bool(_ok_i(jobs) and jobs >= 1 and type(parallel) is bool): return _err("sw-git-hooks-lefthook-gen")
    return {"task_id": "sw-git-hooks-lefthook-gen", "status": "valid", "job_cnt": jobs, "parallel": parallel}

def _v_commitmsg(f: dict[str, Any]) -> dict[str, Any]:
    hdr = f["commit_subj"]
    if not _ok_s(hdr): return _err("sw-git-commit-msg-hook-test")
    ok = ":" in hdr and hdr.split(":", 1)[0].split("(", 1)[0] in ("feat", "fix", "docs", "chore", "refactor", "test") and len(hdr) <= 72
    return {"task_id": "sw-git-commit-msg-hook-test", "status": "valid", "valid_msg": ok, "length": len(hdr)}

def _v_sparse(f: dict[str, Any]) -> dict[str, Any]:
    svc, deps = f["service"], f["dep_cnt"]
    if not bool(_ok_s(svc) and _ok_i(deps) and deps >= 0): return _err("sw-git-sparse-checkout-cone")
    return {"task_id": "sw-git-sparse-checkout-cone", "status": "valid", "cone_paths": 1 + deps, "service": svc}

def _v_changeset(f: dict[str, Any]) -> dict[str, Any]:
    bumps = f["bumps"]
    if not _ok_s(bumps): return _err("sw-git-changesets-semver-rollup")
    bs = _items(bumps)
    if bs is None: return _err("sw-git-changesets-semver-rollup")
    rank = {"patch": 1, "minor": 2, "major": 3}
    top = "patch"
    for b in bs:
        bl = b.lower()
        if bl not in rank: return _err("sw-git-changesets-semver-rollup")
        if rank[bl] > rank[top]: top = bl
    return {"task_id": "sw-git-changesets-semver-rollup", "status": "valid", "rollup_bump": top}

def _v_patch(f: dict[str, Any]) -> dict[str, Any]:
    patches, max_lines = f["patch_cnt"], f["max_lines"]
    if not bool(_ok_i(patches) and patches >= 1 and _ok_i(max_lines) and max_lines >= 0): return _err("sw-git-format-patch-verify")
    return {"task_id": "sw-git-format-patch-verify", "status": "valid", "over_limit": max_lines > 400, "patch_cnt": patches}

def _v_mergeq(f: dict[str, Any]) -> dict[str, Any]:
    pr_a, pr_b = f["files_a"], f["files_b"]
    if not bool(_ok_s(pr_a) and _ok_s(pr_b)): return _err("sw-git-merge-queue-conflict-check")
    la, lb = _items(pr_a), _items(pr_b)
    if la is None or lb is None: return _err("sw-git-merge-queue-conflict-check")
    ov = len(set(la) & set(lb))
    return {"task_id": "sw-git-merge-queue-conflict-check", "status": "valid", "overlap": ov, "parallel_safe": ov == 0}

def _v_gpg(f: dict[str, Any]) -> dict[str, Any]:
    commits, signed = f["commit_cnt"], f["signed_cnt"]
    if not bool(_ok_i(commits) and commits >= 1 and _ok_i(signed) and 0 <= signed <= commits): return _err("sw-git-gpg-sig-audit")
    return {"task_id": "sw-git-gpg-sig-audit", "status": "valid", "unsigned": commits - signed, "all_signed": signed == commits}

def _v_ruleset(f: dict[str, Any]) -> dict[str, Any]:
    wf_jobs, req_jobs = f["wf_jobs"], f["req_jobs"]
    if not bool(_ok_s(wf_jobs) and _ok_s(req_jobs)): return _err("sw-git-github-ruleset-drift")
    lw, lr = _items(wf_jobs), _items(req_jobs)
    if lw is None or lr is None: return _err("sw-git-github-ruleset-drift")
    stale = sorted(set(lr) - set(lw))
    return {"task_id": "sw-git-github-ruleset-drift", "status": "valid", "stale_cnt": len(stale), "in_sync": len(stale) == 0}

def _v_sha256(f: dict[str, Any]) -> dict[str, Any]:
    artifacts, digests = f["artifact_cnt"], f["digest_cnt"]
    if not bool(_ok_i(artifacts) and artifacts >= 1 and _ok_i(digests) and digests >= 0): return _err("sw-git-release-sha256-manifest")
    return {"task_id": "sw-git-release-sha256-manifest", "status": "valid", "complete": digests == artifacts, "missing": max(0, artifacts - digests)}

def _v_spdxhdr(f: dict[str, Any]) -> dict[str, Any]:
    total, tagged = f["src_cnt"], f["tagged_cnt"]
    if not bool(_ok_i(total) and total >= 0 and _ok_i(tagged) and 0 <= tagged <= total): return _err("sw-git-spdx-header-audit")
    return {"task_id": "sw-git-spdx-header-audit", "status": "valid", "missing_cnt": total - tagged, "compliant": total == tagged}

def _v_stale(f: dict[str, Any]) -> dict[str, Any]:
    age_days, merged = f["age_days"], f["is_merged"]
    if not bool(_ok_i(age_days) and age_days >= 0 and type(merged) is bool): return _err("sw-git-stale-branch-cleanup")
    return {"task_id": "sw-git-stale-branch-cleanup", "status": "valid", "safe_prune": merged and age_days >= 14, "age_days": age_days}

def _v_changelog(f: dict[str, Any]) -> dict[str, Any]:
    sections, dated = f["section_cnt"], f["dated_cnt"]
    if not bool(_ok_i(sections) and sections >= 0 and _ok_i(dated) and 0 <= dated <= sections): return _err("sw-git-changelog-order-lint")
    return {"task_id": "sw-git-changelog-order-lint", "status": "valid", "undated": sections - dated, "valid_log": sections == dated}

def _v_scope(f: dict[str, Any]) -> dict[str, Any]:
    scope, allowed = f["scope"], f["allowed"]
    if not bool(_ok_s(scope) and _ok_s(allowed)): return _err("sw-git-conv-scope-lint")
    la = _items(allowed)
    if la is None: return _err("sw-git-conv-scope-lint")
    return {"task_id": "sw-git-conv-scope-lint", "status": "valid", "ok": scope in la, "scope": scope}

def _v_forks(f: dict[str, Any]) -> dict[str, Any]:
    ahead, behind = f["ahead"], f["behind"]
    if not bool(_ok_i(ahead) and ahead >= 0 and _ok_i(behind) and behind >= 0): return _err("sw-git-fork-sync-plan")
    act = "none" if (ahead == 0 and behind == 0) else ("ff_only" if ahead == 0 else ("push_only" if behind == 0 else "rebase"))
    return {"task_id": "sw-git-fork-sync-plan", "status": "valid", "action": act}

def _v_diffchk(f: dict[str, Any]) -> dict[str, Any]:
    ws_hits, conflict_hits = f["ws_hits"], f["conflict_hits"]
    if not bool(_ok_i(ws_hits) and ws_hits >= 0 and _ok_i(conflict_hits) and conflict_hits >= 0): return _err("sw-git-diff-check-gate")
    return {"task_id": "sw-git-diff-check-gate", "status": "valid", "gate_pass": ws_hits == 0 and conflict_hits == 0, "issues": ws_hits + conflict_hits}


DISPATCH = {
    "sw-git-bisect-dag-midpoint": (("bad_idx", "commit_cnt", "good_idx"), _v_bisect),
    "sw-git-codeowners-shadow-audit": (("file_cnt", "owned_cnt", "shadowed_cnt"), _v_codeowners),
    "sw-git-stacked-pr-rebase-order": (("edges",), _v_stack),
    "sw-git-subtree-split-plan": (("prefixes",), _v_subtree),
    "sw-git-lfs-drift-audit": (("binary_cnt", "lfs_cnt"), _v_lfs),
    "sw-git-hooks-lefthook-gen": (("job_cnt", "parallel"), _v_lefthook),
    "sw-git-commit-msg-hook-test": (("commit_subj",), _v_commitmsg),
    "sw-git-sparse-checkout-cone": (("dep_cnt", "service"), _v_sparse),
    "sw-git-changesets-semver-rollup": (("bumps",), _v_changeset),
    "sw-git-format-patch-verify": (("max_lines", "patch_cnt"), _v_patch),
    "sw-git-merge-queue-conflict-check": (("files_a", "files_b"), _v_mergeq),
    "sw-git-gpg-sig-audit": (("commit_cnt", "signed_cnt"), _v_gpg),
    "sw-git-github-ruleset-drift": (("req_jobs", "wf_jobs"), _v_ruleset),
    "sw-git-release-sha256-manifest": (("artifact_cnt", "digest_cnt"), _v_sha256),
    "sw-git-spdx-header-audit": (("src_cnt", "tagged_cnt"), _v_spdxhdr),
    "sw-git-stale-branch-cleanup": (("age_days", "is_merged"), _v_stale),
    "sw-git-changelog-order-lint": (("dated_cnt", "section_cnt"), _v_changelog),
    "sw-git-conv-scope-lint": (("allowed", "scope"), _v_scope),
    "sw-git-fork-sync-plan": (("ahead", "behind"), _v_forks),
    "sw-git-diff-check-gate": (("conflict_hits", "ws_hits"), _v_diffchk),
}

def _eval_wf(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in DISPATCH:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = DISPATCH[wf]
    for k in tuple(fields.keys()):
        if k not in req:
            return _err(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return fn(fields)

def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b

def _extract_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf = None
    header_seen = False
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        s = line.strip()
        if not header_seen:
            m = _HEAD_RX.match(s)
            if m:
                header_seen = True
                wf = TITLE_INDEX.get(m.group(1).strip().lower())
            continue
        mb = _BUL_RX.match(s)
        if mb:
            k, rv = mb.group(1), mb.group(2)
            if rv in ("true", "false"):
                fields[k] = (rv == "true")
            elif _INT_RX.match(rv):
                fields[k] = int(rv)
            elif len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                fields[k] = rv[1:-1]
            else:
                fields[k] = rv
    return wf, fields

def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if wf != wf_exp:
            return ["FIX: workflow disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        if not bullets and fields:
            return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key(s). Emit ONLY: [{pkeys}] with exact JSON types."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        want = _eval_wf(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]

def check_grade(case_or_input: Any, output_text: str) -> list[str]:
    rt_errs = check_runtime(case_or_input, output_text)
    if rt_errs:
        return rt_errs
    try:
        obj = json.loads(output_text.strip())
    except Exception:
        return ["FIX: output is not valid JSON."]
    exp = case_or_input.get("expected") if isinstance(case_or_input, dict) else None
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if type(obj) is dict and set(obj.keys()) == {"workflow", "fields"} and type(obj.get("workflow")) is str and type(obj.get("fields")) is dict:
        return [] if _eq_strict(_eval_wf(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("runtime", "grade"):
        print("FIX: specify runtime or grade", file=sys.stderr)
        return 1
    mode = args[0]
    cp = Path(args[args.index("--case") + 1])
    op = Path(args[args.index("--output") + 1])
    case = json.loads(cp.read_text(encoding="utf-8"))
    out = op.read_text(encoding="utf-8")
    errs = check_runtime(case, out) if mode == "runtime" else check_grade(case, out)
    for e in errs:
        print(e)
    return 0 if not errs else 1

if __name__ == "__main__":
    raise SystemExit(main())
