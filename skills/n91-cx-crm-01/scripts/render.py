#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n91-cx-crm-01 (20 commerce/SaaS/SEO workflows)."""
from __future__ import annotations

import datetime
import json
import re
import sys
from typing import Any

INT_RE = re.compile(r"^-?[0-9]+$")
DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$")


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_txt(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not any(ord(c) < 32 or ord(c) == 127 for c in v)


def _rows(s: Any) -> list[list[str]] | None:
    if not _is_txt(s):
        return None
    out = [[c.strip() for c in p.strip().split(":")] for p in s.split("|") if p.strip()]
    return out if out else None


def _csv(s: Any) -> list[str] | None:
    if not _is_txt(s):
        return None
    xs = [p.strip() for p in s.split(",") if p.strip()]
    return xs if xs else None


def _pint(s: str) -> int | None:
    s = s.strip()
    return int(s) if INT_RE.fullmatch(s) else None


def _ord(s: Any) -> int | None:
    if not _is_txt(s):
        return None
    m = DATE_RE.fullmatch(s.strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    except ValueError:
        return None


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(miss)}


def _r_credit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bal, cart = f.get("credit_cents"), f.get("cart_cents")
    if not _is_int(bal) or not _is_int(cart) or bal < 0 or cart < 0:
        return _bad(wf)
    ap = min(bal, cart)
    return {"task_id": wf, "status": "valid", "applied_cents": ap, "remaining_credit": bal - ap, "due_cents": cart - ap}


def _r_stockout(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    days, vel, price = f.get("oos_days"), f.get("daily_units"), f.get("unit_cents")
    if not all(_is_int(x) and x >= 0 for x in (days, vel, price)):
        return _bad(wf)
    lost_u = days * vel
    return {"task_id": wf, "status": "valid", "lost_units": lost_u, "lost_cents": lost_u * price}


def _r_splitship(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ordered, parcels = f.get("ordered_qty"), _csv(f.get("parcel_qtys"))
    if not _is_int(ordered) or ordered <= 0 or parcels is None:
        return _bad(wf)
    tot = 0
    for p in parcels:
        v = _pint(p)
        if v is None or v < 0:
            return _bad(wf)
        tot += v
    return {"task_id": wf, "status": "valid", "shipped_qty": tot, "delta_qty": tot - ordered, "conserved": tot == ordered}


def _r_assort(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    skus, cap = f.get("sku_count"), f.get("fixture_cap")
    if not _is_int(skus) or not _is_int(cap) or skus < 0 or cap <= 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "over_cap": max(0, skus - cap), "fits_fixture": skus <= cap}


def _r_rebal(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("stores"))
    if rs is None:
        return _bad(wf)
    surplus, deficit = 0, 0
    for r in rs:
        if len(r) != 2 or not r[0]:
            return _bad(wf)
        d = _pint(r[1])
        if d is None:
            return _bad(wf)
        if d > 0:
            surplus += d
        else:
            deficit += -d
    return {"task_id": wf, "status": "valid", "surplus_units": surplus, "deficit_units": deficit, "transferable": min(surplus, deficit)}


def _r_renewal(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    end_ord = _ord(f.get("renew_date"))
    nd = f.get("notice_days")
    if end_ord is None or not _is_int(nd) or nd <= 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "cutoff_date": datetime.date.fromordinal(end_ord - nd).isoformat(), "notice_days": nd}


def _r_exp_arr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("orders"))
    if rs is None or any(len(r) != 2 or r[0] not in ("seat", "cross", "uplift") for r in rs):
        return _bad(wf)
    seat, cross, uplift = 0, 0, 0
    for r in rs:
        v = _pint(r[1])
        if v is None or v < 0:
            return _bad(wf)
        if r[0] == "seat":
            seat += v
        elif r[0] == "cross":
            cross += v
        else:
            uplift += v
    return {"task_id": wf, "status": "valid", "seat_arr": seat, "cross_arr": cross, "uplift_arr": uplift}


def _r_usage_arr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    base, last_mo = f.get("committed_arr"), f.get("last_mo_rev")
    if not _is_int(base) or not _is_int(last_mo) or base < 0 or last_mo < 0:
        return _bad(wf)
    rr = last_mo * 12
    return {"task_id": wf, "status": "valid", "runrate_arr": rr, "total_arr": base + rr}


def _r_magic(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nn_arr, sm = f.get("net_new_arr"), f.get("prior_sm")
    if not _is_int(nn_arr) or not _is_int(sm) or sm <= 0:
        return _bad(wf)
    mn = (nn_arr * 400) // sm
    return {"task_id": wf, "status": "valid", "magic_x100": mn, "efficient": mn >= 75}


def _r_pql(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dau, thr = f.get("active_users"), f.get("pql_min")
    if not _is_int(dau) or not _is_int(thr) or dau < 0 or thr <= 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "is_pql": dau >= thr, "route_to": "ae" if dau >= thr else "nurture"}


def _r_utm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    src, med = f.get("utm_source"), f.get("utm_medium")
    if not _is_txt(src) or not _is_txt(med):
        return _bad(wf)
    m = med.strip().lower()
    ch = "paid" if m in ("cpc", "ppc", "paid") else ("email" if m == "email" else ("social" if m == "social" else "other"))
    return {"task_id": wf, "status": "valid", "channel": ch, "source_norm": src.strip().lower()}


def _r_abm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    accts = _csv(f.get("accounts"))
    if accts is None:
        return _bad(wf)
    uq = sorted(set(a.lower() for a in accts))
    return {"task_id": wf, "status": "valid", "raw_count": len(accts), "unique_count": len(uq), "unique_accts": uq}


def _r_te(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    spend, deal_cap = f.get("te_cents"), f.get("cap_cents")
    if not _is_int(spend) or not _is_int(deal_cap) or spend < 0 or deal_cap < 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "within_cap": spend <= deal_cap, "over_cents": max(0, spend - deal_cap)}


def _r_crawl4xx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("urls"))
    if rs is None or any(len(r) != 2 or not r[0] for r in rs):
        return _bad(wf)
    b4 = []
    for r in rs:
        st = _pint(r[1])
        if st is None or st < 100 or st > 599:
            return _bad(wf)
        if 400 <= st <= 499:
            b4.append(r[0])
    b4.sort()
    return {"task_id": wf, "status": "valid", "broken_4xx": b4, "broken_count": len(b4), "crawl_ok": len(b4) == 0}


def _r_param(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps = _csv(f.get("params"))
    if ps is None:
        return _bad(wf)
    uq = len(set(ps))
    return {"task_id": wf, "status": "valid", "param_count": len(ps), "unique_params": uq, "trap_risk": uq >= 4}


def _r_redir(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f.get("rules"))
    if rs is None or any(len(r) != 2 or r[1] not in ("301", "302", "404") for r in rs):
        return _bad(wf)
    bad = sorted(r[0] for r in rs if r[1] != "301")
    return {"task_id": wf, "status": "valid", "non_301": bad, "non_301_count": len(bad), "redir_ok": len(bad) == 0}


def _r_gbot(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    verified, spoofed = f.get("verified_hits"), f.get("spoofed_hits")
    if not _is_int(verified) or not _is_int(spoofed) or verified < 0 or spoofed < 0:
        return _bad(wf)
    tot = verified + spoofed
    return {"task_id": wf, "status": "valid", "total_hits": tot, "spoof_bp": ((spoofed * 10000) // tot) if tot else 0}


def _r_staging(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rob, noidx = f.get("robots_blocked"), f.get("has_noindex")
    if type(rob) is not bool or type(noidx) is not bool:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "safe": rob and noidx, "leak_risk": not (rob and noidx)}


def _r_ssr_dom(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ssr = _csv(f.get("ssr_tags"))
    dom = _csv(f.get("dom_tags"))
    if ssr is None or dom is None:
        return _bad(wf)
    miss = sorted(set(dom) - set(ssr))
    return {"task_id": wf, "status": "valid", "missing_in_ssr": miss, "missing_count": len(miss), "ssr_ok": len(miss) == 0}


def _r_h1(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lvls = _csv(f.get("levels"))
    if lvls is None:
        return _bad(wf)
    ns = []
    for x in lvls:
        v = _pint(x)
        if v is None or v < 1 or v > 6:
            return _bad(wf)
        ns.append(v)
    h1s = ns.count(1)
    skips = sum(1 for a, b in zip(ns, ns[1:]) if b > a + 1)
    return {"task_id": wf, "status": "valid", "h1_count": h1s, "skips": skips, "outline_ok": (h1s == 1 and skips == 0)}


REQUIRED: dict[str, list[str]] = {
    "cx-store-credit-cart-apply": ["credit_cents", "cart_cents"],
    "cx-stockout-lost-sales-calc": ["oos_days", "daily_units", "unit_cents"],
    "cx-split-shipment-line-tieout": ["ordered_qty", "parcel_qtys"],
    "cx-store-assortment-cap-check": ["sku_count", "fixture_cap"],
    "cx-store-to-store-rebalance": ["stores"],
    "cx-renewal-notice-cutoff-ics": ["renew_date", "notice_days"],
    "cx-expansion-type-arr-bridge": ["orders"],
    "cx-usage-arr-runrate-calc": ["committed_arr", "last_mo_rev"],
    "cx-saas-magic-number-calc": ["net_new_arr", "prior_sm"],
    "cx-pql-usage-trigger-eval": ["active_users", "pql_min"],
    "cx-utm-to-lead-source-map": ["utm_source", "utm_medium"],
    "cx-abm-intent-surge-rollup": ["accounts"],
    "cx-sales-te-policy-audit": ["te_cents", "cap_cents"],
    "cx-crawl-4xx-broken-link-map": ["urls"],
    "cx-crawl-param-trap-audit": ["params"],
    "cx-redirect-map-query-check": ["rules"],
    "cx-crawl-log-bot-budget-calc": ["verified_hits", "spoofed_hits"],
    "cx-staging-noindex-leak-audit": ["robots_blocked", "has_noindex"],
    "cx-ssr-vs-js-dom-seo-diff": ["ssr_tags", "dom_tags"],
    "cx-html-heading-hierarchy-qa": ["levels"],
}

HANDLERS = {
    "cx-store-credit-cart-apply": _r_credit,
    "cx-stockout-lost-sales-calc": _r_stockout,
    "cx-split-shipment-line-tieout": _r_splitship,
    "cx-store-assortment-cap-check": _r_assort,
    "cx-store-to-store-rebalance": _r_rebal,
    "cx-renewal-notice-cutoff-ics": _r_renewal,
    "cx-expansion-type-arr-bridge": _r_exp_arr,
    "cx-usage-arr-runrate-calc": _r_usage_arr,
    "cx-saas-magic-number-calc": _r_magic,
    "cx-pql-usage-trigger-eval": _r_pql,
    "cx-utm-to-lead-source-map": _r_utm,
    "cx-abm-intent-surge-rollup": _r_abm,
    "cx-sales-te-policy-audit": _r_te,
    "cx-crawl-4xx-broken-link-map": _r_crawl4xx,
    "cx-crawl-param-trap-audit": _r_param,
    "cx-redirect-map-query-check": _r_redir,
    "cx-crawl-log-bot-budget-calc": _r_gbot,
    "cx-staging-noindex-leak-audit": _r_staging,
    "cx-ssr-vs-js-dom-seo-diff": _r_ssr_dom,
    "cx-html-heading-hierarchy-qa": _r_h1,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None]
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
    print(json.dumps(render_payload(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
