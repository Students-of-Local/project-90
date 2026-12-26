#!/usr/bin/env python3
"""Independent clean-room verifier for n93-sw-dev-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Branch names + commit logs to Jira/Linear/GitHub issue traceability CSV": "sw-git-issue-key-linker",
    "Repo grep hits for TODO/FIXME/HACK to owner, ticket & blame-age CSV": "sw-git-todo-ticket-inventory",
    "PR commits + signed CLA roster CSV to unsigned-contributor block report": "sw-git-cla-dco-roster-check",
    ".git/rr-cache metadata + active branches to stale rerere prune list": "sw-git-rerere-cache-audit",
    "Per-file git blame author line counts to subsystem bus-factor JSON": "sw-git-blame-bus-factor",
    "CI deploy/benchmark metadata JSON + commit SHAs to git notes commands": "sw-git-commit-notes-sync",
    "Lockfile & generated file list to .gitattributes custom merge drivers": "sw-git-merge-driver-config",
    "Developer .gitconfig aliases to shadowed-builtin & force-push lint": "sw-git-config-alias-safety",
    "git fsck --unreachable output to dangling blob/commit/tree triage": "sw-git-fsck-dangling-triage",
    "GitHub repository ruleset JSON to bypass-actor & force-push risk card": "sw-git-ruleset-bypass-audit",
    "Purge target paths + repo object dump to git-filter-repo dry-run plan": "sw-git-filter-repo-dryrun",
    "git fast-import stream text to mark-order & byte-count syntax check": "sw-git-fast-import-lint",
    "Tag timestamps + commit counts to release cadence & lead-time CSV": "sw-git-release-cadence-stats",
    "Commit range messages & footers to Breaking Changes migration section": "sw-git-changelog-breaking-extract",
    "git cherry -v output + backport ticket list to missing-fix manifest": "sw-git-cherrypick-already-applied",
    "Nested .gitmodules tree across sub-repos to acyclic graph & URL audit": "sw-git-submodule-recurse-depth",
    "git diff --stat summary output to normalized per-file churn CSV": "sw-git-diff-stat-csv-export",
    "Commit logs with Co-authored-by trailers to pairing credit rollup JSON": "sw-git-commit-coauthor-stats",
    "Freeze-window commits + approved exception IDs to unauthorized-merge alert": "sw-git-release-freeze-audit",
    "History blob extensions + size stats to git lfs migrate dry-run table": "sw-git-lfs-migrate-preview",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "sw-git-issue-key-linker": ('branches', 'linked'),
    "sw-git-todo-ticket-inventory": ('tag', 'age_days'),
    "sw-git-cla-dco-roster-check": ('authors', 'signed'),
    "sw-git-rerere-cache-audit": ('entries_n', 'stale_n'),
    "sw-git-blame-bus-factor": ('top_pct', 'authors_n'),
    "sw-git-commit-notes-sync": ('sha', 'note_ok'),
    "sw-git-merge-driver-config": ('files', 'driver'),
    "sw-git-config-alias-safety": ('alias', 'force_flag'),
    "sw-git-fsck-dangling-triage": ('blobs', 'commits'),
    "sw-git-ruleset-bypass-audit": ('bypass_n', 'allow_force'),
    "sw-git-filter-repo-dryrun": ('paths', 'size_mb'),
    "sw-git-fast-import-lint": ('marks', 'order_ok'),
    "sw-git-release-cadence-stats": ('tags_n', 'days_span'),
    "sw-git-changelog-breaking-extract": ('commits_n', 'breaking_n'),
    "sw-git-cherrypick-already-applied": ('plus_n', 'minus_n'),
    "sw-git-submodule-recurse-depth": ('root_repo', 'edges'),
    "sw-git-diff-stat-csv-export": ('added', 'deleted'),
    "sw-git-commit-coauthor-stats": ('pair_commits', 'total_commits'),
    "sw-git-release-freeze-audit": ('commits', 'approved'),
    "sw-git-lfs-migrate-preview": ('exts', 'min_mb'),
}


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_int(tok: str, signed: bool = False) -> bool:
    if not tok:
        return False
    seg = tok[1:] if (signed and tok[0] == "-") else tok
    return len(seg) > 0 and all("0" <= c <= "9" for c in seg)


def _str_ok(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in val)


def _tok_pipe(val: Any) -> list[str] | None:
    if not _str_ok(val):
        return None
    arr = [p.strip() for p in val.split("|")]
    return arr if all(arr) else None


def _num_pipe(val: Any, signed: bool = False) -> list[int] | None:
    arr = _tok_pipe(val)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        if not _ascii_int(p, signed):
            return None
        res.append(int(p))
    return res


def _fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def _pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "sw-git-issue-key-linker":
        br, lk = _tok_pipe(f["branches"]), _tok_pipe(f["linked"])
        if not br or lk is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unlinked": len(set(br) - set(lk))}
    if wf == "sw-git-todo-ticket-inventory":
        tg, ag = f["tag"], f["age_days"]
        if tg not in ("TODO", "FIXME", "HACK") or type(ag) is not int or ag < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "tag": tg, "stale": ag > 90}
    if wf == "sw-git-cla-dco-roster-check":
        au, sg = _tok_pipe(f["authors"]), _tok_pipe(f["signed"])
        if not au or sg is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unsigned": len(set(au) - set(sg))}
    if wf == "sw-git-rerere-cache-audit":
        en, st = f["entries_n"], f["stale_n"]
        if type(en) is not int or type(st) is not int or en < 0 or st < 0 or st > en: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "keep_n": en - st}
    if wf == "sw-git-blame-bus-factor":
        tp, an = f["top_pct"], f["authors_n"]
        if type(tp) is not int or type(an) is not int or not (0 <= tp <= 100) or an <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "bus_risk": tp >= 70}
    if wf == "sw-git-commit-notes-sync":
        sh, ok = f["sha"], f["note_ok"]
        if not _str_ok(sh) or type(ok) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sha": sh.strip(), "note_ok": ok}
    if wf == "sw-git-merge-driver-config":
        fs, dr = _tok_pipe(f["files"]), f["driver"]
        if not fs or not _str_ok(dr): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "file_count": len(set(fs)), "driver": dr.strip()}
    if wf == "sw-git-config-alias-safety":
        al, ff = f["alias"], f["force_flag"]
        if not _str_ok(al) or type(ff) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "alias": al.strip(), "risky": ff}
    if wf == "sw-git-fsck-dangling-triage":
        bl, cm = f["blobs"], f["commits"]
        if type(bl) is not int or type(cm) is not int or bl < 0 or cm < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dangling_total": bl + cm}
    if wf == "sw-git-ruleset-bypass-audit":
        bn, af = f["bypass_n"], f["allow_force"]
        if type(bn) is not int or bn < 0 or type(af) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "high_risk": bn > 0 or af}
    if wf == "sw-git-filter-repo-dryrun":
        ps, sz = _tok_pipe(f["paths"]), f["size_mb"]
        if not ps or type(sz) is not int or sz < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "path_count": len(set(ps)), "size_mb": sz}
    if wf == "sw-git-fast-import-lint":
        mk, ok = f["marks"], f["order_ok"]
        if type(mk) is not int or mk < 0 or type(ok) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "marks": mk, "valid_stream": ok}
    if wf == "sw-git-release-cadence-stats":
        tg, dy = f["tags_n"], f["days_span"]
        if type(tg) is not int or type(dy) is not int or tg <= 0 or dy <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "avg_days": dy // tg}
    if wf == "sw-git-changelog-breaking-extract":
        cm, br = f["commits_n"], f["breaking_n"]
        if type(cm) is not int or type(br) is not int or cm < 0 or br < 0 or br > cm: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "has_breaking": br > 0}
    if wf == "sw-git-cherrypick-already-applied":
        pl, mn = f["plus_n"], f["minus_n"]
        if type(pl) is not int or type(mn) is not int or pl < 0 or mn < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_fixes": pl}
    if wf == "sw-git-submodule-recurse-depth":
        rr, es = f["root_repo"], _tok_pipe(f["edges"])
        if not _str_ok(rr) or not es: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "root_repo": rr.strip(), "edge_count": len(es)}
    if wf == "sw-git-diff-stat-csv-export":
        ad, dl = f["added"], f["deleted"]
        if type(ad) is not int or type(dl) is not int or ad < 0 or dl < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "churn": ad + dl}
    if wf == "sw-git-commit-coauthor-stats":
        pc, tc = f["pair_commits"], f["total_commits"]
        if type(pc) is not int or type(tc) is not int or pc < 0 or tc <= 0 or pc > tc: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pair_pct": (pc * 100) // tc}
    if wf == "sw-git-release-freeze-audit":
        cm, ap = _tok_pipe(f["commits"]), _tok_pipe(f["approved"])
        if not cm or ap is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unauth_count": len(set(cm) - set(ap))}
    if wf == "sw-git-lfs-migrate-preview":
        ex, mm = _tok_pipe(f["exts"]), f["min_mb"]
        if not ex or type(mm) is not int or mm <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ext_count": len(set(ex)), "min_mb": mm}
    return _fail_rec(wf)

CHECKERS = {k: _expected for k in REQ_SCHEMA}



def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return _fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return _pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if not header_seen:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    header_seen = True
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
            continue
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if not k or k in bullets:
                return None, {}
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif _ascii_int(rv, signed=True):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _typed_pkeys(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    return ", ".join(
        f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}"
        for pk in sorted(bullets.keys())
    )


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
        return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    pkeys = _typed_pkeys(bullets)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None or slug != wf_exp:
            return ["FIX: workflow must match the memo Subject row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: include explicit input bullet key {k}. Emit ONLY: [{pkeys}]."]
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the memo Subject row."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
        return []
    return ['FIX: output exactly {"workflow":"<slug>","fields":{...}}.']


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
