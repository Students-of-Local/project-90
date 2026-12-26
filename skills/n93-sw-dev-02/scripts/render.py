#!/usr/bin/env python3
"""Deterministic renderer for n93-sw-dev-02 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_key(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    br, lk = _plist(f["branches"]), _plist(f["linked"])
    if not br or lk is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unlinked": len(set(br) - set(lk))}

def _r_todo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, ag = f["tag"], f["age_days"]
    if tg not in ("TODO", "FIXME", "HACK") or type(ag) is not int or ag < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "tag": tg, "stale": ag > 90}

def _r_cla(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    au, sg = _plist(f["authors"]), _plist(f["signed"])
    if not au or sg is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unsigned": len(set(au) - set(sg))}

def _r_rr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    en, st = f["entries_n"], f["stale_n"]
    if type(en) is not int or type(st) is not int or en < 0 or st < 0 or st > en: return _inv(wf)
    return {"task_id": wf, "status": "valid", "keep_n": en - st}

def _r_bus(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp, an = f["top_pct"], f["authors_n"]
    if type(tp) is not int or type(an) is not int or not (0 <= tp <= 100) or an <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "bus_risk": tp >= 70}

def _r_nt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sh, ok = f["sha"], f["note_ok"]
    if not _ok_text(sh) or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sha": sh.strip(), "note_ok": ok}

def _r_md(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fs, dr = _plist(f["files"]), f["driver"]
    if not fs or not _ok_text(dr): return _inv(wf)
    return {"task_id": wf, "status": "valid", "file_count": len(set(fs)), "driver": dr.strip()}

def _r_al(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    al, ff = f["alias"], f["force_flag"]
    if not _ok_text(al) or type(ff) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "alias": al.strip(), "risky": ff}

def _r_fsck(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bl, cm = f["blobs"], f["commits"]
    if type(bl) is not int or type(cm) is not int or bl < 0 or cm < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dangling_total": bl + cm}

def _r_rs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bn, af = f["bypass_n"], f["allow_force"]
    if type(bn) is not int or bn < 0 or type(af) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "high_risk": bn > 0 or af}

def _r_fr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, sz = _plist(f["paths"]), f["size_mb"]
    if not ps or type(sz) is not int or sz < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "path_count": len(set(ps)), "size_mb": sz}

def _r_fi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mk, ok = f["marks"], f["order_ok"]
    if type(mk) is not int or mk < 0 or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "marks": mk, "valid_stream": ok}

def _r_cad(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, dy = f["tags_n"], f["days_span"]
    if type(tg) is not int or type(dy) is not int or tg <= 0 or dy <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "avg_days": dy // tg}

def _r_chg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cm, br = f["commits_n"], f["breaking_n"]
    if type(cm) is not int or type(br) is not int or cm < 0 or br < 0 or br > cm: return _inv(wf)
    return {"task_id": wf, "status": "valid", "has_breaking": br > 0}

def _r_chp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pl, mn = f["plus_n"], f["minus_n"]
    if type(pl) is not int or type(mn) is not int or pl < 0 or mn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_fixes": pl}

def _r_sub(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rr, es = f["root_repo"], _plist(f["edges"])
    if not _ok_text(rr) or not es: return _inv(wf)
    return {"task_id": wf, "status": "valid", "root_repo": rr.strip(), "edge_count": len(es)}

def _r_dif(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ad, dl = f["added"], f["deleted"]
    if type(ad) is not int or type(dl) is not int or ad < 0 or dl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "churn": ad + dl}

def _r_coa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pc, tc = f["pair_commits"], f["total_commits"]
    if type(pc) is not int or type(tc) is not int or pc < 0 or tc <= 0 or pc > tc: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pair_pct": (pc * 100) // tc}

def _r_frz(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cm, ap = _plist(f["commits"]), _plist(f["approved"])
    if not cm or ap is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unauth_count": len(set(cm) - set(ap))}

def _r_lfs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ex, mm = _plist(f["exts"]), f["min_mb"]
    if not ex or type(mm) is not int or mm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ext_count": len(set(ex)), "min_mb": mm}

HANDLERS = {
    "sw-git-issue-key-linker": _r_key,
    "sw-git-todo-ticket-inventory": _r_todo,
    "sw-git-cla-dco-roster-check": _r_cla,
    "sw-git-rerere-cache-audit": _r_rr,
    "sw-git-blame-bus-factor": _r_bus,
    "sw-git-commit-notes-sync": _r_nt,
    "sw-git-merge-driver-config": _r_md,
    "sw-git-config-alias-safety": _r_al,
    "sw-git-fsck-dangling-triage": _r_fsck,
    "sw-git-ruleset-bypass-audit": _r_rs,
    "sw-git-filter-repo-dryrun": _r_fr,
    "sw-git-fast-import-lint": _r_fi,
    "sw-git-release-cadence-stats": _r_cad,
    "sw-git-changelog-breaking-extract": _r_chg,
    "sw-git-cherrypick-already-applied": _r_chp,
    "sw-git-submodule-recurse-depth": _r_sub,
    "sw-git-diff-stat-csv-export": _r_dif,
    "sw-git-commit-coauthor-stats": _r_coa,
    "sw-git-release-freeze-audit": _r_frz,
    "sw-git-lfs-migrate-preview": _r_lfs,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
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
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
