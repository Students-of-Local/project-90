#!/usr/bin/env python3
"""Deterministic renderer for n91-hr-ops-07 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_40h(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wh = _pints(f["worked_hrs"])
    if wh is None: return _inv(wf)
    makeup = sum(max(0, 40 - h) for h in wh)
    return {"task_id": wf, "status": "valid", "makeup_hrs": makeup, "below_40": sum(1 for h in wh if h < 40)}

def _r_4x10(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    yv, tv = f["yes_votes"], f["total_votes"]
    if type(yv) is not int or type(tv) is not int or tv <= 0 or yv < 0 or yv > tv: return _inv(wf)
    return {"task_id": wf, "status": "valid", "approved": (yv * 3 >= tv * 2)}

def _r_980(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w1, w2 = f["wk1_hrs"], f["wk2_hrs"]
    if type(w1) is not int or type(w2) is not int or w1 < 0 or w2 < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ot_hrs": max(0, w1 - 40) + max(0, w2 - 40)}

def _r_t2p(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hw, th = f["hours_worked"], f["tier_hours"]
    if type(hw) is not int or type(th) is not int or hw < 0 or th <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fee_free": hw >= th, "hrs_short": max(0, th - hw)}

def _r_lot(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, pr = _plist(f["staff_ids"]), _plist(f["prior_worked"])
    if st is None or pr is None: return _inv(wf)
    pool = sorted(set(st) - set(pr))
    return {"task_id": wf, "status": "valid", "priority_pool": pool, "count": len(pool)}

def _r_meal(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sh, sg = f["shift_hrs"], f["signed"]
    if type(sh) is not int or sh <= 0 or type(sg) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "waiver_valid": (sg and sh <= 6)}

def _r_h1b(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dl = f["i94_days_left"]
    if type(dl) is not int or dl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "grace_days": min(60, dl)}

def _r_emea(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    co, yr = f["country"], f["years"]
    if co not in ("UK", "DE", "FR") or type(yr) is not int or yr < 0: return _inv(wf)
    if co == "UK": days = min(84, max(7, yr * 7))
    elif co == "DE": days = 28 if yr < 2 else (60 if yr < 5 else 90)
    else: days = 30 if yr < 2 else 60
    return {"task_id": wf, "status": "valid", "notice_days": days}

def _r_ukhol(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wp = _pints(f["wk_pays_c"])
    if wp is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "avg_wk_c": sum(wp) // len(wp)}

def _r_whv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mw = f["months_worked"]
    if type(mw) is not int or mw < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "over_cap": mw > 6, "months_left": max(0, 6 - mw)}

def _r_rtw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    de = f["days_to_expiry"]
    if type(de) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "recheck_due": de <= 60}

def _r_fema(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ot, fr = f["ot_c"], f["fringe_c"]
    if type(ot) is not int or type(fr) is not int or ot < 0 or fr < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_c": ot + fr, "fed_share_c": ((ot + fr) * 75) // 100}

def _r_adj(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cr, cp = f["credits"], f["cap_credits"]
    if type(cr) is not int or type(cp) is not int or cr < 0 or cp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "within_cap": cr <= cp, "excess": max(0, cr - cp)}

def _r_vms(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ih, ah = f["inv_hrs"], f["approved_hrs"]
    if type(ih) is not int or type(ah) is not int or ih < 0 or ah < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "diff_hrs": ih - ah, "ties": ih == ah}

def _r_reloc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, ml = f["receipt_c"], f["is_military"]
    if type(rc) is not int or rc < 0 or type(ml) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "taxable_c": 0 if ml else rc}

def _r_ref(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    da, sa = f["days_active"], f["still_active"]
    if type(da) is not int or da < 0 or type(sa) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "payout_ready": (sa and da >= 90)}

def _r_saas(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tm, ac = _plist(f["termed"]), _plist(f["active_seats"])
    if tm is None or ac is None: return _inv(wf)
    orp = sorted(set(tm) & set(ac))
    return {"task_id": wf, "status": "valid", "orphans": orp, "count": len(orp)}

def _r_soc2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, bg = _plist(f["staff_ids"]), _plist(f["bg_checked"])
    if st is None or bg is None: return _inv(wf)
    miss = sorted(set(st) - set(bg))
    return {"task_id": wf, "status": "valid", "missing_bg": miss, "compliant": not miss}

def _r_erg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bd, sp = f["budget_c"], _pints(f["spends"])
    if type(bd) is not int or bd < 0 or sp is None: return _inv(wf)
    tot = sum(sp)
    return {"task_id": wf, "status": "valid", "spent_c": tot, "in_budget": tot <= bd}

def _r_tuit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cc, gr = f["claim_c"], f["grade"]
    if type(cc) is not int or cc < 0 or gr not in ("A", "B", "C", "D", "F"): return _inv(wf)
    allow = min(cc, 525000) if gr in ("A", "B") else 0
    return {"task_id": wf, "status": "valid", "reimb_c": allow}

HANDLERS = {
    "hr-wfm-union-40h-guarantee-check": _r_40h,
    "hr-wfm-compressed-4x10-election": _r_4x10,
    "hr-wfm-9-80-flsa-workweek-split": _r_980,
    "hr-wfm-temp-to-perm-hours-track": _r_t2p,
    "hr-wfm-holiday-sign-up-lottery": _r_lot,
    "hr-wfm-labor-law-meal-waiver-qa": _r_meal,
    "hr-immig-60day-grace-period-calc": _r_h1b,
    "hr-global-uk-de-fr-notice-calc": _r_emea,
    "hr-global-uk-holiday-pay-52wk": _r_ukhol,
    "hr-global-working-holiday-cap": _r_whv,
    "hr-global-uk-right-to-work-ecs": _r_rtw,
    "hr-soc-disaster-fema-force-labor": _r_fema,
    "hr-soc-higher-ed-adjunct-union": _r_adj,
    "hr-biz-vms-staffing-invoice-tie": _r_vms,
    "hr-biz-relocation-accountable": _r_reloc,
    "hr-biz-referral-bonus-90d-cliff": _r_ref,
    "hr-biz-saas-license-offboard-recl": _r_saas,
    "hr-biz-soc2-personnel-evidence": _r_soc2,
    "hr-biz-erg-budget-spend-rollup": _r_erg,
    "hr-biz-tuition-127-grade-audit": _r_tuit,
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
