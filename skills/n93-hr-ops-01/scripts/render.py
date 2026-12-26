#!/usr/bin/env python3
"""Deterministic renderer for n93-hr-ops-01."""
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


def _c_calib(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["panel_status"]
    if not _is_str(raw): return _bad("hr-loop-calibrated-gate-check")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-loop-calibrated-gate-check")
    uncal = sum(1 for _, st in rs if st.lower() != "cal")
    return {"task_id": "hr-loop-calibrated-gate-check", "status": "valid", "uncalibrated": uncal, "gate_ok": uncal == 0}

def _c_nda(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["nda_status"]
    if not _is_str(raw): return _bad("hr-loop-nda-precheck-gate")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-loop-nda-precheck-gate")
    unsig = sum(1 for _, st in rs if st.lower() != "signed")
    return {"task_id": "hr-loop-nda-precheck-gate", "status": "valid", "unsigned": unsig, "hold": unsig > 0}

def _c_funnel(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["outcomes"]
    if not _is_str(raw): return _bad("hr-loop-funnel-conversion-calc")
    rs = _list(raw)
    if rs is None: return _bad("hr-loop-funnel-conversion-calc")
    passed = sum(1 for x in rs if x.lower() == "pass")
    return {"task_id": "hr-loop-funnel-conversion-calc", "status": "valid", "pass_pct": (passed * 100) // len(rs)}

def _c_hc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["packet_docs"]
    if not _is_str(raw): return _bad("hr-loop-hc-packet-completeness")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-loop-hc-packet-completeness")
    miss = sum(1 for _, st in rs if st.lower() != "ok")
    return {"task_id": "hr-loop-hc-packet-completeness", "status": "valid", "missing": miss, "ready": miss == 0}

def _c_coi(f: dict[str, Any]) -> dict[str, Any]:
    cand_emp, panel_emps = f["cand_emp"], f["panel_emps"]
    if not (_is_str(cand_emp) and _is_str(panel_emps)): return _bad("hr-loop-former-coworker-coi")
    ps = _list(panel_emps)
    if ps is None: return _bad("hr-loop-former-coworker-coi")
    hit = cand_emp.lower() in [p.lower() for p in ps]
    return {"task_id": "hr-loop-former-coworker-coi", "status": "valid", "coi_alert": hit}

def _c_booth(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["slot_map"]
    if not _is_str(raw): return _bad("hr-loop-career-fair-booth-sched")
    rs = _rows(raw, ":", 2)
    if rs is None: return _bad("hr-loop-career-fair-booth-sched")
    gaps = sum(1 for _, st in rs if st.lower() == "open")
    return {"task_id": "hr-loop-career-fair-booth-sched", "status": "valid", "gaps": gaps, "full_cover": gaps == 0}

def _c_veto(f: dict[str, Any]) -> dict[str, Any]:
    br_ok, hired = f["bar_raiser_ok"], f["hired"]
    if not (type(br_ok) is bool and type(hired) is bool): return _bad("hr-loop-bar-raiser-veto-log")
    return {"task_id": "hr-loop-bar-raiser-veto-log", "status": "valid", "policy_exception": hired and not br_ok}

def _c_blind(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cues"]
    if not _is_str(raw): return _bad("hr-loop-blind-work-history-prep")
    cs = _list(raw)
    if cs is None: return _bad("hr-loop-blind-work-history-prep")
    bad_n = sum(1 for c in cs if c.lower() in ("school", "grad_yr", "age"))
    return {"task_id": "hr-loop-blind-work-history-prep", "status": "valid", "cue_cnt": bad_n, "clean": bad_n == 0}

def _c_iso(f: dict[str, Any]) -> dict[str, Any]:
    annual_fmv = f["annual_fmv_usd"]
    if not (_is_int(annual_fmv) and annual_fmv >= 0): return _bad("hr-offer-iso-100k-limit-check")
    excess = max(0, annual_fmv - 100000)
    return {"task_id": "hr-offer-iso-100k-limit-check", "status": "valid", "iso_usd": min(annual_fmv, 100000), "nso_excess_usd": excess}

def _c_flsa(f: dict[str, Any]) -> dict[str, Any]:
    salary, floor = f["salary_usd"], f["state_floor_usd"]
    if not (_is_int(salary) and salary >= 0 and _is_int(floor) and floor >= 0): return _bad("hr-offer-flsa-salary-threshold")
    return {"task_id": "hr-offer-flsa-salary-threshold", "status": "valid", "exempt_ok": salary >= floor, "gap_usd": max(0, floor - salary)}

def _c_expiry(f: dict[str, Any]) -> dict[str, Any]:
    days_left = f["days_left"]
    if not _is_int(days_left): return _bad("hr-offer-expiry-countdown")
    return {"task_id": "hr-offer-expiry-countdown", "status": "valid", "expired": days_left < 0, "urgent": 0 <= days_left <= 3}

def _c_wtpa(f: dict[str, Any]) -> dict[str, Any]:
    hourly, ot_mult_x10 = f["hourly_usd"], f["ot_mult_x10"]
    if not (_is_int(hourly) and hourly >= 0 and _is_int(ot_mult_x10) and ot_mult_x10 >= 10): return _bad("hr-offer-ny-wtpa-notice-gen")
    return {"task_id": "hr-offer-ny-wtpa-notice-gen", "status": "valid", "ot_rate_usd": (hourly * ot_mult_x10) // 10}

def _c_13mo(f: dict[str, Any]) -> dict[str, Any]:
    monthly_usd, mandatory = f["monthly_usd"], f["mandatory_13th"]
    if not (_is_int(monthly_usd) and monthly_usd >= 0 and type(mandatory) is bool): return _bad("hr-offer-intl-13th-month-check")
    return {"task_id": "hr-offer-intl-13th-month-check", "status": "valid", "annual_usd": monthly_usd * (13 if mandatory else 12)}

def _c_aca(f: dict[str, Any]) -> dict[str, Any]:
    hrs_wk = f["hrs_per_wk"]
    if not (_is_int(hrs_wk) and 0 <= hrs_wk <= 168): return _bad("hr-offer-parttime-benefit-gate")
    return {"task_id": "hr-offer-parttime-benefit-gate", "status": "valid", "aca_eligible": hrs_wk >= 30, "hrs_per_wk": hrs_wk}

def _c_i9sec(f: dict[str, Any]) -> dict[str, Any]:
    sec1_day, sec2_day = f["sec1_day"], f["sec2_day"]
    if not (_is_int(sec1_day) and _is_int(sec2_day)): return _bad("hr-i9-sec1-sec2-deadline-audit")
    return {"task_id": "hr-i9-sec1-sec2-deadline-audit", "status": "valid", "sec1_ok": sec1_day <= 1, "sec2_ok": sec2_day <= 3}

def _c_suppb(f: dict[str, Any]) -> dict[str, Any]:
    days_to_exp = f["days_to_exp"]
    if not _is_int(days_to_exp): return _bad("hr-i9-supp-b-reverify-alert")
    tier = "expired" if days_to_exp < 0 else ("30d" if days_to_exp <= 30 else ("60d" if days_to_exp <= 60 else ("90d" if days_to_exp <= 90 else "ok")))
    return {"task_id": "hr-i9-supp-b-reverify-alert", "status": "valid", "alert_tier": tier}

def _c_i9purge(f: dict[str, Any]) -> dict[str, Any]:
    hire_yr, term_yr = f["hire_yr"], f["term_yr"]
    if not (_is_int(hire_yr) and 1986 <= hire_yr <= 2100 and _is_int(term_yr) and hire_yr <= term_yr <= 2100): return _bad("hr-i9-retention-purge-calc")
    return {"task_id": "hr-i9-retention-purge-calc", "status": "valid", "purge_yr": max(hire_yr + 3, term_yr + 1)}

def _c_minor(f: dict[str, Any]) -> dict[str, Any]:
    age, has_permit = f["age"], f["has_permit"]
    if not (_is_int(age) and 14 <= age <= 99 and type(has_permit) is bool): return _bad("hr-work-permit-minor-docs")
    return {"task_id": "hr-work-permit-minor-docs", "status": "valid", "cleared": age >= 18 or has_permit, "is_minor": age < 18}

def _c_casick(f: dict[str, Any]) -> dict[str, Any]:
    accrued, used = f["accrued_hrs"], f["used_hrs"]
    if not (_is_int(accrued) and accrued >= 0 and _is_int(used) and used >= 0): return _bad("hr-sick-ca-sb616-accrual-cap")
    return {"task_id": "hr-sick-ca-sb616-accrual-cap", "status": "valid", "compliant": accrued >= 40 or used <= accrued, "short_hrs": max(0, 40 - accrued)}

def _c_nysick(f: dict[str, Any]) -> dict[str, Any]:
    headcount = f["headcount"]
    if not (_is_int(headcount) and headcount >= 1): return _bad("hr-sick-ny-employer-size-tier")
    cap = 56 if headcount >= 100 else 40
    return {"task_id": "hr-sick-ny-employer-size-tier", "status": "valid", "annual_cap_hrs": cap}


SPECS = {
    "hr-loop-calibrated-gate-check": (("panel_status",), _c_calib),
    "hr-loop-nda-precheck-gate": (("nda_status",), _c_nda),
    "hr-loop-funnel-conversion-calc": (("outcomes",), _c_funnel),
    "hr-loop-hc-packet-completeness": (("packet_docs",), _c_hc),
    "hr-loop-former-coworker-coi": (("cand_emp", "panel_emps"), _c_coi),
    "hr-loop-career-fair-booth-sched": (("slot_map",), _c_booth),
    "hr-loop-bar-raiser-veto-log": (("bar_raiser_ok", "hired"), _c_veto),
    "hr-loop-blind-work-history-prep": (("cues",), _c_blind),
    "hr-offer-iso-100k-limit-check": (("annual_fmv_usd",), _c_iso),
    "hr-offer-flsa-salary-threshold": (("salary_usd", "state_floor_usd"), _c_flsa),
    "hr-offer-expiry-countdown": (("days_left",), _c_expiry),
    "hr-offer-ny-wtpa-notice-gen": (("hourly_usd", "ot_mult_x10"), _c_wtpa),
    "hr-offer-intl-13th-month-check": (("mandatory_13th", "monthly_usd"), _c_13mo),
    "hr-offer-parttime-benefit-gate": (("hrs_per_wk",), _c_aca),
    "hr-i9-sec1-sec2-deadline-audit": (("sec1_day", "sec2_day"), _c_i9sec),
    "hr-i9-supp-b-reverify-alert": (("days_to_exp",), _c_suppb),
    "hr-i9-retention-purge-calc": (("hire_yr", "term_yr"), _c_i9purge),
    "hr-work-permit-minor-docs": (("age", "has_permit"), _c_minor),
    "hr-sick-ca-sb616-accrual-cap": (("accrued_hrs", "used_hrs"), _c_casick),
    "hr-sick-ny-employer-size-tier": (("headcount",), _c_nysick),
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
