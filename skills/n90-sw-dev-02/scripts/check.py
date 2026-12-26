#!/usr/bin/env python3
"""Independent clean-room verifier for n90-sw-dev-02 (zero AST duplicates with render.py)."""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX: dict[str, str] = {
    'Latest git tag vs package manifests to release-version mismatch audit': 'sw-git-tag-version-parity',
    'Release range git shortlog + prior tag authors to new-contributor list': 'sw-git-shortlog-thanks-gen',
    'git status --porcelain=v2 output to typed workspace state summary': 'sw-git-status-porcelain-summary',
    'git log --follow --name-status output to file rename history graph': 'sw-git-rename-lineage-map',
    'Feature branch commit messages + PR number to clean squash commit msg': 'sw-git-squash-message-synth',
    '.git/config + .gitmodules remote URLs to SSH/HTTPS & host policy audit': 'sw-git-remote-url-policy-audit',
    '.githooks/ file modes & headers to executable-bit & POSIX shebang check': 'sw-git-hook-perm-shebang-audit',
    'Mainline patch hunks vs release-branch file context to cherry-pick risk': 'sw-git-hotfix-conflict-preflight',
    'git bundle list-heads + base repo refs to offline bundle import audit': 'sw-git-bundle-prereq-verify',
    '.editorconfig + .gitattributes to conflicting EOL/charset rule report': 'sw-git-crlf-editorconfig-sync',
    'git log author & committer timestamps to clock-skew & ordering report': 'sw-git-commit-clock-anomaly',
    'Workspace package manifests to cross-package dependency cycle report': 'sw-git-monorepo-cycle-check',
    '.gitmodules vs .git/config submodule blocks to URL & branch drift JSON': 'sw-git-submodule-url-sync',
    'Android/AOSP repo default.xml + ls-remote SHAs to pinned manifest XML': 'sw-git-repo-manifest-xml-lock',
    '.gitlab-ci.yml rules:changes globs vs repo paths to dead-trigger audit': 'sw-git-gitlab-rules-changes-audit',
    'Target GitHub labels YAML vs live repo labels JSON to sync diff plan': 'sw-git-github-label-sync-plan',
    'git for-each-ref refs/tags dump to lightweight vs signed annotated audit': 'sw-git-annotated-tag-audit',
    'SECURITY.md + active release branches to supported-version matrix lint': 'sw-git-security-md-audit',
    'CITATION.cff + package manifest to synchronized codemeta.json': 'sw-git-codemeta-cff-sync',
    'CI checkout fetch-depth + git describe/blame needs to depth fix JSON': 'sw-git-shallow-graft-check',
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "sw-git-tag-version-parity": ("tag_ver", "manifest_ver"),
    "sw-git-shortlog-thanks-gen": ("prior", "current"),
    "sw-git-status-porcelain-summary": ("staged", "unstaged", "untracked"),
    "sw-git-rename-lineage-map": ("hops",),
    "sw-git-squash-message-synth": ("scope", "title", "pr_num"),
    "sw-git-remote-url-policy-audit": ("urls", "allowed_hosts"),
    "sw-git-hook-perm-shebang-audit": ("executable", "shebang"),
    "sw-git-hotfix-conflict-preflight": ("hunk_count", "overlap_lines"),
    "sw-git-bundle-prereq-verify": ("needed", "have"),
    "sw-git-crlf-editorconfig-sync": ("editorconfig_eol", "gitattributes_eol"),
    "sw-git-commit-clock-anomaly": ("author_ts", "committer_ts"),
    "sw-git-monorepo-cycle-check": ("edges",),
    "sw-git-submodule-url-sync": ("modules_url", "config_url"),
    "sw-git-repo-manifest-xml-lock": ("shas",),
    "sw-git-gitlab-rules-changes-audit": ("triggers", "repo_paths"),
    "sw-git-github-label-sync-plan": ("target", "live"),
    "sw-git-annotated-tag-audit": ("tags",),
    "sw-git-security-md-audit": ("supported", "active"),
    "sw-git-codemeta-cff-sync": ("cff_ver", "pkg_ver"),
    "sw-git-shallow-graft-check": ("fetch_depth", "needs_describe"),
}

IN_RX = re.compile(r"^-?[0-9]+$")
HX40_RX = re.compile(r"^[0-9a-fA-F]{40}$")


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _txt_ok(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in v)


def _pipe(v: Any) -> list[str] | None:
    if not _txt_ok(v):
        return None
    out = [p.strip() for p in v.split("|") if p.strip()]
    return out or None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                slug = TITLE_INDEX.get(s[len(tag):].strip())
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = (v == "true")
            elif v == "null":
                kv[k] = None
            elif IN_RX.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return slug, kv


