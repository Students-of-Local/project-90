#!/usr/bin/env python3
"""Independent clean-room verifier for n94-sw-dev-06 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "MSDF/SDF font atlas metrics JSON + target UI px sizes to spread QA": "sw-game-font-sdf-spread-atlas-qa",
    "Frame-time telemetry CSV (ms/frame + target 60/120fps) to 1%-low & hitch": "sw-game-frame-pacing-stutter-csv",
    "Game input actions + localized action-set CSV to Steam Input .vdf": "sw-game-steam-input-action-vdf",
    "Develop system interaction or sequence diagrams": "onet-14730-develop-interaction-sequence-diagrams",
    "Perform Web site tests according to planned schedules, or after any Web site or product revision": "onet-21706-perform-web-site-tests-according",
    "Research, document, rate, or select alternatives for Web architecture or technologies": "onet-21710-research-document-rate-select-alternatives",
    "Write and edit technical documentation for digital interface products and designs": "onet-21713-write-edit-technical-documentation-digital",
    "HTML head to complete OpenGraph & Twitter Card lint JSON": "opengraph-meta-audit",
    "App metadata & icon files to valid W3C manifest.webmanifest": "pwa-manifest-gen",
    "Image width variants + layout breakpoints to valid srcset & sizes": "srcset-responsive-img",
    "TypeScript component Props interface to Storybook CSF3 stories": "storybook-args-from-props",
    "Directory of SVG files to clean <symbol> SVG sprite sheet": "svg-sprite-pack-plan",
    "HTML/DOM tree to focusable controls trapped inside aria-hidden='true'": "sw-ui-aria-hidden-focusable-trap",
    "JSX/HTML templates to <a href> vs <button> semantic misuse audit": "sw-ui-button-vs-link-audit",
    "Frontend copy-button handlers to navigator.clipboard HTTPS & feedback lint": "sw-ui-clipboard-copy-fallback-lint",
    "RUM Core Web Vitals telemetry CSV to p75 LCP/INP/CLS device scorecard": "sw-ui-crux-rum-p75-cohort-rollup",
    "Content-Security-Policy header string to unsafe-inline & bypass audit": "sw-ui-csp-policy-hardening",
    "Stylesheet @media queries to breakpoint gap, overlap & unit-mix audit": "sw-ui-css-breakpoint-consistency",
    "Min/max font px & viewport breakpoints to exact CSS clamp() expression": "sw-ui-css-clamp-fluid-math",
    "Modern CSS oklch/color-mix styles to @supports fallback check": "sw-ui-css-color-mix-fallback",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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



def _exp_sw06(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    def parts(v: Any) -> list[str] | None:
        if not ok(v): return None
        ps = [p.strip() for p in v.split("|")]
        return ps if ps and all(ps) else None
    if wf == "sw-game-font-sdf-spread-atlas-qa":
        if not ok(f["atlas"]) or type(f["px_range"]) is not int or type(f["ui_px"]) is not int or f["px_range"] <= 0 or f["ui_px"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "atlas": f["atlas"].strip(), "spread_ok": f["px_range"] >= 4, "ui_px": f["ui_px"]}
    if wf == "sw-game-frame-pacing-stutter-csv":
        if not ok(f["scene"]) or type(f["p99_ms10"]) is not int or f["target_fps"] not in (60, 120) or f["p99_ms10"] <= 0: return bad
        bud = 166 if f["target_fps"] == 60 else 83
        return {"task_id": wf, "status": "valid", "scene": f["scene"].strip().lower(), "budget_ms10": bud, "hitch_free": f["p99_ms10"] <= bud}
    if wf == "sw-game-steam-input-action-vdf":
        if type(f["action_cnt"]) is not int or f["action_cnt"] <= 0 or type(f["has_loc"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "action_cnt": f["action_cnt"], "steam_ok": f["has_loc"]}
    if wf == "onet-14730-develop-interaction-sequence-diagrams":
        if type(f["actors"]) is not int or type(f["msgs"]) is not int or f["actors"] < 2 or f["msgs"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "actors": f["actors"], "msgs": f["msgs"]}
    if wf == "onet-21706-perform-web-site-tests-according":
        ps, tot = f["passed"], f["total"]
        if type(ps) is not int or type(tot) is not int or tot <= 0 or ps < 0 or ps > tot: return bad
        return {"task_id": wf, "status": "valid", "pass_pct": (ps * 100) // tot, "all_green": ps == tot}
    if wf == "onet-21710-research-document-rate-select-alternatives":
        if type(f["opt_cnt"]) is not int or type(f["top_score"]) is not int or f["opt_cnt"] <= 0 or not (0 <= f["top_score"] <= 100): return bad
        return {"task_id": wf, "status": "valid", "opt_cnt": f["opt_cnt"], "strong_pick": f["top_score"] >= 80}
    if wf == "onet-21713-write-edit-technical-documentation-digital":
        if type(f["pages"]) is not int or f["pages"] <= 0 or type(f["reviewed"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "pages": f["pages"], "ready": f["reviewed"]}
    if wf == "opengraph-meta-audit":
        if not ok(f["route"]) or type(f["has_og_title"]) is not bool or type(f["has_og_img"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "route": f["route"].strip(), "og_complete": f["has_og_title"] and f["has_og_img"]}
    if wf == "pwa-manifest-gen":
        if type(f["has_192"]) is not bool or type(f["has_512"]) is not bool or not ok(f["start_url"]) or not f["start_url"].startswith("/"): return bad
        return {"task_id": wf, "status": "valid", "installable": f["has_192"] and f["has_512"]}
    if wf == "srcset-responsive-img":
        ws = parts(f["widths"])
        if not ws or type(f["max_vw"]) is not int or f["max_vw"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "variant_cnt": len(ws), "max_vw": f["max_vw"]}
    if wf == "storybook-args-from-props":
        if not ok(f["comp"]) or type(f["prop_cnt"]) is not int or f["prop_cnt"] < 0 or type(f["has_default"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "comp": f["comp"].strip(), "prop_cnt": f["prop_cnt"], "csf3_ok": f["has_default"]}
    if wf == "svg-sprite-pack-plan":
        if type(f["svg_cnt"]) is not int or type(f["dup_ids"]) is not int or f["svg_cnt"] <= 0 or f["dup_ids"] < 0: return bad
        return {"task_id": wf, "status": "valid", "symbol_cnt": f["svg_cnt"], "clean_ids": f["dup_ids"] == 0}
    if wf == "sw-ui-aria-hidden-focusable-trap":
        if type(f["trapped_cnt"]) is not int or f["trapped_cnt"] < 0: return bad
        return {"task_id": wf, "status": "valid", "a11y_ok": f["trapped_cnt"] == 0, "trapped_cnt": f["trapped_cnt"]}
    if wf == "sw-ui-button-vs-link-audit":
        if type(f["misused_cnt"]) is not int or f["misused_cnt"] < 0: return bad
        return {"task_id": wf, "status": "valid", "semantic_ok": f["misused_cnt"] == 0, "misused_cnt": f["misused_cnt"]}
    if wf == "sw-ui-clipboard-copy-fallback-lint":
        if type(f["has_fallback"]) is not bool or type(f["has_toast"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "ux_ok": f["has_fallback"] and f["has_toast"]}
    if wf == "sw-ui-crux-rum-p75-cohort-rollup":
        if not ok(f["device"]) or type(f["lcp_ms"]) is not int or type(f["inp_ms"]) is not int or f["lcp_ms"] <= 0 or f["inp_ms"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "device": f["device"].strip().lower(), "good_cwv": f["lcp_ms"] <= 2500 and f["inp_ms"] <= 200}
    if wf == "sw-ui-csp-policy-hardening":
        if type(f["unsafe_inline"]) is not bool or type(f["unsafe_eval"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "hardened": (not f["unsafe_inline"]) and (not f["unsafe_eval"])}
    if wf == "sw-ui-css-breakpoint-consistency":
        if not ok(f["sheet"]) or type(f["mixed_units"]) is not bool or type(f["gap_cnt"]) is not int or f["gap_cnt"] < 0: return bad
        return {"task_id": wf, "status": "valid", "sheet": f["sheet"].strip(), "bp_ok": (not f["mixed_units"]) and f["gap_cnt"] == 0}
    if wf == "sw-ui-css-clamp-fluid-math":
        if type(f["min_px"]) is not int or type(f["max_px"]) is not int or f["min_px"] <= 0 or f["max_px"] < f["min_px"]: return bad
        return {"task_id": wf, "status": "valid", "fluid_span_px": f["max_px"] - f["min_px"], "is_fluid": f["max_px"] > f["min_px"]}
    if wf == "sw-ui-css-color-mix-fallback":
        if type(f["uses_modern"]) is not bool or type(f["has_fallback"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "compat_ok": (not f["uses_modern"]) or f["has_fallback"]}
    return bad

CHECKERS = {k: _exp_sw06 for k in REQ_SCHEMA}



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
