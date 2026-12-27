#!/usr/bin/env python3
"""Deterministic renderer for n94-sw-dev-06 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sw-game-font-sdf-spread-atlas-qa": ('atlas', 'px_range', 'ui_px'),
    "sw-game-frame-pacing-stutter-csv": ('scene', 'p99_ms10', 'target_fps'),
    "sw-game-steam-input-action-vdf": ('action_cnt', 'has_loc'),
    "onet-14730-develop-interaction-sequence-diagrams": ('actors', 'msgs'),
    "onet-21706-perform-web-site-tests-according": ('passed', 'total'),
    "onet-21710-research-document-rate-select-alternatives": ('opt_cnt', 'top_score'),
    "onet-21713-write-edit-technical-documentation-digital": ('pages', 'reviewed'),
    "opengraph-meta-audit": ('route', 'has_og_title', 'has_og_img'),
    "pwa-manifest-gen": ('has_192', 'has_512', 'start_url'),
    "srcset-responsive-img": ('widths', 'max_vw'),
    "storybook-args-from-props": ('comp', 'prop_cnt', 'has_default'),
    "svg-sprite-pack-plan": ('svg_cnt', 'dup_ids'),
    "sw-ui-aria-hidden-focusable-trap": ('trapped_cnt',),
    "sw-ui-button-vs-link-audit": ('misused_cnt',),
    "sw-ui-clipboard-copy-fallback-lint": ('has_fallback', 'has_toast'),
    "sw-ui-crux-rum-p75-cohort-rollup": ('device', 'lcp_ms', 'inp_ms'),
    "sw-ui-csp-policy-hardening": ('unsafe_inline', 'unsafe_eval'),
    "sw-ui-css-breakpoint-consistency": ('sheet', 'mixed_units', 'gap_cnt'),
    "sw-ui-css-clamp-fluid-math": ('min_px', 'max_px'),
    "sw-ui-css-color-mix-fallback": ('uses_modern', 'has_fallback'),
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



def _r_sdf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    at, pr, up = f["atlas"], f["px_range"], f["ui_px"]
    if not _ok_text(at) or type(pr) is not int or type(up) is not int or pr <= 0 or up <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "atlas": at.strip(), "spread_ok": pr >= 4, "ui_px": up}

def _r_fps(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, p9, tf = f["scene"], f["p99_ms10"], f["target_fps"]
    if not _ok_text(sc) or type(p9) is not int or tf not in (60, 120) or p9 <= 0: return _inv(wf)
    bud = 166 if tf == 60 else 83
    return {"task_id": wf, "status": "valid", "scene": sc.strip().lower(), "budget_ms10": bud, "hitch_free": p9 <= bud}

def _r_vdf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, hl = f["action_cnt"], f["has_loc"]
    if type(ac) is not int or ac <= 0 or type(hl) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "action_cnt": ac, "steam_ok": hl}

def _r_seq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, m = f["actors"], f["msgs"]
    if type(a) is not int or type(m) is not int or a < 2 or m <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "actors": a, "msgs": m}

def _r_wt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, tot = f["passed"], f["total"]
    if type(ps) is not int or type(tot) is not int or tot <= 0 or ps < 0 or ps > tot: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pass_pct": (ps * 100) // tot, "all_green": ps == tot}

def _r_alt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    oc, ts = f["opt_cnt"], f["top_score"]
    if type(oc) is not int or type(ts) is not int or oc <= 0 or not (0 <= ts <= 100): return _inv(wf)
    return {"task_id": wf, "status": "valid", "opt_cnt": oc, "strong_pick": ts >= 80}

def _r_doc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pg, rv = f["pages"], f["reviewed"]
    if type(pg) is not int or pg <= 0 or type(rv) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pages": pg, "ready": rv}

def _r_og(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rt, ot, oi = f["route"], f["has_og_title"], f["has_og_img"]
    if not _ok_text(rt) or type(ot) is not bool or type(oi) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "route": rt.strip(), "og_complete": ot and oi}

def _r_pwa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    h1, h5, su = f["has_192"], f["has_512"], f["start_url"]
    if type(h1) is not bool or type(h5) is not bool or not _ok_text(su) or not su.startswith("/"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "installable": h1 and h5}

def _r_src(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ws, mv = _plist(f["widths"]), f["max_vw"]
    if not ws or type(mv) is not int or mv <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "variant_cnt": len(ws), "max_vw": mv}

def _r_sb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cp, pc, hd = f["comp"], f["prop_cnt"], f["has_default"]
    if not _ok_text(cp) or type(pc) is not int or pc < 0 or type(hd) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "comp": cp.strip(), "prop_cnt": pc, "csf3_ok": hd}

def _r_svg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, di = f["svg_cnt"], f["dup_ids"]
    if type(sc) is not int or type(di) is not int or sc <= 0 or di < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "symbol_cnt": sc, "clean_ids": di == 0}

def _r_aria(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tc = f["trapped_cnt"]
    if type(tc) is not int or tc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "a11y_ok": tc == 0, "trapped_cnt": tc}

def _r_btn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mc = f["misused_cnt"]
    if type(mc) is not int or mc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "semantic_ok": mc == 0, "misused_cnt": mc}

def _r_clp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hf, ht = f["has_fallback"], f["has_toast"]
    if type(hf) is not bool or type(ht) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ux_ok": hf and ht}

def _r_cwv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dv, lc, ip = f["device"], f["lcp_ms"], f["inp_ms"]
    if not _ok_text(dv) or type(lc) is not int or type(ip) is not int or lc <= 0 or ip <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "device": dv.strip().lower(), "good_cwv": lc <= 2500 and ip <= 200}

def _r_csp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ui, ue = f["unsafe_inline"], f["unsafe_eval"]
    if type(ui) is not bool or type(ue) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "hardened": (not ui) and (not ue)}

def _r_brk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sh, mu, gc = f["sheet"], f["mixed_units"], f["gap_cnt"]
    if not _ok_text(sh) or type(mu) is not bool or type(gc) is not int or gc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sheet": sh.strip(), "bp_ok": (not mu) and gc == 0}

def _r_cmp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mn, mx = f["min_px"], f["max_px"]
    if type(mn) is not int or type(mx) is not int or mn <= 0 or mx < mn: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fluid_span_px": mx - mn, "is_fluid": mx > mn}

def _r_cmx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    um, hf = f["uses_modern"], f["has_fallback"]
    if type(um) is not bool or type(hf) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "compat_ok": (not um) or hf}

HANDLERS = {
    "sw-game-font-sdf-spread-atlas-qa": _r_sdf, "sw-game-frame-pacing-stutter-csv": _r_fps,
    "sw-game-steam-input-action-vdf": _r_vdf, "onet-14730-develop-interaction-sequence-diagrams": _r_seq,
    "onet-21706-perform-web-site-tests-according": _r_wt, "onet-21710-research-document-rate-select-alternatives": _r_alt,
    "onet-21713-write-edit-technical-documentation-digital": _r_doc, "opengraph-meta-audit": _r_og,
    "pwa-manifest-gen": _r_pwa, "srcset-responsive-img": _r_src, "storybook-args-from-props": _r_sb,
    "svg-sprite-pack-plan": _r_svg, "sw-ui-aria-hidden-focusable-trap": _r_aria,
    "sw-ui-button-vs-link-audit": _r_btn, "sw-ui-clipboard-copy-fallback-lint": _r_clp,
    "sw-ui-crux-rum-p75-cohort-rollup": _r_cwv, "sw-ui-csp-policy-hardening": _r_csp,
    "sw-ui-css-breakpoint-consistency": _r_brk, "sw-ui-css-clamp-fluid-math": _r_cmp,
    "sw-ui-css-color-mix-fallback": _r_cmx,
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
