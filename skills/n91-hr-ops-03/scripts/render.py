#!/usr/bin/env python3
"""Deterministic renderer for n91-hr-ops-03 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_co(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hw, us = f["hrs_worked"], f["used_hrs"]
    if type(hw) is not int or type(us) is not int or hw < 0 or us < 0: return _inv(wf)
    acc = min(48, hw // 30)
    return {"task_id": wf, "status": "valid", "accrued_hrs": acc, "remaining_hrs": max(0, acc - us)}

def _r_il(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hw, ch = f["hrs_worked"], f["is_chicago"]
    if type(hw) is not int or hw < 0 or type(ch) is not bool: return _inv(wf)
    cap = 80 if ch else 40
    return {"task_id": wf, "status": "valid", "cap_hrs": cap, "accrued_hrs": min(cap, hw // 40)}

def _r_mn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hw = f["hrs_worked"]
    if type(hw) is not int or hw < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "eligible": hw >= 80, "accrued_hrs": min(48, hw // 30)}

def _r_wait(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, dy = f["state"], f["days_employed"]
    if st not in ("NJ", "MA", "AZ", "OR") or type(dy) is not int or dy < 0: return _inv(wf)
    wait = 120 if st == "NJ" else 90
    return {"task_id": wf, "status": "valid", "eligible": dy >= wait, "wait_days": wait}

def _r_pto(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dt = _pints(f["days_taken"])
    if dt is None: return _inv(wf)
    low = sum(1 for d in dt if d < 10)
    return {"task_id": wf, "status": "valid", "low_usage_count": low}

def _r_fl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fl, ac = f["frontload_hrs"], f["accrued_hrs"]
    if type(fl) is not int or type(ac) is not int or fl < 0 or ac < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "grant_hrs": max(fl, ac)}

def _r_reg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    b, bo, h = f["base_c"], f["bonus_c"], f["hrs"]
    if type(b) is not int or type(bo) is not int or type(h) is not int or b < 0 or bo < 0 or h <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "reg_rate_c": (b + bo) // h}

def _r_qle(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dl, pl = f["delta_c"], f["paychecks_left"]
    if type(dl) is not int or type(pl) is not int or pl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "per_check_c": dl // pl}

def _r_owbpa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag, gp = f["age"], f["is_group"]
    if type(ag) is not int or ag < 14 or ag > 100 or type(gp) is not bool: return _inv(wf)
    if ag < 40: return {"task_id": wf, "status": "valid", "applies": False, "days": 0}
    return {"task_id": wf, "status": "valid", "applies": True, "days": 45 if gp else 21}

def _r_unit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ags = _pints(f["ages"])
    if ags is None: return _inv(wf)
    over = sum(1 for a in ags if a >= 40)
    return {"task_id": wf, "status": "valid", "total": len(ags), "over_40": over}

def _r_fpay(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, inv_t = f["state"], f["involuntary"]
    if st not in ("CA", "TX", "NY") or type(inv_t) is not bool: return _inv(wf)
    sla = 0 if (st == "CA" and inv_t) else (3 if st == "CA" else (6 if (st == "TX" and inv_t) else 14))
    return {"task_id": wf, "status": "valid", "sla_days": sla}

def _r_bonus(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, ad = f["annual_c"], f["active_days"]
    if type(ac) is not int or type(ad) is not int or ac < 0 or ad < 0 or ad > 366: return _inv(wf)
    return {"task_id": wf, "status": "valid", "prorated_c": (ac * ad) // 365}

def _r_claw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gc, ml = f["grant_c"], f["months_left"]
    if type(gc) is not int or type(ml) is not int or gc < 0 or ml < 0 or ml > 24: return _inv(wf)
    return {"task_id": wf, "status": "valid", "repay_c": (gc * ml) // 12 if ml <= 12 else gc}

def _r_supp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pc, yt = f["payout_c"], f["ytd_supp_c"]
    if type(pc) is not int or type(yt) is not int or pc < 0 or yt < 0: return _inv(wf)
    cap = 100000000
    at37 = max(0, min(pc, yt + pc - cap))
    at22 = pc - at37
    return {"task_id": wf, "status": "valid", "tax_c": (at22 * 22 + at37 * 37) // 100}

def _r_sev(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    yr = f["years"]
    if type(yr) is not int or yr < 0: return _inv(wf)
    wks = min(26, max(4, yr * 2))
    return {"task_id": wf, "status": "valid", "weeks": wks}

def _r_eq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    uv, ap = f["unvested"], f["accel_pct"]
    if type(uv) is not int or type(ap) is not int or uv < 0 or not (0 <= ap <= 100): return _inv(wf)
    return {"task_id": wf, "status": "valid", "accelerated": (uv * ap) // 100}

def _r_ewa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gc, dr = f["gross_c"], _pints(f["ewa_draws"])
    if type(gc) is not int or gc < 0 or dr is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "net_c": gc - sum(dr)}

def _r_dec(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    am, sy = f["amount_c"], f["same_year"]
    if type(am) is not int or am < 0 or type(sy) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fica_box35_c": am if sy else 0, "misc_1099_c": am}

def _r_stip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, mw = f["stipend_c"], f["months_worked"]
    if type(sc) is not int or type(mw) is not int or sc < 0 or not (0 <= mw <= 12): return _inv(wf)
    return {"task_id": wf, "status": "valid", "earned_c": (sc * mw) // 12}

def _r_bridge(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gd, pm = f["gap_days"], f["prior_months"]
    if type(gd) is not int or type(pm) is not int or gd < 0 or pm < 0: return _inv(wf)
    ok = gd <= 365
    return {"task_id": wf, "status": "valid", "bridged": ok, "credit_months": pm if ok else 0}

HANDLERS = {
    "hr-sick-co-hfwa-phe-ledger": _r_co,
    "hr-sick-il-plawa-chicago-dual": _r_il,
    "hr-sick-mn-esst-accrual-cap": _r_mn,
    "hr-sick-nj-ma-az-or-wait-gate": _r_wait,
    "hr-pto-unlimited-burnout-audit": _r_pto,
    "hr-sick-frontload-vs-accrual": _r_fl,
    "hr-sick-regular-rate-payout": _r_reg,
    "hr-hsa-dcfsa-midyear-qle-prorate": _r_qle,
    "hr-sep-owbpa-21-45-revocation": _r_owbpa,
    "hr-sep-owbpa-decisional-unit": _r_unit,
    "hr-sep-final-pay-state-timer": _r_fpay,
    "hr-sep-prorated-bonus-loa-adj": _r_bonus,
    "hr-sep-signon-reloc-repay-net": _r_claw,
    "hr-sep-supp-wage-22-37-split": _r_supp,
    "hr-sep-formula-tier-floor-cap": _r_sev,
    "hr-sep-equity-accel-double-trig": _r_eq,
    "hr-sep-earned-wage-access-settle": _r_ewa,
    "hr-sep-deceased-employee-wages": _r_dec,
    "hr-sep-prorated-stipend-claw": _r_stip,
    "hr-sep-rehire-bridging-service": _r_bridge,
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
