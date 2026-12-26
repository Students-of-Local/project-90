#!/usr/bin/env python3
"""Independent checker for n93-hr-ops-01."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'assigned interviewers + calibration ledger csv to uncalibrated block list': 'hr-loop-calibrated-gate-check', 'upcoming onsite/technical loop roster + e-sign csv to unsigned nda hold': 'hr-loop-nda-precheck-gate', 'ats stage-transition log csv to pass-through %, time-to-fill & source roi': 'hr-loop-funnel-conversion-calc', 'hiring-committee packet json to missing-artifact & calibration gate qa': 'hr-loop-hc-packet-completeness', 'candidate prior-employer spans + panelist resumes to overlap coi alert': 'hr-loop-former-coworker-coi', 'campus career-fair booth shifts + staff travel list to 100%-covered grid': 'hr-loop-career-fair-booth-sched', 'ats debrief outcomes + bar-raiser sign-offs to policy-exception audit': 'hr-loop-bar-raiser-veto-log', 'interviewer prep packet markdown to candidate pedigree & age-cue strip': 'hr-loop-blind-work-history-prep', 'iso option grant + 409a fmv + vesting dates to irc §422(d) nso split': 'hr-offer-iso-100k-limit-check', 'exempt offer salary + work state to federal & ca/ny/wa/co/ak floor check': 'hr-offer-flsa-salary-threshold', 'pending extended offers csv to expiration countdown & follow-up queue': 'hr-offer-expiry-countdown', 'new-hire ny pay profile json to ny labor law §195.1 wtpa notice fields': 'hr-offer-ny-wtpa-notice-gen', 'global offer terms + country rules json to statutory 13th-mo/fx tie-out': 'hr-offer-intl-13th-month-check', 'part-time offer scheduled hours/wk to aca 30h & benefit-tier eligibility': 'hr-offer-parttime-benefit-gate', 'new-hire start dates + form i-9 timestamps to sec 1 & sec 2 3-day audit': 'hr-i9-sec1-sec2-deadline-audit', 'active i-9 temporary work-auth csv to 90/60/30-day supplement b alert': 'hr-i9-supp-b-reverify-alert', 'employee hire & termination dates csv to statutory i-9 purge-date ledger': 'hr-i9-retention-purge-calc', 'teen/seasonal hire roster + state work-permit log to underage gate csv': 'hr-work-permit-minor-docs', 'ca employee hours/tenure csv to sb 616 40h/5-day sick leave compliance': 'hr-sick-ca-sb616-accrual-cap', 'ny headcount + hourly worked csv to 40h/56h paid sick leave ledger': 'hr-sick-ny-employer-size-tier'}
_HEAD_RX = re.compile(r"^(?:(?:Subject|Ticket|Work Request):\s*|Memo\s*-\s*)(.+?)\s*$", re.IGNORECASE)
_BUL_RX = re.compile(r"^-\s*([a-z][a-z0-9_]*):\s*(.*?)\s*$")
_INT_RX = re.compile(r"^-?[0-9]+$")


def _ok_i(v: Any) -> bool:
    return type(v) is int

def _ctrl_hit(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _ctrl_hit(v)

def _err(tid: str) -> dict[str, Any]:
    out = {"status": "invalid", "error": "bad_input", "task_id": tid}
    return out

def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    out = {"missing": sorted(missing), "status": "needs_more_data", "task_id": tid}
    return out

def _to_int(s: str) -> int | None:
    neg = s.startswith("-")
    dg = s[1:] if neg else s
    if len(dg) == 0:
        return None
    for ch in dg:
        if ch < "0" or ch > "9":
            return None
    val = int(dg)
    return -val if neg else val

def _items(raw: str) -> list[str] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    return parts

def _tbl(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _cycle_found(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    st: dict[str, int] = {}
    for start in nodes:
        if st.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        st[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = st.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    st[v] = 1
                    stack.append((v, 0))
            else:
                st[u] = 2
                stack.pop()
    return False


def _v_calib(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["panel_status"]
    if not _ok_s(raw): return _err("hr-loop-calibrated-gate-check")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-loop-calibrated-gate-check")
    uncal = sum(1 for _, st in rs if st.lower() != "cal")
    return {"task_id": "hr-loop-calibrated-gate-check", "status": "valid", "uncalibrated": uncal, "gate_ok": uncal == 0}

def _v_nda(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["nda_status"]
    if not _ok_s(raw): return _err("hr-loop-nda-precheck-gate")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-loop-nda-precheck-gate")
    unsig = sum(1 for _, st in rs if st.lower() != "signed")
    return {"task_id": "hr-loop-nda-precheck-gate", "status": "valid", "unsigned": unsig, "hold": unsig > 0}

def _v_funnel(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["outcomes"]
    if not _ok_s(raw): return _err("hr-loop-funnel-conversion-calc")
    rs = _items(raw)
    if rs is None: return _err("hr-loop-funnel-conversion-calc")
    passed = sum(1 for x in rs if x.lower() == "pass")
    return {"task_id": "hr-loop-funnel-conversion-calc", "status": "valid", "pass_pct": (passed * 100) // len(rs)}

def _v_hc(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["packet_docs"]
    if not _ok_s(raw): return _err("hr-loop-hc-packet-completeness")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-loop-hc-packet-completeness")
    miss = sum(1 for _, st in rs if st.lower() != "ok")
    return {"task_id": "hr-loop-hc-packet-completeness", "status": "valid", "missing": miss, "ready": miss == 0}

def _v_coi(f: dict[str, Any]) -> dict[str, Any]:
    cand_emp, panel_emps = f["cand_emp"], f["panel_emps"]
    if not bool(_ok_s(cand_emp) and _ok_s(panel_emps)): return _err("hr-loop-former-coworker-coi")
    ps = _items(panel_emps)
    if ps is None: return _err("hr-loop-former-coworker-coi")
    hit = cand_emp.lower() in [p.lower() for p in ps]
    return {"task_id": "hr-loop-former-coworker-coi", "status": "valid", "coi_alert": hit}

def _v_booth(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["slot_map"]
    if not _ok_s(raw): return _err("hr-loop-career-fair-booth-sched")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-loop-career-fair-booth-sched")
    gaps = sum(1 for _, st in rs if st.lower() == "open")
    return {"task_id": "hr-loop-career-fair-booth-sched", "status": "valid", "gaps": gaps, "full_cover": gaps == 0}

def _v_veto(f: dict[str, Any]) -> dict[str, Any]:
    br_ok, hired = f["bar_raiser_ok"], f["hired"]
    if not bool(type(br_ok) is bool and type(hired) is bool): return _err("hr-loop-bar-raiser-veto-log")
    return {"task_id": "hr-loop-bar-raiser-veto-log", "status": "valid", "policy_exception": hired and not br_ok}

def _v_blind(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["cues"]
    if not _ok_s(raw): return _err("hr-loop-blind-work-history-prep")
    cs = _items(raw)
    if cs is None: return _err("hr-loop-blind-work-history-prep")
    bad_n = sum(1 for c in cs if c.lower() in ("school", "grad_yr", "age"))
    return {"task_id": "hr-loop-blind-work-history-prep", "status": "valid", "cue_cnt": bad_n, "clean": bad_n == 0}

def _v_iso(f: dict[str, Any]) -> dict[str, Any]:
    annual_fmv = f["annual_fmv_usd"]
    if not bool(_ok_i(annual_fmv) and annual_fmv >= 0): return _err("hr-offer-iso-100k-limit-check")
    excess = max(0, annual_fmv - 100000)
    return {"task_id": "hr-offer-iso-100k-limit-check", "status": "valid", "iso_usd": min(annual_fmv, 100000), "nso_excess_usd": excess}

def _v_flsa(f: dict[str, Any]) -> dict[str, Any]:
    salary, floor = f["salary_usd"], f["state_floor_usd"]
    if not bool(_ok_i(salary) and salary >= 0 and _ok_i(floor) and floor >= 0): return _err("hr-offer-flsa-salary-threshold")
    return {"task_id": "hr-offer-flsa-salary-threshold", "status": "valid", "exempt_ok": salary >= floor, "gap_usd": max(0, floor - salary)}

def _v_expiry(f: dict[str, Any]) -> dict[str, Any]:
    days_left = f["days_left"]
    if not _ok_i(days_left): return _err("hr-offer-expiry-countdown")
    return {"task_id": "hr-offer-expiry-countdown", "status": "valid", "expired": days_left < 0, "urgent": 0 <= days_left <= 3}

def _v_wtpa(f: dict[str, Any]) -> dict[str, Any]:
    hourly, ot_mult_x10 = f["hourly_usd"], f["ot_mult_x10"]
    if not bool(_ok_i(hourly) and hourly >= 0 and _ok_i(ot_mult_x10) and ot_mult_x10 >= 10): return _err("hr-offer-ny-wtpa-notice-gen")
    return {"task_id": "hr-offer-ny-wtpa-notice-gen", "status": "valid", "ot_rate_usd": (hourly * ot_mult_x10) // 10}

def _v_13mo(f: dict[str, Any]) -> dict[str, Any]:
    monthly_usd, mandatory = f["monthly_usd"], f["mandatory_13th"]
    if not bool(_ok_i(monthly_usd) and monthly_usd >= 0 and type(mandatory) is bool): return _err("hr-offer-intl-13th-month-check")
    return {"task_id": "hr-offer-intl-13th-month-check", "status": "valid", "annual_usd": monthly_usd * (13 if mandatory else 12)}

def _v_aca(f: dict[str, Any]) -> dict[str, Any]:
    hrs_wk = f["hrs_per_wk"]
    if not bool(_ok_i(hrs_wk) and 0 <= hrs_wk <= 168): return _err("hr-offer-parttime-benefit-gate")
    return {"task_id": "hr-offer-parttime-benefit-gate", "status": "valid", "aca_eligible": hrs_wk >= 30, "hrs_per_wk": hrs_wk}

def _v_i9sec(f: dict[str, Any]) -> dict[str, Any]:
    sec1_day, sec2_day = f["sec1_day"], f["sec2_day"]
    if not bool(_ok_i(sec1_day) and _ok_i(sec2_day)): return _err("hr-i9-sec1-sec2-deadline-audit")
    return {"task_id": "hr-i9-sec1-sec2-deadline-audit", "status": "valid", "sec1_ok": sec1_day <= 1, "sec2_ok": sec2_day <= 3}

def _v_suppb(f: dict[str, Any]) -> dict[str, Any]:
    days_to_exp = f["days_to_exp"]
    if not _ok_i(days_to_exp): return _err("hr-i9-supp-b-reverify-alert")
    tier = "expired" if days_to_exp < 0 else ("30d" if days_to_exp <= 30 else ("60d" if days_to_exp <= 60 else ("90d" if days_to_exp <= 90 else "ok")))
    return {"task_id": "hr-i9-supp-b-reverify-alert", "status": "valid", "alert_tier": tier}

def _v_i9purge(f: dict[str, Any]) -> dict[str, Any]:
    hire_yr, term_yr = f["hire_yr"], f["term_yr"]
    if not bool(_ok_i(hire_yr) and 1986 <= hire_yr <= 2100 and _ok_i(term_yr) and hire_yr <= term_yr <= 2100): return _err("hr-i9-retention-purge-calc")
    return {"task_id": "hr-i9-retention-purge-calc", "status": "valid", "purge_yr": max(hire_yr + 3, term_yr + 1)}

def _v_minor(f: dict[str, Any]) -> dict[str, Any]:
    age, has_permit = f["age"], f["has_permit"]
    if not bool(_ok_i(age) and 14 <= age <= 99 and type(has_permit) is bool): return _err("hr-work-permit-minor-docs")
    return {"task_id": "hr-work-permit-minor-docs", "status": "valid", "cleared": age >= 18 or has_permit, "is_minor": age < 18}

def _v_casick(f: dict[str, Any]) -> dict[str, Any]:
    accrued, used = f["accrued_hrs"], f["used_hrs"]
    if not bool(_ok_i(accrued) and accrued >= 0 and _ok_i(used) and used >= 0): return _err("hr-sick-ca-sb616-accrual-cap")
    return {"task_id": "hr-sick-ca-sb616-accrual-cap", "status": "valid", "compliant": accrued >= 40 or used <= accrued, "short_hrs": max(0, 40 - accrued)}

def _v_nysick(f: dict[str, Any]) -> dict[str, Any]:
    headcount = f["headcount"]
    if not bool(_ok_i(headcount) and headcount >= 1): return _err("hr-sick-ny-employer-size-tier")
    cap = 56 if headcount >= 100 else 40
    return {"task_id": "hr-sick-ny-employer-size-tier", "status": "valid", "annual_cap_hrs": cap}


DISPATCH = {
    "hr-loop-calibrated-gate-check": (("panel_status",), _v_calib),
    "hr-loop-nda-precheck-gate": (("nda_status",), _v_nda),
    "hr-loop-funnel-conversion-calc": (("outcomes",), _v_funnel),
    "hr-loop-hc-packet-completeness": (("packet_docs",), _v_hc),
    "hr-loop-former-coworker-coi": (("cand_emp", "panel_emps"), _v_coi),
    "hr-loop-career-fair-booth-sched": (("slot_map",), _v_booth),
    "hr-loop-bar-raiser-veto-log": (("bar_raiser_ok", "hired"), _v_veto),
    "hr-loop-blind-work-history-prep": (("cues",), _v_blind),
    "hr-offer-iso-100k-limit-check": (("annual_fmv_usd",), _v_iso),
    "hr-offer-flsa-salary-threshold": (("salary_usd", "state_floor_usd"), _v_flsa),
    "hr-offer-expiry-countdown": (("days_left",), _v_expiry),
    "hr-offer-ny-wtpa-notice-gen": (("hourly_usd", "ot_mult_x10"), _v_wtpa),
    "hr-offer-intl-13th-month-check": (("mandatory_13th", "monthly_usd"), _v_13mo),
    "hr-offer-parttime-benefit-gate": (("hrs_per_wk",), _v_aca),
    "hr-i9-sec1-sec2-deadline-audit": (("sec1_day", "sec2_day"), _v_i9sec),
    "hr-i9-supp-b-reverify-alert": (("days_to_exp",), _v_suppb),
    "hr-i9-retention-purge-calc": (("hire_yr", "term_yr"), _v_i9purge),
    "hr-work-permit-minor-docs": (("age", "has_permit"), _v_minor),
    "hr-sick-ca-sb616-accrual-cap": (("accrued_hrs", "used_hrs"), _v_casick),
    "hr-sick-ny-employer-size-tier": (("headcount",), _v_nysick),
}

def _eval_wf(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in DISPATCH:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = DISPATCH[wf]
    for k in tuple(fields.keys()):
        if k not in req:
            return _err(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return fn(fields)

def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b

def _extract_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf = None
    header_seen = False
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        s = line.strip()
        if not header_seen:
            m = _HEAD_RX.match(s)
            if m:
                header_seen = True
                wf = TITLE_INDEX.get(m.group(1).strip().lower())
            continue
        mb = _BUL_RX.match(s)
        if mb:
            k, rv = mb.group(1), mb.group(2)
            if rv in ("true", "false"):
                fields[k] = (rv == "true")
            elif _INT_RX.match(rv):
                fields[k] = int(rv)
            elif len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                fields[k] = rv[1:-1]
            else:
                fields[k] = rv
    return wf, fields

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
    pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if wf != wf_exp:
            return ["FIX: workflow disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        if not bullets and fields:
            return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key(s). Emit ONLY: [{pkeys}] with exact JSON types."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        want = _eval_wf(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]

def check_grade(case_or_input: Any, output_text: str) -> list[str]:
    rt_errs = check_runtime(case_or_input, output_text)
    if rt_errs:
        return rt_errs
    try:
        obj = json.loads(output_text.strip())
    except Exception:
        return ["FIX: output is not valid JSON."]
    exp = case_or_input.get("expected") if isinstance(case_or_input, dict) else None
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if type(obj) is dict and set(obj.keys()) == {"workflow", "fields"} and type(obj.get("workflow")) is str and type(obj.get("fields")) is dict:
        return [] if _eq_strict(_eval_wf(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("runtime", "grade"):
        print("FIX: specify runtime or grade", file=sys.stderr)
        return 1
    mode = args[0]
    cp = Path(args[args.index("--case") + 1])
    op = Path(args[args.index("--output") + 1])
    case = json.loads(cp.read_text(encoding="utf-8"))
    out = op.read_text(encoding="utf-8")
    errs = check_runtime(case, out) if mode == "runtime" else check_grade(case, out)
    for e in errs:
        print(e)
    return 0 if not errs else 1

if __name__ == "__main__":
    raise SystemExit(main())
