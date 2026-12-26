#!/usr/bin/env python3
"""Independent clean-room verifier for n90-prop-gov-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {
    "Builders-risk dec page + construction budget to hard/soft/DSU limit tie-out": "gov-ins-builders-risk-hard-soft",
    "Expiring D&O/E&O/medmal policy + 1/2/3-yr ERP table to tail-coverage cost": "gov-ins-erp-tail-premium-calc",
    "Commercial P&L + CP 15 15 worksheet to Business Income insurable limit & coin": "gov-ins-bi-ee-worksheet-math",
    "Employee-mileage & rental-car log + HNOA endorsement to radius & exposure audit": "gov-ins-hnoa-exposure-audit",
    "Expiring vs renewal policy form schedules to added/dropped endorsement diff JSON": "gov-ins-renewal-endorsement-diff",
    "Policy term dates, cancel date & short-rate table to exact unearned return cents": "gov-ins-prorata-shortrate-cancel",
    "Auto crash call transcript & police report to fault, VIN & coverage-code JSON": "gov-ins-auto-fnol-fault-struct",
    "Premises slip-and-fall incident log to claimant, witness & vendor-tender JSON": "gov-ins-gl-incident-tender-json",
    "Inland-marine scheduled jewelry/equipment list vs loss claim to sublimit payout": "gov-ins-scheduled-floater-tieout",
    "Independent adjuster (IA) time-and-expense invoice vs carrier fee schedule audit": "gov-ins-ia-tpa-fee-bill-audit",
    "Large-deductible casualty paid-loss bordereau to monthly insured reimbursement": "gov-ins-high-deductible-billing",
    "Interrupted monthly revenue/COGS/payroll logs to net BI loss after makeup sales": "gov-ins-bi-saved-expense-makeup",
    "GL policy composite rate + audited revenue/subcontractor CSV to final audit bill": "gov-ins-gl-sales-payroll-audit",
    "Expiring vs renewed policy book CSV to policy-retention, premium-retention & rate": "gov-ins-renewal-retention-cohort",
    "Multi-year claim list + variable loss-cap options ($50k/$100k/$250k) to summary": "gov-ins-shock-cap-experience",
    "Policy exposure schedule CSV to earned car-years, building-years & $100 payroll": "gov-ins-exposure-unit-normalize",
    "MGA monthly bound-policy bordereaux CSV vs binder-authority rules to audit JSON": "gov-ins-binding-auth-bordereaux",
    "Policy state/ZIP & property/auto premium CSV to guaranty-fund & municipal tax": "gov-ins-guaranty-fire-surcharge",
    "Commercial driver MVR violations CSV + carrier point table to driver eligibility": "gov-ins-fleet-driver-mvr-matrix",
    "Property address PPC class (1-10), hydrant ft & fire-station miles to eligibility": "gov-ins-iso-ppc-hydrant-check"
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "gov-ins-builders-risk-hard-soft": ("budgets", "policy_limit_usd"),
    "gov-ins-erp-tail-premium-calc": ("annual_prem_cents", "factors", "tail_years"),
    "gov-ins-bi-ee-worksheet-math": ("coinsurance_pct", "net_income_usd"),
    "gov-ins-hnoa-exposure-audit": ("has_hnoa", "radius_cap_miles", "trips"),
    "gov-ins-renewal-endorsement-diff": ("expiring", "renewal"),
    "gov-ins-prorata-shortrate-cancel": ("days_used", "mode", "prem_cents", "term_days"),
    "gov-ins-auto-fnol-fault-struct": ("units",),
    "gov-ins-gl-incident-tender-json": ("parties",),
    "gov-ins-scheduled-floater-tieout": ("items",),
    "gov-ins-ia-tpa-fee-bill-audit": ("lines",),
    "gov-ins-high-deductible-billing": ("losses",),
    "gov-ins-bi-saved-expense-makeup": ("months",),
    "gov-ins-gl-sales-payroll-audit": ("entries",),
    "gov-ins-renewal-retention-cohort": ("book",),
    "gov-ins-shock-cap-experience": ("cap_usd", "claims"),
    "gov-ins-exposure-unit-normalize": ("units",),
    "gov-ins-binding-auth-bordereaux": ("auth_limit_usd", "bounds"),
    "gov-ins-guaranty-fire-surcharge": ("policies",),
    "gov-ins-fleet-driver-mvr-matrix": ("drivers", "max_points"),
    "gov-ins-iso-ppc-hydrant-check": ("hydrant_ft", "ppc_class", "station_miles"),
}

ID_RX = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
DG_RX = re.compile(r"^[0-9]+$")
IN_RX = re.compile(r"^-?[0-9]+$")


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _tbl(v: Any, nc: int) -> list[list[str]] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    if not ps:
        return None
    rs = [[c.strip() for c in p.split(":")] for p in ps]
    return rs if all(len(r) == nc and ID_RX.fullmatch(r[0]) for r in rs) else None


def _id_list(v: Any) -> list[str] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return ps if ps and all(ID_RX.fullmatch(p) for p in ps) else None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                slug = TITLE_INDEX.get(s[len(tag):].strip())
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = (v == "true")
            elif v == "null":
                kv[k] = None
            elif IN_RX.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return slug, kv


def _bad_res(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in NEED_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = NEED_KEYS[wf]
    for k in f:
        if k not in req:
            return _bad_res(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "gov-ins-builders-risk-hard-soft":
        tb, lm = _tbl(f["budgets"], 3), f["policy_limit_usd"]
        if tb is None or type(lm) is not int or lm <= 0:
            return _bad_res(wf)
        ac = {"hard": 0, "soft": 0, "dsu": 0}
        for r in tb:
            rk = r[1].lower()
            if rk not in ac or not DG_RX.fullmatch(r[2]):
                return _bad_res(wf)
            ac[rk] += int(r[2])
        tt = ac["hard"] + ac["soft"] + ac["dsu"]
        return {"adequate": lm >= tt, "dsu_usd": ac["dsu"], "hard_usd": ac["hard"], "soft_usd": ac["soft"], "status": "valid", "task_id": wf, "total_usd": tt}
    if wf == "gov-ins-erp-tail-premium-calc":
        p, y, tb = f["annual_prem_cents"], f["tail_years"], _tbl(f["factors"], 2)
        if type(p) is not int or p <= 0 or type(y) is not int or y <= 0 or tb is None:
            return _bad_res(wf)
        ft: dict[int, int] = {}
        for r in tb:
            if not DG_RX.fullmatch(r[0]) or not DG_RX.fullmatch(r[1]):
                return _bad_res(wf)
            ft[int(r[0])] = int(r[1])
        if y not in ft:
            return _bad_res(wf)
        return {"status": "valid", "tail_cents": (p * ft[y]) // 100, "tail_factor_pct": ft[y], "task_id": wf}
    if wf == "gov-ins-bi-ee-worksheet-math":
        inc, cn = f["net_income_usd"], f["coinsurance_pct"]
        if type(inc) is not int or inc <= 0 or type(cn) is not int or cn <= 0 or cn > 100:
            return _bad_res(wf)
        return {"insurable_limit_usd": (inc * cn) // 100, "status": "valid", "task_id": wf}
    if wf == "gov-ins-hnoa-exposure-audit":
        tb, cp, he = _tbl(f["trips"], 2), f["radius_cap_miles"], f["has_hnoa"]
        if tb is None or type(cp) is not int or cp <= 0 or type(he) is not bool:
            return _bad_res(wf)
        if any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        ov = sorted(r[0] for r in tb if int(r[1]) > cp)
        return {"covered": he and not ov, "over_ids": ov, "status": "valid", "task_id": wf, "trip_count": len(tb)}
    if wf == "gov-ins-renewal-endorsement-diff":
        el, rl = _id_list(f["expiring"]), _id_list(f["renewal"])
        if el is None or rl is None:
            return _bad_res(wf)
        ad, dr = sorted(set(rl) - set(el)), sorted(set(el) - set(rl))
        return {"added": ad, "changed": bool(ad or dr), "dropped": dr, "status": "valid", "task_id": wf}
    if wf == "gov-ins-prorata-shortrate-cancel":
        pr, ud, td, md = f["prem_cents"], f["days_used"], f["term_days"], f["mode"]
        if any(type(x) is not int for x in (pr, ud, td)) or pr <= 0 or ud < 0 or td <= 0 or ud > td or type(md) is not str:
            return _bad_res(wf)
        ml = md.lower()
        if ml not in ("prorata", "shortrate"):
            return _bad_res(wf)
        un = (pr * (td - ud)) // td
        return {"return_cents": (un * 90) // 100 if ml == "shortrate" else un, "status": "valid", "task_id": wf}
    if wf == "gov-ins-auto-fnol-fault-struct":
        tb = _tbl(f["units"], 3)
        if tb is None or any(not ID_RX.fullmatch(r[1]) or r[2].lower() not in ("at_fault", "no_fault") for r in tb):
            return _bad_res(wf)
        af = sorted(r[0] for r in tb if r[2].lower() == "at_fault")
        return {"at_fault_ids": af, "status": "valid", "task_id": wf, "unit_count": len(tb)}
    if wf == "gov-ins-gl-incident-tender-json":
        tb = _tbl(f["parties"], 2)
        if tb is None or any(r[1].lower() not in ("claimant", "witness", "vendor") for r in tb):
            return _bad_res(wf)
        cc = sum(1 for r in tb if r[1].lower() == "claimant")
        wc = sum(1 for r in tb if r[1].lower() == "witness")
        vs = sorted(r[0] for r in tb if r[1].lower() == "vendor")
        return {"claimant_count": cc, "status": "valid", "task_id": wf, "vendor_tender_ids": vs, "witness_count": wc}
    if wf == "gov-ins-scheduled-floater-tieout":
        tb = _tbl(f["items"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"capped_ids": sorted(r[0] for r in tb if int(r[2]) > int(r[1])), "item_count": len(tb), "payout_usd": sum(min(int(r[1]), int(r[2])) for r in tb), "status": "valid", "task_id": wf}
    if wf == "gov-ins-ia-tpa-fee-bill-audit":
        tb = _tbl(f["lines"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"allowed_usd": sum(min(int(r[1]), int(r[2])) for r in tb), "line_count": len(tb), "over_ids": sorted(r[0] for r in tb if int(r[1]) > int(r[2])), "status": "valid", "task_id": wf}
    if wf == "gov-ins-high-deductible-billing":
        tb = _tbl(f["losses"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"loss_count": len(tb), "reimb_usd": sum(min(int(r[1]), int(r[2])) for r in tb), "status": "valid", "task_id": wf}
    if wf == "gov-ins-bi-saved-expense-makeup":
        tb = _tbl(f["months"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"month_count": len(tb), "net_loss_usd": sum(max(0, int(r[1]) - int(r[2])) for r in tb), "status": "valid", "task_id": wf}
    if wf == "gov-ins-gl-sales-payroll-audit":
        tb = _tbl(f["entries"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"audit_prem_cents": sum((int(r[1]) * int(r[2])) // 10000 for r in tb), "entry_count": len(tb), "status": "valid", "task_id": wf}
    if wf == "gov-ins-renewal-retention-cohort":
        tb = _tbl(f["book"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or r[2].lower() not in ("renewed", "lapsed") for r in tb):
            return _bad_res(wf)
        tp = sum(int(r[1]) for r in tb)
        rn = [r for r in tb if r[2].lower() == "renewed"]
        rp = sum(int(r[1]) for r in rn)
        return {"policy_count": len(tb), "policy_retention_pct": (len(rn) * 100) // len(tb), "premium_retention_pct": (rp * 100) // tp if tp else 0, "renewed_count": len(rn), "status": "valid", "task_id": wf}
    if wf == "gov-ins-shock-cap-experience":
        tb, cp = _tbl(f["claims"], 2), f["cap_usd"]
        if tb is None or type(cp) is not int or cp <= 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"capped_total_usd": sum(min(int(r[1]), cp) for r in tb), "claim_count": len(tb), "excess_usd": sum(max(0, int(r[1]) - cp) for r in tb), "status": "valid", "task_id": wf}
    if wf == "gov-ins-exposure-unit-normalize":
        tb = _tbl(f["units"], 3)
        if tb is None or any(r[1].lower() not in ("car", "bldg") or not DG_RX.fullmatch(r[2]) or int(r[2]) > 365 for r in tb):
            return _bad_res(wf)
        return {"earned_unit_pct": sum((int(r[2]) * 100) // 365 for r in tb), "status": "valid", "task_id": wf, "unit_count": len(tb)}
    if wf == "gov-ins-binding-auth-bordereaux":
        tb, lm = _tbl(f["bounds"], 2), f["auth_limit_usd"]
        if tb is None or type(lm) is not int or lm <= 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        br = sorted(r[0] for r in tb if int(r[1]) > lm)
        return {"bound_count": len(tb), "breach_ids": br, "compliant": not br, "status": "valid", "task_id": wf}
    if wf == "gov-ins-guaranty-fire-surcharge":
        tb = _tbl(f["policies"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"policy_count": len(tb), "status": "valid", "task_id": wf, "tax_cents": sum((int(r[1]) * int(r[2])) // 10000 for r in tb)}
    if wf == "gov-ins-fleet-driver-mvr-matrix":
        tb, mx = _tbl(f["drivers"], 2), f["max_points"]
        if tb is None or type(mx) is not int or mx < 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"driver_count": len(tb), "ineligible_ids": sorted(r[0] for r in tb if int(r[1]) > mx), "status": "valid", "task_id": wf}
    if wf == "gov-ins-iso-ppc-hydrant-check":
        pc, hd, st = f["ppc_class"], f["hydrant_ft"], f["station_miles"]
        if any(type(x) is not int for x in (pc, hd, st)) or pc <= 0 or pc > 10 or hd < 0 or st < 0:
            return _bad_res(wf)
        return {"eligible": pc <= 8 and hd <= 1000 and st <= 5, "status": "valid", "task_id": wf}
    return _bad_res(wf, "bad_shape")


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
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes, one pair of quotes only)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                return [f"FIX: fields must contain ONLY the input bullet key(s): [{pkeys}]. Omit all other keys; never emit empty strings or guessed values."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: rendered output disagrees with input bullet key(s): [{pkeys}]. Copy each listed bullet verbatim with exact JSON types (quoted -> ONE pair of JSON quotes only, unquoted digits -> bare number, true/false -> boolean)."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        return [] if _eq_strict(_compute(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]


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
