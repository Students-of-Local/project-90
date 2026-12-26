#!/usr/bin/env python3
"""Independent checker for n91-cx-crm-03."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'running a/b tests metadata vs sample targets to premature-peeking stop block': 'cx-ab-horizon-peeking-guard', 'ga4 landing-page query log csv to uppercase utm drift & email-in-url pii leak': 'cx-utm-pii-casing-rogue-audit', 'marketing-to-checkout cross-domain journey log to broken _gl session stitch': 'cx-crossdomain-linker-audit', 'referral invite funnel csv (users, invites, signups) to k-factor & cycle math': 'cx-viral-k-factor-cohort-calc', 'app store / play console weekly keyword rank & store-listing cvr csv to diff': 'cx-aso-rank-cvr-weekly-diff', 'pricing-page clickstream & checkout csv to annual-toggle & plan-tier mix calc': 'cx-pricing-page-annual-split', 'bitly/shortlink campaign manifest csv to destination url & utm tag parity qa': 'cx-social-shortlink-utm-audit', 'creator campaign tracker + post captions json to ftc #ad disclosure & live qa': 'cx-influencer-ftc-deliverable', 'media sponsorship io guaranteed impressions vs delivered ad logs to make-good': 'cx-sponsor-makegood-impr-calc', 'google/meta/linkedin/gtm user permissions vs hr active roster to orphan access': 'cx-ad-acct-rbac-access-audit', 'channel marginal roas curves + monthly budget cap to constrained spend plan': 'cx-channel-budget-roas-cap', 'meta/tiktok/yt video retention csv (impr, 3s, 15s, thruplay) to hook/hold rate': 'cx-video-hook-hold-rate-calc', 'freemium user paywall-impression & upgrade events csv to trigger cvr & lag': 'cx-paywall-trigger-conv-lag', 'new-signup onboarding checklist telemetry csv to step completion & d30 retain': 'cx-activation-checklist-funnel', 'launch waitlist signup & verified-referral log to rank & invite wave batch': 'cx-waitlist-referral-pos-math', 'in-app growth banners, nps surveys & modals config json to route-collision qa': 'cx-inapp-modal-collision-lint', 'marketing landing-page a/b counts split by device/browser to segment srm chi2': 'cx-ab-test-srm-segment-audit', 'e-commerce filtered category urls crawl csv to canonical-to-root & param rule': 'cx-ecom-facet-canonical-qa', 'out-of-stock / retired pdp urls + stock eta csv to 200/301/410 policy audit': 'cx-oos-product-http-policy', 'paginated category urls (?page=2..n) crawl dump to self-canonical & title qa': 'cx-category-page-canon-audit'}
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

def _v_peek(f: dict[str, Any]) -> dict[str, Any]:
    cur, tgt = f["current_n"], f["target_n"]
    if not bool(_ok_i(cur) and cur >= 0 and _ok_i(tgt) and tgt > 0): return _err("cx-ab-horizon-peeking-guard")
    return {"task_id": "cx-ab-horizon-peeking-guard", "status": "valid", "block_stop": cur < tgt, "pct_complete": (cur * 100) // tgt}

def _v_utm_pii(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["params"]
    if not _ok_s(raw): return _err("cx-utm-pii-casing-rogue-audit")
    rs = _tbl(raw, "=", 2)
    if rs is None: return _err("cx-utm-pii-casing-rogue-audit")
    upper = sum(1 for k, v in rs if k.lower().startswith("utm_") and v != v.lower())
    pii = sum(1 for _, v in rs if "@" in v)
    return {"task_id": "cx-utm-pii-casing-rogue-audit", "status": "valid", "uppercase_drift": upper, "pii_hits": pii}

def _v_linker(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["hops"]
    if not _ok_s(raw): return _err("cx-crossdomain-linker-audit")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("cx-crossdomain-linker-audit")
    broken = sum(1 for _, st in rs if st.lower() != "ok")
    return {"task_id": "cx-crossdomain-linker-audit", "status": "valid", "hop_count": len(rs), "broken_count": broken}

def _v_kfactor(f: dict[str, Any]) -> dict[str, Any]:
    users, invites, signups = f["users"], f["invites"], f["signups"]
    if not bool(_ok_i(users) and users > 0 and _ok_i(invites) and invites >= 0 and _ok_i(signups) and 0 <= signups <= invites): return _err("cx-viral-k-factor-cohort-calc")
    return {"task_id": "cx-viral-k-factor-cohort-calc", "status": "valid", "k_bps": (signups * 100) // users, "viral": signups >= users}

def _v_aso(f: dict[str, Any]) -> dict[str, Any]:
    prev_r, curr_r = f["prev_rank"], f["curr_rank"]
    if not bool(_ok_i(prev_r) and prev_r >= 1 and _ok_i(curr_r) and curr_r >= 1): return _err("cx-aso-rank-cvr-weekly-diff")
    delta = prev_r - curr_r
    return {"task_id": "cx-aso-rank-cvr-weekly-diff", "status": "valid", "rank_gain": delta, "improved": delta > 0}

def _v_annual(f: dict[str, Any]) -> dict[str, Any]:
    ann, mon = f["annual_orders"], f["monthly_orders"]
    if not bool(_ok_i(ann) and ann >= 0 and _ok_i(mon) and mon >= 0 and ann + mon > 0): return _err("cx-pricing-page-annual-split")
    return {"task_id": "cx-pricing-page-annual-split", "status": "valid", "annual_pct": (ann * 100) // (ann + mon), "total_orders": ann + mon}

def _v_shortlink(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["links"]
    if not _ok_s(raw): return _err("cx-social-shortlink-utm-audit")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("cx-social-shortlink-utm-audit")
    ok_cnt = sum(1 for _, st in rs if st.lower() == "ok")
    return {"task_id": "cx-social-shortlink-utm-audit", "status": "valid", "link_count": len(rs), "parity_fail": len(rs) - ok_cnt}

def _v_ftc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["posts"]
    if not _ok_s(raw): return _err("cx-influencer-ftc-deliverable")
    ps = _items(raw)
    if ps is None: return _err("cx-influencer-ftc-deliverable")
    disc = sum(1 for p in ps if "#ad" in p.lower() or "#sponsored" in p.lower())
    return {"task_id": "cx-influencer-ftc-deliverable", "status": "valid", "post_count": len(ps), "compliant_count": disc}

def _v_makegood(f: dict[str, Any]) -> dict[str, Any]:
    guar, deliv = f["guaranteed_impr"], f["delivered_impr"]
    if not bool(_ok_i(guar) and guar > 0 and _ok_i(deliv) and deliv >= 0): return _err("cx-sponsor-makegood-impr-calc")
    return {"task_id": "cx-sponsor-makegood-impr-calc", "status": "valid", "shortfall_impr": max(0, guar - deliv), "makegood_needed": deliv < guar}

def _v_rbac(f: dict[str, Any]) -> dict[str, Any]:
    acct_s, hr_s = f["acct_users"], f["hr_active"]
    if not bool(_ok_s(acct_s) and _ok_s(hr_s)): return _err("cx-ad-acct-rbac-access-audit")
    al, hl = _items(acct_s), _items(hr_s)
    if al is None or hl is None: return _err("cx-ad-acct-rbac-access-audit")
    orph = len(set(al) - set(hl))
    return {"task_id": "cx-ad-acct-rbac-access-audit", "status": "valid", "orphan_count": orph, "clean": orph == 0}

def _v_budget(f: dict[str, Any]) -> dict[str, Any]:
    raw, cap = f["spends"], f["cap_usd"]
    if not bool(_ok_s(raw) and _ok_i(cap) and cap >= 0): return _err("cx-channel-budget-roas-cap")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("cx-channel-budget-roas-cap")
    tot = 0
    for _, amt_s in rs:
        amt = _to_int(amt_s)
        if amt is None or amt < 0: return _err("cx-channel-budget-roas-cap")
        tot += amt
    return {"task_id": "cx-channel-budget-roas-cap", "status": "valid", "total_spend": tot, "within_cap": tot <= cap}

def _v_video(f: dict[str, Any]) -> dict[str, Any]:
    impr, v3, v15 = f["impressions"], f["views_3s"], f["views_15s"]
    if not bool(_ok_i(impr) and impr > 0 and _ok_i(v3) and 0 <= v3 <= impr and _ok_i(v15) and 0 <= v15 <= v3): return _err("cx-video-hook-hold-rate-calc")
    return {"task_id": "cx-video-hook-hold-rate-calc", "status": "valid", "hook_pct": (v3 * 100) // impr, "hold_pct": (v15 * 100) // v3 if v3 > 0 else 0}

def _v_paywall(f: dict[str, Any]) -> dict[str, Any]:
    views, upg = f["impressions"], f["upgrades"]
    if not bool(_ok_i(views) and views > 0 and _ok_i(upg) and 0 <= upg <= views): return _err("cx-paywall-trigger-conv-lag")
    return {"task_id": "cx-paywall-trigger-conv-lag", "status": "valid", "cvr_bps": (upg * 10000) // views}

def _v_activ(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["steps"]
    if not _ok_s(raw): return _err("cx-activation-checklist-funnel")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("cx-activation-checklist-funnel")
    done = sum(1 for _, st in rs if st.lower() == "done")
    return {"task_id": "cx-activation-checklist-funnel", "status": "valid", "done_count": done, "completion_pct": (done * 100) // len(rs)}

def _v_waitlist(f: dict[str, Any]) -> dict[str, Any]:
    pos, refs = f["base_pos"], f["verified_refs"]
    if not bool(_ok_i(pos) and pos >= 1 and _ok_i(refs) and refs >= 0): return _err("cx-waitlist-referral-pos-math")
    return {"task_id": "cx-waitlist-referral-pos-math", "status": "valid", "new_pos": max(1, pos - refs * 5)}

def _v_modal(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["routes"]
    if not _ok_s(raw): return _err("cx-inapp-modal-collision-lint")
    rs = _items(raw)
    if rs is None: return _err("cx-inapp-modal-collision-lint")
    dups = len(rs) - len(set(rs))
    return {"task_id": "cx-inapp-modal-collision-lint", "status": "valid", "collision_count": dups, "clean": dups == 0}

def _v_srm(f: dict[str, Any]) -> dict[str, Any]:
    ctrl, var = f["control_n"], f["variant_n"]
    if not bool(_ok_i(ctrl) and ctrl > 0 and _ok_i(var) and var > 0): return _err("cx-ab-test-srm-segment-audit")
    tot = ctrl + var
    diff_pct = (abs(ctrl - var) * 100) // tot
    return {"task_id": "cx-ab-test-srm-segment-audit", "status": "valid", "imbalance_pct": diff_pct, "srm_alert": diff_pct > 5}

def _v_facet(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["urls"]
    if not _ok_s(raw): return _err("cx-ecom-facet-canonical-qa")
    us = _items(raw)
    if us is None: return _err("cx-ecom-facet-canonical-qa")
    filt = sum(1 for u in us if "?" in u)
    return {"task_id": "cx-ecom-facet-canonical-qa", "status": "valid", "url_count": len(us), "filtered_count": filt}

def _v_oos(f: dict[str, Any]) -> dict[str, Any]:
    in_stock, eta_days = f["in_stock"], f["restock_days"]
    if not bool(type(in_stock) is bool and _ok_i(eta_days) and eta_days >= 0): return _err("cx-oos-product-http-policy")
    code = 200 if in_stock else (301 if eta_days <= 30 else 410)
    return {"task_id": "cx-oos-product-http-policy", "status": "valid", "http_policy": code}

def _v_canon(f: dict[str, Any]) -> dict[str, Any]:
    page, self_ref = f["page_num"], f["self_canonical"]
    if not bool(_ok_i(page) and page >= 1 and type(self_ref) is bool): return _err("cx-category-page-canon-audit")
    return {"task_id": "cx-category-page-canon-audit", "status": "valid", "seo_ok": self_ref, "paginated": page > 1}

DISPATCH = {
    "cx-ab-horizon-peeking-guard": (("current_n", "target_n"), _v_peek),
    "cx-utm-pii-casing-rogue-audit": (("params",), _v_utm_pii),
    "cx-crossdomain-linker-audit": (("hops",), _v_linker),
    "cx-viral-k-factor-cohort-calc": (("invites", "signups", "users"), _v_kfactor),
    "cx-aso-rank-cvr-weekly-diff": (("curr_rank", "prev_rank"), _v_aso),
    "cx-pricing-page-annual-split": (("annual_orders", "monthly_orders"), _v_annual),
    "cx-social-shortlink-utm-audit": (("links",), _v_shortlink),
    "cx-influencer-ftc-deliverable": (("posts",), _v_ftc),
    "cx-sponsor-makegood-impr-calc": (("delivered_impr", "guaranteed_impr"), _v_makegood),
    "cx-ad-acct-rbac-access-audit": (("acct_users", "hr_active"), _v_rbac),
    "cx-channel-budget-roas-cap": (("cap_usd", "spends"), _v_budget),
    "cx-video-hook-hold-rate-calc": (("impressions", "views_15s", "views_3s"), _v_video),
    "cx-paywall-trigger-conv-lag": (("impressions", "upgrades"), _v_paywall),
    "cx-activation-checklist-funnel": (("steps",), _v_activ),
    "cx-waitlist-referral-pos-math": (("base_pos", "verified_refs"), _v_waitlist),
    "cx-inapp-modal-collision-lint": (("routes",), _v_modal),
    "cx-ab-test-srm-segment-audit": (("control_n", "variant_n"), _v_srm),
    "cx-ecom-facet-canonical-qa": (("urls",), _v_facet),
    "cx-oos-product-http-policy": (("in_stock", "restock_days"), _v_oos),
    "cx-category-page-canon-audit": (("page_num", "self_canonical"), _v_canon),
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
    rt = check_runtime(case_or_input, output_text)
    if rt:
        return rt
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
