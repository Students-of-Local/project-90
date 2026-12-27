#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-09 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "hr-ben-qmsc-medical-support": ('order_valid', 'days_elapsed'),
    "hr-ben-salary-banded-tier-calc": ('salary_k', 'prem_mo'),
    "hr-ben-student-loan-5250-cap": ('tuition', 'loan_repay'),
    "hr-ben-wellness-ada-30pct-cap": ('plan_id', 'reward_usd', 'plan_cost'),
    "hr-cobra-18-29-36-duration-calc": ('event', 'ssa_dis', 'second_evt'),
    "hr-cobra-election-grace-timers": ('elec_day', 'pay_day'),
    "hr-cobra-gross-misconduct-flag": ('documented', 'intent_harm'),
    "hr-cobra-ma-subsidy-ma-mini": ('event', 'plant_close'),
    "hr-cobra-medicare-cutoff-audit": ('medicare_after', 'eligible'),
    "hr-cobra-notice-44day-sla": ('emp_days', 'adm_days'),
    "hr-cobra-premium-102-150-cap": ('group_rate', 'billed', 'ssa_ext'),
    "hr-cobra-second-event-notice": ('is_dep', 'timely_notice'),
    "interview-panel-schedule": ('slots_needed', 'slots_open'),
    "loss-run-5yr-summary": ('carrier', 'incurred', 'earned_prem'),
    "policy-quote-side-by-side": ('lob', 'prem_a', 'prem_b', 'limit_k'),
    "subrogation-recovery-tie": ('paid_usd', 'recov_usd', 'deduct'),
    "underwriting-sub-checklist": ('req_cnt', 'got_cnt'),
    "vin-fleet-schedule-audit": ('vin_len', 'has_ioq'),
    "leg-alwd-parallel-cite-format": ('has_off', 'has_reg'),
    "leg-bluebook-case-cite-norm": ('reporter', 'year'),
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



def _r_qmsc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ov, de = f["order_valid"], f["days_elapsed"]
    if type(ov) is not bool or type(de) is not int or de < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "enroll_now": ov and de <= 20, "days_elapsed": de}

