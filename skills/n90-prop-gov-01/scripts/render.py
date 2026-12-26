#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-prop-gov-01 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

_ID_PAT = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
_NUM_PAT = re.compile(r"^[0-9]+$")


def _inv(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"error": code, "status": "invalid", "task_id": wf}


def _miss(wf: str, keys: list[str]) -> dict[str, Any]:
    return {"missing": sorted(keys), "status": "needs_more_data", "task_id": wf}


def _ok_str(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in val)


def _rows(val: Any, width: int) -> list[list[str]] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts:
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != width or not _ID_PAT.fullmatch(cols[0]):
            return None
        out.append(cols)
    return out


def _ids(val: Any) -> list[str] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts or any(not _ID_PAT.fullmatch(p) for p in parts):
        return None
    return parts


def _pos(v: Any) -> bool:
    return type(v) is int and v > 0


def _nn(v: Any) -> bool:
    return type(v) is int and v >= 0


def _r_builders(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["budgets"], 3)
    lim = f["policy_limit_usd"]
    if rs is None or not _pos(lim):
        return _inv(wf)
    sums = {"hard": 0, "soft": 0, "dsu": 0}
    for _, kind, amt_s in rs:
        k = kind.lower()
        if k not in sums or not _NUM_PAT.fullmatch(amt_s):
            return _inv(wf)
        sums[k] += int(amt_s)
    tot = sums["hard"] + sums["soft"] + sums["dsu"]
    return {"adequate": lim >= tot, "dsu_usd": sums["dsu"], "hard_usd": sums["hard"], "soft_usd": sums["soft"], "status": "valid", "task_id": wf, "total_usd": tot}


