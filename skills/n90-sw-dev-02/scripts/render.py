#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-sw-dev-02 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

DG_RE = re.compile(r"^[0-9]+$")


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}


def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _split_p(v: Any) -> list[str] | None:
    if not _ok_s(v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return ps if ps else None


def _r_tag_ver(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, mv = f.get("tag_ver"), f.get("manifest_ver")
    if not _ok_s(tg) or not _ok_s(mv):
        return _bad(wf)
    a, b = tg.strip().lstrip("v"), mv.strip().lstrip("v")
    return {"task_id": wf, "status": "valid", "match": a == b, "tag_ver": a}


def _r_shortlog(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, cr = _split_p(f.get("prior")), _split_p(f.get("current"))
    if pr is None or cr is None:
        return _bad(wf)
    new_a = sorted(set(cr) - set(pr))
    return {"task_id": wf, "status": "valid", "new_authors": new_a, "new_count": len(new_a)}


def _r_status(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, us, ut = f.get("staged"), f.get("unstaged"), f.get("untracked")
    if any(type(x) is not int or x < 0 for x in (st, us, ut)):
        return _bad(wf)
    tot = st + us + ut
    return {"task_id": wf, "status": "valid", "dirty_count": tot, "clean": tot == 0}


def _r_rename(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps = _split_p(f.get("hops"))
    if ps is None:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "hop_count": len(ps) - 1, "origin": ps[0], "latest": ps[-1]}


def _r_squash(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, ti, pr = f.get("scope"), f.get("title"), f.get("pr_num")
    if not _ok_s(sc) or not _ok_s(ti) or type(pr) is not int or pr <= 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "subject": f"{sc.strip()}: {ti.strip()} (#{pr})", "pr_num": pr}


def _r_remote(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    us, al = _split_p(f.get("urls")), _split_p(f.get("allowed_hosts"))
    if us is None or al is None:
        return _bad(wf)
    ok_h = {h.lower() for h in al}
    _scp_re = re.compile(r"^[A-Za-z0-9._-]+@([A-Za-z0-9.-]+):[A-Za-z0-9._/~-]+$")
    bad = []
    for u in us:
        s = u.strip()
        if "://" in s:
            scheme, rest = s.split("://", 1)
            if scheme.lower() not in ("https", "ssh") or any(ch in s for ch in ("?", "#", "\\")):
                bad.append(u)
                continue
            auth = rest.split("/", 1)[0]
            if (scheme.lower() == "https" and "@" in auth) or auth.count("@") > 1:
                bad.append(u)
                continue
            hostport = auth.split("@")[-1]
            hs = hostport.split(":", 1)[0].lower()
            if not hs or hs not in ok_h:
                bad.append(u)
        else:
            m = _scp_re.fullmatch(s)
            if m is None or m.group(1).lower() not in ok_h:
                bad.append(u)
    return {"task_id": wf, "status": "valid", "bad_count": len(bad), "compliant": not bad}


def _r_hook(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ex, sh = f.get("executable"), f.get("shebang")
    if type(ex) is not bool or not _ok_s(sh):
        return _bad(wf)
    ok = ex and sh.strip().startswith("#!/")
    return {"task_id": wf, "status": "valid", "valid": ok, "has_shebang": sh.strip().startswith("#!/")}


def _r_hotfix(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hk, ov = f.get("hunk_count"), f.get("overlap_lines")
    if type(hk) is not int or hk < 0 or type(ov) is not int or ov < 0:
        return _bad(wf)
    risk = "high" if ov >= 5 else ("medium" if ov >= 1 else "low")
    return {"task_id": wf, "status": "valid", "risk": risk, "clean": ov == 0}


def _r_bundle(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nd, hv = _split_p(f.get("needed")), _split_p(f.get("have"))
    if nd is None or hv is None:
        return _bad(wf)
    ms = sorted(set(nd) - set(hv))
    return {"task_id": wf, "status": "valid", "missing_count": len(ms), "importable": not ms}


def _r_eol(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ec, ga = f.get("editorconfig_eol"), f.get("gitattributes_eol")
    if not _ok_s(ec) or not _ok_s(ga):
        return _bad(wf)
    a, b = ec.strip().lower(), ga.strip().lower()
    if a not in ("lf", "crlf") or b not in ("lf", "crlf"):
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "conflict": a != b, "effective_eol": b}


def _r_clock(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    au, cm = f.get("author_ts"), f.get("committer_ts")
    if type(au) is not int or type(cm) is not int or au <= 0 or cm <= 0:
        return _bad(wf)
    skew = cm - au
    return {"task_id": wf, "status": "valid", "skew_sec": skew, "anomaly": skew < 0 or skew > 86400}


def _r_cycle(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    es = _split_p(f.get("edges"))
    if es is None:
        return _bad(wf)
    ns: set[str] = set()
    g: dict[str, list[str]] = {}
    for e in es:
        if "->" not in e:
            return _bad(wf)
        a, b = [x.strip() for x in e.split("->", 1)]
        if not a or not b:
            return _bad(wf)
        ns |= {a, b}
        g.setdefault(a, []).append(b)
    indeg = {n: 0 for n in ns}
    for vs in g.values():
        for v in vs:
            indeg[v] += 1
    q = [n for n, d in indeg.items() if d == 0]
    seen = 0
    while q:
        u = q.pop()
        seen += 1
        for v in g.get(u, []):
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    return {"task_id": wf, "status": "valid", "node_count": len(ns), "has_cycle": seen != len(ns)}


def _r_submod(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mu, cu = f.get("modules_url"), f.get("config_url")
    if not _ok_s(mu) or not _ok_s(cu):
        return _bad(wf)
    a, b = mu.strip().rstrip("/"), cu.strip().rstrip("/")
    return {"task_id": wf, "status": "valid", "in_sync": a == b, "drift": a != b}


def _r_manifest_lock(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps = _split_p(f.get("shas"))
    if ps is None:
        return _bad(wf)
    pinned = sum(1 for p in ps if len(p) == 40 and re.fullmatch(r"[0-9a-fA-F]{40}", p))
    return {"task_id": wf, "status": "valid", "project_count": len(ps), "pinned_count": pinned, "all_pinned": pinned == len(ps)}


def _r_gitlab(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tr, rp = _split_p(f.get("triggers")), _split_p(f.get("repo_paths"))
    if tr is None or rp is None:
        return _bad(wf)
    dead = sorted(set(tr) - set(rp))
    return {"task_id": wf, "status": "valid", "dead_count": len(dead), "clean": not dead}


def _r_labels(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, lv = _split_p(f.get("target")), _split_p(f.get("live"))
    if tg is None or lv is None:
        return _bad(wf)
    ts, ls = set(tg), set(lv)
    return {"task_id": wf, "status": "valid", "to_create": len(ts - ls), "to_delete": len(ls - ts)}


def _r_atags(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts = _split_p(f.get("tags"))
    if ts is None:
        return _bad(wf)
    lw = sum(1 for t in ts if t.endswith(":commit"))
    sg = sum(1 for t in ts if t.endswith(":signed"))
    return {"task_id": wf, "status": "valid", "tag_count": len(ts), "lightweight_count": lw, "signed_count": sg}


def _r_secmd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, ac = _split_p(f.get("supported")), _split_p(f.get("active"))
    if sp is None or ac is None:
        return _bad(wf)
    ms = sorted(set(ac) - set(sp))
    return {"task_id": wf, "status": "valid", "missing_count": len(ms), "valid": not ms}


def _r_codemeta(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cv, pv = f.get("cff_ver"), f.get("pkg_ver")
    if not _ok_s(cv) or not _ok_s(pv):
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "synced": cv.strip() == pv.strip(), "version": pv.strip()}


def _r_shallow(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, nd = f.get("fetch_depth"), f.get("needs_describe")
    if type(dp) is not int or dp < 0 or type(nd) is not bool:
        return _bad(wf)
    ok = (dp == 0) or (not nd)
    return {"task_id": wf, "status": "valid", "ok": ok, "recommended_depth": 0 if nd else dp}


REQUIRED: dict[str, list[str]] = {
    "sw-git-tag-version-parity": ["tag_ver", "manifest_ver"],
    "sw-git-shortlog-thanks-gen": ["prior", "current"],
    "sw-git-status-porcelain-summary": ["staged", "unstaged", "untracked"],
    "sw-git-rename-lineage-map": ["hops"],
    "sw-git-squash-message-synth": ["scope", "title", "pr_num"],
    "sw-git-remote-url-policy-audit": ["urls", "allowed_hosts"],
    "sw-git-hook-perm-shebang-audit": ["executable", "shebang"],
    "sw-git-hotfix-conflict-preflight": ["hunk_count", "overlap_lines"],
    "sw-git-bundle-prereq-verify": ["needed", "have"],
    "sw-git-crlf-editorconfig-sync": ["editorconfig_eol", "gitattributes_eol"],
    "sw-git-commit-clock-anomaly": ["author_ts", "committer_ts"],
    "sw-git-monorepo-cycle-check": ["edges"],
    "sw-git-submodule-url-sync": ["modules_url", "config_url"],
    "sw-git-repo-manifest-xml-lock": ["shas"],
    "sw-git-gitlab-rules-changes-audit": ["triggers", "repo_paths"],
    "sw-git-github-label-sync-plan": ["target", "live"],
    "sw-git-annotated-tag-audit": ["tags"],
    "sw-git-security-md-audit": ["supported", "active"],
    "sw-git-codemeta-cff-sync": ["cff_ver", "pkg_ver"],
    "sw-git-shallow-graft-check": ["fetch_depth", "needs_describe"],
}

HANDLERS = {
    "sw-git-tag-version-parity": _r_tag_ver,
    "sw-git-shortlog-thanks-gen": _r_shortlog,
    "sw-git-status-porcelain-summary": _r_status,
    "sw-git-rename-lineage-map": _r_rename,
    "sw-git-squash-message-synth": _r_squash,
    "sw-git-remote-url-policy-audit": _r_remote,
    "sw-git-hook-perm-shebang-audit": _r_hook,
    "sw-git-hotfix-conflict-preflight": _r_hotfix,
    "sw-git-bundle-prereq-verify": _r_bundle,
    "sw-git-crlf-editorconfig-sync": _r_eol,
    "sw-git-commit-clock-anomaly": _r_clock,
    "sw-git-monorepo-cycle-check": _r_cycle,
    "sw-git-submodule-url-sync": _r_submod,
    "sw-git-repo-manifest-xml-lock": _r_manifest_lock,
    "sw-git-gitlab-rules-changes-audit": _r_gitlab,
    "sw-git-github-label-sync-plan": _r_labels,
    "sw-git-annotated-tag-audit": _r_atags,
    "sw-git-security-md-audit": _r_secmd,
    "sw-git-codemeta-cff-sync": _r_codemeta,
    "sw-git-shallow-graft-check": _r_shallow,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    raw = open(args[1], "r", encoding="utf-8").read() if (len(args) >= 2 and args[0] == "--input") else sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render_payload(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