def _r_band(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sk, pm = f["salary_k"], f["prem_mo"]
    if type(sk) is not int or type(pm) is not int or sk <= 0 or pm <= 0: return _inv(wf)
    pct = 15 if sk < 60 else (25 if sk < 120 else 35)
    return {"task_id": wf, "status": "valid", "ee_share_pct": pct, "ee_cost_mo": (pm * pct) // 100}

def _r_5250(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tu, lr = f["tuition"], f["loan_repay"]
    if type(tu) is not int or type(lr) is not int or tu < 0 or lr < 0: return _inv(wf)
    tot = tu + lr
    return {"task_id": wf, "status": "valid", "tax_free": min(tot, 5250), "taxable_over": max(0, tot - 5250)}

def _r_ada(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pi, rw, pc = f["plan_id"], f["reward_usd"], f["plan_cost"]
    if not _ok_text(pi) or type(rw) is not int or type(pc) is not int or rw < 0 or pc <= 0: return _inv(wf)
    cap = (pc * 30) // 100
    return {"task_id": wf, "status": "valid", "plan_id": pi.strip().upper(), "cap_usd": cap, "compliant": rw <= cap}

def _r_cdur(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ev, sd, se = f["event"], f["ssa_dis"], f["second_evt"]
    if ev not in ("term", "divorce", "death", "medicare") or type(sd) is not bool or type(se) is not bool: return _inv(wf)
    mo = 36 if (ev != "term" or se) else (29 if sd else 18)
    return {"task_id": wf, "status": "valid", "max_months": mo}

def _r_celec(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ed, pd = f["elec_day"], f["pay_day"]
    if type(ed) is not int or type(pd) is not int or ed < 0 or pd < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "election_ok": ed <= 60, "init_pay_ok": pd <= 45}

def _r_cgm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dc, ih = f["documented"], f["intent_harm"]
    if type(dc) is not bool or type(ih) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "deny_ok": dc and ih}

def _r_cma(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ev, pc = f["event"], f["plant_close"]
    if ev not in ("divorce", "sep", "close") or type(pc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "mini_weeks": 39 if (ev == "close" or pc) else 156}

def _r_cmed(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ma, el = f["medicare_after"], f["eligible"]
    if type(ma) is not bool or type(el) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "terminate_cobra": ma and el}

def _r_c44(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ed, ad = f["emp_days"], f["adm_days"]
    if type(ed) is not int or type(ad) is not int or ed < 0 or ad < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sla_ok": ed <= 30 and ad <= 14, "total_days": ed + ad}

def _r_c102(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gr, bl, sx = f["group_rate"], f["billed"], f["ssa_ext"]
    if type(gr) is not int or type(bl) is not int or gr <= 0 or bl < 0 or type(sx) is not bool: return _inv(wf)
    cap = (gr * (150 if sx else 102)) // 100
    return {"task_id": wf, "status": "valid", "cap_usd": cap, "billing_ok": bl <= cap}

def _r_c2nd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, tn = f["is_dep"], f["timely_notice"]
    if type(dp) is not bool or type(tn) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "extend_36": dp and tn}

def _r_intv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, so = f["slots_needed"], f["slots_open"]
    if type(sn) is not int or type(so) is not int or sn <= 0 or so < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "can_schedule": so >= sn, "deficit": max(0, sn - so)}

def _r_loss(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cr, inc, ep = f["carrier"], f["incurred"], f["earned_prem"]
    if not _ok_text(cr) or type(inc) is not int or type(ep) is not int or inc < 0 or ep <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "carrier": cr.strip().lower(), "loss_ratio_pct": (inc * 100) // ep}

def _r_quote(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lb, pa, pb, lk = f["lob"], f["prem_a"], f["prem_b"], f["limit_k"]
    if not _ok_text(lb) or type(pa) is not int or type(pb) is not int or type(lk) is not int or pa <= 0 or pb <= 0 or lk <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "lob": lb.strip().lower(), "lowest_prem": min(pa, pb), "limit_k": lk}

def _r_subro(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pd, rc, dd = f["paid_usd"], f["recov_usd"], f["deduct"]
    if type(pd) is not int or type(rc) is not int or type(dd) is not int or pd < 0 or rc < 0 or dd < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "net_paid": max(0, pd - rc), "refund_deduct": min(rc, dd)}

def _r_uw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, gt = f["req_cnt"], f["got_cnt"]
    if type(rq) is not int or type(gt) is not int or rq <= 0 or gt < 0 or gt > rq: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_cnt": rq - gt, "complete": rq == gt}

def _r_vin(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vl, hi = f["vin_len"], f["has_ioq"]
    if type(vl) is not int or vl <= 0 or type(hi) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "vin_format_ok": vl == 17 and not hi}

def _r_alwd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ho, hr = f["has_off"], f["has_reg"]
    if type(ho) is not bool or type(hr) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "parallel_ok": ho and hr}

def _r_bbk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rp, yr = f["reporter"], f["year"]
    if not _ok_text(rp) or type(yr) is not int or not (1789 <= yr <= 2100): return _inv(wf)
    return {"task_id": wf, "status": "valid", "reporter": rp.strip(), "year": yr, "modern": yr >= 2000}

HANDLERS = {
    "hr-ben-qmsc-medical-support": _r_qmsc, "hr-ben-salary-banded-tier-calc": _r_band,
    "hr-ben-student-loan-5250-cap": _r_5250, "hr-ben-wellness-ada-30pct-cap": _r_ada,
    "hr-cobra-18-29-36-duration-calc": _r_cdur, "hr-cobra-election-grace-timers": _r_celec,
    "hr-cobra-gross-misconduct-flag": _r_cgm, "hr-cobra-ma-subsidy-ma-mini": _r_cma,
    "hr-cobra-medicare-cutoff-audit": _r_cmed, "hr-cobra-notice-44day-sla": _r_c44,
    "hr-cobra-premium-102-150-cap": _r_c102, "hr-cobra-second-event-notice": _r_c2nd,
    "interview-panel-schedule": _r_intv, "loss-run-5yr-summary": _r_loss,
    "policy-quote-side-by-side": _r_quote, "subrogation-recovery-tie": _r_subro,
    "underwriting-sub-checklist": _r_uw, "vin-fleet-schedule-audit": _r_vin,
    "leg-alwd-parallel-cite-format": _r_alwd, "leg-bluebook-case-cite-norm": _r_bbk,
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
