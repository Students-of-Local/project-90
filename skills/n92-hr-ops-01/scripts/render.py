#!/usr/bin/env python3
"""Deterministic renderer for n92-hr-ops-01."""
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


def _c_trades(f: dict[str, Any]) -> dict[str, Any]:
    hrs, certs = f["appr_hours"], f["certs"]
    if not (_is_int(hrs) and hrs >= 0 and _is_str(certs)): return _bad("hr-resume-trades-certs-extract")
    cl = _list(certs)
    if cl is None: return _bad("hr-resume-trades-certs-extract")
    return {"task_id": "hr-resume-trades-certs-extract", "status": "valid", "appr_hours": hrs, "cert_count": len(cl)}

def _c_gap(f: dict[str, Any]) -> dict[str, Any]:
    months, max_gap = f["net_months"], f["max_gap_days"]
    if not (_is_int(months) and months >= 0 and _is_int(max_gap) and max_gap >= 0): return _bad("hr-resume-tenure-gap-audit")
    return {"task_id": "hr-resume-tenure-gap-audit", "status": "valid", "net_months": months, "gap_flag": max_gap > 90}

def _c_auth(f: dict[str, Any]) -> dict[str, Any]:
    auth, spon = f["work_authorized"], f["needs_sponsorship"]
    if not (type(auth) is bool and type(spon) is bool): return _bad("hr-resume-work-auth-parse")
    return {"task_id": "hr-resume-work-auth-parse", "status": "valid", "eligible_no_spon": auth and not spon}

def _c_il(f: dict[str, Any]) -> dict[str, Any]:
    posted, days = f["internal_posted"], f["notice_days"]
    if not (type(posted) is bool and _is_int(days) and days >= 0): return _bad("hr-jd-il-hb3129-notice-check")
    return {"task_id": "hr-jd-il-hb3129-notice-check", "status": "valid", "hb3129_compliant": posted and days <= 14}

