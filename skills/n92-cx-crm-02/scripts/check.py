#!/usr/bin/env python3
"""Independent checker for n92-cx-crm-02."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'feature-flag prerequisite dependency json to cycle & contradictory rollout qa': 'cx-flag-dependency-dag-check', 'merged feature prs csv vs customer-facing release notes markdown to miss check': 'cx-release-notes-pr-coverage', 'api v1->v2 openapi diff vs developer changelog markdown to undocumented break': 'cx-changelog-openapi-parity', 'beta feature telemetry, support tickets & docs checklist to ga readiness score': 'cx-beta-to-ga-readiness-qa', 'canary vs baseline slo error-budget burn-rate (1h/6h) json to auto-abort gate': 'cx-canary-burn-rate-halt-gate', 'multi-language sdk release manifest (npm/pypi/crates/go) to semver & sha qa': 'cx-sdk-release-pkg-parity', 'production hotfix release tag commits vs main branch history to regression qa': 'cx-hotfix-branch-parity-qa', 'org-level workspace usage & active collaborator csv to product-qualified score': 'cx-pqa-multiuser-score-calc', 'historical customer seat & api-unit csv + hybrid price model to arr simulator': 'cx-hybrid-seat-usage-sim', 'paid add-on module purchase log vs bundled enterprise tier upgrades to diff': 'cx-addon-attach-cannibal-calc', 'ai feature token logs + credit-pack pricing json to per-action margin & burn': 'cx-ai-credit-burn-margin-calc', 'raw usage meter log + billing unit rules (1k-req / gb-hr / active-seat) to bill': 'cx-billing-unit-round-sim', 'active saas accounts + renewal notice rules to compliant price-hike date csv': 'cx-price-hike-notice-cohort', 'numbered prd requirements (req-01..n) + qa test-plan csv to 100% trace matrix': 'cx-prd-req-test-trace-map', 'open/closed card-sorting participant json to pairwise similarity % matrix': 'cx-cardsort-ia-matrix-calc', 'figma library component/variant export vs storybook registry json to parity diff': 'cx-figma-code-component-diff', 'product ui en/de/fr/ja/ar i18n json bundles to icu syntax & ui overflow check': 'cx-i18n-icu-length-overflow', 'product/architecture rfc & adr markdown docs to required section & owner lint': 'cx-adr-rfc-section-lint', 'canny, intercom, slack & gong feature requests csv to canonical theme rollup': 'cx-voc-multichannel-dedupe', 'closed-lost & churned exit-survey feature gaps + arr csv to lost-arr ranking': 'cx-feature-churn-arr-tally'}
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


def _v_flagdag(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["deps"]
    if not _ok_s(raw): return _err("cx-flag-dependency-dag-check")
    rs = _tbl(raw, ">", 2)
    if rs is None: return _err("cx-flag-dependency-dag-check")
    return {"task_id": "cx-flag-dependency-dag-check", "status": "valid", "edge_count": len(rs), "has_cycle": _cycle_found(rs)}

def _v_relnotes(f: dict[str, Any]) -> dict[str, Any]:
    prs_s, notes_s = f["merged_prs"], f["noted_prs"]
    if not bool(_ok_s(prs_s) and _ok_s(notes_s)): return _err("cx-release-notes-pr-coverage")
    pl, nl = _items(prs_s), _items(notes_s)
    if pl is None or nl is None: return _err("cx-release-notes-pr-coverage")
    miss = len(set(pl) - set(nl))
    return {"task_id": "cx-release-notes-pr-coverage", "status": "valid", "missing_count": miss, "complete": miss == 0}

def _v_changelog(f: dict[str, Any]) -> dict[str, Any]:
    brk_s, doc_s = f["breaking_changes"], f["changelog_items"]
    if not bool(_ok_s(brk_s) and _ok_s(doc_s)): return _err("cx-changelog-openapi-parity")
    bl, dl = _items(brk_s), _items(doc_s)
    if bl is None or dl is None: return _err("cx-changelog-openapi-parity")
    undoc = len(set(bl) - set(dl))
    return {"task_id": "cx-changelog-openapi-parity", "status": "valid", "undocumented": undoc, "parity_ok": undoc == 0}

def _v_ga(f: dict[str, Any]) -> dict[str, Any]:
    bugs, docs_ok = f["open_p1_bugs"], f["docs_complete"]
    if not bool(_ok_i(bugs) and bugs >= 0 and type(docs_ok) is bool): return _err("cx-beta-to-ga-readiness-qa")
    return {"task_id": "cx-beta-to-ga-readiness-qa", "status": "valid", "ga_ready": bugs == 0 and docs_ok}

def _v_canary(f: dict[str, Any]) -> dict[str, Any]:
    b1, b6 = f["burn_1h_x10"], f["burn_6h_x10"]
    if not bool(_ok_i(b1) and b1 >= 0 and _ok_i(b6) and b6 >= 0): return _err("cx-canary-burn-rate-halt-gate")
    return {"task_id": "cx-canary-burn-rate-halt-gate", "status": "valid", "abort": b1 >= 140 or b6 >= 60}

def _v_sdk(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["versions"]
    if not _ok_s(raw): return _err("cx-sdk-release-pkg-parity")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("cx-sdk-release-pkg-parity")
    vs = {v for _, v in rs}
    return {"task_id": "cx-sdk-release-pkg-parity", "status": "valid", "pkg_count": len(rs), "in_sync": len(vs) == 1}

def _v_hotfix(f: dict[str, Any]) -> dict[str, Any]:
    hf_s, mn_s = f["hotfix_commits"], f["main_commits"]
    if not bool(_ok_s(hf_s) and _ok_s(mn_s)): return _err("cx-hotfix-branch-parity-qa")
    hl, ml = _items(hf_s), _items(mn_s)
    if hl is None or ml is None: return _err("cx-hotfix-branch-parity-qa")
    miss = len(set(hl) - set(ml))
    return {"task_id": "cx-hotfix-branch-parity-qa", "status": "valid", "missing_on_main": miss, "clean": miss == 0}

def _v_pqa(f: dict[str, Any]) -> dict[str, Any]:
    seats, feats = f["active_users"], f["core_features"]
    if not bool(_ok_i(seats) and seats >= 0 and _ok_i(feats) and feats >= 0): return _err("cx-pqa-multiuser-score-calc")
    score = seats * 10 + feats * 15
    return {"task_id": "cx-pqa-multiuser-score-calc", "status": "valid", "pqa_score": score, "qualified": score >= 80}

def _v_hybrid(f: dict[str, Any]) -> dict[str, Any]:
    seats, seat_c, units, unit_c = f["seats"], f["seat_cents"], f["api_units"], f["unit_cents"]
    if not bool(_ok_i(seats) and _ok_i(seat_c) and _ok_i(units) and _ok_i(unit_c)): return _err("cx-hybrid-seat-usage-sim")
    return {"task_id": "cx-hybrid-seat-usage-sim", "status": "valid", "total_cents": seats * seat_c + units * unit_c}

def _v_addon(f: dict[str, Any]) -> dict[str, Any]:
    addon_m, upg_m = f["addon_mrr"], f["cannibal_mrr"]
    if not bool(_ok_i(addon_m) and addon_m >= 0 and _ok_i(upg_m) and upg_m >= 0): return _err("cx-addon-attach-cannibal-calc")
    return {"task_id": "cx-addon-attach-cannibal-calc", "status": "valid", "net_mrr": addon_m - upg_m}

def _v_aicred(f: dict[str, Any]) -> dict[str, Any]:
    rev, cost = f["credit_cents"], f["token_cost_cents"]
    if not bool(_ok_i(rev) and rev > 0 and _ok_i(cost) and cost >= 0): return _err("cx-ai-credit-burn-margin-calc")
    return {"task_id": "cx-ai-credit-burn-margin-calc", "status": "valid", "margin_cents": rev - cost, "margin_pct": ((rev - cost) * 100) // rev}

def _v_billround(f: dict[str, Any]) -> dict[str, Any]:
    raw_u, step = f["raw_units"], f["unit_step"]
    if not bool(_ok_i(raw_u) and raw_u >= 0 and _ok_i(step) and step >= 1): return _err("cx-billing-unit-round-sim")
    return {"task_id": "cx-billing-unit-round-sim", "status": "valid", "billed_units": ((raw_u + step - 1) // step) * step}

def _v_hike(f: dict[str, Any]) -> dict[str, Any]:
    days_left, req_days = f["days_to_renew"], f["notice_days"]
    if not bool(_ok_i(days_left) and days_left >= 0 and _ok_i(req_days) and req_days >= 1): return _err("cx-price-hike-notice-cohort")
    return {"task_id": "cx-price-hike-notice-cohort", "status": "valid", "eligible": days_left >= req_days}

def _v_trace(f: dict[str, Any]) -> dict[str, Any]:
    req_s, tst_s = f["reqs"], f["tested_reqs"]
    if not bool(_ok_s(req_s) and _ok_s(tst_s)): return _err("cx-prd-req-test-trace-map")
    rl, tl = _items(req_s), _items(tst_s)
    if rl is None or tl is None: return _err("cx-prd-req-test-trace-map")
    miss = len(set(rl) - set(tl))
    return {"task_id": "cx-prd-req-test-trace-map", "status": "valid", "untested_count": miss, "full_trace": miss == 0}

def _v_cardsort(f: dict[str, Any]) -> dict[str, Any]:
    together, total = f["paired_count"], f["participants"]
    if not bool(_ok_i(together) and together >= 0 and _ok_i(total) and total >= 1 and together <= total): return _err("cx-cardsort-ia-matrix-calc")
    return {"task_id": "cx-cardsort-ia-matrix-calc", "status": "valid", "similarity_pct": (together * 100) // total}

def _v_figma(f: dict[str, Any]) -> dict[str, Any]:
    fig_s, sb_s = f["figma_comps"], f["storybook_comps"]
    if not bool(_ok_s(fig_s) and _ok_s(sb_s)): return _err("cx-figma-code-component-diff")
    fl, sl = _items(fig_s), _items(sb_s)
    if fl is None or sl is None: return _err("cx-figma-code-component-diff")
    return {"task_id": "cx-figma-code-component-diff", "status": "valid", "missing_in_code": len(set(fl) - set(sl)), "missing_in_figma": len(set(sl) - set(fl))}

def _v_i18n_len(f: dict[str, Any]) -> dict[str, Any]:
    src_len, loc_len, max_len = f["src_chars"], f["loc_chars"], f["max_chars"]
    if not bool(_ok_i(src_len) and src_len >= 0 and _ok_i(loc_len) and loc_len >= 0 and _ok_i(max_len) and max_len >= 1): return _err("cx-i18n-icu-length-overflow")
    return {"task_id": "cx-i18n-icu-length-overflow", "status": "valid", "overflow_chars": max(0, loc_len - max_len), "fits": loc_len <= max_len}

def _v_adr(f: dict[str, Any]) -> dict[str, Any]:
    raw, has_owner = f["sections"], f["has_owner"]
    if not bool(_ok_s(raw) and type(has_owner) is bool): return _err("cx-adr-rfc-section-lint")
    ss = {s.lower() for s in (_items(raw) or [])}
    req = {"context", "decision", "consequences"}
    miss = len(req - ss)
    return {"task_id": "cx-adr-rfc-section-lint", "status": "valid", "missing_sections": miss, "valid_adr": miss == 0 and has_owner}

def _v_voc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["themes"]
    if not _ok_s(raw): return _err("cx-voc-multichannel-dedupe")
    ts = _items(raw)
    if ts is None: return _err("cx-voc-multichannel-dedupe")
    return {"task_id": "cx-voc-multichannel-dedupe", "status": "valid", "total_mentions": len(ts), "unique_themes": len(set(ts))}

def _v_churn_arr(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["gaps"]
    if not _ok_s(raw): return _err("cx-feature-churn-arr-tally")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("cx-feature-churn-arr-tally")
    tot = 0
    for _, arr_s in rs:
        a = _to_int(arr_s)
        if a is None or a < 0: return _err("cx-feature-churn-arr-tally")
        tot += a
    return {"task_id": "cx-feature-churn-arr-tally", "status": "valid", "lost_arr_usd": tot, "gap_count": len(rs)}


DISPATCH = {
    "cx-flag-dependency-dag-check": (("deps",), _v_flagdag),
    "cx-release-notes-pr-coverage": (("merged_prs", "noted_prs"), _v_relnotes),
    "cx-changelog-openapi-parity": (("breaking_changes", "changelog_items"), _v_changelog),
    "cx-beta-to-ga-readiness-qa": (("docs_complete", "open_p1_bugs"), _v_ga),
    "cx-canary-burn-rate-halt-gate": (("burn_1h_x10", "burn_6h_x10"), _v_canary),
    "cx-sdk-release-pkg-parity": (("versions",), _v_sdk),
    "cx-hotfix-branch-parity-qa": (("hotfix_commits", "main_commits"), _v_hotfix),
    "cx-pqa-multiuser-score-calc": (("active_users", "core_features"), _v_pqa),
    "cx-hybrid-seat-usage-sim": (("api_units", "seat_cents", "seats", "unit_cents"), _v_hybrid),
    "cx-addon-attach-cannibal-calc": (("addon_mrr", "cannibal_mrr"), _v_addon),
    "cx-ai-credit-burn-margin-calc": (("credit_cents", "token_cost_cents"), _v_aicred),
    "cx-billing-unit-round-sim": (("raw_units", "unit_step"), _v_billround),
    "cx-price-hike-notice-cohort": (("days_to_renew", "notice_days"), _v_hike),
    "cx-prd-req-test-trace-map": (("reqs", "tested_reqs"), _v_trace),
    "cx-cardsort-ia-matrix-calc": (("paired_count", "participants"), _v_cardsort),
    "cx-figma-code-component-diff": (("figma_comps", "storybook_comps"), _v_figma),
    "cx-i18n-icu-length-overflow": (("loc_chars", "max_chars", "src_chars"), _v_i18n_len),
    "cx-adr-rfc-section-lint": (("has_owner", "sections"), _v_adr),
    "cx-voc-multichannel-dedupe": (("themes",), _v_voc),
    "cx-feature-churn-arr-tally": (("gaps",), _v_churn_arr),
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
