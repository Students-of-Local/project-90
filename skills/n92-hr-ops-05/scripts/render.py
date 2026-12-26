#!/usr/bin/env python3
"""Deterministic renderer for n92-hr-ops-05."""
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


def _c_regret(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["exits"]
    if not _is_str(raw): return _bad("hr-analytics-regret-turnover")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-analytics-regret-turnover")
    reg = sum(1 for _, r in rs if r.lower() in ("high", "top"))
    return {"task_id": "hr-analytics-regret-turnover", "status": "valid", "regrettable_count": reg, "total_exits": len(rs)}

def _c_bradford(f: dict[str, Any]) -> dict[str, Any]:
    spells, days = f["spells"], f["total_days"]
    if not (_is_int(spells) and spells >= 0 and _is_int(days) and days >= 0): return _bad("hr-analytics-bradford-absence")
    score = spells * spells * days
    return {"task_id": "hr-analytics-bradford-absence", "status": "valid", "bradford_score": score, "alert": score >= 250}

def _c_enps(f: dict[str, Any]) -> dict[str, Any]:
    pro, det, tot = f["promoters"], f["detractors"], f["respondents"]
    if not (_is_int(pro) and pro >= 0 and _is_int(det) and det >= 0 and _is_int(tot) and tot >= 1 and pro + det <= tot): return _bad("hr-analytics-enps-k5-anonymity")
    supp = tot < 5
    return {"task_id": "hr-analytics-enps-k5-anonymity", "status": "valid", "suppressed": supp, "enps": 0 if supp else ((pro - det) * 100) // tot}

def _c_retro(f: dict[str, Any]) -> dict[str, Any]:
    days, open_ts = f["retro_days"], f["pending_timesheets"]
    if not (_is_int(days) and days >= 0 and _is_int(open_ts) and open_ts >= 0): return _bad("hr-org-transfer-retro-cascade")
    return {"task_id": "hr-org-transfer-retro-cascade", "status": "valid", "cascade_needed": open_ts > 0 and days > 0, "pending_timesheets": open_ts}

def _c_promo(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["months"]
    if not _is_str(raw): return _bad("hr-org-promo-velocity-cohort")
    ms = _list(raw)
    if ms is None: return _bad("hr-org-promo-velocity-cohort")
    vals = []
    for m_s in ms:
        m = _as_int(m_s)
        if m is None or m < 0: return _bad("hr-org-promo-velocity-cohort")
        vals.append(m)
    vals.sort()
    return {"task_id": "hr-org-promo-velocity-cohort", "status": "valid", "median_months": vals[len(vals) // 2], "cohort_size": len(vals)}

def _c_drift(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["titles"]
    if not _is_str(raw): return _bad("hr-org-job-arch-title-drift")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-org-job-arch-title-drift")
    drift = sum(1 for a, b in rs if a.lower() != b.lower())
    return {"task_id": "hr-org-job-arch-title-drift", "status": "valid", "drift_count": drift, "total_roles": len(rs)}

def _c_intfill(f: dict[str, Any]) -> dict[str, Any]:
    internal, external = f["internal_hires"], f["external_hires"]
    if not (_is_int(internal) and internal >= 0 and _is_int(external) and external >= 0 and internal + external > 0): return _bad("hr-analytics-internal-fill-ratio")
    return {"task_id": "hr-analytics-internal-fill-ratio", "status": "valid", "internal_pct": (internal * 100) // (internal + external)}

def _c_ot(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["weekly_hrs"]
    if not _is_str(raw): return _bad("hr-analytics-overtime-burn-alert")
    ws = _list(raw)
    if ws is None: return _bad("hr-analytics-overtime-burn-alert")
    ot_wks = 0
    for w_s in ws:
        w = _as_int(w_s)
        if w is None or w < 0: return _bad("hr-analytics-overtime-burn-alert")
        if w > 40: ot_wks += 1
    return {"task_id": "hr-analytics-overtime-burn-alert", "status": "valid", "ot_weeks": ot_wks, "burn_alert": ot_wks >= 4}

def _c_yield(f: dict[str, Any]) -> dict[str, Any]:
    applied, offered = f["applied"], f["offered"]
    if not (_is_int(applied) and applied > 0 and _is_int(offered) and 0 <= offered <= applied): return _bad("hr-analytics-dei-pipeline-yield")
    return {"task_id": "hr-analytics-dei-pipeline-yield", "status": "valid", "yield_bps": (offered * 10000) // applied}

def _c_hygiene(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["missing_counts"]
    if not _is_str(raw): return _bad("hr-analytics-hris-data-hygiene")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-analytics-hris-data-hygiene")
    tot = 0
    for _, c_s in rs:
        c = _as_int(c_s)
        if c is None or c < 0: return _bad("hr-analytics-hris-data-hygiene")
        tot += c
    return {"task_id": "hr-analytics-hris-data-hygiene", "status": "valid", "total_missing": tot, "clean": tot == 0}

def _c_cred(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["shifts"]
    if not _is_str(raw): return _bad("hr-wfm-credential-gated-shifts")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-wfm-credential-gated-shifts")
    exp = sum(1 for _, st in rs if st.lower() == "expired")
    return {"task_id": "hr-wfm-credential-gated-shifts", "status": "valid", "blocked_shifts": exp, "compliant": exp == 0}

def _c_bid(f: dict[str, Any]) -> dict[str, Any]:
    r1, r2 = f["bid_a_rank"], f["bid_b_rank"]
    if not (_is_int(r1) and r1 >= 1 and _is_int(r2) and r2 >= 1): return _bad("hr-wfm-union-seniority-bid-alloc")
    win = "bid_a" if r1 < r2 else ("bid_b" if r2 < r1 else "tie")
    return {"task_id": "hr-wfm-union-seniority-bid-alloc", "status": "valid", "winner": win}

def _c_floater(f: dict[str, Any]) -> dict[str, Any]:
    breaks, cov = f["concurrent_breaks"], f["floaters"]
    if not (_is_int(breaks) and breaks >= 0 and _is_int(cov) and cov >= 0): return _bad("hr-wfm-break-relief-floater-sim")
    return {"task_id": "hr-wfm-break-relief-floater-sim", "status": "valid", "covered": cov >= breaks, "shortfall": max(0, breaks - cov)}

def _c_splh(f: dict[str, Any]) -> dict[str, Any]:
    sales, hrs = f["sales_usd"], f["labor_hrs"]
    if not (_is_int(sales) and sales >= 0 and _is_int(hrs) and hrs > 0): return _bad("hr-wfm-splh-labor-variance")
    return {"task_id": "hr-wfm-splh-labor-variance", "status": "valid", "splh_usd": sales // hrs}

def _c_clopen(f: dict[str, Any]) -> dict[str, Any]:
    gap = f["rest_hours"]
    if not (_is_int(gap) and gap >= 0): return _bad("hr-wfm-clopening-11h-gap-lint")
    return {"task_id": "hr-wfm-clopening-11h-gap-lint", "status": "valid", "clopening_violation": gap < 11, "short_hrs": max(0, 11 - gap)}

def _c_split(f: dict[str, Any]) -> dict[str, Any]:
    gap_m, max_m = f["unpaid_gap_min"], f["max_gap_min"]
    if not (_is_int(gap_m) and gap_m >= 0 and _is_int(max_m) and max_m > 0): return _bad("hr-wfm-split-shift-commute-min")
    return {"task_id": "hr-wfm-split-shift-commute-min", "status": "valid", "within_limit": gap_m <= max_m}

def _c_standby(f: dict[str, Any]) -> dict[str, Any]:
    callouts, pool = f["callouts"], f["standby_available"]
    if not (_is_int(callouts) and callouts >= 0 and _is_int(pool) and pool >= 0): return _bad("hr-wfm-standby-pool-call-fill")
    return {"task_id": "hr-wfm-standby-pool-call-fill", "status": "valid", "zero_ot_filled": min(callouts, pool), "ot_needed": max(0, callouts - pool)}

def _c_rot(f: dict[str, Any]) -> dict[str, Any]:
    seq = f["rotation"]
    if not _is_str(seq): return _bad("hr-wfm-fatigue-night-rotation")
    ss = _list(seq)
    if ss is None: return _bad("hr-wfm-fatigue-night-rotation")
    order = {"D": 0, "E": 1, "N": 2}
    back = 0
    for i in range(len(ss) - 1):
        a, b = ss[i].upper(), ss[i + 1].upper()
        if a in order and b in order and order[b] < order[a]: back += 1
    return {"task_id": "hr-wfm-fatigue-night-rotation", "status": "valid", "backward_jumps": back, "forward_safe": back == 0}

def _c_guard(f: dict[str, Any]) -> dict[str, Any]:
    card, armed, permit = f["guard_card_ok"], f["armed_post"], f["firearm_permit_ok"]
    if not (type(card) is bool and type(armed) is bool and type(permit) is bool): return _bad("hr-wfm-security-guard-card-post")
    return {"task_id": "hr-wfm-security-guard-card-post", "status": "valid", "post_cleared": card and (not armed or permit)}

def _c_ncns(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["logs"]
    if not _is_str(raw): return _bad("hr-wfm-attendance-no-call-noshow")
    rs = _list(raw)
    if rs is None: return _bad("hr-wfm-attendance-no-call-noshow")
    ncns = sum(1 for x in rs if x.upper() == "NCNS")
    return {"task_id": "hr-wfm-attendance-no-call-noshow", "status": "valid", "ncns_count": ncns, "log_count": len(rs)}


SPECS = {
    "hr-analytics-regret-turnover": (("exits",), _c_regret),
    "hr-analytics-bradford-absence": (("spells", "total_days"), _c_bradford),
    "hr-analytics-enps-k5-anonymity": (("detractors", "promoters", "respondents"), _c_enps),
    "hr-org-transfer-retro-cascade": (("pending_timesheets", "retro_days"), _c_retro),
    "hr-org-promo-velocity-cohort": (("months",), _c_promo),
    "hr-org-job-arch-title-drift": (("titles",), _c_drift),
    "hr-analytics-internal-fill-ratio": (("external_hires", "internal_hires"), _c_intfill),
    "hr-analytics-overtime-burn-alert": (("weekly_hrs",), _c_ot),
    "hr-analytics-dei-pipeline-yield": (("applied", "offered"), _c_yield),
    "hr-analytics-hris-data-hygiene": (("missing_counts",), _c_hygiene),
    "hr-wfm-credential-gated-shifts": (("shifts",), _c_cred),
    "hr-wfm-union-seniority-bid-alloc": (("bid_a_rank", "bid_b_rank"), _c_bid),
    "hr-wfm-break-relief-floater-sim": (("concurrent_breaks", "floaters"), _c_floater),
    "hr-wfm-splh-labor-variance": (("labor_hrs", "sales_usd"), _c_splh),
    "hr-wfm-clopening-11h-gap-lint": (("rest_hours",), _c_clopen),
    "hr-wfm-split-shift-commute-min": (("max_gap_min", "unpaid_gap_min"), _c_split),
    "hr-wfm-standby-pool-call-fill": (("callouts", "standby_available"), _c_standby),
    "hr-wfm-fatigue-night-rotation": (("rotation",), _c_rot),
    "hr-wfm-security-guard-card-post": (("armed_post", "firearm_permit_ok", "guard_card_ok"), _c_guard),
    "hr-wfm-attendance-no-call-noshow": (("logs",), _c_ncns),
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