def _c_gender(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["terms"]
    if not _is_str(raw): return _bad("hr-jd-gender-coded-lexicon")
    ts = _list(raw)
    if ts is None: return _bad("hr-jd-gender-coded-lexicon")
    hits = sum(1 for t in ts if t.lower() in ("rockstar", "ninja", "dominant", "nurturing"))
    return {"task_id": "hr-jd-gender-coded-lexicon", "status": "valid", "coded_hits": hits, "neutral": hits == 0}

def _c_parity(f: dict[str, Any]) -> dict[str, Any]:
    hr_s, ats_s = f["hris_fields"], f["ats_fields"]
    if not (_is_str(hr_s) and _is_str(ats_s)): return _bad("hr-jd-internal-external-parity")
    hl, al = _list(hr_s), _list(ats_s)
    if hl is None or al is None: return _bad("hr-jd-internal-external-parity")
    diff = len(set(hl) ^ set(al))
    return {"task_id": "hr-jd-internal-external-parity", "status": "valid", "diff_count": diff, "in_sync": diff == 0}

def _c_minqual(f: dict[str, Any]) -> dict[str, Any]:
    req_s, met_s = f["required"], f["met"]
    if not (_is_str(req_s) and _is_str(met_s)): return _bad("hr-screen-min-qual-checklist")
    rl, ml = _list(req_s), _list(met_s)
    if rl is None or ml is None: return _bad("hr-screen-min-qual-checklist")
    miss = len(set(rl) - set(ml))
    return {"task_id": "hr-screen-min-qual-checklist", "status": "valid", "missing_quals": miss, "qualified": miss == 0}

def _c_knockout(f: dict[str, Any]) -> dict[str, Any]:
    claimed, verified = f["claimed_yrs"], f["resume_yrs"]
    if not (_is_int(claimed) and claimed >= 0 and _is_int(verified) and verified >= 0): return _bad("hr-screen-knockout-consistency")
    return {"task_id": "hr-screen-knockout-consistency", "status": "valid", "conflict": claimed > verified, "delta_yrs": claimed - verified}

def _c_yoe(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["ranges"]
    if not _is_str(raw): return _bad("hr-screen-nonoverlap-skill-yrs")
    rs = _rows(raw, "-", 2)
    if rs is None: return _bad("hr-screen-nonoverlap-skill-yrs")
    iv = []
    for a_s, b_s in rs:
        a, b = _as_int(a_s), _as_int(b_s)
        if a is None or b is None or b < a: return _bad("hr-screen-nonoverlap-skill-yrs")
        iv.append((a, b))
    iv.sort()
    merged = [list(iv[0])]
    for a, b in iv[1:]:
        if a <= merged[-1][1]:
            if b > merged[-1][1]: merged[-1][1] = b
        else:
            merged.append([a, b])
    return {"task_id": "hr-screen-nonoverlap-skill-yrs", "status": "valid", "unique_years": sum(b - a for a, b in merged)}

def _c_degree(f: dict[str, Any]) -> dict[str, Any]:
    has_deg, yrs, sub_yrs = f["has_degree"], f["years_exp"], f["sub_years"]
    if not (type(has_deg) is bool and _is_int(yrs) and yrs >= 0 and _is_int(sub_yrs) and sub_yrs >= 0): return _bad("hr-screen-degree-equiv-sub")
    return {"task_id": "hr-screen-degree-equiv-sub", "status": "valid", "qualified": has_deg or yrs >= sub_yrs}

def _c_coi(f: dict[str, Any]) -> dict[str, Any]:
    same_mgr, disclosed = f["same_chain"], f["disclosed"]
    if not (type(same_mgr) is bool and type(disclosed) is bool): return _bad("hr-screen-nepotism-coi-check")
    return {"task_id": "hr-screen-nepotism-coi-check", "status": "valid", "conflict": same_mgr, "escalate": same_mgr and not disclosed}

def _c_mob(f: dict[str, Any]) -> dict[str, Any]:
    tenure_m, perf_ok = f["tenure_months"], f["good_standing"]
    if not (_is_int(tenure_m) and tenure_m >= 0 and type(perf_ok) is bool): return _bad("hr-screen-internal-mobility-gate")
    return {"task_id": "hr-screen-internal-mobility-gate", "status": "valid", "eligible": tenure_m >= 12 and perf_ok}

def _c_rubric(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["scores"]
    if not _is_str(raw): return _bad("hr-screen-weighted-rubric-score")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-screen-weighted-rubric-score")
    tot = wsum = 0
    for sc_s, w_s in rs:
        sc, w = _as_int(sc_s), _as_int(w_s)
        if sc is None or w is None or w <= 0: return _bad("hr-screen-weighted-rubric-score")
        tot += sc * w
        wsum += w
    return {"task_id": "hr-screen-weighted-rubric-score", "status": "valid", "weighted_score": tot // wsum}

def _c_lang(f: dict[str, Any]) -> dict[str, Any]:
    score, min_s = f["level_num"], f["min_level"]
    if not (_is_int(score) and score >= 0 and _is_int(min_s) and min_s >= 0): return _bad("hr-screen-language-score-gate")
    return {"task_id": "hr-screen-language-score-gate", "status": "valid", "fluent_pass": score >= min_s}

def _c_typing(f: dict[str, Any]) -> dict[str, Any]:
    gross, errs, mins = f["gross_wpm"], f["errors"], f["minutes"]
    if not (_is_int(gross) and gross >= 0 and _is_int(errs) and errs >= 0 and _is_int(mins) and mins >= 1): return _bad("hr-screen-typed-skills-test-qa")
    net = max(0, gross - (errs // mins))
    return {"task_id": "hr-screen-typed-skills-test-qa", "status": "valid", "net_wpm": net, "pass_45": net >= 45}

def _c_ats(f: dict[str, Any]) -> dict[str, Any]:
    raw, sla = f["cands"], f["sla_days"]
    if not (_is_str(raw) and _is_int(sla) and sla > 0): return _bad("hr-screen-ats-stage-sla-age")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-screen-ats-stage-sla-age")
    stalled = 0
    for _, d_s in rs:
        d = _as_int(d_s)
        if d is None or d < 0: return _bad("hr-screen-ats-stage-sla-age")
        if d > sla: stalled += 1
    return {"task_id": "hr-screen-ats-stage-sla-age", "status": "valid", "stalled_count": stalled, "total_cands": len(rs)}

def _c_burnout(f: dict[str, Any]) -> dict[str, Any]:
    raw, cap = f["daily_counts"], f["weekly_cap"]
    if not (_is_str(raw) and _is_int(cap) and cap > 0): return _bad("hr-loop-burnout-load-cap")
    cs = _list(raw)
    if cs is None: return _bad("hr-loop-burnout-load-cap")
    tot = 0
    for c_s in cs:
        c = _as_int(c_s)
        if c is None or c < 0: return _bad("hr-loop-burnout-load-cap")
        tot += c
    return {"task_id": "hr-loop-burnout-load-cap", "status": "valid", "weekly_total": tot, "over_cap": tot > cap}

def _c_debrief(f: dict[str, Any]) -> dict[str, Any]:
    hrs = f["elapsed_bus_hrs"]
    if not (_is_int(hrs) and hrs >= 0): return _bad("hr-loop-48h-debrief-sla")
    return {"task_id": "hr-loop-48h-debrief-sla", "status": "valid", "sla_ok": hrs <= 48, "overage_hrs": max(0, hrs - 48)}

def _c_ada_pad(f: dict[str, Any]) -> dict[str, Any]:
    base_m, pct = f["base_minutes"], f["extra_pct"]
    if not (_is_int(base_m) and base_m > 0 and _is_int(pct) and 0 <= pct <= 200): return _bad("hr-loop-ada-accomm-padding")
    return {"task_id": "hr-loop-ada-accomm-padding", "status": "valid", "padded_minutes": base_m + (base_m * pct) // 100}

def _c_takehome(f: dict[str, Any]) -> dict[str, Any]:
    raw, sla = f["items"], f["sla_days"]
    if not (_is_str(raw) and _is_int(sla) and sla > 0): return _bad("hr-loop-takehome-sla-tracker")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-loop-takehome-sla-tracker")
    late = 0
    for _, d_s in rs:
        d = _as_int(d_s)
        if d is None or d < 0: return _bad("hr-loop-takehome-sla-tracker")
        if d > sla: late += 1
    return {"task_id": "hr-loop-takehome-sla-tracker", "status": "valid", "late_count": late, "item_count": len(rs)}


SPECS = {
    "hr-resume-trades-certs-extract": (("appr_hours", "certs"), _c_trades),
    "hr-resume-tenure-gap-audit": (("max_gap_days", "net_months"), _c_gap),
    "hr-resume-work-auth-parse": (("needs_sponsorship", "work_authorized"), _c_auth),
    "hr-jd-il-hb3129-notice-check": (("internal_posted", "notice_days"), _c_il),
    "hr-jd-gender-coded-lexicon": (("terms",), _c_gender),
    "hr-jd-internal-external-parity": (("ats_fields", "hris_fields"), _c_parity),
    "hr-screen-min-qual-checklist": (("met", "required"), _c_minqual),
    "hr-screen-knockout-consistency": (("claimed_yrs", "resume_yrs"), _c_knockout),
    "hr-screen-nonoverlap-skill-yrs": (("ranges",), _c_yoe),
    "hr-screen-degree-equiv-sub": (("has_degree", "sub_years", "years_exp"), _c_degree),
    "hr-screen-nepotism-coi-check": (("disclosed", "same_chain"), _c_coi),
    "hr-screen-internal-mobility-gate": (("good_standing", "tenure_months"), _c_mob),
    "hr-screen-weighted-rubric-score": (("scores",), _c_rubric),
    "hr-screen-language-score-gate": (("level_num", "min_level"), _c_lang),
    "hr-screen-typed-skills-test-qa": (("errors", "gross_wpm", "minutes"), _c_typing),
    "hr-screen-ats-stage-sla-age": (("cands", "sla_days"), _c_ats),
    "hr-loop-burnout-load-cap": (("daily_counts", "weekly_cap"), _c_burnout),
    "hr-loop-48h-debrief-sla": (("elapsed_bus_hrs",), _c_debrief),
    "hr-loop-ada-accomm-padding": (("base_minutes", "extra_pct"), _c_ada_pad),
    "hr-loop-takehome-sla-tracker": (("items", "sla_days"), _c_takehome),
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
