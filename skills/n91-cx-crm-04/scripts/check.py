#!/usr/bin/env python3
"""Independent clean-room verifier for n91-cx-crm-04."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Storefront PDP/PLP HTML head tags to hero-LCP preload & font-display swap QA": "cx-ecom-lcp-preload-font-qa",
    "Hreflang XML sitemap annotations vs HTML head alternate links to conflict diff": "cx-hreflang-xml-vs-html-diff",
    "Jira/Linear open issues CSV to >90d stale backlog & unlinked-epic orphan QA": "cx-backlog-stale-orphan-audit",
    "Sprint candidate backlog CSV to Fibonacci scale lint & >8-pt story split QA": "cx-story-point-fib-split-qa",
    "Sprint retrospective action-items CSV across squads to overdue & closure rate": "cx-retro-action-completion-tie",
    "Quarterly company OKRs + active roadmap Epics CSV to orphan-OKR & rogue-work": "cx-okr-roadmap-link-coverage",
    "Quarterly roadmap initiative assignments CSV to over-allocated specialist QA": "cx-squad-doublebook-conflict",
    "Deprecated feature usage log + customer ARR CSV to sunset ARR-at-risk rollup": "cx-sunset-arr-exposure-audit",
    "Experiment feature-arm conversion counts to Wilson 95% CI & lift bounds JSON": "cx-ab-prop-ztest-wilson-ci",
    "A/B user-level revenue/session CSV to Winsorized p99 Welch t-test & CI JSON": "cx-ab-welch-ttest-aov-calc",
    "Multi-variant / multi-metric experiment p-values to Benjamini-Hochberg FDR q": "cx-ab-fdr-bh-pvalue-adjust",
    "A/B experiment guardrail CSV (p95 latency, crash %, refund %) to ship/block QA": "cx-ab-guardrail-noninferior",
    "Experiment platform namespace hash-bucket configs to <=100% traffic & overlap": "cx-exp-layer-traffic-cap-100",
    "Experiment A/B counts segmented by iOS/Android/Web to Simpson's paradox alert": "cx-ab-simpson-segment-check",
    "Product metric baseline, MDE, daily DAU & arm split to required test runtime": "cx-ab-power-runtime-days",
    "Scheduled concurrent product experiments JSON to same-route/component clash": "cx-exp-dom-overlap-conflict",
    "Long-term 5% global product holdback cohort CSV to 6-mo cumulative revenue lift": "cx-holdback-ltv-lift-tracker",
    "Experiment pre-registration spec vs final readout doc to HARKing metric drift": "cx-exp-prereg-kpi-audit",
    "LaunchDarkly/Statsig feature-flag rule trees JSON to shadowed & dead clauses": "cx-flag-targeting-dead-rule",
    "Retired feature-flag removal git diff + flag key to dead-branch verify QA": "cx-flag-cleanup-pr-diff-qa",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
    "cx-ecom-lcp-preload-font-qa": ('tags',),
    "cx-hreflang-xml-vs-html-diff": ('xml_locs', 'html_locs'),
    "cx-backlog-stale-orphan-audit": ('issues',),
    "cx-story-point-fib-split-qa": ('points',),
    "cx-retro-action-completion-tie": ('actions',),
    "cx-okr-roadmap-link-coverage": ('okrs', 'epics'),
    "cx-squad-doublebook-conflict": ('assigns',),
    "cx-sunset-arr-exposure-audit": ('accounts',),
    "cx-ab-prop-ztest-wilson-ci": ('ctrl_conv', 'ctrl_n', 'var_conv', 'var_n'),
    "cx-ab-welch-ttest-aov-calc": ('ctrl_aov', 'var_aov'),
    "cx-ab-fdr-bh-pvalue-adjust": ('pvals_bps', 'alpha_bps'),
    "cx-ab-guardrail-noninferior": ('checks',),
    "cx-exp-layer-traffic-cap-100": ('slices',),
    "cx-ab-simpson-segment-check": ('segs',),
    "cx-ab-power-runtime-days": ('n_per_arm', 'dau', 'split_pct'),
    "cx-exp-dom-overlap-conflict": ('routes',),
    "cx-holdback-ltv-lift-tracker": ('treat_ltv', 'hold_ltv'),
    "cx-exp-prereg-kpi-audit": ('prereg', 'readout'),
    "cx-flag-targeting-dead-rule": ('rules',),
    "cx-flag-cleanup-pr-diff-qa": ('flag_refs',),
}

RX_INT = re.compile(r"^-?[0-9]+$")
RX_DIG = re.compile(r"^[0-9]+$")
RX_LBL = re.compile(r"^[A-Za-z0-9._-]+$")
FIB_SET = {1, 2, 3, 5, 8, 13, 21}


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _has_ctl(s: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in s)


def _split_pipe(v: Any) -> list[str] | None:
    if type(v) is not str or not v.strip() or _has_ctl(v):
        return None
    out = [x.strip() for x in v.split("|")]
    return out if all(out) else None


def _parse_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for ln in raw.splitlines():
        s = ln.strip()
        if s.startswith("Subject:"):
            slug = SUBJECT_MAP.get(s[len("Subject:"):].strip())
        elif s.startswith("- ") and ":" in s:
            k, v = s[2:].split(":", 1)
            key, val_s = k.strip(), v.strip()
            if val_s == "true":
                kv[key] = True
            elif val_s == "false":
                kv[key] = False
            elif RX_INT.match(val_s):
                kv[key] = int(val_s)
            elif len(val_s) >= 2 and val_s[0] == '"' and val_s[-1] == '"':
                try:
                    kv[key] = json.loads(val_s)
                except Exception:
                    kv[key] = val_s[1:-1]
            else:
                kv[key] = val_s
    return slug, kv


def _bad_res(wf: str) -> dict[str, Any]:
    return {"error": "bad_input", "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf not in REQ_FIELDS:
        return _bad_res(wf)
    miss = [k for k in REQ_FIELDS[wf] if k not in f]
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "cx-ecom-lcp-preload-font-qa":
        ts = _split_pipe(f["tags"])
        if ts is None:
            return _bad_res(wf)
        ms = 0
        for tk in ts:
            if ":" not in tk:
                return _bad_res(wf)
            k, v = tk.split(":", 1)
            if not RX_LBL.fullmatch(k) or v not in ("ok", "miss"):
                return _bad_res(wf)
            if v == "miss":
                ms += 1
        return {"missing_tags": ms, "qa_ok": ms == 0, "status": "valid", "task_id": wf}
    if wf == "cx-hreflang-xml-vs-html-diff":
        xl, hl = _split_pipe(f["xml_locs"]), _split_pipe(f["html_locs"])
        if xl is None or hl is None:
            return _bad_res(wf)
        hs = set(hl)
        return {"missing_in_html": sum(1 for x in xl if x not in hs), "status": "valid", "task_id": wf}
    if wf == "cx-backlog-stale-orphan-audit":
        ts = _split_pipe(f["issues"])
        if ts is None:
            return _bad_res(wf)
        st = orp = 0
        for tk in ts:
            ps = tk.split(":")
            if len(ps) != 3 or not RX_LBL.fullmatch(ps[0]) or not RX_DIG.fullmatch(ps[1]) or not RX_LBL.fullmatch(ps[2]):
                return _bad_res(wf)
            if int(ps[1]) > 90:
                st += 1
            if ps[2] == "none":
                orp += 1
        return {"orphan_count": orp, "stale_90d": st, "status": "valid", "task_id": wf}
    if wf == "cx-story-point-fib-split-qa":
        ts = _split_pipe(f["points"])
        if ts is None or not all(RX_DIG.fullmatch(x) for x in ts):
            return _bad_res(wf)
        ns = [int(x) for x in ts]
        return {"needs_split": sum(1 for x in ns if x > 8), "non_fib": sum(1 for x in ns if x not in FIB_SET), "status": "valid", "task_id": wf}
    if wf == "cx-retro-action-completion-tie":
        ts = _split_pipe(f["actions"])
        if ts is None:
            return _bad_res(wf)
        dn = lt = 0
        for tk in ts:
            if ":" not in tk:
                return _bad_res(wf)
            k, v = tk.split(":", 1)
            if not RX_LBL.fullmatch(k) or v not in ("done", "open", "late"):
                return _bad_res(wf)
            if v == "done":
                dn += 1
            elif v == "late":
                lt += 1
        return {"closed_count": dn, "overdue_count": lt, "status": "valid", "task_id": wf}
    if wf == "cx-okr-roadmap-link-coverage":
        ok, ep = _split_pipe(f["okrs"]), _split_pipe(f["epics"])
        if ok is None or ep is None:
            return _bad_res(wf)
        so, se = set(ok), set(ep)
        return {"orphan_okrs": len(so - se), "rogue_epics": len(se - so), "status": "valid", "task_id": wf}
    if wf == "cx-squad-doublebook-conflict":
        ts = _split_pipe(f["assigns"])
        if ts is None:
            return _bad_res(wf)
        ct: dict[str, int] = {}
        for tk in ts:
            if ":" not in tk:
                return _bad_res(wf)
            nm, sq = tk.split(":", 1)
            if not RX_LBL.fullmatch(nm) or not RX_LBL.fullmatch(sq):
                return _bad_res(wf)
            ct[nm] = ct.get(nm, 0) + 1
        return {"double_booked": sum(1 for v in ct.values() if v >= 2), "status": "valid", "task_id": wf}
    if wf == "cx-sunset-arr-exposure-audit":
        ts = _split_pipe(f["accounts"])
        if ts is None:
            return _bad_res(wf)
        tot = 0
        for tk in ts:
            if ":" not in tk:
                return _bad_res(wf)
            ac, am = tk.split(":", 1)
            if not RX_LBL.fullmatch(ac) or not RX_DIG.fullmatch(am):
                return _bad_res(wf)
            tot += int(am)
        return {"acct_count": len(ts), "arr_at_risk": tot, "status": "valid", "task_id": wf}
    if wf == "cx-ab-prop-ztest-wilson-ci":
        cc, cn, vc, vn = f["ctrl_conv"], f["ctrl_n"], f["var_conv"], f["var_n"]
        if any(type(x) is not int for x in (cc, cn, vc, vn)) or cn <= 0 or vn <= 0 or cc < 0 or vc < 0 or cc > cn or vc > vn:
            return _bad_res(wf)
        return {"ctrl_bps": (cc * 10000) // cn, "status": "valid", "task_id": wf, "var_bps": (vc * 10000) // vn}
    if wf == "cx-ab-welch-ttest-aov-calc":
        ca, va = f["ctrl_aov"], f["var_aov"]
        if type(ca) is not int or type(va) is not int or ca < 0 or va < 0:
            return _bad_res(wf)
        return {"lift_cents": va - ca, "positive_lift": va > ca, "status": "valid", "task_id": wf}
    if wf == "cx-ab-fdr-bh-pvalue-adjust":
        ts, ab = _split_pipe(f["pvals_bps"]), f["alpha_bps"]
        if ts is None or type(ab) is not int or ab <= 0 or not all(RX_DIG.fullmatch(x) for x in ts):
            return _bad_res(wf)
        ps = sorted(int(x) for x in ts)
        n = len(ps)
        sg = max((i for i, p in enumerate(ps, 1) if p * n <= ab * i), default=0)
        return {"sig_count": sg, "status": "valid", "task_id": wf, "tested_count": n}
    if wf == "cx-ab-guardrail-noninferior":
        ts = _split_pipe(f["checks"])
        if ts is None:
            return _bad_res(wf)
        fl = 0
        for tk in ts:
            if ":" not in tk:
                return _bad_res(wf)
            k, v = tk.split(":", 1)
            if not RX_LBL.fullmatch(k) or v not in ("ok", "fail"):
                return _bad_res(wf)
            if v == "fail":
                fl += 1
        return {"failed_guards": fl, "ship_ok": fl == 0, "status": "valid", "task_id": wf}
    if wf == "cx-exp-layer-traffic-cap-100":
        ts = _split_pipe(f["slices"])
        if ts is None:
            return _bad_res(wf)
        tt = 0
        for tk in ts:
            if ":" not in tk:
                return _bad_res(wf)
            k, v = tk.split(":", 1)
            if not RX_LBL.fullmatch(k) or not RX_DIG.fullmatch(v):
                return _bad_res(wf)
            tt += int(v)
        return {"over_100": tt > 100, "status": "valid", "task_id": wf, "total_pct": tt}
    if wf == "cx-ab-simpson-segment-check":
        ts = _split_pipe(f["segs"])
        if ts is None:
            return _bad_res(wf)
        dn = up = 0
        for tk in ts:
            if ":" not in tk:
                return _bad_res(wf)
            k, v = tk.split(":", 1)
            if not RX_LBL.fullmatch(k) or v not in ("up", "down"):
                return _bad_res(wf)
            if v == "up":
                up += 1
            else:
                dn += 1
        return {"down_segs": dn, "paradox_risk": up > 0 and dn > 0, "status": "valid", "task_id": wf}
    if wf == "cx-ab-power-runtime-days":
        n, d, sp = f["n_per_arm"], f["dau"], f["split_pct"]
        if any(type(x) is not int for x in (n, d, sp)) or n <= 0 or d <= 0 or sp <= 0 or sp > 100:
            return _bad_res(wf)
        ef = (d * sp) // 100
        if ef <= 0:
            return _bad_res(wf)
        return {"runtime_days": (n * 2 + ef - 1) // ef, "status": "valid", "task_id": wf}
    if wf == "cx-exp-dom-overlap-conflict":
        ts = _split_pipe(f["routes"])
        if ts is None:
            return _bad_res(wf)
        uq = set(ts)
        return {"conflict_count": len(ts) - len(uq), "status": "valid", "task_id": wf, "unique_routes": len(uq)}
    if wf == "cx-holdback-ltv-lift-tracker":
        tl, hl = f["treat_ltv"], f["hold_ltv"]
        if type(tl) is not int or type(hl) is not int or tl < 0 or hl < 0:
            return _bad_res(wf)
        return {"lift_positive": tl > hl, "ltv_delta": tl - hl, "status": "valid", "task_id": wf}
    if wf == "cx-exp-prereg-kpi-audit":
        pr, rd = _split_pipe(f["prereg"]), _split_pipe(f["readout"])
        if pr is None or rd is None:
            return _bad_res(wf)
        ex = len(set(rd) - set(pr))
        return {"drift_detected": ex > 0, "extra_kpis": ex, "status": "valid", "task_id": wf}
    if wf == "cx-flag-targeting-dead-rule":
        ts = _split_pipe(f["rules"])
        if ts is None:
            return _bad_res(wf)
        lv = ds = 0
        for tk in ts:
            if ":" not in tk:
                return _bad_res(wf)
            k, v = tk.split(":", 1)
            if not RX_LBL.fullmatch(k) or v not in ("live", "dead", "shadow"):
                return _bad_res(wf)
            if v == "live":
                lv += 1
            else:
                ds += 1
        return {"dead_or_shadow": ds, "live_count": lv, "status": "valid", "task_id": wf}
    if wf == "cx-flag-cleanup-pr-diff-qa":
        fr = f["flag_refs"]
        if type(fr) is not int or fr < 0:
            return _bad_res(wf)
        return {"clean_pr": fr == 0, "remaining_refs": fr, "status": "valid", "task_id": wf}
    return _bad_res(wf)


def _fmt_typed(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    out = []
    for k in sorted(bullets):
        v = bullets[k]
        t = "bool" if type(v) is bool else ("int" if type(v) is int else "str")
        out.append(f"{k}:{t}")
    return ", ".join(out)


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw or _has_ctl(raw.replace("\n", "").replace("\r", "")):
        return ["FIX: empty or control-char output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _parse_memo(memo)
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
                return [f"FIX: EXTRA HALLUCINATED KEY '{k}' not listed as a bullet in the input memo; omit absent keys completely."]
        for k in bullets:
            if not _eq_strict(flds[k], bullets[k]):
                if type(bullets[k]) is str and type(flds[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(flds[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes verbatim, NO extra quotes or splitting)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            tkeys = _fmt_typed(bullets)
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                return [f"FIX: EXTRA HALLUCINATED KEY! fields must contain ONLY the input bullet key(s): [{tkeys}]. Omit all absent keys."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields was empty or missing bullet(s); input lists [{tkeys}]. Extract every listed bullet verbatim."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: rendered output disagrees with input bullet key(s): [{tkeys}]. Copy each listed bullet verbatim with exact JSON types (str=quoted single string, int=bare number, bool=true/false)."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: invalid expected object."]
    if set(obj.keys()) == {"workflow", "fields"}:
        got = _compute(obj["workflow"], obj["fields"])
        return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]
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