def _r_erp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, yr, rs = f["annual_prem_cents"], f["tail_years"], _rows(f["factors"], 2)
    if not _pos(pr) or not _pos(yr) or rs is None:
        return _inv(wf)
    mp: dict[int, int] = {}
    for y_s, pct_s in rs:
        if not _NUM_PAT.fullmatch(y_s) or not _NUM_PAT.fullmatch(pct_s):
            return _inv(wf)
        mp[int(y_s)] = int(pct_s)
    if yr not in mp:
        return _inv(wf)
    return {"status": "valid", "tail_cents": (pr * mp[yr]) // 100, "tail_factor_pct": mp[yr], "task_id": wf}


def _r_bi_ee(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    inc, coin = f["net_income_usd"], f["coinsurance_pct"]
    if not _pos(inc) or not _pos(coin) or coin > 100:
        return _inv(wf)
    return {"insurable_limit_usd": (inc * coin) // 100, "status": "valid", "task_id": wf}


def _r_hnoa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, cap, has_end = _rows(f["trips"], 2), f["radius_cap_miles"], f["has_hnoa"]
    if rs is None or not _pos(cap) or type(has_end) is not bool:
        return _inv(wf)
    over = []
    for tid, mi_s in rs:
        if not _NUM_PAT.fullmatch(mi_s):
            return _inv(wf)
        if int(mi_s) > cap:
            over.append(tid)
    return {"covered": has_end and not over, "over_ids": sorted(over), "status": "valid", "task_id": wf, "trip_count": len(rs)}


def _r_endorse(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    exp_l, ren_l = _ids(f["expiring"]), _ids(f["renewal"])
    if exp_l is None or ren_l is None:
        return _inv(wf)
    es, rs = set(exp_l), set(ren_l)
    added, dropped = sorted(rs - es), sorted(es - rs)
    return {"added": added, "changed": bool(added or dropped), "dropped": dropped, "status": "valid", "task_id": wf}


def _r_cancel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, used, term, mode = f["prem_cents"], f["days_used"], f["term_days"], f["mode"]
    if not _pos(pr) or not _nn(used) or not _pos(term) or used > term or not _ok_str(mode):
        return _inv(wf)
    m = mode.lower()
    if m not in ("prorata", "shortrate"):
        return _inv(wf)
    unearned = (pr * (term - used)) // term
    if m == "shortrate":
        unearned = (unearned * 90) // 100
    return {"return_cents": unearned, "status": "valid", "task_id": wf}


def _r_fnol(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["units"], 3)
    if rs is None:
        return _inv(wf)
    af = []
    for uid, cov, flt in rs:
        if not _ID_PAT.fullmatch(cov) or flt.lower() not in ("at_fault", "no_fault"):
            return _inv(wf)
        if flt.lower() == "at_fault":
            af.append(uid)
    return {"at_fault_ids": sorted(af), "status": "valid", "task_id": wf, "unit_count": len(rs)}


def _r_gl_tender(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["parties"], 2)
    if rs is None:
        return _inv(wf)
    counts = {"claimant": 0, "witness": 0, "vendor": 0}
    vendors = []
    for pid, role in rs:
        rk = role.lower()
        if rk not in counts:
            return _inv(wf)
        counts[rk] += 1
        if rk == "vendor":
            vendors.append(pid)
    return {"claimant_count": counts["claimant"], "status": "valid", "task_id": wf, "vendor_tender_ids": sorted(vendors), "witness_count": counts["witness"]}


def _r_floater(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["items"], 3)
    if rs is None:
        return _inv(wf)
    pay = 0
    capped = []
    for iid, sub_s, loss_s in rs:
        if not _NUM_PAT.fullmatch(sub_s) or not _NUM_PAT.fullmatch(loss_s):
            return _inv(wf)
        sub, loss = int(sub_s), int(loss_s)
        pay += min(sub, loss)
        if loss > sub:
            capped.append(iid)
    return {"capped_ids": sorted(capped), "item_count": len(rs), "payout_usd": pay, "status": "valid", "task_id": wf}


def _r_ia_fee(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["lines"], 3)
    if rs is None:
        return _inv(wf)
    allowed = 0
    over = []
    for lid, bill_s, cap_s in rs:
        if not _NUM_PAT.fullmatch(bill_s) or not _NUM_PAT.fullmatch(cap_s):
            return _inv(wf)
        bill, cap = int(bill_s), int(cap_s)
        allowed += min(bill, cap)
        if bill > cap:
            over.append(lid)
    return {"allowed_usd": allowed, "line_count": len(rs), "over_ids": sorted(over), "status": "valid", "task_id": wf}


def _r_high_ded(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["losses"], 3)
    if rs is None:
        return _inv(wf)
    reimb = 0
    for _, paid_s, ded_s in rs:
        if not _NUM_PAT.fullmatch(paid_s) or not _NUM_PAT.fullmatch(ded_s):
            return _inv(wf)
        reimb += min(int(paid_s), int(ded_s))
    return {"loss_count": len(rs), "reimb_usd": reimb, "status": "valid", "task_id": wf}


def _r_bi_saved(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["months"], 3)
    if rs is None:
        return _inv(wf)
    net = 0
    for _, rev_s, sav_s in rs:
        if not _NUM_PAT.fullmatch(rev_s) or not _NUM_PAT.fullmatch(sav_s):
            return _inv(wf)
        net += max(0, int(rev_s) - int(sav_s))
    return {"month_count": len(rs), "net_loss_usd": net, "status": "valid", "task_id": wf}


def _r_gl_audit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["entries"], 3)
    if rs is None:
        return _inv(wf)
    prem = 0
    for _, sales_s, bp_s in rs:
        if not _NUM_PAT.fullmatch(sales_s) or not _NUM_PAT.fullmatch(bp_s):
            return _inv(wf)
        prem += (int(sales_s) * int(bp_s)) // 10000
    return {"audit_prem_cents": prem, "entry_count": len(rs), "status": "valid", "task_id": wf}


def _r_retention(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["book"], 3)
    if rs is None:
        return _inv(wf)
    tot_p = ren_p = ren_c = 0
    for _, pr_s, st in rs:
        if not _NUM_PAT.fullmatch(pr_s) or st.lower() not in ("renewed", "lapsed"):
            return _inv(wf)
        p = int(pr_s)
        tot_p += p
        if st.lower() == "renewed":
            ren_p += p
            ren_c += 1
    pct = (ren_c * 100) // len(rs)
    prem_pct = (ren_p * 100) // tot_p if tot_p else 0
    return {"policy_count": len(rs), "policy_retention_pct": pct, "premium_retention_pct": prem_pct, "renewed_count": ren_c, "status": "valid", "task_id": wf}


def _r_shock_cap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, cap = _rows(f["claims"], 2), f["cap_usd"]
    if rs is None or not _pos(cap):
        return _inv(wf)
    capped = excess = 0
    for _, amt_s in rs:
        if not _NUM_PAT.fullmatch(amt_s):
            return _inv(wf)
        a = int(amt_s)
        capped += min(a, cap)
        excess += max(0, a - cap)
    return {"capped_total_usd": capped, "claim_count": len(rs), "excess_usd": excess, "status": "valid", "task_id": wf}


def _r_exp_unit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["units"], 3)
    if rs is None:
        return _inv(wf)
    tot_pct = 0
    for _, kind, days_s in rs:
        if kind.lower() not in ("car", "bldg") or not _NUM_PAT.fullmatch(days_s):
            return _inv(wf)
        d = int(days_s)
        if d > 365:
            return _inv(wf)
        tot_pct += (d * 100) // 365
    return {"earned_unit_pct": tot_pct, "status": "valid", "task_id": wf, "unit_count": len(rs)}


def _r_binder(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, lim = _rows(f["bounds"], 2), f["auth_limit_usd"]
    if rs is None or not _pos(lim):
        return _inv(wf)
    breach = []
    for bid, amt_s in rs:
        if not _NUM_PAT.fullmatch(amt_s):
            return _inv(wf)
        if int(amt_s) > lim:
            breach.append(bid)
    return {"bound_count": len(rs), "breach_ids": sorted(breach), "compliant": not breach, "status": "valid", "task_id": wf}


def _r_guaranty(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["policies"], 3)
    if rs is None:
        return _inv(wf)
    tax = 0
    for _, pr_s, bp_s in rs:
        if not _NUM_PAT.fullmatch(pr_s) or not _NUM_PAT.fullmatch(bp_s):
            return _inv(wf)
        tax += (int(pr_s) * int(bp_s)) // 10000
    return {"policy_count": len(rs), "status": "valid", "task_id": wf, "tax_cents": tax}


def _r_mvr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, mx = _rows(f["drivers"], 2), f["max_points"]
    if rs is None or not _nn(mx):
        return _inv(wf)
    bad = []
    for did, pts_s in rs:
        if not _NUM_PAT.fullmatch(pts_s):
            return _inv(wf)
        if int(pts_s) > mx:
            bad.append(did)
    return {"driver_count": len(rs), "ineligible_ids": sorted(bad), "status": "valid", "task_id": wf}


def _r_ppc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ppc, hyd, sta = f["ppc_class"], f["hydrant_ft"], f["station_miles"]
    if not _pos(ppc) or ppc > 10 or not _nn(hyd) or not _nn(sta):
        return _inv(wf)
    return {"eligible": ppc <= 8 and hyd <= 1000 and sta <= 5, "status": "valid", "task_id": wf}


SPECS: dict[str, tuple[tuple[str, ...], Any]] = {
    "gov-ins-builders-risk-hard-soft": (("budgets", "policy_limit_usd"), _r_builders),
    "gov-ins-erp-tail-premium-calc": (("annual_prem_cents", "factors", "tail_years"), _r_erp),
    "gov-ins-bi-ee-worksheet-math": (("coinsurance_pct", "net_income_usd"), _r_bi_ee),
    "gov-ins-hnoa-exposure-audit": (("has_hnoa", "radius_cap_miles", "trips"), _r_hnoa),
    "gov-ins-renewal-endorsement-diff": (("expiring", "renewal"), _r_endorse),
    "gov-ins-prorata-shortrate-cancel": (("days_used", "mode", "prem_cents", "term_days"), _r_cancel),
    "gov-ins-auto-fnol-fault-struct": (("units",), _r_fnol),
    "gov-ins-gl-incident-tender-json": (("parties",), _r_gl_tender),
    "gov-ins-scheduled-floater-tieout": (("items",), _r_floater),
    "gov-ins-ia-tpa-fee-bill-audit": (("lines",), _r_ia_fee),
    "gov-ins-high-deductible-billing": (("losses",), _r_high_ded),
    "gov-ins-bi-saved-expense-makeup": (("months",), _r_bi_saved),
    "gov-ins-gl-sales-payroll-audit": (("entries",), _r_gl_audit),
    "gov-ins-renewal-retention-cohort": (("book",), _r_retention),
    "gov-ins-shock-cap-experience": (("cap_usd", "claims"), _r_shock_cap),
    "gov-ins-exposure-unit-normalize": (("units",), _r_exp_unit),
    "gov-ins-binding-auth-bordereaux": (("auth_limit_usd", "bounds"), _r_binder),
    "gov-ins-guaranty-fire-surcharge": (("policies",), _r_guaranty),
    "gov-ins-fleet-driver-mvr-matrix": (("drivers", "max_points"), _r_mvr),
    "gov-ins-iso-ppc-hydrant-check": (("hydrant_ft", "ppc_class", "station_miles"), _r_ppc),
}


def render_output(payload: dict[str, Any]) -> dict[str, Any]:
    if type(payload) is not dict or set(payload.keys()) != {"workflow", "fields"}:
        return _inv("unknown", "bad_shape")
    wf, f = payload.get("workflow"), payload.get("fields")
    if type(wf) is not str or wf not in SPECS or type(f) is not dict:
        return _inv("unknown", "bad_shape")
    req, fn = SPECS[wf]
    for k in f:
        if k not in req:
            return _inv(wf)
    missing = [k for k in req if k not in f or f[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(wf, f)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    raw = open(args[1], "r", encoding="utf-8").read() if (len(args) >= 2 and args[0] == "--input") else sys.stdin.read()
    raw = raw.strip()
    if not raw:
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
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
