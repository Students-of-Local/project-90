#!/usr/bin/env python3
"""Independent clean-room verifier for n91-hr-ops-03 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Colorado hours worked + leave usage to HFWA 48h & PHE supplemental bank": "hr-sick-co-hfwa-phe-ledger",
    "Illinois & Chicago timecards to PLAWA 40h & Chicago 40h+40h dual banks": "hr-sick-il-plawa-chicago-dual",
    "Minnesota worker hours (>=80h/yr) to MN ESST 1h/30h & 48h/80h bank": "hr-sick-mn-esst-accrual-cap",
    "Multi-state sick-leave rosters to 90/120-day usage eligibility & rate": "hr-sick-nj-ma-az-or-wait-gate",
    "Unlimited-PTO time-off logs CSV to <10d low-usage & burnout alert list": "hr-pto-unlimited-burnout-audit",
    "Mid-year hire & term dates + sick policy to frontload vs accrual audit": "hr-sick-frontload-vs-accrual",
    "CA/WA non-exempt sick-leave pay lines + shift/bonus CSV to rate check": "hr-sick-regular-rate-payout",
    "Mid-year QLE marriage/birth election change to remaining-paycheck spread": "hr-hsa-dcfsa-midyear-qle-prorate",
    "Termination agreements + employee DOBs to OWBPA 21/45/7-day window QA": "hr-sep-owbpa-21-45-revocation",
    "RIF employee census + retained peers CSV to OWBPA age/title exhibit": "hr-sep-owbpa-decisional-unit",
    "Involuntary vs voluntary terminations CSV + states to final-pay SLA": "hr-sep-final-pay-state-timer",
    "Eligible bonus staff + unpaid LOA & separation dates to prorated payout": "hr-sep-prorated-bonus-loa-adj",
    "Departing hire sign-on/relocation agreements to pro-rata clawback calc": "hr-sep-signon-reloc-repay-net",
    "Lump-sum severance/bonus payout + YTD supplemental wages to 22%/37% tax": "hr-sep-supp-wage-22-37-split",
    "RIF tenure ledger + severance formula (2wk/yr, min 4wk, max 26wk) to pay": "hr-sep-formula-tier-floor-cap",
    "CIC / involuntary termination + equity grant terms to accelerated shares": "hr-sep-equity-accel-double-trig",
    "Paycheck on-demand EWA draws CSV vs final payroll check to net tie-out": "hr-sep-earned-wage-access-settle",
    "Deceased-employee unpaid final wages to IRS Box 3/5 vs 1099-MISC split": "hr-sep-deceased-employee-wages",
    "Annual L&D/WFH stipend advances + mid-year separation to policy rule": "hr-sep-prorated-stipend-claw",
    "Boomerang rehire dates + prior tenure to ERISA/PTO service-bridging date": "hr-sep-rehire-bridging-service",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "hr-sick-co-hfwa-phe-ledger": ('hrs_worked', 'used_hrs'),
    "hr-sick-il-plawa-chicago-dual": ('hrs_worked', 'is_chicago'),
    "hr-sick-mn-esst-accrual-cap": ('hrs_worked',),
    "hr-sick-nj-ma-az-or-wait-gate": ('state', 'days_employed'),
    "hr-pto-unlimited-burnout-audit": ('days_taken',),
    "hr-sick-frontload-vs-accrual": ('frontload_hrs', 'accrued_hrs'),
    "hr-sick-regular-rate-payout": ('base_c', 'bonus_c', 'hrs'),
    "hr-hsa-dcfsa-midyear-qle-prorate": ('delta_c', 'paychecks_left'),
    "hr-sep-owbpa-21-45-revocation": ('age', 'is_group'),
    "hr-sep-owbpa-decisional-unit": ('ages',),
    "hr-sep-final-pay-state-timer": ('state', 'involuntary'),
    "hr-sep-prorated-bonus-loa-adj": ('annual_c', 'active_days'),
    "hr-sep-signon-reloc-repay-net": ('grant_c', 'months_left'),
    "hr-sep-supp-wage-22-37-split": ('payout_c', 'ytd_supp_c'),
    "hr-sep-formula-tier-floor-cap": ('years',),
    "hr-sep-equity-accel-double-trig": ('unvested', 'accel_pct'),
    "hr-sep-earned-wage-access-settle": ('gross_c', 'ewa_draws'),
    "hr-sep-deceased-employee-wages": ('amount_c', 'same_year'),
    "hr-sep-prorated-stipend-claw": ('stipend_c', 'months_worked'),
    "hr-sep-rehire-bridging-service": ('gap_days', 'prior_months'),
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



def v_co(s: str, d: dict[str, Any]) -> dict[str, Any]:
    hw, us = d["hrs_worked"], d["used_hrs"]
    if type(hw) is not int or type(us) is not int or hw < 0 or us < 0: return _fail_rec(s)
    ac = hw // 30
    if ac > 48: ac = 48
    return {"task_id": s, "status": "valid", "accrued_hrs": ac, "remaining_hrs": (ac - us if ac > us else 0)}

def v_il(s: str, d: dict[str, Any]) -> dict[str, Any]:
    hw, ch = d["hrs_worked"], d["is_chicago"]
    if type(hw) is not int or hw < 0 or type(ch) is not bool: return _fail_rec(s)
    cp = 80 if ch else 40
    ac = hw // 40
    return {"task_id": s, "status": "valid", "cap_hrs": cp, "accrued_hrs": (cp if ac > cp else ac)}

def v_mn(s: str, d: dict[str, Any]) -> dict[str, Any]:
    hw = d["hrs_worked"]
    if type(hw) is not int or hw < 0: return _fail_rec(s)
    ac = hw // 30
    return {"task_id": s, "status": "valid", "eligible": hw >= 80, "accrued_hrs": (48 if ac > 48 else ac)}

def v_wait(s: str, d: dict[str, Any]) -> dict[str, Any]:
    st, dy = d["state"], d["days_employed"]
    if st not in ("NJ", "MA", "AZ", "OR") or type(dy) is not int or dy < 0: return _fail_rec(s)
    wt = 120 if st == "NJ" else 90
    return {"task_id": s, "status": "valid", "eligible": (dy >= wt), "wait_days": wt}

def v_pto(s: str, d: dict[str, Any]) -> dict[str, Any]:
    dt = _num_pipe(d["days_taken"])
    if dt is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "low_usage_count": len([x for x in dt if x < 10])}

def v_fl(s: str, d: dict[str, Any]) -> dict[str, Any]:
    fl, ac = d["frontload_hrs"], d["accrued_hrs"]
    if type(fl) is not int or type(ac) is not int or fl < 0 or ac < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "grant_hrs": (fl if fl >= ac else ac)}

def v_reg(s: str, d: dict[str, Any]) -> dict[str, Any]:
    b, bo, h = d["base_c"], d["bonus_c"], d["hrs"]
    if type(b) is not int or type(bo) is not int or type(h) is not int or b < 0 or bo < 0 or h <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "reg_rate_c": (b + bo) // h}

def v_qle(s: str, d: dict[str, Any]) -> dict[str, Any]:
    dl, pl = d["delta_c"], d["paychecks_left"]
    if type(dl) is not int or type(pl) is not int or pl <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "per_check_c": dl // pl}

def v_owbpa(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ag, gp = d["age"], d["is_group"]
    if type(ag) is not int or ag < 14 or ag > 100 or type(gp) is not bool: return _fail_rec(s)
    if ag < 40: return {"task_id": s, "status": "valid", "applies": False, "days": 0}
    return {"task_id": s, "status": "valid", "applies": True, "days": (45 if gp else 21)}

def v_unit(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ags = _num_pipe(d["ages"])
    if ags is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "total": len(ags), "over_40": len([a for a in ags if a >= 40])}

def v_fpay(s: str, d: dict[str, Any]) -> dict[str, Any]:
    st, iv = d["state"], d["involuntary"]
    if st not in ("CA", "TX", "NY") or type(iv) is not bool: return _fail_rec(s)
    tbl = {("CA", True): 0, ("CA", False): 3, ("TX", True): 6, ("TX", False): 14, ("NY", True): 14, ("NY", False): 14}
    return {"task_id": s, "status": "valid", "sla_days": tbl[(st, iv)]}

def v_bonus(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ac, ad = d["annual_c"], d["active_days"]
    if type(ac) is not int or type(ad) is not int or ac < 0 or ad < 0 or ad > 366: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "prorated_c": (ac * ad) // 365}

def v_claw(s: str, d: dict[str, Any]) -> dict[str, Any]:
    gc, ml = d["grant_c"], d["months_left"]
    if type(gc) is not int or type(ml) is not int or gc < 0 or ml < 0 or ml > 24: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "repay_c": ((gc * ml) // 12 if ml <= 12 else gc)}

def v_supp(s: str, d: dict[str, Any]) -> dict[str, Any]:
    pc, yt = d["payout_c"], d["ytd_supp_c"]
    if type(pc) is not int or type(yt) is not int or pc < 0 or yt < 0: return _fail_rec(s)
    hi = yt + pc - 100000000
    if hi < 0: hi = 0
    if hi > pc: hi = pc
    lo = pc - hi
    return {"task_id": s, "status": "valid", "tax_c": (lo * 22 + hi * 37) // 100}

def v_sev(s: str, d: dict[str, Any]) -> dict[str, Any]:
    yr = d["years"]
    if type(yr) is not int or yr < 0: return _fail_rec(s)
    w = yr * 2
    if w < 4: w = 4
    if w > 26: w = 26
    return {"task_id": s, "status": "valid", "weeks": w}

def v_eq(s: str, d: dict[str, Any]) -> dict[str, Any]:
    uv, ap = d["unvested"], d["accel_pct"]
    if type(uv) is not int or type(ap) is not int or uv < 0 or ap < 0 or ap > 100: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "accelerated": (uv * ap) // 100}

def v_ewa(s: str, d: dict[str, Any]) -> dict[str, Any]:
    gc, dr = d["gross_c"], _num_pipe(d["ewa_draws"])
    if type(gc) is not int or gc < 0 or dr is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "net_c": gc - sum(dr)}

def v_dec(s: str, d: dict[str, Any]) -> dict[str, Any]:
    am, sy = d["amount_c"], d["same_year"]
    if type(am) is not int or am < 0 or type(sy) is not bool: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "fica_box35_c": (am if sy else 0), "misc_1099_c": am}

def v_stip(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sc, mw = d["stipend_c"], d["months_worked"]
    if type(sc) is not int or type(mw) is not int or sc < 0 or mw < 0 or mw > 12: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "earned_c": (sc * mw) // 12}

def v_bridge(s: str, d: dict[str, Any]) -> dict[str, Any]:
    gd, pm = d["gap_days"], d["prior_months"]
    if type(gd) is not int or type(pm) is not int or gd < 0 or pm < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "bridged": (gd <= 365), "credit_months": (pm if gd <= 365 else 0)}

CHECKERS = {
    "hr-sick-co-hfwa-phe-ledger": v_co,
    "hr-sick-il-plawa-chicago-dual": v_il,
    "hr-sick-mn-esst-accrual-cap": v_mn,
    "hr-sick-nj-ma-az-or-wait-gate": v_wait,
    "hr-pto-unlimited-burnout-audit": v_pto,
    "hr-sick-frontload-vs-accrual": v_fl,
    "hr-sick-regular-rate-payout": v_reg,
    "hr-hsa-dcfsa-midyear-qle-prorate": v_qle,
    "hr-sep-owbpa-21-45-revocation": v_owbpa,
    "hr-sep-owbpa-decisional-unit": v_unit,
    "hr-sep-final-pay-state-timer": v_fpay,
    "hr-sep-prorated-bonus-loa-adj": v_bonus,
    "hr-sep-signon-reloc-repay-net": v_claw,
    "hr-sep-supp-wage-22-37-split": v_supp,
    "hr-sep-formula-tier-floor-cap": v_sev,
    "hr-sep-equity-accel-double-trig": v_eq,
    "hr-sep-earned-wage-access-settle": v_ewa,
    "hr-sep-deceased-employee-wages": v_dec,
    "hr-sep-prorated-stipend-claw": v_stip,
    "hr-sep-rehire-bridging-service": v_bridge,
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
