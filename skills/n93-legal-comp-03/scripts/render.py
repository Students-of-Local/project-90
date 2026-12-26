#!/usr/bin/env python3
"""Deterministic renderer for n93-legal-comp-03."""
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

def _has_cycle(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    color: dict[str, int] = {}
    for start in nodes:
        if color.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        color[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = color.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    color[v] = 1
                    stack.append((v, 0))
            else:
                color[u] = 2
                stack.pop()
    return False


def _c_safeharbor(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["scan_flags"]
    if not _is_str(raw): return _bad("leg-hipaa-safeharbor-csv-audit")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-hipaa-safeharbor-csv-audit")
    hits = sum(1 for _, st in rs if st.lower() == "hit")
    return {"task_id": "leg-hipaa-safeharbor-csv-audit", "status": "valid", "compliant": hits == 0, "total_flags": hits}

def _c_oauth(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["grants"]
    if not _is_str(raw): return _bad("leg-shadow-oauth-app-triage")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-shadow-oauth-app-triage")
    shad = sum(1 for _, st in rs if st.lower() != "ok")
    return {"task_id": "leg-shadow-oauth-app-triage", "status": "valid", "shadow_cnt": shad, "risk": shad > 0}

def _c_label(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["labels"]
    if not _is_str(raw): return _bad("leg-drive-label-coverage-audit")
    rs = _list(raw)
    if rs is None: return _bad("leg-drive-label-coverage-audit")
    labeled = sum(1 for x in rs if x.lower() != "none")
    return {"task_id": "leg-drive-label-coverage-audit", "status": "valid", "unlabeled": len(rs) - labeled, "pct": (labeled * 100) // len(rs)}

def _c_salt(f: dict[str, Any]) -> dict[str, Any]:
    age_days, max_days = f["age_days"], f["max_days"]
    if not (_is_int(age_days) and age_days >= 0 and _is_int(max_days) and max_days >= 1): return _bad("leg-pseudo-salt-rotation-audit")
    return {"task_id": "leg-pseudo-salt-rotation-audit", "status": "valid", "overdue": age_days > max_days, "days_over": max(0, age_days - max_days)}

def _c_soc2samp(f: dict[str, Any]) -> dict[str, Any]:
    pop = f["population"]
    if not (_is_int(pop) and pop >= 1): return _bad("leg-soc2-sample-size-calc")
    samp = 1 if pop == 1 else (5 if pop <= 12 else (15 if pop <= 52 else 25))
    return {"task_id": "leg-soc2-sample-size-calc", "status": "valid", "sample_size": samp}

def _c_cc81(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["pr_links"]
    if not _is_str(raw): return _bad("leg-soc2-pr-change-mgmt-tieout")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-soc2-pr-change-mgmt-tieout")
    un = sum(1 for _, t in rs if t.lower() == "none")
    return {"task_id": "leg-soc2-pr-change-mgmt-tieout", "status": "valid", "unlinked": un, "parity_ok": un == 0}

def _c_uar(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["reviews"]
    if not _is_str(raw): return _bad("leg-soc2-quarterly-uar-audit")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-soc2-quarterly-uar-audit")
    pend = sum(1 for _, st in rs if st.lower() != "ok")
    return {"task_id": "leg-soc2-quarterly-uar-audit", "status": "valid", "pending": pend, "complete": pend == 0}

def _c_vendor(f: dict[str, Any]) -> dict[str, Any]:
    days_since = f["days_since_review"]
    if not (_is_int(days_since) and days_since >= 0): return _bad("leg-soc2-vendor-annual-review")
    return {"task_id": "leg-soc2-vendor-annual-review", "status": "valid", "overdue": days_since > 365, "days_over": max(0, days_since - 365)}

def _c_risk(f: dict[str, Any]) -> dict[str, Any]:
    like, imp = f["likelihood"], f["impact"]
    if not (_is_int(like) and 1 <= like <= 5 and _is_int(imp) and 1 <= imp <= 5): return _bad("leg-soc2-risk-register-math")
    sc = like * imp
    tier = "high" if sc >= 15 else ("medium" if sc >= 8 else "low")
    return {"task_id": "leg-soc2-risk-register-math", "status": "valid", "score": sc, "tier": tier}

def _c_polack(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["acks"]
    if not _is_str(raw): return _bad("leg-soc2-policy-ack-reconcile")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-soc2-policy-ack-reconcile")
    acked = sum(1 for _, st in rs if st.lower() == "ok")
    return {"task_id": "leg-soc2-policy-ack-reconcile", "status": "valid", "missing": len(rs) - acked, "pct": (acked * 100) // len(rs)}

def _c_iso(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["controls"]
    if not _is_str(raw): return _bad("leg-iso27001-soa-93-audit")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-iso27001-soa-93-audit")
    app = [st for _, st in rs if st.lower() != "na"]
    impl = sum(1 for st in app if st.lower() == "ok")
    return {"task_id": "leg-iso27001-soa-93-audit", "status": "valid", "gap_cnt": len(app) - impl, "complete": len(app) == impl}

def _c_hipaasg(f: dict[str, Any]) -> dict[str, Any]:
    req_ok, addr_ok = f["req_met"], f["addr_met"]
    if not (type(req_ok) is bool and type(addr_ok) is bool): return _bad("leg-hipaa-safeguard-eval-lint")
    return {"task_id": "leg-hipaa-safeguard-eval-lint", "status": "valid", "pass_rule": req_ok and addr_ok}

def _c_hipaatrn(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["roster"]
    if not _is_str(raw): return _bad("leg-hipaa-training-sanction-log")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-hipaa-training-sanction-log")
    over = sum(1 for _, st in rs if st.lower() != "ok")
    return {"task_id": "leg-hipaa-training-sanction-log", "status": "valid", "overdue": over, "compliant": over == 0}

def _c_sra(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["assets"]
    if not _is_str(raw): return _bad("leg-hipaa-sra-ephi-coverage")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("leg-hipaa-sra-ephi-coverage")
    cov = sum(1 for _, st in rs if st.lower() == "ok")
    return {"task_id": "leg-hipaa-sra-ephi-coverage", "status": "valid", "uncovered": len(rs) - cov, "pct": (cov * 100) // len(rs)}

def _c_nist(f: dict[str, Any]) -> dict[str, Any]:
    current, target = f["current_tier"], f["target_tier"]
    if not (_is_int(current) and 1 <= current <= 4 and _is_int(target) and 1 <= target <= 4): return _bad("leg-nist-csf-2-tier-gap")
    return {"task_id": "leg-nist-csf-2-tier-gap", "status": "valid", "gap": max(0, target - current), "on_target": current >= target}

def _c_nis2(f: dict[str, Any]) -> dict[str, Any]:
    hrs = f["hours_elapsed"]
    if not (_is_int(hrs) and hrs >= 0): return _bad("leg-nis2-24h-72h-notice-calc")
    return {"task_id": "leg-nis2-24h-72h-notice-calc", "status": "valid", "past_24h": hrs > 24, "past_72h": hrs > 72}

def _c_sod(f: dict[str, Any]) -> dict[str, Any]:
    roles, pair_a, pair_b = f["user_roles"], f["sod_a"], f["sod_b"]
    if not (_is_str(roles) and _is_str(pair_a) and _is_str(pair_b)): return _bad("leg-sox-sod-conflict-matrix")
    rs = _list(roles)
    if rs is None: return _bad("leg-sox-sod-conflict-matrix")
    hit = (pair_a in rs) and (pair_b in rs)
    return {"task_id": "leg-sox-sod-conflict-matrix", "status": "valid", "conflict": hit}

def _c_aml(f: dict[str, Any]) -> dict[str, Any]:
    tx_sum, days_since = f["tx_sum_usd"], f["days_since_alert"]
    if not (_is_int(tx_sum) and tx_sum >= 0 and _is_int(days_since) and days_since >= 0): return _bad("leg-aml-structuring-sar-clock")
    return {"task_id": "leg-aml-structuring-sar-clock", "status": "valid", "near_10k": 8000 <= tx_sum < 10000, "sar_overdue": days_since > 30}

def _c_ofac(f: dict[str, Any]) -> dict[str, Any]:
    score, signed = f["match_score"], f["signed_off"]
    if not (_is_int(score) and 0 <= score <= 100 and type(signed) is bool): return _bad("leg-ofac-sdn-disposition-audit")
    return {"task_id": "leg-ofac-sdn-disposition-audit", "status": "valid", "escalate": score >= 85 and not signed}

def _c_finra(f: dict[str, Any]) -> dict[str, Any]:
    worm_ok, retain_yrs = f["worm_locked"], f["retain_yrs"]
    if not (type(worm_ok) is bool and _is_int(retain_yrs) and retain_yrs >= 0): return _bad("leg-finra-17a4-worm-audit")
    return {"task_id": "leg-finra-17a4-worm-audit", "status": "valid", "compliant": worm_ok and retain_yrs >= 6}


SPECS = {
    "leg-hipaa-safeharbor-csv-audit": (("scan_flags",), _c_safeharbor),
    "leg-shadow-oauth-app-triage": (("grants",), _c_oauth),
    "leg-drive-label-coverage-audit": (("labels",), _c_label),
    "leg-pseudo-salt-rotation-audit": (("age_days", "max_days"), _c_salt),
    "leg-soc2-sample-size-calc": (("population",), _c_soc2samp),
    "leg-soc2-pr-change-mgmt-tieout": (("pr_links",), _c_cc81),
    "leg-soc2-quarterly-uar-audit": (("reviews",), _c_uar),
    "leg-soc2-vendor-annual-review": (("days_since_review",), _c_vendor),
    "leg-soc2-risk-register-math": (("impact", "likelihood"), _c_risk),
    "leg-soc2-policy-ack-reconcile": (("acks",), _c_polack),
    "leg-iso27001-soa-93-audit": (("controls",), _c_iso),
    "leg-hipaa-safeguard-eval-lint": (("addr_met", "req_met"), _c_hipaasg),
    "leg-hipaa-training-sanction-log": (("roster",), _c_hipaatrn),
    "leg-hipaa-sra-ephi-coverage": (("assets",), _c_sra),
    "leg-nist-csf-2-tier-gap": (("current_tier", "target_tier"), _c_nist),
    "leg-nis2-24h-72h-notice-calc": (("hours_elapsed",), _c_nis2),
    "leg-sox-sod-conflict-matrix": (("sod_a", "sod_b", "user_roles"), _c_sod),
    "leg-aml-structuring-sar-clock": (("days_since_alert", "tx_sum_usd"), _c_aml),
    "leg-ofac-sdn-disposition-audit": (("match_score", "signed_off"), _c_ofac),
    "leg-finra-17a4-worm-audit": (("retain_yrs", "worm_locked"), _c_finra),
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
