#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-16 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "us-tax-official-form-assembly": ('forms', 'total_tax'),
    "us-tax-signature-ready-packet": ('filings', 'signed_n'),
    "utility-tier-bill-verify": ('kwh', 'tier1_cap'),
    "zero-based-budget-plan": ('income', 'bills'),
    "cx-cancel-flow-step-parity": ('signup_n', 'cancel_n'),
    "cx-empty-state-coverage-qa": ('routes', 'covered'),
    "cx-export-schema-compat-qa": ('old_cols', 'new_cols'),
    "cx-nps-detractor-loop-tie": ('detractors', 'closed'),
    "cx-oauth-app-scope-audit": ('scopes', 'ttl_hr'),
    "cx-onboarding-lift-cohort": ('a_pct', 'b_pct'),
    "cx-privacy-banner-region-qa": ('regions', 'optin'),
    "cx-push-optin-prompt-funnel": ('shown', 'opted'),
    "cx-qpr-deck-metric-tieout": ('deck_val', 'bi_val'),
    "cx-ratelimit-429-impact-calc": ('qps_list', 'limit'),
    "cx-rbac-seat-matrix-check": ('role_perms', 'route_req'),
    "cx-sandbox-prod-flag-parity": ('sbx_flags', 'prod_flags'),
    "cx-scim-seat-sync-audit": ('scim_ids', 'app_ids'),
    "cx-sdk-version-eol-audit": ('maj_ver', 'min_eol'),
    "cx-soc2-pr-approval-trail": ('deploys', 'approved'),
    "leg-alj-hearing-notice-sla": ('notice_days', 'min_days'),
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



def _r_tf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fs, tx = _plist(f["forms"]), f["total_tax"]
    if not fs or type(tx) is not int or tx < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "form_count": len(fs), "tax_due": tx}

def _r_tp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fl, sg = _plist(f["filings"]), f["signed_n"]
    if not fl or type(sg) is not int or sg < 0 or sg > len(fl): return _inv(wf)
    return {"task_id": wf, "status": "valid", "ready": sg == len(fl), "unsigned_n": len(fl) - sg}

def _r_ut(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    k, c = f["kwh"], f["tier1_cap"]
    if type(k) is not int or type(c) is not int or k < 0 or c <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "tier1_kwh": min(k, c), "tier2_kwh": max(0, k - c)}

def _r_zb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    inc, bs = f["income"], _pints(f["bills"])
    if type(inc) is not int or inc < 0 or not bs: return _inv(wf)
    rem = inc - sum(bs)
    return {"task_id": wf, "status": "valid", "unallocated": rem, "balanced": rem == 0}

def _r_cn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    su, cn = f["signup_n"], f["cancel_n"]
    if type(su) is not int or type(cn) is not int or su <= 0 or cn <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "parity_ok": cn <= su, "extra_clicks": max(0, cn - su)}

