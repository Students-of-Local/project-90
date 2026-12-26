#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-03 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "std-email-eml-dedupe-message-id": ('msg_ids', 'folder_cnt'),
    "std-env-config-matrix-parity": ('dev_keys', 'prod_keys'),
    "std-feed-opml-dead-duplicate-map": ('codes', 'dup_cnt'),
    "std-filenames-cross-os-sanitize": ('raw_name', 'max_len'),
    "std-folder-tree-ascii-to-manifest": ('entries', 'root_dir'),
    "std-font-otf-ttf-inventory-lint": ('formats', 'ofl_ok'),
    "std-frictionless-zip-bundle-pack": ('res_bytes', 'hash_ok'),
    "std-git-lfs-pointer-manifest": ('sizes_mb', 'thresh_mb'),
    "std-git-tag-branch-stale-triage": ('branches', 'days_old'),
    "std-hardlink-dedupe-savings-plan": ('size_kb', 'copies'),
    "std-i18n-locale-key-diff-audit": ('base_keys', 'loc_keys'),
    "std-imap-mbox-folder-size-audit": ('mbox_mb', 'attach_mb'),
    "std-jscalendar-rfc8984-convert": ('uid', 'dur_min'),
    "std-json-golden-snapshot-canonical": ('keys_in', 'masked'),
    "std-markdown-slug-heading-collide": ('headings', 'doc_cnt'),
    "std-media-subtitle-lang-pair-match": ('langs', 'sub_fmt'),
    "std-monorepo-workspace-graph": ('pkgs', 'edges'),
    "std-notion-export-uuid-strip": ('filename', 'has_uuid'),
    "std-obsidian-backlink-orphan-map": ('notes', 'links'),
    "std-obsidian-yaml-frontmatter-lint": ('fm_keys', 'req_keys'),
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



