#!/usr/bin/env python3
"""Deterministic renderer for n94-mixed-04 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sw-ui-css-grid-areas-lint": ('grid_id', 'rows', 'cols_r1', 'cols_r2'),
    "sw-ui-css-unused-selector-prune": ('sheet', 'total_sel', 'used_sel'),
    "sw-ui-css-zindex-scale-audit": ('module', 'max_z', 'raw_cnt'),
    "sw-ui-dialog-modal-a11y-check": ('modal_id', 'has_role', 'has_label'),
    "sw-ui-dom-node-count-budget": ('route', 'nodes', 'depth'),
    "sw-ui-duplicate-id-idref-audit": ('page', 'dup_ids', 'dangling_refs'),
    "sw-ui-media-captions-motion": ('has_track', 'has_rm'),
    "sw-ui-open-graph-social-preview": ('has_img', 'has_desc'),
    "sw-ui-progressive-image-blurhash": ('width', 'height'),
    "sw-ui-web-vitals-image-priority": ('hero_lazy', 'lcp_high'),
    "ops-web-recall-notice-rss-filter": ('agency', 'matched'),
    "patent-claim-outline": ('indep_cnt', 'dep_cnt'),
    "pricing-page-extract": ('plan', 'usd_mo'),
    "release-matrix-compare": ('feat_a', 'feat_b'),
    "robots-txt-rule-test": ('blocked', 'path'),
    "rss-feed-digest": ('item_cnt', 'topic'),
    "sec-filing-table-extract": ('rev_m', 'cogs_m'),
    "sitemap-url-audit": ('http_cnt', 'dup_cnt'),
    "url-utm-clean": ('utm_cnt', 'kept_params'),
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



def _r_grid(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gi, rw, c1, c2 = f["grid_id"], f["rows"], f["cols_r1"], f["cols_r2"]
    if not _ok_text(gi) or type(rw) is not int or type(c1) is not int or type(c2) is not int or rw <= 0 or c1 <= 0 or c2 <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "grid_id": gi.strip(), "rect_ok": c1 == c2, "cells": rw * c1}

def _r_sel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sh, ts, us = f["sheet"], f["total_sel"], f["used_sel"]
    if not _ok_text(sh) or type(ts) is not int or type(us) is not int or ts <= 0 or us < 0 or us > ts: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sheet": sh.strip(), "dead_cnt": ts - us}

def _r_zin(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    md, mz, rc = f["module"], f["max_z"], f["raw_cnt"]
    if not _ok_text(md) or type(mz) is not int or type(rc) is not int or rc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "module": md.strip(), "magic_warn": mz >= 999 or rc > 5}

def _r_dlg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mi, hr, hl = f["modal_id"], f["has_role"], f["has_label"]
    if not _ok_text(mi) or type(hr) is not bool or type(hl) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "modal_id": mi.strip(), "modal_ok": hr and hl}

def _r_dom(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rt, nd, dp = f["route"], f["nodes"], f["depth"]
    if not _ok_text(rt) or type(nd) is not int or type(dp) is not int or nd <= 0 or dp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "route": rt.strip(), "bloat": nd > 1500 or dp > 32}

def _r_dupid(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pg, di, dr = f["page"], f["dup_ids"], f["dangling_refs"]
    if not _ok_text(pg) or type(di) is not int or type(dr) is not int or di < 0 or dr < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "page": pg.strip(), "id_ok": di == 0 and dr == 0}

def _r_med(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ht, hr = f["has_track"], f["has_rm"]
    if type(ht) is not bool or type(hr) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "media_ok": ht and hr}

def _r_og2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hi, hd = f["has_img"], f["has_desc"]
    if type(hi) is not bool or type(hd) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "social_ok": hi and hd}

def _r_blur(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, h = f["width"], f["height"]
    if type(w) is not int or type(h) is not int or w <= 0 or h <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ratio_x100": (w * 100) // h}

def _r_lcp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hl, lh = f["hero_lazy"], f["lcp_high"]
    if type(hl) is not bool or type(lh) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "lcp_ok": (not hl) and lh}

def _r_rcl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag, mt = f["agency"], f["matched"]
    if ag not in ("CPSC", "FDA", "NHTSA") or type(mt) is not int or mt < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "agency": ag, "alert": mt > 0}

def _r_pat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ic, dc = f["indep_cnt"], f["dep_cnt"]
    if type(ic) is not int or type(dc) is not int or ic < 0 or dc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_claims": ic + dc}

def _r_prc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pl, um = f["plan"], f["usd_mo"]
    if not _ok_text(pl) or type(um) is not int or um < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "plan": pl.strip().lower(), "usd_yr": um * 12}

def _r_rel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fa, fb = f["feat_a"], f["feat_b"]
    if type(fa) is not int or type(fb) is not int or fa < 0 or fb < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "feat_delta": fb - fa}

def _r_rob(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, pt = f["blocked"], f["path"]
    if type(ds) is not bool or not _ok_text(pt) or not pt.startswith("/"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "verdict": "disallow" if ds else "allow"}

def _r_rss(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ic, tp = f["item_cnt"], f["topic"]
    if type(ic) is not int or ic < 0 or not _ok_text(tp): return _inv(wf)
    return {"task_id": wf, "status": "valid", "item_cnt": ic, "topic": tp.strip().lower()}

def _r_sec(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rv, cg = f["rev_m"], f["cogs_m"]
    if type(rv) is not int or type(cg) is not int or rv < 0 or cg < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "gross_profit_m": rv - cg}

def _r_smp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hc, dc = f["http_cnt"], f["dup_cnt"]
    if type(hc) is not int or type(dc) is not int or hc < 0 or dc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sitemap_ok": hc == 0 and dc == 0}

def _r_utm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    uc, kp = f["utm_cnt"], f["kept_params"]
    if type(uc) is not int or type(kp) is not int or uc < 0 or kp < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "stripped_cnt": uc, "clean": uc == 0}

HANDLERS = {
    "sw-ui-css-grid-areas-lint": _r_grid, "sw-ui-css-unused-selector-prune": _r_sel,
    "sw-ui-css-zindex-scale-audit": _r_zin, "sw-ui-dialog-modal-a11y-check": _r_dlg,
    "sw-ui-dom-node-count-budget": _r_dom, "sw-ui-duplicate-id-idref-audit": _r_dupid,
    "sw-ui-media-captions-motion": _r_med, "sw-ui-open-graph-social-preview": _r_og2,
    "sw-ui-progressive-image-blurhash": _r_blur, "sw-ui-web-vitals-image-priority": _r_lcp,
    "ops-web-recall-notice-rss-filter": _r_rcl, "patent-claim-outline": _r_pat,
    "pricing-page-extract": _r_prc, "release-matrix-compare": _r_rel,
    "robots-txt-rule-test": _r_rob, "rss-feed-digest": _r_rss,
    "sec-filing-table-extract": _r_sec, "sitemap-url-audit": _r_smp, "url-utm-clean": _r_utm,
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
