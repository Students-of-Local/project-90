#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n91-cx-crm-04."""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from typing import Any

RX_NUM = re.compile(r"^[0-9]+$")
RX_ID = re.compile(r"^[A-Za-z0-9._-]+$")
FIB = frozenset((1, 2, 3, 5, 8, 13, 21))

SPEC_REQ: dict[str, tuple[str, ...]] = {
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


def _i(v: Any) -> bool:
    return type(v) is int


def _s(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _pipe(v: Any) -> list[str] | None:
    if not _s(v):
        return None
    ps = [x.strip() for x in v.split("|")]
    return ps if all(ps) else None


def _err(wf: str) -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": "bad_input"}


def _need(wf: str, m: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": m}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict or set(payload.keys()) != {"workflow", "fields"}:
        return _err("unknown")
    wf, f = payload["workflow"], payload["fields"]
    if type(wf) is not str or wf not in SPEC_REQ or type(f) is not dict:
        return _err(wf if type(wf) is str else "unknown")
    missing = [k for k in SPEC_REQ[wf] if k not in f]
    if missing:
        return _need(wf, missing)

    if wf == "cx-ecom-lcp-preload-font-qa":
        ps = _pipe(f["tags"])
        if ps is None:
            return _err(wf)
        ms = 0
        for p in ps:
            if ":" not in p:
                return _err(wf)
            k, v = p.split(":", 1)
            if not RX_ID.fullmatch(k) or v not in ("ok", "miss"):
                return _err(wf)
            ms += int(v == "miss")
        return {"task_id": wf, "status": "valid", "missing_tags": ms, "qa_ok": ms == 0}
    if wf == "cx-hreflang-xml-vs-html-diff":
        xl, hl = _pipe(f["xml_locs"]), _pipe(f["html_locs"])
        if xl is None or hl is None:
            return _err(wf)
        hs = set(hl)
        return {"task_id": wf, "status": "valid", "missing_in_html": sum(1 for x in xl if x not in hs)}
    if wf == "cx-backlog-stale-orphan-audit":
        ps = _pipe(f["issues"])
        if ps is None:
            return _err(wf)
        st = orp = 0
        for p in ps:
            pts = p.split(":")
            if len(pts) != 3 or not RX_ID.fullmatch(pts[0]) or not RX_NUM.fullmatch(pts[1]) or not RX_ID.fullmatch(pts[2]):
                return _err(wf)
            st += int(int(pts[1]) > 90)
            orp += int(pts[2] == "none")
        return {"task_id": wf, "status": "valid", "stale_90d": st, "orphan_count": orp}
    if wf == "cx-story-point-fib-split-qa":
        ps = _pipe(f["points"])
        if ps is None or not all(RX_NUM.fullmatch(p) for p in ps):
            return _err(wf)
        ns = [int(p) for p in ps]
        return {"task_id": wf, "status": "valid", "non_fib": sum(1 for n in ns if n not in FIB), "needs_split": sum(1 for n in ns if n > 8)}
    if wf == "cx-retro-action-completion-tie":
        ps = _pipe(f["actions"])
        if ps is None:
            return _err(wf)
        dn = lt = 0
        for p in ps:
            if ":" not in p:
                return _err(wf)
            k, v = p.split(":", 1)
            if not RX_ID.fullmatch(k) or v not in ("done", "open", "late"):
                return _err(wf)
            dn += int(v == "done")
            lt += int(v == "late")
        return {"task_id": wf, "status": "valid", "closed_count": dn, "overdue_count": lt}
    if wf == "cx-okr-roadmap-link-coverage":
        ok, ep = _pipe(f["okrs"]), _pipe(f["epics"])
        if ok is None or ep is None:
            return _err(wf)
        oset, eset = set(ok), set(ep)
        return {"task_id": wf, "status": "valid", "orphan_okrs": len(oset - eset), "rogue_epics": len(eset - oset)}
    if wf == "cx-squad-doublebook-conflict":
        ps = _pipe(f["assigns"])
        if ps is None:
            return _err(wf)
        seen: dict[str, int] = {}
        for p in ps:
            if ":" not in p:
                return _err(wf)
            nm, sq = p.split(":", 1)
            if not RX_ID.fullmatch(nm) or not RX_ID.fullmatch(sq):
                return _err(wf)
            seen[nm] = seen.get(nm, 0) + 1
        return {"task_id": wf, "status": "valid", "double_booked": sum(1 for v in seen.values() if v > 1)}
    if wf == "cx-sunset-arr-exposure-audit":
        ps = _pipe(f["accounts"])
        if ps is None:
            return _err(wf)
        tot = 0
        for p in ps:
            if ":" not in p:
                return _err(wf)
            ac, amt = p.split(":", 1)
            if not RX_ID.fullmatch(ac) or not RX_NUM.fullmatch(amt):
                return _err(wf)
            tot += int(amt)
        return {"task_id": wf, "status": "valid", "acct_count": len(ps), "arr_at_risk": tot}
    if wf == "cx-ab-prop-ztest-wilson-ci":
        cc, cn, vc, vn = f["ctrl_conv"], f["ctrl_n"], f["var_conv"], f["var_n"]
        if not (_i(cc) and _i(cn) and _i(vc) and _i(vn)) or cn <= 0 or vn <= 0 or cc < 0 or vc < 0 or cc > cn or vc > vn:
            return _err(wf)
        return {"task_id": wf, "status": "valid", "ctrl_bps": (cc * 10000) // cn, "var_bps": (vc * 10000) // vn}
    if wf == "cx-ab-welch-ttest-aov-calc":
        ca, va = f["ctrl_aov"], f["var_aov"]
        if not (_i(ca) and _i(va)) or ca < 0 or va < 0:
            return _err(wf)
        return {"task_id": wf, "status": "valid", "lift_cents": va - ca, "positive_lift": va > ca}
    if wf == "cx-ab-fdr-bh-pvalue-adjust":
        ps, ab = _pipe(f["pvals_bps"]), f["alpha_bps"]
        if ps is None or not _i(ab) or ab <= 0 or not all(RX_NUM.fullmatch(p) for p in ps):
            return _err(wf)
        pvs = sorted(int(p) for p in ps)
        m = len(pvs)
        sig = 0
        for idx, pv in enumerate(pvs, 1):
            if pv * m <= ab * idx:
                sig = idx
        return {"task_id": wf, "status": "valid", "tested_count": m, "sig_count": sig}
    if wf == "cx-ab-guardrail-noninferior":
        ps = _pipe(f["checks"])
        if ps is None:
            return _err(wf)
        fl = 0
        for p in ps:
            if ":" not in p:
                return _err(wf)
            k, v = p.split(":", 1)
            if not RX_ID.fullmatch(k) or v not in ("ok", "fail"):
                return _err(wf)
            fl += int(v == "fail")
        return {"task_id": wf, "status": "valid", "failed_guards": fl, "ship_ok": fl == 0}
    if wf == "cx-exp-layer-traffic-cap-100":
        ps = _pipe(f["slices"])
        if ps is None:
            return _err(wf)
        tot = 0
        for p in ps:
            if ":" not in p:
                return _err(wf)
            k, v = p.split(":", 1)
            if not RX_ID.fullmatch(k) or not RX_NUM.fullmatch(v):
                return _err(wf)
            tot += int(v)
        return {"task_id": wf, "status": "valid", "total_pct": tot, "over_100": tot > 100}
    if wf == "cx-ab-simpson-segment-check":
        ps = _pipe(f["segs"])
        if ps is None:
            return _err(wf)
        dn = up = 0
        for p in ps:
            if ":" not in p:
                return _err(wf)
            k, v = p.split(":", 1)
            if not RX_ID.fullmatch(k) or v not in ("up", "down"):
                return _err(wf)
            up += int(v == "up")
            dn += int(v == "down")
        return {"task_id": wf, "status": "valid", "down_segs": dn, "paradox_risk": up > 0 and dn > 0}
    if wf == "cx-ab-power-runtime-days":
        n, d, sp = f["n_per_arm"], f["dau"], f["split_pct"]
        if not (_i(n) and _i(d) and _i(sp)) or n <= 0 or d <= 0 or sp <= 0 or sp > 100:
            return _err(wf)
        eff = (d * sp) // 100
        if eff <= 0:
            return _err(wf)
        need = n * 2
        return {"task_id": wf, "status": "valid", "runtime_days": (need + eff - 1) // eff}
    if wf == "cx-exp-dom-overlap-conflict":
        ps = _pipe(f["routes"])
        if ps is None:
            return _err(wf)
        uq = set(ps)
        return {"task_id": wf, "status": "valid", "unique_routes": len(uq), "conflict_count": len(ps) - len(uq)}
    if wf == "cx-holdback-ltv-lift-tracker":
        tl, hl = f["treat_ltv"], f["hold_ltv"]
        if not (_i(tl) and _i(hl)) or tl < 0 or hl < 0:
            return _err(wf)
        return {"task_id": wf, "status": "valid", "ltv_delta": tl - hl, "lift_positive": tl > hl}
    if wf == "cx-exp-prereg-kpi-audit":
        pr, rd = _pipe(f["prereg"]), _pipe(f["readout"])
        if pr is None or rd is None:
            return _err(wf)
        ex = len(set(rd) - set(pr))
        return {"task_id": wf, "status": "valid", "extra_kpis": ex, "drift_detected": ex > 0}
    if wf == "cx-flag-targeting-dead-rule":
        ps = _pipe(f["rules"])
        if ps is None:
            return _err(wf)
        lv = ds = 0
        for p in ps:
            if ":" not in p:
                return _err(wf)
            k, v = p.split(":", 1)
            if not RX_ID.fullmatch(k) or v not in ("live", "dead", "shadow"):
                return _err(wf)
            lv += int(v == "live")
            ds += int(v != "live")
        return {"task_id": wf, "status": "valid", "live_count": lv, "dead_or_shadow": ds}
    if wf == "cx-flag-cleanup-pr-diff-qa":
        fr = f["flag_refs"]
        if not _i(fr) or fr < 0:
            return _err(wf)
        return {"task_id": wf, "status": "valid", "remaining_refs": fr, "clean_pr": fr == 0}
    return _err(wf)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=False)
    args = ap.parse_args(argv)
    raw = sys.stdin.read() if not args.input else open(args.input, encoding="utf-8").read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        payload = json.loads(raw)
    except Exception:
        print("FIX: invalid JSON input")
        return 1
    if type(payload) is not dict or set(payload.keys()) != {"workflow", "fields"}:
        print("FIX: input must be a JSON object with keys workflow and fields")
        return 1
    print(json.dumps(render_payload(payload), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
