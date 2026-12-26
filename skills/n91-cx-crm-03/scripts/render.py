#!/usr/bin/env python3
"""Deterministic renderer for n91-cx-crm-03."""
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

def _c_peek(f: dict[str, Any]) -> dict[str, Any]:
    cur, tgt = f["current_n"], f["target_n"]
    if not (_is_int(cur) and cur >= 0 and _is_int(tgt) and tgt > 0): return _bad("cx-ab-horizon-peeking-guard")
    return {"task_id": "cx-ab-horizon-peeking-guard", "status": "valid", "block_stop": cur < tgt, "pct_complete": (cur * 100) // tgt}

def _c_utm_pii(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["params"]
    if not _is_str(raw): return _bad("cx-utm-pii-casing-rogue-audit")
    rs = _rows(raw, "=", 2)
    if rs is None: return _bad("cx-utm-pii-casing-rogue-audit")
    upper = sum(1 for k, v in rs if k.lower().startswith("utm_") and v != v.lower())
    pii = sum(1 for _, v in rs if "@" in v)
    return {"task_id": "cx-utm-pii-casing-rogue-audit", "status": "valid", "uppercase_drift": upper, "pii_hits": pii}

def _c_linker(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["hops"]
    if not _is_str(raw): return _bad("cx-crossdomain-linker-audit")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("cx-crossdomain-linker-audit")
    broken = sum(1 for _, st in rs if st.lower() != "ok")
    return {"task_id": "cx-crossdomain-linker-audit", "status": "valid", "hop_count": len(rs), "broken_count": broken}

def _c_kfactor(f: dict[str, Any]) -> dict[str, Any]:
    users, invites, signups = f["users"], f["invites"], f["signups"]
    if not (_is_int(users) and users > 0 and _is_int(invites) and invites >= 0 and _is_int(signups) and 0 <= signups <= invites): return _bad("cx-viral-k-factor-cohort-calc")
    return {"task_id": "cx-viral-k-factor-cohort-calc", "status": "valid", "k_bps": (signups * 100) // users, "viral": signups >= users}

def _c_aso(f: dict[str, Any]) -> dict[str, Any]:
    prev_r, curr_r = f["prev_rank"], f["curr_rank"]
    if not (_is_int(prev_r) and prev_r >= 1 and _is_int(curr_r) and curr_r >= 1): return _bad("cx-aso-rank-cvr-weekly-diff")
    delta = prev_r - curr_r
    return {"task_id": "cx-aso-rank-cvr-weekly-diff", "status": "valid", "rank_gain": delta, "improved": delta > 0}

def _c_annual(f: dict[str, Any]) -> dict[str, Any]:
    ann, mon = f["annual_orders"], f["monthly_orders"]
    if not (_is_int(ann) and ann >= 0 and _is_int(mon) and mon >= 0 and ann + mon > 0): return _bad("cx-pricing-page-annual-split")
    return {"task_id": "cx-pricing-page-annual-split", "status": "valid", "annual_pct": (ann * 100) // (ann + mon), "total_orders": ann + mon}

def _c_shortlink(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["links"]
    if not _is_str(raw): return _bad("cx-social-shortlink-utm-audit")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("cx-social-shortlink-utm-audit")
    ok_cnt = sum(1 for _, st in rs if st.lower() == "ok")
    return {"task_id": "cx-social-shortlink-utm-audit", "status": "valid", "link_count": len(rs), "parity_fail": len(rs) - ok_cnt}

def _c_ftc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["posts"]
    if not _is_str(raw): return _bad("cx-influencer-ftc-deliverable")
    ps = _list(raw)
    if ps is None: return _bad("cx-influencer-ftc-deliverable")
    disc = sum(1 for p in ps if "#ad" in p.lower() or "#sponsored" in p.lower())
    return {"task_id": "cx-influencer-ftc-deliverable", "status": "valid", "post_count": len(ps), "compliant_count": disc}

def _c_makegood(f: dict[str, Any]) -> dict[str, Any]:
    guar, deliv = f["guaranteed_impr"], f["delivered_impr"]
    if not (_is_int(guar) and guar > 0 and _is_int(deliv) and deliv >= 0): return _bad("cx-sponsor-makegood-impr-calc")
    return {"task_id": "cx-sponsor-makegood-impr-calc", "status": "valid", "shortfall_impr": max(0, guar - deliv), "makegood_needed": deliv < guar}

def _c_rbac(f: dict[str, Any]) -> dict[str, Any]:
    acct_s, hr_s = f["acct_users"], f["hr_active"]
    if not (_is_str(acct_s) and _is_str(hr_s)): return _bad("cx-ad-acct-rbac-access-audit")
    al, hl = _list(acct_s), _list(hr_s)
    if al is None or hl is None: return _bad("cx-ad-acct-rbac-access-audit")
    orph = len(set(al) - set(hl))
    return {"task_id": "cx-ad-acct-rbac-access-audit", "status": "valid", "orphan_count": orph, "clean": orph == 0}

def _c_budget(f: dict[str, Any]) -> dict[str, Any]:
    raw, cap = f["spends"], f["cap_usd"]
    if not (_is_str(raw) and _is_int(cap) and cap >= 0): return _bad("cx-channel-budget-roas-cap")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("cx-channel-budget-roas-cap")
    tot = 0
    for _, amt_s in rs:
        amt = _as_int(amt_s)
        if amt is None or amt < 0: return _bad("cx-channel-budget-roas-cap")
        tot += amt
    return {"task_id": "cx-channel-budget-roas-cap", "status": "valid", "total_spend": tot, "within_cap": tot <= cap}

def _c_video(f: dict[str, Any]) -> dict[str, Any]:
    impr, v3, v15 = f["impressions"], f["views_3s"], f["views_15s"]
    if not (_is_int(impr) and impr > 0 and _is_int(v3) and 0 <= v3 <= impr and _is_int(v15) and 0 <= v15 <= v3): return _bad("cx-video-hook-hold-rate-calc")
    return {"task_id": "cx-video-hook-hold-rate-calc", "status": "valid", "hook_pct": (v3 * 100) // impr, "hold_pct": (v15 * 100) // v3 if v3 > 0 else 0}

def _c_paywall(f: dict[str, Any]) -> dict[str, Any]:
    views, upg = f["impressions"], f["upgrades"]
    if not (_is_int(views) and views > 0 and _is_int(upg) and 0 <= upg <= views): return _bad("cx-paywall-trigger-conv-lag")
    return {"task_id": "cx-paywall-trigger-conv-lag", "status": "valid", "cvr_bps": (upg * 10000) // views}

def _c_activ(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["steps"]
    if not _is_str(raw): return _bad("cx-activation-checklist-funnel")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("cx-activation-checklist-funnel")
    done = sum(1 for _, st in rs if st.lower() == "done")
    return {"task_id": "cx-activation-checklist-funnel", "status": "valid", "done_count": done, "completion_pct": (done * 100) // len(rs)}

def _c_waitlist(f: dict[str, Any]) -> dict[str, Any]:
    pos, refs = f["base_pos"], f["verified_refs"]
    if not (_is_int(pos) and pos >= 1 and _is_int(refs) and refs >= 0): return _bad("cx-waitlist-referral-pos-math")
    return {"task_id": "cx-waitlist-referral-pos-math", "status": "valid", "new_pos": max(1, pos - refs * 5)}

def _c_modal(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["routes"]
    if not _is_str(raw): return _bad("cx-inapp-modal-collision-lint")
    rs = _list(raw)
    if rs is None: return _bad("cx-inapp-modal-collision-lint")
    dups = len(rs) - len(set(rs))
    return {"task_id": "cx-inapp-modal-collision-lint", "status": "valid", "collision_count": dups, "clean": dups == 0}

def _c_srm(f: dict[str, Any]) -> dict[str, Any]:
    ctrl, var = f["control_n"], f["variant_n"]
    if not (_is_int(ctrl) and ctrl > 0 and _is_int(var) and var > 0): return _bad("cx-ab-test-srm-segment-audit")
    tot = ctrl + var
    diff_pct = (abs(ctrl - var) * 100) // tot
    return {"task_id": "cx-ab-test-srm-segment-audit", "status": "valid", "imbalance_pct": diff_pct, "srm_alert": diff_pct > 5}

def _c_facet(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["urls"]
    if not _is_str(raw): return _bad("cx-ecom-facet-canonical-qa")
    us = _list(raw)
    if us is None: return _bad("cx-ecom-facet-canonical-qa")
    filt = sum(1 for u in us if "?" in u)
    return {"task_id": "cx-ecom-facet-canonical-qa", "status": "valid", "url_count": len(us), "filtered_count": filt}

def _c_oos(f: dict[str, Any]) -> dict[str, Any]:
    in_stock, eta_days = f["in_stock"], f["restock_days"]
    if not (type(in_stock) is bool and _is_int(eta_days) and eta_days >= 0): return _bad("cx-oos-product-http-policy")
    code = 200 if in_stock else (301 if eta_days <= 30 else 410)
    return {"task_id": "cx-oos-product-http-policy", "status": "valid", "http_policy": code}

def _c_canon(f: dict[str, Any]) -> dict[str, Any]:
    page, self_ref = f["page_num"], f["self_canonical"]
    if not (_is_int(page) and page >= 1 and type(self_ref) is bool): return _bad("cx-category-page-canon-audit")
    return {"task_id": "cx-category-page-canon-audit", "status": "valid", "seo_ok": self_ref, "paginated": page > 1}

SPECS = {
    "cx-ab-horizon-peeking-guard": (("current_n", "target_n"), _c_peek),
    "cx-utm-pii-casing-rogue-audit": (("params",), _c_utm_pii),
    "cx-crossdomain-linker-audit": (("hops",), _c_linker),
    "cx-viral-k-factor-cohort-calc": (("invites", "signups", "users"), _c_kfactor),
    "cx-aso-rank-cvr-weekly-diff": (("curr_rank", "prev_rank"), _c_aso),
    "cx-pricing-page-annual-split": (("annual_orders", "monthly_orders"), _c_annual),
    "cx-social-shortlink-utm-audit": (("links",), _c_shortlink),
    "cx-influencer-ftc-deliverable": (("posts",), _c_ftc),
    "cx-sponsor-makegood-impr-calc": (("delivered_impr", "guaranteed_impr"), _c_makegood),
    "cx-ad-acct-rbac-access-audit": (("acct_users", "hr_active"), _c_rbac),
    "cx-channel-budget-roas-cap": (("cap_usd", "spends"), _c_budget),
    "cx-video-hook-hold-rate-calc": (("impressions", "views_15s", "views_3s"), _c_video),
    "cx-paywall-trigger-conv-lag": (("impressions", "upgrades"), _c_paywall),
    "cx-activation-checklist-funnel": (("steps",), _c_activ),
    "cx-waitlist-referral-pos-math": (("base_pos", "verified_refs"), _c_waitlist),
    "cx-inapp-modal-collision-lint": (("routes",), _c_modal),
    "cx-ab-test-srm-segment-audit": (("control_n", "variant_n"), _c_srm),
    "cx-ecom-facet-canonical-qa": (("urls",), _c_facet),
    "cx-oos-product-http-policy": (("in_stock", "restock_days"), _c_oos),
    "cx-category-page-canon-audit": (("page_num", "self_canonical"), _c_canon),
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
