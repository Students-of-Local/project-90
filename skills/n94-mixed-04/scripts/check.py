#!/usr/bin/env python3
"""Independent clean-room verifier for n94-mixed-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "CSS grid-template-areas strings to rectangular row-col matrix check": "sw-ui-css-grid-areas-lint",
    "CSS rules + HTML/JSX class/tag usage set to safe dead-selector report": "sw-ui-css-unused-selector-prune",
    "CSS z-index declarations across modules to stacking & magic-value audit": "sw-ui-css-zindex-scale-audit",
    "Modal/drawer HTML+ARIA markup to dialog role, labelling & trap audit": "sw-ui-dialog-modal-a11y-check",
    "Rendered HTML DOM snapshot to node count, max depth & bloat warning": "sw-ui-dom-node-count-budget",
    "Rendered HTML/JSX DOM snapshot to duplicate ID & dangling aria-labelledby": "sw-ui-duplicate-id-idref-audit",
    "HTML <video>/<audio> + CSS animations to captions & reduced-motion audit": "sw-ui-media-captions-motion",
    "Route metadata JSON + image manifest to complete OG/Twitter head tags": "sw-ui-open-graph-social-preview",
    "Image manifest dims + aspect ratios to zero-CLS placeholder CSS box": "sw-ui-progressive-image-blurhash",
    "Page DOM image inventory to fetchpriority='high' vs lazy-load LCP audit": "sw-ui-web-vitals-image-priority",
    "CPSC/FDA/NHTSA recall feed XML + household inventory to match alert JSON": "ops-web-recall-notice-rss-filter",
    "Patent claims text to independent-vs-dependent claim tree JSON": "patent-claim-outline",
    "Cleaned SaaS pricing HTML/text to normalized competitor pricing JSON": "pricing-page-extract",
    "Tool/model release notes to normalized feature comparison CSV": "release-matrix-compare",
    "robots.txt + URL test list to exact allow/disallow verdict table": "robots-txt-rule-test",
    "RSS/Atom items to categorized topic digest JSON": "rss-feed-digest",
    "10-K/10-Q financial table text to cent/million-reconciled JSON": "sec-filing-table-extract",
    "sitemap.xml to duplicate, non-HTTPS, & stale-lastmod audit JSON": "sitemap-url-audit",
    "Raw URL list to canonical tracking-stripped URLs": "url-utm-clean",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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



def _exp_mx04(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    def parts(v: Any) -> list[str] | None:
        if not ok(v): return None
        ps = [p.strip() for p in v.split("|")]
        return ps if ps and all(ps) else None
    if wf == "sw-ui-css-grid-areas-lint":
        gi, rw, c1, c2 = f["grid_id"], f["rows"], f["cols_r1"], f["cols_r2"]
        if not ok(gi) or type(rw) is not int or type(c1) is not int or type(c2) is not int or rw <= 0 or c1 <= 0 or c2 <= 0: return bad
        return {"task_id": wf, "status": "valid", "grid_id": gi.strip(), "rect_ok": c1 == c2, "cells": rw * c1}
    if wf == "sw-ui-css-unused-selector-prune":
        sh, ts, us = f["sheet"], f["total_sel"], f["used_sel"]
        if not ok(sh) or type(ts) is not int or type(us) is not int or ts <= 0 or us < 0 or us > ts: return bad
        return {"task_id": wf, "status": "valid", "sheet": sh.strip(), "dead_cnt": ts - us}
    if wf == "sw-ui-css-zindex-scale-audit":
        if not ok(f["module"]) or type(f["max_z"]) is not int or type(f["raw_cnt"]) is not int or f["raw_cnt"] < 0: return bad
        return {"task_id": wf, "status": "valid", "module": f["module"].strip(), "magic_warn": f["max_z"] >= 999 or f["raw_cnt"] > 5}
    if wf == "sw-ui-dialog-modal-a11y-check":
        if not ok(f["modal_id"]) or type(f["has_role"]) is not bool or type(f["has_label"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "modal_id": f["modal_id"].strip(), "modal_ok": f["has_role"] and f["has_label"]}
    if wf == "sw-ui-dom-node-count-budget":
        if not ok(f["route"]) or type(f["nodes"]) is not int or type(f["depth"]) is not int or f["nodes"] <= 0 or f["depth"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "route": f["route"].strip(), "bloat": f["nodes"] > 1500 or f["depth"] > 32}
    if wf == "sw-ui-duplicate-id-idref-audit":
        if not ok(f["page"]) or type(f["dup_ids"]) is not int or type(f["dangling_refs"]) is not int or f["dup_ids"] < 0 or f["dangling_refs"] < 0: return bad
        return {"task_id": wf, "status": "valid", "page": f["page"].strip(), "id_ok": f["dup_ids"] == 0 and f["dangling_refs"] == 0}
    if wf == "sw-ui-media-captions-motion":
        if type(f["has_track"]) is not bool or type(f["has_rm"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "media_ok": f["has_track"] and f["has_rm"]}
    if wf == "sw-ui-open-graph-social-preview":
        if type(f["has_img"]) is not bool or type(f["has_desc"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "social_ok": f["has_img"] and f["has_desc"]}
    if wf == "sw-ui-progressive-image-blurhash":
        if type(f["width"]) is not int or type(f["height"]) is not int or f["width"] <= 0 or f["height"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "ratio_x100": (f["width"] * 100) // f["height"]}
    if wf == "sw-ui-web-vitals-image-priority":
        if type(f["hero_lazy"]) is not bool or type(f["lcp_high"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "lcp_ok": (not f["hero_lazy"]) and f["lcp_high"]}
    if wf == "ops-web-recall-notice-rss-filter":
        if f["agency"] not in ("CPSC", "FDA", "NHTSA") or type(f["matched"]) is not int or f["matched"] < 0: return bad
        return {"task_id": wf, "status": "valid", "agency": f["agency"], "alert": f["matched"] > 0}
    if wf == "patent-claim-outline":
        if type(f["indep_cnt"]) is not int or type(f["dep_cnt"]) is not int or f["indep_cnt"] < 0 or f["dep_cnt"] < 0: return bad
        return {"task_id": wf, "status": "valid", "total_claims": f["indep_cnt"] + f["dep_cnt"]}
    if wf == "pricing-page-extract":
        if not ok(f["plan"]) or type(f["usd_mo"]) is not int or f["usd_mo"] < 0: return bad
        return {"task_id": wf, "status": "valid", "plan": f["plan"].strip().lower(), "usd_yr": f["usd_mo"] * 12}
    if wf == "release-matrix-compare":
        if type(f["feat_a"]) is not int or type(f["feat_b"]) is not int or f["feat_a"] < 0 or f["feat_b"] < 0: return bad
        return {"task_id": wf, "status": "valid", "feat_delta": f["feat_b"] - f["feat_a"]}
    if wf == "robots-txt-rule-test":
        if type(f["blocked"]) is not bool or not ok(f["path"]) or not f["path"].startswith("/"): return bad
        return {"task_id": wf, "status": "valid", "verdict": "disallow" if f["blocked"] else "allow"}
    if wf == "rss-feed-digest":
        if type(f["item_cnt"]) is not int or f["item_cnt"] < 0 or not ok(f["topic"]): return bad
        return {"task_id": wf, "status": "valid", "item_cnt": f["item_cnt"], "topic": f["topic"].strip().lower()}
    if wf == "sec-filing-table-extract":
        if type(f["rev_m"]) is not int or type(f["cogs_m"]) is not int or f["rev_m"] < 0 or f["cogs_m"] < 0: return bad
        return {"task_id": wf, "status": "valid", "gross_profit_m": f["rev_m"] - f["cogs_m"]}
    if wf == "sitemap-url-audit":
        if type(f["http_cnt"]) is not int or type(f["dup_cnt"]) is not int or f["http_cnt"] < 0 or f["dup_cnt"] < 0: return bad
        return {"task_id": wf, "status": "valid", "sitemap_ok": f["http_cnt"] == 0 and f["dup_cnt"] == 0}
    if wf == "url-utm-clean":
        if type(f["utm_cnt"]) is not int or type(f["kept_params"]) is not int or f["utm_cnt"] < 0 or f["kept_params"] < 0: return bad
        return {"task_id": wf, "status": "valid", "stripped_cnt": f["utm_cnt"], "clean": f["utm_cnt"] == 0}
    return bad

CHECKERS = {k: _exp_mx04 for k in REQ_SCHEMA}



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
            if k in bullets:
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
            return ["FIX: Wrong workflow slug; re-read every word of the memo Subject line and pick the exact matching row in SKILL.md."]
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
