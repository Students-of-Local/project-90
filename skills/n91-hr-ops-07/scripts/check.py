#!/usr/bin/env python3
"""Independent clean-room verifier for n91-hr-ops-07 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Full-time union roster weekly hours CSV to 40-hour CBA guarantee makeup": "hr-wfm-union-40h-guarantee-check",
    "Alternative 4x10 / 9x80 workweek schedules to CA Labor Code \u00a7511 QA": "hr-wfm-compressed-4x10-election",
    "9/80 compressed schedule punches to noon-Friday FLSA workweek split QA": "hr-wfm-9-80-flsa-workweek-split",
    "Staffing agency temp hours CSV + contract conversion tiers to fee calc": "hr-wfm-temp-to-perm-hours-track",
    "Holiday shift preferences + prior-year worked history to fair schedule": "hr-wfm-holiday-sign-up-lottery",
    "CA 5-6h & 10-12h shift meal waivers CSV to signed-validity & revoke QA": "hr-wfm-labor-law-meal-waiver-qa",
    "Terminated H-1B/L-1/TN/O-1/E-3 employees CSV to 60-day grace & I-94 end": "hr-immig-60day-grace-period-calc",
    "EMEA separation roster + hire dates to UK/DE/FR statutory notice days": "hr-global-uk-de-fr-notice-calc",
    "UK variable-hour/overtime payroll 52-wk history to holiday-pay average": "hr-global-uk-holiday-pay-52wk",
    "Australia/UK/Canada Working Holiday visa hires CSV to 6-month host cap": "hr-global-working-holiday-cap",
    "UK employee share-code / eVisa status CSV to Home Office RTW recheck": "hr-global-uk-right-to-work-ecs",
    "Municipal emergency-response overtime + fringe CSV to FEMA Category B": "hr-soc-disaster-fema-force-labor",
    "University semester course assignments CSV to adjunct CBA tier & cap": "hr-soc-higher-ed-adjunct-union",
    "Staffing-agency VMS invoice CSV vs approved manager timecards to tie-out": "hr-biz-vms-staffing-invoice-tie",
    "Employee moving receipts CSV to post-TCJA taxable vs non-taxable W-2": "hr-biz-relocation-accountable",
    "Employee referral ledger + HRIS hire/term CSV to 90-day payout batch": "hr-biz-referral-bonus-90d-cliff",
    "Terminated HRIS list vs Okta/SaaS seat billing CSV to orphan license": "hr-biz-saas-license-offboard-recl",
    "Active employees + contractors CSV to SOC 2 CC1.4/CC6.2 evidence tie": "hr-biz-soc2-personnel-evidence",
    "Employee Resource Group budgets + event expense CSV to cap & ROI table": "hr-biz-erg-budget-spend-rollup",
    "Tuition reimbursement claims + transcripts to grade >=B & $5,250 QA": "hr-biz-tuition-127-grade-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "hr-wfm-union-40h-guarantee-check": ('worked_hrs',),
    "hr-wfm-compressed-4x10-election": ('yes_votes', 'total_votes'),
    "hr-wfm-9-80-flsa-workweek-split": ('wk1_hrs', 'wk2_hrs'),
    "hr-wfm-temp-to-perm-hours-track": ('hours_worked', 'tier_hours'),
    "hr-wfm-holiday-sign-up-lottery": ('staff_ids', 'prior_worked'),
    "hr-wfm-labor-law-meal-waiver-qa": ('shift_hrs', 'signed'),
    "hr-immig-60day-grace-period-calc": ('i94_days_left',),
    "hr-global-uk-de-fr-notice-calc": ('country', 'years'),
    "hr-global-uk-holiday-pay-52wk": ('wk_pays_c',),
    "hr-global-working-holiday-cap": ('months_worked',),
    "hr-global-uk-right-to-work-ecs": ('days_to_expiry',),
    "hr-soc-disaster-fema-force-labor": ('ot_c', 'fringe_c'),
    "hr-soc-higher-ed-adjunct-union": ('credits', 'cap_credits'),
    "hr-biz-vms-staffing-invoice-tie": ('inv_hrs', 'approved_hrs'),
    "hr-biz-relocation-accountable": ('receipt_c', 'is_military'),
    "hr-biz-referral-bonus-90d-cliff": ('days_active', 'still_active'),
    "hr-biz-saas-license-offboard-recl": ('termed', 'active_seats'),
    "hr-biz-soc2-personnel-evidence": ('staff_ids', 'bg_checked'),
    "hr-biz-erg-budget-spend-rollup": ('budget_c', 'spends'),
    "hr-biz-tuition-127-grade-audit": ('claim_c', 'grade'),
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



def v_40h(s: str, d: dict[str, Any]) -> dict[str, Any]:
    wh = _num_pipe(d["worked_hrs"])
    if wh is None: return _fail_rec(s)
    mk = sum((40 - h if h < 40 else 0) for h in wh)
    return {"task_id": s, "status": "valid", "makeup_hrs": mk, "below_40": len([h for h in wh if h < 40])}

def v_4x10(s: str, d: dict[str, Any]) -> dict[str, Any]:
    yv, tv = d["yes_votes"], d["total_votes"]
    if type(yv) is not int or type(tv) is not int or tv <= 0 or yv < 0 or yv > tv: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "approved": (yv * 3 >= tv * 2)}

def v_980(s: str, d: dict[str, Any]) -> dict[str, Any]:
    w1, w2 = d["wk1_hrs"], d["wk2_hrs"]
    if type(w1) is not int or type(w2) is not int or w1 < 0 or w2 < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "ot_hrs": (w1 - 40 if w1 > 40 else 0) + (w2 - 40 if w2 > 40 else 0)}

def v_t2p(s: str, d: dict[str, Any]) -> dict[str, Any]:
    hw, th = d["hours_worked"], d["tier_hours"]
    if type(hw) is not int or type(th) is not int or hw < 0 or th <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "fee_free": hw >= th, "hrs_short": (th - hw if th > hw else 0)}

def v_lot(s: str, d: dict[str, Any]) -> dict[str, Any]:
    st, pr = _tok_pipe(d["staff_ids"]), _tok_pipe(d["prior_worked"])
    if st is None or pr is None: return _fail_rec(s)
    pl = sorted(set(st).difference(pr))
    return {"task_id": s, "status": "valid", "priority_pool": pl, "count": len(pl)}

def v_meal(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sh, sg = d["shift_hrs"], d["signed"]
    if type(sh) is not int or sh <= 0 or type(sg) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "waiver_valid": (sg and sh <= 6)}

def v_h1b(s: str, d: dict[str, Any]) -> dict[str, Any]:
    dl = d["i94_days_left"]
    if type(dl) is not int or dl < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "grace_days": (60 if dl > 60 else dl)}

def v_emea(s: str, d: dict[str, Any]) -> dict[str, Any]:
    co, yr = d["country"], d["years"]
    if co not in ("UK", "DE", "FR") or type(yr) is not int or yr < 0: return _fail_rec(s)
    if co == "UK": nd = 7 if yr < 1 else (84 if yr > 12 else yr * 7)
    elif co == "DE": nd = 28 if yr < 2 else (60 if yr < 5 else 90)
    else: nd = 30 if yr < 2 else 60
    return {"task_id": s, "status": "valid", "notice_days": nd}

def v_ukhol(s: str, d: dict[str, Any]) -> dict[str, Any]:
    wp = _num_pipe(d["wk_pays_c"])
    if wp is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "avg_wk_c": sum(wp) // len(wp)}

def v_whv(s: str, d: dict[str, Any]) -> dict[str, Any]:
    mw = d["months_worked"]
    if type(mw) is not int or mw < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "over_cap": mw > 6, "months_left": (6 - mw if mw < 6 else 0)}

def v_rtw(s: str, d: dict[str, Any]) -> dict[str, Any]:
    de = d["days_to_expiry"]
    if type(de) is not int: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "recheck_due": (de <= 60)}

def v_fema(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ot, fr = d["ot_c"], d["fringe_c"]
    if type(ot) is not int or type(fr) is not int or ot < 0 or fr < 0: return _fail_rec(s)
    tot = ot + fr
    return {"task_id": s, "status": "valid", "total_c": tot, "fed_share_c": (tot * 3) // 4}

def v_adj(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cr, cp = d["credits"], d["cap_credits"]
    if type(cr) is not int or type(cp) is not int or cr < 0 or cp <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "within_cap": cr <= cp, "excess": (cr - cp if cr > cp else 0)}

def v_vms(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ih, ah = d["inv_hrs"], d["approved_hrs"]
    if type(ih) is not int or type(ah) is not int or ih < 0 or ah < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "diff_hrs": ih - ah, "ties": ih == ah}

def v_reloc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    rc, ml = d["receipt_c"], d["is_military"]
    if type(rc) is not int or rc < 0 or type(ml) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "taxable_c": (0 if ml else rc)}

def v_ref(s: str, d: dict[str, Any]) -> dict[str, Any]:
    da, sa = d["days_active"], d["still_active"]
    if type(da) is not int or da < 0 or type(sa) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "payout_ready": (sa and da >= 90)}

def v_saas(s: str, d: dict[str, Any]) -> dict[str, Any]:
    tm, ac = _tok_pipe(d["termed"]), _tok_pipe(d["active_seats"])
    if tm is None or ac is None: return _fail_rec(s)
    op = sorted(set(tm).intersection(ac))
    return {"task_id": s, "status": "valid", "orphans": op, "count": len(op)}

def v_soc2(s: str, d: dict[str, Any]) -> dict[str, Any]:
    st, bg = _tok_pipe(d["staff_ids"]), _tok_pipe(d["bg_checked"])
    if st is None or bg is None: return _fail_rec(s)
    ms = sorted(set(st).difference(bg))
    return {"task_id": s, "status": "valid", "missing_bg": ms, "compliant": len(ms) == 0}

def v_erg(s: str, d: dict[str, Any]) -> dict[str, Any]:
    bd, sp = d["budget_c"], _num_pipe(d["spends"])
    if type(bd) is not int or bd < 0 or sp is None: return _fail_rec(s)
    tot = sum(sp)
    return {"task_id": s, "status": "valid", "spent_c": tot, "in_budget": tot <= bd}

def v_tuit(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cc, gr = d["claim_c"], d["grade"]
    if type(cc) is not int or cc < 0 or gr not in ("A", "B", "C", "D", "F"): return _fail_rec(s)
    ok = gr in ("A", "B")
    return {"task_id": s, "status": "valid", "reimb_c": ((525000 if cc > 525000 else cc) if ok else 0)}

CHECKERS = {
    "hr-wfm-union-40h-guarantee-check": v_40h,
    "hr-wfm-compressed-4x10-election": v_4x10,
    "hr-wfm-9-80-flsa-workweek-split": v_980,
    "hr-wfm-temp-to-perm-hours-track": v_t2p,
    "hr-wfm-holiday-sign-up-lottery": v_lot,
    "hr-wfm-labor-law-meal-waiver-qa": v_meal,
    "hr-immig-60day-grace-period-calc": v_h1b,
    "hr-global-uk-de-fr-notice-calc": v_emea,
    "hr-global-uk-holiday-pay-52wk": v_ukhol,
    "hr-global-working-holiday-cap": v_whv,
    "hr-global-uk-right-to-work-ecs": v_rtw,
    "hr-soc-disaster-fema-force-labor": v_fema,
    "hr-soc-higher-ed-adjunct-union": v_adj,
    "hr-biz-vms-staffing-invoice-tie": v_vms,
    "hr-biz-relocation-accountable": v_reloc,
    "hr-biz-referral-bonus-90d-cliff": v_ref,
    "hr-biz-saas-license-offboard-recl": v_saas,
    "hr-biz-soc2-personnel-evidence": v_soc2,
    "hr-biz-erg-budget-spend-rollup": v_erg,
    "hr-biz-tuition-127-grade-audit": v_tuit,
}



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
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if wf is None:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
        elif s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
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
            return ["FIX: task_id must match the memo Subject row."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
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
