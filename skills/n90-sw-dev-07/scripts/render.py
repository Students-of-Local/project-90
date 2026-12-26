#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-sw-dev-07 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

LOGICAL_SIDES = {"left": "start", "right": "end"}
LOGICAL_BASES = {"margin": "margin", "padding": "padding", "border": "border"}
LAYOUT_PROPS = frozenset({"width", "height", "top", "left", "right", "bottom", "margin", "padding"})
XSS_SINKS = frozenset({"innerHTML", "outerHTML", "dangerouslySetInnerHTML", "v-html", "document.write"})


def _has_ctrl(s: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in s)


def _ok_s(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not _has_ctrl(v)


def _err(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _csv(v: Any) -> list[str] | None:
    if not _ok_s(v):
        return None
    out = [x.strip() for x in v.split(",") if x.strip()]
    return out if out else None


def _r_rtl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p = f["prop"]
    if not _ok_s(p):
        return _err(wf)
    pl = p.strip().lower()
    if pl in LOGICAL_SIDES:
        return {"task_id": wf, "status": "valid", "logical_prop": f"inset-inline-{LOGICAL_SIDES[pl]}"}
    if "-" in pl:
        base, side = pl.rsplit("-", 1)
        if base in LOGICAL_BASES and side in LOGICAL_SIDES:
            return {"task_id": wf, "status": "valid", "logical_prop": f"{LOGICAL_BASES[base]}-inline-{LOGICAL_SIDES[side]}"}
    return _err(wf)


def _r_anim(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps = _csv(f["props_csv"])
    if ps is None:
        return _err(wf)
    bad = sorted(p for p in ps if p.lower() in LAYOUT_PROPS)
    return {"task_id": wf, "status": "valid", "thrash_count": len(bad), "compositor_safe": len(bad) == 0}


def _r_dead_css(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    defs, uses = _csv(f["defs_csv"]), _csv(f["uses_csv"])
    if defs is None or uses is None:
        return _err(wf)
    orph = sorted(set(defs) - set(uses))
    return {"task_id": wf, "status": "valid", "orphan_count": len(orph), "orphans_csv": ",".join(orph)}


def _r_dvh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dc = f["decl"]
    if not _ok_s(dc):
        return _err(wf)
    cnt = len(re.findall(r"\b100vh\b", dc))
    return {"task_id": wf, "status": "valid", "vh_count": cnt, "patched": re.sub(r"\b100vh\b", "100dvh", dc)}


def _r_hidpi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hd, hr = f["has_dpr"], f["has_resize_observer"]
    if type(hd) is not bool or type(hr) is not bool:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "hidpi_ok": hd and hr}


def _r_xss(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sk, sn = _csv(f["sinks_csv"]), f["has_sanitizer"]
    if sk is None or type(sn) is not bool:
        return _err(wf)
    hits = sum(1 for s in sk if s in XSS_SINKS)
    return {"task_id": wf, "status": "valid", "sink_count": hits, "needs_review": hits > 0 and not sn}


def _r_bundle(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sz, bg = f["chunk_kb"], f["budget_kb"]
    if type(sz) is not int or type(bg) is not int or sz < 0 or bg <= 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "over_budget": sz > bg, "delta_kb": sz - bg}


def _r_browsers(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, ft = f["min_chrome"], f["req_chrome"]
    if type(tg) is not int or type(ft) is not int or tg <= 0 or ft <= 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "compat_ok": tg >= ft}


def _r_consent(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, rj = f["accept_clicks"], f["reject_clicks"]
    if type(ac) is not int or type(rj) is not int or ac <= 0 or rj <= 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "parity_ok": ac == rj, "click_diff": rj - ac}


def _r_combobox(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    re_, ac, ae = f["has_role"], f["has_controls"], f["has_expanded"]
    if type(re_) is not bool or type(ac) is not bool or type(ae) is not bool:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "aria_ok": re_ and ac and ae}


def _r_tabs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ts, ps = f["tab_count"], f["panel_count"]
    if type(ts) is not int or type(ps) is not int or ts <= 0 or ps <= 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "bijection_ok": ts == ps}


def _r_layer(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ls = _csv(f["layers_csv"])
    if ls is None:
        return _err(wf)
    seen: list[str] = []
    for x in ls:
        if x not in seen:
            seen.append(x)
    return {"task_id": wf, "status": "valid", "layer_count": len(seen), "order_csv": ",".join(seen)}


def _r_container(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rl, df = f["rules_count"], f["defined_count"]
    if type(rl) is not int or type(df) is not int or rl < 0 or df < 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "missing_count": max(0, rl - df), "ok": df >= rl}


def _r_cache_hdr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hashed, cc = f["is_hashed"], f["cache_control"]
    if type(hashed) is not bool or not _ok_s(cc):
        return _err(wf)
    cl = cc.lower()
    imm = "immutable" in cl
    ok = imm if hashed else ("no-cache" in cl or "must-revalidate" in cl or "max-age=0" in cl)
    return {"task_id": wf, "status": "valid", "policy_ok": ok}


def _r_early_hints(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    assets = _csv(f["assets_csv"])
    if assets is None:
        return _err(wf)
    hints = [f"<{a}>; rel=preload" for a in assets]
    return {"task_id": wf, "status": "valid", "hint_count": len(hints), "first_hint": hints[0]}


def _r_err_bound(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rts, cov = _csv(f["routes_csv"]), _csv(f["covered_csv"])
    if rts is None or cov is None:
        return _err(wf)
    miss = sorted(set(rts) - set(cov))
    return {"task_id": wf, "status": "valid", "uncovered_count": len(miss), "all_covered": len(miss) == 0}


def _r_contrast_hc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fc, tb = f["has_forced_colors"], f["has_transparent_border"]
    if type(fc) is not bool or type(tb) is not bool:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "hc_ready": fc and tb}


def _r_tailwind(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cl = f["classes"]
    if not _ok_s(cl):
        return _err(wf)
    toks = cl.split()
    p_hits = sum(1 for t in toks if re.fullmatch(r"p-[0-9]+", t))
    m_hits = sum(1 for t in toks if re.fullmatch(r"m-[0-9]+", t))
    coll = (p_hits > 1) or (m_hits > 1)
    return {"task_id": wf, "status": "valid", "has_collision": coll, "token_count": len(toks)}


def _r_aria_table(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, ht, hc = f["has_aria_sort"], f["has_th_scope"], f["has_caption"]
    if type(hs) is not bool or type(ht) is not bool or type(hc) is not bool:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "grid_a11y_ok": hs and ht and hc}


def _r_oklch(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ratio, need = f["ratio_x10"], f["target_x10"]
    if type(ratio) is not int or type(need) is not int or ratio <= 0 or need <= 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "passes_aa": ratio >= need, "gap_x10": max(0, need - ratio)}


REQUIRED: dict[str, list[str]] = {
    "sw-ui-css-logical-rtl-migrate": ["prop"],
    "sw-ui-css-compositor-anim-lint": ["props_csv"],
    "sw-ui-css-dead-vars-keyframes": ["defs_csv", "uses_csv"],
    "sw-ui-css-dvh-mobile-vh-audit": ["decl"],
    "sw-ui-canvas-hidpi-dpr-audit": ["has_dpr", "has_resize_observer"],
    "sw-ui-dom-xss-sink-inventory": ["sinks_csv", "has_sanitizer"],
    "sw-ui-bundle-metafile-budget": ["chunk_kb", "budget_kb"],
    "sw-ui-browserslist-feature-gate": ["min_chrome", "req_chrome"],
    "sw-ui-cookie-consent-parity-audit": ["accept_clicks", "reject_clicks"],
    "sw-ui-aria-combobox-pattern-lint": ["has_role", "has_controls", "has_expanded"],
    "sw-ui-aria-tabs-tabpanel-bijection": ["tab_count", "panel_count"],
    "sw-ui-css-layer-cascade-order": ["layers_csv"],
    "sw-ui-css-container-query-fallback": ["rules_count", "defined_count"],
    "sw-ui-cache-fingerprint-headers": ["is_hashed", "cache_control"],
    "sw-ui-early-hints-link-sync": ["assets_csv"],
    "sw-ui-error-boundary-route-coverage": ["routes_csv", "covered_csv"],
    "sw-ui-css-prefers-contrast-audit": ["has_forced_colors", "has_transparent_border"],
    "sw-ui-clsx-tailwind-merge-lint": ["classes"],
    "sw-ui-aria-table-sort-headers": ["has_aria_sort", "has_th_scope", "has_caption"],
    "sw-ui-design-token-contrast-repair": ["ratio_x10", "target_x10"],
}

HANDLERS = {
    "sw-ui-css-logical-rtl-migrate": _r_rtl,
    "sw-ui-css-compositor-anim-lint": _r_anim,
    "sw-ui-css-dead-vars-keyframes": _r_dead_css,
    "sw-ui-css-dvh-mobile-vh-audit": _r_dvh,
    "sw-ui-canvas-hidpi-dpr-audit": _r_hidpi,
    "sw-ui-dom-xss-sink-inventory": _r_xss,
    "sw-ui-bundle-metafile-budget": _r_bundle,
    "sw-ui-browserslist-feature-gate": _r_browsers,
    "sw-ui-cookie-consent-parity-audit": _r_consent,
    "sw-ui-aria-combobox-pattern-lint": _r_combobox,
    "sw-ui-aria-tabs-tabpanel-bijection": _r_tabs,
    "sw-ui-css-layer-cascade-order": _r_layer,
    "sw-ui-css-container-query-fallback": _r_container,
    "sw-ui-cache-fingerprint-headers": _r_cache_hdr,
    "sw-ui-early-hints-link-sync": _r_early_hints,
    "sw-ui-error-boundary-route-coverage": _r_err_bound,
    "sw-ui-css-prefers-contrast-audit": _r_contrast_hc,
    "sw-ui-clsx-tailwind-merge-lint": _r_tailwind,
    "sw-ui-aria-table-sort-headers": _r_aria_table,
    "sw-ui-design-token-contrast-repair": _r_oklch,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _err(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _err(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None]
    if missing:
        return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}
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
    out = render_payload(obj)
    print(json.dumps(out, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
