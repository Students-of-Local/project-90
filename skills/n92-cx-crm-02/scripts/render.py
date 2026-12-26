#!/usr/bin/env python3
"""Deterministic renderer for n92-cx-crm-02."""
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


def _c_flagdag(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["deps"]
    if not _is_str(raw): return _bad("cx-flag-dependency-dag-check")
    rs = _rows(raw, ">", 2)
    if rs is None: return _bad("cx-flag-dependency-dag-check")
    return {"task_id": "cx-flag-dependency-dag-check", "status": "valid", "edge_count": len(rs), "has_cycle": _has_cycle(rs)}

def _c_relnotes(f: dict[str, Any]) -> dict[str, Any]:
    prs_s, notes_s = f["merged_prs"], f["noted_prs"]
    if not (_is_str(prs_s) and _is_str(notes_s)): return _bad("cx-release-notes-pr-coverage")
    pl, nl = _list(prs_s), _list(notes_s)
    if pl is None or nl is None: return _bad("cx-release-notes-pr-coverage")
    miss = len(set(pl) - set(nl))
    return {"task_id": "cx-release-notes-pr-coverage", "status": "valid", "missing_count": miss, "complete": miss == 0}

def _c_changelog(f: dict[str, Any]) -> dict[str, Any]:
    brk_s, doc_s = f["breaking_changes"], f["changelog_items"]
    if not (_is_str(brk_s) and _is_str(doc_s)): return _bad("cx-changelog-openapi-parity")
    bl, dl = _list(brk_s), _list(doc_s)
    if bl is None or dl is None: return _bad("cx-changelog-openapi-parity")
    undoc = len(set(bl) - set(dl))
    return {"task_id": "cx-changelog-openapi-parity", "status": "valid", "undocumented": undoc, "parity_ok": undoc == 0}

def _c_ga(f: dict[str, Any]) -> dict[str, Any]:
    bugs, docs_ok = f["open_p1_bugs"], f["docs_complete"]
    if not (_is_int(bugs) and bugs >= 0 and type(docs_ok) is bool): return _bad("cx-beta-to-ga-readiness-qa")
    return {"task_id": "cx-beta-to-ga-readiness-qa", "status": "valid", "ga_ready": bugs == 0 and docs_ok}

def _c_canary(f: dict[str, Any]) -> dict[str, Any]:
    b1, b6 = f["burn_1h_x10"], f["burn_6h_x10"]
    if not (_is_int(b1) and b1 >= 0 and _is_int(b6) and b6 >= 0): return _bad("cx-canary-burn-rate-halt-gate")
    return {"task_id": "cx-canary-burn-rate-halt-gate", "status": "valid", "abort": b1 >= 140 or b6 >= 60}

def _c_sdk(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["versions"]
    if not _is_str(raw): return _bad("cx-sdk-release-pkg-parity")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("cx-sdk-release-pkg-parity")
    vs = {v for _, v in rs}
    return {"task_id": "cx-sdk-release-pkg-parity", "status": "valid", "pkg_count": len(rs), "in_sync": len(vs) == 1}

def _c_hotfix(f: dict[str, Any]) -> dict[str, Any]:
    hf_s, mn_s = f["hotfix_commits"], f["main_commits"]
    if not (_is_str(hf_s) and _is_str(mn_s)): return _bad("cx-hotfix-branch-parity-qa")
    hl, ml = _list(hf_s), _list(mn_s)
    if hl is None or ml is None: return _bad("cx-hotfix-branch-parity-qa")
    miss = len(set(hl) - set(ml))
    return {"task_id": "cx-hotfix-branch-parity-qa", "status": "valid", "missing_on_main": miss, "clean": miss == 0}

def _c_pqa(f: dict[str, Any]) -> dict[str, Any]:
    seats, feats = f["active_users"], f["core_features"]
    if not (_is_int(seats) and seats >= 0 and _is_int(feats) and feats >= 0): return _bad("cx-pqa-multiuser-score-calc")
    score = seats * 10 + feats * 15
    return {"task_id": "cx-pqa-multiuser-score-calc", "status": "valid", "pqa_score": score, "qualified": score >= 80}

def _c_hybrid(f: dict[str, Any]) -> dict[str, Any]:
    seats, seat_c, units, unit_c = f["seats"], f["seat_cents"], f["api_units"], f["unit_cents"]
    if not (_is_int(seats) and _is_int(seat_c) and _is_int(units) and _is_int(unit_c)): return _bad("cx-hybrid-seat-usage-sim")
    return {"task_id": "cx-hybrid-seat-usage-sim", "status": "valid", "total_cents": seats * seat_c + units * unit_c}

def _c_addon(f: dict[str, Any]) -> dict[str, Any]:
    addon_m, upg_m = f["addon_mrr"], f["cannibal_mrr"]
    if not (_is_int(addon_m) and addon_m >= 0 and _is_int(upg_m) and upg_m >= 0): return _bad("cx-addon-attach-cannibal-calc")
    return {"task_id": "cx-addon-attach-cannibal-calc", "status": "valid", "net_mrr": addon_m - upg_m}

def _c_aicred(f: dict[str, Any]) -> dict[str, Any]:
    rev, cost = f["credit_cents"], f["token_cost_cents"]
    if not (_is_int(rev) and rev > 0 and _is_int(cost) and cost >= 0): return _bad("cx-ai-credit-burn-margin-calc")
    return {"task_id": "cx-ai-credit-burn-margin-calc", "status": "valid", "margin_cents": rev - cost, "margin_pct": ((rev - cost) * 100) // rev}

def _c_billround(f: dict[str, Any]) -> dict[str, Any]:
    raw_u, step = f["raw_units"], f["unit_step"]
    if not (_is_int(raw_u) and raw_u >= 0 and _is_int(step) and step >= 1): return _bad("cx-billing-unit-round-sim")
    return {"task_id": "cx-billing-unit-round-sim", "status": "valid", "billed_units": ((raw_u + step - 1) // step) * step}

def _c_hike(f: dict[str, Any]) -> dict[str, Any]:
    days_left, req_days = f["days_to_renew"], f["notice_days"]
    if not (_is_int(days_left) and days_left >= 0 and _is_int(req_days) and req_days >= 1): return _bad("cx-price-hike-notice-cohort")
    return {"task_id": "cx-price-hike-notice-cohort", "status": "valid", "eligible": days_left >= req_days}

def _c_trace(f: dict[str, Any]) -> dict[str, Any]:
    req_s, tst_s = f["reqs"], f["tested_reqs"]
    if not (_is_str(req_s) and _is_str(tst_s)): return _bad("cx-prd-req-test-trace-map")
    rl, tl = _list(req_s), _list(tst_s)
    if rl is None or tl is None: return _bad("cx-prd-req-test-trace-map")
    miss = len(set(rl) - set(tl))
    return {"task_id": "cx-prd-req-test-trace-map", "status": "valid", "untested_count": miss, "full_trace": miss == 0}

def _c_cardsort(f: dict[str, Any]) -> dict[str, Any]:
    together, total = f["paired_count"], f["participants"]
    if not (_is_int(together) and together >= 0 and _is_int(total) and total >= 1 and together <= total): return _bad("cx-cardsort-ia-matrix-calc")
    return {"task_id": "cx-cardsort-ia-matrix-calc", "status": "valid", "similarity_pct": (together * 100) // total}

def _c_figma(f: dict[str, Any]) -> dict[str, Any]:
    fig_s, sb_s = f["figma_comps"], f["storybook_comps"]
    if not (_is_str(fig_s) and _is_str(sb_s)): return _bad("cx-figma-code-component-diff")
    fl, sl = _list(fig_s), _list(sb_s)
    if fl is None or sl is None: return _bad("cx-figma-code-component-diff")
    return {"task_id": "cx-figma-code-component-diff", "status": "valid", "missing_in_code": len(set(fl) - set(sl)), "missing_in_figma": len(set(sl) - set(fl))}

def _c_i18n_len(f: dict[str, Any]) -> dict[str, Any]:
    src_len, loc_len, max_len = f["src_chars"], f["loc_chars"], f["max_chars"]
    if not (_is_int(src_len) and src_len >= 0 and _is_int(loc_len) and loc_len >= 0 and _is_int(max_len) and max_len >= 1): return _bad("cx-i18n-icu-length-overflow")
    return {"task_id": "cx-i18n-icu-length-overflow", "status": "valid", "overflow_chars": max(0, loc_len - max_len), "fits": loc_len <= max_len}

def _c_adr(f: dict[str, Any]) -> dict[str, Any]:
    raw, has_owner = f["sections"], f["has_owner"]
    if not (_is_str(raw) and type(has_owner) is bool): return _bad("cx-adr-rfc-section-lint")
    ss = {s.lower() for s in (_list(raw) or [])}
    req = {"context", "decision", "consequences"}
    miss = len(req - ss)
    return {"task_id": "cx-adr-rfc-section-lint", "status": "valid", "missing_sections": miss, "valid_adr": miss == 0 and has_owner}

def _c_voc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["themes"]
    if not _is_str(raw): return _bad("cx-voc-multichannel-dedupe")
    ts = _list(raw)
    if ts is None: return _bad("cx-voc-multichannel-dedupe")
    return {"task_id": "cx-voc-multichannel-dedupe", "status": "valid", "total_mentions": len(ts), "unique_themes": len(set(ts))}

def _c_churn_arr(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["gaps"]
    if not _is_str(raw): return _bad("cx-feature-churn-arr-tally")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("cx-feature-churn-arr-tally")
    tot = 0
    for _, arr_s in rs:
        a = _as_int(arr_s)
        if a is None or a < 0: return _bad("cx-feature-churn-arr-tally")
        tot += a
    return {"task_id": "cx-feature-churn-arr-tally", "status": "valid", "lost_arr_usd": tot, "gap_count": len(rs)}


SPECS = {
    "cx-flag-dependency-dag-check": (("deps",), _c_flagdag),
    "cx-release-notes-pr-coverage": (("merged_prs", "noted_prs"), _c_relnotes),
    "cx-changelog-openapi-parity": (("breaking_changes", "changelog_items"), _c_changelog),
    "cx-beta-to-ga-readiness-qa": (("docs_complete", "open_p1_bugs"), _c_ga),
    "cx-canary-burn-rate-halt-gate": (("burn_1h_x10", "burn_6h_x10"), _c_canary),
    "cx-sdk-release-pkg-parity": (("versions",), _c_sdk),
    "cx-hotfix-branch-parity-qa": (("hotfix_commits", "main_commits"), _c_hotfix),
    "cx-pqa-multiuser-score-calc": (("active_users", "core_features"), _c_pqa),
    "cx-hybrid-seat-usage-sim": (("api_units", "seat_cents", "seats", "unit_cents"), _c_hybrid),
    "cx-addon-attach-cannibal-calc": (("addon_mrr", "cannibal_mrr"), _c_addon),
    "cx-ai-credit-burn-margin-calc": (("credit_cents", "token_cost_cents"), _c_aicred),
    "cx-billing-unit-round-sim": (("raw_units", "unit_step"), _c_billround),
    "cx-price-hike-notice-cohort": (("days_to_renew", "notice_days"), _c_hike),
    "cx-prd-req-test-trace-map": (("reqs", "tested_reqs"), _c_trace),
    "cx-cardsort-ia-matrix-calc": (("paired_count", "participants"), _c_cardsort),
    "cx-figma-code-component-diff": (("figma_comps", "storybook_comps"), _c_figma),
    "cx-i18n-icu-length-overflow": (("loc_chars", "max_chars", "src_chars"), _c_i18n_len),
    "cx-adr-rfc-section-lint": (("has_owner", "sections"), _c_adr),
    "cx-voc-multichannel-dedupe": (("themes",), _c_voc),
    "cx-feature-churn-arr-tally": (("gaps",), _c_churn_arr),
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
