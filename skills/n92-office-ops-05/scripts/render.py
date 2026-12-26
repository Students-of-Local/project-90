#!/usr/bin/env python3
"""Deterministic renderer for n92-office-ops-05 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-docs-jsonschema-doc-tables": ('props', 'req_props'),
    "ops-docs-yaml-frontmatter-slugs": ('slugs',),
    "ops-docs-internal-wiki-orphans": ('pages', 'links'),
    "ops-docs-pdf-toc-page-parity": ('toc_pages', 'pdf_pages'),
    "ops-docs-whitepaper-stat-ground": ('draft_n', 'table_n'),
    "ops-docs-sdk-snippet-compile-map": ('snippets', 'tested'),
    "ops-docs-knowledge-base-stale-age": ('ages_days', 'max_days'),
    "ops-docs-rss-atom-feed-lint": ('guids',),
    "ops-docs-markdown-smartquotes-fix": ('raw_text',),
    "ops-docs-patent-spec-part-nums": ('spec_nums', 'fig_nums'),
    "ops-docs-product-spec-req-ids": ('req_ids',),
    "ops-docs-tutorial-step-continuity": ('steps',),
    "ops-docs-newsletter-archive-index": ('dates',),
    "ops-docs-slide-handout-markdown": ('slides_n', 'notes_n'),
    "ops-docs-csv-data-dictionary-gen": ('cols', 'descs_n'),
    "ops-docs-readme-quickstart-test": ('readme_cmds', 'pkg_cmds'),
    "ops-docs-academic-author-orcid": ('orcid',),
    "ops-docs-markdown-footnote-tidy": ('markers', 'defs'),
    "ops-docs-seo-meta-char-bounds": ('title_len', 'desc_len'),
    "ops-docs-release-notes-pr-link": ('pr_num', 'label'),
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



def _r_js(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, rq = _plist(f["props"]), _plist(f["req_props"])
    if not ps or rq is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "prop_count": len(ps), "missing_req": len(set(rq) - set(ps))}

def _r_slg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ss = _plist(f["slugs"])
    if not ss: return _inv(wf)
    return {"task_id": wf, "status": "valid", "post_count": len(ss), "dup_slugs": len(ss) - len(set(ss))}

def _r_wiki(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pg, lk = _plist(f["pages"]), _plist(f["links"])
    if not pg or lk is None: return _inv(wf)
    pset, lset = set(pg), set(lk)
    return {"task_id": wf, "status": "valid", "orphans": len(pset - lset), "broken_links": len(lset - pset)}

def _r_toc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp, pp = _pints(f["toc_pages"]), _pints(f["pdf_pages"])
    if not tp or not pp or len(tp) != len(pp): return _inv(wf)
    return {"task_id": wf, "status": "valid", "mismatch_count": sum(1 for a, b in zip(tp, pp) if a != b)}

def _r_wp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dn, tn = f["draft_n"], f["table_n"]
    if type(dn) is not int or type(tn) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "parity_ok": dn == tn, "delta": dn - tn}

def _r_sdk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, ts = _plist(f["snippets"]), _plist(f["tested"])
    if not sn or ts is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "untested_count": len(set(sn) - set(ts))}

def _r_kb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag, mx = _pints(f["ages_days"]), f["max_days"]
    if not ag or type(mx) is not int or mx <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "stale_count": sum(1 for a in ag if a > mx)}

def _r_rss(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gs = _plist(f["guids"])
    if not gs: return _inv(wf)
    return {"task_id": wf, "status": "valid", "item_count": len(gs), "dup_guids": len(gs) - len(set(gs))}

def _r_sq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tx = f["raw_text"]
    if not _ok_text(tx): return _inv(wf)
    bad = sum(1 for c in tx if ord(c) > 127)
    return {"task_id": wf, "status": "valid", "non_ascii_count": bad, "is_clean": bad == 0}

def _r_pat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, fg = _pints(f["spec_nums"]), _pints(f["fig_nums"])
    if not sp or not fg: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unmatched_count": len(set(sp) ^ set(fg))}

def _r_prd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _plist(f["req_ids"])
    if not rs: return _inv(wf)
    return {"task_id": wf, "status": "valid", "req_count": len(rs), "dup_reqs": len(rs) - len(set(rs))}

def _r_tut(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st = _pints(f["steps"])
    if not st: return _inv(wf)
    seq = st == list(range(1, len(st) + 1))
    return {"task_id": wf, "status": "valid", "sequential_ok": seq, "step_count": len(st)}

def _r_nl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = _plist(f["dates"])
    if not ds: return _inv(wf)
    return {"task_id": wf, "status": "valid", "issue_count": len(ds), "chron_sorted": ds == sorted(ds)}

def _r_sld(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, nn = f["slides_n"], f["notes_n"]
    if type(sn) is not int or type(nn) is not int or sn <= 0 or nn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_notes": max(0, sn - nn), "ready": nn >= sn}

def _r_dd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, dn = _plist(f["cols"]), f["descs_n"]
    if not cs or type(dn) is not int or dn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "col_count": len(cs), "undocumented": max(0, len(cs) - dn)}

def _r_rm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, pc = _plist(f["readme_cmds"]), _plist(f["pkg_cmds"])
    if not rc or pc is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "drifted_cmds": len(set(rc) - set(pc))}

def _r_orc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    oc = f["orcid"]
    if not _ok_text(oc): return _inv(wf)
    dig = oc.replace("-", "").strip().upper()
    if len(dig) != 16 or not _is_digits(dig[:15]) or (dig[15] != "X" and not _is_digits(dig[15])): return _inv(wf)
    tot = 0
    for ch in dig[:15]:
        tot = (tot + int(ch)) * 2
    rem = tot % 11
    chk = (12 - rem) % 11
    want = "X" if chk == 10 else str(chk)
    return {"task_id": wf, "status": "valid", "checksum_ok": dig[15] == want}

def _r_fn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mk, df = _plist(f["markers"]), _plist(f["defs"])
    if mk is None or df is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "orphan_defs": len(set(df) - set(mk)), "missing_defs": len(set(mk) - set(df))}

def _r_seo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tl, dl = f["title_len"], f["desc_len"]
    if type(tl) is not int or type(dl) is not int or tl < 0 or dl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "title_ok": 10 <= tl <= 60, "desc_ok": 50 <= dl <= 160}

def _r_rel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, lb = f["pr_num"], f["label"]
    if type(pr) is not int or pr <= 0 or lb not in ("feat", "fix", "docs", "chore"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "section": lb, "pr_ref": f"#{pr}"}

HANDLERS = {
    "ops-docs-jsonschema-doc-tables": _r_js,
    "ops-docs-yaml-frontmatter-slugs": _r_slg,
    "ops-docs-internal-wiki-orphans": _r_wiki,
    "ops-docs-pdf-toc-page-parity": _r_toc,
    "ops-docs-whitepaper-stat-ground": _r_wp,
    "ops-docs-sdk-snippet-compile-map": _r_sdk,
    "ops-docs-knowledge-base-stale-age": _r_kb,
    "ops-docs-rss-atom-feed-lint": _r_rss,
    "ops-docs-markdown-smartquotes-fix": _r_sq,
    "ops-docs-patent-spec-part-nums": _r_pat,
    "ops-docs-product-spec-req-ids": _r_prd,
    "ops-docs-tutorial-step-continuity": _r_tut,
    "ops-docs-newsletter-archive-index": _r_nl,
    "ops-docs-slide-handout-markdown": _r_sld,
    "ops-docs-csv-data-dictionary-gen": _r_dd,
    "ops-docs-readme-quickstart-test": _r_rm,
    "ops-docs-academic-author-orcid": _r_orc,
    "ops-docs-markdown-footnote-tidy": _r_fn,
    "ops-docs-seo-meta-char-bounds": _r_seo,
    "ops-docs-release-notes-pr-link": _r_rel,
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