def _bad_res(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in NEED_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = NEED_KEYS[wf]
    for k in f:
        if k not in req:
            return _bad_res(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "sw-git-tag-version-parity":
        a, b = f["tag_ver"], f["manifest_ver"]
        if not _txt_ok(a) or not _txt_ok(b):
            return _bad_res(wf)
        ta = a.strip().lstrip("v")
        return {"match": ta == b.strip().lstrip("v"), "status": "valid", "tag_ver": ta, "task_id": wf}
    if wf == "sw-git-shortlog-thanks-gen":
        p, c = _pipe(f["prior"]), _pipe(f["current"])
        if p is None or c is None:
            return _bad_res(wf)
        na = sorted(set(c) - set(p))
        return {"new_authors": na, "new_count": len(na), "status": "valid", "task_id": wf}
    if wf == "sw-git-status-porcelain-summary":
        s, u, t = f["staged"], f["unstaged"], f["untracked"]
        if any(type(x) is not int or x < 0 for x in (s, u, t)):
            return _bad_res(wf)
        return {"clean": (s + u + t) == 0, "dirty_count": s + u + t, "status": "valid", "task_id": wf}
    if wf == "sw-git-rename-lineage-map":
        ps = _pipe(f["hops"])
        if ps is None:
            return _bad_res(wf)
        return {"hop_count": len(ps) - 1, "latest": ps[-1], "origin": ps[0], "status": "valid", "task_id": wf}
    if wf == "sw-git-squash-message-synth":
        sc, ti, pr = f["scope"], f["title"], f["pr_num"]
        if not _txt_ok(sc) or not _txt_ok(ti) or type(pr) is not int or pr <= 0:
            return _bad_res(wf)
        return {"pr_num": pr, "status": "valid", "subject": f"{sc.strip()}: {ti.strip()} (#{pr})", "task_id": wf}
    if wf == "sw-git-remote-url-policy-audit":
        us, al = _pipe(f["urls"]), _pipe(f["allowed_hosts"])
        if us is None or al is None:
            return _bad_res(wf)
        ok = {x.lower() for x in al}
        scp_rx = re.compile(r"^[A-Za-z0-9._-]+@([A-Za-z0-9.-]+):[A-Za-z0-9._/~-]+$")
        bc = 0
        for u in us:
            su = u.strip()
            if "://" in su:
                sc, rest = su.split("://", 1)
                if sc.lower() not in ("https", "ssh") or any(ch in su for ch in ("?", "#", "\\")):
                    bc += 1
                    continue
                auth = rest.split("/", 1)[0]
                if (sc.lower() == "https" and "@" in auth) or auth.count("@") > 1:
                    bc += 1
                    continue
                hn = auth.split("@")[-1].split(":", 1)[0].lower()
                if not hn or hn not in ok:
                    bc += 1
            else:
                mm = scp_rx.fullmatch(su)
                if mm is None or mm.group(1).lower() not in ok:
                    bc += 1
        return {"bad_count": bc, "compliant": bc == 0, "status": "valid", "task_id": wf}
    if wf == "sw-git-hook-perm-shebang-audit":
        ex, sh = f["executable"], f["shebang"]
        if type(ex) is not bool or not _txt_ok(sh):
            return _bad_res(wf)
        hs = sh.strip().startswith("#!/")
        return {"has_shebang": hs, "status": "valid", "task_id": wf, "valid": ex and hs}
    if wf == "sw-git-hotfix-conflict-preflight":
        hk, ov = f["hunk_count"], f["overlap_lines"]
        if type(hk) is not int or hk < 0 or type(ov) is not int or ov < 0:
            return _bad_res(wf)
        return {"clean": ov == 0, "risk": "high" if ov >= 5 else ("medium" if ov >= 1 else "low"), "status": "valid", "task_id": wf}
    if wf == "sw-git-bundle-prereq-verify":
        nd, hv = _pipe(f["needed"]), _pipe(f["have"])
        if nd is None or hv is None:
            return _bad_res(wf)
        mc = len(set(nd) - set(hv))
        return {"importable": mc == 0, "missing_count": mc, "status": "valid", "task_id": wf}
    if wf == "sw-git-crlf-editorconfig-sync":
        ec, ga = f["editorconfig_eol"], f["gitattributes_eol"]
        if not _txt_ok(ec) or not _txt_ok(ga):
            return _bad_res(wf)
        a, b = ec.strip().lower(), ga.strip().lower()
        if a not in ("lf", "crlf") or b not in ("lf", "crlf"):
            return _bad_res(wf)
        return {"conflict": a != b, "effective_eol": b, "status": "valid", "task_id": wf}
    if wf == "sw-git-commit-clock-anomaly":
        au, cm = f["author_ts"], f["committer_ts"]
        if type(au) is not int or type(cm) is not int or au <= 0 or cm <= 0:
            return _bad_res(wf)
        sk = cm - au
        return {"anomaly": sk < 0 or sk > 86400, "skew_sec": sk, "status": "valid", "task_id": wf}
    if wf == "sw-git-monorepo-cycle-check":
        es = _pipe(f["edges"])
        if es is None:
            return _bad_res(wf)
        ns, g = set(), {}
        for e in es:
            if "->" not in e:
                return _bad_res(wf)
            a, b = [x.strip() for x in e.split("->", 1)]
            if not a or not b:
                return _bad_res(wf)
            ns |= {a, b}
            g.setdefault(a, []).append(b)
        st: dict[str, int] = {}
        cyc = [False]
        def _dfs(u: str) -> None:
            st[u] = 1
            for v in g.get(u, []):
                if st.get(v) == 1:
                    cyc[0] = True
                elif st.get(v, 0) == 0:
                    _dfs(v)
            st[u] = 2
        for n in sorted(ns):
            if st.get(n, 0) == 0:
                _dfs(n)
        return {"has_cycle": cyc[0], "node_count": len(ns), "status": "valid", "task_id": wf}
    if wf == "sw-git-submodule-url-sync":
        mu, cu = f["modules_url"], f["config_url"]
        if not _txt_ok(mu) or not _txt_ok(cu):
            return _bad_res(wf)
        eq = mu.strip().rstrip("/") == cu.strip().rstrip("/")
        return {"drift": not eq, "in_sync": eq, "status": "valid", "task_id": wf}
    if wf == "sw-git-repo-manifest-xml-lock":
        ps = _pipe(f["shas"])
        if ps is None:
            return _bad_res(wf)
        pn = sum(bool(HX40_RX.fullmatch(x)) for x in ps)
        return {"all_pinned": pn == len(ps), "pinned_count": pn, "project_count": len(ps), "status": "valid", "task_id": wf}
    if wf == "sw-git-gitlab-rules-changes-audit":
        tr, rp = _pipe(f["triggers"]), _pipe(f["repo_paths"])
        if tr is None or rp is None:
            return _bad_res(wf)
        dc = len(set(tr) - set(rp))
        return {"clean": dc == 0, "dead_count": dc, "status": "valid", "task_id": wf}
    if wf == "sw-git-github-label-sync-plan":
        tg, lv = _pipe(f["target"]), _pipe(f["live"])
        if tg is None or lv is None:
            return _bad_res(wf)
        ts, ls = set(tg), set(lv)
        return {"status": "valid", "task_id": wf, "to_create": len(ts - ls), "to_delete": len(ls - ts)}
    if wf == "sw-git-annotated-tag-audit":
        ts = _pipe(f["tags"])
        if ts is None:
            return _bad_res(wf)
        return {"lightweight_count": sum(t.endswith(":commit") for t in ts), "signed_count": sum(t.endswith(":signed") for t in ts), "status": "valid", "tag_count": len(ts), "task_id": wf}
    if wf == "sw-git-security-md-audit":
        sp, ac = _pipe(f["supported"]), _pipe(f["active"])
        if sp is None or ac is None:
            return _bad_res(wf)
        mc = len(set(ac) - set(sp))
        return {"missing_count": mc, "status": "valid", "task_id": wf, "valid": mc == 0}
    if wf == "sw-git-codemeta-cff-sync":
        cv, pv = f["cff_ver"], f["pkg_ver"]
        if not _txt_ok(cv) or not _txt_ok(pv):
            return _bad_res(wf)
        return {"status": "valid", "synced": cv.strip() == pv.strip(), "task_id": wf, "version": pv.strip()}
    if wf == "sw-git-shallow-graft-check":
        dp, nd = f["fetch_depth"], f["needs_describe"]
        if type(dp) is not int or dp < 0 or type(nd) is not bool:
            return _bad_res(wf)
        return {"ok": (dp == 0) or (not nd), "recommended_depth": 0 if nd else dp, "status": "valid", "task_id": wf}
    return _bad_res(wf, "bad_shape")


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
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes, one pair of quotes only)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}] with exact JSON types (str -> ONE pair of JSON quotes only, int -> bare number, bool -> true/false)."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        return [] if _eq_strict(_compute(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]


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