def _r_eml(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ms, fc = _plist(f["msg_ids"]), f["folder_cnt"]
    if not ms or type(fc) is not int or fc <= 0: return _inv(wf)
    uniq = len({m.lower() for m in ms})
    return {"task_id": wf, "status": "valid", "unique_msgs": uniq, "dupes": len(ms) - uniq}

def _r_env(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dk, pk = _plist(f["dev_keys"]), _plist(f["prod_keys"])
    if not dk or not pk: return _inv(wf)
    ds, ps = set(dk), set(pk)
    return {"task_id": wf, "status": "valid", "missing_prod": len(ds - ps), "parity_ok": ds == ps}

def _r_feed(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, dc = _pints(f["codes"]), f["dup_cnt"]
    if not cs or type(dc) is not int or dc < 0: return _inv(wf)
    dead = sum(1 for c in cs if c in (301, 410, 404))
    return {"task_id": wf, "status": "valid", "dead_feeds": dead, "dup_cnt": dc}

def _r_fname(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rn, ml = f["raw_name"], f["max_len"]
    if not _ok_text(rn) or type(ml) is not int or ml <= 0: return _inv(wf)
    bad_chars = any(c in '<>:"/|?*' for c in rn)
    clean = "".join("_" if c in '<>:"/|?*' else c for c in rn.strip())[:ml]
    return {"task_id": wf, "status": "valid", "sanitized": clean, "changed": bad_chars or len(rn.strip()) > ml}

def _r_tree(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    es, rd = _plist(f["entries"]), f["root_dir"]
    if not es or not _ok_text(rd): return _inv(wf)
    base = rd.strip().rstrip("/")
    paths = [f"{base}/{e.lstrip('/')}" for e in es]
    return {"task_id": wf, "status": "valid", "path_cnt": len(paths), "root": base}

def _r_font(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fmts, ok = _plist(f["formats"]), f["ofl_ok"]
    if not fmts or type(ok) is not bool: return _inv(wf)
    web_ok = any(x.lower() == "woff2" for x in fmts)
    return {"task_id": wf, "status": "valid", "font_cnt": len(fmts), "web_ready": web_ok, "ofl_ok": ok}

def _r_fric(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rb, ok = _pints(f["res_bytes"]), f["hash_ok"]
    if not rb or type(ok) is not bool or any(b < 0 for b in rb): return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_bytes": sum(rb), "bundle_ok": ok}

def _r_lfs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ss, th = _pints(f["sizes_mb"]), f["thresh_mb"]
    if not ss or type(th) is not int or th <= 0: return _inv(wf)
    over = sum(1 for s in ss if s >= th)
    return {"task_id": wf, "status": "valid", "lfs_candidates": over, "needs_lfs": over > 0}

def _r_gitb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bs, d = _plist(f["branches"]), f["days_old"]
    if not bs or type(d) is not int or d < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "branch_cnt": len(bs), "stale": d > 90}

def _r_hl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kb, cp = f["size_kb"], f["copies"]
    if type(kb) is not int or type(cp) is not int or kb < 0 or cp < 1: return _inv(wf)
    return {"task_id": wf, "status": "valid", "reclaim_kb": kb * (cp - 1), "dedupe": cp > 1}

def _r_i18n(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bk, lk = _plist(f["base_keys"]), _plist(f["loc_keys"])
    if not bk or not lk: return _inv(wf)
    miss = sorted(set(bk) - set(lk))
    return {"task_id": wf, "status": "valid", "missing_cnt": len(miss), "complete": len(miss) == 0}

def _r_mbox(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mb, am = f["mbox_mb"], f["attach_mb"]
    if type(mb) is not int or type(am) is not int or mb <= 0 or am < 0 or am > mb: return _inv(wf)
    pct = (am * 100) // mb
    return {"task_id": wf, "status": "valid", "attach_pct": pct, "heavy": pct >= 50}

def _r_jscal(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    u, dm = f["uid"], f["dur_min"]
    if not _ok_text(u) or type(dm) is not int or dm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "uid": u.strip(), "vevent_dur": f"PT{dm}M"}

def _r_gold(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ks, mk = _plist(f["keys_in"]), f["masked"]
    if not ks or type(mk) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sorted_keys": ",".join(sorted(ks)), "masked": mk}

def _r_md(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, dc = _plist(f["headings"]), f["doc_cnt"]
    if not hs or type(dc) is not int or dc <= 0: return _inv(wf)
    slugs = [h.lower().replace(" ", "-") for h in hs]
    return {"task_id": wf, "status": "valid", "heading_cnt": len(slugs), "collisions": len(slugs) - len(set(slugs))}

def _r_sub(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lg, sf = _plist(f["langs"]), f["sub_fmt"]
    if not lg or sf not in ("srt", "vtt", "ass"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "lang_cnt": len(lg), "sub_fmt": sf}

def _r_mono(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, es = _plist(f["pkgs"]), f["edges"]
    if not ps or type(es) is not int or es < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pkg_cnt": len(ps), "edge_cnt": es}

def _r_not(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn, hu = f["filename"], f["has_uuid"]
    if not _ok_text(fn) or type(hu) is not bool: return _inv(wf)
    parts = fn.strip().rsplit(" ", 1)
    cleaned = parts[0] if (hu and len(parts) == 2) else fn.strip()
    return {"task_id": wf, "status": "valid", "cleaned_name": cleaned, "stripped": hu and len(parts) == 2}

def _r_obs_b(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ns, ls = _plist(f["notes"]), _plist(f["links"])
    if not ns or not ls: return _inv(wf)
    nset = {x.lower() for x in ns}
    broken = sum(1 for x in ls if x.lower() not in nset)
    return {"task_id": wf, "status": "valid", "broken_cnt": broken, "clean_graph": broken == 0}

def _r_obs_f(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fk, rk = _plist(f["fm_keys"]), _plist(f["req_keys"])
    if not fk or not rk: return _inv(wf)
    miss = len(set(rk) - set(fk))
    return {"task_id": wf, "status": "valid", "missing_fm": miss, "schema_ok": miss == 0}

HANDLERS = {
    "std-email-eml-dedupe-message-id": _r_eml,
    "std-env-config-matrix-parity": _r_env,
    "std-feed-opml-dead-duplicate-map": _r_feed,
    "std-filenames-cross-os-sanitize": _r_fname,
    "std-folder-tree-ascii-to-manifest": _r_tree,
    "std-font-otf-ttf-inventory-lint": _r_font,
    "std-frictionless-zip-bundle-pack": _r_fric,
    "std-git-lfs-pointer-manifest": _r_lfs,
    "std-git-tag-branch-stale-triage": _r_gitb,
    "std-hardlink-dedupe-savings-plan": _r_hl,
    "std-i18n-locale-key-diff-audit": _r_i18n,
    "std-imap-mbox-folder-size-audit": _r_mbox,
    "std-jscalendar-rfc8984-convert": _r_jscal,
    "std-json-golden-snapshot-canonical": _r_gold,
    "std-markdown-slug-heading-collide": _r_md,
    "std-media-subtitle-lang-pair-match": _r_sub,
    "std-monorepo-workspace-graph": _r_mono,
    "std-notion-export-uuid-strip": _r_not,
    "std-obsidian-backlink-orphan-map": _r_obs_b,
    "std-obsidian-yaml-frontmatter-lint": _r_obs_f,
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
