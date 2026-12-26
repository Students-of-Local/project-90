#!/usr/bin/env python3
"""Independent clean-room verifier for n91-cx-crm-01 (zero AST dups with render.py)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any

TITLE_MAP: dict[str, str] = {
    "Customer store-credit wallet + cart items to policy-valid redemption & expiry JSON": "cx-store-credit-cart-apply",
    "Daily SKU zero-stock log + baseline velocity CSV to estimated lost revenue JSON": "cx-stockout-lost-sales-calc",
    "Multi-parcel order fulfillment JSON to line-quantity conservation & tracking check": "cx-split-shipment-line-tieout",
    "Store-grade A/B/C fixture capacities + assortment SKU list to allocation cap audit": "cx-store-assortment-cap-check",
    "Store-level SKU stock & sales-velocity CSV to surplus-to-stockout transfer plan": "cx-store-to-store-rebalance",
    "Customer & vendor SaaS contracts CSV to auto-renew opt-out deadline .ics pack": "cx-renewal-notice-cutoff-ics",
    "Customer expansion orders CSV to Seat-Upsell vs Cross-Sell vs Price-Uplift ARR": "cx-expansion-type-arr-bridge",
    "Consumption/metered monthly revenue CSV to committed base vs trailing run-rate": "cx-usage-arr-runrate-calc",
    "Quarterly Net-New ARR + prior-quarter S&M GAAP expense CSV to SaaS Magic Num": "cx-saas-magic-number-calc",
    "Free/trial workspace daily telemetry CSV to PQL threshold & AE routing JSON": "cx-pql-usage-trigger-eval",
    "Raw UTM query parameters CSV + channel taxonomy rules to CRM Lead Source": "cx-utm-to-lead-source-map",
    "Weekly 6sense/Bombora/G2 account intent signals CSV to deduplicated surge feed": "cx-abm-intent-surge-rollup",
    "AE travel & client-dinner expense CSV vs CRM opps to per-deal T&E cap audit": "cx-sales-te-policy-audit",
    "Site crawl inlinks & HTTP status CSV to 4xx broken-link & orphan-page report": "cx-crawl-4xx-broken-link-map",
    "Server crawl log URL query strings to infinite faceted-filter crawl trap audit": "cx-crawl-param-trap-audit",
    "Site migration 301 redirect CSV + test URLs to pattern match & UTM pass-thru QA": "cx-redirect-map-query-check",
    "Access log bot UA + reverse-DNS/IP verification to real Googlebot crawl budget": "cx-crawl-log-bot-budget-calc",
    "Staging/dev subdomain URL probe JSON to robots block, auth gate & noindex QA": "cx-staging-noindex-leak-audit",
    "Raw SSR HTML vs headless-rendered DOM snapshot to missing SEO element diff": "cx-ssr-vs-js-dom-seo-diff",
    "Crawled HTML page outlines to single-H1 & zero-skipped-level heading audit": "cx-html-heading-hierarchy-qa"
}

REQ_KEYS: dict[str, tuple[str, ...]] = {
    "cx-store-credit-cart-apply": ("credit_cents", "cart_cents"),
    "cx-stockout-lost-sales-calc": ("oos_days", "daily_units", "unit_cents"),
    "cx-split-shipment-line-tieout": ("ordered_qty", "parcel_qtys"),
    "cx-store-assortment-cap-check": ("sku_count", "fixture_cap"),
    "cx-store-to-store-rebalance": ("stores",),
    "cx-renewal-notice-cutoff-ics": ("renew_date", "notice_days"),
    "cx-expansion-type-arr-bridge": ("orders",),
    "cx-usage-arr-runrate-calc": ("committed_arr", "last_mo_rev"),
    "cx-saas-magic-number-calc": ("net_new_arr", "prior_sm"),
    "cx-pql-usage-trigger-eval": ("active_users", "pql_min"),
    "cx-utm-to-lead-source-map": ("utm_source", "utm_medium"),
    "cx-abm-intent-surge-rollup": ("accounts",),
    "cx-sales-te-policy-audit": ("te_cents", "cap_cents"),
    "cx-crawl-4xx-broken-link-map": ("urls",),
    "cx-crawl-param-trap-audit": ("params",),
    "cx-redirect-map-query-check": ("rules",),
    "cx-crawl-log-bot-budget-calc": ("verified_hits", "spoofed_hits"),
    "cx-staging-noindex-leak-audit": ("robots_blocked", "has_noindex"),
    "cx-ssr-vs-js-dom-seo-diff": ("ssr_tags", "dom_tags"),
    "cx-html-heading-hierarchy-qa": ("levels",),
}

IN_RX = re.compile(r"^-?[0-9]+$")
DT_RX = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _split_kv(raw: Any) -> list[tuple[str, str]] | None:
    if type(raw) is not str or not raw.strip() or any(ord(c) < 32 or ord(c) == 127 for c in raw):
        return None
    out: list[tuple[str, str]] = []
    for chunk in raw.split("|"):
        c = chunk.strip()
        if not c:
            continue
        segs = [z.strip() for z in c.split(":")]
        if len(segs) != 2 or not segs[0] or not segs[1]:
            return None
        out.append((segs[0], segs[1]))
    return out if out else None


def _split_list(raw: Any) -> list[str] | None:
    if type(raw) is not str or not raw.strip() or any(ord(c) < 32 or ord(c) == 127 for c in raw):
        return None
    toks = [z.strip() for z in raw.split(",") if z.strip()]
    return toks if toks else None


def _parse_dt(raw: Any) -> int | None:
    if type(raw) is not str:
        return None
    m = DT_RX.fullmatch(raw.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for pfx in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(pfx):
                if not header_seen:
                    wf = TITLE_MAP.get(s[len(pfx):].strip())
                    header_seen = True
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = (v == "true")
            elif v == "null":
                kv[k] = None
            elif IN_RX.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return wf, kv


def _err(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"error": code, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in REQ_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = REQ_KEYS[wf]
    if any(k not in req for k in f):
        return _err(wf)
    miss = sorted(k for k in req if k not in f or f[k] is None)
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "cx-store-credit-cart-apply":
        bl, cr = f["credit_cents"], f["cart_cents"]
        if type(bl) is not int or type(cr) is not int or bl < 0 or cr < 0:
            return _err(wf)
        ap = min(bl, cr)
        return {"applied_cents": ap, "due_cents": cr - ap, "remaining_credit": bl - ap, "status": "valid", "task_id": wf}

    if wf == "cx-stockout-lost-sales-calc":
        dy, vl, pr = f["oos_days"], f["daily_units"], f["unit_cents"]
        if any(type(x) is not int or x < 0 for x in (dy, vl, pr)):
            return _err(wf)
        lu = dy * vl
        return {"lost_cents": lu * pr, "lost_units": lu, "status": "valid", "task_id": wf}

    if wf == "cx-split-shipment-line-tieout":
        oq, xs = f["ordered_qty"], _split_list(f["parcel_qtys"])
        if type(oq) is not int or oq <= 0 or xs is None or any(not IN_RX.fullmatch(x) or int(x) < 0 for x in xs):
            return _err(wf)
        sm = sum(int(x) for x in xs)
        return {"conserved": sm == oq, "delta_qty": sm - oq, "shipped_qty": sm, "status": "valid", "task_id": wf}

    if wf == "cx-store-assortment-cap-check":
        sk, cp = f["sku_count"], f["fixture_cap"]
        if type(sk) is not int or type(cp) is not int or sk < 0 or cp <= 0:
            return _err(wf)
        return {"fits_fixture": sk <= cp, "over_cap": max(0, sk - cp), "status": "valid", "task_id": wf}

    if wf == "cx-store-to-store-rebalance":
        ps = _split_kv(f["stores"])
        if ps is None:
            return _err(wf)
        sp, df = 0, 0
        for _, v in ps:
            if not IN_RX.fullmatch(v):
                return _err(wf)
            iv = int(v)
            if iv > 0:
                sp += iv
            else:
                df += -iv
        return {"deficit_units": df, "status": "valid", "surplus_units": sp, "task_id": wf, "transferable": min(sp, df)}

    if wf == "cx-renewal-notice-cutoff-ics":
        d0, nd = _parse_dt(f["renew_date"]), f["notice_days"]
        if d0 is None or type(nd) is not int or nd <= 0:
            return _err(wf)
        return {"cutoff_date": datetime.date.fromordinal(d0 - nd).isoformat(), "notice_days": nd, "status": "valid", "task_id": wf}

    if wf == "cx-expansion-type-arr-bridge":
        ps = _split_kv(f["orders"])
        if ps is None or any(k not in ("seat", "cross", "uplift") for k, _ in ps):
            return _err(wf)
        st, cr, up = 0, 0, 0
        for k, v in ps:
            if not IN_RX.fullmatch(v) or int(v) < 0:
                return _err(wf)
            iv = int(v)
            if k == "seat":
                st += iv
            elif k == "cross":
                cr += iv
            else:
                up += iv
        return {"cross_arr": cr, "seat_arr": st, "status": "valid", "task_id": wf, "uplift_arr": up}

    if wf == "cx-usage-arr-runrate-calc":
        bs, lm = f["committed_arr"], f["last_mo_rev"]
        if type(bs) is not int or type(lm) is not int or bs < 0 or lm < 0:
            return _err(wf)
        rr = lm * 12
        return {"runrate_arr": rr, "status": "valid", "task_id": wf, "total_arr": bs + rr}

    if wf == "cx-saas-magic-number-calc":
        nn, sm = f["net_new_arr"], f["prior_sm"]
        if type(nn) is not int or type(sm) is not int or sm <= 0:
            return _err(wf)
        mn = (nn * 400) // sm
        return {"efficient": mn >= 75, "magic_x100": mn, "status": "valid", "task_id": wf}

    if wf == "cx-pql-usage-trigger-eval":
        du, th = f["active_users"], f["pql_min"]
        if type(du) is not int or type(th) is not int or du < 0 or th <= 0:
            return _err(wf)
        return {"is_pql": du >= th, "route_to": "ae" if du >= th else "nurture", "status": "valid", "task_id": wf}

    if wf == "cx-utm-to-lead-source-map":
        sr, md = f["utm_source"], f["utm_medium"]
        if type(sr) is not str or not sr.strip() or type(md) is not str or not md.strip():
            return _err(wf)
        ml = md.strip().lower()
        ch = "paid" if ml in ("cpc", "ppc", "paid") else ("email" if ml == "email" else ("social" if ml == "social" else "other"))
        return {"channel": ch, "source_norm": sr.strip().lower(), "status": "valid", "task_id": wf}

    if wf == "cx-abm-intent-surge-rollup":
        xs = _split_list(f["accounts"])
        if xs is None:
            return _err(wf)
        uq = sorted(set(a.lower() for a in xs))
        return {"raw_count": len(xs), "status": "valid", "task_id": wf, "unique_accts": uq, "unique_count": len(uq)}

    if wf == "cx-sales-te-policy-audit":
        sp, cp = f["te_cents"], f["cap_cents"]
        if type(sp) is not int or type(cp) is not int or sp < 0 or cp < 0:
            return _err(wf)
        return {"over_cents": max(0, sp - cp), "status": "valid", "task_id": wf, "within_cap": sp <= cp}

    if wf == "cx-crawl-4xx-broken-link-map":
        ps = _split_kv(f["urls"])
        if ps is None:
            return _err(wf)
        b4 = []
        for k, v in ps:
            if not IN_RX.fullmatch(v) or not (100 <= int(v) <= 599):
                return _err(wf)
            if 400 <= int(v) <= 499:
                b4.append(k)
        b4.sort()
        return {"broken_4xx": b4, "broken_count": len(b4), "crawl_ok": len(b4) == 0, "status": "valid", "task_id": wf}

    if wf == "cx-crawl-param-trap-audit":
        xs = _split_list(f["params"])
        if xs is None:
            return _err(wf)
        uq = len(set(xs))
        return {"param_count": len(xs), "status": "valid", "task_id": wf, "trap_risk": uq >= 4, "unique_params": uq}

    if wf == "cx-redirect-map-query-check":
        ps = _split_kv(f["rules"])
        if ps is None or any(v not in ("301", "302", "404") for _, v in ps):
            return _err(wf)
        bd = sorted(k for k, v in ps if v != "301")
        return {"non_301": bd, "non_301_count": len(bd), "redir_ok": len(bd) == 0, "status": "valid", "task_id": wf}

    if wf == "cx-crawl-log-bot-budget-calc":
        vf, sf = f["verified_hits"], f["spoofed_hits"]
        if type(vf) is not int or type(sf) is not int or vf < 0 or sf < 0:
            return _err(wf)
        tt = vf + sf
        return {"spoof_bp": ((sf * 10000) // tt) if tt else 0, "status": "valid", "task_id": wf, "total_hits": tt}

    if wf == "cx-staging-noindex-leak-audit":
        rb, nx = f["robots_blocked"], f["has_noindex"]
        if type(rb) is not bool or type(nx) is not bool:
            return _err(wf)
        return {"leak_risk": not (rb and nx), "safe": rb and nx, "status": "valid", "task_id": wf}

    if wf == "cx-ssr-vs-js-dom-seo-diff":
        sr, dm = _split_list(f["ssr_tags"]), _split_list(f["dom_tags"])
        if sr is None or dm is None:
            return _err(wf)
        ms = sorted(set(dm) - set(sr))
        return {"missing_count": len(ms), "missing_in_ssr": ms, "ssr_ok": len(ms) == 0, "status": "valid", "task_id": wf}

    if wf == "cx-html-heading-hierarchy-qa":
        xs = _split_list(f["levels"])
        if xs is None or any(not IN_RX.fullmatch(x) or not (1 <= int(x) <= 6) for x in xs):
            return _err(wf)
        ns = [int(x) for x in xs]
        h1 = ns.count(1)
        sk = sum(1 for a, b in zip(ns, ns[1:]) if b > a + 1)
        return {"h1_count": h1, "outline_ok": (h1 == 1 and sk == 0), "skips": sk, "status": "valid", "task_id": wf}

    return _err(wf, "bad_shape")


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
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key '{k}'."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: unexpected key '{k}' not listed in the input memo; omit absent keys completely."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes, one pair of quotes only)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}] with exact JSON types (str -> ONE pair of JSON quotes only, int -> bare number, bool -> true/false)."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        return [] if _eq_strict(_compute(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]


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