def _r_es(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rt, cv = _plist(f["routes"]), _plist(f["covered"])
    if not rt or cv is None: return _inv(wf)
    ms = len(set(rt) - set(cv))
    return {"task_id": wf, "status": "valid", "missing_views": ms, "qa_pass": ms == 0}

def _r_ex(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    oc, nc = _plist(f["old_cols"]), _plist(f["new_cols"])
    if not oc or not nc: return _inv(wf)
    dropped = len(set(oc) - set(nc))
    return {"task_id": wf, "status": "valid", "dropped_cols": dropped, "compat_ok": dropped == 0}

def _r_nps(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dt, cl = _plist(f["detractors"]), _plist(f["closed"])
    if not dt or cl is None: return _inv(wf)
    op = len(set(dt) - set(cl))
    return {"task_id": wf, "status": "valid", "open_detractors": op, "loop_closed": op == 0}

def _r_oa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, tl = _plist(f["scopes"]), f["ttl_hr"]
    if not sc or type(tl) is not int or tl <= 0: return _inv(wf)
    wild = any("*" in x for x in sc)
    return {"task_id": wf, "status": "valid", "has_wildcard": wild, "ttl_ok": tl <= 24}

def _r_ob(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["a_pct"], f["b_pct"]
    if type(a) is not int or type(b) is not int or min(a, b) < 0 or max(a, b) > 100: return _inv(wf)
    return {"task_id": wf, "status": "valid", "lift_pp": b - a}

def _r_pb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rg, oi = _plist(f["regions"]), f["optin"]
    if not rg or type(oi) is not bool: return _inv(wf)
    strict = any(r.upper() in ("EU", "UK") for r in rg)
    return {"task_id": wf, "status": "valid", "banner_ok": (not strict) or oi}

def _r_ps(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sh, op = f["shown"], f["opted"]
    if type(sh) is not int or type(op) is not int or sh <= 0 or op < 0 or op > sh: return _inv(wf)
    return {"task_id": wf, "status": "valid", "optin_pct": (op * 100) // sh}

def _r_qp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dv, bv = f["deck_val"], f["bi_val"]
    if type(dv) is not int or type(bv) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta": dv - bv, "parity": dv == bv}

def _r_rl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    qs, lm = _pints(f["qps_list"]), f["limit"]
    if not qs or type(lm) is not int or lm <= 0: return _inv(wf)
    th = sum(1 for q in qs if q > lm)
    return {"task_id": wf, "status": "valid", "throttled_n": th}

def _r_rb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rp, rr = _plist(f["role_perms"]), _plist(f["route_req"])
    if not rp or not rr: return _inv(wf)
    return {"task_id": wf, "status": "valid", "authorized": set(rr).issubset(set(rp))}

def _r_fl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sf, pf = _plist(f["sbx_flags"]), _plist(f["prod_flags"])
    if not sf or not pf: return _inv(wf)
    dr = len(set(sf) ^ set(pf))
    return {"task_id": wf, "status": "valid", "drift_count": dr, "in_sync": dr == 0}

def _r_sc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    si, ai = _plist(f["scim_ids"]), _plist(f["app_ids"])
    if not si or ai is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_app": len(set(si) - set(ai)), "extra_app": len(set(ai) - set(si))}

def _r_sd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mv, me = f["maj_ver"], f["min_eol"]
    if type(mv) is not int or type(me) is not int or mv < 0 or me < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "eol_flag": mv < me}

def _r_s2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, ap = _plist(f["deploys"]), _plist(f["approved"])
    if not dp or ap is None: return _inv(wf)
    un = len(set(dp) - set(ap))
    return {"task_id": wf, "status": "valid", "unapproved_n": un, "soc2_ok": un == 0}

def _r_alj(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nd, md = f["notice_days"], f["min_days"]
    if type(nd) is not int or type(md) is not int or nd < 0 or md <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sla_ok": nd >= md, "shortfall": max(0, md - nd)}

HANDLERS = {
    "us-tax-official-form-assembly": _r_tf,
    "us-tax-signature-ready-packet": _r_tp,
    "utility-tier-bill-verify": _r_ut,
    "zero-based-budget-plan": _r_zb,
    "cx-cancel-flow-step-parity": _r_cn,
    "cx-empty-state-coverage-qa": _r_es,
    "cx-export-schema-compat-qa": _r_ex,
    "cx-nps-detractor-loop-tie": _r_nps,
    "cx-oauth-app-scope-audit": _r_oa,
    "cx-onboarding-lift-cohort": _r_ob,
    "cx-privacy-banner-region-qa": _r_pb,
    "cx-push-optin-prompt-funnel": _r_ps,
    "cx-qpr-deck-metric-tieout": _r_qp,
    "cx-ratelimit-429-impact-calc": _r_rl,
    "cx-rbac-seat-matrix-check": _r_rb,
    "cx-sandbox-prod-flag-parity": _r_fl,
    "cx-scim-seat-sync-audit": _r_sc,
    "cx-sdk-version-eol-audit": _r_sd,
    "cx-soc2-pr-approval-trail": _r_s2,
    "leg-alj-hearing-notice-sla": _r_alj,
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
