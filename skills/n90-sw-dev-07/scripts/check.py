#!/usr/bin/env python3
"""Independent clean-room verifier for n90-sw-dev-07 (zero AST duplicates with render.py)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Physical left/right CSS rules to RTL-safe logical property patch": "sw-ui-css-logical-rtl-migrate",
    "CSS @keyframes & transitions to layout-thrashing property audit": "sw-ui-css-compositor-anim-lint",
    "CSS custom property & @keyframes definitions vs usages to orphan report": "sw-ui-css-dead-vars-keyframes",
    "CSS 100vh layout declarations to mobile browser-chrome overflow 100dvh fix": "sw-ui-css-dvh-mobile-vh-audit",
    "Canvas/WebGL setup code to devicePixelRatio & ResizeObserver check": "sw-ui-canvas-hidpi-dpr-audit",
    "Frontend JS/TS/Vue/Svelte AST to raw HTML XSS sink & sanitizer audit": "sw-ui-dom-xss-sink-inventory",
    "Vite/esbuild metafile.json + route budgets to chunk & dup-dep audit": "sw-ui-bundle-metafile-budget",
    ".browserslistrc targets + CSS/JS feature inventory to compat gate": "sw-ui-browserslist-feature-gate",
    "Cookie banner DOM + styles to accept/reject visual & click parity check": "sw-ui-cookie-consent-parity-audit",
    "Custom dropdown/autocomplete DOM to ARIA 1.2 combobox contract check": "sw-ui-aria-combobox-pattern-lint",
    "Tab widget HTML markup to tablist, aria-selected & tabpanel bijection": "sw-ui-aria-tabs-tabpanel-bijection",
    "Stylesheet @layer declarations across entrypoints to cascade order audit": "sw-ui-css-layer-cascade-order",
    "CSS @container rules to missing container-type & named-container check": "sw-ui-css-container-query-fallback",
    "Static CDN deploy manifest + HTTP headers to HTML vs hashed-asset audit": "sw-ui-cache-fingerprint-headers",
    "Built HTML critical CSS/font links to HTTP 103 Early Hints Link header": "sw-ui-early-hints-link-sync",
    "React/Next route tree to missing ErrorBoundary & Suspense fallback audit": "sw-ui-error-boundary-route-coverage",
    "Component CSS to Windows High Contrast forced-colors & transparent border": "sw-ui-css-prefers-contrast-audit",
    "React component className strings to colliding Tailwind utility audit": "sw-ui-clsx-tailwind-merge-lint",
    "Sortable data-grid HTML/JSX to aria-sort, th[scope] & caption audit": "sw-ui-aria-table-sort-headers",
    "Failing UI theme JSON tokens to minimal OKLCH lightness WCAG AA patch": "sw-ui-design-token-contrast-repair",
}

KEY_MAP: dict[str, tuple[str, ...]] = {
    "sw-ui-css-logical-rtl-migrate": ("prop",),
    "sw-ui-css-compositor-anim-lint": ("props_csv",),
    "sw-ui-css-dead-vars-keyframes": ("defs_csv", "uses_csv"),
    "sw-ui-css-dvh-mobile-vh-audit": ("decl",),
    "sw-ui-canvas-hidpi-dpr-audit": ("has_dpr", "has_resize_observer"),
    "sw-ui-dom-xss-sink-inventory": ("sinks_csv", "has_sanitizer"),
    "sw-ui-bundle-metafile-budget": ("chunk_kb", "budget_kb"),
    "sw-ui-browserslist-feature-gate": ("min_chrome", "req_chrome"),
    "sw-ui-cookie-consent-parity-audit": ("accept_clicks", "reject_clicks"),
    "sw-ui-aria-combobox-pattern-lint": ("has_role", "has_controls", "has_expanded"),
    "sw-ui-aria-tabs-tabpanel-bijection": ("tab_count", "panel_count"),
    "sw-ui-css-layer-cascade-order": ("layers_csv",),
    "sw-ui-css-container-query-fallback": ("rules_count", "defined_count"),
    "sw-ui-cache-fingerprint-headers": ("is_hashed", "cache_control"),
    "sw-ui-early-hints-link-sync": ("assets_csv",),
    "sw-ui-error-boundary-route-coverage": ("routes_csv", "covered_csv"),
    "sw-ui-css-prefers-contrast-audit": ("has_forced_colors", "has_transparent_border"),
    "sw-ui-clsx-tailwind-merge-lint": ("classes",),
    "sw-ui-aria-table-sort-headers": ("has_aria_sort", "has_th_scope", "has_caption"),
    "sw-ui-design-token-contrast-repair": ("ratio_x10", "target_x10"),
}

RX_INT = re.compile(r"^-?[0-9]+$")
LSIDE = {"left": "start", "right": "end"}
LBASE = ("margin", "padding", "border")
LPROPS = {"width", "height", "top", "left", "right", "bottom", "margin", "padding"}
SINKS = {"innerHTML", "outerHTML", "dangerouslySetInnerHTML", "v-html", "document.write"}


def _clean(v: Any) -> bool:
    if type(v) is not str or not v.strip():
        return False
    return not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _exact(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_exact(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_exact(u, v) for u, v in zip(a, b))
    return a == b


def _extract_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    kv: dict[str, Any] = {}
    for ln in text.splitlines():
        s = ln.strip()
        is_h = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                wf = SUBJECT_MAP.get(s[len(tag):].strip())
                is_h = True
                break
        if is_h:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            ks, vs = s[2:].split(":", 1)
            k, v = ks.strip(), vs.strip()
            if v == "":
                kv[k] = ""
            elif len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = v == "true"
            elif v == "null":
                kv[k] = None
            elif RX_INT.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return wf, kv


def _bad(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _tolist(v: Any) -> list[str] | None:
    if not _clean(v):
        return None
    xs = [t.strip() for t in v.split(",") if t.strip()]
    return xs if xs else None


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in KEY_MAP:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = KEY_MAP[wf]
    if any(k not in req for k in f):
        return _bad(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "sw-ui-css-logical-rtl-migrate":
        p = f["prop"]
        if not _clean(p):
            return _bad(wf)
        pl = p.strip().lower()
        if pl in LSIDE:
            return {"logical_prop": "inset-inline-" + LSIDE[pl], "status": "valid", "task_id": wf}
        if "-" in pl:
            bs, sd = pl.rsplit("-", 1)
            if bs in LBASE and sd in LSIDE:
                return {"logical_prop": bs + "-inline-" + LSIDE[sd], "status": "valid", "task_id": wf}
        return _bad(wf)

    if wf == "sw-ui-css-compositor-anim-lint":
        ps = _tolist(f["props_csv"])
        if ps is None:
            return _bad(wf)
        tc = sum(1 for x in ps if x.lower() in LPROPS)
        return {"compositor_safe": tc == 0, "status": "valid", "task_id": wf, "thrash_count": tc}

    if wf == "sw-ui-css-dead-vars-keyframes":
        d, u = _tolist(f["defs_csv"]), _tolist(f["uses_csv"])
        if d is None or u is None:
            return _bad(wf)
        op = sorted(set(d) - set(u))
        return {"orphan_count": len(op), "orphans_csv": ",".join(op), "status": "valid", "task_id": wf}

    if wf == "sw-ui-css-dvh-mobile-vh-audit":
        dc = f["decl"]
        if not _clean(dc):
            return _bad(wf)
        return {"patched": re.sub(r"\b100vh\b", "100dvh", dc), "status": "valid", "task_id": wf, "vh_count": len(re.findall(r"\b100vh\b", dc))}

    if wf == "sw-ui-canvas-hidpi-dpr-audit":
        a, b = f["has_dpr"], f["has_resize_observer"]
        if type(a) is not bool or type(b) is not bool:
            return _bad(wf)
        return {"hidpi_ok": a and b, "status": "valid", "task_id": wf}

    if wf == "sw-ui-dom-xss-sink-inventory":
        sk, sn = _tolist(f["sinks_csv"]), f["has_sanitizer"]
        if sk is None or type(sn) is not bool:
            return _bad(wf)
        ht = sum(1 for x in sk if x in SINKS)
        return {"needs_review": ht > 0 and not sn, "sink_count": ht, "status": "valid", "task_id": wf}

    if wf == "sw-ui-bundle-metafile-budget":
        c, b = f["chunk_kb"], f["budget_kb"]
        if type(c) is not int or type(b) is not int or c < 0 or b <= 0:
            return _bad(wf)
        return {"delta_kb": c - b, "over_budget": c > b, "status": "valid", "task_id": wf}

    if wf == "sw-ui-browserslist-feature-gate":
        m, r = f["min_chrome"], f["req_chrome"]
        if type(m) is not int or type(r) is not int or m <= 0 or r <= 0:
            return _bad(wf)
        return {"compat_ok": m >= r, "status": "valid", "task_id": wf}

    if wf == "sw-ui-cookie-consent-parity-audit":
        a, r = f["accept_clicks"], f["reject_clicks"]
        if type(a) is not int or type(r) is not int or a <= 0 or r <= 0:
            return _bad(wf)
        return {"click_diff": r - a, "parity_ok": a == r, "status": "valid", "task_id": wf}

    if wf == "sw-ui-aria-combobox-pattern-lint":
        a, b, c = f["has_role"], f["has_controls"], f["has_expanded"]
        if any(type(x) is not bool for x in (a, b, c)):
            return _bad(wf)
        return {"aria_ok": a and b and c, "status": "valid", "task_id": wf}

    if wf == "sw-ui-aria-tabs-tabpanel-bijection":
        t, p = f["tab_count"], f["panel_count"]
        if type(t) is not int or type(p) is not int or t <= 0 or p <= 0:
            return _bad(wf)
        return {"bijection_ok": t == p, "status": "valid", "task_id": wf}

    if wf == "sw-ui-css-layer-cascade-order":
        ls = _tolist(f["layers_csv"])
        if ls is None:
            return _bad(wf)
        od = list(dict.fromkeys(ls))
        return {"layer_count": len(od), "order_csv": ",".join(od), "status": "valid", "task_id": wf}

    if wf == "sw-ui-css-container-query-fallback":
        r, d = f["rules_count"], f["defined_count"]
        if type(r) is not int or type(d) is not int or r < 0 or d < 0:
            return _bad(wf)
        return {"missing_count": max(0, r - d), "ok": d >= r, "status": "valid", "task_id": wf}

    if wf == "sw-ui-cache-fingerprint-headers":
        ih, cc = f["is_hashed"], f["cache_control"]
        if type(ih) is not bool or not _clean(cc):
            return _bad(wf)
        cl = cc.lower()
        ok = ("immutable" in cl) if ih else ("no-cache" in cl or "must-revalidate" in cl or "max-age=0" in cl)
        return {"policy_ok": ok, "status": "valid", "task_id": wf}

    if wf == "sw-ui-early-hints-link-sync":
        aa = _tolist(f["assets_csv"])
        if aa is None:
            return _bad(wf)
        return {"first_hint": f"<{aa[0]}>; rel=preload", "hint_count": len(aa), "status": "valid", "task_id": wf}

    if wf == "sw-ui-error-boundary-route-coverage":
        rt, cv = _tolist(f["routes_csv"]), _tolist(f["covered_csv"])
        if rt is None or cv is None:
            return _bad(wf)
        uc = len(set(rt) - set(cv))
        return {"all_covered": uc == 0, "status": "valid", "task_id": wf, "uncovered_count": uc}

    if wf == "sw-ui-css-prefers-contrast-audit":
        a, b = f["has_forced_colors"], f["has_transparent_border"]
        if type(a) is not bool or type(b) is not bool:
            return _bad(wf)
        return {"hc_ready": a and b, "status": "valid", "task_id": wf}

    if wf == "sw-ui-clsx-tailwind-merge-lint":
        cl = f["classes"]
        if not _clean(cl):
            return _bad(wf)
        ts = cl.split()
        ph = sum(1 for t in ts if re.fullmatch(r"p-[0-9]+", t))
        mh = sum(1 for t in ts if re.fullmatch(r"m-[0-9]+", t))
        return {"has_collision": ph > 1 or mh > 1, "status": "valid", "task_id": wf, "token_count": len(ts)}

    if wf == "sw-ui-aria-table-sort-headers":
        a, b, c = f["has_aria_sort"], f["has_th_scope"], f["has_caption"]
        if any(type(x) is not bool for x in (a, b, c)):
            return _bad(wf)
        return {"grid_a11y_ok": a and b and c, "status": "valid", "task_id": wf}

    if wf == "sw-ui-design-token-contrast-repair":
        rt, tg = f["ratio_x10"], f["target_x10"]
        if type(rt) is not int or type(tg) is not int or rt <= 0 or tg <= 0:
            return _bad(wf)
        return {"gap_x10": max(0, tg - rt), "passes_aa": rt >= tg, "status": "valid", "task_id": wf}

    return _bad(wf, "bad_shape")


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
        if wf_exp is None or obj.get("workflow") != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        flds = obj.get("fields")
        if type(flds) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in flds:
                return [f"FIX: missing explicit input bullet key '{k}' (copy every '- ' bullet verbatim into fields)."]
        for k in flds:
            if k not in bullets:
                return [f"FIX: unexpected key '{k}' not listed as a bullet in the input memo; omit absent keys completely."]
        for k in bullets:
            if not _exact(flds[k], bullets[k]):
                if type(bullets[k]) is str and type(flds[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(flds[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy the exact characters inside the quotes verbatim, keeping one pair of quotes and all delimiters)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _exact(obj, want):
            pkeys = ", ".join(sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") == "invalid" and want.get("status") == "needs_more_data":
                return [f"FIX: fields must contain ONLY the input bullet key(s): [{pkeys}]. Omit all other keys; never emit empty strings or guessed values."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields was empty, but the input memo lists bullet key(s): [{pkeys}]. Extract every listed bullet verbatim into fields."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: rendered output disagrees with input bullet key(s): [{pkeys}]. Copy each listed bullet verbatim with exact JSON types (quoted -> string, unquoted digits -> bare number, true/false -> boolean)."]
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
        got = _compute(obj["workflow"], obj["fields"])
        return [] if _exact(got, exp) else ["FIX: computed result does not match expected."]
    return [] if _exact(obj, exp) else ["FIX: output does not match expected."]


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
